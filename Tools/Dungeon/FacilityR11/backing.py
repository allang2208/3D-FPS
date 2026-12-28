"""The continuous mortar wall behind the blocks already provides navigation geometry."""
import unreal as u,json
from pathlib import Path
host=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
if host.name!='NavHost' or host.parent.name!='BlackoutR11':raise RuntimeError('Private map required')
expected={'/Game/'+str(Path(p).with_suffix('')).replace(chr(92),'/')[8:] for p in json.loads((host.parent/'ActorBackup.json').read_bytes())}
world=u.EditorLoadingAndSavingUtils.load_map('/Game/GameMaps/L_Dungeon_Randomized')
affected=[];found=False
for a in u.GameplayStatics.get_all_actors_of_class(world,u.StaticMeshActor):
    c=a.static_mesh_component
    mesh=c.static_mesh
    if not mesh:continue
    key=mesh.get_name()
    if key=='SM_ShrineV2_Backing':
        if not c.get_editor_property('can_ever_affect_navigation') or c.get_collision_enabled()==u.CollisionEnabled.NO_COLLISION:raise RuntimeError('Missing mortar backing')
        found=True
    if key not in ('SM_ShrineV2_SideMasonry','SM_ShrineV2_BackMasonry'):continue
    def state():
        tr=a.get_actor_transform()
        def xyz(v):return (v.x,v.y,v.z)
        return [str(c.get_collision_enabled()),str(c.get_collision_profile_name()),xyz(tr.translation),
                xyz(tr.rotation)+(tr.rotation.w,),xyz(tr.scale3d),c.static_mesh.get_path_name()]
    before=state()
    a.modify();c.modify()
    c.set_editor_property('can_ever_affect_navigation',False)
    after=state()
    if before!=after or c.get_editor_property('can_ever_affect_navigation'):raise ValueError((key,before,after,c.get_editor_property('can_ever_affect_navigation')))
    affected.append(dict(actor=a.get_name(),preserved=after))
dirty=[p for p in list(u.EditorLoadingAndSavingUtils.get_dirty_map_packages())+list(u.EditorLoadingAndSavingUtils.get_dirty_content_packages()) if p.get_name() in expected]
if len(dirty)!=2 or len(affected)!=2 or not found:raise RuntimeError((expected,dirty,affected,found))
if not u.EditorLoadingAndSavingUtils.save_packages(dirty,False):raise RuntimeError('Save failed')
(host.parent/'actors.json').write_text(json.dumps(affected,indent=2),'utf8')
print('R11 BACKING saved',affected)
