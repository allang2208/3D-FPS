from current16 import *
import subprocess
def generate(g,base,trial=False):
    stage=plan(g)
    def pick(n):return stage/n if trial and (stage/n).is_file()else actual(n)
    require(not base.exists()and base.resolve()==base and base.is_relative_to(ROOT/'Work'),base)
    info=load(pick(rel(revised(g)/'release.json')))
    require(info['batch']==BATCH and info['id']==g,g)
    if g=='C-07':
        src=load(pick(rel(profile(g))))
        info['catalog']=src['catalog']
        for n,r in src['files'].items():
            if n==src['catalog']or n.endswith('.npz')and '_prism/'not in n:
                require(n==r['source'],n)
                info['assets'][n]=r['sha']
    for n,h in info['assets'].items():
        q=base/n
        require(plain(pick(n))and q.resolve()==q and q.is_relative_to(base)and not any(s in n for s in ('BeforePackages','RetiredSources','Backup_PreTacticalRail','/Work/','/trash/')),n)
        savecopy(pick(n),q,h)
    dump(base/'assets.json',info)
    savecopy(HERE/'release_layer.py',base/'release_layer.py',sha(HERE/'release_layer.py'))
    cmd=([str(Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')),'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','44','--python',str(base/'release_layer.py'),'--']if g=='C-06'else [sys.executable,'-I','-B','-X','utf8',str(base/'release_layer.py')])
    with (base/'layer.log').open('xb')as f:
        proc=subprocess.run([*cmd,str(base)],cwd=base,env=dict(os.environ,PYTHONUTF8='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1'),stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    if proc.returncode:print((base/'layer.log').read_text(encoding='utf8',errors='replace')[-720:]);raise RuntimeError(proc.returncode)
    observed=load(base/'observed.json')
    require(not observed['denied']and {n.lower()for n in info['assets']}<=set(observed['seen']),g)
    result=load(base/'result.json')
    require(len(result)==(2 if g=='C-06'else 108),g)
    return result
if __name__=='__main__':
    g,phase=sys.argv[1:3];require(g in GUN and phase in ('DraftLayer','LiveLayer'),g)
    base=WORK/g/phase
    result=generate(g,base,phase=='DraftLayer')
    r=record(g)
    if phase=='LiveLayer':require(load(r/'DraftLayer.json')==result,'production layer changed')
    dump(r/(phase+'.json'),result)
    dump(r/(phase+'-reads.json'),load(base/'observed.json'))
    dump(r/(phase+'-files.json'),{n:dict(sha256=sha(p),**ident(p))for n,p in table(base).items()})
    print(now(),phase,len(result))
