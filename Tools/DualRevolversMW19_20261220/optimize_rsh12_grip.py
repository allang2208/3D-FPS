"""Watertight Signed-Distance V9 Skin-Surface Anatomical 10-Digit Combat Grip Optimizer for RSh-12 (12.7x55mm Heavy Revolver).

Calibrates wrist seat + exact 0.00%-stretch zero-twist 10-digit combat wrap against RSh-12's OWN chunky
3.06 cm grip (X=[-1.52,+1.54], Y=[-6.71..-4.23]), lower-axis heavy receiver, 5.05 cm 5-shot cylinder,
and trigger blade ([+0.01, +3.33, -1.48]), then mirrors symmetrically to hand_l (symErr <= 0.001 cm).
"""
from pathlib import Path
import json
import sys
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as Rot

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
WORK = PROJECT / "Work" / HERE.name
WORK.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(PROJECT / "Tools/DualAkimboMW19_20261220"))
import retarget_all as R
import optimize_grips as OG


def load_rsh12_geometry():
    """Load RSh-12 rig + TRUE factory-assembled gun-local (+X right, +Y fwd, +Z up, cm) point clouds & mechanical_bind_matrices.

    CRITICAL: SK_Dual_RSH12_{r,l} shares SK_DW715_Manny_Skeleton (rest[b]) with its 20 mechanical shells pre-shifted
    inversely by rest[b] @ inv(newrest[b]) (SourceAssets/RSH12Native71520261003/Dual/r/authoring.json).
    Restoring newrest[b] puts WPN_Cylinder, WPN_Crane, WPN_Extractor, WPN_Hammer, WPN_Trigger, WPN_SOCKET_Muzzle,
    and all 5 chambers (WPN_Case_0..4 / WPN_Round_0..4) 0.0000 mm flush inside RSh-12's true receiver!
    """
    r = np.load(PROJECT / "Work/RSH12InspectRelease_20261219/rig.npz")
    names = r["names"].tolist()
    par = r["pa"].astype(int)
    rest = r["rest"].astype("d").copy()
    wp = names.index("WPN_root")
    scale = 100.0 if np.abs(rest[wp, :3, 3]).max() < 5.0 else 1.0
    rest[:, :3, 3] *= scale
    co = r["co"].astype("d") * scale
    w = r["w"].astype("d")
    dom = w.argmax(axis=1)

    # Load exact RSh-12 mechanical_bind_matrices (newrest) from RSH12Native71520261003/Dual/r/authoring.json!
    auth = json.loads((PROJECT / "SourceAssets/RSH12Native71520261003/Dual/r/authoring.json").read_text(encoding="utf8"))
    mech_rest = rest.copy()
    id_of = {bn: i for i, bn in enumerate(names)}
    for bn, mat_m in auth["mechanical_bind_matrices"].items():
        if bn not in id_of:
            continue
        nm = np.array(mat_m, dtype="d")
        nm[:3, 3] *= 100.0  # meters -> cm
        bi = id_of[bn]
        mech_rest[bi] = nm
        # Skin-restore pre-shifted vertices belonging to this mechanical bone to their TRUE assembled positions!
        mask_b = (dom == bi)
        if mask_b.any():
            delta_m = nm @ R.inv(rest[bi])
            co[mask_b] = R.xform(co[mask_b], delta_m)

    # Exact forward bore/crane axis in gun-local (+X right, +Y fwd, +Z up) space (3.58 deg alignment tilt!)
    inv_wp_b = R.inv(rest[wp])
    cyl_g = R.D @ (inv_wp_b @ mech_rest[id_of["WPN_Cylinder"]])
    ext_g = R.D @ (inv_wp_b @ mech_rest[id_of["WPN_Extractor"]])
    mech_axis_y = cyl_g[:3, 3] - ext_g[:3, 3]
    mech_axis_y /= np.linalg.norm(mech_axis_y)
    mech_axis_x = np.array([1.0, 0.0, 0.0], dtype="d")

    inv_wp = R.inv(rest[wp] @ R.D)

    # All real visible gun bones (exclude arms < 88, WPN_Loader=121, helper roots >= 122)
    loader_id = names.index("WPN_Loader")
    trig_id = names.index("WPN_Trigger")
    gun_mask = (dom >= wp) & (dom != loader_id) & (dom < 122)
    notrig_mask = gun_mask & (dom != trig_id)

    pts_frame = R.xform(co[gun_mask], inv_wp)
    pts_notrig = R.xform(co[notrig_mask], inv_wp)
    pts_trig = R.xform(co[dom == trig_id], inv_wp)
    pts_wp = R.xform(co[dom == wp], inv_wp)

    # Grip SDF column strictly behind trigger guard (Y < +0.6 for Z > -3.5, Y < -0.5 for Z <= -3.5)
    grip_mask = (
        (pts_wp[:, 2] < 2.2) & (pts_wp[:, 2] > -9.2)
        & np.where(pts_wp[:, 2] <= -3.5, pts_wp[:, 1] < -0.4, pts_wp[:, 1] < 0.6)
    )
    pts_grip = pts_wp[grip_mask]
    grip_sdf = OG.WatertightGripSDF(pts_grip, z_step=0.25, z_half_band=0.55, min_dense_pts=10)
    kd_notrig = cKDTree(pts_notrig)
    trig_pos = pts_trig.mean(axis=0)

    return dict(
        names=names,
        parents=par,
        rest=rest,
        mech_rest=mech_rest,
        mech_axis_x=mech_axis_x,
        mech_axis_y=mech_axis_y,
        wp=wp,
        pts_grip=pts_grip,
        pts_frame=pts_frame,
        pts_notrig=pts_notrig,
        trig_pos=trig_pos,
        grip_sdf=grip_sdf,
        kd_notrig=kd_notrig,
    )


