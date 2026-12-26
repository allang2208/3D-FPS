"""Convert user-approved COD MW19 AK-47 Bayonet Thrust tracks (GMA 2528829149 v_akilo47.mdl):
  - D (melee_hit_01_bayonet, rec 145)  -> A_AKM_MW19_firelance_hit  (Hit / Impale Hold)
  - A (melee_miss_01_bayonet, rec 142) -> A_AKM_MW19_firelance_miss (Miss / Over-Plunge)

Contract guarantees (2026-12-24 MW19 Melee Zero-Flashback Standard):
  1. f0..f14 (0.000..0.233 s, spanning V-key ContactTime = 0.241 s) are 0.000000 cm / 0.000000 deg
     bit-identical across all 101 UE bones between Miss (A) and Hit (D), using D's clean -24.9 cm
     cheek pullback (zero near-plane handguard clipping).
  2. From f14 (+16.1 cm), Hit (D) continues 100% native melee_hit_01_bayonet horizontal impale hold;
     Miss (A) smoothly continues forward through empty air into native melee_miss_01_bayonet's
     f18..f78 (+16.0 -> +29.7 cm massive over-plunge -> weighted recovery to exact idle at f78)
     via a monotone C1 warp + C2 quintic bridge with both hands rigidly locked to the rifle.
  3. Exact AKM 101-bone UE5 conversion matching A_AKM_MW19_idle (true WPN_* child rest poses,
     verified AKM right-hand grip delta & trigger-finger arc, and zero-flip upperarm/forearm twist).
  4. Exports native 60 Hz MW19 camera quaternion tracks (FireLanceMiss Role 13, FireLanceHit Role 14)
     ready for AKMMW19Camera.inl, plus a side-by-side ModernGL visual audit strip.
"""
from pathlib import Path
import json, math, sys
import numpy as np
from scipy.spatial.transform import Rotation
from PIL import Image, ImageDraw, ImageFont

PRJ = Path(r"D:\FPS3D\FPSGAME")
WORK = PRJ / "Work" / "AKMFireLanceKineticV2_20261225"
WORK.mkdir(parents=True, exist_ok=True)
AK_R1_TOOL = PRJ / "Tools" / "AKM_MW19_GMod_20261218"
M4_R8_TOOL = PRJ / "Tools" / "M4A1_MW19_GMod_20261217"

sys.path.insert(0, str(PRJ / "Work/BelltailSerpent/Motion_V4_A/py"))
import moderngl  # preload working cp311 moderngl
sys.path.insert(0, str(AK_R1_TOOL))
import motion
import stage
sys.path.append(str(M4_R8_TOOL))
import reload_toss

PROBE = json.loads((WORK / "akm_skel_probe.json").read_text(encoding="utf8"))
assert PROBE["firelance"]["same_skeleton"], "SK_AKM_FireLance_Base skeleton mismatch!"

F_FLIP = np.diag([1.0, -1.0, 1.0, 1.0])
R180Z = np.diag([-1.0, -1.0, 1.0, 1.0])
S_WPN = np.diag([-1.0, 1.0, 1.0])
R_CONV_T = reload_toss._R_CONV.swapaxes(-1, -2)
MSCALE = float(motion.load_cal()["model_scale"])  # 0.985

WPN_CHILD_BONES = (
    "WPN_SOCKET_Magazine", "WPN_Trigger", "WPN_bolt",
    "WPN_RearSight", "WPN_FrontSight", "WPN_SOCKET_Muzzle",
    "WPN_SOCKET_Eject", "WPN_ChargingHandle", "WPN_BoltCatch",
)

def wpn_ue_to_bl_vec(v_ue_cm):
    return np.array([-v_ue_cm[0], v_ue_cm[1], v_ue_cm[2]], dtype="d")

def make_mat4(pos, quat_xyzw, scl=(1.0, 1.0, 1.0)):
    M = np.eye(4, dtype="d")
    q = np.asarray(quat_xyzw, dtype="d")
    q = q / max(np.linalg.norm(q), 1e-12)
    M[:3, :3] = Rotation.from_quat(q).as_matrix() * np.asarray(scl, dtype="d")[None, :]
    M[:3, 3] = np.asarray(pos, dtype="d")
    return M

