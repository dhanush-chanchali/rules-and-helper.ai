#!/bin/sh
# One-time setup: Python packages, portal build, local model, document index.
set -e
cd "$(dirname "$0")"
PYTHON="${PYTHON:-python3}"
[ -d backend/.venv ] || "$PYTHON" -m venv backend/.venv
backend/.venv/bin/python -m pip install -q -r backend/requirements.txt
[ -f .env ] || cp .env.example .env
(cd frontend && npm ci && npm run build)
if grep -q '^LLM_PROVIDER=ollama' .env; then
  ollama pull "$(sed -n 's/^LLM_MODEL=//p' .env)"
fi
(cd backend && .venv/bin/python -m app.ingestion)
echo "Setup complete. Start the portal with ./start.sh"
