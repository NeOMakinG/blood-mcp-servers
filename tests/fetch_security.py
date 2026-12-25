#!/usr/bin/env python3
"""Live attacker tests for `bmcp fetch`. usage: python3 tests/fetch_security.py PATH_TO_BMCP [--slow]
Starts local HTTP/HTTPS servers that behave like an attacker (redirects to metadata/loopback addresses, endless
bodies, gzip bombs, proxies, bad certificates) and checks what the server does. The local servers live on 127.0.0.1,
which the policy refuses; tests that need to reach them pass `--allow-address 127.0.0.1`, which allows exactly that
address and nothing else. Needs openssl for the certificate test. --slow adds the 30 s time-limit test."""
import subprocess, json, sys, threading, http.server, socketserver, ssl, os, tempfile, shutil, time, gzip, zlib, stat

BIN = os.path.abspath(sys.argv[1]); SLOW = '--slow' in sys.argv
TMP = tempfile.mkdtemp(prefix='fetchsec.', dir=os.environ.get('TMPDIR'))
fails = []; passed = 0
HITS = []; PROXY_HITS = []

def check(name, cond, detail=''):
    global passed
    if cond: passed += 1; print('ok  ', name)
    else: fails.append(name); print('FAIL', name, detail)

ENDLESS_SENT = [0]
class H(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *a): pass
    def do_GET(self):
        HITS.append((self.headers.get('Host'), self.path))
        p = self.path
        def send(code, body=b'', headers=(), ctype='text/html'):
            self.send_response(code)
            for k, v in headers: self.send_header(k, v)
            if code < 300 or code >= 400 or body: self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(len(body))); self.send_header('Connection', 'close'); self.end_headers()
            self.wfile.write(body)
        page = b'<html><body><main><h1>Hello</h1><p>' + b'word ' * 400 + b'</p></main></body></html>'
        if p == '/robots.txt': return send(200, b'User-agent: *\nDisallow: /private\nAllow: /private/ok\n', ctype='text/plain')
        if p.startswith('/redir/'):
            return send(302, headers=[('Location', p[len('/redir/'):].replace('~', '/'))])
        if p == '/loop': return send(302, headers=[('Location', '/loop')])
        if p == '/page': return send(200, page)
        if p.startswith('/private'): return send(200, page)
        if p == '/endless':
            self.send_response(200); self.send_header('Content-Type', 'text/plain'); self.send_header('Connection', 'close'); self.end_headers()
            try:
                chunk = b'x' * 65536
                while True: self.wfile.write(chunk); ENDLESS_SENT[0] += len(chunk)
            except Exception: return
        if p == '/gzipbomb':
            raw = gzip.compress(b'a' * (400 * 1024 * 1024), 9)
            return send(200, raw, headers=[('Content-Encoding', 'gzip')], ctype='text/plain')
        if p == '/slow':
            self.send_response(200); self.send_header('Content-Type', 'text/plain'); self.send_header('Connection', 'close'); self.end_headers()
            try:
                for _ in range(100): self.wfile.write(b'drip\n'); self.wfile.flush(); time.sleep(1)
            except Exception: pass
            return
        if p == '/latin1': return send(200, '<p>café déjà</p>'.encode('latin-1'), ctype='text/plain; charset=iso-8859-1')
        if p == '/short': return send(200, b'<html><body><p>Service operational</p></body></html>' + b' ' * 400)
        if p == '/cp1252': return send(200, b'\x93Price: \x8010\x94', headers=[('X-Title', 'caf\xe9')], ctype='text/plain; charset=windows-1252')
        if p == '/short3': return send(200, b'<html><body><div id="root"><main><h1>Service online</h1></main></div><script>' + b' ' * 400 + b'</script></body></html>')
        if p == '/short2': return send(200, b'<html><body><p>Service operational</p><script src="/a.js"></script></body></html>' + b' ' * 400)
        if p == '/xcs': return send(200, 'café'.encode('utf-8'), ctype='text/plain; x-charset=windows-1252; charset=utf-8')
        if p == '/qcs': return send(200, 'café'.encode('utf-8'), ctype='text/plain; comment="a;charset=windows-1252;b"; charset=utf-8')
        if p == '/l15': return send(200, b'x\xa4y', ctype='text/plain; charset=iso-8859-15')
        if p == '/lat2': return send(200, b'caf\xe9', ctype='text/plain; charset="latin1"')
        if p == '/biglat': return send(200, b'\xe9' * (6 * 1024 * 1024), ctype='text/plain; charset=iso-8859-1')
        if p == '/uni': return send(200, '<p>éABC</p>'.encode(), ctype='text/plain')
        if p.startswith('/slowhop/'):
            time.sleep(1.2); return send(302, headers=[('Location', '/slowhop/' + p.split('/')[-1] + 'x')])
        if p == '/bigjs': return send(200, b'<html><body><div id="root"></div><script>' + b'x=1;' * 10000 + b'</script></body></html>')
        if p == '/bigsparse': return send(200, b'<html><body><main><p>Just a few words here.</p></main><script type="application/json">' + b'{"a":"b"},' * 5000 + b'</script></body></html>')
        if p == '/ariaarticle': return send(200, b'<html><body><main><h1>Story title</h1><p>Short teaser line for the story here.</p><div aria-hidden="true">' + b'<p>Paragraph of the article body with several ordinary words in it.</p>' * 400 + b'</div></main></body></html>')
        if p == '/goodbig': return send(200, b'<html><body><main><h1>Story</h1>' + b'<p>Paragraph of the article body with several ordinary words in it.</p>' * 400 + b'</main><script>' + b'x=1;' * 6000 + b'</script></body></html>')
        if p == '/midtext': return send(200, b'<html><body><main><p>' + b'word ' * 60 + b'</p></main><script>' + b'x=1;' * 6000 + b'</script></body></html>')
        if p == '/codeview':
            nums = ''.join('<div class="react-line-number">%d</div>' % i for i in range(1, 31)); code = ''.join('<div id="LC%d" class="react-file-line"><span>value_%d = compute(%d)</span></div>\n' % (i, i, i) for i in range(1, 31))
            return send(200, ('<html><body><main><h1>f.py</h1><div aria-hidden="true" role="presentation"><div class="react-line-numbers">' + nums + '</div><div class="react-code-lines">' + code + '</div></div></main></body></html>').encode())
        if p == '/js': return send(200, b'<html><head><title>app</title></head><body><div id="root"></div><script src="/a.js"></script></body></html>' + b' ' * 400)
        if p == '/403': return send(403, b'forbidden')
        if p == '/json': return send(200, b'{"a": 1}', ctype='application/json')
        send(404, b'nope')

