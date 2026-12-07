import logging
from typing import Callable

import pika
from django.conf import settings
from pika import spec

logger = logging.getLogger(__name__)


class RabbitMQHelper:
    """
    Minimal helper for publishing / pulling messages from a single queue.
    Reads connection and queue defaults from Django settings.RABBITMQ_* and settings.RAG.
    """

    def __init__(self):
        logger.info(
            "Connecting to RabbitMQ %s:%s user=%s",
            settings.RABBITMQ.HOST,
            settings.RABBITMQ.PORT,
            settings.RABBITMQ.USER,
        )
        rabbitmq_credentials = pika.PlainCredentials(
            settings.RABBITMQ.USER, settings.RABBITMQ.PASSWORD
        )
        rabbitmq_parameters = pika.ConnectionParameters(
            host=settings.RABBITMQ.HOST,
            port=settings.RABBITMQ.PORT,
            credentials=rabbitmq_credentials,
            heartbeat=600,  # 10 minutes
            blocked_connection_timeout=300,  # 5 minutes
        )
        self._connection = pika.BlockingConnection(rabbitmq_parameters)
        self._channel = self._connection.channel()
        self._channel.confirm_delivery()
        # Queue creation is managed manually; do not declare here

    def close(self):
        try:
            if self._channel and self._channel.is_open:
                self._channel.close()
        except Exception:
            logger.exception("Error closing channel")
        try:
            if self._connection and self._connection.is_open:
                self._connection.close()
        except Exception:
            logger.exception("Error closing connection")

    # --- publishing helpers --- #
    def publish(self, message_body: bytes, queue_name: str):
        message_properties = pika.BasicProperties(
            delivery_mode=spec.PERSISTENT_DELIVERY_MODE
        )
        self._channel.basic_publish(
            exchange="",
            routing_key=queue_name,
            body=message_body,
            properties=message_properties,
            mandatory=True,
        )
        logger.info(
            "Published message to queue=%s size=%d",
            queue_name,
            len(message_body) if message_body else 0,
        )

    # --- consuming / getting helpers --- #
    def basic_get_one(self, queue_name: str, auto_ack: bool = False):
        """
        Synchronous pull: returns (method_frame, header_frame, message_body) or (None, None, None) if empty.
        """
        return self._channel.basic_get(queue=queue_name, auto_ack=auto_ack)

    def ack(self, delivery_tag):
        if self._channel:
            self._channel.basic_ack(delivery_tag=delivery_tag)

    def nack(self, delivery_tag, requeue: bool = True):
        if self._channel:
            self._channel.basic_nack(delivery_tag=delivery_tag, requeue=requeue)

    def consume_forever(
        self,
        callback: Callable[[bytes], None],
        queue_name: str,
        shutdown_requested: Callable,
        prefetch_count: int = 1,
    ):
        """
        Blocking consume loop. callback receives raw message body (bytes).
        Caller should handle KeyboardInterrupt to stop.
        """
        self._channel.basic_qos(prefetch_count=prefetch_count)

        def _on_message(channel, method_frame, message_properties, message_body):
            try:
                callback(message_body)
                channel.basic_ack(delivery_tag=method_frame.delivery_tag)
            except Exception:
                logger.exception("Error while processing message, nack and requeue")
                channel.basic_nack(delivery_tag=method_frame.delivery_tag, requeue=True)

        self._channel.basic_consume(queue=queue_name, on_message_callback=_on_message)
        try:
            logger.info("Starting consume on queue=%s", queue_name)
            self._channel.start_consuming()
        finally:
            try:
                self._channel.stop_consuming()
            except Exception:
                pass
            self.close()

    def declare_queue(self, name):
        self._channel.queue_declare(queue=name, durable=True)
