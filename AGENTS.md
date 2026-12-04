# AGENTS.md

给在这个仓库里工作的 agent 的说明。人类贡献者请看 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 项目是什么

把 DeepSeek 的原始思考显示在 **Codex 桌面端对话流**里的补丁工具。由三部分组成：

1. `plugin/` — Codex 插件（skill + 补丁引擎）
2. `bridge/` — 可选的 SSE 改写代理（`reasoning_text.*` → `reasoning_summary_*`）
3. `dist/` — 发布产物（由 `scripts/build.sh` 生成，不要手改）

## 硬性约束

修改 `patch_engine.py` 时必须遵守：

- **只做等长替换**。`webview.asar` 的每个文件用 offset 定位，长度一变整个包就报废。
  新增补丁前先断言 `len(old) == len(new)`。
- **不要放宽成模糊匹配**。锚点找不到就 `Fail`，让用户跑 `diagnose`。
  宁可拒绝写入，也不能猜。
- **不要依赖固定偏移**。一律通过 `read_asar_header()` + `file_table()` 定位，
  再在文件范围内搜索。
- **写入前必须备份，写入后必须自校验**，失败自动回滚。
- **不要碰用户数据**：不改 `~/.codex/sessions`、不读 `auth.json`、不记录密钥。

## 目录约定

```
plugin/.codex-plugin/plugin.json      # 版本号唯一来源
plugin/skills/deepseek-thinking/      # SKILL.md + scripts/
bridge/                               # Node 代理, 无第三方依赖
bridge/launch-codex.sh.in             # 启动器模板 (随 Codex 启停)
scripts/bootstrap.py                  # 跨平台安装入口
scripts/install-launcher.sh           # 安装生命周期托管 (Linux)
scripts/build.sh                      # 打包
dist/                                 # 产物, 已提交以便直接下载
```

## 改补丁的正确流程

1. 准备一份**原始** `webview.asar`（用户首次安装前脚本会自动备份）。
2. 只读测试定位，不写文件：
   ```bash
   CODEX_WEBVIEW_ASAR=/path/to/orig.asar \
     python3 plugin/skills/deepseek-thinking/scripts/patch_engine.py diagnose
   ```
   每个锚点 `count` 都应为 1（diagnose 只覆盖 3 项基础补丁的原始锚点；
   已打补丁的 asar 上 count=0 是正常的）。
3. 在副本上跑 `summary`，再和已生效的 asar 比对 SHA-256：
   ```bash
   cp orig.asar /tmp/t.asar
   CODEX_THINKING_STATE=/tmp/st CODEX_THINKING_BACKUP=/tmp/bk \
     python3 plugin/skills/deepseek-thinking/scripts/patch_engine.py summary --asar /tmp/t.asar
   sha256sum /tmp/t.asar /usr/lib/chatgpt/resources/webview.asar
   ```
4. 全量回归：`verify` + 幂等（连续跑两次 `summary`）、回滚可用。

## 版本与发布

版本号只改 `plugin/.codex-plugin/plugin.json`。发布步骤：

```bash
# 1. 改版本号
# 2. 重新打包
bash scripts/build.sh
# 3. 提交
git add -A && git commit -m "release: vX.Y.Z"
# 4. 打 tag 并推送
git tag -a vX.Y.Z -m "vX.Y.Z" && git push && git push origin vX.Y.Z
```

注意：本仓库是 **SHA-256 对象格式**（GitHub 新仓库默认）。不要用旧版 Git 重建仓库，
也不要把 SHA-1 仓库直接推上来。

## 提交前检查

```bash
python3 -m py_compile plugin/skills/deepseek-thinking/scripts/patch_engine.py scripts/*.py
bash -n install.sh uninstall.sh plugin/skills/deepseek-thinking/scripts/*.sh
python3 -c "import json;json.load(open('plugin/.codex-plugin/plugin.json'))"
```

CI（`.github/workflows/ci.yml`）会跑同样的检查。

## 禁止

- 提交任何 `.bak`、`webview.asar`、密钥、token、用户上游地址。
- 在公开文档里写"官方支持"或暗示与 OpenAI / DeepSeek 有关联。
- 用 `--force` 推送 `main`。
