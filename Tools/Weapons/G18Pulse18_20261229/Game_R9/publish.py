"""Update only the six P18 meshes. New annular moving parts and authored hands
have independent package names. Back up the existing receiver packages first."""
from pathlib import Path
import os,sys,json,shutil
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[2]/'Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
import unreal as u
sys.path.insert(0,str(here.parent/'Game_R25'))
from p18_prop_policy import prepare_new_part
dest=Path(os.environ.get('FPS_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets'))/'Weapons'/here.parent.name/here.name
base='/Game/Weapons/G18/Pulse18_20261229'
pkg=base+'/SinglePort'
E=u.EditorAssetLibrary
AT=u.AssetToolsHelpers.get_asset_tools()
def load(p):
    obj=u.load_asset(p)
    if obj is None:raise RuntimeError('Missing dependency '+p)
    return obj
def task(name,sk=None):
    opts=u.FbxImportUI();opts.automated_import_should_detect_type=False
    opts.mesh_type_to_import=u.FBXImportType.FBXIT_ANIMATION if sk else u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_mesh=sk is None;opts.import_as_skeletal=sk is not None;opts.import_materials=False
    opts.import_textures=False;opts.import_animations=sk is not None;opts.create_physics_asset=False;opts.override_full_name=True
    if sk:
        opts.skeleton=sk.skeleton
        data=opts.anim_sequence_import_data
        data.set_editor_property("use_default_sample_rate",False);data.set_editor_property("custom_sample_rate",100)
        data.set_editor_property("animation_length",u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
    else:
        data=opts.static_mesh_import_data
        data.combine_meshes=True;data.auto_generate_collision=False;data.generate_lightmap_u_vs=False
        data.build_nanite=False;data.vertex_color_import_option=u.VertexColorImportOption.REPLACE
        data.set_editor_property("normal_import_method",u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
    t=u.AssetImportTask();t.filename=str(dest/'Motion'/(name+'.fbx'));t.destination_path=pkg;t.destination_name=name
    t.automated=True;t.replace_existing=False;t.save=False;t.options=opts;t.factory=u.FbxFactory()
    AT.import_asset_tasks([t])
    return load(pkg+'/'+name)
names=['A_P18_PortFeed_Single','A_P18_PortFeed_Left','SM_P18_PortMount','SM_P18_PortCollar','SM_P18_PortReady']
SK=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
entries=json.loads((dest.parent/'Game_R1/ue_saved.json').read_text())['rigs']
assets=here.parents[3]/'Content/Weapons/G18/Pulse18_20261229'
backup=dest/'Before/Content/Weapons/G18/Pulse18_20261229'
backup.mkdir(parents=True,exist_ok=True)
meta={}
for side in ('Single','Left','Dual_l','Dual_r','MW19_l','MW19_r'):
    name='SK_G18_Pulse18_'+side
    src=load(base+'/'+name)
    if src.skeleton.get_path_name()!=entries[side]['skeleton']:raise RuntimeError('Unexpected rig '+name)
    attrs={k:src.get_editor_property(k) for k in ('physics_asset','post_process_anim_blueprint','positive_bounds_extension','negative_bounds_extension','lod_settings')}
    meta[side]=dict(name=name,attrs=attrs,skeleton=src.skeleton,lods=SK.get_lod_count(src),
                    materials={str(m.material_slot_name):m.material_interface for m in src.materials},
                    morphs=list(map(str,src.get_all_morph_target_names())))
    for ext in ('.uasset','.uexp','.ubulk'):
        p=assets/(name+ext)
        if not p.exists() and ext!='.uasset':continue
        if not (backup/p.name).exists():shutil.copy2(p,backup/p.name)
def import_body(row):
    name=row['name']
    opts=u.FbxImportUI()
    opts.automated_import_should_detect_type=False
    opts.mesh_type_to_import=u.FBXImportType.FBXIT_SKELETAL_MESH
    opts.import_as_skeletal=True;opts.import_mesh=True
    opts.import_animations=False;opts.import_textures=False;opts.import_materials=False
    opts.create_physics_asset=False;opts.override_full_name=True;opts.skeleton=row['skeleton']
    data=opts.skeletal_mesh_import_data
    for k,v in dict(import_morph_targets=True,update_skeleton_reference_pose=False,
                    preserve_smoothing_groups=True,use_t0_as_ref_pose=False,import_meshes_in_bone_hierarchy=True,
                    normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS).items():
        data.set_editor_property(k,v)
    t=u.AssetImportTask();t.filename=str(dest/'Rigs'/(name+'.fbx'));t.destination_path=base;t.destination_name=name
    t.automated=True;t.replace_existing=True;t.replace_existing_settings=True;t.save=False;t.options=opts;t.factory=u.FbxFactory()
    AT.import_asset_tasks([t])
    if not any(str(p).split('.')[0]==base+'/'+name for p in t.imported_object_paths):
        raise RuntimeError('Importer did not return the receiver '+name)
    obj=load(base+'/'+name)
    mats=list(obj.materials)
    for m in mats:
        k=str(m.material_slot_name)
        if k not in row['materials']:k=next(n for n in row['materials'] if k.startswith(n+'_'))
        m.material_slot_name=k;m.material_interface=row['materials'][k]
    if [str(m.material_slot_name) for m in mats]!=list(row['materials']):
        raise RuntimeError('Changed hand material routing '+name)
    obj.materials=mats
    for k,v in row['attrs'].items():
        if v is not None:obj.set_editor_property(k,v)
    if row['lods']>1 and not SK.regenerate_lod(obj,row['lods'],True,False):
        raise RuntimeError('Unable to rebuild existing LOD set '+name)
    if set(map(str,obj.get_all_morph_target_names()))!=set(row['morphs']):
        raise RuntimeError('Cannot preserve hand morphs '+name)
    return obj
for n in names:
    if E.does_asset_exist(pkg+'/'+n):raise RuntimeError('Occupied: '+n)
if not E.does_directory_exist(pkg):E.make_directory(pkg)
mat=load(base+'/M_P18_Tracker');comp=load('/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel')
save=[]
for side in ['Single','Left']:
    sk=load(base+'/SK_G18_Pulse18_'+side)
    anim=task('A_P18_PortFeed_'+side,sk)
    anim.set_editor_property('bone_compression_settings',comp)
    anim.set_editor_property('enable_root_motion',False);anim.set_preview_skeletal_mesh(sk)
    save.append(anim)
for n in names[2:]:
    mesh=task(n)
    slots=list(mesh.get_editor_property('static_materials'))
    for slot in slots:slot.material_interface=mat
    mesh.set_editor_property('static_materials',slots)
    prepare_new_part(u,mesh)
    save.append(mesh)
receipt=dict(ticket=os.environ['FPSGAME_QUEUE_BATCH'],saved=[],rigs={})
for side,row in meta.items():
    obj=import_body(row)
    save.append(obj)
    receipt['rigs'][side]=dict(slots=[str(m.material_slot_name) for m in obj.materials],
        skeleton=obj.skeleton.get_path_name(),lods=SK.get_lod_count(obj),morphs=len(obj.get_all_morph_target_names()))
    u.log('P18 PORT mapped '+side)
for obj in save:
    if not E.save_loaded_asset(obj,False):raise RuntimeError('Could not save '+obj.get_path_name())
    receipt['saved'].append(obj.get_path_name())
    (dest/'saved.json').write_text(json.dumps(receipt,indent=2))
print('P18_FEED_SAVED',receipt)
