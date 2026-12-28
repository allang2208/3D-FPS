"""Install dedicated 725 pieces; retain the original 4K PBR material bindings."""
from pathlib import Path
import sys,gc,shutil
sys.path.insert(0,str(Path(__file__).resolve().parent))
from apg import *
sys.path.insert(0,str(PROJECT/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
import unreal as u
E=u.EditorAssetLibrary
def load(path):
    obj=u.load_asset(path)
    if obj is None:raise RuntimeError('Missing required package '+path)
    return obj
def save(asset):
    if not E.save_loaded_asset(asset,False):raise RuntimeError(asset.get_path_name())
    print('AP725_FG_SAVED',asset.get_path_name(),flush=True)
    return asset.get_path_name()
def ingest(file,folder,mesh=False):
    t=u.AssetImportTask()
    t.automated=True;t.filename=str(file);t.destination_path=folder;t.destination_name=file.stem
    t.replace_existing=False;t.save=False
    if mesh:
        opt=u.FbxImportUI();opt.automated_import_should_detect_type=False
        opt.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
        opt.import_as_skeletal=False;opt.import_mesh=True;opt.import_materials=False;opt.import_textures=False
        opt.import_animations=False;opt.create_physics_asset=False;opt.override_full_name=True
        data=opt.static_mesh_import_data
        data.generate_lightmap_u_vs=False;data.auto_generate_collision=False
        data.combine_meshes=True;data.build_nanite=False
        data.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        t.factory=u.FbxFactory();t.options=opt
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    return load(folder+'/'+file.stem)
def make_clip(family,row,body,sk,bc):
    name='A_725_grip_'+family
    if E.does_asset_exist(PKG+'/'+name):return load(PKG+'/'+name).get_path_name()
    fac=u.AnimSequenceFactory();fac.set_editor_property('target_skeleton',sk)
    seq=u.AssetToolsHelpers.get_asset_tools().create_asset(name,PKG,u.AnimSequence,fac)
    seq.set_editor_property('bone_compression_settings',bc)
    seq.set_editor_property('enable_root_motion',False)
    seq.set_editor_property('interpolation',u.AnimInterpolationType.LINEAR)
    seq.set_preview_skeletal_mesh(body)
    ctrl=seq.get_editor_property('controller')
    for prime in (True,False):
        model=seq.get_editor_property('data_model_interface')
        existing=set(str(x) for x in model.get_bone_track_names())
        ctrl.open_bracket('AP725 '+family,False)
        try:
            ctrl.set_frame_rate(u.FrameRate(60,1),False)
            ctrl.set_number_of_frames(u.FrameNumber(2 if prime else 1),False)
            for bone,(p,q,s) in row['pose'].items():
                if bone not in existing:ctrl.add_bone_curve(bone,False)
                n=3 if prime else 2
                if not ctrl.set_bone_track_keys(bone,[u.Vector(*p)]*n,[u.Quat(*q)]*n,[u.Vector(*s)]*n,False):
                    raise RuntimeError(name+' '+bone)
                if prime:break
        finally:ctrl.close_bracket(False)
        if hasattr(u,'WeaponAnimationAuthoring') and hasattr(u.WeaponAnimationAuthoring,'finalize_authored_animation'):
            if not u.WeaponAnimationAuthoring.finalize_authored_animation(seq):raise RuntimeError('Finalize '+name)
    E.set_metadata_tag(seq,'GripSource',row['source'])
    return save(seq)
def make_mesh(row,sub,saddle):
    pack=PKG+'/'+row['asset']
    if E.does_asset_exist(pack):return load(pack).get_path_name()
    donor=load(row['donor'])
    obj=ingest(OUT/'Meshes'/(row['asset']+'.fbx'),PKG,True)
    for i,slot in enumerate(obj.static_materials):
        k=str(slot.material_slot_name)
        if k!='AP725_Saddle' and k not in row['slots']:k=str(slot.imported_material_slot_name)
        mat=saddle if k=='AP725_Saddle' else donor.static_materials[row['slots'][k]].material_interface
        if not mat:raise RuntimeError('Unbound '+k)
        obj.set_material(i,mat)
    red=u.StaticMeshReductionOptions();red.auto_compute_lod_screen_size=False
    red.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=r,screen_size=size)
            for r,size in [(1.,1.),(.47,.135),(.21,.054),(.085,.020)]]
    sub.set_lods(obj,red);sub.remove_collisions(obj)
    opts=sub.get_lod_build_settings(obj,0)
    opts.set_editor_property('use_full_precision_u_vs',True)
    opts.set_editor_property('recompute_tangents',False)
    sub.set_lod_build_settings(obj,0,opts)
    E.set_metadata_tag(obj,'AP725GripBase',row['donor'])
    return save(obj)
def publish_icon(folder):
    file=OUT/folder/'ue_725_underbarrel_false.png'
    sub='' if folder=='Raw' else '/FramedFirearms'
    dest='/Game/ColdSteelData/AttachmentIcons20260913'+sub
    png=PROJECT/'Content'/dest[6:]/file.name
    if not png.exists():shutil.copy2(file,png)
    path=dest+'/'+file.stem
    if E.does_asset_exist(path):return load(path).get_path_name()
    tex=ingest(png,dest)
    tex.set_editor_property('lod_group',u.TextureGroup.TEXTUREGROUP_UI)
    tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_EDITOR_ICON)
    tex.set_editor_property('srgb',True);tex.set_editor_property('never_stream',True)
    tex.set_editor_property('mip_gen_settings',u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    return save(tex)
def run():
    u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
    report={'poses':{},'meshes':{},'icons':{}}
    body=load(ROOT+'/SK_725_Manny')
    sk=body.get_editor_property('skeleton')
    bc=load('/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel')
    for family,row in read(OUT/'poses_725.json').items():
        report['poses'][family]=make_clip(family,row,body,sk,bc)
    sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    saddle=load(ROOT+'/Stocks/Materials/M_725_Furniture')
    for family,row in read(OUT/'grip_meshes.json').items():
        report['meshes'][family]=make_mesh(row,sub,saddle)
    for group in ('Raw','FramedFirearms'):report['icons'][group]=publish_icon(group)
    write(OUT/'saved_ue.json',report)
    print('AP725_FG_COMPLETE',flush=True)
run()
gc.collect()
