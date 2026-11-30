"""Author anatomically grounded, zero-twist Warhorse Bascule Hurdle Jump (HorseJumpR54).

Replaces JumpR13 (which sampled Quaternius Jump_toIdle with phase misalignment: forelegs already hanging
straight down at 3.8 cm & trunk diving -21.6 deg at f18 apex, 21.0 deg hind-limb off-plane twist, and
16 frames of frozen standing Idle causing a 3.48 m ice-skate slide on canter landing) with a 45-frame
(46 keys @ 30 fps = 1.50 s) equine bascule jump:

- f00 .. f08 (PushFrame = 8): Haunch gather & coil (-9.5 cm pelvis) -> explosive hind drive & +23 deg
  forehand lift with snappy staggered foreleg knee/carpus fold.
- f08 .. f19 (ApexFrame = 19): True equine Bascule over the rail — arched back, stretched neck, tightly
  folded forelegs (+68..76 cm) AND tucked hindlegs (+68..74 cm) with natural lead/trail stagger.
- f19 .. f30 (ContactFrame = 30): Parabolic descent (-14 deg trunk) with straight forward-down forelimb
  landing-gear reach while hindlimbs clear the rail and swing under the body.
- f30 .. f37 (DynamicStrideFrame = 37): Deep elastic landing shock absorption (-11.0 cm pelvis, fetlock
  & knee flexion, neck dip) driving forward into Canter/Walk (0.0 m standing slide!).
- f37 .. f45 (LastFrame = 45): Smooth recovery from landing cushion into four-square standing Idle for
  stationary/halting jumps.

Guarantees 0.000 deg lower-limb axial/off-plane twist via sagittal relative-angle chain parameterization.
"""
import argparse
import gzip
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation as R

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from author_horse_rear_r53 import nonperiodic_solve, smoothstep, window_bell
from prepare_horse import Horse, SOURCE
from reauthor_horse_gaits import (
    build_hoof_hulls,
    load_base_horse,
    raw_acc,
    rx,
    ry,
    rz,
)
from review_canter import draw_mesh


def make_writable_horse(h: Horse) -> Horse:
    h.bin = bytearray(h.bin)
    return h


