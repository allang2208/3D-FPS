from pathlib import Path
exec((Path(__file__).parent/'host.py').read_text(encoding='utf8'))
from mesh_policy import TARGETS,apply
original=json.loads((batch/'original.json').read_text())
meshes=json.loads((batch/'before-meshes.json').read_text())
repair='-fixgrids' in u.SystemLibrary.get_command_line().lower()
changes=json.loads((batch/'changes.json').read_text()) if repair else {}
failed={}
for path,item in meshes.items():
    name=path.split('/')[-1]
    if name not in TARGETS:continue
    if repair and name not in ('SM_HM_A40_Pool','SM_HM_A40_Bowl'):continue
    rel='Content/'+path[6:]+'.uasset'
    file=stage/rel
    if rel not in original or not file.resolve().is_relative_to(stage.resolve()):raise RuntimeError(rel)
    try:
        sm=must(path)
        if apply(sm,src/'Meshes'):
            if not E.save_loaded_asset(sm,False):raise RuntimeError('Save '+path)
            changes[path]=hashlib.sha256(file.read_bytes()).hexdigest()
            print('CLOSEOUT ASSET',name,sm.get_num_lods(),flush=True)
    except Exception as exc:
        import traceback
        failed[name]=traceback.format_exc()
        print('CLOSEOUT FAILED',name,str(exc)[:320],flush=True)
record('changes',changes);record('failed',failed)
print('CLOSEOUT READY',len(changes),len(failed),flush=True)
if failed:raise RuntimeError(list(failed))
