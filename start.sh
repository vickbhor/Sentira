#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONUNBUFFERED=1 SENTIRA_ENABLE_EXPERIMENTAL_CHAT=1
printf '%s\n' 'Supervisor-approved non-personal research demonstration only.'
exec .venv/bin/python -m uvicorn app:app --app-dir backend --host 127.0.0.1 --port 8765
