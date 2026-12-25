#!/usr/bin/env python3
"""Score converter outputs against manifest.json (rules: docs/research/fetch-benchmark-rules.md).
Each OUTDIR holds NN.md per page id. JS-dependent pages are excluded from means and from the go-rule (reported separately).
Failed/empty outputs count as recall 0, noise 1, structure 0 and stay in the size median."""
import json, re, sys, os, html, unicodedata, argparse, statistics as st
from urllib.parse import urljoin, unquote
HERE = os.path.dirname(os.path.abspath(__file__))
EPS = 1e-9
NAN = float('nan')

LINK = re.compile(r'!?\[([^\]]*)\]\(((?:[^()\s]|\([^()]*\))*)(?:\s+"[^"]*")?\)')

def fold(s):
    s = unicodedata.normalize('NFC', html.unescape(s))
    s = s.replace('\u00a0', ' ').replace('\u2019', "'").replace('\u2018', "'").replace('\u201c', '"').replace('\u201d', '"')
    return s

def norm(s):
    s = fold(s)
    s = LINK.sub(r'\1', s)
    s = re.sub(r'(?m)^[ \t]*(?:>[ \t]*)+', '', s)                 # blockquote markers at line start
    s = re.sub(r'(?m)^[ \t]*(?:[-*+]|\d+[.)])[ \t]+', '', s)      # list markers at line start
    s = re.sub(r'\\(.)', r'\1', s)
    s = re.sub(r'[*_`#>\[\]|~\\]', '', s)
    return re.sub(r'\s+', ' ', s).casefold().strip()

def is_error(raw):
    t = raw.strip()
    return (not t) or t.startswith('ERROR') or t.startswith('<error>')

def code_regions(raw):
    """fenced code blocks only (``` or ~~~); indented code does not count"""
    regions = []; fence = None; cur = []
    for l in raw.split('\n'):
        m = re.match(r'^\s{0,3}(`{3,}|~{3,})', l)
        if fence is None and m: fence = m.group(1)[0]; cur = []; continue
        if fence is not None:
            if re.match(r'^\s{0,3}' + re.escape(fence) + r'{3,}\s*$', l): regions.append('\n'.join(cur)); fence = None
            else: cur.append(l)
    if fence is not None: regions.append('\n'.join(cur))
    return regions

def wsc(s): return re.sub(r'\s+', ' ', fold(s)).strip()

def check_struct(c, raw, base):
    t = c['type']; lines = raw.split('\n')
    if t == 'heading':
        want = norm(c['text']); lv = c['level']
        for l in lines:
            m = re.match(r'^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$', l)
            if m and len(m.group(1)) == lv and want in norm(m.group(2)): return True
        # setext
        if lv in (1, 2):
            ch = '=' if lv == 1 else '-'
            for i in range(1, len(lines)):
                if re.match(r'^\s{0,3}' + re.escape(ch) + r'{2,}\s*$', lines[i]) and want in norm(lines[i - 1]) and lines[i - 1].strip(): return True
        return False
    if t == 'link':
        want = norm(c['text']); hrefs = {c['href'], urljoin(base, c['href'])}
        hrefs |= {unquote(h) for h in hrefs}
        for m in LINK.finditer(raw):
            if m.group(0).startswith('!'): continue
            h = m.group(2).strip('<>')
            if (h in hrefs or unquote(h) in hrefs or urljoin(base, h) in hrefs) and want in norm(m.group(1)): return True
        return False
    if t == 'code':
        want = wsc(c['text'])
        return any(want in wsc(r) for r in code_regions(raw))
    if t == 'table':
        want = [norm(x) for x in c['cells'] if norm(x)]
        for l in lines:
            if l.count('|') < 2: continue
            cells = [norm(x) for x in re.split(r'(?<!\\)\|', LINK.sub(r'\1', l.strip().strip('|')))]
            i = 0
            for x in cells:
                if i < len(want) and x == want[i]: i += 1
            if i == len(want): return True
        return False
    if t == 'list':
        want = norm(c['text'])
        for l in lines:
            m = re.match(r'^\s*(?:[-*+]|\d+[.)])\s+(.*)$', l)
            if m and want in norm(m.group(1)): return True
        return False
    return False

