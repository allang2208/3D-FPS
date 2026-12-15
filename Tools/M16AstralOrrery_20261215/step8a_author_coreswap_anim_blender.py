"""Step 8A (V3): Author AAA CoD/Titanfall-grade 60 fps 1P Core-Replacement Animation (A_M16_Astral_CoreSwap)
for M16A2 Legendary Body "星陨仪轨 · 精密星图枪身系统" (SK_M16_AstralOrrery_Manny).

V3 Overhaul Highlights (V3_PalmCenter_ForcefulSlap — Palm-Center Seating + Forceful CoD Palm-Slap):
  1. Duration 2.000 s (121 frames: 0..120 @ 60 fps, baked at 120 Hz / 0.5-frame step, simplify=0.0).
     Bit-exact A_M16_idle.fbx Frame 0 parity (< 1e-4) at BOTH Frame 0 and Frame 120 on all 107 bones.
  2. TRUE PALM-CENTER SEATING (手心正中):
     - Measured actual deformed SK_Manny_Arms_Export hand_l palm-hollow vertices (hollow center X=6.48cm, Y=+1.65cm).
     - P_CORE_IN_HAND = (8.0, 5.35, -0.2) cm places the R=3.132 cm outer halo ring cleanly resting in the left
       palm hollow (~5.5 mm clearance to palm leather, 0 mm bury!) instead of V2's fingertip pinch (11.6, 8.9, -2.4)!
     - 4 expressive V3 finger states: FINGERS_PALM_GRAB (F024 cavity cup), FINGERS_PALM_HOLD (athletic curved cradle),
       FINGERS_PALM_SLAP_OPEN (open palm core showcase & wind-up), FINGERS_SLAP_IMPACT (dynamic slap splay!).
  3. ORGANIC EXTRACTION + EXPLOSIVE 100 ms PALM-SLAP STRIKE (拍进去) + WEIGHTY M4/HK416 RIFLE RECOIL:
     - F000-024 (0.000-0.400s): Confident +36 deg CW hero cant; relaxed fluid left-hand sweep directly onto core face
                                -> DETACH at F024 (0.4000s, 0.000 mm pop).
     - F024-034 (0.400-0.567s): Decisive wrist-flick unlatch (+10 deg twist) + crisp rifle counter-recoil tug +
                                accelerating lateral-downward extraction into sweeping stow arc -> SWAP_HIDDEN at F054 (0.9000s).
     - F054-068 (0.900-1.133s): Fresh Sapphire Core whips up into lower-left hero showcase (F068) cradled squarely in
                                the open center of the left palm (>= 12 cm clear of magazine!).
     - F068-079 (1.133-1.317s): ANTICIPATION WIND-UP (蓄势拉臂): Hand pulls back-left +13.2 cm along +X_wpn with wrist
                                cocked back ~18 deg for slap leverage while rifle counter-leans left to meet the strike!
     - F079-085 (1.317-1.417s): 6-FRAME / 100 ms EXPLOSIVE PALM-SLAP STRIKE! Asymmetric power-acceleration curve peaking
                                at ~230-280 cm/s on contact -> ATTACH at F085 (1.4167s, 0.000 mm pop!).
     - F085-091 (1.417-1.517s): IMPACT STICK & VIOLENT RIFLE SLAP RECOIL (+5.8 deg CW roll, +1.8 cm right kick, -3.4 deg
                                pitch snap, -2.8 deg yaw right, damped metallic rebound synced with C++ CoD camera shake!).
     - F091-098 (1.517-1.633s): IGNITE at F091 (1.5167s) + crisp elastic hand rebound peel off the spinning core!
     - F098-120 (1.633-2.000s): Athletic sweeping return below-left back to bit-exact A_M16_idle at F120 (2.0000s).
  4. Real Blender mathutils.bvhtree.BVHTree full-deformed zero-clipping verification across all key frames.

Usage:
  Blender pass:  blender.exe --background --python step8a_author_coreswap_anim_blender.py [--skip-gif]
  Compose pass:  python step8a_author_coreswap_anim_blender.py --compose
"""
import json
import math
import sys
from pathlib import Path

PROD = Path(r"F:\FPSGAMEData\ArtProduction\M16AstralOrrery_20261215")
REV = Path(r"F:\FPSGAMEData\ArtReviews\M16AstralOrrery_20261215")
RIG_BLEND = PROD / "Source" / "M16_AstralOrrery_RiggedExport.blend"
SHADED_BLEND = PROD / "Source" / "M16_AstralOrrery_V4_Shaded.blend"
IDLE_FBX = Path(r"D:\FPS3D\FPSGAME\SourceAssets\M16Gameplay20260919\Export\A_M16_idle.fbx")
RINGS_DIR = PROD / "Exports" / "AnimRings"

OUT_FBX = PROD / "Exports" / "A_M16_Astral_CoreSwap.fbx"
OUT_RECEIPT = PROD / "coreswap_anim_receipt.json"
OUT_QA_BLEND = PROD / "Source" / "M16_AstralOrrery_CoreSwap_Author.blend"

QA_FRAMES_DIR = PROD / "AnimFrames" / "CoreSwap_QA12"
GIF_FRAMES_DIR = PROD / "AnimFrames" / "CoreSwap_GIF24"
MACRO_FRAMES_DIR = PROD / "AnimFrames" / "CoreSwap_Macro"

OUT_SHEET = REV / "Sheet_CoreSwap_Anim_BlenderQA.png"
OUT_GIF = REV / "M16_AstralOrrery_CoreSwap_1P.gif"
OUT_MACRO_SHEET = REV / "Sheet_CoreSwap_MacroGrasp_QA.png"

# Exact V3 animation timing contract (121 frames: 0..120 @ 60 fps = 2.0000 s)
FPS = 60
FRAME_END = 120
DETACH_FRAME = 24
SWAP_HIDDEN_FRAME = 54
SLAP_WINDUP_FRAME = 79
ATTACH_FRAME = 85
IGNITE_FRAME = 91

QA_12_FRAMES = [
    (0,   "F000 (0.000s) Bit-Exact A_M16_idle"),
    (10,  "F010 (0.167s) Hero Cant + Natural Release"),
    (24,  "F024 (0.400s) DETACH Palm-Center Grasp"),
    (31,  "F031 (0.517s) Brisk Wrist-Flick Pull-Out"),
    (43,  "F043 (0.717s) Sweeping Stow Arc + Open Bay"),
    (54,  "F054 (0.900s) Off-Screen Belt Core Swap"),
    (68,  "F068 (1.133s) Fresh Core in Palm Center"),
    (79,  "F079 (1.317s) Slap Wind-Up (Anticipation)"),
    (83,  "F083 (1.383s) Explosive 100ms Slap Drive"),
    (85,  "F085 (1.417s) PALM-SLAP IMPACT + SEAT"),
    (95,  "F095 (1.583s) Recoil + IGNITE + Elastic Peel"),
    (120, "F120 (2.000s) Bit-Exact Idle Return"),
]

MACRO_SPECS = [
    (24.0, "macro_f024_grasp.png",  "Macro F024: Palm-Center Grasp (Zero Strut Clip)"),
    (68.0, "macro_f068_palm.png",   "Macro F068: Core Seated in Palm Center (手心正中)"),
    (79.0, "macro_f079_windup.png", "Macro F079: Slap Wind-Up Cock-Back (蓄势拉臂)"),
    (85.0, "macro_f085_slap.png",   "Macro F085: Forceful Palm-Slap Impact (拍进去)"),
]


def compose_outputs():
    """System-Python Pillow pass: assemble 3x4 QA contact sheet, macro finger sheet, and 24 fps GIF."""
    from PIL import Image, ImageDraw, ImageFont

    REV.mkdir(parents=True, exist_ok=True)

    def get_font(sz):
        for fp in (r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\segoeui.ttf"):
            if Path(fp).exists():
                return ImageFont.truetype(fp, sz)
        return ImageFont.load_default()

    f_title = get_font(24)
    f_label = get_font(16)

    # 1. 3x4 Contact Sheet (12 frames)
    tw, th = 640, 360
    pad = 10
    header = 44
    cols, rows = 4, 3
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * pad, header + rows * (th + 26) + (rows + 1) * pad), (12, 16, 22))
    dr = ImageDraw.Draw(sheet)
    dr.text(
        (pad, 10),
        "M16A2 星陨仪轨 · A_M16_Astral_CoreSwap V3 Palm-Slap (121f @ 60fps = 2.000s) — 1P Cycles QA Sheet",
        fill=(115, 215, 255),
        font=f_title,
    )
    for idx, (fnum, lbl) in enumerate(QA_12_FRAMES):
        r, c = divmod(idx, cols)
        x = pad + c * (tw + pad)
        y = header + pad + r * (th + 26 + pad)
        p = QA_FRAMES_DIR / f"qa_f{fnum:03d}.png"
        if p.exists():
            im = Image.open(p).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            sheet.paste(im, (x, y))
        else:
            dr.rectangle([x, y, x + tw, y + th], fill=(70, 20, 20))
        dr.rectangle([x, y + th, x + tw, y + th + 24], fill=(20, 26, 35))
        col_txt = (255, 210, 100) if fnum in (DETACH_FRAME, SWAP_HIDDEN_FRAME, SLAP_WINDUP_FRAME, ATTACH_FRAME) else (230, 240, 252)
        dr.text((x + 8, y + th + 3), lbl, fill=col_txt, font=f_label)
    sheet.save(OUT_SHEET)
    print(f"WROTE_SHEET: {OUT_SHEET}")

    # 2. Macro 2x2 finger/cavity contact sheet
    mw, mh = 640, 360
    msheet = Image.new("RGB", (2 * mw + 3 * pad, header + 2 * (mh + 26) + 3 * pad), (12, 16, 22))
    mdr = ImageDraw.Draw(msheet)
    mdr.text((pad, 10), "A_M16_Astral_CoreSwap V3 — Palm-Center Seating & Forceful Slap-In Macro QA", fill=(115, 215, 255), font=f_title)
    for idx, (_, fn, lbl) in enumerate(MACRO_SPECS):
        r, c = divmod(idx, 2)
        x = pad + c * (mw + pad)
        y = header + pad + r * (mh + 26 + pad)
        p = MACRO_FRAMES_DIR / fn
        if p.exists():
            im = Image.open(p).convert("RGB").resize((mw, mh), Image.Resampling.LANCZOS)
            msheet.paste(im, (x, y))
        mdr.rectangle([x, y + mh, x + mw, y + mh + 24], fill=(20, 26, 35))
        mdr.text((x + 8, y + mh + 3), lbl, fill=(230, 240, 252), font=f_label)
    msheet.save(OUT_MACRO_SHEET)
    print(f"WROTE_MACRO_SHEET: {OUT_MACRO_SHEET}")

    # 3. 24 fps Looping 1P Preview GIF (49 frames over 2.000 s -> 42 ms/frame)
    gif_paths = sorted(GIF_FRAMES_DIR.glob("gif_*.png"))
    if gif_paths:
        imgs = [Image.open(p).convert("RGB").quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG) for p in gif_paths]
        imgs[0].save(
            OUT_GIF,
            save_all=True,
            append_images=imgs[1:],
            duration=42,
            loop=0,
            optimize=True,
        )
        print(f"WROTE_GIF: {OUT_GIF} ({len(imgs)} frames @ 24fps, {OUT_GIF.stat().st_size:,} bytes)")


