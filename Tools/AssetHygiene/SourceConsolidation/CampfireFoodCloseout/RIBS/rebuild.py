"""One food family per fresh job, no editor, source writes, previous output or archived material."""
from pathlib import Path
import os, sys, datetime, subprocess, hashlib, shutil, json, re
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
LIB=HERE.parent
ROOT=HERE.parents[4]
WORK=ROOT/'Work/RoastPairs-01a2cd38'
BLENDER=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
PROJECTS={'RIBS':('LambRibs','wktqbjzs'),'LAMB':('LargeLamb','wktpfaks'),'SAUSAGE':('Sausage','wjojcfp')}

def require(ok,detail):
    if not ok:raise RuntimeError(str(detail))

def load(path):return json.loads(path.read_bytes())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def save(path,value):
    with path.open('x',encoding='utf8')as f:json.dump(value,f,ensure_ascii=False,indent=2)
def inputs(tag):
    base,original=PROJECTS[tag]
    source=ROOT/'SourceAssets'/(base+'20261014')
    channels=dict(Raw={k:'T_Raw'+base+'_'+('NormalGL' if k=='Normal' else k)+'.png'for k in ['BaseColor','Roughness','Normal']},
                  Roasted={k:original+'_4K_'+k+'.jpg'for k in ['BaseColor','Roughness','Normal','AO','Specular']})
    original_files=[source/(stage+base+'_Editable.blend')for stage in channels]
    original_files+=[source/n for n in channels['Raw'].values()]
    original_files+=[LIB/tag/'Inputs'/channels['Roasted']['AO'], LIB/tag/'Inputs/normal_delta.json', HERE/'worker.py']
    for p in original_files:require(p.resolve()==p and p.is_file(),p)
    if tag=='LAMB':
        proof=load(source/'raw-bone-fix-saved.json')
        require(proof['complete'] and {x['source_sha256']for x in proof['saved']}==
                {sha(source/n)for n in channels['Raw'].values()},'Final bone mask not present')
    return dict(id='CF-'+tag+'-R01',base=base,blender=sha(BLENDER),channels=channels,
                files={p.relative_to(ROOT).as_posix():sha(p) for p in original_files})

def run(tag,stage,batch):
    require(ROOT==Path.cwd() and tag in PROJECTS and stage in ('trial','official'),(tag,stage))
    require(re.fullmatch('[a-zA-Z0-9_-]{1,50}',batch),batch)
    job=WORK/(tag+'-'+batch)
    require(job.resolve()==job and not job.exists(),job)
    entry=LIB/tag/'inputs.json'
    spec=inputs(tag)
    if stage=='official' or entry.exists():
        require(load(entry)==spec,'Revisions require separate inputs')
    staging=job/'input'
    out=job/'product'
    for q in (staging,out,job/'tmp',job/'settings'):
        q.mkdir(parents=True)
    for ref,digest in spec['files'].items():
        p=ROOT/ref
        with p.open('rb') as src,(staging/p.name).open('xb')as dest:shutil.copyfileobj(src,dest)
        require(sha(staging/p.name)==digest,ref)
    save(staging/'entry.json',spec)
    cmd=[str(BLENDER),'-b','--factory-startup','--disable-autoexec','--offline-mode','-t','1','--python-exit-code','11','--python',str(staging/'worker.py')]
    with (job/'build.log').open('xb')as log:
        result=subprocess.run(cmd,env={**os.environ,'TMP':str(job/'tmp'),'TEMP':str(job/'tmp'),
              'BLENDER_USER_RESOURCES':str(job/'settings'),'PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'1'},
              cwd=job, creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS,stdout=log,stderr=subprocess.STDOUT)
    require(result.returncode==0,job/'build.log')
    sys.path.insert(0,str(HERE))
    from compare import validate
    report=validate(tag,out)
    require(spec==inputs(tag),'Input changed during build')
    if not entry.exists()and stage=='trial':save(entry,spec)
    require(load(entry)==spec,entry)
    tool_paths=[HERE/n for n in ['worker.py','rebuild.py','compare.py','preserve.py']]+[entry,LIB/tag/'ao-source.json',LIB/tag/'rebuild.py',LIB/tag/'Inputs/normal_delta.json',LIB/tag/'Inputs'/spec['channels']['Roasted']['AO']]
    tool_paths+=[LIB.parent/'WeaponCloseout'/n for n in ['blocks.py','mesh_layers.py']]
    save(job/'evidence.json',dict(id=spec['id'],stage=stage,passed=True,at=datetime.datetime.now().astimezone().isoformat(),inputs=spec,
        tools={p.relative_to(ROOT).as_posix():sha(p)for p in tool_paths},output=load(out/'reimport.json'),report=report,command=cmd,
        recoveredOriginalFBX=False,ueRun=False,iconRender=False))
    print('Complete',job/'evidence.json',flush=True)
if __name__=='__main__':run('RIBS',*sys.argv[1:])
