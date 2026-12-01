"""Import the 6 authored one-handed Kukri/Hatchet guard clips into /Game/Weapons/Kukri20261020/Animations/.

Clips imported:
  * A_Kukri_Guard          (2.00 s: 0.20 s oblique raise + 1.80 s breathing hold)
  * A_Kukri_GuardHit       (0.32 s: single-hand impact recoil)
  * A_Kukri_GuardBreak     (1.50 s: single-hand guard break)
  * A_Kukri_DualGuard      (2.00 s: 0.20 s X-cross raise + 1.80 s breathing hold)
  * A_Kukri_DualGuardHit   (0.34 s: dual-wield scissor impact recoil)
  * A_Kukri_DualGuardBreak (1.50 s: dual-wield guard break)

Run via UnrealEditor-Cmd (while UE Editor GUI is closed):
  "E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" ^
    D:/FPS3D/FPSGAME/FPSGAME.uproject -run=pythonscript ^
    -script=D:/FPS3D/FPSGAME/SourceAssets/KukriGuard20261127/import_kukri_guard.py -unattended -nosplash -NullRHI
"""
import json
from pathlib import Path
import unreal as u

P = Path(r"D:\FPS3D\FPSGAME\SourceAssets\KukriGuard20261127")
RECEIPT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\KukriGuard20261127")
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)

DEST = '/Game/Weapons/Kukri20261020/Animations'
ARMS = '/Game/Weapons/FrostCrystalSword20260915/Modules20260915/SK_FrostSword_Arms'
SKELETON = '/Game/Weapons/AzureRunesword20260913/SK_AzureRunesword_Manny_Skeleton'
REVISION = 'KukriGuard20261127-R1'
CLIPS = ['Guard', 'GuardHit', 'GuardBreak', 'DualGuard', 'DualGuardHit', 'DualGuardBreak']

A = u.AssetToolsHelpers.get_asset_tools()
L = u.EditorAssetLibrary

arms = u.load_asset(ARMS)
skeleton = u.load_asset(SKELETON)
if not arms or not skeleton:
    raise RuntimeError('Shared sword arms or skeleton missing')

dirty = {str(p.get_path_name()) for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
receipt = dict(revision=REVISION, complete=False, animations={}, assets=[])

for clip in CLIPS:
    src = P / 'Clips' / (clip + '.json')
    data = json.loads(src.read_text('utf-8'))
    name = 'A_Kukri_' + clip
    path = DEST + '/' + name
    if path in dirty:
        raise RuntimeError('Preserving unsaved edits: ' + path)
    seq = u.load_asset(path)
    if not seq:
        factory = u.AnimSequenceFactory()
        factory.set_editor_property('target_skeleton', skeleton)
        factory.set_editor_property('preview_skeletal_mesh', arms)
        seq = A.create_asset(name, DEST, u.AnimSequence, factory)
        if not seq:
            raise RuntimeError('Cannot create ' + path)
    authored_rate = u.FrameRate(numerator=data['fps'], denominator=1)
    seq.get_editor_property('platform_target_frame_rate').set_editor_property('default', authored_rate)
    controller = seq.get_editor_property('controller')
    if controller is None:
        controller = u.AnimDataController()
        controller.set_model(seq.get_editor_property('data_model_interface'))
    frames = data['frames']
    controller.open_bracket('KukriGuard ' + clip, False)
    try:
        controller.remove_all_bone_tracks(False)
        controller.set_frame_rate(authored_rate, False)
        controller.set_number_of_frames(u.FrameNumber(value=len(frames) - 1), False)
        for bone in data['bones']:
            if not controller.add_bone_curve(bone, False):
                raise RuntimeError('Cannot add bone ' + bone)
            keys = [f[bone] for f in frames]
            ok = controller.set_bone_track_keys(
                bone,
                [u.Vector(*k[0]) for k in keys],
                [u.Quat(k[1][1], k[1][2], k[1][3], k[1][0]) for k in keys],
                [u.Vector(*k[2]) for k in keys],
                False,
            )
            if not ok:
                raise RuntimeError('Cannot key ' + bone)
    finally:
        controller.close_bracket(False)
    seq.set_preview_skeletal_mesh(arms)
    seq.set_editor_property('enable_root_motion', False)
    seq.set_editor_property('force_root_lock', False)
    L.set_metadata_tag(seq, 'Kukri.AuthorSource', str(src))
    L.set_metadata_tag(seq, 'Kukri.Revision', REVISION)
    if not u.WeaponAnimationAuthoring.finalize_authored_animation(seq):
        raise RuntimeError('Cannot finalize ' + path)
    if not L.save_loaded_asset(seq, False):
        raise RuntimeError('Cannot save ' + path)
    # Readback verify saved asset
    reloaded = u.load_asset(path)
    if not reloaded or abs(reloaded.get_play_length() - (len(frames) - 1) / data['fps']) > 0.01:
        raise RuntimeError('Readback verification failed: ' + path)
    receipt['assets'].append(path)
    receipt['animations'][path] = dict(
        frames=len(frames),
        fps=data['fps'],
        seconds=(len(frames) - 1) / data['fps'],
        play_length=reloaded.get_play_length(),
        hold_start=data.get('hold_start', 0.0),
        loop=data['loop'],
    )
    u.log('KUKRI_GUARD_ANIM_SAVED %s %.3f s' % (path, reloaded.get_play_length()))

receipt['complete'] = True
(RECEIPT_DIR / 'import_receipt.json').write_text(json.dumps(receipt, indent=2), encoding='utf-8')
u.log('KUKRI_GUARD_IMPORT_COMPLETE assets=%d' % len(receipt['assets']))
