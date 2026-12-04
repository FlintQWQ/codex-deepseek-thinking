#!/usr/bin/env python3
"""确保 config.toml 里有 [marketplaces.local] 指向本地 marketplace。"""
import os
import sys

codex_home = os.environ.get("CODEX_HOME") or os.path.expanduser("~/.codex")
cfg = os.path.join(codex_home, "config.toml")
market = os.path.join(codex_home, "local-marketplace")

os.makedirs(codex_home, exist_ok=True)
text = ""
if os.path.isfile(cfg):
    with open(cfg, encoding="utf-8") as f:
        text = f.read()

if "[marketplaces.local]" in text:
    print("[marketplace] 已注册 local, 跳过")
    sys.exit(0)

block = f'''
[marketplaces.local]
source_type = "local"
source = "{market}"
'''
with open(cfg, "a", encoding="utf-8") as f:
    f.write(block if text.endswith("\n") or not text else "\n" + block)
print(f"[marketplace] 已写入 {cfg} -> {market}")
