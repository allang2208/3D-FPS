"""UE Python commandlet. SL12_SOURCE is the FBX folder. SL12_BATCH holds the receipt."""
from pathlib import Path
import json, os, shutil
import unreal as u

src=Path(os.environ['SL12_SOURCE'])
batch=Path(os.environ['SL12_BATCH'])
dest='/Game/WorldGeneration/TemperateHills/HighVillageDefense/Searchlight12'
assets=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
ed=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
lib=u.MaterialEditingLibrary
assets.make_directory(dest)
receipt={'saved':[],'meshes':{}}
def save(obj):
    if not obj:raise RuntimeError('Missing SL12 asset')
    assets.set_metadata_tag(obj,'AuthoringSource','Searchlight12_Defense')
    if not assets.save_loaded_asset(obj,False):raise RuntimeError('Save failed '+obj.get_name())
    receipt['saved'].append(obj.get_path_name())
    u.log('SL12_SAVED '+obj.get_path_name())
def owned(name):
    path=dest+'/'+name
    if not assets.does_asset_exist(path):return None
    asset=assets.load_asset(path)
    if str(assets.get_metadata_tag(asset,'AuthoringSource'))!='Searchlight12_Defense':
        raise RuntimeError('Unowned asset '+path)
    return asset
def material(label,base,metal,rough,glow=None,opacity=None):
    name='M_SL12_'+label
    mat=owned(name) or tools.create_asset(name,dest,u.Material,u.MaterialFactoryNew())
    lib.delete_all_material_expressions(mat)
    if opacity is not None:
        mat.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
        mat.set_editor_property('translucency_lighting_mode',u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    def node(value,prop,y):
        if isinstance(value,tuple):
            x=lib.create_material_expression(mat,u.MaterialExpressionConstant3Vector,-400,y)
            x.set_editor_property('constant',u.LinearColor(*value,1.0))
        else:
            x=lib.create_material_expression(mat,u.MaterialExpressionConstant,-400,y)
            x.set_editor_property('r',float(value))
        if not lib.connect_material_property(x,'',prop):raise RuntimeError(name+' property '+str(prop))
    node(base,u.MaterialProperty.MP_BASE_COLOR,-320)
    node(metal,u.MaterialProperty.MP_METALLIC,-110)
    node(rough,u.MaterialProperty.MP_ROUGHNESS,40)
    if glow:node(glow,u.MaterialProperty.MP_EMISSIVE_COLOR,190)
    if opacity is not None:node(opacity,u.MaterialProperty.MP_OPACITY,360)
    lib.recompile_material(mat)
    save(mat)
    return mat
mats={
    'Black':material('Black',(.022,.024,.027),.28,.52),
    'Graphite':material('Graphite',(.057,.063,.069),.61,.36),
    'Steel':material('Steel',(.36,.38,.41),.87,.27),
    'Mirror':material('Mirror',(.78,.8,.82),.83,.18,(.16,.162,.158)),
    'Emitter':material('Emitter',(.73,.66,.31),.1,.33,(5.2,4.99,4.2)),
    'Cover':material('Cover',(.21,.31,.4),.12,.12,opacity=.048)}
# Centimetres relative to the plate, rotating stand or tilt bearing respectively.
boxes={
 'Base':[(0,0,4.1,28.8,28.8,8.2)],
 'Yoke':[(0,0,10,13,23,4),(0,-16.8,27,10.5,3.6,27),(0,16.8,27,10.5,3.6,27),
         (0,-13,13,10.5,7,8),(0,13,13,10.5,7,8)],
 'Head':[(0,0,.4,38.9,36,22),(0,0,14.3,35,25,6.8),(0,0,-13.6,35,25,6.8),
         (-11,0,20,4.4,28,3.5),(1.9,0,24,15.7,3.6,6.6)]}
boxes['Preview']=boxes['Base']+boxes['Yoke']+[(x,y,z+36.4,a,b,c) for x,y,z,a,b,c in boxes['Head']]
for name,info in json.loads((src/'defense_parts.json').read_text(encoding='utf8')).items():
    role=name.split('_')[-1]
    owned(name)
    opts=u.FbxImportUI()
    opts.automated_import_should_detect_type=False
    opts.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal=False
    opts.import_mesh=True
    opts.import_materials=False
    opts.import_textures=False
    data=opts.static_mesh_import_data
    data.combine_meshes=True
    data.convert_scene=False
    data.convert_scene_unit=False
    data.auto_generate_collision=False
    data.generate_lightmap_u_vs=False
    data.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task=u.AssetImportTask()
    task.filename=str(src/(name+'.fbx'))
    task.destination_name=name
    task.destination_path=dest
    task.options=opts
    task.factory=u.FbxFactory()
    task.automated=True
    task.replace_existing=True
    task.save=False
    tools.import_asset_tasks([task])
    if not task.imported_object_paths:raise RuntimeError('Import failed '+name)
    mesh=assets.load_asset(dest+'/'+name)
    for i,slot in enumerate(mesh.static_materials):
        key=str(slot.material_slot_name).removeprefix('SL12_')
        mesh.set_material(i,mats[key])
    settings=mesh.get_editor_property('nanite_settings')
    settings.set_editor_property('enabled',False)
    mesh.set_editor_property('nanite_settings',settings)
    levels=u.StaticMeshReductionOptions()
    rules=[]
    for fraction,size in [(1.,1.),(.29,.42),(.075,.18),(.016,.067)]:
        entry=u.StaticMeshReductionSettings()
        entry.percent_triangles=fraction
        entry.screen_size=size
        rules.append(entry)
    levels.reduction_settings=rules
    levels.auto_compute_lod_screen_size=False
    if ed.set_lods(mesh,levels)<1:raise RuntimeError('LOD build failed '+name)
    body=mesh.get_editor_property('body_setup')
    agg=body.get_editor_property('agg_geom')
    elements=[]
    for x,y,z,sx,sy,sz in boxes[role]:
        elem=u.KBoxElem()
        elem.set_editor_property('center',u.Vector(x,y,z))
        for axis,value in zip('xyz',(sx,sy,sz)):elem.set_editor_property(axis,value)
        elements.append(elem)
    agg.set_editor_property('box_elems',elements)
    body.set_editor_property('agg_geom',agg)
    body.set_editor_property('collision_trace_flag',u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    mesh.set_editor_property('body_setup',body)
    shapes=u.GeometryScript_Collision.get_simple_collision_from_static_mesh(mesh)
    u.GeometryScript_Collision.set_simple_collision_of_static_mesh(shapes,mesh,u.GeometryScriptSetSimpleCollisionOptions())
    save(mesh)
    receipt['meshes'][name]=dict(info,boxes=boxes[role])
card=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()))/'ColdSteelUI/SiegeWorkshop/Searchlight12.jpg'
shutil.copyfile(src/card.name,card)
receipt['card']=str(card)
(batch/'imported.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
u.log('SL12_IMPORT_DONE')
