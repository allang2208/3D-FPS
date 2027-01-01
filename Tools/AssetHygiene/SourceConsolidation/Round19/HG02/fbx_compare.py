"""Blender --python fbx_compare.py -- <reference directory> <rebuilt directory> <new report>"""
from pathlib import Path
from io_scene_fbx import parse_fbx
import hashlib,json,sys,numpy as np
ref,out,report=map(Path,sys.argv[sys.argv.index('--')+1:][:3])
def digest(file):
    result={}
    tangents={}
    tree=parse_fbx.parse(str(file))[0]
    objects=next(o for o in tree.elems if o.id==b'Objects')
    ids={o.props[0]:i+1 for i,o in enumerate(objects.elems)}
    assert len(ids)==len(objects.elems) and 0 not in ids
    def walk(n):
        h.update(n.id)
        h.update(bytes(n.props_type))
        for typ,x in zip(n.props_type,n.props):
            if typ==ord('L'):x=ids.get(x,x)
            if n.id in (b'Tangents',b'Binormals',b'Vertices',b'Normals') and hasattr(x,'tobytes'):
                tangents.setdefault(n.id.decode(),[]).append(np.asarray(x))
                h.update(str(len(x)).encode())
                continue
            h.update(x.tobytes() if hasattr(x,'tobytes') else repr(x).encode())
        for c in n.elems:walk(c)
    for n in tree.elems:
        if n.id in (b'Objects',b'Connections',b'GlobalSettings',b'Definitions',b'Takes'):
            h=hashlib.sha256()
            walk(n)
            result[n.id.decode()]=h.hexdigest()
    return result,tangents
data={}
for file in out.rglob('*.fbx'):
    if '--non-single' in sys.argv and file.stem.endswith('_single'):continue
    rel=file.relative_to(out)
    before,old=digest(ref/rel)
    after,new=digest(file)
    if set(old)!=set(new):raise ValueError(rel)
    delta={}
    for name,arrays in old.items():
        if len(new[name])!=len(arrays):raise ValueError(rel)
        for a,b in zip(arrays,new[name]):
            if a.shape!=b.shape or not np.isfinite(b).all():raise ValueError(rel)
        delta[name]=max(float(np.max(np.abs(a-b),initial=0)) for a,b in zip(arrays,new[name]))
    same=before==after and 'Objects' in before
    data[rel.as_posix()]=dict(before=before,after=after,max_abs_delta=delta,other_fields_identical=same,
        equal=same and all(v<=(1e-6 if k in ('Tangents','Binormals') else 0.) for k,v in delta.items()))
    print(rel,[n for n in before if before[n]!=after.get(n)],delta)
with report.open('x') as f:json.dump(data,f,indent=2)
if not data or not all(i['other_fields_identical'] if '--report-only-vectors' in sys.argv else i['equal'] for i in data.values()):raise ValueError('FBX contents differ')
