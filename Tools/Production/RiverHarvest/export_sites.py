"""Collect the live map's baked river/lake transforms for the requested harvest report."""
import json, os
from pathlib import Path
import unreal as u
if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():raise RuntimeError("Offline only")
dst=Path(os.environ['RIVER_RAW'])
world=u.EditorLoadingAndSavingUtils.load_map('/Game/GameMaps/L_ForestPathVillage')
if not world:raise RuntimeError('Village map unavailable')
a=u.get_editor_subsystem(u.EditorActorSubsystem)
region=next(r for r in a.get_all_level_actors() if isinstance(r,u.ForestVillageRegion))
rows=[]
for c in region.get_components_by_class(u.InstancedStaticMeshComponent):
    mesh=c.get_editor_property('static_mesh')
    if not mesh:continue
    path=mesh.get_path_name()
    if '/RiverLake/Rocks/' not in path and not ('/OreRocks/' in path and path.endswith('_Stone')):continue
    box=mesh.get_bounding_box()
    data=dict(path=path,mesh=mesh.get_name(),component=c.get_name(),actor=region.get_path_name(),lo=list(box.min.to_tuple()),hi=list(box.max.to_tuple()),profile=str(c.get_collision_profile_name()),category=str(u.EditorAssetLibrary.get_metadata_tag(mesh,"RiverLakeCategory")),role=str(u.EditorAssetLibrary.get_metadata_tag(mesh,'RiverLakeRole')),instances=[])
    for i in range(c.get_instance_count()):
        t=c.get_instance_transform(i,True)
        p=t.translation
        data['instances'].append(dict(index=i,xyz=list(p.to_tuple()),q=list(t.rotation.to_tuple()),scale=list(t.scale3d.to_tuple())))
    u.log('RIVERHARVEST %s %s %s %d'%(data['mesh'],data['profile'],data['category'],len(data['instances'])))
    rows.append(data)
(dst/'river_map.json').write_text(json.dumps(rows,ensure_ascii=False),encoding='utf-8')
