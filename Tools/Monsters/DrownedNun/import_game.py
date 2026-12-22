"""Legacy FBX importer for UE 5.8. Only writes the dedicated DrownedNun packages."""
from pathlib import Path
import os,json
import unreal as u
src=Path(os.environ['DN_SRC'])
prod=Path(os.environ['DN_BATCH'])
path='/Game/Monsters/DrownedNun'
lib=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
mel=u.MaterialEditingLibrary
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
report={'root':path,'saved':[],'clips':{},'slots':[],'runtime_tested':False}
def save(a):
    if not a or not a.get_path_name().startswith(path+'/') or not lib.save_loaded_asset(a,False):
        raise RuntimeError('Save failed: '+str(a))
    report['saved'].append(a.get_path_name())
    print('DN SAVED',a.get_path_name(),flush=True)
def asset(file,folder,options=None):
    if not file.exists():raise FileNotFoundError(file)
    dest=path+('/'+folder if folder else '')
    name=file.stem
    task=u.AssetImportTask()
    task.filename=str(file);task.destination_path=dest;task.destination_name=name
    task.automated=True;task.save=False;task.replace_existing=True;task.replace_existing_settings=True
    if options:task.options=options
    tools.import_asset_tasks([task])
    print('DN imported',name,list(task.imported_object_paths),flush=True)
    if not task.imported_object_paths:raise RuntimeError('Empty import '+name)
    obj=u.load_asset(dest+'/'+name)
    if not obj:raise RuntimeError('Missing asset '+name)
    return obj
def material(part):
    name='M_DN_'+part
    mat=lib.load_asset(path+'/Materials/'+name) if lib.does_asset_exist(path+'/Materials/'+name) else tools.create_asset(name,path+'/Materials',u.Material,u.MaterialFactoryNew())
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property('used_with_skeletal_mesh',True)
    mat.set_editor_property('two_sided',True)
    if part in ('Habit','Fall','Mantle'):mat.set_editor_property('used_with_clothing',True)
    for i,(suffix,mode,samp) in enumerate((('BC','TC_DEFAULT','COLOR'),('N','TC_NORMALMAP','NORMAL'),('ORM','TC_MASKS','MASKS'))):
        tex=asset(src/'Textures'/('T_DN_'+part+'_'+suffix+'.png'),'Textures')
        tex.set_editor_property('compression_settings',getattr(u.TextureCompressionSettings,mode))
        tex.set_editor_property('srgb',suffix=='BC')
        tex.set_editor_property('never_stream',False)
        if suffix=='N':tex.set_editor_property('flip_green_channel',False)
        save(tex)
        node=mel.create_material_expression(mat,u.MaterialExpressionTextureSample,-570,-310+i*290)
        node.texture=tex;node.sampler_type=getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+samp)
        sockets={'BC':[('RGB','BASE_COLOR')],'N':[('RGB','NORMAL')],'ORM':[('R','AMBIENT_OCCLUSION'),('G','ROUGHNESS'),('B','METALLIC')]}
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

def water(name,tint,metal,glow,fx=False):
    path0=path+'/Materials'
    mat=lib.load_asset(path0+'/'+name) if lib.does_asset_exist(path0+'/'+name) else tools.create_asset(name,path0,u.Material,u.MaterialFactoryNew())
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property('two_sided',True)
    mat.set_editor_property('used_with_skeletal_mesh',True)
    if fx:
        mat.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
        mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
        v=mel.create_material_expression(mat,u.MaterialExpressionVertexColor,-560,0)
        mel.connect_material_property(v,'',u.MaterialProperty.MP_EMISSIVE_COLOR)
        mel.connect_material_property(v,'A',u.MaterialProperty.MP_OPACITY)
    else:
        for j,(key,val) in enumerate([('BASE_COLOR',tint),('METALLIC',metal),('ROUGHNESS',.154),('EMISSIVE_COLOR',glow)]):
            if type(val)==tuple:
                n=mel.create_material_expression(mat,u.MaterialExpressionConstant3Vector,-440,j*165)
                n.set_editor_property('constant',u.LinearColor(*val,1.))
            else:
                n=mel.create_material_expression(mat,u.MaterialExpressionConstant,-440,j*165)
                n.set_editor_property('r',val)
            mel.connect_material_property(n,'',getattr(u.MaterialProperty,'MP_'+key))
    mel.recompile_material(mat);save(mat);return mat
