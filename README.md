# blood-mcp-servers

Tiny native [MCP](https://modelcontextprotocol.io) servers written in [Blood](https://github.com/anomalyco/blood), shipped as
one binary, `bmcp`. So far there is one server: **`bmcp git`, a read-only git server** (status, diffs, log, show, branches; no
add/commit/checkout/reset/merge). No Node or Python runtime, about 0.9 MB, about 1 ms to answer `tools/list`, a few MB per session.

**Status: pre-alpha.** `git` works. `fetch` and `filesystem` are planned, see [ADR 0001](docs/adr/0001-scope.md).
For the seven read-only tools it is a drop-in for the official `mcp-server-git` (tool names and arguments match; differences in
[docs/compat.md](docs/compat.md)); it is **not** a replacement for the official server's write tools.

## Quick start
From source (Blood v0.0.22 and clang; `scripts/install-blood.sh` installs the pinned, checksum-verified toolchain; `git` must be on PATH):
```sh
make                                              # builds build/bmcp
claude mcp add git -- "$PWD/build/bmcp" git        # or any MCP client config:
# { "command": "/path/to/bmcp", "args": ["git", "--repository", "/path/to/repo"] }
```
Prebuilt binaries (Linux x86-64, macOS arm64; no toolchain, `git` on PATH) are planned for the v0.1.0 release, with `.sha256` files. There is no release yet. Linux needs glibc 2.34 or newer; on macOS a browser-downloaded binary must be un-quarantined first. See [docs/install.md](docs/install.md).
For the read-only tools, switching from the official `mcp-server-git` is a `command`/`args` change (differences in [docs/compat.md](docs/compat.md)). Tested clients: [docs/clients.md](docs/clients.md).

## Benchmarks (git, direct launch; full table and caveats in [BENCHMARKS.md](BENCHMARKS.md))
| | bmcp git | mcp-server-git (direct) | cyanheads/git-mcp-server (direct) |
|---|---|---|---|
| Start to first `tools/list`, median (once per session) | 1.0 ms | 320.8 ms | 213.8 ms |
| Same, via launcher, package cached | n/a | `uvx` 339 ms | `npx` 600 ms |
| Cold cache incl. download (3 runs, not startup) | n/a | `uvx` 2245 ms | `npx` 1978 ms |
| RSS, one session (process tree) | 2.7 MB | 75.6 MB | 147.7 MB |
| RSS, one session via launcher | n/a | `uvx` 111.7 MB | `npx` 270.1 MB |
| 10 sessions: RSS / PSS / **USS** (sum) | 28 / 3 / **2.1 MB** | 752 / 551 / **531.1 MB** | 1499 / 1012 / **988.1 MB** |
| 10 sessions via launcher: USS (sum) | n/a | `uvx` 714 MB | `npx` 1716 MB |
| Install size (runtime not counted) | 0.93 MB | 38.91 MB | 15.94 MB |
| status / log / diff / show call, median ms | 2.6 / 2.3 / 2.3 / 2.4 | 2.9 / 4.5 / 2.1 / 5.0 | 4.0 / 3.2 / 7.5 / 4.6 |

`log` and `show` were about 2x faster than the official server in this run; the cause is unknown (status and diff are a tie, and call latency mostly measures git). See BENCHMARKS.md.

**Gap:** no git write tools (add, commit, checkout, reset, merge, create_branch) in v0.1.
Method, caveats and receipts: [BENCHMARKS.md](BENCHMARKS.md), [bench/receipts.json](bench/receipts.json).

## Security
Read [docs/security.md](docs/security.md), including the prompt-injection warning (repository contents are data) and the limits of `--repository`: it restricts which repositories can be named, it is **not** a sandbox against a hostile repository's own files; sandbox the process if the repositories are untrusted.

## Tests
CI runs everything below on Linux x86-64 and macOS arm64. `make test`: Blood unit tests (`blood test bmcp`), `tests/protocol.py` (MCP revisions 2025-06-18, 2025-11-25, 2026-07-28) and `tests/git_security.py` (hostile-repo, injection and allowed-repository suite; the execution and leak
fixtures carry a control showing that plain git really does run or read the thing, listed in the test output). `make parity` (needs `mcp-server-git` installed) runs `tests/parity_git.py`.

## License
MIT. Vendored Blood packages: see [vendor/README.md](vendor/README.md).
