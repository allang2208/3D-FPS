"""Forge production from immutable local donor files and the original authoring recipe."""
from pathlib import Path
import datetime,os,re,json,sys,hashlib,shutil,subprocess
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
SUITE=HERE.parent
COMMON=SUITE.parent
READER=COMMON/'WeaponCloseout'
LAYERS=COMMON/'CampfireFoodCloseout/RACK'
sys.path[:0]=[str(READER),str(LAYERS)]
import compare as fb
SRC=ROOT/'SourceAssets'
DONOR=SRC/'MannyGraspDonor20260912'
V7=SRC/'ModularOutfit20260925/BarePalmV7'
ART=SRC/'ForgeInteraction20260927'
DATA=ROOT/'Content/ColdSteelData'
LIVE=ROOT/'Content/Props/ForgeInteraction20260927'
TOOL=ROOT/'Tools/Forging'
CODE=ROOT/'Source/FPSGAME/Building'
WORK=ROOT/'Work/ForgeTools-01a2cd38'
BLENDER=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
MODELS={'SWORD':['SM_ForgeBlank'+str(k)for k in range(3)],'TOOLS':['SM_ForgeHammer','SM_ForgeTongs']}

def need(x,detail):
    if not x:raise ValueError(detail)
def read(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def rel(p):return p.relative_to(ROOT).as_posix()
def save(p,d):
    with p.open('x',encoding='utf8')as f:json.dump(d,f,ensure_ascii=False,indent=2,allow_nan=False)
def authors(tag):
    if tag=='SWORD':return [TOOL/'author_forge.py']
    return [TOOL/f for f in ('author_forge.py','forge_arm_pose.py','forge_stroke.py','rebake_forge_motion.py')]+[DONOR/'Final/m4/vertical/A_M4_Vertical_idle.blend',DONOR/'Opening/0.8/aligned_fit.json',V7/'M4_original.json',V7/'Authored/M4.json']
def isolate(tag,batch):
    need(tag in MODELS and re.fullmatch('[A-Za-z0-9_-]{1,36}',batch),'tag or label')
    folder=WORK/(tag+'-'+batch)
    stage=folder/'isolated'
    need(stage.resolve()==stage and not folder.exists(),stage)
    stage.mkdir(parents=True)
    for src in authors(tag):
        target=stage/rel(src)
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,target)
        need(sha(src)==sha(target),target)
    if tag=='SWORD':
        # Only the geometry definitions and the three-stage hot blank block.
        # No arm solving, icon, impact or shared-data access in this branch.
        src=stage/rel(TOOL/'author_forge.py')
        text=src.read_text(encoding='utf8')
        geometry=text[text.index('bpy.ops.wm.read_factory_settings'):text.index('hammer=[]')]
        stages=text[text.index('for stage in range(3):'):text.index('# Shader-shaped circular guide')]
        src.write_text(text[:text.index('DATA=ROOT/')]+geometry+stages,encoding='utf8')
    else:
        shutil.copyfile(HERE/'V7.json',stage/'V7.json')
    (stage/rel(DATA)).mkdir(parents=True)
    temp=stage/'temp'
    temp.mkdir()
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1')
    for key in ('BLENDER_USER_CONFIG','BLENDER_USER_SCRIPTS','TMP','TEMP','TMPDIR'):
        env[key]=str(temp)
    args=[str(BLENDER),'-b','--factory-startup','--disable-autoexec','--offline-mode','-t','3','--python-exit-code','2','-P',str(stage/rel(TOOL/'author_forge.py'))]
    with (folder/'produce.log').open('xb')as log:
        subprocess.run(args,cwd=stage,check=True,env=env,stdout=log,stderr=subprocess.STDOUT)
    return folder,stage,env

