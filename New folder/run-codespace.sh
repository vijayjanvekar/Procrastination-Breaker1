#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 -m venv backend/.venv
backend/.venv/bin/python -m pip install -q -r backend/requirements.txt
(cd frontend && npm ci && VITE_API_URL=. npm run build)
cd backend
exec .venv/bin/python -m uvicorn hosted:app --host 0.0.0.0 --port 8000
