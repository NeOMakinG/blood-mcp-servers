#!/usr/bin/env python3
"""Build manifest.json (and manifest.public.json) from saved pages with a plain lxml parse.
No converter output is read.

usage: python3 -I truth_gen.py CORPUS_DIR
CORPUS_DIR contains pages/NN.html, corpus.json (id,url,category,status per page) and blocked.json.
It writes CORPUS_DIR/manifest.json and CORPUS_DIR/manifest.public.json. Needs lxml.
If CORPUS_DIR is omitted, the parent directory of this script is used."""
import json, re, hashlib, unicodedata, os, sys, html as htmlmod
import lxml.html
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'
if __name__ == '__main__' and len(sys.argv) > 1:
    if sys.argv[1] in ('-h', '--help'): print(__doc__); sys.exit(0)
    R = os.path.abspath(sys.argv[1]) + '/'

DROP_TAGS = {'script', 'style', 'noscript', 'template', 'nav', 'footer', 'aside', 'header'}
NOISE_TAGS = {'nav', 'footer', 'aside', 'header'}
DROP_RE = re.compile(r'(?<![a-z])(nav|menu|footer|sidebar|cookie|banner|comment-form)', re.I)
BLOCK_SET = {'p', 'li', 'td', 'th', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'table', 'ul', 'ol', 'dl', 'blockquote', 'div', 'section', 'pre', 'tr'}
CAND_TAGS = {'p', 'li', 'td', 'th', 'h1', 'h2', 'h3', 'h4'}
INLINE = {'a', 'span', 'b', 'i', 'em', 'strong', 'small', 'abbr', 'sup', 'sub', 'code', 'img', 'br', 'u', 'mark', 'time', 'cite', 'bdi'}
SKIPHEAD = re.compile(r'^\s*(references|external links|see also|notes|further reading|bibliography)\b', re.I)
# page-specific must exclusions (class/id of the block or an ancestor; block text). Chosen from reviewer feedback on the
# saved HTML, not from converter output. Applying them globally would remove legitimate content on other pages
# (GitHub issue bodies sit in 'comment-body', docs pages discuss 'errors', ...).
CIT = r'reference|cite|citation|mw-cite|archive'
PAGE_EXCL = {
    '05': (r'comment|reply|byline|posted', None),
    '17': (None, r'loading|error|reload|sign in'),
    '26': (CIT, r'アーカイブ|閲覧|Archived|Retrieved'),
    '27': (CIT, r'Abgerufen|Archiviert|archive'),
}
NOISE_ANCESTORS = {'article', 'main', 'blockquote'}
SHELL_IDS = {'root', 'app', '__next', '__nuxt', 'react-root'}
SHELL_CLS = {'root', 'app', 'todoapp'}
SENT = '\x00'
BADCH = re.compile(r'[\\|\x00\u200b-\u200f\u00ad\ufeff]')

def sha(s): return hashlib.sha256(s.encode() if isinstance(s, str) else s).hexdigest()
def ws(s): return re.sub(r'\s+', ' ', s.replace('\xa0', ' ')).strip()
def nz(s):
    s = unicodedata.normalize('NFC', htmlmod.unescape(s)).replace('\xa0', ' ')
    s = s.replace('\u2019', "'").replace('\u2018', "'").replace('\u201c', '"').replace('\u201d', '"')
    return ws(s).casefold()

def has_cls(e):
    v = (e.get('class') or '') + ' ' + (e.get('id') or '')
    return bool(DROP_RE.search(v.replace('navigation-not-searchable', '')))

def text_of(e, keep_nl=False):
    out = []
    def rec(x):
        if not isinstance(x.tag, str): return
        if x.tag in ('script', 'style'): return
        if x.tag in ('sup', 'sub'): out.append(SENT)
        elif x.tag == 'br': out.append('\n' if keep_nl else ' ')
        else:
            if x.text: out.append(x.text)
            for c in x: rec(c)
        if x.tail: out.append(x.tail)
    if e.text: out.append(e.text)
    for c in e: rec(c)
    t = ''.join(out)
    return t.replace('\xa0', ' ') if keep_nl else ws(t)

