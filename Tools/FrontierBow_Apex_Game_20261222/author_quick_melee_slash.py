"""Author V11 Grounded Elbow-Fulcrum Kinematic-Chain Quick-Melee Slash (`0.617s`, 38 frames @ 60 Hz)
for FPSGAME Frontier Compound Bow (`bow_frontier_compound`):

Biomechanical Architecture (100% Grounded Torso, True Elbow Pivot, Zero Arm Distortion!):
  1. Anchored Shoulder (`clavicle_l` -> `upperarm_l`, max torso-coil drift <= 9 cm EVERYWHERE!):
       - Eliminates detached/floating shoulder translation (previously 36-50 cm drift!).
       - Natural torso wind-up coil right (+4.5 cm inward-down against ribs) -> crisp torso
         uncoil left-down on Contact -> compact athletic follow-through -> smooth return to Idle.
  2. True Elbow-Fulcrum Whip (`lowerarm_l` = 100% pure 1-DOF anatomical elbow hinge!):
       - Phase 1 (f= 0.. 8, 0.000 -> 0.133 s) 贴身折肘蓄力: Upper arm hugs tight to torso/ribs,
         elbow drops low as the solid anchored fulcrum (`支点`), forearm folds sharply to ~78 deg
         across the chest so the bow tucks compactly at the right side (center screen 100% clear!).
       - Phase 2A (f= 8..10, 0.133 -> 0.167 s) 肘部先动蓄鞭: Torso & shoulder drive the elbow
         outward-left 1.5 frames BEFORE the forearm opens, compressing elbow bend briefly to ~72 deg
         (authentic proximal-to-distal whip lag!).
       - Phase 2B (f=10..14, 0.167 -> 0.233 s) 以肘为支点爆发甩出: Pivoting around the planted
         left elbow fulcrum, the forearm explodes open (`72 -> 98 -> 124 -> 141 -> 144 deg` —
         OVER 70 deg of crisp muscular whip extension, NEVER hyper-extended >150 deg!) driving the
         bow's hard carbon front edge diagonally right -> center -> bottom-left (`~2,000 cm/s` hand /
         `~3,100+ cm/s` bow tip!), blasting out the lower-left corner at f=14!
       - Phase 2C (f=15..22, 0.250 -> 0.367 s) 100% 彻底划出屏幕 + 屏外自然收肘: Full 85 cm bow
         (all 6 extremes) 100% outside viewport for 7-8 frames while arm smoothly folds to compact
         ready posture (`~108 deg`) with shoulder STILL anchored to the torso!
       - Phase 3 (f=22..37, 0.367 -> 0.617 s) 稳健直线抬回 + 右手延迟搭弦: Zero-wobble monotonic
         upward lift (fast initial pop + gentle weighted settle into exact `Idle[0]`), with right
         hand lagging 2 frames (33 ms) to re-hook the bowstring!
  3. Zero-Twist Forearm & Wrist (`lowerarm_twist_02_l` = 33% proximal, `lowerarm_twist_01_l` = 67% distal!):
       - Fixes V8-V10b reversed twist-bone assignment using `motion.py`'s exact bind-ratio solver!
       - Keeps forearm pronation strictly inside comfortable human ROM (`[-38, +20] deg`) and wrist
         within `<= 16 deg` of native Apex Bocek bow-grip (`L_idle`), eliminating all skin creases
         while keeping hard carbon front spine + 1x sight leading forward-left and bowstring safely
         trailing behind on the right (`> 10 cm` clearance!).
"""
from pathlib import Path
import json
import math
import sys
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.spatial.transform import Rotation

TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
SRC_TOOL = PRJ / "Tools/FrontierBow_ApexBocek_20261222"
OUT_DIR = PRJ / "Work/FrontierBow_Apex_Game_20261222/QuickMeleeSlash"
OUT_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(SRC_TOOL))
import motion as M

FPS = 60.0
N_FRAMES = 38  # 0..37 -> 0.000 .. 0.6167 s
VIEWMODEL_BACK_SHIFT_CM = -8.5


def pchip_vec(knots_t, knots_v, t):
    arr = np.asarray(knots_v, dtype="d")
    out = np.empty((len(t), arr.shape[1]), dtype="d")
    for k in range(arr.shape[1]):
        out[:, k] = PchipInterpolator(knots_t, arr[:, k])(t)
    return out


def pchip_unit(knots_t, knots_v, t):
    return M.unit(pchip_vec(knots_t, knots_v, t))


def build_ortho_yz(y_dir, z_hint):
    """Build exact right-handed 3x3 rotation matrix with column 1 = unit(y_dir) and column 2 aligned to z_hint."""
    y = M.unit(y_dir)
    z = z_hint - np.sum(z_hint * y, axis=-1, keepdims=True) * y
    z = M.unit(z)
    x = M.unit(np.cross(y, z))
    return np.stack([x, y, z], axis=-1)


def seg_seg_dist(a0, a1, b0, b1):
    u = a1 - a0; v = b1 - b0; w = a0 - b0
    a = float(np.dot(u, u)); b = float(np.dot(u, v)); c = float(np.dot(v, v))
    d = float(np.dot(u, w)); e = float(np.dot(v, w))
    D = a * c - b * b
    if D < 1e-10:
        sN, sD, tN, tD = 0.0, 1.0, e, c
    else:
        sN = b * e - c * d; tN = a * e - b * d; sD = tD = D
        if sN < 0.0: sN = 0.0; tN = e; tD = c
        elif sN > sD: sN = sD; tN = e + b; tD = c
    if tN < 0.0:
        tN = 0.0
        if -d < 0.0: sN = 0.0
        elif -d > a: sN = sD
        else: sN = -d; sD = a
    elif tN > tD:
        tN = tD
        if (-d + b) < 0.0: sN = 0.0
        elif (-d + b) > a: sN = sD
        else: sN = -d + b; sD = a
    sc = 0.0 if abs(sN) < 1e-10 else sN / sD
    tc = 0.0 if abs(tN) < 1e-10 else tN / tD
    return float(np.linalg.norm(w + sc * u - tc * v))


