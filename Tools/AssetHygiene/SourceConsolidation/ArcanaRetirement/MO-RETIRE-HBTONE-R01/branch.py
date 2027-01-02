"""Private, offline production of the hand-brain crown; never reads the pre-tone snapshot."""
import os,sys,hashlib,json,subprocess,shutil
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
DATA=Path('F:/FPSGAMEData')
BASE=DATA/'Content/Monsters/HandBrain/CombatR3'
MESH='SK_HB_Crown_R3'
CLIP='A_HB_FingerCurl_R3'
SKIN='MI_HB_ArticulatedSkin_R3'
K='MO-RETIRE-HBTONE-R01'
LIB=HERE.parents[1]
def need(ok,reason):
    if not ok:raise ValueError(reason)
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def put(p,d):
    with p.open('x',encoding='utf8',newline='\n')as f:json.dump(d,f,ensure_ascii=False,indent=1,sort_keys=True)
def load(p):return json.loads(p.read_bytes())
def take(p,dst):
    need(p.is_file() and p.resolve()==p and not p.lstat().st_file_attributes&1024,p)
    dst.parent.mkdir(exist_ok=True,parents=True)
    need(dst.resolve()==dst,dst)
    with p.open('rb')as a,dst.open('xb')as b:shutil.copyfileobj(a,b,1<<20)
    h=sha(dst);need(sha(p)==h,p);return h
def inputs():
    a=ROOT/'SourceAssets/HandBrain20260910/CombatR3'
    r=DATA/'ArtProduction/HandBrain/CombatR3_20261226'
    return [a/'rig.json',a/(MESH+'.fbx'),a/(CLIP+'.fbx'),ROOT/'Source/FPSGAME/Monsters/HandBrainSpecial.cpp',
            ROOT/'Tools/HandBrain/R3/crown_surface.py',ROOT/'Tools/HandBrain/R3/install.py',
            r/'crown_surface.json',r/'saved.json',DATA/'Content/Monsters/FleshHand/MI_FleshHand_GreenSkin.uasset',
            *[BASE/(z+'.uasset')for z in (MESH,MESH+'_Skeleton',CLIP,SKIN)]]
def helpers():
    return [HERE/'produce.py',LIB/'Round16/mesh16.py',LIB/'Round8/r8.py',
       *[LIB/'WeaponCloseout'/(s+'.py')for s in ('bind_layers','blocks','catalog','channel_source','curve_product','mesh_layers','package_info','sources')]]
def run(folder,k):
    dest=Path(folder)
    need(k==K and ROOT==Path.cwd().resolve()and (ROOT/'FPSGAME.uproject').is_file(),k)
    need(dest.is_absolute()and dest.is_relative_to(ROOT/'Work')and dest.resolve()==dest and not dest.exists(),dest)
    dest.mkdir(parents=True);job=dest/k;job.mkdir()
    pins={p.as_posix():take(p,job/'Inputs'/p.name)for p in inputs()}
    tools={p.relative_to(ROOT).as_posix():take(p,job/p.relative_to(ROOT))for p in helpers()}
    tools[Path(__file__).resolve().relative_to(ROOT).as_posix()]=sha(Path(__file__).resolve())
    put(job/'tools.json',tools)
    with (job/'build.log').open('xb')as f:
        q=subprocess.run([sys.executable,'-I','-B','-X','utf8',str((HERE/'produce.py').relative_to(ROOT))],cwd=job,
             stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW,
             env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',TMP=str(job),TEMP=str(job),PYTHONDONTWRITEBYTECODE='1'))
    need(not q.returncode,(job/'build.log').read_text(encoding='utf8',errors='replace')[-1000:])
    report=load(job/'result.json')
    need(report['id']==k and all(sha(job/p)==h for p,h in report['products'].items()),job)
    need(all(sha(Path(p))==h for p,h in pins.items()),'input changed')
    touched=load(job/'reads.json')
    need({'Inputs/'+Path(p).name for p in pins}<=set(touched),'disconnected input')
    put(job/'inputs.json',pins);print(k,report['totals'],flush=True)
if __name__=='__main__':run(*sys.argv[1:])
