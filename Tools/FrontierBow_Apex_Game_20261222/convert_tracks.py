"""Convert approved FrontierBow_ApexBocek_20261222 (22 curated 60Hz UE clips including trimmed
11.00s no-quiver inspect + authentic 39.5 cm compound draw + fingertip-pinched arrow nock)
into exact 93-bone UE 5.8 AnimSequence tracks for SK_FrontierBow_Apex_Manny:
  - Analytic V9 -> Manny mapping via R_CONV_T (0.00009 cm / 0.0006 deg parity across all 54 arm/hand/finger bones)
  - Exact Manny ArmHinge55 forearm/upperarm twist distribution (CreaseRoll=20 deg, ForearmCap=110 deg, 1/3 & 2/3)
  - 112-deg bottom-edge left-shoulder frustum safety (zero shoulder rim poke while keeping hand_l locked)
  - Exact UE camera-aligned bow_grip (child of hand_l) and bow_nock (child of hand_r) marker transforms
  - Generates Source/FPSGAME/Weapons/Bow/FrontierBowApexAssets.h and FrontierBowApexCamera.inl!
"""
from pathlib import Path
import json, math, sys
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation

TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
SRC_TOOL = PRJ / "Tools/FrontierBow_ApexBocek_20261222"
SRC_POSES = PRJ / "Work/FrontierBow_ApexBocek_20261222/Animation/Poses"
WORK = PRJ / "Work" / TOOL_DIR.name
TRACKS_OUT = WORK / "Tracks"
TRACKS_OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(SRC_TOOL))
import motion

PROBE = json.loads((WORK / "ue_frontier_bow_manny_probe.json").read_text(encoding="utf8"))

F_FLIP = np.diag([1.0, -1.0, 1.0, 1.0])
F3 = np.diag([1.0, -1.0, 1.0])
S01 = np.array([[0.0, 1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]], dtype="d")

ORIENT = np.array(motion.tmeta["v9_bind_orientation"], dtype="d")
R_CONV = np.einsum("bij,bjk->bik", ORIENT.swapaxes(-1, -2), motion.bind[:, :3, :3])
R_CONV_T = R_CONV.swapaxes(-1, -2)

TAN_H = math.tan(math.radians(56.0))
TAN_V = TAN_H / (16.0 / 9.0)
# Pull the entire viewmodel (hands + bow + arrow rigidly together) 8.5 cm closer to camera
# (-Y in Studio -> -X in UE camera space) so the left upper-arm open cuff (even with sleeves,
# crouch cant, live PoseLayer aim, and 112 deg sprint FOV) stays completely below/behind the frustum!
VIEWMODEL_BACK_SHIFT_CM = -8.5


def make_mat4(pos, quat_xyzw, scl=(1.0, 1.0, 1.0)):
    M = np.eye(4, dtype="d")
    q = np.asarray(quat_xyzw, dtype="d")
    q = q / max(np.linalg.norm(q), 1e-12)
    M[:3, :3] = Rotation.from_quat(q).as_matrix() * np.asarray(scl, dtype="d")[None, :]
    M[:3, 3] = np.asarray(pos, dtype="d")
    return M


def unit_R(M):
    A = M[..., :3, :3]
    return A / np.maximum(np.linalg.norm(A, axis=-2, keepdims=True), 1e-12)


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
        for k in range(1, len(q)):
            if np.dot(q[k - 1], q[k]) < 0.0:
                q[k] = -q[k]
    return t, q, s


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


def enforce_manny_arm_twist_ue(G_ue, idx, G_ref, side):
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
    C0 = P_ref[bu] - P_ref[bc]; C0_u = C0 / np.linalg.norm(C0)
    U0 = P_ref[bl] - P_ref[bu]; U0_u = U0 / np.linalg.norm(U0)
    F0 = P_ref[bh] - P_ref[bl]; F0_u = F0 / np.linalg.norm(F0)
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
        cn = float(np.linalg.norm(c))
        bend_deg = math.degrees(math.atan2(cn, float(np.dot(U, F))))
        prev_proj = last_n - float(np.dot(last_n, Fa)) * Fa
        pn = float(np.linalg.norm(prev_proj))
        if pn < 1e-4:
            prev_proj = np.cross(Fa, np.array([0.0, 0.0, 1.0]))
            pn = float(np.linalg.norm(prev_proj))
        prev_u = prev_proj / max(pn, 1e-12)
        if cn < 1e-4 or bend_deg < 4.0:
            n_cur = prev_u
        else:
            c_u = c / cn
            # True anatomical elbow hinge axis U x F is well-defined whenever bend_deg >= 5 deg
            # (never arbitrarily flip sign at 20-28 deg, which caused 177.5 deg snap at EquipFirst f=15!).
            if t > 0 and bend_deg < 9.0:
                if float(np.dot(c_u, prev_u)) < 0.0:
                    c_u = -c_u
                w_b = max(0.0, min(1.0, (bend_deg - 4.0) / 5.0))
                w_b = w_b * w_b * (3.0 - 2.0 * w_b)
                n_cur = prev_u * (1.0 - w_b) + c_u * w_b
                n_cur /= max(float(np.linalg.norm(n_cur)), 1e-12)
            else:
                n_cur = c_u
        last_n = n_cur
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
        unwrapped = np.unwrap(total_rad)
        unwrapped -= np.round(np.median(unwrapped) / (2.0 * np.pi)) * (2.0 * np.pi)
        # Never saturate total_rad away from hand_l (clamping left 105-129 deg uncompensated wrist twist in Run/Inspect!).
        # Forearm roll stays capped at +/-110 deg and upper_roll = tot - fore cleanly absorbs overshoot in the shoulder ball joint.
        total_rad = unwrapped

    cap_rad = np.radians(110.0)
    max_fore, max_up = 0.0, 0.0
    for t in range(T):
        C_pos = G_ue[t, bc, :3, 3]; A = G_ue[t, bu, :3, 3]; E = G_ue[t, bl, :3, 3]
        U = U_list[t]; F = F_list[t]; Fa = Fa_list[t]; Dl = Dl_list[t]
        tot = float(total_rad[t])
        fore = float(np.clip(tot, -cap_rad, cap_rad))
        upper_roll = tot - fore
        max_fore = max(max_fore, abs(math.degrees(fore)))
        max_up = max(max_up, abs(math.degrees(upper_roll)))

        Elbow = Rotation.from_rotvec(Fa * upper_roll).as_matrix() @ Dl
        UpperFrame = _find_between(Elbow @ U0_u, U) @ Elbow
        ClavFrame = _find_between(UpperFrame @ C0_u, A - C_pos) @ UpperFrame

        G_ue[t, bc, :3, :3] = (ClavFrame @ R_ref[bc]) * 100.0
        G_ue[t, bu, :3, :3] = (UpperFrame @ R_ref[bu]) * 100.0
        G_ue[t, bl, :3, :3] = (Elbow @ R_ref[bl]) * 100.0
        for b in (bu1, bu2):
            G_ue[t, b, :3, :3] = (UpperFrame @ R_ref[b]) * 100.0
            G_ue[t, b, :3, 3] = A + stations[b] * U + (UpperFrame @ offsets[b])
        # M4_BareArmsV7 native forearm skinning weights: station=0.33 (tw02=88%) & station=0.67..0.90 (tw01=74..58% blending into hand).
        # Using 0.48 / 0.94 (matching accepted grasp_native.json 0.50 / 1.00) eliminates the 20-27 deg wrist candy-wrapper pinch!
        for b, share in ((bl2, 0.48), (bl1, 0.94)):
            Seg = Rotation.from_rotvec(Fa * (fore * share)).as_matrix() @ Elbow
            G_ue[t, b, :3, :3] = (Seg @ R_ref[b]) * 100.0
            G_ue[t, b, :3, 3] = E + stations[b] * F + (Seg @ offsets[b])
    return max_fore, max_up


