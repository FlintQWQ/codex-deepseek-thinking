# AGENTS.md

把 **Codex 桌面端**里的原始思考（raw reasoning）变成对话流中常驻 `Thought` 块的补丁工具。

本文件有两类读者，按场景看对应章节：

- **被用户叫来把本项目装到本机的 agent**（最常见）→ 读「一、安装」，按顺序执行，不要跳步
- **要修改本仓库代码的 agent** → 读「二、开发约束」

> 人类用户也可以直接照抄「一、安装」里的命令自己执行。

---

# 一、安装（agent 执行清单）

## 0. 场景确认（任一不满足就不要装）

| 条件 | 怎么确认 | 不满足时 |
|---|---|---|
| Codex **桌面端**，不是纯 CLI | 机器上存在 `webview.asar` | 告知用户本工具只支持桌面端 |
| 模型真的输出思考原文 | 上游发 `reasoning_text.*` 或 `reasoning_summary_*` | OpenAI o 系 / GPT-5 系只有加密摘要，不适用 |
| Python 3.10+ | `python3 --version` | 让用户先装 |
| Node 18+ | `node --version` | 端口模式必需，缺了思考块不会出现 |
| 已启动过一次 Codex | `~/.codex/` 存在 | 让用户先打开一次 Codex |

平台差异：

- **Linux**：全流程可用，含 bridge 生命周期托管（推荐路径）
- **macOS**：插件与补丁可用；bridge 需手动前台运行（见第 6 步）
- **Windows**：插件与补丁可用；打补丁前必须**完全退出 Codex**，并用**管理员 PowerShell**

## 1. 自检（只读，先看清再动手）

```bash
cd <仓库根目录>
python3 --version; node --version
python3 plugin/skills/deepseek-thinking/scripts/patch_engine.py diagnose
grep -n 'show_raw_agent_reasoning\|hide_agent_reasoning\|base_url\|wire_api' ~/.codex/config.toml
```

`diagnose` 正常输出类似：

```
asar: /usr/lib/chatgpt/resources/webview.asar
version: 26.1123.101703
size: 370636827  data_offset: 3891212  files: 14532
原始锚点 (count=0 且 verify 为 OK, 说明补丁已生效):
  expanded   count=0
  useState   count=0
  keep       count=0
  standalone count=0
```

判定：

- 打印出 asar 路径 → 继续
- 一个 asar 都找不到 → 停手，让用户确认装的是 Codex 桌面版
- `count=1` = 补丁未打；`count=0` = 已生效。`summary` 是幂等的，重复执行安全

## 2. 记下上游地址（最容易错的一步）

读 `~/.codex/config.toml` 里用户实际在用的 provider：

```toml
[model_providers.deepseek]
base_url = "https://api.deepseek.com/v1"
wire_api = "responses"
```

- `wire_api` 必须是 `responses`。若是 `chat`，本仓库不适用
  （Chat Completions 需要额外转换层，未内置）
- 从 `base_url` 中取出 **scheme + host**（去掉路径），记为 `UPSTREAM`，
  例如 `https://api.deepseek.com`
- 路径部分（`/v1`、`/compatible-mode/v1`）在下一步原样保留

## 3. 安装插件（不要 sudo）

```bash
bash install.sh
```

会复制插件到 `~/.codex/local-marketplace/plugins/deepseek-thinking/`、
注册本地 marketplace、尝试 `codex plugin add deepseek-thinking@local`。

> 不要 `sudo bash install.sh`：会把文件写进 root 家目录，用户看不到。

Windows 用：

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

## 4. 打界面补丁（需要 root / 管理员）

Linux / macOS：

```bash
sudo python3 ~/.codex/local-marketplace/plugins/deepseek-thinking/skills/deepseek-thinking/scripts/patch_engine.py summary
```

Windows（管理员 PowerShell，且 Codex 已完全退出）：

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Patch
```

要点：

- 全部是**等长字节替换**，不改 asar 内部偏移
- 写入前自动备份到 `/var/backups/codex-thinking/`（Windows: `%LOCALAPPDATA%\codex-thinking\backups`）
- 写完自校验，失败自动回滚
- 需要 sudo 密码时，把这条命令交给用户在自己的终端执行，**不要索取密码**
- 报「锚点找不到」就停手：跑 `diagnose`，把输出和报错原文给用户。
  **不要**放宽匹配、**不要**手改 asar

## 5. 改 config.toml（两处）

先备份：

```bash
cp ~/.codex/config.toml ~/.codex/config.toml.bak.$(date +%s)
```

顶层加两行：

```toml
show_raw_agent_reasoning = true
hide_agent_reasoning = false
```

provider 的 `base_url` 改指向本机 bridge，**路径一个字都不改**：

```toml
[model_providers.deepseek]
base_url = "http://127.0.0.1:8787/v1"   # 只把 https://api.deepseek.com 换成 http://127.0.0.1:8787
wire_api = "responses"
```

即：`https://api.deepseek.com/v1` → `http://127.0.0.1:8787/v1`；
`https://dashscope.aliyuncs.com/compatible-mode/v1` → `http://127.0.0.1:8787/compatible-mode/v1`。

