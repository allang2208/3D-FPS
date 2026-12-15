"""Import the skinned Choir call and its independent wave shell."""
import os, json
from pathlib import Path
import unreal as u
src=Path(os.environ['CHOIR_SOURCE'])
batch=Path(os.environ['CHOIR_BATCH'])
base='/Game/Monsters/MineZombies/AbyssalChoirMatriarch'
dst=base+'/Animations'
ed=u.EditorAssetLibrary
al=u.AnimationLibrary
timing=json.loads((batch/'sonic.json').read_text())
saved={}
skel=u.load_asset(base+'/Meshes/SK_AbyssalChoirMatriarch').get_editor_property('skeleton')

def load_or_import(n):
    if ed.does_asset_exist(dst+'/'+n):return u.load_asset(dst+'/'+n)
    a=u.FbxImportUI()
    a.automated_import_should_detect_type=False
    a.mesh_type_to_import=u.FBXImportType.FBXIT_ANIMATION
    a.import_as_skeletal=False
    a.import_mesh=False
    a.import_materials=False
    a.import_textures=False
    a.import_animations=True
    a.create_physics_asset=False
    a.skeleton=skel
    d=a.anim_sequence_import_data
    d.set_editor_property('animation_length',u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
    d.set_editor_property('import_meshes_in_bone_hierarchy',False)
    d.set_editor_property('use_default_sample_rate',False)
    d.set_editor_property('custom_sample_rate',60)
    d.convert_scene=True
    d.convert_scene_unit=False
    d.import_uniform_scale=1.
    task=u.AssetImportTask()
    task.filename=str(src/'FBX'/(n+'.fbx'))
    task.destination_path=dst
    task.destination_name=n
    task.automated=True
    task.replace_existing=False
    task.save=False
    task.options=a
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    return u.load_asset(dst+'/'+n)
tools=u.AssetToolsHelpers.get_asset_tools()
lib=u.MaterialEditingLibrary
dest=base+'/Sonic'
ed.make_directory(dest)
def save(a):
    if not ed.save_loaded_asset(a,False):raise RuntimeError('Save failed '+a.get_path_name())
    saved[a.get_name()]=a.get_path_name()
    print('CHOIR_SAVED',a.get_path_name(),flush=True)

def wave_material():
    name='M_Choir_Sonic'
    path=dest+'/'+name
    mat=u.load_asset(path) if ed.does_asset_exist(path) else tools.create_asset(name,dest,u.Material,u.MaterialFactoryNew())
    lib.delete_all_material_expressions(mat)
    for k,v in dict(blend_mode=u.BlendMode.BLEND_ADDITIVE,shading_model=u.MaterialShadingModel.MSM_UNLIT,
                    two_sided=True,enable_responsive_aa=True,disable_depth_test=False,
                    translucency_pass=u.MaterialTranslucencyPass.MTP_BEFORE_DOF).items():mat.set_editor_property(k,v)
    def n(cls,x,y,**props):
        a=lib.create_material_expression(mat,cls,x,y)
        for k,v in props.items():a.set_editor_property(k,v)
        return a
    def wire(a,b,pin):
        if isinstance(pin,int):pin=str(lib.get_material_expression_input_names(b)[pin])
        if not lib.connect_material_expressions(a,'',b,pin):raise RuntimeError('Cannot wire '+pin)
    uv=n(u.MaterialExpressionTextureCoordinate,-920,-150)
    gain=n(u.MaterialExpressionScalarParameter,-920,80,parameter_name='WaveGain',default_value=4.)
    fade=n(u.MaterialExpressionDepthFade,-280,124,fade_distance_default=14.)
    pins=[]
    for key in ['Field','Gain']:
        pin=u.CustomInput()
        pin.set_editor_property('input_name',key)
        pins.append(pin)
    shape=n(u.MaterialExpressionCustom,-640,-120,inputs=pins,output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,
            description='Sound pressure refraction bands',
            code='return lerp(float3(0.005,0.29,1.0),float3(0.32,0.9,1.0),saturate(1-Field.y))*saturate(Field.x)*Gain;')
    wire(uv,shape,'Field')
    wire(gain,shape,'Gain')
    inverse=n(u.MaterialExpressionEyeAdaptationInverse,-260,-130)
    wire(shape,inverse,'LightValueInput')
    if not lib.connect_material_property(inverse,'',u.MaterialProperty.MP_EMISSIVE_COLOR):raise RuntimeError('emission')
    if not lib.connect_material_property(fade,'',u.MaterialProperty.MP_OPACITY):raise RuntimeError('depth')
    error=lib.recompile_material(mat)
    if error:raise RuntimeError('Sonic material '+str(error))
    save(mat)
    return mat

def wave_mesh(mat):
    name='SM_Choir_Sonic'
    if not ed.does_asset_exist(dest+'/'+name):
        opts=u.FbxImportUI()
        opts.automated_import_should_detect_type=False
        opts.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
        opts.import_as_skeletal=False
        opts.import_mesh=True
        opts.import_materials=False
        opts.import_textures=False
        opts.import_animations=False
        static=opts.static_mesh_import_data
        static.combine_meshes=True
        static.convert_scene=True
        static.convert_scene_unit=False
        static.import_uniform_scale=1.
        static.auto_generate_collision=False
        static.set_editor_property('generate_lightmap_u_vs',False)
        task=u.AssetImportTask()
        task.filename=str(src/'FBX'/(name+'.fbx'))
        task.destination_path=dest
        task.destination_name=name
        task.automated=True
        task.replace_existing=False
        task.save=False
        task.options=opts
        tools.import_asset_tasks([task])
    mesh=u.load_asset(dest+'/'+name)
    if not isinstance(mesh,u.StaticMesh): raise RuntimeError('Pressure front import failed')
    mesh.set_material(0,mat)
    import sys
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    import closeout_lods
    closeout_lods.effect_lods(mesh,src)
    save(mesh)

seq=load_or_import(timing['asset'])
if not isinstance(seq,u.AnimSequence) or seq.get_editor_property('skeleton')!=skel:raise RuntimeError('Sonic animation missing')
seq.set_editor_property('enable_root_motion',False)
seq.set_editor_property('force_root_lock',True)
al.remove_all_animation_sync_markers(seq)
try:al.add_animation_notify_track(seq,'CombatTiming')
except Exception:pass
al.add_animation_sync_marker(seq,'AimLock',timing['lock']/60.,'CombatTiming')
for i,t in enumerate(timing['emit']):
    al.add_animation_sync_marker(seq,'Wave'+str(i+1),t/60.,'CombatTiming')
ed.set_metadata_tag(seq,'AuthoringScript','Tools/Monsters/AbyssalChoirMatriarch/sonic.py')
save(seq)
wave_mesh(wave_material())
(batch/'import_sonic.json').write_text(json.dumps(dict(assets=saved,seconds=seq.get_play_length(),emissions=timing['emit'],runtime_tested=False),indent=2),encoding='utf8')
print('CHOIR_SONIC_SAVED',flush=True)
