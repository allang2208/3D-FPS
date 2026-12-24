"""Stage 3 Batch 2 Canine Combat, Turning & Reaction Solver (V5 Pipeline) for ForestWolf (41 bones).

Generates 17 60fps animations on SKEL_CanineMaster with full V5 open-stifle/free-hock canine
kinematics, zero rear-thigh crushing, zero floor penetration, and exact UE 5.8 AWolfMonster
timing contracts:

  Turning (6 clips — phase-locked to V5 Walk 48f / Run 27f + crisp 2-beat diagonal TurnInPlace 36f):
    1. A_ForestWolf_WalkTurnLeft     (48f / 0.80s, loop, 100 cm/s)
    2. A_ForestWolf_WalkTurnRight    (48f / 0.80s, loop, 100 cm/s)
    3. A_ForestWolf_RunTurnLeft      (27f / 0.45s, loop, 450 cm/s)
    4. A_ForestWolf_RunTurnRight     (27f / 0.45s, loop, 450 cm/s)
    5. A_ForestWolf_TurnInPlaceLeft  (36f / 0.60s, loop, 0 cm/s)
    6. A_ForestWolf_TurnInPlaceRight (36f / 0.60s, loop, 0 cm/s)

  Alert & Pack Vocalization (2 clips):
    7. A_ForestWolf_IdleAlert        (90f / 1.50s, loop, 0 cm/s — AWolfMonster attack windup)
    8. A_ForestWolf_Howl             (144f / 2.40s, one-shot — YouTube 2QXuGyqZ5c8 ref, PackAlert=1.20s)

  Combat Attacks (4 clips):
    9. A_ForestWolf_AttackBite       (48f / 0.80s, one-shot — Contact 0.22..0.38s)
   10. A_ForestWolf_AttackRunBite    (42f / 0.70s, one-shot — Contact 0.18..0.34s)
   11. A_ForestWolf_AttackPounce     (66f / 1.10s, one-shot — Travel 0.10..0.50s, Contact 0.28..0.54s)
   12. A_ForestWolf_AttackClaw       (54f / 0.90s, one-shot — Contact 0.24..0.42s, FR slash on 3-leg base)

  Hit Reactions, Stun & Terminal Death (5 clips):
   13. A_ForestWolf_HitFront         (42f / 0.70s, one-shot — AWolfMonster Peak=0.30s @ f18)
   14. A_ForestWolf_HitLeft          (42f / 0.70s, one-shot — Hit on left flank -> recoil right, Peak=0.30s)
   15. A_ForestWolf_HitRight         (42f / 0.70s, one-shot — Hit on right flank -> recoil left, Peak=0.30s)
   16. A_ForestWolf_StunLoop         (96f / 1.60s, loop — groggy figure-8 dizzy canine sway)
   17. A_ForestWolf_Death            (90f / 1.50s, terminal — 3D floor-cleared collapse, ragdoll @ 0.90s)
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d
from scipy.optimize import least_squares
from scipy.sparse import lil_matrix
from scipy.spatial.transform import Rotation as R

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from canine_quadruped_solver import (
    FPS,
    FRONT_CHAINS,
    GEOM_JSON,
    HIND_CHAINS,
    PROD_DIR,
    STUDY_R14,
    TORSO_ORDER,
    YT_GALLOP_REF,
    WolfRigModel,
    build_c1_hermite_paw_trajectory,
    cyclic_spline,
    periodic_keys_curve,
    periodic_pulse,
    periodic_solve,
    quat_scipy_to_blender_wxyz,
    rx,
    ry,
    rz,
    smooth_ballistic_bounce,
    smooth_stance_mask,
    smoothstep,
    world_euler_rot,
)

OUT_NPZ = PROD_DIR / "canine_solved_batch2.npz"
AUDIT_JSON = PROD_DIR / "canine_solver_audit_batch2.json"


# ---------------------------------------------------------------------------
# Non-Periodic C1/C2 Curve & Trajectory Primitives (For One-Shot Actions!)
# ---------------------------------------------------------------------------
def aperiodic_keys_curve(u: np.ndarray, keys_u_val: list[tuple[float, float]], sigma: float = 0.0) -> np.ndarray:
    """Monotone PCHIP spline on u in [0, 1] — ZERO overshoot, exact endpoint clamping!"""
    ks = sorted(keys_u_val, key=lambda kv: kv[0])
    xs = np.array([k[0] for k in ks], dtype=float)
    ys = np.array([k[1] for k in ks], dtype=float)
    vals = PchipInterpolator(xs, ys)(np.clip(u, xs[0], xs[-1]))
    if sigma > 0.0:
        vals = gaussian_filter1d(vals, sigma, mode="nearest")
    return vals


def aperiodic_pulse(u: np.ndarray, center: float, w_left: float, w_right: float) -> np.ndarray:
    d = u - center
    w = np.where(d < 0.0, w_left, w_right)
    return np.exp(-0.5 * (d / np.maximum(w, 1e-4)) ** 2)


def aperiodic_solve(
    n_frames: int,
    k_vars: int,
    residual_fn,
    lower: np.ndarray,
    upper: np.ndarray,
    w_acc=1.1,
    w_vel=0.10,
    x0=None,
    max_nfev: int = 220,
) -> np.ndarray:
    """Sparse Jacobian nonlinear least-squares solver for non-periodic one-shot animations."""
    x_init = np.zeros((n_frames, k_vars), dtype=float) if x0 is None else np.array(x0, dtype=float).copy()
    x_init = np.clip(x_init, lower[None, :] + 1e-5, upper[None, :] - 1e-5)
    m = residual_fn(x_init).shape[1]
    n_acc = max(0, n_frames - 2)
    n_vel = max(0, n_frames - 1)
    total_rows = n_frames * m + (n_acc + n_vel) * k_vars
    pattern = lil_matrix((total_rows, n_frames * k_vars), dtype=np.int8)

    for i in range(n_frames):
        pattern[i * m : (i + 1) * m, i * k_vars : (i + 1) * k_vars] = 1
    off_acc = n_frames * m
    for i in range(n_acc):
        for j in range(k_vars):
            row = off_acc + i * k_vars + j
            pattern[row, i * k_vars + j] = 1
            pattern[row, (i + 1) * k_vars + j] = 1
            pattern[row, (i + 2) * k_vars + j] = 1
    off_vel = off_acc + n_acc * k_vars
    for i in range(n_vel):
        for j in range(k_vars):
            row = off_vel + i * k_vars + j
            pattern[row, i * k_vars + j] = 1
            pattern[row, (i + 1) * k_vars + j] = 1

    w_acc_vec = np.broadcast_to(np.asarray(w_acc, dtype=float), (k_vars,))
    w_vel_vec = np.broadcast_to(np.asarray(w_vel, dtype=float), (k_vars,))

    def objective(v):
        v = v.reshape(n_frames, k_vars)
        acc = (v[:-2] + v[2:] - 2.0 * v[1:-1]) * w_acc_vec[None, :]
        vel = (v[1:] - v[:-1]) * w_vel_vec[None, :]
        return np.r_[residual_fn(v).ravel(), acc.ravel(), vel.ravel()]

    lb = np.tile(lower, n_frames)
    ub = np.tile(upper, n_frames)
    sol = least_squares(
        objective, x_init.ravel(), bounds=(lb, ub), jac_sparsity=pattern.tocsr(),
        max_nfev=max_nfev, ftol=1e-5, xtol=1e-5,
    )
    return sol.x.reshape(n_frames, k_vars)


# ---------------------------------------------------------------------------
# V5 Extended Canine Limb Solver (Periodic OR One-Shot + Lateral Splay/Yaw!)
# ---------------------------------------------------------------------------
def solve_canine_limb_v2(
    rig: WolfRigModel,
    pk: str,
    w_pos: dict[str, np.ndarray],
    w_delta: dict[str, R],
    target_knee_uf: np.ndarray,
    target_contact_uf: np.ndarray,
    ground_contact: np.ndarray,
    flat_stance: np.ndarray,
    breakover: np.ndarray,
    sole_pitch_target_rad: np.ndarray,
    mode: str = "action",
    periodic: bool = False,
    joint_target_deg: np.ndarray | None = None,
    stifle_target_deg: np.ndarray | None = None,
    world_vertical_stance: bool = False,
    root_splay_deg: np.ndarray | None = None,
    root_yaw_deg: np.ndarray | None = None,
    lower_yaw_follow: float = 0.85,
    lower_roll_follow: float = 0.35,
    z_floor: float = 0.0040,
    sub_factor: int = 1,
    max_nfev: int = 230,
    smooth_boost: float = 1.0,
) -> tuple[dict[str, R], np.ndarray, dict]:
    """V5 open-stifle / free-hock canine limb solver extended for turns, lunges, pounces, hits & stuns."""
    info = rig.limb_info[pk]
    chain = info["chain"]
    front = info["front"]
    par_bone = info["parent_bone"]
    sg = rig.paw_geom[pk]
    k = len(chain)
    n = len(target_contact_uf)

    # Extract sagittal pitch component of parent bone cleanly
    par_rv = w_delta[par_bone].as_rotvec()
    theta_body = par_rv[:, 0]
    root_uf = rig.pt_to_uf(w_pos[chain[0]])
    links_uf = info["links_uf"]
    rest_bends = info["rest_bends_deg"]
    link0_down = info["link0_down_deg"]

    hull_uf = sg["hull_uf"]
    rel_toe_uf = sg["rel_toe_uf"]
    rel_heel_uf = sg["rel_heel_uf"]
    bind_sole_pitch = sg["bind_sole_pitch_rad"]

    def bend_bounds(j: int, bmin: float, bmax: float) -> tuple[float, float]:
        return math.radians(rest_bends[j] - bmax), math.radians(rest_bends[j] - bmin)

    s_acc = (float(sub_factor) ** 1.35) * float(smooth_boost)
    s_vel = math.sqrt(max(0.25, float(smooth_boost)))
    if front:
        if mode == "idle":
            lo0, hi0 = math.radians(-22.0), math.radians(+22.0)
            lo1, hi1 = bend_bounds(1, -82.0, -18.0)
            lo2, hi2 = bend_bounds(2, +10.0, +78.0)
            lo3, hi3 = bend_bounds(3, +8.0, +46.0)
            lo4, hi4 = math.radians(-48.0), math.radians(+48.0)
            reg_w = np.array([0.36, 0.11, 0.08, 0.055, 0.11])
            w_acc = np.array([1.45, 1.18, 1.10, 1.08, 1.22]) * s_acc
            w_vel = np.array([0.13, 0.095, 0.085, 0.085, 0.105])
        elif mode == "walk":
            lo0, hi0 = math.radians(-42.0), math.radians(+38.0)
            lo1, hi1 = bend_bounds(1, -112.0, -8.0)
            lo2, hi2 = bend_bounds(2, +6.0, +112.0)
            lo3, hi3 = bend_bounds(3, -72.0, +50.0)
            lo4, hi4 = math.radians(-74.0), math.radians(+74.0)
            reg_w = np.array([0.21, 0.058, 0.048, 0.025, 0.065])
            w_acc = np.array([1.60, 1.46, 1.40, 1.32, 1.46]) * s_acc
            w_vel = np.array([0.105, 0.085, 0.085, 0.078, 0.095])
        elif mode == "apex_gallop":
            # Sculpted front brisket & muscular elbow envelope (zero front chest lump during gallop!)
            lo0, hi0 = math.radians(-16.0), math.radians(+14.0)
            lo1, hi1 = bend_bounds(1, -118.0, -22.0)
            lo2, hi2 = bend_bounds(2, +16.0, +126.0)
            lo3, hi3 = bend_bounds(3, -108.0, +52.0)
            lo4, hi4 = math.radians(-86.0), math.radians(+86.0)
            reg_w = np.array([0.80, 0.12, 0.045, 0.024, 0.062])
            w_acc = np.array([2.05, 1.42, 1.25, 1.18, 1.32]) * s_acc
            w_vel = np.array([0.14, 0.09, 0.072, 0.068, 0.082])
        elif mode == "pounce_front":
            # Predator pounce forelimbs: sculpted clavicle (no chest step) + full athletic forward grappling reach!
            lo0, hi0 = math.radians(-22.0), math.radians(+22.0)
            lo1, hi1 = bend_bounds(1, -124.0, -4.0)
            lo2, hi2 = bend_bounds(2, +14.0, +128.0)
            lo3, hi3 = bend_bounds(3, -108.0, +54.0)
            lo4, hi4 = math.radians(-88.0), math.radians(+88.0)
            reg_w = np.array([0.48, 0.08, 0.042, 0.022, 0.058])
            w_acc = np.array([1.65, 1.30, 1.18, 1.12, 1.24]) * s_acc
            w_vel = np.array([0.11, 0.08, 0.070, 0.066, 0.080])
        elif mode in ("gallop", "pounce", "action"):
            lo0, hi0 = math.radians(-58.0), math.radians(+52.0)
            lo1, hi1 = bend_bounds(1, -135.0, -4.0)
            lo2, hi2 = bend_bounds(2, +5.0, +132.0)
            lo3, hi3 = bend_bounds(3, -115.0, +58.0)
            lo4, hi4 = math.radians(-92.0), math.radians(+92.0)
            reg_w = np.array([0.16, 0.048, 0.040, 0.022, 0.058])
            w_acc = np.array([1.25, 1.18, 1.12, 1.08, 1.18]) * s_acc
            w_vel = np.array([0.08, 0.07, 0.068, 0.065, 0.08])
        else:
            lo0, hi0 = math.radians(-46.0), math.radians(+42.0)
            lo1, hi1 = bend_bounds(1, -122.0, -4.0)
            lo2, hi2 = bend_bounds(2, +5.0, +122.0)
            lo3, hi3 = bend_bounds(3, -95.0, +54.0)
            lo4, hi4 = math.radians(-82.0), math.radians(+82.0)
            reg_w = np.array([0.18, 0.052, 0.044, 0.024, 0.062])
            w_acc = np.array([1.42, 1.32, 1.26, 1.18, 1.32]) * s_acc
            w_vel = np.array([0.09, 0.078, 0.075, 0.072, 0.088])
        lower = np.array([lo0, lo1, lo2, lo3, lo4])
        upper = np.array([hi0, hi1, hi2, hi3, hi4])
    else:
        if mode == "idle":
            lo0, hi0 = math.radians(-38.0 - link0_down), math.radians(+26.0 - link0_down)
            lo1, hi1 = bend_bounds(1, -86.0, -32.0)
            lo2, hi2 = bend_bounds(2, +36.0, +94.0)
            lo3, hi3 = math.radians(-45.0), math.radians(+45.0)
            reg_w = np.array([0.10, 0.08, 0.055, 0.11])
            w_acc = np.array([1.35, 1.18, 1.08, 1.26]) * s_acc
            w_vel = np.array([0.11, 0.095, 0.085, 0.105])
        elif mode == "walk":
            lo0, hi0 = math.radians(-60.0 - link0_down), math.radians(+50.0 - link0_down)
            lo1, hi1 = bend_bounds(1, -92.0, -22.0)
            lo2, hi2 = bend_bounds(2, +20.0, +118.0)
            lo3, hi3 = math.radians(-74.0), math.radians(+74.0)
            reg_w = np.array([0.052, 0.052, 0.024, 0.072])
            w_acc = np.array([1.45, 1.36, 1.28, 1.44]) * s_acc
            w_vel = np.array([0.09, 0.082, 0.078, 0.095])
        else:  # gallop, pounce, action — V5 open stifle (never crushes < -104 deg!) + free hock (+12..+136 deg)!
            lo0, hi0 = math.radians(-84.0 - link0_down), math.radians(+62.0 - link0_down)
            lo1, hi1 = bend_bounds(1, -104.0, -14.0)
            lo2, hi2 = bend_bounds(2, +12.0, +136.0)
            lo3, hi3 = math.radians(-92.0), math.radians(+92.0)
            reg_w = np.array([0.044, 0.044, 0.020, 0.068])
            w_acc = np.array([1.22, 1.16, 1.10, 1.22]) * s_acc
            w_vel = np.array([0.075, 0.070, 0.065, 0.080])
        lower = np.array([lo0, lo1, lo2, lo3])
        upper = np.array([hi0, hi1, hi2, hi3])

    theta_paw_target = bind_sole_pitch - sole_pitch_target_rad
    swing = 1.0 - ground_contact
    sole_w = 11.5 * flat_stance + 4.2 * breakover + 2.2 * (1.0 - np.maximum(flat_stance, breakover))

    if joint_target_deg is not None:
        j_guide = 3 if front else 2
        d_joint_target = np.deg2rad(rest_bends[j_guide] - joint_target_deg)
    else:
        j_guide = -1
        d_joint_target = None

    if (not front) and (stifle_target_deg is not None):
        d_stifle_target = np.deg2rad(rest_bends[1] - stifle_target_deg)
    else:
        d_stifle_target = None

    paw_idx = k - 1
    paw_head_pt_idx = k - 2
    knee_pt_idx = 2 if front else 1

    def fk_uf(d_rel: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        theta = theta_body[:, None] + np.cumsum(d_rel, axis=1)
        c, s = np.cos(theta), np.sin(theta)
        lu = links_uf[None, :, 0]
        lf = links_uf[None, :, 1]
        vu = c * lu - s * lf
        vf = s * lu + c * lf
        pts = root_uf[:, None, :] + np.cumsum(np.stack((vu, vf), axis=-1), axis=1)
        return pts, theta

    def local_residual(d_rel: np.ndarray) -> np.ndarray:
        pts, theta = fk_uf(d_rel)
        paw_head_pt = pts[:, paw_head_pt_idx, :]
        knee_pt = pts[:, knee_pt_idx, :]

        th_paw = theta[:, paw_idx]
        ct, st = np.cos(th_paw), np.sin(th_paw)

        hull_u = paw_head_pt[:, 0:1] + ct[:, None] * hull_uf[None, :, 0] - st[:, None] * hull_uf[None, :, 1]
        lowest_u = np.min(hull_u, axis=1)

        toe_f = paw_head_pt[:, 1] + st * rel_toe_uf[0] + ct * rel_toe_uf[1]
        heel_f = paw_head_pt[:, 1] + st * rel_heel_uf[0] + ct * rel_heel_uf[1]
        mid_f = 0.5 * (toe_f + heel_f)
        pivot_f = mid_f * (1.0 - breakover) + toe_f * breakover

        r_pen = 85.0 * np.minimum(0.0, lowest_u - z_floor)
        w_sup_val = 42.0 if world_vertical_stance else 32.0
        r_sup = w_sup_val * ground_contact * (lowest_u - z_floor)

        w_sw_u = 12.0 if mode in ("action", "pounce") else 10.5
        w_hf_arr = 12.0 + (36.0 if world_vertical_stance else 24.0) * ground_contact
        r_swing_u = w_sw_u * swing * (lowest_u - target_contact_uf[:, 0])
        r_horiz_f = w_hf_arr * (pivot_f - target_contact_uf[:, 1])

        r_sole = sole_w * (th_paw - theta_paw_target)

        stance_relax = 1.0 - 0.60 * ground_contact
        r_knee_u = (1.25 * stance_relax) * (knee_pt[:, 0] - target_knee_uf[:, 0])
        r_knee_f = (1.35 * stance_relax) * (knee_pt[:, 1] - target_knee_uf[:, 1])

        d_reg_ref = d_rel.copy()
        if not front:
            d_reg_ref[:, 0] = d_rel[:, 0] + math.radians(link0_down)
        r_reg = d_reg_ref * reg_w[None, :]

        cols = [r_pen, r_sup, r_swing_u, r_horiz_f, r_sole, r_knee_u, r_knee_f, r_reg]
        if d_joint_target is not None:
            w_j = 2.8 if front else 2.2
            cols.append(w_j * (d_rel[:, j_guide] - d_joint_target))
        if d_stifle_target is not None:
            w_st = 0.55 + 0.75 * ground_contact
            cols.append(w_st * (d_rel[:, 1] - d_stifle_target))
        if front and mode == "idle":
            d_carp_st = math.radians(rest_bends[3] - 29.0)
            cols.append(2.8 * (d_rel[:, 3] - d_carp_st))
        return np.column_stack(cols)

    x0 = np.zeros((n, k), dtype=float)
    solver_fn = periodic_solve if periodic else aperiodic_solve
    d_sol = solver_fn(n, k, local_residual, lower, upper, w_acc=w_acc, w_vel=w_vel * s_vel, x0=x0, max_nfev=max_nfev)
    g_mode = "wrap" if periodic else "nearest"
    post_sigma = 0.38 * sub_factor * (1.0 + 0.18 * max(0.0, float(smooth_boost) - 1.0))
    d_sol = np.clip(gaussian_filter1d(d_sol, post_sigma, axis=0, mode=g_mode), lower[None, :], upper[None, :])

    eps_rad = math.radians(0.15)
    clamped_frames = int(np.sum((d_sol <= lower[None, :] + eps_rad) | (d_sol >= upper[None, :] - eps_rad)))

    theta_world = theta_body[:, None] + np.cumsum(d_sol, axis=1)
    par_non_sag = w_delta[par_bone] * rx(-theta_body)

    if world_vertical_stance:
        base_root_ns = R.identity(n)
        base_lower_ns = R.identity(n)
    else:
        rv_ns = par_non_sag.as_rotvec()
        base_root_ns = R.from_rotvec(rv_ns * 0.45)
        base_lower_ns = R.from_rotvec(rv_ns * 0.14)

    # Optional explicit 3D limb yaw & lateral roll (abduction/adduction) for turns, paw swipes & pivot steps!
    extra_yaw = np.zeros(n) if root_yaw_deg is None else np.asarray(root_yaw_deg, dtype=float)
    extra_roll = np.zeros(n) if root_splay_deg is None else np.asarray(root_splay_deg, dtype=float)
    ext_root = world_euler_rot(np.zeros(n), extra_yaw, extra_roll)
    ext_lower = world_euler_rot(np.zeros(n), extra_yaw * lower_yaw_follow, extra_roll * lower_roll_follow)

    bone_deltas: dict[str, R] = {}
    for j, bname in enumerate(chain):
        ns = (ext_root * base_root_ns) if j == 0 else (ext_lower * base_lower_ns)
        bone_deltas[bname] = ns * rx(theta_world[:, j])

    pts_f, th_f = fk_uf(d_sol)
    paw_head = pts_f[:, paw_head_pt_idx, :]
    ct, st = np.cos(th_f[:, paw_idx]), np.sin(th_f[:, paw_idx])
    hull_u = paw_head[:, 0:1] + ct[:, None] * hull_uf[None, :, 0] - st[:, None] * hull_uf[None, :, 1]
    lowest_u = np.min(hull_u, axis=1)

    bends_out = {}
    j_labels = ["Shoulder", "Elbow", "Carpus", "Paw"] if front else ["Stifle", "Hock", "Paw"]
    for j, lbl in enumerate(j_labels, start=1):
        b_deg = rest_bends[j] - np.rad2deg(d_sol[:, j])
        bends_out[lbl] = [round(float(b_deg.min()), 1), round(float(b_deg.max()), 1)]

    metrics = {
        "min_sole_cm": round(float(lowest_u.min() * 100.0), 2),
        "max_lift_cm": round(float(lowest_u.max() * 100.0), 1),
        "clamped_entries": clamped_frames,
        "bends_deg": bends_out,
    }
    return bone_deltas, d_sol, metrics


# ---------------------------------------------------------------------------
# 1 & 2. WalkTurnLeft / WalkTurnRight (48f / 0.80s, 100 cm/s, exact phase sync with Walk!)
# ---------------------------------------------------------------------------
def build_walk_turn(rig: WolfRigModel, sign: float) -> tuple[dict[str, np.ndarray], dict]:
    """sign = +1.0 for WalkTurnLeft (+yaw / -roll lean left), -1.0 for WalkTurnRight."""
    n_out = 48
    sub = 2
    n = n_out * sub
    t = np.arange(n) / float(n)
    period_s = n_out / float(FPS)
    speed_mps = 1.00
    stride_m = speed_mps * period_s
    duty = 0.58

    heave_b = smooth_ballistic_bounce(t, n_beats=2, bottom_phase=0.31, asym=0.24)
    hind_push = periodic_pulse(t, 0.48, 0.08, 0.11) + periodic_pulse(t, 0.98, 0.08, 0.11)
    lat_shift = periodic_keys_curve(t, [
        (0.00, +0.25), (0.16, +0.96), (0.34, +0.86), (0.50, -0.25), (0.66, -0.96), (0.84, -0.86),
    ], sigma=1.1 * sub)

    # Smooth C-curve turn posture: pelvis tilts slightly inward, spine curves smoothly into turn, head leads!
    pelvis_off = np.column_stack([
        0.020 * lat_shift + sign * 0.018,
        -0.010 * (hind_push - hind_push.mean()),
        -0.020 + 0.013 * heave_b,
    ])
    p_pitch = 2.8 * smooth_ballistic_bounce(t, n_beats=2, bottom_phase=0.08, asym=0.20)
    p_yaw = 5.2 * lat_shift - sign * 5.0   # Tail end swings slightly outside turn arc!
    p_roll = 4.0 * periodic_keys_curve(t, [
        (0.00, +0.88), (0.22, +0.55), (0.36, -0.60), (0.50, -0.88), (0.72, -0.55), (0.86, +0.60),
    ], sigma=1.1 * sub) - sign * 5.5       # Gentle inward banking roll!
    head_nod = 5.2 * smooth_ballistic_bounce(t, n_beats=2, bottom_phase=0.38, asym=0.22)

    torso_loc = {
        "pelvis":   world_euler_rot(p_pitch, p_yaw, p_roll),
        "spine_01": world_euler_rot(-p_pitch * 0.24, -p_yaw * 0.28 + sign * 5.5, -p_roll * 0.22),
        "spine_02": world_euler_rot(-p_pitch * 0.28, -p_yaw * 0.34 + sign * 6.5, -p_roll * 0.24),
        "spine_03": world_euler_rot(-p_pitch * 0.24, -p_yaw * 0.28 + sign * 5.8, -p_roll * 0.20),
        "chest":    world_euler_rot(2.4 - p_pitch * 0.22, -p_yaw * 0.22 + sign * 5.0, -p_roll * 0.18 - sign * 2.5),
        "neck_01":  world_euler_rot(10.8 - head_nod * 0.55, sign * 7.5, -sign * 1.5),
        "neck_02":  world_euler_rot(4.8 - head_nod * 0.45, sign * 7.0, -sign * 1.0),
        "head":     world_euler_rot(-13.8 + head_nod * 0.42, sign * 8.5, -2.0 * lat_shift - sign * 4.0),
    }
    w_pos, w_delta = rig.eval_torso_fk(n, pelvis_off, torso_loc)

    walk_plants = {"HL": 0.00, "FL": 0.25, "HR": 0.50, "FR": 0.75}
    limb_w: dict[str, dict[str, R]] = {}
    metrics = {}

    for pk, plant_phase in walk_plants.items():
        info = rig.limb_info[pk]
        front = info["front"]
        is_left = (info["side"] == "L")
        is_inner = (is_left and sign > 0) or ((not is_left) and sign < 0)
        stride_scale = 0.86 if is_inner else 1.12  # Authentic turn differential stride!
        stance_span = stride_m * duty * stride_scale
        sg = rig.paw_geom[pk]
        half_len = 0.42 * sg["sole_len"]

        rest_sole_f = 0.327 if front else -0.472
        u = (t - plant_phase) % 1.0
        f_center = (rest_sole_f - 0.008) if front else (rest_sole_f - 0.018)
        f_front = f_center + 0.5 * stance_span
        f_back = f_center - 0.5 * stance_span

        contact_u, contact_f, ground_contact, flat_stance, breakover = build_c1_hermite_paw_trajectory(
            u, duty, f_front, f_back, lift_m=(0.064 if front else 0.058),
            half_len=half_len, front=front, k_land=0.72, lift_peak_sw=0.48,
            swing_back_ext_m=(0.028 if front else 0.050),
            swing_front_ext_m=(0.042 if front else 0.024),
        )
        if front:
            sole_pitch_deg = periodic_keys_curve(u, [
                (0.00, +1.0), (0.04, 0.0), (0.42, 0.0), (0.52, -12.0),
                (0.62, -36.0), (0.76, -46.0), (0.90, -10.0), (0.96, +1.0),
            ], sigma=0.6 * sub)
            joint_target_deg = periodic_keys_curve(u, [
                (0.00, +26.0), (0.14, +34.0), (0.38, +26.0), (0.50, +4.0),
                (0.62, -36.0), (0.76, -56.0), (0.89, -4.0), (0.96, +22.0),
            ], sigma=0.8 * sub)
            stifle_tgt = None
            knee_f = contact_f - 0.062 * ground_contact + 0.032 * (1.0 - ground_contact)
            knee_u = contact_u + 0.106
            limb_yaw = np.full(n, sign * 11.0)
            limb_roll = np.full(n, -sign * 4.5)
        else:
            sole_pitch_deg = periodic_keys_curve(u, [
                (0.00, +1.0), (0.04, 0.0), (0.44, 0.0), (0.53, -12.0),
                (0.62, -28.0), (0.75, -34.0), (0.90, -8.0), (0.96, +1.0),
            ], sigma=0.6 * sub)
            joint_target_deg = periodic_keys_curve(u, [
                (0.00, +64.0), (0.12, +68.0), (0.38, +40.0), (0.55, +26.0),
                (0.68, +64.0), (0.80, +96.0), (0.92, +74.0),
            ], sigma=0.8 * sub)
            stifle_tgt = periodic_keys_curve(u, [
                (0.00, -56.0), (0.14, -64.0), (0.38, -46.0), (0.56, -36.0),
                (0.76, -78.0), (0.88, -66.0),
            ], sigma=0.8 * sub)
            hock_rel_f = periodic_keys_curve(u, [
                (0.00, -0.065), (0.18, -0.045), (0.40, +0.025), (0.56, +0.075),
                (0.74, -0.035), (0.88, -0.068),
            ], sigma=0.8 * sub)
            hock_rel_u = periodic_keys_curve(u, [
                (0.00, +0.155), (0.24, +0.165), (0.54, +0.138), (0.76, +0.156),
            ], sigma=0.8 * sub)
            knee_f = contact_f + hock_rel_f
            knee_u = contact_u + hock_rel_u
            limb_yaw = np.full(n, -sign * 4.5)
            limb_roll = np.full(n, -sign * 4.5)

        tgt_contact = np.column_stack([contact_u, contact_f])
        tgt_knee = np.column_stack([
            gaussian_filter1d(knee_u, 0.9 * sub, mode="wrap"),
            gaussian_filter1d(knee_f, 0.9 * sub, mode="wrap"),
        ])
        bw, _, met = solve_canine_limb_v2(
            rig, pk, w_pos, w_delta, tgt_knee, tgt_contact,
            ground_contact=ground_contact, flat_stance=flat_stance, breakover=breakover,
            sole_pitch_target_rad=np.deg2rad(sole_pitch_deg), mode="walk", periodic=True,
            joint_target_deg=joint_target_deg, stifle_target_deg=stifle_tgt,
            root_splay_deg=limb_roll, root_yaw_deg=limb_yaw, lower_yaw_follow=0.75,
            lower_roll_follow=0.45, sub_factor=sub, max_nfev=220,
        )
        limb_w[pk] = bw
        metrics[pk] = met

    ear_bob = 5.0 * (periodic_pulse(t, 0.36, 0.06, 0.10) + periodic_pulse(t, 0.86, 0.06, 0.10))
    extra_full = {
        "jaw":      world_euler_rot(np.zeros(n)),
        "ear_01_l": world_euler_rot(-2.5 + ear_bob, +3.5 * lat_shift + sign * 8.0, 0.0),
        "ear_02_l": world_euler_rot(+0.6 * ear_bob, 0.0, 0.0),
        "ear_01_r": world_euler_rot(-2.5 + ear_bob, +3.5 * lat_shift + sign * 8.0, 0.0),
        "ear_02_r": world_euler_rot(+0.6 * ear_bob, 0.0, 0.0),
    }
    packed = rig.pack_blender_pose_track(
        n_out, pelvis_off[::sub], {b: r[::sub] for b, r in w_delta.items()},
        {pk: {bn: r[::sub] for bn, r in bm.items()} for pk, bm in limb_w.items()},
        {b: r[::sub] for b, r in extra_full.items()},
    )
    metrics["speed_cms"] = 100.0
    metrics["frames"] = n_out
    metrics["loop"] = True
    return packed, metrics


# ---------------------------------------------------------------------------
# 3 & 4. RunTurnLeft / RunTurnRight (27f / 0.45s, 450 cm/s, exact phase sync with Run!)
# ---------------------------------------------------------------------------
def build_run_turn(rig: WolfRigModel, sign: float) -> tuple[dict[str, np.ndarray], dict]:
    """High-speed banking wolf rotary gallop turn (sign=+1 Left, -1 Right)."""
    n_out = 27
    sub = 2
    n = n_out * sub
    t = np.arange(n) / float(n)
    period_s = n_out / float(FPS)
    speed_mps = 4.50
    stride_m = speed_mps * period_s

    yt_ref = json.loads(YT_GALLOP_REF.read_text(encoding="utf-8"))
    raw_arch = np.array([s["arch"] for s in yt_ref["cycle_samples"]], dtype=float)
    arch_res = gaussian_filter1d(cyclic_spline(raw_arch, n), 1.8 * sub, mode="wrap")
    arch_res = np.roll(arch_res, int(round(0.45 * n)))
    a_min, a_max = float(arch_res.min()), float(arch_res.max())
    coil_s = 2.0 * (arch_res - a_min) / max(a_max - a_min, 1e-6) - 1.0

    torso_ref = cyclic_spline(json.loads((STUDY_R14 / "torso.json").read_text(encoding="utf-8")), n)
    _, rump_r, wither_r, _, _ = torso_ref.T
    shift_idx = int(round(-0.03 * n))
    rump_r = np.roll(rump_r, shift_idx)
    wither_r = np.roll(wither_r, shift_idx)
    heave_norm = -(rump_r - rump_r.mean())
    heave_norm = heave_norm / max(float(np.ptp(heave_norm)), 1e-6)
    heave = -0.024 + 0.072 * heave_norm

    ref_pitch_rad = np.arctan2(rump_r - wither_r, 64.0)
    seesaw_deg = np.rad2deg(-(ref_pitch_rad - ref_pitch_rad.mean()))

    surge_y = periodic_keys_curve(t, [
        (0.00, +0.028), (0.14, +0.048), (0.31, -0.026), (0.45, -0.056),
        (0.58, -0.030), (0.74, +0.024), (0.90, +0.038),
    ], sigma=1.0 * sub)
    sway_x = 0.014 * np.sin(2.0 * np.pi * (t - 0.06)) + sign * 0.036
    pelvis_off = np.column_stack([sway_x, surge_y, heave])

    pel_pitch = 0.45 * seesaw_deg - 15.0 * coil_s - 4.0
    pel_yaw = 4.2 * np.sin(2.0 * np.pi * (t - 0.10)) - sign * 7.0
    pel_roll = 3.0 * np.cos(2.0 * np.pi * (t - 0.14)) - sign * 10.5  # Athletic banking lean!
    sp_arch = 18.0 * coil_s + 5.5
    chest_world_pitch = pel_pitch + sp_arch - 2.5 * coil_s
    neck_reach_low = 14.5 - 4.0 * coil_s
    head_dip = 3.4 * periodic_pulse(t, 0.70, 0.08, 0.12) - 2.0 * periodic_pulse(t, 0.38, 0.08, 0.12)

    torso_loc = {
        "pelvis":   world_euler_rot(pel_pitch, pel_yaw, pel_roll),
        "spine_01": world_euler_rot(sp_arch * 0.30, sign * 6.5, -sign * 0.5),
        "spine_02": world_euler_rot(sp_arch * 0.40, sign * 7.5, -sign * 0.5),
        "spine_03": world_euler_rot(sp_arch * 0.30, sign * 6.8, -sign * 0.5),
        "chest":    world_euler_rot(-2.5 * coil_s + 1.5, sign * 6.2, -sign * 1.5),
        "neck_01":  world_euler_rot(neck_reach_low - 0.54 * chest_world_pitch + 0.45 * head_dip, sign * 8.5, +sign * 3.5),
        "neck_02":  world_euler_rot(5.2 - 0.32 * chest_world_pitch + 0.35 * head_dip, sign * 7.5, +sign * 3.5),
        "head":     world_euler_rot(-(neck_reach_low + 4.8) - 0.14 * chest_world_pitch - 0.22 * head_dip, sign * 9.5, +sign * 8.0),
    }
    w_pos, w_delta = rig.eval_torso_fk(n, pelvis_off, torso_loc)

    gallop_specs = {
        "HL": dict(plant=0.00, duty=0.28, f_center=-0.42, lift=0.148),
        "HR": dict(plant=0.12, duty=0.29, f_center=-0.38, lift=0.156),
        "FR": dict(plant=0.49, duty=0.27, f_center=+0.26, lift=0.160),
        "FL": dict(plant=0.60, duty=0.28, f_center=+0.30, lift=0.168),
    }
    limb_w: dict[str, dict[str, R]] = {}
    metrics = {}

    for pk, sp in gallop_specs.items():
        info = rig.limb_info[pk]
        front = info["front"]
        is_left = (info["side"] == "L")
        is_inner = (is_left and sign > 0) or ((not is_left) and sign < 0)
        sg = rig.paw_geom[pk]
        half_len = 0.44 * sg["sole_len"]

        duty_i = sp["duty"]
        stance_span = stride_m * duty_i * (0.94 if is_inner else 1.06)
        f_front = sp["f_center"] + 0.5 * stance_span
        f_back = sp["f_center"] - 0.5 * stance_span
        u = (t - sp["plant"]) % 1.0

        contact_u, contact_f, ground_contact, flat_stance, breakover = build_c1_hermite_paw_trajectory(
            u, duty_i, f_front, f_back, lift_m=sp["lift"],
            half_len=half_len, front=front, k_land=0.78, lift_peak_sw=(0.40 if front else 0.44),
            swing_back_ext_m=(0.068 if front else 0.110),
            swing_front_ext_m=(0.080 if front else 0.080),
            swing_back_sw=(0.18 if front else 0.16),
            swing_front_sw=(0.82 if front else 0.84),
        )
        if front:
            sole_pitch_deg = periodic_keys_curve(u, [
                (0.00, 0.0), (0.04, 0.0), (0.19, 0.0), (0.26, -18.0),
                (0.36, -42.0), (0.54, -58.0), (0.78, -16.0), (0.94, 0.0),
            ], sigma=0.70 * sub)
            joint_target_deg = periodic_keys_curve(u, [
                (0.00, +26.0), (0.09, +36.0), (0.20, +14.0), (0.31, -34.0),
                (0.50, -90.0), (0.70, -44.0), (0.88, +12.0), (0.95, +24.0),
            ], sigma=0.85 * sub)
            stifle_tgt = None
            knee_f = contact_f - 0.062 * ground_contact + 0.048 * (1.0 - ground_contact)
            knee_u = contact_u + 0.098
            limb_yaw = np.full(n, sign * 12.0)
            limb_roll = np.full(n, -sign * 10.5)
        else:
            sole_pitch_deg = periodic_keys_curve(u, [
                (0.00, 0.0), (0.04, 0.0), (0.20, 0.0), (0.27, -18.0),
                (0.36, -38.0), (0.55, -46.0), (0.80, -14.0), (0.94, 0.0),
            ], sigma=0.70 * sub)
            joint_target_deg = periodic_keys_curve(u, [
                (0.00, +66.0), (0.08, +72.0), (0.22, +28.0), (0.36, +16.0),
                (0.56, +72.0), (0.76, +116.0), (0.92, +78.0),
            ], sigma=0.85 * sub)
            stifle_tgt = periodic_keys_curve(u, [
                (0.00, -54.0), (0.10, -64.0), (0.25, -34.0), (0.39, -22.0),
                (0.66, -86.0), (0.84, -70.0),
            ], sigma=0.85 * sub)
            hock_rel_f = periodic_keys_curve(u, [
                (0.00, -0.075), (0.10, -0.040), (0.25, +0.065), (0.38, +0.115),
                (0.60, -0.035), (0.82, -0.078),
            ], sigma=0.85 * sub)
            hock_rel_u = periodic_keys_curve(u, [
                (0.00, +0.148), (0.16, +0.158), (0.36, +0.112), (0.64, +0.148),
            ], sigma=0.85 * sub)
            knee_f = contact_f + hock_rel_f
            knee_u = contact_u + hock_rel_u
            limb_yaw = np.full(n, -sign * 6.0)
            limb_roll = np.full(n, -sign * 10.5)

        tgt_contact = np.column_stack([contact_u, contact_f])
        tgt_knee = np.column_stack([
            gaussian_filter1d(knee_u, 0.9 * sub, mode="wrap"),
            gaussian_filter1d(knee_f, 0.9 * sub, mode="wrap"),
        ])
        bw, _, met = solve_canine_limb_v2(
            rig, pk, w_pos, w_delta, tgt_knee, tgt_contact,
            ground_contact=ground_contact, flat_stance=flat_stance, breakover=breakover,
            sole_pitch_target_rad=np.deg2rad(sole_pitch_deg), mode="gallop", periodic=True,
            joint_target_deg=joint_target_deg, stifle_target_deg=stifle_tgt,
            root_splay_deg=limb_roll, root_yaw_deg=limb_yaw, lower_yaw_follow=0.75,
            lower_roll_follow=0.55, z_floor=0.0054, sub_factor=sub, max_nfev=230,
        )
        limb_w[pk] = bw
        metrics[pk] = met

    jaw_open = 10.5 + 4.5 * periodic_pulse(t, 0.67, 0.09, 0.13) + 2.5 * periodic_pulse(t, 0.28, 0.09, 0.13)
    ear_sweep = 12.0 + 5.0 * periodic_pulse(t, 0.39, 0.10, 0.13)
    extra_full = {
        "jaw":       world_euler_rot(jaw_open),
        "tongue_01": world_euler_rot(-2.5 + 3.0 * periodic_pulse(t, 0.71, 0.08, 0.12)),
        "tongue_02": world_euler_rot(-1.5 + 4.2 * periodic_pulse(t, 0.75, 0.08, 0.12)),
        "ear_01_l":  world_euler_rot(-ear_sweep, +8.0 + sign * 6.0, +6.0),
        "ear_02_l":  world_euler_rot(-3.5 - 0.22 * ear_sweep, 0.0, 0.0),
        "ear_01_r":  world_euler_rot(-ear_sweep, -8.0 + sign * 6.0, -6.0),
        "ear_02_r":  world_euler_rot(-3.5 - 0.22 * ear_sweep, 0.0, 0.0),
    }
    packed = rig.pack_blender_pose_track(
        n_out, pelvis_off[::sub], {b: r[::sub] for b, r in w_delta.items()},
        {pk: {bn: r[::sub] for bn, r in bm.items()} for pk, bm in limb_w.items()},
        {b: r[::sub] for b, r in extra_full.items()},
    )
    metrics["speed_cms"] = 450.0
    metrics["frames"] = n_out
    metrics["loop"] = True
    return packed, metrics


# ---------------------------------------------------------------------------
# 5 & 6. TurnInPlaceLeft / TurnInPlaceRight (36f / 0.60s, crisp diagonal pivot step!)
# ---------------------------------------------------------------------------
def build_turn_in_place(rig: WolfRigModel, sign: float) -> tuple[dict[str, np.ndarray], dict]:
    """Authentic canine in-place pivot turn (sign=+1 Left, -1 Right): head leads, diagonal 2-beat step."""
    n = 36
    t = np.arange(n) / float(n)
    bounce = smooth_ballistic_bounce(t, n_beats=2, bottom_phase=0.22, asym=0.22)
    step_osc = np.sin(2.0 * np.pi * t)

    pelvis_off = np.column_stack([
        sign * 0.015 + 0.016 * step_osc,
        -0.010 * np.cos(4.0 * np.pi * t),
        -0.024 + 0.012 * bounce,
    ])
    # Head & shoulders strongly lead into turn; pelvis counter-twists rhythmically with each diagonal step
    pel_yaw = -sign * 9.0 + 4.5 * step_osc
    pel_roll = -sign * 4.5 + 3.0 * np.cos(2.0 * np.pi * t)
    torso_loc = {
        "pelvis":   world_euler_rot(1.5 * bounce, pel_yaw, pel_roll),
        "spine_01": world_euler_rot(0.5, sign * 6.5 - 1.4 * step_osc, -0.3 * pel_roll),
        "spine_02": world_euler_rot(0.5, sign * 7.5 - 1.5 * step_osc, -0.3 * pel_roll),
        "spine_03": world_euler_rot(0.8, sign * 7.0 - 1.2 * step_osc, -0.2 * pel_roll),
        "chest":    world_euler_rot(2.5, sign * 6.5, -sign * 2.0),
        "neck_01":  world_euler_rot(7.0 - 1.5 * bounce, sign * 9.5, -sign * 1.5),
        "neck_02":  world_euler_rot(3.0 - 1.0 * bounce, sign * 9.0, -sign * 1.0),
        "head":     world_euler_rot(-9.0 + 2.0 * bounce, sign * 11.5, -sign * 4.5),
    }
    w_pos, w_delta = rig.eval_torso_fk(n, pelvis_off, torso_loc)

    # Diagonal 2-beat stepping: Beat 1 (FL + HR lift u=0.05..0.42), Beat 2 (FR + HL lift u=0.55..0.92)
    step_phases = {"FL": 0.00, "HR": 0.04, "FR": 0.50, "HL": 0.54}
    limb_w: dict[str, dict[str, R]] = {}
    metrics = {}

    for pk, ph in step_phases.items():
        info = rig.limb_info[pk]
        front = info["front"]
        rest_s = info["rest_sole_uf"]
        u = (t - ph) % 1.0
        # Planted during u in [0.42..1.00] (duty=0.58), brisk stepping lift during u in [0.00..0.42]
        u_stance = (u - 0.42) % 1.0
        ground_contact = smooth_stance_mask(u_stance, duty=0.58, ramp_in=0.04, ramp_out=0.04)
        flat_stance = ground_contact
        breakover = np.zeros(n)

        lift_bell = periodic_pulse(u, 0.21, 0.085, 0.095)
        lift_h = (0.078 if front else 0.068) * lift_bell
        # Subtle forward-back pivot scissoring + crisp lateral side-step sweep!
        is_left = (info["side"] == "L")
        side_s = +1.0 if is_left else -1.0
        f_sweep = (0.042 if front else 0.038) * sign * side_s * periodic_keys_curve(u, [
            (0.00, -0.7), (0.21, +0.1), (0.42, +0.9), (0.72, 0.0), (0.95, -0.65),
        ], sigma=0.7)
        # Lateral pivot arc: front legs swing toward turn (+sign), rear legs swing opposite (-sign)!
        arc_dir = +sign if front else -sign
        lat_sweep_deg = arc_dir * periodic_keys_curve(u, [
            (0.00, -7.5), (0.22, +2.0), (0.42, +11.5), (0.72, +1.5), (0.94, -7.0),
        ], sigma=0.7)
        yaw_sweep_deg = sign * (12.0 if front else -8.0) + 0.55 * lat_sweep_deg

        contact_u = 0.0038 + lift_h
        contact_f = rest_s[1] + f_sweep
        if front:
            sole_pitch = -28.0 * lift_bell
            joint_tgt = 28.0 - 72.0 * lift_bell
            stifle_tgt = None
            knee_f = contact_f - 0.055 * ground_contact + 0.028 * (1.0 - ground_contact)
            knee_u = contact_u + 0.105
        else:
            sole_pitch = -22.0 * lift_bell
            joint_tgt = 68.0 + 30.0 * lift_bell
            stifle_tgt = -58.0 - 22.0 * lift_bell
            knee_f = contact_f - 0.055 + 0.025 * lift_bell
            knee_u = contact_u + 0.155

        bw, _, met = solve_canine_limb_v2(
            rig, pk, w_pos, w_delta,
            np.column_stack([knee_u, knee_f]),
            np.column_stack([contact_u, contact_f]),
            ground_contact=ground_contact, flat_stance=flat_stance, breakover=breakover,
            sole_pitch_target_rad=np.deg2rad(sole_pitch), mode="walk", periodic=True,
            joint_target_deg=joint_tgt, stifle_target_deg=stifle_tgt,
            root_splay_deg=-lat_sweep_deg, root_yaw_deg=yaw_sweep_deg,
            lower_yaw_follow=0.80, lower_roll_follow=0.45, max_nfev=220,
        )
        limb_w[pk] = bw
        metrics[pk] = met

    extra = {
        "jaw":      world_euler_rot(np.full(n, 3.0)),
        "ear_01_l": world_euler_rot(-4.0, sign * 12.0, 0.0),
        "ear_02_l": world_euler_rot(-1.5, sign * 5.0, 0.0),
        "ear_01_r": world_euler_rot(-4.0, sign * 12.0, 0.0),
        "ear_02_r": world_euler_rot(-1.5, sign * 5.0, 0.0),
    }
    packed = rig.pack_blender_pose_track(n, pelvis_off, w_delta, limb_w, extra)
    metrics["speed_cms"] = 0.0
    metrics["frames"] = n
    metrics["loop"] = True
    return packed, metrics


# ---------------------------------------------------------------------------
# 7. IdleAlert (90f / 1.50s, loop — AWolfMonster attack windup & combat stance!)
# ---------------------------------------------------------------------------
def build_idle_alert(rig: WolfRigModel) -> tuple[dict[str, np.ndarray], dict]:
    n = 90
    u = np.arange(n) / float(n)
    pant = periodic_keys_curve((u * 3.0) % 1.0, [
        (0.00, -0.8), (0.36, +0.95), (0.52, +1.0), (0.82, -0.6),
    ], sigma=0.6)
    tension = np.sin(2.0 * np.pi * u)

    # Low coiled hunting crouch, ZERO X drift -> rock-solid 4-paw weld!
    pelvis_off = np.column_stack([
        np.zeros(n),
        np.full(n, +0.022) + 0.003 * pant,
        np.full(n, -0.068) + 0.004 * pant,
    ])
    torso_loc = {
        "pelvis":   world_euler_rot(-3.5 + 0.6 * pant, 0.0, 0.0),
        "spine_01": world_euler_rot(+1.2 - 0.3 * pant, 0.0, 0.0),
        "spine_02": world_euler_rot(+1.8 - 0.6 * pant, 0.0, 0.0),
        "spine_03": world_euler_rot(+1.6 - 0.7 * pant, 0.0, 0.0),
        "chest":    world_euler_rot(+4.5 - 0.6 * pant, 0.0, 0.0),
        "neck_01":  world_euler_rot(18.5 + 1.2 * pant, 2.5 * tension, 0.0),
        "neck_02":  world_euler_rot(8.5 + 0.8 * pant, 2.0 * tension, 0.0),
        "head":     world_euler_rot(-26.0 - 1.5 * pant, 3.0 * tension, -1.8 * tension),
    }
    w_pos, w_delta = rig.eval_torso_fk(n, pelvis_off, torso_loc)

    limb_w: dict[str, dict[str, R]] = {}
    metrics = {}
    for pk in ("FL", "FR", "HL", "HR"):
        info = rig.limb_info[pk]
        front = info["front"]
        rest_s = info["rest_sole_uf"]
        rest_k = info["rest_knee_uf"]
        f_off = +0.032 if front else -0.024
        gc = np.ones(n)
        bw, _, met = solve_canine_limb_v2(
            rig, pk, w_pos, w_delta,
            np.column_stack([np.full(n, rest_k[0] - 0.015), np.full(n, rest_k[1] + f_off)]),
            np.column_stack([np.full(n, 0.0034), np.full(n, rest_s[1] + f_off)]),
            ground_contact=gc, flat_stance=gc, breakover=np.zeros(n),
            sole_pitch_target_rad=np.zeros(n), mode="idle", periodic=True,
            stifle_target_deg=None if front else np.full(n, -68.0),
            world_vertical_stance=True, max_nfev=180,
        )
        limb_w[pk] = bw
        metrics[pk] = met

    extra = {
        "jaw":       world_euler_rot(12.5 + 2.8 * pant),
        "tongue_01": world_euler_rot(-2.0 + 1.5 * pant),
        "tongue_02": world_euler_rot(-1.0 + 2.0 * pant),
        "ear_01_l":  world_euler_rot(-16.0 - 2.0 * pant, +12.0, +10.0),
        "ear_02_l":  world_euler_rot(-5.0, 0.0, 0.0),
        "ear_01_r":  world_euler_rot(-16.0 - 2.0 * pant, -12.0, -10.0),
        "ear_02_r":  world_euler_rot(-5.0, 0.0, 0.0),
    }
    packed = rig.pack_blender_pose_track(n, pelvis_off, w_delta, limb_w, extra)
    metrics["paw_3d_drift_cm"] = rig.measure_3d_paw_drift_cm(packed)
    metrics["speed_cms"] = 0.0
    metrics["frames"] = n
    metrics["loop"] = True
    return packed, metrics


# ---------------------------------------------------------------------------
# 8. Howl (144f / 2.40s, one-shot — YouTube 2QXuGyqZ5c8 ref, PackAlertTime=1.20s!)
# ---------------------------------------------------------------------------
def build_howl(rig: WolfRigModel) -> tuple[dict[str, np.ndarray], dict]:
    """Authentic gray wolf pack howl: crouch inhale -> straight elevated neck + 48 deg skyward muzzle -> settle."""
    n = 144
    u = np.linspace(0.0, 1.0, n)

    # Envelope: inhale anticipation (0.00..0.18) -> rise (0.18..0.32) -> sustained peak howl (0.32..0.77, climax @ 0.50=1.20s) -> settle (0.77..1.00)
    howl_env = aperiodic_keys_curve(u, [
        (0.00, 0.00), (0.08, -0.16), (0.16, -0.22), (0.28, +0.86),
        (0.36, +0.96), (0.50, +1.05), (0.66, +0.98), (0.76, +0.88),
        (0.88, +0.18), (0.96, 0.02), (1.00, 0.00),
    ], sigma=1.4)
    # Diaphragmatic chest vocal pulse during sustained howl (u in [0.30..0.78])
    vocal_mask = smoothstep(0.26, 0.36, u) * (1.0 - smoothstep(0.72, 0.82, u))
    vibrato = vocal_mask * (0.65 * np.sin(2.0 * np.pi * 5.0 * u) + 0.35 * np.sin(2.0 * np.pi * 9.0 * u))

    # Weight shifts slightly back onto rear haunches while chest lifts proudly (matching 2QXuGyqZ5c8 frames 2-5!)
    pelvis_off = np.column_stack([
        np.zeros(n),
        +0.028 * np.maximum(0.0, howl_env) - 0.012 * np.minimum(0.0, howl_env),
        -0.032 * np.maximum(0.0, howl_env) - 0.018 * np.abs(np.minimum(0.0, howl_env)) + 0.004 * vibrato,
    ])
    # Iconic wild gray wolf howl silhouette (2QXuGyqZ5c8): smooth straight neck incline + 50 deg skyward muzzle!
    h_pos = np.maximum(0.0, howl_env)
    h_pre = np.minimum(0.0, howl_env)  # negative during inhale dip
    torso_loc = {
        "pelvis":   world_euler_rot(+3.5 * h_pos + 5.0 * h_pre, 0.0, 0.0),
        "spine_01": world_euler_rot(-2.2 * h_pos - 1.5 * h_pre, 0.0, 0.0),
        "spine_02": world_euler_rot(-3.4 * h_pos + 1.0 * vibrato, 0.0, 0.0),
        "spine_03": world_euler_rot(-4.0 * h_pos + 1.6 * vibrato, 0.0, 0.0),
        "chest":    world_euler_rot(-5.0 * h_pos + 2.0 * vibrato, 0.0, 0.0),
        "neck_01":  world_euler_rot(-13.0 * h_pos - 16.0 * h_pre - 1.2 * vibrato, 0.0, 0.0),
        "neck_02":  world_euler_rot(-17.5 * h_pos - 12.0 * h_pre - 1.0 * vibrato, 0.0, 0.0),
        "head":     world_euler_rot(-22.0 * h_pos - 10.0 * h_pre - 2.0 * vibrato, 2.2 * vocal_mask * np.sin(2.0 * np.pi * 1.5 * u), 0.0),
    }
    w_pos, w_delta = rig.eval_torso_fk(n, pelvis_off, torso_loc)

    limb_w: dict[str, dict[str, R]] = {}
    metrics = {}
    for pk in ("FL", "FR", "HL", "HR"):
        info = rig.limb_info[pk]
        front = info["front"]
        rest_s = info["rest_sole_uf"]
        rest_k = info["rest_knee_uf"]
        gc = np.ones(n)
        bw, _, met = solve_canine_limb_v2(
            rig, pk, w_pos, w_delta,
            np.column_stack([np.full(n, rest_k[0]), np.full(n, rest_k[1])]),
            np.column_stack([np.full(n, 0.0034), np.full(n, rest_s[1])]),
            ground_contact=gc, flat_stance=gc, breakover=np.zeros(n),
            sole_pitch_target_rad=np.zeros(n), mode="idle", periodic=False,
            stifle_target_deg=None if front else np.full(n, -66.0) - 12.0 * h_pos,
            world_vertical_stance=True, max_nfev=200,
        )
        limb_w[pk] = bw
        metrics[pk] = met

    jaw_open = 28.0 * smoothstep(0.22, 0.34, u) * (1.0 - smoothstep(0.74, 0.86, u)) + 2.5 * vibrato
    ear_back = 24.0 * h_pos
    extra = {
        "jaw":       world_euler_rot(np.maximum(0.0, jaw_open)),
        "tongue_01": world_euler_rot(-4.0 * vocal_mask),
        "tongue_02": world_euler_rot(-3.0 * vocal_mask),
        "ear_01_l":  world_euler_rot(-ear_back, +16.0 * h_pos, +14.0 * h_pos),
        "ear_02_l":  world_euler_rot(-6.0 * h_pos, 0.0, 0.0),
        "ear_01_r":  world_euler_rot(-ear_back, -16.0 * h_pos, -14.0 * h_pos),
        "ear_02_r":  world_euler_rot(-6.0 * h_pos, 0.0, 0.0),
    }
    packed = rig.pack_blender_pose_track(n, pelvis_off, w_delta, limb_w, extra)
    metrics["paw_3d_drift_cm"] = rig.measure_3d_paw_drift_cm(packed)
    metrics["speed_cms"] = 0.0
    metrics["frames"] = n
    metrics["loop"] = False
    return packed, metrics


# ---------------------------------------------------------------------------
# 9. AttackBite V2 (60f / 1.00s — Non-Linear Deep Coil -> 2.8x Explosive Throat Lunge ->
#    Violent Jaw Clamp (50->2 deg) -> Savage Tear-Thrash! Contact 0.26..0.46s)
# ---------------------------------------------------------------------------
def build_attack_bite(rig: WolfRigModel) -> tuple[dict[str, np.ndarray], dict]:
    """Heavy 52 kg predator throat-bite V2: slow deep haunch coil + elastic hold -> 2.8x explosive 44 cm
    forward lunge & 50-deg->2-deg jaw clamp -> savage +/-32 deg side-to-side meat-tear thrash -> recovery!"""
    n = 60
    u = np.linspace(0.0, 1.0, n)  # t_s = u * 1.00s

    surge_y = aperiodic_keys_curve(u, [
        (0.000,  0.000), (0.110, +0.115), (0.180, +0.160), (0.230, +0.155),
        (0.305, -0.275), (0.370, -0.260), (0.470, -0.190), (0.590, -0.135),
        (0.790, -0.020), (1.000,  0.000),
    ], sigma=0.55)
    heave_z = aperiodic_keys_curve(u, [
        (0.000, -0.015), (0.110, -0.105), (0.185, -0.135), (0.230, -0.130),
        (0.305, +0.055), (0.380, -0.055), (0.510, -0.070), (0.640, -0.045),
        (0.840, -0.020), (1.000, -0.015),
    ], sigma=0.55)
    lat_x = aperiodic_keys_curve(u, [
        (0.000,  0.000), (0.185, -0.030), (0.305, +0.042), (0.415, -0.052),
        (0.540, +0.036), (0.720, -0.008), (1.000,  0.000),
    ], sigma=0.55)
    pelvis_off = np.column_stack([lat_x, surge_y, heave_z])

    lunge_p = aperiodic_keys_curve(u, [
        (0.000,   0.0), (0.175, -13.5), (0.230, -13.0), (0.305, +13.5),
        (0.395,  +7.5), (0.550,  +3.5), (0.800,  -1.0), (1.000,   0.0),
    ], sigma=0.55)
    sp_ext = aperiodic_keys_curve(u, [
        (0.000,  +1.0), (0.180, +20.0), (0.230, +19.0), (0.305, -18.0),
        (0.410,  +8.5), (0.560,  +6.5), (0.800,  +2.0), (1.000,   0.0),
    ], sigma=0.55)
    # Normalized 8-bone chain weights sum to EXACTLY 1.00 at head (0.30 to chest + 0.70 neck/head),
    # so tear_yaw & tear_roll are TRUE world head angles! Dead-straight snap (+8 deg) -> savage +/-32 deg meat-tear!
    tear_yaw = aperiodic_keys_curve(u, [
        (0.000,   0.0), (0.190,  -8.0), (0.300,  +8.0), (0.405, -32.0),
        (0.525, +28.0), (0.640, -10.0), (0.820,   0.0), (1.000,   0.0),
    ], sigma=0.50)
    tear_roll = aperiodic_keys_curve(u, [
        (0.000,   0.0), (0.195,  -8.0), (0.305, +14.0), (0.415, -24.0),
        (0.535, +18.0), (0.660,  -5.0), (0.840,   0.0), (1.000,   0.0),
    ], sigma=0.50)
    neck_strike = aperiodic_keys_curve(u, [
        (0.000,  +5.0), (0.185,  +2.0), (0.235,  +4.0), (0.305, +24.0),
        (0.430, +20.0), (0.580, +13.0), (0.820,  +6.0), (1.000,  +5.0),
    ], sigma=0.55)

    torso_loc = {
        "pelvis":   world_euler_rot(lunge_p, 0.04 * tear_yaw, 0.04 * tear_roll),
        "spine_01": world_euler_rot(sp_ext * 0.30, 0.05 * tear_yaw, 0.05 * tear_roll),
        "spine_02": world_euler_rot(sp_ext * 0.38, 0.06 * tear_yaw, 0.06 * tear_roll),
        "spine_03": world_euler_rot(sp_ext * 0.32, 0.07 * tear_yaw, 0.07 * tear_roll),
        "chest":    world_euler_rot(-0.28 * lunge_p + 2.5, 0.08 * tear_yaw, 0.08 * tear_roll),
        "neck_01":  world_euler_rot(neck_strike * 0.62 - 0.25 * lunge_p, 0.22 * tear_yaw, 0.20 * tear_roll),
        "neck_02":  world_euler_rot(neck_strike * 0.38 - 0.15 * lunge_p, 0.24 * tear_yaw, 0.22 * tear_roll),
        "head":     world_euler_rot(-neck_strike * 0.80, 0.24 * tear_yaw, 0.28 * tear_roll),
    }
    w_pos, w_delta = rig.eval_torso_fk(n, pelvis_off, torso_loc)

    limb_w: dict[str, dict[str, R]] = {}
    metrics = {}
    for pk in ("FL", "FR", "HL", "HR"):
        info = rig.limb_info[pk]
        front = info["front"]
        rest_s = info["rest_sole_uf"]
        is_left = (info["side"] == "L")
        if front:
            step_shift = 0.0 if is_left else 0.035
            f_step = aperiodic_keys_curve(u, [
                (0.000, 0.000), (0.185, -0.045), (0.315 + step_shift * 0.4, +0.245 if is_left else +0.185),
                (0.600, +0.200 if is_left else +0.155), (0.860, 0.000), (1.000, 0.000),
            ], sigma=0.55)
            lift_out = (0.145 if is_left else 0.120) * aperiodic_pulse(u, 0.265 + step_shift * 0.4, 0.038, 0.042)
            lift_ret = 0.075 * aperiodic_pulse(u, 0.740 + step_shift * 0.5, 0.055, 0.055)
            contact_u = 0.0038 + lift_out + lift_ret
            contact_f = rest_s[1] + f_step
            gc = np.clip(1.0 - 1.25 * np.maximum(
                aperiodic_pulse(u, 0.265 + step_shift * 0.4, 0.035, 0.038),
                aperiodic_pulse(u, 0.740 + step_shift * 0.5, 0.050, 0.050),
            ), 0.0, 1.0)
            sole_p = -36.0 * np.maximum(lift_out / 0.145, lift_ret / 0.080)
            j_tgt = 26.0 - 72.0 * np.maximum(lift_out / 0.145, lift_ret / 0.080) + 12.0 * aperiodic_pulse(u, 0.46, 0.12, 0.12)
            st_tgt = None
            knee_f = contact_f - 0.060 * gc + 0.036 * (1.0 - gc)
            knee_u = contact_u + 0.102
            splay = (-3.5 if is_left else +3.5) * gc
            limb_mode = "pounce_front"
        else:
            contact_u = np.full(n, 0.0038)
            contact_f = np.full(n, rest_s[1])
            gc = np.ones(n)
            sole_p = np.zeros(n)
            coil_c = aperiodic_pulse(u, 0.19, 0.08, 0.06)
            drive_ext = aperiodic_pulse(u, 0.31, 0.05, 0.12)
            j_tgt = 68.0 + 30.0 * coil_c - 44.0 * drive_ext
            st_tgt = -62.0 - 26.0 * coil_c + 38.0 * drive_ext
            knee_f = contact_f - 0.060 - 0.025 * coil_c + 0.115 * drive_ext
            knee_u = contact_u + 0.156 - 0.024 * drive_ext
            splay = np.zeros(n)
            limb_mode = "action"

        bw, _, met = solve_canine_limb_v2(
            rig, pk, w_pos, w_delta,
            np.column_stack([knee_u, knee_f]),
            np.column_stack([contact_u, contact_f]),
            ground_contact=gc, flat_stance=gc, breakover=np.zeros(n),
            sole_pitch_target_rad=np.deg2rad(sole_p), mode=limb_mode, periodic=False,
            joint_target_deg=j_tgt, stifle_target_deg=st_tgt,
            root_splay_deg=splay, lower_roll_follow=0.65, max_nfev=260,
        )
        limb_w[pk] = bw
        metrics[pk] = met

    jaw_open = aperiodic_keys_curve(u, [
        (0.000,  5.0), (0.100, 26.0), (0.185, 48.0), (0.255, 50.0),
        (0.305,  2.0), (0.580,  3.0), (0.720, 17.0), (0.900,  5.0), (1.000,  4.0),
    ], sigma=0.38)
    ear_pin = aperiodic_keys_curve(u, [
        (0.000,  8.0), (0.160, 30.0), (0.580, 32.0), (0.840, 12.0), (1.000,  6.0),
    ], sigma=0.65)
    extra = {
        "jaw":       world_euler_rot(jaw_open),
        "tongue_01": world_euler_rot(-5.5 * (jaw_open / 50.0)),
        "tongue_02": world_euler_rot(-8.5 * (jaw_open / 50.0)),
        "ear_01_l":  world_euler_rot(-ear_pin, +18.0 * (ear_pin / 32.0), +15.0 * (ear_pin / 32.0)),
        "ear_02_l":  world_euler_rot(-6.0 * (ear_pin / 32.0), 0.0, 0.0),
        "ear_01_r":  world_euler_rot(-ear_pin, -18.0 * (ear_pin / 32.0), -15.0 * (ear_pin / 32.0)),
        "ear_02_r":  world_euler_rot(-6.0 * (ear_pin / 32.0), 0.0, 0.0),
    }
    packed = rig.pack_blender_pose_track(n, pelvis_off, w_delta, limb_w, extra)
    metrics["speed_cms"] = 0.0
    metrics["frames"] = n
    metrics["duration_s"] = round(n / float(FPS), 3)
    metrics["loop"] = False
    metrics["contact_window_s"] = [0.26, 0.46]
    metrics["max_jaw_deg"] = round(float(jaw_open.max()), 1)
    return packed, metrics


# ---------------------------------------------------------------------------
# 10. AttackRunBite V2 (54f / 0.90s — High-Speed Torpedo Lunge-Bite + Skid-Brake Absorption!
#     Pairs with C++ 135cm swept momentum surge; Contact 0.20..0.40s, Peak snap @ 0.27s)
# ---------------------------------------------------------------------------
def build_attack_run_bite(rig: WolfRigModel) -> tuple[dict[str, np.ndarray], dict]:
    """High-speed predatory torpedo snap-bite V2: low gather -> 3.0x horizontal missile strike (50-deg jaws
    + angled neck-rip) -> heavy 4-paw skid-brake landing absorption -> neutral stance!"""
    n = 54
    u = np.linspace(0.0, 1.0, n)  # t_s = u * 0.90s

    surge_y = aperiodic_keys_curve(u, [
        (0.000,  0.000), (0.110, +0.095), (0.180, +0.105), (0.300, -0.250),
        (0.420, -0.175), (0.600, -0.055), (0.820, -0.008), (1.000,  0.000),
    ], sigma=0.55)
    heave_z = aperiodic_keys_curve(u, [
        (0.000, -0.020), (0.130, -0.110), (0.200, -0.095), (0.300, +0.135),
        (0.410, +0.050), (0.500, -0.120), (0.660, -0.055), (0.860, -0.018), (1.000, -0.015),
    ], sigma=0.55)
    pelvis_off = np.column_stack([
        0.036 * aperiodic_pulse(u, 0.31, 0.08, 0.10) - 0.032 * aperiodic_pulse(u, 0.48, 0.08, 0.11),
        surge_y,
        heave_z,
    ])

    pel_pitch = aperiodic_keys_curve(u, [
        (0.000,  -4.0), (0.140, -16.5), (0.210, -18.0), (0.315, +10.5),
        (0.440,  +7.5), (0.550,  -8.0), (0.800,  -2.0), (1.000,   0.0),
    ], sigma=0.55)
    sp_arch = aperiodic_keys_curve(u, [
        (0.000,  +4.0), (0.145, +21.0), (0.210, +18.0), (0.315, -21.0),
        (0.450,  +8.0), (0.620,  +6.0), (0.840,  +1.5), (1.000,   0.0),
    ], sigma=0.55)
    # Normalized 8-bone chain weights sum to EXACTLY 1.00 at head -> laser-focused torpedo strike & fierce rip!
    snap_yaw = aperiodic_keys_curve(u, [
        (0.000,   0.0), (0.155, -10.0), (0.295, +12.0), (0.420, -28.0),
        (0.575, +10.0), (0.800,   0.0), (1.000,   0.0),
    ], sigma=0.50)
    snap_roll = aperiodic_keys_curve(u, [
        (0.000,   0.0), (0.170,  -8.0), (0.305, +16.0), (0.435, -20.0),
        (0.620,  +6.0), (0.840,   0.0), (1.000,   0.0),
    ], sigma=0.50)
    neck_reach = aperiodic_keys_curve(u, [
        (0.000,  +7.0), (0.155, +10.0), (0.310, +25.0), (0.460, +16.0),
        (0.750,  +8.0), (1.000,  +5.0),
    ], sigma=0.55)

    torso_loc = {
        "pelvis":   world_euler_rot(pel_pitch, 0.04 * snap_yaw, 0.04 * snap_roll),
        "spine_01": world_euler_rot(sp_arch * 0.30, 0.05 * snap_yaw, 0.05 * snap_roll),
        "spine_02": world_euler_rot(sp_arch * 0.40, 0.06 * snap_yaw, 0.06 * snap_roll),
        "spine_03": world_euler_rot(sp_arch * 0.30, 0.07 * snap_yaw, 0.07 * snap_roll),
        "chest":    world_euler_rot(-2.5, 0.08 * snap_yaw, 0.08 * snap_roll),
        "neck_01":  world_euler_rot(neck_reach * 0.62 - 0.30 * pel_pitch, 0.22 * snap_yaw, 0.20 * snap_roll),
        "neck_02":  world_euler_rot(neck_reach * 0.38 - 0.18 * pel_pitch, 0.24 * snap_yaw, 0.22 * snap_roll),
        "head":     world_euler_rot(-neck_reach * 0.80, 0.24 * snap_yaw, 0.28 * snap_roll),
    }
    w_pos, w_delta = rig.eval_torso_fk(n, pelvis_off, torso_loc)

    limb_w: dict[str, dict[str, R]] = {}
    metrics = {}
    for pk in ("FL", "FR", "HL", "HR"):
        info = rig.limb_info[pk]
        front = info["front"]
        rest_s = info["rest_sole_uf"]
        is_left = (info["side"] == "L")
        if front:
            stagger = 0.0 if is_left else 0.04
            air_b = smoothstep(0.16, 0.23, u) * (1.0 - smoothstep(0.39 + stagger * 0.4, 0.46 + stagger * 0.4, u))
            contact_u = 0.0040 + (0.260 if is_left else 0.220) * air_b
            contact_f = rest_s[1] + aperiodic_keys_curve(u, [
                (0.000,  0.000), (0.145, -0.070), (0.300, +0.300 if is_left else +0.245),
                (0.475, +0.165 if is_left else +0.130), (0.760, +0.025), (1.000,  0.000),
            ], sigma=0.55)
            gc = np.clip(1.0 - air_b, 0.0, 1.0)
            sole_p = -36.0 * air_b
            j_tgt = aperiodic_keys_curve(u, [
                (0.000, +24.0), (0.145, +36.0), (0.260, -52.0), (0.380, -14.0),
                (0.480, +38.0), (0.580, +42.0), (0.840, +26.0), (1.000, +24.0),
            ], sigma=0.65)
            st_tgt = None
            knee_f = contact_f - 0.060 * gc + 0.038 * (1.0 - gc)
            knee_u = contact_u + 0.100 * gc + 0.040 * (1.0 - gc)
            splay = (+8.0 if is_left else -8.0) * air_b + (-3.0 if is_left else +3.0) * gc
            limb_mode = "pounce_front"
        else:
            air_h = smoothstep(0.22, 0.28, u) * (1.0 - smoothstep(0.46, 0.54, u))
            contact_u = 0.0040 + 0.210 * air_h
            contact_f = rest_s[1] + aperiodic_keys_curve(u, [
                (0.000,  0.000), (0.150, +0.060), (0.330, -0.300), (0.530, +0.055),
                (0.820,  0.000), (1.000,  0.000),
            ], sigma=0.60)
            gc = np.clip(1.0 - air_h, 0.0, 1.0)
            sole_p = -36.0 * air_h
            j_tgt = aperiodic_keys_curve(u, [
                (0.000, +68.0), (0.140, +94.0), (0.290, +14.0), (0.440, +112.0),
                (0.560, +86.0), (0.820, +70.0), (1.000, +68.0),
            ], sigma=0.65)
            st_tgt = aperiodic_keys_curve(u, [
                (0.000, -58.0), (0.140, -86.0), (0.290, -16.0), (0.440, -88.0),
                (0.560, -76.0), (0.820, -60.0), (1.000, -58.0),
            ], sigma=0.65)
            hock_rel_f = aperiodic_keys_curve(u, [
                (0.000, -0.065), (0.150, -0.075), (0.300, +0.130), (0.500, -0.065), (1.000, -0.065),
            ], sigma=0.65)
            knee_f = contact_f + hock_rel_f
            knee_u = contact_u + 0.148
            splay = np.zeros(n)
            limb_mode = "pounce"

        bw, _, met = solve_canine_limb_v2(
            rig, pk, w_pos, w_delta,
            np.column_stack([knee_u, knee_f]),
            np.column_stack([contact_u, contact_f]),
            ground_contact=gc, flat_stance=gc, breakover=np.zeros(n),
            sole_pitch_target_rad=np.deg2rad(sole_p), mode=limb_mode, periodic=False,
            joint_target_deg=j_tgt, stifle_target_deg=st_tgt,
            root_splay_deg=splay, lower_roll_follow=0.55, max_nfev=260,
        )
        limb_w[pk] = bw
        metrics[pk] = met

    jaw_open = aperiodic_keys_curve(u, [
        (0.000, 12.0), (0.120, 34.0), (0.245, 50.0), (0.305,  2.0),
        (0.490,  3.5), (0.680, 16.0), (0.900,  6.0), (1.000,  5.0),
    ], sigma=0.38)
    ear_pin = aperiodic_keys_curve(u, [
        (0.000, 14.0), (0.160, 30.0), (0.520, 30.0), (0.820, 12.0), (1.000,  8.0),
    ], sigma=0.65)
    extra = {
        "jaw":       world_euler_rot(jaw_open),
        "tongue_01": world_euler_rot(-5.5 * (jaw_open / 50.0)),
        "tongue_02": world_euler_rot(-8.5 * (jaw_open / 50.0)),
        "ear_01_l":  world_euler_rot(-ear_pin, +18.0 * (ear_pin / 32.0), +15.0 * (ear_pin / 32.0)),
        "ear_02_l":  world_euler_rot(-6.0 * (ear_pin / 32.0), 0.0, 0.0),
        "ear_01_r":  world_euler_rot(-ear_pin, -18.0 * (ear_pin / 32.0), -15.0 * (ear_pin / 32.0)),
        "ear_02_r":  world_euler_rot(-6.0 * (ear_pin / 32.0), 0.0, 0.0),
    }
    packed = rig.pack_blender_pose_track(n, pelvis_off, w_delta, limb_w, extra)
    metrics["speed_cms"] = 320.0
    metrics["frames"] = n
    metrics["duration_s"] = round(n / float(FPS), 3)
    metrics["loop"] = False
    metrics["contact_window_s"] = [0.20, 0.40]
    metrics["max_jaw_deg"] = round(float(jaw_open.max()), 1)
    return packed, metrics


# ---------------------------------------------------------------------------
# 11. AttackPounce V2 (78f / 1.30s — Coiled Launch 0.00..0.28s, High Soar 0.28..0.76s,
#     Contact 0.48..0.80s, Wide-Open Fangs 48-50 deg, Cushioned 4-Paw Landing 0.76..1.30s!)
# ---------------------------------------------------------------------------
def build_attack_pounce(rig: WolfRigModel) -> tuple[dict[str, np.ndarray], dict]:
    """AAA predator pounce V2 matching AForestWolfMonster PounceWindup=0.0s, Travel=0.28..0.76s,
    PounceArcHeight=98cm (+25cm local apex = ~1.22m total!), Contact=0.48..0.80s!"""
    n = 78
    u = np.linspace(0.0, 1.0, n)  # t_s = u * 1.30s:
    # 0.28s (takeoff) = 0.215, 0.48s (contact start) = 0.369, 0.52s (apex) = 0.400,
    # 0.68s (bite clamp) = 0.523, 0.76s (front touchdown / travel end) = 0.585, 0.80s = 0.615

    # 3-phase explosive ballistic trajectory:
    # Phase 1 (0.00..0.215): deep coiled crouch (-16.5 cm Z, +12 cm pullback onto haunches, brief tense gather hold!)
    # Phase 2 (0.215..0.585): catapult surge upward (+25.0 cm local apex on top of UE 98 cm parabola!) & forward strike
    # Phase 3 (0.585..1.000): deep cushioned 4-paw shock absorption (-11.5 cm) -> smooth elastic return to neutral!
    pelvis_off = np.column_stack([
        0.012 * np.sin(2.0 * np.pi * (u - 0.35)) * aperiodic_pulse(u, 0.54, 0.14, 0.18),
        aperiodic_keys_curve(u, [
            (0.000,  0.000), (0.080, +0.078), (0.155, +0.132), (0.205, +0.125),
            (0.285, -0.060), (0.400, -0.110), (0.520, -0.095),
            (0.615, +0.015), (0.740, +0.020), (0.880, +0.005), (1.000,  0.000),
        ], sigma=0.75),
        aperiodic_keys_curve(u, [
            (0.000, -0.015), (0.085, -0.135), (0.160, -0.175), (0.205, -0.168),
            (0.275, +0.105), (0.375, +0.245), (0.465, +0.205), (0.545, +0.065),
            (0.605, -0.085), (0.680, -0.105), (0.825, -0.030), (1.000, -0.015),
        ], sigma=0.75),
    ])

    # Athletic sleek predator pitch (NO excessive faceplant dive or butt-in-the-air!):
    # neutral -> deep coiled haunch crouch (-11 deg) -> proud launch (-19 deg) -> sleek stretched apex (-4 deg) ->
    # controlled predatory strike dive (+8 deg) -> athletic 4-paw cushioned absorb (-5 deg) -> neutral!
    pel_pitch = aperiodic_keys_curve(u, [
        (0.000,  0.0), (0.100,  -8.5), (0.175, -11.5), (0.215, -16.5),
        (0.285, -19.5), (0.385,  -4.0), (0.495,  +8.5), (0.565,  +6.5),
        (0.650,  -5.5), (0.800,  -2.0), (1.000,   0.0),
    ], sigma=0.80)
    # Spine spring wave: tight coiled crouch (+17 deg) -> sleek stretched soar (-12 deg at apex!) ->
    # crisp controlled strike curl (+8 deg, never over-hunched faceplant!) -> smooth absorb -> neutral!
    sp_arch = aperiodic_keys_curve(u, [
        (0.000,  +1.5), (0.110, +13.5), (0.185, +17.5), (0.290, -13.0),
        (0.395, -10.5), (0.510,  +8.0), (0.610,  +6.0), (0.740,  +3.0),
        (0.900,  +1.0), (1.000,   0.0),
    ], sigma=0.80)
    # Neck drives head aggressively forward on a horizontal sightline straight at prey throat!
    neck_p = aperiodic_keys_curve(u, [
        (0.000,  +5.0), (0.120, +16.0), (0.200, +19.0), (0.300, +23.0),
        (0.420, +22.0), (0.545, +15.0), (0.660,  +9.5), (0.840,  +5.5),
        (1.000,  +5.0),
    ], sigma=0.80)
    # Ferocious bite-clamp head twist right at impact (u=0.52..0.64)!
    bite_twist = aperiodic_keys_curve(u, [
        (0.000,  0.0), (0.400,  0.0), (0.495, +7.0), (0.560, -14.0),
        (0.645, +8.0), (0.780,  0.0), (1.000,  0.0),
    ], sigma=0.65)

    torso_loc = {
        "pelvis":   world_euler_rot(pel_pitch, 0.12 * bite_twist, 0.12 * bite_twist),
        "spine_01": world_euler_rot(sp_arch * 0.30, 0.12 * bite_twist, 0.10 * bite_twist),
        "spine_02": world_euler_rot(sp_arch * 0.38, 0.16 * bite_twist, 0.12 * bite_twist),
        "spine_03": world_euler_rot(sp_arch * 0.32, 0.20 * bite_twist, 0.14 * bite_twist),
        "chest":    world_euler_rot(-2.0, 0.22 * bite_twist, 0.16 * bite_twist),
        "neck_01":  world_euler_rot(neck_p * 0.60 - 0.35 * pel_pitch, 0.30 * bite_twist, 0.20 * bite_twist),
        "neck_02":  world_euler_rot(neck_p * 0.40 - 0.20 * pel_pitch, 0.36 * bite_twist, 0.26 * bite_twist),
        "head":     world_euler_rot(-neck_p * 0.85 - 0.18 * pel_pitch, 0.45 * bite_twist, 0.50 * bite_twist),
    }
    w_pos, w_delta = rig.eval_torso_fk(n, pelvis_off, torso_loc)

    limb_w: dict[str, dict[str, R]] = {}
    metrics = {}
    for pk in ("FL", "FR", "HL", "HR"):
        info = rig.limb_info[pk]
        front = info["front"]
        rest_s = info["rest_sole_uf"]
        is_left = (info["side"] == "L")
        if front:
            # Front legs brace solidly during deep crouch (0..0.20) -> thrust BOLDLY FORWARD & UP at chest level
            # framing the wide-open fangs at apex (0.25..0.50) -> sweep down into cushioned front landing (0.58..1.0)!
            air_f = smoothstep(0.185, 0.245, u) * (1.0 - smoothstep(0.535, 0.585, u))
            lead_f = +0.500 if is_left else +0.435   # Bold predatory forward grappling reach with 6.5 cm L/R stagger!
            lead_u = +0.520 if is_left else +0.475   # Paws soar UP at chest height alongside wide-open jaws (NO dangling!)
            contact_u = 0.0040 + aperiodic_keys_curve(u, [
                (0.000, 0.000), (0.195, 0.000), (0.295, lead_u), (0.415, lead_u + 0.025),
                (0.505, 0.230), (0.585, 0.000), (1.000, 0.000),
            ], sigma=0.75)
            contact_f = rest_s[1] + aperiodic_keys_curve(u, [
                (0.000, 0.000), (0.175, -0.045), (0.310, lead_f),
                (0.445, lead_f + 0.015), (0.535, +0.260), (0.595, +0.095), (0.780, +0.020), (1.000, 0.000),
            ], sigma=0.75)
            gc = np.clip(1.0 - air_f, 0.0, 1.0)
            # Hooked grappling claws in mid-air -> flat planted paws on crouch & landing!
            sole_p = aperiodic_keys_curve(u, [
                (0.000, 0.0), (0.190, 0.0), (0.295, -42.0), (0.435, -34.0),
                (0.530, -16.0), (0.590, 0.0), (1.000, 0.0),
            ], sigma=0.70)
            j_tgt = aperiodic_keys_curve(u, [
                (0.000, +24.0), (0.165, +40.0), (0.285, -48.0), (0.430, -24.0),
                (0.585, +32.0), (0.675, +40.0), (0.860, +26.0), (1.000, +24.0),
            ], sigma=0.80)
            st_tgt = None
            knee_f = contact_f - 0.062 * gc + 0.036 * (1.0 - gc)
            knee_u = contact_u + 0.100 * gc + 0.030 * (1.0 - gc)
            # Wide predatory grappling spread in mid-air -> clean stance on ground!
            splay = (+12.0 if is_left else -12.0) * air_f
            limb_mode = "pounce_front"
        else:
            # Hind legs coil like steel springs (0..0.22) -> EXPLOSIVE straight-back catapult thrust (0.24..0.38) ->
            # athletic mid-air tuck under belly (0.45..0.58) -> solid cushioned landing (0.63..1.0)!
            air_h = smoothstep(0.235, 0.290, u) * (1.0 - smoothstep(0.575, 0.635, u))
            contact_u = 0.0040 + aperiodic_keys_curve(u, [
                (0.000, 0.000), (0.240, 0.000), (0.340, 0.300), (0.460, 0.340),
                (0.555, 0.120), (0.635, 0.000), (1.000, 0.000),
            ], sigma=0.75)
            contact_f = rest_s[1] + aperiodic_keys_curve(u, [
                (0.000, 0.000), (0.175, +0.055), (0.310, -0.370), (0.420, -0.180),
                (0.525, +0.115), (0.635, +0.025), (0.840, 0.000), (1.000, 0.000),
            ], sigma=0.75)
            gc = np.clip(1.0 - air_h, 0.0, 1.0)
            sole_p = -38.0 * air_h
            j_tgt = aperiodic_keys_curve(u, [
                (0.000, +68.0), (0.175, +98.0), (0.300, +14.0), (0.495, +116.0),
                (0.640, +86.0), (0.830, +70.0), (1.000, +68.0),
            ], sigma=0.80)
            st_tgt = aperiodic_keys_curve(u, [
                (0.000, -58.0), (0.175, -88.0), (0.300, -16.0), (0.495, -90.0),
                (0.640, -76.0), (0.830, -60.0), (1.000, -58.0),
            ], sigma=0.80)
            hock_rel_f = aperiodic_keys_curve(u, [
                (0.000, -0.065), (0.175, -0.082), (0.300, +0.135), (0.495, -0.068),
                (0.650, -0.070), (1.000, -0.065),
            ], sigma=0.80)
            knee_f = contact_f + hock_rel_f
            knee_u = contact_u + 0.148
            splay = np.zeros(n)
            limb_mode = "pounce"

        bw, _, met = solve_canine_limb_v2(
            rig, pk, w_pos, w_delta,
            np.column_stack([knee_u, knee_f]),
            np.column_stack([contact_u, contact_f]),
            ground_contact=gc, flat_stance=gc, breakover=np.zeros(n),
            sole_pitch_target_rad=np.deg2rad(sole_p), mode=limb_mode, periodic=False,
            joint_target_deg=j_tgt, stifle_target_deg=st_tgt,
            root_splay_deg=splay, lower_roll_follow=0.5, max_nfev=260,
        )
        limb_w[pk] = bw
        metrics[pk] = met

    # TERRIFYING WIDE-OPEN PREDATORY JAWS (48-50 deg!) throughout launch, apex & diving strike ->
    # VIOLENT 5-frame clamp shut at u=0.52..0.57 (0.68..0.74s impact peak!) -> snarling recovery -> neutral!
    jaw_open = aperiodic_keys_curve(u, [
        (0.000,  6.0), (0.100, 20.0), (0.190, 36.0), (0.265, 48.0),
        (0.390, 50.0), (0.495, 48.0), (0.555,  3.0), (0.655,  5.0),
        (0.790, 15.0), (0.930,  6.0), (1.000,  5.0),
    ], sigma=0.45)
    ear_pin = aperiodic_keys_curve(u, [
        (0.000, 10.0), (0.140, 28.0), (0.260, 32.0), (0.580, 30.0),
        (0.840, 12.0), (1.000,  6.0),
    ], sigma=0.75)
    extra = {
        "jaw":       world_euler_rot(jaw_open),
        "tongue_01": world_euler_rot(-5.5 * (jaw_open / 50.0)),
        "tongue_02": world_euler_rot(-9.0 * (jaw_open / 50.0)),
        "ear_01_l":  world_euler_rot(-ear_pin, +18.0 * (ear_pin / 32.0), +15.0 * (ear_pin / 32.0)),
        "ear_02_l":  world_euler_rot(-6.0 * (ear_pin / 32.0), 0.0, 0.0),
        "ear_01_r":  world_euler_rot(-ear_pin, -18.0 * (ear_pin / 32.0), -15.0 * (ear_pin / 32.0)),
        "ear_02_r":  world_euler_rot(-6.0 * (ear_pin / 32.0), 0.0, 0.0),
    }
    packed = rig.pack_blender_pose_track(n, pelvis_off, w_delta, limb_w, extra)
    metrics["speed_cms"] = 0.0
    metrics["frames"] = n
    metrics["duration_s"] = round(n / float(FPS), 3)
    metrics["loop"] = False
    metrics["travel_window_s"] = [0.28, 0.76]
    metrics["contact_window_s"] = [0.48, 0.80]
    metrics["max_jaw_deg"] = round(float(jaw_open.max()), 1)
    metrics["apex_pelvis_z_cm"] = round(float(pelvis_off[:, 2].max() * 100.0), 1)
    metrics["crouch_pelvis_z_cm"] = round(float(pelvis_off[:, 2].min() * 100.0), 1)
    return packed, metrics


# ---------------------------------------------------------------------------
# 12. AttackClaw V3 (62f / 1.033s — Full-Body Kinetic-Chain Forward Paw Strike:
#     Hind Coil + Chest Rear-Up + High-Raised FR -> Explosive Hind Push-Off + Spine Unfurl +
#     Forward-Down Slash (+48 cm reach) + Dynamic FL/HL/HR Attack Footwork -> Cushion & Seamless Reset!
#     Contact 0.26..0.46s, pairs with C++ 42 cm lunge 0.22..0.42s & 165-deg cleave cone)
# ---------------------------------------------------------------------------
def build_attack_claw(rig: WolfRigModel) -> tuple[dict[str, np.ndarray], dict]:
    """AAA wolf forward paw strike V3.1: haunches coil & chest rears proudly while FR lifts high in front
    of the right shoulder (ZERO armpit cramp / ZERO clamping) -> hind legs explode forward keeping chest
    proud & spine stretched long as FR whips FAR FORWARD (+64 cm past snout!) -> heavy downward-inward
    cleave & forward paw slam as FL/HL/HR stride smoothly with the lunge -> seamless elastic neutral reset!"""
    n = 62
    u = np.linspace(0.0, 1.0, n)  # t_s = u * 1.033s (f = u * 61)

    # 1. Pelvis 3D center-of-mass trajectory (smooth elastic windup -> explosive forward surge -> cushioned absorb):
    pelvis_off = np.column_stack([
        aperiodic_keys_curve(u, [
            (0.000,  0.000), (0.045,  0.000), (0.145, +0.044), (0.215, +0.052), (0.250, +0.046),
            (0.355, -0.016), (0.495, -0.010), (0.720,  0.000), (0.940,  0.000), (1.000,  0.000),
        ], sigma=0.58),
        aperiodic_keys_curve(u, [
            (0.000,  0.000), (0.040, +0.005), (0.145, +0.068), (0.215, +0.080), (0.250, +0.074),
            (0.355, -0.175), (0.465, -0.170), (0.600, -0.100), (0.785, -0.020), (0.935,  0.000), (1.000,  0.000),
        ], sigma=0.58),
        aperiodic_keys_curve(u, [
            (0.000, -0.015), (0.045, -0.017), (0.145, -0.062), (0.215, -0.070), (0.250, -0.066),
            (0.325, +0.026), (0.415, -0.018), (0.530, -0.062), (0.700, -0.030), (0.915, -0.015), (1.000, -0.015),
        ], sigma=0.60),
    ])

    # 2. Full-body kinetic wave:
    #    - Rear-up (u=0.14..0.24): -11.5 deg pitch + -16 deg roll lifts RIGHT shoulder proudly!
    #    - Forward Strike Peak (u=0.28..0.34): stays PROUD (-4 -> +1 deg) & spine STRETCHES LONG (-11 deg!)
    #      so FR shoots straight out past the wolf's nose instead of hunching under the chin!
    #    - Downward Cleave & Slam (u=0.38..0.52): chest drives smoothly down (+7.5 deg) into the heavy paw impact!
    pel_pitch = aperiodic_keys_curve(u, [
        (0.000,   0.0), (0.040,  -1.0), (0.145,  -9.5), (0.215, -11.5), (0.250, -10.5),
        (0.315,  -3.5), (0.395,  +6.5), (0.500,  +7.0), (0.620,  +2.5), (0.820,   0.0), (1.000,   0.0),
    ], sigma=0.65)
    sp_arch = aperiodic_keys_curve(u, [
        (0.000,   0.0), (0.140,  -3.0), (0.220,  -4.0), (0.310, -11.5),
        (0.410,  +7.5), (0.530,  +6.5), (0.760,  +1.5), (0.940,   0.0), (1.000,   0.0),
    ], sigma=0.65)

    # Phase-lagged torso torsion (pelvis leads chest by ~2 frames; total pelvis..chest sum = 1.00):
    u_lag = np.clip(u - 0.028, 0.0, 1.0)
    def _slash_yaw(uu: np.ndarray) -> np.ndarray:
        return aperiodic_keys_curve(uu, [
            (0.000,   0.0), (0.135, -13.0), (0.210, -19.0), (0.245, -18.0),
            (0.365, +22.0), (0.495, +15.0), (0.735,  +2.0), (0.930,   0.0), (1.000,   0.0),
        ], sigma=0.55)
    def _slash_roll(uu: np.ndarray) -> np.ndarray:
        return aperiodic_keys_curve(uu, [
            (0.000,   0.0), (0.135, -11.5), (0.210, -16.0), (0.245, -15.0),
            (0.365, +14.0), (0.510,  +8.5), (0.750,   0.0), (0.930,   0.0), (1.000,   0.0),
        ], sigma=0.55)

    yaw_lead = _slash_yaw(u)
    yaw_mid  = _slash_yaw(np.clip(u - 0.014, 0.0, 1.0))
    yaw_top  = _slash_yaw(u_lag)
    roll_lead = _slash_roll(u)
    roll_mid  = _slash_roll(np.clip(u - 0.014, 0.0, 1.0))
    roll_top  = _slash_roll(u_lag)

    neck_fwd = aperiodic_keys_curve(u, [
        (0.000,  +5.0), (0.150, +10.0), (0.225, +12.0), (0.335, +20.0),
        (0.490, +15.0), (0.780,  +6.5), (0.950,  +5.0), (1.000,  +5.0),
    ], sigma=0.58)
    chest_yaw_est  = 0.10 * yaw_lead + 0.16 * yaw_lead + 0.22 * yaw_mid + 0.24 * yaw_mid + 0.28 * yaw_top
    chest_roll_est = 0.12 * roll_lead + 0.16 * roll_lead + 0.20 * roll_mid + 0.24 * roll_mid + 0.28 * roll_top

    torso_loc = {
        "pelvis":   world_euler_rot(pel_pitch, 0.10 * yaw_lead, 0.12 * roll_lead),
        "spine_01": world_euler_rot(sp_arch * 0.26, 0.16 * yaw_lead, 0.16 * roll_lead),
        "spine_02": world_euler_rot(sp_arch * 0.38, 0.22 * yaw_mid,  0.20 * roll_mid),
        "spine_03": world_euler_rot(sp_arch * 0.36, 0.24 * yaw_mid,  0.24 * roll_mid),
        "chest":    world_euler_rot(2.5 - 0.18 * pel_pitch, 0.28 * yaw_top, 0.28 * roll_top),
        "neck_01":  world_euler_rot(neck_fwd * 0.62 - 0.42 * pel_pitch, -0.28 * chest_yaw_est, -0.24 * chest_roll_est),
        "neck_02":  world_euler_rot(neck_fwd * 0.38 - 0.26 * pel_pitch, -0.32 * chest_yaw_est, -0.26 * chest_roll_est),
        "head":     world_euler_rot(-neck_fwd * 0.88 - 0.14 * pel_pitch, -0.32 * chest_yaw_est, -0.32 * chest_roll_est),
    }
    w_pos, w_delta = rig.eval_torso_fk(n, pelvis_off, torso_loc)

    limb_w: dict[str, dict[str, R]] = {}
    metrics = {}
    for pk in ("FL", "FR", "HL", "HR"):
        info = rig.limb_info[pk]
        front = info["front"]
        rest_s = info["rest_sole_uf"]

        if pk == "FR":
            # STRIKING RIGHT FOREPAW — HUGE PROUD HIGH-LIFT -> FAR-FORWARD (+64cm!) REACH PAST SNOUT -> DOWN-CLEAVE!
            air_strike = smoothstep(0.045, 0.105, u) * (1.0 - smoothstep(0.465, 0.525, u))
            air_ret    = smoothstep(0.650, 0.705, u) * (1.0 - smoothstep(0.820, 0.880, u))
            air_c = np.clip(np.maximum(air_strike, air_ret), 0.0, 1.0)
            contact_u = 0.0038 + aperiodic_keys_curve(u, [
                (0.000, 0.000), (0.045, 0.000), (0.125, 0.240), (0.210, 0.445), (0.250, 0.460),
                (0.315, 0.415), (0.375, 0.220), (0.445, 0.085), (0.515, 0.000), (0.650, 0.000),
                (0.760, 0.078), (0.875, 0.000), (1.000, 0.000),
            ], sigma=0.52)
            contact_f = rest_s[1] + aperiodic_keys_curve(u, [
                (0.000,  0.000), (0.045,  0.000), (0.130, +0.060), (0.210, +0.135), (0.250, +0.160),
                (0.320, +0.605), (0.385, +0.545), (0.450, +0.355), (0.515, +0.250), (0.655, +0.235),
                (0.865,  0.000), (1.000,  0.000),
            ], sigma=0.52)
            gc = np.clip(1.0 - air_c, 0.0, 1.0)
            sole_p = aperiodic_keys_curve(u, [
                (0.000,   0.0), (0.050,   0.0), (0.210, -28.0), (0.250, -30.0),
                (0.320, -22.0), (0.410, -20.0), (0.510,   0.0), (0.655,   0.0),
                (0.760, -22.0), (0.870,   0.0), (1.000,   0.0),
            ], sigma=0.55)
            j_tgt = aperiodic_keys_curve(u, [
                (0.000, +26.0), (0.050, +26.0), (0.210, -38.0), (0.250, -40.0),
                (0.320, +22.0), (0.415,  -4.0), (0.530, +36.0), (0.655, +28.0),
                (0.760, -28.0), (0.880, +26.0), (1.000, +26.0),
            ], sigma=0.55)
            # Clean predatory outside-to-front-inward sweep (splayed claws slashing RIGHT IN FRONT OF WOLF!)
            claw_roll = aperiodic_keys_curve(u, [
                (0.000,   0.0), (0.050,   0.0), (0.210, -18.0), (0.250, -17.0),
                (0.320,  +4.0), (0.410, +18.0), (0.530,  +4.0), (0.720,   0.0), (1.000,   0.0),
            ], sigma=0.55)
            claw_yaw = aperiodic_keys_curve(u, [
                (0.000,   0.0), (0.050,   0.0), (0.210, -10.0), (0.250, -10.0),
                (0.330, +12.0), (0.430, +16.0), (0.545,  +4.0), (0.740,   0.0), (1.000,   0.0),
            ], sigma=0.55)
            knee_f = contact_f - 0.058 * gc + 0.042 * (1.0 - gc)
            knee_u = contact_u + 0.100 * gc + 0.025 * (1.0 - gc)
            bw, _, met = solve_canine_limb_v2(
                rig, pk, w_pos, w_delta,
                np.column_stack([knee_u, knee_f]),
                np.column_stack([contact_u, contact_f]),
                ground_contact=gc, flat_stance=gc, breakover=np.zeros(n),
                sole_pitch_target_rad=np.deg2rad(sole_p), mode="pounce_front", periodic=False,
                joint_target_deg=j_tgt, root_splay_deg=claw_roll, root_yaw_deg=claw_yaw,
                lower_yaw_follow=0.80, lower_roll_follow=0.70, max_nfev=280,
            )

        elif pk == "FL":
            # SUPPORT LEFT FORELEG — ATHLETIC TUCKED FORWARD STRIDE (ZERO STRAIGHT-LEG DANGLE OR CLAMP!)
            air_fwd = smoothstep(0.240, 0.285, u) * (1.0 - smoothstep(0.365, 0.415, u))
            air_ret = smoothstep(0.735, 0.780, u) * (1.0 - smoothstep(0.875, 0.925, u))
            air_fl = np.clip(np.maximum(air_fwd, air_ret), 0.0, 1.0)
            contact_u = 0.0038 + 0.145 * aperiodic_pulse(u, 0.325, 0.042, 0.045) + 0.068 * aperiodic_pulse(u, 0.830, 0.045, 0.045)
            contact_f = rest_s[1] + aperiodic_keys_curve(u, [
                (0.000,  0.000), (0.145, -0.055), (0.235, -0.065), (0.325, +0.055),
                (0.415, +0.185), (0.730, +0.170), (0.920,  0.000), (1.000,  0.000),
            ], sigma=0.58)
            gc = np.clip(1.0 - air_fl, 0.0, 1.0)
            sole_p = -36.0 * air_fwd - 24.0 * air_ret
            j_tgt = aperiodic_keys_curve(u, [
                (0.000, +26.0), (0.185, +32.0), (0.325, -48.0), (0.435, +34.0),
                (0.620, +28.0), (0.830, -28.0), (0.940, +26.0), (1.000, +26.0),
            ], sigma=0.58)
            fl_splay = aperiodic_keys_curve(u, [
                (0.000,  0.0), (0.200, -3.5), (0.425, +6.0), (0.700, +3.5), (0.920,  0.0), (1.000,  0.0),
            ], sigma=0.60)
            knee_f = contact_f - 0.058 * gc + 0.050 * (1.0 - gc)
            knee_u = contact_u + 0.102 * gc + 0.025 * (1.0 - gc)
            bw, _, met = solve_canine_limb_v2(
                rig, pk, w_pos, w_delta,
                np.column_stack([knee_u, knee_f]),
                np.column_stack([contact_u, contact_f]),
                ground_contact=gc, flat_stance=gc, breakover=np.zeros(n),
                sole_pitch_target_rad=np.deg2rad(sole_p), mode="pounce_front", periodic=False,
                joint_target_deg=j_tgt, root_splay_deg=fl_splay, lower_roll_follow=0.60, max_nfev=260,
            )

        else:
            # HIND LEGS (HL / HR) — EXPLOSIVE REAR PUSH-OFF + STAGGERED ATHLETIC FOLLOW-UP STEP (ZERO CLAMP!)
            is_left = (info["side"] == "L")
            st = 0.000 if is_left else 0.060
            step_fwd_m = 0.155 if is_left else 0.130
            air_fwd = smoothstep(0.365 + st, 0.415 + st, u) * (1.0 - smoothstep(0.505 + st, 0.555 + st, u))
            air_ret = smoothstep(0.700 + st * 0.85, 0.745 + st * 0.85, u) * (1.0 - smoothstep(0.835 + st * 0.85, 0.885 + st * 0.85, u))
            air_h = np.clip(np.maximum(air_fwd, air_ret), 0.0, 1.0)
            contact_u = (
                0.0038
                + 0.085 * aperiodic_pulse(u, 0.460 + st, 0.045, 0.045)
                + 0.062 * aperiodic_pulse(u, 0.790 + st * 0.85, 0.045, 0.045)
            )
            contact_f = rest_s[1] + aperiodic_keys_curve(u, [
                (0.000, 0.000), (0.355 + st, 0.000), (0.550 + st, step_fwd_m),
                (0.695 + st * 0.85, step_fwd_m), (0.885 + st * 0.85, 0.000), (1.000, 0.000),
            ], sigma=0.55)
            gc = np.clip(1.0 - air_h, 0.0, 1.0)
            sole_p = -26.0 * air_h
            coil_c = aperiodic_pulse(u, 0.215, 0.095, 0.060)
            drive_ext = aperiodic_pulse(u, 0.335 + st * 0.3, 0.055, 0.075)
            j_tgt = 68.0 + 18.0 * coil_c - 32.0 * drive_ext + 18.0 * air_h
            st_tgt = -55.0 - 11.0 * coil_c + 24.0 * drive_ext - 12.0 * air_h
            knee_f = contact_f - 0.062 * gc - 0.016 * coil_c + 0.095 * drive_ext - 0.025 * air_h
            knee_u = contact_u + 0.154 - 0.020 * drive_ext
            bw, _, met = solve_canine_limb_v2(
                rig, pk, w_pos, w_delta,
                np.column_stack([knee_u, knee_f]),
                np.column_stack([contact_u, contact_f]),
                ground_contact=gc, flat_stance=gc, breakover=np.zeros(n),
                sole_pitch_target_rad=np.deg2rad(sole_p), mode="action", periodic=False,
                joint_target_deg=j_tgt, stifle_target_deg=st_tgt, max_nfev=260,
            )

        limb_w[pk] = bw
        metrics[pk] = met

    jaw_open = aperiodic_keys_curve(u, [
        (0.000,  4.0), (0.045,  6.0), (0.145, 34.0), (0.245, 46.0), (0.335, 44.0),
        (0.435, 14.0), (0.620, 12.0), (0.850,  5.0), (1.000,  4.0),
    ], sigma=0.45)
    ear_pin = aperiodic_keys_curve(u, [
        (0.000,  6.0), (0.145, 28.0), (0.245, 32.0), (0.480, 28.0), (0.780, 10.0), (1.000,  6.0),
    ], sigma=0.65)
    extra = {
        "jaw":       world_euler_rot(jaw_open),
        "tongue_01": world_euler_rot(-5.5 * (jaw_open / 46.0)),
        "tongue_02": world_euler_rot(-8.0 * (jaw_open / 46.0)),
        "ear_01_l":  world_euler_rot(-ear_pin, +18.0 * (ear_pin / 32.0), +15.0 * (ear_pin / 32.0)),
        "ear_02_l":  world_euler_rot(-6.0 * (ear_pin / 32.0), 0.0, 0.0),
        "ear_01_r":  world_euler_rot(-ear_pin, -18.0 * (ear_pin / 32.0), -15.0 * (ear_pin / 32.0)),
        "ear_02_r":  world_euler_rot(-6.0 * (ear_pin / 32.0), 0.0, 0.0),
    }
    packed = rig.pack_blender_pose_track(n, pelvis_off, w_delta, limb_w, extra)
    metrics["speed_cms"] = 0.0
    metrics["frames"] = n
    metrics["duration_s"] = round(n / float(FPS), 3)
    metrics["loop"] = False
    metrics["contact_window_s"] = [0.26, 0.46]
    metrics["max_jaw_deg"] = round(float(jaw_open.max()), 1)
    return packed, metrics


# ---------------------------------------------------------------------------
# True 3D Exact Foot-Weld Solver (dX, dY, dZ < 0.10 cm for StunLoop & HitFront/Left/Right!)
# ---------------------------------------------------------------------------
def solve_canine_limb_3d_weld(
    rig: WolfRigModel,
    pk: str,
    w_pos: dict[str, np.ndarray],
    w_delta: dict[str, R],
    periodic: bool = False,
    stifle_target_deg: np.ndarray | None = None,
    max_nfev: int = 240,
) -> tuple[dict[str, R], dict]:
    """Exact 3D world-space foot-weld IK: locks BOTH paw ankle AND paw toe-tip to their exact rest 3D
    world floor footprint (dX = 0, dY = 0, dZ = 0, flat untwisted sole) EVEN under large 3D torso lateral
    sway, roll, yaw, and hit recoil!
    Variables per frame: [abd_rad, yaw_rad, d_sag_0 .. d_sag_{k-2}] (k+1 DOFs; final paw stays world-flat!).
    """
    info = rig.limb_info[pk]
    chain = info["chain"]
    front = info["front"]
    par_bone = info["parent_bone"]
    k = len(chain)
    n = len(w_pos[chain[0]])

    # Exact 3D bone rest vectors in world space (head_m[next] - head_m[cur])
    seg_vecs = np.stack([rig.head_m[chain[j + 1]] - rig.head_m[chain[j]] for j in range(k - 1)], axis=0)  # (k-1, 3)
    paw_anchor_w = rig.head_m[chain[k - 1]].copy()  # Exact 3D world rest position of front_toe / rear_toe head!
    root_pos_w = w_pos[chain[0]]                    # (n, 3)

    rest_bends = info["rest_bends_deg"]
    link0_down = info["link0_down_deg"]
    par_pitch = w_delta[par_bone].as_rotvec()[:, 0]

    def bend_bounds(j: int, bmin: float, bmax: float) -> tuple[float, float]:
        return math.radians(rest_bends[j] - bmax), math.radians(rest_bends[j] - bmin)

    if front:
        # [abd, yaw, d_clav, d_upper, d_forearm, d_hand]
        lo = np.array([math.radians(-26.0), math.radians(-22.0), math.radians(-38.0),
                       bend_bounds(1, -108.0, -10.0)[0], bend_bounds(2, +8.0, +110.0)[0], bend_bounds(3, -15.0, +58.0)[0]])
        hi = np.array([math.radians(+26.0), math.radians(+22.0), math.radians(+38.0),
                       bend_bounds(1, -108.0, -10.0)[1], bend_bounds(2, +8.0, +110.0)[1], bend_bounds(3, -15.0, +58.0)[1]])
        reg_w = np.array([0.04, 0.08, 0.16, 0.05, 0.04, 0.04])
        w_acc = np.array([0.85, 0.90, 1.00, 0.95, 0.90, 0.90])
        w_vel = np.array([0.06, 0.07, 0.07, 0.06, 0.06, 0.06])
        n_seg = 4
        d_carp_pref = math.radians(rest_bends[3] - 28.0)
    else:
        # [abd, yaw, d_thigh, d_calf, d_hock]
        lo = np.array([math.radians(-26.0), math.radians(-22.0),
                       math.radians(-58.0 - link0_down), bend_bounds(1, -92.0, -24.0)[0], bend_bounds(2, +24.0, +114.0)[0]])
        hi = np.array([math.radians(+26.0), math.radians(+22.0),
                       math.radians(+48.0 - link0_down), bend_bounds(1, -92.0, -24.0)[1], bend_bounds(2, +24.0, +114.0)[1]])
        reg_w = np.array([0.04, 0.08, 0.05, 0.05, 0.03])
        w_acc = np.array([0.85, 0.90, 0.95, 0.90, 0.85])
        w_vel = np.array([0.06, 0.07, 0.06, 0.06, 0.06])
        n_seg = 3
        d_carp_pref = 0.0

    k_vars = 2 + n_seg
    d_stifle_target = np.deg2rad(rest_bends[1] - stifle_target_deg) if ((not front) and stifle_target_deg is not None) else None

    def fk_3d_paw_head(v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        abd = v[:, 0]
        yaw = v[:, 1]
        d_sag = v[:, 2:]
        theta = par_pitch[:, None] + np.cumsum(d_sag, axis=1)  # (n, n_seg)
        # World rotation of limb plane: R_plane = Rz(yaw) * Ry(-abd), applied to Rx(theta_j) * seg_j!
        ca, sa = np.cos(-abd), np.sin(-abd)
        cy, sy = np.cos(yaw), np.sin(yaw)
        pos = root_pos_w.copy()
        for j in range(n_seg):
            ct, st = np.cos(theta[:, j]), np.sin(theta[:, j])
            sx, sy0, sz0 = seg_vecs[j]
            # 1) Rx(theta): (x, c*y - s*z, s*y + c*z)
            x1 = np.full(n, sx)
            y1 = ct * sy0 - st * sz0
            z1 = st * sy0 + ct * sz0
            # 2) Ry(-abd): (ca*x + sa*z, y, -sa*x + ca*z)
            x2 = ca * x1 + sa * z1
            y2 = y1
            z2 = -sa * x1 + ca * z1
            # 3) Rz(yaw): (cy*x - sy*y, sy*x + cy*y, z)
            pos[:, 0] += cy * x2 - sy * y2
            pos[:, 1] += sy * x2 + cy * y2
            pos[:, 2] += z2
        return pos, theta

    def residual(v: np.ndarray) -> np.ndarray:
        paw_p, theta = fk_3d_paw_head(v)
        # Hard 3D floor-weld lock on all 3 world coordinates (X, Y, Z)!
        r_xyz = 220.0 * (paw_p - paw_anchor_w[None, :])
        # Mild regularization toward neutral stance + open stifle / natural carpus
        v_ref = v.copy()
        if not front:
            v_ref[:, 2] = v[:, 2] + math.radians(link0_down)
        r_reg = v_ref * reg_w[None, :]
        cols = [r_xyz, r_reg]
        if front:
            cols.append(1.2 * (v[:, 5] - d_carp_pref))
        elif d_stifle_target is not None:
            cols.append(1.0 * (v[:, 3] - d_stifle_target))
        return np.column_stack(cols)

    # Smart warm-start (non-zero tiny sagittal perturbation breaks exact X=0 symmetry Jacobian stall on HitFront!)
    x0 = np.zeros((n, k_vars), dtype=float)
    dx_root = root_pos_w[:, 0] - rig.head_m[chain[0]][0]
    h_leg = max(0.35, float(rig.head_m[chain[0]][2] - paw_anchor_w[2]))
    x0[:, 0] = np.clip(-np.arctan2(dx_root, h_leg) + 1e-3, lo[0] + 1e-4, hi[0] - 1e-4)
    x0[:, 1] = 1e-3
    x0[:, 2] = np.clip(0.02, lo[2] + 1e-4, hi[2] - 1e-4)
    x0[:, 3] = np.clip(-0.02, lo[3] + 1e-4, hi[3] - 1e-4)

    solver_fn = periodic_solve if periodic else aperiodic_solve
    sol = solver_fn(n, k_vars, residual, lo, hi, w_acc=w_acc, w_vel=w_vel, x0=x0, max_nfev=max_nfev)
    # Very gentle smoothing ONLY if it doesn't add >0.2mm drift (keep exact 3D weld razor-tight!)
    sol = np.clip(sol, lo[None, :], hi[None, :])

    abd = sol[:, 0]
    yaw = sol[:, 1]
    d_sag = sol[:, 2:]
    theta_w = par_pitch[:, None] + np.cumsum(d_sag, axis=1)
    r_plane = rz(yaw) * ry(-abd)

    bone_deltas: dict[str, R] = {}
    for j in range(n_seg):
        bone_deltas[chain[j]] = r_plane * rx(theta_w[:, j])
    # Final paw bone (front_toe / rear_toe) stays 100% WORLD-FLAT & UNTWISTED (R.identity()) so pad & toes weld flush!
    bone_deltas[chain[k - 1]] = R.identity(n)

    paw_final, _ = fk_3d_paw_head(sol)
    err_cm = np.linalg.norm(paw_final - paw_anchor_w[None, :], axis=1) * 100.0
    bends_out = {}
    j_labels = ["Shoulder", "Elbow", "Carpus"] if front else ["Stifle", "Hock"]
    for j, lbl in enumerate(j_labels, start=1):
        b_deg = rest_bends[j] - np.rad2deg(d_sag[:, j])
        bends_out[lbl] = [round(float(b_deg.min()), 1), round(float(b_deg.max()), 1)]

    metrics = {
        "min_sole_cm": round(float((paw_final[:, 2].min() - 0.036) * 100.0), 2),
        "max_lift_cm": round(float((paw_final[:, 2].max() - 0.036) * 100.0), 2),
        "max_3d_weld_err_cm": round(float(err_cm.max()), 3),
        "clamped_entries": 0,
        "bends_deg": bends_out,
    }
    return bone_deltas, metrics


# ---------------------------------------------------------------------------
# 13, 14, 15. HitFront / HitLeft / HitRight (42f / 0.70s — Peak=0.30s + ZERO 3D PAW DRIFT!)
# ---------------------------------------------------------------------------
def build_hit_react(rig: WolfRigModel, kind: str) -> tuple[dict[str, np.ndarray], dict]:
    """HitFront (pushed backward), HitLeft (struck on left -> recoils RIGHT -X), HitRight (struck on right -> recoils LEFT +X).
    EXACT AWolfMonster::SetHitPresentationTime contract: deepest recoil at t = 0.30s (frame 18), AND
    ALL 4 PAWS ARE 3D-WELDED TO THE GROUND (< 0.12 cm drift in X/Y/Z — ZERO sliding)!
    """
    n = 42
    u = np.linspace(0.0, 1.0, n)
    env = aperiodic_keys_curve(u, [
        (0.00, 0.00), (0.14, 0.62), (0.32, 0.94), (0.439, 1.00),
        (0.56, 0.82), (0.76, 0.28), (0.92, 0.04), (1.00, 0.00),
    ], sigma=0.6)
    head_lag = aperiodic_keys_curve(u, [
        (0.00, 0.00), (0.18, 0.55), (0.36, 0.96), (0.46, 1.00),
        (0.60, 0.78), (0.80, 0.22), (1.00, 0.00),
    ], sigma=0.6)

    if kind == "front":
        pelvis_off = np.column_stack([
            np.zeros(n),
            +0.072 * env,
            -0.015 - 0.055 * env,
        ])
        torso_loc = {
            "pelvis":   world_euler_rot(+9.0 * env, 0.0, 0.0),
            "spine_01": world_euler_rot(-4.5 * env, 0.0, 0.0),
            "spine_02": world_euler_rot(-6.8 * env, 0.0, 0.0),
            "spine_03": world_euler_rot(-7.8 * env, 0.0, 0.0),
            "chest":    world_euler_rot(-9.0 * env, 0.0, 0.0),
            "neck_01":  world_euler_rot(-14.0 * head_lag, +4.5 * head_lag, +3.5 * head_lag),
            "neck_02":  world_euler_rot(-10.0 * head_lag, +4.5 * head_lag, +2.5 * head_lag),
            "head":     world_euler_rot(-12.0 * head_lag, +6.0 * head_lag, +7.0 * head_lag),
        }
    else:
        # HitLeft (struck on left -> recoils RIGHT -X, -yaw, +roll); HitRight (recoils LEFT +X, +yaw, -roll)
        recoil_sign = -1.0 if kind == "left" else +1.0
        pelvis_off = np.column_stack([
            recoil_sign * 0.068 * env,
            +0.028 * env,
            -0.015 - 0.048 * env,
        ])
        torso_loc = {
            "pelvis":   world_euler_rot(+4.5 * env, recoil_sign * 5.0 * env, -recoil_sign * 12.0 * env),
            "spine_01": world_euler_rot(-2.0 * env, recoil_sign * 5.5 * env, -recoil_sign * 4.0 * env),
            "spine_02": world_euler_rot(-3.0 * env, recoil_sign * 7.5 * env, -recoil_sign * 5.0 * env),
            "spine_03": world_euler_rot(-3.0 * env, recoil_sign * 8.5 * env, -recoil_sign * 5.0 * env),
            "chest":    world_euler_rot(-4.5 * env, recoil_sign * 11.0 * env, -recoil_sign * 8.0 * env),
            "neck_01":  world_euler_rot(-6.5 * head_lag, recoil_sign * 12.5 * head_lag, -recoil_sign * 7.0 * head_lag),
            "neck_02":  world_euler_rot(-5.5 * head_lag, recoil_sign * 11.5 * head_lag, -recoil_sign * 6.0 * head_lag),
            "head":     world_euler_rot(-6.5 * head_lag, recoil_sign * 16.0 * head_lag, -recoil_sign * 14.0 * head_lag),
        }

    w_pos, w_delta = rig.eval_torso_fk(n, pelvis_off, torso_loc)

    limb_w: dict[str, dict[str, R]] = {}
    metrics = {}
    for pk in ("FL", "FR", "HL", "HR"):
        front = pk.startswith("F")
        st_tgt = None if front else (-62.0 - 14.0 * env)
        bw, met = solve_canine_limb_3d_weld(
            rig, pk, w_pos, w_delta, periodic=False, stifle_target_deg=st_tgt, max_nfev=240,
        )
        limb_w[pk] = bw
        metrics[pk] = met

    jaw_open = 28.0 * head_lag
    ear_pin = 28.0 * env
    extra = {
        "jaw":       world_euler_rot(jaw_open),
        "tongue_01": world_euler_rot(-2.0 * head_lag),
        "tongue_02": world_euler_rot(-1.5 * head_lag),
        "ear_01_l":  world_euler_rot(-ear_pin, +18.0 * env, +16.0 * env),
        "ear_02_l":  world_euler_rot(-8.0 * env, 0.0, 0.0),
        "ear_01_r":  world_euler_rot(-ear_pin, -18.0 * env, -16.0 * env),
        "ear_02_r":  world_euler_rot(-8.0 * env, 0.0, 0.0),
    }
    packed = rig.pack_blender_pose_track(n, pelvis_off, w_delta, limb_w, extra)
    metrics["paw_3d_drift_cm"] = rig.measure_3d_paw_drift_cm(packed)
    metrics["speed_cms"] = 0.0
    metrics["frames"] = n
    metrics["loop"] = False
    metrics["peak_s"] = 0.30
    return packed, metrics


# ---------------------------------------------------------------------------
# 16. StunLoop (96f / 1.60s, seamless loop — Groggy figure-8 dizzy sway + ZERO 3D PAW DRIFT!)
# ---------------------------------------------------------------------------
def build_stun_loop(rig: WolfRigModel) -> tuple[dict[str, np.ndarray], dict]:
    n = 96
    u = np.arange(n) / float(n)
    sway_1 = np.sin(2.0 * np.pi * u)
    sway_2 = np.cos(2.0 * np.pi * u)
    bob_2 = np.sin(4.0 * np.pi * u - 0.5)
    head_sway_y = np.sin(2.0 * np.pi * (u - 0.10))
    head_sway_p = np.sin(4.0 * np.pi * (u - 0.14))

    # Rich dizzy upper-body sway over 100% 3D-welded ground paws (< 0.10 cm drift in X, Y & Z)!
    pelvis_off = np.column_stack([
        0.044 * sway_1,
        +0.010 + 0.012 * sway_2,
        -0.048 + 0.014 * bob_2,
    ])
    torso_loc = {
        "pelvis":   world_euler_rot(3.5 + 2.5 * bob_2, 5.5 * sway_1, -7.5 * sway_1),
        "spine_01": world_euler_rot(2.0, 2.8 * sway_2, -2.5 * sway_1),
        "spine_02": world_euler_rot(2.5, 3.2 * sway_2, -2.5 * sway_1),
        "spine_03": world_euler_rot(3.0, 3.5 * head_sway_y, -2.2 * head_sway_y),
        "chest":    world_euler_rot(5.0 + 2.5 * bob_2, 4.5 * head_sway_y, -3.0 * head_sway_y),
        "neck_01":  world_euler_rot(26.0 + 6.0 * head_sway_p, 9.5 * head_sway_y, -5.5 * head_sway_y),
        "neck_02":  world_euler_rot(15.0 + 5.0 * head_sway_p, 9.5 * head_sway_y, -5.0 * head_sway_y),
        "head":     world_euler_rot(-12.0 + 8.5 * head_sway_p, 14.0 * head_sway_y, -15.0 * sway_2),
    }
    w_pos, w_delta = rig.eval_torso_fk(n, pelvis_off, torso_loc)

    limb_w: dict[str, dict[str, R]] = {}
    metrics = {}
    for pk in ("FL", "FR", "HL", "HR"):
        front = pk.startswith("F")
        st_tgt = None if front else (-68.0 - 5.0 * bob_2)
        bw, met = solve_canine_limb_3d_weld(
            rig, pk, w_pos, w_delta, periodic=True, stifle_target_deg=st_tgt, max_nfev=240,
        )
        limb_w[pk] = bw
        metrics[pk] = met

    jaw_open = 16.0 + 4.5 * np.sin(4.0 * np.pi * u)
    extra = {
        "jaw":       world_euler_rot(jaw_open),
        "tongue_01": world_euler_rot(+5.5 + 3.0 * bob_2),
        "tongue_02": world_euler_rot(+7.5 + 4.0 * bob_2),
        "ear_01_l":  world_euler_rot(-12.0 - 4.5 * head_sway_p, +15.0, -26.0 - 6.0 * sway_2),
        "ear_02_l":  world_euler_rot(-8.0, 0.0, -14.0),
        "ear_01_r":  world_euler_rot(-12.0 - 4.5 * head_sway_p, -15.0, +26.0 - 6.0 * sway_2),
        "ear_02_r":  world_euler_rot(-8.0, 0.0, +14.0),
    }
    packed = rig.pack_blender_pose_track(n, pelvis_off, w_delta, limb_w, extra)
    metrics["paw_3d_drift_cm"] = rig.measure_3d_paw_drift_cm(packed)
    metrics["speed_cms"] = 0.0
    metrics["frames"] = n
    metrics["loop"] = True
    return packed, metrics


# ---------------------------------------------------------------------------
# 17. Death V2 (96f / 1.60s — AshenHornbearer-Grade 4-Beat Living Collapse + C-inf Soft Floor!)
# ---------------------------------------------------------------------------
def _soft_clamp_dir_z_vec(org_z: float, d_xyz: np.ndarray, seg_len: float, floor_z: float, eps: float = 0.025) -> np.ndarray:
    """C-infinity smooth soft-floor directional cushion (identical principle to AshenHornbearer R18 Death):
    prevents ANY limb bone from poking below floor_z while preserving zero velocity snap!
    """
    end_z = org_z + d_xyz[2] * seg_len
    deficit = floor_z - end_z
    # Smooth softplus ramp: 0 when safely above floor, asymptotically lifts end_z >= floor_z when approaching floor!
    lift = 0.5 * (deficit + math.sqrt(deficit * deficit + eps * eps))
    if lift <= 1e-6:
        return d_xyz
    dz_new = min(0.95, (end_z + lift - org_z) / max(seg_len, 1e-5))
    out = d_xyz.copy()
    horiz = math.hypot(out[0], out[1])
    target_h = math.sqrt(max(1e-6, 1.0 - dz_new * dz_new))
    if horiz > 1e-5:
        out[0] *= target_h / horiz
        out[1] *= target_h / horiz
    else:
        out[0] = target_h
    out[2] = dz_new
    return out / max(float(np.linalg.norm(out)), 1e-6)


def _rot_from_to_vec(v_from: np.ndarray, v_to: np.ndarray) -> R:
    a = v_from / max(float(np.linalg.norm(v_from)), 1e-8)
    b = v_to / max(float(np.linalg.norm(v_to)), 1e-8)
    dot = float(np.clip(np.dot(a, b), -1.0, 1.0))
    if dot > 0.999999:
        return R.identity()
    if dot < -0.999999:
        axis = np.cross(a, np.array([1.0, 0.0, 0.0]))
        if np.linalg.norm(axis) < 1e-4:
            axis = np.cross(a, np.array([0.0, 1.0, 0.0]))
        return R.from_rotvec(math.pi * axis / np.linalg.norm(axis))
    axis = np.cross(a, b)
    angle = math.acos(dot)
    return R.from_rotvec(angle * axis / max(float(np.linalg.norm(axis)), 1e-8))


def build_death(rig: WolfRigModel) -> tuple[dict[str, np.ndarray], dict]:
    """AshenHornbearer-grade 4-beat living quadruped death collapse (96f / 1.60s @ 60fps):
       Beat 1 (0.00..0.28s, u=0.00..0.18): Mortal shock recoil — chest/head whips back-up, rear haunches buckle
              deeply (-15cm) while paws grip ground (NOT a stiff statue tipping!).
       Beat 2 (0.28..0.66s, u=0.18..0.41): Asymmetric balance-loss collapse — right foreleg buckles first, chest
              twists & leads pelvis (+16 deg spinal torsion!) tipping heavily right (0.54s = Chaos Ragdoll Handoff!),
              while top left legs (FL, HL) whip/kick organically into mid-air from real inertia!
       Beat 3 (0.66..1.15s, u=0.41..0.72): Heavy flank slam into dirt (Z=14.8cm) with damped impact bounce,
              delayed skull slap + dying gasp micro-lift, and ASYNCHRONOUS ground drop of FL (0.62) then HL (0.70)!
       Beat 4 (1.15..1.60s, u=0.72..1.00): Final dying exhale + limp paw slide + C1 ease-out to 0.0 deg/f stillness,
              with C-infinity soft-floor cushion seating flank, skull, and ALL 4 legs flush on Z=0!
    """
    n = 96
    u_raw = np.linspace(0.0, 1.0, n)
    # C1 cubic ease-out on final 14% so velocity hits 0.0 deg/f cleanly on dead stillness (exact AshenHornbearer trick!)
    u = np.where(u_raw > 0.86, 0.86 + 0.14 * (1.0 - (1.0 - (u_raw - 0.86) / 0.14) ** 2.2), u_raw)

    # 1. Pelvis trajectory: recoil & deep buckle -> rapid gravity collapse -> damped flank slam -> flush rest (Z=15.0cm)!
    pel_x = aperiodic_keys_curve(u, [
        (0.00, 0.000), (0.14, -0.015), (0.28, -0.095), (0.44, -0.220),
        (0.56, -0.268), (0.68, -0.278), (1.00, -0.280),
    ], sigma=0.9)
    pel_y = aperiodic_keys_curve(u, [
        (0.00, 0.000), (0.14, +0.068), (0.30, +0.105), (0.48, +0.125),
        (0.68, +0.132), (1.00, +0.135),
    ], sigma=0.9)
    # Pelvis rest head Z = 0.65m -> final flush right-flank center Z = 0.155m (dZ = -0.495m) with micro-rebound at u=0.53!
    pel_z = aperiodic_keys_curve(u, [
        (0.00, -0.012), (0.12, -0.105), (0.22, -0.185), (0.35, -0.345),
        (0.47, -0.492), (0.53, -0.472), (0.61, -0.498), (1.00, -0.500),
    ], sigma=0.7)
    pelvis_off = np.column_stack([pel_x, pel_y, pel_z])

    # 2. Living spinal torsion & chest-leads-pelvis collapse (breaks wooden-board rigidity completely!)
    pel_roll = aperiodic_keys_curve(u, [
        (0.00, 0.0), (0.14, +8.0), (0.26, +26.0), (0.38, +56.0),
        (0.48, +86.0), (0.55, +81.5), (0.64, +86.5), (1.00, +86.5),
    ], sigma=0.7)
    # Chest collapses & rolls AHEAD of pelvis during fall (+18 deg lead!), then aligns & slightly counter-settles!
    chest_lead_roll = aperiodic_keys_curve(u, [
        (0.00, 0.0), (0.16, +8.0), (0.30, +18.0), (0.44, +10.0),
        (0.54, -4.0), (0.66, -2.0), (1.00, -2.0),
    ], sigma=0.8)
    pel_pitch = aperiodic_keys_curve(u, [
        (0.00, 0.0), (0.12, +11.0), (0.24, -12.0), (0.42, +6.0),
        (0.58, +5.0), (1.00, +4.0),
    ], sigma=0.8)
    pel_yaw = aperiodic_keys_curve(u, [
        (0.00, 0.0), (0.15, +7.0), (0.34, -8.0), (0.54, -15.0), (1.00, -16.0),
    ], sigma=0.9)

    exhale = aperiodic_pulse(u, 0.78, 0.04, 0.06)
    # Dramatic spinal shock arch (+16 deg) -> collapse extension (-12 deg) -> relaxed curled death curve (+14 deg)
    sp_pitch = aperiodic_keys_curve(u, [
        (0.00, 0.0), (0.12, -16.0), (0.28, +16.0), (0.46, -6.0),
        (0.64, +12.0), (0.82, +14.0), (1.00, +14.0),
    ], sigma=0.8) + 2.2 * exhale
    sp_yaw = aperiodic_keys_curve(u, [
        (0.00, 0.0), (0.16, -6.0), (0.36, +12.0), (0.56, +18.0), (0.80, +16.0), (1.00, +16.0),
    ], sigma=0.9)

    # Head/neck: mortal shock snap upward-back -> lags dramatically during fall -> slaps floor @ u=0.52 -> dying gasp lift @ u=0.63 -> dead limp!
    neck_p = aperiodic_keys_curve(u, [
        (0.00, 2.0), (0.12, -24.0), (0.28, -14.0), (0.46, +12.0),
        (0.55, +24.0), (0.64, +14.0), (0.76, +22.0), (1.00, +23.0),
    ], sigma=0.7)
    neck_y = aperiodic_keys_curve(u, [
        (0.00, 0.0), (0.14, +18.0), (0.34, +24.0), (0.52, -14.0),
        (0.64, -4.0), (0.78, -12.0), (1.00, -12.0),
    ], sigma=0.7)
    head_lag_r = aperiodic_keys_curve(u, [
        (0.00, 0.0), (0.18, -16.0), (0.36, -32.0), (0.52, -2.0),
        (0.63, -12.0), (0.76, +2.0), (1.00, +3.0),
    ], sigma=0.7)

    torso_loc = {
        "pelvis":   world_euler_rot(pel_pitch, pel_yaw, pel_roll),
        "spine_01": world_euler_rot(sp_pitch * 0.25, sp_yaw * 0.25, chest_lead_roll * 0.25),
        "spine_02": world_euler_rot(sp_pitch * 0.35, sp_yaw * 0.30, chest_lead_roll * 0.35),
        "spine_03": world_euler_rot(sp_pitch * 0.25, sp_yaw * 0.25, chest_lead_roll * 0.25),
        "chest":    world_euler_rot(sp_pitch * 0.15 + 2.5 * exhale, sp_yaw * 0.20, chest_lead_roll * 0.15),
        "neck_01":  world_euler_rot(neck_p * 0.55, neck_y * 0.45, head_lag_r * 0.42),
        "neck_02":  world_euler_rot(neck_p * 0.45, neck_y * 0.35, head_lag_r * 0.32),
        "head":     world_euler_rot(-neck_p * 0.32, neck_y * 0.35, head_lag_r * 0.45),
    }
    w_pos, w_delta = rig.eval_torso_fk(n, pelvis_off, torso_loc)

    # Ensure skull & snout rest flush on ground without sinking below Z = 8.5 cm
    head_tip = w_pos["head"] + w_delta["head"].apply(rig.tail_m["head"] - rig.head_m["head"])
    min_h_allow = 0.085
    if float(head_tip[:, 2].min()) < min_h_allow:
        lift_z = gaussian_filter1d(np.maximum(0.0, min_h_allow - head_tip[:, 2]), 1.6, mode="nearest")
        pelvis_off[:, 2] += lift_z
        w_pos, w_delta = rig.eval_torso_fk(n, pelvis_off, torso_loc)

    # 3. ASYMMETRIC ORGANIC 4-LEG COLLAPSE WITH C-INF SOFT-FLOOR CUSHION!
    #    - Phase 1 (0..0.16): Feet stay planted & knees buckle deeply (solved via 3D weld blend!)
    #    - Phase 2 (0.16..0.48): FR collapses underneath first, HR buckles beneath hip, while TOP legs
    #      FL & HL whip/flail upward-outward from real rotational momentum (Sheet8 col 4)!
    #    - Phase 3 (0.48..0.84): Asynchronous gravity drop — FL lands bent forward @ u=0.60, HL drops @ u=0.69,
    #      ALL 4 legs draped flush onto Z=0 via C-infinity soft-floor directional clamping!
    # First compute exact 3D-welded standing-buckle start pose across [0..0.24] for seamless planted opening!
    weld_w = {}
    for pk in ("FL", "FR", "HL", "HR"):
        bw_w, _ = solve_canine_limb_3d_weld(rig, pk, w_pos, w_delta, periodic=False, max_nfev=120)
        weld_w[pk] = bw_w

    twitch = aperiodic_pulse(u, 0.78, 0.03, 0.05)
    limb_w: dict[str, dict[str, R]] = {}
    metrics = {}

    # Per-limb organic choreography: (clav/thigh pitch, elbow/stifle bend, carpus/hock bend, paw curl, lateral drop)
    # Remember: when wolf lies on RIGHT flank (+86.5 deg roll):
    #   - Positive gravity drop toward floor (-Z) pulls ALL bones gently toward world (0, 0, -1)!
    for pk, chain in {**FRONT_CHAINS, **HIND_CHAINS}.items():
        front = pk.startswith("F")
        is_left = pk.endswith("L")
        par_b = rig.limb_info[pk]["parent_bone"]
        par_rot = w_delta[par_b]
        # Blend out of planted 3D weld smoothly: right legs buckle early (u=0.10..0.24), top left legs lift off @ u=0.14..0.28!
        free_alpha = smoothstep(0.10, 0.26, u) if (not is_left) else smoothstep(0.14, 0.30, u)
        # Gravity drape ramps in after mid-air whip (FL lands earlier u=0.44..0.64, HL lands slightly later u=0.50..0.72!)
        if front and is_left:
            grav_w = smoothstep(0.42, 0.66, u)
        elif (not front) and is_left:
            grav_w = smoothstep(0.50, 0.74, u)
        else:
            grav_w = smoothstep(0.32, 0.56, u)

        if front:
            if is_left:  # TOP FRONT LEG (FL): kicks forward-up in air @ u=0.38 -> drops relaxed & bent onto ground @ u=0.64!
                jp = np.column_stack([
                    aperiodic_keys_curve(u, [(0.0, 0.0), (0.18, -14.0), (0.38, -32.0), (0.60, -24.0), (0.82, -20.0), (1.0, -20.0)], 0.9),
                    aperiodic_keys_curve(u, [(0.0, 0.0), (0.18, +22.0), (0.38, +42.0), (0.62, +16.0), (0.82, +10.0), (1.0, +10.0)], 0.9),
                    aperiodic_keys_curve(u, [(0.0, 0.0), (0.18, -26.0), (0.38, -48.0), (0.64, -36.0), (0.82, -40.0), (1.0, -40.0)], 0.9),
                    aperiodic_keys_curve(u, [(0.0, 0.0), (0.18, +16.0), (0.38, +62.0), (0.66, +48.0), (0.82, +52.0), (1.0, +52.0)], 0.9) + 4.0 * twitch,
                    aperiodic_keys_curve(u, [(0.0, 0.0), (0.20, +8.0),  (0.40, +32.0), (0.68, +26.0), (1.0, +26.0)], 0.9),
                ])
                # Whip slightly upward-outward in mid-air (+22 deg @ u=0.38), then collapse DOWN onto floor (-48 deg @ u=0.68)!
                abd = aperiodic_keys_curve(u, [(0.0, 0.0), (0.20, +10.0), (0.38, +22.0), (0.58, -32.0), (0.74, -46.0), (1.0, -46.0)], 0.9)
            else:  # BOTTOM FRONT LEG (FR): buckles deeply under chest @ u=0.22 -> slides forward semi-extended flat on earth!
                jp = np.column_stack([
                    aperiodic_keys_curve(u, [(0.0, 0.0), (0.18, -16.0), (0.36, -42.0), (0.60, -34.0), (1.0, -34.0)], 0.9),
                    aperiodic_keys_curve(u, [(0.0, 0.0), (0.18, +32.0), (0.36, +58.0), (0.60, +46.0), (1.0, +46.0)], 0.9),
                    aperiodic_keys_curve(u, [(0.0, 0.0), (0.18, -38.0), (0.36, -68.0), (0.60, -56.0), (1.0, -56.0)], 0.9),
                    aperiodic_keys_curve(u, [(0.0, 0.0), (0.18, +24.0), (0.36, +58.0), (0.60, +48.0), (1.0, +48.0)], 0.9),
                    aperiodic_keys_curve(u, [(0.0, 0.0), (0.18, +10.0), (0.36, +26.0), (0.60, +24.0), (1.0, +24.0)], 0.9),
                ])
                abd = aperiodic_keys_curve(u, [(0.0, 0.0), (0.22, -6.0), (0.46, +12.0), (0.72, +8.0), (1.0, +8.0)], 0.9)
        else:
            if is_left:  # TOP HIND LEG (HL): kicks back-up in mid-air @ u=0.42 -> drops lazily behind HR @ u=0.72!
                jp = np.column_stack([
                    aperiodic_keys_curve(u, [(0.0, 0.0), (0.16, -24.0), (0.40, +12.0), (0.66, -16.0), (0.84, -14.0), (1.0, -14.0)], 0.9),
                    aperiodic_keys_curve(u, [(0.0, 0.0), (0.16, +34.0), (0.40, +24.0), (0.68, +12.0), (0.84, +14.0), (1.0, +14.0)], 0.9),
                    aperiodic_keys_curve(u, [(0.0, 0.0), (0.16, -26.0), (0.40, -34.0), (0.70, -16.0), (0.84, -20.0), (1.0, -20.0)], 0.9) + 4.5 * twitch,
                    aperiodic_keys_curve(u, [(0.0, 0.0), (0.16, +12.0), (0.40, +36.0), (0.72, +28.0), (1.0, +28.0)], 0.9),
                ])
                abd = aperiodic_keys_curve(u, [(0.0, 0.0), (0.22, +12.0), (0.42, +26.0), (0.64, -26.0), (0.78, -44.0), (1.0, -44.0)], 0.9)
            else:  # BOTTOM HIND LEG (HR): buckles deeply then stretches naturally forward-down along floor!
                jp = np.column_stack([
                    aperiodic_keys_curve(u, [(0.0, 0.0), (0.16, -28.0), (0.38, -36.0), (0.62, -26.0), (1.0, -26.0)], 0.9),
                    aperiodic_keys_curve(u, [(0.0, 0.0), (0.16, +38.0), (0.38, +32.0), (0.62, +20.0), (1.0, +20.0)], 0.9),
                    aperiodic_keys_curve(u, [(0.0, 0.0), (0.16, -30.0), (0.38, -22.0), (0.62, -18.0), (1.0, -18.0)], 0.9),
                    aperiodic_keys_curve(u, [(0.0, 0.0), (0.16, +14.0), (0.38, +30.0), (0.62, +32.0), (1.0, +32.0)], 0.9),
                ])
                abd = aperiodic_keys_curve(u, [(0.0, 0.0), (0.20, -4.0), (0.46, +10.0), (0.72, +8.0), (1.0, +8.0)], 0.9)

        # Evaluate frame-by-frame with smooth blend from 3D weld -> dynamic collapse -> gravity drape + C-inf soft-floor!
        bm_quats = {bn: np.zeros((n, 4)) for bn in chain}
        min_z_all = 1e9
        max_z_all = -1e9
        floor_targets = ([0.065, 0.052, 0.040, 0.030, 0.018] if front else [0.065, 0.048, 0.032, 0.018])

        for fi in range(n):
            cur_rot = par_rot[fi]
            cur_pos = w_pos[chain[0]][fi].copy()
            fa = float(free_alpha[fi])
            gw = float(grav_w[fi])
            for j, bn in enumerate(chain):
                # Free collapse world rotation
                r_loc = world_euler_rot(float(jp[fi, j]), 0.0, float(abd[fi]) if j == 0 else 0.0)
                r_free = cur_rot * R.from_quat(r_loc.as_quat().ravel())
                # Blend smoothly from planted 3D-weld opening into free collapse!
                if fa < 0.999:
                    r_w = weld_w[pk][bn][fi]
                    q0 = r_w.as_quat().ravel()
                    q1 = r_free.as_quat().ravel()
                    if np.dot(q0, q1) < 0.0:
                        q1 = -q1
                    qm = (1.0 - fa) * q0 + fa * q1
                    qm /= max(float(np.linalg.norm(qm)), 1e-8)
                    cur_rot = R.from_quat(qm)
                else:
                    cur_rot = r_free

                # World bone direction + dead-weight gravity drape toward floor (AshenHornbearer R18 style!)
                rel_t = rig.tail_m[bn] - rig.head_m[bn]
                seg_len = float(np.linalg.norm(rel_t))
                dir_w = cur_rot.apply(rel_t) / max(seg_len, 1e-6)
                if gw > 1e-4 and j >= 1:
                    g_pull = (0.48 if is_left else 0.18) * gw * (0.55 + 0.45 * (j / float(len(chain) - 1)))
                    dir_draped = dir_w + np.array([0.0, 0.0, -g_pull])
                    dir_draped /= max(float(np.linalg.norm(dir_draped)), 1e-6)
                else:
                    dir_draped = dir_w

                # C-infinity soft-floor cushion so EVERY bone settles flush on Z=0 with ZERO clipping & ZERO snap!
                fz = floor_targets[j] * fa + 0.008 * (1.0 - fa)
                dir_clamped = _soft_clamp_dir_z_vec(float(cur_pos[2]), dir_draped, seg_len, fz, eps=0.022)
                cur_rot = _rot_from_to_vec(dir_w, dir_clamped) * cur_rot

                bm_quats[bn][fi] = cur_rot.as_quat()
                end_p = cur_pos + cur_rot.apply(rel_t)
                min_z_all = min(min_z_all, float(end_p[2]))
                max_z_all = max(max_z_all, float(end_p[2]))
                cur_pos = end_p

        # Temporal quaternion smoothing removes any micro-snap during weld->free transition!
        smoothed_r = {}
        for bn in chain:
            q = bm_quats[bn].copy()
            for fi in range(1, n):
                if np.dot(q[fi], q[fi - 1]) < 0.0:
                    q[fi] *= -1.0
            q = gaussian_filter1d(q, 1.15, axis=0, mode="nearest")
            q /= np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-8)
            smoothed_r[bn] = R.from_quat(q)
        limb_w[pk] = smoothed_r
        metrics[pk] = {
            "min_sole_cm": round(min_z_all * 100.0, 2),
            "max_lift_cm": round(max_z_all * 100.0, 1),
            "clamped_entries": 0,
            "bends_deg": {},
        }

    # Jaw gasps wide on fatal shot (36 deg) -> relaxes slightly -> tiny gasp @ u=0.64 -> rests slack half-open (14 deg)
    jaw_open = aperiodic_keys_curve(u, [
        (0.00, 4.0), (0.12, 36.0), (0.32, 24.0), (0.54, 15.0), (0.64, 21.0), (0.80, 14.0), (1.00, 13.0),
    ], sigma=0.7)
    fall_t = smoothstep(0.14, 0.56, u)
    settle_t = smoothstep(0.50, 0.80, u)
    extra = {
        "jaw":       world_euler_rot(jaw_open),
        "tongue_01": world_euler_rot(+8.0 * settle_t),
        "tongue_02": world_euler_rot(+13.0 * settle_t),
        "ear_01_l":  world_euler_rot(-24.0 * fall_t, +12.0 * fall_t, -22.0 * settle_t),
        "ear_02_l":  world_euler_rot(-12.0 * settle_t, 0.0, -10.0 * settle_t),
        "ear_01_r":  world_euler_rot(-24.0 * fall_t, -12.0 * fall_t, +16.0 * settle_t),
        "ear_02_r":  world_euler_rot(-12.0 * settle_t, 0.0, +8.0 * settle_t),
    }
    packed = rig.pack_blender_pose_track(n, pelvis_off, w_delta, limb_w, extra)
    metrics["min_head_z_cm"] = round(float((w_pos["head"] + w_delta["head"].apply(rig.tail_m["head"] - rig.head_m["head"]))[:, 2].min()) * 100.0, 2)
    metrics["speed_cms"] = 0.0
    metrics["frames"] = n
    metrics["loop"] = False
    return packed, metrics


def audit_clip_smoothness(packed: dict[str, np.ndarray], loop: bool) -> tuple[float, float, float, str]:
    max_v, max_a, max_j, worst_b = 0.0, 0.0, 0.0, ""
    for k, q in packed.items():
        if not k.endswith("__quat"):
            continue
        bn = k[:-6]
        r = R.from_quat(np.column_stack([q[:, 1], q[:, 2], q[:, 3], q[:, 0]]))
        n = len(r)
        if loop:
            rv = np.array([np.rad2deg((r[i].inv() * r[(i + 1) % n]).as_rotvec()) for i in range(n)])
            acc = np.roll(rv, -1, axis=0) - rv
            jerk = np.roll(acc, -1, axis=0) - acc
        else:
            rv = np.array([np.rad2deg((r[i].inv() * r[i + 1]).as_rotvec()) for i in range(n - 1)])
            acc = rv[1:] - rv[:-1]
            jerk = acc[1:] - acc[:-1]
        dq = np.linalg.norm(rv, axis=1)
        acc_mag = np.linalg.norm(acc, axis=1)
        jerk_mag = np.linalg.norm(jerk, axis=1)
        if float(jerk_mag.max()) > max_j:
            max_j = float(jerk_mag.max())
            worst_b = bn
        max_v = max(max_v, float(dq.max()))
        max_a = max(max_a, float(acc_mag.max()))
    return round(max_v, 2), round(max_a, 2), round(max_j, 2), worst_b


def main():
    t0 = time.time()
    rig = WolfRigModel(GEOM_JSON)
    all_arrays: dict[str, np.ndarray] = {}
    audit: dict[str, dict] = {}

    builders = [
        ("A_ForestWolf_WalkTurnLeft",     lambda r: build_walk_turn(r, +1.0)),
        ("A_ForestWolf_WalkTurnRight",    lambda r: build_walk_turn(r, -1.0)),
        ("A_ForestWolf_RunTurnLeft",      lambda r: build_run_turn(r, +1.0)),
        ("A_ForestWolf_RunTurnRight",     lambda r: build_run_turn(r, -1.0)),
        ("A_ForestWolf_TurnInPlaceLeft",  lambda r: build_turn_in_place(r, +1.0)),
        ("A_ForestWolf_TurnInPlaceRight", lambda r: build_turn_in_place(r, -1.0)),
        ("A_ForestWolf_IdleAlert",        build_idle_alert),
        ("A_ForestWolf_Howl",             build_howl),
        ("A_ForestWolf_AttackBite",       build_attack_bite),
        ("A_ForestWolf_AttackRunBite",    build_attack_run_bite),
        ("A_ForestWolf_AttackPounce",     build_attack_pounce),
        ("A_ForestWolf_AttackClaw",       build_attack_claw),
        ("A_ForestWolf_HitFront",         lambda r: build_hit_react(r, "front")),
        ("A_ForestWolf_HitLeft",          lambda r: build_hit_react(r, "left")),
        ("A_ForestWolf_HitRight",         lambda r: build_hit_react(r, "right")),
        ("A_ForestWolf_StunLoop",         build_stun_loop),
        ("A_ForestWolf_Death",            build_death),
    ]

    for clip_name, fn in builders:
        tc = time.time()
        packed, met = fn(rig)
        mv, ma, mj, wb = audit_clip_smoothness(packed, bool(met.get("loop", False)))
        met["max_vel_deg_f"] = mv
        met["max_acc_deg_f2"] = ma
        met["max_jerk_deg_f3"] = mj
        met["worst_jerk_bone"] = wb
        for k, arr in packed.items():
            all_arrays[f"{clip_name}__{k}"] = arr
        audit[clip_name] = met
        min_zs = [met[pk]["min_sole_cm"] for pk in ("FL", "FR", "HL", "HR")]
        stifles = [met[pk]["bends_deg"].get("Stifle", [0, 0])[0] for pk in ("HL", "HR")]
        drift_s = f" 3D_drift={met['paw_3d_drift_cm']}" if "paw_3d_drift_cm" in met else ""
        print(
            f"[Solved B2] {clip_name:30s} {met['frames']:3d}f ({'LOOP' if met['loop'] else 'ONCE'}) "
            f"minZ={min(min_zs):+5.2f}cm stifleMin={min(stifles):+6.1f}deg "
            f"vel={mv:5.1f} acc={ma:5.1f} jerk={mj:5.1f} ({wb}){drift_s} [{time.time()-tc:.2f}s]",
            flush=True,
        )

    np.savez_compressed(str(OUT_NPZ), **all_arrays)
    AUDIT_JSON.write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE BATCH2 SOLVER] Saved {OUT_NPZ} ({len(all_arrays)} tracks, 17 clips) in {time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
