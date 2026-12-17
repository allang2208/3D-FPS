"""Read source geometry for solving the camp, gates and dock, without modifying the level."""
from pathlib import Path
import unreal as u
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
def finish_assets():
    if hasattr(u,'AssetCompilingManager'):
        acm=u.AssetCompilingManager
        (acm.get() if hasattr(acm,'get') else acm.get_asset_compiling_manager()).finish_all_compilation()
finish_assets()

def xyz(v):
    return [round(a,3) for a in (v.x,v.y,v.z)]
db={};poses=[]
for a in actors.get_all_level_actors():
    if isinstance(a,u.HedgeMazeDungeonGenerator):print('HM52 DOCK',a.get_editor_property('dock_world_origin'))
    for c in a.get_components_by_class(u.StaticMeshComponent):
        sm=c.static_mesh
        if not sm:continue
        b=sm.get_bounding_box()
        name=sm.get_name()
        if name not in db:db[name]=dict(min=xyz(b.min),max=xyz(b.max),path=sm.get_path_name())
        group=a.get_actor_label()
        count=c.get_instance_count() if isinstance(c,u.InstancedStaticMeshComponent) else 1
        for i in range(count):
            t=c.get_instance_transform(i,True) if isinstance(c,u.InstancedStaticMeshComponent) else c.get_world_transform()
            if max(abs(t.scale3d.z*(b.max.z-b.min.z)),abs(t.scale3d.y*(b.max.y-b.min.y)),abs(t.scale3d.x*(b.max.x-b.min.x)))<60.:continue
            poses.append([group,c.get_name(),name,i,*xyz(t.translation),round(t.rotation.rotator().yaw,2),*xyz(t.scale3d),c.is_visible(),c.get_editor_property('hidden_in_game'),str(c.get_collision_enabled())])
finish_assets()
receipt('geometry',dict(meshes=db,poses=poses))
print('HM52 reference geometry',len(poses),len(db))
