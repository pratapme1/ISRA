# Custom URL And Postgres Migration Runbook

This document covers two related but different migrations:

1. Moving ISRA to custom dashboard/control-plane URLs.
2. Replacing Supabase-managed persistence with plain PostgreSQL.

The custom URL migration is mostly configuration. The PostgreSQL migration requires a storage-adapter change because the current control plane uses Supabase PostgREST APIs, not direct `DATABASE_URL` queries.

## 1. Current State

Current production-oriented architecture:

```mermaid
flowchart LR
    Browser["Browser"] --> Dashboard["Next.js dashboard"]
    Dashboard -->|"server proxy\nCONTROL_PLANE_URL"| Control["FastAPI control plane"]
    Dashboard -. "Supabase anon key\nRealtime removal_tasks" .-> Supabase[("Supabase")]
    Control -->|"SUPABASE_SERVICE_ROLE_KEY\nPostgREST"| Supabase
    Agent["Linux agent"] -->|"CONTROL_PLANE_URL\nX-ISRA-Agent-Key"| Control
```

Current Supabase-specific dependencies:

- [src/api/server.py](../src/api/server.py) uses `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY`.
- `ControlPlaneStore._request()` calls Supabase REST paths such as `/rest/v1/inventory`.
- Dashboard [useSupabaseRealtime](../isra-dashboard/src/app/hooks/useSupabaseRealtime.ts) subscribes to Supabase Realtime for `isra.removal_tasks`.
- [supabase_schema.sql](../supabase_schema.sql) creates the `isra` schema and Supabase RLS/realtime grants.

Current custom URL support already present:

- Dashboard server routes use `CONTROL_PLANE_URL`.
- Agent uses `CONTROL_PLANE_URL`.
- FastAPI CORS uses `CONTROL_PLANE_ALLOWED_ORIGINS`.
- Dashboard public Realtime config uses `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_ANON_KEY`.

## 2. Target Options

### Option A: Custom URLs Only

Use this when Supabase remains the database/realtime provider, but the dashboard and control plane move to custom domains.

```mermaid
flowchart LR
    User["User"] --> Dash["https://dashboard.company.com"]
    Dash --> API["https://isra-api.company.com"]
    API --> Supabase[("Supabase")]
    Agent["Agents"] --> API
```

This needs DNS, TLS, and environment variable updates. No code migration is required.

### Option B: Plain Postgres With PostgREST

Use this when the database moves off Supabase, but you want the smallest control-plane code change.

```mermaid
flowchart LR
    Dashboard --> Control["FastAPI control plane"]
    Control --> PostgREST["Self-hosted PostgREST"]
    PostgREST --> PG[("PostgreSQL")]
    Dashboard -. "disable Supabase Realtime\nuse SSE + polling" .-> Control
    Agent --> Control
```

This preserves the REST style but requires hosting PostgREST and replacing Supabase Realtime.

### Option C: Plain Postgres With Native Driver

Use this for the clean long-term architecture.

```mermaid
flowchart LR
    Dashboard --> Control["FastAPI control plane"]
    Control --> Pool["PgBouncer / pooler"]
    Pool --> PG[("PostgreSQL")]
    Dashboard -. "SSE job events\nsnapshot polling" .-> Control
    Agent --> Control
```

This requires implementing a Postgres-backed store behind the same `ControlPlaneStore` behavior.

## 3. Custom URL Migration

### 3.1 DNS And TLS

Create two DNS records:

| Name | Target |
| --- | --- |
| `dashboard.company.com` | Vercel dashboard deployment |
| `isra-api.company.com` | FastAPI control-plane host |

Both should terminate HTTPS with valid certificates.

### 3.2 Control-Plane Environment

On the FastAPI host:

```env
CONTROL_PLANE_ALLOWED_ORIGINS=https://dashboard.company.com
CONTROL_PLANE_VIEWER_TOKEN=<viewer-token>
CONTROL_PLANE_OPERATOR_TOKEN=<operator-token>
CONTROL_PLANE_APPROVER_TOKEN=<approver-token>
CONTROL_PLANE_ADMIN_TOKEN=<admin-token>
ISRA_AGENT_SHARED_KEY=<agent-shared-key>
ISRA_PRODUCTION=1
```

If still using Supabase:

