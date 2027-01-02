"""Check the saved FBX arrays and texture inputs only after the isolated producer exits."""
from pathlib import Path
import array
import hashlib
import json
import re
import sys
import types
import numpy as np


def require(ok, reason):
    if not ok:
        raise ValueError(str(reason))


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def profile(src, parse):
    tree,version=parse(str(src))
    objects=next(x for x in tree.elems if x.id==b'Objects')
    uid={o.props[0]:i+1 for i,o in enumerate(objects.elems)}
    uid[0]=0
    links=next(x for x in tree.elems if x.id==b'Connections')
    edges=[(e.props[0],uid[e.props[1]],uid[e.props[2]],*e.props[3:]) for e in links.elems]
    meta,arrays=[],{}
    def visit(node,key):
        for i,v in enumerate(node.props):
            if isinstance(v,array.array):
                require(key not in arrays,key)
                arrays[key]=np.asarray(v)
            else:
                if isinstance(v,bytes):
                    v=v.replace(str(src.parent).encode(),b'$EXPORT')
                meta.append((key,i,v))
        for i,child in enumerate(node.elems):
            visit(child,key+'/'+str(i)+child.id.decode())
    for i,o in enumerate(objects.elems):
        meta.append((o.id,o.props[1:]))
        for j,sub in enumerate(o.elems):
            visit(sub,str(i)+'/'+str(j)+sub.id.decode())
    settings=next(x for x in tree.elems if x.id==b'GlobalSettings')
    visit(settings,'global')
    return (version,meta,edges),arrays


def compare(original,rebuilt,parse,can):
    m,a=profile(original,parse)
    n,b=profile(rebuilt,parse)
    if m!=n:
        for j in [1,2]:
            for left,right in zip(m[j],n[j]):
                require(left==right, (original,j,left,right))
        raise ValueError((original,'settings/metadata changed'))
    require(a.keys()==b.keys(),original)
    changes=[k for k in a if not np.array_equal(a[k],b[k])]
    result=dict(arrays=len(a),exact=len(a)-len(changes),differences=changes,
                approvedSHA256=sha(original),exportSHA256=sha(rebuilt),geometryAndUCX=True)
    if not changes:
        return result
    # Original author exported in centimeters, then saved in meters. Scaling back can
    # change the final binary32 bit and the normal deduplication table. Re-expand it.
    require(can and all(k.startswith('0/') and k.endswith(('Vertices','Normals','NormalsIndex'))
                        for k in changes), (original,changes))
    def attr(table,suffix):
        value,=[v for k,v in table.items() if k.startswith('0/') and k.endswith(suffix)]
        return value
    r=attr(a,'Vertices').astype(np.float32)
    u=attr(b,'Vertices')
    require(np.array_equal(r*np.float32(.01)*np.float32(100),u),'can unit roundtrip')
    distance=float(np.max(np.abs(r-u)))
    require(distance<0.000001,distance)
    def normals(table):
        return attr(table,'Normals').reshape(-1,3)[attr(table,'NormalsIndex')]
    x=normals(a)
    y=normals(b)
    delta=np.rad2deg(np.arctan2(np.linalg.norm(np.cross(x,y),axis=1),np.sum(x*y,axis=1)))
    maximum=float(delta.max())
    require(maximum<0.025,maximum)
    result.update(maxPositionCm=distance,roundTripExact=True,expandedNormals=len(x),
                  maxNormalDegrees=maximum,maxNormalComponent=float(np.abs(x-y).max()))
    return result


def validate(source,box,binary,key):
    pkg=types.ModuleType('io_scene_fbx')
    pkg.__path__=[str(binary.parent/'5.1/scripts/addons_core/io_scene_fbx')]
    sys.modules['io_scene_fbx']=pkg
    from io_scene_fbx.parse_fbx import parse
    can=key=='SODA'
    meshes={p.stem:p for p in (box/'Export').glob('*.fbx')}
    production=json.loads((box/'generated.json').read_bytes())
    master=json.loads((source/'manifest.json').read_bytes())
    expected={'SM_SodaCan':dict(triangles=master['triangles'],materials=['M_SodaCan'])} if can else master['meshes']
    require(meshes.keys()==expected.keys()==production['meshes'].keys(),meshes)
    result={}
    for name,p in meshes.items():
        actual=production['meshes'][name]
        for k in ['triangles','materials']:
            require(expected[name][k]==actual[k],(name,k,actual))
        result[p.name]=compare(source/'Export'/p.name,p,parse,can)
    mapping={'BaseColor':'Color_4k.png','Roughness':'Roughness_4k.png','Metalness':'Metalness_4k.png'} if can else {'Label':'T_MineralWater_Label.png'}
    texture={}
    root=source.parents[1]
    for slot,file in mapping.items():
        package=root/'Content/Items/Consumables'/source.name/'Textures'/(
            ('T_SodaCan_' if can else 'T_MineralWater_')+slot+'.uasset')
        hashes=set(re.findall(rb'"FileMD5"\s*:\s*"([0-9a-fA-F]{32})"',package.read_bytes()))
        recovered=box/'Textures'/file
        md5=hashlib.md5(recovered.read_bytes()).hexdigest()
        require(hashes=={md5.encode()},(file,hashes,md5))
        texture[file]=dict(source=sha(recovered),ue=sha(package),importMD5=md5,exact=True)
    # Produce a relocatable intake specification. Historical Fab locations are
    # provenance only; no production filename may reference them.
    spec=dict(listing=master['listing'],textures={k:str(box/'Textures'/f) for k,f in mapping.items()})
    if can:
        spec.update(mesh=str(meshes['SM_SodaCan']),dimensions_cm=master['dimensions_cm'],
                    grip_height_cm=master['grip_height_cm'],icon=master['icon'])
    else:
        spec.update(meshes={name:dict(entry,file=str(meshes[name]))for name,entry in expected.items()})
    with (box/'manifest.json').open('x',encoding='utf-8')as out:
        json.dump(spec,out,ensure_ascii=False,indent=2)
    return dict(meshes=result,textures=texture,approvedManifest=sha(source/'manifest.json'),
                generatedSpec=sha(box/'manifest.json'),localMasters={p.name:sha(p)for p in box.glob('Local_*.blend')})
