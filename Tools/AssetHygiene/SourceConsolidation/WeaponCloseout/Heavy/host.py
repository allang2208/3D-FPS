"""All outputs are exclusive, new directories. No UE launch or package write."""
import hashlib,json,os,re,sys,shutil,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
DATA=Path(os.environ.get('FPSGAME_DATA_ROOT','F:/FPSGAMEData'))
BASE=ROOT/'Work/WeaponCloseout-20270101-0252/Heavy'
BLENDER=Path(os.environ.get('BLENDER_EXECUTABLE','E:/Program Files/Blender Foundation/Blender 5.1/blender.exe'))
TOOL=HERE.relative_to(ROOT).as_posix()+'/'
def need(cond,msg):
    if not cond:raise ValueError(str(msg))
def rel(p):
    if p.is_relative_to(ROOT):return p.relative_to(ROOT).as_posix()
    if p.is_relative_to(DATA):return 'FData/'+p.relative_to(DATA).as_posix()
    raise ValueError(p)
def actual(n):
    need(not Path(n).drive and '..'not in Path(n).parts and not Path(n).is_absolute(),n)
    p=DATA/n[6:] if n.startswith('FData/') else ROOT/n
    need(p.resolve(strict=True)==p and p.is_file(),p)
    return p
def load(p):return json.loads(p.read_bytes())
def dump(p,d):
    with p.open('x',encoding='utf8')as f:json.dump(d,f,indent=2,sort_keys=True,ensure_ascii=False)
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def new(name):
    need(re.fullmatch('[a-zA-Z0-9_-]{1,60}',name),name)
    base=BASE/name
    need(base.resolve()==base and not base.exists(),base)
    base.mkdir(parents=True)
    return base
def copy(d,n,target=None):
    src=actual(n)
    dst=d/(target or n)
    need(dst.is_relative_to(d) and dst.resolve()==dst and not dst.exists(),dst)
    dst.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(src,dst)
    need(sha(src)==sha(dst),n)
    return sha(dst)
def invoke(d,cmd,log):
    with (d/log).open('xb')as o:
        p=subprocess.run([str(s) for s in cmd],cwd=d,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','PYTHONUTF8':'1','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','BLENDER_USER_RESOURCES':str(d/'local_profile'),'APPDATA':str(d/'appdata')},stdout=o,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    out=(d/log).read_text(encoding='utf8',errors='replace')
    if p.returncode:raise ValueError((log,p.returncode,out[-1400:]))
    return out
def blender(d,script,arg):
    log=arg+'.log'
    out=invoke(d,[BLENDER,'-b','--factory-startup','--disable-autoexec','--offline-mode','-t','2','--python-exit-code','6','-P',d/script,'--',arg],log)
    need(not re.search('Traceback|Error:|not found|failed to read|Missing library|failed to load',out,re.I),log)
