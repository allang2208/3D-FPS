"""Offline builder. Use a fresh batch name and run in FPSGAME."""
from pathlib import Path
import re
import sys
import hashlib
import datetime
import os
import subprocess
import json
import shutil

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
BLENDER=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
WORK=ROOT/'Work/CookDish-01a2cd38'
ART=Path('F:/FPSGAMEData/ArtProduction')
SRC=ART/'SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish'
EXTRA=ART/'SourceAssets/CookingWorkbench'
TOOL=ROOT/'Tools/CookingWorkbench'
STEMS=('aaa_seasonings_and_dish','egg_and_tomato_eggs','heightmap_dishes','claypot_and_soup')
VAR={'FOOD':('flour_sack','FlourSack20261209'),'DISH':('crystal_dumplings','CrystalDumplings20261209')}
MESHES={
 'FOOD':'Seasoning_Salt Seasoning_Sugar Seasoning_Vinegar Seasoning_Oil CookingPiece_Meat CookingPiece_Tomato CookingPiece_Egg CookingPiece_Veggie Ingredient_Egg Ingredient_Flour',
 'DISH':'CookingPlate Dish_TomatoScrambledEggs Dish_TomatoStirFryPork Dish_VegetableMeatSoup CookingPiece_Dumpling Dish_CrystalDumplings',
}

def require(cond,details):
    if not cond:
        raise RuntimeError(str(details))

def sha(p):
    with p.open('rb') as file:
        return hashlib.file_digest(file,'sha256').hexdigest()

def write(p,x):
    with p.open('x',encoding='utf8') as f:
        json.dump(x,f,ensure_ascii=False,indent=2)

def read(p):
    return json.loads(p.read_bytes())

def registers(group):
    stem,folder=VAR[group]
    sources=[TOOL/('author_'+v+'.py') for v in (*STEMS,stem)]
    assigned=[]
    for p in (SRC/'Textures',SRC/'ClayPotAndSoup',SRC/'HeightmapDishes',EXTRA/folder/'Textures'):
        assigned+=sorted(p.glob('*.png'))
        if group=='DISH':
            assigned+=sorted(p.glob('*.npy'))
    require(len(assigned)==(28 if group=='FOOD' else 30),assigned)
    files={}
    for p in sources+assigned:
        require(p.resolve()==p and p.is_file(),p)
        rel=p.name if p.suffix=='.py' else 'art/'+p.relative_to(ART).as_posix()
        files[rel]={'file':p.as_posix(),'sha256':sha(p)}
    return dict(id='CK-'+group+'-R01',files=files,worker=sha(HERE/'worker.py'),blender=sha(BLENDER),
                targets=MESHES[group].split(),version=1)

def isolate(text,area):
    text=text.replace('D:/FPS3D/FPSGAME',(area/'local').as_posix())
    text=text.replace(ART.as_posix(),(area/'art').as_posix())
    text=text.replace('F:/FPSGAMEData/ArtReviews',(area/'private').as_posix())
    text=re.sub(r'C:/Users/[^"\n]+\.jpg','offline-unused.jpg',text)
    text=text.replace('C:/Windows/Fonts',(area/'unused-fonts').as_posix())
    require('F:/' not in text and 'C:/Users/' not in text and 'VaultCache' not in text,'unexpected external path')
    return text

def stage_inputs(group,job,entry):
    area=job/'isolated'
    for folder in ['tmp','settings','output']:
        (area/folder).mkdir(parents=True)
    copies={}
    for rel,rec in entry['files'].items():
        source=Path(rec['file'])
        dest=area/rel
        dest.parent.mkdir(parents=True,exist_ok=True)
        require(source.resolve()==source and sha(source)==rec['sha256'] and not dest.exists(),source)
        if source.suffix=='.py':
            text=isolate(source.read_text(encoding='utf8'),area)
            with dest.open('x',encoding='utf8') as f:
                f.write(text)
        else:
            shutil.copyfile(source,dest)
            require(sha(dest)==rec['sha256'],dest)
        copies[rel]=sha(dest)
    worker=area/'worker.py'
    shutil.copyfile(HERE/'worker.py',worker)
    require(sha(worker)==entry['worker'],worker)
    cmd=[str(BLENDER),'-b','-t','2','--factory-startup','--offline-mode',
         '--disable-autoexec','--python-exit-code','9','--python',str(worker),'--',group]
    env=dict(os.environ,TEMP=str(area/'tmp'),TMP=str(area/'tmp'),
             BLENDER_USER_RESOURCES=str(area/'settings'),PYTHONDONTWRITEBYTECODE='1',
             OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
    with (job/'production.log').open('xb')as f:
        proc=subprocess.run(cmd,cwd=area,stdout=f,stderr=subprocess.STDOUT,env=env,
                            creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    require(proc.returncode==0,job/'production.log')
    trace=read(area/'trace.json')
    require(trace['group']==group and all(s in copies for s in trace['images']),trace)
    return dict(command=cmd,exit=proc.returncode,staged=copies,trace=trace)

def run(group,mode,batch):
    require(ROOT==Path.cwd() and group in VAR and mode in ('trial','official') and
            re.fullmatch('[a-zA-Z0-9_-]{1,48}',batch),'use mode trial or official and a fresh batch name')
    job=WORK/(group+'-'+batch)
    require(job.resolve()==job and not job.exists(),job)
    spec=HERE.parent/group/'entry.json'
    entry=read(spec) if mode=='official' else registers(group)
    require(entry==registers(group),'different active inputs')
    if spec.exists():
        require(entry==read(spec),'please record a new revision')
    job.mkdir(parents=True)
    execution=stage_inputs(group,job,entry)
    write(job/'build.json',execution)
    if str(HERE) not in sys.path:
        sys.path.insert(0,str(HERE))
    from compare import compare
    check=compare(group,job,entry,execution)
    require(entry==registers(group),'input changed during production')
    if mode=='trial' and not spec.exists():
        write(spec,entry)
    require(entry==read(spec),'entry changed')
    tools=[HERE/'rebuild.py',HERE/'worker.py',HERE/'compare.py',spec]
    if group=='DISH':
        tools.append(spec.parent/'rebuild.py')
    write(job/'evidence.json',dict(id=entry['id'],stage=mode,passed=True,
          at=datetime.datetime.now().astimezone().isoformat(),inputs=entry,
          tools={p.relative_to(ROOT).as_posix():sha(p)for p in tools},execution=execution,
          ueRun=False,iconRendered=False,**check))
    print(group,mode,check['totalArrays'],check['exactArrays'],job/'evidence.json')

if __name__=='__main__':
    run('FOOD',*sys.argv[1:])
