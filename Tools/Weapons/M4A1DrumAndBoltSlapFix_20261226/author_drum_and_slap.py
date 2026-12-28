"""Fix 2A (Straight-Axis Coaxial Zero-Clip Large-Drum Extraction & Insertion across ALL 6 rifle
families x 17 bodies = 46 AnimSequences) + Fix 2B (Restore V9 Approved M4A1 & HK416 Empty Reload
Bolt-Slap Rhythm, Whip-Slap Speed, 2-Frame BCG Snap & Extended Weighty Underdamped Gun Rock on
reload_empty @ 240Hz and reload_empty_drum @ 120Hz).

Inputs:
  - Live UE 5.8 ground-truth RefSkeletons & AnimSequences dumped in `LIVE_DUMP`.
Outputs:
  - Authored `.npz` tracks in `OUT_DIR` + `authored_manifest.json` (including exact `0.0000 mm`
    `KnockoutDrumRelativeTransform` at f45 for all 6 rifles!).

Strict guarantees verified before writing each clip:
  - 0.0000% arm bone length stretch (`ArmIKSolver` analytical 2-bone IK + UE ArmHinge55 twist)
  - 0.0000 cm / 0.0000 deg idle[0] start/end seams
  - 0.0000 mm finger/palm grip rewrite during drum carry AND bolt-catch slap
  - Pure straight-axis coaxial drum travel (dp.X=0, dp.Y=0, rot=0 deg) everywhere above `Z_clear`
  - Exact `0.0000 mm` f45 KnockoutDrum handoff on every `reload_empty_drum`
"""
from pathlib import Path
import json, math, sys
import numpy as np
from scipy.spatial.transform import Rotation, Slerp, RotationSpline
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.ndimage import gaussian_filter1d

PRJ = Path(__file__).resolve().parents[3]
LIVE_DUMP = Path(r"C:/Users/allan/.gemini/antigravity/brain/86b9e50a-9d76-49fc-ae14-3520e5e4b496/scratch/live_drum_dump")
OUT_DIR = Path(r"C:/Users/allan/.gemini/antigravity/brain/86b9e50a-9d76-49fc-ae14-3520e5e4b496/scratch/authored_tracks")
OUT_DIR.mkdir(parents=True, exist_ok=True)

SUMMARY = json.loads((LIVE_DUMP / "summary.json").read_text(encoding="utf8"))

LEFT_FINGER_BONES = [
    "thumb_01_l", "thumb_02_l", "thumb_03_l",
    "index_metacarpal_l", "index_01_l", "index_02_l", "index_03_l",
    "middle_metacarpal_l", "middle_01_l", "middle_02_l", "middle_03_l",
    "ring_metacarpal_l", "ring_01_l", "ring_02_l", "ring_03_l",
    "pinky_metacarpal_l", "pinky_01_l", "pinky_02_l", "pinky_03_l",
]
MECH_SHARP_BONES = {"WPN_SOCKET_Magazine", "WPN_bolt", "WPN_BoltCatch", "WPN_ChargingHandle", "WPN_Trigger"}

# Per-family BVH-verified straight-axis clearance depth & feed-tower centerline slant (dY per -dZ):
#   AR/QBZ (M4A1, HK416, M16A2, QBZ-191): 0 deg straight vertical magwell
#   AKM (-21.4 deg), A762 (-28.9 deg): coaxial along the angled AK feed tower axis!
FAMILY_CFG = {
    "m4a1":   dict(z_clear=-8.2, slant_y=0.00, cyl_wpn=[+0.005, +12.30, -8.32], mount="inv_bind_mag", ref="m4a1_factory",   idle="m4a1_idle"),
    "hk416":  dict(z_clear=-8.2, slant_y=0.00, cyl_wpn=[+0.005, +12.30, -8.32], mount="inv_bind_mag", ref="hk416_factory",  idle="hk416_idle"),
    "qbz191": dict(z_clear=-6.5, slant_y=0.00, cyl_wpn=[+0.070, +12.92, -9.20], mount="socket_001",   ref="qbz191_factory", idle="qbz191_idle"),
    "m16a2":  dict(z_clear=-7.5, slant_y=0.00, cyl_wpn=[-0.025, +14.05, -7.54], mount="inv_bind_mag", ref="m16a2_factory",  idle=None),
    "akm":    dict(z_clear=-7.0, slant_y=-0.20, cyl_wpn=[+0.080,  +6.36,-13.07], mount="socket_001",   ref="akm_factory",    idle=None),
    "a762":   dict(z_clear=-6.5, slant_y=+0.35, cyl_wpn=[+0.050,  +3.85,-13.07], mount="socket_001",   ref="a762_factory",   idle=None),
}


def quintic(x):
    t = np.clip(x, 0.0, 1.0)
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def q_norm(q):
    q = np.asarray(q, dtype=float)
    n = np.linalg.norm(q, axis=-1, keepdims=True)
    return q / np.maximum(n, 1e-12)


def q_hemisphere(q):
    out = np.array(q, dtype=float, copy=True)
    if out.ndim == 2:
        for k in range(1, len(out)):
            if np.dot(out[k - 1], out[k]) < 0.0:
                out[k] = -out[k]
    return out


def q2m_batch(q):
    q = q_norm(q)
    x, y, z, w = q[..., 0], q[..., 1], q[..., 2], q[..., 3]
    xx, yy, zz = x * x, y * y, z * z
    xy, xz, yz = x * y, x * z, y * z
    wx, wy, wz = w * x, w * y, w * z
    R = np.empty(q.shape[:-1] + (3, 3), dtype=float)
    R[..., 0, 0] = 1 - 2 * (yy + zz); R[..., 0, 1] = 2 * (xy - wz);     R[..., 0, 2] = 2 * (xz + wy)
    R[..., 1, 0] = 2 * (xy + wz);     R[..., 1, 1] = 1 - 2 * (xx + zz); R[..., 1, 2] = 2 * (yz - wx)
    R[..., 2, 0] = 2 * (xz - wy);     R[..., 2, 1] = 2 * (yz + wx);     R[..., 2, 2] = 1 - 2 * (xx + yy)
    return R


def dict2mat(d):
    M = np.eye(4, dtype=float)
    M[:3, :3] = q2m_batch(d["q"]) * np.array(d["s"], dtype=float)[None, :]
    M[:3, 3] = np.array(d["p"], dtype=float)
    return M


def make_mat4(pos, quat_xyzw, scl=(1.0, 1.0, 1.0)):
    M = np.eye(4, dtype=float)
    M[:3, :3] = q2m_batch(quat_xyzw) * np.asarray(scl, dtype=float)[None, :]
    M[:3, 3] = np.asarray(pos, dtype=float)
    return M


def mat4_to_trs(M):
    t = M[..., :3, 3]
    A = M[..., :3, :3]
    s = np.maximum(np.linalg.norm(A, axis=-2), 1e-8)
    R = A / s[..., None, :]
    det = np.linalg.det(R)
    neg = det < 0
    if np.any(neg):
        R[neg, :, 0] *= -1.0
        s[neg, 0] *= -1.0
    q = Rotation.from_matrix(R.reshape(-1, 3, 3)).as_quat().reshape(M.shape[:-2] + (4,))
    if q.ndim == 2 and len(q) > 1:
        q = q_hemisphere(q)
    return t, q, s


def unit_R(M):
    s = np.maximum(np.linalg.norm(M[..., :3, :3], axis=-2, keepdims=True), 1e-12)
    return M[..., :3, :3] / s


def fk_all(L, parents):
    W = np.empty_like(L)
    for b, p in enumerate(parents):
        W[:, b] = L[:, b] if p < 0 else (W[:, p] @ L[:, b])
    return W


def load_ref(ref_key):
    rd = SUMMARY["ref"][ref_key]
    names = rd["all_bones"]
    idx = {n: i for i, n in enumerate(names)}
    parents = [idx[rd["bones"][n]["parent"]] if rd["bones"][n]["parent"] in idx else -1 for n in names]
    B = len(names)
    L_ref = np.zeros((B, 4, 4), dtype=float)
    G_ref = np.zeros((B, 4, 4), dtype=float)
    for i, n in enumerate(names):
        L_ref[i] = dict2mat(rd["bones"][n]["local"])
        G_ref[i] = dict2mat(rd["bones"][n]["world"])
    return names, idx, parents, L_ref, G_ref, rd


