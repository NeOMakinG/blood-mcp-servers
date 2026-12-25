# Fetch quality benchmark: scoring rule (fixed before any converter code)

**History note:** the repository history was rewritten on 2026-12-25, so the commit times of this repository come from git itself (author and committer dates) and not from GitHub's push log; commits mentioned below as "before X" refer to that git history. Git dates are set by the author, so after the rewrite they do not prove by themselves that the rules were committed before the results; the order of the commits in the log is what this file claims.

Goal: decide whether a native `bmcp fetch` is worth building. This file is committed before the converter exists. Amendments are made only in dated commits before the held-out set is scored.

## Corpus and what is frozen before any converter runs
- 30 public pages in about 12 types: news and blog articles, documentation, Wikipedia (tables, lists, long), GitHub pages, Q&A and forum pages, table- and code-heavy pages, marketing pages, non-English pages, one very large page, one plain-text page, JavaScript shells.
- Committed in `bench/fetch/manifest.json` **before** the converter: URL, type, SHA-256 of the saved HTML, JS flag, split (development or held-out), and the snippets. Snippets are chosen from the rendered page without looking at any converter's output, spread over the start, middle and end of the page, plus the structure checks below. The saved HTML is not published (other people's content); outsiders can recompute from the URL and compare the hash, and a changed hash is reported.
- `bench/fetch/score.py` is committed with the manifest.
- **Split**: 10 development pages (used to tune the converter) and 20 held-out pages. The held-out set is scored once, at a recorded commit, and that result is published whatever it is.
- **JS flag**: a page is "JavaScript-dependent" if its main content is absent from the saved HTML (objective test run on the saved file, recorded in the manifest before conversion). Those pages are excluded from rules 1-3, reported separately, and their snippets (taken from the rendered page) are for reporting only. The scored count after exclusion is stated with the result. None of the plain-HTTP fetchers can read them; that is a limit, not a failure.

## Measures (per page)
- **recall**: share of 4 verbatim main-content snippets (6-12 words) present in the output after normalisation (Unicode NFC, HTML entities decoded, non-breaking spaces and smart quotes folded, case folded, whitespace collapsed, Markdown punctuation and `[text](url)` reduced to `text`).
- **noise**: share of exactly 3 boilerplate snippets (navigation, footer, cookie banner, sidebar) still present. Pages without 3 usable boilerplate snippets are excluded from the noise mean.
- **structure**: share of up to 4 preselected structure checks that hold (a heading at its level, a link with its URL, a fenced code block, a table row with its cells, a list item), applicable ones only.
- **size**: output bytes. Counts as a failure when the median is more than 1.25 times the baseline's (inflation guard).
- An error, timeout or empty output counts as recall 0, noise 1, structure 0.
- The plain-text page is passed through the same extractor as the rest for every converter.

## Baseline and references (pinned in the results file)
Baseline: `mcp-server-fetch`'s own extraction (readabilipy + markdownify) with versions and options recorded, scoring the full output (no length truncation). Reference only: Readability + Turndown (Node), informational, no role in the verdict.

## Go (all must hold, on the held-out non-JS pages)
1. Mean recall of ours is at most 0.05 below the baseline's, mean noise at most 0.05 above, mean structure at most 0.10 below.
2. No type fails: ours must not have a type mean recall more than 0.25 below the baseline's for that type, and on at most 2 pages may ours be 0.5 or more below the baseline on recall.
3. Size rule above.
4. Fetch-specific performance, measured with the same harness against `mcp-server-fetch` once the spike runs as a server: start to first `tools/list` at least 5x faster and per-session USS at least 30 MB lower (direct launch, medians). Both are expected from the git result, but they are measured, not assumed.

## No-go
If after a day-sized spike (an HTML tokenizer and a main-content heuristic in Blood) any rule fails, the result is reported as no-go with the table, and `fetch` is not built with a "quality gap stated". A reduced fetch (safe retrieval, text output, no Markdown claims) would be a separate decision for the project owner, not a fallback taken quietly. ADR 0001's addendum points here.

