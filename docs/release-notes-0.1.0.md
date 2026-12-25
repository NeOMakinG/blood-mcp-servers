# bmcp 0.1.0

A single native binary with a read-only git MCP server (`bmcp git`).

Compared with the official `mcp-server-git` (direct launch, medians; BENCHMARKS.md has the method and caveats): a session starts in about 1.4 ms instead of about 325 ms, and ten concurrent sessions use about 2 MB of private memory in total instead of about 530 MB. Status and unstaged-diff calls take about the same time (`git_diff` and `git_diff_staged` were not measured).

What it is not: it has no write tools (add, commit, checkout, reset, merge) and no `git_remote` or `git_diff_summary`, and `--repository` restricts which repositories can be named but is not a sandbox against a hostile repository's own files.

Downloads: `bmcp-v0.1.0-linux-x86_64.tar.gz` (glibc 2.34 or newer) and `bmcp-v0.1.0-macos-arm64.tar.gz`, each with a `.sha256` file. On macOS, a browser download needs `xattr -d com.apple.quarantine` (docs/install.md). Verified clients: Claude Code, Codex, opencode, MCP Inspector (docs/clients.md).

Known limits: CHANGELOG.md, docs/compat.md, docs/security.md, docs/known-issues.md.
