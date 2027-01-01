"""Prove direct and indirect consumers of the two A762 stages. No Blender/UE writes."""
from inputs14 import *
OLD=NINE
model=D/'A762Meshy20260920'
thumb=TWIST
joint=V4
left=SUPPORT
right=CHARGE
from collections import Counter
master=thumb
modern=F/'Weapons/AKM_MW19_20261218/Game_R1/Receipts/tracks_manifest.json'
def historical():
    a=load(model/'Integration/authoring.json')['animations']
    b=load(model/'Accessories05/animations.json')
    return {**{'base/'+k:v for k,v in a.items()},**{'grips/'+k:v for k,v in b.items()}}
def donors():
    return {Path(row['source']).relative_to(D).as_posix() for row in historical().values()}
def split_rifles():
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

contact_dir=ROOT/'Tools/Weapons/ReloadStages20260922'
families={'base','angled','vertical','canted','prism'}
def snapshot_svd():
    fit=load(right/'fitted_contact.json')
    refs=load(right/'reference_poses.json')
    handle=load(D/'SVDCompletion20260923/authoring.json')['charging_handle_root']
    hook=load(D/'SVDHandRepair20260923/inputs.json')['hook']
    require(Path(refs['A762']['source'])==left/'base/A_A762_reload_empty.blend',refs['A762']['source'])
    require(handle==hook['landmark'],'SVD handle location')
    matrix=[v[:] for v in fit['hand_in_root']]
    for i,d in enumerate((-.0358,-.1694,.075)):matrix[i][3]+=handle[i]-d
    error=max(abs(matrix[i][j]-hook['hand_in_root'][i][j])for i in range(4)for j in range(4))
    fingers={k:q for k,q in refs['ASH12']['samples']['140.4']['basis'].items()
             if k.endswith('_r') and k.startswith(('thumb','index','middle','ring','pinky'))}
    require(error<1e-6 and len(fingers)==19 and fingers==hook['finger_basis'],('SVD hook',error,len(fingers)))
    readers={}
    for f in ('SVDCompletion20260923/author_svd.py','SVDHandRepair20260923/prepare_inputs.py'):
        code=(D/f).read_text(encoding='utf-8')
        require(all('A762RightCharge20260922/'+n+'.json' in code for n in ('fitted_contact','reference_poses')),f)
        readers[f]=sha(D/f)
    return dict(readers=readers,matrix=matrix,max_error=error,finger_basis=fingers,landmark=handle,
        contacts={n:sha(right/n) for n in ('reference_poses.json','fitted_contact.json')})
def current_svd():
    track=load(F/'Weapons/SVD_MW19_GMod_20261222/Game_R1/tracks_manifest.json')
    records=track['clips']+track['grips']
    root=UE/'Weapons/SVD_MW19_20261223'
    fileset={p.stem:p for k in ('Animations','Grips') for p in files(root/k) if p.suffix=='.uasset'}
    require(set(fileset)=={n['asset_name'] for n in records} and len(fileset)==64,'SVD package membership')
    return dict(skeleton=track['skeleton'],mesh=track['mesh'],clips=len(track['clips']),grips=len(track['grips']),
                packages={p.relative_to(UE).as_posix():sha(p) for p in fileset.values()})
