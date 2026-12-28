"""Confirm the final correction changes only the intended subset of influences on every LOD."""
import numpy as np,hashlib,os,json
from pathlib import Path
root=Path(os.environ['DN_WORK'])
old=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))/'Afternoon/Garments/R10/BeforeYokeBinding'
r=Path(os.environ['AF_REVIEW'])
deltas={}
for key in ('WhiteDragon','WhiteDragon_LOD1','WhiteDragon_LOD2'):
    f=key+'.json'
    first=json.loads((old/f).read_bytes());new=json.loads((root/'Game'/f).read_bytes())
    assert all(first[k]==new[k] for k in ('positions','triangles','uv','normals','sections','slots','bones'))
    t=np.array(new['triangles'])
    allow=set();offset=0
    for name,n in new['sections']:
        if name=='Riding_yoke':allow.update(np.unique(t[offset:offset+n]))
        offset+=n
    ids=[i for i,(p,q) in enumerate(zip(first['weights'],new['weights'])) if p!=q]
    if not ids or not set(ids).issubset(allow):raise RuntimeError(key+' unexpected modified groups')
    deltas[key]=dict(changed=len(ids),source=len(allow),unchanged_geometry=True,only='Riding_yoke')
    del first,new
(r/'yoke-delta.json').write_text(json.dumps(deltas,indent=2))
print(deltas)
