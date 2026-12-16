"""Create a separate item mesh and dye set. Never touch decorative scene assets."""
import os, json
from pathlib import Path
import unreal as u

headless=os.environ.get('FPS_BANDS_HEADLESS')=='1'
if not headless and u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world():
    raise RuntimeError('Active PIE: no packages written')
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
recipe=project/'Tools/Items/ScrollBands'
art=Path(os.environ.get('FPS_BANDS_ART_ROOT','F:/FPSGAMEData/ArtProduction'))
version='20261212-Woven'
source=art/'SourceAssets/Items/MagicScroll'/version
variants=json.loads((recipe/'bands.json').read_text(encoding='utf-8'))
geometry=json.loads((source/'geometry.json').read_text(encoding='utf-8'))
batch=art/'MagicScroll'/version
roll='/Game/Items/MagicScroll'
new=roll+'/Woven'
slot=new+'/SM_WovenScroll'
instances={n:new+'/MI_'+n for n in variants}
textures={n:new+'/T_WovenScroll_'+n for n in ('BC','N','ORM')}
parent=new+'/M_WovenScroll'
owner='FPSScrollBandBatch'
E=u.EditorAssetLibrary
A=u.AssetToolsHelpers.get_asset_tools()
L=u.MaterialEditingLibrary
u.load_module('StaticMeshEditor')
S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
outputs=[]
batch.mkdir(parents=True,exist_ok=True)
dirty={p.get_name() for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
for path in [slot,*instances.values(),*textures.values(),parent]:
    if path in dirty or (E.does_asset_exist(path) and E.get_metadata_tag(E.load_asset(path),owner)!=version):
        raise RuntimeError('Another author owns '+path)

def save(obj):
    E.set_metadata_tag(obj,owner,version)
    if not E.save_loaded_asset(obj,False):
        raise RuntimeError('Save failed for '+obj.get_path_name())
    outputs.append(obj.get_path_name())
    u.log('SCROLL_BAND_SAVED '+outputs[-1])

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
    result={}
    for ch,path in textures.items():
        tex=ingest(path,source/'Textures'/(path.rsplit('/',1)[1]+'.png'))
        comp={'BC':'TC_DEFAULT','ORM':'TC_MASKS','N':'TC_NORMALMAP'}[ch]
        tex.set_editor_property('compression_settings',getattr(u.TextureCompressionSettings,comp))
        tex.set_editor_property('compression_no_alpha',ch=='N')
        tex.set_editor_property('srgb',ch=='BC')
        tex.set_editor_property('flip_green_channel',ch=='N')
        tex.set_editor_property('never_stream',False)
        tex.set_editor_property('max_texture_size',2048)
        save(tex)
        result[ch]=tex
    return result

def make_parent(maps):
    mat=E.load_asset(parent) if E.does_asset_exist(parent) else A.create_asset(
        'M_WovenScroll',new,u.Material,u.MaterialFactoryNew())
    for expression in list(L.get_material_expressions(mat)):
        L.delete_material_expression(mat,expression)
    mat.set_editor_property('blend_mode',u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property('two_sided',False)
    mat.set_editor_property('used_with_instanced_static_meshes',True)
    def node(kind,x,y,**kw):
        expr=L.create_material_expression(mat,getattr(u,'MaterialExpression'+kind),x,y)
        for k,v in kw.items():
            expr.set_editor_property(k,v)
        return expr
    def bind(from_node,dest,pin):
        src,output=from_node if isinstance(from_node,tuple) else (from_node,'')
        if not L.connect_material_expressions(src,output,dest,pin):
            raise RuntimeError('Cannot connect '+output+' to '+pin)
    def prop(src,output,pin):
        if not L.connect_material_property(src,output,getattr(u.MaterialProperty,'MP_'+pin)):
            raise RuntimeError('Cannot bind '+pin)
    def op(kind,a,b,x,y,mask=None):
        n=node(kind,x,y)
        bind(a,n,'A')
        bind(b,n,'B')
        if mask is not None:
            bind(mask,n,'Alpha')
        return n
    def sample(ch,kind,x,y):
        return node('TextureSample',x,y,texture=maps[ch],sampler_type=getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+kind))
    base=sample('BC','COLOR',-1670,-580)
    orm=sample('ORM','MASKS',-1670,40)
    norm=sample('N','NORMAL',-460,250)
    # Unspecified materials fall back to the blue enchantment colour.
    dye=node('VectorParameter',-1250,-765,parameter_name='CordColor',default_value=u.LinearColor(*variants["EnchantBlue"]["color"],1))
    ink=node('Constant3Vector',-1140,-75,constant=u.LinearColor(.115,.087,.059,1))
    enabled=node('ScalarParameter',-1320,210,parameter_name='Drawing',default_value=0.)
    cord=op('Multiply',(base,'RGB'),dye,-965,-654)
    tinted=op('LinearInterpolate',(base,'RGB'),cord,-745,-470,(base,'A'))
    marking=op('Multiply',enabled,(orm,'A'),-912,111)
    engraved=op('Multiply',tinted,ink,-514,-185)
    complete=op('LinearInterpolate',tinted,engraved,-275,-438,marking)
    prop(complete,'','BASE_COLOR')
    prop(orm,'R','AMBIENT_OCCLUSION')
    prop(orm,'G','ROUGHNESS')
    prop(orm,'B','METALLIC')
    prop(norm,'RGB','NORMAL')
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
    mesh.set_material(0,mat)
    S.remove_collisions(mesh)
    shape=getattr(u,'ScriptCollisionShapeType',None) or u.ScriptingCollisionShapeType
    if S.add_simple_collisions(mesh,shape.NDOP10_Z)<0:
        S.add_simple_collisions(mesh,shape.BOX)
    save(mesh)
    return mesh

if not E.does_directory_exist(new):
    E.make_directory(new)
if headless:
    u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
master=make_parent(load_maps())
for name,path in instances.items():
    mi=E.load_asset(path) if E.does_asset_exist(path) else A.create_asset(
        'MI_'+name,new,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
    data=variants[name]
    L.set_material_instance_parent(mi,master)
    L.set_material_instance_vector_parameter_value(mi,'CordColor',u.LinearColor(*data['color'],1))
    L.set_material_instance_scalar_parameter_value(mi,'Drawing',float(data['ink']))
    L.update_material_instance(mi)
    save(mi)
mesh=create_item_mesh(E.load_asset(instances['EnchantBlue']))
receipt=dict(source=str(source),mesh=geometry,saved=outputs,world_height_cm=24,runtime_tested=False)
(batch/'import.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
u.log('SCROLL_BANDS_COMPLETE '+str(batch/'import.json'))
