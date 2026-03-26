#!/bin/bash
echo "[*] Initializing ISRA Virtual Environment..."
if [ ! -d ".venv" ]; then
    python3 -m venv .venv
fi

echo "[*] Activating virtual environment..."
source .venv/bin/activate

echo "[*] Installing API dependencies..."
pip install fastapi uvicorn

echo "[*] Starting ISRA Web Dashboard Orchestrator..."
python3 -m uvicorn src.api.server:app --host 0.0.0.0 --port 8000 --reload
