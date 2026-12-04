# 兼容性说明

> 最后更新：2026-12 · 适用于 deepseek-thinking v1.0.7

这个项目能不能用，**不取决于模型叫什么名字，而取决于三件事同时成立**：

```
能显示 = 模型真的输出思考文本  ×  中间层能把它变成 reasoning item  ×  UI 补丁生效
```

第三项已经由本项目解决，且与模型无关。真正的变量是前两项。

---

## 零、一句话结论

只要满足下面任意一条，这个项目**理论上就能显示**你的思考流：

1. 上游是 **Responses 协议**，并发出 `response.reasoning_summary_text.*`
   （原生支持，只改 config）；
2. 上游是 **Responses 协议**，只发 `response.reasoning_text.*`
   （v1.0.4 起**直连即可**，界面直接读原始 content；旧版才需要 `bridge/`）；
3. 上游是别的协议，但你能在中间加一层**把思考原文翻译成 Responses reasoning 事件**的适配器
   （协议无关，见第五节路线图）。

反过来，只要模型**从不返回思考原文**（加密、只给摘要、服务端不落盘），
换什么插件都没用——这不是渲染问题，是数据不存在。

---

## 一、先看协议，再看模型

Codex 桌面端的对话流只认一种东西：线程里的 `reasoning` item。谁能把它造出来，谁就能显示。

| # | 上游返回形式 | 能否显示 | 需要什么 |
|---|---|---|---|
| 1 | Responses API + `response.reasoning_summary_*` | ✅ 直接可用 | config 两行 |
| 2 | Responses API + `response.reasoning_text_*` | ✅ 可用 | 本项目 `bridge/` |
| 3 | Chat Completions + `reasoning_content` | ⚠️ 需适配 | 需要 chat→responses 转换层（未内置） |
| 4 | Anthropic Messages + `thinking` blocks | ⚠️ 需适配 | 需要 Anthropic→Responses 转换层（未内置） |
| 5 | Google generateContent + `thought` parts | ⚠️ 需适配 | 需要 Gemini→Responses 转换层（未内置） |
| 6 | 只有最终答案 / 思考被加密 | ❌ 不可用 | 没有可显示的原文 |

一句话：**协议决定可行性，模型只决定"有没有思考可显示"。**

---

## 二、模型矩阵

下表的"模型侧"指该模型是否会产出思考文本；"接入"指通过什么协议能进 Codex。
各家 API 会变，最终以你的网关实际返回为准。

### 2.1 Responses 协议（开箱可用）

| 模型 / 系列 | 模型侧思考 | 接入方式 | 状态 |
|---|---|---|---|
| DeepSeek V3.x / V4 / R1（Responses 兼容网关） | ✅ | `wire_api = "responses"` | ✅ 已验证 |
| Qwen3 / Qwen3.8 / Qwen4（Responses 兼容网关） | ✅ | `wire_api = "responses"` | ✅ 已验证同类链路 |
| 任意聚合网关转成 Responses 事件 | 取决于底层模型 | `wire_api = "responses"` | ✅ 可用 |

这类网关通常会发 `response.reasoning_text.delta`，由 `bridge/` 复制成
`reasoning_summary_*`，Codex 即可渲染。

### 2.2 Chat Completions 协议（需要适配器）

大多数国产模型的原生 OpenAI 兼容端点属于这一类：思考放在 `delta.reasoning_content`。

| 模型 / 系列 | 思考字段 | 状态 |
|---|---|---|
| DeepSeek 官方 API（`deepseek-reasoner` 等） | `reasoning_content` | ⚠️ 需要 chat 适配器 |
| Qwen / 通义千问（`enable_thinking`） | `reasoning_content` | ⚠️ 需要 chat 适配器 |
| GLM-4.5 / 4.6 | `reasoning_content` | ⚠️ 需要 chat 适配器 |
| Kimi K2 Thinking | `reasoning_content` | ⚠️ 需要 chat 适配器 |
| MiniMax M2 | `reasoning_details`（因网关而异） | ⚠️ 需要 chat 适配器 |

这类端点**不能**直接靠本项目现有的 bridge 解决：`reasoning_content` 是 Chat Completions
的字段，而 Codex 走的是 Responses 事件流，两者不是"字段名不同"，是两套协议。
需要一层真正的转换：

