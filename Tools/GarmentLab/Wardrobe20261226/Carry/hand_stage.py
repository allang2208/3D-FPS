from hand_base import *
version=os.environ.get('HAND_TRIAL','R1')
if not version.startswith('R')or not version[1:].isdigit():raise ValueError(version)
trial=root/version
host=trial/'Host'
jobs=read(root/'jobs.json')
# LOD0 is the level forced by the inventory studio. Preserve imported source,
# classify each object independently and reserve the most geometry for laces, buckles and fingers.
budgets={
'ue_simple_sling_bag':(131000,56200,22800,10100),
'ue_expedition_backpack':(78100,32900,14000,6100),
'ue_pathfinder_backpack':(87600,35900,14200,6500),
'ue_leather_pants':(116000,45900,18500),
'ue_field_sweater':(62200,27800,12400),
'ue_ranger_feather_hat':(81200,37600,15900),
'ue_leather_boots':(51200,24500,11400),
'ue_modern_kevlar_vest':(50100,25200,9800),
'ue_modern_tactical_pants':(46300,21300,9300),
'ue_modern_tactical_gloves':(19000,10700,4900),
'ue_modern_tactical_boots':(45600,16400,3400),
'ue_blue_mage_hat':(39400,19200,8100),
'ue_blue_mage_robe':(69000,30400,13700),
'ue_blue_mage_pants':(30600,15200,7100),
'ue_blue_mage_gloves':(10900,6100,3100),
'ue_blue_mage_boots':(29300,15000,6400),
'ue_cargo_pants':(11500,5500,2400),
'ue_boots':(7300,3700,1640)}
def target(r):return host/'Content'/(r['ref'][6:]+'.uasset')
def result(r):return host/'Content'/(r.get('dest',r['ref'])[6:]+'.uasset')
def setup():
    if version in ('R1','R2','R3'):
        raise RuntimeError('Historical trial. Use a new version and an explicit selection file.')
    chosen={}
    for k,r in jobs.items():
        if version!='R1' and k not in read(hand/(version+'.json')):continue
        original=disk(r['ref'])
        if sha(original)!=r['source']or sha(Path(r['backup']))!=r['source']:raise RuntimeError('newer asset '+k)
        if r['kind']=='web':
            record=read(hand/'cut'/(k+'.json'))
            assert record['name']==r['name']and not record['inspect']
            for suffix in ('.rails','.json'):
                p=hand/'cut'/(k+suffix);q=src/version/(k+suffix)
                q.parent.mkdir(exist_ok=True,parents=True)
                if not q.exists():shutil.copyfile(p,q)
                assert sha(q)==sha(p)
            r.update(patch=str(src/version/(k+'.rails')),patch_sha=sha(src/version/(k+'.rails')))
            if version!='R1':
                r['dest']='/Game/Characters/BackpackFit20261024/Hand27/'+version+'/'+r['name']
                result(r).parent.mkdir(exist_ok=True,parents=True)
                assert result(r).resolve().is_relative_to(host.resolve())
        else:
            new=budgets[r['item']] if version=='R1'else read(hand/(version+'.json'))[k]
            r['budget']=new
            r['ratios']=[n/(r['original']['lods'][0]['tris'] if i==0 or version=='R1' else new[0])for i,n in enumerate(new)]
        f=target(r)
        if not f.resolve().is_relative_to(host.resolve()):raise RuntimeError('outside host '+k)
        f.parent.mkdir(exist_ok=True,parents=True)
        if not f.exists():shutil.copyfile(original,f)
        chosen[k]=r
    # Some legacy packages keep texture and material assets beside their SM.
    # Copy those direct dependencies, junction other read-only folders in the host launcher.
    parents=set(q for r in chosen.values()for q in target(r).relative_to(host/'Content').parents if str(q)!='.')
    for parent in parents:
        for f in (P/'Content'/parent).glob('*.uasset'):
            if f.name.startswith(('T_','MI_','M_','MF_','DA_','MPC_','PHYS_','SKEL_','ML_','PP_')):
                output=host/'Content'/parent/f.name
                if not output.exists():shutil.copyfile(f,output)
    save(trial/'jobs.json',chosen);save(src/version/'jobs.json',chosen)
    print('CARRY_HAND_STAGE',version,len(chosen))
if __name__=='__main__':setup()
