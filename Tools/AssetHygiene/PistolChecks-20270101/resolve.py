"""Reconcile weapon-specific bindings. Does not apply a loadout or edit production assets."""
from inventory import *
d=load(TEMP/'index.json')
s=load(TEMP/'stems.json')
wep=SRC/'Weapons'
ids={g:v for g,v,*_ in d['hosts']}
fam=dict(zip(ids,GUNS))
def cpp(name):
    p=wep/name
    d['inputs'][p.resolve().relative_to(ROOT).as_posix()]=filehash(p)
    return p.read_text(encoding='utf-8-sig')
def trace(name,text):
    src=cpp(name)
    line=next((i for i,x in enumerate(src.splitlines(),1)if text in x),0)
    check(line,name+' '+text)
    return name+':'+str(line)
def use(p,key):
    p=p.split('.')[0]
    if p not in d['pkgs']:d['pkgs'][p]=package(p)
    if 'error'in d['pkgs'][p]:d['issues'].append([key,p,'missing or invalid package'])
    if key not in d['consumers'].setdefault(p,[]):d['consumers'][p].append(key)
    return p
def stem(key,part):
    found=s.get(('sm_'+key).lower(),[])
    if len(found)!=1:d['issues'].append([part,key,'ambiguous basename or missing'])
    return found
seats=defaultdict(dict)
for l in cpp('RedLaserSeats.inl').splitlines():
    vals=re.findall(r'TEXT\("([^"]*)"\)',l)
    if vals and vals[0]in ids.values():seats[vals[0]][vals[1]]=dict(mesh=vals[2].split('.')[0],primary=vals[3],secondary=vals[4])