def grip_bake(folder,stage,env):
    authored=stage/rel(DATA)/'forge-grip.json'
    solve=read(authored)
    # Only the approved hand calibration is supplied; timing comes from forge_stroke.py.
    correction=read(stage/'V7.json')
    require_keys=('hands','finger_rotations')
    need(set(correction)==set(require_keys),'calibration')
    solveReport={}
    need(set(correction['hands'])=={'r'}and len(correction['finger_rotations'])==6,'V7 overrides')
    for key in require_keys:
        need(set(correction[key])<=set(solve[key]),key)
        solveReport[key]=solve[key]
        solve[key]={**solve[key],**correction[key]}
    save(folder/'precalibration.json',solveReport)
    authored.write_text(json.dumps(solve,ensure_ascii=False,indent=2),encoding='utf8')
    xyz=stage/rel(TOOL/'rebake_forge_motion.py')
    with (folder/'finalize.log').open('xb')as log:
        subprocess.run([str(BLENDER),'-b','--factory-startup','--offline-mode','--disable-autoexec','-t','3','--python-exit-code','2','-P',str(xyz)],
                       cwd=stage,check=True,env=env,stdout=log,stderr=subprocess.STDOUT)
    return solve
def inspect_keys(folder,stage,env):
    out=folder/'motion'
    out.mkdir()
    for src,name in [(ART/'ForgeTools_V7_Grasp.blend','approved.blend'),(stage/rel(ART)/'ForgeTools_V7_Grasp.blend','baked.blend'),(HERE/'motion.py','motion.py')]:
        shutil.copyfile(src,out/name)
        need(sha(src)==sha(out/name),src)
    with (folder/'motion.log').open('xb')as log:
        subprocess.run([str(BLENDER),'-b','--factory-startup','--offline-mode','--disable-autoexec','-t','3','--python-exit-code','2','-P',str(out/'motion.py')],
                       cwd=out,check=True,env=env,stdout=log,stderr=subprocess.STDOUT)
    return read(out/'motion.json')

MATERIALS={'AgedSteel':'/Game/Props/CastingStation20260926/AnvilReferenceV3/Materials/M_AnvilReferenceSteel',
           'StruckFace':'/Game/Props/CastingStation20260926/AnvilReferenceV3/Materials/M_AnvilReferenceSteel',
           'AshHandle':'/Game/UnrealNormandy/MaterialInstances/MI_Wood_00A',
           'HotBlank':'/Game/Props/ForgeInteraction20260927/M_ForgeHotSteel'}
