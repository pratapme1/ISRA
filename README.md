# ISRA - Intelligent Software Removal Agent

ISRA is a Linux endpoint inventory and controlled-removal platform. It discovers installed software across a fleet, syncs normalized inventory into Supabase, shows the fleet in a Next.js dashboard, and executes operator-initiated removals through a Python agent with policy checks, leases, live logs, and post-removal verification.

Current git state:

- Latest release tag: `v0.1.0`
- Current branch state: `v0.1.0-6-gd44d77c`
- Latest commit on `main`: `d44d77c` - `Collapse optimistic duplicate removal jobs`
- Dashboard package version: `0.1.0`

## Demo Summary

ISRA has three cooperating layers:

```mermaid
flowchart TB
    Browser["Browser"]
    Dashboard["Next.js 16 Dashboard\nApps / Fleet / Logs"]
    Proxy["Dashboard API proxy\n/api/control/*"]
    Control["FastAPI Control Plane\nsrc/api/server.py"]
    Supabase[("Supabase PostgreSQL\nschema: isra")]
    Agent["ISRA Linux Agent\nrun_agent.py / systemd"]
    Scanner["Collectors + Normalizer\napt, rpm, pacman, snap, flatpak,\npip, npm, cargo, desktop, services, cron, binaries"]
    Executor["Removal Pipeline\npolicy -> planner -> runner -> verifier"]

    Browser --> Dashboard
    Dashboard --> Proxy
    Proxy --> Control
    Dashboard -. "Supabase Realtime\nremoval_tasks" .-> Supabase
    Control <--> Supabase
    Agent --> Scanner
    Agent <--> Control
    Agent --> Executor
    Executor --> Control
```

Demo flow:

1. The agent registers the endpoint with a persistent machine ID.
2. The agent scans installed software and uploads normalized inventory.
3. The dashboard shows active software grouped by endpoint and ownership.
4. An operator queues a removal from the Apps view.
5. The control plane creates or reuses an existing pending/executing task to avoid duplicate jobs.
6. The agent claims the task with a lease, resolves the local artifact, evaluates policy, builds a removal plan, streams step events, verifies the result, and completes the task.
7. On success, the control plane immediately marks the artifact and owned components as `removed`, so the dashboard hides them before the next full scan.

The original visual HTML reference is [isra_flow.html](isra_flow.html). The current demo-ready visual page is [docs/isra-demo-architecture.html](docs/isra-demo-architecture.html), and Markdown diagrams for docs and presentations are in [docs/flow-diagram.md](docs/flow-diagram.md).

## What Is Implemented

### Dashboard

- Next.js 16 App Router dashboard in [isra-dashboard](isra-dashboard)
- Apps, Fleet, and Logs views
- Endpoint-scoped filtering in Apps and Logs
- Search, scope filters, status filters, and sort modes for inventory
- Optimistic job rows while a removal request is being queued
- Duplicate optimistic job collapse when the real task arrives from the control plane
- Live job timeline using server-sent events from the control plane
- Supabase Realtime subscription for `isra.removal_tasks`
- Snapshot polling with faster polling while active jobs exist
- Page Visibility handling to avoid polling hidden tabs
- Defensive snapshot validation to catch stale or mocked deployments

### Control Plane

- FastAPI API in [src/api/server.py](src/api/server.py)
- Token roles: `viewer`, `operator`, `approver`, `admin`
- Agent authentication with `X-ISRA-Agent-Key`
- Supabase-backed inventory, endpoints, and removal task storage
- In-memory cache for inventory, jobs, and endpoints
- Endpoint de-duplication by hostname, keeping the newest active row
- Inventory refresh request workflow
- Removal task queue with duplicate detection
- Task claiming with lease tokens and expired-lease release
- Live task event recording and SSE streaming
- Persisted execution/verification event reconstruction for completed jobs
- Immediate inventory hiding after successful removal
- Production guard that refuses insecure development tokens when `ISRA_PRODUCTION=1`

### Agent

