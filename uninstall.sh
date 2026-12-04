#!/usr/bin/env bash
# 卸载插件（不自动回滚 webview 补丁, 回滚单独执行）
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
CODEX_HOME="${CODEX_HOME:-$HOME/.codex}"
MARKET="$CODEX_HOME/local-marketplace"
PLUGDIR="$MARKET/plugins/deepseek-thinking"

echo "[hint] 若要还原界面, 请在删除前执行:"
echo "       sudo python3 $PLUGDIR/skills/deepseek-thinking/scripts/patch_engine.py rollback"
echo "[hint] 若安装过随 Codex 启停的 bridge:"
echo "       bash $HERE/scripts/install-launcher.sh --uninstall"
echo ""
codex plugin remove deepseek-thinking@local >/dev/null 2>&1 || true
rm -rf "$PLUGDIR"
python3 "$HERE/scripts/merge_marketplace.py" \
  "$MARKET/.agents/plugins/marketplace.json" --remove 2>/dev/null || true
echo "[ok] 插件已移除。"
