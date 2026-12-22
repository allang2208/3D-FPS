"""Headless UE 5.8 post-integration verification for DW715_BasiliskFull_20261221 GameR2."""
import json
from pathlib import Path
import unreal as u

work = Path('d:/FPS3D/FPSGAME/Work/DW715_BasiliskFull_20261221/GameR2')
work.mkdir(exist_ok=True, parents=True)

errors = []
sk_dw = u.load_asset('/Game/Weapons/DanWesson715/Chrome20260914/SK_DW715_Manny')
sk_rsh = u.load_asset('/Game/Weapons/RSH12/Native71520261003/single/SK_RSH12_Manny')
if not sk_dw or not sk_rsh:
    errors.append('Missing SK_DW715_Manny or SK_RSH12_Manny')
elif sk_dw.skeleton != sk_rsh.skeleton:
    errors.append('Skeleton mismatch DW715 vs RSH12')

a_idle = u.load_asset('/Game/Weapons/DanWesson715/BasiliskFullR1/Animations/A_DW715_idle')
a_speed = u.load_asset('/Game/Weapons/DanWesson715/BasiliskFullR1/Animations/A_DW715_speed_cod')
a_inspect = u.load_asset('/Game/Weapons/DanWesson715/BasiliskFullR1/Animations/A_DW715_inspect')
a_draw_first = u.load_asset('/Game/Weapons/DanWesson715/BasiliskR2/Animations/A_DW715_draw_first')
a_old_speed = u.load_asset('/Game/Weapons/DanWesson715/PalmClearance20260915/Animations/A_DW715_speed_0')

for name, obj in [
    ('A_DW715_idle', a_idle),
    ('A_DW715_speed_cod', a_speed),
    ('A_DW715_inspect', a_inspect),
    ('A_DW715_draw_first', a_draw_first),
    ('A_DW715_speed_0 (preserved)', a_old_speed),
]:
    if not obj:
        errors.append(f'Missing anim: {name}')
    else:
        if sk_dw and obj.get_skeleton() != sk_dw.skeleton:
            errors.append(f'Skeleton mismatch on {name}')
        if obj.get_editor_property('enable_root_motion'):
            errors.append(f'Root motion enabled on {name}')

speed_cues = ['Raise', 'Open', 'Eject', 'LoadAlign', 'LoadSeat', 'Withdraw', 'Close']
sound_info = {}
for cue in speed_cues:
    p = f'/Game/Weapons/DanWesson715/BasiliskFullR1/Audio/S_DW715_SpeedCOD_{cue}'
    s = u.load_asset(p)
    if not s:
        errors.append(f'Missing sound: {p}')
        continue
    dur = round(float(s.get_editor_property('duration')), 4)
    if dur <= 0.05:
        errors.append(f'Zero/short duration on {cue}: {dur}')
    sound_info[cue] = dur

# Preserved RSH12 profiles check
for prof in [
    '/Game/Weapons/RSH12/Native71520261003/Profiles/DA_RSH12_base',
    '/Game/Weapons/RSH12/Foregrips20261004/Profiles/DA_RSH12_vertical',
    '/Game/Weapons/RSH12/Foregrips20261004/Profiles/DA_RSH12_canted',
    '/Game/Weapons/RSH12/Foregrips20261004/Profiles/DA_RSH12_angled',
    '/Game/Weapons/RSH12/Foregrips20261004/Profiles/DA_RSH12_prism',
]:
    if not u.load_asset(prof):
        errors.append(f'Missing RSH12 profile: {prof}')


def bone_cs(seq, t, bone_chain):
    """Evaluate component-space transform by chaining parent->child local poses at time t."""
    poses = u.AnimationLibrary.get_bone_poses_for_time(seq, bone_chain, float(t), False)
    out = {}
    acc = u.Transform()
    for b, x in zip(bone_chain, poses):
        acc = x * acc
        out[b] = acc
    return out


# Verify crane LEFT swing (in WPN_root local frame, WPN_Cylinder opens to X > +2.0 cm, NOT negative!)
gun_to_cyl = ['WPN_Crane', 'WPN_Cylinder']
crane_checks = {}
for label, seq, t_open in [
    ('speed_cod_open', a_speed, 0.55),
    ('speed_cod_closed', a_speed, 2.95),
    ('draw_first_open', a_draw_first, 0.17),
    ('inspect_open', a_inspect, 5.17),
]:
    if not seq:
        continue
    p_ref = u.AnimationLibrary.get_bone_poses_for_time(a_idle, gun_to_cyl, 0.0, False)
    p_cur = u.AnimationLibrary.get_bone_poses_for_time(seq, gun_to_cyl, t_open, False)
    # WPN_Cylinder in WPN_root frame = cyl_local * crane_local
    c_ref = p_ref[1] * p_ref[0]
    c_cur = p_cur[1] * p_cur[0]
    d = (c_cur.translation - c_ref.translation) * 100.0
    crane_checks[label] = [round(float(d.x), 3), round(float(d.y), 3), round(float(d.z), 3)]
    # In UE SK_DW715_Manny space, check sign matches speed_cod_open!

