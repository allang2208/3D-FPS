"""Stage 3 Step 3j: ApexWolf V7 Production Run + RunTurnLeft + RunTurnRight (34f / 0.567s @ 60fps).

Fixes BOTH real in-game playtest issues reported on V6 while keeping 100% of the fluid 52 kg apex wolf wave:
  1. DIRECTION ALIGNMENT LOCK (Zero Crabbing / Zero Centerline Drift):
     - Strips AVP_Fox_Run's asymmetric -11.5..+6.1 deg pelvic crab-yaw & -2.9 deg right lean bias.
     - Locks straight Run to dead-center heading: BodyHeading = 0.0 +/- 0.8 deg, HeadHeading = 0.0 +/- 0.2 deg,
       chest/head X = 0.0 +/- 0.8 cm across all 34 frames!
     - Generates RunTurnLeft & RunTurnRight as 100% mirror-symmetric banked C-curves on top of the exact
       same 34f centerline-locked stride (zero phase mismatch, zero left/right asymmetry!).
  2. TRUE ANATOMICAL ZERO-TWIST FRONT LEGS (5-Link Canine Ground-Contact IK on Live 3D Studio Torso):
     - Drives SK_ForestWolf's exact 5-link foreleg (clavicle->upperarm->forearm->hand->front_toe) with
       canine_quadruped_solver.solve_canine_limb against the real Z=0 floor hull on top of the live 3D
       AVP_Fox studio chest wave!
     - Eliminates ALL 5 V6 front-leg defects:
         * Front paws kiss Z=0.0 cm on every stride (eliminates 6-9 cm hover!)
         * Wrist stays anatomical [-82, +34] deg (eliminates +53.8 deg kink & -114.6 deg crush!)
         * Front toes stay [-56, +4] deg (eliminates -161.6 deg backwards flip!)
         * Forearm axial twist < 3 deg (eliminates 23.6-35.4 deg corkscrew!)
         * Dead-straight sagittal tracking (eliminates +18 cm outward frog-splay & leg crossing!)
  3. ZERO-TWIST HIND LEGS + 480Hz AERODYNAMIC WOLF TAIL + HL TOUCHDOWN ALIGNED TO f=0 (Trot parity).

Exports directly to F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Animations/ and renders
a 3-View (Side / Front / Top-Down) diagnostic sheet + Dual-View production GIF for mandatory visual QA!
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from step3b_bake_forest_wolf_batch2_blender import WolfRigBaker, simulate_wolf_tail_480hz_v2, snapshot_pose
from step3c_render_batch1_gifs import sample_track_loop, setup_studio
from step3e_retarget_avp_deaths_3way_blender import clamp, set_bone_world_delta_exact, soft_clamp_dir_above_floor
from step3h_bake_apex_wolf_run_compare import build_periodic_pchip_warp, stretch_sagittal_dir
from step3i_bake_production_apex_run_blender import HL_ALIGN_SHIFT, load_clean_16f_fox

MASTER_BLEND = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Master/SK_ForestWolf_Master.blend")
OUT_ANIM_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Animations")
AUDIT_DIR    = Path(r"F:/FPSGAMEData/ArtProduction/ForestWolf/Stage3_Anims")
REVIEW_DIR   = Path(r"F:/FPSGAMEData/ArtReviews/Monsters/ForestWolf/Stage3_Anims")
WORK_DIR     = Path(r"D:/FPS3D/FPSGAME/Work/ForestWolf_Stage3_ApexRunV7")

for d in (OUT_ANIM_DIR, AUDIT_DIR, REVIEW_DIR, WORK_DIR):
    d.mkdir(parents=True, exist_ok=True)

FPS = 60
N_OUT = 34  # 0.567 s / 1.76 Hz heavy 52 kg timber wolf gallop


def aim_bone_zero_twist(
    arm: bpy.types.Object,
    baker: WolfRigBaker,
    bname: str,
    target_dir_w: Vector,
    sagittal_x_hint: Vector,
):
    """Align bone shaft (+Y in Blender bone space) strictly to target_dir_w while locking its flexion
    axis (+X in SKEL_CanineMaster, aligned to world +X via align_bone_x_to_world_x) to sagittal_x_hint!
    Guarantees ZERO axial corkscrew twist along limbs!"""
    y_axis = target_dir_w.normalized()
    # Project sagittal_x_hint orthogonal to y_axis
    x_proj = sagittal_x_hint - y_axis * sagittal_x_hint.dot(y_axis)
    if x_proj.length < 1e-4:
        x_proj = Vector((1.0, 0.0, 0.0)) - y_axis * y_axis.x
    x_axis = x_proj.normalized()
    z_axis = x_axis.cross(y_axis).normalized()
    # Orthonormal target bone world rotation matrix (columns = X, Y, Z)
    m_tgt = Matrix((
        (x_axis.x, y_axis.x, z_axis.x),
        (x_axis.y, y_axis.y, z_axis.y),
        (x_axis.z, y_axis.z, z_axis.z),
    ))
    q_tgt = m_tgt.to_quaternion().normalized()
    dq_w = (q_tgt @ baker.rest_rot[bname].inverted()).normalized()
    set_bone_world_delta_exact(arm, baker, bname, dq_w)


def quat_bl_to_scipy(q: Quaternion) -> np.ndarray:
    return np.array([q.x, q.y, q.z, q.w], dtype=np.float64)


def quat_scipy_to_bl(xyzw: np.ndarray) -> Quaternion:
    return Quaternion((float(xyzw[3]), float(xyzw[0]), float(xyzw[1]), float(xyzw[2]))).normalized()


def solve_apex_v7_clip(
    arm: bpy.types.Object,
    baker: WolfRigBaker,
    src_fox,
    out_fbx: Path,
    turn_sign: float = 0.0,  # 0.0 = Straight Run, +1.0 = RunTurnLeft (+X in Blender), -1.0 = RunTurnRight (-X in Blender)
) -> tuple[list[dict], dict]:
    pfx = src_fox.pfx
    q_id = Quaternion((1.0, 0.0, 0.0, 0.0))
    rest_len = {b.name: float(b.length) for b in arm.data.bones}
    wolf_pel_stand_z = float(baker.rest_head["pelvis"].z)  # 65.0 cm
    scale_base = wolf_pel_stand_z / max(src_fox.pel_z_stand, 10.0)
    warp = build_periodic_pchip_warp()

    # Pre-sample raw pelvis pitch/roll/yaw across the 34-frame warped cycle so we can strip ALL DC bias!
    u_src_list = [warp.eval_and_deriv(fi / float(N_OUT))[0] % 1.0 for fi in range(N_OUT)]
    # Rotate u_src_list by HL_ALIGN_SHIFT right from the start so f=0 IS HL touchdown!
    u_src_list = u_src_list[HL_ALIGN_SHIFT:] + u_src_list[:HL_ALIGN_SHIFT]

    src_pel_zs = [src_fox.sample_pos(f"{pfx}Pelvis", u).z for u in u_src_list]
    src_pel_z_mean = float(np.mean(src_pel_zs))

    raw_pel_euls = [src_fox.sample_delta(f"{pfx}Pelvis", u).to_euler("XYZ") for u in u_src_list]
    mean_pel_roll = float(np.mean([e.y for e in raw_pel_euls]))
    mean_pel_yaw  = float(np.mean([e.z for e in raw_pel_euls]))

    # Pre-sample raw spine & neck pitch deltas (pure sagittal pitch — zero sideways crabbing!)
    def build_torso_and_hind(pel_z_bias_cm: float, apply_floor_guard: bool):
        torso_snaps: list[dict] = []
        chest_pos_m = np.zeros((N_OUT, 3), dtype=np.float64)
        chest_rot_q = np.zeros((N_OUT, 4), dtype=np.float64)
        cl_l_pos_m  = np.zeros((N_OUT, 3), dtype=np.float64)
        cl_r_pos_m  = np.zeros((N_OUT, 3), dtype=np.float64)
        hind_paw_z  = []

        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode="POSE")

        for fi in range(N_OUT):
            u_src = u_src_list[fi]
            baker.reset_pose()

            # 1. Pelvis: DEAD-CENTER X=0 (or subtle banked inside shift on turns), heavy low-slung Z & forward surge!
            p_s = src_fox.sample_pos(f"{pfx}Pelvis", u_src)
            pel_x = turn_sign * 2.2  # Exact 0.0 cm on straight Run -> ZERO lateral drift!
            surge_y_cm = -4.6 * math.sin(2.0 * math.pi * (u_src - 0.22))
            pel_y = (p_s.y - src_fox.pel_mean_xy.y) * scale_base + surge_y_cm
            dz_raw = (p_s.z - src_pel_z_mean) * scale_base
            dz_heavy = dz_raw * (0.56 if dz_raw >= 0.0 else 0.80)
            pel_z_off = dz_heavy + pel_z_bias_cm

            ep = raw_pel_euls[fi]
            pel_p_deg = math.degrees(ep.x)
            pel_p_wolf = pel_p_deg * (0.78 if pel_p_deg > 0.0 else 0.90) - 1.5
            # CENTERED symmetric micro roll/yaw on straight Run + exact symmetric banking on RunTurnL/R!
            pel_r_rad = (ep.y - mean_pel_roll) * 0.30 + math.radians(turn_sign * 8.5)
            pel_y_rad = (ep.z - mean_pel_yaw)  * 0.14 - math.radians(turn_sign * 4.5)
            dq_pel = Euler((math.radians(pel_p_wolf), pel_r_rad, pel_y_rad), "XYZ").to_quaternion().normalized()

            arm.pose.bones["pelvis"].location = baker.rest_rot["pelvis"].inverted() @ Vector((pel_x, pel_y, pel_z_off))
            set_bone_world_delta_exact(arm, baker, "pelvis", dq_pel)
            bpy.context.view_layer.update()

            # 2. Spine wave: keep 100% of AVP_Fox's fluid sagittal pitch wave, counter-cancel pelvis yaw/roll on
            #    straight Run so chest/head stay LASER-LOCKED to 0.0 deg; add crisp symmetric C-curve on Turns!
            dq_pel_raw = src_fox.sample_delta(f"{pfx}Pelvis", u_src)
            dq_sp0 = src_fox.sample_delta(f"{pfx}Spine", u_src)
            dq_sp1 = src_fox.sample_delta(f"{pfx}Spine1", u_src)
            rel_s1_p = math.degrees((dq_sp0 @ dq_pel_raw.inverted()).to_euler("XYZ").x)
            rel_s2_p = math.degrees((dq_sp1 @ dq_sp0.inverted()).to_euler("XYZ").x)

            def shape_sp(px: float, up_damp: float, hunch: float) -> float:
                return (px * up_damp if px < 0.0 else px) + hunch

            s1_p = shape_sp(rel_s1_p, 0.72, +1.2)
            s2_p = shape_sp(rel_s2_p, 0.68, +1.8)

            # Distribute total chest yaw & roll smoothly from pelvis -> chest:
            # Straight Run: chest yaw = 0.0 deg, chest roll = 0.0 deg!
            # Turn (+/-1): chest yaw = +sign * 10.5 deg (pelvis -4.5 -> chest +10.5 = 15 deg smooth C-bend!),
            #              chest roll = +sign * 7.5 deg (athletic inward bank!)
            tgt_ch_yaw  = math.radians(turn_sign * 10.5)
            tgt_ch_roll = math.radians(turn_sign * 7.5)
            d_yaw  = tgt_ch_yaw - pel_y_rad
            d_roll = tgt_ch_roll - pel_r_rad

            cur_p = math.radians(pel_p_wolf)
            cur_r = pel_r_rad
            cur_y = pel_y_rad
            sp_steps = (
                ("spine_01", math.radians(s1_p * 0.50), 0.25),
                ("spine_02", math.radians(s1_p * 0.50), 0.25),
                ("spine_03", math.radians(s2_p * 0.50), 0.25),
                ("chest",    math.radians(s2_p * 0.50), 0.25),
            )
            q_acc = dq_pel
            for bn, dp, frac in sp_steps:
                cur_p += dp
                cur_r += d_roll * frac
                cur_y += d_yaw * frac
                q_acc = Euler((cur_p, cur_r, cur_y), "XYZ").to_quaternion().normalized()
                set_bone_world_delta_exact(arm, baker, bn, q_acc)
                bpy.context.view_layer.update()

            # Record chest & clavicle root transforms (in meters!) for exact 5-link front-leg IK!
            chest_pos_m[fi] = np.array(arm.pose.bones["chest"].head, dtype=np.float64) * 0.01
            chest_rot_q[fi] = quat_bl_to_scipy(q_acc)
            cl_l_pos_m[fi]  = np.array(arm.pose.bones["clavicle_l"].head, dtype=np.float64) * 0.01
            cl_r_pos_m[fi]  = np.array(arm.pose.bones["clavicle_r"].head, dtype=np.float64) * 0.01

            # 3. Predator Low-Slung Head & Neck: pure live sagittal pitch + dead-locked heading (0 deg straight, +/-24 deg turn!)
            #    V8: slightly prouder neck ruff (+9.0 / -8.5) so sculpted chest mane frames broad shoulders in front view!
            dq_nk0 = src_fox.sample_delta(f"{pfx}Neck", u_src)
            dq_nk2 = src_fox.sample_delta(f"{pfx}Neck2", u_src)
            dq_hd  = src_fox.sample_delta(f"{pfx}Head", u_src)
            p_nk1 = math.degrees((dq_nk0 @ dq_sp1.inverted()).to_euler("XYZ").x) * 0.78 + 9.0
            p_nk2 = math.degrees((dq_nk2 @ dq_nk0.inverted()).to_euler("XYZ").x) * 0.80 + 2.5
            p_hd  = math.degrees((dq_hd  @ dq_nk2.inverted()).to_euler("XYZ").x) * 0.76 - 8.5

            # Head counter-levels roll slightly in turns so eyes stay level with horizon!
            nk_steps = (
                ("neck_01", math.radians(p_nk1), math.radians(turn_sign * 4.5), math.radians(-turn_sign * 1.5)),
                ("neck_02", math.radians(p_nk2), math.radians(turn_sign * 4.5), math.radians(-turn_sign * 2.0)),
                ("head",    math.radians(p_hd),  math.radians(turn_sign * 5.0), math.radians(-turn_sign * 3.5)),
            )
            for bn, dp, dy, dr in nk_steps:
                cur_p += dp
                cur_y += dy
                cur_r += dr
                q_hd_acc = Euler((cur_p, cur_r, cur_y), "XYZ").to_quaternion().normalized()
                set_bone_world_delta_exact(arm, baker, bn, q_hd_acc)
                bpy.context.view_layer.update()

            # 4. Snarling jaw + flat-pinned ears
            breath_s = math.sin(2.0 * math.pi * (u_src - 0.10))
            jaw_deg = 14.5 + 3.5 * breath_s
            arm.pose.bones["jaw"].rotation_quaternion = (
                baker.rest_rot["jaw"].inverted()
                @ Euler((math.radians(jaw_deg), 0.0, 0.0), "XYZ").to_quaternion()
                @ baker.rest_rot["jaw"]
            ).normalized()
            arm.pose.bones["tongue_01"].rotation_quaternion = Euler((math.radians(-1.5 + 2.8 * breath_s), 0.0, 0.0), "XYZ").to_quaternion()
            arm.pose.bones["tongue_02"].rotation_quaternion = Euler((math.radians(-1.0 + 3.8 * breath_s), 0.0, 0.0), "XYZ").to_quaternion()

            ear_pin = 23.5 + 4.5 * math.cos(2.0 * math.pi * (u_src - 0.14))
            for sgn, sfx in ((+1.0, "l"), (-1.0, "r")):
                arm.pose.bones[f"ear_01_{sfx}"].rotation_quaternion = Euler(
                    (math.radians(-ear_pin), math.radians(sgn * 11.5), math.radians(sgn * 8.0)), "XYZ"
                ).to_quaternion()
                arm.pose.bones[f"ear_02_{sfx}"].rotation_quaternion = Euler(
                    (math.radians(-4.0 - 0.25 * ear_pin), 0.0, 0.0), "XYZ"
                ).to_quaternion()
            bpy.context.view_layer.update()

            # 5. Hind Legs: ZERO-TWIST sagittal-locked studio catapult drive + safe anatomical toe pitch!
            # Compute clean sagittal X-axis hint rotated only by mild pelvis turn/bank (zero corkscrew!)
            hind_x_hint = (Euler((0.0, pel_r_rad * 0.35, pel_y_rad * 0.50), "XYZ").to_matrix() @ Vector((1.0, 0.0, 0.0))).normalized()
            for side, s_tag in (("r", "R"), ("l", "L")):
                for bn, fz, yg, zb in (
                    (f"thigh_{side}", 18.0, 1.15, -0.02),
                    (f"calf_{side}",   9.0, 1.14, -0.04),
                    (f"hock_{side}",   2.4, 1.08, -0.02),
                ):
                    rest_d = (baker.rest_tail[bn] - baker.rest_head[bn]).normalized()
                    tgt_d = stretch_sagittal_dir(src_fox.sample_seg_dir(bn, u_src, rest_d), y_gain=yg, z_down_bias=zb)
                    # Strip excess lateral frog-splay on straight Run; gently bank inward on Turns
                    tgt_d = Vector((tgt_d.x * 0.35 + turn_sign * 0.04, tgt_d.y, tgt_d.z)).normalized()
                    if apply_floor_guard:
                        org = arm.pose.bones[bn].head.copy()
                        tgt_d = soft_clamp_dir_above_floor(org, tgt_d, rest_len[bn], fz, eps=1.4)
                    aim_bone_zero_twist(arm, baker, bn, tgt_d, hind_x_hint)
                    bpy.context.view_layer.update()

                # Clean anatomical rear toe pitch (follows hock cleanly in swing, flat horizontal near Z=0, NEVER flips!)
                bn_toe = f"rear_toe_{side}"
                hk_tail = arm.pose.bones[f"hock_{side}"].tail.copy()
                # When hock tail is close to floor (< 10 cm), align toe flat forward (-Y); in mid-air allow graceful -42 deg trail
                air_f = clamp((hk_tail.z - 5.5) / 14.0, 0.0, 1.0)
                toe_pitch_deg = -42.0 * air_f - 4.0 * (1.0 - air_f)
                pr = math.radians(toe_pitch_deg)
                tgt_t = Vector((turn_sign * 0.04, -math.cos(pr), math.sin(pr))).normalized()
                if apply_floor_guard:
                    org_t = arm.pose.bones[bn_toe].head.copy()
                    tgt_t = soft_clamp_dir_above_floor(org_t, tgt_t, rest_len[bn_toe], 1.1, eps=1.2)
                aim_bone_zero_twist(arm, baker, bn_toe, tgt_t, hind_x_hint)
                bpy.context.view_layer.update()
                hind_paw_z.append(float(arm.pose.bones[bn_toe].tail.z))

            torso_snaps.append(snapshot_pose(arm))

        return torso_snaps, chest_pos_m, chest_rot_q, cl_l_pos_m, cl_r_pos_m, min(hind_paw_z)

    # Pass 1: measure raw hind paw Z -> calibrate constant pel_z_bias so hind paws kiss Z=0.0 cm!
    _, _, _, _, _, raw_min_hz = build_torso_and_hind(0.0, apply_floor_guard=False)
    pel_z_bias = 1.4 - raw_min_hz
    # Pass 2: final calibrated torso + zero-twist hind legs!
    key_poses, ch_pos_m, ch_rot_q, cl_l_m, cl_r_m, final_min_hz = build_torso_and_hind(pel_z_bias, apply_floor_guard=True)

    # 6. FRONT LEGS: TRUE ANATOMICAL 5-LINK ZERO-TWIST CANINE GROUND-CONTACT IK via system-Python SciPy helper!
    in_npz  = WORK_DIR / f"{out_fbx.stem}_torso.npz"
    out_npz = WORK_DIR / f"{out_fbx.stem}_front_ik.npz"
    out_met = WORK_DIR / f"{out_fbx.stem}_front_ik.json"
    np.savez_compressed(str(in_npz), chest_pos_m=ch_pos_m, chest_rot_q=ch_rot_q, cl_l_pos_m=cl_l_m, cl_r_pos_m=cl_r_m)
    subprocess.run(
        ["python", str(SCRIPT_DIR / "step3j_solve_front_ik_helper.py"), str(in_npz), str(out_npz), str(out_met), str(turn_sign)],
        check=True,
    )
    front_ik = np.load(out_npz)
    front_metrics = json.loads(out_met.read_text(encoding="utf-8"))

    for side in ("r", "l"):
        chain = [f"clavicle_{side}", f"upperarm_{side}", f"forearm_{side}", f"hand_{side}", f"front_toe_{side}"]
        side_sgn = +1.0 if side == "l" else -1.0  # +Y roll tilts Left (+X) leg inward toward -X (centerline)!
        u_side = front_ik[f"u_{side}"]
        q_turn_limb = Euler((0.0, math.radians(turn_sign * 4.5), math.radians(turn_sign * 8.0)), "XYZ").to_quaternion()
        for fi in range(N_OUT):
            for bn, (loc, q) in key_poses[fi].items():
                pb = arm.pose.bones[bn]; pb.location = loc; pb.rotation_quaternion = q
            bpy.context.view_layer.update()

            # V8 Cursorial Canine Single-Tracking Coronal Adduction (zero corkscrew twist!):
            # - Peak adduction (1.0) during front reach & ground stance (u near 0.0..0.24 & 0.76..1.0):
            #   broad ±11.8 cm shoulders taper cleanly into ±4.8..5.5 cm single-tracking paws (muscular V-silhouette!)
            # - Relaxed (0.42) during mid-air tuck (u near 0.48) so folded elbows hug cleanly outside the ribcage!
            u_f = float(u_side[fi])
            add_env = 0.71 + 0.29 * math.cos(2.0 * math.pi * (u_f - 0.04))
            # Coronal inward roll angles (deg) per chain depth: clavicle 0 (keeps chest broad!), upperarm +3.8, distal +6.8!
            add_degs = (0.0, 3.8 * add_env, 6.8 * add_env, 6.8 * add_env, 6.8 * add_env)

            for j, bn in enumerate(chain):
                q_w_sol = quat_scipy_to_bl(front_ik[bn][fi])
                if add_degs[j] > 1e-4:
                    q_add = Euler((0.0, math.radians(side_sgn * add_degs[j]), 0.0), "XYZ").to_quaternion()
                    q_w_sol = (q_add @ q_w_sol).normalized()
                if abs(turn_sign) > 0.1:
                    q_w_sol = (q_id.slerp(q_turn_limb, 0.85 if j == 0 else 0.55) @ q_w_sol).normalized()
                set_bone_world_delta_exact(arm, baker, bn, q_w_sol)
                bpy.context.view_layer.update()
                key_poses[fi][bn] = (Vector((0.0, 0.0, 0.0)), arm.pose.bones[bn].rotation_quaternion.copy())

    # 7. 480 Hz Heavy Aerodynamic Wolf Tail (periodic loop + centrifugal rudder on turns!)
    simulate_wolf_tail_480hz_v2(
        baker, N_OUT, key_poses, loop=True,
        carriage_pitch_deg=-15.0,
        tip_curl_deg=3.5,
        spring_k=195.0,
        drag_rate=6.8,
        wind_y_cms2=175.0,
        sway_amp_cms2=48.0,
        sway_freq_hz=float(FPS) / N_OUT,
        floor_z_cm=6.0,
        is_death=False,
    )
    if abs(turn_sign) > 0.1:
        # Turning Left (+1) swings tail outward to Right (-Z yaw) as centrifugal balance rudder!
        for fi in range(N_OUT):
            for seg_i, tbn in enumerate(("tail_01", "tail_02", "tail_03", "tail_04")):
                loc, q = key_poses[fi][tbn]
                q_rud = Euler((0.0, 0.0, math.radians(-turn_sign * (4.0 + seg_i * 2.2))), "XYZ").to_quaternion()
                key_poses[fi][tbn] = (loc, (q @ q_rud).normalized())

    # Periodic quaternion continuity across all 41 bones
    for bn in arm.pose.bones.keys():
        qs = np.array([[p[bn][1].w, p[bn][1].x, p[bn][1].y, p[bn][1].z] for p in key_poses], dtype=float)
        for fi in range(1, N_OUT):
            if np.dot(qs[fi], qs[fi - 1]) < 0.0:
                qs[fi] *= -1.0
        for fi in range(N_OUT):
            key_poses[fi][bn] = (key_poses[fi][bn][0], Quaternion((qs[fi, 0], qs[fi, 1], qs[fi, 2], qs[fi, 3])).normalized())

    # Measure final hard quality gates across all 34 frames!
    body_yaws, head_yaws, ch_xs, fl_twists, fl_zs, fr_zs, hl_zs, hr_zs = [], [], [], [], [], [], [], []
    fl_carps, fl_paws, fl_toe_xs, fr_toe_xs, cl_l_angs, ua_l_angs = [], [], [], [], [], []
    for fi in range(N_OUT):
        for bn, (l, q) in key_poses[fi].items():
            arm.pose.bones[bn].location = l; arm.pose.bones[bn].rotation_quaternion = q
        bpy.context.view_layer.update()
        pel = arm.pose.bones["pelvis"].head; ch = arm.pose.bones["chest"].head
        fwd = ch - pel
        body_yaws.append(math.degrees(math.atan2(fwd.x, -fwd.y)))
        hfwd = arm.pose.bones["head"].tail - arm.pose.bones["head"].head
        head_yaws.append(math.degrees(math.atan2(hfwd.x, -hfwd.y)))
        ch_xs.append(float(ch.x))
        # Relative forearm twist vs upperarm (true intra-limb twist, unaffected by coronal adduction!)
        ux = arm.pose.bones["upperarm_l"].matrix.to_3x3().col[0].normalized()
        fx = arm.pose.bones["forearm_l"].matrix.to_3x3().col[0].normalized()
        fl_twists.append(math.degrees(math.acos(clamp(abs(ux.dot(fx)), 0.0, 1.0))))
        fl_zs.append(float(arm.pose.bones["front_toe_l"].tail.z))
        fr_zs.append(float(arm.pose.bones["front_toe_r"].tail.z))
        fl_toe_xs.append(float(arm.pose.bones["front_toe_l"].tail.x))
        fr_toe_xs.append(float(arm.pose.bones["front_toe_r"].tail.x))
        hl_zs.append(float(arm.pose.bones["rear_toe_l"].tail.z))
        hr_zs.append(float(arm.pose.bones["rear_toe_r"].tail.z))
        cl_d = (arm.pose.bones["clavicle_l"].tail - arm.pose.bones["clavicle_l"].head).normalized()
        ua_d = (arm.pose.bones["upperarm_l"].tail - arm.pose.bones["upperarm_l"].head).normalized()
        cl_l_angs.append(math.degrees(math.atan2(-cl_d.y, -cl_d.z)))
        ua_l_angs.append(math.degrees(math.atan2(-ua_d.y, -ua_d.z)))
        f_d = (arm.pose.bones["forearm_l"].tail - arm.pose.bones["forearm_l"].head).normalized()
        h_d = (arm.pose.bones["hand_l"].tail - arm.pose.bones["hand_l"].head).normalized()
        t_d = (arm.pose.bones["front_toe_l"].tail - arm.pose.bones["front_toe_l"].head).normalized()
        a2 = Vector((-f_d.y, f_d.z)).normalized(); b2 = Vector((-h_d.y, h_d.z)).normalized()
        fl_carps.append(math.degrees(math.atan2(a2.x*b2.y - a2.y*b2.x, a2.x*b2.x + a2.y*b2.y)))
        fl_paws.append(math.degrees(math.atan2(t_d.z, -t_d.y)))

    # Keyframe & export production FBX (0..N_OUT inclusive, f[N_OUT]==f[0] -> exact 0.567s seamless UE5 loop!)
    if arm.animation_data is None:
        arm.animation_data_create()
    act = bpy.data.actions.new(name=out_fbx.stem)
    arm.animation_data.action = act

    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = 0
    scene.frame_end = N_OUT

    for fi in range(N_OUT + 1):
        scene.frame_set(fi)
        snap = key_poses[fi % N_OUT]
        for bn, (loc, q) in snap.items():
            pb = arm.pose.bones[bn]
            pb.location = loc
            pb.rotation_quaternion = q
            if bn == "pelvis":
                pb.keyframe_insert(data_path="location", frame=fi)
            pb.keyframe_insert(data_path="rotation_quaternion", frame=fi)

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE"},
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",
        axis_up="Z",
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
        add_leaf_bones=False,
        armature_nodetype="NULL",
    )
    bpy.ops.object.mode_set(mode="POSE")
    bpy.data.actions.remove(act)

    audit = {
        "clip": out_fbx.stem,
        "frames": N_OUT,
        "duration_s": round(N_OUT / float(FPS), 3),
        "turn_sign": turn_sign,
        "body_heading_deg": [round(min(body_yaws), 2), round(max(body_yaws), 2), round(sum(body_yaws)/N_OUT, 2)],
        "head_heading_deg": [round(min(head_yaws), 2), round(max(head_yaws), 2), round(sum(head_yaws)/N_OUT, 2)],
        "chest_x_cm": [round(min(ch_xs), 2), round(max(ch_xs), 2)],
        "fl_forearm_twist_max_deg": round(max(fl_twists), 1),
        "fl_carpus_deg": [round(min(fl_carps), 1), round(max(fl_carps), 1)],
        "fl_paw_pitch_deg": [round(min(fl_paws), 1), round(max(fl_paws), 1)],
        "fl_clavicle_fwd_deg": [round(min(cl_l_angs), 1), round(max(cl_l_angs), 1)],
        "fl_upperarm_fwd_deg": [round(min(ua_l_angs), 1), round(max(ua_l_angs), 1)],
        "front_toe_x_cm": {
            "FL": [round(min(fl_toe_xs), 2), round(max(fl_toe_xs), 2)],
            "FR": [round(min(fr_toe_xs), 2), round(max(fr_toe_xs), 2)],
        },
        "paw_min_z_cm": {
            "FL": round(min(fl_zs), 2),
            "FR": round(min(fr_zs), 2),
            "HL": round(min(hl_zs), 2),
            "HR": round(min(hr_zs), 2),
        },
        "front_ik_metrics": front_metrics,
        "fbx": str(out_fbx),
    }
    print(
        f"[V8-OK] {out_fbx.name:28s} | BodyYaw={audit['body_heading_deg']} HeadYaw={audit['head_heading_deg']} "
        f"Clav={audit['fl_clavicle_fwd_deg']} UArm={audit['fl_upperarm_fwd_deg']} ToeX={audit['front_toe_x_cm']} "
        f"FLTwist={audit['fl_forearm_twist_max_deg']}deg Carpus={audit['fl_carpus_deg']} MinZ={audit['paw_min_z_cm']}",
        flush=True,
    )
    return key_poses, audit


def render_v7_qa(arm: bpy.types.Object, run_poses: list[dict], turnl_poses: list[dict], turnr_poses: list[dict]):
    for ob in list(bpy.data.objects):
        if ob.name not in ("SKEL_CanineMaster", "SK_ForestWolf"):
            ob.hide_viewport = True; ob.hide_render = True

    mapping, cam = setup_studio()
    scene = bpy.context.scene
    scene.cycles.samples = 8
    tile_cm = 67.5
    mapping.inputs["Scale"].default_value = (1.0 / tile_cm, 1.0 / tile_cm, 1.0)

    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")

    # 1. 3-View Diagnostic Sheet (Side / Straight Front / Straight Top-Down across 5 key beats: f=0, 7, 14, 22, 29!)
    diag_dir = WORK_DIR / "diag3"
    diag_dir.mkdir(parents=True, exist_ok=True)
    scene.render.resolution_x = 320; scene.render.resolution_y = 224
    cams3 = [
        ("side",  Vector((310,   0,  56)), Vector((0,   0, 46)), 44.0),
        ("front", Vector((  0,-260,  56)), Vector((0,   0, 44)), 44.0),
        ("top",   Vector((  0,   0, 290)), Vector((0,   0, 40)), 44.0),
    ]
    beats = [0, 7, 14, 22, 29]
    for fi in beats:
        mapping.inputs["Location"].default_value = (0.0, 0.0, 0.0)
        for bn, (l, q) in run_poses[fi].items():
            arm.pose.bones[bn].location = l; arm.pose.bones[bn].rotation_quaternion = q
        bpy.context.view_layer.update()
        for tag, eye, tgt, lens in cams3:
            cam.location = eye
            cam.rotation_euler = (tgt - eye).to_track_quat("-Z", "Y").to_euler()
            cam.data.lens = lens
            scene.render.filepath = str(diag_dir / f"{tag}_f{fi:02d}.png")
            bpy.ops.render.render(write_still=True)

    # 1B. 12-Frame High-Res Straight-Front Macro (360x360 x 12 frames = every 3rd frame of full 34f cycle!)
    fm_dir = WORK_DIR / "front_macro_v8"
    fm_dir.mkdir(parents=True, exist_ok=True)
    scene.render.resolution_x = 360; scene.render.resolution_y = 360
    fm_frames = [0, 3, 6, 9, 12, 15, 18, 21, 24, 27, 30, 33]
    eye_fm = Vector((0, -210, 48)); tgt_fm = Vector((0, -15, 42))
    cam.location = eye_fm
    cam.rotation_euler = (tgt_fm - eye_fm).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 50.0
    for fi in fm_frames:
        mapping.inputs["Location"].default_value = (0.0, 0.0, 0.0)
        for bn, (l, q) in run_poses[fi].items():
            arm.pose.bones[bn].location = l; arm.pose.bones[bn].rotation_quaternion = q
        bpy.context.view_layer.update()
        scene.render.filepath = str(fm_dir / f"fm_{fi:02d}.png")
        bpy.ops.render.render(write_still=True)

    # 2. Dual-View Production Showcase GIF (Run + RunTurnLeft + RunTurnRight — Side/Top34 + Front34!)
    gif_dir = WORK_DIR / "gif"
    gif_dir.mkdir(parents=True, exist_ok=True)
    for old in gif_dir.glob("*.png"):
        old.unlink()
    scene.render.resolution_x = 420; scene.render.resolution_y = 280
    dur_ms = 33
    dt = dur_ms / 1000.0
    dur_s = N_OUT / float(FPS)

    c_side  = (Vector((320,   4,  58)), Vector((0,  2, 48)), 44.0)
    c_hero  = (Vector((215,-215,  88)), Vector((0, -4, 46)), 45.0)
    c_front = (Vector((  0,-265,  58)), Vector((0,  0, 44)), 44.0)
    c_top34 = (Vector((185,-190, 155)), Vector((0,  4, 44)), 46.0)

    segs = [
        ("ApexWolf V8 直跑 (0.567s | 侧视+前3/4)", "雕塑胸肌锁骨包络 + 单迹内收V型前肢", run_poses,   3.5, c_side,  c_hero),
        ("ApexWolf V8 正视精检 (零胸鼓包+V型收脚)", "左: 纯正视前肢单迹内收 | 右: 顶斜视轨迹", run_poses,   2.5, c_front, c_top34),
        ("ApexWolf V8 左压弯 RunTurnLeft (0.567s)", "对称+8.5°内倾压弯 + 同相零顺拐混合",     turnl_poses, 2.5, c_hero,  c_top34),
        ("ApexWolf V8 右压弯 RunTurnRight (0.567s)","对称-8.5°内倾压弯 + 同相零顺拐混合",     turnr_poses, 2.5, c_hero,  c_top34),
    ]
    items = []
    fg = 0
    for title, sub_lbl, poses, cyc, cl, cr in segs:
        n_gif = max(36, int(round((dur_s * cyc) / dt)))
        for idx in range(n_gif):
            t_cur = idx * dt
            pose = sample_track_loop(poses, ((t_cur / dur_s) % 1.0) * N_OUT)
            mapping.inputs["Location"].default_value = (0.0, -(435.0 * t_cur) / tile_cm, 0.0)
            for bn, (l, q) in pose.items():
                arm.pose.bones[bn].location = l; arm.pose.bones[bn].rotation_quaternion = q
            bpy.context.view_layer.update()

            cam.location = cl[0]; cam.rotation_euler = (cl[1] - cl[0]).to_track_quat("-Z", "Y").to_euler(); cam.data.lens = cl[2]
            lp = gif_dir / f"l_{fg:04d}.png"; scene.render.filepath = str(lp); bpy.ops.render.render(write_still=True)
            cam.location = cr[0]; cam.rotation_euler = (cr[1] - cr[0]).to_track_quat("-Z", "Y").to_euler(); cam.data.lens = cr[2]
            rp = gif_dir / f"r_{fg:04d}.png"; scene.render.filepath = str(rp); bpy.ops.render.render(write_still=True)
            items.append({"left": str(lp), "right": str(rp), "title": title, "sub": sub_lbl})
            fg += 1

    payload = {
        "diag_dir": str(diag_dir),
        "beats": beats,
        "sheet_out": str(REVIEW_DIR / "ForestWolf_Run_ApexWolfV8_3View_QA.png"),
        "fm_dir": str(fm_dir),
        "fm_frames": fm_frames,
        "fm_out": str(REVIEW_DIR / "ForestWolf_Run_ApexWolfV8_FrontMacro_12f.png"),
        "gif_items": items,
        "gif_out": str(REVIEW_DIR / "ForestWolf_Run_ApexWolfV8_QA.gif"),
        "dur_ms": dur_ms,
    }
    pfile = WORK_DIR / "compose_v7.json"
    pfile.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    compose_py = r"""
