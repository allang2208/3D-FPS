"""Headless UE 5.8 post-integration verification for DW715_BasiliskFull_20261221 Game R1."""
import json
import math
from pathlib import Path
import unreal as u

work = Path('d:/FPS3D/FPSGAME/Work/DW715_BasiliskFull_20261221/GameR1')
work.mkdir(exist_ok=True, parents=True)

full_clips = [
    'idle', 'aim_idle', 'ads_in', 'ads_out', 'fire', 'fire_ads',
    'inspect', 'inspect_empty',
    'walk_loop', 'jog_loop', 'jog_out',
    'sprint_in', 'sprint_loop', 'sprint_out',
    'super_sprint_in', 'super_sprint_loop', 'super_sprint_out',
    'jump', 'freefall_loop', 'jump_land',
]
full_sounds = ['AdsUp', 'AdsDown', 'Inspect', 'InspectEmpty']
r2_clips = ['draw_first', 'draw', 'holster', 'charge_hip', 'charge_ads', 'melee_miss_01', 'melee_hit_01']
preserved = [
    '/Game/Weapons/DanWesson715/PalmClearance20260915/Animations/A_DW715_speed_0',
    '/Game/Weapons/DanWesson715/PalmClearance20260915/Animations/A_DW715_single_0_6',
    '/Game/Weapons/DanWesson715/Upgrade20260914/Animations/A_DW715_idle',
    '/Game/Weapons/DanWesson715/RecordedAudio20260914/S_DW715_Fire_Recorded',
    '/Game/Weapons/RSH12/DoubleAction20261003/Audio/S_RSH12_Fire',
    '/Game/Weapons/RSH12/Native71520261003/single/SK_RSH12_Manny',
    '/Game/Weapons/RSH12/Native71520261003/Profiles/DA_RSH12_base',
    '/Game/Weapons/RSH12/Foregrips20261004/Profiles/DA_RSH12_vertical',
    '/Game/Weapons/RSH12/Foregrips20261004/Profiles/DA_RSH12_canted',
    '/Game/Weapons/RSH12/Foregrips20261004/Profiles/DA_RSH12_angled',
    '/Game/Weapons/RSH12/Foregrips20261004/Profiles/DA_RSH12_prism',
]

errors = []
sk_dw = u.load_asset('/Game/Weapons/DanWesson715/Chrome20260914/SK_DW715_Manny')
sk_rsh = u.load_asset('/Game/Weapons/RSH12/Native71520261003/single/SK_RSH12_Manny')
if not sk_dw or not sk_rsh:
    errors.append('Missing SK_DW715_Manny or SK_RSH12_Manny')
elif sk_dw.skeleton != sk_rsh.skeleton:
    errors.append(f'Skeleton mismatch DW715 vs RSH12: {sk_dw.skeleton} vs {sk_rsh.skeleton}')

clip_info = {}
for name in full_clips:
    p = f'/Game/Weapons/DanWesson715/BasiliskFullR1/Animations/A_DW715_{name}'
    a = u.load_asset(p)
    if not a:
        errors.append(f'Missing full clip: {p}')
        continue
    if sk_dw and a.get_skeleton() != sk_dw.skeleton:
        errors.append(f'Skeleton mismatch on {name}')
    if a.get_editor_property('enable_root_motion'):
        errors.append(f'Root motion enabled on {name}')
    clip_info[name] = round(float(a.get_play_length()), 4)

sound_info = {}
for name in full_sounds:
    p = f'/Game/Weapons/DanWesson715/BasiliskFullR1/Audio/S_DW715_{name}'
    s = u.load_asset(p)
    if not s:
        errors.append(f'Missing sound: {p}')
        continue
    dur = round(float(s.get_editor_property('duration')), 4)
    if dur <= 0.05:
        errors.append(f'Zero/short duration sound {name}: {dur}')
    sound_info[name] = dur

for name in r2_clips:
    p = f'/Game/Weapons/DanWesson715/BasiliskR2/Animations/A_DW715_{name}'
    if not u.load_asset(p):
        errors.append(f'Missing preserved R2 clip: {p}')

for p in preserved:
    if not u.load_asset(p):
        errors.append(f'Missing preserved asset: {p}')

# In-UE frame-0 bone pose seam check: new idle vs existing speedloader reload & legacy idle!
seams = {}
a_new_idle = u.load_asset('/Game/Weapons/DanWesson715/BasiliskFullR1/Animations/A_DW715_idle')
a_old_reload = u.load_asset('/Game/Weapons/DanWesson715/PalmClearance20260915/Animations/A_DW715_speed_0')
a_old_idle = u.load_asset('/Game/Weapons/DanWesson715/Upgrade20260914/Animations/A_DW715_idle')
a_r2_charge = u.load_asset('/Game/Weapons/DanWesson715/BasiliskR2/Animations/A_DW715_charge_hip')
a_new_fire = u.load_asset('/Game/Weapons/DanWesson715/BasiliskFullR1/Animations/A_DW715_fire')

check_bones = ['WPN_root', 'hand_l', 'hand_r', 'lowerarm_l', 'lowerarm_r']
for lbl, sa, ta, sb, tb in [
    ('new_idle[0] vs existing_speed_reload[0]', a_new_idle, 0.0, a_old_reload, 0.0),
    ('new_idle[0] vs legacy_idle[0]', a_new_idle, 0.0, a_old_idle, 0.0),
    ('R2_charge_hip[-1] vs new_fire[0]', a_r2_charge, float(a_r2_charge.get_play_length()) if a_r2_charge else 0.0, a_new_fire, 0.0),
]:
    if not sa or not sb:
        continue
    pa = u.AnimationLibrary.get_bone_poses_for_time(sa, check_bones, ta, False)
    pb = u.AnimationLibrary.get_bone_poses_for_time(sb, check_bones, tb, False)
    max_d = 0.0
    for xa, xb in zip(pa, pb):
        d = (xa.translation - xb.translation).length()
        max_d = max(max_d, float(d))
    seams[lbl] = round(max_d, 4)

report = dict(
    ok=(len(errors) == 0),
    full_clips=len(clip_info),
    full_sounds=len(sound_info),
    clips=clip_info,
    sounds=sound_info,
    ue_seams_cm=seams,
    errors=errors,
)
(work / 'verify_ue.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf8')
print('VERIFY_UE_RESULT', json.dumps(dict(ok=report['ok'], clips=report['full_clips'], sounds=report['full_sounds'], seams=seams, errors=errors), ensure_ascii=False), flush=True)
if errors:
    raise RuntimeError('Verification failed: ' + '; '.join(errors))
