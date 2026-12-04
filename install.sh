#!/usr/bin/env bash
# DeepSeek Thinking — 一键安装到 Codex 桌面端（插件部分）
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
CODEX_HOME="${CODEX_HOME:-$HOME/.codex}"
MARKET="$CODEX_HOME/local-marketplace"
PLUGDIR="$MARKET/plugins/deepseek-thinking"
PY="$PLUGDIR/skills/deepseek-thinking/scripts/patch_engine.py"

say() { printf '%s\n' "$*"; }

command -v python3 >/dev/null 2>&1 || { say "[x] 需要 python3"; exit 1; }
[ -d "$CODEX_HOME" ] || { say "[x] 未找到 $CODEX_HOME，请先安装并启动一次 Codex"; exit 1; }

say "[1/4] 复制插件到 $PLUGDIR"
mkdir -p "$MARKET/plugins" "$MARKET/.agents/plugins"
rm -rf "$PLUGDIR"
cp -a "$HERE/plugin" "$PLUGDIR"

say "[2/4] 注册本地 marketplace"
python3 "$HERE/scripts/merge_marketplace.py" "$MARKET/.agents/plugins/marketplace.json"
python3 "$HERE/scripts/register_marketplace.py"

say "[3/4] 安装插件"
if command -v codex >/dev/null 2>&1; then
  codex plugin add deepseek-thinking@local --json || {
    say "[!] codex plugin add 失败, 可在 Codex 插件页手动启用 DeepSeek Thinking"
  }
else
  say "[!] 未找到 codex 命令, 请稍后在 Codex 插件页手动启用"
fi

say "[4/4] 检查目标安装包"
python3 "$PY" diagnose 2>&1 | head -3 || true

say ""
say "=============================================================="
say " 还剩两步: 给 webview 打补丁 (需要 sudo) + 让 bridge 随 Codex 启停"
say ""
say "   sudo python3 \"$PY\" summary"
say "   bash \"$HERE/scripts/install-launcher.sh\""
say ""
say " 装完完全退出 Codex, 从菜单重新打开, 新开一轮对话即可看到 Thought 块。"
say "=============================================================="