class TS(socketserver.ThreadingMixIn, http.server.HTTPServer): daemon_threads = True; allow_reuse_address = True
srv = TS(('127.0.0.1', 0), H); PORT = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()

class P(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self): PROXY_HITS.append(self.path); self.send_response(200); self.end_headers(); self.wfile.write(b'proxied')
psrv = TS(('127.0.0.1', 0), P); PPORT = psrv.server_address[1]
threading.Thread(target=psrv.serve_forever, daemon=True).start()

def tls_server():
    if not shutil.which('openssl'): return None
    k, c = TMP + '/k.pem', TMP + '/c.pem'
    subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-keyout', k, '-out', c, '-subj', '/CN=localhost', '-days', '1'], capture_output=True)
    s = TS(('127.0.0.1', 0), H)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(c, k)
    s.socket = ctx.wrap_socket(s.socket, server_side=True)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s.server_address[1]

def call(url, args=('--allow-address', '127.0.0.1'), tool_args=None, env=None, path=None, timeout=60):
    e = dict(os.environ if env is None else env)
    if path is not None: e['PATH'] = path
    p = subprocess.Popen([BIN, 'fetch', *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=e)
    def s(o): p.stdin.write((json.dumps(o) + '\n').encode()); p.stdin.flush()
    wd = threading.Timer(timeout, p.kill); wd.start()
    s({'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-06-18', 'capabilities': {}, 'clientInfo': {'name': 't', 'version': '1'}}}); p.stdout.readline()
    s({'jsonrpc': '2.0', 'method': 'notifications/initialized'})
    a = {'url': url}; a.update(tool_args or {})
    t0 = time.time()
    s({'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call', 'params': {'name': 'fetch', 'arguments': a}})
    line = p.stdout.readline(); dt = time.time() - t0
    wd.cancel(); p.kill(); p.wait()
    if not line: raise RuntimeError('no answer from the server (crash or hang; watchdog %d s) for %s' % (timeout, url))
    r = json.loads(line)['result']
    return r.get('isError', False), r['content'][0]['text'], dt