```
Codex ──/responses 请求──▶ 适配器 ──/chat/completions──▶ 上游
                              │
        delta.reasoning_content ──▶ response.reasoning_summary_text.delta
        delta.content           ──▶ response.output_text.delta
        结束                     ──▶ response.completed
```

同时还要按模型注入思考开关（`enable_thinking`、`thinking.type`、`reasoning.effort` 等）。
这部分尚未实现，见"路线图"。

### 2.3 只给摘要或加密思考（不可见原文）

| 模型 / 系列 | 情况 | 能显示什么 |
|---|---|---|
| OpenAI o 系列 / GPT-5 系 | reasoning 以加密形式返回，只暴露 summary | 只能显示 summary，拿不到原文 |
| 任何"思考不落盘"的托管模型 | 服务端不返回思考文本 | 无法显示 |

这不是补丁的问题——数据根本没到客户端。


### 2.4 本地推理 / 自建网关（理论兼容，取决于是否转发思考）

自己跑模型时，"模型会不会思考"和"网关会不会把思考转出来"是两件事：

| 运行方式 | 思考来源 | 要让它进 Codex |
|---|---|---|
| vLLM / SGLang（`--reasoning-parser`） | 解析出 `reasoning_content` | Chat 适配器，或改用 Responses 前端 |
| llama.cpp / Ollama（`think` / `thinking` 字段） | 模型模板里的思考段 | Chat 适配器 |
| LM Studio / OpenRouter 等聚合器 | 视后端与端点而定 | 选 Responses 端点，或加适配器 |
| 任何 OpenAI 兼容反代 | 视反代是否透传思考字段 | 先用第四节方法抓一次 SSE |

开源侧理论上可用：DeepSeek-R1 及其蒸馏版、QwQ / Qwen3 系列（thinking 模式）、
GLM-4.5 / 4.6、Kimi K2 Thinking、MiniMax M2、Magistral 等**只要运行时能吐出思考原文**的模型。
它们大多走 Chat Completions，所以需要 2.2 的适配器；把适配器做出来后，模型侧无需任何改动。

### 2.5 为什么同一个模型，别人能显示、你不能

常见差异不在模型，而在网关：

| 差异点 | 后果 |
|---|---|
| 网关把 `reasoning_content` 丢掉，只转发 `content` | 客户端拿不到思考 |
| 网关把思考转成 Responses 的 `reasoning_text` 而非 `summary` | 需要 `bridge/` |
| 网关只在非流式响应里给思考 | 流式界面看不到 |
| 网关默认关闭思考（`enable_thinking=false`） | 请求里要显式打开 |
| 模型是"混合思考"，默认不思考 | 需要 `reasoning.effort` 或模板开关 |

所以排查顺序永远是：**先抓上游 SSE，再怀疑本项目。**

---

## 三、原理：一条思考是怎么显示出来的

### 3.1 数据层

Codex 从上游收到的 SSE 大致是：

```
response.output_item.added        { item: { type: "reasoning", id: "rs_..." } }
response.reasoning_text.delta     { item_id: "rs_...", delta: "用户想要..." }
response.reasoning_text.done      { item_id: "rs_...", text: "..." }
response.output_item.done         { item: { type: "reasoning", summary: [] } }
response.completed
```

Codex 后端会把 `reasoning_text.*` 解析进 reasoning item 的 `content`，并通过
`item/reasoning/textDelta` 通知把增量推给前端。问题出在**前端组件默认只渲染
`summary`**：很多网关只发 `reasoning_text_*`，`summary` 为空，于是数据进了会话，
界面却是空的。

两条解法：

- **v1.0.4 起（推荐）**：`reasoning-content` 补丁让前端直接读 `content`，
  不再依赖 `summary`，因此**不需要任何中间层**；
- 旧版/特殊客户端：`bridge/server.mjs` 把 `reasoning_text.*` 复制一份成
  `reasoning_summary_*`，并在 `output_item.done` / `response.completed` 里补上 `summary`。

### 3.2 存储层

`show_raw_agent_reasoning = true` 让 Codex 把原始 `content` 也写进 rollout；
否则只有 `summary`，或者两者都为空。这是为什么很多人"数据层确认有 reasoning item，
但 content 是 null"。