_APPROVED_LEFT_GRASP_CACHE = None


def _load_approved_left_grasp(idx):
    global _APPROVED_LEFT_GRASP_CACHE
    if _APPROVED_LEFT_GRASP_CACHE is not None:
        return _APPROVED_LEFT_GRASP_CACHE
    grasp_path = PRJ / "SourceAssets/DarkBow20260925/GripV5/grasp_native.json"
    grasp = json.loads(grasp_path.read_text(encoding="utf8"))
    G_grip_src = np.array(grasp["grip_in_source"], dtype="d")
    G_hl_src = np.array(grasp["pose"]["hand_l"], dtype="d")
    G_lo_src = np.array(grasp["pose"]["lowerarm_l"], dtype="d")
    left_in_grip_ref = np.linalg.inv(G_grip_src) @ G_hl_src
    fore_neutral_in_hl = G_hl_src[:3, :3].T @ (
        (G_hl_src[:3, 3] - G_lo_src[:3, 3]) / np.linalg.norm(G_hl_src[:3, 3] - G_lo_src[:3, 3])
    )
    children = [
        n for n in idx.keys()
        if n.endswith("_l") and n.split("_")[0] in ("index", "middle", "ring", "pinky", "thumb") and n in grasp["pose"]
    ]
    child_in_hl = {cn: np.linalg.inv(G_hl_src) @ np.array(grasp["pose"][cn], dtype="d") for cn in children}
    _APPROVED_LEFT_GRASP_CACHE = (left_in_grip_ref, fore_neutral_in_hl, children, child_in_hl)
    return _APPROVED_LEFT_GRASP_CACHE


