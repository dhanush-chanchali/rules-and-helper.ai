#!/bin/sh
# Starts the portal at http://localhost:8000
cd "$(dirname "$0")/backend" || exit 1
# Use the models already downloaded by setup.sh, so the demo works without internet.
export HF_HUB_OFFLINE=1
exec .venv/bin/python -m uvicorn app.main:app --port "${PORT:-8000}"
