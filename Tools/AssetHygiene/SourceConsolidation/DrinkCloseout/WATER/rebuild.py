"""Run from FPSGAME with Python 3.11, NumPy and Blender 5.1.2, never through UE."""
from pathlib import Path
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
WORK=ROOT/'Work/DrinkFab-01a2cd38'
BLENDER=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')

def require(flag, detail):
    if not flag:raise RuntimeError(str(detail))

def load(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def save(path,data):
    with path.open('x',encoding='utf-8') as f:
        json.dump(data,f,ensure_ascii=False,indent=2)

def run(key,mode,batch):
    require(ROOT==Path.cwd() and key in ('SODA','WATER') and mode in ('trial','official'),(ROOT,key,mode))
    require(re.fullmatch('[a-zA-Z0-9_-]{1,48}',batch),batch)
    if key == 'WATER':
        # Both legacy verbs are offline builds. Never reimport the old single-level mesh.
        tool = HERE.parent.parent / 'WaterRetopo' / 'rebuild.py'
        job = WORK / ('WATER-' + batch)
        require(job.resolve() == job and not job.exists(), job)
        subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8', tool, BLENDER, job], cwd=ROOT, check=True)
        return load(job / 'Rebuilt.json')
    label='IT-DRINK-'+key+'-R01'
    spec=HERE.parent/key/'inputs.json'
    can=key=='SODA'
    source=ROOT/'SourceAssets'/('SodaCan20261003' if can else 'MineralWater20261003')
    master=['SodaCan_Authored.blend','SodaCan_InventoryIcon.blend'] if can else ['MineralWater_Authored.blend']
    files=[source/name for name in master]+[HERE/'export_blender.py']
    if not can:
        files.append(source/'Textures/T_MineralWater_Label.png')
    definition=dict(id=label,files={f.relative_to(ROOT).as_posix():sha(f) for f in files},blender=sha(BLENDER))
    if mode=='official':
        approved=load(spec)
        require(approved==definition,'Formal inputs changed')
        files=[ROOT/name for name in approved['files']]
    job=WORK/(key+'-'+batch)
    require(job.resolve()==job and not job.exists(),job)
    box=job/'isolated'
    for sub in ['Export','Textures','profile','tmp']:
        (box/sub).mkdir(parents=True)
    for p in files:
        require(p.resolve()==p, p)
        dest=(box/'Textures' if p.suffix=='.png' else box)/p.name
        with dest.open('xb') as output:
            output.write(p.read_bytes())
        require(sha(dest)==definition['files'][p.relative_to(ROOT).as_posix()],dest)
    cmd=[str(BLENDER),'-b','-t','2','--factory-startup','--offline-mode','--disable-autoexec',
         '--python-exit-code','17','--python',str(box/'export_blender.py'),'--',key]
    with (job/'producer.log').open('xb') as log:
        result=subprocess.run(cmd,cwd=box,stdout=log,stderr=subprocess.STDOUT,
             env={**os.environ,'TMP':str(box/'tmp'),'TEMP':str(box/'tmp'),'BLENDER_USER_RESOURCES':str(box/'profile'),
                  'HOME':str(box/'profile'),'USERPROFILE':str(box/'profile'),
                  'PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'2','OPENBLAS_NUM_THREADS':'1'},
             creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    require(result.returncode==0,job/'producer.log')
    return record(job,key,mode,source,files,definition,spec,cmd)

def record(job,key,mode,source,files,definition,spec,cmd):
    from compare_fbx import validate
    payload=validate(source, job/'isolated',BLENDER,key)
    for p in files:
        require(sha(p)==definition['files'][p.relative_to(ROOT).as_posix()],p)
    if mode=='trial' and not spec.exists():
        save(spec,definition)
    require(load(spec)==definition,spec)
    doc=dict(id=definition['id'],stage=mode,passed=True,at=datetime.datetime.now().astimezone().isoformat(),
             inputs=definition,entry=spec.as_posix(),entrySHA256=sha(spec),command=cmd,exitCode=0,
             producer=load(job/'isolated/generated.json'),report=payload,runtimeTested=False)
    save(job/'evidence.json',doc)
    print(job/'evidence.json',flush=True)

if __name__=='__main__':
    run('WATER',*sys.argv[1:])
