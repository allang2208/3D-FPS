from base import *
import shutil
entry='craft_plan_assemble_desert_eagle'
out='ue_desert_eagle'
def prepare():
    i=table('items')
    if any(v.get('craft_plate')==124 and k!=entry for k,v in i.items()):raise RuntimeError('Plate is occupied')
    gun=i[out]
    plan=dict(i['craft_plan_assemble_m1911'],id=entry,name='制作图纸·'+gun['name'],craft_output=out,
        craft_icon=gun['ue_icon'],craft_plate=124,craft_recipe='assemble_desert_eagle',
        desc='灰白绳封装的 .50 Desert Eagle 制作图纸。在背包中右键使用一卷，将图稿收入装备图册，并解锁枪械装配台的对应配方。重复图纸可在商店出售。')
    save(folio/'prepared.json',dict(plan=plan))
    snapshot(DATA/'items.json','Folio')
def publish():
    data=read(batch/'folio_saved.json')
    if sorted(data)!=['T_Workshop_DE50Icon','T_Workshop_ue_desert_eagle']:raise RuntimeError('Unexpected art')
    i=DATA/'items.json'
    raw=i.read_bytes()
    doc=json.loads(raw)
    plan=read(folio/'prepared.json')['plan']
    if doc.get(entry,plan)!=plan or any(v.get('craft_plate')==124 and k!=entry for k,v in doc.items()):raise RuntimeError('Concurrent blueprint edit')
    for n,ref in data.items():
        if ref!='/Game/Items/EquipmentBlueprint/Pages/Pistols/'+n+'.'+n:raise RuntimeError(ref)
        target=disk(ref)
        src=batch/'FolioHost'/target.relative_to(P)
        for ext in ('.ubulk','.uexp','.uasset'):
            a,b=src.with_suffix(ext),target.with_suffix(ext)
            if not a.exists() and ext!='.uasset':continue
            if b.exists():
                if sha(a)!=sha(b):raise RuntimeError('Other version '+str(b))
            else:
                with a.open('rb') as f,b.open('xb') as g:shutil.copyfileobj(f,g)
    doc[entry]=plan
    commit_json(i,raw,doc)
    save(batch/'folio_published.json',dict(packages={r:sha(disk(r)) for r in data.values()},plan=plan))
    print('Registered',entry)
if __name__=='__main__':
    if '--publish' in sys.argv:publish()
    else:prepare()
