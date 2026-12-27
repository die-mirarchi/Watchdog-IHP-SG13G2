import os, subprocess, itertools, concurrent.futures as cf
HERE=os.path.dirname(os.path.abspath(__file__))
MOD='/home/claude/pdk/IHP-Open-PDK/ihp-sg13g2/libs.tech/ngspice/models'
OUT=HERE+'/out'; os.makedirs(OUT,exist_ok=True)
NETS={'sch':'schmitt_sch.spice','pex':'schmitt_pex.spice'}
GRID=list(itertools.product(['tt','ss','ff','sf','fs'],[-40,27,85],[1.08,1.2,1.32]))
def deck(net,m,t,v):
    tg=f'{net}_{m}_{t}_{v}'
    return tg,f"""* schmitt {net}
.lib {MOD}/cornerMOSlv.lib mos_{m}
.lib {MOD}/cornerRES.lib res_typ
.lib {MOD}/cornerCAP.lib cap_typ
.include {HERE}/{NETS[net]}
.temp {t}
.option method=gear maxord=2 reltol=1e-3
XA INA OUTA VDDA VSS schmitt
XB INB OUTB VDDB VSS schmitt
CLB OUTB 0 10f
VDDA VDDA 0 {v}
VDDB VDDB 0 {v}
VSS VSS 0 0
VINA INA 0 0
VINB INB 0 PWL(0 0 1n 0 1.05n {v} 6n {v} 6.05n 0)
.control
set wr_singlescale
dc VINA 0 {v} 0.5m
wrdata {OUT}/{tg}_dcu.txt v(outa)
dc VINA {v} 0 -0.5m
wrdata {OUT}/{tg}_dcd.txt v(outa)
tran 0.2p 12n 0 2p
wrdata {OUT}/{tg}_stp.txt v(inb) v(outb) i(vddb)
.endc
.end
"""
def run(job):
    net,(m,t,v)=job; tg,d=deck(net,m,t,v); f=f'{OUT}/{tg}.sp'; open(f,'w').write(d)
    r=subprocess.run(['ngspice','-b',f],capture_output=True,text=True,cwd=OUT,timeout=900)
    open(f[:-3]+'.log','w').write(r.stdout+r.stderr)
    return tg,all(os.path.exists(f'{OUT}/{tg}_{k}.txt') for k in ('dcu','dcd','stp'))
jobs=[(n,c) for n in NETS for c in GRID]
with cf.ThreadPoolExecutor(2) as ex: res=list(ex.map(run,jobs))
print(sum(ok for _,ok in res),'/',len(res)); print([t for t,ok in res if not ok])
