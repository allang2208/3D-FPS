from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from saved import *
q,r=game(2,1,'receiver');q,r=clip(q,r,[-42,70,-62],[42,244,16])
h=tree(q,r)
for name0,tag in tags.items():
    v,f=game(2,2,name0)
    z,t=asset('ASH12_2_2_'+tag)
    p=z@profile(2,2).T+spec['ASH12_2_2_'+tag]['offset_mm']
    print(tag,v.min(0),p.min(0),v.max(0),p.max(0))
    S=tree(v,f)
    hits=S.overlap(h)
    if hits:
        a,b=np.array(hits).T
        print('hit',len(hits),q[r[b]].reshape(-1,3).min(0),q[r[b]].reshape(-1,3).max(0),v[f[a]].reshape(-1,3).min(0),v[f[a]].reshape(-1,3).max(0))
    V,F=clip(v,f,[-42,70,-62],[42,244,5])
    lo,hi=-.1,.25
    for _ in range(18):
        mid=(lo+hi)*.5
        if tree(V-[0,0,mid],F).overlap(h):lo=mid
        else:hi=mid
    print(tag,'Adjust -Z mm',hi)
