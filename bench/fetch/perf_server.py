#!/usr/bin/env python3
"""Start-up and memory of `bmcp fetch` against `mcp-server-fetch`, interleaved, medians.
usage: python3 perf_server.py PATH_TO_MCP_SERVER_FETCH PATH_TO_BMCP [RUNS]
Measures: start -> first tools/list answer; USS (private memory, Linux smaps_rollup) of the idle server; USS of the
server plus its children at the peak during one fetch call of a local page (the child `curl` is counted)."""
import subprocess, json, time, sys, statistics, os, threading, http.server, socketserver
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path == '/robots.txt': self.send_response(404); self.end_headers(); return
        b = b'<html><body><main><h1>Hello</h1><p>' + b'word ' * 3000 + b'</p></main></body></html>'
        self.send_response(200); self.send_header('Content-Type', 'text/html'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), H); srv.daemon_threads = True; PORT = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
def uss(pid):
    t = 0
    try:
        for l in open(f'/proc/{pid}/smaps_rollup'):
            if l.startswith(('Private_Clean', 'Private_Dirty')): t += int(l.split()[1])
    except Exception: pass
    return t / 1024
def tree(pid):
    out = [pid]
    try:
        for c in open(f'/proc/{pid}/task/{pid}/children').read().split(): out += tree(int(c))
    except Exception: pass
    return out
def run(cmd, allow_local):
    t = time.time()
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    def s(o): p.stdin.write((json.dumps(o) + '\n').encode()); p.stdin.flush()
    s({'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-06-18', 'capabilities': {}, 'clientInfo': {'name': 't', 'version': '1'}}}); p.stdout.readline()
    s({'jsonrpc': '2.0', 'method': 'notifications/initialized'}); s({'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'}); p.stdout.readline()
    start = (time.time() - t) * 1000; idle = uss(p.pid)
    s({'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call', 'params': {'name': 'fetch', 'arguments': {'url': f'http://127.0.0.1:{PORT}/'}}})
    peak = 0; done = threading.Event(); kids = [0]
    def samp():
        while not done.is_set():
            ps = tree(p.pid); peak_now = sum(uss(x) for x in ps)
            nonlocal_peak[0] = max(nonlocal_peak[0], peak_now); kids[0] = max(kids[0], len(ps) - 1)
            time.sleep(0.002)
    nonlocal_peak = [0]
    th = threading.Thread(target=samp); th.start()
    resp = json.loads(p.stdout.readline()); done.set(); th.join(); after = uss(p.pid)
    txt = json.dumps(resp)
    if resp.get('result', {}).get('isError') or 'Contents of' not in txt: sys.exit('fetch call failed: ' + txt[:200])
    p.kill(); p.wait()
    return start, idle, nonlocal_peak[0], after, kids[0]
a, b = sys.argv[1], sys.argv[2]; n = int(sys.argv[3]) if len(sys.argv) > 3 else 15
R = {'mcp-server-fetch': [], 'bmcp fetch': []}
for i in range(n):
    R['mcp-server-fetch'].append(run([a, '--ignore-robots-txt', '--allow-private-ips'], False))
    R['bmcp fetch'].append(run([b, 'fetch', '--allow-address', '127.0.0.1', '--ignore-robots-txt'], True))
for k, v in R.items():
    m = lambda j: statistics.median(x[j] for x in v)
    print(f'{k:18s} start->tools/list {m(0):7.1f} ms | idle USS {m(1):6.1f} MB | sampled peak USS during one call (server + children, 2 ms sampler) {m(2):6.1f} MB | USS after call {m(3):6.1f} MB | max child processes seen {max(x[4] for x in v)}')
