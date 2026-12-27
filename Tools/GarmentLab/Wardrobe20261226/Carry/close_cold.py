"""Cold-load every published change and trace saved material package dependencies."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from close_stage import root as base_receipts
begin=Path(__file__).with_name('close_read.py').read_text(encoding='utf-8-sig').rsplit('\nrun()',1)[0]
exec(compile(begin,__file__,'exec'))
changes=read(base_receipts/'applied.json')
assert cache['run']==plan['run'] and len(M)==len(plan['assets'])
plan['assets'].update(read(W/'linked.json'))
out=root/'final.json'
A.clear();T.clear()
for k,r in changes.items():
    if sha(disk(r['ref']))!=r['final']:raise ValueError(r['ref'])
    if k in plan['assets']:plan['assets'][k]['sha256']=r['final']
for k,info in M.items():
    if info['nanite']:M[k]=load(k,plan['assets'][k])
run()
for k,r in changes.items():
    if r['kind']=='usage':
        mat=u.load_asset(r['ref'])
        assert mat.get_editor_property('used_with_nanite')
    else:
        check=M[k]
        assert len(check['lods'])==3 and check['sha256']==r['final']
        src=base_receipts/'Geometry'/(k+'.bin')
        raw=W/'reload.bin'
        assert u.GuardPoseLibrary.dump_wear(u.load_asset(r['ref']),str(raw)) and sha(raw)==sha(src)
reg=u.AssetRegistryHelpers.get_asset_registry()
reg.wait_for_completion()
opts=u.AssetRegistryDependencyOptions(include_soft_package_references=True,include_hard_package_references=True)
def references_of(p):
    return [str(x)for x in (reg.get_dependencies(p,opts)or [])if str(x).startswith('/Game/')]
parents=set(t for v in M.values()for t in v['slots']if t)
edges={}
def visit(p,depth=0):
    if p in edges or depth>12:return
    edges[p]=[]
    for x in references_of(p):
        data=reg.get_assets_by_package_name(x)
        if not data:continue
        typ=str(data[0].asset_class_path.asset_name)
        if typ=='Texture2D':
            edges[p].append(x)
            if x+'.'+x.split('/')[-1] not in T:tex(u.load_asset(x))
        elif typ.startswith('Material'):
            edges[p].append(x)
            visit(x,depth+1)
for i,m in enumerate(sorted(parents)):
    obj=u.load_asset(m)
    if not obj:raise RuntimeError(m)
    material(obj)
    visit(m.split('.')[0])
    if i%40==0:
        obj=None;gc.collect();u.GuardPoseLibrary.free_batch()
        u.log('CARRY_REFS '+str(i)+' textures='+str(len(T)))
assert all(A[slot]['nanite']for v in M.values()if v['nanite']for slot in v['slots'])
cache.update(dependencies=edges,accepted=len(changes))
save(out,cache)
unused={}
for pkg in read(W/'old_meshes.json'):
    unused[pkg]=[str(x)for x in (reg.get_referencers(pkg,opts)or [])]
save(root/'archive_refs.json',unused)
u.log('CARRY_CLOSE_FINAL '+str(len(M))+' '+str(len(A))+' '+str(len(T)))
