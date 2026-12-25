# Fetch server rivals (searched 2026-12-24)

Searches run: GitHub (`mcp fetch`, `mcp-server-fetch`, `fetch mcp server`, by stars), npm (`mcp fetch`), PyPI, crates.io. Downloads are 7-day counts. GitHub search is keyword-based, so small repositories may be missing. Tool names, SSRF and robots.txt claims come from READMEs and repository HEAD only; published packages and behaviour were not tested, and redirect checking alone does not establish SSRF safety.

| Server | Runtime | Stars | Last push | Weekly downloads | SSRF / private IPs | JS rendering | robots.txt | Output |
|---|---|---|---|---|---|---|---|---|
| modelcontextprotocol/servers `src/fetch` (`mcp-server-fetch`) | Python (uvx) | 93k (whole monorepo) | 2026-12-21 | PyPI 205k | blocks private, loopback, link-local, metadata; checks each redirect hop | no | yes (protego), can be disabled | markdownify + readabilipy, 5 MiB cap, `start_index` chunking |
| jae-jae/fetcher-mcp | Node + Playwright | 1,087 | 2026-12-01 | npm `fetcher-mcp` 2.4k | blocks literal private IPs; its README says resolved hostnames and redirects are not re-checked | yes | not seen | Readability, then Markdown/HTML/text |
| zcaceres/fetch-mcp (npm `mcp-fetch-server`) | Node | 838 | 2026-12-01 | npm 6.9k | checks every redirect hop, blocks reserved IPv4/IPv6 ranges | no | not seen | Readability, Markdown, text, JSON, transcripts |
| paimonchan/paimon-mcp-fetch | Go binary | 3 | 2026-05-01 | none (brew etc.) | "7-layer" (README claim) | optional Chrome | unverified | go-readability, Markdown |
| cnosuke/mcp-fetch | Go | 2 | 2026-02-21 | none | not mentioned | no | unverified | go-readability, Markdown, `raw` |
| YawLabs/fetch-mcp | Node | 2 | 2026-12-24 | not checked | blocks RFC1918, localhost, redirect hops | no | `fetch_robots` tool | own Markdown conversion |
| kazuph/mcp-fetch | Node | 41 | 2026-11-21 | npm 1.5k | unverified | no | unverified | Markdown, images |
| Rust: sweetcornna/free-search-mcp (209), Hostingglobal-Tech/claude-fetch-mcp (1), Crazytieguy/llms-fetch-mcp (2) | Rust | | | none on crates.io | unverified | | | |

crates.io search only found unrelated crates and `ratatoskr-web` (203 downloads, not reviewed).

## Who would install a native fetch server
- Few Claude Code users: it already has a built-in fetch tool. The audience is Codex, opencode, Cursor, Zed and Cline users, people who want the same behaviour in several clients, and headless or container agents.
- Runtime-free: the popular servers need Python or Node; among the native ones found, the Go projects have 2-3 stars and the Rust projects 1-209 stars with unverified fetch behaviour.
- SSRF-safe by default: per their READMEs the official server, zcaceres and YawLabs re-check each redirect; fetcher-mcp documents its gap. SSRF, redirect and robots.txt statements here come from READMEs (and the official server's source), not from tests.
- None of the native servers found was verified to combine SSRF safety, robots.txt, Markdown output, size caps and chunking. It would compete on install friction and safety, not on features (no JS rendering).
