#!/usr/bin/env python3
"""Counts the `git` processes each server starts per tool call, via a logging shim first on PATH.
Usage: spawns.py REPO NAME=CMD [NAME=CMD ...]  -> JSON on stdout"""
import json, os, shlex, subprocess, sys, tempfile
repo = sys.argv[1]; out = {}
w = tempfile.mkdtemp(prefix="bmcp-shim-"); os.mkdir(w + "/bin")
real = subprocess.run(["which", "git"], capture_output=True, text=True).stdout.strip()
open(w + "/bin/git", "w").write(f'#!/bin/sh\necho "$1" >> {w}/log\nexec {real} "$@"\n'); os.chmod(w + "/bin/git", 0o755)
for spec in sys.argv[2:]:
    name, cmd = spec.split("=", 1); out[name] = {}
    for tool in ("git_status", "git_log", "git_show"):
        open(w + "/log", "w").close()
        env = dict(os.environ, PATH=w + "/bin:" + os.environ["PATH"])
        p = subprocess.Popen(shlex.split(cmd), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=env)
        def rpc(i, m, params):
            p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": i, "method": m, "params": params}) + "\n"); p.stdin.flush(); return p.stdout.readline()
        rpc(1, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "s", "version": "0"}})
        p.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n'); p.stdin.flush()
        a = {"repo_path": repo}; a.update({"git_show": {"revision": "HEAD"}}.get(tool, {}))
        rpc(2, "tools/call", {"name": tool, "arguments": a})
        first = [l.strip() for l in open(w + "/log")]
        open(w + "/log", "w").close()
        rpc(3, "tools/call", {"name": tool, "arguments": a}); p.stdin.close(); p.wait(timeout=10)
        out[name][tool] = first                                   # fresh session + first call
        out[name][tool + "_second_call"] = [l.strip() for l in open(w + "/log")]   # same session, second call
print(json.dumps(out, indent=1))
