"""Per-binding scene receipt for the production index."""
from stage import *
import csv,collections
installed=read(base/'installed.json')
proof=read(base/'verified.json')
published=read(base/'published.json')
imp=read(base/'imported.json')
audit=read(base/'uv_audit.json')
src=read(base/'Rooms/index.json')
if not proof['complete'] or sha(project/scene)!=proof['map_sha256'] or published['published']!=proof['map_sha256']:raise RuntimeError('Not released')
usage=collections.Counter()
with (r/'components.csv').open('w',encoding='utf-8-sig',newline='') as f:
    csvout=csv.writer(f)
    csvout.writerow(['Actor','Component','Source','Package','UV channels','LOD triangles','Old material slots retained','Material bindings','Collision','Pipeline'])
    for info in installed['rooms'].values():
        k=info['path'].split('/')[-1]
        usage[k]+=1
        csvout.writerow([info['actor'],info['component'],info['original'],info['path'],imp[k]['uv'],' / '.join(map(str,imp[k]['lods'])),','.join(map(str,info['preserved'])),' | '.join(info['materials']),info['profile'],'proxy' if src[k]['proxy'] else 'explicit tangent' if audit[k]['explicit'] else 'MikkTSpace'])
    for i,v in installed['cables'].items():
        csvout.writerow([v['actor'],i.split('.')[-1],'CableComponent','',1,'','',v['material'],'unchanged',str(v['segments'])+' spans × '+str(v['sides'])+' radial sides'])
    for i,v in installed['bay'].items():
        k=v['path'].split('/')[-1]
        csvout.writerow([i,'StaticMeshComponent0','',v['path'],imp[k]['uv'],v['triangles'],'',' | '.join(v['materials']),'NoCollision','district detail'])
    for v in installed['layers']:
        csvout.writerow([v['actor'],v['id'].split('.')[-1],v['source'],v['target'],'','',v['slot'],'WindowGain '+str(v['gain']),'unchanged','skyline glazing'])
for p,h in published['files'].items():
    if sha(project/p)!=h:raise RuntimeError('Content changed '+p)
for i in read(base/'dependency_final.json')['origins']:
    file=project/('Content/'+i.removeprefix('/Game/')) if i.startswith('/Game/') else project/('Plugins/CitySamplePCG/Content/'+i.removeprefix('/CitySamplePCG/'))
    if not any(Path(str(file)+e).is_file() for e in ['.uasset','.umap']):raise RuntimeError('Binding missing '+i)
assert sha(project/'Content/ColdSteelData/apartment_furniture_rest.json')==published['seats']==read(base/'seats.json')['after']
write(r/'release.json',dict(map=scene,sha256=proof['map_sha256'],baseline=published['original'],packages_written=len(published['files']),new_bytes=sum((project/p).stat().st_size for p in published['files']),verified=proof,
    applied_profiles=len(read(base/'seats.json')['new']),materials=len(read(base/'finishes.json')),original_export_tris=sum(src[k]['source_export'] for k in usage),original_ue_lod0=sum(src[k]['source_triangles'] for k in usage),ue_lod0=sum(imp[k]['lods'][0] for k in usage),last_lod=sum(imp[k]['lods'][-1] for k in usage),lod_counts=dict(collections.Counter(len(imp[k]['lods']) for k in usage)),proxies=sum(src[k]['proxy'] for k in usage),instance_proxy_count=sum(src[k]['proxy']*v for k,v in usage.items()),bay_triangles=sum(v['triangles'] for v in installed['bay'].values()),cube=read(base/'reflection.json')['texture'],authoring=str(base),game_run=False,performance_measured=False))
print('AP22 release receipt',len(usage),len(published['files']))
