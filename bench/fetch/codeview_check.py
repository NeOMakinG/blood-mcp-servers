#!/usr/bin/env python3
"""Checks that the converter turns a saved code-view page (GitHub file page) into one code block holding exactly the
page's code lines, in order, without the line-number column. The expected lines come from an independent parser (lxml).
usage: codeview_check.py BMCP PAGE.html... (needs lxml). Pages without code lines are reported as not applicable.
The pages are other people's content and are not kept in the repo; codeview-urls.txt lists what was used."""
import re, subprocess, sys
from lxml import html
bmcp = sys.argv[1]; bad = 0
for path in sys.argv[2:]:
    raw = open(path, 'rb').read()
    r = subprocess.run([bmcp, 'html2md'], input=raw, capture_output=True)
    out = r.stdout.decode('utf-8', 'replace')
    t = html.fromstring(raw)
    for e in t.xpath('//script|//style|//noscript|//template'): e.drop_tree()
    vis = len(re.sub(r'\s+', ' ', t.text_content()))
    expected = [''.join(e.itertext()).rstrip() for e in t.xpath('//*[starts-with(@id,"LC")]')]
    expected = [l for l in expected if l.strip()]
    name = path.split('/')[-1]
    if not expected:
        print(f'{name}: n/a (no code lines), visible chars (lxml) {vis}, converter exit {r.returncode}'); continue
    fences = [i for i, l in enumerate(out.split('\n')) if l.startswith('```')]
    lines = out.split('\n')
    block = [l.rstrip() for l in lines[fences[0] + 1:fences[1]] if l.strip()] if len(fences) >= 2 else []
    ok = r.returncode == 0 and block == expected
    gutter = sum(1 for l in lines if re.fullmatch(r'\d+', l.strip()))
    bad += 0 if ok and gutter == 0 else 1
    print(f'{name}: visible chars (lxml) {vis}, expected code lines {len(expected)}, in the code block {len(block)}, identical and in order: {ok}, digit-only lines outside code: {gutter}, converter exit {r.returncode}')
sys.exit(1 if bad else 0)