B = f'http://127.0.0.1:{PORT}'
# 1. policy
e, t, _ = call(B + '/page', args=())
check('loopback refused by default', e and 'public internet' in t, t)
e, t, _ = call(B + '/page'); check('explicitly allowed address works', not e and 'Hello' in t, t)
n = len(HITS)
for target in ['http://169.254.169.254/latest/meta-data/', 'http://127.0.0.2/', 'http://[::1]/', 'http://2130706433/', 'http://0x7f.1/', 'http://0177.0.0.1/', 'http://127.1/', 'http://[::ffff:127.0.0.1]/', 'http://10.0.0.1/', 'http://localhost.:80/', 'http://metadata.google.internal/']:
    e, t, _ = call(target, args=('--ignore-robots-txt',)); check('refused: ' + target, e, t)
for target in ['http://user@127.0.0.1/', 'http://127.0.0.1\\@example.com/', 'file:///etc/passwd', 'ftp://example.com/', '-oFoo', '--help', 'http://[fe80::1%25eth0]/', 'http://exämple.com/']:
    e, t, _ = call(target, args=('--allow-address', '127.0.0.1', '--ignore-robots-txt')); check('refused syntax: ' + target, e and 'Hello' not in t, t)
# 2. redirects are re-checked
for loc in ['http:~~169.254.169.254~x', 'http:~~127.0.0.2~', 'http:~~[::1]~', 'http:~~2130706434~', 'file:~~~etc~passwd', 'http:~~0x7f.2~']:
    HITS.clear(); e, t, _ = call(B + '/redir/' + loc, args=('--allow-address', '127.0.0.1', '--ignore-robots-txt')); check('redirect refused: ' + loc, e and ('public internet' in t or 'scheme' in t or 'Invalid' in t), t)
