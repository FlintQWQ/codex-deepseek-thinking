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

## 为什么需要三层

| 层 | 做什么 | 是否需要 |
|---|---|---|
| 数据层 `reasoning-bridge` | 把上游的 `reasoning_text.*` 事件复制成 `reasoning_summary_*` | 上游只发 reasoning_text 时需要 |
| 配置层 `config.toml` | `show_raw_agent_reasoning = true`，让 Codex 保存原始思考 | 必需 |
| 界面层 `webview` 补丁 | 让 reasoning 作为独立项渲染、默认展开、完成后保留 | 必需 |

只做前两层的话，数据确实进了 Codex，但界面只会闪一下或者干脆不显示——这是很多人
卡住的地方。

## 前提

- Codex 桌面端（当前仅在 **Linux x64 / Codex 26.1123.101703** 上完整验证）；
- `python3`（脚本用标准库，无第三方依赖）；
- 你的模型上游满足以下之一：
  - 直接返回 `response.reasoning_summary_*` 事件；或
  - 返回 `response.reasoning_text_*` 事件，此时配合 `bridge/` 使用。
- 仅对**会输出思考原文**的模型有效：DeepSeek、Qwen（thinking 模式）等经 Responses 兼容网关接入的模型已验证；
  Chat Completions 端点需要额外适配器。OpenAI o 系 / GPT-5 系只给加密摘要，不适用。

## 安装

### 1. 装插件（不需要 root）

```bash
tar xzf deepseek-thinking-1.0.3.tar.gz
cd deepseek-thinking-1.0.3
bash install.sh
```

脚本会：复制插件到 `~/.codex/local-marketplace/plugins/`、合并 marketplace 清单、
执行 `codex plugin add deepseek-thinking@local`，最后打印下一步命令。

### 2. 打界面补丁（需要 sudo）

```bash
sudo python3 ~/.codex/local-marketplace/plugins/deepseek-thinking/skills/deepseek-thinking/scripts/patch_engine.py install
```

写入前自动备份到 `/var/backups/codex-thinking/`，写完自校验，失败自动回滚。

### 3. 配置数据层

若你的上游已经发 `reasoning_summary_*`，跳过这步，只改 `~/.codex/config.toml`：

```toml
show_raw_agent_reasoning = true
hide_agent_reasoning = false
```

若上游只发 `reasoning_text_*`，启动代理并把 `base_url` 指过去，
详见 [bridge/README.md](bridge/README.md)。

### 4. 重启并验证

完全退出 Codex 再打开，**新开一轮对话**（旧消息不会重绘），然后：

```bash
bash ~/.codex/local-marketplace/plugins/deepseek-thinking/skills/deepseek-thinking/scripts/verify.sh
```

期望输出：

```
  expand-default        OK
  keep-reason           OK
  reasoning-standalone  OK
  version               OK   state=26.1123.101703 now=26.1123.101703
  config                OK
  proxy-8787            OK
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

**完全看不到思考块？**
按顺序查：`verify.sh` 三项是否 OK → `config.toml` 两行是否在 → 8787 是否在监听 →
是否新开了对话。旧消息不会重绘。

**只有摘要没有原文？**
上游只发了 summary。需要 `bridge/` 把 `reasoning_text.*` 复制成 summary 事件。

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
