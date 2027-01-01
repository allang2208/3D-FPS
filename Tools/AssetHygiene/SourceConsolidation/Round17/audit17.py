"""Resolve live assets from current definitions, mounts and recorded consumers, never from a directory version alone."""
from r17 import *
SK={'AKM':{'factory':'AKMIntegration/SovietFab/RearGrip20260913/SK_AKM_MannyNative','firelance':'AKMIronSturgeon/R25/SK_AKM_FireLance_Base','aegis':'AKMBlackFalcon/R2/SK_AKM_BlackFalcon_FactoryIrons'},
    'A762':{'factory':'A762/Integrated20260920/SK_A762_Manny','rail':'A762/V2_20261209/EMRail/SK_A762_EMRail_Manny','amethyst':'A762/V2_20261209/Amethyst/SK_A762_Amethyst_Manny'}}
SIDES={'AKM':['AKMBlackFalcon/R3/SM_AKM_BlackFalcon_Exterior','AKMBlackFalcon/R6/GunShield/SM_AKM_GunShield_1P','AKMBlackFalcon/R6/GunShield/SM_AKM_GunShield_Arc','ExtMagContinuity20260919/SM_ExtMag_AKM40_Continuous','AttachmentFinish20260913/AKM/Meshes/SM_AKM_drum','AKMIronSturgeon/R25/SM_AKM_FireLance_Rotor',*[f'AKMIronSturgeon/KineticV2/SM_AKM_FireLance_{k}'for k in ('Breakthrough','JetPlume','MachCone','RefractSheath')]],
       'A762':['A762/Accessories05/Meshes/SM_A762_drum','A762/Accessories05/Meshes/SM_A762_ext_mag','A762/V2_20261209/Amethyst/VFX/SM_A762Amethyst_MuzzleFlash']}
def package(n):return UE/(n.split('.')[0].removeprefix('/Game/')+'.uasset')
def code(p):return p.read_text(encoding='utf-8-sig')
def public(p):return '/Game/'+p.relative_to(UE).with_suffix('').as_posix()
def list_assets(g):
    # Only valid, installed combinations. The other rifle's assets are pinned as consumers.
    result={}
    def bind(key,path):
        p=package('/Game/Weapons/'+path)
        require(plain(p)and p.is_file(),p)
        result[key]=public(p)
    for k,v in SK[g].items():bind('body/'+k,v)
    for v in SIDES[g]+['DroppedMagazines_20261218/SM_DropMag_'+g.lower()]:bind('model/'+Path(v).name,v)
    for b in range(3):
        for slot in range(1,3 if (g=='AKM' and b==2)or (g=='A762'and b!=2)else 2):
            for opt in ('RL','BL','FL'):
                p='TacticalDevices20260913/DirectFit20261219/SM_Direct_'+g+'_'+str(b)+'_'+str(slot)+'_'+opt
                if opt=='FL'and not(g=='AKM'and b==0):
                    p='TacticalDevices20260913/FL01_R3/Direct/SM_FL01_Direct_'+(('A762EM_'+str(slot))if g=='A762'and b==1 else 'Std')
                bind('device/%s/%s/%s'%(b,slot,opt),p)
    for rear in ('Balanced','StableAntiSlip','PhantomSL'):bind('rear/'+rear,'RearGripUGR2/Grips/SM_UGR2_'+rear)
    for cat,folder,names in [('front','CantedGrip_20261220',['KAG45M']),('front','ResonanceGrip_20261220',['HRX8M']),('front','VerticalGrips_20261220',['SVF4K','VGR90S']),('front','PrismHandstop_20261220',['PRX7H']),('muzzle','MuzzleBrakes_20261220',['KRS42','M73B']),('muzzle','Suppressors_20261220',['KESTREL9K','NT4S','VEX30M'])]:
        fam='Rifle' if cat=='muzzle'and g=='A762'else g
        for key in names:
            for suffix in (['','_BF']if g=='AKM'and cat=='front'and key!='HRX8M'else ['']):
                choices=list((OW/folder).rglob('SM_'+key+'_'+fam+suffix+'.uasset'))
                require(len(choices)==1,(key,choices));result[cat+'/'+key+suffix]=public(choices[0])
    for i in range(1,5):bind('suppressed/'+str(i),'RifleSuppressedAudio20261015/'+g+'/S_'+g+'_Suppressed_0'+str(i))
    for key,ref in [('normal','AKM/VideoAudio20260921/S_AKM_Fire'),('fallback','AKM/Audio/S_AKM_Fire'),('dry','AKM/Audio/S_AKM_DryClick'),('critical','AKM/Audio/S_AKM_CriticalHit')]:bind('sound/'+key,ref)
    for p in sorted(files(BANK/g)):result['motion/'+p.stem]=public(p)
    for p in sorted(files(BANK/'Audio')):result['mechanical/'+p.stem]=public(p)
    for name in load(HAND.parent/'source_index.json')['targets']:
        if ('/'+g+'/' in name or '_'+g+'_' in name)and name.startswith('/Game/Characters/'):result['hand/'+Path(name).name]=name
    for name in SK[g].values():require('/Game/Weapons/'+name in load(HAND.parent/'source_index.json')['targets'],name)
    require(len(set(p for k,p in result.items()if k.startswith('motion/')))==(36 if g=='AKM'else 34),g)
    require(len([k for k in result if k.startswith('mechanical/')])==47,g)
    for path in result.values():require(plain(package(path)),path)
    return result
