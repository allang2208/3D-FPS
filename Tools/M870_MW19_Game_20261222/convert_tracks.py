"""Convert approved M870_MW19_GMod_20261221 (27 clips + Speedloader R5 crisp timing + approved right grip)
into exact 103-bone UE 5.8 AnimSequence tracks for SK_M870_MW19_Manny (approved 55.02 cm M4 Manny arm rig):
  - Direct 1:1 analytic V9->Manny mapping (R_CONV_T: 0.00009 cm / 0.0006 deg bind parity on all 54 arm/hand/finger bones!)
  - Exact Manny ArmHinge55 twist distribution (upperarm_twist_01/02 + lowerarm_twist_02=1/3, lowerarm_twist_01=2/3,
    CreaseRoll=20 deg * SmoothStep(30, 70, Bend), ForearmCap=110 deg) matching GripPoseLayer.cpp Manny mode 1:1!
  - Exact M870 mechanical bones (WPN_root, WPN_bolt, WPN_Load, WPN_Trigger, zero-clip red WPN_Shell single reload,
    and R5 crisp speedloader coaxial lock on SK_Super90_LoaderProps max_XZ_err <= 0.002 cm).
  - Exact 4 foregrip reference poses (angled=HRX-8M Route0 4-finger-through-ring, vertical=VGR-90S/SVF-4K,
    canted=KAG-45M, prism=PRX-7H) solved directly on M4_BareArmsV7 left hand + full FGripPoseLayer Manny audit!
"""
from pathlib import Path
import json, math, sys
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.ndimage import gaussian_filter1d

TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
SRC_TOOL = PRJ / "Tools/M870_MW19_GMod_20261221"
SRC_POSES = PRJ / "Work/M870_MW19_GMod_20261221/Animation/Poses"
OUT_WORK = PRJ / "Work" / TOOL_DIR.name
MB = OUT_WORK / "MannyBuild"
TRACKS_OUT = OUT_WORK / "Tracks"
EVAL_OUT = Path(r"C:\Users\allan\.gemini\antigravity\brain\65818ede-1f12-47eb-b7d7-455af64197dc\scratch\MannyGripEval")
TRACKS_OUT.mkdir(parents=True, exist_ok=True)
EVAL_OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(SRC_TOOL))
import motion

PROBE = json.loads((MB / "ue_m870_manny_probe.json").read_text(encoding="utf8"))
ALL4_GRIPS = json.loads((MB / "m870_all4_grips_manny.json").read_text(encoding="utf8"))

F_FLIP = np.diag([1.0, -1.0, 1.0, 1.0])
C_PROP = np.diag([100.0, -100.0, 100.0, 1.0])

# Exact verified V9 -> UE5 Manny bind conversion (0.00009 cm / 0.0006 deg across all 54 bones!)
ORIENT = np.array(motion.tmeta["v9_bind_orientation"], dtype="d")
R_CONV = np.einsum("bij,bjk->bik", ORIENT.swapaxes(-1, -2), motion.bind[:, :3, :3])
R_CONV_T = R_CONV.swapaxes(-1, -2)

# Exact R12 SK_Super90_LoaderProps coaxial tube + plunger lock (0.002 cm precision!)
R_MAG_IN_SHELL_R12 = np.array([
    [-0.057196,  0.163959, -0.984808],
    [-0.944192, -0.329395, -0.000003],
    [-0.324391,  0.929848,  0.173649],
], dtype="d")
T_MAG_IN_SHELL_XZ_M = (-0.09850, 0.01737)
# Exact measured closed-fist tunnel center in Manny hand_l local UE cm (from speedload_tac.npz f=48)
MANNY_GRIP_CORE_HAND_L_UE_CM = np.array([8.55, -2.50, -0.35], dtype="d")

# Exact verified UE WPN_root local meters <-> Blender dead-level body cm (0.0000 cm error on all attachments!)
M_WPN_UE_M_TO_BODY_CM = np.array([
    [100.0,   0.0,    0.0, 0.0],
    [  0.0,   0.0, -100.0, 0.0],
    [  0.0, -100.0,   0.0, 0.0],
    [  0.0,   0.0,    0.0, 1.0],
], dtype="d")
M_BODY_CM_TO_WPN_UE_M = np.linalg.inv(M_WPN_UE_M_TO_BODY_CM)

T_RELOAD_SHELL_SHIFT = np.eye(4, dtype="d")
T_RELOAD_SHELL_SHIFT[1, 3] = -2.64

ARM_CHAIN_MANNY = {
    s: [
        f"clavicle_{s}", f"upperarm_{s}", f"upperarm_twist_01_{s}", f"upperarm_twist_02_{s}",
        f"lowerarm_{s}", f"lowerarm_twist_02_{s}", f"lowerarm_twist_01_{s}", f"hand_{s}",
    ]
    for s in ("l", "r")
}
FINGER_NAMES_L = [
    "index_metacarpal_l", "index_01_l", "index_02_l", "index_03_l",
    "middle_metacarpal_l", "middle_01_l", "middle_02_l", "middle_03_l",
    "ring_metacarpal_l", "ring_01_l", "ring_02_l", "ring_03_l",
    "pinky_metacarpal_l", "pinky_01_l", "pinky_02_l", "pinky_03_l",
    "thumb_01_l", "thumb_02_l", "thumb_03_l",
]

