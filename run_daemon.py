import sys
import os

# Add the current directory to sys.path to allow imports from src
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.api.server import app
from src.agent.core.sync_worker import start_workers
import uvicorn

if __name__ == "__main__":
    print("🚀 ISRA Daemon Entry Point Active", flush=True)
    if os.environ.get("ISRA_ENABLE_AGENT_WORKERS", "").lower() in {"1", "true", "yes"}:
        print("🔄 Starting ISRA agent workers...", flush=True)
        start_workers()
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        log_level="info",
        timeout_graceful_shutdown=10,
    )
