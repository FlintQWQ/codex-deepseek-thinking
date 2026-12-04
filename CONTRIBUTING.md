# Contributing

欢迎提交 issue 和 PR。这个项目修改的是 Codex 桌面端的本地安装文件，所以改动需要格外小心。

## 开发环境

- Python 3.10+（仅标准库）
- Node 18+（只跑 `bridge/` 时需要）
- Linux / macOS / Windows 均可开发，但**打补丁测试目前只在 Linux 上验证过**

## 提 PR 前

1. 读 [AGENTS.md](AGENTS.md) 里的硬性约束（等长替换、禁止模糊匹配）。
2. 跑一遍：
   ```bash
   python3 -m py_compile plugin/skills/deepseek-thinking/scripts/patch_engine.py scripts/*.py
   bash -n install.sh uninstall.sh plugin/skills/deepseek-thinking/scripts/*.sh
   ```
3. 如果改了 `patch_engine.py`，说明你测过的 Codex 版本和 `webview.asar` 的 SHA-256。
4. 如果新增了锚点，附上 `diagnose` 输出。

## 报告问题

请附上：

- Codex 版本（`linux-package-metadata.json` 里的 `version`）
- `patch_engine.py diagnose` 的完整输出
- `verify` 的输出
- 操作系统

**不要**贴 token、API key 或完整的上游 URL。