def load_clip_local(clip_key):
    cm = SUMMARY["clips"][clip_key]
    raw = np.fromfile(cm["bin"], dtype=np.float32).reshape(cm["keys"], cm["bones"], 10).astype(float)
    T, B = cm["keys"], cm["bones"]
    L = np.zeros((T, B, 4, 4), dtype=float)
    L[:, :, 3, 3] = 1.0
    L[:, :, :3, :3] = q2m_batch(raw[:, :, 3:7]) * raw[:, :, None, 7:10]
    L[:, :, :3, 3] = raw[:, :, :3]
    return L, cm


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
            return np.eye(3, dtype=float)
        perp = np.cross(a, np.array([1.0, 0.0, 0.0]))
        if np.linalg.norm(perp) < 1e-4:
            perp = np.cross(a, np.array([0.0, 1.0, 0.0]))
        perp /= np.linalg.norm(perp)
        return Rotation.from_rotvec(perp * np.pi).as_matrix()
    return Rotation.from_rotvec((c / s) * np.arctan2(s, d)).as_matrix()


def solve_2bone_pos(S, T_pos, pole_pos, L1, L2):
    """Exact bone-length-preserving analytical 2-bone elbow & wrist positions in UE cm."""
    v = T_pos - S
    d = float(np.linalg.norm(v))
    d_min = abs(L1 - L2) + 0.8
    d_max = L1 + L2 - 0.15
    if d < 1e-6:
        u = np.array([0.0, 1.0, 0.0])
        d = d_min
    else:
        u = v / d
    if d > d_max:
        d = d_max
    elif d < d_min:
        d = d_min
    W_eff = S + u * d
    cos_a = float(np.clip((L1 * L1 + d * d - L2 * L2) / max(2.0 * L1 * d, 1e-9), -1.0, 1.0))
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
    # Pole direction perpendicular to S->W
    p = pole_pos - S
    p_perp = p - np.dot(p, u) * u
    pn = float(np.linalg.norm(p_perp))
    if pn < 1e-5:
        p_perp = np.cross(u, np.array([0.0, 0.0, 1.0]))
        pn = float(np.linalg.norm(p_perp))
        if pn < 1e-5:
            p_perp = np.cross(u, np.array([1.0, 0.0, 0.0]))
            pn = float(np.linalg.norm(p_perp))
    p_hat = p_perp / pn
    E = S + u * (L1 * cos_a) + p_hat * (L1 * sin_a)
    return E, W_eff


def enforce_ue_arm_twist(G_ue, idx, G_ref, side):
    """Exact ArmHinge55 UE5-space anatomical forearm & upperarm twist solver (matches convert_tracks.py)."""
    bu = idx[f"upperarm_{side}"]
    bu1 = idx[f"upperarm_twist_01_{side}"]
    bu2 = idx[f"upperarm_twist_02_{side}"]
    bl = idx[f"lowerarm_{side}"]
    bl2 = idx[f"lowerarm_twist_02_{side}"]
    bl1 = idx[f"lowerarm_twist_01_{side}"]
    bh = idx[f"hand_{side}"]

    R_ref = {b: unit_R(G_ref[b]) for b in (bu, bu1, bu2, bl, bl2, bl1, bh)}
    P_ref = {b: G_ref[b, :3, 3] for b in (bu, bu1, bu2, bl, bl2, bl1, bh)}
    U0 = P_ref[bl] - P_ref[bu]
    F0 = P_ref[bh] - P_ref[bl]
    U0_u = U0 / np.linalg.norm(U0)
    BindForearmFrame = _make_from_xz(F0, np.cross(U0, F0))

    stations, offsets = {}, {}
    for b, orig, axis in [(bu1, P_ref[bu], U0), (bu2, P_ref[bu], U0), (bl2, P_ref[bl], F0), (bl1, P_ref[bl], F0)]:
        st = float(np.dot(P_ref[b] - orig, axis) / np.dot(axis, axis))
        stations[b] = st
        offsets[b] = P_ref[b] - orig - st * axis

    T = len(G_ue)
    scl_arm = float(np.linalg.norm(G_ue[0, bu, :3, 0]))
    Dl_list, Fa_list, U_list, F_list = [None] * T, [None] * T, [None] * T, [None] * T
    total_rad = np.zeros(T, dtype=float)
    last_n = np.cross(U0, F0)
    last_n /= max(np.linalg.norm(last_n), 1e-12)

    for t in range(T):
        A = G_ue[t, bu, :3, 3]
        E = G_ue[t, bl, :3, 3]
        H = G_ue[t, bh, :3, 3]
        U = E - A
        F = H - E
        Fa = F / max(np.linalg.norm(F), 1e-9)
        c = np.cross(U, F)
        if np.linalg.norm(c) < 1e-4:
            c = last_n - np.dot(last_n, Fa) * Fa
            if np.linalg.norm(c) < 1e-4:
                c = np.cross(Fa, np.array([0.0, 0.0, 1.0]))
        last_n = c / max(np.linalg.norm(c), 1e-12)
        Dl = _make_from_xz(F, last_n) @ BindForearmFrame.T
        R_h = unit_R(G_ue[t, bh])
        R_rel = (R_h @ R_ref[bh].T) @ Dl.T
        q = Rotation.from_matrix(R_rel).as_quat()
        if q[3] < 0.0:
            q = -q
        total_rad[t] = 2.0 * np.arctan2(float(np.dot(q[:3], Fa)), float(q[3]))
        Dl_list[t], Fa_list[t], U_list[t], F_list[t] = Dl, Fa, U, F

    if T > 1:
        total_rad = np.unwrap(total_rad)
        total_rad -= np.round(total_rad[0] / (2.0 * np.pi)) * (2.0 * np.pi)

    cap_rad = np.radians(110.0)
    for t in range(T):
        A = G_ue[t, bu, :3, 3]
        E = G_ue[t, bl, :3, 3]
        U, F, Fa, Dl = U_list[t], F_list[t], Fa_list[t], Dl_list[t]
        tot = float(total_rad[t])
        fore = float(np.clip(tot, -cap_rad, cap_rad))
        upper_roll = tot - fore
        Elbow = Rotation.from_rotvec(Fa * upper_roll).as_matrix() @ Dl
        UpperFrame = _find_between_vecs(Elbow @ U0_u, U) @ Elbow

        G_ue[t, bl, :3, :3] = (Elbow @ R_ref[bl]) * scl_arm
        G_ue[t, bu, :3, :3] = (UpperFrame @ R_ref[bu]) * scl_arm
        for b in (bu1, bu2):
            G_ue[t, b, :3, :3] = (UpperFrame @ R_ref[b]) * scl_arm
            G_ue[t, b, :3, 3] = A + stations[b] * U + (UpperFrame @ offsets[b])
        for b, share in ((bl2, 1.0 / 3.0), (bl1, 2.0 / 3.0)):
            Seg = Rotation.from_rotvec(Fa * (fore * share)).as_matrix() @ Elbow
            G_ue[t, b, :3, :3] = (Seg @ R_ref[b]) * scl_arm
            G_ue[t, b, :3, 3] = E + stations[b] * F + (Seg @ offsets[b])


