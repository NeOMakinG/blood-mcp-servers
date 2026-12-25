#!/bin/sh
# usage: build.sh OUTDIR   (select pages by the rule, then build the manifest; no page is read by a human)
set -e
D=$(cd "$(dirname "$0")" && pwd); O=$1
python3 -I "$D/select.py" "$O"
python3 -I - "$O" <<'PY'
import json, sys
R = sys.argv[1] + '/'
l = json.load(open(R + 'selection_log.json'))['log']
json.dump([dict(url=x['url'], reason=x['skip']) for x in l if 'skip' in x and x['skip'].startswith('status 4')], open(R + 'blocked.json', 'w'), indent=1)
PY
python3 -I "$D/../truth_gen.py" "$O" > /dev/null
python3 -I - "$O" <<'PY'
import json, sys
R = sys.argv[1] + '/'
m = json.load(open(R + 'manifest.json'))
for e in m['pages']: e['split'] = 'heldout'
m['meta']['split'] = 'Round 2: every page is held-out (no dev split); scored once.'
r = m['meta']['rules']
r['must_exclusions'] = 'none in round 2 (no page-specific exclusions)'
r['known_limits'] = 'none recorded; round 1 limits do not apply'
r['split'] = 'Round 2: every page is held-out; there is no dev split.'
json.dump(m, open(R + 'manifest.json', 'w'), indent=1, ensure_ascii=False)
PY
python3 -I "$D/../verify.py" "$O" --manifest "$O/manifest.json"