def reload_chain():
    sources=load(joint/'authoring.json')
    branch={}
    for role,folder,previous,side,window in [('support',left,joint/'A762/standard','_l',[254,440]),('charge',right,left,'_r',[270,402])]:
        rows=load(folder/'authoring.json')
        published=load(folder/'import_receipt.json')
        origin={x['family']:x for x in load(folder/'sources.json')['animations']}
        require(set(rows)==set(origin)==set(published)==families,role)
        for n,row in rows.items():
            ref=sources['A762/standard/'+n+'/reload_empty']
            original=previous/n/Path(row['blend']).name
            version=folder/n/original.name
            fbx=version.with_suffix('.fbx')
            package=UE/(row['asset'][6:]+'.uasset')
            require(row['asset']==ref['asset']==origin[n]['asset']==published[n]['asset'].split('.')[0],n)
            require(Path(row['original_blend'])==original and Path(row['blend'])==version and
                    Path(row['source'][0])==Path(origin[n]['source'][0])==original.with_suffix('.fbx'),n)
            require(Path(row['fbx'])==Path(published[n]['source'])==fbx and published[n]['saved'],fbx)
            require(row['fps']==row['rate']==120 and row['frames']==[0,515] and row['edit_frames']==window,n)
            require(len(row['changed_bones'])==27 and all(k.endswith(side) for k in row['changed_bones']) and not row['weights_changed'],n)
            if role=='support':require(row['magazine']=='standard_and_extended' and Path(ref['blend'])==original,original)
            branch[role+'/'+n]=dict(consumer=version.relative_to(D).as_posix(),input=original.relative_to(D).as_posix(),
                       fbx=sha(fbx),input_fbx=sha(original.with_suffix('.fbx')),asset=row['asset'],package=sha(package),
                       fps=row['fps'],frames=row['frames'],window=window,bones=row['changed_bones'])
    table=load(contact_dir/'akm_contact_sources.json')
    require(set(table)=={g+'/standard/base/'+c for g in ('A762','AKM') for c in ('reload','reload_empty')},'contact branches')
    for key,row in table.items():
        expected=right/'base/A_A762_reload_empty.blend' if key=='A762/standard/base/reload_empty' else Path(sources[key]['blend'])
        require(Path(row['source'])==expected and [x['frame'] for x in row['poses']]==list(range(120,271,2)),key)
    return dict(branches=branch,reader=sha(contact_dir/'read_akm_contacts.py'),contact_record=sha(contact_dir/'akm_contact_sources.json'),
                contacts={n:v['source'] for n,v in table.items()})
def state():
    rifles=split_rifles();svd=current_svd()
    require(rifles==load(OLD/'routes-after.json'),'AKM or A762 routing differs from ninth snapshot')
    require(svd['skeleton']==rifles['bindings']['A762']['skeleton'],'skeleton')
    doc=dict(rifles=rifles,svd=svd,svd_inputs=snapshot_svd(),reloads=reload_chain())
    print(now(),'linked inputs',len(rifles['a762_sources']),len(rifles['consumer_map']),'SVD',len(svd['packages']),doc['svd_inputs']['max_error'],'reloads',len(doc['reloads']['branches']),flush=True)
    return doc
def pin():
    before=state()
    require(before==load(HISTORY/'routes-after.json'),'protected map changed since Round 11')
    doc=load(V4/'authoring.json')
    for k,v in doc.items():
        require(k=='/'.join(v[a]for a in ('gun','magazine','family','clip')),k)
        require(v['recipe']=='staged-index-path-v3' and not v['weights_changed'],k)
        require(Path(v['blend'])==V4/Path(k).parent/(Path(v['asset']).name+'.blend'),k)
    require(len(doc)==30 and Counter(v['rate']for v in doc.values())=={120:28,240:2},'rate')
    before['v4_current']={k:dict(blend=sha(Path(v['blend'])),fbx=sha(Path(v['fbx'])),rate=v['rate'])for k,v in doc.items()}
    before['post_corrections']={p.relative_to(D).as_posix():sha(p) for path in (SUPPORT,CHARGE,TWIST/'v4') for p in files(path) if p.suffix.lower() in ('.blend','.fbx')}
    before['svd_transfer']={p.relative_to(D).as_posix():sha(p)for p in (SVD/'grasp_fit.json',REPAIR/'grasp_fit.json',V4/'selected_grasp.json',SRC/'fit_input.json')}
    before['potion']={p.name:sha(p) for p in list(POTION.glob('*.blend'))+[UE/'ColdSteelData/potion_use_motion.json']}
    return before
def check_after():
    current=pin()
    require(load(OUT/'links-before.json')==current,'A762, AKM, SVD or potion inputs changed')
    return current
if __name__=='__main__':
    if sys.argv[1]=='before':dump(OUT/'links-before.json',pin())
    elif sys.argv[1]=='after':dump(OUT/'links-after.json',check_after())
    else:pin()
