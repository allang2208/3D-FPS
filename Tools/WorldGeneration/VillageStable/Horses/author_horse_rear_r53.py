"""Author anatomically grounded, zero-twist dynamic Warhorse Rear & Buck-Off (HorseBuckOffR53).

Replaces the stiff 2.50s raw WarhorseLite double-pawing rear with a fluid, athletic 1.40s (42 frames @ 30 fps)
single-arc equine rear:
- 0.00 - 0.18s: Haunch gather & crouch (hind stifles/hocks coil, head recoils)
- 0.18 - 0.62s: Explosive rear up to ~50 deg curved spine + asymmetric foreleg pawing + saddle buck-twist at ~0.56s
- 0.62 - 1.14s: Immediate gravity descent & staggered foreleg touchdown (RF ~1.02s, LF ~1.12s)
- 1.14 - 1.40s: Elastic forehand absorption & forward lean ready to bolt seamlessly into Canter (at t=1.12s)

Guarantees 0.000 deg lower-limb axial twist/inversion and exact convex-hull sole grounding on planted hooves.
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
from prepare_horse import Horse, SOURCE
from reauthor_horse_gaits import (
    build_hoof_hulls,
    load_base_horse,
    raw_acc,
    rx,
    ry,
    rz,
    signed_2d_bend,
)
from review_canter import draw_mesh


def smoothstep(a, b, x):
    u = np.clip((x - a) / np.maximum(1e-8, b - a), 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def window_bell(x, t0, t_peak, t1):
    up = smoothstep(t0, t_peak, x)
    dn = 1.0 - smoothstep(t_peak, t1, x)
    return up * dn


def nonperiodic_solve(n_frames, k_vars, residual_fn, lower, upper, w_acc=1.5, w_vel=0.14, x0=None, max_nfev=160):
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


def solve_rear_limb(h, tr, n_frames, toe, target_knee_yz, target_tip_yz, support, hulls, shoes):
    """Solve front or hind limb across non-periodic rear trajectory with strict anatomical bounds & zero twist."""
    side = toe[-1]
    front = toe.startswith("finger")
    bones = (
        [f"scapula_{side}", f"upperarm_{side}", f"forearm_{side}", f"hand_{side}", toe]
        if front
        else [f"thigh_{side}", f"calf_{side}", f"foot_{side}", toe]
    )
    k = len(bones)
    ref_tr = {(n, "translation"): h.local(n, "translation", {}, 1).copy() for n in range(len(h.nodes))}

    root_node = h.index[bones[0]]
    parent_node = h.parent[root_node]
    parent_rot_cur = h.world_rot(parent_node, tr, n_frames)
    parent_rot_bind = h.world_rot(parent_node, {}, 1)[0]
    parent_delta_rv = (parent_rot_cur * parent_rot_bind.inv()).as_rotvec()
    theta_body = parent_delta_rv[:, 0]

    root_pos_3d = h.world_pos(root_node, tr, n_frames)
    root_yz = root_pos_3d[:, 1:]  # (Y_up, Z_fwd)

    bind_pts = [h.world_pos(h.index[b], ref_tr, 1)[0] for b in bones]
    bind_pts.append(bind_pts[-1] + shoes[toe])
    bind_links_yz = np.diff(np.stack(bind_pts, axis=0), axis=0)[:, 1:]
    bind_rots = [h.world_rot(h.index[b], {}, 1)[0] for b in bones]
    hull_yz = hulls[toe]

    if front:
        # Allow deep athletic carpus fold (+122 deg) & high shoulder elevation (-68 deg) during pawing rear!
        lower = np.deg2rad([-26.0, -72.0, -48.0,  -6.5, -36.0])
        upper = np.deg2rad([+18.0, +42.0, +42.0, +124.0, +64.0])
        fetlock_target = np.deg2rad(-18.0 * support + 44.0 * (1.0 - support))
        reg_weights = np.array([0.32, 0.10, 0.08, 0.04, 0.14])
        w_acc = np.array([1.5, 1.1, 1.0, 0.95, 1.3])
        w_vel = np.array([0.16, 0.10, 0.10, 0.09, 0.13])
    else:
        # Hind legs support full body weight during rear: allow deep haunch flexion & powerful hock extension
        lower = np.deg2rad([-52.0, -44.0, -64.0, -38.0])
        upper = np.deg2rad([+64.0, +46.0, +38.0, +42.0])
        fetlock_target = np.deg2rad(-22.0 * support + 24.0 * (1.0 - support))
        reg_weights = np.array([0.12, 0.09, 0.05, 0.16])
        w_acc = np.array([1.3, 1.1, 1.1, 1.5])
        w_vel = np.array([0.14, 0.11, 0.11, 0.16])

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

        r_pen = 16.0 * np.minimum(0.0, lowest_y - 0.004)
        r_sup = 10.5 * support * (lowest_y - 0.008)

        w_tip = 8.8 if not front else (7.5 * support + 4.8 * (1.0 - support))
        w_knee = 2.8 if not front else 2.2
        r_tip_y = w_tip * (shoe_tip[:, 0] - target_tip_yz[:, 0])
        r_tip_z = w_tip * (shoe_tip[:, 1] - target_tip_yz[:, 1])
        r_knee_y = w_knee * (carpus_hock_pt[:, 0] - target_knee_yz[:, 0])
        r_knee_z = w_knee * (carpus_hock_pt[:, 1] - target_knee_yz[:, 1])

        r_level = 1.45 * support * th_toe
        r_fetlock = 0.85 * (d_rel[:, -1] - fetlock_target)
        r_reg = d_rel * reg_weights[None, :]
        return np.column_stack([r_pen, r_sup, r_tip_y, r_tip_z, r_knee_y, r_knee_z, r_level, r_fetlock, r_reg])

    d_sol = nonperiodic_solve(n_frames, k, local_residual, lower, upper, w_acc=w_acc, w_vel=w_vel, max_nfev=180)
    d_sol = np.clip(gaussian_filter1d(d_sol, 0.55, axis=0, mode="nearest"), lower[None, :], upper[None, :])

    # Preserve slight natural lateral splay on airborne pawing forelegs without any lower-joint axial twist!
    splay_rad = np.zeros(n_frames)
    if front:
        sign_s = 1.0 if side == "L" else -1.0
        splay_rad = np.deg2rad(sign_s * 5.5) * (1.0 - support)

    theta_world = theta_body[:, None] + np.cumsum(d_sol, axis=1)
    for j, b in enumerate(bones):
        n = h.index[b]
        if front and j <= 1:
            rot_w = rz(-splay_rad * (0.45 if j == 0 else 0.55)) * rx(theta_world[:, j]) * bind_rots[j]
        elif front:
            rot_w = rz(-splay_rad) * rx(theta_world[:, j]) * bind_rots[j]
        else:
            rot_w = rx(theta_world[:, j]) * bind_rots[j]
        par_w = h.world_rot(h.parent[n], tr, n_frames)
        tr[(n, "rotation")] = (par_w.inv() * rot_w).as_quat()

    pts_final, _ = fk_yz(d_sol)
    rms_cm = float(100.0 * np.sqrt(np.mean(np.sum((pts_final[:, -1, :] - target_tip_yz) ** 2, axis=1))))
    return rms_cm, pts_final


def build_dynamic_rear_r53(out_dir: Path):
    h = load_base_horse()
    fps = 30
    frames = 42  # 42 intervals -> 43 keys, exact 1.4000 s @ 30 fps
    duration = frames / float(fps)
    n = frames + 1
    times = np.linspace(0.0, duration, n)

    ref_tr = {(i, "translation"): h.local(i, "translation", {}, 1).copy() for i in range(len(h.nodes))}
    tr = {(i, "translation"): np.repeat(h.local(i, "translation", {}, 1), n, axis=0) for i in range(len(h.nodes))}
    for i in range(len(h.nodes)):
        tr[(i, "rotation")] = np.repeat(h.local(i, "rotation", {}, 1), n, axis=0)

    def set_world(name, rot):
        idx = h.index[name]
        par = h.world_rot(h.parent[idx], tr, n)
        tr[(idx, "rotation")] = (par.inv() * rot).as_quat()

    # Phase envelopes across t in [0.00 .. 1.40s]:
    # - Gather crouch: peaks around t=0.15s
    gather = window_bell(times, 0.00, 0.14, 0.34)
    # - Main rear elevation: rises 0.12->0.58s, descends 0.60->1.10s (zero flat plateau!)
    rear_arc = smoothstep(0.10, 0.58, times) * (1.0 - smoothstep(0.60, 1.12, times))
    # - Buck-twist whip right around throw moment (t=0.56s): sharp torso roll & yaw impulse
    buck_whip = window_bell(times, 0.34, 0.56, 0.84)
    # - Forehand touchdown cushion & bolt lean (1.02 -> 1.32s)
    land_absorb = window_bell(times, 0.98, 1.14, 1.36)
    bolt_lean = smoothstep(1.06, 1.38, times)

    hip = h.index["pelvis"]
    # 1. Pelvis 3D trajectory (glTF: +X left, +Y up, +Z forward):
    # Real equine levade/rear biomechanics: hip is the LOW pivot over flexed stifles/hocks (-14.5 cm crouch!),
    # NEVER locked straight-legged!
    pelvis_shift = np.zeros((n, 3))
    pelvis_shift[:, 0] = 0.045 * buck_whip - 0.020 * gather
    pelvis_shift[:, 1] = -0.095 * gather - 0.195 * rear_arc - 0.045 * land_absorb
    pelvis_shift[:, 2] = -0.045 * gather - 0.125 * rear_arc + 0.055 * bolt_lean
    tr[(hip, "translation")] += h.world_rot(h.parent[hip], tr, n).inv().apply(pelvis_shift)

    # 2. Pelvis & Spine organic rear pitch + buck roll/yaw:
    # Recall in glTF (+Z fwd, +Y up): rx(-angle) pitches +Z UPWARD (+Y)!
    pelvis_rear_up = np.deg2rad(7.0 * gather + 34.0 * rear_arc - 5.5 * bolt_lean - 3.0 * land_absorb)
    pelvis_yaw = np.deg2rad(-4.5 * gather + 7.5 * buck_whip)
    pelvis_roll = np.deg2rad(3.0 * gather - 6.5 * buck_whip)
    set_world("pelvis", ry(pelvis_yaw) * rz(pelvis_roll) * rx(-pelvis_rear_up) * h.world_rot(hip, {}, 1)[0])

    # Distributed dorsal extension + buck-whip twist along spine_01..03 (reaches ~48 deg natural S-curved trunk pitch!)
    spine_pitch_up = np.deg2rad(-6.5 * gather + 16.5 * rear_arc - 3.5 * land_absorb - 2.5 * bolt_lean)
    spine_yaw = np.deg2rad(-3.0 * gather + 9.0 * buck_whip)
    spine_roll = np.deg2rad(2.5 * gather - 9.5 * buck_whip)
    for s_name, wf in [("spine_01", 0.34), ("spine_02", 0.38), ("spine_03", 0.28)]:
        idx = h.index[s_name]
        par_rot = h.world_rot(h.parent[idx], tr, n)
        par_bind = h.world_rot(h.parent[idx], {}, 1)[0]
        cur_w = par_rot * par_bind.inv() * h.world_rot(idx, {}, 1)[0]
        set_world(s_name, ry(spine_yaw * wf) * rz(spine_roll * wf) * rx(-spine_pitch_up * wf) * cur_w)

    # 3. Expressive Equine Neck, Head, Jaw & Ears:
    # CRITICAL: As trunk pitches up +48 deg, real horses arch their neck & flex poll FORWARD (+rx) so the skull
    # stays poised and NEVER slams backward into the rider's face or 1P camera!
    neck_arch_fwd = np.deg2rad(-11.0 * gather + 24.0 * rear_arc + 6.0 * bolt_lean)
    neck_toss_yaw = np.deg2rad(-11.0 * gather + 15.0 * window_bell(times, 0.26, 0.52, 0.88) - 4.0 * land_absorb)
    neck_toss_roll = np.deg2rad(6.0 * gather - 10.5 * window_bell(times, 0.28, 0.55, 0.88))
    for b_name, wp, wy, wr in [
        ("neck_01", 0.22, 0.35, 0.25),
        ("neck_02", 0.32, 0.35, 0.35),
        ("neck_03", 0.36, 0.30, 0.40),
        ("head",    0.45, 0.25, 0.30),
    ]:
        idx = h.index[b_name]
        par_rot = h.world_rot(h.parent[idx], tr, n)
        par_bind = h.world_rot(h.parent[idx], {}, 1)[0]
        cur_w = par_rot * par_bind.inv() * h.world_rot(idx, {}, 1)[0]
        set_world(b_name, ry(neck_toss_yaw * wy) * rz(neck_toss_roll * wr) * rx(neck_arch_fwd * wp) * cur_w)

    # Startled neigh jaw open & pinned ears
    if "jaw" in h.index:
        j_idx = h.index["jaw"]
        par_rot = h.world_rot(h.parent[j_idx], tr, n)
        par_bind = h.world_rot(h.parent[j_idx], {}, 1)[0]
        cur_w = par_rot * par_bind.inv() * h.world_rot(j_idx, {}, 1)[0]
        jaw_open = np.deg2rad(9.5) * window_bell(times, 0.16, 0.48, 0.86)
        set_world("jaw", rx(jaw_open) * cur_w)

    for ear_name, sgn in [("ear_L", 1.0), ("ear_R", -1.0)]:
        if ear_name in h.index:
            e_idx = h.index[ear_name]
            par_rot = h.world_rot(h.parent[e_idx], tr, n)
            par_bind = h.world_rot(h.parent[e_idx], {}, 1)[0]
            cur_w = par_rot * par_bind.inv() * h.world_rot(e_idx, {}, 1)[0]
            pin_back = np.deg2rad(20.0) * window_bell(times, 0.05, 0.50, 1.15)
            set_world(ear_name, rz(sgn * pin_back * 0.4) * rx(pin_back) * cur_w)

    # 4. Tail flare & whip balance
    tail_lift = np.deg2rad(24.0 * rear_arc + 10.0 * bolt_lean - 6.0 * gather)
    tail_whip = np.deg2rad(-16.0 * window_bell(times, 0.30, 0.62, 1.02) + 7.0 * land_absorb)
    for j in range(4):
        t_name = f"tail_0{j+1}"
        if t_name in h.index:
            idx = h.index[t_name]
            par_rot = h.world_rot(h.parent[idx], tr, n)
            par_bind = h.world_rot(h.parent[idx], {}, 1)[0]
            cur_w = par_rot * par_bind.inv() * h.world_rot(idx, {}, 1)[0]
            wf = 0.32 + 0.12 * j
            set_world(t_name, ry(tail_whip * wf) * rx(tail_lift * wf) * cur_w)

    # Stirrups swing freely after rider detaches at t=0.56s
    post_throw = smoothstep(0.52, 0.68, times)
    st_pitch = np.deg2rad(18.0 * np.sin(2.0 * np.pi * 1.6 * (times - 0.56))) * post_throw * np.exp(-np.maximum(0.0, times - 0.56) * 1.4)
    for st_name, sgn in [("stirrup_L", 1.0), ("stirrup_R", -1.0)]:
        if st_name in h.index:
            idx = h.index[st_name]
            par_rot = h.world_rot(h.parent[idx], tr, n)
            par_bind = h.world_rot(h.parent[idx], {}, 1)[0]
            cur_w = par_rot * par_bind.inv() * h.world_rot(idx, {}, 1)[0]
            set_world(st_name, rz(sgn * np.deg2rad(9.0) * buck_whip * post_throw) * rx(st_pitch) * cur_w)

    # 5. Solve all 4 limbs with strict anatomical bounds & zero lower-limb twist!
    hulls, shoes = build_hoof_hulls(h)
    rms_out = {}

    # Hind legs: staggered base under CoM (toe_L +7cm forward, toe_R -2cm) planted throughout rear!
    for toe, z_stance_off in [("toe_L", 0.065), ("toe_R", -0.020)]:
        side = toe[-1]
        rest_shoe = h.world_pos(h.index[toe], ref_tr, 1)[0] + shoes[toe]
        rest_hock = h.world_pos(h.index[f"foot_{side}"], ref_tr, 1)[0]
        step_in = smoothstep(0.00, 0.16, times)
        tip_z = rest_shoe[2] + z_stance_off * step_in
        tip_y = np.full(n, 0.008)
        support = np.ones(n)
        hock_z = rest_hock[2] + 0.55 * z_stance_off * step_in - 0.14 * rear_arc - 0.06 * gather
        hock_y = rest_hock[1] - 0.050 * gather - 0.025 * rear_arc - 0.025 * land_absorb
        rms, _ = solve_rear_limb(
            h, tr, n, toe,
            np.column_stack((hock_y, hock_z)),
            np.column_stack((tip_y, tip_z)),
            support, hulls, shoes,
        )
        rms_out[toe] = round(rms, 2)

    # Forelegs: Bold asymmetric forward pawing arc & staggered landing (RF touches ~1.02s, LF leads forward & touches ~1.12s)!
    for toe, t_lift, t_peak, t_land, peak_h, base_fwd, paw_reach, land_z_off in [
        ("finger_L", 0.14, 0.58, 1.12, 1.48, 0.42, 0.34, +0.10),
        ("finger_R", 0.19, 0.64, 1.02, 1.24, 0.32, 0.26, -0.03),
    ]:
        side = toe[-1]
        rest_shoe = h.world_pos(h.index[toe], ref_tr, 1)[0] + shoes[toe]
        rest_carp = h.world_pos(h.index[f"hand_{side}"], ref_tr, 1)[0]
        sh_pos = h.world_pos(h.index[f"scapula_{side}"], tr, n)

        air = smoothstep(t_lift, t_lift + 0.10, times) * (1.0 - smoothstep(t_land - 0.10, t_land, times))
        support = 1.0 - air

        # Normalized airborne progress s_air in [0..1]
        s_air = np.clip((times - t_lift) / (t_land - t_lift), 0.0, 1.0)
        lift_bell = np.sin(np.pi * (s_air ** 0.88)) ** 1.15
        paw_ext = np.sin(np.pi * np.clip((s_air - 0.15) / 0.78, 0.0, 1.0))

        planted_z = rest_shoe[2] * (1.0 - smoothstep(t_lift, t_land, times)) + (rest_shoe[2] + land_z_off) * smoothstep(t_lift, t_land, times)
        air_tip_y = 0.008 + peak_h * lift_bell
        air_tip_z = sh_pos[:, 2] + base_fwd * lift_bell + paw_reach * paw_ext

        tip_y = 0.008 * support + air_tip_y * air
        tip_z = planted_z * support + air_tip_z * air

        # Carpus drives high & well forward in front of chest so cannon folds organically beneath it!
        air_carp_y = sh_pos[:, 1] + 0.06 + 0.30 * lift_bell
        air_carp_z = sh_pos[:, 2] + 0.44 * lift_bell + 0.14 * paw_ext
        carp_y = rest_carp[1] * support + air_carp_y * air
        carp_z = (rest_carp[2] + 0.55 * (planted_z - rest_shoe[2])) * support + air_carp_z * air

        rms, _ = solve_rear_limb(
            h, tr, n, toe,
            np.column_stack((gaussian_filter1d(carp_y, 0.9, mode="nearest"), gaussian_filter1d(carp_z, 0.9, mode="nearest"))),
            np.column_stack((gaussian_filter1d(tip_y, 0.7, mode="nearest"), gaussian_filter1d(tip_z, 0.8, mode="nearest"))),
            support, hulls, shoes,
        )
        rms_out[toe] = round(rms, 2)

    export = {(i, k): a for (i, k), a in tr.items() if k == "rotation" or i == hip}
    h.doc["animations"] = []
    h.save_clip("DynamicRearR53", times, export)
    glb_path = out_dir / "Warhorse_Rear_R53.glb"
    h.write(glb_path)

    # Export UE5 bone-delta gzip JSON
    indices = h.doc["skins"][0]["joints"]
    axes = np.eye(3)[[0, 2, 1]]

    def world_delta(i):
        posed = h.world_rot(i, tr, n)
        bind = h.world_rot(i, {}, 1)
        return R.from_matrix(axes @ (posed * bind.inv()).as_matrix() @ axes)

    deltas = {i: world_delta(i) for i in indices}
    bones = {}
    for i in indices:
        name = h.nodes[i]["name"]
        parent = h.parent.get(i)
        parent_delta = deltas.get(parent, R.identity())
        turn = (parent_delta.inv() * deltas[i]).as_quat()
        for k_f in range(1, len(turn)):
            if turn[k_f] @ turn[k_f - 1] < 0:
                turn[k_f] *= -1
        row = dict(
            parent=h.nodes[parent]["name"] if parent in deltas else None,
            rotation=turn.round(9).tolist(),
        )
        if (i, "translation") in tr:
            shift = tr[(i, "translation")] - h.local(i, "translation", {}, 1)
            if np.max(np.abs(shift)) > 1e-6:
                shift = h.world_rot(parent, {}, 1).apply(shift) @ axes.T * 100.0
                row["translation_cm"] = shift.round(7).tolist()
        bones[name] = row

    # Measure key landmarks & verify zero lower-leg twist
    fl_pos = h.world_pos(h.index["finger_L"], tr, n)
    fr_pos = h.world_pos(h.index["finger_R"], tr, n)
    sad_pos = h.world_pos(h.index["saddle_socket"], tr, n)
    nk_pos = h.world_pos(h.index["neck_02"], tr, n)
    pv_pos = h.world_pos(h.index["pelvis"], tr, n)
    trunk_vec = nk_pos - pv_pos
    trunk_pitch = np.rad2deg(np.arctan2(trunk_vec[:, 1], np.hypot(trunk_vec[:, 0], trunk_vec[:, 2])))

    chains = [
        ("FL", ["scapula_L", "upperarm_L", "forearm_L", "hand_L", "finger_L"]),
        ("FR", ["scapula_R", "upperarm_R", "forearm_R", "hand_R", "finger_R"]),
        ("HL", ["thigh_L", "calf_L", "foot_L", "toe_L"]),
        ("HR", ["thigh_R", "calf_R", "foot_R", "toe_R"]),
    ]
    max_lower_twist = 0.0
    for cname, bchain in chains:
        start = 2 if cname.startswith("F") else 0  # forearm->hand->finger & thigh->calf->foot->toe
        for j in range(start, len(bchain) - 1):
            pi, ci = h.index[bchain[j]], h.index[bchain[j + 1]]
            rel0 = h.world_rot(pi, {}, 1)[0].inv() * h.world_rot(ci, {}, 1)[0]
            Rc0 = h.world_rot(ci, {}, 1)[0]
            rel = h.world_rot(pi, tr, n).inv() * h.world_rot(ci, tr, n)
            rvw = np.rad2deg((Rc0 * (rel0.inv() * rel) * Rc0.inv()).as_rotvec())
            off_plane = float(np.hypot(rvw[:, 1], rvw[:, 2]).max())
            max_lower_twist = max(max_lower_twist, off_plane)

    content = dict(
        source="EquineDynamicRearR53",
        frames=frames,
        rate=fps,
        duration_s=duration,
        rate_scale=1.0,
        throw_time_s=0.56,
        throw_fraction=round(0.56 / duration, 4),
        bolt_time_s=1.12,
        bolt_fraction=round(1.12 / duration, 4),
        peak_trunk_pitch_deg=round(float(trunk_pitch.max()), 2),
        peak_fl_hoof_cm=round(float(fl_pos[:, 1].max() * 100.0), 1),
        peak_fr_hoof_cm=round(float(fr_pos[:, 1].max() * 100.0), 1),
        max_lower_limb_twist_deg=round(max_lower_twist, 4),
        limb_rms_cm=rms_out,
        bones=bones,
    )
    out_gz = out_dir / "dynamic_rear_r53.json.gz"
    with gzip.open(out_gz, "wt", encoding="utf-8") as stream:
        json.dump(content, stream, separators=(",", ":"))
    meta_copy = {k: v for k, v in content.items() if k != "bones"}
    (out_dir / "rear_r53_metrics.json").write_text(json.dumps(meta_copy, indent=2), encoding="utf-8")
    print("[REAR R53]", json.dumps(meta_copy, indent=2))

    # Render quick side + 3/4 preview contact sheet vs old Rear
    h_old = load_base_horse()
    _, old_tr = h_old.sample(h_old.clips["rear"], np.linspace(0.0, 1.0, n))
    for idx in range(len(h_old.nodes)):
        old_tr.setdefault((idx, "translation"), h_old.local(idx, "translation", {}, n).copy())

    mesh = h.doc["meshes"][0]["primitives"][0]
    skin = h.doc["skins"][0]
    inv = raw_acc(h, skin["inverseBindMatrices"], 16).reshape(-1, 4, 4).transpose(0, 2, 1)
    attr = mesh["attributes"]
    rest = raw_acc(h, attr["POSITION"], 3)
    ji = raw_acc(h, attr["JOINTS_0"], 4)
    wt = raw_acc(h, attr["WEIGHTS_0"], 4)
    tri = raw_acc(h, mesh["indices"], 1).reshape(-1, 3)
    uv = raw_acc(h, attr["TEXCOORD_0"], 2)
    tex = np.array(Image.open(SOURCE / "Exchange/Warhorse_BaseColor.png").convert("RGB").resize((1024, 1024)))

    sample_idx = [0, 5, 11, 17, 22, 28, 34, 40]
    def skin_frames(h_obj, motion_tr):
        out_v = {}
        for fi in sample_idx:
            v = np.zeros((len(rest), 3), np.float32)
            for j_s, node in enumerate(skin["joints"]):
                w = np.sum((ji == j_s) * wt, axis=1)
                ids = np.flatnonzero(w > 0)
                Rm = h_obj.world_rot(node, motion_tr, n)[fi].as_matrix()
                pos = h_obj.world_pos(node, motion_tr, n)[fi]
                local = rest[ids] @ inv[j_s, :3, :3].T + inv[j_s, :3, 3]
                v[ids] += (local @ Rm.T + pos) * w[ids, None]
            out_v[fi] = v
        return out_v

    v_new = skin_frames(h, tr)
    v_old = skin_frames(h_old, old_tr)
    cw, ch = 280, 240
    rows_spec = [
        ("OLD Raw Rear (Side)", v_old, 0, 6, 66, 0.91),
        ("NEW R53 Rear (Side)", v_new, 0, 6, 66, 0.91),
        ("OLD Raw Rear (3/4)", v_old, 38, 10, 66, 0.91),
        ("NEW R53 Rear (3/4)", v_new, 38, 10, 66, 0.91),
    ]
    sheet = Image.new("RGB", (len(sample_idx) * cw, len(rows_spec) * ch + 34), (24, 26, 28))
    dr = ImageDraw.Draw(sheet)
    dr.text((12, 9), "A_Warhorse_Rear: Old Raw 2.50s Double-Paw vs New R53 1.40s Dynamic Gather-Buck-Bolt", fill=(238, 232, 214))
    for r_i, (rname, v_map, yaw_d, elev_d, zoom, cy) in enumerate(rows_spec):
        yaw, elev = np.deg2rad(yaw_d), np.deg2rad(elev_d)
        for c_i, fi in enumerate(sample_idx):
            panel = np.full((ch, cw, 3), (220, 222, 214), dtype=np.uint8)
            x, y, z = v_map[fi].T
            sx = z * np.cos(yaw) - x * np.sin(yaw)
            sz = z * np.sin(yaw) + x * np.cos(yaw)
            sy = y * np.cos(elev) - sz * np.sin(elev)
            sd = sz * np.cos(elev) + y * np.sin(elev)
            pts = np.column_stack((cw * 0.5 + sx * zoom, ch * cy - sy * zoom, sd * zoom))
            im = Image.fromarray(draw_mesh(panel, pts, tri, uv, tex))
            d = ImageDraw.Draw(im)
            d.text((8, 6), f"{rname} t={times[fi]:.2f}s", fill=(18, 24, 22))
            sheet.paste(im, (c_i * cw, 34 + r_i * ch))
    sheet_path = out_dir / "rear_r53_compare.png"
    sheet.save(sheet_path)
    print(f"Saved preview -> {sheet_path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    build_dynamic_rear_r53(args.out)