def is_cjk_page(t):
    cj = sum(1 for c in t if '\u3040' <= c <= '\u30ff' or '\u4e00' <= c <= '\u9fff')
    return cj > 0.3 * max(1, len(t.replace(' ', '')))

def pick_region(doc):
    for xp in ('//main', '//*[@role="main"]'):
        r = doc.xpath(xp)
        if r: return [r[0]]
    r = doc.xpath('//article')
    if r:
        top = [a for a in r if not any(p.tag == 'article' for p in a.iterancestors())]
        return top
    b = doc.xpath('//body')
    return [b[0] if b else doc]

def strip_noise(root_list, doc):
    """remove dropped elements in place, return list of (dropped element text candidates) from nav/footer/aside/header/cookie/sidebar elements"""
    roots = set(root_list)
    dropped = []
    for e in list(doc.iter()):
        if not isinstance(e.tag, str): continue
        if e.getparent() is None or e in roots or e.tag in ('html', 'body'): continue
        if e.tag in DROP_TAGS or has_cls(e) or 'editsection' in (e.get('class') or ''):
            dropped.append(e)
    return dropped

def noise_candidates(doc, roots):
    rootset = set(roots)
    cands = []
    for e in doc.iter():
        if not isinstance(e.tag, str): continue
        if e in rootset or e.tag in ('html', 'body'): continue
        if e.tag in NOISE_TAGS or has_cls(e):
            if e.tag in ('script', 'style', 'noscript', 'template'): continue
            # page-level only: not nested in article/main/blockquote/[role=main] or inside the chosen region
            if any(a.tag in NOISE_ANCESTORS or a.get('role') == 'main' or a in rootset for a in e.iterancestors()): continue
            for x in [e] + list(e.iterdescendants()):
                if not isinstance(x.tag, str) or x.tag in ('script', 'style', 'noscript', 'template'): continue
                if any(isinstance(c.tag, str) for c in x): continue  # single text node: leaf elements only, never fused across elements
                t = text_of(x)
                if 6 <= len(t) <= 70 and re.search(r'[A-Za-z\u00c0-\u9fff]{3}', t) and not BADCH.search(t) and not re.search(r'[*_\[\]#<>`~(){}]', t):
                    cands.append(t)
    seen = set(); out = []
    for t in cands:
        if nz(t) not in seen: seen.add(nz(t)); out.append(t)
    return out

def remove_dropped(roots, doc):
    rootset = set(roots)
    total = sum(len(text_of(r).split()) for r in roots) or 1
    for e in list(doc.iter()):
        if not isinstance(e.tag, str): continue
        if e in rootset or e.tag in ('html', 'body') or e.getparent() is None: continue
        if e.tag in DROP_TAGS or has_cls(e) or 'editsection' in (e.get('class') or ''):
            if e.tag not in DROP_TAGS and len(text_of(e).split()) > 0.4 * total: continue  # class match wraps the content itself
            tail = e.tail
            p = e.getparent()
            # keep tail text
            prev = e.getprevious()
            if tail:
                if prev is not None: prev.tail = (prev.tail or '') + tail
                else: p.text = (p.text or '') + tail
            p.remove(e)

def walk(roots):
    """doc-order list of ('h',level,text,el) / ('b',tag,text,el) honoring the skip-sections rule; returns kept items"""
    items = []; skip_level = None
    def rec(e):
        nonlocal skip_level
        if not isinstance(e.tag, str): return
        t = e.tag
        if t in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
            lv = int(t[1]); txt = text_of(e)
            if skip_level is not None and lv <= skip_level and not SKIPHEAD.match(txt): skip_level = None
            if SKIPHEAD.match(txt): skip_level = lv if skip_level is None else min(skip_level, lv)
            if skip_level is None and t in ('h1', 'h2', 'h3', 'h4'): items.append(('h', lv, txt, e))
            return
        if skip_level is None:
            if t == 'pre': items.append(('pre', 0, text_of(e, True), e)); return
            if t in ('p', 'li', 'td', 'th'):
                if not any(d.tag in BLOCK_SET for d in e.iterdescendants() if isinstance(d.tag, str)):
                    items.append(('b', t, text_of(e), e)); return
            if t == 'code' and not any(a.tag in ('pre', 'p', 'li', 'td', 'th') for a in e.iterancestors()):
                items.append(('code', 0, text_of(e, True), e)); return
        for c in e: rec(c)
    for r in roots: rec(r)
    return items

