"""Local readback inventory for the four legendary bodies, shared magazines and stocks."""
import hashlib,json,re,csv
from pathlib import Path
self=Path(__file__).resolve()
root=self.parents[2]
w=root/'Work'/self.parent.name
a=json.loads((w/'initial.json').read_bytes())
cfg=(root/'Config/DefaultGame.ini').read_text('utf-8-sig')
cook=re.findall(r'^\+DirectoriesToAlwaysCook=\(Path="([^"]+)"\)',cfg,re.M)
hist=w/'Before'
dll=root/'Binaries/Win64/UnrealEditor-FPSGAME.dll'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def key(p):return p.relative_to(root).as_posix()
def path(k):return root/'Content'/(k[6:]+'.uasset')
def digest(paths):return {key(p):sha(p) for p in paths}
src=sorted(root/p.relative_to(hist) for p in hist.rglob('*') if p.is_file())+[root/'Source/FPSGAME/Development/WeaponChainAudit.inl']
gen=root/'Intermediate/Build/Win64/UnrealEditor/Inc/FPSGAME/UHT'
uht=[gen/(f+'.gen.cpp') for f in ('QBZ191HeatComponent','QBZ191VentComponent','ColdSteelPlayerState')]
for f in uht:assert f.exists(),f
def write(p,d):p.write_text(json.dumps(d,indent=2,ensure_ascii=False),encoding='utf8')
issues=[]
for k,e in a['meshes'].items():
 if not any(k.startswith(p+'/') for p in cook):issues.append(('cook',k))
 if not all(e['slots']):issues.append(('slot',k))
 if e['lods']==1 and e['tri'][0]<=1600:continue
 if not(e['lods']==4 and all(x>y>0 for x,y in zip(e['tri'],e['tri'][1:]))):issues.append(('LOD',k))
 if e['type']=='StaticMesh' and not(len(e['screen'])==4 and all(x>y>0 for x,y in zip(e['screen'],e['screen'][1:]))):issues.append(('threshold',k))
for k,e in a['textures'].items():
 if e['never'] or 'NO_MIPMAPS' in e['mips']:issues.append(('stream',k))
 if any(tag in e['compression'] for tag in ('NORMALMAP','MASKS')) and e['srgb']:issues.append(('channels',k))
if a['errors']:issues.append(('readback',a['errors']))
sel=['ue_qbz191','ue_hk416','ue_lmg201']
db=json.loads((root/'Content/ColdSteelData/gunsmith.json').read_bytes())
parts={};families=[]
for g in db['weapons']:
 for s,arr in g['options'].items():
  for r in arr:
   name=r.get('id','')
   if name=='skeleton' and s=='stock':families.append(g['id'])
   if g['id'] in sel and re.search('polymer|argent|obsidian|silent_hunter|heavy_hydraulic',name):
    parts[g['id']+'/'+s+'/'+name]=r
    if r.get('mesh','').startswith('/Game/') and not path(r['mesh'].split('.')[0]).exists():issues.append(('option',name))
if len(families)!=14:issues.append(('skeleton',families))
if any(k.endswith('qbz191_obsidian_stock_bare') for k in parts):issues.append(('obsolete','bare stock'))
for k in ['ue_lmg201','ue_qbz191']:
 for option in ['qbz191_obsidian_magazine','polymer_extended_magazine']:
  if k+'/magazine/'+option not in parts:issues.append(('missing',k,option))
assemblies=json.loads((Path('F:/FPSGAMEData/ArtReviews/SkeletonFamily_20261218/R1')/'fit_summary.json').read_bytes())
for k,v in assemblies.items():
 if not v['loaded'] or not v['contactInsideSeat'] or v['asset'] not in a['meshes']:issues.append(('fit',k))
release=json.loads(Path('F:/FPSGAMEData/ArtProduction/SkeletonFamily_20261218/R1/release.json').read_bytes())
changed=[k for k,h in release['files'].items() if not (root/k).is_file() or sha(root/k)!=h]
if changed:issues.append(('R3 hash',changed))
contract=(w/'contract.txt').read_text('utf-8-sig').splitlines() if (w/'contract.txt').exists() else []
sk_levels={}
for i,line in enumerate(contract):
 if '/Game/Weapons/' in line and i+2<len(contract) and 'LOD screen' in contract[i+2]:
  sk_levels[line.split()[1].split('.')[0]]=contract[i+2].split('thresholds ')[-1]
with (w/'models.csv').open('w',encoding='utf-8-sig',newline='') as f:
 wr=csv.writer(f)
 wr.writerow(['网格包','类型','Nanite','LOD 数','各级三角形数','各级顶点数','LOD 屏幕阈值','材质槽数','简单碰撞数或物理资产'])
 for k,m in sorted(a['meshes'].items()):
  wr.writerow([k,m['type'],m['nanite'],m['lods'],' / '.join(map(str,m['tri'])),' / '.join(map(str,m['verts'])),sk_levels.get(k,' / '.join('%.4f'%s for s in m['screen'])),len(m['slots']),sum(m['collision']) if m['collision'] is not None else m['physics'] or '无'])
write(w/'catalog.json',dict(families=families,items=parts))
print('issues',issues[:4])
results=dict(issues=issues,models=len(a['meshes']),materials=len(a['materials']),textures=len(a['textures']),assembly_records=len(assemblies),r3_release_files=len(release['files']),nanite=sum(m['nanite'] is True for m in a['meshes'].values()),lod4=sum(m['lods']==4 for m in a['meshes'].values()),contract_pass=sum(x.startswith('PASS') for x in contract),contract_fail=[x for x in contract if x.startswith('FAIL')],runtime_tested=False,stale=[key(p) for p in src+uht if p.stat().st_mtime_ns>dll.stat().st_mtime_ns])
print(str(results)[:710])
results.update(inputs=digest(src+uht+[dll]),packages=digest([path(p) for p in sorted(set(a['meshes'])|set(a['textures'])|set(a['materials']))]))
write(w/'manifest.json',results)
