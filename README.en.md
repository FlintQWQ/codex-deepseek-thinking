# DeepSeek Thinking for Codex Desktop

Render DeepSeek raw reasoning as a persistent, expanded, collapsible **Thought block
inside the Codex desktop conversation stream** — not a sidebar, not a separate window.

> Unofficial. Not affiliated with OpenAI or DeepSeek. It patches `webview.asar` in the
> local installation; Codex updates overwrite it. Use at your own risk.

## Install

```bash
tar xzf deepseek-thinking-1.0.7.tar.gz
cd deepseek-thinking-1.0.7
bash install.sh
sudo python3 ~/.codex/local-marketplace/plugins/deepseek-thinking/skills/deepseek-thinking/scripts/patch_engine.py install
```

Then set in `~/.codex/config.toml`:

```toml
show_raw_agent_reasoning = true
hide_agent_reasoning = false
```

Since v1.0.7 the finished Thought keeps a clickable expand/collapse header (`reasoning-header-toggle`), still expanded by default. Since v1.0.6 reasoning is always classified as `keep`, so earlier segments and the finished turn survive (`reasoning-persist-v2`). Since v1.0.5 every reasoning segment stays expanded and persistent (`reasoning-persist`). Since v1.0.4 the UI patch reads the raw `content` directly, so **no local proxy or
open port is needed** — point `base_url` straight at your upstream. The `bridge/`
is kept only as a fallback for clients that do not forward `item/reasoning/textDelta`.

Fully quit and reopen Codex, start a **new** turn, then verify:

```bash
bash ~/.codex/local-marketplace/plugins/deepseek-thinking/skills/deepseek-thinking/scripts/verify.sh
```

## Compatibility

What matters is the wire format, not the model name:

| Upstream shape | Works | Requirement |
|---|---|---|
| Responses + `reasoning_summary_*` | Yes | config only |
| Responses + `reasoning_text_*` | Yes | bundled `bridge/` |
| Chat Completions + `reasoning_content` | Adapter needed | chat→responses translation |
| Anthropic `thinking` / Gemini `thought` | Adapter needed | protocol translation |
| Encrypted / summary-only reasoning | No | no raw text available |

Verified: DeepSeek V3.x/V4/R1 and Qwen3/3.8/4 through Responses-compatible gateways.
See [docs/compatibility.md](docs/compatibility.md) (Chinese) for the full matrix,
the rendering pipeline, and a 5-minute self-test.

## After a Codex update

The patch is lost; re-run `patch_engine.py install`. It is idempotent, backs up
automatically, verifies after writing, and refuses to write if anchors no longer match.

## Rollback

```bash
sudo python3 .../scripts/patch_engine.py rollback
```

Tested on Codex 26.1123.101703 (Linux x64). MIT licensed.
