"""Evaluate ordered inventory paths and referenced host/clip contracts; no simulation of server or rendering."""
from resolve import *
from itertools import product
roster=d['definitions'];gids=list(ids)
items=load(DATA/'items.json');items.update(load(DATA/'staffs.json'))
def fixture(h):
    if h=='NONE':return {}
    return items[roster[h]]
def slot(h,n):
    if h=='NONE':return True
    obj=fixture(h);w=obj['weaponType'];support=w in ['shield','spellbook','magic_book']
    if w=='staff':return n in (6,9)
    if n in (6,9):return not support or roster[h]=='ue_alchemy_spellbook'
    return bool(support or w in ['pistol','kukri','torch']or obj.get('melee_animation_family')=='kukri')and not obj.get('isTwoHanded')
logic=[trace('../UI/ColdSteelInventoryRules.cpp','bool CanEquip('),trace('../UI/ColdSteelInventoryRules.cpp','bool Locked('),trace(dual,'ResolvePistolSlots(const'),trace(dual,'const bool Want=E.Any()'),trace('../Multiplayer/ColdSteelPistolAuthority.cpp','if(R.Side&&Main'),trace('../Multiplayer/ColdSteelPlayerHitValidation.cpp','if(Left && ((Main'),trace(dual,'H.Stats=G->Calculate(')]
trace('PistolMixedCarry.h','enum class EPrimary')
trace('PistolDualWieldCombat.cpp','H.Item.InstanceId')
trace('M4GunsmithVisual.cpp','PanoramicRedDotAssets::Seat')
trace('M4GunsmithVisual.cpp','HolographicOpticAssets::Seat')
trace('M4GunsmithVisual.cpp','PrismScope2XAssets::Seat')
trace('../UI/ColdSteelAmmoRuntime.cpp','return Current.CarriedAmmo(Id)')
trace('../UI/ColdSteelAmmoRuntime.cpp','if(IsCarriedStack(I)&&I.Definition==Id)')
trace('PistolAmmoAudit.cpp','P.AmmoPouch.Add(Type.Id,Reserve)')
trace('PistolDualEquipment.cpp','H.bMW19Akimbo=IsPair()')
trace('PistolPairSprint.h','PairSprintV5_20261218/')
trace('PistolDualEquipment.cpp','const bool MixedSprint=')
trace('DesertEagleAssets.h','/DesertEagle/R12/Single/Animations/')
trace('DesertEagleAssets.h','/DesertEagle/R13/Single/Animations/')
trace('DanWesson715WeaponAssets.h','TEXT("sprint_loop")')
trace('RSH12WeaponAssets.h','DanWesson715WeaponAssets::AnimationPath')
trace('PistolGripSurface.cpp','DesertEagleFerro::IsMesh')
trace('M1911SplitBolt.cpp','if (Body == M1911DeadeyeBounty::Id)')
trace('Spellbook/SpellbookComponent.cpp','bMainHand=!Active')
trace('Kukri/OffhandKukriComponent.cpp','Modules.Refresh(Blade,Knife)')
trace('WoodenTorchComponent.cpp','bPistolMain = Main')
trace('Shield/OffhandShieldComponent.cpp','Shield = ActiveModel->ActiveShield()')
for file in ['DualAkimboMW19Assets.h','PistolFamilyR3.h','PistolMixedCarry.h','PistolMeleePair.cpp','PistolDualWieldComponent.cpp','PistolDualWieldCombat.cpp','LonePistolTwoHandAssets.h','G18WeaponAssets.h','PitViper2011WeaponAssets.h','CommonHK416Parts.h','KVScopeAssets.h','RSH12OpticVisual.cpp','PrismScope2XAssets.h','MuzzleBrakeAssets.h','SuppressorAssets.h','RedLaserAssets.h','SmartMarkerLauncher.h','TacticalDeviceVariants.h','M1911AttachmentVisual.cpp','../UI/ColdSteelItemRules.h','../UI/ColdSteelProfileItems.cpp','../UI/ColdSteelInventoryTypes.h','PistolCompletionReview.inl','PistolThirdPersonReview.cpp','DualPistolStandardsReview.inl','PistolReviewSession.h','Kukri/PistolOffhandEquipAudit.inl']:
    cpp(file)
for p in ['Spellbook/SpellbookComponent.cpp','WoodenTorchComponent.cpp','Shield/OffhandShieldComponent.cpp','Kukri/OffhandKukriComponent.cpp']:
    for path0 in re.findall(r'TEXT\("(/Game/Weapons/(?:WoodenTorch|Spellbook|AlchemySpellbook|Shields|Kukri)[a-zA-Z0-9_./]+)"\)',cpp(p)):
        if path(path0.split('.')[0]).is_file():use(path0,p)
