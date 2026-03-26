# Intelligent Software Removal Agent — Build Specification

## 1. Purpose

This document is a build-ready specification for an **Intelligent Software Removal Agent** focused on **Windows Server and Linux servers first**, with an architecture that can later expand to endpoints.

The goal is to build an agent that can:
- discover software in multiple installation forms,
- determine what the software actually is,
- understand whether it is removable,
- choose the safest removal strategy,
- execute the removal,
- verify the outcome,
- clean remnants,
- avoid breaking the system,
- and provide a clear audit trail.

This is **not** a generic inventory scanner and **not** a generic patching tool.
This is a **software discovery + decision + removal + verification agent**.

---

## 2. Product Definition

### 2.1 Core Product Statement

An **Intelligent Software Removal Agent** is an on-device and centrally governed system that identifies removable software artifacts, reasons about their context and risk, executes the appropriate removal path, verifies success, and preserves system stability.

### 2.2 What It Must Do

The product must support the following end-to-end lifecycle:

1. **Discover** software and related artifacts.
2. **Normalize** raw findings into meaningful entities.
3. **Classify** artifacts by install type and role.
4. **Assess** approval status, usage, criticality, and risk.
5. **Plan** the correct removal method.
6. **Execute** removal safely.
7. **Verify** that the artifact and related persistence are gone.
8. **Recover** or escalate when removal is incomplete or unsafe.
9. **Audit** everything.

### 2.3 What It Must Not Be in V1

The V1 agent should **not** try to be:
- a full vulnerability scanner,
- a full EDR,
- a general DEX platform,
- a license reconciliation platform,
- a universal package manager,
- an unrestricted autonomous admin agent.

---

## 3. Problem Statement

Enterprise software removal is hard because “software” exists in many forms beyond standard installed application inventory.

Typical enterprise tools see only a subset of:
- registered installed applications,
- package-managed applications,
- some services,
- some browser extensions,
- some vulnerability-associated software.

They often do **not** fully handle:
- manually dropped binaries,
- portable applications,
- user-local software,
- scripts,
- services without clean ownership,
- cron jobs and scheduled tasks,
- app remnants after uninstall,
- startup persistence,
- supporting helpers and updaters,
- local runtimes and shared dependencies,
- non-standard install locations,
- partial removal validation.

A removal agent must solve for **real artifact shape**, not just “application name.”

---

## 4. Scope

## 4.1 V1 Scope

V1 should target:
- **Windows Server**
- **Linux servers**

### Supported software categories in V1
1. OS-registered or package-managed applications
2. Manually installed or dropped binaries
3. Services / daemons
4. Scheduled tasks / cron jobs / systemd timers
5. Startup / persistence artifacts
6. Orphaned remnants

### Optional V1.5 categories
7. Browser extensions on server-class jump boxes / admin hosts
8. User-local software in admin home directories
9. Internal scripts and automation artifacts

## 4.2 Out of Scope for Initial Release

- Drivers and kernel modules auto-removal
- Shared runtime auto-removal
- Security agent removal without explicit protected bypass
- Full dependency graphing across every software family
- Containers on orchestrated production clusters
- Endpoint consumer-style optimization use cases

---

## 5. Core Design Principles

### 5.1 Rules First, Intelligence Second
Use deterministic discovery, policy, and action logic first.
Use AI for:
- classification assistance,
- name normalization,
- explanation,
- recommendation ranking,
- operator summaries.

Do **not** let an LLM directly decide destructive actions without rule-based safety gates.

### 5.2 Safe by Default
If removability is uncertain, the agent should:
- recommend,
- ask for approval,
- or stop.

### 5.3 Removal Is a Workflow
Removal is not “delete file.”
It is:
- identify,
- stop active execution,
- remove persistence,
- remove primary artifact,
- clean supporting remnants,
- verify,
- record.

### 5.4 Every Action Must Be Explainable
For every removal, the system must be able to state:
- what it found,
- why it thinks it is removable,
- why the selected removal path is correct,
- what it changed,
- how it verified success,
- what remains unresolved.