def windows(words, lo, hi, line_ok=True):
    for n in range(lo, hi + 1):
        for i in range(len(words) - n + 1):
            yield i, n

def choose_window(text, blk_kind, cjk, seed):
    """return a verbatim snippet or None"""
    if blk_kind in ('pre', 'code'):
        units = [l for l in text.split('\n') if l.strip()]
    else:
        units = [text]
    cands = []
    for u in units:
        if cjk:
            u = ws(u)
            for L in (24, 28, 32):
                for i in range(0, max(0, len(u) - L) + 1):
                    s = u[i:i + L]
                    if len(s) == L and not BADCH.search(s) and re.search(r'[\u3040-\u9fff]', s[0]) and re.search(r'[\u3040-\u9fff]', s[-1]):
                        cands.append(s)
        else:
            w = u.split()
            for n in (6, 7, 8, 9, 10, 11, 12):
                for i in range(len(w) - n + 1):
                    s = ' '.join(w[i:i + n])
                    if BADCH.search(s): continue
                    if not re.search(r'\w', w[i]) or not re.search(r'\w', w[i + n - 1]): continue
                    cands.append(s)
    if not cands: return None
    # deterministic spread: hash picks, skipping windows starting at the block's very first word
    h = int(sha(seed + text)[:8], 16)
    inner = [c for c in cands if text.find(c) > 0] or cands
    return inner[h % len(inner)]

def shell_signature(doc, raw):
    """empty app-root container or a noscript asking for JavaScript"""
    for e in doc.iter():
        if not isinstance(e.tag, str) or e.tag in ('html', 'body', 'head', 'script', 'style'): continue
        i = (e.get('id') or '').lower(); cl = set((e.get('class') or '').lower().split())
        if (i in SHELL_IDS or cl & SHELL_CLS) and not any(isinstance(c.tag, str) for c in e) and not (e.text or '').strip():
            return f"empty <{e.tag}> id={i or None} class={sorted(cl & SHELL_CLS) or None}"
    for n in doc.iter('noscript'):
        t = n.text_content() if n.text is None or n.text.strip() == '' else n.text
        if re.search(r'enable javascript|requires javascript|javascript (is|must be) (required|enabled)|you need to enable', t or '', re.I) and len((t or '').split()) < 40:
            return 'noscript asks for JavaScript'
    return None