px='HG06/optic/prism_scope_2x'
d['options'][px]['resources'].append(use('/Game/Weapons/PrismScope2X_20261223/Meshes/SM_PX20_Picatinny',px))
def host(g,mode,branch='false'):
    allb=d['bodies'][g]
    stock=branch=='false'
    candidates=allb if stock else d['options'][g+'/body/'+branch]['resources']
    tag={'HG01':'N9','HG02':'PitViper2011','HG03':'G18','HG04':'DE50','HG05':'DW715','HG06':'RSH12'}[g]
    def wanted(p):
        name=p.split('/')[-1]
        if mode=='main' or mode=='lone'and g not in ('HG01','HG03','HG04'):
            return name in ['SK_'+tag+'_Manny','SK_DW715_Manny']and '/Left/'not in p if stock else name.endswith(('_Manny','_single','_Single'))
        if mode=='lone'and g in ('HG01','HG03'):
            return '/Left/'in p if stock else name.endswith('_Left')
        side='r' if mode=='pair_r'else 'l'
        if not name.endswith('_'+side):return False
        if stock and name!='SK_Dual_'+tag+'_'+side:return False
        if g in ('HG05','HG06'):return True
        if mode.startswith('pair'):
            return ('MW19'in p or '_akimbo_'in p or g=='HG04'and not stock)
        if g=='HG02':return 'Mixed20261218'in p or '_mixed_'in p
        if g=='HG04'and not stock:return True
        return 'MW19' not in p
    found=[p for p in candidates if wanted(p)]
    check(len(found)==1,(g,mode,branch,found))
    return found[0]
hands={}
def hand(g,mode):
    label=g+'_'+mode
    if label in hands:return label
    body=host(g,mode)
    r=d['bodies'][g][body];sk=r['skeleton']
    side='r'if mode=='pair_r' else 'l'
    pair=mode.startswith('pair')
    mixed=mode=='off'or mode=='lone'and g=='HG04'
    rev=g in ('HG05','HG06')
    paths={}
    for key,x in d['animations'][g].items():
        if x['skeleton']!=sk and not (g=='HG04'and mode=='main' and '/DesertEagle/R12/Single/Animations/'in key):continue
        if pair:
            if 'MW19'not in key or '_'+side+'_'not in key.split('/')[-1]:continue
        elif 'MW19'in key:continue
        elif mixed:
            if '_l_'not in key.split('/')[-1]:continue
        elif mode=='main':
            if any(k in key for k in ['/Left/','LeftTwoHand','/Dual/','/DualActions','_r_','_l_']):continue
        elif mode=='lone'and '/Left/'not in key and 'PistolLeftTwoHand' not in key:continue
        paths[key]=g
    if g=='HG06'and not pair and mode!='lone':
        for p,r0 in d['animations']['HG05'].items():
            if sk!=r0['skeleton']:continue
            if mode=='off'and ('/DW715/l/'in p and 'MW19'not in p)or mode=='main'and p in d['donorPaths']:paths[p]='HG05'
    if mixed and g in ['HG01','HG02','HG04']:
        tag={'HG01':'N9','HG02':'PitViper2011','HG04':'DE50'}[g]
        for suffix in ('','_empty'):
            a=use('/Game/Weapons/PairSprintV5_20261218/'+fam[g]+'/l/A_Dual_'+tag+'_l_sprint'+suffix,label)
            paths[a]='V5'
    roles=['idle','fire','equip','sprint']
    if mode=='lone' and rev:roles.remove('sprint')
    if mode=='main' and rev:roles[roles.index('sprint')]='sprint_loop'
    capacity=int(base[g]['base']['mag_size'])
    if rev and (pair or mixed or mode=='lone'):
        roles.extend(['single_%d_%d'%(start,count)for start in range(capacity)for count in range(1,capacity-start+1)]+['speed_0'])
    elif not rev:roles+=['reload','reload_empty']
    if pair:roles+=['equip_first','holster','inspect','yield','super_sprint','quickcombat']
    if pair and not rev:roles+=['fire_last','equip_first_empty','idle_empty','sprint_empty','equip_empty','holster_empty']
    missing=[role for role in roles if not any(p.endswith('_'+role)or role=='equip'and p.endswith('_equip_charge')for p in paths)]
    variants={}
    for branch in branches[g]:
        p=host(g,mode,branch);target=d['bodies'][g][p];names=target['bones']
        variants[branch]=dict(mesh=p,skeleton=target['skeleton'],sameSkeleton=target['skeleton']==sk,
             sameNames=names==r['bones'],missingBaseBones=sorted(set(r['bones'])-set(names)),
             sockets=[n for n in names if n.lower()in ('wpn_root','wpn_socket_muzzle','wpn_socket_eject')],
             handProfiles=sorted(d['wear'][g].get(p,{})))
    hands[label]=dict(host=g,mode=mode,primaryMesh=body,capacity=capacity,skeleton=sk,requiredRoles=roles,missingRoles=missing,relatedClips=paths,variants=variants)
    return label
