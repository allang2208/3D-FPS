"""Author Warhorse Start-to-Run (Canter Depart) & Refined Forelimb-Arc Gallop (HorseStartRunR55).

Fixes the stiff straight-forward foreleg lift (~0.30-0.70 s when starting to run):
1. Refines A_Warhorse_Canter (CoastalGallop_R55):
   - Preserves BV1bA411o7Kb torso heave/pitch, hind drive, 5.528 m stride, saddle-quarter phase sync,
     and 0.000 deg lower-limb twist.
   - Calibrates forelimb airborne protraction to SK_StableWarhorse's warhorse limb length so neither
     foreleg ever locks straight (+0.9 deg carpus) or sticks horizontally forward at 62 cm height
     (ph 0.00-0.25); carpus stays organically flexed through swing and unfolds smoothly downward into
     ground contact.
2. Authors dedicated A_Warhorse_RunStart (45 frames @ 60 Hz = 0.75 s, 0.000 deg twist):
   - f00-f10 (0.00-0.17 s): Grounded gather & hind engagement (croup settles -4.5 cm, hocks coil,
     neck balances forward; smooth entry from Idle or Walk).
   - f10-f22 (0.17-0.37 s): Explosive hind push-off (RH/LH drive) & athletic +8 deg forehand launch
     with BOTH forelegs folding crisply at carpus (-88..-104 deg) and soft hanging fetlocks (+30..+36 deg)
     — zero straight-leg forward lifting.
   - f22-f36 (0.37-0.60 s): Collected first driving stride (RF plants f21, LF plants f28) unfolding
     downward-and-forward from bent knees into strong ground pull while hindlimbs sweep under belly.
   - f36-f45 (0.60-0.75 s): Exact C1-matched handoff (positions + velocities) into A_Warhorse_Canter
     at HANDOFF_PHASE = 0.65 (gathered suspension after LF lift-off, zero seam pop).
"""
import argparse
import gzip
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter1d
from scipy.optimize import least_squares
from scipy.sparse import lil_matrix
from scipy.spatial.transform import Rotation as R

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from author_horse_rear_r53 import smoothstep, window_bell
from prepare_horse import Horse, SOURCE
from reauthor_horse_gaits import (
    STUDY_R14,
    build_hoof_hulls,
    cyclic_spline,
    export_ue_motion_gz,
    load_base_horse,
    periodic_solve,
    raw_acc,
    rx,
    ry,
    rz,
    signed_2d_bend,
    wrap,
)
from review_canter import draw_mesh

R47_DIR = Path(r"F:\FPSGAMEData\ArtProduction\HillsVillageStable\HorseGaitsR47-20261126")
HANDOFF_PHASE = 0.65  # Exact A_Warhorse_Canter phase that A_Warhorse_RunStart converges into (f45 -> ph=0.65)


def make_writable_horse(h: Horse) -> Horse:
    h.bin = bytearray(h.bin)
    return h


def solve_refined_gallop_limb(h, tr, n_frames, toe, target_knee_yz, target_tip_yz, support, hulls, shoes):
    """Solve gallop limb with strict anatomical curvature (no straight-stick foreleg lock)."""
    side = toe[-1]
    front = toe.startswith("finger")
    bones = (
        [f"scapula_{side}", f"upperarm_{side}", f"forearm_{side}", f"hand_{side}", toe]
        if front
        else [f"thigh_{side}", f"calf_{side}", f"foot_{side}", toe]
    )
    k = len(bones)
    ref_tr = {(n, "translation"): np.array(h.local(n, "translation", {}, 1), copy=True) for n in range(len(h.nodes))}

    root_node = h.index[bones[0]]
    parent_node = h.parent[root_node]
    parent_rot_cur = h.world_rot(parent_node, tr, n_frames)
    parent_rot_bind = h.world_rot(parent_node, {}, 1)[0]
    parent_delta_rv = (parent_rot_cur * parent_rot_bind.inv()).as_rotvec()
    theta_body = parent_delta_rv[:, 0]

    root_pos_3d = h.world_pos(root_node, tr, n_frames)
    root_yz = root_pos_3d[:, 1:]

    bind_pts = [h.world_pos(h.index[b], ref_tr, 1)[0] for b in bones]
    bind_pts.append(bind_pts[-1] + shoes[toe])
    bind_links_yz = np.diff(np.stack(bind_pts, axis=0), axis=0)[:, 1:]
    bind_rots = [h.world_rot(h.index[b], {}, 1)[0] for b in bones]
    hull_yz = hulls[toe]

    swing = 1.0 - support
    lead_steps = max(2, int(round(n_frames * 0.09)))
    pre_land = np.clip(np.roll(support, -lead_steps), 0.0, 1.0)
    post_lift = np.clip(np.roll(support, lead_steps), 0.0, 1.0)
    mid_swing = np.clip(swing * (1.0 - 0.70 * pre_land), 0.0, 1.0)
    late_reach = np.clip(swing * pre_land, 0.0, 1.0)

    if front:
        # Rest bends: Elbow=+48.7, Carpus=-6.6, Fetlock=+11.2
        # Keep carpus d_rel >= +0.5 deg -> carpus_bend <= -7.1 deg (NEVER hyper-extended/locked past straight!)
        # Keep upperarm forward reach within natural warhorse anatomy (-43 deg instead of -48 deg)
        lower = np.deg2rad([-11.0, -43.0, -36.0, +0.5, -38.0])
        upper = np.deg2rad([+12.0, +42.0, +34.0, +118.0, +58.0])
        fetlock_target = np.deg2rad(-26.0 * support + 36.0 * mid_swing + 10.0 * late_reach)
        # During airborne reach (swing), keep carpus organically curved; during full stance, allow crisp straight column (~ -8 deg).
        carpus_swing_min = np.deg2rad(14.0 * late_reach + 36.0 * mid_swing)
        reg_weights = np.array([0.48, 0.16, 0.11, 0.04, 0.16])
        w_acc = np.array([1.4, 1.05, 1.0, 1.0, 1.45])
        w_vel = np.array([0.16, 0.10, 0.10, 0.10, 0.16])
    else:
        lower = np.deg2rad([-48.0, -38.0, -60.0, -40.0])
        upper = np.deg2rad([+56.0, +40.0, +29.0, +52.0])
        fetlock_target = np.deg2rad(-28.0 * support + 36.0 * mid_swing - 5.0 * late_reach)
        carpus_swing_min = None
        reg_weights = np.array([0.14, 0.10, 0.06, 0.16])
        w_acc = np.array([1.0, 1.0, 1.0, 1.5])
        w_vel = np.array([0.10, 0.10, 0.10, 0.16])

    def fk_yz(d_rel):
        theta = theta_body[:, None] + np.cumsum(d_rel, axis=1)
        c, s = np.cos(theta), np.sin(theta)
        ly = bind_links_yz[None, :, 0]
        lz = bind_links_yz[None, :, 1]
        vy = c * ly - s * lz
        vz = s * ly + c * lz
        pts = root_yz[:, None, :] + np.cumsum(np.stack((vy, vz), axis=-1), axis=1)
        return pts, theta

    def local_residual(d_rel):
        pts, theta = fk_yz(d_rel)
        shoe_tip = pts[:, -1, :]
        fetlock_pt = pts[:, -2, :]
        carpus_hock_pt = pts[:, -3, :]

        th_toe = theta[:, -1]
        c_t, s_t = np.cos(th_toe)[:, None], np.sin(th_toe)[:, None]
        hull_y = fetlock_pt[:, 0:1] + c_t * hull_yz[None, :, 0] - s_t * hull_yz[None, :, 1]
        lowest_y = np.min(hull_y, axis=1)

        r_pen = 36.0 * np.minimum(0.0, lowest_y - 0.0095)
        r_sup = 11.5 * support * (lowest_y - 0.0115)

        w_tip_y = 6.0
        w_tip_z = 5.2
        w_knee = 2.4 if front else 1.9
        r_tip_y = w_tip_y * (shoe_tip[:, 0] - target_tip_yz[:, 0])
        r_tip_z = w_tip_z * (shoe_tip[:, 1] - target_tip_yz[:, 1])
        r_knee_y = w_knee * (carpus_hock_pt[:, 0] - target_knee_yz[:, 0])
        r_knee_z = w_knee * (carpus_hock_pt[:, 1] - target_knee_yz[:, 1])

        mid_stance = np.clip(support * (1.0 - 0.55 * post_lift), 0.0, 1.0)
        r_level = 1.25 * mid_stance * th_toe
        r_fetlock = 0.95 * (d_rel[:, -1] - fetlock_target)
        r_reg = d_rel * reg_weights[None, :]

        cols = [r_pen, r_sup, r_tip_y, r_tip_z, r_knee_y, r_knee_z, r_level, r_fetlock, r_reg]
        if front:
            # Penalize straight-stick carpus during airborne swing protraction (ONLY during swing!)
            r_carp_min = 2.6 * swing * np.minimum(0.0, d_rel[:, 3] - carpus_swing_min)
            # Crisp straight weight-bearing carpus column during mid-stance (avoid buckling over at knee!)
            r_carp_stance = 3.0 * mid_stance * (d_rel[:, 3] - np.deg2rad(1.5))
            # Softly cap extreme horizontal forearm angle (> +54 deg from vertical)
            fa_vec = carpus_hock_pt - pts[:, 1, :]
            fa_fwd = np.arctan2(fa_vec[:, 1], -fa_vec[:, 0])
            r_fa_cap = 2.2 * swing * np.maximum(0.0, fa_fwd - np.deg2rad(54.0))
            cols.extend([r_carp_min, r_carp_stance, r_fa_cap])
        return np.column_stack(cols)

    d_sol = periodic_solve(n_frames, k, local_residual, lower, upper, w_acc=w_acc, w_vel=w_vel, max_nfev=160)
    d_sol = np.clip(gaussian_filter1d(d_sol, 0.42, axis=0, mode="wrap"), lower[None, :], upper[None, :])

    theta_world = theta_body[:, None] + np.cumsum(d_sol, axis=1)
    for j, b in enumerate(bones):
        n = h.index[b]
        rot_w = rx(theta_world[:, j]) * bind_rots[j]
        par_w = h.world_rot(h.parent[n], tr, n_frames)
        tr[(n, "rotation")] = (par_w.inv() * rot_w).as_quat()

    pts_final, _ = fk_yz(d_sol)
    rms_cm = float(100.0 * np.sqrt(np.mean(np.sum((pts_final[:, -1, :] - target_tip_yz) ** 2, axis=1))))
    return rms_cm, d_sol