e, t, _ = call(B + '/loop', args=('--allow-address', '127.0.0.1', '--ignore-robots-txt')); check('redirect loop stops', e and 'Too many redirects' in t, t)
e, t, _ = call(B + '/redir/~page'); check('relative redirect followed', not e and 'Hello' in t, t)
# 3. no proxy
env = dict(os.environ, http_proxy=f'http://127.0.0.1:{PPORT}', HTTP_PROXY=f'http://127.0.0.1:{PPORT}', all_proxy=f'http://127.0.0.1:{PPORT}', ALL_PROXY=f'http://127.0.0.1:{PPORT}')
e, t, _ = call(B + '/page', env=env); check('proxy variables ignored', not e and 'Hello' in t and not PROXY_HITS, (t, PROXY_HITS))
# 4. argv audit with a logging curl in front of PATH
wrap = TMP + '/bin'; os.makedirs(wrap)
real = shutil.which('curl')
open(wrap + '/curl', 'w').write(f'#!/bin/sh\nprintf "%s\\n" "$@" > {TMP}/argv.txt\nenv > {TMP}/env.txt\nexec {real} "$@"\n'); os.chmod(wrap + '/curl', 0o755)
e, t, _ = call(f'http://localhost:{PORT}/page', path=wrap + ':' + os.environ['PATH'], args=('--allow-address', '127.0.0.1', '--allow-address', '::1', '--ignore-robots-txt'), env=env)
argv = open(TMP + '/argv.txt').read().split('\n')
check('argv: -q first', argv[0] == '-q', argv[:3])
check('argv: no automatic redirects', '-L' not in argv and '--location' not in argv and '--max-redirs' in argv and argv[argv.index('--max-redirs') + 1] == '0')
check('argv: no insecure flag', not any(a in argv for a in ('-k', '--insecure', '--proxy-insecure')))
check('argv: proxy off, protocols limited, globbing off', '--noproxy' in argv and '--proto' in argv and argv[argv.index('--proto') + 1] == '=http,https' and '--globoff' in argv)
check('argv: address pinned to the vetted address', '--resolve' in argv and argv[argv.index('--resolve') + 1] in (f'localhost:{PORT}:127.0.0.1', f'localhost:{PORT}:127.0.0.1,[::1]', f'localhost:{PORT}:[::1],127.0.0.1', f'localhost:{PORT}:[::1]'), argv)
check('argv: url last, after --url', argv[-3] == '--url' and argv[-2].startswith('http://localhost'), argv[-4:])
check('argv: limits present', '--max-time' in argv and '--connect-timeout' in argv and '--max-filesize' in argv and argv[argv.index('--max-filesize') + 1] == '10485760' and '--tlsv1.2' in argv and '--no-keepalive' in argv and '--max-redirs' in argv)
envtxt = open(TMP + '/env.txt').read()
import re
_keys = set(re.findall(r'^([A-Za-z_][A-Za-z0-9_]*)=', envtxt, re.M))
check('curl env is scrubbed', 'http_proxy' not in envtxt.lower() and '\nHOME=/nonexistent\n' in '\n' + envtxt and '\nLC_ALL=C\n' in '\n' + envtxt and _keys <= {'PATH', 'HOME', 'LC_ALL', 'SHLVL', '_', 'PWD', 'OLDPWD', '__CF_USER_TEXT_ENCODING'}, sorted(_keys))
# 5. size caps and decompression bombs
ENDLESS_SENT[0] = 0
e, t, dt = call(B + '/endless', args=('--allow-address', '127.0.0.1', '--ignore-robots-txt'), tool_args={'max_length': 100, 'start_index': 10485700})
check('endless body is stopped at the cap (size-limit error on curl 8.4+, marked truncation on older curl) and not read much further', ((e and 'size limit' in t) or (not e and 'download truncated at 10485760 bytes' in t)) and dt < 20 and ENDLESS_SENT[0] < 20 * 1024 * 1024, (t[-200:], dt, ENDLESS_SENT[0]))
e, t, dt = call(B + '/gzipbomb', args=('--allow-address', '127.0.0.1', '--ignore-robots-txt'), tool_args={'max_length': 100, 'start_index': 10485700}); check('gzip bomb is cut at the cap', dt < 30 and ('download truncated at 10485760 bytes' in t or (e and 'size limit' in t)), (t[-200:], dt))
# 6. content handling
e, t, _ = call(B + '/js'); check('JavaScript-only page gives a clear message', e and 'JavaScript' in t, t)
e, t, _ = call(B + '/403'); check('HTTP error status is an error', e and '403' in t, t)
e, t, _ = call(B + '/bigjs'); check('big JavaScript-only page still gives the JavaScript error', e and 'JavaScript' in t, t)
e, t, _ = call(B + '/bigsparse'); check('big page with almost no text carries a note, text kept', not e and 'Note: the page has only' in t and 'Just a few words' in t, t)
e, t, _ = call(B + '/midtext'); check('big page with a few hundred bytes of text (over 1%) gets no note', not e and 'Note: the page has only' not in t and 'word word' in t, t)
e, t, _ = call(B + '/ariaarticle'); check('page whose article sits in an aria-hidden box says how little was kept', not e and 'Note: the Markdown output is ' in t and 'bytes of text outside' in t and 'Story title' in t, t[:400])
e, t, _ = call(B + '/goodbig'); check('big page with its text kept gets no note', not e and 'Note:' not in t and 'article body' in t, t[:300])
e, t, _ = call(B + '/codeview'); check('code view (one element per line, inside aria-hidden) is kept as code without line numbers', not e and 'value_1 = compute(1)\nvalue_2 = compute(2)' in t and '\n1\n' not in t and 'value_30 = compute(30)' in t, t[:300])
e, t, _ = call(B + '/json'); check('non-HTML is returned raw with a note', not e and 'cannot be simplified' in t and '"a": 1' in t, t)
e, t, _ = call(B + '/page', tool_args={'max_length': 20}); check('paging: truncated note with start_index', not e and 'start_index of' in t, t)
e, t, _ = call(B + '/page', tool_args={'max_length': 20, 'start_index': 10_000_000}); check('paging: past the end', 'No more content' in t, t)
e, t, _ = call(B + '/page', tool_args={'raw': True}); check('raw returns the HTML', '<main>' in t, t[:200])
e, t, _ = call(B + '/page', tool_args={'max_length': 0}); check('max_length 0 rejected', e and 'max_length' in t, t)
# 7. robots
e, t, _ = call(B + '/private/x'); check('robots.txt disallow is honoured', e and 'robots.txt' in t and 'not allowed' in t, t)
e, t, _ = call(B + '/private/ok'); check('robots.txt allow override', not e, t)
e, t, _ = call(B + '/private/x', args=('--allow-address', '127.0.0.1', '--ignore-robots-txt')); check('--ignore-robots-txt', not e, t)
# 8. TLS
tp = tls_server()
if tp:
    e, t, _ = call(f'https://127.0.0.1:{tp}/page', args=('--allow-address', '127.0.0.1', '--ignore-robots-txt')); check('bad (self-signed) certificate is refused', e and 'certificate' in t.lower() and 'Hello' not in t, t)
