"""Measure interpolated poses between keys and assess viewer-level displacement."""
from motion import *
doc=json.loads((batch/'motion.json').read_text())
sub=json.loads((work/'ue-quarter.json').read_bytes())
def minimum(m,subset):
    z=0
    for j in range(4):
        rows=m[geom['j'][subset,j],2]
        z=z+(np.einsum('ij,ij->i',rows[:,:3],geom['xyz'][subset])+rows[:,3])*geom['w'][subset,j]
    return float(z.min()+58.3)
def summary(m):
    ids=slice(None)
    z=np.array([minimum(v,ids) for v in m])
    return dict(gap_cm=float(z.min()),gap_max_cm=float(z.max()),key=float(z.argmin())/4.,below_minus_one_mm=int((z<-.1).sum()))
for key,keys in sub.items():
    mats=(mirror@toframe(keys)@np.linalg.inv(rest)@mirror).astype('f4')
    r=summary(mats)
    doc['items'][key]['subframe_clearance']=r
    print(key,r,flush=True)
for mode in ('fall','finish','death'):
    a,labels=edit(ue,mode)
    xyz=pos(a,'thorax')
    exit_indices=[i for i in range(1,len(labels)) if labels[i][0]!=labels[i-1][0]]
    print(mode,exit_indices)
    doc['transitions_'+mode]=[dict(at=int(i),max_chest_step_cm=float(np.linalg.norm(np.diff(xyz[i-1:i+6],axis=0),axis=1).max()),
        min_floor_cm=min(minimum(m,slice(None)) for m in a[i-1:i+12])) for i in exit_indices]
(batch/'motion.json').write_text(json.dumps(doc,indent=2))
