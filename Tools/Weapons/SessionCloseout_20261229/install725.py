from pathlib import Path
import sys, json, traceback
project=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(project/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=True)
import unreal as u
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=project: raise RuntimeError('FPSGAME host required')
work=project/'Work/WeaponSessionCloseout_20261229'
work.mkdir(parents=True,exist_ok=True)
st=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
def get(o,k,default=None):
    try:return o.get_editor_property(k)
    except Exception:return default
def path(o):return o.get_path_name().split('.')[0] if o else None
import hashlib
folder='/Game/Weapons/OverUnder725/Fittings/Meshes'
name='SM_725_SD01'
key=folder+'/'+name
src=(project/'Content').resolve().parent/'ArtProduction/SourceAssets/Weapons/SecondaryShield_20261227/Game_725'
info=json.loads((src/'fit.json').read_text())
e=u.EditorAssetLibrary
if e.does_asset_exist(key):raise ValueError('Refusing to replace an existing fitting')
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
task=u.AssetImportTask();task.automated=True;task.save=False;task.filename=str(src/(name+'.fbx'))
task.destination_path=folder;task.destination_name=name
opt=u.FbxImportUI();opt.automated_import_should_detect_type=False;opt.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
opt.import_as_skeletal=False;opt.import_mesh=True;opt.import_animations=False
opt.import_materials=False;opt.import_textures=False;opt.override_full_name=True
d=opt.static_mesh_import_data;d.combine_meshes=True;d.auto_generate_collision=False;d.remove_degenerates=True
d.generate_lightmap_u_vs=False;d.build_nanite=False
d.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
task.factory=u.FbxFactory();task.options=opt
u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
m=u.load_asset(key)
if not m:raise RuntimeError('Import failed')
for i in range(1,4):
    if st.import_lod(m,i,str(src/(name+f'_LOD{i}.fbx')))!=i:raise RuntimeError('LOD '+str(i))
for i in range(4):
    b=st.get_lod_build_settings(m,i)
    for prop,val in dict(use_full_precision_u_vs=True,use_high_precision_tangent_basis=True,recompute_normals=False,recompute_tangents=True,use_mikk_t_space=True,distance_field_resolution_scale=0.).items():
        b.set_editor_property(prop,val)
    st.set_lod_build_settings(m,i,b)
if not st.set_lod_screen_sizes(m,[1.,.105,.047,.019]):raise RuntimeError('LOD screens')
if len(m.static_materials)!=2 or 'Graphite' not in str(m.static_materials[0].material_slot_name):raise ValueError(str(m.static_materials))
for i,material in enumerate(['/Game/Weapons/TacticalDevices20260913/SD01_R2/Materials/M_SD01_Graphite_4K','/Game/Weapons/OverUnder725/Fittings/Materials/M_725_InlaidSteel']):
    surf=u.load_asset(material)
    if not surf:raise RuntimeError(material)
    m.set_material(i,surf)
for socket,loc in info['sockets'].items():
    s=u.StaticMeshSocket(outer=m);s.set_editor_property('socket_name',socket);m.add_socket(s)
    s.set_editor_property('relative_location',u.Vector(*loc))
m.modify()
if not e.save_loaded_asset(m,False):raise RuntimeError('Save failed')
info.update(asset=key,sha256=hashlib.sha256((project/'Content'/(key[6:]+'.uasset')).read_bytes()).hexdigest(),triangles=[m.get_num_triangles(i) for i in range(4)])
(work/'725.json').write_text(json.dumps(info,indent=2))
