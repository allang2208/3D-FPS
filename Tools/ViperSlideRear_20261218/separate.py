"""Recover the three independent surface shells from the pre-bevel triangles."""
from pathlib import Path
import json,trimesh,numpy as np,shutil
tool=Path(__file__).resolve().parent;job=tool.parents[1]/'Work'/tool.name
v2=job.parent/'PitViperV2_20261218'
piece=json.loads((v2/'parts.json').read_text())['Object_6']
model=trimesh.Trimesh(piece['v'],piece['f'],process=True)
out={}
for m in model.split(only_watertight=False,repair=False):
    name='Crown' if m.bounds[1,1]<0 else 'Housing' if m.bounds[0,1]<0 else 'Sight'
    # The source has a few T junctions: split their long triangular side
    # at the existing boundary vertex instead of bridging two different shells.
    v=m.vertices.copy();faces=m.faces.copy()
    for _ in range(100):
        edges=np.vstack([faces[:,[0,1]],faces[:,[1,2]],faces[:,[2,0]]])
        _,orig,count=np.unique(np.sort(edges,axis=1),axis=0,return_index=True,return_counts=True)
        border=orig[count==1];ids=np.unique(edges[border])
        changed=False
        for eid in border:
            i,j=edges[eid];e=v[j]-v[i]
            if e@e<.000001:continue
            step=(v[ids]-v[i])@e/(e@e)
            err=np.linalg.norm(v[ids]-v[i]-step[:,None]*e,axis=1)
            mask=(step>.00001)&(step<.99999)&(err<.00055)
            if not mask.any():continue
            h=eid%len(faces);op=next(idx for idx in faces[h] if idx!=i and idx!=j)
            q=ids[mask][np.argsort(step[mask])]
            if op in q:continue
            chain=[i,*q,j]
            extra=[[a,b,op] for a,b in zip(chain,chain[1:])]
            faces[h]=extra[0];faces=np.vstack([faces,extra[1:]])
            changed=True
            break
        if not changed:break
    out[name]=dict(v=v.tolist(),f=faces.tolist())
(job/'shells.json').write_text(json.dumps(out))
for g in ['Controls','Lower']:shutil.copyfile(v2/(g+'.npz'),job/(g+'.npz'))
