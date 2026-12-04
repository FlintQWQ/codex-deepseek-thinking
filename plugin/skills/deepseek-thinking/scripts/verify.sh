#!/usr/bin/env bash
# 只读检查：补丁 / 版本 / config / 代理端口
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
exec python3 "$HERE/patch_engine.py" verify "$@"