### 5.5 Hybrid Architecture
Keep real-time collection and action on the device.
Keep policy, analytics, fleet learning, and approvals in a central service.

---

## 6. Supported Installation Types

The agent must classify software into installation types because removal depends on type.

### 6.1 Windows Installation Types
- MSI-installed application
- EXE-installed application
- MSIX/AppX package
- Service-backed software
- Scheduled-task-based software
- Startup-folder or Run-key software
- Portable binary / unpacked folder
- Manually copied internal tool
- User-local install under profile paths
- Script-backed automation artifact
- Orphaned remnant

### 6.2 Linux Installation Types
- Package-managed application (`apt`, `dnf`, `yum`, `zypper`, `rpm`, `dpkg`)
- Binary placed in `/usr/local/bin`, `/opt`, or custom path
- Manually extracted tarball-based tool
- systemd service-backed application
- cron-based or timer-based automation artifact
- User-local install in home directories
- Script-based install
- Orphaned config, service, or file remnant

### 6.3 Install Type Priority
If multiple types match, classify based on strongest removal authority:
1. Official package/app metadata
2. Service/daemon ownership
3. Scheduled persistence ownership
4. Portable/manual artifact
5. Remnant-only state

---

## 7. Artifact Model

The agent should not model only “app.”
It should model a graph of related artifacts.

## 7.1 Core Entities

### SoftwareArtifact
Represents any discovered software-related object.

Fields:
- `artifact_id`
- `artifact_type`
- `name`
- `normalized_name`
- `version`
- `publisher`
- `platform`
- `install_type`
- `primary_path`
- `install_scope` (system/user)
- `status` (present, removed, partial, orphaned)
- `confidence_score`

### ProductFamily
Represents a logical grouping of related components.

Fields:
- `product_family_id`
- `canonical_name`
- `vendor`
- `category`
- `is_protected`

### ServiceArtifact
Fields:
- `service_name`
- `display_name`
- `binary_path`
- `startup_mode`
- `status`
- `owner_artifact_id`

### PersistenceArtifact
Fields:
- `persistence_type` (Run key, startup folder, scheduled task, cron, timer)
- `target_path`
- `owner_artifact_id`
- `status`

### UsageEvidence
Fields:
- `running_now`
- `last_seen_running`
- `last_seen_launch`
- `foreground_usage_known`
- `recent_crash_count`
- `resource_impact_summary`

### RemovalPlan
Fields:
- `plan_id`
- `artifact_id`
- `plan_type`
- `steps`
- `risk_level`
- `requires_approval`
- `rollback_available`
- `verification_checks`

### RemovalExecution
Fields:
- `execution_id`
- `plan_id`
- `start_time`
- `end_time`
- `status`
- `step_results`
- `final_outcome`

### VerificationResult
Fields:
- `artifact_id`
- `artifact_absent`
- `service_removed`
- `persistence_removed`
- `process_not_running`
- `residuals_found`
- `verification_status`

---

## 8. Discovery Model

The discovery engine must use multiple collectors.

## 8.1 Windows Collectors

### Installed Application Collector
Sources:
- Registry uninstall keys:
  - `HKLM\Software\Microsoft\Windows\CurrentVersion\Uninstall`
  - `HKLM\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall`
  - `HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall`
- MSI metadata where available

Output:
- name
- version
- publisher
- install location
- uninstall string
- quiet uninstall string
- install date

### Service Collector
Sources:
- Service Control Manager
- WMI / CIM

Output:
- service name
- binary path
- start mode
- running state

### Scheduled Task Collector
Sources:
- Task Scheduler

Output:
- task name
- command
- arguments
- author
- run context

### Startup Persistence Collector
Sources:
- Run / RunOnce registry keys
- Startup folder entries