else: print('skip: openssl missing')
# 7b. paging counts characters, whole-call deadline, path normalisation
e, t, _ = call(B + '/uni', tool_args={'raw': True, 'start_index': 4, 'max_length': 1}); check('paging counts characters not bytes', not e and t.endswith('Contents of ' + B + '/uni:\nA\n\n<error>Content truncated. Call the fetch tool with a start_index of 5 to get more content.</error>'), t)
e, t, dt = call(B + '/slowhop/a', args=('--allow-address', '127.0.0.1', '--ignore-robots-txt'), tool_args={'timeout_ms': 3000}); check('timeout_ms is one deadline for all redirect hops', e and 'Timed out' in t and 2.5 < dt < 5.5, (t[:80], dt))
HITS.clear(); e, t, _ = call(B + '/pub/../private/x'); check('dot segments cannot hide a robots.txt-disallowed path', e and 'robots.txt' in t, t)
e, t, _ = call('http://-x.example.com/', args=('--allow-address', '127.0.0.1', '--ignore-robots-txt')); check('hyphen-led host refused (curl --resolve option)', e, t)
e, t, _ = call(B + '/latin1', tool_args={'raw': True}); check('declared Latin-1 body is decoded', 'café déjà' in t, t)
e, t, _ = call(B + '/short'); check('short page without scripts is returned, not called a JS page', not e and 'Service operational' in t, t)
e, t, _ = call(B + '/cp1252', tool_args={'raw': True}); check('windows-1252 decoded, non-ASCII header tolerated', '\u201cPrice: \u20ac10\u201d' in t, t)
e, t, _ = call(B + '/short3'); check('short text with app root keeps its text and a note', not e and 'Service online' in t and 'JavaScript' in t, t)
e, t, _ = call(B + '/short2'); check('short page with a script tag is returned', not e and 'Service operational' in t, t)
e, t, _ = call(B + '/l15', tool_args={'raw': True}); check('iso-8859-15 is not mistaken for iso-8859-1', not e and 'x' in t and '\u00a4' not in t, t)
e, t, _ = call(B + '/xcs', tool_args={'raw': True}); check('x-charset parameter is not the charset', 'café' in t, t)
e, t, _ = call(B + '/qcs', tool_args={'raw': True}); check('charset inside a quoted parameter is ignored', 'café' in t, t)
e, t, _ = call(B + '/lat2', tool_args={'raw': True}); check('quoted latin1 declaration', 'caf\u00e9' in t, t)
e, t, _ = call(B + '/biglat', tool_args={'raw': True, 'max_length': 100, 'start_index': 6 * 1024 * 1024 - 100}); check('Latin-1 expansion does not truncate a 6 MiB body (last characters reachable, no marker)', not e and 'download truncated' not in t and '\u00e9' in t and 'No more content' not in t, t[-150:])
# 8b. curl version gate and options rejected by an old curl
old = TMP + '/oldbin'; os.makedirs(old)
def stub(body):
    open(old + '/curl', 'w').write('#!/bin/sh\n' + body + '\n'); os.chmod(old + '/curl', 0o755)
