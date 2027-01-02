"""Read saved UE 5.8 MeshDescriptions, without UE startup, reimport, saving or cache writes."""
from pathlib import Path
import os,sys,struct,hashlib,json,datetime as dt,re,math
ROOT=Path(__file__).resolve().parents[6]
if ROOT.resolve()!=Path.cwd():
    raise RuntimeError('Run from FPSGAME')
SHARED=ROOT/'Tools/AssetHygiene/SourceConsolidation/WeaponCloseout'
sys.path.insert(0,str(SHARED))
import blocks,bind_layers,mesh_layers
BASE=Path('F:/FPSGAMEData/ArtProduction')
COOK='CookingWorkbench20261207'
EXPORT=BASE/'SourceAssets/Building'/COOK/'SeasoningsAndDish/Export'
PKG=ROOT/'Content/Building'/COOK/'Props'
NAMES=['SM_Cooking'+s for s in ('Wok','Spatula','HeatDialBase','HeatLever','Knife')]
def need(check,detail):
    if not check:raise ValueError(detail)
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def load(p):return json.loads(p.read_bytes())
import types,array,numpy as np
mod=types.ModuleType("io_scene_fbx")
mod.__path__=["E:/Program Files/Blender Foundation/Blender 5.1/5.1/scripts/addons_core/io_scene_fbx"]
sys.modules['io_scene_fbx']=mod
from io_scene_fbx.parse_fbx import parse
def fetch(o,id):
 return next(x for x in o.elems if x.id==id)
def values(o,id):
 return np.array(fetch(o,id).props[0])

def readfbx(f):
 tree,_=parse(str(f))
 settings={v.props[0].decode():v.props[-1] for v in fetch(fetch(tree,b'GlobalSettings'),b'Properties70').elems}
 need([settings[k] for k in ['UnitScaleFactor','UpAxis','UpAxisSign','CoordAxis','CoordAxisSign','FrontAxis','FrontAxisSign']]==[100,2,1,0,-1,1,1],f)
 props={o.props[0].decode():o.props[4:] for o in fetch(fetch(fetch(tree,b'Objects'),b'Model'),b'Properties70').elems}
 need(np.allclose(props['Lcl Rotation'],[0,0,180],atol=1e-5,rtol=0) and np.allclose(props.get('Lcl Translation',[0]*3),0) and np.allclose(props.get('Lcl Scaling',[1]*3),1),props)
 stamp=[o.props[0]for o in fetch(fetch(tree,b'FBXHeaderExtension'),b'CreationTimeStamp').elems]
 created=dt.datetime(*stamp[1:7],stamp[7]*1000).isoformat(timespec='milliseconds')
 objs=fetch(tree,b'Objects');geo=fetch(objs,b'Geometry')
 mats=[o.props[1].split(b'\x00')[0].decode()for o in objs.elems if o.id==b'Material']
 v=values(geo,b'Vertices').reshape(-1,3)
 ix=values(geo,b'PolygonVertexIndex')
 need(np.array_equal(np.flatnonzero(ix<0),np.arange(2,len(ix),3)),f)
 ix[ix<0]^=-1
 uvmap=fetch(geo,b'LayerElementUV')
 uv=values(uvmap,b'UV').reshape(-1,2)[values(uvmap,b'UVIndex')]
 uv[:,1]=1-uv[:,1]
 nmap=fetch(geo,b'LayerElementNormal')
 no=values(nmap,b'Normals').reshape(-1,3)[values(nmap,b'NormalsIndex')]
 col=fetch(geo,b'LayerElementColor')
 colors=values(col,b'Colors').reshape(-1,4)[values(col,b'ColorIndex')]
 mat=values(fetch(geo,b'LayerElementMaterial'),b'Materials')
 return v*np.array([100.,-100.,100.]),ix.reshape(-1,3),uv,no*np.array([1.,-1.,1.]),colors,mat,mats,created

def collision(b,expected):
    # Only the declared single-box UScriptStruct layout is accepted.
    names=bind_layers.names(b)
    tag=lambda n:struct.pack('<ii',names.index(n),0)
    starts=[x.start()+49 for x in re.finditer(re.escape(tag('Center')+tag('StructProperty')),b)]
    p,=[i for i in starts if b[i-114:i-106]==tag('BoxElems') and b[i-163:i-155]==tag('AggGeom')]
    for pos,k in [(-82,'KBoxElem'),(-29,'Vector'),(24,'Rotation'),(44,'Rotator'),(97,'X'),(126,'Y'),(155,'Z')]:
        need(b[p+pos:p+pos+8]==tag(k),k)
    need(len(expected)==1 and struct.unpack_from('<i',b,p-53)[0]==1,'unexpected box count')
    center=struct.unpack_from('<3d',b,p)
    dims=[struct.unpack_from('<f',b,p+122+i*29)[0]for i in range(3)]
    rotation=struct.unpack_from('<3d',b,p+73)
    e=expected[0]
    need(np.allclose(center,e['center'],atol=1e-6,rtol=0)and np.allclose(dims,e['size'],atol=1e-6,rtol=0)and not any(rotation)and not e['yaw'],(center,dims,rotation,e))
    return dict(center=center,size=dims,rotation=rotation,verified=True)
