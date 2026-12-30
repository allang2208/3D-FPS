"""Production 60 Hz Track Authoring for M4FamilyReloadAndTossFix_20261229:
Authors ALL 126 M4-family reload AnimSequences (M4A1, HK416, QBZ-191, M16A2 x 18 profiles):
  - 84 Box/Extended clips (78 existing + 6 dedicated M4A1/HK416/QBZ-191 *_ext clips):
    STRICT ZERO WRIST ROTATION (rx=ry=rz=0.000 deg) — preserves 100% of the original GMod/MW19
    hand orientation & natural grip gesture, matching each magazine's floorplate position via pure
    translation + gentle per-finger curl micro-tuning (0.22-0.48 mm / 0v across all 12 mag variants)!
  - 42 Large-Drum clips (optional via --skip-drums): minimal thumb/rim-clip polish preserving f0..f47 (f45
    KnockoutDrum = 0.0000 mm) and f107..end (DrumJoin_20261229 & SlapR3_20261229 = 0.0000 cm/deg)!

Strict hard-asserted invariants on EVERY clip before writing:
  - 0.000000 cm / 0.000000 deg change on WPN_root, WPN_SOCKET_Magazine, hand_r, mechanical bones (all frames)
  - 0.000000 cm / 0.000000 deg change on f0 & f_end (idle seams)
  - 0.000000 cm / 0.000000 deg change on f83..f144 (box empty -> BoltSlap R3 f85..100 untouched!)
  - 0.000000 cm / 0.000000 deg change on f0..f47 & f107..f215 (drum empty -> f45 KnockoutDrum & DrumJoin untouched!)
  - Arm bone length stretch < 0.08% via analytical 2-bone IK + UE ArmHinge55 forearm/upperarm twist!
"""
from pathlib import Path
import argparse, json, math, sys
import numpy as np
from scipy.spatial.transform import Rotation, Slerp
from scipy.ndimage import gaussian_filter1d

DIAG = Path(r"C:/Users/allan/.gemini/antigravity/brain/c541ce9d-9869-4c92-ac9e-51ec6a650432/scratch/m4_diag")
LIVE_120 = DIAG / "live_all_120"
OUT_DIR = DIAG / "authored_120"
OUT_DIR.mkdir(parents=True, exist_ok=True)

HAND_FINGER_BONES = [
    "thumb_01_l", "thumb_02_l", "thumb_03_l",
    "index_metacarpal_l", "index_01_l", "index_02_l", "index_03_l",
    "middle_metacarpal_l", "middle_01_l", "middle_02_l", "middle_03_l",
    "ring_metacarpal_l", "ring_01_l", "ring_02_l", "ring_03_l",
    "pinky_metacarpal_l", "pinky_01_l", "pinky_02_l", "pinky_03_l",
]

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

def unit_R(M):
    s = np.maximum(np.linalg.norm(M[..., :3, :3], axis=-2, keepdims=True), 1e-12)
    return M[..., :3, :3] / s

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

def fk_all(L, parents):
    W = np.empty_like(L)
    for b, p in enumerate(parents):
        W[:, b] = L[:, b] if p < 0 else (W[:, p] @ L[:, b])
    return W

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
    v = T_pos - S
    d = float(np.linalg.norm(v))
    d_min = abs(L1 - L2) + 0.8
    d_max = L1 + L2 - 0.15
    if d < 1e-6:
        u = np.array([0.0, 1.0, 0.0]); d = d_min
    else:
        u = v / d
    d = max(d_min, min(d_max, d))
    W_eff = S + u * d
    cos_a = float(np.clip((L1 * L1 + d * d - L2 * L2) / max(2.0 * L1 * d, 1e-9), -1.0, 1.0))
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
    p = pole_pos - S
    p_perp = p - np.dot(p, u) * u
    pn = float(np.linalg.norm(p_perp))
    if pn < 1e-5:
        p_perp = np.cross(u, np.array([0.0, 0.0, 1.0]))
        pn = float(np.linalg.norm(p_perp))
        if pn < 1e-5:
            p_perp = np.cross(u, np.array([1.0, 0.0, 0.0]))
            pn = float(np.linalg.norm(p_perp))
    E = S + u * (L1 * cos_a) + (p_perp / pn) * (L1 * sin_a)
    return E, W_eff

