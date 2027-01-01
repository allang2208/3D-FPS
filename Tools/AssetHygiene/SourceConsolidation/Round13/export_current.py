"""Take a current production profile into a new project Work subfolder, then export locally."""
from pathlib import Path
import sys,os,hashlib,subprocess,shutil,json
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
S=ROOT/'SourceAssets'
F=Path('F:/FPSGAMEData/ArtProduction/SourceAssets')
def export(group,dest):
    if group not in ('LMG','Icons','M4','Hammer','Staff','Eagle'):raise ValueError(group)
    if dest.exists()or not dest.is_relative_to(ROOT/'Work')or dest.resolve()!=dest or '..'in dest.parts:raise ValueError(dest)
    path=(F if group in ('Staff','Eagle')else S)/'ProductionMasters_20261228/SourceRetirement13'/(group+'.json')
    raw=path.read_bytes();m=json.loads(raw)
    if m['group']!=group:raise ValueError(path)
    dest.mkdir(parents=True)
    with (dest/'edition.json').open('xb') as t:t.write(raw)
    for name,spec in m['sources'].items():
        loc,key=spec['origin'].split('/',1)
        base={'D':S,'F':F,'P':ROOT}[loc]
        src=base/key;target=dest/name
        if '..' in src.parts or not src.is_relative_to(base) or src.resolve()!=src:raise ValueError(src)
        if '..' in target.parts or not target.is_relative_to(dest) or target.resolve()!=target:raise ValueError(target)
        target.parent.mkdir(exist_ok=True,parents=True)
        with src.open('rb')as a,target.open('xb')as b:shutil.copyfileobj(a,b)
        with target.open('rb')as h:
            if hashlib.file_digest(h,'sha256').hexdigest()!=spec['hash']:raise ValueError(src)
    for name in ('produce.py','local_blender.py'):
        with (HERE/name).open('rb')as h,(dest/name).open('xb')as t:shutil.copyfileobj(h,t)
    if group in ('LMG','Icons','M4'):cmd=[sys.executable,'-I','-B','-X','utf8',str(dest/'produce.py'),str(dest)]
    else:
        from build13 import preflight,blender
        preflight(dest,m)
        cmd=[str(blender),'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','31','--python',str(dest/'produce.py'),'--',str(dest)]
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
    for k in ('PYTHONPATH','PYTHONHOME','BLENDER_USER_SCRIPTS','BLENDER_USER_CONFIG','BLENDER_USER_DATAFILES'):env.pop(k,None)
    subprocess.run(cmd,cwd=dest,env=env,check=True,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
if __name__=='__main__':export(sys.argv[1],Path(sys.argv[2]).absolute())
