"""Batch-build the fitted rigid LOD stacks from the nearest finer mesh with native UE reduction."""
from pathlib import Path
exec(compile(Path(__file__).with_name('make.py').read_text(encoding='utf-8-sig').split('def main():')[0],__file__,'exec'))
def storegroup(group):
    todo=[]
    for r in group:
        src=r['source'];dest=r['dest']
        if dest in saved:
            assert saved[dest]['patch']==r['patch']and sha(disk(dest))==saved[dest]['sha256']
            continue
        if sha(disk(src))!=r['sha256']or (r['file'] and sha(Path(r['file']))!=r['patch']):raise RuntimeError('conflict '+dest)
        if disk(dest).exists()or E.does_asset_exist(dest):raise RuntimeError('existing '+dest)
        donor=u.load_asset(src)
        folder,name=dest.split('.')[0].rsplit('/',1)
        assert folder.startswith(bagdir+'/'+ver+'/')
        mesh=A.duplicate_asset(name,folder,donor)
        n=u.GuardPoseLibrary.carry_static(mesh,r['file'])
        if n<0:raise RuntimeError(('static',name,n))
        todo.append((r,mesh,n))
    if todo:
        u.log('CARRY_BAKE '+str([r['id']for r,m,n in todo]))
        u.GuardPoseLibrary.bake_cargo([mesh for r,mesh,n in todo])
    for r,obj,n in todo:
        dest=r['dest']
        q=measure(obj)
        u.log('CARRY_LEVELS '+str(q))
        trials=[('progressive',q)]
        if len(q)!=4 or any(a for _,a in q)or not all(q[i][0]>q[i+1][0]for i in range(3)):trials.extend(levels(obj,r))
        E.set_metadata_tag(obj,'CarryBatch',ver)
        E.set_metadata_tag(obj,'CarryInput',r['sha256'])
        if not E.save_loaded_asset(obj,False):raise RuntimeError('package '+dest)
        saved[dest]=dict(source=r['source'],patch=r['patch'],input_sha256=r['sha256'],id=r['id'],sha256=sha(disk(dest)),count=n,trials=trials)
        save(manifest,saved)
        u.log('CARRY_SAVE '+str(len(saved))+' '+r['id']+' '+str(n))
    save(root/'inventory.json',dict(assets={key(ref):dict(ref=ref,sha256=row['sha256'])for ref,row in saved.items()}))
def run():
    cargo=[r for r in read(root/'jobs.json')if r['kind']=='Cargo']
    if filt=='extras':
        other=[r for r in read(root/'jobs.json') if r['kind']=='Companions'or r['kind'].startswith('Aux')]
        for r in other:
            if r['skin'] or 'AliceBackpack'in r['id'] or r['item'] in belts:check(r)
        cargo=[r for r in other if not r['skin'] and 'AliceBackpack'not in r['id']and r['item']in bags]
    start,end=[int(x)for x in filt.split('-')] if filt not in ['all','extras']else (0,len(cargo))
    for start in range(start,end,4):
        storegroup(cargo[start:min(end,start+4)])
        gc.collect();u.GuardPoseLibrary.free_batch()
run()
