"""Step 2: Author Full 9-Clip 60fps State-Machine Animation Suite for LORD 「烬角圣鹿 (AshenHornbearer)」.

Clips authored directly on SK_AshenHornbearer_Master.blend (74-bone native UE cm skeleton):
  1. A_AshenHornbearer_Idle       (4.00s / 240f, loop)   - Majestic breathing + proud antler survey
  2. A_AshenHornbearer_Walk       (1.40s /  84f, loop)   - 4-beat lateral stag walk (190 cm/s ref)
  3. A_AshenHornbearer_Run        (0.76s /  46f, loop)   - Powerful bounding rotary gallop (480 cm/s ref)
  4. A_AshenHornbearer_HitReact   (0.68s /  41f, once)   - Sharp non-linear impact recoil & recovery
  5. A_AshenHornbearer_Stun       (2.40s / 144f, loop)   - Heavy disoriented groggy antler sway
  6. A_AshenHornbearer_Knockdown  (1.15s /  69f, once)   - Non-linear collapse onto right flank (-> DownLoop[0])
  7. A_AshenHornbearer_DownLoop   (1.80s / 108f, loop)   - Labored grounded struggle on flank
  8. A_AshenHornbearer_GetUp      (1.50s /  90f, once)   - Staggered quadruped rise (front push -> hind rise -> Idle[0])
  9. A_AshenHornbearer_Death      (1.95s / 117f, once)   - Tragic mortal stagger & heavy collapse onto left flank

Features:
  - Non-uniform organic velocity curves (anticipation / burst / impact / damped settle).
  - Analytical 2-Bone Quadruped Leg IK during stance phases (hooves flush at Z=0.0 cm, zero floating!).
  - Exact world-space 480Hz (8 substeps/frame) Verlet + traveling wind-wave physics baked onto all
    6 antler red ribbons (30 bones), tail (4 bones), chest medallion (2 bones), and flank vines (4 bones)
    with ground-plane drape clamping (Z >= 2.0 cm) and seamless loop warm-up!
  - Exports 9 60fps FBXs to F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AshenHornbearer/Animations/
    and renders Cycles OptiX multi-frame contact sheets to F:/FPSGAMEData/ArtReviews/Monsters/AshenHornbearer/R1/Anims/.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

MASTER_BLEND = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AshenHornbearer/Master/SK_AshenHornbearer_Master.blend")
ANIM_DIR     = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AshenHornbearer/Animations")
REVIEW_DIR   = Path(r"F:/FPSGAMEData/ArtReviews/Monsters/AshenHornbearer/R7/Anims")
REVIEW_R3_DIR = Path(r"F:/FPSGAMEData/ArtReviews/Monsters/AshenHornbearer/R7/Anims")
PROD_DIR     = Path(r"F:/FPSGAMEData/ArtProduction/AshenHornbearer/R5")
EQUINE_NPZ   = Path(r"F:/FPSGAMEData/ArtProduction/AshenHornbearer/R5/equine_solved_clips.npz")

for d in (ANIM_DIR, REVIEW_DIR, REVIEW_R3_DIR, PROD_DIR):
    d.mkdir(parents=True, exist_ok=True)

FPS = 60

RIBBON_CHAINS = [
    ("ribbon_l_outer_a", "antler_l", 0.00),
    ("ribbon_l_outer_b", "antler_l", 1.15),
    ("ribbon_l_inner",   "antler_l", 2.05),
    ("ribbon_r_outer_a", "antler_r", 0.55),
    ("ribbon_r_outer_b", "antler_r", 1.70),
    ("ribbon_r_inner",   "antler_r", 2.60),
]

EXTRA_CHAINS = [
    ("tail",            "pelvis",   4, 0.40, 0.35),
    ("vine_flank_l",    "spine_01", 2, 1.30, 0.42),
    ("vine_flank_r",    "spine_01", 2, 2.20, 0.42),
]


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def smoothstep(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def smootherstep(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def world_euler_to_quat(pitch_down_deg: float, yaw_left_deg: float, roll_right_deg: float = 0.0) -> Quaternion:
    """Stag convention (Blender -Y forward, +X left, +Z up):
       pitch_down > 0 tilts nose down / swings hanging limb backward (+Y)
       yaw_left   > 0 turns nose left (+X)
       roll_right > 0 rolls stag clockwise onto its right flank (-X side goes down!)
    """
    return Euler((
        math.radians(pitch_down_deg),
        math.radians(-roll_right_deg),
        math.radians(yaw_left_deg),
    ), "XYZ").to_quaternion()


class StagRigController:
    """Clean FK + Analytical Quadruped Leg IK + 480Hz Verlet Ribbon Physics driver."""

    def __init__(self, arm_obj: bpy.types.Object):
        self.arm = arm_obj
        self.rest_head: dict[str, Vector] = {}
        self.rest_tail: dict[str, Vector] = {}
        self.rest_rot: dict[str, Quaternion] = {}
        self.rest_len: dict[str, float] = {}
        self.parent_of: dict[str, str | None] = {}

        for b in arm_obj.data.bones:
            self.rest_head[b.name] = b.head_local.copy()
            self.rest_tail[b.name] = b.tail_local.copy()
            self.rest_rot[b.name]  = b.matrix_local.to_quaternion()
            self.rest_len[b.name]  = (b.tail_local - b.head_local).length
            self.parent_of[b.name] = b.parent.name if b.parent else None

        # Precompute hoof rest world positions
        self.hoof_rest = {
            "FL": self.rest_tail["front_hoof_l"].copy(),
            "FR": self.rest_tail["front_hoof_r"].copy(),
            "HL": self.rest_tail["hind_hoof_l"].copy(),
            "HR": self.rest_tail["hind_hoof_r"].copy(),
        }

        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.object.mode_set(mode="POSE")
        for pb in arm_obj.pose.bones:
            pb.rotation_mode = "QUATERNION"

    def reset_pose(self):
        for pb in self.arm.pose.bones:
            pb.location = Vector((0.0, 0.0, 0.0))
            pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
            pb.scale = Vector((1.0, 1.0, 1.0))

    def set_pelvis_world_offset(self, offset_cm: Vector):
        pb = self.arm.pose.bones["pelvis"]
        b_rot = self.rest_rot["pelvis"]
        pb.location = b_rot.inverted() @ offset_cm

    def set_bone_world_delta(self, bname: str, pitch_down_deg: float = 0.0, yaw_left_deg: float = 0.0, roll_right_deg: float = 0.0):
        pb = self.arm.pose.bones.get(bname)
        if not pb:
            return
        q_w = world_euler_to_quat(pitch_down_deg, yaw_left_deg, roll_right_deg)
        b_rot = self.rest_rot[bname]
        pb.rotation_quaternion = b_rot.inverted() @ q_w @ b_rot

    def aim_bone_world(self, bname: str, desired_world_dir: Vector, keep_twist: bool = True):
        """Orient a bone so its +Y axis points along desired_world_dir (minimal swing from parent-propagated rest)."""
        pb = self.arm.pose.bones[bname]
        # Compute parent's current world rotation
        par_name = self.parent_of[bname]
        if par_name:
            par_pb = self.arm.pose.bones[par_name]
            # Need updated matrix from depsgraph or direct accumulation
            par_mat = par_pb.matrix.to_3x3()
            par_rest_mat = self.arm.data.bones[par_name].matrix_local.to_3x3()
            parent_delta = (par_mat @ par_rest_mat.inverted()).to_quaternion()
        else:
            parent_delta = Quaternion((1.0, 0.0, 0.0, 0.0))

        rest_dir = (self.rest_tail[bname] - self.rest_head[bname]).normalized()
        cur_zero_dir = (parent_delta @ rest_dir).normalized()
        tgt = desired_world_dir.normalized()
        q_swing_world = cur_zero_dir.rotation_difference(tgt)

        # Express world swing in bone's parent-animated local frame:
        # World orientation of bone with local delta q_loc is:
        #   R_bone_world = parent_delta @ rest_rot @ q_loc
        # We want R_bone_world = q_swing_world @ parent_delta @ rest_rot
        # => q_loc = (parent_delta @ rest_rot)^-1 @ q_swing_world @ (parent_delta @ rest_rot)
        base_q = parent_delta @ self.rest_rot[bname]
        pb.rotation_quaternion = base_q.inverted() @ q_swing_world @ base_q

    def solve_front_leg_ik(
        self,
        side: str,
        hoof_target: Vector,
        knee_hint_y: float = +40.0,
        hoof_pitch_bias: float = 0.0,
        tuck_boost: float = 0.0,
    ):
        """Anatomical 3-segment deer front leg IK (shoulder -> elbow -> carpus -> fetlock -> hoof):
        - STANCE (hoof planted, lift < 2 cm, e.g. Idle / Stun / HitReact / Walk / Charge stance):
          Absorbs vertical crouch naturally at the SHOULDER/ELBOW (humerus angles back +Y, forearm stays solid)
          while keeping the carpus/cannon column straight & weight-bearing — ZERO rubber C-bow distortion!
        - SWING (hoof lifted airborne, lift >= 2 cm, e.g. Walk / Run / ChargeLoop high-step):
          Smoothly engages true deer carpus flexion (carpus protrudes forward -Y, cannon folds cleanly back +Y)!
        """
        b_upper   = f"front_upper_{side}"
        b_forearm = f"front_forearm_{side}"
        b_cannon  = f"front_cannon_{side}"
        b_hoof    = f"front_hoof_{side}"

        lift = max(0.0, hoof_target.z)
        hoof_vec = (self.rest_tail[b_hoof] - self.rest_head[b_hoof])
        swing_frac = clamp(lift / 28.0, 0.0, 1.0)
        fet_off = Vector((-hoof_vec.x * 0.4, -hoof_vec.y * (1.0 - 0.5 * swing_frac), -hoof_vec.z))
        fetlock_target = hoof_target + fet_off

        shoulder_pos = self.arm.pose.bones[b_upper].head.copy()
        l_up = self.rest_len[b_upper]
        l_fa = self.rest_len[b_forearm]
        l_cn = self.rest_len[b_cannon]

        to_tgt = fetlock_target - shoulder_pos
        dist = to_tgt.length
        dir_t = to_tgt.normalized() if dist > 1e-4 else Vector((0.0, 0.0, -1.0))

        # Bend plane: dir_t and backward (+Y) hint
        hint = Vector((0.0, knee_hint_y, 0.0))
        ortho = hint - dir_t * hint.dot(dir_t)
        if ortho.length < 1e-4:
            ortho = Vector((0.0, 1.0, 0.0))
        ortho.normalize()

        # Blend factor: 0.0 = grounded stance column (elbow absorbs crouch!), 1.0 = airborne swing (carpus folds!)
        w_swing = smoothstep((lift - 1.5) / 10.0)

        # --- Solution A (Stance): 2-bone IK at ELBOW (L1 = humerus, L2 = forearm + cannon column!) ---
        # Elbow always bends BACKWARD (+ortho = +Y), keeping forearm + cannon aligned straight over the hoof!
        L1_st = l_up
        L2_st = l_fa + l_cn * 0.998
        dist_st = clamp(dist, abs(L2_st - L1_st) + 4.0, (L1_st + L2_st) * 0.998)
        cos_e = clamp((L1_st * L1_st + dist_st * dist_st - L2_st * L2_st) / (2.0 * L1_st * dist_st), -1.0, 1.0)
        sin_e = math.sqrt(max(0.0, 1.0 - cos_e * cos_e))
        elbow_st = shoulder_pos + dir_t * (L1_st * cos_e) + ortho * (L1_st * sin_e)
        # Keep carpus crisp & aligned on the forearm-to-fetlock line (tiny 1.2 cm organic anterior curve max!)
        carpus_st = elbow_st.lerp(fetlock_target, l_fa / L2_st) - ortho * 1.2

        # --- Solution B (Swing): 2-bone IK at CARPUS (L1 = humerus+forearm, L2 = cannon!) ---
        # Carpus protrudes FORWARD (-ortho = -Y) while cannon tucks gracefully BACKWARD (+Y)!
        L1_sw = l_up + l_fa * 0.992
        L2_sw = l_cn
        dist_sw = clamp(dist, abs(L1_sw - L2_sw) + 6.0, (L1_sw + L2_sw) * 0.996)
        cos_c = clamp((L1_sw * L1_sw + dist_sw * dist_sw - L2_sw * L2_sw) / (2.0 * L1_sw * dist_sw), -1.0, 1.0)
        sin_c = math.sqrt(max(0.0, 1.0 - cos_c * cos_c))
        carpus_sw = shoulder_pos + dir_t * (L1_sw * cos_c) - ortho * (L1_sw * sin_c)
        elbow_sw = shoulder_pos.lerp(carpus_sw, l_up / L1_sw) + ortho * (4.5 + (7.5 + tuck_boost) * clamp(lift / 35.0, 0.0, 1.0))

        # Smoothly blend joint targets between Stance (elbow crouch) and Swing (carpus fold)
        elbow_pos = elbow_st.lerp(elbow_sw, w_swing)
        carpus_pos = carpus_st.lerp(carpus_sw, w_swing)

        self.aim_bone_world(b_upper, elbow_pos - shoulder_pos)
        bpy.context.view_layer.update()
        real_elbow = self.arm.pose.bones[b_forearm].head.copy()
        self.aim_bone_world(b_forearm, carpus_pos - real_elbow)
        bpy.context.view_layer.update()
        real_carpus = self.arm.pose.bones[b_cannon].head.copy()
        self.aim_bone_world(b_cannon, fetlock_target - real_carpus)
        bpy.context.view_layer.update()
        hoof_y = hoof_vec.y + (0.55 * swing_frac + hoof_pitch_bias) * abs(hoof_vec.z)
        hoof_dir = Vector((hoof_vec.x * 0.3, hoof_y, hoof_vec.z))
        self.aim_bone_world(b_hoof, hoof_dir)

    def solve_hind_leg_ik(
        self,
        side: str,
        hoof_target: Vector,
        stifle_boost: float = 0.0,
        hoof_pitch_bias: float = 0.0,
    ):
        """Solve authentic quadruped hind leg IK (hip -> stifle -> hock -> fetlock -> hoof).
        Real deer hind leg: stifle bends FORWARD (-Y), hock bends BACKWARD (+Y)!
        """
        b_thigh   = f"hind_thigh_{side}"
        b_shin    = f"hind_shin_{side}"
        b_cannon  = f"hind_cannon_{side}"
        b_pastern = f"hind_pastern_{side}"
        b_hoof    = f"hind_hoof_{side}"

        lift = max(0.0, hoof_target.z)
        # Distance from fetlock (head of pastern) to hoof sole (tail of hoof)
        p_vec = self.rest_tail[b_hoof] - self.rest_head[b_pastern]
        fetlock_target = hoof_target + Vector((-p_vec.x * 0.3, -p_vec.y * 0.6, -p_vec.z))

        hip_pos = self.arm.pose.bones[b_thigh].head.copy()
        l_th = self.rest_len[b_thigh]
        l_sh = self.rest_len[b_shin]
        l_cn = self.rest_len[b_cannon]

        # Upper thigh+shin act together toward hock; hock sits BACKWARD (+Y) of the hip->fetlock chord!
        to_fet = fetlock_target - hip_pos
        dist_total = to_fet.length
        dir_t = to_fet.normalized() if dist_total > 1e-4 else Vector((0.0, 0.0, -1.0))
        back_hint = Vector((0.0, 1.0, 0.0))
        ortho_back = (back_hint - dir_t * back_hint.dot(dir_t)).normalized()

        # Thigh points down-forward from hip to stifle (clamped >= 4.0 cm so stifle never hyper-extends backward!)
        stifle_fwd = max(
            4.0,
            14.0 + (18.0 + stifle_boost) * clamp(lift / 35.0, 0.0, 1.0) - clamp((fetlock_target.y - hip_pos.y) * 0.20, -14.0, 14.0),
        )
        stifle_dir = (dir_t * 0.88 - ortho_back * (stifle_fwd / max(l_th, 1.0))).normalized()
        self.aim_bone_world(b_thigh, stifle_dir)
        bpy.context.view_layer.update()

        # Now solve exact 2-bone IK from real stifle -> hock -> fetlock_target!
        # Hock bends BACKWARD (+ortho_back)!
        stifle_pos = self.arm.pose.bones[b_shin].head.copy()
        s_to_f = fetlock_target - stifle_pos
        d_sf = s_to_f.length
        max_r = (l_sh + l_cn) * 0.996
        min_r = abs(l_sh - l_cn) + 5.0
        d_c = clamp(d_sf, min_r, max_r)
        d_dir = s_to_f.normalized() if d_sf > 1e-4 else Vector((0.0, 0.0, -1.0))

        cos_a = clamp((l_sh * l_sh + d_c * d_c - l_cn * l_cn) / (2.0 * l_sh * d_c), -1.0, 1.0)
        sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
        ortho_sf = (back_hint - d_dir * back_hint.dot(d_dir)).normalized()
        hock_pos = stifle_pos + d_dir * (l_sh * cos_a) + ortho_sf * (l_sh * sin_a)

        self.aim_bone_world(b_shin, hock_pos - stifle_pos)
        bpy.context.view_layer.update()
        real_hock = self.arm.pose.bones[b_cannon].head.copy()
        self.aim_bone_world(b_cannon, fetlock_target - real_hock)
        bpy.context.view_layer.update()

        # Pastern & hoof
        sw_h = clamp(lift / 28.0, 0.0, 1.0)
        pas_dir = Vector((0.0, -0.22 + 0.55 * sw_h + hoof_pitch_bias, -1.0)).normalized()
        self.aim_bone_world(b_pastern, pas_dir)
        bpy.context.view_layer.update()
        self.aim_bone_world(b_hoof, Vector((0.0, -0.25 + 0.45 * sw_h + hoof_pitch_bias, -1.0)).normalized())


def simulate_chains_480hz(
    ctrl: StagRigController,
    num_frames: int,
    is_loop: bool,
    wind_base_vec,
    wind_gust_amp: float,
    key_bone_poses: list[dict],
    spin_heavy: bool = False,
):
    """Run true 480Hz (8 substeps/frame) world-space Verlet multi-segment cloth/silk physics on:
       - All 6 antler red ribbons (30 bones)
       - Tail (4 bones), chest medallion (2 bones), flank vines (4 bones)
    Enforces ground-plane drape clamping (Z >= 2.0 cm) and seamless looping via 2 warm-up cycles!
    `wind_base_vec` may be either a constant Vector or a callable `f(u) -> Vector` for accelerating/braking charges.
    """
    arm = ctrl.arm
    substeps = 8
    dt = 1.0 / (FPS * substeps)
    gravity = Vector((0.0, 0.0, -980.0))

    def eval_wind(u_val: float) -> Vector:
        return wind_base_vec(u_val) if callable(wind_base_vec) else wind_base_vec

    # Build chain descriptors: (prefix, parent_bone, n_segs, phase, stiffness, drag_per_sec, floor_z, wind_scale)
    # R10 Heavy Ceremonial Brocade Banners: high drag (9.8) + heavy progressive gravity (-2800..-3700) + slow sway
    # so ribbons glide with undeniable physical weight & NEVER twitch or flip wildly above the antlers!
    chains = []
    for prefix, par, ph in RIBBON_CHAINS:
        chains.append((prefix, par, 5, ph, 0.08, 9.8, 5.5, 0.42))
    for prefix, par, nseg, ph, ws in EXTRA_CHAINS:
        # Keep tail hair tips cleanly above Z=0 when stag lies on its flank (hair extends ~15 cm past tail_04!)
        fz = 16.5 if prefix == "tail" else 5.0
        chains.append((prefix, par, nseg, ph, 0.18, 6.2, fz, ws))

    # Precompute rest lengths and parent-local anchor offsets for each chain
    chain_defs = []
    for prefix, par, nseg, ph, stiff, drag_rate, floor_z, wscale in chains:
        bnames = [f"{prefix}_{i+1:02d}" for i in range(nseg)]
        lens = [ctrl.rest_len[b] for b in bnames]
        # Anchor offset relative to parent bone rest matrix
        par_mat_inv = arm.data.bones[par].matrix_local.inverted()
        anc_local = par_mat_inv @ ctrl.rest_head[bnames[0]]
        # Rest downward/local directions in parent space (for subtle cloth stiffness/memory)
        rest_dirs_local = [(par_mat_inv.to_3x3() @ (ctrl.rest_tail[b] - ctrl.rest_head[b])).normalized() for b in bnames]
        chain_defs.append({
            "prefix": prefix, "parent": par, "bnames": bnames, "nseg": nseg,
            "lens": lens, "anc_local": anc_local, "rest_dirs_local": rest_dirs_local,
            "phase": ph, "stiff": stiff, "drag": math.exp(-drag_rate * dt), "floor_z": floor_z, "wscale": wscale,
        })

    # Pre-sample parent bone world matrices at every frame (from FK/IK keyframes already stored in key_bone_poses!)
    parent_mats_by_frame: list[dict[str, Matrix]] = []
    unique_parents = sorted({cd["parent"] for cd in chain_defs})
    for f in range(num_frames):
        # Apply primary body pose for frame f
        snap = key_bone_poses[f]
        for bname, (loc, q) in snap.items():
            pb = arm.pose.bones[bname]
            pb.location = loc
            pb.rotation_quaternion = q
        bpy.context.view_layer.update()
        pm = {}
        for p in unique_parents:
            pm[p] = arm.pose.bones[p].matrix.copy()
        parent_mats_by_frame.append(pm)

    # Initialize Verlet particle states at frame 0 rest positions
    states = []
    for cd in chain_defs:
        pmat0 = parent_mats_by_frame[0][cd["parent"]]
        p0 = pmat0 @ cd["anc_local"]
        pts = [p0.copy()]
        cur = p0.copy()
        for k in range(cd["nseg"]):
            d_w = (pmat0.to_3x3() @ cd["rest_dirs_local"][k]).normalized()
            cur = cur + d_w * cd["lens"][k]
            pts.append(cur.copy())
        states.append({
            "pos": [p.copy() for p in pts],
            "prev": [p.copy() for p in pts],
            "anc_prev": p0.copy(),
        })

    # Number of cycles: 2 warm-up cycles for loops; 24-frame static wind pre-roll for one-shots so ribbons start alive!
    total_passes = 3 if is_loop else 1
    recorded_dirs: list[dict[str, list[Vector]]] = [{} for _ in range(num_frames)]

    sim_t = 0.0
    if not is_loop:
        # Warm up frame-0 rest wind & gravity for 0.40s so frame 0 starts smoothly draped, never frozen!
        for _ in range(24 * substeps):
            sim_t += dt
            for ci, cd in enumerate(chain_defs):
                st = states[ci]
                m0 = parent_mats_by_frame[0][cd["parent"]]
                anc = m0 @ cd["anc_local"]
                st["pos"][0] = anc.copy()
                st["prev"][0] = anc.copy()
                is_ribbon = cd["prefix"].startswith("ribbon_")
                for k in range(1, cd["nseg"] + 1):
                    frac = k / cd["nseg"]
                    g_vec = Vector((0.0, 0.0, -2800.0 - 900.0 * frac)) if is_ribbon else gravity
                    pos = st["pos"][k]
                    vel = (pos - st["prev"][k]) * cd["drag"]
                    wf = eval_wind(0.0) * (cd["wscale"] * (0.35 + 0.65 * frac))
                    np_pos = pos + vel + (g_vec + wf) * (dt * dt)
                    if np_pos.z < cd["floor_z"]:
                        np_pos.z = cd["floor_z"]
                    st["prev"][k] = pos.copy()
                    st["pos"][k] = np_pos
                for _ in range(4):
                    st["pos"][0] = anc.copy()
                    for k in range(1, cd["nseg"] + 1):
                        d = st["pos"][k] - st["pos"][k - 1]
                        L = d.length
                        if L > 1e-5:
                            st["pos"][k] = st["pos"][k - 1] + d * (cd["lens"][k - 1] / L)
                        if st["pos"][k].z < cd["floor_z"]:
                            st["pos"][k].z = cd["floor_z"]

    for p_idx in range(total_passes):
        for f in range(num_frames):
            f_next = (f + 1) % num_frames if is_loop else min(f + 1, num_frames - 1)
            for sub in range(substeps):
                alpha = sub / substeps
                sim_t += dt
                for ci, cd in enumerate(chain_defs):
                    st = states[ci]
                    m0 = parent_mats_by_frame[f][cd["parent"]]
                    m1 = parent_mats_by_frame[f_next][cd["parent"]]
                    # Smooth parent interpolation across substep
                    q0, q1 = m0.to_quaternion(), m1.to_quaternion()
                    if q0.dot(q1) < 0.0:
                        q1 = -q1
                    qm = q0.slerp(q1, alpha)
                    tm = m0.translation.lerp(m1.translation, alpha)
                    anc = tm + (qm @ cd["anc_local"])

                    # Pin node 0 rigidly to moving antler/torso anchor & track substep anchor displacement
                    d_anc = anc - st["anc_prev"]
                    st["anc_prev"] = anc.copy()
                    st["pos"][0] = anc.copy()
                    st["prev"][0] = anc.copy()

                    ph = cd["phase"]
                    wscale = cd["wscale"]
                    is_ribbon = cd["prefix"].startswith("ribbon_")
                    is_tail = (cd["prefix"] == "tail")

                    for k in range(1, cd["nseg"] + 1):
                        frac = k / cd["nseg"]
                        pos = st["pos"][k]
                        prev = st["prev"][k]
                        if spin_heavy and (is_ribbon or is_tail):
                            # High-angular-speed 360 deg spin: damp & cap velocity RELATIVE to moving anchor
                            # so heavy weighted ceremonial banners sweep gracefully downward/outward (~25..38 deg)
                            # instead of getting left behind as rigid horizontal poles!
                            carry = (0.76 - 0.14 * frac) if is_ribbon else (0.68 - 0.12 * frac)
                            vel_rel = (pos - prev) - d_anc
                            vel_rel *= cd["drag"]
                            max_rel = (190.0 if is_ribbon else 240.0) * dt
                            vr_len = vel_rel.length
                            if vr_len > max_rel:
                                vel_rel *= (max_rel / vr_len)
                            vel = d_anc * carry + vel_rel
                        else:
                            vel = (pos - prev) * cd["drag"]
                            # Cap sudden whip velocity on heavy banners so sharp antler snaps NEVER catapult ribbons skyward!
                            if is_ribbon:
                                max_step = (260.0 if wind_gust_amp < 150.0 else 360.0) * dt
                                v_len = vel.length
                                if v_len > max_step:
                                    vel *= (max_step / v_len)

                        # Slow, stately, low-frequency ceremonial brocade banner billow (ZERO frantic twitching!)
                        wave1 = math.sin(sim_t * 1.9 - frac * 2.4 + ph)
                        wave2 = math.cos(sim_t * 3.1 - frac * 3.6 + ph * 1.4)
                        gust  = 1.0 + 0.28 * math.sin(sim_t * 1.1 + ph * 0.7)

                        u_sim = clamp((f + alpha) / float(max(num_frames, 1)), 0.0, 1.0)
                        wind_f = eval_wind(u_sim) * (gust * wscale * (0.35 + 0.65 * frac))
                        if is_ribbon:
                            # Gentle heavy-silk lateral & trailing billow, strictly zero upward updraft bounce!
                            flutter = Vector((
                                (wind_gust_amp * 0.55) * (0.30 + 0.70 * frac) * (0.68 * wave1 + 0.32 * wave2),
                                (wind_gust_amp * 0.42) * (0.30 + 0.70 * frac) * (0.58 * wave2 + 0.42 * wave1),
                                (wind_gust_amp * 0.05) * frac * math.sin(sim_t * 2.2 - frac * 2.0 + ph),
                            ))
                            wind_f = wind_f + flutter
                            # Heavy gold-trimmed ceremonial banner gravity (-2800..-3700 cm/s^2, extra weighty on 360 spin!)
                            g_eff = Vector((0.0, 0.0, (-3600.0 - 1100.0 * frac) if spin_heavy else (-2800.0 - 900.0 * frac)))
                            stiff_acc = Vector((0.0, 0.0, -cd["stiff"] * (520.0 if spin_heavy else 380.0)))
                        else:
                            wind_f = wind_f + Vector((
                                wind_gust_amp * 0.22 * wscale * frac * wave1,
                                wind_gust_amp * 0.15 * wscale * frac * wave2,
                                0.0,
                            ))
                            g_eff = Vector((0.0, 0.0, -1550.0)) if (spin_heavy and is_tail) else gravity
                            rest_d = (qm @ cd["rest_dirs_local"][k - 1]).normalized()
                            stiff_acc = rest_d * (cd["stiff"] * 280.0 * (1.0 - 0.5 * frac))

                        acc = g_eff + wind_f + stiff_acc
                        new_pos = pos + vel + acc * (dt * dt)

                        # Strict ground-plane drape constraint (Z >= floor_z!)
                        if new_pos.z < cd["floor_z"]:
                            new_pos.z = cd["floor_z"]
                            new_pos.x = lerp(new_pos.x, pos.x, 0.45)
                            new_pos.y = lerp(new_pos.y, pos.y, 0.45)

                        st["prev"][k] = pos.copy()
                        st["pos"][k] = new_pos

                    # 4 iterations of exact segment-length distance constraints + heavy downward-cone ceiling + floor clamp
                    max_up_z = -0.52 if (spin_heavy and is_ribbon) else (0.06 if wind_gust_amp < 150.0 else 0.16)
                    for _ in range(4):
                        st["pos"][0] = anc.copy()
                        for k in range(1, cd["nseg"] + 1):
                            d = st["pos"][k] - st["pos"][k - 1]
                            L = d.length
                            target_L = cd["lens"][k - 1]
                            if L > 1e-5:
                                dn = d / L
                                # Heavy weighted banner ceiling: NEVER trails flat horizontal or flips over the antlers!
                                if is_ribbon and st["pos"][k - 1].z > (cd["floor_z"] + 18.0) and dn.z > max_up_z:
                                    dn.z = max_up_z
                                    if dn.length > 1e-5:
                                        dn.normalize()
                                elif spin_heavy and is_tail and dn.z > 0.16:
                                    # Natural bucking tail flag ceiling (expressive lift during buck, never straight vertical!)
                                    dn.z = 0.16
                                    if dn.length > 1e-5:
                                        dn.normalize()
                                st["pos"][k] = st["pos"][k - 1] + dn * target_L
                            if st["pos"][k].z < cd["floor_z"]:
                                st["pos"][k].z = cd["floor_z"]

            # On final pass, record world segment directions for frame f
            if p_idx == total_passes - 1:
                for ci, cd in enumerate(chain_defs):
                    st = states[ci]
                    dirs = []
                    for k in range(cd["nseg"]):
                        d = (st["pos"][k + 1] - st["pos"][k])
                        dirs.append(d.normalized() if d.length > 1e-5 else Vector((0.0, 0.0, -1.0)))
                    recorded_dirs[f][cd["prefix"]] = dirs

    # Seamless loop seam blend on last 6 frames for looping clips (and gentle settle for spin_heavy one-shots -> Idle[0]!)
    if (is_loop or spin_heavy) and num_frames > 12:
        blend_n = 10 if spin_heavy else min(6, num_frames // 5)
        for bi in range(blend_n):
            f = num_frames - blend_n + bi
            w = smootherstep((bi + 1) / (blend_n + 1)) if spin_heavy else smoothstep((bi + 1) / (blend_n + 1))
            for cd in chain_defs:
                pref = cd["prefix"]
                for k in range(cd["nseg"]):
                    d0 = recorded_dirs[f][pref][k]
                    d1 = recorded_dirs[0][pref][k]
                    dm = d0.lerp(d1, w)
                    recorded_dirs[f][pref][k] = dm.normalized() if dm.length > 1e-5 else d1

    # Bake recorded chain directions onto pose bones into key_bone_poses!
    for f in range(num_frames):
        snap = key_bone_poses[f]
        for bname, (loc, q) in snap.items():
            pb = arm.pose.bones[bname]
            pb.location = loc
            pb.rotation_quaternion = q
        bpy.context.view_layer.update()

        for cd in chain_defs:
            pref = cd["prefix"]
            dirs = recorded_dirs[f][pref]
            for k, bname in enumerate(cd["bnames"]):
                ctrl.aim_bone_world(bname, dirs[k])
                bpy.context.view_layer.update()
                pb = arm.pose.bones[bname]
                snap[bname] = (Vector((0.0, 0.0, 0.0)), pb.rotation_quaternion.copy())

    # R9 Scheme A: Constrained Rigid-Body Cast-Bronze Pendulum for `chest_medallion_01` (with `chest_medallion_02` locked!)
    # Strictly clamps pitch_out in [0.0, +14.0 deg] (ONLY swings outward away from chest fur, NEVER clips backward into mane!)
    # and roll_side in [-8.5, +8.5 deg] driven by true chest gravity projection + linear/angular inertia at 480Hz!
    chest_mats = []
    for f in range(num_frames):
        snap = key_bone_poses[f]
        for bname, (loc, q) in snap.items():
            pb = arm.pose.bones[bname]
            pb.location = loc
            pb.rotation_quaternion = q
        bpy.context.view_layer.update()
        chest_mats.append(arm.pose.bones["chest"].matrix.copy())

    # Chest rest basis for local delta conversion
    chest_rest_rot3 = arm.data.bones["chest"].matrix_local.to_3x3()
    med_rest_rot = ctrl.rest_rot["chest_medallion_01"]
    med_par_mat_inv = arm.data.bones["chest"].matrix_local.inverted()
    med_anc_local = med_par_mat_inv @ ctrl.rest_head["chest_medallion_01"]

    # State: pitch_out_rad (>= 0 swings bottom of medallion FORWARD toward -Y away from chest!), roll_side_rad
    p_ang, p_vel = 0.0, 0.0
    r_ang, r_vel = 0.0, 0.0
    prev_anc = chest_mats[0] @ med_anc_local
    prev_vel = Vector((0.0, 0.0, 0.0))
    med_angles: list[tuple[float, float]] = [(0.0, 0.0)] * num_frames
    med_passes = 3 if is_loop else 1
    dt_m = 1.0 / (FPS * substeps)
    # Heavy cast bronze pendulum parameters (critically damped, weighty response)
    stiff_p, damp_p = 38.0, 9.5
    stiff_r, damp_r = 32.0, 8.8
    max_p_rad = math.radians(14.0)
    max_r_rad = math.radians(8.5)

    for pass_i in range(med_passes):
        for f in range(num_frames):
            f_next = (f + 1) % num_frames if is_loop else min(f + 1, num_frames - 1)
            m0 = chest_mats[f]
            m1 = chest_mats[f_next]
            q0, q1 = m0.to_quaternion(), m1.to_quaternion()
            if q0.dot(q1) < 0.0:
                q1 = -q1
            for sub in range(substeps):
                a = sub / substeps
                qm = q0.slerp(q1, a)
                tm = m0.translation.lerp(m1.translation, a)
                anc = tm + (qm @ med_anc_local)
                cur_vel = (anc - prev_anc) / dt_m
                cur_acc = (cur_vel - prev_vel) / dt_m
                # Clamp extreme impulse spikes on wrap/loop frames
                if cur_acc.length > 3500.0:
                    cur_acc = cur_acc.normalized() * 3500.0
                prev_anc = anc
                prev_vel = cur_vel

                # Chest world delta rotation: transforms rest world axes (+X Left, -Y Forward, +Z Up) into current world!
                chest_delta_q = (qm.to_matrix() @ chest_rest_rot3.inverted()).to_quaternion()
                # Express effective gravity-minus-inertia in chest-rest world frame
                f_world = Vector((0.0, 0.0, -980.0)) - cur_acc * 0.35
                f_local = chest_delta_q.inverted() @ f_world
                # Target outward pitch when stag leans forward (f_local.y < 0 pulls pendant forward -Y away from chest!)
                # Strictly clamped >= 0.0 so medallion NEVER clips backward into the shaggy chest mane!
                tgt_p = clamp(math.atan2(-f_local.y, max(220.0, -f_local.z)), 0.0, max_p_rad)
                tgt_r = clamp(math.atan2(f_local.x, max(280.0, -f_local.z)) * 0.65, -max_r_rad, max_r_rad)

                p_acc = stiff_p * (tgt_p - p_ang) - damp_p * p_vel
                r_acc = stiff_r * (tgt_r - r_ang) - damp_r * r_vel
                p_vel += p_acc * dt_m
                r_vel += r_acc * dt_m
                p_ang += p_vel * dt_m
                r_ang += r_vel * dt_m

                # Hard surface collision boundary against chest mane (p_ang >= 0!)
                if p_ang < 0.0:
                    p_ang = 0.0
                    if p_vel < 0.0:
                        p_vel = 0.0
                elif p_ang > max_p_rad:
                    p_ang = max_p_rad
                    if p_vel > 0.0:
                        p_vel = 0.0
                if r_ang < -max_r_rad:
                    r_ang = -max_r_rad; r_vel = max(0.0, r_vel)
                elif r_ang > max_r_rad:
                    r_ang = max_r_rad; r_vel = min(0.0, r_vel)

            if pass_i == med_passes - 1:
                med_angles[f] = (p_ang, r_ang)

    # Seamless loop blend on last 6 frames for looping clips
    if is_loop and num_frames > 12:
        bn = min(6, num_frames // 5)
        for bi in range(bn):
            fi = num_frames - bn + bi
            w = smoothstep((bi + 1) / (bn + 1))
            med_angles[fi] = (
                lerp(med_angles[fi][0], med_angles[0][0], w),
                lerp(med_angles[fi][1], med_angles[0][1], w),
            )

    # Bake rigid clamped medallion angles onto `chest_medallion_01` (with `chest_medallion_02` strictly rigid identity!)
    # Recall: negative pitch_down (-p_ang) swings hanging bone FORWARD (-Y) away from chest fur!
    for f in range(num_frames):
        pa_rad, ra_rad = med_angles[f]
        q_w = world_euler_to_quat(pitch_down_deg=-math.degrees(pa_rad), yaw_left_deg=0.0, roll_right_deg=math.degrees(ra_rad))
        q_loc = med_rest_rot.inverted() @ q_w @ med_rest_rot
        key_bone_poses[f]["chest_medallion_01"] = (Vector((0.0, 0.0, 0.0)), q_loc.copy())
        key_bone_poses[f]["chest_medallion_02"] = (Vector((0.0, 0.0, 0.0)), Quaternion((1.0, 0.0, 0.0, 0.0)))


def eval_down_loop_pose(ctrl: StagRigController, u: float) -> None:
    """Shared canonical GROUND-FLUSH right-flank DownLoop pose (u in [0..1]) so Knockdown ends & GetUp starts identically!
       Strictly enforces true deer single-sided joint hinges:
         - Front elbow (forearm) bends ONLY FORWARD (-pitch), NEVER backward (+pitch)!
         - Front carpus (cannon) folds ONLY BACKWARD (+pitch), tucking hoof under chest!
         - Hind stifle (shin) bends ONLY BACKWARD (+pitch); hock (cannon) bends ONLY FORWARD (-pitch)!
         - Asymmetric gravity-draped legs: bottom right legs lie flat on earth, top left legs fold & sag DOWN onto floor!
    """
    s1 = math.sin(u * 2.0 * math.pi)
    s2 = math.sin(u * 4.0 * math.pi + 0.6)
    struggle = smoothstep((u - 0.42) / 0.16) * (1.0 - smoothstep((u - 0.68) / 0.18))

    pelvis_dz = -115.0 + 1.2 * s1
    ctrl.set_pelvis_world_offset(Vector((14.0, 4.0, pelvis_dz)))
    ctrl.set_bone_world_delta("pelvis", pitch_down_deg=+2.0, yaw_left_deg=+6.0, roll_right_deg=+85.0 + 1.2 * s1)

    ctrl.set_bone_world_delta("spine_01", pitch_down_deg=+1.5, yaw_left_deg=+3.0, roll_right_deg=+0.5)
    ctrl.set_bone_world_delta("spine_02", pitch_down_deg=+1.5 - 1.2 * s1, yaw_left_deg=+3.5, roll_right_deg=+0.5)
    ctrl.set_bone_world_delta("spine_03", pitch_down_deg=+1.5 - 1.2 * s1, yaw_left_deg=+4.0)
    ctrl.set_bone_world_delta("chest",    pitch_down_deg=+2.0 - 1.0 * s1, yaw_left_deg=+4.5)

    # Neck & Head counter-roll ~44 deg so skull mask rests naturally on cheek & right antler clears floor cleanly
    ctrl.set_bone_world_delta("neck_01", pitch_down_deg=+2.0 - 4.0 * struggle, yaw_left_deg=+10.0, roll_right_deg=-16.0 - 3.0 * struggle)
    ctrl.set_bone_world_delta("neck_02", pitch_down_deg=+2.0 - 4.0 * struggle, yaw_left_deg=+8.0,  roll_right_deg=-16.0 - 3.0 * struggle)
    ctrl.set_bone_world_delta("head",    pitch_down_deg=+1.5 - 3.0 * struggle, yaw_left_deg=+6.0,  roll_right_deg=-14.0)

    # Bottom right foreleg: extended forward-down & cleanly resting flush on earth (zero mid-air float!)
    ctrl.set_bone_world_delta("front_scapula_r", pitch_down_deg=-4.0,  roll_right_deg=+6.0)
    ctrl.set_bone_world_delta("front_upper_r",   pitch_down_deg=+8.0,  roll_right_deg=+14.0)
    ctrl.set_bone_world_delta("front_forearm_r", pitch_down_deg=-18.0, roll_right_deg=+12.0)
    ctrl.set_bone_world_delta("front_cannon_r",  pitch_down_deg=+38.0, roll_right_deg=+8.0)
    ctrl.set_bone_world_delta("front_hoof_r",    pitch_down_deg=+16.0)

    # Bottom right hindleg: relaxed semi-extended rearward-down on earth
    ctrl.set_bone_world_delta("hind_thigh_r",    pitch_down_deg=+14.0, roll_right_deg=+10.0)
    ctrl.set_bone_world_delta("hind_shin_r",     pitch_down_deg=+24.0, roll_right_deg=+8.0)
    ctrl.set_bone_world_delta("hind_cannon_r",   pitch_down_deg=-18.0)
    ctrl.set_bone_world_delta("hind_pastern_r",  pitch_down_deg=+12.0)
    ctrl.set_bone_world_delta("hind_hoof_r",     pitch_down_deg=+12.0)

    # Top left foreleg: folded & draped down toward stone floor, gently struggling/pawing
    kick = 9.0 * struggle + 3.0 * s2
    ctrl.set_bone_world_delta("front_scapula_l", pitch_down_deg=+2.0,                   roll_right_deg=-4.0)
    ctrl.set_bone_world_delta("front_upper_l",   pitch_down_deg=+14.0 - kick * 0.4,     roll_right_deg=+16.0)
    ctrl.set_bone_world_delta("front_forearm_l", pitch_down_deg=-30.0 - kick * 0.5,     roll_right_deg=+18.0)
    ctrl.set_bone_world_delta("front_cannon_l",  pitch_down_deg=+64.0 - kick * 0.7,     roll_right_deg=+12.0)
    ctrl.set_bone_world_delta("front_hoof_l",    pitch_down_deg=+22.0)

    # Top left hindleg: flexed & draped down toward floor (zero high-air hover!)
    ctrl.set_bone_world_delta("hind_thigh_l",    pitch_down_deg=-22.0 - kick * 0.5,     roll_right_deg=+14.0)
    ctrl.set_bone_world_delta("hind_shin_l",     pitch_down_deg=+50.0 + kick * 0.4,     roll_right_deg=+16.0)
    ctrl.set_bone_world_delta("hind_cannon_l",   pitch_down_deg=-38.0 - kick * 0.4,     roll_right_deg=+12.0)
    ctrl.set_bone_world_delta("hind_pastern_l",  pitch_down_deg=+14.0)
    ctrl.set_bone_world_delta("hind_hoof_l",     pitch_down_deg=+16.0)

    # Gentle world-space soft-drop on resting DownLoop limbs so hooves sit near stone (10..18 cm bone tail -> +1..+7 cm mesh!)
    bpy.context.view_layer.update()
    for bn, max_z, min_z in (
        ("front_cannon_r", 15.0, 11.5), ("front_hoof_r", 13.5, 10.5),
        ("hind_cannon_r",  15.0, 11.5), ("hind_hoof_r",  13.5, 10.5),
        ("front_cannon_l", 20.0 + 5.0 * struggle, 12.5), ("front_hoof_l", 18.0 + 6.0 * struggle, 11.5),
        ("hind_cannon_l",  20.0 + 4.0 * struggle, 12.5), ("hind_hoof_l",  18.0 + 5.0 * struggle, 11.5),
    ):
        pb = ctrl.arm.pose.bones[bn]
        d = (pb.tail - pb.head)
        L = max(d.length, 1.0)
        dn = d / L
        tz = pb.tail.z
        if tz > max_z or tz < min_z:
            tgt_z = clamp(tz, min_z, max_z)
            req_dz = clamp((tgt_z - pb.head.z) / L, -0.96, 0.96)
            hxy = Vector((dn.x, dn.y, 0.0))
            if hxy.length < 1e-4:
                hxy = Vector((1.0, 0.0, 0.0))
            hxy.normalize()
            rem = math.sqrt(max(0.0, 1.0 - req_dz * req_dz))
            ctrl.aim_bone_world(bn, Vector((hxy.x * rem, hxy.y * rem, req_dz)))
            bpy.context.view_layer.update()


def eval_idle_pose(ctrl: StagRigController, u: float):
    """Frame-u pose for A_AshenHornbearer_Idle (4.0s loop, hooves locked at Z=0.0)."""
    b1 = math.sin(u * 2.0 * math.pi)
    b2 = math.sin(u * 4.0 * math.pi + 0.5)
    # Slow noble gaze survey: gently looks left then right then center
    survey = math.sin(u * 2.0 * math.pi) * 0.72 + math.sin(u * 4.0 * math.pi - 0.4) * 0.28

    ctrl.set_pelvis_world_offset(Vector((1.2 * survey, 0.8 * b1, 1.4 * b1)))
    ctrl.set_bone_world_delta("pelvis",   pitch_down_deg=0.8 * b1,  yaw_left_deg=1.5 * survey, roll_right_deg=0.8 * survey)
    ctrl.set_bone_world_delta("spine_01", pitch_down_deg=-0.6 * b1, yaw_left_deg=1.2 * survey)
    ctrl.set_bone_world_delta("spine_02", pitch_down_deg=-0.9 * b1, yaw_left_deg=1.5 * survey)
    ctrl.set_bone_world_delta("spine_03", pitch_down_deg=-0.8 * b1, yaw_left_deg=1.8 * survey)
    ctrl.set_bone_world_delta("chest",    pitch_down_deg=-1.2 * b1, yaw_left_deg=2.2 * survey, roll_right_deg=-0.6 * survey)
    ctrl.set_bone_world_delta("neck_01",  pitch_down_deg=1.8 * b1 + 0.8 * b2, yaw_left_deg=4.5 * survey)
    ctrl.set_bone_world_delta("neck_02",  pitch_down_deg=1.5 * b1 - 0.5 * b2, yaw_left_deg=5.0 * survey)
    ctrl.set_bone_world_delta("head",     pitch_down_deg=-1.2 * b1 + 1.2 * math.cos(u * 2.0 * math.pi), yaw_left_deg=5.5 * survey, roll_right_deg=-2.5 * survey)

    bpy.context.view_layer.update()
    # Lock all 4 hooves flush on Z=0.0 cm via analytical quadruped IK!
    ctrl.solve_front_leg_ik("l", ctrl.hoof_rest["FL"])
    ctrl.solve_front_leg_ik("r", ctrl.hoof_rest["FR"])
    ctrl.solve_hind_leg_ik("l",  ctrl.hoof_rest["HL"])
    ctrl.solve_hind_leg_ik("r",  ctrl.hoof_rest["HR"])


def eval_walk_pose(ctrl: StagRigController, u: float):
    """Authentic 4-beat lateral-sequence deer walk (LH 0.00 -> LF 0.25 -> RH 0.50 -> RF 0.75, 190 cm/s)."""
    stride_half = 44.0   # 88 cm step excursion -> 190 cm/s @ 1.40s/cycle!
    lift_front  = 24.0   # Proud high-stepping stag forehoof
    lift_hind   = 18.0
    duty = 0.66          # 66% stance on ground (Z=0.0), 34% swing

    def hoof_trajectory(base: Vector, phase_off: float, max_lift: float, is_front: bool) -> Vector:
        p = (u + phase_off) % 1.0
        if p < duty:
            # Stance: linear rearward travel relative to body while planted firmly at Z=0.0!
            s = p / duty  # 0 (front plant) -> 1 (rear push-off)
            y_off = lerp(-stride_half, +stride_half, s)
            z = 0.0
        else:
            # Swing: graceful parabolic arc forward with slight early-peak deer knee snap
            s = (p - duty) / (1.0 - duty)
            y_off = lerp(+stride_half, -stride_half, smootherstep(s))
            # Non-uniform asymmetric lift (faster lift-off, controlled proud placement!)
            z = max_lift * (math.sin(s * math.pi) ** 1.15) * (1.0 + 0.12 * math.sin(s * 2.0 * math.pi))
        x_sway = (2.5 if base.x > 0 else -2.5) * (math.sin(p * math.pi) if p >= duty else 0.0)
        return Vector((base.x + x_sway, base.y + y_off, z))

    # Double-frequency vertical bob + subtle lateral weight shift toward stance leg
    bob_z = 3.8 * math.sin(u * 4.0 * math.pi - 0.35) - 2.5
    sway_x = 3.2 * math.sin(u * 2.0 * math.pi)
    pitch_body = 2.4 * math.sin(u * 4.0 * math.pi + 0.4)
    yaw_hips = 4.2 * math.sin(u * 2.0 * math.pi)
    yaw_chest = -4.5 * math.sin(u * 2.0 * math.pi + 0.35)
    roll_body = 2.8 * math.cos(u * 2.0 * math.pi)

    ctrl.set_pelvis_world_offset(Vector((sway_x, 0.0, bob_z)))
    ctrl.set_bone_world_delta("pelvis",   pitch_down_deg=pitch_body, yaw_left_deg=yaw_hips, roll_right_deg=roll_body)
    ctrl.set_bone_world_delta("spine_01", pitch_down_deg=-0.5 * pitch_body, yaw_left_deg=-0.45 * yaw_hips)
    ctrl.set_bone_world_delta("spine_02", pitch_down_deg=-0.6 * pitch_body, yaw_left_deg=0.4 * yaw_chest)
    ctrl.set_bone_world_delta("spine_03", pitch_down_deg=-0.5 * pitch_body, yaw_left_deg=0.5 * yaw_chest)
    ctrl.set_bone_world_delta("chest",    pitch_down_deg=-0.6 * pitch_body, yaw_left_deg=0.6 * yaw_chest, roll_right_deg=-0.6 * roll_body)

    # Classic stag walking head-nod counterbalance (lags double-beat slightly!)
    nod = math.sin(u * 4.0 * math.pi - 0.95)
    ctrl.set_bone_world_delta("neck_01",  pitch_down_deg=3.5 + 3.8 * nod, yaw_left_deg=-0.35 * yaw_chest)
    ctrl.set_bone_world_delta("neck_02",  pitch_down_deg=2.0 + 3.2 * nod, yaw_left_deg=-0.35 * yaw_chest)
    ctrl.set_bone_world_delta("head",     pitch_down_deg=-2.5 - 3.5 * nod, yaw_left_deg=-0.30 * yaw_chest, roll_right_deg=-1.8 * math.cos(u * 2.0 * math.pi))

    # Subtle scapula drive matching front leg swing
    fl_s = math.sin((u + 0.25) * 2.0 * math.pi)
    fr_s = math.sin((u + 0.75) * 2.0 * math.pi)
    ctrl.set_bone_world_delta("front_scapula_l", pitch_down_deg=6.0 * fl_s)
    ctrl.set_bone_world_delta("front_scapula_r", pitch_down_deg=6.0 * fr_s)

    bpy.context.view_layer.update()
    ctrl.solve_hind_leg_ik("l",  hoof_trajectory(ctrl.hoof_rest["HL"], 0.00, lift_hind,  False))
    ctrl.solve_front_leg_ik("l", hoof_trajectory(ctrl.hoof_rest["FL"], 0.25, lift_front, True))
    ctrl.solve_hind_leg_ik("r",  hoof_trajectory(ctrl.hoof_rest["HR"], 0.50, lift_hind,  False))
    ctrl.solve_front_leg_ik("r", hoof_trajectory(ctrl.hoof_rest["FR"], 0.75, lift_front, True))


def eval_run_pose(ctrl: StagRigController, u: float):
    """Powerful bounding rotary stag gallop/canter (0.76s/cycle, 480 cm/s ref)."""
    # Rotary gallop footfall phases: LH 0.00 -> RH 0.14 -> LF 0.44 -> RF 0.58 -> aerial suspension 0.74..0.96!
    duty = 0.42
    stride_f = 54.0
    stride_h = 54.0

    def gallop_hoof(base: Vector, phase_off: float, stride_half: float, max_lift: float, y_bias: float) -> Vector:
        p = (u + phase_off) % 1.0
        if p < duty:
            s = p / duty
            y_off = lerp(-stride_half, +stride_half, s) + y_bias
            z = 0.0
        else:
            s = (p - duty) / (1.0 - duty)
            y_off = lerp(+stride_half, -stride_half, smootherstep(s)) + y_bias
            z = max_lift * (math.sin(s * math.pi) ** 1.05)
        return Vector((base.x, base.y + y_off, z))

    # Dynamic bounding height & proud level charging spine wave (controlled pitch, zero nose-dive!)
    g_wave = math.sin((u - 0.60) * 2.0 * math.pi)
    p_wave = math.cos((u - 0.60) * 2.0 * math.pi)
    pelvis_z = 7.0 * g_wave - 10.5
    pelvis_pitch = 4.5 * p_wave

    ctrl.set_pelvis_world_offset(Vector((1.8 * math.sin(u * 2.0 * math.pi), -3.5 * g_wave, pelvis_z)))
    ctrl.set_bone_world_delta("pelvis",   pitch_down_deg=pelvis_pitch, roll_right_deg=2.6 * math.sin(u * 2.0 * math.pi))

    # Spine flexes/extends smoothly like a real galloping stag (cumulative flex <= 12 deg, proud silhouette!)
    flex = 3.4 * math.sin(u * 2.0 * math.pi + 0.35)
    ctrl.set_bone_world_delta("spine_01", pitch_down_deg=flex * 0.6)
    ctrl.set_bone_world_delta("spine_02", pitch_down_deg=flex * 0.8)
    ctrl.set_bone_world_delta("spine_03", pitch_down_deg=flex * 0.7)
    ctrl.set_bone_world_delta("chest",    pitch_down_deg=-pelvis_pitch * 0.55 + flex * 0.4)

    # Proud forward-charging stag head & giant antlers held level (not diving into knees!)
    ctrl.set_bone_world_delta("neck_01",  pitch_down_deg=4.5 - 2.2 * g_wave)
    ctrl.set_bone_world_delta("neck_02",  pitch_down_deg=2.5 - 1.8 * g_wave)
    ctrl.set_bone_world_delta("head",     pitch_down_deg=-6.5 + 2.0 * p_wave)

    ctrl.set_bone_world_delta("front_scapula_l", pitch_down_deg=14.0 * math.sin((u + 0.44) * 2.0 * math.pi))
    ctrl.set_bone_world_delta("front_scapula_r", pitch_down_deg=14.0 * math.sin((u + 0.58) * 2.0 * math.pi))

    bpy.context.view_layer.update()
    ctrl.solve_hind_leg_ik("l",  gallop_hoof(ctrl.hoof_rest["HL"], 0.00, stride_h, 38.0, +4.0))
    ctrl.solve_hind_leg_ik("r",  gallop_hoof(ctrl.hoof_rest["HR"], 0.14, stride_h, 38.0, +4.0))
    ctrl.solve_front_leg_ik("l", gallop_hoof(ctrl.hoof_rest["FL"], 0.44, stride_f, 44.0, -6.0))
    ctrl.solve_front_leg_ik("r", gallop_hoof(ctrl.hoof_rest["FR"], 0.58, stride_f, 44.0, -6.0))


def eval_hit_react_pose(ctrl: StagRigController, u: float):
    """Sharp non-linear HitReact (0.68s): explosive 0.11s recoil -> 0.13s brace -> 0.44s proud recovery to Idle[0]."""
    if u < 0.16:
        # Explosive whip snap back (fast ease-out!)
        k = 1.0 - (1.0 - u / 0.16) ** 2.4
    elif u < 0.36:
        # Heavy absorbed recoil hang with slight secondary jolt
        k = 1.0 - 0.10 * smoothstep((u - 0.16) / 0.20)
    else:
        # Proud damped recovery back to Idle[0]
        s = (u - 0.36) / 0.64
        k = 0.90 * ((1.0 - smootherstep(s)) ** 1.15)

    # Head/antlers whip sharply upward-right, lagging slightly behind chest recoil
    u_lag = clamp((u - 0.04) / 0.96, 0.0, 1.0)
    if u_lag < 0.16:
        kh = 1.0 - (1.0 - u_lag / 0.16) ** 2.2
    else:
        kh = (1.0 - smootherstep((u_lag - 0.16) / 0.84)) ** 1.1

    # Crisp heavy Lord impact recoil (cumulative backward pitch ~22 deg, yaw ~24 deg — weighty & dignified!)
    ctrl.set_pelvis_world_offset(Vector((-6.0 * k, +11.5 * k, -6.5 * k)))
    ctrl.set_bone_world_delta("pelvis",   pitch_down_deg=-3.2 * k, yaw_left_deg=-4.5 * k, roll_right_deg=+4.0 * k)
    ctrl.set_bone_world_delta("spine_01", pitch_down_deg=-1.6 * k, yaw_left_deg=-2.0 * k)
    ctrl.set_bone_world_delta("spine_02", pitch_down_deg=-1.8 * k, yaw_left_deg=-2.2 * k)
    ctrl.set_bone_world_delta("spine_03", pitch_down_deg=-1.8 * k, yaw_left_deg=-2.5 * k)
    ctrl.set_bone_world_delta("chest",    pitch_down_deg=-2.4 * k, yaw_left_deg=-3.2 * k, roll_right_deg=+2.5 * k)
    ctrl.set_bone_world_delta("neck_01",  pitch_down_deg=-4.8 * kh, yaw_left_deg=-5.5 * kh, roll_right_deg=+3.5 * kh)
    ctrl.set_bone_world_delta("neck_02",  pitch_down_deg=-3.8 * kh, yaw_left_deg=-4.5 * kh, roll_right_deg=+3.0 * kh)
    ctrl.set_bone_world_delta("head",     pitch_down_deg=-3.0 * kh, yaw_left_deg=-4.0 * kh, roll_right_deg=+2.5 * kh)

    bpy.context.view_layer.update()
    # Front-left hoof briefly unweights/skids back slightly on peak impact, then plants solidly!
    fl_lift = 10.0 * (math.sin(clamp(u / 0.42, 0.0, 1.0) * math.pi) ** 1.3) if u < 0.42 else 0.0
    fl_y = 9.0 * k
    ctrl.solve_front_leg_ik("l", Vector((ctrl.hoof_rest["FL"].x, ctrl.hoof_rest["FL"].y + fl_y, fl_lift)))
    ctrl.solve_front_leg_ik("r", Vector((ctrl.hoof_rest["FR"].x, ctrl.hoof_rest["FR"].y + 3.0 * k, 0.0)))
    ctrl.solve_hind_leg_ik("l",  ctrl.hoof_rest["HL"])
    ctrl.solve_hind_leg_ik("r",  ctrl.hoof_rest["HR"])


def eval_stun_pose(ctrl: StagRigController, u: float):
    """Heavy groggy quadruped Stun loop (2.40s): buckled knees, drooping antlers swaying side-to-side."""
    w1 = math.sin(u * 2.0 * math.pi)
    w2 = math.sin(u * 4.0 * math.pi + 0.5)
    # Head lags 0.14 cycle behind torso sway so the massive antlers feel heavy & dazed!
    wh = math.sin((u - 0.14) * 2.0 * math.pi)
    wh2 = math.cos((u - 0.14) * 2.0 * math.pi)

    # Heavy groggy Lord stag Stun: knees braced via natural shoulder/elbow crouch (-9.5 cm), dignified sway, ZERO rubber leg bow!
    ctrl.set_pelvis_world_offset(Vector((6.8 * w1, 2.0 * w2, -9.0 - 2.0 * abs(w1))))
    ctrl.set_bone_world_delta("pelvis",   pitch_down_deg=2.0 + 1.2 * w2, yaw_left_deg=2.8 * w1, roll_right_deg=3.0 * w1)
    ctrl.set_bone_world_delta("spine_01", pitch_down_deg=1.4, yaw_left_deg=1.8 * w1, roll_right_deg=1.0 * w1)
    ctrl.set_bone_world_delta("spine_02", pitch_down_deg=1.6, yaw_left_deg=2.0 * w1, roll_right_deg=1.0 * w1)
    ctrl.set_bone_world_delta("spine_03", pitch_down_deg=1.6, yaw_left_deg=2.2 * w1)
    ctrl.set_bone_world_delta("chest",    pitch_down_deg=2.2 + 1.0 * w2, yaw_left_deg=2.8 * w1, roll_right_deg=1.8 * w1)

    # Heavy lowered head & braziers swaying side-to-side groggily (braziers stay dignified, never flipped sideways!)
    ctrl.set_bone_world_delta("neck_01",  pitch_down_deg=6.0 + 2.5 * wh2, yaw_left_deg=4.5 * wh, roll_right_deg=2.8 * wh)
    ctrl.set_bone_world_delta("neck_02",  pitch_down_deg=5.0 + 2.0 * wh2, yaw_left_deg=4.0 * wh, roll_right_deg=2.5 * wh)
    ctrl.set_bone_world_delta("head",     pitch_down_deg=3.5 + 1.8 * wh2, yaw_left_deg=3.5 * wh, roll_right_deg=2.5 * wh)

    bpy.context.view_layer.update()
    # Slightly braced wider stance, all 4 hooves grounded at Z=0.0 with anatomical straight-column carpus!
    ctrl.solve_front_leg_ik("l", Vector((ctrl.hoof_rest["FL"].x + 4.5, ctrl.hoof_rest["FL"].y - 5.0, 0.0)))
    ctrl.solve_front_leg_ik("r", Vector((ctrl.hoof_rest["FR"].x - 4.5, ctrl.hoof_rest["FR"].y - 5.0, 0.0)))
    ctrl.solve_hind_leg_ik("l",  Vector((ctrl.hoof_rest["HL"].x + 4.0, ctrl.hoof_rest["HL"].y + 3.0, 0.0)))
    ctrl.solve_hind_leg_ik("r",  Vector((ctrl.hoof_rest["HR"].x - 4.0, ctrl.hoof_rest["HR"].y + 3.0, 0.0)))


def eval_knockdown_pose(ctrl: StagRigController, u: float, down0_snap: dict):
    """Non-linear Knockdown (1.15s): shock knee-buckle -> accelerating gravity roll crash -> impact bounce -> DownLoop[0]!"""
    arm = ctrl.arm
    # Phase 1 (0.00..0.24): Violent knee buckle & upward shock jolt before dropping
    # Phase 2 (0.24..0.64): Gravity-accelerated collapse & roll onto right flank (t^2.1 curve!)
    # Phase 3 (0.64..0.82): Heavy impact thud + small elastic rebound bounce!
    # Phase 4 (0.82..1.00): Damped settle onto exact DownLoop[0]!
    if u < 0.24:
        s = smoothstep(u / 0.24)
        roll_k = 0.14 * s
        drop_k = 0.22 * (s ** 1.4)
        leg_k  = 0.35 * s
        head_snap = -14.0 * math.sin((u / 0.24) * math.pi)
    elif u < 0.64:
        s = (u - 0.24) / 0.40
        g = s ** 1.85  # Gravity acceleration!
        roll_k = lerp(0.14, 1.04, g)   # Slight overshoot at impact!
        drop_k = lerp(0.22, 1.03, g)
        leg_k  = lerp(0.35, 1.02, smoothstep(s))
        head_snap = 14.0 * math.sin(s * math.pi)
    elif u < 0.84:
        s = (u - 0.64) / 0.20
        bounce = math.sin(s * math.pi)
        roll_k = 1.04 - 0.04 * smoothstep(s) - 0.05 * bounce
        drop_k = 1.03 - 0.03 * smoothstep(s) - 0.06 * bounce
        leg_k  = 1.02 - 0.02 * smoothstep(s)
        head_snap = -6.0 * bounce
    else:
        s = smootherstep((u - 0.84) / 0.16)
        roll_k = 1.0
        drop_k = 1.0
        leg_k  = 1.0
        head_snap = 0.0

    # Blend every primary bone from Idle[0] (identity) to down0_snap using staggered phase curves!
    for bname, (tgt_loc, tgt_q) in down0_snap.items():
        if bname.startswith(("ribbon_", "tail_", "chest_medallion_", "vine_")):
            continue
        pb = arm.pose.bones[bname]
        if bname == "pelvis":
            # Stagger XY vs Z drop + roll
            pb.location = tgt_loc * clamp(drop_k, 0.0, 1.04)
            q = Quaternion((1, 0, 0, 0)).slerp(tgt_q, clamp(roll_k, 0.0, 1.0))
            if roll_k > 1.0:
                b_rot = ctrl.rest_rot[bname]
                q_over = world_euler_to_quat(0.0, 0.0, (roll_k - 1.0) * 76.0)
                q = q @ (b_rot.inverted() @ q_over @ b_rot)
            pb.rotation_quaternion = q
        elif bname in ("neck_01", "neck_02", "head"):
            k = clamp(roll_k * 0.92 + 0.08 * (1.0 if u > 0.7 else 0.0), 0.0, 1.0)
            q_base = Quaternion((1, 0, 0, 0)).slerp(tgt_q, k)
            # Add dynamic impact whiplash pitch!
            if abs(head_snap) > 0.01:
                b_rot = ctrl.rest_rot[bname]
                q_w = world_euler_to_quat(head_snap * (0.45 if bname == "head" else 0.30), 0.0, 0.0)
                q_add = b_rot.inverted() @ q_w @ b_rot
                pb.rotation_quaternion = q_base @ q_add
            else:
                pb.rotation_quaternion = q_base
        else:
            pb.location = tgt_loc * clamp(leg_k, 0.0, 1.0)
            pb.rotation_quaternion = Quaternion((1, 0, 0, 0)).slerp(tgt_q, clamp(leg_k, 0.0, 1.0))

    # Guarantee exact DownLoop[0] match on last 4 frames
    if u > 0.92:
        t_end = smootherstep((u - 0.92) / 0.08)
        for bname, (tgt_loc, tgt_q) in down0_snap.items():
            if bname.startswith(("ribbon_", "tail_", "chest_medallion_", "vine_")):
                continue
            pb = arm.pose.bones[bname]
            pb.location = pb.location.lerp(tgt_loc, t_end)
            pb.rotation_quaternion = pb.rotation_quaternion.slerp(tgt_q, t_end)


def eval_getup_pose(ctrl: StagRigController, u: float, down0_snap: dict, idle0_snap: dict):
    """Authentic staggered quadruped GetUp (1.50s):
       0.00..0.32: Roll from right flank onto sternum & tuck front hooves underneath
       0.32..0.68: Powerful front-leg push-up (chest rises first, head dips for momentum!)
       0.68..0.88: Hindquarters drive upright to full Lord height!
       0.88..1.00: Authoritative head lift & subtle antler shake settling into exact Idle[0]!
    """
    arm = ctrl.arm
    # Staggered channel progress curves (0 = DownLoop[0], 1 = Idle[0])
    # Synchronize neck_p closely with roll_p so antlers roll upright smoothly without awkward sideways twist!
    roll_p  = smootherstep(u / 0.50)
    front_p = smootherstep((u - 0.18) / 0.46)
    hind_p  = smootherstep((u - 0.46) / 0.40)
    z_p     = 0.45 * front_p + 0.55 * hind_p
    neck_p  = smootherstep(u / 0.58)

    # Dynamic counterbalance head dip while heaving up (u in [0.25..0.72]) + proud shake at end (u in [0.80..0.98])
    dip_deg = 9.0 * math.sin(clamp((u - 0.22) / 0.50, 0.0, 1.0) * math.pi) if 0.22 < u < 0.72 else 0.0
    shake_u = clamp((u - 0.78) / 0.20, 0.0, 1.0)
    shake_yaw = 6.5 * math.sin(shake_u * 2.0 * math.pi) * math.sin(shake_u * math.pi) if 0.78 < u < 0.98 else 0.0
    chest_rear_up = -8.0 * math.sin(clamp((u - 0.26) / 0.54, 0.0, 1.0) * math.pi) if 0.26 < u < 0.80 else 0.0

    for bname, (d_loc, d_q) in down0_snap.items():
        if bname.startswith(("ribbon_", "tail_", "chest_medallion_", "vine_")):
            continue
        i_loc, i_q = idle0_snap[bname]
        pb = arm.pose.bones[bname]
        if bname == "pelvis":
            pb.location = d_loc.lerp(i_loc, z_p)
            q_base = d_q.slerp(i_q, roll_p)
            if abs(chest_rear_up) > 0.01:
                b_rot = ctrl.rest_rot[bname]
                q_w = world_euler_to_quat(chest_rear_up, 0.0, 0.0)
                pb.rotation_quaternion = q_base @ (b_rot.inverted() @ q_w @ b_rot)
            else:
                pb.rotation_quaternion = q_base
        elif bname.startswith("front_"):
            pb.rotation_quaternion = d_q.slerp(i_q, front_p)
        elif bname.startswith("hind_"):
            pb.rotation_quaternion = d_q.slerp(i_q, hind_p)
        elif bname in ("neck_01", "neck_02", "head"):
            q_base = d_q.slerp(i_q, neck_p)
            b_rot = ctrl.rest_rot[bname]
            q_w = world_euler_to_quat(
                dip_deg * (0.45 if bname == "neck_01" else 0.30),
                shake_yaw * (0.6 if bname == "head" else 0.3),
                0.0,
            )
            pb.rotation_quaternion = q_base @ (b_rot.inverted() @ q_w @ b_rot)
        else:
            pb.rotation_quaternion = d_q.slerp(i_q, 0.5 * (roll_p + front_p))

    # Guarantee exact Idle[0] finish
    if u > 0.94:
        t_fin = smootherstep((u - 0.94) / 0.06)
        for bname, (i_loc, i_q) in idle0_snap.items():
            if bname.startswith(("ribbon_", "tail_", "chest_medallion_", "vine_")):
                continue
            pb = arm.pose.bones[bname]
            pb.location = pb.location.lerp(i_loc, t_fin)
            pb.rotation_quaternion = pb.rotation_quaternion.slerp(i_q, t_fin)


DEER_STAG_CORE_JSON = Path(r"F:/FPSGAMEData/ArtProduction/AshenHornbearer/R5/deerstags_core_ref.json")
_DEER_RETARGET_CACHE: dict[str, "DeerStagClipRetargeter"] = {}
_DEER_CORE_RAW = None


def _catmull_rom_vec(p0: Vector, p1: Vector, p2: Vector, p3: Vector, t: float) -> Vector:
    """C1 Catmull-Rom cubic interpolation for smooth 30fps -> 60fps trajectory upsampling."""
    t2 = t * t
    t3 = t2 * t
    return 0.5 * (
        (2.0 * p1)
        + (-p0 + p2) * t
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
    )


def _catmull_rom_quat(q0: Quaternion, q1: Quaternion, q2: Quaternion, q3: Quaternion, t: float) -> Quaternion:
    """Smooth hemisphere-aligned cubic quaternion interpolation (eliminates 30fps->60fps velocity kinks)."""
    if q1.dot(q0) < 0.0:
        q0 = -q0
    if q1.dot(q2) < 0.0:
        q2 = -q2
    if q2.dot(q3) < 0.0:
        q3 = -q3
    t2 = t * t
    t3 = t2 * t
    w0 = -0.5 * t + t2 - 0.5 * t3
    w1 = 1.0 - 2.5 * t2 + 1.5 * t3
    w2 = 0.5 * t + 2.0 * t2 - 1.5 * t3
    w3 = -0.5 * t2 + 0.5 * t3
    q = Quaternion((
        w0 * q0.w + w1 * q1.w + w2 * q2.w + w3 * q3.w,
        w0 * q0.x + w1 * q1.x + w2 * q2.x + w3 * q3.x,
        w0 * q0.y + w1 * q1.y + w2 * q2.y + w3 * q3.y,
        w0 * q0.z + w1 * q1.z + w2 * q2.z + w3 * q3.z,
    ))
    return q.normalized()


def _soft_clamp_dir_above_floor(origin: Vector, d_norm: Vector, seg_len: float, floor_z: float, eps: float = 3.2) -> Vector:
    """C-infinity smooth floor cushion (ZERO hard-wall 16 deg/frame joint snaps!)."""
    if floor_z <= -90.0:
        return d_norm
    tip_z = origin.z + d_norm.z * seg_len
    delta = tip_z - floor_z
    if delta > eps * 4.5:
        return d_norm
    # C-infinity soft-max: strictly > floor_z everywhere, asymptotic to tip_z above floor_z + 3*eps!
    target_z = floor_z + 0.5 * (delta + math.sqrt(delta * delta + eps * eps))
    req_dz = clamp((target_z - origin.z) / max(seg_len, 1.0), -0.985, 0.985)
    h_xy = Vector((d_norm.x, d_norm.y, 0.0))
    if h_xy.length < 1e-4:
        h_xy = Vector((1.0, 0.0, 0.0))
    h_xy.normalize()
    rem = math.sqrt(max(0.0, 1.0 - req_dz * req_dz))
    return Vector((h_xy.x * rem, h_xy.y * rem, req_dz))


def _soft_cap_signed(val: float, knee: float, ceiling: float) -> float:
    av = abs(val)
    if av <= knee:
        return val
    span = max(ceiling - knee, 1e-3)
    capped = knee + span * math.tanh((av - knee) / span)
    return math.copysign(capped, val)


def _wrap_deg(a: float) -> float:
    return (a + 180.0) % 360.0 - 180.0


def _set_bone_world_delta_exact(ctrl: StagRigController, bname: str, dq_world: Quaternion) -> None:
    """Set bone local rotation so its exact world orientation becomes `dq_world @ rest_rot[bname]`."""
    arm = ctrl.arm
    pb = arm.pose.bones[bname]
    par = ctrl.parent_of[bname]
    if par:
        par_mat = arm.pose.bones[par].matrix.to_3x3()
        par_rest = arm.data.bones[par].matrix_local.to_3x3()
        par_delta = (par_mat @ par_rest.inverted()).to_quaternion()
    else:
        par_delta = Quaternion((1.0, 0.0, 0.0, 0.0))
    base_q = par_delta @ ctrl.rest_rot[bname]
    pb.rotation_quaternion = base_q.inverted() @ dq_world @ ctrl.rest_rot[bname]


class DeerStagClipRetargeter:
    """R18 Generalized Studio DeerStag Retargeter (C1/C2 Catmull-Rom 60fps):
       Uses `IdleBreathe[0]` as the universal neutral standing reference (`ref0`) so EVERY studio
       `SK_DeerStag` clip (`Death`, `Run`, `GetHit`, `IdleLookAround`, `Walk`) transfers cleanly
       onto 74-bone LORD `SK_AshenHornbearer` with zero rest-pose distortion!
    """

    SEG_PAIRS = {
        "front_upper_l":   ("STAG_-L-UpperArm", "STAG_-L-Forearm"),
        "front_forearm_l": ("STAG_-L-Forearm",  "STAG_-L-Hand"),
        "front_cannon_l":  ("STAG_-L-Hand",     "STAG_-L-Finger0"),
        "front_upper_r":   ("STAG_-R-UpperArm", "STAG_-R-Forearm"),
        "front_forearm_r": ("STAG_-R-Forearm",  "STAG_-R-Hand"),
        "front_cannon_r":  ("STAG_-R-Hand",     "STAG_-R-Finger0"),
        "hind_thigh_l":    ("STAG_-L-Thigh",    "STAG_-L-Calf"),
        "hind_shin_l":     ("STAG_-L-Calf",     "STAG_-L-HorseLink"),
        "hind_cannon_l":   ("STAG_-L-HorseLink","STAG_-L-Foot"),
        "hind_thigh_r":    ("STAG_-R-Thigh",    "STAG_-R-Calf"),
        "hind_shin_r":     ("STAG_-R-Calf",     "STAG_-R-HorseLink"),
        "hind_cannon_r":   ("STAG_-R-HorseLink","STAG_-R-Foot"),
        "neck_01":         ("STAG_-Neck",       "STAG_-Neck1"),
        "neck_02":         ("STAG_-Neck1",      "STAG_-Head"),
    }

    def __init__(self, raw_root: dict, clip_key: str, periodic: bool = False):
        self.parents: dict[str, str | None] = raw_root["parents"]
        self.rl: dict[str, dict] = raw_root["ref_local"]
        self.periodic = periodic
        c = raw_root["clips"][clip_key]
        self.frames: list[dict] = c["frames"]
        self.n_src = len(self.frames) - 1  # number of intervals (0..n_src)
        self.S = Matrix.Diagonal((1.0, -1.0, 1.0))

        # Universal standing neutral reference from IdleBreathe[0] (pelZ=99.9, all 4 hooves planted!)
        ref_fb = raw_root["clips"]["IdleBreathe"]["frames"][0]["bones"]
        self.ref_pos, self.ref_rot = self._eval_frame_world(ref_fb)
        self.rot0_inv = {bn: q.inverted() for bn, q in self.ref_rot.items()}
        self.pel0 = self.ref_pos["STAG_-Pelvis"].copy()
        self.pel_z_stand = self.pel0.z  # 99.9 cm
        self.seg_dir0 = {
            dst: (self.ref_pos[b] - self.ref_pos[a]).normalized()
            for dst, (a, b) in self.SEG_PAIRS.items()
        }

        self.world_pos: list[dict[str, Vector]] = []
        self.world_rot: list[dict[str, Quaternion]] = []
        self.world_delta: list[dict[str, Quaternion]] = []
        for f in self.frames:
            wp, wr = self._eval_frame_world(f["bones"])
            wd = {bn: (wr[bn] @ self.rot0_inv[bn]).normalized() for bn in wr}
            if self.world_delta:
                prev_wd = self.world_delta[-1]
                for bn in wd:
                    if prev_wd[bn].dot(wd[bn]) < 0.0:
                        wd[bn] = -wd[bn]
            self.world_pos.append(wp)
            self.world_rot.append(wr)
            self.world_delta.append(wd)

        self.pel_z_rest = self.world_pos[-1]["STAG_-Pelvis"].z

    def _eval_frame_world(self, fb: dict) -> tuple[dict[str, Vector], dict[str, Quaternion]]:
        cache: dict[str, Matrix] = {}

        def get_m(bn: str) -> Matrix:
            if bn in cache:
                return cache[bn]
            tr = fb.get(bn) or self.rl.get(bn)
            if tr:
                m = Quaternion(tr["quat"]).to_matrix().to_4x4()
                m.translation = Vector(tr["loc"])
            else:
                m = Matrix.Identity(4)
            par = self.parents.get(bn)
            wm = (get_m(par) @ m) if par else m
            cache[bn] = wm
            return wm

        for bn in self.rl:
            get_m(bn)

        wp, wr = {}, {}
        S = self.S
        for bn, wm in cache.items():
            t = wm.translation
            wp[bn] = Vector((t.x, -t.y, t.z))
            rb = S @ wm.to_3x3() @ S
            wr[bn] = rb.to_quaternion().normalized()
        return wp, wr

    def _idx4(self, u: float) -> tuple[int, int, int, int, float]:
        if self.periodic:
            ff = (u % 1.0) * self.n_src
            i1 = int(math.floor(ff)) % self.n_src
            t = ff - math.floor(ff)
            i0 = (i1 - 1) % self.n_src
            i2 = (i1 + 1) % self.n_src
            i3 = (i1 + 2) % self.n_src
            return i0, i1, i2, i3, t
        ff = clamp(u, 0.0, 1.0) * self.n_src
        i1 = min(int(math.floor(ff)), self.n_src)
        t = ff - i1
        i0 = max(i1 - 1, 0)
        i2 = min(i1 + 1, self.n_src)
        i3 = min(i1 + 2, self.n_src)
        return i0, i1, i2, i3, t

    def sample_pos(self, bn: str, u: float) -> Vector:
        i0, i1, i2, i3, t = self._idx4(u)
        return _catmull_rom_vec(
            self.world_pos[i0][bn], self.world_pos[i1][bn],
            self.world_pos[i2][bn], self.world_pos[i3][bn], t,
        )

    def sample_world_delta(self, bn: str, u: float) -> Quaternion:
        i0, i1, i2, i3, t = self._idx4(u)
        return _catmull_rom_quat(
            self.world_delta[i0][bn], self.world_delta[i1][bn],
            self.world_delta[i2][bn], self.world_delta[i3][bn], t,
        )

    def sample_seg_dir(self, dst_bone: str, u: float, rest_dir_ashen: Vector) -> Vector:
        a_bn, b_bn = self.SEG_PAIRS[dst_bone]
        d_cur = (self.sample_pos(b_bn, u) - self.sample_pos(a_bn, u)).normalized()
        q_sw = self.seg_dir0[dst_bone].rotation_difference(d_cur)
        return (q_sw @ rest_dir_ashen).normalized()


def get_deer_retargeter(clip_key: str, periodic: bool = False) -> DeerStagClipRetargeter:
    global _DEER_CORE_RAW
    cache_k = f"{clip_key}_{periodic}"
    if cache_k not in _DEER_RETARGET_CACHE:
        if _DEER_CORE_RAW is None:
            _DEER_CORE_RAW = json.loads(DEER_STAG_CORE_JSON.read_text(encoding="utf-8"))
        _DEER_RETARGET_CACHE[cache_k] = DeerStagClipRetargeter(_DEER_CORE_RAW, clip_key, periodic=periodic)
    return _DEER_RETARGET_CACHE[cache_k]


def eval_death_pose(ctrl: StagRigController, u: float, idle0_snap: dict):
    """R18 Ultra-Smooth Living Quadruped Stag Death (2.333s / 140f @ 60fps — Catmull-Rom Retarget from `ANIM_DeerStag_Death`):
       - C1/C2 Catmull-Rom 60fps upsampling + C-infinity soft-floor cushion (ZERO 16 deg/f floor-wall snaps!)
       - Smooth 10-frame Idle[0] entry & 12-frame ease-to-stillness tail (0.0 deg/f velocity at final frame!)
       - Full 4-beat living collapse: gut-shot recoil -> desperate stagger -> heavy right-flank crash &
         airborne limb whip -> skull crash + dying gasp lift -> flush dead stillness!
    """
    arm = ctrl.arm
    ret = get_deer_retargeter("Death", periodic=False)

    # Ease final 10% smoothly to dead-zero velocity so last frames settle with weighty organic stillness!
    u_src = u
    if u > 0.88:
        s = (u - 0.88) / 0.12
        # Cubic ease-out with slope=1 at s=0 and slope=0 at s=1 -> maps [0.88..1.00] -> [0.88..1.00] C1 smoothly!
        u_src = 0.88 + 0.12 * (1.0 - (1.0 - s) ** 2.2)

    p_stag = ret.sample_pos("STAG_-Pelvis", u_src)
    scale_xy = 1.42
    pel_x = (p_stag.x - ret.pel0.x) * scale_xy
    pel_y = (p_stag.y - ret.pel0.y) * scale_xy
    z_frac = (p_stag.z - ret.pel_z_rest) / max(ret.pel_z_stand - ret.pel_z_rest, 1.0)
    pel_z_abs = 38.6 + (150.2 - 38.6) * z_frac

    dq_pel = ret.sample_world_delta("STAG_-Pelvis", u_src)
    e_pel = dq_pel.to_euler("XYZ")
    pel_pitch_deg = math.degrees(e_pel.x)
    pel_roll_right_deg = _soft_cap_signed(-math.degrees(e_pel.y), 74.0, 86.5)
    pel_yaw_left_deg = math.degrees(e_pel.z)
    dq_pel_capped = world_euler_to_quat(pel_pitch_deg, pel_yaw_left_deg, pel_roll_right_deg)

    dq_sp0 = ret.sample_world_delta("STAG_-Spine", u_src)
    dq_sp1 = ret.sample_world_delta("STAG_-Spine1", u_src)
    rel_s1 = dq_sp0 @ dq_pel.inverted()
    rel_s2 = dq_sp1 @ dq_sp0.inverted()
    q_id = Quaternion((1.0, 0.0, 0.0, 0.0))

    flat_body = smootherstep((abs(pel_roll_right_deg) - 52.0) / 34.0)
    upright_w = 1.0 - smootherstep((abs(pel_roll_right_deg) - 20.0) / 42.0)
    q_flank_settle = world_euler_to_quat(0.0, -0.8 * flat_body, 0.0)
    dead_settle = smootherstep((u_src - 0.82) / 0.17)

    def apply_spine_and_legs(pz_abs: float, do_floor_clamp: bool, do_hind_flex: bool) -> Quaternion:
        ctrl.set_pelvis_world_offset(Vector((pel_x, pel_y, pz_abs - ctrl.rest_head["pelvis"].z)))
        _set_bone_world_delta_exact(ctrl, "pelvis", dq_pel_capped)
        bpy.context.view_layer.update()

        q_acc_loc = dq_pel_capped
        for bname, rel_q, w_seg in (
            ("spine_01", rel_s1, 0.48),
            ("spine_02", rel_s1, 0.48),
            ("spine_03", rel_s2, 0.45),
            ("chest",    rel_s2, 0.50),
        ):
            q_acc_loc = q_flank_settle @ q_id.slerp(rel_q, w_seg) @ q_acc_loc
            _set_bone_world_delta_exact(ctrl, bname, q_acc_loc)
            bpy.context.view_layer.update()

        pel_pb = arm.pose.bones["pelvis"]
        pel_fwd = (pel_pb.tail - pel_pb.head)
        pel_fwd_xy = Vector((pel_fwd.x, pel_fwd.y, 0.0))
        pel_fwd_xy = pel_fwd_xy.normalized() if pel_fwd_xy.length > 1e-4 else Vector((0.0, -1.0, 0.0))
        body_right = pel_fwd_xy.cross(Vector((0.0, 0.0, 1.0))).normalized()

        # Front legs: pure retargeted DeerStag FK + C-infinity soft-floor cushion (ZERO 16 deg/f snaps!)
        for side, s_tag in (("r", "R"), ("l", "L")):
            dq_cl = ret.sample_world_delta(f"STAG_-{s_tag}-Clavicle", u_src)
            rel_cl = dq_cl @ dq_sp1.inverted()
            _set_bone_world_delta_exact(ctrl, f"front_scapula_{side}", q_id.slerp(rel_cl, 0.55) @ q_acc_loc)
            bpy.context.view_layer.update()

            d_cn_raw = ret.sample_seg_dir(f"front_cannon_{side}", u_src, (ctrl.rest_tail[f"front_cannon_{side}"] - ctrl.rest_head[f"front_cannon_{side}"]).normalized())
            flat_leg = max(flat_body, clamp(1.0 - abs(d_cn_raw.z), 0.0, 1.0))
            fz_up = lerp(70.0, 17.2, flat_leg) if do_floor_clamp else -100.0
            fz_fa = lerp(38.0, 15.6, flat_leg) if do_floor_clamp else -100.0
            fz_cn = lerp(22.5, 13.0, flat_leg) if do_floor_clamp else -100.0
            fz_hf = lerp(0.2,  12.0, flat_leg) if do_floor_clamp else -100.0

            grav_z = -0.34 * dead_settle if side == "l" else -0.10 * dead_settle
            for bn, fz, gw in (
                (f"front_upper_{side}",   fz_up, 0.45),
                (f"front_forearm_{side}", fz_fa, 0.85),
                (f"front_cannon_{side}",  fz_cn, 1.00),
            ):
                rest_d = (ctrl.rest_tail[bn] - ctrl.rest_head[bn]).normalized()
                tgt_d = ret.sample_seg_dir(bn, u_src, rest_d)
                if abs(grav_z) > 1e-4:
                    tgt_d = (tgt_d + Vector((0.0, 0.0, grav_z * gw))).normalized()
                org = arm.pose.bones[bn].head.copy()
                tgt_d = _soft_clamp_dir_above_floor(org, tgt_d, ctrl.rest_len[bn], fz, eps=3.6)
                ctrl.aim_bone_world(bn, tgt_d)
                bpy.context.view_layer.update()

            bn_hf = f"front_hoof_{side}"
            dq_hf = ret.sample_world_delta(f"STAG_-{s_tag}-Finger0", u_src)
            rest_hf = (ctrl.rest_tail[bn_hf] - ctrl.rest_head[bn_hf]).normalized()
            tgt_hf = (dq_hf @ rest_hf).normalized()
            if abs(grav_z) > 1e-4:
                tgt_hf = (tgt_hf + Vector((0.0, 0.0, grav_z * 0.55))).normalized()
            org_hf = arm.pose.bones[bn_hf].head.copy()
            ctrl.aim_bone_world(bn_hf, _soft_clamp_dir_above_floor(org_hf, tgt_hf, ctrl.rest_len[bn_hf], fz_hf, eps=2.8))
            bpy.context.view_layer.update()

        # Hind legs: pure retargeted DeerStag FK + minimal smooth sagittal flexion on upright stance + C-infinity floor
        for side, s_tag in (("r", "R"), ("l", "L")):
            d_cn_raw = ret.sample_seg_dir(f"hind_cannon_{side}", u_src, (ctrl.rest_tail[f"hind_cannon_{side}"] - ctrl.rest_head[f"hind_cannon_{side}"]).normalized())
            flat_leg = max(flat_body, clamp(1.0 - abs(d_cn_raw.z), 0.0, 1.0))
            fz_th = lerp(70.0, 16.0, flat_leg) if do_floor_clamp else -100.0
            fz_sh = lerp(42.0, 14.0, flat_leg) if do_floor_clamp else -100.0
            fz_cn = lerp(21.0, 12.2, flat_leg) if do_floor_clamp else -100.0
            fz_ps = lerp(11.6, 11.4, flat_leg) if do_floor_clamp else -100.0
            fz_hf = lerp(0.2,  11.0, flat_leg) if do_floor_clamp else -100.0
            grav_z = -0.36 * dead_settle if side == "l" else -0.10 * dead_settle
            dq_ft = ret.sample_world_delta(f"STAG_-{s_tag}-Foot", u_src)

            base_dirs = {}
            for bn, gw in ((f"hind_thigh_{side}", 0.45), (f"hind_shin_{side}", 0.80), (f"hind_cannon_{side}", 1.00)):
                rest_d = (ctrl.rest_tail[bn] - ctrl.rest_head[bn]).normalized()
                d = ret.sample_seg_dir(bn, u_src, rest_d)
                if abs(grav_z) > 1e-4:
                    d = (d + Vector((0.0, 0.0, grav_z * gw))).normalized()
                base_dirs[bn] = d
            for bn in (f"hind_pastern_{side}", f"hind_hoof_{side}"):
                rest_d = (ctrl.rest_tail[bn] - ctrl.rest_head[bn]).normalized()
                d = (dq_ft @ rest_d).normalized()
                if abs(grav_z) > 1e-4:
                    d = (d + Vector((0.0, 0.0, grav_z * 0.5))).normalized()
                base_dirs[bn] = d

            def apply_hind_with_flex(flex_deg: float, clamp_it: bool) -> float:
                q_th = Quaternion(body_right, math.radians(+0.80 * flex_deg))
                q_sh = Quaternion(body_right, math.radians(-1.05 * flex_deg))
                q_cn = Quaternion(body_right, math.radians(+0.55 * flex_deg))
                for bn, q_f, fz in (
                    (f"hind_thigh_{side}",   q_th, fz_th),
                    (f"hind_shin_{side}",    q_sh, fz_sh),
                    (f"hind_cannon_{side}",  q_cn, fz_cn),
                ):
                    tgt_d = (q_f @ base_dirs[bn]).normalized()
                    if clamp_it:
                        org = arm.pose.bones[bn].head.copy()
                        tgt_d = _soft_clamp_dir_above_floor(org, tgt_d, ctrl.rest_len[bn], fz, eps=3.6)
                    ctrl.aim_bone_world(bn, tgt_d)
                    bpy.context.view_layer.update()
                for bn, fz in ((f"hind_pastern_{side}", fz_ps), (f"hind_hoof_{side}", fz_hf)):
                    tgt_d = base_dirs[bn]
                    if clamp_it:
                        org = arm.pose.bones[bn].head.copy()
                        tgt_d = _soft_clamp_dir_above_floor(org, tgt_d, ctrl.rest_len[bn], fz, eps=2.8)
                    ctrl.aim_bone_world(bn, tgt_d)
                    bpy.context.view_layer.update()
                return arm.pose.bones[f"hind_hoof_{side}"].tail.z

            flex_use = 0.0
            if do_hind_flex and upright_w > 0.03:
                z0 = apply_hind_with_flex(0.0, clamp_it=False)
                if z0 < 0.65:
                    lo, hi = 0.0, 26.0 * upright_w
                    for _ in range(7):
                        mid = 0.5 * (lo + hi)
                        if apply_hind_with_flex(mid, clamp_it=False) < 0.65:
                            lo = mid
                        else:
                            hi = mid
                    flex_use = hi
            apply_hind_with_flex(flex_use, clamp_it=do_floor_clamp)

        return q_acc_loc

    # Pass 1: smooth C-infinity auto-ground on upright front hooves
    if upright_w > 1e-3:
        apply_spine_and_legs(pel_z_abs, do_floor_clamp=False, do_hind_flex=False)
        min_front_z = min(arm.pose.bones["front_hoof_l"].tail.z, arm.pose.bones["front_hoof_r"].tail.z)
        deficit = 2.0 - min_front_z
        soft_lift = 0.5 * (deficit + math.sqrt(deficit * deficit + 2.2 * 2.2))
        pel_z_abs += clamp(soft_lift, 0.0, 8.0) * upright_w

    q_acc = apply_spine_and_legs(pel_z_abs, do_floor_clamp=True, do_hind_flex=True)

    # Neck & Antler-Crowned Skull with antler-safe relative yaw cap + smooth dying gasp lift
    ch_pb = arm.pose.bones["chest"]
    ch_fwd = (ch_pb.tail - ch_pb.head)
    ch_fwd_xy = Vector((ch_fwd.x, ch_fwd.y, 0.0))
    ch_fwd_xy = ch_fwd_xy.normalized() if ch_fwd_xy.length > 1e-4 else Vector((0.0, -1.0, 0.0))
    chest_yaw_deg = math.degrees(math.atan2(ch_fwd_xy.x, -ch_fwd_xy.y))

    dq_hd_raw = ret.sample_world_delta("STAG_-Head", u_src)
    e_hd = dq_hd_raw.to_euler("XYZ")
    hd_pitch_raw = clamp(math.degrees(e_hd.x), -22.0, +38.0)
    hd_roll_r_raw = -math.degrees(e_hd.y)
    hd_yaw_l_raw = math.degrees(e_hd.z)

    rel_hd_yaw = _soft_cap_signed(_wrap_deg(hd_yaw_l_raw - chest_yaw_deg), 12.0, 22.0)
    hd_yaw_l = chest_yaw_deg + rel_hd_yaw

    near_g = smootherstep((u_src - 0.48) / 0.26)
    hd_pitch = lerp(hd_pitch_raw, clamp(hd_pitch_raw, -1.5, 18.5), near_g)
    gasp_up = near_g * clamp((14.0 - hd_pitch) / 16.0, 0.0, 1.0)
    roll_ceil = lerp(23.5, 34.0, clamp((hd_pitch + 1.5) / 15.5, 0.0, 1.0))
    hd_roll_r = lerp(_soft_cap_signed(hd_roll_r_raw, 28.0, 42.0), _soft_cap_signed(hd_roll_r_raw, 18.0, roll_ceil), near_g)

    ch_right_xy = Vector((-ch_fwd_xy.y, ch_fwd_xy.x, 0.0))
    for bn, fz, lat_scale in (("neck_01", 42.5 + 4.5 * gasp_up, 0.45), ("neck_02", 49.5 + 11.0 * gasp_up, 0.50)):
        rest_d = (ctrl.rest_tail[bn] - ctrl.rest_head[bn]).normalized()
        tgt_d = ret.sample_seg_dir(bn, u_src, rest_d)
        lat_comp = tgt_d.x * ch_right_xy.x + tgt_d.y * ch_right_xy.y
        tgt_d = Vector((
            tgt_d.x - (1.0 - lat_scale) * lat_comp * ch_right_xy.x,
            tgt_d.y - (1.0 - lat_scale) * lat_comp * ch_right_xy.y,
            tgt_d.z,
        )).normalized()
        org = arm.pose.bones[bn].head.copy()
        tgt_d = _soft_clamp_dir_above_floor(org, tgt_d, ctrl.rest_len[bn], fz, eps=3.2)
        ctrl.aim_bone_world(bn, tgt_d)
        bpy.context.view_layer.update()

    _set_bone_world_delta_exact(ctrl, "head", world_euler_to_quat(hd_pitch, hd_yaw_l, hd_roll_r))
    bpy.context.view_layer.update()

    # Smooth 10-frame C2 seam from exact Idle[0] (eliminates f=4..5 abrupt snap!)
    if u < 0.072:
        blend_toward_snapshot(arm, idle0_snap, 1.0 - smootherstep(u / 0.072))
    bpy.context.view_layer.update()


def eval_idle_pose_r18(ctrl: StagRigController, u: float, idle0_snap: dict):
    """R18 Living Regal Lord Stag Idle (4.00s / 240f @ 60fps, seamless C2 loop passing through Idle[0]):
       Replaces robotic 1 cm sine wave with authentic DeerStag-phrased breathing, asymmetric attentive
       right-hold -> weighted sweep -> left-hold gaze survey, heavy antler inertia & subtle grounded weight shift!
    """
    arm = ctrl.arm
    # Two-phrase natural breathing (deep inhale -> calm hold -> gentle exhale -> micro-breath)
    breath = 0.68 * math.sin(u * 2.0 * math.pi) + 0.32 * math.sin(u * 4.0 * math.pi - 0.55)
    chest_swell = math.sin(u * 2.0 * math.pi - 0.25)

    # Asymmetric attentive Look-Around phrasing (0.00 center -> 0.28..0.40 alert right hold ->
    # 0.52 center sweep -> 0.68..0.80 inquisitive left hold -> 1.00 center!)
    def survey_curve(uu: float) -> float:
        uu = uu % 1.0
        r_hold = smootherstep((uu - 0.10) / 0.18) * (1.0 - smootherstep((uu - 0.40) / 0.14))
        l_hold = smootherstep((uu - 0.54) / 0.16) * (1.0 - smootherstep((uu - 0.80) / 0.14))
        return -1.00 * r_hold + 0.88 * l_hold

    yaw_n = survey_curve(u)
    yaw_h = survey_curve(u - 0.025)  # Head & giant flaming antlers lag slightly with real rotational mass!
    # Proud chin lift while looking right, slight inquisitive dip while looking left
    look_pitch = -3.8 * max(0.0, -yaw_h) + 3.2 * max(0.0, yaw_h) + 1.4 * breath
    look_roll  = -5.2 * max(0.0, -yaw_h) + 5.8 * max(0.0, yaw_h)

    # Living torso weight-shift & breathing heave (pelZ -4.8..+1.0 cm around 150.2 -> 5.8 cm organic chest life!)
    pel_x = 3.8 * yaw_n + 0.9 * math.sin(u * 4.0 * math.pi)
    pel_y = 2.0 * breath - 1.4 * abs(yaw_n)
    pel_z = -3.5 + 2.4 * breath - 1.2 * abs(yaw_n)  # matches idle0_snap z=-3.5 at u=0!

    ctrl.set_pelvis_world_offset(Vector((pel_x, pel_y, pel_z)))
    ctrl.set_bone_world_delta("pelvis",   pitch_down_deg=1.3 * breath,           yaw_left_deg=2.8 * yaw_n,  roll_right_deg=1.6 * yaw_n)
    ctrl.set_bone_world_delta("spine_01", pitch_down_deg=-1.0 * chest_swell,     yaw_left_deg=2.0 * yaw_n)
    ctrl.set_bone_world_delta("spine_02", pitch_down_deg=-1.4 * chest_swell,     yaw_left_deg=2.6 * yaw_n)
    ctrl.set_bone_world_delta("spine_03", pitch_down_deg=-1.2 * chest_swell,     yaw_left_deg=3.0 * yaw_n)
    ctrl.set_bone_world_delta("chest",    pitch_down_deg=-1.8 * chest_swell,     yaw_left_deg=4.0 * yaw_n,  roll_right_deg=-1.4 * yaw_n)
    ctrl.set_bone_world_delta("neck_01",  pitch_down_deg=2.6 * breath + 0.35 * look_pitch, yaw_left_deg=7.5 * yaw_n, roll_right_deg=0.35 * look_roll)
    ctrl.set_bone_world_delta("neck_02",  pitch_down_deg=2.2 * breath + 0.35 * look_pitch, yaw_left_deg=7.0 * yaw_h, roll_right_deg=0.35 * look_roll)
    ctrl.set_bone_world_delta("head",     pitch_down_deg=-1.6 * breath + 0.55 * look_pitch, yaw_left_deg=6.5 * yaw_h, roll_right_deg=0.55 * look_roll)

    # Subtle scapula breath/weight give
    ctrl.set_bone_world_delta("front_scapula_l", pitch_down_deg=1.6 * breath + 1.8 * yaw_n)
    ctrl.set_bone_world_delta("front_scapula_r", pitch_down_deg=1.6 * breath - 1.8 * yaw_n)

    bpy.context.view_layer.update()
    # Ground all 4 hooves flush on Z=+0.4 cm with calibrated IK target heights (zero skate, zero sink!)
    ctrl.solve_front_leg_ik("l", Vector((ctrl.hoof_rest["FL"].x, ctrl.hoof_rest["FL"].y, 1.0)))
    ctrl.solve_front_leg_ik("r", Vector((ctrl.hoof_rest["FR"].x, ctrl.hoof_rest["FR"].y, 1.0)))
    ctrl.solve_hind_leg_ik("l",  Vector((ctrl.hoof_rest["HL"].x, ctrl.hoof_rest["HL"].y, 3.6)), stifle_boost=-4.0)
    ctrl.solve_hind_leg_ik("r",  Vector((ctrl.hoof_rest["HR"].x, ctrl.hoof_rest["HR"].y, 3.6)), stifle_boost=-4.0)

    # Smooth C2 blend into exact canonical idle0_snap at u=0 / u=1 so ALL combat clips connect with ZERO pop!
    d_edge = min(u, 1.0 - u)
    if d_edge < 0.08:
        blend_toward_snapshot(arm, idle0_snap, 1.0 - smootherstep(d_edge / 0.08))
    bpy.context.view_layer.update()


def eval_run_pose_r18(ctrl: StagRigController, u: float):
    """R18 Fluid Bounding Stag Gallop (0.80s / 48f @ 60fps — Periodic Catmull-Rom Retarget from `ANIM_DeerStag_Run`):
       Eliminates the 37.1 deg/frame equine elbow/carpus wall snap & rigid 5.4 deg frozen neck!
       Delivers authentic sweeping deer leaps, elastic spinal wave, dynamic +18 deg head/antler counter-nod,
       and C-infinity auto-grounded stance hooves with 0.00 cm seamless periodicity!
    """
    arm = ctrl.arm
    ret = get_deer_retargeter("Run", periodic=True)
    q_id = Quaternion((1.0, 0.0, 0.0, 0.0))

    # Calibrate bounding height & pitch for massive 2.75m LORD boss weight (powerful majestic bound, never floaty!)
    p_stag = ret.sample_pos("STAG_-Pelvis", u)
    pel_x = (p_stag.x - ret.pel0.x) * 1.15
    pel_y = (p_stag.y - ret.pel0.y) * 1.15
    pel_z_abs = 146.5 + (p_stag.z - ret.pel_z_stand) * 0.72  # ~136..176 cm athletic boss bound!

    dq_pel_raw = ret.sample_world_delta("STAG_-Pelvis", u)
    e_pel = dq_pel_raw.to_euler("XYZ")
    pel_pitch = math.degrees(e_pel.x) * 0.68
    pel_roll_r = -math.degrees(e_pel.y) * 0.75
    pel_yaw_l = math.degrees(e_pel.z) * 0.75
    dq_pel = world_euler_to_quat(pel_pitch, pel_yaw_l, pel_roll_r)

    dq_sp0 = ret.sample_world_delta("STAG_-Spine", u)
    dq_sp1 = ret.sample_world_delta("STAG_-Spine1", u)
    rel_s1 = dq_sp0 @ dq_pel_raw.inverted()
    rel_s2 = dq_sp1 @ dq_sp0.inverted()

    def apply_run_body_and_legs(pz_abs: float, do_floor_clamp: bool) -> Quaternion:
        ctrl.set_pelvis_world_offset(Vector((pel_x, pel_y, pz_abs - ctrl.rest_head["pelvis"].z)))
        _set_bone_world_delta_exact(ctrl, "pelvis", dq_pel)
        bpy.context.view_layer.update()

        q_acc = dq_pel
        for bname, rel_q, w_seg in (
            ("spine_01", rel_s1, 0.42),
            ("spine_02", rel_s1, 0.44),
            ("spine_03", rel_s2, 0.42),
            ("chest",    rel_s2, 0.46),
        ):
            q_acc = q_id.slerp(rel_q, w_seg) @ q_acc
            _set_bone_world_delta_exact(ctrl, bname, q_acc)
            bpy.context.view_layer.update()

        for side, s_tag in (("r", "R"), ("l", "L")):
            dq_cl = ret.sample_world_delta(f"STAG_-{s_tag}-Clavicle", u)
            rel_cl = dq_cl @ dq_sp1.inverted()
            _set_bone_world_delta_exact(ctrl, f"front_scapula_{side}", q_id.slerp(rel_cl, 0.50) @ q_acc)
            bpy.context.view_layer.update()

            for bn, fz in (
                (f"front_upper_{side}",   64.0),
                (f"front_forearm_{side}", 34.0),
                (f"front_cannon_{side}",  21.5),
            ):
                rest_d = (ctrl.rest_tail[bn] - ctrl.rest_head[bn]).normalized()
                tgt_d = ret.sample_seg_dir(bn, u, rest_d)
                if do_floor_clamp:
                    tgt_d = _soft_clamp_dir_above_floor(arm.pose.bones[bn].head.copy(), tgt_d, ctrl.rest_len[bn], fz, eps=3.0)
                ctrl.aim_bone_world(bn, tgt_d)
                bpy.context.view_layer.update()

            bn_hf = f"front_hoof_{side}"
            dq_hf = ret.sample_world_delta(f"STAG_-{s_tag}-Finger0", u)
            rest_hf = (ctrl.rest_tail[bn_hf] - ctrl.rest_head[bn_hf]).normalized()
            tgt_hf = (dq_hf @ rest_hf).normalized()
            if do_floor_clamp:
                tgt_hf = _soft_clamp_dir_above_floor(arm.pose.bones[bn_hf].head.copy(), tgt_hf, ctrl.rest_len[bn_hf], 0.3, eps=2.4)
            ctrl.aim_bone_world(bn_hf, tgt_hf)
            bpy.context.view_layer.update()

        for side, s_tag in (("r", "R"), ("l", "L")):
            for bn, fz in (
                (f"hind_thigh_{side}",  64.0),
                (f"hind_shin_{side}",   36.0),
                (f"hind_cannon_{side}", 19.5),
            ):
                rest_d = (ctrl.rest_tail[bn] - ctrl.rest_head[bn]).normalized()
                tgt_d = ret.sample_seg_dir(bn, u, rest_d)
                if do_floor_clamp:
                    tgt_d = _soft_clamp_dir_above_floor(arm.pose.bones[bn].head.copy(), tgt_d, ctrl.rest_len[bn], fz, eps=3.0)
                ctrl.aim_bone_world(bn, tgt_d)
                bpy.context.view_layer.update()

            dq_ft = ret.sample_world_delta(f"STAG_-{s_tag}-Foot", u)
            for bn, fz in ((f"hind_pastern_{side}", 10.5), (f"hind_hoof_{side}", 0.3)):
                rest_d = (ctrl.rest_tail[bn] - ctrl.rest_head[bn]).normalized()
                tgt_d = (dq_ft @ rest_d).normalized()
                if do_floor_clamp:
                    tgt_d = _soft_clamp_dir_above_floor(arm.pose.bones[bn].head.copy(), tgt_d, ctrl.rest_len[bn], fz, eps=2.4)
                ctrl.aim_bone_world(bn, tgt_d)
                bpy.context.view_layer.update()

        return q_acc

    # Pass 1: smooth C-infinity ground support so stance hooves kiss Z=+0.5 cm without ever sinking underground!
    apply_run_body_and_legs(pel_z_abs, do_floor_clamp=False)
    min_hf_z = min(arm.pose.bones[bn].tail.z for bn in ("front_hoof_l", "front_hoof_r", "hind_hoof_l", "hind_hoof_r"))
    deficit = 0.65 - min_hf_z
    soft_lift = 0.5 * (deficit + math.sqrt(deficit * deficit + 3.0 * 3.0)) - 0.5
    pel_z_abs += clamp(soft_lift, 0.0, 22.0)

    apply_run_body_and_legs(pel_z_abs, do_floor_clamp=True)

    # Dynamic living neck & antler counter-nod (scaled gently so braziers look majestic & balanced while running!)
    for bn, damp in (("neck_01", 0.72), ("neck_02", 0.72)):
        rest_d = (ctrl.rest_tail[bn] - ctrl.rest_head[bn]).normalized()
        tgt_d = ret.sample_seg_dir(bn, u, rest_d)
        tgt_d = rest_d.lerp(tgt_d, damp).normalized()
        ctrl.aim_bone_world(bn, tgt_d)
        bpy.context.view_layer.update()

    dq_hd = ret.sample_world_delta("STAG_-Head", u)
    e_hd = dq_hd.to_euler("XYZ")
    hd_pitch = clamp(math.degrees(e_hd.x) * 0.68 - 4.0, -16.0, 18.0)
    hd_roll_r = -math.degrees(e_hd.y) * 0.55
    hd_yaw_l = math.degrees(e_hd.z) * 0.55
    _set_bone_world_delta_exact(ctrl, "head", world_euler_to_quat(hd_pitch, hd_yaw_l, hd_roll_r))
    bpy.context.view_layer.update()


def eval_hit_react_pose_r18(ctrl: StagRigController, u: float, idle0_snap: dict):
    """R18 Heavy Boss HitReact (0.70s / 42f @ 60fps — Catmull-Rom Retarget from `ANIM_DeerStag_GetHit`):
       Eliminates the 32.7 deg/f single-leg twitch! Full-body shock recoil (+14 cm back, -12 cm compression)
       absorbed organically across all 4 grounded legs + dramatic antler-safe head shudder -> exact Idle[0]!
    """
    arm = ctrl.arm
    ret = get_deer_retargeter("GetHit", periodic=False)
    q_id = Quaternion((1.0, 0.0, 0.0, 0.0))

    p_stag = ret.sample_pos("STAG_-Pelvis", u)
    pel_x = (p_stag.x - ret.pel0.x) * 1.25
    pel_y = (p_stag.y - ret.pel0.y) * 1.32
    pel_z_abs = 150.2 + (p_stag.z - ret.pel_z_stand) * 1.15

    dq_pel_raw = ret.sample_world_delta("STAG_-Pelvis", u)
    e_pel = dq_pel_raw.to_euler("XYZ")
    pel_pitch = math.degrees(e_pel.x) * 0.85
    pel_roll_r = -math.degrees(e_pel.y) * 0.85
    pel_yaw_l = math.degrees(e_pel.z) * 0.85
    dq_pel = world_euler_to_quat(pel_pitch, pel_yaw_l, pel_roll_r)

    dq_sp0 = ret.sample_world_delta("STAG_-Spine", u)
    dq_sp1 = ret.sample_world_delta("STAG_-Spine1", u)
    rel_s1 = dq_sp0 @ dq_pel_raw.inverted()
    rel_s2 = dq_sp1 @ dq_sp0.inverted()

    def apply_hit_body_and_legs(pz_abs: float, do_floor_clamp: bool, do_hind_flex: bool) -> Quaternion:
        ctrl.set_pelvis_world_offset(Vector((pel_x, pel_y, pz_abs - ctrl.rest_head["pelvis"].z)))
        _set_bone_world_delta_exact(ctrl, "pelvis", dq_pel)
        bpy.context.view_layer.update()

        q_acc = dq_pel
        for bname, rel_q, w_seg in (
            ("spine_01", rel_s1, 0.48),
            ("spine_02", rel_s1, 0.48),
            ("spine_03", rel_s2, 0.45),
            ("chest",    rel_s2, 0.48),
        ):
            q_acc = q_id.slerp(rel_q, w_seg) @ q_acc
            _set_bone_world_delta_exact(ctrl, bname, q_acc)
            bpy.context.view_layer.update()

        pel_pb = arm.pose.bones["pelvis"]
        pel_fwd = (pel_pb.tail - pel_pb.head)
        pel_fwd_xy = Vector((pel_fwd.x, pel_fwd.y, 0.0))
        pel_fwd_xy = pel_fwd_xy.normalized() if pel_fwd_xy.length > 1e-4 else Vector((0.0, -1.0, 0.0))
        body_right = pel_fwd_xy.cross(Vector((0.0, 0.0, 1.0))).normalized()

        for side, s_tag in (("r", "R"), ("l", "L")):
            dq_cl = ret.sample_world_delta(f"STAG_-{s_tag}-Clavicle", u)
            rel_cl = dq_cl @ dq_sp1.inverted()
            _set_bone_world_delta_exact(ctrl, f"front_scapula_{side}", q_id.slerp(rel_cl, 0.55) @ q_acc)
            bpy.context.view_layer.update()

            for bn, fz in ((f"front_upper_{side}", 70.0), (f"front_forearm_{side}", 38.0), (f"front_cannon_{side}", 22.5)):
                rest_d = (ctrl.rest_tail[bn] - ctrl.rest_head[bn]).normalized()
                tgt_d = ret.sample_seg_dir(bn, u, rest_d)
                if do_floor_clamp:
                    tgt_d = _soft_clamp_dir_above_floor(arm.pose.bones[bn].head.copy(), tgt_d, ctrl.rest_len[bn], fz, eps=3.2)
                ctrl.aim_bone_world(bn, tgt_d)
                bpy.context.view_layer.update()

            bn_hf = f"front_hoof_{side}"
            dq_hf = ret.sample_world_delta(f"STAG_-{s_tag}-Finger0", u)
            rest_hf = (ctrl.rest_tail[bn_hf] - ctrl.rest_head[bn_hf]).normalized()
            tgt_hf = (dq_hf @ rest_hf).normalized()
            if do_floor_clamp:
                tgt_hf = _soft_clamp_dir_above_floor(arm.pose.bones[bn_hf].head.copy(), tgt_hf, ctrl.rest_len[bn_hf], 0.3, eps=2.4)
            ctrl.aim_bone_world(bn_hf, tgt_hf)
            bpy.context.view_layer.update()

        for side, s_tag in (("r", "R"), ("l", "L")):
            dq_ft = ret.sample_world_delta(f"STAG_-{s_tag}-Foot", u)
            base_dirs = {}
            for bn in (f"hind_thigh_{side}", f"hind_shin_{side}", f"hind_cannon_{side}"):
                rest_d = (ctrl.rest_tail[bn] - ctrl.rest_head[bn]).normalized()
                base_dirs[bn] = ret.sample_seg_dir(bn, u, rest_d)
            for bn in (f"hind_pastern_{side}", f"hind_hoof_{side}"):
                rest_d = (ctrl.rest_tail[bn] - ctrl.rest_head[bn]).normalized()
                base_dirs[bn] = (dq_ft @ rest_d).normalized()

            def apply_hind(flex_deg: float, clamp_it: bool) -> float:
                q_th = Quaternion(body_right, math.radians(+0.80 * flex_deg))
                q_sh = Quaternion(body_right, math.radians(-1.05 * flex_deg))
                q_cn = Quaternion(body_right, math.radians(+0.55 * flex_deg))
                for bn, q_f, fz in (
                    (f"hind_thigh_{side}",  q_th, 70.0),
                    (f"hind_shin_{side}",   q_sh, 42.0),
                    (f"hind_cannon_{side}", q_cn, 21.0),
                ):
                    tgt_d = (q_f @ base_dirs[bn]).normalized()
                    if clamp_it:
                        tgt_d = _soft_clamp_dir_above_floor(arm.pose.bones[bn].head.copy(), tgt_d, ctrl.rest_len[bn], fz, eps=3.2)
                    ctrl.aim_bone_world(bn, tgt_d)
                    bpy.context.view_layer.update()
                for bn, fz in ((f"hind_pastern_{side}", 11.6), (f"hind_hoof_{side}", 0.3)):
                    tgt_d = base_dirs[bn]
                    if clamp_it:
                        tgt_d = _soft_clamp_dir_above_floor(arm.pose.bones[bn].head.copy(), tgt_d, ctrl.rest_len[bn], fz, eps=2.4)
                    ctrl.aim_bone_world(bn, tgt_d)
                    bpy.context.view_layer.update()
                return arm.pose.bones[f"hind_hoof_{side}"].tail.z

            flex_use = 0.0
            if do_hind_flex:
                z0 = apply_hind(0.0, clamp_it=False)
                if z0 < 0.65:
                    lo, hi = 0.0, 26.0
                    for _ in range(7):
                        mid = 0.5 * (lo + hi)
                        if apply_hind(mid, clamp_it=False) < 0.65:
                            lo = mid
                        else:
                            hi = mid
                    flex_use = hi
            apply_hind(flex_use, clamp_it=do_floor_clamp)

        return q_acc

    apply_hit_body_and_legs(pel_z_abs, do_floor_clamp=False, do_hind_flex=False)
    min_front_z = min(arm.pose.bones["front_hoof_l"].tail.z, arm.pose.bones["front_hoof_r"].tail.z)
    deficit = 0.55 - min_front_z
    soft_lift = 0.5 * (deficit + math.sqrt(deficit * deficit + 2.2 * 2.2)) - 0.35
    pel_z_abs += clamp(soft_lift, 0.0, 7.5)

    apply_hit_body_and_legs(pel_z_abs, do_floor_clamp=True, do_hind_flex=True)

    # Neck & Head whip with antler-safe relative yaw/roll caps (dramatic recoil, ZERO brazier-shoulder clip!)
    ch_pb = arm.pose.bones["chest"]
    ch_fwd = (ch_pb.tail - ch_pb.head)
    ch_fwd_xy = Vector((ch_fwd.x, ch_fwd.y, 0.0))
    ch_fwd_xy = ch_fwd_xy.normalized() if ch_fwd_xy.length > 1e-4 else Vector((0.0, -1.0, 0.0))
    chest_yaw_deg = math.degrees(math.atan2(ch_fwd_xy.x, -ch_fwd_xy.y))
    ch_right_xy = Vector((-ch_fwd_xy.y, ch_fwd_xy.x, 0.0))

    for bn, lat_scale in (("neck_01", 0.55), ("neck_02", 0.55)):
        rest_d = (ctrl.rest_tail[bn] - ctrl.rest_head[bn]).normalized()
        tgt_d = ret.sample_seg_dir(bn, u, rest_d)
        lat_comp = tgt_d.x * ch_right_xy.x + tgt_d.y * ch_right_xy.y
        tgt_d = Vector((
            tgt_d.x - (1.0 - lat_scale) * lat_comp * ch_right_xy.x,
            tgt_d.y - (1.0 - lat_scale) * lat_comp * ch_right_xy.y,
            tgt_d.z,
        )).normalized()
        ctrl.aim_bone_world(bn, tgt_d)
        bpy.context.view_layer.update()

    dq_hd = ret.sample_world_delta("STAG_-Head", u)
    e_hd = dq_hd.to_euler("XYZ")
    hd_pitch = clamp(math.degrees(e_hd.x) * 0.80, -20.0, +24.0)
    hd_roll_r = _soft_cap_signed(-math.degrees(e_hd.y) * 0.62, 12.0, 18.5)
    rel_yaw = _soft_cap_signed(_wrap_deg(math.degrees(e_hd.z) - chest_yaw_deg), 12.0, 22.0)
    _set_bone_world_delta_exact(ctrl, "head", world_euler_to_quat(hd_pitch, chest_yaw_deg + rel_yaw, hd_roll_r))
    bpy.context.view_layer.update()

    # Exact C1 Idle[0] entry & recovery
    if u < 0.09:
        blend_toward_snapshot(arm, idle0_snap, 1.0 - smootherstep(u / 0.09))
    elif u > 0.85:
        blend_toward_snapshot(arm, idle0_snap, smootherstep((u - 0.85) / 0.15))
    bpy.context.view_layer.update()


def eval_stun_pose_r18(ctrl: StagRigController, u: float):
    """R18 Heavy Dizzy Boss Stag Stun (2.40s / 144f @ 60fps, seamless C2 loop):
       Replaces frozen 4-stick-leg wobble with deep exhausted sag (-15..-21 cm), visibly buckled knees,
       two organic forehoof micro-stagger balance-catch steps (FL @ 0.16..0.38, FR @ 0.66..0.88),
       low-hanging figure-8 dizzy antler sway & brief groggy head-shake shudder!
    """
    w1 = math.sin(u * 2.0 * math.pi)
    c1 = math.cos(u * 2.0 * math.pi)
    w2 = math.sin(u * 4.0 * math.pi - 0.35)

    # Head/antlers lag 0.14 cycle behind torso sway + brief dazed head-shake tremor at u=0.43..0.60!
    wh = math.sin((u - 0.14) * 2.0 * math.pi)
    ch = math.cos((u - 0.14) * 2.0 * math.pi)
    shudder_env = smootherstep((u - 0.42) / 0.06) * (1.0 - smootherstep((u - 0.56) / 0.06))
    shudder = shudder_env * math.sin((u - 0.42) / 0.18 * 4.0 * math.pi)

    # Natural heavy exhausted sag (-7.5..-10.2 cm) with weighty lateral stagger sway (zero leg-cross, zero hoof sink!)
    pel_x = 5.8 * w1
    pel_y = 2.8 + 2.2 * w2
    pel_z = -7.5 - 2.4 * (w1 * w1) + 1.2 * w2

    ctrl.set_pelvis_world_offset(Vector((pel_x, pel_y, pel_z)))
    ctrl.set_bone_world_delta("pelvis",   pitch_down_deg=2.2 + 1.2 * w2, yaw_left_deg=3.8 * w1, roll_right_deg=4.6 * w1)
    ctrl.set_bone_world_delta("spine_01", pitch_down_deg=0.9 + 0.5 * w2, yaw_left_deg=2.2 * w1, roll_right_deg=1.3 * w1)
    ctrl.set_bone_world_delta("spine_02", pitch_down_deg=1.0 + 0.5 * w2, yaw_left_deg=2.4 * w1, roll_right_deg=1.3 * w1)
    ctrl.set_bone_world_delta("spine_03", pitch_down_deg=0.9,            yaw_left_deg=2.6 * w1)
    ctrl.set_bone_world_delta("chest",    pitch_down_deg=1.6 + 1.0 * w2, yaw_left_deg=3.2 * w1, roll_right_deg=2.2 * w1)

    # Heavy low-drooping head & flaming braziers tracing dizzy figure-8 + groggy head shake!
    ctrl.set_bone_world_delta("neck_01", pitch_down_deg=13.5 + 3.6 * ch, yaw_left_deg=6.5 * wh + 4.5 * shudder, roll_right_deg=4.0 * wh + 2.8 * shudder)
    ctrl.set_bone_world_delta("neck_02", pitch_down_deg=11.5 + 3.2 * ch, yaw_left_deg=6.0 * wh + 5.5 * shudder, roll_right_deg=3.8 * wh + 3.8 * shudder)
    ctrl.set_bone_world_delta("head",    pitch_down_deg=6.5 + 2.8 * ch,  yaw_left_deg=5.5 * wh + 7.5 * shudder, roll_right_deg=4.2 * wh + 5.2 * shudder)

    # Biomechanically accurate unweighted forehoof balance-catch steps:
    # When weight leans LEFT (w1 > 0, u=0.16..0.38), UNWEIGHTED FR lifts & scuffs wider right (-X)!
    # When weight leans RIGHT (w1 < 0, u=0.66..0.88), UNWEIGHTED FL lifts & scuffs wider left (+X)!
    def catch_step(t0: float, dur: float) -> tuple[float, float, float]:
        if t0 < u < t0 + dur:
            s = (u - t0) / dur
            lift = 10.5 * (math.sin(s * math.pi) ** 1.35)
            out_w = math.sin(s * math.pi)
            hb = 0.34 * math.sin(s * math.pi)
            return lift, out_w, hb
        return 0.0, 0.0, 0.0

    fr_lift, fr_out, fr_hb = catch_step(0.16, 0.22)
    fl_lift, fl_out, fl_hb = catch_step(0.66, 0.22)

    ctrl.set_bone_world_delta("front_scapula_l", pitch_down_deg=2.0 + 5.0 * fl_out - 2.4 * w1)
    ctrl.set_bone_world_delta("front_scapula_r", pitch_down_deg=2.0 + 5.0 * fr_out + 2.4 * w1)

    bpy.context.view_layer.update()
    # Wide braced stance (FL >= +X+5.5, FR <= -X-5.5 -> ZERO crossing, ZERO underground sink!)
    fl_tgt = Vector((ctrl.hoof_rest["FL"].x + 5.5 + 4.5 * fl_out, ctrl.hoof_rest["FL"].y - 3.5 - 5.5 * fl_out, 1.4 + fl_lift))
    fr_tgt = Vector((ctrl.hoof_rest["FR"].x - 5.5 - 4.5 * fr_out, ctrl.hoof_rest["FR"].y - 3.5 - 5.5 * fr_out, 1.4 + fr_lift))
    hl_tgt = Vector((ctrl.hoof_rest["HL"].x + 4.5, ctrl.hoof_rest["HL"].y + 3.5, 3.6))
    hr_tgt = Vector((ctrl.hoof_rest["HR"].x - 4.5, ctrl.hoof_rest["HR"].y + 3.5, 3.6))

    ctrl.solve_front_leg_ik("l", fl_tgt, hoof_pitch_bias=fl_hb, tuck_boost=2.0)
    ctrl.solve_front_leg_ik("r", fr_tgt, hoof_pitch_bias=fr_hb, tuck_boost=2.0)
    ctrl.solve_hind_leg_ik("l",  hl_tgt, stifle_boost=-6.0)
    ctrl.solve_hind_leg_ik("r",  hr_tgt, stifle_boost=-6.0)
    bpy.context.view_layer.update()


def blend_toward_snapshot(arm_obj: bpy.types.Object, target_snap: dict, weight: float) -> None:
    """Smoothly blend all primary (non-drapery) pose bones toward a canonical pose snapshot."""
    w = clamp(weight, 0.0, 1.0)
    if w <= 1e-4:
        return
    for bname, (t_loc, t_q) in target_snap.items():
        if bname.startswith(("ribbon_", "tail_", "chest_medallion_", "vine_")):
            continue
        pb = arm_obj.pose.bones[bname]
        if bname == "pelvis":
            pb.location = pb.location.lerp(t_loc, w)
        pb.rotation_quaternion = pb.rotation_quaternion.slerp(t_q, w)


def eval_charge_loop_pose(ctrl: StagRigController, u: float):
    """Full-throttle antler-lowered rotary gallop sprint (0.567s / 34f, seamless loop, 860 cm/s ref):
       - True quadruped high-speed rotary gallop (LH 0.00 -> RH 0.11 -> extended flight -> LF 0.48 -> RF 0.59 -> gathered flight)
       - Active lumbar spine coil/uncoil driving massive hindquarter propulsion & shoulder protraction/retraction
       - Anatomical 3-segment leg kinematics: rock-solid straight front cannon column on stance, crisp airborne carpus fold on swing,
         clean open Z-hock gathering under belly -> full straight rear thrust (zero over-curl or belly pinch!)
       - Head & twin flaming antlers locked low & forward like twin siege battering rams!
    """
    duty = 0.31
    stride_f = 62.0   # 124 cm front ground sweep @ 0.175s stance -> ~710-860 cm/s with spine surge!
    stride_h = 56.0   # 112 cm hind ground sweep (clean athletic reach, zero over-curling under belly!)

    def sprint_front_hoof(base: Vector, phase_off: float, max_lift: float, y_bias: float) -> tuple[Vector, float, float]:
        p = (u + phase_off) % 1.0
        if p < duty:
            s = p / duty
            y_off = lerp(-stride_f, +stride_f, s) + y_bias
            z = 0.0
            hoof_bias = lerp(-0.14, +0.28, s * s)
        else:
            s = (p - duty) / (1.0 - duty)
            y_prog = smootherstep(s ** 0.88)
            y_off = lerp(+stride_f, -stride_f, y_prog) + y_bias
            z = max_lift * (math.sin((s ** 0.78) * math.pi) ** 1.05)
            hoof_bias = lerp(+0.46, -0.20, smoothstep((s - 0.45) / 0.45)) if s > 0.45 else (+0.46 * math.sin((s / 0.45) * 0.5 * math.pi))
        x_tuck = (3.5 if base.x > 0 else -3.5) * (0.4 if p < duty else -0.3)
        return Vector((base.x + x_tuck, base.y + y_off, z)), y_off, hoof_bias

    def sprint_hind_hoof(base: Vector, phase_off: float, max_lift: float, y_bias: float) -> tuple[Vector, float, float]:
        p = (u + phase_off) % 1.0
        if p < duty:
            s = p / duty
            y_off = lerp(-stride_h, +stride_h, s) + y_bias
            z = 0.0
            hoof_bias = lerp(-0.10, +0.30, s ** 1.4)
        else:
            s = (p - duty) / (1.0 - duty)
            y_prog = smootherstep(s ** 0.92)
            y_off = lerp(+stride_h, -stride_h, y_prog) + y_bias
            # Clean athletic 31 cm hoof clearance — keeps Z-hock crisp & elongated without bunching into belly!
            z = max_lift * (math.sin((s ** 0.86) * math.pi) ** 1.08)
            hoof_bias = lerp(+0.30, -0.12, smoothstep((s - 0.50) / 0.42)) if s > 0.50 else +0.30
        x_splay = (4.0 if base.x > 0 else -4.0) * (0.5 if p < duty else 0.85)
        return Vector((base.x + x_splay, base.y + y_off, z)), y_off, hoof_bias

    ext_phase  = math.cos((u - 0.36) * 2.0 * math.pi)
    spine_coil = -ext_phase
    vert_wave  = math.sin((u - 0.24) * 2.0 * math.pi)
    pitch_wave = math.sin((u - 0.14) * 2.0 * math.pi)

    pelvis_x = 2.6 * math.sin(u * 2.0 * math.pi + 0.3)
    pelvis_y = -8.5 * ext_phase - 3.0
    pelvis_z = -18.5 + 8.0 * vert_wave
    pelvis_pitch = 6.0 * pitch_wave

    ctrl.set_pelvis_world_offset(Vector((pelvis_x, pelvis_y, pelvis_z)))
    ctrl.set_bone_world_delta(
        "pelvis",
        pitch_down_deg=pelvis_pitch,
        yaw_left_deg=3.2 * math.sin(u * 2.0 * math.pi),
        roll_right_deg=3.5 * math.cos(u * 2.0 * math.pi),
    )

    ctrl.set_bone_world_delta("spine_01", pitch_down_deg=4.2 * spine_coil, yaw_left_deg=1.4 * math.sin(u * 2.0 * math.pi))
    ctrl.set_bone_world_delta("spine_02", pitch_down_deg=4.8 * spine_coil, yaw_left_deg=-1.6 * math.sin(u * 2.0 * math.pi + 0.3))
    ctrl.set_bone_world_delta("spine_03", pitch_down_deg=3.8 * spine_coil, yaw_left_deg=-2.2 * math.sin(u * 2.0 * math.pi + 0.4))
    ctrl.set_bone_world_delta(
        "chest",
        pitch_down_deg=7.2 - 0.52 * pelvis_pitch - 2.6 * spine_coil,
        yaw_left_deg=-3.0 * math.sin(u * 2.0 * math.pi + 0.5),
        roll_right_deg=-2.0 * math.cos(u * 2.0 * math.pi),
    )

    # Antlers & skull spearing aggressively low & dead-level forward like twin flaming siege lances!
    head_bob = math.sin((u - 0.32) * 2.0 * math.pi)
    ctrl.set_bone_world_delta("neck_01", pitch_down_deg=17.5 - 2.4 * ext_phase, yaw_left_deg=1.4 * math.sin(u * 2.0 * math.pi))
    ctrl.set_bone_world_delta("neck_02", pitch_down_deg=14.0 - 2.0 * ext_phase)
    ctrl.set_bone_world_delta(
        "head",
        pitch_down_deg=10.5 + 2.6 * head_bob,
        roll_right_deg=-1.6 * math.cos(u * 2.0 * math.pi),
    )

    fl_pos, fl_y, fl_hb = sprint_front_hoof(ctrl.hoof_rest["FL"], 0.48, 46.0, +1.0)
    fr_pos, fr_y, fr_hb = sprint_front_hoof(ctrl.hoof_rest["FR"], 0.59, 46.0, +1.0)
    hl_pos, hl_y, hl_hb = sprint_hind_hoof(ctrl.hoof_rest["HL"],  0.00, 31.0, -10.0)
    hr_pos, hr_y, hr_hb = sprint_hind_hoof(ctrl.hoof_rest["HR"],  0.11, 31.0, -10.0)

    ctrl.set_bone_world_delta("front_scapula_l", pitch_down_deg=clamp(fl_y / stride_f, -1.0, 1.0) * 19.0)
    ctrl.set_bone_world_delta("front_scapula_r", pitch_down_deg=clamp(fr_y / stride_f, -1.0, 1.0) * 19.0)

    bpy.context.view_layer.update()
    ctrl.solve_hind_leg_ik("l",  hl_pos, stifle_boost=2.5, hoof_pitch_bias=hl_hb)
    ctrl.solve_hind_leg_ik("r",  hr_pos, stifle_boost=2.5, hoof_pitch_bias=hr_hb)
    ctrl.solve_front_leg_ik("l", fl_pos, hoof_pitch_bias=fl_hb, tuck_boost=6.0)
    ctrl.solve_front_leg_ik("r", fr_pos, hoof_pitch_bias=fr_hb, tuck_boost=6.0)


def _charge_loop_targets_u0(ctrl: StagRigController) -> dict:
    """Exact hoof positions & torso parameters at ChargeLoop u=0.0 so ChargeStart/ChargeImpact blend via IK (ZERO hoof sink!)."""
    # At ChargeLoop u=0.0:
    # LH p=0.00 (stance front plant y_off=-66, z=0), RH p=0.11 (stance y_off=-26, z=0),
    # LF p=0.48 (swing s=0.246, high fold), RF p=0.59 (swing s=0.406, high fold)!
    duty = 0.31
    stride_f, stride_h = 62.0, 56.0
    def f_hoof(base, ph):
        p = ph % 1.0
        s = (p - duty) / (1.0 - duty)
        y_off = lerp(+stride_f, -stride_f, smootherstep(s ** 0.88)) + 1.0
        z = 46.0 * (math.sin((s ** 0.78) * math.pi) ** 1.05)
        x_tuck = (3.5 if base.x > 0 else -3.5) * -0.3
        return Vector((base.x + x_tuck, base.y + y_off, z)), y_off
    def h_hoof(base, ph):
        p = ph % 1.0
        s = p / duty
        y_off = lerp(-stride_h, +stride_h, s) - 10.0
        x_splay = (4.0 if base.x > 0 else -4.0) * 0.5
        return Vector((base.x + x_splay, base.y + y_off, 0.0)), y_off

    fl_p, fl_y = f_hoof(ctrl.hoof_rest["FL"], 0.48)
    fr_p, fr_y = f_hoof(ctrl.hoof_rest["FR"], 0.59)
    hl_p, _    = h_hoof(ctrl.hoof_rest["HL"], 0.00)
    hr_p, _    = h_hoof(ctrl.hoof_rest["HR"], 0.11)
    ext0  = math.cos(-0.36 * 2.0 * math.pi)
    vert0 = math.sin(-0.24 * 2.0 * math.pi)
    pit0  = math.sin(-0.14 * 2.0 * math.pi)
    return {
        "FL": fl_p, "FR": fr_p, "HL": hl_p, "HR": hr_p,
        "fl_y": fl_y, "fr_y": fr_y,
        "pelvis_off": Vector((2.6 * math.sin(0.3), -8.5 * ext0 - 3.0, -18.5 + 8.0 * vert0)),
        "pelvis_pitch": 6.0 * pit0,
        "pelvis_roll": 3.5,
        "coil": -ext0,
        "ext": ext0,
        "head_bob": math.sin(-0.32 * 2.0 * math.pi),
    }


def eval_charge_start_pose(ctrl: StagRigController, u: float, idle0_snap: dict, loop0_snap: dict):
    """Intimidating Antler Charge Telegraph & Explosive Launch (1.00s / 60f, Idle[0] -> ChargeLoop[0]):
       0.00..0.38: Aggressive high-visibility right-forehoof earth-paw scrape + menacing head snort dip
       0.38..0.72: Deep coiled hindquarter crouch (-22 cm) & antlers lowered into battering-ram lock
       0.72..1.00: Explosive IK-driven launch directly onto ChargeLoop[0] hoof/torso targets (ZERO ground sink!)
    """
    L0 = _charge_loop_targets_u0(ctrl)

    paw_env  = smoothstep((u - 0.04) / 0.08) * (1.0 - smoothstep((u - 0.34) / 0.08))
    coil_in  = smootherstep((u - 0.30) / 0.26)
    launch   = smootherstep((u - 0.70) / 0.28)
    coil_env = coil_in * (1.0 - launch)

    # Pelvis: cleanly interpolated into exact L0["pelvis_off"] at launch=1.0 (never double-subtracting Z!)
    pelvis_coil = Vector((4.5 * paw_env, 4.0 * paw_env + 14.0 * coil_env, -9.0 * paw_env - 21.5 * coil_env))
    pelvis_off  = pelvis_coil.lerp(L0["pelvis_off"], launch)
    pelvis_pitch = lerp(-2.5 * paw_env - 5.0 * coil_env, L0["pelvis_pitch"], launch)
    pelvis_yaw   = lerp(3.0 * paw_env, 0.0, launch)
    pelvis_roll  = lerp(-3.5 * paw_env, L0["pelvis_roll"], launch)

    ctrl.set_pelvis_world_offset(pelvis_off)
    ctrl.set_bone_world_delta("pelvis", pitch_down_deg=pelvis_pitch, yaw_left_deg=pelvis_yaw, roll_right_deg=pelvis_roll)

    spine_coil_v = lerp(0.85 * coil_env, L0["coil"], launch)
    ctrl.set_bone_world_delta("spine_01", pitch_down_deg=4.2 * spine_coil_v)
    ctrl.set_bone_world_delta("spine_02", pitch_down_deg=4.8 * spine_coil_v)
    ctrl.set_bone_world_delta("spine_03", pitch_down_deg=3.8 * spine_coil_v)
    chest_coil_p = 3.0 * paw_env + 8.0 * coil_env
    chest_l0_p   = 7.2 - 0.52 * L0["pelvis_pitch"] - 2.6 * L0["coil"]
    ctrl.set_bone_world_delta(
        "chest",
        pitch_down_deg=lerp(chest_coil_p, chest_l0_p, launch),
        yaw_left_deg=lerp(-4.0 * paw_env, -3.0 * math.sin(0.5), launch),
        roll_right_deg=lerp(0.0, -2.0, launch),
    )

    snort_yaw = -9.5 * math.sin(clamp((u - 0.06) / 0.32, 0.0, 1.0) * 2.0 * math.pi) * paw_env
    ram_lock = smootherstep((u - 0.24) / 0.30)
    n1_p = lerp(7.0 * paw_env + 16.5 * ram_lock, 17.5 - 2.4 * L0["ext"], launch)
    n2_p = lerp(5.5 * paw_env + 13.5 * ram_lock, 14.0 - 2.0 * L0["ext"], launch)
    hd_p = lerp(4.0 * paw_env + 10.5 * ram_lock, 10.5 + 2.6 * L0["head_bob"], launch)
    ctrl.set_bone_world_delta("neck_01", pitch_down_deg=n1_p, yaw_left_deg=0.45 * snort_yaw * (1.0 - launch))
    ctrl.set_bone_world_delta("neck_02", pitch_down_deg=n2_p, yaw_left_deg=0.40 * snort_yaw * (1.0 - launch))
    ctrl.set_bone_world_delta("head",    pitch_down_deg=hd_p, yaw_left_deg=0.35 * snort_yaw * (1.0 - launch), roll_right_deg=lerp(3.5 * paw_env, -1.6, launch))

    # Hoof IK targets: FR performs a crisp aggressive earth-paw scrape, then ALL 4 hooves launch cleanly into L0!
    fl_base = Vector((ctrl.hoof_rest["FL"].x + 4.0 * coil_env, ctrl.hoof_rest["FL"].y - 10.0 * coil_env, 0.0))
    fr_base = Vector((ctrl.hoof_rest["FR"].x - 4.0 * coil_env, ctrl.hoof_rest["FR"].y - 10.0 * coil_env, 0.0))
    fr_hb = 0.0
    if 0.06 <= u <= 0.40:
        sp = (u - 0.06) / 0.34
        if sp < 0.48:
            k = sp / 0.48
            fr_base.y = ctrl.hoof_rest["FR"].y - 30.0 * smoothstep(k)
            fr_base.z = 36.0 * math.sin(k * math.pi)
            fr_hb = 0.50 * math.sin(k * math.pi)
        elif sp < 0.80:
            k = (sp - 0.48) / 0.32
            fr_base.y = lerp(ctrl.hoof_rest["FR"].y - 30.0, ctrl.hoof_rest["FR"].y + 18.0, smootherstep(k))
            fr_base.z = 0.0
            fr_hb = 0.24 * k
        else:
            k = (sp - 0.80) / 0.20
            fr_base.y = lerp(ctrl.hoof_rest["FR"].y + 18.0, ctrl.hoof_rest["FR"].y - 10.0, smoothstep(k))
            fr_base.z = 10.0 * math.sin(k * math.pi)
            fr_hb = 0.20 * math.sin(k * math.pi)

    hl_base = Vector((ctrl.hoof_rest["HL"].x + 3.5 * coil_env, ctrl.hoof_rest["HL"].y - 14.0 * coil_env, 0.0))
    hr_base = Vector((ctrl.hoof_rest["HR"].x - 3.5 * coil_env, ctrl.hoof_rest["HR"].y - 14.0 * coil_env, 0.0))

    # During launch (u > 0.70), IK targets smoothly carry front legs up into L0 airborne fold & hind legs into L0 plant!
    fl_t = fl_base.lerp(L0["FL"], launch)
    fr_t = fr_base.lerp(L0["FR"], launch)
    hl_t = hl_base.lerp(L0["HL"], launch)
    hr_t = hr_base.lerp(L0["HR"], launch)
    # Give HL a crisp tiny 14 cm gathering step lift mid-launch so it repositions forward onto L0["HL"] without dragging!
    if 0.70 < u < 0.96:
        hl_t.z = 14.0 * math.sin(((u - 0.70) / 0.26) * math.pi)

    scap_l = lerp(-8.0 * coil_env, clamp(L0["fl_y"] / 62.0, -1.0, 1.0) * 19.0, launch)
    scap_r = lerp(clamp((fr_base.y - ctrl.hoof_rest["FR"].y) / 30.0, -1.0, 1.0) * 14.0, clamp(L0["fr_y"] / 62.0, -1.0, 1.0) * 19.0, launch)
    ctrl.set_bone_world_delta("front_scapula_l", pitch_down_deg=scap_l)
    ctrl.set_bone_world_delta("front_scapula_r", pitch_down_deg=scap_r)

    bpy.context.view_layer.update()
    ctrl.solve_hind_leg_ik("l", hl_t, stifle_boost=3.0)
    ctrl.solve_hind_leg_ik("r", hr_t, stifle_boost=3.0)
    ctrl.solve_front_leg_ik("l", fl_t, hoof_pitch_bias=0.35 * launch, tuck_boost=5.0)
    ctrl.solve_front_leg_ik("r", fr_t, hoof_pitch_bias=lerp(fr_hb, 0.35, launch), tuck_boost=5.0)

    # Micro 3-frame lock at ends (already < 1 mm delta thanks to analytical IK target alignment!)
    if u < 0.05:
        blend_toward_snapshot(ctrl.arm, idle0_snap, 1.0 - smootherstep(u / 0.05))
    elif u > 0.94:
        blend_toward_snapshot(ctrl.arm, loop0_snap, smootherstep((u - 0.94) / 0.06))


def _whip_envelope(u: float, t0: float, t_peak: float, t_hold: float, t_end: float) -> float:
    """Non-linear AAA combat impact whip curve:
       - Violent fast-out burst (t0..t_peak)
       - Weighty inertial overshoot & apex hang (t_peak..t_hold)
       - Heavy damped release (t_hold..t_end)
    """
    if u <= t0 or u >= t_end:
        return 0.0
    if u < t_peak:
        s = (u - t0) / max(t_peak - t0, 1e-4)
        return 1.0 - (1.0 - s) ** 2.85
    if u < t_hold:
        s = (u - t_peak) / max(t_hold - t_peak, 1e-4)
        return 1.0 + 0.11 * math.sin(s * math.pi)
    s = (u - t_hold) / max(t_end - t_hold, 1e-4)
    return (1.0 - smootherstep(s)) ** 1.18


def eval_charge_impact_pose(ctrl: StagRigController, u: float, loop0_snap: dict, idle0_snap: dict):
    """Explosive Antler Gore-Toss & Braking Skid (1.15s / 69f, ChargeLoop[0] -> Idle[0]):
       0.00..0.22: High-speed front-hoof braking dive & deep low-right under-hook coil (loads massive neck/back tension!)
       0.22..0.42: Proximal-to-distal kinetic-chain EXPLOSIVE HEAD-TOSS UPPERCUT (82 deg vertical whip + 54 deg diagonal gore rip
                   in 0.15s, rearing forequarters skyward with ZERO neck over-twist or skin crease!)
       0.42..0.56: Apex heavy hang -> thunderous 1-2 forehoof slam back onto stone with heavy landing compression!
       0.56..0.82: Heavy inertial antler counter-swing follow-through & crisp stabilizing hoof step
       0.82..1.00: Dignified Lord reset into exact Idle[0]!
    """
    L0 = _charge_loop_targets_u0(ctrl)
    entry_blend = 1.0 - smootherstep(u / 0.11)  # 1 at u=0 (ChargeLoop[0]) -> 0 at u=0.11 (braking dive!)

    # 1) Braking crouch & deep right under-hook wind-up (sharp anticipation hold at u=0.17..0.22, snaps off by u=0.28!)
    wind_up   = smoothstep((u - 0.02) / 0.15)
    wind_drop = 1.0 - smootherstep((u - 0.215) / 0.075)
    wind_k    = wind_up * wind_drop

    # 2) Staggered proximal-to-distal kinetic chain whip curves (each distal segment lags & cracks faster!)
    toss_p = _whip_envelope(u, 0.210, 0.320, 0.415, 0.64)  # Pelvis/hindquarters initiate upward-left heave!
    toss_s = _whip_envelope(u, 0.224, 0.335, 0.435, 0.67)  # Spine/chest whip upward & twist left!
    toss_n = _whip_envelope(u, 0.240, 0.352, 0.455, 0.71)  # Neck snaps skyward-left!
    toss_h = _whip_envelope(u, 0.254, 0.370, 0.480, 0.75)  # Skull & twin antlers CRACK LAST with heavy overshoot!

    # 3) Heavy thunderous forehoof landing impact compression (peaks right when FR/FL slam back at u=0.52!)
    land_thud = math.sin(clamp((u - 0.46) / 0.16, 0.0, 1.0) * math.pi) ** 1.35 if 0.46 < u < 0.62 else 0.0

    # 4) Heavy inertial antler counter-swing after apex (peaks u=0.66 as massive braziers swing back across right!)
    recoil_k = math.sin(clamp((u - 0.48) / 0.40, 0.0, 1.0) * math.pi) ** 1.4 if 0.48 < u < 0.88 else 0.0

    # Pelvis: smoothly enters from L0 -> deep braking drop (-24 cm) -> explosive forward-upward lunge -> landing thud!
    pelvis_imp = Vector((
        -5.0 * wind_k + 6.5 * toss_p - 3.0 * recoil_k,
        +9.0 * wind_k - 14.0 * toss_p + 5.0 * land_thud,
        -24.0 * wind_k - 5.5 * toss_p - 10.0 * land_thud - 3.0 * recoil_k,
    ))
    pelvis_off = pelvis_imp.lerp(L0["pelvis_off"], entry_blend)

    pelvis_pitch = lerp(+5.0 * wind_k - 4.2 * toss_p + 2.8 * land_thud, L0["pelvis_pitch"], entry_blend)
    pelvis_yaw   = lerp(-3.5 * wind_k + 4.5 * toss_p - 2.0 * recoil_k, 0.0, entry_blend)
    pelvis_roll  = lerp(+3.5 * wind_k - 2.8 * toss_p + 1.8 * recoil_k, L0["pelvis_roll"], entry_blend)

    ctrl.set_pelvis_world_offset(pelvis_off)
    ctrl.set_bone_world_delta("pelvis", pitch_down_deg=pelvis_pitch, yaw_left_deg=pelvis_yaw, roll_right_deg=pelvis_roll)

    # Spine & Chest: clean distributed coil & roaring skyward-left gore heave (ZERO neck/mane over-twist or skin crease!)
    ctrl.set_bone_world_delta(
        "spine_01",
        pitch_down_deg=lerp(+2.0 * wind_k - 1.6 * toss_s + 1.3 * land_thud, 4.2 * L0["coil"], entry_blend),
        yaw_left_deg=(-1.8 * wind_k + 2.0 * toss_s - 0.9 * recoil_k) * (1.0 - entry_blend),
        roll_right_deg=(+1.4 * wind_k - 1.1 * toss_s) * (1.0 - entry_blend),
    )
    ctrl.set_bone_world_delta(
        "spine_02",
        pitch_down_deg=lerp(+2.2 * wind_k - 1.8 * toss_s + 1.5 * land_thud, 4.8 * L0["coil"], entry_blend),
        yaw_left_deg=(-2.0 * wind_k + 2.2 * toss_s - 1.1 * recoil_k) * (1.0 - entry_blend),
        roll_right_deg=(+1.5 * wind_k - 1.2 * toss_s) * (1.0 - entry_blend),
    )
    ctrl.set_bone_world_delta(
        "spine_03",
        pitch_down_deg=lerp(+2.2 * wind_k - 1.8 * toss_s + 1.5 * land_thud, 3.8 * L0["coil"], entry_blend),
        yaw_left_deg=(-2.2 * wind_k + 2.4 * toss_s - 1.2 * recoil_k) * (1.0 - entry_blend),
        roll_right_deg=(+1.5 * wind_k - 1.3 * toss_s) * (1.0 - entry_blend),
    )
    chest_l0_p = 7.2 - 0.52 * L0["pelvis_pitch"] - 2.6 * L0["coil"]
    ctrl.set_bone_world_delta(
        "chest",
        pitch_down_deg=lerp(+6.5 * wind_k - 4.4 * toss_s + 3.4 * land_thud + 2.2 * recoil_k, chest_l0_p, entry_blend),
        yaw_left_deg=lerp(-3.5 * wind_k + 3.8 * toss_s - 2.4 * recoil_k, -3.0 * math.sin(0.5), entry_blend),
        roll_right_deg=lerp(+3.0 * wind_k - 2.8 * toss_s + 2.0 * recoil_k, -2.0, entry_blend),
    )

    # Neck & Skull/Antlers: CLEAN, FEROCIOUS, FULL-WEIGHT HEAD-TOSS UPPERCUT!
    # Sweeps from deep menacing under-hook (+55 deg down, -25 deg right, +18 deg right bank)
    # -> proud roaring skyward-left gore peak (-30 deg up, +31 deg left, -17 deg left bank)
    # = 85 deg vertical uppercut + 56 deg diagonal slash in 0.15s, keeping skull mask & twin braziers 100% readable!
    ctrl.set_bone_world_delta(
        "neck_01",
        pitch_down_deg=lerp(+14.0 * wind_k - 5.8 * toss_n + 4.0 * land_thud + 4.2 * recoil_k, 17.5 - 2.4 * L0["ext"], entry_blend),
        yaw_left_deg=(-4.5 * wind_k + 5.6 * toss_n - 4.0 * recoil_k) * (1.0 - entry_blend),
        roll_right_deg=(+2.8 * wind_k - 3.0 * toss_n + 2.4 * recoil_k) * (1.0 - entry_blend),
    )
    ctrl.set_bone_world_delta(
        "neck_02",
        pitch_down_deg=lerp(+13.0 * wind_k - 5.6 * toss_n + 3.6 * land_thud + 3.8 * recoil_k, 14.0 - 2.0 * L0["ext"], entry_blend),
        yaw_left_deg=(-4.5 * wind_k + 5.8 * toss_n - 4.0 * recoil_k) * (1.0 - entry_blend),
        roll_right_deg=(+2.8 * wind_k - 3.0 * toss_n + 2.4 * recoil_k) * (1.0 - entry_blend),
    )
    ctrl.set_bone_world_delta(
        "head",
        pitch_down_deg=lerp(+11.0 * wind_k - 5.8 * toss_h + 3.2 * land_thud + 4.8 * recoil_k, 10.5 + 2.6 * L0["head_bob"], entry_blend),
        yaw_left_deg=(-4.2 * wind_k + 6.4 * toss_h - 4.8 * recoil_k) * (1.0 - entry_blend),
        roll_right_deg=lerp(+2.6 * wind_k - 3.2 * toss_h + 2.8 * recoil_k, -1.6, entry_blend),
    )

    # Forelegs: smoothly touch down from L0 airborne fold -> hard braking skid (-30 cm forward) ->
    # explosive 1-2 upward rear-up (FL +34 cm, FR +16 cm) -> thunderous slam -> crisp stabilizing step!
    brake_y = -30.0 * smoothstep((u - 0.04) / 0.12) * (1.0 - smootherstep((u - 0.48) / 0.28))
    wide_x  = 9.0 * smoothstep((u - 0.04) / 0.14) * (1.0 - smootherstep((u - 0.52) / 0.30))

    fl_lift = 34.0 * (math.sin(clamp((u - 0.24) / 0.29, 0.0, 1.0) * math.pi) ** 1.15) if 0.24 < u < 0.53 else 0.0
    fr_lift = 16.0 * (math.sin(clamp((u - 0.28) / 0.20, 0.0, 1.0) * math.pi) ** 1.20) if 0.28 < u < 0.48 else 0.0
    if 0.60 < u < 0.82:
        fr_lift = max(fr_lift, 13.0 * math.sin(((u - 0.60) / 0.22) * math.pi))

    fl_y_rear = +14.0 * (fl_lift / 34.0)
    fr_y_rear = +6.0 * (fr_lift / 16.0)

    fl_imp = Vector((ctrl.hoof_rest["FL"].x + wide_x, ctrl.hoof_rest["FL"].y + brake_y + fl_y_rear, fl_lift))
    fr_imp = Vector((ctrl.hoof_rest["FR"].x - wide_x, ctrl.hoof_rest["FR"].y + brake_y + fr_y_rear, fr_lift))

    hind_tuck = -12.0 * (wind_k + 0.65 * toss_p)
    hl_imp = Vector((ctrl.hoof_rest["HL"].x + 5.0 * (wind_k + 0.5 * toss_p), ctrl.hoof_rest["HL"].y + hind_tuck, 0.0))
    hr_imp = Vector((ctrl.hoof_rest["HR"].x - 5.0 * (wind_k + 0.5 * toss_p), ctrl.hoof_rest["HR"].y + hind_tuck, 0.0))

    fl_t = fl_imp.lerp(L0["FL"], entry_blend)
    fr_t = fr_imp.lerp(L0["FR"], entry_blend)
    hl_t = hl_imp.lerp(L0["HL"], entry_blend)
    hr_t = hr_imp.lerp(L0["HR"], entry_blend)

    ctrl.set_bone_world_delta("front_scapula_l", pitch_down_deg=lerp(-10.0 * wind_k - 14.0 * toss_s + 5.0 * land_thud, clamp(L0["fl_y"] / 62.0, -1.0, 1.0) * 19.0, entry_blend))
    ctrl.set_bone_world_delta("front_scapula_r", pitch_down_deg=lerp(-10.0 * wind_k - 8.0 * toss_s + 5.0 * land_thud,  clamp(L0["fr_y"] / 62.0, -1.0, 1.0) * 19.0, entry_blend))

    bpy.context.view_layer.update()
    ctrl.solve_hind_leg_ik("l", hl_t, stifle_boost=3.0)
    ctrl.solve_hind_leg_ik("r", hr_t, stifle_boost=3.0)
    ctrl.solve_front_leg_ik("l", fl_t, hoof_pitch_bias=lerp(0.35 * (fl_lift / 34.0), 0.35, entry_blend), tuck_boost=6.0)
    ctrl.solve_front_leg_ik("r", fr_t, hoof_pitch_bias=lerp(0.25 * (fr_lift / 16.0), 0.35, entry_blend), tuck_boost=4.0)

    # Micro 3-frame lock at exact ends (already aligned via analytical IK targets -> ZERO hoof ground penetration!)
    if u < 0.04:
        blend_toward_snapshot(ctrl.arm, loop0_snap, 1.0 - smootherstep(u / 0.04))
    elif u > 0.88:
        blend_toward_snapshot(ctrl.arm, idle0_snap, smootherstep((u - 0.88) / 0.12))


def enforce_ground_clearance(ctrl: StagRigController, min_z_allowed: float = 1.5):
    """Ensure no major body/antler/brazier/hoof bone sinks underground on grounded poses (Knockdown/Down/Death)."""
    bpy.context.view_layer.update()
    check_bones = [
        "pelvis", "chest", "head", "snout", "brazier_l", "brazier_r",
        "front_hoof_l", "front_hoof_r", "hind_hoof_l", "hind_hoof_r",
        "front_forearm_l", "front_forearm_r", "hind_shin_l", "hind_shin_r",
    ]
    lowest = 1e9
    for bname in check_bones:
        pb = ctrl.arm.pose.bones[bname]
        lowest = min(lowest, pb.head.z, pb.tail.z)
    if lowest < min_z_allowed:
        lift = min_z_allowed - lowest
        pb_p = ctrl.arm.pose.bones["pelvis"]
        b_rot = ctrl.rest_rot["pelvis"]
        pb_p.location = pb_p.location + (b_rot.inverted() @ Vector((0.0, 0.0, lift)))
        bpy.context.view_layer.update()


def snapshot_current_pose(arm_obj: bpy.types.Object) -> dict:
    return {
        pb.name: (pb.location.copy(), pb.rotation_quaternion.copy())
        for pb in arm_obj.pose.bones
    }


def _align_hemisphere_all(key_poses: list[dict]) -> None:
    """Guarantee q[f].dot(q[f-1]) >= 0 on EVERY bone (eliminates UE5 360-deg double-cover interpolation flips!)."""
    if len(key_poses) < 2:
        return
    bnames = list(key_poses[0].keys())
    for bn in bnames:
        prev_q = key_poses[0][bn][1]
        for f in range(1, len(key_poses)):
            loc, q = key_poses[f][bn]
            if prev_q.dot(q) < 0.0:
                q = -q
                key_poses[f][bn] = (loc, q)
            prev_q = q


def _smooth_primary_poses(
    key_poses: list[dict],
    is_loop: bool,
    smooth_sigma: float = 0.0,
    depop_deg: float = 0.0,
) -> None:
    """Apply C2 Gaussian temporal smoothing & selective micro-spike de-popping to primary bones
    BEFORE 480Hz Verlet cloth simulation (preserves exact endpoint poses on non-loops & 0.00 cm loop seam!).
    """
    n = len(key_poses)
    if n < 5:
        return
    _align_hemisphere_all(key_poses)

    primary_bns = [
        bn for bn in key_poses[0].keys()
        if not bn.startswith(("ribbon_", "tail_", "chest_medallion_", "vine_"))
    ]

    # 1. Per-clip C2 Gaussian temporal filter (2 passes)
    if smooth_sigma > 0.05:
        rad = max(2, int(math.ceil(smooth_sigma * 2.5)))
        weights = [math.exp(-0.5 * (k / smooth_sigma) ** 2) for k in range(-rad, rad + 1)]
        w_sum = sum(weights)
        weights = [w / w_sum for w in weights]

        for _ in range(2):
            _align_hemisphere_all(key_poses)
            new_locs = [key_poses[f]["pelvis"][0].copy() for f in range(n)]
            new_quats = {bn: [key_poses[f][bn][1].copy() for f in range(n)] for bn in primary_bns}

            for f in range(n):
                if not is_loop and (f == 0 or f == n - 1):
                    continue
                # Gentle ramp near pinned endpoints on non-loops so frame 0 / N-1 remain exact!
                pin_blend = 1.0
                if not is_loop:
                    d_end = min(f, n - 1 - f)
                    pin_blend = smoothstep(d_end / 3.0)

                acc_loc = Vector((0.0, 0.0, 0.0))
                for ki, k in enumerate(range(-rad, rad + 1)):
                    fi = (f + k) % n if is_loop else clamp(f + k, 0, n - 1)
                    acc_loc += key_poses[fi]["pelvis"][0] * weights[ki]
                new_locs[f] = key_poses[f]["pelvis"][0].lerp(acc_loc, pin_blend)

                for bn in primary_bns:
                    q_ref = key_poses[f][bn][1]
                    aw = ax = ay = az = 0.0
                    for ki, k in enumerate(range(-rad, rad + 1)):
                        fi = (f + k) % n if is_loop else clamp(f + k, 0, n - 1)
                        qk = key_poses[fi][bn][1]
                        if q_ref.dot(qk) < 0.0:
                            qk = -qk
                        wk = weights[ki]
                        aw += qk.w * wk; ax += qk.x * wk; ay += qk.y * wk; az += qk.z * wk
                    q_sm = Quaternion((aw, ax, ay, az)).normalized()
                    new_quats[bn][f] = q_ref.slerp(q_sm, pin_blend).normalized()

            for f in range(n):
                for bn in primary_bns:
                    loc = new_locs[f] if bn == "pelvis" else key_poses[f][bn][0]
                    key_poses[f][bn] = (loc, new_quats[bn][f])

    # 2. Selective micro-spike de-popper (ONLY smooths isolated 1-2 frame pops > depop_deg, zero silhouette drift!)
    if depop_deg > 1.0:
        kern = [0.10, 0.22, 0.36, 0.22, 0.10]
        for _ in range(3):
            _align_hemisphere_all(key_poses)
            for bn in primary_bns:
                spike_frames = set()
                for f in range(n):
                    f_prev = (f - 1) % n if is_loop else max(f - 1, 0)
                    da = math.degrees(key_poses[f_prev][bn][1].rotation_difference(key_poses[f][bn][1]).angle)
                    if da > depop_deg:
                        for dk in (-2, -1, 0, 1, 2):
                            fi = (f + dk) % n if is_loop else clamp(f + dk, 1, n - 2)
                            spike_frames.add(fi)
                if not spike_frames:
                    continue
                qs_orig = [key_poses[f][bn][1].copy() for f in range(n)]
                for f in spike_frames:
                    if not is_loop and (f == 0 or f == n - 1):
                        continue
                    q_ref = qs_orig[f]
                    aw = ax = ay = az = 0.0
                    for ki, dk in enumerate((-2, -1, 0, 1, 2)):
                        fi = (f + dk) % n if is_loop else clamp(f + dk, 0, n - 1)
                        qk = qs_orig[fi]
                        if q_ref.dot(qk) < 0.0:
                            qk = -qk
                        wk = kern[ki]
                        aw += qk.w * wk; ax += qk.x * wk; ay += qk.y * wk; az += qk.z * wk
                    key_poses[f][bn] = (key_poses[f][bn][0], Quaternion((aw, ax, ay, az)).normalized())

    _align_hemisphere_all(key_poses)


def bake_and_export_clip(
    ctrl: StagRigController,
    clip_name: str,
    num_frames: int,
    is_loop: bool,
    wind_base: Vector,
    wind_gust: float,
    eval_fn,
    clamp_ground: bool = False,
    smooth_sigma: float = 0.0,
    depop_deg: float = 16.0,
) -> tuple[dict, list[dict]]:
    """Evaluate all frames, smooth/de-pop primary tracks, run 480Hz Verlet silk ribbon & drapery physics, bake Action, export 60fps FBX."""
    arm = ctrl.arm
    key_poses: list[dict] = []

    for f in range(num_frames):
        u = f / float(num_frames) if is_loop else f / float(max(num_frames - 1, 1))
        ctrl.reset_pose()
        eval_fn(u)
        if clamp_ground:
            enforce_ground_clearance(ctrl, min_z_allowed=3.0)
        else:
            bpy.context.view_layer.update()
        key_poses.append(snapshot_current_pose(arm))

    # C2 temporal smoothing, micro-spike de-popping & universal quaternion hemisphere alignment!
    _smooth_primary_poses(key_poses, is_loop=is_loop, smooth_sigma=smooth_sigma, depop_deg=depop_deg)

    # Run 480Hz Verlet silk ribbon, tail, chest medallion, and flank vine physics!
    simulate_chains_480hz(
        ctrl, num_frames, is_loop, wind_base, wind_gust, key_poses,
        spin_heavy=(clip_name == "A_AshenHornbearer_SpinHindKick"),
    )
    _align_hemisphere_all(key_poses)

    # Measure grounding & hoof air stats across all frames
    min_body_z = 1e9
    max_ribbon_min_z = 1e9
    hoof_min_zs = {"FL": [], "FR": [], "HL": [], "HR": []}

    # Write Action cleanly onto Armature
    if arm.animation_data is None:
        arm.animation_data_create()
    act = bpy.data.actions.new(name=clip_name)
    arm.animation_data.action = act

    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = 0
    scene.frame_end = num_frames - 1

    # Add 1 extra closing loop frame matching frame 0 for UE5 looping smoothness?
    # Standard UE5 convention: export frames [0 .. num_frames] where frame num_frames == frame 0 for loops!
    export_end = num_frames if is_loop else (num_frames - 1)
    scene.frame_end = export_end

    for f in range(export_end + 1):
        src_f = (f % num_frames) if is_loop else min(f, num_frames - 1)
        snap = key_poses[src_f]
        scene.frame_set(f)
        for bname, (loc, q) in snap.items():
            pb = arm.pose.bones[bname]
            pb.location = loc
            pb.rotation_quaternion = q
            if bname == "pelvis":
                pb.keyframe_insert(data_path="location", frame=f)
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f)

        if f < num_frames:
            bpy.context.view_layer.update()
            for hk, bn in (("FL", "front_hoof_l"), ("FR", "front_hoof_r"), ("HL", "hind_hoof_l"), ("HR", "hind_hoof_r")):
                hoof_min_zs[hk].append(arm.pose.bones[bn].tail.z)
            for bn in ("pelvis", "chest", "head", "brazier_l", "brazier_r"):
                min_body_z = min(min_body_z, arm.pose.bones[bn].head.z, arm.pose.bones[bn].tail.z)
            for pref, _, _ in RIBBON_CHAINS:
                pb_tip = arm.pose.bones[f"{pref}_05"]
                max_ribbon_min_z = min(max_ribbon_min_z, pb_tip.tail.z)

    # Export 60fps animation-only FBX (exact same axis/scale as SK_AshenHornbearer_LOD0.fbx!)
    out_fbx = ANIM_DIR / f"{clip_name}.fbx"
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

    # Remove action after export to keep blend light (we keep poses in memory for contact-sheet QA renders!)
    bpy.data.actions.remove(act)

    info = {
        "clip": clip_name,
        "frames": num_frames,
        "duration_s": round(num_frames / float(FPS), 3),
        "loop": is_loop,
        "fbx": str(out_fbx),
        "fbx_kb": round(out_fbx.stat().st_size / 1024.0, 1),
        "hoof_min_z_cm": {k: round(min(v), 2) for k, v in hoof_min_zs.items()},
        "body_min_z_cm": round(min_body_z, 2),
        "ribbon_min_z_cm": round(max_ribbon_min_z, 2),
    }
    print(f"[Anim] {clip_name:30s} {num_frames:3d}f ({info['duration_s']:.2f}s) loop={str(is_loop):5s} "
          f"hoofMinZ={info['hoof_min_z_cm']} ribMinZ={info['ribbon_min_z_cm']}cm -> {out_fbx.name}", flush=True)
    return info, key_poses


def render_anim_contact_sheets(arm_obj: bpy.types.Object, all_poses: dict[str, list[dict]]):
    """Render clean 4-keyframe composite strip PNGs for key state-machine clips via Cycles OptiX + numpy mosaic."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = True
    except Exception:
        scene.cycles.device = "CPU"

    scene.cycles.samples = 14
    scene.cycles.use_denoising = True
    tile_w, tile_h = 448, 448
    scene.render.resolution_x = tile_w
    scene.render.resolution_y = tile_h
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("AnimQAWorld")
    scene.world = world
    world.use_nodes = True
    wnt = world.node_tree
    wnt.nodes.clear()
    w_out = wnt.nodes.new("ShaderNodeOutputWorld")
    bg = wnt.nodes.new("ShaderNodeBackground")
    bg.inputs[0].default_value = (0.20, 0.21, 0.24, 1.0)
    bg.inputs[1].default_value = 1.15
    wnt.links.new(bg.outputs[0], w_out.inputs[0])

    def add_area(name, loc, target, energy, sz, color=(1, 1, 1)):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy; ld.size = sz; ld.color = color
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    center = Vector((0.0, -10.0, 125.0))
    add_area("Key",  (320, -340, 320), center, 4400.0, 220.0, (1.0, 0.96, 0.90))
    add_area("Fill", (-300, -240, 180), center, 1900.0, 260.0, (0.85, 0.92, 1.0))
    add_area("Rim",  (0,    340, 290), center, 2800.0, 180.0, (1.0, 0.92, 0.84))

    bpy.ops.mesh.primitive_plane_add(size=1400.0, location=(0.0, 0.0, 0.0))
    plane = bpy.context.active_object
    pmat = bpy.data.materials.new("AnimQAFloor")
    pmat.use_nodes = True
    pnt = pmat.node_tree
    pnt.nodes.clear()
    p_out = pnt.nodes.new("ShaderNodeOutputMaterial")
    p_bsdf = pnt.nodes.new("ShaderNodeBsdfPrincipled")
    p_bsdf.inputs[0].default_value = (0.20, 0.21, 0.23, 1.0)
    p_bsdf.inputs[2].default_value = 0.85
    pnt.links.new(p_bsdf.outputs[0], p_out.inputs[0])
    plane.data.materials.append(pmat)

    cam_data = bpy.data.cameras.new("AnimQACam")
    cam_data.clip_start = 1.0; cam_data.clip_end = 10000.0; cam_data.lens = 48
    cam = bpy.data.objects.new("AnimQACam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    # Camera 3/4 view showing body silhouette, all 4 hooves on Z=0, antlers & flowing red ribbons
    cam.location = Vector((360.0, -340.0, 185.0))
    cam.rotation_euler = (Vector((0.0, -10.0, 118.0)) - cam.location).to_track_quat("-Z", "Y").to_euler()

    tmp_tile = REVIEW_DIR / "_tmp_tile.png"

    def read_tile_rgba(path: Path) -> np.ndarray:
        img = bpy.data.images.load(str(path), check_existing=False)
        img.colorspace_settings.name = "Non-Color"  # Read raw sRGB encoded bytes cleanly without double-gamma
        arr = np.empty(tile_w * tile_h * 4, dtype=np.float32)
        img.pixels.foreach_get(arr)
        bpy.data.images.remove(img)
        return arr.reshape((tile_h, tile_w, 4))

    # Build 2 mega contact sheets (4 rows x 4 cols each) covering ALL 9 clips!
    sheets = [
        ("Sheet1_Locomotion_Hit_Stun.png", [
            ("A_AshenHornbearer_Idle",     [0.00, 0.25, 0.50, 0.75]),
            ("A_AshenHornbearer_Walk",     [0.00, 0.25, 0.50, 0.75]),
            ("A_AshenHornbearer_Run",      [0.00, 0.25, 0.50, 0.75]),
            ("A_AshenHornbearer_HitReact", [0.00, 0.16, 0.42, 0.85]),
        ]),
        ("Sheet2_Stun_Knockdown_GetUp_Death.png", [
            ("A_AshenHornbearer_Stun",      [0.00, 0.25, 0.50, 0.75]),
            ("A_AshenHornbearer_Knockdown", [0.10, 0.42, 0.68, 0.98]),
            ("A_AshenHornbearer_GetUp",     [0.05, 0.38, 0.68, 0.96]),
            ("A_AshenHornbearer_Death",     [0.14, 0.48, 0.76, 0.98]),
        ]),
    ]

    # Also render a dedicated close-up Sheet3 zooming directly onto Stun legs + Knockdown/Death ground-collapsed legs!
    closeup_views = [
        # (clip_name, fracs, cam_loc, cam_target)
        ("A_AshenHornbearer_Stun",      [0.00, 0.25, 0.50, 0.75], Vector((245.0, -230.0, 95.0)),  Vector((0.0, -20.0, 72.0))),
        ("A_AshenHornbearer_Death",     [0.45, 0.68, 0.85, 0.98], Vector((240.0, -180.0, 140.0)), Vector((25.0, 5.0, 38.0))),
        ("A_AshenHornbearer_Knockdown", [0.45, 0.68, 0.85, 0.98], Vector((240.0, -180.0, 140.0)), Vector((25.0, 5.0, 38.0))),
    ]

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")

    for sheet_name, rows in sheets:
        mosaic = np.zeros((tile_h * len(rows), tile_w * 4, 4), dtype=np.float32)
        mosaic[:, :, 3] = 1.0
        for ri, (cname, fracs) in enumerate(rows):
            poses = all_poses[cname]
            nf = len(poses)
            # In Blender image arrays row 0 is bottom -> place first row at top!
            y0 = (len(rows) - 1 - ri) * tile_h
            for ci, fr in enumerate(fracs):
                fi = min(max(int(round(fr * (nf - 1))), 0), nf - 1)
                for bname, (loc, q) in poses[fi].items():
                    pb = arm_obj.pose.bones[bname]
                    pb.location = loc
                    pb.rotation_quaternion = q
                bpy.context.view_layer.update()
                scene.render.filepath = str(tmp_tile)
                bpy.ops.render.render(write_still=True)
                tile = read_tile_rgba(tmp_tile)
                x0 = ci * tile_w
                mosaic[y0:y0 + tile_h, x0:x0 + tile_w] = tile

        out_path = REVIEW_DIR / sheet_name
        out_img = bpy.data.images.new(name=out_path.stem, width=tile_w * 4, height=tile_h * len(rows), alpha=True)
        out_img.colorspace_settings.name = "Non-Color"
        out_img.pixels.foreach_set(mosaic.ravel())
        out_img.filepath_raw = str(out_path)
        out_img.file_format = "PNG"
        out_img.save()
        bpy.data.images.remove(out_img)
        print(f"[Sheet] Saved -> {out_path}", flush=True)

    # Render dedicated Leg Anatomy Close-Up Sheet 3 (Stun forelegs + Death & Knockdown collapsed legs)
    mosaic3 = np.zeros((tile_h * len(closeup_views), tile_w * 4, 4), dtype=np.float32)
    mosaic3[:, :, 3] = 1.0
    for ri, (cname, fracs, cloc, ctgt) in enumerate(closeup_views):
        cam.location = cloc
        cam.rotation_euler = (ctgt - cloc).to_track_quat("-Z", "Y").to_euler()
        poses = all_poses[cname]
        nf = len(poses)
        y0 = (len(closeup_views) - 1 - ri) * tile_h
        for ci, fr in enumerate(fracs):
            fi = min(max(int(round(fr * (nf - 1))), 0), nf - 1)
            for bname, (loc, q) in poses[fi].items():
                pb = arm_obj.pose.bones[bname]
                pb.location = loc
                pb.rotation_quaternion = q
            bpy.context.view_layer.update()
            scene.render.filepath = str(tmp_tile)
            bpy.ops.render.render(write_still=True)
            tile = read_tile_rgba(tmp_tile)
            x0 = ci * tile_w
            mosaic3[y0:y0 + tile_h, x0:x0 + tile_w] = tile
    out3 = REVIEW_DIR / "Sheet3_Stun_Death_Legs_Closeup.png"
    img3 = bpy.data.images.new(name=out3.stem, width=tile_w * 4, height=tile_h * len(closeup_views), alpha=True)
    img3.colorspace_settings.name = "Non-Color"
    img3.pixels.foreach_set(mosaic3.ravel())
    img3.filepath_raw = str(out3)
    img3.file_format = "PNG"
    img3.save()
    bpy.data.images.remove(img3)
    print(f"[Sheet] Saved -> {out3}", flush=True)

    if tmp_tile.exists():
        tmp_tile.unlink()


def render_charge_audit_sheet(arm_obj: bpy.types.Object, all_poses: dict[str, list[dict]]):
    """Render an 18-frame (3 rows x 6 cols) high-clarity Cycles OptiX audit sheet for ChargeStart / ChargeLoop / ChargeImpact."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = True
    except Exception:
        scene.cycles.device = "CPU"

    scene.cycles.samples = 12
    scene.cycles.use_denoising = True
    scene.render.use_persistent_data = True
    tile_w, tile_h = 400, 360
    scene.render.resolution_x = tile_w
    scene.render.resolution_y = tile_h
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("ChargeQAWorld")
    scene.world = world
    world.use_nodes = True
    wnt = world.node_tree
    wnt.nodes.clear()
    w_out = wnt.nodes.new("ShaderNodeOutputWorld")
    bg = wnt.nodes.new("ShaderNodeBackground")
    bg.inputs[0].default_value = (0.18, 0.19, 0.22, 1.0)
    bg.inputs[1].default_value = 1.15
    wnt.links.new(bg.outputs[0], w_out.inputs[0])

    def add_area(name, loc, target, energy, sz, color=(1, 1, 1)):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy; ld.size = sz; ld.color = color
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    center = Vector((0.0, -25.0, 122.0))
    add_area("Key",  (360, -340, 320), center, 4800.0, 220.0, (1.0, 0.95, 0.88))
    add_area("Fill", (-320, -240, 180), center, 2000.0, 260.0, (0.85, 0.92, 1.0))
    add_area("Rim",  (0,    360, 290), center, 3000.0, 180.0, (1.0, 0.90, 0.80))

    bpy.ops.mesh.primitive_plane_add(size=1600.0, location=(0.0, 0.0, 0.0))
    plane = bpy.context.active_object
    pmat = bpy.data.materials.new("ChargeQAFloor")
    pmat.use_nodes = True
    pnt = pmat.node_tree
    pnt.nodes.clear()
    p_out = pnt.nodes.new("ShaderNodeOutputMaterial")
    p_bsdf = pnt.nodes.new("ShaderNodeBsdfPrincipled")
    p_bsdf.inputs[0].default_value = (0.18, 0.19, 0.21, 1.0)
    p_bsdf.inputs[2].default_value = 0.82
    pnt.links.new(p_bsdf.outputs[0], p_out.inputs[0])
    plane.data.materials.append(pmat)

    cam_data = bpy.data.cameras.new("ChargeQACam")
    cam_data.clip_start = 1.0; cam_data.clip_end = 10000.0; cam_data.lens = 42
    cam = bpy.data.objects.new("ChargeQACam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    tmp_tile = REVIEW_R3_DIR / "_tmp_charge_tile.png"

    def read_tile_rgba(path: Path) -> np.ndarray:
        img = bpy.data.images.load(str(path), check_existing=False)
        img.colorspace_settings.name = "Non-Color"
        arr = np.empty(tile_w * tile_h * 4, dtype=np.float32)
        img.pixels.foreach_get(arr)
        bpy.data.images.remove(img)
        return arr.reshape((tile_h, tile_w, 4))

    rows = [
        # Row 0: ChargeStart (paw -> deep coil -> launch) in 3/4 view
        ("A_AshenHornbearer_ChargeStart",  [0.14, 0.26, 0.48, 0.64, 0.80, 0.95], Vector((390.0, -340.0, 175.0)), Vector((0.0, -20.0, 118.0))),
        # Row 1: ChargeLoop (full rotary gallop cycle) in pure Side Profile to inspect ALL 4 leg joints & spine wave!
        ("A_AshenHornbearer_ChargeLoop",   [0.00, 0.17, 0.34, 0.50, 0.67, 0.84], Vector((510.0, -15.0, 140.0)),  Vector((0.0, -15.0, 115.0))),
        # Row 2: ChargeImpact (brake -> deep under-hook -> EXPLOSIVE HEAD-TOSS -> apex -> slam -> counter-swing) in 3/4 view!
        ("A_AshenHornbearer_ChargeImpact", [0.12, 0.20, 0.30, 0.39, 0.52, 0.68], Vector((430.0, -395.0, 195.0)), Vector((0.0, -25.0, 142.0))),
    ]

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")

    mosaic = np.zeros((tile_h * len(rows), tile_w * 6, 4), dtype=np.float32)
    mosaic[:, :, 3] = 1.0
    for ri, (cname, fracs, cloc, ctgt) in enumerate(rows):
        cam.location = cloc
        cam.rotation_euler = (ctgt - cloc).to_track_quat("-Z", "Y").to_euler()
        poses = all_poses[cname]
        nf = len(poses)
        y0 = (len(rows) - 1 - ri) * tile_h
        for ci, fr in enumerate(fracs):
            fi = min(max(int(round(fr * (nf - 1))), 0), nf - 1)
            for bname, (loc, q) in poses[fi].items():
                pb = arm_obj.pose.bones[bname]
                pb.location = loc
                pb.rotation_quaternion = q
            bpy.context.view_layer.update()
            scene.render.filepath = str(tmp_tile)
            bpy.ops.render.render(write_still=True)
            tile = read_tile_rgba(tmp_tile)
            x0 = ci * tile_w
            mosaic[y0:y0 + tile_h, x0:x0 + tile_w] = tile

    out_path = REVIEW_R3_DIR / "Sheet4_ChargeStart_Loop_Impact.png"
    out_img = bpy.data.images.new(name=out_path.stem, width=tile_w * 6, height=tile_h * len(rows), alpha=True)
    out_img.colorspace_settings.name = "Non-Color"
    out_img.pixels.foreach_set(mosaic.ravel())
    out_img.filepath_raw = str(out_path)
    out_img.file_format = "PNG"
    out_img.save()
    bpy.data.images.remove(out_img)
    print(f"[Sheet] Saved -> {out_path}", flush=True)

    if tmp_tile.exists():
        tmp_tile.unlink()


def apply_equine_solved_frame(ctrl: StagRigController, clip_name: str, npz_data: dict, u: float, num_frames: int, is_loop: bool) -> None:
    """Apply exact C2 equine-solved pelvis translation & bone quaternions from equine_solved_clips.npz."""
    if is_loop:
        fi = int(round(u * num_frames)) % num_frames
    else:
        fi = min(max(int(round(u * (num_frames - 1))), 0), num_frames - 1)
    prefix = f"{clip_name}__"
    loc_key = f"{prefix}pelvis__loc"
    if loc_key in npz_data:
        loc = npz_data[loc_key][fi]
        ctrl.arm.pose.bones["pelvis"].location = Vector((float(loc[0]), float(loc[1]), float(loc[2])))
    for key, arr in npz_data.items():
        if key.startswith(prefix) and key.endswith("__quat"):
            bname = key[len(prefix):-len("__quat")]
            pb = ctrl.arm.pose.bones.get(bname)
            if pb is not None:
                q = arr[fi]
                pb.rotation_quaternion = Quaternion((float(q[0]), float(q[1]), float(q[2]), float(q[3])))


def main():
    t0 = time.time()
    only_charge = ("--only-charge" in sys.argv)
    only_melee = ("--only-melee" in sys.argv)
    only_brazier = ("--only-brazier" in sys.argv)
    only_kick = ("--only-kick" in sys.argv)
    only_death = ("--only-death" in sys.argv)
    only_core = ("--only-core" in sys.argv)
    only_run = ("--only-run" in sys.argv)
    no_sheets = ("--no-sheets" in sys.argv)
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm_obj = bpy.data.objects["Armature"]
    ctrl = StagRigController(arm_obj)

    # Load C2 equine-solved tracks (Walk R60, ChargeLoop/Start/Impact, MeleeDoubleStomp, BrazierFireCast, SpinHindKick + canonical Idle[0])
    if not EQUINE_NPZ.exists():
        raise FileNotFoundError(f"Missing {EQUINE_NPZ}; run equine_quadruped_solver.py first!")
    _npz = np.load(str(EQUINE_NPZ))
    equine_data = {k: _npz[k] for k in _npz.files}
    print(f"[EquineR5] Loaded {len(equine_data)} C2 solved bone tracks from {EQUINE_NPZ}", flush=True)

    # Capture canonical equine-solved Idle[0], DownLoop[0], and ChargeLoop[0] snapshots for zero-pop state seams!
    ctrl.reset_pose()
    apply_equine_solved_frame(ctrl, "A_AshenHornbearer_Idle", equine_data, 0.0, 240, True)
    bpy.context.view_layer.update()
    idle0_snap = snapshot_current_pose(arm_obj)

    ctrl.reset_pose()
    eval_down_loop_pose(ctrl, 0.0)
    enforce_ground_clearance(ctrl, min_z_allowed=3.0)
    down0_snap = snapshot_current_pose(arm_obj)

    ctrl.reset_pose()
    apply_equine_solved_frame(ctrl, "A_AshenHornbearer_ChargeLoop", equine_data, 0.0, 34, True)
    bpy.context.view_layer.update()
    charge_loop0_snap = snapshot_current_pose(arm_obj)

    all_info = []
    all_poses: dict[str, list[dict]] = {}

    # R10 Heavy Weighted Ceremonial Banner Slipstream Winds (grounded, weighty trailing sway — zero upward flailing!)
    def charge_start_wind(u_val: float) -> Vector:
        k = smootherstep((u_val - 0.62) / 0.38)
        return Vector((lerp(60.0, 30.0, k), lerp(110.0, 1280.0, k), 0.0))

    def charge_impact_wind(u_val: float) -> Vector:
        k = smootherstep(u_val / 0.34)
        return Vector((lerp(30.0, 75.0, k), lerp(1280.0, 120.0, k), 0.0))

    # Spec tuple: (name, frames, is_loop, wind_base, wind_gust, eval_fn, clamp_ground, smooth_sigma, depop_deg)
    base_specs = [
        ("A_AshenHornbearer_Idle",      240, True,  Vector(( +65.0,  +95.0, 0.0)),  95.0, lambda u: eval_idle_pose_r18(ctrl, u, idle0_snap),                                                 False, 1.10, 10.0),
        ("A_AshenHornbearer_Walk",       84, True,  Vector(( +45.0, +290.0, 0.0)), 110.0, lambda u: apply_equine_solved_frame(ctrl, "A_AshenHornbearer_Walk", equine_data, u, 84, True),     False, 0.65, 11.0),
        ("A_AshenHornbearer_Run",        48, True,  Vector(( +35.0, +860.0, 0.0)), 155.0, lambda u: apply_equine_solved_frame(ctrl, "A_AshenHornbearer_Run", equine_data, u, 48, True),       False, 0.0, 0.0),
        ("A_AshenHornbearer_HitReact",   42, False, Vector(( +65.0, +120.0, 0.0)),  95.0, lambda u: eval_hit_react_pose_r18(ctrl, u, idle0_snap),                                            False, 0.95, 12.0),
        ("A_AshenHornbearer_Stun",      144, True,  Vector(( +55.0,  +90.0, 0.0)),  90.0, lambda u: eval_stun_pose_r18(ctrl, u),                                                             False, 1.15, 10.0),
        ("A_AshenHornbearer_Knockdown",  69, False, Vector(( +60.0, +110.0, 0.0)),  90.0, lambda u: eval_knockdown_pose(ctrl, u, down0_snap),                                                True,  0.75, 14.0),
        ("A_AshenHornbearer_DownLoop",  108, True,  Vector(( +55.0,  +85.0, 0.0)),  75.0, lambda u: eval_down_loop_pose(ctrl, u),                                                            True,  0.80, 10.0),
        ("A_AshenHornbearer_GetUp",      90, False, Vector(( +55.0, +115.0, 0.0)),  95.0, lambda u: eval_getup_pose(ctrl, u, down0_snap, idle0_snap),                                        True,  0.75, 14.0),
        ("A_AshenHornbearer_Death",     140, False, Vector(( +45.0,  +75.0, 0.0)),  55.0, lambda u: eval_death_pose(ctrl, u, idle0_snap),                                                    False, 1.45, 11.0),
    ]
    def melee_stomp_wind(u_val: float) -> Vector:
        # Calm ambient breeze with gentle rearward trail during rear & double stomp (zero upward blast!)
        rear_g = math.sin(clamp((u_val - 0.14) / 0.44, 0.0, 1.0) * math.pi) if 0.14 < u_val < 0.58 else 0.0
        return Vector((60.0, 110.0 + 180.0 * rear_g, 0.0))

    charge_specs = [
        ("A_AshenHornbearer_ChargeStart",  60, False, charge_start_wind,              135.0, lambda u: apply_equine_solved_frame(ctrl, "A_AshenHornbearer_ChargeStart",  equine_data, u, 60, False), False, 0.0, 0.0),
        ("A_AshenHornbearer_ChargeLoop",   34, True,  Vector((+30.0, +1350.0, 0.0)),  180.0, lambda u: apply_equine_solved_frame(ctrl, "A_AshenHornbearer_ChargeLoop",   equine_data, u, 34, True),  False, 0.0, 0.0),
        ("A_AshenHornbearer_ChargeImpact", 69, False, charge_impact_wind,             145.0, lambda u: apply_equine_solved_frame(ctrl, "A_AshenHornbearer_ChargeImpact", equine_data, u, 69, False), False, 0.0, 0.0),
    ]
    melee_specs = [
        ("A_AshenHornbearer_MeleeDoubleStomp", 90, False, melee_stomp_wind,           105.0, lambda u: apply_equine_solved_frame(ctrl, "A_AshenHornbearer_MeleeDoubleStomp", equine_data, u, 90, False), False, 0.0, 0.0),
    ]

    def brazier_fire_wind(u_val: float) -> Vector:
        # Subtle warm updraft-free breeze with gentle rearward sweep during twin antler whips
        whip_g = (
            math.sin(clamp((u_val - 0.40) / 0.16, 0.0, 1.0) * math.pi)
            + math.sin(clamp((u_val - 0.58) / 0.18, 0.0, 1.0) * math.pi)
        )
        return Vector((55.0, 105.0 + 160.0 * whip_g, 0.0))

    brazier_specs = [
        ("A_AshenHornbearer_BrazierFireCast", 150, False, brazier_fire_wind,          105.0, lambda u: apply_equine_solved_frame(ctrl, "A_AshenHornbearer_BrazierFireCast", equine_data, u, 150, False), False, 0.0, 0.0),
    ]

    def spin_kick_wind(u_val: float) -> Vector:
        # Gentle breeze so the stag's rapid 360 deg spin & buck launch naturally swing ribbons via real inertia!
        return Vector((45.0, 95.0, 0.0))

    kick_specs = [
        ("A_AshenHornbearer_SpinHindKick",   111, False, spin_kick_wind,              100.0, lambda u: apply_equine_solved_frame(ctrl, "A_AshenHornbearer_SpinHindKick", equine_data, u, 111, False), False, 0.0, 0.0),
    ]

    death_specs = [
        ("A_AshenHornbearer_Death",     140, False, Vector(( +45.0,  +75.0, 0.0)),  55.0, lambda u: eval_death_pose(ctrl, u, idle0_snap),                                                    False, 1.45, 11.0),
    ]

    run_specs = [
        ("A_AshenHornbearer_Run",        48, True,  Vector(( +35.0, +860.0, 0.0)), 155.0, lambda u: apply_equine_solved_frame(ctrl, "A_AshenHornbearer_Run", equine_data, u, 48, True),       False, 0.0, 0.0),
    ]

    if only_run:
        specs = run_specs
    elif only_death:
        specs = death_specs
    elif only_core:
        specs = base_specs
    elif only_kick:
        specs = kick_specs
    elif only_brazier:
        specs = brazier_specs
    elif only_melee:
        specs = melee_specs
    elif only_charge:
        specs = charge_specs
    else:
        specs = base_specs + charge_specs + melee_specs + brazier_specs + kick_specs

    for cname, nf, is_loop, wbase, wgust, fn, clamp_g, sm_sig, dp_deg in specs:
        info, poses = bake_and_export_clip(
            ctrl, cname, nf, is_loop, wbase, wgust, fn,
            clamp_ground=clamp_g, smooth_sigma=sm_sig, depop_deg=dp_deg,
        )
        all_info.append(info)
        all_poses[cname] = poses

    manifest_name = (
        "step2_run_animations_manifest.json" if only_run
        else ("step2_death_animations_manifest.json" if only_death
        else ("step2_kick_animations_manifest.json" if only_kick
        else ("step2_brazier_animations_manifest.json" if only_brazier
        else ("step2_melee_animations_manifest.json" if only_melee
        else ("step2_charge_animations_manifest.json" if only_charge else "step2_animations_manifest.json")))))
    )
    manifest_path = PROD_DIR / manifest_name
    manifest = {
        "monster": "AshenHornbearer",
        "fps": FPS,
        "clip_count": len(all_info),
        "clips": all_info,
        "elapsed_s": round(time.time() - t0, 2),
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    if not no_sheets and not only_run and not only_charge and not only_melee and not only_brazier and not only_kick and not only_death:
        render_anim_contact_sheets(arm_obj, all_poses)
    if not no_sheets and not only_run and not only_melee and not only_brazier and not only_kick and not only_death:
        render_charge_audit_sheet(arm_obj, all_poses)
    tag = (
        "STEP2_ASHEN_HORNBEARER_RUN_1_ANIM" if only_run
        else ("STEP2_ASHEN_HORNBEARER_DEATH_1_ANIM" if only_death
        else ("STEP2_ASHEN_HORNBEARER_KICK_1_ANIM" if only_kick
        else ("STEP2_ASHEN_HORNBEARER_BRAZIER_1_ANIM" if only_brazier
        else ("STEP2_ASHEN_HORNBEARER_MELEE_1_ANIM" if only_melee
        else ("STEP2_ASHEN_HORNBEARER_CHARGE_3_ANIMS" if only_charge else "STEP2_ASHEN_HORNBEARER_15_ANIMS")))))
    )
    print(f"[DONE] {tag}=PASS elapsed={time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
