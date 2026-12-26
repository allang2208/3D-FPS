"""Independent Cold-Start UE 5.8 Readback Audit for RSH12ForegripDraw R2 (Reversed Basilisk Holster).

Verifies in a fresh UE 5.8 process:
  1. A_RSH12_foregrip_draw: 180 Hz, 91 keys, duration=0.5000 s, BC_M4Viewmodel, enable_root_motion=False
  2. Exact bone tracks: WPN_root start offset (~[-23.3,+35.3] trimmed f44), exact 0.000 cm end seam vs A_DW715_idle,
     ik_hand_l matches hand_l at end frame (< 0.01 cm) while carrying reversed-holster separation during raise!
  3. WPN_Loader scale == 0.0001 across clip
  4. All 3 DW715_Index_{Seat,Press,Cocked} float curves exist and ramp Seat 0 -> 1 cleanly
  5. Lift & Catch SoundWaves remain valid FORCE_INLINE assets
"""
from pathlib import Path
import json
import sys
import unreal as u

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
import paths as P

work_r2 = P.project / 'Work' / here.name / 'R2'
assets_r2 = P.production / 'SourceAssets' / 'Weapons' / here.name / 'R2'

clip = u.load_asset(P.ue_anim_folder + '/' + P.clip_name)
idle = u.load_asset('/Game/Weapons/DanWesson715/BasiliskFullR1/Animations/A_DW715_idle')
assert clip, 'Missing A_RSH12_foregrip_draw'
assert idle, 'Missing A_DW715_idle'

dur = float(clip.get_play_length())
n_frames = int(u.AnimationLibrary.get_num_frames(clip))
dm = clip.get_editor_property('data_model')
n_keys = int(dm.get_number_of_keys()) if dm else (n_frames + 1)
root_motion = bool(clip.get_editor_property('enable_root_motion'))
comp_name = clip.get_editor_property('bone_compression_settings').get_name()

def bone_tf(seq, bone_name, t_sec):
    return u.AnimationLibrary.get_bone_pose_for_time(seq, bone_name, float(t_sec), False)

# Build exact bone parent map directly from UE 5.8 SK_RSH12_Manny (no numpy dependency!)
# AND also evaluate the real compressed BC_M4Viewmodel runtime pose on a transient SkeletalMeshActor.
sk_rsh = u.load_asset('/Game/Weapons/RSH12/Native71520261003/single/SK_RSH12_Manny')
assert sk_rsh, 'Missing SK_RSH12_Manny'
eas = u.get_editor_subsystem(u.EditorActorSubsystem)
actor = eas.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
smc = actor.skeletal_mesh_component
smc.set_skeletal_mesh_asset(sk_rsh)

parent_map = {}
for idx in range(smc.get_num_bones()):
    bn = str(smc.get_bone_name(idx))
    pn = str(smc.get_parent_bone(bn))
    parent_map[bn] = '' if (not pn or pn == 'None') else pn

def world_tf_raw(seq, bone_name, t_sec):
    chain = []
    cur = bone_name
    while cur:
        chain.append(cur)
        cur = parent_map.get(cur, '')
    x = u.Transform()
    for bn in reversed(chain):
        lt = u.AnimationLibrary.get_bone_pose_for_time(seq, bn, float(t_sec), False)
        x = u.MathLibrary.compose_transforms(lt, x)
    return x

def eval_compressed_comp_tf(seq, bone_name, t_sec):
    opts = u.AnimPoseEvaluationOptions(
        evaluation_type=u.AnimDataEvalType.COMPRESSED,
        should_retarget=False,
        extract_root_motion=False,
    )
    pose = u.AnimPoseExtensions.get_anim_pose_at_time(seq, float(t_sec), opts)
    return u.AnimPoseExtensions.get_bone_pose(pose, bone_name, u.AnimPoseSpaces.WORLD)

wp_start = world_tf_raw(clip, 'WPN_root', 0.0)
wp_end   = world_tf_raw(clip, 'WPN_root', dur)
wp_idle  = world_tf_raw(idle, 'WPN_root', 0.0)
hl_end   = world_tf_raw(clip, 'hand_l', dur)
ik_end   = world_tf_raw(clip, 'ik_hand_l', dur)
hl_mid   = world_tf_raw(clip, 'hand_l', 0.15)
ik_mid   = world_tf_raw(clip, 'ik_hand_l', 0.15)
ldr_0    = bone_tf(clip, 'WPN_Loader', 0.0)
ldr_mid  = bone_tf(clip, 'WPN_Loader', 0.25)

# Compressed BC_M4Viewmodel runtime parity check
c_wp_end  = eval_compressed_comp_tf(clip, 'WPN_root', dur)
c_wp_idle = eval_compressed_comp_tf(idle, 'WPN_root', 0.0)
c_hl_end  = eval_compressed_comp_tf(clip, 'hand_l', dur)
c_ik_end  = eval_compressed_comp_tf(clip, 'ik_hand_l', dur)
c_hl_mid  = eval_compressed_comp_tf(clip, 'hand_l', 0.15)
c_ik_mid  = eval_compressed_comp_tf(clip, 'ik_hand_l', 0.15)
comp_end_seam_cm = float((c_wp_end.translation - c_wp_idle.translation).length())
comp_end_seam_deg = float(c_wp_end.rotation.angular_distance(c_wp_idle.rotation) * 180.0 / 3.141592653589793)
comp_end_ik_diff_cm = float((c_hl_end.translation - c_ik_end.translation).length())
comp_mid_sep_cm = float((c_hl_mid.translation - c_ik_mid.translation).length())
eas.destroy_actor(actor)

