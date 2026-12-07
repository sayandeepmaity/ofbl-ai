# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**Aamar Sahayak (Suniba AI)** - Django REST API backend for a WhatsApp-based complaint management system for Odisha government services. Users file complaints via WhatsApp, the system uses AI (LLM + RAG) to classify and route them.

## Common Commands

All commands run from `/django_project/`:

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
django-admin compilemessages

# Collect static files
python manage.py collectstatic --noinput

# Start Celery worker (separate terminal)
celery -A django_project worker -l info

# Start Celery beat scheduler (separate terminal)
celery -A django_project beat -S django_celery_beat.schedulers:DatabaseScheduler
```

## Architecture

### Core Stack
- **Django 5.2.6** + Django REST Framework + SimpleJWT auth
- **Celery** with Redis broker for async tasks
- **Qdrant** (localhost:6333) for vector search
- **MongoDB** for conversation logs and embedding cache
- **OpenAI** (GPT-4o, text-embedding-ada-002) for LLM/embeddings
- **S3** for file storage via django-storages

### Key Apps
- `api/` - Main application with models, views, and webhooks
- `accounts/` - Custom User model with phone/designation fields
- `django_project/` - Settings, Celery config, middleware

### Key Models
- `Complaint` - User complaints with location hierarchy (Block→GP→Village) and department classification
- `RAGInputFile` - Document pipeline tracking with status workflow (FILE_RECEIVED→SCHEDULED_FOR_EMBEDDING→INDEXING_COMPLETED)
- `MediaItem` - User-uploaded images linked to complaints
- `ExceptionLog` - Error tracking

### RAG Pipeline (`api/rag_background/`)
Files flow: Google Drive → S3 → OCR/extraction → chunking → translation → embedding → Qdrant indexing

Key files:
- `tasks.py` - Celery tasks for document processing
- `steps.py` - Pipeline steps (chunk, embed, index)
- `qdrant_manager.py` - Vector DB singleton client
- `google_drive_manager.py` - Drive file connector

### WhatsApp Integration
- Webhooks at `/api/whatsapp/webhook/` (Twilio) and `/api/route_mobile/whatsapp/webhook/`
- Route Mobile helper in `api/helpers/route_mobile_helper.py`
- Conversations logged to MongoDB

### Language Support
- English (en) and Odia (or), default Odia
- Translation via OpenAI (primary) or Google Translate (fallback)
- Detection via fast-langdetect with Odia override

## Code Conventions

- **Formatting**: Black (line-length 88, Python 3.11 target)
- **Pre-commit**: Black hook on commit
- **Logging**: Python logging + loguru, correlation IDs via django-guid
- **Decorators**: `@singleton_task` prevents duplicate Celery tasks, `@log_exceptions` for error capture

## External Services Required

- **Redis** - Cache and Celery broker (localhost:6379)
- **Qdrant** - Vector database (localhost:6333)
- **MongoDB** - Conversation/cache storage
- **OpenAI API** - LLM and embeddings
- **AWS S3** - File storage

## Deployment

Production uses systemd services:
- `suniba-ai.service` - Gunicorn (3 workers, Unix socket)
- `celery-worker.service` - Task worker
- `celery-beat.service` - Scheduler

Deploy script: `pull_and_deploy.sh` (git pull → pip install → migrate → reload services)

## Key Resources

- `api/resources/block-gp-village.json` - Geographic hierarchy data
- `api/resources/departments_list.txt` - Government departments
- `api/resources/llm_prompts/` - System prompts for LLM


## More information 
- Use username "claude" and password "claude" to login into the backend.
