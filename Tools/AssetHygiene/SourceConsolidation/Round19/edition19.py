"""Current UE-origin release, per host and hand. Historical acquisition paths never become live sources."""
from migrate19 import *
import numpy as np
def plus(g):return WORK/'Harvest/Parts'/g
def snapshot(g):
    folders=[take(g),plus(g)]
    view=allpaths(g,OW)
    expected={k:set(rows)for k,rows in view.items()}
    expected['animation'].update(tactics(g,OW));expected['static'].update(extra(g,OW))
    data={};where={}
    for p in folders:
        require(not load(p/'issues.json'),load(p/'issues.json'))
        for stem in (['models','motion','sounds']if p==take(g)else ['models','motion']):
            d=load(p/(stem+'.json'))
            for label,x in d.items():
                group=({'motion':'animation','sounds':'sound'}[stem]if stem!='models'else 'rig'if x['type']=='rig'else 'static')
                n=x['asset'].removeprefix('/Game/Weapons/')
                require(label==key(n)and n in expected[group]and label not in where,label)
                expected[group].remove(n)
                require(sha(package(x['asset']))==x['package_sha']and sha(p/x['file'])==x['sha'],label)
                data.setdefault(stem,{})[label]=x;where[label]=p/x['file']
    require(not any(expected.values()),expected)
    return data,where
def freeze(g):
    doc,where=snapshot(g)
    meta,_=bindings(g);st=plan(g);anchor=st/rel(edition(g))
    require(not fresh(g).exists()and not edition(g).exists()and not anchor.exists(),g)
    for f in st.glob('**/*.npz'):
        require('Channels'not in f.parts,f)
    cfgfiles={}
    def dst(name):
        n=rel(fresh(g)/name);p=st/n;p.parent.mkdir(exist_ok=True,parents=True)
        require(not p.exists()and p.resolve()==p,p)
        return n,p
    def transfer(src,out):
        n,p=dst(out);h=sha(src);savecopy(src,p,h);cfgfiles[n]=h;return n
    rigs=doc['models'];raw=doc['motion'];waves=doc.get('sounds',{})
    for label,t in rigs.items():
        if t['type']=='rig':require(len(t['bones'])>=8 and t['slots']and t['lods']>0,label)
        else:require(t['triangles']>0 and t['slots'],label)
        t['file']=transfer(where[label],('Hosts/'if t['type']=='rig'else 'Parts/')+label+'.fbx')
    for label,t in waves.items():t['file']=transfer(where[label],'Audio/'+label+'.wav')
    shared={}
    for owner in ('HG01','HG05'):
        if owner==g:continue
        if owner=='HG05'and g!='HG06':continue
        ctrl=edition(owner);ctrl=ctrl if ctrl.exists()else plan(owner)/rel(ctrl)
        d=load(ctrl)['release']
        for label,t in d['waves'].items():
            p=t['asset']
            if not (('/'+AKIMBO+'/Audio/'in p and g<'HG05')or ('/'+REVOLVERS+'/Audio/'in p and g=='HG06')or('/PistolSharedAudio20261002/'in p and g in ('HG02','HG04','HG06'))):continue
            require(sha(package(p))==t['package_sha']and label not in waves,label);waves[label]=t;cfgfiles[t['file']]=t['sha']
        if g=='HG06'and owner=='HG05':
            for label,t in d['animations'].items():
                if not t['asset'].startswith('/Game/Weapons/DanWesson715/'):continue
                shared[t['asset']]=dict(owner=owner,source=t['file'],sha=d['sources'][t['file']],skeleton=t['skeleton'])
            require(len(shared)>=90,g)
    if g=='HG01':
        for label,t in load(AKM)['release']['waves'].items():
            if label not in ('S_AKM_DryClick','S_AKM_CriticalHit'):continue
            waves[label]=t;cfgfiles[t['file']]=t['sha']
    for n,h in meta['icons'].items():cfgfiles[h]=sha(actual(h))
    for label,t in raw.items():
        require(t['keys']>=1 and t['rate']>0,label)
        if t['body']:require(t['bones']==len(rigs[t['body']]['bones'])and t['skeleton']==rigs[t['body']]['skeleton'],label)
        else:require(len(t['track_names'])==t['bones'],label)
        a=np.fromfile(where[label],dtype='<f4').reshape(t['keys'],t['bones'],10)
        require(np.isfinite(a).all()and abs(np.linalg.norm(a[:,:,3:7],axis=2)-1.).max()<.0002,label)
    for label,t in raw.items():
        a=np.fromfile(where[label],dtype='<f4').reshape(t['keys'],t['bones'],10)
        bits=a.view('<u4');ids=np.flatnonzero(np.any(bits!=bits[0],axis=(0,2))).astype('<i4')
        n,p=dst('Channels/'+label+'.npz')
        with p.open('xb')as f:np.savez_compressed(f,reference=a[0],varying=ids,keyed=a[:,ids,:])
        cfgfiles[n]=sha(p);t['file']=n;t['pose']=t.pop('sha')
    cfg=dict(gun=GUN[g],rigs=rigs,bones={n:t['bones']for n,t in rigs.items()if t['type']=='rig'},animations=raw,waves=waves,
        icons=meta['icons'],bindings=meta['paths'],options=meta['options'],shared=meta['profiles'],sources=cfgfiles)
    cfg['reimport']={t['asset']:t['file']for field in ('rigs','animations','waves')for t in cfg[field].values()}
    require(len(cfg['reimport'])==len(rigs)+len(raw)+len(waves),g)
    manifest=dict(group=g,batch=BATCH,release=cfg,records=meta,donor_tracks=shared,approved=rel(record(g)/'completed.json'),
       notes='First-person source layers, grip variants and compatibility exports are keyed by package. Preserve current native LODs, materials, notifies and the source-specific authoring branch.')
    if (work(g)/'migration.json').exists():manifest['author']=load(work(g)/'migration.json')
    anchor.parent.mkdir(parents=True,exist_ok=True);dump(anchor,manifest)
    print(now(),g,'staged',len(rigs),len(raw),len(waves),len(cfg['icons']),len(shared))
def run(g,b,live):
    require(not b.exists()and b.resolve()==b and b.is_relative_to(ROOT/'Work'),b)
    spec=load(edition(g)if live else plan(g)/rel(edition(g)))
    cfg=spec['release'];require(spec['group']==g and spec['batch']==BATCH,g)
    for n,h in cfg['sources'].items():
        p=actual(n)
        if not live and (plan(g)/n).exists():p=plan(g)/n
        elif not live and not p.exists()and any(actual(n).is_relative_to(fresh(ref)) for ref in GUN):
            donor=next(ref for ref in GUN if p.is_relative_to(fresh(ref)));p=plan(donor)/n
        require(plain(p)and (actual(n).is_relative_to(W/'PistolEditions')or actual(n).is_relative_to(RAW/'Icons')or actual(n).is_relative_to(W/'RifleEditions/AKM/Sound'))and (b/n).resolve()==b/n and (b/n).is_relative_to(b),n)
        savecopy(p,b/n,h)
    dump(b/'live.json',cfg);savecopy(HERE/'products19.py',b/'products19.py',sha(HERE/'products19.py'))
    savecopy(T/'Round16/mesh16.py',b/'mesh16.py',sha(T/'Round16/mesh16.py'))
    for target in ('motion','models'):
        cmd=[sys.executable,'-I','-B','-X','utf8','-u',str(b/'products19.py')]if target=='motion'else [str(BLENDER),'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','46','--python',str(b/'products19.py'),'--']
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
        if sys.argv[1]=='freeze':freeze(g)
        else:build(g,sys.argv[1])