### 3.3 渲染层（八个补丁）

即使 reasoning item 存在，前端还有几道关：

| 补丁 | 位置 | 作用 |
|---|---|---|
| `useState(!0)` | 思考块组件 | 默认展开 |
| `expanded:"none"` | 思考块组件 | 展开后不限高 |
| `keep-reason` | 活动组组装 `NQNw.c` | 已完成 turn 的 reasoning 不被折叠删除 |
| `reasoning-standalone` | 活动组组装 `NQNw.c` | reasoning 作为独立项返回，而不是 `return null` 被丢弃 |
| `reasoning-content` | reasoning 活动项组装 | 用 `content` 代替 `summary` 作为正文，直连即可显示 |
| `reasoning-persist` | 思考块组件 + 活动组 | 每段思考常驻展开：不再把正文压成一行标题，活动组默认不自动折叠 |
| `reasoning-persist-v2` | role 判定 + 活动组 + 流式渲染 | 回合结束后 reasoning 仍归为 `keep`；忽略历史 turn 的默认折叠；流式阶段直接用原始 `content` |
| `reasoning-header-toggle` | 思考块 header | 完成态保留可点击的 Thought 标题头，默认展开、点击可折叠 |

前两个是"看得舒服"，中间三个是"看得见"，最后三个 `reasoning-persist` / `reasoning-persist-v2` /
`reasoning-header-toggle` 是"留得住"——分别保证单段展开、多段与回合结束后不消失、
以及完成态仍有可点击的折叠菜单。缺了 `reasoning-standalone`，独立渲染器
根本收不到数据；缺了 `reasoning-content`，只有发 summary 的上游能显示，
只发 reasoning_text 的上游仍需 `bridge/`。

### 3.4 为什么旧消息不重绘

补丁改的是渲染逻辑，已经渲染过的历史消息不会重新走一遍组装流程。
验证时必须**新开一轮对话**。

---

## 四、怎么判断一个新模型能不能用（5 分钟）

### 第 1 步：看 `wire_api`

```toml
[model_providers.your_provider]
wire_api = "responses"   # 只有这一类能直接接
```

### 第 2 步：直接看上游的 SSE

```bash
curl -N https://your-gateway/v1/responses \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model":"your-model","stream":true,"input":"1+1","reasoning":{"effort":"high"}}' \
  | grep -E 'reasoning|output_text'
```

对照结果：

| 看到什么 | 结论 |
|---|---|
| `response.reasoning_summary_text.delta` | ✅ 直接可用，不需要 bridge |
| `response.reasoning_text.delta` | ✅ 加 bridge 可用 |
| 只有 `response.output_text.delta` | ❌ 该模型/网关没暴露思考 |
| 连接报错 / 404 | 该端点不是 Responses 协议 |

### 第 3 步：确认 Codex 侧

```bash
bash ~/.codex/local-marketplace/plugins/deepseek-thinking/skills/deepseek-thinking/scripts/verify.sh
```

八项全 OK，再新开一轮对话看效果。

### 第 4 步：看会话存档

```bash
grep -c '"type":"reasoning"' ~/.codex/sessions/**/*.jsonl | tail -1
```

有 item 但界面没有 → 是渲染层问题；没有 item → 是数据层问题。

---

## 五、路线图

| 能力 | 状态 |
|---|---|
| Responses + reasoning_text → summary | ✅ v1.0.0 |
| 幂等安装 / 备份 / 回滚 | ✅ v1.0.0 |
| 跨平台路径与安装入口 | ✅ v1.0.2（Windows 待实机验证） |
| 兼容性文档与判定流程 | ✅ v1.0.3 |
| 直连模式（无端口，读原始 content） | ✅ v1.0.4 |
| Chat Completions `reasoning_content` 适配 | 🚧 计划中 |
| Anthropic `thinking` blocks 适配 | 🚧 计划中 |
| Gemini `thought` parts 适配 | 🚧 计划中 |

如果你接的是 Chat Completions 端点，可以先不用这个项目，或者等适配器；
也可以自己按 3.1 的事件对应关系写一层转换，欢迎 PR。
