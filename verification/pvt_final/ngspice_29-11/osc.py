import subprocess, itertools, json, os, sys, concurrent.futures as cf
MOD='/home/claude/pdk/IHP-Open-PDK/ihp-sg13g2/libs.tech/ngspice/models'
STD='/home/claude/pdk/IHP-Open-PDK/ihp-sg13g2/libs.ref/sg13g2_stdcell/spice/sg13g2_stdcell.spice'
os.makedirs('osc',exist_ok=True)
def run(job):
    m,t,v,r,c,wave=job
    tg=f'{m}_{t}_{v}_{r}_{c}'
    for tm in ('0.1u','0.07u','0.13u'):
        d=f"""* osc v1.0
.lib {MOD}/cornerMOSlv.lib mos_{m}
.lib {MOD}/cornerRES.lib res_{r}
.lib {MOD}/cornerCAP.lib cap_{c}
.include {STD}
.include /home/claude/sim/v10/analog_v10.spice
.temp {t}
.option method=gear maxord=2 reltol=1e-3
Vsup VDD 0 PWL(0 0 10u {v})
Vgnd VSS 0 0
x1 CLK VDD VSS wd_oscillater
CL CLK 0 120f
.control
let vm={v}/2
tran 0.2u 0.7m 0 {tm}
meas tran tvc TRIG v(x1.vc) VAL=$&vm TD=0.25m RISE=1 TARG v(x1.vc) VAL=$&vm TD=0.25m RISE=4
meas tran tck TRIG v(clk) VAL=$&vm TD=0.25m RISE=1 TARG v(clk) VAL=$&vm TD=0.25m RISE=4
meas tran tr1 WHEN v(x1.vc)=$&vm RISE=1 TD=0.25m
meas tran tf1 WHEN v(x1.vc)=$&vm FALL=1 TD=0.25m
meas tran ia1 AVG i(vsup) FROM=0.3m TO=0.5m
meas tran ia2 AVG i(vsup) FROM=0.5m TO=0.7m
meas tran vh AVG v(x1.vh) FROM=0.25m TO=0.7m
meas tran vl AVG v(x1.vl) FROM=0.25m TO=0.7m
echo RES $&tvc $&tck $&tr1 $&tf1 $&ia1 $&ia2 $&vh $&vl
{'set wr_singlescale' if wave else ''}
{'wrdata /home/claude/sim/v10/osc/wave_'+tg+'.txt v(x1.vc) v(x1.vh) v(x1.vl) v(clk) v(vdd)' if wave else ''}
.endc
.end
"""
        f=f'osc/{tg}.sp'; open(f,'w').write(d)
        o=subprocess.run(['ngspice','-b',f],capture_output=True,text=True,timeout=900).stdout
        import re
        vals={}
        for l in o.splitlines():
            mm=re.match(r'^(tvc|tck|tr1|tf1|ia1|ia2|vh|vl)\s+=\s+(\S+)',l)
            if mm: vals[mm.group(1)]=float(mm.group(2))
        if len(vals)==8 and vals['tvc']>0:
            x=[vals[k] for k in ('tvc','tck','tr1','tf1','ia1','ia2','vh','vl')]
            T=x[0]/3; err=abs(x[1]-x[0])/x[0]*100
            if err<1:
                tf=x[3] if x[3]>x[2] else x[3]+T
                return dict(m=m,t=t,v=v,r=r,c=c,tm=tm,T=T*1e6,duty=100*(tf-x[2])/T,idd=-max(x[4],x[5])*1e6,vh=x[6],vl=x[7],clkerr=err)
    return dict(m=m,t=t,v=v,r=r,c=c,T=None)
jobs=[(m,t,v,'typ','typ',(m,t,v)==('tt',27,1.2)) for m,t,v in itertools.product(['tt','ss','ff','sf','fs'],[-40,27,85],[1.08,1.2,1.32])]
jobs+=[('tt',27,1.2,'wcs','wcs',False),('tt',27,1.2,'bcs','bcs',False),('tt',27,1.2,'wcs','typ',False),('tt',27,1.2,'bcs','typ',False),('tt',27,1.2,'typ','wcs',False),('tt',27,1.2,'typ','bcs',False),
       ('ss',85,1.08,'wcs','wcs',False),('ff',-40,1.32,'bcs','bcs',False)]
with cf.ThreadPoolExecutor(2) as ex: R=list(ex.map(run,jobs))
json.dump(R,open('osc_res.json','w'),indent=0)
for r in R: print(r)
