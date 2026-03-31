#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PACKAGER="${1:-}"
ARCH="${2:-}"
VERSION="${3:-}"
PYTHON_BIN="${PYTHON_BIN:-python3}"

if [ -z "$PACKAGER" ] || [ -z "$ARCH" ] || [ -z "$VERSION" ]; then
  echo "Usage: scripts/build-agent-package.sh <deb|rpm> <amd64|arm64> <version>"
  exit 1
fi

if ! command -v nfpm >/dev/null 2>&1; then
  echo "[ISRA] nfpm is required to build $PACKAGER packages."
  exit 1
fi

BINARY_PATH="$("$ROOT_DIR/scripts/build-agent-binary.sh" "$ARCH")"
OUTPUT_DIR="$ROOT_DIR/dist/packages/$VERSION"
mkdir -p "$OUTPUT_DIR"

case "$PACKAGER" in
  deb)
    TARGET_PATH="$OUTPUT_DIR/isra-agent_${VERSION}_${ARCH}.deb"
    SERVICE_DST="/lib/systemd/system/isra-agent.service"
    ;;
  rpm)
    if [ "$ARCH" = "amd64" ]; then
      RPM_ARCH="x86_64"
    else
      RPM_ARCH="aarch64"
    fi
    TARGET_PATH="$OUTPUT_DIR/isra-agent-${VERSION}-1.${RPM_ARCH}.rpm"
    SERVICE_DST="/usr/lib/systemd/system/isra-agent.service"
    ;;
  *)
    echo "[ISRA] Unsupported packager: $PACKAGER"
    exit 1
    ;;
esac

TMP_CONFIG="$(mktemp)"
trap 'rm -f "$TMP_CONFIG"' EXIT

cat >"$TMP_CONFIG" <<EOF
name: isra-agent
arch: $ARCH
platform: linux
version: $VERSION
section: utils
priority: optional
maintainer: ISRA
description: Intelligent Software Removal Agent
license: Proprietary
homepage: https://github.com/pratapme1/ISRA
contents:
  - src: $BINARY_PATH
    dst: /usr/bin/isra-agent
    file_info:
      mode: 0755
  - src: $ROOT_DIR/packaging/systemd/isra-agent.service
    dst: $SERVICE_DST
    file_info:
      mode: 0644
  - src: $ROOT_DIR/packaging/isra-agent.env
    dst: /etc/isra-agent.env
    type: config|noreplace
    file_info:
      mode: 0600
  - src: $ROOT_DIR/packaging/isra-agent.env
    dst: /etc/isra-agent.env.example
    file_info:
      mode: 0644
scripts:
  postinstall: $ROOT_DIR/packaging/scripts/postinstall.sh
  postremove: $ROOT_DIR/packaging/scripts/postremove.sh
EOF

nfpm package \
  --packager "$PACKAGER" \
  --config "$TMP_CONFIG" \
  --target "$TARGET_PATH"

echo "$TARGET_PATH"
