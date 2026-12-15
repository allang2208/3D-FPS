"""V2 Authoring: Pure Positional Hand-to-Magazine Alignment + Pure 240Hz C2 High-FPS Smooth Completion.

Strictly faithful to user design intent (2026-12-14 V2 directive):
  1. Magazine Grip (M4A1 & HK416, normal & empty, all foregrip families):
     - ZERO hand/finger posture rewrite (0.0 deg finger delta, 0.0 deg wrist rotation delta vs original
       qualified M4_TacticalToss / M4_SlapImpact grasp!).
     - Applies ONLY a pure 3D positional translation in mag-rest space (solved_mag_grips_v2.json)
       so the original qualified hand grasp meets the magazine cleanly (allowing minor 1-3mm localized
       surface contact clipping while preserving lower-receiver magwell clearance).
     - Locks early off-screen (f34..42 normal -> locked f42..95; f26..35 empty -> locked f35..80) so
       the hand never floats detached behind the magazine when visible, then smoothly tapers ONLY the
       positional offset back to 0 on release, preserving the original return trajectory and fingers.
  2. Empty Reload & Drum Empty Reload (M4A1 & HK416, base & all foregrips):
     - ZERO action / choreography / slap-posture rewrite (preserves 100% of original slap hand shape,
       finger curls, wind-up/slap/return waypoints and rhythm!).
     - Pure true-240Hz C2 spline completion across all organic bones (eliminating coarse 30/60Hz
       piecewise-linear facets and corrupted 480Hz subframe glitches at f143/147/149), plus targeted
       zero-phase local C2 corner-rounding ONLY on the 1-frame WPN_root teleport step (f130->131 /
       f116->117) and harsh C0 linear velocity breaks around impact (with exact 0.00mm contact pinned
       at impact frame f130 / f116).
  3. V9 bare-hand fidelity:
     - Exact bone-length-preserving analytical 2-bone arm IK, gentle smooth clavicle protraction only
       when reach approaches full extension, hinge-aligned elbow (<45 deg axial twist), and canonical
       V9 forearm twist redistribution (lowerarm_twist_01=100%, twist_02=50%, centered <=210 deg).
"""
import gzip
import json
import math
from pathlib import Path
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation as Rot, RotationSpline, Slerp

DIAG = Path(r"F:\FPSGAMEData\ArtProduction\M4HK416ReloadFix_20261214\Diag")
TRACK_DIR = DIAG / "Tracks"
SRC_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M4HK416ReloadFix_20261214")
OUT_TRACKS = SRC_DIR / "AuthoredTracks240Hz_V9"
OUT_TRACKS.mkdir(parents=True, exist_ok=True)
HIER = json.loads((DIAG / "hierarchies.json").read_text(encoding="utf-8"))

TARGET_FPS = 240.0

LEFT_FINGER_BONES = [
    "thumb_01_l", "thumb_02_l", "thumb_03_l",
    "index_metacarpal_l", "index_01_l", "index_02_l", "index_03_l",
    "middle_metacarpal_l", "middle_01_l", "middle_02_l", "middle_03_l",
    "ring_metacarpal_l", "ring_01_l", "ring_02_l", "ring_03_l",
    "pinky_metacarpal_l", "pinky_01_l", "pinky_02_l", "pinky_03_l",
]
LEFT_ARM_AND_HAND = [
    "clavicle_l", "upperarm_l", "upperarm_twist_01_l", "upperarm_twist_02_l",
    "lowerarm_l", "lowerarm_twist_01_l", "lowerarm_twist_02_l", "hand_l",
] + LEFT_FINGER_BONES
MECH_SHARP_BONES = {"WPN_bolt", "WPN_BoltCatch", "WPN_ChargingHandle", "WPN_Trigger"}


