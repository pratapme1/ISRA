#!/bin/bash

set -euo pipefail

echo "[ISRA] Starting Oracle Linux agent deployment..."

ISRA_HOME="${ISRA_HOME:-/opt/isra}"
SOURCE_DIR="$(pwd)"
AGENT_USER="${ISRA_AGENT_USER:-root}"
SERVICE_NAME="${ISRA_AGENT_SERVICE_NAME:-isra-agent}"

if [ "$EUID" -ne 0 ]; then
  echo "[ISRA] Please run as root: sudo ./install-agent-oracle.sh"
  exit 1
fi

if [ ! -f "$SOURCE_DIR/.env" ]; then
  echo "[ISRA] Missing $SOURCE_DIR/.env. Copy .env.example to .env and fill in the agent values first."
  exit 1
fi

PACKAGE_MANAGER=""
if command -v dnf >/dev/null 2>&1; then
  PACKAGE_MANAGER="dnf"
elif command -v yum >/dev/null 2>&1; then
  PACKAGE_MANAGER="yum"
else
  echo "[ISRA] Neither dnf nor yum is available on this machine."
  exit 1
fi

echo "[ISRA] Installing base packages..."
"$PACKAGE_MANAGER" install -y git python3 python3-pip

PYTHON_BIN="$(command -v python3.11 || command -v python3)"
if [ -z "$PYTHON_BIN" ]; then
  echo "[ISRA] Python 3 is required."
  exit 1
fi

echo "[ISRA] Validating Python version and required environment variables..."
SOURCE_ENV="$SOURCE_DIR/.env" "$PYTHON_BIN" - <<'PY'
from pathlib import Path
import os
import sys

if sys.version_info < (3, 10):
    print(f"[ISRA] Python 3.10+ is required. Found {sys.version.split()[0]}.")
    sys.exit(1)

values = {}
for line in Path(os.environ["SOURCE_ENV"]).read_text(encoding="utf-8").splitlines():
    stripped = line.strip()
    if not stripped or stripped.startswith("#") or "=" not in stripped:
        continue
    key, value = stripped.split("=", 1)
    values[key.strip()] = value.strip()

required = [
    "CONTROL_PLANE_URL",
    "ISRA_AGENT_SHARED_KEY",
]
missing = [key for key in required if not values.get(key)]
if missing:
    print("[ISRA] Missing required .env keys: " + ", ".join(missing))
    sys.exit(1)
PY

echo "[ISRA] Provisioning $ISRA_HOME..."
mkdir -p "$ISRA_HOME"
SOURCE_REALPATH="$(readlink -f "$SOURCE_DIR")"
TARGET_REALPATH="$(readlink -f "$ISRA_HOME")"
if [ "$SOURCE_REALPATH" != "$TARGET_REALPATH" ]; then
  cp -r "$SOURCE_DIR"/. "$ISRA_HOME"/
fi
chown -R "$AGENT_USER:$AGENT_USER" "$ISRA_HOME"

echo "[ISRA] Preparing machine identity path..."
ISRA_HOME="$ISRA_HOME" "$PYTHON_BIN" - <<'PY'
from pathlib import Path
import os

source_path = Path(os.environ["ISRA_HOME"]) / ".env"
values = {}
for line in source_path.read_text(encoding="utf-8").splitlines():
    stripped = line.strip()
    if not stripped or stripped.startswith("#") or "=" not in stripped:
        continue
    key, value = stripped.split("=", 1)
    values[key.strip()] = value.strip()

machine_id_path = Path(values.get("ISRA_MACHINE_ID_FILE", "/var/lib/isra/machine_id"))
machine_id_path.parent.mkdir(parents=True, exist_ok=True)
PY

echo "[ISRA] Preparing log files..."
touch /var/log/isra.log /var/log/isra.err
chown "$AGENT_USER:$AGENT_USER" /var/log/isra.log /var/log/isra.err

echo "[ISRA] Creating virtual environment..."
"$PYTHON_BIN" -m venv "$ISRA_HOME/venv"
"$ISRA_HOME/venv/bin/pip" install --upgrade pip
"$ISRA_HOME/venv/bin/pip" install -r "$ISRA_HOME/requirements.txt"

echo "[ISRA] Writing systemd service..."
cat >/etc/systemd/system/"$SERVICE_NAME".service <<EOF
[Unit]
Description=ISRA Agent
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$AGENT_USER
WorkingDirectory=$ISRA_HOME
EnvironmentFile=$ISRA_HOME/.env
Environment=ISRA_ENABLE_AGENT_WORKERS=true
Environment=ISRA_SYNC_INTERVAL_SECONDS=30
Environment=ISRA_TASK_POLL_SECONDS=2
Environment=ISRA_SUPABASE_TIMEOUT_SECONDS=120
ExecStart=$ISRA_HOME/venv/bin/python3 -u $ISRA_HOME/run_agent.py
Restart=always
RestartSec=10
TimeoutStopSec=20
KillMode=control-group
StandardOutput=append:/var/log/isra.log
StandardError=append:/var/log/isra.err

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable "$SERVICE_NAME"
systemctl restart "$SERVICE_NAME"

echo "[ISRA] Oracle Linux agent deployment complete."
echo "[ISRA] Service: $SERVICE_NAME"
echo "[ISRA] Verify with:"
echo "  sudo systemctl status $SERVICE_NAME --no-pager"
echo "  sudo tail -f /var/log/isra.log"
