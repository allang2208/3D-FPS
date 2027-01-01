"""Compile traceable case evidence. Record partial checks separately from a completed obligation."""
from evidence import *
from foregrips import supported_rules
import argparse
ref('Characters/FPSPlayerBodyRevolverReload.cpp','GetSubsystem<URevolverCaseSubsystem>','Cases->Drop(')
ref('Characters/FPSPlayerBodyPistolMagazine.cpp','bMW19Dual','FPSBodyPistolMagazineTiming::X13','ClaimWorldMagazineDrop(')
ref('Weapons/PistolDualWieldCombat.cpp','ClaimWorldMagazineDrop(','H.MagazineDropped=ResumeCycle','H.MagazineDropped ||')
ref('Weapons/PistolCompletionReview.inl','H.SourceLength=Length','Body->DroppedRevolverCases','Time>=.3167f&&Time<.78f','OnGround=ActualDrops==ExpectedDrops','Model->Current.AmmoPouch.Add')
ref('Weapons/RedLaserAssets.h','return ForParts(Definition,TEXT("false")','SmartMarkerLauncher::Supports')
ref('Weapons/Staff/StaffGunsmith.cpp','void UGunsmithSystem::LoadStaffCatalog','W.Allowed=StaffSlotKeys')
ref('Weapons/Shield/ShieldGunsmith.cpp','void UGunsmithSystem::LoadShieldCatalog','ShieldSlotKeys.Add(Key)')
ref('Weapons/ModularSwordVisual.cpp','mesh_by_blade','module_slots','surface_materials')
ref('Weapons/Shield/ModularShieldVisual.cpp','module_slots','surface_materials')
ref('Weapons/WarhammerGunsmith.cpp','ColdSteelInventory::UsesKukriMoveset(Item)','options_library','excluded_options')
ref('Weapons/DanWesson715FittedParts.h','inline FVector MuzzleTip','FVector(3.4f','FVector(1.95f','FVector(1.17f')
ref('Weapons/TacticalDeviceComponent.cpp','RaySocket(TEXT("Emitter"))','RaySocket(TEXT("AimGuide"))')
ref('Weapons/RSH12ForegripAssets.cpp','Existing->SetupAttachment(Host,TEXT("WPN_root"))','Origin+Forward*.094f+Up*.0194712f')
ref('Weapons/M4HandstopVisual.cpp','if(IsRSH12Weapon())','RSH12ForegripAssets::Configure')
legs=derivatives()
lone=get('LoneAndStaff')
grouprows=group_checks(lone['checks'],lambda t:t['case'].split('/')[0])
byid={x[0]:x for x in d['tasks']}
defs=d['definitions'];pairs=d['pairAudit'];parts=d['options'];hand=d['handContracts']
nativefiles=['DualStandards','PistolAmmo','LoneAndStaff','OffhandEquip','Assets','Interfaces','Sockets']
def field_refs():
    # Index the catalog reader for each host, not a similarly named property on an unrelated weapon.
    groups={'HG':'Weapons/GunsmithSystem.cpp','SHD':'Weapons/Shield/ShieldGunsmith.cpp',
        'KUK':'Weapons/WarhammerGunsmith.cpp','AXE':'Weapons/WarhammerGunsmith.cpp','DAG':'Weapons/WarhammerGunsmith.cpp'}
    sources=set(groups.values())
    for root in ['UI','Weapons','Skills','Combat']:
        for p in (SRC/root).rglob('*'):
            if p.suffix not in ('.h','.cpp','.inl')or any(tag in p.stem for tag in ('Audit','Review','Test','ModificationUI')):continue
            if 'Model' in p.stem or p.stem in ('StaffCatalog','StaffPendantEffects','ColdSteelSpellMana','CombatFormulaRuntime','ColdSteelSpellCrafting'):
                sources.add(p.relative_to(SRC).as_posix())
    keys={cid:t['option'].get('effects' if cid.startswith('STF/')else 'stats',{})for cid,t in parts.items()}
    rx=re.compile('"('+'|'.join(sorted({re.escape(k)for item in keys.values()for k in item}))+')"')
    hits=defaultdict(dict)
    for file in sorted(sources):
        p=SRC/file
        for n,line in enumerate(p.read_text(encoding='utf-8-sig').splitlines(),1):
            for field in rx.findall(line):hits[field].setdefault(file,n)
    used=set()
    for cid,t in parts.items():
        family=cid.split('/')[0]
        if family.startswith('HG'):family='HG'
        selected={}
        for field,value in keys[cid].items():
            refs={file:n for file,n in hits[field].items()if family=='STF'or file==groups[family]}
            check(refs,(cid,field))
            selected[field]=dict(value=value,code=refs)
            used.update(refs)
        t['fieldReaders']=selected
        if family=='SHD':
            values=keys[cid]
            guard=values.get('guard_raise_speed_mult',1.)
            reload=values.get('firearm_reload_speed_mult',1.)
            multiplier=1.35 if values.get('notched_rim_ads_cradle') else 1.
            t['handoffMultiplierAlone']={'lower':min(3.25,max(.50,guard*reload*multiplier)),'raise':min(2.8,max(.50,guard*reload))}
    for file in used:capture(SRC/file)
    return len({k for v in keys.values()for k in v})
