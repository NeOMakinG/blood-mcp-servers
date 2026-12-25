# Fetch quality benchmark: scoring rule (fixed before any converter code)

Goal: decide whether a native `bmcp fetch` is worth building. Written and pushed before the converter so the bar cannot move afterwards.

## Corpus
30 public pages in about 12 types: news and blog articles, documentation, Wikipedia (tables, lists, long), GitHub pages, Q&A and forum pages, table- and code-heavy pages, marketing pages, non-English pages, one very large page, one plain-text page, and **JavaScript-rendered shells**. Pages are other people's content: the repository publishes only URLs, SHA-256 of the saved HTML, per-page scores and the scoring script. The saved copies are not published.

## Measures (per page, `score.py`)
- **recall**: share of 4 hand-picked main-content snippets (6-12 words, verbatim, checked against the saved HTML) present in the converter output after whitespace and Markdown punctuation normalisation.
- **noise**: share of up to 3 boilerplate snippets (navigation, footer, cookie banner, sidebar) still present in the output. Lower is better.
- **size**: output bytes (tokens are about bytes/4).
All converters get the same saved HTML, so network behaviour is not part of the quality comparison. Baseline: `mcp-server-fetch` extraction (readabilipy + markdownify); second reference: Readability + Turndown (what the npm servers use).

## What counts as a win (go)
1. Median recall of ours is not below the baseline's median recall by more than 0.05, and median noise is not above the baseline's by more than 0.05.
2. No page type where ours fails outright: a type fails when mean recall of ours is below 0.5 while the baseline's is 0.5 or higher.
3. Pages that need JavaScript are reported separately. None of the plain-HTTP fetchers (ours, `mcp-server-fetch`, the npm Readability/Turndown servers) can read them; that is a stated limit, not a failure.
4. Plus the measured start-up and memory gain (BENCHMARKS.md), which is the reason to build it at all.

## No-go
If after a day-sized spike (an HTML tokenizer and a main-content heuristic in Blood) ours misses rule 1 or 2, the result is reported as no-go with the table, and `fetch` is not built. A limited fetch that only does safe retrieval and plain text output would then be a separate decision, not a quiet fallback.
