# blood-mcp-servers

Tiny native [MCP](https://modelcontextprotocol.io) servers written in [Blood](https://github.com/anomalyco/blood), shipped as
one binary, `bmcp`. Two servers so far: **`bmcp git`, a read-only git server** (status, diffs, log, show, branches; no
add/commit/checkout/reset/merge; some calls, like an unstaged diff, may refresh git's index cache, see docs/compat.md) and **`bmcp fetch`, a web page fetcher** that returns pages as Markdown behind an address policy (see below). No Node or Python runtime, about 1.2 MB, about 1.2 ms to answer `tools/list`, a few MB per session.

**Status: v0.1.0, early.** `git` and `fetch` work; `filesystem` is not planned: native rivals already start in about a millisecond ([docs/research/filesystem-rivals.md](docs/research/filesystem-rivals.md), [ADR 0001](docs/adr/0001-scope.md)).
It has the same tool names and arguments as the official `mcp-server-git` for these seven tools, with listed differences ([docs/compat.md](docs/compat.md)). It is **not** a full drop-in: it lacks the official write tools and also `git_remote` and `git_diff_summary`, and with `--repository` it refuses some repositories (initialised submodules, shared clones, `include` config).

## Quick start
From a release (Linux x86-64 or macOS arm64; set `P=linux-x86_64` or `P=macos-arm64` and `V` to the release tag; `curl` does not set the macOS quarantine attribute):
```sh
V=v0.1.0; P=linux-x86_64; F="bmcp-$V-$P.tar.gz"
curl -fLO "https://github.com/NeOMakinG/blood-mcp-servers/releases/download/$V/$F" \
  && curl -fLO "https://github.com/NeOMakinG/blood-mcp-servers/releases/download/$V/$F.sha256" \
  && { sha256sum -c "$F.sha256" 2>/dev/null || shasum -a 256 -c "$F.sha256"; } \
  && tar -xzf "$F" \
  && claude mcp add git -- "$PWD/bmcp-$V-$P/bmcp" git \
  && claude mcp add fetch -- "$PWD/bmcp-$V-$P/bmcp" fetch
```
Other MCP clients: use the same command and arguments in their config.
From source (Blood v0.0.22 and Clang 16 or newer; `scripts/install-blood.sh` installs the pinned, checksum-verified toolchain; `git` must be on PATH, and `--repository` also needs `realpath` and `find`):
```sh
make                                              # builds build/bmcp
claude mcp add git -- "$PWD/build/bmcp" git
# any MCP client config: { "command": "/path/to/bmcp", "args": ["git", "--repository", "/path/to/repo"] }
```
Prebuilt binaries (Linux x86-64 needing glibc 2.34 or newer and an AVX2 CPU; macOS arm64 on macOS 15 or newer; no toolchain; `git` on PATH for `bmcp git`, curl 7.81 or newer for `bmcp fetch`) are attached to each release, with `.sha256` files. On macOS a browser-downloaded binary must be un-quarantined first. See [docs/install.md](docs/install.md).
For the read-only tools, switching from the official `mcp-server-git` is a `command`/`args` change (differences in [docs/compat.md](docs/compat.md)). Tested clients: [docs/clients.md](docs/clients.md).

In practice: compared with the official `mcp-server-git`, a session starts about 0.3 s sooner and uses about 50 MB less memory per session (direct launch; USS, average over 10 concurrent sessions); status and unstaged-diff calls take about the same time (within 0.4 ms in our runs; `git_diff` and `git_diff_staged` were not measured).

## Benchmarks (git, direct launch; full table and caveats in [BENCHMARKS.md](BENCHMARKS.md))
| | bmcp git | mcp-server-git (direct) | cyanheads/git-mcp-server (direct) |
|---|---|---|---|
| Start to first `tools/list`, median (once per session) | 1.2 ms | 341.5 ms | 230.3 ms |
| Same, via launcher, package cached | n/a | `uvx` 359 ms | `npx` 757 ms |
| Cold cache incl. download (3 runs, not startup) | n/a | `uvx` 2095 ms | `npx` 1388 ms |
| RSS, one session (process tree) | 2.8 MB | 74.0 MB | 148.4 MB |
| RSS, one session via launcher | n/a | `uvx` 112.1 MB | `npx` 271.7 MB |
| 10 sessions: RSS / PSS / **USS** (sum) | 30 / 4 / **2.1 MB** | 739 / 551 / **530.9 MB** | 1512 / 1034 / **990.3 MB** |
| 10 sessions via launcher: USS (sum) | n/a | `uvx` 714 MB | `npx` 1691 MB |
| Install size (runtime not counted) | 1.22 MB | 38.91 MB | 15.94 MB |
| status / log / unstaged diff / show call, median ms | 2.0 / 1.8 / 1.7 / 1.8 | 2.5 / 3.4 / 1.5 / 3.7 | 3.4 / 2.4 / 5.3 / 3.2 |

Status and unstaged-diff calls are a tie with the official server (`git_diff` was not measured; the Node server's diff is slower; call latency mostly measures git). `log` and `show` were about 2x faster than the official server in this run; the cause is unknown. See BENCHMARKS.md.

**Gap:** no git write tools (add, commit, checkout, reset, merge, create_branch) and no `git_remote` or `git_diff_summary` in v0.1.
Method, caveats and receipts: [BENCHMARKS.md](BENCHMARKS.md), [bench/receipts.json](bench/receipts.json).

## Fetch
`bmcp fetch` has the tool `fetch` (same name and arguments as the official `mcp-server-fetch`, with paging and robots.txt support; the differences are listed in docs/fetch.md). It uses the system `curl` and refuses private, loopback and link-local addresses, re-checks every redirect and pins the checked address. It **keeps more of the page than the official server on 38 test pages** (recall 0.95 against 0.84 over the two benchmark rounds, headings, links, code and tables kept: structure 0.94 against 0.65), and starts in 1.2 ms against 414 ms with about 1.3 MB instead of 84 MB per idle session.
Limits: it runs no JavaScript (some pages that need it are detected by a heuristic and give a message instead of an empty result; others return whatever static text they hold); Chinese and Korean pages were not tested and only one Japanese page was; two pages were much worse than the official server in the benchmark (a German news page, still not fixed, and a GitHub source-file page, fixed afterwards; the claim above uses the scores from before the fix, see docs/fetch.md); output is longer; 38 pages is a small sample. The first benchmark round was a no-go under its rules (size rule 1.28 against 1.25) and is published next to the passing second round: [docs/research/fetch-benchmark-rules.md](docs/research/fetch-benchmark-rules.md). Details, safety design and the list of differences: [docs/fetch.md](docs/fetch.md).
```sh
claude mcp add fetch -- "$PWD/build/bmcp" fetch
```

## Security
Fetched pages are untrusted text and can carry prompt injection; the address policy protects your network, not your model. See [docs/fetch.md](docs/fetch.md).
Read [docs/security.md](docs/security.md), including the prompt-injection warning (repository contents are data) and the limits of `--repository`: it restricts which repositories can be named, it is **not** a sandbox against a hostile repository's own files; sandbox the process if the repositories are untrusted.

## Tests
CI runs everything below on Linux x86-64 and macOS arm64. `make test`: Blood unit tests (`blood test bmcp`), `tests/protocol.py` (MCP revisions 2025-06-18, 2025-11-25, 2026-07-28) and `tests/fetch_security.py` (live local attackers for fetch: redirects to metadata and loopback, odd IPv4/IPv6 forms, proxies, bad certificates, size and time limits) and `tests/git_security.py` (hostile-repo, injection and allowed-repository suite; the execution and leak
fixtures carry a control showing that plain git really does run or read the thing, listed in the test output). `make parity` (needs `mcp-server-git` installed) runs `tests/parity_git.py`.

## License
MIT. Vendored Blood packages: see [vendor/README.md](vendor/README.md).
