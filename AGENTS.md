# Repository Guidelines

## Project Structure & Module Organization
`src/agent/` contains the Python removal engine: `collectors/linux/` gathers system artifacts, `intelligence/` normalizes and evaluates risk, `executor/` plans and runs removals, and `core/` handles shared services such as DB and sync workers. `src/api/server.py` exposes the FastAPI API and serves the legacy static UI from `src/api/static/`. Root-level `test_*.py` files are diagnostic scripts for collectors, intelligence, and execution flow. `isra-dashboard/` is a separate Next.js 16 dashboard with App Router code in `src/app/` and Supabase client code in `src/lib/`. Deployment assets live in `*.service`, `install-*.sh`, and `supabase_schema.sql`.

## Build, Test, and Development Commands
Backend setup and local API:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
./start.sh
python run_daemon.py
```
Use `./start.sh` for a reload-enabled FastAPI dev server on `:8000`; use `python run_daemon.py` for the daemon entrypoint. Run backend diagnostics with `python test_collectors.py`, `python test_intelligence.py`, and `python test_action.py`.

Dashboard workflow:
```bash
cd isra-dashboard
npm install
npm run dev
npm run build
npm run lint
```

## Coding Style & Naming Conventions
Python follows 4-space indentation, `snake_case` for functions/modules, and `PascalCase` for classes. Preserve the existing `dataclass` model layer in `src/agent/models.py` and keep collector IDs and `install_type_hint` values stable because downstream logic depends on those strings. Frontend code uses TypeScript, React function components, and 2-space indentation; keep component names in `PascalCase` and state/helpers in `camelCase`. Lint the dashboard with `npm run lint` before opening a PR.

## Testing Guidelines
There is no formal pytest suite yet; current coverage is script-based and system-dependent. Add or update a root-level `test_*.py` diagnostic when changing collector, policy, or executor behavior. Prefer small deterministic checks around normalization and planning logic, and note any tests that require Linux package managers, systemd, or sudo.

## Commit & Pull Request Guidelines
History is minimal (`Initial commit of ISRA complete codebase`), so keep commit subjects short, imperative, and specific, for example `Add npm collector filtering`. PRs should summarize affected layers (`collector`, `API`, `dashboard`, `systemd`), list commands you ran, link any issue, and include screenshots for `isra-dashboard/` UI changes. Call out schema, service-file, or destructive-command changes explicitly.

## Security & Configuration Tips
Do not commit populated `.env` files or Supabase secrets. Review removal and cleanup commands carefully before merging; this repo executes package-manager and filesystem operations. Document any new environment variables and any requirement for root, systemd, or external services.