### File-System Manual Install Collector
Focus paths:
- `C:\Tools`
- `C:\Temp`
- `C:\Users\*\Downloads`
- `C:\Users\*\Desktop`
- `C:\Users\*\AppData\Local`
- `C:\Users\*\AppData\Roaming`
- custom configurable paths

Logic:
- detect executable files
- cluster related folders
- inspect version metadata/signatures
- correlate with running processes and persistence

### Process-to-Binary Collector
Sources:
- running processes

Purpose:
- map live execution to artifact paths
- identify binaries not present in install inventory

### Remnant Collector
Sources:
- stale service entries
- broken scheduled tasks
- dead startup links
- orphaned program folders
- empty uninstall records

## 8.2 Linux Collectors

### Package Collector
Sources:
- `dpkg -l`
- `rpm -qa`
- package manager APIs/commands

Output:
- package name
- version
- install status

### Service / Daemon Collector
Sources:
- `systemctl`
- init scripts if legacy systems matter

Output:
- unit name
- ExecStart target
- enabled status
- active status

### Cron / Timer Collector
Sources:
- crontab
- `/etc/cron*`
- `systemd timers`

### Manual Binary Collector
Focus paths:
- `/opt`
- `/usr/local/bin`
- `/usr/local/sbin`
- `/home/*/bin`
- `/home/*/.local/bin`
- custom paths

### Process-to-Binary Collector
Sources:
- `/proc`
- `ps`

Purpose:
- identify running binaries outside package ownership

### Script Artifact Collector
Sources:
- cron targets
- startup scripts
- admin home folders
- deployment directories

### Remnant Collector
Look for:
- broken symlinks
- dead service ExecStart targets
- orphaned config dirs
- leftover install directories after package removal
- stale cron entries pointing to missing files

---

## 9. Classification Model

Every discovered object must be classified across multiple dimensions.

## 9.1 Mandatory Classification Dimensions

### Install Type
One of:
- registered_app
- package_managed
- service_backed
- scheduled_persistence
- startup_persistence
- portable_binary
- manual_install
- user_local_install
- script_artifact
- orphaned_remnant

### Role Type
One of:
- primary_application
- helper_component
- updater
n- service_component
- persistence_component
- support_artifact
- remnant
- unknown

### Approval Status
One of:
- approved
- prohibited
- unknown
- exception_approved
- protected

### Removability Status
One of:
- removable_safe
- removable_with_approval
- removable_high_risk
- not_removable
- insufficient_confidence

---

## 10. Decision Framework

The decision engine determines whether and how to remove.

## 10.1 Decision Inputs
- artifact type
- installation type
- approval status
- last usage / running state
- dependency signals
- service ownership
- persistence ownership
- uninstall availability
- package ownership
- platform policy
- protection rules

## 10.2 Decision Questions
For each artifact, answer:
1. What exactly is it?
2. Is it primary software, supporting software, or remnant?
3. Is there a valid removal method?
4. Is it currently active?
5. Is it recently used?
6. Is it approved or prohibited?
7. Could removal break shared dependencies?
8. Is a safer action available than full removal?
9. Can success be verified?

## 10.3 Output Decisions
The engine should output one of:
- allow
- monitor
- recommend_removal
- remove_persistence_only
- disable_then_observe
- uninstall
- clean_remnants
- escalate_for_review
- block_action

---

## 11. Safety Policy

The safety controller is mandatory.

## 11.1 Hard-Block Categories
Never auto-remove in V1:
- security agents
- identity/authentication agents
- endpoint management agents
- backup agents
- VPN clients used for management access
- kernel drivers / modules
- shared runtimes with unresolved reverse dependencies

## 11.2 Approval Levels

### Level 0 — Observe Only
No action.

### Level 1 — Recommend
Agent recommends but does not act.

### Level 2 — Auto Low-Risk
Allowed for:
- orphaned remnants
- dead tasks / cron pointing to missing targets
- dead startup shortcuts
- clearly prohibited portable tools not in use

### Level 3 — Auto Medium-Risk With Policy
Allowed only when:
- official uninstall exists,
- artifact is prohibited or explicitly targeted,
- not currently running,
- no protected dependency signals,
- verification checks exist.

