import sys
import os

# Ensure src is in the python path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__))))

from src.agent.collectors.linux.package_collector import LinuxPackageCollector # type: ignore
from src.agent.collectors.linux.snap_collector import LinuxSnapCollector # type: ignore
from src.agent.collectors.linux.flatpak_collector import LinuxFlatpakCollector # type: ignore
from src.agent.collectors.linux.services_collector import LinuxServicesCollector # type: ignore
from src.agent.collectors.linux.cron_collector import LinuxCronCollector # type: ignore
from src.agent.collectors.linux.binary_collector import LinuxManualBinaryCollector # type: ignore
from src.agent.collectors.linux.process_collector import LinuxProcessCollector # type: ignore

def test_all():
    collectors = [
        LinuxPackageCollector(),
        LinuxSnapCollector(),
        LinuxFlatpakCollector(),
        LinuxServicesCollector(),
        LinuxCronCollector(),
        LinuxManualBinaryCollector(),
        LinuxProcessCollector()
    ]
    
    total = 0
    print("=== ISRA Discovery Layer Diagnostic ===")
    for c in collectors:
        if c.is_available():
            print(f"[*] Running {c.collector_id()}...")
            records = c.collect()
            print(f"    -> Discovered {len(records)} artifacts.")
            total += len(records)
            
            # Print a sample if we found any
            if records:
                print(f"       Sample: {records[0].raw_name}")
        else:
            print(f"[-] {c.collector_id()} is NOT available on this system.")
    print("=======================================")
    print(f"Total software components found: {total}")

if __name__ == "__main__":
    test_all()
