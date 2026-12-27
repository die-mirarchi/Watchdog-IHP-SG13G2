import sys, json, subprocess, os
from concurrent.futures import ThreadPoolExecutor
from runset2 import jobs
from runset import summary
cfgf=sys.argv[1]; full=len(sys.argv)>2 and sys.argv[2]=='full'
cfgs=json.load(open(cfgf)); out=cfgf.replace('.json','_res.jsonl')
done=set()
if os.path.exists(out):
    for l in open(out): done.add(json.dumps(json.loads(l)['job']))
J=[j for vn in cfgs for j in jobs(vn,full)]
def one(j):
    if json.dumps(list(j)) in done: return
    for ms in [None,'1u','0.2u']:
        try:
            a=['python3','one.py',cfgf,json.dumps(list(j))]+([ms] if ms else [])
            o=subprocess.run(a,capture_output=True,text=True,timeout=150).stdout
            L=[x for x in o.splitlines() if x.startswith('RESULT')]
            if L:
                r=json.loads(L[0][6:]); r['job']=list(j); r['ms']=ms
                if r.get('ok') is not None: break
        except subprocess.TimeoutExpired: r=dict(job=list(j),ok=None,err='timeout',ms=ms)
    with open(out,'a') as f: f.write(json.dumps(r)+'\n')
with ThreadPoolExecutor(2) as ex: list(ex.map(one,J))
R=[json.loads(l) for l in open(out)]
for vn in cfgs:
    G=[r for r in R if r['job'][0]==vn]
    for r in G:
        if not r.get('ok'): print('FALLA',r)
    print(vn,summary(G))
