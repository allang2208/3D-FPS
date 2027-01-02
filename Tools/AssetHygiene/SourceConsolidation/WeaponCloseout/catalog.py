"""Build a package-addressed inventory, without any write to Content. One owner per asset."""
from sources import *
ARROWS=['arrow_wood','arrow_broadhead','arrow_poison','arrow_serrated']
SHARED=['shared-axe-blade-options','shared-knife-blade-options','shared-knife-component-options','shared-sword-pommels','common-hammer-grips','common-hammer-heads','common-hammer-pommels','common-hammer-seats','staff-tail-dynamics']
PERFORMERS={'Melee':('SW01','SW02','SW03','SW04','SW05','SW06','SW07'),'Warhammer':('HM01','HM02','HM03','SW07','TL01','TL02'),'Kukri':('OH01','OH02','OH03','OH04','SH01'),'Bow':('BW01','BW02','BW03'),'Staff':('ST01','BK01')}
CYCLE=['SW01','SW02','SW03','SW04','SW05','SW06','SW07','HM01','HM02','HM03','OH01','OH02','OH03','OH04','SH01','BW01','BW02','BW03','ST01','BK01','TL01','TL02','TL03','ARROWS','CORE']
def token(n):return n.rsplit('/',1)[-1][:51]+'_'+hashlib.sha256(n.encode()).hexdigest()[:14]
def disk(n):return UE/(n.removeprefix('/Game/')+'.uasset')
def refs(data):return sorted(set(re.findall(r'/Game/[a-zA-Z0-9_\-/]+',json.dumps(data,ensure_ascii=False))))
def record(g):return load(RAW/(catalog(g)+'.json'))[CAT[g][0]]
def body():
    raw=load(RAW/'player_body.json')
    return {tag:{k:v.split('.')[0] for k,v in x['clips'].items() if k.split('.')[0]in PERFORMERS} for tag,x in [('jason',raw),('kaitlin',raw['body_variants']['kaitlin'])]}
def roots():
    used={g:[OW/t[1]] if t[1] else [] for g,t in CAT.items()}
    a=UE/'Items/ProductionTools'
    used['TL01']=[a/n for n in ('AxeMods20261220','BattleAxe20260919','GripMotion20260913')]
    used['TL02']=[a/n for n in ('PickaxeMods20261220','RusticPickaxe20260919')]
    used['TL03']=[a/'FishingRod']
    used['BW01'].extend([OW/'BowApexRetarget_20261223/Dark',OW/'DarkBowRestAlign_20261224'])
    used['BW02'].append(OW/'BowApexRetarget_20261223/WoodSteel')
    used['BW03'].append(OW/'FrontierBow_Apex_20261222')
    used['SW01'] += [OW/n for n in ('RuneOrbBlade20260921','RuneSpectralBlade20260927','SwordUppercut20261003')]
    used['HM01'].append(OW/'SteelWarhammerLegendaryHeads20261014')
    used['CORE']=[p for p in OW.iterdir()if p.name.startswith(('CommonHammer','SharedSword','SharedMelee','SixSharedSword','MeleeRunes','BowFactorySights'))]
    used['CORE'].extend([UE/'Audio/MeleeBlock20260927',UE/'Audio/SwordAttack20260914',UE/'Audio/WeaponHit20260916'])
    return used
def include(p):
    return (p.name.startswith(('SM_','SK_','S_','SW_','A_'))or p.stem in ('Sword_Swing','Sword_Hit')) and not re.search(r'PhysicsAsset|Skeleton$|_SKEL$|_Physics$|/PreviousMeshes/|/Before/|_Before|/ReferenceReplicaV36/|/HeavySlamV[1-3]/|/QuickCombat(V1|ReachV6|LeftWristV7)/|/FinalToll(BaselineRefineV3|DiagonalV2|NormalLeadV4|V1)/|/ArmsV4/|/ContactV9/|/ReferenceUpgradeV10/|/SightContactV11/|/Nock(ContinuityV21|FlowV16)/|/ArmsV2/SK_|/Outfits/|/FocusV26/|/S_GunHit\.',p.as_posix(),re.I)
