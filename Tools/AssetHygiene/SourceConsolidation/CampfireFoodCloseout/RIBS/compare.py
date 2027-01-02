"""Compare newly exported pairs to the original source model stored inside UE. No rendering."""
from pathlib import Path
import hashlib,json,re,sys,types
import numpy as np

LIB=Path(__file__).resolve().parents[1]
ROOT=LIB.parents[3]
sys.path.insert(0,str(LIB.parent/'WeaponCloseout'))
import blocks,mesh_layers
def require(ok,detail):
    if not ok:raise RuntimeError(str(detail))
def read(path):return json.loads(path.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def ue(base):
    folder=ROOT/'Content/Items/Consumables'/(base+'20261014')
    for stage in ('Raw','Roasted'):
        path=folder/stage/('SM_'+stage+base+'.uasset')
        blob=path.read_bytes()
        header,=blocks.blocks(blob)
        raw=b''.join(blocks.decode(blob,header))
        data,schema=mesh_layers.parse(raw)
        require(b''.join(mesh_layers.chunks(data))==raw,'invalid source payload')
        yield stage,data,schema,path
import types
plugin=types.ModuleType('io_scene_fbx')
plugin.__path__=['E:/Program Files/Blender Foundation/Blender 5.1/5.1/scripts/addons_core/io_scene_fbx']
sys.modules['io_scene_fbx']=plugin
from io_scene_fbx.parse_fbx import parse

def one(o,k):
 a,=[x for x in o.elems if x.id==k]
 return a
def arr(o,k):
 return np.array(one(o,k).props[0])
def get(f):
 tree,_=parse(str(f))
 vals={x.props[0].decode():x.props[4:]for x in one(one(tree,b'GlobalSettings'),b'Properties70').elems}
 objects=one(tree,b'Objects')
 geo=one(objects,b'Geometry')
 model=one(objects,b'Model')
 state={x.props[0].decode():x.props[4:]for x in one(model,b'Properties70').elems}
 tri=arr(geo,b'PolygonVertexIndex');tri[tri<0]^=-1
 co=arr(geo,b'Vertices').reshape(-1,3)*np.array([1.,-1.,1.])
 u=one(geo,b'LayerElementUV');uv=arr(u,b'UV').reshape(-1,2)[arr(u,b'UVIndex')];uv[:,1]=1-uv[:,1]
 n=one(geo,b'LayerElementNormal');norm=arr(n,b'Normals').reshape(-1,3)[arr(n,b'NormalsIndex')]*np.array([1.,-1.,1.])
 slot=one(objects,b'Material').props[1].split(b'\0')[0].decode()
 require(slot=='MatID_1' and not np.any(arr(one(geo,b'LayerElementMaterial'),b'Materials')),slot)
 require(not any(k.id==b'Video' and b'VaultCache' in repr(k).encode() for k in objects.elems),'unresolved texture')
 require(np.array_equal(np.flatnonzero(arr(geo,b'PolygonVertexIndex')<0),np.arange(2,len(tri),3)),f)
 require([vals[x][0] for x in ('UpAxis','UpAxisSign','FrontAxis','FrontAxisSign','CoordAxis','CoordAxisSign')]==[2,1,1,1,0,-1],vals)
 require(abs(vals['UnitScaleFactor'][0]-1)<1e-7,vals)
 require(np.allclose(state['Lcl Rotation'],[0,0,180],atol=1e-5,rtol=0) and np.allclose(state.get('Lcl Translation',[0]*3),0) and np.allclose(state.get('Lcl Scaling',[1]*3),1),state)
 return co,tri,uv,norm,vals,state

def validate(tag,out):
    spec=read(out/'reimport.json')
    base=spec['sources']['Raw']['name'][6:]
    receipt=read(ROOT/'SourceAssets'/(base+'20261014')/'ue-assets.json')
    need=read(out.parent/'input/entry.json')
    require(set(spec['reads'])==set(Path(q).name for q in need['files'])|{'entry.json'},spec['reads'])
    proof={}
    related=[]
    for stage,el,layout,package in ue(base):
        data=spec['sources'][stage]
        expected=receipt['meshes'][stage+base]
        candidate=out/data['file']
        body=package.read_bytes()
        path,md5=next(iter(set(re.findall(rb'"RelativeFilename"\s*:\s*"([^"]+)"[^}]*?"FileMD5"\s*:\s*"([^"]+)"',body))))
        v,tr,uv,n,attrs,state=get(candidate)
        ix=el['Triangles__VertexInstanceIndex'].ravel()
        require(len(tr)==len(ix) and np.array_equal(tr,el['VertexInstances__VertexIndex'][ix]),package)
        require(np.array_equal(v,el['Vertices__Position']),package)
        require(layout['names']['PolygonGroups__ImportedMaterialSlotName']==[data['material_slot']] and not np.any(el['Triangles__PolygonGroupIndex']),package)
        require(data['material'].encode() in body,(package,data['material']))
        require(expected['convex_count']==1 and expected['material_slots']==1 and np.allclose(np.ptp(v,axis=0),expected['dimensions_cm'],rtol=0,atol=2e-6),expected)
        require(np.allclose((v.min(0)+v.max(0))/2,expected['bounds_origin_cm'],atol=2e-6,rtol=0),package)
        uverr=float(np.max(abs(uv-el['VertexInstances__TextureCoordinate'][ix])))
        nr=el['VertexInstances__Normal'][ix].astype(float)
        normalerr=float(np.max(abs(n-nr)))
        angle=float(np.max(np.degrees(np.arctan2(np.linalg.norm(np.cross(nr,n),axis=1),np.sum(nr*n,axis=1)))))
        require(uverr<6e-8 and normalerr<4e-7 and angle<0.00004,(package,uverr,normalerr,angle))
        refs={}
        for channel,tex in data['textures'].items():
            p=out/tex['file']
            asset=package.with_name('T_'+stage+base+'_'+channel+'.uasset')
            texture=asset.read_bytes()
            hashes=set(re.findall(rb'"FileMD5"\s*:\s*"([^"]+)"',texture))
            digest=hashlib.md5(p.read_bytes()).hexdigest()
            require(hashes=={digest.encode()} and sha(p)==tex['sha256'],p)
            if stage=='Roasted':
                compressed,=blocks.blocks(texture)
                require(b''.join(blocks.decode(texture,compressed))==p.read_bytes(),p)
            refs[channel]=dict(asset=asset.relative_to(ROOT).as_posix(),ueSHA256=sha(asset),fileSHA256=sha(p),importMD5=digest)
        require(len(refs)==(5 if stage=='Roasted' else 3),stage)
        geometry=hashlib.sha256(v.tobytes()+tr.tobytes()+uv.tobytes()+n.tobytes()).hexdigest()
        proof[stage]=dict(reference=package.relative_to(ROOT).as_posix(),packageSHA256=sha(package),
            recordedFBX=path.decode(),recordedMD5=md5.decode(),newFileSHA256=sha(candidate),sourceGeometry=geometry,
            exactOrderedTriangles=True,exactLocalCentimeterPositions=True,vertexCount=len(v),triangles=len(tr)//3,
            unitScaleFactor=attrs['UnitScaleFactor'][0],fbxRotation=state['Lcl Rotation'],uvMaxError=uverr,
            normalMaxComponent=normalerr,normalAngleDegrees=angle,material=data['material'],textures=refs,collisionReceipt=expected['convex_count'])
        related.append((geometry,path,md5))
    require(related[0]==related[1],'Production pair changed')
    return proof
