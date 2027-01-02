"""Compare staged output against the registered FBX and original UE 5.8 source geometry offline."""
from pathlib import Path
import datetime, hashlib, json, os, re, struct, sys, zlib, base64
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
DEPS=HERE.parents[1]/'WeaponCloseout'
FBX=HERE.parents[1]/'CampfireFoodCloseout/RACK'
sys.path[:0]=[str(FBX),str(DEPS)]
from compare import arrays, arr, child, expanded, fbx, props, source_payload
V3=Path('SourceAssets/CastingStation20260926/AnvilReferenceV3/Authored')
V5=Path('SourceAssets/CastingStationRealism20260927/Authored')
UE=Path('Content/Props/CastingStation20260926')
def need(ok,detail):
    if not ok:raise ValueError(detail)
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def ue_import(data):
    # Ignore the unrelated previous imports stored in other portions of the .uasset.
    key=b'AssetImportData\x00'
    start=data.index(key,data.index(b'ApproxSize\x00'))+len(key)
    size,=struct.unpack_from('<i',data,start)
    need(0<size<65536,size)
    row,=json.loads(data[start+4:start+4+size-1])
    return row

def compare_fbx(name,staged,ref):
    m,slots,settings=fbx(staged)
    old,oldslots,oldsettings=fbx(ref)
    need(len(m)==1 and name in m and old.keys()==m.keys(),name)
    need(slots==oldslots and settings==oldsettings,name)
    obj,node=m[name]
    prev,prevnode=old[name]
    need(props(node)==props(prevnode),'transform '+name)
    values=arrays(obj)
    wanted=arrays(prev)
    need(values.keys()==wanted.keys(),name)
    errors={}
    for layer,a in values.items():
        b=wanted[layer]
        need(a.shape==b.shape and a.dtype==b.dtype,layer)
        if not np.array_equal(a,b):
            delta=float(np.max(np.abs(a-b)))
            need(('Tangents#' in layer or 'Binormals#' in layer) and delta<=5e-7,(name,layer,delta))
            errors[layer]=delta
    report=dict(rebuilt=staged.name,rebuiltSHA256=digest(staged),
                currentFBX=ref.relative_to(ROOT).as_posix(),currentSHA256=digest(ref),
                arrays=len(values),exactArrays=len(values)-len(errors),maxBasisDifferences=errors,
                transform=props(node),fbxMaterials=slots)
    return report,obj,slots,settings

