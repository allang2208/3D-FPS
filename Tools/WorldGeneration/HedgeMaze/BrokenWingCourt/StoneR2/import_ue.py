"""UE 5.8 isolated authoring. Never resave shared materials or the source sculpture."""
from pathlib import Path
import unreal as u
import os,json
stage=Path(os.environ['BW_STAGE'])
src=Path(os.environ['BW_SOURCE'])
recipe=Path(os.environ['BW_RECIPE'])
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=stage.resolve():
    raise RuntimeError('T7 requires a private stage')
folder='/Game/Dungeons/HedgeMaze/BrokenWingCourtR2'
lib=u.EditorAssetLibrary
ed=u.MaterialEditingLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
mp=u.MaterialProperty
typ=u.CustomMaterialOutputType
mode=u.MaterialSamplerType
if not lib.does_directory_exist(folder):lib.make_directory(folder)
def load(name):
    item=lib.load_asset(name)
    if not item:raise RuntimeError(name)
    return item
import importlib.util as _hc_import
_hc_spec=_hc_import.spec_from_file_location('court_asset_policy',Path(__file__).resolve().parents[2]/'Closeout20261220/policy.py')
_hc_policy=_hc_import.module_from_spec(_hc_spec)
_hc_spec.loader.exec_module(_hc_policy)
def save(item):
    if isinstance(item,u.StaticMesh) and item.get_name()=='SM_BW_Scree':_hc_policy.apply(item)
    if not lib.save_loaded_asset(item,False):raise RuntimeError(item.get_path_name())
def finish(m):
    m.set_editor_property('used_with_instanced_static_meshes',True)
    m.set_editor_property('used_with_nanite',True)
    ed.recompile_material(m)
    save(m)
    return m
def node(m,cls,y,**kw):
    a=ed.create_material_expression(m,cls,-1210,y)
    for k,v in kw.items():a.set_editor_property(k,v)
    return a
def tex(m,name,y):
    t=load(name);cs=t.get_editor_property('compression_settings')
    st=mode.SAMPLERTYPE_COLOR if t.get_editor_property('srgb') else mode.SAMPLERTYPE_LINEAR_COLOR
    if cs==u.TextureCompressionSettings.TC_NORMALMAP:st=mode.SAMPLERTYPE_NORMAL
    if cs==u.TextureCompressionSettings.TC_MASKS:st=mode.SAMPLERTYPE_MASKS
    return node(m,u.MaterialExpressionTextureObject,y,texture=t,sampler_type=st)
def uv(m,id,y):return node(m,u.MaterialExpressionTextureCoordinate,y,coordinate_index=id)
def inputs(expr,pins):
    array=list(expr.get_editor_property('inputs'))
    names=[str(i.get_editor_property('input_name')) for i in array]
    for nm in pins:
        if nm not in names:
            a=u.CustomInput();a.set_editor_property('input_name',nm);array.append(a)
    expr.set_editor_property('inputs',array)
    for key,n in pins.items():
        if not ed.connect_material_expressions(n,'',expr,key):raise RuntimeError(key)
def stone():
    name='M_BW2_CourtStone'
    m=load(folder+'/'+name) if lib.does_asset_exist(folder+'/'+name) else tools.create_asset(name,folder,u.Material,u.MaterialFactoryNew())
    ed.delete_all_material_expressions(m)
    s='/Game/UnrealNormandy/Textures/T_StoneSurface_00A_'
    split='/Game/UnrealNormandy/Textures/T_LC_RockBasaltLichen_00A_'
    moss='/Game/Dungeons/HedgeMaze/Textures/T_HMV3_branch_mossy_3d_'
    band='/Game/Dungeons/HedgeMaze/ThornBellCourtR2/T_TB_Trim'
    ins=dict(UV=uv(m,0,-860),Tag=uv(m,1,-716),Loc=uv(m,2,-565),SeedData=uv(m,3,-415),
        Rain=node(m,u.MaterialExpressionCollectionParameter,-220,collection=load('/Game/Weather/Materials/MPC_FPS_Weather'),parameter_name='WeatherWetness'),
        World=node(m,u.MaterialExpressionWorldPosition,-30),Scan=tex(m,s+'BaseColor',162),StoneN=tex(m,s+'Normal',350),
        Pack=tex(m,s+'RHAOM',540),Lichen=tex(m,split+'Albedo',730),SplitN=tex(m,split+'Normal',917),
        SplitPack=tex(m,split+'RHAOM',1108),Moss=tex(m,moss+'BC',1304),MossN=tex(m,moss+'N',1492),
        Trim=tex(m,band,1678),TrimN=tex(m,band+'_N',1864))
    custom=ed.create_material_expression(m,u.MaterialExpressionCustom,-505,-40)
    custom.set_editor_property('output_type',typ.CMOT_FLOAT3)
    props={'return':mp.MP_BASE_COLOR,'OutNormal':mp.MP_NORMAL,'OutRough':mp.MP_ROUGHNESS,
           'OutAO':mp.MP_AMBIENT_OCCLUSION,'OutSpec':mp.MP_SPECULAR,'OutMetal':mp.MP_METALLIC}
    more=[]
    for key in list(props)[1:]:
        c=u.CustomOutput();c.set_editor_property('output_name',key)
        c.set_editor_property('output_type',typ.CMOT_FLOAT3 if key=='OutNormal' else typ.CMOT_FLOAT1)
        more.append(c)
    custom.set_editor_property('additional_outputs',more)
    inputs(custom,ins)
    custom.set_editor_property('code',(recipe/'stone.ush').read_text(encoding='utf-8-sig'))
    for nm,prop in props.items():
        if not ed.connect_material_property(custom,nm,prop):raise RuntimeError(nm)
    return finish(m)
