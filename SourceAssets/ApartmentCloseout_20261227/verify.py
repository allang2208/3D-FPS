"""Offline cold readback comparison. Excludes any UE editor session or PIE state."""
from stage import *
from collections import Counter,defaultdict
import csv,math
def require(ok,note):
    if not ok:issues.append(note)
issues=[]
prev=base/'pass01';last=base/'pass02'
origin=read(base/'baseline.json')
plan=read(base/'plan.json')
changes=read(prev/'changes.json')
oldscene=read(prev/'scene.json');cur=read(last/'scene.json')
before=read(prev/'links.json');now=read(last/'links.json')
meshes=cur['meshes']; roots=cur['roots'];mats=cur['materials']
gpu_uv=read(base/'pass03/render_uv.json')
require(set(gpu_uv)==set(meshes),'render UV coverage')
by=defaultdict(list)
for k,v in cur['components'].items():by[v['mesh']].append(v)
for flag in ('components','assets','actors','textures','materials'):
    require(cur[flag]==oldscene[flag],flag)
for flag in ('devices','storage','seats','donors','lights','clock','water','cube'):
    require(now[flag]==before[flag],flag)
entry=read(last/'admission.json')
require(len(entry['capsules'])==4 and entry['first_after_release']==entry['capsules'][0],'spawn points')
require(len(read(last/'foyer.json')['positions'])>=4,'foyer clearance')
deps=read(last/'deps.json')
require(not deps['missing'],'missing dependencies')
require(set(deps['origins'])==set(read(prev/'deps.json')['origins']),'dependency set')
require(len(now['devices'])==6 and all(d['rep'] and d['control'] and d['driven'] and all(d['parts']) for d in now['devices']),'device')
require(len(set(d['id'] for d in now['storage']))==len(now['storage'])==45 and all(d['rep'] and 'ColdSteel.SceneContainer.Reclosable' in d['tags'] for d in now['storage']),'cabinet')
require(len(now['seats'])==14 and all('BLOCK:' in s['visibility'] and 'QUERY' in s['collision'] and all(math.dist(scale,s['expected'])<.02 for scale in s['scales']) for s in now['seats']),'seat hit')
require(all(a['flags']['replicates'] for a in cur['actors'].values() if a['kind'] in ('ApartmentDeviceControl','ColdSteelSlidingDoor','ColdSteelSceneContainer')),'replicated')
for role,graph in now['movers'].items():
    wpo=[x for x in graph if x[0].startswith('MaterialExpressionCustom')]
    adder=[x for x in graph if x[0].startswith('MaterialExpressionAdd')]
    offset=[x for x in graph if x[1]==now['clock'] and x[2]=='ServerTimeOffset']
    t=[x for x in graph if x[0].startswith('MaterialExpressionTime')]
    require(len(wpo)==len(adder)==len(offset)==len(t)==1 and adder[0][3]==[t[0][0],offset[0][0]] and wpo[0][3][1]==adder[0][0],role)
for c in cur['components'].values():
    p=c['mesh']
    n=meshes[p]['nan']['enabled'] if p in meshes else now['donors'][p]['enabled']
    for x in c['mat']:
        if not x:continue
        root=mats[x]
        if not root.startswith('/Game/Props/ApartmentR2'):continue
        if n:require(roots[root]['used_with_nanite'],'Usage: '+root)
        if 'Instanced' in c['kind']:require(roots[root]['used_with_instanced_static_meshes'],'ISM: '+root)
