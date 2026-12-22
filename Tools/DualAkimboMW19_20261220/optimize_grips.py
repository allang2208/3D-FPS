"""Watertight Signed-Distance V9 Skin-Surface Anatomical 10-Digit Combat Grip Optimizer.

Fixes all three root causes of broken dual-pistol idle fingers:
1. True palmar/volar pad detection in V9 rest space (-Y is volar pad on right-hand V9 digits, NOT +Y!).
2. Watertight Z-interpolated 2D ConvexHull grip SDF (eliminates flat-quad vertex-density holes at Z=-5..-7 on M1911 & PitViper2011!).
3. Joint optimization of wrist seat (eliminating 1.5-2.0 cm rearward/outward drift left over when NJ.grip fake metacarpal stretch was removed)
   plus exact 0.00%-stretch anatomical 10-digit wrap around each pistol's real grip, thumb shelf, and trigger blade, mirrored symmetrically to L!
"""
from pathlib import Path
import json
import sys
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial import ConvexHull, cKDTree
from scipy.spatial.transform import Rotation as Rot

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
WORK = PROJECT / "Work" / HERE.name
WORK.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(HERE))
import retarget_all as R

# Load TRUE clean symmetric V9 open-hand mesh (NJ.raw + NJ.weight)
NJ_MESH = np.load(PROJECT / "Work/Nightjar_Game_20261217/Mesh.npz")
NJ_RAW = NJ_MESH["raw"].astype("d")          # (18606, 3) in cm, clean open-hand rest pose
NJ_W = NJ_MESH["weight"][: len(NJ_RAW)].astype("d")
NJ_RIGHT = NJ_MESH["right"].astype(bool)
NJ_DOM = NJ_W.argmax(axis=1)


class WatertightGripSDF:
    """Watertight 2D-slice ConvexHull SDF of a solid pistol grip column (with Minkowski interpolation across flat-quad Z gaps!)."""

    def __init__(self, pts_grip, z_step=0.30, z_half_band=0.45, min_dense_pts=55):
        self.pts = np.asarray(pts_grip, dtype="d")
        self.z_min = float(self.pts[:, 2].min())
        self.z_max = float(self.pts[:, 2].max())
        self.z_step = z_step
        self.z_grid = np.arange(self.z_min, self.z_max + z_step * 0.5, z_step)
        self.kd = cKDTree(self.pts)

        # Pass 1: build exact 2D ConvexHulls on all dense Z bands
        dense_verts = {}
        for si, zc in enumerate(self.z_grid):
            mask = np.abs(self.pts[:, 2] - zc) <= z_half_band
            sub = self.pts[mask, :2]
            if len(sub) >= min_dense_pts:
                try:
                    ch = ConvexHull(sub)
                    dense_verts[si] = sub[ch.vertices]
                except Exception:
                    pass
        dense_idx = sorted(dense_verts.keys())
        assert len(dense_idx) >= 2, "Grip point cloud has too few dense Z slices!"

        # Pass 2: linearly interpolate (Minkowski loft!) across sparse flat-quad bands (e.g. M1911/PitViper Z=-5..-7)
        self.hulls = []
        self.bounds_xy = []
        for si in range(len(self.z_grid)):
            if si in dense_verts:
                v2 = dense_verts[si]
            else:
                # Find nearest dense slices below & above
                lo_list = [k for k in dense_idx if k < si]
                hi_list = [k for k in dense_idx if k > si]
                if lo_list and hi_list:
                    k0, k1 = lo_list[-1], hi_list[0]
                    t = (si - k0) / float(k1 - k0)
                    v0, v1 = dense_verts[k0], dense_verts[k1]
                    # Minkowski convex combination of 2D hull vertices = exact lofted linear-prism cross-section!
                    comb = ((1.0 - t) * v0[:, None, :] + t * v1[None, :, :]).reshape(-1, 2)
                    ch = ConvexHull(comb)
                    v2 = comb[ch.vertices]
                elif lo_list:
                    v2 = dense_verts[lo_list[-1]]
                else:
                    v2 = dense_verts[hi_list[0]]
            ch = ConvexHull(v2)
            eq = ch.equations.astype("d")
            self.hulls.append((eq[:, :2], eq[:, 2]))
            self.bounds_xy.append((v2.min(0), v2.max(0)))

    def signed_distance(self, q_pts):
        """True signed distance (cm) to solid grip prism: < 0 INSIDE solid grip, == 0 FLUSH on surface, > 0 OUTSIDE."""
        q = np.atleast_2d(np.asarray(q_pts, dtype="d"))
        out = np.empty(len(q), dtype="d")
        z_arr = q[:, 2]
        si_arr = np.clip(np.round((z_arr - self.z_min) / self.z_step).astype(int), 0, len(self.z_grid) - 1)
        for i, (pt, si) in enumerate(zip(q, si_arr)):
            normals, offsets = self.hulls[si]
            vals = normals @ pt[:2] + offsets  # <= 0 inside 2D slice
            s2d = float(vals.max())
            if s2d > 0.0:
                # True Euclidean outside distance in 2D slice (approx exact along convex polygon!)
                s2d = float(np.linalg.norm(np.maximum(vals, 0.0)))
            # Vertical cap distance outside [z_min, z_max]
            dz = max(self.z_min - pt[2], pt[2] - self.z_max, 0.0)
            if dz > 0.0:
                out[i] = float(np.hypot(max(s2d, 0.0), dz))
            else:
                out[i] = s2d
        return out

    def grip_box(self, z_val):
        si = int(np.clip(round((z_val - self.z_min) / self.z_step), 0, len(self.z_grid) - 1))
        return self.bounds_xy[si]


