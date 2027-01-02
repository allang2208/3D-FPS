"""Build the lamp branch in a queued, disposable host only. Never install into production."""
from pathlib import Path
import sys
import unreal as u

PROJECT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(PROJECT/"Tools/Build"))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=True)
sys.path.insert(0,str(PROJECT/"Tools/AssetHygiene/SourceConsolidation/LodRestore"))
from lod_guard import Batch, checked_levels
batch=Batch(u,__file__,"lamp")
ed=batch.editor
assets=batch.lib
tools=u.AssetToolsHelpers.get_asset_tools()


# Only these four mechanical components are writable. No beam, card or shader publication.
src=batch.source
dest="/Game/WorldGeneration/TemperateHills/HighVillageDefense/Searchlight12"
mats={}
for key in sorted({k for row in batch.rows.values() for k in row["slots"]}):
    path=dest+"/M_SL12_"+key
    obj=assets.load_asset(path)
    if not isinstance(obj,u.MaterialInterface) or obj.get_path_name().split(".")[0]!=path:
        raise RuntimeError("Missing authorized SL12 material "+path)
    mats[key]=obj
u.SystemLibrary.execute_console_command(None,"Interchange.FeatureFlags.Import.FBX 0")
for name,row in batch.rows.items():
    opts=u.FbxImportUI()
    opts.automated_import_should_detect_type=False
    opts.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal=False
    opts.import_mesh=True
    opts.import_materials=False
    opts.import_textures=False
    data=opts.static_mesh_import_data
    data.combine_meshes=True
    data.convert_scene=False
    data.convert_scene_unit=False
    data.auto_generate_collision=False
    data.generate_lightmap_u_vs=False
    data.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task=u.AssetImportTask()
    task.filename=str(src/(name+'.fbx'))
    task.destination_name=name
    task.destination_path=dest
    task.options=opts
    task.factory=u.FbxFactory()
    task.automated=True
    task.replace_existing=False
    task.save=False
    tools.import_asset_tasks([task])
    if [str(p).split(".")[0] for p in task.imported_object_paths]!=[dest+"/"+name]:raise RuntimeError('Import failed '+name)
    mesh=assets.load_asset(dest+'/'+name)
    if not isinstance(mesh,u.StaticMesh) or sorted(str(v.material_slot_name).removeprefix("SL12_") for v in mesh.static_materials)!=sorted(row["slots"]):
        raise RuntimeError("Unexpected mesh or material slot set "+name)
    for i,slot in enumerate(mesh.static_materials):
        key=str(slot.material_slot_name).removeprefix('SL12_')
        mesh.set_material(i,mats[key])
    settings=mesh.get_editor_property('nanite_settings')
    settings.set_editor_property('enabled',False)
    mesh.set_editor_property('nanite_settings',settings)
    levels=u.StaticMeshReductionOptions()
    rules=[]
    for fraction,size in zip([1.,.29,.075,.016],row["screens"]):
        entry=u.StaticMeshReductionSettings()
        entry.percent_triangles=fraction
        entry.screen_size=size
        rules.append(entry)
    levels.reduction_settings=rules
    levels.auto_compute_lod_screen_size=False
    if ed.set_lods(mesh,levels)<1:raise RuntimeError('LOD build failed '+name)
    body=mesh.get_editor_property('body_setup')
    agg=body.get_editor_property('agg_geom')
    elements=[]
    for x,y,z,sx,sy,sz in row["boxes"]:
        elem=u.KBoxElem()
        elem.set_editor_property('center',u.Vector(x,y,z))
        for axis,value in zip('xyz',(sx,sy,sz)):elem.set_editor_property(axis,value)
        elements.append(elem)
    agg.set_editor_property('box_elems',elements)
    body.set_editor_property('agg_geom',agg)
    body.set_editor_property('collision_trace_flag',u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    mesh.set_editor_property('body_setup',body)
    shapes=u.GeometryScript_Collision.get_simple_collision_from_static_mesh(mesh)
    u.GeometryScript_Collision.set_simple_collision_of_static_mesh(shapes,mesh,u.GeometryScriptSetSimpleCollisionOptions())

    checked_levels(ed,mesh,row,True)
    if ed.get_simple_collision_count(mesh)!=len(row["boxes"]):
        raise RuntimeError("SL12 collision changed "+name)
    assets.set_metadata_tag(mesh,"AuthoringSource","Searchlight12_Defense")
    batch.stage(mesh)
batch.commit()
