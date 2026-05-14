# ISRA Dashboard

Next.js 16 dashboard for the ISRA control plane. It provides the Apps, Fleet, and Logs views used to monitor endpoint inventory and queue controlled software removals.

## Current Version

- Package: `isra-dashboard`
- Version: `0.1.0`
- Current repo state: `v0.1.0-6-gd44d77c`

## Runtime Model

The dashboard has two data paths:

1. Server-side Next.js API routes proxy authenticated requests to the FastAPI control plane.
2. The browser subscribes to Supabase Realtime for `isra.removal_tasks` changes using the public anon key.

The dashboard does not write to Supabase directly and does not expose the Supabase service role key.

```mermaid
flowchart LR
    Browser["Browser UI"] --> Next["Next.js App Router"]
    Next --> Proxy["/api/control/* proxy routes"]
    Proxy --> Control["FastAPI control plane"]
    Browser -. "Supabase Realtime" .-> Supabase[("isra.removal_tasks")]
    Control <--> Supabase
```

## Features

- Apps view with search, endpoint filter, install-scope filter, status filter, and sorting.
- Fleet view with endpoint status and sync metadata.
- Logs view with removal history and expandable execution timelines.
- Snapshot polling from `/api/control/snapshot`.
- Faster polling while active jobs exist.
- Page Visibility API support to avoid hidden-tab polling.
- Supabase Realtime updates for removal task row changes.
- Server-sent event streaming for live task events.
- Optimistic removal jobs that are collapsed when the persisted task arrives.

## Development

```bash
cd isra-dashboard
npm install
npm run dev
```

Open `http://localhost:3000`.

## Build And Lint

```bash
npm run lint
npm run build
```

## Environment Variables

```env
CONTROL_PLANE_URL=http://127.0.0.1:8000
CONTROL_PLANE_VIEWER_TOKEN=dev-viewer-token
CONTROL_PLANE_OPERATOR_TOKEN=dev-operator-token
NEXT_PUBLIC_SUPABASE_URL=https://your-project.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=your-anon-key
```

In production, do not use development tokens. The proxy helper refuses missing or development tokens when `NODE_ENV=production` or `VERCEL_ENV=production`.

## Key Files

- `src/app/page.tsx` - main dashboard state controller.
- `src/app/hooks/useSnapshot.ts` - snapshot polling and validation.
- `src/app/hooks/useSupabaseRealtime.ts` - Supabase Realtime subscription.
- `src/app/hooks/useJobEvents.ts` - persisted and live job timeline events.
- `src/app/lib/jobs.ts` - job merge and optimistic duplicate collapse.
- `src/app/api/control/_lib.ts` - control-plane proxy helpers and token handling.

For full system documentation, see the root [README.md](../README.md), [technical document](../docs/technical-document.md), [architecture document](../docs/architecture.md), and [visual architecture demo](../docs/isra-demo-architecture.html).
