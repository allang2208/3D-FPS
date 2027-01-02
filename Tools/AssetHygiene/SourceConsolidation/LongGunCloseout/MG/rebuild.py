"""Run from the project: python -I -B rebuild.py MG01 new-job [--blender ...].
All author output goes to a new per-run workspace. No UE, publishing, or deletion.
"""
from pathlib import Path
import os,sys,hashlib,json,subprocess,shutil,argparse,re
import numpy as np

HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[4]
DATA=Path(os.getenv('FPSGAME_DATA_ROOT','F:/FPSGAMEData')).resolve()
WORK=PROJECT/'Work/LongGunCloseout-20270101/MG'
WEAPONS='FData/ArtProduction/SourceAssets/Weapons/'
SOURCE='Source/FPSGAME/Weapons/'
TOOL=HERE.relative_to(PROJECT).as_posix()+'/'
M249='SourceAssets/M249Orpind20261107/Repair12/'
RAIL=WEAPONS+'M249TacticalSeat_20261227/Game_R1/'
RAIL_PY='Tools/Weapons/M249TacticalSeat_20261227/Game_R1/rail.py'
PKM=WEAPONS+'PKM_MW19_GMod_20261220/'
PKMT='Tools/PKM_MW19_Game_20261220/'
R9='ReloadClean_R9_20261229/'
IR='InspectReturn_R1_20261229/'
QJB=WEAPONS+'LMG201_MW19_GMod_20261222/'
DRUM=WEAPONS+'M4A1_MW19_20261217/Game_R6/DrumV2_MW19/'
P13='SourceAssets/ProductionMasters_20261228/SourceRetirement13/LMG.json'
SHARED='UnifiedBipod201Assets.h RearGripStandardSRGI1.cpp LMGBoxReloadTiming.h TacticalDeviceComponent.cpp RailLockAssets.h OwnedMachineGunPreload.cpp LMGStabilityGrip.h EOTech552Assets.h LPVO1to6XAssets.h ThermalScopeAssets.h SecondaryShield.h'
EXTRA={
'MG01':'M249Attachments.h M249WeaponAssets.h M249MW19Assets.h M249SideMagazine.h M249OpticVisual.cpp M249TacticalSeat.cpp M249OpticAssets.h',
'MG02':'PKMAttachments.h PKMLowpolyWeaponAssets.h PKMMW19Assets.h PKMReloadTiming.h RedLaserAssets.h RedLaserSeats.inl',
'MG03':'LMG201Attachments.h LMG201WeaponAssets.h LMG201MW19Assets.h RailLockOffsets.inl'}
def files(base,names):return [base+x for x in names.split()]
def sources(g):
    if g=='MG01':
        return ([TOOL+'geometry.py',RAIL_PY,RAIL+'seat.json',M249+'author_optics.py',M249+'current_assets.json',
                 'SourceAssets/M24CommonOptics20261028/interfaces.json']+
                [WEAPONS+'SecondaryShield_20261227/Model_R2/Textures/T_SD01_Seat_'+x+'_4K.png' for x in ('BaseColor','ORM','NormalGL')],
                [M249+'optic_recipe.json',SOURCE+'M249OpticCoordinates.h',RAIL+'rail.json']+
                [RAIL+'SM_M249_R3_RightRail_LOD'+str(i)+'.fbx' for i in range(4)])
    if g=='MG02':
        return ([TOOL+'pkm_motion.py']+files(PKMT+R9,'source_rig.py transfer.py')+
                files(PKMT+IR,'capture.py native_take.py author.py')+
                files(PKM+'ReloadStudy_R1_20261228/Inputs/','rig.json rest_live.npy ref/source.json ref/native/anim_48.npz ref/native/anim_49.npz')+
                files(PKM+IR,'Inputs/idle.bin Inputs/inspect.bin Reference/source.json Reference/native/anim_55.npz'),
                files(PKM+R9,'reload_local.npz reload_empty_local.npz')+[PKM+IR+'Inputs/return.bin'])
    return ([TOOL+'geometry.py','Tools/LMG201_MW19_Game_20261222/export_lmg201_drum_v2.py',DRUM+'DrumV2_MW19_Master.blend']+
            [DRUM+'Textures4K/T_DrumV2_'+prefix+'_'+role+'.png' for prefix in ('Set01_Polymer','Set02_SteelAmmo') for role in ('BC','N_GL','ORM')],
            [QJB+'Game_R1/SM_LMG201_LargeDrum_V2.fbx'])
def path(s):
    if '..' in Path(s).parts or Path(s).is_absolute():raise ValueError(s)
    return DATA/s[6:] if s.startswith('FData/') else PROJECT/s
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def put(p,x):
    with p.open('x',encoding='utf-8') as f:json.dump(x,f,ensure_ascii=False,indent=2)
def require(v,n):
    if not v:raise ValueError(n)
