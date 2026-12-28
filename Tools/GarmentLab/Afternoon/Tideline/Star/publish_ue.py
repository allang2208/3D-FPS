"""Create a new standalone animation on the existing R15 skeleton. Touch no level or actor."""
import unreal as u
import json
from pathlib import Path
P=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
S=P/'SourceAssets/Afternoon/Tideline/R2'
folder='/Game/Characters/Afternoon/Tideline/R2'
name='A_Afternoon_StarTide_R2'
if '-run=pythonscript' not in u.SystemLibrary.get_command_line().lower():
    editor=u.get_editor_subsystem(u.UnrealEditorSubsystem)
    if editor and editor.get_game_world():raise RuntimeError('Preserving active PIE')
lib=u.EditorAssetLibrary
if lib.does_asset_exist(folder+'/'+name):raise RuntimeError('Preserving existing Star asset')
meta=json.loads((S/'action.json').read_bytes())
tracks=json.loads((S/'Tracks/UE.json').read_bytes())
mesh=u.load_asset(meta['rig'])
factory=u.AnimSequenceFactory()
factory.set_editor_property('target_skeleton',mesh.skeleton)
factory.set_editor_property('preview_skeletal_mesh',mesh)
seq=u.AssetToolsHelpers.get_asset_tools().create_asset(name,folder,u.AnimSequence,factory)
ctl=seq.get_editor_property('controller')
ctl.open_bracket('Afternoon / Star / 60 Hz',False)
try:
    ctl.set_frame_rate(u.FrameRate(meta['rate'],1),False)
    ctl.set_number_of_frames(u.FrameNumber(meta['intervals']),False)
    for bone,keys in tracks.items():
        if len(keys)==1:keys=keys*(meta['intervals']+1)
        ctl.add_bone_curve(bone,False)
        if not ctl.set_bone_track_keys(bone,[u.Vector(*v[:3]) for v in keys],
                [u.Quat(*v[3:]) for v in keys],[u.Vector(1.,1.,1.) for v in keys],False):
            raise RuntimeError('Unable to write '+bone)
finally:
    ctl.close_bracket(False)
seq.set_editor_property('enable_root_motion',False)
seq.set_editor_property('force_root_lock',True)
seq.set_editor_property('root_motion_root_lock',u.RootMotionRootLock.REF_POSE)
lib.set_metadata_tag(seq,'AfternoonTake','Tideline/R1/03 -> Star/R2')
lib.set_metadata_tag(seq,'AfternoonBeats60',json.dumps(meta['cues']))
lib.set_metadata_tag(seq,'AfternoonTrackSource',meta['content'])
if not u.WeaponAnimationAuthoring.finalize_authored_animation(seq):
    raise RuntimeError('Animation finalization failed')
if not lib.save_loaded_asset(seq,False):raise RuntimeError('Animation save failed')
receipt=dict(asset=seq.get_path_name(),skeleton=mesh.skeleton.get_path_name(),tracks=len(tracks),
             saved=True,gameplay=False,runtime_tested=False,duration=meta['intervals']/meta['rate'],**meta)
(S/'saved_asset.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
print('AFTERNOON_STAR_SAVED',seq.get_path_name(),flush=True)
