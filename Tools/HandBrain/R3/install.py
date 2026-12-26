"""UE 5.8 Python commandlet. Save the versioned content first, then switch BP defaults."""
import json
from pathlib import Path
import unreal as u

project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
source=project/'SourceAssets/HandBrain20260910/CombatR3'
batch=Path('F:/FPSGAMEData/ArtProduction/HandBrain/CombatR3_20261226')
batch.mkdir(parents=True,exist_ok=True)
root='/Game/Monsters/HandBrain'
dest=root+'/CombatR3'
soft='/Game/Monsters/SoftCorpseV1/HandBrain'
lib=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
edit=u.MaterialEditingLibrary
editor=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
log=dict(saved=[],lods={},clips={},complete=False)
if (batch/'saved.json').exists():
    previous=json.loads((batch/'saved.json').read_text(encoding='utf-8'))
    if previous.get('complete') and not (batch/'initial-save.json').exists():
        (batch/'initial-save.json').write_text(json.dumps(previous,indent=2),encoding='utf-8')
def record():
    (batch/'saved.json').write_text(json.dumps(log,indent=2),encoding='utf-8')
def load(path):
    asset=u.load_asset(path)
    if not asset: raise RuntimeError('Missing production input '+path)
    return asset
def save(asset):
    if not lib.save_loaded_asset(asset,False):raise RuntimeError('Could not save '+asset.get_path_name())
    log['saved'].append(asset.get_path_name())
    record()
    u.log('HB_R3_SAVED '+asset.get_path_name())

