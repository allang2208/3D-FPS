"""Save authored V21_FromBaseline 3P warhammer 3-hit combo & hit-recovery AnimSequences for Jason and Kaitlin."""
import hashlib
import json
from pathlib import Path
import unreal as u

STAGE = Path('F:/FPSGAMEData/ArtProduction/WarhammerThirdPersonCombo20261128/V21_FromBaseline')
DESTS = {
    'jason': ('/Game/Characters/JasonPlayer20261003/WarhammerSevarog20261016/ComboBaselineV21/Animations', 'J_Hammer_V21_'),
    'kaitlin': ('/Game/Characters/KaitlinPlayer20261023/WarhammerComboV21/Animations', 'K_Hammer_V21_'),
}

lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
receipt_path = STAGE / 'assets-saved.json'
receipt = json.loads(receipt_path.read_text(encoding='utf-8')) if receipt_path.exists() else dict(
    version='V21_FromBaseline', complete=False, bodies={}, runtime_tested=False
)
receipt['complete'] = False

for body in ('jason', 'kaitlin'):
    src_file = STAGE / f'{body}-actions.json'
    raw = src_file.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    data = json.loads(raw)
    mesh = u.load_asset(data['mesh'])
    if not mesh:
        raise RuntimeError('Missing skeletal mesh: ' + data['mesh'])
    factory = u.AnimSequenceFactory()
    factory.set_editor_property('target_skeleton', mesh.skeleton)
    factory.set_editor_property('preview_skeletal_mesh', mesh)
    dest_folder, prefix = DESTS[body]
    saved_body = receipt['bodies'].setdefault(body, dict(mesh=mesh.get_path_name(), clips={}, source_hashes={}))
    hashes = saved_body['source_hashes']

    for label, c in data['clips'].items():
        role = 'Warhammer.FullBody.' + label
        name = prefix + label
        pkg_path = dest_folder + '/' + name
        exists = lib.does_asset_exist(pkg_path)
        if role in saved_body['clips'] and hashes.get(role) == sha and exists:
            continue
        if exists and role not in saved_body['clips']:
            raise RuntimeError('Refusing to overwrite unreceipted asset: ' + pkg_path)
        clip = u.load_asset(pkg_path) if exists else tools.create_asset(name, dest_folder, u.AnimSequence, factory)
        if not u.WeaponAnimationAuthoring.finalize_authored_animation(clip):
            raise RuntimeError('Initialize failed ' + pkg_path)

        ctl = clip.get_editor_property('controller')
        frames = c['frames']
        ctl.open_bracket('Author V21 3P warhammer combo ' + body + ' ' + label, False)
        try:
            ctl.set_frame_rate(u.FrameRate(c['rate'], 1), False)
            ctl.set_number_of_frames(u.FrameNumber(len(frames) - 1), False)
            for j, bone in enumerate(data['names']):
                ctl.add_bone_curve(bone, False)
                keys = [f[j] for f in frames]
                ok = ctl.set_bone_track_keys(
                    bone,
                    [u.Vector(*t[:3]) for t in keys],
                    [u.Quat(*t[3:7]) for t in keys],
                    [u.Vector(*t[7:]) for t in keys],
                    False,
                )
                if not ok:
                    raise RuntimeError('Could not author bone track ' + bone)
            if not u.WeaponAnimationAuthoring.finalize_authored_animation(clip):
                raise RuntimeError('Populate failed ' + pkg_path)
        finally:
            ctl.close_bracket(False)

        clip.set_preview_skeletal_mesh(mesh)
        # Lock retarget source to each body's own mesh so Kaitlin's shared-skeleton tracks are never rescaled twice!
        clip.set_retarget_source_asset(mesh)
        clip.update_retarget_source_asset_data()
        clip.set_editor_property('enable_root_motion', False)
        clip.set_editor_property('force_root_lock', True)
        clip.set_editor_property('root_motion_root_lock', u.RootMotionRootLock.REF_POSE)

        if exists:
            u.AnimationLibrary.remove_all_animation_sync_markers(clip)
        if not u.AnimationLibrary.is_valid_anim_notify_track_name(clip, 'HammerTiming'):
            u.AnimationLibrary.add_animation_notify_track(clip, 'HammerTiming')

        play_len = clip.get_play_length()
        # Omit HammerDonorClock so FPSPlayerBodyAnimInstance plays directly on ProductionBluntCombo::ClipTime / BluntChainClipTime
        for marker, fraction in [
            ('Contact', c['contact']),
            ('Release', c['release']),
            ('NativeWarhammerGrip', 0.0),
            ('NativeWarhammerContinuousGrip', 0.0),
        ]:
            u.AnimationLibrary.add_animation_sync_marker(clip, marker, float(fraction) * play_len, 'HammerTiming')

        times = [i / float(c['rate']) for i in range(len(frames))]
        for curve, values in c.get('float_curves', {}).items():
            if u.AnimationLibrary.does_curve_exist(clip, curve, u.RawCurveTrackTypes.RCT_FLOAT):
                u.AnimationLibrary.remove_curve(clip, curve, False)
            u.AnimationLibrary.add_curve(clip, curve)
            u.AnimationLibrary.add_float_curve_keys(clip, curve, times[:len(values)], values)

        for k, v in dict(
            ThirdPersonSource=data['provenance'],
            SourceAnimation=c['source'],
            AuthoringScript=data['authoring_script'],
            IdleAnchor=data['idle_asset'],
            AuthorRevision='WarhammerThirdPersonCombo20261128_V21_FromBaseline',
        ).items():
            lib.set_metadata_tag(clip, k, str(v))

        if not u.WeaponAnimationAuthoring.finalize_authored_animation(clip):
            raise RuntimeError('Finalize failed ' + pkg_path)
        if not lib.save_loaded_asset(clip, False):
            raise RuntimeError('Save failed ' + pkg_path)

        saved_body['clips'][role] = clip.get_path_name()
        hashes[role] = sha
        receipt_path.write_text(json.dumps(receipt, indent=2), encoding='utf-8')
        print('WARHAMMER_V21_SAVED ' + body + ' ' + role + ' -> ' + clip.get_path_name(), flush=True)

receipt['complete'] = True
receipt_path.write_text(json.dumps(receipt, indent=2), encoding='utf-8')
print('WARHAMMER_V21_SAVE_COMPLETE', flush=True)
