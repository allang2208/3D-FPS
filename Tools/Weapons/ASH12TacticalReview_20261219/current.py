import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from fitlib import *
report={}
for i,name in enumerate(names):
    R=dict(grips={},devices={},dual={});G={};units={}
    for g in grips:
        p,t=geo(i,g);G[g]=tree(p,t),p
        v,f=host(i,grip=g)
        c=G[g][0].overlap(tree(v,f))
        dz=solve(p,t,v,f,np.array([0.,0.,-1.]))
        R['grips'][g]=dict(pairs=len(c),down_mm=dz,zone=span(p,t,v,f,c))
        print(name,g,len(c),dz,R['grips'][g]['zone'],flush=True)
    for s in (1,2):
        D=np.array([1. if s==1 else -1.,0.,0.])
        for k in kinds:
            p,t=unit(i,s,k);A=tree(p,t)
            v,f=host(i,k);H=tree(v,f);c=A.overlap(H)
            dx=solve(p,t,v,f,D)
            q=p[t.ravel()];foot=q[q@D<(q@D).min()+.7]
            item=dict(pairs=len(c),shift_mm=dx,zone=span(p,t,v,f,c),pad=[foot.min(0).round(3).tolist(),foot.max(0).round(3).tolist()])
            if i:
                mt='flashlight' if k=='light' else 'laser'
                u,ix=fetch(f'{i}_{mt}_side{s}')
                item['rail_crossings']=len(A.overlap(tree(u,ix)))
                item['skin_crossings']=len(A.overlap(tree(*fetch(f'{i}_{mt}_skin'))))
            item['grips']={g:clearance(A,p,*entry) for g,entry in G.items()}
            units[k+str(s)]=A,p
            R['devices'][k+str(s)]=item
            print(name,k,s,len(c),dx,'rail',item.get('rail_crossings'),'skin',item.get('skin_crossings'),'closest',min(z[1] for z in item['grips'].values()),flush=True)
    R['dual']={k+'_'+m:clearance(*units[k+'1'],*units[m+'2']) for k in kinds for m in kinds}
    print(name,'dual',min(r[1] for r in R['dual'].values()),flush=True)
    report[name]=R
    (out/'current.json').write_text(json.dumps(report,indent=2))