```env
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SERVICE_ROLE_KEY=<service-role-key>
```

### 3.3 Dashboard Environment

On Vercel or the dashboard host:

```env
CONTROL_PLANE_URL=https://isra-api.company.com
CONTROL_PLANE_VIEWER_TOKEN=<viewer-token>
CONTROL_PLANE_OPERATOR_TOKEN=<operator-token>
NEXT_PUBLIC_SUPABASE_URL=https://your-project.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=<anon-key>
```

Redeploy the dashboard after changing these values.

### 3.4 Agent Environment

On each endpoint:

```env
CONTROL_PLANE_URL=https://isra-api.company.com
ISRA_AGENT_SHARED_KEY=<agent-shared-key>
ISRA_SYNC_INTERVAL_SECONDS=300
ISRA_TASK_POLL_SECONDS=2
ISRA_MACHINE_ID_FILE=/var/lib/isra/machine_id
```

Restart:

```bash
sudo systemctl restart isra-agent
sudo journalctl -u isra-agent -n 100 --no-pager
```

### 3.5 Custom URL Validation

```bash
curl -fsS https://isra-api.company.com/health
curl -fsS -H "Authorization: Bearer $CONTROL_PLANE_VIEWER_TOKEN" \
  https://isra-api.company.com/api/control/snapshot
```

Dashboard validation:

- Apps view loads inventory.
- Fleet view shows endpoint last-seen updates.
- Logs view loads jobs.
- Queueing a test removal creates one task, not duplicate optimistic tasks.

## 4. Plain Postgres Migration Strategy

### Recommended Path

For long-term maintainability, use Option C:

1. Keep the FastAPI API contract unchanged.
2. Replace the internal persistence implementation.
3. Keep agents and dashboard pointed at `CONTROL_PLANE_URL`.
4. Replace Supabase Realtime with control-plane SSE and snapshot polling.
5. Add optional Postgres `LISTEN/NOTIFY` later if multi-instance event fan-out is needed.

## 5. Database Schema For Plain Postgres

Keep the same `isra` schema and table names so application behavior remains stable.

For new plain Postgres deployments, prefer `pgcrypto` and `gen_random_uuid()`:

```sql
create extension if not exists pgcrypto;
create schema if not exists isra;

create table if not exists isra.endpoints (
    id uuid primary key default gen_random_uuid(),
    hostname text not null,
    os_info text,
    ip_address text,
    status text default 'online',
    last_seen timestamptz default now(),
    artifact_count integer default 0,
    last_sync_requested_at timestamptz,
    last_sync_started_at timestamptz,
    last_sync_completed_at timestamptz,
    last_sync_status text default 'idle',
    last_sync_artifact_count integer default 0,
    last_sync_error text,
    sync_interval_seconds integer,
    created_at timestamptz default now()
);

create table if not exists isra.inventory (
    id uuid primary key default gen_random_uuid(),
    endpoint_id uuid references isra.endpoints(id) on delete cascade,
    artifact_id text not null,
    owner_artifact_id text,
    normalized_name text,
    artifact_role text default 'application',
    install_scope text,
    owner_user text,
    name text not null,
    version text,
    publisher text,
    install_type text,
    install_date date,
    size_bytes bigint,
    risk_level text default 'low',
    status text default 'present',
    last_seen_at timestamptz default now(),
    unique(endpoint_id, artifact_id)
);

create table if not exists isra.removal_tasks (
    id uuid primary key default gen_random_uuid(),
    endpoint_id uuid references isra.endpoints(id) on delete cascade,
    artifact_id text,
    artifact_name text not null,
    status text default 'pending',
    log_output text,
    result_summary text,
    issuer text default 'Admin',
    claimed_at timestamptz,
    claimed_by text,
    lease_token text,
    lease_expires_at timestamptz,
    started_at timestamptz,
    completed_at timestamptz,
    created_at timestamptz default now(),
    updated_at timestamptz default now()
);
```

Recommended indexes:

