"""Rebuild the V6 blade independently. Inspect saved FBX and UE sources only after Blender exits."""
from pathlib import Path
from datetime import datetime
import hashlib, json, os, re, shutil, struct, subprocess, sys
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
LIB = HERE.parents[1]
sys.path[:0] = [str(LIB/'WeaponCloseout'), str(LIB/'CampfireFoodCloseout/RACK')]
import compare as fb
import blocks, mesh_layers
BLENDER = Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
V6 = ROOT/'SourceAssets/WoodworkingBenchV6Controls20261013'
READY = V6/'GameReady'
BLEND = READY/'WoodworkingBench_NoGuard_RedEdge.blend'
SURFACES = ROOT/'SourceAssets/WoodworkingCrystalBench/Surfaces'
UPDATED = ROOT/'SourceAssets/WorkbenchMaterialUnification20261108'
BUILD = ROOT/'Source/FPSGAME/Building'
CONTENT = ROOT/'Content'
SITE = CONTENT/'Building'/V6.name
FACETS = CONTENT.resolve().parent/'ArtProduction/WoodworkingCrystalBench/20261121-Facets'
WORK = ROOT/'Work/WoodSaw-01a2cd38'
NAME = 'SM_WoodworkingSawBlade'
LABEL = 'WD-SAW-R01'
PIVOT = [86.5,0.,88.8]

def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def get(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))

def require(check,detail):
    if not check:
        raise ValueError(detail)

def package(name):
    require(name.startswith('/Game/'),name)
    return CONTENT/(name[6:].split('.')[0]+'.uasset')

def pin():
    make = [BLEND,V6/'refine.py']
    check = [V6/f for f in ['layout_manifest.json','registration.json','paint_material.py','apply_saw_highlight.py',
                        'import_receipt.json','import_meshes.py','finalize_lods.py']]
    check += [READY/f'{NAME}_LOD{i}.fbx' for i in range(3)]
    check += [BUILD/f for f in ['WoodworkingWorldView.cpp','WoodworkingSawVisualComponent.cpp',
                                 'WoodworkingSawVisualComponent.h','WoodworkingSaw.h','WoodworkingSystem.cpp']]
    check += [SITE/f for f in ['SM_WoodworkingBench.uasset','SM_WoodworkingBenchBody.uasset',NAME+'.uasset',
                               'Materials/M_SawEdgePaint.uasset','Materials/MI_SawEdgeMerged.uasset']]
    check += [CONTENT/'ColdSteelData/woodworking.json',CONTENT/'Building/WoodworkingSawHighlight20261013/M_SawCutGuide.uasset',
              CONTENT/'Building/WorkbenchSurfaces20261108/M_WBU_WoodworkingProps.uasset',
              CONTENT/'Building/WoodworkingBenchV4/Materials/M_WW_PropsAtlas.uasset']
    for k in ['BaseColor','Normal','Emissive','ORM']:
        name = 'T_WW_Props_'+k
        check += [ROOT/f'SourceAssets/WoodworkingBenchV4/GameReady/Textures/{name}.png',
                  CONTENT/f'Building/WoodworkingBenchV4/Textures/{name}.uasset']
    # The shared publication programs belong to FW-MATERIAL-R01. Only its
    # signed mapping, installed package and revision records are read here.
    check += [UPDATED/f for f in ['material_mapping.json','Receipts/upgrade.json','Receipts/readback.json',
                                  'Receipts/audit.json']]
    check += [SURFACES/f for f in ['installed.json','materials.json','author.py']]
    check += [CONTENT/'Building/WoodworkingCrystalBench/Surfaces/M_WorkshopDriveCrystal.uasset']
    check += [FACETS/f for f in ['published-final.json','published-first-pass.json']]
    return make,check

def asset_record(path):
    b=path.read_bytes()
    pair,=set(re.findall(rb'"RelativeFilename"\s*:\s*"([^"]+)"[^}]*?"FileMD5"\s*:\s*"([a-fA-F0-9]{32})"',b))
    filename=Path(os.path.normpath(path.parent/pair[0].decode('utf8')))
    return filename,pair[1].decode('ascii').lower()