catalog=load(DATA/'gunsmith.json')
allweps=catalog['weapons']
base={g:next(w for w in allweps if w['id']==v)for g,v in ids.items()}
branches={g:['false']+[v['id']for v in w['options'].get('body',[])if v['id']!='false']for g,w in base.items()}
gunsmith='GunsmithSystem.cpp';dual='PistolDualEquipment.cpp'
shared=[trace(gunsmith,'if(Id!=TEXT("false")&&Option('),trace(gunsmith,'bool UGunsmithSystem::Select('),trace(dual,'CopyLeftAttachments(const'),trace(dual,'New->SetupAttachment(Parent'),trace('../Multiplayer/ColdSteelPlayerHitValidation.cpp','const auto Parts=G->Installed(*Gun)')]
keys={'KUK':'ue_kukri','AXE':'ue_tactical_hatchet','DAG':'ue_crystal_dagger','SHD':'ue_wooden_buckler','STF':'ue_apprentice_staff','BOOK':'ue_alchemy_spellbook','TOR':'ue_wooden_torch','NONE':''}
keys.update(ids)
def resolve(cid,t):
    h,sl,k=cid.split('/')
    resources=t['resources']
    hints=t['proof']=[]
    if h not in ids:
        hints.append(trace('WarhammerGunsmith.cpp','Excluded.Contains'))
        t['roles']=['R','L']if h in ('KUK','AXE','DAG')else ['R']if h=='STF'else ['L']
        t['mechanism']='hide'if t['installation'].get('hidden')else 'material'if sl=='wood_material'or sl=='blade_2'and h!='DAG'else 'mesh'
        return
    m=fam[h]
    t.update(proof=shared.copy(),branches=branches[h],roles=['R','L'],mechanism='mesh')
    hints=t['proof']
    if k in ('thermal_scope','secondary_shield'):
        t.update(roles=[],mechanism='excluded')
        hints.extend([trace(gunsmith,'if(Slot.Key==TEXT("optic")&&Id==ThermalScopeAssets::Id' if k=='thermal_scope'else 'if(Id==SecondaryShield::Id&&!'),trace('ThermalScopeAssets.h','IsPistolDefinition') if k=='thermal_scope'else trace('SecondaryShield.h','bool Supports')])
        return
    def adopt(*names):
        for name in names:resources.extend(stem(name,cid))
    if sl=='trigger':
        t['mechanism']='stats'
        check(t['option']['stats'] or t['option']['special_effects'],cid)
        hints.append(trace(dual,'H.Stats=G->Calculate('))
    if sl=='tactical':
        for piece in (('TacticalDeviceComponent.cpp','RedLaserAssets::ForMesh'),('RedLaserAssets.h','return Base?EquippedPackage'),(dual,'Hands[1].Tactical->Configure')):hints.append(trace(*piece))
        if k=='smart_marker_launcher':
            adopt('P18_MarkerLauncher')
            hints.append(trace('SmartMarkerLauncher.h','bool Supports'))
        else:
            prefix={'laser':'RL01','flashlight':'FL01','blessed_laser':'BL01'}[k]
            for b in branches[h]:
                variants=seats[ids[h]]
                seat=variants.get(b,variants['false'])
                check(not seat['secondary']and seat['primary'],cid)
                t.setdefault('receiverSeats',{})[b]=[seat['primary'],'exact' if b in variants else 'factory fallback']
                adopt(prefix+'_'+seat['primary'])
    if sl=='optic':
        if k=='panoramic_red_dot':adopt('RD01_'+m)
        if k=='holographic':adopt('HX10_'+m+'_R5')
        if k=='dw715_handgun_scope_2x':adopt(k)
        if h=='HG06':
            hints.append(trace('RSH12OpticAssets.h','inline FString Upgrade'))
            if k=='kv_scope_4x':adopt('KVScope_Common','KVScope_SeatRSH12')
            elif k=='pso1_4x':adopt('RSH12_PSO1','RSH12_PSOReceiverShoe')
            elif k!='panoramic_red_dot':
                id={'rsh12_square_sight':'holographic','rsh12_tactical_square_sight':'eoth_holographic'}.get(k,k)
                adopt('RSH12_'+id)
                if id!='eoth_holographic':adopt('RSH12_Rail_'+id)
        hints.append(trace(dual,'Rig->SetGunsmithOpticVariant'))
    if sl=='muzzle':
        hints.append(trace(dual,'Rig->SetGunsmithMuzzle'))
        map0={'true':'NT4S','tactical_suppressor':'KESTREL9K','vex_30m_heavy':'VEX30M','brake':'M73B','titanium_brake':'KRS42'}
        if k in map0:adopt(map0[k]+'_'+m)
        elif k=='multi_caliber_suppressor':
            adopt({'HG01':'Pistol','HG03':'Pistol','HG05':'Common'}.get(h,m)+'_'+k)
            hints.append(trace('CommonHK416Parts.h','const FString Family = Definition'))
        else:adopt({'rsh12_heavy_suppressor':'RSH12_HeavySuppressor','rsh12_large_caliber_brake':'RSH12_MuzzleBrake','pit_viper_si_compensator':'PitViper2011_SICompensator'}.get(k,k))
    if sl=='magazine':
        hints.append(trace(dual,'Rig->SetGunsmithMagazineAttachment'))
        if k=='ext_mag':
            adopt('M1911_Ext'if h=='HG01'else m+'_ext_mag')
            if h=='HG04':adopt('Ferro_ExtMag')
        if k=='g18_drum_50':adopt('G18_Drum50')
        if h=='HG03':
            variant='drum'if k=='g18_drum_50'else 'xmaglrg'
            t['g18_clips']=[p for p in d['animations'][h]if p.endswith('_'+variant)and 'reload' in p]
            check(all(any('_'+j+'_reload' in p and 'MW19'in p for p in t['g18_clips'])for j in 'rl'),cid)
    if sl=='body':
        hints.append(trace(dual,'const FString MeshPath=bExtendedViper'))
        check(all(any(p.endswith('_'+l)for p in resources)for l in 'lr'),cid)
    if sl=='underbarrel':
        hints.extend([trace(gunsmith,'HasUnsupportedForegrip('),trace(gunsmith,'if(bUnsupportedForegrip'),trace(dual,'H.Stats=G->Calculate(')])
        adopt('RSH12_'+k.replace('_foregrip','').replace('_handstop',''))
        t['modifier']='unsupported in dual and independent left. Compare lone two-hand. Retain cost.'
    if sl=='grip_body':
        name='RSH12_'+('HeavyGrip'if 'heavy'in k else 'QuickDrawGrip')
        adopt(name,name+'_Surface')
    if sl=='reload_device':
        adopt(*[('RSH12'if h=='HG06'else 'DW715')+'_'+side+'_Loader'for side in 'lr'])
        hints.append(trace(dual,'H.Speedloader='))
        t['capacity']=base[h]['base']['mag_size']
    if sl=='reargrip':
        if h=='HG05':adopt(k)
        else:
            hints.append(trace('PistolGripSurface.cpp','FindBoneIndex(Bone)'))
            t['mount_absent']=[p for p,x in d['bodies'][h].items()if t['bone'].casefold()not in [b.casefold()for b in x['bones']]]
            if h=='HG04':
                hints.append(trace('PistolGripSurface.cpp','DesertEagleFerro::IsMesh'))
                t['ferro']='receiver UV inset instead of overlay'
                if k=='de50_red_spine':adopt('DE50_RedSpine_Pyre')
            if h=='HG01'and k.startswith('pistol_grip_'):
                adopt('M1911_DeadeyeBounty_GripSurface')
                resources.append('/Game/Weapons/M1911/DeadeyeBounty_20261227/Materials/MI_N9DE_Grip_'+k.split('_')[-1].title().replace('Quickdot','QuickDot'))
    t['resources']=sorted(set(use(p,cid) for p in resources))
    if not t['resources']and sl!='trigger':d['issues'].append([cid,k,'no binding'])
    t['also_in_weapon_catalog']=[w['id']for w in allweps if w['id']!=ids[h]and any(x['id']==k for x in w['options'].get(sl,[]))]
for cid,t in d['options'].items():resolve(cid,t)
d.update(shared=shared,seats=seats,branches=branches,definitions=keys)
save(TEMP/'bindings.json',d)
print('bindings',len(d['pkgs']),len(d['issues']),d['issues'][:14])
print('mount errors',[(i,len(t['mount_absent']))for i,t in d['options'].items()if t.get('mount_absent')])
