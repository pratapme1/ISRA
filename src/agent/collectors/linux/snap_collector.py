# pyre-ignore-all-errors
# type: ignore
import subprocess
import os
from datetime import datetime
from typing import List

from src.agent.collectors.base import Collector, RawDiscoveryRecord # type: ignore

class LinuxSnapCollector(Collector):
    def collector_id(self) -> str:
        return "linux_snap_collector"

    def is_available(self) -> bool:
        for path in os.environ.get("PATH", "").split(os.pathsep):
            if os.path.exists(os.path.join(path, "snap")):
                return True
        return False

    def collect(self) -> List[RawDiscoveryRecord]:
        records: List[RawDiscoveryRecord] = []
        snap_path = ""
        for path in os.environ.get("PATH", "").split(os.pathsep):
            check_path = os.path.join(path, "snap")
            if os.path.exists(check_path):
                snap_path = check_path
                break
        
        if not snap_path:
            return records

        try:
            result = subprocess.run([snap_path, "list"], capture_output=True, text=True, check=True)
            lines = result.stdout.strip().split('\n')
            if len(lines) <= 1:
                return records
            
            # Skip header
            for i in range(1, len(lines)):
                line = lines[i]
                if not line.strip(): continue
                # Name, Version, Rev, Tracking, Publisher, Notes
                parts = line.split()
                if len(parts) >= 3:
                    name = parts[0]
                    version = parts[1]
                    publisher = parts[4] if len(parts) >= 5 else "unknown"
                    
                    record = RawDiscoveryRecord(
                        collector_id=self.collector_id(),
                        device_id="local",
                        platform="linux",
                        raw_name=name,
                        raw_version=version,
                        raw_path=f"/snap/{name}/current",
                        install_type_hint="snap_package",
                        raw_metadata={"publisher": publisher},
                        collected_at=datetime.utcnow()
                    )
                    records.append(record)
        except Exception:
            pass
            
        return records
