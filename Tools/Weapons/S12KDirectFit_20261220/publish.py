"""Called by publish.ps1 with the project's shared batch lock. Only own 11 static meshes."""
from pathlib import Path
import json,hashlib,shutil,os,sys,uuid,datetime
base=Path(__file__).resolve().parent
proj=base.parents[2]
batch=Path('F:/FPSGAMEData/ArtProduction')/base.name/'Game_R3'
def read(p):return json.loads(p.read_text('utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def record(p,meta):
    q=p.with_suffix('.'+uuid.uuid4().hex+'.tmp')
    q.write_text(json.dumps(meta,indent=2,ensure_ascii=False),'utf8')
    os.replace(q,p)
def now():return datetime.datetime.now().astimezone().isoformat()
if sys.argv[1:] not in ([],['--restore']):raise ValueError('Invalid mode')
restore=bool(sys.argv[1:])
content=(proj/'Content').resolve()
if content!=Path('F:/FPSGAMEData/Content') or proj!=Path('D:/FPS3D/FPSGAME'):raise RuntimeError('Unknown project mount')
paths={}
for side in ['1','2']:
    for kind,style in [('RL','RL01_R4'),('BL','BL01_R3'),('FL','FL01_R3')]:
        paths[kind+side]=f'Weapons/TacticalDevices20260913/{style}/Meshes/SM_{kind}01_SAIGA12K_{side}.uasset'
paths['angled']='Weapons/ResonanceGrip20260913/FourFingerR2/SM_R2_saiga12k_0_angled.uasset'
for k in ('vertical','prism','canted','tactical_vertical'):
    paths[k]=f'Weapons/Saiga12K/Detail20261018/Attachments/SM_Saiga12K_{k}.uasset'
seed=read(batch/'seed.json')
jobs=read(batch/'jobs.json')
review=batch.parents[1]/'S12KTacticalReview_20261220'/'Inputs'
manifest=read(review/'input_hashes.json')
if not restore:
    for path in ['Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny']:
        if sha(content/(path+'.uasset'))!=manifest[path]:raise RuntimeError('Receiver changed')
    trim=jobs['trim'][6:]+'.uasset'
    if sha(content/trim)!=seed[trim]:raise RuntimeError('New trim material revision')
    log=proj/'Work'/base.name/'repair.log'
    if 'LogInit: Display: Success - 0 error(s)' not in log.read_text('utf8',errors='ignore'):
        raise RuntimeError('Wait for completed UE authoring host')
    shutil.copy2(log,batch/'Release/build.log')
    recipes=batch/'Release/Recipe'
    recipes.mkdir(parents=True,exist_ok=True)
    for code in base.iterdir():
        if code.is_file() and code.suffix in {'.py','.ps1','.md'}:shutil.copy2(code,recipes/code.name)
    mats=Path('F:/FPSGAMEData/ArtProduction/QBZ191TacticalSeat_20261219/Contact_R1/Source/Textures')
    record(batch/'Release/inputs.json',dict(review=str(review),material=jobs['trim'],textures=str(mats),surface_sha256=seed[trim]))
files={};staged=[];queue=[]
for k,path in paths.items():
    receipt=read(batch/'Release'/(k+'.json'))
    if jobs[k]!=receipt['package'] or path!=jobs[k][6:]+'.uasset' or receipt['lods']!=4:
        raise RuntimeError('Wrong destination or LOD set '+k)
    if k[:2] in ('RL','BL','FL') and set(receipt['sockets'])!={'Emitter','AimGuide'}:
        raise RuntimeError('Optical sockets missing '+k)
    old=batch/'Before/Content'/path
    new=batch/'Stage/Content'/path
    target=content/path
    if any(p.resolve()!=p for p in (target,old,new)):raise RuntimeError('Unexpected package link '+path)
    a,b=seed[path],receipt['sha256']
    if sha(old)!=a or sha(new)!=b or a==b or a!=manifest[path[:-7]]:raise RuntimeError('Revision mismatch '+k)
    start,end,src=(b,a,old) if restore else (a,b,new)
    existing=sha(target)
    if existing not in (start,end):raise RuntimeError('Concurrent edit '+path)
    files[path]=dict(key=k,before=a,after=b,lods=receipt['lods'],source_triangles=receipt['source_triangles'],
                     geometry_triangles=receipt['source_triangles']-receipt['removed']+receipt['new_triangles'],sockets=receipt['sockets'])
    if existing==start:queue.append((target,start,end,src))
doc=dict(batch=base.name,stamp=now(),restore=restore,files=files,gameplay_tested=False,
    before=str(batch/'Before/Content'),after=str(batch/'Stage/Content'),destination=str(content))
record(batch/'Release/plan.json',doc)
done=[]
try:
    for target,start,end,src in queue:
        tmp=target.with_suffix('.s12k-'+uuid.uuid4().hex+'.tmp')
        shutil.copy2(src,tmp)
        if sha(tmp)!=end:raise RuntimeError('Incomplete transfer '+str(src))
        staged.append((tmp,target,start,end))
    for tmp,target,start,end in staged:
        if sha(target)!=start:raise RuntimeError('Concurrent modification '+target.name)
        os.replace(tmp,target)
        done.append((target,start,end))
        if sha(target)!=end:raise RuntimeError('Incomplete replacement '+target.name)
except Exception:
    for target,start,end in reversed(done):
        if sha(target)!=end:continue
        source=batch/('Stage' if restore else 'Before')/'Content'/target.relative_to(content)
        tmp=target.with_suffix('.rollback-'+uuid.uuid4().hex+'.tmp')
        shutil.copy2(source,tmp)
        if sha(tmp)==start and sha(target)==end:os.replace(tmp,target)
    raise
doc['completed']=now()
record(batch/('restored.json' if restore else 'published.json'),doc)
print('S12K', 'RESTORED' if restore else 'PUBLISHED',len(files),'packages',len(done),'updated',doc['completed'])