def build(page):
    pid, url = page['id'], page['url']
    raw = open(R + f'pages/{pid}.html', 'rb').read()
    ent = dict(id=pid, url=url, type=page['category'], status=page['status'], sha256=sha(raw), bytes=len(raw))
    head = raw[:3000].lower()
    plain = (b'<html' not in head and b'<body' not in head and b'<!doctype' not in head)
    if plain:
        return build_plain(ent, raw)
    doc = lxml.html.fromstring(raw)
    roots = pick_region(doc)
    noise_pool = noise_candidates(doc, roots)
    pre_text = ' '.join(text_of(r) for r in roots).replace(SENT, ' ')  # region text before dropping (includes link text)
    words = len(pre_text.split())
    remove_dropped(roots, doc)
    maintext = ' '.join(text_of(r) for r in roots)
    ent['main_words'] = words
    sig = shell_signature(doc, raw) if words < 300 else None
    ent['js_dependent'] = words < 300 and sig is not None
    if words < 300: print(f"  [{pid}] words={words} shell signature: {sig}")
    items = walk(roots)
    cjk = is_cjk_page(maintext)
    minw = 8
    if len([1 for k, a, t, e in items if k == 'b']) < 8 and words >= 300 and not ent['js_dependent']:
        # no p/li structure (e.g. <br><br> paragraphs): split the region text on blank lines
        for r in roots:
            for chunk in re.split(r'\n\s*\n', text_of(r, True)):
                items.append(('b', 'p', ws(chunk), r))
    xc, xt = PAGE_EXCL.get(pid, (None, None))
    xc = re.compile(xc, re.I) if xc else None; xt = re.compile(xt, re.I) if xt else None
    def excluded(t, e):
        if xt and xt.search(t): return True
        if xc:
            for x in [e] + list(e.iterancestors()):
                if x in roots: break
                if isinstance(x.tag, str) and xc.search((x.get('class') or '') + ' ' + (x.get('id') or '')): return True
        return False
    blocks = []; ex_blocks = []
    for k, a, t, e in items:
        if k == 'h': ok = (len(t) >= 24 if cjk else len(t.split()) >= minw)
        elif k in ('pre', 'code'): ok = any((len(l.split()) >= minw) for l in t.split('\n'))
        else: ok = (len(t) >= 40 if cjk else len(t.split()) >= minw)
        if ok: (ex_blocks if excluded(t, e) else blocks).append((k, a, t, e))
    # must
    must = []
    if not ent['js_dependent']:
        used = set()
        for pct in (0.15, 0.40, 0.65, 0.80):
            idx = int(len(blocks) * pct)
            for j in range(idx, len(blocks)):
                if j in used: continue
                k, a, t, e = blocks[j]
                s = choose_window(t, k, cjk, url)
                if s and s not in must and s in ws(t.replace('\n', ' ')) or (s and k in ('pre', 'code')):
                    must.append(s); used.add(j); break
    if not ent['js_dependent'] and len(must) < 4:
        # short page: take further non-overlapping windows from the already used / remaining blocks
        for k, a2, t, e in blocks:
            if len(must) >= 4: break
            if k in ('pre', 'code'): continue
            for m in list(must):
                pos = t.find(m)
                if pos < 0: continue
                rest = [t[:pos], t[pos + len(m):]]
                for r in rest:
                    if len(must) >= 4: break
                    s2 = choose_window(r, 'b', cjk, url)
                    if s2 and s2 not in must and len(s2.split()) >= 6: must.append(s2)
    ent['must'] = must
    ent['_nblocks'] = len(blocks)
    # noise
    mt = nz(' '.join(t for k, a, t, e in items).replace(SENT, ' '))
    mt_all = nz(maintext.replace(SENT, ' ')) + ' ' + nz(pre_text)
    title = nz(' '.join(doc.xpath('//title/text()')))
    vis = raw.decode('utf8', 'replace')
    vis = re.sub(r'(?is)<(script|style|noscript|template)\b.*?</\1>', '', vis)
    vis = nz(re.sub(r'(?s)<[^>]+>', '', vis))
    pool = [c for c in noise_pool if nz(c) in vis and nz(c) not in mt and nz(c) not in mt_all and nz(c) not in nz(pre_text) and nz(c) not in title
            and not any(nz(c) in nz(m) or nz(m) in nz(c) for m in must)]
    if len(pool) >= 3:
        pos = [int(len(pool) * f) for f in (0.15, 0.5, 0.85)]
        sel = []
        for p in pos:
            while p < len(pool) and any(nz(pool[p]) in nz(x) or nz(x) in nz(pool[p]) for x in sel): p += 1
            if p >= len(pool):
                p = 0
                while p < len(pool) and any(nz(pool[p]) in nz(x) or nz(x) in nz(pool[p]) for x in sel): p += 1
            if p < len(pool): sel.append(pool[p])
        ent['noise'] = sel if len(sel) == 3 else None
    else: ent['noise'] = None
    # structure
    ent['structure'] = structure(items, url, cjk, roots, ent['js_dependent'])
    return ent

SPECIAL = re.compile(r'[\\|\x00\[\]`*_#<>~]')

