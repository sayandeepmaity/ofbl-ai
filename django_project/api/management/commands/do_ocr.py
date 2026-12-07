from concurrent.futures import ThreadPoolExecutor, as_completed
from django.conf import settings
from django.core.management.base import BaseCommand
import json
import logging
import os
import random

from api.models import RAGInputFile
from api.rag_background.steps import chunking_and_embedding_to_db


def process_item(item):
    try:
        rag_input_file = RAGInputFile.objects.get(id=item["rag_input_file_id"])
        if rag_input_file.status == "SCHEDULED_FOR_EMBEDDING":
            chunking_and_embedding_to_db(rag_input_file)
            rag_input_file.update_status("INDEXING_COMPLETED")
    except Exception as e:
        logging.exception(e)


class Command(BaseCommand):
    help = "Run OCR and embedding for scheduled RAGInputFile records listed in messages.json"

    def handle(self, *args, **kwargs):
        messages_path = os.path.join(
            settings.BASE_DIR, "api", "management", "commands", "messages.json"
        )
        with open(messages_path, "r") as f:
            data = json.load(f)
        random.shuffle(data)

        with ThreadPoolExecutor(max_workers=6) as executor:
            futures = []
            for item in reversed(data):
                futures.append(executor.submit(process_item, item))

            for future in as_completed(futures):
                try:
                    future.result()
                except Exception as e:
                    logging.exception(e)
