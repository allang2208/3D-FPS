"""Legacy FBX importer for UE 5.8. Only writes the dedicated BriarHood packages."""
from pathlib import Path
import os,json
import unreal as u
src=Path(os.environ['BRIAR_SRC'])
prod=Path(os.environ['BRIAR_BATCH'])
path='/Game/Monsters/BriarHood'
lib=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
mel=u.MaterialEditingLibrary
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
report={'root':path,'saved':[],'clips':{},'slots':[],'runtime_tested':False}
def save(a):
    if not a or not a.get_path_name().startswith(path+'/') or not lib.save_loaded_asset(a,False):
        raise RuntimeError('Save failed: '+str(a))
    report['saved'].append(a.get_path_name())
    print('BRIAR SAVED',a.get_path_name(),flush=True)
def asset(file,folder,options=None):
    if not file.exists():raise FileNotFoundError(file)
    dest=path+('/'+folder if folder else '')
    name=file.stem
    task=u.AssetImportTask()
    task.filename=str(file);task.destination_path=dest;task.destination_name=name
    task.automated=True;task.save=False;task.replace_existing=True;task.replace_existing_settings=True
    if options:task.options=options
    tools.import_asset_tasks([task])
    print('BRIAR imported',name,list(task.imported_object_paths),flush=True)
    if not task.imported_object_paths:raise RuntimeError('Empty import '+name)
    obj=u.load_asset(dest+'/'+name)
    if not obj:raise RuntimeError('Missing asset '+name)
    return obj
def material(part):
    name='M_BriarHood_'+part
    mat=lib.load_asset(path+'/Materials/'+name) if lib.does_asset_exist(path+'/Materials/'+name) else tools.create_asset(name,path+'/Materials',u.Material,u.MaterialFactoryNew())
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property('used_with_skeletal_mesh',True)
    mat.set_editor_property('two_sided',True)
    for i,(suffix,mode,samp) in enumerate((('BC','TC_DEFAULT','COLOR'),('N','TC_NORMALMAP','NORMAL'),('MR','TC_MASKS','MASKS'))):
        tex=asset(src/'Game_R5/Textures'/('T_'+part+'_'+suffix+'.png'),'Textures')
        tex.set_editor_property('compression_settings',getattr(u.TextureCompressionSettings,mode))
        tex.set_editor_property('srgb',suffix=='BC')
        tex.set_editor_property('never_stream',False)
        if suffix=='N':tex.set_editor_property('flip_green_channel',True)
        save(tex)
        node=mel.create_material_expression(mat,u.MaterialExpressionTextureSample,-570,-310+i*290)
        node.texture=tex;node.sampler_type=getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+samp)
        sockets={'BC':[('RGB','BASE_COLOR')],'N':[('RGB','NORMAL')],'MR':[('G','ROUGHNESS'),('B','METALLIC')]}
        for channel,param in sockets[suffix]:
            mel.connect_material_property(node,channel,getattr(u.MaterialProperty,'MP_'+param))
    mel.recompile_material(mat);save(mat)
    return mat
def options(mesh):
    o=u.FbxImportUI();o.automated_import_should_detect_type=False
    o.mesh_type_to_import=u.FBXImportType.FBXIT_SKELETAL_MESH if mesh else u.FBXImportType.FBXIT_ANIMATION
    o.import_mesh=mesh;o.import_as_skeletal=mesh;o.import_animations=not mesh
    o.import_textures=False;o.import_materials=False
    o.create_physics_asset=mesh
    cfg=o.skeletal_mesh_import_data if mesh else o.anim_sequence_import_data
    for k,v in dict(convert_scene=True,convert_scene_unit=True,import_uniform_scale=1.).items():cfg.set_editor_property(k,v)
    if mesh:
        cfg.set_editor_property('normal_import_method',u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
        cfg.set_editor_property('use_t0_as_ref_pose',False)
    else:
        cfg.set_editor_property('animation_length',u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
        cfg.set_editor_property('use_default_sample_rate',False)
        cfg.set_editor_property('custom_sample_rate',60)
        cfg.set_editor_property('remove_redundant_keys',False)
        cfg.set_editor_property('import_bone_tracks',True)
    return o
for folder in ('','/Textures','/Materials','/Audio','/Animations'):
    lib.make_directory(path+folder)
if os.environ.get('BRIAR_PHYSICS')=='1':
    sk=lib.load_asset(path+'/SK_BriarHood')
    if not u.BriarHoodMonster.prepare_briar_physics(sk):raise RuntimeError('Unable to build anatomical bodies')
    save(sk.get_editor_property('physics_asset'));save(sk)
    (prod/'physics.json').write_text(json.dumps(report,indent=2),encoding='utf8')
else:
    mats={part:material(part) for part in ('BriarHood','Shears')}
    fbx=src/'R6/Export'
    sk=asset(fbx/'SK_BriarHood.fbx','',options(True))
    u.SystemLibrary.execute_console_command(None,'Editor.AsyncAssetCompilationFinishAll')
    slots=u.Array(u.SkeletalMaterial)
    for sl in sk.get_editor_property('materials'):
        imported=str(sl.get_editor_property('imported_material_slot_name'))
        current=str(sl.material_slot_name)
        part=next((p for p in mats if ('M_'+p) in imported or ('M_'+p) in current),None)
        print('BRIAR SLOT',imported,current,part,flush=True)
        if not part:raise RuntimeError('Unrecognized cloth/shears slot '+current)
        sl.set_editor_property('material_interface',mats[part]);slots.append(sl)
        report['slots'].append([imported,mats[part].get_path_name()])
    if len(slots)!=2:raise RuntimeError('Need the body and shears from the same FBX')
    sk.set_editor_property('materials',slots)
    skeleton=sk.get_editor_property('skeleton')
    pa=sk.get_editor_property('physics_asset')
    if pa:save(pa)
    save(skeleton);save(sk)
    for name in ('Idle','Walk','Run','Hit','Stun','Knockdown','GetUp','Death','AttackClip','AttackRush','AttackFlurry'):
        o=options(False);o.skeleton=skeleton
        clip=asset(fbx/('A_BriarHood_'+name+'.fbx'),'Animations',o)
        # Server movement consumes the authored rush curve, never translate the visual root twice.
        clip.set_editor_property('enable_root_motion',False)
        clip.set_editor_property('force_root_lock',True)
        try:clip.set_preview_mesh(sk)
        except AttributeError:pass
        save(clip)
        report['clips'][name]=clip.get_play_length()
    for file in sorted((src/'Game_R5/Masters').glob('S_BriarHood_*.wav')):
        wave=asset(file,'Audio')
        wave.set_editor_property('looping',False)
        wave.set_editor_property('compression_quality',87)
        save(wave)
    (prod/'import.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print('BRIAR FINISHED',flush=True)