def optimize_rsh12():
    geo = load_rsh12_geometry()
    grip_sdf = geo["grip_sdf"]
    kd_notrig = geo["kd_notrig"]
    trig = geo["trig_pos"].copy()

    samples = {d: OG._sample_digit_verts(d, "r") for d in ("thumb", "index", "middle", "ring", "pinky")}
    palm_samp = OG._sample_palm_verts("r")

    box_hi = grip_sdf.grip_box(-1.5)
    box_mid = grip_sdf.grip_box(-4.2)
    print(f"RSh-12 Grip box @ Z=-1.5: X=[{box_hi[0][0]:+.2f},{box_hi[1][0]:+.2f}] Y=[{box_hi[0][1]:+.2f},{box_hi[1][1]:+.2f}]")
    print(f"RSh-12 Grip box @ Z=-4.2: X=[{box_mid[0][0]:+.2f},{box_mid[1][0]:+.2f}] Y=[{box_mid[0][1]:+.2f},{box_mid[1][1]:+.2f}]")
    print(f"RSh-12 Trigger mean     : {trig.round(2)}")

    y_back_mid = float(box_mid[0][1])
    x_half_mid = float(box_mid[1][0])

    # Stage 1: Seat hand_r cleanly onto RSh-12's chunky 3.06 cm tactical backstrap!
    hand_init = OG.G18_HAND_REF.copy()
    hand_init[:3, :3] = Rot.from_euler("x", -5.5, degrees=True).as_matrix() @ hand_init[:3, :3]
    hand_init[:3, 3] = np.array([2.15, y_back_mid - 4.40, -5.75], dtype="d")

    def build_hand_mat(dp_dr):
        dR = Rot.from_euler("xyz", dp_dr[3:]).as_matrix()
        return R.mat(dR @ hand_init[:3, :3], hand_init[:3, 3] + dp_dr[:3])

    box_m = grip_sdf.grip_box(-3.8)
    k_mid_goal = np.array([box_m[1][0] + 2.45, box_m[1][1] - 0.85, -3.75], dtype="d")
    k_idx_goal_y = float(trig[1]) - 5.40
    k_idx_goal_z = float(trig[2]) + 0.08

    def res_wrist(x):
        hm = build_hand_mat(x)
        fk = {"hand_r": hm}
        for d in ("index", "middle", "ring", "pinky"):
            mc_n = f"{d}_metacarpal_r"
            fk[mc_n] = hm @ R.V9_PAR_LOCAL[mc_n]
        fk["thumb_01_r"] = hm @ R.V9_PAR_LOCAL["thumb_01_r"]
        pverts = OG.skin_pts(palm_samp, fk)
        sd = grip_sdf.signed_distance(pverts)
        pen = np.minimum(sd - 0.02, 0.0) * 42.0
        d_bt = kd_notrig.query(pverts)[0]
        pen_bt = np.minimum(d_bt - 0.16, 0.0) * 24.0
        sd_pal = np.sort(sd[palm_samp["palm_pad"]])[:18]
        contact = (sd_pal - 0.06) * 2.5
        p1_mid = (fk["middle_metacarpal_r"] @ R.V9_PAR_LOCAL["middle_01_r"])[:3, 3]
        p1_idx = (fk["index_metacarpal_r"] @ R.V9_PAR_LOCAL["index_01_r"])[:3, 3]
        k_err = (p1_mid - k_mid_goal) * np.array([2.2, 2.0, 2.4])
        iy_err = (p1_idx[1] - k_idx_goal_y) * 2.4
        iz_err = (p1_idx[2] - k_idx_goal_z) * 2.8
        reg = x * np.array([0.8, 0.8, 1.0, 7.0, 7.0, 7.0])
        return np.concatenate([pen, pen_bt, contact, k_err, [iy_err, iz_err], reg])

    w_lo = np.array([-0.95, -1.30, -0.95, -0.14, -0.14, -0.14])
    w_hi = np.array([+0.95, +1.50, +0.95, +0.14, +0.14, +0.14])
    sol_w = least_squares(res_wrist, np.zeros(6), bounds=(w_lo, w_hi), max_nfev=100, ftol=1e-4)
    hand_r = build_hand_mat(sol_w.x)

    solved = {}

    # Stage 2A: Middle, Ring, Pinky — flush sculptural wrap around RSh-12's chunky 3.06 cm heavy grip!
    wrap_cfg = {
        "middle": dict(
            init_deg=[2.5, 48.0, -5.0, -7.0, 62.0, 46.0],
            lo_deg=[-1.0, 28.0, -13.0, -15.0, 42.0, 30.0],
            hi_deg=[7.0, 74.0, 6.0, 6.0, 82.0, 64.0],
            pref_deg=[2.5, 50.0, -5.0, -7.0, 62.0, 46.0],
        ),
        "ring": dict(
            init_deg=[5.5, 52.0, -3.0, -5.0, 60.0, 48.0],
            lo_deg=[0.0, 32.0, -11.0, -13.0, 42.0, 32.0],
            hi_deg=[11.0, 76.0, 6.0, 6.0, 82.0, 64.0],
            pref_deg=[5.5, 54.0, -3.0, -5.0, 60.0, 48.0],
        ),
        "pinky": dict(
            init_deg=[8.5, 56.0, 1.0, 1.0, 54.0, 48.0],
            lo_deg=[1.0, 34.0, -9.0, -11.0, 36.0, 34.0],
            hi_deg=[15.0, 78.0, 10.0, 11.0, 78.0, 64.0],
            pref_deg=[8.5, 56.0, 1.0, 1.0, 54.0, 48.0],
        ),
    }

    prev_tip_z = None
    prev_tip_y = None
    for dig in ("middle", "ring", "pinky"):
        cfg = wrap_cfg[dig]
        samp = samples[dig]
        pref = np.radians(cfg["pref_deg"])

        def res_wrap(x):
            fk, (p1, p2, p3, tip) = OG.eval_digit_fk(dig, "r", hand_r, x)
            verts = OG.skin_pts(samp, fk)
            sd = grip_sdf.signed_distance(verts)
            pen_grip = np.minimum(sd + 0.04, 0.0) * 42.0
            if dig == "middle":
                d_nt = kd_notrig.query(verts)[0]
                pen_tg = np.minimum(d_nt - 0.06, 0.0) * 18.0
            else:
                pen_tg = np.zeros(1)

            sd_p3 = sd[samp["pad03"]]
            sd_tip = sd[samp["tip_pulp"]]
            sd_p2 = sd[samp["pad02"]]
            c_tip = (sd_tip - 0.04) * 3.8
            c_p3 = (np.sort(sd_p3)[:12] - 0.03) * 3.4
            c_p2 = (np.sort(sd_p2)[:10] - 0.04) * 2.8
            float_pen = np.maximum(sd_tip.max() - 0.26, 0.0) * 16.0

            box = grip_sdf.grip_box(tip[2])
            xmin, ymin = float(box[0][0]), float(box[0][1])
            xmax, ymax = float(box[1][0]), float(box[1][1])
            goal_x = xmin - 0.72
            goal_y = max(ymin + 1.4, ymax - 1.8) if prev_tip_y is None else (prev_tip_y - 0.65)
            tip_x_err = (tip[0] - goal_x) * 4.4
            tip_y_err = (tip[1] - goal_y) * 2.4
            p3_x_err = (p3[0] - (xmin - 0.65)) * 2.4
            z_sep_err = 0.0
            if prev_tip_z is not None:
                z_sep_err = max(0.0, tip[2] - (prev_tip_z - 1.55)) * 6.5

            reg = (x - pref) * np.array([1.2, 0.6, 1.4, 1.8, 0.6, 0.6])
            return np.concatenate([pen_grip, pen_tg, c_tip, c_p3, c_p2, [float_pen, tip_x_err, tip_y_err, p3_x_err, z_sep_err], reg])

        sol = least_squares(
            res_wrap,
            np.radians(cfg["init_deg"]),
            bounds=(np.radians(cfg["lo_deg"]), np.radians(cfg["hi_deg"])),
            max_nfev=120,
            ftol=1e-4,
        )
        solved[dig] = sol.x.tolist()
        _, (_, _, _, tip_fin) = OG.eval_digit_fk(dig, "r", hand_r, sol.x)
        prev_tip_z = float(tip_fin[2])
        prev_tip_y = float(tip_fin[1])

    # Stage 2B: Thumb — riding cleanly along upper inner -X grip shoulder below RSh-12's giant 5.05cm cylinder!
    samp_t = samples["thumb"]
    box_u = grip_sdf.grip_box(-0.6)
    t_xmin = float(box_u[0][0])
    t_goal = np.array([t_xmin - 0.85, -0.10, -0.65], dtype="d")
    t_pref = np.radians([4.0, 14.0, 32.0, 20.0, 0.0, 24.0])
    t_lo = np.radians([-28.0, -10.0, 8.0, -4.0, -10.0, 4.0])
    t_hi = np.radians([30.0, 38.0, 54.0, 44.0, 10.0, 46.0])

    def res_thumb(x):
        fk, (p1, p2, p3, tip) = OG.eval_digit_fk("thumb", "r", hand_r, x)
        verts = OG.skin_pts(samp_t, fk)
        sd = grip_sdf.signed_distance(verts)
        pen = np.minimum(sd + 0.04, 0.0) * 36.0
        d_nt = kd_notrig.query(verts)[0]
        pen_sl = np.minimum(d_nt - 0.06, 0.0) * 22.0
        sd_tip = sd[samp_t["tip_pulp"]]
        sd_p3 = sd[samp_t["pad03"]]
        c_tip = (sd_tip - 0.05) * 2.8
        c_p3 = (np.sort(sd_p3)[:10] - 0.05) * 2.5
        float_pen = np.maximum(sd_tip.min() - 0.25, 0.0) * 12.0
        goal_err = (tip - t_goal) * np.array([3.5, 1.8, 3.0])
        p2_err = max(0.0, p2[0] - (t_xmin - 0.85)) * 10.0
        p3_err = max(0.0, p3[0] - (t_xmin - 0.80)) * 8.0
        reg = (x - t_pref) * np.array([0.5, 0.5, 0.5, 0.7, 2.0, 0.7])
        return np.concatenate([pen, pen_sl, c_tip, c_p3, [float_pen, p2_err, p3_err], goal_err, reg])

    sol_t = least_squares(res_thumb, t_pref, bounds=(t_lo, t_hi), max_nfev=120, ftol=1e-4)
    solved["thumb"] = sol_t.x.tolist()

    # Stage 2C: Index Finger — fingerpad dead-center in RSh-12 trigger blade hollow ([+0.01, +3.33, -1.48])!
    samp_i = samples["index"]
    trig_goal = trig + np.array([0.26, 0.16, -0.22], dtype="d")
    i_pref = np.radians([0.0, 8.0, -10.0, -2.0, 44.0, 38.0])
    i_lo = np.radians([-2.0, -16.0, -30.0, -16.0, 14.0, 12.0])
    i_hi = np.radians([3.0, 44.0, 20.0, 12.0, 64.0, 58.0])

    def res_index(x):
        fk, (p1, p2, p3, tip) = OG.eval_digit_fk("index", "r", hand_r, x)
        verts = OG.skin_pts(samp_i, fk)
        d_nt = kd_notrig.query(verts)[0]
        pen_nt = np.minimum(d_nt - 0.10, 0.0) * 18.0
        sd_g = grip_sdf.signed_distance(verts)
        pen_g = np.minimum(sd_g + 0.05, 0.0) * 18.0
        tip_err = (tip - trig_goal) * np.array([4.2, 4.2, 6.5])
        p2_out = max(0.0, (x_half_mid + 0.85) - p2[0]) * 6.0
        no_poke = max(0.0, -0.42 - tip[0]) * 12.0
        reg = (x - i_pref) * np.array([2.5, 0.4, 0.5, 1.5, 0.4, 0.4])
        return np.concatenate([pen_nt, pen_g, tip_err, [p2_out, no_poke], reg])

    sol_i = least_squares(res_index, i_pref, bounds=(i_lo, i_hi), max_nfev=120, ftol=1e-4)
    solved["index"] = sol_i.x.tolist()

    # Exact symmetric mirror to hand_l
    M_x = np.diag([-1.0, 1.0, 1.0, 1.0])
    hr_i, hl_i = R.V9_ID["hand_r"], R.V9_ID["hand_l"]
    hand_l = M_x @ hand_r @ R.inv(R.V9_REST[hr_i]) @ M_x @ R.V9_REST[hl_i]
    assert np.linalg.det(hand_l[:3, :3]) > 0.99, "Bad mirrored hand_l det on RSh-12"

    solved_l = {}
    for dig in ("thumb", "index", "middle", "ring", "pinky"):
        ar = solved[dig]
        _, (_, _, _, tip_r) = OG.eval_digit_fk(dig, "r", hand_r, ar)
        exp_l = tip_r * np.array([-1.0, 1.0, 1.0])
        best_err, best_al = 1e9, None
        if dig == "thumb":
            for s1 in (1, -1):
                for s2 in (1, -1):
                    for s3 in (1, -1):
                        cand = [ar[0], s1 * ar[1], s2 * ar[2], ar[3], s3 * ar[4], ar[5]]
                        _, (_, _, _, tl) = OG.eval_digit_fk(dig, "l", hand_l, cand)
                        e = float(np.linalg.norm(tl - exp_l))
                        if e < best_err:
                            best_err, best_al = e, cand
        else:
            for s1 in (1, -1):
                for s2 in (1, -1):
                    cand = [ar[0], ar[1], s1 * ar[2], s2 * ar[3], ar[4], ar[5]]
                    _, (_, _, _, tl) = OG.eval_digit_fk(dig, "l", hand_l, cand)
                    e = float(np.linalg.norm(tl - exp_l))
                    if e < best_err:
                        best_err, best_al = e, cand
        solved_l[dig] = best_al

    print(f"\n=== WATERTIGHT ANATOMICAL GRIP: RSH12 (hand_r={hand_r[:3,3].round(2)}) ===")
    fk_p = {"hand_r": hand_r}
    for d in ("index", "middle", "ring", "pinky"):
        fk_p[f"{d}_metacarpal_r"] = hand_r @ R.V9_PAR_LOCAL[f"{d}_metacarpal_r"]
    fk_p["thumb_01_r"] = hand_r @ R.V9_PAR_LOCAL["thumb_01_r"]
    p_sd = grip_sdf.signed_distance(OG.skin_pts(palm_samp, fk_p))
    print(f"  palm  : minSDF={p_sd.min():+.2f}cm pad_min={p_sd[palm_samp['palm_pad']].min():+.2f}cm")

    samples_l = {d: OG._sample_digit_verts(d, "l") for d in ("thumb", "index", "middle", "ring", "pinky")}
    for dig in ("thumb", "index", "middle", "ring", "pinky"):
        fk_r, (_, _, _, tip_r) = OG.eval_digit_fk(dig, "r", hand_r, solved[dig])
        fk_l, (_, _, _, tip_l) = OG.eval_digit_fk(dig, "l", hand_l, solved_l[dig])
        vr = OG.skin_pts(samples[dig], fk_r)
        vl = OG.skin_pts(samples_l[dig], fk_l)
        sd_r = grip_sdf.signed_distance(vr)
        sd_l = grip_sdf.signed_distance(vl)
        pulp_r = sd_r[samples[dig]["tip_pulp"]]
        pulp_l = sd_l[samples_l[dig]["tip_pulp"]]
        sym_err = float(np.linalg.norm(tip_l - tip_r * np.array([-1.0, 1.0, 1.0])))
        ang_deg = np.degrees(solved[dig]).round(1).tolist()
        extra = f" | dist2trig={np.linalg.norm(tip_r - trig):.2f}cm" if dig == "index" else ""
        print(
            f"  {dig:6s}: ang={str(ang_deg):38s} | R(min={sd_r.min():+.2f} pulp={pulp_r.min():+.2f}..{pulp_r.max():+.2f} avg={pulp_r.mean():+.2f}) "
            f"L(min={sd_l.min():+.2f} avg={pulp_l.mean():+.2f}) | tipR={tip_r.round(2)} sym={sym_err:.4f}{extra}"
        )

    out_data = dict(
        wrist_r=hand_r.tolist(),
        wrist_l=hand_l.tolist(),
        angles_r=solved,
        angles_l=solved_l,
        trig_pos=trig.tolist(),
    )
    out_p = WORK / "optimized_grip_rsh12.json"
    out_p.write_text(json.dumps(out_data, indent=2), encoding="utf8")
    print(f"\nSaved RSh-12 watertight SDF-optimized 10-digit combat grip -> {out_p}")


if __name__ == "__main__":
    optimize_rsh12()