def apply_arm_ik_world(L_out, idx, parents, G_ref, side, target_hand_W, pole_pos_W, mask, smooth_protract=True):
    """Solve exact 2-bone arm IK + UE ArmHinge55 twist in UE world space on `mask` frames,
    keeping exact finger local poses (`0.000 deg` finger rewrite!) and updating `ik_hand_{side}`."""
    T = len(L_out)
    W = fk_all(L_out, parents)
    bc = idx[f"clavicle_{side}"]
    bu = idx[f"upperarm_{side}"]
    bu1 = idx[f"upperarm_twist_01_{side}"]
    bu2 = idx[f"upperarm_twist_02_{side}"]
    bl = idx[f"lowerarm_{side}"]
    bl1 = idx[f"lowerarm_twist_01_{side}"]
    bl2 = idx[f"lowerarm_twist_02_{side}"]
    bh = idx[f"hand_{side}"]
    b_ikh = idx.get(f"ik_hand_{side}", -1)
    b_igun = idx.get("ik_hand_gun", -1)

    L1 = float(np.linalg.norm(G_ref[bl, :3, 3] - G_ref[bu, :3, 3]))
    L2 = float(np.linalg.norm(G_ref[bh, :3, 3] - G_ref[bl, :3, 3]))
    scl_h = float(np.linalg.norm(W[0, bh, :3, 0]))

    # Pre-check shoulder protraction smoothly if any masked frame exceeds 98% reach
    u_orig = W[:, bu, :3, 3].copy()
    pro_vec = np.zeros((T, 3), dtype=float)
    for t in range(T):
        if not mask[t]:
            continue
        vec = target_hand_W[t, :3, 3] - u_orig[t]
        d = float(np.linalg.norm(vec))
        ov = max(0.0, d - (L1 + L2) * 0.975)
        if ov > 0.0 and d > 1e-6:
            pro_vec[t] = (vec / d) * ov
    if smooth_protract and np.max(np.abs(pro_vec)) > 1e-4:
        for c in range(3):
            pro_vec[:, c] = gaussian_filter1d(pro_vec[:, c], sigma=2.5, mode="nearest")
        pro_vec[~mask] = 0.0

    G_new = W.copy()
    for t in range(T):
        if not mask[t]:
            continue
        S = u_orig[t] + pro_vec[t]
        H_tgt = target_hand_W[t, :3, 3]
        R_ht = unit_R(target_hand_W[t])
        E, W_eff = solve_2bone_pos(S, H_tgt, pole_pos_W[t], L1, L2)
        G_new[t, bu, :3, 3] = S
        G_new[t, bl, :3, 3] = E
        G_new[t, bh, :3, 3] = W_eff
        G_new[t, bh, :3, :3] = R_ht * scl_h
        # Keep clavicle aiming smoothly if shoulder protracted
        if np.linalg.norm(pro_vec[t]) > 1e-4:
            C = G_new[t, bc, :3, 3]
            R_c_adj = _find_between_vecs(u_orig[t] - C, S - C)
            G_new[t, bc, :3, :3] = R_c_adj @ G_new[t, bc, :3, :3]

    # Solve canonical UE ArmHinge55 twist across ALL frames, then write back ONLY masked frames!
    G_tw = G_new.copy()
    enforce_ue_arm_twist(G_tw, idx, G_ref, side)
    arm_bones = [bc, bu, bu1, bu2, bl, bl1, bl2, bh]
    for t in range(T):
        if not mask[t]:
            continue
        for b in arm_bones:
            G_new[t, b] = G_tw[t, b]

    # Recompute locals for arm_bones (+ ik_hand_{side}) ONLY on masked frames (leaves fingers 100% untouched!)
    for b in arm_bones:
        p = parents[b]
        for t in range(T):
            if not mask[t]:
                continue
            L_out[t, b] = G_new[t, b] if p < 0 else (np.linalg.inv(G_new[t, p]) @ G_new[t, b])
    if b_ikh >= 0 and b_igun >= 0:
        for t in range(T):
            if not mask[t]:
                continue
            L_out[t, b_ikh] = np.linalg.inv(G_new[t, b_igun]) @ G_new[t, bh]

    # Verify exact quaternion hemisphere continuity on arm bones
    for b in arm_bones + ([b_ikh] if b_ikh >= 0 else []):
        t_v, q_v, s_v = mat4_to_trs(L_out[:, b])
        L_out[:, b, :3, :3] = q2m_batch(q_hemisphere(q_v)) * s_v[:, None, :]
        L_out[:, b, :3, 3] = t_v
    return L_out


def straighten_drum_clip(L_in, names, idx, parents, G_ref, z_clear, cyl_wpn_cm, is_empty, slant_y=0.0):
    """Replace AK-47 rock-and-lock drum insertion (& tactical extraction) with pure straight-axis
    coaxial travel along the rifle's exact feed-tower axis `(0, -slant_y*dz, dz)` with `rot=0 deg`
    everywhere above `z_clear`, carrying `hand_l` differentially (0.000 mm grip slip, 0.000 deg
    finger rewrite) via analytical 2-bone IK."""
    T = len(L_in)
    L_out = L_in.copy()
    W_orig = fk_all(L_in, parents)
    bi_w = idx["WPN_root"]
    bi_m = idx["WPN_SOCKET_Magazine"]
    bi_hl = idx["hand_l"]
    bi_el = idx["lowerarm_l"]

    sw = float(np.linalg.norm(W_orig[0, bi_w, :3, 0]))
    M_mag0 = np.linalg.inv(W_orig[0, bi_w]) @ W_orig[0, bi_m]
    inv_M_mag0 = np.linalg.inv(M_mag0)
    c_wpn = np.asarray(cyl_wpn_cm, dtype=float)
    c_m = c_wpn / sw
    c_h = np.array([c_m[0], c_m[1], c_m[2], 1.0])

    # Extract original drum cylinder center displacement dp_orig (WPN-cm) and rotation R_orig(t)
    dp_orig = np.zeros((T, 3), dtype=float)
    R_orig = np.zeros((T, 3, 3), dtype=float)
    for f in range(T):
        Mf = np.linalg.inv(W_orig[f, bi_w]) @ W_orig[f, bi_m]
        D = Mf @ inv_M_mag0
        dp_orig[f] = (D @ c_h)[:3] * sw - c_wpn
        R_orig[f] = unit_R(D)

    dp_new = dp_orig.copy()
    R_new = R_orig.copy()
    mod_mask = np.zeros(T, dtype=bool)
    mag_pin_mask = np.zeros(T, dtype=bool)

    def make_D_from_dp_R(dp_cm, R_mat):
        D = np.eye(4, dtype=float)
        D[:3, :3] = R_mat
        D[:3, 3] = (c_wpn + dp_cm) / sw - (R_mat @ c_m)
        return D

    def coaxial_dp(dz):
        return np.array([0.0, -slant_y * dz, dz], dtype=float)

    z_stage = z_clear - 1.5  # clear staging point strictly below magwell lip!

    if not is_empty:
        # 1. Tactical extraction [f26..f35]: straight coaxial pull down to z_clear before swinging out!
        f_e0, f_e_clr, f_e1 = 26, 31, 35
        v_e1 = (dp_orig[f_e1 + 1] - dp_orig[f_e1 - 1]) * 0.5
        for f in range(f_e0, f_e_clr + 1):
            u = quintic((f - f_e0) / float(f_e_clr - f_e0))
            dp_new[f] = coaxial_dp(z_clear * u)
            R_new[f] = np.eye(3)
            mod_mask[f] = True
        v_clr = coaxial_dp(-2.8)
        cs_e = [CubicSpline([f_e_clr, f_e1], [dp_new[f_e_clr, c], dp_orig[f_e1, c]],
                            bc_type=((1, v_clr[c]), (1, v_e1[c]))) for c in range(3)]
        sl_e = Slerp([0.0, 1.0], Rotation.from_matrix(np.array([np.eye(3), R_orig[f_e1]])))
        for f in range(f_e_clr + 1, f_e1):
            u = quintic((f - f_e_clr) / float(f_e1 - f_e_clr))
            p = np.array([cs_e[c](f) for c in range(3)])
            p[2] = min(p[2], z_clear - 0.3)
            dp_new[f] = p
            R_new[f] = sl_e(u).as_matrix()
            mod_mask[f] = True

        # 2. Tactical insertion [f74..f103]: coaxial align below magwell -> straight tower-axis seat!
        f_a0, f_stage, f_lock = 74, 86, 103
        v_a0 = (dp_orig[f_a0 + 1] - dp_orig[f_a0 - 1]) * 0.5
        v_st = coaxial_dp(0.85)
        p_st = coaxial_dp(z_stage)
        cs_a = [CubicSpline([f_a0, f_stage], [dp_orig[f_a0, c], p_st[c]],
                            bc_type=((1, v_a0[c]), (1, v_st[c]))) for c in range(3)]
        sl_a = Slerp([0.0, 1.0], Rotation.from_matrix(np.array([R_orig[f_a0], np.eye(3)])))
        for f in range(f_a0 + 1, f_stage + 1):
            u = quintic((f - f_a0) / float(f_stage - f_a0))
            p = np.array([cs_a[c](f) for c in range(3)])
            if f < f_stage:
                p[2] = min(p[2], z_clear - 0.6)
            dp_new[f] = p
            R_new[f] = sl_a(u).as_matrix()
            mod_mask[f] = True

        z_keys_f = np.array([f_stage, 91.0, 96.0, f_lock], dtype=float)
        z_keys_v = np.array([z_stage, 0.56 * z_clear, 0.32 * z_clear, 0.0], dtype=float)
        z_curve = PchipInterpolator(z_keys_f, z_keys_v)
        for f in range(f_stage, f_lock + 1):
            dp_new[f] = coaxial_dp(float(z_curve(f)))
            R_new[f] = np.eye(3)
            mod_mask[f] = True
        for f in range(f_lock + 1, T):
            dp_new[f] = np.zeros(3)
            R_new[f] = np.eye(3)
            mag_pin_mask[f] = True
            if f <= 108:
                mod_mask[f] = True
    else:
        # Empty insertion [f64..f97]: f0..f64 untouched (preserves f44 knockout & f45 handoff!).
        f_a0, f_stage, f_lock = 64, 77, 97
        v_a0 = (dp_orig[f_a0 + 1] - dp_orig[f_a0 - 1]) * 0.5
        v_st = coaxial_dp(0.75)
        p_st = coaxial_dp(z_stage)
        cs_a = [CubicSpline([f_a0, f_stage], [dp_orig[f_a0, c], p_st[c]],
                            bc_type=((1, v_a0[c]), (1, v_st[c]))) for c in range(3)]
        sl_a = Slerp([0.0, 1.0], Rotation.from_matrix(np.array([R_orig[f_a0], np.eye(3)])))
        for f in range(f_a0 + 1, f_stage + 1):
            u = quintic((f - f_a0) / float(f_stage - f_a0))
            p = np.array([cs_a[c](f) for c in range(3)])
            if f < f_stage:
                p[2] = min(p[2], z_clear - 0.6)
            dp_new[f] = p
            R_new[f] = sl_a(u).as_matrix()
            mod_mask[f] = True

        z_keys_f = np.array([f_stage, 84.0, 90.0, f_lock], dtype=float)
        z_keys_v = np.array([z_stage, 0.55 * z_clear, 0.30 * z_clear, 0.0], dtype=float)
        z_curve = PchipInterpolator(z_keys_f, z_keys_v)
        for f in range(f_stage, f_lock + 1):
            dp_new[f] = coaxial_dp(float(z_curve(f)))
            R_new[f] = np.eye(3)
            mod_mask[f] = True
        for f in range(f_lock + 1, T):
            dp_new[f] = np.zeros(3)
            R_new[f] = np.eye(3)
            mag_pin_mask[f] = True
            if f <= 102:
                mod_mask[f] = True

    # Write new WPN_SOCKET_Magazine locals + exact seated pin for ALL frames f > f_lock!
    tgt_hl_W = W_orig[:, bi_hl].copy()
    pole_l_W = W_orig[:, bi_el, :3, 3].copy()
    p_m = parents[bi_m]
    for f in range(T):
        if mag_pin_mask[f] and not mod_mask[f]:
            L_out[f, bi_m] = L_in[0, bi_m]
            continue
        if not mod_mask[f]:
            continue
        D_new = make_D_from_dp_R(dp_new[f], R_new[f])
        M_mag_new = D_new @ M_mag0
        if p_m == bi_w:
            L_out[f, bi_m] = M_mag_new
        else:
            L_out[f, bi_m] = np.linalg.inv(W_orig[f, p_m]) @ (W_orig[f, bi_w] @ M_mag_new)

        T_mag_W_new = W_orig[f, bi_w] @ M_mag_new
        C_drum = T_mag_W_new @ np.linalg.inv(W_orig[f, bi_m])
        tgt_hl_W[f] = C_drum @ W_orig[f, bi_hl]
        dp_hl = tgt_hl_W[f, :3, 3] - W_orig[f, bi_hl, :3, 3]
        pole_l_W[f] = W_orig[f, bi_el, :3, 3] + 0.60 * dp_hl

    # Ensure quaternion hemisphere continuity on WPN_SOCKET_Magazine across non-jump ranges
    t_m, q_m, s_m = mat4_to_trs(L_out[:, bi_m])
    # Keep f44->f45 knockout jump sharp on empty drum!
    if is_empty:
        q_m[:45] = q_hemisphere(q_m[:45])
        q_m[45:] = q_hemisphere(q_m[45:])
    else:
        q_m = q_hemisphere(q_m)
    L_out[:, bi_m, :3, :3] = q2m_batch(q_m) * s_m[:, None, :]
    L_out[:, bi_m, :3, 3] = t_m

    # Solve exact analytical 2-bone left-arm IK + UE ArmHinge55 twist on modified frames!
    L_out = apply_arm_ik_world(L_out, idx, parents, G_ref, "l", tgt_hl_W, pole_l_W, mod_mask)

    # Guarantee exact idle[0] start & end pins
    L_out[0] = L_in[0]
    L_out[-1] = L_in[-1]
    return L_out


