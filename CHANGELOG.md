# Changelog

## 0.1.0 (not yet released)
First release: one binary, `bmcp`, with two servers.

### Added
- `bmcp fetch`: tool `fetch` (`url`, `max_length`, `start_index`, `raw`, `timeout_ms`) with the official server's arguments and character paging and an independent robots.txt reader (differences listed in docs/fetch.md); system `curl` transport behind a strict URL parser, a public-address policy, address pinning and manually checked redirects; own HTML-to-Markdown converter; a message for some pages that need JavaScript (a heuristic: pages with almost no text and scripts, and a note on big pages with almost no visible text); GitHub-style code views kept as code blocks without line numbers. Benchmarks: round 1 no-go under its rules, round 2 pass, both published (docs/fetch.md, docs/research/fetch-benchmark-rules.md). Needs `curl` on the system.
- `bmcp git`: a read-only git MCP server with seven tools (`git_status`, `git_diff_unstaged`, `git_diff_staged`, `git_diff`, `git_log`, `git_show`, `git_branch`). Tool names and arguments match the official `mcp-server-git` for these tools; differences are listed in docs/compat.md. No write tools (add, commit, checkout, reset, merge).
- MCP protocol revisions 2025-06-18, 2025-11-25 and 2026-07-28 (tests/protocol.py); tested with Claude Code, Codex, opencode and the MCP Inspector (docs/clients.md).
- `--repository PATH` (repeatable) restricts which repositories can be named. It is not a sandbox against a hostile repository's own files (docs/security.md).
- Hardening against untrusted repositories: scrubbed environment, repository config inspection, no hooks, filters, fsmonitor, external diff or textconv, programs resolved from absolute `PATH` entries only, `git_diff` targets resolved to object ids and other revisions validated and passed after `--end-of-options`, 1 MiB output cap and 30 s timeout per git process.
- Prebuilt binaries for Linux x86-64 (glibc 2.34 or newer) and macOS arm64 with `.sha256` files; CI on Ubuntu 22.04, Ubuntu 24.04 and macOS 15.
- Benchmarks against `mcp-server-git` and `@cyanheads/git-mcp-server` with receipts (BENCHMARKS.md, bench/receipts.json).

### Known limits
- No write tools and no `git_remote` or `git_diff_summary`; `git_diff_unstaged` may refresh git's index cache (no content changes).
- User and system git config is ignored (LFS and other required filters are not applied).
- Under `--repository` repositories with initialised submodules or nested repositories, shared clones (alternates), `include` config, symlinks in the git dir, and reftable (on every platform) are refused.
- Worst-case calls can take minutes (docs/security.md).
- macOS binaries are not notarised; a browser download must be un-quarantined (docs/install.md).
- Reftable repositories are not served on one macOS runner configuration, cause unknown (docs/known-issues.md).
- `--repository` is not a sandbox; the git `log`/`show` speed advantage is measured but unexplained.
