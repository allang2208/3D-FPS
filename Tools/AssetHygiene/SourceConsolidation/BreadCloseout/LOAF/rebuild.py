"""Build the approved loaf from a clean staged Blender file, without Unreal or Fab."""
from pathlib import Path
import sys,hashlib,re,struct,zipfile,json,os,shutil,subprocess,datetime
import numpy as np
from PIL import Image
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
SUITE=HERE.parent
LIB=SUITE.parent
BLENDER=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
WORK=ROOT/'Work/BreadMesh-01a2cd38'
sys.path[:0]=[str(LIB/'WeaponCloseout'),str(LIB/'CampfireFoodCloseout/RACK')]
import compare,blocks,mesh_layers
from compare import fbx, child, arr, arrays, expanded, props, source_payload
ITEMS={'LOAF':('Bread','bread'),'BAGUETTE':('Baguette','baguette_bread')}
def need(condition,details):
    if not condition:raise ValueError(details)
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def write(p,d):
    with p.open('x',encoding='utf8') as f:json.dump(d,f,ensure_ascii=False,indent=2)
def spec(p):
    name,digest=next(iter(unique:=set(re.findall(rb'"RelativeFilename"\s*:\s*"([^"]+)"[^}]*?"FileMD5"\s*:\s*"([a-fA-F0-9]{32})"',p.read_bytes()))))
    need(len(unique)==1,p)
    return name.decode('utf8'),digest.decode().lower()
def package(path):
    need(path.startswith('/Game/'),path)
    return ROOT/'Content'/(path[6:].split('.')[0]+'.uasset')
def paths(tag):
    title,item=ITEMS[tag]
    src=ROOT/'SourceAssets'/(title+'20261003')
    ref=src/'Export'/('SM_'+title+'.fbx')
    stage=src/(title+'_Authored.blend')
    saved=ROOT/'Content/Items/Consumables'/src.name
    icon=ROOT/'Content/ColdSteelData/Icons'/(item+'.png')
    return src,ref,stage,saved,icon
def inventory(tag):
    src,ref,stage,saved,icon=paths(tag)
    fs=[stage,ref,src/'import_receipt.json',src/'manifest.json',icon,icon.with_suffix('.uasset')]
    fs+=list(saved.rglob('*.uasset'))
    if tag=='LOAF':
        fs+=[ROOT.parent/'资产/bread_ukjkbef_high.zip',*(src/'Source').glob('*')]
    need(all(p.is_file()for p in fs),tag)
    return {(p.relative_to(ROOT)if p.is_relative_to(ROOT)else p).as_posix():sha(p)for p in sorted(fs)}