def build(g,label,blender,register):
    require(re.fullmatch(r'[a-zA-Z0-9_-]{1,40}',label),label)
    job=WORK/g/label
    require(job.resolve()==job,job)
    job.mkdir(parents=True,exist_ok=False)
    stage=job/'stage'
    stage.mkdir()
    use,ref=sources(g)
    bindings=files(SOURCE,SHARED+' '+EXTRA[g])
    if g!='MG01':bindings.append(P13)
    if g=='MG03':bindings+=['SourceAssets/PKMLowpoly20260922/ArmHinge55/'+x for x in ('inputs.json','delivery.json','retired_restore.json')]
    use+=bindings
    recipe=[TOOL+'rebuild.py',TOOL+'mounts.py']
    pins={s:sha(path(s)) for s in use+ref+recipe}
    edition=HERE/(g+'.json')
    if edition.exists():
        require(read(edition)['sha256']==pins,'Inputs have changed. Resolve the edition first.')
    for s in use+[TOOL+'mounts.py']:
        p=stage/s
        p.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(path(s),p)
        require(sha(p)==pins[s],s)
    env=dict(os.environ,TEMP=str(job),TMP=str(job),PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',
             OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',BLENDER_USER_RESOURCES=str(job/'preferences'))
    def execute(name,args):
        with (job/(name+'.log')).open('xb') as out:
            sub=subprocess.run(list(map(str,args)),cwd=stage,env=env,stdout=out,stderr=subprocess.STDOUT,
                 creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        if sub.returncode:
            print((job/(name+'.log')).read_text(encoding='utf-8',errors='replace')[-1600:])
            raise ValueError(name)
    py=[sys.executable,'-B','-I','-X','utf8']
    bl=[blender,'-b','-t','2','--factory-startup','--disable-autoexec','--offline-mode','--python-exit-code','4','-P']
    geo=bl+[stage/TOOL/'geometry.py','--']
    if g=='MG01':
        execute('rail',bl+[stage/RAIL_PY,'--',stage/RAIL])
        execute('optics',py+[stage/M249/'author_optics.py'])
    elif g=='MG02':execute('motion',py+[stage/TOOL/'pkm_motion.py'])
    else:execute('drum',geo+['drum'])
    execute('mounts',py+[stage/TOOL/'mounts.py',g])
    # The approved references become available only after authoring has stopped.
    reference=job/'reference'
    reference.mkdir()
    for s in ref:
        p=reference/Path(s).name
        shutil.copyfile(path(s),p)
        require(sha(p)==pins[s],s)
    result={'gun':g,'fit':read(stage/'mounts.json')}
    if g=='MG02':
        for role in ('reload','reload_empty'):
            name=role+'_local.npz'
            with np.load(stage/PKM/R9/name) as a,np.load(reference/name) as b:
                require(set(a.files)==set(b.files) and all(a[x].dtype==b[x].dtype and a[x].tobytes()==b[x].tobytes() for x in a.files),name)
                result[role]={'shape':list(a['keys'].shape),'arrays':a.files,'match':'raw values identical'}
        require(sha(stage/'return.bin')==sha(reference/'return.bin'),'inspection')
        result['inspection']=read(stage/'motion.json')
        result['inspection']['sha256']=sha(stage/'return.bin')
    else:
        execute('compare',geo+['compare'])
        result['fbx_arrays']={n:dict(count=len(v['arrays']),max_abs=max(z['max_abs'] for z in v['arrays'].values()),
            nonzero={k:z['max_abs'] for k,z in v['arrays'].items() if z['max_abs']}) for n,v in read(job/'fbx.json').items()}
        if g=='MG01':
            require(read(stage/RAIL/'rail.json')==read(reference/'rail.json'),'rail stations')
            require(read(stage/M249/'optic_recipe.json')==read(reference/'optic_recipe.json'),'optic recipe')
            x='M249OpticCoordinates.h'
            current=(reference/x).read_text(encoding='utf-8-sig')
            built=(stage/SOURCE/x).read_text(encoding='utf-8-sig')
            require(current==built,'optic header')
            result['rail']=read(stage/RAIL/'rail.json')
            result['optic_mounts']=built.count('if(Key==')
        else:
            result['drum']=read(stage/'drum.json')
            result['drum'].pop('fbx')
            result['drum']['material_sources']=read(stage/'materials.json')
    for s,value in pins.items():require(sha(path(s))==value,s)
    doc=dict(id=g,inputs=list(pins),retire=[],author=use,reference_only=ref,sha256=pins,
             command='python -I -B '+TOOL+'rebuild.py '+g+' NEW_JOB',result=result,
             scope='Offline author inputs only, no UE changes or visual acceptance.')
    if edition.exists():
        expected=read(edition)['result']
        # Threaded Blender tangent accumulation is not bit-stable. Every invocation
        # compares it directly to the approved FBX within the strict tolerance.
        require({k:v for k,v in expected.items() if k!='fbx_arrays'}==
                {k:v for k,v in result.items() if k!='fbx_arrays'},'Edition drift')
    put(job/'result.json',doc)
    if register:put(HERE/(g+'.json'),doc)
    print(g,job/'result.json',flush=True)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('gun',choices=EXTRA)
    ap.add_argument('label')
    ap.add_argument('--blender',type=Path,default=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe'))
    ap.add_argument('--register',action='store_true')
    ns=ap.parse_args()
    build(ns.gun,ns.label,ns.blender,ns.register)
