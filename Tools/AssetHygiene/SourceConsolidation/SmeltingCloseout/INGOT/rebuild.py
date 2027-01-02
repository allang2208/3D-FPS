"""Offline reconstruction and receipt generation for SMT-INGOT-R01."""
from pathlib import Path
import datetime,hashlib,json,os,re,shutil,subprocess,sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
LIB = HERE.parents[1]
WEAPON = LIB/'WeaponCloseout'
RACK = LIB/'CampfireFoodCloseout/RACK'
ART = ROOT/'SourceAssets/CraftingMaterialTiers20261026'
ICON = Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Items/IngotIcons20261220')
CT = ROOT/'Content'
DATA = CT/'ColdSteelData'
TIER = CT/'Items'/ART.name
SMELT = CT/'Items/Smelting'
BLENDER = Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
WORK = ROOT/'Work/SmeltIngot-01a2cd38'
KEY = 'SMT-INGOT-R01'
STD = ('iron','copper','silver','gold')
ALL = STD+('platinum','steel')
sys.path[:0] = [str(HERE),str(RACK),str(WEAPON)]

def check(ok,msg):
    if not ok:
        raise ValueError(msg)

def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def load(p):
    return json.loads(p.read_bytes())

def save(p,data):
    with p.open('x',encoding='utf8') as f:
        json.dump(data,f,indent=2,ensure_ascii=False)

def inputs():
    files=[HERE/'producer.py',ROOT/'Tools/Smelting/build_ingot_blender.py',
           ART/'Blends/SM_Ingot_Platinum.blend',ART/'Blends/SM_Ingot_Steel.blend',
           ICON/'UnifiedIngotIcons_Master.blend']
    files.extend(ICON/'Icons'/(m+'Ingot.png') for m in ALL)
    check(all(p.is_file() and p.resolve()==p for p in files+[BLENDER]),'missing input or symbolic path')
    return dict(id=KEY,files={p.as_posix():sha(p) for p in files},blender=sha(BLENDER))

def toolset():
    files=[HERE/'producer.py',HERE/'rebuild.py',HERE/'inspect_ingots.py',HERE/'inputs.json',WEAPON/'blocks.py',
           WEAPON/'mesh_layers.py',RACK/'compare.py']
    return {p.relative_to(ROOT).as_posix():sha(p) for p in files}

def produce(spec,job):
    box=job/'isolated'
    for f in ('tmp','settings','Icons'):
        (box/f).mkdir(parents=True)
    for src,digest in spec['files'].items():
        p=Path(src)
        target=box/'Icons'/p.name if p.suffix=='.png' else box/p.name
        check(not target.exists(),target)
        shutil.copyfile(p,target)
        check(sha(target)==digest,target)
    cmd=[str(BLENDER),'-b','--factory-startup','-t','2','--offline-mode','--disable-autoexec',
          '--python-exit-code','13','--python',str(box/'producer.py')]
    env={k:v for k,v in os.environ.items() if not k.startswith(('BLENDER_', 'PYTHON'))}
    env.update(TEMP=str(box/'tmp'),TMP=str(box/'tmp'),BLENDER_USER_RESOURCES=str(box/'settings'),PYTHONDONTWRITEBYTECODE='1')
    with (job/'production.log').open('xb') as out:
        p=subprocess.run(cmd,cwd=box,stdout=out,stderr=subprocess.STDOUT,env=env,
                         creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    check(p.returncode==0,job/'production.log')
    return dict(command=cmd,output=load(box/'built.json'),logSHA256=sha(job/'production.log'))

def run(stage,batch):
    check(ROOT==Path.cwd() and stage in ('trial','official') and re.fullmatch(r'[a-zA-Z0-9_-]+',batch),batch)
    job=WORK/batch
    check(not job.exists() and job.resolve()==job,job)
    entry=HERE/'inputs.json'
    spec=inputs() if stage=='trial' else load(entry)
    check(spec==inputs(),'source changed')
    production=produce(spec,job)
    from inspect_ingots import inspect
    result=inspect(job/'isolated',production['output'])
    check(spec==inputs(),'source changed during production')
    if not entry.exists() and stage=='trial':
        save(entry,spec)
    check(load(entry)==spec,entry)
    # Preserve comparison-only material inputs outside the geometry producer.
    extra=[TIER/'M_MetalTier.uasset']
    for channel in ('Base_Color','Normal'):
        extra.append(CT/'Items/EnhancementMaterials/enhancement_stone'/('T_enhancement_stone_0_'+channel+'.uasset'))
    refs={p.resolve().as_posix():sha(p) for p in extra}
    for p in extra:
        check(sha(p)==result['packages']['/Game/'+p.relative_to(CT).with_suffix('').as_posix()],p)
    evidence_inputs={**spec,'files':{**spec['files'],**refs},'comparisonOnly':list(refs)}
    save(job/'evidence.json',dict(id=KEY,stage=stage,passed=True,at=datetime.datetime.now().astimezone().isoformat(),
          entry=entry.as_posix(),inputs=evidence_inputs,tools=toolset(),production=production,comparison=result,ueRun=False,iconsRendered=False))
    print(job/'evidence.json')

if __name__=='__main__':
    run(*sys.argv[1:])
