"""Headless UE 5.8 post-integration verification for DW715_BasiliskFull_20261221 GameR3."""
import json
from pathlib import Path
import unreal as u

work = Path('d:/FPS3D/FPSGAME/Work/DW715_BasiliskFull_20261221/GameR3')
work.mkdir(exist_ok=True, parents=True)

errors = []
sk_dw = u.load_asset('/Game/Weapons/DanWesson715/Chrome20260914/SK_DW715_Manny')
sk_rsh = u.load_asset('/Game/Weapons/RSH12/Native71520261003/single/SK_RSH12_Manny')
bc_vm = u.load_asset('/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel')
if not sk_dw or not sk_rsh:
    errors.append('Missing SK_DW715_Manny or SK_RSH12_Manny')
elif sk_dw.skeleton != sk_rsh.skeleton:
    errors.append('Skeleton mismatch DW715 vs RSH12')

a_idle = u.load_asset('/Game/Weapons/DanWesson715/BasiliskFullR1/Animations/A_DW715_idle')
a_speed = u.load_asset('/Game/Weapons/DanWesson715/BasiliskFullR1/Animations/A_DW715_speed_cod')
if not a_idle or not a_speed:
    errors.append('Missing A_DW715_idle or A_DW715_speed_cod')


def single_cod_round_dur(count, idx):
    table = (
        (0.72,),
        (0.74, 0.69),
        (0.74, 0.66, 0.70),
        (0.75, 0.67, 0.65, 0.71),
        (0.76, 0.67, 0.64, 0.67, 0.71),
        (0.76, 0.67, 0.64, 0.66, 0.69, 0.72),
    )
    c = max(1, min(6, count))
    i = max(0, min(c - 1, idx))
    return table[c - 1][i]


def single_cod_duration(count, empty):
    t = 0.94 if empty else 0.78
    for i in range(count):
        t += single_cod_round_dur(count, i)
    return t + 0.04 + 0.84


# 1. Verify all 21 A_DW715_single_cod_{S}_{C} clips
check_bones = ['WPN_root', 'hand_l', 'hand_r', 'lowerarm_l', 'lowerarm_r']
idle_p0 = u.AnimationLibrary.get_bone_poses_for_time(a_idle, check_bones, 0.0, False) if a_idle else None
clip_info = {}
loaded_clips = {}
max_start_seam = 0.0
max_end_seam = 0.0

for s in range(6):
    for c in range(1, 7 - s):
        name = f'A_DW715_single_cod_{s}_{c}'
        path = f'/Game/Weapons/DanWesson715/BasiliskFullR1/Animations/{name}'
        seq = u.load_asset(path)
        if not seq:
            errors.append(f'Missing anim: {path}')
            continue
        loaded_clips[(s, c)] = seq
        if sk_dw and seq.get_skeleton() != sk_dw.skeleton:
            errors.append(f'Skeleton mismatch on {name}')
        if seq.get_editor_property('enable_root_motion'):
            errors.append(f'Root motion enabled on {name}')
        if bc_vm and seq.get_editor_property('bone_compression_settings') != bc_vm:
            errors.append(f'Wrong bone compression on {name}')
        dur = float(seq.get_play_length())
        exp_dur = single_cod_duration(c, s == 0)
        if abs(dur - exp_dur) > 0.015:
            errors.append(f'Duration mismatch on {name}: got {dur:.4f}s expected {exp_dur:.4f}s')
        seam0 = seam1 = 0.0
        if idle_p0:
            p0 = u.AnimationLibrary.get_bone_poses_for_time(seq, check_bones, 0.0, False)
            p1 = u.AnimationLibrary.get_bone_poses_for_time(seq, check_bones, dur, False)
            seam0 = max(float((xa.translation - xb.translation).length()) for xa, xb in zip(idle_p0, p0))
            seam1 = max(float((xa.translation - xb.translation).length()) for xa, xb in zip(idle_p0, p1))
            max_start_seam = max(max_start_seam, seam0)
            max_end_seam = max(max_end_seam, seam1)
            if seam0 > 0.05:
                errors.append(f'Start seam too large on {name}: {seam0:.4f} cm')
            if seam1 > 0.05:
                errors.append(f'End seam too large on {name}: {seam1:.4f} cm')
        for cname in ('DW715_Index_Seat', 'DW715_Index_Press', 'DW715_Index_Cocked'):
            if not u.AnimationLibrary.does_curve_exist(seq, cname, u.RawCurveTrackTypes.RCT_FLOAT):
                errors.append(f'Missing float curve {cname} on {name}')
        clip_info[name] = dict(dur=round(dur, 4), exp=round(exp_dur, 4), seam0_cm=round(seam0, 4), seam1_cm=round(seam1, 4))

