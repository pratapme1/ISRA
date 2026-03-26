import os
from datetime import datetime
from typing import List

from src.agent.collectors.base import Collector, RawDiscoveryRecord # type: ignore # type: ignore

class LinuxCronCollector(Collector):
    def collector_id(self) -> str:
        return "linux_cron_collector"

    def is_available(self) -> bool:
        return os.path.exists("/etc/crontab")

    def collect(self) -> List[RawDiscoveryRecord]:
        records = []
        cron_files = ["/etc/crontab"]
        
        # Add cron.d files
        if os.path.exists("/etc/cron.d"):
            for f in os.listdir("/etc/cron.d"):
                cron_files.append(os.path.join("/etc/cron.d", f))

        for cron_file in cron_files:
            if not os.path.isfile(cron_file):
                continue
                
            try:
                with open(cron_file, 'r') as f:
                    lines = f.readlines()
                    
                for line in lines:
                    line = line.strip()
                    if not line or line.startswith('#') or line.startswith('='):
                        continue
                        
                    parts = line.split()
                    if len(parts) >= 7: # min length min hr dom mon dow user cmd
                        schedule = f"{parts[0]} {parts[1]} {parts[2]} {parts[3]} {parts[4]}"
                        user = parts[5]
                        command = ""
                        for j in range(6, len(parts)):
                            command += parts[j] + " "
                        command = command.strip()
                        
                        record = RawDiscoveryRecord(
                            collector_id=self.collector_id(),
                            device_id="local",
                            platform="linux",
                            raw_name=f"cron_{os.path.basename(cron_file)}",
                            raw_version=None,
                            raw_path=command,
                            install_type_hint="cron_artifact",
                            raw_metadata={
                                "schedule": schedule,
                                "run_as": user,
                                "source_file": cron_file
                            },
                            collected_at=datetime.utcnow()
                        )
                        records.append(record)
            except Exception:
                pass
                
        return records
