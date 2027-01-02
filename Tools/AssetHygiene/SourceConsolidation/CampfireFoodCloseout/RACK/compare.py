"""Post-export comparison. No reference FBX or package is supplied to the producer."""
from pathlib import Path
import hashlib,sys,json,re
from collections import defaultdict
import numpy as np
import blocks,mesh_layers
ROOT=Path(__file__).resolve().parents[5]
COOK=ROOT/'SourceAssets/CampfireCooking20261014'
RAW=ROOT/'SourceAssets/RawChickenLeg20261014'
SPOIL=ROOT/'SourceAssets/SpoiledFood20261016'
CONTENT=ROOT/'Content'
CHICK=CONTENT/'Items/Consumables/ChickenLeg20261014'
def need(ok,detail):
    if not ok:raise ValueError(detail)
def sha(f):
    with f.open('rb')as s:return hashlib.file_digest(s,'sha256').hexdigest()
import array,types
mod=types.ModuleType('io_scene_fbx')
mod.__path__=['E:/Program Files/Blender Foundation/Blender 5.1/5.1/scripts/addons_core/io_scene_fbx']
sys.modules['io_scene_fbx']=mod
from io_scene_fbx.parse_fbx import parse
def child(obj,k):
 return next(t for t in obj.elems if t.id==k)
def arr(obj,k):
 return np.asarray(child(obj,k).props[0])
def props(node):
 return {v.props[0].decode():v.props[4:]for v in child(node,b'Properties70').elems}
def fbx(path):
 tree,version=parse(str(path))
 objs=child(tree,b'Objects').elems
 model={t.props[0]:t for t in objs}
 lookup={t.props[1]:t.props[2]for t in child(tree,b'Connections').elems if t.props[0]==b'OO'}
 meshes={model[lookup[t.props[0]]].props[1].split(b'\0')[0].decode():(t,model[lookup[t.props[0]]])for t in objs if t.id==b'Geometry'}
 mat=[o.props[1].split(b'\0')[0].decode()for o in objs if o.id==b'Material']
 return meshes,mat,props(child(tree,b'GlobalSettings'))
def arrays(obj):
 out={}
 def walk(node,k):
  for j,p in enumerate(node.props):
   if isinstance(p,array.array):out[k+'#'+str(j)]=np.asarray(p)
  for j,ch in enumerate(node.elems):walk(ch,k+'/'+str(j)+ch.id.decode())
 walk(obj,'')
 return out

def expanded(g,channel):
 u=child(g,b'LayerElement'+channel)
 name,index,d=(b'UV',b'UVIndex',2)if channel==b'UV'else(b'Normals',b'NormalsIndex',3)
 vals=arr(u,name).reshape(-1,d)
 return vals[arr(u,index)]if any(c.id==index for c in u.elems)else vals

def corners(ix,e,name,xyz):
    """A UE triangle must be contained by one oriented source polygon."""
    ends=np.flatnonzero(ix<0)+1
    starts=np.r_[0,ends[:-1]]
    counts=ends-starts
    ix=np.where(ix<0,~ix,ix)
    face=e['Triangles__VertexInstanceIndex']
    q=e['VertexInstances__VertexIndex'][face]
    if np.all(counts==3):
        need(np.array_equal(q.ravel(),ix),'triangle order')
        return np.arange(len(ix)),np.arange(len(q)),{}
    byVertex=defaultdict(set);polygons=[]
    for k,(begin,count)in enumerate(zip(starts,counts)):
        row=ix[begin:begin+count].tolist()
        need(len(set(row))==count,'repeated index')
        polygons.append({u:j for j,u in enumerate(row)})
        for u in row:byVertex[u].add(k)
    orig=[];ind=[]
    for row in q.tolist():
        k,=set.intersection(*(byVertex[u]for u in row))
        seq=[polygons[k][j]for j in row]
        need(sum(a>b for a,b in zip(seq,seq[1:]+seq[:1]))==1,('face winding',seq))
        orig.extend(starts[k]+np.asarray(seq))
        ind.append(k)
    used=np.bincount(ind,minlength=len(starts))
    failed=np.where(used!=counts-2)[0]
    need(len(failed)==(48 if name=='SM_Campfire_RoastSpit'else 0),'changed triangulation')
    gaps=[]
    for k in failed:
        need(used[k] in (0,1) and counts[k]==4,k)
        points=xyz[ix[starts[k]:ends[k]]]
        dist=min(np.linalg.norm(points[i]-points[j])for i in range(4)for j in range(i))
        need(dist<1e-7,'non-degenerate omission')
        gaps.append([int(k),float(dist),int(used[k])])
    if len(failed):
        need(np.bincount(used[failed]).tolist()==[16,32],'spit narrow-face counts')
    return np.array(orig),np.array(ind),dict(collapsed=gaps)

