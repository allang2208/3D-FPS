"""Generate per-asset tables and compare actual peer snapshots without depending on asset filenames alone."""
from pathlib import Path
from collections import Counter
import sys,hashlib,csv,json,statistics
root=Path(sys.argv[1]);out=Path(sys.argv[2])
out.mkdir(exist_ok=True,parents=True)
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
cold=read(root/'after.json')
before=read(root/'before.json')
actual=read(root/'published.json')
active={k:v for k,v in cold['mesh'].items() if v['refs']}
def sem(s):return ', '.join(map(str,s))
def reasons(n,v):
    if not v['refs']:return '历史或完整母版'
    if v['nanite']:return '刚性细节，Nanite'
    if 'Water' in n:return '水体动态位移，保持拓扑'
    if 'Veil' in n:return '受力网格沿 UV2 插值，避免破坏固定行'
    if 'West' in n:return '每局五选一，1920 面双线'
    if 'Breath' in n:return '12 面半透明特效'
    if 'Pendulum' in n:return '透射玻璃，三级 LOD'
    if 'Paving' in n or 'Socket' in n:return '视差浮雕，三级 LOD'
    if '/ThornBell' in n:return '动态碰撞，保留 LOD0，三级 LOD'
    if v['lods']>1:return '花叶或碎砾，保留分级'
    return '低面花瓣'
with (out/'Meshes.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f)
 w.writerow(['房间','资产','引用/直接路径','策略','初始Nanite','现Nanite','显式切线','Nanite三角面','Nanite顶点','压缩估算字节','回退模式','原LOD面数','现渲染LOD面数（Nanite列为回退）','LOD顶点','屏幕阈值','简单碰撞','凸包','碰撞模式','UV','材质','本轮回写'])
 for k,m in sorted(cold['mesh'].items()):
  t=m['tags'];old=before['mesh'].get(k,{})
  w.writerow([m['room'],k,sem(m['refs']),reasons(k,m),old.get('nanite'),m['nanite'],m['explicit'],t.get('NaniteTriangles'),t.get('NaniteVertices'),t.get('EstNaniteCompressedSize'),m['target'],sem(old.get('tris',[])),sem(m['tris']),sem(m['verts']),sem(m['sizes']),m['simple'],m['convex'],m['collision'],m['uvs'],sem(m['slots']),k in actual])
for kind,keys in [('tex',['room','size','compression','srgb','never','mips','virtual','lod_bias','maxsize','bytes']),('mat',['mode','base','nanite','ism','two','wpo'])]:
 with (out/(kind+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(['asset']+keys)
  for k,v in cold[kind].items():w.writerow([k]+[v[key] for key in keys])
summary={}
for room in ('T2','T4','T5','T7','HubConv'):
 rows=[v for k,v in active.items() if v['room']==room]
 summary[room]=dict(meshes=len(rows),nanite=sum(v['nanite'] for v in rows),raster_lods=Counter(v['lods'] for v in rows if not v['nanite']))
for folder in root.iterdir():
 if not folder.is_dir():continue
 stats=folder/'frames.csv'
 if (folder/'perf.txt').exists() and 'END PASS' not in (folder/'perf.txt').read_text():
  summary[folder.name]={'complete':False,'aborted':(folder/'abort').exists()}
  continue
 if stats.exists():
  with stats.open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
  table={}
  for key in sorted(set(v['room'] for v in rows)):
   batch=[v for v in rows if v['room']==key]
   vals={k:sorted(float(v[k]) for v in batch) for k in ['frame_ms','game_ms','render_ms','gpu_ms']}
   table[key]=dict(samples=len(batch),fps=round(1000/statistics.mean(vals['frame_ms']),1),**{k:[round(statistics.median(raw),2),round(raw[int(len(raw)*.95)],2)] for k,raw in vals.items()})
  summary[folder.name]=table
 for host in ('dedicated','listen'):
  if not (folder/(host+'.txt')).exists():continue
  def complete(role):
   path=folder/(role+'.txt')
   return path.exists() and 'END PASS' in path.read_text()
  match={'host_pass':complete(host),'client_pass':complete('client')}
  for role in (host,'client'):
   log=folder/(role+'.log')
   if not log.exists():continue
   lines=log.read_text(encoding='utf-8-sig',errors='replace').splitlines()
   match[role+'_unsupported_hism']=sum('HISM_' in s and 'NOT Supported' in s for s in lines)
   match[role+'_net_errors']=sum('LogNet: Error:' in s or 'LogNetPackageMap: Error:' in s for s in lines)
  for seed in (73112,73113):
   def pair(role,suffix):return folder/(role+'-'+str(seed)+'-'+suffix)
   if not all(pair(r,s).exists() for r in (host,'client') for s in ('layout.json','kits.txt')):continue
   def layout(role):
    data=read(pair(role,'layout.json'))
    return {k:data[k] for k in ['seed','rooms','corridors','corridor_list','overlaps','planned_gate_sockets','portal_violations','portals','cross_route_links','all_reachable']}
   def solids(role):return sorted(line.split('|')[:4] for line in pair(role,'kits.txt').read_text().splitlines() if '|solid|' in line)
   lhs=layout(host);rhs=layout('client')
   match[seed]=dict(equal={k:v==rhs.get(k) for k,v in lhs.items()},solids_equal=solids(host)==solids('client'),solid_count=len(solids(host)))
   if host=='listen':
    def all_kits(role):return sorted(line.split('|')[:4] for line in pair(role,'kits.txt').read_text().splitlines())
    match[seed]['kits_equal']=all_kits(host)==all_kits('client')
  summary[folder.name]=match
summary['sha_ok']=all(hashlib.sha256((Path('Content')/(k[6:]+'.uasset')).read_bytes()).hexdigest()==row['new'] for k,row in actual.items())
summary['missing']=cold['missing']
summary['invalid_nanite']=[k for k,m in active.items() if m['nanite'] and (not m['explicit'] or not all(x and cold['mat'][x]['nanite'] for x in m['slots']) or int(m['tags'].get('NaniteTriangles',0))==0)]
summary['invalid_lod']=[k for k,m in active.items() if m['lods']>1 and (any(t<=0 for t in m['tris']) or sorted(m['sizes'],reverse=True)!=m['sizes'] or min(m['sizes'])<=0)]
(out/'summary.json').write_text(json.dumps(summary,indent=2))
print(json.dumps(summary))
