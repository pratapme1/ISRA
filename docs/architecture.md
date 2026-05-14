# ISRA Architecture Document

This architecture document reflects the current implementation on `main` at `d44d77c`.

For a more visual demo page in the same style as the original HTML reference, open [isra-demo-architecture.html](isra-demo-architecture.html). For custom domain and plain Postgres migration planning, use [custom-url-postgres-migration.md](custom-url-postgres-migration.md).

## 1. Architecture Goals

ISRA is designed around five constraints:

- Endpoint truth lives on the endpoint. The agent re-scans before execution instead of trusting stale dashboard inventory.
- Destructive actions require an explicit operator request.
- Removal execution is local, leased, logged, and verified.
- The dashboard reads through the control plane and uses Supabase Realtime only for live task updates.
- Secrets must stay server-side and must not leak into removal subprocesses.

## 2. Logical Architecture

```mermaid
flowchart TB
    subgraph User["User Layer"]
        Browser["Browser"]
    end

    subgraph Dashboard["Dashboard - Next.js 16"]
        UI["Apps / Fleet / Logs"]
        Hooks["Snapshot polling\nRealtime subscription\nSSE job events"]
        Proxy["Server API proxy\n/api/control/*"]
    end

    subgraph Control["Control Plane - FastAPI"]
        Auth["Token roles + agent key"]
        Snapshot["Snapshot APIs + cache"]
        Queue["Removal task queue\nleases + duplicate detection"]
        Events["Task event store\nSSE streaming"]
        Store["Supabase REST client"]
    end

    subgraph Data["Supabase"]
        Endpoints[("isra.endpoints")]
        Inventory[("isra.inventory")]
        Tasks[("isra.removal_tasks")]
        Realtime["Realtime publication"]
    end

    subgraph Endpoint["Managed Linux Endpoint"]
        Agent["ISRA Agent systemd service"]
        Sync["Sync worker"]
        Poller["Task poller"]
        Collectors["Collectors"]
        Intel["Normalizer + ownership mapper + policy"]
        Exec["Planner + runner + verifier"]
    end

    Browser --> UI
    UI --> Hooks
    UI --> Proxy
    Proxy --> Auth
    Hooks -. "postgres_changes" .-> Realtime
    Auth --> Snapshot
    Auth --> Queue
    Auth --> Events
    Snapshot --> Store
    Queue --> Store
    Events --> Store
    Store <--> Endpoints
    Store <--> Inventory
    Store <--> Tasks
    Realtime --> Tasks
    Agent --> Sync
    Agent --> Poller
    Sync --> Collectors
    Collectors --> Intel
    Sync --> Auth
    Poller --> Auth
    Poller --> Intel
    Intel --> Exec
    Exec --> Auth
```

## 3. Deployment Architecture

```mermaid
flowchart LR
    Dev["Developer workstation\nbuild packages"]
    Git["GitHub repository"]
    Vercel["Vercel\nNext.js dashboard"]
    Railway["Control plane host\nFastAPI / uvicorn"]
    Supabase["Supabase\nPostgreSQL + Realtime"]
    VM1["Linux endpoint 1\nisra-agent.service"]
    VM2["Linux endpoint N\nisra-agent.service"]

    Dev --> Git
    Git --> Vercel
    Git --> Railway
    Dev -->|"deb/rpm artifact"| VM1
    Dev -->|"deb/rpm artifact"| VM2
    Vercel -->|"Bearer viewer/operator"| Railway
    Vercel -. "anon key realtime" .-> Supabase
    Railway -->|"service role REST"| Supabase
    VM1 -->|"X-ISRA-Agent-Key"| Railway
    VM2 -->|"X-ISRA-Agent-Key"| Railway
```

Production hosting can vary, but the current runbook assumes:

- Dashboard on Vercel.
- Control plane on an external app host such as Railway.
- Supabase as the managed PostgreSQL/Realtime service.
- Agents installed through `.deb` or `.rpm` packages on Linux endpoints.

## 4. Component Boundaries

### Dashboard Boundary

The dashboard is a browser UI plus Next.js server routes.

It is allowed to:

- Read snapshots through the FastAPI control plane.
- Queue operator actions through the FastAPI control plane.
- Subscribe to Supabase Realtime with the anon key.
- Render job timelines from SSE and persisted events.

It is not allowed to:

- Use Supabase service role credentials in the browser.
- Write inventory or removal tasks directly to Supabase.
- Execute endpoint commands.

### Control-Plane Boundary

The control plane owns authorization, persistence, queueing, and event streaming.

It is allowed to:

- Use Supabase service role credentials.
- Upsert endpoints and inventory from authenticated agents.
- Queue removal tasks from authenticated operators.
- Lease tasks to authenticated agents.
- Patch inventory to `removed` after successful task completion.

It does not directly execute removal commands. Execution belongs to the endpoint agent.

### Agent Boundary

The agent owns local discovery, execution, and verification.

It is allowed to:

- Read OS package managers and local filesystem/process metadata.
- Execute planned removal commands.
- Verify local state after command execution.
- Report inventory, status, events, and task completion.