def structure(items, url, cjk, roots, js):
    if js: return []
    cand = {}
    hs = [(a, t) for k, a, t, e in items if k == 'h' and 2 <= len(t.split()) <= 10 and not SPECIAL.search(t) and not re.search(r'[¶#]$', t)
          and not SENT in t and a >= 1]
    if hs:
        a, t = hs[int(len(hs) * 0.4)]
        cand['heading'] = dict(type='heading', text=t, level=a)
    links = []
    for k, a, t, e in items:
        if k == 'b' and a in ('p', 'li', 'td'):
            for x in e.iter('a'):
                h = (x.get('href') or '').strip(); tx = text_of(x)
                if not h or h.startswith(('#', 'javascript:', 'mailto:')) or not (3 <= len(tx) <= 60) or SPECIAL.search(tx) or SENT in tx: continue
                if re.search(r'[()\s<>"]', h) or not re.search(r'[A-Za-z\u00c0-\u9fff]{2}', tx): continue
                links.append(dict(type='link', text=tx, href=h))
    if links: cand['link'] = links[int(len(links) * 0.5)]
    pres = []
    for k, a, t, e in items:
        if k == 'pre':
            lines = [l for l in t.split('\n') if l.strip()]
            if lines and len(lines[0].strip()) >= 8 and '\x00' not in lines[0] and '\\' not in lines[0]:
                pres.append(dict(type='code', text=ws(lines[0])))
    if pres: cand['code'] = pres[len(pres) // 3]
    for r in roots:
        for tb in r.iter('table'):
            if any(d.tag == 'table' for d in tb.iterdescendants()) or any(a.tag == 'table' for a in tb.iterancestors()): continue
            tr = next(tb.iter('tr'), None)
            if tr is None: continue
            cells = [text_of(c) for c in tr if isinstance(c.tag, str) and c.tag in ('td', 'th')]
            if len(cells) >= 2 and sum(1 for c in cells if c) >= 2 and all(len(c.split()) <= 8 and not SPECIAL.search(c) and '…' not in c for c in cells) \
               and any(re.search(r'[A-Za-z\u00c0-\u9fff]{2}', c) for c in cells):
                if any(d.tag in ('p', 'ul', 'ol', 'div', 'pre') for c in tr for d in c.iterdescendants() if isinstance(d.tag, str)): continue
                cand['table'] = dict(type='table', cells=cells[:6]); break
        if 'table' in cand: break
    lis = []
    for k, a, t, e in items:
        if k == 'b' and a == 'li':
            w = t.split()
            if 2 <= len(w) and not SPECIAL.search(t) and SENT not in t and not t.startswith('\u2191'):
                lis.append(dict(type='list', text=' '.join(w[:10])))
    if lis: cand['list'] = lis[int(len(lis) * 0.5)]
    order = ['heading', 'link', 'code', 'table', 'list']
    have = [k for k in order if k in cand]
    if len(have) > 4:
        drop = have[int(sha(url)[:4], 16) % len(have)]
        have.remove(drop)
    return [cand[k] for k in have]

def build_plain(ent, raw):
    txt = raw.decode('utf-8', 'replace').replace('\r\n', '\n')
    ent['js_dependent'] = len(txt.split()) < 300
    ent['main_words'] = len(txt.split())
    blocks = []; stop = False
    for b in re.split(r'\n\s*\n', txt):
        if re.match(r'^\s*\d+(\.\d+)*\.?\s+(references|bibliography|further reading)\s*$', b.split('\n')[0], re.I): stop = True
        if stop: break
        if '\f' in b or re.search(r'\[Page \d+\]|^RFC \d+\s', b, re.M) or '....' in b: continue
        t = ws(b)
        if len(t.split()) >= 8 and not re.match(r'^\d+(\.\d+)*\s', t[:12]): blocks.append(t)
    must = []; used = set()
    for pct in (0.15, 0.40, 0.65, 0.80):
        for j in range(int(len(blocks) * pct), len(blocks)):
            if j in used: continue
            s = choose_window(blocks[j], 'b', False, ent['url'])
            if s and s not in must: must.append(s); used.add(j); break
    ent.update(must=must, noise=None, structure=[], _nblocks=len(blocks))
    return ent

if __name__ == '__main__':
    corpus = json.load(open(R + 'corpus.json'))
    BLOCKED = json.load(open(R + 'blocked.json'))
    out = []
    for p in corpus['pages']:
        out.append(build(p))
    # split
    types = {}
    for e in out: types.setdefault(e['type'], []).append(e)
    order = sorted(out, key=lambda e: (int(sha(e['url'])[0], 16) % 2, sha(e['url'])))
    cnt = {t: 0 for t in types}; dev = set()
    for e in order:
        if len(dev) == 10: break
        t = e['type']
        if e['js_dependent']: continue
        if cnt[t] + 1 < len(types[t]):
            dev.add(e['id']); cnt[t] += 1
    for e in out: e['split'] = 'dev' if e['id'] in dev else 'heldout'
    split_rule = ("Order pages by (first hex digit of sha256(url) is odd, sha256(url) hex ascending), so even-first-digit pages come first. "
                  "Walk that order and assign 'dev' to a page when at least one other page of the same type would still remain (so every type with >=2 pages keeps >=1 held-out page), until 10 dev pages are chosen. All others are 'heldout'. JS-dependent pages are never dev. Single-page types are always held-out.")
    meta = dict(
        generated_by='tools/truth_gen.py (lxml plain parse; no converter output used)',
        rules=dict(
            region="first <main>, else first [role=main], else all top-level <article>, else <body>",
            dropped="script, style, noscript, template, nav, footer, aside, header, plus elements whose class/id contains nav|menu|footer|sidebar|cookie|banner|comment-form (and *editsection* spans)",
            blocks="leaf p/li/td/th, h1-h4, pre; >=8 whitespace words (>=40 chars when the main text is mostly CJK); blocks after a heading matching references|external links|see also|notes|further reading|bibliography are skipped until the next heading of the same or higher level",
            must="4 verbatim 6-12 word windows (24-32 characters for CJK pages), one at each of 15%, 40%, 65%, 80% of the block list; window within a block chosen by sha256 of url+block text; windows never contain sup/sub text or backslash/pipe; empty for JS-dependent pages",
            noise="3 verbatim strings (6-70 chars) from leaf-ish elements inside nav/footer/aside/header/cookie/sidebar-like elements, at 15%, 50%, 85% of the candidate list, absent from main text; null if fewer than 3 usable",
            structure="at most 4 of: heading (h1-h4 text+level), link (a in main p/li/td: text+href), code (first line of a pre), table (first row cells of a simple table), list (first <=10 words of a leaf li); if all 5 apply one is dropped by sha256(url)",
            js_dependent="amended: main-region visible text < 300 words AND the saved HTML has an app-root shell signature (an empty container with id root/app/__next/__nuxt/react-root or class root/app/todoapp, or a short <noscript> asking to enable JavaScript); only then flagged (no rendered check available); must is empty for these, they are report-only. A short page without such a signature is scored normally.",
            must_exclusions="page-specific, from reviewer feedback: page 05 (LWN) drops blocks whose class/id (or an ancestor's) contains comment|reply|byline|posted; page 17 drops blocks whose text matches loading|error|reload|sign in; pages 26 and 27 (ja/de Wikipedia) drop citation-like blocks (class/id containing reference|cite|citation|mw-cite|archive, or text with archive/retrieved markers in the page language). Not applied globally because that would remove legitimate content elsewhere",
            cjk_exception="pages whose main text is mostly CJK (ja.wikipedia, page 26) use 24-32 character windows instead of 6-12 words (Japanese has no word spaces) and need >=40 characters per block instead of >=8 words; the exclusions above still apply",
            noise_scope="noise strings come only from page-level nav/footer/aside/header/cookie/sidebar elements, never from such elements nested inside article/main/blockquote/[role=main] or inside the chosen region; each string is the full text of a single leaf element (no child elements), so never fused across elements; it must not occur anywhere in the main-region visible text (before dropping, link text included) or in the title",
            known_limits="page 15 (cpython issue 100000) has only two main-content blocks of >=8 words, so it carries 2 must snippets instead of 4; recall for it is a share of 2. Pages with noise null had fewer than 3 usable page-level boilerplate strings.",
            split=split_rule))
    for e in out: e.pop('_nblocks', None)
    man = dict(meta=meta, pages=out, blocked=BLOCKED)
    json.dump(man, open(R + 'manifest.json', 'w'), indent=1, ensure_ascii=False)
    json.dump(man, open(R + 'manifest.public.json', 'w'), indent=1, ensure_ascii=False)
    for e in out:
        print(e['id'], e['type'][:8], e['split'][:3], 'js' if e['js_dependent'] else '  ', e['main_words'], len(e['must']), 'noise' if e['noise'] else 'NONE', [s['type'] for s in e['structure']])
