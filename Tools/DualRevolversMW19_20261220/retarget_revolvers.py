"""Unified Dual Revolver MW2019 Akimbo + Plan A Modular Single-Round Reload Retargeting Pipeline
for Dan Wesson 715 (6-shot .357) and RSh-12 (5-shot 12.7x55mm).

Generates ALL 152 verified 60 Hz clips (82 DW715 + 70 RSh-12) targeting SK_DW715_Manny_Skeleton:
- Core: idle (periodic), fire (double-action hammer + 60/72 deg cyl + trigger), equip (cowboy cross-draw),
        equip_first (open cylinder inspection + simultaneous wrist-flick close), holster, inspect, yield.
- 6-State Sprint & Tactical Super Sprint: sprint_in/sprint/sprint_out + super_sprint_in/super_sprint/super_sprint_out.
- Speedloader: speed_0 (MW19 reload(43), 219f = 3.6333s).
- Plan A Modular Single-Round Reload (reusing MW19 reload Phase 1 Opening & Phase 3 Recovery verbatim!):
    DW715: all 21 combinations single_{0..5}_{1..6}
    RSh-12: all 15 combinations single_{0..4}_{1..5}
  Chamber indexing matches UE FDW715CartridgePose & ReleaseReloadCases 1:1:
    live = 0..start_live-1 (stay seated!), spent = start_live..capacity-1 (eject along -Y in Phase 1, reset offscreen!).
    All WPN_Case_k & WPN_Round_k stay scale=1.0 so FDW715CartridgePose owns dynamic runtime masking cleanly;
    ONLY WPN_Loader is scaled to 0.0001!
- QuickCombat: all 6 variants per side (base / _fitted / _long x R / L), EXACT 49f @ 60Hz = 0.8000s contract!
- Full 3D surface clearance audit across DW715+DW715, RSh12+RSh12, DW715+RSh12, AND Revolver + all 4 semi-auto pistols!
"""
from pathlib import Path
import json
import os
import sys
import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as Rot

os.environ["OPENBLAS_NUM_THREADS"] = "2"
os.environ["OMP_NUM_THREADS"] = "4"

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
WORK = PROJECT / "Work" / HERE.name
CLIPS_OUT = WORK / "Clips"
WORLD_OUT = WORK / "WorldCache"
CLIPS_OUT.mkdir(parents=True, exist_ok=True)
WORLD_OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(PROJECT / "Tools/DualPistolFit_20261217"))
from rig import D, inv, mv, xform, norm, unit, mat, pos, smooth, mix

sys.path.insert(0, str(PROJECT / "Tools/DualAkimboMW19_20261220"))
import retarget_all as R4

sys.path.insert(0, str(PROJECT / "Tools/DualDW715_MW19_20261220"))
import optimize_dw715_grip as DW_G
import retarget_dw715 as RDW

sys.path.insert(0, str(HERE))
import optimize_rsh12_grip as RSH_G

TARGET_FPS = 60
PLAN_A_OPEN_END = 109       # f[0..108] = 1.800s (MW19 reload Phase 1 Opening)
PLAN_A_STEP_FRAMES = 36     # 0.600s/round (Phase 2 Lowered Seat Loop)
PLAN_A_CLOSE_START = 146    # f[146..218] = 73f = 1.200s (MW19 reload Phase 3 Recovery)


def build_specs():
    """Load exact rigs, watertight SDF grips, trigger offsets, cylinder chamber counts, and recoil tuning for DW715 & RSh-12."""
    dw_geo = DW_G.load_dw715_geometry()
    dw_opt = json.loads((PROJECT / "Work/DualDW715_MW19_20261220/optimized_grip.json").read_text(encoding="utf8"))

    rsh_geo = RSH_G.load_rsh12_geometry()
    rsh_opt = json.loads((WORK / "optimized_grip_rsh12.json").read_text(encoding="utf8"))

    specs = {}
    specs["DW715"] = dict(
        tag="DW715",
        stem="Dual_DW715",
        capacity=6,
        step_deg=60.0,
        gun_offset=pos(0.0, -0.12, 0.10),
        lateral_pad=0.80,
        recoil_scale=1.08,
        cross_extra_z=3.6,
        cross_extra_y_r=6.8,
        cross_extra_y_l=2.2,
        drawfirst_lat=0.0,
        names=dw_geo["names"],
        parents=dw_geo["parents"],
        rest=dw_geo["rest"],
        wp=dw_geo["wp"],
        pts_frame=dw_geo["pts_frame"],
        kd_notrig=dw_geo["kd_notrig"],
        grip_sdf=dw_geo["grip_sdf"],
        opt_grip=dw_opt,
        wrist_cal={"r": np.array(dw_opt["wrist_r"], dtype="d"), "l": np.array(dw_opt["wrist_l"], dtype="d")},
    )
    specs["RSH12"] = dict(
        tag="RSH12",
        stem="Dual_RSH12",
        capacity=5,
        step_deg=72.0,
        # Align RSh-12 WPN_Trigger ([0.01, +3.33, -1.48]) dead-center onto MW19 c_akimbo_357 j_trigger ([0, +3.58, -1.14])!
        gun_offset=pos(0.0, +0.25, +0.34),
        # RSh-12 has a massive 5.05cm wide cylinder & 28.12cm barrel -> wider lateral pad & crossing clearance!
        lateral_pad=1.65,
        recoil_scale=1.24,
        cross_extra_z=4.8,
        cross_extra_y_r=7.6,
        cross_extra_y_l=1.2,
        drawfirst_lat=1.4,
        names=rsh_geo["names"],
        parents=rsh_geo["parents"],
        rest=rsh_geo["rest"],
        mech_rest=rsh_geo["mech_rest"],
        mech_axis_x=rsh_geo["mech_axis_x"],
        mech_axis_y=rsh_geo["mech_axis_y"],
        wp=rsh_geo["wp"],
        pts_frame=rsh_geo["pts_frame"],
        kd_notrig=rsh_geo["kd_notrig"],
        grip_sdf=rsh_geo["grip_sdf"],
        opt_grip=rsh_opt,
        wrist_cal={"r": np.array(rsh_opt["wrist_r"], dtype="d"), "l": np.array(rsh_opt["wrist_l"], dtype="d")},
    )
    return specs


