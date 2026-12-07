import logging
import re
import json
import time
import threading
from datetime import timedelta

import redis
import requests
from django.conf import settings
from django.utils.translation import override, gettext as _gettext
from api.utils import generate_url_short_code
from api.helpers.exceptions import log_exception, RouteMobileException

BASE_URL = settings.ROUTE_MOBILE.BASE_URL
AUTH_TOKEN = None
redis_client = redis.from_url(settings.REDIS_APP_URL, decode_responses=True)


def log_response(prefix, response):
    logging.info(
        f"{prefix} HTTP status code: {response.status_code}, content: {response.text}"
    )


def load_auth_token():
    global AUTH_TOKEN
    response = requests.post(
        BASE_URL + "/auth/v1/login/",
        json={
            "username": settings.ROUTE_MOBILE.USERNAME,
            "password": settings.ROUTE_MOBILE.PASSWORD,
        },
        timeout=5,
    )

    if response.status_code == 201:
        AUTH_TOKEN = response.json()["JWTAUTH"]
        logging.info(f"Auth token for route mobile loaded successfully")
        logging.debug(f"Token: {AUTH_TOKEN}")
        log_response("Whatsapp login successful.", response)

    else:
        log_response("Whatsapp login failed. ", response)


def make_short_url(url: str):
    code = generate_url_short_code(5)
    redis_client.set(f"short-url-{code}", url, ex=timedelta(hours=24))
    base_url = settings.SITE_BASE_URL.rstrip("/")
    return f"{base_url}/api/s/{code}"


def replace_s3_urls(text):
    bucket = settings.S3.BUCKET_NAME
    if not bucket:
        return text

    escaped_bucket = re.escape(bucket)
    # Match virtual-hosted S3 URLs for the configured bucket (with optional region)
    pattern = re.compile(
        rf'https?://{escaped_bucket}\.s3(?:\.[a-z0-9-]+)?\.amazonaws\.com[^\s)\'"]+',
        flags=re.IGNORECASE,
    )

    def replacer(match):
        long_url = match.group(0)
        short_url = make_short_url(long_url)
        logging.info(f"Replacing with short url. Long url: {long_url}, Short URL: {short_url}")
        return short_url

    logging.info(f"Found {len(re.findall(pattern, text))} urls for shortening")
    return pattern.sub(replacer, text)


def fix_text(text):
    replacements = [
        ('iqrodisha', 'igrodisha')
    ]

    for item in replacements:
        text = text.replace(item[0], item[1])

    return text


def send_whatsapp_message(to_number, text, reply_to=None):
    global AUTH_TOKEN

    if not settings.WHATSAPP.ENABLE_SENDING_MESSAGES:
        logging.warning("settings.WHATSAPP.ENABLE_SENDING_MESSAGES is false. Not sending whatsapp message.")
        return


    logging.info(f"Sending whatsapp message. To: {to_number}, Text snippet: {text[:30]}")

    text = replace_s3_urls(text)
    text = fix_text(text)

    data = {
        "phone": f"+{to_number}",
        "text": text,
        "enable_acculync": False,
    }
    if reply_to:
        data["reply_to"] = reply_to

    if AUTH_TOKEN is None:
        load_auth_token()

    response = requests.post(
        BASE_URL + "/wba/v1/messages", json=data, headers={"authorization": AUTH_TOKEN}, timeout=5
    )
    log_response("Whatsapp message send status first try: ", response)

    if response.status_code == 401:
        logging.info(f"Got 401 while sending message. Regenerating token.")
        load_auth_token()

        response = requests.post(
            BASE_URL + "/wba/v1/messages",
            json=data,
            headers={"authorization": AUTH_TOKEN},
            timeout=5,
        )

        log_response("Whatsapp message send status second try: ", response)
        if not (200 <= response.status_code <= 299):
            log_exception(
                RouteMobileException(f"Response HTTP status code: {response.status_code}, Body: {response.text}"))

    elif not (200 <= response.status_code <= 299):
        log_exception(RouteMobileException(f"Response HTTP status code: {response.status_code}, Body: {response.text}"))


