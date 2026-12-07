import threading

from django.conf import settings
from qdrant_client import QdrantClient


class QdrantService:
    _instance = None
    _lock = threading.Lock()

    @classmethod
    def get_client(cls) -> QdrantClient:
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    kwargs = {"url": settings.QDRANT.URL, "timeout": 30}
                    if settings.QDRANT.API_KEY:
                        kwargs["api_key"] = settings.QDRANT.API_KEY
                    cls._instance = QdrantClient(**kwargs)
        return cls._instance
