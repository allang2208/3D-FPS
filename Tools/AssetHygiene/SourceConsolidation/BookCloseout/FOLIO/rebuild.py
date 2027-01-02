"""Produce three book models offline; keep reference FBX, GLB and current UE packages outside the producer."""
from pathlib import Path
import datetime, os, sys, shutil, subprocess, hashlib, re, json

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
PROD=Path('F:/FPSGAMEData/ArtProduction')
FOLIO=Path('SourceAssets/Items/EquipmentBlueprint')
CLOSED=FOLIO/'20261212-V1'
OPEN=FOLIO/'20261212-OpenCase'
TABLE=FOLIO/'20261215-Snipers'
CHEF=Path('SourceAssets/UI/CookingManual20261208/CookingManual_Master.blend')
SRC=Path('Tools/Items/EquipmentBlueprint')
JOB=ROOT/'Work/BookFolio-01a2cd38'
BLENDER=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
KEY='BK-FOLIO-R01'
INDEX=HERE/'entry.json'

def require(flag,detail):
    if not flag:raise RuntimeError(str(detail))

def read(p):return json.loads(p.read_bytes())
def emit(p,obj):
    with p.open('x',encoding='utf-8')as handle:json.dump(obj,handle,ensure_ascii=False,indent=2)
def sha(p):
    with p.open('rb')as handle:return hashlib.file_digest(handle,'sha256').hexdigest()
def spec():
    entries={}
    for key,base,files in [
        ('project',ROOT,[SRC/k for k in ('folio.py','stocks.py','portable.py','Reader/case.py','Pages/Snipers/pieces.py')]+[Path('Content/UI/CookingManual/Fonts/LXGWWenKai-Medium.ttf'),Path('Content/UI/CookingManual/Fonts/OFL.txt')]),
        ('masters',PROD,[CLOSED/'EquipmentBlueprint.blend',OPEN/'OpenCase.blend',TABLE/'FolioPuzzle.blend',CHEF]),
        ('plates',PROD,[CLOSED/'Artwork/Cover.png',TABLE/'prepared.json',TABLE/'Spreads/T_ProofMat.png']),
        ('workers',HERE,[Path('produce.py')])]:
        entries[key]={p.as_posix():sha(base/p)for p in files}
    return dict(id=KEY,entry=entries,blender=sha(BLENDER),roots=dict(project='FPSGAME',masters=PROD.as_posix(),plates=PROD.as_posix(),workers=HERE.relative_to(ROOT).as_posix()))

def run(mode,name):
    require(mode in ('trial','official')and re.fullmatch('[A-Za-z0-9_-]{1,44}',name),'mode/batch')
    require(Path.cwd()==ROOT and JOB==JOB.resolve(),'Run from FPSGAME. No junctions in work area.')
    info=read(INDEX) if mode=='official' else spec()
    require(info==spec(),'Unexpected source edition')
    folder=JOB/name/mode
    require(folder.resolve()==folder,folder)
    folder.mkdir(parents=True)
    dest=folder/'private'
    dest.mkdir()
    records=[]
    for kind,files in info['entry'].items():
        base={'masters':PROD,'plates':PROD,'project':ROOT,'workers':HERE}[kind]
        for rel,digest in files.items():
            if kind=='masters' and (mode=='trial')!=(rel==CHEF.as_posix()):continue
            master=base/rel
            physical=master.resolve(strict=True)
            if rel.startswith('Content/'):
                require(physical==Path('F:/FPSGAMEData')/rel,master)
            else:require(physical==master,master)
            local=dest/rel
            require(local.resolve().is_relative_to(dest) and not local.exists(),rel)
            local.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(master,local)
            require(sha(local)==digest and sha(master)==digest,rel)
            records.append(dict(kind=kind,file=rel,sha256=digest,physical=physical.as_posix()))
    tmp=dest/'tmp'
    tmp.mkdir()
    env={**os.environ,'TMP':str(tmp),'TEMP':str(tmp),'PYTHONDONTWRITEBYTECODE':'1',
         'BLENDER_USER_RESOURCES':str(dest/'profile'),'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','OPENCV_FOR_THREADS_NUM':'1'}
    steps=[]
    def launch(tag,cmd):
        with (folder/(tag+'.log')).open('xb')as log:
            r=subprocess.run([str(x)for x in cmd],env=env,cwd=dest,stdout=log,stderr=subprocess.STDOUT,
                       creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        steps.append(dict(tag=tag,cmd=list(map(str,cmd)),exit=r.returncode))
        print(mode,tag,r.returncode,flush=True)
        require(not r.returncode,folder/(tag+'.log'))
    launch('stocks',[sys.executable,'-B','-I','-X','utf8',dest/'produce.py','stocks',mode])
    for tag in ('closed','portable','open','puzzle'):
        launch(tag,[BLENDER,'-b','-t','1','--factory-startup','--offline-mode','--disable-autoexec',
                      '--python-exit-code','9','--python',dest/'produce.py','--',tag,mode])
    require(info==spec(),'Sources changed during production')
    emit(folder/'production.json',dict(id=KEY,stage=mode,inputs=records,invocations=steps,
            access={tag:read(dest/(tag+'.json'))for tag in ('stocks','closed','portable','open','puzzle')}))
    if mode=='trial' and not INDEX.exists():emit(INDEX,info)
    require(read(INDEX)==info,'Pinned input mismatch')
    from compare import verify
    verify(folder,mode)

if __name__=='__main__':
    run(*sys.argv[1:])
