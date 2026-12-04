# DeepSeek Thinking for Codex Desktop

在 **Codex 桌面端对话流里**，把 DeepSeek 的原始思考（raw reasoning）显示成一个
默认展开、完成后仍然保留、可折叠的 Thought 块。

不是侧栏、不是外挂窗口、不是转发到别的软件——就在回答之间，和 DeepSeek Harness 的
体验一致。

> 非官方项目，与 OpenAI / DeepSeek 均无关联。它会修改本地安装目录中的
> `webview.asar`，属于非官方改动，Codex 升级后会被覆盖，请自行评估风险。

---

## 效果

- 思考块**默认展开**，不再需要每次点开；
- 展开后**不限高**，长思考不会被截成一条；
- 一轮回答结束后**不会被折叠删除**，历史里随时回看；
- 思考正文与回答交替出现在消息流里。

## 为什么需要补丁

| 层 | 做什么 | 是否需要 |
|---|---|---|
| 界面层 `webview` 补丁（8 项） | reasoning 独立渲染、**直接读原始 `content`**、默认展开、完成后保留 | 必需 |
| 配置层 `config.toml` | `show_raw_agent_reasoning = true`，让 Codex 保存原始思考 | 必需 |
| 数据层 `reasoning-bridge` | 把 `reasoning_text.*` 复制成 `reasoning_summary_*` | **可选**，仅作兼容后备 |

从 **v1.0.4** 起，界面补丁直接消费 `item/reasoning/textDelta` 累积的原始 `content`
（`reasoning-content` 补丁），所以**不用本地代理、不用开任何端口，直连上游即可**。
`bridge/` 只留给"客户端不转发 textDelta"的特殊情况。

**v1.0.5** 增加 `reasoning-persist` 补丁：每一段思考都作为独立区块常驻展开，
不再在新的一段开始时把上一段收成一行标题；活动组也不再随最终回答自动折叠。

**v1.0.6** 增加 `reasoning-persist-v2`：reasoning 在回合结束后始终归为 `keep`，
不会被塞进可折叠的 disclosure 区；同时忽略历史 turn 的默认折叠状态，并让流式阶段
直接显示原始 `content`。这修复了“第二/第三段出现后前几段消失”和“回答完成后
展开的思考流消失”。

**v1.0.7** 增加 `reasoning-header-toggle`：把完成态的 Thought 标题头恢复回来，
它带一个可点击的展开/折叠菜单。默认仍然展开，点一下可以收起，再点展开。流式阶段
保持常驻展开。

## 前提

- Codex 桌面端（当前在 **Linux x64 / Codex 26.1123.101703** 上完整验证）；
- `python3`（脚本用标准库，无第三方依赖）；
- 上游是 **Responses 协议**，并会发 `response.reasoning_text.*`（或 `reasoning_summary_*`）；
- 仅对**会输出思考原文**的模型有效：DeepSeek、Qwen（thinking 模式）等已验证；
  Chat Completions 端点需要额外适配器。OpenAI o 系 / GPT-5 系只给加密摘要，不适用。

## 安装

### 1. 装插件（不需要 root）

```bash
tar xzf deepseek-thinking-1.0.7.tar.gz
cd deepseek-thinking-1.0.7
bash install.sh
```

脚本会：复制插件到 `~/.codex/local-marketplace/plugins/`、合并 marketplace 清单、
执行 `codex plugin add deepseek-thinking@local`，最后打印下一步命令。

### 2. 打界面补丁（需要 sudo）

```bash
sudo python3 ~/.codex/local-marketplace/plugins/deepseek-thinking/skills/deepseek-thinking/scripts/patch_engine.py install
```

写入前自动备份到 `/var/backups/codex-thinking/`，写完自校验，失败自动回滚。
八项补丁都是**等长字节替换**，不改变 asar 内部偏移。

### 3. 配置（直连，推荐）

`~/.codex/config.toml`：

```toml
show_raw_agent_reasoning = true
hide_agent_reasoning = false

[model_providers.your_provider]
base_url = "https://你的上游/compatible-mode/v1"
wire_api = "responses"
```

**不需要 `127.0.0.1:8787`，也不需要开机自启任何服务。**

### 3b. 代理模式（可选，兼容后备）

只有当直连后思考仍不显示（说明该客户端没有转发 `item/reasoning/textDelta`）时，
才需要 `bridge/`：

```toml
base_url = "http://127.0.0.1:8787/compatible-mode/v1"
```

启动方式见 [bridge/README.md](bridge/README.md)。

### 4. 重启并验证

完全退出 Codex 再打开，**新开一轮对话**（旧消息不会重绘），然后：

```bash
bash ~/.codex/local-marketplace/plugins/deepseek-thinking/skills/deepseek-thinking/scripts/verify.sh
```

期望输出（直连模式）：

```
  expand-default        OK
  keep-reason           OK
  reasoning-standalone  OK
  reasoning-content     OK
  version               OK   state=26.1123.101703 now=26.1123.101703
  config                OK
  proxy-8787            N/A  direct mode
```

## 兼容性

**能不能用，不取决于模型名字，而取决于三件事：模型真的输出思考文本 × 中间层能把它变成
`reasoning` item × UI 补丁生效。** 第三项由本项目解决且与模型无关，变量在前两项。
完整说明（协议对照、模型矩阵、自测方法）见 [docs/compatibility.md](docs/compatibility.md)。

按上游返回形式判断最快：

