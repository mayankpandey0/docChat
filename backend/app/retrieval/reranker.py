import logging
from typing import List
from app.guards.context_guard import Chunk

logger = logging.getLogger(__name__)

try:
    from sentence_transformers import CrossEncoder
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    SENTENCE_TRANSFORMERS_AVAILABLE = False
    CrossEncoder = None

class CrossEncoderReranker:
    """
    Reranks retrieved chunks using a cross-encoder model.
    Model: cross-encoder/ms-marco-MiniLM-L-6-v2 (lightweight, local)
    """

    def __init__(self, model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"):
        self.model_name = model_name
        self.model = None
        
        if SENTENCE_TRANSFORMERS_AVAILABLE:
            try:
                logger.info(f"Loading local cross-encoder reranker model: {self.model_name}...")
                self.model = CrossEncoder(self.model_name, max_length=512)
                logger.info("Cross-encoder model loaded successfully.")
            except Exception as e:
                logger.warning(f"Failed to load CrossEncoder model '{self.model_name}': {e}. Graceful fallback enabled.")
        else:
            logger.info("sentence-transformers package not installed. Reranking will fallback to retriever order.")

    def rerank(self, query: str, chunks: List[Chunk], top_n: int = 5) -> List[Chunk]:
        """
        Reranks a list of chunks based on a query. Returns top_n chunks.
        """
        if not chunks:
            return []

        # If model is not loaded, return chunks sorted by retriever rank (default top_n)
        if not self.model:
            return chunks[:top_n]

        try:
            # Prepare pairs of (query, document)
            pairs = [[query, chunk.content] for chunk in chunks]
            
            # Predict similarity scores
            scores = self.model.predict(pairs)
            
            # Zip chunks with scores and sort by score descending
            ranked_chunks_with_scores = sorted(
                zip(chunks, scores),
                key=lambda x: x[1],
                reverse=True
            )
            
            # Extract the ranked chunks
            reranked_chunks = [item[0] for item in ranked_chunks_with_scores]
            
            logger.info(f"Reranked {len(chunks)} chunks, returning top {top_n}.")
            return reranked_chunks[:top_n]
            
        except Exception as e:
            logger.error(f"Error during cross-encoder reranking: {e}. Falling back to retriever order.")
            return chunks[:top_n]
