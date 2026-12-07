import logging

from qdrant_client.http import models
from django.core.management.base import BaseCommand
from django.conf import settings

from api.rag_background.qdrant_manager import QdrantService


class Command(BaseCommand):
    help = "Perform the one time setup"

    def handle(self, *args, **kwargs):
        qdrant = QdrantService.get_client()
        if not qdrant.collection_exists(settings.QDRANT.COLLECTION_NAME):
            logging.info(f"Creating collection: {settings.QDRANT.COLLECTION_NAME}")
            qdrant.create_collection(
                collection_name=settings.QDRANT.COLLECTION_NAME,
                vectors_config=models.VectorParams(
                    size=settings.EMBEDDINGS.SIZE, distance=models.Distance.COSINE
                ),
            )
        else:
            logging.info(
                f"Collection {settings.QDRANT.COLLECTION_NAME} already exists in qdrant."
            )
