# ISRA Flow Diagrams

Use these Mermaid diagrams in GitHub, Notion, slide decks that support Mermaid, or rendered Markdown. They are based on the visual reference in [../isra_flow.html](../isra_flow.html) and updated to match the current implementation.

For a standalone visual page closer to the HTML demo style, open [isra-demo-architecture.html](isra-demo-architecture.html).

## 1. Executive System Flow

```mermaid
flowchart TB
    subgraph D["Dashboard - Next.js 16"]
        D1["Apps\nactive software grouped by endpoint"]
        D2["Fleet\nendpoint health and sync state"]
        D3["Logs\nremoval history and live timeline"]
        D4["Proxy routes\nviewer/operator tokens"]
    end

    subgraph C["Control Plane - FastAPI"]
        C1["Snapshot API\nparallel inventory/endpoints/jobs"]
        C2["Removal queue\npending/executing/succeeded/failed"]
        C3["Task leases\nclaim + complete"]
        C4["Event stream\nSSE + persisted log_output"]
        C5["Cache\ninventory/jobs/endpoints"]
    end

    subgraph S["Supabase - isra schema"]
        S1[("endpoints")]
        S2[("inventory")]
        S3[("removal_tasks")]
        S4["Realtime\nremoval_tasks changes"]
    end

    subgraph A["ISRA Agent - Linux endpoint"]
        A1["Collectors\napt/rpm/pacman/snap/flatpak/pip/npm/cargo/desktop/services/cron/binaries"]
        A2["Intelligence\nnormalizer + ownership mapper + policy"]
        A3["Executor\nplanner -> runner -> verifier"]
        A4["Sync worker\nheartbeat + inventory upload"]
        A5["Task poller\nclaim jobs every 2s"]
    end

    D1 --> D4
    D2 --> D4
    D3 --> D4
    D4 --> C1
    D4 --> C2
    D4 --> C4
    D3 -. "Supabase Realtime" .-> S4

    C1 --> S1
    C1 --> S2
    C1 --> S3
    C2 --> S3
    C3 --> S3
    C4 --> S3
    C5 --> C1
    S4 --> S3

    A4 --> A1
    A1 --> A2
    A4 --> C1
    A4 --> S2
    A5 --> C3
    A5 --> A2
    A2 --> A3
    A3 --> C4
    A3 --> C3
```

## 2. Inventory Refresh Flow

```mermaid
sequenceDiagram
    autonumber
    participant UI as Dashboard
    participant CP as Control Plane
    participant DB as Supabase
    participant AG as Agent
    participant OS as Linux Endpoint

    UI->>CP: POST /api/control/inventory/refresh
    CP->>DB: PATCH endpoints.last_sync_requested_at
    AG->>CP: POST /api/control/agent/heartbeat
    CP->>DB: upsert endpoint heartbeat
    CP-->>AG: inventory_refresh_pending=true
    AG->>OS: run collectors
    OS-->>AG: raw discovery records
    AG->>AG: normalize, group, map ownership
    AG->>CP: POST /api/control/agent/inventory
    CP->>DB: upsert present artifacts
    CP->>DB: mark missing present artifacts removed
    CP->>DB: refresh endpoint artifact_count
    UI->>CP: GET /api/control/snapshot
    CP->>DB: read inventory/endpoints/jobs
    CP-->>UI: updated snapshot
```

## 3. Removal Job Flow

