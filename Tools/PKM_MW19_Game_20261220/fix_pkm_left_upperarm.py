"""Surgical 2-Bone IK + 1-DOF Elbow Hinge + UE Arm Twist fixer for PKM MW19 R2 left upperarm
camera intrusion across all affected clips.

Strictly preserves (0.0000 mm / 0.0000 deg drift):
  - hand_l global transform & all 19 left finger bones
  - entire right arm, right hand, right fingers
  - spine / torso, WPN_root, PKM_CarryHandle, PKM_Charge, PKM_Cover, PKM_Box, New_PKM_Box,
    and all PKM_Belt_* / New_PKM_Belt_* bones
  - exact idle[0] boundary seams on clips starting/ending in idle[0]

Modifies ONLY the 8 left-arm local tracks:
  clavicle_l, upperarm_l, upperarm_twist_01_l, upperarm_twist_02_l,
  lowerarm_l, lowerarm_twist_01_l, lowerarm_twist_02_l, hand_l (local re-parent only).
"""
from pathlib import Path
import json, math
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.ndimage import gaussian_filter1d

TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
WORK_DIR = PRJ / "Work" / TOOL_DIR.name
LIVE_DIR = WORK_DIR / "LiveDump"
OUT_DIR = WORK_DIR / "FixedLeftArm"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Real PIE camera frustum: BaseVerticalFieldOfView = 75.0 deg -> 16:9 HFOV = 107.51 deg
TAN_Z = math.tan(math.radians(75.0 * 0.5))     # 0.767327
TAN_X = TAN_Z * (16.0 / 9.0)                    # 1.364137

# Clips to fix + ramp length for exact idle[0] seams (auto-checked against H_idle!)
CLIP_SPECS = {
    "A_PKM_MW19_draw_first":    dict(pin_start=False, pin_end=True,  ramp=14),
    "A_PKM_MW19_draw":          dict(pin_start=False, pin_end=True,  ramp=14),
    "A_PKM_MW19_holster":       dict(pin_start=True,  pin_end=False, ramp=10),
    "A_PKM_MW19_inspect":       dict(pin_start=True,  pin_end=True,  ramp=14),
    "A_PKM_MW19_reload":        dict(pin_start=True,  pin_end=True,  ramp=14),
    "A_PKM_MW19_reload_empty":  dict(pin_start=True,  pin_end=True,  ramp=14),
    "A_PKM_MW19_melee_hit_01":  dict(pin_start=True,  pin_end=True,  ramp=10),
    "A_PKM_MW19_melee_miss_01": dict(pin_start=True,  pin_end=True,  ramp=10),
}

MOD_BONES = [
    "clavicle_l", "upperarm_l", "upperarm_twist_01_l", "upperarm_twist_02_l",
    "lowerarm_l", "lowerarm_twist_01_l", "lowerarm_twist_02_l", "hand_l",
]


def _unit(v):
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-12)


