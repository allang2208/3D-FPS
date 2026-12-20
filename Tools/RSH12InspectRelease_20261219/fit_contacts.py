"""RSh inspection fit: triangle contacts of the posed left skin with each mounted foregrip."""
import sys,os
from pathlib import Path
from mathutils.bvhtree import BVHTree as BV
import numpy as np
from collections import Counter
T=Path(__file__).resolve().parent;D=T.parents[1]/'Work'/T.name
r=dict(np.load(D/'rig.npz'));w=r['w'];co=r['co'];n=r['names'].tolist()
b=w.argmax(1);tri=r['tri'];fingers=('thumb','index','middle','ring','pinky')
hand=np.array([v.endswith('_l') and v.startswith(fingers+('hand','lowerarm','upperarm','clavicle')) for v in n])[b]
body=np.array([v.startswith('WPN_') and v!='WPN_Loader' for v in n])[b]
def mesh(mask):
    ids=np.where(mask)[0];ix=np.zeros(len(b),'i');ix[ids]=np.arange(len(ids))
    f=ix[tri[mask[tri].all(1)]]
    labels=np.array([n[i].split('_')[0]for i in w[ids][f].mean(1).argmax(1)])
    jj=np.where(w[ids].max(0)>0)[0]
    sw=w[ids][:,jj];pts=co[ids];rest=np.linalg.inv(r['rest'][jj])
    def skin(p):
        m=(sw@(p[jj]@rest).reshape(-1,16)).reshape(-1,4,4)
        return np.einsum('ijk,ik->ij',m[:,:3,:3],pts)+m[:,:3,3]
    return skin,f.tolist(),labels
lh,faces,label=mesh(hand);gun,gfaces,_=mesh(body)
def tree(v,f):return BV.FromPolygons(v.tolist(),f,all_triangles=True)
for kind in ['vertical','tactical_vertical','prism','canted','angled']:
    fam='vertical' if kind=='tactical_vertical' else kind
    profile=dict(np.load(D/('take_'+fam+'.npz')))
    grip=dict(np.load(D/('grip_'+kind+'.npz')))
    gv=tree(grip['co'],grip['tri'].tolist())
    rows=[]
    for frame,m in enumerate(profile['p']):
        root=np.linalg.inv(m[n.index('WPN_root')]);local=root@m
        points=lh(local);left=tree(points,faces)
        def names(pairs):return dict(Counter(str(label[i])for i,_ in pairs))
        overlaps=names(left.overlap(gv))
        bg=names(left.overlap(tree(gun(local),gfaces)))
        if overlaps or bg:rows.append((frame,overlaps,bg))
        if frame==0:print(kind,'held',overlaps,bg,flush=True)
    print(kind,[(i,sum(a.values()),sum(b.values())) for i,a,b in rows if 0<i<20 or 267<i<294],flush=True)
    import json
    (D/(kind+'_contacts.json')).write_text(json.dumps(rows))
