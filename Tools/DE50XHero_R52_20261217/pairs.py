from pathlib import Path
from mathutils.bvhtree import BVHTree as BV
from collections import Counter
import numpy as np,sys,json,time
out=Path(__file__).resolve().parents[2]/'Work'/Path(__file__).resolve().parent.name
w=out.parent/'DE50XReview_R51_20261217'
skin=np.load(w.parent/'DE50XMotion_R5_20261216/Bake/skin.npz')
weights=skin['weights'];side=weights[:,26:].sum(1)>.5
mesh=np.load(w/'V9.npz')
faces=mesh['vi'][mesh['tri']];left=faces[~side[faces[:,0]]];right=faces[side[faces[:,0]]]
def mk(x,T):return BV.FromPolygons(x.tolist(),T.tolist(),all_triangles=True)
def transform(p,m):return p@m[:3,:3].T+m[:3,3]
def part(n):
    m=np.load((out if n=='Shell' else w)/(n+'.npz'));return m['co'],m['vi'][m['tri']]
def groups(T):
    a=weights[T].mean(1).argmax(1)
    return [s.rsplit('_',1)[0] for s in skin['names'][a]]
lgn=groups(left);rgn=groups(right)
def selfhits(z,T,gn):
    pairs=z.overlap(z)
    return [(i,j) for i,j in pairs if i<j and not sets[id(T)][i].intersection(sets[id(T)][j])]
sets={id(t):[set(tr) for tr in t] for t in [left,right]}
def audit(p,m,ids,old=False):
    atlas=[part(k) for k in ['Display','Crown','Accent']+(['Old','New'] if old else ['Shell','Shell'])]
    all_rows=[];t0=time.time()
    for f in ids:
        hand=p[f];l=mk(hand,left);r=mk(hand,right)
        hits=l.overlap(r);ls=selfhits(l,left,lgn);rs=selfhits(r,right,rgn)
        row=[len(hits),len(ls),len(rs)]
        for j,(y,F) in enumerate(atlas):
            if np.linalg.norm(m[f,j,:3,0])<.2:row.extend([0,0]);continue
            b=mk(transform(y,m[f,j]),F)
            row.extend([len(l.overlap(b)),len(r.overlap(b))])
        def detail(h,a,b):return Counter((a[i],b[j]) for i,j in h).most_common(4)
        info=[detail(hits,lgn,rgn),detail(ls,lgn,lgn),detail(rs,rgn,rgn)]
        all_rows.append(dict(frame=int(f),hits=row,info=info))
        if len(ids)<12 or len(all_rows)%16==0: print(f,row,info,flush=True)
    print('summary',len(all_rows),'max',np.asarray([t['hits'] for t in all_rows]).max(0),'seconds',round(time.time()-t0,2))
    return all_rows
if __name__=='__main__':
    label=sys.argv[sys.argv.index('--')+1]
    if label=='old':
        p=np.load(w/'final.npy','r');m=np.load(w/'camera.npy','r');ids=[0,398,430,441,454,459,478,493]
    else:
        data=np.load(out/(label+'.npz'));p=data['p'];m=data['m'];ids=range(len(p))
    result=audit(p,m,ids,label=='old')
    (out/(label+'_hits.json')).write_text(json.dumps(result))
