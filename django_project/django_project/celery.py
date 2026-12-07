from __future__ import absolute_import, unicode_literals

import logging
import os
from celery import Celery

# set default Django settings
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "django_project.settings")

app = Celery("django_project")

# Load config from Django settings with CELERY_ prefix
app.config_from_object("django.conf:settings", namespace="CELERY")

# Auto-discover tasks in installed apps
app.autodiscover_tasks()


@app.task(bind=True)
def debug_task(self):
    logging.info(f"Request: {self.request!r}")


# app.conf.beat_schedule = {
#     "run-connector": {
#         "task": "api.rag_background.tasks.connector",
#         "schedule": 1800.0,  # 30 minutes in seconds
#         # "options": {"queue": "default"},
#     },
#     "run-chunking": {
#         "task": "api.rag_background.tasks.chunking_and_embedding",
#         "schedule": 30.0,
#         # "options": {"queue": "default"},
#     },
# }

# app.conf.task_annotations = {
#     "api.rag_background.tasks.connector": {"rate_limit": "1/s"},
#     "api.rag_background.tasks.chunking_and_embedding": {"rate_limit": "1/s"},
# }

# @app.on_after_finalize.connect
# def run_once(sender, **kwargs):
#
#     # sender.send_task("api.rag_background.tasks.connector")
#     sender.send_task("api.rag_background.tasks.chunking_and_embedding")