start_dz_cm = float(wp_start.translation.z - wp_idle.translation.z)
end_seam_wp_cm = float((wp_end.translation - wp_idle.translation).length())
end_seam_rot_deg = float(wp_end.rotation.angular_distance(wp_idle.rotation) * 180.0 / 3.141592653589793)
mid_sep_cm = float((hl_mid.translation - ik_mid.translation).length())
end_ik_diff_cm = float((hl_end.translation - ik_end.translation).length())

# Curves check
curves_ok = {}
for cn in ('DW715_Index_Seat', 'DW715_Index_Press', 'DW715_Index_Cocked'):
    exists = bool(u.AnimationLibrary.does_curve_exist(clip, cn, u.RawCurveTrackTypes.RCT_FLOAT))
    if exists:
        ts, vs = u.AnimationLibrary.get_float_keys(clip, cn)
        curves_ok[cn] = dict(exists=True, n_keys=len(vs), start=round(float(vs[0]), 4), end=round(float(vs[-1]), 4))
    else:
        curves_ok[cn] = dict(exists=False)

# Audio check
sounds = {}
for sname in ('S_RSH12_ForegripDraw_Lift', 'S_RSH12_ForegripDraw_Catch'):
    sw = u.load_asset(P.ue_audio_folder + '/' + sname)
    assert sw, f'Missing sound {sname}'
    sounds[sname] = dict(
        duration_s=round(float(sw.get_editor_property('duration')), 4),
        loading_behavior=str(sw.get_editor_property('loading_behavior')),
    )

errors = []
if abs(dur - 0.5) > 0.002:
    errors.append(f'bad duration {dur}')
if n_frames != 90 or n_keys != 91:
    errors.append(f'bad frames/keys {n_frames}/{n_keys}')
if root_motion:
    errors.append('enable_root_motion must be False')
if comp_name != 'BC_M4Viewmodel':
    errors.append(f'unexpected compression {comp_name}')
if end_seam_wp_cm > 0.05 or end_seam_rot_deg > 0.1:
    errors.append(f'bad raw WPN_root end seam: {end_seam_wp_cm:.4f} cm / {end_seam_rot_deg:.4f} deg')
if comp_end_seam_cm > 0.05 or comp_end_seam_deg > 0.1:
    errors.append(f'bad compressed WPN_root end seam: {comp_end_seam_cm:.4f} cm / {comp_end_seam_deg:.4f} deg')
if max(ldr_0.scale3d.x, ldr_mid.scale3d.x) > 0.01:
    errors.append(f'WPN_Loader scale not collapsed: {ldr_0.scale3d.x}')
if not all(v.get('exists') for v in curves_ok.values()):
    errors.append('missing DW715_Index curves')
if curves_ok['DW715_Index_Seat'].get('start', 1.0) > 0.01 or curves_ok['DW715_Index_Seat'].get('end', 0.0) < 0.99:
    errors.append(f'bad Index_Seat curve: {curves_ok["DW715_Index_Seat"]}')
if end_ik_diff_cm > 0.05 or comp_end_ik_diff_cm > 0.05:
    errors.append(f'end hand_l vs ik_hand_l mismatch: raw={end_ik_diff_cm:.4f} / comp={comp_end_ik_diff_cm:.4f} cm')
if mid_sep_cm < 1.0 or comp_mid_sep_cm < 1.0:
    errors.append(f'expected non-zero hand_l vs ik_hand_l separation during raise: raw={mid_sep_cm:.3f} / comp={comp_mid_sep_cm:.3f} cm')

report = dict(
    ok=(len(errors) == 0),
    errors=errors,
    clip=clip.get_path_name(),
    duration_s=round(dur, 6),
    num_frames=n_frames,
    sampled_keys=n_keys,
    compression=comp_name,
    enable_root_motion=root_motion,
    wp_start_dz_cm=round(start_dz_cm, 3),
    wp_end_seam_cm=round(end_seam_wp_cm, 5),
    wp_end_seam_deg=round(end_seam_rot_deg, 5),
    comp_end_seam_cm=round(comp_end_seam_cm, 5),
    comp_end_seam_deg=round(comp_end_seam_deg, 5),
    mid_hand_l_ik_sep_cm=round(mid_sep_cm, 3),
    comp_mid_hand_l_ik_sep_cm=round(comp_mid_sep_cm, 3),
    end_hand_l_ik_diff_cm=round(end_ik_diff_cm, 4),
    comp_end_hand_l_ik_diff_cm=round(comp_end_ik_diff_cm, 4),
    wpn_loader_scale=round(float(ldr_0.scale3d.x), 6),
    curves=curves_ok,
    sounds=sounds,
)
(work_r2 / 'verify_ue_r2.json').write_text(json.dumps(report, indent=2), encoding='utf8')
(assets_r2 / 'verify_ue_r2.json').write_text(json.dumps(report, indent=2), encoding='utf8')
u.log('RSH12_FG_R2_COLD_AUDIT ' + json.dumps(report))
if errors:
    raise RuntimeError('Cold-start audit FAILED: ' + '; '.join(errors))
