---
name: deepseek-thinking
description: 检查、重打或回滚 Codex 桌面端"DeepSeek 思考流常驻显示"补丁。当用户说思考流不见了、看不到 reasoning、Thought 只闪一下、Codex 升级后失效、重打补丁、回滚补丁时使用。
---

# DeepSeek Thinking 补丁维护

这个 skill 维护的是 `webview.asar` 里的 8 项等长补丁，让 DeepSeek 的原始 reasoning
以独立、默认展开、完成后不消失的 Thought 块渲染在对话流里。

v1.0.5 的 `reasoning-persist`：同一轮里每段思考都各自常驻展开，
新的一段开始时不会把上一段收成一行标题，活动组也不再随最终回答自动折叠。

v1.0.6 又加了 `reasoning-persist-v2`：reasoning 在回合结束后仍归为 `keep`，
不会进入可折叠的 disclosure 区；忽略历史 turn 的默认折叠；流式阶段直接显示原始
`content`。专门修复“多段思考只剩最后一段”和“回答完成后展开流消失”。

v1.0.7 再加 `reasoning-header-toggle`：完成态的 Thought 标题头恢复显示，
并带可点击的展开/折叠菜单；默认展开，点一下收起，再点展开。

## 判断当前状态

```bash
bash <skill>/scripts/verify.sh
```

- 全部 `OK`（或 `proxy-8787` 显示 `N/A direct mode`）→ 直接告诉用户补丁在，不要做别的。
- `expand-default` / `keep-reason` / `reasoning-standalone` / `reasoning-content` /
  `reasoning-persist` / `reasoning-persist-v2` / `reasoning-header-toggle` 任一 `MISS`
  → 补丁丢失，通常是 Codex 升级导致，进入"重打"。
- `proxy-8787` MISS 且 `config.toml` 里写了 `8787` → 确认 `reasoning-bridge/server.mjs` 进程；
  直连模式显示 `N/A` 属正常。
- `version` 显示 `state=A now=B` → 明确告诉用户版本变了，需要重打。

## 重打补丁

**不要自己尝试 `sudo`。** 当前沙箱有 `no_new_privileges`，模型侧执行必然失败。
把下面这条命令原样交给用户，让他在系统终端执行：

```bash
sudo bash <skill>/scripts/install.sh
```

脚本行为：检测已打则跳过；定位失败则中止并提示 `diagnose`；写入前自动备份到
`/var/backups/codex-thinking/`，写完自校验，失败自动回滚；只保留最近 2 份备份。

执行完后让用户**完全退出 Codex 再打开**，并新开一轮对话验证（旧消息不会重绘）。

## 定位失败时

```bash
python3 <skill>/scripts/patch_engine.py diagnose
```

查看各锚点的 `count` 和所属文件。若 `expanded:"8.75rem"`、
`case"reasoning":case"commandExecution"` 或 `C.summary` 的 count 变成 0，说明新版前端结构变了，
需要人工在新 chunk 里重新定位，然后更新 `patch_engine.py` 顶部的锚点常量。
不要盲目放宽成模糊匹配后写入。

## 回滚

```bash
sudo bash <skill>/scripts/rollback.sh
```

默认取最近一份备份；也可 `rollback.sh --file /path/to.bak` 指定。

## 风险与边界

- 修改的是官方安装目录下的 `webview.asar`，属于非官方改动，Codex 升级会覆盖。
- 补丁只改前端渲染分支，不改变发给模型的数据，也不影响计费与安全策略。
- `reasoning-content` 读的是原始 `content`；若某模型只有 `summary`（如 OpenAI o 系），
  该模式下会显示为空，这类模型本就不适用本项目。
- `reasoning-persist` 会让每段思考一直保持展开，长任务下对话会变得很长，
  这是刻意的取舍（对齐 DeepSeek Harness 的常驻行为）。
- 若 Codex 启用了完整性校验/签名校验，补丁可能导致启动异常，此时立刻回滚。
