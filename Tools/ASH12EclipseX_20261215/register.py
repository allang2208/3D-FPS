"""Add a single ASH-12 body, folio entry and clothing routes; preserve concurrent catalog edits."""
from pathlib import Path
import re,json,shutil,os,hashlib
root=Path(__file__).resolve().parents[2]
game=root/'Content/ColdSteelData'
work=root/'Work/ASH12EclipseX_UE_20261215'
before=work/'Previous'
before.mkdir(exist_ok=True)
definition='ue_ash12'
option='ash12_eclipse_x_system'
plan='mod_plan_ue_ash12_body_'+option
title='赤蚀 · ECLIPSE-X'
path='/Game/Weapons/ASH12/EclipseX_R3/SK_ASH12_EclipseX_Manny.SK_ASH12_EclipseX_Manny'
factory='/Game/Weapons/ASH12/Surface20260919/SK_ASH12_Surface.SK_ASH12_Surface'
dec=json.JSONDecoder()
def dump(o,n):return json.dumps(o,ensure_ascii=False,indent=2).replace('\n','\n'+' '*n)
def catalog(s):
    at=s.index('"id": "ue_ash12"')
    start=s.rindex('{',0,at)
    row,stop=dec.raw_decode(s,start)
    opts=row['options']
    if 'body' in opts and not any(r['id']==option for r in opts['body']):raise ValueError('Concurrent body option present; merge its existing list')
    if 'body' in opts:return s
    std={'id':'false','name':'ASH-12 原厂枪身','appearance':'深灰缎面 · 原厂护木','description':'恢复 ASH-12 的标准枪身。','effects':[],'stats':{},'special_effects':[]}
    ex={'id':option,'name':title,'mesh':path,'appearance':'朱红叠甲 · 日蚀光环 · 琥珀灯窗','description':'ASH-12 专属传说外观，保留原有战斗属性。','effects':[],'stats':{},'special_effects':[]}
    section=s[start:stop]
    def add(field,deli,payload):
        nonlocal section
        p=section.index(deli,section.index('"'+field+'"'))+1
        section=section[:p]+'\n        '+payload+','+section[p:]
    if 'body' not in row['allowed']:add('allowed','[','"body"')
    add('options','{','"body": '+dump([std,ex],8))
    return s[:start]+section+s[stop:]
def plans(s):
    if '"'+plan+'":' in s:return s
    reference='mod_plan_ue_m16a2_body_m16a2_astral_orrery_system'
    offset=s.index('  "'+reference+'":')
    template,_=dec.raw_decode(s,s.index('{',offset))
    name='改造设计图·ASH-12·'+title
    template.update(id=plan,name=name,icon_fallback=name,mod_option=option,mod_option_name=title,mod_weapons=[definition],mod_scope_label='ASH-12',
        desc='红绳封装的 ASH-12 传说改造设计图。在背包中使用一卷，记入《设计图册》，永久解锁工匠改造台的「赤蚀 · ECLIPSE-X」枪身外观。已学会的设计图可在商店出售。',
        stats=[dict(name='改造档位',value='传说级改造'),dict(name='适用武器',value='ASH-12'),dict(name='安装槽位',value='枪身主体')])
    return s[:offset]+'  "'+plan+'": '+dump(template,2)+',\n'+s[offset:]
def clothing(s):
    # Each character keeps its own sleeve, glove and BareSkin mappings.
    for hit in reversed(list(re.finditer(r'^( *)"'+re.escape(factory)+r'"\s*:\s*',s,re.M))):
        row,stop=dec.raw_decode(s,hit.end())
        indent=hit[1]
        # Re-running after a parallel update must not add a second key.
        if re.search('^'+indent+'"'+re.escape(path)+'":',s,re.M):continue
        s=s[:hit.start()]+indent+'"'+path+'": '+s[hit.end():stop]+',\n'+s[hit.start():]
    return s
changes={}
def sha(b):return hashlib.sha256(b).hexdigest()
def update(name,callback):
    dest=game/name
    for attempt in range(4):
        raw=dest.read_bytes()
        old=raw.decode('utf-8-sig')
        sep='\r\n' if '\r\n' in old else '\n'
        new=callback(old.replace('\r\n','\n')).replace('\n',sep)
        if old==new:return
        target=new.encode('utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8')
        (before/(name+'.'+sha(raw)[:16])).write_bytes(raw)
        tmp=dest.with_name(name+'.eclipse-x-r3.tmp')
        tmp.write_bytes(target)
        if dest.read_bytes()!=raw:continue
        os.replace(tmp,dest)
        changes[name]=dict(previous=sha(raw),applied=sha(target))
        (work/'changes.json').write_text(json.dumps(changes,indent=2))
        print(name,sha(raw),sha(target))
        return
    raise RuntimeError('Catalog moved: '+name)
for file,func in [('modular_outfits.json',clothing),('items.json',plans),('gunsmith.json',catalog)]:update(file,func)