def page_scores(entry, raw):
    must, noise, struct = entry['must'], entry['noise'], entry['structure']
    err = is_error(raw)
    o = '' if err else norm(raw)
    rec = (NAN if not must else (0.0 if err else sum(norm(s) in o for s in must) / len(must)))
    noi = (NAN if entry['noise'] is None else (1.0 if err else sum(norm(s) in o for s in noise) / len(noise)))
    stc = (NAN if not struct else (0.0 if err else sum(check_struct(c, raw, entry['url']) for c in struct) / len(struct)))
    return rec, noi, stc, err

def mean(x):
    x = [a for a in x if a == a]; return sum(x) / len(x) if x else NAN
def med(x):
    x = [a for a in x if a == a]; return st.median(x) if x else NAN
def f(x): return '  -  ' if x != x else f'{x:5.2f}'

def readb(p):
    b = open(p, 'rb').read()
    return b.decode('utf8', 'replace'), len(b)

def run(d, man, split='all', required=False):
    rows = []
    for e in man['pages']:
        p = os.path.join(d, e['id'] + '.md')
        if split != 'all' and e['split'] != split: continue
        if required and not os.path.exists(p):
            sys.exit('baseline output missing: ' + p + ' (a half-empty baseline would make the go-rule meaningless)')
        raw, b = readb(p) if os.path.exists(p) else ('', 0)
        rec, noi, stc, err = page_scores(e, raw)
        rows.append(dict(id=e['id'], type=e['type'], split=e['split'], js=e['js_dependent'], rec=rec, noi=noi, stc=stc, size=b, err=err))
    return rows

def agg(rows):
    return dict(n=len(rows), rec=mean(r['rec'] for r in rows), noi=mean(r['noi'] for r in rows), stc=mean(r['stc'] for r in rows),
                size=med(r['size'] for r in rows))

def report(name, rows):
    print('==', name)
    print('id  type         split   js  recall noise struct   bytes  err')
    for r in rows:
        print(f"{r['id']}  {r['type'][:11]:11s}  {r['split'][:7]:7s} {'JS' if r['js'] else '  '}  {f(r['rec'])}  {f(r['noi'])} {f(r['stc'])} {r['size']:8d}  {'E' if r['err'] else ''}")
    sc = [r for r in rows if not r['js']]
    print('-- means over non-JS pages (n=%d); JS pages (%d) reported above only' % (len(sc), len(rows) - len(sc)))
    print('group         n  recall noise struct  median_bytes')
    groups = [('ALL', sc), ('dev', [r for r in sc if r['split'] == 'dev']), ('heldout', [r for r in sc if r['split'] == 'heldout'])]
    for sp, tag in (('heldout', 'h/'), ('dev', 'd/')):
        for t in sorted({r['type'] for r in sc}):
            groups.append((tag + t, [r for r in sc if r['type'] == t and r['split'] == sp]))
    for g, rs in groups:
        if not rs: continue
        a = agg(rs); print(f"{g:22s} {a['n']:2d}  {f(a['rec'])}  {f(a['noi'])} {f(a['stc'])} {a['size']:9.0f}")
    nerr = [r['id'] for r in sc if r['err']]
    if nerr: print('note: failed/empty outputs kept in the size median:', nerr)
    js = [r for r in rows if r['js']]
    if js: print('JS pages (report only): ' + ', '.join(f"{r['id']}(noise={f(r['noi']).strip()},bytes={r['size']})" for r in js))
    print()

