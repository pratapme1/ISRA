import logging
from datetime import datetime
from typing import List

from src.agent.collectors.base import Collector, RawDiscoveryRecord, find_command, run_collector_subprocess # type: ignore

class LinuxPackageCollector(Collector):
    def __init__(self) -> None:
        self.logger = logging.getLogger("isra.scan")

    def collector_id(self) -> str:
        return "linux_package_collector"

    def is_available(self) -> bool:
        """Check if dpkg, rpm, or pacman are available on this system."""
        return any(find_command(command) for command in ("dpkg", "rpm", "pacman"))

    def collect(self) -> List[RawDiscoveryRecord]:
        records: List[RawDiscoveryRecord] = []
        dpkg_path = find_command("dpkg-query") or ""
        
        if dpkg_path:
            records.extend(self._collect_dpkg(dpkg_path))
            
        rpm_path = find_command("rpm") or ""
                
        if rpm_path:
            records.extend(self._collect_rpm(rpm_path))

        pacman_path = find_command("pacman") or ""
                
        if pacman_path:
            records.extend(self._collect_pacman(pacman_path))

        return records

    def _collect_dpkg(self, dpkg_path: str) -> List[RawDiscoveryRecord]:
        records = []
        try:
            # format: Name\tVersion\tStatus\tSize\tMaintainer
            result = run_collector_subprocess(
                [dpkg_path, "-W", "-f=${Package}\\t${Version}\\t${Status}\\t${Installed-Size}\\t${Maintainer}\\n"],
                check=True,
            )
            for line in result.stdout.strip().split('\n'):
                if not line.strip(): continue
                parts = line.split('\t')
                if len(parts) >= 5:
                    package = parts[0]
                    version = parts[1]
                    status = parts[2]
                    size = parts[3]
                    maintainer = parts[4]
                    if "install ok installed" not in status:
                        continue
                    
                    record = RawDiscoveryRecord(
                        collector_id=self.collector_id(),
                        device_id="local",
                        platform="linux",
                        raw_name=package,
                        raw_version=version,
                        raw_path=None,
                        install_type_hint="apt_package",
                        raw_metadata={
                            "status": status,
                            "installed_size_kb": size,
                            "maintainer": maintainer
                        },
                        collected_at=datetime.utcnow()
                    )
                    records.append(record)
        except Exception as error:
            self.logger.warning("LinuxPackageCollector dpkg scan failed: %s", error)
        return records
        
    def _collect_rpm(self, rpm_path: str) -> List[RawDiscoveryRecord]:
        records = []
        try:
            result = run_collector_subprocess(
                [rpm_path, "-qa", "--queryformat", "%{NAME}\\t%{VERSION}-%{RELEASE}\\t%{INSTALLTIME}\\t%{PACKAGER}\\t%{SIZE}\\n"],
                check=True,
            )
            for line in result.stdout.strip().split('\n'):
                if not line.strip(): continue
                parts = line.split('\t')
                if len(parts) >= 5:
                    package = parts[0]
                    version = parts[1]
                    install_time = parts[2]
                    packager = parts[3]
                    size = parts[4]
                    
                    record = RawDiscoveryRecord(
                        collector_id=self.collector_id(),
                        device_id="local",
                        platform="linux",
                        raw_name=package,
                        raw_version=version,
                        raw_path=None,
                        install_type_hint="rpm_package",
                        raw_metadata={
                            "installed_size_bytes": size,
                            "packager": packager,
                            "install_time": install_time
                        },
                        collected_at=datetime.utcnow()
                    )
                    records.append(record)
        except Exception as error:
            self.logger.warning("LinuxPackageCollector rpm scan failed: %s", error)
        return records

    def _collect_pacman(self, pacman_path: str) -> List[RawDiscoveryRecord]:
        records = []
        try:
            result = run_collector_subprocess(
                [pacman_path, "-Q"],
                check=True,
            )
            for line in result.stdout.strip().split('\n'):
                if not line.strip(): continue
                parts = line.split(' ')
                if len(parts) >= 2:
                    package = parts[0]
                    version = parts[1]
                    
                    record = RawDiscoveryRecord(
                        collector_id=self.collector_id(),
                        device_id="local",
                        platform="linux",
                        raw_name=package,
                        raw_version=version,
                        raw_path=None,
                        install_type_hint="pacman_package",
                        raw_metadata={
                            "status": "installed"
                        },
                        collected_at=datetime.utcnow()
                    )
                    records.append(record)
        except Exception as error:
            self.logger.warning("LinuxPackageCollector pacman scan failed: %s", error)
        return records
