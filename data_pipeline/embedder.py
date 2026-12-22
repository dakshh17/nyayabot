import hashlib
import logging
from typing import List, Optional
import numpy as np
from google import genai
from google.genai import types

from src.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class LegalEmbedder:
    """
    Handles asymmetric text embeddings using Google's text-embedding-004.
    Supports task_type="RETRIEVAL_DOCUMENT" for chunks and task_type="RETRIEVAL_QUERY" for queries.
    """

    def __init__(self, client: Optional[genai.Client] = None):
        self.model = settings.GEMINI_EMBEDDING_MODEL
        self.dimensions = settings.EMBEDDING_DIMENSIONS
        if client is not None:
            self.client = client
        elif settings.GEMINI_API_KEY and settings.GEMINI_API_KEY != "your_gemini_api_key_here":
            self.client = genai.Client(api_key=settings.GEMINI_API_KEY)
        else:
            self.client = None

    def _generate_mock_embedding(self, text: str) -> List[float]:
        """
        Deterministic, normalized 768-dim mock embedding for offline testing & dev.
        """
        # Create deterministic seed from text
        hash_digest = hashlib.sha256(text.encode("utf-8")).digest()
        seed = int.from_bytes(hash_digest[:4], "little")
        rng = np.random.RandomState(seed)
        vec = rng.randn(self.dimensions).astype(np.float32)
        norm = np.linalg.norm(vec)
        if norm > 0:
            vec = vec / norm
        return vec.tolist()

    async def embed_documents_async(self, texts: List[str]) -> List[List[float]]:
        """
        Generates document embeddings with task_type='RETRIEVAL_DOCUMENT'.
        """
        if not texts:
            return []

        if self.client is None or not settings.GEMINI_API_KEY or settings.GEMINI_API_KEY == "your_gemini_api_key_here":
            return [self._generate_mock_embedding(t) for t in texts]

        try:
            embeddings: List[List[float]] = []
            # Process in batches of 20
            batch_size = 20
            for i in range(0, len(texts), batch_size):
                batch = texts[i:i + batch_size]
                response = await self.client.aio.models.embed_content(
                    model=self.model,
                    contents=batch,
                    config=types.EmbedContentConfig(
                        task_type="RETRIEVAL_DOCUMENT",
                        output_dimensionality=self.dimensions
                    )
                )
                if hasattr(response, "embeddings"):
                    for emb in response.embeddings:
                        embeddings.append(emb.values)
                else:
                    embeddings.extend([self._generate_mock_embedding(t) for t in batch])
            return embeddings
        except Exception as e:
            logger.warning(f"Gemini API document embedding failed ({e}). Falling back to deterministic embedding.")
            return [self._generate_mock_embedding(t) for t in texts]

    async def embed_query_async(self, query: str) -> List[float]:
        """
        Generates query embedding with task_type='RETRIEVAL_QUERY'.
        """
        if self.client is None or not settings.GEMINI_API_KEY or settings.GEMINI_API_KEY == "your_gemini_api_key_here":
            return self._generate_mock_embedding(query)

        try:
            response = await self.client.aio.models.embed_content(
                model=self.model,
                contents=query,
                config=types.EmbedContentConfig(
                    task_type="RETRIEVAL_QUERY",
                    output_dimensionality=self.dimensions
                )
            )
            if hasattr(response, "embedding") and response.embedding:
                return response.embedding.values
            elif hasattr(response, "embeddings") and response.embeddings:
                return response.embeddings[0].values
            return self._generate_mock_embedding(query)
        except Exception as e:
            logger.warning(f"Gemini API query embedding failed ({e}). Falling back to deterministic embedding.")
            return self._generate_mock_embedding(query)
