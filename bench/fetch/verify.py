#!/usr/bin/env python3
"""Verify manifest.json against saved pages.
usage: python3 -I verify.py CORPUS_DIR [--manifest PATH]
Checks per page: sha256/bytes of CORPUS_DIR/pages/NN.html; every must/noise/structure text occurs in the saved HTML's visible
text (same normalisation as score.py); noise strings do not occur in the main-region visible text (link text included).
Exit code 1 on any mismatch. Needs lxml (for the main-region check) and truth_gen.py next to this file."""
import json, re, sys, os, hashlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import score
def main():
    a = sys.argv[1:]
    if not a or a[0] in ('-h', '--help'): print(__doc__); return 0 if a else 2
    mp = os.path.join(HERE, 'manifest.json')
    if '--manifest' in a: i = a.index('--manifest'); mp = a[i + 1]; del a[i:i + 2]
    corpus = os.path.abspath(a[0])
    if not os.path.exists(mp): mp = os.path.join(corpus, 'manifest.json')
    import truth_gen as T, lxml.html
    m = json.load(open(mp)); bad = 0
    def err(*x):
        nonlocal bad; bad += 1; print(*x)
    for e in m['pages']:
        raw = open(os.path.join(corpus, 'pages', e['id'] + '.html'), 'rb').read()
        if hashlib.sha256(raw).hexdigest() != e['sha256'] or len(raw) != e['bytes']: err('HASH', e['id'])
        h = raw.decode('utf8', 'replace')
        h = re.sub(r'(?is)<(script|style|noscript|template)\b.*?</\1>', '', h)
        h = re.sub(r'(?i)<\s*/?\s*(br|p|div|li|ul|ol|td|th|tr|table|h[1-6]|pre|section|article|blockquote|dd|dt|dl)\b[^>]*>', ' ', h)
        vis = score.norm(re.sub(r'(?s)<[^>]+>', '', h))
        items = [('must', s) for s in e['must']] + [('noise', s) for s in (e['noise'] or [])]
        for c in e['structure']:
            if c['type'] in ('heading', 'link', 'code', 'list'): items.append((c['type'], c['text']))
            if c['type'] == 'table': items += [('cell', x) for x in c['cells'] if x]
        for k, s in items:
            if score.norm(s) not in vis: err('MISSING', e['id'], k, s[:60])
        if e['noise'] and b'<html' in raw[:3000].lower() or e['noise'] and b'<body' in raw[:3000].lower():
            doc = lxml.html.fromstring(raw)
            region = score.norm(' '.join(T.text_of(r) for r in T.pick_region(doc)).replace(T.SENT, ' '))
            for s in e['noise']:
                if score.norm(s) in region: err('NOISE IN MAIN', e['id'], s)
        for s in e['noise'] or []:
            if len(s) < 6: err('NOISE TOO SHORT', e['id'], s)
        if not e['js_dependent'] and len(e['must']) < 2: err('FEW MUST', e['id'], len(e['must']))
    print('bad', bad)
    return 1 if bad else 0
if __name__ == '__main__': sys.exit(main())
