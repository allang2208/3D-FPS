from seed import *
D=Z/'RigStage';segments=read(Y/('initial.json' if (Y/'initial.json').exists() else 'reading.json'))['meshes']
jobs={k:dict(tri=v['tri'][0],slots=v['slots']) for k,v in segments.items() if v['type']=='SkeletalMesh' and v['lods']==1}
if len(jobs)!=7:raise ValueError(jobs.keys())
policy='/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD'
queue=[p[6:] for p in list(jobs)+[policy]]
visited=set()
while queue:
    q=queue.pop()
    if q in visited or not re.fullmatch('[a-zA-Z0-9_/-]+',q):continue
    visited.add(q)
    f=P/'Content'/(q+'.uasset')
    if not f.exists():continue
    if len(visited)>1900:raise ValueError('dependency overflow')
    dst=D/'Content'/(q+'.uasset')
    dst.parent.mkdir(exist_ok=True,parents=True)
    if not dst.exists():shutil.copy2(f,dst)
    if '/Game/'+q in jobs:
        back=Z/'Before/Content'/(q+'.uasset')
        back.parent.mkdir(parents=True,exist_ok=True)
        if not back.exists():shutil.copy2(f,back)
        if digest(f)!=digest(back):raise ValueError('Concurrent change '+q)
        jobs['/Game/'+q]['before']=digest(back)
    with f.open('rb')as h:queue.extend(p.decode()for p in re.findall(rb'/Game/([A-Za-z0-9_/-]+)',h.read(420000)))
(Y/'rig_jobs.json').write_text(json.dumps(jobs,indent=2),'utf8')
print('Selected',len(jobs),'rigs, dependencies',len(visited))
