# Implementation Plan: Linux Intelligent Software Removal Agent (ISRA)

## Goal Description
Based on the provided specification (`ISRA_claude_code_spec.md`), the objective is to build an end-to-end, on-device Intelligent Software Removal Agent specifically focusing on Linux environments. This agent will map software artifacts across multiple forms (packages, services, binaries, crons), assess safe removability, execute controlled removal plans, and verify their success. 

The initial implementation will operate locally, leveraging SQLite for state tracking and Python for rapid modular agent execution.

## User Review Required
> [!IMPORTANT]
> The specification mentions central cloud orchestration (PostgreSQL, approvals, etc.). For this MVP implementation, **are we focusing purely on the on-device local agent (SQLite-backed autonomous tool) or do we also need to scaffold the central API and dashboard right now?** The current plan assumes we will build the local, fully autonomous Linux agent first.

## Proposed Architecture & Build Phases

### 1. Agent Core & State Storage
*   **Target File**: `/src/agent/core/db.py`, `/src/agent/models.py`
*   **Description**: Implement the local SQLite database mimicking the schema outlined in the specs, complete with core `dataclass` definitions for `SoftwareArtifact`, `ServiceArtifact`, `RemovalPlan`, and `VerificationResult`.

### 2. Linux Discovery Layer (Collectors)
*   **Target Files**: `/src/agent/collectors/base.py`, `/src/agent/collectors/linux/*.py`
*   **Description**: Build deterministic Python collectors mapping to the `Collector` base class:
    *   `LinuxPackageCollector`: Extracts DEB (`dpkg`) / RPM (`rpm`) information.
    *   `LinuxSnapCollector`: Parses `snap list` metadata.
    *   `LinuxFlatpakCollector`: Parses `flatpak list` metadata.
    *   `LinuxServicesCollector`: Interfaces with `systemctl` to identify running daemons.
    *   `LinuxCronCollector`: Reads `/etc/crontab` and user crons.
    *   `LinuxManualBinaryCollector`: Identifies active unmanaged ELFs in system (`/opt/`, `/usr/local/bin/`) and user directories (`~/.local/bin/`).
    *   `LinuxProcessCollector`: Maps `/proc/*/exe` to physical file paths.

### 3. Normalization & Decision Engine
*   **Target Files**: `/src/agent/intelligence/classifier.py`, `/src/agent/intelligence/decision.py`
*   **Description**: Build rule-based components that map raw collector records into `SoftwareArtifact` entries. Assign install types, calculate safety scores, and apply the hard-blocked security constraints (e.g., Level 0 to Level 4 confidence scoring).

### 4. Removal & Action Engine
*   **Target Files**: `/src/agent/executor/planner.py`, `/src/agent/executor/runner.py`
*   **Description**: Assemble the 6-step lifecycle (Identify -> Stop Process -> Remove Persistence -> Remove Target -> Clean Residuals -> Verify). Implement Linux-specific destructors across:
    *   `apt remove` / `dpkg -r` implementations
    *   `systemctl stop & disable` functions
    *   Safe recursive `rm` for unmanaged binaries (after sanity checks)

### 5. Verification Framework
*   **Target File**: `/src/agent/executor/verifier.py`
*   **Description**: Cross-checks system state post-removal to ensure targets are wiped from disk, process memory, and startup configs.

## Verification Plan

### Automated Tests
*   Run unit checks against mock collector data (e.g., mock `dpkg` outputs).
*   Simulate removal sequences in an isolated directory structure mimicking a Linux root (`/var/mock_root/...`).

### Manual Verification
*   Create a dummy systemd service (`isra-dummy.service`) and a dummy `/opt/isra-dummy` application on a testing VM/container.
*   Run the agent CLI to discover, classify, execute a removal plan, and view the generated verification report.
