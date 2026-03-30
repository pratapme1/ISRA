import os
import shlex
import shutil
import subprocess
from functools import lru_cache
from typing import Dict, List, Optional, Tuple

from src.agent.collectors.base import RawDiscoveryRecord  # type: ignore
from src.agent.intelligence.normalizer import ArtifactNormalizer  # type: ignore
from src.agent.intelligence.policy import SafetyPolicyEngine  # type: ignore
from src.agent.models import SoftwareArtifact  # type: ignore


INSTALL_TYPE_PRIORITY = {
    "snap_package": 0,
    "flatpak_app": 0,
    "apt_package": 1,
    "rpm_package": 1,
    "pacman_package": 1,
    "cargo_package": 2,
    "portable_binary": 3,
    "desktop_gui_app": 4,
    "pip_package": 5,
    "npm_package": 5,
}

VISIBLE_ARTIFACT_ROLES = {"application", "tool", "remnant"}
SOFTWARE_INSTALL_HINTS = {
    "apt_package",
    "rpm_package",
    "pacman_package",
    "snap_package",
    "flatpak_app",
    "portable_binary",
    "desktop_gui_app",
    "pip_package",
    "npm_package",
    "cargo_package",
}
PACKAGE_MANAGED_INSTALL_TYPES = {"apt_package", "rpm_package", "pacman_package", "snap_package", "flatpak_app"}
PACKAGE_FAMILY_COMPONENT_TOKENS = {
    "addons",
    "bin",
    "common",
    "data",
    "dbg",
    "dbgsym",
    "dev",
    "doc",
    "docs",
    "gtk",
    "icons",
    "locale",
    "locales",
    "l10n",
    "plugins",
    "qt",
    "themes",
}
PACKAGE_FAMILY_COMPONENT_PREFIXES = (
    "addon-",
    "codec-",
    "driver-",
    "icon-",
    "l10n-",
    "locale-",
    "module-",
    "plugin-",
    "plugins-",
    "qt-",
    "theme-",
    "video-",
)


def _priority(artifact: SoftwareArtifact) -> int:
    return INSTALL_TYPE_PRIORITY.get(artifact.install_type, 100)


def _artifact_key(artifact: SoftwareArtifact) -> str:
    return artifact.owner_artifact_id or artifact.normalized_name or artifact.name.lower()


def _safe_run(command: List[str]) -> Optional[str]:
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=False, timeout=5)
    except Exception:
        return None

    if result.returncode != 0:
        return None
    output = result.stdout.strip()
    return output or None


def _parse_exec_command(exec_command: str) -> List[str]:
    if not exec_command:
        return []

    sanitized = exec_command
    for token in ("%U", "%u", "%F", "%f", "%i", "%c", "%k"):
        sanitized = sanitized.replace(token, "")

    try:
        parts = shlex.split(sanitized)
    except ValueError:
        parts = sanitized.split()

    return [part for part in parts if part]


def _resolve_candidate_paths(record: RawDiscoveryRecord) -> List[str]:
    candidates: List[str] = []
    if record.raw_path:
        candidates.append(record.raw_path)

    exec_command = str(record.raw_metadata.get("exec", "")).strip()
    exec_parts = _parse_exec_command(exec_command)
    for part in exec_parts:
        if "=" in part and not part.startswith("/"):
            continue
        if part.startswith("/"):
            candidates.append(part)
            break
        resolved = shutil.which(part)
        if resolved:
            candidates.append(resolved)
            break

    return [candidate for candidate in candidates if candidate]


def _normalize_package_name(name: str) -> str:
    return name.lower().replace(" ", "-")


def _package_family_parent_candidates(name: str) -> List[str]:
    parts = name.split("-")
    if len(parts) < 2:
        return []

    candidates: List[str] = []
    for index in range(1, len(parts)):
        prefix = "-".join(parts[:index]).strip()
        suffix = "-".join(parts[index:]).strip()
        if not prefix or not suffix:
            continue

        suffix_head = parts[index]
        if (
            suffix in PACKAGE_FAMILY_COMPONENT_TOKENS
            or suffix_head in PACKAGE_FAMILY_COMPONENT_TOKENS
            or any(suffix.startswith(component_prefix) for component_prefix in PACKAGE_FAMILY_COMPONENT_PREFIXES)
        ):
            candidates.append(prefix)

    return candidates


@lru_cache(maxsize=2048)
def _resolve_package_owner_name(path: str) -> Optional[str]:
    if not path or not os.path.exists(path):
        return None

    if shutil.which("dpkg-query"):
        output = _safe_run(["dpkg-query", "-S", path])
        if output:
            first_line = output.splitlines()[0]
            package_field = first_line.split(":", 1)[0]
            package_name = package_field.split(",", 1)[0].strip()
            if package_name:
                return _normalize_package_name(package_name)

    if shutil.which("rpm"):
        output = _safe_run(["rpm", "-qf", "--qf", "%{NAME}\n", path])
        if output and "is not owned" not in output.lower():
            return _normalize_package_name(output.splitlines()[0].strip())

    if shutil.which("pacman"):
        output = _safe_run(["pacman", "-Qo", path])
        if output and "is owned by" in output:
            owner_section = output.split(" is owned by ", 1)[1]
            owner_name = owner_section.split(" ", 1)[0].strip()
            if owner_name:
                return _normalize_package_name(owner_name)

    return None