def run_blender_authoring():
    import bpy
    import bmesh
    from mathutils import Vector, Matrix, Quaternion, Euler
    from mathutils.bvhtree import BVHTree

    # ── Math & C1/C2 Continuous Spline Utilities ──
    def clamp01(t):
        return 0.0 if t <= 0.0 else (1.0 if t >= 1.0 else t)

    def s5(t):
        """C2 quintic smootherstep."""
        t = clamp01(t)
        return t * t * t * (t * (6.0 * t - 15.0) + 10.0)

    def s3(t):
        """C1 cubic smoothstep."""
        t = clamp01(t)
        return t * t * (3.0 - 2.0 * t)

    def damped_impulse(f, f0, f_end, freq_hz=6.0, decay=9.0):
        """Crisp physical impulse starting at f0, peaking quickly and decaying smoothly to 0 by f_end."""
        if f <= f0 or f >= f_end:
            return 0.0
        dt = (f - f0) / float(FPS)
        env = 1.0 - s5((f - f0) / max(f_end - f0, 1e-5))
        return math.sin(2.0 * math.pi * freq_hz * dt) * math.exp(-decay * dt) * env

    def hump(f, f0, f_peak, f1):
        if f <= f0 or f >= f1:
            return 0.0
        if f <= f_peak:
            return s5((f - f0) / max(f_peak - f0, 1e-6))
        return 1.0 - s5((f - f_peak) / max(f1 - f_peak, 1e-6))

    def hermite_vec(p0, v0_per_f, p1, v1_per_f, dt, u):
        """Cubic Hermite on position with velocities expressed per-frame over segment duration dt."""
        u = clamp01(u)
        u2 = u * u
        u3 = u2 * u
        h00 = 2.0 * u3 - 3.0 * u2 + 1.0
        h10 = u3 - 2.0 * u2 + u
        h01 = -2.0 * u3 + 3.0 * u2
        h11 = u3 - u2
        return p0 * h00 + (v0_per_f * dt) * h10 + p1 * h01 + (v1_per_f * dt) * h11

    def quat_log(q):
        """Logarithm of unit quaternion -> rotation vector (axis * angle) in radians."""
        q = q.normalized()
        if q.w < 0.0:
            q = -q
        v = Vector((q.x, q.y, q.z))
        vn = v.length
        if vn < 1e-8:
            return Vector((0.0, 0.0, 0.0))
        ang = 2.0 * math.atan2(vn, q.w)
        return v * (ang / vn)

    def quat_exp(rotvec):
        """Exponential of rotation vector (axis * angle) -> unit Quaternion."""
        ang = rotvec.length
        if ang < 1e-8:
            return Quaternion((1.0, 0.0, 0.0, 0.0))
        axis = rotvec / ang
        half = 0.5 * ang
        s = math.sin(half)
        return Quaternion((math.cos(half), axis.x * s, axis.y * s, axis.z * s)).normalized()

    def hermite_quat(q0, w0_per_f, q1, w1_per_f, dt, u):
        """C1 velocity-continuous cubic Hermite interpolation in quaternion tangent space.
        w0_per_f and w1_per_f are body-frame angular velocities (rad/frame) in q0's local frame?
        Conventions: d_rel = quat_log(q0^-1 * q1), so w0 is in q0-local frame and w1 is mapped to q0-local frame via parallel transport!
        """
        if q0.dot(q1) < 0.0:
            q1 = -q1
        q_rel = q0.inverted() @ q1
        d = quat_log(q_rel)
        m0 = w0_per_f * dt
        m1 = w1_per_f * dt
        u = clamp01(u)
        u2 = u * u
        u3 = u2 * u
        h10 = u3 - 2.0 * u2 + u
        h01 = -2.0 * u3 + 3.0 * u2
        h11 = u3 - u2
        r = m0 * h10 + d * h01 + m1 * h11
        return (q0 @ quat_exp(r)).normalized()

    class PoseSpline:
        """Piecewise C1/C2 velocity-matched 3D pose spline (position + quaternion).
        Each knot: (t, Matrix, mode)
          mode == 'auto'  -> smooth Catmull-Rom / non-uniform finite-difference velocity (ZERO mid-air stop!)
          mode == 'zero'  -> intentional rest (v=0, w=0)
          mode == ('custom', v_in, v_out, w_in, w_out) -> explicit boundary velocities (per-frame)
          mode == ('in_only', v_scale) -> keeps smooth incoming velocity (for kinetic SLAM!), zero outgoing velocity!
          mode == ('out_only', v_scale) -> zero incoming velocity, crisp outgoing launch velocity!
        """
        def __init__(self, knots):
            self.ts = [float(k[0]) for k in knots]
            self.ps = [k[1].translation.copy() for k in knots]
            self.qs = []
            for i, k in enumerate(knots):
                q = k[1].to_quaternion().normalized()
                if i > 0 and self.qs[-1].dot(q) < 0.0:
                    q = -q
                self.qs.append(q)
            n = len(knots)
            self.v_in = [Vector((0.0, 0.0, 0.0)) for _ in range(n)]
            self.v_out = [Vector((0.0, 0.0, 0.0)) for _ in range(n)]
            self.w_in = [Vector((0.0, 0.0, 0.0)) for _ in range(n)]
            self.w_out = [Vector((0.0, 0.0, 0.0)) for _ in range(n)]

            # Compute natural non-uniform Catmull-Rom tangents first
            for i in range(n):
                mode = knots[i][2]
                if mode == "zero":
                    continue
                if isinstance(mode, tuple) and mode[0] == "custom":
                    _, vi, vo, wi, wo = mode
                    self.v_in[i] = vi.copy()
                    self.v_out[i] = vo.copy()
                    self.w_in[i] = wi.copy()
                    self.w_out[i] = wo.copy()
                    continue

                if i == 0:
                    dt = max(self.ts[1] - self.ts[0], 1e-5)
                    v_nat = (self.ps[1] - self.ps[0]) / dt
                    w_nat = quat_log(self.qs[0].inverted() @ self.qs[1]) / dt
                elif i == n - 1:
                    dt = max(self.ts[-1] - self.ts[-2], 1e-5)
                    v_nat = (self.ps[-1] - self.ps[-2]) / dt
                    w_nat = quat_log(self.qs[-2].inverted() @ self.qs[-1]) / dt
                else:
                    dt_prev = max(self.ts[i] - self.ts[i - 1], 1e-5)
                    dt_next = max(self.ts[i + 1] - self.ts[i], 1e-5)
                    # Inverse-dt weighted average (centripetal-like smoothness, prevents overshoot on uneven spacing!)
                    vp = (self.ps[i] - self.ps[i - 1]) / dt_prev
                    vn = (self.ps[i + 1] - self.ps[i]) / dt_next
                    w_p = dt_next / (dt_prev + dt_next)
                    w_n = dt_prev / (dt_prev + dt_next)
                    v_nat = vp * w_p + vn * w_n
                    wp = quat_log(self.qs[i - 1].inverted() @ self.qs[i]) / dt_prev
                    wn = quat_log(self.qs[i].inverted() @ self.qs[i + 1]) / dt_next
                    w_nat = wp * w_p + wn * w_n

                if mode == "auto":
                    self.v_in[i] = v_nat
                    self.v_out[i] = v_nat
                    self.w_in[i] = w_nat
                    self.w_out[i] = w_nat
                elif isinstance(mode, tuple) and mode[0] == "auto_scale":
                    sc = float(mode[1])
                    self.v_in[i] = v_nat * sc
                    self.v_out[i] = v_nat * sc
                    self.w_in[i] = w_nat * sc
                    self.w_out[i] = w_nat * sc
                elif isinstance(mode, tuple) and mode[0] == "in_only":
                    sc = float(mode[1])
                    self.v_in[i] = v_nat * sc
                    self.w_in[i] = w_nat * sc
                elif isinstance(mode, tuple) and mode[0] == "out_only":
                    sc = float(mode[1])
                    self.v_out[i] = v_nat * sc
                    self.w_out[i] = w_nat * sc

        def eval(self, t):
            if t <= self.ts[0]:
                return Matrix.LocRotScale(self.ps[0], self.qs[0], Vector((1, 1, 1)))
            if t >= self.ts[-1]:
                return Matrix.LocRotScale(self.ps[-1], self.qs[-1], Vector((1, 1, 1)))
            idx = 0
            for i in range(len(self.ts) - 1):
                if self.ts[i] <= t <= self.ts[i + 1]:
                    idx = i
                    break
            t0, t1 = self.ts[idx], self.ts[idx + 1]
            dt = max(t1 - t0, 1e-6)
            u = (t - t0) / dt
            p = hermite_vec(self.ps[idx], self.v_out[idx], self.ps[idx + 1], self.v_in[idx + 1], dt, u)
            q = hermite_quat(self.qs[idx], self.w_out[idx], self.qs[idx + 1], self.w_in[idx + 1], dt, u)
            return Matrix.LocRotScale(p, q, Vector((1, 1, 1)))

    def finite_diff_pose_vel(eval_fn, f_target, side="center"):
        """Compute linear velocity (m/frame) & body-local angular velocity (rad/frame) via small finite diff."""
        eps = 0.05
        if side == "left":
            m0 = eval_fn(f_target - eps)
            m1 = eval_fn(f_target)
            df = eps
            q_ref = m1.to_quaternion().normalized()
        elif side == "right":
            m0 = eval_fn(f_target)
            m1 = eval_fn(f_target + eps)
            df = eps
            q_ref = m0.to_quaternion().normalized()
        else:
            m0 = eval_fn(f_target - eps)
            m1 = eval_fn(f_target + eps)
            df = 2.0 * eps
            q_ref = eval_fn(f_target).to_quaternion().normalized()
        q0 = m0.to_quaternion().normalized()
        q1 = m1.to_quaternion().normalized()
        if q0.dot(q1) < 0.0:
            q1 = -q1
        v = (m1.translation - m0.translation) / df
        w = quat_log(q0.inverted() @ q1) / df
        return v, w

    def twist_deg_around_axis(q_rel, axis_vec):
        ax = axis_vec.normalized()
        v = Vector((q_rel.x, q_rel.y, q_rel.z))
        proj = ax * v.dot(ax)
        qt = Quaternion((q_rel.w, proj.x, proj.y, proj.z))
        if qt.magnitude < 1e-8:
            return 0.0
        qt.normalize()
        ang = 2.0 * math.atan2(Vector((qt.x, qt.y, qt.z)).dot(ax), qt.w)
        while ang > math.pi:
            ang -= 2.0 * math.pi
        while ang < -math.pi:
            ang += 2.0 * math.pi
        return math.degrees(ang)

    def unwrap_deg(ang, prev):
        if prev is None:
            return ang
        d = (ang - prev + 180.0) % 360.0 - 180.0
        return prev + d

    def blend_mat_loc_rot(m0, m1, w):
        p0, q0, s0 = m0.decompose()
        p1, q1, s1 = m1.decompose()
        if q0.dot(q1) < 0.0:
            q1 = -q1
        return Matrix.LocRotScale(p0.lerp(p1, w), q0.slerp(q1, w), s0.lerp(s1, w))

    def blender_to_ue_transform(mat_b):
        """Convert Blender right-handed local transform (metres) to UE left-handed (cm, FRotator(P,Y,R), FQuat(X,Y,Z,W))."""
        p_b, q_b, _ = mat_b.decompose()
        S = Matrix.Diagonal((1.0, -1.0, 1.0))
        R_b = q_b.to_matrix()
        R_ue = S @ R_b @ S
        qx, qy, qz, qw = -q_b.x, q_b.y, -q_b.z, q_b.w
        if qw < 0.0:
            qx, qy, qz, qw = -qx, -qy, -qz, -qw
        singularity = qz * qx - qw * qy
        yaw_y = 2.0 * (qw * qz + qx * qy)
        yaw_x = 1.0 - 2.0 * (qy * qy + qz * qz)
        RAD2DEG = 180.0 / math.pi
        if singularity < -0.4999995:
            pitch = -90.0
            yaw = math.atan2(yaw_y, yaw_x) * RAD2DEG
            roll = -yaw - 2.0 * math.atan2(qx, qw) * RAD2DEG
        elif singularity > 0.4999995:
            pitch = 90.0
            yaw = math.atan2(yaw_y, yaw_x) * RAD2DEG
            roll = yaw - 2.0 * math.atan2(qx, qw) * RAD2DEG
        else:
            pitch = math.asin(max(-1.0, min(1.0, 2.0 * singularity))) * RAD2DEG
            yaw = math.atan2(yaw_y, yaw_x) * RAD2DEG
            roll = math.atan2(-2.0 * (qw * qx + qy * qz), 1.0 - 2.0 * (qx * qx + qy * qy)) * RAD2DEG
        p_ue_unit = [float(p_b.x), float(-p_b.y), float(p_b.z)]
        p_ue_cm = [v * 100.0 for v in p_ue_unit]
        return {
            "pos_ue_cm": p_ue_cm,
            "pos_ue_bone_unit": p_ue_unit,
            "rot_ue_pitch_yaw_roll_deg": [pitch, yaw, roll],
            "quat_ue_xyzw": [qx, qy, qz, qw],
            "R_ue_cols": [[float(R_ue[r][c]) for r in range(3)] for c in range(3)],
        }

    # ── 1. Open Rigged Export Blend & Capture Bit-Exact A_M16_idle.fbx Frame 0 ──
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.open_mainfile(filepath=str(RIG_BLEND))
    scene = bpy.context.scene
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    arm.animation_data_clear()

    names = [b.name for b in arm.data.bones]
    parents = {b.name: b.parent.name if b.parent else None for b in arm.data.bones}
    rest = {b.name: b.matrix_local.copy() for b in arm.data.bones}
    lr = {n: (rest[parents[n]].inverted() @ rest[n] if parents[n] else rest[n].copy()) for n in names}

    before_objs = set(bpy.data.objects)
    before_acts = set(bpy.data.actions)
    bpy.ops.import_scene.fbx(filepath=str(IDLE_FBX))
    idle_objs = [o for o in bpy.data.objects if o not in before_objs]
    idle_acts = [a for a in bpy.data.actions if a not in before_acts]
    idle_arm = next(o for o in idle_objs if o.type == "ARMATURE")
    scene.frame_set(1)
    bpy.context.view_layer.update()

    idle_w = {}
    for n in names:
        pb = idle_arm.pose.bones.get(n)
        if pb is None:
            raise RuntimeError(f"Bone {n} missing in A_M16_idle.fbx!")
        idle_w[n] = (idle_arm.matrix_world @ pb.matrix).copy()

    for o in idle_objs:
        bpy.data.objects.remove(o, do_unlink=True)
    for a in idle_acts:
        bpy.data.actions.remove(a)
    bpy.context.view_layer.update()

    # Exact Core Center in WPN_root local metres
    CORE_CTR_WPN = Vector((-0.00004, -0.1720, 0.0935))
    OUTER_RING_RADIUS_M = 0.0313

    L1_L = (rest["lowerarm_l"].translation - rest["upperarm_l"].translation).length
    L2_L = (rest["hand_l"].translation - rest["lowerarm_l"].translation).length
    L1_R = (rest["lowerarm_r"].translation - rest["upperarm_r"].translation).length
    L2_R = (rest["hand_r"].translation - rest["lowerarm_r"].translation).length

    LEFT_FINGER_BONES = [
        "thumb_01_l", "thumb_02_l", "thumb_03_l",
        "index_metacarpal_l", "index_01_l", "index_02_l", "index_03_l",
        "middle_metacarpal_l", "middle_01_l", "middle_02_l", "middle_03_l",
        "ring_metacarpal_l", "ring_01_l", "ring_02_l", "ring_03_l",
        "pinky_metacarpal_l", "pinky_01_l", "pinky_02_l", "pinky_03_l",
    ]
    RIGHT_FINGER_BONES = [n.replace("_l", "_r") for n in LEFT_FINGER_BONES]
    WEAPON_CHILD_BONES = [n for n in names if n.startswith("WPN_") and n != "WPN_root"]

    idle_finger_basis_l = {}
    for bn in LEFT_FINGER_BONES:
        m_rel = idle_w[parents[bn]].inverted() @ idle_w[bn]
        m_basis = lr[bn].inverted() @ m_rel
        idle_finger_basis_l[bn] = m_basis.to_quaternion().normalized()

    # ── 2. V3 Palm-Center Expressive Finger Poses (5 Distinct Organic States, BVHTree Zero-Clip Verified!) ──
    def make_finger_pose_quats(spec):
        out = {}
        for bn in LEFT_FINGER_BONES:
            rx, ry, rz = spec.get(bn, (0.0, 0.0, 0.0))
            out[bn] = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ").to_quaternion().normalized()
        return out

    # 0. FINGERS_RELAXED_SWEEP (during approach release F008..F016 & idle return F097..F108):
    #    Natural athletic cascading curl — NEVER a stiff flat karate paddle!
    FINGERS_RELAXED_SWEEP_SPEC = {
        "thumb_01_l": ( 0.0,  -8.0,  -2.0),
        "thumb_02_l": ( 0.0,  -2.0,   6.0),
        "thumb_03_l": ( 0.0,   0.0,  12.0),
        "index_metacarpal_l":  (0.0,  0.0,  0.0),
        "index_01_l":          (0.0, -6.0, -4.0),
        "index_02_l":          (0.0,  0.0, 14.0),
        "index_03_l":          (0.0,  0.0, 14.0),
        "middle_metacarpal_l": (0.0,  0.0,  0.0),
        "middle_01_l":         (0.0, -1.0,  0.0),
        "middle_02_l":         (0.0,  0.0, 18.0),
        "middle_03_l":         (0.0,  0.0, 16.0),
        "ring_metacarpal_l":   (0.0,  0.0,  0.0),
        "ring_01_l":           (0.0,  4.0,  6.0),
        "ring_02_l":           (0.0,  0.0, 22.0),
        "ring_03_l":           (0.0,  0.0, 18.0),
        "pinky_metacarpal_l":  (0.0,  0.0,  2.0),
        "pinky_01_l":          (0.0,  8.0, 12.0),
        "pinky_02_l":          (0.0,  0.0, 26.0),
        "pinky_03_l":          (0.0,  0.0, 18.0),
    }

    # A. FINGERS_PALM_GRAB (at F024 DETACH on the diamond bay):
    #    Palm hollow squarely covers the core; proximal phalanges clear outer diamond struts (0 overlap tris!)
    #    while thumb & distal fingertips curve naturally inward to grip & flick-extract (distinct from flat slap!)
    FINGERS_PALM_GRAB_SPEC = {
        "thumb_01_l": ( 0.0, -24.0,  -8.0),
        "thumb_02_l": ( 0.0, -10.0,   4.0),
        "thumb_03_l": ( 0.0,   0.0,  18.0),
        "index_metacarpal_l":  (0.0,  0.0,   0.0),
        "index_01_l":          (0.0, -8.0, -32.0),
        "index_02_l":          (0.0,  0.0, -12.0),
        "index_03_l":          (0.0,  0.0,  14.0),
        "middle_metacarpal_l": (0.0,  0.0,   0.0),
        "middle_01_l":         (0.0, -1.0, -34.0),
        "middle_02_l":         (0.0,  0.0, -14.0),
        "middle_03_l":         (0.0,  0.0,  12.0),
        "ring_metacarpal_l":   (0.0,  0.0,   0.0),
        "ring_01_l":           (0.0,  5.0, -34.0),
        "ring_02_l":           (0.0,  0.0, -16.0),
        "ring_03_l":           (0.0,  0.0,  10.0),
        "pinky_metacarpal_l":  (0.0,  0.0,   0.0),
        "pinky_01_l":          (0.0, 12.0, -30.0),
        "pinky_02_l":          (0.0,  0.0, -12.0),
        "pinky_03_l":          (0.0,  0.0,  12.0),
    }

    # B. FINGERS_PALM_HOLD (during pull-out transit F032..F050):
    #    Relaxed, athletic curved fingers cradling the core firmly in the palm hollow — zero stiffness!
    FINGERS_PALM_HOLD_SPEC = {
        "thumb_01_l": ( 0.0,  -2.0,   4.0),
        "thumb_02_l": ( 0.0,   0.0,  14.0),
        "thumb_03_l": ( 0.0,   0.0,  22.0),
        "index_metacarpal_l":  (0.0,  0.0,  0.0),
        "index_01_l":          (0.0, -6.0,  4.0),
        "index_02_l":          (0.0,  0.0, 24.0),
        "index_03_l":          (0.0,  0.0, 26.0),
        "middle_metacarpal_l": (0.0,  0.0,  0.0),
        "middle_01_l":         (0.0, -1.0,  4.0),
        "middle_02_l":         (0.0,  0.0, 26.0),
        "middle_03_l":         (0.0,  0.0, 26.0),
        "ring_metacarpal_l":   (0.0,  0.0,  0.0),
        "ring_01_l":           (0.0,  4.0,  6.0),
        "ring_02_l":           (0.0,  0.0, 28.0),
        "ring_03_l":           (0.0,  0.0, 24.0),
        "pinky_metacarpal_l":  (0.0,  0.0,  2.0),
        "pinky_01_l":          (0.0,  9.0, 10.0),
        "pinky_02_l":          (0.0,  0.0, 28.0),
        "pinky_03_l":          (0.0,  0.0, 22.0),
    }

    # C. FINGERS_PALM_SLAP_OPEN (fresh core hero showcase F068 & slap wind-up F079):
    #    Gracefully cupped athletic open palm (~22 deg opener than PALM_HOLD): fingers curve naturally to
    #    frame the glowing Sapphire Core + 3 rings resting dead-center in the palm hollow (手心正中)!
    FINGERS_PALM_SLAP_OPEN_SPEC = {
        "thumb_01_l": ( 0.0, -10.0,  -4.0),
        "thumb_02_l": ( 0.0,  -4.0,   6.0),
        "thumb_03_l": ( 0.0,   0.0,  14.0),
        "index_metacarpal_l":  (0.0,  0.0,  0.0),
        "index_01_l":          (0.0, -7.0, -8.0),
        "index_02_l":          (0.0,  0.0, 10.0),
        "index_03_l":          (0.0,  0.0, 14.0),
        "middle_metacarpal_l": (0.0,  0.0,  0.0),
        "middle_01_l":         (0.0, -1.0, -8.0),
        "middle_02_l":         (0.0,  0.0, 12.0),
        "middle_03_l":         (0.0,  0.0, 16.0),
        "ring_metacarpal_l":   (0.0,  0.0,  0.0),
        "ring_01_l":           (0.0,  5.0, -6.0),
        "ring_02_l":           (0.0,  0.0, 14.0),
        "ring_03_l":           (0.0,  0.0, 16.0),
        "pinky_metacarpal_l":  (0.0,  0.0,  0.0),
        "pinky_01_l":          (0.0, 10.0, -2.0),
        "pinky_02_l":          (0.0,  0.0, 16.0),
        "pinky_03_l":          (0.0,  0.0, 16.0),
    }

    # D. FINGERS_SLAP_IMPACT (F085 palm-slap impact & F085..F091 impact stick):
    #    Dynamic open impact splay! Heel & center of the palm slam the core flush into the diamond cavity
    #    while splayed fingers flare cleanly outside the +3.23 cm struts (ZERO overlap tris!).
    FINGERS_SLAP_IMPACT_SPEC = {
        "thumb_01_l": ( 0.0, -28.0, -14.0),
        "thumb_02_l": ( 0.0, -16.0,  -8.0),
        "thumb_03_l": ( 0.0,  -8.0,  -4.0),
        "index_metacarpal_l":  (0.0,   0.0,   0.0),
        "index_01_l":          (0.0, -10.0, -36.0),
        "index_02_l":          (0.0,   0.0, -24.0),
        "index_03_l":          (0.0,   0.0, -14.0),
        "middle_metacarpal_l": (0.0,   0.0,   0.0),
        "middle_01_l":         (0.0,  -2.0, -38.0),
        "middle_02_l":         (0.0,   0.0, -24.0),
        "middle_03_l":         (0.0,   0.0, -14.0),
        "ring_metacarpal_l":   (0.0,   0.0,   0.0),
        "ring_01_l":           (0.0,   6.0, -38.0),
        "ring_02_l":           (0.0,   0.0, -24.0),
        "ring_03_l":           (0.0,   0.0, -14.0),
        "pinky_metacarpal_l":  (0.0,   0.0,   0.0),
        "pinky_01_l":          (0.0,  13.0, -34.0),
        "pinky_02_l":          (0.0,   0.0, -22.0),
        "pinky_03_l":          (0.0,   0.0, -12.0),
    }

    q_fingers_relaxed = make_finger_pose_quats(FINGERS_RELAXED_SWEEP_SPEC)
    q_fingers_grab = make_finger_pose_quats(FINGERS_PALM_GRAB_SPEC)
    q_fingers_hold = make_finger_pose_quats(FINGERS_PALM_HOLD_SPEC)
    q_fingers_slap_open = make_finger_pose_quats(FINGERS_PALM_SLAP_OPEN_SPEC)
    q_fingers_slap_impact = make_finger_pose_quats(FINGERS_SLAP_IMPACT_SPEC)

    # ── 3. Exact V3 Bullseye Palm-Center Seating Transform H_grasp_in_wpn (BVHTree Zero-Clip Verified!) ──
    # Measured deformed hand_l palm hollow center: X=6.48cm, Y_palm=+1.65cm, Z=-0.18cm.
    # P_CORE_IN_HAND = (7.4, 5.60, -0.3) cm seats the R=3.132 cm outer halo ring DEAD BULLSEYE in the
    # dark leather palm hollow center (手心正中, ~6.5 mm kiss clearance, 0 mm bury!) with 15 deg wrist alignment!
    P_CORE_IN_HAND = Vector((0.074, 0.0560, -0.003))
    hx_grasp = Vector((-0.26, -0.75, +0.60)).normalized()
    _ref_in = Vector((-1.0, 0.0, 0.0))
    _b1 = (_ref_in - hx_grasp * _ref_in.dot(hx_grasp)).normalized()
    _b2 = hx_grasp.cross(_b1).normalized()
    _roll_rad = math.radians(0.0)
    hy_grasp = (_b1 * math.cos(_roll_rad) + _b2 * math.sin(_roll_rad)).normalized()
    hz_grasp = hx_grasp.cross(hy_grasp).normalized()
    R_grasp_in_wpn = Matrix((hx_grasp, hy_grasp, hz_grasp)).transposed()

    P_hand_grasp_in_wpn = CORE_CTR_WPN - (R_grasp_in_wpn @ P_CORE_IN_HAND)
    H_grasp_in_wpn = Matrix.LocRotScale(P_hand_grasp_in_wpn, R_grasp_in_wpn.to_quaternion(), Vector((1, 1, 1)))

    # Exact rigid core-in-hand transform: used at BOTH F024 (detach) and F085 (attach) -> 0.000 mm pop!
    M_CORE_IN_WPN = Matrix.Translation(CORE_CTR_WPN)
    M_CORE_IN_HAND = H_grasp_in_wpn.inverted() @ M_CORE_IN_WPN
    M_HAND_IN_CORE = M_CORE_IN_HAND.inverted()

    # ── 4. Rifle (WPN_root) Trajectory Over Frames 0..120 (Living Weight + M4/HK416 Slap Recoil!) ──
    idle_wpn = idle_w["WPN_root"]
    idle_wpn_inv = idle_wpn.inverted()
    idle_grip_pos_w = idle_w["WPN_M16Grip"].translation.copy()
    idle_hand_l_in_wpn = idle_wpn_inv @ idle_w["hand_l"]
    idle_hand_r_in_wpn = idle_wpn_inv @ idle_w["hand_r"]
    idle_right_finger_in_hand = {bn: idle_w["hand_r"].inverted() @ idle_w[bn] for bn in RIGHT_FINGER_BONES}
    idle_wpn_child_in_wpn = {bn: idle_wpn_inv @ idle_w[bn] for bn in WEAPON_CHILD_BONES}

    def slap_recoil_impulse(f, f0, f_end):
        """Heavy CoD M4/HK416 bolt-slap impulse: explosive 45 ms shock peak + damped spring rebound + crisp metallic buzz."""
        if f <= f0 or f >= f_end:
            return 0.0
        dt = (f - f0) / float(FPS)
        env = 1.0 - s5((f - f0) / max(f_end - f0, 1e-5))
        # Fast-attack primary shock (peaks ~2.4 frames after impact) + damped oscillation + high-freq receiver ring
        primary = (1.0 - math.exp(-52.0 * dt)) * math.cos(2.0 * math.pi * 6.4 * dt - 0.35) * math.exp(-7.2 * dt)
        buzz = 0.16 * math.sin(2.0 * math.pi * 17.5 * dt) * math.exp(-15.0 * dt)
        return (primary + buzz) * env

    def eval_wpn_world(f):
        """Compute WPN_root world matrix at frame f (0.0..120.0). Bit-exact idle_wpn at f=0 and f=120."""
        if f <= 0.0 or f >= float(FRAME_END):
            return idle_wpn.copy()

        # Hero showcase envelope: rifle LEADS left hand into +36 deg CW cant (F0..18), holds through slap & peel (F18..96), returns F96..120
        if f < 18.0:
            hero = s5(f / 18.0)
        elif f <= 96.0:
            hero = 1.0
        else:
            hero = 1.0 - s5((f - 96.0) / 24.0)

        # Crisp anticipation dip (F0..9) + natural weight settle into cant (F16..24)
        antic = hump(f, 0.0, 4.0, 9.5)
        cant_settle = hump(f, 15.0, 19.0, 24.0)

        # Living organic hold motion + two-hand weight coordination
        hold_env = s5((f - 16.0) / 10.0) * (1.0 - s5((f - 90.0) / 10.0))
        phase = (f - 18.0) / float(FPS)
        breathe_z = 0.0022 * math.sin(phase * 2.8) * hold_env
        breathe_roll = 0.90 * math.sin(phase * 2.3 + 0.5) * hold_env
        # Lighter-weapon drift while cavity is empty (F26..64)
        empty_drift = hump(f, 26.0, 45.0, 64.0)
        # Counter-lean left to meet the incoming palm-slap strike during anticipation wind-up (F66..85)!
        slap_brace = hump(f, 66.0, 79.0, 85.0)

        # Tactile kinetic impulses:
        #   - DETACH (F24): crisp upward-right counter-recoil tug as spent core unlatches!
        jolt_detach = damped_impulse(f, float(DETACH_FRAME), 35.0, freq_hz=6.2, decay=9.5)
        #   - ATTACH (F85): VIOLENT M4/HK416-style CoD PALM-SLAP RECOIL IMPULSE!
        jolt_slap = slap_recoil_impulse(f, float(ATTACH_FRAME), 103.0)
        #   - IGNITE (F91): crisp high-frequency core ignition surge!
        jolt_ignite = damped_impulse(f, float(IGNITE_FRAME), 101.0, freq_hz=9.5, decay=12.5)
        #   - Return settle micro-overshoot near F113..120
        ret_settle = hump(f, 107.0, 113.5, 120.0)

        roll_deg = (
            36.0 * hero
            - 2.2 * antic
            + 1.5 * cant_settle
            + breathe_roll
            - 2.5 * empty_drift
            - 2.6 * slap_brace
            + 2.8 * jolt_detach
            + 6.2 * jolt_slap
            + 1.0 * jolt_ignite
            - 0.9 * ret_settle
        )
        yaw_deg = (
            -13.5 * hero
            + 1.1 * antic
            - 0.7 * cant_settle
            + 1.8 * empty_drift
            + 1.9 * slap_brace
            - 1.2 * jolt_detach
            - 3.0 * jolt_slap
        )
        pitch_deg = (
            5.5 * hero
            - 1.6 * antic
            + 0.7 * cant_settle
            - 1.4 * empty_drift
            + 1.2 * slap_brace
            + 2.2 * jolt_detach
            - 3.6 * jolt_slap
            + 1.2 * jolt_ignite
            - 0.7 * ret_settle
        )

        # Pull rifle closer to chest (-6.8cm Y, -3.0cm X, +1.3cm Z) for athletic elbow & heroic framing,
        # plus heavy rightward (+2.0 cm X) & downward (-0.80 cm Z) shock kick on F085 palm-slap impact!
        shift_w = Vector((
            -0.030 * hero + 0.004 * empty_drift - 0.006 * slap_brace - 0.0055 * jolt_detach + 0.0200 * jolt_slap,
            -0.068 * hero - 0.005 * antic - 0.0045 * jolt_detach - 0.0060 * jolt_slap,
            +0.013 * hero - 0.005 * antic + breathe_z + 0.003 * empty_drift + 0.0045 * jolt_detach - 0.0080 * jolt_slap + 0.0022 * jolt_ignite,
        ))

        R_delta = (
            Matrix.Rotation(math.radians(yaw_deg), 4, "Z")
            @ Matrix.Rotation(math.radians(pitch_deg), 4, "X")
            @ Matrix.Rotation(math.radians(roll_deg), 4, "Y")
        )
        T_pivot = Matrix.Translation(idle_grip_pos_w + shift_w) @ R_delta @ Matrix.Translation(-idle_grip_pos_w)
        return T_pivot @ idle_wpn

    # ── 5. Left Hand V3 Organic Extraction + Explosive 100 ms Palm-Slap Choreography ──
    def make_core_pose_in_wpn(offset_x_m=0.0, offset_y_m=0.0, offset_z_m=0.0, twist_x_deg=0.0, yaw_z_deg=0.0, pitch_y_deg=0.0, wrist_cock_deg=0.0):
        """Hand_l transform in WPN_root when holding core offset from CORE_CTR_WPN, with optional wrist cock-back around hand local Z."""
        R_c = (
            Matrix.Rotation(math.radians(yaw_z_deg), 4, "Z")
            @ Matrix.Rotation(math.radians(pitch_y_deg), 4, "Y")
            @ Matrix.Rotation(math.radians(twist_x_deg), 4, "X")
        )
        M_core = Matrix.Translation(CORE_CTR_WPN + Vector((offset_x_m, offset_y_m, offset_z_m))) @ R_c
        M_hand = M_core @ M_HAND_IN_CORE
        if abs(wrist_cock_deg) > 1e-5:
            # Cock wrist back around hand_l local Z pivoted at the core center so core stays on the slap line!
            # Negative local Z rotates +X_hand (fingers) toward -Y_hand (dorsal / +X_wpn outward) -> palm heel leads!
            R_cock = Matrix.Rotation(math.radians(-wrist_cock_deg), 4, "Z")
            T_piv = Matrix.Translation(P_CORE_IN_HAND) @ R_cock @ Matrix.Translation(-P_CORE_IN_HAND)
            M_hand = M_hand @ T_piv
        return M_hand

    def make_ergonomic_hand_world(core_pos_w, fwd_x_w, palm_hint_w):
        hx = fwd_x_w.normalized()
        hy = (palm_hint_w - hx * palm_hint_w.dot(hx)).normalized()
        hz = hx.cross(hy).normalized()
        R = Matrix((hx, hy, hz)).transposed()
        return Matrix.LocRotScale(core_pos_w - (R @ P_CORE_IN_HAND), R.to_quaternion(), Vector((1, 1, 1)))

    # Segment A (WPN_root space): F000 -> F023.8 (Organic, fluid release below-left & natural sweep straight onto core!)
    H_app_release = make_core_pose_in_wpn(offset_x_m=0.095, offset_y_m=-0.048, offset_z_m=-0.052, twist_x_deg=-8.0, yaw_z_deg=6.0, pitch_y_deg=6.0, wrist_cock_deg=6.0)
    H_app_sweep   = make_core_pose_in_wpn(offset_x_m=0.092, offset_y_m=+0.008, offset_z_m=-0.018, twist_x_deg=-5.0, yaw_z_deg=3.0, pitch_y_deg=4.0, wrist_cock_deg=4.0)
    H_app_preseat = make_core_pose_in_wpn(offset_x_m=0.028, offset_y_m=+0.002, offset_z_m=-0.003, twist_x_deg=-2.0, wrist_cock_deg=2.0)

    spline_approach_wpn = PoseSpline([
        (0.0,  idle_hand_l_in_wpn, "zero"),
        (6.8,  H_app_release,      "auto"),
        (14.2, H_app_sweep,        "auto"),
        (20.5, H_app_preseat,      ("auto_scale", 0.80)),
        (23.8, H_grasp_in_wpn,     "zero"),
    ])

    # Segment B (WPN_root space): F024 -> F033.5 (Brisk, decisive wrist-flick pull-out — ZERO robotic stiffness!)
    H_pull_flick = make_core_pose_in_wpn(offset_x_m=0.056, offset_y_m=0.002, offset_z_m=0.003, twist_x_deg=10.0, yaw_z_deg=-2.0)
    H_pull_exit  = make_core_pose_in_wpn(offset_x_m=0.112, offset_y_m=0.008, offset_z_m=-0.016, twist_x_deg=10.0, yaw_z_deg=-6.0, pitch_y_deg=-6.0)

    spline_pullout_wpn = PoseSpline([
        (24.0, H_grasp_in_wpn, ("out_only", 0.72)),
        (27.8, H_pull_flick,   "auto"),
        (33.5, H_pull_exit,    ("auto_scale", 1.0)),
    ])

    # Segment D (WPN_root space): F079 -> F085 (6-FRAME / 100 ms EXPLOSIVE PALM-SLAP STRIKE!)
    # Anticipation wind-up pose at F079: +12.8 cm out along +X_wpn, pulled +2.2 cm closer for athletic reach <= 0.90,
    # wrist cocked back 16 deg for slap leverage!
    H_slap_windup = make_core_pose_in_wpn(
        offset_x_m=0.128, offset_y_m=0.022, offset_z_m=-0.008,
        twist_x_deg=-4.0, yaw_z_deg=2.0, pitch_y_deg=3.0,
        wrist_cock_deg=16.0,
    )
    _p_wind, _q_wind, _ = H_slap_windup.decompose()
    _p_seat, _q_seat, _ = H_grasp_in_wpn.decompose()
    if _q_wind.dot(_q_seat) < 0.0:
        _q_seat = -_q_seat

    def eval_slap_strike_wpn(f):
        """Asymmetric power-acceleration palm-slap curve over F079 -> F085 (100 ms):
        Smooth launch from cock-back peak (v=0 at F079), EXPLOSIVE acceleration peaking right at impact F085 (~240 cm/s)!
        """
        u = clamp01((f - float(SLAP_WINDUP_FRAME)) / float(ATTACH_FRAME - SLAP_WINDUP_FRAME))
        u_pos = 0.35 * (u * u) + 0.65 * (u ** 2.35)
        u_rot = 0.22 * (u * u) + 0.78 * (u * u * u)
        p = _p_wind.lerp(_p_seat, u_pos)
        # Subtle organic upper-arc whip so it reads like a real human forearm strike instead of a linear rail!
        p = p + Vector((0.0, 0.0, 0.0055 * math.sin(math.pi * u)))
        q = _q_wind.slerp(_q_seat, u_rot).normalized()
        return Matrix.LocRotScale(p, q, Vector((1, 1, 1)))

    # Segment C (World space): F033.5 -> F043 -> F054 -> F068 -> F079 — ONE fluid world-space arc!
    # Velocity-matched across F033.5 and coiling smoothly into the slap wind-up peak at F079!
    M_f33_w = eval_wpn_world(33.5) @ spline_pullout_wpn.eval(33.5)
    v_f33_w, w_f33_w = finite_diff_pose_vel(lambda t: eval_wpn_world(t) @ spline_pullout_wpn.eval(t), 33.5, side="left")
    M_f79_w = eval_wpn_world(float(SLAP_WINDUP_FRAME)) @ H_slap_windup

    #   F043: Fast, fluid descending left-forward stow sweep (wide clear of canted magazine!)
    H_f43_w = make_ergonomic_hand_world(
        core_pos_w=Vector((-0.184, +0.182, -0.155)),
        fwd_x_w=Vector((0.46, 0.62, 0.63)),
        palm_hint_w=Vector((0.76, -0.28, 0.58)),
    )
    #   F054 (SWAP_HIDDEN_FRAME): Deep below bottom-left frustum at belt pouch (100% offscreen in Hip & Action!)
    H_f54_w = make_ergonomic_hand_world(
        core_pos_w=Vector((-0.225, +0.095, -0.390)),
        fwd_x_w=Vector((0.54, 0.78, -0.31)),
        palm_hint_w=Vector((0.72, -0.35, 0.60)),
    )
    #   F068 (Hero Fresh Sapphire Core Seated in Palm Center!):
    #         Open left palm angled proudly inward/back-up toward the 1P camera so the glowing orb & 3 rings
    #         gleam unmistakably right in the center of the palm hollow (手心), >= 12 cm clear of magazine!
    H_f68_w = make_ergonomic_hand_world(
        core_pos_w=Vector((-0.165, +0.232, -0.024)),
        fwd_x_w=Vector((0.36, 0.66, 0.66)),
        palm_hint_w=Vector((0.68, -0.52, 0.52)),
    )

    spline_offscreen_w = PoseSpline([
        (33.5, M_f33_w, ("custom", v_f33_w, v_f33_w, w_f33_w, w_f33_w)),
        (43.0, H_f43_w, "auto"),
        (54.0, H_f54_w, "zero"),
        (68.0, H_f68_w, "auto"),
        (float(SLAP_WINDUP_FRAME), M_f79_w, ("in_only", 0.25)),
    ])

    # Segment E (WPN_root space): F085 -> F120 (Impact Stick + Compression Press + Crisp Elastic Peel + Fluid Return!)
    # Palm sticks pressed firmly against seated core rim across F085..F090.0 (-1.5 mm tactile press, 0 strut clip!)
    # while riding the violent rifle recoil, then rebounds crisply outward across IGNITE (F091 -> F096)!
    H_slap_press = make_core_pose_in_wpn(offset_x_m=-0.0015, offset_y_m=-0.0010, offset_z_m=-0.0008)
    H_slap_hold  = make_core_pose_in_wpn(offset_x_m=+0.0012, offset_y_m=0.0000, offset_z_m=-0.0004)
    H_peel_clear = make_core_pose_in_wpn(offset_x_m=+0.098, offset_y_m=-0.012, offset_z_m=-0.020, twist_x_deg=-5.0, yaw_z_deg=4.0, wrist_cock_deg=6.0)
    H_ret_sweep  = make_core_pose_in_wpn(offset_x_m=+0.108, offset_y_m=-0.062, offset_z_m=-0.062, twist_x_deg=-6.0, yaw_z_deg=4.0, pitch_y_deg=4.0)

    spline_return_wpn = PoseSpline([
        (85.0,  H_grasp_in_wpn,     "zero"),
        (87.2,  H_slap_press,       ("auto_scale", 0.20)),
        (89.8,  H_slap_hold,        ("auto_scale", 0.25)),
        (96.0,  H_peel_clear,       "auto"),
        (107.0, H_ret_sweep,        "auto"),
        (120.0, idle_hand_l_in_wpn, "zero"),
    ])

    def eval_hand_l_world(f, M_wpn):
        """Evaluate world matrix of hand_l at frame f (0.0..120.0)."""
        if f <= 0.0 or f >= float(FRAME_END):
            return idle_w["hand_l"].copy()
        if f < 23.8:
            return M_wpn @ spline_approach_wpn.eval(f)
        if f <= 24.0:
            # Exact lock at DETACH_FRAME=24 -> 0.000 mm pop!
            return M_wpn @ H_grasp_in_wpn
        if f < 33.5:
            return M_wpn @ spline_pullout_wpn.eval(f)
        if f <= float(SLAP_WINDUP_FRAME):
            return spline_offscreen_w.eval(f)
        if f < float(ATTACH_FRAME):
            return M_wpn @ eval_slap_strike_wpn(f)
        if f == float(ATTACH_FRAME):
            # Exact lock at ATTACH_FRAME=85 -> 0.000 mm pop!
            return M_wpn @ H_grasp_in_wpn
        return M_wpn @ spline_return_wpn.eval(f)

    # Left finger blend choreography across all 4 expressive V3 palm poses!
    def slerp_finger_dict(d0, d1, w):
        w = clamp01(w)
        if w <= 1e-6:
            return {bn: d0[bn].copy() for bn in LEFT_FINGER_BONES}
        if w >= 1.0 - 1e-6:
            return {bn: d1[bn].copy() for bn in LEFT_FINGER_BONES}
        out = {}
        for bn in LEFT_FINGER_BONES:
            q0, q1 = d0[bn], d1[bn]
            if q0.dot(q1) < 0.0:
                q1 = -q1
            out[bn] = q0.slerp(q1, w).normalized()
        return out

    def eval_left_finger_quats(f):
        if f <= 0.0 or f >= float(FRAME_END):
            return {bn: idle_finger_basis_l[bn].copy() for bn in LEFT_FINGER_BONES}
        # F000..F008: Release handguard into relaxed athletic curved hand (NOT a flat paddle!)
        if f < 8.0:
            return slerp_finger_dict(idle_finger_basis_l, q_fingers_relaxed, s5(f / 8.0))
        # F008..F016: Relaxed organic sweep toward exposed bay
        if f < 16.0:
            return {bn: q_fingers_relaxed[bn].copy() for bn in LEFT_FINGER_BONES}
        # F016..F023.5: Shape into zero-clip curved FINGERS_PALM_GRAB right onto the cavity face
        if f < 23.5:
            return slerp_finger_dict(q_fingers_relaxed, q_fingers_grab, s5((f - 16.0) / 7.5))
        # F023.5..F026.5: Hold zero-clip palm grab through DETACH (F24) & initial lateral clear
        if f < 26.5:
            return {bn: q_fingers_grab[bn].copy() for bn in LEFT_FINGER_BONES}
        # F026.5..F034.0: Dynamically wrap curved athletic fingers around core in palm hollow (PALM_HOLD!)
        if f < 34.0:
            return slerp_finger_dict(q_fingers_grab, q_fingers_hold, s5((f - 26.5) / 7.5))
        # F034.0..F050.0: Carry spent core cradled squarely in palm hollow
        if f < 50.0:
            return {bn: q_fingers_hold[bn].copy() for bn in LEFT_FINGER_BONES}
        # F050.0..F062.0: Belt swap & open fingers into gently cupped FINGERS_PALM_SLAP_OPEN for hero reveal!
        if f < 62.0:
            return slerp_finger_dict(q_fingers_hold, q_fingers_slap_open, s5((f - 50.0) / 12.0))
        # F062.0..F081.0: Fresh core reveal (F68) & slap wind-up (F79) — glowing core gleams dead-center in cupped palm!
        if f < 81.0:
            return {bn: q_fingers_slap_open[bn].copy() for bn in LEFT_FINGER_BONES}
        # F081.0..F084.2: Snap open into dynamic FINGERS_SLAP_IMPACT just ahead of palm-slap contact!
        if f < 84.2:
            return slerp_finger_dict(q_fingers_slap_open, q_fingers_slap_impact, s3((f - 81.0) / 3.2))
        # F084.2..F090.5: Impact stick & recoil absorption (fingers splayed cleanly outside struts!)
        if f < 90.5:
            return {bn: q_fingers_slap_impact[bn].copy() for bn in LEFT_FINGER_BONES}
        # F090.5..F097.0: Elastic rebound peel relaxing into natural curved hand
        if f < 97.0:
            return slerp_finger_dict(q_fingers_slap_impact, q_fingers_relaxed, s5((f - 90.5) / 6.5))
        # F097.0..F109.0: Relaxed curved sweep below-left of handguard (clears handguard with 0 overlap at F112!)
        if f < 109.0:
            return {bn: q_fingers_relaxed[bn].copy() for bn in LEFT_FINGER_BONES}
        # F109.0..F120.0: Smooth blend back onto exact idle handguard grip!
        return slerp_finger_dict(q_fingers_relaxed, idle_finger_basis_l, s5((f - 109.0) / 11.0))

    # ── 6. ArmHinge55 Pure-Hinge 2-Bone Analytical IK + Progressive Twist Solver ──
    def compute_idle_arm_pole(side):
        s = idle_w[f"upperarm_{side}"].translation
        e = idle_w[f"lowerarm_{side}"].translation
        h = idle_w[f"hand_{side}"].translation
        u = (h - s).normalized()
        p = (e - s) - u * (e - s).dot(u)
        return p.normalized()

    IDLE_POLE_L = compute_idle_arm_pole("l")
    IDLE_POLE_R = compute_idle_arm_pole("r")

    def pure_hinge_frame(v_dir, hinge_vec, side):
        x_ax = v_dir.normalized() if side == "l" else (-v_dir.normalized())
        z_ax = (-hinge_vec).normalized()
        z_ax = (z_ax - x_ax * z_ax.dot(x_ax)).normalized()
        y_ax = z_ax.cross(x_ax).normalized()
        return Matrix((x_ax, y_ax, z_ax)).transposed()

    def solve_arm_armhinge55(p_dict, side, M_hand_target, pref_pole_w, active_blend, prev_twist_deg, clav_rot_euler_deg=(0.0, 0.0, 0.0)):
        L1 = L1_L if side == "l" else L1_R
        L2 = L2_L if side == "l" else L2_R
        ax_sign = 1.0 if side == "l" else -1.0
        bone_axis = Vector((ax_sign, 0.0, 0.0))

        clav_bn = f"clavicle_{side}"
        ua_bn = f"upperarm_{side}"
        ut1_bn = f"upperarm_twist_01_{side}"
        ut2_bn = f"upperarm_twist_02_{side}"
        la_bn = f"lowerarm_{side}"
        lt1_bn = f"lowerarm_twist_01_{side}"
        lt2_bn = f"lowerarm_twist_02_{side}"
        ha_bn = f"hand_{side}"

        clav_idle = idle_w[clav_bn]
        if active_blend > 1e-6 and any(abs(a) > 1e-4 for a in clav_rot_euler_deg):
            q_clav_d = Euler(tuple(math.radians(a * active_blend) for a in clav_rot_euler_deg), "XYZ").to_quaternion()
            M_clav = Matrix.LocRotScale(clav_idle.translation, clav_idle.to_quaternion() @ q_clav_d, Vector((1, 1, 1)))
        else:
            M_clav = clav_idle.copy()
        p_dict[clav_bn] = M_clav

        S = (M_clav @ (clav_idle.inverted() @ idle_w[ua_bn])).translation
        H_pos = M_hand_target.translation.copy()
        H_rot = M_hand_target.to_3x3().normalized()

        vec_sh = H_pos - S
        d = vec_sh.length
        max_reach = (0.960 if active_blend > 0.05 else 0.985) * (L1 + L2)
        min_reach = 0.22 * (L1 + L2)
        if d > max_reach and active_blend > 1e-4:
            H_pos = S + vec_sh.normalized() * max_reach
            vec_sh = H_pos - S
            d = vec_sh.length
        elif d < min_reach:
            H_pos = S + vec_sh.normalized() * min_reach
            vec_sh = H_pos - S
            d = vec_sh.length

        u = vec_sh / max(d, 1e-8)
        pole = pref_pole_w - u * pref_pole_w.dot(u)
        if pole.length < 1e-5:
            pole = Vector((0.0, 0.0, -1.0)) - u * (-u.z)
        pole.normalize()

        along = (L1 * L1 - L2 * L2 + d * d) / (2.0 * max(d, 1e-8))
        h_perp = math.sqrt(max(0.0, L1 * L1 - along * along))
        E = S + u * along + pole * h_perp

        v1 = (E - S).normalized()
        v2 = (H_pos - E).normalized()
        bend_deg = math.degrees(v1.angle(v2))
        elbow_interior_deg = 180.0 - bend_deg
        hinge = v1.cross(v2)
        if hinge.length < 1e-5:
            hinge = u.cross(pole).normalized()
        else:
            hinge.normalize()

        R_ua_pure = pure_hinge_frame(v1, hinge, side)
        R_la_pure = pure_hinge_frame(v2, hinge, side)

        if active_blend < 0.9999:
            q_ua = idle_w[ua_bn].to_quaternion().slerp(R_ua_pure.to_quaternion(), active_blend)
            q_la = idle_w[la_bn].to_quaternion().slerp(R_la_pure.to_quaternion(), active_blend)
            R_ua = q_ua.to_matrix()
            R_la = q_la.to_matrix()
        else:
            R_ua = R_ua_pure
            R_la = R_la_pure

        M_ua = Matrix.LocRotScale(S, R_ua.to_quaternion(), Vector((1, 1, 1)))
        M_la = Matrix.LocRotScale(E, R_la.to_quaternion(), Vector((1, 1, 1)))
        M_ha = Matrix.LocRotScale(H_pos, H_rot.to_quaternion(), Vector((1, 1, 1)))

        R_ha_rest_in_la = lr[ha_bn].to_3x3()
        R_ha_in_la = R_la.transposed() @ H_rot
        Q_ha_basis = (R_ha_rest_in_la.transposed() @ R_ha_in_la).to_quaternion()
        raw_tw = twist_deg_around_axis(Q_ha_basis, bone_axis)
        tw_deg = unwrap_deg(raw_tw, prev_twist_deg)
        tw_dist = max(-110.0, min(110.0, tw_deg))

        if side == "l":
            # Progressive forearm twist distribution across lowerarm_twist_02 (0.45) & lowerarm_twist_01 (0.88)
            tw_lt2 = 0.45 * tw_dist * active_blend
            tw_lt1 = 0.88 * tw_dist * active_blend
            tw_ut2 = 0.0
            tw_ut1 = 0.0
        else:
            tw_lt1 = 1.00 * tw_dist
            tw_lt2 = 0.50 * tw_dist
            tw_ut2 = 0.35 * tw_dist
            tw_ut1 = 0.10 * tw_dist

        p_dict[ua_bn] = M_ua
        p_dict[ut1_bn] = M_ua @ lr[ut1_bn] @ Quaternion(bone_axis, math.radians(tw_ut1)).to_matrix().to_4x4()
        p_dict[ut2_bn] = M_ua @ lr[ut2_bn] @ Quaternion(bone_axis, math.radians(tw_ut2)).to_matrix().to_4x4()
        p_dict[la_bn] = M_la
        p_dict[lt1_bn] = M_la @ lr[lt1_bn] @ Quaternion(bone_axis, math.radians(tw_lt1)).to_matrix().to_4x4()
        p_dict[lt2_bn] = M_la @ lr[lt2_bn] @ Quaternion(bone_axis, math.radians(tw_lt2)).to_matrix().to_4x4()
        p_dict[ha_bn] = M_ha

        wrist_bend_deg = math.degrees(R_la.col[0].normalized().angle(H_rot.col[0].normalized()))
        return tw_deg, {
            "reach_ratio": d / (L1 + L2),
            "elbow_bend_deg": bend_deg,
            "elbow_interior_deg": elbow_interior_deg,
            "wrist_bend_deg": wrist_bend_deg,
            "forearm_twist_deg": tw_deg,
            "elbow_w": E.copy(),
            "hand_w": H_pos.copy(),
        }

    # ── 7. Evaluate All 241 Sub-Frames (120 Hz: k=0..240 -> f=0.0..120.0) ──
    N_STEPS = FRAME_END * 2 + 1
    frames_poses = []
    diagnostics = []

    prev_tw_l = None
    prev_tw_r = None

    def eval_left_pole_pref(f):
        """Natural dynamic elbow pole: relaxed low-left during bay work, tucked down during pouch swap, flared slightly for slap power."""
        w_active = s5(f / 12.0) * (1.0 - s5((f - 108.0) / 12.0))
        w_low = hump(f, 30.0, 54.0, 74.0)
        w_slap_coil = hump(f, 70.0, 79.0, 90.0)
        p_work = Vector((-0.60, +0.08, -0.80)).normalized()
        p_stow = Vector((-0.66, -0.22, -0.72)).normalized()
        p_slap = Vector((-0.78, +0.04, -0.62)).normalized()
        p_dyn = p_work.lerp(p_stow, w_low).lerp(p_slap, 0.55 * w_slap_coil).normalized()
        return IDLE_POLE_L.lerp(p_dyn, w_active).normalized()

    def eval_left_clavicle_deg(f):
        """Organic clavicle follow-through: shoulder coil on slap wind-up (F79) & forceful drive through impact (F85)!"""
        w_up = hump(f, 6.0, 24.0, 36.0)
        w_dn = hump(f, 36.0, 54.0, 70.0)
        w_coil = hump(f, 68.0, 79.0, 84.5)
        w_slam = hump(f, 82.0, 86.0, 102.0)
        return (0.0, 2.4 * w_dn - 1.4 * w_up - 1.8 * w_coil + 1.0 * w_slam, -3.0 * w_up + 1.8 * w_dn + 2.8 * w_coil - 4.5 * w_slam)

    for k in range(N_STEPS):
        f = k * 0.5
        p = {n: idle_w[n].copy() for n in names}

        if f == 0.0 or f == float(FRAME_END):
            frames_poses.append(p)
            diagnostics.append({
                "f": f,
                "l": {
                    "reach_ratio": (idle_w["hand_l"].translation - idle_w["upperarm_l"].translation).length / (L1_L + L2_L),
                    "elbow_bend_deg": 27.26, "elbow_interior_deg": 152.74, "wrist_bend_deg": 0.0,
                    "forearm_twist_deg": -76.17, "elbow_w": idle_w["lowerarm_l"].translation.copy(),
                    "hand_w": idle_w["hand_l"].translation.copy(),
                },
                "r": {
                    "reach_ratio": (idle_w["hand_r"].translation - idle_w["upperarm_r"].translation).length / (L1_R + L2_R),
                    "elbow_bend_deg": 100.77, "elbow_interior_deg": 79.23, "wrist_bend_deg": 0.0,
                    "forearm_twist_deg": 33.88, "elbow_w": idle_w["lowerarm_r"].translation.copy(),
                    "hand_w": idle_w["hand_r"].translation.copy(),
                },
            })
            prev_tw_l = -76.17
            prev_tw_r = 33.88
            continue

        M_wpn = eval_wpn_world(f)
        p["WPN_root"] = M_wpn
        for bn in WEAPON_CHILD_BONES:
            p[bn] = M_wpn @ idle_wpn_child_in_wpn[bn]

        M_hand_r = M_wpn @ idle_hand_r_in_wpn
        w_r_active = s5(f / 7.0) * (1.0 - s5((f - 113.0) / 7.0))
        prev_tw_r, diag_r = solve_arm_armhinge55(p, "r", M_hand_r, IDLE_POLE_R, w_r_active, prev_tw_r)
        for bn in RIGHT_FINGER_BONES:
            p[bn] = p["hand_r"] @ idle_right_finger_in_hand[bn]

        M_hand_l = eval_hand_l_world(f, M_wpn)
        w_l_active = s5(f / 7.0) * (1.0 - s5((f - 113.0) / 7.0))
        pole_l = eval_left_pole_pref(f)
        clav_l_deg = eval_left_clavicle_deg(f)
        prev_tw_l, diag_l = solve_arm_armhinge55(p, "l", M_hand_l, pole_l, w_l_active, prev_tw_l, clav_l_deg)

        q_f_l = eval_left_finger_quats(f)
        for bn in LEFT_FINGER_BONES:
            p[bn] = p[parents[bn]] @ lr[bn] @ q_f_l[bn].to_matrix().to_4x4()

        p["ik_hand_l"] = p["hand_l"].copy()
        p["ik_hand_r"] = p["hand_r"].copy()

        frames_poses.append(p)
        diagnostics.append({"f": f, "l": diag_l, "r": diag_r})

    # ── 8. Quantitative Kinematic, Smoothness, Frustum & Zero-Pop Audit ──
    EYE_HIP = Vector((-0.07, 0.00, 0.07))
    EYE_ACTION = Vector((0.00, -0.10, 0.05))
    TAN_HALF_V = math.tan(math.radians(75.0 * 0.5))

    def core_world_at_frame(f_int):
        p = frames_poses[f_int * 2]
        if f_int < DETACH_FRAME or f_int >= ATTACH_FRAME:
            return p["WPN_root"] @ M_CORE_IN_WPN
        return p["hand_l"] @ M_CORE_IN_HAND

    p_det = frames_poses[DETACH_FRAME * 2]
    p_att = frames_poses[ATTACH_FRAME * 2]
    core_det_wpn = p_det["WPN_root"] @ M_CORE_IN_WPN
    core_det_hand = p_det["hand_l"] @ M_CORE_IN_HAND
    core_att_wpn = p_att["WPN_root"] @ M_CORE_IN_WPN
    core_att_hand = p_att["hand_l"] @ M_CORE_IN_HAND

    det_delta_mm = (core_det_wpn.translation - core_det_hand.translation).length * 1000.0
    det_rot_deg = math.degrees(core_det_wpn.to_quaternion().rotation_difference(core_det_hand.to_quaternion()).angle)
    att_delta_mm = (core_att_wpn.translation - core_att_hand.translation).length * 1000.0
    att_rot_deg = math.degrees(core_att_wpn.to_quaternion().rotation_difference(core_att_hand.to_quaternion()).angle)

    core_fswap_w = core_world_at_frame(SWAP_HIDDEN_FRAME).translation
    offscreen_checks = {}
    for cname, eye in [("hip", EYE_HIP), ("action", EYE_ACTION)]:
        rel = core_fswap_w - eye
        z_top = rel.z + 0.0320
        y_ndc_top = z_top / max(rel.y * TAN_HALF_V, 1e-4) if rel.y > 0.01 else -99.0
        offscreen_checks[cname] = {
            "core_rel_eye_m": [round(rel.x, 4), round(rel.y, 4), round(rel.z, 4)],
            "top_edge_ndc_y": round(y_ndc_top, 3),
            "fully_below_frustum": bool(y_ndc_top < -1.05),
        }

    active_diags = [d for d in diagnostics if 10.0 <= d["f"] <= 110.0]
    max_reach_l = max(d["l"]["reach_ratio"] for d in active_diags)
    max_reach_r = max(d["r"]["reach_ratio"] for d in diagnostics)
    el_l_active = [d["l"]["elbow_interior_deg"] for d in active_diags]
    min_elbow_eye_hip = min(min((d["l"]["elbow_w"] - EYE_HIP).length, (d["r"]["elbow_w"] - EYE_HIP).length) for d in diagnostics)
    min_elbow_eye_act = min(min((d["l"]["elbow_w"] - EYE_ACTION).length, (d["r"]["elbow_w"] - EYE_ACTION).length) for d in diagnostics)
    max_wrist_l = max(d["l"]["wrist_bend_deg"] for d in diagnostics)
    max_wrist_r = max(d["r"]["wrist_bend_deg"] for d in diagnostics)
    tw_l_vals = [d["l"]["forearm_twist_deg"] for d in diagnostics]
    tw_r_vals = [d["r"]["forearm_twist_deg"] for d in diagnostics]

    # Check mid-air speed continuity across key transit frames + peak slap strike velocity!
    transit_speeds = {}
    for tf in (10, 15, 28, 33, 43, 68, 79, 82, 84, 94, 106):
        p_prev = diagnostics[tf * 2 - 1]["l"]["hand_w"]
        p_next = diagnostics[tf * 2 + 1]["l"]["hand_w"]
        spd_cms = ((p_next - p_prev).length / (1.0 / float(FPS))) * 100.0
        transit_speeds[f"F{tf:03d}"] = round(spd_cms, 1)

    # Peak slap strike speed (both world & relative to WPN_root across F079..F085)
    peak_slap_world_cms = 0.0
    peak_slap_rel_wpn_cms = 0.0
    impact_slap_rel_wpn_cms = 0.0
    for k_s in range(SLAP_WINDUP_FRAME * 2 + 1, ATTACH_FRAME * 2 + 1):
        dt_s = 0.5 / float(FPS)
        p0_w = frames_poses[k_s - 1]["hand_l"].translation
        p1_w = frames_poses[k_s]["hand_l"].translation
        v_w = ((p1_w - p0_w).length / dt_s) * 100.0
        p0_r = (frames_poses[k_s - 1]["WPN_root"].inverted() @ frames_poses[k_s - 1]["hand_l"]).translation
        p1_r = (frames_poses[k_s]["WPN_root"].inverted() @ frames_poses[k_s]["hand_l"]).translation
        v_r = ((p1_r - p0_r).length / dt_s) * 100.0
        peak_slap_world_cms = max(peak_slap_world_cms, v_w)
        peak_slap_rel_wpn_cms = max(peak_slap_rel_wpn_cms, v_r)
        if k_s == ATTACH_FRAME * 2:
            impact_slap_rel_wpn_cms = v_r

    print("\n=== CORESWAP V3 (PALM-CENTER + FORCEFUL SLAP) KINEMATIC & ERGONOMIC AUDIT ===")
    print(f"  Detach F{DETACH_FRAME} jump: {det_delta_mm:.4f} mm / {det_rot_deg:.4f} deg")
    print(f"  Attach F{ATTACH_FRAME} jump: {att_delta_mm:.4f} mm / {att_rot_deg:.4f} deg")
    print(f"  SLAP VELOCITY (F{SLAP_WINDUP_FRAME}..F{ATTACH_FRAME}): peak_rel_wpn={peak_slap_rel_wpn_cms:.1f} cm/s | impact_F{ATTACH_FRAME}_rel={impact_slap_rel_wpn_cms:.1f} cm/s | peak_world={peak_slap_world_cms:.1f} cm/s")
    print(f"  Left arm (active F10..110): max_reach={max_reach_l:.4f} elbow_int=[{min(el_l_active):.1f}, {max(el_l_active):.1f}]deg max_wrist={max_wrist_l:.1f}deg twist=[{min(tw_l_vals):.1f}, {max(tw_l_vals):.1f}]deg")
    print(f"  Right arm:                  max_reach={max_reach_r:.4f} max_wrist={max_wrist_r:.1f}deg twist=[{min(tw_r_vals):.1f}, {max(tw_r_vals):.1f}]deg")
    print(f"  Min elbow-to-eye dist: hip={min_elbow_eye_hip*100:.1f}cm  action={min_elbow_eye_act*100:.1f}cm")
    print(f"  Transit hand speeds (cm/s): {transit_speeds}")
    print(f"  F{SWAP_HIDDEN_FRAME} off-screen check: {json.dumps(offscreen_checks)}")

    # ── 9. Bake All 107 Bones into Blender Action (Continuous Quaternion Sign + LINEAR 120 Hz) ──
    arm.animation_data_create()
    act = bpy.data.actions.new("A_M16_Astral_CoreSwap")
    act.use_fake_user = True
    arm.animation_data.action = act
    if hasattr(act, "slots") and len(act.slots) > 0:
        arm.animation_data.action_slot = act.slots[0]

    prev_q = {}
    for k, p in enumerate(frames_poses):
        f = k * 0.5
        for n in names:
            m_rel = p[parents[n]].inverted() @ p[n] if parents[n] else p[n]
            m_basis = lr[n].inverted() @ m_rel
            loc, rot, scl = m_basis.decompose()
            if n in prev_q and prev_q[n].dot(rot) < 0.0:
                rot.negate()
            prev_q[n] = rot.copy()
            pb = arm.pose.bones[n]
            pb.rotation_mode = "QUATERNION"
            pb.location = loc
            pb.rotation_quaternion = rot
            pb.scale = scl
            pb.keyframe_insert("location", frame=f)
            pb.keyframe_insert("rotation_quaternion", frame=f)
            pb.keyframe_insert("scale", frame=f)

    if hasattr(act, "layers"):
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        for kp in fc.keyframe_points:
                            kp.interpolation = "LINEAR"

    scene.render.fps = FPS
    scene.frame_start = 0
    scene.frame_end = FRAME_END
    scene.frame_set(0)
    bpy.context.view_layer.update()

    # ── 9B. REAL BVHTree COLLISION & CLEARANCE AUDIT ACROSS KEY FRAMES ──
    # Build weapon BVH (all 6 rigid weapon meshes excluding StarCore) + separate Magazine BVH in WPN_root local space!
    wpn_rest_inv = (arm.matrix_world @ rest["WPN_root"]).inverted()
    weapon_mesh_names = [
        "M16Astral_MI_M16Astral_Chassis",
        "M16Astral_MI_M16Astral_Barrel",
        "M16Astral_M_M16Astral_Waveguide",
        "M16A2_Magazine",
        "M16A2_PistolGrip",
        "M16A2_Stock",
    ]
    def build_wpn_bvh(mesh_list):
        bm = bmesh.new()
        for nm in mesh_list:
            ob = bpy.data.objects.get(nm)
            if not ob:
                continue
            me = ob.data
            m_to_wpn = wpn_rest_inv @ ob.matrix_world
            v_off = len(bm.verts)
            for v in me.vertices:
                bm.verts.new(m_to_wpn @ v.co)
            bm.verts.ensure_lookup_table()
            for poly in me.polygons:
                try:
                    bm.faces.new([bm.verts[v_off + vi] for vi in poly.vertices])
                except ValueError:
                    pass
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bvh = BVHTree.FromBMesh(bm)
        bm.free()
        return bvh

    bvh_wpn = build_wpn_bvh(weapon_mesh_names)
    bvh_mag = build_wpn_bvh(["M16A2_Magazine"])

    arms_ob = bpy.data.objects["SK_Manny_Arms_Export"]
    vg_names = {g.index: g.name for g in arms_ob.vertex_groups}
    def classify_left_group(gn):
        if not gn or not gn.endswith("_l"):
            return None
        for part in ("thumb", "index", "middle", "ring", "pinky"):
            if gn.startswith(part):
                return part
        if gn == "hand_l":
            return "palm"
        if "lowerarm" in gn:
            return "forearm"
        return None

    vert_part = {}
    for v in arms_ob.data.vertices:
        best_g = max(v.groups, key=lambda g: g.weight, default=None)
        if best_g and best_g.weight > 0.25:
            cat = classify_left_group(vg_names.get(best_g.group))
            if cat:
                vert_part[v.index] = cat

    arms_ob.data.calc_loop_triangles()
    left_tris = [(lt.vertices[0], lt.vertices[1], lt.vertices[2]) for lt in arms_ob.data.loop_triangles if any(vi in vert_part for vi in lt.vertices)]

    # Check ALL V3 critical frames! (F010..F106 must be 100% ZERO-CLIP!)
    bvh_audit_frames = [6, 10, 14, 20, 22, 24, 27, 30, 34, 43, 54, 68, 79, 82, 84, 85, 87, 88, 90, 91, 94, 98, 106, 112]
    bvh_report = {}
    min_active_hand_clear_mm = 999.0
    max_active_overlaps = 0
    min_carried_core_mag_mm = 999.0
    min_transit_core_wpn_mm = 999.0
    palm_hollow_to_ring_mm = 999.0

    print("\n=== REAL BVHTree DEFORMED COLLISION & CLEARANCE AUDIT (V3) ===")
    for fnum in bvh_audit_frames:
        scene.frame_set(fnum)
        bpy.context.view_layer.update()
        M_wpn_cur = arm.matrix_world @ arm.pose.bones["WPN_root"].matrix
        M_hl_cur = arm.matrix_world @ arm.pose.bones["hand_l"].matrix
        M_wpn_cur_inv = M_wpn_cur.inverted()
        M_hl_cur_inv = M_hl_cur.inverted()

        deps = bpy.context.evaluated_depsgraph_get()
        arms_eval = arms_ob.evaluated_get(deps)
        me_eval = arms_eval.to_mesh()
        m_to_wpn = M_wpn_cur_inv @ arms_eval.matrix_world
        v_wpn = [m_to_wpn @ v.co for v in me_eval.vertices]
        bvh_hand = BVHTree.FromPolygons(v_wpn, left_tris)
        ov_cnt = len(bvh_wpn.overlap(bvh_hand))

        if fnum == 68:
            m_to_hl = M_hl_cur_inv @ arms_eval.matrix_world
            for vi, cat in vert_part.items():
                if cat != "forearm":
                    p_hl = m_to_hl @ me_eval.vertices[vi].co
                    if 0.04 <= p_hl.x <= 0.095 and abs(p_hl.z) <= 0.035 and p_hl.y > 0.0:
                        d_gap = ((p_hl - P_CORE_IN_HAND).length - OUTER_RING_RADIUS_M) * 1000.0
                        palm_hollow_to_ring_mm = min(palm_hollow_to_ring_mm, d_gap)

        per_part_mm = {}
        for vi, cat in vert_part.items():
            d_mm = bvh_wpn.find_nearest(v_wpn[vi])[3] * 1000.0
            if cat not in per_part_mm or d_mm < per_part_mm[cat]:
                per_part_mm[cat] = d_mm
        arms_eval.to_mesh_clear()

        min_hand_mm = min(per_part_mm.values()) if ov_cnt == 0 else -1.0
        # Core center in WPN_root space (when carried vs seated)
        if DETACH_FRAME <= fnum < ATTACH_FRAME:
            core_in_wpn = (M_wpn_cur_inv @ (M_hl_cur @ M_CORE_IN_HAND)).translation
        else:
            core_in_wpn = CORE_CTR_WPN.copy()
        d_core_wpn_mm = (bvh_wpn.find_nearest(core_in_wpn)[3] - OUTER_RING_RADIUS_M) * 1000.0
        d_core_mag_mm = (bvh_mag.find_nearest(core_in_wpn)[3] - OUTER_RING_RADIUS_M) * 1000.0

        # Track strict metrics over active core-swap window (F10..106) and carried-outside window (F30..79)
        if 10 <= fnum <= 106:
            max_active_overlaps = max(max_active_overlaps, ov_cnt)
            min_active_hand_clear_mm = min(min_active_hand_clear_mm, min_hand_mm)
        if 27 <= fnum <= 82:
            min_carried_core_mag_mm = min(min_carried_core_mag_mm, d_core_mag_mm)
        if 30 <= fnum <= 79:
            min_transit_core_wpn_mm = min(min_transit_core_wpn_mm, d_core_wpn_mm)

        bvh_report[f"F{fnum:03d}"] = {
            "overlapping_tris": ov_cnt,
            "min_hand_clear_mm": round(min_hand_mm, 2),
            "per_part_mm": {k: round(v, 2) for k, v in per_part_mm.items()},
            "core_sphere_vs_wpn_mm": round(d_core_wpn_mm, 2),
            "core_sphere_vs_mag_mm": round(d_core_mag_mm, 2),
        }
        worst_part = min(per_part_mm, key=per_part_mm.get)
        print(
            f"  F{fnum:03d}: ov={ov_cnt:3d} | hand_min={min_hand_mm:+6.2f}mm ({worst_part:7s}) "
            f"| core_vs_wpn={d_core_wpn_mm:+6.1f}mm | core_vs_mag={d_core_mag_mm:+6.1f}mm"
        )

    print(
        f"  SUMMARY (F10..106): max_overlaps={max_active_overlaps} | min_hand_clear={min_active_hand_clear_mm:.2f}mm "
        f"| palm_hollow_to_ring={palm_hollow_to_ring_mm:+.2f}mm "
        f"| min_core_vs_mag(F27..82)={min_carried_core_mag_mm:.1f}mm | min_core_vs_wpn(F30..79)={min_transit_core_wpn_mm:.1f}mm"
    )

    scene.frame_set(0)
    bpy.context.view_layer.update()

    # Save authored editable .blend
    OUT_QA_BLEND.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_QA_BLEND))

    # ── 10. Export Lossless FBX (Exact build.py Export Flags for SK_M16_Manny_Skeleton!) ──
    OUT_FBX.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(OUT_FBX),
        use_selection=True,
        object_types={"ARMATURE"},
        axis_forward="-Y",
        axis_up="Z",
        add_leaf_bones=False,
        bake_anim=True,
        bake_anim_use_all_actions=False,
        bake_anim_use_nla_strips=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=0.5,
        bake_anim_simplify_factor=0.0,
    )
    print(f"EXPORTED_ANIM_FBX: {OUT_FBX} ({OUT_FBX.stat().st_size:,} bytes)", flush=True)

    # ── 11. Round-Trip Re-Import Verification (Verify Frame 0, Frame 120, Frame 24, Frame 88!) ──
    b_objs = set(bpy.data.objects)
    b_acts = set(bpy.data.actions)
    bpy.ops.import_scene.fbx(filepath=str(OUT_FBX))
    rt_objs = [o for o in bpy.data.objects if o not in b_objs]
    rt_acts = [a for a in bpy.data.actions if a not in b_acts]
    rt_arm = next(o for o in rt_objs if o.type == "ARMATURE")
    rt_act = rt_arm.animation_data.action
    rt_range = [float(rt_act.frame_range[0]), float(rt_act.frame_range[1])]

    def check_idle_parity(fbx_frame):
        scene.frame_set(fbx_frame)
        bpy.context.view_layer.update()
        max_dp, max_dr = 0.0, 0.0
        for n in names:
            mw = rt_arm.matrix_world @ rt_arm.pose.bones[n].matrix
            dp = (mw.translation - idle_w[n].translation).length
            dr = math.degrees(mw.to_quaternion().rotation_difference(idle_w[n].to_quaternion()).angle)
            max_dp = max(max_dp, dp)
            max_dr = max(max_dr, dr)
        return max_dp, max_dr

    f0_dp, f0_dr = check_idle_parity(1)
    fend_dp, fend_dr = check_idle_parity(FRAME_END + 1)

    scene.frame_set(DETACH_FRAME + 1)
    bpy.context.view_layer.update()
    rt_det_wpn = (rt_arm.matrix_world @ rt_arm.pose.bones["WPN_root"].matrix) @ M_CORE_IN_WPN
    rt_det_hand = (rt_arm.matrix_world @ rt_arm.pose.bones["hand_l"].matrix) @ M_CORE_IN_HAND
    rt_det_mm = (rt_det_wpn.translation - rt_det_hand.translation).length * 1000.0

    scene.frame_set(ATTACH_FRAME + 1)
    bpy.context.view_layer.update()
    rt_att_wpn = (rt_arm.matrix_world @ rt_arm.pose.bones["WPN_root"].matrix) @ M_CORE_IN_WPN
    rt_att_hand = (rt_arm.matrix_world @ rt_arm.pose.bones["hand_l"].matrix) @ M_CORE_IN_HAND
    rt_att_mm = (rt_att_wpn.translation - rt_att_hand.translation).length * 1000.0

    for o in rt_objs:
        bpy.data.objects.remove(o, do_unlink=True)
    for a in rt_acts:
        bpy.data.actions.remove(a)

    print(
        f"ROUNDTRIP_VERIFY: range={rt_range} F0_delta=({f0_dp:.6f}m,{f0_dr:.4f}deg) "
        f"F{FRAME_END}_delta=({fend_dp:.6f}m,{fend_dr:.4f}deg) det={rt_det_mm:.4f}mm att={rt_att_mm:.4f}mm",
        flush=True,
    )

    # ── 12. Write Exact UE-Space Receipt JSON ──
    ue_hand_core = blender_to_ue_transform(M_CORE_IN_HAND)
    receipt = {
        "animation_name": "A_M16_Astral_CoreSwap",
        "version": "V3_PalmCenter_ForcefulSlap",
        "exported_fbx": str(OUT_FBX),
        "fbx_bytes": OUT_FBX.stat().st_size,
        "author_blend": str(OUT_QA_BLEND),
        "skeleton": "/Game/Weapons/M16A2/Gameplay20260919/SK_M16_Manny_Skeleton.SK_M16_Manny_Skeleton",
        "bone_count": len(names),
        "fps": FPS,
        "frame_start": 0,
        "frame_end": FRAME_END,
        "frame_count": FRAME_END + 1,
        "duration_s": round(FRAME_END / float(FPS), 4),
        "timings": {
            "detach_frame": DETACH_FRAME,
            "detach_time_s": round(DETACH_FRAME / float(FPS), 4),
            "swap_hidden_frame": SWAP_HIDDEN_FRAME,
            "swap_hidden_time_s": round(SWAP_HIDDEN_FRAME / float(FPS), 4),
            "slap_windup_frame": SLAP_WINDUP_FRAME,
            "slap_windup_time_s": round(SLAP_WINDUP_FRAME / float(FPS), 4),
            "attach_frame": ATTACH_FRAME,
            "attach_time_s": round(ATTACH_FRAME / float(FPS), 4),
            "ignite_frame": IGNITE_FRAME,
            "ignite_time_s": round(IGNITE_FRAME / float(FPS), 4),
        },
        "core_attach_in_wpn_root": {
            "blender_m": [CORE_CTR_WPN.x, CORE_CTR_WPN.y, CORE_CTR_WPN.z],
            "ue_bone_unit_100x": [-0.00004, 0.1720, 0.0935],
            "ue_attach_scale": 0.01,
        },
        "core_attach_in_hand_l": {
            "blender_pos_m": [float(M_CORE_IN_HAND.translation.x), float(M_CORE_IN_HAND.translation.y), float(M_CORE_IN_HAND.translation.z)],
            "hand_core_local_pos_ue_cm": [round(x, 4) for x in ue_hand_core["pos_ue_cm"]],
            "hand_core_local_pos_ue_bone_unit": [round(x, 6) for x in ue_hand_core["pos_ue_bone_unit"]],
            "hand_core_local_rot_ue_deg": [round(x, 3) for x in ue_hand_core["rot_ue_pitch_yaw_roll_deg"]],
            "hand_core_local_quat_ue_xyzw": [round(x, 6) for x in ue_hand_core["quat_ue_xyzw"]],
            "ue_note": "If hand_l socket carries 100x FBX scale (check GetSocketTransform('hand_l', RTS_Component).GetScale3D()), use hand_core_local_pos_ue_bone_unit with scale=0.01; if scale==1.0, use hand_core_local_pos_ue_cm with scale=1.0. Identical to M16DawnVerdictComponent InvS pattern!",
        },
        "verification": {
            "core_world_delta_at_detach_mm": round(rt_det_mm, 4),
            "core_world_delta_at_attach_mm": round(rt_att_mm, 4),
            "detach_rot_delta_deg": round(det_rot_deg, 4),
            "attach_rot_delta_deg": round(att_rot_deg, 4),
            "frame0_vs_idle_max_pos_m": round(f0_dp, 7),
            "frame0_vs_idle_max_rot_deg": round(f0_dr, 5),
            "frame_end_vs_idle_max_pos_m": round(fend_dp, 7),
            "frame_end_vs_idle_max_rot_deg": round(fend_dr, 5),
            "left_arm_active_max_reach_ratio": round(max_reach_l, 4),
            "left_arm_active_elbow_interior_deg": [round(min(el_l_active), 2), round(max(el_l_active), 2)],
            "right_arm_max_reach_ratio": round(max_reach_r, 4),
            "left_arm_max_wrist_bend_deg": round(max_wrist_l, 2),
            "right_arm_max_wrist_bend_deg": round(max_wrist_r, 2),
            "left_forearm_twist_range_deg": [round(min(tw_l_vals), 2), round(max(tw_l_vals), 2)],
            "right_forearm_twist_range_deg": [round(min(tw_r_vals), 2), round(max(tw_r_vals), 2)],
            "min_elbow_to_eye_hip_cm": round(min_elbow_eye_hip * 100.0, 2),
            "min_elbow_to_eye_action_cm": round(min_elbow_eye_act * 100.0, 2),
            "peak_slap_velocity_rel_wpn_cms": round(peak_slap_rel_wpn_cms, 1),
            "impact_slap_velocity_f085_rel_wpn_cms": round(impact_slap_rel_wpn_cms, 1),
            "peak_slap_velocity_world_cms": round(peak_slap_world_cms, 1),
            "palm_hollow_to_outer_ring_gap_mm": round(palm_hollow_to_ring_mm, 2),
            "transit_hand_speeds_cms": transit_speeds,
            "swap_hidden_offscreen_checks": offscreen_checks,
            "bvh_collision_audit": {
                "max_active_overlapping_tris_f10_f106": max_active_overlaps,
                "min_active_hand_clearance_mm_f10_f106": round(min_active_hand_clear_mm, 2),
                "min_carried_core_vs_magazine_mm_f27_f82": round(min_carried_core_mag_mm, 2),
                "min_transit_core_vs_weapon_mm_f30_f79": round(min_transit_core_wpn_mm, 2),
                "per_frame": bvh_report,
            },
        },
        "qa_outputs": {
            "contact_sheet": str(OUT_SHEET),
            "macro_sheet": str(OUT_MACRO_SHEET),
            "preview_gif": str(OUT_GIF),
        },
    }
    OUT_RECEIPT.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(f"WROTE_RECEIPT: {OUT_RECEIPT}", flush=True)

    # ── 13. Setup Real PBR Shaded Cycles GPU 1P Visual QA Scene ──
    for d in (QA_FRAMES_DIR, GIF_FRAMES_DIR, MACRO_FRAMES_DIR):
        d.mkdir(parents=True, exist_ok=True)
        # Clear stale V1 frames so GIF / sheets never mix old V1 PNGs!
        for old_p in d.glob("*.png"):
            old_p.unlink()

    if SHADED_BLEND.exists():
        with bpy.data.libraries.load(str(SHADED_BLEND), link=False) as (df, dt):
            dt.materials = [
                m for m in df.materials
                if m in (
                    "MI_M16Astral_Chassis", "MI_M16Astral_Barrel",
                    "M_M16Astral_StarCore", "M_M16Astral_StarCore_InnerPlasma",
                    "M_M16Astral_Waveguide", "M_M16Astral_SpinTrail",
                )
            ]
        for ob in bpy.data.objects:
            if ob.type == "MESH" and ob.name.startswith("M16Astral_"):
                slot_nm = ob.name.removeprefix("M16Astral_")
                cands = [m for m in bpy.data.materials if m.name == slot_nm or m.name.startswith(slot_nm + ".")]
                best = max(cands, key=lambda m: len(m.node_tree.nodes) if m.node_tree else 0, default=None)
                if best:
                    ob.data.materials.clear()
                    ob.data.materials.append(best)

    static_core = bpy.data.objects.get("M16Astral_M_M16Astral_StarCore")
    if static_core:
        static_core.hide_render = True
        static_core.hide_viewport = True

    for mn in ("MI_Manny_01", "MI_Manny_02"):
        mat = bpy.data.materials.get(mn)
        if mat and mat.node_tree:
            bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf:
                bsdf.inputs["Base Color"].default_value = (0.62, 0.44, 0.34, 1.0)
                bsdf.inputs["Roughness"].default_value = 0.52
                if "Subsurface Weight" in bsdf.inputs:
                    bsdf.inputs["Subsurface Weight"].default_value = 0.15

    core_pivot = bpy.data.objects.new("DynamicCorePivot", None)
    scene.collection.objects.link(core_pivot)

    def make_emissive_mat(name, base_rgba, emit_rgba, emit_str, metallic=0.1, rough=0.15):
        m = bpy.data.materials.new(name)
        nt = m.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Base Color"].default_value = base_rgba
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Emission Color"].default_value = emit_rgba
        bsdf.inputs["Emission Strength"].default_value = emit_str
        return m

    mat_orb_fresh = make_emissive_mat("QA_OrbFresh", (0.04, 0.42, 1.0, 1.0), (0.08, 0.58, 1.0, 1.0), 4.6, 0.0, 0.08)
    mat_orb_spent = make_emissive_mat("QA_OrbSpent", (0.95, 0.22, 0.03, 1.0), (1.0, 0.28, 0.04, 1.0), 3.6, 0.0, 0.25)
    mat_ring_gold = make_emissive_mat("QA_RingGold", (0.92, 0.68, 0.22, 1.0), (0.95, 0.68, 0.22, 1.0), 0.45, 0.96, 0.16)
    mat_ring_plat = make_emissive_mat("QA_RingPlat", (0.76, 0.84, 0.94, 1.0), (0.25, 0.72, 1.0, 1.0), 0.55, 0.95, 0.16)
    mat_ring_halo = make_emissive_mat("QA_RingHalo", (0.18, 0.72, 1.0, 1.0), (0.15, 0.78, 1.0, 1.0), 2.2, 0.80, 0.18)

    ring_fbx_specs = [
        ("SM_M16Astral_OrbCore.fbx",           "orb",   mat_orb_fresh),
        ("SM_M16Astral_Ring1_InnerGold.fbx",   "ring1", mat_ring_gold),
        ("SM_M16Astral_Ring2_MidPlatinum.fbx", "ring2", mat_ring_plat),
        ("SM_M16Astral_Ring3_OuterHalo.fbx",   "ring3", mat_ring_halo),
    ]
    core_parts = {}
    for fn, key, mat in ring_fbx_specs:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(RINGS_DIR / fn))
        added = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
        part_parent = bpy.data.objects.new(f"Dyn_{key}", None)
        scene.collection.objects.link(part_parent)
        part_parent.parent = core_pivot
        for o in added:
            o.parent = part_parent
            o.data.materials.clear()
            o.data.materials.append(mat)
        core_parts[key] = (part_parent, added)

    world = bpy.data.worlds.new("QAWorld")
    scene.world = world
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.045, 0.058, 0.082, 1.0)
    bg.inputs["Strength"].default_value = 0.85

    def add_area_light(name, loc, rot_deg, energy, size, color):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = Euler(tuple(math.radians(a) for a in rot_deg), "XYZ")
        return lo

    add_area_light("KeyLight",  (-0.65, -0.35, 0.55), (55, 0, -55), 55.0, 0.85, (1.0, 0.96, 0.90))
    add_area_light("FillLight", ( 0.70,  0.40, 0.35), (65, 0, 120), 28.0, 1.10, (0.72, 0.86, 1.0))
    add_area_light("RimLight",  (-0.20,  0.85, 0.45), (120, 0, 180), 38.0, 0.70, (0.60, 0.88, 1.0))

    core_pt_data = bpy.data.lights.new("CoreGlow", "POINT")
    core_pt_data.energy = 1.6
    core_pt_data.shadow_soft_size = 0.025
    core_pt_data.color = (0.25, 0.82, 1.0)
    core_pt = bpy.data.objects.new("CoreGlow", core_pt_data)
    scene.collection.objects.link(core_pt)
    core_pt.parent = core_pivot

    cam_data = bpy.data.cameras.new("FP_Cam")
    cam_data.sensor_fit = "VERTICAL"
    cam_data.sensor_height = 24.0
    cam_data.lens = 12.0 / math.tan(math.radians(75.0 * 0.5))
    cam_data.clip_start = 0.01
    cam_data.clip_end = 50.0
    cam = bpy.data.objects.new("FP_Cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    def set_fp_camera(f_exact):
        a_act = s5(f_exact / 14.0) * (1.0 - s5((f_exact - 104.0) / 16.0))
        eye = EYE_HIP.lerp(EYE_ACTION, 0.75 * a_act)
        cam.location = eye
        cam.rotation_euler = (Vector((0.0, 1.0, 0.0))).to_track_quat("-Z", "Y").to_euler()
        cam_data.lens = 12.0 / math.tan(math.radians(75.0 * 0.5))

    def pose_scene_at_frame(f_exact):
        f_int = int(math.floor(f_exact))
        f_sub = f_exact - f_int
        scene.frame_set(f_int, subframe=f_sub)
        bpy.context.view_layer.update()

        wpn_m = arm.matrix_world @ arm.pose.bones["WPN_root"].matrix
        hl_m = arm.matrix_world @ arm.pose.bones["hand_l"].matrix
        if f_exact < float(DETACH_FRAME) or f_exact >= float(ATTACH_FRAME):
            core_pivot.matrix_world = wpn_m @ M_CORE_IN_WPN
        else:
            core_pivot.matrix_world = hl_m @ M_CORE_IN_HAND

        is_spent = (f_exact < float(SWAP_HIDDEN_FRAME))
        orb_mat = mat_orb_spent if is_spent else mat_orb_fresh
        for o in core_parts["orb"][1]:
            o.data.materials[0] = orb_mat
        if is_spent:
            core_pt_data.color = (1.0, 0.42, 0.12)
            core_pt_data.energy = 1.0
        else:
            ignite_boost = 1.0 + 1.8 * s5((f_exact - float(IGNITE_FRAME)) / 9.0) if f_exact >= float(IGNITE_FRAME) else 1.0
            core_pt_data.color = (0.20, 0.82, 1.0)
            core_pt_data.energy = 1.8 * ignite_boost

        t_s = f_exact / float(FPS)
        if f_exact < float(DETACH_FRAME):
            ph = t_s * 0.35
        elif f_exact < float(SWAP_HIDDEN_FRAME):
            ph = (DETACH_FRAME / float(FPS)) * 0.35 + (t_s - DETACH_FRAME / float(FPS)) * 0.08
        elif f_exact < float(IGNITE_FRAME):
            ph = 0.25 + (t_s - SWAP_HIDDEN_FRAME / float(FPS)) * 0.45
        else:
            ph = 0.25 + (IGNITE_FRAME - SWAP_HIDDEN_FRAME) / float(FPS) * 0.45 + (t_s - IGNITE_FRAME / float(FPS)) * 1.65

        core_parts["ring1"][0].rotation_euler = Euler((math.radians(-28 + 180 * ph), math.radians(-58), math.radians(14 + 360 * ph)), "XYZ")
        core_parts["ring2"][0].rotation_euler = Euler((math.radians(16), math.radians(74 - 180 * ph), math.radians(22 - 180 * ph)), "XYZ")
        core_parts["ring3"][0].rotation_euler = Euler((math.radians(8), math.radians(4 + 180 * ph), math.radians(180 * ph)), "XYZ")
        bpy.context.view_layer.update()

    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    try:
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for dev in prefs.devices:
            dev.use = dev.type in ("OPTIX", "CUDA")
        scene.cycles.device = "GPU"
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    # A. Render 12 QA Contact Sheet Frames (640x360, 24 samples)
    scene.render.resolution_x = 640
    scene.render.resolution_y = 360
    scene.cycles.samples = 24
    for fnum, _ in QA_12_FRAMES:
        set_fp_camera(float(fnum))
        pose_scene_at_frame(float(fnum))
        scene.render.filepath = str(QA_FRAMES_DIR / f"qa_f{fnum:03d}.png")
        bpy.ops.render.render(write_still=True)
    print(f"RENDERED_QA12: {QA_FRAMES_DIR}", flush=True)

    # B. Render 4 Close-Up Macro Grasp, Palm-Center Seating & Forceful Slap QA Frames (640x360, 24 samples)
    macro_views = [
        (24.0, "macro_f024_grasp.png",  Vector((-0.20, -0.15, +0.13)), 40.0, 0.0),
        (68.0, "macro_f068_palm.png",   Vector((+0.08, -0.21, +0.10)), 42.0, 0.0),
        (79.0, "macro_f079_windup.png", Vector((+0.02, -0.28, +0.10)), 34.0, 0.35),
        (85.0, "macro_f085_slap.png",   Vector((-0.20, -0.15, +0.13)), 40.0, 0.0),
    ]
    for fnum, fn, offset_cam, lens_mm, bay_blend in macro_views:
        pose_scene_at_frame(fnum)
        tgt_core = core_pivot.matrix_world.translation.copy()
        if bay_blend > 0.0:
            wpn_m = arm.matrix_world @ arm.pose.bones["WPN_root"].matrix
            tgt_bay = (wpn_m @ M_CORE_IN_WPN).translation
            tgt = tgt_core.lerp(tgt_bay, bay_blend)
        else:
            tgt = tgt_core
        cam.location = tgt + offset_cam
        cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam_data.lens = lens_mm
        scene.render.filepath = str(MACRO_FRAMES_DIR / fn)
        bpy.ops.render.render(write_still=True)
    print(f"RENDERED_MACRO4: {MACRO_FRAMES_DIR}", flush=True)

    # C. Render 49 Frames @ 24 fps for Looping 1P Preview GIF (2.000s * 24fps + 1 = 49 frames!)
    if "--skip-gif" not in sys.argv:
        scene.render.resolution_x = 480
        scene.render.resolution_y = 270
        scene.cycles.samples = 14
        n_gif = 49
        for i in range(n_gif):
            f_exact = float(FRAME_END) * (i / float(n_gif - 1))
            set_fp_camera(f_exact)
            pose_scene_at_frame(f_exact)
            scene.render.filepath = str(GIF_FRAMES_DIR / f"gif_{i:03d}.png")
            bpy.ops.render.render(write_still=True)
        print(f"RENDERED_GIF49: {GIF_FRAMES_DIR}", flush=True)
    else:
        print("SKIPPED_GIF (--skip-gif)", flush=True)
    print("STEP8A_BLENDER_COMPLETE", flush=True)


if __name__ == "__main__":
    if "--compose" in sys.argv:
        compose_outputs()
    else:
        run_blender_authoring()
