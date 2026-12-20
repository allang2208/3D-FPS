from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).parent))
import import_chest_serpent_ue5 as src
u=src.u
root=src.SRC_ROOT/'V16_20261219'
name='SM_ChestSerpent_Disguise'
ui=u.FbxImportUI()
ui.automated_import_should_detect_type=False
ui.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
ui.import_mesh=True
ui.import_as_skeletal=False
ui.import_textures=ui.import_materials=ui.import_animations=False
sd=ui.static_mesh_import_data
sd.combine_meshes=True
sd.auto_generate_collision=True
sd.one_convex_hull_per_ucx=True
sd.set_editor_property('static_mesh_lod_group','SmallProp')
sd.convert_scene=True
sd.convert_scene_unit=False
sd.import_uniform_scale=1.
task=u.AssetImportTask()
task.filename=str(root/'Exports'/(name+'.fbx'))
task.destination_path=src.DST_MESH
task.destination_name=name
task.options=ui
task.automated=True
task.replace_existing=True
task.save=False
src.TOOLS.import_asset_tasks([task])
if not task.imported_object_paths:raise RuntimeError('Missing closed chest FBX')
sm=src.must_load(src.DST_MESH+'/'+name)
materials=[]
for i,slot in enumerate(sm.get_editor_property('static_materials')):
    mat='M_ChestSerpent_ParasiticRoot' if 'ParasiticRoot' in str(slot.get_editor_property('material_slot_name')) else 'M_ChestSerpent_Chest'
    sm.set_material(i,src.must_load(src.DST_MAT+'/'+mat))
    materials.append(mat)
src.save_strict(sm,name)
info=dict(mesh=sm.get_path_name(),materials=materials,collision='UCX_Box',lod_group='SmallProp')
(root/'ue_import.json').write_text(json.dumps(info,indent=2),encoding='utf8')
u.log_warning('[V16_RECEIPT] '+str(info))
