import json
import os
from typing import List
from datetime import datetime
import logging

# pyre-ignore-all-errors
# type: ignore
from src.agent.collectors.base import RawDiscoveryRecord
from src.agent.collectors.base import Collector, find_command, run_collector_subprocess

class LinuxNpmCollector(Collector):
    """Discovers global node_modules managed by NPM."""

    def __init__(self) -> None:
        self.logger = logging.getLogger("isra.scan")
    
    def collector_id(self) -> str:
        return "linux_npm_collector"
        
    def is_available(self) -> bool:
        return bool(find_command("npm"))

    def _read_json(self, command: List[str]) -> dict:
        result = run_collector_subprocess(command, check=True)
        return json.loads(result.stdout)

    def _publisher_from_package_json(self, package_json: dict) -> str | None:
        author = package_json.get("author")
        if isinstance(author, dict):
            return author.get("name")
        if isinstance(author, str):
            return author.strip() or None
        maintainers = package_json.get("maintainers")
        if isinstance(maintainers, list) and maintainers:
            first = maintainers[0]
            if isinstance(first, dict):
                return first.get("name")
            if isinstance(first, str):
                return first.strip() or None
        return None

    def _normalized_bin_map(self, package_json: dict, package_name: str) -> dict[str, str]:
        raw_bin = package_json.get("bin")
        if isinstance(raw_bin, str):
            simple_name = package_name.split("/")[-1]
            return {simple_name: raw_bin}
        if isinstance(raw_bin, dict):
            return {str(name): str(path) for name, path in raw_bin.items()}
        return {}

    def collect(self) -> List[RawDiscoveryRecord]:
        records = []
        try:
            npm_path = find_command("npm")
            if not npm_path:
                return records
            payload = self._read_json([npm_path, "list", "-g", "--depth=0", "--json"])
            dependencies = payload.get("dependencies", {})
            root_path = run_collector_subprocess([npm_path, "root", "-g"], check=True).stdout.strip()
            prefix_path = run_collector_subprocess([npm_path, "prefix", "-g"], check=True).stdout.strip()
            bin_dir = os.path.join(prefix_path, "bin")
            
            for name, metadata in dependencies.items():
                version = metadata.get("version")
                package_path = os.path.join(root_path, *name.split("/"))
                package_json_path = os.path.join(package_path, "package.json")
                package_json = {}
                if os.path.exists(package_json_path):
                    try:
                        with open(package_json_path, "r", encoding="utf-8") as package_file:
                            package_json = json.load(package_file)
                    except Exception:
                        package_json = {}

                bin_map = self._normalized_bin_map(package_json, name)
                bin_names = sorted(bin_map.keys())
                bin_paths = {
                    bin_name: os.path.join(bin_dir, bin_name)
                    for bin_name in bin_names
                    if os.path.exists(os.path.join(bin_dir, bin_name))
                }
                record_path = next(iter(bin_paths.values()), package_path if os.path.isdir(package_path) else None)
                records.append(RawDiscoveryRecord(
                    collector_id=self.collector_id(),
                    device_id="local",
                    platform="linux",
                    raw_name=name.lower(),
                    raw_version=version,
                    raw_path=record_path,
                    install_type_hint="npm_package",
                    raw_metadata={
                        **metadata,
                        "package_name": name,
                        "package_path": package_path,
                        "publisher": self._publisher_from_package_json(package_json),
                        "bin_names": bin_names,
                        "bin_paths": bin_paths,
                        "bin_dir": bin_dir,
                    },
                    collected_at=datetime.utcnow()
                ))
        except Exception as error:
            self.logger.warning("LinuxNpmCollector scan failed: %s", error)
            
        return records