def solve_jump_limb(h, tr, n_frames, toe, target_knee_yz, target_tip_yz, support, hulls, shoes):
    """Solve front or hind limb across non-periodic jump trajectory with strict anatomical bounds & 0 twist."""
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
    root_yz = root_pos_3d[:, 1:]  # (Y_up, Z_fwd)

    bind_pts = [h.world_pos(h.index[b], ref_tr, 1)[0] for b in bones]
    bind_pts.append(bind_pts[-1] + shoes[toe])
    bind_links_yz = np.diff(np.stack(bind_pts, axis=0), axis=0)[:, 1:]
    bind_rots = [h.world_rot(h.index[b], {}, 1)[0] for b in bones]
    hull_yz = hulls[toe]

    if front:
        lower = np.deg2rad([-28.0, -78.0, -58.0,  -3.5, -38.0])
        upper = np.deg2rad([+24.0, +48.0, +46.0, +124.0, +68.0])
        fetlock_target = np.deg2rad(-20.0 * support + 46.0 * (1.0 - support))
        reg_weights = np.array([0.26, 0.09, 0.08, 0.035, 0.13])
        w_acc = np.array([1.35, 1.0, 0.95, 0.88, 1.2])
        w_vel = np.array([0.14, 0.10, 0.09, 0.08, 0.12])
    else:
        lower = np.deg2rad([-58.0, -54.0, -78.0, -40.0])
        upper = np.deg2rad([+68.0, +64.0, +48.0, +54.0])
        fetlock_target = np.deg2rad(-22.0 * support + 34.0 * (1.0 - support))
        reg_weights = np.array([0.10, 0.08, 0.05, 0.14])
        w_acc = np.array([1.2, 1.0, 0.95, 1.3])
        w_vel = np.array([0.13, 0.10, 0.09, 0.13])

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

        w_tip = 7.8 * support + 5.8 * (1.0 - support)
        w_knee = 2.6 if not front else 2.5
        r_tip_y = w_tip * (shoe_tip[:, 0] - target_tip_yz[:, 0])
        r_tip_z = w_tip * (shoe_tip[:, 1] - target_tip_yz[:, 1])
        r_knee_y = w_knee * (carpus_hock_pt[:, 0] - target_knee_yz[:, 0])
        r_knee_z = w_knee * (carpus_hock_pt[:, 1] - target_knee_yz[:, 1])

        r_level = 1.40 * support * th_toe
        r_fetlock = 0.85 * (d_rel[:, -1] - fetlock_target)
        r_reg = d_rel * reg_weights[None, :]
        return np.column_stack([r_pen, r_sup, r_tip_y, r_tip_z, r_knee_y, r_knee_z, r_level, r_fetlock, r_reg])

    d_sol = nonperiodic_solve(n_frames, k, local_residual, lower, upper, w_acc=w_acc, w_vel=w_vel, max_nfev=200)
    d_sol = np.clip(gaussian_filter1d(d_sol, 0.55, axis=0, mode="nearest"), lower[None, :], upper[None, :])

    theta_world = theta_body[:, None] + np.cumsum(d_sol, axis=1)
    for j, b in enumerate(bones):
        n = h.index[b]
        rot_w = rx(theta_world[:, j]) * bind_rots[j]
        par_w = h.world_rot(h.parent[n], tr, n_frames)
        tr[(n, "rotation")] = (par_w.inv() * rot_w).as_quat()

    pts_final, _ = fk_yz(d_sol)
    rms_cm = float(100.0 * np.sqrt(np.mean(np.sum((pts_final[:, -1, :] - target_tip_yz) ** 2, axis=1))))
    return rms_cm, pts_final


