"""Publish the stripped rail receivers, separate launcher and production icons."""
from pathlib import Path
import os,sys,json,shutil
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[2]/'Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
import unreal as u
dest=Path(os.environ.get('FPS_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets'))/'Weapons'/here.parent.name/here.name
base='/Game/Weapons/G18/Pulse18_20261229'
pkg=base+'/MarkerLauncher'
E=u.EditorAssetLibrary
AT=u.AssetToolsHelpers.get_asset_tools()
def load(p):
    obj=u.load_asset(p)
    if obj is None:raise RuntimeError('Missing dependency '+p)
    return obj
SM=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
def launcher():
    name='SM_P18_MarkerLauncher'
    if E.does_asset_exist(pkg+'/'+name):raise RuntimeError('Occupied: '+name)
    if not E.does_directory_exist(pkg):E.make_directory(pkg)
    opts=u.FbxImportUI();opts.automated_import_should_detect_type=False
    opts.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_mesh=True;opts.import_as_skeletal=False;opts.import_materials=False
    opts.import_textures=False;opts.import_animations=False;opts.create_physics_asset=False;opts.override_full_name=True
    data=opts.static_mesh_import_data
    data.combine_meshes=True;data.auto_generate_collision=False;data.generate_lightmap_u_vs=False
    data.build_nanite=False
    data.set_editor_property('normal_import_method',u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
    f=dest/'Launcher'
    t=u.AssetImportTask();t.filename=str(f/(name+'.fbx'));t.destination_path=pkg;t.destination_name=name
    t.automated=True;t.replace_existing=False;t.save=False;t.options=opts;t.factory=u.FbxFactory()
    AT.import_asset_tasks([t])
    mesh=load(pkg+'/'+name)
    for j in range(1,4):
        if SM.import_lod(mesh,j,str(f/(name+'_LOD%d.fbx'%j)))!=j:raise RuntimeError('Launcher LOD '+str(j))
    SM.set_lod_screen_sizes(mesh,[1.,.092,.04,.016])
    for i in range(4):
        build=SM.get_lod_build_settings(mesh,i)
        build.use_full_precision_u_vs=True
        build.use_high_precision_tangent_basis=True
        SM.set_lod_build_settings(mesh,i,build)
    slots=list(mesh.get_editor_property('static_materials'))
    for slot in slots:slot.material_interface=load(base+'/Materials/M_P18_Receiver')
    mesh.set_editor_property('static_materials',slots)
    return mesh

def sprite(src,folder):
    name=src.stem
    where='/Game/ColdSteelData/'+folder
    rel=Path('Content/ColdSteelData')/folder
    for ext in ('.uasset','.png','.ubulk','.uexp'):
        path=rel/(name+ext)
        old=here.parents[3]/path
        before=dest/'Before'/path
        if old.is_file() and not before.exists():
            before.parent.mkdir(exist_ok=True,parents=True)
            shutil.copy2(old,before)
    t=u.AssetImportTask();t.filename=str(src);t.destination_path=where;t.destination_name=name
    t.automated=True;t.replace_existing=True;t.replace_existing_settings=True;t.save=False
    AT.import_asset_tasks([t])
    if not t.imported_object_paths:raise RuntimeError('Icon import '+name)
    tex=load(where+'/'+name)
    tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_EDITOR_ICON)
    tex.set_editor_property('srgb',True)
    tex.set_editor_property('lod_group',u.TextureGroup.TEXTUREGROUP_UI)
    tex.set_editor_property('never_stream',True)
    tex.set_editor_property('mip_gen_settings',u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    return tex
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
save=[launcher()]
sprites={p:'AttachmentIcons20260913'+('/FramedFirearms' if p.parent.name=='FramedFirearms' else '') for p in (dest/'Icons').rglob('*.png')}
sprites[dest/'Catalog/ue_g18_g18_pulse18.png']='Icons'
for src,folder in sprites.items():save.append(sprite(src,folder))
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
for src,folder in sprites.items():
    shutil.copy2(src,here.parents[3]/'Content/ColdSteelData'/folder/src.name)
print('P18_LAUNCHER_SAVED',receipt)
