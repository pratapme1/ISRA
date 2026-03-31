# pyre-ignore-all-errors
# type: ignore
import logging
from datetime import datetime
from typing import List

from src.agent.collectors.base import Collector, RawDiscoveryRecord, find_command, run_collector_subprocess # type: ignore

class LinuxSnapCollector(Collector):
    def __init__(self) -> None:
        self.logger = logging.getLogger("isra.scan")

    def collector_id(self) -> str:
        return "linux_snap_collector"

    def is_available(self) -> bool:
        return bool(find_command("snap"))

    def collect(self) -> List[RawDiscoveryRecord]:
        records: List[RawDiscoveryRecord] = []
        snap_path = find_command("snap") or ""
        
        if not snap_path:
            return records

        try:
            result = run_collector_subprocess([snap_path, "list"], check=True)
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
        except Exception as error:
            self.logger.warning("LinuxSnapCollector scan failed: %s", error)
            
        return records