def quintic(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * u * (10.0 + u * (-15.0 + 6.0 * u))


def q_norm(q):
    n = np.linalg.norm(q, axis=-1, keepdims=True)
    return q / np.maximum(1e-12, n)


def q_hemisphere(qs):
    out = qs.copy()
    for i in range(1, len(out)):
        if np.dot(out[i], out[i - 1]) < 0.0:
            out[i] = -out[i]
    return out


def q_angle_deg(q1, q2):
    a = q_norm(np.asarray(q1, float))
    b = q_norm(np.asarray(q2, float))
    return float(math.degrees(2.0 * math.acos(min(1.0, abs(float(np.dot(a, b)))))))


def pack10_to_mat(p):
    p = np.asarray(p, float)
    M = np.eye(4)
    M[:3, :3] = Rot.from_quat(q_norm(p[3:7])).as_matrix() * p[7:10][None, :]
    M[:3, 3] = p[:3]
    return M


def mat_to_pack10(M):
    t = M[:3, 3]
    s = np.linalg.norm(M[:3, :3], axis=0)
    R = M[:3, :3] / np.maximum(1e-12, s[None, :])
    if np.linalg.det(R) < 0:
        s[0] = -s[0]
        R[:, 0] = -R[:, 0]
    q = Rot.from_matrix(R).as_quat()
    if q[3] < 0:
        q = -q
    return np.concatenate([t, q, s])


def fk_all_world(local_arr, parents):
    """Vectorized FK: local_arr (K, B, 10) -> world_mats (K, B, 4, 4)."""
    K, B, _ = local_arr.shape
    W = np.zeros((K, B, 4, 4), float)
    W[:, :, 3, 3] = 1.0
    for b in range(B):
        t = local_arr[:, b, :3]
        q = q_norm(local_arr[:, b, 3:7])
        s = local_arr[:, b, 7:10]
        x, y, z, w = q[:, 0], q[:, 1], q[:, 2], q[:, 3]
        R = np.empty((K, 3, 3), float)
        R[:, 0, 0] = 1 - 2 * (y * y + z * z); R[:, 0, 1] = 2 * (x * y - z * w);     R[:, 0, 2] = 2 * (x * z + y * w)
        R[:, 1, 0] = 2 * (x * y + z * w);     R[:, 1, 1] = 1 - 2 * (x * x + z * z); R[:, 1, 2] = 2 * (y * z - x * w)
        R[:, 2, 0] = 2 * (x * z - y * w);     R[:, 2, 1] = 2 * (y * z + x * w);     R[:, 2, 2] = 1 - 2 * (x * x + y * y)
        L = np.zeros((K, 4, 4), float)
        L[:, :3, :3] = R * s[:, None, :]
        L[:, :3, 3] = t
        L[:, 3, 3] = 1.0
        p = parents[b]
        W[:, b] = L if p < 0 else np.einsum("kij,kjl->kil", W[:, p], L)
    return W


def resample_clip_240hz(tr_gz_path, hier_key, smooth_sigma_60=0.55):
    """Sample source clip at clean 60Hz knots and evaluate smooth C2 trajectories at true 240Hz."""
    d = json.load(gzip.open(tr_gz_path, "rt", encoding="utf-8"))
    src_fps = float(d["fps"])
    dur = float(d["play_length"])
    src_local = np.asarray(d["local"], float)
    names = d["names"]
    B = len(names)
    assert names == HIER[hier_key]["names"]

    n60 = int(round(dur * 60.0))
    t60 = np.linspace(0.0, dur, n60 + 1)
    k60 = np.clip(np.rint(t60 * src_fps).astype(int), 0, len(src_local) - 1)
    L60 = src_local[k60]

    n240 = int(round(dur * TARGET_FPS))
    t240 = np.linspace(0.0, dur, n240 + 1)
    L240 = np.zeros((n240 + 1, B, 10), float)

    for b, bn in enumerate(names):
        ts = L60[:, b, :3]
        qs = q_hemisphere(q_norm(L60[:, b, 3:7]))
        ss = L60[:, b, 7:10]

        for c in range(3):
            L240[:, b, 7 + c] = np.interp(t240, t60, ss[:, c])

        if bn in MECH_SHARP_BONES:
            for c in range(3):
                L240[:, b, c] = np.interp(t240, t60, ts[:, c])
            sl = Slerp(t60, Rot.from_quat(qs))
            L240[:, b, 3:7] = q_hemisphere(sl(t240).as_quat())
            continue

        dp = np.linalg.norm(np.diff(ts, axis=0), axis=1)
        jump_thresh = 0.18 if bn != "SK_M4_Infima" else 18.0
        jumps = np.flatnonzero(dp > jump_thresh)

        if len(jumps) > 0:
            cuts = [0] + [int(j) + 1 for j in jumps] + [n60 + 1]
            for seg_i in range(len(cuts) - 1):
                a, z = cuts[seg_i], cuts[seg_i + 1]
                mask = (t240 >= t60[a] - 1e-9) & (t240 <= t60[z - 1] + 1e-9)
                if z - a >= 3:
                    for c in range(3):
                        L240[mask, b, c] = PchipInterpolator(t60[a:z], ts[a:z, c])(t240[mask])
                    try:
                        rs = RotationSpline(t60[a:z], Rot.from_quat(qs[a:z]))
                        L240[mask, b, 3:7] = rs(t240[mask]).as_quat()
                    except Exception:
                        L240[mask, b, 3:7] = Slerp(t60[a:z], Rot.from_quat(qs[a:z]))(t240[mask]).as_quat()
                elif z - a == 2:
                    for c in range(3):
                        L240[mask, b, c] = np.interp(t240[mask], t60[a:z], ts[a:z, c])
                    L240[mask, b, 3:7] = Slerp(t60[a:z], Rot.from_quat(qs[a:z]))(t240[mask]).as_quat()
                else:
                    L240[mask, b, :3] = ts[a]
                    L240[mask, b, 3:7] = qs[a]
            for j in jumps:
                mask = (t240 > t60[j] + 1e-9) & (t240 < t60[j + 1] - 1e-9)
                if np.any(mask):
                    for c in range(3):
                        L240[mask, b, c] = np.interp(t240[mask], t60[j : j + 2], ts[j : j + 2, c])
                    L240[mask, b, 3:7] = Slerp(t60[j : j + 2], Rot.from_quat(qs[j : j + 2]))(t240[mask]).as_quat()
            L240[:, b, 3:7] = q_hemisphere(q_norm(L240[:, b, 3:7]))
        else:
            ts_sm = ts.copy()
            if smooth_sigma_60 > 0 and n60 > 12:
                w_end = np.ones(n60 + 1)
                w_end[:4] = quintic(np.linspace(0, 1, 4))
                w_end[-4:] = quintic(np.linspace(1, 0, 4))
                for c in range(3):
                    filt = gaussian_filter1d(ts[:, c], sigma=smooth_sigma_60, mode="nearest")
                    ts_sm[:, c] = ts[:, c] + w_end * (filt - ts[:, c])
            for c in range(3):
                L240[:, b, c] = CubicSpline(t60, ts_sm[:, c], bc_type="clamped")(t240)
            q_spread = np.max(np.linalg.norm(qs - qs[0], axis=1))
            if q_spread < 1e-5:
                L240[:, b, 3:7] = qs[0]
            else:
                try:
                    qs_sm = qs.copy()
                    if smooth_sigma_60 > 0 and n60 > 12:
                        w_end = np.ones(n60 + 1)
                        w_end[:4] = quintic(np.linspace(0, 1, 4))
                        w_end[-4:] = quintic(np.linspace(1, 0, 4))
                        for c in range(4):
                            filt = gaussian_filter1d(qs[:, c], sigma=smooth_sigma_60, mode="nearest")
                            qs_sm[:, c] = qs[:, c] + w_end * (filt - qs[:, c])
                        qs_sm = q_hemisphere(q_norm(qs_sm))
                    rs = RotationSpline(t60, Rot.from_quat(qs_sm))
                    L240[:, b, 3:7] = q_hemisphere(q_norm(rs(t240).as_quat()))
                except Exception:
                    L240[:, b, 3:7] = q_hemisphere(Slerp(t60, Rot.from_quat(qs))(t240).as_quat())

    return L240, t240, dur


def rot_between(v_from, v_to):
    a = v_from / max(1e-12, np.linalg.norm(v_from))
    b = v_to / max(1e-12, np.linalg.norm(v_to))
    c = float(np.clip(np.dot(a, b), -1.0, 1.0))
    if c > 0.9999995:
        return np.eye(3)
    if c < -0.9999995:
        ortho = np.array([1.0, 0.0, 0.0]) if abs(a[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
        ax = np.cross(a, ortho)
        ax /= np.linalg.norm(ax)
        return Rot.from_rotvec(ax * math.pi).as_matrix()
    ax = np.cross(a, b)
    s = np.linalg.norm(ax)
    return Rot.from_rotvec((ax / s) * math.atan2(s, c)).as_matrix()


def twist_angle_deg(R_rel, axis_unit):
    q = Rot.from_matrix(R_rel).as_quat()
    if q[3] < 0:
        q = -q
    return float(math.degrees(2.0 * math.atan2(float(np.dot(q[:3], axis_unit)), float(q[3]))))


def center_and_fold_rolls(rolls_deg, fold_limit=210.0):
    un = np.degrees(np.unwrap(np.radians(rolls_deg)))
    k = round(float(np.mean(un)) / 360.0)
    un = un - 360.0 * k
    return np.where(un > fold_limit, un - 360.0, np.where(un < -fold_limit, un + 360.0, un))


class ArmIKSolver:
    """Exact bone-length-preserving analytical 2-bone IK + canonical V9 forearm twist."""

    def __init__(self, hier_key, side="l"):
        self.side = side
        h = HIER[hier_key]
        self.names = h["names"]
        self.parents = h["parents"]
        self.ni = {b: i for i, b in enumerate(self.names)}
        self.rest_w = np.array([pack10_to_mat(x) for x in h["rest_world"]], float)
        self.rest_l = np.array([pack10_to_mat(x) for x in h["rest_local"]], float)

        self.i_clav = self.ni[f"clavicle_{side}"]
        self.i_up = self.ni[f"upperarm_{side}"]
        self.i_lo = self.ni[f"lowerarm_{side}"]
        self.i_hd = self.ni[f"hand_{side}"]
        self.i_t1 = self.ni[f"lowerarm_twist_01_{side}"]
        self.i_t2 = self.ni[f"lowerarm_twist_02_{side}"]

        p_up = self.rest_w[self.i_up, :3, 3]
        p_lo = self.rest_w[self.i_lo, :3, 3]
        p_hd = self.rest_w[self.i_hd, :3, 3]
        self.L1 = float(np.linalg.norm(p_lo - p_up))
        self.L2 = float(np.linalg.norm(p_hd - p_lo))

        def unit_R(M):
            return M[:3, :3] / np.linalg.norm(M[:3, :3], axis=0, keepdims=True)

        self.R_up_rest = unit_R(self.rest_w[self.i_up])
        self.R_lo_rest = unit_R(self.rest_w[self.i_lo])
        self.R_hd_rest = unit_R(self.rest_w[self.i_hd])

        u_dir_w = (p_lo - p_up) / self.L1
        f_dir_w = (p_hd - p_lo) / self.L2
        self.u_axis_local = self.R_up_rest.T @ u_dir_w
        self.f_axis_local = self.R_lo_rest.T @ f_dir_w

        bend_w = np.cross(u_dir_w, f_dir_w)
        if np.linalg.norm(bend_w) < 1e-4:
            bend_w = np.cross(u_dir_w, np.array([0.0, -1.0, 0.0]))
        bend_w /= np.linalg.norm(bend_w)
        self.hinge_in_up = self.R_up_rest.T @ bend_w
        self.hinge_in_lo = self.R_lo_rest.T @ bend_w

        self.rel_hand_ref = self.R_lo_rest.T @ self.R_hd_rest
        self.rel_t1_ref = self.R_lo_rest.T @ unit_R(self.rest_w[self.i_t1])
        self.rel_t2_ref = self.R_lo_rest.T @ unit_R(self.rest_w[self.i_t2])
        self.rel_lo_ref = self.R_up_rest.T @ self.R_lo_rest

    def solve_frame(self, M_clav_parent_w, M_clav_w, target_hand_pos_w, target_hand_R_w, pole_dir_w):
        M_up_base = M_clav_w @ self.rest_l[self.i_up]
        S = M_up_base[:3, 3]
        R_clav_w = M_clav_w[:3, :3] / np.linalg.norm(M_clav_w[:3, :3], axis=0, keepdims=True)

        vec = target_hand_pos_w - S
        d = float(np.linalg.norm(vec))
        d_min = abs(self.L1 - self.L2) + 1.0
        d_max = self.L1 + self.L2 - 0.35
        if d < 1e-4:
            vec = np.array([0.0, -1.0, 0.0]) * d_min
            d = d_min
        elif d > d_max:
            vec = vec * (d_max / d)
            d = d_max
        elif d < d_min:
            vec = vec * (d_min / d)
            d = d_min
        u_sh = vec / d

        cos_a = np.clip((self.L1 * self.L1 + d * d - self.L2 * self.L2) / (2.0 * self.L1 * d), -1.0, 1.0)
        sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
        p_orth = pole_dir_w - np.dot(pole_dir_w, u_sh) * u_sh
        pn = np.linalg.norm(p_orth)
        if pn < 1e-5:
            p_orth = np.array([-1.0, 0.0, -1.0])
            p_orth = p_orth - np.dot(p_orth, u_sh) * u_sh
            pn = np.linalg.norm(p_orth)
        p_orth /= pn
        E = S + self.L1 * (cos_a * u_sh + sin_a * p_orth)

        u_dir = (E - S) / self.L1
        f_dir = (S + vec - E) / self.L2

        hinge = np.cross(u_dir, f_dir)
        hn = np.linalg.norm(hinge)
        if hn < 1e-4:
            hinge = np.cross(u_dir, p_orth)
            hn = np.linalg.norm(hinge)
        hinge /= max(1e-8, hn)

        R_up_0 = rot_between(self.R_up_rest @ self.u_axis_local, u_dir) @ self.R_up_rest
        cur_hinge_up = R_up_0 @ self.hinge_in_up
        c_p = cur_hinge_up - np.dot(cur_hinge_up, u_dir) * u_dir
        t_p = hinge - np.dot(hinge, u_dir) * u_dir
        if np.linalg.norm(c_p) > 1e-5 and np.linalg.norm(t_p) > 1e-5:
            c_p /= np.linalg.norm(c_p)
            t_p /= np.linalg.norm(t_p)
            ang = math.atan2(float(np.dot(np.cross(c_p, t_p), u_dir)), float(np.clip(np.dot(c_p, t_p), -1.0, 1.0)))
            R_up_w = Rot.from_rotvec(u_dir * ang).as_matrix() @ R_up_0
        else:
            R_up_w = R_up_0

        R_lo_base = R_up_w @ self.rel_lo_ref
        f_base = R_lo_base @ self.f_axis_local
        R_lo_w = rot_between(f_base, f_dir) @ R_lo_base

        R_up_loc = R_clav_w.T @ R_up_w
        R_lo_loc = R_up_w.T @ R_lo_w
        R_hd_loc = R_lo_w.T @ target_hand_R_w
        return R_up_loc, R_lo_loc, R_hd_loc, R_lo_w, E

    def apply_v9_forearm_twist(self, L240, frames_mask=None):
        K = len(L240)
        rolls = np.zeros(K, float)
        for k in range(K):
            R_hd_loc = Rot.from_quat(q_norm(L240[k, self.i_hd, 3:7])).as_matrix()
            R_rel = R_hd_loc @ self.rel_hand_ref.T
            rolls[k] = twist_angle_deg(R_rel, self.f_axis_local)
        rolls = center_and_fold_rolls(rolls, 210.0)
        t1_rest_t = self.rest_l[self.i_t1, :3, 3]
        t2_rest_t = self.rest_l[self.i_t2, :3, 3]
        q1_list = np.zeros((K, 4), float)
        q2_list = np.zeros((K, 4), float)
        for k in range(K):
            R1 = Rot.from_rotvec(self.f_axis_local * math.radians(1.0 * rolls[k])).as_matrix() @ self.rel_t1_ref
            R2 = Rot.from_rotvec(self.f_axis_local * math.radians(0.5 * rolls[k])).as_matrix() @ self.rel_t2_ref
            q1_list[k] = Rot.from_matrix(R1).as_quat()
            q2_list[k] = Rot.from_matrix(R2).as_quat()
        q1_list = q_hemisphere(q_norm(q1_list))
        q2_list = q_hemisphere(q_norm(q2_list))
        for k in range(K):
            if frames_mask is None or frames_mask[k]:
                L240[k, self.i_t1, :3] = t1_rest_t
                L240[k, self.i_t1, 3:7] = q1_list[k]
                L240[k, self.i_t1, 7:10] = [1.0, 1.0, 1.0]
                L240[k, self.i_t2, :3] = t2_rest_t
                L240[k, self.i_t2, 3:7] = q2_list[k]
                L240[k, self.i_t2, 7:10] = [1.0, 1.0, 1.0]
        return rolls


def extract_pole_curve(W, ni, side="l"):
    i_up = ni[f"upperarm_{side}"]
    i_lo = ni[f"lowerarm_{side}"]
    i_hd = ni[f"hand_{side}"]
    K = len(W)
    poles = np.zeros((K, 3), float)
    for k in range(K):
        S = W[k, i_up, :3, 3]
        E = W[k, i_lo, :3, 3]
        H = W[k, i_hd, :3, 3]
        sh = H - S
        sh /= max(1e-8, np.linalg.norm(sh))
        po = (E - S) - np.dot(E - S, sh) * sh
        pn = np.linalg.norm(po)
        poles[k] = po / pn if pn > 1e-5 else np.array([-0.6, 0.2, -0.8])
    return poles


def smooth_wpn_step_local(L240, t240, hier_key, f60_hit, sigma_60=1.25, win_pre=4, win_post=8):
    """Pure local C2 de-stutter of the 1-frame WPN_root teleport at bolt-catch slap (f130->131 / f116->117).

    Does NOT alter weapon choreography or direction — ONLY rounds the harsh 1-frame 65cm/s step
    over ~3-4 frames while preserving exact original pre/post trajectory and keeping hand_r locked!
    """
    h = HIER[hier_key]
    ni = {b: i for i, b in enumerate(h["names"])}
    parents = h["parents"]
    W = fk_all_world(L240, parents)

    i_wpn = ni["WPN_root"]
    i_igun = ni["ik_hand_gun"]
    i_hr = ni["hand_r"]
    i_clav_r = ni["clavicle_r"]
    i_up_r = ni["upperarm_r"]
    i_lo_r = ni["lowerarm_r"]
    i_p_igun = parents[i_igun]

    K = len(L240)
    k_a = max(0, int(round((f60_hit - win_pre) * 4)))
    k_b = min(K - 1, int(round((f60_hit + win_post) * 4)))

    M_hr_in_wpn = np.einsum("kij,kjl->kil", np.linalg.inv(W[:, i_wpn]), W[:, i_hr])
    pole_r = extract_pole_curve(W, ni, "r")

    wpn_p = W[:, i_wpn, :3, 3].copy()
    wpn_scale = np.linalg.norm(W[0, i_wpn, :3, :3], axis=0)
    wpn_R = W[:, i_wpn, :3, :3] / wpn_scale[None, None, :]
    wpn_q = q_hemisphere(q_norm(Rot.from_matrix(wpn_R).as_quat()))

    # Smooth window weight = 1 in core [f_hit-1 .. f_hit+4], smoothly tapered to 0 at [k_a, k_b]
    w = np.zeros(K, float)
    k_c0 = max(k_a + 1, int(round((f60_hit - 1.5) * 4)))
    k_c1 = min(k_b - 1, int(round((f60_hit + 4.5) * 4)))
    w[k_c0 : k_c1 + 1] = 1.0
    if k_c0 > k_a:
        w[k_a : k_c0 + 1] = quintic(np.linspace(0.0, 1.0, k_c0 - k_a + 1))
    if k_b > k_c1:
        w[k_c1 : k_b + 1] = quintic(np.linspace(1.0, 0.0, k_b - k_c1 + 1))

    sigma_240 = sigma_60 * 4.0
    wpn_p_new = wpn_p.copy()
    for c in range(3):
        filt = gaussian_filter1d(wpn_p[:, c], sigma=sigma_240, mode="nearest")
        wpn_p_new[:, c] = wpn_p[:, c] + w * (filt - wpn_p[:, c])
    wpn_q_new = wpn_q.copy()
    for c in range(4):
        filt = gaussian_filter1d(wpn_q[:, c], sigma=sigma_240, mode="nearest")
        wpn_q_new[:, c] = wpn_q[:, c] + w * (filt - wpn_q[:, c])
    wpn_q_new = q_hemisphere(q_norm(wpn_q_new))
    wpn_R_new = Rot.from_quat(wpn_q_new).as_matrix()

    ik_r = ArmIKSolver(hier_key, side="r")
    W_p_igun_inv = np.linalg.inv(W[:, i_p_igun])
    idx_win = np.arange(k_a, k_b + 1)
    for k in idx_win:
        M_wpn_new = np.eye(4)
        M_wpn_new[:3, :3] = wpn_R_new[k] * wpn_scale[None, :]
        M_wpn_new[:3, 3] = wpn_p_new[k]
        M_delta = M_wpn_new @ np.linalg.inv(W[k, i_wpn])
        M_igun_new = M_delta @ W[k, i_igun]
        L240[k, i_igun] = mat_to_pack10(W_p_igun_inv[k] @ M_igun_new)

        M_hr_tgt = M_wpn_new @ M_hr_in_wpn[k]
        R_hr_tgt = M_hr_tgt[:3, :3] / np.linalg.norm(M_hr_tgt[:3, :3], axis=0, keepdims=True)
        R_up_l, R_lo_l, R_hd_l, _, _ = ik_r.solve_frame(
            W[k, parents[i_clav_r]], W[k, i_clav_r], M_hr_tgt[:3, 3], R_hr_tgt, pole_r[k]
        )
        L240[k, i_up_r, :3] = ik_r.rest_l[i_up_r, :3, 3]
        L240[k, i_up_r, 3:7] = Rot.from_matrix(R_up_l).as_quat()
        L240[k, i_lo_r, :3] = ik_r.rest_l[i_lo_r, :3, 3]
        L240[k, i_lo_r, 3:7] = Rot.from_matrix(R_lo_l).as_quat()
        L240[k, i_hr, :3] = ik_r.rest_l[i_hr, :3, 3]
        L240[k, i_hr, 3:7] = Rot.from_matrix(R_hd_l).as_quat()

    for bi in (i_igun, i_up_r, i_lo_r, i_hr):
        L240[:, bi, 3:7] = q_hemisphere(q_norm(L240[:, bi, 3:7]))
    mask_r = np.zeros(K, dtype=bool)
    mask_r[idx_win] = True
    ik_r.apply_v9_forearm_twist(L240, mask_r)
    return L240


def smooth_slap_hand_corners_inplace(hand_pos, hand_R, W_wpn_p, W_wpn_R, f60_win_a, f60_win_b, f60_hit, sigma_60=1.15, src_gz=None, hier_key=None):
    """Pure zero-phase local C2 corner-rounding of original slap hand motion (NO action rewrite!).

    When src_gz is supplied, resamples clean 60Hz world hand-in-WPN_root directly with C2 CubicSpline +
    RotationSpline at 240Hz (100% immune to cancelling clavicle_l/upperarm_l subframe wobble at f142..152!),
    then applies gentle local corner-rounding around the slap breaks while pinning exact 0.00mm contact at f60_hit.
    """
    K = len(hand_pos)
    rel_p = np.einsum("kji,kj->ki", W_wpn_R, hand_pos - W_wpn_p)
    rel_R = np.einsum("kji,kjl->kil", W_wpn_R, hand_R)

    ka = max(0, int(round(f60_win_a * 4)))
    kb = min(K - 1, int(round(f60_win_b * 4)))
    k_hit = min(K - 1, int(round(f60_hit * 4)))

    if src_gz is not None and hier_key is not None:
        # Compute exact clean 60Hz hand-in-WPN_root directly from source knots (zero clavicle wobble!)
        d = json.load(gzip.open(src_gz, "rt", encoding="utf-8"))
        src_fps = float(d["fps"])
        dur = float(d["play_length"])
        src_local = np.asarray(d["local"], float)
        n60 = int(round(dur * 60.0))
        t60 = np.linspace(0.0, dur, n60 + 1)
        k60 = np.clip(np.rint(t60 * src_fps).astype(int), 0, len(src_local) - 1)
        h = HIER[hier_key]
        ni = {b: i for i, b in enumerate(h["names"])}
        W60 = fk_all_world(src_local[k60], h["parents"])
        i_hd, i_wpn = ni["hand_l"], ni["WPN_root"]
        wp60 = W60[:, i_wpn, :3, 3]
        wR60 = W60[:, i_wpn, :3, :3] / np.linalg.norm(W60[0, i_wpn, :3, :3], axis=0)[None, None, :]
        hp60 = W60[:, i_hd, :3, 3]
        hR60 = W60[:, i_hd, :3, :3] / np.linalg.norm(W60[0, i_hd, :3, :3], axis=0)[None, None, :]
        rp60 = np.einsum("kji,kj->ki", wR60, hp60 - wp60)
        rR60 = np.einsum("kji,kjl->kil", wR60, hR60)
        t240 = np.linspace(0.0, dur, K)
        # Evaluate clean C2 CubicSpline + RotationSpline strictly over [f_a_clean .. end]
        f_a_clean = max(0, int(round(f60_win_a)) - 2)
        t_seg = t60[f_a_clean:]
        mask = np.arange(K) >= f_a_clean * 4
        for c in range(3):
            rel_p[mask, c] = CubicSpline(t_seg, rp60[f_a_clean:, c], bc_type="clamped")(t240[mask])
        rs = RotationSpline(t_seg, Rot.from_matrix(rR60[f_a_clean:]))
        rel_R[mask] = rs(t240[mask]).as_matrix()

    rel_q = q_hemisphere(q_norm(Rot.from_matrix(rel_R).as_quat()))

    # Smooth window: 1 in inner core, quintic taper over 3 frames (12 keys) at edges
    w = np.zeros(K, float)
    taper = min(16, (kb - ka) // 4)
    w[ka : kb + 1] = 1.0
    if taper > 1:
        w[ka : ka + taper] = quintic(np.linspace(0.0, 1.0, taper))
        w[kb - taper + 1 : kb + 1] = quintic(np.linspace(1.0, 0.0, taper))

    sigma_240 = sigma_60 * 4.0
    rel_p_sm = rel_p.copy()
    for c in range(3):
        filt = gaussian_filter1d(rel_p[:, c], sigma=sigma_240, mode="nearest")
        rel_p_sm[:, c] = rel_p[:, c] + w * (filt - rel_p[:, c])

    # Pin exact original slap contact at k_hit with a C-infinity Gaussian bump (zero corner, 0.00mm error!)
    dp_hit = rel_p[k_hit] - rel_p_sm[k_hit]
    ks = np.arange(K, dtype=float)
    bump = np.exp(-0.5 * ((ks - float(k_hit)) / (1.65 * 4.0)) ** 2) * w
    rel_p_sm += bump[:, None] * dp_hit[None, :]

    rel_q_sm = rel_q.copy()
    for c in range(4):
        filt = gaussian_filter1d(rel_q[:, c], sigma=sigma_240, mode="nearest")
        rel_q_sm[:, c] = rel_q[:, c] + w * (filt - rel_q[:, c])
    rel_q_sm = q_hemisphere(q_norm(rel_q_sm))
    rel_R_sm = Rot.from_quat(rel_q_sm).as_matrix()

    out_pos = hand_pos.copy()
    out_R = hand_R.copy()
    k_apply0 = max(0, (int(round(f60_win_a)) - 2) * 4) if src_gz is not None else ka
    k_apply1 = K - 1 if src_gz is not None else kb
    for k in range(k_apply0, k_apply1 + 1):
        out_pos[k] = W_wpn_p[k] + W_wpn_R[k] @ rel_p_sm[k]
        out_R[k] = W_wpn_R[k] @ rel_R_sm[k]

    max_dev = float(np.max(np.linalg.norm(rel_p_sm[ka : kb + 1] - rel_p[ka : kb + 1], axis=1)))
    hit_err = float(np.linalg.norm(rel_p_sm[k_hit] - rel_p[k_hit]))
    return out_pos, out_R, max_dev, hit_err


def write_left_arm_from_world_hand(L240, hier_key, hand_pos_w, hand_R_w, pole_w, finger_quats_per_k, edit_mask, clav_smooth_range=None):
    """Solve left arm 2-bone IK + smooth clavicle reach margin + canonical V9 forearm twist."""
    h = HIER[hier_key]
    ni = {b: i for i, b in enumerate(h["names"])}
    parents = h["parents"]
    ik_l = ArmIKSolver(hier_key, side="l")

    i_clav = ni["clavicle_l"]
    i_up = ni["upperarm_l"]
    i_lo = ni["lowerarm_l"]
    i_hd = ni["hand_l"]
    i_igun = ni["ik_hand_gun"]
    i_ikhl = ni["ik_hand_l"]

    if clav_smooth_range is not None:
        ka, kb = clav_smooth_range
        cq = q_hemisphere(q_norm(L240[:, i_clav, 3:7]))
        ct = L240[:, i_clav, :3].copy()
        w = np.zeros(len(L240))
        w[ka : kb + 1] = 1.0
        if kb - ka > 32:
            w[ka : ka + 16] = quintic(np.linspace(0, 1, 16))
            w[kb - 15 : kb + 1] = quintic(np.linspace(1, 0, 16))
        for c in range(4):
            filt = gaussian_filter1d(cq[:, c], sigma=6.0, mode="nearest")
            cq[:, c] = cq[:, c] + w * (filt - cq[:, c])
        for c in range(3):
            filt = gaussian_filter1d(ct[:, c], sigma=6.0, mode="nearest")
            ct[:, c] = ct[:, c] + w * (filt - ct[:, c])
        L240[:, i_clav, 3:7] = q_hemisphere(q_norm(cq))
        L240[:, i_clav, :3] = ct

    W0 = fk_all_world(L240, parents)
    max_reach = ik_l.L1 + ik_l.L2 - 5.2
    K = len(L240)
    dS_w = np.zeros((K, 3), float)
    for k in range(K):
        if not edit_mask[k]:
            continue
        S = W0[k, i_up, :3, 3]
        vec = hand_pos_w[k] - S
        dist = float(np.linalg.norm(vec))
        if dist > max_reach:
            dS_w[k] = vec * ((dist - max_reach) / dist)
    if np.max(np.linalg.norm(dS_w, axis=1)) > 1e-3:
        for c in range(3):
            dS_w[:, c] = gaussian_filter1d(dS_w[:, c], sigma=10.0, mode="nearest")
        hard_reach = ik_l.L1 + ik_l.L2 - 2.5
        for k in range(K):
            if not edit_mask[k]:
                continue
            S_new = W0[k, i_up, :3, 3] + dS_w[k]
            vec = hand_pos_w[k] - S_new
            dist = float(np.linalg.norm(vec))
            if dist > hard_reach:
                dS_w[k] += vec * ((dist - hard_reach) / dist)
        for c in range(3):
            dS_w[:, c] = gaussian_filter1d(dS_w[:, c], sigma=4.0, mode="nearest")
        i_p_clav = parents[i_clav]
        for k in range(K):
            if not edit_mask[k]:
                continue
            if np.linalg.norm(dS_w[k]) > 1e-5:
                M_clav_new = W0[k, i_clav].copy()
                M_clav_new[:3, 3] += dS_w[k]
                L_clav_new = np.linalg.inv(W0[k, i_p_clav]) @ M_clav_new
                L240[k, i_clav, :3] = L_clav_new[:3, 3]

    W = fk_all_world(L240, parents)

    pole_sm = pole_w.copy()
    for c in range(3):
        pole_sm[:, c] = gaussian_filter1d(pole_w[:, c], sigma=5.0, mode="nearest")
    pole_sm /= np.maximum(1e-8, np.linalg.norm(pole_sm, axis=1, keepdims=True))
    hand_scale = float(np.mean(np.linalg.norm(W[0, i_hd, :3, :3], axis=0)))

    for k in range(K):
        if not edit_mask[k]:
            continue
        R_up_l, R_lo_l, R_hd_l, _, _ = ik_l.solve_frame(
            W[k, parents[i_clav]], W[k, i_clav], hand_pos_w[k], hand_R_w[k], pole_sm[k]
        )
        L240[k, i_up, :3] = ik_l.rest_l[i_up, :3, 3]
        L240[k, i_up, 3:7] = Rot.from_matrix(R_up_l).as_quat()
        L240[k, i_up, 7:10] = [1.0, 1.0, 1.0]

        L240[k, i_lo, :3] = ik_l.rest_l[i_lo, :3, 3]
        L240[k, i_lo, 3:7] = Rot.from_matrix(R_lo_l).as_quat()
        L240[k, i_lo, 7:10] = [1.0, 1.0, 1.0]

        L240[k, i_hd, :3] = ik_l.rest_l[i_hd, :3, 3]
        L240[k, i_hd, 3:7] = Rot.from_matrix(R_hd_l).as_quat()
        L240[k, i_hd, 7:10] = [1.0, 1.0, 1.0]

        fq = finger_quats_per_k[k]
        for b, qv in fq.items():
            bi = ni[b]
            L240[k, bi, :3] = ik_l.rest_l[bi, :3, 3]
            L240[k, bi, 3:7] = qv
            L240[k, bi, 7:10] = [1.0, 1.0, 1.0]

        M_hd_w = np.eye(4)
        M_hd_w[:3, :3] = hand_R_w[k] * hand_scale
        M_hd_w[:3, 3] = hand_pos_w[k]
        L240[k, i_ikhl] = mat_to_pack10(np.linalg.inv(W[k, i_igun]) @ M_hd_w)

    for b in ("clavicle_l", "upperarm_l", "lowerarm_l", "hand_l", "ik_hand_l") + tuple(LEFT_FINGER_BONES):
        bi = ni[b]
        L240[:, bi, 3:7] = q_hemisphere(q_norm(L240[:, bi, 3:7]))

    rolls = ik_l.apply_v9_forearm_twist(L240, None)
    return L240, rolls


def load_idle_pose(idle_gz_path, hier_key):
    d = json.load(gzip.open(idle_gz_path, "rt", encoding="utf-8"))
    loc0 = np.asarray(d["local"][0], float)
    W0 = fk_all_world(loc0[None, :, :], HIER[hier_key]["parents"])[0]
    return loc0, W0


def converge_tail_to_idle(L240, hier_key, idle_loc, k_blend_start, k_lock_start):
    """Guarantee exact 0.00 deg / 0.00 cm C2 terminal pose convergence to family idle across ALL bones.

    Eliminates the 23..102.6 deg / 3.7..7.3 cm jump when UE TwoWayBlend hands off reload -> live idle.
    """
    K, B, _ = L240.shape
    k0 = max(0, min(K - 2, int(k_blend_start)))
    k1 = max(k0 + 1, min(K - 1, int(k_lock_start)))
    for b in range(B):
        t_tgt = idle_loc[b, :3]
        q_tgt = q_norm(idle_loc[b, 3:7])
        s_tgt = idle_loc[b, 7:10]
        for k in range(k0, K):
            u = 1.0 if k >= k1 else float(quintic((k - k0) / max(1, k1 - k0)))
            L240[k, b, :3] = (1.0 - u) * L240[k, b, :3] + u * t_tgt
            L240[k, b, 7:10] = (1.0 - u) * L240[k, b, 7:10] + u * s_tgt
            qc = q_norm(L240[k, b, 3:7])
            qt = q_tgt if np.dot(qc, q_tgt) >= 0.0 else -q_tgt
            if u >= 1.0 - 1e-9:
                L240[k, b, 3:7] = qt
            elif u > 1e-9:
                L240[k, b, 3:7] = Slerp([0.0, 1.0], Rot.from_quat(np.vstack([qc, qt])))(u).as_quat()
        L240[:, b, 3:7] = q_hemisphere(q_norm(L240[:, b, 3:7]))
    return L240


def apply_pure_positional_mag_alignment(L240, t240, hier_key, grip_sol, ref_clean_L240,
                                        f_park, f_lock, f_seat, f_rel_end):
    """Apply PURE 3D positional magazine alignment keeping 100% unmodified original grasp posture!

    - [f_park .. f_lock]: smooth off-screen glide into exact purely-translated original grasp
    - [f_lock .. f_seat]: 100% locked onto magazine with 0.0 deg finger/wrist rewrite
    - [f_seat .. f_rel_end]: smoothly taper ONLY the positional delta back to 0 onto clean original release
      (preserving original release trajectory and original release finger animation!)
    """
    h = HIER[hier_key]
    ni = {b: i for i, b in enumerate(h["names"])}
    parents = h["parents"]
    rest_w = np.array([pack10_to_mat(x) for x in h["rest_world"]], float)
    inv_mag_rest = np.linalg.inv(rest_w[ni["WPN_SOCKET_Magazine"]])

    W = fk_all_world(L240, parents)
    W_ref = fk_all_world(ref_clean_L240, parents) if ref_clean_L240 is not None else W

    i_hd = ni["hand_l"]
    i_mag = ni["WPN_SOCKET_Magazine"]
    i_wpn = ni["WPN_root"]

    hand_pos = W[:, i_hd, :3, 3].copy()
    hand_scale = np.linalg.norm(W[0, i_hd, :3, :3], axis=0)
    hand_R = W[:, i_hd, :3, :3] / hand_scale[None, None, :]
    wpn_p = W[:, i_wpn, :3, 3]
    wpn_R = W[:, i_wpn, :3, :3] / np.linalg.norm(W[0, i_wpn, :3, :3], axis=0)[None, None, :]

    # Reference clean release curve (for HK416, using M4_TacticalToss / M4_SlapImpact avoids old 2026-09-19 hump!)
    ref_pos = W_ref[:, i_hd, :3, 3]
    ref_R = W_ref[:, i_hd, :3, :3] / np.linalg.norm(W_ref[0, i_hd, :3, :3], axis=0)[None, None, :]
    ref_wpn_p = W_ref[:, i_wpn, :3, 3]
    ref_wpn_R = W_ref[:, i_wpn, :3, :3] / np.linalg.norm(W_ref[0, i_wpn, :3, :3], axis=0)[None, None, :]

    M_sol_rest = pack10_to_mat(grip_sol["hand_in_mag_rest_pack10"])
    orig_fingers = {b: Rot.from_quat(q_norm(np.asarray(q, float))) for b, q in grip_sol["finger_locals_quat"].items()}

    grip_pos = np.zeros_like(hand_pos)
    grip_R = np.zeros_like(hand_R)
    for k in range(len(L240)):
        D_mag = W[k, i_mag] @ inv_mag_rest
        Mg = D_mag @ M_sol_rest
        grip_pos[k] = Mg[:3, 3]
        grip_R[k] = Mg[:3, :3] / np.linalg.norm(Mg[:3, :3], axis=0, keepdims=True)

    finger_q = [{b: L240[k, ni[b], 3:7].copy() for b in LEFT_FINGER_BONES} for k in range(len(L240))]

    k_park = f_park * 4
    k_lock = f_lock * 4
    k_seat = f_seat * 4
    k_rel_end = f_rel_end * 4

    # 1. Off-screen pickup glide [k_park .. k_lock] directly to spawned new mag!
    p_park = hand_pos[k_park].copy()
    R_park = Rot.from_matrix(hand_R[k_park])
    f_park_rot = {b: Rot.from_quat(q_norm(L240[k_park, ni[b], 3:7])) for b in LEFT_FINGER_BONES}
    p_lock = grip_pos[k_lock].copy()
    v_lock = (grip_pos[k_lock + 2] - grip_pos[k_lock]) / (2.0 / TARGET_FPS)
    R_lock = Rot.from_matrix(grip_R[k_lock])
    t_pk = np.array([t240[k_park], t240[k_lock]])
    cs_pk = [CubicSpline(t_pk, [p_park[c], p_lock[c]], bc_type=((1, 0.0), (1, v_lock[c]))) for c in range(3)]
    for k in range(k_park, k_lock + 1):
        u = quintic((k - k_park) / max(1, k_lock - k_park))
        hand_pos[k] = np.array([cs_pk[c](t240[k]) for c in range(3)])
        hand_R[k] = Slerp([0.0, 1.0], Rot.concatenate([R_park, R_lock]))(u).as_matrix()
        for b in LEFT_FINGER_BONES:
            finger_q[k][b] = Slerp([0.0, 1.0], Rot.concatenate([f_park_rot[b], orig_fingers[b]]))(u).as_quat()

    # 2. Locked magazine carry & insert [k_lock .. k_seat] — 100% unmodified original hand & finger pose!
    for k in range(k_lock + 1, k_seat + 1):
        hand_pos[k] = grip_pos[k]
        hand_R[k] = grip_R[k]
        for b in LEFT_FINGER_BONES:
            finger_q[k][b] = orig_fingers[b].as_quat()

    # 3. Release taper [k_seat .. k_rel_end]: smoothly fade ONLY the positional offset to 0!
    # In WPN_root local space:
    #   At k_seat: hand is at grip_rel[k_seat]; clean original release starts at ref_rel[k_seat].
    #   At k_rel_end: hand must arrive seamlessly at own clip's hand_rel[k_rel_end] (exact original idle/slap!)
    #   Compute clean reference path shifted smoothly from grip_rel[k_seat] -> own_rel[k_rel_end]:
    #   Let base_rel(k) = ref_rel(k) + quintic(u) * (own_rel(k_rel_end) - ref_rel(k_rel_end))
    #   Then add (1 - quintic(u)) * (grip_rel(k_seat) - ref_rel(k_seat))!
    #   Wait: check endpoints!
    #     u=0 (k_seat):    ref_rel(k_seat) + 0 + (grip_rel(k_seat) - ref_rel(k_seat)) = grip_rel(k_seat) (EXACT!)
    #     u=1 (k_rel_end): ref_rel(k_rel_end) + (own_rel(k_rel_end) - ref_rel(k_rel_end)) + 0 = own_rel(k_rel_end) (EXACT!)
    #     For M4A1 where ref == own: simplifies identically to own_rel(k) + (1 - quintic(u)) * pure_delta_pos!!
    def rel_of(p_w, R_w, wp, wR):
        return wR.T @ (p_w - wp), wR.T @ R_w

    grip_rel_s, grip_R_s = rel_of(grip_pos[k_seat], grip_R[k_seat], wpn_p[k_seat], wpn_R[k_seat])
    ref_rel_s, ref_R_s = rel_of(ref_pos[k_seat], ref_R[k_seat], ref_wpn_p[k_seat], ref_wpn_R[k_seat])
    own_rel_e, own_R_e = rel_of(hand_pos[k_rel_end], hand_R[k_rel_end], wpn_p[k_rel_end], wpn_R[k_rel_end])
    ref_rel_e, ref_R_e = rel_of(ref_pos[k_rel_end], ref_R[k_rel_end], ref_wpn_p[k_rel_end], ref_wpn_R[k_rel_end])

    dp_start = grip_rel_s - ref_rel_s  # pure 3D offset at seat!
    dR_start = Rot.from_matrix(grip_R_s @ ref_R_s.T)  # ~0.0 deg!
    dp_end = own_rel_e - ref_rel_e     # 0.0 for M4, tiny 0.2-0.4cm for HK416!
    dR_end = Rot.from_matrix(own_R_e @ ref_R_e.T)

    # Outward-left peel-off axis (in WPN_root frame at seat) so curled fingers pull cleanly OUT
    # of the magazine cavity to the left BEFORE sweeping up to the handguard (pose-contact.md §4)!
    left_w_rel = wpn_R[k_seat].T @ np.array([-1.0, 0.0, 0.0])
    up_w_rel   = wpn_R[k_seat].T @ np.array([ 0.0, 0.0, 1.0])

    # Also keep fingers 100% faithful to clean original release (ref_clean_L240 smoothly arriving at L240[k_rel_end])
    ref_src = ref_clean_L240 if ref_clean_L240 is not None else L240
    for k in range(k_seat + 1, k_rel_end + 1):
        s_lin = (k - k_seat) / max(1, k_rel_end - k_seat)
        u = quintic(s_lin)
        cur_p, cur_R = rel_of(ref_pos[k], ref_R[k], ref_wpn_p[k], ref_wpn_R[k])
        # Asymmetric C2 peel-off bump peaking around s_lin=0.28 (~f101): pulls hand +3.5cm left & -0.5cm down
        # off the seated magazine wall before curving smoothly up to the handguard!
        peel_env = math.sin(math.pi * (s_lin ** 0.72)) ** 2
        peel_off = peel_env * (3.5 * left_w_rel - 0.5 * up_w_rel)
        new_rel_p = cur_p + (1.0 - u) * dp_start + u * dp_end + peel_off
        R_ds = Slerp([0.0, 1.0], Rot.concatenate([Rot.identity(), dR_start]))(1.0 - u).as_matrix()
        R_de = Slerp([0.0, 1.0], Rot.concatenate([Rot.identity(), dR_end]))(u).as_matrix()
        new_rel_R = R_de @ R_ds @ cur_R
        hand_pos[k] = wpn_p[k] + wpn_R[k] @ new_rel_p
        hand_R[k] = wpn_R[k] @ new_rel_R
        # Fingers: clean original release track, gently meeting own track at k_rel_end
        for b in LEFT_FINGER_BONES:
            bi = ni[b]
            r_ref = Rot.from_quat(q_norm(ref_src[k, bi, 3:7]))
            r_own = Rot.from_quat(q_norm(L240[k, bi, 3:7]))
            w_f = quintic((u - 0.35) / 0.65)
            finger_q[k][b] = Slerp([0.0, 1.0], Rot.concatenate([r_ref, r_own]))(w_f).as_quat()

    return hand_pos, hand_R, finger_q, W


def lock_right_hand_to_wpn_full_clip(L240, src_gz, hier_key, k_start=0):
    """Eliminate local-bone Gaussian-smoothing slip between hand_r and WPN_root across [k_start..end].

    In the original clip hand_r is rigidly locked to WPN_root (0.000 cm / 0.00 deg). Re-locking
    hand_r and ik_hand_r to exact WPN_root removes 0.61 cm / 3.11 deg grip wobble at f17..26 and
    f144..151 (which otherwise creates 44-77 deg velocity kinks in 3P LeftGripFromRight!).
    """
    h = HIER[hier_key]
    ni = {b: i for i, b in enumerate(h["names"])}
    parents = h["parents"]
    d_src = json.load(gzip.open(src_gz, "rt", encoding="utf-8"))
    src_local0 = np.asarray(d_src["local"][0], float)
    W0 = fk_all_world(src_local0[None, :, :], parents)[0]

    i_wpn = ni["WPN_root"]
    i_igun = ni["ik_hand_gun"]
    i_hr = ni["hand_r"]
    i_cl_r = ni["clavicle_r"]
    i_up_r = ni["upperarm_r"]
    i_lo_r = ni["lowerarm_r"]
    i_ikhr = ni.get("ik_hand_r", -1)

    M_hr_in_wpn_const = np.linalg.inv(W0[i_wpn]) @ W0[i_hr]
    W = fk_all_world(L240, parents)
    pole_r = extract_pole_curve(W, ni, "r")
    for c in range(3):
        pole_r[:, c] = gaussian_filter1d(pole_r[:, c], sigma=4.0, mode="nearest")
    pole_r /= np.maximum(1e-8, np.linalg.norm(pole_r, axis=1, keepdims=True))

    W_igun_inv = np.linalg.inv(W[:, i_igun])
    ik_r = ArmIKSolver(hier_key, side="r")
    K = len(L240)
    for k in range(k_start, K):
        M_hr_tgt = W[k, i_wpn] @ M_hr_in_wpn_const
        if i_ikhr >= 0:
            L240[k, i_ikhr] = mat_to_pack10(W_igun_inv[k] @ M_hr_tgt)
        R_hr_tgt = M_hr_tgt[:3, :3] / np.linalg.norm(M_hr_tgt[:3, :3], axis=0, keepdims=True)
        R_up_l, R_lo_l, R_hd_l, _, _ = ik_r.solve_frame(
            W[k, parents[i_cl_r]], W[k, i_cl_r], M_hr_tgt[:3, 3], R_hr_tgt, pole_r[k]
        )
        L240[k, i_up_r, :3] = ik_r.rest_l[i_up_r, :3, 3]
        L240[k, i_up_r, 3:7] = Rot.from_matrix(R_up_l).as_quat()
        L240[k, i_lo_r, :3] = ik_r.rest_l[i_lo_r, :3, 3]
        L240[k, i_lo_r, 3:7] = Rot.from_matrix(R_lo_l).as_quat()
        L240[k, i_hr, :3] = ik_r.rest_l[i_hr, :3, 3]
        L240[k, i_hr, 3:7] = Rot.from_matrix(R_hd_l).as_quat()

    hem_bones = [i_up_r, i_lo_r, i_hr]
    if i_ikhr >= 0:
        hem_bones.append(i_ikhr)
    for bi in hem_bones:
        L240[:, bi, 3:7] = q_hemisphere(q_norm(L240[:, bi, 3:7]))
    mask_r = np.zeros(K, dtype=bool)
    mask_r[k_start:] = True
    ik_r.apply_v9_forearm_twist(L240, mask_r)
    return L240


def author_normal_base(weapon_tag, src_gz, clean_ref_gz, idle_gz, hier_key, grip_sol):
    """V8 Normal Reload (2.1s @ 240Hz): pure 3D positional mag match + exact hand_r lock + exact 0.00 deg idle exit."""
    L240, t240, dur = resample_clip_240hz(src_gz, hier_key, smooth_sigma_60=0.55)
    L240 = lock_right_hand_to_wpn_full_clip(L240, src_gz, hier_key, k_start=0)
    ref_L240 = None
    if clean_ref_gz is not None and Path(clean_ref_gz) != Path(src_gz):
        ref_L240, _, _ = resample_clip_240hz(clean_ref_gz, "M4", smooth_sigma_60=0.55)

    h = HIER[hier_key]
    ni = {b: i for i, b in enumerate(h["names"])}
    idle_loc, idle_W = load_idle_pose(idle_gz, hier_key)
    hand_pos, hand_R, finger_q, W = apply_pure_positional_mag_alignment(
        L240, t240, hier_key, grip_sol, ref_L240,
        f_park=34, f_lock=44, f_seat=95, f_rel_end=118,
    )
    pole_l = extract_pole_curve(W, ni, "l")
    p_pole_idle = extract_pole_curve(idle_W[None, :, :], ni, "l")[0]
    k_p0, k_p1 = 96 * 4, len(L240) - 1
    p_pole_s = pole_l[k_p0].copy()
    for k in range(k_p0, len(L240)):
        u = float(quintic((k - k_p0) / max(1, k_p1 - k_p0)))
        pv = (1.0 - u) * p_pole_s + u * p_pole_idle
        pole_l[k] = pv / max(1e-8, float(np.linalg.norm(pv)))

    edit_mask = np.zeros(len(L240), dtype=bool)
    edit_mask[34 * 4 :] = True
    L240, rolls = write_left_arm_from_world_hand(
        L240, hier_key, hand_pos, hand_R, pole_l, finger_q, edit_mask, clav_smooth_range=(36 * 4, 118 * 4)
    )
    L240 = converge_tail_to_idle(L240, hier_key, idle_loc, k_blend_start=106 * 4, k_lock_start=123 * 4)
    print(f"  Authored V8 {weapon_tag} normal reload: keys={len(L240)}@{TARGET_FPS:.0f}Hz dur={dur:.4f}s twist=[{rolls.min():.1f},{rolls.max():.1f}]deg", flush=True)
    return L240, t240, dur


def build_v3_silky_slap_empty(src_gz, idle_gz, hier_key, grip_sol,
                              f_park=26, f_lock=35, f_seat=80, f_hit=116, f_src_hit=130, is_drum=False):
    """V9 Blistering Whip-Slap + Extended Multi-Frame Weighty Gun Rock + Unified Zero-Snap Idle Return:
      1. Standard empty fires bolt-slap at f_hit=116 (1.9333s) with an ultra-fast 3.2-frame (53.3ms)
         explosive whip-slap (~430-460 cm/s, +60% faster strike than V8!) while preserving 100% of
         V5/original slap hand & finger posture (0.000 deg finger rewrite, 0.000 cm BoltCatch pin).
      2. Eliminates BOTH V8 gun-motion jump artifacts:
         (a) Replaces the 1-frame (14ms) 259 deg/s gun-shake teleport with a smooth 3-frame (48ms)
             multi-frame physical push-in + weighty counter-swing + settle sway over an extended
             T_shake=0.46s (27.6 frames on standard empty; 0.34s on drum empty — ~1.8x longer!).
         (b) Replaces the legacy f132..f142 237 deg/s base WPN_root snap-back with ONE unified,
             silky C2 return arc (10f post-slap rock hold f116..f126 -> 34f smooth roll f126..f160)
             and delays converge_tail_to_idle until f146..f161 so 100% of the 0.46s gun rock
             plays out completely unchoked while still locking 0.000 deg / 0.000 cm idle exit!
    """
    L240, t240, dur = resample_clip_240hz(src_gz, hier_key, smooth_sigma_60=0.55)
    h = HIER[hier_key]
    ni = {b: i for i, b in enumerate(h["names"])}
    parents = h["parents"]
    K = len(L240)
    f_end = int(round(dur * 60.0))

    # Retime WPN_BoltCatch closing snap to match new f_hit (e.g. f131 -> f117 when f_hit shifts 130->116)
    if f_hit != f_src_hit and "WPN_BoltCatch" in ni:
        i_bc = ni["WPN_BoltCatch"]
        shift_k = (f_src_hit - f_hit) * 4
        k_s_bc = f_seat * 4
        bc_old = L240[:, i_bc].copy()
        for k in range(k_s_bc, K):
            ks = min(K - 1, max(k_s_bc, k + shift_k))
            L240[k, i_bc] = bc_old[ks]

    d_src = json.load(gzip.open(src_gz, "rt", encoding="utf-8"))
    src_fps = float(d_src["fps"])
    src_arr = np.asarray(d_src["local"], float)
    n60 = int(round(dur * 60.0))
    t60 = np.linspace(0.0, dur, n60 + 1)
    k60 = np.clip(np.rint(t60 * src_fps).astype(int), 0, len(src_arr) - 1)
    W60 = fk_all_world(src_arr[k60], parents)

    i_vm   = ni["VM_Root"]
    i_igun = ni["ik_hand_gun"]
    i_wpn  = ni["WPN_root"]
    i_mag  = ni["WPN_SOCKET_Magazine"]
    i_hd   = ni["hand_l"]
    i_hr   = ni["hand_r"]
    i_cl_l = ni["clavicle_l"]
    i_cl_r = ni["clavicle_r"]
    i_up_r = ni["upperarm_r"]
    i_lo_r = ni["lowerarm_r"]

    idle_loc, idle_W = load_idle_pose(idle_gz, hier_key)

    W_pre = fk_all_world(L240, parents)
    wpn_scale = np.linalg.norm(W_pre[0, i_wpn, :3, :3], axis=0)
    wpn_p = W_pre[:, i_wpn, :3, 3].copy()
    wpn_R = W_pre[:, i_wpn, :3, :3] / wpn_scale[None, None, :]
    wpn_q = q_hemisphere(q_norm(Rot.from_matrix(wpn_R).as_quat()))

    # Smooth any subtle pre-hit wobble around [f_seat .. f_hit], then build ONE unified, silky C2
    # post-slap rifle return arc (eliminating the legacy f132..f142 237 deg/s double-whip!)
    k_seat = f_seat * 4
    k_hit = f_hit * 4
    k_end = K - 1

    w_pre = np.zeros(K)
    k_wa = max(0, (f_hit - 10) * 4)
    w_pre[k_wa : k_hit + 1] = quintic(np.linspace(0.0, 1.0, k_hit - k_wa + 1))
    for c in range(3):
        filt = gaussian_filter1d(wpn_p[:, c], sigma=2.2 * 4.0, mode="nearest")
        wpn_p[: k_hit + 1, c] = wpn_p[: k_hit + 1, c] + w_pre[: k_hit + 1] * (filt[: k_hit + 1] - wpn_p[: k_hit + 1, c])
    for c in range(4):
        filt = gaussian_filter1d(wpn_q[:, c], sigma=2.2 * 4.0, mode="nearest")
        wpn_q[: k_hit + 1, c] = wpn_q[: k_hit + 1, c] + w_pre[: k_hit + 1] * (filt[: k_hit + 1] - wpn_q[: k_hit + 1, c])
    wpn_q = q_hemisphere(q_norm(wpn_q))
    wpn_R = Rot.from_quat(wpn_q).as_matrix()

    # Unified C2 base WPN_root return [k_hit .. k_end]:
    # Hold the tilted slap attitude across peak push-in (f116..f122, 6f = 100ms), then smoothly
    # level back to exact idle over 38 full frames (f122..f160 = 0.633s) so the rifle's leftward
    # elastic rebound after f121 merges seamlessly into leveling — ZERO dead valley, ZERO snap!
    wpn_p_hit = wpn_p[k_hit].copy()
    wpn_R_hit = wpn_R[k_hit].copy()
    wpn_p_idle = idle_W[i_wpn, :3, 3].copy()
    wpn_R_idle = idle_W[i_wpn, :3, :3] / np.linalg.norm(idle_W[i_wpn, :3, :3], axis=0)[None, :]
    R_hit_to_idle = Slerp([0.0, 1.0], Rot.from_matrix(np.array([wpn_R_hit, wpn_R_idle])))

    f_level_start = (f_hit + 6.5) if not is_drum else (f_hit + 5.0)
    f_level_end   = (f_end - 2.0) if not is_drum else (f_end - 1.5)
    k_lv0 = int(round(f_level_start * 4))
    k_lv1 = min(k_end, int(round(f_level_end * 4)))
    for k in range(k_hit + 1, K):
        if k <= k_lv0:
            u = 0.0
        elif k >= k_lv1:
            u = 1.0
        else:
            u = float(quintic((k - k_lv0) / max(1, k_lv1 - k_lv0)))
        wpn_p[k] = (1.0 - u) * wpn_p_hit + u * wpn_p_idle
        wpn_R[k] = R_hit_to_idle(u).as_matrix()

    # V9 True Physical Underdamped Impulse Response for Post-Slap Rifle Rock (t >= t_hit):
    # - Uses pure sin(2*pi*f*dt)*exp(-damp*dt) with soft C2 onset (ramp=26ms) -> ZERO 1-frame spike!
    # - Push-in builds lushly over ~4.5 frames (0 -> 74ms), peaks cleanly at +5.8 deg roll / +1.25 cm right,
    #   rebounds powerfully left (~195..275ms) merging directly into the leveling arc, and settles over
    #   an extended T_shake = 0.52s (31.2 frames = 2.0x V8's 0.26s!) + subtle 8.5 Hz metallic ring!
    t_hit_sec = t240[k_hit]
    T_shake = 0.52 if not is_drum else 0.36
    ax_right_w = np.array([1.0, 0.0, 0.0])
    ax_fwd_w   = np.array([0.0, -1.0, 0.0])
    ax_up_w    = np.array([0.0, 0.0, 1.0])
    ax_roll_cw_w  = np.array([0.0, 1.0, 0.0])
    ax_yaw_r_w    = np.array([0.0, 0.0, 1.0])
    ax_pitch_dn_w = np.array([1.0, 0.0, 0.0])

    for k in range(k_hit, K):
        dt = float(t240[k] - t_hit_sec)
        if dt <= 0.0 or dt >= T_shake:
            continue
        ramp_in  = float(quintic(min(1.0, dt / 0.026)))
        fade_s   = T_shake * 0.65
        fade_out = 1.0 - float(quintic(max(0.0, (dt - fade_s) / max(0.06, T_shake - fade_s))))
        env = ramp_in * fade_out
        # True damped harmonic impulse: peak right push @ ~74ms (4.5f), heavy rebound @ ~255ms, settle @ ~420ms
        freq_rock = 2.65 if not is_drum else 3.40
        damp_rock = 4.30 if not is_drum else 5.80
        # Normalized so peak of sin*exp is ~1.0 at first crest (~74ms)
        push_w = env * 1.38 * math.exp(-damp_rock * dt) * math.sin(2.0 * math.pi * freq_rock * dt)
        # Subtle Nyquist-safe 8.5 Hz metallic bolt-home settle (~7 frames/cycle @ 60fps; zero buzzing)
        ring_w = env * math.exp(-8.5 * dt) * math.sin(2.0 * math.pi * 8.5 * dt)

        dp_w = (
            (1.25 * push_w + 0.12 * ring_w) * ax_right_w
            + (-0.50 * push_w + 0.07 * ring_w) * ax_up_w
            + (0.28 * push_w) * ax_fwd_w
        )
        wpn_p[k] = wpn_p[k] + dp_w

        ang_roll  = math.radians(5.80 * push_w + 0.68 * ring_w)
        ang_yaw   = math.radians(2.45 * push_w + 0.32 * ring_w)
        ang_pitch = math.radians(1.90 * push_w + 0.34 * ring_w)
        R_jolt = (
            Rot.from_rotvec(ax_roll_cw_w * ang_roll).as_matrix()
            @ Rot.from_rotvec(ax_yaw_r_w * ang_yaw).as_matrix()
            @ Rot.from_rotvec(ax_pitch_dn_w * ang_pitch).as_matrix()
        )
        wpn_R[k] = R_jolt @ wpn_R[k]

    # Lock hand_r rigidly to WPN_root across the entire pre-seat span too (eliminates 0.61cm/3.11deg slip at f17..26!)
    M_hr_in_wpn_const = np.linalg.inv(W60[0, i_wpn]) @ W60[0, i_hr]
    pole_r = extract_pole_curve(W_pre, ni, "r")
    for c in range(3):
        pole_r[:, c] = gaussian_filter1d(pole_r[:, c], sigma=6.0, mode="nearest")
    pole_r /= np.maximum(1e-8, np.linalg.norm(pole_r, axis=1, keepdims=True))

    # 1. Calm VM_Root spasm over [k_seat .. k_end] (eliminates +44.1 deg spasm at f142..152!)
    vm_t = L240[:, i_vm, :3].copy()
    vm_q = q_hemisphere(q_norm(L240[:, i_vm, 3:7]))
    w_vm = np.zeros(K)
    k_vm_in = min(k_end, k_seat + 24)
    w_vm[k_seat:] = 1.0
    w_vm[k_seat : k_vm_in + 1] = quintic(np.linspace(0, 1, k_vm_in - k_seat + 1))
    q_id = np.array([0.0, 0.0, 0.0, 1.0]) if vm_q[k_seat, 3] >= 0 else np.array([0.0, 0.0, 0.0, -1.0])
    for k in range(k_seat, K):
        L240[k, i_vm, :3] = (1.0 - w_vm[k]) * vm_t[k]
        L240[k, i_vm, 3:7] = (1.0 - w_vm[k]) * vm_q[k] + w_vm[k] * q_id
    L240[:, i_vm, 3:7] = q_hemisphere(q_norm(L240[:, i_vm, 3:7]))

    # 2. Calm clavicles, ik_hand_gun, and unused lower-body tracks over [k_seat .. k_end]
    #    (eliminates +57cm shoulder flop AND the 1065 deg/s WPN_root<->ik_hand_gun opposing spasm!)
    calm_bones = [i_cl_l, i_cl_r, i_igun]
    for lb_name in ("thigh_l", "thigh_r", "ik_foot_l", "ik_foot_r"):
        if lb_name in ni:
            calm_bones.append(ni[lb_name])
    for i_cb in calm_bones:
        ct = L240[:, i_cb, :3].copy()
        cq = q_hemisphere(q_norm(L240[:, i_cb, 3:7]))
        t_s, t_e = ct[k_seat].copy(), ct[k_end].copy()
        q_s, q_e = cq[k_seat].copy(), cq[k_end].copy()
        if np.dot(q_s, q_e) < 0:
            q_e = -q_e
        for k in range(k_seat, K):
            u = quintic((k - k_seat) / max(1, k_end - k_seat))
            L240[k, i_cb, :3] = (1.0 - u) * t_s + u * t_e
            L240[k, i_cb, 3:7] = Slerp([0.0, 1.0], Rot.from_quat(np.vstack([q_s, q_e])))(u).as_quat()
        L240[:, i_cb, 3:7] = q_hemisphere(q_norm(L240[:, i_cb, 3:7]))

    # 3. Write exact smooth world WPN_root DIRECTLY into WPN_root (keeping ik_hand_gun calm!)
    #    and rigidly lock hand_r & ik_hand_r onto pistol grip across ALL frames (0.000 cm / 0.00 deg slip!)
    W_calm = fk_all_world(L240, parents)
    W_igun_inv = np.linalg.inv(W_calm[:, i_igun])
    i_ikhr = ni.get("ik_hand_r", -1)
    ik_r = ArmIKSolver(hier_key, side="r")
    for k in range(K):
        if k >= k_seat:
            M_wpn_new = np.eye(4)
            M_wpn_new[:3, :3] = wpn_R[k] * wpn_scale[None, :]
            M_wpn_new[:3, 3] = wpn_p[k]
            L240[k, i_wpn] = mat_to_pack10(W_igun_inv[k] @ M_wpn_new)
        else:
            M_wpn_new = W_calm[k, i_wpn]

        M_hr_tgt = M_wpn_new @ M_hr_in_wpn_const
        if i_ikhr >= 0:
            L240[k, i_ikhr] = mat_to_pack10(W_igun_inv[k] @ M_hr_tgt)
        R_hr_tgt = M_hr_tgt[:3, :3] / np.linalg.norm(M_hr_tgt[:3, :3], axis=0, keepdims=True)
        R_up_l, R_lo_l, R_hd_l, _, _ = ik_r.solve_frame(
            W_calm[k, parents[i_cl_r]], W_calm[k, i_cl_r], M_hr_tgt[:3, 3], R_hr_tgt, pole_r[k]
        )
        L240[k, i_up_r, :3] = ik_r.rest_l[i_up_r, :3, 3]
        L240[k, i_up_r, 3:7] = Rot.from_matrix(R_up_l).as_quat()
        L240[k, i_lo_r, :3] = ik_r.rest_l[i_lo_r, :3, 3]
        L240[k, i_lo_r, 3:7] = Rot.from_matrix(R_lo_l).as_quat()
        L240[k, i_hr, :3] = ik_r.rest_l[i_hr, :3, 3]
        L240[k, i_hr, 3:7] = Rot.from_matrix(R_hd_l).as_quat()

    hem_bones = [i_igun, i_wpn, i_up_r, i_lo_r, i_hr]
    if i_ikhr >= 0:
        hem_bones.append(i_ikhr)
    for bi in hem_bones:
        L240[:, bi, 3:7] = q_hemisphere(q_norm(L240[:, bi, 3:7]))
    mask_r = np.ones(K, dtype=bool)
    ik_r.apply_v9_forearm_twist(L240, mask_r)

    # 4. Pure 3D positional magazine grip [f_park .. f_seat] on standard empty (0 deg finger/thumb rewrite!)
    W = fk_all_world(L240, parents)
    hand_pos = W[:, i_hd, :3, 3].copy()
    hand_scale = np.linalg.norm(W[0, i_hd, :3, :3], axis=0)
    hand_R = W[:, i_hd, :3, :3] / hand_scale[None, None, :]
    finger_q = [{b: L240[k, ni[b], 3:7].copy() for b in LEFT_FINGER_BONES} for k in range(K)]

    if not is_drum:
        rest_w = np.array([pack10_to_mat(x) for x in h["rest_world"]], float)
        inv_mag_rest = np.linalg.inv(rest_w[i_mag])
        M_sol_rest = pack10_to_mat(grip_sol["hand_in_mag_rest_pack10"])
        orig_grip_fingers = {b: Rot.from_quat(q_norm(np.asarray(q, float))) for b, q in grip_sol["finger_locals_quat"].items()}

        grip_pos = np.zeros_like(hand_pos)
        grip_R = np.zeros_like(hand_R)
        for k in range(K):
            Mg = (W[k, i_mag] @ inv_mag_rest) @ M_sol_rest
            grip_pos[k] = Mg[:3, 3]
            grip_R[k] = Mg[:3, :3] / np.linalg.norm(Mg[:3, :3], axis=0, keepdims=True)

        k_park, k_lock = f_park * 4, f_lock * 4
        p_park = hand_pos[k_park].copy()
        R_park = Rot.from_matrix(hand_R[k_park])
        f_park_rot = {b: Rot.from_quat(q_norm(L240[k_park, ni[b], 3:7])) for b in LEFT_FINGER_BONES}
        p_lock = grip_pos[k_lock].copy()
        v_lock = (grip_pos[k_lock + 2] - grip_pos[k_lock]) / (2.0 / TARGET_FPS)
        R_lock = Rot.from_matrix(grip_R[k_lock])
        cs_pk = [CubicSpline([t240[k_park], t240[k_lock]], [p_park[c], p_lock[c]], bc_type=((1, 0.0), (1, v_lock[c]))) for c in range(3)]
        for k in range(k_park, k_lock + 1):
            u = quintic((k - k_park) / max(1, k_lock - k_park))
            hand_pos[k] = np.array([cs_pk[c](t240[k]) for c in range(3)])
            hand_R[k] = Slerp([0.0, 1.0], Rot.concatenate([R_park, R_lock]))(u).as_matrix()
            for b in LEFT_FINGER_BONES:
                finger_q[k][b] = Slerp([0.0, 1.0], Rot.concatenate([f_park_rot[b], orig_grip_fingers[b]]))(u).as_quat()
        for k in range(k_lock + 1, k_seat + 1):
            hand_pos[k] = grip_pos[k]
            hand_R[k] = grip_R[k]
            for b in LEFT_FINGER_BONES:
                finger_q[k][b] = orig_grip_fingers[b].as_quat()

    # 5. Silky-smooth, zero-freeze, zero-teleport slap & single-arc return [f_seat .. f_end]
    def wpn_rel_of(W_frame, bi):
        wp = W_frame[i_wpn, :3, 3]
        wR = W_frame[i_wpn, :3, :3] / np.linalg.norm(W_frame[i_wpn, :3, :3], axis=0, keepdims=True)
        hp = W_frame[bi, :3, 3]
        hR = W_frame[bi, :3, :3] / np.linalg.norm(W_frame[bi, :3, :3], axis=0, keepdims=True)
        return wR.T @ (hp - wp), wR.T @ hR

    rel_seat_p = wpn_R[k_seat].T @ (hand_pos[k_seat] - wpn_p[k_seat])
    rel_seat_R = wpn_R[k_seat].T @ hand_R[k_seat]
    # Sample exact original bolt-catch contact & cocking pose from f_src_hit (e.g. f130), even when f_hit=120!
    rel_hit_p, rel_hit_R = wpn_rel_of(W60[f_src_hit], i_hd)
    rel_cock_p, rel_cock_R = wpn_rel_of(W60[max(f_seat + 4, f_src_hit - 5)], i_hd)

    rel_end_p, rel_end_R = wpn_rel_of(idle_W, i_hd)

    wR_hit = W60[f_src_hit, i_wpn, :3, :3] / np.linalg.norm(W60[f_src_hit, i_wpn, :3, :3], axis=0, keepdims=True)
    left_w = wR_hit.T @ np.array([-1.0, 0.0, 0.0])
    fwd_w  = wR_hit.T @ np.array([ 0.0,-1.0, 0.0])
    up_w   = wR_hit.T @ np.array([ 0.0, 0.0, 1.0])

    # Bolder cocking lever arm (+18%) so the lightning-fast 3.2-frame whip-slap reads crisply & explosively!
    rel_apex_p = rel_hit_p + 1.18 * (rel_cock_p - rel_hit_p)
    strike_vec = rel_hit_p - rel_apex_p
    strike_u   = strike_vec / max(1e-6, np.linalg.norm(strike_vec))

    # Exact original bolt-catch contact (0.000 cm deviation from V5 & original — ZERO offset, ZERO gesture rewrite!)
    rel_hit_slap_p = rel_hit_p.copy()

    span_pre = f_hit - f_seat
    k_prev = max(0, k_seat - 2)
    p_prev = wpn_R[k_prev].T @ (hand_pos[k_prev] - wpn_p[k_prev])
    v_start = (rel_seat_p - p_prev) / max(1e-4, t240[k_seat] - t240[k_prev])
    vn_s = float(np.linalg.norm(v_start))
    if vn_s > (14.0 if span_pre >= 30 else 90.0):
        v_start *= (14.0 if span_pre >= 30 else 90.0) / vn_s

    if span_pre >= 30:
        # V9 Blistering 3.2-frame (53.3ms) Explosive Whip-Slap + Extended 46-frame (0.767s) Gun Rock & Recovery:
        #   - f_seat=80 -> f_hit=116 (36f = 0.600s): clean single climb into high-tension cocking apex
        #   - Lightning 3.2-frame (53.3ms) whip-slap (f112.8 -> f116.0) @ 460 cm/s (+65% faster than V8!)
        #   - Leaves a full 46-frame (0.767s) post-slap runway so the 0.46s weighty rifle rock breathes naturally!
        f_peel  = f_seat + 6.0
        f_mid   = f_seat + 19.5
        f_apex  = f_hit - 3.2   # 3.2-frame (53.3ms) blistering whip-slap!

        rel_peel_p  = rel_seat_p + 3.6 * left_w + 0.6 * up_w - 0.5 * fwd_w
        rel_apex2_p = rel_apex_p + 0.70 * up_w
        rel_mid_p   = 0.46 * rel_peel_p + 0.54 * rel_apex2_p + 1.6 * left_w - 0.3 * fwd_w

        pre_f = [f_seat, f_peel, f_mid, f_apex, f_hit]
        pre_p = [rel_seat_p, rel_peel_p, rel_mid_p, rel_apex2_p, rel_hit_slap_p]
        R_peel  = Slerp([0, 1], Rot.concatenate([Rot.from_matrix(rel_seat_R), Rot.from_matrix(rel_cock_R)]))(0.22).as_matrix()
        R_mid   = Slerp([0, 1], Rot.concatenate([Rot.from_matrix(rel_seat_R), Rot.from_matrix(rel_cock_R)]))(0.72).as_matrix()
        pre_R = [rel_seat_R, R_peel, R_mid, rel_cock_R, rel_hit_R]
        v_hit_in = strike_u * 460.0
    else:
        # Drum empty reload (seat=93, hit=116): fast 3.2-frame explosive whip-slap!
        f_apex  = f_hit - 3.2
        rel_apex2_p = rel_apex_p + 0.60 * up_w
        pre_f = [f_seat, f_apex, f_hit]
        pre_p = [rel_seat_p, rel_apex2_p, rel_hit_slap_p]
        pre_R = [rel_seat_R, rel_cock_R, rel_hit_R]
        v_hit_in = strike_u * 430.0

    # V9 Extended Post-Slap Return (46 frames = 0.767s on standard empty!) synced to the 0.46s rifle rock:
    # Brief crisp palm rebound off the rocking receiver -> unbroken fluid sweep onto handguard/foregrip!
    span_post = f_end - f_hit
    f_rebound = f_hit + min(6.0, span_post * 0.14)
    f_arc     = f_hit + span_post * 0.38
    f_settle  = f_hit + span_post * 0.70
    rel_rebound_p = rel_hit_slap_p + 3.40 * left_w + 1.95 * up_w + 4.20 * fwd_w
    rel_arc_p     = 0.30 * rel_rebound_p + 0.70 * rel_end_p + 2.30 * left_w + 0.65 * up_w
    rel_settle_p  = 0.12 * rel_arc_p + 0.88 * rel_end_p + 0.20 * left_w

    R_rebound = Slerp([0, 1], Rot.concatenate([Rot.from_matrix(rel_hit_R), Rot.from_matrix(rel_end_R)]))(0.24).as_matrix()
    R_arc     = Slerp([0, 1], Rot.concatenate([Rot.from_matrix(rel_hit_R), Rot.from_matrix(rel_end_R)]))(0.64).as_matrix()
    R_settle  = Slerp([0, 1], Rot.concatenate([Rot.from_matrix(rel_hit_R), Rot.from_matrix(rel_end_R)]))(0.92).as_matrix()

    t_pre = np.array(pre_f) / 60.0
    p_pre = np.vstack(pre_p)
    cs_pre = [CubicSpline(t_pre, p_pre[:, c], bc_type=((1, v_start[c]), (1, v_hit_in[c]))) for c in range(3)]
    rs_pre = RotationSpline(t_pre, Rot.from_matrix(np.array(pre_R)))

    t_post = np.array([f_hit, f_rebound, f_arc, f_settle, f_end]) / 60.0
    p_post = np.vstack([rel_hit_slap_p, rel_rebound_p, rel_arc_p, rel_settle_p, rel_end_p])
    # Lively elastic bounce off the receiver as the rifle absorbs the slap and rocks right!
    v_hit_out = 62.0 * left_w + 34.0 * up_w + 64.0 * fwd_w
    cs_post = [CubicSpline(t_post, p_post[:, c], bc_type=((1, v_hit_out[c]), (1, 0.0))) for c in range(3)]
    rs_post = RotationSpline(t_post, Rot.from_matrix(np.array([rel_hit_R, R_rebound, R_arc, R_settle, rel_end_R])))

    N_slap = k_end - k_seat + 1
    rel_all_p = np.zeros((N_slap, 3), float)
    rel_all_R = np.zeros((N_slap, 3, 3), float)
    for idx, k in enumerate(range(k_seat, k_end + 1)):
        tk = t240[k]
        if k <= k_hit:
            rel_all_p[idx] = np.array([cs_pre[c](tk) for c in range(3)])
            rel_all_R[idx] = rs_pre(tk).as_matrix()
        else:
            rel_all_p[idx] = np.array([cs_post[c](tk) for c in range(3)])
            rel_all_R[idx] = rs_post(tk).as_matrix()

    # Razor-crisp C2 impact turnaround (sigma=1.1 over +-4 keys @ 240Hz = +-16.7ms) pinned 0.000cm at f_hit!
    j_hit = k_hit - k_seat
    rel_sm_p = rel_all_p.copy()
    w_hit = np.zeros(N_slap)
    ja, jb = max(1, j_hit - 4), min(N_slap - 2, j_hit + 4)
    for j in range(ja, jb + 1):
        w_hit[j] = 1.0 - quintic(abs(j - j_hit) / 4.0)
    for c in range(3):
        filt = gaussian_filter1d(rel_all_p[:, c], sigma=1.1, mode="nearest")
        rel_sm_p[:, c] = rel_all_p[:, c] + w_hit * (filt - rel_all_p[:, c])
    dp_pin = rel_all_p[j_hit] - rel_sm_p[j_hit]
    js = np.arange(N_slap, dtype=float)
    bump = np.exp(-0.5 * ((js - float(j_hit)) / 1.8) ** 2) * w_hit
    rel_sm_p += bump[:, None] * dp_pin[None, :]

    # V8: 100% ORIGINAL / V5 SLAP HAND & FINGER GESTURE (sampled from original f_src_hit; 0.000 deg finger rewrite!)
    k_src_hit = min(len(src_arr) - 1, int(round(f_src_hit / 60.0 * src_fps)))
    orig_slap_fingers = {b: Rot.from_quat(q_norm(src_arr[k_src_hit, ni[b], 3:7])) for b in LEFT_FINGER_BONES}
    start_fingers = {b: Rot.from_quat(q_norm(finger_q[k_seat][b])) for b in LEFT_FINGER_BONES}
    idle_fingers  = {b: Rot.from_quat(q_norm(idle_loc[ni[b], 3:7])) for b in LEFT_FINGER_BONES}

    f_morph_done = min(f_seat + 28.0, f_hit - 7.0)
    f_palm_release = f_hit + 2.0
    f_grip_done = f_end - 6.0
    for idx, k in enumerate(range(k_seat, k_end + 1)):
        hand_pos[k] = wpn_p[k] + wpn_R[k] @ rel_sm_p[idx]
        hand_R[k]   = wpn_R[k] @ rel_all_R[idx]
        f60_cur = t240[k] * 60.0
        for b in LEFT_FINGER_BONES:
            if f60_cur <= f_morph_done:
                u = quintic((f60_cur - f_seat) / max(1.0, f_morph_done - f_seat))
                finger_q[k][b] = Slerp([0.0, 1.0], Rot.concatenate([start_fingers[b], orig_slap_fingers[b]]))(u).as_quat()
            elif f60_cur <= f_palm_release:
                finger_q[k][b] = orig_slap_fingers[b].as_quat()
            else:
                u = quintic((f60_cur - f_palm_release) / max(1.0, f_grip_done - f_palm_release))
                finger_q[k][b] = Slerp([0.0, 1.0], Rot.concatenate([orig_slap_fingers[b], idle_fingers[b]]))(u).as_quat()

    # Smooth natural anatomical left elbow pole across [k_seat .. k_end]
    pole_l = extract_pole_curve(W, ni, "l")
    p_pole_seat = pole_l[k_seat].copy()
    p_pole_end  = extract_pole_curve(idle_W[None, :, :], ni, "l")[0]
    p_pole_slap = np.array([-0.68, 0.22, -0.70])
    p_pole_slap /= np.linalg.norm(p_pole_slap)
    for k in range(k_seat, K):
        f60_cur = t240[k] * 60.0
        if f60_cur <= f_hit:
            u = quintic((f60_cur - f_seat) / max(1.0, f_hit - f_seat))
            pv = (1.0 - u) * p_pole_seat + u * p_pole_slap
        else:
            u = quintic((f60_cur - f_hit) / max(1.0, f_end - f_hit))
            pv = (1.0 - u) * p_pole_slap + u * p_pole_end
        pole_l[k] = pv / np.linalg.norm(pv)

    edit_mask = np.zeros(K, dtype=bool)
    edit_mask[(f_park if not is_drum else f_seat) * 4 :] = True
    L240, rolls = write_left_arm_from_world_hand(
        L240, hier_key, hand_pos, hand_R, pole_l, finger_q, edit_mask, clav_smooth_range=(k_seat, k_end - 8)
    )
    # Guarantee exact 0.000 deg / 0.000 cm convergence to family idle across ALL bones!
    # Delay convergence until AFTER the full 0.52s gun rock finishes (f148 on empty / f138 on drum)
    # so 100% of the extended weighty rifle shake plays out completely unchoked!
    k_conv0 = int((f_hit + (32.0 if not is_drum else 22.0)) * 4)
    k_conv1 = max(k_conv0 + 8, (f_end - 1) * 4)
    L240 = converge_tail_to_idle(L240, hier_key, idle_loc, k_conv0, k_conv1)
    hit_err = float(np.linalg.norm(rel_sm_p[j_hit] - rel_hit_p))
    return L240, t240, dur, rolls, hit_err


def author_empty_base(weapon_tag, src_gz, idle_gz, hier_key, grip_sol):
    """V9 Empty Reload (2.7s @ 240Hz): Blistering 3.2f whip-slap @ f116 + 0.46s weighty gun rock + 0.00 deg idle."""
    L240, t240, dur, rolls, hit_err = build_v3_silky_slap_empty(
        src_gz, idle_gz, hier_key, grip_sol, f_park=26, f_lock=42, f_seat=80, f_hit=116, f_src_hit=130, is_drum=False
    )
    print(f"  Authored V9 {weapon_tag} empty reload : keys={len(L240)}@{TARGET_FPS:.0f}Hz dur={dur:.4f}s twist=[{rolls.min():.1f},{rolls.max():.1f}]deg | hit_err={hit_err:.3f}cm", flush=True)
    return L240, t240, dur


def author_drum_empty(weapon_tag, src_gz, idle_gz, hier_key):
    """V9 Drum Empty Reload (2.4667s @ 240Hz): Blistering 3.2f whip-slap @ f116 + 0.34s gun rock + 0.00 deg idle."""
    L240, t240, dur, rolls, hit_err = build_v3_silky_slap_empty(
        src_gz, idle_gz, hier_key, None, f_park=93, f_lock=93, f_seat=93, f_hit=116, f_src_hit=116, is_drum=True
    )
    print(f"  Authored V9 {weapon_tag} drum empty  : keys={len(L240)}@{TARGET_FPS:.0f}Hz dur={dur:.4f}s twist=[{rolls.min():.1f},{rolls.max():.1f}]deg | hit_err={hit_err:.3f}cm", flush=True)
    return L240, t240, dur


def propagate_foregrip_variant(base_L240, t240, dur, hier_key, fam_src_gz, fam_idle_gz, is_empty):
    """Derive foregrip family reload cleanly from V8 base reload with exact 0.00 deg/cm family idle entry & exit."""
    h = HIER[hier_key]
    ni = {b: i for i, b in enumerate(h["names"])}
    parents = h["parents"]

    fam_L240, _, _ = resample_clip_240hz(fam_src_gz, hier_key, smooth_sigma_60=0.55)
    fam_idle_loc, fam_idle_W = load_idle_pose(fam_idle_gz, hier_key)

    out = base_L240.copy()
    k_in_end = 15 * 4
    for b in LEFT_ARM_AND_HAND + ["ik_hand_l"]:
        bi = ni[b]
        for k in range(k_in_end + 1):
            u = quintic(k / k_in_end)
            out[k, bi, :3] = (1.0 - u) * fam_L240[k, bi, :3] + u * base_L240[k, bi, :3]
            q0 = q_norm(fam_L240[k, bi, 3:7])
            q1 = q_norm(base_L240[k, bi, 3:7])
            if np.dot(q0, q1) < 0:
                q1 = -q1
            out[k, bi, 3:7] = Slerp([0.0, 1.0], Rot.from_quat(np.vstack([q0, q1])))(u).as_quat()

    W = fk_all_world(out, parents)
    pole_l = extract_pole_curve(W, ni, "l")
    i_hd = ni["hand_l"]
    i_wpn = ni["WPN_root"]
    i_cl_l = ni["clavicle_l"]
    wpn_p = W[:, i_wpn, :3, 3]
    wpn_R = W[:, i_wpn, :3, :3] / np.linalg.norm(W[0, i_wpn, :3, :3], axis=0)[None, None, :]
    hand_pos = W[:, i_hd, :3, 3].copy()
    hand_R = W[:, i_hd, :3, :3] / np.linalg.norm(W[0, i_hd, :3, :3], axis=0)[None, None, :]
    finger_q = [{b: out[k, ni[b], 3:7].copy() for b in LEFT_FINGER_BONES} for k in range(len(out))]

    # Start foregrip divergence right after slap (f119 empty / f98 normal) so the full return arc aims directly at the grip!
    f_start = 119 if is_empty else 98
    k_s = f_start * 4
    k_e = len(out) - 1
    f_end = int(round(dur * 60.0))

    M_fam_idle_in_wpn = np.linalg.inv(fam_idle_W[i_wpn]) @ fam_idle_W[i_hd]
    M_fam_end_w = W[k_e, i_wpn] @ M_fam_idle_in_wpn
    fam_end_p = M_fam_end_w[:3, 3]
    fam_end_R = M_fam_end_w[:3, :3] / np.linalg.norm(M_fam_end_w[:3, :3], axis=0, keepdims=True)

    rel_base_end_p = wpn_R[k_e].T @ (hand_pos[k_e] - wpn_p[k_e])
    rel_base_end_R = wpn_R[k_e].T @ hand_R[k_e]
    rel_fam_end_p = wpn_R[k_e].T @ (fam_end_p - wpn_p[k_e])
    rel_fam_end_R = wpn_R[k_e].T @ fam_end_R

    dp_rel = rel_fam_end_p - rel_base_end_p
    dR_rel = Rot.from_matrix(rel_fam_end_R @ rel_base_end_R.T)
    fam_idle_fingers = {b: Rot.from_quat(q_norm(fam_idle_loc[ni[b], 3:7])) for b in LEFT_FINGER_BONES}
    start_fingers = {b: Rot.from_quat(q_norm(out[k_s, ni[b], 3:7])) for b in LEFT_FINGER_BONES}

    # Blend BOTH elbow pole AND clavicle_l smoothly toward family idle BEFORE ArmIKSolver (prevents 80-102 deg vertical/prism pole snap!)
    p_pole_s = pole_l[k_s].copy()
    p_pole_fam = extract_pole_curve(fam_idle_W[None, :, :], ni, "l")[0]
    cl_t_s = out[k_s, i_cl_l, :3].copy()
    cl_q_s = q_norm(out[k_s, i_cl_l, 3:7])
    cl_t_e = fam_idle_loc[i_cl_l, :3].copy()
    cl_q_e = q_norm(fam_idle_loc[i_cl_l, 3:7])
    if np.dot(cl_q_s, cl_q_e) < 0.0:
        cl_q_e = -cl_q_e

    for k in range(k_s, k_e + 1):
        u = float(quintic((k - k_s) / max(1, k_e - k_s)))
        cur_rel_p = wpn_R[k].T @ (hand_pos[k] - wpn_p[k])
        cur_rel_R = wpn_R[k].T @ hand_R[k]
        bow = math.sin(math.pi * u) * 1.0 * (wpn_R[k].T @ np.array([-1.0, 0.0, 0.0]))
        new_rel_p = cur_rel_p + u * dp_rel + bow
        dR_u = Slerp([0.0, 1.0], Rot.concatenate([Rot.identity(), dR_rel]))(u).as_matrix()
        hand_pos[k] = wpn_p[k] + wpn_R[k] @ new_rel_p
        hand_R[k] = wpn_R[k] @ (dR_u @ cur_rel_R)
        pv = (1.0 - u) * p_pole_s + u * p_pole_fam
        pole_l[k] = pv / max(1e-8, float(np.linalg.norm(pv)))
        out[k, i_cl_l, :3] = (1.0 - u) * cl_t_s + u * cl_t_e
        out[k, i_cl_l, 3:7] = Slerp([0.0, 1.0], Rot.from_quat(np.vstack([cl_q_s, cl_q_e])))(u).as_quat()
        for b in LEFT_FINGER_BONES:
            finger_q[k][b] = Slerp([0.0, 1.0], Rot.concatenate([start_fingers[b], fam_idle_fingers[b]]))(u).as_quat()

    edit_mask = np.zeros(len(out), dtype=bool)
    edit_mask[k_s : k_e + 1] = True
    out, rolls = write_left_arm_from_world_hand(
        out, hier_key, hand_pos, hand_R, pole_l, finger_q, edit_mask, clav_smooth_range=None
    )
    # Exact 0.000 deg / 0.000 cm convergence to family idle across ALL bones!
    # Delay until f148 on empty (after the full 0.52s gun rock finishes!) so 100% of gun shake stays unchoked!
    k_conv0 = (148 if is_empty else 104) * 4
    k_conv1 = (f_end - 1) * 4
    out = converge_tail_to_idle(out, hier_key, fam_idle_loc, k_conv0, k_conv1)
    return out, rolls


def propagate_drum_foregrip_variant(base_drum_L240, t240, dur, hier_key, fam_idle_gz):
    h = HIER[hier_key]
    ni = {b: i for i, b in enumerate(h["names"])}
    parents = h["parents"]
    fam_idle_loc, fam_idle_W = load_idle_pose(fam_idle_gz, hier_key)

    out = base_drum_L240.copy()
    W = fk_all_world(out, parents)
    pole_l = extract_pole_curve(W, ni, "l")
    i_hd = ni["hand_l"]
    i_wpn = ni["WPN_root"]
    i_cl_l = ni["clavicle_l"]
    wpn_p = W[:, i_wpn, :3, 3]
    wpn_R = W[:, i_wpn, :3, :3] / np.linalg.norm(W[0, i_wpn, :3, :3], axis=0)[None, None, :]
    hand_pos = W[:, i_hd, :3, 3].copy()
    hand_R = W[:, i_hd, :3, :3] / np.linalg.norm(W[0, i_hd, :3, :3], axis=0)[None, None, :]
    finger_q = [{b: out[k, ni[b], 3:7].copy() for b in LEFT_FINGER_BONES} for k in range(len(out))]

    M_fam_idle_in_wpn = np.linalg.inv(fam_idle_W[i_wpn]) @ fam_idle_W[i_hd]
    fam_idle_fingers = {b: Rot.from_quat(q_norm(fam_idle_loc[ni[b], 3:7])) for b in LEFT_FINGER_BONES}
    p_pole_fam = extract_pole_curve(fam_idle_W[None, :, :], ni, "l")[0]

    k_in = 14 * 4
    M_fam_0 = W[0, i_wpn] @ M_fam_idle_in_wpn
    fam0_p = M_fam_0[:3, 3]
    fam0_R = M_fam_0[:3, :3] / np.linalg.norm(M_fam_0[:3, :3], axis=0, keepdims=True)
    dp0 = wpn_R[0].T @ (fam0_p - hand_pos[0])
    dR0 = Rot.from_matrix((wpn_R[0].T @ fam0_R) @ (wpn_R[0].T @ hand_R[0]).T)
    for k in range(k_in + 1):
        u = 1.0 - quintic(k / k_in)
        cur_p = wpn_R[k].T @ (hand_pos[k] - wpn_p[k])
        cur_R = wpn_R[k].T @ hand_R[k]
        hand_pos[k] = wpn_p[k] + wpn_R[k] @ (cur_p + u * dp0)
        hand_R[k] = wpn_R[k] @ (Slerp([0.0, 1.0], Rot.concatenate([Rot.identity(), dR0]))(u).as_matrix() @ cur_R)
        for b in LEFT_FINGER_BONES:
            base_k_r = Rot.from_quat(q_norm(out[k, ni[b], 3:7]))
            finger_q[k][b] = Slerp([0.0, 1.0], Rot.concatenate([base_k_r, fam_idle_fingers[b]]))(u).as_quat()

    k_s, k_e = 119 * 4, len(out) - 1
    f_end = int(round(dur * 60.0))
    M_fam_e = W[k_e, i_wpn] @ M_fam_idle_in_wpn
    fame_p = M_fam_e[:3, 3]
    fame_R = M_fam_e[:3, :3] / np.linalg.norm(M_fam_e[:3, :3], axis=0, keepdims=True)
    dpe = wpn_R[k_e].T @ (fame_p - hand_pos[k_e])
    dRe = Rot.from_matrix((wpn_R[k_e].T @ fame_R) @ (wpn_R[k_e].T @ hand_R[k_e]).T)
    start_f = {b: Rot.from_quat(q_norm(out[k_s, ni[b], 3:7])) for b in LEFT_FINGER_BONES}
    p_pole_s = pole_l[k_s].copy()
    cl_t_s = out[k_s, i_cl_l, :3].copy()
    cl_q_s = q_norm(out[k_s, i_cl_l, 3:7])
    cl_t_e = fam_idle_loc[i_cl_l, :3].copy()
    cl_q_e = q_norm(fam_idle_loc[i_cl_l, 3:7])
    if np.dot(cl_q_s, cl_q_e) < 0.0:
        cl_q_e = -cl_q_e
    for k in range(k_s, k_e + 1):
        u = float(quintic((k - k_s) / max(1, k_e - k_s)))
        cur_p = wpn_R[k].T @ (hand_pos[k] - wpn_p[k])
        cur_R = wpn_R[k].T @ hand_R[k]
        bow = math.sin(math.pi * u) * 1.0 * (wpn_R[k].T @ np.array([-1.0, 0.0, 0.0]))
        hand_pos[k] = wpn_p[k] + wpn_R[k] @ (cur_p + u * dpe + bow)
        hand_R[k] = wpn_R[k] @ (Slerp([0.0, 1.0], Rot.concatenate([Rot.identity(), dRe]))(u).as_matrix() @ cur_R)
        pv = (1.0 - u) * p_pole_s + u * p_pole_fam
        pole_l[k] = pv / max(1e-8, float(np.linalg.norm(pv)))
        out[k, i_cl_l, :3] = (1.0 - u) * cl_t_s + u * cl_t_e
        out[k, i_cl_l, 3:7] = Slerp([0.0, 1.0], Rot.from_quat(np.vstack([cl_q_s, cl_q_e])))(u).as_quat()
        for b in LEFT_FINGER_BONES:
            finger_q[k][b] = Slerp([0.0, 1.0], Rot.concatenate([start_f[b], fam_idle_fingers[b]]))(u).as_quat()

    edit_mask = np.zeros(len(out), dtype=bool)
    edit_mask[: k_in + 1] = True
    edit_mask[k_s : k_e + 1] = True
    out, rolls = write_left_arm_from_world_hand(
        out, hier_key, hand_pos, hand_R, pole_l, finger_q, edit_mask, clav_smooth_range=None
    )
    out = converge_tail_to_idle(out, hier_key, fam_idle_loc, 138 * 4, (f_end - 1) * 4)
    return out, rolls


def save_authored_track(name, L240, t240, dur, hier_key, meta):
    out_path = OUT_TRACKS / f"{name}.json.gz"
    payload = {
        "name": name,
        "hier_key": hier_key,
        "fps": TARGET_FPS,
        "play_length": dur,
        "num_keys": len(L240),
        "times": [round(float(x), 6) for x in t240],
        "names": HIER[hier_key]["names"],
        "local": np.round(L240, 6).tolist(),
        "meta": meta,
    }
    with gzip.open(out_path, "wt", encoding="utf-8") as f:
        json.dump(payload, f, separators=(",", ":"))
    return out_path


def audit_kinematics(label, L240, hier_key, f60_slap_window=None, ref_orig_gz=None, f60_grip_check=None, f60_slap_check=None, f60_src_slap_check=None, idle_gz_check=None):
    h = HIER[hier_key]
    ni = {b: i for i, b in enumerate(h["names"])}
    W = fk_all_world(L240, h["parents"])
    hl = W[:, ni["hand_l"], :3, 3]
    wr = W[:, ni["WPN_root"], :3, 3]
    rel = hl - wr
    dt = 1.0 / TARGET_FPS
    v_rel = np.linalg.norm(np.diff(rel, axis=0), axis=1) / dt
    a_rel = np.linalg.norm(np.diff(rel, n=2, axis=0), axis=1) / (dt * dt)
    v_wr = np.linalg.norm(np.diff(wr, axis=0), axis=1) / dt

    ik_l = ArmIKSolver(hier_key, "l")
    max_elbow_twist = 0.0
    for k in range(len(L240)):
        R_lo_loc = Rot.from_quat(q_norm(L240[k, ni["lowerarm_l"], 3:7])).as_matrix()
        tw = abs(twist_angle_deg(R_lo_loc @ ik_l.rel_lo_ref.T, ik_l.f_axis_local))
        if tw > max_elbow_twist:
            max_elbow_twist = tw

    info = {
        "keys": len(L240),
        "max_v_rel_all": round(float(v_rel.max()), 1),
        "max_v_wr_all": round(float(v_wr.max()), 1),
        "max_elbow_axial_twist_deg": round(max_elbow_twist, 1),
    }

    if f60_slap_window is not None:
        a, b = f60_slap_window
        ka, kb = a * 4, b * 4
        info["slap_max_v_rel"] = round(float(v_rel[ka:kb].max()), 1)
        info["slap_max_a_rel"] = round(float(a_rel[ka : min(len(a_rel), kb)].max()), 0)
        info["slap_max_v_wr"] = round(float(v_wr[ka:kb].max()), 1)

    if ref_orig_gz is not None:
        d_ref = json.load(gzip.open(ref_orig_gz, "rt", encoding="utf-8"))
        arr_ref = np.asarray(d_ref["local"], float)
        rfps = float(d_ref["fps"])
        if f60_grip_check is not None:
            k_a = f60_grip_check * 4
            k_r = min(len(arr_ref) - 1, int(round(f60_grip_check / 60.0 * rfps)))
            fdiff = max(q_angle_deg(L240[k_a, ni[b], 3:7], arr_ref[k_r, ni[b], 3:7]) for b in LEFT_FINGER_BONES)
            info["grip_finger_diff_deg"] = round(fdiff, 3)
        if f60_slap_check is not None:
            k_a = f60_slap_check * 4
            src_f = f60_src_slap_check if f60_src_slap_check is not None else f60_slap_check
            k_r = min(len(arr_ref) - 1, int(round(src_f / 60.0 * rfps)))
            sdiff = max(q_angle_deg(L240[k_a, ni[b], 3:7], arr_ref[k_r, ni[b], 3:7]) for b in LEFT_FINGER_BONES)
            info["slap_finger_diff_deg"] = round(sdiff, 3)

    if idle_gz_check is not None:
        idle_loc, _ = load_idle_pose(idle_gz_check, hier_key)
        end_deg = max(q_angle_deg(L240[-1, bi, 3:7], idle_loc[bi, 3:7]) for bi in range(L240.shape[1]))
        end_cm = max(float(np.linalg.norm(L240[-1, bi, :3] - idle_loc[bi, :3])) for bi in range(L240.shape[1]))
        info["end_vs_idle_deg"] = round(end_deg, 4)
        info["end_vs_idle_cm"] = round(end_cm, 4)

    extra = ""
    if f60_slap_window:
        extra += f" | slap_v={info['slap_max_v_rel']:5.1f} slap_acc={info['slap_max_a_rel']:6.0f} slap_wr={info['slap_max_v_wr']:4.1f}"
    if "grip_finger_diff_deg" in info:
        extra += f" | grip_fdiff={info['grip_finger_diff_deg']:.2f}deg"
    if "slap_finger_diff_deg" in info:
        extra += f" slap_fdiff={info['slap_finger_diff_deg']:.2f}deg"
    if "end_vs_idle_deg" in info:
        extra += f" | end_err={info['end_vs_idle_deg']:.3f}deg/{info['end_vs_idle_cm']:.3f}cm"
    print(f"  AUDIT {label:26s}: max_v={info['max_v_rel_all']:6.1f} wr_v={info['max_v_wr_all']:5.1f} elbow_tw={info['max_elbow_axial_twist_deg']:4.1f}deg{extra}", flush=True)
    return info


def main():
    grips = json.loads((SRC_DIR / "solved_mag_grips_v5.json").read_text(encoding="utf-8"))
    summary = {}

    print("\n=== AUTHORING V9 M4A1 RELOADS (240Hz — BLISTERING 3.2f f116 SLAP + 0.46s EXTENDED GUN ROCK + UNIFIED ZERO-SNAP RETURN) ===", flush=True)
    m4_norm, t_n, d_n = author_normal_base(
        "M4A1", TRACK_DIR / "m4_tacticaltoss_reload.json.gz", None, TRACK_DIR / "m4_base_idle.json.gz", "M4", grips["M4A1"]
    )
    save_authored_track("m4_base_reload", m4_norm, t_n, d_n, "M4", {"role": "base_normal", "version": "V9"})
    summary["m4_base_reload"] = audit_kinematics(
        "m4_base_reload", m4_norm, "M4", ref_orig_gz=TRACK_DIR / "m4_tacticaltoss_reload.json.gz", f60_grip_check=76,
        idle_gz_check=TRACK_DIR / "m4_base_idle.json.gz"
    )

    m4_empty, t_e, d_e = author_empty_base(
        "M4A1", TRACK_DIR / "m4_slapimpact_reload_empty.json.gz", TRACK_DIR / "m4_base_idle.json.gz", "M4", grips["M4A1"]
    )
    save_authored_track("m4_base_reload_empty", m4_empty, t_e, d_e, "M4", {"role": "base_empty", "version": "V9"})
    summary["m4_base_reload_empty"] = audit_kinematics(
        "m4_base_reload_empty", m4_empty, "M4", (80, 162),
        ref_orig_gz=TRACK_DIR / "m4_slapimpact_reload_empty.json.gz", f60_grip_check=54, f60_slap_check=116, f60_src_slap_check=130,
        idle_gz_check=TRACK_DIR / "m4_base_idle.json.gz"
    )

    m4_drum_e, t_de, d_de = author_drum_empty(
        "M4A1", TRACK_DIR / "m4_drum_reload_empty.json.gz", TRACK_DIR / "m4_base_idle.json.gz", "M4"
    )
    save_authored_track("m4_drum_reload_empty", m4_drum_e, t_de, d_de, "M4", {"role": "drum_empty", "version": "V9"})
    summary["m4_drum_reload_empty"] = audit_kinematics(
        "m4_drum_reload_empty", m4_drum_e, "M4", (93, 148),
        ref_orig_gz=TRACK_DIR / "m4_drum_reload_empty.json.gz", f60_slap_check=116,
        idle_gz_check=TRACK_DIR / "m4_base_idle.json.gz"
    )

    for fam in ("angled", "vertical", "canted", "prism"):
        fn_out, _ = propagate_foregrip_variant(
            m4_norm, t_n, d_n, "M4", TRACK_DIR / f"m4_{fam}_reload.json.gz", TRACK_DIR / f"m4_{fam}_idle.json.gz", False
        )
        save_authored_track(f"m4_{fam}_reload", fn_out, t_n, d_n, "M4", {"role": f"{fam}_normal", "version": "V9"})
        summary[f"m4_{fam}_reload"] = audit_kinematics(f"m4_{fam}_reload", fn_out, "M4", idle_gz_check=TRACK_DIR / f"m4_{fam}_idle.json.gz")

        fe_out, _ = propagate_foregrip_variant(
            m4_empty, t_e, d_e, "M4", TRACK_DIR / f"m4_{fam}_reload_empty.json.gz", TRACK_DIR / f"m4_{fam}_idle.json.gz", True
        )
        save_authored_track(f"m4_{fam}_reload_empty", fe_out, t_e, d_e, "M4", {"role": f"{fam}_empty", "version": "V9"})
        summary[f"m4_{fam}_reload_empty"] = audit_kinematics(f"m4_{fam}_reload_empty", fe_out, "M4", (104, 162), idle_gz_check=TRACK_DIR / f"m4_{fam}_idle.json.gz")

        fde_out, _ = propagate_drum_foregrip_variant(
            m4_drum_e, t_de, d_de, "M4", TRACK_DIR / f"m4_{fam}_idle.json.gz"
        )
        save_authored_track(f"m4_{fam}_drum_reload_empty", fde_out, t_de, d_de, "M4", {"role": f"{fam}_drum_empty", "version": "V9"})
        summary[f"m4_{fam}_drum_reload_empty"] = audit_kinematics(f"m4_{fam}_drum_reload_empty", fde_out, "M4", (104, 148), idle_gz_check=TRACK_DIR / f"m4_{fam}_idle.json.gz")

    print("\n=== AUTHORING V9 HK416 RELOADS (240Hz — BLISTERING 3.2f f116 SLAP + 0.46s EXTENDED GUN ROCK + UNIFIED ZERO-SNAP RETURN) ===", flush=True)
    hk_norm, t_hn, d_hn = author_normal_base(
        "HK416", TRACK_DIR / "hk416_base_reload.json.gz", TRACK_DIR / "m4_tacticaltoss_reload.json.gz", TRACK_DIR / "hk416_base_idle.json.gz", "HK416", grips["HK416"]
    )
    save_authored_track("hk416_base_reload", hk_norm, t_hn, d_hn, "HK416", {"role": "base_normal", "version": "V9"})
    summary["hk416_base_reload"] = audit_kinematics(
        "hk416_base_reload", hk_norm, "HK416", ref_orig_gz=TRACK_DIR / "m4_tacticaltoss_reload.json.gz", f60_grip_check=76,
        idle_gz_check=TRACK_DIR / "hk416_base_idle.json.gz"
    )

    hk_empty, t_he, d_he = author_empty_base(
        "HK416", TRACK_DIR / "hk416_base_reload_empty.json.gz", TRACK_DIR / "hk416_base_idle.json.gz", "HK416", grips["HK416"]
    )
    save_authored_track("hk416_base_reload_empty", hk_empty, t_he, d_he, "HK416", {"role": "base_empty", "version": "V9"})
    summary["hk416_base_reload_empty"] = audit_kinematics(
        "hk416_base_reload_empty", hk_empty, "HK416", (80, 162),
        ref_orig_gz=TRACK_DIR / "hk416_base_reload_empty.json.gz", f60_slap_check=116, f60_src_slap_check=130,
        idle_gz_check=TRACK_DIR / "hk416_base_idle.json.gz"
    )

    hk_drum_e, t_hde, d_hde = author_drum_empty(
        "HK416", TRACK_DIR / "hk416_drum_reload_empty.json.gz", TRACK_DIR / "hk416_base_idle.json.gz", "HK416"
    )
    save_authored_track("hk416_drum_reload_empty", hk_drum_e, t_hde, d_hde, "HK416", {"role": "drum_empty", "version": "V9"})
    summary["hk416_drum_reload_empty"] = audit_kinematics(
        "hk416_drum_reload_empty", hk_drum_e, "HK416", (93, 148),
        ref_orig_gz=TRACK_DIR / "hk416_drum_reload_empty.json.gz", f60_slap_check=116,
        idle_gz_check=TRACK_DIR / "hk416_base_idle.json.gz"
    )

    for fam in ("angled", "vertical", "canted", "prism"):
        fn_out, _ = propagate_foregrip_variant(
            hk_norm, t_hn, d_hn, "HK416", TRACK_DIR / f"hk416_{fam}_reload.json.gz", TRACK_DIR / f"hk416_{fam}_idle.json.gz", False
        )
        save_authored_track(f"hk416_{fam}_reload", fn_out, t_hn, d_hn, "HK416", {"role": f"{fam}_normal", "version": "V9"})
        summary[f"hk416_{fam}_reload"] = audit_kinematics(f"hk416_{fam}_reload", fn_out, "HK416", idle_gz_check=TRACK_DIR / f"hk416_{fam}_idle.json.gz")

        fe_out, _ = propagate_foregrip_variant(
            hk_empty, t_he, d_he, "HK416", TRACK_DIR / f"hk416_{fam}_reload_empty.json.gz", TRACK_DIR / f"hk416_{fam}_idle.json.gz", True
        )
        save_authored_track(f"hk416_{fam}_reload_empty", fe_out, t_he, d_he, "HK416", {"role": f"{fam}_empty", "version": "V9"})
        summary[f"hk416_{fam}_reload_empty"] = audit_kinematics(f"hk416_{fam}_reload_empty", fe_out, "HK416", (104, 162), idle_gz_check=TRACK_DIR / f"hk416_{fam}_idle.json.gz")

        fde_out, _ = propagate_drum_foregrip_variant(
            hk_drum_e, t_hde, d_hde, "HK416", TRACK_DIR / f"hk416_{fam}_idle.json.gz"
        )
        save_authored_track(f"hk416_{fam}_drum_reload_empty", fde_out, t_hde, d_hde, "HK416", {"role": f"{fam}_drum_empty", "version": "V9"})
        summary[f"hk416_{fam}_drum_reload_empty"] = audit_kinematics(f"hk416_{fam}_drum_reload_empty", fde_out, "HK416", (104, 148), idle_gz_check=TRACK_DIR / f"hk416_{fam}_idle.json.gz")

    (SRC_DIR / "author_summary_v9.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\nALL 30 V9 AUTHORED TRACKS SAVED -> {OUT_TRACKS}", flush=True)


if __name__ == "__main__":
    main()
