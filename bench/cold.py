#!/usr/bin/env python3
"""Cold `uvx` / `npx` launches: empty package cache, network download included. NOT startup time;
reported separately. Usage: cold.py OUT.json RUNS"""
import json, os, shutil, subprocess, sys, tempfile, time
out, runs = sys.argv[1], int(sys.argv[2])
REQ = '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"c","version":"0"}}}\n'
def first_answer(argv, env):
    t = time.perf_counter()
    p = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=env)
    p.stdin.write(REQ); p.stdin.flush(); line = p.stdout.readline()
    if '"result"' not in line: p.kill(); raise RuntimeError('cold launch did not answer initialize')
    ms = (time.perf_counter() - t) * 1000; p.kill(); p.wait(); return ms
res = {"uvx mcp-server-git": [], "npx @cyanheads/git-mcp-server": []}
for _ in range(runs):
    d = tempfile.mkdtemp(prefix="bmcp-cold-")
    try:
        env = dict(os.environ, UV_CACHE_DIR=d + "/uv", npm_config_cache=d + "/npm", MCP_TRANSPORT_TYPE="stdio")
        res["uvx mcp-server-git"].append(first_answer(["uvx", "mcp-server-git"], env))
        shutil.rmtree(d + "/uv", ignore_errors=True)
        res["npx @cyanheads/git-mcp-server"].append(first_answer(["npx", "-y", "@cyanheads/git-mcp-server"], env))
    finally: shutil.rmtree(d, ignore_errors=True)
json.dump(res, open(out, "w"), indent=1)
for k, v in res.items(): v.sort(); print(f"{k:34} median {v[len(v)//2]:8.0f} ms  min {v[0]:.0f}  max {v[-1]:.0f}")