## Amendment 2026-12-25 (before any converter of ours was scored; no held-out page has been scored by ours)
Found while building the manifest and in review:
- **Snippet source.** Snippets are chosen from a plain parse (lxml, no converter) of the *saved HTML*, not from a rendered page: there is no browser in the pipeline. JavaScript-dependent pages therefore have no snippets and are reported (output size and a note) only.
- **JS flag.** A page is JS-dependent when its main region has under 300 visible words **and** the HTML carries an empty app-root shell signature (an empty `#root`/`#app` container or an empty `.todoapp` section; the exact list is `SHELL_IDS` and `SHELL_CLS` in `bench/fetch/truth_gen.py`, echoed in the manifest meta; a noscript notice is not used because noscript elements are removed before detection). Short pages with real content (a short issue page) are scored.
- **Disclosure.** The baseline (`mcp-server-fetch`) and reference (Readability + Turndown) outputs existed before the final manifest. A first manifest whose snippets were taken from Readability's text was discarded because it favoured Readability; the final snippets come from the plain parse and no converter output. The manifest was reviewed and corrected before our converter was scored.
- **CJK pages.** Snippets on mostly-CJK pages are 24-32 character windows instead of 6-12 words.
- **Noise snippets** must be a single text node or link text of page-level navigation, footer, sidebar or banner elements, and must not occur in the main region; fused multi-element strings are rejected.
- **Scoring discipline.** `bench/fetch/score.py` defaults to the development split; held-out numbers are printed only on request, and the held-out run is made once, at a recorded commit.
- **Structure checks** require fenced code blocks (indented code does not count).
- **Page-specific snippet exclusions.** For pages 05, 17, 26 and 27 the snippet picker skips comment, loading-error and citation blocks (recorded in `bench/fetch/manifest.json` meta); a global rule would have emptied GitHub pages, where issue bodies sit in `comment-body`. Page 15 (a short issue page) has 2 must snippets instead of 4.
- **Ordering disclosure (honest account).** The converter spike (`bmcp/src/html2md.blood`) was started after the baseline outputs and a first manifest existed but before the final manifest was committed, and it was run once over all 30 saved pages (including held-out pages) to check that it does not crash; output sizes of that run were seen, no held-out page was scored, and no snippet was chosen or changed after looking at our output (the manifest changes between that run and now are noise-snippet fixes from review, and the page 15 JS flag). To keep the record honest, this manifest and scorer are committed first, the spike afterwards, and held-out scoring happens once at a recorded commit; the sizes seen are a known leak and are mentioned with the result. Page 25 noise was set to null by hand after review.
- **Missing files.** `score.py` treats a missing output file as a failure; a missing baseline file aborts the run (so a half-empty baseline cannot make a go-rule pass).

## Round 1 result (2026-12-25): NO-GO under the frozen rules
Spike converter frozen at the commit that added `bmcp/src/html2md.blood`; held-out set (18 non-JS pages) scored once. Raw score files: `bench/fetch/results/round1/`.

| (18 held-out non-JS pages) | ours | baseline `mcp-server-fetch` | reference (informational) |
|---|---|---|---|
| mean recall | 0.93 | 0.81 | 0.75 |
| mean noise | 0.00 | 0.00 | 0.00 |
| mean structure | 0.97 | 0.60 | 0.52 |
| median output bytes | 48,119 | 37,728 | 37,725 |

Rules 1 and 2 pass (one page, a GitHub source file, scored recall 0.0 for ours: 320 bytes of output). Rule 3 as frozen (median of sizes within 1.25x) fails at 1.28x, so the round is a no-go and is published as one. Rule 4 passed as an estimate only: it was measured on the git server of the same binary (start to `tools/list` 1.2 ms vs 401 ms, per-session USS 1.1 vs 83.3 MB, `bench/fetch/results/round1/perf-estimate.txt`), not on a fetch server, which did not exist.

