# ISRA Technical Document

This document describes the current implementation on `main` at `d44d77c` (`v0.1.0-6-gd44d77c`). It is written for engineering handoff, demo preparation, and production deployment review.

For custom domain and plain Postgres migration planning, see [custom-url-postgres-migration.md](custom-url-postgres-migration.md).

## 1. Product Scope

ISRA is an endpoint software inventory and controlled removal system for Linux machines. The platform answers four operational questions:

1. What software is installed across managed endpoints?
2. Which endpoint owns each artifact?
3. Can an operator safely queue a removal?
4. Did the agent actually remove the target?

The system is intentionally operator-driven. The dashboard queues removals, but the endpoint agent performs final local resolution, safety evaluation, command execution, and verification.

## 2. Runtime Components

| Component | Location | Responsibility |
| --- | --- | --- |
| Dashboard | `isra-dashboard/src/app` | Fleet UI, inventory filters, removal actions, live job timelines |
| Dashboard proxy API | `isra-dashboard/src/app/api/control` | Server-side proxy to the FastAPI control plane |
| Control plane | `src/api/server.py` | Auth, Supabase persistence, task queue, event stream, inventory state |
| Agent runtime | `run_agent.py` | Packaged endpoint process that starts sync/task workers |
| Source daemon runtime | `run_daemon.py` | FastAPI server entry point; can optionally start local workers |
| Sync worker | `src/agent/core/sync_worker.py` | Endpoint registration, inventory upload, task polling, task execution orchestration |
| Scanner | `src/agent/core/scanner.py` | Runs all collectors and returns raw records |
| Intelligence layer | `src/agent/intelligence` | Normalization, inventory grouping, ownership mapping, policy checks |
| Executor layer | `src/agent/executor` | Removal planning, command execution, verification |
| Data schema | `supabase_schema.sql` | Supabase `isra` schema |

## 3. Data Model

### Supabase Tables

`isra.endpoints`

- One row per registered endpoint ID.
- Stores hostname, OS info, status, artifact count, last seen time, and sync lifecycle fields.
- Current control-plane reads de-duplicate endpoint display by hostname and keep the newest row.

`isra.inventory`

- Stores present and removed artifacts by `endpoint_id` and stable `artifact_id`.
- Key fields: `name`, `normalized_name`, `install_type`, `artifact_role`, `owner_artifact_id`, `install_scope`, `owner_user`, `risk_level`, `last_seen_at`, `status`.
- Uniqueness: `endpoint_id, artifact_id`.

`isra.removal_tasks`

- Stores operator removal requests and execution history.
- Status values currently used: `pending`, `executing`, `succeeded`, `failed`.
- Lease fields: `claimed_at`, `claimed_by`, `lease_token`, `lease_expires_at`.
- Completion fields: `started_at`, `completed_at`, `updated_at`, `log_output`, `result_summary`.

### Python Dataclasses

The shared model layer is [src/agent/models.py](../src/agent/models.py). Important dataclasses:

- `SoftwareArtifact`: normalized application/package/tool/remnant record.
- `RemovalPlan`: ordered list of removal steps plus risk and verification metadata.
- `RemovalStep`: command, args, timeout, expected exit code, privilege requirement.
- `RemovalExecution`: actual step results and final outcome.
- `VerificationResult`: post-removal proof or follow-up state.

## 4. Inventory Pipeline

### Collection

[src/agent/core/scanner.py](../src/agent/core/scanner.py) runs collectors in a fixed order:

1. `LinuxPackageCollector`
2. `LinuxSnapCollector`
3. `LinuxFlatpakCollector`
4. `LinuxManualBinaryCollector`
5. `LinuxDesktopCollector`
6. `LinuxServicesCollector`
7. `LinuxCronCollector`
8. `LinuxPipCollector`
9. `LinuxNpmCollector`
10. `LinuxCargoCollector`

Each collector is read-only. Failures are logged and do not abort the whole scan.

### Normalization And Ownership

[src/agent/intelligence/inventory.py](../src/agent/intelligence/inventory.py) builds the dashboard-ready snapshot.

Current ownership logic includes:

- Stable install-type priority for grouping duplicate names.
- Package-managed ownership by file path using `dpkg-query`, `rpm -qf`, or `pacman -Qo`.
- Package family binding for package suffixes such as `data`, `common`, `plugins`, `locale`, `doc`, `dev`.
- User-tool binding for pip/npm/cargo command aliases and portable binary names.
- Desktop-entry binding back to the executable/tool owner.
- Component suppression in the dashboard by setting `artifact_role = component`.

Visible dashboard artifacts are mainly parent applications/tools/remnants. Children remain available under each parent card.

### Sync Semantics

The agent posts a full inventory snapshot to:

```text
POST /api/control/agent/inventory
```

The control plane:

1. Upserts incoming artifacts on `endpoint_id, artifact_id`.
2. Marks missing previously-present artifact IDs as `removed`.
3. Marks legacy rows without `artifact_id` as `removed`.
4. Refreshes endpoint artifact count.
5. Invalidates inventory and endpoint caches.

