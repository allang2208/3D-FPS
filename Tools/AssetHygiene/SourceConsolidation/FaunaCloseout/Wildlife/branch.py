"""Offline wildlife sources. Use a new, absolute Work directory for each build."""
from pathlib import Path
import os,sys,subprocess,shutil
sys.path.insert(0,str(Path(__file__).resolve().parent))
from catalog import *


def deliver(p,dst,expected):
    need(p.is_file() and p.resolve()==p and not dst.exists()and dst.resolve()==dst,dst)
    dst.parent.mkdir(exist_ok=True,parents=True)
    with p.open('rb')as s,dst.open('xb')as d:shutil.copyfileobj(s,d,1<<20)
    need(digest(dst)==expected==digest(p),p)


def build(work,k,refs,code):
    need(k in BRANCHES,k)
    home=work/k
    need(home.is_absolute() and not home.exists()and home.resolve()==home and home.is_relative_to(ROOT/'Work'),home)
    home.mkdir(parents=True)
    compiler=home/'Compiler';temp=home/'Private';temp.mkdir()
    species,folder,pack=BRANCHES[k]
    for n,value in refs.items():
        p=actual(n)
        if n.startswith('Project/SourceAssets/HillsWildlifeLoot/'):
            dst=home/'Reference'/p.name
        else:dst=home/n
        deliver(p,dst,value)
    for n,h in code.items():
        p=actual(n)
        need(p.is_relative_to(ARC) or p.is_relative_to(HERE),p)
        deliver(p,compiler/p.name,h)
    config=dict(id=k,species=species,folder=folder,pack=pack,count=COUNT[folder],sources=sorted(refs))
    dump(home/'Job.json',config)
    env={**os.environ,'TEMP':str(temp),'TMP':str(temp),'USERPROFILE':str(temp),'APPDATA':str(temp),'HOME':str(temp),
         'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1',
         'BLENDER_USER_RESOURCES':str(temp/'prefs'),'BLENDER_USER_EXTENSIONS':str(temp/'extensions'),
         'PYTHONDONTWRITEBYTECODE':'1','PYTHONUTF8':'1'}
    def invoke(label,cmd):
        log=home/(label+'.log')
        with log.open('xb')as out:
            rc=subprocess.run(list(map(str,cmd)),cwd=home,env=env,stdout=out,stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        need(rc.returncode==0,log.read_text('utf8',errors='replace')[-1350:])
    if folder=='Trophies':
        invoke('shape',[BLENDER,'-b','--factory-startup','--disable-autoexec','--offline-mode','-t','2','--python-exit-code','60','-P',compiler/'isolated.py'])
    invoke('assembly',[sys.executable,'-I','-B','-X','utf8',compiler/'author.py'])
    report=load(home/'Result.json')
    need(report['id']==k and report['package_count']==COUNT[folder],k)
    manifest={p.relative_to(home).as_posix():digest(p)for p in sorted((home/'Author').rglob('*'))if p.is_file()}
    dump(home/'Products.json',manifest)
    for n,value in {**refs,**code}.items():need(digest(actual(n))==value,n)
    print(k,report['counts'],flush=True)
    return dict(result=digest(home/'Result.json'),products=digest(home/'Products.json'),count=report['counts'])


def checkout(work,k):
    p=EDITIONS/(k+'.json')
    dat=load(p)
    need(dat['id']==k and dat['branch']==key(Path(__file__).resolve()),k)
    need(set(inputs(k))==set(dat['sources'])and set(tools())==set(dat['tools']),'source revision changed')
    signature=build(work,k,dat['sources'],dat['tools'])
    need(signature==dat['approval'],('changed output',signature,dat['approval']))
    return signature


if __name__=='__main__':
    folder=Path(sys.argv[1])
    need(not folder.exists() and sys.argv[2:],'choose a new Work directory and at least one edition')
    for k in sys.argv[2:]:checkout(folder,k)
