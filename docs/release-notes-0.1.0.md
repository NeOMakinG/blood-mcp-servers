# bmcp 0.1.0

A single native binary with two MCP servers: a read-only git server (`bmcp git`) and a web page fetch server (`bmcp fetch`).

Compared with the official `mcp-server-git` (direct launch, medians; BENCHMARKS.md has the method and caveats): a session starts in about 1.2 ms instead of about 340 ms, and ten concurrent sessions use about 2 MB of private memory in total instead of about 530 MB. Status and unstaged-diff calls take about the same time (`git_diff` and `git_diff_staged` were not measured).

`bmcp fetch` keeps more of a page than the official `mcp-server-fetch` on 38 test pages (recall 0.95 against 0.84; the first of two benchmark rounds was a no-go under its rules and is published, see docs/fetch.md), starts in about 1.2 ms instead of 400 ms and idles at 1.2 MB instead of 82 MB. It uses the system `curl` (7.81 or newer) behind an address policy; it runs no JavaScript, and two test pages were much worse than the official server's output (a German news page, and a GitHub file page that was fixed later; docs/fetch.md).

What the git server is not: it has no write tools (add, commit, checkout, reset, merge) and no `git_remote` or `git_diff_summary`, and `--repository` restricts which repositories can be named but is not a sandbox against a hostile repository's own files.

Downloads: `bmcp-v0.1.0-linux-x86_64.tar.gz` (glibc 2.34 or newer, AVX2 CPU) and `bmcp-v0.1.0-macos-arm64.tar.gz` (macOS 15 or newer), each with a `.sha256` file. On macOS, a browser download needs `xattr -d com.apple.quarantine` (docs/install.md). Verified clients (git: Claude Code, Codex, opencode, MCP Inspector; fetch: Claude Code, Codex, opencode; manual runs recorded in docs/clients.md, not automated).

Known limits: CHANGELOG.md, docs/compat.md, docs/security.md, docs/known-issues.md.
