#!/usr/bin/env python3
"""MCP server benchmark harness (stdlib only).

Same client (this script), same inputs, tools interleaved round-robin, repeated runs, medians with spread.
Usage: harness.py --suite git --out receipts.json --runs 30 --calls 20 NAME=CMD [NAME=CMD ...]
`CMD` is a shell-split command line for a directly launched, already installed server.
"""
import argparse, json, os, platform, shlex, statistics as st, subprocess, sys, time

def now(): return time.perf_counter()

def rss_kb(pid, key="VmRSS"):
    try:
        for line in open(f"/proc/{pid}/status"):
            if line.startswith(key + ":"): return int(line.split()[1])
    except OSError: pass
    return 0

def tree_pids(pid):
    out = [pid]
    try:
        # children are listed per thread: a launcher (uv, npm) may spawn from a non-main thread
        for t in os.listdir(f"/proc/{pid}/task"):
            try: kids = open(f"/proc/{pid}/task/{t}/children").read().split()
            except OSError: continue
            for k in kids: out += tree_pids(int(k))
    except OSError: pass
    return out

def smaps_kb(pid, *keys):
    tot = 0
    try:
        for line in open(f"/proc/{pid}/smaps_rollup"):
            if line.split(":")[0] in keys: tot += int(line.split()[1])
    except OSError: pass
    return tot

def pss_kb(pid): return smaps_kb(pid, "Pss")
def uss_kb(pid): return smaps_kb(pid, "Private_Clean", "Private_Dirty")

class Client:
    def __init__(self, argv, env=None):
        self.t0 = now()
        self.p = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True, env=env)
        self.n = 0
    def rpc(self, method, params=None):
        self.n += 1
        msg = {"jsonrpc": "2.0", "id": self.n, "method": method}
        if params is not None: msg["params"] = params
        self.p.stdin.write(json.dumps(msg) + "\n"); self.p.stdin.flush()
        while True:
            line = self.p.stdout.readline()
            if not line: raise RuntimeError("server closed")
            r = json.loads(line)
            if r.get("id") == self.n: return r
    def note(self, method):
        self.p.stdin.write(json.dumps({"jsonrpc": "2.0", "method": method}) + "\n"); self.p.stdin.flush()
    def handshake(self):
        self.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                "clientInfo": {"name": "bench", "version": "0"}})
        self.note("notifications/initialized")
        r = self.rpc("tools/list")
        return len(r["result"]["tools"])
    def call(self, name, args):
        r = self.rpc("tools/call", {"name": name, "arguments": args})
        if "error" in r or r["result"].get("isError"): raise RuntimeError(f"{name}: {json.dumps(r)[:200]}")
        return r
    def close(self):
        try: self.p.stdin.close()
        except OSError: pass
        try: self.p.wait(timeout=3)
        except subprocess.TimeoutExpired: self.p.kill()