- Packaged Linux agent entry point in [run_agent.py](run_agent.py)
- Source daemon/control-plane entry point in [run_daemon.py](run_daemon.py)
- Background sync worker in [src/agent/core/sync_worker.py](src/agent/core/sync_worker.py)
- Persistent endpoint identity with fallback paths
- Inventory sync loop, default every 300 seconds
- Task polling loop, default every 2 seconds
- Remote inventory refresh support
- Retry/backoff for transient control-plane failures
- Immediate next-task claim after task completion or target-not-found
- Post-removal async inventory sync request

### Collectors

Implemented collectors are orchestrated by [src/agent/core/scanner.py](src/agent/core/scanner.py):

- Linux package managers: apt/dpkg, rpm, pacman
- Snap packages
- Flatpak apps
- Manual/portable binaries
- Desktop entries
- Systemd services
- Cron entries
- Pip packages
- Global npm packages
- Cargo-installed tools

### Intelligence

- Normalization into `SoftwareArtifact` records
- Stable artifact IDs and normalized names
- Owner/component mapping for package-managed and user-installed tools
- Desktop entry binding to the owning executable/package
- Package-family component detection for names such as `-data`, `-common`, `-plugins`, and localization packages
- Visible inventory filtering through artifact roles
- Safety policy engine for protected OS software

### Removal Execution

The removal path is implemented in [src/agent/executor](src/agent/executor):

- `RemovalPlanner` builds install-type-specific commands
- `ActionExecutor` runs commands without `shell=True`
- Removal subprocesses receive only an allowlisted environment, preventing Supabase/control-plane secrets from leaking into child processes
- Output is streamed line-by-line into task events
- `VerificationEngine` checks package-manager state or filesystem paths after execution
- Debian `config-files` residual state is treated as `passed_with_residuals`

Supported removal types include `apt_package`, `rpm_package`, `pacman_package`, `snap_package`, `flatpak_app`, `portable_binary`, `desktop_gui_app`, `pip_package`, `npm_package`, and `cargo_package`.

## Repository Layout

```text
.
├── src/
│   ├── api/
│   │   ├── server.py                  # FastAPI control plane and legacy static UI
│   │   └── static/                    # Legacy static dashboard
│   └── agent/
│       ├── collectors/linux/          # Linux discovery collectors
│       ├── core/
│       │   ├── scanner.py             # Runs all collectors
│       │   ├── sync_worker.py         # Endpoint sync and task polling loops
│       │   └── db.py                  # Local DB helper retained for source workflows
│       ├── executor/                  # Planner, runner, verifier
│       ├── intelligence/              # Normalizer, inventory graph, policy, LLM helper
│       └── models.py                  # Dataclass model layer
├── isra-dashboard/
│   └── src/app/
│       ├── api/control/               # Next.js proxy routes to FastAPI
│       ├── components/                # Apps/Fleet/Logs UI components
│       ├── hooks/                     # Snapshot polling, realtime, job events
│       ├── lib/                       # Event/job/proxy utilities
│       └── page.tsx                   # Main dashboard controller
├── packaging/                         # Native Linux agent packaging assets
├── scripts/                           # Package/binary build scripts
├── docs/                              # Deployment, architecture, technical docs
├── supabase_schema.sql                # Supabase schema and RLS setup
├── run_agent.py                       # Packaged agent runtime
├── run_daemon.py                      # FastAPI server runtime; can also start workers
└── isra_flow.html                     # Demo architecture visual reference
```

## Quick Start

### 1. Supabase

Create a Supabase project, then run [supabase_schema.sql](supabase_schema.sql) in the SQL editor.

The schema creates:

- `isra.endpoints`
- `isra.inventory`
- `isra.removal_tasks`

It also enables Row Level Security, grants read access to authenticated clients, grants full table access to the service role, and attempts to add all three tables to Supabase Realtime.

### 2. Control Plane

The control plane is the FastAPI app in `src/api/server.py`.

Local setup:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python run_daemon.py
```

For development, `./start.sh` starts the FastAPI app with reload on port `8000`:

```bash
./start.sh
```

For a control-plane process that also starts local agent workers, set:

```env
ISRA_ENABLE_AGENT_WORKERS=true
```

### 3. Dashboard

```bash
cd isra-dashboard
npm install
npm run dev
```

Open `http://localhost:3000`.

