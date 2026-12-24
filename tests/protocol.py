#!/usr/bin/env python3
"""MCP revision negotiation tests for `bmcp git`. Usage: protocol.py path/to/bmcp"""
import json, os, subprocess, sys, tempfile, shutil
BMCP = os.path.abspath(sys.argv[1]); fails = []
def check(n, c, d=""):
    print(("PASS " if c else "FAIL ") + n + ("" if c else "  " + d)); (not c) and fails.append(n)
def run(lines):
    p = subprocess.run([BMCP, "git"], input="".join(json.dumps(l) + "\n" for l in lines), capture_output=True, text=True, timeout=20)
    assert p.returncode == 0, f"bmcp exited {p.returncode}: {p.stderr[:200]}"
    return [json.loads(x) for x in p.stdout.splitlines() if x.strip()]
tmp = tempfile.mkdtemp(prefix="bmcp-proto-")
try:
    env = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null", GIT_AUTHOR_NAME="a", GIT_AUTHOR_EMAIL="a@b.c", GIT_COMMITTER_NAME="a", GIT_COMMITTER_EMAIL="a@b.c")
    for c in (["init", "-q", "-b", "main"], ["commit", "-q", "--allow-empty", "-m", "c1"]): subprocess.run(["git", *c], cwd=tmp, check=True, capture_output=True, env=env)
    init = lambda v: {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": v, "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}}
    # handshake era
    for ask, want in [("2025-06-18", "2025-06-18"), ("2025-11-25", "2025-11-25"), ("2024-11-05", "2025-11-25"), ("2099-01-01", "2025-11-25")]:
        r = run([init(ask), {"jsonrpc": "2.0", "method": "notifications/initialized"}, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                 {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "git_log", "arguments": {"repo_path": tmp}}}])
        check(f"initialize({ask}) negotiates {want}", r[0]["result"]["protocolVersion"] == want, json.dumps(r[0])[:120])
        check(f"initialize({ask}): tools/list has 7 tools", len(r[1]["result"]["tools"]) == 7)
        check(f"initialize({ask}): tools/call works", "Message: c1" in r[2]["result"]["content"][0]["text"])
    # modern (stateless) era 2026-07-28
    meta = {"io.modelcontextprotocol/protocolVersion": "2026-07-28", "io.modelcontextprotocol/clientCapabilities": {}}
    r = run([{"jsonrpc": "2.0", "id": 1, "method": "server/discover", "params": {"_meta": meta}},
             {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {"_meta": meta}},
             {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "git_log", "arguments": {"repo_path": tmp}, "_meta": meta}},
             {"jsonrpc": "2.0", "id": 4, "method": "tools/list", "params": {"_meta": dict(meta, **{"io.modelcontextprotocol/protocolVersion": "2099-01-01"})}},
             {"jsonrpc": "2.0", "id": 5, "method": "initialize", "params": {"_meta": meta}}])
    check("2026-07-28: server/discover answers", "2026-07-28" in r[0].get("result", {}).get("supportedVersions", []), json.dumps(r[0])[:150])
    check("2026-07-28: tools/list has 7 tools, no handshake needed", len(r[1]["result"]["tools"]) == 7)
    check("2026-07-28: tools/call works", "Message: c1" in r[2]["result"]["content"][0]["text"])
    check("unknown revision in _meta gets an unsupported-version error", r[3].get("error", {}).get("code") == -32022, json.dumps(r[3])[:150])
    check("2026-07-28: initialize is removed (-32601)", r[4].get("error", {}).get("code") == -32601, json.dumps(r[4])[:150])
    # robustness
    r = run([{"jsonrpc": "2.0", "id": 1, "method": "nope/never"}])
    check("method before initialize is refused (-32600)", r[0].get("error", {}).get("code") == -32600, json.dumps(r[0])[:150])
    r = run([init("2025-06-18"), {"jsonrpc": "2.0", "method": "notifications/initialized"}, {"jsonrpc": "2.0", "id": 2, "method": "nope/never"}])
    check("unknown method after initialize gives method-not-found", r[1].get("error", {}).get("code") == -32601, json.dumps(r[1])[:150])
    p = subprocess.run([BMCP, "git"], input="{not json\n" + json.dumps(init("2025-06-18")) + "\n", capture_output=True, text=True, timeout=20)
    out = [json.loads(x) for x in p.stdout.splitlines() if x.strip()]
    check("malformed JSON gives a parse error and the server survives", len(out) == 2 and out[0]["error"]["code"] == -32700 and out[1].get("result", {}).get("protocolVersion") == "2025-06-18" and p.returncode == 0, p.stdout[:200])
finally:
    shutil.rmtree(tmp, ignore_errors=True)
sys.exit(1 if fails else 0)
