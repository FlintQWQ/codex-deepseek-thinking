# DeepSeek Thinking for Codex Desktop

Render DeepSeek raw reasoning as a persistent, expanded, collapsible **Thought block
inside the Codex desktop conversation stream** — not a sidebar, not a separate window.

> Unofficial. Not affiliated with OpenAI or DeepSeek. It patches `webview.asar` in the
> local installation; Codex updates overwrite it. Use at your own risk.

## Two modes

| Mode | Data layer | UI layer | Status |
|---|---|---|---|
| **Port mode** | `bridge/` copies `reasoning_text.*` into `reasoning_summary_*` | 3 base patches only; UI uses the native summary path | ✅ default |
| Direct mode | no proxy | 4 extra patches making the UI read `content` | ⚠️ experimental |

Codex renders thought blocks around `summary`: segmentation, finished-state header,
collapse menu and activity grouping all depend on it. When an upstream only emits
`reasoning_text`, injecting a matching `summary` is the minimal fix. Rewriting the UI
to read `content` instead collides with that logic and produces the classic symptoms:
a new segment replaces the previous one, the finished turn loses its Thought header,
and an expanded stream disappears. v1.0.4–v1.0.7 kept patching those symptoms;
v1.1.0 goes back to the root cause.

## Install

> **Easiest path:** drag the repo folder (or the extracted archive) into Codex and say
> "install it following AGENTS.md". The top half of `AGENTS.md` is an execution checklist
> for agents: preflight, patch, config rewrite, bridge lifecycle, verification, troubleshooting.


```bash
tar xzf deepseek-thinking-1.1.1.tar.gz
cd deepseek-thinking-1.1.1
bash install.sh

# UI patch (port mode): keeps 3 base patches, reverts the 4 direct-mode ones
sudo python3 ~/.codex/local-marketplace/plugins/deepseek-thinking/skills/deepseek-thinking/scripts/patch_engine.py summary
```

Point `~/.codex/config.toml` at the local bridge:

```toml
show_raw_agent_reasoning = true
hide_agent_reasoning = false

[model_providers.your_provider]
base_url = "http://127.0.0.1:8787/compatible-mode/v1"
wire_api = "responses"
```

### Bridge lifecycle (Linux)

```bash
bash scripts/install-launcher.sh
```

This copies the bridge to `~/.local/share/codex-thinking/`, generates a launcher that
starts the bridge and then `exec`s the real Codex (so the bridge becomes a direct child
of Codex), and installs a user-level `chatgpt.desktop` that points at the launcher.
A `setsid` watchdog stops the bridge once no `ChatGPT` process is left, so the port is
released when Codex quits. Uninstall with `scripts/install-launcher.sh --uninstall`.

Alternatively run the bridge in the foreground (`UPSTREAM_BASE=... node bridge/server.mjs`).

Fully quit and reopen Codex **from the menu**, start a **new** turn, then verify:

```bash
bash ~/.codex/local-marketplace/plugins/deepseek-thinking/skills/deepseek-thinking/scripts/verify.sh
```

Expected: `expand-default` / `keep-reason` / `reasoning-standalone` OK,
the four direct-mode patches OFF, `proxy-8787` OK.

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

The asar is replaced, so the patch is lost; re-run `patch_engine.py summary`. The script
is idempotent, backs up automatically, verifies after writing, and refuses to write when
anchors no longer match. The launcher survives updates.

## Rollback

```bash
sudo python3 .../scripts/patch_engine.py rollback
bash scripts/install-launcher.sh --uninstall
```

Tested on Codex 26.1123.101703 (Linux x64). MIT licensed.
