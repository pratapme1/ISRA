import os
from datetime import datetime
from typing import List

from src.agent.collectors.base import Collector, RawDiscoveryRecord # type: ignore

class LinuxProcessCollector(Collector):
    def collector_id(self) -> str:
        return "linux_process_collector"

    def is_available(self) -> bool:
        return os.path.isdir("/proc")

    def collect(self) -> List[RawDiscoveryRecord]:
        records = []
        try:
            for pid_dir in os.listdir("/proc"):
                if not pid_dir.isdigit():
                    continue
                    
                exe_path = os.path.join("/proc", pid_dir, "exe")
                cmd_path = os.path.join("/proc", pid_dir, "cmdline")
                
                try:
                    if os.path.exists(exe_path):
                        real_exe = os.readlink(exe_path)
                        
                        cmdline = ""
                        if os.path.exists(cmd_path):
                            with open(cmd_path, 'r') as f:
                                # /proc/cmdline values are null separated
                                cmdline = f.read().replace('\0', ' ')
                                
                        record = RawDiscoveryRecord(
                            collector_id=self.collector_id(),
                            device_id="local",
                            platform="linux",
                            raw_name=os.path.basename(real_exe),
                            raw_version=None,
                            raw_path=real_exe,
                            install_type_hint="process",
                            raw_metadata={
                                "pid": pid_dir,
                                "cmdline": cmdline
                            },
                            collected_at=datetime.utcnow()
                        )
                        records.append(record)
                except Exception:
                    continue
        except Exception:
            pass
            
        return records
