import threading

from django.conf import settings
from openai import OpenAI

_client = None
_client_lock = threading.Lock()


def get_openai_client() -> OpenAI:
    """Return a lazily initialized OpenAI client configured from Django settings."""
    global _client
    if _client is None:
        with _client_lock:
            if _client is None:
                if not settings.OPENAI.API_KEY:
                    raise RuntimeError("OPENAI_API_KEY is not configured in settings.")
                _client = OpenAI(api_key=settings.OPENAI.API_KEY)
    return _client


class _LazyOpenAIClient:
    """Proxy deferring OpenAI client creation until first attribute access."""

    def __getattr__(self, name):
        return getattr(get_openai_client(), name)


openai_client = _LazyOpenAIClient()
