import subprocess,json,time,sys,statistics
def uss(pid):
    t=0
    for l in open(f'/proc/{pid}/smaps_rollup'):
        if l.startswith(('Private_Clean','Private_Dirty')): t+=int(l.split()[1])
    return t/1024
def run(cmd):
    t=time.time(); p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    def s(o): p.stdin.write((json.dumps(o)+"\n").encode()); p.stdin.flush()
    s({"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"t","version":"1"}}}); p.stdout.readline()
    s({"jsonrpc":"2.0","method":"notifications/initialized"}); s({"jsonrpc":"2.0","id":2,"method":"tools/list"})
    l=json.loads(p.stdout.readline()); n=len(l['result']['tools']); dt=(time.time()-t)*1000
    u=uss(p.pid); p.kill(); p.wait(); return dt,u,n
cmds=json.loads(sys.argv[1]); R={k:[] for k in cmds}
for i in range(15):
    for k,c in cmds.items(): R[k].append(run(c))
for k,v in R.items(): print(f"{k:28s} start->tools/list {statistics.median(x[0] for x in v):7.1f} ms  idle USS {statistics.median(x[1] for x in v):6.1f} MB  tools={v[0][2]}")