# 2. Verify all 10 S_DW715_SingleCOD_* sounds
single_cues = [
    'RaisePartial', 'OpenPartial', 'EjectPartial',
    'BulletIn_01', 'BulletIn_02', 'BulletIn_03', 'BulletIn_04',
    'Ratchet_01', 'Ratchet_02', 'CloseEnd',
]
sound_info = {}
for cue in single_cues:
    p = f'/Game/Weapons/DanWesson715/BasiliskFullR1/Audio/S_DW715_SingleCOD_{cue}'
    snd = u.load_asset(p)
    if not snd:
        errors.append(f'Missing sound: {p}')
        continue
    dur = round(float(snd.get_editor_property('duration')), 4)
    if dur <= 0.05:
        errors.append(f'Zero/short duration on {cue}: {dur}')
    sound_info[cue] = dur

# 3. Verify crane LEFT swing matches A_DW715_speed_cod on empty (0_6) and partial (3_3)
gun_to_cyl = ['WPN_Crane', 'WPN_Cylinder']
crane_checks = {}
a_0_6 = loaded_clips.get((0, 6))
a_3_3 = loaded_clips.get((3, 3))
if a_idle:
    p_ref = u.AnimationLibrary.get_bone_poses_for_time(a_idle, gun_to_cyl, 0.0, False)
    c_ref = p_ref[1] * p_ref[0]
    for label, seq, t_open in [
        ('speed_cod_open', a_speed, 0.55),
        ('single_0_6_open', a_0_6, 0.55),
        ('single_3_3_open', a_3_3, 0.50),
    ]:
        if not seq:
            continue
        p_cur = u.AnimationLibrary.get_bone_poses_for_time(seq, gun_to_cyl, t_open, False)
        c_cur = p_cur[1] * p_cur[0]
        d = (c_cur.translation - c_ref.translation) * 100.0
        crane_checks[label] = [round(float(d.x), 3), round(float(d.y), 3), round(float(d.z), 3)]
    if all(k in crane_checks for k in ('speed_cod_open', 'single_0_6_open', 'single_3_3_open')):
        v_sp = crane_checks['speed_cod_open']
        for k in ('single_0_6_open', 'single_3_3_open'):
            v_o = crane_checks[k]
            dot = v_sp[0] * v_o[0] + v_sp[1] * v_o[1] + v_sp[2] * v_o[2]
            if dot < 4.0:
                errors.append(f'Crane swing mismatch on {k}: {v_o} vs speed_cod {v_sp}')

# 4. Verify shell-drop handoff scale & bore-extraction contract on 0_6 and 3_3
shell_checks = {}
case_bones = [f'WPN_Case_{i}' for i in range(6)]
round_bones = [f'WPN_Round_{i}' for i in range(6)]
idle_cases = u.AnimationLibrary.get_bone_poses_for_time(a_idle, case_bones, 0.0, False) if a_idle else None


def check_case_state(seq, t):
    dur = float(seq.get_play_length())
    tc = min(float(t), dur)
    pc = u.AnimationLibrary.get_bone_poses_for_time(seq, case_bones, tc, False)
    pr = u.AnimationLibrary.get_bone_poses_for_time(seq, round_bones, tc, False)
    pl = u.AnimationLibrary.get_bone_poses_for_time(seq, ['WPN_Loader'], tc, False)[0]
    slides = [
        round(float((pc[i].translation - idle_cases[i].translation).length()) * 100.0, 3) if idle_cases else 0.0
        for i in range(6)
    ]
    return dict(
        loader_s=round(float(pl.scale3d.x), 4),
        case_s=[round(float(x.scale3d.x), 4) for x in pc],
        round_s=[round(float(x.scale3d.x), 4) for x in pr],
        case_slide_cm=slides,
    )