### Level 4 — Approval Required
Required for:
- service-backed software,
- ambiguous manual installs,
- user-local software with uncertain ownership,
- package removal on production Linux systems.

---

## 12. Removal Strategies by Artifact Type

## 12.1 Registered App Removal

### Preconditions
- uninstall string exists
- artifact not protected
- not actively running unless policy allows stop first

### Method
1. stop related process if safe
2. invoke official uninstall command
3. wait for completion
4. collect result code
5. rescan artifact
6. clean residual persistence if leftover
7. verify

## 12.2 Package-Managed Removal

### Preconditions
- package ownership confirmed
- no protected reverse dependency indicator

### Method
Windows package tools:
- `winget uninstall`
- package-manager-specific removal where supported

Linux:
- `apt remove/purge`
- `dnf remove`
- `yum remove`
- `rpm -e` only when appropriate

### Notes
Prefer package manager removal over file deletion.

## 12.3 Portable / Manual Binary Removal

### Preconditions
- binary path known
- no protected ownership
- not currently running or can be safely stopped

### Method
1. stop active process if needed
2. remove startup or scheduled persistence
3. remove shortcuts / references
4. remove binary/folder
5. verify file absence
6. verify no relaunch path exists

## 12.4 Service / Daemon Removal

### Preconditions
- service ownership mapped
- removal path understood
- service not protected

### Method
1. stop service
2. disable service
3. remove via package/app uninstall if possible
4. if remnant only, remove dead service registration safely
5. verify service absent or disabled as expected
6. verify binary path condition

## 12.5 Scheduled Task / Cron / Timer Cleanup

### Preconditions
- task/timer ownership known or target missing

### Method
1. disable task/timer
2. remove task/timer definition
3. remove target file if policy says so
4. verify no persistence remains

## 12.6 Remnant Cleanup

### Examples
- leftover folder after uninstall
- dead service entry
- dead startup entry
- broken cron target
- stale config folder

### Method
1. validate target is not active
2. validate no owner package/app still references it
3. remove remnant
4. verify clean state

---

## 13. Verification Framework

Verification is required after every destructive action.

## 13.1 Verification Categories

### Artifact Presence Verification
- binary absent
- install path absent or reduced as expected
- package not installed
- registry uninstall key absent or updated

### Persistence Verification
- service removed or disabled
- startup entry removed
- scheduled task removed
- cron entry removed
- timer removed

### Runtime Verification
- process not running
- service not restarting
- no child relaunch activity detected within observation window

### Residual Verification
- related folders remain?
- logs remain?
- config remains?
- helper/updater remains?

## 13.2 Verification Statuses
- passed
- passed_with_residuals
- partial_failure
- failed
- requires_manual_followup

---

## 14. Failure Handling

## 14.1 Failure Types
- uninstall command failed
- process could not be stopped
- package manager dependency conflict
- permission denied
- service deregistration failed
- file locked
- artifact removed but persistence remains
- persistence removed but artifact remains

## 14.2 Failure Policy
For every failure:
1. classify failure type
2. capture evidence
3. mark artifact status correctly
4. prevent unsafe repeated retries
5. recommend next action

## 14.3 Partial Removal Handling
Partial removals must be explicitly modeled.
Examples:
- app removed, service remains
- service removed, files remain
- cron removed, target remains
- uninstall completed, residual folder remains

---

## 15. Agent Architecture

## 15.1 On-Device Components

### Collector Manager
Schedules and runs collectors.

### Artifact Normalizer
Converts raw findings into canonical artifacts.

### Relationship Mapper
Maps ownership between:
- app ↔ service
- app ↔ task
- app ↔ persistence
- package ↔ binary
- artifact ↔ product family

### Policy Engine
Applies approval and protection rules.

### Decision Engine
Computes recommended action.

### Removal Planner
Builds executable plan.

### Action Executor
Runs removal steps.

