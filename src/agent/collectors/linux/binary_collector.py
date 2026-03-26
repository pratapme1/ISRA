import os
from datetime import datetime
from typing import List

from src.agent.collectors.base import Collector, RawDiscoveryRecord # type: ignore # type: ignore

class LinuxManualBinaryCollector(Collector):
    def collector_id(self) -> str:
        return "linux_manual_binary_collector"

    def is_available(self) -> bool:
        return True # File system module

    def collect(self) -> List[RawDiscoveryRecord]:
        records = []
        target_dirs = [
            "/opt",
            "/usr/local/bin",
            "/usr/local/sbin"
        ]
        
        # Add user-local paths
        try:
            for d in os.listdir("/home"):
                path = os.path.join("/home", d, ".local", "bin")
                if os.path.isdir(path):
                    target_dirs.append(path)
        except Exception:
            pass

        for d in target_dirs:
            if not os.path.isdir(d):
                continue
                
            for root, dirs, files in os.walk(d):
                # Don't walk too deep to avoid hanging
                if root.count(os.sep) - d.count(os.sep) > 3:
                    dirs.clear()
                    
                for file in files:
                    filepath = os.path.join(root, file)
                    try:
                        if os.path.isfile(filepath) and os.access(filepath, os.X_OK):
                            stat_info = os.stat(filepath)
                            
                            record = RawDiscoveryRecord(
                                collector_id=self.collector_id(),
                                device_id="local",
                                platform="linux",
                                raw_name=file,
                                raw_version=None,
                                raw_path=filepath,
                                install_type_hint="portable_binary",
                                raw_metadata={
                                    "size_bytes": stat_info.st_size,
                                    "uid": stat_info.st_uid,
                                    "gid": stat_info.st_gid
                                },
                                collected_at=datetime.utcnow()
                            )
                            records.append(record)
                    except Exception:
                        pass
                        
        return records