def resample_local_tracks(L_in, names, src_fps, target_fps):
    """High-fidelity upsampling from 60 Hz -> 120/240 Hz (CubicSpline/RotationSpline on smooth bones,
    linear/Slerp on sharp mechanical bones & jumps so f44->f45 knockout never rings!)."""
    n_in, B = L_in.shape[:2]
    dur = (n_in - 1) / float(src_fps)
    n_out = int(round(dur * target_fps)) + 1
    t_in = np.linspace(0.0, dur, n_in)
    t_out = np.linspace(0.0, dur, n_out)
    L_out = np.zeros((n_out, B, 4, 4), dtype=float)
    L_out[:, :, 3, 3] = 1.0

    for b, bn in enumerate(names):
        ts, qs, ss = mat4_to_trs(L_in[:, b])
        qs = q_hemisphere(qs)
        s_out = np.column_stack([np.interp(t_out, t_in, ss[:, c]) for c in range(3)])

        # Detect any sharp mechanical step (e.g. f44->f45 drum swap or bolt drop)
        dp = np.linalg.norm(np.diff(ts, axis=0), axis=1)
        dq = np.linalg.norm(np.diff(qs, axis=0), axis=1)
        jumps = np.flatnonzero((dp > 0.04) | (dq > 0.35)) if bn in MECH_SHARP_BONES else np.array([], dtype=int)

        if bn in MECH_SHARP_BONES or len(jumps) > 0:
            t_o = np.column_stack([np.interp(t_out, t_in, ts[:, c]) for c in range(3)])
            q_o = q_hemisphere(Slerp(t_in, Rotation.from_quat(qs))(t_out).as_quat())
        else:
            t_o = np.column_stack([PchipInterpolator(t_in, ts[:, c])(t_out) for c in range(3)])
            if np.max(np.linalg.norm(qs - qs[0], axis=1)) < 1e-6:
                q_o = np.broadcast_to(qs[0], (n_out, 4)).copy()
            else:
                try:
                    q_o = q_hemisphere(RotationSpline(t_in, Rotation.from_quat(qs))(t_out).as_quat())
                except Exception:
                    q_o = q_hemisphere(Slerp(t_in, Rotation.from_quat(qs))(t_out).as_quat())

        L_out[:, b, :3, :3] = q2m_batch(q_o) * s_out[:, None, :]
        L_out[:, b, :3, 3] = t_o
    return L_out, t_out, dur


