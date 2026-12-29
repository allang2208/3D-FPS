"""Publish just the Viper receiver, plan and first-person outfit aliases. Keep unrelated edits byte-identical."""
import json, sys, re
from pathlib import Path
from copy import deepcopy
root=Path(__file__).resolve().parents[3]
base=Path(sys.argv[1])
db=root/'Content/ColdSteelData'
backup=base/'Before'
backup.mkdir(exist_ok=True,parents=True)
rigs=json.loads((base.parent/'Model_R4/Rigs/hosts.json').read_text())
rootpkg='/Game/Weapons/PitViper2011/VectorCalibration_R4'
for pose,record in rigs.items():
    record['target']=rootpkg+'/'+Path(record['file']).stem
def object_path(pkg):return pkg+'.'+pkg.rsplit('/',1)[-1]
weapon='ue_pit_viper2011'
option='pit_viper_vector_calibration'
title='矢量标定'
def pretty(o,level):
    return json.dumps(o,indent=2,ensure_ascii=False).replace('\n','\n'+' '*level)
def editor(name,fn):
    p=db/(name+'.json');raw=p.read_bytes()
    s=raw.decode('utf-8-sig').replace('\r\n','\n')
    changed=fn(s)
    if changed==s:return
    json.loads(changed)
    if staged:
        from difflib import unified_diff
        stage=base/'Catalog'
        stage.mkdir(exist_ok=True)
        patch=unified_diff(s.splitlines(True),changed.splitlines(True),fromfile=str(p),tofile=str(p),n=2,lineterm='\n')
        (stage/(name+'.patch')).write_text(''.join(patch),encoding='utf8')
        print('Prepared VC04 catalog delta',name)
        return
    if not (backup/p.name).exists():(backup/p.name).write_bytes(raw)
    if raw!=p.read_bytes():raise RuntimeError('Concurrent edit '+name)
    enc='utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8'
    p.write_bytes(changed.replace('\n','\r\n' if b'\r\n' in raw else '\n').encode(enc))
    print('VC04',p)
def outfits(s):
    for r in rigs.values():
        src,dest=[object_path(r[k]) for k in ('source','target')]
        if dest in s:continue
        matches=list(re.finditer('(?m)^( +)'+re.escape(json.dumps(src))+': ',s))
        if not matches:raise ValueError(src)
        for m in reversed(matches):
            _,end=json.JSONDecoder().raw_decode(s,m.end())
            s=s[:end]+',\n'+m.group(1)+json.dumps(dest)+': '+s[m.end():end]+s[end:]
    return s
def guns(s):
    if '"id": "'+option+'"' in s:return s
    anchor='"id": "pit_viper_venom_bite"'
    start=s.rindex('{',0,s.index(anchor))
    _,end=json.JSONDecoder().raw_decode(s,start)
    entry=dict(id=option,name=title,name_en='Vector Calibration',mesh=object_path(rigs['single']['target']),
        description='陶瓷白长套筒配荧光色带，尾部嵌十格微型屏幕。',
        effects=[dict(text=t,benefit=1) for t in ('有效射程 +15%','腰射散布 -25%','后坐力 -10%','子弹物理伤害 +20%','暴击伤害 +25%')],
        stats=dict(range_mult=1.15,hip_spread_mult=.75,recoil_mult=.9,physical_damage_mult=1.2,crit_damage_bonus=.25),
        special_effects=['弱点充能｜每次命中敌人弱点，枪身屏幕充能 1 格，最多 10 格。目标出现橙色锁定框。',
        '精密标定｜同一敌人累计 3 次弱点命中后，橙色轮廓高亮 10 s。所有人命中必暴，按各自暴击伤害结算，每次命中刷新 10 s。'])
    return s[:end]+',\n            '+pretty(entry,12)+s[end:]
def plans(s):
    key='mod_plan_'+weapon+'_body_'+option
    if json.dumps(key) in s:return s
    ref='mod_plan_ue_pit_viper2011_body_pit_viper_venom_bite'
    ix=s.index('  "'+ref+'": ')
    rec=json.loads(s)[ref]
    label='改造设计图·Pit Viper 2011·'+title
    rec.update(id=key,name=label,mod_option=option,mod_option_name=title,icon_fallback=label,
        desc='使用后解锁 Pit Viper 2011 传说枪身「矢量标定（Vector Calibration）」。命中弱点为屏幕充能，标定目标后全队命中必定暴击。')
    return s[:ix]+'  '+json.dumps(key)+': '+pretty(rec,2)+',\n'+s[ix:]
def status(s):
    if '"type": "vectorCalibration"' in s:return s
    head=s.index('"effects": [')+len('"effects": [')
    rec=dict(type='vectorCalibration',icon='准',name='精密标定',color='#FF681B',
        description='对该目标造成的伤害必定暴击，按攻击者自身的暴击伤害计算。每次有效命中刷新至 10 s。',kind='debuff',group='combat')
    return s[:head]+'\n    '+pretty(rec,4)+','+s[head:]
staged='--stage' in sys.argv[2:]
if not staged:
    receipt=json.loads((base/'published.json').read_text())
    for rig in rigs.values():
        if object_path(rig['target']) not in receipt:raise RuntimeError('Mesh not saved '+rig['target'])
    if not (base/'outline.json').exists():raise RuntimeError('Outline still pending')
editor('modular_outfits',outfits)
editor('status_effects',status)
editor('items',plans)
editor('gunsmith',guns)
