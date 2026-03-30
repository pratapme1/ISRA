import subprocess
import re
import os
import glob
from typing import List
from datetime import datetime

# pyre-ignore-all-errors
# type: ignore
from src.agent.collectors.base import RawDiscoveryRecord
from src.agent.collectors.base import Collector

class LinuxCargoCollector(Collector):
    """Discovers Rust packages managed globally by Cargo."""

    def _binary_path_for(self, name: str) -> str | None:
        candidate_patterns = [
            f"/home/*/.cargo/bin/{name}",
            f"/root/.cargo/bin/{name}",
        ]
        for pattern in candidate_patterns:
            for path in glob.glob(pattern):
                if os.path.exists(path):
                    return path
        return None
    
    def collector_id(self) -> str:
        return "linux_cargo_collector"
        
    def is_available(self) -> bool:
        try:
            # Check availability gracefully without triggering rustup downloads
            subprocess.run(["cargo", "--version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except Exception:
            return False

    def collect(self) -> List[RawDiscoveryRecord]:
        records = []
        try:
            result = subprocess.run(["cargo", "install", "--list"], capture_output=True, text=True, check=True)
            lines = result.stdout.splitlines()
            
            for line in lines:
                if line.endswith(":") and not line.startswith(" "):
                    # Pattern matches strings like: "ripgrep v13.0.0:"
                    match = re.match(r'^([\w\-]+)\s+v([\d\.]+):$', line.strip())
                    if match:
                        name = match.group(1)
                        version = match.group(2)
                        
                        records.append(RawDiscoveryRecord(
                            collector_id=self.collector_id(),
                            device_id="local",
                            platform="linux",
                            raw_name=name.lower(),
                            raw_version=version,
                            raw_path=self._binary_path_for(name),
                            install_type_hint="cargo_package",
                            raw_metadata={
                                "source": "cargo_install",
                                "cli_names": [name.lower()],
                            },
                            collected_at=datetime.utcnow()
                        ))
        except Exception:
            pass
            
        return records
