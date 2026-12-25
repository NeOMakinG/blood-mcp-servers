#!/usr/bin/env python3
"""Output parity of `bmcp git` against the official mcp-server-git. Usage: parity_git.py BMCP OFFICIAL"""
import json, os, subprocess, sys, tempfile, shutil
BMCP, OFFICIAL = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.dirname(__file__))
fails = []
def check(n, c, d=""):
    print(("PASS " if c else "FAIL ") + n + ("" if c else "  " + d)); (not c) and fails.append(n)
def session(argv):
    p = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                         env=dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1"))  # parity is measured with user/system git config neutralised for both servers (bmcp ignores them by design, docs/compat.md)
    n = [0]
    def rpc(m, params=None):
        n[0] += 1; msg = {"jsonrpc": "2.0", "id": n[0], "method": m}
        if params is not None: msg["params"] = params
        p.stdin.write(json.dumps(msg) + "\n"); p.stdin.flush(); return json.loads(p.stdout.readline())
    rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}})
    p.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n'); p.stdin.flush()
    def call(name, **a):
        r = rpc("tools/call", {"name": name, "arguments": a})["result"]
        if r.get("isError"): raise SystemExit("tool error: " + r["content"][0]["text"])
        return r["content"][0]["text"]
    return p, call
tmp = tempfile.mkdtemp(prefix="bmcp-par-")
try:
    env = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null", GIT_AUTHOR_NAME="Al", GIT_AUTHOR_EMAIL="a@b.c", GIT_COMMITTER_NAME="Al", GIT_COMMITTER_EMAIL="a@b.c")
    def sh(*a): subprocess.run(a, cwd=tmp, check=True, capture_output=True, env=env)
    sh("git", "init", "-q", "-b", "main")
    for i in range(1, 6):
        open(os.path.join(tmp, "f.txt"), "a").write(f"line {i}\n"); sh("git", "add", "-A"); sh("git", "commit", "-q", "-m", f"commit {i}", "-m", f"body {i}")
    sh("git", "branch", "side"); open(os.path.join(tmp, "f.txt"), "a").write("dirty\n")
    open(os.path.join(tmp, "g.txt"), "w").write("staged\n"); sh("git", "add", "g.txt")
    pb, b = session([BMCP, "git"]); po, o = session([OFFICIAL])
    # richer repo: merge commit, remote with upstream ahead, UTC commits, annotated tag
    rich = os.path.join(tmp, "rich"); os.mkdir(rich); remote = os.path.join(tmp, "remote.git")
    def rsh(*a, cwd=None, e=None): subprocess.run(a, cwd=cwd or rich, check=True, capture_output=True, env=dict(env, **(e or {})))
    utc = {"GIT_AUTHOR_DATE": "2026-01-02T03:04:05+0000", "GIT_COMMITTER_DATE": "2026-01-02T03:04:05+0000"}
    rsh("git", "init", "-q", "-b", "main"); rsh("git", "init", "-q", "--bare", remote)
    open(os.path.join(rich, "m.txt"), "w").write("base\n"); rsh("git", "add", "-A"); rsh("git", "commit", "-qm", "base", e=utc)
    rsh("git", "checkout", "-q", "-b", "feat"); open(os.path.join(rich, "f.txt"), "w").write("feat\n"); rsh("git", "add", "-A"); rsh("git", "commit", "-qm", "feat", e=utc)
    rsh("git", "checkout", "-q", "main"); open(os.path.join(rich, "m.txt"), "a").write("main\n"); rsh("git", "commit", "-qam", "mainline", e=utc)
    rsh("git", "merge", "-q", "--no-ff", "-m", "merge feat", "feat", e=utc)
    rsh("git", "remote", "add", "origin", remote); rsh("git", "push", "-q", "-u", "origin", "main")
    rsh("git", "tag", "-a", "v1", "-m", "release one", e=utc)
    open(os.path.join(rich, "m.txt"), "a").write("more\n"); rsh("git", "commit", "-qam", "ahead", e=utc)
    def both(name, **a):
        x, y = b(name, repo_path=rich, **a), o(name, repo_path=rich, **a)
        check(f"rich repo identical: {name} {json.dumps(a)}", x.rstrip("\n") == y.rstrip("\n"), f"\nbmcp:\n{x}\nofficial:\n{y}")
    both("git_status"); both("git_log", max_count=10); both("git_log", start_timestamp="")
    both("git_branch", branch_type="local"); both("git_branch", branch_type="remote"); both("git_branch", branch_type="all")
    both("git_diff", target="HEAD~1"); both("git_diff", target="main~1..main")
    x, y = b("git_show", repo_path=rich, revision="HEAD~1"), o("git_show", repo_path=rich, revision="HEAD~1")
    check("merge commit: first-parent diff present like official (adds f.txt)", "f.txt" in x and "f.txt" in y and "+feat" in x and "+feat" in y, f"\n{x}\n---\n{y}")
    rsh("git", "checkout", "-q", "--detach", "HEAD~1")
    both("git_branch", branch_type="local"); both("git_status")
    rsh("git", "checkout", "-q", "main")
    for name, a in [("git_status", {}), ("git_diff_unstaged", {}), ("git_diff_staged", {}), ("git_diff", {"target": "HEAD~2"}),
                    ("git_log", {"max_count": 3}), ("git_log", {}), ("git_branch", {"branch_type": "local"})]:
        x, y = b(name, repo_path=tmp, **a), o(name, repo_path=tmp, **a)
        check(f"identical: {name} {json.dumps(a)}", x == y, f"\nbmcp:\n{x}\nofficial:\n{y}")
    x, y = b("git_show", repo_path=tmp, revision="HEAD:f.txt"), o("git_show", repo_path=tmp, revision="HEAD:f.txt")
    check("git_show of a blob preserves content exactly", x == y and x.endswith("\n"), repr(x[-30:]) + repr(y[-30:]))
    x, y = b("git_show", repo_path=tmp, revision="HEAD"), o("git_show", repo_path=tmp, revision="HEAD")
    keep = lambda t: [l for l in t.splitlines() if not l.startswith(("diff --git", "index ", "new file mode", "deleted file mode"))]
    check("git_show: same lines apart from diff --git/index headers (bmcp keeps them, official drops them)", keep(x) == keep(y), f"\n{x}\n---\n{y}")
    check("git_show: bmcp returns no less than official", len(x) >= len(y))
    rsh("git", "rm", "-q", "f.txt"); open(os.path.join(rich, "n.txt"), "w").write("new\n"); rsh("git", "add", "-A"); rsh("git", "commit", "-qm", "add and delete", e=utc)
    x, y = b("git_show", repo_path=rich, revision="HEAD"), o("git_show", repo_path=rich, revision="HEAD")
    check("show of add+delete commit: official's lines are all present in ours (we keep mode/header lines)", all(l in x.splitlines() for l in y.splitlines() if l.strip()), f"\n{x}\n---\n{y}")
    pb.stdin.close(); po.stdin.close(); pb.wait(); po.wait()
finally:
    shutil.rmtree(tmp, ignore_errors=True)
sys.exit(1 if fails else 0)