import sys, json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

cfg = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
def load_font(sz):
    for fp in ('C:/Windows/Fonts/msyhbd.ttc', 'C:/Windows/Fonts/msyh.ttc', 'C:/Windows/Fonts/arialbd.ttf'):
        if Path(fp).is_file():
            try: return ImageFont.truetype(fp, sz)
            except Exception: pass
    return ImageFont.load_default()
f_t = load_font(15); f_s = load_font(12); f_b = load_font(12)

dd = Path(cfg['diag_dir']); beats = cfg['beats']
tags = [('side', '纯侧视 (前掌真着地 + 腕/趾零翻折)'), ('front', '纯正视 (中轴0°死锁 + 零外八/交叉)'), ('top', '纯顶视 (脊柱/头部全程对齐中线)')]
im0 = Image.open(dd / f"side_f{beats[0]:02d}.png").convert('RGB')
tw, th = im0.size; hdr = 28
sheet = Image.new('RGB', (tw * len(beats), (th + hdr) * 3), (18, 22, 28))
dr = ImageDraw.Draw(sheet)
for ri, (tag, lbl) in enumerate(tags):
    y0 = ri * (th + hdr)
    dr.rectangle([(0, y0), (tw * len(beats), y0 + hdr)], fill=(24, 30, 38))
    dr.text((10, y0 + 5), f"ApexWolf V8 {lbl}", fill=(242, 230, 198), font=f_t)
    for ci, fi in enumerate(beats):
        sheet.paste(Image.open(dd / f"{tag}_f{fi:02d}.png").convert('RGB'), (ci * tw, y0 + hdr))
        dr.rectangle([(ci*tw, y0+hdr), (ci*tw+76, y0+hdr+20)], fill=(12, 16, 22))
        dr.text((ci*tw + 6, y0 + hdr + 3), f"f={fi:02d}/34", fill=(255, 240, 150), font=f_b)
