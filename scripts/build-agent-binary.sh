#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3}"
ARCH_LABEL="${1:-$(uname -m)}"
DIST_DIR="$ROOT_DIR/dist/binary/$ARCH_LABEL"
WORK_DIR="$ROOT_DIR/build/pyinstaller/$ARCH_LABEL"

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "[ISRA] Python interpreter '$PYTHON_BIN' not found."
  exit 1
fi

rm -rf "$DIST_DIR" "$WORK_DIR"

"$PYTHON_BIN" -m PyInstaller \
  --noconfirm \
  --clean \
  --distpath "$DIST_DIR" \
  --workpath "$WORK_DIR" \
  "$ROOT_DIR/packaging/pyinstaller/isra-agent.spec"

if [ ! -x "$DIST_DIR/isra-agent" ]; then
  echo "[ISRA] PyInstaller did not produce $DIST_DIR/isra-agent"
  exit 1
fi

echo "$DIST_DIR/isra-agent"
