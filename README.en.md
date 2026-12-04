# DeepSeek Thinking for Codex Desktop

Render DeepSeek raw reasoning as a persistent, expanded, collapsible **Thought block
inside the Codex desktop conversation stream** — not a sidebar, not a separate window.

> Unofficial. Not affiliated with OpenAI or DeepSeek. It patches `webview.asar` in the
> local installation; Codex updates overwrite it. Use at your own risk.

## Install

```bash
tar xzf deepseek-thinking-1.0.2.tar.gz
cd deepseek-thinking-1.0.2
bash install.sh
sudo python3 ~/.codex/local-marketplace/plugins/deepseek-thinking/skills/deepseek-thinking/scripts/patch_engine.py install
```

Then set in `~/.codex/config.toml`:

```toml
show_raw_agent_reasoning = true
hide_agent_reasoning = false
```

If your upstream only emits `response.reasoning_text.*`, run the SSE bridge in
`bridge/` and point `base_url` at `http://127.0.0.1:8787/v1`.

Fully quit and reopen Codex, start a **new** turn, then verify:

```bash
bash ~/.codex/local-marketplace/plugins/deepseek-thinking/skills/deepseek-thinking/scripts/verify.sh
```

## After a Codex update

The patch is lost; re-run `patch_engine.py install`. It is idempotent, backs up
automatically, verifies after writing, and refuses to write if anchors no longer match.

## Rollback

```bash
sudo python3 .../scripts/patch_engine.py rollback
```

Tested on Codex 26.1123.101703 (Linux x64). MIT licensed.
