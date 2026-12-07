# CLAUDE.md

This file provides guidance when working with this repository.

## Project Overview

**OFBL AI — Ordnance Factory Badmal AI Platform** (`git@github.com:sayandeepmaity/ofbl-ai.git`).

This repository currently retains the baseline Django REST API, Celery, Qdrant RAG, MongoDB, AWS S3, and React frontend architecture (originally forked and migrated cleanly for independent development under Ordnance Factory Badmal, target deployment directory `/opt/ofbl-ai`).

## Common Commands

All Django commands run from `ofbl-ai/django_project/`:

```bash
# Development server
python manage.py runserver

# Run tests
pytest

# Format code (Black)
black .

# Run migrations
python manage.py migrate

# Create new migrations
python manage.py makemigrations

# Compile i18n messages
python manage.py compilemessages

# Collect static files
python manage.py collectstatic --noinput

# Start Celery worker (separate terminal)
celery -A ofbl_ai worker -l info

# Start Celery beat scheduler (separate terminal)
celery -A ofbl_ai beat -S django_celery_beat.schedulers:DatabaseScheduler
```

Frontend commands run from `ofbl-ai/ui/web/ofbl-ai/`:

```bash
npm run dev
npm run lint
npm run build
```

## Architecture

### Core Stack
- **Django 5.2.6** + Django REST Framework + SimpleJWT auth
- **Celery** with Redis broker for async tasks
- **Qdrant** (`QDRANT_URL`, default `http://localhost:6333`) for vector search
- **MongoDB** (`MONGO_URI`, `MONGO_DB_NAME`) for conversation logs and embedding/OCR/translation caches
- **OpenAI** (`LLM_MODEL`, `EMBEDDING_MODEL`) for LLM and embeddings
- **AWS S3** for file storage via `django-storages`

### Key Modules
- `django_project/ofbl_ai/` — Settings, URLs, WSGI/ASGI, Celery app, middleware, ntfy utilities
- `django_project/api/` — Models, views, webhooks, permissions, RAG pipeline
- `django_project/accounts/` — Custom `User`, `Role`, and `UserRole` models
- `ui/web/ofbl-ai/` — React + Vite + Tailwind frontend

### RAG Pipeline (`api/rag_background/`)
Files flow: Google Drive → S3 → PyMuPDF/Tesseract OCR extraction → chunking → OpenAI translation → embedding → Qdrant indexing

Key files:
- `tasks.py` — Celery tasks (`connector`, `chunking_and_embedding`)
- `steps.py` — Pipeline steps (download, extract, chunk, embed, index)
- `qdrant_manager.py` — Vector DB singleton client
- `google_drive_manager.py` — Drive file connector

### WhatsApp Integration
- Webhooks at `/api/whatsapp/webhook/` (Twilio) and `/api/route_mobile/whatsapp/webhook/` (Route Mobile)
- Route Mobile helper in `api/helpers/route_mobile_helper.py`
- Local testing simulator in `api/temp_chat_routemobile_v2.py` (port `9999`)

## Code Conventions

- **Formatting**: Black (line-length 88, Python 3.11+ target)
- **Pre-commit**: Black hook on commit
- **Logging**: Python logging + `django-guid` correlation IDs (`EscapeNewlinesFilter`)
- **Decorators**: `@singleton_task` prevents duplicate Celery tasks; `@log_exceptions` captures errors to `ExceptionLog`

## External Services Required

- **Redis** — Cache (`db=1`) and Celery broker/chat state (`db=0`)
- **Qdrant** — Vector database (`docker compose up -d`)
- **MongoDB** — Conversation/cache storage (`docker compose up -d`)
- **OpenAI API** — LLM and embeddings
- **AWS S3** — Document and media storage

## Deployment

Production uses systemd services pointing to `/opt/ofbl-ai`:
- `ofbl-ai.service` — Gunicorn (3 workers, `/run/ofbl-ai/gunicorn.socket`, `ofbl_ai.wsgi:application`)
- `celery-worker.service` — Task worker (`celery -A ofbl_ai worker`)
- `celery-beat.service` — Scheduler (`celery -A ofbl_ai beat -S django_celery_beat.schedulers:DatabaseScheduler`)

Deploy script: `django_project/pull_and_deploy.sh` (`git pull` → `pip install` → `migrate` → `compilemessages` → `reload ofbl-ai` → `collectstatic` → `restart celery-worker celery-beat`).
