import functools

import redis
from pymongo import MongoClient
from datetime import datetime, timezone
import time
import json
import logging

import pika
from celery import shared_task
from django.conf import settings

import api.rag_background.google_drive_manager
from api.exceptions import AppException
from api.helpers.exceptions import log_exception
from api.models import RAGInputFile
from api.rag_background.rabbitmq_manager import RabbitMQHelper
from api.rag_background.steps import chunking_and_embedding_to_db
from pika.exceptions import AMQPError

_rabbit_mq_helper = None
celery_shutdown_requested = False
redis_client = redis.from_url(settings.REDIS_APP_URL, decode_responses=True)


def get_rabbitmq_helper():
    """Return a lazily initialized RabbitMQHelper instance."""
    global _rabbit_mq_helper
    if _rabbit_mq_helper is None:
        _rabbit_mq_helper = RabbitMQHelper()
    return _rabbit_mq_helper


def singleton_task(base_key, timeout):
    """
    Prevents duplicate Celery tasks.
    base_key: a unique name for the function (e.g. "sync_users")
    """

    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            lock_key = f"celery-lock:{base_key}"

            # try acquiring lock
            lock = redis_client.lock(lock_key, timeout=timeout)
            if not lock.acquire(blocking=False):
                return f"Duplicate task prevented: {base_key}"

            try:
                return func(*args, **kwargs)
            finally:
                lock.release()

        return wrapper

    return decorator


@shared_task
@singleton_task("connector", timeout=3600)
def connector():
    logging.info("Starting connector")
    latest_files = set()
    exception_raised = False
    for root_folder_id in settings.GOOGLE_DRIVE_CONNECTOR.ROOT_FOLDER_ID:
        try:
            latest_files.update(api.rag_background.google_drive_manager.index_with_google_drive(root_folder_id))
            logging.info(f"Seen {len(latest_files)} files so far")
        except Exception as e:
            logging.exception(e)
            logging.error(f"Exception occurred. Will move to next item.")
            log_exception(e)
            exception_raised = True

    existing_files = [
        item for item in RAGInputFile.objects.filter(status="INDEXING_COMPLETED")
    ]
    files_to_be_deleted = [
        item for item in existing_files if item.client_file_id not in latest_files
    ]
    logging.info(f"Found {len(files_to_be_deleted)} item for deleting. Sample: {files_to_be_deleted[:5]}")
    logging.info("\n".join([f"File for deletion: {item.id}: {item.path}" for item in files_to_be_deleted]))

    # if an exception was raised, we may think some files no longer exist and may delete them.
    if not exception_raised:
        logging.info(f"Deleting missing files")
        for item in files_to_be_deleted:
            logging.info(f"Deleting {item}")
            item.delete()  # triggers delete signal also which will delete file from s3 and remove from vector index
    else:
        logging.warning(f"An exception was raised while running google drive connector. Won't delete missing files.")

    client = MongoClient(settings.MONGO.URI)
    mongo_db = client[settings.MONGO.DB_NAME]
    mongo_db["unstructured"].update_one(
        {"_id": "main_google_drive_connector_last_execution_time"},
        {"$set": {"time": datetime.now(timezone.utc)}},
        upsert=True,
    )

    logging.info("Connector execution complete")


# @shared_task
# def reindexing_trigger():
#     logging.info("Starting reindexing_trigger")
#     rag_input_files = RAGInputFile.objects.filter(status="REINDEXING_REQUESTED")
#     for item in rag_input_files:
#         steps.save_file_to_rag_storage(
#             filename, file_id, s3_path, last_modified, file_content
#         )
#
#     logging.info("reindexing_trigger execution complete")


@shared_task
def chunking_and_embedding():
    logging.info("Starting chunking_and_embedding")
    continue_to_next_file = True
    count = 0
    remaining_iterations = 2500
    while continue_to_next_file and remaining_iterations > 0:
        remaining_iterations -= 1
        count += 1
        logging.info(f"Loop count: {count}")
        try:
            # a small delay; just in case
            time.sleep(0.3)
            rabbit_mq_helper = get_rabbitmq_helper()
            method_frame, header_frame, body = rabbit_mq_helper.basic_get_one(
                settings.RAG.QUEUE_CHUNKING_AND_EMBEDDING, auto_ack=False
            )
            if not method_frame:
                logging.info(
                    "No message received from chunking_and_embedding. Skipping."
                )
                continue_to_next_file = False
                continue
            else:
                logging.info("Received message from chunking_and_embedding queue")

            logging.info(body)
            body = body.decode("utf-8")
            body = json.loads(body)
            try:
                rag_input_file = RAGInputFile.objects.get(id=body["rag_input_file_id"])
            except RAGInputFile.DoesNotExist as e:
                # todo record exception in model
                logging.exception(e)
                logging.error(
                    f"Tried reading RAGInputFile with id: {body['rag_input_file_id']}."
                    f"But the object does not exist in the DB."
                )
                rabbit_mq_helper.ack(method_frame.delivery_tag)
                continue

            try:
                rag_input_file.update_status("STARTING_EMBEDDING")
                chunking_and_embedding_to_db(rag_input_file=rag_input_file)
                rag_input_file.update_status("INDEXING_COMPLETED")
                rabbit_mq_helper.ack(method_frame.delivery_tag)
                logging.info(f"Indexing of {rag_input_file} completed successfully.")

            except AppException as e:
                logging.exception(e)
                rag_input_file.record_exception(
                    e, status=e.metadata.get("rag_input_file.status", "ERROR")
                )
                rabbit_mq_helper.ack(method_frame.delivery_tag)

            except pika.exceptions.AMQPError as e:
                logging.error(f"Caught a pika exception: {e}. Ending the loop.")
                continue_to_next_file = False
                # todo record exception in model

            except Exception as e:
                logging.exception(e)
                rag_input_file.record_exception(e)
                rabbit_mq_helper.ack(method_frame.delivery_tag)
        except Exception as e:
            logging.exception(e)
            try:
                rabbit_mq_helper.ack(method_frame.delivery_tag)
            except Exception as e:
                logging.warning("Could not nack")
            # todo record exception in model
    logging.info("chunking_and_embedding execution complete")
