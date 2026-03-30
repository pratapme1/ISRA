from dataclasses import dataclass
from typing import Optional, List
from datetime import datetime

@dataclass
class SoftwareArtifact:
    artifact_id: str                    # UUID, stable across scans
    artifact_type: str                  # "application" | "library" | "tool" | "script" | "remnant"
    name: str                           # Raw name from discovery source
    normalized_name: str                # Cleaned, canonical name
    version: Optional[str]              # Version string (raw)
    version_normalized: Optional[str]   # SemVer-normalized tuple string
    publisher: Optional[str]
    platform: str                       # "windows" | "linux"
    device_id: str
    install_type: str                   # From taxonomy in Section 5
    primary_path: Optional[str]         # Main binary or install directory
    install_scope: str                  # "system" | "user"
    sha256: Optional[str]               # Hash of primary binary if applicable
    owner_user: Optional[str]           # OS user that owns/installed it
    status: str                         # "present" | "removed" | "partial" | "orphaned" | "quarantined"
    size_bytes: Optional[int]           # Actual disk footprint
    install_date: Optional[str]         # Human-readable OS install date
    confidence_score: float             # 0.0-1.0: confidence in classification
    first_seen: datetime
    last_seen: datetime
    scan_timestamp: datetime
    risk_level: str = "low"             # Forensic risk level
    artifact_role: str = "application"  # UI/operational grouping for inventory hygiene
    owner_artifact_id: Optional[str] = None

@dataclass
class ServiceArtifact:
    service_id: str
    owner_artifact_id: str              # FK to SoftwareArtifact
    service_name: str
    display_name: Optional[str]
    binary_path: str
    binary_path_exists: bool            # Is the binary still present?
    startup_mode: str                   # "auto" | "manual" | "disabled" | "enabled"
    current_status: str                 # "running" | "stopped" | "not_found"
    run_as_account: Optional[str]
    platform: str

@dataclass
class PersistenceArtifact:
    persistence_id: str
    owner_artifact_id: str
    persistence_type: str               # "run_key" | "startup_folder" | "scheduled_task" | "cron" | "systemd_timer"
    location: str                       # Registry path, folder path, task name, cron path
    target_path: Optional[str]          # What the persistence points to
    target_exists: bool                 # Is the target still present?
    enabled: bool
    run_as: Optional[str]
    schedule: Optional[str]             # For tasks/cron: schedule expression
    status: str                         # "active" | "dead" | "removed"

@dataclass
class UsageEvidence:
    artifact_id: str
    running_now: bool
    last_seen_running: Optional[datetime]
    last_seen_launch: Optional[datetime]
    execution_frequency: str            # "daily" | "weekly" | "monthly" | "rarely" | "never" | "unknown"
    network_connections: List[dict]     # [{local_port, remote_ip, remote_port, state}]
    recent_crash_count: int
    cpu_impact_summary: Optional[str]
    memory_impact_summary: Optional[str]
    foreground_usage_known: bool        # If false, usage is inferred from process/file timestamps

@dataclass
class ArtifactRelationship:
    relationship_id: str
    source_artifact_id: str
    target_artifact_id: str
    relationship_type: str              # "owns_service" | "owns_task" | "owns_persistence" | "depends_on" | "is_component_of" | "is_remnant_of" | "was_installed_by"

@dataclass
class RemovalStep:
    step_id: str
    step_type: str                      # "stop_process" | "stop_service" | "disable_service" | "remove_service" | "run_uninstall" | "run_package_remove" | "delete_file" | "delete_directory" | "remove_cron"
    command: Optional[str]             # Exact command to run (no shell=True)
    args: List[str]                     # Separate args list for subprocess safety
    target_path: Optional[str]
    expected_exit_code: int
    timeout_seconds: int
    on_failure: str                     # "abort" | "continue" | "escalate"
    requires_sudo: bool
    is_reversible: bool

@dataclass
class RemovalPlan:
    plan_id: str
    artifact_id: str
    plan_type: str                      # "registered_uninstall" | "package_remove" | "portable_cleanup" | "service_removal" | "persistence_cleanup" | "remnant_cleanup"
    steps: List[RemovalStep]            # Ordered list of steps
    risk_level: str                     # "low" | "medium" | "high"
    requires_approval: bool
    approval_level: int                 # 0-4, see Safety Controller
    rollback_available: bool
    rollback_steps: List[RemovalStep]
    verification_checks: List[str]      # List of VerificationCheck IDs to run after
    pre_flight_checks: List[str]        # List of PreFlightCheck IDs to run before
    estimated_duration_seconds: int
    created_at: datetime

@dataclass
class RemovalExecution:
    execution_id: str
    plan_id: str
    artifact_id: str
    device_id: str
    status: str                         # "pending" | "approved" | "running" | "succeeded" | "failed" | "partial" | "rolled_back"
    initiated_by: str                   # "system" | user ID
    approved_by: Optional[str]
    start_time: Optional[datetime]
    end_time: Optional[datetime]
    step_results: List[dict]            # Per-step outcome logs
    final_outcome: Optional[str]
    rollback_triggered: bool
    rollback_outcome: Optional[str]
    snapshot_id: Optional[str]

@dataclass
class VerificationResult:
    verification_id: str
    artifact_id: str
    execution_id: str
    artifact_absent: Optional[bool]
    service_removed: Optional[bool]
    persistence_removed: Optional[bool]
    process_not_running: Optional[bool]
    no_relaunch_detected: Optional[bool]
    residuals_found: List[str]          # Paths of any remaining files/folders/keys
    verification_status: str            # "passed" | "passed_with_residuals" | "partial_failure" | "failed" | "requires_manual_followup"
    verified_at: datetime
    notes: str