### Verification Engine
Checks outcome.

### Audit Logger
Stores full action chain.

### Local State Store
Stores artifacts, history, and results.

## 15.2 Central Components

### Policy Service
Hosts:
- approved list
- prohibited list
- protected software list
- server role policies

### Knowledge Service
Stores:
- normalized software families
- known uninstall methods
- known service ownership patterns
- known false positive patterns

### Fleet Analytics
Optional early but valuable later.

### Approval Workflow Service
Supports human approval for medium/high-risk removals.

### Reporting Layer
Shows:
- findings
- removal outcomes
- drift patterns
- residuals
- manual follow-up queue

---

## 16. Local vs Central Responsibility Matrix

| Capability | Local | Central |
|---|---|---|
| Raw artifact discovery | Yes | No |
| Live process mapping | Yes | No |
| Package/app normalization | Partial | Yes |
| Policy evaluation | Cached + partial | Source of truth |
| Removability decision | Yes with rules | Yes for analytics/approval |
| Removal plan execution | Yes | No |
| Post-removal verification | Yes | No |
| Fleet similarity / pattern learning | No | Yes |
| Approval workflow | No | Yes |
| Audit upload / reporting | Partial | Yes |

---

## 17. Data Model

Recommended initial storage: **SQLite locally** and **Postgres centrally**.

## 17.1 Local Tables

### `software_artifacts`
- `artifact_id`
- `name`
- `normalized_name`
- `artifact_type`
- `install_type`
- `platform`
- `primary_path`
- `version`
- `publisher`
- `status`
- `confidence_score`
- `first_seen`
- `last_seen`

### `artifact_relationships`
- `relationship_id`
- `source_artifact_id`
- `target_artifact_id`
- `relationship_type`

### `usage_evidence`
- `artifact_id`
- `running_now`
- `last_seen_running`
- `last_seen_launch`
- `recent_crash_count`
- `cpu_impact_summary`
- `memory_impact_summary`

### `policy_decisions`
- `artifact_id`
- `approval_status`
- `removability_status`
- `risk_level`
- `decision`
- `decision_reason`

### `removal_plans`
- `plan_id`
- `artifact_id`
- `plan_type`
- `steps_json`
- `risk_level`
- `requires_approval`
- `rollback_available`

### `removal_executions`
- `execution_id`
- `plan_id`
- `status`
- `start_time`
- `end_time`
- `result_json`

### `verification_results`
- `verification_id`
- `artifact_id`
- `execution_id`
- `verification_status`
- `result_json`

---

## 18. APIs and Contracts

## 18.1 Local Agent Internal Contract

### Discovery Output
```json
{
  "artifact_id": "a1",
  "name": "Acme Remote Tool",
  "artifact_type": "software",
  "install_type": "portable_binary",
  "platform": "windows",
  "primary_path": "C:\\Tools\\acme.exe",
  "version": "1.4.0",
  "publisher": "Acme",
  "running_now": false
}
```

### Decision Output
```json
{
  "artifact_id": "a1",
  "approval_status": "prohibited",
  "removability_status": "removable_safe",
  "decision": "remove_persistence_then_remove_artifact",
  "risk_level": "low",
  "decision_reason": [
    "Portable binary outside approved install locations",
    "No package ownership",
    "No recent execution",
    "Startup persistence found"
  ]
}
```

### Removal Plan Output
```json
{
  "plan_id": "rp-1",
  "artifact_id": "a1",
  "steps": [
    "remove_run_key",
    "delete_file",
    "rescan_path",
    "verify_persistence_absent"
  ],
  "requires_approval": false,
  "risk_level": "low"
}
```

---

## 19. Implementation Strategy

## 19.1 Language and Stack

### V1 Fastest Path
- **Agent orchestration:** Python
- **Windows collectors/actions:** PowerShell
- **Linux collectors/actions:** Bash + Python wrappers
- **Local storage:** SQLite
- **Central API:** FastAPI
- **UI/dashboard:** React or Next.js

