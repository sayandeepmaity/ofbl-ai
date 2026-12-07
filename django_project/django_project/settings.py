from datetime import timedelta
import os
from pathlib import Path
import sys

import environ

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")
os.environ["CHROMA_TELEMETRY"] = "False"
os.environ["ANONYMIZED_TELEMETRY"] = "False"

# Application definition

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "django_celery_beat",
    "corsheaders",
    "storages",
    'django_guid',
    "accounts",
    "api",
    "api.rag_background",
]

MIDDLEWARE = [
    "django_guid.middleware.guid_middleware",
    "django_project.middlewares.request_logging_middleware.RequestMonitoringMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "django_project.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# todo: configure CORS_ALLOWED_ORIGINS in production via .env

WSGI_APPLICATION = "django_project.wsgi.application"

# Password validation
# https://docs.djangoproject.com/en/5.2/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

# Internationalization
# https://docs.djangoproject.com/en/5.2/topics/i18n/

LANGUAGE_CODE = "en-us"

TIME_ZONE = "Asia/Kolkata"

USE_I18N = True

USE_TZ = True

# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.2/howto/static-files/

STATIC_URL = "/static/"
MEDIA_URL = "/media/"
STATIC_ROOT = env.str("STATIC_ROOT", default=os.path.join(BASE_DIR, "static"))
MEDIA_ROOT = os.path.join(BASE_DIR, "media")

REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",  # Require auth by default
    ],
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(hours=8),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_USER_MODEL = "accounts.User"

LANGUAGES = [
    ("en", "English"),
    ("or", "Odia"),
]
LOCALE_PATHS = [
    BASE_DIR / "locale",
]

DEFAULT_LANGUAGE = "or"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    'filters': {
        'correlation_id': {
            '()': 'django_guid.log_filters.CorrelationId'
        },
        "escape_newlines": {
            "()": "api.helpers.logging_filters.EscapeNewlinesFilter",
        },
    },
    "handlers": {
        'console': {
            "level": "DEBUG",
            'class': 'logging.StreamHandler',
            'formatter': 'medium',
            'filters': ['correlation_id', 'escape_newlines'],
            "stream": sys.stdout,
        },
    },
    'formatters': {
        'medium': {
            'format': '%(levelname)s %(asctime)s [%(correlation_id)s] %(name)s %(message)s'
        }
    },
    "root": {
        "handlers": ["console"],
        "level": "INFO",
    },
    "loggers": {
        "django": {
            "handlers": ["console"],
            "level": "ERROR",
            "propagate": True,
        },
        "django.request": {
            "handlers": ["console"],
            "level": "ERROR",
            "propagate": False,
        },
    },
}

# environment variables
DEBUG = env.bool("DEBUG", default=False)
SECRET_KEY = env.str("SECRET_KEY")
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=[])
SITE_BASE_URL = env.str("SITE_BASE_URL", default="http://localhost:8000")

CORS_ALLOW_ALL_ORIGINS = env.bool("CORS_ALLOW_ALL_ORIGINS", default=DEBUG)
CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=[])

SESSION_COOKIE_SECURE = env.bool("SESSION_COOKIE_SECURE", default=False)
CSRF_COOKIE_SECURE = env.bool("CSRF_COOKIE_SECURE", default=False)
SECURE_PROXY_SSL_HEADER = env.tuple("SECURE_PROXY_SSL_HEADER", default=())

DJANGO_GUID = {
    'GUID_HEADER_NAME': 'Correlation-ID',
    'VALIDATE_GUID': True,
    'RETURN_HEADER': True,
    'EXPOSE_HEADER': True,
    'INTEGRATIONS': [],
    'IGNORE_URLS': [],
    'UUID_LENGTH': 32,
}

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.path.join(BASE_DIR, "db.sqlite3"),
    }
}
REDIS_APP_URL = env.str("REDIS_APP_URL", default="redis://localhost:6379/0")

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": env.str("REDIS_CACHE_URL", default="redis://127.0.0.1:6379/1"),
    }
}

# Celery
CELERY_BROKER_URL = env.str("CELERY_BROKER_URL", default="redis://localhost:6379/0")
CELERY_RESULT_BACKEND = env.str(
    "CELERY_RESULT_BACKEND", default="redis://localhost:6379/0"
)
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = "Asia/Kolkata"


class MONGO:
    URI = env.str("MONGO_URI", default="mongodb://localhost:27017/")
    DB_NAME = env.str("MONGO_DB_NAME", default="ofbl_ai")


