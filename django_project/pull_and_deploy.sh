#!/bin/bash
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/ofbl-ai}"
cd "$APP_DIR"
git pull
source venv/bin/activate
pip install -r django_project/requirements.txt
cd django_project
python manage.py migrate
django-admin compilemessages
sudo systemctl reload ofbl-ai || sudo systemctl reload suniba-ai
python manage.py collectstatic --noinput
sudo systemctl restart celery-worker
sudo systemctl restart celery-beat