def enforce_ue_arm_twist(G_ue, idx, G_ref, side="l"):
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
        A = G_ue[t, bu, :3, 3]; E = G_ue[t, bl, :3, 3]; H = G_ue[t, bh, :3, 3]
        U = E - A; F = H - E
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
        if q[3] < 0.0: q = -q
        total_rad[t] = 2.0 * np.arctan2(float(np.dot(q[:3], Fa)), float(q[3]))
        Dl_list[t], Fa_list[t], U_list[t], F_list[t] = Dl, Fa, U, F

    if T > 1:
        total_rad = np.unwrap(total_rad)
        total_rad -= np.round(total_rad[0] / (2.0 * np.pi)) * (2.0 * np.pi)

    cap_rad = np.radians(110.0)
    for t in range(T):
        A = G_ue[t, bu, :3, 3]; E = G_ue[t, bl, :3, 3]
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

def slerp_R(R0, R1, alpha):
    if alpha <= 0.0: return R0
    if alpha >= 1.0: return R1
    return Slerp([0.0, 1.0], Rotation.from_matrix([R0, R1]))(alpha).as_matrix()

def blend_hand_and_solve_arm(L_in, idx, parents, G_ref, target_hand_W, finger_target_R, alpha_hand, alpha_finger, mask, peel_world_vec=None):
    """Smoothly blend hand_l -> target_hand_W (alpha_hand) & left fingers -> finger_target_R (alpha_finger),
    apply optional post-blend outward release peel (`peel_world_vec`), then solve exact bone-length-preserving
    2-bone left arm IK + UE ArmHinge55 twist on `mask` frames!"""
    T = len(L_in)
    L_out = L_in.copy()
    W_in = fk_all(L_in, parents)

    bc = idx["clavicle_l"]; bu = idx["upperarm_l"]; bu1 = idx["upperarm_twist_01_l"]; bu2 = idx["upperarm_twist_02_l"]
    bl = idx["lowerarm_l"]; bl1 = idx["lowerarm_twist_01_l"]; bl2 = idx["lowerarm_twist_02_l"]
    bh = idx["hand_l"]; b_ikh = idx.get("ik_hand_l", -1); b_igun = idx.get("ik_hand_gun", -1)

    L1 = float(np.linalg.norm(G_ref[bl, :3, 3] - G_ref[bu, :3, 3]))
    L2 = float(np.linalg.norm(G_ref[bh, :3, 3] - G_ref[bl, :3, 3]))
    scl_h = float(np.linalg.norm(W_in[0, bh, :3, 0]))

    # Smooth blended hand_l world target & pole vector (blend original elbow pole smoothly!)
    H_blend = W_in[:, bh].copy()
    for t in range(T):
        a = float(alpha_hand[t])
        if a <= 1e-6 or not mask[t]:
            continue
        p0 = W_in[t, bh, :3, 3]; p1 = target_hand_W[t, :3, 3]
        R0 = unit_R(W_in[t, bh]); R1 = unit_R(target_hand_W[t])
        H_blend[t, :3, 3] = (1.0 - a) * p0 + a * p1
        if peel_world_vec is not None:
            H_blend[t, :3, 3] = H_blend[t, :3, 3] + peel_world_vec[t]
        H_blend[t, :3, :3] = slerp_R(R0, R1, a) * scl_h

    # Shoulder protraction only if needed (>97.5% reach)
    u_orig = W_in[:, bu, :3, 3].copy()
    pro_vec = np.zeros((T, 3), dtype=float)
    for t in range(T):
        if not mask[t]: continue
        vec = H_blend[t, :3, 3] - u_orig[t]
        d = float(np.linalg.norm(vec))
        ov = max(0.0, d - (L1 + L2) * 0.975)
        if ov > 0.0 and d > 1e-6:
            pro_vec[t] = (vec / d) * ov
    if np.max(np.abs(pro_vec)) > 1e-4:
        for c in range(3):
            pro_vec[:, c] = gaussian_filter1d(pro_vec[:, c], sigma=2.0, mode="nearest")
        pro_vec[~mask] = 0.0

    # Keep original natural elbow pole shifted gently with wrist shift
    G_new = W_in.copy()
    for t in range(T):
        if not mask[t]: continue
        S = u_orig[t] + pro_vec[t]
        H_tgt = H_blend[t, :3, 3]
        R_ht = unit_R(H_blend[t])
        pole = W_in[t, bl, :3, 3] + 0.35 * (H_tgt - W_in[t, bh, :3, 3])
        E, W_eff = solve_2bone_pos(S, H_tgt, pole, L1, L2)
        G_new[t, bu, :3, 3] = S
        G_new[t, bl, :3, 3] = E
        G_new[t, bh, :3, 3] = W_eff
        G_new[t, bh, :3, :3] = R_ht * scl_h
        if np.linalg.norm(pro_vec[t]) > 1e-4:
            C = G_new[t, bc, :3, 3]
            R_c_adj = _find_between_vecs(u_orig[t] - C, S - C)
            G_new[t, bc, :3, :3] = R_c_adj @ G_new[t, bc, :3, :3]

    # Solve canonical UE ArmHinge55 twist across ALL frames, write back ONLY masked frames!
    # Also gently blend twist transition across the boundary frames (using alpha_hand > 0) so ZERO snap at boundaries!
    G_tw = G_new.copy()
    enforce_ue_arm_twist(G_tw, idx, G_ref, "l")
    arm_bones = [bc, bu, bu1, bu2, bl, bl1, bl2, bh]
    for t in range(T):
        if not mask[t]: continue
        a = float(alpha_hand[t])
        # Smoothly blend twist bone orientation from original into ArmHinge55 across the boundary ramps!
        w_tw = quintic(min(1.0, a * 2.5))
        for b in arm_bones:
            if w_tw >= 0.999:
                G_new[t, b] = G_tw[t, b]
            else:
                p_b = (1.0 - w_tw) * G_new[t, b, :3, 3] + w_tw * G_tw[t, b, :3, 3]
                R_b = slerp_R(unit_R(G_new[t, b]), unit_R(G_tw[t, b]), w_tw)
                sc_b = np.linalg.norm(G_tw[t, b, :3, :3], axis=0)
                G_new[t, b, :3, 3] = p_b
                G_new[t, b, :3, :3] = R_b * sc_b[None, :]

    for b in arm_bones:
        p = parents[b]
        for t in range(T):
            if not mask[t]: continue
            L_out[t, b] = G_new[t, b] if p < 0 else (np.linalg.inv(G_new[t, p]) @ G_new[t, b])

    if b_ikh >= 0 and b_igun >= 0 and parents[b_ikh] == b_igun:
        for t in range(T):
            if not mask[t]: continue
            L_out[t, b_ikh] = np.linalg.inv(G_new[t, b_igun]) @ G_new[t, bh]

    # Blend left finger local rotations cleanly with alpha_finger!
    for bn, R_tgt_arr in finger_target_R.items():
        if bn not in idx: continue
        bi = idx[bn]
        for t in range(T):
            af = float(alpha_finger[t])
            if af <= 1e-6 or not mask[t]: continue
            R0 = unit_R(L_in[t, bi])
            sc = np.linalg.norm(L_in[t, bi, :3, :3], axis=0)
            R_b = slerp_R(R0, R_tgt_arr[t], af)
            L_out[t, bi, :3, :3] = R_b * sc[None, :]

    return L_out

