import time
import logging
from django.core.cache import cache
from django.utils.timezone import now
from django.conf import settings
import api.helpers.exceptions
import django_project.utils

WATCHED_VIEW_NAME = "route_mobile_whatsapp_webhook"
COUNT_KEY = "whatsapp_webhook_count"
LAST_NOTIFY_KEY = "whatsapp_webhook_last_notify"


class RequestMonitoringMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start = time.perf_counter()

        # ---------- BEFORE ----------
        logging.info(
            "REQUEST start method=%s path=%s view=%s",
            request.method,
            request.path,
            getattr(request.resolver_match, "view_name", None),
        )

        try:
            response = self.get_response(request)
        except Exception as e:
            api.helpers.exceptions.log_exception(e)
            django_project.utils.send_ntfy(
                settings.ALERTS.NTFY_TOPIC_NAME,
                f"{settings.ALERTS.TITLE_PREFIX} | Django Internal Error",
                f"View: {getattr(request.resolver_match, 'view_name', None)}\n\n"
                f"{str(e)}",
            )
            raise

        duration_ms = (time.perf_counter() - start) * 1000

        # ---------- AFTER ----------
        logging.info(
            "RESPONSE end method=%s path=%s view=%s status=%s duration_ms=%.2f",
            request.method,
            request.path,
            getattr(request.resolver_match, "view_name", None),
            response.status_code,
            duration_ms,
        )

        view_name = getattr(request.resolver_match, "view_name", None)

        # ---------- Hourly request counting ----------
        if view_name == WATCHED_VIEW_NAME:
            count = cache.get(COUNT_KEY, 0) + 1
            cache.set(COUNT_KEY, count, timeout=3600)

            current_hour = now().strftime("%Y-%m-%d %H")
            last_notify = cache.get(LAST_NOTIFY_KEY)

            if last_notify != current_hour:
                django_project.utils.send_ntfy(
                    settings.ALERTS.NTFY_TOPIC_NAME,
                    f"{settings.ALERTS.TITLE_PREFIX} | WhatsApp Webhook Traffic",
                    f"Requests in the last hour: {count}",
                )
                cache.set(LAST_NOTIFY_KEY, current_hour, timeout=3600)

        # ---------- 5xx detection ----------
        if response.status_code >= 500:
            django_project.utils.send_ntfy(
                settings.ALERTS.NTFY_TOPIC_NAME,
                f"{settings.ALERTS.TITLE_PREFIX} | Django 5xx Error",
                f"View: {view_name}\nStatus: {response.status_code}",
            )

        return response

    # noinspection PyMethodMayBeStatic
    def process_exception(self, request, exception):
        """
        Called by Django BEFORE the exception is swallowed.
        """
        try:
            api.helpers.exceptions.log_exception(exception)
        except Exception as log_exc:
            # Logging must never break request handling
            logging.error("Exception logging failed: %s", log_exc)
            logging.exception(log_exc)

        # IMPORTANT:
        # Returning None tells Django:
        # "I did not handle this exception"
        # Django will continue normal 500 handling.
        return None
