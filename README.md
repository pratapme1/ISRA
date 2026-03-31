# ISRA — Intelligent Software Removal Agent

Enterprise-grade software inventory and removal system. Scans endpoints for installed software, surfaces AI-identified risks, and executes controlled removal workflows with real-time progress tracking.

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│  Browser  →  Next.js Dashboard (Vercel)                 │
│               ↕ Supabase Realtime (job updates)         │
│               ↕ /api/control/snapshot (15s cache)       │
├─────────────────────────────────────────────────────────┤
│  Supabase (isra schema)                                 │
│   • inventory     – software artifacts per endpoint     │
│   • endpoints     – registered machines                 │
│   • removal_tasks – job queue and execution history     │
├─────────────────────────────────────────────────────────┤
│  ISRA Agent (runs on each managed endpoint)             │
│   • Scans installed software every 5 minutes            │
│   • Pushes inventory to Supabase                        │
│   • FastAPI control plane for removal jobs              │
└─────────────────────────────────────────────────────────┘
```

## Repository Structure

```
├── src/
│   ├── api/
│   │   └── server.py              # FastAPI control plane
│   └── agent/
│       ├── core/
│       │   └── sync_worker.py     # 5-minute inventory sync loop
│       ├── collectors/linux/
│       │   └── package_collector.py
│       ├── executor/
│       │   ├── planner.py         # Removal plan builder
│       │   ├── runner.py          # Executes removal commands
│       │   └── verifier.py        # Post-removal verification
│       ├── intelligence/
│       │   ├── inventory.py       # Inventory management
│       │   ├── normalizer.py      # Artifact name normalisation
│       │   └── policy.py          # Protected-software policy engine
│       └── models.py              # Shared data models
├── packaging/                     # Packaged Linux agent assets
│   ├── pyinstaller/               # Agent binary build spec
│   ├── systemd/                   # Packaged service unit
│   └── scripts/                   # Package install hooks
├── scripts/                       # Local build helpers for packaged agent
├── isra-dashboard/                # Next.js 16 dashboard (deploy to Vercel)
│   └── src/app/
│       ├── api/control/
│       │   └── snapshot/route.ts  # Direct Supabase read, 15s cache
│       ├── hooks/
│       │   ├── useSnapshot.ts     # Polling + Page Visibility API
│       │   └── useSupabaseRealtime.ts
│       └── page.tsx
├── supabase_schema.sql            # Run once in Supabase SQL editor
├── requirements.txt               # Python dependencies
├── run_daemon.py                  # Legacy source deployment entry point
├── run_agent.py                   # Agent-only runtime entry point
├── install-agent-oracle.sh        # Agent-only source installer for Oracle Linux
├── install-daemon.sh              # Production install script
├── isra-agent.service             # systemd unit (agent)
└── isra-dashboard.service         # systemd unit (dashboard)
```

## Quick Start

Detailed packaged-agent runbook:

- [`docs/linux-agent-deployment.md`](docs/linux-agent-deployment.md)

### 1. Supabase Setup

Create a project at [supabase.com](https://supabase.com), then run `supabase_schema.sql` in the SQL editor.

Enable Realtime for the `isra.removal_tasks` table in Supabase → Database → Replication.

### 2. Dashboard — Deploy to Vercel

1. Push this repo to GitHub
2. Import into [Vercel](https://vercel.com) — set **Root Directory** to `isra-dashboard`
3. Add environment variables in Vercel → Settings → Environment Variables:

| Variable | Description |
|---|---|
| `SUPABASE_URL` | Your Supabase project URL |
| `SUPABASE_SERVICE_ROLE_KEY` | Service role key (server-side only, bypasses RLS) |
| `NEXT_PUBLIC_SUPABASE_URL` | Same Supabase project URL (used client-side for Realtime) |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Anon/public key |
| `CONTROL_PLANE_URL` | URL of the ISRA agent's FastAPI server (e.g. `https://your-server:8000`) |
| `CONTROL_PLANE_VIEWER_TOKEN` | Token for read operations |
| `CONTROL_PLANE_OPERATOR_TOKEN` | Token for triggering removals |

4. Deploy

### 3. Agent — Packaged Linux Install

Packaged installs are the recommended production path for Linux endpoints. The build pipeline produces:

- `.deb` packages for Debian/Ubuntu-family systems
- `.rpm` packages for Oracle/RHEL/Rocky/Alma-family systems

Build locally:

```bash
python3 -m pip install -r requirements.txt -r requirements-build.txt

scripts/build-agent-package.sh deb amd64 0.1.0
scripts/build-agent-package.sh rpm amd64 0.1.0
```

Install on the target machine:

```bash
# Debian / Ubuntu
sudo dpkg -i isra-agent_<version>_<arch>.deb

# Oracle / RHEL / Rocky / Alma
sudo rpm -Uvh isra-agent-<version>-1.<arch>.rpm
```

Then configure and start the packaged agent:

```bash
sudo cp /etc/isra-agent.env.example /etc/isra-agent.env
sudoedit /etc/isra-agent.env
sudo systemctl enable --now isra-agent
sudo journalctl -u isra-agent -f
```

### 4. Agent — Legacy Source Install on Endpoint

Use this only if you are not using the packaged Linux agent yet.

```bash
git clone <this-repo>
cd AGI_Removal_Agent

# Copy and fill in your credentials
cp .env.example .env
# Edit .env with your Supabase URL, keys, and control plane tokens

sudo bash install-daemon.sh
```

The install script:
- Creates a system `isra` user
- Installs the Python agent and FastAPI backend as a systemd service
- Builds and installs the Next.js dashboard as a systemd service (optional, if self-hosting)
- Starts both services on boot

### 5. Environment File (`.env`)

```env
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_ANON_KEY=your-anon-key
SUPABASE_SERVICE_ROLE_KEY=your-service-role-key
DATABASE_URL=postgresql://postgres:password@db.your-project.supabase.co:5432/postgres

CONTROL_PLANE_TOKENS=viewer:your-viewer-token,operator:your-operator-token
ISRA_PRODUCTION=1
```

**Never commit `.env` or any file containing real keys.**

## Dashboard Features

- **Apps tab** — all installed software across all endpoints, filtered to active (non-removed) items only
- **Fleet tab** — endpoint status and last sync time
- **Logs tab** — removal job history with execution timeline
- Real-time job updates via Supabase Realtime
- Removal jobs with a `succeeded` status are immediately hidden from the inventory (no waiting for next scan)
- Skeleton loading state on first load; yellow warning banner if the API is temporarily unavailable

## Agent Behaviour

- Scans installed software (apt, snap, pip, npm, AppImages, desktop apps) every 5 minutes
- Pushes inventory to Supabase (`isra.inventory` table)
- Items confirmed gone after a removal are marked `status = removed` and hidden from the dashboard
- Protected software (kernel, systemd, libc, etc.) is blocked by the policy engine and cannot be queued for removal
- Packaged Linux agent installs use `systemd` + `/etc/isra-agent.env`; source installs still use the repo-root `.env`

## Security Notes

- The service role key is used only server-side in Next.js route handlers — never exposed to the browser
- The browser uses the anon key with Supabase RLS for Realtime subscriptions only
- When `ISRA_PRODUCTION=1` is set, the agent rejects requests using default dev tokens
- Child processes spawned by the removal runner receive only an allowlisted set of environment variables — secrets are never leaked to removal commands
