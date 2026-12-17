"""Apply only ASH-12 signature rows. Preserve every other weapon and item in the live data files."""
from pathlib import Path
import copy,hashlib,json,os,tempfile
T=Path(__file__).resolve().parent
D=T.parents[1]
W=D/'Work/ASH12SignatureParts_20261217'
data=D/'Content/ColdSteelData'
parts=json.loads((T/'parts.json').read_text(encoding='utf-8'))
def sha(b):return hashlib.sha256(b).hexdigest()
def encode(obj,n,nl):return json.dumps(obj,indent=2,ensure_ascii=False).replace('\n',nl+' '*n)
def options(text,doc,nl):
 weapon,=[w for w in doc['weapons'] if w['id']=='ue_ash12']
 start=text.rindex('{',0,text.index('"id": "ue_ash12"'))
 original,end=json.JSONDecoder().raw_decode(text,start)
 if original!=weapon:raise RuntimeError('ASH identity changed')
 opts=weapon['options']
 for cat,bunch in parts.items():
  for part in bunch:
   dest=next((r for r in opts[cat] if r['id']==part['id']),None)
   if dest is None:opts[cat].append(part)
   else:dest.update(part)
 for slot in opts['body']:
  if slot['id'] not in ('ash12_eclipse_x_system','ash12_roseline_system'):continue
  slot['special_effects']=[s for s in slot['special_effects'] if not s.startswith('专属改造｜')]+[
   '专属改造｜解锁蚀日托腮板和两款蚀日弹匣。后托保留，可更换 ASH-12 托腮板，仅限蚀日弹匣。' if slot['id']=='ash12_eclipse_x_system' else '专属改造｜解锁蔷薇托腮板和两款蔷薇弹匣。后托保留，可更换 ASH-12 托腮板，仅限蔷薇弹匣。']
 for mag in opts['magazine']:
  if mag['id'] not in ('ash12_eclipse_magazine','ash12_eclipse_long_magazine'):continue
  mag['stats']['physical_damage_mult']=1.05
  mag['effects']=[x for x in mag['effects'] if not x['text'].startswith('物理伤害')]
  mag['effects'].insert(0,dict(text='物理伤害+5%',benefit=1))
  for effect in mag['effects']:effect['text']=effect['text'].replace('ADS 时间','开镜耗时')
 section=text[start:end]
 edits=[]
 for cat in ('stock','magazine','body'):
  begin=section.index('[',section.index('"'+cat+'": [',section.index('"options":')))
  _,stop=json.JSONDecoder().raw_decode(section,begin)
  edits.append((begin,stop,encode(opts[cat],8,nl)))
 for a,b,value in sorted(edits,reverse=True):section=section[:a]+value+section[b:]
 return text[:start]+section+text[end:],{cat:opts[cat] for cat in ('body','stock','magazine')}
def plans(text,doc,nl):
 changes={}
 for key,desc in (('ash12_eclipse_x_system','学会蚀日 · ECLIPSE-X 后，同步解锁蚀日托腮板、蚀日弹匣和长蚀日弹匣。普通命中蓄能，按 V 切换爆弹模式。'),
                  ('ash12_roseline_system','学会蔷薇线 · ROSELINE 后，同步解锁蔷薇托腮板、蔷薇弹匣和长蔷薇弹匣。重复获得的设计图可出售。')):
  name='mod_plan_ue_ash12_body_'+key
  a=text.index('{',text.index('"'+name+'":'))
  item,b=json.JSONDecoder().raw_decode(text,a)
  if item!=doc[name]:raise RuntimeError(name)
  item['desc']=desc;doc[name]=item;changes[name]=desc
  text=text[:a]+encode(item,2,nl)+text[b:]
 return text,changes
publish=[]
for name,update in [('gunsmith.json',options),('items.json',plans)]:
 path=data/name
 b=path.read_bytes()
 codec='utf-8-sig' if b.startswith(b'\xef\xbb\xbf') else 'utf-8'
 text=b.decode(codec);nl='\r\n' if '\r\n' in text else '\n'
 doc=json.loads(text);new,sub=update(text,doc,nl)
 if json.loads(new)!=doc:raise RuntimeError('Unexpected change to unrelated catalog data')
 out=new.encode(codec)
 if b!=out:
  old=W/'Before'/(name+'.'+sha(b)[:16]);old.write_bytes(b)
  publish.append((path,b,out,sub))
record={}
for path,b,out,sub in publish:
 if path.read_bytes()!=b:raise RuntimeError('Concurrent edit; preserving '+path.name)
for path,b,out,sub in publish:
 with tempfile.NamedTemporaryFile(dir=data,suffix='.tmp',prefix='ash12-sig-',delete=False) as f:f.write(out)
 if path.read_bytes()!=b:raise RuntimeError('Concurrent edit; preserving '+path.name)
 os.replace(f.name,path)
 record[path.name]=dict(original=sha(b),published=sha(out),rows=sub)
 (W/'Records/catalog.json').write_text(json.dumps(record,indent=2,ensure_ascii=False),encoding='utf8')
print('Catalog',list(record))