It is not allowed to trust stale dashboard inventory blindly. It performs a local resolution sweep before executing.

## 5. Main Data Flows

### Inventory Sync

```mermaid
sequenceDiagram
    participant A as Agent
    participant C as Control Plane
    participant S as Supabase
    participant D as Dashboard

    A->>C: POST /api/control/agent/heartbeat
    C->>S: upsert isra.endpoints
    C-->>A: refresh state
    A->>A: run collectors
    A->>A: normalize + map ownership
    A->>C: POST /api/control/agent/inventory
    C->>S: upsert present inventory
    C->>S: mark missing artifacts removed
    C->>S: refresh endpoint artifact_count
    D->>C: GET /api/control/snapshot
    C->>S: read endpoints + inventory + jobs
    C-->>D: snapshot
```

### Removal Execution

```mermaid
sequenceDiagram
    participant D as Dashboard
    participant C as Control Plane
    participant S as Supabase
    participant A as Agent
    participant OS as Linux OS

    D->>C: POST /api/control/removals
    C->>S: find existing active task
    C->>S: confirm present inventory row
    C->>S: insert pending task or return existing
    C-->>D: task
    A->>C: POST /api/control/agent/tasks/claim
    C->>S: release expired leases
    C->>S: patch pending -> executing with lease_token
    C-->>A: claimed task + lease_token
    A->>OS: scan current local inventory
    A->>A: resolve artifact
    A->>A: policy -> plan
    A->>C: POST task event: plan_ready
    A->>OS: execute removal command
    A->>C: POST task events: step_output/step_completed
    A->>OS: verify absence
    A->>C: POST /complete with lease_token
    C->>S: patch task succeeded/failed
    C->>S: on success, mark artifact + owned components removed
    C-->>D: SSE/job snapshot/realtime update
```

### Job Timeline Flow

```mermaid
flowchart LR
    Agent["Agent runner/verifier"] --> EventPost["POST task events"]
    EventPost --> Memory["Control-plane in-memory event list"]
    Memory --> SSE["SSE stream\n/jobs/{id}/events?stream=1"]
    SSE --> Timeline["Dashboard ExecutionTimeline"]
    Memory --> Complete["Task completion"]
    Complete --> Persist["Serialize events into\nremoval_tasks.log_output"]
    Persist --> History["Logs view can reconstruct\ncompleted timeline"]
```

## 6. Availability And Consistency Model

ISRA uses eventual consistency for inventory and near-real-time consistency for job state.

Inventory:

- Full snapshots arrive on the agent sync interval or manual refresh request.
- Missing artifacts are marked removed during sync.
- Successful task completion marks artifacts removed immediately before the next sync.
- Dashboard inventory queries show only `status = present`.

Jobs:

- Queue state is stored in Supabase.
- Claiming is lease-based.
- Expired `executing` tasks are released to `pending`.
- Live events are pushed through the control plane and rendered through SSE.
- Supabase Realtime notifies the dashboard when task rows change.

Dashboard:

- Polls snapshot every 5 seconds.
- Polls every 2 seconds while active jobs exist.
- Uses Supabase Realtime and SSE to reduce perceived latency.
- Collapses optimistic jobs once matching persisted jobs arrive.

## 7. Security Architecture

### Secrets

| Secret | Location | Use |
| --- | --- | --- |
| `SUPABASE_SERVICE_ROLE_KEY` | Control plane only | Supabase REST writes/reads |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Dashboard browser | Realtime subscription only |
| `CONTROL_PLANE_VIEWER_TOKEN` | Dashboard server route / API clients | Read operations |
| `CONTROL_PLANE_OPERATOR_TOKEN` | Dashboard server route / API clients | Removal and refresh operations |
| `ISRA_AGENT_SHARED_KEY` | Agent and control plane | Agent authentication |

### Execution Hardening

- The runner invokes subprocesses with argument arrays.
- `shell=True` is not used in the removal runner.
- Child processes receive only allowlisted environment variables.
- `sudo -n` is used for non-root agents when a step requires root, avoiding interactive password prompts.
- Step timeouts prevent indefinite command hangs.
- Completion is rejected if the task lease token no longer matches.

### Policy Controls

The current policy layer blocks protected OS software names before planning. Protected matching uses word boundaries to reduce false positives.

## 8. Current Implementation Notes

Recent changes already reflected by this architecture:

- Packaged Linux agent build path exists.
- Collector subprocess discovery was hardened for packaged runtime PATH behavior.
- Removal runner subprocess environment is sanitized.
- Dashboard Apps and Logs views are endpoint-scoped.
- Duplicate optimistic removal jobs are collapsed when persisted tasks arrive.
- Control plane reuses existing active tasks instead of creating duplicates.

## 9. Future Architecture Extensions

The current model supports these extensions without changing the core boundary design:

- Persist task events in a dedicated `isra.task_events` table.
- Add approval workflow for high-risk tasks.
- Add policy packs per organization or endpoint group.
- Add signed agent registration instead of a shared symmetric key.
- Add rollback/remediation plans where install managers support restoration.
- Add richer dependency analysis before package-manager removal.
