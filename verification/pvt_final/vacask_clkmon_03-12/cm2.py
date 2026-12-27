# variantes generalizadas: caps, resistor, MP0 (linea(s) completas)
import cm, re
def variant2(cfg):
    s=cm.BASE['wd_clkmon']
    s='\n'.join(l for l in s.splitlines() if not (l.startswith('XMN0') and cfg.get('res')) and not l.startswith('XMP0 '))
    add=([cfg['res']] if cfg.get('res') else [])+cfg['mp0']
    n=cfg.get('ncopy')
    if n:
        s='\n'.join(l for l in s.splitlines() if not l.startswith(('XMP1','XMP2')))
        for k,out in (('1','A'),('2','B')):
            nodes=['VDD']+[f'P{k}_{i}' for i in range(n-1)]+[out]
            for i in range(n): add.append(f'XMP{k}_{i} {nodes[i+1]} G {nodes[i]} VDD sg13_lv_pmos w=0.15u l=10u ng=1 m=1')
    s=s.replace('\n.ends','\n'+'\n'.join(add)+'\n.ends')
    if cfg.get('sw'):
        s=re.sub(r'^(XMN[12] \S+ \S+ VSS VSS) sg13_lv_nmos w=\S+ l=\S+',r'\1 '+cfg['sw'],s,flags=re.M)
    if 'cap' in cfg:
        a=cfg['cap']; s=re.sub(r'cap_cmim w=\S+ l=\S+',f'cap_cmim w={a} l={a}',s)
    return s
cm.variant=lambda vn,mp0w,res: variant2(CFG[vn])
CFG={}