def exact_reference(path,meshes,slots,glob):
    rm,rmat,rg=fbx(path)
    need(rmat==slots and rm.keys()==meshes.keys(),path)
    need(glob==rg,'FBX settings')
    count=0
    for key in meshes:
        obj,node=meshes[key];original,origNode=rm[key]
        a=arrays(original);b=arrays(obj)
        need(a.keys()==b.keys(),key)
        need(props(origNode)==props(node),key)
        for k in a:
            need(np.array_equal(a[k],b[k]),(key,k))
            count+=1
    return dict(reference=path.as_posix(),sha256=sha(path),exactArrays=count,ucx=sum(k.startswith('UCX_')for k in meshes))

def source_payload(file):
    b=file.read_bytes()
    entry,=blocks.blocks(b)
    data=b''.join(blocks.decode(b,entry))
    e,layout=mesh_layers.parse(data)
    need(b''.join(mesh_layers.chunks(e))==data,'MeshDescription')
    return e,layout,hashlib.sha256(data).hexdigest()

def check_mesh(file,target,reference,tag):
    name=file.stem
    m,mat,gl=fbx(file)
    obj,node=m[name]
    need(gl['UnitScaleFactor']==[1.] and gl['UpAxis']==[2],gl)
    v=arr(obj,b'Vertices').reshape(-1,3)
    ix=arr(obj,b'PolygonVertexIndex')
    uv=expanded(obj,b'UV');uv[:,1]=1-uv[:,1]
    normal=expanded(obj,b'Normal')
    if child(child(obj,b'LayerElementNormal'),b'MappingInformationType').props[0]==b'ByVertice':
        normal=normal[np.where(ix<0,~ix,ix)]
    chicken=tag=='CHICKEN'
    trans=props(node)
    need(np.allclose(trans.get('Lcl Translation',[0,0,0]),0,atol=1e-6),trans)
    need(np.allclose(trans.get('Lcl Scaling',[1,1,1]),1 if chicken else 100),trans)
    need(np.allclose(np.abs(trans['Lcl Rotation']),[90 if chicken else 0,0,180],atol=2e-5),trans)
    vc=v[:,[0,2,1]]if chicken else v*[100,-100,100]
    nc=normal[:,[0,2,1]]if chicken else normal*[1,-1,1]
    e,l,bulk=source_payload(target)
    tri=e['Triangles__VertexInstanceIndex']
    origin,face,origin_detail=corners(ix,e,name,vc)
    want=e['VertexInstances__Normal'][tri.ravel()].astype(np.float64)
    actual=nc[origin]
    cosine=np.sum(want*actual,axis=1)/(np.linalg.norm(want,axis=1)*np.linalg.norm(actual,axis=1))
    error=dict(positionCm=float(np.max(abs(vc-e['Vertices__Position']))),
               uv=float(np.max(abs(uv[origin]-e['VertexInstances__TextureCoordinate'][tri.ravel()]))),
               normalComponent=float(np.max(abs(actual-want))),
               normalDegrees=float(np.rad2deg(np.arccos(np.clip(cosine,-1,1))).max()))
    need(error['positionCm']<=1e-5 and error['uv']<=1e-6,error)
    need(error['normalDegrees']<=(.05 if name=='SM_RoastedChickenLeg'else .001),error)
    need(mat==l['names']['PolygonGroups__ImportedMaterialSlotName'],mat)
    ids=arr(child(obj,b'LayerElementMaterial'),b'Materials')
    need(np.array_equal(np.broadcast_to(ids,(int((ix<0).sum()),))[face],e['Triangles__PolygonGroupIndex']),mat)
    refs=set(re.findall(rb'"RelativeFilename"\s*:\s*"([^"]+)"[^}]*?"FileMD5"\s*:\s*"([a-fA-F0-9]{32})"',target.read_bytes()))
    (src,md5),=refs
    rec=dict(name=name,output=sha(file),package=target.relative_to(ROOT).as_posix(),packageSHA=sha(target),
             editorGeometry=bulk,positions=len(vc),faces=len(tri),orderedCorners=len(origin),
             materials=mat,materialByFaceExact=True,windingExact=True,uv0=True,
             sourceAtImport=src.decode(),importMD5=md5.decode().lower(),maxError=error,triangulation=origin_detail)
    if reference is not None:
        need(hashlib.md5(reference.read_bytes()).hexdigest()==rec['importMD5'],reference)
        rec.update(exact_reference(reference,m,mat,gl))
    else:
        need(name=='SM_RoastedChickenLeg','expected reference')
        rec['sourceStatus']='Regenerated from approved icon master. Not the original Fab FBX.'
        rec['normalNote']='Imported custom split-normal storage in Blender has finite precision.'
    return rec