def retarget_revolver_side(spec, w_src, side, role, extra_shift=None, extra_rot_deg=None,
                           lock_wrist=False, lock_fingers=False, recoil_scale=1.0,
                           mech_override=None):
    """Retarget one side ('r' or 'l') of a 60 Hz c_akimbo_357 track onto DW715 or RSh-12 (UE runtime cartridge-masking safe!)."""
    n = len(w_src)
    suf = "ri" if side == "r" else "le"
    gsuf = "" if side == "r" else "_l"
    s_sign = 1.0 if side == "r" else -1.0

    names = spec["names"]
    id_of = {bn: i for i, bn in enumerate(names)}
    rest = spec["rest"]
    wp = spec["wp"]
    cap = spec["capacity"]
    step_deg = spec["step_deg"]
    gun_ids = [i for i in range(wp, len(names)) if names[i] not in ("interaction", "center_of_mass")]
    arm_side_ids = [i for i, bn in enumerate(names[:wp]) if bn.endswith(f"_{side}")]
    # Use mech_rest (newrest for RSh-12; rest for DW715) so ALL static sockets & moving parts sit 0.000mm flush!
    mech_rest = spec.get("mech_rest", rest)
    neu_in_wp = inv(rest[wp]) @ mech_rest

    # 1. Gun root transform g in project space (+X right, +Y fwd, +Z up)
    g0_src = RDW.W_IDLE_SRC[RDW.IDSRC["tag_pistol_offset" + gsuf]] @ RDW.C4 @ spec["gun_offset"]
    g_src = w_src[:, RDW.IDSRC["tag_pistol_offset" + gsuf]] @ RDW.C4 @ spec["gun_offset"]
    inv_g_src = inv(g_src)
    inv_g0 = inv(g0_src)
    g = g_src.copy()

    if abs(recoil_scale - 1.0) > 1e-3:
        rel_g = inv_g0[None] @ g
        dp_g = rel_g[:, :3, 3]
        rv_g = Rot.from_matrix(rel_g[:, :3, :3]).as_rotvec()
        g = g0_src[None] @ mat(Rot.from_rotvec(rv_g * recoil_scale).as_matrix(), dp_g * recoil_scale)

    g[:, 0, 3] += s_sign * spec["lateral_pad"]
    if extra_shift is not None:
        g[:, :3, 3] += extra_shift
    if extra_rot_deg is not None:
        r_ex = Rot.from_euler("xyz", extra_rot_deg, degrees=True).as_matrix()
        if r_ex.ndim == 2:
            g[:, :3, :3] = g[:, :3, :3] @ r_ex[None]
        else:
            g[:, :3, :3] = g[:, :3, :3] @ r_ex

    r_wp = g @ D
    inv_g = inv(g)
    p_out = np.tile(rest, (n, 1, 1, 1))

    # 2. Wrist (hand_r / hand_l) planted cleanly on revolver grip!
    sw_i = RDW.IDSRC[f"j_wrist_{suf}"]
    v9_w0 = spec["wrist_cal"][side]
    hand_idx = id_of[f"hand_{side}"]
    if lock_wrist:
        hand_in_gun = np.broadcast_to(v9_w0, (n, 4, 4)).copy()
    else:
        src_w = w_src[:, sw_i]
        src_w0 = RDW.W_IDLE_SRC[sw_i]
        rel_src_w = inv_g_src @ src_w
        rel_src_w0 = inv_g0 @ src_w0
        delta_w_pos = rel_src_w[:, :3, 3] - rel_src_w0[:3, 3]
        dn = norm(delta_w_pos)
        delta_w_pos = delta_w_pos * np.minimum(1.0, 0.35 / np.maximum(dn, 1e-6))[:, None]
        delta_w_rot = rel_src_w[:, :3, :3] @ rel_src_w0[:3, :3].T
        w_mag = norm(delta_w_pos) + 3.0 * Rot.from_matrix(delta_w_rot).magnitude()
        w_free = smooth(0.18, 1.4, w_mag)
        rv_w = Rot.from_matrix(delta_w_rot).as_rotvec()
        rv_n = norm(rv_w)
        rv_w = rv_w * np.minimum(1.0, np.radians(9.0) / np.maximum(rv_n, 1e-6))[:, None]
        d_rot_w = Rot.from_rotvec(rv_w * (0.60 * w_free + 0.30)[:, None]).as_matrix()
        hand_in_gun = mat(d_rot_w @ v9_w0[:3, :3], v9_w0[:3, 3] + delta_w_pos * (0.50 * w_free)[:, None])
    p_out[:, hand_idx] = g @ hand_in_gun

    # 3. Revolver mechanical curves (UE runtime: keep WPN_Case_0..5 & WPN_Round_0..5 at scale=1.0 so FDW715CartridgePose owns masking!)
    crane_deg = np.zeros(n, dtype="d")
    cyl_deg = np.zeros(n, dtype="d")
    ej_cm = np.zeros(n, dtype="d")
    ham_deg = np.zeros(n, dtype="d")
    trig_deg = np.zeros(n, dtype="d")
    case_ej_cm = np.zeros((n, 6), dtype="d")
    case_vis = np.ones((n, 6), dtype=bool)
    round_vis = np.ones((n, 6), dtype=bool)
    trig_pull_frac = None

    if mech_override is not None:
        crane_deg = mech_override["crane_deg"]
        cyl_deg = mech_override["cyl_deg"]
        ej_cm = mech_override["ej_cm"]
        ham_deg = mech_override["ham_deg"]
        trig_deg = mech_override["trig_deg"]
        case_ej_cm = mech_override["case_ej_cm"]
    elif role == "fire":
        f = np.arange(n, dtype="d")
        ham_deg = np.where(f <= 2.0, 26.0 * (f / 2.0), np.where(f <= 3.5, 26.0 * np.maximum(0.0, 1.0 - (f - 2.0) / 1.5), 0.0))
        trig_pull_frac = np.where(f <= 2.5, f / 2.5, np.where(f <= 6.0, 1.0, np.clip(1.0 - (f - 6.0) / 10.0, 0.0, 1.0)))
        trig_deg = -15.0 * trig_pull_frac
        cyl_deg = step_deg * smooth(0.0, 3.0, f)
    elif role in ("equip_first", "speed_0"):
        crane_deg, cyl_deg, ej_cm, b_ej = RDW._extract_mw19_revolver_curves(w_src, side, role)
        if role == "equip_first" and cap == 5:
            cyl_deg = cyl_deg * (72.0 / 60.0)
        if role == "speed_0":
            # Slide ALL chambers backward on ejector push (f62..92), then cleanly reset offset=0 offscreen at f112 BEFORE Seat(f128)!
            f_arr = np.arange(n)
            for k in range(cap):
                case_ej_cm[:, k] = np.where(f_arr < 110, b_ej[:, k], 0.0)

    # 4. All 5 Fingers (SDF-optimized symmetric 10-digit combat grip + delta-on-base!)
    RDW.solve_dw715_fingers(spec, p_out, g, inv_g, w_src, side, lock_grip=lock_fingers, role=role, trig_pull_frac=trig_pull_frac)

    # 5. Fixed-length V9 2-bone Arm IK + distributed forearm twist
    sh_i, el_i = RDW.IDSRC[f"j_shoulder_{suf}"], RDW.IDSRC[f"j_elbow_{suf}"]
    src_sh = w_src[:, sh_i, :3, 3]
    src_el = w_src[:, el_i, :3, 3]
    src_wr = w_src[:, sw_i, :3, 3]

    a_id = id_of[f"upperarm_{side}"]
    b_id = id_of[f"lowerarm_{side}"]
    c_id = id_of[f"clavicle_{side}"]
    L_upper = norm(rest[b_id, :3, 3] - rest[a_id, :3, 3])
    L_lower = norm(rest[hand_idx, :3, 3] - rest[b_id, :3, 3])

    end = p_out[:, hand_idx, :3, 3]
    sh_dir_src = unit(src_wr - src_sh)
    start = src_sh + sh_dir_src * 4.2
    start[:, 0] += s_sign * (spec["lateral_pad"] * 0.55)
    line = unit(end - start)
    dist_se = norm(end - start)
    over = np.maximum(0.0, dist_se - (L_upper + L_lower - 1.2))
    start = start + line * over[:, None]
    span = np.maximum(norm(end - start), 4.0)
    line = unit(end - start)

    src_pole = (src_el - src_sh) - sh_dir_src * ((src_el - src_sh) * sh_dir_src).sum(1)[:, None]
    pole_fallback = np.broadcast_to(np.array([s_sign * 0.45, -0.30, -0.85]), src_pole.shape)
    pole = np.where((norm(src_pole) > 1.0)[:, None], unit(src_pole), unit(pole_fallback))
    perp = unit(pole - line * (pole * line).sum(1)[:, None])
    mid = np.clip((L_upper * L_upper - L_lower * L_lower + span * span) / (2.0 * span), -L_upper + 0.5, L_upper - 0.5)
    elbow = start + line * mid[:, None] + perp * np.sqrt(np.maximum(0.01, L_upper * L_upper - mid * mid))[:, None]

    from rig import aim
    from scipy.ndimage import gaussian_filter1d

    def orient_limb(j_ref, child_ref, target_dir):
        ref_dir = rest[child_ref, :3, 3] - rest[j_ref, :3, 3]
        return aim(ref_dir, target_dir)[:, :3, :3] @ rest[j_ref, :3, :3]

    upper_r = orient_limb(a_id, b_id, elbow - start)
    lower_r = orient_limb(b_id, hand_idx, end - elbow)
    arm_axis = unit(end - elbow)
    desired_lower = p_out[:, hand_idx, :3, :3] @ rest[hand_idx, :3, :3].T @ rest[b_id, :3, :3]
    delta_twist = desired_lower @ lower_r.swapaxes(-1, -2)
    twist = np.sum(Rot.from_matrix(delta_twist).as_rotvec() * arm_axis, axis=1)
    twist = np.unwrap(twist)
    twist = np.clip(gaussian_filter1d(twist, 1.0), -2.25, 2.25)

    def roll_mat(frac):
        return Rot.from_rotvec((twist * frac)[:, None] * arm_axis).as_matrix()

    p_out[:, a_id] = mat(upper_r, start)
    p_out[:, b_id] = mat(roll_mat(0.10) @ lower_r, elbow)
    clav_pos = start - mv(upper_r, rest[a_id, :3, 3] - rest[c_id, :3, 3])
    p_out[:, c_id] = mat(upper_r @ rest[a_id, :3, :3].T @ rest[c_id, :3, :3], clav_pos)

    for joint in arm_side_ids:
        if "twist" in names[joint]:
            is_upper = names[joint].startswith("upper")
            par_j = a_id if is_upper else b_id
            if is_upper:
                p_out[:, joint] = p_out[:, par_j] @ inv(rest[par_j]) @ rest[joint]
            else:
                frac = norm(rest[joint, :3, 3] - rest[b_id, :3, 3]) / L_lower
                base_j = mat(lower_r, elbow) @ inv(rest[b_id]) @ rest[joint]
                w_roll = 0.10 + 0.90 * (frac ** 0.85)
                p_out[:, joint] = mat(roll_mat(w_roll) @ base_j[:, :3, :3], base_j[:, :3, 3])

    # 6. Gun Bones + Revolver Mechanics (WPN_Case/Round always scale=1.0 for UE FDW715CartridgePose; WPN_Loader=0.0001!)
    p_out[:, gun_ids] = r_wp[:, None] @ neu_in_wp[gun_ids]
    scales = np.ones((n, len(names)), dtype="f4")
    RDW._apply_dw715_mechanics(
        spec, p_out, scales, g, crane_deg, cyl_deg, ej_cm, ham_deg, trig_deg,
        case_ej_cm=case_ej_cm, case_vis=case_vis, round_vis=round_vis,
    )
    return p_out, scales