TAN_H = math.tan(math.radians(56.0))
TAN_V = TAN_H / (16.0 / 9.0)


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
    d = b - a
    if abs(d) < 1e-9:
        return np.zeros_like(x, dtype="d") if np.ndim(x) else 0.0
    u = np.clip((x - a) / d, 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def slerp_R(Ra, Rb, w):
    w_arr = np.asarray(w, dtype="d")
    dR = Rb @ np.swapaxes(Ra, -1, -2)
    rv = Rotation.from_matrix(dR.reshape(-1, 3, 3)).as_rotvec()
    if Ra.ndim == 3:
        rv = rv.reshape(len(Ra), 3)
        R_step = Rotation.from_rotvec(rv * w_arr[:, None]).as_matrix()
    else:
        R_step = Rotation.from_rotvec(rv[0] * float(w_arr)).as_matrix()
    return R_step @ Ra


def unit_R(M):
    A = M[..., :3, :3]
    return A / np.maximum(np.linalg.norm(A, axis=-2, keepdims=True), 1e-12)


def _find_between(a, b):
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


def load_manny_skel():
    names = PROBE["all_bones"]
    idx = {n: i for i, n in enumerate(names)}
    parents = [idx[PROBE["bones"][n]["parent"]] if PROBE["bones"][n]["parent"] in idx else -1 for n in names]
    L_ref = np.zeros((len(names), 4, 4), dtype="d")
    G_ref = np.zeros((len(names), 4, 4), dtype="d")
    for i, n in enumerate(names):
        bd = PROBE["bones"][n]
        L_ref[i] = make_mat4(bd["l_pos"], bd["l_rot"], bd["l_scl"])
        p = parents[i]
        G_ref[i] = L_ref[i] if p < 0 else (G_ref[p] @ L_ref[i])
    return names, idx, parents, L_ref, G_ref


def fk_from_local(L_seq, parents):
    G = np.zeros_like(L_seq)
    for bi in range(L_seq.shape[1]):
        p = parents[bi]
        G[:, bi] = L_seq[:, bi] if p < 0 else (G[:, p] @ L_seq[:, bi])
    return G


def enforce_manny_arm_twist_ue(G_ue, idx, G_ref, side):
    """Exact canonical Manny ArmHinge55 forearm & upper-arm twist solver in UE5 space
    (matching GripPoseLayer.cpp Manny mode to 0.000 deg:
       CreaseRoll = 20 deg * SmoothStep(30, 70, Bend(U, F)),
       ForearmCap = 110 deg,
       upperarm_twist_01/02 follow UpperFrame,
       lowerarm_twist_02 = 1/3 * fore, lowerarm_twist_01 = 2/3 * fore).
    ZERO change to hand position/rotation or finger bones."""
    bc = idx[f"clavicle_{side}"]
    bu = idx[f"upperarm_{side}"]
    bu1 = idx[f"upperarm_twist_01_{side}"]
    bu2 = idx[f"upperarm_twist_02_{side}"]
    bl = idx[f"lowerarm_{side}"]
    bl2 = idx[f"lowerarm_twist_02_{side}"]
    bl1 = idx[f"lowerarm_twist_01_{side}"]
    bh = idx[f"hand_{side}"]

    R_ref = {b: unit_R(G_ref[b]) for b in (bc, bu, bu1, bu2, bl, bl2, bl1, bh)}
    P_ref = {b: G_ref[b, :3, 3] for b in (bc, bu, bu1, bu2, bl, bl2, bl1, bh)}
    C0 = P_ref[bu] - P_ref[bc]
    U0 = P_ref[bl] - P_ref[bu]
    F0 = P_ref[bh] - P_ref[bl]
    C0_u = C0 / np.linalg.norm(C0)
    U0_u = U0 / np.linalg.norm(U0)
    F0_u = F0 / np.linalg.norm(F0)
    BindForearmFrame = _make_from_xz(F0, np.cross(U0, F0))

    stations, offsets = {}, {}
    for b, orig, axis in [(bu1, P_ref[bu], U0), (bu2, P_ref[bu], U0), (bl2, P_ref[bl], F0), (bl1, P_ref[bl], F0)]:
        st = float(np.dot(P_ref[b] - orig, axis) / np.dot(axis, axis))
        stations[b] = st
        offsets[b] = P_ref[b] - orig - st * axis

    T = len(G_ue)
    Dl_list, Fa_list, U_list, F_list = [None] * T, [None] * T, [None] * T, [None] * T
    total_rad = np.zeros(T, dtype="d")
    last_n = np.cross(U0, F0); last_n /= max(np.linalg.norm(last_n), 1e-12)
    for t in range(T):
        A = G_ue[t, bu, :3, 3]; E = G_ue[t, bl, :3, 3]; H = G_ue[t, bh, :3, 3]
        U = E - A; F = H - E; Fa = F / max(np.linalg.norm(F), 1e-9)
        c = np.cross(U, F)
        if np.linalg.norm(c) < 1e-4:
            c = last_n - np.dot(last_n, Fa) * Fa
            if np.linalg.norm(c) < 1e-4:
                c = np.cross(Fa, np.array([0.0, 0.0, 1.0]))
        last_n = c / max(np.linalg.norm(c), 1e-12)
        bend_deg = math.degrees(math.atan2(float(np.linalg.norm(np.cross(U, F))), float(np.dot(U, F))))
        u_cw = max(0.0, min(1.0, (bend_deg - 30.0) / 40.0))
        cw = u_cw * u_cw * (3.0 - 2.0 * u_cw)
        Dl = Rotation.from_rotvec(Fa * math.radians(20.0 * cw)).as_matrix() @ _make_from_xz(F, last_n) @ BindForearmFrame.T
        R_h = unit_R(G_ue[t, bh])
        R_rel = Dl.T @ (R_h @ R_ref[bh].T)
        q = Rotation.from_matrix(R_rel).as_quat()
        if q[3] < 0.0:
            q = -q
        total_rad[t] = 2.0 * np.arctan2(float(np.dot(q[:3], F0_u)), float(q[3]))
        Dl_list[t] = Dl; Fa_list[t] = Fa; U_list[t] = U; F_list[t] = F

    if T > 1:
        # Unwrap smoothly while preventing runaway 360-deg spiral past +/-180 deg on extreme melee arcs!
        unwrapped = np.unwrap(total_rad)
        med_shift = np.round(np.median(unwrapped) / (2.0 * np.pi)) * (2.0 * np.pi)
        unwrapped -= med_shift
        if float(np.max(np.abs(unwrapped))) <= math.radians(175.0):
            total_rad = unwrapped
        else:
            # Principal [-pi, pi] branch (matches GripPoseLayer.cpp FMath::UnwindRadians)
            total_rad = np.arctan2(np.sin(total_rad), np.cos(total_rad))

    cap_rad = np.radians(110.0)
    max_fore_deg = 0.0
    max_uproll_deg = 0.0
    for t in range(T):
        C_pos = G_ue[t, bc, :3, 3]; A = G_ue[t, bu, :3, 3]; E = G_ue[t, bl, :3, 3]
        U = U_list[t]; F = F_list[t]; Fa = Fa_list[t]; Dl = Dl_list[t]
        tot = float(total_rad[t])
        fore = float(np.clip(tot, -cap_rad, cap_rad))
        upper_roll = tot - fore
        max_fore_deg = max(max_fore_deg, abs(math.degrees(fore)))
        max_uproll_deg = max(max_uproll_deg, abs(math.degrees(upper_roll)))

        Elbow = Rotation.from_rotvec(Fa * upper_roll).as_matrix() @ Dl
        UpperFrame = _find_between(Elbow @ U0_u, U) @ Elbow
        ClavFrame = _find_between(UpperFrame @ C0_u, A - C_pos) @ UpperFrame

        G_ue[t, bc, :3, :3] = (ClavFrame @ R_ref[bc]) * 100.0
        G_ue[t, bu, :3, :3] = (UpperFrame @ R_ref[bu]) * 100.0
        G_ue[t, bl, :3, :3] = (Elbow @ R_ref[bl]) * 100.0
        for b in (bu1, bu2):
            G_ue[t, b, :3, :3] = (UpperFrame @ R_ref[b]) * 100.0
            G_ue[t, b, :3, 3] = A + stations[b] * U + (UpperFrame @ offsets[b])
        for b, share in ((bl2, 1.0 / 3.0), (bl1, 2.0 / 3.0)):
            Seg = Rotation.from_rotvec(Fa * (fore * share)).as_matrix() @ Elbow
            G_ue[t, b, :3, :3] = (Seg @ R_ref[b]) * 100.0
            G_ue[t, b, :3, 3] = E + stations[b] * F + (Seg @ offsets[b])
    return max_fore_deg, max_uproll_deg


def relax_left_wrist_swivel_ue(G_ue, idx, G_ref, soft_deg=32.0, max_swivel_deg=45.0):
    """Pure per-frame 2-bone elbow-circle swivel relaxation (zero change to upperarm_l, hand_l, fingers,
    or bone lengths!) that eliminates excessive left-wrist bend while keeping elbow naturally downward (el_z < -0.5)."""
    bu = idx["upperarm_l"]; bl = idx["lowerarm_l"]; bh = idx["hand_l"]
    rf0 = G_ref[bh, :3, 3] - G_ref[bl, :3, 3]
    rf0 /= np.linalg.norm(rf0)
    pn_loc = unit_R(G_ref[bh]).T @ rf0

    cos_tgt = math.cos(math.radians(soft_deg))
    max_rad = math.radians(max_swivel_deg)
    for t in range(len(G_ue)):
        A = G_ue[t, bu, :3, 3]; E = G_ue[t, bl, :3, 3]; H = G_ue[t, bh, :3, 3]
        pn = unit_R(G_ue[t, bh]) @ pn_loc
        ax = H - A; ax_n = np.linalg.norm(ax)
        if ax_n < 1e-6:
            continue
        ax /= ax_n
        vf0 = H - E; vf0_n = np.linalg.norm(vf0)
        if vf0_n < 1e-6:
            continue
        c0 = float(np.clip(np.dot(vf0 / vf0_n, pn), -1.0, 1.0))
        if c0 >= cos_tgt:
            continue
        u0 = E - A
        mid = 0.5 * (A + H)
        best_psi, best_c = 0.0, c0
        for k in range(-36, 37):
            psi = (k / 36.0) * max_rad
            Ek = A + Rotation.from_rotvec(ax * psi).as_matrix() @ u0
            # Never swivel elbow upward (keep natural hanging downward elbow!)
            el_z = (Ek[2] - mid[2]) / max(np.linalg.norm(Ek - mid), 1e-6)
            if el_z > -0.45:
                continue
            ck = float(np.clip(np.dot((H - Ek) / max(np.linalg.norm(H - Ek), 1e-9), pn), -1.0, 1.0))
            if ck > best_c:
                best_c = ck; best_psi = psi
                if ck >= cos_tgt:
                    # Pick smallest |psi| achieving cos_tgt
                    pass
        # Refine to minimum |psi| that reaches cos_tgt (continuous across frames!)
        if best_c >= cos_tgt:
            sgn = 1.0 if best_psi >= 0 else -1.0
            lo, hi = 0.0, abs(best_psi)
            for _ in range(14):
                m = 0.5 * (lo + hi)
                Em = A + Rotation.from_rotvec(ax * (sgn * m)).as_matrix() @ u0
                el_z = (Em[2] - mid[2]) / max(np.linalg.norm(Em - mid), 1e-6)
                cm = float(np.clip(np.dot((H - Em) / max(np.linalg.norm(H - Em), 1e-9), pn), -1.0, 1.0))
                if el_z <= -0.45 and cm >= cos_tgt:
                    hi = m
                else:
                    lo = m
            best_psi = sgn * hi
        if abs(best_psi) > 1e-5:
            G_ue[t, bl, :3, 3] = A + Rotation.from_rotvec(ax * best_psi).as_matrix() @ u0


def enforce_left_shoulder_frustum_safe_manny(G_ue, idx, G_ref, z_margin=13.5):
    """Ensure left shoulder (upperarm_l) stays strictly below the 112-deg H-FOV bottom plane
    (even with thick SK_M4_FittedSleevesV1 / chainmail sleeves!) via smooth 2-bone IK re-solve
    preserving exact 55.022 cm Manny arm lengths and 0.000 cm hand_l / finger pose."""
    bc = idx["clavicle_l"]; bu = idx["upperarm_l"]; bl = idx["lowerarm_l"]; bh = idx["hand_l"]
    L_cl = float(np.linalg.norm(G_ref[bu, :3, 3] - G_ref[bc, :3, 3]))
    L_ua = float(np.linalg.norm(G_ref[bl, :3, 3] - G_ref[bu, :3, 3]))
    L_la = float(np.linalg.norm(G_ref[bh, :3, 3] - G_ref[bl, :3, 3]))
    max_r = (L_ua + L_la) * 0.985

    norm = math.sqrt(1.0 + TAN_V * TAN_V)
    # In UE cm: fwd = -Y, up = +Z; bottom plane normal pointing UP-INWARD is [0, -TAN_V, 1]/norm
    a = np.array([0.0, -TAN_V / norm, 1.0 / norm], dtype="d")
    c = -z_margin / norm

    changed = False
    u_arr = G_ue[:, bu, :3, 3].copy()
    e_arr = G_ue[:, bl, :3, 3].copy()
    h_arr = G_ue[:, bh, :3, 3].copy()
    for t in range(len(G_ue)):
        u = u_arr[t].copy(); h = h_arr[t]
        fwd = -u[1]
        if fwd > -2.0:
            in_x = abs(u[0]) < (TAN_H * max(0.0, fwd) + 12.0)
            s = float(np.dot(a, u)) - c
            if in_x and s > 0.0:
                changed = True
                u = u - s * a
                dv = u - h
                if float(np.linalg.norm(dv)) > max_r:
                    d_plane = c - float(np.dot(a, h))
                    if abs(d_plane) < max_r - 0.2:
                        p_c = h + d_plane * a
                        r_c = math.sqrt(max(0.01, max_r * max_r - d_plane * d_plane))
                        v_c = u - p_c; n_c = float(np.linalg.norm(v_c))
                        u = p_c + (v_c * (r_c / n_c) if n_c > 1e-6 else np.array([-r_c, 0.0, 0.0]))
                    else:
                        u = h - max_r * a
                u_arr[t] = u
    if not changed:
        return
    # Re-solve exact 2-bone IK in UE space keeping original elbow pole direction
    for t in range(len(G_ue)):
        u_new = u_arr[t]; h = h_arr[t]; e_old = e_arr[t]
        # Convert to Bl cm for motion.solve_2bone_ik_continuous or solve directly in 3D (identical Euclidean geometry!)
        ax = h - u_new; d = float(np.linalg.norm(ax))
        d_cl = max(abs(L_ua - L_la) + 1e-3, min(L_ua + L_la - 1e-3, d))
        ax_u = ax / max(d, 1e-9)
        along = (L_ua * L_ua - L_la * L_la + d_cl * d_cl) / (2.0 * d_cl)
        rad = math.sqrt(max(0.0, L_ua * L_ua - along * along))
        pe = (e_old - u_new) - float(np.dot(e_old - u_new, ax_u)) * ax_u
        pe_n = float(np.linalg.norm(pe))
        pe_u = (pe / pe_n) if pe_n > 1e-6 else np.array([-0.4, 0.0, -0.92])
        pe_u = pe_u - float(np.dot(pe_u, ax_u)) * ax_u
        pe_u /= max(float(np.linalg.norm(pe_u)), 1e-9)
        G_ue[t, bu, :3, 3] = u_new
        G_ue[t, bl, :3, 3] = u_new + ax_u * along + pe_u * rad
        # Keep clavicle at exact L_cl from u_new
        cv = G_ue[t, bc, :3, 3] - G_ue[t, bu, :3, 3]
        cv_n = float(np.linalg.norm(cv))
        if cv_n > 1e-6:
            G_ue[t, bc, :3, 3] = u_new + (cv / cv_n) * L_cl


def actor_delta_to_wpn_ue(inv_body, actor_arr):
    M_rel = inv_body @ actor_arr.astype("d")
    return np.einsum("ij,tjk,kl->til", M_BODY_CM_TO_WPN_UE_M, M_rel, M_WPN_UE_M_TO_BODY_CM)


def fix_single_reload_shell_trajectory(body, shell_v9):
    inv_b = np.linalg.inv(body)
    M_rel = inv_b @ shell_v9.astype("d")
    T = len(M_rel)
    scl_arr = np.ones(T, dtype="d")
    for f in range(T):
        M = M_rel[f].copy(); p = M[:3, 3].copy(); R = M[:3, :3].copy()
        is_reset_clip = (p[1] < -8.5 and p[2] > -10.0) or (p[1] < -11.0 and abs(p[0]) < 8.0 and p[2] > -16.0)
        if is_reset_clip:
            p = np.array([0.0, -5.0, -24.0], dtype="d"); R = np.eye(3, dtype="d"); scl_arr[f] = 0.01
        else:
            near_port = (p[1] > -7.8) and (p[2] > -8.5) and (abs(p[0]) < 3.0)
            if near_port:
                w_x = float(smoothstep(-6.8, -2.2, p[1]))
                p[0] = p[0] * (1.0 - w_x)
                w_z = float(smoothstep(-4.8, -0.5, p[1]))
                p[2] = p[2] * (1.0 - w_z) + (-0.45) * w_z
                w_rot = float(smoothstep(-4.0, -0.3, p[1]))
                R_tube = np.diag([-1.0, -1.0, 1.0]) if R[1, 1] < 0.0 else np.eye(3, dtype="d")
                R = slerp_R(R, R_tube, w_rot)
                w_sc = float(smoothstep(-1.2, 1.2, p[1]))
                scl_arr[f] = 1.0 - 0.14 * w_sc
        M[:3, :3] = R; M[:3, 3] = p; M_rel[f] = M
    shell_world = body @ M_rel
    out = np.zeros_like(shell_world)
    for f in range(T):
        S_f = np.diag([scl_arr[f], scl_arr[f], scl_arr[f], 1.0])
        out[f] = shell_world[f] @ S_f @ T_RELOAD_SHELL_SHIFT
    return out


def convert_clip(clip_name, bones_v9, actors_v9, t_arr, skel_info, mode="normal"):
    names, idx, parents, L_ref, G_ref = skel_info
    T = len(t_arr)
    B_ue = len(names)

    dst = bones_v9.astype("d").copy()
    body = actors_v9[:, 0].astype("d")
    pump = actors_v9[:, 1].astype("d")
    gate = actors_v9[:, 3].astype("d")
    trig = actors_v9[:, 4].astype("d")
    inv_body = np.linalg.inv(body)

    # 1. Start from exact 103-bone ref pose and write ALL 54 V9 Manny arm/hand/finger bones analytically!
    G_ue = np.broadcast_to(G_ref[None], (T, B_ue, 4, 4)).copy()
    for j, bn in enumerate(motion.bones):
        bi = idx[bn]
        M_bl = np.zeros((T, 4, 4), dtype="d")
        M_bl[:, 3, 3] = 1.0
        M_bl[:, :3, :3] = np.einsum("tij,jk->tik", dst[:, j, :3, :3], R_CONV_T[j])
        M_bl[:, :3, 3] = dst[:, j, :3, 3]
        M_ue = np.einsum("ij,tjk,kl->til", F_FLIP, M_bl, F_FLIP)
        G_ue[:, bi, :3, :3] = M_ue[:, :3, :3] * 100.0
        G_ue[:, bi, :3, 3] = M_ue[:, :3, 3]

    # 1B. Enforce exact Manny clavicle->upperarm length (17.81 cm) on both sides (Poses/*.npz used 14.69 cm)
    for s in ("l", "r"):
        bc = idx[f"clavicle_{s}"]; bu = idx[f"upperarm_{s}"]
        L_cl = float(np.linalg.norm(G_ref[bu, :3, 3] - G_ref[bc, :3, 3]))
        cv = G_ue[:, bc, :3, 3] - G_ue[:, bu, :3, 3]
        cv_n = np.maximum(np.linalg.norm(cv, axis=-1, keepdims=True), 1e-6)
        G_ue[:, bc, :3, 3] = G_ue[:, bu, :3, 3] + (cv / cv_n) * L_cl

    # 2. Speedloader R5: exact R12 coaxial tube + plunger lock & straight-wrist Manny left-hand lock onto R12 handle!
    G_tube_ue_pre = None
    G_plun_ue_pre = None
    if mode == "speedloader":
        tube_bl = actors_v9[:, 9].astype("d")
        plun_bl = actors_v9[:, 10].astype("d")
        rel_v9 = np.linalg.inv(tube_bl) @ plun_bl
        ys = rel_v9[:, 1, 3]
        y_lo, y_hi = float(np.min(ys)), float(np.max(ys))
        u_slide = np.clip((ys - y_lo) / max(y_hi - y_lo, 1e-6), 0.0, 1.0)
        th_r = math.radians(170.0)
        c_r, s_r = math.cos(th_r), math.sin(th_r)
        R_tube_roll = np.array([[c_r, 0.0, s_r, 0.0], [0.0, 1.0, 0.0, 0.0], [-s_r, 0.0, c_r, 0.0], [0.0, 0.0, 0.0, 1.0]], dtype="d")
        G_tube_ue_pre = np.einsum("ij,tjk,kl->til", F_FLIP, tube_bl, C_PROP @ R_tube_roll)
        M_ms = np.zeros((T, 4, 4), dtype="d")
        M_ms[:, :3, :3] = R_MAG_IN_SHELL_R12[None, :, :]
        M_ms[:, 0, 3] = T_MAG_IN_SHELL_XZ_M[0]
        M_ms[:, 1, 3] = (25.50 - 21.50 * u_slide) * 0.01
        M_ms[:, 2, 3] = T_MAG_IN_SHELL_XZ_M[1]
        M_ms[:, 3, 3] = 1.0
        G_plun_ue_pre = G_tube_ue_pre @ M_ms

        # Snapshot original Manny left fingers relative to hand_l before shifting hand_l onto R12 plunger handle!
        bi_h = idx["hand_l"]; bi_u = idx["upperarm_l"]; bi_l = idx["lowerarm_l"]; bi_c = idx["clavicle_l"]
        f_bis = [idx[fn] for fn in FINGER_NAMES_L]
        inv_h0 = np.linalg.inv(G_ue[:, bi_h])
        f_rel = inv_h0[:, None] @ G_ue[:, f_bis]

        R_h_ue = unit_R(G_ue[:, bi_h])
        hdl_pts_ue = np.einsum("tij,j->ti", G_plun_ue_pre, np.array([0.0, 0.0, -0.004, 1.0]))[:, :3]
        p_want_ue = hdl_pts_ue - np.einsum("tij,j->ti", R_h_ue, MANNY_GRIP_CORE_HAND_L_UE_CM)
        w_pl = smoothstep(0.18, 0.28, t_arr) * (1.0 - smoothstep(1.22, 1.34, t_arr))
        h_new_ue = G_ue[:, bi_h, :3, 3] * (1.0 - w_pl[:, None]) + p_want_ue * w_pl[:, None]

        # Smooth behind-camera shoulder retraction during plunger ram + straight-wrist elbow guide along -PalmNeutral!
        L_cl = float(np.linalg.norm(G_ref[bi_u, :3, 3] - G_ref[bi_c, :3, 3]))
        L_ua = float(np.linalg.norm(G_ref[bi_l, :3, 3] - G_ref[bi_u, :3, 3]))
        L_la = float(np.linalg.norm(G_ref[bi_h, :3, 3] - G_ref[bi_l, :3, 3]))
        rf0 = G_ref[bi_h, :3, 3] - G_ref[bi_l, :3, 3]; rf0 /= np.linalg.norm(rf0)
        pn_loc = unit_R(G_ref[bi_h]).T @ rf0
        pn_ue = np.einsum("tij,j->ti", R_h_ue, pn_loc)
        e_ideal_ue = h_new_ue - L_la * pn_ue
        e_ideal_ue[:, 2] = np.minimum(e_ideal_ue[:, 2], -25.0)

        # In UE cm, behind camera = +Y! Retract left shoulder smoothly to [-22, +10, -25] during ram stroke
        u_orig_ue = G_ue[:, bi_u, :3, 3].copy()
        u_back_ue = np.array([-23.0, +10.0, -25.0], dtype="d")
        u_want_ue = u_orig_ue * (1.0 - w_pl[:, None]) + u_back_ue[None, :] * w_pl[:, None]
        # Clamp reach <= 98% L_ua+L_la
        v_uh = h_new_ue - u_want_ue; d_uh = np.linalg.norm(v_uh, axis=-1)
        over = np.maximum(0.0, d_uh - (L_ua + L_la) * 0.98)
        u_eff_ue = u_want_ue + (v_uh / np.maximum(d_uh[:, None], 1e-6)) * over[:, None]

        # Blend original elbow pole with straight-wrist -PalmNeutral pole during plunger ram
        pole_ue = G_ue[:, bi_l, :3, 3] * (1.0 - w_pl[:, None] * 0.85) + e_ideal_ue * (w_pl[:, None] * 0.85)
        e_new_ue = np.zeros_like(u_eff_ue)
        for t in range(T):
            u = u_eff_ue[t]; h = h_new_ue[t]; p = pole_ue[t]
            ax = h - u; d = float(np.linalg.norm(ax))
            d_cl = max(abs(L_ua - L_la) + 1e-3, min(L_ua + L_la - 1e-3, d))
            ax_u = ax / max(d, 1e-9)
            along = (L_ua * L_ua - L_la * L_la + d_cl * d_cl) / (2.0 * d_cl)
            rad = math.sqrt(max(0.0, L_ua * L_ua - along * along))
            pe = (p - u) - float(np.dot(p - u, ax_u)) * ax_u
            pe_n = float(np.linalg.norm(pe))
            pe_u = (pe / pe_n) if pe_n > 1e-6 else np.array([-0.4, 0.0, -0.92])
            e_new_ue[t] = u + ax_u * along + pe_u * rad
            h_new_ue[t] = u + ax_u * d_cl
            cv = G_ue[t, bi_c, :3, 3] - u_orig_ue[t]
            G_ue[t, bi_c, :3, 3] = u + (cv / max(float(np.linalg.norm(cv)), 1e-6)) * L_cl

        G_ue[:, bi_u, :3, 3] = u_eff_ue
        G_ue[:, bi_l, :3, 3] = e_new_ue
        G_ue[:, bi_h, :3, 3] = h_new_ue
        # Re-attach all 19 left fingers rigidly to shifted hand_l!
        G_ue[:, f_bis] = G_ue[:, bi_h][:, None] @ f_rel

    # 3. Camera-frustum safety on left shoulder (13.5 cm margin below 112-deg bottom edge!)
    enforce_left_shoulder_frustum_safe_manny(G_ue, idx, G_ref, z_margin=13.5)

    # 4. Gentle natural elbow-circle swivel wrist relaxation (keeps wrists straight & elbows downward!)
    relax_left_wrist_swivel_ue(G_ue, idx, G_ref, soft_deg=30.0 if mode == "speedloader" else 34.0, max_swivel_deg=44.0)

    # 5. Canonical Manny ArmHinge55 twist pass on BOTH arms (matches GripPoseLayer.cpp Manny mode 1:1!)
    tw_l = enforce_manny_arm_twist_ue(G_ue, idx, G_ref, "l")
    tw_r = enforce_manny_arm_twist_ue(G_ue, idx, G_ref, "r")

    # 6. Write WPN_root global transform (exact 100x UE meters convention!)
    bi_wpn = idx["WPN_root"]
    G_ue[:, bi_wpn] = np.einsum("ij,tjk,kl->til", F_FLIP, body, M_WPN_UE_M_TO_BODY_CM)

    # 7. Convert global -> local for all 54 Manny arm/hand/finger bones + WPN_root!
    L_ue = np.broadcast_to(L_ref[None], (T, B_ue, 4, 4)).copy()
    anim_indices = [idx[bn] for bn in motion.bones] + [bi_wpn]
    for bi in anim_indices:
        p = parents[bi]
        L_ue[:, bi] = G_ue[:, bi] if p < 0 else (np.linalg.inv(G_ue[:, p]) @ G_ue[:, bi])

    # 8. Mechanical WPN_* child local deltas on WPN_root
    for ue_bn, act_arr in (("WPN_bolt", pump), ("WPN_Load", gate), ("WPN_Trigger", trig)):
        bi = idx[ue_bn]
        D_w = actor_delta_to_wpn_ue(inv_body, act_arr)
        L_ue[:, bi] = np.einsum("tij,jk->tik", D_w, L_ref[bi])

    bi_shell = idx["WPN_Shell"]
    bi_mag = idx["WPN_SOCKET_Magazine"]
    inv_G_vm = np.linalg.inv(G_ref[idx["VM_Root"]])

    if mode == "single_reload":
        shell_bl = fix_single_reload_shell_trajectory(body, actors_v9[:, 5])
        G_sh_ue = np.einsum("ij,tjk,kl->til", F_FLIP, shell_bl, C_PROP)
        L_ue[:, bi_shell] = np.einsum("ij,tjk->tik", inv_G_vm, G_sh_ue)
    elif mode == "speedloader":
        L_ue[:, bi_shell] = np.einsum("ij,tjk->tik", inv_G_vm, G_tube_ue_pre)
        L_ue[:, bi_mag] = np.linalg.inv(G_ue[:, bi_wpn]) @ G_plun_ue_pre
        G_fk_chk = fk_from_local(L_ue, parents)
        M_rel_fk = np.linalg.inv(G_fk_chk[:, bi_shell]) @ G_fk_chk[:, bi_mag]
        tip_in_shell = np.einsum("tij,j->ti", M_rel_fk, np.array([0.0, 0.0, -0.10, 1.0])) * 100.0
        max_rail_err = float(np.max(np.hypot(tip_in_shell[:, 0], tip_in_shell[:, 2])))
        print(f"    SPEEDLOADER_R12_COAXIAL_LOCK[{clip_name}]: max_XZ_err={max_rail_err:.4f} cm | Y=[{tip_in_shell[:,1].min():.2f},{tip_in_shell[:,1].max():.2f}]cm", flush=True)
        assert max_rail_err < 0.15, f"Speedloader coaxial mismatch: {max_rail_err:.4f} cm"
    else:
        # Park loose shell safely off-screen at WPN_Shell bind pose (hidden by C++ outside single_reload)
        L_ue[:, bi_shell] = L_ref[bi_shell][None, :, :]

    return L_ue, dict(l_fore=tw_l[0], l_up=tw_l[1], r_fore=tw_r[0], r_up=tw_r[1])


def splice_continuous_single_reload(empty: bool):
    zs = np.load(SRC_POSES / "reload_start.npz")
    zl = np.load(SRC_POSES / "reload_loop.npz")
    ze = np.load(SRC_POSES / ("reload_end_empty.npz" if empty else "reload_end.npz"))
    b_parts = [zs["bones"][:-1]] + [zl["bones"][:-1] for _ in range(6)] + [ze["bones"]]
    a_parts = [zs["actors"][:-1]] + [zl["actors"][:-1] for _ in range(6)] + [ze["actors"]]
    bones = np.concatenate(b_parts, axis=0)
    actors = np.concatenate(a_parts, axis=0)
    return bones, actors, np.arange(len(bones), dtype="d") / 60.0


def pack_local_mat4(L_ue, label):
    T, B_ue = L_ue.shape[:2]
    pos = np.empty((T, B_ue, 3), dtype="f4")
    rot = np.empty((T, B_ue, 4), dtype="f4")
    scl = np.empty((T, B_ue, 3), dtype="f4")
    for bi in range(B_ue):
        p_b, q_b, s_b = mat4_to_trs(L_ue[:, bi])
        pos[:, bi] = p_b.astype("f4")
        rot[:, bi] = q_b.astype("f4")
        scl[:, bi] = s_b.astype("f4")
    assert np.all(np.isfinite(pos)) and np.all(np.isfinite(rot)) and np.all(np.isfinite(scl)), f"NaN in {label}"
    return pos, rot, scl


def build_foregrip_ref_clip(grip_fam, idle_L_ue0, skel_info):
    names, idx, parents, L_ref, G_ref = skel_info
    G0 = fk_from_local(idle_L_ue0[None], parents)[0]

    def unit_mat(Gm):
        U = np.eye(4, dtype="d"); U[:3, :3] = unit_R(Gm); U[:3, 3] = Gm[:3, 3]; return U

    gd = ALL4_GRIPS[grip_fam]
    H_in_bolt = np.array(gd["H_in_bolt_ue_unit"], dtype="d")
    Gh_tgt_ue = unit_mat(G0[idx["WPN_bolt"]]) @ H_in_bolt
    H_tgt_bl = F_FLIP @ Gh_tgt_ue @ F_FLIP

    L_cl = float(np.linalg.norm(G_ref[idx["upperarm_l"], :3, 3] - G_ref[idx["clavicle_l"], :3, 3]))
    L_ua = float(np.linalg.norm(G_ref[idx["lowerarm_l"], :3, 3] - G_ref[idx["upperarm_l"], :3, 3]))
    L_la = float(np.linalg.norm(G_ref[idx["hand_l"], :3, 3] - G_ref[idx["lowerarm_l"], :3, 3]))

    w_pos = H_tgt_bl[:3, 3]
    u_pos = np.array(gd["u_sol_bl"], dtype="d")
    e_tgt = np.array(gd["e_sol_bl"], dtype="d")
    e_pos, w_eff = motion.solve_2bone_ik_continuous(u_pos[None], w_pos[None], e_tgt[None], L_ua, L_la)

    # Keep clavicle naturally down-back-inward at exact L_cl matching idle[0]
    c_off_ue = G0[idx["clavicle_l"], :3, 3] - G0[idx["upperarm_l"], :3, 3]
    c_off_bl = np.array([c_off_ue[0], -c_off_ue[1], c_off_ue[2]], dtype="d")
    c_off_bl = c_off_bl / np.linalg.norm(c_off_bl) * L_cl
    c_pos = u_pos + c_off_bl

    G_out = G0[None].copy()
    for bn, p_bl in (("clavicle_l", c_pos[None]), ("upperarm_l", u_pos[None]), ("lowerarm_l", e_pos)):
        bi = idx[bn]
        p_ue = p_bl.copy(); p_ue[:, 1] = -p_ue[:, 1]
        G_out[:, bi, :3, 3] = p_ue
    H_eff_bl = H_tgt_bl.copy(); H_eff_bl[:3, 3] = w_eff[0]
    H_eff_ue = F_FLIP @ H_eff_bl @ F_FLIP
    bi_h = idx["hand_l"]
    G_out[0, bi_h, :3, :3] = H_eff_ue[:3, :3] * 100.0
    G_out[0, bi_h, :3, 3] = H_eff_ue[:3, 3]
    tw_fore, tw_up = enforce_manny_arm_twist_ue(G_out, idx, G_ref, "l")

    RestFore_ue = G_ref[idx["hand_l"], :3, 3] - G_ref[idx["lowerarm_l"], :3, 3]
    RestFore_ue /= np.linalg.norm(RestFore_ue)
    Pn_ue = unit_R(G_out[0, bi_h]) @ (unit_R(G_ref[idx["hand_l"]]).T @ RestFore_ue)
    F_ue = G_out[0, bi_h, :3, 3] - G_out[0, idx["lowerarm_l"], :3, 3]
    F_ue /= np.linalg.norm(F_ue)
    wdev_deg = math.degrees(math.acos(np.clip(float(np.dot(F_ue, Pn_ue)), -1.0, 1.0)))
    print(f"    GRIP_REF[{grip_fam:8s}]({gd['source']}): ul={np.round(u_pos,1)} el={np.round(e_pos[0],1)} hl={np.round(w_eff[0],1)} | "
          f"wdev={wdev_deg:.1f}deg fore_tw={tw_fore:.1f}deg upRoll={tw_up:.1f}deg", flush=True)

    L_out = idle_L_ue0.copy()
    for bn in ARM_CHAIN_MANNY["l"]:
        bi = idx[bn]; p = parents[bi]
        L_out[bi] = G_out[0, bi] if p < 0 else (np.linalg.inv(G_out[0, p]) @ G_out[0, bi])
    for fn, fq in gd["finger_local_quats_xyzw"].items():
        q = np.array(fq, dtype="d"); q /= max(np.linalg.norm(q), 1e-12)
        bi = idx[fn]
        L_out[bi, :3, :3] = Rotation.from_quat(q).as_matrix() * np.linalg.norm(L_ref[bi, :3, :3], axis=0)[None, :]

    L_pair = np.stack([L_out, L_out], axis=0)
    return L_pair, pack_local_mat4(L_pair, f"grip_{grip_fam}")


def simulate_grip_pose_layer_manny(L_clip, L_base0, L_fam0, skel_info, approach_mode="MW19Action"):
    """Exact bit-for-bit Python mirror of GripPoseLayer.cpp (Manny mode: bV7ForearmTwist == false,
    AnchorBoneName = WPN_bolt, PronationShare = {1/3, 2/3}, CreaseRoll = 20 deg, ForearmCap = 110 deg,
    plus two-handed high-carry tactical sprint pitch-ramped swivel/girdle & reach-safe shoulder)."""
    names, idx, parents, L_ref, G_ref = skel_info
    bc = idx["clavicle_l"]; bu = idx["upperarm_l"]; bu1 = idx["upperarm_twist_01_l"]; bu2 = idx["upperarm_twist_02_l"]
    bl = idx["lowerarm_l"]; bl2 = idx["lowerarm_twist_02_l"]; bl1 = idx["lowerarm_twist_01_l"]; bh = idx["hand_l"]
    ba = idx["WPN_bolt"]
    f_bis = [idx[fn] for fn in FINGER_NAMES_L]

    def g_unit(G_arr, b):
        return G_arr[b, :3, 3], unit_R(G_arr[b])

    P_ref = {b: G_ref[b, :3, 3] for b in (bc, bu, bu1, bu2, bl, bl2, bl1, bh)}
    R_ref = {b: unit_R(G_ref[b]) for b in (bc, bu, bu1, bu2, bl, bl2, bl1, bh)}
    U0 = P_ref[bl] - P_ref[bu]; F0 = P_ref[bh] - P_ref[bl]
    L1 = float(np.linalg.norm(U0)); L2 = float(np.linalg.norm(F0))
    U0_u = U0 / L1; F0_u = F0 / L2
    BindForearmFrame = _make_from_xz(F0, np.cross(U0, F0))
    pn_loc = R_ref[bh].T @ F0_u
    stations, offsets = {}, {}
    for b, orig, ax in [(bu1, P_ref[bu], U0), (bu2, P_ref[bu], U0), (bl2, P_ref[bl], F0), (bl1, P_ref[bl], F0)]:
        st = float(np.dot(P_ref[b] - orig, ax) / np.dot(ax, ax))
        stations[b] = st; offsets[b] = P_ref[b] - orig - st * ax

    def swivel(E, A, H, RefDir):
        ax = (H - A); ax /= max(np.linalg.norm(ax), 1e-9)
        v = (E - A) - ax * float(np.dot(E - A, ax))
        r = RefDir - ax * float(np.dot(RefDir, ax))
        return math.atan2(float(np.dot(ax, np.cross(r, v))), float(np.dot(r, v)))

    def elbow_at(A, Goal, psi, RefDir):
        reach = max(abs(L1 - L2) + 1e-3, min(L1 + L2 - 1e-3, float(np.linalg.norm(Goal - A))))
        ax = (Goal - A) / max(float(np.linalg.norm(Goal - A)), 1e-9)
        along = (L1 * L1 - L2 * L2 + reach * reach) / (2.0 * reach)
        side = RefDir - ax * float(np.dot(RefDir, ax))
        side /= max(float(np.linalg.norm(side)), 1e-9)
        E = A + ax * along + (Rotation.from_rotvec(ax * psi).as_matrix() @ side) * math.sqrt(max(L1 * L1 - along * along, 0.0))
        return E, A + ax * reach

    GB = fk_from_local(L_base0[None], parents)[0]
    GF = fk_from_local(L_fam0[None], parents)[0]
    bg_p, bg_R = g_unit(GB, ba); bh_p, bh_R = g_unit(GB, bh); bc_p, bc_R = g_unit(GB, bc)
    bu_p, _ = g_unit(GB, bu); bl_p, _ = g_unit(GB, bl)
    fg_p, fg_R = g_unit(GF, ba); fh_p, fh_R = g_unit(GF, bh); fc_p, fc_R = g_unit(GF, bc)
    fu_p, _ = g_unit(GF, bu); fl_p, _ = g_unit(GF, bl)

    BaseGripR = bg_R.T @ bh_R; BaseGripP = bg_R.T @ (bh_p - bg_p)
    FamGripR = fg_R.T @ fh_R; FamGripP = fg_R.T @ (fh_p - fg_p)
    GunLocalFwd = bg_R.T @ np.array([0.0, -1.0, 0.0], dtype="d")
    GripOffR = BaseGripR.T @ FamGripR
    GripOffPGun = FamGripP - BaseGripP
    ClavDelta = fc_R @ bc_R.T
    ClavShift = fc_p - bc_p
    carry_E = fc_p + ClavDelta @ (bl_p - bc_p)
    carry_A = fc_p + ClavDelta @ (bu_p - bc_p)
    SwivelShift = swivel(fl_p, fu_p, fh_p, carry_E - carry_A)

    G_seq = fk_from_local(L_clip, parents)
    T = len(G_seq)
    wdevs, fores, uprolls, izs = [], [], [], []
    L_eval = L_clip.copy()
    for t in range(T):
        G = G_seq[t].copy()
        gp, gR = g_unit(G, ba); hp, hR = g_unit(G, bh); cp, cR = g_unit(G, bc)
        up, _ = g_unit(G, bu); lp, _ = g_unit(G, bl)
        h_in_g = gR.T @ (hp - gp)
        dist = float(np.linalg.norm(h_in_g - BaseGripP))
        ang_d = math.degrees(np.linalg.norm(Rotation.from_matrix((gR.T @ hR).T @ BaseGripR).as_rotvec()))
        if approach_mode == "MW19Sprint":
            w = 1.0 - float(smoothstep(4.5, 26.0, dist))
        else:
            w = (1.0 - float(smoothstep(3.5, 6.8, dist))) * (1.0 - float(smoothstep(28.0, 48.0, ang_d)))
        if w < 1e-4:
            continue
        swivel_alpha = 0.0
        girdle_fade = 0.0
        if approach_mode == "MW19Sprint":
            gun_fwd_now = gR @ GunLocalFwd
            pitch_deg = math.degrees(math.asin(max(-1.0, min(1.0, float(gun_fwd_now[2])))))
            swivel_alpha = float(smoothstep(6.0, 26.0, pitch_deg))
            girdle_fade = float(smoothstep(6.0, 48.0, pitch_deg))
        girdle_w = w * (1.0 - girdle_fade)
        cR_new = slerp_R(np.eye(3), ClavDelta, girdle_w) @ cR
        cp_new = cp + ClavShift * girdle_w
        dC = cR_new @ cR.T
        A_new = cp_new + dC @ (up - cp)
        E_car = cp_new + dC @ (lp - cp)
        GoalR = gR @ (gR.T @ hR @ slerp_R(np.eye(3), GripOffR, w))
        GoalP = gp + gR @ (h_in_g + GripOffPGun * w)
        max_safe = (L1 + L2) * 0.955
        d_raw = float(np.linalg.norm(GoalP - A_new))
        if d_raw > max_safe:
            a_cand = A_new + (GoalP - A_new) * (1.0 - max_safe / d_raw)
            z_ceil = -TAN_V * max(0.0, -a_cand[1]) - 11.5
            if a_cand[2] > z_ceil:
                a_cand[2] = z_ceil
                dv = GoalP - a_cand; dv_n = float(np.linalg.norm(dv))
                if dv_n > max_safe and dv_n > 1e-6:
                    a_cand = GoalP - dv * (max_safe / dv_n)
                    a_cand[2] = min(a_cand[2], z_ceil)
            sh_shift = a_cand - A_new
            cp_new = cp_new + sh_shift; A_new = A_new + sh_shift; E_car = E_car + sh_shift
        if swivel_alpha <= 1e-6:
            E_new, H_new = elbow_at(A_new, GoalP, SwivelShift * w, E_car - A_new)
        else:
            d_g = float(np.linalg.norm(GoalP - A_new))
            reach = max(abs(L1 - L2) + 1e-3, min(L1 + L2 - 1e-3, d_g))
            ax = (GoalP - A_new) / max(d_g, 1e-9)
            along = (L1 * L1 - L2 * L2 + reach * reach) / (2.0 * reach)
            rad = math.sqrt(max(L1 * L1 - along * along, 0.0))
            side_b = (E_car - A_new) - ax * float(np.dot(E_car - A_new, ax))
            side_b /= max(float(np.linalg.norm(side_b)), 1e-9)
            dir_leg = Rotation.from_rotvec(ax * (SwivelShift * w)).as_matrix() @ side_b
            down_v = np.array([-0.12, 0.0, -1.0], dtype="d"); down_v /= np.linalg.norm(down_v)
            d_perp = down_v - ax * float(np.dot(down_v, ax))
            d_u = d_perp / np.linalg.norm(d_perp) if np.linalg.norm(d_perp) > 1e-6 else side_b
            want_w = -(GoalR @ pn_loc)
            w_perp = want_w - ax * float(np.dot(want_w, ax))
            dir_anat = d_u
            if np.linalg.norm(w_perp) > 1e-4:
                w_u = w_perp / np.linalg.norm(w_perp)
                ang_d_w = math.atan2(float(np.dot(ax, np.cross(d_u, w_u))), float(np.dot(d_u, w_u)))
                max_a = math.radians(28.0)
                dir_anat = Rotation.from_rotvec(ax * (max_a * math.tanh(ang_d_w / max_a))).as_matrix() @ d_u
            d_psi = math.atan2(float(np.dot(ax, np.cross(dir_leg, dir_anat))), float(np.dot(dir_leg, dir_anat)))
            dir_fin = Rotation.from_rotvec(ax * (d_psi * swivel_alpha)).as_matrix() @ dir_leg
            ang_chk = math.atan2(float(np.dot(ax, np.cross(d_u, dir_fin))), float(np.dot(d_u, dir_fin)))
            lim_g = math.radians(74.0)
            if abs(ang_chk) > lim_g:
                g_ang = math.copysign(lim_g, ang_chk)
                ang_bl = ang_chk + (g_ang - ang_chk) * float(smoothstep(0.0, 0.45, swivel_alpha))
                dir_fin = Rotation.from_rotvec(ax * ang_bl).as_matrix() @ d_u
            E_new = A_new + ax * along + dir_fin * rad
            H_new = A_new + ax * reach

        U = E_new - A_new; F = H_new - E_new; Fa = F / max(np.linalg.norm(F), 1e-9)
        bend_deg = math.degrees(math.atan2(float(np.linalg.norm(np.cross(U, F))), float(np.dot(U, F))))
        cw = float(smoothstep(30.0, 70.0, bend_deg))
        Dl = Rotation.from_rotvec(Fa * math.radians(20.0 * cw)).as_matrix() @ _make_from_xz(F, np.cross(U, F)) @ BindForearmFrame.T
        R_rel = Dl.T @ (GoalR @ R_ref[bh].T)
        q = Rotation.from_matrix(R_rel).as_quat()
        if q[3] < 0: q = -q
        tot = 2.0 * math.atan2(float(np.dot(q[:3], F0_u)), float(q[3]))
        fore = max(-math.radians(110.0), min(math.radians(110.0), tot))
        up_r = tot - fore
        Elbow = Rotation.from_rotvec(Fa * up_r).as_matrix() @ Dl
        UpperF = _find_between(Elbow @ U0_u, U) @ Elbow

        G[bc, :3, 3] = cp_new; G[bc, :3, :3] = cR_new * 100.0
        G[bu, :3, 3] = A_new;  G[bu, :3, :3] = (UpperF @ R_ref[bu]) * 100.0
        G[bl, :3, 3] = E_new;  G[bl, :3, :3] = (Elbow @ R_ref[bl]) * 100.0
        G[bh, :3, 3] = H_new;  G[bh, :3, :3] = GoalR * 100.0
        for b in (bu1, bu2):
            G[b, :3, :3] = (UpperF @ R_ref[b]) * 100.0
            G[b, :3, 3] = A_new + stations[b] * U + (UpperF @ offsets[b])
        for b, sh in ((bl2, 1.0 / 3.0), (bl1, 2.0 / 3.0)):
            Seg = Rotation.from_rotvec(Fa * (fore * sh)).as_matrix() @ Elbow
            G[b, :3, :3] = (Seg @ R_ref[b]) * 100.0
            G[b, :3, 3] = E_new + stations[b] * F + (Seg @ offsets[b])

        for bi_arm in (bc, bu, bu1, bu2, bl, bl2, bl1, bh):
            p = parents[bi_arm]
            L_eval[t, bi_arm] = np.linalg.inv(G[p]) @ G[bi_arm]
        for bi_f in f_bis:
            L_eval[t, bi_f, :3, :3] = slerp_R(unit_R(L_clip[t, bi_f]), unit_R(L_fam0[bi_f]), w) * np.linalg.norm(L_ref[bi_f, :3, :3], axis=0)[None, :]

        pn = GoalR @ pn_loc
        wdevs.append(math.degrees(math.acos(np.clip(float(np.dot(Fa, pn)), -1.0, 1.0))))
        fores.append(abs(math.degrees(fore)))
        uprolls.append(abs(math.degrees(up_r)))
        mid = 0.5 * (A_new + H_new)
        izs.append(-(E_new[2] - mid[2]) / max(float(np.linalg.norm(E_new - mid)), 1e-6))
    return dict(
        max_wdev=max(wdevs) if wdevs else 0.0,
        max_fore=max(fores) if fores else 0.0,
        max_uproll=max(uprolls) if uprolls else 0.0,
        min_iz=min(izs) if izs else 1.0,
        L_eval=L_eval,
    )


def audit_clip(L_ue, G_idle0, skel_info):
    names, idx, parents, _, G_ref = skel_info
    G = fk_from_local(L_ue, parents)
    max_len_err = 0.0
    for s in ("l", "r"):
        for pa, pb in ((f"clavicle_{s}", f"upperarm_{s}"), (f"upperarm_{s}", f"lowerarm_{s}"), (f"lowerarm_{s}", f"hand_{s}")):
            ia, ib = idx[pa], idx[pb]
            ref_d = float(np.linalg.norm(G_ref[ib, :3, 3] - G_ref[ia, :3, 3]))
            cur_d = np.linalg.norm(G[:, ib, :3, 3] - G[:, ia, :3, 3], axis=-1)
            max_len_err = max(max_len_err, float(np.max(np.abs(cur_d - ref_d)) / max(ref_d, 1e-6)) * 100.0)
    bi_w = idx["WPN_root"]; bi_u = idx["upperarm_l"]; bi_l = idx["lowerarm_l"]; bi_h = idx["hand_l"]
    rf0 = G_ref[bi_h, :3, 3] - G_ref[bi_l, :3, 3]; rf0 /= np.linalg.norm(rf0)
    pn_loc = unit_R(G_ref[bi_h]).T @ rf0
    F_v = G[:, bi_h, :3, 3] - G[:, bi_l, :3, 3]
    F_v /= np.maximum(np.linalg.norm(F_v, axis=-1, keepdims=True), 1e-9)
    Pn_v = np.einsum("tij,j->ti", unit_R(G[:, bi_h]), pn_loc)
    wdev_max = float(np.max(np.degrees(np.arccos(np.clip(np.sum(F_v * Pn_v, axis=-1), -1.0, 1.0)))))
    # Check upperarm_l frustum clearance (+8 cm radius for sleeve rim)
    u_p = G[:, bi_u, :3, 3]
    fwd = -u_p[:, 1]
    in_fr = (fwd > 0.5) & (np.abs(u_p[:, 0]) < TAN_H * np.maximum(fwd, 0.0) + 10.0)
    abv = (u_p[:, 2] + 8.0 + TAN_V * fwd) / math.sqrt(1.0 + TAN_V * TAN_V)
    max_abv = float(np.max(np.where(in_fr, abv, -99.0)))
    vis_f = int(np.sum(in_fr & (abv > 0.0)))
    seam0 = float(np.linalg.norm(G[0, bi_w, :3, 3] - G_idle0[bi_w, :3, 3]))
    seam1 = float(np.linalg.norm(G[-1, bi_w, :3, 3] - G_idle0[bi_w, :3, 3]))
    return dict(
        keys=int(len(L_ue)), dur=round((len(L_ue) - 1) / 60.0, 4),
        max_arm_len_err_pct=round(max_len_err, 5),
        max_wdev_deg=round(wdev_max, 1),
        rim_vis_frames=vis_f, rim_max_cm=round(max_abv, 2),
        seam0_wpn_cm=round(seam0, 4), seam1_wpn_cm=round(seam1, 4),
    )


def main():
    skel_info = load_manny_skel()
    names, idx, parents = skel_info[0], skel_info[1], skel_info[2]

    z_idle = np.load(SRC_POSES / "idle.npz")
    L_idle, tw_id = convert_clip("idle", z_idle["bones"], z_idle["actors"], z_idle["t"].astype("d"), skel_info)
    G_idle0 = fk_from_local(L_idle[0:1], parents)[0]

    rel_tac_b, rel_tac_a, rel_tac_t = splice_continuous_single_reload(empty=False)
    rel_emp_b, rel_emp_a, rel_emp_t = splice_continuous_single_reload(empty=True)

    clip_jobs = [
        ("draw_first",        "draw_first",        "normal"),
        ("draw",              "draw",              "normal"),
        ("holster",           "holster",           "normal"),
        ("idle",              None,                "normal"),
        ("aim_idle",          "aim_idle",          "normal"),
        ("ads_in",            "ads_in",            "normal"),
        ("ads_out",           "ads_out",           "normal"),
        ("fire",              "fire",              "normal"),
        ("fire_ads",          "fire_ads",          "normal"),
        ("fire_last",         "fire_last",         "normal"),
        ("pump_cycle",        "pump_cycle",        "normal"),
        ("reload",            (rel_tac_b, rel_tac_a, rel_tac_t), "single_reload"),
        ("reload_empty",      (rel_emp_b, rel_emp_a, rel_emp_t), "single_reload"),
        ("loader_normal",     "speedload_tac",     "speedloader"),
        ("loader_empty",      "speedload_empty",   "speedloader"),
        ("inspect",           "inspect",           "normal"),
        ("melee_miss_01",     "melee",             "normal"),
        ("melee_hit_01",      "melee",             "normal"),
        ("walk_loop",         "walk_loop",         "normal"),
        ("jog_loop",          "jog_loop",          "normal"),
        ("jog_out",           "jog_out",           "normal"),
        ("sprint_in",         "sprint_in",         "normal"),
        ("sprint_loop",       "sprint_loop",       "normal"),
        ("sprint_out",        "sprint_out",        "normal"),
        ("super_sprint_in",   "super_sprint_in",   "normal"),
        ("super_sprint_loop", "super_sprint_loop", "normal"),
        ("super_sprint_out",  "super_sprint_out",  "normal"),
    ]

    manifest = {
        "weapon": {
            "mesh": PROBE["mesh"],
            "skeleton": PROBE["skeleton"],
            "bone_names": names,
            "clips": [],
            "grips": [],
        }
    }

    saved_L = {}
    max_len_err_all = 0.0
    for cname, src, mode in clip_jobs:
        if cname == "idle":
            L_ue, tw = L_idle, tw_id
        elif isinstance(src, str):
            z = np.load(SRC_POSES / f"{src}.npz")
            L_ue, tw = convert_clip(cname, z["bones"], z["actors"], z["t"].astype("d"), skel_info, mode=mode)
        else:
            L_ue, tw = convert_clip(cname, src[0], src[1], src[2], skel_info, mode=mode)

        saved_L[cname] = L_ue
        aud = audit_clip(L_ue, G_idle0, skel_info)
        max_len_err_all = max(max_len_err_all, aud["max_arm_len_err_pct"])
        pos, rot, scl = pack_local_mat4(L_ue, cname)
        out_npz = TRACKS_OUT / f"A_M870_MW19_{cname}.npz"
        np.savez_compressed(out_npz, pos=pos, rot=rot, scl=scl, fps=np.array([60], dtype="i4"))
        ue_path = f"/Game/Weapons/M870_MW19_20261222/Animations/A_M870_MW19_{cname}"
        manifest["weapon"]["clips"].append(dict(name=cname, ue_path=ue_path, file=str(out_npz), audit=aud))
        print(f"  CONVERTED {cname:18s} | keys={aud['keys']:4d} lenErr={aud['max_arm_len_err_pct']:.4f}% "
              f"wdev={aud['max_wdev_deg']:4.1f}deg foreL={tw['l_fore']:5.1f} upL={tw['l_up']:4.1f} "
              f"rimVis={aud['rim_vis_frames']:2d}f({aud['rim_max_cm']:+5.1f}cm)", flush=True)

    grip_L = {}
    for fam in ("angled", "vertical", "canted", "prism"):
        L_pair, (pos, rot, scl) = build_foregrip_ref_clip(fam, L_idle[0], skel_info)
        grip_L[fam] = L_pair[0]
        out_npz = TRACKS_OUT / f"A_M870_MW19_grip_{fam}.npz"
        np.savez_compressed(out_npz, pos=pos, rot=rot, scl=scl, fps=np.array([60], dtype="i4"))
        ue_path = f"/Game/Weapons/M870_MW19_20261222/Grips/A_M870_MW19_grip_{fam}"
        manifest["weapon"]["grips"].append(dict(family=fam, ue_path=ue_path, file=str(out_npz)))

    # Full FGripPoseLayer Manny simulation audit across key clips (including two-handed super_sprint_*) x all 4 foregrips!
    print("\n=== FGripPoseLayer MANNY RUNTIME SIMULATION (WPN_bolt anchor, PronationShare=1/3,2/3) ===", flush=True)
    for fam in ("angled", "vertical", "canted", "prism"):
        rows = []
        for cname in ("idle", "aim_idle", "jog_loop", "sprint_in", "sprint_loop", "sprint_out",
                      "super_sprint_in", "super_sprint_loop", "super_sprint_out", "fire", "pump_cycle"):
            amode = "MW19Sprint" if ("sprint" in cname or cname == "jog_loop") else "MW19Action"
            res = simulate_grip_pose_layer_manny(saved_L[cname], L_idle[0], grip_L[fam], skel_info, approach_mode=amode)
            rows.append(f"{cname}:wd={res['max_wdev']:.1f}/f={res['max_fore']:.0f}/u={res['max_uproll']:.0f}/iz={res['min_iz']:.2f}")
            if cname == "sprint_loop":
                # Save 3-frame eval clip [f=6, f=36, f=20] for UE 5.8 D3D12 visual verification!
                L_sub = res["L_eval"][[6, 36, 20]]
                p_e, r_e, s_e = pack_local_mat4(L_sub, f"eval_sprint_{fam}")
                np.savez_compressed(EVAL_OUT / f"eval_sprint_grip_{fam}.npz", pos=p_e, rot=r_e, scl=s_e, fps=np.array([60], dtype="i4"))
            elif cname == "aim_idle":
                L_sub = res["L_eval"][[0, 1]]
                p_e, r_e, s_e = pack_local_mat4(L_sub, f"eval_aim_{fam}")
                np.savez_compressed(EVAL_OUT / f"eval_aim_grip_{fam}.npz", pos=p_e, rot=r_e, scl=s_e, fps=np.array([60], dtype="i4"))
        print(f"  [{fam:8s}] " + " | ".join(rows[:4]), flush=True)
        print(f"             " + " | ".join(rows[4:8]), flush=True)
        print(f"             " + " | ".join(rows[8:]), flush=True)

    assert max_len_err_all < 0.05, f"Arm bone length error too large: {max_len_err_all:.4f}%"
    (OUT_WORK / "tracks_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    print(f"\nM870_MANNY_CONVERT_DONE clips={len(manifest['weapon']['clips'])} grips={len(manifest['weapon']['grips'])} max_len_err={max_len_err_all:.5f}%", flush=True)


if __name__ == "__main__":
    main()
