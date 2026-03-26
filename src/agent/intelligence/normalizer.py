import uuid
from typing import List, Dict
from datetime import datetime

from src.agent.collectors.base import RawDiscoveryRecord # type: ignore
from src.agent.models import SoftwareArtifact, ServiceArtifact, PersistenceArtifact # type: ignore

class ArtifactNormalizer:
    def __init__(self):
        pass

    def normalize(self, raw_records: List[RawDiscoveryRecord]) -> Dict[str, list]:
        """Convert raw discovery records into canonical models."""
        software_artifacts = []
        services = []
        persistences = []

        for r in raw_records:
            if r.install_type_hint in ["package_managed", "snap_package", "flatpak_app", "portable_binary", "desktop_gui_app", "pip_package", "npm_package", "cargo_package"]:
                # Default safety mapping for confidence scores
                base_confidence = 1.0 if (r.install_type_hint != "portable_binary" and "package" not in r.install_type_hint) else 0.8
                
                sa = SoftwareArtifact(
                    artifact_id=str(uuid.uuid4()),
                    artifact_type="application",
                    name=r.raw_name,
                    normalized_name=r.raw_name.lower().replace(" ", "-"),
                    version=r.raw_version,
                    version_normalized=None,
                    publisher=r.raw_metadata.get("publisher", r.raw_metadata.get("maintainer", None)),
                    platform=r.platform,
                    device_id=r.device_id,
                    install_type=r.install_type_hint,
                    primary_path=r.raw_path,
                    install_scope="system",
                    sha256=None,
                    owner_user=None,
                    status="present",
                    confidence_score=base_confidence,
                    first_seen=r.collected_at,
                    last_seen=r.collected_at,
                    scan_timestamp=datetime.utcnow()
                )
                software_artifacts.append(sa)
                
            elif r.install_type_hint == "service_backed":
                svc = ServiceArtifact(
                    service_id=str(uuid.uuid4()),
                    owner_artifact_id="", # Will be mapped in the mapper phase
                    service_name=r.raw_name,
                    display_name=r.raw_metadata.get("description", r.raw_name),
                    binary_path=r.raw_path or "",
                    binary_path_exists=True,
                    startup_mode="auto" if r.raw_metadata.get("load_state") == "loaded" else "manual",
                    current_status="running" if r.raw_metadata.get("active_state") == "active" else "stopped",
                    run_as_account=None,
                    platform=r.platform
                )
                services.append(svc)
                
            elif r.install_type_hint == "cron_artifact":
                pa = PersistenceArtifact(
                    persistence_id=str(uuid.uuid4()),
                    owner_artifact_id="",
                    persistence_type="cron",
                    location=r.raw_metadata.get("source_file", ""),
                    target_path=r.raw_path,
                    target_exists=True,
                    enabled=True,
                    run_as=r.raw_metadata.get("run_as", None),
                    schedule=r.raw_metadata.get("schedule", None),
                    status="active"
                )
                persistences.append(pa)
                
            elif r.install_type_hint == "process":
                # Raw execution signals will be mapped via UsageEvidence mapping later
                pass

        return {
            "software": software_artifacts,
            "services": services,
            "persistence": persistences
        }
