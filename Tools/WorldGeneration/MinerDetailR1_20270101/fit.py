"""Per-section bidirectional reference-pose fit for choosing the miner topology."""
from pathlib import Path
import json
import numpy as np
import trimesh
root=Path(__file__).resolve().parents[3]
w=root/'Work/MinerDetailR1_20270101'
c=w/'Corners'
rng=np.random.default_rng(410172)
def read(data,skin):
    v=np.frombuffer(data,'<u4');f=v.view('<f4');i=2
    assert v[0]==0x4d4e5231
    for n in range(v[1]):
        m,nv,nt=map(int,v[i:i+3]);i+=3
        pts=f[i:i+nv*16].reshape(nv,16)[:,:3];i+=nv*16
        idx=v[i:i+nt*3].reshape(nt,3);i+=nt*3
        yield m,pts,idx
def err(src,tgt):
    if not len(src.faces) or not len(tgt.faces):
        raise ValueError('Missing panel')
    count=min(len(src.faces)*3,3500)
    sel=rng.choice(len(src.faces),size=count,p=src.area_faces/src.area_faces.sum())
    samp=(src.triangles[sel]*rng.dirichlet([1.,1.,1.],size=count)[:,:,None]).sum(axis=1)
    distance=np.concatenate([trimesh.proximity.closest_point(tgt,chunk)[1] for chunk in np.array_split(samp,1+count//200)])
    if not np.isfinite(distance).all():raise ValueError('Undefined surface distance')
    return dict(count=count,p95_mm=round(float(np.percentile(distance,95)*10),4),peak_mm=round(float(distance.max()*10),4))
def surface(asset,file):
    rows=[]
    joints=asset.startswith('SK')
    src=list(read((c/(asset+'.src')).read_bytes(),joints))
    raw=np.frombuffer((c/(asset+file)).read_bytes(),'<u4');i=1
    assert raw[0]==0x4d4e5232
    for level in range(3):
        assert raw[i]==len(src);i+=1
        for mat,verts,idx in src:
            m,n,num=map(int,raw[i:i+3]);i+=3
            faces=raw[i:i+num*3].reshape(num,3);i+=num*3
            assert mat==m and len(verts)==n
            if level:continue
            a=trimesh.Trimesh(vertices=verts,faces=idx,process=False)
            b=trimesh.Trimesh(vertices=verts,faces=faces,process=False)
            # Edges collapsed to a zero area by the imported float precision cannot
            # participate in a point-to-surface metric. Keep track of those separately.
            for mesh in [a,b]:mesh.update_faces(mesh.nondegenerate_faces(height=1e-6))
            rows.append(dict(material=m,original=len(idx),final=num,zero_in=len(idx)-len(a.faces),zero_out=num-len(b.faces),
                to_reduced=err(a,b),to_original=err(b,a)))
    assert i==len(raw)
    return rows
out={}
for a in ['SM_RusticPickaxe','SM_enhancement_stone','SK_WF2_Artisan','SK_WF2_Smith','SK_WF2_Carpenter']:
    out[a]=surface(a,'.idx')
    print(a,max(r[k]['p95_mm'] for r in out[a] for k in ['to_reduced','to_original']),max(r[k]['peak_mm'] for r in out[a] for k in ['to_reduced','to_original']),flush=True)
    (w/'fit.json').write_text(json.dumps(out,indent=2),encoding='utf8')
