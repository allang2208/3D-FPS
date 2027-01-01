"""Join observed results by stable case ID. A partial observation cannot close an unrelated assertion."""
from inventory import *
from itertools import product
from datetime import datetime
import csv
d=load(TEMP/'matrix.json')
inputs=d['inputs'].copy()
def capture(p):
    key=p.resolve().relative_to(ROOT).as_posix()if p.resolve().is_relative_to(ROOT)else p.resolve().as_posix()
    inputs[key]=filehash(p)
def require_source(file,*tokens):
    p=SRC/file;capture(p);text=p.read_text('utf-8-sig')
    hits={}
    for token in tokens:
        n=next((j for j,line in enumerate(text.splitlines(),1)if token in line),0)
        check(n,(file,token));hits[token]=n
    return hits
proof={}
def ref(file,*tokens):proof[file]=require_source(file,*tokens)
ref('Weapons/OffhandReloadHandoff.h','BladeLowerSeconds=.30f','LowerSeconds=.55f','RaiseSeconds=.40f','IsShield(Item)')
ref('FPSGAMECharacterOffhandReload.cpp','if(!IsPistolWeapon()||HasOffhandPistol())','Main->Cell==6?8:11','LowerSecondsFor','RaiseSecondsFor')
ref('Weapons/ShieldStats.cpp','ActiveOffhandReloadLowerSpeedMultiplier','ActiveOffhandReloadRaiseSpeedMultiplier','NotchDrop')
ref('Weapons/WeaponStatEvaluation.cpp','CanPairFirearmWithActiveShield','ActiveFirearmStabilityBonus')
ref('Weapons/Spellbook/SpellbookComponent.cpp','GetOffhandReloadPhase()','IsOffhandReloadArmExiting()','bMainHand=!Active')
ref('Weapons/WoodenTorchComponent.h','SM_WrappedHearthTorch')
ref('Weapons/WoodenTorchComponent.cpp','GetOffhandReloadLowerWeight','bPistolMain = Main')
ref('Weapons/Kukri/OffhandKukriComponent.cpp','GetOffhandReloadPhase()','ApplyNativeReloadEntry','Modules.Refresh(Blade,Knife)')
ref('Weapons/Shield/OffhandShieldComponent.cpp','GetOffhandReloadPhase()','IsOffhandReloadArmExiting()')
ref('Weapons/FullAutoTrigger.cpp','bool FullAutoTrigger::Supports','bool FullAutoTrigger::Automatic','ue_g18','HandIndex == 1')
ref('Weapons/PistolDualEquipment.cpp','bPairFirstEquip=','H.Stats=G->Calculate','FullAutoTrigger::Installed','H.Recipe','Configure(','H.Speedloader=')
ref('Weapons/PistolDualWieldCombat.cpp','H.Item.InstanceId','FireMarker(H.Item.InstanceId','H.Stats.Interval','RequestPistolShot')
ref('Weapons/G18HuntComponent.cpp','SmartMarkerLauncher::Supports(H.Item.Definition)')
ref('Weapons/PistolAmmoAudit.cpp','P.AmmoPouch.Add(Type.Id,Reserve)','OldUpload.AmmoPouch.FindRef(Ammo)','Configure({Right,Left},5)')
ref('Weapons/PistolCompletionReview.inl','Model->Current.AmmoPouch.Add','for(int32 ModelIndex=0;ModelIndex<5')
ref('UI/ColdSteelInventoryTypes.h','Version 2 stores active reserves only in Items')
ref('UI/ColdSteelAmmoRuntime.cpp','return Current.CarriedAmmo(Id)','bool IsCarriedStack','if(IsCarriedStack(I)&&I.Definition==Id)')
ref('UI/ColdSteelProfileRuntime.cpp','void UColdSteelStatusModel::Publish(','Publish(Migrated)')
ref('Multiplayer/ColdSteelPistolAuthority.cpp','ShadowModel->PouchCount(R.Ammo)','R.Count<=0','R.Side&&Main','MW19Pair=')
ref('Weapons/PistolThirdPersonReview.cpp','Body->SetComponentTickEnabled(false)')
ref('Weapons/DualPistolStandardsReview.inl','DualPistol.Upper.Idle','Left<5','Worst[I]<=.2','Worst[Side]','Worst[2]','Worst[3]')
ref('Characters/FPSPlayerBodyComponent.cpp','EnsureClipGroupBound(ActiveGroup','StreamActiveBodyClips(ActiveGroup)')
ref('Characters/FPSBodyClipGroups.h','DualPistol.','EFPSBodyClipGroup::Pistol')
ref('Characters/FPSPlayerBodyAnimInstance.cpp','DualPistol.Upper.Idle','DualPistol.Source.Idle')
native=OUT/'native'
def get(name):return load(native/(name+'.json'))
def group_checks(rows,key):
    result=defaultdict(list)
    for n,x in enumerate(rows):
        result[key(x)].append(dict(index=n,**x))
    return result