def build_bascule_jump_r54(out_dir: Path):
    h = make_writable_horse(load_base_horse())
    fps = 30
    frames = 45
    duration = frames / float(fps)
    n = frames + 1
    f = np.arange(n, dtype=float)
    times = f / float(fps)

    ref_tr = {(i, "translation"): np.array(h.local(i, "translation", {}, 1), copy=True) for i in range(len(h.nodes))}
    tr = {(i, "translation"): np.repeat(np.array(h.local(i, "translation", {}, 1), copy=True), n, axis=0) for i in range(len(h.nodes))}
    for i in range(len(h.nodes)):
        tr[(i, "rotation")] = np.repeat(np.array(h.local(i, "rotation", {}, 1), copy=True), n, axis=0)

    def set_world(name, rot):
        idx = h.index[name]
        par = h.world_rot(h.parent[idx], tr, n)
        tr[(idx, "rotation")] = (par.inv() * rot).as_quat()

    gather = window_bell(f, 0.0, 4.2, 8.5)
    takeoff_up = window_bell(f, 2.5, 9.5, 18.5)
    bascule_arch = window_bell(f, 9.0, 19.0, 27.5)
    descent_dive = window_bell(f, 18.0, 26.2, 33.5)
    land_cushion = window_bell(f, 29.2, 33.2, 39.8)
    stride_drive = window_bell(f, 33.0, 36.8, 42.0)

    hip = h.index["pelvis"]
    pelvis_shift = np.zeros((n, 3))
    pelvis_shift[:, 1] = (
        -0.095 * gather
        + 0.045 * takeoff_up
        + 0.055 * bascule_arch
        - 0.110 * land_cushion
    )
    pelvis_shift[:, 2] = (
        -0.045 * gather
        + 0.040 * takeoff_up
        - 0.025 * land_cushion
        + 0.035 * stride_drive
    )
    tr[(hip, "translation")] += h.world_rot(h.parent[hip], tr, n).inv().apply(pelvis_shift)

    pelvis_pitch_up = np.deg2rad(
        4.0 * gather
        + 19.5 * takeoff_up
        + 4.5 * bascule_arch
        - 13.5 * descent_dive
        - 3.5 * land_cushion
        + 3.5 * stride_drive
    )
    set_world("pelvis", rx(-pelvis_pitch_up) * h.world_rot(hip, {}, 1)[0])

    spine_pitch_up = np.deg2rad(
        -3.5 * gather
        + 6.5 * takeoff_up
        - 9.0 * bascule_arch
        - 4.5 * descent_dive
        - 3.0 * land_cushion
        + 2.5 * stride_drive
    )
    for s_name, wf in [("spine_01", 0.32), ("spine_02", 0.38), ("spine_03", 0.30)]:
        idx = h.index[s_name]
        par_rot = h.world_rot(h.parent[idx], tr, n)
        par_bind = h.world_rot(h.parent[idx], {}, 1)[0]
        cur_w = par_rot * par_bind.inv() * h.world_rot(idx, {}, 1)[0]
        set_world(s_name, rx(-spine_pitch_up * wf) * cur_w)

    neck_reach_fwd = np.deg2rad(
        -8.0 * gather
        + 6.0 * takeoff_up
        + 22.5 * bascule_arch
        + 8.0 * descent_dive
        - 9.5 * land_cushion
        + 5.0 * stride_drive
    )
    head_nod_fwd = np.deg2rad(
        -5.0 * gather
        - 10.5 * bascule_arch
        - 8.5 * descent_dive
        + 7.0 * land_cushion
    )
    for b_name, wn, wh in [
        ("neck_01", 0.32, 0.0),
        ("neck_02", 0.36, 0.0),
        ("neck_03", 0.32, 0.25),
        ("head",    0.15, 0.75),
    ]:
        idx = h.index[b_name]
        par_rot = h.world_rot(h.parent[idx], tr, n)
        par_bind = h.world_rot(h.parent[idx], {}, 1)[0]
        cur_w = par_rot * par_bind.inv() * h.world_rot(idx, {}, 1)[0]
        set_world(b_name, rx(neck_reach_fwd * wn + head_nod_fwd * wh) * cur_w)

    for ear_name, sgn in [("ear_L", 1.0), ("ear_R", -1.0)]:
        if ear_name in h.index:
            e_idx = h.index[ear_name]
            par_rot = h.world_rot(h.parent[e_idx], tr, n)
            par_bind = h.world_rot(h.parent[e_idx], {}, 1)[0]
            cur_w = par_rot * par_bind.inv() * h.world_rot(e_idx, {}, 1)[0]
            ear_fwd = np.deg2rad(-12.0 * (takeoff_up + bascule_arch) + 8.0 * land_cushion)
            set_world(ear_name, rz(sgn * np.deg2rad(4.0) * bascule_arch) * rx(ear_fwd) * cur_w)

    # Tail points toward -Z in glTF, so rx(-angle) lifts -Z UPWARD (+Y) into a streaming jump arc!
    tail_lift = np.deg2rad(
        -5.0 * gather
        + 18.0 * takeoff_up
        + 25.0 * bascule_arch
        + 30.0 * descent_dive
        + 8.0 * land_cushion
    )
    for j in range(4):
        t_name = f"tail_0{j+1}"
        if t_name in h.index:
            idx = h.index[t_name]
            par_rot = h.world_rot(h.parent[idx], tr, n)
            par_bind = h.world_rot(h.parent[idx], {}, 1)[0]
            cur_w = par_rot * par_bind.inv() * h.world_rot(idx, {}, 1)[0]
            wf = 0.28 + 0.10 * j
            set_world(t_name, rx(-tail_lift * wf) * cur_w)

    hulls, shoes = build_hoof_hulls(h)
    rms_out = {}

    # A. Forelimbs: snappy knee/carpus fold from f3..f8 through f19 apex, then straight forward-down landing reach f20..f30!
    for toe, t_lift, t_land, tuck_peak_y, reach_z in [
        ("finger_L", 2.2, 30.8, 0.78, 0.42),
        ("finger_R", 3.2, 29.4, 0.72, 0.48),
    ]:
        side = toe[-1]
        rest_shoe = h.world_pos(h.index[toe], ref_tr, 1)[0] + shoes[toe]
        rest_carp = h.world_pos(h.index[f"hand_{side}"], ref_tr, 1)[0]
        sh_pos = h.world_pos(h.index[f"scapula_{side}"], tr, n)

        air = smoothstep(t_lift - 0.7, t_lift + 0.9, f) * (1.0 - smoothstep(t_land - 1.0, t_land + 0.7, f))
        support = 1.0 - air

        fold_env = smoothstep(t_lift, 8.0, f) * (1.0 - smoothstep(19.0, 24.5, f))
        reach_env = smoothstep(18.8, 24.5, f) * (1.0 - smoothstep(t_land - 1.4, t_land + 1.4, f))
        descend_h = 1.0 - smoothstep(19.5, t_land - 0.3, f)
        cushion_back = window_bell(f, t_land, 35.2, 42.2) * (0.15 if toe == "finger_R" else 0.07)

        air_tip_y = 0.008 + tuck_peak_y * fold_env + 0.34 * reach_env * descend_h
        air_tip_z = (
            (sh_pos[:, 2] - 0.04) * fold_env
            + (rest_shoe[2] + reach_z) * reach_env
            + rest_shoe[2] * np.clip(1.0 - fold_env - reach_env, 0.0, 1.0)
        )

        straight_carp_y = 0.48 * sh_pos[:, 1] + 0.52 * air_tip_y + 0.02
        straight_carp_z = 0.46 * sh_pos[:, 2] + 0.54 * air_tip_z + 0.02
        fold_carp_y = sh_pos[:, 1] + 0.08
        fold_carp_z = sh_pos[:, 2] + 0.40

        air_carp_y = fold_carp_y * fold_env + straight_carp_y * (1.0 - fold_env)
        air_carp_z = fold_carp_z * fold_env + straight_carp_z * (1.0 - fold_env)

        tip_y = 0.008 * support + air_tip_y * air
        tip_z = (rest_shoe[2] - cushion_back) * support + air_tip_z * air
        carp_y = (rest_carp[1] - 0.05 * land_cushion) * support + air_carp_y * air
        carp_z = (rest_carp[2] - 0.55 * cushion_back) * support + air_carp_z * air

        rms, _ = solve_jump_limb(
            h, tr, n, toe,
            np.column_stack((gaussian_filter1d(carp_y, 0.75, mode="nearest"), gaussian_filter1d(carp_z, 0.75, mode="nearest"))),
            np.column_stack((gaussian_filter1d(tip_y, 0.65, mode="nearest"), gaussian_filter1d(tip_z, 0.75, mode="nearest"))),
            support, hulls, shoes,
        )
        rms_out[toe] = round(rms, 2)

    # B. Hindlimbs: coil f0..f4 -> full backward push-off f7..f11 -> high bascule tuck f14..f23 -> swing under body & absorb f26..f37!
    for toe, t_push, t_land, tuck_peak_y, push_back_z in [
        ("toe_L", 8.2, 32.8, 0.74, -0.42),
        ("toe_R", 7.5, 31.6, 0.68, -0.37),
    ]:
        side = toe[-1]
        rest_shoe = h.world_pos(h.index[toe], ref_tr, 1)[0] + shoes[toe]
        rest_hock = h.world_pos(h.index[f"foot_{side}"], ref_tr, 1)[0]

        air = smoothstep(t_push - 0.7, t_push + 0.9, f) * (1.0 - smoothstep(t_land - 1.1, t_land + 0.8, f))
        support = 1.0 - air

        push_ext = window_bell(f, 5.2, 9.6, 14.2)
        hind_tuck = smoothstep(10.5, 16.8, f) * (1.0 - smoothstep(23.2, 30.6, f))
        hind_engage = window_bell(f, 25.0, 32.5, 40.0)

        tip_y = 0.008 * support + (0.008 + tuck_peak_y * hind_tuck + 0.22 * push_ext) * air
        tip_z = (
            rest_shoe[2]
            + 0.08 * gather
            + push_back_z * push_ext
            - 0.18 * hind_tuck
            + 0.21 * hind_engage
        )

        hock_y = rest_hock[1] - 0.05 * gather + 0.10 * push_ext + 0.30 * hind_tuck - 0.07 * land_cushion
        hock_z = rest_hock[2] - 0.03 * gather - 0.26 * push_ext - 0.16 * hind_tuck + 0.12 * hind_engage

        rms, _ = solve_jump_limb(
            h, tr, n, toe,
            np.column_stack((gaussian_filter1d(hock_y, 0.75, mode="nearest"), gaussian_filter1d(hock_z, 0.75, mode="nearest"))),
            np.column_stack((gaussian_filter1d(tip_y, 0.65, mode="nearest"), gaussian_filter1d(tip_z, 0.75, mode="nearest"))),
            support, hulls, shoes,
        )
        rms_out[toe] = round(rms, 2)

    export = {(i, k): a for (i, k), a in tr.items() if k == "rotation" or i == hip}
    h.doc["animations"] = []
    h.save_clip("BasculeJumpR54", times, export)
    glb_path = out_dir / "Warhorse_Jump_R54.glb"
    h.write(glb_path)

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

    fl_pos = h.world_pos(h.index["finger_L"], tr, n)
    fr_pos = h.world_pos(h.index["finger_R"], tr, n)
    tl_pos = h.world_pos(h.index["toe_L"], tr, n)
    tr_pos = h.world_pos(h.index["toe_R"], tr, n)
    pv_pos = h.world_pos(h.index["pelvis"], tr, n)
    sp3_pos = h.world_pos(h.index["spine_03"], tr, n)
    trunk_vec = sp3_pos - pv_pos
    trunk_pitch = np.rad2deg(np.arctan2(trunk_vec[:, 1], np.hypot(trunk_vec[:, 0], trunk_vec[:, 2])))

    chains = [
        ("FL", ["scapula_L", "upperarm_L", "forearm_L", "hand_L", "finger_L"]),
        ("FR", ["scapula_R", "upperarm_R", "forearm_R", "hand_R", "finger_R"]),
        ("HL", ["thigh_L", "calf_L", "foot_L", "toe_L"]),
        ("HR", ["thigh_R", "calf_R", "foot_R", "toe_R"]),
    ]
    max_lower_twist = 0.0
    for cname, bchain in chains:
        start = 2 if cname.startswith("F") else 0
        for j in range(start, len(bchain) - 1):
            pi, ci = h.index[bchain[j]], h.index[bchain[j + 1]]
            rel0 = h.world_rot(pi, {}, 1)[0].inv() * h.world_rot(ci, {}, 1)[0]
            Rc0 = h.world_rot(ci, {}, 1)[0]
            rel = h.world_rot(pi, tr, n).inv() * h.world_rot(ci, tr, n)
            rvw = np.rad2deg((Rc0 * (rel0.inv() * rel) * Rc0.inv()).as_rotvec())
            off_plane = float(np.hypot(rvw[:, 1], rvw[:, 2]).max())
            max_lower_twist = max(max_lower_twist, off_plane)

    content = dict(
        source="EquineBasculeJumpR54",
        frames=frames,
        rate=fps,
        duration_s=duration,
        rate_scale=1.0,
        push_frame=8.0,
        apex_frame=19.0,
        contact_frame=30.0,
        dynamic_end_frame=37.0,
        last_frame=45.0,
        takeoff_trunk_pitch_deg=round(float(trunk_pitch[8]), 2),
        apex_trunk_pitch_deg=round(float(trunk_pitch[19]), 2),
        descent_trunk_pitch_deg=round(float(trunk_pitch[26]), 2),
        apex_fl_fr_hoof_cm=[round(float(fl_pos[19, 1] * 100.0), 1), round(float(fr_pos[19, 1] * 100.0), 1)],
        apex_hl_hr_hoof_cm=[round(float(tl_pos[19, 1] * 100.0), 1), round(float(tr_pos[19, 1] * 100.0), 1)],
        landing_pelvis_cushion_cm=round(float((pv_pos[33, 1] - pv_pos[0, 1]) * 100.0), 1),
        max_lower_limb_twist_deg=round(max_lower_twist, 4),
        limb_rms_cm=rms_out,
        bones=bones,
    )
    out_gz = out_dir / "bascule_jump_r54.json.gz"
    with gzip.open(out_gz, "wt", encoding="utf-8") as stream:
        json.dump(content, stream, separators=(",", ":"))
    meta_copy = {k: v for k, v in content.items() if k != "bones"}
    (out_dir / "jump_r54_metrics.json").write_text(json.dumps(meta_copy, indent=2), encoding="utf-8")
    print("[JUMP R54]", json.dumps(meta_copy, indent=2))

    old_glb = Path("D:/FPS3D/FPSGAME/SourceAssets/HillsVillageStable/JumpR13/Warhorse_Jump.glb")
    h_old = make_writable_horse(Horse(old_glb.read_bytes()))
    _, old_tr_ro = h_old.sample(h_old.clips["HurdleJump"], times)
    old_tr = {k: np.array(v, copy=True) for k, v in old_tr_ro.items()}
    for idx in range(len(h_old.nodes)):
        old_tr.setdefault((idx, "translation"), np.repeat(np.array(h_old.local(idx, "translation", {}, 1), copy=True), n, axis=0))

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

    sample_idx = [4, 8, 13, 19, 25, 30, 34, 42]
    def skin_frames(h_obj, motion_tr, push_f, apex_f, contact_f):
        out_v = {}
        for fi in sample_idx:
            air_y = 0.0
            if push_f < fi < contact_f:
                u = (fi - push_f) / (contact_f - push_f)
                air_y = 0.55 * 4.0 * u * (1.0 - u)
            v = np.zeros((len(rest), 3), np.float32)
            for j_s, node in enumerate(skin["joints"]):
                w = np.sum((ji == j_s) * wt, axis=1)
                ids = np.flatnonzero(w > 0)
                Rm = h_obj.world_rot(node, motion_tr, n)[fi].as_matrix()
                pos = h_obj.world_pos(node, motion_tr, n)[fi] + np.array([0.0, air_y, 0.0])
                local = rest[ids] @ inv[j_s, :3, :3].T + inv[j_s, :3, 3]
                v[ids] += (local @ Rm.T + pos) * w[ids, None]
            out_v[fi] = v
        return out_v

    v_old = skin_frames(h_old, old_tr, 9.0, 18.0, 30.0)
    v_new = skin_frames(h, tr, 8.0, 19.0, 30.0)
    cw, ch = 280, 240
    rows_spec = [
        ("OLD JumpR13 (Side)", v_old, 0, 6, 62, 0.90),
        ("NEW R54 Bascule (Side)", v_new, 0, 6, 62, 0.90),
        ("OLD JumpR13 (3/4)", v_old, 38, 10, 62, 0.90),
        ("NEW R54 Bascule (3/4)", v_new, 38, 10, 62, 0.90),
    ]
    sheet = Image.new("RGB", (len(sample_idx) * cw, len(rows_spec) * ch + 34), (24, 26, 28))
    dr = ImageDraw.Draw(sheet)
    dr.text((12, 9), "A_Warhorse_HurdleJump: Old JumpR13 vs New R54 Zero-Twist Bascule & Dynamic Cushion", fill=(238, 232, 214))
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
            d.text((8, 6), f"{rname} f{fi:02d}/45", fill=(18, 24, 22))
            sheet.paste(im, (c_i * cw, 34 + r_i * ch))
    sheet_path = out_dir / "jump_r54_compare.png"
    sheet.save(sheet_path)
    print(f"Saved preview -> {sheet_path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    build_bascule_jump_r54(args.out)