Production deployment is designed for Vercel with `isra-dashboard` as the project root.

Dashboard/control-plane environment variables:

```env
CONTROL_PLANE_URL=https://your-control-plane.example.com
CONTROL_PLANE_VIEWER_TOKEN=...
CONTROL_PLANE_OPERATOR_TOKEN=...
NEXT_PUBLIC_SUPABASE_URL=https://your-project.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=...
```

The dashboard never exposes the service role key. Server-side dashboard routes proxy control-plane calls with viewer/operator tokens. The browser uses the Supabase anon key only for Realtime subscriptions.

### 4. Packaged Linux Agent

The recommended endpoint deployment is a native package.

Build prerequisites:

```bash
python3 -m pip install -r requirements.txt -r requirements-build.txt
```

Build examples:

```bash
scripts/build-agent-package.sh deb amd64 0.1.0
scripts/build-agent-package.sh rpm amd64 0.1.0
```

Install:

```bash
# Debian / Ubuntu
sudo dpkg -i dist/packages/0.1.0/isra-agent_0.1.0_amd64.deb

# Oracle / RHEL / Rocky / Alma
sudo rpm -Uvh dist/packages/0.1.0/isra-agent-0.1.0-1.x86_64.rpm
```

Configure:

```bash
sudoedit /etc/isra-agent.env
sudo systemctl daemon-reload
sudo systemctl enable --now isra-agent
sudo journalctl -u isra-agent -f
```

Packaged agent layout:

```text
/usr/bin/isra-agent
/etc/isra-agent.env
/etc/isra-agent.env.example
/var/lib/isra/machine_id
systemd service: isra-agent
```

### 5. Source Agent

For source-based development:

```bash
cp .env.example .env
python run_agent.py
```

Use [docs/linux-agent-deployment.md](docs/linux-agent-deployment.md) for the detailed packaged-agent runbook.

## Environment Variables

Root `.env` / control plane:

| Variable | Purpose |
| --- | --- |
| `SUPABASE_URL` | Supabase project URL |
| `SUPABASE_SERVICE_ROLE_KEY` | Server-side key used by FastAPI to read/write the `isra` schema |
| `SUPABASE_ANON_KEY` | Optional anon key for local/client workflows |
| `CONTROL_PLANE_VIEWER_TOKEN` | Read-only dashboard/API token |
| `CONTROL_PLANE_OPERATOR_TOKEN` | Token allowed to request inventory refresh and queue removals |
| `CONTROL_PLANE_APPROVER_TOKEN` | Reserved approval-tier token |
| `CONTROL_PLANE_ADMIN_TOKEN` | Highest control-plane token |
| `CONTROL_PLANE_ALLOWED_ORIGINS` | Comma-separated CORS origins |
| `ISRA_AGENT_SHARED_KEY` | Shared secret used by agents with `X-ISRA-Agent-Key` |
| `ISRA_PRODUCTION` | Blocks requests if development tokens are still configured |
| `ISRA_SUPABASE_TIMEOUT_SECONDS` | Supabase request timeout |
| `ISRA_SUPABASE_INVENTORY_BATCH_SIZE` | Inventory upsert/patch batch size |
| `ISRA_CONTROL_PLANE_INVENTORY_CACHE_SECONDS` | Inventory cache TTL |
| `ISRA_CONTROL_PLANE_JOBS_CACHE_SECONDS` | Jobs cache TTL |
| `ISRA_CONTROL_PLANE_ENDPOINTS_CACHE_SECONDS` | Endpoints cache TTL |

Agent:

| Variable | Purpose |
| --- | --- |
| `CONTROL_PLANE_URL` | FastAPI control-plane base URL |
| `ISRA_AGENT_SHARED_KEY` | Agent authentication secret |
| `ISRA_SYNC_INTERVAL_SECONDS` | Inventory sync interval; minimum 15 seconds |
| `ISRA_TASK_POLL_SECONDS` | Removal task polling interval; minimum 2 seconds |
| `ISRA_MACHINE_ID_FILE` | Persistent endpoint ID path |

