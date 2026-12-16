"""UE 5.8 background asset import. Only write packages for this new item."""
import os
import json
from pathlib import Path
import unreal as u

src=Path(os.environ['ENGINEERING_SOURCE'])
batch=Path(os.environ['ENGINEERING_BATCH'])
mount='/Game/Items/EngineeringMaterials'
key='EngineeringMaterials'
tag='EngineeringMaterialsSource'
owner=key+'/'+src.name
E=u.EditorAssetLibrary
A=u.AssetToolsHelpers.get_asset_tools()
L=u.MaterialEditingLibrary
u.load_module("StaticMeshEditor")
S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
source=json.loads((src/'authoring.json').read_text(encoding='utf-8'))
saved=[]
tex_names={c:f'T_{key}_{c}' for c in ('BC','ORM','N')}
mat_name='M_'+key
mesh_name='SM_'+key

def path(name):
    return mount+'/'+name

def save(asset):
    E.set_metadata_tag(asset,tag,owner)
    if not E.save_loaded_asset(asset,only_if_is_dirty=False):
        raise RuntimeError('Cannot save '+asset.get_path_name())
    saved.append(asset.get_path_name())
    u.log('EngineeringMaterials saved '+saved[-1])

def ingest(name,filename,options=None):
    task=u.AssetImportTask()
    task.filename=str(filename)
    task.destination_path=mount
    task.destination_name=name
    task.automated=True
    task.replace_existing=E.does_asset_exist(path(name))
    task.save=False
    if options:
        task.options=options
    A.import_asset_tasks([task])
    asset=E.load_asset(path(name))
    if not asset:
        raise RuntimeError(f'Import failed {filename}')
    return asset

def textures():
    out={}
    for ch,name in tex_names.items():
        tex=ingest(name,src/'Textures'/(name+'.png'))
        compression={'BC':'TC_DEFAULT','ORM':'TC_MASKS','N':'TC_NORMALMAP'}[ch]
        tex.set_editor_property('compression_settings',getattr(u.TextureCompressionSettings,compression))
        tex.set_editor_property('srgb',ch=='BC')
        tex.set_editor_property('flip_green_channel',ch=='N')
        tex.set_editor_property('never_stream',False)
        tex.set_editor_property('max_texture_size',2048)
        tex.set_editor_property('compression_no_alpha',True)
        save(tex)
        out[ch]=tex
    return out

def uniform_pbr(tex):
    if E.does_asset_exist(path(mat_name)):
        mat=E.load_asset(path(mat_name))
        for node in list(L.get_material_expressions(mat)):
            L.delete_material_expression(mat,node)
    else:
        mat=A.create_asset(mat_name,mount,u.Material,u.MaterialFactoryNew())
    mat.set_editor_property('blend_mode',u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property('two_sided',False)
    mat.set_editor_property('used_with_instanced_static_meshes',True)
    for idx,(ch,sampler,channels) in enumerate((
        ('BC','COLOR',{'RGB':'BASE_COLOR'}),
        ('ORM','MASKS',{'R':'AMBIENT_OCCLUSION','G':'ROUGHNESS','B':'METALLIC'}),
        ('N','NORMAL',{'RGB':'NORMAL'})
    )):
        node=L.create_material_expression(mat,u.MaterialExpressionTextureSample,-400,idx*260-170)
        node.set_editor_property('texture',tex[ch])
        node.set_editor_property('sampler_type',getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+sampler))
        for channel,prop in channels.items():
            if not L.connect_material_property(node,channel,getattr(u.MaterialProperty,'MP_'+prop)):
                raise RuntimeError('Material connection failed '+prop)
    L.recompile_material(mat)
    save(mat)
    return mat

def static_mesh(mat):
    opts=u.FbxImportUI()
    opts.automated_import_should_detect_type=False
    opts.import_mesh=True
    opts.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal=False
    opts.import_animations=opts.import_materials=opts.import_textures=False
    sm=opts.static_mesh_import_data
    sm.combine_meshes=True
    sm.generate_lightmap_u_vs=False
    sm.auto_generate_collision=False
    sm.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    lods=source['lods']
    asset=ingest(mesh_name,src/lods[0]['fbx'],opts)
    for level,lod in enumerate(lods[1:],1):
        if S.import_lod(asset,level,str(src/lod['fbx']))!=level:
            raise RuntimeError('Could not import '+lod['fbx'])
    ns=asset.get_editor_property('nanite_settings').copy()
    ns.enabled=False
    asset.set_editor_property('nanite_settings',ns)
    for slot in range(len(asset.static_materials)):
        asset.set_material(slot,mat)
    S.remove_collisions(asset)
    shape=getattr(u,'ScriptCollisionShapeType',None) or u.ScriptingCollisionShapeType
    if S.add_simple_collisions(asset,shape.BOX)<0:
        raise RuntimeError('Could not set simple box collision')
    save(asset)

batch.mkdir(parents=True,exist_ok=True)
if not E.does_directory_exist(mount):
    E.make_directory(mount)
for name in [*tex_names.values(),mat_name,mesh_name]:
    if E.does_asset_exist(path(name)) and E.get_metadata_tag(E.load_asset(path(name)),tag)!=owner:
        raise RuntimeError('Existing package outside this batch '+path(name))
static_mesh(uniform_pbr(textures()))
receipt={'source_root':str(src),'source':source,'saved':saved,'collision':'Box','runtime_tested':False}
(batch/'import.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
u.log('EngineeringMaterials import completed '+str(batch/'import.json'))