def check(name,box,provenance,colors):
    path=(V3 if name=='SM_CastingAnvil' else V5)/(name+'.fbx')
    ref=ROOT/path
    package=ROOT/UE/(name+'.uasset')
    provenance.update([ref,package])
    report,obj,slots,settings=compare_fbx(name,box/path,ref)
    data=package.read_bytes()
    md=ue_import(data)
    need(Path(os.path.normpath(package.parent/md['RelativeFilename']))==ref,md)
    expected=md['FileMD5'].lower()
    actual=hashlib.md5(ref.read_bytes()).hexdigest()
    water=name=='SM_CoolingWater'
    if water:
        need((expected,actual)==('d38519606774bf2c1febc2fd0ffa9f84','ca2fcd5789bbeac42a84d17131c82632'),md)
    else:need(expected==actual,md)
    bindings=sorted(set(s.decode() for s in re.findall(rb'/Game/Props/[\w/]+/M[I]?_[\w]+',data)))
    need(bindings,name)
    for rel in bindings:
        file=ROOT/'Content'/(rel.removeprefix('/Game/')+'.uasset')
        need(file.is_file(),rel)
        provenance.add(file)
    need(settings['UnitScaleFactor']==[1.] and settings['UpAxis']==[2],settings)
    transform=report['transform']
    need(transform['Lcl Scaling']==[100,100,100] and transform['Lcl Rotation'][:2]==[0,0]
         and abs(transform['Lcl Rotation'][2]-180)<.00001 and transform.get('Lcl Translation',[0,0,0])==[0,0,0],name)
    angle=np.deg2rad(transform['Lcl Rotation'][2])
    a,b=np.cos(angle),np.sin(angle)
    q=np.array([[-a,b,0],[b,a,0],[0,0,1.]])
    v=arr(obj,b'Vertices').reshape(-1,3)
    ue,layout,bulk=source_payload(package)
    ix=arr(obj,b'PolygonVertexIndex')
    need(np.array_equal(np.flatnonzero(ix<0),np.arange(2,len(ix),3)),name)
    ix=np.where(ix<0,~ix,ix)
    triangles=ue['Triangles__VertexInstanceIndex']
    points=triangles.ravel()
    need(np.array_equal(ue['VertexInstances__VertexIndex'][points],ix),name)
    n=expanded(obj,b'Normal')
    if len(n)!=len(ix):n=n[ix]
    t=arr(child(obj,b'LayerElementTangent'),b'Tangents').reshape(-1,3)
    u=arr(child(obj,b'LayerElementBinormal'),b'Binormals').reshape(-1,3)
    sign=np.sign((np.cross(n,t)*u).sum(axis=1))
    need(np.array_equal(np.where(sign==0,1,sign),ue['VertexInstances__BinormalSign'][points]),name)
    uv=expanded(obj,b'UV')
    uv[:,1]=1-uv[:,1]
    def vmax(x):return float(np.max(np.abs(x)))
    errors=dict(positionCm=vmax((v@q.T*100).astype(np.float32)-ue['Vertices__Position']),
                uv0=vmax(uv-ue['VertexInstances__TextureCoordinate'][points]),
                normals=vmax(n@q.T-ue['VertexInstances__Normal'][points]),
                tangents=vmax(t@q.T-ue['VertexInstances__Tangent'][points]))
    need(errors['positionCm']<=1e-10 and errors['uv0']<=1e-7 and
         errors['normals']<=5e-7 and errors['tangents']<=6e-7,(name,errors))
    group=arr(child(obj,b'LayerElementMaterial'),b'Materials')
    labels=np.asarray(slots)[np.broadcast_to(group,(len(triangles),))]
    inuse=layout['names']['PolygonGroups__ImportedMaterialSlotName']
    need(np.array_equal(labels,np.asarray(inuse)[ue['Triangles__PolygonGroupIndex']]),name)
    native=ue['VertexInstances__Color'][points].astype('<f4')
    layers={}
    for layer in (item for item in obj.elems if item.id==b'LayerElementColor'):
        key=child(layer,b'Name').props[0].decode()
        vals=arr(layer,b'Colors').reshape(-1,4)[arr(layer,b'ColorIndex')]
        layers[key]=dict(currentFBXExact=True,sha256=hashlib.sha256(vals.tobytes()).hexdigest(),
                         range=[vals.min(0).tolist(),vals.max(0).tolist()])
    # Retain the engine's existing corner colours, keyed by the exact per-triangle order,
    # separately from all source paint layers. No colour reimport or game-asset edit.
    raw=native.tobytes()
    colors[name]=dict(vertexOrderSHA=hashlib.sha256(ix.astype('<i4').tobytes()).hexdigest(),
                      sha256=hashlib.sha256(raw).hexdigest(),corners=len(native),
                      littleEndianFloat32RGBA=base64.b64encode(zlib.compress(raw,9)).decode())
    report.update(original=md,currentMD5=actual,matchedImport=expected==actual,
                  importDate=datetime.datetime.fromtimestamp(int(md['Timestamp'])).astimezone().isoformat(),
                  currentFileDate=datetime.datetime.fromtimestamp(ref.stat().st_mtime).astimezone().isoformat(),
                  package=package.relative_to(ROOT).as_posix(),packageSHA256=digest(package),
                  bulkSHA256=bulk,positions=len(v),triangles=len(triangles),corners=len(points),
                  windingAndIndexExact=True,materialByTriangleExact=True,usedSlots=inuse,materials=bindings,
                  maxError=errors,zeroBasisCorners=int((sign==0).sum()),authoredColorLayers=layers,
                  engineColor=dict(hash=colors[name]['sha256'],range=[native.min(0).tolist(),native.max(0).tolist()]))
    if water:
        need(report['exactArrays']==report['arrays']==11 and len(v)==1153 and len(triangles)==2208
             and errors['positionCm']==0 and slots==['Water'] and not layers and
             any(x.endswith('/M_QuenchWater')for x in bindings),report)
    return report

