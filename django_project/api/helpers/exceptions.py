import json
import logging
import traceback

from django_guid import get_guid

from api.models import ExceptionLog


class AppException(Exception):
    """Custom exception for chat-related errors."""

    def __init__(self, error_code, http_status, message):
        self.error_code = error_code
        self.http_status = http_status
        self.message = message
        super().__init__(message)


class RouteMobileException(Exception):
    pass


def log_exception(exc, extra_data=None):
    logging.exception(exc)
    try:
        kwargs = {
            "exception_type": type(exc).__name__,
            "exception_message": str(exc),
            "traceback": ''.join(traceback.format_exception(type(exc), exc, exc.__traceback__)),
            "request_path": None,
        }
        if not extra_data:
            extra_data = dict()
        extra_data['guid'] = get_guid()

        if extra_data:
            kwargs['extra_data'] = json.dumps(extra_data)

        ExceptionLog.objects.create(
            **kwargs
        )
    except Exception as e:
        logging.error(f"Fatal error occurred. Wont be logged to db. Details: {e}")
