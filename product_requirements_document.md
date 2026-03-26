# Project Requirements Document (PRD)
## Intelligent Software Removal Agent (ISRA) - Linux MVP

### 1. Product Vision & Goal
The ISRA is an on-device, autonomous intelligence agent designed to discover every form of software present on a Linux system, evaluate the risk and removability of that software, and safely execute verified removal processes. ISRA operates on a strictly "Safe by Default" policy, ensuring system stability is never compromised during remediation. 

### 2. Core Problem Statement
Traditional enterprise tools (Inventory Scanners, Vulnerability Tools) only see a fraction of the actual software running on a host (typically just registered packages). They miss dropped binaries, orphaned remnants, standalone scripts in cron, user-local installations, Flatpaks, and Snaps. Furthermore, removal is often treated as a simple `uninstall` command, leaving behind active persistence mechanisms and running services. ISRA solves this by modeling software as a complete artifact graph and enforcing a multi-step removal workflow.

---

### 3. Scope of the MVP

#### Target Operating Systems
- Ubuntu (Primary Desktop & Server)
- Red Hat Enterprise Linux (RHEL) / CentOS / Fedora Server
- Generic Linux distributions via fallback binary scanning

#### In Scope Software Categories
1. **OS-Managed Packages:** `apt` (dpkg), `yum`/`dnf` (rpm)
2. **Containerized Desktop Apps:** `snap`, `flatpak`
3. **Services & Daemons:** `systemctl` managed units
4. **Scheduled Automation:** `/etc/crontab`, `/etc/cron.*`, `systemd` timers, user crontabs
5. **System-wide Manual Binaries:** Extracted tools or ELFs residing in `/opt/`, `/usr/local/bin/`, `/usr/local/sbin/`
6. **User-local Binaries:** Executables living in user profiles like `/home/*/.local/bin/`
7. **Orphaned Remnants:** Leftover service records, cron jobs pointing to missing files, or stale directories after partial uninstalls.

#### Out of Scope (For V1)
- Autonomous removal of Kernel Modules/Drivers
- Container orchestration environments (Kubernetes pods)
- Language runtimes specifically (`pip`, `npm`, `cargo` are slated for V1.5)
- Mac OS or Windows environments (though architecture is platform-agnostic, collectors will be Linux-specific for this MVP).

---

### 4. Implementation Requirements & Components

#### 4.1 Local State Store (SQLite)
The agent operates locally without requiring constant cloud connectivity. It must locally track:
- A graph of discovered software elements (`SoftwareArtifact`, `ServiceArtifact`, etc.).
- The history and outcome of all generated `RemovalPlans`.
- The `AuditLog` of every decision and action.

#### 4.2 Discovery Layer (Data Collection)
The system must query the host purely natively without installing heavy scanning engines.
*   **REQ-DIS-01 (Packages):** Collector parsing `dpkg` and `rpm` metadata without elevating privileges.
*   **REQ-DIS-02 (Snaps & Flatpaks):** Collector parsing `snap list` and `flatpak list`.
*   **REQ-DIS-03 (Services):** Collector interfacing with `systemctl` to query `ExecStart` paths and active states.
*   **REQ-DIS-04 (Cron):** Collector safely interpreting `/etc/crontab` and iterating through user accounts to read private crons.
*   **REQ-DIS-05 (Filesystem):** Collector explicitly doing file traversals on `opt`, `/usr/local/bin/`, and `~/.local/bin/` looking for unmatched ELF files or valid scripts.

#### 4.3 Intelligence & Policy Layer
Raw data must be converted into the internal Data Model graph.
*   **REQ-INT-01 (Normalization):** Raw records are converted into Canonical `SoftwareArtifact` entries.
*   **REQ-INT-02 (Mapper):** Systemd services and cron jobs are mapped as dependents (`ArtifactRelationship`) to their primary executing binary.
*   **REQ-INT-03 (Safety Constraints):** The engine refuses to process removals on hardcoded lists (e.g., identity agents, SSH daemons, security products).
*   **REQ-INT-04 (Decision Engine):** Based on the artifact's state—if it evaluates to `removable_safe` without causing massive reverse-dependency destruction—it approves a removal state. Otherwise, it outputs `requires_approval`.

#### 4.4 Action & Execution Layer
Removals are strictly sequenced workflows.
*   **REQ-ACT-01 (Workflow Rules):** The planner handles removal in the exact required order:
    1. Determine active processes and stop them (`SIGTERM` -> `SIGKILL`).
    2. Disable persistence (`systemctl disable`, remove cron entries).
    3. Remove primary target (invoke `apt purge`, `snap remove`, or `rm`).
    4. Wipe known residual folders.
*   **REQ-ACT-02 (Subprocess Constraints):** The executor runs commands natively, passing explicit argument arrays (e.g., `subprocess.run()`), strictly forbidding `shell=True` for safety and sanitization.

#### 4.5 Verification Layer
A removal action is not complete until proven absent.
*   **REQ-VER-01:** The system rescans the primary artifact type (e.g., verifying `dpkg` no longer lists the package).
*   **REQ-VER-02:** The system ensures the process is absent from memory.
*   **REQ-VER-03:** The system records `partial_failure` if the binary is gone but the service file still exists on disk.

---

### 5. AI Integration (LLM Role)
To maintain the "Safe by Default" design principle, the LLM will **never** directly invoke deletion/destructive commands locally. Its roles are bounded strictly to intelligence enhancement:
1. Translating cryptic binary titles or complex command-lines into recognizable software family names.
2. Generating human-readable summaries and explanations dictating exactly *why* the deterministic engine nominated a file for removal.

### 6. Architectural Dependencies
- **Language:** Python 3.9+ (ideal for rapid OS interaction and standard library usage).
- **Database:** Local SQLite utilizing standard schema definitions.
- **Root Privileges:** The `ActionExecutor` and parts of the `Discovery` (like system-wide crons) will require root `sudo` elevation for final execution, though read-only discovery shouldn't demand it wherever possible.