Dashboard:

| Variable | Purpose |
| --- | --- |
| `CONTROL_PLANE_URL` | FastAPI control-plane base URL used by Next.js server routes |
| `CONTROL_PLANE_VIEWER_TOKEN` | Token used by read proxy routes |
| `CONTROL_PLANE_OPERATOR_TOKEN` | Token used by action proxy routes |
| `NEXT_PUBLIC_SUPABASE_URL` | Browser Supabase URL for Realtime |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Browser anon key for Realtime |

Never commit populated `.env` files or Supabase secrets.

## API Overview

Dashboard/control-plane endpoints:

| Method | Path | Role | Purpose |
| --- | --- | --- | --- |
| `GET` | `/health` | none | Liveness, store config, token posture |
| `GET` | `/api/control/snapshot` | viewer | Inventory, endpoints, jobs, worker scan status |
| `GET` | `/api/control/inventory` | viewer | Present inventory rows |
| `GET` | `/api/control/inventory/status` | viewer | Endpoint sync worker status |
| `POST` | `/api/control/inventory/refresh` | operator | Request endpoint inventory refresh |
| `GET` | `/api/control/endpoints` | viewer | Effective endpoint list |
| `GET` | `/api/control/jobs` | viewer | Removal task history |
| `GET` | `/api/control/jobs/{task_id}/events` | viewer | Persisted/live job events |
| `GET` | `/api/control/jobs/{task_id}/events?stream=1` | viewer | Server-sent event stream |
| `POST` | `/api/control/removals` | operator | Queue or reuse a removal task |

Agent endpoints:

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| `POST` | `/api/control/agent/heartbeat` | `X-ISRA-Agent-Key` | Register/update endpoint and receive refresh state |
| `POST` | `/api/control/agent/inventory` | `X-ISRA-Agent-Key` | Upsert inventory snapshot |
| `POST` | `/api/control/agent/tasks/claim` | `X-ISRA-Agent-Key` | Claim a pending task with a lease |
| `POST` | `/api/control/agent/tasks/{task_id}/events` | `X-ISRA-Agent-Key` | Append live task event |
| `POST` | `/api/control/agent/tasks/{task_id}/complete` | `X-ISRA-Agent-Key` | Complete task if lease is still valid |

Legacy local endpoints such as `/api/inventory`, `/api/remove/{target}`, and `/api/system/autoremove` still exist for local diagnostics and the older static UI.

## Safety Model

- Protected keywords include `ssh`, `systemd`, `kernel`, `libc`, `dbus`, `sudo`, `pam`, `bash`, `grub`, `apt`, `dpkg`, `snapd`, `python`, `network`, `gnome`, and `x11`.
- Matching uses word boundaries to avoid broad false positives.
- Package-manager removals are allowed only after an operator queues the task.
- The runner never uses `shell=True`.
- Child processes receive only a small allowlist of environment variables.
- Task completion requires the active lease token; stale agents cannot complete a task after lease loss.
- Successful task completion marks the selected artifact and owned components as `removed`.
- Verification must pass before a task is reported as `succeeded`.

## Testing And Verification

Backend diagnostic scripts:

```bash
python test_collectors.py
python test_intelligence.py
python test_action.py
python test_inventory_ownership.py
python test_inventory_tool_mapping.py
python test_control_plane.py
python test_runner_events.py
python test_sync_worker.py
```

Dashboard checks:

```bash
cd isra-dashboard
npm run lint
npm run build
```

Some diagnostics require Linux package managers, systemd, sudo, or a configured Supabase/control-plane environment.

## Documentation

- [Technical document](docs/technical-document.md)
- [Architecture document](docs/architecture.md)
- [Flow diagrams](docs/flow-diagram.md)
- [Visual architecture demo](docs/isra-demo-architecture.html)
- [Custom URL and Postgres migration runbook](docs/custom-url-postgres-migration.md)
- [Linux agent deployment runbook](docs/linux-agent-deployment.md)
- [HTML architecture visual](isra_flow.html)