def compare_waters(provenance):
    # A separate single-surface export and in-place exports are triangulated
    # in different origins. Verify the same 96-sided rings and every quad boundary.
    def layer(name):
        package=ROOT/UE/(name+'.uasset')
        provenance.add(package)
        mesh,layout,bulk=source_payload(package)
        water=layout['names']['PolygonGroups__ImportedMaterialSlotName'].index('Water')
        corners=mesh['Triangles__VertexInstanceIndex'][mesh['Triangles__PolygonGroupIndex']==water]
        vertices=mesh['VertexInstances__VertexIndex'][corners]
        unique,reverse=np.unique(vertices,return_inverse=True)
        xyz=mesh['Vertices__Position'][unique]
        index=reverse.reshape(vertices.shape)
        uv=mesh['VertexInstances__TextureCoordinate'][corners]
        grouped=np.empty((len(unique),2),dtype=np.float32)
        grouped[index]=uv
        need(np.array_equal(grouped[index],uv),name)
        return xyz,index,grouped,bulk
    def outline(pair):
        edges=set()
        for tri in pair.tolist():
            for a,b in zip(tri,tri[1:]+tri[:1]):
                if (b,a) in edges:edges.remove((b,a))
                else: edges.add((a,b))
        need(len(edges)==4,edges)
        return edges
    pos,ix,uv,_=layer('SM_CoolingWater')
    report={}
    for body in ('SM_CastingStation','SM_CastingStationBareRack'):
        other,tris,mapped,bulk=layer(body)
        error=float(np.max(abs(other-pos-[42,-30,46])))
        need(np.array_equal(mapped,uv)and error<1e-5 and np.all(other[:,2]==46),body)
        need(np.array_equal(ix[:96],tris[:96]),body)
        diffs=[]
        for n in range(96,1152):
            pair=[n,n+1056]
            if not np.array_equal(ix[pair],tris[pair]):
                need(outline(ix[pair])==outline(tris[pair]),pair)
                diffs.append(pair)
        need(len(diffs)==8,diffs)
        report[body]=dict(editorBulkSHA256=bulk,quads=1056,orientedBoundaryEqual=True,
            planarDiagonalChanges=diffs,maxPlacedDeltaCm=error,vertexUVsEqual=True)
    return report

def consumers(tag,box,provenance):
    import json
    def read(rel):
        path=ROOT/rel
        provenance.add(path)
        return path.read_text(encoding='utf-8-sig')
    def lookup(rel,terms):
        lines=read(rel).splitlines()
        out={s:[i for i,l in enumerate(lines,1) if s in l] for s in terms}
        need(all(out.values()),(rel,out))
        return out
    building='Source/FPSGAME/Building/'
    sources={'Content/ColdSteelData/mine_cavern_catalog.json':['SM_CastingAnvil','SM_CoolingBarrel'],
             building+'CastingToolRackComponent.cpp':['SM_CastingStationBareRack','SM_RackTongs','SM_RackHammer','SM_RackFile','SM_RackPoker','SwapMeshKeepingMaterials','HookX[4]={8.f,27.f,43.f,57.f}','FVector(HookX[Index],44.f,94.30f)'],
             building+'VoxelBuildPrefabActor.cpp':['VoxelCastingStationId'],
             building+'SmeltingCasting.cpp':['VoxelCastingStationId','FindAvailableCastingStation'],
             building+'ForgeInteraction.cpp':['QuenchSurface','GetMaterialIndex(TEXT("Water"))'],
             building+'ForgeQuenchPresentation.cpp':['QuenchDrop','QuenchSurface','19.5*19.5'],
             building+'PotionWorkbenchVisualComponent.cpp':['SM_CoolingWater','M_QuenchWater']}
    lines={rel:lookup(rel,terms) for rel,terms in sources.items()}
    def metadata(d):
        m=json.loads((d/V5/'manifest.json').read_bytes())
        for row in m['assets'].values():del row['fbx']
        return m
    m=metadata(box)
    need(m==metadata(ROOT) and m['revision']=='CastingRealismV5_RackV7_Wind','manifest')
    provenance.add(ROOT/V5/'manifest.json')
    sockets=m['sockets_ue_cm']
    need(sockets['QuenchSurface']==m['assets']['SM_CoolingWater']['pivot_ue_cm']==[42,-30,46],sockets)
    for name in ['SM_CastingStation','SM_CastingStationBareRack']:
        pkg=ROOT/UE/(name+'.uasset')
        provenance.add(pkg)
        raw=pkg.read_bytes()
        need(all(key in raw for key in (b'Water\0',b'QuenchSurface\0',b'AnvilFace\0',b'M_QuenchWater')),pkg)
    need(m['tool_rack']['hook_centers_cm']==[8,27,43,57],m['tool_rack'])
    for part,pivot in m['tool_rack']['swing_pivots_ue_cm'].items():
        need(m['assets']['SM_Rack'+part]['pivot_ue_cm']==pivot,pivot)
    saves={}
    for receipt in ['install-20260927-181834.json','tool-rack-20260927-192215.json','tool-rack-20260927-203032.json','tool-rack-20260927-203741.json']:
        saves[receipt]=json.loads(read(V5.parent/receipt))['saved']
    needle='/Game/Props/CastingStation20260926/SM_CoolingWater.SM_CoolingWater'
    need([needle in group for group in saves.values()]==[True,False,False,False],'water history')
    return dict(dependencies=lines,sockets=sockets,version=m['revision'],pivots=m['tool_rack']['swing_pivots_ue_cm'],
                seats=m['receiver_slots_ue_cm'],savedHistory=saves,waterInstances=compare_waters(provenance),
                materialRule='Preserve UE per-corner colours and separate FBX author layers. No automated colour replacement.')
