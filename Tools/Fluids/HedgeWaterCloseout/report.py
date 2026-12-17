"""Summarize fresh serialized data and the generator commandlet, not a runtime FPS estimate."""
from paths import *
import csv,collections,ast,datetime
def data(key):return json.loads((batch/(key+'.json')).read_text(encoding='utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
before=data('before-meshes');after=data('after-meshes');mats=data('after-materials')
initial=data('seeds-initial');final=data('seeds-fixed');receipt=data('published')
assert not data('after-issues') and not final['errors'] and final['completed']
assert len(after)==len(before)
assert all(s['rooms']==t['rooms'] for s,t in zip(initial['seeds'][:12],final['seeds']))
assert all(final[name]['fail']==0 for name in ['solve','tail'])
assert len(final['seeds'])==37 and final['traces']==5772
coverage={k:sorted(set((r['branch'],r['role'])for s in final['seeds'] for r in s['layout']['rooms'] if r['code']==k)) for k in ['T1','T2','T3','T4','T5','T6']}
assert all(len(v)==6 for v in coverage.values())
assert all(sha(project/k)==digest for k,digest in receipt.items())
dirs=['/Game/Dungeons/HedgeMaze/','/Game/Fluids/ClearwaterV2/']
ours={p:m for p,m in after.items() if p.startswith(tuple(dirs)) and set(m['refs'])-{'archive'}}
level=data('after-level')
seen={v['mesh'] for s in final['seeds'] for v in s['parts']}|{v['mesh'] for v in level}
used={k:m for k,m in ours.items() if k in seen}
def stats(q):
    return dict(count=len(q),nanite=sum(1 for m in q.values() if m['nanite']),
      conventional=collections.Counter(len(m['tris']) for m in q.values() if not m['nanite']))
issues=[];overrides=collections.defaultdict(set)
for row in level+[r for s in final['seeds'] for r in s['parts']]:
    overrides[row['mesh']].update(v for v in row['mat'] if v in mats)
mapping=json.loads((batch.parent.parent/'GardenWeather/20261217/links.json').read_text())
deriv={a.split('.')[0]:b.split('.')[0] for a,b in mapping.items()}
for k,m in ours.items():
    if m['tris']!=sorted(m['tris'],reverse=True) or min(m['tris']+m['verts'])<1:issues.append([k,'LOD'])
    if not m['slots'] or any('WorldGridMaterial' in s or not s for s in m['slots']):issues.append([k,'slot'])
    if m['nanite']:
        slots=set(m['slots'])|overrides[k]
        slots.update(deriv[v] for v in list(slots) if v in deriv)
        for p in slots:
            mat=mats[p]
            if not mat['nano'] or mat['blend'] not in ('BLEND_OPAQUE','BLEND_MASKED'):issues.append([k,p,'Nanite compatibility'])
textures=data('after-textures')
data_changes=data('changes')
with (batch/'meshes.csv').open('w',encoding='utf-8-sig',newline='') as f:
    out=csv.writer(f)
    out.writerow(['包名','来源','机位无关的生成或关卡引用','修改','Nanite','源三角面','各级三角面（Nanite 为回退网格）','各级顶点','剔除前分级阈值','显式切线','盒球胶囊凸包','碰撞模式','材质槽'])
    for p,m in sorted(ours.items()):
        out.writerow([p,' '.join(sorted(set(m['refs'])-{'archive'})),p in used,p in data_changes,m['nanite'],m['source'],m['tris'],m['verts'],m['screen'],m['tangent'],m['simple'],m['ctf'],' | '.join(m['slots'])])
with (batch/'textures.csv').open('w',encoding='utf-8-sig',newline='') as f:
    out=csv.writer(f);out.writerow(['包名','尺寸','压缩','禁用流送','虚拟纹理','上限','偏置','组'])
    for p,t in sorted(textures.items()):out.writerow([p]+list(t.values()))
for script in list(here.glob('*.py'))+[project/f.relative_to(batch/'Before') for f in (batch/'Before/Tools').rglob('*.py')]:
    ast.parse(script.read_text(encoding='utf-8-sig'),filename=str(script))
    if 'mesh_policy.py' in script.read_text(encoding='utf-8-sig') and script.parent!=here:
        n=2 if 'ClearwaterV2' in str(script) else 3
        assert (script.resolve().parents[n]/'Fluids/HedgeWaterCloseout/mesh_policy.py').is_file()
dll=project/'Binaries/Win64/UnrealEditor-FPSGAME.dll'
inputs=['Water/WaterLocalView.h','Water/ClearwaterContactPatch.cpp','Building/ColdSteelFountain.cpp','Dungeons/HedgeMazeDungeonGenerator.cpp',
        'Movement/FPSFootstepAudioComponent.cpp','WorldGeneration/FluidPresentationSubsystem.cpp','WorldGeneration/RiverPilotFXSubsystem.cpp','WorldGeneration/RiverNativeOptics.cpp']
stale=[k for k in inputs if (project/'Source/FPSGAME'/k).stat().st_mtime_ns>dll.stat().st_mtime_ns]
assert not stale
summary=dict(published=len(receipt),asset_readback=len(after),bound=stats(ours),observed=stats(used),textures=len(textures),materials=len(mats),
              large_nonstreaming=[k for k,v in textures.items() if v['never'] and max(v['size'])>=2048],
              issues=issues,positions=coverage,layout=final['solve']['pass']+final['tail']['pass'],builds=len(final['seeds']),traces=final['traces'],
              runtime_tested=False,network_tested=False,stale=stale,dll_local=str(datetime.datetime.fromtimestamp(dll.stat().st_mtime)))
record('summary',summary)
print('CLOSEOUT',str(summary)[:535],len(issues),summary['dll_local'])
