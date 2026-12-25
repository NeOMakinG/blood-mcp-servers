# `bmcp fetch`

One tool, `fetch`, shaped like the official `mcp-server-fetch` (same name and the same arguments `url`, `max_length`, `start_index`, `raw`, plus `timeout_ms`; character-based paging as in the official server; an independent robots.txt reader with the differences listed below). It downloads a web page with the system `curl`, converts HTML to Markdown with our own converter, and returns the text.

```sh
claude mcp add fetch -- /path/to/bmcp fetch
```
Options: `--ignore-robots-txt`, `--user-agent UA`, `--timeout-ms N` (100-600000, default 30000, total time of one request), `--allow-private-ips`, `--allow-address IP` (repeatable, allows exactly that address). `curl` must be installed (macOS and most Linux installs have it; a minimal Debian or container image may not); without it the tool answers with a clear error.

## What it keeps and where it is weaker
Measured on 38 pages (18 held-out pages of round 1 and 20 pages of round 2, none needing JavaScript), against the extraction of `mcp-server-fetch` 2026.12.18, scored by `bench/fetch/score.py` from snippets taken out of the saved HTML with a plain parse ([rules, both rounds and every disclosure](research/fetch-benchmark-rules.md), raw scores in `bench/fetch/results/`):

| | round 1 (18 pages) ours / official | round 2 (20 pages) ours / official |
|---|---|---|
| recall (share of expected passages present) | 0.93 / 0.81 | 0.96 / 0.86 |
| boilerplate left in (lower is better) | 0.00 / 0.00 | 0.00 / 0.00 |
| structure (headings, links, code, tables, lists kept) | 0.97 / 0.60 | 0.92 / 0.70 |
| median output bytes | 48,119 / 37,728 | 10,162 / 7,610 |

Round 1 was a **no-go under the rules fixed before it** (the size rule failed, 1.28 against a limit of 1.25); round 2, run once on 20 new pages chosen by a script and with a corrected size rule, passed. Both are published. The published scores were produced with the converter frozen before round 2. The shipped converter differs from it in memory caps only (code blocks are cut at 512 KiB; the `class`, `id` and `role` attribute values are capped at 2 KiB, 256 bytes and 256 bytes, and the marks of one tag stop growing past about 4 KiB); both rounds were re-scored on the shipped converter and the scores are identical (`bench/fetch/results/rescore-shipped-round1.txt`, `rescore-shipped-round2.txt`).

Limits you should know:
- **No JavaScript.** A page that builds its text in the browser is detected by a heuristic (almost no text, scripts, an app-root or noscript marker). With no text at all it gives a message saying so ("fetched, no readable text, probably needs JavaScript"), not an empty result; with a few words of text it returns them with a note that this may be only part of the page. Neither server can read such pages.
- **Chinese and Korean pages were not tested, and only one Japanese page was** (round 1; round 2 had none because the page-size check rejected them).
- **Two pages were much worse than the official server's extraction:** a German news page (recall 0.25 against 0.75, round 2, page r19) and a GitHub source-file page (recall 0.00 against 1.00, 320 bytes against 7,641, round 1 page 16). Other languages were fine on the pages tested, but 38 pages are a small sample.
- It keeps more of the page than the official server, which is why output is longer (about 1.1x in total bytes over the pages of each round, 1.28 and 1.34 as ratios of the median sizes; about the same per page).
- **Pages whose content is built by scripts or sits in embedded data** (a GitHub source-file view is the tested example: 320 bytes kept from a 274 KB page) cannot be extracted. When a big page (over 20,000 bytes) yields under 600 bytes of text and less than 1% of its size, the output starts with a note saying so and suggesting `raw` or a raw/API URL, instead of looking like a complete answer. The note is added by the server, not the converter, so the benchmark scores are unaffected.
- Smaller gaps: robots.txt rules that spell `'`, `$` or `*` as escapes (`%27`, `%24`, `%2A`) do not match the same URL spelled with the raw character; repeated `charset` parameters can pick the wrong decoder; a charset declared only in a `<meta>` tag (not in the HTTP header) is not converted from Latin-1; robots.txt lines after the first 20,000 are ignored; cookies are not kept across redirects; chunked-encoding trailers are not stripped from the body.
- Pages of types that were not in the sample (PDF, feeds, sites that answer bots with a challenge) are not covered by any claim.

