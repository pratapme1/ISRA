import hashlib
import pwd
import uuid
from typing import List, Dict
from datetime import datetime

from src.agent.collectors.base import RawDiscoveryRecord # type: ignore
from src.agent.models import SoftwareArtifact, ServiceArtifact, PersistenceArtifact # type: ignore

class ArtifactNormalizer:
    def __init__(self):
        pass

    def _artifact_role(self, install_type_hint: str, raw_name: str, raw_metadata: dict | None = None) -> str:
        normalized_name = raw_name.lower()
        raw_metadata = raw_metadata or {}

        if install_type_hint == "pip_package":
            if raw_metadata.get("cli_names"):
                return "tool"
            return "library"
        if install_type_hint == "npm_package":
            if raw_metadata.get("bin_names"):
                return "tool"
            return "library"
        if install_type_hint == "cargo_package":
            return "tool"
        if install_type_hint == "portable_binary":
            return "tool"
        if install_type_hint == "desktop_gui_app":
            return "application"
        if install_type_hint == "cron_artifact":
            return "script"
        if install_type_hint.endswith("_package"):
            if normalized_name.startswith("lib") or normalized_name.endswith("-dev"):
                return "library"
            return "application"
        return "application"

    def _stable_artifact_id(self, record: RawDiscoveryRecord, normalized_name: str) -> str:
        fingerprint = "|".join(
            [
                record.platform,
                record.device_id,
                record.install_type_hint,
                normalized_name,
                record.raw_version or "",
                record.raw_path or "",
            ]
        )
        return hashlib.sha256(fingerprint.encode("utf-8")).hexdigest()[:32]

    def _coerce_size_bytes(self, raw_metadata: dict) -> int:
        size_raw = raw_metadata.get(
            "installed_size_kb",
            raw_metadata.get(
                "installed_size_bytes",
                raw_metadata.get("size_bytes", raw_metadata.get("size", "0")),
            ),
        )
        try:
            if isinstance(size_raw, str) and size_raw.isnumeric():
                if "installed_size_kb" in raw_metadata:
                    return int(size_raw) * 1024
                return int(size_raw)
            return int(size_raw)
        except Exception:
            return 0

    def _coerce_install_date(self, raw_metadata: dict) -> str:
        install_raw = raw_metadata.get("install_time", raw_metadata.get("install_date"))
        if install_raw is None:
            return datetime.utcnow().strftime("%Y-%m-%d")

        if isinstance(install_raw, (int, float)):
            return datetime.utcfromtimestamp(int(install_raw)).strftime("%Y-%m-%d")

        install_text = str(install_raw).strip()
        if install_text.isdigit() and len(install_text) >= 9:
            return datetime.utcfromtimestamp(int(install_text)).strftime("%Y-%m-%d")
        return install_text

    def _owner_from_path(self, raw_path: str | None) -> str | None:
        if not raw_path:
            return None
        normalized_path = raw_path.strip()
        if normalized_path.startswith("/home/"):
            parts = normalized_path.split("/")
            if len(parts) >= 3 and parts[2]:
                return parts[2]
        if normalized_path.startswith("/root/"):
            return "root"
        return None

    def _owner_from_uid(self, raw_metadata: dict) -> str | None:
        uid = raw_metadata.get("uid")
        if uid is None:
            return None
        try:
            return pwd.getpwuid(int(uid)).pw_name
        except Exception:
            return str(uid)

    def _install_scope_and_owner(self, record: RawDiscoveryRecord) -> tuple[str, str | None]:
        owner_from_path = self._owner_from_path(record.raw_path)
        owner_from_uid = self._owner_from_uid(record.raw_metadata)
        owner = owner_from_path or owner_from_uid

        if record.install_type_hint in {"apt_package", "rpm_package", "pacman_package", "snap_package"}:
            return "system", "root"

        if record.install_type_hint == "flatpak_app":
            installation = str(record.raw_metadata.get("installation", "")).strip().lower()
            if installation == "user":
                return "user", owner
            return "system", "root"

        if record.raw_path and record.raw_path.startswith("/home/"):
            return "user", owner

        if record.install_type_hint in {"portable_binary", "desktop_gui_app"}:
            if owner and owner != "root":
                return "user", owner
            return "system", owner or "root"

        return "system", owner

    def normalize(self, raw_records: List[RawDiscoveryRecord]) -> Dict[str, list]:
        """Convert raw discovery records into canonical models."""
        software_artifacts = []
        services = []
        persistences = []

        for r in raw_records:
            if r.install_type_hint in ["apt_package", "rpm_package", "pacman_package", "snap_package", "flatpak_app", "portable_binary", "desktop_gui_app", "pip_package", "npm_package", "cargo_package"]:
                # Default safety mapping for confidence scores
                base_confidence = 1.0 if (r.install_type_hint != "portable_binary" and "package" not in r.install_type_hint) else 0.8
                normalized_name = r.raw_name.lower().replace(" ", "-")
                artifact_role = self._artifact_role(r.install_type_hint, r.raw_name, r.raw_metadata)
                size_bytes = self._coerce_size_bytes(r.raw_metadata)
                install_date = self._coerce_install_date(r.raw_metadata)
                install_scope, owner_user = self._install_scope_and_owner(r)

                sa = SoftwareArtifact(
                    artifact_id=self._stable_artifact_id(r, normalized_name),
                    artifact_type=artifact_role,
                    name=r.raw_name,
                    normalized_name=normalized_name,
                    version=r.raw_version,
                    version_normalized=None,
                    publisher=r.raw_metadata.get("publisher", r.raw_metadata.get("maintainer", "Unknown")),
                    platform=r.platform,
                    device_id=r.device_id,
                    install_type=r.install_type_hint,
                    primary_path=r.raw_path,
                    install_scope=install_scope,
                    sha256=None,
                    owner_user=owner_user,
                    status="present",
                    size_bytes=size_bytes,
                    install_date=install_date,
                    confidence_score=base_confidence,
                    risk_level="low", # Policy engine will override this
                    first_seen=r.collected_at,
                    last_seen=r.collected_at,
                    scan_timestamp=datetime.utcnow(),
                    artifact_role=artifact_role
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