```sql
create index if not exists idx_endpoints_hostname
    on isra.endpoints(hostname);

create index if not exists idx_endpoints_last_seen
    on isra.endpoints(last_seen desc);

create unique index if not exists idx_inventory_endpoint_artifact
    on isra.inventory(endpoint_id, artifact_id);

create index if not exists idx_inventory_endpoint_status
    on isra.inventory(endpoint_id, status);

create index if not exists idx_inventory_endpoint_name
    on isra.inventory(endpoint_id, normalized_name);

create index if not exists idx_inventory_present_endpoint_name
    on isra.inventory(endpoint_id, normalized_name)
    where status = 'present';

create index if not exists idx_inventory_present_owner
    on isra.inventory(endpoint_id, owner_artifact_id)
    where status = 'present' and owner_artifact_id is not null;

create index if not exists idx_removal_tasks_endpoint_status_created
    on isra.removal_tasks(endpoint_id, status, created_at);

create index if not exists idx_removal_tasks_endpoint_artifact_status
    on isra.removal_tasks(endpoint_id, artifact_id, status);

create index if not exists idx_removal_tasks_active
    on isra.removal_tasks(endpoint_id, status, created_at)
    where status in ('pending', 'executing');

create index if not exists idx_removal_tasks_updated
    on isra.removal_tasks(updated_at desc, created_at desc);
```

Why these indexes matter:

- The dashboard and control plane frequently filter inventory by `status = 'present'`.
- Removal queue operations filter by endpoint, artifact, status, and creation time.
- Partial indexes keep the hot active/present paths smaller than full-table indexes.
- Foreign-key and filter columns should be indexed before fleet scale grows.

Optional event persistence table:

```sql
create table if not exists isra.task_events (
    id bigserial primary key,
    task_id uuid references isra.removal_tasks(id) on delete cascade,
    seq integer not null,
    event_type text not null,
    payload jsonb not null default '{}'::jsonb,
    created_at timestamptz default now(),
    unique(task_id, seq)
);

create index if not exists idx_task_events_task_seq
    on isra.task_events(task_id, seq);
```

Use this if the control plane will run multiple replicas or if live event loss during restarts is unacceptable.

## 6. Exporting Supabase Data

Preferred path is a logical dump from Supabase Postgres to the new Postgres host.

```bash
pg_dump "$SUPABASE_DATABASE_URL" \
  --schema=isra \
  --format=custom \
  --no-owner \
  --no-acl \
  --file=isra.dump

pg_restore "$TARGET_DATABASE_URL" \
  --clean \
  --if-exists \
  --no-owner \
  --no-acl \
  --dbname="$TARGET_DATABASE_URL" \
  isra.dump
```

If extension defaults differ, migrate UUID defaults after restore:

```sql
create extension if not exists pgcrypto;

alter table isra.endpoints
  alter column id set default gen_random_uuid();
alter table isra.inventory
  alter column id set default gen_random_uuid();
alter table isra.removal_tasks
  alter column id set default gen_random_uuid();
```

Post-restore checks:

```sql
select count(*) from isra.endpoints;
select count(*) from isra.inventory where status = 'present';
select count(*) from isra.removal_tasks;

select endpoint_id, count(*)
from isra.inventory
where status = 'present'
group by endpoint_id
order by count(*) desc;
```

## 7. Control-Plane Code Migration

### 7.1 Add A Store Interface

Create a store boundary so Supabase and Postgres implementations share behavior:

```text
src/api/stores/
  base.py              # abstract interface
  supabase_store.py    # current REST implementation moved out of server.py
  postgres_store.py    # new direct Postgres implementation
```

Minimum interface:

```python
class ControlPlaneStoreBase:
    def is_configured(self) -> bool: ...
    def list_inventory(self) -> list[dict]: ...
    def list_endpoints(self) -> list[dict]: ...
    def get_endpoint(self, endpoint_id: str) -> dict | None: ...
    def request_inventory_refresh(self, endpoint_id: str | None = None) -> int: ...
    def list_jobs(self) -> list[dict]: ...
    def get_job(self, task_id: str) -> dict | None: ...
    def list_job_events(self, task_id: str, since: int = 0) -> list[dict]: ...
    def record_task_event(self, task_id: str, event_type: str, payload: dict | None = None) -> dict: ...
    def enqueue_removal(self, endpoint_id: str, artifact_name: str, issuer: str, artifact_id: str | None = None) -> dict: ...
    def upsert_endpoint(self, endpoint: dict) -> None: ...
    def sync_inventory(self, endpoint_id: str, artifacts: list[dict]) -> dict: ...
    def claim_removal_task(self, endpoint_id: str, claimed_by: str, lease_seconds: int) -> dict | None: ...
    def complete_task(self, task_id: str, lease_token: str, status: str, log_output: str, result_summary: str) -> None: ...
```