## 6. 托管 bridge

Linux（推荐，随 Codex 启停）：

```bash
UPSTREAM_BASE=<第 2 步记的 scheme+host> bash scripts/install-launcher.sh
```

例：

```bash
UPSTREAM_BASE=https://api.deepseek.com bash scripts/install-launcher.sh
```

- `UPSTREAM_BASE` **只填 scheme + host，绝对不要带路径**。
  bridge 用 `UPSTREAM + req.url` 拼接，带路径会拼出重复前缀
- 脚本写用户级 `~/.local/share/applications/chatgpt.desktop`，不改系统文件
- 效果：从菜单启动 Codex → bridge 跟着起来；Codex 全退出 → 8787 释放
- 安装前若 config 里已改成 127.0.0.1，脚本会从旧启动器或日志里回推上游；
  推不出来就显式传 `UPSTREAM_BASE`

macOS / Windows 或不想要启动器托管时，手动前台跑：

```bash
UPSTREAM_BASE=https://api.deepseek.com node bridge/server.mjs
```

## 7. 验证

```bash
bash ~/.codex/local-marketplace/plugins/deepseek-thinking/skills/deepseek-thinking/scripts/verify.sh
ss -ltn | grep 8787
```

期望输出（端口模式）：

```
  expand-default           OK
  keep-reason              OK
  reasoning-standalone     OK
  reasoning-content        OFF  ported mode: 已撤销
  reasoning-persist        OFF  ported mode: 已撤销
  reasoning-persist-v2     OFF  ported mode: 已撤销
  reasoning-header-toggle  OFF  ported mode: 已撤销
  version                  OK   state=26.1123.101703 now=26.1123.101703
  config                   OK
  proxy-8787               OK
```

- 前三项必须 `OK`，四项直连补丁必须 `OFF`（端口模式下的正常状态）
- `proxy-8787` 不是 `OK`：看 `~/.local/share/codex-thinking/bridge.log`

## 8. 必须交给用户的两件事

1. **完全退出** Codex（进程全退，不是关窗口），再从**应用菜单**重新打开
   —— 只有走菜单才会经过启动器，bridge 才会跟着起来
2. 新开一轮对话，问一个需要推理的问题（**旧会话不会重绘**）

看到默认展开的 `Thought` 块、回答结束后仍在、可折叠 = 安装成功。

## 9. 升级后失效 / 回滚 / 卸载

Codex 每次升级会整体替换 `webview.asar`，补丁必然失效：

```bash
bash ~/.codex/local-marketplace/plugins/deepseek-thinking/skills/deepseek-thinking/scripts/verify.sh
sudo python3 ~/.codex/local-marketplace/plugins/deepseek-thinking/skills/deepseek-thinking/scripts/patch_engine.py summary
```

回滚界面补丁：

```bash
sudo python3 ~/.codex/local-marketplace/plugins/deepseek-thinking/skills/deepseek-thinking/scripts/patch_engine.py rollback
```

移除 bridge 托管：`bash scripts/install-launcher.sh --uninstall`
完整卸载：`bash uninstall.sh`

## 10. 常见故障

| 现象 | 原因 | 处理 |
|---|---|---|
| 完全没有 `Thought` | 8787 没起，或 config 没指向 8787 | `ss -ltn \| grep 8787`，再跑 `install-launcher.sh` |
| 思考只闪一下/一行就被刷掉 | bridge 没生效，UI 拿到的是原生空 summary | 查 `bridge.log` 是否在转发；确认 config `base_url` 已改 8787 |
| 思考块默认折叠 | `expand-default` 没打上 | 重跑 `summary` 后重启 Codex |
| 新一段思考顶掉上一段 | 打了旧版直连补丁 | 重跑 `summary`（会自动撤销 4 项直连补丁） |
| `summary` 报锚点找不到 | Codex 版本变了 | 停手，贴 `diagnose` + 报错给用户 |
| 升级 Codex 后全没了 | asar 被覆盖 | 重跑 `summary` |
| 打开 Codex 后 8787 立刻没了 | 没走菜单启动 | 从应用菜单启动，别用命令行直接起 `chatgpt` |

