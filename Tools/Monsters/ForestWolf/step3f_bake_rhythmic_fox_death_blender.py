"""Stage 3 Step 3f: Production Rhythmic Non-Linear Death Animation for ForestWolf (SKEL_CanineMaster, 41 bones).

User-approved Candidate 2 (AVP Fox studio death source -> SK_ForestWolf Catmull-Rom 60fps retarget)
upgraded with a pure-NumPy monotone Fritsch-Carlson PCHIP non-linear rhythmic time-warp:
  - Beat 1 (0.00..0.15s | ~1.93x FAST):  Instant visceral mortal hit snap-duck
  - Beat 2 (0.15..0.31s | ~1.16x WHIP):  Agonizing head-up pain gasp & 26 deg jaw yelp
  - Beat 3 (0.31..0.69s | ~0.72x HANG):  Suspended balance-loss stagger fighting gravity
  - Beat 4 (0.69..0.99s | ~1.73x SLAM):  Accelerating gravity 52kg flank crash + delayed skull slap
  - Beat 5 (0.99..1.52s | ~0.64x HEAVY): Damped dying head rebound, slack jaw & bushy tail slap
  - Beat 6 (1.52..2.00s | ->0.00x REST): Final chest exhale & C1 cubic ease-out to dead stillness

Exports directly to production:
  - F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Animations/A_ForestWolf_Death.fbx (120f / 2.00s @ 60fps)
  - F:/FPSGAMEData/ArtProduction/ForestWolf/Stage3_Anims/death_rhythmic_audit.json
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Quaternion, Vector

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from step3b_bake_forest_wolf_batch2_blender import WolfRigBaker, snapshot_pose
from step3e_retarget_avp_deaths_3way_blender import (
    AvpFbxDeathSource,
    aim_bone_world,
    clamp,
    lerp,
    set_bone_world_delta_exact,
    smootherstep,
    soft_cap_signed,
    soft_clamp_dir_above_floor,
)

MASTER_BLEND = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Master/SK_ForestWolf_Master.blend")
REF_DIR      = Path(r"F:/FPSGAMEData/ArtProduction/ForestWolf/Stage3_Anims/AvpDeathRefs")
OUT_ANIM_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Animations")
AUDIT_DIR    = Path(r"F:/FPSGAMEData/ArtProduction/ForestWolf/Stage3_Anims")

OUT_ANIM_DIR.mkdir(parents=True, exist_ok=True)
AUDIT_DIR.mkdir(parents=True, exist_ok=True)

FPS = 60
N_OUT = 120  # 1.983s / 2.00s @ 60fps (exact production Batch 2 length!)

# Non-linear rhythmic time-warp knots: (u_raw in output 2.00s, u_src in AVP_Fox_Death 65f)
# Strictly monotone increasing -> evaluated with pure-NumPy Fritsch-Carlson PCHIP (C1 smooth, zero overshoot!).
RHYTHM_KNOTS_X = np.array([0.000, 0.075, 0.155, 0.345, 0.495, 0.760, 0.910, 1.000], dtype=np.float64)
RHYTHM_KNOTS_Y = np.array([0.000, 0.145, 0.238, 0.375, 0.635, 0.805, 0.945, 1.000], dtype=np.float64)


class MonotonePchip1D:
    """Pure-NumPy Fritsch-Carlson monotone cubic Hermite interpolator (zero scipy dependency inside Blender)."""

    def __init__(self, x: np.ndarray, y: np.ndarray, end_slope_zero: bool = True):
        self.x = np.asarray(x, dtype=np.float64)
        self.y = np.asarray(y, dtype=np.float64)
        h = np.diff(self.x)
        delta = np.diff(self.y) / h
        n = len(self.x)
        m = np.zeros(n, dtype=np.float64)

        # Interior tangents via weighted harmonic mean (strictly preserves monotonicity)
        for k in range(1, n - 1):
            if delta[k - 1] * delta[k] <= 0.0:
                m[k] = 0.0
            else:
                w1 = 2.0 * h[k] + h[k - 1]
                w2 = h[k] + 2.0 * h[k - 1]
                m[k] = (w1 + w2) / (w1 / delta[k - 1] + w2 / delta[k])

        # Left endpoint slope: punchy immediate snap-in (capped to 2.2 * delta[0] to prevent overshoot)
        m0 = ((2.0 * h[0] + h[1]) * delta[0] - h[0] * delta[1]) / (h[0] + h[1])
        if m0 * delta[0] <= 0.0:
            m0 = 0.0
        elif abs(m0) > 2.2 * abs(delta[0]):
            m0 = 2.2 * delta[0]
        m[0] = m0

        # Right endpoint slope: exact 0.0 for smooth dead stillness at final frame
        if end_slope_zero:
            m[-1] = 0.0
        else:
            mn = ((2.0 * h[-1] + h[-2]) * delta[-1] - h[-1] * delta[-2]) / (h[-1] + h[-2])
            m[-1] = max(0.0, min(2.2 * delta[-1], mn))

        self.h = h
        self.m = m

    def eval_and_deriv(self, u: float) -> tuple[float, float]:
        u_c = clamp(u, float(self.x[0]), float(self.x[-1]))
        idx = int(np.searchsorted(self.x, u_c, side="right")) - 1
        idx = max(0, min(idx, len(self.x) - 2))
        hk = self.h[idx]
        t = (u_c - self.x[idx]) / hk
        t2 = t * t
        t3 = t2 * t
        h00 = 2.0 * t3 - 3.0 * t2 + 1.0
        h10 = t3 - 2.0 * t2 + t
        h01 = -2.0 * t3 + 3.0 * t2
        h11 = t3 - t2
        val = h00 * self.y[idx] + h10 * hk * self.m[idx] + h01 * self.y[idx + 1] + h11 * hk * self.m[idx + 1]

        dh00 = 6.0 * t2 - 6.0 * t
        dh10 = 3.0 * t2 - 4.0 * t + 1.0
        dh01 = -6.0 * t2 + 6.0 * t
        dh11 = 3.0 * t2 - 2.0 * t
        deriv = (dh00 * self.y[idx] + dh01 * self.y[idx + 1]) / hk + dh10 * self.m[idx] + dh11 * self.m[idx + 1]
        return float(clamp(val, 0.0, 1.0)), float(max(0.0, deriv))


def bake_rhythmic_fox_death() -> dict:
    t0 = time.time()
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm = bpy.data.objects["SKEL_CanineMaster"]
    baker = WolfRigBaker(arm)

    src = AvpFbxDeathSource(
        "AVP_Fox_Rhythmic",
        "Fox_ ",
        REF_DIR / "AVP_Fox_Death.fbx",
        REF_DIR / "AVP_Fox_IdleBreathe.fbx",
    )
    warp = MonotonePchip1D(RHYTHM_KNOTS_X, RHYTHM_KNOTS_Y, end_slope_zero=True)

    pfx = src.pfx
    q_id = Quaternion((1.0, 0.0, 0.0, 0.0))
    rest_len = {b.name: float(b.length) for b in arm.data.bones}
    wolf_pel_stand_z = float(baker.rest_head["pelvis"].z)  # 65.0 cm
    wolf_pel_rest_z = 15.6  # measured SK_ForestWolf flank rest height (cm)
    scale_xy = wolf_pel_stand_z / max(src.pel_z_stand, 10.0)

    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")

    key_poses: list[dict] = []
    speed_profile: list[float] = []
    u_src_profile: list[float] = []
    frame_telemetry: list[dict] = []

    for fi in range(N_OUT):
        u_raw = fi / float(N_OUT - 1)
        u_src, rate = warp.eval_and_deriv(u_raw)
        speed_profile.append(rate)
        u_src_profile.append(u_src)

        baker.reset_pose()

        # 1. Pelvis translation & orientation (smooth height remap + subtle 0.35cm dying exhale settle)
        p_s = src.sample_pos(f"{pfx}Pelvis", u_src)
        pel_x = (p_s.x - src.pel0.x) * scale_xy
        pel_y = (p_s.y - src.pel0.y) * scale_xy
        z_frac = (p_s.z - src.pel_z_rest) / max(src.pel_z_stand - src.pel_z_rest, 1.0)
        exhale_settle = smootherstep((u_src - 0.72) / 0.24)
        pel_z_abs = wolf_pel_rest_z + (wolf_pel_stand_z - wolf_pel_rest_z) * z_frac - 0.35 * exhale_settle

        dq_pel = src.sample_delta(f"{pfx}Pelvis", u_src)
        e_pel = dq_pel.to_euler("XYZ")
        roll_deg = soft_cap_signed(math.degrees(e_pel.y), 78.0, 90.0)
        dq_pel_use = Euler((e_pel.x, math.radians(roll_deg), e_pel.z), "XYZ").to_quaternion().normalized()

        pel_world_off = Vector((pel_x, pel_y, pel_z_abs - wolf_pel_stand_z))
        arm.pose.bones["pelvis"].location = baker.rest_rot["pelvis"].inverted() @ pel_world_off
        set_bone_world_delta_exact(arm, baker, "pelvis", dq_pel_use)
        bpy.context.view_layer.update()

        flat_body = smootherstep((abs(roll_deg) - 46.0) / 38.0)
        dead_settle = smootherstep((u_src - 0.70) / 0.28)

        # 2. Spine chain (distribute Spine & Spine1 deltas across 4 canine segments + subtle final ribcage exhale)
        dq_sp0 = src.sample_delta(f"{pfx}Spine", u_src)
        dq_sp1 = src.sample_delta(f"{pfx}Spine1", u_src)
        rel_s1 = (dq_sp0 @ dq_pel.inverted()).normalized()
        rel_s2 = (dq_sp1 @ dq_sp0.inverted()).normalized()
        q_acc = dq_pel_use
        for bn, rq, w in (
            ("spine_01", rel_s1, 0.50),
            ("spine_02", rel_s1, 0.50),
            ("spine_03", rel_s2, 0.50),
            ("chest",    rel_s2, 0.50),
        ):
            q_acc = (q_id.slerp(rq, w) @ q_acc).normalized()
            if bn == "chest" and exhale_settle > 1e-4:
                # Subtle ribcage gravity collapse on final breath
                q_exhale = Euler((math.radians(1.6 * exhale_settle), 0.0, 0.0), "XYZ").to_quaternion()
                q_acc = (q_exhale @ q_acc).normalized()
            set_bone_world_delta_exact(arm, baker, bn, q_acc)
            bpy.context.view_layer.update()

        # 3. Neck & Head: studio motion + gravity cheek drop + C-infinity floor cushion
        dq_nk0 = src.sample_delta(f"{pfx}Neck", u_src)
        dq_nk2 = src.sample_delta(f"{pfx}Neck2", u_src)
        dq_hd  = src.sample_delta(f"{pfx}Head", u_src)
        rel_nk1 = (dq_nk0 @ dq_sp1.inverted()).normalized()
        rel_nk2 = (dq_nk2 @ dq_nk0.inverted()).normalized()
        rel_hd  = (dq_hd  @ dq_nk2.inverted()).normalized()

        q_head_acc = q_acc
        for bn, rq, fz_flat, g_pull in (
            ("neck_01", rel_nk1, 11.4, 0.14),
            ("neck_02", rel_nk2, 10.0, 0.22),
            ("head",    rel_hd,   8.6, 0.30),
        ):
            q_head_acc = (rq @ q_head_acc).normalized()
            rest_d = (baker.rest_tail[bn] - baker.rest_head[bn]).normalized()
            des_d = (q_head_acc @ rest_d).normalized()
            if flat_body > 0.05:
                des_d = (des_d + Vector((0.0, 0.0, -g_pull * flat_body * (0.4 + 0.6 * dead_settle)))).normalized()
            org = arm.pose.bones[bn].head.copy()
            fz_use = lerp(4.0, fz_flat, flat_body)
            clamped_d = soft_clamp_dir_above_floor(org, des_d, rest_len[bn], fz_use, eps=2.4)
            q_fix = ((q_head_acc @ rest_d).normalized()).rotation_difference(clamped_d)
            q_head_acc = (q_fix @ q_head_acc).normalized()
            set_bone_world_delta_exact(arm, baker, bn, q_head_acc)
            bpy.context.view_layer.update()

        # 4. Jaw, Tongue & Ears synced to AVP Fox's EXACT rhythmic beats!
        #    - Sharp pain yelp (26 deg) at u_src=0.23 head-up apex
        #    - Brief clench during stagger/crash (u_src=0.38..0.54)
        #    - Slack drop on skull slap (u_src=0.62) + final limp dying breath (u_src=0.72)
        yelp_gasp = math.exp(-0.5 * ((u_src - 0.23) / 0.075) ** 2)
        slap_drop = math.exp(-0.5 * ((u_src - 0.63) / 0.070) ** 2)
        last_breath = math.exp(-0.5 * ((u_src - 0.72) / 0.065) ** 2)
        jaw_open_deg = (
            26.0 * yelp_gasp
            + 5.5 * slap_drop
            + 3.5 * last_breath
            + 12.5 * smootherstep((u_src - 0.50) / 0.30)
        )
        arm.pose.bones["jaw"].rotation_quaternion = (
            baker.rest_rot["jaw"].inverted()
            @ Euler((math.radians(jaw_open_deg), 0.0, 0.0), "XYZ").to_quaternion()
            @ baker.rest_rot["jaw"]
        ).normalized()
        arm.pose.bones["tongue_01"].rotation_quaternion = Euler((math.radians(9.0 * dead_settle), 0.0, 0.0), "XYZ").to_quaternion()
        arm.pose.bones["tongue_02"].rotation_quaternion = Euler((math.radians(13.0 * dead_settle), 0.0, 0.0), "XYZ").to_quaternion()
        bpy.context.view_layer.update()

        for ebn in ("ear_01_l", "ear_02_l", "ear_01_r", "ear_02_r"):
            pb_e = arm.pose.bones[ebn]
            is_left_e = ebn.endswith("_l")
            is_top_e = (is_left_e and src.fall_side_x < 0.0) or ((not is_left_e) and src.fall_side_x > 0.0)
            droop_sign = -1.0 if is_left_e else +1.0
            # Pin ears back sharply during hit/pain gasp, then flop with gravity on ground
            pain_pin = 14.0 * yelp_gasp
            base_q = Euler((
                math.radians((-18.0 if is_top_e else -26.0) * flat_body - pain_pin),
                math.radians((droop_sign * 26.0 if is_top_e else -droop_sign * 18.0) * flat_body),
                0.0,
            ), "XYZ").to_quaternion()
            pb_e.rotation_quaternion = base_q
            bpy.context.view_layer.update()
            e_head = pb_e.head.copy()
            e_dir = (pb_e.tail - pb_e.head).normalized()
            if e_head.z + e_dir.z * rest_len[ebn] < 1.6:
                c_dir = soft_clamp_dir_above_floor(e_head, e_dir, rest_len[ebn], 1.8, eps=1.4)
                aim_bone_world(arm, baker, ebn, c_dir)
                bpy.context.view_layer.update()

        # 5. Front Legs (FL & FR)
        for side, s_tag in (("r", "R"), ("l", "L")):
            dq_cl = src.sample_delta(f"{pfx}{s_tag} Clavicle", u_src)
            rel_cl = (dq_cl @ dq_sp1.inverted()).normalized()
            set_bone_world_delta_exact(arm, baker, f"clavicle_{side}", (q_id.slerp(rel_cl, 0.65) @ q_acc).normalized())
            bpy.context.view_layer.update()

            is_top_leg = (side == "l" and src.fall_side_x < 0.0) or (side == "r" and src.fall_side_x > 0.0)
            grav_z = (-0.28 * dead_settle) if is_top_leg else (-0.08 * dead_settle)
            fz_map = [
                (f"upperarm_{side}", lerp(28.0, 6.2, flat_body), 0.35),
                (f"forearm_{side}",  lerp(11.0, 4.4, flat_body), 0.75),
                (f"hand_{side}",     lerp( 3.4, 3.2, flat_body), 1.00),
            ]
            for bn, fz, gw in fz_map:
                rest_d = (baker.rest_tail[bn] - baker.rest_head[bn]).normalized()
                tgt_d = src.sample_seg_dir(bn, u_src, rest_d)
                if abs(grav_z) > 1e-4:
                    tgt_d = (tgt_d + Vector((0.0, 0.0, grav_z * gw))).normalized()
                org = arm.pose.bones[bn].head.copy()
                tgt_d = soft_clamp_dir_above_floor(org, tgt_d, rest_len[bn], fz, eps=2.4)
                aim_bone_world(arm, baker, bn, tgt_d)
                bpy.context.view_layer.update()

            bn_toe = f"front_toe_{side}"
            dq_f0 = src.sample_delta(f"{pfx}{s_tag} Finger0", u_src)
            rest_t = (baker.rest_tail[bn_toe] - baker.rest_head[bn_toe]).normalized()
            tgt_t = (dq_f0 @ rest_t).normalized()
            if abs(grav_z) > 1e-4:
                tgt_t = (tgt_t + Vector((0.0, 0.0, grav_z * 0.5))).normalized()
            org_t = arm.pose.bones[bn_toe].head.copy()
            aim_bone_world(arm, baker, bn_toe, soft_clamp_dir_above_floor(org_t, tgt_t, rest_len[bn_toe], lerp(1.0, 2.0, flat_body), eps=1.8))
            bpy.context.view_layer.update()

        # 6. Hind Legs (HL & HR)
        for side, s_tag in (("r", "R"), ("l", "L")):
            is_top_leg = (side == "l" and src.fall_side_x < 0.0) or (side == "r" and src.fall_side_x > 0.0)
            grav_z = (-0.30 * dead_settle) if is_top_leg else (-0.08 * dead_settle)
            fz_map = [
                (f"thigh_{side}", lerp(30.0, 6.8, flat_body), 0.35),
                (f"calf_{side}",  lerp(15.0, 4.6, flat_body), 0.75),
                (f"hock_{side}",  lerp( 3.6, 3.2, flat_body), 1.00),
            ]
            for bn, fz, gw in fz_map:
                rest_d = (baker.rest_tail[bn] - baker.rest_head[bn]).normalized()
                tgt_d = src.sample_seg_dir(bn, u_src, rest_d)
                if abs(grav_z) > 1e-4:
                    tgt_d = (tgt_d + Vector((0.0, 0.0, grav_z * gw))).normalized()
                org = arm.pose.bones[bn].head.copy()
                tgt_d = soft_clamp_dir_above_floor(org, tgt_d, rest_len[bn], fz, eps=2.4)
                aim_bone_world(arm, baker, bn, tgt_d)
                bpy.context.view_layer.update()

            bn_toe = f"rear_toe_{side}"
            dq_ft = src.sample_delta(f"{pfx}{s_tag} Foot", u_src)
            rest_t = (baker.rest_tail[bn_toe] - baker.rest_head[bn_toe]).normalized()
            tgt_t = (dq_ft @ rest_t).normalized()
            if abs(grav_z) > 1e-4:
                tgt_t = (tgt_t + Vector((0.0, 0.0, grav_z * 0.5))).normalized()
            org_t = arm.pose.bones[bn_toe].head.copy()
            aim_bone_world(arm, baker, bn_toe, soft_clamp_dir_above_floor(org_t, tgt_t, rest_len[bn_toe], lerp(1.0, 2.0, flat_body), eps=1.8))
            bpy.context.view_layer.update()

        # 7. 6-segment Canine Tail direct retarget with subtle whip-lag behind torso impact!
        for seg_idx, (tbn, fz_t) in enumerate((("tail_01", 5.8), ("tail_02", 5.0), ("tail_03", 4.4), ("tail_04", 3.8))):
            # Progressive tip follow-through delay (0.00 -> 0.035 u_src) so bushy tail whips & slaps AFTER pelvis hits!
            u_tail = clamp(u_src - seg_idx * 0.011 * (1.0 - smootherstep((u_src - 0.85) / 0.15)), 0.0, 1.0)
            rest_d = (baker.rest_tail[tbn] - baker.rest_head[tbn]).normalized()
            tgt_d = src.sample_seg_dir(tbn, u_tail, rest_d)
            org = arm.pose.bones[tbn].head.copy()
            aim_bone_world(arm, baker, tbn, soft_clamp_dir_above_floor(org, tgt_d, rest_len[tbn], lerp(8.0, fz_t, flat_body), eps=2.0))
            bpy.context.view_layer.update()

        key_poses.append(snapshot_pose(arm))

        if fi % 10 == 0 or fi in (9, 19, 41, 59, 64, 91, N_OUT - 1):
            frame_telemetry.append({
                "f": fi,
                "t_s": round(fi / float(FPS), 3),
                "u_src": round(u_src, 3),
                "rate": round(rate, 2),
                "pelZ": round(float(arm.pose.bones["pelvis"].head.z), 1),
                "headZ": round(float(arm.pose.bones["head"].head.z), 1),
                "roll": round(roll_deg, 1),
            })

    # Quaternion sign continuity across all 41 bones
    for bn in arm.pose.bones.keys():
        qs = np.array([[p[bn][1].w, p[bn][1].x, p[bn][1].y, p[bn][1].z] for p in key_poses], dtype=float)
        for fi in range(1, N_OUT):
            if np.dot(qs[fi], qs[fi - 1]) < 0.0:
                qs[fi] *= -1.0
        for fi in range(N_OUT):
            key_poses[fi][bn] = (key_poses[fi][bn][0], Quaternion((qs[fi, 0], qs[fi, 1], qs[fi, 2], qs[fi, 3])).normalized())

    # Keyframe onto action & verify deformed mesh bounds + max step angular delta
    if arm.animation_data is None:
        arm.animation_data_create()
    act = bpy.data.actions.new(name="A_ForestWolf_Death")
    arm.animation_data.action = act

    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = 0
    scene.frame_end = N_OUT - 1

    for fi in range(N_OUT):
        scene.frame_set(fi)
        snap = key_poses[fi]
        for bn, (loc, q) in snap.items():
            pb = arm.pose.bones[bn]
            pb.location = loc
            pb.rotation_quaternion = q
            if bn == "pelvis":
                pb.keyframe_insert(data_path="location", frame=fi)
            pb.keyframe_insert(data_path="rotation_quaternion", frame=fi)

    # Check end angular velocity & peak velocity
    max_pel_step_deg = 0.0
    end_pel_step_deg = 0.0
    for fi in range(1, N_OUT):
        q0 = key_poses[fi - 1]["pelvis"][1]
        q1 = key_poses[fi]["pelvis"][1]
        ang = math.degrees(2.0 * math.acos(clamp(abs(q0.dot(q1)), 0.0, 1.0)))
        max_pel_step_deg = max(max_pel_step_deg, ang)
        if fi == N_OUT - 1:
            end_pel_step_deg = ang

    # Final frame exact telemetry + deformed mesh audit
    scene.frame_set(N_OUT - 1)
    bpy.context.view_layer.update()
    pel_end = arm.pose.bones["pelvis"].head.copy()
    ch_end  = arm.pose.bones["chest"].head.copy()
    hd_end  = arm.pose.bones["head"].head.copy()
    sn_end  = arm.pose.bones["head"].tail.copy()
    jw_end  = arm.pose.bones["jaw"].tail.copy()

    deps = bpy.context.evaluated_depsgraph_get()
    wolf_me_obj = bpy.data.objects["SK_ForestWolf"]
    eval_ob = wolf_me_obj.evaluated_get(deps)
    eval_me = eval_ob.to_mesh()
    mw = eval_ob.matrix_world
    zs = [float((mw @ v.co).z) for v in eval_me.vertices]
    head_zs = [float((mw @ v.co).z) for v in eval_me.vertices if ((mw @ v.co) - hd_end).length < 22.0]
    eval_ob.to_mesh_clear()

    # Export directly to production A_ForestWolf_Death.fbx!
    out_fbx = OUT_ANIM_DIR / "A_ForestWolf_Death.fbx"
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

    center_end = (pel_end + ch_end + hd_end) / 3.0
    audit = {
        "clip": "A_ForestWolf_Death",
        "source": "AVP_Fox_Death (Candidate 2) + Monotone PCHIP Non-Linear Rhythm",
        "frames": N_OUT,
        "fps": FPS,
        "duration_s": round((N_OUT - 1) / float(FPS), 3),
        "speed_min_active": round(min(speed_profile[1:-12]), 2),
        "speed_max": round(max(speed_profile), 2),
        "speed_end": round(speed_profile[-1], 4),
        "max_pelvis_step_deg": round(max_pel_step_deg, 2),
        "end_pelvis_step_deg": round(end_pel_step_deg, 4),
        "fall_side": "Left (+X)",
        "center_end_xy": [round(center_end.x, 1), round(center_end.y, 1)],
        "head_end_xy": [round(hd_end.x, 1), round(hd_end.y, 1)],
        "final_pelvisZ": round(pel_end.z, 1),
        "final_chestZ": round(ch_end.z, 1),
        "final_headZ": round(hd_end.z, 1),
        "final_snoutZ": round(sn_end.z, 1),
        "final_jawZ": round(jw_end.z, 1),
        "final_FL_Z": round(float(arm.pose.bones["front_toe_l"].tail.z), 1),
        "final_FR_Z": round(float(arm.pose.bones["front_toe_r"].tail.z), 1),
        "final_HL_Z": round(float(arm.pose.bones["rear_toe_l"].tail.z), 1),
        "final_HR_Z": round(float(arm.pose.bones["rear_toe_r"].tail.z), 1),
        "final_tail4Z": round(float(arm.pose.bones["tail_04"].tail.z), 1),
        "mesh_p01_z_cm": round(float(np.percentile(zs, 1.0)), 2),
        "head_mesh_min_z_cm": round(min(head_zs), 2) if head_zs else 999.0,
        "recommended_soft_handoff_s": 0.98,
        "recommended_death_anim_fraction": 0.50,
        "beats_telemetry": frame_telemetry,
        "fbx": str(out_fbx),
        "elapsed_s": round(time.time() - t0, 1),
    }
    (AUDIT_DIR / "death_rhythmic_audit.json").write_text(
        json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(
        f"[RHYTHMIC-FOX-OK] {out_fbx.name} {N_OUT}f ({audit['duration_s']:.3f}s) | "
        f"rate=[{audit['speed_min_active']:.2f}x..{audit['speed_max']:.2f}x -> {audit['speed_end']:.3f}x] "
        f"endStep={audit['end_pelvis_step_deg']:.3f}deg/f | "
        f"pelZ={audit['final_pelvisZ']} chZ={audit['final_chestZ']} hdZ={audit['final_headZ']} "
        f"snZ={audit['final_snoutZ']} hdMeshMin={audit['head_mesh_min_z_cm']:+.2f}cm | "
        f"FL={audit['final_FL_Z']} FR={audit['final_FR_Z']} HL={audit['final_HL_Z']} HR={audit['final_HR_Z']}",
        flush=True,
    )
    for row in frame_telemetry:
        print(
            f"  f={row['f']:3d} ({row['t_s']:4.2f}s) u_src={row['u_src']:.3f} rate={row['rate']:4.2f}x | "
            f"pelZ={row['pelZ']:4.1f} headZ={row['headZ']:4.1f} roll={row['roll']:+5.1f}deg",
            flush=True,
        )
    return audit


if __name__ == "__main__":
    bake_rhythmic_fox_death()
