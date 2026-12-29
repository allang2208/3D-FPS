"""Publish just the Viper receiver, plan and first-person outfit aliases. Keep unrelated edits byte-identical."""
import json, sys, re
from pathlib import Path
from copy import deepcopy
root=Path(__file__).resolve().parents[3]
base=Path(sys.argv[1])
db=root/'Content/ColdSteelData'
backup=base/'Before'
backup.mkdir(exist_ok=True,parents=True)
rigs=json.loads((base/'Rigs/hosts.json').read_text())
def object_path(pkg):return pkg+'.'+pkg.rsplit('/',1)[-1]
weapon='ue_pit_viper2011'
option='pit_viper_venom_bite'
title='剧毒蛇咬'
def pretty(o,level):
    return json.dumps(o,indent=2,ensure_ascii=False).replace('\n','\n'+' '*level)
def editor(name,fn):
    p=db/(name+'.json');raw=p.read_bytes()
    s=raw.decode('utf-8-sig').replace('\r\n','\n')
    changed=fn(s)
    if changed==s:return
    json.loads(changed)
    if not (backup/p.name).exists():(backup/p.name).write_bytes(raw)
    if raw!=p.read_bytes():raise RuntimeError('Concurrent edit '+name)
    enc='utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8'
    p.write_bytes(changed.replace('\n','\r\n' if b'\r\n' in raw else '\n').encode(enc))
    print('VB05',p)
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
    start=s.index('"id": "'+weapon+'"')
    allowed=s.index('"allowed": [',start)+len('"allowed": [')
    s=s[:allowed]+'\n        "body",'+s[allowed:]
    opts=s.index('"options": {',start)+len('"options": {')
    choices=[dict(id='false',name='原厂枪身',description='原厂深色套筒与前端补偿结构，配绿色准星。',effects=[],stats={},special_effects=[]),
        dict(id=option,name=title,mesh=object_path(rigs['single']['target']),description='加长的石墨灰枪身嵌着一管翠绿液芯，银色蛇牙扣住两端。枪口纵槽以细绿环收边，侧面刻有三道平行斜纹。',effects=[],stats={},special_effects=[])]
    s=s[:opts]+'\n        "body": '+pretty(choices,8)+','+s[opts:]
    # Retain the original slot list text if any other weapon uses the same neutral trait.
    old='瞄具、枪口、弹匣、握把防滑纹、扳机与战术挂件全部可改造'
    j=s.find(old,start,s.index('"pistol_grip_surface"',start))
    if j>=0:s=s[:j]+'枪身、'+s[j:]
    return s
def plans(s):
    key='mod_plan_'+weapon+'_body_'+option
    if json.dumps(key) in s:return s
    ref='mod_plan_ue_m1911_body_m1911_deadeye_bounty'
    ix=s.index('  "'+ref+'": ')
    # Keep the shared scroll defaults. No companion unlock or gameplay modifiers.
    rec=json.loads(s)[ref]
    label='改造设计图·Pit Viper 2011·'+title
    rec.update(id=key,name=label,mod_option=option,mod_option_name=title,mod_weapons=[weapon],
        mod_scope_label='Pit Viper 2011',icon_fallback=label,
        desc='红绳封装的传说改造设计图。在背包中使用后，解锁 Pit Viper 2011 的「剧毒蛇咬」枪身外观。')
    for row in rec['stats']:
        if row['name']=='适用武器':row['value']='Pit Viper 2011'
    return s[:ix]+'  '+json.dumps(key)+': '+pretty(rec,2)+',\n'+s[ix:]
editor('modular_outfits',outfits)
editor('gunsmith',guns)
editor('items',plans)
