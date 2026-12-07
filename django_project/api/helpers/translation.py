import logging
import threading
from typing import Dict, Optional

from django.conf import settings
from google.cloud import translate_v2 as translate

from api.helpers import cache_with_mongo
from api.rag_background.openai_manager import openai_client

_google_translate_client = None
_translate_lock = threading.Lock()


def get_google_translate_client():
    """Return a lazily initialized Google Cloud Translate client."""
    global _google_translate_client
    if _google_translate_client is None:
        with _translate_lock:
            if _google_translate_client is None:
                creds_path = settings.GOOGLE_DRIVE_CONNECTOR.CREDENTIALS_PATH
                if not creds_path:
                    raise RuntimeError(
                        "GOOGLE_DRIVE_CREDENTIALS_PATH is not configured for Google Translate."
                    )
                _google_translate_client = translate.Client.from_service_account_json(
                    creds_path
                )
    return _google_translate_client


def translate_to_english(text, cache_meta_data: Optional[Dict] = None):
    cache_key = cache_with_mongo.deterministic_hash(text)
    cache_value = cache_with_mongo.cache_get(
        f"translation_to_english_using_openai_{settings.OPENAI.LLM_MODEL}",
        cache_key,
    )
    if cache_value:
        logging.info(
            f"Received translated text from cache. Sample: {cache_value['value'][:30]}"
        )
        return cache_value["value"]

    logging.info("Performing translation")
    messages = [
        {
            "role": "system",
            "content": "You are a system which can translate any given text to english."
            "Return only exactly the translated text. No extra prefix or suffix.",
        },
        {"role": "user", "content": f"{text}"},
    ]

    response = openai_client.chat.completions.create(
        model=settings.OPENAI.LLM_MODEL, messages=messages
    )
    data = response.model_dump()
    logging.info(data)
    translated_text = data["choices"][0]["message"]["content"]
    cache_with_mongo.cache_set(
        f"translation_to_english_using_openai_{settings.OPENAI.LLM_MODEL}",
        cache_key,
        translated_text,
        meta_data=cache_meta_data,
    )
    return translated_text


def translate_using_google(text: str, source_language: str, target_language: str):
    result = get_google_translate_client().translate(
        text,
        source_language=source_language,
        target_language=target_language,
        format_="text",
    )
    return result["translatedText"]
