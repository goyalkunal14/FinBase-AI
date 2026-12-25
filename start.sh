#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
if [ ! -d .venv ]; then python -m venv .venv; fi
source .venv/bin/activate
python -m pip install -r requirements.txt
echo "Open http://localhost:8001"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
