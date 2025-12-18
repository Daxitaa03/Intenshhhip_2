#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

export PYTHONUNBUFFERED=1

echo "[realtime-ai-backend] Starting FastAPI + WebSocket server on :8000"
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000


