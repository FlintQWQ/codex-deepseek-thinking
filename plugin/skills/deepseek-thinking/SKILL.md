---
name: deepseek-thinking
description: 检查、重打或回滚 Codex 桌面端"思考流常驻显示"补丁，并维护随 Codex 启停的 8787 reasoning bridge。当用户说思考流不见了、看不到 reasoning、Thought 只闪一下、多段思考互相顶掉、Codex 升级后失效、重打补丁、回滚补丁、端口服务没起来时使用。
---

# DeepSeek Thinking 维护

本项目让上游原始 reasoning（`reasoning_text.*`）以持久、可折叠的 Thought 块显示在
Codex 桌面端对话流里。**默认是端口模式**：本地 bridge 把 `reasoning_text.*` 复制成
`reasoning_summary_*`，UI 走原生 summary 渲染；界面只保留 3 项基础补丁。

直连模式（`install`）已在 v1.1.0 移除。它让 UI 直接读 `content`，会与原生
header / 活动组 / role 判定冲突，表现为"新一段顶掉上一段""完成后没有 Thought 头"。
旧版本残留的 4 项直连补丁会被 `summary` 自动撤销。

## 判断当前状态

```bash
bash <skill>/scripts/verify.sh
```

端口模式的正常输出：

```
expand-default           OK
keep-reason              OK
reasoning-standalone     OK
reasoning-content        OFF  直连补丁, 应撤销
reasoning-persist        OFF  直连补丁, 应撤销
reasoning-persist-v2     OFF  直连补丁, 应撤销
reasoning-header-toggle  OFF  直连补丁, 应撤销
version                  OK
config                   OK
proxy-8787               OK
```

- 前三项 `OK` + 后四项 `OFF` + `proxy-8787 OK` → 状态正常。
- 前三项任一 `MISS` → 补丁丢失（通常是 Codex 升级），需要重打。
- 后四项变成 `OK` → 还有旧直连补丁残留，重跑 `summary` 撤销。
- `version state=A now=B` → Codex 版本变了，明确告诉用户需要重打。
- `proxy-8787 MISS` → bridge 没起来，见「端口服务」。

## 重打补丁

**不要自己尝试 `sudo`。** 沙箱有 `no_new_privileges`，模型侧执行必然失败。
把命令原样交给用户在系统终端执行：

```bash
sudo python3 <skill>/scripts/patch_engine.py summary
```

`summary` 会撤销 4 项直连专用补丁、确保 3 项基础补丁在位；写入前自动备份到
`/var/backups/codex-thinking/`，写完自校验，失败自动回滚。

执行完让用户**完全退出 Codex 再打开**，并新开一轮对话验证（旧消息不会重绘）。

## 端口服务（8787）

推荐让 bridge 随 Codex 启停：

```bash
bash scripts/install-launcher.sh            # 安装
bash scripts/install-launcher.sh --uninstall # 移除
```

它会生成 `~/.local/share/codex-thinking/launch-codex.sh`（先起 bridge 再 `exec` Codex，
bridge 成为 Codex 的直接子进程）和用户级 `chatgpt.desktop`；另有 `setsid` 守护在所有
`ChatGPT` 进程退出后停桥。日志：`~/.local/share/codex-thinking/bridge.log`。

排查：

```bash
ss -ltnp | grep 8787                     # 端口是否在听
tail -20 ~/.local/share/codex-thinking/bridge.log
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8787/compatible-mode/v1/models
```

`401` 是正常的（没带 key）；`502` 说明上游地址不对。

## 定位失败时

```bash
python3 <skill>/scripts/patch_engine.py diagnose
```

若 `expanded:"8.75rem"`、`case"reasoning":case"commandExecution"` 或 `C.summary`
的 count 变成 0，说明新版前端结构变了，需要人工重新定位后更新 `patch_engine.py`
顶部常量。不要放宽成模糊匹配后写入。

## 回滚

```bash
sudo bash <skill>/scripts/rollback.sh
```

默认取最近一份备份；也可 `--file /path/to.bak` 指定。

## 风险与边界

- 修改官方安装目录的 `webview.asar`，属非官方改动，Codex 升级会覆盖（重跑 `summary`）。
- 补丁只改前端渲染分支，不改发给模型的数据，不影响计费。
- `reasoning_content` 类（Chat Completions）与 Anthropic/Gemini 原生思考需要转换层，
  当前未内置；OpenAI o 系 / GPT-5 只有加密摘要，不适用。
- 若 Codex 启用完整性校验，补丁可能导致启动异常，此时立刻 `rollback`。