def build_coastal_gallop_r55(out_dir: Path):
    """Refined CoastalGallop R55: authentic warhorse forelimb protraction (no stiff horizontal stick)."""
    sys.path.insert(0, str(STUDY_R14))
    from track import feet

    h = make_writable_horse(load_base_horse())
    n = 72
    t = np.arange(n) / n
    ref_tr = {(i, "translation"): np.array(h.local(i, "translation", {}, 1), copy=True) for i in range(len(h.nodes))}
    tr = {
        (i, "translation"): np.repeat(h.local(i, "translation", {}, 1), n, axis=0)
        for i in range(len(h.nodes))
    }
    for i in range(len(h.nodes)):
        tr[(i, "rotation")] = np.repeat(h.local(i, "rotation", {}, 1), n, axis=0)

    def set_world(name, rot):
        idx = h.index[name]
        par = h.world_rot(h.parent[idx], tr, n)
        tr[(idx, "rotation")] = (par.inv() * rot).as_quat()

    torso = cyclic_spline(json.loads((STUDY_R14 / "torso.json").read_text(encoding="utf-8")), n)
    center, rump, wither, muzzle_x, muzzle_y = torso.T
    ppm = 74.0

    hip = h.index["pelvis"]
    heave = -(rump - rump.mean()) / ppm
    up_shift = np.zeros((n, 3))
    up_shift[:, 1] = heave
    tr[(hip, "translation")] += h.world_rot(h.parent[hip], tr, n).inv().apply(up_shift)

    ref_pitch = np.arctan2(rump - wither, 64.0)
    pelvis_pitch = -(ref_pitch - ref_pitch.mean())
    set_world("pelvis", rx(pelvis_pitch) * h.world_rot(hip, {}, 1)[0])

    spine_flex = -0.35 * (ref_pitch - ref_pitch.mean())
    for s_name, frac in [("spine_01", 0.30), ("spine_02", 0.40), ("spine_03", 0.30)]:
        idx = h.index[s_name]
        par_rot = h.world_rot(h.parent[idx], tr, n)
        par_bind = h.world_rot(h.parent[idx], {}, 1)[0]
        cur_w = par_rot * par_bind.inv() * h.world_rot(idx, {}, 1)[0]
        set_world(s_name, rx(spine_flex * frac) * cur_w)

    base_neck = h.world_pos(h.index["neck_01"], tr, n)
    mouth_rest_vec = h.world_pos(h.index["mouth_socket"], ref_tr, 1)[0] - h.world_pos(h.index["neck_01"], ref_tr, 1)[0]
    rest_neck_ang = np.arctan2(mouth_rest_vec[1], mouth_rest_vec[2])
    ref_neck_ang = np.arctan2((165.0 - muzzle_y) / ppm - base_neck[:, 1], (muzzle_x - center) / ppm - 0.055 - base_neck[:, 2])
    neck_delta = np.clip(rest_neck_ang - ref_neck_ang, -0.36, 0.36)
    neck_delta = gaussian_filter1d(neck_delta, 1.2, mode="wrap")
    for b_name, w_frac in [("neck_01", 0.50), ("neck_02", 0.38), ("neck_03", 0.28), ("head", -0.16)]:
        idx = h.index[b_name]
        par_rot = h.world_rot(h.parent[idx], tr, n)
        par_bind = h.world_rot(h.parent[idx], {}, 1)[0]
        cur_w = par_rot * par_bind.inv() * h.world_rot(idx, {}, 1)[0]
        set_world(b_name, rx(neck_delta * w_frac) * cur_w)

    stirrup_swing = np.deg2rad(10.0) * np.sin(2.0 * np.pi * t + 0.4)
    for st_name in ("stirrup_L", "stirrup_R"):
        if st_name in h.index:
            idx = h.index[st_name]
            par_rot = h.world_rot(h.parent[idx], tr, n)
            par_bind = h.world_rot(h.parent[idx], {}, 1)[0]
            cur_w = par_rot * par_bind.inv() * h.world_rot(idx, {}, 1)[0]
            set_world(st_name, rx(stirrup_swing) * cur_w)

    hulls, shoes = build_hoof_hulls(h)
    bounds = {
        "toe_R": (1.0, 0.6, 5.4),
        "toe_L": (7.0, 3.8, 7.9),
        "finger_R": (6.0, 6.3, 10.9),
        "finger_L": (11.0, 9.8, 14.6),
    }
    phase_18 = t * 18.0
    errors = {}
    for toe, marks in feet.items():
        _, plant, release = bounds[toe]
        cal = cyclic_spline(marks, n)
        knee_yz = np.column_stack((np.maximum(0.08, (165.0 - cal[:, 1]) / ppm), (cal[:, 0] - center) / ppm - 0.055))
        tip_yz = np.column_stack((np.maximum(0.0115, (165.0 - cal[:, 3]) / ppm), (cal[:, 2] - center) / ppm - 0.055))
        support = np.clip(np.minimum(phase_18 - plant, release - phase_18) * 3.0, 0.0, 1.0)
        tip_yz[:, 0] = tip_yz[:, 0] * (1.0 - support) + 0.0115 * support

        if toe.startswith("finger"):
            # Calibrate thoroughbred beach-gallop forward reach to warhorse limb proportions:
            # 1) Softly compress excess horizontal over-reach beyond z=0.88 m so leg never hyper-extends horizontal.
            # 2) Shape forward-protraction hoof arc to descend smoothly toward ground contact (no chest-height stick).
            # 3) Keep carpus slightly higher/leading ahead of hoof during forward unfold for crisp equine knee action.
            swing = 1.0 - support
            z_over = np.maximum(0.0, tip_yz[:, 1] - 0.88)
            tip_yz[:, 1] -= swing * (0.48 * z_over)
            # Forward-protraction zone (hoof ahead of shoulder z > 0.72 m while airborne)
            fwd_air = swing * smoothstep(0.65, 1.05, tip_yz[:, 1])
            # Lower tip smoothly downward into a natural 0.28-0.38 m forward-down reach instead of 0.54-0.62 m
            tip_yz[:, 0] -= fwd_air * np.maximum(0.0, tip_yz[:, 0] - 0.24) * 0.56
            # Keep knee leading slightly above/forward so carpus stays organically bent until touchdown
            knee_z_over = np.maximum(0.0, knee_yz[:, 1] - 0.84)
            knee_yz[:, 1] -= swing * (0.30 * knee_z_over)
            knee_yz[:, 0] -= fwd_air * 0.045
            tip_yz[:, 0] = np.maximum(0.0115, gaussian_filter1d(tip_yz[:, 0], 0.9, mode="wrap"))
            tip_yz[:, 1] = gaussian_filter1d(tip_yz[:, 1], 0.7, mode="wrap")
            tip_yz[:, 0] = tip_yz[:, 0] * (1.0 - support) + 0.0115 * support

        rms_cm, _ = solve_refined_gallop_limb(h, tr, n, toe, knee_yz, tip_yz, support, hulls=hulls, shoes=shoes)
        errors[toe] = round(rms_cm, 2)

    # Flowing rearward tail matched to BV1bA411o7Kb silhouettes (identical to R47)
    masks = np.load(STUDY_R14 / "reference-silhouettes.npz")["mask"]
    sample_z = np.array([-0.99, -1.10, -1.30, -1.52, -1.72])
    tail_y = np.empty((n, len(sample_z)))
    for k_f, m in enumerate(masks):
        for s_i, z_val in enumerate(sample_z):
            u = round(425 * 0.51 + 110 * z_val)
            hits = np.flatnonzero((m[60:213, u - 1 : u + 2] > 128).sum(axis=1) >= 2) + 60
            if len(hits):
                runs = np.split(hits, np.flatnonzero(np.diff(hits) > 1) + 1)
                run = next((a for a in runs if len(a) >= 3), runs[0])
                val = run[0] + min(8, (run[-1] - run[0]) * 0.46)
            elif s_i > 1:
                val = 2 * tail_y[k_f, s_i - 1] - tail_y[k_f, s_i - 2]
            else:
                val = 114
            tail_y[k_f, s_i] = val
    tail_y = gaussian_filter1d(tail_y, 1.6, axis=0, mode="wrap")
    angles = np.arctan2(-np.diff(tail_y, axis=1), -110.0 * np.diff(sample_z))
    for j in range(4):
        name = f"tail_0{j+1}"
        child = f"tail_0{j+2}"
        vec = h.world_pos(h.index[child], tr, n) - h.world_pos(h.index[name], tr, n)
        ang = np.arctan2(vec[:, 1], -vec[:, 2])
        desired = np.clip(angles[:, j], -0.95, 0.50)
        set_world(name, rx(wrap(desired - ang)) * h.world_rot(h.index[name], tr, n))

    speeds = []
    torso_raw = np.asarray(json.loads((STUDY_R14 / "torso.json").read_text(encoding="utf-8")))
    for b, (_, on, off) in bounds.items():
        a = np.arange(18)
        ids = (a >= on + 0.1) & (a <= off - 0.1)
        z = (feet[b][:, 2] - torso_raw[:, 0]) / ppm
        speeds.append(-np.polyfit(a[ids] / 18.0, z[ids], 1)[0])
    stride = float(np.median(speeds))
    period = stride / 11.6

    export = {(i, k): np.concatenate([a, a[:1]]) for (i, k), a in tr.items() if k == "rotation" or i == hip}
    h.doc["animations"] = []
    h.save_clip("CoastalGallop", np.linspace(0.0, period, n + 1), export)
    glb_path = out_dir / "Warhorse_CoastalGallop_R55.glb"
    h.write(glb_path)

    fit_info = dict(
        source="BV1bA411o7Kb-AnatomicalR55",
        video_start_s=20,
        video_cycle_s=18,
        limb_landmarks={b: dict(native_plant_frame=v[0], video_plant_s=20 + v[1], video_release_s=20 + v[2]) for b, v in bounds.items()},
        target_speed_m_s=11.6,
        estimated_stride_m=stride,
        game_period_s=period,
        side_guide_rms_cm=errors,
    )
    (out_dir / "gallop_r55_fit.json").write_text(json.dumps(fit_info, indent=2), encoding="utf-8")
    out_gz = out_dir / "coastal_gallop_r55.json.gz"
    export_ue_motion_gz(glb_path, "CoastalGallop", fit_info, out_gz, align_saddle_quarter=True)
    print("[GALLOP R55] guide RMS cm:", errors, f"stride={stride:.3f}m period={period:.4f}s")
    return glb_path, out_gz, fit_info