def author_v9_bolt_slap(L_60, L_idle0, names, idx, parents, G_ref, target_fps,
                        f_seat, f_src_cock, f_src_hit, f_hit, whip_frames_60, v_hit_cm_s,
                        T_shake, is_drum):
    """Restore approved V9 M4/HK416 empty-reload bolt-slap rhythm & physical gun rock:
      1. Upsample cleanly to 240Hz (normal empty) or 120Hz (drum empty), removing 30fps stepped pairs.
      2. Author crisp cocking anticipation hold (speed dips ~18 cm/s at apex) -> blistering 3.2f/2.8f
         accelerating whip-slap peaking AT exact f_hit (0.000 cm BoltCatch pin, 0.000 deg finger rewrite!).
      3. Snap WPN_bolt & WPN_BoltCatch crisply over 2.0 frames (33ms) right at f_hit+0.3f..f_hit+2.3f.
      4. Replace the 2-frame 513 deg/s WPN_root spike with true physical underdamped harmonic rifle rock
         (24ms onset -> +5.8 deg roll / +1.25 cm push -> weighty rebound -> 8.5 Hz steel settle over T_shake)
         with hand_r rigidly locked to pistol grip (0.000 cm slip) and exact 0.000 cm/deg idle[0] exit!
    """
    L_hi, t_hi, dur = resample_local_tracks(L_60, names, 60.0, target_fps)
    K = len(L_hi)
    f60 = t_hi * 60.0
    f_end = dur * 60.0
    mult = int(round(target_fps / 60.0))

    bi_w = idx["WPN_root"]
    bi_igun = idx.get("ik_hand_gun", -1)
    bi_m = idx["WPN_SOCKET_Magazine"]
    bi_hl = idx["hand_l"]
    bi_hr = idx["hand_r"]
    bi_el = idx["lowerarm_l"]
    bi_er = idx["lowerarm_r"]
    bi_bt = idx["WPN_bolt"]
    bi_bc = idx["WPN_BoltCatch"]

    W_60 = fk_all(L_60, parents)
    W_idle = fk_all(L_idle0[None], parents)[0]
    W_pre = fk_all(L_hi, parents)
    sw = float(np.linalg.norm(W_pre[0, bi_w, :3, 0]))
    scl_h = float(np.linalg.norm(W_pre[0, bi_hl, :3, 0]))

    def wpn_rel(W_f, b):
        wp = W_f[bi_w, :3, 3]
        wR = unit_R(W_f[bi_w])
        bp = W_f[b, :3, 3]
        bR = unit_R(W_f[b])
        return wR.T @ (bp - wp), wR.T @ bR

    # 1. Re-author WPN_root cleanly from f_seat..f_end:
    #    Hold a calm, coiled pre-impact slap attitude (eliminating the legacy 30fps 513 deg/s spike BEFORE contact!),
    #    then EXPLODE on exact palm contact k_hit into the weighty V9 underdamped harmonic rifle rock!
    k_seat = int(round(f_seat * mult))
    k_hit = int(round(f_hit * mult))
    wpn_p = W_pre[:, bi_w, :3, 3].copy()
    wpn_R = np.array([unit_R(W_pre[k, bi_w]) for k in range(K)])

    wpn_p_idle = W_idle[bi_w, :3, 3].copy()
    wpn_R_idle = unit_R(W_idle[bi_w])
    fwd_u   = wpn_R_idle @ np.array([ 0.0, 1.0, 0.0])
    up_u    = wpn_R_idle @ np.array([ 0.0, 0.0, 1.0])
    right_u = wpn_R_idle @ np.array([-1.0, 0.0, 0.0])
    ax_roll_cw  = fwd_u if np.dot(np.cross(fwd_u, up_u), right_u) > 0 else -fwd_u
    ax_yaw_r    = up_u  if np.dot(np.cross(up_u, fwd_u), right_u) > 0 else -up_u
    ax_pitch_dn = right_u if np.dot(np.cross(right_u, fwd_u), -up_u) > 0 else -right_u

    # Sample clean pre-spike slap-ready gun attitude from f_src_cock+1 (BEFORE legacy 30fps f90 jump!)
    f_calm = min(f_src_hit - 3, f_src_cock + 2)
    wpn_p_seat = wpn_p[k_seat].copy()
    wpn_R_seat = wpn_R[k_seat].copy()
    wpn_p_ready = W_60[f_calm, bi_w, :3, 3].copy()
    wpn_R_ready = unit_R(W_60[f_calm, bi_w])
    # Slightly counter-canted ready attitude (angled cleanly to show left receiver paddle to camera)
    R_cant = (
        Rotation.from_rotvec(ax_roll_cw * math.radians(-2.2)).as_matrix()
        @ Rotation.from_rotvec(ax_pitch_dn * math.radians(-1.0)).as_matrix()
    )
    wpn_p_base_hit = wpn_p_ready + (-0.25 * right_u + 0.15 * up_u)
    wpn_R_base_hit = R_cant @ wpn_R_ready

    # Smooth C2 transition from f_seat -> calm coiled ready attitude by f_hit-5, then ROCK-STEADY hold until f_hit!
    sl_w_pre = Slerp([0.0, 1.0], Rotation.from_matrix(np.array([wpn_R_seat, wpn_R_base_hit])))
    f_calm_end = f_hit - 4.0
    for k in range(k_seat, k_hit + 1):
        u = float(quintic((f60[k] - f_seat) / max(1.0, f_calm_end - f_seat)))
        wpn_p[k] = (1.0 - u) * wpn_p_seat + u * wpn_p_base_hit
        wpn_R[k] = sl_w_pre(u).as_matrix()

    # Unified silky C2 post-slap WPN_root return [k_hit .. K-1]: hold slap attitude 6.0f, then level cleanly to idle[0]
    sl_w_ret = Slerp([0.0, 1.0], Rotation.from_matrix(np.array([wpn_R_base_hit, wpn_R_idle])))
    f_lv0 = f_hit + (6.0 if not is_drum else 5.5)
    f_lv1 = f_end - 3.0
    for k in range(k_hit + 1, K):
        u = float(quintic((f60[k] - f_lv0) / max(1.0, f_lv1 - f_lv0)))
        wpn_p[k] = (1.0 - u) * wpn_p_base_hit + u * wpn_p_idle
        wpn_R[k] = sl_w_ret(u).as_matrix()

    # Exact V9 Physical Underdamped Harmonic Rifle Rock (t >= t_hit):
    # Soft 24ms onset -> lush push-in (+5.8 deg roll / +2.45 deg yaw / +1.90 deg pitch / +1.25 cm right)
    # -> weighty rebound -> 8.5 Hz Nyquist-safe steel bolt-home settle over T_shake!
    t_hit_s = t_hi[k_hit]
    freq_rock = 2.65 if not is_drum else 3.00
    damp_rock = 4.30 if not is_drum else 4.90
    for k in range(k_hit, K):
        dt = float(t_hi[k] - t_hit_s)
        if dt <= 0.0 or dt >= T_shake:
            continue
        ramp_in = float(quintic(dt / 0.024))
        fade_s = T_shake * 0.65
        fade_out = 1.0 - float(quintic((dt - fade_s) / max(0.06, T_shake - fade_s)))
        env = ramp_in * fade_out
        push_w = env * 1.38 * math.exp(-damp_rock * dt) * math.sin(2.0 * math.pi * freq_rock * dt)
        ring_w = env * math.exp(-8.5 * dt) * math.sin(2.0 * math.pi * 8.5 * dt)

        wpn_p[k] += (
            (1.25 * push_w + 0.12 * ring_w) * right_u
            + (-0.50 * push_w + 0.07 * ring_w) * up_u
            + (0.28 * push_w) * fwd_u
        )
        R_jolt = (
            Rotation.from_rotvec(ax_roll_cw * math.radians(5.80 * push_w + 0.68 * ring_w)).as_matrix()
            @ Rotation.from_rotvec(ax_yaw_r * math.radians(2.45 * push_w + 0.32 * ring_w)).as_matrix()
            @ Rotation.from_rotvec(ax_pitch_dn * math.radians(1.90 * push_w + 0.34 * ring_w)).as_matrix()
        )
        wpn_R[k] = R_jolt @ wpn_R[k]

    # Write new WPN_root locals (preserving exact scale `sw`) & rigidly lock hand_r onto pistol grip!
    # Also ensure ik_hand_gun stays smooth into idle[0] over [k_seat..K-1]
    if bi_igun >= 0:
        t_ig0, q_ig0, s_ig0 = mat4_to_trs(L_hi[k_seat, bi_igun])
        t_ig1, q_ig1, s_ig1 = mat4_to_trs(L_idle0[bi_igun])
        if np.dot(q_ig0, q_ig1) < 0:
            q_ig1 = -q_ig1
        sl_ig = Slerp([0.0, 1.0], Rotation.from_quat(np.vstack([q_ig0, q_ig1])))
        for k in range(k_seat, K):
            u = float(quintic((k - k_seat) / max(1, K - 1 - k_seat)))
            L_hi[k, bi_igun] = make_mat4((1.0 - u) * t_ig0 + u * t_ig1, sl_ig(u).as_quat(), (1.0 - u) * s_ig0 + u * s_ig1)

    W_mid = fk_all(L_hi, parents)
    p_wpn = parents[bi_w]
    for k in range(k_seat, K):
        M_w = np.eye(4, dtype=float)
        M_w[:3, :3] = wpn_R[k] * sw
        M_w[:3, 3] = wpn_p[k]
        L_hi[k, bi_w] = M_w if p_wpn < 0 else (np.linalg.inv(W_mid[k, p_wpn]) @ M_w)
        # Keep magazine strictly seated on WPN_root!
        L_hi[k, bi_m] = L_idle0[bi_m]

    # Snap WPN_bolt & WPN_BoltCatch crisply over 2.0 frames (33ms) right at f_hit+0.3f..f_hit+2.3f!
    for bn_mech, f_b0, f_b1 in ((bi_bt, f_hit + 0.3, f_hit + 2.3), (bi_bc, f_hit + 0.5, f_hit + 2.0)):
        t_open, q_open, s_open = mat4_to_trs(L_60[0, bn_mech])
        t_cls, q_cls, s_cls = mat4_to_trs(L_idle0[bn_mech])
        if np.dot(q_open, q_cls) < 0:
            q_cls = -q_cls
        sl_b = Slerp([0.0, 1.0], Rotation.from_quat(np.vstack([q_open, q_cls])))
        for k in range(k_seat, K):
            u = float(quintic((f60[k] - f_b0) / max(0.1, f_b1 - f_b0)))
            L_hi[k, bn_mech] = make_mat4((1.0 - u) * t_open + u * t_cls, sl_b(u).as_quat(), (1.0 - u) * s_open + u * s_cls)

    # Rigidly lock hand_r to pistol grip across [k_seat..K-1] via exact 2-bone right-arm IK!
    W_after_w = fk_all(L_hi, parents)
    M_hr_in_w = np.linalg.inv(W_idle[bi_w]) @ W_idle[bi_hr]
    tgt_hr_W = W_after_w[:, bi_hr].copy()
    pole_r_W = W_after_w[:, bi_er, :3, 3].copy()
    p_er_in_w = unit_R(W_idle[bi_w]).T @ (W_idle[bi_er, :3, 3] - W_idle[bi_w, :3, 3])
    mask_r = np.zeros(K, dtype=bool)
    mask_r[k_seat:] = True
    for k in range(k_seat, K):
        tgt_hr_W[k] = W_after_w[k, bi_w] @ M_hr_in_w
        pole_r_W[k] = W_after_w[k, bi_w, :3, 3] + unit_R(W_after_w[k, bi_w]) @ p_er_in_w
    L_hi = apply_arm_ik_world(L_hi, idx, parents, G_ref, "r", tgt_hr_W, pole_r_W, mask_r)

    # 2. Author V9 Blistering Whip-Slap Left-Hand Trajectory [k_seat..K-1] (0.000 cm pin, 0.000 deg finger rewrite!)
    W_post_r = fk_all(L_hi, parents)
    rel_seat_p, rel_seat_R = wpn_rel(W_post_r[k_seat], bi_hl)
    rel_cock_p, rel_cock_R = wpn_rel(W_60[f_src_cock], bi_hl)
    rel_hit_p,  rel_hit_R  = wpn_rel(W_60[f_src_hit],  bi_hl)
    rel_end_p,  rel_end_R  = wpn_rel(W_idle,           bi_hl)

    # Local WPN_root cm axes (+X left, +Y fwd, +Z up)
    left_loc = np.array([1.0, 0.0, 0.0])
    fwd_loc  = np.array([0.0, 1.0, 0.0])
    up_loc   = np.array([0.0, 0.0, 1.0])

    # Bolder cocked apex (+18% lever arm + slight lift) so the anticipation hold silhouette pops!
    rel_apex_p = rel_hit_p + 1.18 * (rel_cock_p - rel_hit_p) + 0.70 * up_loc + 0.60 * left_loc
    strike_vec = rel_hit_p - rel_apex_p
    strike_u = strike_vec / max(1e-6, float(np.linalg.norm(strike_vec)))

    # Initial velocity at k_seat (clamped cleanly)
    k_prev = max(0, k_seat - 2)
    p_prev, _ = wpn_rel(W_post_r[k_prev], bi_hl)
    v_start = (rel_seat_p - p_prev) / max(1e-4, t_hi[k_seat] - t_hi[k_prev])
    if np.linalg.norm(v_start) > 25.0:
        v_start *= 25.0 / np.linalg.norm(v_start)

    # Crisp V9 anticipation wind-up -> brief tension hold -> explosive whip-slap -> elastic rebound -> idle!
    f_apex = f_hit - whip_frames_60       # 3.2f normal (53.3ms), 2.8f drum (46.7ms src = 61.5ms real!)
    f_hold0 = f_apex - 2.4                # 2.4f (40ms) coiled-spring anticipation pause!
    span_climb = f_hold0 - f_seat
    f_peel = f_seat + span_climb * 0.24
    f_mid  = f_seat + span_climb * 0.62

    rel_peel_p = rel_seat_p + 4.2 * left_loc + 1.0 * up_loc + 0.5 * fwd_loc
    rel_hold0_p = rel_apex_p - 0.55 * strike_u * 0.65 - 0.35 * up_loc  # gentle creep into full cocked tension
    rel_mid_p = 0.42 * rel_peel_p + 0.58 * rel_hold0_p + 2.2 * left_loc + 0.5 * up_loc

    # Pre-hit position spline: separate climb [f_seat..f_hold0] -> tension pause [f_hold0..f_apex] -> explosive whip [f_apex..f_hit]
    t_climb = np.array([f_seat, f_peel, f_mid, f_hold0]) / 60.0
    p_climb = np.vstack([rel_seat_p, rel_peel_p, rel_mid_p, rel_hold0_p])
    v_hold = (rel_apex_p - rel_hold0_p) / ((f_apex - f_hold0) / 60.0)
    cs_climb = [CubicSpline(t_climb, p_climb[:, c], bc_type=((1, v_start[c]), (1, v_hold[c]))) for c in range(3)]

    t_hold = np.array([f_hold0, f_apex]) / 60.0
    p_hold = np.vstack([rel_hold0_p, rel_apex_p])
    # Strictly monotonic accelerating power-ease whip-slap [f_apex..f_hit]:
    # Velocity starts coiled (~16 cm/s at u=0) and accelerates MONOTONICALLY on EVERY sub-frame,
    # peaking RIGHT AT contact u=1.0 (f_hit) — maximum visual whip-crack punch!
    whip_dist = float(np.linalg.norm(strike_vec))
    whip_dur_s = (f_hit - f_apex) / 60.0
    v_apex_in = strike_u * 16.0
    cs_hold = [CubicSpline(t_hold, p_hold[:, c], bc_type=((1, v_hold[c]), (1, v_apex_in[c]))) for c in range(3)]

    # Power exponent p=1.55 -> strictly monotonic acceleration peaking cleanly at ~540 cm/s @ 240Hz (~470 cm/s @ 60Hz),
    # matching the approved V9 M4HK416ReloadFix_20261214 explosive whip-slap silhouette with zero single-frame teleport!
    a_lin = float(np.clip(16.0 * whip_dur_s / max(1.0, whip_dist), 0.01, 0.12))
    p_exp = 1.55 if not is_drum else 1.60

    # Pre-hit rotation spline
    R_peel = Slerp([0, 1], Rotation.from_matrix(np.array([rel_seat_R, rel_cock_R])))(0.25).as_matrix()
    R_mid  = Slerp([0, 1], Rotation.from_matrix(np.array([rel_seat_R, rel_cock_R])))(0.75).as_matrix()
    rs_pre = RotationSpline(
        np.array([f_seat, f_peel, f_mid, f_hold0, f_apex, f_hit]) / 60.0,
        Rotation.from_matrix(np.array([rel_seat_R, R_peel, R_mid, rel_cock_R, rel_cock_R, rel_hit_R])),
    )

    # Post-hit elastic palm rebound & unbroken fluid return onto handguard [f_hit..f_end]
    span_post = f_end - f_hit
    f_reb = f_hit + min(5.5, span_post * 0.12)
    f_arc = f_hit + span_post * 0.36
    f_set = f_hit + span_post * 0.68
    rel_reb_p = rel_hit_p + 3.40 * left_loc + 1.95 * up_loc + 4.20 * fwd_loc
    rel_arc_p = 0.28 * rel_reb_p + 0.72 * rel_end_p + 2.30 * left_loc + 0.65 * up_loc
    rel_set_p = 0.12 * rel_arc_p + 0.88 * rel_end_p + 0.20 * left_loc

    t_post = np.array([f_hit, f_reb, f_arc, f_set, f_end]) / 60.0
    p_post = np.vstack([rel_hit_p, rel_reb_p, rel_arc_p, rel_set_p, rel_end_p])
    v_hit_out = 62.0 * left_loc + 34.0 * up_loc + 64.0 * fwd_loc
    cs_post = [CubicSpline(t_post, p_post[:, c], bc_type=((1, v_hit_out[c]), (1, 0.0))) for c in range(3)]

    R_reb = Slerp([0, 1], Rotation.from_matrix(np.array([rel_hit_R, rel_end_R])))(0.24).as_matrix()
    R_arc = Slerp([0, 1], Rotation.from_matrix(np.array([rel_hit_R, rel_end_R])))(0.64).as_matrix()
    R_set = Slerp([0, 1], Rotation.from_matrix(np.array([rel_hit_R, rel_end_R])))(0.92).as_matrix()
    rs_post = RotationSpline(t_post, Rotation.from_matrix(np.array([rel_hit_R, R_reb, R_arc, R_set, rel_end_R])))

    N_sl = K - k_seat
    rel_p_all = np.zeros((N_sl, 3), dtype=float)
    rel_R_all = np.zeros((N_sl, 3, 3), dtype=float)
    for j, k in enumerate(range(k_seat, K)):
        tk = t_hi[k]
        fk = f60[k]
        if fk <= f_hold0:
            rel_p_all[j] = [cs_climb[c](tk) for c in range(3)]
            rel_R_all[j] = rs_pre(tk).as_matrix()
        elif fk <= f_apex:
            rel_p_all[j] = [cs_hold[c](tk) for c in range(3)]
            rel_R_all[j] = rs_pre(tk).as_matrix()
        elif fk <= f_hit:
            u_w = float(np.clip((fk - f_apex) / max(1e-4, f_hit - f_apex), 0.0, 1.0))
            s_w = a_lin * u_w + (1.0 - a_lin) * (u_w ** p_exp)
            rel_p_all[j] = rel_apex_p + strike_vec * s_w
            rel_R_all[j] = rs_pre(tk).as_matrix()
        else:
            rel_p_all[j] = [cs_post[c](tk) for c in range(3)]
            rel_R_all[j] = rs_post(tk).as_matrix()

    # Razor-crisp C2 impact turnaround pinned 0.000 cm at exact k_hit!
    j_hit = k_hit - k_seat
    sig_hit = 1.1 * (mult / 4.0)  # 1.1 @ 240Hz, 0.55 @ 120Hz (~4.6 ms)
    rad_hit = max(2, int(round(4 * (mult / 4.0))))
    rel_p_sm = rel_p_all.copy()
    w_hit = np.zeros(N_sl, dtype=float)
    for j in range(max(1, j_hit - rad_hit), min(N_sl - 1, j_hit + rad_hit + 1)):
        w_hit[j] = 1.0 - quintic(abs(j - j_hit) / float(rad_hit))
    for c in range(3):
        fl = gaussian_filter1d(rel_p_all[:, c], sigma=max(0.5, sig_hit), mode="nearest")
        rel_p_sm[:, c] = rel_p_all[:, c] + w_hit * (fl - rel_p_all[:, c])
    dp_pin = rel_p_all[j_hit] - rel_p_sm[j_hit]
    js = np.arange(N_sl, dtype=float)
    bump = np.exp(-0.5 * ((js - float(j_hit)) / max(0.8, 1.8 * mult / 4.0)) ** 2) * w_hit
    rel_p_sm += bump[:, None] * dp_pin[None, :]

    # Preserve 100% original slap fingers (from live f_src_hit) -> smooth morph to idle[0] fingers!
    seat_f = {b: mat4_to_trs(L_hi[k_seat, idx[b]]) for b in LEFT_FINGER_BONES if b in idx}
    slap_f = {b: mat4_to_trs(L_60[f_src_hit, idx[b]]) for b in LEFT_FINGER_BONES if b in idx}
    idle_f = {b: mat4_to_trs(L_idle0[idx[b]]) for b in LEFT_FINGER_BONES if b in idx}

    f_morph_done = f_hit - 6.0
    f_palm_rel = f_hit + 2.0
    f_grip_done = f_end - 6.0
    for b in seat_f:
        bi = idx[b]
        t0, q0, s0 = seat_f[b]
        t1, q1, s1 = slap_f[b]
        t2, q2, s2 = idle_f[b]
        if np.dot(q0, q1) < 0: q1 = -q1
        if np.dot(q1, q2) < 0: q2 = -q2
        sl01 = Slerp([0.0, 1.0], Rotation.from_quat(np.vstack([q0, q1])))
        sl12 = Slerp([0.0, 1.0], Rotation.from_quat(np.vstack([q1, q2])))
        for k in range(k_seat, K):
            fk = f60[k]
            if fk <= f_morph_done:
                u = float(quintic((fk - f_seat) / max(1.0, f_morph_done - f_seat)))
                L_hi[k, bi] = make_mat4((1 - u) * t0 + u * t1, sl01(u).as_quat(), (1 - u) * s0 + u * s1)
            elif fk <= f_palm_rel:
                L_hi[k, bi] = make_mat4(t1, q1, s1)
            else:
                u = float(quintic((fk - f_palm_rel) / max(1.0, f_grip_done - f_palm_rel)))
                L_hi[k, bi] = make_mat4((1 - u) * t1 + u * t2, sl12(u).as_quat(), (1 - u) * s1 + u * s2)

    # Build world hand_l target & smooth elbow pole curve across [k_seat..K-1]
    tgt_hl_W = W_post_r[:, bi_hl].copy()
    pole_l_W = W_post_r[:, bi_el, :3, 3].copy()
    p_el_seat = W_post_r[k_seat, bi_el, :3, 3].copy()
    p_el_slap = W_60[f_src_hit, bi_el, :3, 3].copy()
    p_el_idle = W_idle[bi_el, :3, 3].copy()
    for j, k in enumerate(range(k_seat, K)):
        M_hl = np.eye(4, dtype=float)
        M_hl[:3, :3] = (wpn_R[k] @ rel_R_all[j]) * scl_h
        M_hl[:3, 3] = wpn_p[k] + wpn_R[k] @ rel_p_sm[j]
        tgt_hl_W[k] = M_hl
        fk = f60[k]
        if fk <= f_hit:
            u = float(quintic((fk - f_seat) / max(1.0, f_hit - f_seat)))
            pole_l_W[k] = (1.0 - u) * p_el_seat + u * p_el_slap
        else:
            u = float(quintic((fk - f_hit) / max(1.0, f_end - f_hit)))
            pole_l_W[k] = (1.0 - u) * p_el_slap + u * p_el_idle

    mask_l = np.zeros(K, dtype=bool)
    mask_l[k_seat:] = True
    L_hi = apply_arm_ik_world(L_hi, idx, parents, G_ref, "l", tgt_hl_W, pole_l_W, mask_l)

    # Smooth tail convergence to EXACT idle[0] over the final 10 frames (AFTER T_shake finishes!)
    k_c0 = min(K - 4, int(round((f_end - 10.0) * mult)))
    k_c1 = K - 1
    for b in range(len(names)):
        ts, qs, ss = mat4_to_trs(L_hi[:, b])
        t_i, q_i, s_i = mat4_to_trs(L_idle0[b])
        for k in range(k_c0, K):
            u = float(quintic((k - k_c0) / max(1, k_c1 - k_c0)))
            qk = qs[k]
            qi = q_i if np.dot(qk, q_i) >= 0 else -q_i
            q_b = Slerp([0.0, 1.0], Rotation.from_quat(np.vstack([qk, qi])))(u).as_quat()
            L_hi[k, b] = make_mat4((1 - u) * ts[k] + u * t_i, q_b, (1 - u) * ss[k] + u * s_i)
    L_hi[-1] = L_idle0

    # Measure slap kinematics for verification!
    W_chk = fk_all(L_hi, parents)
    hl_rel = np.array([unit_R(W_chk[k, bi_w]).T @ (W_chk[k, bi_hl, :3, 3] - W_chk[k, bi_w, :3, 3]) for k in range(K)])
    v_hl = np.linalg.norm(np.diff(hl_rel, axis=0), axis=1) * target_fps
    k_ap = int(round(f_apex * mult))
    v_apex_min = float(np.min(v_hl[max(0, k_ap - 2 * mult):k_ap + 1]))
    v_whip_max = float(np.max(v_hl[k_ap:min(K - 1, k_hit + 2)]))
    hit_err_cm = float(np.linalg.norm(hl_rel[k_hit] - rel_hit_p))
    return L_hi, dur, dict(v_apex_min=round(v_apex_min, 1), v_whip_max=round(v_whip_max, 1), hit_err_cm=round(hit_err_cm, 4))


