import subprocess, itertools, json, os, numpy as np, concurrent.futures as cf
MOD='/home/claude/pdk/IHP-Open-PDK/ihp-sg13g2/libs.tech/ngspice/models'
STD='/home/claude/pdk/IHP-Open-PDK/ihp-sg13g2/libs.ref/sg13g2_stdcell/spice/sg13g2_stdcell.spice'
os.makedirs('por',exist_ok=True)
def run(job):
    m,t,r=job; tg=f'{m}_{t}_{r}'
    d=f"""* por dc
.lib {MOD}/cornerMOSlv.lib mos_{m}
.lib {MOD}/cornerRES.lib res_{r}
.lib {MOD}/cornerCAP.lib cap_typ
.include {STD}
.include /home/claude/sim/v10/analog_v10.spice
.temp {t}
.option method=gear maxord=2 reltol=1e-3
VDD VDD 0 0
VSS VSS 0 0
x1 PRN VDD VSS wd_por
.control
set wr_singlescale
dc VDD 0 1.4 1m
wrdata /home/claude/sim/v10/por/{tg}_up.txt v(prn) v(x1.vok) i(VDD)
dc VDD 1.4 0 -1m
wrdata /home/claude/sim/v10/por/{tg}_dn.txt v(prn) v(x1.vok)
.endc
.end
"""
    f=f'por/{tg}.sp'; open(f,'w').write(d); subprocess.run(['ngspice','-b',f],capture_output=True,text=True,timeout=600)
    def thr(fn,up):
        a=np.genfromtxt(fn); v,y=a[:,0],a[:,1]; dd=(y-v/2)
        ok=v>0.35
        idx=[i for i in range(len(v)-1) if ok[i] and ok[i+1] and dd[i]*dd[i+1]<=0]
        if not idx: return None
        i=idx[0] if up else idx[0]
        return float(v[i]+(v[i+1]-v[i])*(-dd[i])/(dd[i+1]-dd[i]))
    up=thr(f'por/{tg}_up.txt',True); dn=thr(f'por/{tg}_dn.txt',False)
    a=np.genfromtxt(f'por/{tg}_up.txt'); i12=np.argmin(abs(a[:,0]-1.2)); idd=-a[i12,3]*1e6
    return dict(m=m,t=t,r=r,up=up,dn=dn,idd12=idd)
jobs=list(itertools.product(['tt','ss','ff','sf','fs'],[-40,27,85],['typ','wcs','bcs']))
with cf.ThreadPoolExecutor(2) as ex: R=list(ex.map(run,jobs))
json.dump(R,open('por_res.json','w'),indent=0)
for r in R: print(r)
ups=[r['up'] for r in R if r['up']]; dns=[r['dn'] for r in R if r['dn']]
print('up %.3f-%.3f dn %.3f-%.3f hys %.0f-%.0f mV'%(min(ups),max(ups),min(dns),max(dns),min(r['up']-r['dn'] for r in R)*1e3,max(r['up']-r['dn'] for r in R)*1e3), 'n',len(ups),len(dns))