def package(s):return ROOT/'Content'/(s.removeprefix('/Game/').split('.')[0]+'.uasset')
def inspect_mesh(name,stage):
    ref=ART/(name+'.fbx')
    src=stage/rel(ref)
    package_file=LIVE/(name+'.uasset')
    models,mats,globals=fb.fbx(src)
    need(list(models)==[name] and globals['UnitScaleFactor']==[1.]and globals['UpAxis']==[2],src)
    result=fb.exact_reference(ref,models,mats,globals)
    need(result['exactArrays']==13,src)
    obj,node=models[name]
    settings=fb.props(node)
    need(settings['Lcl Scaling']==[100.,100.,100.] and
         np.allclose(settings['Lcl Rotation'],[0.,0.,180.],atol=1.e-5,rtol=0)and
         np.allclose(settings.get('Lcl Translation',[0]*3),0),settings)
    vert=fb.arr(obj,b'Vertices').reshape(-1,3)*[100,-100,100]
    ix=fb.arr(obj,b'PolygonVertexIndex')
    need(np.all((ix<0).reshape(-1,3)==[False,False,True]),'triangles')
    faces=np.where(ix<0,~ix,ix).reshape(-1,3)
    triangles=vert[faces]
    # Collapsed bevel faces at the central pivot are not kept as UE source triangles.
    cross=np.cross(triangles[:,1]-triangles[:,0],triangles[:,2]-triangles[:,0])
    collapsed=np.all(cross==0.,axis=1)
    need(int(collapsed.sum())==(32 if name=='SM_ForgeTongs'else 0),name)
    if collapsed.any():
        segments=triangles-np.roll(triangles,1,axis=1)
        need(np.all(np.any(np.all(segments[collapsed]==0.,axis=2),axis=1)),'coincident points')
    src_ue,layout,editor_sha=fb.source_payload(package_file)
    tri=src_ue['Triangles__VertexInstanceIndex']
    need(np.array_equal(src_ue['VertexInstances__VertexIndex'][tri],faces[~collapsed]),'oriented triangles')
    colors=fb.child(obj,b'LayerElementColor')
    wear=fb.arr(colors,b'Colors').reshape(-1,4)[fb.arr(colors,b'ColorIndex')].reshape(-1,3,4)[~collapsed]
    # These packages truncate to unsigned sRGB bytes (79 and 231), then linearize.
    srgb=np.floor(wear[:,:,:3]*255.)/255.
    linear=np.where(srgb<=.04045,srgb/12.92,((srgb+.055)/1.055)**2.4)
    expected=np.concatenate((linear,wear[:,:,3:4]),axis=2)
    uv=fb.expanded(obj,b'UV');uv[:,1]=1.-uv[:,1]
    n=(fb.expanded(obj,b'Normal')*[1.,-1.,1.]).reshape(-1,3,3)[~collapsed]
    target=src_ue['VertexInstances__Normal'][tri].astype(float)
    cosine=(target*n).sum(2)/(np.linalg.norm(target,axis=2)*np.linalg.norm(n,axis=2))
    error=dict(positionCm=float(np.max(abs(vert-src_ue['Vertices__Position']))),
               uv=float(np.max(abs(uv.reshape(-1,3,2)[~collapsed]-src_ue['VertexInstances__TextureCoordinate'][tri]))),
               normalDegrees=float(np.max(np.rad2deg(np.arccos(np.clip(cosine,-1.,1.))))),
               wearLinear=float(np.max(abs(expected-src_ue['VertexInstances__Color'][tri]))))
    need(error['positionCm']<3.e-6 and error['uv']<1.e-7 and error['normalDegrees']<.0001 and error['wearLinear']<1.e-6,error)
    slots=layout['names']['PolygonGroups__ImportedMaterialSlotName']
    need(mats==slots,slots)
    slot_ids=np.broadcast_to(fb.arr(fb.child(obj,b'LayerElementMaterial'),b'Materials'),(len(faces),))
    need(np.array_equal(slot_ids[~collapsed],src_ue['Triangles__PolygonGroupIndex']),'material by face')
    data=package_file.read_bytes()
    for slot in slots:
        need(MATERIALS[slot].encode() in data and package(MATERIALS[slot]).is_file(),slot)
    original,=set(re.findall(rb'"RelativeFilename"\s*:\s*"([^"]+)"[^}]*?"Timestamp"\s*:\s*"([0-9]+)"[^}]*?"FileMD5"\s*:\s*"([a-fA-F0-9]{32})"',data))
    path,stamp,md=[x.decode('utf8') for x in original]
    need((package_file.parent/path).resolve()==ref,ref)
    present=hashlib.md5(ref.read_bytes()).hexdigest()
    stamp=int(stamp)
    need(present!=md and ref.stat().st_mtime>stamp,ref)
    iso=lambda val:datetime.datetime.fromtimestamp(val).astimezone().isoformat(timespec='seconds')
    return dict(name=name,package=rel(package_file),packageSHA256=sha(package_file),editorGeometrySHA256=editor_sha,
                originalFilename=path,originalImportMD5=md,importTime=iso(stamp),currentMD5=present,currentTime=iso(ref.stat().st_mtime),
                currentFBX=rel(ref),currentSHA256=sha(ref),rebuiltFBX=rel(ref),rebuiltSHA256=sha(src),
                historicalBytesRecovered=False,importMD5MatchesCurrent=False,
                vertices=len(vert),fbxTriangles=len(faces),ueTriangles=len(tri),omittedZeroAreaFaces=np.flatnonzero(collapsed).tolist(),
                exactArrays=result['exactArrays'],orientedTrianglesExact=True,materialByFaceExact=True,editorSlots=slots,
                boundAssets={slot:MATERIALS[slot] for slot in slots},maxError=error,
                boundsCM=[vert.min(0).tolist(),vert.max(0).tolist()])