def routes(g):
    s=ROOT/'Source/FPSGAME'
    checks={'first_person':C/'AKMMW19Assets.h','preload':C/'OwnedAKPreload.cpp','body':s/'Characters/FPSPlayerBodyEquipment.cpp','assembly':s/'Characters/FPSPlayerBodyWeaponAssembly.cpp','world_sound':s/'Characters/FPSPlayerBodyGunEffects.cpp','ai':s/'Monsters/UnknownHumanoidPresentation.cpp','ai_loadout':s/'Monsters/UnknownHumanoidLoadout.cpp','turret':s/'WorldGeneration/VillageTurretAudio.cpp','turret_stats':s/'WorldGeneration/VillageTurretWeaponStats.cpp','pickups':s/'UI/ColdSteelPickupWeapon.cpp','icons':s/'UI/ColdSteelWeaponIcons.cpp','drop':C/'WeaponMagazineDrop.cpp','normal':C/'LongGunAudio.cpp','quiet':C/'RifleSuppressedAudioAssets.h','loading':C/'LongGunReloadAudio.cpp','drum':C/'M4DrumVisual.cpp','direct':C/'RailLockAssets.h','hand':C/'RearGripStandardSRGI1.cpp','device':C/'TacticalDeviceComponent.cpp','resonance':C/'ResonanceGripR2.inl','slot':C/'PhantomRearGripVisual.cpp','foregrip':C/'VerticalGripAssets.h','scope':C/'LPVO1to6XAssets.h','muzzle':C/'MuzzleBrakeAssets.h','suppressor':C/'SuppressorAssets.h','view':C/'AKMSovietCalibration.h' if g=='AKM'else C/'A762WeaponAssets.h'}
    tokens={'first_person':['ue_akm','ue_a762','AKM_MW19_R1','FamilyFolder'],'preload':['SupportsDefinition','Saiga','AllClipNames','GripRefPath'],'body':['Weapon','AKM'],'assembly':['Weapon','AKM'],'world_sound':['LongGunAudio'],'ai':['Weapon','Gun'],'ai_loadout':['Weapon'],'turret':['LongGunAudio::Resolve','ReloadCues'],'turret_stats':['LongGunAudio'],'pickups':['AKMBodyExterior::Apply','A762EMRail::Apply'],'icons':['Weapon'],'drop':['bMW19AKM','ue_a762'],'normal':['AKM/VideoAudio20260921/S_AKM_Fire','SupportsDefinition'],'quiet':['ue_'+g.lower()],'loading':['AKMMW19Assets','Saiga12K'],'drum':['A762Attachments::Configure','AKMAttachment::Configure','SM_ExtMag_AKM40_Continuous'],'direct':['ue_'+g.lower()],'hand':['SM_UGR2_Balanced',g],'device':['RailLockAssets::Mesh',g],'resonance':['ue_akm','ue_a762'],'slot':['IsStandardizedForHost'],'foregrip':[g],'scope':['SM_VX16_','Picatinny'],'muzzle':['Rifle'],'suppressor':['Rifle'],'view':[g]}
    refs={}
    for tag,p in checks.items():
        data=code(p);lines=data.splitlines()
        hits={token:next((i+1 for i,v in enumerate(lines)if token in v),None)for token in tokens[tag]}
        require(all(hits.values()),(tag,p,hits))
        refs[tag]=dict(source=rel(p),sha=sha(p),lines=hits)
    return refs
def gun_data(g):
    config=load(RAW/'gunsmith.json');definition='ue_'+g.lower()
    w=next(v for v in config['weapons']if v['id']==definition)
    item=load(RAW/'items.json')[definition]
    require(item['weaponTypeTag']=='突击步枪'and len(w['allowed'])==9 and len(w['options']['body'])==3,definition)
    options={slot:[row['id']for row in w['options'].get(slot.removesuffix('_secondary'),[])]+[v['id']for v in config['common_options'].get(slot.removesuffix('_secondary'),[])]for slot in w['allowed']}
    require(all(options.values()),options)
    return dict(item=item,weapon=w,options=options,common_options=config['common_options'])
def check(g):
    vals=list_assets(g);links=routes(g);data=gun_data(g)
    print(g,len(vals),len(links),list(data['options']),flush=True)
    return vals,links,data
if __name__=='__main__':check(sys.argv[1])