# Verify WPN_Loader, WPN_Case_0, WPN_Round_0 scale tracks on A_DW715_speed_cod
scale_checks = {}
if a_speed:
    dur_sp = float(a_speed.get_play_length())
    for t_s in [0.00, 0.77, 1.10, 1.83, 2.1667, 2.90, dur_sp]:
        ps = u.AnimationLibrary.get_bone_poses_for_time(a_speed, ['WPN_Loader', 'WPN_Case_0', 'WPN_Round_0'], min(t_s, dur_sp), False)
        scale_checks[f'{t_s:.2f}s'] = {
            'loader': round(float(ps[0].scale3d.x), 4),
            'case0': round(float(ps[1].scale3d.x), 4),
            'round0': round(float(ps[2].scale3d.x), 4),
        }
    if scale_checks['0.00s']['loader'] > 0.01 or scale_checks['3.67s']['loader'] > 0.01:
        errors.append('WPN_Loader visible at start or end of speed_cod!')
    if scale_checks['1.83s']['loader'] < 0.99 or scale_checks['2.17s']['loader'] < 0.99:
        errors.append('WPN_Loader hidden during align/seat of speed_cod!')
    if scale_checks['0.00s']['case0'] < 0.99 or scale_checks['0.77s']['case0'] < 0.99 or scale_checks['2.17s']['case0'] < 0.99:
        errors.append('WPN_Case_0 unexpectedly scaled down during active cartridge phase!')
    if scale_checks['0.00s']['round0'] < 0.99 or scale_checks['0.77s']['round0'] < 0.99 or scale_checks['2.17s']['round0'] < 0.99:
        errors.append('WPN_Round_0 unexpectedly scaled down during active cartridge phase!')

# Verify frame-0 & end seam of A_DW715_speed_cod against A_DW715_idle
seams = {}
if a_idle and a_speed:
    check_bones = ['WPN_root', 'hand_l', 'hand_r', 'lowerarm_l', 'lowerarm_r']
    dur_sp = float(a_speed.get_play_length())
    for lbl, ta, tb in [('idle[0] vs speed_cod[0]', 0.0, 0.0), ('idle[0] vs speed_cod[-1]', 0.0, dur_sp)]:
        pa = u.AnimationLibrary.get_bone_poses_for_time(a_idle, check_bones, ta, False)
        pb = u.AnimationLibrary.get_bone_poses_for_time(a_speed, check_bones, tb, False)
        max_d = max(float((xa.translation - xb.translation).length()) for xa, xb in zip(pa, pb))
        seams[lbl] = round(max_d, 4)
        if max_d > 0.05:
            errors.append(f'Seam too large on {lbl}: {max_d:.4f} cm')

    # Print exact UE local-space OldSeatInCyl at t_seat = 2.1667s for RSh-12 FRevolverBasiliskFit contract!
    p_seat = u.AnimationLibrary.get_bone_poses_for_time(a_speed, ['WPN_Crane', 'WPN_Cylinder', 'WPN_Loader'], 2.1667, False)
    cyl_in_gun = p_seat[1] * p_seat[0]
    ldr_in_gun = p_seat[2]
    ldr_in_cyl = u.MathLibrary.make_relative_transform(ldr_in_gun, cyl_in_gun)
    seat_contract = dict(
        t_cm=[round(float(ldr_in_cyl.translation.x * 100.0), 4), round(float(ldr_in_cyl.translation.y * 100.0), 4), round(float(ldr_in_cyl.translation.z * 100.0), 4)],
        q=[round(float(ldr_in_cyl.rotation.x), 6), round(float(ldr_in_cyl.rotation.y), 6), round(float(ldr_in_cyl.rotation.z), 6), round(float(ldr_in_cyl.rotation.w), 6)],
    )
else:
    seat_contract = {}

# Verify all 3 clips swing cylinder in the SAME direction (delta dot > 0 and > 2.5 cm)
if all(k in crane_checks for k in ('speed_cod_open', 'draw_first_open', 'inspect_open')):
    v_sp = crane_checks['speed_cod_open']
    for k in ('draw_first_open', 'inspect_open'):
        v_o = crane_checks[k]
        dot = v_sp[0] * v_o[0] + v_sp[1] * v_o[1] + v_sp[2] * v_o[2]
        if dot < 4.0:
            errors.append(f'Crane swing mismatch on {k}: {v_o} vs speed_cod {v_sp}')

report = dict(
    ok=(len(errors) == 0),
    clips={
        'speed_cod': round(float(a_speed.get_play_length()), 4) if a_speed else 0.0,
        'inspect': round(float(a_inspect.get_play_length()), 4) if a_inspect else 0.0,
        'draw_first': round(float(a_draw_first.get_play_length()), 4) if a_draw_first else 0.0,
    },
    sounds=sound_info,
    crane_delta_cm=crane_checks,
    scale_checks=scale_checks,
    seams_cm=seams,
    ue_seat_ldr_in_cyl=seat_contract,
    errors=errors,
)
(work / 'verify_ue.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf8')
print('VERIFY_UE_R2_RESULT', json.dumps(report, ensure_ascii=False), flush=True)
if errors:
    raise RuntimeError('Verification failed: ' + '; '.join(errors))
