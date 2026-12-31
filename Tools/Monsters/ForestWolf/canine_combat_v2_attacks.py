"""
ForestWolf 4+1 Zero-Foot-Drift Combat Kit V2 (Production Solvers for SKEL_CanineMaster).

Core Biomechanical & Kinematic Upgrades over V1/ER Kit:
  1. Exact C++ Capsule-Coupled Ground-Lock Footwork:
       For every planted paw (gc == 1), local forward coordinate tracks:
         contact_f(t) = world_foothold_f - X_cap(t)
       so world foot velocity d(contact_f + X_cap)/dt == 0.00 cm/frame!
       Every repositioning & recovery uses explicit lifted canine step arcs (air=1, 7..16 cm lift)
       with zero horizontal touchdown/liftoff velocity (C1 smoothstep).
  2. Exact 3D Lateral-Compensation FK Pass:
       Eliminates sideways X paw skating caused by torso yaw/roll/sway during planted stance.
  3. Authentic Canis lupus 4+1 Combat Kit (retires bear-like ER_RearSlamStrike & duplicate RunBite):
       - AttackBite        (46f / 0.750s, X_cap=0cm):    Point-blank fast throat bite + real front lunge-step
       - AttackClaw        (56f / 0.917s, X_cap=+26cm):  Single right-forepaw cleave + ground-locked 3-leg stride
       - ER_DoubleSnapBite (60f / 0.983s, X_cap=+24+26cm): Fast serpentine 2-hit carving bite + alternating steps
       - ER_DashCarveBite  (52f / 0.850s, X_cap=+96cm carry-in): Momentum-preserving sprint lunge-bite + skid brake
       - AttackPounce      (64f / 1.050s, crouch +18cm + flight 0.18..0.62s): Low-arc athletic pass-through leap

Every solver outputs exact 3D world-space grounded foot-slip metrics (`max_slip_3d_cm_pf`,
`max_planted_span_cm`), joint clamp counts, and sole clearance for automated gating.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation as R

from canine_quadruped_solver import (
    FPS,
    GEOM_JSON,
    WolfRigModel,
    rx,
    smoothstep,
    world_euler_rot,
)
from canine_batch2_solver import (
    aperiodic_keys_curve,
    aperiodic_pulse,
    solve_canine_limb_v2,
)


# ---------------------------------------------------------------------------
# Shared Exact C++ Capsule Displacement Curves (MUST match ForestWolfMonster.cpp 1:1!)
# ---------------------------------------------------------------------------
CAPSULE_PROFILES_CM: dict[str, list[tuple[str, float, float, float]]] = {
    # (curve_type, start_s, end_s, dist_cm)
    "AttackBite":        [],
    "AttackClaw":        [("smoothstep", 0.16, 0.34, 26.0)],
    "ER_DoubleSnapBite": [("smoothstep", 0.15, 0.29, 24.0), ("smoothstep", 0.44, 0.58, 26.0)],
    "ER_DashCarveBite":  [("carry_in",   0.00, 0.38, 116.0)],
    # AttackPounce V4: +54 cm sprint-carry gather into explosive launch (0.00..0.16s), airborne ballistic arc (0.16..0.60s),
    # then +45 cm decaying dirt-skid brake (0.60..0.78s) + smooth pivot back!
    "AttackPounce":      [("carry_in",   0.00, 0.16, 54.0)],
}


def eval_capsule_travel_m(t_s: np.ndarray, segments: list[tuple[str, float, float, float]]) -> np.ndarray:
    """Evaluate exact C++ capsule forward travel (meters) at timestamps t_s."""
    out_cm = np.zeros_like(t_s, dtype=float)
    for kind, t0, t1, dist_cm in segments:
        a = np.clip((t_s - t0) / max(1e-4, t1 - t0), 0.0, 1.0)
        if kind == "carry_in":
            # s(0)=0, s(1)=1, s'(0)=1.5 (preserves sprint velocity!), s'(1)=0 (clean brake!)
            s = 1.5 * a - 0.5 * a * a * a
        else:
            # smoothstep: s(0)=0, s(1)=1, s'(0)=0, s'(1)=0
            s = a * a * (3.0 - 2.0 * a)
        out_cm += dist_cm * s
    return out_cm / 100.0


def _shift_t(t_s: np.ndarray, dt_s: float, dur_s: float) -> np.ndarray:
    return np.clip((t_s - dt_s) / max(dur_s, 1e-4), 0.0, 1.0)


def build_ground_locked_paw_plan(
    t_s: np.ndarray,
    x_cap_m: np.ndarray,
    rest_f: float,
    steps: list[tuple[float, float, float, float, float]],
    z_floor: float = 0.0062,
    initial_world_f: float | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Build exact ground-locked (contact_u, contact_f, gc, air_mask) from world-space step waypoints.

    Each entry in `steps` is:
      (t_lift_s, t_land_s, world_f_end_rel_rest, lift_height_m, mid_swing_extra_f_m)
    where `world_f_end_rel_rest` is the paw's WORLD forward offset relative to `rest_f` after landing!
    Between steps (planted): world_f is strictly constant => contact_f = world_f - x_cap_m => 0.00 cm slip!
    """
    n = len(t_s)
    w_f = np.full(n, rest_f if initial_world_f is None else (rest_f + initial_world_f), dtype=float)
    u_z = np.full(n, z_floor, dtype=float)
    air = np.zeros(n, dtype=float)

    cur_wf = float(w_f[0])
    for t0, t1, wf_end_rel, lift_h, mid_extra_f in steps:
        tgt_wf = rest_f + wf_end_rel
        span = max(1e-4, t1 - t0)
        s = (t_s - t0) / span

        in_step = (t_s > t0) & (t_s < t1)
        after = t_s >= t1

        # Quintic C2 smoothstep horizontal advance strictly while paw is off the floor (s in [0.16, 0.84])
        # => ZERO velocity AND ZERO acceleration kink at both liftoff & touchdown!
        s_clip = np.clip(s, 0.0, 1.0)
        s_move = np.clip((s_clip - 0.16) / 0.68, 0.0, 1.0)
        prog = s_move * s_move * s_move * (10.0 + s_move * (-15.0 + 6.0 * s_move))
        bell = np.sin(np.pi * s_clip)
        bell_move = np.sin(np.pi * s_move)
        w_f = np.where(in_step, cur_wf + (tgt_wf - cur_wf) * prog + mid_extra_f * (bell_move ** 1.8), w_f)
        w_f = np.where(after, tgt_wf, w_f)

        # C1-smooth lifted paw height arc (zero slope kink at liftoff & touchdown!)
        u_add = lift_h * (bell ** 1.65)
        u_z = np.where(in_step, np.maximum(u_z, z_floor + u_add), u_z)

        # Wide smooth ground-contact transition over [0.00, 0.22] & [0.78, 1.00] (natural canine heel-to-toe roll!)
        step_air = smoothstep(0.0, 0.22, s_clip) * (1.0 - smoothstep(0.78, 1.0, s_clip))
        step_air = np.where(in_step, step_air, 0.0)
        air = np.maximum(air, step_air)

        cur_wf = tgt_wf

    air = np.clip(gaussian_filter1d(air, 0.40, mode="nearest"), 0.0, 1.0)
    gc = np.clip(1.0 - air, 0.0, 1.0)
    contact_f = w_f - x_cap_m
    return u_z, contact_f, gc, air


def eval_limb_3d_sole_world(
    rig: WolfRigModel,
    pk: str,
    w_pos: dict[str, np.ndarray],
    bone_deltas: dict[str, R],
) -> np.ndarray:
    """Compute exact 3D Blender-world sole center position (n, 3) in meters."""
    info = rig.limb_info[pk]
    chain = info["chain"]
    sg = rig.paw_geom[pk]
    pos = w_pos[chain[0]].copy()
    for j in range(len(chain) - 1):
        b = chain[j]
        nxt = chain[j + 1]
        rel = rig.head_m[nxt] - rig.head_m[b]
        pos = pos + bone_deltas[b].apply(rel)
    # Add sole center offset from paw bone head (rel_sole_center_uf = [du, df] => [0, -df, du] in XYZ)
    rel_sole_xyz = np.array([0.0, -sg["rel_sole_center_uf"][1], sg["rel_sole_center_uf"][0]], dtype=float)
    pos = pos + bone_deltas[chain[-1]].apply(rel_sole_xyz)
    return pos


