"""Rebind the fixed entrance and approach without changing instance data."""
from pathlib import Path
import unreal as u
import random,math
from collections import defaultdict
exec((Path(__file__).parent/'common.py').read_text(encoding='utf8'))
path='/Game/GameMaps/Design/L_HedgeMaze_Subject'
relative='Content/GameMaps/Design/L_HedgeMaze_Subject.umap'
live=root/relative
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
if live.resolve().parent!=(root/'Content/GameMaps/Design').resolve() or not live.resolve().is_relative_to(root.resolve()):
    raise RuntimeError('Not a private level')
last=sha(live)
if last!=sha(batch/'Before'/relative):raise RuntimeError('Existing private edit')
world=u.EditorLoadingAndSavingUtils.load_map(path)
if not world or world.get_path_name().split('.')[0]!=path:raise RuntimeError(path)
actors=u.get_editor_subsystem(u.EditorActorSubsystem)

def finish():
    if hasattr(u,'AssetCompilingManager'):
        acm=u.AssetCompilingManager
        (acm.get() if hasattr(acm,'get') else acm.get_asset_compiling_manager()).finish_all_compilation()
finish()
exec((recipe/'ranges.py').read_text(encoding='utf8'))
old=json.loads((batch/'Before/Content/ColdSteelData/hedgemaze_catalog.json').read_bytes())
kit=json.loads((batch/'meshes.json').read_text())
materials=json.loads((batch/'materials.json').read_text())
mesh_keys={old['meshes'][k]:k for k in kit if family(k)}
surface_keys={old['materials'][k]:k for k in materials}
changed=defaultdict(int)
def package(asset):
    return asset.get_path_name().split('.')[0] if asset else ''
for a in actors.get_all_level_actors():
    if isinstance(a,u.HedgeMazeDungeonGenerator):continue
    for c in a.get_components_by_class(u.StaticMeshComponent):
        if not c.static_mesh:continue
        key=mesh_keys.get(package(c.static_mesh))
        surface=surface_keys.get(package(c.get_material(0)))
        if not key and not surface:continue
        a.modify()
        c.modify()
        if key:
            kind,end=family(key)
            c.set_editor_property('static_mesh',must(kit[key]))
            if isinstance(c,u.InstancedStaticMeshComponent):
                c.set_cull_distances(0,end)
            elif c.get_editor_property('ld_max_draw_distance')>0.:
                c.set_cull_distance(float(end))
            surface=kind
            changed[key]+=1
        if surface:
            c.set_material(0,must(materials.get(surface,old['materials'][surface])))
            changed[surface]+=1
finish()
if sha(live)!=last:raise RuntimeError('Concurrent map edit')
if not u.EditorLoadingAndSavingUtils.save_map(world,path):raise RuntimeError('Save failed')
receipt('map',dict(path=path,sha256=sha(live),rebound=dict(changed)))
print('HM53 SAVED MAP',path,len(changed),flush=True)