rows=[];counts=Counter();summary=Counter()
for p,m in sorted(meshes.items()):
    o=oldscene['meshes'][p];rule=plan['policy'][p];a=rule['action']
    counts[a]+=1
    require(all(m[key]==o[key] for key in ('trace','hulls','mat','cpu','lightuv','precision')),'collision, UV precision or slots '+p)
    require(m['uv'][0]==o['uv'][0]>0 and min(m['tris'])>0 and min(m['verts'])>0,'base geometry '+p)
    require(len(gpu_uv[p])==len(m['tris']) and min(gpu_uv[p])>=m['uv'][0],f"render UV {p} {gpu_uv[p]} expected {m['uv'][0]}")
    require(m['tris'][0]==o['tris'][0],f"fallback triangles {p} {o['tris'][0]} -> {m['tris'][0]}")
    require(all(math.dist(x,y)<.1 for x,y in zip(m['bounds'],o['bounds'])),'bounds '+p)
    if rule.get('raster_only'):require(m['ray']==False and m['df']==0,'raster '+p)
    if a=='archive':require(p not in by and m==o,'historical '+p)
    if a in ('nanite','retain_nanite'):
        n=m['nan']
        require(n['enabled'] and n['explicit_tangents'] and 'ENABLED:' in n['generate_fallback'] and m['ntri']>0 and m['nv']>0,'Nanite '+p)
        require(all(roots[root]['used_with_nanite'] for root in rule['shaders']),'material '+p)
        require(all(not c['flags']['disallow_nanite'] for c in by[p]),'component '+p)
    else:require(not m['nan']['enabled'],'unexpected Nanite '+p)
    if a=='lod':
        require(len(m['tris'])>=3 and m['tris'][0]>m['tris'][1]>m['tris'][-1]>0 and all(u>v for u,v in zip(m['sizes'],m['sizes'][1:])),f"LOD {p} {m['tris']} {m['sizes']}")
        summary['lod0']+=m['tris'][0];summary['last']+=m['tris'][-1]
    if a in ('keep_lod','keep_single'):require(m['tris']==o['tris'] and m['sizes']==o['sizes'] and m['uv']==o['uv'],'preserved '+p)
    if p in by:
        summary['active']+=1
        summary['rt_saved']+=int(o['ray'] and not m['ray'])
        summary['df_saved']+=int(o['df']>0 and not m['df'])
        summary['nanite_before']+=int(o['nan']['enabled'])
        summary['nanite_after']+=int(m['nan']['enabled'])
        summary['nanite_tris']+=m['ntri']
        summary['multi_lod']+=int(not m['nan']['enabled'] and len(m['tris'])>=3)
    placements=by.get(p,[])
    rows.append([p,len(placements),sum(c['num']for c in placements),a,rule['reason'],o['nan']['enabled'],m['nan']['enabled'],m['ntri'],m['nv'],m['nan']['explicit_tangents'],m['nan']['generate_fallback'],m['nan']['lerp_u_vs'],len(m['mat']),'/'.join(map(str,gpu_uv[p])),*['/'.join(map(str,m[k]))for k in ('tris','verts','sizes','hulls')],m['trace'],m['ray'],m['df'],' | '.join(rule.get('shaders',[])),' | '.join(c['label'] for c in placements)])

actual={f:sha(host/f)for f in origin['files'] if sha(host/f)!=origin['files'][f]}
require(set(actual)=={'Content/'+k[6:]+'.uasset' for k in changes},'unexpected writes')
require(sha(host/scene)==origin['sha256'],'map')
require(all(sha(host/f)==h for f,h in read(base.parent/old.name/'published.json')['original_water'].items()),'water')
summary.update({'packages':deps['count'],'missing':len(deps['missing']),'assets':len(cur['assets']),'mesh_components':len(cur['components']),'imported':len(meshes),'donors':len(now['donors']),'donor_nanite_flags':sum(v['enabled']for v in now['donors'].values()),'seats':sum(s['slots']for s in now['seats'])})
summary['active_components']=sum(1 for c in cur['components'].values() if c['mesh'] in meshes)
summary['active_instances']=sum(c['num'] for c in cur['components'].values() if c['mesh'] in meshes)
summary['active_base_triangles']=sum(m['tris'][0] for k,m in meshes.items() if k in by)
summary['render_lods']=sum(len(x) for x in gpu_uv.values())
require(summary['active']==len(by.keys()&meshes.keys())==len(meshes)-counts['archive'],'scope')
summary['active_nanite_source_triangles']=sum(m['tris'][0] for k,m in meshes.items() if k in by and m['nan']['enabled'])
result=dict(ok=not issues,issues=sorted(set(issues)),counts=counts,summary=summary,changes=actual)
print(counts,summary,'files',len(actual),'failures',len(set(issues)),result['issues'][:7])
write(project/'Work'/r.name/'verified.json',result)
if issues:raise SystemExit(1)
write(r/'audit.json',dict(ok=True,counts=counts,summary=summary,actors=Counter(x['kind'] for x in cur['actors'].values()),motion=now['movers'],devices=now['devices'],seats=now['seats'],water=now['water'],cube=now['cube'],textures=cur['textures']))
with (r/'meshes.csv').open('w',newline='',encoding='utf-8-sig') as f:
    w=csv.writer(f);w.writerow('包名 组件数 实例数 处理 决策依据 原Nanite 现Nanite Nanite面数 Nanite顶点 显式切线 回退策略 插值UV 材质槽 各级UV 各级回退三角面 各级回退顶点 屏幕阈值 简碰撞盒球胶囊凸体 追踪 RT 距离场倍率 默认及覆盖主材质 关卡对象'.split())
    w.writerows(rows)
