import subprocess
import json
import importlib.metadata as metadata
from typing import List
from datetime import datetime

# pyre-ignore-all-errors
# type: ignore
from src.agent.collectors.base import RawDiscoveryRecord
from src.agent.collectors.base import Collector

class LinuxPipCollector(Collector):
    """Discovers global and environment-level python packages utilizing native pip json outputting."""
    
    def collector_id(self) -> str:
        return "linux_pip_collector"
        
    def is_available(self) -> bool:
        try:
            subprocess.run(["pip", "--version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except Exception:
            return False

    def collect(self) -> List[RawDiscoveryRecord]:
        records = []
        try:
            result = subprocess.run(["pip", "list", "--format=json", "--disable-pip-version-check"], 
                                    capture_output=True, text=True, check=True)
            packages = json.loads(result.stdout)
            
            for pkg in packages:
                name = pkg.get("name")
                version = pkg.get("version")
                if name:
                    cli_names: List[str] = []
                    package_path = None
                    publisher = None
                    try:
                        distribution = metadata.distribution(name)
                        cli_names = sorted(
                            {
                                entry_point.name
                                for entry_point in distribution.entry_points
                                if entry_point.group == "console_scripts"
                            }
                        )
                        package_path = str(distribution.locate_file(""))
                        publisher = distribution.metadata.get("Author") or distribution.metadata.get("Maintainer")
                    except Exception:
                        pass

                    records.append(RawDiscoveryRecord(
                        collector_id=self.collector_id(),
                        device_id="local",
                        platform="linux",
                        raw_name=name.lower(),
                        raw_version=version,
                        raw_path=package_path,
                        install_type_hint="pip_package",
                        raw_metadata={
                            **pkg,
                            "package_name": name,
                            "publisher": publisher,
                            "cli_names": cli_names,
                        },
                        collected_at=datetime.utcnow()
                    ))
        except Exception:
            pass
            
        return records
