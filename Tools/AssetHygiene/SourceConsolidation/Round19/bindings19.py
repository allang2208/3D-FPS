"""Host, handedness, user equipment and shared sources are registered separately."""
from archive19 import *
SOURCE=ROOT/'Source/FPSGAME'
BLENDS=HAND.parent/'source_index.json'
AKM=D/LIB/'RifleEditions/AKM.json'
SHARE={
'HG01':'N9 与 Pit Viper 共用手部与部分动作定义。保留 AKM 空击、暴击声和四款手枪双持公用声音。',
'HG02':'左右手、混持和冲刺网格分列。保留与 M1911 共用的手部、动作接口及独立 N9 供体。',
'HG03':'保留 X13 R2、MW19 两套双持来源。脉动标记发射器供长枪共用。',
'HG04':'保留 R13 单持、R12 兼容动作与两套双持宿主。霰弹手炮模式和专用枪口分列。',
'HG05':'转轮骨架、装填器、音效和 RSH-12 使用的动作基准保留。六发与五发分开。',
'HG06':'Native715 使用 DW715 骨架与动作供体。本枪的五发、双动、分体握把及前握把拔枪独立。'}
FAMILYTODIR={'HG01':['M1911WeaponAssets.h','M1911SplitBolt.h','M1911DeadeyeBounty.h','NightjarAssets.h'],'HG02':['PitViper2011WeaponAssets.h','PitViperVenomBite.h','PitViper2011SICompensator.h','NightjarAssets.h'],
'HG03':['G18WeaponAssets.h','G18DualSpin.h','G18Pulse18.h','G18Feed.h','G18X13Audio.h','G18ReloadReturn.h'],
'HG04':['DesertEagleAssets.h','DesertEagleFerro.h','DesertEagleFerroReload.h','DesertEagleSovereignPyre.h'],
'HG05':['DanWesson715WeaponAssets.h','DanWesson715FittedParts.h','RevolverBasiliskFit.h','RSH12WeaponAssets.h'],
'HG06':['DanWesson715WeaponAssets.h','RSH12WeaponAssets.h','RSH12HeavyGrip.h','RevolverBasiliskFit.h','RSH12Presentation.cpp']}
def bindings(g):
    meta=metadata()[g];item=GID[g];extra=set();assets={};references={}
    def add(n):
        p=package(n);require(n.startswith('/Game/')and plain(p)and p.is_file(),n)
        extra.add(p);return public(p)
    def bind(p,*tokens):
        extra.add(p);lines=code(p).splitlines()
        hits={s:next((i for i,t in enumerate(lines,1)if s in t),0)for s in tokens}
        require(all(hits.values()),(p,hits))
        references[rel(p)]=dict(sha=sha(p),lines=hits)
    v=load(RAW/'gunsmith.json')
    config=next(r for r in v['weapons']if r['id']==item)
    opts={n:[z['id']for z in config['options'].get(n,[])+v['common_options'].get(n,[])]for n in config['allowed']}
    if config.get('pistol_grip_surface',{}).get('mesh'):
        grip=config['pistol_grip_surface']
        opts['reargrip']=[t['id']for t in v['pistol_grip_surface_options']+grip.get('exclusive_options',[])]
        assets['grip_surface']=add(grip['mesh'])
        bind(C/'PistolGripSurface.cpp','pistol_grip_surface_options','exclusive_options','Ferro')
    require(all(opts.values()),opts)
    icons={}
    for n in sorted((RAW/'Icons').glob(item+'*.png')):
        icons[n.stem]=rel(n);extra.add(n)
    require(item in icons,item)
    for t in (RAW/'Icons').rglob('*.png'):
        if any(s in t.stem.lower()for s in list(meta['branches'])[1:]):
            extra.add(t)
            icons[key(t.relative_to(RAW).as_posix())]=rel(t)
    bind(C/'DualAkimboMW19Assets.h',item,'SideDir','MeshPath','AnimationPath')
    bind(C/'PistolDualEquipment.cpp','DualAkimboMW19Assets','PistolFamily','LonePistolTwoHandAssets')
    bind(C/'OwnedPistolPreload.cpp','DualAkimboMW19Assets','IsDualPackage')
    bind(C/'PistolAudioAssets.h','SuppressedFor','M1911SuppressedWorld')
    bind(C/'PistolFamilyR3.h','UsesN9','Folder','DualRoot')
    bind(C/'LonePistolTwoHandAssets.h','DW715','M1911')
    bind(SOURCE/'Characters/FPSModularOutfitComponent.cpp','rig_profile','PartMesh(Gloves','first_person_mode')
    bind(SOURCE/'Monsters/UnknownHumanoidLoadout.cpp','Guns.Weapon(Pair.Key)')
    bind(SOURCE/'Monsters/UnknownHumanoidPresentation.cpp','AColdSteelPickup::AssembleWorldGun(Item','Loadout.Weapon')
    bind(SOURCE/'Characters/FPSPlayerBodyEquipment.cpp','IsDualWieldingPistols','DualPistols->Hand')
    bind(SOURCE/'WorldGeneration/VillageSmartTurret.cpp','ColdSteelWeaponStats::IsLongGun(Definition)')
    bind(SOURCE/'UI/ColdSteelWeaponIcons.cpp',item)
    bind(SOURCE/'UI/ColdSteelPickupWeapon.cpp',item,'Installed(Item)','AssembleWorldGun(Item',{'HG01':'M1911SplitBolt::Apply','HG02':'PitViperVenomBite::Apply','HG03':'G18Pulse18::Apply','HG04':'DesertEagleFerro::ApplyFit','HG05':'bUseDanWesson715','HG06':'SampleRSH12Presentation'}[g])
    bind(SOURCE/'FPSGAMECharacterFiring.cpp','Pistol')
    for name in FAMILYTODIR[g]:
        p=C/name;bind(p)
        for q in re.findall(r'TEXT\("(/Game/[A-Za-z0-9_/.]+)"\)',code(p)):
            if not q.endswith('/')and package(q).is_file():assets[Path(q).stem+'_'+digest(q.encode())[:7]]=add(q)
    for p in C.iterdir():
        if p.is_file()and p.suffix in ('.cpp','.h','.inl')and p.name.startswith(('Pistol','DualPistol','DualAkimbo','Revolver',GUN[g],SHORT[g])):extra.add(p)
    profiles={};scope_items=allpaths(g,OW);v10=set(load(BLENDS)['targets']);cfg=load(RAW/'modular_outfits.json')
    require('/Game/Weapons/'+SINGLE[g]in v10,g)
    for fam,d in {'default':cfg,**cfg['body_variants']}.items():
        rows={}
        for n in scope_items['rig']:
            name=add('/Game/Weapons/'+n);p=d['profiles'][name+'.'+Path(n).name];rig=p['rig_profile']
            require(p['base'].split('.')[0]in v10 and rig.split('_')[0]==('M1911'if g<'HG05'else 'DW715'),(fam,n,rig))
            gloves={}
            for part,x in d['items'].items():
                if x.get('slot')!=3:continue
                for tag in ('skin_meshes','rig_meshes'):
                    q=x.get(tag,{}).get(rig)
                    if q:gloves[part+'/'+tag]=add(q)
            require(all(t+'/rig_meshes'in gloves for t in ('ue_field_gloves_black','ue_original_gloves')),rig)
            rows[name]=dict(base=add(p['base']),rig=rig,gloves=gloves)
        profiles[fam]=rows
    require(len(profiles)>=2,g)
    for n in scope_items['static']:assets['part/'+key(n)]=add('/Game/Weapons/'+n)
    assets['fire']=add(load(RAW/'items.json')[item]['fire_sound'])
    for path in (HAND.parent/'Results.json',BLENDS,RAW/'modular_outfits.json',RAW/'items.json',RAW/'gunsmith.json'):extra.add(path)
    release=load(AKM)['release']['waves']
    require(all(sha(package(release[x]['asset']))==release[x]['package_sha']and sha(actual(release[x]['file']))==release[x]['sha']for x in ('S_AKM_DryClick','S_AKM_CriticalHit')),AKM)
    extra.add(AKM)
    for t in ('S_AKM_DryClick','S_AKM_CriticalHit'):
        v=release[t];extra.update([actual(v['file']),package(v['asset'])])
    for name in (AKIMBO+'/Audio' if g<'HG05'else REVOLVERS+'/Audio','PistolSharedAudio20261002'):
        extra.update(files(OW/name))
    if g=='HG06':extra.update(files(OW/'DanWesson715/BasiliskFullR1'))
    return dict(gun=item,branches=meta['branches'],icons=icons,options=opts,paths=assets,profiles=profiles,shared=SHARE[g],code=references,
        routes='Player and dual slots, modular hands and third-person assembly. AI uses AssembleWorldGun. Long-gun turret does not take handguns.',
        files={rel(p):sha(p)for p in sorted(extra)}),extra
if __name__=='__main__':
    for g in GUN:
        try:
            v,x=bindings(g);print(g,len(x),len(v['profiles']['default']),len(v['icons']),len(v['paths']))
        except Exception as e:print(g,str(e)[:240])
