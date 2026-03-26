# ISRA System Architecture & Design

The Intelligent Software Removal Agent (ISRA) is designed around a strictly structured, multi-stage lifecycle. For our Linux MVP, the architecture is implemented entirely as a local on-device agent relying on deterministic logic (rules over AI) and safely gated actions. 

Below is the overarching component design and lifecycle.

## 1. High-Level Component Flow

The flow of data through ISRA mimics a pipeline. Raw data is gathered, structured into an artifact graph, evaluated against policies, converted to an actionable plan, and finally executed and verified. 

```mermaid
flowchart TD
    subgraph "1. Discovery Layer (Collectors)"
        C1[Linux Package Collector\napt/dpkg/rpm]
        C2[Linux Services Collector\nsystemctl]
        C3[Linux Cron Collector\n/etc/crontab]
        C4[Linux Binary Collector\n/opt, /usr/local/bin, ~/.local/bin]
        C5[Linux Snap Collector\nsnap list]
        C6[Linux Flatpak Collector\nflatpak list]
    end

    subgraph "2. Intelligence & Policy Layer"
        N[Artifact Normalizer\n& Relationship Mapper]
        P[Policy & Classification Engine]
        D[Decision Engine]
    end

    subgraph "3. Action & Verification Layer"
        RP[Removal Planner]
        AE[Action Executor]
        VE[Verification Engine]
    end

    DB[(Local SQLite\nState & Audit DB)]

    %% Flow of Logic
    C1 & C2 & C3 & C4 & C5 & C6 --> |Raw Discovery Records| N
    N --> |Structured Artifact Graph| P
    P --> |Risk & Safety Scores| D
    D --> |Decision Output\n(e.g., recommend_removal)| RP
    RP --> |Safely Ordered Removal Plan| AE
    AE --> |Execution Results| VE
    
    %% Database Persistence
    N -.-> |Persist Artifacts| DB
    P -.-> |Log Classifications| DB
    D -.-> |Log Decisions| DB
    RP -.-> |Store Plan| DB
    AE -.-> |Update Execution State| DB
    VE -.-> |Log Verification Results| DB
```

---

## 2. Core Subsystems Details

### A. The Discovery Layer
This layer consists of independent "Collectors." A collector never modifies the system; it only reads.
*   **What it does:** Extracts raw metadata (e.g., `dpkg -l`, `systemctl list-units`).
*   **Linux Focus:** We specifically target packages, actively running daemons, automated cron scripts, and manually placed executables (like ELFs dropped in `/opt`).

### B. The Intelligence & Policy Layer
Raw records are messy. This layer translates them into the system's "World View."
*   **Normalizer / Mapper:** Turns a raw package record and a raw systemd service into a linked `SoftwareArtifact` -> `ServiceArtifact` relationship. The agent knows *this* service belongs to *that* package.
*   **Classifier:** Assigns an install type (e.g., `package_managed` vs `portable_binary`) which directly dictates *how* it will be removed.
*   **Decision Engine:** Determines actionability based on hard-coded safety rules. For example: "If artifact is an official package and has no critical reverse dependencies -> Removability Status: Safe." 

### C. The Action & Verification Layer
Destructive actions only happen here, entirely gated by the plans generated upstream.
*   **Removal Planner:** Builds the ordered workflow. For example, instead of just "uninstalling," it plans:
    1. Stop the running service.
    2. Disable the service to remove persistence.
    3. Run the package manager uninstall loop.
    4. Delete any orphaned `/etc/` config remnants.
*   **Action Executor:** The "muscle" that runs the subprocess commands with strict timeouts and expected exit codes.
*   **Verification Engine:** Post-removal, it validates the absence of the binary, the dropping of the service, and ensures the process hasn't spontaneously relaunched.

### D. The Local State (SQLite)
Every component stores its intermediate state in SQLite. This ensures that:
*   Partial removals are tracked properly (e.g., the service was removed, but the uninstallation step failed).
*   A full audit trail is naturally generated for every decision and action.

---

## 3. Why This Architecture?

1.  **Safety Through Stages:** By explicitly separating "Decision" from "Action," the agent never accidentally deletes a file before stopping its service, nor does it attempt removal on an object with insufficient confidence scores.
2.  **Graph Over List:** Modeling software as a graph (App → owns → Service / App → owns → Cron) ensures that removing the "App" also correctly addresses all its persistence mechanisms. 
3.  **Measurable Outcomes:** The Verification Engine gives explicit proof that software is gone, not merely an assumption that an uninstall string successfully ran.
