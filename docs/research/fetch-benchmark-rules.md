# Fetch quality benchmark: scoring rule (fixed before any converter code)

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
If after a day-sized spike (an HTML tokenizer and a main-content heuristic in Blood) any rule fails, the result is reported as no-go with the table, and `fetch` is not built with a "quality gap stated". A reduced fetch (safe retrieval, text output, no Markdown claims) would be a separate decision for the coordinator, not a fallback taken quietly. ADR 0001's addendum points here.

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
