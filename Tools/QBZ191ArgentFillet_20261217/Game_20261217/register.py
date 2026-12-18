"""Apply only the QBZ-191 Argent R3.1 catalog rows. Keeps unrelated, in-progress JSON edits intact."""
import json,re,shutil
from pathlib import Path
t=Path(__file__).resolve().parent;root=t.parents[2]
c=root/'Content/ColdSteelData'
work=root/'Work'/t.parent.name/t.name
author=Path('F:/FPSGAMEData/ArtProduction')/t.parent.name/t.name
backup=author/'CatalogBefore';backup.mkdir(parents=True,exist_ok=True)
wid='ue_qbz191';bid='qbz191_argent_system'
sk='SK_QBZ191_Argent_Manny'
saved=json.loads((work/'saved.json').read_text(encoding='utf-8-sig'))['meshes']
key=saved[sk]['package']
base='/Game/Weapons/QBZ191/RearGrip20260913/SK_QBZ191_Manny.SK_QBZ191_Manny'
arms=[i for i,k in enumerate(saved[sk]['slots']) if k in ['MI_Manny_01','MI_Manny_02']]
if len(arms)!=2:raise RuntimeError('Missing source arm slots')
plan='mod_plan_'+wid+'_body_'+bid
def obj(name,idx):
 return saved[name if name==sk else 'SM_QBZ191_ARG_'+name][idx]
def choice(id,name,desc,mesh=None,special=None):
 d=dict(id=id,name=name,description=desc,effects=[],stats={},special_effects=special or [])
 if mesh:d['mesh']=obj(mesh,'package')
 return d
body=choice(bid,'散热鳞甲枪机系统','七片银色鳞甲沿护木层叠排开，前端收成一对分叉的弧面。',sk,
    ['鳞甲散热｜使用本枪射击并击杀目标后，鳞甲从机匣向枪口依次抬起、复位。内层红光随之明灭，白色蒸汽从两侧逸出。'])
parts={
 'muzzle':[choice('qbz191_argent_brake','鳞甲补偿器','深灰色双叉外壳，斜槽边缘露出银色切面。','CrownFactory')],
 'stock':[choice('qbz191_argent_stock','鳞甲后托','碳纤维上梁与银色镂空框架相接，尾端覆有深色缓冲垫。','Stock')],
 'reargrip':[choice('qbz191_argent_grip','鳞甲后握把','收腰握把两侧嵌有斜纹饰片，底部饰有一条橙色短线。','Grip')]}
def pretty(o,n):
 return json.dumps(o,indent=2,ensure_ascii=False).replace('\n','\n'+' '*n)
def change(fn,callback):
 p=c/fn; buf=p.read_bytes();encoding='utf-8-sig' if buf.startswith(b'\xef\xbb\xbf') else 'utf-8'
 nl='\r\n' if b'\r\n' in buf else '\n'
 text=buf.decode(encoding).replace('\r\n','\n')
 replacement=callback(text)
 if text==replacement:return
 if not (backup/fn).exists():(backup/fn).write_bytes(buf)
 if buf!=p.read_bytes():raise RuntimeError('Concurrent edit in '+fn)
 json.loads(replacement)
 p.write_bytes(replacement.replace('\n',nl).encode(encoding))
 print('REGISTERED',fn,flush=True)
def guns(s):
 anchor=s.index('"id": "ue_qbz191"');a=s.rindex('{',0,anchor);d,count=json.JSONDecoder().raw_decode(s[a:])
 if 'body' not in d['allowed']:d['allowed'].insert(0,'body')
 opts=d['options']
 if 'body' not in opts:
  opts={'body':[choice('false','QBZ-191 原厂枪身','使用原厂枪身外观。')],**opts}
 for slot,rows in [('body',[body]),*parts.items()]:
  keys={o['id'] for o in rows}
  opts[slot]=[o for o in opts[slot] if o.get('id') not in keys]+rows
 d['options']=opts
 return s[:a]+pretty(d,4)+s[a+count:]
def outfits(s):
 if key in s:return s
 anchor=json.dumps(base)+': '
 for pos in reversed([m.start() for m in re.finditer(re.escape(anchor),s)]):
  a=pos+len(anchor);n=pos-1-s.rfind('\n',0,pos)
  d,count=json.JSONDecoder().raw_decode(s[a:])
  d['hide_source_materials']=arms
  s=s[:a+count]+',\n'+' '*n+json.dumps(key)+': '+pretty(d,n)+s[a+count:]
 return s
def items(s):
 old=json.loads(s)
 row=old['mod_plan_ue_qbz191_body_qbz191_obsidian_system'].copy()
 title='改造设计图·QBZ-191·'+body['name']
 row.update(id=plan,name=title,mod_option=bid,mod_option_name=body['name'],mod_weapons=[wid],mod_scope_label='QBZ-191',icon_fallback=title,
  desc='学习后可在工匠改造台为 QBZ-191 安装散热鳞甲枪机系统及配套的补偿器、后握把和后托。射击击杀目标后，鳞甲依次起伏，内层亮起红光并喷出蒸汽。已学会的设计图可以出售。',
  stats=[dict(name='改造档位',value='传说级改造'),dict(name='适用武器',value='QBZ-191'),dict(name='安装槽位',value='枪身主体')])
 if plan in old:
  a=s.index(json.dumps(plan)+': ')+len(json.dumps(plan)+': ');_,n=json.JSONDecoder().raw_decode(s[a:]);return s[:a]+pretty(row,2)+s[a+n:]
 b=s.rfind('}')
 return s[:b].rstrip()+',\n  '+json.dumps(plan)+': '+pretty(row,2)+'\n'+s[b:]
change('modular_outfits.json',outfits)
change('items.json',items)
change('gunsmith.json',guns)
(author/'catalog.json').write_text(json.dumps(dict(weapon=wid,body=body,parts=parts,design=plan,arms=arms),ensure_ascii=False,indent=2),encoding='utf-8')
for f in ('saved.json','base_slots.json','icons_source.json','icons.json'):
 shutil.copyfile(work/f,author/f)
