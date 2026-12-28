"""Reimport changed shells in the private host. Preserve material indices and the saved actor."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths10 import *
redirect()
import unreal as u
from collections import Counter
old=read(BATCH/'imports.json')
import import_kit
rows=import_kit.journal
e=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.StaticMeshEditorSubsystem()
result=[]
for k,row in rows.items():
    if row['slots']!=old[k]['slots'] or row['asset']!=old[k]['asset']:raise RuntimeError('Changed bindings: '+k)
    if row['hash']!=sha(SRC/'Meshes'/(k+'.fbx')):raise RuntimeError('Stale FBX: '+k)
    mesh=u.load_asset(row['asset'])
    body=mesh.get_editor_property('body_setup')
    result.append(dict(key=k,asset=row['asset'],slots=len(mesh.get_editor_property('static_materials')),
            trace=str(body.get_editor_property('collision_trace_flag')),triangles=mesh.get_num_triangles(0),
            uv=e.get_num_uv_channels(mesh,0),lods=e.get_lod_count(mesh),nanite=mesh.get_editor_property('nanite_settings').enabled))
write(BATCH/'finished_deck.json',result)
u.log('FacilityR10 final deck meshes '+str(len(result)))
from collisions import repair,corrected
from patch_rooms import apply
fixes=repair(u)
layer=corrected(fixes)
out=apply(read(BATCH/'live.json'),layer)
if out!=read(BATCH/'map-after.json'):
    world=u.EditorLoadingAndSavingUtils.load_map('/Game/'+MAP)
    gen,=u.GameplayStatics.get_all_actors_of_class(world,u.AuthoredDungeonGenerator)
    gen.modify()
    gen.set_editor_property('module_catalog_json',json.dumps(out,ensure_ascii=False,separators=(',',':')))
    dirty=list(u.EditorLoadingAndSavingUtils.get_dirty_map_packages())+list(u.EditorLoadingAndSavingUtils.get_dirty_content_packages())
    owned=[p for p in dirty if p.get_name() in read(BATCH/'world.json')['packages']]
    if not owned or not u.EditorLoadingAndSavingUtils.save_packages(owned,False):raise RuntimeError('Generator write failed')
    write(BATCH/'module_layer.json',layer)
    write(BATCH/'catalog.json',apply(read(HOST/'SourceAssets/DungeonFacilityFlow20261007/Config/catalog.json'),layer))
    write(BATCH/'map-after.json',out)
u.log('FacilityR10 collision commit done')
