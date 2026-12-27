import sys, json
from multiprocessing import Pool
import cm, cm2
from runset import summary
cs=['mos_tt','mos_ss','mos_ff','mos_sf','mos_fs']
def jobs(vn,full):
    rcs=('res_typ','res_bcs','res_wcs')
    if not full:  # extremos conocidos + nominal
        return [(vn,'mos_tt',27,1.08,'cap_typ','res_typ',None,None),(vn,'mos_tt',27,1.32,'cap_typ','res_typ',None,None),
                (vn,'mos_ff',-40,1.32,'cap_bcs','res_bcs',None,None),(vn,'mos_ff',85,1.32,'cap_bcs','res_bcs',None,None),
                (vn,'mos_ss',-40,1.08,'cap_wcs','res_wcs',None,None),(vn,'mos_ss',85,1.08,'cap_wcs','res_wcs',None,None),
                (vn,'mos_fs',-40,1.08,'cap_typ','res_wcs',None,None),(vn,'mos_ff',27,1.32,'cap_typ','res_bcs',None,None),(vn,'mos_ff',85,1.08,'cap_typ','res_typ',None,None),(vn,'mos_fs',85,1.08,'cap_typ','res_typ',None,None)]
    J=[(vn,c,t,v,'cap_typ',r,None,None) for r in rcs for c in cs for t in [-40,27,85] for v in [1.08,1.32]]
    J+=[(vn,'mos_ss',-40,1.08,'cap_wcs','res_wcs',None,None),(vn,'mos_ss',85,1.08,'cap_wcs','res_wcs',None,None),(vn,'mos_ff',-40,1.32,'cap_bcs','res_bcs',None,None),(vn,'mos_ff',85,1.32,'cap_bcs','res_bcs',None,None)]
    return J
def init(cfgs): cm2.CFG.update(cfgs)
if __name__=='__main__':
    cfgs=json.load(open(sys.argv[1])); full=len(sys.argv)>2 and sys.argv[2]=='full'
    J=[j for vn in cfgs for j in jobs(vn,full)]
    with Pool(2,initializer=init,initargs=(cfgs,)) as p: R=p.map(cm.run,J)
    json.dump(R,open(sys.argv[1].replace('.json','_res.json'),'w'),indent=1)
    for vn in cfgs:
        G=[r for r in R if r['var']==vn]
        print(vn, summary(G))
        if not full:
            for r in G: print('   ',r['c'],r['t'],r['v'],r['k'],r['r'],r.get('det0'),r.get('I'),r.get('vmax'),r.get('ok'))
