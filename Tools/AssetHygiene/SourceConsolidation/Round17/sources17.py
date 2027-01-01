from audit17 import *
from scenes import Scene,parse,blocks
def extra_assets(g):
    physical={};add=lambda key,path:physical.update({key:'/Game/Weapons/'+path})
    add('optic/LPVO','LPVO1to6X_20261223/Meshes/SM_VX16_Picatinny');add('optic/ring','LPVO1to6X_20261223/Meshes/SM_VX16_ZoomRing')
    add('optic/px20','PrismScope2X_20261223/Meshes/SM_PX20_Picatinny')
    add('optic/hx10','Holographic_20261223/SteppedR5/SM_HX10_'+('AKM_R5'if g=='AKM'else'Picatinny_R5_A762'))
    add('optic/rd01','PanoramicRedDot_20261220/Meshes/SM_RD01_Picatinny')
    add('optic/thermal','ThermalScope_20261223/Meshes/SM_TX800R_Picatinny')
    add('optic/kv','KVScope20261019/SM_KVScope_Common')
    add('optic/pso','PSO1Russian20260923/'+g+'/SM_PSO1_'+g)
    add('stock/legendary','LegendaryStock20261006/Fitted/SM_TacticalStock_'+g)
    if g=='AKM':
        add('optic/hx10_lance','Holographic_20261223/SteppedR5/SM_HX10_Picatinny_R5_Ridge')
        add('optic/pso_lance','AKMIronSturgeon/R19/SM_AKM_RedRidge_PSO1')
        add('stock/wood','AKMIronSturgeon/R15/SM_AKM_RedRidge_FactoryWoodStock')
        for p in (OW/'AKMIronSturgeon/R23/Stocks').glob('SM_*.uasset'):physical['stock/'+p.stem]=public(p)
    fam='AKM' if g=='AKM'else 'M4'
    for role,path in [('skeleton','ReferenceStock5080/'+('AKM/'if g=='AKM'else '')+'SM_SkeletonStock'),('core','CoreStock20260914/Meshy0914005605/'+fam+'/SM_CoreStock'),('qr','QRPerformanceStock/Meshy20260913/'+fam+'/SM_PerformanceStock'),('tactical','TacticalTelescopicStock20260914/'+fam+'/SM_TacticalTelescopicStock')]:
        add('stock/'+role,path)
    for b in range(3):
        for slot in range(1,3 if (g=='AKM'and b==2)or(g=='A762'and b!=2)else 2):
            add('shield/%s/%s'%(b,slot),'TacticalDevices20260913/SD01_R2/Meshes/SM_SD01_'+g+'_'+str(b)+'_'+str(slot))
    add('tactical/smart','G18/Pulse18_20261229/MarkerLauncher/SM_P18_MarkerLauncher')
    for k0,n in list(physical.items()):
        if not package(n).exists():
            same=list(OW.rglob(Path(n).name+'.uasset'))
            require(len(same)==1,(k0,n,same))
            physical[k0]=public(same[0])
    return physical
def primary(g):
    if g=='AKM':
        return {'GripReference':D/'AKMGripReturn20260911/Baked/prism/A_AKM_prism_drum_reload.blend',
           'Aegis':W/'AKMCrystalShield_20261224/Model_R1/AKM_Aegis74MC_BakedGameMaster.blend',
           'AegisEditable':W/'AKMCrystalShield_20261224/Model_R1/AKM_Aegis74MC_Production_Master.blend',
           'Arc':W/'AKMBlackFalcon/R6/GunShield/AKM_GunShield_R62_Master.blend',
           'Receiver':D/'AKMSoviet20260911/AKM_Soviet_Editable.blend',
           'ForeEnd':W/'AKMBlackFalcon/R6/Body/AKM_BlackFalcon_R6_Master.blend',
           'Magazine':LIBRARY/'ReloadFit_20261229/AKM40_Fit.blend'}
    result={}
    for role,folder in [('Factory','A762V2_20261209'),('EmRail','A762EMRail_20261209'),('Amethyst','A762Amethyst_20261209'),('Magazines','A762MagsV2_20261209')]:
        for p in (P/folder).rglob('*.blend'):
            if 'Before'not in p.parts and p.name!='A762_V2_Sights_Calibrated.blend':result[role+'_'+p.stem]=p
    return result