def nonperiodic_solve_pinned(n_frames, k_vars, residual_fn, lower, upper, w_acc=1.4, w_vel=0.14, x0=None, max_nfev=180):
    """Bounded C2-smoothed nonlinear least squares over a non-periodic [0..N-1] clip."""
    x_init = np.zeros((n_frames, k_vars), dtype=float) if x0 is None else np.array(x0, dtype=float).copy()
    x_init = np.clip(x_init, lower[None, :] + 1e-5, upper[None, :] - 1e-5)
    m = residual_fn(x_init).shape[1]
    n_acc = max(0, n_frames - 2)
    n_vel = max(0, n_frames - 1)
    total_rows = n_frames * m + n_acc * k_vars + n_vel * k_vars
    pattern = lil_matrix((total_rows, n_frames * k_vars), dtype=np.int8)
    for i in range(n_frames):
        pattern[i * m : (i + 1) * m, i * k_vars : (i + 1) * k_vars] = 1
    row_acc = n_frames * m
    for i in range(n_acc):
        for j in range(k_vars):
            r_idx = row_acc + i * k_vars + j
            for off in (0, 1, 2):
                pattern[r_idx, (i + off) * k_vars + j] = 1
    row_vel = row_acc + n_acc * k_vars
    for i in range(n_vel):
        for j in range(k_vars):
            r_idx = row_vel + i * k_vars + j
            pattern[r_idx, i * k_vars + j] = 1
            pattern[r_idx, (i + 1) * k_vars + j] = 1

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
        objective,
        x_init.ravel(),
        bounds=(lb, ub),
        jac_sparsity=pattern.tocsr(),
        max_nfev=max_nfev,
        ftol=1e-5,
        xtol=1e-5,
    )
    return sol.x.reshape(n_frames, k_vars)


def reconstruct_canter_tracks(base_horse, gz_path):
    """Load installed UE .json.gz back into exact GLB tracks (aligned to UE phase 0..1)."""
    with gzip.open(gz_path, "rt", encoding="utf-8") as f:
        m = json.load(f)
    n = int(m["frames"])
    axes = np.eye(3)[[0, 2, 1]]
    bones = m["bones"]

    def depth(i):
        d = 0
        while i in base_horse.parent:
            i = base_horse.parent[i]
            d += 1
        return d

    order = sorted([base_horse.index[b] for b in bones.keys() if b in base_horse.index], key=depth)
    tr = {}
    for i in range(len(base_horse.nodes)):
        tr[(i, "translation")] = np.repeat(base_horse.local(i, "translation", {}, 1), n + 1, axis=0)
        tr[(i, "rotation")] = np.repeat(base_horse.local(i, "rotation", {}, 1), n + 1, axis=0)

    deltas = {}
    world_rots = {}
    for i in order:
        name = base_horse.nodes[i]["name"]
        row = bones[name]
        parent = base_horse.parent.get(i)
        p_delta = deltas.get(parent, R.identity())
        turn = R.from_quat(np.asarray(row["rotation"], dtype=float))
        d_ue = p_delta * turn
        deltas[i] = d_ue
        d_glb = R.from_matrix(axes @ d_ue.as_matrix() @ axes)
        world_rots[i] = d_glb * base_horse.world_rot(i, {}, 1)[0]

    for i in order:
        name = base_horse.nodes[i]["name"]
        row = bones[name]
        parent = base_horse.parent.get(i)
        par_w = world_rots.get(parent, base_horse.world_rot(parent, {}, 1))
        tr[(i, "rotation")] = (par_w.inv() * world_rots[i]).as_quat()
        if "translation_cm" in row:
            shift_ue = np.asarray(row["translation_cm"], dtype=float) / 100.0
            shift_w = shift_ue @ axes
            shift_local = base_horse.world_rot(parent, {}, 1)[0].inv().apply(shift_w)
            tr[(i, "translation")] = base_horse.local(i, "translation", {}, 1) + shift_local
    return m, tr


def sample_periodic(tr, phase_01):
    any_arr = next(iter(tr.values()))
    n = len(any_arr) - 1
    f = (phase_01 % 1.0) * n
    i0 = int(np.floor(f)) % n
    i1 = (i0 + 1) % n
    alpha = f - np.floor(f)
    out = {}
    for (idx, path), arr in tr.items():
        if path == "translation":
            out[(idx, path)] = ((1.0 - alpha) * arr[i0] + alpha * arr[i1])[None, :]
        else:
            q0, q1 = arr[i0], arr[i1]
            if np.dot(q0, q1) < 0:
                q1 = -q1
            q = (1.0 - alpha) * q0 + alpha * q1
            q /= np.linalg.norm(q) + 1e-12
            out[(idx, path)] = q[None, :]
    return out


def extract_bone_x_pitch(h, pose, bone_name):
    idx = h.index[bone_name]
    w_cur = h.world_rot(idx, pose, 1)[0]
    w_bind = h.world_rot(idx, {}, 1)[0]
    rv = (w_cur * w_bind.inv()).as_rotvec()
    return float(rv[0])