| 上游返回 | 能否显示 | 需要什么 |
|---|---|---|
| Responses + `reasoning_summary_*` | ✅ 直接可用 | 只改 config 两行 |
| Responses + `reasoning_text_*` | ✅ 可用 | 本项目 `bridge/` |
| Chat Completions + `reasoning_content` | ⚠️ 需适配 | chat→responses 转换层（未内置） |
| Anthropic `thinking` blocks | ⚠️ 需适配 | Anthropic→Responses 转换层（未内置） |
| Gemini `thought` parts | ⚠️ 需适配 | Gemini→Responses 转换层（未内置） |
| 只有答案 / 思考被加密 | ❌ 不可用 | 没有原文可显示 |

已验证可用：**DeepSeek V3.x / V4 / R1、Qwen3 / 3.8 / 4** 等经 Responses 兼容网关接入的模型。
OpenAI o 系 / GPT-5 系只暴露加密 summary，拿不到原文，不属于本项目的目标场景。

## Codex 升级之后

升级会整体替换 `webview.asar`，**补丁必然失效**，需要重打一次：

```bash
# 先看状态
bash .../scripts/verify.sh
# 再重打
sudo python3 .../scripts/patch_engine.py install
```

脚本是幂等的：已经打过就跳过；版本变了会明确提示；前端结构改到锚点都找不到时会
**中止而不是乱改**，用 `diagnose` 可以看到每个锚点的命中情况。

## 回滚 / 卸载

```bash
# 还原界面（取最近一份备份）
sudo python3 .../scripts/patch_engine.py rollback

# 移除插件
bash uninstall.sh
```

备份默认保留最近 2 份，位于 `/var/backups/codex-thinking/`。

## Windows（实验性，未实机验证）

数据层和配置层在 Windows 上完全可用；界面补丁理论上同样有效，但需要满足三个条件：

1. Windows 版 Codex 的 `resources\webview.asar` 结构与本项目锚点一致；
2. 打补丁前 **Codex 必须完全退出**（Windows 会锁住 asar 句柄）；
3. Windows 包没有启用 Electron 的 asar integrity 校验（若启用，改写会导致启动失败）。

安装步骤：

```powershell
# 1) 装插件（普通 PowerShell 即可）
powershell -ExecutionPolicy Bypass -File .\install.ps1

# 2) 完全退出 Codex，然后用「管理员」PowerShell 打补丁
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Patch

# 3) 验证
python "$env:USERPROFILE\.codex\local-marketplace\plugins\deepseek-thinking\skills\deepseek-thinking\scripts\patch_engine.py" verify
```

需要 Python 3.10+（脚本只用标准库）。若第 2 步报 `sharing violation`，说明 Codex 进程没退干净，
在任务管理器里结束所有 `ChatGPT` / `Codex` 进程后重试。

## 常见问题

**思考块一闪就没了？**
`keep-reason` 或 `reasoning-standalone` 没打上，跑 `verify.sh` 看哪项 MISS。

**新起一段思考，上一段就变成一行 / 消失？**
`reasoning-persist` / `reasoning-persist-v2` 没打上。v1.0.6 的第七项补丁修复
“完成后的折叠”和“多段互相刷新”；v1.0.7 的第八项 `reasoning-header-toggle`
恢复完成态可点击的 Thought 菜单。`verify.sh` 里有对应的两行。

**完全看不到思考块？**
按顺序查：`verify.sh` 前四项是否 OK → `config.toml` 两行是否在 →
是否新开了对话（旧消息不会重绘）→ 直连仍不行时才检查 8787 代理。

**只有摘要没有原文？**
v1.0.4 起界面直接读 `content`，正常情况下显示的就是原文。若仍只有摘要，
说明该 Codex 版本没有转发 `item/reasoning/textDelta`，此时再用 `bridge/` 兜底。

**升级后 Codex 打不开 / 白屏？**
立刻回滚：`sudo python3 .../patch_engine.py rollback`。如果仍异常，用安装目录下的
原始备份覆盖 `webview.asar`。

**会不会影响账号或计费？**
补丁只改前端渲染分支，不改变发给模型的数据，也不影响计费。但它修改了官方安装文件，
属于非官方行为，请自行判断。

## 目录结构

```
.
├── install.sh                  # 插件安装
├── uninstall.sh
├── plugin/                     # Codex 插件本体
│   ├── .codex-plugin/plugin.json
│   └── skills/deepseek-thinking/
│       ├── SKILL.md
│       └── scripts/patch_engine.py
├── docs/compatibility.md       # 兼容性说明（协议 / 模型矩阵 / 自测）
├── bridge/                     # 可选的 SSE 改写代理
│   ├── server.mjs
│   ├── config.example.toml
│   └── codex-thinking-bridge.service
└── scripts/merge_marketplace.py
```

## Codex 版本兼容性

| Codex 版本 | 平台 | 状态 |
|---|---|---|
| 26.1123.101703 | Linux x64 | ✅ 已验证 |
| 其他版本 | Linux / macOS / Windows | ⚠️ 脚本会探测路径，但未验证 |
| 26.x | Windows | 🧪 已提供 PowerShell 入口，待实机验证 |

补丁使用**等长字节替换**，不改变 asar 内部偏移。定位基于语义锚点而非固定偏移，
所以小版本升级通常能自动适配；大改版需要更新
`skills/deepseek-thinking/scripts/patch_engine.py` 顶部的锚点常量。

## License

MIT。见 [LICENSE](LICENSE)。
