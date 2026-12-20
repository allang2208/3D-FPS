"""UE 5.8 private import, no saves to donor packages."""
import os,json
import unreal as u
from pathlib import Path
host=Path(os.environ['CR_HOST'])
source=Path(os.environ['CR_BENCH'])
recipe=Path(os.environ['CR_TOOL'])
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=host.resolve():raise RuntimeError('private host required')
lib=u.EditorAssetLibrary
ed=u.MaterialEditingLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
mp=u.MaterialProperty
typ=u.CustomMaterialOutputType
sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.get_default_object(u.StaticMeshEditorSubsystem)
root='/Game/Dungeons/HedgeMaze/CanopyBenchR3'
if not lib.does_directory_exist(root):lib.make_directory(root)
def must(path):
    ob=lib.load_asset(path)
    if not ob:raise RuntimeError(path)
    return ob
def save(a):
    if not a.get_path_name().startswith(root+'/') or not lib.save_loaded_asset(a,False):raise RuntimeError(a.get_name())
mname='M_CR3_OakSeat'
m=must(root+'/'+mname) if lib.does_asset_exist(root+'/'+mname) else tools.create_asset(mname,root,u.Material,u.MaterialFactoryNew())
ed.delete_all_material_expressions(m)
m.set_editor_property('used_with_instanced_static_meshes',True)
m.set_editor_property('used_with_nanite',True)
def node(c,x,y,**props):
    item=ed.create_material_expression(m,c,x,y)
    for k,v in props.items():item.set_editor_property(k,v)
    return item
def tex(path,y):
    t=must(path)
    fmt=t.get_editor_property('compression_settings')
    kind=u.MaterialSamplerType
    st=kind.SAMPLERTYPE_COLOR if t.get_editor_property('srgb') else kind.SAMPLERTYPE_LINEAR_COLOR
    if fmt==u.TextureCompressionSettings.TC_NORMALMAP:st=kind.SAMPLERTYPE_NORMAL
    if fmt==u.TextureCompressionSettings.TC_MASKS:st=kind.SAMPLERTYPE_MASKS
    return node(u.MaterialExpressionTextureObject,-1170,y,texture=t,sampler_type=st)
def uv(n,y):return node(u.MaterialExpressionTextureCoordinate,-1170,y,coordinate_index=n)
stone='/Game/UnrealNormandy/Textures/T_StoneSurface_00A_'
inputs=dict(StoneUV=uv(0,-820),Finish=uv(1,-653),Contact=uv(2,-498),Grain=uv(3,-336),
    Rain=node(u.MaterialExpressionCollectionParameter,-1170,-150,collection=must('/Game/Weather/Materials/MPC_FPS_Weather'),parameter_name='WeatherWetness'),
    Quarry=tex(stone+'BaseColor',79),StoneN=tex(stone+'Normal',266),StonePack=tex(stone+'RHAOM',460),
    Growth=tex('/Game/Dungeons/HedgeMaze/Textures/T_HMV3_branch_mossy_3d_BC',655))
ports={'return':mp.MP_BASE_COLOR,'RoundNormal':mp.MP_NORMAL,'GrainRoughness':mp.MP_ROUGHNESS,'ContactAO':mp.MP_AMBIENT_OCCLUSION,'SurfaceSpec':mp.MP_SPECULAR,'MetalWeight':mp.MP_METALLIC}
n=node(u.MaterialExpressionCustom,-490,-290,output_type=typ.CMOT_FLOAT3)
outs=[]
for k in list(ports)[1:]:
    pin=u.CustomOutput();pin.set_editor_property('output_name',k)
    pin.set_editor_property('output_type',typ.CMOT_FLOAT3 if k=='RoundNormal' else typ.CMOT_FLOAT1)
    outs.append(pin)
n.set_editor_property('additional_outputs',outs)
pins=[]
for k in inputs:
    pin=u.CustomInput();pin.set_editor_property('input_name',k);pins.append(pin)
n.set_editor_property('inputs',pins)
n.set_editor_property('code',(recipe/'limestone.ush').read_text(encoding='utf-8-sig'))
for k,v in inputs.items():
    if not ed.connect_material_expressions(v,'',n,k):raise RuntimeError(k)
for k,v in ports.items():
    if not ed.connect_material_property(n,k,v):raise RuntimeError(k)
ed.recompile_material(m);save(m)
name='SM_CR3_OakSeat'
t=u.AssetImportTask();t.filename=str(source/(name+'.fbx'));t.destination_path=root
t.automated=True;t.save=False;t.replace_existing=True
o=u.FbxImportUI();o.automated_import_should_detect_type=False;o.import_as_skeletal=False
o.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
o.import_materials=False;o.import_textures=False
d=o.static_mesh_import_data
d.import_uniform_scale=1.;d.convert_scene_unit=False;d.combine_meshes=False
d.generate_lightmap_u_vs=False;d.auto_generate_collision=False;d.one_convex_hull_per_ucx=True
d.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
d.normal_generation_method=u.FBXNormalGenerationMethod.BUILT_IN
t.options=o
tools.import_asset_tasks([t])
sm=must(root+'/'+name)
sm.modify();sm.set_material(0,m)
build=sub.get_lod_build_settings(sm,0)
build.set_editor_property('use_full_precision_u_vs',True)
sub.set_lod_build_settings(sm,0,build)
ns=sm.get_editor_property('nanite_settings');ns.enabled=True;ns.explicit_tangents=True
ns.generate_fallback=u.NaniteGenerateFallback.ENABLED
ns.fallback_target=u.NaniteFallbackTarget.PERCENT_TRIANGLES;ns.fallback_percent_triangles=.42
sm.set_editor_property('nanite_settings',ns)
save(sm)
spec=dict(mesh=sm.get_path_name(),material=sm.get_material(0).get_path_name(),nanite=sm.get_editor_property('nanite_settings').enabled,
          convex=sub.get_convex_collision_count(sm),slots=len(sm.get_editor_property('static_materials')),uvs=sub.get_num_uv_channels(sm,0),
          fallback_tris=sm.get_num_triangles(0))
(host/'receipt.json').write_text(json.dumps(spec,indent=2))
print('T8_Seat',spec,flush=True)