def _make_from_xz(x_vec, z_hint):
    x = x_vec / max(float(np.linalg.norm(x_vec)), 1e-12)
    z = z_hint - float(np.dot(z_hint, x)) * x
    nz = float(np.linalg.norm(z))
    if nz < 1e-8:
        alt = np.array([0.0, 0.0, 1.0]) if abs(x[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        z = alt - float(np.dot(alt, x)) * x
        nz = float(np.linalg.norm(z))
    z = z / max(nz, 1e-12)
    y = np.cross(z, x)
    y = y / max(float(np.linalg.norm(y)), 1e-12)
    z = np.cross(x, y)
    return np.column_stack([x, y, z])


def _find_between_vecs(a, b):
    a = a / max(float(np.linalg.norm(a)), 1e-12)
    b = b / max(float(np.linalg.norm(b)), 1e-12)
    c = np.cross(a, b)
    s = float(np.linalg.norm(c))
    d = float(np.clip(np.dot(a, b), -1.0, 1.0))
    if s < 1e-8:
        if d > 0.0:
            return np.eye(3, dtype="d")
        perp = np.cross(a, np.array([1.0, 0.0, 0.0]) if abs(a[0]) < 0.9 else np.array([0.0, 1.0, 0.0]))
        perp /= max(float(np.linalg.norm(perp)), 1e-12)
        return Rotation.from_rotvec(perp * math.pi).as_matrix()
    ang = math.atan2(s, d)
    return Rotation.from_rotvec((c / s) * ang).as_matrix()


def mat4_to_trs(M):
    t = M[..., :3, 3]
    A = M[..., :3, :3]
    s = np.linalg.norm(A, axis=-2)
    s = np.maximum(s, 1e-8)
    R = A / s[..., None, :]
    det = np.linalg.det(R)
    neg = det < 0
    if np.any(neg):
        s[neg, 0] *= -1.0
        R[neg, :, 0] *= -1.0
    q = Rotation.from_matrix(R.reshape(-1, 3, 3)).as_quat().reshape(M.shape[:-2] + (4,))
    return t, q, s


def enforce_ue_arm_twist(G_ue, idx, G_ref, side="l", cap_deg=128.0):
    """Exact 1-DOF elbow hinge alignment + bounded smooth forearm twist distribution in UE space.
    Uses bounded shortest-angle unwrapping (never winds 360 deg!) and preserves exact G_ref scales.
    """
    bu = idx[f"upperarm_{side}"]
    bu1 = idx[f"upperarm_twist_01_{side}"]
    bu2 = idx[f"upperarm_twist_02_{side}"]
    bl = idx[f"lowerarm_{side}"]
    bl2 = idx[f"lowerarm_twist_02_{side}"]
    bl1 = idx[f"lowerarm_twist_01_{side}"]
    bh = idx[f"hand_{side}"]

    def unit_R(M):
        s = np.linalg.norm(M[:3, :3], axis=0)
        return M[:3, :3] / np.maximum(s[None, :], 1e-12), s

    R_ref, S_ref, P_ref = {}, {}, {}
    for b in (bu, bu1, bu2, bl, bl2, bl1, bh):
        R_ref[b], S_ref[b] = unit_R(G_ref[b])
        P_ref[b] = G_ref[b, :3, 3]

    U0 = P_ref[bl] - P_ref[bu]
    F0 = P_ref[bh] - P_ref[bl]
    U0_u = U0 / np.linalg.norm(U0)
    BindForearmFrame = _make_from_xz(F0, np.cross(U0, F0))

    stations, offsets = {}, {}
    for b, orig, axis in [
        (bu1, P_ref[bu], U0),
        (bu2, P_ref[bu], U0),
        (bl2, P_ref[bl], F0),
        (bl1, P_ref[bl], F0),
    ]:
        st = float(np.dot(P_ref[b] - orig, axis) / np.dot(axis, axis))
        stations[b] = st
        offsets[b] = P_ref[b] - orig - st * axis

    T = len(G_ue)
    Dl_list, Fa_list, U_list, F_list = [None] * T, [None] * T, [None] * T, [None] * T
    raw_rad = np.zeros(T, dtype="d")
    last_n = np.cross(U0, F0)
    last_n /= max(float(np.linalg.norm(last_n)), 1e-12)

    for t in range(T):
        A = G_ue[t, bu, :3, 3]
        E = G_ue[t, bl, :3, 3]
        H = G_ue[t, bh, :3, 3]
        U = E - A
        F = H - E
        Fa = F / max(float(np.linalg.norm(F)), 1e-9)
        c = np.cross(U, F)
        if float(np.linalg.norm(c)) < 1e-3:
            c = last_n - float(np.dot(last_n, Fa)) * Fa
            if float(np.linalg.norm(c)) < 1e-4:
                c = np.cross(Fa, np.array([0.0, 0.0, 1.0]))
        last_n = c / max(float(np.linalg.norm(c)), 1e-12)
        Dl = _make_from_xz(F, last_n) @ BindForearmFrame.T
        R_h, _ = unit_R(G_ue[t, bh])
        R_rel = (R_h @ R_ref[bh].T) @ Dl.T
        q = Rotation.from_matrix(R_rel).as_quat()
        if q[3] < 0.0:
            q = -q
        ang = 2.0 * math.atan2(float(np.dot(q[:3], Fa)), float(q[3]))
        # Normalize raw angle strictly into (-pi, pi]
        ang = (ang + math.pi) % (2.0 * math.pi) - math.pi
        raw_rad[t] = ang
        Dl_list[t] = Dl
        Fa_list[t] = Fa
        U_list[t] = U
        F_list[t] = F

    # Bounded continuity unwrapping: keep twist inside [-155 deg, +155 deg] (no 360-deg runaway!)
    total_rad = raw_rad.copy()
    bound = math.radians(155.0)
    for t in range(1, T):
        prev = total_rad[t - 1]
        cands = [raw_rad[t] + k * 2.0 * math.pi for k in (-1, 0, 1)]
        # Prefer closest candidate within physical bound; otherwise closest to 0
        valid = [c for c in cands if abs(c) <= bound]
        if valid:
            total_rad[t] = min(valid, key=lambda c: abs(c - prev))
        else:
            total_rad[t] = min(cands, key=lambda c: abs(c))

    cap_rad = math.radians(cap_deg)
    raw_uroll = total_rad - np.clip(total_rad, -cap_rad, cap_rad)
    if T > 5 and np.max(np.abs(raw_uroll)) > 1e-4:
        upper_roll_arr = gaussian_filter1d(raw_uroll, sigma=2.0, mode="nearest")
        upper_roll_arr[0] = raw_uroll[0]
        upper_roll_arr[-1] = raw_uroll[-1]
    else:
        upper_roll_arr = raw_uroll
    max_uroll = float(np.degrees(np.max(np.abs(upper_roll_arr))))
    for t in range(T):
        A = G_ue[t, bu, :3, 3]
        E = G_ue[t, bl, :3, 3]
        U = U_list[t]; F = F_list[t]; Fa = Fa_list[t]; Dl = Dl_list[t]
        tot = float(total_rad[t])
        upper_roll = float(upper_roll_arr[t])
        fore = tot - upper_roll
        Elbow = Rotation.from_rotvec(Fa * upper_roll).as_matrix() @ Dl
        UpperFrame = _find_between_vecs(Elbow @ U0_u, U) @ Elbow
        G_ue[t, bl, :3, :3] = (Elbow @ R_ref[bl]) * S_ref[bl][None, :]
        G_ue[t, bu, :3, :3] = (UpperFrame @ R_ref[bu]) * S_ref[bu][None, :]
        for b in (bu1, bu2):
            G_ue[t, b, :3, :3] = (UpperFrame @ R_ref[b]) * S_ref[b][None, :]
            G_ue[t, b, :3, 3] = A + stations[b] * U + (UpperFrame @ offsets[b])
        for b, share in ((bl2, 1.0 / 3.0), (bl1, 2.0 / 3.0)):
            Seg = Rotation.from_rotvec(Fa * (fore * share)).as_matrix() @ Elbow
            G_ue[t, b, :3, :3] = (Seg @ R_ref[b]) * S_ref[b][None, :]
            G_ue[t, b, :3, 3] = E + stations[b] * F + (Seg @ offsets[b])
    return max_uroll


def smoothstep5(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


def point_frustum_ndc_margin(pt, radius=6.0):
    """Angular NDC margin outside the 107.5 deg HFOV / 75 deg VFOV frustum.
    Positive = safely OUTSIDE screen (e.g. +0.2 = 20% beyond screen edge);
    Negative = INSIDE screen (e.g. -1.0 = dead center of lens!).
    Dividing by depth guarantees that pushing an interior arm FURTHER AWAY (+Fwd),
    FURTHER LEFT (-R), or LOWER (-Z) strictly improves screen clearance!
    """
    fwd = -pt[1]
    if fwd <= 1.0:
        return 1.5 + 0.05 * (1.0 - fwd)
    mx = (abs(pt[0]) - radius) / (TAN_X * fwd) - 1.0
    mz = (abs(pt[2]) - radius) / (TAN_Z * fwd) - 1.0
    return max(mx, mz)


def point_frustum_margin(pt, radius=6.0):
    """Signed distance (cm) outside the 107.5 deg HFOV / 75 deg VFOV frustum (for reporting)."""
    fwd = -pt[1]
    if fwd <= 1.0:
        return 10.0 + (1.0 - fwd)
    mx = (abs(pt[0]) - radius) - TAN_X * fwd
    mz = (abs(pt[2]) - radius) - TAN_Z * fwd
    return max(mx, mz)


def solve_elbow_2bone(S, H, pole_dir, L_ua, L_la):
    v = H - S
    d = float(np.linalg.norm(v))
    d_clamped = max(abs(L_ua - L_la) + 1e-3, min(d, L_ua + L_la - 1e-3))
    u = v / max(d, 1e-9)
    a = (L_ua * L_ua - L_la * L_la + d_clamped * d_clamped) / (2.0 * d_clamped)
    h = math.sqrt(max(0.0, L_ua * L_ua - a * a))
    p = pole_dir - float(np.dot(pole_dir, u)) * u
    np_len = float(np.linalg.norm(p))
    if np_len < 1e-6:
        p = np.array([-0.5, 0.0, -0.866]) - float(np.dot(np.array([-0.5, 0.0, -0.866]), u)) * u
        np_len = float(np.linalg.norm(p))
    p /= max(np_len, 1e-9)
    return S + a * u + h * p


def choose_optimal_elbow_pole(S, H, prev_pole, L_ua, L_la):
    """Select an anatomically natural LEFT-SIDE downward-outward elbow pole on the exact
    1-DOF 2-Bone IK circle around S->H that maximizes 107.5 deg frustum clearance while
    strictly keeping the left elbow on the left side (R <= -5..-12) and below hand/shoulder.
    """
    v = H - S
    d = float(np.linalg.norm(v))
    d_c = max(abs(L_ua - L_la) + 1e-3, min(d, L_ua + L_la - 1e-3))
    u = v / max(d, 1e-9)
    a = (L_ua * L_ua - L_la * L_la + d_c * d_c) / (2.0 * d_c)
    h = math.sqrt(max(0.0, L_ua * L_ua - a * a))
    center = S + a * u

    ref_down = np.array([-0.50, 0.05, -0.86], dtype="d")
    e1 = ref_down - float(np.dot(ref_down, u)) * u
    if float(np.linalg.norm(e1)) < 1e-4:
        ref_down = np.array([-1.0, 0.0, 0.0], dtype="d")
        e1 = ref_down - float(np.dot(ref_down, u)) * u
    e1 /= float(np.linalg.norm(e1))
    e2 = np.cross(u, e1)
    e2 /= float(np.linalg.norm(e2))

    best_score = -1e18
    best_p = e1
    for k in range(72):
        ang = (2.0 * math.pi * k) / 72.0
        p = math.cos(ang) * e1 + math.sin(ang) * e2
        E = center + h * p

        # 1. Angular NDC frustum clearance along entire upperarm (frac 0.15..1.0)
        #    Normalized by depth so interior elbows ALWAYS push further left, lower, & away from lens!
        min_ua = 999.0
        min_el = 999.0
        for frac, rad in ((0.20, 6.2), (0.45, 5.8), (0.70, 5.5), (0.85, 5.0), (1.00, 4.5)):
            pt = S * (1.0 - frac) + E * frac
            m = point_frustum_ndc_margin(pt, radius=rad)
            if frac <= 0.75:
                min_ua = min(min_ua, m)
            min_el = min(min_el, m)

        score = 0.0
        if min_ua < 0.12:
            score -= 160.0 * (0.12 - min_ua)
        else:
            score += min(min_ua, 0.5) * 18.0

        if min_el < 0.08:
            score -= 65.0 * (0.08 - min_el)
        else:
            score += min(min_el, 0.4) * 10.0

        # 2. Strict LEFT-ARM human anatomy:
        #    - Elbow hangs DOWN (-Z): strongly penalize high elbow
        score += -0.80 * E[2]
        if E[2] > -22.0:
            score -= 5.0 * (E[2] + 22.0)
        if E[2] > H[2] - 4.0:
            score -= 5.5 * (E[2] - (H[2] - 4.0))

        #    - Elbow stays on LEFT side without forcing it UP into the bottom-left edge:
        #      at mid/upper height (E_Z > -14) keep strictly R <= -8; down low (E_Z <= -14) allow up to R <= -3
        #      so the elbow can tuck deeply BELOW the bottom frustum edge!
        r_lim = -8.0 if E[2] > -14.0 else -3.0
        if E[0] > r_lim:
            score -= 12.0 * (E[0] - r_lim)
        elif E[0] < -35.0:
            score -= 1.5 * (-35.0 - E[0])
        else:
            score -= 0.08 * abs(E[0] - (-17.5))

        #    - Prevent elbow bulging close to camera lens at mid/upper screen height (e.g. reload f114..f132)!
        E_fwd = -E[1]
        if E[2] > -12.0 and E_fwd < 30.0:
            score -= 4.5 * (30.0 - E_fwd)
        if E_fwd < -12.0:
            score -= 2.5 * (-12.0 - E_fwd)

        # 3. Temporal continuity
        if prev_pole is not None:
            score += 5.5 * float(np.dot(p, prev_pole))

        if score > best_score:
            best_score = score
            best_p = p

    return best_p


def compute_safe_shoulder_track(S_orig, H, S_idle, L_ua, L_la, pin_start, pin_end, ramp):
    """Calm, anatomically grounded left shoulder trajectory S(t) that keeps the open deltoid
    cutout strictly outside the 107.5 deg frustum while guaranteeing comfortable reach to H(t).
    """
    T = len(H)
    D_max = 0.985 * (L_ua + L_la)  # 54.197 cm

    S = np.zeros((T, 3), dtype="d")
    for t in range(T):
        h = H[t]
        so = S_orig[t]
        h_R, h_F, h_Z = h[0], -h[1], h[2]

        # Calm left-side chest/torso shoulder pocket:
        # idle[0] is (-16.9, Fwd=+16.6, Z=-24.5).
        # Shift slightly further left (-19..-23) & lower (-26..-29.5) whenever hand lifts high
        # or swings right (draw/inspect/reload) so the elbow has room to stay low AND leftward!
        lift_bias = float(np.clip((h_Z - (-16.0)) / 18.0, 0.0, 1.0))  # 0 at hip, 1 when hand raised high
        right_bias = float(np.clip((h_R - 6.0) / 8.0, 0.0, 1.0))
        close_bias = float(np.clip((26.0 - h_F) / 16.0, 0.0, 1.0))   # 1 when hand pulls close to camera (reload cover latch)

        des_R = float(np.clip(-18.5 - 2.8 * lift_bias - 1.5 * right_bias - 2.0 * close_bias + 0.25 * (so[0] + 18.5), -24.5, -17.0))
        # Natural shoulder retraction: when hand pulls close to face (h_F < 26 cm), retract shoulder behind
        # camera plane (down to -12 cm, matching real human shoulder behind eyeballs!), while when hand lifts
        # high forward (reload f116..f128, h_F>26 & h_Z>+12), allow comfortable Fwd up to +15.5 cm (still outside 107.5 deg!)
        fwd_from_hand = float(np.clip(h_F - 38.0, -12.0, 15.5))
        des_F = float(np.clip(min(-so[1], 16.2) * (0.30 * (1.0 - close_bias)) + fwd_from_hand * (0.70 + 0.30 * close_bias), -12.0, 16.0))
        if h_Z > 12.0 and h_F > 24.0:
            des_F = max(des_F, min(15.5, h_F - 16.0))
        # Pull shoulder lower (-29..-32) when hand swings right/up (draw f33..f68) so elbow crease dips below screen!
        des_Z = float(np.clip(-26.0 - 4.8 * right_bias - 1.5 * lift_bias, -32.0, -24.5))

        if h_Z < -40.0:
            des_F = min(des_F, 3.0)
            des_R = min(des_R, -19.5)
            des_Z = -24.0

        s_pt = np.array([des_R, -des_F, des_Z], dtype="d")

        # Minimal reachability pull ONLY if |H - s_pt| > D_max
        diff = h - s_pt
        dist = float(np.linalg.norm(diff))
        if dist > D_max:
            need = dist - D_max + 0.35
            s_cand = s_pt + (diff / dist) * need
            # Protect shoulder from sliding into camera when hand is high (e.g. reload f116..f128)
            if -s_cand[1] > 14.0 and s_cand[2] > -21.0:
                s_cand[0] = min(s_cand[0], -20.5)
                d2 = float(np.linalg.norm(h - s_cand))
                if d2 > D_max:
                    s_cand = h - (h - s_cand) * (D_max / d2)
            s_pt = s_cand

        S[t] = s_pt

    if T > 5:
        for ax in range(3):
            S[:, ax] = gaussian_filter1d(S[:, ax], sigma=4.0, mode="nearest")

    if pin_start:
        r = min(ramp, T // 3)
        if r >= 2:
            w = smoothstep5(np.linspace(0.0, 1.0, r))
            S[:r] = (1.0 - w[:, None]) * S_idle[None, :] + w[:, None] * S[:r]
        S[0] = S_idle
    if pin_end:
        r = min(ramp, T // 3)
        if r >= 2:
            w = smoothstep5(np.linspace(0.0, 1.0, r))
            S[-r:] = w[:, None] * S_idle[None, :] + (1.0 - w[:, None]) * S[-r:]
        S[-1] = S_idle

    D_hard = 0.990 * (L_ua + L_la)  # 54.47 cm
    for t in range(T):
        diff = H[t] - S[t]
        dist = float(np.linalg.norm(diff))
        if dist > D_hard:
            S[t] = H[t] - diff * (D_hard / dist)

    return S


def load_skel_ref():
    meta = json.loads((LIVE_DIR / "pkm_skel_ref.json").read_text(encoding="utf8"))
    bones = meta["all_bones"]
    parents = meta["parents"]
    idx = {n: i for i, n in enumerate(bones)}
    L_ref = np.zeros((len(bones), 4, 4), dtype="d")
    G_ref = np.zeros((len(bones), 4, 4), dtype="d")
    for i in range(len(bones)):
        q = np.array(meta["ref_l_rot"][i], dtype="d")
        q /= max(float(np.linalg.norm(q)), 1e-12)
        M = np.eye(4, dtype="d")
        M[:3, :3] = Rotation.from_quat(q).as_matrix() * np.array(meta["ref_l_scl"][i], dtype="d")[None, :]
        M[:3, 3] = meta["ref_l_pos"][i]
        L_ref[i] = M
        G_ref[i] = M if parents[i] < 0 else (G_ref[parents[i]] @ M)
    return bones, parents, idx, L_ref, G_ref


def compute_globals(pos, rot, scl, parents):
    T, B, _ = pos.shape
    L = np.zeros((T, B, 4, 4), dtype="d")
    L[:, :, 3, 3] = 1.0
    for b in range(B):
        q = rot[:, b]
        q = q / np.maximum(np.linalg.norm(q, axis=-1, keepdims=True), 1e-12)
        L[:, b, :3, :3] = Rotation.from_quat(q).as_matrix() * scl[:, b, None, :]
        L[:, b, :3, 3] = pos[:, b]
    G = np.zeros_like(L)
    for b in range(B):
        p = parents[b]
        G[:, b] = L[:, b] if p < 0 else (G[:, p] @ L[:, b])
    return L, G


def audit_metrics(G, idx):
    bi_u = idx["upperarm_l"]; bi_l = idx["lowerarm_l"]; bi_h = idx["hand_l"]
    u = G[:, bi_u, :3, 3]; l = G[:, bi_l, :3, 3]; h = G[:, bi_h, :3, 3]
    T = len(u)
    min_ua70 = 999.0; wf = -1
    min_el = 999.0
    intr70 = 0
    for f in range(T):
        hit = False
        for frac, rad in ((0.0, 6.2), (0.25, 6.0), (0.50, 5.8), (0.70, 5.5)):
            pt = u[f] * (1.0 - frac) + l[f] * frac
            m = point_frustum_margin(pt, radius=rad)
            if m < min_ua70:
                min_ua70 = m; wf = f
            if m < 0.0:
                hit = True
        if hit:
            intr70 += 1
        me = point_frustum_margin(l[f], radius=4.5)
        if me < min_el:
            min_el = me
    Ru = G[:, bi_u, :3, :3] / np.maximum(np.linalg.norm(G[:, bi_u, :3, :3], axis=1, keepdims=True), 1e-12)
    du = np.degrees(np.arccos(np.clip((np.trace(np.einsum("tji,tjk->tik", Ru[:-1], Ru[1:]), axis1=1, axis2=2) - 1.0) * 0.5, -1.0, 1.0))) if T > 1 else np.array([0.0])
    L_ua = np.linalg.norm(l - u, axis=-1)
    L_la = np.linalg.norm(h - l, axis=-1)
    return dict(
        uF_max=float((-u[:, 1]).max()),
        uZ_max=float(u[:, 2].max()),
        lR_max=float(l[:, 0].max()),
        lZ_max=float(l[:, 2].max()),
        intr70=intr70,
        ua70_min=float(min_ua70),
        ua70_wf=wf,
        el_min=float(min_el),
        max_du=float(du.max()),
        L_ua_rng=(float(L_ua.min()), float(L_ua.max())),
        L_la_rng=(float(L_la.min()), float(L_la.max())),
    )


def main():
    bones, parents, idx, L_ref, G_ref = load_skel_ref()
    bi_s5 = idx["spine_05"]
    bi_c = idx["clavicle_l"]; bi_u = idx["upperarm_l"]; bi_l = idx["lowerarm_l"]; bi_h = idx["hand_l"]

    L_ua_ref = float(np.linalg.norm(G_ref[bi_l, :3, 3] - G_ref[bi_u, :3, 3]))
    L_la_ref = float(np.linalg.norm(G_ref[bi_h, :3, 3] - G_ref[bi_l, :3, 3]))

    z_id = np.load(LIVE_DIR / "A_PKM_MW19_idle.npz")
    _, G_id = compute_globals(
        z_id["pos"][:1].astype("d"), z_id["rot"][:1].astype("d"), z_id["scl"][:1].astype("d"), parents
    )
    S_idle = G_id[0, bi_u, :3, 3].copy()
    E_idle = G_id[0, bi_l, :3, 3].copy()
    H_idle = G_id[0, bi_h, :3, 3].copy()
    C_idle = G_id[0, bi_c, :3, 3].copy()
    R_c_idle = G_id[0, bi_c, :3, :3] / np.maximum(np.linalg.norm(G_id[0, bi_c, :3, :3], axis=0, keepdims=True), 1e-12)
    S_c_scale = np.linalg.norm(G_id[0, bi_c, :3, :3], axis=0)
    v_cu_idle = S_idle - C_idle

    u_id = _unit(H_idle - S_idle)
    p_id = _unit((E_idle - S_idle) - float(np.dot(E_idle - S_idle, u_id)) * u_id)

    print(f"PKM REF: L_ua={L_ua_ref:.3f}cm  L_la={L_la_ref:.3f}cm  sum={L_ua_ref+L_la_ref:.3f}cm")
    print("=" * 134)

    summary = {}
    for clip_name, spec in CLIP_SPECS.items():
        z = np.load(LIVE_DIR / f"{clip_name}.npz")
        pos_orig = z["pos"].astype("d")
        rot_orig = z["rot"].astype("d")
        scl_orig = z["scl"].astype("d")
        fps = int(z["fps"][0])
        T = len(pos_orig)

        _, G_orig = compute_globals(pos_orig, rot_orig, scl_orig, parents)
        before = audit_metrics(G_orig, idx)

        S_orig = G_orig[:, bi_u, :3, 3].copy()
        E_orig = G_orig[:, bi_l, :3, 3].copy()
        H = G_orig[:, bi_h, :3, 3].copy()

        # Pin start/end to exact S_idle/E_idle ONLY when hand_l matches idle[0] (else pin to orig[0]!)
        pin_s_idle = spec["pin_start"] and (float(np.linalg.norm(H[0] - H_idle)) < 0.3)
        pin_e_idle = spec["pin_end"] and (float(np.linalg.norm(H[-1] - H_idle)) < 0.3)

        S_start = S_idle if pin_s_idle else S_orig[0]
        S_end = S_idle if pin_e_idle else S_orig[-1]
        u0 = _unit(H[0] - S_start)
        p_start = p_id if pin_s_idle else _unit((E_orig[0] - S_orig[0]) - float(np.dot(E_orig[0] - S_orig[0], u0)) * u0)
        u1 = _unit(H[-1] - S_end)
        p_end = p_id if pin_e_idle else _unit((E_orig[-1] - S_orig[-1]) - float(np.dot(E_orig[-1] - S_orig[-1], u1)) * u1)

        S_new = compute_safe_shoulder_track(
            S_orig, H, S_idle, L_ua_ref, L_la_ref,
            pin_s_idle, pin_e_idle, spec["ramp"],
        )
        # If pin_start requested but hand differed slightly from idle (e.g. melee f0), still pin exact f0 to orig[0]
        if spec["pin_start"] and not pin_s_idle:
            r = min(spec["ramp"], T // 3)
            w = smoothstep5(np.linspace(0.0, 1.0, r))
            S_new[:r] = (1.0 - w[:, None]) * S_orig[0][None, :] + w[:, None] * S_new[:r]
            S_new[0] = S_orig[0]

        poles = np.zeros((T, 3), dtype="d")
        prev_p = p_start.copy() if spec["pin_start"] else None
        for t in range(T):
            p_t = choose_optimal_elbow_pole(S_new[t], H[t], prev_p, L_ua_ref, L_la_ref)
            poles[t] = p_t
            prev_p = p_t

        if T > 5:
            for ax in range(3):
                poles[:, ax] = gaussian_filter1d(poles[:, ax], sigma=3.5, mode="nearest")
            poles = _unit(poles)

        ramp = min(spec["ramp"], T // 3)
        if spec["pin_start"]:
            if ramp >= 2:
                w = smoothstep5(np.linspace(0.0, 1.0, ramp))
                poles[:ramp] = _unit((1.0 - w[:, None]) * p_start[None, :] + w[:, None] * poles[:ramp])
            poles[0] = p_start
        if spec["pin_end"]:
            if ramp >= 2:
                w = smoothstep5(np.linspace(0.0, 1.0, ramp))
                poles[-ramp:] = _unit(w[:, None] * p_end[None, :] + (1.0 - w[:, None]) * poles[-ramp:])
            poles[-1] = p_end

        E_new = np.zeros((T, 3), dtype="d")
        for t in range(T):
            E_new[t] = solve_elbow_2bone(S_new[t], H[t], poles[t], L_ua_ref, L_la_ref)

        G_new = G_orig.copy()
        G_new[:, bi_u, :3, 3] = S_new
        G_new[:, bi_l, :3, 3] = E_new

        for t in range(T):
            s5 = G_orig[t, bi_s5, :3, 3]
            c_anchor = s5 + (C_idle - G_id[0, bi_s5, :3, 3])
            v_des = S_new[t] - c_anchor
            if float(np.linalg.norm(v_des)) > 1e-3:
                dR = _find_between_vecs(v_cu_idle, v_des)
                R_c = dR @ R_c_idle
                c_pos = S_new[t] - (dR @ v_cu_idle)
            else:
                R_c = R_c_idle
                c_pos = S_new[t] - v_cu_idle
            G_new[t, bi_c, :3, :3] = R_c * S_c_scale[None, :]
            G_new[t, bi_c, :3, 3] = c_pos

        max_upper_roll = enforce_ue_arm_twist(G_new, idx, G_ref, side="l", cap_deg=150.0)

        pos_out = pos_orig.copy()
        rot_out = rot_orig.copy()
        scl_out = scl_orig.copy()

        for bn in MOD_BONES:
            bi = idx[bn]
            par = parents[bi]
            L_bi = G_new[:, bi] if par < 0 else (np.linalg.inv(G_new[:, par]) @ G_new[:, bi])
            t_loc, q_loc, s_loc = mat4_to_trs(L_bi)
            for k in range(1, T):
                if float(np.dot(q_loc[k], q_loc[k - 1])) < 0.0:
                    q_loc[k] = -q_loc[k]
            pos_out[:, bi] = t_loc
            rot_out[:, bi] = q_loc
            scl_out[:, bi] = s_loc

        _, G_chk = compute_globals(pos_out, rot_out, scl_out, parents)
        after = audit_metrics(G_chk, idx)

        hand_pos_err_mm = float(np.max(np.linalg.norm(G_chk[:, bi_h, :3, 3] - G_orig[:, bi_h, :3, 3], axis=-1))) * 10.0
        Rh_chk = G_chk[:, bi_h, :3, :3] / np.maximum(np.linalg.norm(G_chk[:, bi_h, :3, :3], axis=1, keepdims=True), 1e-12)
        Rh_org = G_orig[:, bi_h, :3, :3] / np.maximum(np.linalg.norm(G_orig[:, bi_h, :3, :3], axis=1, keepdims=True), 1e-12)
        hand_rot_err_deg = float(np.max(np.degrees(np.arccos(np.clip((np.trace(np.einsum("tji,tjk->tik", Rh_chk, Rh_org), axis1=1, axis2=2) - 1.0) * 0.5, -1.0, 1.0)))))

        seam_s = float(np.linalg.norm(G_chk[0, bi_l, :3, 3] - (E_idle if pin_s_idle else E_orig[0]))) * 10.0 if spec["pin_start"] else 0.0
        seam_e = float(np.linalg.norm(G_chk[-1, bi_l, :3, 3] - (E_idle if pin_e_idle else E_orig[-1]))) * 10.0 if spec["pin_end"] else 0.0

        assert hand_pos_err_mm < 0.01, f"{clip_name}: hand_l pos drift {hand_pos_err_mm} mm!"
        assert hand_rot_err_deg < 0.01, f"{clip_name}: hand_l rot drift {hand_rot_err_deg} deg!"
        assert abs(after["L_ua_rng"][0] - L_ua_ref) < 0.05 and abs(after["L_ua_rng"][1] - L_ua_ref) < 0.05
        assert abs(after["L_la_rng"][0] - L_la_ref) < 0.05 and abs(after["L_la_rng"][1] - L_la_ref) < 0.05

        out_npz = OUT_DIR / f"{clip_name}.npz"
        np.savez_compressed(
            out_npz,
            pos=pos_out.astype(np.float32),
            rot=rot_out.astype(np.float32),
            scl=scl_out.astype(np.float32),
            fps=np.array([fps], dtype=np.int32),
        )

        print(
            f"{clip_name:25s} T={T:3d} | "
            f"uF:{before['uF_max']:+5.1f}->{after['uF_max']:+5.1f}  "
            f"uZ:{before['uZ_max']:+5.1f}->{after['uZ_max']:+5.1f}  "
            f"lRmax:{before['lR_max']:+5.1f}->{after['lR_max']:+5.1f}  "
            f"lZ:{before['lZ_max']:+5.1f}->{after['lZ_max']:+5.1f} | "
            f"intr70:{before['intr70']:3d}->{after['intr70']:3d} "
            f"ua70:{before['ua70_min']:+5.1f}->{after['ua70_min']:+5.1f}@f{after['ua70_wf']:3d} | "
            f"du:{before['max_du']:4.1f}->{after['max_du']:4.1f}d  "
            f"uRoll={max_upper_roll:4.1f}d  "
            f"seam=({seam_s:.2f},{seam_e:.2f})mm"
        )
        summary[clip_name] = dict(before=before, after=after, max_upper_roll=round(max_upper_roll, 2),
                                  hand_pos_err_mm=round(hand_pos_err_mm, 5), seam_mm=(round(seam_s, 3), round(seam_e, 3)))

    (OUT_DIR / "fix_report.json").write_text(json.dumps(summary, indent=2), encoding="utf8")
    print("=" * 134)
    print(f"PKM_LEFT_ARM_FIX_SOLVED -> {OUT_DIR}")


if __name__ == "__main__":
    main()