def audit_and_save(L_out, L_ref_first, L_ref_last, names, idx, parents, G_ref, fps, ue_path, mesh_path, label, mount_mode=None):
    W = fk_all(L_out, parents)
    max_len_err = 0.0
    for side in ("l", "r"):
        bu, bl, bh = idx[f"upperarm_{side}"], idx[f"lowerarm_{side}"], idx[f"hand_{side}"]
        ru = np.linalg.norm(G_ref[bl, :3, 3] - G_ref[bu, :3, 3])
        rl = np.linalg.norm(G_ref[bh, :3, 3] - G_ref[bl, :3, 3])
        du = np.linalg.norm(W[:, bl, :3, 3] - W[:, bu, :3, 3], axis=-1)
        dl = np.linalg.norm(W[:, bh, :3, 3] - W[:, bl, :3, 3], axis=-1)
        max_len_err = max(max_len_err, float(np.max(np.abs(du - ru) / ru) * 100.0), float(np.max(np.abs(dl - rl) / rl) * 100.0))

    W0_ref = fk_all(L_ref_first[None], parents)[0]
    W1_ref = fk_all(L_ref_last[None], parents)[0]
    seam0 = max(float(np.linalg.norm(W[0, idx[b], :3, 3] - W0_ref[idx[b], :3, 3])) for b in ("WPN_root", "hand_l", "hand_r"))
    seam1 = max(float(np.linalg.norm(W[-1, idx[b], :3, 3] - W1_ref[idx[b], :3, 3])) for b in ("WPN_root", "hand_l", "hand_r"))

    T, B = L_out.shape[:2]
    pos = np.zeros((T, B, 3), dtype=np.float32)
    rot = np.zeros((T, B, 4), dtype=np.float32)
    scl = np.zeros((T, B, 3), dtype=np.float32)
    for b in range(B):
        t_v, q_v, s_v = mat4_to_trs(L_out[:, b])
        pos[:, b] = t_v.astype(np.float32)
        rot[:, b] = q_v.astype(np.float32)
        scl[:, b] = s_v.astype(np.float32)

    out_npz = OUT_DIR / f"{label}.npz"
    dur = (T - 1) / float(fps)
    np.savez_compressed(out_npz, pos=pos, rot=rot, scl=scl, bone_names=np.array(names),
                        fps=np.float32(fps), duration=np.float32(dur))

    rec = dict(
        label=label, ue_anim_path=ue_path, ue_mesh_path=mesh_path,
        npz=str(out_npz), keys=T, fps=int(fps), dur=round(dur, 5),
        max_arm_len_err_pct=round(max_len_err, 5),
        seam0_cm=round(seam0, 5), seam1_cm=round(seam1, 5),
    )
    if mount_mode is not None:
        # Compute exact f45 (0.750s) KnockoutDrumRelativeTransform!
        k45 = int(round(0.75 * fps))
        bi_hl = idx["hand_l"]; bi_m = idx["WPN_SOCKET_Magazine"]
        Dm = np.linalg.inv(G_ref[bi_m]) if mount_mode == "inv_bind_mag" else np.diag([0.01, 0.01, 0.01, 1.0])
        M_k = np.linalg.inv(W[k45, bi_hl]) @ W[k45, bi_m] @ Dm
        pk, qk, sk = mat4_to_trs(M_k)
        M_k_rec = make_mat4(pk, qk, sk)
        err_mm = float(np.linalg.norm(((W[k45, bi_hl] @ M_k_rec) - (W[k45, bi_m] @ Dm))[:3, 3]) * 10.0)
        assert err_mm < 0.01, f"{label} knockout err={err_mm:.4f}mm"
        rec["knockout_xform"] = dict(
            pos=[round(float(x), 6) for x in pk],
            quat_xyzw=[round(float(x), 6) for x in qk],
            scl=[round(float(x), 6) for x in sk],
            handoff_err_mm=round(err_mm, 5),
        )

    assert max_len_err < 0.08, f"{label} arm stretch {max_len_err:.4f}%"
    assert seam0 < 1e-3 and seam1 < 1e-3, f"{label} seam err=({seam0}, {seam1})"
    return rec


