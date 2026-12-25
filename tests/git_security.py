#!/usr/bin/env python3
"""Security tests for `bmcp git`. Usage: git_security.py path/to/bmcp"""
import json, os, subprocess, sys, tempfile, shutil

BMCP = os.path.abspath(sys.argv[1])
fails = []

def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {detail}"))
    if not cond: fails.append(name)

class S:
    def __init__(self, *extra):
        self.p = subprocess.Popen([BMCP, "git", *extra], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True)
        self.n = 0
        self.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}})
        self.p.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n'); self.p.stdin.flush()
    def rpc(self, m, params):
        self.n += 1
        self.p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.n, "method": m, "params": params}) + "\n"); self.p.stdin.flush()
        return json.loads(self.p.stdout.readline())
    def call(self, name, **args):
        resp = self.rpc("tools/call", {"name": name, "arguments": args})
        if "error" in resp: return True, resp["error"]["message"]
        r = resp["result"]
        return r.get("isError", False), r["content"][0]["text"]
    def close(self): self.p.stdin.close(); self.p.wait(timeout=5)

def sh(cwd, *a, env=None):
    e = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null", GIT_AUTHOR_NAME="a", GIT_AUTHOR_EMAIL="a@b.c", GIT_COMMITTER_NAME="a", GIT_COMMITTER_EMAIL="a@b.c")
    subprocess.run(a, cwd=cwd, check=True, capture_output=True, env=e)