def _bind_owned_components(artifacts: List[SoftwareArtifact], raw_records: List[RawDiscoveryRecord]) -> None:
    package_artifacts = {
        artifact.normalized_name: artifact
        for artifact in artifacts
        if artifact.install_type in PACKAGE_MANAGED_INSTALL_TYPES
    }

    for artifact, record in zip(artifacts, raw_records):
        if artifact.install_type in PACKAGE_MANAGED_INSTALL_TYPES:
            continue

        owner_candidates = []
        if artifact.normalized_name in package_artifacts:
            owner_candidates.append(artifact.normalized_name)

        for candidate_path in _resolve_candidate_paths(record):
            owner_name = _resolve_package_owner_name(candidate_path)
            if owner_name:
                owner_candidates.append(owner_name)

        owner_artifact = None
        for owner_name in owner_candidates:
            owner_artifact = package_artifacts.get(owner_name)
            if owner_artifact and owner_artifact.artifact_id != artifact.artifact_id:
                break
        if owner_artifact is None or owner_artifact.artifact_id == artifact.artifact_id:
            continue

        artifact.owner_artifact_id = owner_artifact.artifact_id
        if artifact.artifact_role in {"application", "tool"}:
            artifact.artifact_role = "component"


def _bind_package_family_components(artifacts: List[SoftwareArtifact]) -> None:
    package_artifacts = {
        artifact.normalized_name: artifact
        for artifact in artifacts
        if artifact.install_type in PACKAGE_MANAGED_INSTALL_TYPES
    }

    for artifact in artifacts:
        if artifact.install_type not in PACKAGE_MANAGED_INSTALL_TYPES:
            continue
        if artifact.owner_artifact_id:
            continue

        for candidate_parent_name in _package_family_parent_candidates(artifact.normalized_name):
            parent_artifact = package_artifacts.get(candidate_parent_name)
            if parent_artifact is None or parent_artifact.artifact_id == artifact.artifact_id:
                continue

            artifact.owner_artifact_id = parent_artifact.artifact_id
            if artifact.artifact_role in {"application", "tool"}:
                artifact.artifact_role = "component"
            break


def _bind_user_tool_components(artifacts: List[SoftwareArtifact], raw_records: List[RawDiscoveryRecord]) -> None:
    cli_owner_by_name: Dict[str, SoftwareArtifact] = {}
    cli_owner_scope: Dict[str, tuple[str | None, str | None]] = {}

    for artifact, record in zip(artifacts, raw_records):
        if artifact.install_type == "npm_package":
            aliases = [str(name).lower() for name in record.raw_metadata.get("bin_names", [])]
        elif artifact.install_type == "pip_package":
            aliases = [str(name).lower() for name in record.raw_metadata.get("cli_names", [])]
        elif artifact.install_type == "cargo_package":
            aliases = [artifact.name.lower()]
        else:
            aliases = []

        for alias in aliases:
            if not alias:
                continue
            existing = cli_owner_by_name.get(alias)
            if existing and _priority(existing) <= _priority(artifact):
                continue
            cli_owner_by_name[alias] = artifact
            cli_owner_scope[alias] = (artifact.install_scope, artifact.owner_user)

    for artifact, record in zip(artifacts, raw_records):
        if artifact.install_type != "portable_binary":
            continue
        if artifact.owner_artifact_id:
            continue

        candidate_owner = cli_owner_by_name.get(artifact.name.lower())
        if candidate_owner is None or candidate_owner.artifact_id == artifact.artifact_id:
            continue

        expected_scope, expected_owner = cli_owner_scope.get(artifact.name.lower(), (None, None))
        if expected_scope and artifact.install_scope != expected_scope:
            continue
        if expected_owner and artifact.owner_user and expected_owner != artifact.owner_user:
            continue

        artifact.owner_artifact_id = candidate_owner.artifact_id
        if artifact.artifact_role in {"application", "tool"}:
            artifact.artifact_role = "component"