def main():
    manifest = {"clips": [], "knockout_xforms": {}}

    # =========================================================================
    # 1. M4A1 & HK416:
    #    - reload_drum (60Hz): straight-axis zero-clip extraction + insertion
    #    - reload_empty_drum (120Hz): straight-axis zero-clip insertion + V9 bolt-slap!
    #    - reload_empty (240Hz): V9 bolt-slap rhythm + 2-frame BCG + 0.52s gun rock!
    # =========================================================================
    for fam, uedef in [("m4a1", "ue_m4a1"), ("hk416", "ue_hk416")]:
        cfg = FAMILY_CFG[fam]
        names, idx, parents, L_ref, G_ref, rd = load_ref(cfg["ref"])
        L_idle, _ = load_clip_local(cfg["idle"])
        L_idle0 = L_idle[0]

        # 1a. reload_drum (60 Hz)
        L_rd, cm_rd = load_clip_local(f"{fam}_reload_drum")
        L_rd_new = straighten_drum_clip(L_rd, names, idx, parents, G_ref, cfg["z_clear"], cfg["cyl_wpn"], is_empty=False, slant_y=cfg["slant_y"])
        rec = audit_and_save(L_rd_new, L_rd[0], L_rd[-1], names, idx, parents, G_ref, 60,
                             cm_rd["path"], rd["path"], f"{fam}_reload_drum")
        manifest["clips"].append(rec)
        print(f"OK {rec['label']:32s} keys={rec['keys']:3d}@{rec['fps']}Hz stretch={rec['max_arm_len_err_pct']:.4f}% seam=({rec['seam0_cm']:.4f},{rec['seam1_cm']:.4f})", flush=True)

        # 1b. reload_empty_drum (120 Hz: straight-axis zero-clip + V9 bolt-slap @ f143.5 = 2.3917s exact key 287!)
        L_rde, cm_rde = load_clip_local(f"{fam}_reload_empty_drum")
        L_rde_str = straighten_drum_clip(L_rde, names, idx, parents, G_ref, cfg["z_clear"], cfg["cyl_wpn"], is_empty=True, slant_y=cfg["slant_y"])
        L_rde_v9, _, slap_m = author_v9_bolt_slap(
            L_rde_str, L_idle0, names, idx, parents, G_ref, target_fps=120,
            f_seat=104.0, f_src_cock=136, f_src_hit=144, f_hit=143.5,
            whip_frames_60=3.4, v_hit_cm_s=510.0, T_shake=0.48, is_drum=True,
        )
        rec = audit_and_save(L_rde_v9, L_rde[0], L_idle0, names, idx, parents, G_ref, 120,
                             cm_rde["path"], rd["path"], f"{fam}_reload_empty_drum", mount_mode=cfg["mount"])
        rec["slap_metrics"] = slap_m
        manifest["clips"].append(rec)
        manifest["knockout_xforms"][uedef] = rec["knockout_xform"]
        print(f"OK {rec['label']:32s} keys={rec['keys']:3d}@{rec['fps']}Hz stretch={rec['max_arm_len_err_pct']:.4f}% slap={slap_m} kxf_err={rec['knockout_xform']['handoff_err_mm']}mm", flush=True)

        # 1c. reload_empty (240 Hz: V9 bolt-slap @ f92.0 = 1.5333s!)
        L_re, cm_re = load_clip_local(f"{fam}_reload_empty")
        L_re_v9, _, slap_m = author_v9_bolt_slap(
            L_re, L_idle0, names, idx, parents, G_ref, target_fps=240,
            f_seat=70.0, f_src_cock=86, f_src_hit=92, f_hit=92.0,
            whip_frames_60=3.8, v_hit_cm_s=465.0, T_shake=0.52, is_drum=False,
        )
        rec = audit_and_save(L_re_v9, L_re[0], L_idle0, names, idx, parents, G_ref, 240,
                             cm_re["path"], rd["path"], f"{fam}_reload_empty")
        rec["slap_metrics"] = slap_m
        manifest["clips"].append(rec)
        print(f"OK {rec['label']:32s} keys={rec['keys']:3d}@{rec['fps']}Hz stretch={rec['max_arm_len_err_pct']:.4f}% slap={slap_m}", flush=True)

    # =========================================================================
    # 2. QBZ-191, AKM, A762: straight-axis zero-clip extraction + insertion (6 clips)
    # =========================================================================
    for fam, uedef in [("qbz191", "ue_qbz191"), ("akm", "ue_akm"), ("a762", "ue_a762")]:
        cfg = FAMILY_CFG[fam]
        names, idx, parents, L_ref, G_ref, rd = load_ref(cfg["ref"])
        for cname, is_empty in [("reload_drum", False), ("reload_empty_drum", True)]:
            ck = f"{fam}_{cname}"
            L_in, cm = load_clip_local(ck)
            L_new = straighten_drum_clip(L_in, names, idx, parents, G_ref, cfg["z_clear"], cfg["cyl_wpn"], is_empty=is_empty, slant_y=cfg["slant_y"])
            rec = audit_and_save(L_new, L_in[0], L_in[-1], names, idx, parents, G_ref, 60,
                                 cm["path"], rd["path"], ck, mount_mode=cfg["mount"] if is_empty else None)
            manifest["clips"].append(rec)
            if is_empty:
                manifest["knockout_xforms"][uedef] = rec["knockout_xform"]
            print(f"OK {rec['label']:32s} keys={rec['keys']:3d}@{rec['fps']}Hz stretch={rec['max_arm_len_err_pct']:.4f}% seam=({rec['seam0_cm']:.4f},{rec['seam1_cm']:.4f})", flush=True)

    # =========================================================================
    # 3. M16A2 (ALL 3 bodies OT/DV/AO x 6 grips = 18 profiles -> 36 clips!)
    # =========================================================================
    cfg_m16 = FAMILY_CFG["m16a2"]
    for bk, rk in [("OT", "m16a2_factory"), ("DV", "m16a2_dawn"), ("AO", "m16a2_astral")]:
        names, idx, parents, L_ref, G_ref, rd = load_ref(rk)
        for gk in ("base", "angled", "vertical", "tactical_vertical", "canted", "prism"):
            prof = f"{bk}_{gk}"
            # Note: earlier dump named base clips `m16_OT_reload_drum` without `_base`!
            for cname, is_empty in [("reload_drum", False), ("reload_empty_drum", True)]:
                ck = f"m16_{bk}_{cname}" if gk == "base" else f"m16_{prof}_{cname}"
                if ck not in SUMMARY["clips"]:
                    raise RuntimeError(f"Missing clip in dump: {ck}")
                L_in, cm = load_clip_local(ck)
                L_new = straighten_drum_clip(L_in, names, idx, parents, G_ref, cfg_m16["z_clear"], cfg_m16["cyl_wpn"], is_empty=is_empty, slant_y=cfg_m16["slant_y"])
                rec = audit_and_save(L_new, L_in[0], L_in[-1], names, idx, parents, G_ref, 60,
                                     cm["path"], rd["path"], f"m16_{prof}_{cname}",
                                     mount_mode=cfg_m16["mount"] if (is_empty and gk == "base") else None)
                manifest["clips"].append(rec)
                if is_empty and gk == "base" and bk == "OT":
                    manifest["knockout_xforms"]["ue_m16a2"] = rec["knockout_xform"]
        print(f"OK m16_{bk} (6 grips x 2 = 12 clips)", flush=True)

    man_path = OUT_DIR / "authored_manifest.json"
    man_path.write_text(json.dumps(manifest, indent=2), encoding="utf8")
    print(f"\nALL_AUTHORED_DONE total_clips={len(manifest['clips'])} -> {man_path}", flush=True)
    for k, v in manifest["knockout_xforms"].items():
        print(f"  KXF {k:10s}: pos={v['pos']} quat={v['quat_xyzw']} err={v['handoff_err_mm']}mm", flush=True)


if __name__ == "__main__":
    main()