def inputs(tag):
    check=[DATA/'forge-blanks.json',DATA/'forge-grip.json',ART/'import-20260927-104229.json',
           ART/'provenance.json',CODE/'ForgeInteraction.cpp',CODE/'ForgingSystem.cpp',CODE/'ForgingSystem.h']
    for name in MODELS[tag]:check.extend([ART/(name+'.fbx'), LIVE/(name+'.uasset')])
    if tag=='SWORD':
        check.extend([DATA/'forging-recipes.json',CODE/'ForgeHeatPresentation.cpp',CODE/'ForgeQuenchPresentation.cpp',
                      package(MATERIALS['HotBlank'])])
        check.extend(DATA/v['mold']for v in read(DATA/'forging-recipes.json')['recipes'] if v.get('blank','sword')=='sword')
    else:
        check.extend([ART/'ForgeTools_V7_Grasp.blend',DATA/'forge-world-body.json',CODE/'ForgeArmsMeshComponent.cpp',
                     CODE/'GunAssemblyInteraction.cpp',CODE/'AlchemyWorldView.cpp',package(MATERIALS['AgedSteel']),package(MATERIALS['AshHandle']),
                     package(read(DATA/'forge-grip.json')['arms']),ROOT/'Docs/Characters/workstation-third-person-idle-20261029.md'])
    return sorted(set(check+authors(tag)))
def pin(tag):
    return dict(id='FG-'+tag+'-R01',authors=[rel(p)for p in authors(tag)],
                comparisons={rel(p):sha(p) for p in inputs(tag)})
def profile(result):
    data=read(DATA/'forge-blanks.json')['profiles']['sword']
    recipes=read(DATA/'forging-recipes.json')
    products=[s for s in recipes['recipes']if s.get('blank','sword')=='sword']
    need(len(data['stages'])==3 and len(products)==5 and data['points']==recipes['sword_blank']['points'],'sword selection')
    need(data['grip_cm']==[-24,0,.475] and data['quench_tip_cm']==[30,0,.475] and data['quench_heel_cm']==[-21,0,.475],'anchors')
    need(data['heat_span_cm']==[-19,25] and data['crown']==[.5,.5],'heat')
    for i,r in enumerate(data['stages']):
        mesh='SM_ForgeBlank'+str(i)
        need(package(r['mesh'])==LIVE/(mesh+'.uasset'),mesh)
        widths=[(-31,1.2),(-22,1.2),(-21,2.6),(-8,2.55),(16,2.35),(25,1.65),(30,.08)]
        sections=[[x,-w*(1+.12*(2-i)),w*(1+.12*(2-i)),.95,.38]for x,w in widths]
        need(np.allclose(sections,r['sections'],rtol=0,atol=1.e-8),mesh)
        low,high=result[mesh]['boundsCM']
        need(abs(low[0]+31.)<1.e-5 and abs(high[0]-30.)<1.e-5 and abs(low[2])<1.e-5,mesh)
    return dict(profile=data,products=[dict(id=s['id'],output=s['output'],mold=s['mold'],explicit='blank'in s)for s in products])
def grip(d,folder,stage,env,mesh):
    need(d==read(DATA/'forge-grip.json'),'unapproved pose change')
    raw=read(folder/'precalibration.json')
    discrep={}
    for n,b in raw['finger_rotations'].items():
        a=d['finger_rotations'][n]
        cos=abs(np.dot(a,b)/np.linalg.norm(a)/np.linalg.norm(b))
        # For unit quaternions the dot product gives the cosine of the half-angle.
        deg=float(2*np.rad2deg(np.arccos(np.clip(cos,-1.,1.))))
        need(deg<2.84,n)
        if a!=b:discrep[n]=deg
    need(len(d['finger_rotations'])==38 and set(discrep)==set(read(HERE/'V7.json')['finger_rotations']),'calibrated phalanges')
    delta=float(np.linalg.norm(np.subtract(raw['hands']['r']['p'],d['hands']['r']['p'])))
    need(delta<1.e-5 and raw['hands']['l']==d['hands']['l'],'wrist')
    need(d['grip_roll_deg']=={'r':150,'l':0}and d['hammer_contact_cm']==[6.8,0,21.]and d['contact_seconds']==.25 and d['stroke_seconds']==.73,'timing')
    need(mesh['SM_ForgeTongs']['boundsCM'][1][2]>25.4 and abs(mesh['SM_ForgeHammer']['boundsCM'][1][0]-6.8)<1.e-5,'tool extents')
    pose=inspect_keys(folder,stage,env)
    need(pose['publishedCurves']==pose['bakedCurves'],'source motion')
    return dict(hands=d['hands'],fingerCount=len(d['finger_rotations']),motionRevision=d['motion_revision'],
        stroke=d['stroke'],strokeSeconds=d['stroke_seconds'],contactSeconds=d['contact_seconds'],
        jawContactCm=25.4,impactCm=d['hammer_contact_cm'],rollDegrees=d['grip_roll_deg'],
        solverDeltaDegreesBeforeCalibration=discrep,rightWristDriftCm=delta,calibrationMatched=True,keys=pose,
        priorWorldBodyStatus='Archived third-person prop and motion, inactive. First person still uses the current forge grip.')