for folder in ('','/Textures','/Materials','/Audio','/Animations','/Water'):
    lib.make_directory(path+folder)
if os.environ.get('DN_PHYSICS')=='1':
    sk=lib.load_asset(path+'/SK_DrownedNun');cage=lib.load_asset(path+'/SK_DN_Cages')
    if not u.DrownedNunLord.prepare_nun_physics(sk,cage):raise RuntimeError('Body / six drapes')
    save(sk.get_editor_property('physics_asset'));save(sk)
    fx=u.DrownedNunLord.prepare_nun_water(str(src.parent/'Visual_R12'/'Water'/'DNW2.bin'))
    if not fx:raise RuntimeError('Water bake')
    save(fx)
    (prod/'physics.json').write_text(json.dumps(report,indent=2),encoding='utf8')
else:
    mats={s:material(s) for s in ('Body','Fall','Habit','Mantle','Stone')}
    mats['Water']=water('M_DN_Water',(.023,.31,.28),.31,(.022,.123,.114))
    water('M_DN_Flow',(.05,.44,.45),.2,(.02,.06,.08),True)
    bolt=water('M_DN_Lance',(.028,.322,.389),.27,(.024,.287,.339))
    foam=water('M_DN_Foam',(.221,.698,.738),.17,(.131,.639,.694))
    sk=asset(src/'Meshes/SK_DrownedNun.fbx','',options(True))
    u.SystemLibrary.execute_console_command(None,'Editor.AsyncAssetCompilationFinishAll')
    slots=u.Array(u.SkeletalMaterial)
    for sl in sk.get_editor_property('materials'):
        key=str(sl.get_editor_property('imported_material_slot_name'))+' '+str(sl.material_slot_name)
        print('DN SLOT',key,flush=True)
        part=next((p for p,keys in dict(Body=['00_Body'],Fall=['Gown','Surcoat'],Habit=['02_Habit','Sleeve'],
           Mantle=['03_Mantle','Cape','Veil'],Stone=['Limestone'],Water=['Spring']).items() if any(n in key for n in keys)),None)
        if not part:raise RuntimeError('Slot '+key)
        sl.set_editor_property('material_interface',mats[part]);slots.append(sl)
        report['slots'].append([key,part])
    sk.set_editor_property('materials',slots)
    skeleton=sk.get_editor_property('skeleton')
    pa=sk.get_editor_property('physics_asset')
    if pa:save(pa)
    save(skeleton);save(sk)
    o=options(True);o.skeleton=skeleton;o.create_physics_asset=False
    cage=asset(src/'Meshes/SK_DN_Cages.fbx','',o);save(cage)
    for file in sorted((src/'Animations').glob('A_DN_*.fbx')):
        o=options(False);o.skeleton=skeleton
        clip=asset(file,'Animations',o)
        clip.set_editor_property('enable_root_motion',False);clip.set_editor_property('force_root_lock',True)
        try:clip.set_preview_mesh(sk)
        except AttributeError:pass
        save(clip);report['clips'][file.stem]=clip.get_play_length()
    o=u.FbxImportUI();o.automated_import_should_detect_type=False;o.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    o.import_mesh=True;o.import_as_skeletal=False;o.import_animations=False;o.import_materials=False;o.import_textures=False
    o.static_mesh_import_data.combine_meshes=True;o.static_mesh_import_data.auto_generate_collision=False
    sm=asset(src/'Meshes/SM_DN_Lance.fbx','Water',o)
    for i,slot in enumerate(sm.get_editor_property('static_materials')):
        label=str(slot.get_editor_property('imported_material_slot_name'))
        sm.set_material(i,foam if 'Core' in label or 'Foam' in label else bolt)
    save(sm)
    for file in sorted((src/'Audio').glob('S_DN_*.wav')):
        wave=asset(file,'Audio');wave.set_editor_property('looping',False)
        wave.set_editor_property('compression_quality',90);save(wave)
    (prod/'import.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print('DN FINISHED',flush=True)