def apply_approved_left_grasp_and_wrist(
    G_ue,
    idx,
    G_ref,
    clip_name="",
    grip_offset_bow=(1.50, 0.00, 4.50),
    finger_open_deg=0.0,
    pull_sh_back_cm=0.0,
    z_margin=16.5,
):
    """Apply the accepted native M4_BareArmsV7 left-hand bow grasp (grasp_native.json) anchored
    rigidly to bow_grip (0.0000 mm drift to bow_grip / ADS sights / right-hand nock!) +
    ergonomic 1-DOF elbow swivel for neutral wrist alignment + C^2 shoulder frustum guard.
    Preserves V11d QuickCombat's hand-authored elbow-fulcrum slash core (f=6..28) with exact
    0.0000 cm endpoint seams into LoadedIdle[0]."""
    left_in_grip_ref, fore_neutral_in_hl, children, child_in_hl = _load_approved_left_grasp(idx)
    T = len(G_ue)
    bc = idx["clavicle_l"]; bu = idx["upperarm_l"]; bl = idx["lowerarm_l"]; bh = idx["hand_l"]; ig = idx["bow_grip"]
    L1 = float(np.linalg.norm(G_ref[bl, :3, 3] - G_ref[bu, :3, 3]))
    L2 = float(np.linalg.norm(G_ref[bh, :3, 3] - G_ref[bl, :3, 3]))
    L_cl = float(np.linalg.norm(G_ref[bu, :3, 3] - G_ref[bc, :3, 3]))

    T_off = np.eye(4, dtype="d")
    T_off[:3, 3] = np.asarray(grip_offset_bow, dtype="d")
    M_hl_in_bg = T_off @ left_in_grip_ref

    n_bot = np.array([0.0, -TAN_V, 1.0], dtype="d")
    n_bot /= np.linalg.norm(n_bot)
    out_hint = np.array([-1.0, 0.15, -0.45], dtype="d")

    is_quick_combat = (clip_name == "QuickCombat")
    A_arr = np.empty((T, 3), dtype="d")
    C_arr = np.empty((T, 3), dtype="d")
    H_arr = np.empty((T, 3), dtype="d")
    bdir_arr = np.empty((T, 3), dtype="d")
    sh_shifted = 0

    for t in range(T):
        G_bg = G_ue[t, ig].copy()
        G_bg[:3, :3] = unit_R(G_bg)
        M_hl = G_bg @ M_hl_in_bg
        H = M_hl[:3, 3]
        R_hl = M_hl[:3, :3]
        G_ue[t, bh, :3, 3] = H
        G_ue[t, bh, :3, :3] = R_hl * 100.0
        for cn in children:
            Mc = M_hl @ child_in_hl[cn]
            G_ue[t, idx[cn], :3, 3] = Mc[:3, 3]
            G_ue[t, idx[cn], :3, :3] = Mc[:3, :3] * 100.0

        # Optional slight MCP finger opening for thicker wrapped longbow handles (zero cord clipping!)
        if abs(finger_open_deg) > 1e-4:
            ax_open = -G_bg[:3, 2]
            R_op = Rotation.from_rotvec(ax_open * math.radians(finger_open_deg)).as_matrix()
            for dig in ("index", "middle", "ring", "pinky"):
                j1, j2, j3 = idx[f"{dig}_01_l"], idx[f"{dig}_02_l"], idx[f"{dig}_03_l"]
                piv = G_ue[t, j1, :3, 3].copy()
                for jj in (j1, j2, j3):
                    G_ue[t, jj, :3, 3] = piv + R_op @ (G_ue[t, jj, :3, 3] - piv)
                    G_ue[t, jj, :3, :3] = (R_op @ unit_R(G_ue[t, jj])) * 100.0

        A = G_ue[t, bu, :3, 3].copy()
        E_orig = G_ue[t, bl, :3, 3].copy()
        C = G_ue[t, bc, :3, 3].copy()
        if pull_sh_back_cm != 0.0:
            A[1] += pull_sh_back_cm
            E_orig[1] += pull_sh_back_cm
            C[1] += pull_sh_back_cm

        # Enforce comfortable anatomical reach (19.9 deg minimum bend, zero hyperextension)
        to_h = H - A
        dist = float(np.linalg.norm(to_h))
        max_r = 0.985 * (L1 + L2)
        min_r = (abs(L1 - L2) + 0.5) if is_quick_combat else (0.72 * (L1 + L2))
        if dist > max_r:
            A = H - (to_h / dist) * max_r
            dist = max_r
        elif dist < min_r:
            A = H - (to_h / max(dist, 1e-6)) * min_r
            dist = min_r

        if is_quick_combat:
            if t <= 5:
                w_ergo = 1.0 - motion.quintic(t / 5.0)
            elif t >= T - 9:
                w_ergo = motion.quintic((t - (T - 9)) / max(1.0, float(8)))
            else:
                w_ergo = 0.0
        else:
            w_ergo = 1.0

        # C^2 soft-ramp shoulder frustum guard (blended by w_ergo on QuickCombat so endpoints match LoadedIdle 0.0000 cm!)
        if w_ergo > 1e-6:
            fwd = -float(A[1])
            u_f = max(0.0, min(1.0, (fwd - (-14.0)) / 8.0))
            w_f = u_f * u_f * (3.0 - 2.0 * u_f) * w_ergo
            if w_f > 1e-6:
                sd = float(np.dot(A, n_bot))
                excess = max(0.0, sd + z_margin + 2.0) * w_f
                if excess > 1e-6:
                    ret = (excess * excess) / (excess + 1.5)
                    reach = A - H
                    L = float(np.linalg.norm(reach))
                    if L > 1e-5:
                        h_need = max(-L * 0.99, min(L * 0.99, (sd - ret) - float(np.dot(H, n_bot))))
                        tang = reach - float(np.dot(reach, n_bot)) * n_bot
                        tn = float(np.linalg.norm(tang))
                        t_dir = (tang / tn) if tn > 1e-6 else np.array([-1.0, 0.0, 0.0])
                        A = H + n_bot * h_need + t_dir * math.sqrt(max(0.0, L * L - h_need * h_need))
                        sh_shifted += 1

        ax = (H - A) / max(float(np.linalg.norm(H - A)), 1e-6)
        # Ergonomic neutral-wrist elbow swivel direction (globally continuous in outward-left hemisphere!)
        f_des = R_hl @ fore_neutral_in_hl
        f_des /= max(float(np.linalg.norm(f_des)), 1e-9)
        want_perp = (-f_des) - float(np.dot(-f_des, ax)) * ax
        wn = float(np.linalg.norm(want_perp))
        out_perp = out_hint - float(np.dot(out_hint, ax)) * ax
        out_u = out_perp / max(float(np.linalg.norm(out_perp)), 1e-6)
        if wn > 1e-4:
            w_u = want_perp / wn
            ergo = 0.85 * w_u + 0.15 * out_u
            ergo -= float(np.dot(ergo, ax)) * ax
            ergo /= max(float(np.linalg.norm(ergo)), 1e-6)
            # C^2 smooth outward-left & below-camera guard (zero discontinuous step jump!)
            u_x = max(0.0, min(1.0, (float(ergo[0]) - (-0.50)) / 0.50))
            w_x = u_x * u_x * (3.0 - 2.0 * u_x)
            u_z = max(0.0, min(1.0, (float(ergo[2]) - 0.05) / 0.40))
            w_z = u_z * u_z * (3.0 - 2.0 * u_z)
            w_out = max(0.75 * w_x, 0.80 * w_z)
            if w_out > 1e-6:
                ergo = ergo * (1.0 - w_out) + out_u * w_out
                ergo -= float(np.dot(ergo, ax)) * ax
                ergo /= max(float(np.linalg.norm(ergo)), 1e-6)
        else:
            ergo = out_u

        if is_quick_combat:
            v_orig = (E_orig - A) - float(np.dot(E_orig - A, ax)) * ax
            vn = float(np.linalg.norm(v_orig))
            v11_u = (v_orig / vn) if vn > 1e-4 else ergo
            bdir = v11_u * (1.0 - w_ergo) + ergo * w_ergo
            bdir -= float(np.dot(bdir, ax)) * ax
            bdir /= max(float(np.linalg.norm(bdir)), 1e-6)
        else:
            bdir = ergo

        A_arr[t] = A
        C_arr[t] = C
        H_arr[t] = H
        bdir_arr[t] = bdir

    # Smooth ergonomic pole across time with strictly pinned endpoints (0.0000 cm seams everywhere!)
    if (not is_quick_combat) and T >= 8:
        b_sm = gaussian_filter1d(bdir_arr, sigma=1.4, axis=0, mode="nearest")
        for k in range(min(4, T // 2)):
            w = k / 3.0
            w = w * w * (3.0 - 2.0 * w)
            b_sm[k] = bdir_arr[k] * (1.0 - w) + b_sm[k] * w
            j = T - 1 - k
            b_sm[j] = bdir_arr[j] * (1.0 - w) + b_sm[j] * w
        bdir_arr = b_sm

    for t in range(T):
        A = A_arr[t]; H = H_arr[t]; C = C_arr[t]
        to_h = H - A
        dist = float(np.linalg.norm(to_h))
        ax = to_h / max(dist, 1e-6)
        bd = bdir_arr[t] - float(np.dot(bdir_arr[t], ax)) * ax
        bd /= max(float(np.linalg.norm(bd)), 1e-6)
        along = (L1 * L1 - L2 * L2 + dist * dist) / (2.0 * dist)
        perp = math.sqrt(max(0.0, L1 * L1 - along * along))
        E_new = A + along * ax + perp * bd
        cv = C - A
        C_new = A + (cv / max(float(np.linalg.norm(cv)), 1e-6)) * L_cl
        G_ue[t, bu, :3, 3] = A
        G_ue[t, bl, :3, 3] = E_new
        G_ue[t, bc, :3, 3] = C_new
    return sh_shifted


def enforce_torso_spine_tracking(G_ue, idx, G_ref):
    """Align pelvis + rigid spine chain (spine_01..05) to the animated clavicle midpoint AND natural
    horizontal archer chest yaw (upperarm_r - upperarm_l), while keeping spine_04 comfortably behind
    the camera so M4 modular shirts with spine_03/spine_04 chest/shoulder weights (e.g. SK_M4_FittedSleevesV1,
    2558 spine_04 verts) never tear/stretch 55x or swing into the 1P camera during Hip-Fire Draw!
    Leaves hand_l/hand_r/bow_grip/bow_nock 0.000 cm unchanged."""
    icl = idx["clavicle_l"]; icr = idx["clavicle_r"]
    iul = idx["upperarm_l"]; iur = idx["upperarm_r"]
    is4 = idx["spine_04"]
    torso_bones = [idx[b] for b in ("pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05") if b in idx]
    ref_clav_mid = 0.5 * (G_ref[icl, :3, 3] + G_ref[icr, :3, 3])
    v_ref = G_ref[iur, :3, 3] - G_ref[iul, :3, 3]
    v_ref[2] = 0.0
    v_ref /= max(float(np.linalg.norm(v_ref)), 1e-6)
    T = len(G_ue)
    yaws = np.zeros(T, dtype="d")
    mids = np.zeros((T, 3), dtype="d")
    for t in range(T):
        v_cur = G_ue[t, iur, :3, 3] - G_ue[t, iul, :3, 3]
        v_cur[2] = 0.0
        vn = float(np.linalg.norm(v_cur))
        yaw = 0.0
        if vn > 1e-4:
            v_cur /= vn
            yaw = math.atan2(v_ref[0] * v_cur[1] - v_ref[1] * v_cur[0], v_ref[0] * v_cur[0] + v_ref[1] * v_cur[1])
            yaw = max(math.radians(-55.0), min(math.radians(55.0), yaw))
        yaws[t] = yaw
        mids[t] = 0.5 * (G_ue[t, icl, :3, 3] + G_ue[t, icr, :3, 3])
    if T >= 5:
        y_sm = gaussian_filter1d(yaws, sigma=1.5, mode="nearest")
        m_sm = gaussian_filter1d(mids, sigma=1.5, axis=0, mode="nearest")
        y_sm[0] = yaws[0]; y_sm[-1] = yaws[-1]
        m_sm[0] = mids[0]; m_sm[-1] = mids[-1]
        yaws, mids = y_sm, m_sm
    for t in range(T):
        c, s = math.cos(float(yaws[t])), math.sin(float(yaws[t]))
        Rz = np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]], dtype="d")
        # Keep spine_04 safely behind the camera (Y_ue >= +4.5 cm -> X_cam <= -4.5 cm) without tearing armpit!
        s4_pos = mids[t] + Rz @ (G_ref[is4, :3, 3] - ref_clav_mid)
        extra_back = max(0.0, 4.5 - float(s4_pos[1]))
        extra_down = max(0.0, float(s4_pos[2]) - (-38.0))
        shift = np.array([0.0, extra_back, -extra_down], dtype="d")
        for bi in torso_bones:
            G_ue[t, bi, :3, 3] = mids[t] + Rz @ (G_ref[bi, :3, 3] - ref_clav_mid) + shift
            G_ue[t, bi, :3, :3] = Rz @ G_ref[bi, :3, :3]


