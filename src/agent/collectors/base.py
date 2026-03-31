import os
import shutil
import subprocess
from abc import ABC, abstractmethod
from typing import Any, List, Optional
from dataclasses import dataclass
from datetime import datetime

@dataclass
class RawDiscoveryRecord:
    collector_id: str
    device_id: str
    platform: str               # "windows" | "linux"
    raw_name: str
    raw_version: Optional[str]
    raw_path: Optional[str]
    install_type_hint: str      # Collector's best guess at install type
    raw_metadata: dict          # All additional fields collector captured
    collected_at: datetime


DEFAULT_COMMAND_PATH = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
DEFAULT_COMMAND_LOCALE = "C.UTF-8"


def find_command(command: str) -> Optional[str]:
    search_path = os.environ.get("PATH") or DEFAULT_COMMAND_PATH
    return shutil.which(command, path=search_path)


def collector_subprocess_env() -> dict[str, str]:
    env = os.environ.copy()
    env["PATH"] = env.get("PATH") or DEFAULT_COMMAND_PATH
    env.setdefault("LANG", DEFAULT_COMMAND_LOCALE)
    env.setdefault("LC_ALL", DEFAULT_COMMAND_LOCALE)
    # PyInstaller adjusts dynamic-library lookup for the bundled runtime.
    # External host binaries like rpm/systemctl must not inherit those paths.
    original_ld_library_path = env.pop("LD_LIBRARY_PATH_ORIG", None)
    if original_ld_library_path is not None:
        env["LD_LIBRARY_PATH"] = original_ld_library_path
    else:
        env.pop("LD_LIBRARY_PATH", None)
    env.pop("PYTHONHOME", None)
    env.pop("PYTHONPATH", None)
    env.pop("_PYI_APPLICATION_HOME_DIR", None)
    env.pop("_MEIPASS2", None)
    return env


def run_collector_subprocess(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
    params = dict(kwargs)
    params.setdefault("capture_output", True)
    params.setdefault("text", True)
    params.setdefault("encoding", "utf-8")
    params.setdefault("errors", "replace")
    params.setdefault("env", collector_subprocess_env())
    return subprocess.run(command, **params)

class Collector(ABC):
    @abstractmethod
    def collector_id(self) -> str:
        raise NotImplementedError()

    @abstractmethod
    def is_available(self) -> bool:
        """Return True if this collector can run on the current device."""
        raise NotImplementedError()

    @abstractmethod
    def collect(self) -> List[RawDiscoveryRecord]:
        """Execute discovery and return raw records."""
        raise NotImplementedError()