```mermaid
sequenceDiagram
    autonumber
    participant UI as Dashboard Apps View
    participant CP as Control Plane
    participant DB as Supabase
    participant AG as Agent Poller
    participant EX as Local Executor

    UI->>UI: create optimistic job row
    UI->>CP: POST /api/control/removals
    CP->>DB: find active task by artifact_id/name
    alt existing active task
        CP-->>UI: return existing task
        UI->>UI: collapse optimistic duplicate
    else no active task
        CP->>DB: confirm inventory status=present
        CP->>DB: INSERT pending removal_task
        CP-->>UI: return new task
        UI->>UI: replace optimistic row
    end

    AG->>CP: POST /api/control/agent/tasks/claim
    CP->>DB: release expired executing leases
    CP->>DB: PATCH pending -> executing + lease_token
    CP-->>AG: claimed task
    AG->>AG: rescan and resolve artifact
    AG->>CP: event artifact_resolved
    AG->>AG: policy evaluation
    AG->>CP: event policy_evaluated
    AG->>AG: build removal plan
    AG->>CP: event plan_ready
    AG->>EX: execute plan
    EX->>CP: event step_started
    EX->>CP: event step_output
    EX->>CP: event step_completed
    EX->>EX: verify removal
    EX->>CP: event verification_completed
    AG->>CP: POST /complete with lease_token
    CP->>DB: PATCH task succeeded/failed
    alt succeeded
        CP->>DB: PATCH artifact and owned components status=removed
    end
    UI->>CP: stream/poll job events and snapshot
```

## 4. Agent Internal Flow

```mermaid
flowchart TD
    Start["run_agent.py\nsystemd starts /usr/bin/isra-agent"] --> Workers["start_workers()"]
    Workers --> SyncLoop["sync_telemetry_loop"]
    Workers --> TaskLoop["poll_tasks_loop"]

    SyncLoop --> Register["heartbeat/register endpoint"]
    Register --> Scan["get_all_raw_records()"]
    Scan --> Collect["run available collectors"]
    Collect --> Snapshot["build_inventory_snapshot()"]
    Snapshot --> Upload["POST /agent/inventory"]
    Upload --> Sleep["wait interval or sync_requested"]
    Sleep --> Register

    TaskLoop --> RefreshCheck["heartbeat checks remote refresh"]
    RefreshCheck --> Claim["POST /agent/tasks/claim"]
    Claim --> HasTask{"task returned?"}
    HasTask -->|no| PollSleep["sleep task_poll_seconds"]
    PollSleep --> RefreshCheck
    HasTask -->|yes| Resolve["rescan and find_inventory_target()"]
    Resolve --> Found{"artifact found?"}
    Found -->|no| Fail["emit target_not_found\ncomplete failed"]
    Fail --> Claim
    Found -->|yes| Policy["SafetyPolicyEngine.evaluate()"]
    Policy --> Plan["RemovalPlanner.create_plan()"]
    Plan --> Run["ActionExecutor.execute()"]
    Run --> Verify["VerificationEngine.verify()"]
    Verify --> Complete["complete task with lease token"]
    Complete --> RequestSync["request post-removal inventory sync"]
    RequestSync --> Claim
```

## 5. Safety Gate Flow

```mermaid
flowchart TD
    Target["Resolved SoftwareArtifact"] --> Protected{"normalized_name matches\nprotected keyword?"}
    Protected -->|yes| Block["decision=block_action\nrisk=critical\nnot removable"]
    Protected -->|no| Package{"install_type is package manager\napt/rpm/pacman/snap/flatpak?"}
    Package -->|yes| AllowPkg["decision=allow\nrisk=medium\noperator initiated"]
    Package -->|no| Portable{"install_type is portable_binary\nor remnant?"}
    Portable -->|yes| AllowLow["decision=allow\nrisk=low"]
    Portable -->|no| Review["decision=escalate_for_review\nrisk=unknown"]
    AllowPkg --> Planner["Planner builds command list"]
    AllowLow --> Planner
    Review --> Planner
    Block --> Stop["No execution"]
```

## 6. Demo Talk Track

1. Open the Apps view and show active software from one or all endpoints.
2. Use endpoint filtering to show the dashboard is fleet-aware.
3. Trigger an inventory refresh and show Fleet sync state moving through requested/running/succeeded.
4. Queue a removal from an app card.
5. Point out the optimistic pending state in the UI.
6. Open the Logs view or expanded app card timeline.
7. Show events: queued, claimed, artifact resolved, policy evaluated, plan ready, step output, verification, completed.
8. Explain that the real task replaces the optimistic row, preventing duplicate visible jobs.
9. Explain that the agent re-scans locally before executing, so stale inventory cannot directly trigger a blind removal.
10. After success, show the app disappears from active inventory immediately because the control plane marks it and owned components as `removed`.
