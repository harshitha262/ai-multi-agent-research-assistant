#!/usr/bin/env bash
# ============================================================
# Convenience script: run backend + frontend together for local
# development (without Docker). Requires the virtualenv to already
# have requirements.txt installed.
# ============================================================
set -e

cd "$(dirname "$0")/.."

echo "Initializing database..."
python scripts/init_db.py

echo "Starting FastAPI backend on :8000 ..."
uvicorn backend.main:app --reload --port 8000 &
BACKEND_PID=$!

sleep 2

echo "Starting Streamlit frontend on :8501 ..."
streamlit run frontend/streamlit_app.py --server.port 8501 &
FRONTEND_PID=$!

trap "echo 'Stopping...'; kill $BACKEND_PID $FRONTEND_PID" EXIT

wait
