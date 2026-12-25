# ADR 0001: Scope, differentiation and benchmarks

Status: accepted (2026-12-24, interest gate passed: go)

## Context

Most MCP servers are Node or Python processes that every agent session starts again. Blood
compiles to a single native binary. `pkg/mcp` (MCP revisions 2025-06-18, 2025-11-25 and 2026-07-28, stdio
transport) exists only on Blood's `dev` branch: **the v0.0.22 release tag does not contain it** (it does contain
`pkg/jsonrpc`). We therefore vendor `pkg/mcp` at one pinned dev commit (see `vendor/README.md`) and build with the
v0.0.22 compiler.

## Step 0 evidence (measured 2026-12-24)

| Incumbent | Signal |
|---|---|
| `modelcontextprotocol/servers` (reference servers, TypeScript and Python) | 93k stars, pushed 2026-12-21. Maintained: `filesystem`, `git`, `fetch`, `memory`, `time`, `sequentialthinking`, `everything`. The `sqlite` server is no longer in the repo. |
| `@modelcontextprotocol/server-filesystem` (npm) | 1.26M downloads/week |
| `@modelcontextprotocol/server-memory` (npm) | 203k/week |
| `mcp-server-fetch` (PyPI) | 205k/week |
| `mcp-server-git` (PyPI) | 121k/week |
| `mcp-server-sqlite` (PyPI) | 9k/week (legacy) |
| `github/github-mcp-server` (Go, native) | 35k stars. GitHub API only, not a filesystem/git/fetch competitor. |
| `rust-mcp-stack/rust-mcp-filesystem` (Rust, native) | 194 stars, active. **Real competitor on weight for filesystem.** |
| `mark3labs/mcp-filesystem-server` (Go, native) | 699 stars, last push 2025-11. **Real competitor on weight for filesystem.** |
| Native git or fetch servers | None found with meaningful adoption. The git and fetch servers people run are Python (`uvx`). |

Baseline on the Linux x86-64 dev box (Node 22, official filesystem server installed, not `npx`): about 87 ms from process
start to the first `tools/list` answer, 71 MB RSS, 34 MB of `node_modules` (runtime not counted).

**Built-in tools.** Claude Code, Codex and opencode ship their own file, search and git tools, so
people who only use those harnesses do not need these servers. The weekly downloads come from
clients without built-ins (Claude Desktop, Cursor, VS Code, Zed, and so on) and from sandboxed or
multi-agent setups that want strict allowed roots. We say so in the README and make no claim for
users of the built-ins.

**Demand caveat.** Weekly downloads are inflated by `npx` and `uvx` launches (each session may
re-download or re-resolve) and by CI. Who actually runs these servers is **unverified** until we
have direct evidence; the numbers show interest, not active users.

## Decision

**Go.** The demand is large, the incumbents we can replace are Node and Python, and the native
alternatives are few (the original finding; for fetch see the addendum at the end). Differentiation is startup, memory per session and
install size, each to be proven (or refuted) by measurement against the official server **and** the
best native alternative.

### In scope (order revised by the project owner after the evidence above)

1. `git`: read-only tools first (`status`, `log`, `diff`, `show`), no hooks or repo config executed.
   Early value benchmark against `mcp-server-git` launched directly from an installed environment.
   If either side spawns the `git` binary, its time and memory count for both.
2. `fetch`: web page to markdown, with SSRF protection.
3. `filesystem`: strict allowed roots, official tool names. **Measure first** `rust-mcp-filesystem`
   and the Go `mark3labs/mcp-filesystem-server` with the same harness (startup, RSS, size, latency).
   Build it only if we beat them on something. Otherwise it ships for one-binary convenience and we
   claim no win over them.
   **Update 2026-12-25: measured, not built.** Both rivals start in about 1 ms and idle at about 1.5 MB, so
   no start-up or idle-memory advantage is shown (a server was not built and operation latency was not
   measured; ours would be smaller on disk). See `docs/research/filesystem-rivals.md`.
