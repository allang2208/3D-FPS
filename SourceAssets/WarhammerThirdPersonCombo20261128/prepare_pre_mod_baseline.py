"""Extract exact 342-bone source frames, curves, and sync markers of the 6 pre-modification warhammer combo assets."""
import json
from pathlib import Path
import unreal as u

ROOT = Path('D:/FPS3D/FPSGAME')
STAGE = Path('F:/FPSGAMEData/ArtProduction/WarhammerThirdPersonCombo20261128/V21_FromBaseline')
STAGE.mkdir(parents=True, exist_ok=True)
cfg = json.loads((ROOT / 'Content/ColdSteelData/player_body.json').read_text(encoding='utf-8-sig'))

BASELINE = {
    'jason': {
        'mesh': cfg['body_mesh'],
        'idle': cfg['clips']['Warhammer.Idle'],
        'clips': {
            'Slash1': '/Game/Characters/JasonPlayer20261003/WarhammerSevarog20261016/NaturalComboV17/Animations/J_Hammer_Natural_Slash1.J_Hammer_Natural_Slash1',
            'Slash2': '/Game/Characters/JasonPlayer20261003/WarhammerSevarog20261016/NaturalComboV17/Animations/J_Hammer_Natural_Slash2.J_Hammer_Natural_Slash2',
            'Slash3': '/Game/Characters/JasonPlayer20261003/WarhammerSevarog20261016/Slash3AlignmentV18/Animations/J_Hammer_Aligned_Slash3.J_Hammer_Aligned_Slash3',
        },
    },
    'kaitlin': {
        'mesh': cfg['body_variants']['kaitlin']['body_mesh'],
        'idle': cfg['body_variants']['kaitlin']['clips']['Warhammer.Idle'],
        'clips': {
            'Slash1': '/Game/Characters/KaitlinPlayer20261023/WeaponContacts20261024/Animations/KGrip_548af5a2b51b96d2_Warhammer_FullBody_Slash1.KGrip_548af5a2b51b96d2_Warhammer_FullBody_Slash1',
            'Slash2': '/Game/Characters/KaitlinPlayer20261023/WeaponContacts20261024/Animations/KGrip_15ca303c1c2d1702_Warhammer_FullBody_Slash2.KGrip_15ca303c1c2d1702_Warhammer_FullBody_Slash2',
            'Slash3': '/Game/Characters/KaitlinPlayer20261023/WeaponContacts20261024/Animations/KGrip_442b5debaf8bade6_Warhammer_FullBody_Slash3.KGrip_442b5debaf8bade6_Warhammer_FullBody_Slash3',
        },
    },
}


def pack(t):
    return [
        t.translation.x, t.translation.y, t.translation.z,
        t.rotation.x, t.rotation.y, t.rotation.z, t.rotation.w,
        t.scale3d.x, t.scale3d.y, t.scale3d.z,
    ]


out = {'bodies': {}}
for body, spec in BASELINE.items():
    mesh = u.load_asset(spec['mesh'])
    ref = mesh.skeleton.get_reference_pose()
    names = [str(n) for n in u.AnimPoseExtensions.get_bone_names(ref)]
    comp = u.SkeletalMeshComponent()
    comp.set_skeletal_mesh_asset(mesh)
    parents = [names.index(str(comp.get_parent_bone(n))) if str(comp.get_parent_bone(n)) in names else -1 for n in names]

    opt = u.AnimPoseEvaluationOptions()
    opt.optional_skeletal_mesh = mesh
    opt.evaluation_type = u.AnimDataEvalType.SOURCE

    idle_seq = u.load_asset(spec['idle'])
    idle_pose = u.AnimPoseExtensions.get_anim_pose_at_time(idle_seq, 0.0, opt)

    b_entry = dict(
        mesh=mesh.get_path_name(),
        skeleton=mesh.skeleton.get_path_name(),
        names=names,
        parents=parents,
        reference=[pack(u.AnimPoseExtensions.get_bone_pose(ref, n, u.AnimPoseSpaces.LOCAL)) for n in names],
        reference_world=[pack(u.AnimPoseExtensions.get_bone_pose(ref, n, u.AnimPoseSpaces.WORLD)) for n in names],
        idle=[pack(u.AnimPoseExtensions.get_bone_pose(idle_pose, n, u.AnimPoseSpaces.LOCAL)) for n in names],
        idle_world=[pack(u.AnimPoseExtensions.get_bone_pose(idle_pose, n, u.AnimPoseSpaces.WORLD)) for n in names],
        idle_asset=idle_seq.get_path_name(),
        clips={},
    )

    for cname, cpath in spec['clips'].items():
        seq = u.load_asset(cpath)
        play_len = float(seq.get_play_length())
        num_frames = int(u.AnimationLibrary.get_num_frames(seq))
        rate = round((num_frames - 1) / max(play_len, 1e-6))
        frames = []
        for fi in range(num_frames):
            t_s = min(play_len, fi / float(rate))
            p = u.AnimPoseExtensions.get_anim_pose_at_time(seq, t_s, opt)
            frames.append([pack(u.AnimPoseExtensions.get_bone_pose(p, n, u.AnimPoseSpaces.LOCAL)) for n in names])

        markers = []
        if hasattr(u.AnimationLibrary, 'get_animation_sync_markers'):
            for m in u.AnimationLibrary.get_animation_sync_markers(seq):
                markers.append({'name': str(m.marker_name), 'time': float(m.time)})
        curves = {}
        for cv in ('HammerHipX', 'HammerHipY', 'HammerHipZ'):
            if u.AnimationLibrary.does_curve_exist(seq, cv, u.RawCurveTrackTypes.RCT_FLOAT):
                ts, vs = u.AnimationLibrary.get_float_keys(seq, cv)
                curves[cv] = [list(ts), list(vs)]

        b_entry['clips'][cname] = dict(
            asset=seq.get_path_name(),
            play_length=play_len,
            rate=rate,
            num_frames=num_frames,
            markers=markers,
            curves=curves,
            frames=frames,
        )
        print(f'BASELINE_CLIP_EXTRACTED {body} {cname} frames={num_frames} len={play_len:.4f} markers={markers}', flush=True)

    out['bodies'][body] = b_entry

out_path = STAGE / 'baseline-clips.json'
out_path.write_text(json.dumps(out, separators=(',', ':')), encoding='utf-8')
print('BASELINE_EXTRACT_COMPLETE ' + str(out_path), flush=True)