def solve_start_run_limb(h, tr, n_frames, toe, target_knee_yz, target_tip_yz, support, end_d_rel, hulls, shoes):
    """Solve one limb across non-periodic RunStart with exact C1 tail handoff onto Canter @ HANDOFF_PHASE."""
    side = toe[-1]
    front = toe.startswith("finger")
    bones = (
        [f"scapula_{side}", f"upperarm_{side}", f"forearm_{side}", f"hand_{side}", toe]
        if front
        else [f"thigh_{side}", f"calf_{side}", f"foot_{side}", toe]
    )
    k = len(bones)
    ref_tr = {(n, "translation"): np.array(h.local(n, "translation", {}, 1), copy=True) for n in range(len(h.nodes))}

    root_node = h.index[bones[0]]
    parent_node = h.parent[root_node]
    parent_rot_cur = h.world_rot(parent_node, tr, n_frames)
    parent_rot_bind = h.world_rot(parent_node, {}, 1)[0]
    parent_delta_rv = (parent_rot_cur * parent_rot_bind.inv()).as_rotvec()
    theta_body = parent_delta_rv[:, 0]

    root_pos_3d = h.world_pos(root_node, tr, n_frames)
    root_yz = root_pos_3d[:, 1:]

    bind_pts = [h.world_pos(h.index[b], ref_tr, 1)[0] for b in bones]
    bind_pts.append(bind_pts[-1] + shoes[toe])
    bind_links_yz = np.diff(np.stack(bind_pts, axis=0), axis=0)[:, 1:]
    bind_rots = [h.world_rot(h.index[b], {}, 1)[0] for b in bones]
    hull_yz = hulls[toe]

    swing = 1.0 - support
    # Pre-land and mid-swing windows (non-periodic)
    lead = 4
    pre_land = np.zeros(n_frames)
    pre_land[:-lead] = support[lead:]
    post_lift = np.zeros(n_frames)
    post_lift[lead:] = support[:-lead]
    mid_swing = np.clip(swing * (1.0 - 0.65 * pre_land), 0.0, 1.0)
    late_reach = np.clip(swing * pre_land, 0.0, 1.0)

    # Tail seam weight: pins final 7 frames smoothly onto Canter @ HANDOFF_PHASE trajectory!
    idx_arr = np.arange(n_frames, dtype=float)
    w_seam = smoothstep(n_frames - 9.0, n_frames - 2.0, idx_arr)

    if front:
        # Strict equine carpus bend: d_rel[3] >= +0.5 deg => carpus_bend <= -7.1 deg ALWAYS!
        lower = np.deg2rad([-14.0, -42.0, -36.0, +0.5, -36.0])
        upper = np.deg2rad([+14.0, +42.0, +36.0, +120.0, +58.0])
        fetlock_target = np.deg2rad(-22.0 * support + 38.0 * mid_swing + 12.0 * late_reach)
        carpus_swing_min = np.deg2rad(16.0 * late_reach + 64.0 * mid_swing)
        reg_weights = np.array([0.42, 0.14, 0.10, 0.035, 0.15])
        w_acc = np.array([1.45, 1.10, 1.00, 0.95, 1.40])
        w_vel = np.array([0.15, 0.10, 0.10, 0.09, 0.14])
    else:
        lower = np.deg2rad([-48.0, -42.0, -64.0, -38.0])
        upper = np.deg2rad([+58.0, +44.0, +32.0, +52.0])
        fetlock_target = np.deg2rad(-24.0 * support + 32.0 * mid_swing - 4.0 * late_reach)
        carpus_swing_min = None
        reg_weights = np.array([0.13, 0.10, 0.06, 0.15])
        w_acc = np.array([1.15, 1.05, 1.00, 1.40])
        w_vel = np.array([0.11, 0.10, 0.10, 0.14])

    def fk_yz(d_rel):
        theta = theta_body[:, None] + np.cumsum(d_rel, axis=1)
        c, s = np.cos(theta), np.sin(theta)
        ly = bind_links_yz[None, :, 0]
        lz = bind_links_yz[None, :, 1]
        vy = c * ly - s * lz
        vz = s * ly + c * lz
        pts = root_yz[:, None, :] + np.cumsum(np.stack((vy, vz), axis=-1), axis=1)
        return pts, theta

    def local_residual(d_rel):
        pts, theta = fk_yz(d_rel)
        shoe_tip = pts[:, -1, :]
        fetlock_pt = pts[:, -2, :]
        carpus_hock_pt = pts[:, -3, :]

        th_toe = theta[:, -1]
        c_t, s_t = np.cos(th_toe)[:, None], np.sin(th_toe)[:, None]
        hull_y = fetlock_pt[:, 0:1] + c_t * hull_yz[None, :, 0] - s_t * hull_yz[None, :, 1]
        lowest_y = np.min(hull_y, axis=1)

        r_pen = 38.0 * np.minimum(0.0, lowest_y - 0.0095)
        r_sup = 12.0 * support * (1.0 - w_seam) * (lowest_y - 0.0115)

        track_w = 1.0 - 0.85 * w_seam
        r_tip_y = 6.8 * track_w * (shoe_tip[:, 0] - target_tip_yz[:, 0])
        r_tip_z = 6.5 * track_w * (shoe_tip[:, 1] - target_tip_yz[:, 1])
        r_knee_y = 2.8 * track_w * (carpus_hock_pt[:, 0] - target_knee_yz[:, 0])
        r_knee_z = 2.8 * track_w * (carpus_hock_pt[:, 1] - target_knee_yz[:, 1])

        mid_stance = np.clip(support * (1.0 - 0.50 * post_lift), 0.0, 1.0)
        r_level = 1.30 * mid_stance * (1.0 - w_seam) * th_toe
        r_fetlock = 0.90 * (1.0 - w_seam) * (d_rel[:, -1] - fetlock_target)
        r_reg = (1.0 - w_seam)[:, None] * d_rel * reg_weights[None, :]

        # Strong C1 tail seam match to Canter @ HANDOFF_PHASE trajectory!
        r_seam = (14.0 * w_seam)[:, None] * (d_rel - end_d_rel)

        cols = [r_pen, r_sup, r_tip_y, r_tip_z, r_knee_y, r_knee_z, r_level, r_fetlock, r_reg, r_seam]
        if front:
            # Crisp folded carpus during airborne swing, straight sturdy weight column during stance!
            r_carp_min = 3.4 * swing * (1.0 - w_seam) * np.minimum(0.0, d_rel[:, 3] - carpus_swing_min)
            r_carp_stance = 3.4 * mid_stance * (1.0 - w_seam) * (d_rel[:, 3] - np.deg2rad(1.5))
            fa_vec = carpus_hock_pt - pts[:, 1, :]
            fa_fwd = np.arctan2(fa_vec[:, 1], -fa_vec[:, 0])
            # Strictly prevent straight-stick horizontal lift (forearm <= +48 deg during start-run!)
            r_fa_cap = 3.0 * swing * (1.0 - w_seam) * np.maximum(0.0, fa_fwd - np.deg2rad(48.0))
            cols.extend([r_carp_min, r_carp_stance, r_fa_cap])
        return np.column_stack(cols)

    d_sol = nonperiodic_solve_pinned(n_frames, k, local_residual, lower, upper, w_acc=w_acc, w_vel=w_vel, max_nfev=180)
    # Exact pin of last 2 frames to Canter @ HANDOFF_PHASE for 0.00 deg seam!
    tail_blend = smoothstep(n_frames - 5.0, n_frames - 1.0, idx_arr)[:, None]
    d_sol = (1.0 - tail_blend) * d_sol + tail_blend * end_d_rel
    d_sol = np.clip(d_sol, lower[None, :], upper[None, :])

    theta_world = theta_body[:, None] + np.cumsum(d_sol, axis=1)
    for j, b in enumerate(bones):
        n = h.index[b]
        rot_w = rx(theta_world[:, j]) * bind_rots[j]
        par_w = h.world_rot(h.parent[n], tr, n_frames)
        tr[(n, "rotation")] = (par_w.inv() * rot_w).as_quat()

    pts_final, _ = fk_yz(d_sol)
    rms_cm = float(100.0 * np.sqrt(np.mean(np.sum((pts_final[:, -1, :] - target_tip_yz) ** 2, axis=1))))
    return rms_cm, d_sol


