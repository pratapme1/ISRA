import os
import signal
import sys
import threading


sys.path.append(os.path.dirname(os.path.abspath(__file__)))

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

from src.agent.core.sync_worker import start_workers


_SHUTDOWN_EVENT = threading.Event()


def _configure_stdio() -> None:
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(line_buffering=True, write_through=True)
            except Exception:
                pass


def _handle_signal(signum, frame):
    print(f"🛑 ISRA Agent received signal {signum}, stopping...", flush=True)
    _SHUTDOWN_EVENT.set()


if __name__ == "__main__":
    _configure_stdio()
    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    print("🚀 ISRA Agent Entry Point Active", flush=True)
    start_workers()

    try:
        while not _SHUTDOWN_EVENT.wait(1):
            pass
    except KeyboardInterrupt:
        _SHUTDOWN_EVENT.set()