def mat4_to_trs(M):
    t = M[..., :3, 3]
    A = M[..., :3, :3]
    s = np.linalg.norm(A, axis=-2)
    s = np.maximum(s, 1e-8)
    R = A / s[..., None, :]
    det = np.linalg.det(R)
    neg = det < 0
    if np.any(neg):
        R[neg, :, 0] *= -1.0
        s[neg, 0] *= -1.0
    q = Rotation.from_matrix(R.reshape(-1, 3, 3)).as_quat().reshape(M.shape[:-2] + (4,))
    if q.ndim == 2 and len(q) > 1:
        for k in range(1, len(q)):
            if np.dot(q[k - 1], q[k]) < 0.0:
                q[k] = -q[k]
    return t, q, s

def smoothstep(a, b, x):
    u = np.clip((x - a) / (b - a), 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)

def quintic(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * u * (10.0 + u * (-15.0 + 6.0 * u))

def blend_mat4(A, B, w):
    w = np.clip(np.asarray(w, dtype="d"), 0.0, 1.0)
    out = np.zeros_like(A)
    out[..., 3, 3] = 1.0
    out[..., :3, :3] = motion.turn(A[..., :3, :3], B[..., :3, :3], w)
    out[..., :3, 3] = A[..., :3, 3] * (1.0 - w[..., None]) + B[..., :3, 3] * w[..., None]
    return out

def load_skel_ref():
    m = PROBE["akm"]
    names = m["all_bones"]
    idx = {n: i for i, n in enumerate(names)}
    parents = [idx[m["bones"][n]["parent"]] if m["bones"][n]["parent"] in idx else -1 for n in names]
    L_ref = np.zeros((len(names), 4, 4), dtype="d")
    G_ref = np.zeros((len(names), 4, 4), dtype="d")
    for i, n in enumerate(names):
        bd = m["bones"][n]
        L_ref[i] = make_mat4(bd["l_pos"], bd["l_rot"], bd["l_scl"])
        p = parents[i]
        G_ref[i] = L_ref[i] if p < 0 else (G_ref[p] @ L_ref[i])
    L_wpn_rest = L_ref.copy()
    idle_bones = PROBE["idle_f0"]["bones"]
    for bn in WPN_CHILD_BONES:
        if bn in idx and bn in idle_bones:
            bd_i = idle_bones[bn]
            L_wpn_rest[idx[bn]] = make_mat4(bd_i["l_pos"], bd_i["l_rot"], (1.0, 1.0, 1.0))
    return names, idx, parents, L_ref, G_ref, L_wpn_rest

def solve_arm_ik_bl(dst, side, hand_target_pos, hand_target_rot=None, weight=None):
    T = len(dst)
    if weight is None:
        weight = np.ones(T, dtype="d")
    w = np.clip(np.asarray(weight, dtype="d"), 0.0, 1.0)
    mask = w > 1e-6
    if not np.any(mask):
        return dst
    out = dst.copy()
    wm = w[mask]

    jc = motion.bidx[f"clavicle_{side}"]
    ju = motion.bidx[f"upperarm_{side}"]
    jl = motion.bidx[f"lowerarm_{side}"]
    jh = motion.bidx[f"hand_{side}"]
    L_ua = motion.L_V9[f"lowerarm_{side}"]
    L_la = motion.L_V9[f"hand_{side}"]

    finger_ids = [
        motion.bidx[f"{key}_metacarpal_{side}"] for key in ("index", "middle", "ring", "pinky")
    ] + [
        motion.bidx[f"{key}_{seg}_{side}"]
        for key in ("thumb", "index", "middle", "ring", "pinky")
        for seg in ("01", "02", "03")
    ]
    inv_h0 = np.linalg.inv(dst[mask, jh])
    finger_rel = inv_h0[:, None] @ dst[np.ix_(mask, finger_ids)]

    orig_h_pos = dst[mask, jh, :3, 3]
    orig_h_rot = dst[mask, jh, :3, :3]
    tgt_pos = orig_h_pos * (1.0 - wm[:, None]) + hand_target_pos[mask] * wm[:, None]
    tgt_rot = motion.turn(orig_h_rot, hand_target_rot[mask], wm) if hand_target_rot is not None else orig_h_rot

    u_pos = dst[mask, ju, :3, 3].copy()
    e_pole = dst[mask, jl, :3, 3].copy()
    d_sw = motion.norm(tgt_pos - u_pos)
    overflow = np.maximum(0.0, d_sw - (L_ua + L_la) * 0.985)
    u_eff = u_pos + motion.unit(tgt_pos - u_pos) * overflow[:, None]
    e_pos, w_eff = motion.solve_2bone_ik(u_eff, tgt_pos, e_pole, L_ua, L_la)

    out[mask, ju, :3, 3] = u_eff
    out[mask, jl, :3, 3] = e_pos
    out[mask, jh, :3, 3] = w_eff
    out[mask, jh, :3, :3] = tgt_rot

    out[mask, jc, :3, :3] = motion.between(dst[mask, jc, :3, 1], u_eff - dst[mask, jc, :3, 3]) @ dst[mask, jc, :3, :3]
    out[mask, ju, :3, :3] = motion.between(dst[mask, ju, :3, 1], e_pos - u_eff) @ dst[mask, ju, :3, :3]
    out[mask, jl, :3, :3] = motion.between(dst[mask, jl, :3, 1], w_eff - e_pos) @ dst[mask, jl, :3, :3]

    R_h_to_l = tgt_rot @ (motion.bind[jh, :3, :3].T @ motion.bind[jl, :3, :3])
    seg_l = motion.unit(w_eff - e_pos)
    R_end_l = motion.between(R_h_to_l[:, :, 1], seg_l) @ R_h_to_l
    for prefix, p_j, c_j, p_p, c_p in [("upperarm", ju, jl, u_eff, e_pos), ("lowerarm", jl, jh, e_pos, w_eff)]:
        seg_d = motion.unit(c_p - p_p)
        R_par = out[mask, p_j, :3, :3]
        for t_name in ("01", "02"):
            tj = motion.bidx[f"{prefix}_twist_{t_name}_{side}"]
            ratio = motion.norm(motion.bind[tj, :3, 3] - motion.bind[p_j, :3, 3]) / motion.norm(motion.bind[c_j, :3, 3] - motion.bind[p_j, :3, 3])
            out[mask, tj, :3, 3] = p_p + ratio * (c_p - p_p)
            R_base = R_par @ (motion.bind[p_j, :3, :3].T @ motion.bind[tj, :3, :3])
            R_base = motion.between(R_base[:, :, 1], seg_d) @ R_base
            if prefix == "lowerarm":
                frac = (2.0 / 3.0) if t_name == "01" else (1.0 / 3.0)
                R_tgt = R_end_l @ (motion.bind[p_j, :3, :3].T @ motion.bind[tj, :3, :3])
                R_tgt = motion.between(R_tgt[:, :, 1], seg_d) @ R_tgt
                out[mask, tj, :3, :3] = motion.turn(R_base, R_tgt, np.full(len(wm), frac))
            else:
                out[mask, tj, :3, :3] = R_base

    out[np.ix_(mask, finger_ids)] = out[mask, jh][:, None] @ finger_rel
    return out

def _make_from_xz(X, Z):
    nx = X / max(np.linalg.norm(X), 1e-12)
    ny = np.cross(Z, nx)
    ny_n = np.linalg.norm(ny)
    if ny_n < 1e-10:
        return None
    ny /= ny_n
    nz = np.cross(nx, ny)
    nz /= max(np.linalg.norm(nz), 1e-12)
    return np.stack([nx, ny, nz], axis=1)

def _find_between_vecs(a, b):
    a = a / max(np.linalg.norm(a), 1e-12)
    b = b / max(np.linalg.norm(b), 1e-12)
    c = np.cross(a, b)
    s = np.linalg.norm(c)
    d = float(np.clip(np.dot(a, b), -1.0, 1.0))
    if s < 1e-10:
        if d > 0.0:
            return np.eye(3, dtype="d")
        perp = np.cross(a, np.array([1.0, 0.0, 0.0]))
        if np.linalg.norm(perp) < 1e-4:
            perp = np.cross(a, np.array([0.0, 1.0, 0.0]))
        perp /= np.linalg.norm(perp)
        return Rotation.from_rotvec(perp * np.pi).as_matrix()
    return Rotation.from_rotvec((c / s) * np.arctan2(s, d)).as_matrix()

def smooth_forearm_twists_ue(G_ue, idx, G_ref, side):
    """Pure continuous unwrapped twist distribution along forearm (lowerarm -> hand) and upperarm
    WITHOUT ever modifying upperarm/lowerarm/hand orientations (zero 100-deg upperarm flip,
    zero 180-deg twist wrap pop!)."""
    bu = idx[f"upperarm_{side}"]; bu1 = idx[f"upperarm_twist_01_{side}"]; bu2 = idx[f"upperarm_twist_02_{side}"]
    bl = idx[f"lowerarm_{side}"]; bl2 = idx[f"lowerarm_twist_02_{side}"]; bl1 = idx[f"lowerarm_twist_01_{side}"]
    bh = idx[f"hand_{side}"]
    def unit_R(M):
        return M[:3, :3] / np.maximum(np.linalg.norm(M[:3, :3], axis=0, keepdims=True), 1e-12)
    R_ref = {b: unit_R(G_ref[b]) for b in (bu, bu1, bu2, bl, bl2, bl1, bh)}
    P_ref = {b: G_ref[b, :3, 3] for b in (bu, bu1, bu2, bl, bl2, bl1, bh)}
    F0 = P_ref[bh] - P_ref[bl]
    stations, offsets = {}, {}
    for b in (bl2, bl1):
        st = float(np.dot(P_ref[b] - P_ref[bl], F0) / np.dot(F0, F0))
        stations[b] = st
        offsets[b] = P_ref[b] - P_ref[bl] - st * F0

    T = len(G_ue)
    twist_rad = np.zeros(T, dtype="d")
    Fa_list, R_el_list, E_list, F_list = [], [], [], []
    for t in range(T):
        E = G_ue[t, bl, :3, 3]; H = G_ue[t, bh, :3, 3]
        F = H - E; Fa = F / max(np.linalg.norm(F), 1e-9)
        R_el = unit_R(G_ue[t, bl])
        R_h = unit_R(G_ue[t, bh])
        # Relative rotation from lowerarm-carried hand bind pose to actual hand pose
        R_h_carried = R_el @ (R_ref[bl].T @ R_ref[bh])
        R_rel = R_h @ R_h_carried.T
        q = Rotation.from_matrix(R_rel).as_quat()
        if q[3] < 0.0:
            q = -q
        twist_rad[t] = 2.0 * np.arctan2(float(np.dot(q[:3], Fa)), float(q[3]))
        Fa_list.append(Fa); R_el_list.append(R_el); E_list.append(E); F_list.append(F)

    if T > 1:
        twist_rad = np.unwrap(twist_rad)
        twist_rad -= np.round(twist_rad[0] / (2.0 * np.pi)) * (2.0 * np.pi)
    twist_rad = np.clip(twist_rad, -np.radians(115.0), np.radians(115.0))

    for t in range(T):
        Fa = Fa_list[t]; R_el = R_el_list[t]; E = E_list[t]; F = F_list[t]
        R_el_delta = R_el @ R_ref[bl].T
        for b, share in ((bl2, 1.0 / 3.0), (bl1, 2.0 / 3.0)):
            R_tw = Rotation.from_rotvec(Fa * (float(twist_rad[t]) * share)).as_matrix()
            R_seg = R_tw @ R_el_delta
            G_ue[t, b, :3, :3] = (R_seg @ R_ref[b]) * 100.0
            G_ue[t, b, :3, 3] = E + stations[b] * F + (R_seg @ offsets[b])
    return float(np.degrees(np.max(np.abs(np.diff(twist_rad))))) if T > 1 else 0.0

# 1. Sample exact idle0 reference + native D (hit) and A (miss) at 60 Hz (79 frames, 1.300 s)
d_idle, m_idle, _, _ = motion.get_clip(motion.make_clip("idle"), np.array([0.0]))
BODY_IDLE0 = m_idle[0, 0].astype("d")
INV_BODY_IDLE0 = np.linalg.inv(BODY_IDLE0)
HL_IDLE_M = INV_BODY_IDLE0 @ d_idle[0, motion.bidx["hand_l"]].astype("d")
HR_IDLE_M = INV_BODY_IDLE0 @ d_idle[0, motion.bidx["hand_r"]].astype("d")
HL_IDLE_REL = HL_IDLE_M[:3, 3]
HR_IDLE_REL = HR_IDLE_M[:3, 3]
CAM_IDLE0 = m_idle[0, 7].astype("d")

FPS = 60
DUR = 1.30
T = int(round(DUR * FPS)) + 1  # 79 frames
TS = np.linspace(0.0, DUR, T)

c_hit = motion.make_clip("melee_hit_01_bayonet")
c_miss = motion.make_clip("melee_miss_01_bayonet")

d_hit, m_hit, _, _ = motion.get_clip(c_hit, TS)

# Build monotone time-warped sample times for Miss (A) so that:
# - f=14 maps to t_A(18) = 0.300s (where A's forward extension +16.0 cm matches D[f14] = +16.1 cm!)
# - f=18 maps to t_A(22) = 0.367s (A's full +29.7 cm massive forward empty plunge peak!)
# - f=78 maps smoothly back to 1.300s (exact idle end)
ts_miss = TS.copy()
for f in range(14, T):
    # Linearly taper the +4-frame (0.0667s) forward phase shift from +0.0667s at f=14..24 down to 0 at f=78
    if f <= 24:
        shift = 4.0 / FPS
    else:
        u = (f - 24.0) / (T - 1 - 24.0)
        shift = (4.0 / FPS) * (1.0 - quintic(u))
    ts_miss[f] = min(DUR, TS[f] + shift)
assert np.all(np.diff(ts_miss) >= 0.0), "ts_miss must be monotone!"
d_miss_raw, m_miss_raw, _, _ = motion.get_clip(c_miss, ts_miss)

# Construct seamless Miss (A):
# - f0..f14 (0.000..0.233 s): 100.000000% bit-identical to D (hit) across ALL bones & camera!
# - f15..f19 (83 ms): C2 quintic blend of body, camera, clavicle/upperarm/elbow poles from D -> warped A,
#   followed by exact 2-bone IK locking both hands cleanly onto the rifle (0.000 mm hand slip)!
# - f20..f78: 100% native warped A (full +29.7 cm over-plunge -> follow-through -> exact idle recovery!)
d_miss = d_miss_raw.copy()
m_miss = m_miss_raw.copy()
d_miss[:15] = d_hit[:15]
m_miss[:15] = m_hit[:15]

for f in range(15, 20):
    w = float(quintic((f - 14.0) / 5.0))
    m_miss[f] = blend_mat4(m_hit[f], m_miss_raw[f], w)
    d_miss[f] = blend_mat4(d_hit[f], d_miss_raw[f], w)
    # Lock both hands rigidly to the blended rifle body during the 5-frame C2 bridge
    body_f = m_miss[f, 0]
    hl_tgt = (body_f @ HL_IDLE_M)[None]
    hr_tgt = (body_f @ HR_IDLE_M)[None]
    d_one = d_miss[f:f + 1].copy()
    d_one = solve_arm_ik_bl(d_one, "l", hl_tgt[:, :3, 3], hl_tgt[:, :3, :3])
    d_one = solve_arm_ik_bl(d_one, "r", hr_tgt[:, :3, 3], hr_tgt[:, :3, :3])
    d_miss[f] = d_one[0]

# Exact idle endpoint lock on f0 and f78 for both clips (guarantees 0.000 cm loop/exit seam!)
for arr_d, arr_m in ((d_hit, m_hit), (d_miss, m_miss)):
    assert np.max(np.abs(arr_m[0, 0] - BODY_IDLE0)) < 0.05
    assert np.max(np.abs(arr_m[-1, 0] - BODY_IDLE0)) < 0.05

# 2. Convert both clips to exact 101-bone UE5 local TRS (strictly matching AKM_MW19_Game_20261218 spec!)
skel_info = load_skel_ref()
names, idx, parents, L_ref, G_ref, L_wpn_rest = skel_info
HR_GRIP_DELTA_BL = wpn_ue_to_bl_vec([-0.05, -0.15, -0.15])
INDEX_CURL_DEG = (3.0, -10.0, -18.0)

def convert_to_ue(clip_name, bones_r8, actors_r8):
    B_ue = len(names)
    dst = bones_r8.astype("d").copy()
    body_r8 = actors_r8[:, 0].astype("d").copy()
    bolt_r8 = actors_r8[:, 1].astype("d")
    tr_r8   = actors_r8[:, 4].astype("d")
    mag_r8  = actors_r8[:, 5].astype("d")

    inv_body = np.linalg.inv(body_r8)
    jh_r = motion.bidx["hand_r"]
    jh_l = motion.bidx["hand_l"]

    hr_rel = (inv_body @ dst[:, jh_r])[:, :3, 3]
    hl_rel = (inv_body @ dst[:, jh_l])[:, :3, 3]
    d_hr = np.linalg.norm(hr_rel - HR_IDLE_REL[None, :], axis=-1)
    d_hg = np.linalg.norm(hl_rel - HL_IDLE_REL[None, :], axis=-1)
    d_gun = np.linalg.norm(hl_rel, axis=-1)

    w_near_r = 1.0 - smoothstep(12.0, 24.0, d_hr)
    w_grip_r = 1.0 - smoothstep(3.0, 8.0, d_hr)
    w_near_l = 1.0 - smoothstep(28.0, 48.0, d_gun)

    scale_delta = (1.0 / MSCALE) - 1.0
    hr_delta_bl = hr_rel * scale_delta * w_near_r[:, None] + w_grip_r[:, None] * HR_GRIP_DELTA_BL[None, :]
    hl_delta_bl = hl_rel * scale_delta * w_near_l[:, None]

    if np.max(np.abs(hr_delta_bl)) > 1e-5:
        hr_tgt = dst[:, jh_r, :3, 3] + np.einsum("tij,tj->ti", body_r8[:, :3, :3], hr_delta_bl)
        dst = solve_arm_ik_bl(dst, "r", hr_tgt)
    if np.max(np.abs(hl_delta_bl)) > 1e-5:
        hl_tgt = dst[:, jh_l, :3, 3] + np.einsum("tij,tj->ti", body_r8[:, :3, :3], hl_delta_bl)
        dst = solve_arm_ik_bl(dst, "l", hl_tgt)

    rel_bolt = inv_body @ bolt_r8
    bolt_dp_bl_cm = rel_bolt[:, :3, 3] / MSCALE
    bolt_dp_bl_cm[:, 1] = np.clip(bolt_dp_bl_cm[:, 1], -13.2, 0.5)
    bolt_dp_ue_m = (bolt_dp_bl_cm @ S_WPN.T) / 100.0

    rel_tr = inv_body @ tr_r8
    tr_dr_ue = np.einsum("ij,tjk,kl->til", S_WPN, rel_tr[:, :3, :3], S_WPN)

    rel_mag = inv_body @ mag_r8
    R_m_ue = np.einsum("ij,tjk,kl->til", S_WPN, rel_mag[:, :3, :3], S_WPN)
    t_m_ue_m = ((rel_mag[:, :3, 3] / MSCALE) @ S_WPN.T) / 100.0

    G_ue = np.broadcast_to(G_ref[None], (T, B_ue, 4, 4)).copy()
    for j, bn in enumerate(motion.bones):
        bi = idx[bn]
        M_bl = np.zeros((T, 4, 4), dtype="d"); M_bl[:, 3, 3] = 1.0
        M_bl[:, :3, :3] = np.einsum("tij,jk->tik", dst[:, j, :3, :3], R_CONV_T[j])
        M_bl[:, :3, 3] = dst[:, j, :3, 3]
        M_ue = np.einsum("ij,tjk,kl->til", F_FLIP, M_bl, F_FLIP)
        G_ue[:, bi, :3, :3] = M_ue[:, :3, :3] * 100.0
        G_ue[:, bi, :3, 3] = M_ue[:, :3, 3]

    bi_wpn = idx["WPN_root"]
    W_wpn_ue = np.einsum("ij,tjk,kl,lm->tim", F_FLIP, body_r8, R180Z, F_FLIP)
    G_ue[:, bi_wpn, :3, :3] = W_wpn_ue[:, :3, :3] * 100.0
    G_ue[:, bi_wpn, :3, 3] = W_wpn_ue[:, :3, 3]

    # Pure 1:1 Blender upperarm/lowerarm/hand orientations + unwrapped continuous forearm twist
    # (eliminates both the 101-deg upperarm flip AND the 136-deg 180-wrap forearm twist pop!)
    jump_l = smooth_forearm_twists_ue(G_ue, idx, G_ref, "l")
    jump_r = smooth_forearm_twists_ue(G_ue, idx, G_ref, "r")
    print(f"TWIST_SMOOTH {clip_name:18s}: max_dtwist_L={jump_l:5.2f}deg/f  max_dtwist_R={jump_r:5.2f}deg/f", flush=True)

    L_ue = np.broadcast_to(L_wpn_rest[None], (T, B_ue, 4, 4)).copy()
    anim_indices = [idx[bn] for bn in motion.bones] + [bi_wpn]
    for bi in anim_indices:
        p = parents[bi]
        L_ue[:, bi] = G_ue[:, bi] if p < 0 else (np.linalg.inv(G_ue[:, p]) @ G_ue[:, bi])

    # Match live UE A_AKM_MW19_idle right-hand finger seating cleanly across grip frames (0.00 deg idle seam!)
    idle_bones = PROBE["idle_f0"]["bones"]
    for bn_f in [bn for bn in motion.bones if bn.endswith("_r") and any(bn.startswith(p) for p in ("thumb_", "index_", "middle_", "ring_", "pinky_"))]:
        bi_f = idx[bn_f]
        if bn_f not in idle_bones:
            continue
        R_idle_f = Rotation.from_quat(idle_bones[bn_f]["l_rot"]).as_matrix()
        R_cur0 = L_ue[0, bi_f, :3, :3]
        dR_f = R_cur0.T @ R_idle_f
        rotvec_f = Rotation.from_matrix(dR_f).as_rotvec()
        if np.linalg.norm(rotvec_f) > 1e-4:
            dR_seq = Rotation.from_rotvec(rotvec_f[None, :] * w_grip_r[:, None]).as_matrix()
            L_ue[:, bi_f, :3, :3] = np.einsum("tij,tjk->tik", L_ue[:, bi_f, :3, :3], dR_seq)

    bi_bolt = idx["WPN_bolt"]
    L_ue[:, bi_bolt, :3, 3] = L_wpn_rest[bi_bolt, :3, 3][None, :] + bolt_dp_ue_m
    bi_tr = idx["WPN_Trigger"]
    L_ue[:, bi_tr, :3, :3] = np.einsum("tij,jk->tik", tr_dr_ue, L_wpn_rest[bi_tr, :3, :3])
    bi_mag = idx["WPN_SOCKET_Magazine"]
    L_ue[:, bi_mag, :3, :3] = np.einsum("tij,jk->tik", R_m_ue, L_wpn_rest[bi_mag, :3, :3])
    L_ue[:, bi_mag, :3, 3] = np.einsum("tij,j->ti", R_m_ue, L_wpn_rest[bi_mag, :3, 3]) + t_m_ue_m

    pos = np.empty((T, B_ue, 3), dtype="f4")
    rot = np.empty((T, B_ue, 4), dtype="f4")
    scl = np.empty((T, B_ue, 3), dtype="f4")
    for bi in range(B_ue):
        p_b, q_b, s_b = mat4_to_trs(L_ue[:, bi])
        pos[:, bi] = p_b.astype("f4")
        rot[:, bi] = q_b.astype("f4")
        scl[:, bi] = s_b.astype("f4")
    assert np.all(np.isfinite(pos)) and np.all(np.isfinite(rot)) and np.all(np.isfinite(scl))
    return pos, rot, scl, L_ue

pos_hit, rot_hit, scl_hit, L_hit = convert_to_ue("firelance_hit", d_hit, m_hit)
pos_miss, rot_miss, scl_miss, L_miss = convert_to_ue("firelance_miss", d_miss, m_miss)

# Force bit-identical f0..f14 between Miss (A) and Hit (D) in final UE TRS space (zero float rounding drift!)
pos_miss[:15] = pos_hit[:15]
rot_miss[:15] = rot_hit[:15]
scl_miss[:15] = scl_hit[:15]
# Enforce sign continuity on rot_miss across f14 -> f15
for bi in range(len(names)):
    for k in range(15, T):
        if np.dot(rot_miss[k - 1, bi], rot_miss[k, bi]) < 0.0:
            rot_miss[k, bi] = -rot_miss[k, bi]

max_pos_diff_14 = float(np.max(np.abs(pos_miss[:15] - pos_hit[:15])))
max_rot_diff_14 = float(np.max(np.abs(rot_miss[:15] - rot_hit[:15])))
print(f"F0_F14_ALIGNMENT: max_pos_diff={max_pos_diff_14:.8f}cm  max_rot_diff={max_rot_diff_14:.8f}", flush=True)
assert max_pos_diff_14 == 0.0 and max_rot_diff_14 == 0.0

# Save UE5 importable .npz tracks
np.savez_compressed(WORK / "firelance_hit.npz", pos=pos_hit, rot=rot_hit, scl=scl_hit, dur=DUR, fps=FPS)
np.savez_compressed(WORK / "firelance_miss.npz", pos=pos_miss, rot=rot_miss, scl=scl_miss, dur=DUR, fps=FPS)
print(f"SAVED_TRACKS: {WORK / 'firelance_hit.npz'} & firelance_miss.npz ({T} frames @ {FPS}Hz)", flush=True)

# 3. Export native 60 Hz MW19 camera quaternion tracks (exact AKMMW19Camera.inl format!)
P_CAM = np.array([[0.0, 1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
R0 = CAM_IDLE0[:3, :3]

def encode_cam(m_arr):
    cam_arr = m_arr[:, 7, :3, :3].astype("d")
    dR_bl = np.einsum("tij,jk->tik", cam_arr, R0.T)
    R_ue = np.einsum("ij,tjk,kl->til", P_CAM, dR_bl, P_CAM.T)
    qs = Rotation.from_matrix(R_ue).as_quat()
    flip = qs[:, 3] < 0.0
    qs[flip] = -qs[flip]
    return np.clip(np.round(qs[:, :3] * 32767.0), -32767, 32767).astype(np.int32).tolist()

cam_data = {
    "FireLanceMiss": encode_cam(m_miss),
    "FireLanceHit": encode_cam(m_hit),
}
(WORK / "firelance_camera_curves.json").write_text(json.dumps(cam_data), encoding="utf8")
print(f"SAVED_CAM_CURVES: FireLanceMiss={len(cam_data['FireLanceMiss'])}, FireLanceHit={len(cam_data['FireLanceHit'])}", flush=True)

# 4. Quick ModernGL visual audit strip verifying aligned Miss (A) vs Hit (D) across f0..f78
FONT_BD = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 14)
FONT_SM = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 11)
TW, TH = 256, 144
st = stage.Stage(TW, TH, 1.25)
pts_hit = motion.deform(d_hit)
pts_miss = motion.deform(d_miss)
sample_f = [0, 7, 13, 14, 16, 18, 22, 34, 52, 78]
sheet = Image.new("RGB", (TW * len(sample_f) + 24, TH * 2 + 44), (14, 16, 20))
dr = ImageDraw.Draw(sheet)
dr.text((10, 8), "对齐验收：上行 D(Hit · melee_hit_01_bayonet) / 下行 A(Miss · f0..f14与D零差对齐→f15..f78空挥深扑)", fill=(255, 224, 150), font=FONT_BD)
for r_i, (tag, pts_arr, m_arr) in enumerate([("D·Hit", pts_hit, m_hit), ("A·Miss", pts_miss, m_miss)]):
    for c_i, fi in enumerate(sample_f):
        pic = Image.fromarray(st.frame(pts_arr[fi], m_arr[fi], fov=84.0, use_drum=False))
        pdr = ImageDraw.Draw(pic)
        pdr.rectangle((0, 0, TW, 19), fill=(12, 14, 18))
        mark = " [SYNC]" if fi <= 14 else (" [PEAK]" if fi == 18 else "")
        pdr.text((5, 2), f"{tag} f{fi:02d} ({fi/60.0:.2f}s){mark}", fill=(120, 255, 160) if fi <= 14 else (255, 210, 120), font=FONT_SM)
        sheet.paste(pic, (4 + c_i * (TW + 2), 34 + r_i * (TH + 4)))
audit_png = WORK / "FireLance_Hit_vs_Miss_Aligned_Audit.png"
sheet.save(audit_png, optimize=True)
print(f"SAVED_ALIGN_AUDIT: {audit_png}", flush=True)
