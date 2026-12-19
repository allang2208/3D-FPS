from pathlib import Path
import numpy as np,sys,json
from mathutils.bvhtree import BVHTree as BV
tool=Path(__file__).resolve().parent;work=tool.parents[1]/'Work'/tool.name
x=np.load(work/'test.npz')
t=x['tri'];v=x['weights'][t].mean(1)>.5;it=t[v];others=t[~v];front=x['front']
db=np.load(work.parent/'NightjarFingers_R4_20261217/contacts.npz')
def mk(p,t):return BV.FromPolygons(p.tolist(),t.tolist(),all_triangles=True)
def mesh(prop,m=np.eye(4)):
    q,T=prop
    return mk(q@m[:3,:3].T+m[:3,3],T)
def asset(key):
    f=np.load(work.parent/('DE50X_Index_R10_20261217' if key=='Shell' else 'DE50XReview_R51_20261217')/(key+'.npz'))
    return f['co'],f['vi'][f['tri']]
def gj(key):return db[key],np.arange(len(db[key])).reshape(-1,3)
def hits(r,other,tt):
    h=np.array(r.overlap(other),int)
    if not len(h):return 0
    return int((~(it[h[:,0],:,None]==tt[h[:,1],None,:]).any((1,2))).sum())
def calculate(file,full):
    y=np.load(file);p=y['p'];m=y['m'];ids=y['ids'];de=file.name.startswith('de')
    props=[asset(k) for k in ['Display','Crown','Accent','Shell','Shell']] if de else [gj('grip'),gj('slide')]+[gj('xmaglrg' if 'xmaglrg' in file.stem else 'xmag' if 'xmag' in file.stem else 'mag') for _ in range(2)]
    ri=[0,1,2,3,4] if de else [0,1,9,10]
    trees=[mesh(prop,m[0,i]) if np.max(abs(m[:,i]-m[0,i]))<.0002 else None for i,prop in zip(ri,props)]
    rows=[]
    for j,i in enumerate(ids):
        if not full and i not in (600,156,124,181) and j%6:continue
        q=p[j]
        r=mk(q,it);row=[int(i)]
        for k,l in enumerate(ri):
            tree=trees[k] or mesh(props[k],m[j,l])
            row.append(len(r.overlap(tree)))
        if full or i in (124,156,600):
            row.extend([hits(r,r,it)//2,hits(r,mk(q,others),others)])
        else:row.extend([0,0])
        if i in (124,156,600):
            print(file.stem,i,'contact',row[1:],'gap mm',round(min(trees[0].find_nearest(pt)[-1] for pt in q[front].tolist())*10,2),flush=True)
        rows.append(row)
    data=np.array(rows)
    print(file.stem,'samples',len(data),'n_hit',np.sum(data[:,1:]>0,axis=0),'peak',data[:,1:].max(0),'ids',data[(data[:,1:]>0).any(1)][:12,0],flush=True)
    return rows
full='full' in sys.argv
res={f.stem:calculate(f,full) for f in sorted(work.glob('*_trial.npz')) if not full or f.name.endswith('0_trial.npz') or f.name=='de_trial.npz'}
(work/('detail.json' if full else 'sample.json')).write_text(json.dumps(res))
