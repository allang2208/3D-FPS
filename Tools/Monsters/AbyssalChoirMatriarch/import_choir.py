"""Headless FBX import. CHOIR_SOURCE and CHOIR_BATCH are the production roots."""
from pathlib import Path
import os,json,unreal as u
src=Path(os.environ['CHOIR_SOURCE'])
batch=Path(os.environ['CHOIR_BATCH'])
base='/Game/Monsters/MineZombies/AbyssalChoirMatriarch'
ed=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
lib=u.MaterialEditingLibrary
saved=[]
def save(a):
    if not a or not ed.save_loaded_asset(a,False):raise RuntimeError('Could not save '+str(a))
    saved.append(a.get_path_name())
    (batch/'import.json').write_text(json.dumps({'saved':saved,'runtime_tested':False},indent=2),encoding='utf8')
def take(path,folder,name,cls,opts=None):
    dest=base+'/'+folder
    ed.make_directory(dest)
    obj=dest+'/'+name
    if ed.does_asset_exist(obj):return u.load_asset(obj)
    task=u.AssetImportTask()
    task.filename=str(path)
    task.destination_name=name
    task.destination_path=dest
    task.automated=True
    task.save=False
    task.replace_existing=False
    if opts:task.options=opts
    tools.import_asset_tasks([task])
    a=u.load_asset(obj)
    if not isinstance(a,cls):raise RuntimeError('Import failed '+obj+' '+str(task.imported_object_paths))
    return a
def make_material():
    folder=base+'/Materials'
    ed.make_directory(folder)
    name='M_Choir_Matriarch'
    obj=folder+'/'+name
    mat=u.load_asset(obj) if ed.does_asset_exist(obj) else tools.create_asset(name,folder,u.Material,u.MaterialFactoryNew())
    lib.delete_all_material_expressions(mat)
    mat.set_editor_property('two_sided',True)
    lib.set_material_usage(mat,u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    nodes={}
    for i,s in enumerate(['BC','N','MR']):
        n='T_Choir_'+s
        tex=take(src/'Textures'/(n+'.png'),'Textures',n,u.Texture2D)
        tex.set_editor_property('srgb',s=='BC')
        tex.set_editor_property('never_stream',False)
        tex.set_editor_property('max_texture_size',4096)
        if s=='N':
            tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_NORMALMAP)
            tex.set_editor_property('flip_green_channel',True)
        elif s=='MR':tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_MASKS)
        save(tex)
        node=lib.create_material_expression(mat,u.MaterialExpressionTextureSample,-900,i*285-300)
        node.set_editor_property('texture',tex)
        node.set_editor_property('sampler_type',getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+['COLOR','NORMAL','MASKS'][i]))
        nodes[s]=node
    def prop(a,output,p):
        if not lib.connect_material_property(a,output,getattr(u.MaterialProperty,'MP_'+p)):raise RuntimeError(p)
    prop(nodes['BC'],'RGB','BASE_COLOR')
    prop(nodes['N'],'RGB','NORMAL')
    prop(nodes['MR'],'G','ROUGHNESS')
    prop(nodes['MR'],'B','METALLIC')
    # Isolate only sapphire facets, keeping the ears, muzzle and membrane unlit by the crystal emission.
    glow=lib.create_material_expression(mat,u.MaterialExpressionCustom,-430,-180)
    glow.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3)
    glow.set_editor_property('description','Blue ore inclusions')
    pin=u.CustomInput()
    pin.set_editor_property('input_name','Albedo')
    glow.set_editor_property('inputs',[pin])
    glow.set_editor_property('code','return Albedo * (0.72 * smoothstep(0.04,0.28,Albedo.b - max(Albedo.r,Albedo.g)));')
    if not lib.connect_material_expressions(nodes['BC'],'RGB',glow,'Albedo'):raise RuntimeError('ore mask')
    prop(glow,'','EMISSIVE_COLOR')
    lib.recompile_material(mat)
    save(mat)
    return mat
def fbx(skel=None):
    a=u.FbxImportUI()
    a.automated_import_should_detect_type=False
    a.mesh_type_to_import=u.FBXImportType.FBXIT_ANIMATION if skel else u.FBXImportType.FBXIT_SKELETAL_MESH
    a.import_as_skeletal=not bool(skel)
    a.import_mesh=not bool(skel)
    a.import_materials=False
    a.import_textures=False
    a.import_animations=bool(skel)
    a.create_physics_asset=not bool(skel)
    if skel:
        a.skeleton=skel
        d=a.anim_sequence_import_data
        d.set_editor_property('animation_length',u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
        d.set_editor_property('import_meshes_in_bone_hierarchy',False)
        d.set_editor_property('use_default_sample_rate',False)
        d.set_editor_property('custom_sample_rate',60)
    else:
        d=a.skeletal_mesh_import_data
        d.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        d.set_editor_property('use_t0_as_ref_pose',False)
    d.convert_scene=True
    d.convert_scene_unit=False
    d.import_uniform_scale=1.
    return a
material=make_material()
name='SK_AbyssalChoirMatriarch'
sk=take(src/'FBX'/(name+'_LOD0.fbx'),'Meshes',name,u.SkeletalMesh,fbx())
skel=sk.get_editor_property('skeleton')
phys=sk.get_editor_property('physics_asset')
if not phys or not skel: raise RuntimeError('Skeleton or PhysicsAsset missing')
save(skel)
save(phys)
save(sk)
lod=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
for i in (1,2):
    if lod.get_lod_count(sk)<=i:
        if lod.import_lod(sk,i,str(src/'FBX'/(name+'_LOD'+str(i)+'.fbx')))<0:raise RuntimeError('LOD '+str(i))
slots=list(sk.get_editor_property('materials'))
for slot in slots:slot.set_editor_property('material_interface',material)
sk.set_editor_property('materials',slots)
save(sk)
for tag in json.loads((batch/'author.json').read_text(encoding='utf8'))['frames']:
    # The current attacks and fall have their own production importers.
    if tag in ('Bite','Rake','Death'):
        continue
    n='A_Choir_'+tag
    seq=take(src/'FBX'/(n+'.fbx'),'Animations',n,u.AnimSequence,fbx(skel))
    seq.set_editor_property('enable_root_motion',False)
    seq.set_editor_property('force_root_lock',True)
    save(seq)
    print('CHOIR_CLIP',tag,flush=True)
save(skel)
body=base+'/Corpse/SK_Choir_SoftCorpse'
ed.make_directory(base+'/Corpse')
corpse=u.load_asset(body) if ed.does_asset_exist(body) else ed.duplicate_asset(sk.get_path_name(),body)
out=src/'Corpse'
if not ed.does_asset_exist(base+'/Corpse/DA_Choir_SoftCorpse'):
    if not u.M14SoftBodyData.export_surface(corpse,str(out/'surface.bin'),[]):raise RuntimeError('surface export')
    save(corpse)
print('CHOIR_IMPORTED',len(saved),flush=True)