def solve_limb_ground_locked(
    rig: WolfRigModel,
    pk: str,
    w_pos: dict[str, np.ndarray],
    w_delta: dict[str, R],
    target_knee_uf: np.ndarray,
    target_contact_uf: np.ndarray,
    ground_contact: np.ndarray,
    sole_pitch_deg: np.ndarray,
    mode: str,
    x_cap_m: np.ndarray,
    joint_target_deg: np.ndarray | None = None,
    stifle_target_deg: np.ndarray | None = None,
    air_splay_deg: np.ndarray | None = None,
    air_yaw_deg: np.ndarray | None = None,
    stance_lat_x_m: np.ndarray | None = None,
    lower_roll_follow: float = 0.65,
    lower_yaw_follow: float = 0.75,
    max_nfev: int = 280,
    smooth_boost: float = 2.2,
) -> tuple[dict[str, R], dict]:
    """Solve canine limb with 2D sagittal ground-lock IK + exact 2-pass 3D lateral X foot-weld!"""
    info = rig.limb_info[pk]
    chain = info["chain"]
    sg = rig.paw_geom[pk]
    n = len(ground_contact)
    air = 1.0 - ground_contact

    # Pre-smooth soft guidance curves so wrist/elbow/hock never suffer 1-frame target jumps
    # while leaving target_contact_uf 100% ground-locked!
    sole_pitch_s = gaussian_filter1d(np.asarray(sole_pitch_deg, dtype=float), 1.15, mode="nearest")
    knee_uf_s = np.column_stack([
        gaussian_filter1d(target_knee_uf[:, 0], 1.10, mode="nearest"),
        gaussian_filter1d(target_knee_uf[:, 1], 1.10, mode="nearest"),
    ])
    j_tgt_s = None if joint_target_deg is None else gaussian_filter1d(np.asarray(joint_target_deg, dtype=float), 1.25, mode="nearest")
    st_tgt_s = None if stifle_target_deg is None else gaussian_filter1d(np.asarray(stifle_target_deg, dtype=float), 1.15, mode="nearest")

    # Exact rest paw world X coordinate
    rest_paw_x = float(rig.head_m[chain[-1]][0])
    tgt_paw_x = np.full(n, rest_paw_x, dtype=float)
    if stance_lat_x_m is not None:
        tgt_paw_x = tgt_paw_x + stance_lat_x_m

    air_roll = np.zeros(n) if air_splay_deg is None else gaussian_filter1d(np.asarray(air_splay_deg, dtype=float), 0.90, mode="nearest")
    air_yaw = np.zeros(n) if air_yaw_deg is None else gaussian_filter1d(np.asarray(air_yaw_deg, dtype=float), 0.90, mode="nearest")

    # Initial sagittal solve with world_vertical_stance=True & C2 acceleration damping (zero joint popping!)
    bw, d_sol, met = solve_canine_limb_v2(
        rig, pk, w_pos, w_delta,
        knee_uf_s, target_contact_uf,
        ground_contact=ground_contact, flat_stance=ground_contact, breakover=np.zeros(n),
        sole_pitch_target_rad=np.deg2rad(sole_pitch_s),
        mode=mode, periodic=False,
        joint_target_deg=j_tgt_s, stifle_target_deg=st_tgt_s,
        world_vertical_stance=True,
        root_splay_deg=air_roll * air,
        root_yaw_deg=air_yaw * air,
        lower_roll_follow=lower_roll_follow,
        lower_yaw_follow=lower_yaw_follow,
        z_floor=0.0062,
        max_nfev=max_nfev,
        smooth_boost=smooth_boost,
    )

    # Extract solved world sagittal angles from bw to run exact 2-pass 3D lateral X compensation!
    par_bone = info["parent_bone"]
    theta_body = w_delta[par_bone].as_rotvec()[:, 0]
    theta_world = theta_body[:, None] + np.cumsum(d_sol, axis=1)

    # Iterative exact 3D X-weld while grounded (keeps planted paws rock-solid laterally AND vertically!)
    # Recall: world_euler_rot(0, 0, +roll) swings a downward leg toward +X!
    comp_roll_deg = np.zeros(n, dtype=float)
    root_z = w_pos[chain[0]][:, 2]

    for _it in range(3):
        eff_roll = np.clip(comp_roll_deg * ground_contact + air_roll * air, -26.0, 26.0)
        eff_yaw = air_yaw * air
        # Apply uniform roll across all non-paw leg segments during stance so leg stays straight & clean,
        # while keeping the paw itself untwisted flat on the ground!
        ext_root = world_euler_rot(np.zeros(n), eff_yaw, eff_roll)
        ext_lower = world_euler_rot(np.zeros(n), eff_yaw * lower_yaw_follow, eff_roll * (ground_contact + lower_roll_follow * air))
        ext_paw = world_euler_rot(np.zeros(n), eff_yaw * lower_yaw_follow * air, eff_roll * lower_roll_follow * air)

        bw_cur: dict[str, R] = {}
        for j, bname in enumerate(chain):
            if j == 0:
                ns = ext_root
            elif j == len(chain) - 1:
                ns = ext_paw
            else:
                ns = ext_lower
            bw_cur[bname] = ns * rx(theta_world[:, j])

        sole_xyz = eval_limb_3d_sole_world(rig, pk, w_pos, bw_cur)
        err_x = sole_xyz[:, 0] - tgt_paw_x
        leg_h = np.maximum(0.24, root_z - sole_xyz[:, 2])
        delta_roll = -np.rad2deg(np.arctan2(err_x, leg_h))
        comp_roll_deg = gaussian_filter1d(comp_roll_deg + 0.85 * delta_roll * ground_contact, 0.45, mode="nearest")

    # Final build + exact 3D world foot-slip audit!
    eff_roll = np.clip(comp_roll_deg * ground_contact + air_roll * air, -26.0, 26.0)
    eff_yaw = air_yaw * air
    ext_root = world_euler_rot(np.zeros(n), eff_yaw, eff_roll)
    ext_lower = world_euler_rot(np.zeros(n), eff_yaw * lower_yaw_follow, eff_roll * (ground_contact + lower_roll_follow * air))
    ext_paw = world_euler_rot(np.zeros(n), eff_yaw * lower_yaw_follow * air, eff_roll * lower_roll_follow * air)
    bw_final: dict[str, R] = {}
    for j, bname in enumerate(chain):
        ns = ext_root if j == 0 else (ext_paw if j == len(chain) - 1 else ext_lower)
        bw_final[bname] = ns * rx(theta_world[:, j])

    sole_xyz = eval_limb_3d_sole_world(rig, pk, w_pos, bw_final)
    world_x_cm = sole_xyz[:, 0] * 100.0
    world_f_cm = (-sole_xyz[:, 1] + x_cap_m) * 100.0
    world_z_cm = sole_xyz[:, 2] * 100.0

    planted_pair = (ground_contact[:-1] >= 0.85) & (ground_contact[1:] >= 0.85)
    if np.any(planted_pair):
        dx = np.abs(np.diff(world_x_cm))[planted_pair]
        df = np.abs(np.diff(world_f_cm))[planted_pair]
        d3 = np.hypot(dx, df)
        max_slip_f_pf = float(df.max())
        max_slip_x_pf = float(dx.max())
        max_slip_3d_pf = float(d3.max())
    else:
        max_slip_f_pf = max_slip_x_pf = max_slip_3d_pf = 0.0

    # Max total 3D drift within any single continuous planted phase
    max_span_cm = 0.0
    in_run = False
    start_i = 0
    for i in range(n + 1):
        is_p = (i < n) and (ground_contact[i] >= 0.85)
        if is_p and not in_run:
            in_run = True
            start_i = i
        elif (not is_p) and in_run:
            in_run = False
            if i - start_i >= 2:
                seg_x = world_x_cm[start_i:i]
                seg_f = world_f_cm[start_i:i]
                span = float(math.hypot(seg_x.max() - seg_x.min(), seg_f.max() - seg_f.min()))
                max_span_cm = max(max_span_cm, span)

    met["max_slip_f_cm_pf"] = round(max_slip_f_pf, 3)
    met["max_slip_x_cm_pf"] = round(max_slip_x_pf, 3)
    met["max_slip_3d_cm_pf"] = round(max_slip_3d_pf, 3)
    met["max_planted_span_cm"] = round(max_span_cm, 2)
    met["min_3d_sole_z_cm"] = round(float(world_z_cm.min()), 2)
    return bw_final, met


def _make_face_extra(jaw_open: np.ndarray, ear_pin: np.ndarray) -> dict[str, R]:
    # Subtle organic secondary lag on tongue and asymmetric ear tips (non-periodic shift, zero f00 wrap spike!)
    j_norm = jaw_open / 68.0
    j_shift = np.concatenate(([j_norm[0]], j_norm[:-1]))
    j_lag = gaussian_filter1d(j_shift, 0.75, mode="nearest")
    e_l = gaussian_filter1d(ear_pin, 0.85, mode="nearest")
    e_shift = np.concatenate(([ear_pin[0]], ear_pin[:-1]))
    e_r = gaussian_filter1d(e_shift, 0.85, mode="nearest")
    el_n = e_l / 32.0
    er_n = e_r / 32.0
    return {
        "jaw":       world_euler_rot(jaw_open),
        # Wet pink tongue stays nestled inside lower jaw floor + gentle delayed follow-through on chomp!
        "tongue_01": world_euler_rot(-3.8 * j_norm - 1.2 * j_lag),
        "tongue_02": world_euler_rot(-5.0 * j_norm - 2.0 * j_lag),
        "ear_01_l":  world_euler_rot(-e_l, +18.0 * el_n, +15.0 * el_n),
        "ear_02_l":  world_euler_rot(-7.0 * el_n - 2.0 * j_lag, 0.0, 0.0),
        "ear_01_r":  world_euler_rot(-e_r, -18.0 * er_n, -15.0 * er_n),
        "ear_02_r":  world_euler_rot(-7.0 * er_n - 2.0 * j_lag, 0.0, 0.0),
    }


