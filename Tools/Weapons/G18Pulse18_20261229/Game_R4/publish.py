"""Create only the P18 marker packages in the live project."""
import os,sys,json
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[2]/'Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
import unreal as u
sys.path.insert(0,str(here.parent/'Game_R25'))
from p18_prop_policy import prepare_new_part
dest=Path(os.environ.get('FPS_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets'))/'Weapons'/here.parent.name/'Game_R4'
pkg='/Game/Weapons/G18/Pulse18_20261229'
icon='/Game/ColdSteelData/Icons'
E=u.EditorAssetLibrary; AT=u.AssetToolsHelpers.get_asset_tools(); L=u.MaterialEditingLibrary
SM=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
for d,n in [(icon,'g18_pulse_marker'),(pkg,'M_P18_Tracker'),(pkg,'SM_P18_Tracker')]:
    if E.does_asset_exist(d+'/'+n):raise RuntimeError('Occupied: '+d+'/'+n)
def task(src,folder,name):
    t=u.AssetImportTask();t.filename=str(dest/src);t.destination_path=folder;t.destination_name=name
    t.automated=True;t.replace_existing=False;t.save=False
    return t
t=task('g18_pulse_marker.png',icon,'g18_pulse_marker')
AT.import_asset_tasks([t])
tex=u.load_asset(icon+'/g18_pulse_marker')
tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_EDITOR_ICON)
tex.set_editor_property('lod_group',u.TextureGroup.TEXTUREGROUP_UI)
tex.set_editor_property('never_stream',True)
tex.set_editor_property('mip_gen_settings',u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
tex.set_editor_property('srgb',True)
mat=AT.create_asset('M_P18_Tracker',pkg,u.Material,u.MaterialFactoryNew())
v=L.create_material_expression(mat,u.MaterialExpressionVertexColor,-750,-180)
def connect(expr,pin,name):
    if not L.connect_material_property(expr,pin,getattr(u.MaterialProperty,'MP_'+name)):raise RuntimeError(name)
connect(v,'','BASE_COLOR')
for name,y,expr,kind in [('ROUGHNESS',110,'0.23 + 0.16 * (1.0 - saturate(C.b*3))','CMOT_FLOAT1'),
                        ('METALLIC',240,'saturate(0.78 - abs(C.r-C.b)*0.77)','CMOT_FLOAT1'),
                        ('EMISSIVE_COLOR',370,'float3(0.002,1.6,2.2)*saturate((C.b-C.r-0.35)*2.0)','CMOT_FLOAT3')]:
    node=L.create_material_expression(mat,u.MaterialExpressionCustom,-400,y)
    node.set_editor_property('code','return '+expr+';')
    node.set_editor_property('output_type',getattr(u.CustomMaterialOutputType,kind))
    ci=u.CustomInput();ci.set_editor_property("input_name","C");node.set_editor_property("inputs",[ci])
    if not L.connect_material_expressions(v,'',node,'C'):raise RuntimeError('color wiring')
    connect(node,'',name)
L.recompile_material(mat)
opts=u.FbxImportUI();opts.automated_import_should_detect_type=False
opts.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
opts.import_mesh=True;opts.import_as_skeletal=False;opts.import_materials=False
opts.import_textures=False;opts.import_animations=False;opts.create_physics_asset=False;opts.override_full_name=True
data=opts.static_mesh_import_data
data.combine_meshes=True;data.auto_generate_collision=False;data.generate_lightmap_u_vs=False
data.build_nanite=False;data.vertex_color_import_option=u.VertexColorImportOption.REPLACE
data.set_editor_property('normal_import_method',u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
t=task('TangentR2/SM_P18_Tracker_LOD0.fbx',pkg,'SM_P18_Tracker')
t.options=opts;t.factory=u.FbxFactory();AT.import_asset_tasks([t])
mesh=u.load_asset(pkg+'/SM_P18_Tracker')
for j in range(1,4):
    if SM.import_lod(mesh,j,str(dest/'TangentR2'/('SM_P18_Tracker_LOD%d.fbx'%j)))!=j:raise RuntimeError('LOD import')
SM.set_lod_screen_sizes(mesh,[1.,.078,.039,.016])
slots=list(mesh.get_editor_property('static_materials'))
for slot in slots:slot.material_interface=mat
mesh.set_editor_property('static_materials',slots)
prepare_new_part(u,mesh)
receipt=dict(ticket=os.environ['FPSGAME_QUEUE_BATCH'],saved=[])
for obj in (mat,mesh,tex):
    if not E.save_loaded_asset(obj,False):raise RuntimeError('save '+obj.get_path_name())
    receipt['saved'].append(obj.get_path_name())
    (dest/'published.json').write_text(json.dumps(receipt,indent=2))
print('P18_MARKER_SAVED',receipt)
