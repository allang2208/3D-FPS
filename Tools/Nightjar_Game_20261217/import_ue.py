"""Background save of only the N9 packages, without activating a map or playing a sequence."""
from pathlib import Path
import json,unreal as u,hashlib,os
here=Path(__file__).resolve().parent
proj=here.parents[1];job=proj/'Work'/here.name
src=job/'Export'
target='/Game/Weapons/NightjarN9/R5'
eagle=False
E=u.EditorAssetLibrary;L=u.MaterialEditingLibrary
A=u.AssetToolsHelpers.get_asset_tools()
receipt=job/'ue_import.json'
state=json.loads(receipt.read_text(encoding='utf8')) if receipt.exists() else dict(saved={},profiles={},clips={},curves=[])
def record():
    receipt.write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf8')
def load(path):
    a=u.load_asset(path)
    if not a:raise RuntimeError('Missing '+str(path))
    return a
def save(obj,marker='1'):
    if not u.EditorLoadingAndSavingUtils.save_packages([obj.get_outermost()],False):raise RuntimeError(obj.get_path_name())
    state['saved'][obj.get_path_name().split('.')[0]]=marker
    record()
def existing(path,version='1'):
    return state['saved'].get(path)==version and E.does_asset_exist(path)
def import_file(path,folder,name,options=None):
    task=u.AssetImportTask();task.filename=str(path);task.destination_path=folder;task.destination_name=name
    task.automated=True;task.replace_existing=True;task.replace_existing_settings=True;task.save=False
    if options:task.options=options;task.factory=u.FbxFactory()
    A.import_asset_tasks([task])
    obj=load(folder+'/'+name)
    return obj
def texture(path,slot,kind):
    folder=target+'/Maps';name='T_N9_'+slot+'_'+kind
    if existing(folder+'/'+name):return load(folder+'/'+name)
    v=import_file(path,folder,name)
    v.set_editor_property('srgb',kind=='BaseColor')
    if kind=='Normal':
        v.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_NORMALMAP)
        v.set_editor_property('flip_green_channel',False)
    if kind=='ORM':v.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_MASKS)
    save(v);return v
