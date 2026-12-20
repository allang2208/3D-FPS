"""Solve mount separation on the actual triangles. Report first intersection bound, foregrip clearance and paired-device clearance."""
from pathlib import Path
import sys,json,numpy as np, bpy
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
import mounts as art
src,work,batch,prod=map(lambda v:Path(v).resolve(),sys.argv[sys.argv.index('--')+1:][:4]);art.inputs(src,work)
def mesh(v,f):return BVHTree.FromPolygons(v.tolist(),f.tolist(),all_triangles=True)
def nearest(A,v):
    return min(A.find_nearest(p)[3] for p in v.tolist())
def window(v,f,lo,hi):
    faces=v[f];chosen=f[((faces.min(1)<=hi)&(faces.max(1)>=lo)).all(1)]
    verts,idx=np.unique(chosen.ravel(),return_inverse=True)
    return v[verts],idx.reshape(-1,3)
jobs=json.loads((work/'start.json').read_text())
pair={};sol=[]
for k,label in enumerate(art.labels):
    v,f=art.gunmesh(k)
    gs={}
    for path in art.slot(k).glob('*.bin'):
        if path.stem=='receiver':continue
        gv,gf=art.raw(path)
        g=art.transform(gv,art.root(k));gs[path.stem]=mesh(g,gf),g
    for case in (j for j in jobs if j['key']==k):
        tag=case['device'];p,t,T=art.start(k,tag)
        ref=art.posed(k,p,T);T=np.array(case['pose'])
        pose=art.posed(k,p,T)
        # Full poses for reported geometry. The small envelopes only accelerate the solve.
        lo=pose.min(0);hi=pose.max(0);vv,ff=window(v,f,lo-[2,1,1],hi+[1,1,1])
        body=mesh(vv,ff)
        a,b=window(pose,t,vv.min(0)-[1,1,1],vv.max(0)+[1,1,1])
        def clash(u):return bool(mesh(a+[u,0,0],b).overlap(body))
        l,r=-.22,.22
        if clash(r):r=1.5
        if not clash(l) or clash(r):raise ValueError((label,tag,'outside local contact bracket'))
        for _ in range(17):
            c=(r+l)*.5
            if clash(c):l=c
            else:r=c
        T=art.adjust(k,T,[r+.00008,0.,0.])
        T[:3,3]=T[:3,3].round(6)
        pnow=art.posed(k,p,T);tree=mesh(pnow,t)
        case['pose']=T.tolist()
        case['host_intersections']=len(body.overlap(tree))
        case['contact_at_0_00025_mm']=bool(body.overlap(mesh(pnow-[.00025,0,0],t)))
        case['sampled_gap_mm']=round(min(nearest(body,pnow),nearest(tree,vv)),6)
        case['grips']={}
        for g,(G,gv) in gs.items():
            count=len(G.overlap(tree))
            d=0 if count else min(nearest(G,pnow),nearest(tree,gv))
            case['grips'][g]=[count,round(d,4)]
        if k in (3,4):
            q=art.transform(p,T)
            pair[label+'_'+tag]=mesh(q,t),q
        shift=T[:3,3]*[1,-1,1]
        case['delta_ue_mm']=shift.round(6).tolist()
        print(label,tag,'body',case['host_intersections'],'contact',case['contact_at_0_00025_mm'],'sampled',case['sampled_gap_mm'],'grips',min(case['grips'].values(),key=lambda x:x[1]),'trans',case['delta_ue_mm'],flush=True)
        sol.append(case)
        (work/'solved.json').write_text(json.dumps(sol,indent=2))
pairs={}
for a,(A,v) in pair.items():
    for b,(B,q) in pair.items():
        if not a.startswith('HK1') or not b.startswith('HK2'):continue
        n=len(A.overlap(B));pairs[a+' + '+b]=[n,round(min(nearest(A,q),nearest(B,v)),4) if not n else 0]
print('dual',min(pairs.values(),key=lambda x:x[1]),flush=True)
(batch/'fit.json').write_text(json.dumps({'poses':sol,'pairs':pairs},indent=2))