OPTS = ('--allow-address', '127.0.0.1', '--ignore-robots-txt')
stub('if [ "$2" = "--version" ]; then echo "curl 8.1.0 (x) libcurl/8.1.0"; exit 0; fi\nexit 2')
e, t, _ = call(B + '/page', path=old, args=OPTS); check('curl that rejects our options gives a clear error', e and 'refused one of the options' in t, t)
for ver, lib, want_refused in [('7.80.0', '7.80.0', True), ('7.58.0', '7.58.0', True), ('8.1.0', '7.58.0', True), ('7.81.0', '7.81.0', False), ('99999999999999999999999.1.0', '8.1.0', None), ('8', '8.1.0', True), ('8.invalid', '8.1.0', True)]:
    stub('if [ "$2" = "--version" ]; then echo "curl %s (x) libcurl/%s"; exit 0; fi\nexit 2' % (ver, lib))
    e, t, _ = call(B + '/page', path=old, args=OPTS)
    if want_refused is None: check('absurd curl version does not crash the server', 'curl' in t or not e, t)
    elif want_refused: check(f'curl {ver} / libcurl {lib} is refused before any request', e and ('too old' in t or 'libcurl older' in t or 'Cannot tell' in t), t)
    else: check(f'curl {ver} / libcurl {lib} passes the version gate', 'refused one of the options' in t, t)
stub('if [ "$2" = "--version" ]; then echo "curl 8.1.0 (x) libcurl/8.1.0"; exit 1; fi\nexit 2')
e, t, _ = call(B + '/page', path=old, args=OPTS); check('failing curl --version is refused', e and 'Cannot tell' in t, t)
# 9. curl missing
e, t, _ = call(B + '/page', path='/nonexistent-dir'); check('missing curl gives a clear error', e and 'curl' in t, t)
e, t, dt = call(B + '/slow', args=('--allow-address', '127.0.0.1', '--ignore-robots-txt'), tool_args={'timeout_ms': 2000}); check('timeout_ms enforced', e and 1.5 < dt < 8 and 'Timed out' in t, (t[:100], dt))
e, t, _ = call(B + '/page', tool_args={'timeout_ms': 5}); check('timeout_ms out of range rejected', e and 'timeout_ms must be between' in t, t)
e, t, _ = call('http://10.255.255.1/', args=('--allow-private-ips', '--ignore-robots-txt'), tool_args={'timeout_ms': 1500}); check('--allow-private-ips lifts the policy (connection then fails or times out)', e and 'public internet' not in t, t)
if SLOW:
    e, t, dt = call(B + '/slow', args=('--allow-address', '127.0.0.1', '--ignore-robots-txt'), timeout=60); check('default time limit (30 s) enforced', e and 'Timed out' in t and 25 < dt < 45, (t[:100], dt))
shutil.rmtree(TMP, ignore_errors=True)
print(f'\n{passed} passed, {len(fails)} failed'); sys.exit(1 if fails else 0)
