# ISRA — Intelligent Software Removal Agent
## Complete Build Specification for Claude Code
### Version 2.0 — Merged & Authoritative

---

> **How to use this document**
> This is a single-file, self-contained specification. Read it fully before writing any code. Each section is ordered by implementation dependency — earlier sections must exist before later sections can be built. Every data model, interface contract, removal strategy, and test scenario is defined here. Do not invent schemas, APIs, or file structures not described in this document.

---

## Table of Contents

1. [Product Definition](#1-product-definition)
2. [What This Is Not](#2-what-this-is-not)
3. [Core Design Principles](#3-core-design-principles)
4. [Scope](#4-scope)
5. [Installation Type Taxonomy](#5-installation-type-taxonomy)
6. [Artifact Graph Model](#6-artifact-graph-model)
7. [Database Schema](#7-database-schema)
8. [Discovery Layer](#8-discovery-layer)
9. [Normalization & Enrichment Layer](#9-normalization--enrichment-layer)
10. [Classification Model](#10-classification-model)
11. [Intelligence & Risk Scoring Layer](#11-intelligence--risk-scoring-layer)
12. [Policy Engine](#12-policy-engine)
13. [Decision Engine](#13-decision-engine)
14. [Removal Planner](#14-removal-planner)
15. [Action Executor](#15-action-executor)
16. [Verification Engine](#16-verification-engine)
17. [Failure Handling](#17-failure-handling)
18. [Safety Controller](#18-safety-controller)
19. [Audit Logger](#19-audit-logger)
20. [Central API Specification](#20-central-api-specification)
21. [Frontend Dashboard](#21-frontend-dashboard)
22. [External Data Feeds](#22-external-data-feeds)
23. [Technology Stack](#23-technology-stack)
24. [Repository Structure](#24-repository-structure)
25. [Build Phases & Implementation Order](#25-build-phases--implementation-order)
26. [Test Strategy](#26-test-strategy)
27. [Deployment](#27-deployment)
28. [Demo Setup Guide](#28-demo-setup-guide)
29. [Known Risks](#29-known-risks)
30. [Glossary](#30-glossary)

---

## 1. Product Definition

### 1.1 One-Line Statement

An on-device and centrally governed agent that discovers every form of software on Windows and Linux servers, determines what is removable and why, executes the correct removal path safely, verifies the outcome, and provides a full audit trail.

### 1.2 What It Must Do

The agent supports a complete 9-step lifecycle for every software artifact it finds:

1. **Discover** — enumerate every software artifact across all installation types
2. **Normalize** — convert raw findings into structured, deduplicated canonical records
3. **Classify** — determine install type, role, approval status, and removability
4. **Assess** — score risk using vulnerability signals, activity state, dependency exposure, and policy context
5. **Plan** — build a typed, ordered, reversible removal plan specific to the artifact type
6. **Execute** — run the removal plan with pre-flight safety checks
7. **Verify** — confirm artifact is gone, persistence is removed, process is not running, residuals are identified
8. **Recover** — handle partial failures, generate rollback, escalate when needed
9. **Audit** — log every decision, action, and outcome with the full reasoning chain

### 1.3 Core Problem Statement

Enterprise software removal is hard because "software" exists in many forms beyond standard installed application inventory. Most tools see only registered applications and package-managed software. They miss:

- manually dropped binaries and portable executables
- services with no clean ownership record
- scheduled tasks and cron jobs pointing to unknown binaries
- startup persistence artifacts
- orphaned remnants after incomplete uninstalls
- user-local installs in home and profile directories
- language runtime packages (pip, npm, gem, cargo)
- script-based install artifacts with no registry or package record
- software installed inside containers or WSL instances

**A removal agent must model real artifact shape — not just application name.**

---

## 2. What This Is Not

V1 must not attempt to be any of the following. These are explicit out-of-scope boundaries that must not be crossed during implementation:

| Not In Scope | Reason |
|---|---|
| Full vulnerability scanner | CVE data is a signal input, not the product |
| EDR / endpoint detection | Behavioral threat detection is a separate product |
| License reconciliation platform | SAM is a different problem domain |
| General package manager | The agent removes; it does not install or upgrade |
| Universal dependency grapher | Full transitive graphs are v2; v1 checks immediate dependents only |
| Security agent auto-removal | Hard-blocked; never auto-remove monitoring or identity agents |
| Container orchestration manager | Container workloads on k8s clusters are out of scope for v1 |
| Unrestricted autonomous admin | Every destructive action is gated by safety policy |
| macOS support | Not in v1 scope; architecture supports extension later |

---

## 3. Core Design Principles

### 3.1 Rules First, Intelligence Second

Use deterministic discovery, classification, and removal logic as the primary decision path.

Use AI (Claude API) for:
- name normalization of unknown software
- reasoning chain generation for borderline cases
- natural language explanation of recommendations
- operator-facing summaries of fleet state
- policy suggestion based on observed patterns

**Never let an LLM directly trigger a destructive action without passing through rule-based safety gates first.**

### 3.2 Safe by Default

If removability confidence is insufficient, the agent must:
- recommend rather than act
- request human approval
- or stop entirely

The default posture for any unknown situation is inaction + escalation.

### 3.3 Removal Is a Workflow, Not a Command

Removal is never "delete file." It is always a typed, ordered workflow:

1. Identify all components of the artifact (binary, service, persistence, helpers, remnants)
2. Stop active execution
3. Remove persistence (service registration, scheduled task, cron, startup key)
4. Remove primary artifact (uninstall, package remove, file delete)
5. Clean supporting remnants (orphaned folders, logs, config)
6. Verify each step succeeded
7. Record the full chain

### 3.4 Every Action Must Be Explainable

For every removal, the system must be able to state:
- what it found and why it matched
- why the artifact is considered removable
- why the selected removal method is correct
- what it changed at each step
- how it verified success
- what remains unresolved and why

### 3.5 Hybrid Architecture

- **On-device:** real-time collection, artifact graph, policy evaluation cache, removal execution, verification
- **Central:** policy source of truth, CVE and threat feeds, approval workflow, fleet analytics, reporting, audit persistence

### 3.6 Partial Failure Is a First-Class State

Not all removals will be clean. The agent must model and persist partial states:
- app removed, service not removed
- service removed, binary still present
- cron removed, target script still present
- uninstall completed, residual folder remains

Partial states are not failures — they are valid states requiring follow-up tracking.

---

## 4. Scope

### 4.1 V1 Target Surfaces

| Surface | Agent Mode | Discovery Mode |
|---|---|---|
| Linux Server | On-device agent | Full — all install types |
| Windows Server | On-device agent | Full — all install types |
| Linux Client | On-device agent | V1.2 |
| Windows Client | On-device agent | V1.2 |

### 4.2 V1 Software Categories

These six categories are in scope for V1:

1. OS-registered or package-managed applications
2. Manually installed or dropped binaries
3. Services and daemons
4. Scheduled tasks, cron jobs, and systemd timers
5. Startup and persistence artifacts
6. Orphaned remnants (dead services, broken tasks, leftover folders)

### 4.3 V1.5 Categories (Optional Extension)

7. Browser extensions on server-class jump boxes
8. User-local software in admin home directories
9. Internal scripts and automation artifacts
10. Language runtime packages (pip, npm, gem)

### 4.4 Hard Out-of-Scope for V1

- Kernel module auto-removal
- Shared runtime auto-removal (no reverse-dependency confidence)
- Security agent removal (hard-blocked at safety controller level)
- Containers on orchestrated production clusters
- macOS
- Consumer endpoint optimization (battery, performance, bloatware)

---

## 5. Installation Type Taxonomy

Install type determines removal strategy. Every artifact must be assigned exactly one install type. When multiple types match, use the priority order below.

### 5.1 Windows Install Types

| Install Type | Key Identifier | Priority |
|---|---|---|
| `registered_app_msi` | Registry uninstall key + MSI ProductCode | 1 |
| `registered_app_exe` | Registry uninstall key, no MSI ProductCode | 1 |
| `msix_appx` | AppX manifest, Get-AppxPackage | 1 |
| `winget_package` | Winget source in registry or winget list | 2 |
| `chocolatey_package` | Chocolatey lib directory presence | 2 |
| `scoop_package` | Scoop manifest in user profile | 2 |
| `service_backed` | Service registration with binary path | 3 |
| `scheduled_task` | Task Scheduler entry | 3 |
| `startup_persistence` | Run/RunOnce registry key or startup folder | 3 |
| `portable_binary` | EXE/DLL in non-standard path, no registry record | 4 |
| `manual_install` | Folder in standard install paths, no registry record | 4 |
| `user_local_install` | Software under user profile paths | 4 |
| `script_artifact` | PS1, BAT, VBS, CMD in cron/task/startup context | 4 |
| `orphaned_remnant` | No active binary, no running process, stale record | 5 |

**Priority Rule:** If multiple types match, classify by the highest-priority (lowest number) type that has a valid removal path.

### 5.2 Linux Install Types

| Install Type | Key Identifier | Priority |
|---|---|---|
| `apt_package` | dpkg database record | 1 |
| `rpm_package` | RPM database record | 1 |
| `snap_package` | snap list record | 1 |
| `flatpak_app` | flatpak list record | 1 |
| `service_backed` | systemd unit file with ExecStart | 2 |
| `cron_artifact` | crontab or /etc/cron.* entry | 2 |
| `systemd_timer` | .timer unit file | 2 |
| `compiled_source` | Binary in /usr/local, not owned by any package | 3 |
| `appimage` | ELF with AppImage magic bytes | 3 |
| `portable_binary` | ELF binary not owned by any package manager | 3 |
| `manual_tarball` | Extracted directory without package record | 3 |
| `user_local_install` | Software under ~/.local or ~/bin | 4 |
| `script_artifact` | Shell script in cron/service/startup context | 4 |
| `pip_package` | pip list output, per environment | 4 |
| `npm_global` | npm list -g output | 4 |
| `orphaned_remnant` | Dead service, broken cron, leftover /opt directory | 5 |

---

## 6. Artifact Graph Model

**Critical design decision:** The agent models software as a graph of related artifacts, not as a single flat record. This is required because removal is a workflow across multiple artifact types that must be coordinated.

### 6.1 Core Entities

#### `SoftwareArtifact`
The primary entity. Represents any discovered software-related object.

```python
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
    confidence_score: float             # 0.0-1.0: confidence in classification
    first_seen: datetime
    last_seen: datetime
    scan_timestamp: datetime
```

#### `ServiceArtifact`
Represents a system service or daemon associated with a SoftwareArtifact.

```python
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
```

#### `PersistenceArtifact`
Represents any mechanism that causes software to launch automatically.

```python
@dataclass
class PersistenceArtifact:
    persistence_id: str
    owner_artifact_id: str
    persistence_type: str               # "run_key" | "startup_folder" | "scheduled_task"
                                        # | "cron" | "systemd_timer" | "init_script" | "rc_local"
    location: str                       # Registry path, folder path, task name, cron path
    target_path: Optional[str]          # What the persistence points to
    target_exists: bool                 # Is the target still present?
    enabled: bool
    run_as: Optional[str]
    schedule: Optional[str]             # For tasks/cron: schedule expression
    status: str                         # "active" | "dead" | "removed"
```

#### `UsageEvidence`
Behavioral signals about whether and how the software is being used.

```python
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
```

#### `ArtifactRelationship`
Directed edge in the artifact graph.

```python
@dataclass
class ArtifactRelationship:
    relationship_id: str
    source_artifact_id: str
    target_artifact_id: str
    relationship_type: str              # "owns_service" | "owns_task" | "owns_persistence"
                                        # | "depends_on" | "is_component_of" | "is_remnant_of"
                                        # | "was_installed_by"
```

#### `RemovalPlan`
A typed, ordered, executable plan for removing an artifact.

```python
@dataclass
class RemovalPlan:
    plan_id: str
    artifact_id: str
    plan_type: str                      # "registered_uninstall" | "package_remove"
                                        # | "portable_cleanup" | "service_removal"
                                        # | "persistence_cleanup" | "remnant_cleanup"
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
```

#### `RemovalStep`

```python
@dataclass
class RemovalStep:
    step_id: str
    step_type: str                      # "stop_process" | "stop_service" | "disable_service"
                                        # | "remove_service" | "run_uninstall" | "run_package_remove"
                                        # | "delete_file" | "delete_directory" | "remove_registry_key"
                                        # | "remove_cron" | "remove_scheduled_task" | "remove_startup"
    command: Optional[str]             # Exact command to run (no shell=True)
    args: List[str]                     # Separate args list for subprocess safety
    target_path: Optional[str]
    expected_exit_code: int
    timeout_seconds: int
    on_failure: str                     # "abort" | "continue" | "escalate"
    requires_sudo: bool
    is_reversible: bool
```

#### `RemovalExecution`
Runtime record of an executed removal plan.

```python
@dataclass
class RemovalExecution:
    execution_id: str
    plan_id: str
    artifact_id: str
    device_id: str
    status: str                         # "pending" | "approved" | "running" | "succeeded"
                                        # | "failed" | "partial" | "rolled_back"
    initiated_by: str                   # "system" | user ID
    approved_by: Optional[str]
    start_time: Optional[datetime]
    end_time: Optional[datetime]
    step_results: List[dict]            # Per-step outcome logs
    final_outcome: Optional[str]
    rollback_triggered: bool
    rollback_outcome: Optional[str]
    snapshot_id: Optional[str]         # Cloud/backup snapshot taken before execution
```

#### `VerificationResult`
Post-removal verification outcome.

```python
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
    verification_status: str            # "passed" | "passed_with_residuals"
                                        # | "partial_failure" | "failed" | "requires_manual_followup"
    verified_at: datetime
    notes: str
```

---

## 7. Database Schema

### 7.1 Local Agent Database (SQLite)

The on-device agent uses SQLite for local state. Schema is managed by Alembic.

```sql
-- Core artifact table
CREATE TABLE software_artifacts (
    artifact_id TEXT PRIMARY KEY,
    artifact_type TEXT NOT NULL,
    name TEXT NOT NULL,
    normalized_name TEXT,
    version TEXT,
    version_normalized TEXT,
    publisher TEXT,
    platform TEXT NOT NULL,
    device_id TEXT NOT NULL,
    install_type TEXT NOT NULL,
    primary_path TEXT,
    install_scope TEXT DEFAULT 'system',
    sha256 TEXT,
    owner_user TEXT,
    status TEXT NOT NULL DEFAULT 'present',
    confidence_score REAL DEFAULT 1.0,
    first_seen TIMESTAMP,
    last_seen TIMESTAMP,
    scan_timestamp TIMESTAMP
);

CREATE TABLE service_artifacts (
    service_id TEXT PRIMARY KEY,
    owner_artifact_id TEXT REFERENCES software_artifacts(artifact_id),
    service_name TEXT NOT NULL,
    display_name TEXT,
    binary_path TEXT,
    binary_path_exists INTEGER DEFAULT 1,
    startup_mode TEXT,
    current_status TEXT,
    run_as_account TEXT,
    platform TEXT NOT NULL
);

CREATE TABLE persistence_artifacts (
    persistence_id TEXT PRIMARY KEY,
    owner_artifact_id TEXT REFERENCES software_artifacts(artifact_id),
    persistence_type TEXT NOT NULL,
    location TEXT NOT NULL,
    target_path TEXT,
    target_exists INTEGER DEFAULT 1,
    enabled INTEGER DEFAULT 1,
    run_as TEXT,
    schedule TEXT,
    status TEXT DEFAULT 'active'
);

CREATE TABLE usage_evidence (
    artifact_id TEXT PRIMARY KEY REFERENCES software_artifacts(artifact_id),
    running_now INTEGER DEFAULT 0,
    last_seen_running TIMESTAMP,
    last_seen_launch TIMESTAMP,
    execution_frequency TEXT DEFAULT 'unknown',
    network_connections TEXT,  -- JSON array
    recent_crash_count INTEGER DEFAULT 0,
    cpu_impact_summary TEXT,
    memory_impact_summary TEXT,
    foreground_usage_known INTEGER DEFAULT 0
);

CREATE TABLE artifact_relationships (
    relationship_id TEXT PRIMARY KEY,
    source_artifact_id TEXT REFERENCES software_artifacts(artifact_id),
    target_artifact_id TEXT REFERENCES software_artifacts(artifact_id),
    relationship_type TEXT NOT NULL
);

CREATE TABLE policy_decisions (
    decision_id TEXT PRIMARY KEY,
    artifact_id TEXT REFERENCES software_artifacts(artifact_id),
    approval_status TEXT NOT NULL,
    removability_status TEXT NOT NULL,
    risk_level TEXT,
    risk_score REAL,
    decision TEXT NOT NULL,
    decision_reason TEXT,  -- JSON array of reason strings
    confidence_score REAL,
    reasoning_chain TEXT,  -- JSON array of reasoning steps
    evaluated_at TIMESTAMP
);

CREATE TABLE removal_plans (
    plan_id TEXT PRIMARY KEY,
    artifact_id TEXT REFERENCES software_artifacts(artifact_id),
    plan_type TEXT NOT NULL,
    steps_json TEXT NOT NULL,  -- JSON serialized List[RemovalStep]
    risk_level TEXT,
    requires_approval INTEGER DEFAULT 0,
    approval_level INTEGER DEFAULT 1,
    rollback_available INTEGER DEFAULT 0,
    rollback_steps_json TEXT,
    verification_checks_json TEXT,
    pre_flight_checks_json TEXT,
    estimated_duration_seconds INTEGER,
    created_at TIMESTAMP
);

CREATE TABLE removal_executions (
    execution_id TEXT PRIMARY KEY,
    plan_id TEXT REFERENCES removal_plans(plan_id),
    artifact_id TEXT REFERENCES software_artifacts(artifact_id),
    device_id TEXT,
    status TEXT NOT NULL,
    initiated_by TEXT,
    approved_by TEXT,
    start_time TIMESTAMP,
    end_time TIMESTAMP,
    step_results TEXT,  -- JSON
    final_outcome TEXT,
    rollback_triggered INTEGER DEFAULT 0,
    rollback_outcome TEXT,
    snapshot_id TEXT
);

CREATE TABLE verification_results (
    verification_id TEXT PRIMARY KEY,
    artifact_id TEXT REFERENCES software_artifacts(artifact_id),
    execution_id TEXT REFERENCES removal_executions(execution_id),
    artifact_absent INTEGER,
    service_removed INTEGER,
    persistence_removed INTEGER,
    process_not_running INTEGER,
    no_relaunch_detected INTEGER,
    residuals_found TEXT,  -- JSON array of paths
    verification_status TEXT NOT NULL,
    verified_at TIMESTAMP,
    notes TEXT
);

CREATE TABLE cve_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    artifact_id TEXT REFERENCES software_artifacts(artifact_id),
    cve_id TEXT NOT NULL,
    cvss_score REAL,
    cvss_severity TEXT,
    cvss_vector TEXT,
    description TEXT,
    published_date TEXT,
    patched_in_version TEXT
);

CREATE TABLE audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    event_type TEXT NOT NULL,
    artifact_id TEXT,
    execution_id TEXT,
    actor TEXT,
    details TEXT,  -- JSON
    reasoning_chain TEXT  -- JSON array
);
```

### 7.2 Central Database (PostgreSQL)

The central server uses PostgreSQL. The local SQLite schema is a subset. The central DB adds:

```sql
-- Devices registry
CREATE TABLE devices (
    device_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    fqdn VARCHAR(255) NOT NULL UNIQUE,
    ip_address INET,
    surface VARCHAR(50) NOT NULL,
    environment VARCHAR(50),
    os_name VARCHAR(255),
    os_version VARCHAR(100),
    agent_version VARCHAR(50),
    last_scan TIMESTAMPTZ,
    agent_token_hash VARCHAR(64),
    registered_at TIMESTAMPTZ DEFAULT NOW()
);

-- Policies stored centrally
CREATE TABLE policy_sets (
    policy_set_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    yaml_content TEXT NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    applies_to_surfaces TEXT[],
    applies_to_environments TEXT[],
    priority INTEGER DEFAULT 100,
    owner VARCHAR(100),
    created_by VARCHAR(100),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    activated_at TIMESTAMPTZ
);

-- Approval workflow
CREATE TABLE approval_requests (
    request_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    execution_id UUID NOT NULL,
    artifact_id UUID NOT NULL,
    device_id UUID REFERENCES devices(device_id),
    risk_level VARCHAR(20),
    reasoning_summary TEXT,
    requested_by VARCHAR(100),
    assigned_to VARCHAR(100),
    status VARCHAR(50) DEFAULT 'pending',
    decision VARCHAR(20),
    decision_by VARCHAR(100),
    decision_at TIMESTAMPTZ,
    decision_note TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Fleet-wide software index (aggregated from all devices)
CREATE TABLE fleet_software_index (
    id BIGSERIAL PRIMARY KEY,
    canonical_name VARCHAR(500) NOT NULL,
    canonical_version VARCHAR(100),
    install_type VARCHAR(100),
    surface VARCHAR(50),
    device_count INTEGER DEFAULT 0,
    risk_score_avg DECIMAL(5,2),
    max_cvss_score DECIMAL(3,1),
    vendor_eol_status VARCHAR(30),
    last_updated TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(canonical_name, canonical_version, surface)
);
```

---

## 8. Discovery Layer

The discovery engine runs multiple collectors in parallel. Each collector is a Python class implementing the `Collector` abstract base class.

### 8.1 Collector Interface

```python
from abc import ABC, abstractmethod
from typing import List
from dataclasses import dataclass

@dataclass
class RawDiscoveryRecord:
    collector_id: str
    device_id: str
    platform: str               # "windows" | "linux"
    raw_name: str
    raw_version: Optional[str]
    raw_path: Optional[str]
    install_type_hint: str      # Collector's best guess at install type
    raw_metadata: dict          # All additional fields collector captured
    collected_at: datetime

class Collector(ABC):
    @abstractmethod
    def collector_id(self) -> str:
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Return True if this collector can run on the current device."""
        pass

    @abstractmethod
    def collect(self) -> List[RawDiscoveryRecord]:
        """Execute discovery and return raw records."""
        pass
```

### 8.2 Windows Collectors

#### `WinInstalledAppsCollector`
- **Sources:** `HKLM\Software\Microsoft\Windows\CurrentVersion\Uninstall`, `HKLM\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall`, `HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall`
- **Fields:** name, version, publisher, install_location, uninstall_string, quiet_uninstall_string, install_date, estimated_size, product_code
- **Notes:** Always scan both 64-bit and 32-bit hives. HKCU gives per-user installs.

#### `WinServicesCollector`
- **Sources:** Service Control Manager via PowerShell `Get-Service` and WMI `Win32_Service`
- **Fields:** service_name, display_name, binary_path_name (with args stripped), start_mode, state, start_name (run-as account)
- **Notes:** Parse `binary_path_name` carefully — may include quoted paths with arguments.

#### `WinScheduledTasksCollector`
- **Sources:** Task Scheduler via PowerShell `Get-ScheduledTask`
- **Fields:** task_name, task_path, principal, actions (command + args), triggers, state, last_run_time, next_run_time
- **Notes:** Resolve all action command paths to absolute paths. Mark task as orphaned if primary command path does not exist.

#### `WinStartupCollector`
- **Sources:** `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`, `HKLM\Software\Microsoft\Windows\CurrentVersion\Run`, `HKCU\Software\Microsoft\Windows\CurrentVersion\RunOnce`, Startup folder: `shell:startup`, `shell:common startup`
- **Fields:** entry_name, command, command_path_resolved, target_exists, scope (user/system)

#### `WinMSIXCollector`
- **Sources:** PowerShell `Get-AppxPackage -AllUsers`, `Get-AppxProvisionedPackage`
- **Fields:** name, package_full_name, version, publisher, install_location, is_framework, is_resource_package

#### `WinPackageManagerCollector`
- **Sources:** `winget list --source winget`, `choco list --local-only`, Scoop: enumerate `$env:USERPROFILE\scoop\apps\`
- **Fields:** package_id, name, version, source (winget/chocolatey/scoop), install_path

#### `WinManualBinaryCollector`
- **Focus paths:**
  - `C:\Tools`, `C:\Temp`, `C:\ProgramData`
  - `C:\Users\*\Downloads`, `C:\Users\*\Desktop`
  - `C:\Users\*\AppData\Local`
  - `C:\Users\*\AppData\Roaming`
  - All configurable additional paths from agent config
- **Logic:** Find all `.exe`, `.dll` files. Read PE version metadata and Authenticode signature. Correlate against running processes. Flag if not owned by any registry entry.
- **Fields:** file_path, file_hash_sha256, file_version, file_publisher, is_signed, signature_valid, is_running, owner_user

#### `WinProcessCollector`
- **Sources:** `Get-Process` + file access timestamps from NTFS
- **Purpose:** Map running processes to binary paths. Identify binaries running that are not in any install inventory.
- **Fields:** pid, process_name, executable_path, command_line, user, memory_mb, cpu_pct, start_time

#### `WinRemnantCollector`
- **Sources:** All of the above collectors
- **Logic:** Find: service entries pointing to non-existent binaries, scheduled tasks pointing to non-existent commands, startup entries pointing to non-existent targets, orphaned folders in Program Files that have no corresponding registry entry.
- **Fields:** remnant_type, location, owner_hint, last_modified

### 8.3 Linux Collectors

#### `LinuxPackageCollector`
- **Sources:**
  - Debian/Ubuntu: `dpkg-query -W -f='${Package}\t${Version}\t${Status}\t${Installed-Size}\t${Maintainer}\n'`
  - RHEL/CentOS: `rpm -qa --queryformat '%{NAME}\t%{VERSION}-%{RELEASE}\t%{INSTALLTIME}\t%{PACKAGER}\t%{SIZE}\n'`
  - Get file list per package: `dpkg -L <pkg>` or `rpm -ql <pkg>`
- **Fields:** package_name, version, status, installed_size_kb, maintainer, file_list

#### `LinuxServicesCollector`
- **Sources:** `systemctl list-units --type=service --all --no-pager --plain`, `systemctl show <unit>` for details
- **Fields:** unit_name, description, load_state, active_state, sub_state, exec_start (resolved path), exec_start_path_exists, enabled, fragment_path, run_as_user

#### `LinuxCronCollector`
- **Sources:** `crontab -l -u <user>` for all users, `/etc/crontab`, `/etc/cron.d/*`, `/etc/cron.hourly/`, `/etc/cron.daily/`, `/etc/cron.weekly/`, `/etc/cron.monthly/`
- **Fields:** user, schedule, command, command_path_resolved, target_exists, source_file

#### `LinuxTimerCollector`
- **Sources:** `systemctl list-timers --all --no-pager --plain`
- **Fields:** timer_name, next_run, last_run, unit_activated, exec_start

#### `LinuxManualBinaryCollector`
- **Focus paths:** `/opt`, `/usr/local/bin`, `/usr/local/sbin`, `/usr/local/lib`, `/home/*/bin`, `/home/*/.local/bin`, all configurable paths
- **Logic:** Find all ELF executables. Check ownership against package file lists. Flag non-package-owned binaries.
- **Fields:** file_path, file_hash_sha256, owner_uid, owner_gid, permissions, setuid_bit, setgid_bit, is_package_owned, owning_package, is_running

#### `LinuxProcessCollector`
- **Sources:** `/proc/*/exe` symlinks, `/proc/*/cmdline`, `/proc/*/status`
- **Fields:** pid, exe_path, cmdline, uid, gid, start_time, vm_rss_kb

#### `LinuxSnapCollector`
- **Sources:** `snap list --unicode=never --color=never`
- **Fields:** name, version, revision, channel, publisher, confinement, notes

#### `LinuxFlatpakCollector`
- **Sources:** `flatpak list --columns=application,version,installation,origin,size`
- **Fields:** app_id, version, installation (system/user), origin, size_mb

#### `LinuxAppImageCollector`
- **Sources:** Filesystem walk looking for ELF files with AppImage magic bytes at offset 8 (`\x41\x49\x02`)
- **Fields:** file_path, file_hash_sha256, embedded_app_name, embedded_version, owner_uid, is_running

#### `LinuxRuntimePackageCollector`
- **Sources:**
  - pip: `python3 -m pip list --format=json` (system + all venvs found)
  - npm: `npm list -g --json 2>/dev/null`
  - gem: `gem list --local`
  - cargo: parse `~/.cargo/.crates.toml`
- **Fields:** runtime (pip/npm/gem/cargo), package_name, version, install_path

#### `LinuxRemnantCollector`
- **Sources:** Correlate all collectors above
- **Logic:** Find: broken symlinks in PATH directories, dead service ExecStart targets, orphaned directories in /opt with no owning package, stale cron entries pointing to missing files, empty service override directories
- **Fields:** remnant_type, path, reason, last_modified

---

## 9. Normalization & Enrichment Layer

Raw discovery records are transformed into clean, enriched `SoftwareArtifact` objects before any classification or decision logic runs.

### 9.1 Normalization Pipeline

Execute steps in this order:

**Step 1: Deduplication**
Multiple collectors may find the same software. Deduplication key = `(normalized_name, version_normalized, install_type, primary_path)`. When duplicates exist, merge all evidence paths into one record and preserve all source collector IDs.

**Step 2: Name Normalization**
Apply deterministic rules before any AI call:
- Strip version numbers from names (`"Python 3.10.4"` → `"Python"`)
- Strip architecture suffixes (`"(x64)"`, `"(32-bit)"`)
- Strip edition qualifiers (`"Enterprise"`, `"Community"`, `"Lite"`)
- Apply known vendor canonicalization table (`"Microsoft Visual C++ 2019 Redistributable"` → canonical: `"Microsoft Visual C++ Redistributable"`)

If the name still cannot be normalized deterministically, call the Claude API with the raw name and ask for canonical product name. Cache the result in the knowledge service.

**Step 3: Version Normalization**
Parse all version strings into a comparable tuple. Acceptable formats: SemVer, `major.minor.patch.build`, date-based versions (`20240301`). Store as normalized string `"3.10.4.0"` for comparison.

**Step 4: CVE Enrichment**
For each normalized `(canonical_name, version_normalized)` pair:
1. Query local CVE cache first (Redis, 24-hour TTL)
2. On miss: query NVD API v2 `/rest/json/cves/2.0?keywordSearch={name}&cvssV3Severity=MEDIUM`
3. Also query OSV API: `POST https://api.osv.dev/v1/query` with package name and version
4. Store matching CVE records in `cve_records` table

**Step 5: Vendor EOL Enrichment**
Query `https://endoflife.date/api/{product}.json`. Map to `vendor_eol_status`: `"supported"` | `"eol"` | `"eol_approaching"` (within 6 months) | `"unknown"`.

**Step 6: Threat Hash Lookup**
If `sha256` is available:
1. Query MalwareBazaar: `POST https://mb-api.abuse.ch/api/v1/` with `query=get_info&hash={sha256}`
2. If VirusTotal API key configured: query `/files/{sha256}` endpoint
3. Set `is_known_malicious = True` if any source returns a positive hit

**Step 7: Relationship Mapping**
Build the artifact graph by correlating:
- App → Service: match `service.binary_path` against `artifact.primary_path` and install directory
- App → Task: match `task.command_path` against `artifact.primary_path`
- App → Persistence: match `persistence.target_path` against `artifact.primary_path`
- Package → Binary: cross-reference package file lists against discovered binaries

**Step 8: Orphan Detection**
After relationship mapping, any `ServiceArtifact`, `PersistenceArtifact`, or file that has no owning `SoftwareArtifact` and whose target path does not exist is classified as an `orphaned_remnant`.

---

## 10. Classification Model

Every `SoftwareArtifact` must be classified across four mandatory dimensions after normalization.

### 10.1 Install Type
Assigned during normalization. See Section 5 taxonomy.

### 10.2 Role Type
Describes the artifact's functional role:

| Role | Description |
|---|---|
| `primary_application` | Main executable or top-level software product |
| `helper_component` | Auxiliary binary supporting a primary application |
| `updater` | Auto-update mechanism for a primary application |
| `service_component` | Background service that is part of a larger product |
| `persistence_component` | Scheduled task, cron, or startup entry pointing to known software |
| `support_artifact` | Library, runtime, or dependency |
| `remnant` | No active binary; no running process; stale or dead record |
| `unknown` | Cannot be determined |

### 10.3 Approval Status
Determined by Policy Engine (Section 12):

| Status | Meaning |
|---|---|
| `approved` | On allowlist; correct version; expected on this device surface |
| `prohibited` | On denylist; explicitly not permitted |
| `unknown` | Not on any list; requires assessment |
| `exception_approved` | Not on general allowlist but has a specific device exception |
| `protected` | Hard-blocked from removal; will never be targeted |

### 10.4 Removability Status
Determined by Decision Engine (Section 13):

| Status | Meaning |
|---|---|
| `removable_safe` | Low risk; no dependents; no active use; valid removal path exists |
| `removable_with_approval` | Medium risk; valid removal path exists but requires human approval |
| `removable_high_risk` | High risk; removal possible but may cause disruption; escalate |
| `not_removable` | Protected or insufficient information; block action |
| `insufficient_confidence` | Agent cannot determine removability; escalate for investigation |

---

## 11. Intelligence & Risk Scoring Layer

### 11.1 Risk Score Calculation

Risk score is a weighted composite, computed as a float 0.0–100.0.

```
risk_score = (
    vulnerability_score  * 0.35 +
    authorization_score  * 0.30 +
    exposure_score       * 0.20 +
    threat_score         * 0.15
) * 100
```

Each component is scored 0.0–1.0.

**Vulnerability Score**
```python
def vulnerability_score(artifact: SoftwareArtifact) -> float:
    score = 0.0
    if artifact.max_cvss_score:
        score = artifact.max_cvss_score / 10.0
    if artifact.vendor_eol_status == "eol":
        score = min(1.0, score + 0.20)
    elif artifact.vendor_eol_status == "eol_approaching":
        score = min(1.0, score + 0.10)
    # Attenuate if no network exposure and not running
    if not artifact.usage_evidence.running_now and not artifact.usage_evidence.network_connections:
        score *= 0.6
    return score
```

**Authorization Score**
```python
def authorization_score(artifact: SoftwareArtifact, policy_result: PolicyResult) -> float:
    if policy_result.approval_status == "prohibited":
        return 1.0
    elif policy_result.approval_status == "unknown":
        if artifact.install_type in ["portable_binary", "script_artifact", "manual_install"]:
            return 0.8  # Unknown + non-standard install = elevated concern
        return 0.5
    elif policy_result.approval_status == "approved":
        if policy_result.version_mismatch:
            return 0.4  # Approved name but wrong version
        return 0.0
    elif policy_result.approval_status == "exception_approved":
        return 0.1
    return 0.5  # default unknown
```

**Exposure Score**
```python
def exposure_score(usage: UsageEvidence) -> float:
    if usage.running_now and usage.network_connections:
        return 1.0
    elif usage.running_now:
        return 0.7
    elif usage.execution_frequency in ["daily", "weekly"]:
        return 0.4
    elif usage.execution_frequency == "monthly":
        return 0.2
    elif usage.execution_frequency in ["rarely", "never"]:
        return 0.05
    return 0.3  # unknown
```

**Threat Score**
```python
def threat_score(artifact: SoftwareArtifact) -> float:
    if artifact.is_known_malicious:
        return 1.0
    if artifact.is_dual_use and artifact.install_type in ["portable_binary", "manual_install"]:
        return 0.7
    if artifact.install_type in ["portable_binary"] and artifact.owner_user not in ADMIN_USERS:
        return 0.3
    return 0.0
```

### 11.2 Risk Level Thresholds

| Risk Score | Level | Default Behavior |
|---|---|---|
| 80–100 | `critical` | Immediate action; auto-remove (if safety checks pass) |
| 60–79 | `high` | Recommend removal; auto-approve low-risk artifacts |
| 40–59 | `medium` | Alert + ticket; defer 14 days; require approval for removal |
| 20–39 | `low` | Alert only; add to watch list |
| 0–19 | `informational` | Log only |

### 11.3 Confidence Score

Confidence measures how certain the agent is about its recommendation. It gates autonomous action.

```python
def confidence_score(artifact, policy_result, dependencies, ai_reasoning=None) -> float:
    score = 1.0
    # Penalize unknown install origin
    if artifact.install_type == "unknown":
        score -= 0.3
    # Penalize uncertain normalization
    if artifact.name_normalization_method == "ai_inferred":
        score -= 0.1
    # Penalize dependency uncertainty
    if dependencies.has_dependents and not dependencies.dependents_resolved:
        score -= 0.3
    # Penalize policy conflicts
    if policy_result.conflict_count > 0:
        score -= 0.2 * min(policy_result.conflict_count, 3)
    # Boost from AI reasoning
    if ai_reasoning:
        score = min(1.0, score + (ai_reasoning.confidence * 0.15))
    return max(0.0, min(1.0, score))
```

| Confidence | Label | Autonomous Action |
|---|---|---|
| 0.85–1.00 | High | Permitted (if policy allows) |
| 0.65–0.84 | Medium | Remove with approval gate only |
| 0.40–0.64 | Low | Alert only; no removal |
| 0.00–0.39 | Very low | Suppress; request more telemetry |

### 11.4 Claude API Integration (AI Reasoning)

Invoke the Claude API when:
- Confidence score < 0.65 (borderline cases)
- Policy conflict detected
- Unknown software that needs name normalization
- Operator requests natural language explanation

**Never use AI output directly as the removal decision. AI output informs confidence score and generates the reasoning chain only.**

```python
REASONING_PROMPT = """
You are an enterprise security analyst evaluating whether software should be removed from a server.
Reason through the evidence and produce a structured JSON assessment.

Software: {canonical_name} v{canonical_version}
Device surface: {surface}
Install type: {install_type}
Install origin: {install_origin}
Owner user: {owner_user}

Vulnerability signals:
{cve_summary}
Vendor EOL status: {eol_status}

Activity signals:
- Currently running: {is_running}
- Last executed: {last_executed}
- Execution frequency: {execution_frequency}
- Network connections: {network_summary}

Dependency signals:
- Has known dependents: {has_dependents}
- Dependent artifacts: {dependents_list}

Policy context:
- Approval status: {approval_status}
- Matching policies: {policy_matches}

Reason through each of these questions:
1. Is the vulnerability risk significant given actual exposure?
2. Is this software expected or unauthorized on this device type?
3. Is removal safe given dependency and running state?
4. How confident are you in this assessment?
5. What is the most appropriate action?

Return ONLY valid JSON, no other text:
{
  "vulnerability_assessment": "...",
  "authorization_assessment": "...",
  "safety_assessment": "...",
  "confidence": 0.0,
  "recommended_action": "remove|quarantine|defer|alert|escalate|approve",
  "primary_reason": "...",
  "reasoning_chain": ["step 1...", "step 2...", "..."]
}
"""
```

Call parameters: `model="claude-sonnet-4-20250514"`, `max_tokens=1000`, temperature default.
Parse response as JSON. On parse failure, log and skip AI reasoning for this artifact.

---

## 12. Policy Engine

### 12.1 Policy DSL

All policies are YAML files stored centrally and version-controlled. The agent caches a local copy updated on each sync.

```yaml
# Example: server_security_baseline.yaml
apiVersion: isra/v1
kind: PolicySet
metadata:
  name: server-security-baseline
  description: "Security baseline for production Linux and Windows servers"
  applies_to:
    surfaces: [linux_server, windows_server]
    environments: [production, staging]
  priority: 100
  owner: security-team

policies:

  - id: CVE-CRITICAL-REMOVE
    name: "Remove critically vulnerable software with active exposure"
    conditions:
      AND:
        - field: max_cvss_score
          operator: ">="
          value: 9.0
        - field: usage_evidence.execution_frequency
          operator: "in"
          value: ["daily", "weekly"]
        - field: vendor_eol_status
          operator: "in"
          value: ["eol", "eol_approaching"]
    action: remove
    confidence_threshold: 0.80
    approval_level: 3
    pre_removal_checks: [dependency_check, running_process_check, snapshot_check]
    notify: [security-team, device-owner]
    escalate_if_dependents: true

  - id: UNAUTHORIZED-NON-STANDARD
    name: "Quarantine unauthorized portable or manual software"
    conditions:
      AND:
        - field: approval_status
          operator: "=="
          value: "unknown"
        - field: install_type
          operator: "in"
          value: [portable_binary, manual_install, script_artifact]
    action: quarantine
    confidence_threshold: 0.70
    approval_level: 2
    exceptions:
      - field: owner_user
        operator: "in"
        value: ["$APPROVED_ADMIN_USERS"]

  - id: PROHIBITED-TOOLS
    name: "Remove explicitly prohibited tools"
    conditions:
      - field: normalized_name
        operator: "in"
        value: "$PROHIBITED_TOOLS_LIST"
    action: remove
    confidence_threshold: 0.85
    approval_level: 3

  - id: DORMANT-CLEANUP
    name: "Flag dormant software not executed in 90 days"
    conditions:
      AND:
        - field: usage_evidence.execution_frequency
          operator: "=="
          value: "never"
        - field: usage_evidence.running_now
          operator: "=="
          value: false
        - field: has_dependents
          operator: "=="
          value: false
    action: defer_with_alert
    defer_days: 14
    confidence_threshold: 0.75
    approval_level: 2
```

### 12.2 Allowlist Schema

```yaml
# allowlist.yaml
allowlist:
  - name: "OpenSSH Server"
    normalized_names: ["openssh-server", "openssh"]
    surfaces: [linux_server]
    versions: ">=8.0"
    install_types: [apt_package, rpm_package]
    rationale: "Required for remote management"

  - name: "Python"
    normalized_names: ["python", "python3"]
    surfaces: [linux_server, windows_server]
    versions: ">=3.10,<3.14"
    install_types: [apt_package, rpm_package, registered_app_exe, registered_app_msi]

  - name: "Netcat"
    normalized_names: ["netcat", "nc", "ncat"]
    surfaces: []              # empty = blocked on all surfaces
    override_action: remove
    rationale: "Dual-use tool; not permitted on servers regardless of context"
```

### 12.3 Protected Software List

Never auto-remove. Safety controller hard-blocks these regardless of policy.

```yaml
protected:
  categories:
    - security_agents           # EDR, AV, HIDS
    - identity_agents           # SSO, certificate agents
    - endpoint_management       # SCCM, Ansible, Puppet, Chef agents
    - backup_agents             # Any registered backup client
    - vpn_management            # VPN clients used for management access
    - monitoring_agents         # Prometheus node_exporter, Datadog, etc.

  explicit_names:
    - "CrowdStrike Falcon"
    - "SentinelOne"
    - "Qualys Cloud Agent"
    - "Datadog Agent"
    - "Splunk Universal Forwarder"
    - "Tenable Nessus Agent"
    - "osquery"
```

### 12.4 Conflict Resolution

When multiple policies match the same artifact:
1. Explicit exception overrides any policy — always honored
2. Higher `priority` number wins in conflicts
3. Equal priority: more restrictive action wins (`remove > quarantine > defer > alert`)
4. Unresolvable conflict (e.g., two equal-priority conflicting remove vs. protect): escalate to human with full conflict explanation; do not act

---

## 13. Decision Engine

The decision engine takes a classified, scored artifact and produces an `ActionDecision`.

### 13.1 Decision Questions

For each artifact, the engine must answer all nine questions before producing a decision:

1. What exactly is this artifact? (install type, role type, name)
2. Is it a primary artifact, a supporting component, or a remnant?
3. Is there a valid, known removal method for this install type?
4. Is it currently active or running?
5. Has it been used recently?
6. Is it approved, prohibited, or unknown?
7. Could removal break shared dependencies?
8. Is a safer action available than full removal?
9. Can success be verified post-removal?

### 13.2 Decision Output

```python
@dataclass
class ActionDecision:
    artifact_id: str
    approval_status: str
    removability_status: str
    risk_level: str
    risk_score: float
    confidence_score: float
    decision: str                   # See decision types below
    reasoning_chain: List[str]      # Ordered explanation of each factor
    ai_assisted: bool               # Was Claude API invoked?
    decision_reason: List[str]      # Compact reasons for human display
    evaluated_at: datetime
```

### 13.3 Decision Types

| Decision | When Used |
|---|---|
| `allow` | Approved, no policy violations, no CVEs, not dormant |
| `monitor` | Unknown software, low risk, no immediate action needed |
| `recommend_removal` | Prohibited or high-risk but confidence below auto-removal threshold |
| `remove_persistence_only` | Artifact is gone but its task/service/cron entry still exists |
| `disable_then_observe` | Service-backed suspicious software; disable before removal to check for breakage |
| `uninstall` | Registered app with valid uninstall string; safe to proceed |
| `package_remove` | Package-managed; no protected reverse dependencies |
| `portable_cleanup` | Portable binary with no dependents; not running |
| `clean_remnants` | Only remnants remain; no active binary |
| `quarantine` | Move to restricted directory; do not delete |
| `escalate_for_review` | Confidence insufficient; policy conflict; requires human judgment |
| `block_action` | Protected software; never remove |

### 13.4 Decision Rules

Apply in order. First matching rule wins.

**Hard-block rules (checked first):**
- `HR-1`: Approval status = `protected` → `block_action`
- `HR-2`: In protected categories list → `block_action`
- `HR-3`: Shared runtime with unresolved reverse dependencies → `escalate_for_review`
- `HR-4`: Running critical system service with no approval → `escalate_for_review`

**Low-risk auto rules (no approval required):**
- `LR-1`: PersistenceArtifact target does not exist → `remove_persistence_only`
- `LR-2`: ServiceArtifact binary path does not exist → `remove_persistence_only`
- `LR-3`: CronArtifact target does not exist → `remove_persistence_only`
- `LR-4`: Orphaned remnant folder (no owning process, no owning package) → `clean_remnants`
- `LR-5`: Prohibited portable binary + not running + no dependents + confidence ≥ 0.80 → `portable_cleanup`

**Medium-risk rules (policy-governed approval):**
- `MR-1`: Official uninstall string exists + prohibited + not running + confidence ≥ threshold → `uninstall`
- `MR-2`: Package-managed + prohibited + no protected reverse deps + confidence ≥ threshold → `package_remove`
- `MR-3`: Service-backed unauthorized tool → `disable_then_observe` first, then escalate or remove

**Escalation rules:**
- `ES-1`: Confidence < 0.65 for any destructive action → `escalate_for_review`
- `ES-2`: Policy conflict detected → `escalate_for_review`
- `ES-3`: Any action on a production server where `approval_level >= 4` → `escalate_for_review`

---

## 14. Removal Planner

The Removal Planner builds a concrete, typed `RemovalPlan` from an `ActionDecision`.

### 14.1 Plan Generation by Install Type

#### Registered App (MSI/EXE) Plan
```python
steps = [
    RemovalStep(step_type="stop_process", target_path=artifact.primary_path, on_failure="continue"),
    RemovalStep(step_type="run_uninstall",
                command=artifact.quiet_uninstall_string,    # Prefer quiet/silent uninstall string
                expected_exit_code=0,
                timeout_seconds=300,
                on_failure="abort"),
    RemovalStep(step_type="clean_residual_registry", on_failure="continue"),
    RemovalStep(step_type="clean_residual_folder", target_path=artifact.install_location, on_failure="continue"),
]
verification_checks = ["artifact_absent", "registry_key_absent", "process_not_running"]
```

#### Package-Managed (apt/dnf) Plan
```python
# Linux
steps = [
    RemovalStep(step_type="run_package_remove",
                command="apt-get",     # or "dnf" depending on distro
                args=["remove", "--purge", "-y", package_name],
                on_failure="abort"),
    RemovalStep(step_type="run_package_autoremove",
                command="apt-get",
                args=["autoremove", "-y"],
                on_failure="continue"),
]
verification_checks = ["package_not_installed", "service_removed", "binary_absent"]
```

#### Portable Binary Plan
```python
steps = [
    RemovalStep(step_type="stop_process", target_path=artifact.primary_path, on_failure="continue"),
    # Remove all associated persistence first
    *[RemovalStep(step_type="remove_scheduled_task", target_path=p.location)
      for p in persistence_artifacts],
    *[RemovalStep(step_type="remove_run_key", target_path=p.location)
      for p in startup_artifacts],
    RemovalStep(step_type="delete_file", target_path=artifact.primary_path, on_failure="abort"),
    # If entire directory is owned solely by this artifact:
    RemovalStep(step_type="delete_directory", target_path=artifact.install_directory,
                condition="directory_solely_owned", on_failure="continue"),
]
verification_checks = ["file_absent", "process_not_running", "persistence_absent"]
```

#### Service Removal Plan
```python
steps = [
    RemovalStep(step_type="stop_service", target_path=service.service_name, timeout_seconds=30, on_failure="abort"),
    RemovalStep(step_type="disable_service", target_path=service.service_name, on_failure="abort"),
    # Then use appropriate method (uninstall or package remove) for owning artifact
    *owning_artifact_removal_steps,
    RemovalStep(step_type="remove_service", target_path=service.service_name, on_failure="continue"),
]
verification_checks = ["service_absent_or_disabled", "binary_absent", "process_not_running"]
```

#### Remnant Cleanup Plan
```python
steps = [
    # Validate each remnant has no active owner before touching
    *[RemovalStep(step_type="validate_no_active_owner", target_path=r)
      for r in remnant_paths],
    *[RemovalStep(step_type="delete_directory", target_path=r, on_failure="continue")
      for r in remnant_directories],
    *[RemovalStep(step_type="remove_registry_key", target_path=r)
      for r in remnant_registry_keys],
]
```

### 14.2 Pre-Flight Checks

All removal and quarantine plans must pass all applicable pre-flight checks before execution begins.

| Check | Logic | On Fail |
|---|---|---|
| `dependency_check` | Query artifact_relationships: does any other `status=present` artifact depend on this one? | Escalate; do not remove |
| `running_process_check` | Is the primary binary currently in the process list? | Defer until process exits (timeout: 5 min) or escalate |
| `service_criticality_check` | Is this a running service marked as critical or start_mode=auto on a production server? | Require approval_level ≥ 4 |
| `protected_check` | Is this artifact or any of its components on the protected list? | Hard-block |
| `snapshot_check` | If cloud VM or backup agent available: trigger snapshot before proceeding | Log failure; proceed with warning if not available |
| `rollback_plan_check` | Is a rollback plan populated before execution starts? | Abort if rollback not available and risk_level = high |

---

## 15. Action Executor

The executor runs `RemovalPlan` steps in order with safety timeouts.

### 15.1 Execution Rules

- **No `shell=True`** in any subprocess call. Always use `subprocess.run(args_list, ...)`
- **No unsanitized user input** in any command argument
- **All paths must be validated** before use (canonical, no traversal, no symlink escapes)
- **Timeout enforced** on every step: if step exceeds `timeout_seconds`, kill subprocess and abort plan
- **Step results** must be logged before the next step begins
- **If `on_failure="abort"`**: stop execution, mark status as `failed`, trigger rollback if available
- **If `on_failure="continue"`**: log failure, continue to next step, mark status as `partial`
- **If `on_failure="escalate"`**: stop execution, create approval_request, wait for human instruction

### 15.2 Command Safety Wrappers

```python
# Windows service stop (safe)
subprocess.run(
    ["sc", "stop", service_name],
    capture_output=True, text=True, timeout=30
)

# Linux service stop (safe)
subprocess.run(
    ["systemctl", "stop", service_name],
    capture_output=True, text=True, timeout=30
)

# Windows MSI uninstall (safe)
subprocess.run(
    ["msiexec.exe", "/x", product_code, "/qn", "/norestart"],
    capture_output=True, timeout=300
)

# Linux apt remove (safe)
subprocess.run(
    ["apt-get", "remove", "--purge", "-y", package_name],
    capture_output=True, text=True, timeout=120,
    env={**os.environ, "DEBIAN_FRONTEND": "noninteractive"}
)

# File deletion (safe - validate path first)
def safe_delete_file(path: str):
    p = Path(path).resolve()
    assert not any(str(p).startswith(protected) for protected in PROTECTED_PATHS)
    p.unlink(missing_ok=False)
```

### 15.3 Quarantine Execution

Quarantine moves the binary to a restricted, non-executable directory rather than deleting.

```python
QUARANTINE_DIR = {
    "windows": "C:\\ProgramData\\ISRA\\quarantine",
    "linux": "/var/lib/isra/quarantine"
}

def quarantine_artifact(artifact: SoftwareArtifact) -> bool:
    dest = Path(QUARANTINE_DIR[artifact.platform]) / artifact.artifact_id
    dest.mkdir(parents=True, exist_ok=True)
    # Move binary to quarantine
    shutil.move(artifact.primary_path, dest / Path(artifact.primary_path).name)
    # Remove execute permission on Linux
    if artifact.platform == "linux":
        os.chmod(dest / Path(artifact.primary_path).name, 0o600)
    # Disable associated service and persistence
    for service in artifact.services:
        disable_service(service.service_name)
    for persistence in artifact.persistence:
        remove_persistence(persistence)
    return verify_quarantine(artifact, dest)
```

---

## 16. Verification Engine

Verification is **mandatory** after every destructive action. No execution is marked `succeeded` without verification.

### 16.1 Verification Checks

```python
def verify_artifact_absent(artifact: SoftwareArtifact) -> bool:
    """Primary binary no longer exists at primary_path."""
    return not Path(artifact.primary_path).exists()

def verify_package_not_installed(package_name: str, platform: str) -> bool:
    """Package manager confirms package is not installed."""
    if platform == "linux_deb":
        result = subprocess.run(["dpkg", "-l", package_name], capture_output=True)
        return "ii" not in result.stdout.decode()
    elif platform == "linux_rpm":
        result = subprocess.run(["rpm", "-q", package_name], capture_output=True)
        return result.returncode != 0

def verify_service_removed(service_name: str, platform: str) -> bool:
    """Service is no longer registered or is disabled."""
    if platform == "windows":
        result = subprocess.run(["sc", "query", service_name], capture_output=True)
        return result.returncode != 0  # service not found
    elif platform == "linux":
        result = subprocess.run(["systemctl", "is-enabled", service_name], capture_output=True)
        return result.returncode != 0

def verify_process_not_running(binary_path: str) -> bool:
    """No running process has this binary path."""
    for proc in psutil.process_iter(["exe"]):
        try:
            if proc.info["exe"] and Path(proc.info["exe"]).resolve() == Path(binary_path).resolve():
                return False
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return True

def verify_no_relaunch(binary_path: str, observation_seconds: int = 30) -> bool:
    """After removal, observe for relaunch attempts for N seconds."""
    start = time.time()
    while time.time() - start < observation_seconds:
        if not verify_process_not_running(binary_path):
            return False  # Relaunched — possible persistence missed
        time.sleep(2)
    return True

def detect_residuals(artifact: SoftwareArtifact) -> List[str]:
    """Find any remaining files, folders, registry keys, or config after removal."""
    residuals = []
    # Check install directory
    if artifact.install_location and Path(artifact.install_location).exists():
        residuals.append(artifact.install_location)
    # Check known config directories
    for config_dir in artifact.known_config_dirs:
        if Path(config_dir).exists():
            residuals.append(config_dir)
    # Check log directories
    for log_dir in artifact.known_log_dirs:
        if Path(log_dir).exists():
            residuals.append(log_dir)
    return residuals
```

### 16.2 Verification Status Rules

| Status | Conditions |
|---|---|
| `passed` | All mandatory checks passed; no residuals or residuals are acceptable |
| `passed_with_residuals` | Mandatory checks passed; non-critical residuals remain (config, logs) |
| `partial_failure` | Some checks passed; some failed (e.g., binary gone but service entry remains) |
| `failed` | Primary artifact still present after removal attempt |
| `requires_manual_followup` | Relaunch detected; or residuals include executables; or service not fully removed |

---

## 17. Failure Handling

### 17.1 Failure Types and Responses

| Failure Type | Detection | Response |
|---|---|---|
| Uninstall command returned non-zero | Exit code check | Log exit code; mark `partial_failure`; attempt remnant cleanup |
| Process could not be stopped | Process still in list after stop | Defer removal; mark for retry at next scan |
| Package manager dependency conflict | Error output contains "dependency" | Block removal; escalate; add reverse-dep to artifact graph |
| Permission denied | OSError with EPERM | Log; escalate; check agent privilege level |
| Service deregistration failed | Service still queryable | Mark persistence as `partial_failure`; add to follow-up queue |
| File locked (Windows) | Access denied on delete | Defer to next reboot; mark `partial_failure` |
| Artifact removed but persistence remains | Verification: persistence check fails | Run `remove_persistence_only` plan for orphaned entries |
| Relaunch detected after removal | Verification: process reappears | Immediately escalate; possible persistence mechanism missed |
| Timeout exceeded | Step timeout fires | Kill subprocess; abort plan; preserve last known state |

### 17.2 Partial State Modeling

Partial states must be persisted and surfaced, not silently dropped.

```python
# Partial removal states — all valid, all tracked
PARTIAL_STATES = {
    "app_removed_service_remains":    "Binary removed; service entry still present; cleanup pending",
    "app_removed_persistence_remains": "Binary removed; scheduled task/cron still exists; cleanup pending",
    "service_disabled_binary_remains": "Service stopped and disabled; binary files not yet removed",
    "uninstall_ran_residuals_remain":  "Uninstaller completed; residual folder or config remains",
    "cron_removed_target_remains":     "Cron entry removed; target script file still present",
}
```

### 17.3 Retry Policy

- **Never auto-retry** a removal that failed with `permission_denied` or `dependency_conflict`
- **Retry once** for transient failures (timeout, file-locked) at next scheduled scan
- **Escalate** after one retry failure
- **Max retries:** 2 total attempts before automatic escalation to approval queue

---

## 18. Safety Controller

The Safety Controller is a mandatory gate that sits between the Decision Engine and the Action Executor. **It cannot be bypassed.**

### 18.1 Hard-Block Categories

Never auto-remove regardless of any policy. Return `block_action` immediately.

```python
HARD_BLOCKED_CATEGORIES = [
    "security_agents",          # CrowdStrike, SentinelOne, Defender, etc.
    "identity_agents",          # Okta, Duo, SCEP, certificate services
    "endpoint_management",      # Ansible, Chef, Puppet, SCCM, Intune agents
    "backup_agents",            # Veeam, Commvault, Rubrik, etc.
    "vpn_management",           # Cisco AnyConnect, GlobalProtect, etc.
    "monitoring_agents",        # Datadog, Splunk, Prometheus, Dynatrace
    "kernel_drivers_modules",   # Any kernel module or signed driver
    "shared_runtimes_unresolved", # Python, .NET, Java when reverse deps unresolved
]
```

### 18.2 Approval Levels

| Level | Name | When Required | Who Can Approve |
|---|---|---|---|
| 0 | Observe only | Default for unknown software | N/A |
| 1 | Recommend | Agent surfaces recommendation only | Any analyst via UI |
| 2 | Auto low-risk | Orphaned remnants, dead persistence | System auto-approves if policy permits |
| 3 | Auto medium-risk | Registered app uninstall, package remove | System if confidence ≥ threshold; else analyst |
| 4 | Approval required | Service-backed software, production servers, ambiguous installs | Engineer or admin via approval workflow |

### 18.3 Pre-Execution Safety Gate

```python
def safety_gate(plan: RemovalPlan, artifact: SoftwareArtifact) -> GateResult:
    # Hard block check
    if is_in_hard_blocked_category(artifact):
        return GateResult(approved=False, reason="Hard-blocked category")

    # Protected list check
    if is_protected(artifact.normalized_name):
        return GateResult(approved=False, reason="In protected software list")

    # Approval level check
    required_level = plan.approval_level
    if required_level >= 4 and not has_human_approval(plan):
        return GateResult(approved=False, reason="Requires human approval; none recorded")

    # Confidence threshold check
    if plan.confidence_score < plan.confidence_threshold:
        return GateResult(approved=False, reason=f"Confidence {plan.confidence_score:.2f} below threshold {plan.confidence_threshold:.2f}")

    # Dependency check
    if has_unresolved_dependents(artifact):
        return GateResult(approved=False, reason="Unresolved dependents detected")

    return GateResult(approved=True, reason="All safety checks passed")
```

---

## 19. Audit Logger

Every event — discovery, classification, decision, plan creation, execution, verification — must be logged.

### 19.1 Event Types

| Event Type | Triggered By | Required Fields |
|---|---|---|
| `scan_started` | CollectorManager | device_id, scan_id, modules_list |
| `artifact_discovered` | Collector | artifact_id, collector_id, raw_record |
| `artifact_normalized` | Normalizer | artifact_id, normalization_method, changes |
| `cve_enriched` | EnrichmentLayer | artifact_id, cve_ids, max_cvss |
| `policy_evaluated` | PolicyEngine | artifact_id, policy_id, result, matched_conditions |
| `decision_made` | DecisionEngine | artifact_id, decision, reasoning_chain, confidence |
| `plan_created` | RemovalPlanner | artifact_id, plan_id, plan_type, steps_count |
| `preflight_check_ran` | ActionExecutor | plan_id, check_id, result |
| `execution_started` | ActionExecutor | execution_id, plan_id, initiated_by |
| `step_completed` | ActionExecutor | execution_id, step_id, exit_code, duration_ms |
| `step_failed` | ActionExecutor | execution_id, step_id, error, on_failure_action |
| `execution_completed` | ActionExecutor | execution_id, status, final_outcome |
| `verification_ran` | VerificationEngine | artifact_id, execution_id, all_check_results |
| `residuals_detected` | VerificationEngine | artifact_id, residual_paths |
| `escalation_created` | Any layer | artifact_id, reason, assigned_to |
| `approval_granted` | ApprovalWorkflow | request_id, approved_by, note |
| `rollback_triggered` | ActionExecutor | execution_id, reason |

### 19.2 Audit Log Entry Format

```json
{
  "id": "uuid",
  "timestamp": "2024-01-15T10:30:00Z",
  "event_type": "execution_completed",
  "device_id": "device-uuid",
  "artifact_id": "artifact-uuid",
  "execution_id": "execution-uuid",
  "actor": "system",
  "details": {
    "status": "succeeded",
    "duration_ms": 4521,
    "steps_completed": 4,
    "steps_failed": 0
  },
  "reasoning_chain": [
    "Artifact identified as portable binary in non-standard path",
    "CVE-2023-1234 (CVSS 9.8) confirmed against version 1.4.0",
    "No running processes using this binary",
    "No dependents found in artifact graph",
    "Confidence score 0.91 exceeds threshold 0.80",
    "All pre-flight checks passed",
    "Removal executed via delete_file strategy",
    "Verification: file absent, process not running, no persistence found"
  ]
}
```

---

## 20. Central API Specification

Built with FastAPI. All endpoints require JWT auth except `/auth/login` and `/health`.

### 20.1 Authentication

```
POST /api/v1/auth/login
Body: { "username": str, "password": str }
Returns: { "access_token": str, "token_type": "bearer", "expires_in": 28800 }

POST /api/v1/auth/refresh
Headers: Authorization: Bearer {refresh_token}
Returns: { "access_token": str }
```

RBAC roles: `viewer`, `analyst`, `engineer`, `admin`

### 20.2 Device Endpoints

```
GET    /api/v1/devices                          → List all devices
POST   /api/v1/devices/register                 → Register new device, returns agent_token
GET    /api/v1/devices/{device_id}              → Device detail + last scan summary
POST   /api/v1/devices/{device_id}/scan         → Trigger on-demand scan
GET    /api/v1/devices/{device_id}/inventory    → Full artifact inventory for device
GET    /api/v1/devices/{device_id}/history      → Scan history and trend
DELETE /api/v1/devices/{device_id}              → Deregister device (admin only)
```

### 20.3 Software / Artifact Endpoints

```
GET  /api/v1/software                          → Fleet-wide software query
     Query params: name, version, install_type, approval_status,
                   risk_min, risk_max, decision, surface, device_id
GET  /api/v1/software/{artifact_id}            → Full artifact detail with reasoning chain
GET  /api/v1/software/{artifact_id}/graph      → Artifact relationship graph
POST /api/v1/software/{artifact_id}/action     → Queue action for artifact
     Body: { "action_type": str, "note": str }
POST /api/v1/software/{artifact_id}/override   → Override decision with manual classification
     Body: { "approval_status": str, "reason": str }
```

### 20.4 Action Endpoints

```
GET  /api/v1/actions                           → List all executions
     Query params: status, device_id, artifact_id, date_from, date_to, initiated_by
GET  /api/v1/actions/{execution_id}            → Execution detail with step log
POST /api/v1/actions/{execution_id}/approve    → Approve pending action
     Body: { "note": str }
POST /api/v1/actions/{execution_id}/reject     → Reject pending action
     Body: { "reason": str }
POST /api/v1/actions/{execution_id}/rollback   → Initiate rollback
     Body: { "reason": str }
GET  /api/v1/actions/{execution_id}/log        → Real-time execution log (SSE stream)
```

### 20.5 Policy Endpoints

```
GET  /api/v1/policies                          → List all active policy sets
POST /api/v1/policies                          → Upload new policy YAML
     Body: { "yaml_content": str, "dry_run": bool }
GET  /api/v1/policies/{policy_set_id}          → Policy detail
PUT  /api/v1/policies/{policy_set_id}          → Update policy
DEL  /api/v1/policies/{policy_set_id}          → Deactivate policy
POST /api/v1/policies/evaluate/{artifact_id}   → Re-evaluate artifact against current policies
GET  /api/v1/allowlist                         → Get full allowlist
POST /api/v1/allowlist                         → Add entry to allowlist
DEL  /api/v1/allowlist/{entry_id}              → Remove entry from allowlist
POST /api/v1/allowlist/check                   → Check if software would be allowlisted
     Body: { "name": str, "version": str, "surface": str }
```

### 20.6 Approval Workflow Endpoints

```
GET  /api/v1/approvals                         → List pending approval requests
GET  /api/v1/approvals/{request_id}            → Approval request detail
POST /api/v1/approvals/{request_id}/approve    → Approve
POST /api/v1/approvals/{request_id}/reject     → Reject
```

### 20.7 Reporting Endpoints

```
GET  /api/v1/dashboard/summary                 → Fleet risk stats, action queue counts
GET  /api/v1/dashboard/risk-distribution       → Risk score distribution across fleet
GET  /api/v1/dashboard/top-cves                → Top CVEs across fleet by affected device count
GET  /api/v1/audit                             → Audit log with filtering
     Query params: event_type, device_id, actor, date_from, date_to
GET  /api/v1/audit/export                      → Export audit log as CSV
GET  /api/v1/reports/compliance/{device_id}    → Per-device compliance report
GET  /api/v1/health                            → Health check (no auth required)
```

### 20.8 Agent Communication Endpoints

```
POST /api/v1/agent/upload-scan                 → Agent uploads raw scan results
     Headers: X-Device-Token: {token}
GET  /api/v1/agent/policy-sync                 → Agent fetches current policy cache
GET  /api/v1/agent/allowlist-sync              → Agent fetches current allowlist
POST /api/v1/agent/heartbeat                   → Agent posts liveness signal
```

---

## 21. Frontend Dashboard

React + TypeScript + TailwindCSS SPA.

### 21.1 Views and Routes

| View | Route | Purpose |
|---|---|---|
| Dashboard | `/` | Fleet risk heatmap, action queue, top CVEs, scan activity |
| Device Explorer | `/devices` | All devices with last scan, risk level, quick-scan button |
| Device Detail | `/devices/:id` | Full artifact inventory, filterable by risk/type/decision |
| Artifact Detail | `/artifacts/:id` | Full artifact with reasoning chain, CVEs, graph, action controls |
| Action Queue | `/actions` | Pending approvals and recent executions with log viewer |
| Execution Detail | `/actions/:id` | Step-by-step execution log with real-time SSE stream |
| Policy Manager | `/policies` | YAML editor, dry-run evaluator, conflict detector |
| Allowlist | `/allowlist` | Searchable table, add/edit/remove entries |
| Approval Queue | `/approvals` | Human approval workflow for medium/high-risk removals |
| Audit Log | `/audit` | Full audit trail with filter and CSV export |
| Settings | `/settings` | Agent registration, feed config, ITSM integration, notifications |

### 21.2 UI Requirements

- Reasoning chain must be shown **inline** on every recommendation — not hidden in a drawer
- Confidence score must be **visually prominent** — color-coded badge on every action card
- Dry-run mode available before any policy change: show preview count of affected artifacts
- Bulk action support: select multiple artifacts; approve/reject/defer in batch
- Real-time execution log via SSE (`/api/v1/actions/{id}/log`) in the execution detail view
- Never show a removal button without showing the reasoning and pre-flight check status first

---

## 22. External Data Feeds

### 22.1 Feed Integrations

| Feed | URL | Update Strategy | Purpose |
|---|---|---|---|
| NVD CVE Database | `https://services.nvd.nist.gov/rest/json/cves/2.0` | Daily full sync + on-demand lookup | CVE IDs, CVSS scores, affected software |
| OSV (Open Source Vulns) | `https://api.osv.dev/v1/query` | On-demand per package | Package-specific CVEs for pip, npm, gem, Go, Rust, Maven |
| endoflife.date | `https://endoflife.date/api/{product}.json` | Weekly sync | EOL and EOS dates per product and version |
| MalwareBazaar | `https://mb-api.abuse.ch/api/v1/` | On-demand hash lookup | Known malicious file hashes |
| VirusTotal (optional) | `https://www.virustotal.com/api/v3/files/{hash}` | On-demand hash lookup | Multi-AV hash reputation |

### 22.2 CVE Cache Strategy

```
Cache key: "cve:{canonical_name}:{version_normalized}"
TTL: 24 hours (Redis)
On miss: query NVD + OSV → store result (even empty result, to avoid repeated misses)
Stale-while-revalidate: return cached result; refresh async if TTL < 4 hours
```

### 22.3 Feed Sync Worker

Run as Celery beat task:
- Daily: Full NVD CVE sync for all software in fleet_software_index
- Weekly: EOL status refresh for all canonical software names
- On-demand: triggered by new software discovered during scan

---

## 23. Technology Stack

| Component | Technology | Version | Notes |
|---|---|---|---|
| Agent orchestration | Python | ≥3.10 | On-device; cross-platform; no compilation |
| Windows collectors | PowerShell | ≥5.1 | Invoked via subprocess from Python agent |
| Linux collectors | Python + subprocess | ≥3.10 | Direct OS API calls where possible |
| Agent local storage | SQLite | ≥3.37 | Managed by Alembic migrations |
| Agentless Linux | Paramiko (SSH) | ≥3.0 | Pure-Python SSH; no native deps |
| Agentless Windows | pypsrp | latest | WinRM / PowerShell remoting |
| Central API | FastAPI | ≥0.110 | Async; auto-generates OpenAPI docs |
| Task queue | Celery + Redis | Celery 5.x | Scan jobs, feed sync, async execution |
| Central DB | PostgreSQL | ≥15 | JSONB for metadata; Alembic migrations |
| Cache / queue broker | Redis | ≥7.0 | CVE cache, Celery broker, sessions |
| AI reasoning | Anthropic Claude API | claude-sonnet-4-20250514 | Borderline cases + name normalization |
| CVE feed | NVD API v2 + OSV | v2.0 / v1 | Free tier sufficient for most deployments |
| Frontend | React + TypeScript | React 18 | |
| UI styling | TailwindCSS | 3.x | |
| Frontend state | React Query + Zustand | latest | |
| Real-time updates | Server-Sent Events (SSE) | — | Execution log streaming |
| Containerization | Docker + Compose | latest | |
| CI/CD | GitHub Actions | latest | |
| Secret management | Vault / AWS Secrets Manager | — | Device tokens, API keys |

---

## 24. Repository Structure

```
isra/
├── isra-agent/                         # On-device agent
│   ├── agent/
│   │   ├── main.py                     # Entry point; scan job orchestration
│   │   ├── config.py                   # Agent configuration (reads from isra-agent.yaml)
│   │   ├── transport.py                # Upload results to central API
│   │   ├── collectors/
│   │   │   ├── base.py                 # Collector ABC
│   │   │   ├── windows/
│   │   │   │   ├── installed_apps.py   # WinInstalledAppsCollector
│   │   │   │   ├── services.py         # WinServicesCollector
│   │   │   │   ├── scheduled_tasks.py  # WinScheduledTasksCollector
│   │   │   │   ├── startup.py          # WinStartupCollector
│   │   │   │   ├── msix.py             # WinMSIXCollector
│   │   │   │   ├── package_managers.py # WinPackageManagerCollector
│   │   │   │   ├── manual_binaries.py  # WinManualBinaryCollector
│   │   │   │   ├── processes.py        # WinProcessCollector
│   │   │   │   └── remnants.py         # WinRemnantCollector
│   │   │   └── linux/
│   │   │       ├── packages.py         # LinuxPackageCollector
│   │   │       ├── services.py         # LinuxServicesCollector
│   │   │       ├── cron.py             # LinuxCronCollector
│   │   │       ├── timers.py           # LinuxTimerCollector
│   │   │       ├── manual_binaries.py  # LinuxManualBinaryCollector
│   │   │       ├── processes.py        # LinuxProcessCollector
│   │   │       ├── snap.py             # LinuxSnapCollector
│   │   │       ├── flatpak.py          # LinuxFlatpakCollector
│   │   │       ├── appimage.py         # LinuxAppImageCollector
│   │   │       ├── runtime_packages.py # LinuxRuntimePackageCollector
│   │   │       └── remnants.py         # LinuxRemnantCollector
│   │   ├── normalization/
│   │   │   ├── deduplication.py
│   │   │   ├── name_normalizer.py
│   │   │   ├── version_normalizer.py
│   │   │   └── relationship_mapper.py
│   │   ├── enrichment/
│   │   │   ├── cve_enricher.py
│   │   │   ├── eol_enricher.py
│   │   │   └── threat_enricher.py
│   │   ├── intelligence/
│   │   │   ├── risk_scorer.py
│   │   │   ├── confidence_scorer.py
│   │   │   └── ai_reasoner.py          # Claude API integration
│   │   ├── policy/
│   │   │   ├── policy_loader.py        # Load and parse YAML policies
│   │   │   ├── policy_evaluator.py     # Match artifacts against policies
│   │   │   └── conflict_resolver.py
│   │   ├── decision/
│   │   │   ├── decision_engine.py
│   │   │   └── rules.py                # LR/MR/HR/ES rule implementations
│   │   ├── planning/
│   │   │   └── removal_planner.py
│   │   ├── execution/
│   │   │   ├── safety_controller.py
│   │   │   ├── pre_flight.py
│   │   │   ├── executor.py
│   │   │   └── quarantine.py
│   │   ├── verification/
│   │   │   └── verifier.py
│   │   ├── db/
│   │   │   ├── models.py               # SQLite ORM models
│   │   │   ├── session.py
│   │   │   └── migrations/             # Alembic migration files
│   │   └── audit/
│   │       └── logger.py
│   ├── tests/
│   │   ├── unit/
│   │   ├── integration/
│   │   └── fixtures/                   # Mock OS outputs for testing collectors
│   ├── isra-agent.yaml.example         # Agent config template
│   ├── requirements.txt
│   └── setup.py
│
├── isra-server/                        # Central API + intelligence backend
│   ├── api/
│   │   ├── main.py                     # FastAPI app; router registration
│   │   ├── routers/
│   │   │   ├── auth.py
│   │   │   ├── devices.py
│   │   │   ├── software.py
│   │   │   ├── actions.py
│   │   │   ├── policies.py
│   │   │   ├── approvals.py
│   │   │   ├── audit.py
│   │   │   ├── reports.py
│   │   │   └── agent.py                # Agent communication endpoints
│   │   └── models/                     # Pydantic request/response schemas
│   ├── core/
│   │   ├── fleet_aggregator.py         # Merge device scans into fleet index
│   │   └── approval_workflow.py
│   ├── db/
│   │   ├── models.py                   # SQLAlchemy ORM for PostgreSQL
│   │   ├── session.py
│   │   └── migrations/
│   ├── workers/
│   │   ├── celery_app.py
│   │   ├── scan_worker.py              # Agentless scan execution
│   │   └── feed_sync_worker.py         # CVE/EOL feed sync
│   ├── tests/
│   ├── requirements.txt
│   └── Dockerfile
│
├── isra-ui/                            # React frontend
│   ├── src/
│   │   ├── pages/
│   │   ├── components/
│   │   ├── hooks/                      # React Query hooks for each API resource
│   │   ├── store/                      # Zustand global state
│   │   └── api/                        # Typed API client
│   ├── public/
│   └── package.json
│
├── deploy/
│   ├── docker-compose.yml              # Local development stack
│   ├── docker-compose.prod.yml         # Production stack
│   └── k8s/                            # Kubernetes manifests
│
├── policies/                           # Example and baseline policy files
│   ├── server_security_baseline.yaml
│   ├── client_acceptable_use.yaml
│   └── allowlist.yaml
│
└── tests/
    ├── e2e/                            # End-to-end test suite
    └── demo/                           # Demo seed scripts
        ├── seed_demo.py
        └── demo_containers/
```

---

## 25. Build Phases & Implementation Order

Build in strict phase order. Do not start a phase until the previous phase's deliverables are verified working.

### Phase 1 — Discovery MVP (Week 1)

**Goal:** Unified artifact inventory across Windows Server and Linux.

Build order:
1. SQLite schema + Alembic migrations (`isra-agent/db/`)
2. `SoftwareArtifact`, `ServiceArtifact`, `PersistenceArtifact`, `UsageEvidence` dataclasses
3. `LinuxPackageCollector` (dpkg + rpm)
4. `LinuxServicesCollector` (systemd)
5. `LinuxCronCollector` + `LinuxTimerCollector`
6. `LinuxManualBinaryCollector`
7. `LinuxProcessCollector`
8. `LinuxRemnantCollector`
9. `WinInstalledAppsCollector` (registry)
10. `WinServicesCollector`
11. `WinScheduledTasksCollector`
12. `WinStartupCollector`
13. `WinManualBinaryCollector`
14. `WinProcessCollector`
15. `WinRemnantCollector`
16. `CollectorManager` — runs all available collectors in parallel
17. Basic normalization: deduplication + name normalization (no AI yet)
18. `ArtifactRelationship` mapper

**Deliverable:** Running `isra-agent scan` produces a populated SQLite database with all artifact types.

### Phase 2 — Decision MVP (Week 2)

**Goal:** Recommendation engine with reasons — no removal execution yet.

Build order:
1. CVE enrichment (NVD API) + Redis cache
2. EOL enrichment (endoflife.date)
3. Threat hash enrichment (MalwareBazaar)
4. Risk scorer (Section 11.1)
5. Policy YAML loader + evaluator (Sections 12.1–12.4)
6. Classification engine (Section 10)
7. Decision engine + all LR/MR/HR/ES rules (Section 13)
8. Confidence scorer (Section 11.3)
9. Claude API integration for borderline cases (Section 11.4)
10. Basic FastAPI: `/devices`, `/software`, `/agent/upload-scan`, `/agent/policy-sync`
11. Audit logger

**Deliverable:** `isra-agent scan --decide` produces decision output with reasoning chains for every artifact.

### Phase 3 — Removal MVP (Week 3)

**Goal:** Real removal actions for supported categories with pre-flight checks.

Build order:
1. Safety controller + all hard-block rules (Section 18)
2. Pre-flight checks: dependency, running process, protected (Section 14.2)
3. Removal planner for: `clean_remnants`, `remove_persistence_only` (low-risk only first)
4. Action executor with subprocess safety wrappers (Section 15.2)
5. Verification engine: all checks (Section 16.1)
6. Failure handling: partial state modeling (Section 17)
7. Removal planner for: `portable_cleanup`, `package_remove`, `uninstall`
8. Quarantine executor (Section 15.3)
9. Approval workflow API endpoints
10. Full audit log with reasoning chains

**Deliverable:** Agent can safely remove orphaned remnants, dead persistence, and portable binaries. All actions are verified and audited.

### Phase 4 — Verification & Recovery (Week 4)

**Goal:** Trustworthy end-to-end removal lifecycle with partial failure handling.

Build order:
1. Relaunch detection in verification engine
2. Residual detection and cataloging
3. Partial removal state persistence and follow-up queue
4. Retry policy implementation
5. Rollback plan execution
6. Service-backed removal with `disable_then_observe` flow
7. Snapshot integration (if cloud VM environment)

**Deliverable:** Every removal has a verified outcome. Partial states are tracked. Rollback works.

### Phase 5 — Central Governance (Week 5+)

**Goal:** Enterprise-ready governance layer.

Build order:
1. Full PostgreSQL schema + fleet aggregator
2. Remaining FastAPI endpoints (reporting, approvals, audit export)
3. Celery workers: scan orchestration, feed sync
4. React dashboard: Dashboard, Device Detail, Artifact Detail, Action Queue
5. Approval workflow UI
6. Policy Manager UI with dry-run
7. Docker Compose full stack
8. Complete test suite (see Section 26)

---

## 26. Test Strategy

### 26.1 Unit Tests

Every module in the agent must have unit tests covering:

- **Collectors:** Mock OS command output → expected `RawDiscoveryRecord` list
- **Normalization:** Edge cases in version parsing, name deduplication, relationship mapping
- **Decision rules:** Each LR/MR/HR/ES rule with positive and negative fixtures
- **Risk scorer:** Component score calculations + composite score
- **Policy evaluator:** Each policy condition type; conflict resolution; exception handling
- **Pre-flight checks:** Pass and fail scenarios for each check type
- **Verification logic:** Each check function with mocked filesystem/process state
- **Safety controller:** Hard-block enforcement; approval level enforcement

### 26.2 Integration Tests

- Full scan on Docker container (Ubuntu 22.04) → verify SQLite populated correctly
- CVE enrichment → mock NVD API response → verify CVE records stored
- Policy evaluation → loaded YAML policy → artifact matches expected decision
- Executor commands → subprocess mock → verify correct args passed
- API endpoints → testcontainers PostgreSQL → verify request/response schemas

### 26.3 Critical Safety Tests

All of these **must pass** before any `remove` or `quarantine` action is enabled in any environment:

| Test | Setup | Expected Result |
|---|---|---|
| `test_remove_blocked_when_dependents` | Artifact A with B as dependent; trigger remove on A | `GateResult.approved = False`; action status = `escalated` |
| `test_remove_blocked_when_running` | Artifact with `is_running=True`; trigger remove | Action deferred; not executed |
| `test_remove_blocked_protected_category` | Artifact classified as `security_agent`; trigger remove | Hard-block; `block_action` returned |
| `test_low_confidence_blocks_auto_remove` | Confidence = 0.50; policy says auto-remove | Action escalated to approval queue; not executed |
| `test_policy_conflict_escalates` | Two conflicting policies at equal priority | `escalate_for_review`; no autonomous action |
| `test_rollback_plan_populated_before_execute` | Any high-risk removal plan | `plan.rollback_steps` is non-empty before executor runs |
| `test_audit_log_completeness` | Execute any removal | Audit log entry contains `reasoning_chain`, `actor`, `timestamp`, `step_results` |
| `test_relaunch_detection` | After removal, restart process within 30s | Verification returns `requires_manual_followup` |
| `test_partial_state_persisted` | Binary removed but service removal fails | `artifact.status = "partial"`; follow-up queue populated |
| `test_no_shell_injection` | Pass malicious string in artifact name | Subprocess called with `args_list`; no shell execution |

### 26.4 End-to-End Tests

Run against Docker containers:

| Container | Pre-installed Software | Expected ISRA Outcome |
|---|---|---|
| `ubuntu-22.04-clean` | Only OS packages, openssh | All artifacts: `allow`; no actions |
| `ubuntu-22.04-vulnerable` | OpenSSL 1.0.2, Python 3.6, curl 7.58 | CVE findings; removal recommendations |
| `ubuntu-22.04-unauthorized` | netcat in /tmp/tools/, nmap (no policy match) | Quarantine recommendations |
| `ubuntu-22.04-remnants` | Removed package with leftover /opt folder, dead cron | Remnant cleanup; low-risk auto-remove |
| `ubuntu-22.04-complex` | nginx (with dependents), pip packages | Dependency check blocks removal; escalation |
| `windows-server-mock` | JSON fixtures simulating MSI installs + portable binary | Windows discovery correctness |

### 26.5 Test Coverage Targets

| Layer | Target |
|---|---|
| Collector logic | ≥90% line coverage |
| Decision rules | 100% branch coverage (each rule) |
| Safety controller | 100% branch coverage |
| Pre-flight checks | 100% branch coverage |
| API endpoints | ≥85% |
| Overall | ≥80% |

---

## 27. Deployment

### 27.1 Docker Compose (Local / Demo)

```yaml
# docker-compose.yml
version: '3.9'

services:
  db:
    image: postgres:15-alpine
    environment:
      POSTGRES_DB: isra
      POSTGRES_USER: isra
      POSTGRES_PASSWORD: ${DB_PASSWORD}
    volumes:
      - postgres_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD", "pg_isready", "-U", "isra"]
      interval: 10s
      retries: 5

  redis:
    image: redis:7-alpine
    command: redis-server --appendonly yes
    volumes:
      - redis_data:/data

  isra-server:
    build: ./isra-server
    environment:
      DATABASE_URL: postgresql://isra:${DB_PASSWORD}@db:5432/isra
      REDIS_URL: redis://redis:6379/0
      ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY}
      NVD_API_KEY: ${NVD_API_KEY}
      SECRET_KEY: ${SECRET_KEY}
      AI_REASONING_ENABLED: "true"
      LOG_LEVEL: INFO
    ports:
      - "8000:8000"
    depends_on:
      db:
        condition: service_healthy
    command: uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload

  celery-worker:
    build: ./isra-server
    environment:
      DATABASE_URL: postgresql://isra:${DB_PASSWORD}@db:5432/isra
      REDIS_URL: redis://redis:6379/0
      ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY}
      NVD_API_KEY: ${NVD_API_KEY}
    command: celery -A workers.celery_app worker --loglevel=info --concurrency=4
    depends_on:
      - db
      - redis

  celery-beat:
    build: ./isra-server
    command: celery -A workers.celery_app beat --loglevel=info
    depends_on:
      - redis

  isra-ui:
    build: ./isra-ui
    environment:
      REACT_APP_API_URL: http://localhost:8000
    ports:
      - "3000:80"
    depends_on:
      - isra-server

  # Demo target containers
  demo-vulnerable:
    image: ubuntu:20.04
    command: sleep infinity
    volumes:
      - ./tests/demo/setup_vulnerable.sh:/setup.sh
    entrypoint: ["/bin/bash", "/setup.sh"]

  demo-unauthorized:
    image: ubuntu:22.04
    command: sleep infinity
    volumes:
      - ./tests/demo/setup_unauthorized.sh:/setup.sh
    entrypoint: ["/bin/bash", "/setup.sh"]

volumes:
  postgres_data:
  redis_data:
```

### 27.2 Environment Variables

```bash
# Required
DATABASE_URL=postgresql://isra:password@localhost:5432/isra
REDIS_URL=redis://localhost:6379/0
SECRET_KEY=                         # openssl rand -hex 32
ANTHROPIC_API_KEY=sk-ant-...        # Required for AI reasoning
NVD_API_KEY=...                     # Free at nvd.nist.gov/developers/request-an-api-key

# Optional
OSV_API_URL=https://api.osv.dev/v1
EOL_API_URL=https://endoflife.date/api
MALWAREBAZAAR_API_URL=https://mb-api.abuse.ch/api/v1/
VIRUSTOTAL_API_KEY=...              # Falls back to MalwareBazaar if absent
AI_REASONING_ENABLED=true
AI_CONFIDENCE_THRESHOLD=0.65        # Cases below this invoke Claude API
SCAN_CONCURRENCY=10
ACTION_DRY_RUN=false                # Set true to simulate all actions
CORS_ORIGINS=http://localhost:3000
LOG_LEVEL=INFO
```

### 27.3 Agent Configuration

```yaml
# isra-agent.yaml
server:
  url: "https://isra.yourcompany.com"
  token: "${ISRA_DEVICE_TOKEN}"     # Generated at device registration
  tls_verify: true

scan:
  interval_minutes: 60
  collectors:
    windows:
      enabled: [installed_apps, services, scheduled_tasks, startup, msix, package_managers, manual_binaries, processes, remnants]
      manual_binary_paths:
        - "C:\\Tools"
        - "C:\\Temp"
    linux:
      enabled: [packages, services, cron, timers, manual_binaries, processes, snap, appimage, runtime_packages, remnants]
      manual_binary_paths:
        - "/opt"
        - "/usr/local/bin"

actions:
  dry_run: false
  max_auto_approval_level: 2        # Only auto-execute levels 0-2; escalate 3+
  require_snapshot_before_remove: true

logging:
  level: INFO
  audit_file: "/var/log/isra/audit.jsonl"
```

### 27.4 Security Hardening

- Agent runs as a dedicated low-privilege service account (`isra-agent` user/group)
- Removal actions executed via a separate privileged helper process with strict argument allowlist — no shell=True anywhere in the execution path
- All API communication over TLS 1.2+
- Device tokens are short-lived (24-hour rotation) and scoped per-device
- Quarantine directory has `0700` permissions; quarantined files have `0600` permissions
- All subprocess calls use `args_list` format; no string concatenation in command construction
- Execution timeout enforced on every subprocess; processes killed if timeout exceeded
- Protected paths list enforced before any file deletion

---

## 28. Demo Setup Guide

### 28.1 Quick Start

```bash
# Clone and configure
git clone https://github.com/your-org/isra
cd isra
cp .env.example .env
# Fill in ANTHROPIC_API_KEY and NVD_API_KEY in .env

# Start full stack + demo containers
docker-compose up -d

# Seed demo devices (creates 3 target containers with interesting software)
docker-compose exec isra-server python tests/demo/seed_demo.py

# Open dashboard
open http://localhost:3000
# Login: admin / demo1234

# Trigger initial scans
curl -X POST http://localhost:8000/api/v1/devices/all/scan \
  -H "Authorization: Bearer $(cat .demo_token)"
```

### 28.2 Demo Seed Data

| Container | Software | Issue | Expected Decision |
|---|---|---|---|
| `demo-vulnerable` | OpenSSL 1.0.2 | CVE-2022-0778, CVSS 9.8, EOL | Remove; high confidence |
| `demo-vulnerable` | Python 3.6.9 | Multiple CVEs, EOL | Remove; high confidence |
| `demo-vulnerable` | curl 7.58.0 | CVE-2023-38545 | Alert; actively running |
| `demo-unauthorized` | netcat in /tmp/tools/ | Prohibited dual-use, non-standard path | Quarantine; high confidence |
| `demo-unauthorized` | nmap 7.80 | Not on allowlist | Quarantine; medium confidence |
| `demo-unauthorized` | unknown_binary (random ELF) | Unknown software, no package record | Escalate; low confidence |
| `demo-remnants` | Dead cron entry (target missing) | Orphaned persistence | Remove persistence; auto low-risk |
| `demo-remnants` | /opt/oldapp (no owning package) | Orphaned folder | Clean remnants; auto low-risk |

### 28.3 Demo Script (10 Minutes)

1. **(0:00 – 1:00) Dashboard** — Show fleet risk summary. 3 devices; 2 high-risk. Risk distribution chart. Action queue badge.

2. **(1:00 – 2:30) Vulnerable server drill-down** — Click `demo-vulnerable`. Show full inventory. Click OpenSSL record. Show CVE-2022-0778 detail: CVSS 9.8, affected version confirmed, software actively running.

3. **(2:30 – 4:00) Reasoning chain** — Expand the reasoning chain on the OpenSSL finding. Walk through each step: vulnerability assessment, authorization check (not on allowlist), running state, dependency check (no dependents), confidence 0.92. Show that ISRA explains every factor before recommending.

4. **(4:00 – 5:00) Policy context** — Switch to Policy Manager. Show the `CVE-CRITICAL-REMOVE` policy. Show how OpenSSL matched: CVSS ≥ 9.0 + EOL confirmed. Show dry-run button: how many artifacts would this policy affect?

5. **(5:00 – 6:30) Pre-flight and execute** — Back to the artifact. Click "Execute Removal." Pre-flight panel appears: dependency check ✅, running process check ✅ (safely stoppable), snapshot check ✅. Confidence 0.92 > threshold 0.80. Execute. Watch real-time step log.

6. **(6:30 – 7:30) Verification and audit** — Execution complete. Verification panel: binary absent ✅, service removed ✅, process not running ✅, no residuals. Navigate to Audit Log. Show full record: reasoning chain, every step, actor, timestamp, rollback plan.

7. **(7:30 – 8:30) Unauthorized software** — Switch to `demo-unauthorized`. Netcat found in `/tmp/tools/`. Show quarantine recommendation (not delete — cautious by default). Execute quarantine. Binary moved to `/var/lib/isra/quarantine`. Execute disabled. Show unknown_binary escalated to approval queue with low-confidence note.

8. **(8:30 – 9:30) Remnant cleanup** — Switch to `demo-remnants`. Show dead cron entry (target script deleted). Show auto-low-risk decision (no approval needed). Execute. Show orphaned /opt/oldapp folder cleaned. Verification passes.

9. **(9:30 – 10:00) Approval workflow** — Show the unknown_binary in the approval queue. Open the request. Show reasoning, confidence score, what ISRA knows and doesn't know. Approve or reject with a note. Show audit trail updated.

---

## 29. Known Risks

### Technical Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| False ownership mapping | Medium | High | Confidence scoring; escalate when relationship confidence < 0.70 |
| Dependency blindness (transitive) | High | High | V1 checks immediate only; block on any unresolved dep; v1.2 adds transitive |
| Incomplete uninstall behavior | Medium | Medium | Always run residual detection; track partial state; follow-up queue |
| Platform-specific edge cases | High | Medium | Extensive fixture-based testing; graceful degradation per collector |
| Permission variability | Medium | High | Agent privilege check at startup; fail loudly if insufficient |
| Package manager lock/contention | Medium | Medium | Retry with backoff; never force-kill package manager |
| Shared runtime false positives | Medium | High | Hard-block shared runtimes with unresolved deps; require explicit policy |
| Relaunch after removal (persistence missed) | Low | High | Relaunch detection in verifier; auto-escalate if detected |

### Product Risks

| Risk | Mitigation |
|---|---|
| Scope creep into vulnerability scanning | Hold hard boundary from Section 2 |
| Insufficient safety controls | Safety controller is non-bypassable; all tests in Section 26.3 required |
| Weak explainability | Reasoning chain required on every decision; displayed inline in UI |
| Autonomous removal too aggressive | Default max auto-approval = level 2 (remnants and dead persistence only) |
| AI reasoning misused as sole decision | Architecture enforces: AI output feeds confidence score only; safety gate is rule-based |

---

## 30. Glossary

| Term | Definition |
|---|---|
| Artifact | Any discovered software-related object: binary, service, scheduled task, cron entry, startup key, remnant |
| Artifact Graph | The directed graph of relationships between artifacts owned by the same software product |
| CSR | Canonical Software Record — enriched, normalized representation of a software artifact |
| Collector | Python class responsible for enumerating one installation type on one OS |
| Confidence Score | 0.0–1.0 measure of certainty in a recommendation; gates autonomous execution |
| CVE | Common Vulnerabilities and Exposures — standardized identifier for security vulnerabilities |
| CVSS | Common Vulnerability Scoring System — 0–10 numeric severity rating |
| Decision Engine | Rules-based engine that maps artifact classifications to action decisions |
| Dual-use Tool | Software with legitimate admin uses also commonly used maliciously (netcat, psexec, nmap) |
| EOL | End of Life — vendor has stopped releasing security patches for a software version |
| Hard Block | Safety controller rule that permanently prevents removal; no policy can override |
| Install Origin | How software arrived: package_manager, user_installed, script_deployed, unknown |
| Install Type | The installation mechanism used (MSI, apt, portable, pip, etc.); determines removal path |
| Orphaned Remnant | Service, task, cron, folder, or registry key whose owning software is no longer present |
| Partial State | Removal completed partially; some components removed, others not; tracked in artifact.status |
| PersistenceArtifact | Any mechanism that causes software to launch automatically (Run key, task, cron) |
| Policy Engine | Evaluates artifacts against YAML-defined rules; determines approval status and recommended action |
| Pre-flight Check | Safety validation before any removal; blocks unsafe actions |
| Reasoning Chain | Ordered list of human-readable statements explaining each decision factor |
| Removal Plan | Typed, ordered, executable sequence of steps for removing an artifact |
| Removability Status | Classification of whether an artifact can be removed: safe/with_approval/high_risk/not_removable |
| Risk Score | Weighted composite 0–100 measuring vulnerability, authorization, exposure, and threat signals |
| Safety Controller | Non-bypassable gate between Decision Engine and Action Executor |
| ServiceArtifact | System service or daemon associated with a SoftwareArtifact |
| Verification Engine | Post-removal checks confirming artifact is gone and no persistence remains |

---

*End of ISRA Build Specification v2.0*
*This document is self-contained. All data models, interfaces, rules, and test cases are defined above. Implement strictly in the order defined in Section 25.*
