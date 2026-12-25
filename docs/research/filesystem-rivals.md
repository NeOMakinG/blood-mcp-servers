# Filesystem server: who would install it? (2026-12-25)

Question asked first: Claude Code, Codex and opencode all have their own file tools, so who would add a filesystem MCP server, and is a native one already as light as ours would be? Measured on the machine that ran the other benchmarks (Linux x86-64), direct launch, 15 interleaved runs, medians, start to first `tools/list` and idle private memory (USS).

| Server | Runtime | Stars | Last push | Downloads | Binary | Start to `tools/list` | Idle USS | Tools |
|---|---|---|---|---|---|---|---|---|
| `@modelcontextprotocol/server-filesystem` (official) | Node | 93k (monorepo) | 2026-12-21 | npm 1.26M last week | n/a (Node runtime) | about 87 ms, 71 MB RSS (ADR 0001 baseline, Node 22, installed not `npx`) | | |
| `rust-mcp-stack/rust-mcp-filesystem` 0.5.1 | Rust, native | 194 | 2026-12-23 | crates.io 847 total (213 recent); release assets 124 (Linux x86-64) | 10.2 MB | **1.6 ms** | **1.4 MB** | 24 |
| `mark3labs/mcp-filesystem-server` 0.11.1 | Go, native | 699 | 2025-11-24 | release assets 1,388 (Linux x86-64) | 5.1 MB | **1.1 ms** | **1.6 MB** | 14 |
| `bmcp git` (ours, for scale) | Blood, native | | | | 1.1 MB (at the time; 1.19 MB in the release artifact) | 0.4-1.4 ms | 1.2 MB | 7 |

Search for other native servers (GitHub, `filesystem mcp server`, Go and Rust, by stars) found only small ones (octofs, mcpfs, fastfind: 13-25 stars).

Receipt: `bench/filesystem/perf.py` and `bench/filesystem/results/rivals-2026-12-25.txt` (the official server's figure is the ADR 0001 baseline, a different harness: RSS, not USS).

## Conclusion: no-go
ADR 0001 set the rule before measuring: "Build it only if we beat them on something. Otherwise it ships for one-binary convenience and we claim no win over them." The two native rivals start in about a millisecond and idle at about 1.5 MB. A Blood filesystem server would, by projection from `bmcp git` (not built, not measured), tie them on speed and memory. It could win only on binary size (about 1 MB against 5-10 MB), which does not matter on a disk. No start-up or idle-memory advantage is shown.

This changes the ADR: the "ships for one-binary convenience" branch is **not taken**. The project owner asked for the question "who would install it?" first, and said a native rival that is already as light means report and don't build. Who would install it: people on clients without built-in file tools (Claude Desktop, Cursor, VS Code, Zed) and sandboxed setups that want strict allowed roots. Those people can already pick the Rust or Go server, which are as light as ours. The official Node server costs about 87 ms and 71 MB, but that is a cost the Node users already pay for other servers, and it is not enough to justify a third native option.

Limits: one machine, one run under load, no latency comparison on real file operations, no check of the rivals' security model. If a future user wants the strict-roots model from the same binary, this can be revisited.
