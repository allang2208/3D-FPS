from rebuild import *
def load(p):return json.loads(p.read_text('utf-8-sig'))
c=load(Q/'scope.json')
g=oden/'Game_R1';catalog=load(g/'catalog.json')
a={}
for tag,v in catalog.items():
 assets={}
 for k in v['clips']:
  p=g/'Tracks'/tag/(k+'.npz');u=B/'Oden_R1'/tag/f'A_ASH12_{tag}_{k}.uasset'
  assets[k]=dict(track=sha(p) if p.exists() else None,package=sha(u) if u.exists() else None)
 a[tag]=assets
 print(tag,len(assets),len([k for k in assets if k.endswith('_long')]),[k for k,r in assets.items() if not all(r.values())])
write('tracks.json',a)
raw=F/'Content/ColdSteelData'
gun=next(i for v in load(raw/'gunsmith.json').values() if type(v)==list for i in v if isinstance(i,dict) and i.get('id')=='ue_ash12')
print(gun['allowed'],type(gun['options']))
def refs(s):
 return {k:(F/'Content'/(k[6:]+'.uasset')).is_file() for k in sorted(set(re.findall(r'/Game/[A-Za-z0-9_/]+',s)))}
parts=refs(json.dumps(gun))
arms=refs('\n'.join(line for line in (raw/'modular_outfits.json').read_text('utf8').splitlines() if '"ASH12"' in line))
v10=refs('\n'.join(line for line in (D/'BareSkinV10_20261226/source_index.json').read_text('utf8').splitlines() if 'ASH12' in line))
print([(len(t),sum(t.values())) for t in (parts,arms,v10)])
sounds={str(p.relative_to(oden)):sha(p) for n in ['Game_R1/Audio','Shots_R1/Waves'] for p in (oden/n).rglob('*.wav')}
audio={p.stem:p for p in (B/'Oden_R1').rglob('S_*.uasset')}
print(len(sounds),len(audio),len([p for p in sounds if P(p).stem in audio]))
write('bindings.json',dict(slots=gun['allowed'],options=gun['options'],packages=parts,clothes=arms,v10=v10,audio=audio,waves=sounds))
write('retention.json',dict(files=len(c['protected'])+len(c['candidates']),protected=len(c['protected']),candidates=len(c['candidates']),duplicateBytes=sum(x['bytes'] for x in load(Q/'handoffs.json')),signal={p.name:sha(p) for p in ex.glob('*Reload*.blend')},storageBytes=sum(p.stat().st_size for p in Q.rglob('*') if p.is_file())))