def flags():
    # Keep the existing 4-way height blend, UV clamp, graze fade, rain network and shadow taps.
    base='/Game/Dungeons/HedgeMaze/WhisperSocketV32/M_WG_RadialFlags'
    target=folder+'/M_BW2_Cap'
    if not lib.does_asset_exist(target):lib.duplicate_asset(base,target)
    m=load(target)
    master=ed.get_material_property_input_node(load(base),mp.MP_BASE_COLOR)
    expr=ed.get_material_property_input_node(m,mp.MP_BASE_COLOR)
    if expr.get_outer()!=m:raise RuntimeError('T7 cap not independently owned')
    shader=master.get_editor_property('code')
    start=shader.index('float2 pitch=')
    end=shader.index('float2 sheetCm',start)
    shader=shader[:start]+'''// One physical slab, one stable atlas choice. Measurements in cm.
float2 pitch=max(BWSize.xy,float2(20.,20.));
''' + shader[end:]
    shader=shader.replace('float pomDepthCm = 1.7 *','float pomDepthCm = 1.42 *')
    shader=shader[:shader.index('// Cement dust')]+'''// AO from the actual talons and sloped stone edges in local space.
float footShade=saturate(BWLocal.x);
float edgeWear=saturate(BWLocal.y);
float sideGap=min(min(a21Frac.x,1.-a21Frac.x),min(a21Frac.y,1.-a21Frac.y));
float bwGap=1.-smoothstep(.008,.067,sideGap);
float bwDeposit=saturate((.50*bwGap+.91*(1.-footShade)+.34*cavity24)*(.58+.54*a20Weather+.25*gwWet));
col*=lerp(float3(1.07,1.052,1.02),float3(.57,.61,.51),bwDeposit);
col+=float3(.014,.011,.008)*smoothstep(.55,.92,edgeWear);
OutRough=clamp(OutRough+.058*bwDeposit-.04*edgeWear,.22,.93);
OutAO*=max(.33,footShade)*(1.-.14*bwGap);
return saturate(col);
'''
    (src/'cap_compiled.ush').write_text(shader,encoding='utf8')
    m.modify();expr.modify();expr.set_editor_property('code',shader)
    names={str(p.get_editor_property('input_name')) for p in expr.get_editor_property('inputs')}
    if not {'BWSize','BWLocal'}<=names:inputs(expr,{'BWSize':uv(m,1,3180),'BWLocal':uv(m,2,3340)})
    return finish(m)
def mesh(name):
    t=u.AssetImportTask();t.filename=str(src/(name+'.fbx'));t.destination_path=folder
    t.automated=True;t.replace_existing=True;t.save=False
    opts=u.FbxImportUI();opts.automated_import_should_detect_type=False;opts.import_as_skeletal=False
    opts.import_materials=False;opts.import_textures=False
    opts.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    d=opts.static_mesh_import_data;d.convert_scene_unit=False;d.import_uniform_scale=1.
    d.combine_meshes=False;d.auto_generate_collision=False;d.one_convex_hull_per_ucx=True
    d.generate_lightmap_u_vs=False;d.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    t.options=opts;tools.import_asset_tasks([t])
    obj=load(folder+'/'+name)
    materials=[]
    for i,slot in enumerate(obj.get_editor_property('static_materials')):
        key=str(slot.get_editor_property('imported_material_slot_name'))
        obj.set_material(i,palette[key])
        materials.append(key)
    ns=obj.get_editor_property('nanite_settings')
    ns.set_editor_property('enabled',True)
    obj.set_editor_property('nanite_settings',ns)
    save(obj)
    return dict(asset=obj.get_path_name(),materials=materials)
# Opening the prepared graph after all new pins have been wired avoids saving an
# intermediate shader map built while the editor is adding its inputs one by one.
if os.environ.get('BW_PASS')=='finish':
    cap=flags()
    stone_obj=finish(load(folder+'/M_BW2_CourtStone'))
    for key in ('SM_BW_Plinth','SM_BW_Scree'):
        asset=load(folder+'/'+key)
        settings=asset.get_editor_property('nanite_settings')
        settings.set_editor_property('enabled',True)
        asset.set_editor_property('nanite_settings',settings)
        save(asset)
    (stage/'finish.json').write_text(json.dumps(dict(ashlar=stone_obj.get_path_name(),flags=cap.get_path_name()),indent=2))
else:
    palette={'M_BW2_CourtStone':stone(),'M_BW2_Cap':flags()}
    items={n:mesh(n) for n in ('SM_BW_Plinth','SM_BW_Scree')}
    (stage/'saved.json').write_text(json.dumps(dict(meshes=items,materials=list(palette),runtime_tested=False),indent=2))
