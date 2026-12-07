import threading
import logging
import requests

logger = logging.getLogger(__name__)


def _send_ntfy_sync(topic_name: str, title: str, message: str):
    try:
        requests.post(
            f"https://ntfy.sh/{topic_name}",
            data=message.encode("utf-8"),
            headers={"Title": title},
            timeout=3,
        )
    except Exception as e:
        logger.error("ntfy send failed: %s", e)


def send_ntfy(topic_name: str, title: str, message: str):
    """
    Fire-and-forget ntfy notification.
    Never blocks the request thread.
    """
    logging.info(f"NTFY notification: topic_name: {topic_name}, title: {title}, message: {message}")
    if not topic_name:
        logging.warning("NTFY Topic name is not provided. Skipping message.")
    thread = threading.Thread(
        target=_send_ntfy_sync,
        args=(topic_name, title, message),
        daemon=True,
    )
    thread.start()
