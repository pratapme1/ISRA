import subprocess
import os
from datetime import datetime
from typing import List

from src.agent.collectors.base import Collector, RawDiscoveryRecord # type: ignore

class LinuxFlatpakCollector(Collector):
    def collector_id(self) -> str:
        return "linux_flatpak_collector"

    def is_available(self) -> bool:
        for path in os.environ.get("PATH", "").split(os.pathsep):
            if os.path.exists(os.path.join(path, "flatpak")):
                return True
        return False

    def collect(self) -> List[RawDiscoveryRecord]:
        records: List[RawDiscoveryRecord] = []
        flatpak_path = ""
        for path in os.environ.get("PATH", "").split(os.pathsep):
            check_path = os.path.join(path, "flatpak")
            if os.path.exists(check_path):
                flatpak_path = check_path
                break
        
        if not flatpak_path:
            return records

        try:
            result = subprocess.run(
                [flatpak_path, "list", "--columns=application,version,origin,installation"], 
                capture_output=True, text=True, check=True
            )
            for line in result.stdout.strip().split('\n'):
                if not line.strip(): continue
                parts = line.split('\t')
                
                if len(parts) >= 1:
                    name = parts[0]
                    version = parts[1] if len(parts) > 1 else ""
                    origin = parts[2] if len(parts) > 2 else ""
                    installation = parts[3] if len(parts) > 3 else ""
                    
                    record = RawDiscoveryRecord(
                        collector_id=self.collector_id(),
                        device_id="local",
                        platform="linux",
                        raw_name=name,
                        raw_version=version,
                        raw_path=None,
                        install_type_hint="flatpak_app",
                        raw_metadata={"origin": origin, "installation": installation},
                        collected_at=datetime.utcnow()
                    )
                    records.append(record)
        except Exception:
            pass
            
        return records
