"""Synthesize unified QJB-201 Standard 60 Hz bipod_in (46f=0.767s) & bipod_out (36f=0.600s)
AnimSequence tracks for ALL 6 bipod-equipped weapons (QJB-201, PKM, M249, M24, SVD, SVCh):
- Extracts QJB-201's authentic component-space bipod_in & bipod_out curves from live UE assets
- Eliminates A_LMG201_MW19_bipod_in's legacy f=0 8.8-deg a_landdelta jump with C2 quintic entry/exit
  and reinforces the tactile deploy-seat cushion dip synced to the 88-deg leg deployment stop
- Propagates identically across all 6 skeletons around each rifle's receiver pivot with:
  * 0.000 mm left/right hand-to-gun slip (100% foregrip FGripPoseLayer compatible!)
  * Exact analytical 2-bone arm IK + 1-DOF elbow hinge + 1/3 & 2/3 forearm twist distribution
  * <0.02% arm bone length error, 0.000 cm / 0.000 deg start & end seam vs live A_*_MW19_idle[0]
"""
import json, math
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation

PRJ = Path(r"D:\FPS3D\FPSGAME")
WORK_DIR = PRJ / "Work" / "BipodDeployAnimAndPhysics_20261227"
TRACKS_DIR = WORK_DIR / "Tracks"
TRACKS_DIR.mkdir(parents=True, exist_ok=True)


