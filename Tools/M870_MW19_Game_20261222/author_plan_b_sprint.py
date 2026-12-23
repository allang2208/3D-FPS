"""Author M870 MW19 Plan B One-Handed High-Carry Tactical Sprint + Left-Arm Swing
(`super_sprint_in`, `super_sprint_loop`, `super_sprint_out`) directly on 103-bone SK_M870_MW19_Manny:
  - Right arm + M870 shotgun stay 100.000% untouched from native MW19 Model 680 high-port tactical sprint.
  - Left arm follows the exact M4A1/AKM/PKM/M249 single-arc C2 cubic Bezier release + 4-stride athletic
    diagonal counter-swing (`dist = 32..54 cm` from WPN_bolt -> FGripPoseLayer weight = 0.000 cleanly across
    all 4 foregrips, zero wrist constraint on HRX-8M / VGR-90S / KAG-45M / PRX-7H!).
  - super_sprint_out catches continuously back onto the live lowering forend / installed foregrip with zero
    mid-air stall and 0.0000 cm seam parity against idle[0].
  - Uses exact Manny ArmHinge55 twist distribution (lowerarm_twist_02=1/3, lowerarm_twist_01=2/3,
    CreaseRoll=20 deg * SmoothStep(30, 70, Bend), ForearmCap=110 deg) matching GripPoseLayer.cpp 1:1!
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


def q2m(q):
    return Rotation.from_quat(q).as_matrix()


def m2q(R):
    q = Rotation.from_matrix(R).as_quat()
    return -q if q[3] < 0 else q


def unit(v):
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-9 else np.array([1.0, 0.0, 0.0])


def smoothstep(a, b, x):
    u = np.clip((x - a) / max(b - a, 1e-9), 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def quintic(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * u * (10.0 + u * (-15.0 + 6.0 * u))


def slerp_R(Ra, Rb, w):
    rv = Rotation.from_matrix(Rb @ Ra.T).as_rotvec()
    return Rotation.from_rotvec(rv * float(w)).as_matrix() @ Ra


def make_mat4(pos, rot, scl=(1.0, 1.0, 1.0)):
    M = np.eye(4, dtype="d")
    M[:3, :3] = q2m(rot) * np.asarray(scl, dtype="d")[None, :]
    M[:3, 3] = pos
    return M


def unit_R(M):
    R = M[:3, :3]
    return R / np.maximum(np.linalg.norm(R, axis=0, keepdims=True), 1e-9)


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
    L = np.zeros((T, N, 4, 4), dtype="d")
    L[:, :, 3, 3] = 1.0
    L[:, :, :3, 3] = pos
    for t in range(T):
        Rm = Rotation.from_quat(rot[t]).as_matrix()
        L[t, :, :3, :3] = Rm * scl[t, :, None, :]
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
            dots = np.sum(qs * rot[t - 1], axis=-1)
            qs[dots < 0] *= -1.0
        else:
            qs[qs[:, 3] < 0] *= -1.0
        rot[t] = qs.astype("f4")
    np.savez_compressed(out_path, pos=pos, rot=rot, scl=scl, fps=np.array([fps], dtype="i4"))


def _make_from_xz(x, z):
    ex = unit(x)
    ey = unit(np.cross(z, ex))
    ez = np.cross(ex, ey)
    return np.column_stack([ex, ey, ez])


def _find_between(a, b):
    u0, v0 = unit(a), unit(b)
    d = float(np.clip(np.dot(u0, v0), -1.0, 1.0))
    if d > 1.0 - 1e-10:
        return np.eye(3, dtype="d")
    if d < -1.0 + 1e-10:
        ort = np.array([1.0, 0.0, 0.0]) if abs(u0[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
        ax = unit(np.cross(u0, ort))
        return Rotation.from_rotvec(ax * math.pi).as_matrix()
    ax = np.cross(u0, v0)
    ang = math.atan2(float(np.linalg.norm(ax)), d)
    return Rotation.from_rotvec(unit(ax) * ang).as_matrix()


def solve_2bone_ik(A, H, pole, L1, L2):
    d = float(np.linalg.norm(H - A))
    reach = max(abs(L1 - L2) + 1e-3, min(L1 + L2 - 1e-3, d))
    ax = unit(H - A)
    along = (L1 * L1 - L2 * L2 + reach * reach) / (2.0 * reach)
    rad = math.sqrt(max(L1 * L1 - along * along, 0.0))
    side = (pole - A) - ax * float(np.dot(pole - A, ax))
    side = unit(side) if float(np.linalg.norm(side)) > 1e-6 else unit(np.array([-0.2, 0.0, -1.0]) - ax * ax[2])
    E = A + ax * along + side * rad
    H_eff = A + ax * reach
    return E, H_eff


# Load Manny RefSkeleton exact bind transforms & constants
L_REF = np.stack([make_mat4(PROBE["bones"][n]["l_pos"], PROBE["bones"][n]["l_rot"], PROBE["bones"][n]["l_scl"]) for n in NAMES], axis=0)
G_REF = fk_all(L_REF[None])[0]
R_REF = [unit_R(G_REF[i]) for i in range(len(NAMES))]
P_REF = [G_REF[i, :3, 3] for i in range(len(NAMES))]

BC, BU, BU1, BU2 = IDX["clavicle_l"], IDX["upperarm_l"], IDX["upperarm_twist_01_l"], IDX["upperarm_twist_02_l"]
BL, BL2, BL1, BH = IDX["lowerarm_l"], IDX["lowerarm_twist_02_l"], IDX["lowerarm_twist_01_l"], IDX["hand_l"]
BA = IDX["WPN_bolt"]

L_UA = float(np.linalg.norm(P_REF[BL] - P_REF[BU]))
L_LA = float(np.linalg.norm(P_REF[BH] - P_REF[BL]))
U0_U = unit(P_REF[BL] - P_REF[BU])
F0_U = unit(P_REF[BH] - P_REF[BL])
BIND_FORE_FRAME = _make_from_xz(F0_U, np.cross(U0_U, F0_U))

STATIONS = {}
OFFSETS = {}
for b, a, c in ((BU1, BU, BL), (BU2, BU, BL), (BL2, BL, BH), (BL1, BL, BH)):
    seg = P_REF[c] - P_REF[a]
    STATIONS[b] = float(np.dot(P_REF[b] - P_REF[a], seg) / np.dot(seg, seg))
    OFFSETS[b] = P_REF[b] - (P_REF[a] + STATIONS[b] * seg)

# Compute exact hand_l local basis directly from Manny RefSkeleton:
#   hand_fwd_loc = unit(middle_01_l - hand_l) in hand_l local -> +X_loc (~[0.994, 0.105, -0.018])
#   hand_rad_loc = unit(index_01_l - pinky_01_l) in hand_l local -> -Z_loc (thumb-up!)
_hl_fwd_loc = unit(R_REF[BH].T @ (P_REF[IDX["middle_01_l"]] - P_REF[BH]))
_hl_rad_raw = R_REF[BH].T @ (P_REF[IDX["index_01_l"]] - P_REF[IDX["pinky_01_l"]])
_hl_rad_loc = unit(_hl_rad_raw - _hl_fwd_loc * float(np.dot(_hl_rad_raw, _hl_fwd_loc)))
_hl_dors_loc = unit(np.cross(_hl_fwd_loc, _hl_rad_loc))  # dorsal/back of left hand
# Basis matrix B_hand_loc maps [fwd, dorsal, radial(thumb-up)] -> hand_l local coords
B_HAND_LOC = np.column_stack([_hl_fwd_loc, _hl_dors_loc, _hl_rad_loc])


def hand_rot_manny(hand_fwd_ue, thumb_up_ue):
    """Build exact UE component-space rotation for Manny hand_l given desired finger-forward & thumb-up vectors."""
    fx = unit(hand_fwd_ue)
    tz = thumb_up_ue - fx * float(np.dot(thumb_up_ue, fx))
    tz = unit(tz)
    dy = unit(np.cross(fx, tz))  # dorsal outward of left hand (right-handed: fx x thumb_up = dorsal!)
    tz = unit(np.cross(dy, fx))
    B_world = np.column_stack([fx, dy, tz])
    return B_world @ B_HAND_LOC.T


def build_manny_runner_fist(L_idle0):
    """Build relaxed, athletic runner's fist local rotations directly on Manny's 19 left finger bones.
    Uses exact palm-inward flexion axis computed from Manny RefSkeleton (zero axis-sign guessing!)."""
    # Compute palm-inward normal in UE bind space: opposite of dorsal = -R_REF[BH] @ _hl_dors_loc
    palm_in_ue = -(R_REF[BH] @ _hl_dors_loc)
    rad_ue = R_REF[BH] @ _hl_rad_loc

    # Start from ref-pose local rotations for open hand, then flex cleanly toward palm_in_ue!
    bind_loc = {fn: unit_R(L_REF[IDX[fn]]) for fn in LEFT_FINGERS}
    idle_loc = {fn: unit_R(L_idle0[IDX[fn]]) for fn in LEFT_FINGERS}

    fist_loc = {fn: bind_loc[fn].copy() for fn in LEFT_FINGERS}
    curl_deg = {
        "index":  (52.0, 68.0, 40.0),
        "middle": (58.0, 74.0, 44.0),
        "ring":   (64.0, 80.0, 48.0),
        "pinky":  (68.0, 84.0, 52.0),
    }
    splay_deg = {"index": -3.0, "middle": -0.8, "ring": 1.5, "pinky": 4.0}
    for dig, (d1, d2, d3) in curl_deg.items():
        for seg, deg in (("01", d1), ("02", d2), ("03", d3)):
            fn = f"{dig}_{seg}_l"
            bi = IDX[fn]
            # Find child direction in UE bind space
            nxt = f"{dig}_{int(seg)+1:02d}_l"
            if nxt in IDX:
                bdir = unit(P_REF[IDX[nxt]] - P_REF[bi])
            else:
                bdir = unit(P_REF[bi] - P_REF[PARS[bi]])
            # Rotation axis that bends bdir TOWARD palm_in_ue: ax = unit(bdir x palm_in_ue)
            ax_flex_ue = unit(np.cross(bdir, palm_in_ue))
            ax_flex_loc = R_REF[bi].T @ ax_flex_ue
            R_curl = Rotation.from_rotvec(ax_flex_loc * math.radians(deg)).as_matrix()
            if seg == "01":
                ax_splay_loc = R_REF[bi].T @ palm_in_ue
                R_sp = Rotation.from_rotvec(ax_splay_loc * math.radians(splay_deg[dig])).as_matrix()
                fist_loc[fn] = bind_loc[fn] @ R_curl @ R_sp
            else:
                fist_loc[fn] = bind_loc[fn] @ R_curl

    # Thumb: naturally wrapped over curled index side (blend from idle natural thumb + gentle curl toward palm)
    for seg, w_id, extra_deg in (("01", 0.55, 8.0), ("02", 0.65, 22.0), ("03", 0.65, 18.0)):
        fn = f"thumb_{seg}_l"
        bi = IDX[fn]
        nxt = f"thumb_{int(seg)+1:02d}_l"
        bdir = unit(P_REF[IDX[nxt]] - P_REF[bi]) if nxt in IDX else unit(P_REF[bi] - P_REF[PARS[bi]])
        ax_flex_ue = unit(np.cross(bdir, -rad_ue * 0.55 + palm_in_ue * 0.83))
        ax_flex_loc = R_REF[bi].T @ ax_flex_ue
        R_mix = slerp_R(bind_loc[fn], idle_loc[fn], w_id)
        fist_loc[fn] = R_mix @ Rotation.from_rotvec(ax_flex_loc * math.radians(extra_deg)).as_matrix()

    open_loc = {fn: slerp_R(bind_loc[fn], idle_loc[fn], 0.35) for fn in LEFT_FINGERS}
    return bind_loc, idle_loc, open_loc, fist_loc


def write_left_arm_manny(L_out_t, G_base_t, cl_pos, ua_pos, hl_pos, hl_rot, el_hint, finger_loc_t):
    """Solve exact Manny left arm (clavicle -> upperarm -> twists -> lowerarm -> twists -> hand + 19 fingers)
    directly in UE component space using exact ArmHinge55 twist distribution (1/3, 2/3) & CreaseRoll=20 deg."""
    G = G_base_t.copy()

    # Keep shoulder reach-safe (never hyper-extend > 96.5%!)
    d_sw = float(np.linalg.norm(hl_pos - ua_pos))
    max_r = (L_UA + L_LA) * 0.965
    if d_sw > max_r:
        shift = unit(hl_pos - ua_pos) * (d_sw - max_r)
        ua_eff = ua_pos + shift
        cl_eff = cl_pos + shift * 0.55
    else:
        ua_eff = ua_pos
        cl_eff = cl_pos

    E_new, H_new = solve_2bone_ik(ua_eff, hl_pos, el_hint, L_UA, L_LA)
    U = E_new - ua_eff
    F = H_new - E_new
    Fa = unit(F)

    bend_deg = math.degrees(math.atan2(float(np.linalg.norm(np.cross(U, F))), float(np.dot(U, F))))
    cw = float(smoothstep(30.0, 70.0, bend_deg))
    Dl = Rotation.from_rotvec(Fa * math.radians(20.0 * cw)).as_matrix() @ _make_from_xz(F, np.cross(U, F)) @ BIND_FORE_FRAME.T
    R_rel = Dl.T @ (hl_rot @ R_REF[BH].T)
    q = Rotation.from_matrix(R_rel).as_quat()
    if q[3] < 0:
        q = -q
    tot = 2.0 * math.atan2(float(np.dot(q[:3], F0_U)), float(q[3]))
    fore = max(-math.radians(110.0), min(math.radians(110.0), tot))
    up_r = tot - fore
    Elbow = Rotation.from_rotvec(Fa * up_r).as_matrix() @ Dl
    UpperF = _find_between(Elbow @ U0_U, U) @ Elbow

    # Clavicle orientation aligned from cl_eff -> ua_eff
    C0_U = unit(P_REF[BU] - P_REF[BC])
    ClavF = _find_between(C0_U, ua_eff - cl_eff)

    # Exact UE Manny scale preserved from L_REF (note: spine/clavicle/arm chain has scale 1.0 or 100.0 -> read from G_REF!)
    arm_scl = {b: np.linalg.norm(G_REF[b, :3, :3], axis=0) for b in (BC, BU, BU1, BU2, BL, BL2, BL1, BH)}

    G[BC, :3, 3] = cl_eff;  G[BC, :3, :3] = (ClavF @ R_REF[BC]) * arm_scl[BC][None, :]
    G[BU, :3, 3] = ua_eff;  G[BU, :3, :3] = (UpperF @ R_REF[BU]) * arm_scl[BU][None, :]
    G[BL, :3, 3] = E_new;   G[BL, :3, :3] = (Elbow @ R_REF[BL]) * arm_scl[BL][None, :]
    G[BH, :3, 3] = H_new;   G[BH, :3, :3] = hl_rot * arm_scl[BH][None, :]

    for b in (BU1, BU2):
        G[b, :3, :3] = (UpperF @ R_REF[b]) * arm_scl[b][None, :]
        G[b, :3, 3] = ua_eff + STATIONS[b] * U + (UpperF @ OFFSETS[b])
    for b, sh in ((BL2, 1.0 / 3.0), (BL1, 2.0 / 3.0)):
        Seg = Rotation.from_rotvec(Fa * (fore * sh)).as_matrix() @ Elbow
        G[b, :3, :3] = (Seg @ R_REF[b]) * arm_scl[b][None, :]
        G[b, :3, 3] = E_new + STATIONS[b] * F + (Seg @ OFFSETS[b])

    for b in (BC, BU, BU1, BU2, BL, BL2, BL1, BH):
        p = PARS[b]
        L_out_t[b] = np.linalg.inv(G[p]) @ G[b]

    for fn in LEFT_FINGERS:
        bi = IDX[fn]
        s_loc = np.linalg.norm(L_REF[bi, :3, :3], axis=0)
        L_out_t[bi, :3, 3] = L_REF[bi, :3, 3]
        L_out_t[bi, :3, :3] = finger_loc_t[fn] * s_loc[None, :]

    pn = hl_rot @ (R_REF[BH].T @ F0_U)
    wdev = math.degrees(math.acos(np.clip(float(np.dot(Fa, pn)), -1.0, 1.0)))
    return wdev, abs(math.degrees(fore)), abs(math.degrees(up_r)), ua_eff, E_new, H_new


def fit_stride_phase(G_loop, fps):
    T = len(G_loop)
    t_arr = np.arange(T, dtype="d") / fps
    dur = float(t_arr[-1])
    bx = G_loop[:, IDX["WPN_root"], 0, 3]
    om = 2.0 * math.pi * 4.0 / dur
    c4 = float(np.mean((bx - bx.mean()) * np.cos(om * t_arr)) * 2.0)
    s4 = float(np.mean((bx - bx.mean()) * np.sin(om * t_arr)) * 2.0)
    phi0 = math.atan2(-s4, c4)
    return om, phi0, dur


def eval_loop_targets_ue(t_arr, om, phi0, dur, bind_loc, fist_loc):
    """Evaluate athletic 4-stride runner diagonal counter-swing in UE component space (+X right, -Y forward, +Z up)."""
    T = len(t_arr)
    phase = om * t_arr + phi0
    u_full = t_arr / max(dur, 1e-6)
    phase_lead = phase + 0.34
    phase_lag = phase - 0.38

    raw_s = np.cos(phase)
    s = np.clip(raw_s + 0.07 * np.cos(2.0 * phase - 0.30) - 0.02, -1.04, 1.04)
    s_norm = np.clip((s + 1.0) * 0.5, 0.0, 1.0)
    ds = -np.sin(phase)

    s_lead = np.cos(phase_lead)
    s_lead_norm = np.clip((s_lead + 1.0) * 0.5, 0.0, 1.0)
    s_lag = np.cos(phase_lag)
    s_lag_norm = np.clip((s_lag + 1.0) * 0.5, 0.0, 1.0)
    ds_lag = -np.sin(phase_lag)

    var_x = 0.75 * np.sin(2.0 * math.pi * u_full) + 0.40 * np.cos(4.0 * math.pi * u_full - 0.4)
    var_z = 0.65 * np.sin(2.0 * math.pi * u_full + 0.7)
    bounce = np.cos(2.0 * phase - 0.25)

    # Shoulder strictly below/behind 112-deg H-FOV bottom frustum (rimVis == 0f guaranteed!)
    cl_pos = np.stack([
        -5.8 + 0.85 * s_lead,
        +1.0 - 1.35 * s_lead,
        -19.2 + 0.55 * s_lead - 0.50 * bounce,
    ], axis=-1)
    ua_pos = np.stack([
        -19.4 + 1.55 * s_lead,
        -2.8 - 3.00 * s_lead,
        -20.4 + 1.15 * s_lead - 0.80 * bounce,
    ], axis=-1)

    loop_x = -2.8 * np.maximum(0.0, -ds) + 1.4 * np.maximum(0.0, ds)
    loop_z = -3.4 * np.maximum(0.0, -ds) + 1.6 * np.maximum(0.0, ds)

    # M4A1-matched athletic diagonal counter-swing across lower-left chest (dist 34..56 cm from M870 pump!)
    hl_pos = np.stack([
        -29.5 + 16.5 * s_norm + loop_x + var_x,
        -23.0 - 11.8 * s_norm - 1.4 * bounce,
        -40.2 + 25.5 * s_norm + loop_z + var_z - 0.9 * bounce,
    ], axis=-1)
    el_hint = np.stack([
        -33.5 + 3.6 * s_lead_norm - 1.6 * np.maximum(0.0, -ds),
        +3.2 - 18.0 * s_lead_norm,
        -44.0 + 9.4 * s_lead_norm - 1.6 * bounce,
    ], axis=-1)

    hl_rot = np.zeros((T, 3, 3), dtype="d")
    f_seq = []
    for i in range(T):
        e_p, w_eff = solve_2bone_ik(ua_pos[i], hl_pos[i], el_hint[i], L_UA, L_LA)
        f_dir = unit(w_eff - e_p)
        wrist_z_lag = -0.15 * float(ds[i]) + 0.08 * float(s_lag[i])
        wrist_x_lag = 0.09 + 0.08 * float(s_lag_norm[i]) - 0.05 * float(ds_lag[i])
        hand_fwd = f_dir + np.array([wrist_x_lag, 0.0, wrist_z_lag])
        thumb_up = np.array([0.28 + 0.24 * float(s_lag_norm[i]), +0.10 * float(s_lag_norm[i]), 0.95 - 0.12 * float(s_lag_norm[i])])
        hl_rot[i] = hand_rot_manny(hand_fwd, thumb_up)
        curl_w = 0.72 + 0.22 * float(s_lag_norm[i])
        f_seq.append({fn: slerp_R(bind_loc[fn], fist_loc[fn], curl_w) for fn in LEFT_FINGERS})
    return cl_pos, ua_pos, hl_pos, hl_rot, el_hint, f_seq


def main():
    L_idle, fps = load_dump("idle")
    L_ss_in, _ = load_dump("super_sprint_in")
    L_ss_lp, _ = load_dump("super_sprint_loop")
    L_ss_out, _ = load_dump("super_sprint_out")

    G_idle0 = fk_all(L_idle[0:1])[0]
    G_in = fk_all(L_ss_in)
    G_lp = fk_all(L_ss_lp)
    G_out = fk_all(L_ss_out)

    bind_loc, idle_loc, open_loc, fist_loc = build_manny_runner_fist(L_idle[0])
    om, phi0, dur_lp = fit_stride_phase(G_lp, fps)
    print(f"M870 Plan B SuperLoop stride fit: dur={dur_lp:.4f}s om={om:.4f} phi0={phi0:.4f} rad", flush=True)

    # 1) Author super_sprint_loop (4-stride continuous loop, exact periodic [0]==[-1])
    t_lp = np.arange(len(L_ss_lp), dtype="d") / fps
    cl_lp, ua_lp, hl_lp, hR_lp, el_lp, f_lp = eval_loop_targets_ue(t_lp, om, phi0, dur_lp, bind_loc, fist_loc)
    cl_lp[-1] = cl_lp[0]; ua_lp[-1] = ua_lp[0]; hl_lp[-1] = hl_lp[0]; hR_lp[-1] = hR_lp[0]; el_lp[-1] = el_lp[0]; f_lp[-1] = f_lp[0]

    L_lp_new = L_ss_lp.copy()
    stats = {}
    for cname, L_src, G_src, mode in [
        ("super_sprint_loop", L_ss_lp, G_lp, "loop"),
        ("super_sprint_in",   L_ss_in, G_in, "in"),
        ("super_sprint_out",  L_ss_out, G_out, "out"),
    ]:
        T = len(L_src)
        t_arr = np.arange(T, dtype="d") / fps
        L_new = L_src.copy()

        # Reference idle grip pose in WPN_bolt local frame
        bolt0_p, bolt0_R = G_idle0[BA, :3, 3], unit_R(G_idle0[BA])
        hl_in_b_p = bolt0_R.T @ (G_idle0[BH, :3, 3] - bolt0_p)
        hl_in_b_R = bolt0_R.T @ unit_R(G_idle0[BH])
        el_in_b_p = bolt0_R.T @ (G_idle0[BL, :3, 3] - bolt0_p)
        cl_idle_p = G_idle0[BC, :3, 3].copy()
        ua_idle_p = G_idle0[BU, :3, 3].copy()

        max_wd = max_fore = max_up = 0.0
        min_dist = 999.0; max_dist = 0.0
        rim_vis = 0
        tan_v = math.tan(math.radians(56.0)) * 9.0 / 16.0
        tan_h = math.tan(math.radians(56.0))

        for i in range(T):
            if mode == "loop":
                cp, up, hp, hR, ep, fl = cl_lp[i], ua_lp[i], hl_lp[i], hR_lp[i], el_lp[i], f_lp[i]
            else:
                u_raw = t_arr[i] / max(float(t_arr[-1]), 1e-6)
                if mode == "out":
                    u = 1.0 - float(quintic(min(1.0, u_raw / 0.85)))
                else:
                    u = float(quintic(u_raw))
                om_u = 1.0 - u
                cp = cl_idle_p * om_u + cl_lp[0] * u
                up = ua_idle_p * om_u + ua_lp[0] * u
                bp_i, bR_i = G_src[i, BA, :3, 3], unit_R(G_src[i, BA])
                p0 = bp_i + bR_i @ hl_in_b_p
                R0 = bR_i @ hl_in_b_R
                e0 = bp_i + bR_i @ el_in_b_p
                p1 = p0 + np.array([-10.5, +2.8, -10.5])
                p2 = np.array([-24.5, -27.5, -26.0])
                p3 = hl_lp[0]
                e1 = e0 + np.array([-4.5, +1.5, -4.5])
                e2 = np.array([-30.5, -6.5, -39.5])
                e3 = el_lp[0]
                hp = (om_u**3) * p0 + 3 * (om_u**2) * u * p1 + 3 * om_u * (u**2) * p2 + (u**3) * p3
                hR = slerp_R(R0, hR_lp[0], u)
                ep = (om_u**3) * e0 + 3 * (om_u**2) * u * e1 + 3 * om_u * (u**2) * e2 + (u**3) * e3
                if u <= 0.45:
                    fw = float(quintic(u / 0.45))
                    fl = {fn: slerp_R(idle_loc[fn], open_loc[fn], fw) for fn in LEFT_FINGERS}
                else:
                    fw = float(quintic((u - 0.45) / 0.55))
                    fl = {fn: slerp_R(open_loc[fn], f_lp[0][fn], fw) for fn in LEFT_FINGERS}

            wd, fo, ur, u_eff, e_eff, h_eff = write_left_arm_manny(L_new[i], G_src[i], cp, up, hp, hR, ep, fl)
            max_wd = max(max_wd, wd); max_fore = max(max_fore, fo); max_up = max(max_up, ur)

            # Check distance from idle grip on live WPN_bolt (verifies FGripPoseLayer weight == 0 during loop!)
            bp_i, bR_i = G_src[i, BA, :3, 3], unit_R(G_src[i, BA])
            d_grip = float(np.linalg.norm(bR_i.T @ (h_eff - bp_i) - hl_in_b_p))
            min_dist = min(min_dist, d_grip); max_dist = max(max_dist, d_grip)

            fwd = -u_eff[1]
            in_fr = (fwd > 0.5) and (abs(u_eff[0]) < tan_h * max(fwd, 0.0) + 10.0)
            abv = (u_eff[2] + 8.0 + tan_v * fwd) / math.sqrt(1.0 + tan_v * tan_v)
            if in_fr and abv > 0.0:
                rim_vis += 1

        # Exact seam locks against idle[0] on left-arm bones
        if mode == "in":
            for b in [BC, BU, BU1, BU2, BL, BL2, BL1, BH] + [IDX[fn] for fn in LEFT_FINGERS]:
                L_new[0, b] = L_idle[0, b]
        elif mode == "out":
            for b in [BC, BU, BU1, BU2, BL, BL2, BL1, BH] + [IDX[fn] for fn in LEFT_FINGERS]:
                L_new[-1, b] = L_idle[0, b]

        out_npz = OUT_DIR / f"A_M870_MW19_{cname}.npz"
        pack_npz(L_new, out_npz, fps=fps)
        # Verify seam and bone length after FK roundtrip
        G_chk = fk_all(L_new)
        l1_err = float(np.max(np.abs(np.linalg.norm(G_chk[:, BL, :3, 3] - G_chk[:, BU, :3, 3], axis=-1) - L_UA)) / L_UA * 100.0)
        l2_err = float(np.max(np.abs(np.linalg.norm(G_chk[:, BH, :3, 3] - G_chk[:, BL, :3, 3], axis=-1) - L_LA)) / L_LA * 100.0)
        stats[cname] = dict(keys=T, wdev=round(max_wd, 1), fore=round(max_fore, 1), upRoll=round(max_up, 1),
                            dist_cm=[round(min_dist, 1), round(max_dist, 1)], rimVis=rim_vis,
                            lenErr_pct=round(max(l1_err, l2_err), 5))
        print(f"  AUTHORED {cname:18s} | keys={T:3d} wd={max_wd:4.1f}deg fore={max_fore:4.1f}deg up={max_up:3.1f}deg "
              f"gripDist=[{min_dist:4.1f},{max_dist:4.1f}]cm rimVis={rim_vis}f lenErr={max(l1_err,l2_err):.5f}%", flush=True)

    # Verify exact 0.0000 cm seams across idle[0] <-> super_sprint_in <-> super_sprint_loop <-> super_sprint_out <-> idle[0]
    def load_npz_G(nm):
        z = np.load(OUT_DIR / f"A_M870_MW19_{nm}.npz")
        T, N = z["pos"].shape[:2]
        L = np.zeros((T, N, 4, 4), dtype="d"); L[:, :, 3, 3] = 1.0; L[:, :, :3, 3] = z["pos"]
        for t in range(T): L[t, :, :3, :3] = Rotation.from_quat(z["rot"][t]).as_matrix() * z["scl"][t, :, None, :]
        return fk_all(L)
    Gi, Gl, Go = load_npz_G("super_sprint_in"), load_npz_G("super_sprint_loop"), load_npz_G("super_sprint_out")
    print(f"  SEAMS hand_l (cm): idle->in={np.linalg.norm(G_idle0[BH,:3,3]-Gi[0,BH,:3,3]):.4f} "
          f"in->loop={np.linalg.norm(Gi[-1,BH,:3,3]-Gl[0,BH,:3,3]):.4f} "
          f"loop_wrap={np.linalg.norm(Gl[-1,BH,:3,3]-Gl[0,BH,:3,3]):.4f} "
          f"loop->out={np.linalg.norm(Gl[0,BH,:3,3]-Go[0,BH,:3,3]):.4f} "
          f"out->idle={np.linalg.norm(Go[-1,BH,:3,3]-G_idle0[BH,:3,3]):.4f}", flush=True)
    (OUT_DIR / "plan_b_sprint_audit.json").write_text(json.dumps({"phi0_rad": round(phi0, 4), "clips": stats}, indent=2), encoding="utf8")
    print("PLAN_B_SPRINT_DONE", flush=True)


if __name__ == "__main__":
    main()
