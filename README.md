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
- 思考正文与回答交替出现在消息流里；
- 多段思考各自独立保留，回答完成后仍有可点击的 `Thought` 标题头。

## 工作方式

`bridge/` 把 `reasoning_text.*` 复制成 `reasoning_summary_*`，UI 走原生 summary 渲染；
界面层只保留 3 项基础补丁。这是目前唯一支持的模式。

v1.0.4–v1.0.7 曾提供"直连模式"（不需要代理，额外 4 项补丁让 UI 直接读 `content`）。
v1.1.0 已删除它的安装路径，`summary` 只负责把旧直连补丁撤销干净。

**为什么不用直连。** Codex 的思考块本来就是围绕 `summary` 设计的一等公民：
分段、完成态标题头、折叠菜单、活动组归类、role 判定全都基于它。上游只发
`reasoning_text` 时，让 bridge 补一份 `summary` 是最小适配；反过来改 UI 去读
`content`，会和这些逻辑互相打架，典型症状就是"新一段思考顶掉上一段""回答完成后
没有 Thought 头""点开的思考流又消失"。v1.0.4–v1.0.7 的直连补丁链一直在修这些
症状，v1.1.0 回到根因：**不改 UI 的渲染路径，只补数据层缺的那一类事件。**

端口模式下保留的 3 项界面补丁：

- `expand-default`：思考块默认展开、不限高；
- `keep-reason`：思考不被当成普通"活动"吞掉；
- `reasoning-standalone`：思考作为独立区块渲染。

直连专用的 4 项（`reasoning-content` / `persist` / `persist-v2` / `header-toggle`）
在端口模式下会被 `summary` 命令自动撤销。

## 前提

- Codex 桌面端（当前在 **Linux x64 / Codex 26.1123.101703** 上完整验证）；
- `python3`（脚本用标准库，无第三方依赖）；端口模式另需 `node` 18+；
- 上游是 **Responses 协议**，并会发 `response.reasoning_text.*`（或 `reasoning_summary_*`）；
- 仅对**会输出思考原文**的模型有效：DeepSeek、Qwen（thinking 模式）等已验证；
  Chat Completions 端点需要额外适配器。OpenAI o 系 / GPT-5 系只给加密摘要，不适用。

## 安装

> **最省事的方式**：把仓库目录（或解压后的包）拖进 Codex，对它说
> 「按 AGENTS.md 装好」。`AGENTS.md` 顶部就是一份给 agent 的执行清单，
> 自检、打补丁、改 config、托管 bridge、验证、故障排查都在里面。


### 1. 装插件（不需要 root）

```bash
tar xzf deepseek-thinking-1.1.1.tar.gz
cd deepseek-thinking-1.1.1
bash install.sh
```

脚本会：复制插件到 `~/.codex/local-marketplace/plugins/`、合并 marketplace 清单、
执行 `codex plugin add deepseek-thinking@local`，最后打印下一步命令。

### 2. 打界面补丁（需要 sudo，端口模式）

```bash
sudo python3 ~/.codex/local-marketplace/plugins/deepseek-thinking/skills/deepseek-thinking/scripts/patch_engine.py summary
```

`summary` 会：撤销 4 项直连专用补丁、确保 3 项基础补丁在位、写入前自动备份到
`/var/backups/codex-thinking/`、写完自校验，失败自动回滚。全部等长字节替换，不改
asar 内部偏移。

### 3. 配置：指向本机 bridge

`~/.codex/config.toml`：

```toml
show_raw_agent_reasoning = true
hide_agent_reasoning = false

[model_providers.your_provider]
base_url = "http://127.0.0.1:8787/compatible-mode/v1"
wire_api = "responses"
```

`8787` 只监听 `127.0.0.1`，不对外暴露；bridge 不落盘请求内容，也不记录密钥。

### 4. 让 bridge 随 Codex 启停（Linux）

```bash
bash scripts/install-launcher.sh
# 或指定上游（config 里 base_url 已改成 8787 时也可自动从旧安装/日志推断）
UPSTREAM_BASE=https://你的上游 bash scripts/install-launcher.sh
```

脚本做三件事：

1. 复制 bridge 到 `~/.local/share/codex-thinking/`；
2. 生成 `~/.local/share/codex-thinking/launch-codex.sh`：端口空闲就拉起 bridge，再
   `exec` 真正的 Codex —— bridge 因此成为 **Codex 的直接子进程**；
3. 写一个用户级 `~/.local/share/applications/chatgpt.desktop` 覆盖系统入口，`Exec`
   指向这个包装脚本（系统文件不动）。

此外包装脚本会挂一个 `setsid` 守护：所有 `ChatGPT` 进程退出后补一刀停掉 bridge。
所以效果是 **开 Codex 就有 8787，关 Codex 就释放端口**；Codex 内部自动重启时进程
不断，bridge 不会被误杀。

卸载：

```bash
bash scripts/install-launcher.sh --uninstall
```

> 不想用菜单启动托管，也可以手动前台起：`UPSTREAM_BASE=... node bridge/server.mjs`。

### 5. 重启并验证

完全退出 Codex，**从菜单重新打开**（这样才会走启动器），新开一轮对话：

```bash
bash ~/.codex/local-marketplace/plugins/deepseek-thinking/skills/deepseek-thinking/scripts/verify.sh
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
# 再重打（端口模式）
sudo python3 .../scripts/patch_engine.py summary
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
基本都是直连模式在作祟：`content` 不是 UI 的一等公民，多段会互相顶掉。回到端口模式
（`patch_engine.py summary` + `config.toml` 指向 8787）即可，这几项 UI 补丁会被
自动撤销，渲染回到原生 summary 路径。

**完全看不到思考块？**
按顺序查：`verify.sh` 前四项是否 OK → `config.toml` 是否指向 8787 且 `proxy-8787`
为 OK → 是否新开了对话（旧消息不会重绘）→ `~/.local/share/codex-thinking/bridge.log`
有没有 `listening on`。

**只有摘要没有原文？**
端口模式显示的就是上游 `reasoning_text` 的原文（bridge 只是把它复制成 summary
事件），不存在"只剩摘要"的问题。若内容很短，检查上游是否本身只发了摘要。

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
├── bridge/                     # SSE 改写代理（端口模式核心）
│   ├── server.mjs
│   ├── launch-codex.sh.in      # 启动器模板（随 Codex 启停）
│   └── config.example.toml
└── scripts/
    ├── install-launcher.sh     # 安装生命周期托管
    └── merge_marketplace.py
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
