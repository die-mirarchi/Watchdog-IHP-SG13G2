import sys, json
from multiprocessing import Pool
from cm import *
cs=['mos_tt','mos_ss','mos_ff','mos_sf','mos_fs']
def jobs(vn,mp0w=None,res=None,rcs=('res_typ',)):
    J=[(vn,c,t,v,'cap_typ',r,mp0w,res) for r in rcs for c in cs for t in [-40,27,85] for v in [1.08,1.32]]
    rw=rcs[-1]; rb=rcs[1] if len(rcs)>1 else rcs[0]
    J+=[(vn,'mos_ss',-40,1.08,'cap_wcs',rw,mp0w,res),(vn,'mos_ss',85,1.08,'cap_wcs',rw,mp0w,res),(vn,'mos_ff',-40,1.32,'cap_bcs',rb,mp0w,res),(vn,'mos_ff',85,1.32,'cap_bcs',rb,mp0w,res)]
    return J
def summary(R):
    ok=[r for r in R if r.get('ok')]
    s=f"PASS {len(ok)}/{len(R)}"
    if ok:
        d=[x for r in ok for x in (r['det0'],r['det1'])]
        s+=f"; det {min(d)}-{max(d)} us (x{max(d)/min(d):.1f}); Vmax {min(r['vmax'] for r in ok)}-{max(r['vmax'] for r in ok)} mV; I {min(r['I'] for r in ok)}-{max(r['I'] for r in ok)} nA"
    return s
if __name__=='__main__':
    cfg=json.loads(sys.argv[1])
    J=jobs(cfg['vn'],cfg.get('mp0w'),cfg.get('res'),tuple(cfg.get('rcs',['res_typ'])))
    with Pool(2) as p: R=p.map(run,J)
    json.dump(R,open(f"res_{cfg['vn']}.json",'w'),indent=1)
    for r in R:
        if not r.get('ok'): print('FALLA',r)
    print(cfg['vn'],summary(R))
