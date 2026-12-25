#!/usr/bin/env python3
"""Prints the markdown benchmark table from bench/receipts.json (docs are pasted from this)."""
import json
m = json.load(open(__file__.rsplit("/", 1)[0] + "/receipts.json")); r = m["results"]; ib = m["install_bytes"]
cold = m["cold_launch_ms_NOT_STARTUP"]
cols = [("bmcp git", "bmcp"), ("mcp-server-git (direct)", "official"), ("cyanheads/git-mcp-server (direct)", "cyanheads@cyanheads")]
def row(label, f): print("| " + label + " | " + " | ".join(f(k) for _, k in cols) + " |")
print("| | " + " | ".join(n for n, _ in cols) + " |\n|---|---|---|---|")
row("Start to first `tools/list`, median (once per session)", lambda k: f"{r[k]['startup_ms']['median']:.1f} ms")
row("Same, via launcher, package cached", lambda k: {"official": f"`uvx` {r['uvx-warm']['startup_ms']['median']:.0f} ms", "cyanheads@cyanheads": f"`npx` {r['npx-warm@cyanheads']['startup_ms']['median']:.0f} ms"}.get(k, "n/a"))
row("Cold cache incl. download (3 runs, not startup)", lambda k: {"official": f"`uvx` {sorted(cold['uvx mcp-server-git'])[1]:.0f} ms", "cyanheads@cyanheads": f"`npx` {sorted(cold['npx @cyanheads/git-mcp-server'])[1]:.0f} ms"}.get(k, "n/a"))
row("RSS, one session (process tree)", lambda k: f"{r[k]['rss_after_list_kb']['median']/1024:.1f} MB")
row("RSS, one session via launcher", lambda k: {"official": f"`uvx` {r['uvx-warm']['rss_after_list_kb']['median']/1024:.1f} MB", "cyanheads@cyanheads": f"`npx` {r['npx-warm@cyanheads']['rss_after_list_kb']['median']/1024:.1f} MB"}.get(k, "n/a"))
row("10 sessions: RSS / PSS / **USS** (sum)", lambda k: f"{r[k]['sessions']['rss_kb_median']/1024:.0f} / {r[k]['sessions']['pss_kb_median']/1024:.0f} / **{r[k]['sessions']['uss_kb_median']/1024:.1f} MB**")
row("10 sessions via launcher: USS (sum)", lambda k: {"official": f"`uvx` {r['uvx-warm']['sessions']['uss_kb_median']/1024:.0f} MB", "cyanheads@cyanheads": f"`npx` {r['npx-warm@cyanheads']['sessions']['uss_kb_median']/1024:.0f} MB"}.get(k, "n/a"))
row("Install size (runtime not counted)", lambda k: f"{ib[k.split('@')[0]]/1e6:.2f} MB")
row("status / log / unstaged diff / show call, median ms", lambda k: " / ".join(f"{r[k]['call_ms'][t]['median']:.1f}" for t in ("status", "log", "diff", "show")))
print()
print("git processes started in a fresh session plus first call (status / log / show): " + "; ".join(f"{k}: " + " / ".join(str(len(v[t])) for t in ("git_status", "git_log", "git_show")) for k, v in m["spawns_per_call"].items()))
print("git processes started by a second call in the same session (status / log / show): " + "; ".join(f"{k}: " + " / ".join(str(len(v[t + "_second_call"])) for t in ("git_status", "git_log", "git_show")) for k, v in m["spawns_per_call"].items()))