def scenes(g):
    maps={};deps={}
    for label,p in primary(g).items():
        require(plain(p),p);meta=parse(Scene(p))
        row=maps[label]=dict(source=rel(p),sha=sha(p),actions=len(meta['actions']),links={})
        for path in meta['libraries']+[v[2] for v in meta['external']]:
            t=(p.parent/path[2:]).resolve()if path.startswith('//')else Path(path)
            require(t.is_absolute()and t.is_file(),(p,t))
            physical=t
            if t.name=='RIG_AssaultRifle.blend':
                reg=load(ED/'AKMCoreCollection_20261231.json')
                physical=D/reg['shared'][t.relative_to(D).as_posix()]['source']
            if t.name=='RIG_UE5_Manny.blend':
                for key,v in load(ED/'AKMCoreCollection_20261231.json')['shared'].items():
                    if key.endswith('.TGA'):deps[rel(D/key)]=D/v['source']
            deps[rel(t)]=physical
            row['links'][path]=rel(t)
    return maps,deps
def protected(g):
    vals,links,definition=check(g)
    vals.update(extra_assets(g))
    doc=load(PREVIOUS/'links-after.json')
    addons=[C/n for n in ('HolographicOpticAssets.cpp','PSO1AttachmentAssets.h','SmartMarkerLauncher.h','SecondaryShield.h','SkeletonStockVisual.cpp','LegendaryTacticalStock.h','AKMAttachmentVisual.h','A762Attachments.h','RifleSuppressedAudioAssets.h','A762EMRail.cpp','A762AmethystComponent.cpp','AKMFireLanceKineticComponent.cpp','AKMGunShieldComponent.cpp','AKMFireLanceRotorComponent.cpp')]
    support={*map(package,vals.values()),*[actual(r['source'])for r in links.values()],*addons}
    for q in [HAND.parent/'source_index.json',HAND.parent/'Results.json',ROOT/'Docs/Weapons/quick-melee-publication-20260919.md',T/'Round14.md',T/'Round15.md',T/'Round16.md',D/'ExtMagPattern20260919/export_tangents.py',D/'ExtMagPattern20260919/parameters.json',D/'ExtMagContinuity20260919/AKM_ExtMag_Continuous_Editable.blend']:
        support.add(q)
    support.update(files(OW/'RifleSuppressedAudio20261015'/g))
    if g=='AKM':
        support.update(files(D/'RifleSuppressedAudio20261015/AKM'))
        support.update(files(W/'AKMIronSturgeon/Meshy_EmberRailgun_20261223/ReleaseSeal20261229'))
        support.update([W/'PSO1_20261223/OcularR3/FBX/SM_AKM_RedRidge_PSO1.fbx',U/'SecondaryShield_20261227/Game_R1/import_sd01.py'])
    else:
        for p in (R11/'preserved.json',LIBRARY/'Game_R1/Receipts/ue_audit_report.json'):support.add(p)
    icons={}
    for q in sorted((RAW/'Icons').glob('ue_'+g.lower()+'*.png')):
        if q.stem=='ue_'+g.lower() or any(q.stem.endswith('_'+a['id'])for a in definition['weapon']['options']['body']):
            support.add(q);icons[q.stem]=rel(q)
    require(len(icons)==3,icons)
    require(len([x for x in vals if x.startswith('device/')])==(12 if g=='AKM'else 15),g)
    for ref in doc['svd_inputs']['readers']:support.add(D/ref)
    for dep in ('reference_poses.json','fitted_contact.json'):
        q=D/'A762RightCharge20260922'/dep;require(sha(q)==doc['svd_inputs']['contacts'][dep],q);support.add(q)
    maps,deps=scenes(g)
    support.update(primary(g).values());support.update(deps.values())
    for p in support:require(plain(p)and p.is_file(),p)
    return support,dict(assets=vals,code=links,definition=definition,icons=icons,masters=maps,shared={key:rel(p)for key,p in deps.items()},
         level='asset bindings and offline production only',svd=doc['svd_inputs']['contacts'],donors=doc['rifles']['a762_sources'],consumer_map=doc['rifles']['consumer_map'])
def baseline(g):
    a=receipt(g);b=receipt(g,'inputs-')
    require(not set(a)&set(b),'input overlap')
    return {**a,**b}
def extra(g):
    original=receipt(g);support,doc=protected(g)
    more={rel(p):p for p in support if rel(p)not in original}
    print('supplement',len(more),sum(p.stat().st_size for p in more.values()),len(doc['assets']),list(doc['masters']))
    if 'backup'in sys.argv:
        archive(g,'Inputs',more);dump(record(g)/'connections.json',doc)
if __name__=='__main__':extra(sys.argv[1])
