#!/usr/bin/env bash
# 让 8787 bridge 随 Codex 启动而启动、随 Codex 退出而退出 (Linux 桌面版)。
#
# 用法:
#   bash scripts/install-launcher.sh
#   UPSTREAM_BASE=https://your-upstream bash scripts/install-launcher.sh
#   bash scripts/install-launcher.sh --uninstall
#
# 原理: 写一个用户级 chatgpt.desktop 覆盖系统入口, Exec 指向包装脚本。
# 包装脚本先拉起 bridge(若端口空闲), 再 exec 真正的 Codex; bridge 因此成为
# Codex 的直接子进程, 另有一个 setsid 守护在所有 ChatGPT 进程退出后补刀。
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DIR="$HOME/.local/share/codex-thinking"
APPS="$HOME/.local/share/applications"
DESKTOP_SYS="/usr/share/applications/chatgpt.desktop"
PORT="${PORT:-8787}"

die() { echo "[x] $*" >&2; exit 1; }

if [ "${1:-}" = "--uninstall" ]; then
  rm -f "$APPS/chatgpt.desktop"
  systemctl --user disable --now codex-thinking-bridge.service 2>/dev/null || true
  pkill -f "codex-thinking/bridge/server.mjs" 2>/dev/null || true
  update-desktop-database "$APPS" 2>/dev/null || true
  echo "[ok] 已移除启动包装与常驻服务; 下次从菜单启动将恢复原始入口"
  exit 0
fi

[ "$(uname -s)" = "Linux" ] || die "本脚本仅支持 Linux; Windows/macOS 见 README"

NODE="$(command -v node || true)"
[ -n "$NODE" ] || die "找不到 node, 请先安装 Node.js 18+"
CODEX_BIN="$(command -v chatgpt || true)"
[ -n "$CODEX_BIN" ] || die "找不到 chatgpt 命令, 请确认已安装 Codex 桌面版"
[ -f "$DESKTOP_SYS" ] || die "未找到 $DESKTOP_SYS"

UPSTREAM="${UPSTREAM_BASE:-}"
if [ -z "$UPSTREAM" ]; then
  UPSTREAM="$(python3 - "$HOME/.codex/config.toml" <<'PY'
import re, sys
try:
    s = open(sys.argv[1], encoding="utf-8").read()
except OSError:
    sys.exit(0)
for m in re.finditer(r'^\[model_providers\.[^\]]+\][^\[]*?base_url\s*=\s*"([^"]+)"', s, re.M | re.S):
    u = m.group(1)
    if "127.0.0.1" not in u and "localhost" not in u:
        print(u)
        break
PY
)"
fi
# 兜底 1: 已安装过的启动器里记着上游
if [ -z "$UPSTREAM" ] && [ -f "$DIR/launch-codex.sh" ]; then
  UPSTREAM="$(sed -n 's/^UPSTREAM="\(.*\)"$/\1/p' "$DIR/launch-codex.sh" | head -1)"
fi
# 兜底 2: 上次运行日志里的 "listening on ... -> https://..."
if [ -z "$UPSTREAM" ] && [ -f "$DIR/bridge.log" ]; then
  UPSTREAM="$(grep -o '-> https\?://[^ ]*' "$DIR/bridge.log" | tail -1 | sed 's#^-> ##')"
fi
[ -n "$UPSTREAM" ] || die "无法从 config.toml 推断上游, 请用 UPSTREAM_BASE=https://... 运行"
UPSTREAM="${UPSTREAM%/}"

mkdir -p "$DIR" "$APPS"
rm -rf "$DIR/bridge"
cp -r "$ROOT/bridge" "$DIR/bridge"

sed -e "s#@DIR@#$DIR#g" \
    -e "s#@UPSTREAM@#$UPSTREAM#g" \
    -e "s#@PORT@#$PORT#g" \
    -e "s#@NODE@#$NODE#g" \
    -e "s#@CODEX_BIN@#$CODEX_BIN#g" \
    "$ROOT/bridge/launch-codex.sh.in" > "$DIR/launch-codex.sh"
chmod +x "$DIR/launch-codex.sh"

sed "s#^Exec=.*#Exec=$DIR/launch-codex.sh %U#" "$DESKTOP_SYS" > "$APPS/chatgpt.desktop"
chmod +x "$APPS/chatgpt.desktop"
update-desktop-database "$APPS" 2>/dev/null || true

# 旧的 systemd 常驻服务会和生命周期托管打架, 一并停用
systemctl --user disable --now codex-thinking-bridge.service 2>/dev/null || true

# 端口空闲就先把桥拉起来, 让当前这轮 Codex 立刻可用
"$DIR/launch-codex.sh" --ensure

cat <<EOF
[ok] 已安装 Codex 生命周期托管
     上游     : $UPSTREAM
     端口     : 127.0.0.1:$PORT
     启动器   : $DIR/launch-codex.sh
     桌面入口 : $APPS/chatgpt.desktop
[!] 请完全退出 Codex 后从菜单重新打开, 之后 bridge 会随 Codex 自动启停。
EOF