def send_typing_indicator(message_id):
    return
    if not settings.WHATSAPP.ENABLE_SENDING_MESSAGES:
        logging.warning("settings.WHATSAPP.ENABLE_SENDING_MESSAGES is false. Not sending typing indicator")
        return

    def _send():
        global AUTH_TOKEN
        data = {
            "messaging_product": "whatsapp",
            "status": "read",
            "message_id": message_id,
            "typing_indicator": {
                "type": "text"
            }
        }

        if AUTH_TOKEN is None:
            load_auth_token()

        response = requests.post(
            BASE_URL + "/wba/management/v1/typing-indicator", json=data, headers={"authorization": AUTH_TOKEN}, timeout=5
        )
        log_response("Whatsapp typing indicator first try: ", response)

        if response.status_code == 401:
            logging.info(f"Got 401 while sending typing indicator. Regenerating token.")
            load_auth_token()

            response = requests.post(
                BASE_URL + "/wba/management/v1/typing-indicator",
                json=data,
                headers={"authorization": AUTH_TOKEN},
                timeout=5,
            )

            log_response("Whatsapp typing indicator send status second try: ", response)

    threading.Thread(target=_send, daemon=True).start()


def send_feedback_interactive_message(to_number: str, language_code: str) -> str | None:
    """Sends interactive feedback buttons. Returns RM message ID or None."""

    # Put some delay while sending feedback message so that the original message reaches first them feedback arrives
    time.sleep(2)
    global AUTH_TOKEN
    if not settings.WHATSAPP.ENABLE_SENDING_MESSAGES:
        return None

    with override(language_code):
        header = _gettext("feedback_question")
        buttons = [
            {"id": "yes",      "title": _gettext("feedback_yes")},
            {"id": "no",       "title": _gettext("feedback_no")},
            {"id": "somewhat", "title": _gettext("feedback_somewhat")},
        ]

    data = {
        "phone": f"+{to_number}",
        "enable_acculync": False,
        "media": {
            "type": "interactive_reply",
            "body": header,
            "button": buttons,
        },
    }

    if AUTH_TOKEN is None:
        load_auth_token()

    response = requests.post(BASE_URL + "/wba/v1/messages", json=data, headers={"authorization": AUTH_TOKEN}, timeout=5)
    log_response("Feedback msg first try:", response)

    if response.status_code == 401:
        load_auth_token()
        response = requests.post(BASE_URL + "/wba/v1/messages", json=data, headers={"authorization": AUTH_TOKEN}, timeout=5)
        log_response("Feedback msg second try:", response)

    if not (200 <= response.status_code <= 299):
        log_exception(RouteMobileException(f"Feedback msg failed: {response.status_code} {response.text}"))
        return None

    try:
        resp_json = response.json()
        logging.info(f"Feedback msg RM response: {resp_json}")
        return resp_json.get("request_id") or resp_json.get("msgid") or resp_json.get("id")
    except Exception:
        logging.warning(f"Could not parse feedback msg ID from: {response.text}")
        return None


def send_template_message(phone: str, template_name: str, body: list):
    """Sends a WhatsApp media template message.

    Args:
        phone: Phone number with country code, e.g. "+918117014347"
        template_name: Template name registered in Route Mobile
        body: List of body variable dicts, e.g. [{"text": "123"}, {"text": "abc"}]
    """
    global AUTH_TOKEN
    if not settings.WHATSAPP.ENABLE_SENDING_MESSAGES:
        logging.warning("settings.WHATSAPP.ENABLE_SENDING_MESSAGES is false. Not sending template message.")
        return

    data = {
        "phone": phone,
        "enable_acculync": False,
        "media": {
            "type": "media_template",
            "template_name": template_name,
            "lang_code": "en",
            "body": body,
        },
    }

    if AUTH_TOKEN is None:
        load_auth_token()

    response = requests.post(BASE_URL + "/wba/v1/messages", json=data, headers={"authorization": AUTH_TOKEN}, timeout=5)
    log_response("Template message first try:", response)

    if response.status_code == 401:
        load_auth_token()
        response = requests.post(BASE_URL + "/wba/v1/messages", json=data, headers={"authorization": AUTH_TOKEN}, timeout=5)
        log_response("Template message second try:", response)

    if not (200 <= response.status_code <= 299):
        log_exception(RouteMobileException(f"Template msg failed: {response.status_code} {response.text}"))