def summarize(xs):
    xs = sorted(xs)
    return {"median": st.median(xs), "min": xs[0], "max": xs[-1],
            "p25": xs[len(xs)//4], "p75": xs[(3*len(xs))//4], "n": len(xs)}

# Tool-name/argument dialects. A server name ending in "@cyanheads" uses that server's own vocabulary
# (it is not a drop-in for the official server); everything else uses the official one.
def git_calls(repo, dialect):
    if dialect == "cyanheads":
        return [("git_status", {"path": repo}), ("git_log", {"path": repo, "maxCount": 10}),
                ("git_diff", {"path": repo}), ("git_show", {"path": repo, "object": "HEAD"})]
    return [("git_status", {"repo_path": repo}), ("git_log", {"repo_path": repo, "max_count": 10}),
            ("git_diff_unstaged", {"repo_path": repo}), ("git_show", {"repo_path": repo, "revision": "HEAD"})]
SUITES = {"git": {"calls": git_calls}}
LABELS = ["status", "log", "diff", "show"]  # same four operations in every dialect

def du(path):
    tot = 0
    for root, _, files in os.walk(path):
        for f in files:
            try: tot += os.lstat(os.path.join(root, f)).st_size
            except OSError: pass
    return tot

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--runs", type=int, default=30); ap.add_argument("--calls", type=int, default=20)
    ap.add_argument("--repo", required=True); ap.add_argument("--sessions", type=int, default=10)
    ap.add_argument("--sizes", default="", help="NAME=path[,path] files or dirs for install size")
    ap.add_argument("servers", nargs="+")
    a = ap.parse_args()
    servers, dialect = {}, {}
    for s in a.servers:
        k, v = s.split("=", 1); servers[k] = shlex.split(v)
        dialect[k] = k.split("@", 1)[1] if "@" in k else "official"
    calls_of = {k: SUITES[a.suite]["calls"](a.repo, dialect[k]) for k in servers}
    res = {k: {"startup_ms": [], "rss_after_list_kb": [], "rss_after_calls_kb": [], "child_peak_kb": [],
               "call_ms": {l: [] for l in LABELS}} for k in servers}
    # 1. startup + RSS, interleaved
    for i in range(a.runs):
        for k, argv in servers.items():
            c = Client(argv); ntools = c.handshake()
            res[k]["startup_ms"].append((now() - c.t0) * 1000)
            res[k]["rss_after_list_kb"].append(sum(rss_kb(p) for p in tree_pids(c.p.pid)))
            res[k]["tools"] = ntools
            c.close()
    # 2. call latency + RSS after calls (one session per server per round, interleaved)
    for i in range(max(3, a.runs // 5)):
        clients = {k: Client(argv) for k, argv in servers.items()}
        for c in clients.values(): c.handshake()
        for j in range(a.calls):
            for k, c in clients.items():
                for lab, (name, args) in zip(LABELS, calls_of[k]):
                    t = now(); c.call(name, args); res[k]["call_ms"][lab].append((now() - t) * 1000)
        for k, c in clients.items():
            res[k]["rss_after_calls_kb"].append(sum(rss_kb(p, "VmHWM") for p in tree_pids(c.p.pid)))
            c.close()
    # 3. N concurrent sessions: summed RSS and PSS of the whole process tree
    sess = {}
    for rnd in range(3):
        for k, argv in servers.items():
            cl = [Client(argv) for _ in range(a.sessions)]
            for c in cl: c.handshake(); c.call(*calls_of[k][0])
            rss = sum(rss_kb(p) for c in cl for p in tree_pids(c.p.pid))
            pss = sum(pss_kb(p) for c in cl for p in tree_pids(c.p.pid))
            uss = sum(uss_kb(p) for c in cl for p in tree_pids(c.p.pid))
            sess.setdefault(k, []).append({"rss_kb": rss, "pss_kb": pss, "uss_kb": uss})
            for c in cl: c.close()
    for k in servers:
        res[k]["sessions"] = {"n": a.sessions, "runs": sess[k],
                              "rss_kb_median": st.median(x["rss_kb"] for x in sess[k]),
                              "pss_kb_median": st.median(x["pss_kb"] for x in sess[k]),
                              "uss_kb_median": st.median(x["uss_kb"] for x in sess[k])}
    sizes = {}
    for spec in filter(None, a.sizes.split(";")):
        k, paths = spec.split("=", 1)
        sizes[k] = sum(du(p) if os.path.isdir(p) else os.path.getsize(p) for p in paths.split(","))
    out = {"suite": a.suite, "runs": a.runs, "calls_per_round": a.calls,
           "machine": {"cpu": next((l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")), "?"),
                       "kernel": platform.release(), "python": platform.python_version()},
           "install_bytes": sizes, "results": {}}
    for k, r in res.items():
        out["results"][k] = {
            "tools": r["tools"], "startup_ms": summarize(r["startup_ms"]),
            "rss_after_list_kb": summarize(r["rss_after_list_kb"]),
            "rss_peak_after_calls_kb": summarize(r["rss_after_calls_kb"]),
            "call_ms": {n: summarize(v) for n, v in r["call_ms"].items()},
            "sessions": r["sessions"], "raw_startup_ms": r["startup_ms"]}
    json.dump(out, open(a.out, "w"), indent=1)
    print(f"{"server":18}{'start ms':>10}{'rss MB':>8}{'peakMB':>8}" + "".join(f"{n:>9}" for n in LABELS) + f"{'10s RSS':>9}{'10s PSS':>9}{'10s USS':>9}")
    for k, r in out["results"].items():
        print(f"{k:18}{r['startup_ms']['median']:10.1f}{r['rss_after_list_kb']['median']/1024:8.1f}{r['rss_peak_after_calls_kb']['median']/1024:8.1f}"
              + "".join(f"{v['median']:9.2f}" for v in r["call_ms"].values()) + f"{r['sessions']['rss_kb_median']/1024:9.1f}{r['sessions']['pss_kb_median']/1024:9.1f}{r['sessions']['uss_kb_median']/1024:9.1f}")
main()
