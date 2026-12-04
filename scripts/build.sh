#!/usr/bin/env bash
# 打发布包: dist/deepseek-thinking-<version>.{tar.gz,zip} + SHA256SUMS.txt
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VER="$(python3 -c "import json;print(json.load(open('$ROOT/plugin/.codex-plugin/plugin.json'))['version'])")"
NAME="deepseek-thinking-$VER"
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT

mkdir -p "$ROOT/dist"
rm -f "$ROOT/dist/$NAME.tar.gz" "$ROOT/dist/$NAME.zip"
mkdir -p "$STAGE/$NAME"
cp -a "$ROOT"/README.md "$ROOT"/README.en.md "$ROOT"/LICENSE "$ROOT"/CHANGELOG.md \
      "$ROOT"/AGENTS.md "$ROOT"/CONTRIBUTING.md \
      "$ROOT"/install.sh "$ROOT"/install.ps1 "$ROOT"/uninstall.sh \
      "$ROOT"/plugin "$ROOT"/bridge "$ROOT"/scripts "$ROOT"/docs "$STAGE/$NAME/"
find "$STAGE" -name '__pycache__' -prune -exec rm -rf {} + 2>/dev/null || true
find "$STAGE" -name '*.pyc' -delete 2>/dev/null || true

tar czf "$ROOT/dist/$NAME.tar.gz" -C "$STAGE" "$NAME"
if command -v zip >/dev/null 2>&1; then
  (cd "$STAGE" && zip -qr "$ROOT/dist/$NAME.zip" "$NAME")
else
  echo "[warn] 未安装 zip, 跳过 .zip"
fi
(cd "$ROOT/dist" && sha256sum "$NAME".tar.gz "$NAME".zip > SHA256SUMS.txt 2>/dev/null || \
  sha256sum "$NAME".tar.gz > SHA256SUMS.txt)
echo "[ok] $ROOT/dist"
ls -lh "$ROOT/dist"
