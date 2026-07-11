import logging
import hashlib
from typing import List
from langchain_openai import OpenAIEmbeddings
from app.guards.context_guard import Chunk
from app.core.config import limits

logger = logging.getLogger(__name__)

class Embedder:
    """
    Generates embeddings via OpenAI or local/mock models.
    Batches requests to stay within rate limits.
    """

    def __init__(self, model: str = "text-embedding-3-small", batch_size: int = 100):
        self.model = model
        self.batch_size = batch_size
        self.api_key = limits.OPENAI_API_KEY

        if self.api_key:
            try:
                self.embeddings = OpenAIEmbeddings(
                    model=self.model,
                    openai_api_key=self.api_key
                )
                logger.info(f"Initialized OpenAIEmbeddings with model: {self.model}")
            except Exception as e:
                logger.error(f"Failed to initialize OpenAIEmbeddings: {e}")
                self.embeddings = None
        else:
            logger.warning("OPENAI_API_KEY is not set. Falling back to deterministic MockEmbedder for development.")
            self.embeddings = None

    def embed_query(self, query: str) -> List[float]:
        """
        Generates query embedding vector (dimension 1536).
        """
        if self.embeddings:
            try:
                return self.embeddings.embed_query(query)
            except Exception as e:
                logger.error(f"OpenAI query embedding failed: {e}. Falling back to mock.")
        
        # Deterministic mock embedding based on SHA256 of query
        h = hashlib.sha256(query.encode("utf-8")).digest()
        return [float((h[i % len(h)] + i) % 100) / 100.0 for i in range(1536)]

    async def embed_chunks(self, chunks: List[Chunk]) -> List[List[float]]:
        """
        Generates embeddings for a list of Chunk objects in batches.
        """
        if not chunks:
            return []

        texts = [c.content for c in chunks]

        if self.embeddings:
            try:
                results = []
                for i in range(0, len(texts), self.batch_size):
                    batch = texts[i:i + self.batch_size]
                    batch_embeddings = await self.embeddings.aembed_documents(batch)
                    results.extend(batch_embeddings)
                return results
            except Exception as e:
                logger.error(f"OpenAI batch document embedding failed: {e}. Falling back to mock.")

        # Deterministic mock batch embeddings
        results = []
        for text in texts:
            h = hashlib.sha256(text.encode("utf-8")).digest()
            results.append([float((h[i % len(h)] + i) % 100) / 100.0 for i in range(1536)])
        
        return results
