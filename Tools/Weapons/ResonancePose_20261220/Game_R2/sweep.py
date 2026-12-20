import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from seat import *
def group(n):
    if n in ['svch_0','akm_1']:return n
    if n.startswith(('ash12_','m16a2_')):return n.split('_')[0]+'_0'
    return plan[n]['grip']
def motion(n):
    T=np.load(tmp/(group(n)+'_route.npy'))
    if (tmp/(n+'_smooth.npy')).exists():T=np.load(tmp/(n+'_smooth.npy'))
    G=tree(*shape_in_frame(n));R,t=grip_frame(n)
    v,f=raw(old/n/'body.bin');b,j=trim((v-t)@R,f,[-62,67,-139],[280,265,52]);B=tree(b,j)
    stats={}
    for k in ('skin','gloves'):
        h=Hand(n,k);m={};gr=h.faces();tags=np.array([digits.index(s.split('_')[0]) if s!='hand_l' else -1 for s in names])[gr]
        for i,Q in enumerate(T):
            p=h.skin(Q);A=tree(p,h.f)
            hits=A.overlap(G);bg=A.overlap(B)
            pairs=[(u,v) for u,v in A.overlap(A) if u<v and tags[u]!=tags[v] and tags[u]>=0 and tags[v]>=0 and not set(h.f[u])&set(h.f[v]) and np.linalg.norm(p[h.f[u],None,:]-p[h.f[v]][None,:,:],axis=2).min()>.005]
            m[i]=[len(hits),len(bg),len(pairs)]
        stats[k]=m
    print(n,*[np.array(list(stats[k].values())).max(0).tolist() for k in stats],flush=True)
    return stats
a={}
for n in plan:
    if n not in (sys.argv[sys.argv.index('--')+1:] or list(plan)):continue
    a[n]=motion(n)
    save(batch/('sweep.json' if len(sys.argv[sys.argv.index('--')+1:])==0 else 'selected.json'),a)