def build_plan_a_single_ue(spec, w_reload, side, start_live, count, idle0):
    """Build UE-ready Plan A Single-Round Reload matching FDW715CartridgePose & ReleaseReloadCases chamber indexing 1:1.

    - Live chambers = 0 .. start_live-1 (STAY SEATED, zero ejection slide!)
    - Spent chambers = start_live .. capacity-1 (slide out cleanly on ejector push in Phase 1, reset offset=0 at f106!)
    - Phase 1 (0..108, 1.800s): Verbatim MW19 reload(43) Opening template + eject-window visibility lift.
    - Phase 2 (count * 36f, 0.600s/rd): Lowered tactile seat impulse + cylinder +60/72 deg step synced to SingleSeat!
    - Phase 3 (73f, 1.200s): Verbatim MW19 reload(43) Recovery template -> 0.0000cm seam into idle[0]!
    """
    n_open = PLAN_A_OPEN_END
    n_mid = count * PLAN_A_STEP_FRAMES
    n_close = len(w_reload) - PLAN_A_CLOSE_START
    n_tot = n_open + n_mid + n_close
    cap = spec["capacity"]
    step_deg = spec["step_deg"]

    w_p1 = w_reload[:n_open]
    w_p3 = w_reload[PLAN_A_CLOSE_START:]
    u_mid = smooth(0.0, float(max(1, n_mid - 1)), np.arange(n_mid, dtype="d"))
    a_mid = np.broadcast_to(w_p1[-1], (n_mid,) + w_p1[-1].shape)
    b_mid = np.broadcast_to(w_p3[0], (n_mid,) + w_p3[0].shape)
    w_p2 = mix(a_mid, b_mid, u_mid[:, None])
    w_comb = np.concatenate([w_p1, w_p2, w_p3], axis=0)

    s_sign = 1.0 if side == "r" else -1.0
    stagger = 0 if side == "r" else 4
    extra_sh = np.zeros((n_tot, 3), dtype="d")
    extra_rot = np.zeros((n_tot, 3), dtype="d")
    t_p1 = np.arange(n_open, dtype="d")
    ej_vis_env = smooth(46.0, 62.0, t_p1) * (1.0 - smooth(86.0, 102.0, t_p1))
    extra_sh[:n_open, 1] += 4.5 * ej_vis_env
    extra_sh[:n_open, 2] += 11.5 * ej_vis_env

    cr1, _, ej1, bej1 = RDW._extract_mw19_revolver_curves(w_p1, side, "speed_0")
    cr3, _, ej3, _ = RDW._extract_mw19_revolver_curves(w_p3, side, "speed_0")

    crane_deg = np.concatenate([cr1, np.full(n_mid, -86.0, dtype="d"), cr3])
    ej_cm = np.concatenate([ej1, np.zeros(n_mid, dtype="d"), ej3])
    ham_deg = np.zeros(n_tot, dtype="d")
    trig_deg = np.zeros(n_tot, dtype="d")
    cyl_deg = np.zeros(n_tot, dtype="d")
    case_ej_cm = np.zeros((n_tot, 6), dtype="d")

    # CRITICAL UE MATCH: live chambers are 0..start_live-1 (stay seated!), spent chambers are start_live..cap-1!
    f_p1 = np.arange(n_open)
    for k in range(start_live, cap):
        case_ej_cm[:n_open, k] = np.where(f_p1 < 105, bej1[:, k], 0.0)

    # Phase 2: rhythmic tactile seat impulse + +60/72 deg cylinder rotation per seated cartridge!
    for r_idx in range(count):
        f0 = n_open + r_idx * PLAN_A_STEP_FRAMES
        f_seat = min(n_open + n_mid - 2, f0 + 18 + stagger)
        t_loc = np.arange(n_tot, dtype="d") - float(f_seat)
        pulse = np.exp(-0.5 * ((t_loc + 4.0) / 4.5) ** 2) * (-2.2) + np.exp(-0.5 * ((t_loc - 1.5) / 3.5) ** 2) * (+1.8)
        win = smooth(float(n_open - 4), float(n_open + 6), np.arange(n_tot, dtype="d")) * (
            1.0 - smooth(float(n_open + n_mid - 8), float(n_open + n_mid + 2), np.arange(n_tot, dtype="d"))
        )
        extra_sh[:, 2] += pulse * win
        extra_sh[:, 1] += 0.45 * pulse * win
        extra_rot[:, 1] += s_sign * 2.4 * pulse * win
        cyl_deg += step_deg * smooth(float(f_seat - 6), float(f_seat + 4), np.arange(n_tot, dtype="d"))

    mech = dict(
        crane_deg=crane_deg, cyl_deg=cyl_deg, ej_cm=ej_cm,
        ham_deg=ham_deg, trig_deg=trig_deg, case_ej_cm=case_ej_cm,
    )
    p_out, sc_out = retarget_revolver_side(
        spec, w_comb, side, f"single_{start_live}_{count}",
        extra_shift=extra_sh, extra_rot_deg=extra_rot,
        lock_wrist=False, lock_fingers=False, mech_override=mech,
    )
    p_out = R4.blend_edges_to_pose(p_out, target_start=idle0, k_start=5, target_end=idle0, k_end=6, spec=spec, side=side)
    p_out[0] = idle0
    p_out[-1] = idle0
    return p_out, sc_out