class ROUTE_MOBILE:
    USERNAME = env.str("ROUTE_MOBILE_USERNAME", default="")
    PASSWORD = env.str("ROUTE_MOBILE_PASSWORD", default="")
    BASE_URL = env.str("ROUTE_MOBILE_BASE_URL", default="https://apis.rmlconnect.net")


_raw_gcp_creds_path = env.str("GOOGLE_DRIVE_CREDENTIALS_PATH", default="")
if _raw_gcp_creds_path and not os.path.isabs(_raw_gcp_creds_path):
    _resolved_gcp_creds_path = str(BASE_DIR / _raw_gcp_creds_path)
else:
    _resolved_gcp_creds_path = _raw_gcp_creds_path


class GOOGLE_DRIVE_CONNECTOR:
    CONNECTOR_ID = env.str("GOOGLE_DRIVE_CONNECTOR_ID", default="default")
    ROOT_FOLDER_ID = env.list("GOOGLE_DRIVE_FOLDER_ID", default=[])
    CREDENTIALS_PATH = _resolved_gcp_creds_path


# RAG specific settings
class RAG:
    QUEUE_CHUNKING_AND_EMBEDDING = "chunking_and_embedding"
    CITATION_SCORE_THRESHOLD = env.float("RAG_CITATION_SCORE_THRESHOLD", default=0.6)
    OCR_ENABLED = env.bool("OCR_ENABLED", default=True)


class WHATSAPP:
    ENABLE_SENDING_MESSAGES = env.bool("WHATSAPP_ENABLE_SENDING_MESSAGES", default=True)


class QDRANT:
    URL = env.str("QDRANT_URL", default="http://localhost:6333")
    API_KEY = env.str("QDRANT_API_KEY", default="")
    COLLECTION_NAME = env.str("QDRANT_COLLECTION_NAME", default="rag_docs")


class OPENAI:
    API_KEY = env.str("OPENAI_API_KEY", default="")
    LLM_MODEL = env.str("LLM_MODEL", default="gpt-4o")


class RABBITMQ:
    USER = env.str("RABBITMQ_USER", default="guest")
    PASSWORD = env.str("RABBITMQ_PASSWORD", default="guest")
    HOST = env.str("RABBITMQ_HOST", default="localhost")
    PORT = env.int("RABBITMQ_PORT", default=5672)


class EMBEDDINGS:
    MODEL = env.str("EMBEDDING_MODEL", default="text-embedding-3-small")
    CLASS = env.str("EMBEDDING_CLASS", default="OpenAIEmbeddings")
    SIZE = env.int("EMBEDDING_SIZE", default=1536)


class S3:
    BUCKET_NAME = env.str("S3_BUCKET_NAME", default="")
    REGION = env.str("AWS_DEFAULT_REGION", default="ap-south-1")
    ACCESS_KEY = env.str("AWS_ACCESS_KEY_ID", default="")
    SECRET_KEY = env.str("AWS_SECRET_ACCESS_KEY", default="")


class ALERTS:
    NTFY_TOPIC_NAME = env.str("NTFY_TOPIC_NAME", default="")
    TITLE_PREFIX = env.str("ALERT_TITLE_PREFIX", default="OFBL AI")


# AWS S3 settings
AWS_ACCESS_KEY_ID = S3.ACCESS_KEY
AWS_SECRET_ACCESS_KEY = S3.SECRET_KEY
AWS_STORAGE_BUCKET_NAME = S3.BUCKET_NAME
AWS_S3_REGION_NAME = S3.REGION
AWS_QUERYSTRING_AUTH = True

_DEFAULT_STORAGE_BACKEND = (
    "storages.backends.s3boto3.S3Boto3Storage"
    if S3.BUCKET_NAME
    else "django.core.files.storage.FileSystemStorage"
)

STORAGES = {
    "default": {
        "BACKEND": _DEFAULT_STORAGE_BACKEND,
    },
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}


class CHAT:
    SESSION_TIMEOUT_SECONDS = 3600


class TESTERS:
    PHONE_NUMBERS = env.list("TESTERS_PHONE_NUMBERS", default=[])


# Forgot password contact settings
FORGOT_PASSWORD_CONTACT_EMAIL = env.str("FORGOT_PASSWORD_CONTACT_EMAIL", default="admin@example.com")
FORGOT_PASSWORD_CONTACT_PHONE = env.str("FORGOT_PASSWORD_CONTACT_PHONE", default="")
FORGOT_PASSWORD_MESSAGE = env.str("FORGOT_PASSWORD_MESSAGE", default="Contact administrator to reset password.")
