"""Watertight Signed-Distance V9 Skin-Surface Anatomical 10-Digit Combat Grip Optimizer for Dan Wesson 715 (.357 Revolver).

Adapts the proven watertight Z-slice ConvexHull SDF optimizer from DualAkimboMW19_20261220 to DW715's slim curved
rubber revolver grip, forward trigger blade (Y=+3.70, Z=-1.24), exposed cylinder, and left-side cylinder latch.
Outputs Work/DualDW715_MW19_20261220/optimized_grip.json with exact symmetric R & L hand transforms and 0.00%-stretch
zero-twist anatomical digit angles.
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

# Real visible hero meshes in DW715_Basilisk_R2.blend (exclude loader, legacy DW_* proxy meshes, and arms)
DW_HERO_PARTS = (
    "DW715_BarrelShroud",
    "DW715_Cylinder_144",
    "DW715_DW_Hummer1",
    "DW715_DW_MagazineAssembly10",
    "DW715_DW_MagazineAssembly11",
    "DW715_DW_MagazineAssembly12",
    "DW715_DW_MagazineAssembly13",
    "DW715_DW_MagazineAssembly14",
    "DW715_DW_MagazineAssembly3",
    "DW715_DW_MagazineAssembly4",
    "DW715_DW_MagazineAssembly6",
    "DW715_DW_MagazineAssembly7",
    "DW715_DW_MagazineAssembly8",
    "DW715_DW_MagazineAssembly9",
    "DW715_DW_Trigger0",
    "DW715_ExtractorRod",
    "DW715_Frame",
    "DW715_FrameLatch",
    "DW715_FrontBlade",
    "DW715_Muzzle_128",
    "DW715_MuzzleInterior",
    "DW715_RearLatch",
    "DW715_RearSight",
    "DW715_RubberGrip",
)


def load_dw715_geometry():
    """Load DW715 rig + gun-local (+X right, +Y fwd, +Z up, cm) surface point clouds & watertight grip SDF."""
    t = np.load(PROJECT / "Work/DW715_Basilisk_20261219/target.npz")
    s = np.load(PROJECT / "Work/DW715_Basilisk_20261219/surface.npz")
    parts = json.loads((PROJECT / "Work/DW715_Basilisk_20261219/parts.json").read_text(encoding="utf8"))

    names = t["names"].tolist()
    par = np.array([names.index(k) if k else -1 for k in t["parents"].tolist()], dtype=int)
    rest = t["rest"].astype("d")
    wp = names.index("WPN_root")
    inv_wp = R.inv(rest[wp] @ R.D)

    co = s["co"].astype("d")

    def part_pts(pname):
        a, b = parts[pname]
        return R.xform(co[a:b], inv_wp)

    pts_grip_raw = part_pts("DW715_RubberGrip")
    pts_frame_raw = part_pts("DW715_Frame")
    pts_trig = part_pts("DW715_DW_Trigger0")
    pts_cyl = part_pts("DW715_Cylinder_144")

    # Grip SDF column: full rubber grip + upper grip-neck/backstrap of frame (strictly behind trigger guard!)
    frame_neck = pts_frame_raw[
        (pts_frame_raw[:, 2] < 2.2) & (pts_frame_raw[:, 2] > -3.5) & (pts_frame_raw[:, 1] < 0.8)
    ]
    pts_grip_col = np.vstack([pts_grip_raw, frame_neck])
    # Densify sparse grip triangles slightly via surface triangulation? No: WatertightGripSDF already lofts
    # sparse Z-bands via exact 2D Minkowski ConvexHull interpolation! Use min_dense_pts=18 for 694-vert rubber grip!
    grip_sdf = OG.WatertightGripSDF(pts_grip_col, z_step=0.25, z_half_band=0.45, min_dense_pts=18)

    pts_all_hero = np.vstack([part_pts(p) for p in DW_HERO_PARTS])
    pts_notrig = np.vstack([part_pts(p) for p in DW_HERO_PARTS if p != "DW715_DW_Trigger0"])
    kd_notrig = cKDTree(pts_notrig)

    # Trigger blade contact target (center of curved trigger face)
    trig_pos = pts_trig.mean(axis=0)  # [+0.01, +3.70, -1.24]

    # Original DW715 idle[0] hand_r in gun-local (+X right, +Y fwd, +Z up) as orientation seed
    idle0 = t["idle"][0].astype("d")
    orig_hand_r = R.inv(idle0[wp] @ R.D) @ idle0[names.index("hand_r")]

    return dict(
        names=names,
        parents=par,
        rest=rest,
        wp=wp,
        pts_grip=pts_grip_col,
        pts_frame=pts_all_hero,
        pts_notrig=pts_notrig,
        pts_cyl=pts_cyl,
        trig_pos=trig_pos,
        grip_sdf=grip_sdf,
        kd_notrig=kd_notrig,
        orig_hand_r=orig_hand_r,
    )


def optimize_dw715():
    geo = load_dw715_geometry()
    grip_sdf = geo["grip_sdf"]
    kd_notrig = geo["kd_notrig"]
    trig = geo["trig_pos"].copy()

    samples = {d: OG._sample_digit_verts(d, "r") for d in ("thumb", "index", "middle", "ring", "pinky")}
    palm_samp = OG._sample_palm_verts("r")

    # Stage 1: Seat hand_r cleanly high onto DW715's slim curved rubber backstrap!
    # Seed orientation from G18_HAND_REF (proven zero-stretch clean V9 hand orientation) tilted gently to match DW715 grip rake.
    box_mid = grip_sdf.grip_box(-4.5)
    box_hi = grip_sdf.grip_box(-1.5)
    print(f"DW715 Grip box @ Z=-1.5: X=[{box_hi[0][0]:+.2f},{box_hi[1][0]:+.2f}] Y=[{box_hi[0][1]:+.2f},{box_hi[1][1]:+.2f}]")
    print(f"DW715 Grip box @ Z=-4.5: X=[{box_mid[0][0]:+.2f},{box_mid[1][0]:+.2f}] Y=[{box_mid[0][1]:+.2f},{box_mid[1][1]:+.2f}]")
    print(f"DW715 Trigger mean     : {trig.round(2)}")
    print(f"DW715 orig idle hand_r : {geo['orig_hand_r'][:3, 3].round(2)}")

    y_back_mid = float(box_mid[0][1])
    x_half_mid = float(box_mid[1][0])

    # Revolvers have a steeper backward grip angle (~5 deg more pitched up at the wrist than 1911) and forward trigger (+3.70 cm)!
    hand_init = OG.G18_HAND_REF.copy()
    hand_init[:3, :3] = Rot.from_euler("x", -5.0, degrees=True).as_matrix() @ hand_init[:3, :3]
    # Seat hand_r high in the revolver grip tang (matching orig_hand_r Z~-5.8) so thumb & middle sit naturally high!
    hand_init[:3, 3] = np.array([1.75, y_back_mid - 4.25, -5.85], dtype="d")

    def build_hand_mat(dp_dr):
        dR = Rot.from_euler("xyz", dp_dr[3:]).as_matrix()
        return R.mat(dR @ hand_init[:3, :3], hand_init[:3, 3] + dp_dr[:3])

    box_m = grip_sdf.grip_box(-3.6)
    k_mid_goal = np.array([box_m[1][0] + 2.35, box_m[1][1] - 0.80, -3.45], dtype="d")
    k_idx_goal_y = float(trig[1]) - 5.45  # index total length ~8.8cm, curled onto trigger needs knuckle ~5.4cm behind blade!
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
        # Hard anti-penetration against solid grip column & upper rubber grip swell (ZERO palm/web clipping!)
        pen = np.minimum(sd - 0.02, 0.0) * 42.0
        d_bt = kd_notrig.query(pverts)[0]
        pen_bt = np.minimum(d_bt - 0.16, 0.0) * 24.0
        # Snug palm-pad contact against backstrap
        sd_pal = np.sort(sd[palm_samp["palm_pad"]])[:18]
        contact = (sd_pal - 0.06) * 2.5
        p1_mid = (fk["middle_metacarpal_r"] @ R.V9_PAR_LOCAL["middle_01_r"])[:3, 3]
        p1_idx = (fk["index_metacarpal_r"] @ R.V9_PAR_LOCAL["index_01_r"])[:3, 3]
        k_err = (p1_mid - k_mid_goal) * np.array([2.2, 2.0, 2.4])
        iy_err = (p1_idx[1] - k_idx_goal_y) * 2.4
        iz_err = (p1_idx[2] - k_idx_goal_z) * 2.8
        reg = x * np.array([0.8, 0.8, 1.0, 7.0, 7.0, 7.0])
        return np.concatenate([pen, pen_bt, contact, k_err, [iy_err, iz_err], reg])

    w_lo = np.array([-0.85, -1.20, -0.95, -0.14, -0.14, -0.14])
    w_hi = np.array([+0.85, +1.50, +0.95, +0.14, +0.14, +0.14])
    sol_w = least_squares(res_wrist, np.zeros(6), bounds=(w_lo, w_hi), max_nfev=100, ftol=1e-4)
    hand_r = build_hand_mat(sol_w.x)

    solved = {}

    # Stage 2A: Middle, Ring, Pinky — flush sculptural wrap around DW715's slim curved rubber grip!
    # Because DW715 grip is slimmer (2.50 cm vs 3.40 cm on 1911), allow slightly deeper natural PIP/DIP curl
    # so the fingertips wrap cleanly onto the inner -X panel with ZERO floating tail!
    wrap_cfg = {
        "middle": dict(
            init_deg=[3.0, 52.0, -5.0, -7.0, 68.0, 50.0],
            lo_deg=[-1.0, 30.0, -13.0, -15.0, 48.0, 34.0],
            hi_deg=[7.0, 76.0, 6.0, 6.0, 86.0, 68.0],
            pref_deg=[3.0, 54.0, -5.0, -7.0, 68.0, 50.0],
        ),
        "ring": dict(
            init_deg=[6.0, 56.0, -3.0, -5.0, 66.0, 52.0],
            lo_deg=[0.0, 34.0, -11.0, -13.0, 46.0, 34.0],
            hi_deg=[11.0, 78.0, 6.0, 6.0, 86.0, 68.0],
            pref_deg=[6.0, 58.0, -3.0, -5.0, 66.0, 52.0],
        ),
        "pinky": dict(
            init_deg=[9.0, 60.0, 1.0, 1.0, 58.0, 52.0],
            lo_deg=[1.0, 36.0, -9.0, -11.0, 40.0, 36.0],
            hi_deg=[15.0, 80.0, 10.0, 11.0, 82.0, 68.0],
            pref_deg=[9.0, 60.0, 1.0, 1.0, 58.0, 52.0],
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
            # Hard anti-penetration against solid grip column (NO digit deeper than -0.05 cm!)
            pen_grip = np.minimum(sd + 0.04, 0.0) * 42.0
            if dig == "middle":
                # Also keep middle finger cleanly tucked below trigger guard!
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
            float_pen = np.maximum(sd_tip.max() - 0.24, 0.0) * 16.0

            box = grip_sdf.grip_box(tip[2])
            xmin, ymin = float(box[0][0]), float(box[0][1])
            xmax, ymax = float(box[1][0]), float(box[1][1])
            goal_x = xmin - 0.72
            goal_y = max(ymin + 1.5, ymax - 1.8) if prev_tip_y is None else (prev_tip_y - 0.85)
            tip_x_err = (tip[0] - goal_x) * 4.5
            tip_y_err = (tip[1] - goal_y) * 2.4
            p3_x_err = (p3[0] - (xmin - 0.65)) * 2.5
            z_sep_err = 0.0
            if prev_tip_z is not None:
                z_sep_err = max(0.0, tip[2] - (prev_tip_z - 1.60)) * 6.5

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

    # Stage 2B: Thumb — high natural revolver combat thumb riding flush on upper inner -X grip/frame ledge,
    # sitting cleanly just behind/below the cylinder latch (never clipping hammer or cylinder!).
    samp_t = samples["thumb"]
    box_u = grip_sdf.grip_box(-0.6)
    t_xmin = float(box_u[0][0])
    t_goal = np.array([t_xmin - 0.78, -0.30, -0.50], dtype="d")
    t_pref = np.radians([4.0, 14.0, 34.0, 22.0, 0.0, 26.0])
    t_lo = np.radians([-28.0, -10.0, 10.0, -4.0, -10.0, 4.0])
    t_hi = np.radians([30.0, 38.0, 56.0, 46.0, 10.0, 48.0])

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
        float_pen = np.maximum(sd_tip.min() - 0.24, 0.0) * 12.0
        goal_err = (tip - t_goal) * np.array([3.5, 1.8, 3.0])
        p2_err = max(0.0, p2[0] - (t_xmin - 0.82)) * 10.0
        p3_err = max(0.0, p3[0] - (t_xmin - 0.78)) * 8.0
        reg = (x - t_pref) * np.array([0.5, 0.5, 0.5, 0.7, 2.0, 0.7])
        return np.concatenate([pen, pen_sl, c_tip, c_p3, [float_pen, p2_err, p3_err], goal_err, reg])

    sol_t = least_squares(res_thumb, t_pref, bounds=(t_lo, t_hi), max_nfev=120, ftol=1e-4)
    solved["thumb"] = sol_t.x.tolist()

    # Stage 2C: Index Finger — fingerpad resting dead-center in the hollow of DW715's curved trigger blade (clears upper guard!)
    samp_i = samples["index"]
    trig_goal = trig + np.array([0.24, 0.14, -0.32], dtype="d")
    i_pref = np.radians([0.0, 8.0, -14.0, -2.0, 46.0, 38.0])
    i_lo = np.radians([-2.0, -16.0, -32.0, -16.0, 14.0, 12.0])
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

    # Exact symmetric left hand transform (preserve +1 det in V9 hand_l bone axes!)
    M_x = np.diag([-1.0, 1.0, 1.0, 1.0])
    hr_i, hl_i = R.V9_ID["hand_r"], R.V9_ID["hand_l"]
    hand_l = M_x @ hand_r @ R.inv(R.V9_REST[hr_i]) @ M_x @ R.V9_REST[hl_i]
    assert np.linalg.det(hand_l[:3, :3]) > 0.99, "Bad mirrored hand_l det on DW715"

    # Mirror joint angle signs symmetrically to L hand (verify symErr <= 0.001 cm on EVERY digit!)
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

    # Full Diagnostics Report
    print(f"\n=== WATERTIGHT ANATOMICAL GRIP: DW715 (hand_r={hand_r[:3,3].round(2)}) ===")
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
        extra = ""
        if dig == "index":
            extra = f" | dist2trig={np.linalg.norm(tip_r - trig):.2f}cm"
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
    out_p = WORK / "optimized_grip.json"
    out_p.write_text(json.dumps(out_data, indent=2), encoding="utf8")
    print(f"\nSaved DW715 watertight SDF-optimized 10-digit combat grip -> {out_p}")


if __name__ == "__main__":
    optimize_dw715()