## 5. Control Plane Behavior

### Authentication

Dashboard/API requests use bearer tokens:

- `viewer`: read snapshot, inventory, jobs, events.
- `operator`: request inventory refresh and queue removals.
- `approver`: reserved for future approval stages.
- `admin`: highest role.

Agent requests use:

```text
X-ISRA-Agent-Key: <ISRA_AGENT_SHARED_KEY>
```

When `ISRA_PRODUCTION=1` is set, the FastAPI middleware rejects all non-health requests if development tokens are still configured.

### Snapshot API

`GET /api/control/snapshot` reads inventory, endpoints, jobs, and live worker status in parallel. The dashboard uses this as its main polling source.

Control-plane caches:

- Inventory cache TTL: `ISRA_CONTROL_PLANE_INVENTORY_CACHE_SECONDS`, default 120 seconds.
- Jobs cache TTL: `ISRA_CONTROL_PLANE_JOBS_CACHE_SECONDS`, default 5 seconds.
- Endpoints cache TTL: `ISRA_CONTROL_PLANE_ENDPOINTS_CACHE_SECONDS`, default 60 seconds.

Mutating operations invalidate the affected caches.

### Inventory Refresh

`POST /api/control/inventory/refresh` sets `last_sync_requested_at` on target endpoints. Agents discover this on heartbeat and call `request_inventory_sync()`. If the control plane and workers are in the same process, local worker events are also triggered immediately.

### Removal Queue

`POST /api/control/removals` calls `enqueue_removal()`.

The control plane:

1. Checks for an existing `pending` or `executing` task by artifact ID or name.
2. Confirms the artifact is still present in inventory.
3. Resolves the latest artifact ID/name from inventory.
4. Checks again for an existing active task using the resolved identity.
5. Creates a new `pending` row only if needed.
6. Records a `job_queued` event.

This is the server-side part of the latest duplicate-job fix. The dashboard also collapses optimistic duplicate jobs when the real task arrives.

### Task Claim And Lease

Agents call:

```text
POST /api/control/agent/tasks/claim
```

The control plane:

1. Releases expired `executing` tasks back to `pending`.
2. Reads pending tasks for the endpoint.
3. Atomically patches one pending task to `executing`.
4. Assigns `lease_token` and `lease_expires_at`.
5. Returns the claimed task and records `job_claimed`.

Task completion requires the same lease token:

```text
POST /api/control/agent/tasks/{task_id}/complete
```

If the lease no longer matches, the control plane returns `409`.

### Job Events

Agents stream task lifecycle events through:

```text
POST /api/control/agent/tasks/{task_id}/events
```

Dashboard clients read:

```text
GET /api/control/jobs/{task_id}/events
GET /api/control/jobs/{task_id}/events?stream=1
```

Live events are held in memory while the control-plane process is alive. On completion, events are serialized into `removal_tasks.log_output`; completed jobs can reconstruct their timelines from persisted JSON.

## 6. Agent Worker Behavior

[src/agent/core/sync_worker.py](../src/agent/core/sync_worker.py) starts two daemon threads:

- `sync_telemetry_loop`
- `poll_tasks_loop`

### Endpoint Identity

The agent uses a persistent UUID. Candidate paths:

1. `ISRA_MACHINE_ID_FILE`
2. `/opt/isra/machine_id`
3. `$XDG_DATA_HOME/isra/machine_id`
4. `~/.isra_machine_id`
5. In-memory fallback if no path is writable

Packaged installs use `/var/lib/isra/machine_id`.

### Sync Loop

Default interval: `ISRA_SYNC_INTERVAL_SECONDS=300`, minimum 15 seconds.

The loop:

1. Waits for scheduled time or explicit sync request.
2. Registers/sends heartbeat.
3. Sends `running` sync state.
4. Builds inventory snapshot.
5. Posts inventory.
6. Sends final sync state and artifact count.

Concurrent sync requests coalesce if a sync is already running.

### Task Loop

Default poll interval: `ISRA_TASK_POLL_SECONDS=2`, minimum 2 seconds.

The loop:

1. Polls heartbeat state for remote refresh requests.
2. Claims a pending task for this endpoint.
3. Re-scans local artifacts for current truth.
4. Resolves the requested artifact by artifact ID/name.
5. Emits target, policy, plan, execution, and verification events.
6. Completes the task.
7. Requests a post-removal inventory sync.
8. Immediately tries to claim the next task.

## 7. Removal Pipeline

The local removal pipeline is:

```text
resolve artifact -> policy -> plan -> execute -> verify -> complete task -> refresh inventory
```

### Policy

[src/agent/intelligence/policy.py](../src/agent/intelligence/policy.py) blocks critical OS keywords using word-boundary matching.

Protected terms include:

```text
ssh, systemd, kernel, libc, dbus, sudo, pam, bash, grub,
apt, dpkg, snapd, python, network, gnome, x11
```

Package-manager installations are allowed only after an operator queues a removal.

### Planning

