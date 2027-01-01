"""Partition by actual per-weapon producer and consumer records, never by stem alone."""
from r9 import *
from collections import Counter
import zlib
UE=F.parents[1]/'Content'
joint=D/'RifleMagazineGrip20260922/IndexClearanceV4'
master=D/'AKMA762GripTwist20260925'
a762=D/'A762Meshy20260920'
modern=F/'Weapons/AKM_MW19_20261218/Game_R1/Receipts/tracks_manifest.json'
def historical():
    a=load(a762/'Integration/authoring.json')['animations']
    b=load(a762/'Accessories05/animations.json')
    return {**{'base/'+k:v for k,v in a.items()},**{'grips/'+k:v for k,v in b.items()}}
def donors():
    return {Path(row['source']).relative_to(D).as_posix() for row in historical().values()}
def groups():
    holds=donors()
    require(len(holds)==46,len(holds))
    active=load(modern)['weapons']
    bank=UE/'Weapons/AKM_MW19_R1'
    links={}
    for gun in ('AKM','A762'):
        fields=active[gun]
        require(gun in fields['mesh'],gun)
        items=fields['clips']+fields['grips']
        expected={row['asset_name'] for row in items}
        paths=list((bank/gun).rglob('*.uasset'))
        require(expected<={p.stem for p in paths} and all(p.stem.startswith('A_'+gun+'_MW19_') for p in paths),gun)
        links[gun]=dict(skeleton=fields['skeleton'],mesh=fields['mesh'],bank={p.relative_to(UE).as_posix():sha(p) for p in paths},
                        additional=sorted({p.stem for p in paths}-expected),base=len(expected))
    require(links['AKM']['skeleton']==links['A762']['skeleton'] and links['AKM']['mesh']!=links['A762']['mesh'],'bank identity')
    metadata=load(joint/'sources.json')
    track=load(master/'authoring4.json')
    install=load(master/'install4_receipt.json')
    require(len(track)==len(metadata['animations'])==30,'source listing')
    pairs={}
    for x in metadata['animations']:
        gun=x['gun']
        key='/'.join(x[t] for t in ['gun','magazine','family','clip'])
        desc=track[key]
        expected=Path(x['asset']).name
        require(desc['asset']==install[key]['asset']==x['asset'] and expected.startswith('A_'+gun+'_'),key)
        path=master/'v4'/Path(key).parent/(expected+'.blend')
        require(Path(desc['blend'])==path and Path(desc['source_blend'])==joint/Path(key).parent/path.name,key)
        require(Path(desc['fbx'])==Path(install[key]['source'])==path.with_suffix('.fbx'),key)
        pairs[key]=dict(target=x['asset'],blend=path.relative_to(D).as_posix(),donor=sha(Path(desc['source_blend'])),
                        fbx=sha(path.with_suffix('.fbx')),thumb=desc['thumb_target'],fps=desc['fps'])
        if gun=='A762':pairs[key]['original']=sha(path)
    require(Counter(k.split('/')[0] for k in pairs)=={'AKM':20,'A762':10},'thumb variants')
    return dict(bindings=links,v4=pairs,a762_sources={s:sha(D/s) for s in sorted(holds)},consumer_map=historical())
def materials():
    chosen={}
    def own(root,s,prefix):
        for p in files(root/s):
            if '__pycache__' not in p.parts:chosen[prefix+'/'+p.relative_to(root).as_posix()]=p
    for p in ('Integration/authoring.json','Integration/author_a762.py','Accessories05/animations.json','Accessories05/sources.json','Accessories05/author_animations.py'):
        own(D,'A762Meshy20260920/'+p,'SourceAssets')
    for p in donors():own(D,p,'SourceAssets')
    for v in load(joint/'sources.json')['meshes'].values():
        for path in v['source']:own(D,Path(path).relative_to(D),'SourceAssets')
    for p in (D/LIB/'Editions').glob('*.json'):
        plan=load(p)
        for rel,pr in plan.get('sources',{}).items():
            if 'SourceAssets/'+rel not in chosen or not pr.get('recipe'):continue
            own(D,pr['recipe'],'SourceAssets')
            doc=json.loads(zlib.decompress((D/pr['recipe']).read_bytes()))
            for _,im,_,_ in doc['images']:own(D,im,'SourceAssets')
            for link in pr.get('dependencies',[]):own(D,plan['shared'][link]['source'],'SourceAssets')
    return chosen
if __name__=='__main__':
    state=groups()
    print(now(),len(state['a762_sources']),len(state['consumer_map']),{g:len(x['bank']) for g,x in state['bindings'].items()})
    if sys.argv[1]=='protect':
        backup=materials()
        print('Inputs',len(backup),sum(p.stat().st_size for p in backup.values()))
        dump(REC/'routes-before.json',state)
        archive('Donors','Inputs',backup)
    if sys.argv[1]=='complete':
        require(state==load(REC/'routes-before.json'),'changed routes or donor data')
        for key in ('Donors','Optics'):
            cert=load(REC/key/'inputs-verified.json')
            require(cert==load(NAS/key/'inputs-verified.json') and sha(NAS/key/'inputs-manifest.json')==cert['manifestSHA256']==sha(REC/key/'inputs-manifest.json'),key)
            require(Path(cert['archive']).stat().st_size==cert['stored'],key)
            for rel,row in load(REC/key/'inputs-manifest.json').items():
                p=Path(row['path'])
                require(plain(p) and sha(Path(str(p)+row['stream']))==row['sha256'],rel)
                if not row['stream']:require(all(row[k]==v for k,v in ident(p).items()),rel)
            print(key,cert['files'],'unchanged')
        for g in GROUPS:
            doc=load(REC/g/'index.json')
            require(not(set(doc['sources'])&donors()) and all(selected(g,n)for n in doc['sources']),g)
            require(sha(base(g)/indexfile(g))==sha(REC/g/'index.json'),g)
            require(set(doc['sources'])==set(load(REC/g/'quarantine.json')),g)
            for rel,desc in doc['sources'].items():
                require(sha(base(g)/rel)==desc['sha256'],rel)
        print('All four live indexes, donor inputs, split weapon branches and per-file releases match')
        dump(REC/'routes-after.json',state)
