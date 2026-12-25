#!/bin/sh
# Re-measure everything and rewrite bench/receipts.json + the tables.
# Usage: bench/refresh.sh REPO OFFICIAL_GIT_SERVER CYANHEADS_DIR OFFICIAL_VENV
# REPO: a small git repo to run the calls against; the others point at already installed servers.
set -e
REPO=$1; OFFICIAL=$2; CY=$3; VENV=$4
D=$(mktemp -d "${TMPDIR:-/tmp}/bmcp-refresh.XXXXXX")
# machine state before/after (memory, swap, load) is recorded in the receipts
state() { python3 -c "import json,time;m=dict(l.split(':') for l in open('/proc/meminfo'));print(json.dumps({'time_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'mem_available_mb':int(m['MemAvailable'].split()[0])//1024,'swap_used_mb':(int(m['SwapTotal'].split()[0])-int(m['SwapFree'].split()[0]))//1024,'loadavg':open('/proc/loadavg').read().split()[:3]}))"; }
state > "$D/state_before.json"
python3 bench/harness.py --suite git --out "$D/main.json" --runs 30 --calls 15 --repo "$REPO" \
  --sizes "bmcp=build/bmcp;official=$VENV;cyanheads=$CY/node_modules" \
  "bmcp=build/bmcp git" "official=$OFFICIAL" \
  "cyanheads@cyanheads=env MCP_TRANSPORT_TYPE=stdio node $CY/node_modules/.bin/git-mcp-server" \
  "uvx-warm=uvx mcp-server-git" "npx-warm@cyanheads=env MCP_TRANSPORT_TYPE=stdio npx -y @cyanheads/git-mcp-server"
python3 bench/spawns.py "$REPO" "bmcp=build/bmcp git" "official=$OFFICIAL" > bench/spawns.json
python3 bench/cold.py "$D/cold.json" 3
state > "$D/state_after.json"
python3 - "$D" "$REPO" "$VENV" "$CY" <<'PY'
import hashlib, json, subprocess, sys
d, repo = sys.argv[1], sys.argv[2]
def out(*a): return subprocess.run(a, capture_output=True, text=True).stdout.strip()
def versions(_):
    return {"bmcp": subprocess.run(["build/bmcp", "--version"], capture_output=True, text=True).stdout.strip() or "see sha256", "git": out("git", "--version"), "node": out("node", "-v"),
            "blood": out("blood", "--version").split(" (")[0],
            "uvx mcp-server-git": out("uvx", "--from", "mcp-server-git", "python", "-c", "import importlib.metadata as m;print(m.version('mcp-server-git'))") or "unknown",
            "installed official (direct)": out(sys.argv[3] + "/bin/python", "-c", "import importlib.metadata as m;print(m.version('mcp-server-git'), 'mcp', m.version('mcp'), 'python', __import__('platform').python_version())"),
            "@cyanheads/git-mcp-server": json.load(open(sys.argv[4] + "/node_modules/@cyanheads/git-mcp-server/package.json"))["version"]}
import os
m = json.load(open(d + "/main.json"))
m["run_conditions"] = {"before": json.load(open(d + "/state_before.json")), "after": json.load(open(d + "/state_after.json")), "bmcp_binary": os.environ.get("BMCP_BINARY_DESC", "build/bmcp")}; m["cold_launch_ms_NOT_STARTUP"] = json.load(open(d + "/cold.json"))
m["spawns_per_call"] = json.load(open("bench/spawns.json"))
m["bmcp_binary_sha256"] = hashlib.sha256(open("build/bmcp", "rb").read()).hexdigest()
m["notes"] = {"launch": "uvx-warm / npx-warm: package cached; cold: empty cache incl. download, timed to the initialize answer (bench/cold.py, 3 runs), not startup",
 "harness": "bench/harness.py git suite; process trees walk every thread's children; 10 concurrent sessions after one git_status each; USS = Private_Clean+Private_Dirty; --repository NOT used",
 "versions": versions(repo)}
s = json.dumps(m, indent=1).replace(repo, "<repo>")
open("bench/receipts.json", "w").write(s)
PY
sed -i "s#$REPO#<repo>#g" bench/spawns.json
python3 bench/render.py > "$D/table.md"
python3 - "$D" <<'PY'
import sys
t = open(sys.argv[1] + "/table.md").read().split("\n\ngit processes")[0]
b = open("BENCHMARKS.md").read(); i = b.index("| | bmcp git"); j = b.index("\n\ngit process counts"); open("BENCHMARKS.md", "w").write(b[:i] + t + b[j:])
r = open("README.md").read(); i = r.index("| | bmcp git"); j = r.index("\n\n", i); open("README.md", "w").write(r[:i] + t + r[j:])
PY
echo refreshed
