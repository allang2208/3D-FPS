"""UE 5.8 Python commandlet. Save the versioned content first, then switch BP defaults."""
import json
from pathlib import Path
import unreal as u

project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
source=project/'SourceAssets/HandBrain20260910/CombatR2'
batch=Path('F:/FPSGAMEData/ArtProduction/HandBrain/CombatR2_20261226')
batch.mkdir(parents=True,exist_ok=True)
root='/Game/Monsters/HandBrain'
dest=root+'/CombatR2'
soft='/Game/Monsters/SoftCorpseV1/HandBrain'
lib=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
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
    u.log('HB_R2_SAVED '+asset.get_path_name())

def import_fbx(name,anim=False):
    options=u.FbxImportUI()
    options.automated_import_should_detect_type=False
    options.mesh_type_to_import=u.FBXImportType.FBXIT_ANIMATION if anim else u.FBXImportType.FBXIT_SKELETAL_MESH
    options.import_as_skeletal=True
    options.import_mesh=not anim
    options.import_animations=anim
    options.import_materials=options.import_textures=options.create_physics_asset=False
    options.skeleton=skel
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

if not lib.does_directory_exist(dest):lib.make_directory(dest)
bp=load(root+'/BP_HandBrain')
cdo=u.get_default_object(bp.generated_class())
old=load(root+'/StyleV1/SK_HandBrain_StyleV1')
current=cdo.get_editor_property('visual_mesh')
if current!=old and current.get_path_name().split('.')[0]!=dest+'/SK_HandBrain_R2':
    raise RuntimeError('Concurrent HandBrain model change. Retaining '+current.get_path_name())
log['prior_mesh']=current.get_path_name()
skel=old.skeleton
physics=load(root+'/SurfaceV07/PA_HandBrain')
binding=load(soft+'/DA_HandBrain_SoftCorpse')
corpse=load(soft+'/SK_HandBrain_SoftCorpse')
mesh=import_fbx('SK_HandBrain_R2')
materials={str(s.material_slot_name):s.material_interface for s in old.get_editor_property('materials')}
slots=list(mesh.get_editor_property('materials'))
for slot in slots:
    key=str(slot.material_slot_name)
    if key not in materials:key=str(slot.get_editor_property('imported_material_slot_name'))
    slot.material_interface=materials[key]
mesh.set_editor_property('materials',slots)
mesh.set_editor_property('physics_asset',physics)
u.M14SoftBodyData.bind_to_living_mesh(mesh,binding)
lods(mesh)
save(mesh)
clips={'slam_clip':'Slam'}
loaded={}
for prop,role in clips.items():
    clip=import_fbx('A_HB_'+role,True)
    clip.set_editor_property('enable_root_motion',False)
    clip.set_preview_skeletal_mesh(mesh)
    loaded[prop]=clip
    log['clips'][prop]=dict(path=clip.get_path_name(),duration=clip.get_play_length())
    save(clip)
if editor.get_lod_count(corpse)==1:
    lods(corpse)
    save(corpse)
else:
    log['lods'][corpse.get_name()]=[dict(level=i,vertices=editor.get_num_verts(corpse,i),sections=editor.get_num_sections(corpse,i)) for i in range(editor.get_lod_count(corpse))]
    log['preserved_corpse']=corpse.get_path_name()
for prop,clip in loaded.items():cdo.set_editor_property(prop,clip)
cdo.set_editor_property('visual_mesh',mesh)
cdo.mesh.set_skeletal_mesh_asset(mesh)
save(bp)
log.update(complete=True,physics=physics.get_path_name(),binding=binding.get_path_name(),runtime_tested=False)
record()
u.log('HB_R2_ACTIVATED')
