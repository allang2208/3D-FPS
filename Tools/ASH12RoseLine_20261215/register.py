"""Add a single ASH-12 body, folio entry and clothing routes; preserve concurrent catalog edits."""
from pathlib import Path
import re,json,shutil,os,hashlib
import sys
root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parents[2]
if root not in [Path('D:/FPS3D/FPSGAME').resolve(),Path('F:/FPSGAMEData/ArtProduction/ASH12RoseLine_20261215/UE_R3/Host').resolve()]:raise ValueError(root)
game=root/'Content/ColdSteelData'
work=root/'Work/ASH12RoseLine_UE_20261215'
before=work/'Previous'
before.mkdir(exist_ok=True)
definition='ue_ash12'
option='ash12_roseline_system'
plan='mod_plan_ue_ash12_body_'+option
title='蔷薇线 · ROSELINE'
path='/Game/Weapons/ASH12/RoseLine_R3/SK_ASH12_RoseLine_Manny.SK_ASH12_RoseLine_Manny'
factory='/Game/Weapons/ASH12/Surface20260919/SK_ASH12_Surface.SK_ASH12_Surface'
dec=json.JSONDecoder()
def dump(o,n):return json.dumps(o,ensure_ascii=False,indent=2).replace('\n','\n'+' '*n)
def catalog(s):
    at=s.index('"id": "ue_ash12"')
    start=s.rindex('{',0,at)
    row,stop=dec.raw_decode(s,start)
    opts=row['options']['body']
    if any(i['id']==option for i in opts):return s
    if not any(i.get('id')=='ash12_eclipse_x_system' for i in opts):raise ValueError('Missing existing ASH-12 body options')
    value=dict(id=option,name=title,mesh=path,appearance='雾粉陶瓷 · 乳白装甲 · 烟色树脂窗',
        **json.loads((Path(__file__).parent/'Passive/roseline.json').read_text(encoding='utf-8')))
    section=s[start:stop]
    i=section.index('[',section.index('"body"',section.index('"options"')))
    _,end=dec.raw_decode(section,i)
    at=start+end-1
    before=s[:at].rstrip()
    return before+',\n          '+dump(value,10)+s[len(before):]
def plans(s):
    if '"'+plan+'":' in s:return s
    reference='mod_plan_ue_ash12_body_ash12_eclipse_x_system'
    offset=s.index('  "'+reference+'":')
    template,_=dec.raw_decode(s,s.index('{',offset))
    name='改造设计图·ASH-12·'+title
    template.update(id=plan,name=name,icon_fallback=name,mod_option=option,mod_option_name=title,mod_weapons=[definition],mod_scope_label='ASH-12',
        desc='在背包中使用后，永久解锁工匠改造台的「蔷薇线 · ROSELINE」枪身。重复获得的设计图可出售。',
        stats=[dict(name='改造档位',value='传说级改造'),dict(name='适用武器',value='ASH-12'),dict(name='安装槽位',value='枪身主体')])
    return s[:offset]+'  "'+plan+'": '+dump(template,2)+',\n'+s[offset:]
def clothing(s):
    # Each character keeps its own sleeve, glove and BareSkin mappings.
    if '"'+path+'"' in s:return s
    for hit in reversed(list(re.finditer(r'^( *)"'+re.escape(factory)+r'"\s*:\s*',s,re.M))):
        row,stop=dec.raw_decode(s,hit.end())
        indent=hit[1]
        # Re-running after a parallel update must not add a second key.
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
        tmp=dest.with_name(name+'.roseline-r3.tmp')
        tmp.write_bytes(target)
        if dest.read_bytes()!=raw:continue
        os.replace(tmp,dest)
        changes[name]=dict(previous=sha(raw),applied=sha(target))
        (work/'changes.json').write_text(json.dumps(changes,indent=2))
        print(name,sha(raw),sha(target))
        return
    raise RuntimeError('Catalog moved: '+name)
for file,func in [('modular_outfits.json',clothing),('items.json',plans),('gunsmith.json',catalog)]:update(file,func)
