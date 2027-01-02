"""Isolate authoring, compare all six outputs and read back the shipping editor assets."""
from pathlib import Path
import sys,json,hashlib,struct,os,shutil,re,datetime,subprocess
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
CLOSE = HERE.parents[1]
LIB = CLOSE/'WeaponCloseout'
FBX = CLOSE/'CampfireFoodCloseout/RACK'
sys.path[:0] = [str(LIB), str(FBX)]
from compare import fbx, arrays, props, child, arr, expanded
import blocks, mesh_layers

CR = ROOT/'SourceAssets/WoodworkingCrystalBench'
V6 = CR.parent/'WoodworkingBenchV6Controls20261013'
LIVE = ROOT/'Content/Building/WoodworkingBenchV6Controls20261013'
PERF = (ROOT/'Content').resolve().parent/'ArtProduction/HillsTavernPerfOpt20261216/receipt.json'
BLENDER = Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
WORK = ROOT/'Work/WoodModel-01a2cd38'
MODEL = 'WD-MODEL-R01'
NAMES = ('SM_WoodworkingBench','SM_WoodworkingBenchBody')
def need(x,why):
    if not x: raise ValueError(why)
def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def read(p): return json.loads(p.read_bytes())
def write(p,d):
    with p.open('x',encoding='utf8') as h: json.dump(d,h,ensure_ascii=False,indent=2)