d['donorPaths']={p:src for _,src,p,*_ in d['donors']}
pairs={}
for cid,section,mainName,offName,mode,route,risks,sources in d['pairs']:
    main,off=cid.split('-')
    check(main not in ids or mainName==fixture(main)['name'],cid)
    check(off not in ids or offName==fixture(off)['name'],cid)
    groups=[]
    for right,left in ((6,8),(9,11)):
        admission=[slot(main,right),slot(off,left),not fixture(main).get('isTwoHanded',False)]
        admitted=all(admission)
        principal=fixture(main).get('weaponType')
        melee=principal=='kukri'or fixture(main).get('melee_animation_family')=='kukri'
        staff=principal in ('staff','torch')
        allowed=admitted and off in ids and (main in ids or melee or staff or main=='NONE')
        # These are evaluations of the predicates, not observed shot events.
        server=admitted and off in ids and (main=='NONE'or main in ids or principal in ('staff','torch','kukri','dagger','hatchet'))
        check(server==allowed,cid)
        groups.append(dict(mainSlot=right,offSlot=left,admission=admission,offhandPistolEligible=allowed,serverTypeGate=server,
            mainIdentity=roster[main],offIdentity=roster[off]))
    expected=section in ('PI-DUAL','PI-OFF')or main=='NONE'
    check(expected==allowed and admitted==(mode!='反向限制'),cid)
    arms=[]
    if admitted and main in ids:arms.append(hand(main,'pair_r'if off in ids else 'main'))
    if allowed:arms.append(hand(off,'pair_l'if main in ids else 'lone'if main=='NONE'else 'off'))
    extra=[]
    if section=='PI-OFF':
        kind=dict(TOR='Torch',STF='Staff',KUK='Kukri',DAG='Dagger',AXE='Hatchet')[main]
        extra=[trace('PistolMixedCarry.h','case EPrimary::'+kind+':'),trace(dual,'bMeleePrimary=E.Blade')]
    if section=='PI-DUAL':
        extra=[trace(dual,'const bool bMixedFamily'),trace(dual,'H.Rounds=FMath::Clamp(H.Item.Magazine'),trace(dual,'MainHandInstance!=')]
    def eligible(h):return [z for z,x in d['options'].items()if z.startswith(h+'/') and x['roles']]if admitted and main!='BOOK'else []
    pairs[cid]=dict(task=section,main=mainName,off=offName,risk=risks,path=route,scope=mode,slotChecks=groups,handContracts=arms,
        ruleSources=[sources]+logic+extra,differentInstancesRequired=main==off,mainOptions=eligible(main),offOptions=eligible(off),
        branchPairs=[list(a) for a in product(branches.get(main,['false']),branches.get(off,['false']))]if arms else [])
for key,x in d['options'].items():
    x['orderedCases']=[p for p,v in pairs.items()if key in v['mainOptions']or key in v['offOptions']]
    h,sl,k=key.split('/')
    x['sharedOptionId']=[p for p in d['options']if p!=key and p.split('/')[2]==k]
    if h in ids:
        check(len(x['orderedCases'])==(0 if not x['roles']else 23),key)
    else:check(len(x['orderedCases'])==(12 if h in ('KUK','DAG','AXE')else 6),key)
    if x['roles']:check(all(v in d['pkgs']and not d['pkgs'][v].get('error') for v in x['resources']),key)
for cid,z in pairs.items():
    inv='-'.join(reversed(cid.split('-')))
    if inv not in pairs:continue
    mirrored=pairs[inv]
    z['reverse']=inv
    if mirrored['handContracts']and z['handContracts']:
        check(z['mainOptions']==mirrored['offOptions']and z['offOptions']==mirrored['mainOptions'],cid)
        if z['task']=='PI-DUAL':check(set(tuple(x[::-1])for x in z['branchPairs'])==set(map(tuple,mirrored['branchPairs'])),cid)
d['pairAudit']=pairs;d['handContracts']=hands
print('coverage',len(pairs),len(hands),len(d['pkgs']),'issues',d['issues'][:3])
for k,v in hands.items():
    bad=[p for p,x in v['variants'].items()if not x['sameSkeleton']or not x['handProfiles']or x['missingBaseBones']]
    if bad or v['missingRoles']:print(k,'inspect',bad,v['missingRoles'][:8])
save(TEMP/'matrix.json',d)
