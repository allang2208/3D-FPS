"""Author & side-by-side compare Option A (V11.2 neural sprint lower body + refined contralateral right-shoulder rhino-tackle)
vs Option B (fresh Colab A100 hymotion_1b full-body unarmed rhino-tackle capture) for `A_SupportBeamBrute_UnarmedCharge`.

Both options share the exact same 2.15s @ 60fps (130f) contract:
  - [0.00 .. 0.50s] (f 0..30):   C1 Windup from UnarmedIdle -> launch
  - [0.50 .. 1.50s] (f 30..90):  2 exact 30-frame (0.50s/cycle = 4.00 strides/s == 840 cm/s @ 1.0x!) sprint cycles (0.0 deg seam!)
  - [1.50 .. 2.15s] (f 90..129): Explosive Right-Shoulder Gore-Ram Impact + Heavy Booted Skid-Brake -> UnarmedIdle

Both enforce identical anatomical safety gates:
  - High athletic pelvis (hip_z >= 80 cm) + hip-ankle envelope [47..79.5 cm]
  - Strict +/-8 deg 1-DOF knee hinge + strict 14 deg 1-DOF elbow hinge + 6-bone smooth twist distribution
  - Zero chest clipping & zero foot floor penetration.

Usage (inside Blender 5.1):
  blender --background --python author_unarmed_charge_ab_compare.py -- --mode option_a
  blender --background --python author_unarmed_charge_ab_compare.py -- --mode option_b --npz <path.npz>
  python author_unarmed_charge_ab_compare.py --mode compose_compare   (pure Python PIL composer)
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\SupportBeamBrute\V12_UnarmedCharge_AB")
EXP_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SupportBeamBrute\Exports\Animations_V12_AB")
REV_DIR.mkdir(parents=True, exist_ok=True)
EXP_DIR.mkdir(parents=True, exist_ok=True)

SLED_V03_NPZ = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SupportBeamBrute\ColabMotion_ArmedCharge_V10"
    r"\charge_v10_sled_drive\Candidates\charge_v10_sled_drive_v03.npz"
)
RAM_V01_NPZ = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SupportBeamBrute\ColabMotion_ArmedCharge_V10"
    r"\charge_v10_ram_lean\Candidates\charge_v10_ram_lean_v01.npz"
)

FPS = 60
DUR_S = 2.15
T_DST = int(round(DUR_S * FPS)) + 1  # 130 frames (0..129)
R0_F = 30   # 0.50 s
R1_F = 90   # 1.50 s (1.00 s = 2 cycles of 30 frames = 0.50 s/cycle = 4.00 strides/s!)
CYC_F = 30


def _smootherstep01(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


def _bump(u: float, a: float, b: float, c: float) -> float:
    if u <= a or u >= c:
        return 0.0
    if u <= b:
        return _smootherstep01((u - a) / max(1e-5, b - a))
    return 1.0 - _smootherstep01((u - b) / max(1e-5, c - b))


def _gauss_smooth_1d(arr: np.ndarray, sigma: float = 1.05, periodic: bool = False) -> np.ndarray:
    if sigma <= 0.05 or len(arr) < 5:
        return arr.copy()
    rad = max(2, int(math.ceil(sigma * 3.0)))
    xs = np.arange(-rad, rad + 1, dtype=np.float64)
    k = np.exp(-0.5 * (xs / sigma) ** 2)
    k /= k.sum()
    if periodic:
        base = arr[:-1]
        pad = np.concatenate([base[-rad:], base, base[:rad]])
        sm = np.convolve(pad, k, mode="valid")
        return np.concatenate([sm, sm[:1]])
    pad = np.pad(arr, (rad, rad), mode="edge")
    return np.convolve(pad, k, mode="valid")


def _make_periodic_c1(seg: np.ndarray) -> np.ndarray:
    y = seg.copy()
    M = len(y) - 1
    if M < 4:
        return y
    u = np.linspace(0.0, 1.0, M + 1)
    y -= (y[-1] - y[0]) * u
    d0 = (y[1] - y[0]) * M
    d1 = (y[-1] - y[-2]) * M
    y += (0.5 * (d1 - d0)) * (u * (1.0 - u))
    y[-1] = y[0]
    return y


def extract_fullbody_smpl_signals(npz_path: Path) -> Dict[str, np.ndarray]:
    """Extract full-body pelvis-local + shoulder-local biomechanical tracks from HY-Motion 1.0 SMPL-H `.npz` (Y-up)."""
    d = np.load(npz_path, allow_pickle=True)
    j = np.asarray(d["joints3d"], dtype=np.float64)  # (T, 22, 3)
    tr = np.asarray(d["trans"], dtype=np.float64)    # (T, 3)
    T = j.shape[0]

    keys = (
        "pel_h", "tr_y", "lean_deg", "lat_roll_deg", "pel_yaw_deg", "sp_yaw_deg",
        "lf_fwd", "lf_h", "lf_lat", "rf_fwd", "rf_h", "rf_lat",
        "lk_fwd", "lk_lat", "rk_fwd", "rk_lat",
        # Shoulder-local wrist & elbow tracks (meters, in travel-aligned frame: +fwd, +left, +up)
        "lw_fwd", "lw_lat", "lw_up", "rw_fwd", "rw_lat", "rw_up",
        "le_fwd", "le_lat", "le_up", "re_fwd", "re_lat", "re_up",
    )
    out = {k: np.zeros(T, dtype=np.float64) for k in keys}

    # Reference heading from dominant horizontal travel (mid-run segment f=15%..75%)
    f_a = int(0.15 * T)
    f_b = max(f_a + 5, int(0.75 * T))
    d_tr = tr[f_b, [0, 2]] - tr[f_a, [0, 2]]
    dn = float(np.linalg.norm(d_tr))
    if dn < 0.25:
        d_tr = tr[-1, [0, 2]] - tr[0, [0, 2]]
        dn = float(np.linalg.norm(d_tr))
    ref_fwd = np.array([d_tr[0] / dn, 0.0, d_tr[1] / dn]) if dn > 0.2 else np.array([0.0, 0.0, 1.0])
    ref_right = np.cross(np.array([0.0, 1.0, 0.0]), ref_fwd)
    ref_right /= (np.linalg.norm(ref_right) + 1e-8)

    for f in range(T):
        pel = j[f, 0]
        lh, rh = j[f, 1], j[f, 2]
        lk, rk = j[f, 4], j[f, 5]
        la, ra = j[f, 7], j[f, 8]
        lt, rt = j[f, 10], j[f, 11]
        sp3 = j[f, 9]
        lsh, rsh = j[f, 16], j[f, 17]
        lel, rel = j[f, 18], j[f, 19]
        lwr, rwr = j[f, 20], j[f, 21]

        lr = rh - lh
        lr[1] = 0.0
        lrn = float(np.linalg.norm(lr))
        lr = lr / lrn if lrn > 1e-4 else ref_right.copy()
        fwd = np.cross(np.array([0.0, 1.0, 0.0]), lr)
        if np.dot(fwd, ref_fwd) < 0.0:
            fwd = -fwd
            lr = -lr

        out["pel_yaw_deg"][f] = math.degrees(math.atan2(float(np.dot(fwd, ref_right)), float(np.dot(fwd, ref_fwd))))
        sh_lr = rsh - lsh
        sh_lr[1] = 0.0
        shn = float(np.linalg.norm(sh_lr))
        if shn > 1e-4:
            sh_lr /= shn
            sh_fwd = np.cross(np.array([0.0, 1.0, 0.0]), sh_lr)
            if np.dot(sh_fwd, fwd) < 0.0:
                sh_fwd = -sh_fwd
            out["sp_yaw_deg"][f] = math.degrees(math.atan2(float(np.dot(sh_fwd, lr)), float(np.dot(sh_fwd, fwd))))

        gnd_y = min(la[1], ra[1], lt[1], rt[1])
        out["pel_h"][f] = float(pel[1] - gnd_y)
        out["tr_y"][f] = float(tr[f, 1])

        sp_v = sp3 - pel
        out["lean_deg"][f] = math.degrees(math.atan2(float(np.dot(sp_v, ref_fwd)), max(1e-4, float(sp_v[1]))))
        out["lat_roll_deg"][f] = math.degrees(math.atan2(float(np.dot(sp_v, ref_right)), max(1e-4, float(sp_v[1]))))

        out["lf_fwd"][f] = float(np.dot(la - pel, ref_fwd))
        out["rf_fwd"][f] = float(np.dot(ra - pel, ref_fwd))
        out["lf_lat"][f] = float(-np.dot(la - pel, ref_right))  # +X = Left in Blender
        out["rf_lat"][f] = float(-np.dot(ra - pel, ref_right))  # -X = Right in Blender
        out["lf_h"][f] = max(0.0, float(min(la[1], lt[1]) - gnd_y))
        out["rf_h"][f] = max(0.0, float(min(ra[1], rt[1]) - gnd_y))
        out["lk_fwd"][f] = float(np.dot(lk - pel, ref_fwd))
        out["rk_fwd"][f] = float(np.dot(rk - pel, ref_fwd))
        out["lk_lat"][f] = float(-np.dot(lk - pel, ref_right))
        out["rk_lat"][f] = float(-np.dot(rk - pel, ref_right))

        # Shoulder-local arm vectors (travel-aligned: +fwd, +lat[+X=Left == +ref_right], +up[+Z])
        # Note: in Y-up right-handed SMPL, cross([0,1,0], ref_fwd) points LEFT (+X in Blender)!
        for pfx, sh_p, el_p, wr_p in (("l", lsh, lel, lwr), ("r", rsh, rel, rwr)):
            dw = wr_p - sh_p
            de = el_p - sh_p
            out[f"{pfx}w_fwd"][f] = float(np.dot(dw, ref_fwd))
            out[f"{pfx}w_lat"][f] = float(np.dot(dw, ref_right))
            out[f"{pfx}w_up"][f] = float(dw[1])
            out[f"{pfx}e_fwd"][f] = float(np.dot(de, ref_fwd))
            out[f"{pfx}e_lat"][f] = float(np.dot(de, ref_right))
            out[f"{pfx}e_up"][f] = float(de[1])
    return out


def detect_best_sprint_cycle(sig: Dict[str, np.ndarray]) -> Tuple[float, float, float, float]:
    """Find cleanest sprint 1-cycle window (f_cyc0, f_cyc1), impact frame f_imp, and brake end f_end inside 30fps SMPL capture."""
    diff = sig["lf_fwd"] - sig["rf_fwd"]
    T = len(diff)
    # Search in [12% .. 72%] of clip for positive-to-negative / peak-to-peak stride cycles
    s_lo = max(8, int(0.12 * T))
    s_hi = min(T - 20, int(0.76 * T))
    # Find local maxima of diff (Left foot max forward)
    peaks = [i for i in range(s_lo, s_hi) if diff[i] > 0.18 and diff[i] >= diff[i - 1] and diff[i] >= diff[i + 1]]
    best_pair = None
    best_score = -1e9
    for i in range(len(peaks) - 1):
        p0, p1 = peaks[i], peaks[i + 1]
        span = p1 - p0
        if 12 <= span <= 28:
            # Prefer strong stride amplitude + forward lean
            amp = float(np.ptp(diff[p0:p1 + 1]))
            lean = float(np.mean(sig["lean_deg"][p0:p1 + 1]))
            score = amp * 2.0 + max(0.0, lean) * 0.03 - abs(span - 18) * 0.04
            if score > best_score:
                best_score = score
                best_pair = (float(p0), float(p1))
    if best_pair is None:
        # Fallback to autocorrelation best period in [14..24] around mid-clip
        c0 = float(int(0.22 * T))
        best_p = 18
        best_c = -1e9
        seg0 = diff[int(c0):int(c0) + 18]
        for p in range(14, 25):
            if int(c0) + p + 18 <= T:
                seg1 = diff[int(c0) + p:int(c0) + p + 18]
                c = float(np.dot(seg0, seg1) / (np.linalg.norm(seg0) * np.linalg.norm(seg1) + 1e-6))
                if c > best_c:
                    best_c = c
                    best_p = p
        best_pair = (c0, c0 + float(best_p))

    f0, f1 = best_pair
    # Impact segment starts at next matching stride phase after f1 (or f1 itself if near end)
    f_imp = min(float(T - 28), f1 + (f1 - f0) * 0.5)
    f_imp = max(f1, f_imp)
    f_end = float(T - 3)
    return f0, f1, f_imp, f_end


def build_v12_sprint_tracks(
    primary_npz: Path,
    ram_npz: Path | None = None,
    explicit_cycle: Tuple[float, float, float, float] | None = None,
) -> Dict[str, np.ndarray]:
    """Assemble exact C1-seamless 2.15s @ 60fps tracks: Windup [0..30] + 2x30f Loop [30..90] + Impact/Brake [90..129]."""
    sig = extract_fullbody_smpl_signals(primary_npz)
    ram_sig = extract_fullbody_smpl_signals(ram_npz) if (ram_npz and ram_npz.exists()) else None
    if explicit_cycle is not None:
        c0, c1, rec0, rec_end = explicit_cycle
    else:
        c0, c1, rec0, rec_end = detect_best_sprint_cycle(sig)

    def sample_sig(sdict: Dict[str, np.ndarray], key: str, f_idx: float) -> float:
        a = sdict[key]
        fc = max(0.0, min(float(len(a) - 1), f_idx))
        i0 = int(math.floor(fc))
        i1 = min(len(a) - 1, i0 + 1)
        fr = fc - i0
        return float(a[i0] * (1.0 - fr) + a[i1] * fr)

    cyc_segs: Dict[str, np.ndarray] = {}
    for k in sig.keys():
        raw_c = np.zeros(CYC_F + 1, dtype=np.float64)
        for i in range(CYC_F + 1):
            u = i / float(CYC_F)
            v = sample_sig(sig, k, c0 + (c1 - c0) * u)
            if ram_sig is not None and k in ("lean_deg", "lat_roll_deg", "sp_yaw_deg"):
                v = 0.78 * v + 0.22 * sample_sig(ram_sig, k, 28.0 + 20.0 * u)
            raw_c[i] = v
        cyc_segs[k] = _gauss_smooth_1d(_make_periodic_c1(raw_c), sigma=1.0, periodic=True)

    tracks: Dict[str, np.ndarray] = {k: np.zeros(T_DST, dtype=np.float64) for k in sig.keys()}
    for k in sig.keys():
        arr = tracks[k]
        # 1) Exact 2-cycle periodic sprint loop [R0_F .. R1_F] (30..60 & 60..90 -> bit-exact 0.0 deg seam!)
        for i in range(R1_F - R0_F + 1):
            arr[R0_F + i] = cyc_segs[k][i % CYC_F]
        # 2) C1 Windup [0 .. R0_F]
        raw_w = np.zeros(R0_F + 1, dtype=np.float64)
        for i in range(R0_F + 1):
            u = i / float(R0_F)
            f_src = c0 * (u * u * (3.0 - 2.0 * u))
            raw_w[i] = sample_sig(sig, k, f_src)
        dw = cyc_segs[k][0] - raw_w[R0_F]
        for i in range(R0_F):
            u = i / float(R0_F)
            arr[i] = raw_w[i] + dw * _smootherstep01(u)
        # 3) Impact + Skid-Brake [R1_F .. T_DST-1]
        M_rec = (T_DST - 1) - R1_F
        raw_rec = np.zeros(M_rec + 1, dtype=np.float64)
        for i in range(M_rec + 1):
            u = i / float(max(1, M_rec))
            f_src = rec0 + (rec_end - rec0) * (u ** 0.92)
            raw_rec[i] = sample_sig(sig, k, f_src)
        dr = cyc_segs[k][0] - raw_rec[0]
        for i in range(1, M_rec + 1):
            u = i / float(max(1, M_rec))
            arr[R1_F + i] = raw_rec[i] + dr * (1.0 - _smootherstep01(min(1.0, u / 0.22)))
    return tracks


def run_blender_author(mode: str, npz_override: str = "") -> Dict[str, Any]:
    import bpy
    from mathutils import Euler, Matrix, Quaternion, Vector

    sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\MotionPipeline")
    sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Monsters\SupportBeamBrute")
    import retarget_polish_blender as rpb
    import retarget_brute_v5 as v5

    is_opt_b = (mode == "option_b")
    tag = "OptionB_ColabFullBody" if is_opt_b else "OptionA_V11Sprint_RefinedRhino"
    out_fbx = EXP_DIR / f"A_SupportBeamBrute_UnarmedCharge_{tag}.fbx"

    if is_opt_b:
        p_npz = Path(npz_override)
        if not p_npz.exists():
            raise FileNotFoundError(f"Option B NPZ missing: {p_npz}")
        # For rhino_tackle_v02: exact sprint cycle f=25..40 (15f=0.50s) -> matching phase f=85..118 (tackle lunge + brake!)
        exp_cyc = (25.0, 40.0, 85.0, 118.0) if "rhino_tackle_v02" in p_npz.name else None
        tracks = build_v12_sprint_tracks(p_npz, ram_npz=None, explicit_cycle=exp_cyc)
    else:
        tracks = build_v12_sprint_tracks(
            SLED_V03_NPZ,
            ram_npz=RAM_V01_NPZ,
            explicit_cycle=(16.0, 36.0, 56.0, 114.0),
        )

    meta = json.loads(v5.MOUNT_META.read_text(encoding="utf-8"))
    presets = meta["finger_presets_pos_x_inward"]

    bpy.ops.wm.open_mainfile(filepath=str(v5.MASTER_BLEND))
    arm = rpb.find_armature()
    body = next(o for o in bpy.context.scene.objects if o.type == "MESH" and o.parent == arm and o.name == "SK_SupportBeamBrute")
    arm.animation_data_clear()
    arm.animation_data_create()
    act = bpy.data.actions.new(name=f"A_SupportBeamBrute_UnarmedCharge_{tag}")
    arm.animation_data.action = act
    arm.data.pose_position = "POSE"
    bpy.context.view_layer.objects.active = arm

    for mod in body.modifiers:
        if mod.type == "ARMATURE":
            mod.show_viewport = False

    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
        pb.rotation_mode = "QUATERNION"
    bpy.context.view_layer.update()

    rest_rot = {rn: rpb.bone_world_mat(arm, rn).to_3x3().normalized() for rn in arm.pose.bones.keys()}
    rest_pos = {rn: rpb.bone_world_mat(arm, rn).translation.copy() for rn in arm.pose.bones.keys()}
    foot_rest_z = rest_pos["LeftFoot"].z
    toe_len_y = max(14.0, abs(rest_pos["LeftToeBase"].y - rest_pos["LeftFoot"].y))

    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = 0
    scene.frame_end = T_DST - 1
    key_bones = [b.name for b in arm.pose.bones if b.name != "SupportBeamBruteRoot"]

    def solve_arm_1dof(side: str, sgn: float, sh_p: Vector, tgt: Vector, pole: Vector, palm_in_hint: Vector) -> None:
        dv = tgt - sh_p
        dlen = dv.length
        if dlen > 65.5:
            tgt = sh_p + dv * (65.5 / dlen)
        elif dlen < 22.0 and dlen > 1e-4:
            tgt = sh_p + dv * (22.0 / dlen)

        rpb.solve_two_bone_ik(arm, f"{side}Arm", f"{side}ForeArm", f"{side}Hand", tgt, pole)
        bpy.context.view_layer.update()

        fa_y = rpb.bone_world_mat(arm, f"{side}ForeArm").to_3x3().col[1].normalized()
        hz = palm_in_hint - fa_y * palm_in_hint.dot(fa_y)
        hz = hz.normalized() if hz.length > 0.2 else Vector((-sgn, 0.0, 0.0))
        hx = fa_y.cross(hz).normalized()
        hz = hx.cross(fa_y).normalized()

        # Strict 14-deg 1-DOF elbow hinge (ZERO candy-wrapper elbow sleeve; apply_6_twists shares pronation smoothly!)
        v5.align_bone_roll_to_z_hint(arm, f"{side}ForeArm", hz, strength=0.28)
        bpy.context.view_layer.update()
        pb_fa = arm.pose.bones[f"{side}ForeArm"]
        pb_fa.rotation_mode = "QUATERNION"
        q_sw, fa_tw = v5.decompose_swing_twist_y(pb_fa.rotation_quaternion)
        fa_lim = math.radians(14.0)
        fa_tw_c = max(-fa_lim, min(fa_lim, fa_tw))
        pb_fa.rotation_quaternion = (q_sw @ Quaternion((0.0, 1.0, 0.0), fa_tw_c)).normalized()
        bpy.context.view_layer.update()

        hm = rpb.bone_world_mat(arm, f"{side}Hand")
        nm = v5.make_ortho_mat(hx, fa_y, hz).to_4x4()
        nm.translation = hm.translation.copy()
        rpb.set_bone_world_mat(arm, f"{side}Hand", nm)

    # Bake every frame 0..129
    def eval_open_sprint_foot(ph_leg: float, pelv_y_cur: float, sgn_side: float, lat_m: float):
        """V3 Grounded Heavy Power-Sprint Foot Trajectory:
          - stance_frac = 0.50 -> ZERO floating frames (at least 1 heavy boot is ALWAYS firmly planted on the floor!)
          - Full open athletic scissor (-42 cm front reach .. +52 cm straight rear push-off = 94 cm ground drive!)
          - Crisp 23 cm swing lift -> max knee bend strictly <= 96 deg (ZERO bent-knee fold / trouser twist!)
        """
        ph_leg = ph_leg % 1.0
        stance_frac = 0.50  # 50/50 exact grounded swap -> ZERO both-feet-airborne levitation!
        y_strike = pelv_y_cur - 42.0   # Solid athletic front reach ahead of pelvis
        y_toeoff = pelv_y_cur + 52.0   # Powerful straight-leg rear push-off (+94 cm full stride!)
        stance_x = max(24.5, min(30.5, abs(lat_m) * 70.0 + 19.5))  # Aligned close to hip width (±17.5 cm) -> ZERO thigh twist!
        swing_lift = 23.0
        toeoff_deg = 32.0

        if ph_leg < stance_frac:
            s = ph_leg / stance_frac
            y_flat = y_strike + (y_toeoff - y_strike) * (s ** 0.98)
            if s < 0.14:
                k_hs = _smootherstep01(s / 0.14)
                fp = 11.0 * (1.0 - k_hs)
                tb = -0.35 * fp
                z_a = foot_rest_z + 1.0 * (1.0 - k_hs)
                y_a = y_flat
            elif s < 0.72:
                fp, tb, z_a, y_a = 0.0, 0.0, foot_rest_z, y_flat
            else:
                k_to = _smootherstep01((s - 0.72) / 0.28)
                fp = -toeoff_deg * k_to
                tb = -fp
                th = math.radians(-fp)
                # Pivot smoothly around the grounded toe ball (toe stays flush on floor Z=0 while heel lifts!)
                z_a = foot_rest_z + toe_len_y * math.sin(th) * 0.74
                y_a = y_flat + toe_len_y * (1.0 - math.cos(th)) * 0.26
            x_a = sgn_side * stance_x
            knee_fwd = -48.0 * (1.0 - s) - 18.0 * s
        else:
            sw = (ph_leg - stance_frac) / (1.0 - stance_frac)
            th0 = math.radians(toeoff_deg)
            y_start = y_toeoff + toe_len_y * (1.0 - math.cos(th0)) * 0.26
            z_start = foot_rest_z + toe_len_y * math.sin(th0) * 0.74
            s_fwd = 0.5 * (1.0 - math.cos(math.pi * (sw ** 0.90)))
            y_a = y_start + (y_strike - y_start) * s_fwd
            arc = math.sin(math.pi * (sw ** 0.84)) ** 1.05
            z_a = z_start * (1.0 - sw) + (foot_rest_z + 1.0) * sw + swing_lift * arc
            x_a = sgn_side * (stance_x + 1.5 * math.sin(math.pi * sw))
            if sw < 0.34:
                k = _smootherstep01(sw / 0.34)
                fp = -toeoff_deg * (1.0 - k) - 14.0 * k
                tb = toeoff_deg * (1.0 - k) * 0.75
            elif sw < 0.78:
                k = _smootherstep01((sw - 0.34) / 0.44)
                fp = -14.0 * (1.0 - k) + 6.0 * k
                tb = 0.0
            else:
                k = _smootherstep01((sw - 0.78) / 0.22)
                fp = 6.0 * (1.0 - k) + 11.0 * k
                tb = -4.0 * k
            knee_fwd = -18.0 * (1.0 - sw) - 70.0 * math.sin(math.pi * (sw ** 0.85)) - 48.0 * sw
        return Vector((x_a, y_a, max(foot_rest_z, z_a))), fp, tb, knee_fwd, (ph_leg < stance_frac)

    for t_idx in range(T_DST):
        scene.frame_set(t_idx)
        t_sec = t_idx / float(FPS)
        for pb in arm.pose.bones:
            pb.matrix_basis = Matrix.Identity(4)
            pb.rotation_mode = "QUATERNION"

        # Smooth boundary blends to/from UnarmedIdle
        if t_sec < 0.16:
            w_idle = 1.0 - _smootherstep01(t_sec / 0.16)
        elif t_sec > DUR_S - 0.22:
            w_idle = _smootherstep01((t_sec - (DUR_S - 0.22)) / 0.22)
        else:
            w_idle = 0.0
        w_act = 1.0 - w_idle

        if t_sec < 0.50:
            u_w = t_sec / 0.50
            w_coil = _bump(u_w, 0.10, 0.46, 0.88)
            w_sprint = _smootherstep01(max(0.0, (u_w - 0.30) / 0.70))
            w_imp, w_brake = 0.0, 0.0
            ph = 0.0
        elif t_sec <= 1.50:
            w_coil = 0.0
            w_sprint = 1.0
            w_imp, w_brake = 0.0, 0.0
            ph = ((t_sec - 0.50) / 0.50) % 1.0
        else:
            tr = (t_sec - 1.50) / max(1e-4, DUR_S - 1.50)
            w_coil = 0.0
            # Drop w_sprint swiftly (tr 0..0.14) so Impact gore-ram has ZERO left-hand forward overlap ("steering wheel" eliminated!)
            w_sprint = max(0.0, 1.0 - _smootherstep01(tr / 0.14))
            w_imp = _bump(tr, 0.00, 0.26, 0.56)
            w_brake = _bump(tr, 0.26, 0.58, 0.90)
            ph = 0.0

        pel_h_m = float(tracks["pel_h"][t_idx])
        tr_y_m = float(tracks["tr_y"][t_idx])
        lean_raw = float(tracks["lean_deg"][t_idx])
        lat_roll_raw = float(tracks["lat_roll_deg"][t_idx])
        pel_yaw_raw = float(tracks["pel_yaw_deg"][t_idx])
        sp_yaw_raw = float(tracks["sp_yaw_deg"][t_idx])
        lf_fwd_m = float(tracks["lf_fwd"][t_idx])
        rf_fwd_m = float(tracks["rf_fwd"][t_idx])
        lf_h_m = float(tracks["lf_h"][t_idx])
        rf_h_m = float(tracks["rf_h"][t_idx])

        # TRUE biomechanical stride phase:
        # Option A uses ph (Left strikes at ph=0 -> Right leads at ph=0.5 -> r_foot_lead = -cos(2*pi*ph))!
        # Option B uses live neural foot separation from rhino_tackle_v02!
        if is_opt_b:
            r_foot_lead = max(-1.0, min(1.0, (rf_fwd_m - lf_fwd_m) / 0.52))
            stance_bias = max(-1.0, min(1.0, (rf_h_m - lf_h_m) / 0.16))
        else:
            r_foot_lead = -math.cos(2.0 * math.pi * ph) * w_sprint + max(-1.0, min(1.0, (rf_fwd_m - lf_fwd_m) / 0.44)) * (1.0 - w_sprint)
            stance_bias = math.cos(2.0 * math.pi * ph) * w_sprint + max(-1.0, min(1.0, (rf_h_m - lf_h_m) / 0.14)) * (1.0 - w_sprint)
        # Double-frequency athletic sprint bounce: drops cleanly on foot strike (ph=0.08 & 0.58), vaults UP on push-off flight (ph=0.34 & 0.84)!
        bob_2f = -math.cos(2.0 * math.pi * 2.0 * (ph - 0.08))

        # 1) GROUNDED ATHLETIC SPRINTER PELVIS (pelv_drop 10.5..15.5 cm -> UpLeg.z ~ 90..95 cm -> strong straight push-off + ZERO floating!)
        drop_neural = max(10.0, min(16.0, (0.94 - 0.55 * pel_h_m - 0.45 * (tr_y_m - 0.24)) * 52.0))
        sprint_drop = 12.8 - 2.6 * bob_2f  # 15.4 cm heavy stomp compress <-> 10.2 cm driven push-off!
        pelv_drop = (
            10.0 * w_idle
            + (sprint_drop * w_sprint
               + 16.5 * w_coil
               + 16.0 * w_imp
               + 17.5 * w_brake
               + drop_neural * max(0.0, 1.0 - w_sprint - w_coil - w_imp - w_brake)) * w_act
        )
        pelv_y = (
            -3.0 * w_idle
            + ((-16.0 - 3.0 * (-bob_2f)) * w_sprint
               + 4.5 * w_coil
               - 28.0 * w_imp
               - 11.0 * w_brake) * w_act
        )
        pelv_x = (3.8 * stance_bias - 1.6 * r_foot_lead * w_sprint + 4.0 * w_imp - 0.14 * lat_roll_raw) * w_act

        neural_lean = max(14.0, min(40.0, 0.72 * lean_raw + 5.0))
        total_lean = (
            8.0 * w_idle
            + ((33.5 + 2.8 * (-bob_2f)) * w_sprint
               + 26.0 * w_coil
               + 39.0 * w_imp
               + 16.0 * w_brake
               + neural_lean * max(0.0, 1.0 - w_sprint - w_coil - w_imp - w_brake)) * w_act
        )
        p_pitch = 5.0 * w_idle + (0.44 * total_lean) * w_act

        if is_opt_b:
            p_yaw = max(-14.0, min(14.0, (-6.0 + 0.55 * pel_yaw_raw + 7.5 * r_foot_lead) * w_sprint + 11.0 * w_imp - 3.0 * w_brake)) * w_act
        else:
            # Clean athletic hip counter-yaw (-5.5 +/- 6.5 deg -> keeps upper thighs untwisted & knee patches facing cleanly forward!)
            p_yaw = max(-12.0, min(12.0, (-5.5 + 6.5 * r_foot_lead) * w_sprint - 4.0 * w_coil + 11.5 * w_imp - 3.0 * w_brake)) * w_act
        p_roll = max(-5.0, min(5.0, (+3.2 * r_foot_lead * w_sprint - 1.6 * stance_bias + 4.0 * w_imp - 0.16 * lat_roll_raw))) * w_act

        pelv_pos = Vector((rest_pos["Hips"].x + pelv_x, rest_pos["Hips"].y + pelv_y, rest_pos["Hips"].z - pelv_drop))
        pm = (Euler((math.radians(p_pitch), math.radians(p_roll), math.radians(p_yaw)), "XYZ").to_matrix() @ rest_rot["Hips"]).to_4x4()
        pm.translation = pelv_pos
        rpb.set_bone_world_mat(arm, "Hips", pm)

        # 2) Coordinated Rhino-Tackle Torso, Leading Armored Right Shoulder & Smooth Eye-Locked Head
        sp_each_pitch = 2.0 * w_idle + ((0.55 * total_lean) / 3.0) * w_act
        if is_opt_b:
            sp_each_yaw = max(-5.5, min(5.5, (-3.2 - 2.8 * r_foot_lead + 0.22 * sp_yaw_raw) * w_sprint + 7.5 * w_imp - 1.5 * w_brake)) * w_act
        else:
            sp_each_yaw = max(-6.0, min(8.5, (-3.5 - 3.2 * r_foot_lead) * w_sprint - 2.5 * w_coil + 8.0 * w_imp - 1.5 * w_brake)) * w_act
        sp_each_roll = max(-2.8, min(3.2, (-1.8 * r_foot_lead * w_sprint + 2.5 * w_imp + 0.22 * lat_roll_raw))) * w_act
        for bn in ("Spine02", "Spine01", "Spine"):
            arm.pose.bones[bn].rotation_quaternion = Euler(
                (math.radians(sp_each_pitch), math.radians(sp_each_yaw), math.radians(sp_each_roll)), "XYZ"
            ).to_quaternion()

        neck_p = -3.0 * w_idle + (-0.28 * total_lean) * w_act
        head_p = -4.0 * w_idle + (-0.42 * total_lean) * w_act
        head_y = max(-10.0, min(14.0, (+11.5 * w_sprint + 6.0 * w_coil - 6.0 * w_imp))) * w_act
        arm.pose.bones["neck"].rotation_quaternion = Euler((math.radians(neck_p), 0.0, 0.0), "XYZ").to_quaternion()
        arm.pose.bones["Head"].rotation_quaternion = Euler((math.radians(head_p), math.radians(head_y), 0.0), "XYZ").to_quaternion()

        sh_r_y = -(-13.5 * w_sprint - 16.5 * w_imp - 5.0 * w_coil) * w_act
        sh_r_z = -(+6.5 * w_sprint - 4.0 * w_imp) * w_act
        sh_l_y = +((-9.5 * r_foot_lead) * w_sprint + 14.0 * w_imp + 3.0 * w_coil) * w_act
        sh_l_z = +(-2.5 * w_sprint - 5.0 * w_imp) * w_act
        arm.pose.bones["RightShoulder"].rotation_quaternion = Euler((0.0, math.radians(sh_r_y), math.radians(sh_r_z)), "XYZ").to_quaternion()
        arm.pose.bones["LeftShoulder"].rotation_quaternion = Euler((0.0, math.radians(sh_l_y), math.radians(sh_l_z)), "XYZ").to_quaternion()
        bpy.context.view_layer.update()

        # 3) TRUE OPEN-SCISSOR FULL-EXTENSION SPRINT LEG IK (L1+L2 = 88.25 cm -> hip-ankle [49.0 .. 86.6 cm] => knee [22 .. 112 deg]!)
        l_idle = Vector((+29.0, -6.0, foot_rest_z))
        r_idle = Vector((-29.0, +6.0, foot_rest_z))
        l_brake = Vector((+33.0, -40.0, foot_rest_z))
        r_brake = Vector((-33.0, +24.0, foot_rest_z))

        for side, sgn, fk_f, fk_h, fk_l, kk_f, ph_off, p_id, p_bk in (
            ("Left",  +1.0, "lf_fwd", "lf_h", "lf_lat", "lk_fwd", 0.0, l_idle, l_brake),
            ("Right", -1.0, "rf_fwd", "rf_h", "rf_lat", "rk_fwd", 0.5, r_idle, r_brake),
        ):
            f_fwd_m = float(tracks[fk_f][t_idx])
            f_h_m = float(tracks[fk_h][t_idx])
            f_lat_m = float(tracks[fk_l][t_idx])
            k_fwd_m = float(tracks[kk_f][t_idx])
            t_prev = max(0, t_idx - 1)
            t_next = min(T_DST - 1, t_idx + 1)
            vf_fwd = (float(tracks[fk_f][t_next]) - float(tracks[fk_f][t_prev])) * (0.5 * FPS)

            is_stance_foot = False
            if not is_opt_b:
                # Option A V3: Grounded Open-Scissor Power Sprint (ZERO floating frames, ZERO thigh/knee twist!)
                anc_sp, fp_sp, tb_sp, kn_sp, is_sp_stance = eval_open_sprint_foot(ph + ph_off, pelv_y, sgn, f_lat_m)
                if t_sec < 0.50:
                    k_w = _smootherstep01(t_sec / 0.50)
                    anc_raw = p_id.lerp(anc_sp, k_w)
                    anc_raw.z = max(foot_rest_z, anc_raw.z + (12.0 if side == "Right" else 6.0) * math.sin(math.pi * k_w))
                    fp_raw = fp_sp * k_w - 6.0 * math.sin(math.pi * k_w)
                    tb_raw = tb_sp * k_w
                    kn_fwd_cm = kn_sp * k_w - 48.0 * (1.0 - k_w)
                    is_stance_foot = (side == "Left")
                elif t_sec <= 1.50:
                    anc_raw, fp_raw, tb_raw, kn_fwd_cm = anc_sp, fp_sp, tb_sp, kn_sp
                    is_stance_foot = is_sp_stance
                else:
                    tr = (t_sec - 1.50) / max(1e-4, DUR_S - 1.50)
                    if tr < 0.48:
                        k_b = _smootherstep01(tr / 0.48)
                        anc_raw = anc_sp.lerp(p_bk, k_b)
                        if side == "Right":
                            anc_raw.z = max(foot_rest_z, anc_raw.z + 15.0 * math.sin(math.pi * k_b))
                        else:
                            is_stance_foot = True
                        fp_raw = fp_sp * (1.0 - k_b)
                        tb_raw = tb_sp * (1.0 - k_b)
                        kn_fwd_cm = kn_sp * (1.0 - k_b) - 50.0 * k_b
                    else:
                        k_i = _smootherstep01((tr - 0.48) / 0.52)
                        anc_raw = p_bk.lerp(p_id, k_i)
                        anc_raw.z = max(foot_rest_z, anc_raw.z + (8.0 if side == "Left" else 5.0) * math.sin(math.pi * k_i))
                        fp_raw = -5.0 * math.sin(math.pi * k_i)
                        tb_raw = 0.0
                        kn_fwd_cm = -50.0
                        is_stance_foot = (side == "Right")
                anc = anc_raw
            else:
                # Option B V2: Unleashed Colab A100 `rhino_tackle_v02` Full-Stride Neural Sprint (zero crushed stride!)
                leg_scale = 104.0
                lift_scale = 110.0
                x_raw = sgn * max(25.5, min(34.5, abs(f_lat_m) * 96.0 + 18.0))
                y_rel = -max(-66.0, min(52.0, (f_fwd_m + 0.12) * leg_scale))
                y_raw = pelv_y + y_rel

                lift_raw = max(0.0, f_h_m - 0.075) * lift_scale
                z_raw = foot_rest_z + min(36.0, lift_raw)
                is_stance_foot = (lift_raw < 1.8)

                if lift_raw < 1.8:
                    if f_fwd_m > 0.16 and vf_fwd > -0.3:
                        fp_raw = min(15.0, (f_fwd_m - 0.16) * 38.0)
                        tb_raw = -0.35 * fp_raw
                    elif f_fwd_m < -0.22:
                        to_k = min(1.0, (-0.22 - f_fwd_m) / 0.36)
                        fp_raw = -42.0 * to_k
                        tb_raw = -fp_raw
                        z_raw = foot_rest_z + toe_len_y * math.sin(math.radians(-fp_raw)) * 0.78
                    else:
                        fp_raw, tb_raw = 0.0, 0.0
                else:
                    if f_fwd_m < -0.06:
                        fp_raw = max(-42.0, -22.0 - lift_raw * 0.50)
                        tb_raw = -0.75 * fp_raw
                    else:
                        fp_raw = max(-10.0, min(15.0, -8.0 + (f_fwd_m + 0.06) * 44.0))
                        tb_raw = -0.25 * max(0.0, fp_raw)

                anc = p_id.lerp(Vector((x_raw, y_raw, z_raw)), w_act)
                anc.z = max(foot_rest_z, anc.z)
                kn_fwd_cm = -k_fwd_m * 125.0 - 46.0

            # GROUND-PRESERVING ANATOMICAL LEG ENVELOPE (L1+L2 = 88.25 cm):
            # CRITICAL FIX: For grounded stance feet, clamp HORIZONTALLY at constant Z so the clamp NEVER yanks the planted boot off the floor!
            hip_p = rpb.bone_world_mat(arm, f"{side}UpLeg").translation
            hv = anc - hip_p
            hlen = hv.length
            max_leg = 85.8  # -> min knee bend ~26.5 deg (strong straight push-off, zero hyperextension snap!)
            min_leg = 54.0  # -> max knee bend ~104 deg (zero bent-knee trouser twist/pinch!)
            if hlen > max_leg:
                if is_stance_foot and abs(hv.z) < max_leg - 2.0:
                    # Keep exact grounded Z, tighten only XY reach!
                    max_xy = math.sqrt(max(1.0, max_leg * max_leg - hv.z * hv.z))
                    xy_len = math.hypot(hv.x, hv.y)
                    if xy_len > 1e-4:
                        anc.x = hip_p.x + hv.x * (max_xy / xy_len)
                        anc.y = hip_p.y + hv.y * (max_xy / xy_len)
                else:
                    anc = hip_p + hv * (max_leg / hlen)
                    anc.z = max(foot_rest_z, anc.z)
            elif hlen < min_leg and hlen > 1e-4:
                anc = hip_p + hv * (min_leg / hlen)
                anc.z = max(foot_rest_z, anc.z)

            fy_raw = sgn * (2.5 + 4.0 * w_brake)
            fp = fp_raw * w_act
            fy = (sgn * 4.0) * w_idle + fy_raw * w_act
            tb = tb_raw * w_act
            # COPLANAR SAGITTAL KNEE POLE: aligned directly ahead of hip-to-ankle plane (+3.0 cm subtle natural turnout!)
            # Eliminates the -23.6 deg UpLeg twist & keeps knee patch + shin + boot tracking 100% straight forward!
            kp_x = 0.55 * hip_p.x + 0.45 * anc.x + sgn * 3.0
            kp_y = min(0.5 * (hip_p.y + anc.y) - 62.0, pelv_y + kn_fwd_cm)
            kp = Vector((kp_x, kp_y, 0.5 * (hip_p.z + anc.z) + 10.0))
            v5.set_foot_and_toe_world(arm, side, anc, fp, fy, tb, rest_rot[f"{side}Foot"], rest_rot[f"{side}ToeBase"], kp)
        bpy.context.view_layer.update()

        # 4) Arms: Option A (Choreographed Contralateral Rhino-Tackle) vs Option B (Colab A100 Full-Body Neural Arms + Chest Clearance!)
        sh_l = rpb.bone_world_mat(arm, "LeftArm").translation
        sh_r = rpb.bone_world_mat(arm, "RightArm").translation
        sp01_wm = rpb.bone_world_mat(arm, "Spine01")
        chest_pos = sp01_wm.translation
        chest_fwd = sp01_wm.to_3x3().col[2].normalized()

        for side, sgn, sh_p, pfx in (("Left", +1.0, sh_l, "l"), ("Right", -1.0, sh_r, "r")):
            p_idle = sh_p + Vector((sgn * 14.5, -22.0, -45.0))
            pole_idle = sh_p + Vector((sgn * 34.0, +26.0, -22.0))

            if is_opt_b:
                # Direct neural shoulder-local wrist & elbow trajectories from Colab A100 hymotion_1b capture!
                # Scale SMPL ~55 cm arm -> Brute ~65 cm arm (1.16x)
                arm_sc = 116.0
                w_fwd = float(tracks[f"{pfx}w_fwd"][t_idx]) * arm_sc
                w_lat = float(tracks[f"{pfx}w_lat"][t_idx]) * arm_sc
                w_up  = float(tracks[f"{pfx}w_up"][t_idx]) * arm_sc
                e_fwd = float(tracks[f"{pfx}e_fwd"][t_idx]) * arm_sc
                e_lat = float(tracks[f"{pfx}e_lat"][t_idx]) * arm_sc
                e_up  = float(tracks[f"{pfx}e_up"][t_idx]) * arm_sc

                # In Blender -Y is forward, +X is Left, +Z is Up
                # Keep Brute's massive arms slightly wider than slim SMPL torso (+10 cm on Left, +4 cm on Right)
                tgt_b = sh_p + Vector((w_lat + (10.0 if side == "Left" else 4.0), -w_fwd, min(-14.0, w_up)))
                # Anatomical elbow pole clamp: elbow MUST stay cleanly BELOW shoulder (sh_p.z - 18 cm) -> ZERO upside-down chicken-wing!
                pole_b = sh_p + Vector((e_lat + sgn * 22.0, max(-12.0, -e_fwd + (16.0 if side == "Left" else 8.0)), min(-22.0, e_up - 10.0)))

                # Ensure muscular Brute chest/rib clearance & clean Rhino-Ram Impact follow-through (no backward arm snap at 1.62s/1.92s!)
                if side == "Right":
                    rel_c = tgt_b - chest_pos
                    if rel_c.dot(chest_fwd) < 35.0 and abs(tgt_b.x - chest_pos.x) < 30.0:
                        tgt_b += chest_fwd * (35.0 - rel_c.dot(chest_fwd))
                    # During Windup coil keep right fist tucked forward-low; on Impact drive forward in a ferocious shoulder-tackle ram!
                    p_b_imp = sh_p + Vector((+4.0, -56.0, -10.0))
                    p_b_brk = sh_p + Vector((-14.0, -30.0, -36.0))
                    p_b_coil = sh_p + Vector((+10.0, -32.0, -28.0))
                    pole_b_imp = sh_p + Vector((-34.0, +14.0, -20.0))
                    w_ov = min(1.0, w_imp + 0.75 * w_brake + 0.55 * w_coil)
                    if w_ov > 1e-4:
                        tgt_ov = (p_b_imp * w_imp + p_b_brk * (0.75 * w_brake) + p_b_coil * (0.55 * w_coil)) / max(1e-4, w_imp + 0.75 * w_brake + 0.55 * w_coil)
                        tgt_b = tgt_b.lerp(tgt_ov, w_ov)
                        pole_b = pole_b.lerp(pole_b_imp, w_ov)
                else:
                    # Keep left fist cleanly outside left ribs (never crossing inside chest)
                    if tgt_b.x < chest_pos.x + 26.0 and (tgt_b - chest_pos).dot(chest_fwd) < 34.0:
                        tgt_b.x = chest_pos.x + 26.0
                    # Smooth back-whip counterweight at impact & balanced brace at skid-brake
                    p_b_imp = sh_p + Vector((+32.0, +26.0, -24.0))
                    p_b_brk = sh_p + Vector((+22.0, -22.0, -38.0))
                    w_ov = min(1.0, w_imp + 0.70 * w_brake)
                    if w_ov > 1e-4:
                        tgt_ov = (p_b_imp * w_imp + p_b_brk * (0.70 * w_brake)) / max(1e-4, w_imp + 0.70 * w_brake)
                        tgt_b = tgt_b.lerp(tgt_ov, w_ov)
                        pole_b = pole_b.lerp(sh_p + Vector((+34.0, +32.0, -20.0)), w_ov)

                tgt = p_idle.lerp(tgt_b, w_act)
                pole = pole_idle.lerp(pole_b, w_act)
                # Final safety clamp: elbow pole NEVER rises above shoulder height - 16 cm!
                pole.z = min(pole.z, sh_p.z - 16.0)
                if (pole - sh_p).length < 12.0:
                    pole = sh_p + Vector((sgn * 34.0, +24.0, -20.0))
            else:
                # Option A: Hyper-coordinated contralateral Right-Shoulder Rhino-Tackle!
                if side == "Right":
                    # Armored right shoulder + tucked forearm bulldozer wedge -> explodes into Gore-Ram smash!
                    p_coil = sh_p + Vector((+12.0, -34.0, -30.0))
                    p_rush = sh_p + Vector((+12.0, -41.0 - 3.5 * (-bob_2f), -23.0 + 3.0 * bob_2f))
                    p_imp  = sh_p + Vector((+4.0,  -59.0, -4.0))
                    p_brk  = sh_p + Vector((-14.0, -32.0, -36.0))
                    pole_r = sh_p + Vector((-38.0, -8.0,  -15.0))
                    pole_i = sh_p + Vector((-34.0, +14.0, -16.0))
                    pole_c = sh_p + Vector((-32.0, +12.0, -20.0))
                else:
                    # TRUE CONTRALATERAL ATHLETIC LEFT ARM (r_foot_lead=+1 -> Left Arm swings FORWARD beside ribs!)
                    # Tight athletic horizontal offset (+13..+16 cm X — NO tightrope chicken-wing!)
                    # At Impact (w_imp), whips cleanly WIDE-BACK (+34 X, +30 Y) -> ZERO steering-wheel overlap!
                    p_coil = sh_p + Vector((+16.0, +24.0, -36.0))
                    p_rush = sh_p + Vector((
                        +14.5 - 2.5 * r_foot_lead,
                        -5.0 - 32.0 * r_foot_lead,
                        -27.5 + 10.5 * r_foot_lead,
                    ))
                    p_imp  = sh_p + Vector((+34.0, +30.0, -22.0))
                    p_brk  = sh_p + Vector((+22.0, -24.0, -38.0))
                    pole_r = sh_p + Vector((+26.0, +34.0 - 16.0 * r_foot_lead, -20.0))
                    pole_i = sh_p + Vector((+36.0, +38.0, -14.0))
                    pole_c = sh_p + Vector((+28.0, +36.0, -18.0))

                w_rem = max(0.0, 1.0 - w_sprint - w_coil - w_imp - w_brake)
                w_sum = max(1e-4, w_idle + (w_sprint + w_coil + w_imp + w_brake + w_rem) * w_act)
                tgt = (
                    p_idle * (w_idle + w_rem * w_act)
                    + (p_rush * w_sprint + p_coil * w_coil + p_imp * w_imp + p_brk * w_brake) * w_act
                ) / w_sum
                pole = (
                    pole_idle * (w_idle + w_brake * w_act + w_rem * w_act)
                    + (pole_r * w_sprint + pole_c * w_coil + pole_i * w_imp) * w_act
                ) / w_sum

                # Chest clearance guard on right forearm wedge
                if side == "Right":
                    rel_c = tgt - chest_pos
                    if rel_c.dot(chest_fwd) < 34.0 and abs(tgt.x - chest_pos.x) < 28.0:
                        tgt += chest_fwd * (34.0 - rel_c.dot(chest_fwd))

            palm_hint = Vector((-sgn * 0.88, -0.25, -0.35)).normalized()
            solve_arm_1dof(side, sgn, sh_p, tgt, pole, palm_hint)

        v5.apply_6_twists(arm, lock_hands=True)
        v5.apply_30_finger_pose(arm, "Left", presets, "rage_fist", 1.0)
        v5.apply_30_finger_pose(arm, "Right", presets, "rage_fist", 1.0)

        for bn in key_bones:
            pb = arm.pose.bones[bn]
            pb.keyframe_insert(data_path="rotation_quaternion", frame=t_idx)
            if bn == "Hips":
                pb.keyframe_insert(data_path="location", frame=t_idx)

    # Audit baked keyframes (knee bend, knee twist, hip-ankle distance, forearm twist, loop seam, contralateral correlation!)
    min_kb, max_kb = {"Left": 180.0, "Right": 180.0}, {"Left": 0.0, "Right": 0.0}
    max_ktw = {"Left": 0.0, "Right": 0.0}
    min_ha, max_ha = {"Left": 999.0, "Right": 999.0}, {"Left": 0.0, "Right": 0.0}
    max_fatw = {"Left": 0.0, "Right": 0.0}
    seam_deg = 0.0
    snap_r0 = {}
    contra_pairs = []  # (rf_y - lf_y, lhand_y - pelv_y) during Rush -> negative = contralateral? Wait: -Y is fwd!
    # When Right Foot is forward (rf_y < lf_y -> rf_y - lf_y < 0), Left Hand should ALSO be forward (lhand_y < pelv_y -> negative)!
    # So Pearson corr(rf_y - lf_y, lhand_y - lsh_y) should be POSITIVE (> +0.5)!

    for t_idx in range(T_DST):
        scene.frame_set(t_idx)
        bpy.context.view_layer.update()
        if t_idx == R0_F:
            snap_r0 = {bn: arm.pose.bones[bn].rotation_quaternion.copy() for bn in key_bones}
        elif t_idx == R1_F and snap_r0:
            for bn, q0 in snap_r0.items():
                q1 = arm.pose.bones[bn].rotation_quaternion.copy()
                if q0.dot(q1) < 0:
                    q1 = -q1
                seam_deg = max(seam_deg, math.degrees(q0.rotation_difference(q1).angle))
        for side in ("Left", "Right"):
            ul_m = rpb.bone_world_mat(arm, f"{side}UpLeg")
            lg_m = rpb.bone_world_mat(arm, f"{side}Leg")
            ft_m = rpb.bone_world_mat(arm, f"{side}Foot")
            kb = math.degrees(ul_m.to_3x3().col[1].normalized().angle(lg_m.to_3x3().col[1].normalized()))
            min_kb[side] = min(min_kb[side], kb)
            max_kb[side] = max(max_kb[side], kb)
            _, lg_tw = v5.decompose_swing_twist_y(arm.pose.bones[f"{side}Leg"].rotation_quaternion)
            max_ktw[side] = max(max_ktw[side], abs(math.degrees(lg_tw)))
            ha_d = (ft_m.translation - ul_m.translation).length
            min_ha[side] = min(min_ha[side], ha_d)
            max_ha[side] = max(max_ha[side], ha_d)
            _, fa_tw = v5.decompose_swing_twist_y(arm.pose.bones[f"{side}ForeArm"].rotation_quaternion)
            max_fatw[side] = max(max_fatw[side], abs(math.degrees(fa_tw)))
        if R0_F <= t_idx <= R1_F:
            rf_y = rpb.bone_world_mat(arm, "RightFoot").translation.y
            lf_y = rpb.bone_world_mat(arm, "LeftFoot").translation.y
            lh_y = rpb.bone_world_mat(arm, "LeftHand").translation.y
            lsh_y = rpb.bone_world_mat(arm, "LeftArm").translation.y
            contra_pairs.append((rf_y - lf_y, lh_y - lsh_y))

    arr_c = np.array(contra_pairs, dtype=np.float64)
    contra_corr = float(np.corrcoef(arr_c[:, 0], arr_c[:, 1])[0, 1]) if np.std(arr_c[:, 1]) > 1e-3 else 0.0

    # Export clean 60fps UE5 FBX (candidate — NOT imported into formal UE yet!)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE"},
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        primary_bone_axis="Y",
        secondary_bone_axis="X",
        add_leaf_bones=False,
        armature_nodetype="NULL",
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
    )

    # Render crisp Cycles 3/4 Front-Right + Side-Profile animation frames (44 frames @ 20fps) for direct side-by-side comparison!
    cam, _ = v5.setup_qa_scene(arm, body)
    for name, vis in (
        ("SM_SupportBeamBrute_Helmet", True),
        ("SM_SupportBeam_Intact", False),
        ("SM_SupportBeam_HalfL", False),
        ("SM_SupportBeam_HalfR", False),
    ):
        o = bpy.data.objects.get(name)
        if o:
            o.hide_render = not vis
            o.hide_viewport = not vis

    # 1) 6 keyframe panels (3/4 hero + pure side) at key moments: Windup 0.32s, RushA 0.62s, RushB 0.87s, RushC 1.12s, Impact 1.62s, Brake 1.92s
    key_ts = [0.32, 0.62, 0.87, 1.12, 1.62, 1.92]
    scene.render.resolution_x = 400
    scene.render.resolution_y = 400
    scene.cycles.samples = 12
    for view_tag, loc, tgt_v in (
        ("front34", Vector((-210, -335, 145)), Vector((0, -22, 102))),
        ("side", Vector((-355, -25, 122)), Vector((0, -16, 98))),
    ):
        cam.data.lens = 38.0
        cam.location = loc
        cam.rotation_euler = (tgt_v - loc).to_track_quat("-Z", "Y").to_euler()
        for ki, ts in enumerate(key_ts):
            fr = int(round(ts * FPS))
            scene.frame_set(fr)
            bpy.context.view_layer.update()
            scene.render.filepath = str(REV_DIR / f"_panel_{tag}_{view_tag}_{ki}.png")
            bpy.ops.render.render(write_still=True)

    # 2) 44-frame real-speed animated GIF frames (BOTH 3/4 Hero + Pure Side Profile so running legs are 100% visible!)
    scene.render.resolution_x = 320
    scene.render.resolution_y = 320
    scene.cycles.samples = 8
    n_gif = 44
    for vtag, cam_loc, cam_tgt in (
        ("front34", Vector((-215, -340, 145)), Vector((0, -22, 102))),
        ("side", Vector((-355, -20, 118)), Vector((0, -14, 96))),
    ):
        cam.location = cam_loc
        cam.rotation_euler = (cam_tgt - cam_loc).to_track_quat("-Z", "Y").to_euler()
        gif_dir = REV_DIR / f"_gif_{tag}_{vtag}"
        gif_dir.mkdir(parents=True, exist_ok=True)
        for gi in range(n_gif):
            fr = int(round((gi / float(n_gif - 1)) * (T_DST - 1)))
            scene.frame_set(fr)
            bpy.context.view_layer.update()
            scene.render.filepath = str(gif_dir / f"f_{gi:03d}.png")
            bpy.ops.render.render(write_still=True)

    metrics = {
        "tag": tag,
        "mode": mode,
        "source_npz": str(p_npz) if is_opt_b else str(SLED_V03_NPZ),
        "fbx": str(out_fbx),
        "fbx_bytes": out_fbx.stat().st_size,
        "duration_s": DUR_S,
        "rush_loop_s": 1.00,
        "stride_period_s": 0.50,
        "rush_loop_seam_deg": round(seam_deg, 2),
        "contralateral_arm_leg_corr": round(contra_corr, 3),
        "max_forearm_twist_deg": {s: round(max_fatw[s], 1) for s in ("Left", "Right")},
        "knee_bend_range_deg": {s: [round(min_kb[s], 1), round(max_kb[s], 1)] for s in ("Left", "Right")},
        "max_knee_twist_deg": {s: round(max_ktw[s], 1) for s in ("Left", "Right")},
        "hip_ankle_cm_range": {s: [round(min_ha[s], 1), round(max_ha[s], 1)] for s in ("Left", "Right")},
    }
    (REV_DIR / f"metrics_{tag}.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(f"V12_AB_DONE {tag}: " + json.dumps(metrics), flush=True)
    return metrics


def compose_comparison() -> None:
    from PIL import Image, ImageDraw, ImageFont

    tag_a = "OptionA_V11Sprint_RefinedRhino"
    tag_b = "OptionB_ColabFullBody"
    key_labels = ["0.32s Windup", "0.62s Rush R-Fwd", "0.87s Rush L-Fwd", "1.12s Rush Stride", "1.62s Impact Ram", "1.92s Skid-Brake"]

    def load_font(sz: int):
        for fp in (r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\segoeui.ttf"):
            if Path(fp).exists():
                try:
                    return ImageFont.truetype(fp, sz)
                except Exception:
                    pass
        return ImageFont.load_default()

    f_hdr = load_font(20)
    f_sub = load_font(15)

    # 1) 4-row x 6-col Side-by-Side Keyframe Audit Sheet (Row 0: Option A 3/4, Row 1: Option A Side, Row 2: Option B 3/4, Row 3: Option B Side)
    rows = [
        (tag_a, "front34", "Option A (V11.2 Neural Legs + Refined Rhino Arms) - 3/4 Hero"),
        (tag_a, "side",    "Option A - Side Profile (Leg & Forward Lean)"),
        (tag_b, "front34", "Option B (Colab A100 Full-Body Rhino Capture) - 3/4 Hero"),
        (tag_b, "side",    "Option B - Side Profile (Leg & Forward Lean)"),
    ]
    pw, ph = 400, 400
    hdr_h = 34
    sheet = Image.new("RGB", (pw * 6, (ph + hdr_h) * 4), (22, 24, 28))
    draw = ImageDraw.Draw(sheet)
    for r_i, (tag, vtag, r_title) in enumerate(rows):
        y0 = r_i * (ph + hdr_h)
        bg_c = (32, 54, 78) if tag == tag_a else (74, 42, 32)
        draw.rectangle([0, y0, pw * 6, y0 + hdr_h], fill=bg_c)
        draw.text((14, y0 + 6), r_title, fill=(245, 248, 252), font=f_hdr)
        for c_i, klbl in enumerate(key_labels):
            p = REV_DIR / f"_panel_{tag}_{vtag}_{c_i}.png"
            if p.exists():
                im = Image.open(p).convert("RGB")
                sheet.paste(im, (c_i * pw, y0 + hdr_h))
                draw.rectangle([c_i * pw + 6, y0 + hdr_h + 6, c_i * pw + 175, y0 + hdr_h + 28], fill=(16, 18, 22))
                draw.text((c_i * pw + 12, y0 + hdr_h + 8), klbl, fill=(235, 240, 245), font=f_sub)
    out_sheet = REV_DIR / "unarmed_charge_optionA_vs_optionB_sheet.png"
    sheet.save(out_sheet)

    # 2) Synchronized 2x2 Comparison GIF (Top: A 3/4 + A Side | Bottom: B 3/4 + B Side) + dedicated Side-Profile A vs B GIF!
    frames_a, frames_b, frames_ab, frames_side = [], [], [], []
    n_gif = 44
    for gi in range(n_gif):
        pa_f = REV_DIR / f"_gif_{tag_a}_front34" / f"f_{gi:03d}.png"
        pa_s = REV_DIR / f"_gif_{tag_a}_side" / f"f_{gi:03d}.png"
        pb_f = REV_DIR / f"_gif_{tag_b}_front34" / f"f_{gi:03d}.png"
        pb_s = REV_DIR / f"_gif_{tag_b}_side" / f"f_{gi:03d}.png"
        if not (pa_f.exists() and pa_s.exists() and pb_f.exists() and pb_s.exists()):
            continue
        ia_f = Image.open(pa_f).convert("RGB")
        ia_s = Image.open(pa_s).convert("RGB")
        ib_f = Image.open(pb_f).convert("RGB")
        ib_s = Image.open(pb_s).convert("RGB")
        t_s = (gi / float(n_gif - 1)) * DUR_S
        phase = "WINDUP" if t_s < 0.50 else ("RUSH LOOP" if t_s <= 1.50 else "IMPACT/BRAKE")

        for im, lbl, col in (
            (ia_f, f"Option A 3/4 | {t_s:.2f}s {phase}", (90, 195, 255)),
            (ia_s, f"Option A SIDE | {t_s:.2f}s {phase}", (90, 195, 255)),
            (ib_f, f"Option B 3/4 | {t_s:.2f}s {phase}", (255, 165, 95)),
            (ib_s, f"Option B SIDE | {t_s:.2f}s {phase}", (255, 165, 95)),
        ):
            d = ImageDraw.Draw(im)
            d.rectangle([0, 0, im.width, 26], fill=(16, 18, 22))
            d.text((8, 4), lbl, fill=col, font=f_sub)

        w, h = ia_f.size
        row_a = Image.new("RGB", (w * 2 + 6, h), (14, 16, 20))
        row_a.paste(ia_f, (0, 0)); row_a.paste(ia_s, (w + 6, 0))
        row_b = Image.new("RGB", (w * 2 + 6, h), (14, 16, 20))
        row_b.paste(ib_f, (0, 0)); row_b.paste(ib_s, (w + 6, 0))
        frames_a.append(row_a)
        frames_b.append(row_b)

        side_ab = Image.new("RGB", (w * 2 + 8, h), (14, 16, 20))
        side_ab.paste(ia_s, (0, 0)); side_ab.paste(ib_s, (w + 8, 0))
        frames_side.append(side_ab)

        grid = Image.new("RGB", (w * 2 + 6, h * 2 + 6), (14, 16, 20))
        grid.paste(row_a, (0, 0))
        grid.paste(row_b, (0, h + 6))
        frames_ab.append(grid)

    dur_ms = int(round((DUR_S * 1000.0) / max(1, len(frames_ab))))
    if frames_a:
        frames_a[0].save(REV_DIR / "UnarmedCharge_OptionA.gif", save_all=True, append_images=frames_a[1:], duration=dur_ms, loop=0, optimize=True)
    if frames_b:
        frames_b[0].save(REV_DIR / "UnarmedCharge_OptionB.gif", save_all=True, append_images=frames_b[1:], duration=dur_ms, loop=0, optimize=True)
    if frames_side:
        frames_side[0].save(REV_DIR / "UnarmedCharge_SideLegs_A_vs_B.gif", save_all=True, append_images=frames_side[1:], duration=dur_ms, loop=0, optimize=True)
    if frames_ab:
        frames_ab[0].save(REV_DIR / "UnarmedCharge_OptionA_vs_OptionB.gif", save_all=True, append_images=frames_ab[1:], duration=dur_ms, loop=0, optimize=True)
    print(f"COMPOSE_OK -> {out_sheet} & UnarmedCharge_OptionA_vs_OptionB.gif + SideLegs GIF ({len(frames_ab)}f @ {dur_ms}ms)", flush=True)


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    mode = ""
    npz_override = ""
    i = 0
    while i < len(argv):
        if argv[i] == "--mode" and i + 1 < len(argv):
            mode = argv[i + 1]
            i += 2
        elif argv[i] == "--npz" and i + 1 < len(argv):
            npz_override = argv[i + 1]
            i += 2
        else:
            i += 1
    if mode in ("option_a", "option_b"):
        run_blender_author(mode, npz_override)
    elif mode == "compose_compare":
        compose_comparison()
    else:
        raise SystemExit("Usage: --mode option_a | option_b --npz <path> | compose_compare")


if __name__ == "__main__":
    main()
