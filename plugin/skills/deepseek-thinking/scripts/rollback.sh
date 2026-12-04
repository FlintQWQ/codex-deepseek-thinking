#!/usr/bin/env bash
# 从最近备份恢复 webview.asar
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
if [ "$(id -u)" -ne 0 ]; then
  echo "[!] 需要 root：sudo bash \"$HERE/rollback.sh\""
  exit 1
fi
exec python3 "$HERE/patch_engine.py" rollback "$@"
