import logging
from typing import List, Union, Optional, Dict
import numpy as np

from api.rag_background.openai_manager import openai_client
from django.conf import settings
from api.helpers import cache_with_mongo


class DummyEmbeddings:
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []  # Important guard
        return [
            np.random.rand(settings.EMBEDDINGS.SIZE).astype(float).tolist()
            for _ in texts
        ]

    def embed_query(self, text: str) -> List[float]:
        return np.random.rand(settings.EMBEDDINGS.SIZE).astype(float).tolist()


class OpenAIEmbeddings:
    CACHE_TYPE = f"openai_embeddings_{settings.EMBEDDINGS.MODEL}"
    CACHE_TTL = None  # never expire

    def embed_documents(
            self,
            texts: List[str],
            batch_size: int = 30,
            cache_meta_data: Optional[Dict] = None
    ) -> List[List[float]]:
        logging.info(f"Received {len(texts)} texts for embedding")
        if not texts:
            return []

        all_embeddings: list[Union[list[float], None]] = []
        missing_indices: list[int] = []
        to_fetch: list[str] = []

        # Step 1: try to get from cache
        for i, text in enumerate(texts):
            key = cache_with_mongo.deterministic_hash(text)
            cached = cache_with_mongo.cache_get(self.CACHE_TYPE, key)
            if cached:
                all_embeddings.append(cached['value'])
            else:
                missing_indices.append(i)
                to_fetch.append(text)
                all_embeddings.append(None)

        logging.info(f"{len(all_embeddings) - len(missing_indices)} found in cache")

        # Step 2: fetch only missing ones
        for i in range(0, len(to_fetch), batch_size):
            batch = to_fetch[i: i + batch_size]
            resp = openai_client.embeddings.create(
                input=batch,
                model=settings.EMBEDDINGS.MODEL,
            )
            new_embeddings = [d.embedding for d in resp.data]

            # Step 3: store in cache
            for text, emb in zip(batch, new_embeddings):
                cache_with_mongo.cache_set(self.CACHE_TYPE, cache_with_mongo.deterministic_hash(text), emb,
                                           self.CACHE_TTL, cache_meta_data)

            # Step 4: put them back in their correct positions
            for j, emb in zip(missing_indices[i: i + len(batch)], new_embeddings):
                all_embeddings[j] = emb

        return all_embeddings

    def embed_query(
            self,
            text: str,
            cache_meta_data: Optional[Dict] = None
    ) -> List[float]:
        key = cache_with_mongo.deterministic_hash(text)
        cached = cache_with_mongo.cache_get(self.CACHE_TYPE, key)
        if cached:
            return cached['value']

        resp = openai_client.embeddings.create(
            input=text,
            model=settings.EMBEDDINGS.MODEL,
        )
        emb = resp.data[0].embedding
        cache_with_mongo.cache_set(self.CACHE_TYPE, key, emb, self.CACHE_TTL, meta_data=cache_meta_data)
        return emb