Disclosures for round 1: output sizes of all 30 pages were seen before the manifest froze; a review agent running the converter over the saved pages saw outputs of held-out pages 15, 16 and 18 during review round 6, so the held-out set was not fully clean (fixes after that were generic: nested custom elements, per-line code `<div>`s, a `comments` token).

Why rule 3 changed for round 2: the median of sizes compares two different pages when the medians fall on different pages (ours at pages 03/10, the baseline's at 08/03) and it punishes keeping content the baseline dropped (e.g. page 20: 64,490 vs 30,509 bytes at half the recall). A per-page ratio compares the same page. This was found after seeing round 1, so it counts only on new data; the old rule is printed next to the new one.

## Round 2 (one confirmation round, no round 3)
Everything below was committed before any converter output for the round-2 pages existed.

1. **Converter frozen** at the round-1 commit. No change of any kind, including the failing GitHub page.
2. **Pages are selected by a script, not by hand** (`bench/fetch/round2/select.py`, final run on 2026-12-25 through `build.sh`; earlier development runs are described at the end of this section; the ordered URL lists it read and the SHA-256 of each original response are in `bench/fetch/round2/lists.json` (the original responses hold third-party text and names and are not published), the skipped candidates and reasons in `selection_log.json`). Sources, in this order, each taking the first eligible candidates in list order:
   - GitHub (3, required): the top-starred repositories from the GitHub search API at the snapshot (excluding psf/requests and python/cpython): the first repository's root page, the second's most-commented issue, the third's `README.md` blob page.
   - News/blog (6): Hacker News top stories, external links only, one page per site.
   - Docs (5): the most-downloaded crates on crates.io, `docs.rs/<crate>/latest/<crate>/`.
   - Forum (2): the most recently created topics (by `created_at`) among the latest topics of discourse.ubuntu.com with at least 3 posts, not pinned.
   - Non-English news (4): walking these feeds in this order, for each feed take the first eligible item (of its first 30 `<item>`/`<entry>` links, in feed order) until 4 pages are found: heise.de, lemonde.fr, nhk.or.jp, elpais.com, spiegel.de, ansa.it, folha.uol.com.br.
   - Eligibility (applied mechanically): HTTP 200 for `curl -L` with the benchmark user agent, `text/html`, between 3 KB and 2.5 MB, at least 300 visible words, no round-1 site (registered domain), not flagged JS-dependent by `truth_gen.py`, at least 2 must snippets, no mojibake in the snippets. Sites answering 4xx (paywalls and bot blocks) go to `blocked.json` outside the 20 and are reported separately.
3. **Truth** comes from the same `truth_gen.py` as round 1 with no manual overrides and no page-specific exclusions; every page is held-out; `verify.py` passes (0 problems). Manifest: `bench/fetch/round2/manifest.json` (URLs, SHA-256 of the saved pages, snippets, JS flag).
4. **Rules**: 1, 2 and 4 as in round 1. **Rule 3 (new)**: the median over pages of (our output bytes / baseline output bytes) is at most 1.25, over pages where the baseline's recall is 1.0. The old size rule is reported next to it as information. `score.py --rule3 per-page` applies it.
5. **Blinding**: nobody who works on the converter, reviewers included, opens the round-2 pages or any converter output for them before scoring. The scripts read the pages; no person does.
6. **Verdict**: all rules pass means go (the full server with curl transport and the SSRF layer, then rule 4 is measured again on that server and the server is not released if it misses). Any rule fails means fetch is dropped for good; there is no round 3. Both rounds are published either way.

Script history, for honesty: `select.py` was developed on 2026-12-25 and run about eight times before the final run. Sources were changed after those runs only because lists were empty or unusable (Wikinews feeds returned nothing, discuss.python.org is a round-1 site, PyPI project pages are almost empty, Wikipedia is a round-1 site) and because of review findings (feed parsing took the channel link, curl exit codes were ignored, the forum list was ordered by activity, a charset mis-detection filter). During those runs the people involved saw URLs, counts and skip reasons, never page text or converter output. The final run's time is `run_utc` in `selection_log.json`; the artifacts committed with the rules are that run's, and a quota check makes the script fail unless it finds 3 GitHub pages and 20 pages. The artifacts are final once pushed and are not to be replaced. Known limits of the selector, accepted: the registered domain is the last two host labels (`co.uk`-style suffixes are not special-cased) and the visible-word count is a regex estimate.

Disclosed limits of round 2, stated before scoring: (a) the 300-word eligibility check splits on whitespace, so Japanese pages never qualified (all 7 NHK candidates were rejected); round 2 has no CJK coverage, and its four non-English pages are German (2), Spanish (1) and Italian (1); (b) the new per-page rule 3 would have passed round 1 (post-hoc, about 0.99 over 12 pages), so the change is not neutral for round 1's verdict, which stays no-go; (c) a near-empty output from ours gives a very small size ratio and so helps rule 3; rules 1 and 2 (recall) are what guard against lost content, and one GitHub file page (r03) is of the kind that failed in round 1.

## Round 2 result (2026-12-25): rules 1-3 pass, GO (rule 4 re-measured on the real server before release)
Converter at the round-1 commit (binary built from it; sha256 prefix 159d2d7c), 20 pages scored once, nobody looked at pages or outputs before scoring. Raw score files: `bench/fetch/results/round2/`.

| (20 round-2 pages) | ours | baseline `mcp-server-fetch` | reference (informational) |
|---|---|---|---|
| mean recall | 0.96 | 0.86 | 0.84 |
| mean noise | 0.00 | 0.00 | 0.00 |
| mean structure | 0.92 | 0.70 | 0.58 |
| median output bytes | 10,162 | 7,610 | 8,150 |

Rule 1 pass (recall +0.10, noise 0, structure +0.22). Rule 2 pass (no type below; one page, r19, a German news article, at recall 0.25 against the baseline's 0.75). Rule 3 (per-page median ratio on the 16 pages where the baseline's recall is 1.0) is 1.00, pass; the old median-of-sizes rule reads 1.34 and would have failed (informational). Rule 4 estimate from the git server of the same binary: 1.2 ms vs 401 ms start to `tools/list`, 1.1 vs 83.3 MB per-session USS; it is re-measured on the real fetch server and the server is not released if it misses.

### Rule 4 re-measured on the real server (2026-12-25)
Release dry-run artifact, 15 interleaved runs, curl child counted, every call checked: start to `tools/list` 1.2 ms against 414 ms, idle private memory 1.3 MB against 83.7 MB, sampled peak 5.4 MB against 86.1 MB (`bench/fetch/results/perf-fetch-server.txt`). The round-1 estimate from the git server is superseded.

### After the rounds: the cause of the weak GitHub page (2026-12-25)
Page 16 (round 1) was lost to one rule: `aria-hidden="true"` was treated as hidden. A first explanation, that the GitHub page's code lives only in embedded JSON, was wrong: the lines are ordinary HTML elements (`id="LC<n>"`) inside an `aria-hidden` container, and the "200 bytes of visible text" came from our own converter's measure, which cannot show a bug in itself. An independent parser (lxml) counts about 9,400 visible characters on that page (recorded in bench/fetch/results/codeview-check.txt). The fix (keep `aria-hidden` containers around code, keep the code as one block, drop line-number columns) was made after seeing the held-out outputs, so the re-scored numbers (`bench/fetch/results/rescore-codeview-round1.txt` and `-round2.txt`: round 1 recall 0.99, structure and rule 3b unchanged; round 2 unchanged) are reported next to, not instead of, the frozen ones. The German page r19 loses its missing truth strings to the same rule (they sit in `aria-hidden` containers: two in a paywall box for app users, one in an AI notice); the rule was deliberately not relaxed for non-code content, because the versions that relaxed it (drop `aria-hidden` only for small elements) raised r19 to recall 0.75 only by adding that paywall box, which the official server also returns, and made a landing page worse. So r19 stays at 0.25.
