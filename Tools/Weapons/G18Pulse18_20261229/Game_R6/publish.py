"""Only publish the powered carrier still used on the SinglePort assembly."""
from pathlib import Path
import os,sys,json
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[2]/'Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
import unreal as u
sys.path.insert(0,str(here.parent/'Game_R25'))
from p18_prop_policy import prepare_new_part
dest=Path(os.environ.get('FPS_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets'))/'Weapons'/here.parent.name/here.name
base='/Game/Weapons/G18/Pulse18_20261229'
pkg=base+'/FrontFeed'
E=u.EditorAssetLibrary
AT=u.AssetToolsHelpers.get_asset_tools()
def load(p):
    obj=u.load_asset(p)
    if obj is None:raise RuntimeError('Missing dependency '+p)
    return obj
def task(name):
    opts=u.FbxImportUI()
    opts.automated_import_should_detect_type=False
    opts.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_mesh=True
    opts.import_as_skeletal=False
    opts.import_materials=False
    opts.import_textures=False
    opts.import_animations=False
    opts.create_physics_asset=False
    opts.override_full_name=True
    data=opts.static_mesh_import_data
    data.combine_meshes=True
    data.auto_generate_collision=False
    data.generate_lightmap_u_vs=False
    data.build_nanite=False
    data.vertex_color_import_option=u.VertexColorImportOption.REPLACE
    data.set_editor_property("normal_import_method",u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
    t=u.AssetImportTask();t.filename=str(dest/'Motion'/(name+'.fbx'));t.destination_path=pkg;t.destination_name=name
    t.automated=True;t.replace_existing=False;t.save=False;t.options=opts;t.factory=u.FbxFactory()
    AT.import_asset_tasks([t])
    return load(pkg+'/'+name)
name='SM_P18_Carrier'
if E.does_asset_exist(pkg+'/'+name):raise RuntimeError('Occupied: '+name)
if not E.does_directory_exist(pkg):E.make_directory(pkg)
mat=load(base+'/M_P18_Tracker')
mesh=task(name)
slots=list(mesh.get_editor_property('static_materials'))
for slot in slots:slot.material_interface=mat
mesh.set_editor_property('static_materials',slots)
prepare_new_part(u,mesh)
if not E.save_loaded_asset(mesh,False):raise RuntimeError('Could not save '+name)
receipt=dict(ticket=os.environ['FPSGAME_QUEUE_BATCH'],saved=[mesh.get_path_name()])
(dest/'carrier_saved.json').write_text(json.dumps(receipt,indent=2))
