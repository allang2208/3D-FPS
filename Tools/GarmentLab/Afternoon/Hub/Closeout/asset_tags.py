"""Supplement UE readback with the serialized asset registry pairs, including Nanite counts.
This reads only the fixed ASCII tag/value pairs in these uncooked editor packages.
"""
import json,struct,sys
from pathlib import Path

root=Path(__file__).resolve().parents[5]/'Content'
out=Path(sys.argv[1])
def tag(data,name):
    key=name.encode('ascii')+b'\0'
    target=struct.pack('<I',len(key))+key
    pos=0
    while (p:=data.find(target,pos))>=0:
        pos=p+len(target)
        if pos+4>=len(data):break
        n=struct.unpack_from('<i',data,pos)[0]
        if not (1<n<2048):continue
        value=data[pos+4:pos+n+4]
        if len(value)==n and value[-1]==0 and all(32<=v<127 for v in value[:-1]):
            s=value[:-1].decode('ascii')
            if s in ['True','False']:return s=='True'
            return int(s) if s.isdecimal() else s
    return None
fields='NaniteEnabled NaniteTriangles NaniteVertices LODs LODSettings Vertices Triangles Materials MinLOD NeverStream PhysicsAsset Skeleton Collision DistanceFieldSize'.split()
folders=[root/'Characters/Afternoon',root/'Items/AfternoonNotebook']
models={}
for path in sorted([x for d in folders for x in d.rglob('*.uasset') if x.name.startswith(('SK_','SM_'))]):
    with path.open('rb') as stream:data=stream.read(524288)
    obj={key:tag(data,key) for key in fields}
    obj.update(file_bytes=path.stat().st_size,mtime_ns=path.stat().st_mtime_ns)
    path='/Game/'+path.relative_to(root).with_suffix('').as_posix()
    models[path]=obj
    print(path.split('/')[-1],obj['LODs'],obj['NaniteEnabled'],obj['NaniteTriangles'],obj['Triangles'])
(out/'asset-tags.json').write_text(json.dumps(models,indent=2),encoding='utf8')