def produce(folder):
    need(folder.resolve()==folder and not folder.exists(),folder)
    stage = folder/'isolated'
    stage.mkdir(parents=True)
    for p in (HERE/'produce.py',CR/'GameReady/WoodworkingCrystalBench.blend'):
        target=stage/p.name
        shutil.copyfile(p,target)
        need(sha(target)==sha(p),p)
    contract=read(V6/'layout_manifest.json')
    write(stage/'collision.json',dict(boxes=contract['collision_boxes_m'],pivot=contract['blade_pivot_cm']))
    temp=stage/'temp'
    temp.mkdir()
    env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'}
    for k in ('TMP','TEMP','TMPDIR','BLENDER_USER_CONFIG','BLENDER_USER_SCRIPTS'):
        env[k]=str(temp)
    command=[str(BLENDER),'-b','--factory-startup','--offline-mode','--disable-autoexec','-t','3','--python-exit-code','2','-P',str(stage/'produce.py')]
    with (folder/'blender.log').open('xb') as log:
        subprocess.run(command,cwd=stage,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
    return stage,read(stage/'export.json')

def asset_metadata(raw):
    # These two UE 5.8 packages share a pinned name map. Check the relevant
    # name span before walking complete property tags, never search bare floats.
    start=raw.index(b'PerPlatformFloat\0')-4
    names={}
    for i in range(285,324):
        length,=struct.unpack_from('<i',raw,start)
        need(0<length<255,'unsupported name table')
        names[i]=raw[start+4:start+length+3].decode('ascii')
        start+=8+length
    need({k:names[k]for k in [285,293,297,315,323]}==
         {285:'PerPlatformFloat',293:'RelativeLocation',297:'ScreenSize',315:'StructProperty',323:'Vector'},names)
    def offsets(k,t,size):
        prop=struct.pack('<QQIQIIIIIB',k,315,1,t,1,1,0,0,size,8)
        return [hit.end()for hit in re.finditer(re.escape(prop),raw)]
    scr=offsets(297,285,12)
    pivot,=offsets(293,323,24)
    need(len(scr)==3 and b'WoodworkingSawPivot\0' in raw,'LOD or pivot layout changed')
    need(all(struct.unpack_from('<IfI',raw,p)[::2]==(0,0) for p in scr),'unhandled per-platform override')
    return dict(lodScreen=[round(struct.unpack_from('<f',raw,p+4)[0],6)for p in scr],
                lodOffsets=scr,location=list(struct.unpack_from('<ddd',raw,pivot)),socketOffset=pivot)

def contrast(fbxpath,reference,level,title,slots):
    new,mats,unit=fbx(fbxpath)
    ref,original,settings=fbx(reference)
    need(settings==unit and unit['UnitScaleFactor']==[1.] and unit['UpAxis']==[2],unit)
    need(mats==slots==original and new.keys()==ref.keys(),reference)
    hulls=sorted(k for k in ref if k.startswith('UCX_'))
    need(hulls==([]if level else [f'UCX_{title}_{i:02}'for i in range(27)]),hulls)
    visible,=[k for k in new if k not in hulls]
    exact=0
    deltas={}
    for k,(g,nd)in new.items():
        old,on=ref[k]
        need(props(nd)==props(on),k)
        one,two=arrays(g),arrays(old)
        need(one.keys()==two.keys(),k)
        for layer,val in one.items():
            other=two[layer]
            need(val.dtype==other.dtype and val.shape==other.shape,(k,layer))
            if np.array_equal(val,other):
                exact+=1
                continue
            need(k==visible and ('Tangents' in layer or 'Binormals' in layer),(k,layer))
            error=float(np.max(abs(val-other)))
            need(error<=3.e-7,(k,layer,error))
            deltas[layer]=error
    g,nd=new[visible]
    need(np.allclose(props(nd)['Lcl Rotation'],[0,0,180],atol=1.e-5,rtol=0) and
         props(nd)['Lcl Scaling']==[100.,100.,100.] and
         props(nd).get('Lcl Translation',[0,0,0])==[0,0,0],visible)
    return g,dict(file=reference.name,sha256=sha(reference),outputSHA256=sha(fbxpath),
                  convexHulls=hulls,exactArrays=exact,arrayCount=exact+len(deltas),
                  transformsExact=True,slotOrderExact=True,tangentDifferences=deltas)

def match_ue(g,slots,bulk,level,rendered):
    # Match every FBX face in winding order. In LOD0 UE discarded coincident
    # corners. LOD1/2 still contain them in MeshDescription, but not at build.
    raw=b''.join(blocks.decode(*bulk))
    e,lay=mesh_layers.parse(raw)
    need(b''.join(mesh_layers.chunks(e))==raw,'bulk round-trip')
    v=arr(g,b'Vertices').reshape(-1,3)
    idx=arr(g,b'PolygonVertexIndex').reshape(-1,3)
    need((idx[:,:2]>=0).all() and (idx[:,2]<0).all(),'not triangular')
    idx=np.where(idx<0,~idx,idx)
    corners=v[idx]
    duplicate=np.any(np.all(corners==np.roll(corners,1,axis=1),axis=2),axis=1)
    need(duplicate.sum()==304 and int((~duplicate).sum())==rendered,'degenerate count')
    used=np.ones(len(idx),dtype=bool) if level else ~duplicate
    tri=e['Triangles__VertexInstanceIndex']
    need(np.array_equal(idx[used],e['VertexInstances__VertexIndex'][tri]),'winding or indices')
    materials=arr(child(g,b'LayerElementMaterial'),b'Materials')
    labels=np.asarray(slots)[materials]
    ue_labels=np.asarray(lay['names']['PolygonGroups__ImportedMaterialSlotName'])[e['Triangles__PolygonGroupIndex']]
    need(np.array_equal(labels[used],ue_labels),'section transfer')
    uv=expanded(g,b'UV').reshape(-1,3,2)[used]
    uv[:,:,1]=1-uv[:,:,1]
    normals=expanded(g,b'Normal').reshape(-1,3,3)[used]*[1,-1,1]
    error=dict(positionCm=float(abs(v*[100,-100,100]-e['Vertices__Position']).max()),
               uv=float(abs(uv-e['VertexInstances__TextureCoordinate'][tri]).max()),
               normal=float(abs(normals-e['VertexInstances__Normal'][tri]).max()))
    need(error['positionCm']<=2e-5 and error['uv']<=2e-7 and error['normal']<=4e-7,error)
    colors=e['VertexInstances__Color']
    need(np.isfinite(colors).all() and (level!=0 or (colors==1.).all()),'color policy changed')
    return dict(geometrySHA256=hashlib.sha256(raw).hexdigest(),vertices=len(v),
                fbxTriangles=len(idx),editorTriangles=len(tri),builtTriangles=rendered,
                coincidentFaceIds=np.flatnonzero(duplicate).tolist(),
                coincidentSlots=sorted(set(labels[duplicate].tolist())),orientedFacesExact=True,
                usedSlots=sorted(set(labels[used].tolist())),perFaceMaterialsExact=True,
                ueColorSHA256=hashlib.sha256(colors.tobytes()).hexdigest(),lod0White=bool(level==0),
                maxError=error)

def inventory():
    files={CR/'GameReady/WoodworkingCrystalBench.blend',V6/'layout_manifest.json',
           PERF,CR/'geometry-export.json',CR/'installed.json',CR/'mesh-import.json',
           CR/'Surfaces/materials.json',ROOT/'Source/FPSGAME/Building/WoodworkingSawVisualComponent.cpp'}
    for name in NAMES:
        files.add(LIVE/(name+'.uasset'))
        files.update(CR/'GameReady'/f'{name}_LOD{i}.fbx'for i in range(3))
    for item in read(CR/'mesh-import.json'):
        for material in item['slots'].values():
            files.add(ROOT/'Content'/(material.split('.')[0][6:]+'.uasset'))
    return {f.relative_to(ROOT).as_posix() if f.is_relative_to(ROOT)else f.as_posix():sha(f)for f in sorted(files)}

def audit(stage,production,name):
    obj,=[s for s in read(CR/'mesh-import.json')if s['package'].endswith('/'+name)]
    need(obj in read(CR/'installed.json')['meshes'],name)
    src,=[s for s in read(CR/'geometry-export.json')['meshes']if s['name']==name]
    path=LIVE/(name+'.uasset')
    raw=path.read_bytes()
    meta=asset_metadata(raw)
    expected=[1.,.45,.18]
    if name.endswith('Body'):
        hist,=[p for p in read(PERF)['sm_screen_sizes']if p['package']==obj['package']]
        need(hist['status']=='tightened_screen_sizes' and hist['before_screen_sizes']==expected,hist)
        need(hist['lod_tris']==obj['triangles']and hist['after_files'][0]['after_sha256']==sha(path),path)
        need(hist['after_screen_sizes']==[1.,.55,.24],hist)
        expected=hist['after_screen_sizes']
        meta['revision']=dict(source=PERF.as_posix(),before=hist['before_screen_sizes'],after=expected)
    need(meta['location']==production['pivot']and meta['lodScreen']==expected,meta)
    def tag(key):
        hits=re.findall(key.encode()+rb'\x00....([a-zA-Z0-9]+)\x00',raw,re.S)
        return hits[-1].decode()
    need(tag('NaniteEnabled')=='False'and int(tag('CollisionPrims'))==obj['collision_hulls']==27 and
         int(tag('LODs'))==3 and int(tag('Triangles'))==obj['triangles'][0],name)
    imp,=re.findall(rb'AssetImportData\x00....([^\x00]{2,1024})',raw,re.S)
    record,=json.loads(imp)
    main=CR/'GameReady'/(name+'_LOD0.fbx')
    need(Path(record['RelativeFilename'])==main and record['FileMD5']==hashlib.md5(main.read_bytes()).hexdigest(),main)
    slots=list(obj['slots'])
    need(len(slots)==10 and slots==src['material_slots'],slots)
    paths=[x.split('.')[0]for x in obj['slots'].values()]
    found=[s.decode()for s in re.findall(rb'/Game/[a-zA-Z_0-9/]+',raw)]
    need(found[-10:]==paths and all(x.encode()+b'\0'in raw for x in slots),'saved material slots')
    need(set(read(CR/'Surfaces/materials.json').values())<=set(paths),name)
    level_blocks=list(blocks.blocks(raw))
    need(len(level_blocks)==3,'LOD bulk count')
    levels=[]
    for level,block in enumerate(level_blocks):
        product=production['products'][name][level]
        filename=f'{name}_LOD{level}.fbx'
        need(product['file']==filename and product['slots']==slots,product)
        need(src['files'][level]==dict(file=filename,triangles=product['triangles']),product)
        mesh,proof=contrast(stage/filename,CR/'GameReady'/filename,level,name,slots)
        check=match_ue(mesh,slots,(raw,block),level,obj['triangles'][level])
        need(check['fbxTriangles']==product['triangles'] and check['vertices']==product['vertices'],filename)
        levels.append(dict(fbx=proof,ue=check))
    return dict(package=obj['package'],sha256=sha(path),slots=obj['slots'],lods=levels,naniteEnabled=False,
                collisionPrims=27,importMD5=record['FileMD5'],**meta)

def run(phase,label):
    need(phase in ('trial','official')and re.fullmatch('[a-zA-Z0-9_-]{1,40}',label),'Invalid stage or label')
    files=inventory()
    need(read(HERE/'inputs.json')==dict(id=MODEL,files=files),'Source or baseline has changed')
    folder=WORK/label
    stage,production=produce(folder)
    results={name:audit(stage,production,name)for name in NAMES}
    need(files==inventory(),'Input changed during comparison')
    ref=(ROOT/'Source/FPSGAME/Building/WoodworkingSawVisualComponent.cpp').read_text(encoding='utf-8-sig')
    need(all(key in ref for key in ('WoodworkingSawPivot','SM_WoodworkingBenchBody','SM_WoodworkingSawBlade','CrystalCore')), 'consumer')
    toolset=[HERE/'rebuild.py',HERE/'produce.py',HERE/'inputs.json',LIB/'blocks.py',LIB/'mesh_layers.py',FBX/'compare.py']
    proof=dict(id=MODEL,stage=phase,passed=True,at=datetime.datetime.now().astimezone().isoformat(),
               tools={p.relative_to(ROOT).as_posix():sha(p)for p in toolset},
               inputs=dict(files={(ROOT/k).resolve().as_posix():v for k,v in files.items()}),
               production=production,comparison=results,ueRun=False,gameplayTested=False,
               scope='重出整台和台身六件 FBX，核对全部数组、三档模型体、逐面材质、锯轴、碰撞和屏幕阈值。不重导包，不发布地图和脚本。')
    write(folder/'evidence.json',proof)
    for name,d in results.items():
        print(phase,name,d['lodScreen'],[(row['ue']['builtTriangles'],row['fbx']['exactArrays'],row['fbx']['arrayCount'])for row in d['lods']])
if __name__=='__main__':run(*sys.argv[1:])
