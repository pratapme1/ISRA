# ISRA System Architecture

This root document is a short entry point. The detailed, current architecture is maintained in [docs/architecture.md](docs/architecture.md), the demo-ready diagrams are in [docs/flow-diagram.md](docs/flow-diagram.md), the visual HTML demo is [docs/isra-demo-architecture.html](docs/isra-demo-architecture.html), and custom URL/Postgres migration planning is in [docs/custom-url-postgres-migration.md](docs/custom-url-postgres-migration.md).

## Current Architecture

ISRA is a three-layer fleet system:

```mermaid
flowchart TB
    Dashboard["Next.js Dashboard\nApps / Fleet / Logs"]
    Control["FastAPI Control Plane\nAuth, queue, cache, events"]
    Supabase[("Supabase\nendpoints, inventory, removal_tasks")]
    Agent["Linux ISRA Agent\ncollect, execute, verify"]

    Dashboard -->|"viewer/operator proxy"| Control
    Dashboard -. "Realtime removal_tasks" .-> Supabase
    Control <--> Supabase
    Agent -->|"heartbeat + inventory + task events"| Control
    Control -->|"leased task claims"| Agent
```

The current branch is `v0.1.0-6-gd44d77c`. It includes the packaged Linux agent, endpoint-scoped dashboard views, task leases, live job event streaming, duplicate optimistic job collapse, sanitized removal subprocess environments, and immediate inventory hiding after successful removals.

For the full architecture, see [docs/architecture.md](docs/architecture.md).
