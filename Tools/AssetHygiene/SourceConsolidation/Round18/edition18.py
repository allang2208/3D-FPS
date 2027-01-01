"""One reference manifest per gun. Source inputs use real gun-specific clip data, not the donor's tracks."""
from binding18 import *
from archive18 import base,receipt
import numpy as np
def freeze(g):
    d=take(g);views=load(WORK/'Harvest/Seats/seats.json')[g]
    meta,protected=bindings(g)
    rigs=load(d/'models.json');animations=load(d/'motion.json');waves=load(d/'sounds.json')
    require(set(rigs)==set(RIGS[g])and set(views)=={Path(n).name for n in SEATS[g]},g)
    require(set(animations)=={p.stem for p in animation_files(g,OW)}and len(animations)==COUNTS[g],g)
    require(set(waves)=={p.stem for p in sound_files(g,OW)},g)
    for subset,src in ((rigs,d),(waves,d),(views,WORK/'Harvest/Seats'),(animations,d)):
        for key,x in subset.items():
            p=package(x['asset']);require(plain(p)and sha(p)==x['package_sha']and sha(src/x['file'])==x['sha'],p)
    require(not plan(g).exists()and not fresh(g).exists()and not edition(g).exists(),g)
    files0={};st=plan(g);ctrl=st/rel(edition(g))
    def place(p,q):
        n=rel(fresh(g)/q);h=sha(p);savecopy(p,st/n,h);files0[n]=h;return n
    for name,item in rigs.items():
        require(item['asset']=='/Game/Weapons/'+RIGS[g][name]and item['lods']>0 and len(item['bones'])>80 and item['slots'],item['asset'])
        item['file']=place(d/item['file'],'Bodies/'+name+'.fbx')
    for name,item in views.items():
        item['file']=place(WORK/'Harvest/Seats'/item['file'],'Magazines/'+name+'.fbx')
    for name,item in waves.items():
        item['file']=place(d/item['file'],'Sound/'+name+'.wav')
    if g in ('AR04','AR05'):
        pref=edition('AR03')
        prod=load(pref if pref.exists()else plan('AR03')/rel(pref))
        for name,x in prod['release']['waves'].items():
            if '/M4A1_MW19_R8/Audio/' not in x['asset']:continue
            require(name not in waves and sha(package(x['asset']))==x['package_sha'],name)
            waves[name]=x;files0[x['file']]=x['sha']
        require(sum('/M4A1_MW19_R8/Audio/'in x['asset']for x in waves.values())==60,'shared handling bank')
    for name,x in animations.items():
        require(x['skeleton']==rigs[x['body']]['skeleton']and x['bones']==len(rigs[x['body']]['bones']),name)
        a=np.fromfile(d/x['file'],dtype='<f4').reshape(x['keys'],x['bones'],10)
        require(np.isfinite(a).all() and abs(np.linalg.norm(a[:,:,3:7],axis=2)-1.).max()<.0002,name)
        bits=a.view('<u4');ids=np.flatnonzero(np.any(bits!=bits[0],axis=(0,2))).astype('<i4')
        n=rel(fresh(g)/'Channels'/(name+'.npz'));p=st/n;p.parent.mkdir(exist_ok=True,parents=True)
        with p.open('xb')as f:np.savez_compressed(f,reference=a[0],varying=ids,keyed=a[:,ids,:])
        files0[n]=sha(p);x['file']=n;x['pose']=x.pop('sha')
    for n in meta['icons'].values():files0[n]=sha(actual(n))
    cfg=dict(gun=GUN[g],rigs={**rigs,**views},bones={n:t['bones']for n,t in rigs.items()},animations=animations,waves=waves,
        icons=meta['icons'],bindings=meta['paths'],options=meta['options'],shared=meta['profiles'],sources=files0)
    cfg['reimport']={v['asset']:v['file']for key in ('rigs','animations','waves')for v in cfg[key].values()}
    require(len(cfg['reimport'])==len(cfg['rigs'])+len(animations)+len(waves),g)
    manifest=dict(group=g,batch=BATCH,release=cfg,records=meta,approved=rel(record(g)/'completed.json'),
        use='Current baked LOD0 and morph inputs, motion frames and audio. Keep the original UE package for native LODs, materials, montages and notifications.')
    ctrl.parent.mkdir(parents=True,exist_ok=True);dump(ctrl,manifest)
    print(now(),g,'independent sources',len(files0),len(animations),len(waves),len(views),'mags')
def run(g,b,live):
    require(not b.exists()and b.resolve()==b and b.is_relative_to(ROOT/'Work'),b)
    spec=load(edition(g)if live else plan(g)/rel(edition(g)))
    cfg=spec['release'];require(spec['group']==g and spec['batch']==BATCH,g)
    for n,h in cfg['sources'].items():
        p=actual(n)
        if not live and (plan(g)/n).exists():p=plan(g)/n
        elif not live and not p.exists()and g in ('AR04','AR05') and actual(n).is_relative_to(fresh('AR03')):p=plan('AR03')/n
        require(plain(p)and (actual(n).is_relative_to(W/'RifleEditions')or actual(n).is_relative_to(RAW/'Icons'))and (b/n).resolve()==b/n and (b/n).is_relative_to(b),n)
        savecopy(p,b/n,h)
    dump(b/'live.json',cfg);savecopy(HERE/'products18.py',b/'products18.py',sha(HERE/'products18.py'))
    savecopy(T/'Round16/mesh16.py',b/'mesh16.py',sha(T/'Round16/mesh16.py'))
    for target in ('motion','models'):
        cmd=[sys.executable,'-I','-B','-X','utf8','-u',str(b/'products18.py')]if target=='motion'else [str(BLENDER),'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','46','--python',str(b/'products18.py'),'--']
        with (b/(target+'.log')).open('xb')as f:
            proc=subprocess.run(cmd+[target,str(b)],cwd=b,env=dict(os.environ,PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1'),stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        if proc.returncode:print((b/(target+'.log')).read_text(encoding='utf8',errors='replace')[-850:]);raise RuntimeError(proc.returncode)
        observed=load(b/(target+'-reads.json'))
        require(not observed['denied']and {k0.lower()for k0 in cfg['sources']}<=set(observed['paths']),target)
    for n,h in cfg['sources'].items():require(sha(b/n)==h,n)
    return {k0:load(b/(k0+'.json'))for k0 in ('motion','models')}
def sign(b):
    return {n:dict(**ident(p),sha256=sha(p))for n,p in table(b).items()}
def build(g,label):
    b=work(g)/label
    report=run(g,b,label=='Live')
    if label=='Live':require(load(work(g)/'Trial.json')==report,'different after switch')
    dump(work(g)/(label+'.json'),report);dump(work(g)/(label+'-files.json'),sign(b))
    print(now(),g,label,len(report['models']),len(report['motion']['animations']),len(report['motion']['audio']),flush=True)
if __name__=='__main__':
    for g in sys.argv[2:]:
        label=sys.argv[1]
        if label=='freeze':freeze(g)
        elif label in ('Trial','Live'):build(g,label)
        else:raise ValueError(label)