def go(rows, base, perpage=False):
    ho = lambda rs: [r for r in rs if r['split'] == 'heldout' and not r['js']]
    X, B = ho(rows), ho(base)
    if not X: print('-- go-rule: no held-out pages in this selection\n'); return
    ax, ab = agg(X), agg(B)
    print(f'-- go-rule on held-out non-JS pages (n={len(X)}), ours vs baseline')
    d_rec, d_noi, d_stc = ax['rec'] - ab['rec'], ax['noi'] - ab['noi'], ax['stc'] - ab['stc']
    r1 = d_rec >= -0.05 - EPS and d_noi <= 0.05 + EPS and d_stc >= -0.10 - EPS
    print(f"1 means: recall {ax['rec']:.3f} vs {ab['rec']:.3f} (d={d_rec:+.3f}, need >=-0.05); noise {ax['noi']:.3f} vs {ab['noi']:.3f} (d={d_noi:+.3f}, need <=+0.05); structure {ax['stc']:.3f} vs {ab['stc']:.3f} (d={d_stc:+.3f}, need >=-0.10) -> {'PASS' if r1 else 'FAIL'}")
    bad_types = []
    for t in sorted({r['type'] for r in X}):
        x = mean(r['rec'] for r in X if r['type'] == t); b = mean(r['rec'] for r in B if r['type'] == t)
        if x - b < -0.25 - EPS: bad_types.append((t, x, b))
    bx = {r['id']: r for r in B}
    big = [r['id'] for r in X if r['rec'] == r['rec'] and bx[r['id']]['rec'] == bx[r['id']]['rec'] and r['rec'] - bx[r['id']]['rec'] <= -0.5 + EPS]
    r2 = not bad_types and len(big) <= 2
    print(f"2 types/pages: types >0.25 below: {[(t, round(x, 2), round(b, 2)) for t, x, b in bad_types] or 'none'}; pages >=0.5 below: {len(big)} {big} (max 2) -> {'PASS' if r2 else 'FAIL'}")
    if ab['size'] == 0: ratio = 1.0 if ax['size'] == 0 else float('inf')
    else: ratio = ax['size'] / ab['size']
    r3_old = ratio <= 1.25 + EPS
    # round-2 size rule: median over pages of (our bytes / baseline bytes), only pages where the baseline's recall is 1.0
    pr = sorted(r['size'] / bx[r['id']]['size'] for r in X if bx[r['id']]['rec'] == 1.0 and bx[r['id']]['size'] > 0)
    pmed = (pr[len(pr) // 2] if len(pr) % 2 else (pr[len(pr) // 2 - 1] + pr[len(pr) // 2]) / 2) if pr else float('inf')
    r3_new = pmed <= 1.25 + EPS
    print(f"3a size (old rule: median of sizes ratio): median {ax['size']:.0f} vs {ab['size']:.0f} bytes, ratio {ratio:.2f} (max 1.25) -> {'PASS' if r3_old else 'FAIL'}{'' if not perpage else ' (informational)'}")
    print(f"3b size (per-page median ratio, baseline recall 1.0, n={len(pr)}): {pmed:.2f} (max 1.25) -> {'PASS' if r3_new else 'FAIL'}{'' if perpage else ' (informational)'}")
    r3 = r3_new if perpage else r3_old
    print('4 performance: not measurable here (needs the running spike)')
    print(f"rules 1-3: {'ALL PASS' if r1 and r2 and r3 else 'FAIL'}\n")

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('outdirs', nargs='+', metavar='OUTDIR', help='directories with NN.md converter outputs')
    ap.add_argument('--baseline', metavar='OUTDIR', help='baseline outputs; enables the go-rule evaluation (rules 1-3) of each OUTDIR vs baseline')
    ap.add_argument('--manifest', default=os.path.join(HERE, 'manifest.json'), help='manifest path (default: manifest.json next to this script)')
    ap.add_argument('--rule3', choices=['median-of-sizes', 'per-page'], default='median-of-sizes', help='size rule used for the verdict (round 1: median-of-sizes; round 2: per-page); both are always printed')
    ap.add_argument('--split', choices=['dev', 'heldout', 'all'], default='dev', help='pages to score (default: dev)')
    a = ap.parse_args()
    if a.split != 'dev': print('held-out scoring: record the commit; score once')
    man = json.load(open(a.manifest))
    brows = run(a.baseline, man, a.split, required=True) if a.baseline else None
    for d in a.outdirs:
        rows = run(d, man, a.split); report(d, rows)
        if brows is not None and os.path.abspath(d) != os.path.abspath(a.baseline): go(rows, brows, a.rule3 == 'per-page')

if __name__ == '__main__': main()
