import subprocess
import json
import uuid
from typing import List
from datetime import datetime

# pyre-ignore-all-errors
# type: ignore
from src.agent.collectors.base import RawDiscoveryRecord
from src.agent.collectors.base import Collector

class LinuxPipCollector(Collector):
    """Discovers global and environment-level python packages utilizing native pip json outputting."""
    
    def collector_id(self) -> str:
        return "linux_pip_collector"
        
    def is_available(self) -> bool:
        try:
            subprocess.run(["pip", "--version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except Exception:
            return False

    def collect(self) -> List[RawDiscoveryRecord]:
        records = []
        try:
            result = subprocess.run(["pip", "list", "--format=json", "--disable-pip-version-check"], 
                                    capture_output=True, text=True, check=True)
            packages = json.loads(result.stdout)
            
            for pkg in packages:
                name = pkg.get("name")
                version = pkg.get("version")
                if name:
                    records.append(RawDiscoveryRecord(
                        collector_id=self.collector_id(),
                        device_id="local",
                        platform="linux",
                        raw_name=name.lower(),
                        raw_version=version,
                        raw_path=None, 
                        install_type_hint="pip_package",
                        raw_metadata=pkg,
                        collected_at=datetime.utcnow()
                    ))
        except Exception as e:
            pass
            
        return records
