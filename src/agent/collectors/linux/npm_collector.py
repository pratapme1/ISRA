import subprocess
import json
import uuid
from typing import List
from datetime import datetime

# pyre-ignore-all-errors
# type: ignore
from src.agent.collectors.base import RawDiscoveryRecord
from src.agent.collectors.base import Collector

class LinuxNpmCollector(Collector):
    """Discovers global node_modules managed by NPM."""
    
    def collector_id(self) -> str:
        return "linux_npm_collector"
        
    def is_available(self) -> bool:
        try:
            # We explicitly check for npm access without killing performance
            subprocess.run(["npm", "--version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except Exception:
            return False

    def collect(self) -> List[RawDiscoveryRecord]:
        records = []
        try:
            # Execute npm list global depth 0 returning pure JSON definitions
            result = subprocess.run(["npm", "list", "-g", "--depth=0", "--json"], 
                                    capture_output=True, text=True, check=True)
            payload = json.loads(result.stdout)
            dependencies = payload.get("dependencies", {})
            
            for name, metadata in dependencies.items():
                version = metadata.get("version")
                records.append(RawDiscoveryRecord(
                    collector_id=self.collector_id(),
                    device_id="local",
                    platform="linux",
                    raw_name=name.lower(),
                    raw_version=version,
                    raw_path=None,
                    install_type_hint="npm_package",
                    raw_metadata=metadata,
                    collected_at=datetime.utcnow()
                ))
        except Exception as e:
            pass
            
        return records