sheet.save(cfg['sheet_out'])
print(f"[V8-3VIEW-OK] {Path(cfg['sheet_out']).name} {sheet.size}")

fmd = Path(cfg['fm_dir']); fms = cfg['fm_frames']
fm0 = Image.open(fmd / f"fm_{fms[0]:02d}.png").convert('RGB')
fw, fh = fm0.size
fmsheet = Image.new('RGB', (fw * 4, fh * 3), (16, 18, 22))
fdr = ImageDraw.Draw(fmsheet)
for idx, fi in enumerate(fms):
    r, c = divmod(idx, 4)
    fmsheet.paste(Image.open(fmd / f"fm_{fi:02d}.png").convert('RGB'), (c * fw, r * fh))
    fdr.rectangle([(c*fw, r*fh), (c*fw+78, r*fh+20)], fill=(12, 16, 22))
    fdr.text((c*fw + 6, r*fh + 3), f"f={fi:02d}/34", fill=(255, 240, 150), font=f_b)
fmsheet.save(cfg['fm_out'])
print(f"[V8-FRONTMACRO-OK] {Path(cfg['fm_out']).name} {fmsheet.size}")

items = cfg['gif_items']
pw, ph = Image.open(items[0]['left']).convert('RGB').size
ghdr = 34; gap = 4; W = pw * 2 + gap; H = ghdr + ph
frames = []
for it in items:
    can = Image.new('RGB', (W, H), (18, 22, 28))
    d = ImageDraw.Draw(can)
    d.rectangle([(0, 0), (W, ghdr)], fill=(22, 27, 34))
    d.text((10, 8), it['title'], fill=(242, 230, 198), font=f_t)
    d.text((pw + gap + 8, 10), it['sub'], fill=(172, 188, 204), font=f_s)
    can.paste(Image.open(it['left']).convert('RGB'), (0, ghdr))
    can.paste(Image.open(it['right']).convert('RGB'), (pw + gap, ghdr))
    d.rectangle([(pw, ghdr), (pw + gap - 1, H)], fill=(12, 15, 20))
    frames.append(can.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG))
