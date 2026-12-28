"""Independent UE 5.8 import for the closed design folio and illustrated plate."""
import os,json
from pathlib import Path
import unreal as u

headless=os.environ.get('FPS_FOLIO_HEADLESS')=='1'
if not headless and u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world():
    raise RuntimeError('Active PIE: no packages written')
art=Path(os.environ.get('FPS_FOLIO_ART_ROOT','F:/FPSGAMEData/ArtProduction'))
afternoon=globals().get('edition')=='AfternoonNotebook'
volume='AfternoonNotebook' if afternoon else 'EquipmentBlueprint'
version='20261226-R1' if afternoon else '20261212-V1'
source=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/'SourceAssets'/volume/version if afternoon else art/'SourceAssets/Items/EquipmentBlueprint'/version
geometry=json.loads((source/'geometry.json').read_text(encoding='utf8'))
batch=art/volume/version
new='/Game/Items/'+volume
slot=new+'/SM_'+volume
materials={n:new+'/M_EquipmentDraft_'+n for n in ('Plate','Binding')}
textures={n:new+'/T_EquipmentDraft_'+n for n in ('BC','N','ORM','Cover')}
owner='FPS'+volume+'Batch'
E=u.EditorAssetLibrary
A=u.AssetToolsHelpers.get_asset_tools()
L=u.MaterialEditingLibrary
u.load_module('StaticMeshEditor')
S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
outputs=[]
batch.mkdir(parents=True,exist_ok=True)
dirty={p.get_name() for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
for path in [slot,*materials.values(),*textures.values()]:
    if path in dirty or (E.does_asset_exist(path) and E.get_metadata_tag(E.load_asset(path),owner)!=version):
        raise RuntimeError('Another author owns '+path)

def save(obj):
    E.set_metadata_tag(obj,owner,version)
    if not E.save_loaded_asset(obj,False):
        raise RuntimeError('Save failed for '+obj.get_path_name())
    outputs.append(obj.get_path_name())
    u.log('FOLIO_SAVED '+outputs[-1])

def ingest(path,filename,opts=None):
    task=u.AssetImportTask()
    task.filename=str(filename)
    task.destination_path,task.destination_name=path.rsplit('/',1)
    task.automated=True
    task.save=False
    task.replace_existing=E.does_asset_exist(path)
    task.replace_existing_settings=True
    if opts is not None:
        task.factory=u.FbxFactory()
        task.options=opts
    A.import_asset_tasks([task])
    if not task.imported_object_paths:
        raise RuntimeError('Importer returned no object for '+str(filename))
    obj=E.load_asset(path)
    if not obj:
        raise RuntimeError('Missing import target '+path)
    return obj


def load_maps():
    out={}
    for ch,path in textures.items():
        source_file=source/'Artwork/Cover.png' if ch=='Cover' else source/'Textures'/(path.rsplit('/',1)[1]+'.png')
        tex=ingest(path,source_file)
        comp={'BC':'TC_DEFAULT','Cover':'TC_DEFAULT','N':'TC_NORMALMAP','ORM':'TC_MASKS'}[ch]
        tex.set_editor_property('compression_settings',getattr(u.TextureCompressionSettings,comp))
        tex.set_editor_property('compression_no_alpha',True)
        tex.set_editor_property('srgb',ch in ('BC','Cover'))
        tex.set_editor_property('flip_green_channel',ch=='N')
        if ch=='Cover':
            tex.set_editor_property('power_of_two_mode',u.TexturePowerOfTwoSetting.STRETCH_TO_POWER_OF_TWO)
        tex.set_editor_property('never_stream',False)
        tex.set_editor_property('max_texture_size',2048)
        save(tex)
        out[ch]=tex
    return out

def make_mat(name,maps):
    path=materials[name]
    mat=E.load_asset(path) if E.does_asset_exist(path) else A.create_asset(
        path.rsplit('/',1)[1],new,u.Material,u.MaterialFactoryNew())
    for expression in list(L.get_material_expressions(mat)):
        L.delete_material_expression(mat,expression)
    mat.set_editor_property('blend_mode',u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property('two_sided',False)
    mat.set_editor_property('used_with_instanced_static_meshes',True)
    def generic(k,xx,yy,**properties):
        n=L.create_material_expression(mat,getattr(u,'MaterialExpression'+k),xx,yy)
        for attr,val in properties.items():
            n.set_editor_property(attr,val)
        return n
    def sample(k,kind,y):
        return generic('TextureSample',-454,y,texture=maps[k],sampler_type=getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+kind))
    def prop(n,channel,p):
        if not L.connect_material_property(n,channel,getattr(u.MaterialProperty,'MP_'+p)):
            raise RuntimeError('Cannot bind '+p)
    plate=name=='Plate'
    prop(sample('Cover' if plate else 'BC','COLOR',-300),'RGB','BASE_COLOR')
    prop(generic('Constant',-198,-72,r=.205 if plate else .33),'','SPECULAR')
    normal=sample('N','NORMAL',241)
    if plate:
        prop(generic('Constant',-249,63,r=.60),'','ROUGHNESS')
        coord=generic('TextureCoordinate',-741,264,u_tiling=.33,v_tiling=.46)
        if not L.connect_material_expressions(coord,'',normal,'UVs'):
            raise RuntimeError('Cannot bind plate paper UVs')
    else:
        orm=sample('ORM','MASKS',-26)
        for ch,p in [('R','AMBIENT_OCCLUSION'),('G','ROUGHNESS'),('B','METALLIC')]:
            prop(orm,ch,p)
    prop(normal,'RGB','NORMAL')
    L.recompile_material(mat)
    save(mat)
    return mat

def create_item_mesh(mat):
    opts=u.FbxImportUI()
    opts.automated_import_should_detect_type=False
    opts.import_mesh=True
    opts.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal=False
    opts.import_animations=False
    opts.import_materials=False
    opts.import_textures=False
    data=opts.static_mesh_import_data
    data.combine_meshes=True
    data.auto_generate_collision=False
    data.generate_lightmap_u_vs=False
    data.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    lods=geometry['lods']
    mesh=ingest(slot,source/lods[0]['file'],opts)
    for idx,level in enumerate(lods[1:],1):
        if S.import_lod(mesh,idx,str(source/level['file']))!=idx:
            raise RuntimeError('Import failed for '+level['file'])
    ns=mesh.get_editor_property('nanite_settings').copy()
    ns.enabled=False
    mesh.set_editor_property('nanite_settings',ns)
    for index,section in enumerate(mesh.static_materials):
        label=str(section.get_editor_property('material_slot_name')).lower()
        mesh.set_material(index,mat['Plate' if 'plate' in label else 'Binding'])
    S.remove_collisions(mesh)
    shape=getattr(u,'ScriptCollisionShapeType',None) or u.ScriptingCollisionShapeType
    if S.add_simple_collisions(mesh,shape.BOX)<0:
        raise RuntimeError('Simple book collision unavailable')
    save(mesh)
    return mesh

if not E.does_directory_exist(new):
    E.make_directory(new)
if headless:
    u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')

maps=load_maps()
create_item_mesh({k:make_mat(k,maps) for k in materials})
receipt=batch/('host.json' if os.environ.get('FPS_FOLIO_STAGE')=='1' else 'import.json')
receipt.write_text(json.dumps(dict(geometry=geometry,packages=outputs,tested=False),indent=2),encoding='utf8')
u.log('FOLIO_COMPLETE '+str(receipt))
