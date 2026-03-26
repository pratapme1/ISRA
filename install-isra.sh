#!/usr/bin/env bash

# =================================================================
# Intelligent Software Removal Agent (ISRA) - Enterprise Deployment
# Phase 14: Automated Persistence Daemonization
# =================================================================

set -e

echo "[ISRA DEPLOYMENT] Initializing zero-trust architecture migration..."

# 1. Enforce superuser execution context
if [ "$EUID" -ne 0 ]; then
  echo "[!] ABORTED: The ISRA installation sequence requires elevated root privileges. Please run: sudo ./install-isra.sh"
  exit 1
fi

TARGET_DIR="/opt/isra"

# 2. Establish persistent architecture structure
echo "[ISRA DEPLOYMENT] Replicating core engine binaries into $TARGET_DIR..."
rm -rf "$TARGET_DIR" 2>/dev/null || true
mkdir -p "$TARGET_DIR"

# Copy source code and dependencies securely
cp -r src "$TARGET_DIR/"
if [ -f "start.sh" ]; then cp start.sh "$TARGET_DIR/"; fi

# 3. Construct isolated autonomous python environment
echo "[ISRA DEPLOYMENT] Compiling isolated Python 3 binary runtime..."
cd "$TARGET_DIR"
python3 -m venv .venv
source .venv/bin/activate
pip install fastapi uvicorn pydantic requests > /dev/null 2>&1

# 4. Inject SystemD Persistence Daemon
echo "[ISRA DEPLOYMENT] Writing low-level systemd initialization protocols..."

cat << 'EOF' > /etc/systemd/system/isra.service
[Unit]
Description=Intelligent Software Removal Agent (ISRA) - Core Intelligence Engine
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/opt/isra
# Booting the FastAPI Uvicorn engine natively into the background
ExecStart=/opt/isra/.venv/bin/uvicorn src.api.server:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=3
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

# 5. Boot sequence authorization & execution
echo "[ISRA DEPLOYMENT] Handing execution control over to systemd..."
systemctl daemon-reload
systemctl enable isra.service
systemctl restart isra.service

echo "================================================================="
echo "[✓] THE ISRA PLATFORM IS NOW ONLINE AND PERSISTENT."
echo "================================================================="
echo "Access the Intelligent Dashboard globally at: http://localhost:8000"
echo "To monitor deep-level AI telemetry: sudo journalctl -fu isra.service"
echo "To manually halt the engine: sudo systemctl stop isra.service"
echo "================================================================="