[src/agent/executor/planner.py](../src/agent/executor/planner.py) maps install types to commands:

| Install type | Planned command |
| --- | --- |
| `apt_package` | `apt-get purge --autoremove -y <name>` |
| `rpm_package` | `dnf remove -y`, `yum remove -y`, `zypper remove -y`, or `rpm -e` |
| `pacman_package` | `pacman -Rns --noconfirm <name>` |
| `snap_package` | `snap remove <name>` |
| `flatpak_app` | `flatpak uninstall -y <name>` |
| `portable_binary` | `rm -f <primary_path>` |
| `desktop_gui_app` | `rm -f <desktop_entry>` |
| `pip_package` | `pip uninstall -y <name>` |
| `npm_package` | `npm uninstall -g <name>` |
| `cargo_package` | `cargo uninstall <name>` |

### Execution

[src/agent/executor/runner.py](../src/agent/executor/runner.py):

- Runs commands as argument lists, not through a shell.
- Prepends `sudo -n` when a step requires root and the agent is not root.
- Streams stdout/stderr as `step_output` events.
- Enforces per-step timeouts.
- Stops on `abort` failures.
- Records exit codes, stdout, stderr, and final outcome.
- Passes only allowlisted environment variables to child processes.

The environment allowlist is:

```text
PATH, HOME, LANG, LC_ALL, LC_CTYPE, TERM, USER, LOGNAME, SHELL
```

`DEBIAN_FRONTEND=noninteractive` is added for Debian package operations.

### Verification

[src/agent/executor/verifier.py](../src/agent/executor/verifier.py) verifies the target after execution.

Checks include:

- `dpkg-query` for apt packages.
- `rpm -q` for rpm packages.
- `pacman -Q` for pacman packages.
- `snap list` for snap packages.
- `flatpak info` for flatpak apps.
- `pip show` for pip packages.
- `npm list -g` for npm packages.
- Filesystem existence for path-based artifacts.

Verification results:

- `passed`
- `passed_with_residuals`
- `requires_manual_followup`
- `failed`

`apt_package` with Debian `config-files` state is treated as `passed_with_residuals`.

## 8. Dashboard Implementation

The dashboard is implemented in [isra-dashboard/src/app/page.tsx](../isra-dashboard/src/app/page.tsx).

### Snapshot Polling

[useSnapshot](../isra-dashboard/src/app/hooks/useSnapshot.ts):

- Fetches `/api/control/snapshot`.
- Validates endpoint UUIDs, artifact endpoint UUIDs, and install types.
- Polls every 5 seconds normally.
- Polls every 2 seconds while active jobs exist.
- Avoids polling while the page is hidden.
- Refreshes immediately when the tab becomes visible.

### Realtime

[useSupabaseRealtime](../isra-dashboard/src/app/hooks/useSupabaseRealtime.ts):

- Subscribes to `postgres_changes` on schema `isra`, table `removal_tasks`.
- Merges changed jobs into local state.

### Job Timelines

[useJobEvents](../isra-dashboard/src/app/hooks/useJobEvents.ts):

- Loads persisted job events once.
- Opens an `EventSource` while a job is `pending` or `executing`.
- Reconnects with bounded exponential backoff.
- Builds synthetic optimistic events for optimistic local jobs.

### Optimistic Duplicate Collapse

[isra-dashboard/src/app/lib/jobs.ts](../isra-dashboard/src/app/lib/jobs.ts) merges jobs by ID and removes local `optimistic-*` jobs when a real server task arrives for the same endpoint/artifact.

This matches the newest commit on `main`: `Collapse optimistic duplicate removal jobs`.

## 9. Packaging

The package builder is [scripts/build-agent-package.sh](../scripts/build-agent-package.sh). It:

1. Builds the agent binary with `scripts/build-agent-binary.sh`.
2. Generates a temporary nfpm config.
3. Packages:
   - `/usr/bin/isra-agent`
   - systemd unit
   - `/etc/isra-agent.env`
   - `/etc/isra-agent.env.example`
4. Runs post-install/post-remove scripts from `packaging/scripts`.

Supported package types:

- `deb`
- `rpm`

Supported build architectures:

- `amd64`
- `arm64`

## 10. Operational Risks And Constraints

- Current job event live buffer is in-memory; completed jobs persist events into `log_output`, but live events can be lost on control-plane restart before completion.
- The agent shared key is symmetric. Rotate it carefully across control plane and endpoints.
- Removal commands are destructive and should be tested per distribution.
- Some collectors depend on local package-manager availability.
- Root/systemd access is required for realistic endpoint operation.
- The dashboard is designed to proxy through the control plane; it does not write Supabase directly.

## 11. Verification Commands

Backend diagnostics:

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

Dashboard:

```bash
cd isra-dashboard
npm run lint
npm run build
```

Package build:

```bash
python3 -m pip install -r requirements.txt -r requirements-build.txt
scripts/build-agent-package.sh deb amd64 0.1.0
scripts/build-agent-package.sh rpm amd64 0.1.0
```