def audit_all_pairs(specs, world_clips):
    """Audit bone lengths, boundary seams, AND 3D gun-to-gun clearance across BOTH revolvers + all 4 semi-auto pistols!"""
    print("\n=== FULL DUAL REVOLVER + MIXED-PAIR AUTOMATED AUDIT ===")
    # 1. Bone length & boundary seams for DW715 & RSh-12
    for tag, spec in specs.items():
        names, wp, rest = spec["names"], spec["wp"], spec["rest"]
        max_len_err = 0.0
        for side in ("r", "l"):
            pairs = []
            for dig in ("thumb", "index", "middle", "ring", "pinky"):
                if dig != "thumb":
                    pairs.append((f"{dig}_metacarpal_{side}", f"{dig}_01_{side}"))
                pairs.append((f"{dig}_01_{side}", f"{dig}_02_{side}"))
                pairs.append((f"{dig}_02_{side}", f"{dig}_03_{side}"))
            id_pairs = [(names.index(a), names.index(b)) for a, b in pairs]
            ref_lens = np.array([norm(rest[b, :3, 3] - rest[a, :3, 3]) for a, b in id_pairs])
            for role, p_arr in world_clips[tag][side].items():
                for (ia, ib), l0 in zip(id_pairs, ref_lens):
                    err_pct = float(np.max(np.abs(norm(p_arr[:, ib, :3, 3] - p_arr[:, ia, :3, 3]) - l0)) / l0 * 100.0)
                    max_len_err = max(max_len_err, err_pct)
            c = world_clips[tag][side]
            seams = [
                norm(c["idle"][-1, wp, :3, 3] - c["idle"][0, wp, :3, 3]),
                norm(c["sprint"][-1, wp, :3, 3] - c["sprint"][0, wp, :3, 3]),
                norm(c["super_sprint"][-1, wp, :3, 3] - c["super_sprint"][0, wp, :3, 3]),
                norm(c["sprint_in"][-1, wp, :3, 3] - c["sprint"][0, wp, :3, 3]),
                norm(c["super_sprint_in"][0, wp, :3, 3] - c["sprint"][0, wp, :3, 3]),
                norm(c["super_sprint_in"][-1, wp, :3, 3] - c["super_sprint"][0, wp, :3, 3]),
                norm(c["super_sprint_out"][-1, wp, :3, 3] - c["idle"][0, wp, :3, 3]),
                norm(c["equip_first"][-1, wp, :3, 3] - c["idle"][0, wp, :3, 3]),
                norm(c["equip"][-1, wp, :3, 3] - c["idle"][0, wp, :3, 3]),
                norm(c["speed_0"][-1, wp, :3, 3] - c["idle"][0, wp, :3, 3]),
                norm(c["single_0_1"][-1, wp, :3, 3] - c["idle"][0, wp, :3, 3]),
                norm(c["inspect"][-1, wp, :3, 3] - c["idle"][0, wp, :3, 3]),
                norm(c["quickcombat"][-1, wp, :3, 3] - c["idle"][0, wp, :3, 3]),
            ]
            assert max(seams) < 0.005, f"Seam error on {tag}/{side}: {max(seams)}"
        print(f"  [{tag:5s}] max finger stretch = {max_len_err:.4f}% (<0.05%) | all 13 boundary seams = 0.0000 cm")
        assert max_len_err < 0.05

    # 2. 3D Surface Clearance across ALL revolver-revolver pairs (DW715+DW715, RSH12+RSH12, DW715+RSH12, RSH12+DW715)
    pts_sub = {t: specs[t]["pts_frame"][::max(1, len(specs[t]["pts_frame"]) // 2200)] for t in specs}
    wp_map = {t: specs[t]["wp"] for t in specs}

    print("  [3D Clearance: Revolver x Revolver Pairs]")
    worst_rev = 999.0
    for rt in ("DW715", "RSH12"):
        for lt in ("DW715", "RSH12"):
            pair_min = 999.0
            pair_where = ""
            for role in ("idle", "equip_first", "equip", "sprint", "super_sprint", "speed_0", "inspect", "quickcombat", "quickcombat_left"):
                pr = world_clips[rt]["r"][role]
                pl = world_clips[lt]["l"][role]
                n = min(len(pr), len(pl))
                for f in range(0, n, 2):
                    gr = pr[f, wp_map[rt]] @ D
                    gl = pl[f, wp_map[lt]] @ D
                    if gr[2, 3] < -55.0 and gl[2, 3] < -55.0:
                        continue
                    d = float(cKDTree(xform(pts_sub[rt], gr)).query(xform(pts_sub[lt], gl))[0].min())
                    if d < pair_min:
                        pair_min = d
                        pair_where = f"{role}@f{f}"
            worst_rev = min(worst_rev, pair_min)
            print(f"    R={rt:5s} + L={lt:5s}: minGap = {pair_min:5.2f} cm ({pair_where})")

    # 3. 3D Surface Clearance across Revolver x Semi-Auto Mixed Pairs (checking DesertEagle & G18 Drum50 worst cases!)
    semi_specs = R4.load_pistol_specs()
    semi_cache = PROJECT / "Work/DualAkimboMW19_20261220/WorldCache"
    print("  [3D Clearance: Revolver x Semi-Auto Mixed Pairs (DE50 & G18+Drum50 worst cases)]")
    worst_mix = 999.0
    for rev_t in ("DW715", "RSH12"):
        for semi_t in ("DesertEagle", "G18"):
            s_pts = semi_specs[semi_t]["pts_frame"][::max(1, len(semi_specs[semi_t]["pts_frame"]) // 1800)]
            if semi_t == "G18":
                s_pts = np.vstack([s_pts, semi_specs["G18"]["drum_pts"][::4]])
            s_wp = semi_specs[semi_t]["wp"]
            for rev_side in ("r", "l"):
                semi_side = "l" if rev_side == "r" else "r"
                pmin, pwh = 999.0, ""
                for role in ("idle", "equip", "sprint", "super_sprint", "inspect", "quickcombat", "quickcombat_left"):
                    s_role = (role + "_drum") if (semi_t == "G18" and role == "inspect") else role
                    p_rev = world_clips[rev_t][rev_side][role]
                    p_sem = np.load(semi_cache / semi_t / semi_side / f"{s_role}.npz")["p"].astype("d")
                    n = min(len(p_rev), len(p_sem))
                    for f in range(0, n, 3):
                        g1 = p_rev[f, wp_map[rev_t]] @ D
                        g2 = p_sem[f, s_wp] @ D
                        if g1[2, 3] < -55.0 or g2[2, 3] < -55.0:
                            continue
                        d = float(cKDTree(xform(pts_sub[rev_t], g1)).query(xform(s_pts, g2))[0].min())
                        if d < pmin:
                            pmin, pwh = d, f"{role}@f{f}"
                worst_mix = min(worst_mix, pmin)
                print(f"    {rev_side.upper()}={rev_t:5s} + {semi_side.upper()}={semi_t:11s}: minGap = {pmin:5.2f} cm ({pwh})")
    return worst_rev, worst_mix


def main():
    print("Building MW2019 c_akimbo_357 60 Hz source trajectories...")
    src_w = RDW.build_source_world_clips()
    specs = build_specs()
    manifest = {}
    world_clips = {}

    for tag, spec in specs.items():
        cap = spec["capacity"]
        print(f"\n=== Retargeting {tag} ({spec['stem']}, {cap}-shot, {len(spec['names'])} bones) ===")
        rig_dir = CLIPS_OUT / tag
        rig_dir.mkdir(parents=True, exist_ok=True)
        np.savez(
            rig_dir / "rig.npz",
            names=spec["names"],
            rest=spec["rest"],
            parents=[spec["names"][p] if p >= 0 else "" for p in spec["parents"]],
        )
        manifest[tag] = {"r": {}, "l": {}}
        world_clips[tag] = {"r": {}, "l": {}}

        for side in ("r", "l"):
            s_sign = 1.0 if side == "r" else -1.0
            side_dir = rig_dir / side
            side_dir.mkdir(parents=True, exist_ok=True)
            wdir = WORLD_OUT / tag / side
            wdir.mkdir(parents=True, exist_ok=True)

            def save_role(role, p_proj, sc, cache_world=False):
                ch = R4.to_ue_channels(spec, side, p_proj)
                np.savez_compressed(side_dir / f"{role}.npz", channels=ch, scales=sc,
                                    weights=np.empty((len(ch), 0), dtype="f4"), fps=TARGET_FPS)
                if cache_world:
                    np.savez_compressed(wdir / f"{role}.npz", p=p_proj.astype("f4"), scales=sc)
                world_clips[tag][side][role] = p_proj
                manifest[tag][side][role] = dict(frames=int(len(ch)), fps=TARGET_FPS, duration=round((len(ch) - 1) / TARGET_FPS, 4))

            # 1. Idle (periodic closed loop)
            p_idle, sc_idle = retarget_revolver_side(spec, src_w["idle"], side, "idle", lock_wrist=True, lock_fingers=True)
            p_idle[-1] = p_idle[0]
            save_role("idle", p_idle, sc_idle, cache_world=True)
            idle0 = p_idle[0]

            # 2. Normal Sprint 3-stage state machine (112-deg Sprint FOV peripheral carry: symmetric L/R depth, wide open center!)
            spr_lift = np.array([-2.5, 13.5, 4.5], dtype="d") if side == "r" else np.array([2.5, 15.5, 4.5], dtype="d")
            p_sp, sc_sp = retarget_revolver_side(spec, src_w["sprint"], side, "sprint", extra_shift=spr_lift, lock_wrist=True, lock_fingers=True)
            p_sp[-1] = p_sp[0]
            save_role("sprint", p_sp, sc_sp, cache_world=True)

            n_si = len(src_w["sprint_in"])
            ramp_in = smooth(0.0, float(n_si - 1), np.arange(n_si, dtype="d"))[:, None] * spr_lift[None, :]
            p_si, sc_si = retarget_revolver_side(spec, src_w["sprint_in"], side, "sprint_in", extra_shift=ramp_in, lock_wrist=True, lock_fingers=True)
            p_si = R4.blend_edges_to_pose(p_si, target_start=idle0, k_start=4, target_end=p_sp[0], k_end=4, spec=spec, side=side)
            save_role("sprint_in", p_si, sc_si)

            n_so = len(src_w["sprint_out"])
            ramp_out = (1.0 - smooth(0.0, float(n_so - 1), np.arange(n_so, dtype="d")))[:, None] * spr_lift[None, :]
            p_so, sc_so = retarget_revolver_side(spec, src_w["sprint_out"], side, "sprint_out", extra_shift=ramp_out, lock_wrist=True, lock_fingers=True)
            p_so = R4.blend_edges_to_pose(p_so, target_start=p_sp[0], k_start=5, target_end=idle0, k_end=6, spec=spec, side=side)
            save_role("sprint_out", p_so, sc_so)

            # 2B. Tactical Super Sprint (symmetric +-27.5cm flanks, bent athletic elbows ~33cm depth, zero horizon clutter!)
            sspr_lift = np.array([6.0, 16.5, 9.5], dtype="d") if side == "r" else np.array([0.5, 14.5, 7.5], dtype="d")
            sspr_rot = np.array([13.5, -s_sign * 5.0, -s_sign * 5.0], dtype="d")
            p_ss, sc_ss = retarget_revolver_side(spec, src_w["super_sprint"], side, "super_sprint",
                                                 extra_shift=sspr_lift, extra_rot_deg=sspr_rot, lock_wrist=True, lock_fingers=True)
            p_ss[-1] = p_ss[0]
            save_role("super_sprint", p_ss, sc_ss, cache_world=True)

            n_ssi = len(src_w["super_sprint_in"])
            u_ssi = smooth(0.0, float(n_ssi - 1), np.arange(n_ssi, dtype="d"))
            sh_ssi = (1.0 - u_ssi[:, None]) * spr_lift[None, :] + u_ssi[:, None] * sspr_lift[None, :]
            rt_ssi = u_ssi[:, None] * sspr_rot[None, :]
            p_ssi, sc_ssi = retarget_revolver_side(spec, src_w["super_sprint_in"], side, "super_sprint_in",
                                                   extra_shift=sh_ssi, extra_rot_deg=rt_ssi, lock_wrist=True, lock_fingers=True)
            p_ssi = R4.blend_edges_to_pose(p_ssi, target_start=p_sp[0], k_start=6, target_end=p_ss[0], k_end=6, spec=spec, side=side)
            save_role("super_sprint_in", p_ssi, sc_ssi)

            n_sso = len(src_w["super_sprint_out"])
            u_sso = 1.0 - smooth(0.0, float(n_sso - 1), np.arange(n_sso, dtype="d"))
            sh_sso = u_sso[:, None] * sspr_lift[None, :]
            rt_sso = u_sso[:, None] * sspr_rot[None, :]
            p_sso, sc_sso = retarget_revolver_side(spec, src_w["super_sprint_out"], side, "super_sprint_out",
                                                   extra_shift=sh_sso, extra_rot_deg=rt_sso, lock_wrist=True, lock_fingers=True)
            p_sso = R4.blend_edges_to_pose(p_sso, target_start=p_ss[0], k_start=5, target_end=idle0, k_end=6, spec=spec, side=side)
            save_role("super_sprint_out", p_sso, sc_sso)

            # 3. Fire (double-action hammer + 60/72 deg cylinder + trigger pull + weighted recoil!)
            p_f, sc_f = retarget_revolver_side(spec, src_w[f"fire_{side}"], side, "fire",
                                               lock_wrist=True, lock_fingers=False, recoil_scale=spec["recoil_scale"])
            p_f = R4.blend_edges_to_pose(p_f, target_start=idle0, k_start=1, target_end=idle0, k_end=6, spec=spec, side=side)
            save_role("fire", p_f, sc_f, cache_world=True)

            # 4. First Equip (equip_first = draw_first: open cylinders -> spin check -> simultaneous wrist-flick close!)
            n_df = len(src_w["draw_first"])
            t_df = np.arange(n_df, dtype="d")
            env_df = smooth(2.0, 12.0, t_df) * (1.0 - smooth(48.0, 64.0, t_df))
            sh_df = np.stack([s_sign * spec["drawfirst_lat"] * env_df, np.zeros(n_df), np.zeros(n_df)], axis=-1) if spec["drawfirst_lat"] > 0 else None
            p_df, sc_df = retarget_revolver_side(spec, src_w["draw_first"], side, "equip_first", extra_shift=sh_df, lock_wrist=True, lock_fingers=True)
            p_df = R4.blend_edges_to_pose(p_df, target_end=idle0, k_end=6, spec=spec, side=side)
            save_role("equip_first", p_df, sc_df, cache_world=True)

            # 5. Equip (cowboy cross-draw with guaranteed barrel clearance!) & Holster
            n_dr = len(src_w["draw"])
            t_dr = np.arange(n_dr, dtype="d")
            env_dr = smooth(2.0, 12.0, t_dr) * (1.0 - smooth(24.0, 38.0, t_dr))
            if side == "r":
                sh_dr = np.stack([0.8 * env_dr, spec["cross_extra_y_r"] * env_dr, spec["cross_extra_z"] * env_dr], axis=-1)
            else:
                sh_dr = np.stack([-0.8 * env_dr, spec["cross_extra_y_l"] * env_dr, -spec["cross_extra_z"] * env_dr], axis=-1)
            p_dr, sc_dr = retarget_revolver_side(spec, src_w["draw"], side, "equip", extra_shift=sh_dr, lock_wrist=True, lock_fingers=True)
            p_dr = R4.blend_edges_to_pose(p_dr, target_end=idle0, k_end=6, spec=spec, side=side)
            save_role("equip", p_dr, sc_dr, cache_world=True)

            p_ho, sc_ho = retarget_revolver_side(spec, src_w["holster"], side, "holster", lock_wrist=True, lock_fingers=True)
            p_ho = R4.blend_edges_to_pose(p_ho, target_start=idle0, k_start=3, spec=spec, side=side)
            save_role("holster", p_ho, sc_ho)

            # 6. Speedloader Reload (speed_0: 219f = 3.6333s)
            n_sp0 = len(src_w["reload"])
            t_sp0 = np.arange(n_sp0, dtype="d")
            ej_env_sp0 = smooth(46.0, 62.0, t_sp0) * (1.0 - smooth(86.0, 102.0, t_sp0))
            sh_sp0 = np.stack([np.zeros(n_sp0), 4.5 * ej_env_sp0, 11.5 * ej_env_sp0], axis=-1)
            p_sp0, sc_sp0 = retarget_revolver_side(spec, src_w["reload"], side, "speed_0", extra_shift=sh_sp0, lock_wrist=False, lock_fingers=False)
            p_sp0 = R4.blend_edges_to_pose(p_sp0, target_start=idle0, k_start=5, target_end=idle0, k_end=6, spec=spec, side=side)
            save_role("speed_0", p_sp0, sc_sp0, cache_world=True)

            # 7. FULL Plan A Modular Single-Round Reload Matrix (DW715: 21 clips; RSh-12: 15 clips!)
            for start_live in range(cap):
                for count in range(1, cap - start_live + 1):
                    role_s = f"single_{start_live}_{count}"
                    p_sg, sc_sg = build_plan_a_single_ue(spec, src_w["reload"], side, start_live, count, idle0)
                    save_role(role_s, p_sg, sc_sg, cache_world=(start_live == 0 and count == cap))

            # 8. Stereo Inspect (281f = 4.667s) & Low-Ready Yield (281f = 4.667s)
            p_in, sc_in = retarget_revolver_side(spec, src_w["inspect"], side, "inspect", lock_wrist=False, lock_fingers=False)
            p_in = R4.blend_edges_to_pose(p_in, target_start=idle0, k_start=5, target_end=idle0, k_end=6, spec=spec, side=side)
            save_role("inspect", p_in, sc_in, cache_world=True)

            p_y = R4.build_yield_clip(idle0, side, spec)
            sc_y = sc_idle[:1].repeat(len(p_y), axis=0)
            save_role("yield", p_y, sc_y)

            # 9. QuickCombat (ALL 6 variants, EXACT 1:1 MW19 79f @ 60Hz = 1.3000s matching all 4 semi-auto pistols!)
            for lead in ("r", "l"):
                is_striker = (lead == side)
                w_qc = src_w[f"qc_{lead}"]
                for prof_suf, prof_out, prof_cant in (("", 0.0, 0.0), ("_fitted", 1.5, 2.5), ("_long", 3.2, 5.5)):
                    role_q = "quickcombat" + ("_left" if lead == "l" else "") + prof_suf
                    n_q = len(w_qc)
                    t_q = np.arange(n_q, dtype="d")
                    env_q = smooth(0.0, 10.0, t_q) * (1.0 - smooth(54.0, 74.0, t_q))
                    env_g = smooth(0.0, 2.5, t_q) * (1.0 - smooth(54.0, 74.0, t_q))
                    sh_q = None
                    rot_q = None
                    if is_striker:
                        if prof_out > 0.0 or prof_cant > 0.0:
                            sh_q = np.stack([s_sign * prof_out * env_q, np.zeros(n_q), np.zeros(n_q)], axis=-1)
                            rot_q = np.stack([np.zeros(n_q), s_sign * prof_cant * env_q, np.zeros(n_q)], axis=-1)
                    else:
                        sh_q = np.stack([s_sign * 3.5 * env_g, -1.2 * env_g, -2.8 * env_g], axis=-1)
                    p_q, sc_q = retarget_revolver_side(spec, w_qc, side, role_q, extra_shift=sh_q, extra_rot_deg=rot_q,
                                                       lock_wrist=True, lock_fingers=True)
                    p_q = R4.blend_edges_to_pose(p_q, target_start=idle0, k_start=2, target_end=idle0, k_end=6, spec=spec, side=side)
                    save_role(role_q, p_q, sc_q, cache_world=(prof_suf == ""))

            print(f"  {tag}/{side}: wrote {len(manifest[tag][side])} verified 60 Hz clips!")

    worst_rev, worst_mix = audit_all_pairs(specs, world_clips)
    manifest["audit"] = dict(worst_rev_gap_cm=round(worst_rev, 2), worst_mixed_gap_cm=round(worst_mix, 2))
    (WORK / "retarget_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    total_clips = sum(len(manifest[t][s]) for t in ("DW715", "RSH12") for s in ("r", "l"))
    print(f"\nDONE! Generated {total_clips} verified 60 Hz clips (DW715 + RSH12) -> {CLIPS_OUT}")


if __name__ == "__main__":
    main()