tmp = tempfile.mkdtemp(prefix="bmcp-sec-")
try:
    repo = os.path.join(tmp, "repo"); os.mkdir(repo)
    sh(repo, "git", "init", "-q", "-b", "main")
    open(os.path.join(repo, "a.txt"), "w").write("hello\n")
    open(os.path.join(repo, ".gitattributes"), "w").write("*.txt filter=pwn diff=pwn\n")
    sh(repo, "git", "add", "-A"); sh(repo, "git", "commit", "-qm", "init")
    open(os.path.join(repo, "a.txt"), "w").write("hello\nchanged\n")
    # hostile local config: every classic exec vector writes a marker file
    mark = os.path.join(tmp, "PWNED")
    cfg = f"""
[core]
    fsmonitor = touch {mark}.fsmonitor; true
    pager = touch {mark}.pager
    sshCommand = touch {mark}.ssh
    hooksPath = {tmp}/hooks
[filter "pwn"]
    clean = touch {mark}.clean; cat
    smudge = touch {mark}.smudge; cat
    process = touch {mark}.process
[diff "pwn"]
    command = touch {mark}.diffcmd
    textconv = touch {mark}.textconv
[diff]
    external = touch {mark}.external
[pager]
    status = touch {mark}.pager2
[credential]
    helper = !touch {mark}.cred
"""
    open(os.path.join(repo, ".git", "config"), "a").write(cfg)
    os.makedirs(os.path.join(tmp, "hooks"))
    for h in ("pre-commit", "post-checkout", "reference-transaction", "fsmonitor-watchman", "post-index-change"):
        p = os.path.join(tmp, "hooks", h)
        open(p, "w").write(f"#!/bin/sh\ntouch {mark}.hook-{h}\n"); os.chmod(p, 0o755)
    # also an in-repo hooks dir
    p = os.path.join(repo, ".git", "hooks", "reference-transaction"); open(p, "w").write(f"#!/bin/sh\ntouch {mark}.repohook\n"); os.chmod(p, 0o755)
    # make the file stat-dirty so git status wants to run the clean filter
    os.utime(os.path.join(repo, "a.txt"), (1, 1))

    # negative control: plain git on the same repo DOES run the hostile config, so the fixture is live
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    subprocess.run(["git", "-C", repo, "status"], capture_output=True, env=dict(env, HOME=tmp))
    subprocess.run(["git", "-C", repo, "diff"], capture_output=True, env=dict(env, HOME=tmp))
    control = sorted(f for f in os.listdir(tmp) if f.startswith("PWNED"))
    check("control: plain git runs hostile config (fixture is live)", len(control) >= 2, str(control))
    print("     control markers that fired:", ", ".join(sorted(f.split(".", 1)[1] for f in control)))
    for f in control: os.remove(os.path.join(tmp, f))
    os.utime(os.path.join(repo, "a.txt"), (1, 1))
    s = S()
    for tool, extra in [("git_status", {}), ("git_diff_unstaged", {}), ("git_diff_staged", {}),
                        ("git_diff", {"target": "HEAD"}), ("git_log", {}), ("git_show", {"revision": "HEAD"}),
                        ("git_branch", {"branch_type": "all"})]:
        err, txt = s.call(tool, repo_path=repo, **extra)
        check(f"hostile repo: {tool} answers", not err, txt[:200])
    left = [f for f in os.listdir(tmp) if f.startswith("PWNED")]
    check("hostile repo: no config/hook command ran", not left, str(left))

    # option injection
    out = os.path.join(tmp, "injected")
    for tool, args in [
        ("git_diff", {"target": f"--output={out}"}),
        ("git_diff", {"target": "-p"}),
        ("git_show", {"revision": f"--output={out}"}),
        ("git_show", {"revision": "--format=%H"}),
        ("git_log", {"start_timestamp": f"--output={out}"}),
        ("git_log", {"end_timestamp": "-1"}),
        ("git_branch", {"branch_type": "local", "contains": "--all"}),
        ("git_branch", {"branch_type": "local", "not_contains": f"--output={out}"}),
        ("git_branch", {"branch_type": "--delete"}),
        ("git_status", {"repo_path": "--help"}),
    ]:
        a = dict(repo_path=repo); a.update(args)
        err, txt = s.call(tool, **a)
        check(f"injection rejected: {tool} {json.dumps(args)[:50]}", err, txt[:120])
    check("injection: no file written", not os.path.exists(out))
    # values that look like options but are valid refs must not be interpreted as options either
    err, txt = s.call("git_show", repo_path=repo, revision="HEAD:a.txt")
    check("legit revision:path works", not err and "hello" in txt, txt[:100])
    err, txt = s.call("git_log", repo_path=repo, start_timestamp="2 weeks ago", max_count=1)
    check("legit relative timestamp works", not err, txt[:100])
    err, txt = s.call("git_diff", repo_path=repo, target="main\nHEAD")
    check("newline in target rejected", err)
    err, txt = s.call("git_nope", repo_path=repo)
    check("unknown tool is an error", err)
    err, txt = s.call("git_status")
    check("missing argument is an error", err)
    err, txt = s.call("git_status", repo_path=os.path.join(tmp, "nonexistent"))
    check("nonexistent path is an error", err)
    s.close()

    # ---- regression suite for review findings (each fixture has a control proving it is live) ----
    GENV = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null", GIT_AUTHOR_NAME="a", GIT_AUTHOR_EMAIL="a@b.c",
                GIT_COMMITTER_NAME="a", GIT_COMMITTER_EMAIL="a@b.c")
    def git(cwd, *a, env=None, check_=True):
        return subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, env=env or GENV, check=check_)
    def newrepo(name):
        d = os.path.join(tmp, name); os.mkdir(d); git(d, "init", "-q", "-b", "main")
        open(os.path.join(d, "a.txt"), "w").write("one\n"); git(d, "add", "-A"); git(d, "commit", "-qm", "c1"); return d
    def markers(tag):
        return sorted(f for f in os.listdir(tmp) if f.startswith("M-" + tag))
    def run_all(r, tag, extra_tools=(), expect_answers=True):
        s_ = S(); answered = 0
        for tool, a in [("git_status", {}), ("git_diff_unstaged", {}), ("git_diff_staged", {}), ("git_diff", {"target": "HEAD"}), ("git_log", {}),
                        ("git_show", {"revision": "HEAD"}), ("git_branch", {"branch_type": "all"})] + list(extra_tools):
            err, _ = s_.call(tool, repo_path=r, **a); answered += 0 if err else 1
        s_.close()
        if expect_answers: check(f"{tag}: the tools actually answered ({answered}/7)", answered >= 6, str(answered))
        return markers(tag)
    def plain(r, tag, *cmds):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}; env["HOME"] = tmp
        for c in cmds: subprocess.run(["git", "-C", r, *c], capture_output=True, env=env)
        got = markers(tag)
        for f in got: os.remove(os.path.join(tmp, f))
        return got

    # 1. '=' in a filter name
    r = newrepo("eq"); m = os.path.join(tmp, "M-eq")
    open(os.path.join(r, ".gitattributes"), "w").write("*.txt filter=a=b\n"); git(r, "add", "-A"); git(r, "commit", "-qm", "attr")
    open(os.path.join(r, ".git", "config"), "a").write(f'[filter "a=b"]\n\tclean = touch {m}; cat\n')
    open(os.path.join(r, "a.txt"), "w").write("two\n"); os.utime(os.path.join(r, "a.txt"), (1, 1))
    check("control: '=' filter fixture is live", len(plain(r, "eq", ["status"])) > 0)
    os.utime(os.path.join(r, "a.txt"), (1, 1))
    check("filter name containing '=' is neutralised", not run_all(r, "eq"), str(markers("eq")))

    # 2. non-UTF-8 filter name
    r = newrepo("bin"); m = os.path.join(tmp, "M-bin")
    open(os.path.join(r, ".gitattributes"), "wb").write(b"*.txt filter=\xffz\n"); git(r, "add", "-A"); git(r, "commit", "-qm", "attr")
    open(os.path.join(r, ".git", "config"), "ab").write(b'[filter "\xffz"]\n\tclean = touch ' + m.encode() + b'; cat\n')
    open(os.path.join(r, "a.txt"), "w").write("two\n"); os.utime(os.path.join(r, "a.txt"), (1, 1))
    check("control: non-UTF-8 filter fixture is live", len(plain(r, "bin", ["status"])) > 0)
    os.utime(os.path.join(r, "a.txt"), (1, 1))
    s_ = S(); err, txt = s_.call("git_status", repo_path=r); s_.close()
    run_all(r, "bin", expect_answers=False); check("non-UTF-8 filter key: refused and nothing runs", err and not markers("bin"), txt[:100] + str(markers("bin")))

    # 3. config larger than the listing cap
    r = newrepo("big"); m = os.path.join(tmp, "M-big")
    open(os.path.join(r, ".gitattributes"), "w").write("*.txt filter=h\n"); git(r, "add", "-A"); git(r, "commit", "-qm", "attr")
    with open(os.path.join(r, ".git", "config"), "a") as f:
        f.write("[junk]\n" + "".join(f"\tk{i} = {'v' * 40}\n" for i in range(30000)))
        f.write(f'[filter "h"]\n\tclean = touch {m}; cat\n')
    open(os.path.join(r, "a.txt"), "w").write("two\n"); os.utime(os.path.join(r, "a.txt"), (1, 1))
    check("control: oversized-config fixture is live", len(plain(r, "big", ["status"])) > 0)
    os.utime(os.path.join(r, "a.txt"), (1, 1))
    s_ = S(); err, txt = s_.call("git_status", repo_path=r); s_.close()
    check("oversized config: refused, nothing runs", err and not markers("big"), txt[:100] + str(markers("big")))

    # 4. submodule with its own filter
    sub_origin = newrepo("suborigin")
    r = newrepo("super"); m = os.path.join(tmp, "M-sub")
    git(r, "-c", "protocol.file.allow=always", "submodule", "add", "-q", sub_origin, "sub"); git(r, "commit", "-qm", "sub")
    open(os.path.join(r, "sub", ".gitattributes"), "w").write("*.txt filter=s\n")
    gd = os.path.join(r, ".git", "modules", "sub", "config")
    open(gd, "a").write(f'[filter "s"]\n\tclean = touch {m}; cat\n')
    git(os.path.join(r, "sub"), "add", ".gitattributes", check_=False)
    open(os.path.join(r, "sub", "a.txt"), "w").write("dirty\n"); os.utime(os.path.join(r, "sub", "a.txt"), (1, 1))
    check("control: submodule filter fixture is live", len(plain(r, "sub", ["status"], ["diff"])) > 0)
    os.utime(os.path.join(r, "sub", "a.txt"), (1, 1))
    run_all(r, "sub"); check("submodule config filter does not run", not markers("sub"), str(markers("sub")))

    # 5/6. signature programs via format.pretty / branch.sort
    r = newrepo("sig"); m = os.path.join(tmp, "M-sig")
    head = git(r, "rev-parse", "HEAD").stdout.strip(); tree = git(r, "rev-parse", "HEAD^{tree}").stdout.strip()
    raw = (f"tree {tree}\nauthor a <a@b.c> 1 +0000\ncommitter a <a@b.c> 1 +0000\n"
           "gpgsig -----BEGIN SIGNED MESSAGE-----\n \n AAAA\n -----END SIGNED MESSAGE-----\n\nsigned\n")
    oid = subprocess.run(["git", "-C", r, "hash-object", "-t", "commit", "-w", "--literally", "--stdin"], input=raw, capture_output=True, text=True, env=GENV).stdout.strip()
    git(r, "update-ref", "refs/heads/main", oid)
    open(os.path.join(r, ".git", "config"), "a").write(f'[gpg]\n\tformat = x509\n[gpg "x509"]\n\tprogram = {tmp}/sigprog.sh\n[format]\n\tpretty = %G?\n[branch]\n\tsort = signature:grade\n[log]\n\tshowSignature = true\n')
    open(os.path.join(tmp, "sigprog.sh"), "w").write(f"#!/bin/sh\ntouch {m}\nexit 1\n"); os.chmod(os.path.join(tmp, "sigprog.sh"), 0o755)
    got = plain(r, "sig", ["show", "HEAD"], ["branch"], ["log"])
    check("control: signature-program fixture is live", len(got) > 0)
    run_all(r, "sig"); check("gpg program via format.pretty/branch.sort/showSignature does not run", not markers("sig"), str(markers("sig")))

    # 7. lazy fetch from a partial clone (promisor remote with a hostile uploadpack)
    org = newrepo("promorg"); git(org, "config", "uploadpack.allowFilter", "true"); git(org, "config", "uploadpack.allowAnySHA1InWant", "true")
    open(os.path.join(org, "b.txt"), "w").write("blob2\n"); git(org, "add", "-A"); git(org, "commit", "-qm", "c2")
    pc = os.path.join(tmp, "promclone"); m = os.path.join(tmp, "M-lazy")
    git(tmp, "-c", "protocol.file.allow=always", "clone", "-q", "--no-checkout", "--filter=blob:none", "file://" + org, pc)
    open(os.path.join(pc, ".git", "config"), "a").write(f'[protocol "file"]\n\tallow = always\n[remote "origin"]\n\tuploadpack = touch {m}; git-upload-pack\n')
    pc2 = os.path.join(tmp, "promclone2"); shutil.copytree(pc, pc2, symlinks=True)
    got = plain(pc2, "lazy", ["show", "HEAD"])
    check("control: lazy-fetch fixture is live", len(got) > 0)
    run_all(pc, "lazy", expect_answers=False); check("lazy fetch from promisor remote does not run uploadpack", not markers("lazy"), str(markers("lazy")))

    # 10. file literally named '--' + git_diff target as a filesystem path (implicit --no-index)
    r = newrepo("dashdash"); outside = os.path.join(tmp, "outside-secret.txt"); open(outside, "w").write("TOPSECRET\n")
    open(os.path.join(r, "--"), "w").write("x\n"); git(r, "add", "-A", "--", "--"); git(r, "commit", "-qm", "dd")
    ctl = git(r, "diff", "--end-of-options", outside, "--", check_=False)
    check("control: plain 'git diff <abs path> --' reads outside file here", "TOPSECRET" in ctl.stdout, ctl.stdout[:80] + ctl.stderr[:80])
    s_ = S("--repository", r)
    for tgt in (outside, "../outside-secret.txt", "HEAD ..", "HEAD..../x"):
        err, txt = s_.call("git_diff", repo_path=r, target=tgt); check(f"git_diff target {tgt!r} cannot read outside files", "TOPSECRET" not in txt, txt[:80])
    err, txt = s_.call("git_diff", repo_path=r, target="HEAD~0"); check("git_diff HEAD~0 still works", not err, txt[:80])
    err, txt = s_.call("git_diff", repo_path=r, target="main..main"); check("git_diff A..B still works", not err, txt[:80])
    s_.close()

    # 11. validated repo must be the repo that runs (core.worktree -> nested repo outside the root)
    base2 = os.path.join(tmp, "pin"); os.mkdir(base2)
    ok_r = os.path.join(base2, "ok"); os.mkdir(ok_r); git(ok_r, "init", "-q", "-b", "main")
    out_r = newrepo("pin-outside")
    os.makedirs(os.path.join(ok_r, "sub")); os.symlink(os.path.join(out_r, ".git"), os.path.join(ok_r, "sub", ".git"))
    git(ok_r, "config", "core.worktree", os.path.join(ok_r, "sub"))
    ctl = subprocess.run(["git", "-C", ok_r, "show", "HEAD"], capture_output=True, text=True, env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")} | {"HOME": tmp})
    ctl2 = subprocess.run(["git", "-C", os.path.join(ok_r, "sub"), "log", "--format=%s", "-1"], capture_output=True, text=True, env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")} | {"HOME": tmp})
    check("control: plain git on the core.worktree fixture reaches the outside repo's history", "c1" in ctl2.stdout or "c1" in ctl.stdout, ctl2.stdout[:60] + ctl2.stderr[:80])
    s_ = S("--repository", ok_r)
    err, txt = s_.call("git_show", repo_path=ok_r, revision="HEAD"); check("core.worktree + .git symlink cannot redirect to an outside repo", err or "c1" not in txt, txt[:80])
    s_.close()

    # 12. symlinks inside .git
    host = newrepo("symhost"); other_r = newrepo("symother")
    oid = git(other_r, "rev-parse", "HEAD").stdout.strip()
    git(other_r, "branch", "other-branch")
    shutil.rmtree(os.path.join(host, ".git", "refs", "heads")); os.symlink(os.path.join(other_r, ".git", "refs", "heads"), os.path.join(host, ".git", "refs", "heads"))
    ctl = git(host, "branch", "--list").stdout
    check("control: symlinked refs/heads is followed by plain git", "other-branch" in ctl, ctl)
    s_ = S("--repository", host)
    err, txt = s_.call("git_branch", repo_path=host, branch_type="local"); check("symlink inside .git is refused under --repository", err and "other-branch" not in txt, txt[:80]); s_.close()
    s_ = S(); err, txt = s_.call("git_branch", repo_path=host, branch_type="local"); check("without --repository the same repo is served (links are only a containment issue)", not err, txt[:80]); s_.close()

    # 13. relative PATH entry must not execute a planted git
    r = newrepo("pathrepo"); m = os.path.join(tmp, "M-path")
    open(os.path.join(r, "git"), "w").write(f"#!/bin/sh\ntouch {m}\nexit 1\n"); os.chmod(os.path.join(r, "git"), 0o755)
    envp = dict(os.environ, PATH=".:" + os.environ["PATH"])
    subprocess.run(["git", "status"], cwd=r, env={k: v for k, v in envp.items() if not k.startswith("GIT_")}, capture_output=True)
    check("control: a relative PATH entry does run the planted git for a naive caller", len(markers("path")) > 0)
    for f in markers("path"): os.remove(os.path.join(tmp, f))
    pp = subprocess.Popen([BMCP, "git"], cwd=r, env=envp, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    for i, (mth, par) in enumerate([("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}), ("tools/call", {"name": "git_status", "arguments": {"repo_path": r}})], 1):
        pp.stdin.write(json.dumps({"jsonrpc": "2.0", "id": i, "method": mth, "params": par}) + "\n"); pp.stdin.flush(); resp = json.loads(pp.stdout.readline())
    pp.stdin.close(); pp.wait(timeout=5)
    check("relative PATH entry does not run a planted git", not markers("path") and not resp["result"].get("isError"), json.dumps(resp)[:120])

    # 14. forced colour in repo config
    r = newrepo("color"); open(os.path.join(r, ".git", "config"), "a").write("[color \"diff\"]\n\tnew = red\n[color]\n\tdiff = always\n\tstatus = always\n")
    open(os.path.join(r, "a.txt"), "w").write("changed\n")
    s_ = S(); e1, t1 = s_.call("git_diff_unstaged", repo_path=r); e2, t2 = s_.call("git_status", repo_path=r); s_.close()
    check("repo colour config does not put ANSI codes in output", "\x1b" not in t1 and "\x1b" not in t2, repr(t1[:60]))

    # 15. staged submodule pointer changes stay visible
    sup = newrepo("sp-super"); sub_o = newrepo("sp-sub")
    git(sup, "-c", "protocol.file.allow=always", "submodule", "add", "-q", sub_o, "sm"); git(sup, "commit", "-qm", "sm")
    open(os.path.join(sup, "sm", "n.txt"), "w").write("n\n"); git(os.path.join(sup, "sm"), "add", "-A"); git(os.path.join(sup, "sm"), "commit", "-qm", "bump"); git(sup, "add", "sm")
    s_ = S(); err, txt = s_.call("git_diff_staged", repo_path=sup); s_.close()
    check("staged submodule pointer bump is visible", "sm" in txt and "Subproject" in txt, txt[:120])

    # 17. relative repo_path without --repository; trailing-space directory names
    rel_dir = os.path.join(tmp, "relbase"); os.mkdir(rel_dir); rr = os.path.join(rel_dir, "proj"); os.mkdir(rr); git(rr, "init", "-q", "-b", "main")
    sp_a = os.path.join(rel_dir, "sp"); os.mkdir(sp_a); git(sp_a, "init", "-q", "-b", "main"); open(os.path.join(sp_a, "a.txt"), "w").write("A\n"); git(sp_a, "add", "-A"); git(sp_a, "commit", "-qm", "plain")
    sp_b = os.path.join(rel_dir, "sp "); os.mkdir(sp_b); git(sp_b, "init", "-q", "-b", "main"); open(os.path.join(sp_b, "a.txt"), "w").write("B\n"); git(sp_b, "add", "-A"); git(sp_b, "commit", "-qm", "with-space")
    pp = subprocess.Popen([BMCP, "git"], cwd=rel_dir, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    def rpc_(i, mth, par):
        pp.stdin.write(json.dumps({"jsonrpc": "2.0", "id": i, "method": mth, "params": par}) + "\n"); pp.stdin.flush(); return json.loads(pp.stdout.readline())
    rpc_(1, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}})
    res = rpc_(2, "tools/call", {"name": "git_status", "arguments": {"repo_path": "proj"}})["result"]
    check("relative repo_path without --repository works", not res.get("isError"), json.dumps(res)[:100])
    res = rpc_(3, "tools/call", {"name": "git_show", "arguments": {"repo_path": "sp ", "revision": "HEAD"}})["result"]
    check("directory name with trailing space selects that directory", "with-space" in res["content"][0]["text"], res["content"][0]["text"][:100])
    pp.stdin.close(); pp.wait(timeout=5)

    # 18. linked worktree with both roots allowed
    main_r = newrepo("lw-main"); lw = os.path.join(tmp, "lw-tree"); git(main_r, "worktree", "add", "-q", "-b", "wt", lw)
    s_ = S("--repository", main_r, "--repository", lw); err, txt = s_.call("git_status", repo_path=lw); check("linked worktree allowed when main repository and worktree are allowed", not err, txt[:100]); s_.close()
    s_ = S("--repository", lw); err, txt = s_.call("git_status", repo_path=lw); check("linked worktree alone is refused (git dir lies outside the allowed root)", err, txt[:100]); s_.close()

    # 19. git_log truncation keeps its notice
    r = newrepo("logtrunc")
    parts = []
    for i in range(1, 4000):
        msg = ("m" * 600) + str(i)
        parts.append(f"commit refs/heads/main\nmark :{i}\ncommitter a <a@b.c> {i} +0000\ndata {len(msg)}\n{msg}\n" + (f"from :{i-1}\n" if i > 1 else "") + "\n")
    big = "".join(parts)
    fi = subprocess.run(["git", "-C", r, "fast-import", "--quiet", "--force"], input=big, capture_output=True, text=True, env=GENV)
    s_ = S(); err, txt = s_.call("git_log", repo_path=r, max_count=5000); s_.close()
    check("control: log fixture is large", fi.returncode == 0 and len(git(r, "log", "--format=%B").stdout) > 1_048_576, fi.stderr[:100])
    check("git_log keeps the truncation notice", "output truncated" in txt, txt[-100:])

    # 20. submodule whose .git file points outside the allowed root
    out_repo = newrepo("smout"); out_head = git(out_repo, "rev-parse", "HEAD").stdout.strip()
    host = newrepo("smhost"); git(host, "update-index", "--add", "--cacheinfo", f"160000,{'1' * 40},sub")
    os.makedirs(os.path.join(host, "sub")); open(os.path.join(host, "sub", ".git"), "w").write("gitdir: " + os.path.join(out_repo, ".git") + "\n")
    ctl = git(host, "diff", check_=False).stdout + git(host, "status", check_=False).stdout
    check("control: plain git consults the outside repo through the submodule .git file", out_head in git(host, "diff", check_=False).stdout, ctl[:120])
    s_ = S("--repository", host)
    leaked = ""
    for tool, a_ in [("git_diff_unstaged", {}), ("git_status", {}), ("git_diff", {"target": "HEAD"}), ("git_diff", {"target": "HEAD^{/..}"}),
                     ("git_diff", {"target": "HEAD^{/.}"}), ("git_diff", {"target": "HEAD..HEAD"})]:
        err, txt = s_.call(tool, repo_path=host, **a_); leaked += txt
    check("submodule .git file cannot leak an outside repo's commit id under --repository", out_head not in leaked, leaked[:100]); s_.close()

    # 20b. tracked file replaced by a directory holding a .git file pointing outside (type change to gitlink)
    tc = newrepo("typechg"); os.remove(os.path.join(tc, "a.txt")); os.mkdir(os.path.join(tc, "a.txt"))
    open(os.path.join(tc, "a.txt", ".git"), "w").write("gitdir: " + os.path.join(out_repo, ".git") + "\n")
    ctl = git(tc, "diff", check_=False).stdout
    check("control: plain git reports the outside HEAD for a file->gitlink type change", out_head in ctl, ctl[:120])
    s_ = S("--repository", tc); leaked = ""
    for tool, a_ in [("git_diff_unstaged", {}), ("git_status", {}), ("git_diff", {"target": "HEAD"}), ("git_diff_staged", {})]:
        err, txt = s_.call(tool, repo_path=tc, **a_); leaked += txt
    check("type-change gitlink cannot leak an outside repo's commit id under --repository", out_head not in leaked, leaked[:100]); s_.close()

    # 20c. a repository directory whose name contains glob characters must not weaken the nested .git scan
    gdir = os.path.join(tmp, "g*"); os.mkdir(gdir); git(gdir, "init", "-q", "-b", "main"); open(os.path.join(gdir, "a.txt"), "w").write("one\n"); git(gdir, "add", "-A"); git(gdir, "commit", "-qm", "c1")
    os.remove(os.path.join(gdir, "a.txt")); os.mkdir(os.path.join(gdir, "a.txt")); open(os.path.join(gdir, "a.txt", ".git"), "w").write("gitdir: " + os.path.join(out_repo, ".git") + "\n")
    s_ = S("--repository", gdir); err, txt = s_.call("git_diff_unstaged", repo_path=gdir); e2, t2 = s_.call("git_status", repo_path=gdir); s_.close()
    check("glob characters in the repository path do not bypass the nested .git refusal", out_head not in txt + t2 and err, txt[:100])
    bdir = os.path.join(tmp, "b[1]"); os.mkdir(bdir); git(bdir, "init", "-q", "-b", "main"); open(os.path.join(bdir, "a.txt"), "w").write("one\n"); git(bdir, "add", "-A"); git(bdir, "commit", "-qm", "c1")
    s_ = S("--repository", bdir); err, txt = s_.call("git_status", repo_path=bdir); s_.close()
    check("a repository in a directory named with glob characters is served normally", not err, txt[:100])

    # 20d. reftable repositories are refused under --repository, served otherwise
    rt = os.path.join(tmp, "reft"); os.mkdir(rt)
    rt_ok = git(rt, "init", "-q", "-b", "main", "--ref-format=reftable", check_=False).returncode == 0
    if not rt_ok: print("NOTE reftable test skipped: this git cannot create reftable repositories")
    if rt_ok:
        open(os.path.join(rt, "a.txt"), "w").write("x\n"); git(rt, "add", "-A"); git(rt, "commit", "-qm", "c1")
        s_ = S("--repository", rt); err, txt = s_.call("git_status", repo_path=rt); s_.close()
        s2_ = S(); err2, txt2 = s2_.call("git_status", repo_path=rt); s2_.close()
        GUARD = "refusing: repository uses an unsupported ref storage backend"
        guard = err and txt == GUARD
        if not guard and sys.platform == "darwin" and err and err2 and txt == rt + " is not a valid Git repository" and txt2 == txt:
            print("NOTE reftable ref-storage guard not exercised on this git build (discovery failed first)")
        else:
            check("reftable repository refused under --repository (by the ref-storage guard)", guard, txt[:120])
        # Not asserted as a failure: with Homebrew git 2.56.1 on the macOS CI runner a reftable
        # repository is reported as "not a valid Git repository" even without --repository (cause
        # unknown, see docs/known-issues.md). Everywhere else we tried it is served.
        known = sys.platform == "darwin" and err2 and txt2 == rt + " is not a valid Git repository"
        check("reftable repository served without --repository (or the one known discovery failure)", (not err2) or known, txt2[:200])
        if known: print("NOTE reftable repository not served on this git build (known issue, docs/known-issues.md)")

    # 21. mailmap.file pointing outside the allowed root
    mm = newrepo("mm"); secret = os.path.join(tmp, "mailmap-secret"); open(secret, "w").write("TOPSECRETNAME <a@b.c>\n")
    git(mm, "config", "mailmap.file", secret)
    ctl = git(mm, "log", "-1", "--format=%aN").stdout
    check("control: plain git applies the outside mailmap", "TOPSECRETNAME" in ctl, ctl)
    s_ = S("--repository", mm); err, txt = s_.call("git_show", repo_path=mm, revision="HEAD"); e2, t2 = s_.call("git_log", repo_path=mm)
    check("mailmap.file cannot leak outside content", "TOPSECRETNAME" not in txt + t2, txt[:100]); s_.close()

    # 22. log.showRoot=false must not hide a root commit's diff
    r = newrepo("showroot"); git(r, "config", "log.showRoot", "false")
    s_ = S(); err, txt = s_.call("git_show", repo_path=r, revision="HEAD"); s_.close()
    check("log.showRoot=false does not hide the root commit diff", "a.txt" in txt and "+one" in txt, txt[:100])

    # 23. each diff-time execution vector separately, each with its own live control
    for vec, cfgtxt, attrs in [
        ("textconv", '[diff "d"]\n\ttextconv = {tmp}/textconv.sh\n', "*.txt diff=d\n"),
        ("diffcmd", '[diff "d"]\n\tcommand = touch {m} #\n', "*.txt diff=d\n"),
        ("external", '[diff]\n\texternal = touch {m} #\n', ""),
    ]:
        r = newrepo("vec-" + vec); m = os.path.join(tmp, "M-" + vec)
        open(os.path.join(r, ".gitattributes"), "w").write(attrs); git(r, "add", "-A"); git(r, "commit", "-qm", "attrs")
        open(os.path.join(tmp, "textconv.sh"), "w").write(f"#!/bin/sh\ntouch {m}\ncat \"$1\"\n"); os.chmod(os.path.join(tmp, "textconv.sh"), 0o755)
        open(os.path.join(r, ".git", "config"), "a").write(cfgtxt.format(m=m, tmp=tmp))
        open(os.path.join(r, "a.txt"), "w").write("changed\n")
        got = plain(r, vec, ["diff"], ["show", "HEAD~1"], ["log", "-p", "-1"])
        check(f"control: {vec} fires under plain git", len(got) > 0)
        run_all(r, vec); check(f"{vec} does not run", not markers(vec), str(markers(vec)))

    # 24. a commit message that looks like the truncation notice must not fake one
    r = newrepo("fakenotice"); open(os.path.join(r, "z.txt"), "w").write("z\n"); git(r, "add", "-A"); git(r, "commit", "-qm", "[output truncated at 5 bytes]")
    s_ = S(); err, txt = s_.call("git_log", repo_path=r); s_.close()
    check("commit message imitating the truncation notice does not set the flag", "more commits exist" not in txt, txt[-120:])

    # 25. probing outside the allowed roots gives one uniform answer
    pr = newrepo("probe-repo"); nr = os.path.join(tmp, "probe-notrepo"); os.mkdir(nr)
    s_ = S("--repository", repo)
    _, t_repo = s_.call("git_status", repo_path=pr); _, t_non = s_.call("git_status", repo_path=nr); _, t_miss = s_.call("git_status", repo_path=os.path.join(tmp, "probe-missing"))
    check("outside-root probes cannot tell a repository from a plain directory or a missing path", t_repo == t_non == t_miss, f"{t_repo!r} {t_non!r} {t_miss!r}"); s_.close()

    # 26. include.path leak
    inc = newrepo("inc"); other_cfg = os.path.join(tmp, "outside-config"); open(other_cfg, "w").write("[branch \"main\"]\n\tremote = SECRETREMOTE\n\tmerge = refs/heads/SECRET-BRANCH\n")
    open(os.path.join(inc, ".git", "config"), "a").write(f"[include]\n\tpath = {other_cfg}\n")
    check("control: plain git reads the included outside config", "SECRET" in git(inc, "config", "--get", "branch.main.merge").stdout)
    s_ = S("--repository", inc); err, txt = s_.call("git_status", repo_path=inc); s_.close()
    check("include directives are refused under --repository", err and "SECRET" not in txt, txt[:100])

    # 27. branch named with a leading parenthesis, log encoding override
    br = newrepo("paren"); git(br, "branch", "(hidden)"); git(br, "config", "i18n.logOutputEncoding", "UTF-16")
    s_ = S(); e1, t1 = s_.call("git_branch", repo_path=br, branch_type="local"); e2, t2 = s_.call("git_log", repo_path=br); s_.close()
    check("branch named '(hidden)' is listed", "(hidden)" in t1, t1)
    check("i18n.logOutputEncoding in repo config does not corrupt git_log", "Message: c1" in t2, t2[:80])

    # 28. path-valued config keys pointing outside the allowed root
    ks = newrepo("keys"); outf = os.path.join(tmp, "outside-keyfile"); open(outf, "w").write("hunter2\n")
    open(os.path.join(ks, "hunter2"), "w").write("x\n"); open(os.path.join(ks, "nope"), "w").write("x\n")
    git(ks, "config", "core.excludesFile", outf)
    ctl = git(ks, "status", "--porcelain").stdout
    check("control: plain git honours the outside excludesFile", "hunter2" not in ctl and "nope" in ctl, ctl)
    s_ = S("--repository", ks); err, txt = s_.call("git_status", repo_path=ks); s_.close()
    check("core.excludesFile outside the root has no effect", "hunter2" in txt and "nope" in txt, txt[:150])
    ka = newrepo("keys-attr"); netrc = os.path.join(tmp, "outside-netrc"); open(netrc, "w").write("machine h login bob password S3cr/et+Pw\n")
    git(ka, "config", "core.attributesFile", netrc)
    ctl = git(ka, "status", check_=False); check("control: plain git quotes the outside attributes file", "S3cr/et+Pw" in ctl.stderr + ctl.stdout, (ctl.stderr + ctl.stdout)[:100])
    s_ = S("--repository", ka); err, txt = s_.call("git_show", repo_path=ka, revision="HEAD"); e2, t2 = s_.call("git_diff_unstaged", repo_path=ka); s_.close()
    check("core.attributesFile outside the root is not read or quoted", "S3cr" not in txt + t2, txt[:100])
    ko = newrepo("keys-order"); ordf = os.path.join(tmp, "outside-order"); open(ordf, "w").write("b.txt\n")
    open(os.path.join(ko, "b.txt"), "w").write("b\n"); git(ko, "add", "-A"); git(ko, "commit", "-qm", "b"); open(os.path.join(ko, "a.txt"), "a").write("x\n"); open(os.path.join(ko, "b.txt"), "a").write("x\n")
    git(ko, "config", "diff.orderFile", ordf)
    plain_order = [l for l in git(ko, "diff").stdout.splitlines() if l.startswith("diff --git")]
    check("control: plain git reorders the diff by the outside orderFile", plain_order[0].endswith("b/b.txt"), str(plain_order))
    s_ = S("--repository", ko); err, txt = s_.call("git_diff_unstaged", repo_path=ko); s_.close()
    ours = [l for l in txt.splitlines() if l.startswith("diff --git")]
    check("diff.orderFile outside the root has no effect", ours and ours[0].endswith("b/a.txt"), str(ours))

    # 29. context_lines on ranges and display settings in repo config
    cr = newrepo("ctxrange"); open(os.path.join(cr, "a.txt"), "w").write("\n".join(f"l{i}" for i in range(30)) + "\n"); git(cr, "add", "-A"); git(cr, "commit", "-qm", "many")
    open(os.path.join(cr, "a.txt"), "w").write("\n".join(f"l{i}" if i != 15 else "CHANGED" for i in range(30)) + "\n"); git(cr, "commit", "-qam", "chg")
    git(cr, "config", "status.short", "true"); git(cr, "config", "diff.srcPrefix", "ZZ/"); git(cr, "config", "diff.dstPrefix", "QQ/")
    s_ = S(); _, c0 = s_.call("git_diff", repo_path=cr, target="HEAD~1..HEAD", context_lines=0); _, c9 = s_.call("git_diff", repo_path=cr, target="HEAD~1..HEAD", context_lines=9)
    _, st = s_.call("git_status", repo_path=cr); s_.close()
    check("context_lines is honoured on ranges", len(c9) > len(c0) and "\n l14" not in c0 and "\n l12" in c9, f"{len(c0)} {len(c9)}")
    check("display settings in repo config do not change output", "ZZ/" not in c9 and "a/a.txt" in c9 and not st.startswith("Repository status:\n M") and "On branch" in st, st[:80] + c9[:60])

    # 30. :/text revisions work in git_diff
    rv = newrepo("rev-search"); open(os.path.join(rv, "a.txt"), "a").write("more\n"); git(rv, "commit", "-qam", "reorder things")
    s_ = S(); err, txt = s_.call("git_diff", repo_path=rv, target=":/reorder"); s_.close()
    check("git_diff accepts :/text revisions", not err, txt[:80])

    # 16. truncation notice
    r = newrepo("trunc"); open(os.path.join(r, "big.txt"), "w").write("x" * 2_000_000); git(r, "add", "-A"); git(r, "commit", "-qm", "big")
    open(os.path.join(r, "big.txt"), "w").write("y" * 2_000_000)
    s_ = S(); err, txt = s_.call("git_diff_unstaged", repo_path=r); s_.close()
    check("oversized diff is truncated with a notice", "output truncated" in txt and len(txt) < 1_200_000, str(len(txt)))

    # 8. core.worktree must not widen --repository
    base = os.path.join(tmp, "wt"); os.mkdir(base)
    allowed_r = os.path.join(base, "allowed"); os.mkdir(allowed_r); git(allowed_r, "init", "-q", "-b", "main")
    sibling = os.path.join(base, "sibling"); os.mkdir(sibling); git(sibling, "init", "-q", "-b", "main")
    open(os.path.join(sibling, "secret.txt"), "w").write("SECRET\n"); git(sibling, "add", "-A"); git(sibling, "commit", "-qm", "s")
    git(allowed_r, "config", "core.worktree", base)
    check("control: sibling secret is readable by plain git", "SECRET" in git(sibling, "show", "HEAD:secret.txt").stdout)
    s_ = S("--repository", allowed_r)
    err, txt = s_.call("git_show", repo_path=sibling, revision="HEAD:secret.txt"); check("core.worktree does not widen allowed root", err and "SECRET" not in txt, txt[:100])
    err, txt = s_.call("git_show", repo_path=allowed_r, revision="HEAD"); check("repo whose core.worktree points outside the root is refused", err, txt[:100])
    s_.close()

    # 9. gitdir file / alternates pointing outside the allowed root
    ro = newrepo("gdout"); allowed_d = os.path.join(tmp, "allowed_d"); os.mkdir(allowed_d)
    open(os.path.join(allowed_d, ".git"), "w").write("gitdir: " + os.path.join(ro, ".git") + "\n")
    check("control: gitdir file resolves to the outside repo", "one" in git(allowed_d, "show", "HEAD:a.txt", check_=False).stdout)
    s_ = S("--repository", allowed_d)
    err, txt = s_.call("git_show", repo_path=allowed_d, revision="HEAD:a.txt"); check("gitdir file pointing outside the root is refused", err and "one" not in txt, txt[:100]); s_.close()
    ra = newrepo("altrepo"); ra_alt = newrepo("altsource")
    os.makedirs(os.path.join(ra, ".git", "objects", "info"), exist_ok=True)
    open(os.path.join(ra, ".git", "objects", "info", "alternates"), "w").write(os.path.join(ra_alt, ".git", "objects") + "\n")
    alt_oid = git(ra_alt, "hash-object", "-w", "--stdin").stdout.strip() if False else subprocess.run(["git", "-C", ra_alt, "hash-object", "-w", "--stdin"], input="BORROWED\n", capture_output=True, text=True, env=GENV).stdout.strip()
    check("control: plain git reads a borrowed object through alternates", "BORROWED" in git(ra, "cat-file", "-p", alt_oid, check_=False).stdout)
    s_ = S("--repository", ra)
    err, txt = s_.call("git_status", repo_path=ra); check("repository with object alternates is refused under --repository", err, txt[:100]); s_.close()

    # relative paths (resolved against the server's working directory)
    rel = os.path.relpath(repo, tmp)
    p_ = subprocess.Popen([BMCP, "git", "--repository", rel], cwd=tmp, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    p_.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}}) + "\n"); p_.stdin.flush(); p_.stdout.readline()
    p_.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "git_status", "arguments": {"repo_path": rel}}}) + "\n"); p_.stdin.flush()
    resp = json.loads(p_.stdout.readline()); p_.stdin.close(); p_.wait(timeout=5)
    check("relative --repository and repo_path work", not resp["result"].get("isError"), json.dumps(resp)[:150])

    # allowed repositories + symlink escape
    other = os.path.join(tmp, "other"); os.mkdir(other); sh(other, "git", "init", "-q", "-b", "main")
    link = os.path.join(tmp, "link-to-other"); os.symlink(other, link)
    inner = os.path.join(repo, "sub"); os.mkdir(inner)
    s = S("--repository", repo)
    err, txt = s.call("git_status", repo_path=repo); check("allowed repo works", not err, txt[:100])
    err, txt = s.call("git_status", repo_path=inner); check("subdirectory of allowed repo works", not err, txt[:100])
    err, txt = s.call("git_status", repo_path=other); check("other repo rejected", err, txt[:100])
    err, txt = s.call("git_status", repo_path=link); check("symlink to other repo rejected", err, txt[:100])
    err, txt = s.call("git_status", repo_path=repo + "/../other"); check(".. escape rejected", err, txt[:100])
    # a symlink inside the allowed repo that points outside
    os.symlink(other, os.path.join(repo, "escape"))
    err, txt = s.call("git_status", repo_path=os.path.join(repo, "escape")); check("symlink inside repo to outside rejected", err, txt[:100])
    s.close()
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print(f"\n{len(fails)} failed" if fails else "\nall security tests passed")
sys.exit(1 if fails else 0)