def build():
    owners={};bound={};warn={};extra=[]
    for g,ds in roots().items():
        for d in ds:
            for p in files(d):
                if p.suffix!='.uasset'or not include(p):continue
                k='/Game/'+p.relative_to(UE).with_suffix('').as_posix()
                if '/DarkBow20260925/ElasticV15/A_'in k:continue
                if '/DarkBow20260925/'in k and 'SK_Bow_'in k and '/ElasticV15/'not in k:continue
                if '/FrontierCompoundBow/'in k and any(v in k for v in ('/ScopedDrawR9/','/FrameVariantsR1/','/AuroraFrameR1/','/EclipseFrameR1/')):continue
                if '/SpellbookEvildeer20261009/Meshes/SK_'in k:continue
                if k.endswith('/SK_DarkBow') or '/AzureRunesword20260913/A_RuneSword_WhirlwindV4'in k:continue
                if '/AzureRunesword20260913/' in k and k.endswith('_InspectV82'):continue
                if '/GripMotion20260913/'in k and 'Pickaxe'in k:continue
                owners.setdefault(k,g)
    for g in CAT:
        explicit=refs([record(g)]+[load(f)for f in config(g)[1:]])
        paths={}
        for k in explicit:
            p=disk(k)
            if p.is_file():
                paths[k]=p.stat().st_size
                if include(p):owners.setdefault(k,'CORE' if any(s in k for s in ('CommonHammer','SharedSword','SharedMelee','BowFactorySights'))else g)
            elif not k.endswith(('_','/'))and not (UE/k[6:]).is_dir():warn.setdefault(g,[]).append(k)
        bound[g]=paths
    for r in SHARED:
        for k in refs(load(RAW/(r+'.json'))):
            if disk(k).is_file() and include(disk(k)):owners.setdefault(k,'CORE')
    for n in ARROWS:
        path=load(RAW/'items.json')[n]['world_mesh'].split('.')[0]
        require(disk(path).is_file(),path);owners[path]='ARROWS'
    for a in body().values():
        for key,n in a.items():
            require(disk(n).is_file(),n)
            owners.setdefault(n,'CORE')
    for k in ('/Game/Characters/ModularOutfit20260924/BarePalmV7/M4/SK_M4_BareArmsV7','/Game/Weapons/FrostCrystalSword20260915/Modules20260915/SK_FrostSword_Arms','/Game/Weapons/FrontierBow_Apex_20261222/SK_FrontierBow_Apex_Manny'):
        require(disk(k).is_file(),k);owners[k]='CORE'
    for p in files(OW/'StaffQuickCombatFix20261001'):
        if p.suffix=='.uasset'and include(p):owners.setdefault('/Game/'+p.relative_to(UE).with_suffix('').as_posix(),'CORE')
    for n,owner in list(owners.items()):
        if owner in ('SW01','SW02')and ('/A_RuneSword_' in n or 'LongGripAnimations/' in n):owners[n]='CORE'
        if owner=='OH01'and '/Animations/A_Kukri_'in n:owners[n]='CORE'
        if owner=='HM01'and ('/A_Warhammer_'in n or '/SK_Warhammer_'in n):owners[n]='CORE'
    table={g:{}for g in CYCLE}
    for n,g in sorted(owners.items()):
        p=disk(n)
        require(plain(p),n)
        table[g][n]=dict(key=token(n),sha=sha(p),length=p.stat().st_size)
    require(len({v['key']for t in table.values() for v in t.values()})==len(owners),'non-unique file token')
    return dict(batch=BATCH,table=table,actors=body(),resolved=bound,unresolved=warn)
if __name__=='__main__':
    inv=build();dump(WORK/'assets.json',inv)
    for g,t in inv['table'].items():print(g,len(t),sum(r['length']for r in t.values())>>20,collections.Counter(n.split('/')[-1].split('_')[0]for n in t).most_common(5))
    print('unknown',[(g,len(ns),ns[:2])for g,ns in inv['unresolved'].items()][:10])
