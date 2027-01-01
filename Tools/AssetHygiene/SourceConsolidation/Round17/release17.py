"""Resolve final controller inputs and rebuild the active model, animation, audio and icon products."""
from build17 import *
import numpy as np
from fittings17 import specs
from current762 import keep,dual_spec,PART,INDEX
from parts_build762 import contracts
from materials762 import IMP,MAP
def collect(g):
    rec=record(g);prior=baseline(g);stage=plan(g)
    meta=load(rec/'connections.json');cap=WORK/g/'Capture'
    require(not fresh(g).exists() and not(stage/rel(edition(g))).exists(),g)
    clean=stage/rel(fresh(g));require(not clean.exists(),clean)
    for p in cap.glob('*-error.json'):raise RuntimeError(load(p))
    raw=load(cap/'motion.json');models=load(cap/'models.json');sounds=load(cap/'sounds.json')
    require(len(raw)==(36 if g=='AKM'else 34)and len(models)==len(SK[g])+len(SIDES[g])+1 and len(sounds)==(53 if g=='AKM'else 8),'partial capture')
    if g=='AKM':sounds.update(load(cap/'fallback.json'))
    ref=load(MW/'tracks_manifest.json')['weapons'][g];bones=ref['bone_names']
    require(set(raw)=={p.stem for p in files(BANK/g)},'animation set')
    for dset in (models,sounds,raw):
        for name,v in dset.items():
            p=package(v['asset']);n=rel(p)
            require(prior[n]['sha256']==sha(p)==v['package_sha']and sha(cap/v['file'])==v['sha'],p)
    for name,item in models.items():
        if item['type']=='rig':
            require(item['skeleton']==ref['skeleton'] and item['bones']==bones and item['lods']>=1,(name,len(item['bones']),len(bones),item['skeleton']))
        else:require(item['triangles']>0 and item['slots'],name)
    for row in ref['clips']+ref['grips']:
        v=raw[row['asset_name']]
        require(v['asset']==row['ue_path'] and v['keys']==row['frames'] and v['skeleton']==ref['skeleton'],(v,row))
    by_asset={row['asset_name']for row in ref['clips']+ref['grips']}
    require((set(raw)-by_asset)==({'A_AKM_MW19_firelance_hit','A_AKM_MW19_firelance_miss'}if g=='AKM'else set()),g)
    for key in set(raw)-by_asset:
        row=raw[key]
        require(key in code(C/'AKMMW19Assets.h') and row['keys']>1 and row['skeleton']==ref['skeleton'],key)
    if g=='AKM':require(set(p.stem for p in files(BANK/'Audio'))<=set(sounds),'handling')
    dest={}
    def register(q,src=None):
        if src is None:src=fresh(g)/q.relative_to(clean)
        h=sha(q);n=rel(src)
        dest[n]=h;return n
    def copy(p,out):
        q=clean/out;savecopy(p,q,sha(p));return register(q)
    for name,v in raw.items():
        p=cap/v['file'];data=np.fromfile(p,dtype='<f4').reshape(v['keys'],len(bones),10)
        require(np.isfinite(data).all()and abs(np.linalg.norm(data[:,:,3:7],axis=2)-1.).max()<.0002,name)
        bits=data.view('<u4')
        ids=np.flatnonzero(np.any(bits!=bits[0],axis=(0,2))).astype('<i4')
        q=clean/'Channels'/(name+'.npz');q.parent.mkdir(parents=True,exist_ok=True)
        np.savez_compressed(q,reference=data[0],varying=ids,keyed=data[:,ids,:])
        v['pose']=v.pop('sha');v['file']=register(q)
    refs={}
    for name,v in models.items():
        v['file']=copy(cap/v['file'],'Mesh/'+name+'.fbx')
    for name,v in sounds.items():
        p=cap/v['file']
        candidates=[Path(t['path'])for t in prior.values() if not t['stream']and Path(t['path']).name==v['file']and t['sha256']==v['sha']]
        if g=='A762'and name.startswith('S_AKM_'):
            other=load(edition('AKM'))['release']['waves'][name]
            require(v['sha']==other['sha'],name);v['file']=register(actual(other['file']),actual(other['file']))
        elif candidates:v['file']=register(candidates[0],candidates[0])
        else:v['file']=copy(p,'Sound/'+p.name)
    if g=='AKM':
        for p in sorted((D/'RifleSuppressedAudio20261015/AKM').glob('*.wav')):
            require(sha(p)==prior[rel(p)]['sha256'],p)
            q=OW/'RifleSuppressedAudio20261015/AKM'/(p.stem+'.uasset')
            require(sha(q)==prior[rel(q)]['sha256'],q)
            sounds[p.stem]=dict(asset=public(q),file=register(p,p),sha=sha(p),package_sha=sha(q))
    else:
        prior_akm=load(edition('AKM'))['release']['waves']
        for key,v in prior_akm.items():
            if '/AKM_MW19_R1/Audio/' in v['asset'] or key=='S_AKM_Fire_Fallback':
                q=actual(v['file']);require(sha(q)==v['sha']and sha(package(v['asset']))==v['package_sha'],q)
                register(q,q);sounds[key]=v
    for name,n in meta['icons'].items():
        require(sha(actual(n))==prior[n]['sha256'],n);register(actual(n),actual(n))
    routes=load(rec/'shared.json')
    # Old import filenames are package metadata. Turn every affected live asset into an
    # explicit current source mapping instead of guessing a file by its basename.
    by_package={rel(package(t['asset'])):t['file']for t in [*models.values(),*sounds.values(),*raw.values()]}
    referenced={rel(package(v)) for v in meta['assets'].values()}
    missing={n for n,p,state in load(rec/'import-data.json')if state!='import'and n in referenced}
    if g=='A762':
        v10=set(load(HAND.parent/'source_index.json')['targets'])
        arms=PART/'Accessories05/Exports/SK_A762_Manny.fbx'
        for name in missing-set(by_package):
            require('/Characters/'in name and public(actual(name))in v10 and name in {rel(package(v))for key,v in meta['assets'].items()if key.startswith('hand/')},name)
            require(sha(arms)==prior[rel(arms)]['sha256'],arms)
            by_package[name]=dict(base=rel(arms),hand_master=rel(HAND/'Hands_V10.blend'),version=rel(HAND.parent/'source_index.json'),mode='V10 assembly, never use the old FBX alone')
    require(missing<=set(by_package),sorted(missing-set(by_package)))
    routes_map={n:by_package[n]for n in sorted(missing)}
    print('historical import strings with current sources:',len(routes_map))
    release=dict(gun=g,reimport=routes_map,shared={n:routes[n]for n in ('paths','irons','profiles','aim')},rigs=models,bones=bones,animations=raw,waves=sounds,icons=meta['icons'],bindings=meta['assets'],options=meta['definition']['options'],sources=dest)
    anchor=stage/rel(edition(g));anchor.parent.mkdir(parents=True,exist_ok=True)
    independent={}
    if g=='A762':
        spec,refs=contracts()
        require(refs==load(rec/'parts-refs.json'),g)
        independent=dict(mounts={rel(p):sha(stage/rel(p))for p in (IMP,MAP)},rig_reference=keep(dual_spec()),parts=spec,parts_exports=refs,reload_index=rel(INDEX),hands={n:prior[n]['sha256']for n in prior if n.startswith(rel(HAND)+'/')or n in (rel(HAND.parent/'source_index.json'),rel(PART/'Accessories05/Exports/SK_A762_Manny.fbx'))})
    dump(anchor,dict(gun=g,batch=BATCH,**independent,authoring=inputs(g),fittings=specs(g),stock=load(WORK/g/"StockTrial/inputs.json") if g=="AKM" else {},release=release,consumers=meta['code'],handoff=rel(record(g)/'completed.json'),
                     approved='AKM and A762 have separate MW19 bodies, handling keys and attachment mounts; the common handling bank is registered once.'))
    print(now(),g,'published inputs staged',len(dest),len(raw),len(sounds),len(models))
