#!/usr/bin/env python3
"""Round 2 page selection. No human picks a page: this script applies the rule in docs/research/fetch-benchmark-rules.md
(section "Round 2") to public lists read on the day it is run, and records every list snapshot and every skipped candidate.
usage: python3 -I select.py OUTDIR      (needs curl; writes OUTDIR/pages/rNN.html, OUTDIR/corpus.json,
       OUTDIR/selection_log.json and OUTDIR/lists/*.json)
It never prints or reads page text beyond counting visible words."""
import json, os, re, subprocess, sys, hashlib, urllib.parse
UA = 'Mozilla/5.0 (compatible; corpus-builder)'
OUT = os.path.abspath(sys.argv[1]); os.makedirs(OUT + '/pages', exist_ok=True); os.makedirs(OUT + '/lists', exist_ok=True)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
import truth_gen as T
T.R = OUT + '/'   # truth_gen reads pages/NN.html below T.R
ROUND1 = json.load(open(os.path.join(HERE, '..', 'manifest.json')))
def reg(host):
    p = host.lower().split('.'); return '.'.join(p[-2:])
EXCLUDED = {reg(urllib.parse.urlsplit(p['url']).hostname) for p in ROUND1['pages']} - {'github.com'}
EXCLUDED |= {'github.com'}  # github.com is handled by its own source only (never from the news list)

def curl(url, out=None, maxsz=2_500_000):
    args = ['curl', '-sSL', '--max-time', '30', '--max-filesize', str(maxsz), '--max-redirs', '5', '-A', UA,
            '-w', '%{http_code} %{content_type} %{url_effective}', '-o', out or '-', url]
    r = subprocess.run(args, capture_output=True)
    meta = r.stdout.decode('utf8', 'replace') if out else r.stdout.decode('utf8', 'replace')
    return r
def getjson(url, name):
    r = subprocess.run(['curl', '-sSL', '--max-time', '30', '-A', UA, url], capture_output=True)
    open(f'{OUT}/lists/{name}.json', 'wb').write(r.stdout)
    return json.loads(r.stdout)

LOG = []
PAGES = []
SEEN_HOSTS = set()
def try_page(cat, url, unique_host=True):
    host = reg(urllib.parse.urlsplit(url).hostname or '')
    if host in EXCLUDED and not (cat == 'github'):
        LOG.append(dict(url=url, cat=cat, skip='excluded round-1 site')); return False
    if unique_host and cat not in ('github',) and host in SEEN_HOSTS:
        LOG.append(dict(url=url, cat=cat, skip='host already used')); return False
    pid = 'r%02d' % (len(PAGES) + 1)
    f = f'{OUT}/pages/{pid}.html'
    r = subprocess.run(['curl', '-sSL', '--max-time', '30', '--max-filesize', '2500000', '--max-redirs', '5', '-A', UA,
                        '-w', '%{http_code}\t%{content_type}\t%{url_effective}', '-o', f, url], capture_output=True)
    if r.returncode != 0:
        LOG.append(dict(url=url, cat=cat, skip=f'curl exit {r.returncode} (timeout, size cap or transport error)'))
        if os.path.exists(f): os.remove(f)
        return False
    code, ctype, eff = (r.stdout.decode('utf8', 'replace').split('\t') + ['', '', ''])[:3]
    if code != '200' or 'html' not in ctype.lower() or not os.path.exists(f):
        LOG.append(dict(url=url, cat=cat, skip=f'status {code} type {ctype[:30]}')); return False
    raw = open(f, 'rb').read()
    txt = re.sub(r'(?is)<(script|style|noscript|template)\b.*?</\1>', ' ', raw.decode('utf8', 'replace'))
    words = len(re.sub(r'(?s)<[^>]+>', ' ', txt).split())
    if len(raw) < 3000 or words < 300:
        LOG.append(dict(url=url, cat=cat, skip=f'too small ({len(raw)} bytes, {words} words)')); os.remove(f); return False
    if reg(urllib.parse.urlsplit(eff).hostname or '') in EXCLUDED and cat != 'github':
        LOG.append(dict(url=url, cat=cat, skip='redirected to excluded site')); os.remove(f); return False
    ent = dict(id=pid, url=url, category=cat, status=200, bytes=len(raw))
    try:
        b = T.build(ent)   # plain lxml truth generator: JS-shell flag and snippet count
    except Exception as e:
        LOG.append(dict(url=url, cat=cat, skip='truth_gen failed: %s' % type(e).__name__)); os.remove(f); return False
    if b['js_dependent'] or len(b['must']) < 2:
        LOG.append(dict(url=url, cat=cat, skip='JS shell or fewer than 2 must snippets')); os.remove(f); return False
    if any(re.search('[\u00c3\u00c2][\u0080-\u00bf]', x) for x in b['must']):
        LOG.append(dict(url=url, cat=cat, skip='snippets show a charset mis-detection (mojibake)')); os.remove(f); return False
    PAGES.append(ent)
    SEEN_HOSTS.add(host); return True

def take(cat, cands, k, unique=True):
    got = 0
    for u in cands:
        if got >= k: break
        if try_page(cat, u, unique_host=unique): got += 1
    LOG.append(dict(cat=cat, wanted=k, got=got))

