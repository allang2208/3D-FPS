"""Save the Jason Dizzy loop and publish its runtime reference, without playback."""
import json
from pathlib import Path
from pathlib import Path as _Path
import sys as _sys
_project = next(p for p in _Path(__file__).resolve().parents if (p / 'FPSGAME.uproject').is_file())
_sys.path.insert(0, str(_project / 'Tools/Build'))
import ue_python_queue as _queue
_queue.require_ue_ticket(__file__)

import unreal as u

ROOT=_project;OUT=ROOT/'SourceAssets/PlayerStun20261006'
data=json.loads((OUT/'authored.json').read_text())
dest='/Game/Characters/JasonPlayer20261003/Stun20261006/Animations';name='J_M2M_Dizzy_Loop'
path=ROOT/'Content/ColdSteelData/player_body.json'
before=path.read_bytes()
cfg=json.loads(before)
ref=dest+'/'+name+'.'+name
if cfg['clips'].get('Reaction.Stun.Loop',ref)!=ref:
    raise RuntimeError('Newer stun mapping is in use. Do not reinstall this take.')
lib=u.EditorAssetLibrary
if lib.does_asset_exist(dest+'/'+name):raise RuntimeError('Refusing to overwrite saved stun loop')
mesh=u.load_asset(data['mesh']);factory=u.AnimSequenceFactory()
factory.set_editor_property('target_skeleton',mesh.skeleton);factory.set_editor_property('preview_skeletal_mesh',mesh)
clip=u.AssetToolsHelpers.get_asset_tools().create_asset(name,dest,u.AnimSequence,factory)
frames=data['frames'];ctl=clip.get_editor_property('controller')
ctl.open_bracket('Adapt Dizzy to Jason',False)
try:
    ctl.set_frame_rate(u.FrameRate(data['rate'],1),False)
    ctl.set_number_of_frames(u.FrameNumber(len(frames)-1),False)
    for j,bone in enumerate(data['names']):
        ctl.add_bone_curve(bone,False);keys=[f[j] for f in frames]
        if not ctl.set_bone_track_keys(bone,[u.Vector(*t[:3]) for t in keys],[u.Quat(*t[3:7]) for t in keys],[u.Vector(*t[7:]) for t in keys],False):
            raise RuntimeError('Cannot save bone '+bone)
finally:ctl.close_bracket(False)
clip.set_preview_skeletal_mesh(mesh);clip.set_editor_property('enable_root_motion',False)
clip.set_editor_property('force_root_lock',True);clip.set_editor_property('root_motion_root_lock',u.RootMotionRootLock.REF_POSE)
lib.set_metadata_tag(clip,'ThirdPersonSource',data['provenance'])
lib.set_metadata_tag(clip,'SourceManifest',data['source_manifest'])
lib.set_metadata_tag(clip,'AuthoringScript','SourceAssets/PlayerStun20261006/author_stun.py')
if not lib.save_loaded_asset(clip,False):raise RuntimeError('Cannot save Jason Dizzy')
receipt=dict(asset=clip.get_path_name(),duration=clip.get_play_length(),keys=len(frames),provenance=data['provenance'])
(OUT/'assets-saved.json').write_text(json.dumps(receipt,indent=2))
_sys.path.insert(0,str(ROOT/'Tools/PlayerBody'))
from config_transaction import commit
cfg['clips']['Reaction.Stun.Loop']=clip.get_path_name()
commit(path,before,cfg,owned_paths=[('clips','Reaction.Stun.Loop')],producer=__file__)
print('STUN_ASSET_SAVED '+clip.get_path_name())
