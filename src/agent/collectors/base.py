import os
import shutil
from abc import ABC, abstractmethod
from typing import List, Optional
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


def find_command(command: str) -> Optional[str]:
    search_path = os.environ.get("PATH") or DEFAULT_COMMAND_PATH
    return shutil.which(command, path=search_path)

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
