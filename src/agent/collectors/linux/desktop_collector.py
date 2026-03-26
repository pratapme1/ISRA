# pyre-ignore-all-errors
# type: ignore
import os
import glob
from typing import List
from datetime import datetime
from src.agent.collectors.base import Collector, RawDiscoveryRecord

class LinuxDesktopCollector(Collector):
    """Parses application shortcut manifests to catch manually or non-standardly installed GUI applications."""
    def collector_id(self) -> str:
        return "linux_desktop_collector"

    def is_available(self) -> bool:
        return True

    def collect(self) -> List[RawDiscoveryRecord]:
        records: List[RawDiscoveryRecord] = []
        # Since the daemon runs as sudo (root), we must explicitly target /home/*/ instead of ~/
        paths = [
            "/usr/share/applications/**/*.desktop",
            "/home/*/.local/share/applications/**/*.desktop",
            "/var/lib/snapd/desktop/applications/**/*.desktop",
            "/var/lib/flatpak/exports/share/applications/**/*.desktop"
        ]
        
        for template in paths:
            for file_path in glob.glob(template, recursive=True):
                try:
                    name = ""
                    exec_cmd = ""
                    with open(file_path, "r", encoding="utf-8") as f:
                        for line in f:
                            if line.startswith("Name=") and not name:
                                name = line.strip().split("=", 1)[1]
                            elif line.startswith("Exec=") and not exec_cmd:
                                exec_cmd = line.strip().split("=", 1)[1]
                    
                    if name:
                        records.append(RawDiscoveryRecord(
                            collector_id=self.collector_id(),
                            device_id="local",
                            platform="linux",
                            raw_name=name.lower().replace(" ", "-"),
                            raw_version=None, # Usually not in desktop files securely
                            raw_path=file_path,
                            install_type_hint="desktop_gui_app",
                            raw_metadata={"display_name": name, "exec": exec_cmd},
                            collected_at=datetime.utcnow()
                        ))
                except Exception:
                    pass
        return records