def subset(name,term):
    return [q for q in grouprows.get(defs[name],[])if term in q['case']]
def receipts():
    assets=get('Assets');packageSeats=load(OUT/'PackageSeats.json')
    if (native/'Interfaces.json').is_file():
        fit=get('Interfaces')
    else:
        check((OUT/'queue.json').exists() and load(OUT/'queue.json')['Interfaces'][-1]['State']=='TimedOut','wait for interfaces')
        fit=dict(attachments={},pairs={},bases={},errors={})
    check(set(packageSeats['properties'])==set(assets['errors']),'socket follow-up scope')
    if (native/'Sockets.json').is_file():
        sockets=get('Sockets')
        check(set(sockets['assets'])|set(sockets['errors'])==set(assets['errors']),'socket follow-up inputs')
        for path0,info in sockets['assets'].items():
            loc=packageSeats['properties'][path0]
            check(all(p in info['sockets']and (not v or math.dist(v,info['sockets'][p][:3])<.001)for p,v in loc['sockets'].items()),path0)
        assets['assets'].update(sockets['assets'])
    grip=supported_rules(d)
    gripFrames=load(OUT/'RSH12-frames.json')
    errors=fit['errors']
    metadata=detail_assets(); stat=stat_crosscheck()
    print('engine readback',len(assets['assets']),len(assets['errors']),'interfaces',len(errors))
    print('first errors',list(assets['errors'].items())[:1],list(errors.items())[:1])
    details={g:{}for g in byid}
    def write(g,i,state,conclusion,facts):
        check(i not in details[g],i)
        details[g][i]=dict(result=state,note=conclusion,proof=facts)
    for cid,x in pairs.items():
        g=x['task'];r,l=cid.split('-');a=defs[r];b=defs[l]
        facts={'input':x,'componentCombinations':len(fit['pairs'].get(cid)or []),'probes':{z:metadata[z]for z in x['handContracts']}}
        reference=cid in fit['pairs']and not errors.get(cid)and facts['componentCombinations']==len(x['branchPairs'])
        issues=[]
        if x['handContracts']and not reference:issues.append('组件装卸未获队列窗口'if not fit['pairs']else '组件分支回读不完整')
        if any(meta['clipDiff']for meta in facts['probes'].values()):issues.append('动作包与声明待核')
        if r=='SHD'or l=='STF':
            check(not any(all(z['admission'])for z in x['slotChecks']),cid)
            write(g,cid,'确认排除','两组装备槽都禁止'+('盾放主手'if r=='SHD'else '法杖放副手')+'。无需核验被拒绝的动作。',facts)
            continue
        if r=='BOOK':
            note='槽位可放，左枪启用条件、服务端射击及换弹主手类型检查不接纳魔法书。缺少应当支持或明确禁用的设计结论。'
            issues.append(note)
        elif r=='NONE':
            checks=[q for q in subset(l,'/set_') if 'staff'not in q['case']]
            facts['lone']=checks
            if not checks:issues.append('沙鹰不在独左实测名单，且不使用双手托持')
            elif not all(q['passed']for q in checks):issues.append('切组通过，左轮局部换弹检查的备用弹来源失效')
            else:issues.append('两组独左激活与切空通过，仍缺生产工具占手的运行记录')
        elif g=='PI-DUAL':
            sample=legs['arm_samples'].get(cid+'/base')
            facts.update(dual=sample,selfReload=[q for q in subset(r,'/') if '/set_'not in q['case']]if r==l else [])
            if sample:
                issues.append('双侧绑定已加载。手臂深度超限 %d 条，开场上身动作检查未过，需按正式加载次序重测'%len(sample['fails']))
            else:issues.append('双持原生体态入口未含沙鹰')
            issues.append('弹药核验使用旧储备字段。未做逐组合远端实测')
        elif g=='PI-MAIN':
            equiprow=e.get(a+'__'+b)
            facts.update(draw=equiprow,offhandPhases='Lower / Reload / Raise',lowerS='shield-dependent' if l=='SHD'else .30 if l in ('DAG','KUK','AXE')else .55,raiseS='shield-dependent'if l=='SHD'else .4)
            if equiprow and equiprow['pass']:
                issues.append('实际拔枪、让手及回待机通过。缺改造后副手收回、换弹和恢复的整段运行证据')
            else:issues.append('已核对持握入口，缺'+x['off']+'配枪的格挡、施法或持火切换与换弹回握实测')
        elif g=='PI-OFF':
            test=subset(l,'staff')if r=='STF'else []
            facts.update(staff=test)
            issues.append(('法杖两组左枪装配及切空均通过。'if test and all(q['passed']for q in test)else '已核对独立左枪及主手避让分支。')+'缺此搭配的射击、换弹及有效服务端回执')
        facts['problems']=issues
        write(g,cid,'受阻'if issues else '通过','。'.join(issues),facts)
    for cid,g,who,slot,name,key,code,goal,source in d['mods']:
        h=cid.split('/')[0]
        if cid.endswith('/BASE'):
            q=fit['bases'].get(cid)
            facts=dict(resources=q,source=source,expected=goal,related=[k for k,v in pairs.items()if h in k.split('-')and v['handContracts']])
            write(g,cid,'受阻',('组件回执未取得，已核对占手和让位代码。'if not q else '本体资源、占手条件和让位代码已核对。')+'缺实际切换与动作互斥记录。',facts)
            continue
        part=parts[cid];ob=fit['attachments'].get(cid);resources=part['resources']
        bad=[p for p in resources if p not in assets['assets'] and p not in packageSeats['properties']]
        checks=[p for p in part['orderedCases']if not fit['pairs'].get(p)]
        facts=dict(catalog=source,expected=goal,assetCoverage=part,observedInterface=ob,unresolved=bad,missingHosts=checks,componentError=errors.get(cid))
        facts['serializedProperties']=packageSeats['cases'][cid]
        if code=='规则排除':
            check(not part['roles']and not part['orderedCases']and key in ('thermal_scope','secondary_shield'),cid)
            write(g,cid,'确认排除',('热成像明确排除手枪' if key=='thermal_scope'else 'SD-01 仅适用于长枪名单，独立副手小圆盾不受此限制')+'，已核对当前宿主及公共目录合并过滤。',facts)
            continue
        issues=[]
        if not ob and not fit['attachments']:
            if '/underbarrel/'not in cid:issues.append('组件审查排队超时，尚未执行')
            if bad:issues.append('缺少部件资源')
        elif not ob or bad or checks or cid in errors:issues.append('组件或资源未通过，详见 componentError、unresolved 和 missingHosts')
        if part.get('mount_absent'):issues.append('握把骨缺失')
        if g=='PI-OTHER':
            # Component fit and binding, distinct from actually running the gameplay and multiplayer state machines.
            roles=part['roles']
            cases=part['orderedCases']
            facts['context']={'main':sum(v.startswith(h+'-')for v in cases),'off':sum(v.endswith('-'+h)for v in cases)}
            facts['equipEvidence']=[e[defs[p.split('-')[0]]+'__'+defs[h]] for p in cases if p.endswith('-'+h)and defs[p.split('-')[0]]+'__'+defs[h]in e]
            facts['baseStaffCases']=[q for z in gun for q in subset(z,'staff')]if h=='STF'else []
            if h=='SHD':facts['braceEvidence']=fit['bases'].get('SHD/BRACE')
            issues.append('材质或网格及适用手位已核对，尚缺装上该选项后逐搭配的动作与属性运行证据')
        else:
            sl=cid.split('/')[1]
            facts['activeMountCount']=len((ob or {}).get('hostBones',{}))
            facts['triggerCheck']=stat.get(cid)
            subsetRows={i:v for i,v in legs['arm_samples'].items()if i.startswith(h+'-')and i.endswith('/'+key)}
            facts['nativeVariants']=list(subsetRows)
            if subsetRows and sl!='underbarrel':issues.append('原生双持挂件检查有实测，关联手臂深度仍超限')
            if sl=='underbarrel':
                facts['singleHandLimits']=grip[cid]
                check(gripFrames['options'][cid]['conditions']==grip[cid]['conditions'] and gripFrames['options'][cid]['mesh']in resources,cid)
                facts['motionReview']='RSH12-frames.json'
                if len(gripFrames['hosts'])!=5 or any(metadata[h]['clipDiff']for h in gripFrames['hosts']) or any(v['minAbsScale']<=.0001 for v in gripFrames['frames'].values()):
                    issues.append('前握把局部挂点或持握动画通道未通过')
                if fit['attachments'] and (facts['activeMountCount']!=5 or not (ob or {}).get('meshes')):issues.append('前握把接口未覆盖五种状态')
                if not issues:
                    write(g,cid,'通过','只核销该行的前握把限制。UE 读回宿主及动画，按真实动作通道核对五种状态的局部挂点，复算两组 48 个手位条件。单手去收益、保留代价。整枪体态、交互装卸及联机另计。',facts)
                    continue
            if h=='HG04'and sl=='body':issues.append('左枪混持及独左的专用骨架与基础动作骨架名不同，需确认回放')
            if sl=='trigger':issues.append('纯数值扳机的实例分流和数值已核，缺装配后实际射击切换')
            if sl=='reload_device':issues.append('装填器和容量已区分，弹药检查旧接口未过')
            if sl=='magazine':issues.append('满空匣路径已核，需按实际换弹时钟观察独立手的落匣和接匣')
            if sl=='reargrip':issues.append('握把挂骨已核，缺实装切换时贴面与原握把隐藏的回读')
            if sl=='tactical':issues.append('需逐手核对标记弹装填及发射'if key=='smart_marker_launcher'else '挂点已读，装上后的左右手发射方向与远端表现待测')
            if sl in ('optic','muzzle','grip_body'):issues.append('需逐手核对当前枪身的实装、切换及恢复')
            if not issues:issues.append('已核对配置、资源和适用枪身接口。缺按实例实装后切换与拆装恢复记录')
        write(g,cid,'受阻'if issues else '通过','。'.join(issues),facts)
    return details,metadata
