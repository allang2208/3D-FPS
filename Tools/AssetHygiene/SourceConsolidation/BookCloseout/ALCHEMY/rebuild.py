"""Recovery of the editable alchemy manual, source plates and all three mesh exports."""
from pathlib import Path
import ast
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

KEY='BK-ALCHEMY-R01'
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
STORE=Path('F:/FPSGAMEData/ArtProduction')
SRC=STORE/'SourceAssets/UI/AlchemyManual20261221'
PROD=STORE/'AlchemyManual20261221'
CONTENT=ROOT/'Content'
AUTH=ROOT/'Tools/AlchemyManual'
BLENDER=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
EDGE=Path('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe')
INDEX=HERE/'entry.json'
WORK=ROOT/'Work/BookAlch-01a2cd38'

def check(ok,msg):
    if not ok:
        raise RuntimeError(msg)

def save(p,data):
    with p.open('x',encoding='utf8') as f:
        json.dump(data,f,ensure_ascii=False,indent=2)

def read(p):
    return json.loads(p.read_bytes())

def sha(p):
    with p.open('rb')as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def gather():
    book='AlchemyManualV2_Master.blend'
    files={book:SRC/book, 'Vellum.png':STORE/'SourceAssets/Items/EquipmentBlueprint/20261212-Engraved/Art/Vellum.png'}
    for n in ['author_alchemy_manual_meshes.py','author_alchemy_cover_preview.py','alchemy_ornaments.py',
              'author_alchemy_manual_assets.py','author_calming_manual_plates.py']:
        files[n]=AUTH/n
    for name,count,suffix in [('RawIllustrations',6,'jpg'),('SpringIrisEtching',4,'png')]:
        members=list((SRC/name).glob('*.'+suffix))
        check(len(members)==count,name)
        files.update({name+'/'+p.name:p for p in members})
    for weight in ['Medium','Regular']:
        name=f'LXGWWenKai-{weight}.ttf'
        files[name]=CONTENT/'UI/CookingManual/Fonts'/name
    source=(AUTH/'author_alchemy_manual_assets.py').read_text(encoding='utf8')
    potions,=[ast.literal_eval(n.value) for n in ast.parse(source).body
              if isinstance(n,ast.Assign) and getattr(n.targets[0],'id',None)=='POTION_IDS']
    check(len(set(potions))==11,potions)
    for potion in [*potions,'calming_incense_oil']:
        name='Icons/'+potion+'.png'
        files[name]=CONTENT/'ColdSteelData'/name
    data={}
    for name,f in files.items():
        p=f.resolve(strict=True)
        check(p.is_relative_to(ROOT) or p.is_relative_to(STORE) or p.is_relative_to(Path('F:/FPSGAMEData/Content')),p)
        data[name]=dict(path=p.as_posix(),sha256=sha(p))
    return dict(id=KEY,files=data,worker=sha(HERE/'worker.py'),blender=sha(BLENDER),edge=sha(EDGE))

def build(stage, label):
    check(ROOT==Path.cwd().resolve() and WORK.resolve()==WORK and re.fullmatch('[A-Za-z0-9_-]{1,40}',label),label)
    check(stage in ('trial','official'),stage)
    spec=read(INDEX) if stage=='official' else gather()
    check(spec==gather(),'Input hashes differ')
    box=WORK/label
    box.mkdir(exist_ok=False,parents=True)
    for sub in ['Textures','Export','tmp','profile']:
        (box/sub).mkdir()
    for filename,record in spec['files'].items():
        path=box/'inputs'/filename
        path.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(record['path'],path)
        check(sha(path)==record['sha256'],filename)
    shutil.copyfile(HERE/'worker.py',box/'worker.py')
    py=[sys.executable,'-B','-X','utf8','worker.py','plates']
    bl=[str(BLENDER),'-b','--factory-startup','-t','2','--offline-mode','--disable-autoexec','--python-exit-code','9','--python',str(box/'worker.py'),'--','model']
    env=dict(os.environ, TMP=str(box/'tmp'),TEMP=str(box/'tmp'),BLENDER_USER_RESOURCES=str(box/'profile'),
             PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='1',PYTHONPATH='')
    runs=[]
    for mode,cmd in [('plates',py),('model',bl)]:
        with (box/(mode+'.log')).open('xb') as f:
            r=subprocess.run(cmd,cwd=box,stdout=f,stderr=subprocess.STDOUT,env=env,
                creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        print(label,mode,r.returncode,flush=True)
        check(r.returncode==0,box/(mode+'.log'))
        runs.append(dict(mode=mode,command=cmd,trace=read(box/(mode+'.json')),result=r.returncode))
    from compare import evaluate
    result=evaluate(box,SRC,PROD,BLENDER)
    check(spec==gather(),'Inputs changed during production')
    if stage=='trial' and not INDEX.exists():
        save(INDEX,spec)
    check(read(INDEX)==spec,INDEX)
    report=dict(id=KEY,stage=stage,at=datetime.datetime.now().astimezone().isoformat(),passed=True,
                entry=INDEX.as_posix(),entryHash=sha(INDEX),tools={p.name:sha(p)for p in HERE.glob('*.py')},
                inputs=spec,runs=runs,comparison=result,ueRun=False,gameTested=False,iconRendered=False)
    save(box/'evidence.json',report)
    print(label,'done',result['arrayCount'],result['pngExact'],flush=True)

if __name__=='__main__':
    build(*sys.argv[1:])
