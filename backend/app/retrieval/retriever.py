import logging
import math
import re
from typing import List, Dict, Tuple, Any, Optional
import chromadb
from app.core.config import limits
from app.guards.context_guard import Chunk
from app.ingestion.embedder import Embedder

logger = logging.getLogger(__name__)

class BM25:
    """
    Lightweight, self-contained BM25 ranking model for keyword search over text chunks.
    """
    def __init__(self, documents: List[str], k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.corpus_size = len(documents)
        self.doc_len: List[int] = []
        self.avg_doc_len = 0.0
        self.doc_freqs: List[Dict[str, int]] = []
        self.idf: Dict[str, float] = {}
        
        self._initialize(documents)
        
    def _tokenize(self, text: str) -> List[str]:
        return re.findall(r"\w+", text.lower())

    def _initialize(self, documents: List[str]):
        total_len = 0
        df: Dict[str, int] = {}
        
        for doc in documents:
            tokens = self._tokenize(doc)
            self.doc_len.append(len(tokens))
            total_len += len(tokens)
            
            # Count term frequencies in this doc
            freqs: Dict[str, int] = {}
            for token in tokens:
                freqs[token] = freqs.get(token, 0) + 1
            self.doc_freqs.append(freqs)
            
            # Count doc frequencies for IDF
            for token in freqs.keys():
                df[token] = df.get(token, 0) + 1
                
        self.avg_doc_len = total_len / self.corpus_size if self.corpus_size > 0 else 0.0
        
        # Calculate IDF with standard smoothing
        for token, freq in df.items():
            self.idf[token] = math.log(1.0 + (self.corpus_size - freq + 0.5) / (freq + 0.5))

    def score(self, query: str) -> List[float]:
        query_tokens = self._tokenize(query)
        scores = []
        
        for idx in range(self.corpus_size):
            score = 0.0
            doc_len = self.doc_len[idx]
            freqs = self.doc_freqs[idx]
            
            for token in query_tokens:
                if token not in freqs:
                    continue
                f = freqs[token]
                idf = self.idf.get(token, 0.0)
                
                # BM25 scoring formula
                numerator = f * (self.k1 + 1.0)
                denominator = f + self.k1 * (1.0 - self.b + self.b * (doc_len / self.avg_doc_len))
                score += idf * (numerator / denominator)
                
            scores.append(score)
        return scores


class HybridRetriever:
    """
    Combines dense (vector) + sparse (BM25 keyword) retrieval using Reciprocal Rank Fusion (RRF).
    """

    def __init__(self, chroma_client: Optional[chromadb.Client] = None):
        if chroma_client:
            self.chroma_client = chroma_client
        else:
            self.chroma_client = chromadb.PersistentClient(path=limits.CHROMA_PERSIST_DIR)
        
        self.collection = self.chroma_client.get_or_create_collection(name="docchat")
        self.embedder = Embedder()

    def retrieve(self, repo_id: str, query: str, top_k: int = 10) -> List[Chunk]:
        """
        Retrieves top_k chunks for a given repository and query using hybrid dense + sparse retrieval.
        """
        logger.info(f"Retrieving chunks for repo '{repo_id}' with query: '{query}'")

        # 1. Perform Dense Retrieve
        query_embedding = self.embedder.embed_query(query)
        dense_results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=min(top_k * 3, 50),  # Fetch a larger pool for merging
            where={"repo_id": repo_id}
        )

        dense_chunks = self._parse_chroma_results(dense_results)

        # 2. Perform Sparse Retrieve
        # Get all chunks in the repo to serve as the BM25 corpus
        all_repo_data = self.collection.get(
            where={"repo_id": repo_id},
            include=["documents", "metadatas"]
        )

        if not all_repo_data or not all_repo_data.get("ids"):
            # Repo is empty in DB
            return []

        all_documents = all_repo_data.get("documents", [])
        all_metadatas = all_repo_data.get("metadatas", [])
        all_ids = all_repo_data.get("ids", [])

        # Build BM25 index on all repo documents
        bm25 = BM25(all_documents)
        bm25_scores = bm25.score(query)

        # Zip together, sort, and extract top sparse results
        sparse_ranked = sorted(
            zip(all_ids, all_documents, all_metadatas, bm25_scores),
            key=lambda x: x[3],
            reverse=True
        )

        sparse_chunks = []
        for chunk_id, content, metadata, score in sparse_ranked:
            if score <= 0.0:  # skip chunks with zero keyword match
                continue
            
            chunk = Chunk(
                content=content,
                file_path=metadata.get("file_path", ""),
                start_line=metadata.get("start_line", 1),
                end_line=metadata.get("end_line", 1),
                language=metadata.get("language", "unknown"),
                chunk_type=metadata.get("chunk_type", "prose"),
                metadata={"id": chunk_id, "score": score}
            )
            sparse_chunks.append(chunk)

        # 3. Merge lists using Reciprocal Rank Fusion (RRF)
        # RRF Score = Sum_m (1 / (60 + Rank_m(d)))
        rrf_scores: Dict[Tuple[str, int, int], Tuple[Chunk, float]] = {}
        
        # Dense ranking
        for rank, chunk in enumerate(dense_chunks):
            key = (chunk.file_path, chunk.start_line, chunk.end_line)
            rrf_scores[key] = (chunk, 1.0 / (60.0 + rank + 1))

        # Sparse ranking
        for rank, chunk in enumerate(sparse_chunks):
            key = (chunk.file_path, chunk.start_line, chunk.end_line)
            if key in rrf_scores:
                existing_chunk, current_score = rrf_scores[key]
                rrf_scores[key] = (existing_chunk, current_score + (1.0 / (60.0 + rank + 1)))
            else:
                rrf_scores[key] = (chunk, 1.0 / (60.0 + rank + 1))

        # Sort combined results by RRF score descending
        merged_ranked = sorted(rrf_scores.values(), key=lambda x: x[1], reverse=True)
        final_chunks = [item[0] for item in merged_ranked[:top_k]]

        logger.info(f"Retrieved {len(final_chunks)} chunks using Reciprocal Rank Fusion.")
        return final_chunks

    def _parse_chroma_results(self, query_results: Dict[str, Any]) -> List[Chunk]:
        """
        Helper to parse ChromaDB query outputs into list of Chunk objects.
        """
        chunks = []
        if not query_results or not query_results.get("documents"):
            return chunks

        # Chroma query returns lists nested under key lists
        documents = query_results["documents"][0]
        metadatas = query_results["metadatas"][0]
        ids = query_results["ids"][0]

        for doc, meta, cid in zip(documents, metadatas, ids):
            chunk = Chunk(
                content=doc,
                file_path=meta.get("file_path", ""),
                start_line=meta.get("start_line", 1),
                end_line=meta.get("end_line", 1),
                language=meta.get("language", "unknown"),
                chunk_type=meta.get("chunk_type", "prose"),
                metadata={"id": cid}
            )
            chunks.append(chunk)

        return chunks