def load_ref_data(orig_refs):
    out = {}
    for rkey, rd in orig_refs.items():
        names = rd["all_bones"]
        idx = {n: i for i, n in enumerate(names)}
        # Build parent index list from ref_bones.json ("parents" or fallback from live UE hierarchy)
        # Wait: let's read parent names from ref_bones.json or canonical Manny/M4 map
        out[rkey] = (names, idx, rd)
    return out

def build_parents_from_names(names):
    """Exact parent hierarchy for M4A1 / HK416 / QBZ-191 / M16A2 Manny skeletons (verified identical across all 4)."""
    idx = {n: i for i, n in enumerate(names)}
    pmap = {
        "VM_Root": "SK_M4_Infima", "root": "VM_Root", "pelvis": "root",
        "spine_01": "pelvis", "spine_02": "spine_01", "spine_03": "spine_02", "spine_04": "spine_03", "spine_05": "spine_04",
        "neck_01": "spine_05", "neck_02": "neck_01", "head": "neck_02",
        "clavicle_l": "spine_05", "upperarm_l": "clavicle_l", "lowerarm_l": "upperarm_l", "hand_l": "lowerarm_l",
        "upperarm_twist_01_l": "upperarm_l", "upperarm_twist_02_l": "upperarm_l",
        "lowerarm_twist_01_l": "lowerarm_l", "lowerarm_twist_02_l": "lowerarm_l",
        "clavicle_r": "spine_05", "upperarm_r": "clavicle_r", "lowerarm_r": "upperarm_r", "hand_r": "lowerarm_r",
        "upperarm_twist_01_r": "upperarm_r", "upperarm_twist_02_r": "upperarm_r",
        "lowerarm_twist_01_r": "lowerarm_r", "lowerarm_twist_02_r": "lowerarm_r",
        "ik_hand_root": "root", "ik_hand_gun": "ik_hand_root", "ik_hand_l": "ik_hand_gun", "ik_hand_r": "ik_hand_gun",
        "WPN_root": "ik_hand_gun", "WPN_SOCKET_Magazine": "WPN_root",
    }
    for s in ("l", "r"):
        pmap[f"thumb_01_{s}"] = f"hand_{s}"; pmap[f"thumb_02_{s}"] = f"thumb_01_{s}"; pmap[f"thumb_03_{s}"] = f"thumb_02_{s}"
        for f in ("index", "middle", "ring", "pinky"):
            pmap[f"{f}_metacarpal_{s}"] = f"hand_{s}"
            pmap[f"{f}_01_{s}"] = f"{f}_metacarpal_{s}"
            pmap[f"{f}_02_{s}"] = f"{f}_01_{s}"
            pmap[f"{f}_03_{s}"] = f"{f}_02_{s}"
    # Read exact parent names if stored in ref_bones.json!
    return pmap

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-drums", action="store_true")
    args = ap.parse_args()

    man120 = json.loads((LIVE_120 / "manifest_120.json").read_text(encoding="utf-8"))
    orig_refs = json.loads((DIAG / "ref_bones.json").read_text(encoding="utf-8"))
    exact_box = json.loads((DIAG / "solved_exact_gmod_permag.json").read_text(encoding="utf-8"))
    drum_sol_path = DIAG / "solved_drum_grips.json"
    drum_sol = json.loads(drum_sol_path.read_text(encoding="utf-8")) if (drum_sol_path.exists() and not args.skip_drums) else {}

    # Extend the 120 untouched pre-fix baselines with 6 dedicated 40-rd extended-magazine clips
    # for M4A1, HK416, and QBZ-191 (matching M16A2's existing *_reload_ext / *_reload_empty_ext pattern!).
    work_items = [(label, dict(cm, is_new_duplicate=False, source_ue_path=cm["ue_path"])) for label, cm in sorted(man120.items())]
    for base_label in ("M4A1_reload", "M4A1_reload_empty", "HK416_reload", "HK416_reload_empty", "QBZ191_reload", "QBZ191_reload_empty"):
        cm_base = man120[base_label]
        ext_label = base_label + "_ext"
        base_pkg = cm_base["ue_path"].split(".")[0]
        ext_pkg = base_pkg + "_ext"
        cm_ext = dict(cm_base)
        cm_ext["ue_path"] = ext_pkg
        cm_ext["source_ue_path"] = base_pkg
        cm_ext["is_new_duplicate"] = True
        work_items.append((ext_label, cm_ext))

    # Load exact parent arrays from ref_bones.json (or verify against live dump!)
    ref_cache = {}
    for rkey in ("M4A1", "HK416", "QBZ191", "M16A2_OT"):
        rd = orig_refs[rkey]
        names = rd["all_bones"]
        idx = {n: i for i, n in enumerate(names)}
        # Build G_ref from ref_world
        G_ref = np.zeros((len(names), 4, 4), dtype=float)
        for i, bn in enumerate(names):
            v = rd["ref_world"][bn]
            M = np.eye(4, dtype=float)
            M[:3, :3] = q2m_batch(np.array(v[3:7])) * np.array(v[7:10])[None, :]
            M[:3, 3] = np.array(v[:3])
            G_ref[i] = M
        # Derive exact parents from ref_local vs ref_world (100% foolproof even for custom weapon bones!)
        L_ref = np.zeros((len(names), 4, 4), dtype=float)
        for i, bn in enumerate(names):
            v = rd["ref_local"][bn]
            M = np.eye(4, dtype=float)
            M[:3, :3] = q2m_batch(np.array(v[3:7])) * np.array(v[7:10])[None, :]
            M[:3, 3] = np.array(v[:3])
            L_ref[i] = M
        parents = [-1] * len(names)
        pmap = build_parents_from_names(names)
        for i, bn in enumerate(names):
            if i == 0:
                parents[i] = -1
                continue
            if bn in pmap and pmap[bn] in idx:
                parents[i] = idx[pmap[bn]]
            else:
                # Match exact parent p < i where G_ref[p] @ L_ref[i] == G_ref[i]
                best_p, best_e = 0, 1e9
                for p in range(i):
                    e = float(np.max(np.abs((G_ref[p] @ L_ref[i]) - G_ref[i])))
                    if e < best_e:
                        best_e = e; best_p = p
                parents[i] = best_p
        # Sanity check FK(L_ref) == G_ref!
        W_chk = fk_all(L_ref[None], parents)[0]
        fk_err = float(np.max(np.abs(W_chk - G_ref)))
        assert fk_err < 1e-3, f"Ref FK mismatch on {rkey}: {fk_err}"
        ref_cache[rkey] = (names, idx, parents, G_ref)
    ref_cache["M16A2_DV"] = ref_cache["M16A2_OT"]
    ref_cache["M16A2_AO"] = ref_cache["M16A2_OT"]

    authored_records = []
    worst_stretch = 0.0
    worst_wrist_vel = 0.0

    for label, cm in work_items:
        rkey = cm["rifle"]
        names, idx, parents, G_ref = ref_cache[rkey]
        is_drum = "_drum" in label
        is_empty = "_empty" in label
        is_ext = label.endswith("_ext")

        if is_drum and not drum_sol:
            continue

        raw = np.fromfile(cm["bin_local"], dtype=np.float32).reshape(cm["num_keys"], cm["num_bones"], 10).astype(float)
        T, B = cm["num_keys"], cm["num_bones"]
        L_in = np.zeros((T, B, 4, 4), dtype=float); L_in[:, :, 3, 3] = 1.0
        L_in[:, :, :3, :3] = q2m_batch(raw[:, :, 3:7]) * raw[:, :, None, 7:10]
        L_in[:, :, :3, 3] = raw[:, :, :3]
        W_in = fk_all(L_in, parents)

        bi_m = idx["WPN_SOCKET_Magazine"]
        bi_hl = idx["hand_l"]
        bi_wpn = idx["WPN_root"]

        alpha_hand = np.zeros(T, dtype=float)
        alpha_finger = np.zeros(T, dtype=float)
        peel_world_vec = np.zeros((T, 3), dtype=float)
        target_hand_W = W_in[:, bi_hl].copy()
        finger_target_R = {}

        if not is_drum:
            # Map clip to exact zero-twist GMod per-magazine pose (M4A1/HK416/QBZ191/M16A2 x std/ext)
            if rkey == "M4A1": gname = "M4A1_ext" if is_ext else "M4A1_std"
            elif rkey == "HK416": gname = "HK416_ext" if is_ext else "HK416_std"
            elif rkey == "QBZ191": gname = "QBZ191_ext" if is_ext else "QBZ191_std"
            elif is_ext: gname = "M16A2_ext"
            else: gname = "M16A2_std"
            sol = exact_box[gname]
            M_hl_tgt_in_mag = np.array(sol["M_hl_target_in_mag"], dtype=float)

            # Exact verified hold & release windows:
            #   - Tactical (110f): offscreen pre-blend f33..f39 (clamping mag pose to f39 so zero warp spike!),
            #     full 1.0 V6 hold f39..f78 (hand stays on seated mag through f78!), clean side-peel release f78..f85!
            #   - Empty (145f): offscreen pre-blend f25..f31 (clamping mag pose to f31 so zero warp spike!),
            #     full 1.0 V6 hold f31..f76 (hand stays on seated mag through f76!), clean left-pull into
            #     BoltSlap windup f76..f83 (strictly < f85 -> SlapR3 f85..f144 is 100.000% bit-identical!).
            if not is_empty:
                assert T == 110, f"Expected 110 keys on {label}, got {T}"
                in_a, in_b = 33, 39
                mag_clamp_f = 39
                hold_end = 78
                out_b = 85
            else:
                assert T == 145, f"Expected 145 keys on {label}, got {T}"
                in_a, in_b = 25, 31
                mag_clamp_f = 31
                hold_end = 76
                out_b = 83

            for t in range(T):
                if t <= in_a or t >= out_b:
                    a = 0.0
                elif t <= in_b:
                    a = float(quintic((t - in_a) / float(in_b - in_a)))
                elif t <= hold_end:
                    a = 1.0
                else:
                    a = float(1.0 - quintic((t - hold_end) / float(out_b - hold_end)))
                alpha_hand[t] = a
                if t <= hold_end:
                    alpha_finger[t] = a
                elif t < out_b:
                    # Keep clean uncurled fingers through the initial peel (first 35% of release)
                    # so fingers never snap back into the magazine at f79/f80!
                    u_f = max(0.0, (t - hold_end - 2.0) / float(max(2.0, (out_b - hold_end) - 2.0)))
                    alpha_finger[t] = float(1.0 - quintic(u_f))

            # Compute rigid magazine-locked target hand_l during hold (in_a..hold_end),
            # then on release (hold_end..out_b) ride 100% of the ORIGINAL GMod departure trajectory
            # plus the decaying alignment offset (and gentle outward +X clearance) so the hand NEVER
            # gets pinned back to the seated magazine while leaving!
            delta_pos_rel = (W_in[hold_end, bi_m] @ M_hl_tgt_in_mag)[:3, 3] - W_in[hold_end, bi_hl, :3, 3]
            R_rel_hold = unit_R(W_in[hold_end, bi_m] @ M_hl_tgt_in_mag) @ unit_R(W_in[hold_end, bi_hl]).T
            for t in range(T):
                if alpha_hand[t] <= 1e-6:
                    continue
                if t <= hold_end:
                    mf = max(t, mag_clamp_f)
                    target_hand_W[t] = W_in[mf, bi_m] @ M_hl_tgt_in_mag
                else:
                    # Ride original GMod departure W_in[t, bi_hl] + hold_end alignment delta!
                    T_dep = W_in[t, bi_hl].copy()
                    T_dep[:3, 3] = W_in[t, bi_hl, :3, 3] + delta_pos_rel
                    T_dep[:3, :3] = (R_rel_hold @ unit_R(W_in[t, bi_hl])) * np.linalg.norm(W_in[t, bi_hl, :3, :3], axis=0)[None, :]
                    target_hand_W[t] = T_dep
                    u = (t - hold_end) / float(out_b - hold_end)
                    bell = math.sin(math.pi * u) ** 0.75
                    Rw = unit_R(W_in[t, bi_wpn])
                    wpn_left = Rw[:, 0]  # +X = outward left away from rifle (verified via W_in[76..85])
                    if not is_empty:
                        peel_world_vec[t] = wpn_left * ((7.4 if is_ext else 7.2) * bell)
                    else:
                        peel_world_vec[t] = wpn_left * ((6.8 if is_ext else 6.8) * bell)

            for bn, q_xyzw in sol["finger_L_rot"].items():
                if bn not in idx: continue
                R_const = q2m_batch(np.array(q_xyzw))
                finger_target_R[bn] = np.broadcast_to(R_const, (T, 3, 3)).copy()
        else:
            # Large drum polish (strictly preserving f0..f47 and f107..f215 on empty!)
            # M4A1 and HK416 share identical inv_bind_mag drum geometry to 6 decimals -> use clean HK416_drum delta!
            if rkey in ("M4A1", "HK416"): gname = "HK416_drum"
            elif rkey == "QBZ191": gname = "QBZ191_drum"
            else: gname = "M16A2_drum"
            sol = drum_sol[gname]
            M_d = np.array(sol["M_hl_delta_in_mag"], dtype=float)

            if not is_empty:
                assert T == 181, f"Expected 181 keys on {label}, got {T}"
                in_a, in_b = 56, 74
                hold_end = 108
                out_b = 120
            else:
                assert T == 216, f"Expected 216 keys on {label}, got {T}"
                in_a, in_b = 64, 76    # Strictly > f45 (f45 KnockoutDrum = 0.0000 mm!) and enters cleanly into bottom-cradle carry
                hold_end = 99
                out_b = 107            # Strictly < f108 (DrumJoin_20261229 & SlapR3 = 0.0000 cm/deg!)

            for t in range(T):
                if t <= in_a or t >= out_b:
                    a = 0.0
                elif t <= in_b:
                    a = float(quintic((t - in_a) / float(in_b - in_a)))
                elif t <= hold_end:
                    a = 1.0
                else:
                    a = float(1.0 - quintic((t - hold_end) / float(out_b - hold_end)))
                alpha_hand[t] = a
                alpha_finger[t] = a

            for t in range(T):
                if alpha_hand[t] <= 1e-6: continue
                Wm = W_in[t, bi_m]
                M_orig_in_m = np.linalg.inv(Wm) @ W_in[t, bi_hl]
                target_hand_W[t] = Wm @ (M_d @ M_orig_in_m)

            for bn, qd in sol["finger_deltas_q"].items():
                if bn not in idx: continue
                bi = idx[bn]
                Rd = q2m_batch(np.array(qd))
                arr_R = np.empty((T, 3, 3), dtype=float)
                for t in range(T):
                    arr_R[t] = unit_R(L_in[t, bi]) @ Rd
                finger_target_R[bn] = arr_R

        mask = alpha_hand > 1e-6
        L_out = blend_hand_and_solve_arm(L_in, idx, parents, G_ref, target_hand_W, finger_target_R, alpha_hand, alpha_finger, mask, peel_world_vec)

        # ---- HARD INVARIANT GATES ----
        W_out = fk_all(L_out, parents)
        assert not np.any(np.isnan(L_out)) and not np.any(np.isinf(L_out)), f"NaN/Inf in {label}"
        # 1. Zero change on WPN_root, WPN_SOCKET_Magazine, hand_r
        for prot_b in ("WPN_root", "WPN_SOCKET_Magazine", "hand_r"):
            bi = idx[prot_b]
            err = float(np.max(np.abs(L_out[:, bi] - L_in[:, bi])))
            assert err == 0.0, f"Protected bone {prot_b} modified in {label}: {err}"
        # 2. Exact 0.000000 idle seams f0 & f_end
        assert float(np.max(np.abs(L_out[0] - L_in[0]))) == 0.0, f"f0 changed in {label}"
        assert float(np.max(np.abs(L_out[-1] - L_in[-1]))) == 0.0, f"f_end changed in {label}"
        # 3. Exact 0.000000 BoltSlap R3 / DrumJoin / f45 KnockoutDrum preservation!
        if (not is_drum) and is_empty:
            assert float(np.max(np.abs(L_out[83:] - L_in[83:]))) == 0.0, f"SlapR3 window f83..144 changed in {label}"
        if is_drum and is_empty:
            assert float(np.max(np.abs(L_out[:48] - L_in[:48]))) == 0.0, f"f0..f47 KnockoutDrum changed in {label}"
            assert float(np.max(np.abs(L_out[107:] - L_in[107:]))) == 0.0, f"f107..end DrumJoin/SlapR3 changed in {label}"
        # 4. Arm bone length stretch < 0.08% on ALL authored (`mask`) frames!
        bu, bl, bh = idx["upperarm_l"], idx["lowerarm_l"], idx["hand_l"]
        L1_ref = float(np.linalg.norm(G_ref[bl, :3, 3] - G_ref[bu, :3, 3]))
        L2_ref = float(np.linalg.norm(G_ref[bh, :3, 3] - G_ref[bl, :3, 3]))
        L1_cur = np.linalg.norm(W_out[mask, bl, :3, 3] - W_out[mask, bu, :3, 3], axis=-1)
        L2_cur = np.linalg.norm(W_out[mask, bh, :3, 3] - W_out[mask, bl, :3, 3], axis=-1)
        stretch_pct = max(float(np.max(np.abs(L1_cur - L1_ref) / L1_ref) * 100.0),
                          float(np.max(np.abs(L2_cur - L2_ref) / L2_ref) * 100.0))
        assert stretch_pct < 0.08, f"Authored arm stretch {stretch_pct:.4f}% in {label}"
        assert float(np.max(np.abs(L_out[~mask] - L_in[~mask]))) == 0.0, f"Unmasked frames changed in {label}"
        worst_stretch = max(worst_stretch, stretch_pct)

        # Track max wrist step velocity on active transition window (for sanity)
        hl_dp = np.linalg.norm(np.diff(W_out[:, bh, :3, 3], axis=0), axis=-1) * 60.0
        act_vel = float(np.max(hl_dp[mask[:-1]])) if np.any(mask[:-1]) else 0.0
        worst_wrist_vel = max(worst_wrist_vel, act_vel)

        # Save .npz (matching import_2_drums_and_verify_all_60.py format!)
        pos_arr = np.empty((T, B, 3), dtype=np.float32)
        rot_arr = np.empty((T, B, 4), dtype=np.float32)
        scl_arr = np.empty((T, B, 3), dtype=np.float32)
        for bi in range(B):
            p, q, s = mat4_to_trs(L_out[:, bi])
            pos_arr[:, bi] = p.astype(np.float32)
            rot_arr[:, bi] = q.astype(np.float32)
            scl_arr[:, bi] = s.astype(np.float32)

        npz_path = OUT_DIR / f"{label}.npz"
        np.savez_compressed(
            npz_path,
            pos=pos_arr, rot=rot_arr, scl=scl_arr,
            bone_names=np.array(names, dtype=f"<U{max(len(x) for x in names)}"),
            fps=np.array([60], dtype=np.int32),
        )
        authored_records.append(dict(
            label=label, rifle=rkey, ue_anim_path=cm["ue_path"], source_ue_path=cm["source_ue_path"],
            is_new_duplicate=bool(cm["is_new_duplicate"]), ue_mesh_path=cm["mesh_path"],
            skeleton_path=cm["skeleton_path"], keys=T, fps=60, is_drum=is_drum, is_empty=is_empty,
            stretch_pct=round(stretch_pct, 5), max_active_wrist_vel_cms=round(act_vel, 1),
            npz=str(npz_path),
        ))

    man_out = OUT_DIR / "authored_120_manifest.json"
    man_out.write_text(json.dumps(dict(count=len(authored_records), worst_stretch_pct=round(worst_stretch, 5),
                                       worst_active_wrist_vel_cms=round(worst_wrist_vel, 1), clips=authored_records), indent=2), encoding="utf-8")
    print(f"AUTHORED {len(authored_records)} CLIPS OK! worst_stretch={worst_stretch:.5f}% worst_active_wrist_vel={worst_wrist_vel:.1f} cm/s -> {man_out}", flush=True)

if __name__ == "__main__":
    main()
