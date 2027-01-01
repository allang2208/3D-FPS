from scope import *
import hashlib,re
def load(p):return json.loads(p.read_text(encoding="utf-8-sig"))
def h(p):
 if p.is_file():
  with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
s=load(w/'scope.json')
before={}
for path in s['candidates']:
 p=P(path)
 v=next(x for x in p.parts if x.startswith('BeforeV'))
 before.setdefault(v,[]).append(dict(file=path,sha256=h(p),size=p.stat().st_size))
dump('snapshots.json',before)
print([(k,len(v),sum(x['size'] for x in v)) for k,v in before.items()])
baseline={}
for group,m in load(r12)['branches'].items():
 b=baseline[group]={}
 for k,v in m.items():
  f=(a/'SourceAssets'/k[9:] if k.startswith('External/') else proj/k)
  actual=h(f)
  b[k]=dict(sha256=actual,match=actual==v)
 print(group,len(b),sum(x['match'] for x in b.values()))
dump('baseline.json',baseline)
d=load(proj/'Content/ColdSteelData/modular_outfits.json')
v10=load(src/'BareSkinV10_20261226/source_index.json')['targets']
gloves={}
for name,x in {'default':d,**d['body_variants']}.items():
 profiles={k:v for k,v in x['profiles'].items() if '/HK416/' in k}
 gloves[name]=dict(profiles=profiles,items={k:{l:v.get(l,{}).get('M4') for l in ('rig_meshes','skin_meshes')} for k,v in x['items'].items() if v.get('slot')==3},v10=[(k.split('.')[0] in v10,v['base'].split('.')[0] in v10) for k,v in profiles.items()])
 print(name,len(profiles),gloves[name]['v10'],set(v['rig_profile'] for v in profiles.values()))
g=next(x for x in load(proj/'Content/ColdSteelData/gunsmith.json')['weapons'] if x['id']=='ue_hk416')
r8=proj/'Content/Weapons/M4A1_MW19_R8'
audio={f.name:h(f) for f in (r8/'Audio').glob('*.uasset')}
anims={f.name:h(f) for f in (r8/'HK416').rglob('*.uasset')}
opts={k:[v['id'] for v in vs] for k,vs in g['options'].items()}
print('audio',len(audio),'anims',len(anims),'options',[(k,len(v))for k,v in opts.items()])
hits={}
for p in (proj/'Source/FPSGAME').rglob('*'):
 if p.suffix not in ('.cpp','.h','.inl'):continue
 lines=p.read_text(encoding='utf8',errors='replace').splitlines()
 data={i:x.strip()[:480] for i,x in enumerate(lines,1) if re.search(r'RandomNeverMatch|HK416|AssembleWorldGun|MW19DrumArmKeys|M4A1MW19Assets::',x,re.I)}
 if data:hits[p.relative_to(proj).as_posix()]=data
dump('bindings.json',dict(gloves=gloves,audio=audio,motion=anims,options=opts,lines=hits))
print('source files',len(hits))
c=load(w/'Build03/compare.json')
print('equal',c['equal'],[key for key in c['original'] if c['original'][key]!=c['reconstructed'].get(key)][:4])