def read_lod(index,path,raw):
    ref=READY/path.name
    models,slots,units=fb.fbx(path)
    source,materials,reference=fb.fbx(ref)
    require(models.keys()==source.keys() and len(models)==1 and slots==materials==['WW_PropsAtlas','WW_SawEdgePaint'],ref)
    mesh,node=next(iter(models.values()))
    original,origin=next(iter(source.values()))
    require(fb.props(node)==fb.props(origin),ref)
    require(all(units[k]==reference[k] for k in ['CoordAxis','FrontAxis','UpAxis','UnitScaleFactor']),ref)
    require(np.allclose(fb.props(node)['Lcl Scaling'],100) and np.allclose(fb.props(node)['Lcl Rotation'],[0,0,180],atol=.00001),ref)
    generated=fb.arrays(mesh)
    expected=fb.arrays(original)
    require(generated.keys()==expected.keys() and len(generated)==11,ref)
    for k,data in generated.items():
        require(np.array_equal(data,expected[k]),(ref,k))
    a,layout=mesh_layers.parse(raw)
    require(b''.join(mesh_layers.chunks(a))==raw,'MeshDescription roundtrip')
    points=fb.arr(mesh,b'Vertices').reshape(-1,3)*[100.,-100.,100.]
    faces=fb.arr(mesh,b'PolygonVertexIndex').reshape(-1,3)
    require((faces[:,2]<0).all() and (faces[:,:2]>=0).all(),path)
    faces=np.where(faces<0,~faces,faces)
    triangle=a['Triangles__VertexInstanceIndex']
    require(np.array_equal(faces,a['VertexInstances__VertexIndex'][triangle]),'directed indices')
    ue_slots=layout['names']['PolygonGroups__ImportedMaterialSlotName']
    fb_ids=fb.arr(fb.child(mesh,b'LayerElementMaterial'),b'Materials')
    ue_ids=a['Triangles__PolygonGroupIndex']
    require(ue_slots==['WW_SawEdgePaint'] and len(fb_ids)==len(ue_ids)==len(faces)
            and np.all(ue_ids==0) and np.all(fb_ids==1),'material slots')
    uv=fb.expanded(mesh,b'UV')
    uv[:,1]=1.-uv[:,1]
    normals=fb.expanded(mesh,b'Normal')*[1.,-1.,1.]
    errors=dict(positionCm=float(abs(a['Vertices__Position']-points).max()),
                uv=float(abs(uv-a['VertexInstances__TextureCoordinate'][triangle.ravel()]).max()),
                normalComponent=float(abs(normals-a['VertexInstances__Normal'][triangle.ravel()]).max()))
    require(errors['positionCm']<2e-6 and errors['uv']<1e-7 and errors['normalComponent']<1e-6,errors)
    return dict(lod=index,triangles=len(faces),vertices=len(points),reference=ref.relative_to(ROOT).as_posix(),
        approvedSHA256=sha(ref),outputSHA256=sha(path),editorSHA256=hashlib.sha256(raw).hexdigest(),
        slots=slots,usedSlot=ue_slots[0],orientedTrianglesMatch=True,materialByFaceExact=True,maxError=errors,
        maxRadiusCm=float(np.linalg.norm(points[:,1:],axis=1).max()),exactArrays=len(generated),
        contents={k:hashlib.sha256(x.tobytes()).hexdigest() for k,x in generated.items()})

def consumer_evidence():
    checks={
        'WoodworkingSawVisualComponent.cpp':['SM_WoodworkingBenchBody.SM_WoodworkingBenchBody',
            'SM_WoodworkingSawBlade.SM_WoodworkingSawBlade','GetNetMode()==NM_DedicatedServer',
            'RequestAsyncLoad(Paths','WoodworkingSawPivot','Blade->SetMaterial(Slot,Paint)',
            'Blade->GetNumMaterials()','Blade->SetCollisionEnabled(ECollisionEnabled::NoCollision)',
            'bAdjusting?FVector(0,0,-12)','CrystalCore','DriveStrength','bPowered?1.8f:1.f',
            'FVector::XAxisVector','*720.','Station->SetStaticMesh(OriginalMesh)'],
        'WoodworkingSaw.h':['StockBottom=95.65','StockThickness=1.2','BladeRadius=16.2','SawHeight=88.8'],
        'WoodworkingWorldView.cpp':['WoodworkingSawPivot','GetSocketTransform','M_SawCutGuide',
            'SawGuide->SetMaterial','SawGuide->AttachToComponent','SawOrigin.Z','!S->MotorRunning()'],
        'WoodworkingSystem.cpp':['Device::BladeRadius*Device::BladeRadius-Height*Height','SawRules.ContactLength=2*']
    }
    areas={}
    for k,terms in checks.items():
        lines=(BUILD/k).read_text(encoding='utf-8-sig').splitlines()
        sites={v:[i for i,line in enumerate(lines,1) if v in line] for v in terms}
        require(all(sites.values()),(k,sites))
        areas[k]=sites
    params=get(CONTENT/'ColdSteelData/woodworking.json')['saw']
    length=2*(16.2**2-(95.65+1.2-88.8)**2)**.5
    return dict(sites=areas,parameters=params,contactLengthCm=length,contactPixels=length/params['centimetersPerPixel'],
                adjustmentClearanceCm=round(95.65-(88.8+16.2-12.),5),visualSpeedDeg=720)