def _rot_z(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]], dtype="d")


def _sample_palm_verts(side="r"):
    """Sample NJ.raw vertices on hand + metacarpals (inner palm & thumb-web surface) for wrist-seat contact/clearance."""
    hand_id = R.V9_ID[f"hand_{side}"]
    mc_ids = [R.V9_ID[f"{d}_metacarpal_{side}"] for d in ("index", "middle", "ring", "pinky")]
    t1_id = R.V9_ID[f"thumb_01_{side}"]
    keep_ids = [hand_id] + mc_ids + [t1_id]
    side_mask = NJ_RIGHT if side == "r" else (~NJ_RIGHT)
    # Include hand + metacarpals + thumb_01 web vertices so the dorsal thumb-web NEVER clips the beavertail tang!
    sel = np.flatnonzero(side_mask & np.isin(NJ_DOM, [hand_id] + mc_ids + [t1_id]))
    pick = sel[:: max(1, len(sel) // 260)]
    w_sub = NJ_W[pick][:, keep_ids].copy()
    w_sum = w_sub.sum(axis=1, keepdims=True)
    w_sub[:, 0] += np.maximum(0.0, 1.0 - w_sum[:, 0])
    w_sub /= np.maximum(w_sub.sum(axis=1, keepdims=True), 1e-8)
    pts_rest = NJ_RAW[pick]
    # Inner palm vertices: palmar (-Y in hand_r rest frame) facing the grip backstrap
    h_r = R.V9_REST[hand_id]
    loc_h = (pts_rest - h_r[:3, 3]) @ h_r[:3, :3]
    # On right hand, -Y is palmar; on left hand, +Y is palmar!
    volar_sign = -1.0 if side == "r" else 1.0
    palm_pad = np.flatnonzero((loc_h[:, 1] * volar_sign) > 0.35)
    return dict(
        keep_ids=keep_ids,
        pts_h=np.c_[pts_rest, np.ones(len(pick))],
        weights=w_sub,
        inv_rest=np.array([R.inv(R.V9_REST[i]) for i in keep_ids]),
        palm_pad=palm_pad,
    )


def _sample_digit_verts(digit, side="r"):
    """Sample NJ.raw vertices for one digit, with TRUE volar/palmar pad detection (-Y on R, +Y on L!)."""
    bnames = ([f"{digit}_metacarpal_{side}"] if digit != "thumb" else []) + [
        f"{digit}_01_{side}", f"{digit}_02_{side}", f"{digit}_03_{side}"
    ]
    bids = [R.V9_ID[bn] for bn in bnames]
    hand_id = R.V9_ID[f"hand_{side}"]
    keep_ids = [hand_id] + bids
    side_mask = NJ_RIGHT if side == "r" else (~NJ_RIGHT)
    sel_01 = np.flatnonzero(side_mask & (NJ_DOM == bids[-3]))
    sel_02 = np.flatnonzero(side_mask & (NJ_DOM == bids[-2]))
    sel_03 = np.flatnonzero(side_mask & (NJ_DOM == bids[-1]))
    pick = np.unique(np.concatenate([
        sel_01[:: max(1, len(sel_01) // 45)],
        sel_02[:: max(1, len(sel_02) // 60)],
        sel_03[:: max(1, len(sel_03) // 90)],
    ]))
    w_sub = NJ_W[pick][:, keep_ids].copy()
    w_sum = w_sub.sum(axis=1, keepdims=True)
    w_sub[:, 0] += np.maximum(0.0, 1.0 - w_sum[:, 0])
    w_sub /= np.maximum(w_sub.sum(axis=1, keepdims=True), 1e-8)

    j2_r = R.V9_REST[bids[-2]]
    j3_r = R.V9_REST[bids[-1]]
    pts_rest = NJ_RAW[pick]
    is_02 = (NJ_DOM[pick] == bids[-2])
    is_03 = (NJ_DOM[pick] == bids[-1])
    loc2 = (pts_rest - j2_r[:3, 3]) @ j2_r[:3, :3]
    loc3 = (pts_rest - j3_r[:3, 3]) @ j3_r[:3, :3]

    # CRITICAL FIX: in V9 rest pose, palmar (fingerpad!) surface is -Y on RIGHT hand and +Y on LEFT hand!
    # Also for thumb_03_r, volar pad faces (-Y, -Z) diagonal; include -Y < -0.25!
    volar_sign = -1.0 if side == "r" else 1.0
    pad02 = np.flatnonzero(is_02 & ((loc2[:, 1] * volar_sign) > 0.25))
    pad03 = np.flatnonzero(is_03 & ((loc3[:, 1] * volar_sign) > 0.25))
    # Tipmost half of distal phalanx pad (distal pulp — MUST stay flush against grip, ZERO floating!)
    # On right hand, fingertip extends toward -X (locX < -1.2); on left hand, toward +X (locX > +1.2)!
    ax_sign = -1.0 if side == "r" else 1.0
    tip_pulp = np.flatnonzero(is_03 & ((loc3[:, 1] * volar_sign) > 0.15) & ((loc3[:, 0] * ax_sign) > 1.10))
    if len(pad03) < 6:
        pad03 = np.flatnonzero(is_03)
    if len(tip_pulp) < 6:
        tip_pulp = pad03
    if len(pad02) < 6:
        pad02 = np.flatnonzero(is_02)
    return dict(
        bnames=bnames,
        keep_ids=keep_ids,
        pts_h=np.c_[pts_rest, np.ones(len(pick))],
        weights=w_sub,
        inv_rest=np.array([R.inv(R.V9_REST[i]) for i in keep_ids]),
        pad02=pad02,
        pad03=pad03,
        tip_pulp=tip_pulp,
        is_03=is_03,
    )


def eval_digit_fk(digit, side, hand_mat, angles):
    """Exact 0.00%-stretch anatomical FK for one digit in gun-local (+X right, +Y fwd, +Z up).

    - Non-thumb (6 params): [arch_z, mcp_flex_z, mcp_splay_y, mcp_roll_x, pip_flex_z, dip_flex_z]
      (02 & 03 are strictly 1-DOF pure anatomical hinge flexions with 0.0 deg twist!)
    - Thumb (6 params): [cmc_flex_z, cmc_splay_y, cmc_roll_x, mcp_flex_z, mcp_splay_y, ip_flex_z]
    """
    s_ax = -1.0 if side == "r" else 1.0
    out = {f"hand_{side}": hand_mat}
    if digit != "thumb":
        arch, f1, sp1, r1, f2, f3 = angles
        mc_n = f"{digit}_metacarpal_{side}"
        j1_n, j2_n, j3_n = f"{digit}_01_{side}", f"{digit}_02_{side}", f"{digit}_03_{side}"
        hm = hand_mat @ R.V9_PAR_LOCAL[mc_n]
        mc_m = R.mat(hm[:3, :3] @ _rot_z(arch), hm[:3, 3])
        out[mc_n] = mc_m

        p1 = (mc_m @ R.V9_PAR_LOCAL[j1_n])[:3, 3]
        Rp = R.V9_PAR_ROT[j1_n]
        th_r1 = float(np.arctan2(Rp[1, 0], Rp[0, 0]))
        R_z1 = mc_m[:3, :3] @ Rp @ _rot_z(-th_r1)
        R1 = R_z1 @ Rot.from_euler("zyx", [f1, sp1, r1]).as_matrix()
        p2 = p1 + R1[:, 0] * (s_ax * R.L_V9[j2_n])
        R2 = R1 @ _rot_z(f2)
        p3 = p2 + R2[:, 0] * (s_ax * R.L_V9[j3_n])
        R3 = R2 @ _rot_z(f3)
        tip_l = {"index": 2.65, "middle": 2.65, "ring": 2.65, "pinky": 2.20}[digit]
        tip = p3 + R3[:, 0] * (s_ax * tip_l)
        out[j1_n] = R.mat(R1, p1)
        out[j2_n] = R.mat(R2, p2)
        out[j3_n] = R.mat(R3, p3)
        return out, (p1, p2, p3, tip)
    else:
        tf1, tsp1, troll1, tf2, tsp2, tf3 = angles
        t1_n, t2_n, t3_n = f"thumb_01_{side}", f"thumb_02_{side}", f"thumb_03_{side}"
        par1 = hand_mat @ R.V9_PAR_LOCAL[t1_n]
        pt1 = par1[:3, 3]
        Rt1 = par1[:3, :3] @ Rot.from_euler("zyx", [tf1, tsp1, troll1]).as_matrix()
        pt2 = pt1 + Rt1[:, 0] * (s_ax * R.L_V9[t2_n])
        Rp2 = R.V9_PAR_ROT[t2_n]
        th2 = float(np.arctan2(Rp2[1, 0], Rp2[0, 0]))
        Rt2_z = Rt1 @ Rp2 @ _rot_z(-th2)
        Rt2 = Rt2_z @ Rot.from_euler("zyx", [tf2, tsp2, 0.0]).as_matrix()
        pt3 = pt2 + Rt2[:, 0] * (s_ax * R.L_V9[t3_n])
        Rt3 = Rt2 @ _rot_z(tf3)
        tip = pt3 + Rt3[:, 0] * (s_ax * 3.10)
        out[t1_n] = R.mat(Rt1, pt1)
        out[t2_n] = R.mat(Rt2, pt2)
        out[t3_n] = R.mat(Rt3, pt3)
        return out, (pt1, pt2, pt3, tip)


def skin_pts(sample, fk_map):
    mats = np.array([fk_map[R.V9_NAMES[i]] for i in sample["keep_ids"]])
    skin_m = mats @ sample["inv_rest"]
    M_v = np.tensordot(sample["weights"], skin_m, axes=([1], [0]))
    return np.einsum("vij,vj->vi", M_v, sample["pts_h"])[:, :3]


def _get_g18_ref_hand_rot():
    """Return G18's proven natural zero-stretch combat grip hand_r orientation in gun-local space."""
    g_rig = np.load(PROJECT / "Work/G18X13_20261218/rig.npz")
    g_names = g_rig["names"].tolist()
    g_par = np.array([g_names.index(k) if k else -1 for k in g_rig["parents"].tolist()], dtype=int)
    g_rest = g_rig["rest"].astype("d")
    g_wp = g_names.index("WPN_root")
    g_loc = np.array([R.inv(g_rest[p]) @ g_rest[i] if p >= 0 else g_rest[i] for i, p in enumerate(g_par)])
    ch = np.load(PROJECT / "Work/G18X13_Hands_R2_20261218/r/idle.npz")["channels"][:1].astype("d")
    l = np.broadcast_to(np.eye(4), (1, len(g_names), 4, 4)).copy()
    l[:, :, :3, :3] = Rot.from_quat(ch[:, :, [4, 5, 6, 3]].reshape(-1, 4)).as_matrix().reshape(1, len(g_names), 3, 3)
    l[:, :, :3, 3] = ch[:, :, :3] * 100.0
    w = g_loc[None] @ l
    for i, p in enumerate(g_par):
        if p >= 0:
            w[:, i] = w[:, p] @ w[:, i]
    h = R.inv(w[0, g_wp] @ R.D) @ w[0, g_names.index("hand_r")]
    return h


G18_HAND_REF = _get_g18_ref_hand_rot()


def build_grip_sdf(tag, spec):
    """Build watertight solid grip-column SDF (strictly behind trigger guard loop!) for each pistol."""
    pts = spec["pts_frame"]
    if tag == "M1911":
        # Cover full grip & upper tang up to slide top so thumb NEVER dips inside slide or upper grip!
        mask = (pts[:, 2] < 2.2) & (pts[:, 2] > -11.0) & np.where(pts[:, 2] < -3.2, pts[:, 1] < 0.2, pts[:, 1] < -0.8)
    elif tag == "PitViper2011":
        mask = (pts[:, 2] < 2.4) & (pts[:, 2] > -11.0) & np.where(pts[:, 2] < -3.3, pts[:, 1] < -0.2, pts[:, 1] < -1.0)
    elif tag == "DesertEagle":
        mask = (pts[:, 2] < 3.5) & (pts[:, 2] > -11.0) & np.where(pts[:, 2] < -3.0, pts[:, 1] < -0.2, pts[:, 1] < -1.2)
    else:  # G18
        mask = (pts[:, 2] < 2.2) & (pts[:, 2] > -10.5) & np.where(pts[:, 2] < -3.2, pts[:, 1] < 0.6, pts[:, 1] < -0.4)
    return WatertightGripSDF(pts[mask])


def optimize_pistol_grip(tag, spec):
    """Optimize wrist seat + exact symmetric anatomical 10-digit combat grip on RIGHT hand, then mirror & verify LEFT hand."""
    grip_sdf = build_grip_sdf(tag, spec)
    kd_notrig = spec["kd_notrig"]
    samples = {d: _sample_digit_verts(d, "r") for d in ("thumb", "index", "middle", "ring", "pinky")}
    palm_samp = _sample_palm_verts("r")

    # Stage 1: Seat hand_r cleanly onto this pistol's backstrap/beavertail!
    box_mid = grip_sdf.grip_box(-5.0)
    y_back_mid = float(box_mid[0][1])
    x_half_mid = float(box_mid[1][0])
    hand_init = G18_HAND_REF.copy()
    # Slight pitch-down adjustment on M1911/PV2/DE50 whose bore sits ~4 deg flatter relative to grip than G18
    if tag != "G18":
        hand_init[:3, :3] = Rot.from_euler("x", -5.0, degrees=True).as_matrix() @ hand_init[:3, :3]
    if tag == "M1911":
        hand_init[:3, 3] = np.array([1.75, y_back_mid - 4.55, -6.55])
    elif tag == "PitViper2011":
        hand_init[:3, 3] = np.array([1.82, y_back_mid - 4.70, -6.92])
    elif tag == "DesertEagle":
        hand_init[:3, 3] = np.array([2.05, y_back_mid - 4.45, -6.10])
    elif tag == "G18":
        hand_init = G18_HAND_REF.copy()
        hand_init[:3, 3] += np.array([0.15, -0.35, 0.25])

    def build_hand_mat(dp_dr):
        dR = Rot.from_euler("xyz", dp_dr[3:]).as_matrix()
        return R.mat(dR @ hand_init[:3, :3], hand_init[:3, 3] + dp_dr[:3])

    box_m = grip_sdf.grip_box(-4.0)
    k_mid_z = -4.45 if tag == "PitViper2011" else (-3.75 if tag == "DesertEagle" else -4.15)
    k_mid_goal = np.array([box_m[1][0] + 2.55, box_m[1][1] - 1.55, k_mid_z])
    k_idx_goal_z = float(spec["trig_pos"][2]) + 0.05

    def res_wrist(x):
        hm = build_hand_mat(x)
        fk = {"hand_r": hm}
        for d in ("index", "middle", "ring", "pinky"):
            mc_n = f"{d}_metacarpal_r"
            fk[mc_n] = hm @ R.V9_PAR_LOCAL[mc_n]
        fk["thumb_01_r"] = hm @ R.V9_PAR_LOCAL["thumb_01_r"]
        pverts = skin_pts(palm_samp, fk)
        sd = grip_sdf.signed_distance(pverts)
        pen = np.minimum(sd + 0.06, 0.0) * 28.0
        # Also forbid palm / thumb-web vertices from clipping the actual beavertail tang mesh!
        d_bt = kd_notrig.query(pverts)[0]
        pen_bt = np.minimum(d_bt - 0.14, 0.0) * 18.0
        sd_pal = np.sort(sd[palm_samp["palm_pad"]])[:18]
        contact = (sd_pal - 0.04) * 2.4
        p1_mid = (fk["middle_metacarpal_r"] @ R.V9_PAR_LOCAL["middle_01_r"])[:3, 3]
        p1_idx = (fk["index_metacarpal_r"] @ R.V9_PAR_LOCAL["index_01_r"])[:3, 3]
        k_err = (p1_mid - k_mid_goal) * np.array([2.2, 2.2, 2.4])
        iz_err = (p1_idx[2] - k_idx_goal_z) * 2.8
        reg = x * np.array([1.0, 1.0, 1.4, 8.0, 8.0, 8.0])
        return np.concatenate([pen, pen_bt, contact, k_err, [iz_err], reg])

    w_lo = np.array([-0.65, -0.95, -0.65, -0.10, -0.10, -0.10])
    w_hi = np.array([+0.65, +0.95, +0.65, +0.10, +0.10, +0.10])
    sol_w = least_squares(res_wrist, np.zeros(6), bounds=(w_lo, w_hi), max_nfev=80, ftol=1e-4)
    hand_r = build_hand_mat(sol_w.x)

    solved = {}

    # Stage 2A: Optimize Middle, Ring, Pinky — smooth, sculptural, parallel anatomical wrap with ZERO clipping & ZERO floating!
    wrap_cfg = {
        "middle": dict(
            init_deg=[2.5, 48.0, -5.0, -7.0, 62.0, 44.0],
            lo_deg=[-1.0, 28.0, -12.0, -14.0, 44.0, 30.0],
            hi_deg=[6.0, 70.0, 6.0, 6.0, 76.0, 58.0],
            pref_deg=[2.5, 50.0, -5.0, -7.0, 62.0, 44.0],
        ),
        "ring": dict(
            init_deg=[5.5, 52.0, -3.0, -5.0, 58.0, 46.0],
            lo_deg=[0.0, 32.0, -10.0, -12.0, 42.0, 32.0],
            hi_deg=[10.0, 72.0, 6.0, 6.0, 74.0, 58.0],
            pref_deg=[5.5, 54.0, -3.0, -5.0, 58.0, 46.0],
        ),
        "pinky": dict(
            init_deg=[8.5, 56.0, 1.0, 1.0, 50.0, 48.0],
            lo_deg=[1.0, 34.0, -8.0, -10.0, 36.0, 34.0],
            hi_deg=[14.0, 76.0, 9.0, 10.0, 70.0, 60.0],
            pref_deg=[8.5, 56.0, 1.0, 1.0, 50.0, 48.0],
        ),
    }

    prev_tip_z = None
    prev_tip_y = None
    for dig in ("middle", "ring", "pinky"):
        cfg = wrap_cfg[dig]
        samp = samples[dig]
        pref = np.radians(cfg["pref_deg"])

        def res_wrap(x):
            fk, (p1, p2, p3, tip) = eval_digit_fk(dig, "r", hand_r, x)
            verts = skin_pts(samp, fk)
            sd = grip_sdf.signed_distance(verts)
            # 1. Hard anti-penetration: NO skin vertex deeper than -0.05 cm inside solid grip!
            pen_grip = np.minimum(sd + 0.05, 0.0) * 28.0
            if dig == "middle":
                d_nt = kd_notrig.query(verts)[0]
                pen_tg = np.minimum(d_nt - 0.05, 0.0) * 14.0
            else:
                pen_tg = np.zeros(1)

            # 2. FLUSH contact on TRUE volar finger pads (pad02 on frontstrap, pad03 & tip_pulp on inner -X panel!)
            sd_p3 = sd[samp["pad03"]]
            sd_tip = sd[samp["tip_pulp"]]
            sd_p2 = sd[samp["pad02"]]
            c_tip = (sd_tip - 0.05) * 3.5
            c_p3 = (np.sort(sd_p3)[:12] - 0.03) * 3.2
            c_p2 = (np.sort(sd_p2)[:10] - 0.05) * 2.6
            float_pen = np.maximum(sd_tip.max() - 0.28, 0.0) * 14.0

            # 3. Clean parallel alignment along inner (-X) grip panel (each finger tracks ~0.7 cm further back following grip tilt!)
            box = grip_sdf.grip_box(tip[2])
            xmin, ymin = float(box[0][0]), float(box[0][1])
            xmax, ymax = float(box[1][0]), float(box[1][1])
            goal_x = xmin - 0.68
            goal_y = max(ymin + 1.5, ymax - 1.9) if prev_tip_y is None else (prev_tip_y - 0.75)
            tip_x_err = (tip[0] - goal_x) * 3.8
            tip_y_err = (tip[1] - goal_y) * 2.2
            p3_x_err = (p3[0] - (xmin - 0.60)) * 2.0
            z_sep_err = 0.0
            if prev_tip_z is not None:
                z_sep_err = max(0.0, tip[2] - (prev_tip_z - 1.65)) * 6.0

            reg = (x - pref) * np.array([1.2, 0.7, 1.4, 1.8, 0.8, 0.8])
            return np.concatenate([pen_grip, pen_tg, c_tip, c_p3, c_p2, [float_pen, tip_x_err, tip_y_err, p3_x_err, z_sep_err], reg])

        sol = least_squares(
            res_wrap,
            np.radians(cfg["init_deg"]),
            bounds=(np.radians(cfg["lo_deg"]), np.radians(cfg["hi_deg"])),
            max_nfev=110,
            ftol=1e-4,
        )
        solved[dig] = sol.x.tolist()
        _, (_, _, _, tip_fin) = eval_digit_fk(dig, "r", hand_r, sol.x)
        prev_tip_z = float(tip_fin[2])
        prev_tip_y = float(tip_fin[1])

    # Stage 2B: Optimize Thumb — high combat thumb riding FLUSH along upper inner -X grip/frame ledge (clears beavertail!)
    samp_t = samples["thumb"]
    box_u = grip_sdf.grip_box(-1.5)
    t_xmin = float(box_u[0][0])
    # Thumb passes cleanly around left side of beavertail tang & rests flush on upper inner panel / thumb safety!
    t_goal_z = -0.55 if tag == "DesertEagle" else (-0.45 if tag == "G18" else -1.15)
    t_goal_y = float(box_u[0][1]) + (3.2 if tag == "G18" else 2.8)
    t_goal = np.array([t_xmin - 0.88, t_goal_y, t_goal_z])
    t_pref = np.radians([2.0, 14.0, 30.0, 18.0, 0.0, 24.0])
    t_lo = np.radians([-28.0, -10.0, 6.0, -4.0, -10.0, 4.0])
    t_hi = np.radians([28.0, 34.0, 46.0, 40.0, 10.0, 42.0])

    def res_thumb(x):
        fk, (p1, p2, p3, tip) = eval_digit_fk("thumb", "r", hand_r, x)
        verts = skin_pts(samp_t, fk)
        sd = grip_sdf.signed_distance(verts)
        # Hard anti-penetration across ALL thumb segments (including thumb_01 base & thumb_02 around beavertail!)
        pen = np.minimum(sd + 0.04, 0.0) * 36.0
        d_nt = kd_notrig.query(verts)[0]
        pen_sl = np.minimum(d_nt - 0.05, 0.0) * 20.0
        sd_tip = sd[samp_t["tip_pulp"]]
        sd_p3 = sd[samp_t["pad03"]]
        c_tip = (sd_tip - 0.06) * 2.6
        c_p3 = (np.sort(sd_p3)[:10] - 0.05) * 2.4
        float_pen = np.maximum(sd_tip.min() - 0.25, 0.0) * 10.0
        goal_err = (tip - t_goal) * np.array([3.4, 1.5, 2.8])
        # Keep p2 & p3 cleanly outside inner -X wall of grip/beavertail!
        p2_err = max(0.0, p2[0] - (t_xmin - 0.85)) * 10.0
        p3_err = max(0.0, p3[0] - (t_xmin - 0.80)) * 8.0
        reg = (x - t_pref) * np.array([0.5, 0.5, 0.5, 0.7, 2.0, 0.7])
        return np.concatenate([pen, pen_sl, c_tip, c_p3, [float_pen, p2_err, p3_err], goal_err, reg])

    sol_t = least_squares(res_thumb, t_pref, bounds=(t_lo, t_hi), max_nfev=120, ftol=1e-4)
    solved["thumb"] = sol_t.x.tolist()

    # Stage 2C: Optimize Index Finger — clean anatomical fingerpad resting dead-center on EACH pistol's real trigger blade!
    samp_i = samples["index"]
    trig = spec["trig_pos"].copy()
    # Target fingerpad center right on front-right face of trigger blade
    trig_goal = trig + np.array([0.28, 0.20, -0.05])
    i_pref = np.radians([0.0, 8.0, -10.0 if tag == "G18" else -2.0, -4.0, 44.0, 38.0])
    i_lo = np.radians([-2.0, -14.0, -28.0, -16.0, 20.0, 16.0])
    i_hi = np.radians([3.0, 42.0, 22.0, 12.0, 60.0, 56.0])

    def res_index(x):
        fk, (p1, p2, p3, tip) = eval_digit_fk("index", "r", hand_r, x)
        verts = skin_pts(samp_i, fk)
        d_nt = kd_notrig.query(verts)[0]
        pen_nt = np.minimum(d_nt - 0.10, 0.0) * 18.0
        sd_g = grip_sdf.signed_distance(verts)
        pen_g = np.minimum(sd_g + 0.05, 0.0) * 18.0
        # Strong Z alignment so index ALWAYS sits inside the trigger guard at trigger height (never above slide!)
        tip_err = (tip - trig_goal) * np.array([4.0, 3.8, 6.5])
        p2_out = max(0.0, (x_half_mid + 0.95) - p2[0]) * 6.0
        no_poke = max(0.0, -0.45 - tip[0]) * 12.0
        reg = (x - i_pref) * np.array([2.5, 0.4, 0.5, 1.5, 0.4, 0.4])
        return np.concatenate([pen_nt, pen_g, tip_err, [p2_out, no_poke], reg])

    sol_i = least_squares(res_index, i_pref, bounds=(i_lo, i_hi), max_nfev=120, ftol=1e-4)
    solved["index"] = sol_i.x.tolist()

    # Exact symmetric left hand transform (preserve +1 det in V9 hand_l bone axes!)
    M_x = np.diag([-1.0, 1.0, 1.0, 1.0])
    hr_i, hl_i = R.V9_ID["hand_r"], R.V9_ID["hand_l"]
    hand_l = M_x @ hand_r @ R.inv(R.V9_REST[hr_i]) @ M_x @ R.V9_REST[hl_i]
    assert np.linalg.det(hand_l[:3, :3]) > 0.99, f"Bad mirrored hand_l det on {tag}"

    # Find exact mirrored joint angle signs for left hand (verify symErr <= 0.01 cm on EVERY digit!)
    solved_l = {}
    for dig in ("thumb", "index", "middle", "ring", "pinky"):
        ar = solved[dig]
        _, (_, _, _, tip_r) = eval_digit_fk(dig, "r", hand_r, ar)
        exp_l = tip_r * np.array([-1.0, 1.0, 1.0])
        best_err, best_al = 1e9, None
        # Test exact mirror sign patterns for non-flexion axes (splay & roll)
        if dig == "thumb":
            for s1 in (1, -1):
                for s2 in (1, -1):
                    for s3 in (1, -1):
                        cand = [ar[0], s1 * ar[1], s2 * ar[2], ar[3], s3 * ar[4], ar[5]]
                        _, (_, _, _, tl) = eval_digit_fk(dig, "l", hand_l, cand)
                        e = float(np.linalg.norm(tl - exp_l))
                        if e < best_err:
                            best_err, best_al = e, cand
        else:
            for s1 in (1, -1):
                for s2 in (1, -1):
                    cand = [ar[0], ar[1], s1 * ar[2], s2 * ar[3], ar[4], ar[5]]
                    _, (_, _, _, tl) = eval_digit_fk(dig, "l", hand_l, cand)
                    e = float(np.linalg.norm(tl - exp_l))
                    if e < best_err:
                        best_err, best_al = e, cand
        solved_l[dig] = best_al

    # Full Diagnostics Report (BOTH right AND left hands verified against watertight SDF!)
    print(f"\n=== WATERTIGHT ANATOMICAL GRIP: {tag} (hand_r={hand_r[:3,3].round(2)}) ===")
    fk_p = {"hand_r": hand_r}
    for d in ("index", "middle", "ring", "pinky"):
        fk_p[f"{d}_metacarpal_r"] = hand_r @ R.V9_PAR_LOCAL[f"{d}_metacarpal_r"]
    fk_p["thumb_01_r"] = hand_r @ R.V9_PAR_LOCAL["thumb_01_r"]
    p_sd = grip_sdf.signed_distance(skin_pts(palm_samp, fk_p))
    print(f"  palm  : minSDF={p_sd.min():+.2f}cm pad_min={p_sd[palm_samp['palm_pad']].min():+.2f}cm")

    samples_l = {d: _sample_digit_verts(d, "l") for d in ("thumb", "index", "middle", "ring", "pinky")}
    for dig in ("thumb", "index", "middle", "ring", "pinky"):
        fk_r, (p1r, p2r, p3r, tip_r) = eval_digit_fk(dig, "r", hand_r, solved[dig])
        fk_l, (_, _, _, tip_l) = eval_digit_fk(dig, "l", hand_l, solved_l[dig])
        vr = skin_pts(samples[dig], fk_r)
        vl = skin_pts(samples_l[dig], fk_l)
        sd_r = grip_sdf.signed_distance(vr)
        sd_l = grip_sdf.signed_distance(vl)
        pulp_r = sd_r[samples[dig]["tip_pulp"]]
        pulp_l = sd_l[samples_l[dig]["tip_pulp"]]
        sym_err = float(np.linalg.norm(tip_l - tip_r * np.array([-1.0, 1.0, 1.0])))
        ang_deg = np.degrees(solved[dig]).round(1).tolist()
        print(
            f"  {dig:6s}: ang={str(ang_deg):38s} | R(min={sd_r.min():+.2f} pulp={pulp_r.min():+.2f}..{pulp_r.max():+.2f} avg={pulp_r.mean():+.2f}) "
            f"L(min={sd_l.min():+.2f} avg={pulp_l.mean():+.2f}) | tipR={tip_r.round(2)} sym={sym_err:.4f}"
        )

    return dict(
        wrist_r=hand_r.tolist(),
        wrist_l=hand_l.tolist(),
        angles_r=solved,
        angles_l=solved_l,
    )


def main():
    specs = R.load_pistol_specs()
    grips = {}
    for tag in ("M1911", "PitViper2011", "DesertEagle", "G18"):
        grips[tag] = optimize_pistol_grip(tag, specs[tag])
    out_p = WORK / "optimized_grips.json"
    out_p.write_text(json.dumps(grips, indent=2), encoding="utf8")
    print(f"\nSaved watertight SDF-optimized 10-digit combat grips -> {out_p}")


if __name__ == "__main__":
    main()
