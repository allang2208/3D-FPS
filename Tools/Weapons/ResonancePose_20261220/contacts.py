import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from pose_data import *
from mathutils.bvhtree import BVHTree
def tree(p,t):return BVHTree.FromPolygons(p.tolist(),t.tolist(),all_triangles=True) if len(t) else None
def evalone(x,y,A):
    if not len(y) or not A:return [-1,0,None]
    H=tree(x,y)
    hits=H.overlap(A)
    if hits:
        idx=np.unique([h[0] for h in hits])
        tri=x[y[idx]]
        area=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1).sum()*.5
        return [len(idx),round(float(area),1),0]
    return [0,0,round(float(min(A.find_nearest(z)[3] for z in x.tolist())),3)]
def check(name):
    d=work/name
    if not (d/'grip.bin').is_file():return
    g,t=raw(d/'grip.bin');now=pose(d/'now.pose')
    if 'hand_l' not in now:print(name,'missing hand');return
    u=now['hand_l'][:3]
    lo=np.minimum(u-75,g.min(0)-22);hi=np.maximum(u+75,g.max(0)+22)
    G=tree(g,t)
    b,f=trim(*raw(d/'body.bin'),lo-50,hi+50)
    B=tree(b,f)
    stats={}
    for j in sorted(d.glob('*.pose')):
        k=j.stem;a=pose(j)
        if k=='four':continue
        stats[k]=diff(now,a);stats[k]['pos']=list(np.round(a['hand_l'][:3],3))
        for part in ('skin','gloves'):
            if not j.with_suffix('.'+part).exists():continue
            x,y=raw(j.with_suffix('.'+part))
            if not len(y):continue
            c=a['hand_l'][:3]
            x,y=trim(x,y,np.maximum(lo,c-165),np.minimum(hi,c+165))
            stats[k][part]=[evalone(x,y,G),evalone(x,y,B)]
    print(name,' '.join([k+' '+str([z[0] for z in s.get('gloves',[])]) for k,s in stats.items()]),flush=True)
    return stats
report={}
for n in cases:
    row=check(n)
    if row:report[n]=row
(work/'contacts.json').write_text(json.dumps(report,indent=1))
