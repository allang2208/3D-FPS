"""Position envelope study. Offsets exist only in this diagnostic scene."""
from pathlib import Path
from mathutils.bvhtree import BVHTree
import numpy as np, json,os
T=Path(__file__).resolve().parent
w=T.parents[2]/'Work'/T.name
out=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction')).parent/'ArtReviews/Weapons'/T.name
tags=['RL1','BL1','FL1','RL2','BL2','FL2']
def geo(key):
    z=np.load(w/(key+'.npz'))
    return z['p'],z['f']
def tree(p,f):return BVHTree.FromPolygons(p.tolist(),f.tolist(),all_triangles=True)
def hits(g,h):return len(g.overlap(h))
body=tree(*geo('shell'))
m={k:geo(k)for k in tags}
# Show the actual intersecting triangles on the original mount at rest.
arr=np.load(w/'base_skin.npz')
skin=arr['p'];faces=arr['f'];hp=tree(skin[0],faces)
stat=json.loads((out/'measurements.json').read_text())
trial={}
for k in tags:
    v,f=m[k];orig=tree(v,f)
    xi=hp.overlap(orig)
    np.savez_compressed(w/(k+'_cut.npz'),hand=np.unique([i for i,j in xi]),device=np.unique([j for i,j in xi]))
    sign=1 if k[-1]=='1' else -1
    move=[3.0*sign,76. if k.startswith('FL') else 56.,0.]
    q=v+move
    bt=tree(q,f)
    mask=((skin.max(1)>=q.min(0)) & (skin.min(1)<=q.max(0))).all(1)
    # Use the triangles inside the XZ corridor, not the wrist's distant AABB.
    hmax=-1e5
    for frame in skin:
        t=frame[faces]
        ok=((t.max(1)[:,[0,2]]>=q.min(0)[[0,2]])&(t.min(1)[:,[0,2]]<=q.max(0)[[0,2]])).all(1)
        if ok.any():hmax=max(hmax,t[ok,:,1].max())
    a,b=q.min(0),q.max(0)
    enabled=[i for i,x in enumerate(mask) if x]
    checks=sum(bool(bt.overlap(tree(skin[i],faces)))for i in enabled)
    pad=q[(abs(v[:,0]-.8)<16)]
    meta=stat['poses']['base_skin']
    trial[k]=dict(visual_offset_mm=move,hand_frames=len(skin),hand_collisions=checks,
        shell_pairs=hits(bt,body),projected_gap_bound_mm=round(float(a[1]-hmax),3),
        rear_y=float(a[1]),shoe_y=[float(pad[:,1].min()),float(pad[:,1].max())],
        contact_by_phase={tag:sum(1 for label,devices in meta.items() if label.startswith(tag+'/')and devices[k]['pairs']>0) for tag in ['idle','aim_idle','super_sprint_in','super_sprint_out']})
    print(k,trial[k],flush=True)
(out/'trial.json').write_text(json.dumps(trial,indent=2))