### V2 Hardened Path
- Migrate agent core to **Rust** or **Go**
- Keep OS-native helpers where needed

## 19.2 Why This Stack
This stack lets you get a working prototype quickly while still preserving a path to a production-grade agent.

---

## 20. Module Breakdown

## 20.1 Agent Modules

### `collector_windows_installed_apps`
Enumerates uninstall records.

### `collector_windows_services`
Enumerates services and binary paths.

### `collector_windows_tasks`
Enumerates scheduled tasks.

### `collector_windows_startup`
Enumerates Run keys and startup folder.

### `collector_windows_manual_binaries`
Scans configured manual-install paths.

### `collector_linux_packages`
Enumerates installed packages.

### `collector_linux_services`
Enumerates systemd services.

### `collector_linux_cron_timers`
Enumerates cron and timers.

### `collector_linux_manual_binaries`
Scans `/opt`, `/usr/local`, home bin paths.

### `relationship_mapper`
Correlates services/tasks/binaries.

### `policy_engine`
Evaluates protected/prohibited/unknown states.

### `decision_engine`
Produces action recommendation.

### `removal_planner`
Builds typed plan steps.

### `executor`
Runs removal commands safely.

### `verifier`
Rescans and confirms outcome.

---

## 21. Rule Set for V1

## 21.1 Low-Risk Auto-Removal Rules

### Rule LR-1 — Dead Startup Entry
If startup item points to missing target, remove startup entry.

### Rule LR-2 — Dead Scheduled Task / Cron
If task or cron target is missing, remove persistence artifact.

### Rule LR-3 — Orphaned Folder Remnant
If folder matches previously removed software and no active references exist, remove folder.

### Rule LR-4 — Prohibited Portable Binary
If binary is in a monitored path, not currently running, not protected, and matches prohibited pattern, remove persistence then remove file.

## 21.2 Medium-Risk Recommendation Rules

### Rule MR-1 — Official Uninstall Available
If uninstall string exists and artifact is prohibited or stale, recommend uninstall or auto-run only if policy allows.

### Rule MR-2 — Package Removal Candidate
If package-managed software is prohibited, not protected, and reverse-dependency checks pass, recommend package removal.

### Rule MR-3 — Service-Backed Unauthorized Tool
If service-backed software is unauthorized, recommend disable → stop → remove path with approval.

## 21.3 High-Risk Block Rules

### Rule HR-1 — Protected Software
If software belongs to protected list, block removal.

### Rule HR-2 — Shared Runtime Unknown Usage
If runtime appears shared and no dependency confidence exists, block auto-removal.

### Rule HR-3 — Running Critical Service
If service is active and bound to a critical role, require approval.

---

## 22. Build Phases

## Phase 1 — Discovery MVP
Build:
- Windows installed app collector
- Windows services/tasks/startup collectors
- Linux packages/services/cron collectors
- manual binary collectors
- local SQLite schema
- normalization basic rules

Deliverable:
- unified artifact inventory across Windows and Linux servers

## Phase 2 — Decision MVP
Build:
- policy engine
- protected/prohibited lists
- removal decision rules
- relationship mapping
- safe/unsafe classification

Deliverable:
- recommendation engine with reasons

## Phase 3 — Removal MVP
Build:
- registered app uninstall executor
- package removal executor
- portable file cleanup executor
- service disable/remove flow
- task/cron cleanup flow
- remnant cleanup flow

Deliverable:
- real removal actions for supported categories

## Phase 4 — Verification and Recovery
Build:
- verification engine
- residual detection
- partial-failure handling
- retry / escalation model

Deliverable:
- trustworthy end-to-end removal lifecycle

## Phase 5 — Central Governance
Build:
- central policy API
- approval workflow
- reporting dashboard
- audit views

Deliverable:
- enterprise-ready governance layer

---

## 23. Demo Plan

For a rapid demo, seed two VMs:
- Windows Server VM
- Linux VM

