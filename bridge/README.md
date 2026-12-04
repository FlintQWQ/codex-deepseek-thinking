# reasoning-bridge

Codex 桌面端只把 `reasoning_summary_*` 这类事件渲染成思考块；很多兼容上游（包括部分
DeepSeek 网关）只发 `response.reasoning_text.delta`。这个代理做一件事：

> 原样转发 SSE，同时把 `reasoning_text.*` 复制成一份 `reasoning_summary_*`。

不改上游、不改包体，只在本机 `127.0.0.1:8787` 上做流式改写。

## 启动

推荐用启动器，让 bridge 随 Codex 启停（从仓库根目录执行）：

```bash
bash scripts/install-launcher.sh
# 或指定上游
UPSTREAM_BASE=https://your-upstream.example.com bash scripts/install-launcher.sh
```

手动前台启动（调试用）：

```bash
UPSTREAM_BASE=https://your-upstream.example.com PORT=8787 node server.mjs
```

> UI 补丁请用 `patch_engine.py summary`。旧版的直连模式 `install` 已在 v1.1.0
> 移除，`summary` 会顺带撤销残留的 4 项直连补丁。

要求上游：

- 使用 **Responses API**（`/v1/responses` 风格）；
- 思考内容以 `response.reasoning_text.delta` 事件流式返回。

## 验证

```bash
curl -s http://127.0.0.1:8787/v1/models -H "Authorization: Bearer $DEEPSEEK_API_KEY" | head
```

然后确保 `~/.codex/config.toml` 里 `base_url` 指向 `http://127.0.0.1:8787/v1`，
并设置 `show_raw_agent_reasoning = true`。

代理只监听 127.0.0.1，不对外暴露；它不保存请求内容，也不记录密钥。