def _bind_desktop_entry_components(artifacts: List[SoftwareArtifact], raw_records: List[RawDiscoveryRecord]) -> None:
    artifact_by_id = {artifact.artifact_id: artifact for artifact in artifacts}
    owner_by_exec_path: Dict[str, SoftwareArtifact] = {}

    for artifact, record in zip(artifacts, raw_records):
        if artifact.install_type not in {"portable_binary", "npm_package", "pip_package", "cargo_package"}:
            continue
        primary_path = artifact.primary_path or ""
        if not primary_path or os.path.isdir(primary_path):
            continue

        top_owner = artifact
        while top_owner.owner_artifact_id and top_owner.owner_artifact_id in artifact_by_id:
            top_owner = artifact_by_id[top_owner.owner_artifact_id]

        for candidate_path in {primary_path, str(record.raw_metadata.get("real_path", "")).strip()}:
            if not candidate_path:
                continue
            owner_by_exec_path[candidate_path] = top_owner
            owner_by_exec_path[os.path.realpath(candidate_path)] = top_owner

    for artifact, record in zip(artifacts, raw_records):
        if artifact.install_type != "desktop_gui_app":
            continue
        if artifact.owner_artifact_id:
            continue

        for candidate_path in _resolve_candidate_paths(record):
            candidate_owner = owner_by_exec_path.get(candidate_path) or owner_by_exec_path.get(os.path.realpath(candidate_path))
            if candidate_owner is None or candidate_owner.artifact_id == artifact.artifact_id:
                continue
            artifact.owner_artifact_id = candidate_owner.artifact_id
            if artifact.artifact_role in {"application", "tool"}:
                artifact.artifact_role = "component"
            break


def _build_software_pairs(raw_records: List[RawDiscoveryRecord]) -> Tuple[List[SoftwareArtifact], Dict[str, list]]:
    normalizer = ArtifactNormalizer()
    graph = normalizer.normalize(raw_records)
    software_records = [record for record in raw_records if record.install_type_hint in SOFTWARE_INSTALL_HINTS]
    software_artifacts = graph.get("software", [])
    _bind_package_family_components(software_artifacts)
    if len(software_artifacts) == len(software_records):
        _bind_owned_components(software_artifacts, software_records)
        _bind_user_tool_components(software_artifacts, software_records)
        _bind_desktop_entry_components(software_artifacts, software_records)
    return software_artifacts, graph


def build_inventory_snapshot(raw_records: List[RawDiscoveryRecord], include_components: bool = False) -> List[Dict[str, object]]:
    """Return the user-facing inventory snapshot for a scan."""
    software_artifacts, _ = _build_software_pairs(raw_records)
    policy = SafetyPolicyEngine()

    selected: Dict[str, Dict[str, object]] = {}
    for artifact in software_artifacts:
        if not include_components and artifact.artifact_role not in VISIBLE_ARTIFACT_ROLES:
            continue

        decision = policy.evaluate(artifact)
        key = artifact.artifact_id if include_components else _artifact_key(artifact)
        existing = selected.get(key)
        if existing is not None and _priority(existing["artifact"]) <= _priority(artifact):
            continue

        selected[key] = {
            "artifact": artifact,
            "decision": decision,
        }

    results: List[Dict[str, object]] = []
    for item in selected.values():
        artifact = item["artifact"]
        decision = item["decision"]
        results.append(
            {
                "artifact_id": artifact.artifact_id,
                "owner_artifact_id": artifact.owner_artifact_id,
                "name": artifact.name,
                "normalized_name": artifact.normalized_name,
                "version": artifact.version,
                "publisher": artifact.publisher,
                "install_type": artifact.install_type,
                "artifact_role": artifact.artifact_role,
                "primary_path": artifact.primary_path,
                "risk_level": decision["risk_level"],
                "decision": decision["decision"],
                "size_bytes": artifact.size_bytes,
                "install_date": artifact.install_date,
                "install_scope": artifact.install_scope,
                "owner_user": artifact.owner_user,
            }
        )

    results.sort(
        key=lambda item: (
            0
            if item["risk_level"] == "critical"
            else 1
            if item["risk_level"] == "high"
            else 2
            if item["risk_level"] == "medium"
            else 3,
            str(item["name"]).lower(),
        )
    )
    return results


def find_inventory_target(raw_records: List[RawDiscoveryRecord], target: str, artifact_id: Optional[str] = None) -> Optional[SoftwareArtifact]:
    """Return the best artifact matching a requested target."""
    software_artifacts, _ = _build_software_pairs(raw_records)
    if artifact_id:
        for artifact in software_artifacts:
            if artifact.artifact_id == artifact_id:
                return artifact

    target_lower = target.lower()

    fallback_matches = []
    for artifact in software_artifacts:
        names = {
            artifact.name.lower(),
            artifact.normalized_name.lower() if artifact.normalized_name else "",
        }
        if any(candidate and (candidate == target_lower or target_lower in candidate) for candidate in names):
            fallback_matches.append(artifact)

    if not fallback_matches:
        return None
    fallback_matches.sort(key=lambda artifact: (_priority(artifact), artifact.owner_artifact_id is not None))
    first = fallback_matches[0]
    if first.owner_artifact_id:
        for artifact in software_artifacts:
            if artifact.artifact_id == first.owner_artifact_id:
                return artifact
    return first
