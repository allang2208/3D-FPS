"""Summarize only the named T8 review sessions. Do not traverse project junctions."""
import os,json,csv,math,statistics,hashlib,re
from pathlib import Path
batch=Path(os.environ['T8_AUDIT'])
output=Path(os.environ['T8_OUTPUT'])
perf=batch/'perfC'
def read(p):return p.read_text(encoding='utf-8-sig')
def obj(p):return json.loads(read(p))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(name,data):(output/name).write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf8')
def table(name,fields,rows):
    with (output/name).open("w",encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f);writer.writerow(fields);writer.writerows(rows)
a=obj(output/'assets.json')
meshes={k:v for k,v in a['mesh'].items() if v['refs']}
r={}
lods={}
for name,i,n,uv,slots in csv.reader(read(perf/'lods.csv').splitlines()):
    lods.setdefault(name,{})[int(i)]=(int(n),int(uv),int(slots))
rows=[];problems=[];confirmed=0
for path,v in sorted(meshes.items()):
    k=path.rsplit('/',1)[1]
    if not all(type(j)==int and 0<=j<len(v['slots']) and v['slots'][j] in a['mat'] for lod in v['sections'] for j in lod):problems.append(k+' slot')
    if v['nanite'] and (int(v['tags'].get('NaniteTriangles','0'))<=0 or not all(a['mat'][x]['nanite'] for x in v['slots'])):problems.append(k+' material')
    if not all(x>y for x,y in zip(v['tris'],v['tris'][1:])):problems.append(k+' reduction')
    if k in lods:
        confirmed+=1
        for i,n in enumerate(v['tris']):
            tri,uv,slots=lods[k].get(i,(0,0,0))
            if n!=tri or uv<=0 or slots!=len(v['sections'][i]):problems.append([k,i,n,tri,uv,slots])
    rows.append([v['room'],k,v['nanite'],v['tags'].get('NaniteTriangles',''),'/'.join(map(str,v['tris'])),len(v['slots']),'/'.join(str(x[1]) for _,x in sorted(lods.get(k,{}).items())),v['collision'],v['convex'],v['boxes'],v['bytes'],path])
table('meshes.csv',['room','mesh','Nanite','Nanite triangles','render or fallback triangles','slots','runtime UV channels if resident','collision','convex','boxes','package bytes','package'],rows)
r['saved']=dict(active=len(rows),nanite=sum(v['nanite'] for v in meshes.values()),runtime=confirmed,problems=problems,missing=a['missing'],animations=sum(v['skeleton_ok'] and v['same'] and 'numerator: 60,' in v['rate'] for v in a['rest'].values()))
def perf_summary(rows):
    result=[]
    for name in dict.fromkeys(r['room'] for r in rows):
        data=[r for r in rows if r['room']==name]
        samples=sorted(float(x['frame_ms']) for x in data)
        result.append([name,len(samples),*[round(x,3) for x in [1000/statistics.mean(samples),statistics.median(samples),samples[math.ceil(.95*len(samples))-1],max(samples),*(statistics.median(float(x[k]) for x in data) for k in ('game_ms','render_ms','gpu_ms'))]]])
    return result
table('timings.csv',['camera','frames','fps','frame_p50_ms','frame_p95_ms','peak_ms','game_p50_ms','render_p50_ms','gpu_p50_ms'],perf_summary(list(csv.DictReader(read(perf/'frames.csv').splitlines()))))
r['gates']=obj(perf/'gates.json');r['seeds']=obj(perf/'seeds.json')
def network(folder,mode):
    base=batch/folder
    net={}
    for seed in (73109,73113):
        def layout(role):return obj(base/f'{role}-{seed}-layout.json')
        def kit(role,solid):
            lines=read(base/f'{role}-{seed}-kits.txt').splitlines()
            return sorted('|'.join(l.split('|')[:4]) for l in lines if not solid or '|solid|' in l)
        s,c=layout(mode),layout('client')
        solid=mode=='dedicated'
        net[str(seed)]=dict(different_keys=sorted(k for k in set(s)|set(c) if s.get(k)!=c.get(k)),matching_transforms=kit(mode,solid)==kit('client',solid),count=len(kit(mode,solid)),canopy_instances=[l for l in kit(mode,solid) if l.startswith('SM_CR')])
    text=read(base/(mode+'.txt'));client=read(base/'client.txt')
    lines=read(base/(mode+'.log')).splitlines()
    net['status']=dict(success='END PASS' in text and 'END PASS' in client,rates=re.findall(r'rate (\S+) over (\S+)',text),diagnostics=[l for l in lines if 'LogFurnitureRest: Verbose:' in l or 'FurnitureRest: mesh=SM_CR' in l],observer=[l for l in text.splitlines() if 'separation' in l or 'post ignored' in l],owner=[l for l in client.splitlines() if 'owner ' in l or 'phase=0' in l or 'post ignored' in l])
    return net
for mode in ['listen','dedicated']:
    folder=os.environ.get('T8_'+mode.upper(),mode+'D')
    if (batch/folder/'done').exists():r[folder]=network(folder,mode)
r['build']=dict(passed='Result: Succeeded' in read(batch/'build.log'),isolated_module=digest(batch/'MainRun/Final/Binaries/Win64/UnrealEditor-FPSGAME.dll'))
r['changes']={}
for path in ['Source/FPSGAME/Movement/FPSFurnitureRestComponent.cpp','Config/DefaultGame.ini','Tools/WorldGeneration/HedgeMaze/CanopyRest/RestR4/motion.inl']:
    before=batch/'Before'/path
    r['changes'][path]=dict(before=digest(before),current=digest(Path(path)))
save('audit.json',r)
print(r['saved'])
for k,v in r.items():
    if k.startswith(('listen','dedicated')):print(k,v['status']['success'],[(i,d['different_keys'],d['matching_transforms']) for i,d in v.items() if i!='status'])
