"""Update the four mesh LODs of this task's existing marker, keeping icon and material."""
from pathlib import Path
import sys,json,os
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[2]/'Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
import unreal as u
base=Path(os.environ.get('FPS_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets'))/'Weapons'/here.parent.name/'Game_R4'
dest=base/'TangentR2'
folder='/Game/Weapons/G18/Pulse18_20261229'
name='SM_P18_Tracker'
path=folder+'/'+name
if path+'.'+name not in json.loads((base/'published.json').read_text())['saved']:raise RuntimeError('Marker not in R4')
E=u.EditorAssetLibrary
mesh=u.load_asset(path)
material=u.load_asset(folder+'/M_P18_Tracker')
if not mesh or not material:raise RuntimeError('R4 model required')
SM=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
opts=u.FbxImportUI();opts.automated_import_should_detect_type=False
opts.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
opts.import_mesh=True;opts.import_as_skeletal=False;opts.import_materials=False
opts.import_textures=False;opts.import_animations=False;opts.create_physics_asset=False;opts.override_full_name=True
data=opts.static_mesh_import_data
data.combine_meshes=True;data.auto_generate_collision=False;data.generate_lightmap_u_vs=False
data.build_nanite=False;data.vertex_color_import_option=u.VertexColorImportOption.REPLACE
data.set_editor_property('normal_import_method',u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
task=u.AssetImportTask()
task.filename=str(dest/(name+'_LOD0.fbx'));task.destination_path=folder;task.destination_name=name
task.automated=True;task.replace_existing=True;task.replace_existing_settings=True
task.save=False;task.options=opts;task.factory=u.FbxFactory()
u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
if not task.imported_object_paths or not any(str(p).split('.')[0]==path for p in task.imported_object_paths):
    raise RuntimeError('Static mesh update not returned by importer')
mesh=u.load_asset(path)
for i in range(1,4):
    if SM.import_lod(mesh,i,str(dest/(name+'_LOD%d.fbx'%i)))!=i:raise RuntimeError('LOD update')
SM.set_lod_screen_sizes(mesh,[1.,.078,.039,.016])
slots=list(mesh.get_editor_property('static_materials'))
for slot in slots:slot.material_interface=material
mesh.set_editor_property('static_materials',slots)
if not E.save_loaded_asset(mesh,False):raise RuntimeError('Could not save marker')
receipt=dict(ticket=os.environ['FPSGAME_QUEUE_BATCH'],saved=[mesh.get_path_name()],lod_source='TangentR2')
(dest/'saved.json').write_text(json.dumps(receipt,indent=2))
print('P18_TANGENTS_SAVED',receipt)