## 11. 严禁

- 不要 `sudo bash install.sh`（会写进 root 家目录）
- 不要手改 `webview.asar`；不要放宽补丁匹配；不要自己拼字节替换
- 不要碰用户会话数据（`~/.codex/sessions`），不要读 `auth.json`
- 不要往仓库写 token、密钥、上游私有地址
- 不要把 `UPSTREAM_BASE` 写成带路径的 URL

---

# 二、开发约束

## 项目结构

```
plugin/                                   # Codex 插件（skill + 补丁引擎）
plugin/.codex-plugin/plugin.json          # 版本号唯一来源
plugin/skills/deepseek-thinking/          # SKILL.md + scripts/
bridge/                                   # Node 代理, 无第三方依赖
bridge/launch-codex.sh.in                 # 启动器模板（随 Codex 启停）
scripts/bootstrap.py                      # 跨平台安装入口
scripts/install-launcher.sh               # 生命周期托管（Linux）
scripts/build.sh                          # 打包
dist/                                     # 产物，已提交以便直接下载
```

`patch_engine.py` 只有四个命令：`summary` / `verify` / `rollback` / `diagnose`。
`summary` = 撤销 4 项废弃直连补丁 + 确保 3 项基础补丁（`expand-default` /
`keep-reason` / `reasoning-standalone`）在位，幂等。

## 硬性约束

- **只做等长替换**。`webview.asar` 靠 offset 定位，长度一变整包报废。
  新增补丁前先断言 `len(old) == len(new)`。
- **不要放宽成模糊匹配**。锚点找不到就 `Fail`，让用户跑 `diagnose`。
  宁可拒绝写入，也不能猜。
- **不要依赖固定偏移**。一律走 `read_asar_header()` + `file_table()` 定位，
  再在文件范围内搜索。
- **写入前必须备份，写入后必须自校验**，失败自动回滚。
- **不要碰用户数据**：不改 `~/.codex/sessions`、不读 `auth.json`、不记录密钥。

## 改补丁的正确流程

1. 准备一份**原始** `webview.asar`（用户首次安装前脚本会自动备份）。
2. 只读测试定位，不写文件：
   ```bash
   CODEX_WEBVIEW_ASAR=/path/to/orig.asar \
     python3 plugin/skills/deepseek-thinking/scripts/patch_engine.py diagnose
   ```
   每个锚点 `count` 都应为 1（`diagnose` 只覆盖 3 项基础补丁的原始锚点；
   已打补丁的 asar 上 count=0 是正常的）。
3. 在副本上跑 `summary`，再和已生效的 asar 比对 SHA-256：
   ```bash
   cp orig.asar /tmp/t.asar
   CODEX_THINKING_STATE=/tmp/st CODEX_THINKING_BACKUP=/tmp/bk \
     python3 plugin/skills/deepseek-thinking/scripts/patch_engine.py summary --asar /tmp/t.asar
   sha256sum /tmp/t.asar /usr/lib/chatgpt/resources/webview.asar
   ```
4. 全量回归：`verify` + 幂等（连续跑两次 `summary`）、回滚可用。

## 为什么是「端口模式唯一」

v1.0.4–v1.0.7 试过直连（额外 4 项补丁让 UI 直接读 `reasoning.content`）。
Codex 的思考块本来就是围绕 `summary` 设计的一等公民：分段、完成态标题头、
折叠菜单、活动组归类、role 判定全都基于它。改 UI 去读 `content` 会和这些逻辑
互相打架，症状是新一段顶掉上一段、完成后没有 `Thought` 头、点开的流又消失。

v1.1.0 回到根因：**数据层由 bridge 把 `reasoning_text.*` 复制成
`reasoning_summary_*`，UI 走原生 summary 渲染**。不要再把直连加回来。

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

注意：本仓库是 **SHA-256 对象格式**（GitHub 新仓库默认）。不要用旧版 Git
重建仓库，也不要把 SHA-1 仓库直接推上来。

## 提交前检查

```bash
python3 -m py_compile plugin/skills/deepseek-thinking/scripts/patch_engine.py scripts/*.py
bash -n install.sh uninstall.sh plugin/skills/deepseek-thinking/scripts/*.sh scripts/*.sh
python3 -c "import json;json.load(open('plugin/.codex-plugin/plugin.json'))"
```

CI（`.github/workflows/ci.yml`）跑同样的检查。

## 禁止

- 提交任何 `.bak`、`webview.asar`、密钥、token、用户上游地址
- 在公开文档里写「官方支持」或暗示与 OpenAI / DeepSeek 有关联
- 用 `--force` 推送 `main`