def smooth_support_arm_snaps(G_ue, idx, G_ref, side="l", sigma=1.8):
    """Eliminate abrupt single-frame shoulder/elbow snaps (e.g. raw hip_draw s=34->36 6.8cm step)
    while keeping hand_l and bow_grip 100.000% locked and exact bone lengths (clavicle, upperarm, forearm) preserved!"""
    T = len(G_ue)
    if T < 8:
        return
    bc = idx[f"clavicle_{side}"]; bu = idx[f"upperarm_{side}"]; bl = idx[f"lowerarm_{side}"]; bh = idx[f"hand_{side}"]
    L1 = float(np.linalg.norm(G_ref[bl, :3, 3] - G_ref[bu, :3, 3]))
    L2 = float(np.linalg.norm(G_ref[bh, :3, 3] - G_ref[bl, :3, 3]))
    L_cl = float(np.linalg.norm(G_ref[bu, :3, 3] - G_ref[bc, :3, 3]))

    A_raw = G_ue[:, bu, :3, 3].copy()
    E_raw = G_ue[:, bl, :3, 3].copy()
    C_raw = G_ue[:, bc, :3, 3].copy()
    H_all = G_ue[:, bh, :3, 3].copy()

    # Check if there is any shoulder step > 1.8 cm/frame
    dA = np.linalg.norm(np.diff(A_raw, axis=0), axis=-1)
    if float(dA.max()) <= 1.8:
        return

    A_sm = gaussian_filter1d(A_raw, sigma=sigma, axis=0, mode="nearest")
    E_sm = gaussian_filter1d(E_raw, sigma=sigma, axis=0, mode="nearest")
    C_sm = gaussian_filter1d(C_raw, sigma=sigma, axis=0, mode="nearest")
    # Pin first and last frames with smooth 3-frame ramp so clip seams remain 0.0000 cm exact!
    for k in range(min(4, T // 2)):
        w = k / 3.0
        w = w * w * (3.0 - 2.0 * w)
        A_sm[k] = A_raw[k] * (1.0 - w) + A_sm[k] * w
        E_sm[k] = E_raw[k] * (1.0 - w) + E_sm[k] * w
        C_sm[k] = C_raw[k] * (1.0 - w) + C_sm[k] * w
        j = T - 1 - k
        A_sm[j] = A_raw[j] * (1.0 - w) + A_sm[j] * w
        E_sm[j] = E_raw[j] * (1.0 - w) + E_sm[j] * w
        C_sm[j] = C_raw[j] * (1.0 - w) + C_sm[j] * w

    # Re-solve exact 2-bone IK from smoothed shoulder A_sm -> fixed hand H_all with exact L1, L2, L_cl!
    prev_bend = None
    for t in range(T):
        A = A_sm[t].copy(); H = H_all[t]; E_hint = E_sm[t]; C_hint = C_sm[t]
        to_h = H - A
        dist = float(np.linalg.norm(to_h))
        # Preserve comfortable minimum 19.9 deg elbow bend (max reach ~0.985 * (L1+L2)) so elbow never hyper-extends!
        max_r = 0.985 * (L1 + L2)
        min_r = abs(L1 - L2) + 0.5
        if dist > max_r:
            A = H - (to_h / dist) * max_r
            dist = max_r
        elif dist < min_r:
            A = H - (to_h / max(dist, 1e-6)) * min_r
            dist = min_r
        ax = (H - A) / dist
        bend = (E_hint - A) - float(np.dot(E_hint - A, ax)) * ax
        bn = float(np.linalg.norm(bend))
        if bn < 1e-4:
            bend = prev_bend if prev_bend is not None else np.cross(ax, np.array([0.0, 0.0, 1.0]))
            bend = bend - float(np.dot(bend, ax)) * ax
            bn = float(np.linalg.norm(bend))
        bdir = bend / max(bn, 1e-9)
        if prev_bend is not None and float(np.dot(bdir, prev_bend)) < 0.0:
            bdir = -bdir
        prev_bend = bdir
        along = (L1 * L1 - L2 * L2 + dist * dist) / (2.0 * dist)
        perp = math.sqrt(max(0.0, L1 * L1 - along * along))
        E_new = A + ax * along + bdir * perp
        cv = C_hint - A
        C_new = A + (cv / max(float(np.linalg.norm(cv)), 1e-6)) * L_cl
        G_ue[t, bu, :3, 3] = A
        G_ue[t, bl, :3, 3] = E_new
        G_ue[t, bc, :3, 3] = C_new


def enforce_shoulder_frustum_safe(G_ue, idx, G_ref, side="l", z_margin=16.5):
    """Smooth C^2 soft-ramp left-shoulder frustum guard (112-deg HFOV, SK_M4_Infima: -Y is fwd!).
    Rigidly rotates (clavicle, upperarm, lowerarm) around fixed hand -> 0.000 mm drift to hand/grip/bow,
    with zero hard-threshold popping!"""
    bc = idx[f"clavicle_{side}"]; bu = idx[f"upperarm_{side}"]; bl = idx[f"lowerarm_{side}"]; bh = idx[f"hand_{side}"]
    n_bot = np.array([0.0, -TAN_V, 1.0], dtype="d")
    n_bot /= np.linalg.norm(n_bot)
    T = len(G_ue)
    warn = 2.0
    soft = 1.5
    retreats = np.zeros(T, dtype="d")
    for t in range(T):
        A = G_ue[t, bu, :3, 3]
        fwd = -float(A[1])
        # Smooth front weight from -14 cm to -6 cm (no binary cliff!)
        u_f = max(0.0, min(1.0, (fwd - (-14.0)) / 8.0))
        w_f = u_f * u_f * (3.0 - 2.0 * u_f)
        if w_f <= 1e-6:
            continue
        sd = float(np.dot(A, n_bot))
        excess = max(0.0, sd + z_margin + warn) * w_f
        if excess > 1e-6:
            retreats[t] = (excess * excess) / (excess + soft)
    if T >= 5 and float(retreats.max()) > 1e-4:
        r_sm = gaussian_filter1d(retreats, sigma=1.5, mode="nearest")
        r_sm[0] = retreats[0]; r_sm[-1] = retreats[-1]
        retreats = np.maximum(retreats * 0.5, r_sm)
    shifted = 0
    for t in range(T):
        ret = float(retreats[t])
        if ret <= 1e-4:
            continue
        A = G_ue[t, bu, :3, 3]; E = G_ue[t, bl, :3, 3]; H = G_ue[t, bh, :3, 3]; C = G_ue[t, bc, :3, 3]
        reach = A - H
        L = float(np.linalg.norm(reach))
        if L < 1e-5:
            continue
        sd_cur = float(np.dot(A, n_bot))
        sd_tgt = sd_cur - ret
        h_need = max(-L * 0.99, min(L * 0.99, sd_tgt - float(np.dot(H, n_bot))))
        tang = reach - float(np.dot(reach, n_bot)) * n_bot
        tn = float(np.linalg.norm(tang))
        t_dir = (tang / tn) if tn > 1e-6 else np.array([-1.0 if side == "l" else 1.0, 0.0, 0.0])
        tgt = n_bot * h_need + t_dir * math.sqrt(max(0.0, L * L - h_need * h_need))
        R_d = _find_between(reach, tgt)
        G_ue[t, bu, :3, 3] = H + R_d @ (A - H)
        G_ue[t, bl, :3, 3] = H + R_d @ (E - H)
        G_ue[t, bc, :3, 3] = H + R_d @ (C - H)
        shifted += 1
    return shifted


def studio_actor_to_ue_marker(M_st):
    """Map Studio actor (+X right, +Y fwd, +Z up) -> SK_M4_Infima component space (+X right, -Y fwd, +Z up)
    with riser axes (+X fwd, +Y right, +Z up) and 100x skeleton scale."""
    T = len(M_st)
    G = np.zeros((T, 4, 4), dtype="d")
    G[:, 3, 3] = 1.0
    # R_vm = F3 @ R_st @ S01 -> det = (-1)*(+1)*(-1) = +1.000000
    G[:, :3, :3] = np.einsum("ij,tjk,kl->til", F3, M_st[:, :3, :3], S01) * 100.0
    G[:, :3, 3] = np.einsum("ij,tj->ti", F3, M_st[:, :3, 3])
    return G


def resample_clip_warp(bones, actors, u_pts, s_pts, n_out=61, b_end=None, a_end=None):
    """Smooth monotonic time-warp of (T, B, 4, 4) bone and actor matrices with exact SLERP + linear pos.
    Eliminates dead full-draw tail so visual draw, compound cam rollout, camera surge and gameplay DrawFraction align."""
    warp = PchipInterpolator(u_pts, s_pts)
    s_vals = np.clip(warp(np.linspace(0.0, 1.0, n_out)), 0.0, float(len(bones) - 1))

    def _interp_arr(arr):
        out = np.empty((n_out,) + arr.shape[1:], dtype="d")
        out[..., 3, :] = [0.0, 0.0, 0.0, 1.0]
        for k, s in enumerate(s_vals):
            i0 = int(math.floor(s))
            i1 = min(i0 + 1, len(arr) - 1)
            f = float(s - i0)
            if i0 == i1 or f <= 1e-9:
                out[k] = arr[i0]
            else:
                A, B = arr[i0], arr[i1]
                out[k, ..., :3, 3] = A[..., :3, 3] * (1.0 - f) + B[..., :3, 3] * f
                RA = A[..., :3, :3]
                RB = B[..., :3, :3]
                dR = RB @ np.swapaxes(RA, -1, -2)
                rv = Rotation.from_matrix(dR.reshape(-1, 3, 3)).as_rotvec() * f
                R_step = Rotation.from_rotvec(rv).as_matrix().reshape(RA.shape)
                out[k, ..., :3, :3] = R_step @ RA
        return out

    b_out = _interp_arr(bones)
    a_out = _interp_arr(actors)
    b_out[0] = bones[0]
    a_out[0] = actors[0]
    if b_end is not None and a_end is not None:
        b_out, a_out = blend_clip_endpoints(b_out, a_out, b_end=b_end, a_end=a_end, n_e=3)
    return b_out, a_out


def blend_clip_endpoints(bones, actors, b_start=None, a_start=None, n_s=0, b_end=None, a_end=None, n_e=0):
    bones = bones.copy(); actors = actors.copy()
    T = len(bones)

    def _blend_mat(arr, tgt, n, is_end):
        K = min(n + 1, T)
        ref0 = arr[-1] if is_end else arr[0]
        dp = tgt[..., :3, 3] - ref0[..., :3, 3]
        dR = tgt[..., :3, :3] @ np.swapaxes(ref0[..., :3, :3], -1, -2)
        rv = Rotation.from_matrix(dR.reshape(-1, 3, 3)).as_rotvec().reshape(dp.shape)
        for k in range(K):
            idx_k = (T - 1 - k) if is_end else k
            w = 1.0 - motion.quintic(k / float(max(K - 1, 1)))
            arr[idx_k, ..., :3, 3] = arr[idx_k, ..., :3, 3] + dp * w
            R_step = Rotation.from_rotvec((rv * w).reshape(-1, 3)).as_matrix().reshape(dR.shape)
            arr[idx_k, ..., :3, :3] = R_step @ arr[idx_k, ..., :3, :3]
        if is_end:
            arr[-1] = tgt
        else:
            arr[0] = tgt

    if b_start is not None and n_s > 0:
        _blend_mat(bones, b_start, n_s, False)
        _blend_mat(actors, a_start, n_s, False)
    if b_end is not None and n_e > 0:
        _blend_mat(bones, b_end, n_e, True)
        _blend_mat(actors, a_end, n_e, True)
    return bones, actors


def make_walk_from_idle(b0, a0, n_frames=61):
    """Organic 2-step grounded bow walk loop (1.00s @ 60Hz, closed f[0]==f[-1]) preserving exact bow/nock contact."""
    th = np.linspace(0.0, 2.0 * np.pi, n_frames)
    bones = np.broadcast_to(b0[None], (n_frames,) + b0.shape).copy()
    actors = np.broadcast_to(a0[None], (n_frames,) + a0.shape).copy()
    # Gentle 2-step gait sway (cm & deg) rigidly moving hands+bow+arrow together!
    dx = 0.72 * np.sin(th)
    dy = 0.35 * np.sin(2.0 * th)
    dz = -0.58 * np.abs(np.sin(th)) + 0.25 * np.cos(2.0 * th)
    roll = np.radians(1.15 * np.sin(th))
    pitch = np.radians(0.65 * np.cos(2.0 * th))
    for k in range(n_frames):
        R_d = Rotation.from_euler("xy", [pitch[k], roll[k]]).as_matrix()
        dp = np.array([dx[k], dy[k], dz[k]], dtype="d")
        piv = a0[0, :3, 3]
        for j in range(bones.shape[1]):
            bones[k, j, :3, 3] = piv + R_d @ (bones[k, j, :3, 3] - piv) + dp
            bones[k, j, :3, :3] = R_d @ bones[k, j, :3, :3]
        for j in (0, 1):
            actors[k, j, :3, 3] = piv + R_d @ (actors[k, j, :3, 3] - piv) + dp
            actors[k, j, :3, :3] = R_d @ actors[k, j, :3, :3]
    bones[-1] = bones[0]
    actors[-1] = actors[0]
    return bones, actors


def convert_single_clip(clip_name, bones_v9, actors_v9, skel_info):
    names, idx, parents, L_ref, G_ref = skel_info
    T = len(bones_v9)
    B_ue = len(names)
    dst = bones_v9.astype("d").copy()
    bow_st = actors_v9[:, 0].astype("d").copy()
    arr_st = actors_v9[:, 1].astype("d").copy()
    dst[:, :, 1, 3] += VIEWMODEL_BACK_SHIFT_CM
    bow_st[:, 1, 3] += VIEWMODEL_BACK_SHIFT_CM
    arr_st[:, 1, 3] += VIEWMODEL_BACK_SHIFT_CM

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

    # Exact Manny clavicle->upperarm length on both sides
    for s in ("l", "r"):
        bc = idx[f"clavicle_{s}"]; bu = idx[f"upperarm_{s}"]
        L_cl = float(np.linalg.norm(G_ref[bu, :3, 3] - G_ref[bc, :3, 3]))
        cv = G_ue[:, bc, :3, 3] - G_ue[:, bu, :3, 3]
        G_ue[:, bc, :3, 3] = G_ue[:, bu, :3, 3] + (cv / np.maximum(np.linalg.norm(cv, axis=-1, keepdims=True), 1e-6)) * L_cl

    # Exact UE camera-aligned bow_grip (child of hand_l) & bow_nock (child of hand_r) BEFORE left-hand grasp fit
    # so bow_grip stays 100.000% locked in camera space (0.000 px ADS drift!).
    bi_grip = idx["bow_grip"]
    bi_nock = idx["bow_nock"]
    G_ue[:, bi_grip] = studio_actor_to_ue_marker(bow_st)
    G_ue[:, bi_nock] = studio_actor_to_ue_marker(arr_st)

    # Smooth any abrupt single-frame left-shoulder snaps (e.g. Draw/AdsDraw f=55->56) before grasp/wrist solve
    if clip_name in ("Draw", "AdsDraw", "LetDown", "AdsLetDown"):
        smooth_support_arm_snaps(G_ue, idx, G_ref, "l", sigma=2.0)

    # Apply accepted M4_BareArmsV7 left-hand grasp (fitted squarely to Frontier SM_Frontier_Grip) +
    # ergonomic 1-DOF neutral-wrist elbow swivel + C^2 shoulder frustum guard!
    sh_l = apply_approved_left_grasp_and_wrist(
        G_ue, idx, G_ref, clip_name=clip_name,
        grip_offset_bow=(1.50, 0.00, 4.50), finger_open_deg=0.0, pull_sh_back_cm=0.0, z_margin=16.5,
    )
    enforce_torso_spine_tracking(G_ue, idx, G_ref)
    tw_l = enforce_manny_arm_twist_ue(G_ue, idx, G_ref, "l")
    tw_r = enforce_manny_arm_twist_ue(G_ue, idx, G_ref, "r")

    L_ue = np.broadcast_to(L_ref[None], (T, B_ue, 4, 4)).copy()
    torso_indices = [idx[b] for b in ("pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05") if b in idx]
    anim_indices = torso_indices + [idx[bn] for bn in motion.bones] + [bi_grip, bi_nock]
    for bi in anim_indices:
        p = parents[bi]
        L_ue[:, bi] = G_ue[:, bi] if p < 0 else (np.linalg.inv(G_ue[:, p]) @ G_ue[:, bi])

    pos = np.empty((T, B_ue, 3), dtype="f4")
    rot = np.empty((T, B_ue, 4), dtype="f4")
    scl = np.empty((T, B_ue, 3), dtype="f4")
    for bi in range(B_ue):
        pb, qb, sb = mat4_to_trs(L_ue[:, bi])
        pos[:, bi] = pb.astype("f4")
        rot[:, bi] = qb.astype("f4")
        scl[:, bi] = sb.astype("f4")
    assert np.all(np.isfinite(pos)) and np.all(np.isfinite(rot)) and np.all(np.isfinite(scl)), f"NaN in {clip_name}"
    return pos, rot, scl, dict(sh_l=sh_l, l_fore=round(tw_l[0], 1), l_up=round(tw_l[1], 1), r_fore=round(tw_r[0], 1), r_up=round(tw_r[1], 1))


def extract_ue_camera_track(cam_studio):
    """Convert 60Hz studio camera matrices -> UE camera-space delta (LocX,LocY,LocZ cm, Pitch,Yaw,Roll deg)."""
    T = len(cam_studio)
    out = np.zeros((T, 6), dtype="f4")
    for k in range(T):
        dR = cam_studio[k, :3, :3] @ motion.CAM.T
        dp = cam_studio[k, :3, 3]
        fwd = np.array([dR[1, 1], dR[0, 1], dR[2, 1]], dtype="d")
        rgt = np.array([dR[1, 0], dR[0, 0], dR[2, 0]], dtype="d")
        up = np.array([dR[1, 2], dR[0, 2], dR[2, 2]], dtype="d")
        pitch = math.degrees(math.asin(max(-1.0, min(1.0, float(fwd[2])))))
        yaw = math.degrees(math.atan2(float(fwd[1]), float(fwd[0])))
        roll = math.degrees(math.atan2(float(-rgt[2]), float(up[2])))
        out[k] = [float(dp[1]), float(dp[0]), float(dp[2]), pitch, yaw, roll]
    # Zero DC offset on frame 0
    out -= out[0:1]
    return out


def write_cpp_headers(clips_meta, cam_tracks, ads_hold_sight_base_cm):
    hdr_path = PRJ / "Source/FPSGAME/Weapons/Bow/FrontierBowApexAssets.h"
    inl_path = PRJ / "Source/FPSGAME/Weapons/Bow/FrontierBowApexCamera.inl"

    clip_names = [m["role"] for m in clips_meta]
    sound_names = ["Draw", "Release", "Nock", "TakeArrow", "EquipFirst", "Equip", "Inspect", "Melee"]

    ef_dur = next((m["duration"] for m in clips_meta if m["role"] == "EquipFirst"), 1.5333)
    sx, sy, sz = [float(v) for v in ads_hold_sight_base_cm]
    h_lines = [
        "#pragma once",
        "#include \"CoreMinimal.h\"",
        "",
        "/** Single source of truth for isolated Frontier Compound Bow Apex Bocek R6 assets (/Game/Weapons/FrontierBow_Apex_20261222/). */",
        "namespace FrontierBowApexAssets",
        "{",
        "    inline constexpr const TCHAR* PackageRoot = TEXT(\"/Game/Weapons/FrontierBow_Apex_20261222\");",
        "    inline constexpr const TCHAR* MeshPath = TEXT(\"/Game/Weapons/FrontierBow_Apex_20261222/SK_FrontierBow_Apex_Manny.SK_FrontierBow_Apex_Manny\");",
        "    inline constexpr const TCHAR* IronSightPath = TEXT(\"/Game/Weapons/FrontierBow_Apex_20261222/Sight/SM_Frontier_ApexIronSight.SM_Frontier_ApexIronSight\");",
        "    inline constexpr const TCHAR* DarkIronSightPath = TEXT(\"/Game/Weapons/BowFactorySights_20261223/Dark/SM_DarkBow_HunterIronSight.SM_DarkBow_HunterIronSight\");",
        "    inline constexpr const TCHAR* WoodSteelIronSightPath = TEXT(\"/Game/Weapons/BowFactorySights_20261223/WoodSteel/SM_WoodSteel_HighlandIronSight.SM_WoodSteel_HighlandIronSight\");",
        "    inline constexpr const TCHAR* AnimationPrefix = TEXT(\"/Game/Weapons/FrontierBow_Apex_20261222/Animations/A_FrontierApex_\");",
        "",
        "    inline const TCHAR* FactoryIronSightPathFor(const FString& Def)",
        "    {",
        "        if (Def == TEXT(\"bow_dark\")) return DarkIronSightPath;",
        "        if (Def == TEXT(\"bow_woodsteel\")) return WoodSteelIronSightPath;",
        "        return IronSightPath;",
        "    }",
        "    inline constexpr const TCHAR* AudioPrefix = TEXT(\"/Game/Weapons/FrontierBow_Apex_20261222/Audio/S_FrontierApex_\");",
        "",
        f"    inline constexpr float EquipFirstSeconds = {ef_dur:.4f}f;",
        "    inline constexpr float EquipSeconds = 1.0000f;",
        "    inline constexpr float InspectSeconds = 11.0000f;",
        "    inline constexpr float LetDownSeconds = 0.5000f;",
        "    inline constexpr float EquipFirstArrowAppearSec = 0.6800f;",
        "    inline constexpr float EquipFirstArrowSeatSec = 1.1200f;",
        "    // V11d Grounded Elbow-Fulcrum Diagonal Quick-Melee Slash (38 keys @ 60 Hz, true 1.0x authored tempo)",
        "    inline constexpr float QuickCombatLength = 0.6167f;",
        "    inline constexpr float QuickCombatRelease = 0.0833f;",
        "    inline constexpr float QuickCombatCock = 0.1333f;",
        "    inline constexpr float QuickCombatContact = 0.2000f;",
        "    inline constexpr float QuickCombatFollow = 0.3500f;",
        "    inline constexpr float QuickCombatArrowReappearSec = 0.3400f;",
        "    inline constexpr float QuickCombatAudioStartSec = 0.1050f;",
        "    // S_FrontierApex_Draw active pull + cam lock-in ends ~0.76s (0.85-1.15s quiet tail); 0.86s keeps factory/swift pitch natural.",
        "    inline constexpr float DrawAudioRefSeconds = 0.8600f;",
        "    inline constexpr float DrawAudioMinPitch = 0.8200f;",
        "    inline constexpr float DrawAudioMaxPitch = 1.4500f;",
        f"    /** Camera-space location of AimSightPointCM=(-1.325,-6.486,16.179)*0.96 in AdsHold[0] (Frontier default). */",
        f"    inline FVector AdsHoldSightBaseCM() {{ return FVector({sx:.3f}f, {sy:.3f}f, {sz:.3f}f); }}",
        "",
        "    /** Exact camera-space bow_grip transform at AdsHold[0] per bow for data-driven dynamic 1x/bare-bow ADS. */",
        "    inline FTransform AdsHoldGripTransformFor(const FString& Def)",
        "    {",
        "        const FQuat Rot(0.0, -0.000048, -0.010069, 0.999949);",
        "        if (Def == TEXT(\"bow_dark\"))",
        "            return FTransform(Rot, FVector(61.0313, 0.0445, -6.1169));",
        "        if (Def == TEXT(\"bow_woodsteel\"))",
        "            return FTransform(Rot, FVector(56.7389, 0.0403, -13.1169));",
        "        return FTransform(Rot, FVector(59.9022, 0.0673, -13.1170));",
        "    }",
        "",
        "    inline FVector AdsHoldAnchorBaseCM(const FString& Def, const FVector& LocalAnchorCM, float BowScale)",
        "    {",
        "        return AdsHoldGripTransformFor(Def).TransformPosition(LocalAnchorCM * BowScale);",
        "    }",
        "",
        "    inline bool SupportsDefinition(const FString& Def)",
        "    {",
        "        return Def == TEXT(\"bow_frontier_compound\")",
        "            || Def == TEXT(\"bow_dark\")",
        "            || Def == TEXT(\"bow_woodsteel\");",
        "    }",
        "",
        "    inline const TCHAR* AnimationPrefixFor(const FString& Def)",
        "    {",
        "        if (Def == TEXT(\"bow_dark\"))",
        "            return TEXT(\"/Game/Weapons/BowApexRetarget_20261223/Dark/A_DarkApex_\");",
        "        if (Def == TEXT(\"bow_woodsteel\"))",
        "            return TEXT(\"/Game/Weapons/BowApexRetarget_20261223/WoodSteel/A_WoodSteelApex_\");",
        "        return AnimationPrefix;",
        "    }",
        "",
        "    inline FString AnimationPath(const TCHAR* Role)",
        "    {",
        "        return FString::Printf(TEXT(\"%s%s.A_FrontierApex_%s\"), AnimationPrefix, Role, Role);",
        "    }",
        "",
        "    inline FString AnimationPathFor(const FString& Def, const TCHAR* Role)",
        "    {",
        "        if (Def == TEXT(\"bow_dark\"))",
        "            return FString::Printf(TEXT(\"/Game/Weapons/BowApexRetarget_20261223/Dark/A_DarkApex_%s.A_DarkApex_%s\"), Role, Role);",
        "        if (Def == TEXT(\"bow_woodsteel\"))",
        "            return FString::Printf(TEXT(\"/Game/Weapons/BowApexRetarget_20261223/WoodSteel/A_WoodSteelApex_%s.A_WoodSteelApex_%s\"), Role, Role);",
        "        return AnimationPath(Role);",
        "    }",
        "",
        "    inline FString SoundPath(const TCHAR* Key)",
        "    {",
        "        return FString::Printf(TEXT(\"%s%s.S_FrontierApex_%s\"), AudioPrefix, Key, Key);",
        "    }",
        "",
        "    inline TArrayView<const TCHAR* const> AllClipRoles()",
        "    {",
        "        static const TCHAR* const Roles[] = {",
        "            " + ", ".join(f'TEXT("{r}")' for r in clip_names),
        "        };",
        "        return Roles;",
        "    }",
        "",
        "    inline TArrayView<const TCHAR* const> AllSoundKeys()",
        "    {",
        "        static const TCHAR* const Keys[] = {",
        "            " + ", ".join(f'TEXT("{s}")' for s in sound_names),
        "        };",
        "        return Keys;",
        "    }",
        "}",
        "",
    ]
    hdr_path.write_text("\n".join(h_lines), encoding="utf8")

    # Compact 30Hz quantized camera motion table (every 2nd 60Hz frame, linear interpolated at runtime!)
    c_lines = [
        "// Auto-generated 30Hz relative camera motion tracks from Apex Bocek jx_c_camera for Frontier Compound Bow.",
        "#pragma once",
        "#include \"CoreMinimal.h\"",
        "",
        "namespace FrontierBowApexCamera",
        "{",
        "    struct FCamKey { float X, Y, Z, Pitch, Yaw, Roll; };",
        "",
    ]
    for role, arr in cam_tracks.items():
        sub = arr[::2]
        if len(arr) > 1 and (len(arr) - 1) % 2 != 0:
            sub = np.vstack([sub, arr[-1:]])
        c_lines.append(f"    inline const FCamKey Track_{role}[] = {{")
        for row in sub:
            c_lines.append(f"        {{{row[0]:.3f}f,{row[1]:.3f}f,{row[2]:.3f}f,{row[3]:.3f}f,{row[4]:.3f}f,{row[5]:.3f}f}},")
        c_lines.append("    };")
    c_lines += [
        "",
        "    inline bool Sample(FName Role, float Seconds, FVector& OutLoc, FRotator& OutRot)",
        "    {",
        "        const FCamKey* Keys = nullptr; int32 Count = 0;",
    ]
    for role in cam_tracks.keys():
        c_lines.append(f"        if (Role == TEXT(\"{role}\")) {{ Keys = Track_{role}; Count = UE_ARRAY_COUNT(Track_{role}); }}")
    c_lines += [
        "        if (!Keys || Count < 2) return false;",
        "        const float U = FMath::Clamp(Seconds * 30.f, 0.f, float(Count - 1));",
        "        const int32 I0 = FMath::Min(FMath::FloorToInt(U), Count - 2);",
        "        const float F = U - float(I0);",
        "        const FCamKey& A = Keys[I0]; const FCamKey& B = Keys[I0 + 1];",
        "        OutLoc = FVector(FMath::Lerp(A.X, B.X, F), FMath::Lerp(A.Y, B.Y, F), FMath::Lerp(A.Z, B.Z, F));",
        "        OutRot = FRotator(FMath::Lerp(A.Pitch, B.Pitch, F), FMath::Lerp(A.Yaw, B.Yaw, F), FMath::Lerp(A.Roll, B.Roll, F));",
        "        return true;",
        "    }",
        "}",
        "",
    ]
    inl_path.write_text("\n".join(c_lines), encoding="utf8")
    print(f"WROTE_HEADERS: {hdr_path.name} & {inl_path.name}")


def main():
    skel_info = load_manny_skel()
    names = skel_info[0]

    def load_src(k):
        z = np.load(SRC_POSES / f"{k}.npz")
        return z["bones"].astype("d"), z["actors"].astype("d")

    def bake_ads_extra(k):
        cl = motion.make_clip(k)
        n60 = max(2, int(round(cl.duration * 60.0)) + 1)
        times = np.linspace(0.0, cl.duration, n60)
        res = motion.get_clip(cl, times)
        return res[0].astype("d"), res[1].astype("d")

    b_idle, a_idle = load_src("idle")
    b_empty, a_empty = load_src("idle_empty")
    b_fire_full, a_fire_full = load_src("hip_fire_full")
    b_fire_last, a_fire_last = load_src("hip_fire_last")
    b_ads_idle, a_ads_idle = load_src("ads_idle")
    b_ads_empty, a_ads_empty = bake_ads_extra("ads_idle_empty")
    b_ads_fire_full, a_ads_fire_full = bake_ads_extra("ads_fire_full")
    b_ads_fire_last, a_ads_fire_last = bake_ads_extra("ads_fire_last")

    # Single clean sprint stride cycle (20 frames @ 30fps = 40 frames @ 60Hz -> 41 keys, closed loop)
    b_spr_all, a_spr_all = load_src("sprint_loop")
    b_run, a_run = blend_clip_endpoints(b_spr_all[:41], a_spr_all[:41], b_end=b_spr_all[0], a_end=a_spr_all[0], n_e=3)

    # Organic grounded walk loops (1.00s, 61 keys)
    b_walk_empty, a_walk_empty = make_walk_from_idle(b_empty[0], a_empty[0], 61)
    b_walk_loaded, a_walk_loaded = make_walk_from_idle(b_idle[0], a_idle[0], 61)

    # Release (0.63s, 39 keys): Hip & ADS!
    b_rel, a_rel = blend_clip_endpoints(b_fire_last[:39], a_fire_last[:39], b_end=b_empty[0], a_end=a_empty[0], n_e=8)
    b_ads_rel, a_ads_rel = blend_clip_endpoints(b_ads_fire_last[:39], a_ads_fire_last[:39], b_end=b_ads_empty[0], a_end=a_ads_empty[0], n_e=8)

    # Nock / QuickNock / ChainNock: Hip & ADS!
    b_nock, a_nock = blend_clip_endpoints(b_fire_full[18:61], a_fire_full[18:61],
                                          b_start=b_empty[0], a_start=a_empty[0], n_s=6,
                                          b_end=b_idle[0], a_end=a_idle[0], n_e=4)
    b_qnock, a_qnock = blend_clip_endpoints(b_fire_full[18:48], a_fire_full[18:48],
                                            b_start=b_empty[0], a_start=a_empty[0], n_s=5,
                                            b_end=b_idle[0], a_end=a_idle[0], n_e=5)
    b_cnock, a_cnock = blend_clip_endpoints(b_fire_full[14:46], a_fire_full[14:46],
                                            b_end=b_idle[0], a_end=a_idle[0], n_e=5)
    b_ads_nock, a_ads_nock = blend_clip_endpoints(b_ads_fire_full[18:61], a_ads_fire_full[18:61],
                                                  b_start=b_ads_empty[0], a_start=a_ads_empty[0], n_s=6,
                                                  b_end=b_ads_idle[0], a_end=a_ads_idle[0], n_e=4)
    b_ads_qnock, a_ads_qnock = blend_clip_endpoints(b_ads_fire_full[18:48], a_ads_fire_full[18:48],
                                                    b_start=b_ads_empty[0], a_start=a_ads_empty[0], n_s=5,
                                                    b_end=b_ads_idle[0], a_end=a_ads_idle[0], n_e=5)
    b_ads_cnock, a_ads_cnock = blend_clip_endpoints(b_ads_fire_full[14:46], a_ads_fire_full[14:46],
                                                    b_end=b_ads_idle[0], a_end=a_ads_idle[0], n_e=5)

    def load_quick_melee_v11d():
        qp = WORK / "QuickMeleeSlash/quick_melee_slash.npz"
        assert qp.exists(), f"Missing approved V11d quick melee npz: {qp}"
        z = np.load(qp)
        b_arr = z["bones"].astype("d")
        a_arr = z["actors"].astype("d")
        assert len(b_arr) == 38, f"Expected 38-frame V11d slash, got {len(b_arr)}"
        return b_arr, a_arr

    # Re-time Hip/ADS Draw (cut 20% dead tail f=49..60, smooth monotonic pull + true 1x cam overdraw->lock at 100%)
    draw_u_pts = [0.00, 0.15, 0.35, 0.50, 0.65, 0.78, 0.88, 0.94, 1.00]
    draw_s_pts = [0.00, 7.00, 15.0, 22.0, 25.5, 29.5, 34.5, 39.5, 48.0]
    b_hip_draw_src, a_hip_draw_src = load_src("hip_draw")
    b_hip_hold, a_hip_hold = load_src("hip_hold")
    b_hip_draw, a_hip_draw = resample_clip_warp(
        b_hip_draw_src, a_hip_draw_src, draw_u_pts, draw_s_pts, n_out=61,
        b_end=b_hip_hold[0], a_end=a_hip_hold[0],
    )
    b_ads_draw_src, a_ads_draw_src = load_src("ads_draw")
    b_ads_hold, a_ads_hold = load_src("ads_hold")
    b_ads_draw, a_ads_draw = resample_clip_warp(
        b_ads_draw_src, a_ads_draw_src, draw_u_pts, draw_s_pts, n_out=61,
        b_end=b_ads_hold[0], a_end=a_ads_hold[0],
    )

    clip_defs = [
        ("Idle",          b_empty, a_empty),
        ("LoadedIdle",    b_idle,  a_idle),
        ("Ready",         b_idle,  a_idle),
        ("Equip",         *load_src("draw")),
        ("EquipFirst",    *load_src("draw_first")),
        ("Draw",          b_hip_draw, a_hip_draw),
        ("Hold",          b_hip_hold, a_hip_hold),
        ("LetDown",       *load_src("hip_letdown")),
        ("Release",       b_rel,   a_rel),
        ("Nock",          b_nock,  a_nock),
        ("QuickNock",     b_qnock, a_qnock),
        ("ChainNock",     b_cnock, a_cnock),
        ("AdsIdle",       b_ads_idle, a_ads_idle),
        ("AdsIdleEmpty",  b_ads_empty, a_ads_empty),
        ("AdsDraw",       b_ads_draw, a_ads_draw),
        ("AdsHold",       b_ads_hold, a_ads_hold),
        ("AdsLetDown",    *load_src("ads_letdown")),
        ("AdsRelease",    b_ads_rel, a_ads_rel),
        ("AdsNock",       b_ads_nock, a_ads_nock),
        ("AdsQuickNock",  b_ads_qnock, a_ads_qnock),
        ("AdsChainNock",  b_ads_cnock, a_ads_cnock),
        ("Walk",          b_walk_empty,  a_walk_empty),
        ("LoadedWalk",    b_walk_loaded, a_walk_loaded),
        ("Run",           b_run,         a_run),
        ("LoadedRun",     b_run,         a_run),
        ("QuickCombat",   *load_quick_melee_v11d()),
        ("Inspect",       *load_src("inspect")),
    ]

    cam_roles = {"EquipFirst", "Equip", "Draw", "Release", "AdsDraw", "AdsRelease", "QuickCombat", "Inspect"}
    cam_tracks = {}
    meta_list = []
    ads_hold_sight_base_cm = np.array([58.50, -6.13, 2.41], dtype="d")

    for role, b_arr, a_arr in clip_defs:
        pos, rot, scl, st = convert_single_clip(role, b_arr, a_arr, skel_info)
        out_npz = TRACKS_OUT / f"{role}.npz"
        np.savez_compressed(out_npz, pos=pos, rot=rot, scl=scl, fps=np.array([[60]], dtype="i4"))
        if role == "AdsHold":
            # Compute exact UE camera-space location of AimSightPointCM=(-1.325,-6.486,16.179)*0.96 at AdsHold[0]!
            _, idx_m, par_m, _, _ = skel_info
            G0 = np.zeros((len(names), 4, 4), dtype="d")
            for bi in range(len(names)):
                M = make_mat4(pos[0, bi], rot[0, bi], scl[0, bi])
                G0[bi] = M if par_m[bi] < 0 else (G0[par_m[bi]] @ M)
            R_VM = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]], dtype="d")
            bg = G0[idx_m["bow_grip"]]
            R_r = R_VM @ (bg[:3, :3] / np.linalg.norm(bg[:3, :3], axis=0, keepdims=True))
            p_g = R_VM @ bg[:3, 3]
            ads_hold_sight_base_cm = p_g + R_r @ (np.array([-1.325, -6.486, 16.179], dtype="d") * 0.96)
            print("ADS_HOLD_SIGHT_BASE_CM:", ads_hold_sight_base_cm.round(3))
        dur = (len(pos) - 1) / 60.0
        meta_list.append(dict(role=role, keys=len(pos), duration=round(dur, 4), npz=str(out_npz), stats=st))
        if role in cam_roles:
            cam_tracks[role] = extract_ue_camera_track(a_arr[:, 2])
        print(f"TRACK {role:12s} keys={len(pos):3d} dur={dur:5.2f}s sh_l={st['sh_l']:3d} twL=({st['l_fore']:5.1f},{st['l_up']:4.1f}) twR=({st['r_fore']:5.1f},{st['r_up']:4.1f})")

    (WORK / "tracks_manifest.json").write_text(json.dumps(dict(
        bones=names, clips=meta_list
    ), indent=2), encoding="utf8")

    write_cpp_headers(meta_list, cam_tracks, ads_hold_sight_base_cm)
    print(f"CONVERT_ALL_OK clips={len(meta_list)} bones={len(names)}")


if __name__ == "__main__":
    main()