def surf(slot):
    folder=target+'/Materials';name='M_N9_'+slot;path=folder+'/'+name
    if existing(path):return load(path)
    mat=load(path) if E.does_asset_exist(path) else A.create_asset(name,folder,u.Material,u.MaterialFactoryNew())
    L.delete_all_material_expressions(mat)
    mat.set_editor_property('used_with_skeletal_mesh',True)
    L.set_material_usage(mat,u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    if hasattr(u.MaterialUsage,'MATUSAGE_MORPH_TARGETS'):L.set_material_usage(mat,u.MaterialUsage.MATUSAGE_MORPH_TARGETS)
    for i,kind in enumerate(['BaseColor','Normal','ORM']):
        file='T_N9_'+slot+'_'+('NormalDX' if kind=='Normal' else kind)+'.png'
        tex=texture(src/'Maps'/file,slot,kind)
        node=L.create_material_expression(mat,u.MaterialExpressionTextureSample,-480,-230+292*i)
        node.set_editor_property('texture',tex)
        node.set_editor_property('sampler_type',[u.MaterialSamplerType.SAMPLERTYPE_COLOR,u.MaterialSamplerType.SAMPLERTYPE_NORMAL,u.MaterialSamplerType.SAMPLERTYPE_MASKS][i])
        if i<2:L.connect_material_property(node,'RGB',[u.MaterialProperty.MP_BASE_COLOR,u.MaterialProperty.MP_NORMAL][i])
        else:
            for channel,prop in zip('RGB',[u.MaterialProperty.MP_AMBIENT_OCCLUSION,u.MaterialProperty.MP_ROUGHNESS,u.MaterialProperty.MP_METALLIC]):
                L.connect_material_property(node,channel,prop)
    L.recompile_material(mat);save(mat);return mat
def fbx_options(skeletal):
    o=u.FbxImportUI();o.automated_import_should_detect_type=False
    o.mesh_type_to_import=u.FBXImportType.FBXIT_SKELETAL_MESH if skeletal else u.FBXImportType.FBXIT_ANIMATION
    o.import_as_skeletal=True;o.import_mesh=skeletal;o.import_animations=not skeletal
    o.import_materials=False;o.import_textures=False;o.create_physics_asset=False
    return o
def import_rig(side):
    plan=json.loads((src/side/'Motion.json').read_text())
    folder=target+'/'+side;name=plan['mesh'];path=folder+'/'+name;fbx=src/side/(name+'.fbx')
    tag=hashlib.sha256(fbx.read_bytes()).hexdigest()
    if existing(path,tag):sk=load(path)
    else:
        o=fbx_options(True);data=o.skeletal_mesh_import_data
        data.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        data.set_editor_property('use_t0_as_ref_pose',False)
        data.set_editor_property('import_morph_targets',side=='Single')
        data.set_editor_property('import_meshes_in_bone_hierarchy',True)
        sk=import_file(fbx,folder,name,o)
        if eagle:
            sk.skeleton.set_editor_property('compatible_skeletons',[original.skeleton])
        slots=list(sk.materials);arms=[]
        for i,slot in enumerate(slots):
            s=str(slot.material_slot_name)
            if eagle:
                mat=original.materials[i].material_interface
                if 'Manny' in s:arms.append(i)
            elif 'Manny' in s:mat=bare;arms.append(i)
            elif 'Magazine' in s:mat=mag
            elif 'Chassis' in s:mat=trim
            elif 'Walnut' in s:mat=wood
            else:mat=gun
            slot.material_interface=mat;slots[i]=slot
        sk.set_editor_property('materials',slots)
        sk.set_editor_property('physics_asset',None)
        state['profiles']['DE13' if eagle else side]=dict(mesh=sk.get_path_name(),hide=arms,slots=[str(s.material_slot_name) for s in slots])
        E.set_metadata_tag(sk,'Source','DE-50X / V9 R13' if eagle else 'NIGHTJAR / V9 R5')
        save(sk.skeleton);save(sk,tag)
    print('N9_GAME mesh',path,flush=True)
    curves={}
    if side=='Single':
        import re
        all_targets=sk.get_editor_property('morph_targets') if hasattr(sk,'morph_targets') else []
        for morph in all_targets:
            s=morph.get_name()
            hit=re.search((r'DEContact(\d+)$' if eagle else r'N9Contact(\d+)$'),s)
            if hit:curves[int(hit[1])]=s
        if not curves:
            curves={i:('DEContact%02d' if eagle else 'N9Contact%02d')%i for i in range(74 if eagle else 24)}
        state['de_curves' if eagle else 'curves']=list(curves.values());record()
        print('N9_GAME morph',len(curves),list(curves.values())[:2],flush=True)
    for key,rows in plan['animations'].items():
        f=src/side/'Animations'/(key+'.fbx')
        signature=hashlib.sha256(f.read_bytes()+json.dumps(rows).encode()).hexdigest()
        asset=folder+'/Animations/'+key
        if existing(asset,signature):continue
        opt=fbx_options(False);opt.skeleton=sk.skeleton
        imp=opt.anim_sequence_import_data;imp.set_editor_property('use_default_sample_rate',False);imp.set_editor_property('custom_sample_rate',rows['fps'])
        imp.set_editor_property('animation_length',u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
        clip=import_file(f,folder+'/Animations',key,opt)
        clip.set_editor_property('bone_compression_settings',load('/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel'))
        clip.set_editor_property('enable_root_motion',False);clip.set_preview_skeletal_mesh(sk)
        if rows['weights']:
            times=[i/rows['fps'] for i in range(rows['frames'])]
            for k,curve in curves.items():
                if u.AnimationLibrary.does_curve_exist(clip,curve,u.RawCurveTrackTypes.RCT_FLOAT):u.AnimationLibrary.remove_curve(clip,curve)
                u.AnimationLibrary.add_curve(clip,curve)
                u.AnimationLibrary.add_float_curve_keys(clip,curve,times,[v[k] for v in rows['weights']])
                if hasattr(sk.skeleton,'set_curve_meta_data_morph_target'):sk.skeleton.set_curve_meta_data_morph_target(curve,True)
        state['clips'][key]=[clip.get_path_name(),clip.get_play_length()]
        save(clip,signature)
        print('N9_GAME motion',key,flush=True)
    save(sk.skeleton)
def assembly():
    parts=src/'Assembly'
    for name,path in json.loads((parts/'parts.json').read_text(encoding='utf8'))['objects'].items():
        fb=parts/(name+'.fbx')
        token=hashlib.sha256(fb.read_bytes()).hexdigest()
        if existing(path,token):continue
        o=u.FbxImportUI();o.automated_import_should_detect_type=False;o.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
        o.import_as_skeletal=False;o.import_mesh=True;o.import_animations=False;o.import_materials=False;o.import_textures=False
        data=o.static_mesh_import_data;data.combine_meshes=True;data.auto_generate_collision=False
        data.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        geo=import_file(fb,target+'/Assembly',name,o)
        for i,sl in enumerate(geo.get_editor_property('static_materials')):
            s=str(sl.material_slot_name)
            geo.set_material(i,mag if 'Magazine' in s else trim if 'Chassis' in s else wood if 'Walnut' in s else gun)
        save(geo,token)
def sounds():
    for f in sorted((src/'Audio').glob('*.wav')):
        path=target+'/Audio/'+f.stem
        if existing(path):continue
        obj=import_file(f,target+'/Audio',f.stem)
        obj.set_editor_property('looping',False)
        obj.set_editor_property('loading_behavior',u.SoundWaveLoadingBehavior.FORCE_INLINE)
        obj.set_sound_asset_compression_type(u.SoundAssetCompressionType.PCM)
        save(obj)
    name='ue_nightjar_n9'
    if not existing('/Game/ColdSteelData/Icons/'+name):
        icon=import_file(src/(name+'.png'),'/Game/ColdSteelData/Icons',name)
        icon.srgb=True;icon.lod_group=u.TextureGroup.TEXTUREGROUP_UI;icon.compression_settings=u.TextureCompressionSettings.TC_EDITOR_ICON
        icon.mip_gen_settings=u.TextureMipGenSettings.TMGS_NO_MIPMAPS;save(icon)
flag='Interchange.FeatureFlags.Import.FBX'
old=u.SystemLibrary.get_console_variable_int_value(flag)
try:
    u.SystemLibrary.execute_console_command(None,flag+' 0')
    gun,trim,wood,mag=[surf(x) for x in ['Crown','Chassis','Walnut','Magazine']]
    bare=load('/Game/Characters/ModularOutfit20260924/BareSkinV9M4/MI_M4SkinV9')
    for side in ('Single','r','l'):import_rig(side)
    sounds()
    assembly()
    original=load('/Game/Weapons/DesertEagle/R12/Single/SK_DE50_Manny')
    eagle=True
    src=src/'DE13'
    target='/Game/Weapons/DesertEagle/R13'
    import_rig('Single')
    state['complete']=True;record();print('N9_GAME saved',len(state['saved']),flush=True)
finally:
    u.SystemLibrary.execute_console_command(None,flag+' '+str(old))
