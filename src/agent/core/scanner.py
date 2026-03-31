import logging
from typing import List

from src.agent.collectors.base import RawDiscoveryRecord  # type: ignore
from src.agent.collectors.linux.binary_collector import LinuxManualBinaryCollector
from src.agent.collectors.linux.cargo_collector import LinuxCargoCollector
from src.agent.collectors.linux.cron_collector import LinuxCronCollector
from src.agent.collectors.linux.desktop_collector import LinuxDesktopCollector
from src.agent.collectors.linux.flatpak_collector import LinuxFlatpakCollector
from src.agent.collectors.linux.npm_collector import LinuxNpmCollector
from src.agent.collectors.linux.package_collector import LinuxPackageCollector
from src.agent.collectors.linux.pip_collector import LinuxPipCollector
from src.agent.collectors.linux.services_collector import LinuxServicesCollector
from src.agent.collectors.linux.snap_collector import LinuxSnapCollector


def get_all_raw_records() -> List[RawDiscoveryRecord]:
    """Collect the full raw software inventory for the current host."""
    scan_logger = logging.getLogger("isra.scan")
    scan_logger.info("Starting OS-wide software artifact scan...")
    collectors = [
        LinuxPackageCollector(),
        LinuxSnapCollector(),
        LinuxFlatpakCollector(),
        LinuxManualBinaryCollector(),
        LinuxDesktopCollector(),
        LinuxServicesCollector(),
        LinuxCronCollector(),
        LinuxPipCollector(),
        LinuxNpmCollector(),
        LinuxCargoCollector(),
    ]
    raw: List[RawDiscoveryRecord] = []
    for collector in collectors:
        try:
            name = collector.__class__.__name__
            if collector.is_available():
                scan_logger.info("Running %s...", name)
                items = collector.collect()
                scan_logger.info("%s found %d items.", name, len(items))
                raw.extend(items)
            else:
                scan_logger.debug("%s skipped (not available).", name)
        except Exception as error:
            scan_logger.error("Critical failure in %s: %s", collector.__class__.__name__, error)

    scan_logger.info("Completed scan. Total artifacts found: %d", len(raw))
    return raw
