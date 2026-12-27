import numpy as np, glob, json, itertools
res={}
def thr(f,v,rising):
    d=np.loadtxt(f,skiprows=0) if False else np.genfromtxt(f,skip_header=0)
    d=d[~np.isnan(d).any(axis=1)] if d.ndim>1 else d
    x,y=d[:,0],d[:,1]
    h=v/2
    idx=np.where(np.diff(np.sign(y-h))!=0)[0]
    i=idx[0]; return x[i]+(h-y[i])*(x[i+1]-x[i])/(y[i+1]-y[i])
def stp(f,v):
    d=np.genfromtxt(f); d=d[~np.isnan(d).any(axis=1)]
    t,vin,vo,i=d[:,0],d[:,1],d[:,2],d[:,3]
    def cross(sig,lvl,start,dirn):
        m=t>=start
        tt,ss=t[m],sig[m]
        for k in range(len(ss)-1):
            if (ss[k]-lvl)*(ss[k+1]-lvl)<=0 and ((dirn>0 and ss[k+1]>ss[k]) or (dirn<0 and ss[k+1]<ss[k])):
                return tt[k]+(lvl-ss[k])*(tt[k+1]-tt[k])/(ss[k+1]-ss[k])
    h=v/2
    tin_r=cross(vin,h,0,1); to_f=cross(vo,h,tin_r,-1)
    tin_f=cross(vin,h,5e-9,-1); to_r=cross(vo,h,tin_f,1)
    q=-np.trapezoid(i,t)
    return (to_f-tin_r)*1e12,(to_r-tin_f)*1e12, q*1e15
for net in ('sch','pex'):
  for m,T,v in itertools.product(['tt','ss','ff','sf','fs'],[-40,27,85],[1.08,1.2,1.32]):
    tg=f'out/{net}_{m}_{T}_{v}'
    vp=thr(tg+'_dcu.txt',v,True); vm=thr(tg+'_dcd.txt',v,False)
    tphl,tplh,q=stp(tg+'_stp.txt',v)
    res[f'{net}_{m}_{T}_{v}']=dict(vtp=vp,vtm=vm,hys=(vp-vm)*1e3,tphl=tphl,tplh=tplh,q=q)
json.dump(res,open('schmitt_res.json','w'),indent=0)
print('corner  T   VDD |  VT+ sch/pex | VT- sch/pex | hys sch/pex mV | tpHL sch/pex ps | tpLH sch/pex ps')
for m,T,v in itertools.product(['tt','ss','ff','sf','fs'],[-40,27,85],[1.08,1.2,1.32]):
    s=res[f'sch_{m}_{T}_{v}']; p=res[f'pex_{m}_{T}_{v}']
    print(f'{m} {T:4} {v:4} | {s["vtp"]:.3f}/{p["vtp"]:.3f} | {s["vtm"]:.3f}/{p["vtm"]:.3f} | {s["hys"]:5.1f}/{p["hys"]:5.1f} | {s["tphl"]:6.1f}/{p["tphl"]:6.1f} | {s["tplh"]:6.1f}/{p["tplh"]:6.1f}')
import statistics as st
for k in ('vtp','vtm','hys','tphl','tplh'):
    d=[res['pex'+x[3:]][k]-res[x][k] for x in res if x.startswith('sch')]
    r=[(res['pex'+x[3:]][k]/res[x][k]-1)*100 for x in res if x.startswith('sch')]
    print(k,'delta min/max %.4g %.4g'%(min(d),max(d)),' rel%% %.2f %.2f'%(min(r),max(r)))
for net in('sch','pex'):
  for k in ('vtp','vtm','hys'):
    vals=[res[x][k] for x in res if x.startswith(net)]
    print(net,k,'%.3f..%.3f'%(min(vals),max(vals)))