### Seeded Scenarios
1. Unauthorized installed application
2. Manual binary dropped in admin tool path
3. Dead scheduled task / cron entry
4. Service pointing to removed binary
5. Orphaned remnant folder

### Demo Flow
1. Scan server
2. Show findings by artifact type
3. Open a finding and show reasoning
4. Execute safe removal
5. Show verification result
6. Show residual/manual follow-up if any

---

## 24. Suggested Repository Structure

```text
intelligent-software-removal-agent/
├── agent/
│   ├── collectors/
│   │   ├── windows_installed_apps.ps1
│   │   ├── windows_services.ps1
│   │   ├── windows_tasks.ps1
│   │   ├── windows_startup.ps1
│   │   ├── windows_manual_binaries.py
│   │   ├── linux_packages.py
│   │   ├── linux_services.py
│   │   ├── linux_cron_timers.py
│   │   └── linux_manual_binaries.py
│   ├── normalizer/
│   ├── relationships/
│   ├── policy/
│   ├── planner/
│   ├── executor/
│   ├── verifier/
│   ├── state/
│   └── runner.py
├── backend/
│   ├── api/
│   ├── policy_service/
│   ├── reporting/
│   └── knowledge/
├── ui/
├── docs/
└── tests/
```

---

## 25. Minimal Working Build Sequence

If the goal is to get to a working agent fast, build in this order:

1. Windows installed app collector
2. Linux package collector
3. Windows/Linux service collectors
4. Windows tasks + Linux cron/timer collectors
5. Manual binary collectors
6. Local SQLite persistence
7. Basic policy engine
8. Basic decision engine
9. Portable/manual removal executor
10. Official uninstall / package removal executor
11. Verification engine
12. UI / central API

---

## 26. Test Strategy

## 26.1 Unit Tests
- path parsing
- artifact normalization
- decision rules
- plan generation
- verification logic

## 26.2 Integration Tests
- uninstall registry parsing
- package collector correctness
- service ownership mapping
- cron/task parsing
- executor command handling

## 26.3 End-to-End Tests
- remove portable binary and verify absence
- remove dead scheduled task and verify absence
- uninstall registered app and verify uninstall key gone
- remove Linux package and verify service/timer cleanup
- clean remnant folder and verify no references remain

---

## 27. Risks

### Technical Risks
- false ownership mapping
- dependency blindness
- incomplete uninstall behavior
- platform-specific edge cases
- permission variability
- package manager lock/contention

### Product Risks
- overly broad scope
- insufficient safety controls
- weak explainability
- trying to auto-remove too much too early

### Mitigation
- keep V1 narrow
- use rule-based safety gates
- make verification mandatory
- use protected software allowlist
- model partial failure explicitly

---

## 28. Recommended V1 Product Positioning

### Product Name
**Intelligent Software Removal Agent**

### One-Line Positioning
A server-side software discovery and removal agent that identifies removable software artifacts, chooses the correct removal path, executes safely, and verifies cleanup.

### Stronger Positioning
Not just “what is installed,” but what is **present, removable, risky, persistent, and verifiably gone**.

---

## 29. Final Recommendation

Build **Windows Server + Linux server support first**, but keep the artifact scope narrow.

### Best V1 scope
Support only:
- registered/package-managed applications,
- manual binaries,
- services/daemons,
- scheduled tasks/cron/timers,
- remnants.

### Best V1 behavior
- discover,
- classify,
- recommend,
- remove low-risk cases,
- verify,
- escalate medium/high-risk cases.

### Best V1 promise
The agent can find software in more than one form, determine whether it is safely removable, perform removal for supported categories, and prove the result.

---

## 30. Immediate Next Build Tasks

1. Create SQLite schema and artifact data model.
2. Implement Windows collectors.
3. Implement Linux collectors.
4. Build normalization and relationship mapper.
5. Implement protected/prohibited policy model.
6. Implement decision rules.
7. Build removal plan generator.
8. Implement low-risk executors.
9. Implement verification engine.
10. Build simple dashboard / API.

