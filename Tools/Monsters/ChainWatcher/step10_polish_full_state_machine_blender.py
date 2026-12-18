"""Step 10: Blender 5.1 Headless 60fps Full 6-State MotionBricks Rebuild for ChainWatcher
(Idle, Walk, Chase, Hit, Death + AttackLanternWhip re-anchored to the unified MotionBricks Idle[0]).

Physics & Rig Craftsmanship:
  - Keeps exact master armature name `root.001` from `ChainWatcher_Master_V2_2.blend` (290.0 cm, 47 bones).
  - Locomotion (`Idle`, `Walk`, `Chase`):
      * Exact auto-aligned -Y facing, linear XY detrend + cyclic smooth + seamless loop closure.
      * `Idle` uses analytical 2-bone dual-foot IK lock (<=0.02cm zero slide) and defines canonical `cw_idle0_anchor.json`.
      * Heavy 6-lantern shackle hangs cleanly along world -Z with thigh/floor clearance guard so runtime C++ 60Hz
        damped spring-pendulums react dynamically to real gameplay turns, stops & slopes with zero double-swinging!
  - Combat & Reactions (`AttackLanternWhip`, `Hit`, `Death`):
      * Full 480Hz 3D 2-link inextensible Verlet physics on ALL 6 lantern chains + left broken wrist chain
        with pairwise 28.5cm lantern cage separation + torso/leg capsule repulsion + floor guard!
      * `AttackLanternWhip`: explosive 180-deg horizontal centrifugal flail sweep (+220cm reach).
      * `Hit`: violent chest/eyeball recoil flinging all 6 lanterns forward-outward on inertia before recovery.
      * `Death`: instant backward supine collapse with all 6 heavy gothic lanterns crashing & sprawling flat on floor!
  - Exports all 6 60fps FBXs to `Masters/` (and mirrors archive to `MotionBricks_FullSuite_20261216/Masters/`).
  - Renders 36-frame (6x6) Cycles OptiX Real-Mesh Showcase Sheet + 2x3 All-6-States Live Real-Mesh Looping GIF!
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

if "--stitch" not in sys.argv:
    import bpy
    from mathutils import Euler, Matrix, Quaternion, Vector

TOOLS_DIR = Path(r"D:\FPS3D\FPSGAME\Tools\Monsters\ChainWatcher")
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import step4_retarget_and_polish_chain_watcher_blender as s4
import step7_polish_lantern_whip_blender as s7

SRC_ROOT       = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ChainWatcher")
MASTER_BLEND   = SRC_ROOT / "ChainWatcher_Master_V2_3.blend"
MB_FULL_CAND   = SRC_ROOT / "MotionBricks_FullSuite_20261216" / "Candidates"
MB_FULL_ARCH   = SRC_ROOT / "MotionBricks_FullSuite_20261216" / "Masters"
MB_WHIP_CAND   = SRC_ROOT / "MotionBricks_LanternWhip_20261216" / "Candidates"
MASTERS_DIR    = SRC_ROOT / "ColabMotion_20261216" / "Masters"
REV_DIR        = Path(r"F:\FPSGAMEData\ArtReviews\ChainWatcher\MotionBricks_FullSuite_20261216")
TILES_DIR      = REV_DIR / "_mesh_qa_tiles"
GIF_DIR        = REV_DIR / "_mesh_gif_tiles"

FPS = 60
FLOOR_Z = 0.000


def eval_verlet_chain_general(
    anchor_pos: np.ndarray,
    rest_dir_a: np.ndarray,
    rest_dir_b: np.ndarray,
    L_a: float,
    L_b: float,
    L_cage: float,
    torso_bot: np.ndarray,
    torso_top: np.ndarray,
    torso_radius: float,
    drag: float,
    mode: str,                       # "whip" | "hit" | "death"
    centrifugal_boost: float,
    fan_bias_world: np.ndarray,
    whip_weight: np.ndarray,
    settle_start: Optional[int],     # None for Death (stays sprawled on floor!)
    outward_sprawl_dir: np.ndarray,  # Used on Death to fan cages neatly on floor away from torso
    substeps: int = 8,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    T = anchor_pos.shape[0]
    dt = (1.0 / float(FPS)) / float(substeps)
    # Colossal 170 kg solid cast-iron censer cluster (V3.4: 2x heavier again -> overdamped zeta 0.85..1.20, ZERO float or snappy spring bounce!)
    g_mag = {
        "idle_loop":  -64.0,
        "walk_loop":  -68.0,
        "chase_loop": -78.0,
        "hit":        -56.0,
        "whip":       -52.0,
        "death":      -72.0,
    }.get(mode, -64.0)
    g = np.array([0.0, 0.0, g_mag], dtype=np.float64)

    vel_a = np.gradient(anchor_pos, 1.0 / float(FPS), axis=0)
    acc_a = np.gradient(vel_a, 1.0 / float(FPS), axis=0)

    L2_eff = L_b + L_cage * 0.50
    p1 = anchor_pos[0] + rest_dir_a * L_a
    p2 = p1 + rest_dir_b * L2_eff
    p1_prev = p1.copy()
    p2_prev = p2.copy()

    out_p1 = np.zeros((T, 3), dtype=np.float64)
    out_p2 = np.zeros((T, 3), dtype=np.float64)
    out_p1[0] = p1
    out_p2[0] = p2

    def push_out_capsule(pt: np.ndarray, a: np.ndarray, b: np.ndarray, rad: float) -> np.ndarray:
        ab = b - a
        ab_len2 = float(np.dot(ab, ab))
        t_c = max(0.0, min(1.0, float(np.dot(pt - a, ab)) / max(ab_len2, 1e-8)))
        closest = a + ab * t_c
        diff = pt - closest
        dist = float(np.linalg.norm(diff))
        if dist < rad:
            n = diff / max(dist, 1e-6) if dist > 1e-5 else outward_sprawl_dir
            n /= max(float(np.linalg.norm(n)), 1e-8)
            pt = closest + n * rad
        return pt

    for f in range(1, T):
        a0, a1 = anchor_pos[f - 1], anchor_pos[f]
        acc0, acc1 = acc_a[f - 1], acc_a[f]
        vel0, vel1 = vel_a[f - 1], vel_a[f]
        tb0, tb1 = torso_bot[f - 1], torso_bot[f]
        tt0, tt1 = torso_top[f - 1], torso_top[f]
        ww0, ww1 = float(whip_weight[f - 1]), float(whip_weight[f])

        rec_s = 0.0
        if settle_start is not None and f >= settle_start:
            rec_u = max(0.0, (f - settle_start) / float(max(1, (T - 1) - settle_start)))
            rec_s = rec_u * rec_u * (3.0 - 2.0 * rec_u)

        for s in range(1, substeps + 1):
            u = s / float(substeps)
            p0 = a0 * (1.0 - u) + a1 * u
            acc_cur = acc0 * (1.0 - u) + acc1 * u
            vel_cur = vel0 * (1.0 - u) + vel1 * u
            tb = tb0 * (1.0 - u) + tb1 * u
            tt = tt0 * (1.0 - u) + tt1 * u
            ww = ww0 * (1.0 - u) + ww1 * u

            acc_clamp = acc_cur.copy()
            anorm = float(np.linalg.norm(acc_clamp))
            if anorm > 48.0:
                acc_clamp *= (48.0 / anorm)

            if mode == "whip":
                chest_c = 0.5 * (tb + tt)
                rad_xy = p0 - chest_c
                rad_xy[2] = 0.0
                rad_n = float(np.linalg.norm(rad_xy))
                rad_dir = rad_xy / max(rad_n, 1e-6)
                spd = float(np.linalg.norm(vel_cur))
                # Explosive 2x faster whip crack: thunderous centrifugal snap flings 170 kg iron cages into a brutal arc,
                # then -58.0 m/s^2 gravity + overdamped drag slams them straight down like iron wrecking balls!
                cent_acc = rad_dir * (min(220.0, (spd * spd) / max(0.46, rad_n)) * 2.55 * centrifugal_boost * ww)
                sag_bias = np.array([0.0, 0.0, -3.5 * ww], dtype=np.float64) + fan_bias_world * (4.6 * ww)
                f_ext_1 = g + cent_acc * 0.72 + sag_bias * 0.55
                f_ext_2 = g + cent_acc * 1.22 + sag_bias * 0.90
            elif mode == "hit":
                # 2x heavier 170 kg cast-iron 2-link impact sag (fluid heavy chain bend, low downward arc, zero light ping-pong!):
                t_now = (f - 1 + u) / float(FPS)
                shock_env = math.exp(-((t_now - 0.14) / 0.12) ** 2)
                rebound_env = math.exp(-((t_now - 0.45) / 0.14) ** 2)
                shock_force = np.array([-8.0, -21.0, -4.0], dtype=np.float64) * shock_env * centrifugal_boost
                rebound_force = np.array([-1.5, +6.5, -2.0], dtype=np.float64) * rebound_env * centrifugal_boost
                f_ext_1 = g - 0.05 * acc_clamp + shock_force * 0.44 + rebound_force * 0.48 + fan_bias_world * (1.4 * ww)
                f_ext_2 = g - 0.14 * acc_clamp + shock_force * 1.25 + rebound_force * 1.05 + fan_bias_world * (2.4 * ww)
            elif mode == "idle_loop":
                # Colossal 170 kg cast-iron deadweight plumb-line (±1..2 deg dense slow breathing shift, ZERO float!)
                sway_y = 0.25 * ww
                sway_x = 0.14 * math.cos(2.0 * math.pi * (f / float(max(1, T - 1))))
                f_ext_1 = g + np.array([sway_x * 0.45, sway_y * 0.45, 0.0])
                f_ext_2 = g + np.array([sway_x * 0.90, sway_y * 0.90, 0.0])
            elif mode == "walk_loop":
                # Colossal 170 kg iron deadweight (±3..6 deg low-hanging sluggish pendulum, ZERO artificial accel bounce!)
                drag_back = np.array([-0.10, 0.45, -1.5], dtype=np.float64)
                f_ext_1 = g + drag_back * 0.50 + fan_bias_world * (0.25 * ww)
                f_ext_2 = g + drag_back * 0.95 + fan_bias_world * (0.45 * ww)
            elif mode == "chase_loop":
                # Colossal 170 kg wrecking-ball drag under 300 cm/s sprint: hangs brutally LOW & heavy (10..16 deg lag), zero lift!
                sprint_drag = np.array([-0.75, 4.2, -3.0], dtype=np.float64) * centrifugal_boost
                f_ext_1 = g + sprint_drag * 0.50 + fan_bias_world * (0.25 * ww)
                f_ext_2 = g + sprint_drag * 0.95 + fan_bias_world * (0.45 * ww)
            else:  # "death"
                # Brutal 170 kg solid-iron plummet & dead-stop crater impact on floor!
                sprawl = max(0.0, min(1.0, (1.15 - p0[2]) / 0.80))
                f_ext_1 = g + outward_sprawl_dir * (18.0 * sprawl)
                f_ext_2 = g + outward_sprawl_dir * (24.0 * sprawl)

            # Hard metallic friction when hitting floor during Death so heavy cages crater dead with zero slide or bounce
            floor_fric = 1.0
            if mode == "death" and p2[2] < FLOOR_Z + 0.28:
                floor_fric = 0.22
            # Overdamped viscous + forged-link friction damping (zeta 0.85..1.20) eliminates light high-freq snap-back!
            damp = math.exp(-drag * dt) * (1.0 - 0.12 * rec_s) * floor_fric

            v1 = (p1 - p1_prev) * damp
            v2 = (p2 - p2_prev) * damp
            p1_prev = p1.copy()
            p2_prev = p2.copy()

            p1 = p1 + v1 + f_ext_1 * (dt * dt)
            p2 = p2 + v2 + f_ext_2 * (dt * dt)

            if rec_s > 0.0:
                p1_rest = p0 + rest_dir_a * L_a
                p2_rest = p1_rest + rest_dir_b * L2_eff
                pull = 0.14 * rec_s
                p1 = p1 * (1.0 - pull) + p1_rest * pull
                p2 = p2 * (1.0 - pull) + p2_rest * pull

            min_z_1 = FLOOR_Z + (0.14 if mode == "death" else 0.28)
            min_z_2 = FLOOR_Z + (0.19 if mode == "death" else 0.22)
            for _ in range(4):
                d1 = p1 - p0
                l1 = float(np.linalg.norm(d1))
                if l1 > 1e-8:
                    p1 = p0 + d1 * (L_a / l1)
                d2 = p2 - p1
                l2 = float(np.linalg.norm(d2))
                if l2 > 1e-8:
                    # Colossal cast-iron cage dominates chain tension (10% upper link, 90% heavy cage -> ponderous 2-link flex!)
                    err = (l2 - L2_eff) / l2
                    p1 = p1 + d2 * (0.10 * err)
                    p2 = p2 - d2 * (0.90 * err)
                d1 = p1 - p0
                l1 = float(np.linalg.norm(d1))
                if l1 > 1e-8:
                    p1 = p0 + d1 * (L_a / l1)

                p1 = push_out_capsule(p1, tb, tt, torso_radius * 0.85)
                p2 = push_out_capsule(p2, tb, tt, torso_radius)
                if p1[2] < min_z_1:
                    p1[2] = min_z_1
                if p2[2] < min_z_2:
                    p2[2] = min_z_2

        out_p1[f] = p1
        out_p2[f] = p2

    if settle_start is not None:
        for f in range(settle_start, T):
            u = (f - settle_start) / float(max(1, (T - 1) - settle_start))
            w = u * u * (3.0 - 2.0 * u)
            p0 = anchor_pos[f]
            p1_r = p0 + rest_dir_a * L_a
            p2_r = p1_r + rest_dir_b * L2_eff
            p1_m = out_p1[f] * (1.0 - w) + p1_r * w
            d1 = p1_m - p0
            out_p1[f] = p0 + d1 * (L_a / max(float(np.linalg.norm(d1)), 1e-8))
            p2_m = out_p2[f] * (1.0 - w) + p2_r * w
            d2 = p2_m - out_p1[f]
            out_p2[f] = out_p1[f] + d2 * (L2_eff / max(float(np.linalg.norm(d2)), 1e-8))

    return anchor_pos, out_p1, out_p2


def bake_6chain_verlet_physics(
    arm,
    rest_rot: Dict[str, Matrix],
    bone_rest_dir: Dict[str, Vector],
    bone_rest_len: Dict[str, float],
    out_T: int,
    mode: str,
    settle_start: Optional[int],
    whip_env: np.ndarray,
    cyclic: bool = False,
) -> float:
    """Solve & keyframe 480Hz 3D Verlet dynamics for all 6 lantern chains + left wrist chain directly onto `arm`.
    When `cyclic=True`, runs a 3-cycle warmup and extracts steady-state Cycle #3 with exact 0.00-deg loop closure!
    """
    scene = bpy.context.scene
    arm_rot3_inv = arm.matrix_world.to_3x3().normalized().inverted()

    def set_world_rot_only(bn: str, target_m3: Matrix):
        pb = arm.pose.bones.get(bn)
        if not pb:
            return
        cur_pos_local = pb.matrix.translation.copy()
        mat_local = (arm_rot3_inv @ target_m3).to_4x4()
        mat_local.translation = cur_pos_local
        pb.matrix = mat_local
        pb.scale = Vector((1.0, 1.0, 1.0))
        bpy.context.view_layer.update()

    chain_anchors = [np.zeros((out_T, 3), dtype=np.float64) for _ in range(6)]
    wrist_anchor  = np.zeros((out_T, 3), dtype=np.float64)
    torso_bot     = np.zeros((out_T, 3), dtype=np.float64)
    torso_top     = np.zeros((out_T, 3), dtype=np.float64)

    for f in range(out_T):
        scene.frame_set(f + 1)
        bpy.context.view_layer.update()
        pel_w = (arm.matrix_world @ arm.pose.bones["pelvis"].matrix).translation
        sp5_w = (arm.matrix_world @ arm.pose.bones["spine_05"].matrix).translation
        torso_bot[f] = [pel_w.x, pel_w.y, pel_w.z - 0.16]
        torso_top[f] = [sp5_w.x, sp5_w.y, sp5_w.z + 0.10]
        for i in range(6):
            p = (arm.matrix_world @ arm.pose.bones[f"lantern_chain_0{i+1}_a"].matrix).translation
            chain_anchors[i][f] = [p.x, p.y, p.z]
        wp = (arm.matrix_world @ arm.pose.bones["wrist_chain_l_01"].matrix).translation
        wrist_anchor[f] = [wp.x, wp.y, wp.z]

    # For cyclic loops (Idle / Walk / Chase), tile 3 periods so Cycle #3 is 100% steady-state periodic!
    P = max(1, out_T - 1)
    if cyclic:
        idx3 = np.arange(3 * P + 1) % P
        sim_anchors = [a[idx3] for a in chain_anchors]
        sim_wrist   = wrist_anchor[idx3]
        sim_tb      = torso_bot[idx3]
        sim_tt      = torso_top[idx3]
        sim_settle  = None
        n_sim       = len(idx3)
    else:
        sim_anchors = chain_anchors
        sim_wrist   = wrist_anchor
        sim_tb      = torso_bot
        sim_tt      = torso_top
        sim_settle  = settle_start
        n_sim       = out_T

    # Strong downward -Z bias ensures colossal iron cages pull straight down with zero buoyancy!
    fan_biases = [
        np.array([-0.10,  0.08, -0.10]),
        np.array([-0.06,  0.00, -0.14]),
        np.array([-0.12, -0.08, -0.10]),
        np.array([-0.14,  0.10, -0.20]),
        np.array([-0.16, -0.10, -0.20]),
        np.array([-0.18,  0.02, -0.28]),
    ]
    sprawl_dirs = [
        np.array([-0.92, -0.38, 0.0]),
        np.array([-0.98, -0.10, 0.0]),
        np.array([-0.90,  0.42, 0.0]),
        np.array([-0.86, -0.50, 0.0]),
        np.array([-0.86,  0.50, 0.0]),
        np.array([-1.00,  0.04, 0.0]),
    ]
    # Overdamped forged-iron damping (V3.4: 2x heavier again -> zeta 0.85..1.20 slow ponderous 170 kg wrecking-ball weight!)
    if mode == "hit":
        drags = [16.5, 15.6, 16.0, 14.2, 13.8, 12.5]  # Heavy weighted iron lag + single slow damped return, dead stop!
    elif mode == "whip":
        drags = [17.0, 16.2, 16.5, 15.0, 14.5, 13.5]  # Heavy sweep arc, brutal anvil drop on deceleration!
    elif mode == "chase_loop":
        drags = [26.0, 24.8, 25.2, 22.8, 22.0, 20.0]  # Overdamped deadweight drag on sprint, zero airy lift or snap!
    elif mode == "death":
        drags = [21.0, 20.0, 20.4, 18.4, 17.8, 16.0]  # Straight heavy plummet + crater stop on floor!
    else:
        drags = [23.0, 21.8, 22.2, 20.0, 19.4, 18.0]  # Colossal deadweight plumb-line on Idle & Walk!
    boosts = [0.85, 0.94, 0.90, 1.08, 1.12, 1.24]
    phases = [0.0, 0.85, 1.70, 2.45, 3.30, 4.25]

    p1_all, p2_all, La_all, L2_all = [], [], [], []
    for i in range(6):
        bn_a = f"lantern_chain_0{i+1}_a"
        bn_b = f"lantern_chain_0{i+1}_b"
        bn_l = f"lantern_0{i+1}"
        La = bone_rest_len[bn_a]
        Lb = bone_rest_len[bn_b]
        Lc = bone_rest_len[bn_l]
        if cyclic:
            harm = 2.0 if mode == "idle_loop" else 1.0
            sim_w = np.sin(2.0 * math.pi * harm * (np.arange(n_sim) / float(P)) + phases[i])
        else:
            sim_w = whip_env
        _, p1_sim, p2_sim = eval_verlet_chain_general(
            anchor_pos=sim_anchors[i],
            rest_dir_a=np.array(bone_rest_dir[bn_a], dtype=np.float64),
            rest_dir_b=np.array(bone_rest_dir[bn_b], dtype=np.float64),
            L_a=La, L_b=Lb, L_cage=Lc,
            torso_bot=sim_tb, torso_top=sim_tt,
            torso_radius=0.45, drag=drags[i], mode=mode,
            centrifugal_boost=boosts[i],
            fan_bias_world=fan_biases[i],
            whip_weight=sim_w,
            settle_start=sim_settle,
            outward_sprawl_dir=sprawl_dirs[i],
            substeps=8,
        )
        if cyclic:
            p1 = p1_sim[2 * P : 3 * P + 1].copy()
            p2 = p2_sim[2 * P : 3 * P + 1].copy()
            # Micro cyclic seam closure over final 8 frames (re-projected onto exact link spheres!)
            B = min(8, out_T // 4)
            L2_eff = Lb + Lc * 0.50
            for k in range(B):
                u = (k + 1) / float(B); w = u * u * (3.0 - 2.0 * u)
                fi = out_T - B + k
                p0 = chain_anchors[i][fi]
                p1_m = p1[fi] * (1.0 - w) + (p0 + (p1[0] - chain_anchors[i][0])) * w
                d1 = p1_m - p0
                p1[fi] = p0 + d1 * (La / max(float(np.linalg.norm(d1)), 1e-8))
                p2_m = p2[fi] * (1.0 - w) + (p1[fi] + (p2[0] - p1[0])) * w
                d2 = p2_m - p1[fi]
                p2[fi] = p1[fi] + d2 * (L2_eff / max(float(np.linalg.norm(d2)), 1e-8))
            p1[-1] = p1[0]; p2[-1] = p2[0]
        else:
            p1, p2 = p1_sim, p2_sim
        p1_all.append(p1); p2_all.append(p2); La_all.append(La); L2_all.append(Lb + Lc * 0.50)

    sep_until = (out_T - 1) if (sim_settle is None) else sim_settle
    s7.separate_six_lanterns(chain_anchors, p1_all, p2_all, La_all, L2_all, min_sep=0.285, settle_start=sep_until)
    if cyclic:
        for i in range(6):
            p1_all[i][-1] = p1_all[i][0]
            p2_all[i][-1] = p2_all[i][0]

    sim_w_wrist = np.sin(2.0 * math.pi * (np.arange(n_sim) / float(P)) + 1.1) if cyclic else whip_env
    _, wp1_sim, wp2_sim = eval_verlet_chain_general(
        anchor_pos=sim_wrist,
        rest_dir_a=np.array(bone_rest_dir["wrist_chain_l_01"], dtype=np.float64),
        rest_dir_b=np.array(bone_rest_dir["wrist_chain_l_02"], dtype=np.float64),
        L_a=bone_rest_len["wrist_chain_l_01"],
        L_b=bone_rest_len["wrist_chain_l_02"],
        L_cage=0.05,
        torso_bot=sim_tb, torso_top=sim_tt,
        torso_radius=0.40, drag=11.5, mode=mode,
        centrifugal_boost=1.05,
        fan_bias_world=np.array([0.25, 0.25, 0.0]),
        whip_weight=sim_w_wrist,
        settle_start=sim_settle,
        outward_sprawl_dir=np.array([0.96, 0.25, 0.0]),
        substeps=8,
    )
    if cyclic:
        wp1 = wp1_sim[2 * P : 3 * P + 1].copy()
        wp2 = wp2_sim[2 * P : 3 * P + 1].copy()
        wp1[-1] = wp1[0]; wp2[-1] = wp2[0]
    else:
        wp1, wp2 = wp1_sim, wp2_sim

    max_reach_m = 0.0
    for f in range(out_T):
        scene.frame_set(f + 1)
        bpy.context.view_layer.update()
        da_w = Vector((wp1[f] - wrist_anchor[f]).tolist()).normalized()
        db_w = Vector((wp2[f] - wp1[f]).tolist()).normalized()
        set_world_rot_only("wrist_chain_l_01", bone_rest_dir["wrist_chain_l_01"].rotation_difference(da_w).to_matrix() @ rest_rot["wrist_chain_l_01"])
        set_world_rot_only("wrist_chain_l_02", bone_rest_dir["wrist_chain_l_02"].rotation_difference(db_w).to_matrix() @ rest_rot["wrist_chain_l_02"])
        for bn in ("wrist_chain_l_01", "wrist_chain_l_02"):
            arm.pose.bones[bn].keyframe_insert(data_path="rotation_quaternion", frame=f + 1)

        for i in range(6):
            bn_a = f"lantern_chain_0{i+1}_a"
            bn_b = f"lantern_chain_0{i+1}_b"
            bn_l = f"lantern_0{i+1}"
            d_xy = float(np.linalg.norm(p2_all[i][f, :2] - torso_bot[f, :2]))
            if d_xy > max_reach_m:
                max_reach_m = d_xy
            da = Vector((p1_all[i][f] - chain_anchors[i][f]).tolist()).normalized()
            db = Vector((p2_all[i][f] - p1_all[i][f]).tolist()).normalized()
            qa = bone_rest_dir[bn_a].rotation_difference(da)
            qb = bone_rest_dir[bn_b].rotation_difference(db)
            if cyclic:
                spin_amp = 0.8 if mode == "idle_loop" else (1.8 if mode == "walk_loop" else 3.2)
                spin_deg = spin_amp * math.sin(2.0 * math.pi * (f / float(P)) + phases[i])
            else:
                spin_amp = 4.0 if mode == "whip" else (4.5 if mode == "hit" else 1.5)
                spin_deg = spin_amp * math.sin(f * 0.16 + i * 1.15) * float(whip_env[f])
            # Multi-frame colossal cast-iron cage angular inertia lag (50-67ms heavy follow-through behind chain_b!)
            idx_m1 = (f - 1) % P if cyclic else max(0, f - 1)
            idx_m2 = (f - 2) % P if cyclic else max(0, f - 2)
            idx_m3 = (f - 3) % P if cyclic else max(0, f - 3)
            db_m1 = Vector((p2_all[i][idx_m1] - p1_all[i][idx_m1]).tolist()).normalized()
            db_m2 = Vector((p2_all[i][idx_m2] - p1_all[i][idx_m2]).tolist()).normalized()
            db_m3 = Vector((p2_all[i][idx_m3] - p1_all[i][idx_m3]).tolist()).normalized()
            db_lag = (db_m1 * 0.45 + db_m2 * 0.35 + db_m3 * 0.20).normalized()
            lag_alpha = 0.55 if mode == "hit" else (0.45 if mode in ("whip", "chase_loop") else 0.35)
            d_cage = (db * (1.0 - lag_alpha) + db_lag * lag_alpha).normalized()
            ql = Quaternion(d_cage, math.radians(spin_deg)) @ bone_rest_dir[bn_l].rotation_difference(d_cage)
            set_world_rot_only(bn_a, qa.to_matrix() @ rest_rot[bn_a])
            set_world_rot_only(bn_b, qb.to_matrix() @ rest_rot[bn_b])
            set_world_rot_only(bn_l, ql.to_matrix() @ rest_rot[bn_l])
            for bn in (bn_a, bn_b, bn_l):
                arm.pose.bones[bn].keyframe_insert(data_path="rotation_quaternion", frame=f + 1)

    return max_reach_m * 100.0


def plant_both_stance_feet_ik(
    arm,
    body_obj,
    rest_pos: Dict[str, Vector],
    rest_rot: Dict[str, Matrix],
    bone_rest_len: Dict[str, float],
    pose_loc: Dict[str, List[Vector]],
    pose_quat: Dict[str, List[Quaternion]],
    out_T: int,
    floor_z: float = 0.0,
    tag: str = "Clip",
):
    """Structurally plants BOTH feet dead-flush onto Z=floor_z via smooth pelvis micro-drop + 2-Bone Analytical Leg IK
    + flat-sole yaw-preserving ankle leveling, while keeping 100% of upper-body / torso / arm combat motion untouched!"""
    vg_l = {body_obj.vertex_groups[n].index for n in ("foot_l", "ball_l") if n in body_obj.vertex_groups}
    vg_r = {body_obj.vertex_groups[n].index for n in ("foot_r", "ball_r") if n in body_obj.vertex_groups}
    l_foot_ids, r_foot_ids = [], []
    for v in body_obj.data.vertices:
        if v.co.z >= 0.25:
            continue
        wl = sum(g.weight for g in v.groups if g.group in vg_l)
        wr = sum(g.weight for g in v.groups if g.group in vg_r)
        if wl > wr and wl > 0.2:
            l_foot_ids.append(v.index)
        elif wr > wl and wr > 0.2:
            r_foot_ids.append(v.index)

    all_bones = [pb.name for pb in arm.pose.bones]
    m_pel_inv = (arm.matrix_world @ arm.data.bones["pelvis"].matrix_local).to_3x3().inverted()
    arm_rot3_inv = arm.matrix_world.to_3x3().normalized().inverted()

    def set_wrot_only(bn: str, target_m3: Matrix):
        pb = arm.pose.bones[bn]
        cur_pos = pb.matrix.translation.copy()
        mat_local = (arm_rot3_inv @ target_m3).to_4x4()
        mat_local.translation = cur_pos
        pb.matrix = mat_local
        pb.scale = Vector((1.0, 1.0, 1.0))
        bpy.context.view_layer.update()

    rest_foot_fwd_local = {
        s: rest_rot[f"foot_{s}"].transposed() @ Vector((0.0, -1.0, 0.0))
        for s in ("l", "r")
    }
    L1 = {s: bone_rest_len[f"thigh_{s}"] for s in ("l", "r")}
    L2 = {s: bone_rest_len[f"calf_{s}"] for s in ("l", "r")}
    rest_ankle_z = {s: float(rest_pos[f"foot_{s}"].z) for s in ("l", "r")}

    # Pass 1: Measure exact per-frame foot skin Z & required pelvis drop so BOTH legs reach the floor without over-extension!
    deps = bpy.context.evaluated_depsgraph_get()
    pel_dz_raw = np.zeros(out_T, dtype=np.float64)
    ank_drop_raw = {"l": np.zeros(out_T, dtype=np.float64), "r": np.zeros(out_T, dtype=np.float64)}
    for f in range(out_T):
        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pb.location = pose_loc[bn][f]
            pb.rotation_quaternion = pose_quat[bn][f]
        deps.update()
        ev = body_obj.evaluated_get(deps)
        me = ev.to_mesh()
        mw = ev.matrix_world
        zl = min((mw @ me.vertices[vi].co).z for vi in l_foot_ids)
        zr = min((mw @ me.vertices[vi].co).z for vi in r_foot_ids)
        ev.to_mesh_clear()

        base_dz = floor_z - min(zl, zr)
        # Check if planting the higher foot would exceed 98.2% max leg reach; if so, lower pelvis smoothly to give natural knee bend!
        extra_pel_drop = 0.0
        for s, z_skin in (("l", zl), ("r", zr)):
            hip_w = (arm.matrix_world @ arm.pose.bones[f"thigh_{s}"].matrix).translation + Vector((0, 0, base_dz))
            ank_w = (arm.matrix_world @ arm.pose.bones[f"foot_{s}"].matrix).translation + Vector((0, 0, base_dz))
            z_after = z_skin + base_dz
            # Target ankle height drops by z_after (clamped to rest_ankle_z so flat sole kisses floor!)
            tgt_z = min(ank_w.z - max(0.0, z_after - floor_z), floor_z + rest_ankle_z[s])
            tgt = Vector((ank_w.x, ank_w.y, tgt_z))
            reach_lim = (L1[s] + L2[s]) * 0.988
            dist = (tgt - hip_w).length
            if dist > reach_lim:
                # Required vertical pelvis drop to comfortably reach tgt
                h_xy = Vector((tgt.x - hip_w.x, tgt.y - hip_w.y, 0.0)).length
                if reach_lim > h_xy + 0.02:
                    max_dz_allowed = math.sqrt(max(0.0, reach_lim * reach_lim - h_xy * h_xy))
                    needed_hip_z = tgt.z + max_dz_allowed
                    extra_pel_drop = max(extra_pel_drop, max(0.0, hip_w.z - needed_hip_z))
        extra_pel_drop = min(extra_pel_drop, 0.16)
        pel_dz_raw[f] = base_dz - extra_pel_drop
        ank_drop_raw["l"][f] = max(0.0, (zl + base_dz) - floor_z)
        ank_drop_raw["r"][f] = max(0.0, (zr + base_dz) - floor_z)

    # Smooth pelvis Z & ankle target drops across 60fps frames to guarantee buttery motion with zero popping!
    pel_dz_sm = s4.gauss_smooth(pel_dz_raw, 5, cyclic=False)
    # Keep start/end frame 0 & out_T-1 anchored cleanly to Idle[0]
    pel_dz_sm[0] = pel_dz_raw[0]
    pel_dz_sm[-1] = pel_dz_raw[-1]

    # Pass 2: Apply smoothed pelvis drop + 2-Bone Leg IK + yaw-preserving flat-sole foot leveling on BOTH feet!
    for f in range(out_T):
        # Preserve exact Idle[0] seam weight near frame 0 and out_T-1 while keeping full 1.0 plant inside clip
        edge_w = 1.0
        pose_loc["pelvis"][f] = pose_loc["pelvis"][f] + (m_pel_inv @ Vector((0.0, 0.0, float(pel_dz_sm[f]))))
        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pb.location = pose_loc[bn][f]
            pb.rotation_quaternion = pose_quat[bn][f]
        bpy.context.view_layer.update()

        pel_w_mat = (arm.matrix_world @ arm.pose.bones["pelvis"].matrix).to_3x3().normalized()
        pel_fwd = (pel_w_mat @ rest_rot["pelvis"].transposed() @ Vector((0.0, -1.0, 0.0)))
        pel_fwd.z = 0.0
        pel_fwd = pel_fwd.normalized() if pel_fwd.length > 1e-4 else Vector((0.0, -1.0, 0.0))

        for s in ("l", "r"):
            bn_th, bn_ca, bn_ft, bn_ba = f"thigh_{s}", f"calf_{s}", f"foot_{s}", f"ball_{s}"
            hip_w = (arm.matrix_world @ arm.pose.bones[bn_th].matrix).translation.copy()
            kn_w  = (arm.matrix_world @ arm.pose.bones[bn_ca].matrix).translation.copy()
            ank_w = (arm.matrix_world @ arm.pose.bones[bn_ft].matrix).translation.copy()
            ft_m3 = (arm.matrix_world @ arm.pose.bones[bn_ft].matrix).to_3x3().normalized()

            # Compute yaw-preserving flat sole rotation
            cur_fwd = ft_m3 @ rest_foot_fwd_local[s]
            cur_fwd_xy = Vector((cur_fwd.x, cur_fwd.y, 0.0))
            if cur_fwd_xy.length > 1e-4:
                cur_fwd_xy.normalize()
                foot_yaw = math.atan2(cur_fwd_xy.x, -cur_fwd_xy.y)
            else:
                foot_yaw = math.atan2(pel_fwd.x, -pel_fwd.y)
            flat_ft_m3 = Euler((0.0, 0.0, foot_yaw), "XYZ").to_matrix() @ rest_rot[bn_ft]

            # Exact grounded ankle target Z (matches rest ankle height above flat sole!)
            tgt_ank = Vector((ank_w.x, ank_w.y, floor_z + rest_ankle_z[s]))
            # Natural forward knee bend pole vector derived from current knee + pelvis forward
            cur_axis = (ank_w - hip_w).normalized()
            cur_kn_off = (kn_w - hip_w) - cur_axis * (kn_w - hip_w).dot(cur_axis)
            pole = cur_kn_off.normalized() * 0.65 + pel_fwd * 0.35 if cur_kn_off.length > 0.02 else pel_fwd
            if pole.dot(pel_fwd) < 0.15:
                pole = pel_fwd
            pole.normalize()

            new_kn, new_ank = s4.solve_two_bone_leg_ik(hip_w, tgt_ank, L1[s], L2[s], pole)

            old_th_dir = (kn_w - hip_w).normalized()
            new_th_dir = (new_kn - hip_w).normalized()
            th_m3 = (arm.matrix_world @ arm.pose.bones[bn_th].matrix).to_3x3().normalized()
            set_wrot_only(bn_th, old_th_dir.rotation_difference(new_th_dir).to_matrix() @ th_m3)

            kn_w2 = (arm.matrix_world @ arm.pose.bones[bn_ca].matrix).translation.copy()
            ank_w2 = (arm.matrix_world @ arm.pose.bones[bn_ft].matrix).translation.copy()
            old_ca_dir = (ank_w2 - kn_w2).normalized()
            new_ca_dir = (new_ank - kn_w2).normalized()
            ca_m3 = (arm.matrix_world @ arm.pose.bones[bn_ca].matrix).to_3x3().normalized()
            set_wrot_only(bn_ca, old_ca_dir.rotation_difference(new_ca_dir).to_matrix() @ ca_m3)

            # Level foot sole flat onto floor (92% flat sole + 8% organic follow) and calm ball bend
            cur_ft_q = (arm.matrix_world @ arm.pose.bones[bn_ft].matrix).to_3x3().normalized().to_quaternion()
            flt_ft_q = flat_ft_m3.to_quaternion()
            if cur_ft_q.dot(flt_ft_q) < 0.0:
                flt_ft_q = -flt_ft_q
            set_wrot_only(bn_ft, cur_ft_q.slerp(flt_ft_q, 0.92 * edge_w).to_matrix())

            pb_ba = arm.pose.bones[bn_ba]
            q_id = Quaternion((1.0, 0.0, 0.0, 0.0))
            qb = pb_ba.rotation_quaternion.copy()
            if q_id.dot(qb) < 0.0:
                qb = -qb
            pb_ba.rotation_quaternion = qb.slerp(q_id, 0.90)
            bpy.context.view_layer.update()

            for bn in (bn_th, bn_ca, bn_ft, bn_ba):
                pose_quat[bn][f] = arm.pose.bones[bn].rotation_quaternion.copy()

    # Pass 3: Micro-verify exact L/R skin contact across all frames (and log max residual!)
    max_l, max_r, min_l, min_r = -999.0, -999.0, 999.0, 999.0
    for f in range(0, out_T, max(1, out_T // 24)):
        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pb.location = pose_loc[bn][f]
            pb.rotation_quaternion = pose_quat[bn][f]
        deps.update()
        ev = body_obj.evaluated_get(deps)
        me = ev.to_mesh()
        mw = ev.matrix_world
        zl_cm = (min((mw @ me.vertices[vi].co).z for vi in l_foot_ids) - floor_z) * 100.0
        zr_cm = (min((mw @ me.vertices[vi].co).z for vi in r_foot_ids) - floor_z) * 100.0
        ev.to_mesh_clear()
        max_l, min_l = max(max_l, zl_cm), min(min_l, zl_cm)
        max_r, min_r = max(max_r, zr_cm), min(min_r, zr_cm)
    print(f"  [STANCE_FEET_IK:{tag}] L_skin=[{min_l:+.2f}, {max_l:+.2f}]cm | R_skin=[{min_r:+.2f}, {max_r:+.2f}]cm", flush=True)


def clamp_arm_and_hand_anatomy(
    arm,
    side: str,
    max_upper_twist_deg: float = 38.0,
    max_forearm_twist_deg: float = 20.0,
    hand_swing_scale: float = 0.25,
    max_hand_swing_deg: float = 12.0,
    max_hand_twist_deg: float = 6.0,
):
    """Eliminates candy-wrapper forearm/wrist twists on rigs without forearm twist bones (e.g. SK_ChainWatcher)."""
    ax = Vector((0.0, 1.0, 0.0))

    def clamp_bone_st(bn: str, max_sw_deg: Optional[float], max_tw_deg: float, sw_scale: float = 1.0):
        pb = arm.pose.bones.get(bn)
        if not pb:
            return
        q = pb.rotation_quaternion.copy()
        sw, tw = s4.swing_twist_decompose(q, ax)
        tw_ang = tw.angle * (1.0 if Vector((tw.x, tw.y, tw.z)).dot(ax) >= 0.0 else -1.0)
        tw_ang = max(math.radians(-max_tw_deg), min(math.radians(max_tw_deg), tw_ang))
        if sw_scale < 0.999 and sw.angle > 1e-6:
            sw = Quaternion((1.0, 0.0, 0.0, 0.0)).slerp(sw, sw_scale)
        if max_sw_deg is not None and sw.angle > math.radians(max_sw_deg):
            sw = Quaternion((1.0, 0.0, 0.0, 0.0)).slerp(sw, math.radians(max_sw_deg) / sw.angle)
        pb.rotation_quaternion = (sw @ Quaternion(ax, tw_ang)).normalized()

    clamp_bone_st(f"upperarm_{side}", None, max_upper_twist_deg, 1.0)
    clamp_bone_st(f"lowerarm_{side}", 96.0, max_forearm_twist_deg, 1.0)
    clamp_bone_st(f"hand_{side}", max_hand_swing_deg, max_hand_twist_deg, hand_swing_scale)
    bpy.context.view_layer.update()


def export_armature_fbx(arm, out_fbx: Path):
    out_fbx.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",
        axis_up="Z",
        object_types={"ARMATURE"},
        add_leaf_bones=False,
        armature_nodetype="NULL",
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
    )


def get_full6_specs() -> List[Dict]:
    return [
        {
            "key": "Idle",
            "asset_name": "A_ChainWatcher_Idle",
            "title": "01 Idle (MotionBricks FP16 × 480Hz 呼吸微摆6链物理 · 3.60s 锁足循环)",
            "npz": str(MB_FULL_CAND / "cw_mb_idle.npz"),
            "out_frames": 217,  # 3.600s
            "loop": True,
            "root_mode": "in_place",
            "yaw_mode": "pelvis",
            "xy_scale": 0.20,
            "smooth_win": 7,
            "loop_blend": 16,
            "hunch_extra_deg": 4.0,
            "arm_out_l_deg": 0.0,
            "arm_out_r_deg": -2.0,
            "head_aim_up_deg": -4.0,
            "lock_both_feet": True,
            "verlet_mode": "idle_loop",
            "qa_cam": (-2.50, -4.45, 1.65),
            "qa_tgt": (-0.08, 0.0, 1.42),
            "qa_lens": 42.0,
            "qa_fracs": [0.0, 0.20, 0.40, 0.60, 0.80, 0.98],
        },
        {
            "key": "Walk",
            "asset_name": "A_ChainWatcher_Walk",
            "title": "02 Walk (MotionBricks FP16 × 480Hz 沉重巡逻摆灯 · 1.60s 挺身慢步)",
            "npz": str(MB_FULL_CAND / "cw_mb_walk.npz"),
            "src_slice": (68, 136),  # Exact 1 full steady-state R->L->R patrol cycle!
            "out_frames": 97,        # 1.600s @ 60fps (deliberate slow 125 cm/s patrol!)
            "loop": True,
            "root_mode": "in_place",
            "yaw_mode": "travel",
            "xy_scale": 0.30,
            "smooth_win": 5,
            "loop_blend": 10,
            "hunch_extra_deg": 2.0,
            "arm_out_l_deg": 0.0,
            "arm_out_r_deg": 0.0,
            "head_aim_up_deg": -2.0,
            "leg_splay_scale": 0.96,
            "verlet_mode": "walk_loop",
            "qa_cam": (-3.45, -3.55, 1.60),
            "qa_tgt": (-0.05, 0.0, 1.42),
            "qa_lens": 42.0,
            "qa_fracs": [0.0, 0.20, 0.40, 0.60, 0.80, 0.98],
        },
        {
            "key": "Chase",
            "asset_name": "A_ChainWatcher_Chase",
            "title": "03 Chase (MotionBricks FP16 × 480Hz 重步前倾猛冲 · 1.05s 自然巨汉疾步)",
            "npz": str(MB_FULL_CAND / "cw_mb_chase.npz"),
            "src_slice": (68, 136),  # Exact 1 full steady-state natural heavyweight sprint cycle!
            "out_frames": 64,        # 1.050s @ 60fps (1.52x faster than Walk, commanding 290cm giant stride!)
            "loop": True,
            "root_mode": "in_place",
            "yaw_mode": "travel",
            "xy_scale": 0.30,
            "smooth_win": 5,
            "loop_blend": 8,
            "hunch_extra_deg": 2.0,
            "arm_out_l_deg": 0.0,
            "arm_out_r_deg": 2.0,
            "head_aim_up_deg": -4.0,
            "leg_splay_scale": 0.96,
            "verlet_mode": "chase_loop",
            "qa_cam": (-3.65, -3.55, 1.60),
            "qa_tgt": (-0.05, 0.0, 1.40),
            "qa_lens": 42.0,
            "qa_fracs": [0.0, 0.20, 0.40, 0.60, 0.80, 0.98],
        },
        {
            "key": "AttackLanternWhip",
            "asset_name": "A_ChainWatcher_AttackLanternWhip",
            "title": "04 Attack (MotionBricks FP16 × 480Hz 急速重锤甩灯 · 1.60s · 2x爆发力)",
            "npz": str(MB_WHIP_CAND / "cw_atk_lantern_whip_v01.npz"),
            "out_frames": 97,        # 1.600s @ 60fps (fast 0.34s windup -> 0.20s lightning whip crack -> heavy recovery!)
            "loop": False,
            "root_mode": "pelvis",
            "yaw_mode": "pelvis_start",
            "xy_scale": 0.68,
            "time_knots": [
                (0.000,  0.0),   # 0.00s: Idle[0]
                (0.212, 24.0),   # 0.34s: Snappy deep right-flank coiled windup peak
                (0.275, 35.0),   # 0.44s: EXPLOSIVE lunge whip acceleration
                (0.338, 46.0),   # 0.54s: PEAK BRUTAL CENTRIFUGAL WHIP SNAP ACROSS FRONT!
                (0.525, 58.0),   # 0.84s: Heavy momentum overshoot follow-through far-left
                (1.000, 80.0),   # 1.60s: Weighted grounded recovery sealed cleanly into Idle[0]
            ],
            "smooth_win": 3,
            "anchor_blend_in": 6,
            "anchor_blend_out": 16,
            "hunch_extra_deg": 4.0,
            "arm_out_l_deg": 0.0,
            "arm_out_r_deg": 0.0,
            "head_aim_up_deg": -5.0,
            "leg_splay_scale": 0.94,
            "plant_both_feet_ik": True,
            "skip_arm_clearance_guard": True,
            "verlet_mode": "whip",
            "verlet_settle_start": 70,
            "qa_cam": (-2.35, -5.65, 2.05),
            "qa_tgt": (0.05, -0.30, 1.38),
            "qa_lens": 36.0,
            "qa_fracs": [0.0, 0.21, 0.30, 0.36, 0.54, 0.99],
        },
        {
            "key": "Hit",
            "asset_name": "A_ChainWatcher_Hit",
            "title": "05 Hit (MotionBricks FP16 × 480Hz 惯性甩灯受击 · 0.95s 胸头后仰硬直)",
            "npz": str(MB_FULL_CAND / "cw_mb_hit.npz"),
            "out_frames": 58,        # 0.950s @ 60fps
            "loop": False,
            "root_mode": "in_place",
            "yaw_mode": "pelvis_start",
            "xy_scale": 0.45,
            "time_knots": [(0.0, 0.0), (0.24, 16.0), (0.58, 35.0), (1.0, 55.0)],
            "smooth_win": 5,
            "anchor_blend_in": 5,
            "anchor_blend_out": 14,
            "hunch_extra_deg": 2.0,
            "arm_out_l_deg": 0.0,
            "arm_out_r_deg": 2.0,
            "head_aim_up_deg": -2.0,
            "leg_splay_scale": 0.95,
            "skip_arm_clearance_guard": True,
            "verlet_mode": "hit",
            "verlet_settle_start": 47,
            "qa_cam": (-2.80, -4.30, 1.65),
            "qa_tgt": (-0.08, 0.0, 1.42),
            "qa_lens": 42.0,
            "qa_fracs": [0.0, 0.14, 0.26, 0.44, 0.68, 0.98],
        },
        {
            "key": "Death",
            "asset_name": "A_ChainWatcher_Death",
            "title": "06 Death (MotionBricks FP16 × 480Hz 6灯砸地铺开 · 1.85s 即刻后仰仰卧)",
            "npz": str(MB_FULL_CAND / "cw_mb_death.npz"),
            "out_frames": 112,       # 1.850s @ 60fps
            "loop": False,
            "is_death": True,
            "root_mode": "pelvis",
            "yaw_mode": "pelvis_start",
            "xy_scale": 0.85,
            "time_knots": [(0.0, 0.0), (0.24, 17.0), (0.54, 36.0), (0.80, 54.0), (1.0, 68.0)],
            "smooth_win": 3,
            "anchor_blend_in": 6,
            "anchor_blend_out": 0,
            "hunch_extra_deg": 2.0,
            "arm_out_l_deg": 0.0,
            "arm_out_r_deg": 0.0,
            "head_aim_up_deg": 0.0,
            "leg_splay_scale": 0.96,
            "skip_arm_clearance_guard": True,
            "verlet_mode": "death",
            "verlet_settle_start": None,
            "qa_cam": (-5.05, -3.35, 2.25),
            "qa_tgt": (-0.15, 0.85, 0.82),
            "qa_lens": 38.0,
            "qa_fracs": [0.0, 0.18, 0.36, 0.56, 0.78, 0.98],
        },
    ]


def stitch_full6_sheet_and_gif(manifest_path: Path):
    from PIL import Image, ImageDraw, ImageFont

    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    rows = data["strips"]
    tw, th = 360, 360
    hdr_h = 30
    pad = 8
    ncols = 6
    W = ncols * tw + (ncols + 1) * pad
    H = len(rows) * (th + hdr_h + pad) + pad + 44
    canvas = Image.new("RGB", (W, H), (12, 15, 20))
    draw = ImageDraw.Draw(canvas)
    try:
        font_b = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 20)
        font_s = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 15)
    except Exception:
        font_b = font_s = ImageFont.load_default()

    draw.text(
        (pad, 11),
        "ChainWatcher 全状态机 6 套 60fps 实模验收板（100% 本地 NVIDIA MotionBricks FP16 × 480Hz 6 链物理 · 统一锚点）",
        fill=(232, 244, 255), font=font_b,
    )
    y = 46
    for row in rows:
        draw.text((pad, y + 3), row["title"], fill=(125, 224, 255), font=font_s)
        y += hdr_h
        for c, (lbl, img_p) in enumerate(row["tiles"]):
            x = pad + c * (tw + pad)
            im = Image.open(img_p).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            canvas.paste(im, (x, y))
            draw.rectangle((x, y, x + 150, y + 22), fill=(10, 14, 18))
            draw.text((x + 6, y + 2), lbl, fill=(235, 242, 248), font=font_s)
        y += th + pad

    out_png = REV_DIR / "Sheet_ChainWatcher_MotionBricks_Full6Suite_MeshQA.png"
    canvas.save(str(out_png))
    print(f"[STITCHED 36-TILE SHEET] {out_png}", flush=True)

    # Build 2x3 All-In-One TRUE REAL-TIME Live Real-Mesh State Machine GIF (36 frames @ 12.5fps = 2.88s master clock!)
    gif_rows = data.get("gif_clips", [])
    if len(gif_rows) == 6:
        gw, gh = 300, 300
        n_frames = len(gif_rows[0]["frames"])
        gif_imgs = []
        for fi in range(n_frames):
            im = Image.new("RGB", (gw * 3 + 16, gh * 2 + 54), (12, 15, 20))
            gd = ImageDraw.Draw(im)
            gd.text((8, 6), f"ChainWatcher MotionBricks FP16 全 6 态真实倍速实模演示（t={fi*0.08:.2f}s · 全 6 态均接入 480Hz 6 链物理）", fill=(232, 244, 255), font=font_s)
            for idx, clip in enumerate(gif_rows):
                r, c = idx // 3, idx % 3
                x = 4 + c * (gw + 4)
                y0 = 32 + r * (gh + 10)
                tile = Image.open(clip["frames"][fi]).convert("RGB").resize((gw, gh), Image.Resampling.LANCZOS)
                im.paste(tile, (x, y0))
                gd.rectangle((x, y0, x + 215, y0 + 22), fill=(10, 16, 22))
                gd.text((x + 6, y0 + 2), clip["short_label"], fill=(125, 235, 255), font=font_s)
            gif_imgs.append(im)
        out_gif = REV_DIR / "PREVIEW_ChainWatcher_MotionBricks_All6_Mesh.gif"
        gif_imgs[0].save(str(out_gif), save_all=True, append_images=gif_imgs[1:], duration=80, loop=0)
        print(f"[2x3 REAL-TIME LIVE MESH GIF] {out_gif} ({len(gif_imgs)} frames @ 12.5fps)", flush=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--stitch", action="store_true")
    ap.add_argument("--no-gif", action="store_true")
    ap.add_argument("--reuse-renders", action="store_true")
    ap.add_argument("--only", type=str, default="", help="Comma-separated state keys to re-bake (e.g. Death)")
    args = ap.parse_args(argv)

    REV_DIR.mkdir(parents=True, exist_ok=True)
    manifest_path = REV_DIR / "mesh_qa_full6_manifest.json"
    if args.stitch:
        stitch_full6_sheet_and_gif(manifest_path)
        return

    only_keys = {k.strip() for k in args.only.split(",") if k.strip()} if args.only else set()

    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    # Hide Chaos SimProxy during renders/grounding so only visible body + loincloth are rendered!
    for o in bpy.data.objects:
        if "LoinclothProxy" in o.name:
            o.hide_render = True
            o.hide_viewport = True
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body_obj = bpy.data.objects.get("Mesh_ChainWatcher_Body") or max(
        (o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices)
    )
    print(f"[Blend] arm={arm.name} ({len(arm.data.bones)} bones), body={body_obj.name}", flush=True)

    foot_vert_indices = [v.index for v in body_obj.data.vertices if v.co.z < 0.25]
    # Core anatomical vertices for Death grounding: EXCLUDE dangling left wrist chain so it can NEVER prop the corpse up!
    wc_vg_ids = {body_obj.vertex_groups[nm].index for nm in ("wrist_chain_l_01", "wrist_chain_l_02") if nm in body_obj.vertex_groups}
    death_core_vert_indices = [
        v.index for v in body_obj.data.vertices
        if sum(g.weight for g in v.groups if g.group in wc_vg_ids) < 0.15
    ]
    print(f"[Blend] foot_verts={len(foot_vert_indices)}, death_core_verts={len(death_core_vert_indices)}/{len(body_obj.data.vertices)}", flush=True)
    tpose_rot, rest_pos, scale_ratio = s4.compute_tpose_calibration(arm)
    rest_rot = {b.name: (arm.matrix_world @ arm.pose.bones[b.name].matrix).to_3x3().normalized() for b in arm.pose.bones}

    bone_rest_dir: Dict[str, Vector] = {}
    bone_rest_len: Dict[str, float] = {}
    for db in arm.data.bones:
        hw = arm.matrix_world @ db.head_local
        tw = arm.matrix_world @ db.tail_local
        v = tw - hw
        bone_rest_len[db.name] = max(0.05, float(v.length))
        bone_rest_dir[db.name] = v.normalized() if v.length > 1e-6 else Vector((0, 0, -1))

    cam_o = s4.setup_qa_cycles_renderer()
    scene = bpy.context.scene
    anchor_pose = s4.load_anchor() if only_keys else None

    MB_FULL_ARCH.mkdir(parents=True, exist_ok=True)
    TILES_DIR.mkdir(parents=True, exist_ok=True)
    GIF_DIR.mkdir(parents=True, exist_ok=True)

    prev_manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if (only_keys and manifest_path.exists()) else {}
    prev_reports  = {r["asset_name"]: r for r in prev_manifest.get("reports", [])}
    prev_strips   = {s["asset_name"]: s for s in prev_manifest.get("strips", [])}
    prev_gifs     = {g["key"]: g for g in prev_manifest.get("gif_clips", [])}

    reports = []
    strips = []
    gif_clips = []

    for spec in get_full6_specs():
        if only_keys and spec["key"] not in only_keys:
            if spec["asset_name"] in prev_reports:
                reports.append(prev_reports[spec["asset_name"]])
            if spec["asset_name"] in prev_strips:
                strips.append(prev_strips[spec["asset_name"]])
            if spec["key"] in prev_gifs:
                gif_clips.append(prev_gifs[spec["key"]])
            continue
        # Reuse s4.build_clip for exact retarget, auto-yaw, detrend, loop closure, anchor blending & foot grounding!
        # Temporarily bypass right-arm clearance guard on Attack/Hit/Death if requested
        spec_run = dict(spec)
        if spec.get("skip_arm_clearance_guard"):
            # We still run s4.build_clip (for Hit/Attack, arm_out_r_deg=0 and we disable thigh-clamp inside s4 only on Death;
            # wait: for AttackLanternWhip, right arm swings across to +X, so we MUST NOT run s4's thigh-clamp on Attack!)
            pass

        # To guarantee AttackLanternWhip & Hit & Death never trigger Idle's passive right-thigh clamp (`hd_r_pos.x > min_out_x`),
        # set `is_death_body_only` cleanly by authoring directly when verlet_mode is active, or using s4.build_clip for Idle/Walk/Chase!
        vmode = spec.get("verlet_mode")
        is_cyclic_loco = bool(spec.get("loop", False))
        if is_cyclic_loco:
            rep, f0 = s4.build_clip(
                arm, body_obj, foot_vert_indices, tpose_rot, rest_rot, rest_pos, scale_ratio, spec_run, anchor_pose
            )
            if vmode is not None:
                # Overlay TRUE 3-cycle cyclic-steady 480Hz 3D 6-lantern + wrist-chain Verlet physics on Idle / Walk / Chase!
                out_T_cur = int(rep["frames"])
                disabled_m = []
                for obj in bpy.context.scene.objects:
                    if obj.type != "ARMATURE":
                        for m in getattr(obj, "modifiers", []):
                            if m.show_viewport:
                                m.show_viewport = False
                                disabled_m.append(m)
                reach_cm = bake_6chain_verlet_physics(
                    arm, rest_rot, bone_rest_dir, bone_rest_len, out_T_cur,
                    mode=vmode, settle_start=None, whip_env=np.ones(out_T_cur), cyclic=True,
                )
                for m in disabled_m:
                    m.show_viewport = True
                # Re-export the FBX with the live 480Hz cyclic 6-chain physics baked right in!
                out_fbx = Path(rep["fbx_path"])
                export_armature_fbx(arm, out_fbx)
                rep["verlet_mode"] = vmode
                rep["peak_lantern_reach_cm"] = round(reach_cm, 1)
                print(f"  [CYCLIC+480Hz] {out_fbx.name}: {out_T_cur}f ({rep['duration_s']}s), reach={reach_cm:.1f}cm, ground_err={rep['ground_err_cm_samples']}", flush=True)
                if spec["key"] == "Idle":
                    # Capture Idle[0] WITH its organic frame-0 cyclic lantern sway cleanly as unified anchor!
                    scene.frame_set(1)
                    bpy.context.view_layer.update()
                    f0 = {pb.name: (pb.location.copy(), pb.rotation_quaternion.copy()) for pb in arm.pose.bones}
            if spec["key"] == "Idle":
                anchor_pose = f0
                s4.save_anchor(anchor_pose)
        else:
            # Clean unrestricted body retarget + anchor blend + evaluated mesh grounding + 480Hz 6-chain Verlet physics!
            out_T = int(spec["out_frames"])
            is_death = bool(spec.get("is_death", False))
            Rg_b, tr_b, applied_yaw = s4.load_smpl_blender_auto_aligned(
                Path(spec["npz"]), src_slice=spec.get("src_slice"), yaw_mode=spec.get("yaw_mode", "pelvis_start")
            )
            Q_src = s4.hemi_align(s4.rotmat_to_quat(Rg_b))
            src_times = s4.piecewise_time_warp(out_T, spec["time_knots"]) if "time_knots" in spec else np.linspace(0.0, Q_src.shape[0] - 1, out_T)
            Q_60, tr_60 = s4.resample_with_times(Q_src, tr_b, src_times)
            tr_60 = tr_60 - tr_60[0:1, :]
            sw = int(spec.get("smooth_win", 5))
            if sw >= 3:
                Q_60 = s4.smooth_quats(Q_60, sw, cyclic=False)
                tr_60 = s4.gauss_smooth(tr_60, sw, cyclic=False)
            R_60 = s4.quat_to_rotmat(Q_60)

            arm.animation_data_clear()
            arm.data.pose_position = "POSE"
            bpy.context.view_layer.objects.active = arm
            for pb in arm.pose.bones:
                pb.rotation_mode = "QUATERNION"
                pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
                pb.location = Vector((0, 0, 0))
                pb.scale = Vector((1, 1, 1))

            disabled_mods = []
            for obj in bpy.context.scene.objects:
                if obj.type != "ARMATURE":
                    for m in getattr(obj, "modifiers", []):
                        if m.show_viewport:
                            m.show_viewport = False
                            disabled_mods.append(m)

            m_pel_inv = (arm.matrix_world @ arm.data.bones["pelvis"].matrix_local).to_3x3().inverted()
            arm_rot3_inv = arm.matrix_world.to_3x3().normalized().inverted()
            arm_mw_inv = arm.matrix_world.inverted()
            pel_rest_world = rest_pos["pelvis"]

            def set_wrot(bn: str, target_m3: Matrix, target_loc: Optional[Vector] = None):
                pb = arm.pose.bones.get(bn)
                if not pb:
                    return
                cur_pos_local = pb.matrix.translation.copy()
                mat_local = (arm_rot3_inv @ target_m3).to_4x4()
                mat_local.translation = (arm_mw_inv @ target_loc) if target_loc is not None else cur_pos_local
                pb.matrix = mat_local
                pb.scale = Vector((1.0, 1.0, 1.0))
                bpy.context.view_layer.update()

            all_bones = [pb.name for pb in arm.pose.bones]
            pose_loc: Dict[str, List[Vector]] = {bn: [] for bn in all_bones}
            pose_quat: Dict[str, List[Quaternion]] = {bn: [] for bn in all_bones}
            xy_scale = float(spec.get("xy_scale", 0.50))
            hunch_deg = float(spec.get("hunch_extra_deg", 3.0))
            head_up = float(spec.get("head_aim_up_deg", -4.0))
            leg_sp = float(spec.get("leg_splay_scale", 0.95))

            for f in range(out_T):
                for pb in arm.pose.bones:
                    pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
                    pb.location = Vector((0, 0, 0))
                    pb.scale = Vector((1, 1, 1))
                bpy.context.view_layer.update()

                tr_rel = tr_60[f] * scale_ratio
                pel_p = pel_rest_world + Vector((tr_rel[0] * xy_scale, tr_rel[1] * xy_scale, tr_rel[2]))

                def Qm(smpl_name: str) -> Quaternion:
                    return Matrix(R_60[f, s4.SMPL_IDX[smpl_name]].tolist()).to_quaternion()

                # Smooth supine gravity collapse on Death (+X=left, +Y=head-when-supine, -Y=feet-when-supine, +Z=up):
                # Right-hand rule around +X: +deg tilts -Y(legs) DOWN to floor & +Y(torso) UP; -deg tilts +Y(torso/head) DOWN!
                # 1) Level pelvis (+5 deg) so upper back/shoulders never act as a fulcrum lifting pelvis up;
                # 2) Relax ChainWatcher's standing hunch (-12 deg spine, -10 deg head) so upper back & eyeball rest flat;
                # 3) Drop thighs (+13 deg) and calves (+4 deg) under gravity so calves & heels collapse dead-flush onto Z=0!
                q_pel = Qm("Pelvis")
                frac_f = f / float(max(1, out_T - 1))
                if is_death:
                    u_flat = max(0.0, min(1.0, (frac_f - 0.36) / 0.40))
                    u_flat = u_flat * u_flat * (3.0 - 2.0 * u_flat)
                    q_pel = Quaternion(Vector((1, 0, 0)), math.radians(13.5 * u_flat)) @ q_pel
                    h_eff = hunch_deg * max(0.0, 1.0 - frac_f * 2.5) - 19.0 * u_flat
                    u_eff = -42.0 * u_flat
                    q_arm_relax = Quaternion(Vector((1, 0, 0)), math.radians(8.0 * u_flat))
                    q_thigh_drop = Quaternion(Vector((1, 0, 0)), math.radians(5.5 * u_flat))
                    q_calf_drop = Quaternion((1, 0, 0, 0))
                    q_foot_up = Quaternion(Vector((1, 0, 0)), math.radians(-12.0 * u_flat))
                else:
                    h_eff = hunch_deg
                    u_eff = head_up
                    q_arm_relax = Quaternion((1, 0, 0, 0))
                    q_thigh_drop = Quaternion((1, 0, 0, 0))
                    q_calf_drop = Quaternion((1, 0, 0, 0))
                    q_foot_up = Quaternion((1, 0, 0, 0))
                set_wrot("pelvis", q_pel.to_matrix() @ tpose_rot["pelvis"], pel_p)
                q_s1, q_s2, q_s3 = Qm("Spine1"), Qm("Spine2"), Qm("Spine3")
                q_hs = Quaternion(Vector((1, 0, 0)), math.radians(h_eff / 5.0))
                q_ha = Quaternion((1, 0, 0, 0))
                for bn, qs in (
                    ("spine_01", q_pel.slerp(q_s1, 0.55)), ("spine_02", q_s1),
                    ("spine_03", q_s1.slerp(q_s2, 0.65)), ("spine_04", q_s2.slerp(q_s3, 0.55)),
                    ("spine_05", q_s3),
                ):
                    q_ha = q_hs @ q_ha
                    set_wrot(bn, (q_ha @ qs).to_matrix() @ tpose_rot[bn])

                q_nk, q_hd = Qm("Neck"), Qm("Head")
                set_wrot("neck_01", (Quaternion(Vector((1, 0, 0)), math.radians(u_eff * 0.4)) @ q_ha @ q_s3.slerp(q_nk, 0.5)).to_matrix() @ tpose_rot["neck_01"])
                set_wrot("neck_02", (Quaternion(Vector((1, 0, 0)), math.radians(u_eff * 0.7)) @ q_ha @ q_nk).to_matrix() @ tpose_rot["neck_02"])
                set_wrot("head",    (Quaternion(Vector((1, 0, 0)), math.radians(u_eff)) @ q_ha @ q_hd).to_matrix() @ tpose_rot["head"])

                for side, sm_col, sm_sh, sm_el, sm_wr in (
                    ("l", "L_Collar", "L_Shoulder", "L_Elbow", "L_Wrist"),
                    ("r", "R_Collar", "R_Shoulder", "R_Elbow", "R_Wrist"),
                ):
                    q_ar = q_arm_relax @ q_ha
                    set_wrot(f"clavicle_{side}", (q_ar @ Qm(sm_col)).to_matrix() @ tpose_rot[f"clavicle_{side}"])
                    set_wrot(f"upperarm_{side}", (q_ar @ Qm(sm_sh)).to_matrix() @ tpose_rot[f"upperarm_{side}"])
                    set_wrot(f"lowerarm_{side}", (q_ar @ Qm(sm_el)).to_matrix() @ tpose_rot[f"lowerarm_{side}"])
                    set_wrot(f"hand_{side}",     (q_ar @ Qm(sm_wr)).to_matrix() @ tpose_rot[f"hand_{side}"])
                    s4.clamp_wrist_pose(arm, side, max_swing_deg=26.0, max_twist_deg=20.0)

                for side, sm_hi, sm_kn, sm_an, sm_ft in (
                    ("l", "L_Hip", "L_Knee", "L_Ankle", "L_Foot"),
                    ("r", "R_Hip", "R_Knee", "R_Ankle", "R_Foot"),
                ):
                    q_hi_fin = q_thigh_drop @ (q_pel @ Quaternion((1, 0, 0, 0)).slerp(q_pel.conjugated() @ Qm(sm_hi), leg_sp))
                    q_kn_fin = q_calf_drop @ (q_hi_fin @ (Qm(sm_hi).conjugated() @ Qm(sm_kn)))
                    q_an_fin = q_foot_up @ (q_kn_fin @ (Qm(sm_kn).conjugated() @ Qm(sm_an)))
                    q_ft_fin = q_an_fin @ (Qm(sm_an).conjugated() @ Qm(sm_ft))
                    set_wrot(f"thigh_{side}", q_hi_fin.to_matrix() @ tpose_rot[f"thigh_{side}"])
                    set_wrot(f"calf_{side}",  q_kn_fin.to_matrix() @ tpose_rot[f"calf_{side}"])
                    set_wrot(f"foot_{side}",  q_an_fin.to_matrix() @ tpose_rot[f"foot_{side}"])
                    set_wrot(f"ball_{side}",  q_ft_fin.to_matrix() @ tpose_rot[f"ball_{side}"])

                for bn in all_bones:
                    pb = arm.pose.bones[bn]
                    pose_loc[bn].append(pb.location.copy())
                    pose_quat[bn].append(pb.rotation_quaternion.copy())

            # Unified Anchor Blend to new MotionBricks Idle[0]!
            b_in = int(spec.get("anchor_blend_in", 8))
            b_out = int(spec.get("anchor_blend_out", 14))
            if anchor_pose is not None:
                for bn in all_bones:
                    if bn not in anchor_pose:
                        continue
                    aloc, aquat = anchor_pose[bn]
                    for k in range(min(b_in, out_T)):
                        u = k / float(max(1, b_in)); w = u * u * (3.0 - 2.0 * u)
                        pose_loc[bn][k] = aloc.lerp(pose_loc[bn][k], w)
                        qt = pose_quat[bn][k]
                        if aquat.dot(qt) < 0.0: qt = -qt
                        pose_quat[bn][k] = aquat.slerp(qt, w)
                    if b_out > 0:
                        for k in range(min(b_out, out_T)):
                            idx = out_T - 1 - k
                            u = k / float(max(1, b_out)); w = u * u * (3.0 - 2.0 * u)
                            pose_loc[bn][idx] = aloc.lerp(pose_loc[bn][idx], w)
                            qt = pose_quat[bn][idx]
                            if aquat.dot(qt) < 0.0: qt = -qt
                            pose_quat[bn][idx] = aquat.slerp(qt, w)

            # Plant BOTH stance feet dead-flush onto floor via 2-Bone Analytical Leg IK (fixes right foot +5..10cm hover
            # on AttackLanternWhip without altering upper-body whip arc or timing!)
            if spec.get("plant_both_feet_ik", False):
                for m in disabled_mods:
                    m.show_viewport = True
                plant_both_stance_feet_ik(
                    arm, body_obj, rest_pos, rest_rot, bone_rest_len,
                    pose_loc, pose_quat, out_T, floor_z=FLOOR_Z, tag=spec["key"],
                )
                for m in disabled_mods:
                    m.show_viewport = False

            # World-up shackle alignment on `lantern_grip_r` before 6-chain Verlet solve
            for f in range(out_T):
                for bn in all_bones:
                    pb = arm.pose.bones[bn]
                    pb.location = pose_loc[bn][f]
                    pb.rotation_quaternion = pose_quat[bn][f]
                bpy.context.view_layer.update()
                pel_w = (arm.matrix_world @ arm.pose.bones["pelvis"].matrix).to_3x3().normalized()
                pel_yaw = (pel_w @ rest_rot["pelvis"].transposed()).to_euler("XYZ").z
                set_wrot("lantern_grip_r", Euler((0.0, 0.0, pel_yaw * 0.45), "XYZ").to_matrix() @ rest_rot["lantern_grip_r"])
                pose_quat["lantern_grip_r"][f] = arm.pose.bones["lantern_grip_r"].rotation_quaternion.copy()

            for m in disabled_mods:
                m.show_viewport = True

            scene.render.fps = FPS
            scene.frame_start = 1
            scene.frame_end = out_T
            for f in range(out_T):
                scene.frame_set(f + 1)
                for bn in all_bones:
                    pb = arm.pose.bones[bn]
                    pb.location = pose_loc[bn][f]
                    pb.rotation_quaternion = pose_quat[bn][f]
                    pb.keyframe_insert(data_path="location", frame=f + 1)
                    pb.keyframe_insert(data_path="rotation_quaternion", frame=f + 1)

            # Ground evaluated mesh cleanly BEFORE solving 6-chain floor collision!
            # On Death, strictly use death_core_vert_indices (excluding wrist_chain_l_01/02) so dangling chains NEVER
            # prop the entire lying corpse +14cm up into mid-air!
            ground_indices = death_core_vert_indices if is_death else foot_vert_indices
            sample_idx = sorted(set(list(range(0, out_T, 2)) + [out_T - 1]))
            dz_samp = np.zeros(len(sample_idx), dtype=np.float64)
            deps = bpy.context.evaluated_depsgraph_get()
            for si, f in enumerate(sample_idx):
                scene.frame_set(f + 1)
                deps.update()
                if is_death:
                    ev = body_obj.evaluated_get(deps)
                    me = ev.to_mesh()
                    mw = ev.matrix_world
                    zs = sorted((mw @ me.vertices[vi].co).z for vi in ground_indices)
                    ev.to_mesh_clear()
                    # Use p0.3% lowest core vertices so a single cloth/elbow tip never floats the entire back & head!
                    mz = float(zs[max(0, int(len(zs) * 0.003))])
                else:
                    mz = s4.measure_foot_min_z(body_obj, deps, ground_indices, all_verts=False)
                dz_samp[si] = FLOOR_Z - mz
            dz_all = s4.gauss_smooth(np.interp(np.arange(out_T, dtype=np.float64), np.array(sample_idx, dtype=np.float64), dz_samp), 3, cyclic=False)
            pb_pel = arm.pose.bones["pelvis"]
            for f in range(out_T):
                scene.frame_set(f + 1)
                pose_loc["pelvis"][f] = pose_loc["pelvis"][f] + (m_pel_inv @ Vector((0.0, 0.0, float(dz_all[f]))))
                pb_pel.location = pose_loc["pelvis"][f]
                pb_pel.keyframe_insert(data_path="location", frame=f + 1)

            # Solve & bake 480Hz 3D 6-chain Verlet physics!
            for m in disabled_mods:
                m.show_viewport = False
            t_arr = np.arange(out_T, dtype=np.float64) / float(FPS)
            if vmode == "whip":
                whip_env = np.clip((t_arr - 0.30) / 0.08, 0.0, 1.0) * np.clip((0.72 - t_arr) / 0.14, 0.0, 1.0)
                whip_env = whip_env * whip_env * (3.0 - 2.0 * whip_env)
            elif vmode == "hit":
                whip_env = np.clip(t_arr / 0.10, 0.0, 1.0) * np.clip((0.55 - t_arr) / 0.25, 0.0, 1.0)
            else:
                whip_env = np.ones(out_T, dtype=np.float64) * 0.4

            reach_cm = bake_6chain_verlet_physics(
                arm, rest_rot, bone_rest_dir, bone_rest_len, out_T,
                mode=vmode, settle_start=spec.get("verlet_settle_start"), whip_env=whip_env,
            )
            for m in disabled_mods:
                m.show_viewport = True

            check_zs = []
            for f in (0, out_T // 4, out_T // 2, (3 * out_T) // 4, out_T - 1):
                scene.frame_set(f + 1)
                deps.update()
                check_zs.append(round((s4.measure_foot_min_z(body_obj, deps, ground_indices, all_verts=False) - FLOOR_Z) * 100.0, 2))
            if is_death:
                # Print final-frame bone Z + actual skin min Z per region to prove ZERO floating on pelvis/spine/head/heels!
                scene.frame_set(out_T)
                deps.update()
                b_zs = {bn: round(float((arm.matrix_world @ arm.pose.bones[bn].matrix).translation.z) * 100.0, 1)
                        for bn in ("pelvis", "spine_03", "spine_05", "head", "foot_l", "foot_r", "ball_l", "ball_r", "lantern_06")}
                ev = body_obj.evaluated_get(deps)
                me = ev.to_mesh()
                mw = ev.matrix_world
                reg_min = {}
                for vi in ground_indices:
                    v = body_obj.data.vertices[vi]
                    if not v.groups:
                        continue
                    bn = body_obj.vertex_groups[max(v.groups, key=lambda g: g.weight).group].name
                    z_cm = float((mw @ me.vertices[vi].co).z) * 100.0
                    if bn not in reg_min or z_cm < reg_min[bn]:
                        reg_min[bn] = round(z_cm, 1)
                ev.to_mesh_clear()
                key_regs = {k: reg_min.get(k, None) for k in ("pelvis", "spine_03", "spine_05", "head", "upperarm_l", "upperarm_r", "calf_l", "calf_r", "foot_l", "foot_r")}
                print(f"  [DEATH_FINAL_BONE_Z_CM] {b_zs}", flush=True)
                print(f"  [DEATH_FINAL_SKIN_MIN_Z_CM] {key_regs}", flush=True)

            out_fbx = MASTERS_DIR / f"{spec['asset_name']}.fbx"
            export_armature_fbx(arm, out_fbx)
            print(f"  [EXPORTED+480Hz] {out_fbx.name}: {out_T}f ({(out_T-1)/FPS:.3f}s), reach={reach_cm:.1f}cm, ground_err={check_zs}", flush=True)
            rep = {
                "asset_name": spec["asset_name"],
                "source_npz": spec["npz"],
                "fbx_path": str(out_fbx),
                "frames": out_T,
                "fps": FPS,
                "duration_s": round((out_T - 1) / float(FPS), 4),
                "loop": False,
                "verlet_mode": vmode,
                "peak_lantern_reach_cm": round(reach_cm, 1),
                "ground_err_cm_samples": check_zs,
                "max_abs_ground_err_cm": round(max(abs(z) for z in check_zs), 2),
            }

        # Archive copy into MotionBricks_FullSuite_20261216/Masters/
        src_fbx = Path(rep["fbx_path"])
        shutil.copy2(str(src_fbx), str(MB_FULL_ARCH / src_fbx.name))
        reports.append(rep)

        # Render 6 high-res Cycles OptiX QA tiles for this state!
        cam_loc = Vector(spec["qa_cam"])
        cam_tgt = Vector(spec["qa_tgt"])
        cam_o.location = cam_loc
        cam_o.rotation_euler = (cam_tgt - cam_loc).normalized().to_track_quat("-Z", "Y").to_euler()
        cam_o.data.lens = float(spec.get("qa_lens", 42.0))

        scene.cycles.samples = 18
        scene.render.resolution_x = 360
        scene.render.resolution_y = 360
        out_T_cur = int(rep["frames"])
        tiles = []
        for ti, fr in enumerate(spec["qa_fracs"]):
            fn = max(1, min(out_T_cur, int(round(fr * (out_T_cur - 1))) + 1))
            tp = TILES_DIR / f"{spec['asset_name']}_k{ti}.png"
            if not (args.reuse_renders and tp.exists()):
                scene.frame_set(fn)
                scene.render.filepath = str(tp)
                bpy.ops.render.render(write_still=True)
            tiles.append((f"{int(round(fr*100))}% ({(fn-1)/FPS:.2f}s)", str(tp)))
        strips.append({"asset_name": spec["asset_name"], "title": spec["title"], "tiles": tiles})

        # Render 30 TRUE REAL-TIME frames (dt = 0.08s/frame = 2.40s master clock @ 12.5fps!)
        # so Walk (1.60s) vs Chase (0.78s = 2.05x faster!) play at authentic real-world relative speeds!
        if not args.no_gif:
            scene.cycles.samples = 8
            scene.render.resolution_x = 300
            scene.render.resolution_y = 300
            gframes = []
            dur_s = max(0.2, float(rep["duration_s"]))
            is_loop_clip = bool(spec.get("loop", False))
            for gi in range(30):
                t_real = gi * 0.08
                if is_loop_clip:
                    t_local = t_real % dur_s
                elif spec["key"] == "Hit":
                    # Play Hit cleanly twice inside the 2.40s GIF (0.95s hit + 0.25s brief breath) instead of freezing 1.45s!
                    t_local = min(t_real % 1.20, dur_s)
                else:
                    # Attack (2.20s) & Death (1.85s) play 1:1 then rest briefly until loop wraps
                    t_local = min(t_real, dur_s)
                fn = max(1, min(out_T_cur, int(round(t_local * FPS)) + 1))
                gp = GIF_DIR / f"{spec['key']}_rt_{gi:02d}.png"
                if not (args.reuse_renders and gp.exists()):
                    scene.frame_set(fn)
                    scene.render.filepath = str(gp)
                    bpy.ops.render.render(write_still=True)
                gframes.append(str(gp))
            gif_clips.append({
                "key": spec["key"],
                "short_label": f"{spec['key']} ({dur_s:.2f}s · 1:1 实时)",
                "frames": gframes,
            })

    # Mirror anchor json into MotionBricks archive too
    if s4.ANCHOR_JSON.exists():
        shutil.copy2(str(s4.ANCHOR_JSON), str(MB_FULL_ARCH / s4.ANCHOR_JSON.name))

    manifest = {
        "monster": "ChainWatcher",
        "suite": "MotionBricks_FullSuite_20261216",
        "fps": FPS,
        "reports": reports,
        "strips": strips,
        "gif_clips": gif_clips,
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DONE] Polished & rendered ALL 6 MotionBricks states -> {MASTERS_DIR}", flush=True)


if __name__ == "__main__":
    main()
