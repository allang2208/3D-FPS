"""UE5.8 isolated authoring. Derive the socket only; no edits to the template or live stone library."""
import unreal as u,os,json
from pathlib import Path
stage=Path(os.environ['WG_STAGE'])
src=Path(os.environ['WG_SOURCE'])
recipe=Path(os.environ['WG_RECIPE'])
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=stage.resolve():
    raise RuntimeError('Use the isolated TB host')
ed=u.MaterialEditingLibrary
lib=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
folder='/Game/Dungeons/HedgeMaze/WhisperSocketV32'
lib.make_directory(folder)
def must(path):
    a=u.load_asset(path)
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
def finish(m):
    m.set_editor_property('used_with_instanced_static_meshes',True)
    ed.recompile_material(m)
    save(m)
def read(name):
    return (recipe/name).read_text(encoding='utf-8-sig')
# Same material expression / importer conventions as the hedge kit.
common=(recipe.parents[1]/'PlanA20/lib.py').read_text(encoding='utf-8-sig')
exec(common[:common.index('def import_piece')])
def paving():
    base='/Game/Fluids/GardenWeather/M_GW_HM_V6_FlagstoneRelief'
    path=folder+'/M_WG_RadialFlags'
    if not lib.does_asset_exist(path):lib.duplicate_asset(base,path)
    m=must(path)
    node=ed.get_material_property_input_node(m,u.MaterialProperty.MP_BASE_COLOR)
    if not isinstance(node,u.MaterialExpressionCustom):raise RuntimeError('Unexpected flagstone expression')
    if node.get_outer()!=m:raise RuntimeError('Unowned graph')
    live=ed.get_material_property_input_node(must(base),u.MaterialProperty.MP_BASE_COLOR)
    code=live.get_editor_property('code')
    def region(a,b,body):
        nonlocal code
        i=code.index(a);j=code.index(b,i)
        code=code[:i]+body+'\n'+code[j:]
    def replace(a,b):
        nonlocal code
        if a not in code:raise RuntimeError('Paving graph changed at '+a)
        code=code.replace(a,b,1)
    region('// HM_PLAN_A21. Each pair','// 2) Per-Tile',read('radial.ush'))
    region('float2 gx = ddx(p)/sheetCm;', 'float2 gxH =',read('gradients.ush'))
    replace('-(vTan.xy)', '-float2(dot(vTan.xy,wgT),dot(vTan.xy,wgB))')
    replace('float2 maxOffUV = maxOffCm / sheetCm;', 'float2 maxOffUV = .958*maxOffCm / sheetCm;')
    # Clamp every height tap, including the four self-shadow taps, to this sector.
    for coord in ('uT','uM','uvHit + shDirUV * sf'):
        replace('Height4Sampler, '+coord+',','Height4Sampler, clamp('+coord+', (a21Sample+.009)*.25, (a21Sample+.991)*.25),')
    replace('nBl.xy * 1.54 + gradUV * 0.82','wgT*(nBl.x*1.54+gradUV.x*.82)+wgB*(nBl.y*1.54+gradUV.y*.82)')
    region('float2 a20Grid=', 'float2 a20RockUV=', 'float a20Rim=lerp(96.,3.,max(wgBore,wgRim));')
    replace('float age22=saturate(floor((EdgeBits+.1)/16.)/7.);','float age22=.56;')
    replace('return saturate(col);','''// Cement dust darkens the footing, not the raised outer bevel.
float wgWear=saturate(.68*wgBore+.32*wgRim+.48*wgJoint+.18*cavity24);
float wgDeposit=wgWear*saturate(.28+.65*a20Weather+.44*gwWet);
col*=lerp(float3(1.01,1.01,1.),float3(.52,.56,.48),wgDeposit);
col*=1.-.18*wgJoint;
OutRough=clamp(OutRough+.06*wgDeposit-.045*wgBore,.16,.94);
OutAO*=1.-.24*wgBore-.14*wgJoint;
return saturate(col);''')
    (src/'radial_compiled.ush').write_text(code,encoding='utf8')
    m.modify();node.modify()
    node.set_editor_property('code',code)
    # When rebuilding, keep already-connected UV and instance nodes.
    existing={str(q.get_editor_property('input_name')) for q in node.get_editor_property('inputs')}
    if not {'WedgeUV','InstanceKey'}<=existing:
        connect_inputs(node,{'WedgeUV':expression(m,u.MaterialExpressionTextureCoordinate,-1310,2860),
                             'InstanceKey':expression(m,u.MaterialExpressionPerInstanceRandom,-1310,2970)})
    finish(m)
    return m
def bronze():
    name='M_WG_ThrustRace'
    path=folder+'/'+name
    m=must(path) if lib.does_asset_exist(path) else tools.create_asset(name,folder,u.Material,u.MaterialFactoryNew())
    ed.delete_all_material_expressions(m)
    root='/Game/Dungeons/HedgeMaze/ThornBellCourtR2/T_TB_Trim'
    typ=u.CustomMaterialOutputType
    c=expression(m,u.MaterialExpressionCustom,-460,-30,code=read('race.ush'),output_type=typ.CMOT_FLOAT3)
    outputs=[]
    mp=u.MaterialProperty
    pins={'return':mp.MP_BASE_COLOR,'OutNormal':mp.MP_NORMAL,'OutRough':mp.MP_ROUGHNESS,'OutMetal':mp.MP_METALLIC,'OutAO':mp.MP_AMBIENT_OCCLUSION}
    for pin in list(pins)[1:]:
        q=u.CustomOutput()
        q.set_editor_property('output_name',pin)
        q.set_editor_property('output_type',typ.CMOT_FLOAT3 if pin=='OutNormal' else typ.CMOT_FLOAT1)
        outputs.append(q)
    c.set_editor_property('additional_outputs',outputs)
    connect_inputs(c,{'UV':expression(m,u.MaterialExpressionTextureCoordinate,-1020,-160),'Wet':wetness(m),
                      'TrimMap':tex(m,root,'B',120),'TrimNormal':tex(m,root+'_N','N',350)})
    for k,prop in pins.items():
        if not ed.connect_material_property(c,k,prop):raise RuntimeError(k)
    finish(m)
    return m
stone=paving()
race=bronze()
task=u.AssetImportTask()
task.filename=str(src/'SM_WG_SocketV32.fbx');task.destination_path=folder
task.automated=True;task.replace_existing=True;task.save=False
o=u.FbxImportUI()
o.automated_import_should_detect_type=False
o.import_as_skeletal=False;o.import_materials=False;o.import_textures=False
o.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
d=o.static_mesh_import_data
d.convert_scene_unit=False;d.import_uniform_scale=1.;d.combine_meshes=True
d.auto_generate_collision=False;d.generate_lightmap_u_vs=False
d.normal_import_method=u.FBXNormalImportMethod.FBXNIM_COMPUTE_NORMALS
task.options=o
tools.import_asset_tasks([task])
mesh=must(folder+'/SM_WG_SocketV32')
assign={}
for i,slot in enumerate(mesh.get_editor_property('static_materials')):
    name=str(slot.get_editor_property('material_slot_name'))
    mat={stone.get_name():stone,race.get_name():race}[name]
    mesh.set_material(i,mat)
    assign[name]=i
if len(assign)!=2:raise RuntimeError(str(assign))
save(mesh)
(stage/'saved.json').write_text(json.dumps(dict(materials=assign,mesh=mesh.get_path_name(),bounds=str(mesh.get_bounding_box())),indent=2))
