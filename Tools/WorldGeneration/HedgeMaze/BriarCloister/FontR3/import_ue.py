"""Isolated stone/metal authoring. Never write to T2's separate Clearwater surface."""
from pathlib import Path
import unreal as u, os,json
root=Path(os.environ['BC_SOURCE'])
stage=Path(os.environ['BC_STAGE'])
recipe=Path(os.environ['BC_RECIPE'])
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=stage.resolve():raise RuntimeError('Use private stage')
dest='/Game/Dungeons/HedgeMaze/BriarFontR3'
tools=u.AssetToolsHelpers.get_asset_tools()
lib=u.EditorAssetLibrary
lib.make_directory(dest)
ed=u.MaterialEditingLibrary
mp=u.MaterialProperty
typ=u.CustomMaterialOutputType
mode=u.MaterialSamplerType
def must(path):
    a=lib.load_asset(path)
    if not a:raise RuntimeError(path)
    return a
# Keep the saved render and LOD policy on future batch reimports.
import importlib.util as _hc_import
from pathlib import Path as _HCPath
_hc_spec = _hc_import.spec_from_file_location('court_asset_policy',_HCPath(__file__).resolve().parents[2]/'Closeout20261220/policy.py')
_hc_policy = _hc_import.module_from_spec(_hc_spec)
_hc_spec.loader.exec_module(_hc_policy)
def save(a):
    if isinstance(a,u.StaticMesh):_hc_policy.apply(a)
    if isinstance(a,u.Material):_hc_policy.set_material_flags(a)
    if not lib.save_loaded_asset(a,False):raise RuntimeError(a.get_name())
def water_info(mat):
    parent=mat.get_base_material()
    return dict(path=mat.get_path_name(),base=parent.get_path_name(),shading_model=str(parent.get_editor_property('shading_model')))
mesh=must('/Game/Dungeons/HedgeMaze/BriarCloisterR1/SM_BC1_StillWater')
water=dict(surface=mesh.get_path_name(),slot0=water_info(mesh.get_material(0)),rollout=water_info(must('/Game/Fluids/ClearwaterV2Rain/MI_CWR_Basin')))
(stage/'water-binding.json').write_text(json.dumps(water,indent=2))
u.log('T2 water '+str(water))
def material(name,bronze):
    path=dest+'/'+name
    m=must(path) if lib.does_asset_exist(path) else tools.create_asset(name,dest,u.Material,u.MaterialFactoryNew())
    ed.delete_all_material_expressions(m)
    m.set_editor_property('used_with_instanced_static_meshes',True)
    m.set_editor_property('used_with_nanite',True)
    m.set_editor_property('two_sided',False)
    def node(cls,y,**kw):
        a=ed.create_material_expression(m,cls,-1170,y)
        for k,v in kw.items():a.set_editor_property(k,v)
        return a
    def tex(path,y):
        img=must(path)
        cs=img.get_editor_property('compression_settings')
        sampler=mode.SAMPLERTYPE_COLOR if img.get_editor_property('srgb') else mode.SAMPLERTYPE_LINEAR_COLOR
        if cs==u.TextureCompressionSettings.TC_NORMALMAP:sampler=mode.SAMPLERTYPE_NORMAL
        if cs==u.TextureCompressionSettings.TC_MASKS:sampler=mode.SAMPLERTYPE_MASKS
        return node(u.MaterialExpressionTextureObject,y,texture=img,sampler_type=sampler)
    ins=dict(UV=node(u.MaterialExpressionTextureCoordinate,-560),Tag=node(u.MaterialExpressionTextureCoordinate,-398,coordinate_index=1),
        Loc=node(u.MaterialExpressionTextureCoordinate,-252,coordinate_index=2),
        Rain=node(u.MaterialExpressionCollectionParameter,-74,collection=must('/Game/Weather/Materials/MPC_FPS_Weather'),parameter_name='WeatherWetness'))
    props={'return':mp.MP_BASE_COLOR,'OutNormal':mp.MP_NORMAL,'OutRough':mp.MP_ROUGHNESS,'OutAO':mp.MP_AMBIENT_OCCLUSION,'OutSpec':mp.MP_SPECULAR}
    if bronze:
        trim='/Game/Dungeons/HedgeMaze/ThornBellCourtR2/T_TB_Trim'
        ins.update(Trim=tex(trim,132),TrimN=tex(trim+'_N',304))
        props['OutMetal']=mp.MP_METALLIC
    else:
        pillar='/Game/UnrealNormandy/Textures/T_StoneSurface_00A_'
        moss='/Game/Dungeons/HedgeMaze/Textures/T_HMV3_branch_mossy_3d_'
        ins.update(Scan=tex(pillar+'BaseColor',100),StoneN=tex(pillar+'Normal',288),Pack=tex(pillar+'RHAOM',476),
            Moss=tex(moss+'BC',652),MossN=tex(moss+'N',835),World=node(u.MaterialExpressionWorldPosition,1020))
    c=ed.create_material_expression(m,u.MaterialExpressionCustom,-458,0)
    c.set_editor_property('output_type',typ.CMOT_FLOAT3)
    extras=[]
    for k in list(props)[1:]:
        q=u.CustomOutput();q.set_editor_property('output_name',k)
        q.set_editor_property('output_type',typ.CMOT_FLOAT3 if k=='OutNormal' else typ.CMOT_FLOAT1)
        extras.append(q)
    c.set_editor_property('additional_outputs',extras)
    arr=[]
    for k in ins:
        q=u.CustomInput();q.set_editor_property('input_name',k);arr.append(q)
    c.set_editor_property('inputs',arr)
    for k,v in ins.items():
        if not ed.connect_material_expressions(v,'',c,k):raise RuntimeError(k)
    c.set_editor_property('code',(recipe/('bronze.ush' if bronze else 'stone.ush')).read_text(encoding='utf8'))
    for pin,prop in props.items():
        if not ed.connect_material_property(c,pin,prop):raise RuntimeError(pin)
    ed.recompile_material(m);save(m)
    return m
def load(file):
    t=u.AssetImportTask()
    t.filename=str(file);t.destination_path=dest;t.automated=True;t.replace_existing=True;t.save=False
    o=u.FbxImportUI();o.automated_import_should_detect_type=False;o.import_as_skeletal=False;o.import_materials=False;o.import_textures=False
    o.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    d=o.static_mesh_import_data
    d.combine_meshes=False;d.convert_scene_unit=False;d.import_uniform_scale=1.
    d.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    d.auto_generate_collision=False;d.one_convex_hull_per_ucx=True;d.generate_lightmap_u_vs=False
    t.options=o
    tools.import_asset_tasks([t])
    return must(dest+'/'+file.stem)
saved={}
for key in ['Font','Band']:
    mat=material('M_BC3_'+key,key=='Band')
    a=load(root/('SM_BC3_'+key+'.fbx'))
    a.set_material(0,mat)
    ns=a.get_editor_property('nanite_settings')
    ns.set_editor_property('enabled',True)
    a.set_editor_property('nanite_settings',ns)
    save(a)
    saved[key]=dict(path=a.get_path_name(),material=mat.get_path_name(),bounds=str(a.get_bounding_box()))
    u.log('T2 mesh '+str(saved[key]))
(stage/'saved.json').write_text(json.dumps(saved,indent=2))
