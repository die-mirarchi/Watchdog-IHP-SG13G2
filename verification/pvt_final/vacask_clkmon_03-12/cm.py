import re, os, sys, json, tempfile, numpy as np
from vc import *
_t=open('/home/claude/vc/wd_watchdog.spice').read().replace('\n+',' ')
BASE={n:re.search(r'^\.subckt '+n+r' .*?^\.ends',_t,re.S|re.M).group(0) for n in ('wd_clkmon','schmitt')}
def variant(vn, mp0w=None, res=None):
    s=BASE['wd_clkmon']
    if vn!='V0':
        s='\n'.join(l for l in s.splitlines() if not l.startswith('XMN0'))
        s=s.replace('\n.ends','\n'+res+'\n.ends')
    if mp0w: s=re.sub(r'^(XMP0 G G VDD VDD sg13_lv_pmos) w=\S+',r'\1 w='+mp0w,s,flags=re.M)
    return s
def tovc(sp):
    out=[]
    for l in sp.splitlines():
        l=l.strip()
        if not l or l.startswith('*'): continue
        if l.startswith('.subckt'):
            f=l.split(); out.append(f'subckt {f[1]}({" ".join(x.lower() for x in f[2:])})'); continue
        if l.startswith('.ends'): out.append('ends'); continue
        f=l.split(); name=re.sub(r'[\[\]]','_',f[0]).lower()
        prm=[x for x in f if '=' in x and not x.startswith('mm_ok')]
        pos=[x for x in f[1:] if '=' not in x]
        nodes=[re.sub(r'[\[\]]','_',x).lower() for x in pos[:-1]]; mdl=pos[-1]
        out.append(f'{name} ({" ".join(nodes)}) {mdl} '+' '.join(prm))
    return '\n'.join(out)
T=123e-6; tr=10e-9
def clk_edges():
    wins=[(0,1.5e-3),(6e-3,7.5e-3),(12e-3,13e-3)]; edges=[]
    for i,(a,b) in enumerate(wins):
        t=a; e=[]
        while t+T/2<=b-1e-9: t+=T/2; e.append(t)
        if i==0 and len(e)%2: e=e[:-1]
        if i==1 and (len(edges)+len(e))%2==0: e=e[:-1]
        edges+=e
    return edges
EDGES=clk_edges()
def run(job):
    vn,c,t,v,k,rc,mp0w,res=job
    pts=[(0,0)]; lvl=0
    for e in EDGES: pts.append((e,lvl)); lvl^=1; pts.append((e+tr,lvl))
    wave=','.join(f'{x:.9g},{y*v:.4g}' for x,y in pts)
    net=f'''clkmon
include "sg13g2_vacask_common.lib"
include "cornerMOSlv.lib" section={c}
include "cornerMOShv.lib" section={c}
include "cornerCAP.lib" section={k}
include "cornerRES.lib" section={rc}
include "sg13g2_stdcell.inc"
model vsource vsource
{tovc(BASE['schmitt'])}
{tovc(variant(vn,mp0w,res))}
vdd (vdd 0) vsource type="pwl" wave=[0,0,10u,{v}]
vck (clk 0) vsource type="pwl" wave=[{wave}]
x1 (clk clk_lost vdd 0) wd_clkmon
'''
    last1=max(e for e in EDGES if e<1.5e-3); last2=max(e for e in EDGES if e<7.5e-3)
    d=tempfile.mkdtemp(dir='/home/claude/vc/tmp'); cwd=os.getcwd(); os.chdir(d)
    try:
        for ms in ['0.5u','0.25u']:
            try:
                o=sim(net,[('tr','tran',{'step':'0.5u','stop':'13m','maxstep':ms})],opts=f'temp={t} tran_maxord=2')['tr']; break
            except Exception as ex: o=None; err=str(ex)[:200]
    finally: os.chdir(cwd)
    if o is None: return dict(var=vn,c=c,t=t,v=v,k=k,r=rc,ok=None,err=err)
    tt=o['time']; cl=o['clk_lost']; A=o['x1.a'] if 'x1.a' in o else o['x1:a']; B=o['x1:b']
    def mx(sig,a,b): m=(tt>=a)&(tt<=b); return sig[m].max()
    def at(sig,x): return np.interp(x,tt,sig)
    def cross(x0):
        m=np.where((tt>x0)&(cl>v/2))[0]
        if not len(m): return None
        i=m[0]; return tt[i-1]+(v/2-cl[i-1])*(tt[i]-tt[i-1])/(cl[i]-cl[i-1])
    fa=max(mx(cl,0.2e-3,1.5e-3),mx(cl,6.07e-3,7.5e-3),mx(cl,12.07e-3,13e-3))
    vmax=max(mx(A,0.3e-3,last1),mx(B,0.3e-3,last1),mx(A,6.3e-3,last2),mx(B,6.3e-3,last2))
    c0=cross(1.5e-3); c1=cross(7.5e-3)
    det0=(c0-last1)*1e6 if c0 else 1e9; det1=(c1-last2)*1e6 if c1 else 1e9
    m=(tt>=0.5e-3)&(tt<=1.5e-3); I=-np.trapezoid(o['vdd:flow(br)'][m],tt[m])/1e-3
    VG=at(o['x1:g'],1e-3)
    ok= fa<v/2 and at(cl,6.07e-3)<v/2 and at(cl,12.07e-3)<v/2 and at(cl,5.9e-3)>v/2 and at(cl,11.9e-3)>v/2 and 185<det0<2500 and 185<det1<2500
    return dict(var=vn,c=c,t=t,v=v,k=k,r=rc,vmax=round(vmax*1e3),det0=round(det0),det1=round(det1),I=round(I*1e9),VG=round(VG*1e3),fa=round(fa,3),ok=bool(ok))
