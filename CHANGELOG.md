# Changelog

## 0.1.0 (not yet released)
First release: one binary, `bmcp`, with one server.

### Added
- `bmcp git`: a read-only git MCP server with seven tools (`git_status`, `git_diff_unstaged`, `git_diff_staged`, `git_diff`, `git_log`, `git_show`, `git_branch`). Tool names and arguments match the official `mcp-server-git` for these tools; differences are listed in docs/compat.md. No write tools (add, commit, checkout, reset, merge).
- MCP protocol revisions 2025-06-18, 2025-11-25 and 2026-07-28 (tests/protocol.py); tested with Claude Code, Codex, opencode and the MCP Inspector (docs/clients.md).
- `--repository PATH` (repeatable) restricts which repositories can be named. It is not a sandbox against a hostile repository's own files (docs/security.md).
- Hardening against untrusted repositories: scrubbed environment, repository config inspection, no hooks, filters, fsmonitor, external diff or textconv, programs resolved from absolute `PATH` entries only, revisions resolved to object ids before use, 1 MiB output cap and 30 s timeout per git process.
- Prebuilt binaries for Linux x86-64 (glibc 2.34 or newer) and macOS arm64 with `.sha256` files; CI on Ubuntu 22.04, Ubuntu 24.04 and macOS 15.
- Benchmarks against `mcp-server-git` and `@cyanheads/git-mcp-server` with receipts (BENCHMARKS.md, bench/receipts.json).

### Known limits
- macOS binaries are not notarised; a browser download must be un-quarantined (docs/install.md).
- Reftable repositories are not served on one macOS runner configuration, cause unknown (docs/known-issues.md).
- `--repository` is not a sandbox; the git `log`/`show` speed advantage is measured but unexplained.