def run(g,b,live):
    require(not b.exists()and b.resolve()==b and b.is_relative_to(ROOT/'Work'),b)
    spec=load(edition(g) if live else plan(g)/rel(edition(g)))
    cfg=spec['release'];require(spec['batch']==BATCH and spec['gun']==g,g)
    for n,h in cfg['sources'].items():
        q=plan(g)/n if not live and (plan(g)/n).exists()else actual(n)
        require(plain(q)and n.startswith(('FData/ArtProduction/SourceAssets/','FData/Content/ColdSteelData/Icons/','SourceAssets/'))and not any(x in n for x in ('/Work/','/trash/','RetiredSources','Before/','/Backup_')),n)
        savecopy(q,b/n,h)
    dump(b/'live.json',cfg);savecopy(HERE/'products17.py',b/'products17.py',sha(HERE/'products17.py'))
    savecopy(T/'Round16/mesh16.py',b/'mesh16.py',sha(T/'Round16/mesh16.py'))
    for target in ('motion','models'):
        cmd=[sys.executable,'-I','-B','-X','utf8','-u',str(b/'products17.py')]if target=='motion'else [str(BLENDER),'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','46','--python',str(b/'products17.py'),'--']
        with (b/(target+'.log')).open('xb')as f:
            proc=subprocess.run(cmd+[target,str(b)],cwd=b,env=dict(os.environ,PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1'),stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        if proc.returncode:print((b/(target+'.log')).read_text(encoding='utf8',errors='replace')[-950:]);raise RuntimeError(proc.returncode)
        observed=load(b/(target+'-reads.json'))
        require(not observed['denied']and {k.lower()for k in cfg['sources']}<=set(observed['paths']),target)
    for n,h in cfg['sources'].items():require(sha(b/n)==h,n)
    return {k:load(b/(k+'.json'))for k in ('motion','models')}
def verify(g,label):
    r=record(g);b=WORK/g/label;report=run(g,b,label=='Live')
    if label=='Live':require(load(r/'Draft.json')==report,'current inputs differ')
    dump(r/(label+'.json'),report);dump(r/(label+'-files.json'),sign(b))
    print(now(),g,label,'generated',len(report['models']),len(report['motion']['animations']),len(report['motion']['audio']))
if __name__=='__main__':
    g,label=sys.argv[1:3]
    if label=='collect':collect(g)
    elif label in ('Draft','Live'):verify(g,label)
    else:raise ValueError(label)