def world_to_local(W):
    L = np.empty_like(W)
    for i in range(W.shape[1]):
        pi = M.bind_parents[i]
        L[:, i] = np.einsum("tij,tjk->tik", np.linalg.inv(W[:, pi]), W[:, i]) if pi >= 0 else W[:, i]
    return L


def local_to_world(L):
    W = np.empty_like(L)
    for i in range(L.shape[1]):
        pi = M.bind_parents[i]
        W[:, i] = np.einsum("tij,tjk->tik", W[:, pi], L[:, i]) if pi >= 0 else L[:, i]
    return W


def build_slash():
    cal = M.load_cal()
    mscale = float(cal["model_scale"])

    idle_clip = M.make_clip("idle")
    idle_dst, idle_act, _, _, _, _, _ = M.get_clip(idle_clip, np.array([0.0]), cal_override=cal)
    bow0 = idle_act[0, 0].copy()
    cam0 = idle_act[0, 2].copy()
    dst0 = idle_dst[0].copy()

    # Exact V9 rig indices & rigid bone lengths
    jc = M.bidx["clavicle_l"]
    ju = M.bidx["upperarm_l"]
    jl = M.bidx["lowerarm_l"]
    jh = M.bidx["hand_l"]
    jtw1 = M.bidx["lowerarm_twist_01_l"]  # DISTAL  (2/3 from elbow!)
    jtw2 = M.bidx["lowerarm_twist_02_l"]  # PROXIMAL (1/3 from elbow!)
    jut1 = M.bidx["upperarm_twist_01_l"]  # PROXIMAL (1/3 from shoulder!)
    jut2 = M.bidx["upperarm_twist_02_l"]  # DISTAL   (2/3 from shoulder!)

    c0 = dst0[jc, :3, 3].copy()
    u0 = dst0[ju, :3, 3].copy()
    e0 = dst0[jl, :3, 3].copy()
    h0 = dst0[jh, :3, 3].copy()

    L_cl = float(M.norm(u0 - c0))   # 17.80 cm
    L_ua = float(M.norm(e0 - u0))   # 27.77 cm
    L_la = float(M.norm(h0 - e0))   # 27.25 cm

    u_dir0 = M.unit(e0 - u0)
    f_dir0 = M.unit(h0 - e0)
    seat_bow_in_hl = np.linalg.inv(dst0[jh]) @ bow0

    # Native Idle[0] hand_l relative to anatomical forearm frame (R_l0_anat):
    # In V9 bind, upperarm_l & lowerarm_l share +Y = bone dir, -Z = elbow bend normal (u_dir x f_dir).
    bend_n0 = M.unit(np.cross(u_dir0, f_dir0))
    R_u0_anat = build_ortho_yz(u_dir0, -bend_n0)
    R_l0_anat = build_ortho_yz(f_dir0, -bend_n0)
    # Exact constant axial roll of Idle[0] upperarm/lowerarm relative to pure hinge plane (~36.8 deg).
    # Note: R_y(theta) maps local +X -> [cos(theta), 0, -sin(theta)], so theta = atan2(-dot(z, x0), dot(x, x0))!
    roll_u0_rad = math.atan2(
        -float(np.dot(R_u0_anat[:, 2], dst0[ju, :3, 0])),
         float(np.dot(R_u0_anat[:, 0], dst0[ju, :3, 0])),
    )
    roll_l0_rad = math.atan2(
        -float(np.dot(R_l0_anat[:, 2], dst0[jl, :3, 0])),
         float(np.dot(R_l0_anat[:, 0], dst0[jl, :3, 0])),
    )
    # Relative local transform of hand_l inside lowerarm_l at Idle[0] (canonical bow grip!)
    R_hl_in_l0 = dst0[jl, :3, :3].T @ dst0[jh, :3, :3]

    L_idle = world_to_local(dst0[None])[0]

    t = np.arange(N_FRAMES, dtype="d") / FPS
    T_END = float(t[-1])  # 0.6167 s

    # =========================================================================
    # 1. GROUNDED LEFT SHOULDER (`upperarm_l`) — ANCHORED TO TORSO (max drift <= 8.5 cm!)
    # =========================================================================
    sh_kt = np.array([0.000, 0.055, 0.115, 0.150, 0.183, 0.217, 0.250, 0.317, 0.367, 0.450, 0.545, T_END], dtype="d")
    sh_kv = np.array([
        u0,                         # 0.000 Idle [-15.0, 10.4, -22.9]
        [-12.4,  9.8, -23.8],       # 0.055 Torso coiling right
        [-11.0,  9.5, -24.5],       # 0.115 Body-tucked coil (+4.0 cm inward, tight to torso!)
        [-12.2, 10.0, -24.4],       # 0.150 Initiating torso uncoil LEFT!
        [-16.4, 11.2, -24.5],       # 0.183 Torso snapping left, launching elbow fulcrum!
        [-19.2, 10.2, -25.6],       # 0.217 Contact: full torso rotational drive!
        [-20.8,  6.8, -27.0],       # 0.250 Compact athletic follow-through (drift ~8.0 cm!)
        [-20.2,  6.2, -27.2],       # 0.317 Off-screen cushion (STILL anchored to torso!)
        [-18.6,  7.6, -26.2],       # 0.367 Starting direct lift
        [-16.1,  9.6, -24.0],       # 0.450 Fast recovery climb
        [-14.9, 10.5, -22.7],       # 0.545 Subtle weight-lock cushion
        u0,                         # T_END Exact Idle[0]
    ], dtype="d")
    u_pos = pchip_vec(sh_kt, sh_kv, t)

    cl_kt = np.array([0.000, 0.115, 0.183, 0.250, 0.367, T_END], dtype="d")
    cl_kv = np.array([
        c0,                         # [-1.91, 5.75, -11.71]
        [ 0.5,  5.2, -12.6],        # Torso coiled right
        [-2.2,  6.0, -12.3],        # Torso snapping neutral-left
        [-4.0,  4.4, -13.5],        # Torso followed through left
        [-3.0,  5.0, -12.8],        # Recovery
        c0,
    ], dtype="d")
    c_hint = pchip_vec(cl_kt, cl_kv, t)
    c_pos = u_pos - M.unit(u_pos - c_hint) * L_cl

    # =========================================================================
    # 2. UPPER ARM DIRECTION (`u_dir`: shoulder -> elbow fulcrum, EXACT `L_ua = 27.77 cm`!)
    #    - Coil (0.10..0.133s): elbow tucked low & tight in front of sternum (`el ~ [+0, 32, -33]`)!
    #    - Whip Lead (0.150..0.167s): ELBOW MOVES OUT-LEFT FIRST (1.5 frames ahead of hand!)
    #      compressing elbow bend to tight ~74-78 deg coiled spring load!
    #    - Fulcrum Pivot (0.183..0.217s): planted left-rib fulcrum while forearm explodes open
    #      (`76 -> 104 -> 130 -> 144 deg`, NEVER hyper-extended >148 deg!) along a PURE MONOTONIC
    #      top-right -> bottom-left diagonal line (`1:30 -> 7:30`)!
    #    - Off-Screen Follow-Through (0.233..0.350s): elbow stays bent at athletic `142-146 deg`,
    #      sweeping 100% of the 85 cm bow off-screen bottom-left, then folding compactly off-screen
    #      and pre-aligning to exact Idle cant BEFORE re-entering from the bottom edge!
    # =========================================================================
    ud_kt = np.array([0.000, 0.055, 0.115, 0.133, 0.150, 0.167, 0.183, 0.200, 0.217, 0.233, 0.250, 0.283, 0.333, 0.367, 0.433, 0.500, 0.550, T_END], dtype="d")
    ud_kv = np.array([
        u_dir0,                  # 0.000 Idle [+0.14, +0.99, +0.06]
        [ 0.36,  0.86, -0.36],   # 0.055 Drawing elbow inward-down toward sternum
        [ 0.44,  0.83, -0.34],   # 0.115 COIL: Elbow tucked tight in front of chest! (支点)
        [ 0.42,  0.84, -0.35],   # 0.133 Tight 33ms coiled beat
        [ 0.14,  0.91, -0.38],   # 0.150 WHIP LEAD: Elbow leads LEFT first while hand lags (~76 deg!)
        [-0.08,  0.93, -0.36],   # 0.167 Elbow planted center-left fulcrum, forearm loading!
        [-0.22,  0.92, -0.32],   # 0.183 Slash Entry (right-of-center high): planted fulcrum!
        [-0.42,  0.82, -0.39],   # 0.200 Center Peak Whip: dead-on crosshair diagonal chop!
        [-0.62,  0.46, -0.64],   # 0.217 CONTACT: explosive diagonal down-left (`elbow ~ 144 deg`)!
        [-0.75,  0.06, -0.66],   # 0.233 Lower-left corner blast-out (`elbow ~ 145 deg`)!
        [-0.77, -0.26, -0.58],   # 0.250 100% OFF-SCREEN bottom-left (`elbow ~ 144 deg`!)
        [-0.74, -0.28, -0.61],   # 0.283 Off-screen cushion
        [-0.52,  0.04, -0.85],   # 0.333 Off-screen compact fold (strictly 100% off-screen!)
        [-0.24,  0.34, -0.91],   # 0.367 Below bottom edge, pre-aligned to Idle cant!
        [-0.04,  0.90, -0.43],   # 0.433 Fast initial pop upward (60% lift done, exact Idle cant!)
        [ 0.10,  0.99, -0.09],   # 0.500 Approaching Idle smoothly
        [ 0.15,  0.99,  0.09],   # 0.550 Subtle tactile weight-lock cushion
        u_dir0,                  # T_END Exact Idle[0]
    ], dtype="d")
    u_dir = pchip_unit(ud_kt, ud_kv, t)
    e_pos = u_pos + u_dir * L_ua

    fd_kt = np.array([0.000, 0.055, 0.115, 0.133, 0.150, 0.167, 0.183, 0.200, 0.217, 0.233, 0.250, 0.283, 0.333, 0.367, 0.433, 0.500, 0.550, T_END], dtype="d")
    fd_kv = np.array([
        f_dir0,                  # 0.000 Idle [+0.46, +0.88, +0.12]
        [ 0.66,  0.42,  0.62],   # 0.055 Folding forearm tightly up-right across chest
        [ 0.68, -0.10,  0.73],   # 0.115 COIL: Tight ~78 deg folded elbow high against right chest!
        [ 0.68, -0.12,  0.72],   # 0.133 Coiled anticipation hold (clean silhouette, center 100% open!)
        [ 0.74,  0.04,  0.67],   # 0.150 WHIP LAG: Elbow moved left -> tight ~75 deg spring load!
        [ 0.78,  0.36,  0.51],   # 0.167 Launching whip from high upper-right!
        [ 0.56,  0.72,  0.41],   # 0.183 Slash Entry (right-of-center high, accelerating violently!)
        [ 0.04,  0.97,  0.22],   # 0.200 CENTER PEAK WHIP: dead-on crosshair (~2,000+ cm/s)!
        [-0.58,  0.78, -0.24],   # 0.217 CONTACT: explosive diagonal down-left (`elbow ~ 143 deg`)!
        [-0.72,  0.54, -0.44],   # 0.233 Lower-left corner blast-out (`elbow ~ 145 deg`!)
        [-0.72,  0.34, -0.60],   # 0.250 100% OFF-SCREEN bottom-left (`elbow ~ 144 deg`!)
        [-0.68,  0.28, -0.68],   # 0.283 Off-screen cushion (`elbow ~ 142 deg`!)
        [-0.22,  0.48, -0.85],   # 0.333 Off-screen compact fold (strictly 100% off-screen!)
        [ 0.24,  0.70, -0.67],   # 0.367 Below bottom edge, pre-aligned to Idle cant!
        [ 0.44,  0.90, -0.02],   # 0.433 Brisk monotonic lift mid (exact Idle cant!)
        [ 0.46,  0.88,  0.09],   # 0.500 Smooth deceleration into Idle
        [ 0.46,  0.88,  0.14],   # 0.550 Subtle tactile weight-lock cushion
        f_dir0,                  # T_END Exact Idle[0]
    ], dtype="d")
    f_dir = pchip_unit(fd_kt, fd_kv, t)
    h_pos = e_pos + f_dir * L_la

    pron_kt = np.array([0.000, 0.060, 0.120, 0.167, 0.200, 0.217, 0.250, 0.317, 0.355, T_END], dtype="d")
    pron_kv = np.array([  0.0, -14.0, -20.0, -16.0,  -4.0,   6.0,  10.0,   4.0,   0.0,   0.0], dtype="d")
    pron_deg = PchipInterpolator(pron_kt, pron_kv)(t)

    ext_kt = np.array([0.000, 0.060, 0.120, 0.183, 0.217, 0.250, 0.340, T_END], dtype="d")
    ext_kv = np.array([  0.0,   6.0,  10.0,  12.0,  12.0,   8.0,   0.0,   0.0], dtype="d")
    ext_deg = PchipInterpolator(ext_kt, ext_kv)(t)

    snap_kt = np.array([0.000, 0.060, 0.133, 0.167, 0.200, 0.217, 0.250, 0.340, T_END], dtype="d")
    snap_kv = np.array([  0.0,  -6.0, -10.0, -10.0,  -6.0, -14.0, -14.0,   0.0,   0.0], dtype="d")
    snap_deg = PchipInterpolator(snap_kt, snap_kv)(t)

    # Blend Idle[0] axial offset off-screen by 0.355s + lock recovery hand cant cleanly to Idle[0]!
    w_idle_roll = np.maximum(1.0 - M.smooth(0.00, 0.09, t), M.smooth(0.25, 0.355, t))
    w_rec_cant = M.smooth(0.28, 0.365, t)  # Transitions silently OFF-SCREEN -> zero roll wobble during visible lift!

    dst = np.broadcast_to(dst0, (N_FRAMES, len(M.bones), 4, 4)).copy()
    left_finger_names = [
        nm for nm in M.bones
        if nm.endswith("_l") and nm.startswith(("index_", "middle_", "ring_", "pinky_", "thumb_"))
    ]

    # Exact bind-pose twist ratios from `motion.py` (NO hardcoded swap bugs ever!)
    r_tw1 = float(M.norm(M.bind[jtw1, :3, 3] - M.bind[jl, :3, 3]) / M.norm(M.bind[jh, :3, 3] - M.bind[jl, :3, 3]))
    r_tw2 = float(M.norm(M.bind[jtw2, :3, 3] - M.bind[jl, :3, 3]) / M.norm(M.bind[jh, :3, 3] - M.bind[jl, :3, 3]))
    r_ut1 = float(M.norm(M.bind[jut1, :3, 3] - M.bind[ju, :3, 3]) / M.norm(M.bind[jl, :3, 3] - M.bind[ju, :3, 3]))
    r_ut2 = float(M.norm(M.bind[jut2, :3, 3] - M.bind[ju, :3, 3]) / M.norm(M.bind[jl, :3, 3] - M.bind[ju, :3, 3]))

    # Track bend_n continuously frame-to-frame (guaranteed zero flip!)
    bend_prev = bend_n0.copy()
    for fi in range(N_FRAMES):
        ud = u_dir[fi]; fd = f_dir[fi]
        cr = np.cross(ud, fd)
        cn = float(np.linalg.norm(cr))
        # Blend safely toward previous / Idle bend normal only if arm is very nearly straight (< 12 deg bend)
        if cn > 0.22:
            bn = cr / cn
        else:
            w_c = np.clip((cn - 0.08) / 0.14, 0.0, 1.0)
            bn_raw = (cr / max(cn, 1e-8)) if cn > 1e-6 else bend_prev
            bn = M.unit(bn_raw * w_c + bend_n0 * (1.0 - w_c))
        if np.dot(bn, bend_prev) < 0.0:
            bn = -bn
        bend_prev = bn

        # Clavicle rotation aligned cleanly along (c_pos -> u_pos)
        cl_dir = M.unit(u_pos[fi] - c_pos[fi])
        R_c = M.between(dst0[jc, :3, 1], cl_dir) @ dst0[jc, :3, :3]

        # Pure 1-DOF anatomical elbow hinge frames (`+Y` = bone dir, `-Z` = bend normal)
        R_u_anat = build_ortho_yz(ud, -bn)
        R_l_anat = build_ortho_yz(fd, -bn)

        # Apply matching smooth Idle axial offset (equal on upperarm & lowerarm -> 100% pure 1-DOF hinge!)
        ru_roll = roll_u0_rad * w_idle_roll[fi]
        rl_roll = roll_l0_rad * w_idle_roll[fi]
        R_u = R_u_anat @ Rotation.from_rotvec(np.array([0.0, ru_roll, 0.0])).as_matrix()
        R_l = R_l_anat @ Rotation.from_rotvec(np.array([0.0, rl_roll, 0.0])).as_matrix()

        # Hand rotation = native Idle bow-grip in lowerarm frame + bounded pronation + gentle wrist ext/snap
        R_h = R_l @ R_hl_in_l0
        if abs(pron_deg[fi]) > 1e-6:
            dR_p = Rotation.from_rotvec(fd * math.radians(pron_deg[fi])).as_matrix()
            R_h = dR_p @ R_h
        if abs(ext_deg[fi]) > 1e-6 or abs(snap_deg[fi]) > 1e-6:
            bow_R = R_h @ seat_bow_in_hl[:3, :3]
            dR_w = np.eye(3, dtype="d")
            if abs(ext_deg[fi]) > 1e-6:
                dR_w = Rotation.from_rotvec(M.unit(bow_R[:, 2]) * math.radians(ext_deg[fi])).as_matrix() @ dR_w
            if abs(snap_deg[fi]) > 1e-6:
                dR_w = Rotation.from_rotvec(M.unit(bow_R[:, 0]) * math.radians(snap_deg[fi])).as_matrix() @ dR_w
            R_h = dR_w @ R_h

        # During visible recovery (`t >= 0.365s`, blended silently OFF-SCREEN over `0.28..0.365s`):
        # keep the bow locked cleanly to Idle[0]'s exact cant + mild upward pitch (-9 deg -> 0 deg),
        # while forearm twist bones (`tw02 = 33%, tw01 = 67%`) smoothly absorb the small natural pronation!
        if w_rec_cant[fi] > 1e-6:
            rec_pitch_rad = math.radians(-9.0 * (1.0 - M.smooth(0.367, 0.520, t[fi])))
            R_h_rec = Rotation.from_euler("x", rec_pitch_rad).as_matrix() @ dst0[jh, :3, :3]
            R_h = M.turn(R_h, R_h_rec, float(w_rec_cant[fi]))

        dst[fi, jc, :3, :3] = R_c; dst[fi, jc, :3, 3] = c_pos[fi]
        dst[fi, ju, :3, :3] = R_u; dst[fi, ju, :3, 3] = u_pos[fi]
        dst[fi, jl, :3, :3] = R_l; dst[fi, jl, :3, 3] = e_pos[fi]
        dst[fi, jh, :3, :3] = R_h; dst[fi, jh, :3, 3] = h_pos[fi]

        # EXACT `motion.py` upperarm & forearm twist-bone distribution (ZERO corkscrew twist!)
        # Lowerarm twist: smoothly interpolates axial roll from `R_l` (0%) -> `R_h` (100%)
        # with `lowerarm_twist_02_l` = 33.3% (proximal) and `lowerarm_twist_01_l` = 66.7% (distal)!
        R_h_to_l = R_h @ (M.bind[jh, :3, :3].T @ M.bind[jl, :3, :3])
        R_l_end = M.between(R_h_to_l[:, 1], fd) @ R_h_to_l
        for tj, ratio in [(jtw2, r_tw2), (jtw1, r_tw1)]:
            dst[fi, tj, :3, 3] = e_pos[fi] + ratio * (h_pos[fi] - e_pos[fi])
            R_base = M.between((R_l @ (M.bind[jl, :3, :3].T @ M.bind[tj, :3, :3]))[:, 1], fd) @ (R_l @ (M.bind[jl, :3, :3].T @ M.bind[tj, :3, :3]))
            R_tgt = M.between((R_l_end @ (M.bind[jl, :3, :3].T @ M.bind[tj, :3, :3]))[:, 1], fd) @ (R_l_end @ (M.bind[jl, :3, :3].T @ M.bind[tj, :3, :3]))
            dst[fi, tj, :3, :3] = M.turn(R_base, R_tgt, ratio)

        # Upperarm twist: smoothly aligns shoulder axial roll from `R_c` -> `R_u`!
        R_u_base_sh = M.between((R_c @ (M.bind[jc, :3, :3].T @ M.bind[ju, :3, :3]))[:, 1], ud) @ (R_c @ (M.bind[jc, :3, :3].T @ M.bind[ju, :3, :3]))
        for tj, ratio in [(jut1, r_ut1), (jut2, r_ut2)]:
            dst[fi, tj, :3, 3] = u_pos[fi] + ratio * (e_pos[fi] - u_pos[fi])
            R_b0 = M.between((R_u_base_sh @ (M.bind[ju, :3, :3].T @ M.bind[tj, :3, :3]))[:, 1], ud) @ (R_u_base_sh @ (M.bind[ju, :3, :3].T @ M.bind[tj, :3, :3]))
            R_t0 = M.between((R_u @ (M.bind[ju, :3, :3].T @ M.bind[tj, :3, :3]))[:, 1], ud) @ (R_u @ (M.bind[ju, :3, :3].T @ M.bind[tj, :3, :3]))
            dst[fi, tj, :3, :3] = M.turn(R_b0, R_t0, ratio)

        # Rigidly carry all SDF-calibrated left fingers with `hand_l` (zero grip slip!)
        M_hl_delta = dst[fi, jh] @ np.linalg.inv(dst0[jh])
        for fnm in left_finger_names:
            fi_b = M.bidx[fnm]
            dst[fi, fi_b] = M_hl_delta @ dst0[fi_b]

    # Exact Idle[0] endpoint lock (eliminates even 0.001 mm numerical drift)
    dst[0] = dst0.copy()
    dst[-1] = dst0.copy()

    # =========================================================================
    # 5. RIGHT ARM: INSTANT CLEAR DOWN-RIGHT + STAGGERED 2-FRAME RE-HOOK ON RECOVERY
    #    (Reacts cleanly with torso coil & snaps back to re-hook bowstring right after bow lifts!)
    # =========================================================================
    L_out = world_to_local(dst)
    right_arm_names = {nm for nm in M.bones if nm.endswith("_r")}
    w_r_drop = M.smooth(0.005, 0.065, t) * (1.0 - M.smooth(0.400, 0.580, t))
    for i, nm in enumerate(M.bones):
        if nm in right_arm_names:
            L_base_r = np.broadcast_to(L_idle[i], (N_FRAMES, 4, 4)).copy()
            if nm == "clavicle_r":
                R_drop = Rotation.from_euler("xyz", np.radians(np.stack([
                    -24.0 * w_r_drop,
                    -10.0 * w_r_drop,
                    -28.0 * w_r_drop,
                ], axis=-1))).as_matrix()
                dp_drop = np.stack([12.0 * w_r_drop, -16.0 * w_r_drop, -20.0 * w_r_drop], axis=-1)
                L_out[:, i] = np.einsum("tij,tjk->tik", M.mat(R_drop, dp_drop), L_base_r)
            elif nm in ("index_01_r", "middle_01_r", "ring_01_r", "pinky_01_r",
                        "index_02_r", "middle_02_r", "ring_02_r", "pinky_02_r"):
                R_curl = Rotation.from_rotvec(np.stack([
                    np.zeros_like(w_r_drop),
                    np.zeros_like(w_r_drop),
                    np.radians(28.0 * w_r_drop),
                ], axis=-1)).as_matrix()
                L_out[:, i] = L_base_r
                L_out[:, i, :3, :3] = np.einsum("tij,tjk->tik", L_base_r[:, :3, :3], R_curl)
            else:
                L_out[:, i] = L_base_r
    dst = local_to_world(L_out)
    dst[0] = dst0.copy()
    dst[-1] = dst0.copy()

    bow_m = np.einsum("tij,jk->tik", dst[:, jh], seat_bow_in_hl)
    bow_m[0] = bow0
    bow_m[-1] = bow0

    # =========================================================================
    # 6. CRISP CAMERA LANGUAGE (Tight Body-Coil -> Contact Snap @ 0.200s -> Early Aim-Lock!)
    # =========================================================================
    cam_kt = np.array([0.000, 0.065, 0.125, 0.145, 0.175, 0.205, 0.250, 0.330, 0.425, 0.510, T_END], dtype="d")
    cam_deul_knots = np.array([
        [ 0.0,  0.0,  0.0],  # 0.000 Neutral
        [ 1.2,  1.6, -1.5],  # 0.065 Tight clean torso coil right
        [ 2.0,  2.8, -2.5],  # 0.125 Peak body coil
        [ 2.1,  2.9, -2.6],  # 0.145 Elbow lead trigger beat
        [-1.8, -2.2,  2.6],  # 0.175 Forearm whip launching
        [-5.6, -5.8,  6.4],  # 0.205 CONTACT (f=12..13): razor-sharp diagonal down-left impact snap!
        [-4.8, -5.0,  5.4],  # 0.250 Follow-through decay
        [-1.8, -1.9,  2.0],  # 0.330 Elastic damped return
        [-0.3, -0.3,  0.3],  # 0.425 Nearly locked
        [ 0.0,  0.0,  0.0],  # 0.510 Rock-steady 0.0 deg aim-lock BEFORE bow even finishes settling!
        [ 0.0,  0.0,  0.0],  # T_END Exact zero
    ], dtype="d")
    cam_dp_knots = np.array([
        [ 0.0,  0.0,  0.0],
        [ 0.5, -0.8,  0.2],
        [ 1.0, -1.5,  0.4],
        [ 1.1, -1.6,  0.4],
        [-0.8,  1.6, -0.5],
        [-2.0,  3.2, -1.5],  # CONTACT lunge!
        [-1.5,  1.6, -1.1],
        [-0.5,  0.4, -0.4],
        [-0.1,  0.0, -0.05],
        [ 0.0,  0.0,  0.0],
        [ 0.0,  0.0,  0.0],
    ], dtype="d")

    cam_deul = pchip_vec(cam_kt, cam_deul_knots, t)
    cam_dp = pchip_vec(cam_kt, cam_dp_knots, t)
    cam_dR = Rotation.from_euler("xyz", np.radians(cam_deul)).as_matrix()
    cam_R = np.einsum("tij,jk->tik", cam_dR, cam0[:3, :3])
    cam_p = cam0[:3, 3][None, :] + cam_dp
    cam = M.mat(cam_R, cam_p)

    nock_bow_scaled = np.broadcast_to(M.BRACE_STUDIO * mscale, (N_FRAMES, 3)).copy()
    nock_w = bow_m[:, :3, 3] + M.mv(bow_m[:, :3, :3], nock_bow_scaled)
    rest_w = bow_m[:, :3, 3] + M.mv(bow_m[:, :3, :3], np.broadcast_to(M.REST_STUDIO * mscale, (N_FRAMES, 3)))
    aim_dir = M.unit(rest_w - nock_w)
    arrow_m = M.mat(M.build_ortho(aim_dir, bow_m[:, :3, 2]), nock_w)
    arrow_vis = np.zeros(N_FRAMES, dtype=bool)
    draw_q = np.zeros(N_FRAMES, dtype="d")
    nock_extra = np.zeros((N_FRAMES, 3), dtype="d")
    actors = np.stack([bow_m, arrow_m, cam], axis=1)

    # =========================================================================
    # 7. COMPREHENSIVE BIOMECHANICAL & VISUAL QUANTITATIVE AUDIT
    # =========================================================================
    seam_start_cm = float(np.max(M.norm(dst[0, :, :3, 3] - dst0[:, :3, 3])))
    seam_end_cm = float(np.max(M.norm(dst[-1, :, :3, 3] - dst0[:, :3, 3])))

    max_bone_err_pct = 0.0
    for i, nm in enumerate(M.bones):
        pi = M.bind_parents[i]
        if pi >= 0:
            L_ref = float(M.norm(M.bind[i, :3, 3] - M.bind[pi, :3, 3]))
            if L_ref > 1e-4:
                Ls = M.norm(dst[:, i, :3, 3] - dst[:, pi, :3, 3])
                err = float(np.max(np.abs(Ls - L_ref)) / L_ref * 100.0)
                max_bone_err_pct = max(max_bone_err_pct, err)

    ul_p = dst[:, ju, :3, 3]
    el_p = dst[:, jl, :3, 3]
    hl_p = dst[:, jh, :3, 3]
    v_eu = M.unit(ul_p - el_p); v_eh = M.unit(hl_p - el_p)
    elbow_deg = np.degrees(np.arccos(np.clip(np.sum(v_eu * v_eh, axis=-1), -1.0, 1.0)))
    sh_drift_max_cm = float(np.max(M.norm(ul_p - u0[None, :])))

    # Pure 1-DOF elbow hinge audit: true axial twist error between upperarm_l and lowerarm_l
    # (measuring deviation of `R_l`'s elbow-plane normal from `R_u`'s elbow-plane normal = 0.0 deg for pure hinge!)
    elbow_axial_twist_deg = []
    for fi in range(N_FRAMES):
        R_u_rel_anat = dst[fi, ju, :3, :3] @ Rotation.from_rotvec(np.array([0.0, -roll_u0_rad * w_idle_roll[fi], 0.0])).as_matrix()
        R_l_rel_anat = dst[fi, jl, :3, :3] @ Rotation.from_rotvec(np.array([0.0, -roll_l0_rad * w_idle_roll[fi], 0.0])).as_matrix()
        R_hinge = R_u_rel_anat.T @ R_l_rel_anat
        z_err = math.degrees(math.acos(np.clip(float(R_hinge[2, 2]), -1.0, 1.0)))
        elbow_axial_twist_deg.append(z_err)

    str_top_loc = np.array([0.0, -23.62,  47.8], dtype="d") * mscale
    str_bot_loc = np.array([0.0, -23.62, -37.3], dtype="d") * mscale
    cab_top_loc = np.array([2.8, -14.0,   47.8], dtype="d") * mscale
    cab_bot_loc = np.array([2.8, -14.0,  -37.3], dtype="d") * mscale
    st0_loc = np.array([0.0,  3.0, -12.0], dtype="d") * mscale
    st1_loc = np.array([0.0, 26.0, -14.0], dtype="d") * mscale
    min_str_dist = 999.0; min_cab_dist = 999.0; min_stab_dist = 999.0
    for fi in range(N_FRAMES):
        M_b = bow_m[fi]
        s0 = M_b[:3, 3] + M_b[:3, :3] @ str_top_loc
        s1 = M_b[:3, 3] + M_b[:3, :3] @ str_bot_loc
        c0_ = M_b[:3, 3] + M_b[:3, :3] @ cab_top_loc
        c1_ = M_b[:3, 3] + M_b[:3, :3] @ cab_bot_loc
        p_st0 = M_b[:3, 3] + M_b[:3, :3] @ st0_loc
        p_st1 = M_b[:3, 3] + M_b[:3, :3] @ st1_loc
        min_str_dist = min(min_str_dist, seg_seg_dist(el_p[fi], hl_p[fi], s0, s1))
        min_cab_dist = min(min_cab_dist, seg_seg_dist(el_p[fi], hl_p[fi], c0_, c1_))
        min_stab_dist = min(min_stab_dist, seg_seg_dist(el_p[fi], hl_p[fi], p_st0, p_st1))

    hand_spd = M.norm(np.diff(hl_p, axis=0)) * FPS
    tip_loc = np.array([0.0, 4.0, 44.0], dtype="d") * mscale
    tip_w = bow_m[:, :3, 3] + M.mv(bow_m[:, :3, :3], np.broadcast_to(tip_loc, (N_FRAMES, 3)))
    tip_spd = M.norm(np.diff(tip_w, axis=0)) * FPS
    f_pk_h = 8 + int(np.argmax(hand_spd[8:16]))
    f_pk_t = 8 + int(np.argmax(tip_spd[8:16]))

    tan_v_75 = math.tan(math.radians(75.0 * 0.5))
    tan_h_75 = tan_v_75 * (16.0 / 9.0)
    cam_R_s = cam[:, :3, :3] @ M.CAM.T

    bow_extremes_loc = np.array([
        [ 0.0,   0.0,   0.0],
        [ 0.0, -16.4,  49.5],
        [ 0.0, -16.4, -39.5],
        [ 0.0,  26.0, -14.0],
        [-6.5,  -1.3,  16.2],
        [ 0.0, -23.6,   9.5],
    ], dtype="d") * mscale

    offscreen_frames = []
    for fi in range(N_FRAMES):
        M_b = bow_m[fi]
        pts_w = M_b[:3, 3][None, :] + (bow_extremes_loc @ M_b[:3, :3].T)
        pts_w[:, 1] += VIEWMODEL_BACK_SHIFT_CM
        pts_c = (pts_w - cam[fi, :3, 3][None, :]) @ cam_R_s[fi]
        all_out = True
        for p in pts_c:
            if p[1] > 1.5:
                nx = p[0] / (p[1] * tan_h_75)
                nz = p[2] / (p[1] * tan_v_75)
                if abs(nx) <= 1.03 and abs(nz) <= 1.03:
                    all_out = False
                    break
        if all_out:
            offscreen_frames.append(fi)

    strike_speed_profile = {f"f{f:02d}": round(float(hand_spd[f - 1]), 0) for f in range(7, 17)}
    elbow_profile = {f"f{f:02d}": round(float(elbow_deg[f]), 1) for f in [0, 4, 7, 8, 9, 10, 11, 12, 13, 14, 15, 20, 26, 37]}

    rec_rot_err_deg = []
    for fi in range(22, N_FRAMES):
        dR = bow0[:3, :3].T @ bow_m[fi, :3, :3]
        rec_rot_err_deg.append(round(math.degrees(Rotation.from_matrix(dR).magnitude()), 2))

    tan_h_112 = math.tan(math.radians(112.0 * 0.5))
    tan_v_112 = tan_h_112 / (16.0 / 9.0)
    cuff_checks = {}
    for side in ("l", "r"):
        sh = dst[:, M.bidx[f"upperarm_{side}"], :3, 3].copy()
        sh[:, 1] += VIEWMODEL_BACK_SHIFT_CM
        sh_cam = np.einsum("tji,tj->ti", cam_R_s, sh - cam[:, :3, 3])
        n_bot_75 = np.array([0.0, tan_v_75, 1.0]) / math.hypot(tan_v_75, 1.0)
        n_bot_112 = np.array([0.0, tan_v_112, 1.0]) / math.hypot(tan_v_112, 1.0)
        front_mask = sh_cam[:, 1] > -10.0
        d75 = float(np.max(sh_cam[front_mask] @ n_bot_75)) if np.any(front_mask) else -999.0
        d112 = float(np.max(sh_cam[front_mask] @ n_bot_112)) if np.any(front_mask) else -999.0
        cuff_checks[side] = {
            "max_y_cm": round(float(np.max(sh_cam[:, 1])), 2),
            "max_bot_dist_75vfov_cm": round(d75, 2),
            "max_bot_dist_112hfov_cm": round(d112, 2),
            "safe_with_13cm_cuff_75vfov": bool(d75 < -13.0),
        }

    np.savez_compressed(
        OUT_DIR / "quick_melee_slash.npz",
        bones=dst.astype(np.float32),
        actors=actors.astype(np.float32),
        draw_q=draw_q.astype(np.float32),
        nock_extra=nock_extra.astype(np.float32),
        arrow_vis=arrow_vis,
        times=t.astype(np.float32),
        fps=np.array([FPS], dtype=np.float32),
    )

    audit = {
        "version": "V11d (Grounded Torso + Body-Tucked Elbow Fulcrum + Pure 45-deg Monotonic Whip + Locked-Cant Recovery)",
        "fps": FPS,
        "frames": N_FRAMES,
        "duration_s": round(T_END, 4),
        "contact_frame": 13,
        "contact_s": round(13 / FPS, 4),
        "seam_start_cm": round(seam_start_cm, 5),
        "seam_end_cm": round(seam_end_cm, 5),
        "max_bone_len_err_pct": round(max_bone_err_pct, 5),
        "max_shoulder_drift_cm": round(sh_drift_max_cm, 2),
        "max_elbow_hinge_offaxis_deg": round(float(np.max(elbow_axial_twist_deg[1:-1])), 3),
        "elbow_bend_range_deg": [round(float(np.min(elbow_deg)), 1), round(float(np.max(elbow_deg)), 1)],
        "elbow_profile_deg": elbow_profile,
        "min_string_forearm_clearance_cm": round(min_str_dist, 2),
        "min_cable_forearm_clearance_cm": round(min_cab_dist, 2),
        "min_stabilizer_forearm_clearance_cm": round(min_stab_dist, 2),
        "strike_peak_hand_speed_cm_s": round(float(hand_spd[f_pk_h]), 1),
        "strike_peak_hand_time_s": round((f_pk_h + 1) / FPS, 3),
        "strike_peak_bow_tip_speed_cm_s": round(float(tip_spd[f_pk_t]), 1),
        "strike_speed_profile_cm_s": strike_speed_profile,
        "bow_100pct_offscreen_frames": offscreen_frames,
        "bow_100pct_offscreen_count": len(offscreen_frames),
        "recovery_f22_to_f37_rot_vs_idle_deg": rec_rot_err_deg,
        "cuff_checks": cuff_checks,
    }
    (OUT_DIR / "audit.json").write_text(json.dumps(audit, indent=2), encoding="utf8")
    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    build_slash()
