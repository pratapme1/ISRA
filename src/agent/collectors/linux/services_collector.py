import logging
from datetime import datetime
from typing import List

from src.agent.collectors.base import Collector, RawDiscoveryRecord, find_command, run_collector_subprocess # type: ignore

class LinuxServicesCollector(Collector):
    def __init__(self) -> None:
        self.logger = logging.getLogger("isra.scan")

    def collector_id(self) -> str:
        return "linux_systemd_services"

    def is_available(self) -> bool:
        return bool(find_command("systemctl"))

    def collect(self) -> List[RawDiscoveryRecord]:
        records: List[RawDiscoveryRecord] = []
        systemctl_path = find_command("systemctl") or ""
        
        if not systemctl_path:
            return records

        try:
            # Get all loaded services
            result = run_collector_subprocess(
                [systemctl_path, "list-units", "--type=service", "--state=loaded", "--no-pager", "--no-legend", "--plain"],
                check=True,
            )
            for line in result.stdout.strip().split('\n'):
                if not line.strip(): continue
                # Example line: ssh.service loaded active running OpenBSD Secure Shell server
                parts = line.split(maxsplit=4)
                if len(parts) < 4: continue
                
                unit_name = parts[0]
                load_state = parts[1]
                active_state = parts[2]
                sub_state = parts[3]
                description = parts[4] if len(parts) > 4 else ""
                
                # We need the ExecStart path to find the real binary
                exec_start = ""
                try:
                    show_res = run_collector_subprocess(
                        [systemctl_path, "show", unit_name, "-p", "ExecStart", "--value"],
                        check=True,
                    )
                    exec_start_out = show_res.stdout.strip()
                    if exec_start_out and exec_start_out.startswith("{ path="):
                        # Parse: { path=/usr/sbin/sshd ; argv[]=/usr/sbin/sshd -D $SSHD_OPTS ; ignore_errors=no ; ... }
                        start_idx = exec_start_out.find("path=")
                        if start_idx != -1:
                            parts_split = exec_start_out.split("path=", 1)
                            if len(parts_split) > 1:
                                value_part = parts_split[1]
                                end_split = value_part.split(";", 1)
                                exec_start = end_split[0].strip()
                except Exception:
                    pass

                record = RawDiscoveryRecord(
                    collector_id=self.collector_id(),
                    device_id="local",
                    platform="linux",
                    raw_name=unit_name,
                    raw_version=None,
                    raw_path=exec_start,
                    install_type_hint="service_backed",
                    raw_metadata={
                        "load_state": load_state,
                        "active_state": active_state,
                        "sub_state": sub_state,
                        "description": description
                    },
                    collected_at=datetime.utcnow()
                )
                records.append(record)
        except Exception as error:
            self.logger.warning("LinuxServicesCollector scan failed: %s", error)
            
        return records