def import_fbx(name,skel,anim=False):
    options=u.FbxImportUI()
    options.automated_import_should_detect_type=False
    options.mesh_type_to_import=u.FBXImportType.FBXIT_ANIMATION if anim else u.FBXImportType.FBXIT_SKELETAL_MESH
    options.import_as_skeletal=True
    options.import_mesh=not anim
    options.import_animations=anim
    options.import_materials=options.import_textures=options.create_physics_asset=False
    if skel:options.skeleton=skel
    data=options.anim_sequence_import_data if anim else options.skeletal_mesh_import_data
    data.convert_scene=data.convert_scene_unit=True
    data.import_uniform_scale=1.
    if anim:
        data.set_editor_property('use_default_sample_rate',False)
        data.set_editor_property('custom_sample_rate',60)
        data.set_editor_property('animation_length',u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
        data.set_editor_property('preserve_local_transform',True)
    else:
        data.set_editor_property('update_skeleton_reference_pose',False)
        data.set_editor_property('use_t0_as_ref_pose',False)
        data.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    task=u.AssetImportTask()
    task.filename=str(source/(name+'.fbx'))
    task.destination_path=dest
    task.destination_name=name
    task.options=options
    task.factory=u.FbxFactory()
    task.automated=True
    task.replace_existing=task.replace_existing_settings=True
    task.save=False
    tools.import_asset_tasks([task])
    if not task.imported_object_paths:raise RuntimeError('Import failed '+name)
    return load(dest+'/'+name)

def authoring_method(cpp):
    # LODs may be exposed as lo_ds or lods depending on PythonScriptPlugin.
    for key in dir(u.HandBrainMonster):
        if key.replace('_','').lower()==cpp.lower():return getattr(u.HandBrainMonster,key)
    raise RuntimeError('Missing '+cpp+' in loaded editor module: '+str([k for k in dir(u.HandBrainMonster) if 'configure' in k or 'sweep' in k]))

def lods(mesh):
    if not authoring_method('ConfigureHandBrainLODs')(mesh):raise RuntimeError('LOD recipe refused '+mesh.get_path_name())
    if not editor.regenerate_lod(mesh,3,False,False):raise RuntimeError('LOD generation failed '+mesh.get_path_name())
    log['lods'][mesh.get_name()]=[dict(level=i,vertices=editor.get_num_verts(mesh,i),sections=editor.get_num_sections(mesh,i)) for i in range(editor.get_lod_count(mesh))]

def palm():
    name='M_HandBrain_Grasp_R3'
    path=dest+'/'+name
    mat=load(path) if lib.does_asset_exist(path) else tools.create_asset(name,dest,u.Material,u.MaterialFactoryNew())
    edit.delete_all_material_expressions(mat)
    mat.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property('two_sided',True)
    mat.set_editor_property('disable_depth_test',False)
    def node(cls,x,y,**attrs):
        a=edit.create_material_expression(mat,cls,x,y)
        for k,v in attrs.items():a.set_editor_property(k,v)
        return a
    inputs={'Tex':node(u.MaterialExpressionTextureCoordinate,-950,-360)}
    for i,(key,prop,val) in enumerate([('Curl','Close',0.),('Visibility','Fade',1.),('HandSide','Side',1.)]):
        inputs[key]=node(u.MaterialExpressionScalarParameter,-950,-100+i*150,parameter_name=prop,default_value=val)
    pins=[]
    for k in inputs:
        pin=u.CustomInput()
        pin.set_editor_property('input_name',k)
        pins.append(pin)
    shape=node(u.MaterialExpressionCustom,-540,10,inputs=pins,output_type=u.CustomMaterialOutputType.CMOT_FLOAT1,
               description='HandBrain two palm imprints',code=Path(__file__).with_name('Palm.ush').read_text(encoding='utf-8'))
    for k,n in inputs.items():
        if not edit.connect_material_expressions(n,'',shape,k):raise RuntimeError('Material input '+k)
    col=node(u.MaterialExpressionVectorParameter,-540,-300,parameter_name='Tint',default_value=u.LinearColor(2.4,.068,.027,1.))
    if not edit.connect_material_property(col,'',u.MaterialProperty.MP_EMISSIVE_COLOR):raise RuntimeError('Palm emissive')
    if not edit.connect_material_property(shape,'',u.MaterialProperty.MP_OPACITY):raise RuntimeError('Palm opacity')
    edit.recompile_material(mat)
    save(mat)
    return mat

if not lib.does_directory_exist(dest):lib.make_directory(dest)
bp=load(root+'/BP_HandBrain')
cdo=u.get_default_object(bp.generated_class())
body=cdo.get_editor_property('visual_mesh')
if body!=load(root+'/CombatR2/SK_HandBrain_R2'):raise RuntimeError('Concurrent body revision')
props=['sweep_left_clip','sweep_right_clip','grasp_clip','grasp_crown_mesh','grasp_crown_clip','palm_material']
def handle(asset):return asset.get_path_name() if asset else None
log['prior']={p:handle(cdo.get_editor_property(p)) for p in props}
for path in log['prior'].values():
    if path and not path.startswith((root+'/CombatR2/',dest+'/')):raise RuntimeError('Concurrent attack change '+path)
material=palm()
skpath=dest+'/SK_HB_Crown_R3'
prior=load(skpath) if lib.does_asset_exist(skpath) else None
crown=import_fbx('SK_HB_Crown_R3',prior.skeleton if prior else None)
if not crown.skeleton or not crown.skeleton.get_path_name().startswith(dest+'/'):raise RuntimeError('Wrong auxiliary rig')
save(crown.skeleton)
skin=load('/Game/Monsters/FleshHand/MI_FleshHand_GreenSkin')
slots=list(crown.get_editor_property('materials'))
for slot in slots:slot.material_interface=skin
crown.set_editor_property('materials',slots)
lods(crown)
save(crown)
import sys
sys.path.insert(0,str(Path(__file__).parent))
import crown_surface
skin=crown_surface.assign(crown,dest)
positive_right=authoring_method('PositiveSweepIsRight')(body)
outputs={'grasp_crown_mesh':crown,'palm_material':material}
for prop,key in [('grasp_crown_clip','FingerCurl'),('grasp_clip','Grasp'),
                 ('sweep_left_clip','Sweep_Negative' if positive_right else 'Sweep_Positive'),
                 ('sweep_right_clip','Sweep_Positive' if positive_right else 'Sweep_Negative')]:
    target=crown if key=='FingerCurl' else body
    clip=import_fbx('A_HB_'+key+'_R3',target.skeleton,True)
    if clip.get_editor_property('skeleton')!=target.skeleton or abs(clip.get_play_length()-(2.85 if prop.startswith('grasp') else 121/60))>.002:
        raise RuntimeError('Skeleton or timing mismatch '+prop)
    clip.set_editor_property('enable_root_motion',False)
    clip.set_preview_skeletal_mesh(target)
    save(clip)
    outputs[prop]=clip
    log['clips'][prop]=dict(path=handle(clip),duration=clip.get_play_length())
for prop,asset in outputs.items():cdo.set_editor_property(prop,asset)
save(bp)
log.update(complete=True,body=handle(body),crown=handle(crown),finger_material=handle(skin),gameplay_tested=False)
record()
u.log('HB_R3_ACTIVATED')
