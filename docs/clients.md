# Tested MCP clients

`bmcp git` was run against each client below with a throwaway configuration (no change to any real client settings), asking it to read a small throwaway repository.

| Client | Version | How it was configured | Protocol revision negotiated | Result |
|---|---|---|---|---|
| Claude Code | 2.1.358 | `claude -p --strict-mcp-config --mcp-config cfg.json` | 2026-07-28 (`server/discover`, stateless) | connected, listed tools, answered a question from `git_log` |
| Codex | 0.147.0 | `-c mcp_servers.git.command=… -c mcp_servers.git.args=…` | 2025-06-18 (`initialize`) | connected, tool call returned correct data |
| opencode | 1.19.6 | `OPENCODE_CONFIG` + temp XDG dirs, `opencode mcp list` | 2025-11-25 (`initialize`) | connected, listed tools, and a model (via an OpenAI-compatible proxy) called `git_log` (separate `opencode run` invocation; proxy log shows `initialize`, `tools/list`, `tools/call`) and answered correctly (the key was passed in the environment, not written to the config) |
| MCP Inspector (CLI) | 2.20.0 | `--cli … --method tools/list` and `tools/call` | n/a | both worked |

The protocol revisions were read from a logging proxy between client and server. `tests/protocol.py` covers the three revisions (2025-06-18, 2025-11-25, 2026-07-28), version downgrade, the unsupported-version error, and malformed input without needing a client.
Versions change; this is what ran on 2026-12-24.

## `bmcp fetch`

Run on 2026-12-25 with throwaway configurations (no change to any real client settings): a small local page served on 127.0.0.1 holding a made-up word, `bmcp fetch --allow-address 127.0.0.1` (the tests' way to reach a local page; public pages need no flag), and the prompt "Use the fetch MCP tool to fetch URL and reply with only the secret word on that page". A logging wrapper recorded the JSON-RPC traffic.

| Client | Version | How it was configured | Protocol revision negotiated | Result |
|---|---|---|---|---|
| Claude Code | 2.1.358 | `claude -p --strict-mcp-config --mcp-config cfg.json --allowedTools mcp__fetch__fetch` | 2026-07-28 (`server/discover`) | one `tools/list`, one `tools/call`; answered with the word |
| Codex | 0.147.0 | `-c mcp_servers.fetch.command=… -c mcp_servers.fetch.args=…` | 2025-06-18 (`initialize`) | one `tools/call`; answered with the word |
| opencode | 1.19.6 | `OPENCODE_CONFIG` + temp XDG dirs; a model through an OpenAI-compatible proxy, key passed in the environment, not written to the config | 2025-11-25 (`initialize`) | tool `fetch_fetch` called; answered with the word |

The model behind Codex and opencode was the one served by a local proxy; Claude Code used its own. This shows that the three clients can start the server, list the tool and call it; it is not a test of page quality (see [fetch.md](fetch.md)).
