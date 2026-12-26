"""Join saved-asset metadata to native LOD render buffers, keeping both sources."""
from pathlib import Path
import json,re,sys,hashlib
folder=Path('F:/FPSGAMEData/ArtProduction/HandBrain/Closeout_20261226')
project=Path(__file__).resolve().parents[3]
log=max(folder.glob('audit-*.log'),key=lambda x:x.stat().st_mtime)
raw=log.read_text(encoding='utf-8',errors='replace')
data=json.loads((folder/'assets.json').read_text(encoding='utf-8-sig'))
checks=re.search(r'HB5_AUDIT checks=(\d+) failures=0',raw)
if not checks:raise ValueError(log)
data['native']={'name':log.name,'checks':int(checks[1])}
for entry in re.findall(r'HBC_LOD (.+)',raw):
    x=dict(re.findall(r'(\w+)=([\w]+)',entry))
    spec=data['skeletal'][x['role']]
    row=spec['lods'][int(x['index'])]
    if row['vertices']!=int(x['verts']) or row['sections']!=int(x['sections']):raise ValueError(entry)
    row.update(triangles=int(x['tris']),uv=int(x['uv']))
    spec.update({k:int(x[k]) for k in ('bones','bodies','joints')})
for key,x in data['skeletal'].items():
    if len(x['lods'])<3 or any(not l['triangles'] or not l['uv'] for l in x['lods']):raise ValueError(key)
    if x['nanite'] is not False:raise ValueError(key)
    print(key,[l['triangles'] for l in x['lods']])
for x in data['static'].values():
    matches=re.findall(r'HBC_STATIC mesh='+re.escape(x['path'].split('.')[-1])+r' verts=(\d+) tris=(\d+)',raw)
    if len(matches)!=len(x['lods']):raise ValueError(x)
    for slot,(v,t) in zip(x['lods'],matches):
        slot.update(vertices=int(v),triangles=int(t))
for k,x in data['clips'].items():
    mesh='ghost' if k in ('curl','view_grip') else 'crown' if k=='grasp_crown_clip' else 'body'
    if not x['duration'] or x['skeleton']!=data['skeletal'][mesh]['skeleton']:raise ValueError(k)
if data['tracks']!=[257,257] or not all(data['links'].values()):raise ValueError('Dependency')
data['texture_count']=len(data['textures'])
data['never_stream']=[k for k,v in data['textures'].items() if v['never_stream']=='True']
print('textures',data['texture_count'],'never_stream',data['never_stream'])
def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
data['packages']={}
for k in [data['effect'],data['blueprint'],*data['links'].values(),*[v['path'] for g in ('skeletal','clips','static') for v in data[g].values()]]:
    if not k.startswith('/Game/'):continue
    path=project/'Content'/(k[6:].split('.')[0]+'.uasset')
    data['packages'][k]=digest(path)
(folder/'asset-report.json').write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf8')
