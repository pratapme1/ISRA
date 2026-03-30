import os
import glob
from datetime import datetime
from typing import List

from src.agent.collectors.base import Collector, RawDiscoveryRecord # type: ignore # type: ignore

class LinuxManualBinaryCollector(Collector):
    USER_BIN_PATTERNS = (
        ".local/bin",
        ".cargo/bin",
        ".npm/bin",
        ".npm-global/bin",
        ".bun/bin",
        ".deno/bin",
        ".opencode/bin",
        ".local/share/pnpm",
        ".yarn/bin",
        "go/bin",
        ".nvm/versions/node/*/bin",
    )

    def collector_id(self) -> str:
        return "linux_manual_binary_collector"

    def is_available(self) -> bool:
        return True # File system module

    def _target_dirs(self) -> List[str]:
        target_dirs = [
            "/opt",
            "/usr/local/bin",
            "/usr/local/sbin",
        ]

        user_homes = []
        try:
            user_homes.extend(
                os.path.join("/home", entry)
                for entry in os.listdir("/home")
                if os.path.isdir(os.path.join("/home", entry))
            )
        except Exception:
            pass

        if os.path.isdir("/root"):
            user_homes.append("/root")

        for home in user_homes:
            for pattern in self.USER_BIN_PATTERNS:
                full_pattern = os.path.join(home, pattern)
                if "*" in full_pattern:
                    for matched in glob.glob(full_pattern):
                        if os.path.isdir(matched):
                            target_dirs.append(matched)
                elif os.path.isdir(full_pattern):
                    target_dirs.append(full_pattern)

        deduped: List[str] = []
        seen = set()
        for path in target_dirs:
            if path in seen:
                continue
            deduped.append(path)
            seen.add(path)
        return deduped

    def collect(self) -> List[RawDiscoveryRecord]:
        records = []
        target_dirs = self._target_dirs()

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
                                    "gid": stat_info.st_gid,
                                    "real_path": os.path.realpath(filepath),
                                    "source_dir": d,
                                },
                                collected_at=datetime.utcnow()
                            )
                            records.append(record)
                    except Exception:
                        pass
                        
        return records
