#!/usr/bin/env python3
"""把 deepseek-thinking 合并进本地 marketplace 清单, 保留已有插件。"""
import json
import os
import sys

path = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser(
    "~/.codex/local-marketplace/.agents/plugins/marketplace.json")
os.makedirs(os.path.dirname(path), exist_ok=True)

if os.path.isfile(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
else:
    data = {"name": "local", "interface": {"displayName": "Local Plugins"},
            "plugins": []}

data.setdefault("name", "local")
data.setdefault("interface", {"displayName": "Local Plugins"})
plugins = data.setdefault("plugins", [])

entry = {
    "name": "deepseek-thinking",
    "source": {"source": "local", "path": "./plugins/deepseek-thinking"},
    "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
    "category": "Developer Tools",
}
remove = "--remove" in sys.argv
for i, p in enumerate(plugins):
    if p.get("name") == "deepseek-thinking":
        if remove:
            plugins.pop(i)
        else:
            plugins[i] = entry
        break
else:
    if not remove:
        plugins.append(entry)

with open(path, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)
    f.write("\n")
print(f"[marketplace] {path}")