# ---------------------------------------------------------------------------
# 1. AttackBite V3.1 (50f / 0.817s — Point-Blank Quick Throat Bite, X_cap = 0 cm!)
#    Zero capsule slide + crisp alternating lifted front lunge steps + wide 68-deg fang gape hold!
#    Live Contact: 0.20..0.36s (Wide gape 0.09..0.26s -> violent snap shut @ 0.27..0.31s!)
# ---------------------------------------------------------------------------
def build_attack_quick_bite_v3(rig: WolfRigModel) -> tuple[dict[str, np.ndarray], dict]:
    n = 50
    t_s = np.arange(n, dtype=float) / float(FPS)
    dur = (n - 1) / float(FPS)  # 0.817s
    u = t_s / dur
    x_cap = eval_capsule_travel_m(t_s, CAPSULE_PROFILES_CM["AttackBite"])

    u_s1 = _shift_t(t_s, 0.014, dur)
    u_s2 = _shift_t(t_s, 0.026, dur)
    u_s3 = _shift_t(t_s, 0.038, dur)
    u_ch = _shift_t(t_s, 0.048, dur)
    u_nk = _shift_t(t_s, 0.064, dur)
    u_hd = _shift_t(t_s, 0.078, dur)

    # Compact, visceral point-blank surge: quick 0.16s shoulder drop -> explosive wide-jaw lunge -> short tear -> settle!
    pelvis_off = np.column_stack([
        aperiodic_keys_curve(u, [
            (0.000,  0.000), (0.175, -0.018), (0.335, +0.026), (0.490, -0.028),
            (0.640, +0.016), (0.860,  0.000), (1.000,  0.000),
        ], sigma=0.50),
        aperiodic_keys_curve(u, [
            (0.000,  0.000), (0.155, +0.068), (0.220, +0.062), (0.335, -0.155),
            (0.470, -0.130), (0.640, -0.055), (0.865,  0.000), (1.000,  0.000),
        ], sigma=0.50),
        aperiodic_keys_curve(u, [
            (0.000, -0.015), (0.165, -0.088), (0.225, -0.080), (0.335, +0.024),
            (0.460, -0.048), (0.640, -0.036), (0.880, -0.015), (1.000, -0.015),
        ], sigma=0.50),
    ])

    def _p_wave(uu):
        return aperiodic_keys_curve(uu, [
            (0.000,  0.0), (0.180, -10.5), (0.325, +11.5), (0.480, +6.0),
            (0.750, +1.0), (0.940,   0.0), (1.000,   0.0),
        ], sigma=0.50)

    def _a_wave(uu):
        return aperiodic_keys_curve(uu, [
            (0.000,  0.0), (0.180, +15.0), (0.330, -16.0), (0.490, +7.5),
            (0.760, +1.5), (0.950,   0.0), (1.000,   0.0),
        ], sigma=0.50)

    def _y_wave(uu):
        return aperiodic_keys_curve(uu, [
            (0.000,  0.0), (0.175, -10.0), (0.325, +12.0), (0.465, -20.0),
            (0.610, +16.0), (0.780,  -3.0), (0.935,   0.0), (1.000,   0.0),
        ], sigma=0.48)

    def _r_wave(uu):
        return aperiodic_keys_curve(uu, [
            (0.000,  0.0), (0.175, -8.0), (0.330, +12.0), (0.470, -16.0),
            (0.620, +12.0), (0.810,  0.0), (1.000,   0.0),
        ], sigma=0.48)

    # Vestibulo-collic 1P camera-lock: keep proven 0-clamp torso/limb kinematics intact, while neck+head compensate
    # torso pitch and crane UP smoothly to aim snout (+22..+26 deg) & wide-open 68-deg fangs straight at standing 1P camera!
    # (Rest snout is -15.7 deg -> target world head pitch_down = -15.7 - desired_elev_up)
    chest_pitch_est = (_p_wave(u) + 0.28 * _a_wave(u_s1) + 0.38 * _a_wave(u_s2)
                       + 0.34 * _a_wave(u_s3) - 0.22 * _p_wave(u_ch) + 2.0)
    desired_snout_up = aperiodic_keys_curve(t_s, [
        (0.000,  -8.0), (0.095, +18.0), (0.195, +26.0), (0.310, +25.0),
        (0.450, +20.0), (0.600, +12.0), (0.740,  -4.0), (dur,  -14.0),
    ], sigma=0.65)
    # Total pitch_down delta needed across neck_01 + neck_02 + head so snout aims at +desired_snout_up deg:
    # (rest snout is -15.7 deg => head_world_pitch_down = -15.7 - desired_snout_up)
    total_neck_head_pd = np.clip((-15.7 - desired_snout_up) - chest_pitch_est, -56.0, +10.0)
    torso_yaw_est = (0.04 * _y_wave(u) + 0.06 * _y_wave(u_s1) + 0.08 * _y_wave(u_s2)
                     + 0.09 * _y_wave(u_s3) + 0.10 * _y_wave(u_ch))

    torso_loc = {
        "pelvis":   world_euler_rot(_p_wave(u), 0.04 * _y_wave(u), 0.04 * _r_wave(u)),
        "spine_01": world_euler_rot(_a_wave(u_s1) * 0.28, 0.06 * _y_wave(u_s1), 0.05 * _r_wave(u_s1)),
        "spine_02": world_euler_rot(_a_wave(u_s2) * 0.38, 0.08 * _y_wave(u_s2), 0.07 * _r_wave(u_s2)),
        "spine_03": world_euler_rot(_a_wave(u_s3) * 0.34, 0.09 * _y_wave(u_s3), 0.08 * _r_wave(u_s3)),
        "chest":    world_euler_rot(-0.22 * _p_wave(u_ch) + 2.0, 0.10 * _y_wave(u_ch), 0.09 * _r_wave(u_ch)),
        "neck_01":  world_euler_rot(total_neck_head_pd * 0.30, -0.25 * torso_yaw_est, 0.18 * _r_wave(u_nk)),
        "neck_02":  world_euler_rot(total_neck_head_pd * 0.30, -0.35 * torso_yaw_est, 0.20 * _r_wave(u_nk)),
        "head":     world_euler_rot(total_neck_head_pd * 0.40, -0.40 * torso_yaw_est + 0.22 * _y_wave(u_hd), 0.24 * _r_wave(u_hd)),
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
            # Deliberate staggered front lunge-step + crisp lifted recovery step (ZERO sliding!)
            if is_left:
                steps = [
                    (0.13, 0.27, +0.185, 0.115, +0.020),
                    (0.54, 0.72,  0.000, 0.075,  0.000),
                ]
                stance_lat = aperiodic_keys_curve(t_s, [
                    (0.00, 0.000), (0.15, 0.000), (0.25, +0.025), (0.56, +0.025), (0.70, 0.000), (dur, 0.000),
                ], sigma=0.35)
            else:
                steps = [
                    (0.18, 0.32, +0.125, 0.095, +0.015),
                    (0.60, 0.77,  0.000, 0.070,  0.000),
                ]
                stance_lat = aperiodic_keys_curve(t_s, [
                    (0.00, 0.000), (0.20, 0.000), (0.30, -0.025), (0.62, -0.025), (0.75, 0.000), (dur, 0.000),
                ], sigma=0.35)
            contact_u, contact_f, gc, air = build_ground_locked_paw_plan(t_s, x_cap, rest_s[1], steps)
            sole_p = -32.0 * air
            j_tgt = 26.0 - 62.0 * air + 10.0 * aperiodic_pulse(u, 0.48, 0.12, 0.12)
            st_tgt = None
            knee_f = contact_f - 0.058 * gc + 0.036 * air
            knee_u = contact_u + 0.100 * gc + 0.030 * air
            air_splay = (+5.0 if is_left else -5.0) * air
            limb_mode = "pounce_front"
        else:
            contact_u, contact_f, gc, air = build_ground_locked_paw_plan(t_s, x_cap, rest_s[1], [])
            stance_lat = None
            sole_p = np.zeros(n)
            coil_c = aperiodic_pulse(u, 0.18, 0.08, 0.06)
            drive_ext = aperiodic_pulse(u, 0.34, 0.06, 0.14)
            j_tgt = 68.0 + 22.0 * coil_c - 32.0 * drive_ext
            st_tgt = -58.0 - 16.0 * coil_c + 26.0 * drive_ext
            knee_f = contact_f - 0.060 - 0.018 * coil_c + 0.085 * drive_ext
            knee_u = contact_u + 0.154 - 0.018 * drive_ext
            air_splay = np.zeros(n)
            limb_mode = "action"

        bw, met = solve_limb_ground_locked(
            rig, pk, w_pos, w_delta,
            np.column_stack([knee_u, knee_f]),
            np.column_stack([contact_u, contact_f]),
            ground_contact=gc, sole_pitch_deg=sole_p, mode=limb_mode, x_cap_m=x_cap,
            joint_target_deg=j_tgt, stifle_target_deg=st_tgt,
            air_splay_deg=air_splay, stance_lat_x_m=stance_lat, max_nfev=280,
        )
        limb_w[pk] = bw
        metrics[pk] = met

    # Wide, unmistakable predatory jaw gape with silky C2 snap-close (5-frame ease-in chomp, zero frame-skip pop!)
    jaw_open = aperiodic_keys_curve(t_s, [
        (0.000, 18.0), (0.060, 48.0), (0.105, 64.0), (0.185, 68.0), (0.245, 67.0),
        (0.320,  3.5), (0.405,  4.5), (0.505, 26.0), (0.635, 20.0), (0.760,  5.0), (dur, 4.0),
    ], sigma=0.72)
    ear_pin = aperiodic_keys_curve(u_hd, [
        (0.000,  8.0), (0.150, 32.0), (0.370, 36.0), (0.600, 29.0), (0.860, 10.0), (1.000,  6.0),
    ], sigma=0.75)
    extra = _make_face_extra(jaw_open, ear_pin)
    packed = rig.pack_blender_pose_track(n, pelvis_off, w_delta, limb_w, extra)
    metrics.update({
        "frames": n, "duration_s": round(dur, 3), "loop": False,
        "capsule_travel_cm": 0.0,
        "contact_window_s": [0.20, 0.36],
        "max_jaw_deg": round(float(jaw_open.max()), 1),
        "jaw_frames_gt55": int(np.sum(jaw_open >= 55.0)),
    })
    return packed, metrics


# ---------------------------------------------------------------------------
# 2. AttackClaw V3.2 (56f / 0.917s — Single Right-Forepaw Cleave, X_cap = +26 cm @ 0.16..0.34s!)
#    Replaces bear-like ER_RearSlamStrike! Ground-locked FL/HL/HR stepping synchronized 1:1 with lunge!
#    Live Contact: 0.22..0.42s (Peak cleave @ 0.30s!)
# ---------------------------------------------------------------------------
def build_attack_claw_v32(rig: WolfRigModel) -> tuple[dict[str, np.ndarray], dict]:
    n = 56
    t_s = np.arange(n, dtype=float) / float(FPS)
    dur = (n - 1) / float(FPS)  # 0.917s
    u = t_s / dur
    x_cap = eval_capsule_travel_m(t_s, CAPSULE_PROFILES_CM["AttackClaw"])

    # Pelvis COM: slight load onto left haunch -> compact local surge (capsule carries +26cm!) -> cushioned absorb
    pelvis_off = np.column_stack([
        aperiodic_keys_curve(u, [
            (0.000,  0.000), (0.045,  0.000), (0.160, +0.030), (0.235, +0.036),
            (0.365, -0.012), (0.520, -0.008), (0.760,  0.000), (1.000,  0.000),
        ], sigma=0.55),
        aperiodic_keys_curve(u, [
            (0.000,  0.000), (0.145, +0.045), (0.220, +0.048),
            (0.355, -0.042), (0.480, -0.038), (0.640, -0.016), (0.880,  0.000), (1.000,  0.000),
        ], sigma=0.55),
        aperiodic_keys_curve(u, [
            (0.000, -0.015), (0.155, -0.068), (0.230, -0.072),
            (0.335, +0.010), (0.450, -0.028), (0.560, -0.055), (0.760, -0.025), (0.930, -0.015), (1.000, -0.015),
        ], sigma=0.55),
    ])

    pel_pitch = aperiodic_keys_curve(u, [
        (0.000,   0.0), (0.155,  -9.0), (0.230, -10.5), (0.320,  -3.0),
        (0.415,  +6.5), (0.530,  +6.0), (0.680,  +2.0), (0.880,   0.0), (1.000,   0.0),
    ], sigma=0.60)
    sp_arch = aperiodic_keys_curve(u, [
        (0.000,   0.0), (0.155,  -3.5), (0.230,  -4.5), (0.320, -11.0),
        (0.425,  +7.5), (0.550,  +6.0), (0.780,  +1.5), (0.950,   0.0), (1.000,   0.0),
    ], sigma=0.60)

    def _slash_yaw(uu):
        return aperiodic_keys_curve(uu, [
            (0.000,   0.0), (0.145, -14.0), (0.225, -20.0), (0.375, +24.0),
            (0.515, +15.0), (0.760,  +2.0), (0.940,   0.0), (1.000,   0.0),
        ], sigma=0.52)

    def _slash_roll(uu):
        return aperiodic_keys_curve(uu, [
            (0.000,   0.0), (0.145, -11.0), (0.225, -16.0), (0.375, +14.0),
            (0.525,  +8.0), (0.770,   0.0), (0.940,   0.0), (1.000,   0.0),
        ], sigma=0.52)

    yaw_lead = _slash_yaw(u)
    yaw_mid = _slash_yaw(_shift_t(t_s, 0.015, dur))
    yaw_top = _slash_yaw(_shift_t(t_s, 0.030, dur))
    roll_lead = _slash_roll(u)
    roll_mid = _slash_roll(_shift_t(t_s, 0.015, dur))
    roll_top = _slash_roll(_shift_t(t_s, 0.030, dur))

    # Proud roaring claw cleave: keep proven 0-clamp body & paw-slash mechanics while vestibulo-collic neck+head lift
    # keeps snout & 66-deg snarling jaws aimed straight UP (+22..+26 deg) into 1P camera throughout windup & cleave!
    chest_pitch_est = pel_pitch + sp_arch + (2.5 - 0.18 * pel_pitch)
    desired_snout_up = aperiodic_keys_curve(t_s, [
        (0.000,  -8.0), (0.115, +18.0), (0.230, +25.5), (0.360, +25.0),
        (0.500, +19.0), (0.670,  +8.0), (0.820,  -6.0), (dur,  -14.0),
    ], sigma=0.68)
    total_neck_head_pd = np.clip((-15.7 - desired_snout_up) - chest_pitch_est, -56.0, +10.0)
    chest_yaw_est = 0.10 * yaw_lead + 0.16 * yaw_lead + 0.22 * yaw_mid + 0.24 * yaw_mid + 0.28 * yaw_top
    chest_roll_est = 0.12 * roll_lead + 0.16 * roll_lead + 0.20 * roll_mid + 0.24 * roll_mid + 0.28 * roll_top

    torso_loc = {
        "pelvis":   world_euler_rot(pel_pitch, 0.10 * yaw_lead, 0.12 * roll_lead),
        "spine_01": world_euler_rot(sp_arch * 0.26, 0.16 * yaw_lead, 0.16 * roll_lead),
        "spine_02": world_euler_rot(sp_arch * 0.38, 0.22 * yaw_mid,  0.20 * roll_mid),
        "spine_03": world_euler_rot(sp_arch * 0.36, 0.24 * yaw_mid,  0.24 * roll_mid),
        "chest":    world_euler_rot(2.5 - 0.18 * pel_pitch, 0.28 * yaw_top, 0.28 * roll_top),
        "neck_01":  world_euler_rot(total_neck_head_pd * 0.30, -0.32 * chest_yaw_est, -0.26 * chest_roll_est),
        "neck_02":  world_euler_rot(total_neck_head_pd * 0.30, -0.34 * chest_yaw_est, -0.28 * chest_roll_est),
        "head":     world_euler_rot(total_neck_head_pd * 0.40, -0.34 * chest_yaw_est, -0.32 * chest_roll_est),
    }
    w_pos, w_delta = rig.eval_torso_fk(n, pelvis_off, torso_loc)

    limb_w: dict[str, dict[str, R]] = {}
    metrics = {}
    for pk in ("FL", "FR", "HL", "HR"):
        info = rig.limb_info[pk]
        rest_s = info["rest_sole_uf"]

        if pk == "FR":
            # Striking right forepaw: lifts proudly at 0.04s, slashes FAR FORWARD past snout (+56cm local!),
            # slams down at 0.46s (world = +0.26 + 0.14 = +0.40 m, capsule already stopped at 0.34s!),
            # then lifts cleanly 0.62..0.80s back to world +0.26 m (= local 0.00 m)!
            air_strike = smoothstep(0.035, 0.110, t_s) * (1.0 - smoothstep(0.400, 0.475, t_s))
            air_ret = smoothstep(0.605, 0.675, t_s) * (1.0 - smoothstep(0.755, 0.830, t_s))
            air = np.clip(gaussian_filter1d(np.maximum(air_strike, air_ret), 0.55, mode="nearest"), 0.0, 1.0)
            gc = np.clip(1.0 - air, 0.0, 1.0)

            contact_u = 0.0062 + aperiodic_keys_curve(t_s, [
                (0.000, 0.000), (0.040, 0.000), (0.120, 0.250), (0.195, 0.440), (0.230, 0.450),
                (0.295, 0.395), (0.355, 0.205), (0.415, 0.075), (0.470, 0.000), (0.615, 0.000),
                (0.715, 0.080), (0.820, 0.000), (dur,   0.000),
            ], sigma=0.50)
            # World forward position: strictly 0 while grounded [0..0.04], slashes to local +0.56m @ 0.295s,
            # plants at world +0.40m (local +0.14m) across [0.47..0.615], lifts back to world +0.26m (local 0) [0.82..end]!
            w_f_rel = aperiodic_keys_curve(t_s, [
                (0.000, 0.000), (0.040, 0.000), (0.120, +0.065), (0.195, +0.145), (0.230, +0.190),
                (0.295, +0.720), (0.355, +0.690), (0.415, +0.495), (0.470, +0.400), (0.615, +0.400),
                (0.820, +0.260), (dur,   +0.260),
            ], sigma=0.45)
            # Enforce exact world constancy during planted windows!
            w_f_rel = np.where(t_s <= 0.040, 0.000, w_f_rel)
            w_f_rel = np.where((t_s >= 0.470) & (t_s <= 0.615), 0.400, w_f_rel)
            w_f_rel = np.where(t_s >= 0.820, 0.260, w_f_rel)
            contact_f = rest_s[1] + w_f_rel - x_cap

            sole_p = aperiodic_keys_curve(t_s, [
                (0.000, 0.0), (0.045, 0.0), (0.195, -28.0), (0.295, -22.0), (0.390, -18.0),
                (0.470, 0.0), (0.615, 0.0), (0.715, -22.0), (0.820, 0.0), (dur, 0.0),
            ], sigma=0.50)
            j_tgt = aperiodic_keys_curve(t_s, [
                (0.000, +26.0), (0.045, +26.0), (0.195, -38.0), (0.295, +20.0), (0.385, -4.0),
                (0.485, +34.0), (0.615, +28.0), (0.715, -28.0), (0.830, +26.0), (dur, +26.0),
            ], sigma=0.50)
            claw_roll = aperiodic_keys_curve(t_s, [
                (0.000, 0.0), (0.045, 0.0), (0.195, -18.0), (0.295, +4.0),
                (0.380, +16.0), (0.480, 0.0), (dur, 0.0),
            ], sigma=0.50)
            claw_yaw = aperiodic_keys_curve(t_s, [
                (0.000, 0.0), (0.045, 0.0), (0.195, -10.0), (0.305, +12.0),
                (0.395, +14.0), (0.490, 0.0), (dur, 0.0),
            ], sigma=0.50)
            knee_f = contact_f - 0.058 * gc + 0.040 * air
            knee_u = contact_u + 0.100 * gc + 0.025 * air
            bw, met = solve_limb_ground_locked(
                rig, pk, w_pos, w_delta,
                np.column_stack([knee_u, knee_f]),
                np.column_stack([contact_u, contact_f]),
                ground_contact=gc, sole_pitch_deg=sole_p, mode="pounce_front", x_cap_m=x_cap,
                joint_target_deg=j_tgt, air_splay_deg=claw_roll, air_yaw_deg=claw_yaw,
                lower_roll_follow=0.70, lower_yaw_follow=0.80, max_nfev=300,
            )

        elif pk == "FL":
            # Support left forepaw: welded at world 0 during windup (0..0.17s), lifts cleanly 0.17..0.34s
            # advancing +30 cm in world space (wide catch!), then takes a small lifted settle step 0.66..0.84s to world +0.26 m!
            steps = [
                (0.155, 0.345, +0.300, 0.120, +0.015),
                (0.660, 0.840, +0.260, 0.068,  0.000),
            ]
            contact_u, contact_f, gc, air = build_ground_locked_paw_plan(t_s, x_cap, rest_s[1], steps)
            stance_lat = aperiodic_keys_curve(t_s, [
                (0.00, 0.000), (0.19, 0.000), (0.32, +0.026), (0.68, +0.026), (0.82, 0.000), (dur, 0.000),
            ], sigma=0.35)
            sole_p = -30.0 * air
            j_tgt = 26.0 - 60.0 * air + 10.0 * aperiodic_pulse(u, 0.48, 0.10, 0.10)
            knee_f = contact_f - 0.058 * gc + 0.042 * air
            knee_u = contact_u + 0.102 * gc + 0.026 * air
            bw, met = solve_limb_ground_locked(
                rig, pk, w_pos, w_delta,
                np.column_stack([knee_u, knee_f]),
                np.column_stack([contact_u, contact_f]),
                ground_contact=gc, sole_pitch_deg=sole_p, mode="pounce_front", x_cap_m=x_cap,
                joint_target_deg=j_tgt, air_splay_deg=+4.5 * air, stance_lat_x_m=stance_lat, max_nfev=280,
            )

        else:
            # Hind legs (HL/HR): welded at world 0 through explosive push-off (0..0.28/0.33s),
            # then staggered lifted stride forward +26 cm in world space right to local 0.00 m!
            is_left = (info["side"] == "L")
            t_lift = 0.27 if is_left else 0.305
            t_land = 0.47 if is_left else 0.515
            steps = [(t_lift, t_land, +0.260, 0.095 if is_left else 0.088, 0.0)]
            contact_u, contact_f, gc, air = build_ground_locked_paw_plan(t_s, x_cap, rest_s[1], steps)
            sole_p = -26.0 * air
            coil_c = aperiodic_pulse(u, 0.21, 0.09, 0.06)
            drive_ext = aperiodic_pulse(u, 0.33, 0.06, 0.08)
            j_tgt = 68.0 + 18.0 * coil_c - 30.0 * drive_ext + 18.0 * air
            st_tgt = -55.0 - 11.0 * coil_c + 22.0 * drive_ext - 12.0 * air
            knee_f = contact_f - 0.060 * gc - 0.014 * coil_c + 0.085 * drive_ext - 0.020 * air
            knee_u = contact_u + 0.154 - 0.018 * drive_ext
            bw, met = solve_limb_ground_locked(
                rig, pk, w_pos, w_delta,
                np.column_stack([knee_u, knee_f]),
                np.column_stack([contact_u, contact_f]),
                ground_contact=gc, sole_pitch_deg=sole_p, mode="action", x_cap_m=x_cap,
                joint_target_deg=j_tgt, stifle_target_deg=st_tgt, max_nfev=280,
            )

        limb_w[pk] = bw
        metrics[pk] = met

    jaw_open = aperiodic_keys_curve(t_s, [
        (0.000, 14.0), (0.095, 48.0), (0.155, 64.0), (0.260, 66.0), (0.375, 62.0),
        (0.475, 22.0), (0.640, 14.0), (0.820,  5.0), (dur, 4.0),
    ], sigma=0.68)
    ear_pin = aperiodic_keys_curve(u, [
        (0.000, 6.0), (0.145, 28.0), (0.280, 34.0), (0.500, 26.0), (0.800, 10.0), (1.000, 6.0),
    ], sigma=0.75)
    extra = _make_face_extra(jaw_open, ear_pin)
    packed = rig.pack_blender_pose_track(n, pelvis_off, w_delta, limb_w, extra)
    metrics.update({
        "frames": n, "duration_s": round(dur, 3), "loop": False,
        "capsule_travel_cm": 26.0,
        "contact_window_s": [0.22, 0.42],
        "max_jaw_deg": round(float(jaw_open.max()), 1),
        "jaw_frames_gt55": int(np.sum(jaw_open >= 55.0)),
    })
    return packed, metrics


# ---------------------------------------------------------------------------
# 3. ER_DoubleSnapBite V2.1 (64f / 1.050s — Fast Serpentine 2-Hit Carving Bite!)
#    Hit 1: 0.22..0.36s (X_cap +24 cm @ 0.15..0.29s; 68-deg wide gape held 0.10..0.26s -> snap!)
#    Hit 2: 0.50..0.66s (X_cap +26 cm @ 0.44..0.58s; 70-deg wide gape held 0.40..0.55s -> snap!)
#    TRUE alternating ground-locked canine footwork (ZERO paw skating!)
# ---------------------------------------------------------------------------
def build_er_double_snap_bite_v2(rig: WolfRigModel) -> tuple[dict[str, np.ndarray], dict]:
    n = 64
    t_s = np.arange(n, dtype=float) / float(FPS)
    dur = (n - 1) / float(FPS)  # 1.050s
    u = t_s / dur
    x_cap = eval_capsule_travel_m(t_s, CAPSULE_PROFILES_CM["ER_DoubleSnapBite"])

    u_s1 = _shift_t(t_s, 0.016, dur)
    u_s2 = _shift_t(t_s, 0.030, dur)
    u_s3 = _shift_t(t_s, 0.044, dur)
    u_ch = _shift_t(t_s, 0.056, dur)
    u_nk = _shift_t(t_s, 0.072, dur)
    u_hd = _shift_t(t_s, 0.088, dur)

    # Compact local pelvis surge (capsule already delivers +24 + +26 = +50 cm!) + restrained lateral sway
    pelvis_off = np.column_stack([
        aperiodic_keys_curve(u, [
            (0.000,  0.000), (0.145, -0.024), (0.280, +0.026), (0.415, +0.030),
            (0.565, -0.028), (0.720, -0.010), (0.900,  0.000), (1.000,  0.000),
        ], sigma=0.48),
        aperiodic_keys_curve(u, [
            (0.000,  0.000), (0.135, +0.048), (0.265, -0.042), (0.410, +0.032),
            (0.555, -0.052), (0.700, -0.030), (0.880,  0.000), (1.000,  0.000),
        ], sigma=0.48),
        aperiodic_keys_curve(u, [
            (0.000, -0.015), (0.145, -0.084), (0.255, +0.018), (0.350, -0.048),
            (0.425, -0.072), (0.535, +0.022), (0.640, -0.078), (0.760, -0.044),
            (0.920, -0.015), (1.000, -0.015),
        ], sigma=0.48),
    ])

    def _pitch_wave(uu):
        return aperiodic_keys_curve(uu, [
            (0.000,   0.0), (0.145, -12.5), (0.265, +12.0), (0.410, -11.0),
            (0.550, +13.5), (0.680,  +5.5), (0.850,  +1.0), (0.960,   0.0), (1.000, 0.0),
        ], sigma=0.48)

    def _arch_wave(uu):
        return aperiodic_keys_curve(uu, [
            (0.000,   0.0), (0.145, +18.0), (0.265, -18.5), (0.415, +16.0),
            (0.555, -19.5), (0.685, +10.0), (0.870,  +2.0), (0.965,   0.0), (1.000, 0.0),
        ], sigma=0.48)

    def _yaw_wave(uu):
        return aperiodic_keys_curve(uu, [
            (0.000,   0.0), (0.145, -28.0), (0.275, +28.0), (0.415, +24.0),
            (0.560, -30.0), (0.685, -16.0), (0.820,  +4.0), (0.940,   0.0), (1.000, 0.0),
        ], sigma=0.45)

    def _roll_wave(uu):
        return aperiodic_keys_curve(uu, [
            (0.000,   0.0), (0.145, -16.0), (0.275, +20.0), (0.415, +16.0),
            (0.560, -22.0), (0.710,  -8.0), (0.910,   0.0), (1.000,   0.0),
        ], sigma=0.46)

    # Double-beat vestibulo-collic camera-lock: keep 0-clamp torso/limb drive intact, while neck+head crane UP
    # smoothly onto standing 1P camera (+22..+26 deg) on BOTH Bite 1 & Bite 2 and counter-lock yaw onto camera!
    chest_pitch_est = (_pitch_wave(u) + 0.28 * _arch_wave(u_s1) + 0.38 * _arch_wave(u_s2)
                       + 0.34 * _arch_wave(u_s3) - 0.22 * _pitch_wave(u_ch) + 2.0)
    desired_snout_up = aperiodic_keys_curve(t_s, [
        (0.000,  -8.0), (0.105, +20.0), (0.215, +26.0), (0.340, +22.0),
        (0.450, +23.5), (0.560, +26.5), (0.700, +18.0), (0.860,  +4.0), (0.970, -10.0), (dur, -14.0),
    ], sigma=0.62)
    total_neck_head_pd = np.clip((-15.7 - desired_snout_up) - chest_pitch_est, -56.0, +10.0)

    torso_yaw_est = (0.05 * _yaw_wave(u) + 0.06 * _yaw_wave(u_s1) + 0.08 * _yaw_wave(u_s2)
                     + 0.09 * _yaw_wave(u_s3) + 0.10 * _yaw_wave(u_ch))
    torso_loc = {
        "pelvis":   world_euler_rot(_pitch_wave(u), 0.05 * _yaw_wave(u), 0.05 * _roll_wave(u)),
        "spine_01": world_euler_rot(_arch_wave(u_s1) * 0.28, 0.06 * _yaw_wave(u_s1), 0.06 * _roll_wave(u_s1)),
        "spine_02": world_euler_rot(_arch_wave(u_s2) * 0.38, 0.08 * _yaw_wave(u_s2), 0.08 * _roll_wave(u_s2)),
        "spine_03": world_euler_rot(_arch_wave(u_s3) * 0.34, 0.09 * _yaw_wave(u_s3), 0.09 * _roll_wave(u_s3)),
        "chest":    world_euler_rot(-0.22 * _pitch_wave(u_ch) + 2.0, 0.10 * _yaw_wave(u_ch), 0.10 * _roll_wave(u_ch)),
        "neck_01":  world_euler_rot(total_neck_head_pd * 0.30, -0.28 * torso_yaw_est, 0.18 * _roll_wave(u_nk)),
        "neck_02":  world_euler_rot(total_neck_head_pd * 0.30, -0.34 * torso_yaw_est, 0.20 * _roll_wave(u_nk)),
        "head":     world_euler_rot(total_neck_head_pd * 0.40, -0.38 * torso_yaw_est + 0.20 * _yaw_wave(u_hd), 0.24 * _roll_wave(u_hd)),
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
            if is_left:
                steps = [
                    (0.13, 0.27, +0.290, 0.125, +0.018),
                    (0.46, 0.61, +0.540, 0.130, +0.014),
                    (0.79, 0.96, +0.500, 0.068,  0.000),
                ]
                stance_lat = aperiodic_keys_curve(t_s, [
                    (0.00, 0.000), (0.15, 0.000), (0.25, +0.022), (0.48, +0.022),
                    (0.59, +0.030), (0.81, +0.030), (0.94, 0.000), (dur, 0.000),
                ], sigma=0.35)
            else:
                steps = [
                    (0.17, 0.31, +0.240, 0.138, +0.018),
                    (0.42, 0.57, +0.570, 0.145, +0.018),
                    (0.84, 1.00, +0.500, 0.070,  0.000),
                ]
                stance_lat = aperiodic_keys_curve(t_s, [
                    (0.00, 0.000), (0.19, 0.000), (0.29, -0.018), (0.44, -0.018),
                    (0.55, -0.030), (0.86, -0.030), (0.98, 0.000), (dur, 0.000),
                ], sigma=0.35)
            contact_u, contact_f, gc, air = build_ground_locked_paw_plan(t_s, x_cap, rest_s[1], steps)
            sole_p = -30.0 * air
            j_tgt = 26.0 - 60.0 * air + 10.0 * aperiodic_pulse(u, 0.64, 0.08, 0.10)
            st_tgt = None
            knee_f = contact_f - 0.058 * gc + 0.042 * air
            knee_u = contact_u + 0.100 * gc + 0.028 * air
            air_splay = (+6.0 if is_left else -6.0) * air
            limb_mode = "pounce_front"
        else:
            if is_left:
                steps = [
                    (0.215, 0.365, +0.260, 0.092, 0.0),
                    (0.515, 0.690, +0.500, 0.095, 0.0),
                ]
            else:
                steps = [
                    (0.245, 0.395, +0.240, 0.088, 0.0),
                    (0.550, 0.725, +0.500, 0.090, 0.0),
                ]
            contact_u, contact_f, gc, air = build_ground_locked_paw_plan(t_s, x_cap, rest_s[1], steps)
            stance_lat = None
            sole_p = -26.0 * air
            coil1 = aperiodic_pulse(u, 0.145, 0.07, 0.05)
            drive1 = aperiodic_pulse(u, 0.245, 0.05, 0.06)
            drive2 = aperiodic_pulse(u, 0.530, 0.05, 0.06)
            j_tgt = 68.0 + 16.0 * coil1 - 28.0 * np.maximum(drive1, drive2) + 18.0 * air
            st_tgt = -55.0 - 10.0 * coil1 + 22.0 * np.maximum(drive1, drive2) - 12.0 * air
            knee_f = contact_f - 0.060 * gc - 0.012 * coil1 + 0.082 * np.maximum(drive1, drive2) - 0.020 * air
            knee_u = contact_u + 0.154 - 0.018 * np.maximum(drive1, drive2)
            air_splay = np.zeros(n)
            limb_mode = "action"

        bw, met = solve_limb_ground_locked(
            rig, pk, w_pos, w_delta,
            np.column_stack([knee_u, knee_f]),
            np.column_stack([contact_u, contact_f]),
            ground_contact=gc, sole_pitch_deg=sole_p, mode=limb_mode, x_cap_m=x_cap,
            joint_target_deg=j_tgt, stifle_target_deg=st_tgt,
            air_splay_deg=air_splay, stance_lat_x_m=stance_lat, max_nfev=300,
        )
        limb_w[pk] = bw
        metrics[pk] = met

    # TWO massive unmistakable predatory jaw gapes (68 & 70 deg) with silky 5-frame C2 snap-close!
    jaw_open = aperiodic_keys_curve(t_s, [
        (0.000, 18.0), (0.065, 50.0), (0.105, 64.0), (0.195, 68.0), (0.245, 67.0), (0.320,  4.0),
        (0.365, 28.0), (0.415, 64.0), (0.485, 70.0), (0.540, 69.0), (0.615,  3.5),
        (0.715, 22.0), (0.865, 14.0), (0.970,  5.0), (dur,    4.0),
    ], sigma=0.68)
    ear_pin = aperiodic_keys_curve(u_hd, [
        (0.000,  8.0), (0.120, 32.0), (0.300, 36.0), (0.580, 36.0), (0.740, 28.0), (0.910,  8.0), (1.000,  6.0),
    ], sigma=0.72)
    extra = _make_face_extra(jaw_open, ear_pin)
    packed = rig.pack_blender_pose_track(n, pelvis_off, w_delta, limb_w, extra)
    metrics.update({
        "frames": n, "duration_s": round(dur, 3), "loop": False,
        "capsule_travel_cm": 50.0,
        "contact_windows_s": [[0.22, 0.36], [0.50, 0.66]],
        "max_jaw_deg": round(float(jaw_open.max()), 1),
        "jaw_frames_gt55": int(np.sum(jaw_open >= 55.0)),
    })
    return packed, metrics


# ---------------------------------------------------------------------------
# 4. ER_DashCarveBite V2 (52f / 0.850s — Momentum-Preserving Sprint Lunge-Bite!)
#    X_cap = +96 cm carry_in across 0.00..0.38s (v0 = 379 cm/s -> v_end = 0 cm/s @ touchdown!)
#    Zero slam-brake entering from Run, zero foot drift during hind launch & 4-paw landing!
#    Live Contact: 0.18..0.38s (Peak snap @ 0.26s!)
# ---------------------------------------------------------------------------
def build_er_dash_carve_bite_v2(rig: WolfRigModel) -> tuple[dict[str, np.ndarray], dict]:
    n = 52
    t_s = np.arange(n, dtype=float) / float(FPS)
    dur = (n - 1) / float(FPS)  # 0.850s
    u = t_s / dur
    x_cap = eval_capsule_travel_m(t_s, CAPSULE_PROFILES_CM["ER_DashCarveBite"])

    u_s1 = _shift_t(t_s, 0.014, dur)
    u_s2 = _shift_t(t_s, 0.028, dur)
    u_s3 = _shift_t(t_s, 0.040, dur)
    u_ch = _shift_t(t_s, 0.052, dur)
    u_nk = _shift_t(t_s, 0.068, dur)
    u_hd = _shift_t(t_s, 0.082, dur)

    # Low streamlined sprint-to-airborne torpedo profile (minimal vertical pop at entry!)
    pelvis_off = np.column_stack([
        aperiodic_keys_curve(u, [
            (0.000,  0.000), (0.140, -0.024), (0.320, +0.032), (0.500, -0.016),
            (0.780,  0.000), (1.000,  0.000),
        ], sigma=0.50),
        aperiodic_keys_curve(u, [
            (0.000,  0.000), (0.110, -0.010), (0.290, -0.095), (0.460, -0.055),
            (0.680, -0.015), (0.880,  0.000), (1.000,  0.000),
        ], sigma=0.50),
        aperiodic_keys_curve(u, [
            (0.000, -0.032), (0.105, -0.062), (0.265, +0.105), (0.395, +0.025),
            (0.515, -0.092), (0.640, -0.048), (0.760, -0.040), (0.915, -0.015), (1.000, -0.015),
        ], sigma=0.50),
    ])

    def _dash_pitch(uu):
        return aperiodic_keys_curve(uu, [
            (0.000,  -4.0), (0.115, -14.5), (0.290, +10.5), (0.440,  +7.5),
            (0.575,  -6.5), (0.830,  -1.0), (1.000,   0.0),
        ], sigma=0.50)

    def _dash_arch(uu):
        return aperiodic_keys_curve(uu, [
            (0.000,  +3.0), (0.115, +17.5), (0.290, -19.0), (0.460, +10.0),
            (0.640,  +5.5), (0.880,  +1.0), (1.000,   0.0),
        ], sigma=0.50)

    def _dash_yaw(uu):
        return aperiodic_keys_curve(uu, [
            (0.000,   0.0), (0.130, -18.0), (0.310, +22.0), (0.470, -16.0),
            (0.680,  +5.0), (0.890,   0.0), (1.000,   0.0),
        ], sigma=0.46)

    def _dash_roll(uu):
        return aperiodic_keys_curve(uu, [
            (0.000,   0.0), (0.130, -13.0), (0.310, +18.0), (0.475, -14.0),
            (0.690,  +4.0), (0.900,   0.0), (1.000,   0.0),
        ], sigma=0.46)

    # Vestibulo-collic camera-lock during sprint dash-bite: preserves exact 0-clamp limb sprint/landing mechanics
    # while craning neck+head smoothly UP (+20..+26 deg) onto standing 1P player camera!
    chest_pitch_est = (_dash_pitch(u) + 0.28 * _dash_arch(u_s1) + 0.38 * _dash_arch(u_s2)
                       + 0.34 * _dash_arch(u_s3) - 2.0)
    desired_snout_up = aperiodic_keys_curve(t_s, [
        (0.000,  +2.0), (0.095, +20.0), (0.215, +26.0), (0.360, +23.5),
        (0.510, +16.0), (0.680,  +2.0), (0.790, -10.0), (dur,  -14.0),
    ], sigma=0.62)
    total_neck_head_pd = np.clip((-15.7 - desired_snout_up) - chest_pitch_est, -56.0, +10.0)

    torso_yaw_est = (0.05 * _dash_yaw(u) + 0.06 * _dash_yaw(u_s1) + 0.08 * _dash_yaw(u_s2)
                     + 0.09 * _dash_yaw(u_s3) + 0.10 * _dash_yaw(u_ch))
    torso_loc = {
        "pelvis":   world_euler_rot(_dash_pitch(u), 0.05 * _dash_yaw(u), 0.05 * _dash_roll(u)),
        "spine_01": world_euler_rot(_dash_arch(u_s1) * 0.28, 0.06 * _dash_yaw(u_s1), 0.06 * _dash_roll(u_s1)),
        "spine_02": world_euler_rot(_dash_arch(u_s2) * 0.38, 0.08 * _dash_yaw(u_s2), 0.08 * _dash_roll(u_s2)),
        "spine_03": world_euler_rot(_dash_arch(u_s3) * 0.34, 0.09 * _dash_yaw(u_s3), 0.09 * _dash_roll(u_s3)),
        "chest":    world_euler_rot(-2.0, 0.10 * _dash_yaw(u_ch), 0.10 * _dash_roll(u_ch)),
        "neck_01":  world_euler_rot(total_neck_head_pd * 0.30, -0.28 * torso_yaw_est, 0.18 * _dash_roll(u_nk)),
        "neck_02":  world_euler_rot(total_neck_head_pd * 0.30, -0.34 * torso_yaw_est, 0.20 * _dash_roll(u_nk)),
        "head":     world_euler_rot(total_neck_head_pd * 0.40, -0.38 * torso_yaw_est + 0.20 * _dash_yaw(u_hd), 0.24 * _dash_roll(u_hd)),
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
            # Front paws lift immediately out of gallop stride (0.01..0.04s), soar forward framing jaws,
            # plant staggered (FL @ 0.38s, FR @ 0.42s) RIGHT as capsule reaches X_cap = +0.96m (v=0!),
            # absorb wide-braced at world +1.10/+1.06m, then take a crisp lifted recovery step to world +0.96m (= local 0.00m)!
            if is_left:
                steps = [
                    (0.01, 0.38, +1.290, 0.240, +0.160),
                    (0.58, 0.74, +1.160, 0.072,  0.000),
                ]
                stance_lat = aperiodic_keys_curve(t_s, [
                    (0.00, 0.000), (0.38, +0.036), (0.58, +0.036), (0.74, 0.000), (dur, 0.000),
                ], sigma=0.40)
            else:
                steps = [
                    (0.03, 0.42, +1.255, 0.215, +0.145),
                    (0.64, 0.80, +1.160, 0.070,  0.000),
                ]
                stance_lat = aperiodic_keys_curve(t_s, [
                    (0.00, 0.000), (0.42, -0.034), (0.64, -0.034), (0.80, 0.000), (dur, 0.000),
                ], sigma=0.40)
            contact_u, contact_f, gc, air = build_ground_locked_paw_plan(t_s, x_cap, rest_s[1], steps)
            sole_p = -34.0 * air
            j_tgt = aperiodic_keys_curve(u, [
                (0.000, +24.0), (0.240, -50.0), (0.420, -10.0), (0.540, +38.0),
                (0.760, -24.0), (0.920, +26.0), (1.000, +24.0),
            ], sigma=0.55)
            st_tgt = None
            knee_f = contact_f - 0.058 * gc + 0.042 * air
            knee_u = contact_u + 0.100 * gc + 0.034 * air
            air_splay = (+8.5 if is_left else -8.5) * air
            limb_mode = "pounce_front"
        else:
            # Hind paws drive grounded off world 0 across 0.00..0.04/0.06s (exact 565cm/s gallop push-off!),
            # then kick cleanly back mid-flight & tuck forward to land at world +1.16m (= local 0.00m)
            # AFTER capsule has stopped (0.43s / 0.48s) => ZERO landing drift & ZERO clamps!
            if is_left:
                steps = [(0.04, 0.43, +1.160, 0.175, -0.185)]
            else:
                steps = [(0.06, 0.48, +1.160, 0.165, -0.170)]
            contact_u, contact_f, gc, air = build_ground_locked_paw_plan(t_s, x_cap, rest_s[1], steps)
            stance_lat = None
            sole_p = -30.0 * air
            j_tgt = aperiodic_keys_curve(u, [
                (0.000, +72.0), (0.090, +48.0), (0.245, +32.0), (0.440, +90.0),
                (0.600, +78.0), (0.860, +70.0), (1.000, +68.0),
            ], sigma=0.55)
            st_tgt = aperiodic_keys_curve(u, [
                (0.000, -60.0), (0.090, -44.0), (0.245, -32.0), (0.440, -72.0),
                (0.600, -68.0), (0.860, -58.0), (1.000, -56.0),
            ], sigma=0.55)
            hock_rel_f = aperiodic_keys_curve(u, [
                (0.000, -0.062), (0.085, -0.050), (0.245, +0.105), (0.480, -0.062), (1.000, -0.062),
            ], sigma=0.55)
            knee_f = contact_f + hock_rel_f
            knee_u = contact_u + 0.148
            air_splay = np.zeros(n)
            limb_mode = "pounce"

        bw, met = solve_limb_ground_locked(
            rig, pk, w_pos, w_delta,
            np.column_stack([knee_u, knee_f]),
            np.column_stack([contact_u, contact_f]),
            ground_contact=gc, sole_pitch_deg=sole_p, mode=limb_mode, x_cap_m=x_cap,
            joint_target_deg=j_tgt, stifle_target_deg=st_tgt,
            air_splay_deg=air_splay, stance_lat_x_m=stance_lat, max_nfev=300,
        )
        limb_w[pk] = bw
        metrics[pk] = met

    # Wide-open airborne lunge gape with silky C2 snap-close (5-frame ease-in chomp!)
    jaw_open = aperiodic_keys_curve(t_s, [
        (0.000, 28.0), (0.065, 56.0), (0.105, 65.0), (0.200, 68.0), (0.265, 67.0),
        (0.340,  3.5), (0.445,  5.0), (0.565, 22.0), (0.740, 12.0), (dur, 4.0),
    ], sigma=0.68)
    ear_pin = aperiodic_keys_curve(u_hd, [
        (0.000, 14.0), (0.120, 32.0), (0.340, 36.0), (0.560, 28.0), (0.860, 10.0), (1.000,  6.0),
    ], sigma=0.72)
    extra = _make_face_extra(jaw_open, ear_pin)
    packed = rig.pack_blender_pose_track(n, pelvis_off, w_delta, limb_w, extra)
    metrics.update({
        "frames": n, "duration_s": round(dur, 3), "loop": False,
        "capsule_travel_cm": 116.0,
        "contact_window_s": [0.18, 0.38],
        "max_jaw_deg": round(float(jaw_open.max()), 1),
        "jaw_frames_gt55": int(np.sum(jaw_open >= 55.0)),
    })
    return packed, metrics


# ---------------------------------------------------------------------------
# 5. AttackPounce V4 (64f / 1.050s — High-Pressure 1P Throat-Lock Pass-Through Pounce!)
#    Phase 1 (0.00..0.16s): Sprint-carry running gather (+54 cm carry-in, ZERO dead-stop brake!):
#                           FL/FR lift immediately out of gallop; HL/HR tuck under belly @ 0.05s & catapult!
#    Phase 2 (0.16..0.60s): High-pressure 1P throat-lock flight (C++ 76cm arc + 17.5cm local + +/-18 deg fair homing):
#                           Snout & 68-70 deg WIDE-OPEN FANGS + wide grappling claws stay LOCKED LEVEL ON 1P FACE
#                           for 25+ FULL FRAMES (0.11..0.53s) — NO early head duck or premature bite close!
#                           VIOLENT 3-frame impact chomp (70->3 deg) @ 0.53..0.58s right as wolf crosses target!
#    Phase 3 (0.60..1.05s): Decaying +45cm 4-paw dirt-skid brake (0.60..0.78s) -> staggered step & pivot-ready!
# ---------------------------------------------------------------------------
def build_attack_pounce_v3(rig: WolfRigModel) -> tuple[dict[str, np.ndarray], dict]:
    n = 64
    t_s = np.arange(n, dtype=float) / float(FPS)
    dur = (n - 1) / float(FPS)  # 1.050s
    u = t_s / dur
    x_cap_pre = eval_capsule_travel_m(t_s, CAPSULE_PROFILES_CM["AttackPounce"])

    pelvis_off = np.column_stack([
        0.014 * np.sin(2.0 * np.pi * (u - 0.36)) * aperiodic_pulse(t_s, 0.55, 0.12, 0.14),
        aperiodic_keys_curve(t_s, [
            (0.000, -0.020), (0.065, +0.030), (0.125, +0.060), (0.160, +0.035),
            (0.250, -0.085), (0.380, -0.115), (0.515, -0.095),
            (0.600, +0.010), (0.710, +0.030), (0.880,  0.000), (dur, 0.000),
        ], sigma=0.60),
        aperiodic_keys_curve(t_s, [
            (0.000, -0.035), (0.065, -0.110), (0.125, -0.145), (0.160, -0.115),
            (0.245, +0.095), (0.370, +0.175), (0.490, +0.140), (0.565, +0.040),
            (0.630, -0.105), (0.735, -0.110), (0.865, -0.030), (0.960, -0.015), (dur, -0.015),
        ], sigma=0.60),
    ])

    # HIGH-PRESSURE 1P FLIGHT POSTURE: preserve proven 0-clamp jump & skid torso kinematics, while vestibulo-collic
    # neck+head lock stares UP at player face during takeoff (+22 deg), level-proud at airborne apex (+8 deg when
    # C++ +76cm jump places head right at 1P eye level!), and UP again (+20 deg) on impact chomp & dirt-skid!
    pel_pitch = aperiodic_keys_curve(t_s, [
        (0.000,  -4.0), (0.080, -11.0), (0.145, -15.0), (0.235, -16.5),
        (0.360,  -5.5), (0.485,  -1.5), (0.570,  +5.0), (0.690,  -7.5),
        (0.840,  -2.0), (dur,     0.0),
    ], sigma=0.65)
    sp_arch = aperiodic_keys_curve(t_s, [
        (0.000,  +4.0), (0.095, +17.5), (0.145, +16.0), (0.255, -14.5),
        (0.390, -13.0), (0.515,  -4.0), (0.610,  +8.5), (0.760,  +4.5),
        (0.930,   0.0), (dur,     0.0),
    ], sigma=0.65)
    chest_pitch_est = pel_pitch + sp_arch - 2.0
    desired_snout_up = aperiodic_keys_curve(t_s, [
        (0.000,  +2.0), (0.105, +22.0), (0.180, +18.0), (0.310,  +8.0),
        (0.455, +12.0), (0.565, +22.0), (0.700, +18.0), (0.880,  -2.0), (dur, -14.0),
    ], sigma=0.68)
    total_neck_head_pd = np.clip((-15.7 - desired_snout_up) - chest_pitch_est, -56.0, +12.0)
    # Controlled bite-rip head roll on impact while keeping yaw locked near camera center (no -30 deg look-away!)
    bite_twist = aperiodic_keys_curve(t_s, [
        (0.000, 0.0), (0.450, 0.0), (0.525, +7.0), (0.585, -13.0),
        (0.675, +6.0), (0.810, 0.0), (dur, 0.0),
    ], sigma=0.58)
    torso_yaw_est = (0.06 + 0.08 + 0.10 + 0.12 + 0.14) * bite_twist

    torso_loc = {
        "pelvis":   world_euler_rot(pel_pitch, 0.06 * bite_twist, 0.08 * bite_twist),
        "spine_01": world_euler_rot(sp_arch * 0.30, 0.08 * bite_twist, 0.08 * bite_twist),
        "spine_02": world_euler_rot(sp_arch * 0.38, 0.10 * bite_twist, 0.10 * bite_twist),
        "spine_03": world_euler_rot(sp_arch * 0.32, 0.12 * bite_twist, 0.12 * bite_twist),
        "chest":    world_euler_rot(-2.0, 0.14 * bite_twist, 0.14 * bite_twist),
        "neck_01":  world_euler_rot(total_neck_head_pd * 0.30, -0.25 * torso_yaw_est, 0.18 * bite_twist),
        "neck_02":  world_euler_rot(total_neck_head_pd * 0.30, -0.35 * torso_yaw_est, 0.24 * bite_twist),
        "head":     world_euler_rot(total_neck_head_pd * 0.40, -0.40 * torso_yaw_est + 0.20 * bite_twist, 0.48 * bite_twist),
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
            # Front paws lift IMMEDIATELY out of sprint (0.01/0.03s -> ZERO dead-stop brake!),
            # reach HIGH & WIDE (+/-14 deg!) flanking the wide-open fangs (massive 1P silhouette!),
            # slam forward into dirt-skid brace (FL @ 0.59s, FR @ 0.62s) absorbing +45cm skid,
            # then take a crisp lifted step-in (0.79..0.95s) while wolf pivots back to player!
            t_up = 0.010 if is_left else 0.030
            t_dn = 0.590 if is_left else 0.620
            t_s0 = 0.790 if is_left else 0.840
            t_s1 = 0.945 if is_left else 0.995
            air_leap = smoothstep(t_up, t_up + 0.075, t_s) * (1.0 - smoothstep(t_dn - 0.075, t_dn, t_s))
            air_step = smoothstep(t_s0, t_s0 + 0.055, t_s) * (1.0 - smoothstep(t_s1 - 0.055, t_s1, t_s))
            air = np.clip(gaussian_filter1d(np.maximum(air_leap, air_step), 0.45, mode="nearest"), 0.0, 1.0)
            gc = np.clip(1.0 - air, 0.0, 1.0)

            lead_f = +0.405 if is_left else +0.365
            lead_u = +0.435 if is_left else +0.395
            contact_u = 0.0062 + aperiodic_keys_curve(t_s, [
                (0.000, 0.000), (t_up, 0.000), (0.240, lead_u), (0.420, lead_u + 0.025),
                (0.525, 0.190), (t_dn, 0.000), (t_s0, 0.000), (0.5 * (t_s0 + t_s1), 0.070),
                (t_s1, 0.000), (dur, 0.000),
            ], sigma=0.55)
            f_curve = aperiodic_keys_curve(t_s, [
                (0.000, +0.040), (t_up, +0.040), (0.240, lead_f), (0.435, lead_f + 0.015),
                (0.535, +0.265), (t_dn, +0.195), (0.780, +0.085), (t_s0, +0.085),
                (t_s1 - 0.018, 0.000), (t_s1, 0.000), (dur, 0.000),
            ], sigma=0.45)
            f_local = np.where(t_s >= t_s1 - 0.018, 0.000, f_curve)
            contact_f = rest_s[1] + f_local

            sole_p = aperiodic_keys_curve(t_s, [
                (0.000, 0.0), (t_up, 0.0), (0.240, -38.0), (0.440, -34.0),
                (0.535, -16.0), (t_dn, 0.0), (t_s0, 0.0), (0.5 * (t_s0 + t_s1), -24.0), (t_s1, 0.0), (dur, 0.0),
            ], sigma=0.55)
            j_tgt = aperiodic_keys_curve(t_s, [
                (0.000, +24.0), (0.240, -44.0), (0.435, -26.0),
                (t_dn, +34.0), (0.700, +42.0), (0.5 * (t_s0 + t_s1), -26.0), (t_s1, +26.0), (dur, +24.0),
            ], sigma=0.60)
            st_tgt = None
            knee_f = contact_f - 0.060 * gc + 0.036 * air
            knee_u = contact_u + 0.100 * gc + 0.030 * air
            air_splay = (+14.0 if is_left else -14.0) * air_leap
            limb_mode = "pounce_front"
            audit_x = np.zeros_like(t_s)
        else:
            # REAL RUNNING TAKEOFF: Hind paws tuck forward out of gallop (0.00..0.05s) -> PLANT under belly (+15cm)
            # across 0.05..0.16s, sweeping ground-locked backward by -delta(x_cap_pre) = -26cm into EXPLOSIVE CATAPULT!
            t_plant = 0.050 if is_left else 0.065
            t_up = 0.155 if is_left else 0.170
            t_dn = 0.630 if is_left else 0.665
            air_gather = 1.0 - smoothstep(0.005, t_plant + 0.012, t_s)
            air_leap = smoothstep(t_up, t_up + 0.070, t_s) * (1.0 - smoothstep(t_dn - 0.070, t_dn, t_s))
            air = np.clip(gaussian_filter1d(np.maximum(air_gather, air_leap), 0.55, mode="nearest"), 0.0, 1.0)
            gc = np.clip(1.0 - air, 0.0, 1.0)

            contact_u = 0.0062 + aperiodic_keys_curve(t_s, [
                (0.000, 0.085), (t_plant, 0.000), (t_up, 0.000), (0.290, 0.265), (0.440, 0.285),
                (0.555, 0.110), (t_dn, 0.000), (dur, 0.000),
            ], sigma=0.55)
            x_at_plant = float(eval_capsule_travel_m(np.array([t_plant]), CAPSULE_PROFILES_CM["AttackPounce"])[0])
            f_push_locked = (x_at_plant + 0.150) - x_cap_pre
            f_at_up = float(f_push_locked[min(n - 1, int(round((t_up + 0.015) * FPS)))])
            f_curve = aperiodic_keys_curve(t_s, [
                (0.000, +0.020), (t_plant, +0.150), (t_up + 0.015, f_at_up),
                (0.285, -0.310), (0.435, -0.150), (0.560, +0.085),
                (t_dn, +0.065), (0.790, 0.000), (dur, 0.000),
            ], sigma=0.45)
            f_local = np.where((t_s >= t_plant) & (t_s <= t_up + 0.015), f_push_locked, f_curve)
            f_local = np.where(t_s >= 0.790, 0.000, f_local)
            contact_f = rest_s[1] + f_local

            sole_p = -34.0 * air_leap - 20.0 * air_gather
            j_tgt = aperiodic_keys_curve(t_s, [
                (0.000, +86.0), (0.115, +96.0), (0.265, +24.0), (0.495, +104.0),
                (0.675, +84.0), (0.860, +70.0), (dur, +68.0),
            ], sigma=0.60)
            st_tgt = aperiodic_keys_curve(t_s, [
                (0.000, -72.0), (0.115, -84.0), (0.265, -24.0), (0.495, -82.0),
                (0.675, -74.0), (0.860, -60.0), (dur, -58.0),
            ], sigma=0.60)
            hock_rel_f = aperiodic_keys_curve(t_s, [
                (0.000, -0.055), (0.115, -0.075), (0.265, +0.115), (0.520, -0.065), (dur, -0.062),
            ], sigma=0.60)
            knee_f = contact_f + hock_rel_f
            knee_u = contact_u + 0.148
            air_splay = np.zeros(n)
            limb_mode = "pounce"
            audit_x = np.where(t_s <= 0.30, x_cap_pre, x_cap_pre[-1])

        bw, met = solve_limb_ground_locked(
            rig, pk, w_pos, w_delta,
            np.column_stack([knee_u, knee_f]),
            np.column_stack([contact_u, contact_f]),
            ground_contact=gc, sole_pitch_deg=sole_p, mode=limb_mode, x_cap_m=audit_x,
            joint_target_deg=j_tgt, stifle_target_deg=st_tgt,
            air_splay_deg=air_splay, max_nfev=300,
        )
        limb_w[pk] = bw
        metrics[pk] = met

    # MAXIMUM 1P TERROR JAW TIMING with silky 5-frame C2 impact chomp (zero stop-motion pop!):
    jaw_open = aperiodic_keys_curve(t_s, [
        (0.000, 26.0), (0.070, 55.0), (0.125, 66.0), (0.300, 70.0),
        (0.515, 69.0), (0.590,  3.5), (0.680,  6.5), (0.805, 24.0),
        (0.950,  6.0), (dur,    4.0),
    ], sigma=0.72)
    ear_pin = aperiodic_keys_curve(t_s, [
        (0.000, 22.0), (0.120, 32.0), (0.580, 36.0), (0.720, 28.0), (0.880, 10.0), (dur, 6.0),
    ], sigma=0.75)
    extra = _make_face_extra(jaw_open, ear_pin)
    packed = rig.pack_blender_pose_track(n, pelvis_off, w_delta, limb_w, extra)
    metrics.update({
        "frames": n, "duration_s": round(dur, 3), "loop": False,
        "capsule_travel_cm": 54.0,
        "landing_skid_cm": 45.0,
        "travel_window_s": [0.16, 0.60],
        "contact_window_s": [0.30, 0.60],
        "max_jaw_deg": round(float(jaw_open.max()), 1),
        "jaw_frames_gt55": int(np.sum(jaw_open >= 55.0)),
        "apex_pelvis_z_cm": round(float(pelvis_off[:, 2].max() * 100.0), 1),
        "crouch_pelvis_z_cm": round(float(pelvis_off[:, 2].min() * 100.0), 1),
    })
    return packed, metrics


COMBAT_V2_BUILDERS = [
    ("AttackBite",        build_attack_quick_bite_v3),
    ("AttackClaw",        build_attack_claw_v32),
    ("ER_DoubleSnapBite", build_er_double_snap_bite_v2),
    ("ER_DashCarveBite",  build_er_dash_carve_bite_v2),
    ("AttackPounce",      build_attack_pounce_v3),
]


def solve_all_combat_v2(
    out_npz: Path,
    out_audit: Path,
) -> dict:
    out_npz.parent.mkdir(parents=True, exist_ok=True)
    out_audit.parent.mkdir(parents=True, exist_ok=True)
    rig = WolfRigModel(GEOM_JSON)
    arrays = {}
    audit = {}
    for name, fn in COMBAT_V2_BUILDERS:
        packed, met = fn(rig)
        for k, v in packed.items():
            arrays[f"{name}__{k}"] = v
        audit[name] = met
        clamps = {pk: met[pk]["clamped_entries"] for pk in ("FL", "FR", "HL", "HR")}
        slips = {pk: met[pk]["max_slip_3d_cm_pf"] for pk in ("FL", "FR", "HL", "HR")}
        spans = {pk: met[pk]["max_planted_span_cm"] for pk in ("FL", "FR", "HL", "HR")}
        minz = {pk: met[pk]["min_sole_cm"] for pk in ("FL", "FR", "HL", "HR")}
        print(
            f"[V2-SOLVED] {name:18s} {met['frames']:2d}f/{met['duration_s']:.3f}s "
            f"jaw={met['max_jaw_deg']:4.1f}deg(>55:{met.get('jaw_frames_gt55',0):2d}f) clamps={clamps} "
            f"slip_pf(cm)={slips} span(cm)={spans} minZ={minz}",
            flush=True,
        )
    np.savez_compressed(str(out_npz), **arrays)
    out_audit.write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    return audit


if __name__ == "__main__":
    work = Path(r"D:/FPS3D/FPSGAME/Work/ForestWolf_CombatV2_20261222")
    audit_path = Path(r"F:/FPSGAMEData/ArtProduction/ForestWolf/Stage3_Anims/combat_v2_audit.json")
    solve_all_combat_v2(work / "combat_v2.npz", audit_path)
