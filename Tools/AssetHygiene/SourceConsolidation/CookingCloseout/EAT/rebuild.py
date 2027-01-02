"""Rebuild the serving spoon, paired 1P poses and native 3P animation in an empty work area."""
from pathlib import Path
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
WORK=ROOT/'Work/CookEat-01a2cd38'
TOOL=ROOT/'Tools/CookingWorkbench'
SPOON=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish')
BLENDER=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
OUT=Path('SourceAssets/ThirdPersonBowlSpoon20261209')
MOTION=Path('Content/ColdSteelData/potion_use_motion.json')
FILES=[
    Path('SourceAssets/ModularOutfit20260925/BarePalmV7/M4_original.json'),
    OUT/'barearms_skin_hull.json',
    Path('SourceAssets/ThirdPersonWizardDrink20261010/authored.json'),
    Path('SourceAssets/ThirdPersonWizardDrink20261010/inputs.json')]
SCRIPTS=['author_eating_spoon.py','author_aaa_seasonings_and_dish.py','author_egg_and_tomato_eggs.py',
         'author_heightmap_dishes.py','render_1p_bowl_spoon_qa.py','fit_bowl_spoon_hands.py','author_bowl_spoon_eat_3p.py']
KEY='CK-EAT-R01'
ENTRY=HERE/'inputs.json'

def check(ok, detail):
    if not ok:
        raise RuntimeError(str(detail))

def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def load(p):
    return json.loads(p.read_bytes())

def save(p,d):
    with p.open('x',encoding='utf8') as f:
        json.dump(d,f,ensure_ascii=False,indent=2)

def sources():
    # Never use the two accepted motion profiles as generation inputs.
    conf=load(ROOT/MOTION)
    paths=[ROOT/r for r in FILES]+[TOOL/n for n in SCRIPTS]+[HERE/'worker.py']
    return dict(id=KEY,blender=sha(BLENDER),files={p.relative_to(ROOT).as_posix():sha(p)for p in paths},
                camera={k:conf[k]for k in ['shoulder','elbow_pole']})

def relocate(job,s):
    s=s.replace('D:/FPS3D/FPSGAME',job.as_posix())
    s=s.replace(SPOON.as_posix(),(job/'Prop').as_posix())
    s=s.replace('F:/FPSGAMEData/ArtReviews/CookingWorkbench20261207',(job/'NoRender').as_posix())
    return s

def stage_sources(job,spec):
    (job/'settings').mkdir()
    (job/'tmp').mkdir()
    for p in FILES:
        dst=job/p
        dst.parent.mkdir(parents=True,exist_ok=True)
        source=ROOT/p
        check(source.resolve()==source,source)
        shutil.copyfile(source,dst)
        check(sha(dst)==spec['files'][p.as_posix()],p)
    shutil.copyfile(HERE/'worker.py',job/'worker.py')
    (job/MOTION).parent.mkdir(parents=True)
    save(job/MOTION,spec['camera'])
    folder=job/'Tools/CookingWorkbench'
    folder.mkdir(parents=True)
    for name in SCRIPTS:
        text=relocate(job,(TOOL/name).read_text(encoding='utf-8-sig'))
        if name=='author_eating_spoon.py':
            text=text[:text.index('    # 2. Render 4-panel')]+text[text.index('if __name__ == "__main__":'):]
        elif name=='fit_bowl_spoon_hands.py':
            text=text[:text.index('    ev = qa.MotionEval(motion_root, "bowl_spoon_meal")')]+text[text.index('    motion_path.write_text('):]
        elif name=='author_heightmap_dishes.py':
            text=text[:text.index('def compose_qa_sheet()')]
        elif name=='render_1p_bowl_spoon_qa.py':
            text=text[:text.index('def ue_to_bl_pos(')]
        check('F:/FPSGAMEData' not in text and 'C:/Users/' not in text,name)
        (folder/name).write_text(text,encoding='utf8')
    return {p.name:sha(p)for p in folder.glob('*.py')}

def invoke(job,mode):
    cmd=([str(BLENDER),'-b','--factory-startup','-t','2','--offline-mode','--disable-autoexec',
          '--python-exit-code','9','--python',str(job/'worker.py'),'--',mode] if mode=='mesh'
         else [sys.executable,'-B','-I','-u','-X','utf8',str(job/'worker.py'),mode])
    env={**os.environ,'TEMP':str(job/'tmp'),'TMP':str(job/'tmp'),'BLENDER_USER_RESOURCES':str(job/'settings'),
         'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1'}
    with (job/(mode+'.log')).open('xb')as f:
        proc=subprocess.run(cmd,cwd=job,check=False,env=env,stdout=f,stderr=subprocess.STDOUT,
                            creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    print(mode,proc.returncode,flush=True)
    check(proc.returncode==0,job/(mode+'.log'))
    trace=load(job/(mode+'-trace.json'))
    check(not trace['blocked'],trace)
    return dict(command=cmd,trace=trace,exit=proc.returncode)

def run(stage,batch):
    check(ROOT==Path.cwd() and stage in ('trial','official') and re.fullmatch('[a-zA-Z0-9_-]{1,52}',batch),batch)
    job=WORK/batch
    check(job.resolve()==job and not job.exists(),job)
    spec=load(ENTRY) if stage=='official' or ENTRY.exists() else sources()
    check(spec==sources(),'Inputs changed')
    job.mkdir(parents=True)
    programs=stage_sources(job,spec)
    steps={key:invoke(job,key) for key in ('fit','animation','textures','mesh')}
    save(job/'run.json',dict(id=KEY,stage=stage,programs=programs,inputs=spec,steps=steps,
                             at=datetime.datetime.now().astimezone().isoformat()))
    judge(job)

def judge(job):
    check(job.resolve()==job and job.parent==WORK and not (job/'evidence.json').exists(),job)
    runlog=load(job/'run.json')
    spec=runlog['inputs']
    stage=runlog['stage']
    check(runlog['id']==KEY and stage in ('trial','official'),job)
    check(set(runlog['steps'])=={'fit','animation','textures','mesh'},'incomplete stages')
    for step,res in runlog['steps'].items():
        check(res['exit']==0 and not res['trace']['blocked'] and res['trace']==load(job/(step+'-trace.json')),step)
    check(all(sha(job/'Tools/CookingWorkbench'/name)==h for name,h in runlog['programs'].items()),'staged program changed')
    check(sha(job/'worker.py')==sha(HERE/'worker.py'),'worker changed')
    sys.path.insert(0,str(HERE))
    from compare import record
    check(spec==sources(),'Source changed during build')
    proof=record(job)
    if stage=='trial' and not ENTRY.exists():
        save(ENTRY,spec)
    check(spec==load(ENTRY),'Entry changed')
    save(job/'evidence.json',dict(**runlog,**proof,passed=True,
        tools={p.name:sha(p)for p in HERE.iterdir()if p.is_file()and p.suffix in ('.py','.json')}))
    print(job/'evidence.json',flush=True)

if __name__=='__main__':
    run(*sys.argv[1:])
