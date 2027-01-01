"""Map the current definitions to concrete consumers and immutable source receipts."""
from r18 import *
from seats18 import SEATS
SOURCE=ROOT/'Source/FPSGAME'
def bindings(g):
    gun=GID[g];extra=set();body=RIGS[g]
    def add(n):
        p=package(n);require(n.startswith('/Game/')and plain(p)and p.is_file(),n);extra.add(p)
        return public(p)
    v=load(RAW/'gunsmith.json');main=next(r for r in v['weapons']if r['id']==gun)
    item=load(RAW/'items.json')[gun]
    require(item['weaponTypeTag']=='突击步枪'and len(main['options']['body'])==3,g)
    options={}
    for slot in main['allowed']:
        key=slot.removesuffix('_secondary')
        rows=main['options'].get(key,[])+v['common_options'].get(key,[])
        require(rows,(g,slot));options[slot]=[r['id']for r in rows]
    icons={}
    for i,o in enumerate(main['options']['body']):
        label=gun if i==0 else gun+'_'+o['id']
        p=RAW/'Icons'/(label+'.png');require(plain(p),label);icons[label]=rel(p);extra.add(p)
    code_trace={}
    def pins(p,*tokens):
        lines=code(p).splitlines()
        hits={s:next((i for i,line in enumerate(lines,1)if s in line),0)for s in tokens}
        require(all(hits.values()),(p,hits));extra.add(p)
        code_trace[rel(p)]=dict(sha=sha(p),lines=hits)
    stem={'AR03':'M4FrostArcane','AR04':'HK416SilentHunter','AR05':'QBZ191Obsidian','AR06':'M16DawnVerdict','AR07':'ASH12Eclipse'}[g]
    pins(SOURCE/'Monsters/UnknownHumanoidLoadout.cpp','Guns.Weapon(Pair.Key)')
    pins(SOURCE/'Monsters/UnknownHumanoidPresentation.cpp','Item.Definition=Loadout.Weapon','AColdSteelPickup::AssembleWorldGun(Item','HeldGun->SetupAttachment')
    pins(SOURCE/'UI/ColdSteelPickupWeapon.cpp',gun,'AssembleWorldGun(Item','Installed(Item)',stem+'::Apply(')
    pins(SOURCE/'Characters/FPSPlayerBodyEquipment.cpp','Weapon')
    pins(SOURCE/'Characters/FPSPlayerBodyWeaponAssembly.cpp','Weapon')
    pins(SOURCE/'Characters/FPSPlayerBodyGunEffects.cpp','LongGunAudio')
    pins(SOURCE/'WorldGeneration/VillageTurretAudio.cpp','LongGunAudio::Resolve','ReloadCues')
    pins(SOURCE/'WorldGeneration/VillageTurretWeaponStats.cpp','LongGunAudio')
    pins(SOURCE/'UI/ColdSteelWeaponIcons.cpp','Weapon')
    pins(SOURCE/'Characters/FPSModularOutfitComponent.cpp','rig_profile','first_person_mode','PartMesh(Gloves')
    pins(C/'LegendaryIronSightAssets.h','FindForHost','ResolveADSPoints')
    pins(C/'M4FoldingSights.cpp','WPN_root','QBZ191Argent')
    pins(SOURCE/'FPSGAMECharacterViewmodel.cpp','ResolveADSPoints')
    pins(SOURCE/'FPSGAMECharacterFiring.cpp','ResolveADSPoints','RifleSuppressedVariants','ColdSteelEnchantmentCombat')
    pins(C/'WeaponMagazineDrop.cpp','DropMag')
    pins(C/'LongGunAudio.cpp',('M4A1MW19Assets::SupportsDefinition'if g<'AR06' else 'M16'if g=='AR06'else 'ASH12ShotAudio'))
    pins(C/'LongGunReloadAudio.cpp','M4A1MW19Assets' if g<'AR06'else 'M16'if g=='AR06'else 'ASH12')
    if g<'AR06':pins(C/'M4A1MW19Assets.h',gun,'FamilyFolder','FireSoundPath','FireLastSoundPath')
    else:pins(C/('M16MW19.h'if g=='AR06'else 'ASH12Oden.h'),'MW19'if g=='AR06'else 'Oden')
    pins(SOURCE/'FPSGAMECharacterProfile.cpp',stem)
    binds={'body/'+k0:add('/Game/Weapons/'+n)for k0,n in body.items()}
    for n in SEATS[g]:binds['magazine/'+Path(n).name]=add('/Game/Weapons/'+n)
    cfg=load(RAW/'modular_outfits.json')
    v10=set(load(HAND.parent/'source_index.json')['targets']);profiles={}
    for fam,obj in {'default':cfg,**cfg['body_variants']}.items():
        routes={}
        for tag,n in body.items():
            name='/Game/Weapons/'+n
            t=obj['profiles'][name+'.'+Path(n).name];rig=t['rig_profile']
            require(name in v10 and t['base'].split('.')[0]in v10,(fam,name,rig))
            routes[tag]=dict(rig=rig,base=add(t['base']))
            for kind in ('ue_field_gloves_black','ue_original_gloves'):
                route=obj['items'][kind]['rig_meshes'][rig]
                require('/BlackLeatherStitchWearV4/'in route if kind.endswith('black')else '/GloveCompanionDetail20260928/Tactical/'in route,route)
                routes[tag][kind]=add(route)
        profiles[fam]=routes
    require(len(profiles)>=2,g)
    accepted=load(ACCEPTED)
    locked={}
    for n,v in accepted['files'].items():
        if not n.startswith('Weapons/'+BANKS[g]+'/'):continue
        p=UE/n;require(sha(p)==v['sha256'].lower(),n);locked[public(p)]=sha(p);extra.add(p)
    require(len(locked)==(6 if g<'AR06'else 108 if g=='AR06'else 0),g)
    prior=[v['ue_path']for v in load(PLANA)['clips']if v['ue_path'].startswith('/Game/Weapons/'+BANKS[g]+'/')]
    require(set(prior)<=set(locked),(g,'slap branch'))
    if g=='AR04':
        p=W/'HK416MagTopSealFix_20261230/ue5_import_receipt.json';extra.add(p);r=load(p)
        assets={z['asset']:z for z in [*load(take(g)/'models.json').values(),*load(WORK/'Harvest/Seats/seats.json')[g].values()]}
        require(r['PASS']and len(r['static'])==len(r['skeletal'])==3,'HK416 six seals')
        for v in r['static'].values():
            live=assets[v['ue_path']];require(v['PASS']and v['lod_tris'][0]==live['triangles']and len(v['lod_tris'])==live['lods']and v['slots']==live['slots'],(v,live))
        for v in r['skeletal'].values():
            live=assets[v['ue_path']];require(v['PASS']and int(v['bones'].split('/')[0])==len(live['bones'])and int(v['morphs'].split('/')[0])==len(live['morphs'])and v['lods']==live['lods']and v['mats']==len(live['slots']),v)
    return dict(gun=gun,icons=icons,options=options,paths=binds,profiles=profiles,receipts=locked,slap_inputs=prior,code=code_trace,
        assets={rel(p):sha(p)for p in sorted(extra)},route='Equipped instance and AI loadout feed the same AssembleWorldGun function. The actual attachments follow Installed(Item).'),extra
if __name__=='__main__':
    for g in sys.argv[1:]:
        try:
            z,extra=bindings(g);print(g,len(extra),len(z['receipts']),len(z['slap_inputs']))
        except Exception as e:print(g,str(e)[:250])
