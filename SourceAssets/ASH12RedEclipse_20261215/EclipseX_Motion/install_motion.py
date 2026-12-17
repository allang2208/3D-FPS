"""Build new R3 skeletal mesh from the live ASH-12 rig + R3 art and fit data."""
import unreal as u
import json,hashlib
from pathlib import Path
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
run=root/'Work/ASH12EclipseX_Motion_20261215'
dst='/Game/Weapons/ASH12/EclipseX_R3'
src='/Game/Weapons/ASH12/Surface20260919/SK_ASH12_Surface'
name='SK_ASH12_EclipseX_Manny'
sk_path=dst+'/'+name
E=u.EditorAssetLibrary
A=u.AssetToolsHelpers.get_asset_tools()
S=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
def save(asset):
    asset.modify()
    if not E.save_loaded_asset(asset,False):raise RuntimeError('Unable to save '+asset.get_path_name())

import os,runpy
def apply_motion():
    if not os.environ.get('EX_MOTION_COMMANDLET') and u.get_editor_subsystem(u.LevelEditorSubsystem).is_in_play_in_editor():
        raise RuntimeError('PIE_ACTIVE_NO_WRITE')
    if any(p.get_path_name()==sk_path or p.get_path_name().startswith(dst+'/Motion/') for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()):
        raise RuntimeError('Unsaved edits on this asset')
    if not (run/'audio.json').is_file():
        os.environ['FPSGAME_AUDIO_IMPORT_SPEC']=str(run/'audio-spec.json')
        os.environ['FPSGAME_AUDIO_IMPORT_RECEIPT']=str(run/'audio.json')
        runpy.run_path(str(root/'Tools/AudioPipeline/import_audio_ue.py'),run_name='__main__')
    policy=u.load_asset(dst+'/DA_ASH12_EclipseX_LODSettings')
    if not policy:raise RuntimeError('Expected R3 lod settings')
    sk=u.load_asset(sk_path)
    if not sk:raise RuntimeError('R3 source missing')
    if not u.ASH12EclipseAssetTools.populate_eclipse_mesh(sk):raise RuntimeError('R3 mesh build could not be completed')
    sk.set_editor_property('lod_settings',policy)
    if not S.regenerate_lod(sk,4,True,False):raise RuntimeError('Eclipse LOD generation failed')
    for i in range(S.get_lod_count(sk)):
        cfg=S.get_lod_build_settings(sk,i)
        for k,v in [('use_full_precision_u_vs',True),('use_high_precision_tangent_basis',True),('recompute_normals',False),('recompute_tangents',True)]:
            cfg.set_editor_property(k,v)
        S.set_lod_build_settings(sk,i,cfg)
    sha=hashlib.sha256((run/'EclipseMotion.bin').read_bytes()).hexdigest()
    E.set_metadata_tag(sk,'EclipseMotion',sha)
    E.set_metadata_tag(sk,'EclipseArmSource',src)
    save(sk)
    receipt={'path':sk.get_path_name(),'skeleton':sk.skeleton.get_path_name(),'lod_settings':policy.get_path_name(),
             'lods':S.get_lod_count(sk),'binary':sha,'materials':[str(s.material_slot_name) for s in sk.materials]}
    (run/'mesh.json').write_text(json.dumps(receipt,indent=2))
    u.log('ECLIPSE_X_MESH_SAVED '+json.dumps(receipt))
if (run/'mesh.json').exists() and (run/'audio.json').exists() and json.loads((run/'mesh.json').read_text()).get('binary')==hashlib.sha256((run/'EclipseMotion.bin').read_bytes()).hexdigest():
    u.log('ECLIPSE_X_MOTION_BATCH_ALREADY_SAVED')
else:
    apply_motion()
