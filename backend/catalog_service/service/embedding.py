import os
import asyncio
from typing import List
from sentence_transformers import SentenceTransformer


EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "sentence-transformers/paraphrase-MiniLM-L12-v2")


class EmbeddingService:
    def __init__(self):
        self._model = SentenceTransformer(EMBEDDING_MODEL)

    def _encode_sync(self, text: str) -> List[float]:
        vector = self._model.encode(text, normalize_embeddings=True)
        return vector.tolist()
    
    async def get_products_embedding(self, title: str, category_name : str) -> List[float]:
        parts = [f"Категория: {category_name}" if category_name else '', f"Название: {title}" if title else '']
        full_text = '. '.join(p for p in parts if p)
        return await asyncio.to_thread(self._encode_sync, full_text)


embedding_service = EmbeddingService()