def output():
    verify_data()
    print('configuration keys with code references',field_refs())
    details,metadata=receipts()
    for k in nativefiles:
        if (native/(k+'.json')).is_file():capture(native/(k+'.json'))
    capture(OUT/'PackageSeats.json')
    capture(OUT/'RSH12-frames.json')
    if (OUT/'queue.json').is_file():capture(OUT/'queue.json')
    for p in HERE.glob('*.py'):capture(p)
    for k,v in d['pkgs'].items():check(filehash(path(k))==v['sha'],'changed package '+k)
    for k,v in inputs.items():check(filehash(ROOT/k)==v,'changed source '+k)
    v10='/Game/Characters/ModularOutfit20260924/BareSkinV10/MI_BareSkinV10'
    mats={}
    for m in GUNS:
        for rig in load(MASTER/(m+'.json'))['release']['rigs'].values():
            if not rig.get('skeleton'):continue
            check(any(x and x.split('.')[0]==v10 for x in rig['materials']),rig['asset'])
            mats[rig['asset']]=[n for n,x in enumerate(rig['materials'])if x and x.split('.')[0]==v10]
    check(len(mats)==68 and path(v10).exists(),'V10')
    capture(path(v10))
    save(OUT/'source-digests.json',dict(inputs=inputs,evidence=proof,bareSkinMaterial=v10,hostMaterialSlots=mats))
    save(OUT/'hosts.json',dict(hosts=d['hosts'],donorTracks=d['donors'],handContracts=hand,clips=metadata,bodyProfiles=d['wear'],resources=d['pkgs'],consumers=d['consumers']))
    save(OUT/'diagnostics.json',legs)
    counts={}
    for g,records in details.items():
        states={k:v['result']for k,v in records.items()};counts[g]=dict(Counter(states.values()))
        entry=byid[g]
        save(OUT/(g+'.json'),dict(id=g,scope=entry[2],base=entry[9],cases=states,passed='受阻'not in states.values(),blocked=[k for k,v in states.items()if v=='受阻'],
            files=[(OUT/x).relative_to(ROOT).as_posix()for x in ('source-digests.json','hosts.json','diagnostics.json','PackageSeats.json','RSH12-frames.json')]+[(native/(k+'.json')).relative_to(ROOT).as_posix()for k in nativefiles if (native/(k+'.json')).is_file()],
            checks=records))
    print(counts)
    check(sum(sum(q.values())for q in counts.values())==360,'incomplete audit')
    save(OUT/'totals.json',counts)
if __name__=='__main__':output()
