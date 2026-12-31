from pathlib import Path
root=Path("Work/OutpostCombatCloseout_20261231")
from collections import Counter,defaultdict
import csv
lods=defaultdict(list); bysite=defaultdict(set)
for r in csv.DictReader((root/'meshes.csv').open(encoding='utf-8-sig')):
 for k,v in r.items():
  if k not in ('site','type','mesh'):r[k]=int(v) if k!='screen' else float(v)
 bysite[r['site']].add(r['mesh'])
 lods[r['site'],r['mesh']].append(r)
uniq={}
for k,v in lods.items():uniq[k[1]]=v
classes=defaultdict(list)
for path,seq in uniq.items():
 r=seq[0]
 typ='skinned' if r['type']=='skinned' else 'reference' if r['site']=='reference' else 'scenery'
 classes[typ].append((path,seq))
print('sites',[(k,len(v)) for k,v in bysite.items()])
print('coverage',len(uniq),{k:len(v) for k,v in classes.items()})
for k in ['skinned','reference','scenery']:
 vals=classes[k]
 print(k,'nanite on,built',Counter((r[0]['nanite_enabled'],r[0]['nanite_built']) for p,r in vals),'LOD',Counter(len(r) for p,r in vals),'missing body',sum(not r[0]['collision_bodies'] for p,r in vals))
 order=sorted(vals,key=lambda pair:max(pair[1][0]['source_tri'],pair[1][0]['render_tri']),reverse=True)
 for p,seq in (order if k!='scenery' else order[:9]):
  x=seq[0]
  print(p.split('/')[-1],x['source_tri'],x['nanite_built'], '/'.join(str(q['render_tri']) for q in seq), x['collision_bodies'],('screens='+','.join(str(round(q['screen'],4)) for q in seq)) if k=='skinned' else '',x['mat_warnings'])
 if k=='scenery':
  skipped=[(p.split('/')[-1],r[0]['source_tri'],len(r)) for p,r in order if r[0]['source_tri']>=5000 and not r[0]['nanite_built']]
  print('skipped>=5k',len(skipped),skipped[:12])
  print('mat warnings',[(p.split('/')[-1],r[0]['mat_warnings']) for p,r in order if r[0]['mat_warnings']][:9])

sites=defaultdict(list)
for (s,p),rows in lods.items():
 if s not in ['roster','reference']:sites[s].append(rows)

names=dict(LumberMill='林道伐木场',Quarry='白崖采石场',IronMine='赤岭铁矿场',HunterLodge='高台狩猎小屋',WitchHut='女巫小屋',Observatory='天文台',SteamWorkshop='赤岭蒸汽工坊',FishingCabin='翠影湖钓鱼小屋',SulfurMine='硫磺矿场',reference='道具与挂件',roster='怪物与附件')
paths=defaultdict(list)
for (s,p),rows in lods.items():paths[p].append(s)
with (root/'mesh-review.csv').open('w',encoding='utf-8-sig',newline='') as out:
 writer=csv.writer(out)
 writer.writerow(['UE 包名','场景或来源','网格类型','源三角面','Nanite 已启用','Nanite 数据有效','渲染三角面或回退链','渲染顶点','材质槽','简单碰撞数或物理体数','LOD 反升','处理建议'])
 for p,r in sorted(uniq.items(),key=lambda pair:-pair[1][0]['render_tri']):
  a=r[0];isSk=a['type']=='skinned'
  up=any(b['render_tri']>a1['render_tri'] for a1,b in zip(r,r[1:]))
  if isSk:
   recommendation='保留蒙皮和物理体。'
   if a['render_tri']>=100000:recommendation+='按同屏数量审查分区拓扑、材质和远景替身。'
   elif len(r)==1:recommendation+='单级，评估远景 LOD。'
   elif not a['collision_bodies']:recommendation='附件，随主体检查碰撞分工。'
  elif a['nanite_built']:recommendation='保留 Nanite。'+('回退链反升，重导时校正降级顺序。' if up else '')
  elif 'DarkBow_WoodLongbow' in p:recommendation='优先制作独立陈列版，保留第一人称武器。'
  elif 'WorkGround_Terrain' in p:recommendation='地面单级，先核对行走碰撞、接缝和地表材质。'
  elif len(r)==1 and a['render_tri']>=5000:recommendation='单级，评估距离裁剪与 LOD。'
  elif a['render_tri']>=15000:recommendation='已有分级，结合用途评估近距面数。'
  else:recommendation='低面数或已有分级，沿用。'
  writer.writerow([p,' / '.join(names[s] for s in paths[p]),'骨骼' if isSk else '静态','' if isSk else a['source_tri'],a['nanite_enabled'],a['nanite_built'],' → '.join(str(q['render_tri']) for q in r),' → '.join(str(q['vertices']) for q in r),a['materials'],a['collision_bodies'],'有' if up else '',recommendation])
print('mesh review entries',len(uniq))