dual=get('DualStandards')
ammo=get('PistolAmmo')
equip=get('OffhandEquip')
gun={h[0]:h[1] for h in d['hosts']}
back={v:k for k,v in gun.items()}
e={i['case']:i for i in equip['cases']}
check(len(e)==18,'offhand coverage')
def dualkey(v):
    if '+'not in v['case']:return 'initial'
    pair,variant=v['case'].split('/')[:2]
    return '-'.join(back[id]for id in pair.split('+'))+'/'+variant
ag=group_checks(ammo['checks'],lambda v:'/'.join(v['case'].split('/')[:2])if '/'in v['case']else 'shared')
dg=group_checks(dual['checks'],dualkey)
def breakdown(rows):
    return dict(n=len(rows),fails=[z for z in rows if not z['passed']],first=rows[0]['index']if rows else None,last=rows[-1]['index']if rows else None)
def measured(rows):
    return dict(**breakdown(rows),max_cm={label:max((x['value']for x in rows if x['case'].endswith('/depth '+str(i))),default=None)for i,label in enumerate(('arm_R','arm_L','weapon','part'))},actions=sorted({v['case'].split('/')[2]for v in rows if len(v['case'].split('/'))>=4}))
def derivatives():
    shots={k:breakdown(v)for k,v in ag.items()}
    scans={k:measured(v)for k,v in dg.items()if k!='initial'}
    check(len(scans)==33 and sum(k.endswith('/base') for k in scans)==25,'standards revised')
    return dict(arm_samples=scans,setup=dg['initial'],ammo=shots,equip=e,authorityFixture='Items contains only the equipped weapons. AmmoPouch is not CarriedAmmo. Do not infer gameplay failure from these rejections.')
def verify_data():
    for k,v in d['inputs'].items():check(filehash(ROOT/k)==v,'changed baseline '+k)
    for g,src,p,relative,digest,match in d['donors']:
        f=DATA.parents[1]/relative.removeprefix('FData/')
        check(match and filehash(f)==digest,(src,p))
    check(len(d['donors'])==102 and not d['issues'],'package or donor inconsistency')
    for k in ['OffhandReloadHandoff.h','PistolAmmoAudit.cpp','PistolDualEquipment.cpp']:capture(SRC/'Weapons'/k)
    capture(DATA/'player_body.json')
def detail_assets():
    native0=get('Assets')
    answers=native0['assets']
    metadata={}
    for g,contract in d['handContracts'].items():
        variants=contract['variants']
        sk=contract['skeleton'].split('.')[0]
        probes=[];incompat=[]
        for key,src in contract['relatedClips'].items():
            observed=answers.get(key,{})
            if not observed:probes.append((key,'missing readback'));continue
            if src!='V5':
                srcdata=d['animations'][src][key]
                if observed['keys']!=srcdata['keys']or abs(observed['duration']-srcdata['duration'])>1e-4 or observed['skeleton']!=srcdata['skeleton'].split('.')[0]:
                    probes.append((key,'clip differs'))
            if observed['skeleton']!=sk:incompat.append([key,observed['skeleton'],sk])
        for v,q in variants.items():
            if answers.get(q['mesh'],{}).get('skeleton')!=q['skeleton'].split('.')[0]:probes.append((v,'skeleton differs'))
        metadata[g]=dict(clipDiff=probes,alternativeSkeleton=incompat)
    return metadata
def stat_crosscheck():
    details={}
    for k,t in d['options'].items():
        if t['mechanism']!='stats':continue
        g,slot,id=k.split('/')
        effect=t['option'].get('stats',{})
        full=id=='legendary_full_auto_trigger'
        supported=gun[g] in ['ue_m1911','ue_pit_viper2011','ue_desert_eagle']
        check(not full or supported,k)
        check(effect and all(isinstance(v,(float,int)) and math.isfinite(v) for v in effect.values()),k)
        details[k]=dict(values=effect,fireSelection='V/H by instance except Ferro single'if full else 'native automatic'if g=='HG03'else 'unchanged',statSource='GunsmithSystem.cpp, FullAutoTrigger.cpp, PistolDualEquipment.cpp:746-749,774, PistolDualWieldCombat.cpp:123')
    return details
if __name__=='__main__':
    verify_data()
    meta=derivatives()
    print('code inputs',len(inputs),'sources',len(proof),'body cases',len(meta['arm_samples']),'triggers',len(stat_crosscheck()))
    if (native/'Assets.json').exists():print('assets',[(g,len(z['clipDiff']),len(z['alternativeSkeleton']))for g,z in detail_assets().items()if z['clipDiff']or z['alternativeSkeleton']])