### 7.2 Add Native Postgres Dependencies

Recommended:

```text
psycopg[binary,pool]
```

Environment:

```env
CONTROL_PLANE_STORE=postgres
DATABASE_URL=postgresql://isra_app:<password>@postgres.company.com:5432/isra
DATABASE_POOL_MIN=1
DATABASE_POOL_MAX=10
```

Use PgBouncer or another pooler in front of Postgres for production. Postgres connections are expensive; a pooler prevents the control plane from exhausting database connections during dashboard polling or agent bursts.

### 7.3 SQL Patterns To Preserve Behavior

Use transactions for queue and inventory mutation paths.

Claim one pending task safely:

```sql
with candidate as (
    select id
    from isra.removal_tasks
    where endpoint_id = %(endpoint_id)s
      and status = 'pending'
    order by created_at asc
    limit 1
    for update skip locked
)
update isra.removal_tasks task
set status = 'executing',
    claimed_at = now(),
    claimed_by = %(claimed_by)s,
    lease_token = %(lease_token)s,
    lease_expires_at = now() + (%(lease_seconds)s || ' seconds')::interval,
    started_at = now(),
    updated_at = now()
from candidate
where task.id = candidate.id
returning task.*;
```

Release expired leases:

```sql
update isra.removal_tasks
set status = 'pending',
    claimed_at = null,
    claimed_by = null,
    lease_token = null,
    lease_expires_at = null,
    updated_at = now()
where endpoint_id = %(endpoint_id)s
  and status = 'executing'
  and lease_expires_at < now();
```

Complete only if the lease is valid:

```sql
update isra.removal_tasks
set status = %(status)s,
    log_output = %(log_output)s,
    result_summary = %(result_summary)s,
    completed_at = now(),
    lease_token = null,
    lease_expires_at = null,
    updated_at = now()
where id = %(task_id)s
  and status = 'executing'
  and lease_token = %(lease_token)s
returning *;
```

Upsert inventory:

```sql
insert into isra.inventory (
    endpoint_id, artifact_id, normalized_name, artifact_role, install_scope,
    owner_user, name, version, publisher, install_type, owner_artifact_id,
    install_date, size_bytes, risk_level, status, last_seen_at
)
values (...)
on conflict (endpoint_id, artifact_id)
do update set
    normalized_name = excluded.normalized_name,
    artifact_role = excluded.artifact_role,
    install_scope = excluded.install_scope,
    owner_user = excluded.owner_user,
    name = excluded.name,
    version = excluded.version,
    publisher = excluded.publisher,
    install_type = excluded.install_type,
    owner_artifact_id = excluded.owner_artifact_id,
    install_date = excluded.install_date,
    size_bytes = excluded.size_bytes,
    risk_level = excluded.risk_level,
    status = 'present',
    last_seen_at = excluded.last_seen_at;
```

Mark missing artifacts removed:

```sql
update isra.inventory
set status = 'removed',
    last_seen_at = now()
where endpoint_id = %(endpoint_id)s
  and status = 'present'
  and artifact_id <> all(%(seen_artifact_ids)s);
```

For very large arrays, use a temporary table or `unnest()` instead of a giant array parameter.

## 8. Replacing Supabase Realtime

Supabase Realtime currently improves dashboard responsiveness, but it is not the only live path. The dashboard already has:

- Snapshot polling.
- SSE job event stream from `/api/control/jobs/{task_id}/events?stream=1`.

Minimum migration:

1. Make `useSupabaseRealtime()` a no-op when `NEXT_PUBLIC_SUPABASE_URL` is unset.
2. Keep snapshot polling and SSE job timelines.
3. Remove `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_ANON_KEY` from the dashboard environment.

Recommended production migration:

1. Persist task events in `isra.task_events`.
2. Control plane serves SSE from persisted events.
3. Optionally add Postgres `LISTEN/NOTIFY` so multiple control-plane instances can wake SSE streams when events are inserted.

Example notify trigger:

```sql
create or replace function isra.notify_task_event()
returns trigger language plpgsql as $$
begin
  perform pg_notify(
    'isra_task_events',
    json_build_object('task_id', new.task_id, 'seq', new.seq)::text
  );
  return new;
end;
$$;

drop trigger if exists task_events_notify on isra.task_events;
create trigger task_events_notify
after insert on isra.task_events
for each row execute function isra.notify_task_event();
```

## 9. Security And Roles For Plain Postgres

Do not connect as a superuser from the application.

Example role split:

```sql
create role isra_app login password '<strong-password>';
grant usage on schema isra to isra_app;
grant select, insert, update on isra.endpoints to isra_app;
grant select, insert, update on isra.inventory to isra_app;
grant select, insert, update on isra.removal_tasks to isra_app;
grant select, insert, update on isra.task_events to isra_app;
grant usage, select on all sequences in schema isra to isra_app;

revoke all on schema public from public;
```

If the dashboard never connects to Postgres directly, no browser-facing database role is needed.

## 10. Cutover Plan

### Phase 1: Prepare

- Stand up target Postgres.
- Apply schema and indexes.
- Add connection pooler.
- Add `CONTROL_PLANE_STORE=postgres` feature flag.
- Implement and test `PostgresControlPlaneStore`.
- Disable or replace Supabase Realtime.

### Phase 2: Dry Run

- Restore a recent Supabase dump into target Postgres.
- Run API diagnostics against the new store.
- Point a staging dashboard at the staging control plane.
- Point one test endpoint at the staging control plane.

Validation:

```bash
curl -fsS https://staging-api.company.com/health
curl -fsS -H "Authorization: Bearer $CONTROL_PLANE_VIEWER_TOKEN" \
  https://staging-api.company.com/api/control/snapshot
```

Run diagnostics:

```bash
python test_control_plane.py
python test_sync_worker.py
python test_runner_events.py
```

### Phase 3: Freeze And Export

- Pause dashboard removal actions.
- Stop agents or temporarily block task claims.
- Dump Supabase `isra` schema.
- Restore into target Postgres.
- Run row-count and spot-check queries.

### Phase 4: Switch Traffic

- Deploy control plane with:

```env
CONTROL_PLANE_STORE=postgres
DATABASE_URL=postgresql://...
```

- Update dashboard `CONTROL_PLANE_URL` if changing hostnames.
- Update agent `CONTROL_PLANE_URL` if changing hostnames.
- Restart agents gradually.

### Phase 5: Observe

Watch:

- Control-plane logs.
- Postgres connection count.
- Slow queries.
- `isra.endpoints.last_seen`.
- `isra.removal_tasks` active rows.
- Dashboard snapshot latency.

Useful SQL:

```sql
select status, count(*)
from isra.removal_tasks
group by status;

select hostname, status, last_seen, last_sync_status, last_sync_error
from isra.endpoints
order by last_seen desc;

select count(*)
from pg_stat_activity
where datname = current_database();
```

## 11. Rollback Plan

If the Postgres migration fails:

1. Keep the Supabase database unchanged until the new Postgres path is proven.
2. Revert control plane environment to:

```env
CONTROL_PLANE_STORE=supabase
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SERVICE_ROLE_KEY=<service-role-key>
```

3. Redeploy/restart the control plane.
4. If URL changed, point dashboard and agents back to the previous `CONTROL_PLANE_URL`.
5. Confirm `/api/control/snapshot` and agent heartbeats recover.

## 12. Acceptance Criteria

Custom URL migration is complete when:

- Dashboard loads through the custom domain.
- Control plane health responds through the custom API domain.
- CORS allows the dashboard domain only.
- Agents heartbeat through the custom API domain.
- A removal task can be queued, claimed, completed, and observed in Logs.

Postgres migration is complete when:

- Control plane no longer requires `SUPABASE_URL` or `SUPABASE_SERVICE_ROLE_KEY`.
- `DATABASE_URL` points to the new Postgres or pooler endpoint.
- Inventory sync writes to plain Postgres.
- Task queue claim/complete lease behavior matches the Supabase-backed behavior.
- Dashboard works without Supabase Realtime, or Realtime has been replaced by SSE/Postgres notify.
- No service uses a Postgres superuser credential.
- Query paths have indexes for present inventory, active tasks, endpoint status, and task event history.