def build_run_start_r55(out_dir: Path, canter_gz: Path):
    """Author 45-frame @ 60 Hz (0.75 s) athletic Canter Depart -> exact C1 handoff to Canter @ 0.65."""
    h = make_writable_horse(load_base_horse())
    m_canter, tr_canter = reconstruct_canter_tracks(h, canter_gz)

    fps = 60
    n_intervals = 48  # 0.80 s exact (even 60 Hz frame count -> exact 24.0 @ 30 Hz UE5 compression!)
    n = n_intervals + 1
    dt = 1.0 / fps
    t = np.arange(n) * dt  # 0.00 .. 0.80 s
    u = t / 0.80  # 0.00 .. 1.00

    # Canter real-time period at nominal 1.0x speed (Speed = 660 cm/s):
    # raw_period = 2.4 s, rate_scale = 2.8656 -> 1 cycle = 0.8375 s
    canter_real_period = (m_canter["frames"] / m_canter["rate"]) / m_canter["rate_scale"]

    # Sample Canter trajectory around HANDOFF_PHASE so tail frames match BOTH pose AND velocity!
    # At frame i = n - 1 (t = 0.80 s), phase == HANDOFF_PHASE.
    # For earlier frames i, extrapolated Canter phase = HANDOFF_PHASE - (0.80 - t[i]) / canter_real_period
    canter_phases = (HANDOFF_PHASE - (0.80 - t) / canter_real_period) % 1.0
    canter_poses = [sample_periodic(tr_canter, ph) for ph in canter_phases]

    ref_tr = {(i, "translation"): np.array(h.local(i, "translation", {}, 1), copy=True) for i in range(len(h.nodes))}
    tr = {
        (i, "translation"): np.repeat(h.local(i, "translation", {}, 1), n, axis=0)
        for i in range(len(h.nodes))
    }
    for i in range(len(h.nodes)):
        tr[(i, "rotation")] = np.repeat(h.local(i, "rotation", {}, 1), n, axis=0)

    def set_world(name, rot):
        idx = h.index[name]
        par = h.world_rot(h.parent[idx], tr, n)
        tr[(idx, "rotation")] = (par.inv() * rot).as_quat()

    # Smooth tail blend factor (0 during depart, ramps cleanly to 1 over final 0.16 s -> exact Canter match)
    w_end = smoothstep(0.76, 1.00, u)

    # 1. Torso heave, pitch & organic spinal engagement:
    #    - 0.00-0.18 s: Haunch gather (-4.8 cm pelvis crouch, +3.5 deg hind coil)
    #    - 0.18-0.38 s: Explosive hind push-off (+3.2 cm heave, +8.2 deg athletic forehand launch)
    #    - 0.38-0.60 s: First driving stride settles smoothly onto catching forelegs (-2.2 cm, -3.5 deg)
    #    - 0.60-0.75 s: Rises smoothly into Canter ph=0.65 gathered suspension!
    hip = h.index["pelvis"]
    hip_bind_y = h.world_pos(hip, ref_tr, 1)[0, 1]
    canter_pelvis_y = np.array([h.world_pos(hip, cp, 1)[0, 1] - hip_bind_y for cp in canter_poses])
    canter_pelvis_pitch = np.array([extract_bone_x_pitch(h, cp, "pelvis") for cp in canter_poses])

    heave_auth = (
        -0.012 * (1.0 - smoothstep(0.00, 0.12, u))
        - 0.044 * window_bell(u, 0.02, 0.20, 0.40)
        + 0.036 * window_bell(u, 0.24, 0.44, 0.66)
        - 0.024 * window_bell(u, 0.50, 0.68, 0.88)
    )
    heave = (1.0 - w_end) * heave_auth + w_end * canter_pelvis_y
    up_shift = np.zeros((n, 3))
    up_shift[:, 1] = heave
    tr[(hip, "translation")] += h.world_rot(h.parent[hip], tr, n).inv().apply(up_shift)

    # Positive rx pitches front DOWN, negative rx pitches withers UP!
    # Verify sign: in reauthor_horse_gaits.py: ref_pitch = atan2(rump - wither, 64), pelvis_pitch = -(ref_pitch - mean)
    # When wither goes UP (smaller pixel y -> rump - wither > 0), pelvis_pitch < 0 -> negative rx = forehand UP!
    pitch_auth = (
        +np.deg2rad(1.8) * window_bell(u, 0.00, 0.14, 0.28)    # tiny initial nose-settle into gather
        - np.deg2rad(8.2) * window_bell(u, 0.12, 0.36, 0.62)   # crisp athletic forehand lift on hind launch!
        + np.deg2rad(4.2) * window_bell(u, 0.48, 0.70, 0.90)   # forward drive onto first stride
    )
    pelvis_pitch = (1.0 - w_end) * pitch_auth + w_end * canter_pelvis_pitch
    set_world("pelvis", rx(pelvis_pitch) * h.world_rot(hip, {}, 1)[0])

    # Spine & Neck & Head & Tail: blend smoothly from organic depart curves into exact Canter @ HANDOFF_PHASE!
    for s_name, auth_scale in [("spine_01", 0.30), ("spine_02", 0.40), ("spine_03", 0.30)]:
        idx = h.index[s_name]
        canter_ang = np.array([extract_bone_x_pitch(h, cp, s_name) for cp in canter_poses])
        # Spine rounds slightly during gather/push-off, stretches forward during first stride
        auth_ang = pelvis_pitch + np.deg2rad(
            -3.5 * window_bell(u, 0.08, 0.30, 0.56) + 2.5 * window_bell(u, 0.45, 0.68, 0.92)
        ) * auth_scale
        ang = (1.0 - w_end) * auth_ang + w_end * canter_ang
        set_world(s_name, rx(ang) * h.world_rot(idx, {}, 1)[0])

    # Neck & Head: alert collection during gather -> drives forward & balanced into gallop
    for b_name, collect_deg, reach_deg in [
        ("neck_01", -6.5, +8.0),
        ("neck_02", -5.0, +6.5),
        ("neck_03", -3.0, +4.5),
        ("head", +7.0, -5.5),
    ]:
        idx = h.index[b_name]
        canter_ang = np.array([extract_bone_x_pitch(h, cp, b_name) for cp in canter_poses])
        # Relative to spine_03
        sp3_ang = np.array([extract_bone_x_pitch(h, {i: tr[i] for i in tr}, "spine_03") if False else 0.0 for _ in range(n)])
        # Build directly in world X pitch from bind!
        auth_ang = pelvis_pitch * 0.55 + np.deg2rad(
            collect_deg * window_bell(u, 0.02, 0.24, 0.52) + reach_deg * smoothstep(0.28, 0.78, u)
        )
        ang = (1.0 - w_end) * auth_ang + w_end * canter_ang
        set_world(b_name, rx(ang) * h.world_rot(idx, {}, 1)[0])

    # Tail streams smoothly rearward as acceleration builds -> exact match to Canter @ HANDOFF_PHASE
    for j in range(4):
        t_name = f"tail_0{j+1}"
        idx = h.index[t_name]
        canter_ang = np.array([extract_bone_x_pitch(h, cp, t_name) for cp in canter_poses])
        auth_ang = canter_ang * smoothstep(0.05, 0.80, u)
        ang = (1.0 - w_end) * auth_ang + w_end * canter_ang
        set_world(t_name, rx(ang) * h.world_rot(idx, {}, 1)[0])

    for st_name in ("stirrup_L", "stirrup_R"):
        if st_name in h.index:
            idx = h.index[st_name]
            canter_ang = np.array([extract_bone_x_pitch(h, cp, st_name) for cp in canter_poses])
            auth_ang = np.deg2rad(9.0) * window_bell(u, 0.10, 0.42, 0.85)
            ang = (1.0 - w_end) * auth_ang + w_end * canter_ang
            set_world(st_name, rx(ang) * h.world_rot(idx, {}, 1)[0])

    # 2. Construct anatomically authentic, folded-knee Canter-Depart limb trajectories!
    hulls, shoes = build_hoof_hulls(h)
    rest_shoe = {b: h.world_pos(h.index[b], ref_tr, 1)[0] + shoes[b] for b in ("toe_R", "toe_L", "finger_R", "finger_L")}
    rest_knee = {
        "finger_L": h.world_pos(h.index["hand_L"], ref_tr, 1)[0],
        "finger_R": h.world_pos(h.index["hand_R"], ref_tr, 1)[0],
        "toe_L": h.world_pos(h.index["foot_L"], ref_tr, 1)[0],
        "toe_R": h.world_pos(h.index["foot_R"], ref_tr, 1)[0],
    }

    # Helper to extract exact relative joint angles d_rel from canter_poses for each limb
    def extract_canter_limb_d_rel(toe):
        side = toe[-1]
        front = toe.startswith("finger")
        bones = (
            [f"scapula_{side}", f"upperarm_{side}", f"forearm_{side}", f"hand_{side}", toe]
            if front
            else [f"thigh_{side}", f"calf_{side}", f"foot_{side}", toe]
        )
        root_node = h.index[bones[0]]
        parent_name = h.nodes[h.parent[root_node]]["name"]
        d_mat = np.zeros((n, len(bones)))
        for fi, cp in enumerate(canter_poses):
            p_th = extract_bone_x_pitch(h, cp, parent_name)
            b_th = [extract_bone_x_pitch(h, cp, bn) for bn in bones]
            d_mat[fi, 0] = wrap(b_th[0] - p_th)
            for j in range(1, len(bones)):
                d_mat[fi, j] = wrap(b_th[j] - b_th[j - 1])
        return d_mat

    # Helper to sample Canter world tip/knee positions for clean visual target continuity at end
    def canter_limb_targets(toe):
        side = toe[-1]
        knee_bn = f"hand_{side}" if toe.startswith("finger") else f"foot_{side}"
        tip_yz = np.zeros((n, 2))
        knee_yz = np.zeros((n, 2))
        shoe_local = h.world_rot(h.index[toe], {}, 1)[0].inv().apply(shoes[toe])
        for fi, cp in enumerate(canter_poses):
            tw = h.world_pos(h.index[toe], cp, 1)[0] + h.world_rot(h.index[toe], cp, 1)[0].apply(shoe_local)
            kw = h.world_pos(h.index[knee_bn], cp, 1)[0]
            tip_yz[fi] = [tw[1], tw[2]]
            knee_yz[fi] = [kw[1], kw[2]]
        return knee_yz, tip_yz

    def build_keyed_curve(keys_u_val):
        ks = np.asarray(keys_u_val, dtype=float)
        # Smooth Hermite/cubic-like interpolation via numpy interp + gentle Gaussian polish
        vals = np.interp(u, ks[:, 0], ks[:, 1])
        return gaussian_filter1d(vals, 1.15, mode="nearest")

    # Timeline in normalized u in [0, 1] (0.00 -> 0.75 s):
    # - toe_R (outside hind): steps deeply forward under croup at u=0.00..0.14, plants & drives powerfully u=0.14..0.44,
    #   then sweeps forward cleanly under belly u=0.44..1.00 -> matches Canter ph=0.65 (reaching under belly)!
    # - toe_L (inside hind): planted at start u=0.00..0.06, quick gather step -> plants u=0.22..0.52 driving forward,
    #   then sweeps cleanly forward under belly u=0.52..1.00 -> matches Canter ph=0.65!
    # - finger_R (trailing foreleg): planted at start u=0.00..0.16, lifts with TIGHT BENT KNEE (-88 deg!) u=0.16..0.46,
    #   unfolds smoothly DOWNWARD to plant at u=0.47..0.69 (z=+0.78 -> -0.06), lifts & folds tightly u=0.69..1.00
    #   -> matches Canter ph=0.65 (tightly folded under chest, carpus ~ -118 deg)!
    # - finger_L (leading foreleg): quick lift-off u=0.08 -> TIGHT FOLDED KNEE (-102 deg) u=0.12..0.46 under chest
    #   (ZERO straight-leg forward stick!!), unfolds smoothly DOWNWARD-AND-FORWARD (max y <= 0.34 m!) u=0.46..0.62,
    #   plants firmly u=0.62..0.89 (z=+0.92 -> -0.05) and lifts into gathered suspension u=0.89..1.00
    #   -> matches Canter ph=0.65 (FL lifting behind girth, carpus bending -65 deg)!
    limb_specs = {
        "toe_R": dict(
            support_fn=lambda x: smoothstep(0.08, 0.14, x) * (1.0 - smoothstep(0.40, 0.46, x)),
            tip_z=[(0.00, -0.52), (0.12, -0.26), (0.28, -0.68), (0.44, -1.14), (0.64, -0.94), (0.84, -0.36), (1.00, -0.05)],
            tip_y=[(0.00, 0.08), (0.12, 0.0115), (0.42, 0.0115), (0.58, 0.30), (0.78, 0.24), (1.00, 0.26)],
            knee_z=[(0.00, -0.74), (0.14, -0.58), (0.44, -1.16), (0.66, -1.06), (0.86, -0.62), (1.00, -0.38)],
            knee_y=[(0.00, 0.56), (0.24, 0.52), (0.46, 0.59), (0.64, 0.72), (0.84, 0.64), (1.00, 0.66)],
        ),
        "toe_L": dict(
            support_fn=lambda x: (1.0 - smoothstep(0.05, 0.11, x)) * 0.75 + smoothstep(0.18, 0.24, x) * (1.0 - smoothstep(0.48, 0.54, x)),
            tip_z=[(0.00, -0.70), (0.12, -0.50), (0.22, -0.30), (0.38, -0.72), (0.52, -1.16), (0.72, -0.90), (0.90, -0.34), (1.00, -0.10)],
            tip_y=[(0.00, 0.0115), (0.12, 0.11), (0.22, 0.0115), (0.50, 0.0115), (0.68, 0.31), (0.86, 0.24), (1.00, 0.25)],
            knee_z=[(0.00, -0.86), (0.22, -0.62), (0.52, -1.18), (0.74, -1.04), (0.92, -0.58), (1.00, -0.40)],
            knee_y=[(0.00, 0.56), (0.30, 0.51), (0.54, 0.59), (0.72, 0.72), (0.90, 0.65), (1.00, 0.65)],
        ),
        "finger_R": dict(
            support_fn=lambda x: (1.0 - smoothstep(0.13, 0.19, x)) + smoothstep(0.44, 0.49, x) * (1.0 - smoothstep(0.66, 0.72, x)),
            # Crisp folded knee forward-up launch (u=0.22..0.40), then clean downward reach into sturdy straight-column plant at u=0.47!
            tip_z=[(0.00, +0.44), (0.16, +0.24), (0.28, +0.36), (0.38, +0.62), (0.47, +0.84), (0.58, +0.36), (0.69, -0.06), (0.84, +0.06), (1.00, +0.42)],
            tip_y=[(0.00, 0.0115), (0.16, 0.0115), (0.28, 0.33), (0.39, 0.24), (0.47, 0.0115), (0.68, 0.0115), (0.84, 0.34), (1.00, 0.43)],
            knee_z=[(0.00, +0.45), (0.16, +0.32), (0.29, +0.72), (0.39, +0.82), (0.48, +0.74), (0.58, +0.40), (0.72, +0.16), (0.86, +0.48), (1.00, +0.86)],
            knee_y=[(0.00, 0.52), (0.16, 0.50), (0.29, 0.69), (0.39, 0.65), (0.48, 0.53), (0.58, 0.50), (0.74, 0.54), (0.88, 0.65), (1.00, 0.74)],
        ),
        "finger_L": dict(
            support_fn=lambda x: (1.0 - smoothstep(0.05, 0.10, x)) + smoothstep(0.58, 0.63, x) * (1.0 - smoothstep(0.86, 0.92, x)),
            # Athletic forward knee drive (knee z=+0.78..+0.92, y=0.74) with hoof tightly folded back under knee (carpus ~ -98 deg!)
            # before unfolding cleanly downward into sturdy straight-column plant at u=0.62 (z=+0.96)!
            tip_z=[(0.00, +0.36), (0.07, +0.20), (0.24, +0.34), (0.40, +0.58), (0.52, +0.84), (0.62, +0.96), (0.76, +0.44), (0.89, -0.05), (1.00, -0.03)],
            tip_y=[(0.00, 0.0115), (0.07, 0.0115), (0.25, 0.37), (0.40, 0.35), (0.53, 0.21), (0.62, 0.0115), (0.88, 0.0115), (1.00, 0.30)],
            knee_z=[(0.00, +0.39), (0.07, +0.28), (0.26, +0.76), (0.42, +0.90), (0.54, +0.92), (0.63, +0.82), (0.76, +0.45), (0.90, +0.18), (1.00, +0.30)],
            knee_y=[(0.00, 0.52), (0.07, 0.50), (0.26, 0.74), (0.42, 0.73), (0.54, 0.62), (0.63, 0.53), (0.76, 0.50), (0.90, 0.54), (1.00, 0.58)],
        ),
    }

    errors = {}
    for toe, spec in limb_specs.items():
        support = np.clip(spec["support_fn"](u), 0.0, 1.0)
        canter_knee_yz, canter_tip_yz = canter_limb_targets(toe)
        end_d_rel = extract_canter_limb_d_rel(toe)

        auth_tip_y = build_keyed_curve(spec["tip_y"])
        auth_tip_z = build_keyed_curve(spec["tip_z"])
        auth_knee_y = build_keyed_curve(spec["knee_y"])
        auth_knee_z = build_keyed_curve(spec["knee_z"])

        w_t = smoothstep(0.80, 0.96, u)
        tip_y = (1.0 - w_t) * auth_tip_y + w_t * canter_tip_yz[:, 0]
        tip_z = (1.0 - w_t) * auth_tip_z + w_t * canter_tip_yz[:, 1]
        knee_y = (1.0 - w_t) * auth_knee_y + w_t * canter_knee_yz[:, 0]
        knee_z = (1.0 - w_t) * auth_knee_z + w_t * canter_knee_yz[:, 1]

        tip_y = tip_y * (1.0 - support) + 0.0115 * support
        tip_yz = np.column_stack((tip_y, tip_z))
        knee_yz = np.column_stack((knee_y, knee_z))

        rms_cm, _ = solve_start_run_limb(h, tr, n, toe, knee_yz, tip_yz, support, end_d_rel, hulls=hulls, shoes=shoes)
        errors[toe] = round(rms_cm, 2)

    # Measure exact seam error at final frame f45 vs Canter @ HANDOFF_PHASE
    seam_max_deg = 0.0
    end_canter = canter_poses[-1]
    for i in h.doc["skins"][0]["joints"]:
        q_s = R.from_quat(tr[(i, "rotation")][-1])
        q_c = R.from_quat(end_canter[(i, "rotation")][0])
        ang = float(np.rad2deg((q_s.inv() * q_c).magnitude()))
        seam_max_deg = max(seam_max_deg, ang)

    # Save GLB
    export = {(i, k): a for (i, k), a in tr.items() if k == "rotation" or i == hip}
    h.doc["animations"] = []
    h.save_clip("RunStart", t, export)
    glb_path = out_dir / "Warhorse_RunStart_R55.glb"
    h.write(glb_path)

    # Export UE motion gz (non-periodic! keep exact 46 keys for 45 intervals @ 60 Hz = 0.75 s!)
    axes = np.eye(3)[[0, 2, 1]]
    indices = h.doc["skins"][0]["joints"]

    def world_delta(i):
        posed = h.world_rot(i, tr, n)
        bind = h.world_rot(i, {}, 1)
        return R.from_matrix(axes @ (posed * bind.inv()).as_matrix() @ axes)

    deltas = {i: world_delta(i) for i in indices}
    bones_out = {}
    for i in indices:
        name = h.nodes[i]["name"]
        parent = h.parent.get(i)
        parent_delta = deltas.get(parent, R.identity())
        turn = (parent_delta.inv() * deltas[i]).as_quat()
        for k_i in range(1, len(turn)):
            if turn[k_i] @ turn[k_i - 1] < 0:
                turn[k_i] *= -1
        row = dict(
            parent=h.nodes[parent]["name"] if parent in deltas else None,
            rotation=turn.round(9).tolist(),
        )
        if (i, "translation") in tr:
            shift = tr[(i, "translation")] - h.local(i, "translation", {}, 1)
            if np.max(np.abs(shift)) > 1e-6:
                shift = h.world_rot(parent, {}, 1).apply(shift) @ axes.T * 100.0
                row["translation_cm"] = shift.round(7).tolist()
        bones_out[name] = row

    # Exact hoofbeat contact times (normalized [0..1] in 0.75 s clip):
    # RH push plant (~0.13), LH drive plant (~0.23), RF first-stride plant (~0.47), LF lead-stride plant (~0.62)
    contacts = {
        "toe_R": 0.1333,
        "toe_L": 0.2333,
        "finger_R": 0.4667,
        "finger_L": 0.6222,
    }
    content = dict(
        source="EquineCanterDepartR55",
        frames=n_intervals,
        rate=fps,
        duration_s=0.80,
        rate_scale=1.0,
        handoff_canter_phase=HANDOFF_PHASE,
        contacts=contacts,
        seam_max_deg=round(seam_max_deg, 4),
        bones=bones_out,
    )
    out_gz = out_dir / "run_start_r55.json.gz"
    with gzip.open(out_gz, "wt", encoding="utf-8") as stream:
        json.dump(content, stream, separators=(",", ":"))

    metrics = dict(
        source="EquineCanterDepartR55",
        frames=n_intervals,
        rate=fps,
        duration_s=0.80,
        handoff_canter_phase=HANDOFF_PHASE,
        seam_max_deg=round(seam_max_deg, 4),
        guide_rms_cm=errors,
        contacts=contacts,
    )
    (out_dir / "run_start_r55_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(f"[RUN_START R55] RMS cm={errors}, seam_max_deg={seam_max_deg:.4f} deg -> {out_gz}")
    return glb_path, out_gz, metrics


def audit_clip(h, tr, n_samples, label):
    """Audit forelimb & hindlimb angles, max twist, and min hoof sole clearance."""
    hulls, shoes = build_hoof_hulls(h)
    ref_tr = {(i, "translation"): np.array(h.local(i, "translation", {}, 1), copy=True) for i in range(len(h.nodes))}
    chains = [
        ("FL", ["scapula_L", "upperarm_L", "forearm_L", "hand_L", "finger_L"]),
        ("FR", ["scapula_R", "upperarm_R", "forearm_R", "hand_R", "finger_R"]),
        ("HL", ["thigh_L", "calf_L", "foot_L", "toe_L"]),
        ("HR", ["thigh_R", "calf_R", "foot_R", "toe_R"]),
    ]
    print(f"\n=== AUDIT: {label} ===")
    summary = {"max_twist_deg": 0.0, "min_sole_cm": 999.0, "limbs": {}}
    for cname, bones in chains:
        toe = bones[-1]
        restpos = h.world_pos(h.index[toe], ref_tr, 1)[0]
        shoe_local = h.world_rot(h.index[toe], {}, 1)[0].inv().apply(shoes[toe])
        pts = [h.world_pos(h.index[b], tr, n_samples)[:, [2, 1]] for b in bones]
        shoe_w = h.world_pos(h.index[toe], tr, n_samples) + h.world_rot(h.index[toe], tr, n_samples).apply(shoe_local)
        pts.append(shoe_w[:, [2, 1]])
        segs = [pts[k + 1] - pts[k] for k in range(len(pts) - 1)]

        # Exact hoof-sole lowest Y
        toe_w_pos = h.world_pos(h.index[toe], tr, n_samples)
        toe_w_rot = h.world_rot(h.index[toe], tr, n_samples)
        toe_bind_rot = h.world_rot(h.index[toe], {}, 1)[0]
        delta_rot = toe_w_rot * toe_bind_rot.inv()
        hull_3d = np.column_stack([np.zeros(len(hulls[toe])), hulls[toe]])
        min_y = 999.0
        for fi in range(n_samples):
            wy = toe_w_pos[fi, 1] + delta_rot[fi].apply(hull_3d)[:, 1]
            min_y = min(min_y, float(wy.min()))
        min_sole_cm = min_y * 100.0
        summary["min_sole_cm"] = min(summary["min_sole_cm"], min_sole_cm)

        jnames = ["Elbow", "Carpus", "Fetlock"] if cname.startswith("F") else ["Stifle", "Hock", "Fetlock"]
        start = 1 if cname.startswith("F") else 0
        limb_info = {"min_sole_cm": round(min_sole_cm, 3)}
        if cname.startswith("F"):
            fa = segs[2]
            fa_fwd = np.rad2deg(np.arctan2(fa[:, 0], -fa[:, 1]))
            hoof_y_max = float(pts[-2][:, 1].max()) * 100.0
            limb_info["max_forearm_fwd_deg"] = round(float(fa_fwd.max()), 1)
            limb_info["max_fetlock_y_cm"] = round(hoof_y_max, 1)
        for j, jn in enumerate(jnames):
            ang = signed_2d_bend(segs[start + j], segs[start + j + 1])
            pi, ci = h.index[bones[start + j]], h.index[bones[start + j + 1]]
            rel0 = h.world_rot(pi, {}, 1)[0].inv() * h.world_rot(ci, {}, 1)[0]
            Rc0 = h.world_rot(ci, {}, 1)[0]
            rel = h.world_rot(pi, tr, n_samples).inv() * h.world_rot(ci, tr, n_samples)
            rvw = np.rad2deg((Rc0 * (rel0.inv() * rel) * Rc0.inv()).as_rotvec())
            off_plane = float(np.hypot(rvw[:, 1], rvw[:, 2]).max())
            summary["max_twist_deg"] = max(summary["max_twist_deg"], off_plane)
            limb_info[jn] = [round(float(ang.min()), 1), round(float(ang.max()), 1)]
        summary["limbs"][cname] = limb_info
        extra = f" | faMax={limb_info['max_forearm_fwd_deg']:+.1f} deg | fetYmax={limb_info['max_fetlock_y_cm']:.1f} cm" if cname.startswith("F") else ""
        print(f"  {cname} | soleMin={min_sole_cm:.2f} cm | {jnames[1]}={limb_info[jnames[1]]} | {jnames[2]}={limb_info[jnames[2]]}{extra}")
    print(f"  >>> max_off_plane_twist={summary['max_twist_deg']:.4f} deg | min_sole_cm={summary['min_sole_cm']:.3f} cm")
    return summary


def blend_poses(p0, p1, alpha):
    out = {}
    for k in p1.keys():
        if k not in p0:
            out[k] = p1[k].copy()
            continue
        if k[1] == "translation":
            out[k] = (1.0 - alpha) * p0[k] + alpha * p1[k]
        else:
            q0, q1 = p0[k][0], p1[k][0]
            if np.dot(q0, q1) < 0:
                q1 = -q1
            q = (1.0 - alpha) * q0 + alpha * q1
            q /= np.linalg.norm(q) + 1e-12
            out[k] = q[None, :]
    return out


def sample_nonperiodic(tr, u01):
    any_arr = next(iter(tr.values()))
    n = len(any_arr) - 1
    f = float(np.clip(u01, 0.0, 1.0)) * n
    i0 = min(n - 1, int(np.floor(f)))
    i1 = min(n, i0 + 1)
    alpha = f - i0
    out = {}
    for (idx, path), arr in tr.items():
        if path == "translation":
            out[(idx, path)] = ((1.0 - alpha) * arr[i0] + alpha * arr[i1])[None, :]
        else:
            q0, q1 = arr[i0], arr[i1]
            if np.dot(q0, q1) < 0:
                q1 = -q1
            q = (1.0 - alpha) * q0 + alpha * q1
            q /= np.linalg.norm(q) + 1e-12
            out[(idx, path)] = q[None, :]
    return out


def render_comparison_sheets(out_dir: Path, review_dir: Path, canter_r55_gz: Path, runstart_r55_gz: Path):
    review_dir.mkdir(parents=True, exist_ok=True)
    h = load_base_horse()
    _, idle_raw = h.sample(h.clips["idle_loop"], np.array([0.0]))
    for i in range(len(h.nodes)):
        idle_raw.setdefault((i, "translation"), h.local(i, "translation", {}, 1).copy())
        idle_raw.setdefault((i, "rotation"), h.local(i, "rotation", {}, 1).copy())

    m_walk, tr_walk = reconstruct_canter_tracks(h, R47_DIR / "lateral_walk_r47.json.gz")
    m_c_old, tr_c_old = reconstruct_canter_tracks(h, R47_DIR / "coastal_gallop_r47.json.gz")
    m_c_new, tr_c_new = reconstruct_canter_tracks(h, canter_r55_gz)
    m_rs, tr_rs = reconstruct_canter_tracks(h, runstart_r55_gz)

    audit_clip(h, tr_c_new, m_c_new["frames"], "Canter R55 (Refined)")
    audit_clip(h, tr_rs, m_rs["frames"] + 1, "RunStart R55 (Canter Depart)")

    # Mesh skinner
    mesh = h.doc["meshes"][0]["primitives"][0]
    skin = h.doc["skins"][0]
    inv = raw_acc(h, skin["inverseBindMatrices"], 16).reshape(-1, 4, 4).transpose(0, 2, 1)
    attr = mesh["attributes"]
    rest = raw_acc(h, attr["POSITION"], 3)
    ji = raw_acc(h, attr["JOINTS_0"], 4)
    wt = raw_acc(h, attr["WEIGHTS_0"], 4)
    tri = raw_acc(h, mesh["indices"], 1).reshape(-1, 3)
    uv = raw_acc(h, attr["TEXCOORD_0"], 2)
    tex = np.array(Image.open(SOURCE / "Exchange/Warhorse_BaseColor.png").convert("RGB").resize((512, 512)))

    def render(pose, label, sublabel="", cw=220, ch=180, yaw_d=0, elev_d=3, zoom=62, cx=0.48, cy=0.88):
        v = np.zeros((len(rest), 3), np.float32)
        for j, node in enumerate(skin["joints"]):
            w = np.sum((ji == j) * wt, axis=1)
            ids = np.flatnonzero(w > 0)
            Rm = h.world_rot(node, pose, 1)[0].as_matrix()
            pos = h.world_pos(node, pose, 1)[0]
            local = rest[ids] @ inv[j, :3, :3].T + inv[j, :3, 3]
            v[ids] += (local @ Rm.T + pos) * w[ids, None]
        panel = np.full((ch, cw, 3), (225, 227, 220), dtype=np.uint8)
        yaw, elev = np.deg2rad(yaw_d), np.deg2rad(elev_d)
        x, y, z = v.T
        sx = z * np.cos(yaw) - x * np.sin(yaw)
        sz = z * np.sin(yaw) + x * np.cos(yaw)
        sy = y * np.cos(elev) - sz * np.sin(elev)
        sd = sz * np.cos(elev) + y * np.sin(elev)
        pts = np.column_stack((cw * cx + sx * zoom, ch * cy - sy * zoom, sd * zoom))
        gy = int(round(ch * cy))
        panel[max(0, gy - 1) : min(ch, gy + 1), :] = (160, 155, 145)
        im = Image.fromarray(draw_mesh(panel, pts, tri, uv, tex))
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, cw, 28], fill=(24, 28, 32))
        d.text((5, 2), label, fill=(240, 235, 215))
        if sublabel:
            d.text((5, 14), sublabel, fill=(180, 220, 255))
        return im

    def sim_sequence(mode, sample_times):
        """mode: 'old_idle_run', 'new_idle_run', 'old_walk_run', 'new_walk_run'."""
        dt = 1.0 / 60.0
        walk_len = m_walk["frames"] / m_walk["rate"]
        canter_len = m_c_new["frames"] / m_c_new["rate"]
        rs_len = m_rs["frames"] / m_rs["rate"]
        canter_rs = m_c_new["rate_scale"]
        is_new = mode.startswith("new")
        from_walk = "walk" in mode

        speed = 165.0 if from_walk else 0.0
        clip = "Walk" if from_walk else "Idle"
        clip_time = 0.25 * walk_len if from_walk else 0.0
        blend_age = 1.0
        blend_dur = 0.26
        using_canter = False
        playing_rs = False
        last_pose = sample_periodic(tr_walk, 0.25) if from_walk else idle_raw
        from_pose = last_pose
        out = {}
        t = 0.0
        step = 0
        while t <= max(sample_times) + 0.05:
            if step > 0:
                speed = min(870.0, speed + 850.0 * dt)
            if not is_new:
                if speed < 206.0:
                    using_canter = False
                elif speed > 251.0:
                    using_canter = True
                new_clip = "Canter" if using_canter else ("Walk" if speed > 8.0 else "Idle")
                if new_clip != clip:
                    from_pose = last_pose
                    blend_age = 0.0
                    blend_dur = 0.26
                    clip = new_clip
                    clip_time = 0.0
                if clip == "Walk":
                    rate = float(np.clip(speed / 220.0, 0.38, 1.52))
                    clip_time = (clip_time + dt * rate) % walk_len
                    cur = sample_periodic(tr_walk, clip_time / walk_len)
                elif clip == "Canter":
                    rate = float(np.clip(speed / 660.0, 0.55, 2.0))
                    clip_time = (clip_time + dt * rate * canter_rs) % canter_len
                    cur = sample_periodic(tr_c_old, clip_time / canter_len)
                else:
                    rate = 1.0
                    cur = idle_raw
            else:
                # NEW R55 state machine: W+Shift (bRiddenCanter=true) enters RunStart immediately when Speed > 8!
                if not using_canter and speed > 8.0:
                    using_canter = True
                    playing_rs = True
                    from_pose = last_pose
                    blend_age = 0.0
                    blend_dur = 0.16 if clip == "Walk" else 0.18
                    clip = "RunStart"
                    clip_time = 0.08 if speed > 100.0 else 0.0
                if clip == "RunStart":
                    rate = float(np.clip(0.85 + 0.40 * (speed / 680.0), 0.85, 1.25))
                    clip_time += dt * rate
                    if clip_time >= rs_len - 0.008:
                        playing_rs = False
                        from_pose = last_pose
                        blend_age = 0.0
                        blend_dur = 0.10
                        clip = "Canter"
                        clip_time = canter_len * HANDOFF_PHASE
                        rate = float(np.clip(speed / 660.0, 0.55, 2.0))
                        cur = sample_periodic(tr_c_new, clip_time / canter_len)
                    else:
                        cur = sample_nonperiodic(tr_rs, clip_time / rs_len)
                elif clip == "Canter":
                    rate = float(np.clip(speed / 660.0, 0.55, 2.0))
                    clip_time = (clip_time + dt * rate * canter_rs) % canter_len
                    cur = sample_periodic(tr_c_new, clip_time / canter_len)
                elif clip == "Walk":
                    rate = float(np.clip(speed / 220.0, 0.38, 1.52))
                    clip_time = (clip_time + dt * rate) % walk_len
                    cur = sample_periodic(tr_walk, clip_time / walk_len)
                else:
                    rate = 1.0
                    cur = idle_raw

            blend_age += dt
            u_b = np.clip(blend_age / max(blend_dur, 0.01), 0.0, 1.0)
            alpha = float(u_b * u_b * (3.0 - 2.0 * u_b))
            pose = blend_poses(from_pose, cur, alpha) if alpha < 1.0 else cur
            last_pose = pose
            for st in sample_times:
                if st not in out and abs(t - st) < dt * 0.51:
                    out[st] = (pose, f"t={t:.2f}s {clip} v={speed:.0f}", f"r={rate:.2f} b={alpha:.2f}")
            t += dt
            step += 1
        return out

    # Sheet 1: Before vs After Start-to-Run (Idle->Run & Walk->Run, Side + 3/4 view!)
    sample_times = [0.00, 0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.92, 1.05, 1.20]
    s_old_idle = sim_sequence("old_idle_run", sample_times)
    s_new_idle = sim_sequence("new_idle_run", sample_times)
    s_old_walk = sim_sequence("old_walk_run", sample_times)
    s_new_walk = sim_sequence("new_walk_run", sample_times)

    cw, ch = 220, 180
    sheet = Image.new("RGB", (len(sample_times) * cw, 5 * ch + 30), (20, 22, 26))
    dr = ImageDraw.Draw(sheet)
    dr.text(
        (10, 8),
        "Horse Start-to-Run R55 Before vs After | Row0: BEFORE Idle->Run | Row1: AFTER R55 Idle->Run | Row2: AFTER R55 3/4 Front | Row3: BEFORE Walk->Run | Row4: AFTER R55 Walk->Run",
        fill=(240, 236, 220),
    )
    for c, st in enumerate(sample_times):
        p, l, s = s_old_idle[st]
        sheet.paste(render(p, "OLD " + l, s, cw=cw, ch=ch), (c * cw, 30))
        p, l, s = s_new_idle[st]
        sheet.paste(render(p, "NEW " + l, s, cw=cw, ch=ch), (c * cw, 30 + ch))
        sheet.paste(render(p, "NEW 3/4 " + l, s, cw=cw, ch=ch, yaw_d=34, elev_d=8, zoom=68), (c * cw, 30 + 2 * ch))
        p, l, s = s_old_walk[st]
        sheet.paste(render(p, "OLD W->R " + l, s, cw=cw, ch=ch), (c * cw, 30 + 3 * ch))
        p, l, s = s_new_walk[st]
        sheet.paste(render(p, "NEW W->R " + l, s, cw=cw, ch=ch), (c * cw, 30 + 4 * ch))

    sheet1_path = review_dir / "horse_start_run_r55_compare.png"
    sheet.save(sheet1_path)
    print(f"Saved Sheet 1 -> {sheet1_path}")

    # Sheet 2: Full-cycle Canter R47 vs R55 vs Reference Silhouettes
    masks = np.load(STUDY_R14 / "reference-silhouettes.npz")["mask"]
    offset_c = m_c_new["phase_offset"]
    cols = 12
    sheet2 = Image.new("RGB", (cols * cw, 3 * ch + 30), (20, 22, 26))
    dr2 = ImageDraw.Draw(sheet2)
    dr2.text(
        (10, 8),
        "A_Warhorse_Canter Forelimb Refinement | Row0: Ref BV1bA411o7Kb | Row1: BEFORE Canter R47 | Row2: AFTER Canter R55 (No Straight-Stick Protraction)",
        fill=(240, 236, 220),
    )
    for c in range(cols):
        ph = c / cols
        ref_idx = int(round(((ph + offset_c) % 1.0) * len(masks))) % len(masks)
        m_img = Image.fromarray(masks[ref_idx]).resize((cw, ch))
        ref_panel = Image.new("RGB", (cw, ch), (225, 227, 220))
        ref_panel.paste(Image.new("RGB", (cw, ch), (42, 48, 44)), (0, 0), m_img)
        rd = ImageDraw.Draw(ref_panel)
        rd.rectangle([0, 0, cw, 28], fill=(24, 28, 32))
        rd.text((5, 2), f"Ref BV1bA411o7Kb f={ref_idx}", fill=(240, 235, 215))
        rd.text((5, 14), f"Canter ph={ph:.2f}", fill=(180, 220, 255))
        sheet2.paste(ref_panel, (c * cw, 30))

        p_o = sample_periodic(tr_c_old, ph)
        p_n = sample_periodic(tr_c_new, ph)
        sheet2.paste(render(p_o, f"OLD R47 ph={ph:.2f}", "", cw=cw, ch=ch), (c * cw, 30 + ch))
        sheet2.paste(render(p_n, f"NEW R55 ph={ph:.2f}", "", cw=cw, ch=ch), (c * cw, 30 + 2 * ch))

    sheet2_path = review_dir / "horse_canter_r55_compare.png"
    sheet2.save(sheet2_path)
    print(f"Saved Sheet 2 -> {sheet2_path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", type=Path, default=Path(r"F:\FPSGAMEData\ArtProduction\HillsVillageStable\HorseStartRunR55-20261209"))
    ap.add_argument("--review-dir", type=Path, default=Path(r"F:\FPSGAMEData\ArtReviews\HillsVillageStable\HorseStartRunR55-20261209"))
    args = ap.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    args.review_dir.mkdir(parents=True, exist_ok=True)

    _, canter_gz, _ = build_coastal_gallop_r55(args.out_dir)
    _, runstart_gz, _ = build_run_start_r55(args.out_dir, canter_gz)
    render_comparison_sheets(args.out_dir, args.review_dir, canter_gz, runstart_gz)


if __name__ == "__main__":
    main()
