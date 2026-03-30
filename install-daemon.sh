#!/bin/bash

set -euo pipefail

echo "[ISRA] Starting enterprise deployment..."

ISRA_HOME="${ISRA_HOME:-/opt/isra}"
SOURCE_DIR="$(pwd)"
SERVICE_USER="${ISRA_SERVICE_USER:-isra}"
AGENT_USER="${ISRA_AGENT_USER:-root}"
DASHBOARD_USER="${ISRA_DASHBOARD_USER:-$SERVICE_USER}"
BACKEND_PORT="${ISRA_BACKEND_PORT:-8000}"
DASHBOARD_PORT="${ISRA_DASHBOARD_PORT:-3000}"

if [ "$EUID" -ne 0 ]; then
  echo "[ISRA] Please run as root: sudo ./install-daemon.sh"
  exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
  echo "[ISRA] python3 is required."
  exit 1
fi

if ! command -v npm >/dev/null 2>&1; then
  echo "[ISRA] npm is required to build and run the dashboard."
  exit 1
fi

if ! id "$SERVICE_USER" >/dev/null 2>&1; then
  useradd --system --create-home --home-dir "$ISRA_HOME" --shell /usr/sbin/nologin "$SERVICE_USER"
fi

if ! id "$DASHBOARD_USER" >/dev/null 2>&1; then
  useradd --system --create-home --home-dir "$ISRA_HOME" --shell /usr/sbin/nologin "$DASHBOARD_USER"
fi

echo "[ISRA] Provisioning $ISRA_HOME..."
mkdir -p "$ISRA_HOME"
cp -r "$SOURCE_DIR"/. "$ISRA_HOME"/
chown -R "$DASHBOARD_USER:$DASHBOARD_USER" "$ISRA_HOME"

echo "[ISRA] Preparing log files..."
touch /var/log/isra.log /var/log/isra.err /var/log/isra-dashboard.log /var/log/isra-dashboard.err
chown "$AGENT_USER:$AGENT_USER" /var/log/isra.log /var/log/isra.err
chown "$DASHBOARD_USER:$DASHBOARD_USER" /var/log/isra-dashboard.log /var/log/isra-dashboard.err

echo "[ISRA] Creating virtual environment..."
python3 -m venv "$ISRA_HOME/venv"
"$ISRA_HOME/venv/bin/pip" install --upgrade pip
"$ISRA_HOME/venv/bin/pip" install -r "$ISRA_HOME/requirements.txt"

echo "[ISRA] Installing dashboard dependencies..."
cd "$ISRA_HOME/isra-dashboard"
if [ -f package-lock.json ]; then
  sudo -u "$DASHBOARD_USER" npm ci
else
  sudo -u "$DASHBOARD_USER" npm install
fi

# Ensure server-side Supabase credentials are available to the Next.js runtime
echo "[ISRA] Injecting Supabase server-side credentials into .env.local..."
grep -E "SUPABASE_URL|SUPABASE_SERVICE_ROLE_KEY" "$ISRA_HOME/.env" >> "$ISRA_HOME/isra-dashboard/.env.local" 2>/dev/null || true

sudo -u "$DASHBOARD_USER" npm run build

echo "[ISRA] Writing systemd service units..."
sed \
  -e "s|User=isra|User=$AGENT_USER|g" \
  -e "s|/opt/isra|$ISRA_HOME|g" \
  -e "s|PORT=3000|PORT=$DASHBOARD_PORT|g" \
  "$ISRA_HOME/isra-agent.service" > /etc/systemd/system/isra-agent.service

sed \
  -e "s|User=isra|User=$DASHBOARD_USER|g" \
  -e "s|/opt/isra|$ISRA_HOME|g" \
  -e "s|PORT=3000|PORT=$DASHBOARD_PORT|g" \
  "$ISRA_HOME/isra-dashboard.service" > /etc/systemd/system/isra-dashboard.service

echo "[ISRA] Updating backend port to $BACKEND_PORT..."
python3 - <<PY
from pathlib import Path
path = Path("$ISRA_HOME/run_daemon.py")
text = path.read_text(encoding="utf-8")
text = text.replace('port=8000', 'port=$BACKEND_PORT')
path.write_text(text, encoding="utf-8")
PY

systemctl daemon-reload
systemctl enable isra-agent isra-dashboard
systemctl restart isra-agent
systemctl restart isra-dashboard

echo "[ISRA] Deployment complete."
echo "[ISRA] API: http://localhost:$BACKEND_PORT"
echo "[ISRA] Dashboard: http://localhost:$DASHBOARD_PORT"