def bindings():
    edge=SITE/'Materials/M_SawEdgePaint.uasset'
    merged=SITE/'Materials/MI_SawEdgeMerged.uasset'
    blade=(SITE/(NAME+'.uasset')).read_bytes()
    reg=get(V6/'registration.json')
    receipt,=[entry for entry in get(V6/'import_receipt.json')['meshes'] if entry['mesh'].endswith('.'+NAME)]
    old=receipt['materials']
    require(reg['blade_mesh'].split('.')[0]==receipt['mesh'].split('.')[0],reg)
    mapping=get(UPDATED/'material_mapping.json')
    target=receipt['mesh']
    change,=[x for x in get(UPDATED/'Receipts/upgrade.json')['bindings'] if x['mesh']==target]
    saved,=[x for x in get(UPDATED/'Receipts/readback.json')['meshes'] if x['asset']==target]
    require(saved['binding_matches'] and saved['triangles']==receipt['triangles'],saved)
    new=[mapping['mapping'][old[0]],old[1]]
    require(change['changes']==[dict(slot=0,name='WW_PropsAtlas',before=old[0],after=new[0])],change)
    require(all(package(x).is_file() and x.split('.')[0].encode() in blade for x in new),new)
    require(package(new[1])==edge and old[0].split('.')[0].encode() not in blade,edge)
    paint=edge.read_bytes()
    for value in [b'BladePivotCm',b'20261013_RedContrast2',b'EyeAdaptationInverse',
                  b'smoothstep(13.2,13.4,length((LocalPosition-BladePivot).yz))',
                  struct.pack('<3f',.85,.005,.003),struct.pack('<f',1.5)]:
        require(value in paint,repr(value))
    mi=merged.read_bytes()
    require(struct.pack('<4f',*PIVOT,0.) in mi and b'BladePivotCm' in mi and new[1].split('.')[0].encode() in mi,merged)
    tex={}
    for t in re.findall(rb'/Game/Building/WoodworkingBenchV4/Textures/T_WW_Props_\w+',paint):
        f=package(t.decode())
        src,md=asset_record(f)
        require(src==ROOT/'SourceAssets/WoodworkingBenchV4/GameReady/Textures'/f.with_suffix('.png').name and
                hashlib.md5(src.read_bytes()).hexdigest()==md,f)
        tex[f.stem]=md
    require(len(tex)==4,'four source textures')
    guide=(CONTENT/'Building/WoodworkingSawHighlight20261013/M_SawCutGuide.uasset').read_bytes()
    require(b'VertexColor' in guide and b'EyeAdaptationInverse' in guide,'saw guide')
    final=get(FACETS/'published-final.json')
    first=get(FACETS/'published-first-pass.json')
    crystal=get(SURFACES/'materials.json')['crystal']
    saved_crystal,=[s for s in get(SURFACES/'installed.json') if s['asset']==crystal]
    require(first['previous']==final['previous'] and first['current']==final['iteration_base']
            and crystal==final['package'] and saved_crystal['sha256']==final['current']==sha(package(crystal)).upper(),final)
    crystal_data=package(crystal).read_bytes()
    require(all(x in crystal_data for x in [b'DriveStrength',b'clamp(Power,0.,2.)',b'EyeAdaptation']),'crystal response')
    sockets={}
    for k in ('mesh','body_mesh'):
        p=package(reg[k]); b=p.read_bytes()
        offset=b.index(struct.pack('<3d',*PIVOT))
        require(all(x in b for x in (b'WoodworkingSawPivot', b'CrystalCore', b'MI_SawEdgeMerged',crystal.encode())),p)
        sockets[k]=dict(path=reg[k],offset=offset,cm=list(struct.unpack_from('<3d',b,offset)))
    return dict(sockets=sockets,old=old,saved=new,sourceMaps=tex,materialUpgrade=change,readback=saved,
                bladeOverride='M_SawEdgePaint',merged='MI_SawEdgeMerged',paintMaskRadiusCm=[13.2,13.4],
                exposureCompensated=True,crystal=final,drive=[1.,1.8])