def validate(tag,base,jpg):
    package=CONTENT/'Building/Campfire20261014/RoastingRack'if tag=='RACK' else CHICK if tag=='CHICKEN' else CONTENT/'Items/Consumables/SpoiledFood20261016'
    folder=COOK/'Prepared' if tag=='RACK' else RAW if tag=='CHICKEN' else SPOIL
    files=sorted((base/'Prepared').glob('*.fbx'))
    need(len(files)==dict(RACK=3,CHICKEN=2,SPOIL=1)[tag],files)
    meshes={};textures={};sources={}
    for f in files:
        ref=folder/f.name if f.stem!='SM_RoastedChickenLeg'else None
        target,=package.rglob(f.stem+'.uasset')
        meshes[f.stem]=check_mesh(f,target,ref,tag)
        if (base/'unwrapped'/f.name).exists():
            a,am,_=fbx(base/'unwrapped'/f.name)
            b,bm,_=fbx(base/'RackSource/Campfire_RoastingRack'/f.name)
            need(am==bm,f)
            for k in (b'Vertices',b'PolygonVertexIndex',b'Edges'):
                need(np.array_equal(arr(a[f.stem][0],k),arr(b[f.stem][0],k)),k)
            sources[f.stem]=dict(originalUVInput=sha(base/'RackSource/Campfire_RoastingRack'/f.name),
                                 rebuiltRaw=sha(base/'unwrapped'/f.name),originalTopologyExact=True)
    if tag=='RACK':
        for name,n in [('SM_Campfire_RoastSpit',4),('SM_Campfire_RoastSupports',12),('SM_Campfire_WithRack',32)]:
            need(meshes[name]['ucx']==n,name)
        need(len(sources)==2,sources)
    else:
        for p in sorted(package.rglob('T_*.uasset')):
            name=p.stem
            if name.startswith('T_RoastedChickenLeg_'):
                raster,=(base/'Textures').glob('*_4K_'+name.split('_')[-1]+'.jpg')
            else:
                raster=base/'Textures'/(name+'.png')
            md5=hashlib.md5(raster.read_bytes()).hexdigest()
            need(set(re.findall(rb'"FileMD5"\s*:\s*"([0-9a-fA-F]{32})"',p.read_bytes()))=={md5.encode()},p)
            mat,=p.parent.glob('M_*.uasset')
            mesh,=p.parent.glob('SM_*.uasset')
            need(name.encode()in mat.read_bytes() and mat.stem.encode() in mesh.read_bytes(),name)
            textures[name]=dict(sourceSHA256=sha(raster),digest=md5,material=mat.stem,
                                materialSHA256=sha(mat),packageSHA256=sha(p),texture=raster.name,
                                srgb=name.endswith('BaseColor'),flipGreen=name.endswith('NormalGL'),
                                channel=name.rsplit('_',1)[1],package=p.relative_to(ROOT).as_posix())
        need(len(textures)==(8 if tag=='CHICKEN'else 3),textures)
    return dict(meshes=meshes,textures=textures,rackInputs=sources)