# 1. GitHub (3): top-starred repositories (not in round 1): root page, most-commented issue, README blob
repos = getjson('https://api.github.com/search/repositories?q=stars:%3E1000&sort=stars&order=desc&per_page=15', 'github_repos')
names = [i['full_name'] for i in repos['items'] if i['full_name'] not in ('psf/requests', 'python/cpython')]
gh = []
if names: gh.append('https://github.com/' + names[0])
if len(names) > 1:
    q = urllib.parse.quote(f'repo:{names[1]} is:issue')
    iss = getjson(f'https://api.github.com/search/issues?q={q}&sort=comments&order=desc&per_page=3', 'github_issues')
    gh += [i['html_url'] for i in iss.get('items', [])[:1]]
if len(names) > 2:
    info = getjson(f'https://api.github.com/repos/{names[2]}', 'github_repo3')
    gh.append(f"https://github.com/{names[2]}/blob/{info['default_branch']}/README.md")
for u in gh:
    if not try_page('github', u): LOG.append(dict(cat='github', note='github candidate failed (no substitute taken)', url=u))
# 2. news/blog (6): Hacker News top stories, in list order
top = getjson('https://hacker-news.firebaseio.com/v0/topstories.json', 'hn_top')[:120]
cands = []
for i in top:
    it = getjson(f'https://hacker-news.firebaseio.com/v0/item/{i}.json', f'hn_item_{i}')
    if it and it.get('url'): cands.append(it['url'])
    if len(cands) >= 60: break
take('news_blog', cands, 6)
# 3. docs (5): most-downloaded crates -> docs.rs root page, in list order
cr = getjson('https://crates.io/api/v1/crates?sort=downloads&per_page=40', 'crates')
take('docs', [f"https://docs.rs/{c['id']}/latest/{c['id'].replace('-', '_')}/" for c in cr['crates']], 5, unique=False)
# 4. forum_qa (2): newest topics (not pinned, >=3 posts) of discourse.ubuntu.com
fo = getjson('https://discourse.ubuntu.com/latest.json', 'discourse_latest')
take('forum_qa', [f"https://discourse.ubuntu.com/t/{t['slug']}/{t['id']}" for t in sorted(fo['topic_list']['topics'], key=lambda t: t['created_at'], reverse=True) if not t.get('pinned') and t.get('posts_count', 0) >= 3], 2, unique=False)
# 5. non-English news (up to 4, one per feed): first eligible article of each feed, in this fixed feed order
NON_EN = 0
for lang, feed in (('de', 'https://www.heise.de/rss/heise-atom.xml'), ('fr', 'https://www.lemonde.fr/rss/une.xml'),
                   ('ja', 'https://www.nhk.or.jp/rss/news/cat0.xml'), ('es', 'https://elpais.com/rss/elpais/portada.xml'),
                   ('de2', 'https://www.spiegel.de/schlagzeilen/index.rss'), ('it', 'https://www.ansa.it/sito/ansait_rss.xml'),
                   ('pt', 'https://feeds.folha.uol.com.br/emcimadahora/rss091.xml')):
    if NON_EN >= 4: break
    r = subprocess.run(['curl', '-sSL', '--max-time', '30', '-A', UA, feed], capture_output=True)
    open(f'{OUT}/lists/feed_{lang}.xml', 'wb').write(r.stdout)
    x = r.stdout.decode('utf8', 'replace')
    items = re.findall(r'(?s)<(item|entry)\b.*?</\1>', x) and [m.group(0) for m in re.finditer(r'(?s)<(item|entry)\b.*?</\1>', x)]
    c = []
    for it in items or []:
        m = re.search(r'<link[^>]*href="(https?://[^"]+)"', it) or re.search(r'<link>\s*(?:<!\[CDATA\[)?\s*(https?://[^<\s\]]+)', it)
        if m: c.append(m.group(1))
    LOG.append(dict(cat='non_english', feed=lang, returncode=r.returncode, bytes=len(r.stdout), candidates=len(c)))
    c = [u for u in c if len(urllib.parse.urlsplit(u).path.strip('/')) > 3 and not u.endswith(('.xml', '.rss'))]
    got = 0
    for u in c[:30]:
        if try_page('non_english', u, unique_host=False): got = 1; NON_EN += 1; break
    LOG.append(dict(cat='non_english', lang=lang, got=got))
# fail closed on any shortfall: the protocol needs 3 GitHub pages and 20 pages in total
n_gh = sum(1 for p in PAGES if p['category'] == 'github')
if n_gh < 3 or len(PAGES) != 20:
    LOG.append(dict(error='quota not met', github=n_gh, total=len(PAGES)))
    json.dump(dict(log=LOG), open(OUT + '/selection_log.json', 'w'), indent=1)
    sys.exit('quota not met: github=%d total=%d' % (n_gh, len(PAGES)))
json.dump(dict(pages=PAGES), open(OUT + '/corpus.json', 'w'), indent=1)
import time
json.dump(dict(run_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), excluded_sites=sorted(EXCLUDED), log=LOG), open(OUT + '/selection_log.json', 'w'), indent=1)
print(len(PAGES), 'pages'); [print(p['id'], p['category'], p['url']) for p in PAGES]