## curl version
The oldest curl supported is **7.81** (Ubuntu 22.04); CI tests 7.81 and the current curl of Ubuntu 24.04 and macOS. Every fetch call first runs `curl --version` (up to 5 s extra, outside the `timeout_ms` budget) and refuses anything older than 7.81 (before 7.59 curl drops a `--resolve` list with two addresses and does its own lookup, which would undo the address pinning). A curl that rejects one of our options (exit code 2 or 4) is also reported as "probably older than 7.81, update curl" and the request is not sent another way. Versions differ in one tested behaviour: when a body grows past the 10 MiB cap, 7.81 lets our own cap stop it (the page is returned and marked truncated), curl 8.4 and newer stop it with `--max-filesize` (an error); both stop the download at the cap (a compressed body that expands past the cap is returned marked truncated).

## Network safety
Fetching a URL a model chose is a way into your network. What `bmcp fetch` does, all in Blood, tested against live local attackers (`tests/fetch_security.py`):
- **Strict URL parser.** Only `http` and `https`. Refused: credentials in the URL (`user@host`), backslashes, control characters, non-ASCII host names (use the `xn--` form), IPv6 zone ids, ports outside 1-65535, hosts with an empty label. One trailing dot on a name is dropped. Every spelling of an IPv4 address that `inet_aton` accepts (`127.1`, `0x7f.1`, `2130706433`, `0177.0.0.1`) is decoded and judged by its value. Anything the parser reads differently from curl would be a hole, so ambiguous input is refused instead of guessed.
- **Public addresses only.** The name is resolved by us; **every** address returned must be a public unicast address, or the request is refused. Blocked: loopback, private, link-local (including cloud metadata `169.254.169.254`), carrier-grade NAT, multicast, reserved and documentation ranges, `localhost`/`.local`/`.internal` names, and IPv6 forms that wrap an IPv4 address (mapped, compatible, NAT64 and 6to4 are judged by the embedded IPv4 address), unique-local, link-local, multicast, `2001:db8::/32`, `2001:2::/48`, `3fff::/20`, and everything outside global unicast `2000::/3`.
- **Address pinning.** curl is started with `--resolve host:port:ip[,ip]` holding exactly the addresses we vetted, so a name that returns a different address a moment later cannot send curl elsewhere.
- **One path.** Dot segments (`/a/../b`, `/./x`, `%2e%2e`) are removed before anything is checked, so the path robots.txt is matched against is the path curl requests. Host labels starting or ending with `-` are refused (curl reads a leading `-` in `--resolve` as an option that removes the pin).
- **Redirects.** curl never follows redirects (`--max-redirs 0`). We read `Location`, parse it with the same strict parser, resolve and check it again; at most 10 hops. Redirects to `file:`, `ftp:` or `javascript:` are refused. Residual: addresses reachable only because they are public (a LAN host with a global IPv6 address, cloud platform addresses not on the block list) are not detected.
- **curl invocation.** A fixed argument list with no shell; `-q` first (no `.curlrc`); `--noproxy '*'`; `--proto '=http,https'`; `--globoff`; the URL only after `--url`, rebuilt from the parsed form; a scrubbed environment (`PATH` reduced to absolute entries, `HOME=/nonexistent`; proxy variables never reach curl); `--max-time` set from what is left of one per-call deadline (robots.txt, every hop and the download share `timeout_ms`), `--connect-timeout`, `--max-filesize`, `--compressed` with our own cap on the decoded bytes (10 MiB), so a gzip bomb stops at the cap (a body cut there is marked `[download truncated at 10485760 bytes]`; a body curl sees exceeding the limit is an error). Certificates are always verified (`-k` is never used; a self-signed certificate is refused and tested).
- **Escape hatches.** `--allow-private-ips` removes the policy (use it only for a trusted intranet client). `--allow-address IP` allows exactly one address, which is how the tests reach their local attacker. The official server has `--allow-private-ips` too; we do not implement `--allowed-hosts`.
- **Not covered.** The page text is untrusted: it can contain text written to steer your model (prompt injection). A fetch server cannot prevent that. `curl` itself is trusted and should be kept current.

