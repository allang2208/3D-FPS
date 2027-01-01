"""Independent V4 export. Example: python -B export_current.py MyNewCheckout"""
from plan14 import *
from scenes import parse,Scene
import subprocess
BLENDER=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
def preflight(base,task):
    paths={}
    for n in task['files']:
        if not n.endswith('.blend') or n.startswith('SourceAssets/M4Infima/'):continue
        p=base/n
        info=parse(Scene(p))
        refs=info['libraries']+[x[2]for x in info['external']]
        paths[n]=[]
        for s in refs:
            require(s.startswith('//'),(n,s))
            q=(p.parent/s[2:]).resolve(strict=True)
            require(q.is_relative_to(base) and q.relative_to(base).as_posix()in task['files'],q)
            paths[n].append(q.relative_to(base).as_posix())
    require(len(paths)==35,len(paths))
    dump(base/'paths.json',paths)
def checkout(base,trial=False):
    require(not base.exists()and base.is_relative_to(ROOT/'Work')and base.resolve()==base,base)
    base.mkdir(parents=True)
    def source(s):
        require('..' not in Path(s).parts and not Path(s).drive,s)
        if trial and (PLAN/s).is_file():return PLAN/s
        if s.startswith('Content/'):return UE/Path(s).relative_to('Content')
        return ROOT/s
    index=load(source(rel(INDEX)))
    task=load(source(rel(CURRENT)))
    require(index['revision']==task['revision']==BATCH and len(task['jobs'])==30 and set(index['groups'])=={'IndexClearanceV4'},'edition')
    for key,v in task['jobs'].items():
        n=v['scene'];p=Path(n).relative_to('SourceAssets').as_posix()
        require(index['sources'][p]['sha256']==task['files'][n]['hash'],key)
    for n,r in task['files'].items():
        dest=base/n;src=source(r['source'])
        require(plain(src)and src.is_file() and dest.resolve()==dest and dest.is_relative_to(base) and not dest.exists(),n)
        require(n.startswith(('Content/','SourceAssets/'))and not n.endswith('.fbx')and not old(n.removeprefix('SourceAssets/')),n)
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,dest)
        require(sha(dest)==r['hash'],n)
    shutil.copyfile(HERE/'produce14.py',base/'produce14.py')
    dump(base/'manifest.json',task)
    preflight(base,task)
    print(now(),'fresh',base,len(task['files']),flush=True)
def launch(base,stage):
    cmd=([sys.executable,'-I','-B','-X','utf8','-u'] if stage=='fit'else
         [str(BLENDER),'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','31','--python'])
    cmd.append(str(base/'produce14.py'))
    if stage!='fit':cmd+=['--']
    cmd.extend([str(base),stage])
    env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1')
    for key in ('PYTHONPATH','PYTHONHOME','BLENDER_USER_SCRIPTS'):env.pop(key,None)
    log=base/(stage+'.log')
    with log.open('xb')as f:
        return subprocess.Popen(cmd,env=env,cwd=base,stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
def run(base,stages):
    children={s:launch(base,s) for s in stages}
    failed=[]
    for s,proc in children.items():
        code=proc.wait()
        if code or not (base/'Artifacts'/(s+'.json')).is_file():
            failed.append(s)
            print((base/(s+'.log')).read_text(encoding='utf8',errors='replace')[-1100:],flush=True)
        print(now(),s,code,flush=True)
    require(not failed,failed)
def full(base,trial=False):
    checkout(base,trial)
    run(base,['fit','potion'])
    # Separate outputs and immutable inputs. The pair of A762 steps runs sequentially in its own worker.
    run(base,['reload0','reload1','support'])
    for n,r in load(base/'manifest.json')['files'].items():require(sha(base/n)==r['hash'],n)
    print(now(),'complete',base,flush=True)
if __name__=='__main__':
    label=sys.argv[1]
    require(re.fullmatch('[a-zA-Z0-9_-]{2,50}',label),label)
    if len(sys.argv)>2 and sys.argv[2]=='--trial':full(HOME/label,True)
    elif len(sys.argv)>2 and sys.argv[2]=='--released':full(HOME/label)
    else:full(ROOT/'Work'/label)
