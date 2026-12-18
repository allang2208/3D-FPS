"""Publish only the three Argent catalog records. Preserve unrelated shared edits."""
from pathlib import Path
import json,os,shutil
here=Path(__file__).resolve().parent
root=here.parents[2]
archive=Path('F:/FPSGAMEData/ArtProduction')/here.parent.name/here.name
backup=archive/'Before'
backup.mkdir(parents=True,exist_ok=True)
catalog=root/'Content/ColdSteelData'
key='qbz191_argent_system'
names=('gunsmith','items','status_effects')
effect='鳞甲过载｜本枪每击杀一个目标获得 1 层，最多 5 层。每层射速+5%、物理攻击力+5%。每次击杀刷新 30 秒倒计时，满层时也会刷新。倒计时结束后减少 1 层，重新计时。'
style='过载时七片鳞甲从机匣向枪口依次起伏，内层红光随之明灭，蒸汽向下、向后喷出。层数越高，鳞甲抬升越高、循环越快。'
passives=['后坐力-25%','稳定性+15%','射速+15%','暴击伤害+25%']
stats=dict(recoil_mult=.75,stability_mult=1.15,fire_interval_mult=1/1.15,crit_damage_bonus=.25)
status=dict(type='qbz191ArgentOverload',name='鳞甲过载',icon='鳞',color='#ff7439',description=effect.split('｜')[1],kind='buff',group='triggered')
def fragment(row,pad):
 return json.dumps(row,ensure_ascii=False,indent=2).replace('\n','\n'+' '*pad)
def update(s,token,fn):
 idx=s.index(token)
 a=s.rindex('{',0,idx)
 row,n=json.JSONDecoder().raw_decode(s[a:])
 pad=a-s.rfind('\n',0,a)-1
 fn(row)
 return s[:a]+fragment(row,pad)+s[a+n:]
def body(row):
 assert row['id']==key and 'Argent20261217' in row['mesh']
 row['stats']=stats
 row['effects']=[dict(text=t,benefit=1) for t in passives]
 row['special_effects']=[effect,style]
def plan(row):
 assert row['mod_option']==key
 row['desc']='学习后可在工匠改造台为 QBZ-191 安装散热鳞甲枪机系统及其配套改造。'+'、'.join(passives)+'。'+effect+'已学会的设计图可以出售。'
for name in names:
 path=catalog/(name+'.json')
 original=path.read_bytes()
 enc='utf-8-sig' if original.startswith(b'\xef\xbb\xbf') else 'utf8'
 nl='\r\n' if b'\r\n' in original else '\n'
 s=original.decode(enc).replace('\r\n','\n')
 if name=='gunsmith':
  s=update(s,'"id": "'+key+'"',body)
 elif name=='items':
  s=update(s,'"id": "mod_plan_ue_qbz191_body_'+key+'"',plan)
 else:
  types=[e['type'] for e in json.loads(s)['effects']]
  if status['type'] in types:
   s=update(s,'"type": "'+status['type']+'"',lambda row:row.update(status))
  else:
   a=s.rindex('{',0,s.index('"type": "hk416HydraulicStabilize"'))
   s=s[:a]+fragment(status,4)+',\n    '+s[a:]
 json.loads(s)
 if not (backup/path.name).exists(): (backup/path.name).write_bytes(original)
 out=s.replace('\n',nl).encode(enc)
 if out==original: continue
 tmp=path.with_suffix('.argent.tmp')
 tmp.write_bytes(out)
 if path.read_bytes()!=original:raise RuntimeError('Concurrent edit: '+path.name)
 os.replace(tmp,path)
 print('Saved',path.name)
(archive/'overload.json').write_text(json.dumps(dict(id=key,stats=stats,passives=passives,mechanic=effect,visual=style,status=status),ensure_ascii=False,indent=2),encoding='utf8')
