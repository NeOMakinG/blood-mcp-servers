# blood-mcp-servers

Tiny native [MCP](https://modelcontextprotocol.io) servers written in [Blood](https://github.com/anomalyco/blood), shipped as
one binary, `bmcp`. So far there is one server: **`bmcp git`, a read-only git server** (status, diffs, log, show, branches; no
add/commit/checkout/reset/merge; some calls, like an unstaged diff, may refresh git's index cache, see docs/compat.md). No Node or Python runtime, about 0.9 MB, about 1.4 ms to answer `tools/list`, a few MB per session.

**Status: pre-alpha.** `git` works. `fetch` is under consideration (it is built only if it passes a quality benchmark) and `filesystem` is planned, see [ADR 0001](docs/adr/0001-scope.md).
It has the same tool names and arguments as the official `mcp-server-git` for these seven tools, with listed differences ([docs/compat.md](docs/compat.md)). It is **not** a full drop-in: it lacks the official write tools and also `git_remote` and `git_diff_summary`, and with `--repository` it refuses some repositories (initialised submodules, shared clones, `include` config).

## Quick start
From source (Blood v0.0.22 and Clang 16 or newer; `scripts/install-blood.sh` installs the pinned, checksum-verified toolchain; `git` must be on PATH, and `--repository` also needs `realpath` and `find`):
```sh
make                                              # builds build/bmcp
claude mcp add git -- "$PWD/build/bmcp" git        # or any MCP client config:
# { "command": "/path/to/bmcp", "args": ["git", "--repository", "/path/to/repo"] }
```
Prebuilt binaries (Linux x86-64, macOS arm64; no toolchain, `git` on PATH) are planned for the v0.1.0 release, with `.sha256` files. There is no release yet. Linux needs glibc 2.34 or newer; on macOS a browser-downloaded binary must be un-quarantined first. See [docs/install.md](docs/install.md).
For the read-only tools, switching from the official `mcp-server-git` is a `command`/`args` change (differences in [docs/compat.md](docs/compat.md)). Tested clients: [docs/clients.md](docs/clients.md).

In practice: compared with the official `mcp-server-git`, a session starts about 0.3 s sooner and uses about 50 MB less memory per session (direct launch; USS, average over 10 concurrent sessions); status and unstaged-diff calls take about the same time (within 0.4 ms in our runs; `git_diff` and `git_diff_staged` were not measured).

## Benchmarks (git, direct launch; full table and caveats in [BENCHMARKS.md](BENCHMARKS.md))
| | bmcp git | mcp-server-git (direct) | cyanheads/git-mcp-server (direct) |
|---|---|---|---|
| Start to first `tools/list`, median (once per session) | 1.4 ms | 325.5 ms | 217.5 ms |
| Same, via launcher, package cached | n/a | `uvx` 343 ms | `npx` 792 ms |
| Cold cache incl. download (3 runs, not startup) | n/a | `uvx` 1992 ms | `npx` 1338 ms |
| RSS, one session (process tree) | 2.7 MB | 74.0 MB | 148.3 MB |
| RSS, one session via launcher | n/a | `uvx` 112.0 MB | `npx` 271.5 MB |
| 10 sessions: RSS / PSS / **USS** (sum) | 28 / 3 / **2.1 MB** | 738 / 549 / **531.0 MB** | 1511 / 1028 / **988.8 MB** |
| 10 sessions via launcher: USS (sum) | n/a | `uvx` 714 MB | `npx` 1693 MB |
| Install size (runtime not counted) | 0.94 MB | 38.91 MB | 15.94 MB |
| status / log / unstaged diff / show call, median ms | 2.6 / 2.7 / 2.6 / 2.7 | 3.0 / 5.0 / 2.3 / 5.3 | 4.0 / 3.5 / 7.7 / 4.6 |

Status and unstaged-diff calls are a tie with the official server (`git_diff` was not measured; the Node server's diff is slower; call latency mostly measures git). `log` and `show` were about 2x faster than the official server in this run; the cause is unknown. See BENCHMARKS.md.

**Gap:** no git write tools (add, commit, checkout, reset, merge, create_branch) and no `git_remote` or `git_diff_summary` in v0.1.
Method, caveats and receipts: [BENCHMARKS.md](BENCHMARKS.md), [bench/receipts.json](bench/receipts.json).

## Security
Read [docs/security.md](docs/security.md), including the prompt-injection warning (repository contents are data) and the limits of `--repository`: it restricts which repositories can be named, it is **not** a sandbox against a hostile repository's own files; sandbox the process if the repositories are untrusted.

## Tests
CI runs everything below on Linux x86-64 and macOS arm64. `make test`: Blood unit tests (`blood test bmcp`), `tests/protocol.py` (MCP revisions 2025-06-18, 2025-11-25, 2026-07-28) and `tests/git_security.py` (hostile-repo, injection and allowed-repository suite; the execution and leak
fixtures carry a control showing that plain git really does run or read the thing, listed in the test output). `make parity` (needs `mcp-server-git` installed) runs `tests/parity_git.py`.

## License
MIT. Vendored Blood packages: see [vendor/README.md](vendor/README.md).