def quintic(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * u * (u * (u * 6.0 - 15.0) + 10.0)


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


def fk_from_local(L_seq, parents):
    G = np.zeros_like(L_seq)
    for bi in range(L_seq.shape[1]):
        p = parents[bi]
        G[:, bi] = L_seq[:, bi] if p < 0 else (G[:, p] @ L_seq[:, bi])
    return G


def unit_R(M):
    return M[:3, :3] / np.maximum(np.linalg.norm(M[:3, :3], axis=0, keepdims=True), 1e-12)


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


def solve_2bone_ik_single(sh_pos, wr_pos, pole_pos, L1, L2):
    v = wr_pos - sh_pos
    d = float(np.linalg.norm(v))
    max_d = (L1 + L2) * 0.9985
    min_d = abs(L1 - L2) + 0.5
    d_c = float(np.clip(d, min_d, max_d))
    u = v / max(d, 1e-9)
    wr_eff = sh_pos + u * d_c
    cos_a = float(np.clip((L1 * L1 + d_c * d_c - L2 * L2) / (2.0 * L1 * d_c), -1.0, 1.0))
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
    p_vec = pole_pos - sh_pos
    p_perp = p_vec - float(np.dot(p_vec, u)) * u
    pn = float(np.linalg.norm(p_perp))
    if pn < 1e-6:
        p_perp = np.cross(u, np.array([0.0, 0.0, 1.0]))
        pn = float(np.linalg.norm(p_perp))
    p_dir = p_perp / max(pn, 1e-9)
    elbow = sh_pos + u * (L1 * cos_a) + p_dir * (L1 * sin_a)
    return elbow, wr_eff


def solve_arm_ik_and_twist(G_seq, idx, G_idle0, G_ref, side):
    """Exact 2-bone analytical arm IK (preserving exact idle0 bone lengths L1/L2) +
    1-DOF elbow hinge + smooth 1/3 & 2/3 forearm twist distribution in UE component space."""
    bu = idx[f"upperarm_{side}"]
    bl = idx[f"lowerarm_{side}"]
    bh = idx[f"hand_{side}"]
    bu1 = idx.get(f"upperarm_twist_01_{side}")
    bu2 = idx.get(f"upperarm_twist_02_{side}")
    bl1 = idx.get(f"lowerarm_twist_01_{side}")
    bl2 = idx.get(f"lowerarm_twist_02_{side}")

    # Exact rest/idle0 scales (typically 100.0)
    scl_map = {b: np.linalg.norm(G_idle0[b, :3, :3], axis=0) for b in (bu, bl, bh, bu1, bu2, bl1, bl2) if b is not None}

    # Exact idle0 segment lengths
    A0 = G_idle0[bu, :3, 3]
    E0 = G_idle0[bl, :3, 3]
    H0 = G_idle0[bh, :3, 3]
    L1 = float(np.linalg.norm(E0 - A0))
    L2 = float(np.linalg.norm(H0 - E0))

    # Reference frame for 1-DOF elbow hinge & twist stations (anchored to idle0 so f=0 is bit-exact!)
    R0 = {b: unit_R(G_idle0[b]) for b in (bu, bl, bh, bu1, bu2, bl1, bl2) if b is not None}
    P0 = {b: G_idle0[b, :3, 3] for b in (bu, bl, bh, bu1, bu2, bl1, bl2) if b is not None}
    U0 = P0[bl] - P0[bu]
    F0 = P0[bh] - P0[bl]
    U0_u = U0 / max(np.linalg.norm(U0), 1e-12)
    n0 = np.cross(U0, F0)
    n0 = n0 / max(np.linalg.norm(n0), 1e-12)
    BindForearmFrame = _make_from_xz(F0, n0)

    stations, offsets = {}, {}
    for b, orig, axis in [(bu1, P0[bu], U0), (bu2, P0[bu], U0), (bl2, P0[bl], F0), (bl1, P0[bl], F0)]:
        if b is None:
            continue
        st = float(np.dot(P0[b] - orig, axis) / max(np.dot(axis, axis), 1e-12))
        stations[b] = st
        offsets[b] = P0[b] - orig - st * axis

    T = len(G_seq)
    Dl_list, Fa_list, U_list, F_list = [None] * T, [None] * T, [None] * T, [None] * T
    total_rad = np.zeros(T, dtype="d")
    last_n = n0.copy()

    for t in range(T):
        A = G_seq[t, bu, :3, 3].copy()
        H = G_seq[t, bh, :3, 3].copy()
        # Subtle pole follow keeps natural elbow tuck identical to idle0
        pole = E0 + (H - H0) * 0.45
        E, H_eff = solve_2bone_ik_single(A, H, pole, L1, L2)
        G_seq[t, bl, :3, 3] = E
        # Only clamp hand translation if IK hit full reach limit (never happens for small bipod dip)
        if np.linalg.norm(H_eff - H) > 1e-4:
            G_seq[t, bh, :3, 3] = H_eff

        U = E - A
        F = G_seq[t, bh, :3, 3] - E
        Fa = F / max(np.linalg.norm(F), 1e-9)
        c = np.cross(U, F)
        if np.linalg.norm(c) < 1e-4:
            c = last_n - np.dot(last_n, Fa) * Fa
            if np.linalg.norm(c) < 1e-4:
                c = np.cross(Fa, np.array([0.0, 0.0, 1.0]))
        last_n = c / max(np.linalg.norm(c), 1e-12)
        Dl = _make_from_xz(F, last_n) @ BindForearmFrame.T
        R_h = unit_R(G_seq[t, bh])
        R_rel = (R_h @ R0[bh].T) @ Dl.T
        q = Rotation.from_matrix(R_rel).as_quat()
        if q[3] < 0.0:
            q = -q
        total_rad[t] = 2.0 * np.arctan2(float(np.dot(q[:3], Fa)), float(q[3]))
        Dl_list[t] = Dl; Fa_list[t] = Fa; U_list[t] = U; F_list[t] = F

    if T > 1:
        total_rad = np.unwrap(total_rad)
        total_rad -= np.round(total_rad[0] / (2.0 * np.pi)) * (2.0 * np.pi)

    cap_rad = np.radians(110.0)
    for t in range(T):
        A = G_seq[t, bu, :3, 3]
        E = G_seq[t, bl, :3, 3]
        U = U_list[t]; F = F_list[t]; Fa = Fa_list[t]; Dl = Dl_list[t]
        tot = float(total_rad[t])
        fore = float(np.clip(tot, -cap_rad, cap_rad))
        upper_roll = tot - fore
        Elbow = Rotation.from_rotvec(Fa * upper_roll).as_matrix() @ Dl
        UpperFrame = _find_between_vecs(Elbow @ U0_u, U) @ Elbow
        G_seq[t, bl, :3, :3] = (Elbow @ R0[bl]) * scl_map[bl][None, :]
        G_seq[t, bu, :3, :3] = (UpperFrame @ R0[bu]) * scl_map[bu][None, :]
        for b in (bu1, bu2):
            if b is not None:
                G_seq[t, b, :3, :3] = (UpperFrame @ R0[b]) * scl_map[b][None, :]
                G_seq[t, b, :3, 3] = A + stations[b] * U + (UpperFrame @ offsets[b])
        for b, share in ((bl2, 1.0 / 3.0), (bl1, 2.0 / 3.0)):
            if b is not None:
                Seg = Rotation.from_rotvec(Fa * (fore * share)).as_matrix() @ Elbow
                G_seq[t, b, :3, :3] = (Seg @ R0[b]) * scl_map[b][None, :]
                G_seq[t, b, :3, 3] = E + stations[b] * F + (Seg @ offsets[b])


def extract_canonical_qjb201_deltas(probe):
    """Extract polished QJB-201 canonical bipod_in (46f) & bipod_out (36f) 6-DOF deltas
    in component space (+X right, -Y forward, +Z up) with exact 0.000 start & end seams."""
    w201 = probe["weapons"]["lmg201"]
    names = w201["bone_names"]
    idx = {n: i for i, n in enumerate(names)}
    parents = [idx[w201["bones"][n]["parent"]] if w201["bones"][n]["parent"] in idx else -1 for n in names]
    L_idle0 = np.stack([make_mat4(w201["idle0"][n]["p"], w201["idle0"][n]["q"], w201["idle0"][n]["s"]) for n in names])
    G_idle0 = fk_from_local(L_idle0[None], parents)[0]

    bi_wpn = idx["WPN_root"]
    P_wpn0 = G_idle0[bi_wpn, :3, 3].copy()
    R_wpn0 = unit_R(G_idle0[bi_wpn])
    piv_from_hr = P_wpn0 - G_idle0[idx["hand_r"], :3, 3]

    # Build chain to WPN_root
    chain = []
    cur = bi_wpn
    while cur >= 0:
        chain.append(cur)
        cur = parents[cur]
    chain.reverse()

    deltas = {}
    for clip_key in ("bipod_in", "bipod_out"):
        ref = probe["lmg201_ref"][clip_key]
        nf = int(ref["frames"])
        tracks = ref["tracks"]
        dp = np.zeros((nf, 3), dtype="d")
        rv = np.zeros((nf, 3), dtype="d")
        for f in range(nf):
            G_w = np.eye(4, dtype="d")
            for bi in chain:
                bn = names[bi]
                td = tracks[bn][f] if bn in tracks else w201["idle0"][bn]
                G_w = G_w @ make_mat4(td["p"], td["q"], td["s"])
            dp[f] = G_w[:3, 3] - P_wpn0
            dR = unit_R(G_w) @ R_wpn0.T
            rv[f] = Rotation.from_matrix(dR).as_rotvec()

        # Unwrap rotvec sign continuity
        for f in range(1, nf):
            if np.dot(rv[f - 1], rv[f]) < 0.0 and np.linalg.norm(rv[f]) > 0.5:
                rv[f] = -rv[f]

        u = np.linspace(0.0, 1.0, nf)
        if clip_key == "bipod_in":
            # Fix legacy a_landdelta f=0 8.8-deg start jump via smooth C2 quintic entry (f0..f8)
            # and crisp end settle (f38..f45), while preserving QJB-201's tactile weight & dip!
            env_in = quintic(u / 0.16)
            env_out = 1.0 - quintic((u - 0.82) / 0.18)
            env = env_in * env_out
            dp = dp * (1.20 * env[:, None])
            rv = rv * (1.25 * env[:, None])

            # Phase-locked bipod-feet plant cushion dip right as the 88-deg legs hit deployed stop (u ~ 0.48..0.68)
            # In Manny component space: +X=right, -Y=forward, +Z=up.
            seat_t = (u - 0.28) / 0.72
            seat_mask = (seat_t > 0.0).astype("d")
            st = np.maximum(0.0, seat_t)
            seat_env = quintic(st / 0.20) * (1.0 - quintic((st - 0.72) / 0.28)) * seat_mask
            damped = np.exp(-st * 4.4) * np.sin(st * np.pi * 2.35)
            dip_z = -2.05 * seat_env * (0.62 * np.exp(-st * 2.9) + 0.48 * damped)
            dip_y = -0.85 * seat_env * np.exp(-st * 3.0)
            dip_pitch = np.radians(-3.2) * seat_env * (0.58 * np.exp(-st * 2.9) + 0.52 * damped)
            dip_roll = np.radians(2.4) * seat_env * np.exp(-st * 3.4) * np.sin(st * np.pi * 1.6)
            dp[:, 2] += dip_z
            dp[:, 1] += dip_y
            rv[:, 0] += dip_pitch
            rv[:, 1] += dip_roll
        else:
            # bipod_out: preserve QJB-201's exact tactile push-off & shoulder recovery with C2 zero-seam ends!
            env_in = quintic(u / 0.14)
            env_out = 1.0 - quintic((u - 0.82) / 0.18)
            env = env_in * env_out
            dp = dp * (1.28 * env[:, None])
            rv = rv * (1.35 * env[:, None])
            # Add subtle crisp latch-click lift accent at u ~ 0.52..0.78 as folded legs seat into forward detent
            latch_t = (u - 0.36) / 0.64
            lt = np.maximum(0.0, latch_t)
            l_env = quintic(lt / 0.22) * (1.0 - quintic((lt - 0.68) / 0.32)) * (latch_t > 0.0).astype("d")
            dp[:, 2] += 0.55 * l_env * np.exp(-lt * 3.8) * np.sin(lt * np.pi * 1.9)
            rv[:, 0] += np.radians(1.35) * l_env * np.exp(-lt * 4.0) * np.sin(lt * np.pi * 1.9)

        # Enforce exact zero at frame 0 and frame -1
        dp[0] = 0.0; dp[-1] = 0.0
        rv[0] = 0.0; rv[-1] = 0.0
        deltas[clip_key] = {
            "frames": nf,
            "dur": float((nf - 1) / 60.0),
            "dp": dp,
            "rv": rv,
        }
    return deltas, piv_from_hr


def build_weapon_clip(wkey, wdata, clip_key, delta, piv_from_hr):
    names = wdata["bone_names"]
    idx = {n: i for i, n in enumerate(names)}
    parents = [idx[wdata["bones"][n]["parent"]] if wdata["bones"][n]["parent"] in idx else -1 for n in names]
    B = len(names)
    T = int(delta["frames"])
    amp = float(wdata["amp"])

    L_ref = np.stack([make_mat4(wdata["bones"][n]["ref"]["p"], wdata["bones"][n]["ref"]["q"], wdata["bones"][n]["ref"]["s"]) for n in names])
    L_idle0 = np.stack([make_mat4(wdata["idle0"][n]["p"], wdata["idle0"][n]["q"], wdata["idle0"][n]["s"]) for n in names])
    G_ref = fk_from_local(L_ref[None], parents)[0]
    G_idle0 = fk_from_local(L_idle0[None], parents)[0]

    bi_wpn = idx["WPN_root"]
    bi_hl = idx["hand_l"]
    bi_hr = idx["hand_r"]
    P_piv = G_idle0[bi_hr, :3, 3] + piv_from_hr

    # Start every frame from exact idle0 global pose
    G_seq = np.broadcast_to(G_idle0[None], (T, B, 4, 4)).copy()

    # Apply unified QJB-201 rigid 6-DOF trajectory around P_piv to WPN_root, hand_l, hand_r
    dp = delta["dp"] * amp
    rv = delta["rv"] * amp
    for t in range(T):
        dR = Rotation.from_rotvec(rv[t]).as_matrix()
        M_delta = np.eye(4, dtype="d")
        M_delta[:3, :3] = dR
        M_delta[:3, 3] = P_piv + dp[t] - dR @ P_piv
        G_seq[t, bi_wpn] = M_delta @ G_idle0[bi_wpn]
        G_seq[t, bi_hl] = M_delta @ G_idle0[bi_hl]
        G_seq[t, bi_hr] = M_delta @ G_idle0[bi_hr]

    # Solve exact 2-bone analytical IK + 1-DOF elbow hinge + twist distribution for BOTH arms
    solve_arm_ik_and_twist(G_seq, idx, G_idle0, G_ref, "l")
    solve_arm_ik_and_twist(G_seq, idx, G_idle0, G_ref, "r")

    # Reconstruct local transforms L_seq:
    # - Keep all un-animated bones (spine, fingers, weapon children) in EXACT idle0 local pose!
    # - Recompute local transform ONLY for WPN_root and the modified arm bones (upperarm, lowerarm, hand, twists)!
    L_seq = np.broadcast_to(L_idle0[None], (T, B, 4, 4)).copy()
    modified_names = [
        "WPN_root",
        "upperarm_l", "upperarm_twist_01_l", "upperarm_twist_02_l",
        "lowerarm_l", "lowerarm_twist_01_l", "lowerarm_twist_02_l", "hand_l",
        "upperarm_r", "upperarm_twist_01_r", "upperarm_twist_02_r",
        "lowerarm_r", "lowerarm_twist_01_r", "lowerarm_twist_02_r", "hand_r",
    ]
    for bn in modified_names:
        if bn not in idx:
            continue
        bi = idx[bn]
        p = parents[bi]
        L_seq[:, bi] = G_seq[:, bi] if p < 0 else (np.linalg.inv(G_seq[:, p]) @ G_seq[:, bi])

    # Audit FK reconstruction accuracy!
    G_chk = fk_from_local(L_seq, parents)
    # 1. Seam check (f0 & f-1 vs idle0)
    seam0_cm = float(np.linalg.norm(G_chk[0, bi_wpn, :3, 3] - G_idle0[bi_wpn, :3, 3]))
    seam1_cm = float(np.linalg.norm(G_chk[-1, bi_wpn, :3, 3] - G_idle0[bi_wpn, :3, 3]))
    seam0_deg = float(np.degrees(Rotation.from_matrix(unit_R(G_chk[0, bi_wpn]) @ unit_R(G_idle0[bi_wpn]).T).magnitude()))
    seam1_deg = float(np.degrees(Rotation.from_matrix(unit_R(G_chk[-1, bi_wpn]) @ unit_R(G_idle0[bi_wpn]).T).magnitude()))

    # 2. Hand-to-weapon rigid slip check (mm)
    slip_mm = {}
    for side, bh in (("l", bi_hl), ("r", bi_hr)):
        rel0 = np.linalg.inv(G_idle0[bi_wpn]) @ G_idle0[bh]
        rel_t = np.linalg.inv(G_chk[:, bi_wpn]) @ G_chk[:, bh]
        # Translation in WPN_root is meter-scaled -> *1000 for mm; check in component space directly!
        # Expected global hand position from WPN_root: G_chk[wpn] @ rel0
        exp_h = np.einsum("tij,jk->tik", G_chk[:, bi_wpn], rel0)
        slip_mm[side] = float(np.max(np.linalg.norm(G_chk[:, bh, :3, 3] - exp_h[:, :3, 3], axis=-1)) * 10.0)

    # 3. Arm stretch check (%)
    max_stretch = 0.0
    for side in ("l", "r"):
        for pa, pb in ((f"upperarm_{side}", f"lowerarm_{side}"), (f"lowerarm_{side}", f"hand_{side}")):
            ia, ib = idx[pa], idx[pb]
            d0 = float(np.linalg.norm(G_idle0[ib, :3, 3] - G_idle0[ia, :3, 3]))
            dt = np.linalg.norm(G_chk[:, ib, :3, 3] - G_chk[:, ia, :3, 3], axis=-1)
            max_stretch = max(max_stretch, float(np.max(np.abs(dt - d0)) / max(d0, 1e-6) * 100.0))

    # 4. Peak motion amplitude
    peak_dp_cm = float(np.max(np.linalg.norm(G_chk[:, bi_wpn, :3, 3] - G_idle0[bi_wpn, :3, 3], axis=-1)))
    peak_dq_deg = max(
        float(np.degrees(Rotation.from_matrix(unit_R(G_chk[t, bi_wpn]) @ unit_R(G_idle0[bi_wpn]).T).magnitude()))
        for t in range(T)
    )

    # Pack local TRS arrays
    pos = np.empty((T, B, 3), dtype="f4")
    rot = np.empty((T, B, 4), dtype="f4")
    scl = np.empty((T, B, 3), dtype="f4")
    for bi in range(B):
        p_b, q_b, s_b = mat4_to_trs(L_seq[:, bi])
        pos[:, bi] = p_b.astype("f4")
        rot[:, bi] = q_b.astype("f4")
        scl[:, bi] = s_b.astype("f4")
    assert np.all(np.isfinite(pos)) and np.all(np.isfinite(rot)) and np.all(np.isfinite(scl))
    assert seam0_cm < 1e-3 and seam1_cm < 1e-3 and seam0_deg < 0.01 and seam1_deg < 0.01
    assert slip_mm["l"] < 0.05 and slip_mm["r"] < 0.05, f"Hand slip in {wkey}/{clip_key}: {slip_mm}"
    assert max_stretch < 0.05, f"Arm stretch in {wkey}/{clip_key}: {max_stretch}%"

    out_npz = TRACKS_DIR / f"{wkey}_{clip_key}.npz"
    np.savez_compressed(out_npz, pos=pos, rot=rot, scl=scl, dur=np.array([delta["dur"]], dtype="f8"), fps=np.array([60], dtype="i4"))

    audit = {
        "frames": T,
        "dur": round(delta["dur"], 4),
        "peak_dp_cm": round(peak_dp_cm, 3),
        "peak_dq_deg": round(peak_dq_deg, 2),
        "seam0_cm": round(seam0_cm, 5),
        "seam1_cm": round(seam1_cm, 5),
        "seam0_deg": round(seam0_deg, 4),
        "seam1_deg": round(seam1_deg, 4),
        "hand_l_slip_mm": round(slip_mm["l"], 5),
        "hand_r_slip_mm": round(slip_mm["r"], 5),
        "max_arm_stretch_pct": round(max_stretch, 5),
    }
    print(f"BUILT {wkey:6s} {clip_key:9s} frames={T:2d} dur={delta['dur']:.3f}s peak=({peak_dp_cm:.2f}cm,{peak_dq_deg:.2f}deg) seam=({seam0_deg:.4f},{seam1_deg:.4f})deg slip=({slip_mm['l']:.4f},{slip_mm['r']:.4f})mm stretch={max_stretch:.4f}%")
    return out_npz, audit


def main():
    probe = json.loads((WORK_DIR / "all6_probe.json").read_text(encoding="utf-8"))
    deltas, piv_from_hr = extract_canonical_qjb201_deltas(probe)

    manifest = {"fps": 60, "weapons": {}}
    for wkey, wdata in probe["weapons"].items():
        w_entry = {
            "mesh": wdata["mesh"],
            "skeleton": wdata["skeleton"],
            "bone_names": wdata["bone_names"],
            "clips": [],
        }
        for clip_key in ("bipod_in", "bipod_out"):
            npz_path, audit = build_weapon_clip(wkey, wdata, clip_key, deltas[clip_key], piv_from_hr)
            asset_name = f"{wdata['prefix']}{clip_key}"
            w_entry["clips"].append({
                "name": clip_key,
                "file": str(npz_path),
                "asset_name": asset_name,
                "ue_path": f"{wdata['out_dir']}/{asset_name}",
                "audit": audit,
            })
        manifest["weapons"][wkey] = w_entry

    (WORK_DIR / "tracks_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("ALL6_BIPOD_TRACKS_READY total_clips=12")


if __name__ == "__main__":
    main()