if a_0_6:
    s_ej = check_case_state(a_0_6, 0.80)
    s_post = check_case_state(a_0_6, 0.86)
    s_end = check_case_state(a_0_6, float(a_0_6.get_play_length()))
    shell_checks['0_6_at_0.80'] = s_ej
    shell_checks['0_6_at_0.86'] = s_post
    shell_checks['0_6_at_end'] = s_end
    if s_ej['loader_s'] > 0.01:
        errors.append(f'WPN_Loader visible in 0_6: {s_ej["loader_s"]}')
    if any(v < 0.99 for v in s_ej['case_s']):
        errors.append(f'0_6 spent cases hidden too early at 0.80s: {s_ej["case_s"]}')
    if any(v < 2.5 for v in s_ej['case_slide_cm']):
        errors.append(f'0_6 spent cases did not slide out cleanly at 0.80s: {s_ej["case_slide_cm"]}')
    if any(v > 0.01 for v in s_ej['round_s']):
        errors.append(f'0_6 live rounds unexpectedly visible at 0.80s: {s_ej["round_s"]}')
    if any(v > 0.01 for v in s_post['case_s']):
        errors.append(f'0_6 spent cases still visible post-handoff at 0.86s: {s_post["case_s"]}')
    if any(v < 0.99 for v in s_end['case_s']) or any(v < 0.99 for v in s_end['round_s']):
        errors.append(f'0_6 cartridges incomplete at clip end: {s_end}')

if a_3_3:
    s_ej = check_case_state(a_3_3, 0.68)
    s_post = check_case_state(a_3_3, 0.74)
    s_end = check_case_state(a_3_3, float(a_3_3.get_play_length()))
    shell_checks['3_3_at_0.68'] = s_ej
    shell_checks['3_3_at_0.74'] = s_post
    shell_checks['3_3_at_end'] = s_end
    if any(s_ej['case_s'][i] < 0.99 or s_ej['round_s'][i] < 0.99 or s_ej['case_slide_cm'][i] > 0.25 for i in range(3)):
        errors.append(f'3_3 retained live rounds disturbed at 0.68s: {s_ej}')
    if any(s_ej['case_s'][i] < 0.99 or s_ej['round_s'][i] > 0.01 or s_ej['case_slide_cm'][i] < 2.2 for i in range(3, 6)):
        errors.append(f'3_3 spent cases did not extract cleanly at 0.68s: {s_ej}')
    if any(s_post['case_s'][i] < 0.99 or s_post['round_s'][i] < 0.99 for i in range(3)):
        errors.append(f'3_3 retained live rounds disappeared at 0.74s: {s_post}')
    if any(s_post['case_s'][i] > 0.01 for i in range(3, 6)):
        errors.append(f'3_3 spent cases still visible post-handoff at 0.74s: {s_post}')
    if any(v < 0.99 for v in s_end['case_s']) or any(v < 0.99 for v in s_end['round_s']):
        errors.append(f'3_3 cartridges incomplete at clip end: {s_end}')

# 5. Verify preserved legacy single-round clips, speedloader, and all 5 RSh-12 grip profiles
preserved_ok = 0
for s in range(6):
    for c in range(1, 7 - s):
        root = 'PalmClearance20260915' if s == 0 else 'LeftRecovery20260914'
        lp = f'/Game/Weapons/DanWesson715/{root}/Animations/A_DW715_single_{s}_{c}'
        if not u.load_asset(lp):
            errors.append(f'Legacy single anim missing: {lp}')
        else:
            preserved_ok += 1

for prof in [
    '/Game/Weapons/RSH12/Native71520261003/Profiles/DA_RSH12_base',
    '/Game/Weapons/RSH12/Foregrips20261004/Profiles/DA_RSH12_vertical',
    '/Game/Weapons/RSH12/Foregrips20261004/Profiles/DA_RSH12_canted',
    '/Game/Weapons/RSH12/Foregrips20261004/Profiles/DA_RSH12_angled',
    '/Game/Weapons/RSH12/Foregrips20261004/Profiles/DA_RSH12_prism',
]:
    if not u.load_asset(prof):
        errors.append(f'Missing RSH12 profile: {prof}')

report = dict(
    ok=(len(errors) == 0),
    clips_count=len(clip_info),
    sounds_count=len(sound_info),
    preserved_legacy_single_count=preserved_ok,
    max_start_seam_cm=round(max_start_seam, 4),
    max_end_seam_cm=round(max_end_seam, 4),
    crane_delta_cm=crane_checks,
    shell_checks=shell_checks,
    sounds=sound_info,
    clips=clip_info,
    errors=errors,
)
(work / 'verify_ue.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf8')
print(
    'VERIFY_UE_R3_DONE',
    'ok=', report['ok'],
    'clips=', len(clip_info),
    'sounds=', len(sound_info),
    'legacy=', preserved_ok,
    'max_seam=', (round(max_start_seam, 4), round(max_end_seam, 4)),
    'errors=', len(errors),
    flush=True,
)
if errors:
    for e in errors:
        print('VERIFY_ERR:', e, flush=True)
    raise SystemExit(2)