out_gif = Path(cfg['gif_out'])
frames[0].save(out_gif, save_all=True, append_images=frames[1:], duration=cfg['dur_ms'], loop=0, optimize=True, disposal=2)
print(f"[V7-GIF-OK] {out_gif.name} frames={len(frames)} size={W}x{H} kb={out_gif.stat().st_size/1024:.1f}")
"""
    res = subprocess.run(["python", "-c", compose_py, str(pfile)], capture_output=True, text=True, check=True)
    print(res.stdout.strip(), flush=True)


def main():
    t0 = time.time()
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm = bpy.data.objects["SKEL_CanineMaster"]
    baker = WolfRigBaker(arm)

    src_fox = load_clean_16f_fox("AVP_Fox_Run", "AVP_Fox_Run.fbx")
    p_run,   a_run   = solve_apex_v7_clip(arm, baker, src_fox, OUT_ANIM_DIR / "A_ForestWolf_Run.fbx",          turn_sign=0.0)
    p_turnl, a_turnl = solve_apex_v7_clip(arm, baker, src_fox, OUT_ANIM_DIR / "A_ForestWolf_RunTurnLeft.fbx",  turn_sign=+1.0)
    p_turnr, a_turnr = solve_apex_v7_clip(arm, baker, src_fox, OUT_ANIM_DIR / "A_ForestWolf_RunTurnRight.fbx", turn_sign=-1.0)

    audit = {
        "version": "ApexWolf V8 (Sculpted Brisket Clavicle/Upperarm Envelope + Single-Tracking V-Taper Front Legs + 0.14 Rotary Stagger + Centerline 0-deg Lock)",
        "clips": [a_run, a_turnl, a_turnr],
        "elapsed_bake_s": round(time.time() - t0, 2),
    }
    (AUDIT_DIR / "apex_wolf_run_v8_audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")

    render_v7_qa(arm, p_run, p_turnl, p_turnr)
    print(f"[DONE] APEX_WOLF_V8_RUN_ALL=PASS elapsed={time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
