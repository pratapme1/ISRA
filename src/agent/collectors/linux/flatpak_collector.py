import logging
from datetime import datetime
from typing import List

from src.agent.collectors.base import Collector, RawDiscoveryRecord, find_command, run_collector_subprocess # type: ignore

class LinuxFlatpakCollector(Collector):
    def __init__(self) -> None:
        self.logger = logging.getLogger("isra.scan")

    def collector_id(self) -> str:
        return "linux_flatpak_collector"

    def is_available(self) -> bool:
        return bool(find_command("flatpak"))

    def collect(self) -> List[RawDiscoveryRecord]:
        records: List[RawDiscoveryRecord] = []
        flatpak_path = find_command("flatpak") or ""
        
        if not flatpak_path:
            return records

        try:
            result = run_collector_subprocess(
                [flatpak_path, "list", "--columns=application,version,origin,installation"], 
                check=True,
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
        except Exception as error:
            self.logger.warning("LinuxFlatpakCollector scan failed: %s", error)
            
        return records
