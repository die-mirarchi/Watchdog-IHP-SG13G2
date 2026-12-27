import vacask, os, numpy as np
import vacask.rawfile as rf
vacask.setup()
P='/home/claude/pdk/IHP-Open-PDK/ihp-sg13g2'
vacask.simulator.prependIncludePath([P+'/libs.tech/vacask/models',P+'/libs.ref/sg13g2_stdcell/vacask'])
vacask.simulator.prependModulePath([P+'/libs.tech/vacask/osdi','/usr/local/lib/python3.13/site-packages/vacask/mod'])
def sim(net, analyses, opts=None):
    """analyses: list of (name,type,{param:str}) -> dict name->dict signals"""
    st=vacask.Status(); tab=vacask.ParserTables('t'); p=vacask.Parser(tab)
    if not p.parseNetlistString(net): raise RuntimeError('parse '+st.message())
    tab.defaultGround()
    if not tab.verify(st): raise RuntimeError('verify '+st.message())
    c=vacask.Circuit(tab,vacask.OpenvafCompilerBuiltin(),st)
    if opts:
        r=c.setOptions(p.parseParameters(opts))
    if not c.elaborate(status=st): raise RuntimeError('elab '+st.message())
    out={}
    for name,typ,par in analyses:
        an=vacask.PTAnalysis(name,typ)
        if par:
            pp=p.parseParameters(' '.join(f'{k}={v}' for k,v in par.items()))
            an.add(pp) if hasattr(an,'add') else None
        a=vacask.Analysis.create(an,c,st)
        if a is None: raise RuntimeError('create '+st.message())
        ok=a.run(st)
        if not ok[0]: raise RuntimeError('run '+name+' '+st.message())
        g=rf.rawread(name+'.raw').get()
        out[name]={n:np.array(g[n]) for n in g.names}
    return out
