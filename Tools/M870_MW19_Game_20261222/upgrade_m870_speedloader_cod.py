"""Upgrade M870 MW19 Speedloader animations (`loader_normal` 109f = 1.800s & `loader_empty` 132f = 2.183s)
to authentic COD MW19 R6 kinetic punch + seamless physical drop wrist-flick handover on 103-bone SK_M870_MW19_Manny:
  1. Aggressive Snap-Cant with inertia overshoot (88 deg -> settle 76 deg) & chest pull-in (f=0..22).
  2. Sweeping belt draw -> brief 3f oblique throat seek -> decisive snap-dock bite with crisp un-blurred recoil (f=14..43).
  3. 5f palm-brace preload -> explosive 15f monotone-accelerating R27-boosted ram -> 3f HARD STEEL BOTTOM-OUT
     HIT-STOP CLUNK (f=63..66, zero Gaussian blur on impact spikes!).
  4. Crisp straight coaxial unseat (f=66..70) + explosive outward-downward wrist-flick release at EXACT f=74 (1.2333s)
     matching WeaponMagazineDrop physical empty-tube spawn (`SM_M870_Speedloader_Dropped`) with zero hand-chase!
  5. Authoritative COD palm slap-catch onto forend (`loader_normal`) / momentum-carried heavy pump rack (`loader_empty`)
     + synced punchy 60 Hz camera tracks (`M870MW19Camera_R6.json` -> injected into M870MW19Camera.inl)!
  Zero bone length error (<=0.001%), exact 0.0000 cm seams against idle[0], exact 0.000 cm coaxial rail lock!
"""
import json
import math
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation

PRJ = Path(r"D:\FPS3D\FPSGAME")
PROBE_PATH = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M870_MW19_GMod_20261221\MannyRig\ue_m870_manny_probe.json")
DUMP_DIR = Path(r"C:\Users\allan\.gemini\antigravity\brain\05aeca8b-8f11-48ea-9ec5-2513fb505ab7\scratch\ue_m870_live_dump")
OUT_DIR = PRJ / "Work" / "M870_MW19_Game_20261222" / "PlanB_Upgrade"
OUT_DIR.mkdir(parents=True, exist_ok=True)

PROBE = json.loads(PROBE_PATH.read_text(encoding="utf8"))
NAMES = PROBE["all_bones"]
IDX = {n: i for i, n in enumerate(NAMES)}
PARS = [IDX[PROBE["bones"][n]["parent"]] if PROBE["bones"][n]["parent"] in IDX else -1 for n in NAMES]

LEFT_FINGERS = [
    "index_metacarpal_l", "index_01_l", "index_02_l", "index_03_l",
    "middle_metacarpal_l", "middle_01_l", "middle_02_l", "middle_03_l",
    "ring_metacarpal_l", "ring_01_l", "ring_02_l", "ring_03_l",
    "pinky_metacarpal_l", "pinky_01_l", "pinky_02_l", "pinky_03_l",
    "thumb_01_l", "thumb_02_l", "thumb_03_l",
]
RIGHT_FINGERS = [fn.replace("_l", "_r") for fn in LEFT_FINGERS]


def q2m(q): return Rotation.from_quat(q).as_matrix()
def m2q(R):
    q = Rotation.from_matrix(R).as_quat()
    return -q if q[3] < 0 else q
def unit(v):
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-9 else np.array([1.0, 0.0, 0.0])
def smoothstep(a, b, x):
    u = np.clip((x - a) / max(b - a, 1e-9), 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)
