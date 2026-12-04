#!/usr/bin/env bash
# 重打 Codex 思考流补丁（幂等；端口模式，撤销直连补丁）
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
if [ "$(id -u)" -ne 0 ]; then
  echo "[!] 需要 root 权限写入 /usr/lib，请运行："
  echo "    sudo bash \"$HERE/install.sh\""
  exit 1
fi
exec python3 "$HERE/patch_engine.py" summary "$@"