def consumers(tag):
    refs={'ForgeInteraction.cpp':['System->BlankProfiles()','SM_ForgeHammer','SM_ForgeTongs','ContactSeconds','StrokeSeconds','finger_rotations','forge-grip.json','FVector(0,0,25.4)','BlankProfile()->Grip'],
          'ForgingSystem.cpp':['forge-blanks.json','forging-recipes.json','heat_span_cm','quench_tip_cm','grip_cm'],
          'ForgingSystem.h':['Blank=TEXT("sword")']}
    if tag=='TOOLS':
        refs.update({'GunAssemblyInteraction.cpp':['forge-grip.json'],'AlchemyWorldView.cpp':['forge-grip.json']})
    else:refs.update({'ForgeHeatPresentation.cpp':['Profile->HeatCenter'],'ForgeQuenchPresentation.cpp':['QuenchTip','QuenchHeel']})
    out={}
    for path,terms in refs.items():
        file=CODE/path
        lines=file.read_text(encoding='utf-8-sig').splitlines()
        out[rel(file)]={s:[i for i,v in enumerate(lines,1)if s in v]for s in terms}
        need(all(out[rel(file)].values()),(path,out[rel(file)]))
    return out
def run(tag,phase,batch):
    need(ROOT==Path.cwd()and phase in ('trial','official')and tag in MODELS,'expected FPSGAME root, phase and label')
    pins=SUITE/tag/'inputs.json'
    need(pin(tag)==read(pins),'current source fingerprint differs from approved baseline')
    programs=[pins,HERE/'rebuild.py',LAYERS/'compare.py',READER/'blocks.py',READER/'mesh_layers.py']
    if tag=='SWORD':programs.append(SUITE/tag/'rebuild.py')
    else:programs.extend([HERE/'V7.json',HERE/'motion.py'])
    tools={rel(path):sha(path)for path in programs}
    folder,stage,env=isolate(tag,batch)
    if tag=='TOOLS':data=grip_bake(folder,stage,env)
    comparison={name:inspect_mesh(name,stage)for name in MODELS[tag]}
    delivery=read(ART/'import-20260927-104229.json')
    for name in MODELS[tag]:
        need(any(x.endswith('/'+name+'.'+name)for x in delivery['saved']),name)
    bindings=profile(comparison)if tag=='SWORD'else grip(data,folder,stage,env,comparison)
    need(pin(tag)==read(pins)and all(sha(ROOT/p)==h for p,h in tools.items()),'input changed during run')
    report=dict(id='FG-'+tag+'-R01',stage=phase,at=datetime.datetime.now().astimezone().isoformat(),passed=True,
        tools=tools,inputs=dict(files={f.resolve().as_posix():sha(f)for f in inputs(tag)}),comparison=comparison,
        bindings=bindings,consumers=consumers(tag),ueRun=False,gameplayTested=False,
        method='Independent staged authoring. Current FBX payload compared to editor MeshDescription and every authored FBX array. Original import and later file bytes kept distinct.')
    save(folder/'evidence.json',report)
    print('PASS',tag,phase,len(comparison),sum(x['exactArrays']for x in comparison.values()),folder)
if __name__=='__main__':run('TOOLS',*sys.argv[1:])