def clean_build(tag,label):
    need(re.fullmatch(r'[A-Za-z0-9_-]{1,45}',label),label)
    folder=WORK/(tag+'-'+label)
    area=folder/'isolated'
    need(not folder.exists()and area.resolve()==area,folder)
    area.mkdir(parents=True)
    stage=paths(tag)[2]
    for p in [stage,HERE/'produce.py']:
        shutil.copyfile(p,area/p.name)
        need(sha(area/p.name)==sha(p),p)
    temp=area/'temporary'
    temp.mkdir()
    env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'}
    env.update({k:str(temp)for k in ('BLENDER_USER_CONFIG','BLENDER_USER_SCRIPTS','TMP','TEMP','TMPDIR')})
    cmd=[str(BLENDER),'-b','--factory-startup','--offline-mode','--disable-autoexec','-t','3','--python-exit-code','2','-P',str(area/'produce.py'),'--',ITEMS[tag][0]]
    with (folder/'producer.log').open('xb')as log:
        subprocess.run(cmd,cwd=area,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
    return folder,read(area/'production.json')

def maxerr(a,b):
    return float(np.abs(a.astype(float)-b.astype(float)).max())
def degree(a,b):
    x=a.astype(float)
    y=b.astype(float)
    norm=np.linalg.norm(x,axis=1)*np.linalg.norm(y,axis=1)
    need(np.all(norm>0),'zero-length normal')
    cosine=np.sum(x*y,axis=1)/norm
    return float(np.degrees(np.arccos(np.clip(cosine,-1,1))).max())

def compare_geometry(ref,out,pkg,info,manifest,receipt):
    """Compare the display object, its separate UCX convex hull, and the saved editor LOD."""
    name=ref.stem
    hull='UCX_'+name+'_00'
    source,slots,gl=fbx(ref)
    result,available,settings=fbx(out)
    need(settings==gl and abs(gl['UnitScaleFactor'][0]-1.)<1e-7 and gl['UpAxis']==[2],settings)
    need(source.keys()==result.keys()=={name,hull},result.keys())
    need(available==slots==info['materials']==['Bread'],slots)
    exact=[];variations={};counts={}
    for k in (name,hull):
        geo,model=result[k]
        orig,origModel=source[k]
        want=props(origModel)
        got=props(model)
        a=np.array(want.pop('Lcl Translation',[0.,0.,0.]))
        b=np.array(got.pop('Lcl Translation',[0.,0.,0.]))
        need(want==got and maxerr(a,b)<1e-5,(k,want,got))
        need(got.get('Lcl Scaling',[1,1,1])==[1,1,1],k)
        need(got.get('Lcl Rotation',[0,0,0])==[0,0,0],k)
        need(np.allclose(b,[0,0,manifest['grip_height_cm'] if k==hull else 0],atol=1e-5),b)
        old=arrays(orig);fresh=arrays(geo)
        need(old.keys()==fresh.keys(),k)
        counts[k]=dict(arrays=len(old),translationDeltaCm=maxerr(a,b),translationCm=b.tolist())
        for key,x in old.items():
            y=fresh[key]
            label=k+key
            if np.array_equal(x,y):
                exact.append(label)
            elif key.endswith('Vertices#0'):
                err=maxerr(x,y)
                need(err<=1e-5,(k,key,err))
                variations[label]=dict(maxPositionCm=err)
            elif 'LayerElementNormal/' in key:
                # Indexed split normals can be re-ordered. Compare every polygon corner.
                angle=degree(expanded(geo,b'Normal'),expanded(orig,b'Normal'))
                need(angle<=.002,(k,key,angle))
                variations[label]=dict(maxExpandedNormalDegrees=angle)
            else:raise ValueError((k,key))
    geo=result[name][0]
    hullGeo=result[hull][0]
    v=arr(geo,b'Vertices').reshape(-1,3)
    collision=arr(hullGeo,b'Vertices').reshape(-1,3)+counts[hull]['translationCm']
    need(collision.shape==(8,3)and (arr(hullGeo,b'PolygonVertexIndex')<0).sum()==6,hull)
    extent=np.ptp(v,axis=0)
    need(maxerr(collision.min(0),v.min(0))<=1e-5 and maxerr(collision.max(0),v.max(0))<=1e-5,hull)
    need(maxerr(extent,np.asarray(manifest['dimensions_m'])*100)<1e-5 and
         maxerr(extent,np.asarray(receipt['dimensions_cm']))<1e-5,extent)
    need(abs(v[:,2].min())<1e-5 and abs(v[:,2].max()-manifest['length_cm'])<1e-5,name)
    need(b'CollisionPrims\x00\x02\x00\x00\x001\x00' in pkg.read_bytes(),pkg)
    e,l,bulk=source_payload(pkg)
    corners=e['Triangles__VertexInstanceIndex'].ravel()
    ix=arr(geo,b'PolygonVertexIndex')
    need(len(v)==info['vertices'] and len(ix)==3*info['triangles']==3*manifest['triangles'],name)
    need(np.all((ix<0).reshape(-1,3)==[False,False,True]),name)
    need(np.array_equal(e['VertexInstances__VertexIndex'][corners],np.where(ix<0,~ix,ix)),name)
    uv=expanded(geo,b'UV').copy()
    uv[:,1]=1-uv[:,1]
    sign=np.array([-1.,1.,1.]) # X reflection matches the scene-axis baking and the UE import.
    discrepancies=dict(positionCm=maxerr(v*sign,e['Vertices__Position']),
                       uv=maxerr(uv,e['VertexInstances__TextureCoordinate'][corners]),
                       normalDegrees=degree(expanded(geo,b'Normal')*sign,e['VertexInstances__Normal'][corners]))
    need(discrepancies['positionCm']<=1e-5 and discrepancies['uv']<=1e-6 and discrepancies['normalDegrees']<=.002,discrepancies)
    need(l['names']['PolygonGroups__ImportedMaterialSlotName']==slots,slots)
    indices=arr(child(geo,b'LayerElementMaterial'),b'Materials')
    need(np.array_equal(np.broadcast_to(indices,(info['triangles'],)),e['Triangles__PolygonGroupIndex']),name)
    imported,md5=spec(pkg)
    need(md5==hashlib.md5(ref.read_bytes()).hexdigest()and Path(os.path.normpath(pkg.parent/imported))==ref,pkg)
    need(sha(out)==info['sha256'],out)
    return dict(approvedFBX=ref.relative_to(ROOT).as_posix(),approvedSHA256=sha(ref),outputSHA256=sha(out),
        package=pkg.relative_to(ROOT).as_posix(),packageSHA256=sha(pkg),editorGeometry=bulk,
        originalImport=imported,importMD5=md5,unitScale=gl['UnitScaleFactor'][0],extentsCm=extent.tolist(),
        materials=slots,triangleMaterialsEqual=True,orientedCornersEqual=True,cornerCount=len(ix),
        vertices=len(v),triangles=len(ix)//3,maxError=discrepancies,ucx=1,geometry=counts,
        exactArrays=len(exact),exactLayerNames=exact,differences=variations)

def textures(tag,folder,src,saved,icon,info,manifest,receipt):
    title,item=ITEMS[tag]
    maps=folder/'Textures'
    maps.mkdir()
    tex=receipt['textures']
    mat=package(receipt['material'])
    target=package(receipt['meshes'][item])
    need(set(tex)==set(manifest['textures'])=={'AO','Specular','Roughness','BaseColor','Normal'},tex)
    need(mat.stem.encode() in target.read_bytes(),target)
    records={}
    for role,ref in sorted(tex.items()):
        p=package(ref)
        need(p.is_relative_to(saved) and p.stem.encode()in mat.read_bytes(),p)
        path,md5=spec(p)
        need(Path(path).name==Path(manifest['textures'][role]).name and path.lower().endswith('.jpg'),path)
        stream=p.read_bytes()
        descriptor,=blocks.blocks(stream)
        raw=b''.join(blocks.decode(stream,descriptor))
        digest=hashlib.sha256(raw).hexdigest()
        need(raw.startswith(b'\xff\xd8')and hashlib.md5(raw).hexdigest()==md5,p)
        if tag=='LOAF':
            need((src/'Source'/Path(path).name).read_bytes()==raw,path)
        if role in ['Roughness','BaseColor','Normal']:
            need(info['packed'][Path(path).name]==digest,path)
        dest=maps/Path(path).name
        with dest.open('xb')as f:f.write(raw)
        need(sha(dest)==digest,dest)
        with Image.open(dest)as im:
            need(im.size==(4096,4096)and im.format=='JPEG',dest)
        records[role]=dict(package=p.relative_to(ROOT).as_posix(),packageSHA256=sha(p),sourceAtImport=path,
              md5=md5,sha256=digest,exactImportedJPEG=True,bytes=len(raw),export=dest.relative_to(folder).as_posix(),
              packedInMaster=Path(path).name in info['packed'],material=mat.stem)
    name,imMD5=spec(icon.with_suffix('.uasset'))
    need(Path(name).name==icon.name and hashlib.md5(icon.read_bytes()).hexdigest()==imMD5,icon)
    with Image.open(icon) as img:
        need(img.format=='PNG'and img.mode=='RGBA'and list(img.size)==manifest['icon_size']==info['canvas'],icon)
    out=folder/'Icons'/icon.name
    out.parent.mkdir()
    shutil.copyfile(icon,out)
    need(sha(out)==sha(icon),icon)
    return dict(textures=records,material=mat.relative_to(ROOT).as_posix(),materialSHA256=sha(mat),
                icon=dict(file=icon.relative_to(ROOT).as_posix(),sha256=sha(icon),size=manifest['icon_size'],
                importMD5=imMD5,uePackageSHA256=sha(icon.with_suffix('.uasset')),rendered=False))

def raw_members(src,manifest):
    archive=ROOT.parent/'资产/bread_ukjkbef_high.zip'
    need(archive==Path(manifest['source_archive']),archive)
    table={}
    with zipfile.ZipFile(archive)as z:
        expected={f.name for f in (src/'Source').glob('*')if f.is_file()}
        need(len(z.namelist())==len(expected)==11 and set(z.namelist())==expected,'archive inventory')
        for key in sorted(expected):
            with z.open(key) as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
            need(sha(src/'Source'/key)==digest,key)
            table[key]=digest
    return dict(archive=archive.as_posix(),archiveSHA256=sha(archive),members=table)

def run(tag,stage,label):
    need(stage in ('trial','official')and tag in ITEMS and ROOT==Path.cwd()and sys.flags.optimize==0,stage)
    src,ref,master,saved,icon=paths(tag)
    title,item=ITEMS[tag]
    pin=SUITE/tag/'inputs.json'
    pins=read(pin)
    need(pins['id']=='BRD-'+tag+'-R01' and pins['files']==inventory(tag),'author or receipt changed')
    recipe=[HERE/'rebuild.py',HERE/'produce.py',pin,LIB/'CampfireFoodCloseout/RACK/compare.py',
            LIB/'WeaponCloseout/blocks.py',LIB/'WeaponCloseout/mesh_layers.py']
    if tag=='BAGUETTE':recipe.append(SUITE/tag/'rebuild.py')
    tools={p.relative_to(ROOT).as_posix():sha(p)for p in recipe}
    folder,info=clean_build(tag,label)
    manifest=read(src/'manifest.json')
    receipt=read(src/'import_receipt.json')
    target=package(receipt['meshes'][item])
    catalog=read(ROOT/'Content/ColdSteelData/items.json')[item]
    need(receipt['saved'] and target==saved/(ref.stem+'.uasset') and Path(manifest['mesh'])==ref,target)
    need(catalog['world_mesh']==receipt['meshes'][item] and ROOT/'Content/ColdSteelData'/catalog['ue_icon']==icon,item)
    output=folder/'isolated/Export'/ref.name
    comparison=compare_geometry(ref,output,target,info,manifest,receipt)
    images=textures(tag,folder,src,saved,icon,info,manifest,receipt)
    if tag=='LOAF':source=raw_members(src,manifest)
    else:source=dict(originalFolder=manifest['source'],originalFBXRestored=False,authoringMaster=master.relative_to(ROOT).as_posix(),
                     preparedFBX=ref.relative_to(ROOT).as_posix(),sourceJPEGs='UE retained source bytes with matching import MD5')
    need(inventory(tag)==pins['files'] and all(sha(ROOT/p)==h for p,h in tools.items()),'input drift')
    files={(ROOT/p).resolve().as_posix():h for p,h in pins['files'].items()}
    evidence=dict(id=pins['id'],stage=stage,passed=True,at=datetime.datetime.now().astimezone().isoformat(),item=item,
        inputs=dict(files=files),tools=tools,source=source,production=info,comparison=comparison,images=images,
        materialSource=manifest['listing'],publisher=manifest['publisher'],ueProcess=False,runtimeTested=False)
    write(folder/'evidence.json',evidence)
    print('PASS',tag,stage,folder,comparison['exactArrays'],comparison['maxError'])
if __name__=='__main__':run('LOAF',*sys.argv[1:])
