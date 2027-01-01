"""python -B export_current.py B-03 NewFolder or B-07 NewFolder. No UE changes."""
from r15 import *
import subprocess
from scenes import Scene,parse
BLENDER=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
def build(g,base,trial=False):
    require(not base.exists()and base.is_relative_to(ROOT/'Work')and base.resolve()==base,base)
    def pick(p):
        n=rel(p)
        return plan(g)/n if trial and (plan(g)/n).exists()else p
    info=load(pick(profile(g)));idx=load(pick(index(g)))
    require(info['version']==idx['source_migration']['batch']==BATCH and idx['source_migration']['entry']==profile(g).relative_to(D).as_posix()and info['id']==g,'active edition')
    for j,r in info['jobs'].items():require(idx['sources'][r['scene'].removeprefix('SourceAssets/')]['sha256']==info['files'][r['scene']]['sha'],j)
    base.mkdir(parents=True);meta={}
    for n,r in info['files'].items():
        for s in [n,r['source']]:
            require(s.startswith('SourceAssets/')and '..'not in Path(s).parts and not s.endswith('.fbx')and K.name not in s and '/Baked/'not in s,s)
        p=pick(ROOT/r['source']);q=base/n
        require(plain(p)and q.resolve()==q and q.is_relative_to(base),q)
        savecopy(p,q,r['sha'])
    for j,r in info['jobs'].items():
        p=base/r['scene'];data=parse(Scene(p))
        require({r['seed'],r['final']}<=set(data['actions']),j)
        refs=data['libraries']+[v[2]for v in data['external']]
        listed=[]
        for ref in refs:
            require(ref.startswith('//'),ref)
            q=(p.parent/ref[2:]).resolve(strict=True)
            require(q.is_relative_to(base)and q.relative_to(base).as_posix()in info['files'],q)
            listed.append(q.relative_to(base).as_posix())
        meta[j]=listed
    dump(base/'manifest.json',info);dump(base/'native.json',meta)
    savecopy(HERE/'worker.py',base/'worker.py',sha(HERE/'worker.py'))
    (base/'Products').mkdir()
    children={}
    for job in (['angled','prism']if g=='B-03'else ['natural']):
        cmd=[str(BLENDER),'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','41','--python',str(base/'worker.py'),'--',str(base),job]
        with (base/(job+'.log')).open('xb')as f:
            children[job]=subprocess.Popen(cmd,cwd=base,stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS,env=dict(os.environ,PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1'))
    print(now(),base,'starting',len(meta),flush=True)
    failures=[]
    for job,p in children.items():
        if p.wait()!=0 or not(base/'Products'/(job+'.json')).is_file():
            print((base/(job+'.log')).read_text(encoding='utf8',errors='replace')[-900:])
            failures.append(job)
    require(not failures,failures)
    for name,r in info['files'].items():require(sha(base/name)==r['sha'],name)
    print(now(),g,'done',flush=True)
if __name__=='__main__':
    g,label=sys.argv[1:3];require(g in GUN and re.fullmatch('[a-zA-Z0-9_-]{2,50}',label),label)
    if len(sys.argv)==3:build(g,ROOT/'Work'/label)
    else:
        require(sys.argv[3]in ('--trial','--released'),label)
        build(g,WORK/g/label,sys.argv[3]=='--trial')