def asset(n,spec,archive):
    p=PKG/(n+'.uasset'); raw=p.read_bytes()
    digest=hashlib.sha256(raw).hexdigest()
    src,=set(re.findall(rb'"RelativeFilename"\s*:\s*"([^"]+)"[^}]*?"Timestamp"\s*:\s*"([0-9]+)"[^}]*?"FileMD5"\s*:\s*"([a-fA-F0-9]{32})"',raw))
    ref=Path(src[0].decode())
    need(ref.samefile(EXPORT/(n+'_LOD0.fbx')),ref)
    current=hashlib.md5(ref.read_bytes()).hexdigest()
    original=src[2].decode().lower()
    date=dt.datetime.fromtimestamp(int(src[1]),dt.timezone(dt.timedelta(hours=8))).isoformat()
    layers=list(blocks.blocks(raw))
    need(len(layers)==3 and len(spec['lods'])==3,n)
    out=[]
    for i,h in enumerate(layers):
        data=b''.join(blocks.decode(raw,h))
        el,layout=mesh_layers.parse(data)
        need(b''.join(mesh_layers.chunks(el))==data,'lossy UE extraction')
        f=EXPORT/(n+'_LOD%d.fbx'%i); before=sha(f)
        xyz,index,uv,normal,col,mat,slots,when=readfbx(f)
        need(before==sha(f) and f.samefile(Path(spec['lods'][i]['file'])),f)
        tri=el['Triangles__VertexInstanceIndex']
        used=tri.ravel()
        need(len(tri)==spec['lods'][i]['tris'],n)
        need(np.array_equal(el['VertexInstances__VertexIndex'][tri],index),('connectivity',f))
        need(slots==layout['names']['PolygonGroups__ImportedMaterialSlotName'],('slots',slots))
        need(np.array_equal(mat,el['Triangles__PolygonGroupIndex']),('materials',f))
        # Blender FBX exporter writes sRGB color channels. UE stores linear RGBA.
        rgb=col[:,:3].copy()
        col[:,:3]=np.where(rgb<=0.04045,rgb/12.92,((rgb+0.055)/1.055)**2.4)
        delta={}
        for k,x,y,limit in [('positionCm',xyz,el['Vertices__Position'],1e-5),
                        ('uv0',uv,el['VertexInstances__TextureCoordinate'][used],1e-6),
                        ('normals',normal,el['VertexInstances__Normal'][used],1e-6),
                        ('linearColors',col,el['VertexInstances__Color'][used],1e-6)]:
            need(x.shape==y.shape,(k,x.shape,y.shape))
            diff=float(np.max(np.abs(x-y)))
            need(diff<=limit,(k,diff,f))
            delta[k]=diff
        out.append(dict(lod=i,file=f.as_posix(),sha256=before,createdLocal=when,
            ueRawMeshDescriptionSHA256=hashlib.sha256(data).hexdigest(),ueOffset=h['offset'],
            vertices=len(xyz),triangles=len(tri),slots=slots,orientedIndicesExact=True,
            polygonMaterialExact=True,maxComponentDelta=delta))
    need(sha(p)==digest,p)
    return dict(packageSHA256=digest,package=p.relative_to(ROOT).as_posix(),recordedLOD0=ref.as_posix(),recordedSourceTime=date,
        importMD5=original,currentMD5=current,byteMatch=original==current,lods=out,
        earliestReceipt=archive.get(n),collision=collision(raw,spec['colliders']))
def run():
    out=ROOT/'Work/CookClose-01a2cd38'/sys.argv[1]
    need(out.parent==ROOT/'Work/CookClose-01a2cd38' and out.resolve()==out and not out.exists() and out.suffix=='.json',out)
    spec=load(EXPORT/'cooking_props_manifest.json')['assets']
    old={a['asset'].split('/')[-1]:a for a in load(BASE/COOK/'ue_import_props_receipt.json')['imported']}
    compared={k:asset(k,spec[k],old) for k in NAMES}
    mismatches=[n for n,v in compared.items() if not v['byteMatch']]
    need(mismatches==NAMES[:4],'New import or different revision. Review before accepting.')
    report=dict(id='CK-HEAT-R01',scope='Saved source data, all three LODs; knife is the in-batch byte-matched control.',
        producer='author_cooking_props_and_stage.py',control=NAMES[-1],mismatches=mismatches,assets=compared,
        method='Unpack UE editor bulk chunks and reserialize to check losslessness. Compare ordered triangles and slot bindings, scaled positions in cm, flipped V, reflected normals, linearized vertex colors and collision boxes.',
        tools={p.relative_to(ROOT).as_posix():sha(p)for p in (Path(__file__),SHARED/'mesh_layers.py',SHARED/'blocks.py',SHARED/'bind_layers.py',ROOT/'Tools/CookingWorkbench/author_cooking_props_and_stage.py',ROOT/'Tools/CookingWorkbench/import_cooking_props_ue.py')},
        unchanged=True,passed=True)
    out.parent.mkdir(exist_ok=True)
    with out.open('x',encoding='utf8')as f:json.dump(report,f,indent=2)
    for name,a in compared.items():print(name,a['recordedSourceTime'],a['lods'][0]['createdLocal'],a['byteMatch'],[l['triangles']for l in a['lods']])
if __name__=='__main__':run()
