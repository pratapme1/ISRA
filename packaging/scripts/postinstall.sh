#!/bin/sh
set -e

mkdir -p /var/lib/isra

if command -v systemctl >/dev/null 2>&1; then
  systemctl daemon-reload >/dev/null 2>&1 || true
fi

cat <<'EOF'
[ISRA] Package installed.
[ISRA] Edit /etc/isra-agent.env, then start the agent with:
[ISRA]   sudo systemctl enable --now isra-agent
EOF
