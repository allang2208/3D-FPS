"""Add only two shared magazine entries. Preserve existing item and mod identities."""
from pathlib import Path
import json,copy,re,os
tool=Path(__file__).resolve().parent;root=tool.parents[1];cat=root/'Content/ColdSteelData'
w=root/'Work'/tool.name;release=Path('F:/FPSGAMEData/ArtProduction')/tool.name
bak=release/'Before';bak.mkdir(exist_ok=True)
families={'ue_qbz191':'191','ue_lmg201':'201'}
versions=('qbz191_obsidian_magazine','polymer_extended_magazine')
specs=(('聚合物透明弹匣',25,10,0),('聚合物透明加长弹匣',15,8,10))
def option(i,family):
 name,rate,ads,extra=specs[i]
 speed=100./(100+rate)
 stats={'reload_mult':speed,'empty_reload_mult':speed,'ads_percent':-ads/100.}
 effects=[{'text':f'换弹速度+{rate}%','benefit':1},{'text':f'开镜耗时-{ads}%','benefit':1}]
 if extra:
  stats['mag_delta']=extra
  effects.append({'text':'弹匣容量+10发','benefit':1})
 mesh='SM_Polymer_'+family+('_Long' if i else '_Standard')
 return dict(id=versions[i],name=name,
  description='沿弧面延续的压纹，烟色透明外壳下可看到剩余弹量。' if i else '烟色聚合物外壳配有交错压纹，透过侧面可看到剩余弹量。',
  mesh=f'/Game/Weapons/{tool.name}/{mesh}.{mesh}',effects=effects,stats=stats,special_effects=[])
def put(fn,fnc):
 path=cat/fn
 before=path.read_bytes()
 enc='utf-8-sig' if before.startswith(b'\xef\xbb\xbf') else 'utf-8'
 nl='\r\n' if b'\r\n' in before else '\n'
 text=before.decode(enc).replace('\r\n','\n')
 new=fnc(text)
 if text==new:return
 if not (bak/fn).exists():(bak/fn).write_bytes(before)
 if path.read_bytes()!=before:raise RuntimeError('Concurrent change '+fn)
 path.write_bytes(new.replace('\n',nl).encode(enc))
 print(fn,flush=True)
def show(a,n):
 return json.dumps(a,ensure_ascii=False,indent=2).replace('\n','\n'+' '*n)
def guns(s):
 s=s.replace('配套外观｜保留已选改造，空槽自动配上黑曜补偿器、烟色弹匣、后握把与带托腮板的后托。各件可单独更换，不改变战斗属性。','配套改造｜保留已选配件，空槽自动配上黑曜补偿器、聚合物透明弹匣、后握把与带托腮板的后托。弹匣属性随所选型号生效。')
 for key,family in families.items():
  match=re.search('"id"\\s*:\\s*"'+key+'"',s)
  start=s.rindex('{',0,match.start());data,size=json.JSONDecoder().raw_decode(s[start:])
  idx=s.index('"options"',start,start+size)
  part=s.index('"magazine"',idx,start+size)
  loc=s.index('[',part,start+size)
  opts,L=json.JSONDecoder().raw_decode(s[loc:])
  if opts!=data['options']['magazine']:raise RuntimeError('Not a magazine option list')
  opts=[q for q in opts if q['id'] not in versions]+[option(i,family) for i in range(2)]
  n=part-s.rfind('\n',0,part)-1
  s=s[:loc]+show(opts,n)+s[loc+L:]
 return s
def items(s):
 s=s.replace('工匠改造台可分别选择补偿器、烟色弹匣、后握把和两款后托。','工匠改造台可分别选择补偿器、聚合物透明弹匣、后握把和两款后托。')
 template=json.loads(s)['mod_plan_ue_g18_magazine_g18_drum_50']
 for i,id in enumerate(versions):
  plan='mod_plan_shared_magazine_'+id
  o=option(i,'191');row=copy.deepcopy(template)
  label='QBZ-191 / 201轻机枪';title='改造设计图·'+o['name']
  effects='、'.join(e['text'] for e in o['effects'])
  row.update(id=plan,name=title,mod_option=id,mod_option_name=o['name'],
   mod_weapons=list(families),mod_scope_label=label,icon_fallback=title,
   desc=f'学习后可在工匠改造台为 QBZ-191 和 201 轻机枪选择「{o["name"]}」。{effects}。透过烟色外壳可看到剩余弹量。',
   stats=[dict(name='改造档位',value='特殊改造'),dict(name='适用武器',value=label),dict(name='安装槽位',value='弹匣')])
  k=json.dumps(plan)+': '
  if k in s:
   index=s.index(k)+len(k);_,size=json.JSONDecoder().raw_decode(s[index:])
   s=s[:index]+show(row,2)+s[index+size:]
  else:
   end=s.rfind('}');s=s[:end].rstrip()+',\n  '+k+show(row,2)+'\n'+s[end:]
 return s
put('items.json',items)
put('gunsmith.json',guns)
(release/'options.json').write_text(json.dumps({k:[option(i,v) for i in range(2)] for k,v in families.items()},ensure_ascii=False,indent=2),encoding='utf-8')