## Differences from `mcp-server-fetch` 2026.12.18
| Official | `bmcp fetch` |
|---|---|
| Python, about 400 ms to start, about 82 MB per session | Native, about 1.2 ms, about 1.2 MB idle (curl is a child process only during a call) |
| HTML to Markdown with readabilipy and markdownify | Own converter (docs above); output differs and is longer; no JavaScript engine in either |
| `max_length` and `start_index` count characters | Same (Unicode scalar values, not grapheme clusters); for pages in UTF-8 (or declared Latin-1/Windows-1252) the counts agree; invalid UTF-8 becomes U+FFFD |
| `timeout_ms` bounds connect and each read | One shared transfer budget for the call: robots.txt, every redirect hop and the download (conversion and paging are not timed, and the watchdog around curl allows 5 s extra) (values under 20 ms left fail at once). The DNS lookup is not covered: it uses the system resolver and can overrun by one lookup |
| `--proxy-url`, `--allowed-hosts`, `--transport streamable-http`, `--no-readability-js`, `--max-concurrent-extractions`, the `fetch` prompt | Not implemented (no proxy support on purpose; stdio only; one call at a time) |
| Responses over 5 MiB cut | Over 10 MiB: cut with a marker (or an error when curl sees the limit first); a server that stops sending ends in a "Timed out" error at the time limit |
| User agent `ModelContextProtocol/1.0 (Autonomous; ...)` | `bmcp-fetch/<version> (Autonomous; +https://github.com/NeOMakinG/blood-mcp-servers)`; a robots.txt group naming the other agent does not apply to us (override with `--user-agent`) |
| robots.txt via Protego | Own reader (RFC 9309 subset; a robots.txt larger than 512 KiB is refused, which stops the fetch; groups by the product token, repeated groups merged, longest match, Allow wins ties, `*` and `$`; at most 500 rules, rules longer than 128 bytes ignored, only the first 512 bytes of the path compared; a refusing robots.txt is echoed cut at 2000 bytes); 401/403 forbids, other 4xx allows; a connection failure is an error; checked once for the first URL |
| Error text starts with `Error executing tool fetch:` | Own error texts; failures are `isError` results |
| Scheme/URL validation by pydantic | Own strict parser (stricter: no credentials in URLs, no non-ASCII host) |
| Non-HTML content type: raw text with a note | Same note, same behaviour |
| Page text decoded with the declared charset | UTF-8, plus Latin-1 and Windows-1252 when declared; other charsets (Shift-JIS, GB18030 ...) come out with replacement characters |
| robots.txt with a server error (5xx): not specified | Fetching is refused (RFC 9309: unreachable means disallow) |
| Tolerant HTTP parsing (httpx) | Responses with LF-only header lines are rejected as malformed |

## Cost
Measured on this server, direct launch, medians of 15 interleaved runs, under a lock that serialises heavy jobs on the shared host with memory free 5 GB (28 GB available), swap full, load about 3.5 (`bench/fetch/results/perf-fetch-server.txt`): start to `tools/list` 1.2 ms against 400 ms; idle private memory (USS) 1.2 MB against 82.0 MB; sampled peak USS (2 ms sampler, so a lower bound) of the server plus its `curl` child during one call 4.2 MB against 84.3 MB (the one extra process seen is curl); every call was checked to have succeeded.
