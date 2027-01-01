"""Independent rebuild from the stable D/F input manifests."""
from stage16 import *
import subprocess
BLENDER=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
def build(g,b,trial):
    require(g in GUN and b.is_relative_to(ROOT/'Work') and b.resolve()==b and not b.exists(),b)
    b.mkdir(parents=True)
    def path(n):
        p=plan(g)/n
        return p if trial and p.is_file()else actual(n)
    task=load(path(rel(profile(g))))
    require(task['id']==g and task['batch']==BATCH,g)
    idx=load(actual(task['index']))
    scenes=[task['master']]if g=='C-06'else task['scenes']
    for n in scenes:
        p=actual(n)
        ref=load(actual(task['donors'])) if p.is_relative_to(BASE) else idx
        require(ref['sources'][p.relative_to(F if g=='C-06'else D).as_posix()]['sha256']==task['files'][n]['sha'],p)
    for n,v in task['files'].items():
        for key in (n,v['source']):
            require(key.startswith(('FData/ArtProduction/SourceAssets/','SourceAssets/','Tools/'))and '..'not in Path(key).parts and not any(q in key for q in ['BeforePackages','Backup_PreTacticalRail','RetiredSources','/Work/','/trash/']),key)
        p=path(v['source']);require(plain(p),p)
        savecopy(p,b/n,v['sha'])
    refs={}
    for n in scenes:
        p=b/n;t=parse(Scene(p));refs[n]=[]
        for s in t['libraries']+[v[2]for v in t['external']]:
            require(s.startswith('//'),s);q=(p.parent/s[2:]).resolve(strict=True)
            require(q.is_relative_to(b)and q.relative_to(b).as_posix()in task['files'],q)
            refs[n].append(q.relative_to(b).as_posix())
    dump(b/'native.json',refs);dump(b/'inputs.json',task)
    savecopy(HERE/'produce16.py',b/'produce16.py',sha(HERE/'produce16.py'))
    print(now(),g,b,'inputs',len(task['files']),flush=True)
    cmd=[str(BLENDER),'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','44','--python',str(b/'produce16.py'),'--',str(b)]
    with (b/'production.log').open('xb')as f:
        p=subprocess.run(cmd,cwd=b,env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',PYTHONUTF8='1'),stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    if p.returncode:print((b/'production.log').read_text(encoding='utf8',errors='replace')[-1050:]);raise RuntimeError(p.returncode)
    require(not load(b/'reads.json')['denied'],b)
    for n,r in task['files'].items():require(sha(b/n)==r['sha'],n)
    print(now(),g,'complete')
if __name__=='__main__':
    g,label=sys.argv[1:3];require(g in GUN and re.fullmatch('[a-zA-Z0-9_-]{2,50}',label),label)
    if len(sys.argv)==3:
        from layers16 import generate
        target=ROOT/'Work'/label
        build(g,target,False)
        generate(g,target/'PublishedLayer',False)
    else:
        require(sys.argv[3]in ('--trial','--released'),'mode')
        build(g,WORK/g/label,sys.argv[3]=='--trial')
