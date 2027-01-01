from scope06 import *
from collections import Counter
import numpy as np
rig=read(W/B.name/'Game_R1/rigs.json')
approved={k:v for k,v in read(A/'Accepted_Final/accepted_manifest.json')['files'].items() if 'M16A2' in k}
r1=read(B/'Game_R1/published.json')
anim={}
for p in sorted((C/'Weapons/M16A2/MW19_R1').rglob('A_*.uasset')):
 rel=p.relative_to(C).as_posix()
 group=p.parent.name
 clip=p.stem.removeprefix('A_M16_'+group+'_')
 src=W/B.name/f'Game_R1/Tracks/{group}/{clip}.npz'
 code='/Game/'+rel[:-7]
 current=sha(p)
 if rel in approved:
  a=approved[rel]
  src=A/'FinalSource/authored_126_npz'/(a['label']+'.npz')
  status='Approved' if current==a['sha256'] else 'ChangedSinceApproved'
 else:status='GameR1' if current==r1[code]['hash'] else 'PostR1'
 anim[p.stem]=dict(group=group,clip=clip,package=code,hash=current,status=status,source=str(src),source_sha=sha(src) if src.exists() else None)
dump('motion06.json',anim)
print(Counter(v['status'] for v in anim.values()),Counter(v['clip'] for v in anim.values() if v['status'] in ['PostR1','ChangedSinceApproved']))
s=read(Q/'scope.json')
hist={}
for x in map(P,s['candidates']):
 y=D/x.relative_to(R/'Release')
 hist[x.as_posix()]=dict(snapshot=sha(x),current=y.as_posix(),sha=sha(y))
dump('snapshots06.json',hist)
gun=next(x for x in read(C/'ColdSteelData/gunsmith.json')['weapons'] if x['id']=='ue_m16a2')
print(gun['allowed'],{k:len(v) for k,v in gun['options'].items()})
def refs(x):
 if isinstance(x,dict):
  for v in x.values():yield from refs(v)
 if isinstance(x,list):
  for v in x:yield from refs(v)
 if isinstance(x,str) and 'm16' in x.lower() and x.startswith('/Game/'):yield x.split('.')[0]
def resolve(k):
 p=C/(k[6:]+'.uasset')
 return sha(p) if p.is_file() else None
bindings={n:{k:resolve(k) for k in sorted(set(refs(read(C/'ColdSteelData'/(n+'.json')))))} for n in ['gun-assembly','gunsmith','modular_outfits','items']}
bindings['V10']={k:resolve(k) for k in refs(read(S/'BareSkinV10_20261226/source_index.json')['targets'])}
bindings['sounds']={p.name:sha(p) for p in (C/'Weapons/M16A2').rglob('*.uasset') if p.name.startswith(('S_','SW_'))}
bindings['contact']={p.as_posix():sha(p) for p in (S/'M4M16ReloadGripFix20260925/m16_cache').rglob('*.blend')}
bindings['irons']={p.as_posix():sha(p) for p in (C/'Weapons/LegendaryIronSights_20261225').rglob('*M16*.uasset')}
print({k:(len(v),list(x for x,h in v.items() if not h)[:3]) for k,v in bindings.items()})
dump('bindings06.json',dict(gun=gun,assets=bindings))
