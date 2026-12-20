from catalog import *
table=read(B/'saved_tags.json')
targets=[p for p,v in table.items() if '/SK_' in p and v.get('LODs')=='1']
expected=['SK_M16_Manny','SK_ASH12_Surface','SK_HK416_Manny','SK_QBZ191_Manny','SK_M4_FoldingSights_HK416']
if set(Path(p).stem for p in targets)!=set(expected):raise RuntimeError('Scope changed')
dest=B/'LodHost'
(dest/'Config').mkdir(exist_ok=True,parents=True)
shutil.copy2(stage/'InspectSeats.uproject',dest/'TacticalLods.uproject')
shutil.copy2(stage/'Config/DefaultEngine.ini',dest/'Config/DefaultEngine.ini')
seed=read(B/'seed.json')
for p in targets:
    if sha(C/p)!=seed[p]:raise RuntimeError('Source changed '+p)
    bak=B/'Before/Content'/p;bak.parent.mkdir(exist_ok=True,parents=True)
    if not bak.exists():shutil.copy2(C/p,bak)
queue=list(targets);visited=set();record={}
while queue:
    r=queue.pop()
    if r in visited:continue
    visited.add(r)
    s=C/r
    if not s.is_file():continue
    if len(record)>650:raise RuntimeError('Unexpected dependencies')
    d=dest/'Content'/r;d.parent.mkdir(exist_ok=True,parents=True)
    if not d.exists():shutil.copy2(s,d)
    record[r]=sha(s)
    with s.open('rb') as h:buf=h.read(520000)
    for raw in set(re.findall(rb'/Game/([a-zA-Z0-9_/-]+)',buf)):
        if raw.startswith(b'/'):continue
        name=raw.decode()+'.uasset'
        if Path(name).name.startswith(('A_','NS_','SM_','BP_')):continue
        queue.append(name)
save(B/'lod_inputs.json',record);save(B/'lod_targets.json',targets)
print('LOD preparation',len(targets),'targets',len(record),'files',sum((C/r).stat().st_size for r in record))
