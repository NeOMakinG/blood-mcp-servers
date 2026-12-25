# Fetch quality benchmark inputs

`manifest.json`: URL, type, SHA-256 of the saved HTML, JS flag, dev/held-out split and snippets for 30 pages (frozen before any held-out page was scored with any converter of ours (see the amendment in the rules file for the exact ordering); rule in docs/research/fetch-benchmark-rules.md). `blocked.json`: sites that refused the benchmark's client (reported outside the 30). `score.py`, `truth_gen.py`, `verify.py`: scorer, truth generator (plain lxml parse, no converter output) and manifest checker. The saved pages are other people's content and are not published.

## Rebuild the saved pages

```sh
mkdir -p corpus/pages
python3 - <<'PY'
import json, subprocess, hashlib
m = json.load(open('manifest.json'))
for p in m['pages']:
    f = f"corpus/pages/{p['id']}.html"
    subprocess.run(['curl', '-sSL', '--max-time', '30', '-A', 'Mozilla/5.0 (compatible; corpus-builder)', '-o', f, p['url']])
    h = hashlib.sha256(open(f, 'rb').read()).hexdigest()
    print(p['id'], 'ok' if h == p['sha256'] else 'CHANGED HASH', p['url'])
PY
python3 -I verify.py corpus --manifest manifest.json   # exit 1 if a page changed or a snippet is missing
```

Pages change over time. Report every changed hash with the result; `verify.py` then lists the snippets that no longer match. Needs `lxml` for `verify.py` and `truth_gen.py`.

## Score

```sh
python3 score.py OUTDIR --baseline BASELINE_OUTDIR    # default split: dev
```

`--split heldout|all` prints a reminder: record the commit and score the held-out set once.
