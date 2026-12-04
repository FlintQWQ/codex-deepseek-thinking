#!/usr/bin/env python3
"""跨平台插件安装：复制插件、注册 marketplace、调用 codex plugin add。"""
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODEX_HOME = os.environ.get("CODEX_HOME") or os.path.join(
    os.path.expanduser("~"), ".codex")
MARKET = os.path.join(CODEX_HOME, "local-marketplace")
PLUG = os.path.join(MARKET, "plugins", "deepseek-thinking")
PY = os.path.join(PLUG, "skills", "deepseek-thinking", "scripts",
                  "patch_engine.py")


def step(n, msg):
    print(f"[{n}/4] {msg}")


def main():
    if not os.path.isdir(CODEX_HOME):
        print(f"[x] 未找到 {CODEX_HOME}，请先安装并启动一次 Codex")
        return 1

    step(1, f"复制插件到 {PLUG}")
    os.makedirs(os.path.join(MARKET, "plugins"), exist_ok=True)
    os.makedirs(os.path.join(MARKET, ".agents", "plugins"), exist_ok=True)
    if os.path.isdir(PLUG):
        shutil.rmtree(PLUG)
    shutil.copytree(os.path.join(HERE, "plugin"), PLUG)

    step(2, "注册本地 marketplace")
    subprocess.run([sys.executable,
                    os.path.join(HERE, "scripts", "merge_marketplace.py"),
                    os.path.join(MARKET, ".agents", "plugins",
                                 "marketplace.json")], check=True)
    subprocess.run([sys.executable,
                    os.path.join(HERE, "scripts", "register_marketplace.py")],
                   check=True)

    step(3, "安装插件")
    exe = shutil.which("codex")
    if exe:
        r = subprocess.run([exe, "plugin", "add", "deepseek-thinking@local",
                            "--json"])
        if r.returncode != 0:
            print("[!] codex plugin add 失败，可在 Codex 插件页手动启用")
    else:
        print("[!] 未找到 codex 命令，请稍后在插件页手动启用")

    step(4, "检查目标安装包")
    subprocess.run([sys.executable, PY, "diagnose"])

    print()
    print("=" * 62)
    if os.name == "nt":
        print(" 最后一步：打界面补丁（管理员 PowerShell，端口模式）")
        print(f'   python "{PY}" summary')
        print()
        print(" 打补丁前必须完全退出 Codex（Windows 会锁住 asar 文件）。")
    else:
        print(" 最后一步：打界面补丁（需要 root，端口模式）")
        print(f'   sudo python3 "{PY}" summary')
    print("=" * 62)
    return 0


if __name__ == "__main__":
    sys.exit(main())
