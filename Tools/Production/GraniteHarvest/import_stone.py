"""Import only plain harvestable granite into the isolated publishing project."""
import unreal as u
from pathlib import Path
import json,os
root=Path(os.environ['HARVEST_AUTHOR_ROOT']).resolve()
report=Path(os.environ['HARVEST_RECEIPT']).resolve()
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
if project!=report.parent/'Host' or '-run=pythonscript' not in u.SystemLibrary.get_command_line().lower():
    raise RuntimeError('Only the isolated host may write these packages.')
out='/Game/WorldGeneration/TemperateHills/OreRocks'
A=u.AssetToolsHelpers.get_asset_tools()
E=u.EditorAssetLibrary
L=u.MaterialEditingLibrary
sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
def save(asset):
    if not E.save_loaded_asset(asset,False):raise RuntimeError('Save failed '+asset.get_name())
    return asset.get_path_name()
def get(name,cls,factory):
    return u.load_asset(out+'/'+name) if E.does_asset_exist(out+'/'+name) else A.create_asset(name,out,cls,factory)
def load_source(f,dest,fbx=False):
    t=u.AssetImportTask()
    t.filename=str(f)
    t.destination_path=dest
    t.destination_name=f.stem
    t.automated=True
    t.replace_existing=True
    t.replace_existing_settings=True
    t.save=False
    if fbx:
        opts=u.FbxImportUI()
        opts.automated_import_should_detect_type=False
        opts.import_mesh=True
        opts.import_as_skeletal=False
        opts.import_animations=False
        opts.import_materials=False
        opts.import_textures=False
        opts.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
        data=opts.static_mesh_import_data
        data.combine_meshes=True
        data.auto_generate_collision=False
        data.one_convex_hull_per_ucx=True
        data.convert_scene_unit=True
        data.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        data.set_editor_property("generate_lightmap_u_vs",False)
        t.factory=u.FbxFactory()
        t.options=opts
    A.import_asset_tasks([t])
    asset=u.load_asset(dest+'/'+f.stem)
    if not asset:raise RuntimeError('Import failed '+str(f))
    asset.modify()
    return asset
K=u.TextureCompressionSettings
T=u.MaterialSamplerType
P=u.MaterialProperty
entries=json.loads((root/'variants.json').read_text(encoding='utf8'))
expected={f'SM_LS_Rock_0{i}A_Stone':key for i,key in enumerate(('A_Slab','B_Fin','C_Erratic'),1)}
abc=any('variant' in item for item in entries)
if abc and {e['name']:e['variant'] for e in entries}!=expected:
    raise ValueError('The ABC batch must replace exactly slots 01A..03A')
maps=[]
instances={}
# For the ABC set, the host contains read-only copies of the published master and
# its three default textures. Override the parameters per rock, never resave 00A.
if abc:
    m=u.load_asset(out+'/M_HillsGraniteMV')
    if not m:raise RuntimeError('Stage the existing shared granite master first')
else:
    m=get("M_HillsGraniteMV",u.Material,u.MaterialFactoryNew())
    L.delete_all_material_expressions(m)
    m.set_editor_property('used_with_instanced_static_meshes',True)

def instance(key):
    suffix='_'+key if key else ''
    texset={}
    for i,(tag,codec,sampler,output,pin) in enumerate((
        ("BC",K.TC_DEFAULT,T.SAMPLERTYPE_COLOR,P.MP_BASE_COLOR,""),
        ("N",K.TC_NORMALMAP,T.SAMPLERTYPE_NORMAL,P.MP_NORMAL,""),
        ("R",K.TC_MASKS,T.SAMPLERTYPE_MASKS,P.MP_ROUGHNESS,"R"))):
        tex=load_source(root/'Textures'/('T_HillsGraniteMV'+suffix+'_'+tag+'.png'),out+'/Textures')
        tex.set_editor_property('compression_settings',codec)
        tex.set_editor_property('srgb',tag=='BC')
        tex.set_editor_property('never_stream',False)
        tex.set_editor_property('flip_green_channel',False)
        maps.append(save(tex))
        texset['Granite_'+tag]=tex
        if not abc:
            node=L.create_material_expression(m,u.MaterialExpressionTextureSampleParameter2D,-540,315*i-290)
            node.set_editor_property('parameter_name','Granite_'+tag)
            node.set_editor_property('texture',tex)
            node.set_editor_property('sampler_type',sampler)
            if not L.connect_material_property(node,pin,output):raise RuntimeError('Texture bind '+tag)
    if not abc:
        L.recompile_material(m)
        save(m)
    mi=get("MI_OreHost_Stone"+suffix,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
    L.set_material_instance_parent(mi,m)
    if abc:
        for parameter,tex in texset.items():
            # UE 5.8 can return False for a successful write (see EastRiverRoad).
            L.set_material_instance_texture_parameter_value(mi,parameter,tex)
    L.update_material_instance(mi)
    if abc:
        for parameter,tex in texset.items():
            mapped=L.get_material_instance_texture_parameter_value(mi,parameter)
            if not mapped or mapped.get_path_name()!=tex.get_path_name():
                raise RuntimeError(f'{key} could not bind {parameter}')
    save(mi)
    return mi

records=[]
for entry in entries:
    name=entry['name']
    if name not in [f'SM_LS_Rock_0{i}A_Stone' for i in range(4)]:raise ValueError(name)
    key=entry.get('variant','')
    if key not in instances:instances[key]=instance(key)
    mi=instances[key]
    asset=load_source(root/'FBX'/(name+'.fbx'),out,True)
    if len(asset.get_editor_property("static_materials"))!=1:raise RuntimeError("Expected 1 slot "+name)
    asset.set_material(0,mi)
    ns=asset.get_editor_property("nanite_settings")
    ns.enabled=False
    asset.set_editor_property("nanite_settings",ns)
    settings=u.StaticMeshReductionOptions()
    levels=[]
    for ratio,screen in [(1.,1.),(.25,.42),(.067,.20),(.018,.07)]:
        level=u.StaticMeshReductionSettings()
        level.percent_triangles=ratio
        level.screen_size=screen
        levels.append(level)
    settings.reduction_settings=levels
    settings.auto_compute_lod_screen_size=False
    sm.set_lods(asset,settings)
    body=asset.get_editor_property('body_setup')
    convex=len(body.get_editor_property("agg_geom").get_editor_property("convex_elems"))
    lods=sm.get_lod_count(asset)
    box=asset.get_bounding_box()
    if convex<1 or (abc and convex!=entry['hulls']) or lods!=4 or abs(box.min.z+36.)>1.:
        raise RuntimeError(f"{name} import contract failed: UCX={convex} LOD={lods} root={box.min.z}")
    save(asset)
    rec=dict(path=asset.get_path_name(),material=mi.get_path_name(),slots=1,lods=lods,convex_col=convex,
        verts_lod0=sm.get_number_verts(asset,0),source_tris=entry['tris'],size_cm=list((box.max-box.min).to_tuple()),
        min_z_cm=box.min.z,max_z_cm=box.max.z)
    u.log("GRANITE saved "+str(rec))
    records.append(rec)
receipt=dict(meshes=records,master=m.get_path_name(),textures=maps)
if abc:receipt['instances']={k:v.get_path_name() for k,v in instances.items()}
else:receipt['instance']=instances[''].get_path_name()
report.write_text(json.dumps(receipt,indent=2),encoding='utf8')
u.log('GRANITE packages saved')
