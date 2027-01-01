"""Read-only, January 2027 scope of the pistol follow-up. No simulated runtime pass."""
import hashlib, json, re
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT/'Source/FPSGAME'
DATA = (ROOT/'Content').resolve()/'ColdSteelData'
MASTER = ROOT/'SourceAssets/ProductionMasters_20261228/PistolEditions'
R19 = DATA.parents[1]/'ArtProduction/StorageLayout/PistolCloseout-20261231-2333'
GUNS = ['M1911','PitViper2011','G18','DesertEagle','DanWesson715','RSH12']
SLOTS = dict(body='枪身',optic='瞄具',muzzle='枪口',trigger='扳机',magazine='弹匣',tactical='战术挂件',reargrip='握把与表面',underbarrel='前握把',grip_body='握把主体',reload_device='装填器')
BLADE = ['ue_kukri','ue_tactical_hatchet','ue_crystal_dagger']
BOOK='ue_alchemy_spellbook'
TORCH='ue_wooden_torch'
STAFF='ue_apprentice_staff'
SHIELD='ue_wooden_buckler'
def check(ok,msg):
    if not ok: raise ValueError(msg)
def collect():
    hashes={}
    def data(path, as_json=True):
        b=path.read_bytes()
        name=path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.as_posix()
        hashes[name]=hashlib.sha256(b).hexdigest()
        return json.loads(b) if as_json else b.decode('utf-8-sig')
    def trace(file,*terms):
        lines=data(SRC/file,False).splitlines()
        indices=[next((j for j,line in enumerate(lines,1)if term in line),0)for term in terms]
        check(all(indices),(file,terms,indices))
        return Path(file).name+' '+', '.join(str(i)for i in indices)
    def read(name):return data(DATA/(name+'.json'))
    equip=trace('Weapons/PistolDualEquipment.cpp','FPistolWieldSlots ResolvePistolSlots','bMW19Akimbo=IsPair()', 'const bool OffhandOnly=E.Staff','LoadHand(0,','CopyLeftAttachments(const')
    akimbo=trace('Weapons/DualAkimboMW19Assets.h','return IsSemiAuto(Id) || IsRevolver(Id)','inline FString MeshPath')
    sprint=trace('Weapons/PistolFamilyR3.h','bool SupportsPair')
    off=trace('Weapons/Kukri/OffhandKukriComponent.cpp','Primary&&ColdSteelInventory::IsDualPistol(*Primary)')
    stance=trace('Weapons/PistolMixedCarry.h','enum class EPrimary','FClearance ForPrimary')
    torch=trace('Weapons/WoodenTorchComponent.cpp','bPistolMain = Main')
    shield=trace('Weapons/WeaponStatEvaluation.cpp','CanPairFirearmWithActiveShield','ColdSteelInventory::IsDualPistol(*Item)')
    book=trace('Weapons/Spellbook/SpellbookComponent.cpp','bMainHand=!Active','Active=Item&&Item->Definition')
    net=trace('Multiplayer/ColdSteelPlayerHitValidation.cpp','if(Left && ((Main','const auto Parts=G->Installed(*Gun)')
    slots=trace('UI/ColdSteelInventoryRules.cpp','bool CanEquip(','if(Type==TEXT("staff"))return Slot==6','if(Slot==6||Slot==9) return','if(Slot==8||Slot==11) return')
    lone=trace('UI/ColdSteelInventoryTypes.h','const FColdSteelItem* LoneOffhandPistol')
    one=trace('Weapons/LonePistolTwoHandAssets.h','inline bool Supports')
    grip=trace('Weapons/GunsmithSystem.cpp','bool UGunsmithSystem::HasUnsupportedForegrip','if(bUnsupportedForegrip')
    common=trace('Weapons/GunsmithSystem.cpp','if(Id==SmartMarkerLauncher::Id &&','if(Id==SecondaryShield::Id&&!','if(Slot.Key==TEXT("optic")&&Id==ThermalScopeAssets::Id')
    trace('Weapons/PistolGripSurface.cpp','pistol_grip_surface_options','exclusive_options')
    trace('Weapons/WarhammerGunsmith.cpp','options_library','options_column','if(Excluded.Contains')
    trace('Characters/FPSPlayerBodyEquipment.cpp','if(Pawn->IsDualWieldingPistols())')
    trace('Weapons/WoodenTorchItem.h','return IsStaff(Item) || IsWoodenTorch(Item)')
    trace('Weapons/Kukri/KukriWeaponComponent.cpp','return ColdSteelInventory::UsesKukriMoveset(Item)')
    trace('Weapons/Shield/OffhandShieldComponent.cpp','Shield = ActiveModel->ActiveShield()')
    items=read('items');items.update(read('staffs'));gs=read('gunsmith')
    candidates={x['id']:x for x in gs['weapons']}
    guns={};base=[];conditions=[];parts=[]
    for i,name in enumerate(GUNS,1):
        group='HG%02d'%i
        idx=data(MASTER/(name+'.json'))
        done=data(R19/group/'completed.json')
        check(done['group']==idx['group']==group and done['details']['pre']==done['details']['post'],group)
        check(idx['release']['options']==idx['records']['options'],group)
        id=idx['records']['gun'];guns[id]=group
        base.append([group,id,items[id]['name'],len(idx['release']['bones']),len(idx['release']['animations'])])
    check(set(guns)=={k for k,v in items.items()if v.get('weaponType')=='pistol'},'pistol catalog changed')
    blades={k for k,t in items.items()if not t.get('isTwoHanded')and (t.get('weaponType')=='kukri'or t.get('melee_animation_family')=='kukri')}
    check(blades==set(BLADE),blades)
    check({k for k,t in items.items()if t.get('weaponType')=='staff'and not t.get('isTwoHanded')}=={STAFF},'staff roster')
    def allow(file,method):
        text=data(SRC/'Weapons'/file,False)
        block=text.split(method+'(',1)[1].split('{',1)[1].split('}',1)[0]
        return set(re.findall(r'TEXT\("(ue_[a-zA-Z_0-9]+)"\)',block))
    check(set(guns)==allow('DualAkimboMW19Assets.h','IsRevolver')|allow('DualAkimboMW19Assets.h','IsSemiAuto'),'pair roster changed')
    check(set(guns)==allow('ThermalScopeAssets.h','IsPistolDefinition') and not (set(guns)&allow('SecondaryShield.h','Supports')),'device exclusions changed')
    check(set(guns)==allow('SmartMarkerLauncher.h','Supports')and not(set(guns)&allow('TacticalDeviceVariants.h','SupportsSecondary')),'mount rules changed')
    alone=allow('LonePistolTwoHandAssets.h','Supports')
    check(set(guns)-alone=={'ue_desert_eagle'},'lone host changed')
    short={**guns,BLADE[0]:'KUK',BLADE[1]:'AXE',BLADE[2]:'DAG',BOOK:'BOOK',TORCH:'TOR',SHIELD:'SHD',STAFF:'STF','':'NONE'}
    def pair(task,a,b,mode,route,risk,src):
        conditions.append([short[a]+'-'+short[b],task,items[a]['name'] if a else '空位',items[b]['name'],mode,route,risk,src])
    for a,group in guns.items():
        for b in guns:
            risk='同款分实例，左右安装件和弹药不可串用' if a==b else '互换主副手后重查双侧动作、挂件与弹药'
            risk+='。含左轮，分开核对弹巢和装填器' if any(t in ('HG05','HG06')for t in (group,guns[b]))else '。另查四枪配对冲刺'
            pair('PI-DUAL',a,b,'双手枪','双持按武器实例加载两手',risk,equip+' · '+akimbo+' · '+sprint)
        for b in [*BLADE,SHIELD,BOOK,TORCH]:
            via,text={SHIELD:(shield,'持盾支撑、格挡与举枪'),BOOK:(book,'施法占手、收书和换弹'),TORCH:(torch,'持火把、收起和恢复')}.get(b,(off,'副手近战、命中归属与回握'))
            pair('PI-MAIN',a,b,'主手手枪','主手枪与独立副手组件',text+'。复核主手配件和副手改造',via+' · '+slots)
        for b in [*BLADE,STAFF,TORCH]:
            pair('PI-OFF',b,a,'副手手枪','独立左手枪，主手分姿态','射击、避让、换弹、切换与挂点。'+('核对前握把收益限制' if group=='HG06' else '核对主副手实例'),equip+' · '+stance+' · '+net)
        pair('PI-EDGE',BOOK,a,'待判定','主手可放书，左手枪启用条件未含书','先确认是否应支持，再核装备、表现与服务端判定',slots+' · '+equip+' · '+net)
        pair('PI-EDGE','',a,'仅副手有枪','独左双手托持入口' if a in alone else '沙鹰不走独左双手托持','两组武器槽、空手切换与工具占手，勿跨组取枪',lone+' · '+one)
        pair('PI-EDGE',SHIELD,a,'反向限制','盾为副手物品','主手放盾应按槽位规则处理',slots)
        pair('PI-EDGE',a,STAFF,'反向限制','长杖限主手','副手放长杖应按槽位规则处理',slots)
        w=candidates[a];check(w.get('inherit_common_options',True),a)
        record=data(MASTER/(GUNS[int(group[2:])-1]+'.json'))['records']
        for slot in w['allowed']:
            own=w['options'].get(slot,[]);pool=gs['common_options'].get(slot,[])
            if slot=='reargrip'and w.get('pistol_grip_surface',{}).get('mesh'):
                own=gs['pistol_grip_surface_options']+w['pistol_grip_surface'].get('exclusive_options',[])
            check([p['id']for p in own+pool]==record['options'][slot],(a,slot,'changed candidate list'))
            for option in own+pool:
                key=option['id']
                if key=='false':continue
                verdict='目录候选';reason='核实实际安装、左右手和拆装恢复'
                if key=='thermal_scope':verdict='规则排除';reason='热成像镜不支持手枪 · ThermalScopeAssets.h'
                if key=='secondary_shield':verdict='规则排除';reason='SD-01 不在手枪白名单 · SecondaryShield.h'
                if key=='smart_marker_launcher':reason='按枪型及弹种分开核对装填、发射和残留'
                if key=='blessed_laser':reason='核对左手挂点、光束起点与远端表现'
                if slot=='body':reason='核对宿主切换、联动配件、换弹和组装规则'
                if slot=='underbarrel':reason='单手 RSH-12 保留代价，限制支撑收益 · '+grip
                if slot=='reload_device':reason='715 六发与 RSH-12 五发装填器分别核对'
                if slot=='magazine':reason='核对满空匣、接匣与独立手落匣'
                if key=='legendary_full_auto_trigger':reason='射击模式随实例，另查手炮单发限制'
                if slot=='reargrip':reason='核对贴面与替换件、专属握把及枪身限制'
                parts.append([group+'/'+slot+'/'+key,'PI-MODS',items[a]['name'],SLOTS[slot],option['name'],key,verdict,reason,'gunsmith.json · '+common if option in pool else 'gunsmith.json · '+a])
    for id,label in [(BLADE[0],'kukri'),(BLADE[1],'tactical-hatchet'),(BLADE[2],'crystal-dagger'),(SHIELD,'shield'),(STAFF,'staff')]:
        file=label+'-gunsmith'
        catalog=read(file)
        check(catalog.get('weapon',None)==id or id in [w['id']for w in catalog.get('weapons',[])],file)
        for col in catalog['columns']:
            pool=[(v,file)for v in col.get('options',[])]
            if 'options_library'in col:
                source=Path(col['options_library']).stem;book0=read(source)
                if 'options_column'in col:book0=next(z for z in book0['columns']if z['key']==col['options_column'])
                pool.extend((x,source)for x in book0['options'])
            for x,source in pool:
                key=x['id']
                if key=='false'or key in col.get('excluded_options',[]):continue
                parts.append([short[id]+'/'+col['key']+'/'+key,'PI-OTHER',items[id]['name'],col['name'],x['name'],key,'搭配侧候选','按合法手位核对改造后的动作、让位和属性',source+'.json'])
    for item in (TORCH,BOOK):
        parts.append([short[item]+'/BASE','PI-OTHER',items[item]['name'],'本体','占手与恢复','—','未见独立改造表','核对装备、切换与动作互斥，不计入改造数量','items.json'])
    for rows in (conditions,parts):check(len({a[0]for a in rows})==len(rows),'duplicate identity')
    return dict(hosts=base,pairs=conditions,mods=parts,inputs=hashes,counts=dict(pairs=dict(Counter(t[4]for t in conditions)),mods=dict(Counter(t[6]for t in parts))))
if __name__=='__main__':print(json.dumps(collect()['counts'],ensure_ascii=False))