def main(stage,batch):
    require(stage in ('trial','official') and re.fullmatch('[a-zA-Z0-9_-]{1,38}',batch) and ROOT==Path.cwd(),batch)
    make,check=pin()
    def rel(p):return p.relative_to(ROOT).as_posix() if p.is_relative_to(ROOT) else p.as_posix()
    spec=get(HERE/'inputs.json')
    require(spec['id']==LABEL and spec['production']==[rel(p) for p in make],LABEL)
    require(all(sha(p)==spec['files'][rel(p)]for p in make),'master fingerprint')
    out=WORK/batch
    require(not out.exists() and out.resolve()==out,out)
    clean=out/'isolated';clean.mkdir(parents=True)
    for p in [*make,HERE/'produce.py']:
        shutil.copyfile(p,clean/p.name)
        require(sha(p)==sha(clean/p.name),p)
    tmp=out/'tmp';tmp.mkdir()
    env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'}
    for k in ('TMP','TEMP','TMPDIR','BLENDER_USER_CONFIG','BLENDER_USER_SCRIPTS'):
        env[k]=str(tmp)
    cmd=[str(BLENDER),'-b','--factory-startup','--offline-mode','--disable-autoexec','-t','2',
         '--python-exit-code','2','-P',str(clean/'produce.py')]
    with (out/'blender.log').open('xb')as log:
        subprocess.run(cmd,check=True,cwd=clean,stdout=log,stderr=subprocess.STDOUT,env=env)
    made=get(clean/'produced.json')
    require({rel(p):sha(p)for p in make+check}==spec['files'],'input set changed')
    target=SITE/(NAME+'.uasset')
    src,md5=asset_record(target)
    require(src==READY/(NAME+'_LOD0.fbx') and hashlib.md5(src.read_bytes()).hexdigest()==md5,src)
    data=target.read_bytes()
    chunks=list(blocks.blocks(data))
    require(len(chunks)==3,'three source LODs')
    reports=[read_lod(i,clean/(NAME+'_LOD%d.fbx'%i),b''.join(blocks.decode(data,h)))for i,h in enumerate(chunks)]
    record=get(V6/'layout_manifest.json')
    layout,=[r for r in record['meshes']if r['name']==NAME]
    require(made['localCenter']==[0.,0.,0.] and record['blade_pivot_cm']==PIVOT,record['blade_pivot_cm'])
    require([r['triangles']for r in reports]==made['triangles']==layout['lod_triangles']==[1280,704,434],made)
    require(abs(reports[0]['maxRadiusCm']-16.2)<1e-4,reports[0]['maxRadiusCm'])
    tags=dict(re.findall(rb'(CollisionPrims|LODs|Triangles|NaniteEnabled)\0....([0-9a-zA-Z]+)\0',data))
    require(tags=={b'CollisionPrims':b'0',b'LODs':b'3',b'Triangles':b'1280',b'NaniteEnabled':b'False'},tags)
    offsets=[data.index(struct.pack('<iiBfi',12,8,0,v,0))for v in (.45,.18)]
    tools=[Path(__file__).resolve(),HERE/'produce.py',HERE/'inputs.json',LIB/'CampfireFoodCloseout/RACK/compare.py',
           LIB/'WeaponCloseout/blocks.py',LIB/'WeaponCloseout/mesh_layers.py']
    report=dict(id=LABEL,stage=stage,at=datetime.now().astimezone().isoformat(),passed=True,
        tools={rel(p):sha(p)for p in tools},inputs=dict(files={p.resolve().as_posix():sha(p)for p in make+check}),
        production=made,comparison=reports,material=bindings(),consumers=consumer_evidence(),
        screenSizes=[1.,.45,.18],screenSizePropertyOffsets=offsets,importMD5=md5,
        ueProcess=False,engineImport=False,runtimeTested=False)
    with (out/'evidence.json').open('x',encoding='utf8')as fp:
        json.dump(report,fp,ensure_ascii=False,indent=2)
    print(LABEL,stage,out,made['triangles'],len(report['inputs']['files']))

if __name__=='__main__':main(*sys.argv[1:])
