#!/bin/bash
set -euo pipefail

DEPLOY_HOST="${DEPLOY_HOST:?Set DEPLOY_HOST (e.g. user@your-ofbl-server) before deploying}"
APP_DIR="${APP_DIR:-/opt/ofbl-ai}"

printf '\n\n*** DEPLOYING TO %s ***\n\n' "$DEPLOY_HOST"
ssh "$DEPLOY_HOST" "cd ${APP_DIR}/django_project && ./pull_and_deploy.sh"