4. Stretch: `memory` or `sqlite` (read-only by default).

### Git write tools: not in v0.1 (decision)

The official server also has `git_add`, `git_commit`, `git_reset`, `git_create_branch`, `git_checkout` and
`git_merge`. v0.1 does **not** implement them. This is a real gap against the official server and is stated next
to the benchmark table in the README. Reasons: each write tool adds argument-injection and hook-execution
surface (commit, checkout and merge run hooks by default), and read access is what the security model of this
release is built around. If demand shows, v0.2 may add them behind an explicit `--allow-write` flag, off by
default, with `--no-verify`-style hook suppression and their own security tests.

### Non-goals

- Code index and repo map (`blood-code-index`) and untrusted code execution (`blood-sandbox`) belong
  to other workers.
- `jq`-style query, and the stretch servers if time runs out.
- A C ABI library: skipped unless a user asks. Nobody embeds an MCP server tool set through a C ABI today.
- Replacing agent built-ins. Windows. Registry publishing.

### Surface: one multi-server binary, `bmcp`

`bmcp git`, `bmcp fetch` (and `bmcp fs <roots...>`, not built: see the 2026-12-25 update below). Reasons: one artifact to download and sign, shared
protocol and security code, one release and CI. Cost: a few more KB per server, which the size
benchmark reports. If the measured size or startup penalty over a single-purpose build is
significant, we add per-server build targets (`bmcp-fs`) from the same code.

## Benchmarks that prove value (receipts in `bench/receipts.json`, method in `BENCHMARKS.md`)

Same machine, same inputs, same client harness, tools interleaved, repeated runs, medians with spread.

1. Time from process start to the first `tools/list` answer (direct launch of an installed
   package; `npx`/`uvx` cold download never counted as startup, measured separately).
2. RSS per session, and with 10 sessions open.
3. Install size (runtime counted separately and said so).
4. Tool-call latency (`read_text_file`, `list_directory`, `search_files`, git `status`/`log`).

Stop rule: if no axis shows a measurable win, stop and report.

## Compatibility and security

Revisions 2025-06-18, 2025-11-25 and 2026-07-28 are negotiated by `pkg/mcp`. We test with real
clients and the MCP Inspector using throwaway configs. Every deviation from the official tool
names or arguments is listed in `docs/compat.md`. Each server has its own security test suite
(`docs/security.md`). Fetched pages and file contents are data, and the prompt-injection risk is
documented for users.

## Addendum: fetch rivals (2026-12-24)
Searches were run on GitHub, npm, PyPI and crates.io; the full table, the search terms and the caveats are in [docs/research/fetch-rivals.md](../research/fetch-rivals.md).
Summary: the official `mcp-server-fetch` (205k/week on PyPI) has SSRF checks and robots.txt; `zcaceres/fetch-mcp` (6.9k/week on npm) checks redirects; `jae-jae/fetcher-mcp` (2.4k/week) renders JavaScript but documents that it does not re-check resolved addresses or redirects; the native servers found are two Go projects with 2-3 stars and three Rust projects (one with 209 stars whose fetch behaviour I did not verify); none was verified to combine SSRF checks, robots.txt and Markdown output.
Claude Code has a built-in fetch tool, so the likely users are Codex, opencode, Cursor, Zed and Cline users and headless or container agents. **Update 2026-12-25: built.** The Markdown-quality benchmark passed on its second round (docs/research/fetch-benchmark-rules.md) and the server shipped. Original text: the decision to build `fetch` waited for a Markdown-quality comparison with `mcp-server-fetch` on about 30 varied pages, under the rule in [docs/research/fetch-benchmark-rules.md](../research/fetch-benchmark-rules.md) (fixed before the converter). If ours fails the rule it is not built; a reduced fetch would be a separate decision.