def q5(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * u * (10.0 + u * (-15.0 + 6.0 * u))
def slerp_R(Ra, Rb, w):
    rv = Rotation.from_matrix(Rb @ Ra.T).as_rotvec()
    return Rotation.from_rotvec(rv * float(w)).as_matrix() @ Ra
def unit_R(M):
    R = M[:3, :3]
    return R / np.maximum(np.linalg.norm(R, axis=0, keepdims=True), 1e-9)
def make_mat4(pos, rot, scl=(1.0, 1.0, 1.0)):
    M = np.eye(4, dtype="d"); M[:3, :3] = q2m(rot) * np.asarray(scl, dtype="d")[None, :]; M[:3, 3] = pos
    return M
def fk_all(L_seq):
    T, N = L_seq.shape[:2]
    G = np.zeros_like(L_seq)
    for i in range(N):
        p = PARS[i]
        G[:, i] = L_seq[:, i] if p < 0 else np.einsum("tij,tjk->tik", G[:, p], L_seq[:, i])
    return G


def load_dump(name):
    meta = json.loads((DUMP_DIR / f"{name}.meta.json").read_text(encoding="utf8"))
    T, N = meta["keys"], meta["bones"]
    pos = np.frombuffer((DUMP_DIR / f"{name}.pos.f32").read_bytes(), dtype="<f4").reshape(T, N, 3).astype("d")
    rot = np.frombuffer((DUMP_DIR / f"{name}.rot.f32").read_bytes(), dtype="<f4").reshape(T, N, 4).astype("d")
    scl = np.frombuffer((DUMP_DIR / f"{name}.scl.f32").read_bytes(), dtype="<f4").reshape(T, N, 3).astype("d")
    L = np.zeros((T, N, 4, 4), dtype="d"); L[:, :, 3, 3] = 1.0; L[:, :, :3, 3] = pos
    for t in range(T): L[t, :, :3, :3] = Rotation.from_quat(rot[t]).as_matrix() * scl[t, :, None, :]
    return L, meta["fps"]


def pack_npz(L_seq, out_path: Path, fps=60):
    T, N = L_seq.shape[:2]
    pos = L_seq[:, :, :3, 3].astype("f4")
    scl = np.linalg.norm(L_seq[:, :, :3, :3], axis=2).astype("f4")
    rot = np.zeros((T, N, 4), dtype="f4")
    for t in range(T):
        Ru = L_seq[t, :, :3, :3] / np.maximum(scl[t, :, None, :], 1e-7)
        qs = Rotation.from_matrix(Ru).as_quat()
        if t > 0:
            qs[np.sum(qs * rot[t - 1], axis=-1) < 0] *= -1.0
        else:
            qs[qs[:, 3] < 0] *= -1.0
        rot[t] = qs.astype("f4")
    np.savez_compressed(out_path, pos=pos, rot=rot, scl=scl, fps=np.array([fps], dtype="i4"))


def _make_from_xz(x, z):
    ex = unit(x); ey = unit(np.cross(z, ex)); ez = np.cross(ex, ey)
    return np.column_stack([ex, ey, ez])


def _find_between(a, b):
    u0, v0 = unit(a), unit(b)
    d = float(np.clip(np.dot(u0, v0), -1.0, 1.0))
    if d > 1.0 - 1e-10: return np.eye(3)
    if d < -1.0 + 1e-10:
        ort = np.array([1.0, 0.0, 0.0]) if abs(u0[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
        return Rotation.from_rotvec(unit(np.cross(u0, ort)) * math.pi).as_matrix()
    ax = np.cross(u0, v0)
    return Rotation.from_rotvec(unit(ax) * math.atan2(float(np.linalg.norm(ax)), d)).as_matrix()


def cod_hit(t, t0, rise, decay, hold=0.0):
    """Crisp Infinity Ward COD MW19 asymmetric kinetic impulse (sharp onset, optional hit-stop hold, damped steel decay)."""
    out = np.zeros_like(t, dtype="d")
    m1 = (t >= t0) & (t < t0 + rise)
    m_h = (t >= t0 + rise) & (t < t0 + rise + hold)
    m2 = (t >= t0 + rise + hold) & (t < t0 + rise + hold + decay)
    if np.any(m1):
        u = (t[m1] - t0) / max(rise, 1e-9)
        # Sharp accelerating impact onset (faster than symmetric quintic!)
        out[m1] = 0.35 * u + 0.65 * (u * u * (3.0 - 2.0 * u))
    if np.any(m_h):
        out[m_h] = 1.0
    if np.any(m2):
        u = (t[m2] - (t0 + rise + hold)) / max(decay, 1e-9)
        # Under-damped metallic spring decay (slight crisp rebound!)
        out[m2] = (1.0 - q5(u)) * np.exp(-1.15 * u) * np.cos(0.45 * math.pi * u)
    return out


# RefSkeleton constants for exact Manny 2-bone IK + ArmHinge55 twist on BOTH arms (left & right!)
L_REF = np.stack([make_mat4(PROBE["bones"][n]["l_pos"], PROBE["bones"][n]["l_rot"], PROBE["bones"][n]["l_scl"]) for n in NAMES], axis=0)
G_REF = fk_all(L_REF[None])[0]
R_REF = [unit_R(G_REF[i]) for i in range(len(NAMES))]
P_REF = [G_REF[i, :3, 3] for i in range(len(NAMES))]


def make_arm_solver(side: str):
    bc, bu = IDX[f"clavicle_{side}"], IDX[f"upperarm_{side}"]
    bu1, bu2 = IDX[f"upperarm_twist_01_{side}"], IDX[f"upperarm_twist_02_{side}"]
    bl, bl2, bl1 = IDX[f"lowerarm_{side}"], IDX[f"lowerarm_twist_02_{side}"], IDX[f"lowerarm_twist_01_{side}"]
    bh = IDX[f"hand_{side}"]
    L1 = float(np.linalg.norm(P_REF[bl] - P_REF[bu]))
    L2 = float(np.linalg.norm(P_REF[bh] - P_REF[bl]))
    U0 = unit(P_REF[bl] - P_REF[bu]); F0 = unit(P_REF[bh] - P_REF[bl])
    BFF = _make_from_xz(F0, np.cross(U0, F0))
    st = {}; off = {}
    for b, a, c in ((bu1, bu, bl), (bu2, bu, bl), (bl2, bl, bh), (bl1, bl, bh)):
        seg = P_REF[c] - P_REF[a]; st[b] = float(np.dot(P_REF[b] - P_REF[a], seg) / np.dot(seg, seg))
        off[b] = P_REF[b] - (P_REF[a] + st[b] * seg)
    scls = {b: np.linalg.norm(G_REF[b, :3, :3], axis=0) for b in (bc, bu, bu1, bu2, bl, bl2, bl1, bh)}
    C0 = unit(P_REF[bu] - P_REF[bc])

    def solve(L_t, G_t, cl_p, ua_p, h_p, h_R, pole_p):
        G = G_t.copy()
        d = float(np.linalg.norm(h_p - ua_p))
        max_r = (L1 + L2) * 0.965
        if d > max_r:
            sh = unit(h_p - ua_p) * (d - max_r)
            ua_e = ua_p + sh; cl_e = cl_p + sh * 0.55
        else:
            ua_e = ua_p; cl_e = cl_p
        reach = max(abs(L1 - L2) + 1e-3, min(L1 + L2 - 1e-3, float(np.linalg.norm(h_p - ua_e))))
        ax = unit(h_p - ua_e)
        along = (L1 * L1 - L2 * L2 + reach * reach) / (2.0 * reach)
        rad = math.sqrt(max(L1 * L1 - along * along, 0.0))
        side_v = (pole_p - ua_e) - ax * float(np.dot(pole_p - ua_e, ax))
        side_v = unit(side_v) if float(np.linalg.norm(side_v)) > 1e-6 else unit(np.array([0.0, 0.0, -1.0]) - ax * ax[2])
        E = ua_e + ax * along + side_v * rad
        H = ua_e + ax * reach
        U = E - ua_e; F = H - E; Fa = unit(F)
        bend = math.degrees(math.atan2(float(np.linalg.norm(np.cross(U, F))), float(np.dot(U, F))))
        cw = float(smoothstep(30.0, 70.0, bend))
        # Match convert_tracks.py enforce_manny_arm_twist_ue 1:1 (+20*cw on BOTH arms;
        # Manny's right-arm BindForearmFrame already mirrors U0 x F0, flipping sign twists
        # lowerarm_r by 26.6 deg away from idle[0] and causes a 2.66 cm ActionBlend jolt!).
        Dl = Rotation.from_rotvec(Fa * math.radians(20.0 * cw)).as_matrix() @ _make_from_xz(F, np.cross(U, F)) @ BFF.T
        q = Rotation.from_matrix(Dl.T @ (h_R @ R_REF[bh].T)).as_quat()
        if q[3] < 0: q = -q
        tot = 2.0 * math.atan2(float(np.dot(q[:3], F0)), float(q[3]))
        fore = max(-math.radians(110.0), min(math.radians(110.0), tot))
        up_r = tot - fore
        Elbow = Rotation.from_rotvec(Fa * up_r).as_matrix() @ Dl
        UpperF = _find_between(Elbow @ U0, U) @ Elbow
        # Match convert_tracks.py line 266: express ClavF relative to UpperF so clavicle_l/r
        # preserve idle[0]'s axial roll (eliminating 63.3/55.6 deg local-space blend jolt!).
        ClavF = _find_between(UpperF @ C0, ua_e - cl_e) @ UpperF
        G[bc, :3, 3] = cl_e; G[bc, :3, :3] = (ClavF @ R_REF[bc]) * scls[bc][None, :]
        G[bu, :3, 3] = ua_e; G[bu, :3, :3] = (UpperF @ R_REF[bu]) * scls[bu][None, :]
        G[bl, :3, 3] = E;    G[bl, :3, :3] = (Elbow @ R_REF[bl]) * scls[bl][None, :]
        G[bh, :3, 3] = H;    G[bh, :3, :3] = h_R * scls[bh][None, :]
        for b in (bu1, bu2):
            G[b, :3, :3] = (UpperF @ R_REF[b]) * scls[b][None, :]
            G[b, :3, 3] = ua_e + st[b] * U + UpperF @ off[b]
        for b, sh_f in ((bl2, 1.0 / 3.0), (bl1, 2.0 / 3.0)):
            Seg = Rotation.from_rotvec(Fa * (fore * sh_f)).as_matrix() @ Elbow
            G[b, :3, :3] = (Seg @ R_REF[b]) * scls[b][None, :]
            G[b, :3, 3] = E + st[b] * F + Seg @ off[b]
        for b in (bc, bu, bu1, bu2, bl, bl2, bl1, bh):
            L_t[b] = np.linalg.inv(G[PARS[b]]) @ G[b]
        return E, H

    return solve


solve_left = make_arm_solver("l")
solve_right = make_arm_solver("r")


def upgrade_clip(cname: str, L_src: np.ndarray, L_idle0: np.ndarray, is_empty: bool, fps=60):
    T = len(L_src)
    t = np.arange(T, dtype="d") / fps
    G_src = fk_all(L_src)
    G_id0 = fk_all(L_idle0[None])[0]

    i_rt = IDX["WPN_root"]; i_bt = IDX["WPN_bolt"]; i_sh = IDX["WPN_Shell"]; i_mg = IDX["WPN_SOCKET_Magazine"]
    i_hr = IDX["hand_r"]; i_hl = IDX["hand_l"]
    i_cr, i_ur, i_lr = IDX["clavicle_r"], IDX["upperarm_r"], IDX["lowerarm_r"]
    i_cl, i_ul, i_ll = IDX["clavicle_l"], IDX["upperarm_l"], IDX["lowerarm_l"]

    # Measure exact original plunger stroke y_orig(t) along WPN_Shell & hand_l attachment to plunger/pump!
    # At f=43..66: WPN_SOCKET_Magazine slides in WPN_Shell along +Y from 25.50 cm -> 4.00 cm (exact!)
    R_sh43 = unit_R(G_src[43, i_sh]); p_sh43 = G_src[43, i_sh, :3, 3]
    R_mg43 = unit_R(G_src[43, i_mg]); p_mg43 = G_src[43, i_mg, :3, 3]
    R_mg_in_sh = R_sh43.T @ R_mg43
    p_mg_in_sh_base = R_sh43.T @ (p_mg43 - p_sh43)  # [-9.85, +25.50, +1.74] cm
    # Exact left hand rigid grasp on WPN_SOCKET_Magazine (preserved 100% from approved R5 grasp!)
    hl_in_mg_p = R_mg43.T @ (G_src[43, i_hl, :3, 3] - p_mg43)
    hl_in_mg_R = R_mg43.T @ unit_R(G_src[43, i_hl])
    # Exact right hand rigid grasp on WPN_root
    hr_in_rt_p = unit_R(G_src[0, i_rt]).T @ (G_src[0, i_hr, :3, 3] - G_src[0, i_rt, :3, 3])
    hr_in_rt_R = unit_R(G_src[0, i_rt]).T @ unit_R(G_src[0, i_hr])

    # =========================================================================
    # COD MW19 R6 KINETIC TIMELINE (60 Hz exact integer frames, same clip lengths!)
    #   T_DOCK        = 43/60 (0.7167s): Crisp 3f snap-lock into funnel throat!
    #   T_DRIVE_START = 48/60 (0.8000s): Tight 5f palm-brace preload (was sluggish 8f!)
    #   T_RAM_END     = 63/60 (1.0500s): Explosive 15f R27-boosted ram -> HARD 3f HIT-STOP CLUNK (f=63..66)!
    #   T_UNSEAT_BEG  = 66/60 (1.1000s): Instant break-off after 3f dead-stop CLUNK!
    #   T_UNSEAT_MID  = 70/60 (1.1667s): Straight 4.6 cm coaxial pull clear of funnel lip
    #   T_DROP_REL    = 74/60 (1.2333s): Explosive wrist-flick peak -> INSTANT HANDOVER TO PHYSICAL DROP!
    # =========================================================================
    T_DOCK = 43.0 / 60.0
    T_DRIVE = 48.0 / 60.0
    T_RAM_END = 63.0 / 60.0
    T_UNSEAT = 66.0 / 60.0
    T_UNSEAT_M = 70.0 / 60.0
    T_DROP = 74.0 / 60.0

    # 1. COD MW19 Gun Kinetic Overlay (sharp un-blurred impulses layered onto WPN_root!)
    #    UE component space: +X right, -Y forward, +Z up; gun roll around -Y, pitch around +X, yaw around +Z
    snap_ant  = cod_hit(t, 0.000, 0.042, 0.075)              # crisp counter-dip anticipation
    snap_cant = cod_hit(t, 0.055, 0.115, 0.210)              # aggressive snap-cant overshoot (+10.5 deg!)
    dock_slam = cod_hit(t, T_DOCK - 0.015, 0.025, 0.125, hold=0.033)  # 3f lock-in bite shock!
    brace_pul = cod_hit(t, T_DOCK + 0.020, 0.040, 0.085)     # muscular counter-brace before ram
    # Explosive monotone ram curve s_ram in [0..1]
    s_ram = np.zeros(T, dtype="d")
    for i, ti in enumerate(t):
        if ti < T_DOCK: s_ram[i] = 0.0
        elif ti < T_DRIVE:
            u = (ti - T_DOCK) / (T_DRIVE - T_DOCK)
            s_ram[i] = 0.07 * (u * u * (3.0 - 2.0 * u))
        elif ti < T_RAM_END:
            u = (ti - T_DRIVE) / (T_RAM_END - T_DRIVE)
            # Aggressive monotone acceleration (power 1.75 -> explosive speed into bottom-out!)
            s_ram[i] = 0.07 + 0.93 * (u ** 1.72)
        else:
            s_ram[i] = 1.0
    ram_surge = np.clip((s_ram - 0.07) / 0.93, 0.0, 1.0) * (1.0 - smoothstep(T_UNSEAT, T_DROP + 0.08, t))
    clunk_hit = cod_hit(t, T_RAM_END - 0.008, 0.020, 0.130, hold=0.045)  # 3f HARD STEEL HIT-STOP CLUNK!
    flick_pop = cod_hit(t, T_UNSEAT_M, 0.042, 0.115)         # recoil pop as empty tube flicks off!
    if is_empty:
        # Empty reload: crisp pump catch slap + heavy chamber pull/slam accents (f=88..108)
        slap_hit = cod_hit(t, 86.0 / 60.0, 0.028, 0.105)
        rack_pull = cod_hit(t, 92.0 / 60.0, 0.032, 0.090, hold=0.017)
        rack_slam = cod_hit(t, 100.0 / 60.0, 0.024, 0.135, hold=0.020)
    else:
        # Tactical reload: authoritative palm slap-catch onto forend + snappy level-out overshoot!
        slap_hit = cod_hit(t, 87.0 / 60.0, 0.028, 0.135, hold=0.017)
        rack_pull = np.zeros(T); rack_slam = np.zeros(T)

    # Zero-at-endpoints envelope so start[0] & end[-1] stay 100.000% locked to idle[0]!
    env = smoothstep(0.00, 0.045, t) * (1.0 - smoothstep(t[-1] - 0.12, t[-1] - 0.015, t))

    d_roll = env * (
        -4.5 * snap_ant + 10.5 * snap_cant - 6.2 * dock_slam + 2.8 * brace_pul
        - 4.2 * ram_surge - 6.5 * clunk_hit + 4.4 * flick_pop
        - 5.6 * slap_hit + 3.2 * rack_pull - 5.2 * rack_slam
    )
    d_pitch = env * (
        +1.8 * snap_ant + 3.4 * snap_cant + 3.2 * dock_slam - 1.6 * brace_pul
        + 3.0 * ram_surge + 4.2 * clunk_hit - 2.6 * flick_pop
        - 2.8 * slap_hit - 3.6 * rack_pull + 4.0 * rack_slam
    )
    d_yaw = env * (
        +1.8 * snap_cant - 1.8 * dock_slam - 1.6 * ram_surge - 2.0 * clunk_hit
        + 1.6 * flick_pop + 2.2 * slap_hit - 1.4 * rack_slam
    )
    # Translation punch in UE component space (+X right, -Y forward, +Z up)
    d_pos = env[:, None] * (
        np.array([-0.5, +1.8, -0.7]) * snap_ant[:, None]
        + np.array([+0.8, +2.6, -2.2]) * snap_cant[:, None]
        + np.array([+0.9, -0.8, -1.9]) * dock_slam[:, None]
        + np.array([-0.4, +1.2, +0.9]) * brace_pul[:, None]
        + np.array([+1.1, -2.2, -1.4]) * ram_surge[:, None]
        + np.array([+1.2, -2.0, -2.3]) * clunk_hit[:, None]
        + np.array([-0.9, +1.4, +1.6]) * flick_pop[:, None]
        + np.array([+1.4, +0.8, -2.1]) * slap_hit[:, None]
        + np.array([-0.6, +2.6, -1.2]) * rack_pull[:, None]
        + np.array([+0.9, -2.4, -1.8]) * rack_slam[:, None]
    )

    # 2. Build Upgraded 103-bone Local Tracks
    L_out = L_src.copy()
    G_new_rt = np.zeros((T, 4, 4), dtype="d")
    sh_in_rt_dock_p = unit_R(G_src[43, i_rt]).T @ (G_src[43, i_sh, :3, 3] - G_src[43, i_rt, :3, 3])
    sh_in_rt_dock_R = unit_R(G_src[43, i_rt]).T @ unit_R(G_src[43, i_sh])

    # Precompute tube flick release pose at f=74 for seamless ballistic throw (hidden at f=74 in UE when physics drop spawns!)
    rt_scl = np.linalg.norm(G_src[0, i_rt, :3, :3], axis=0)
    sh_scl = np.linalg.norm(G_src[0, i_sh, :3, :3], axis=0)
    mg_scl = np.linalg.norm(G_src[0, i_mg, :3, :3], axis=0)

    # Open hand finger target for flick release
    bind_f = {fn: unit_R(L_REF[IDX[fn]]) for fn in LEFT_FINGERS}
    grasp_f = {fn: unit_R(L_src[43, IDX[fn]]) for fn in LEFT_FINGERS}
    idle_f = {fn: unit_R(L_idle0[IDX[fn]]) for fn in LEFT_FINGERS}
    open_f = {fn: slerp_R(bind_f[fn], grasp_f[fn], 0.25) for fn in LEFT_FINGERS}
    hl_in_rt_idle_p = unit_R(G_id0[i_rt]).T @ (G_id0[i_hl, :3, 3] - G_id0[i_rt, :3, 3])
    hl_in_rt_idle_R = unit_R(G_id0[i_rt]).T @ unit_R(G_id0[i_hl])
    hr_in_rt_idle_p = unit_R(G_id0[i_rt]).T @ (G_id0[i_hr, :3, 3] - G_id0[i_rt, :3, 3])
    hr_in_rt_idle_R = unit_R(G_id0[i_rt]).T @ unit_R(G_id0[i_hr])
    arm_bone_indices = {
        IDX[f"{b}_{s}"]
        for s in ("l", "r")
        for b in ("clavicle", "upperarm", "upperarm_twist_01", "upperarm_twist_02",
                  "lowerarm", "lowerarm_twist_02", "lowerarm_twist_01", "hand")
    }
    skip_tail_blend = arm_bone_indices | {i_rt, i_sh, i_mg}
    TAIL_FRAMES = 12  # Smooth C2 quintic convergence into exact idle[0] over final 0.20s (zero 1-frame snap!)

    for i in range(T):
        ti = float(t[i])
        w_end = float(q5((i - (T - 1 - TAIL_FRAMES)) / float(TAIL_FRAMES))) if i >= T - 1 - TAIL_FRAMES else 0.0
        # Apply COD kinetic overlay to WPN_root (in UE component space around WPN_root pivot)
        R_rt0 = unit_R(G_src[i, i_rt]); p_rt0 = G_src[i, i_rt, :3, 3]
        # Local Euler overlay: pitch around +X, roll around -Y (gun barrel axis!), yaw around +Z
        dR_gun = (Rotation.from_euler("z", d_yaw[i], degrees=True).as_matrix()
                  @ Rotation.from_euler("x", d_pitch[i], degrees=True).as_matrix()
                  @ Rotation.from_euler("y", -d_roll[i], degrees=True).as_matrix())
        R_rt = dR_gun @ R_rt0
        p_rt = p_rt0 + d_pos[i]
        if w_end > 0.0:
            p_rt = p_rt * (1.0 - w_end) + G_id0[i_rt, :3, 3] * w_end
            R_rt = slerp_R(R_rt, unit_R(G_id0[i_rt]), w_end)

        # Smoothly converge non-arm/non-prop local bones (spine, fingers, WPN_bolt, WPN_Trigger, etc.) into L_idle0
        if w_end > 0.0:
            for bi in range(len(NAMES)):
                if bi in skip_tail_blend:
                    continue
                sc_a = np.linalg.norm(L_out[i, bi, :3, :3], axis=0)
                sc_b = np.linalg.norm(L_idle0[bi, :3, :3], axis=0)
                sc_m = sc_a * (1.0 - w_end) + sc_b * w_end
                L_out[i, bi, :3, 3] = L_out[i, bi, :3, 3] * (1.0 - w_end) + L_idle0[bi, :3, 3] * w_end
                L_out[i, bi, :3, :3] = slerp_R(unit_R(L_out[i, bi]), unit_R(L_idle0[bi]), w_end) * sc_m[None, :]

        G_cur = fk_all(L_out[i:i + 1])[0] if w_end > 0.0 else G_src[i].copy()
        G_cur[i_rt, :3, 3] = p_rt; G_cur[i_rt, :3, :3] = R_rt * rt_scl[None, :]
        L_out[i, i_rt] = np.linalg.inv(G_cur[PARS[i_rt]]) @ G_cur[i_rt]
        G_new_rt[i] = G_cur[i_rt]

        # Propagate gun children (WPN_bolt, WPN_Load, WPN_Trigger, etc.) rigidly with new WPN_root!
        for bi in range(len(NAMES)):
            if PARS[bi] == i_rt and bi != i_mg:
                G_cur[bi] = G_cur[i_rt] @ L_out[i, bi]

        # Upgrade WPN_Shell (speedloader tube) trajectory:
        #   - f < 37: keep original offscreen pouch draw + add sweeping athletic arc & oblique throat seek!
        #   - f=37..43: crisp 3f oblique seek -> 3f snap-dock into exact funnel throat!
        #   - f=43..66: 100.000% coaxially locked to live moving WPN_root funnel!
        #   - f=66..70: straight 4.6 cm coaxial unseat off funnel lip
        #   - f=70..74: explosive outward-downward wrist-flick to release velocity!
        #   - f > 74: tube hidden (handed over to WeaponMagazineDrop SM_M870_Speedloader_Dropped!), tuck offscreen!
        R_dock_i = R_rt @ sh_in_rt_dock_R
        p_dock_i = p_rt + R_rt @ sh_in_rt_dock_p
        # Tube axis in UE: +Y_sh points REARWARD (toward handle), -Y_sh points FORWARD (into mouth)
        if ti < 37.0 / 60.0:
            # Carry original draw pose with updated WPN_root delta + lively curved sweep arc
            u_arc = float(smoothstep(16.0 / 60.0, 37.0 / 60.0, ti))
            arc_off = np.array([-3.2 * math.sin(math.pi * u_arc), +2.5 * math.sin(math.pi * u_arc), -2.4 * math.sin(math.pi * u_arc)])
            R_sh = dR_gun @ unit_R(G_src[i, i_sh])
            p_sh = G_src[i, i_sh, :3, 3] + d_pos[i] + arc_off
        elif ti < T_DOCK:
            # 3f oblique seek (37..40) -> 3f razor-sharp snap-dock (40..43)!
            u = (ti - 37.0 / 60.0) / (T_DOCK - 37.0 / 60.0)
            u_snap = 0.20 * u + 0.80 * (u ** 1.9)  # accelerates right into funnel bite!
            p_pre = p_dock_i + R_dock_i @ np.array([-0.4, +3.4, -0.5])
            R_pre = R_dock_i @ Rotation.from_euler("z", -5.5, degrees=True).as_matrix()
            p_sh = p_pre * (1.0 - u_snap) + p_dock_i * u_snap
            R_sh = slerp_R(R_pre, R_dock_i, u_snap)
        elif ti <= T_UNSEAT:
            R_sh = R_dock_i; p_sh = p_dock_i
        elif ti <= T_UNSEAT_M:
            # Straight 4.6 cm coaxial pull clear of funnel lip
            u = float(q5((ti - T_UNSEAT) / (T_UNSEAT_M - T_UNSEAT)))
            p_sh = p_dock_i + R_dock_i @ np.array([0.0, +4.6 * u, -0.4 * u])
            R_sh = R_dock_i
        elif ti <= T_DROP:
            # Explosive 4-frame outward-downward wrist flick (builds real toss momentum for physical drop!)
            u = (ti - T_UNSEAT_M) / (T_DROP - T_UNSEAT_M)
            u_fl = u ** 1.35
            p_un = p_dock_i + R_dock_i @ np.array([0.0, +4.6, -0.4])
            p_fl = p_dock_i + R_dock_i @ np.array([+3.8, +8.2, -5.2]) + np.array([-5.5, -2.0, -5.5])
            R_fl = R_dock_i @ Rotation.from_euler("xz", [-22.0, +18.0], degrees=True).as_matrix()
            p_sh = p_un * (1.0 - u_fl) + p_fl * u_fl
            R_sh = slerp_R(R_dock_i, R_fl, u_fl)
        else:
            # Post-drop: continue ballistic drop cleanly (in case previewed without physics drop; hidden in-game at f=74!)
            dt = ti - T_DROP
            p_fl_ref = p_dock_i + R_dock_i @ np.array([+3.8, +8.2, -5.2]) + np.array([-5.5, -2.0, -5.5])
            R_fl_ref = R_dock_i @ Rotation.from_euler("xz", [-22.0, +18.0], degrees=True).as_matrix()
            p_sh = p_fl_ref + np.array([-130.0, -35.0, -145.0]) * dt + np.array([0.0, 0.0, -490.0]) * (dt * dt)
            R_sh = Rotation.from_rotvec(unit(np.array([-0.3, -0.8, 0.5])) * math.radians(320.0 * dt)).as_matrix() @ R_fl_ref

        G_cur[i_sh, :3, 3] = p_sh; G_cur[i_sh, :3, :3] = R_sh * sh_scl[None, :]
        L_out[i, i_sh] = np.linalg.inv(G_cur[PARS[i_sh]]) @ G_cur[i_sh]

        # Exact coaxial plunger bone (WPN_SOCKET_Magazine) locked inside WPN_Shell!
        y_slide = 25.50 - 21.50 * s_ram[i]  # 25.50 cm -> 4.00 cm exact!
        p_mg_loc = np.array([p_mg_in_sh_base[0], y_slide, p_mg_in_sh_base[2]], dtype="d")
        p_mg = p_sh + R_sh @ p_mg_loc
        R_mg = R_sh @ R_mg_in_sh
        G_cur[i_mg, :3, 3] = p_mg; G_cur[i_mg, :3, :3] = R_mg * mg_scl[None, :]
        L_out[i, i_mg] = np.linalg.inv(G_cur[PARS[i_mg]]) @ G_cur[i_mg]

        # Right arm: rigidly track new WPN_root hand_r target!
        hr_rel_p = hr_in_rt_p * (1.0 - w_end) + hr_in_rt_idle_p * w_end
        hr_rel_R = slerp_R(hr_in_rt_R, hr_in_rt_idle_R, w_end) if w_end > 0.0 else hr_in_rt_R
        hr_p = p_rt + R_rt @ hr_rel_p
        hr_R = R_rt @ hr_rel_R
        cr_p = G_src[i, i_cr, :3, 3] * (1.0 - w_end) + G_id0[i_cr, :3, 3] * w_end
        ur_p = G_src[i, i_ur, :3, 3] * (1.0 - w_end) + G_id0[i_ur, :3, 3] * w_end
        pole_r = G_src[i, i_lr, :3, 3] * (1.0 - w_end) + G_id0[i_lr, :3, 3] * w_end
        solve_right(L_out[i], G_cur, cr_p, ur_p, hr_p, hr_R, pole_r)

        # Left arm:
        #   - f=20..74: rigidly locked to plunger T-handle (WPN_SOCKET_Magazine) -> ZERO slip during ram & flick!
        #   - f=74..87: brisk athletic C2 arc directly back onto pump forend (slap-catch!) without chasing tube down!
        #   - f >= 87: rides live WPN_bolt (with pump rack intact on loader_empty!)
        if 16 <= i <= 74:
            # Blend from original draw into rigid plunger lock over f=16..22, then 100% rigid through f=74!
            w_lk = float(smoothstep(16.0, 21.0, float(i)))
            hl_t_p = p_mg + R_mg @ hl_in_mg_p
            hl_t_R = R_mg @ hl_in_mg_R
            hl_orig_p = G_src[i, i_hl, :3, 3] + d_pos[i]
            hl_orig_R = dR_gun @ unit_R(G_src[i, i_hl])
            hl_p = hl_orig_p * (1.0 - w_lk) + hl_t_p * w_lk
            hl_R = slerp_R(hl_orig_R, hl_t_R, w_lk)
            # Natural low elbow hint
            pole_l = G_src[i, i_ll, :3, 3] + d_pos[i] * 0.5 + np.array([0.0, 0.0, -3.5 * s_ram[i]])
            solve_left(L_out[i], G_cur, G_src[i, i_cl, :3, 3], G_src[i, i_ul, :3, 3], hl_p, hl_R, pole_l)
            # Open fingers slightly right on the last 2 flick frames (f=72..74) to visually release the tube!
            if i >= 72:
                wo = float(smoothstep(71.5, 74.0, float(i)))
                for fn in LEFT_FINGERS:
                    bi = IDX[fn]; sl = np.linalg.norm(L_REF[bi, :3, :3], axis=0)
                    L_out[i, bi, :3, :3] = slerp_R(grasp_f[fn], open_f[fn], wo) * sl[None, :]
        elif 74 < i < 88:
            # Snap-return C2 arc from flick release straight onto live moving pump forend!
            u = float(q5((i - 74.0) / 14.0))
            # Release start point (computed at f=74 in gun-relative space so it stays seamless)
            p_rel = p_mg + R_mg @ hl_in_mg_p if i == 75 else None
            # Target: original clip's left hand on live WPN_bolt (transformed with dR_gun/d_pos!)
            hl_tgt_p = p_rt + R_rt @ (unit_R(G_src[i, i_rt]).T @ (G_src[i, i_hl, :3, 3] - G_src[i, i_rt, :3, 3]))
            hl_tgt_R = R_rt @ (unit_R(G_src[i, i_rt]).T @ unit_R(G_src[i, i_hl]))
            if i == 75:
                # Cache exact f=74 solved hand_l world pose
                G74 = fk_all(L_out[74:75])[0]
                p74 = G74[i_hl, :3, 3].copy(); R74 = unit_R(G74[i_hl]).copy()
            mid_arc = 0.5 * (p74 + hl_tgt_p) + np.array([-3.8, +2.5, -4.2])
            hl_p = ((1 - u) ** 2) * p74 + 2 * (1 - u) * u * mid_arc + (u ** 2) * hl_tgt_p
            hl_R = slerp_R(R74, hl_tgt_R, u)
            pole_l = G_src[i, i_ll, :3, 3] + d_pos[i] * 0.5
            solve_left(L_out[i], G_cur, G_src[i, i_cl, :3, 3], G_src[i, i_ul, :3, 3], hl_p, hl_R, pole_l)
            # Fingers transition smoothly open -> idle grip right as palm slaps the forend!
            wf = float(smoothstep(0.25, 0.95, u))
            for fn in LEFT_FINGERS:
                bi = IDX[fn]; sl = np.linalg.norm(L_REF[bi, :3, :3], axis=0)
                L_out[i, bi, :3, :3] = slerp_R(open_f[fn], idle_f[fn], wf) * sl[None, :]
        else:
            # Start (<16) and Return/Pump (>=88): carry left hand cleanly with gun overlay!
            if i >= 88:
                hl_rel_src_p = unit_R(G_src[i, i_rt]).T @ (G_src[i, i_hl, :3, 3] - G_src[i, i_rt, :3, 3])
                hl_rel_src_R = unit_R(G_src[i, i_rt]).T @ unit_R(G_src[i, i_hl])
                hl_rel_p = hl_rel_src_p * (1.0 - w_end) + hl_in_rt_idle_p * w_end
                hl_rel_R = slerp_R(hl_rel_src_R, hl_in_rt_idle_R, w_end) if w_end > 0.0 else hl_rel_src_R
                hl_p = p_rt + R_rt @ hl_rel_p
                hl_R = R_rt @ hl_rel_R
                cl_p = G_src[i, i_cl, :3, 3] * (1.0 - w_end) + G_id0[i_cl, :3, 3] * w_end
                ul_p = G_src[i, i_ul, :3, 3] * (1.0 - w_end) + G_id0[i_ul, :3, 3] * w_end
                pole_l = (G_src[i, i_ll, :3, 3] + d_pos[i] * 0.5) * (1.0 - w_end) + G_id0[i_ll, :3, 3] * w_end
                solve_left(L_out[i], G_cur, cl_p, ul_p, hl_p, hl_R, pole_l)
            elif i > 0:
                w_st = float(q5(min(i, 8) / 8.0))
                hl_p = G_src[i, i_hl, :3, 3] + d_pos[i] * (1.0 - smoothstep(4.0, 14.0, float(i)))
                hl_R = unit_R(G_src[i, i_hl])
                pole_l = G_id0[i_ll, :3, 3] * (1.0 - w_st) + G_src[i, i_ll, :3, 3] * w_st
                solve_left(L_out[i], G_cur, G_src[i, i_cl, :3, 3], G_src[i, i_ul, :3, 3], hl_p, hl_R, pole_l)

    # Exact 0.0000 cm start & end lock to idle[0]!
    L_out[0] = L_idle0.copy()
    L_out[-1] = L_idle0.copy()

    # 3. Author Synced COD MW19 Punchy 60 Hz Camera Track (encoded as int16 quat xyz/32767 for M870MW19Camera.inl!)
    #    Matches UE M870MW19Camera coordinate convention (X=Roll, Y=Pitch, Z=Yaw in Unreal FQuat camera space!)
    cam_pitch = env * (
        -0.55 * snap_ant - 1.35 * snap_cant - 0.95 * dock_slam + 0.35 * brace_pul
        - 0.75 * ram_surge - 1.35 * clunk_hit + 0.65 * flick_pop
        - 0.85 * slap_hit + 0.55 * rack_pull - 1.05 * rack_slam
    )
    cam_roll = env * (
        -0.45 * snap_ant + 1.25 * snap_cant + 1.15 * dock_slam - 0.30 * brace_pul
        + 0.70 * ram_surge + 1.25 * clunk_hit - 0.75 * flick_pop
        - 0.95 * slap_hit + 0.45 * rack_pull - 0.85 * rack_slam
    )
    cam_yaw = env * (
        +0.35 * snap_cant - 0.45 * dock_slam - 0.40 * ram_surge - 0.55 * clunk_hit
        + 0.45 * flick_pop + 0.50 * slap_hit - 0.40 * rack_slam
    )
    cam_samples = []
    for i in range(T):
        # FRotator(Pitch, Yaw, Roll) -> FQuat in UE (X=Roll, Y=Pitch, Z=Yaw)
        q = Rotation.from_euler("xyz", [cam_roll[i], cam_pitch[i], cam_yaw[i]], degrees=True).as_quat()
        if q[3] < 0: q = -q
        cam_samples.append([int(round(q[0] * 32767)), int(round(q[1] * 32767)), int(round(q[2] * 32767))])

    out_npz = OUT_DIR / f"A_M870_MW19_{cname}.npz"
    pack_npz(L_out, out_npz, fps=fps)

    # Audit bone lengths, coaxial rail lock, exact seams, and tail frame continuity!
    G_chk = fk_all(L_out)
    l1_l = float(np.linalg.norm(P_REF[IDX["lowerarm_l"]] - P_REF[IDX["upperarm_l"]]))
    l2_l = float(np.linalg.norm(P_REF[IDX["hand_l"]] - P_REF[IDX["lowerarm_l"]]))
    l1_r = float(np.linalg.norm(P_REF[IDX["lowerarm_r"]] - P_REF[IDX["upperarm_r"]]))
    l2_r = float(np.linalg.norm(P_REF[IDX["hand_r"]] - P_REF[IDX["lowerarm_r"]]))
    err_l = max(
        float(np.max(np.abs(np.linalg.norm(G_chk[:, i_ll, :3, 3] - G_chk[:, i_ul, :3, 3], axis=-1) - l1_l)) / l1_l * 100.0),
        float(np.max(np.abs(np.linalg.norm(G_chk[:, i_hl, :3, 3] - G_chk[:, i_ll, :3, 3], axis=-1) - l2_l)) / l2_l * 100.0),
    )
    err_r = max(
        float(np.max(np.abs(np.linalg.norm(G_chk[:, i_lr, :3, 3] - G_chk[:, i_ur, :3, 3], axis=-1) - l1_r)) / l1_r * 100.0),
        float(np.max(np.abs(np.linalg.norm(G_chk[:, i_hr, :3, 3] - G_chk[:, i_lr, :3, 3], axis=-1) - l2_r)) / l2_r * 100.0),
    )
    # Check coaxial XZ lock of plunger in WPN_Shell across f=43..74
    xz_errs = []
    for f in range(43, 75):
        pr = unit_R(G_chk[f, i_sh]).T @ (G_chk[f, i_mg, :3, 3] - G_chk[f, i_sh, :3, 3])
        xz_errs.append(math.hypot(pr[0] - p_mg_in_sh_base[0], pr[2] - p_mg_in_sh_base[2]))
    # Check last-frame local & component step across all non-prop bones (must be near zero!)
    tail_dp, tail_da, tail_da_b = 0.0, 0.0, ""
    for bi, bn in enumerate(NAMES):
        if bi in (i_sh, i_mg):
            continue
        dp = float(np.linalg.norm(G_chk[-1, bi, :3, 3] - G_chk[-2, bi, :3, 3]))
        da_g = math.degrees(float(np.linalg.norm(Rotation.from_matrix(unit_R(G_chk[-1, bi]) @ unit_R(G_chk[-2, bi]).T).as_rotvec())))
        da_l = math.degrees(float(np.linalg.norm(Rotation.from_matrix(unit_R(L_out[-1, bi]) @ unit_R(L_out[-2, bi]).T).as_rotvec())))
        tail_dp = max(tail_dp, dp)
        if max(da_g, da_l) > tail_da:
            tail_da, tail_da_b = max(da_g, da_l), bn
    s0 = float(np.linalg.norm(G_chk[0, i_hl, :3, 3] - G_id0[i_hl, :3, 3]))
    s1 = float(np.linalg.norm(G_chk[-1, i_hl, :3, 3] - G_id0[i_hl, :3, 3]))
    assert err_l < 0.005 and err_r < 0.005, f"Bone length err too high: L={err_l:.4f}% R={err_r:.4f}%"
    assert tail_dp < 0.05 and tail_da < 0.50, f"Tail snap detected on {cname}: dp={tail_dp:.4f}cm da={tail_da:.3f}deg({tail_da_b})"
    print(f"  UPGRADED {cname:14s} | keys={T:3d} lenErr=[L:{err_l:.5f}%,R:{err_r:.5f}%] maxXZ_lock={max(xz_errs):.4f}cm seam=[{s0:.4f},{s1:.4f}]cm tailStep=({tail_dp:.4f}cm,{tail_da:.3f}deg:{tail_da_b})", flush=True)
    return cam_samples


def main():
    L_idle, fps = load_dump("idle")
    L_ln, _ = load_dump("loader_normal")
    L_le, _ = load_dump("loader_empty")

    cam_tac = upgrade_clip("loader_normal", L_ln, L_idle[0], is_empty=False, fps=fps)
    cam_emp = upgrade_clip("loader_empty", L_le, L_idle[0], is_empty=True, fps=fps)
    (OUT_DIR / "speedloader_cod_r6_camera.json").write_text(
        json.dumps({"SpeedloadTac": cam_tac, "SpeedloadEmpty": cam_emp}, indent=2), encoding="utf8"
    )
    print("SPEEDLOADER_COD_R6_DONE", flush=True)


if __name__ == "__main__":
    main()
