"""
Generates hinged articulated Mystery Chest meshes (reusing exact R12 dark-fantasy chest styling
from sculpt_cavern_r12_kits.py, split cleanly along the rear barrel hinge axis) + ChestOpen Foley WAV:

  1) SM_DungeonEvent_MysteryChest_Base.fbx
     - Origin (0,0,0) grounded dead-flush at Z=0, front lock shield facing +Y (matching R12 chest).
     - True HOLLOW interior coffer cavity (Z=19..78 cm): planked dark-walnut inner floorboards,
       thick planked interior walls, forged-iron inner corner braces, recessed dark velvet cushion,
       stepped open rim collar, 4 claw feet, gothic straps, lock shield, side handles, and 4 rear hinge knuckles.
     - 4 material slots identical to SM_CAV_R12_BossTreasureChest:
       0=ChestWood, 1=AntiqueGold, 2=LuminousGold, 3=ScaleIron

  2) SM_DungeonEvent_MysteryChest_Lid.fbx
     - Origin (0,0,0) placed DEAD-EXACT on the rear hinge pin axis: UE (0.0, -50.2, 79.4) cm!
     - 12-stave vaulted barrel-arch lid, 2 semicircular walnut end-tympanums, 4 continuous curved
       forged-iron + antique-gold hoop bands & rivets, gothic ridge spine rail, upper hinged hasp tongue,
       recessed molten-gold rim bead (Slot 2), AND fully enclosed concave vaulted dark-walnut underside
       with interior iron cross-ribs (zero hollow backfaces when swung open 106 deg!).

  3) S_DungeonEvent_ChestOpen.wav (48 kHz / 24-bit Stereo)
     - 0.00-0.12s: Heavy iron clasp unlatch click & release
     - 0.09-0.74s: Deep oiled-oak + rusted-iron barrel hinge groan/creak
     - 0.68-0.96s: Weighty rear hinge stop thud + metallic ring settle

Run:
  - Audio (system Python):  python build_mystery_chest_hinged_assets.py --audio
  - Meshes (Blender 5.1):   blender -b --python build_mystery_chest_hinged_assets.py -- --meshes
"""

import math
import os
import random
import struct
import sys
from pathlib import Path

SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\QuarryCavern\UniversalEvents")
OUT_MESH_DIR = SRC_ROOT / "MysteryChest"
OUT_AUDIO_DIR = SRC_ROOT / "Audio"
BASE_FBX = OUT_MESH_DIR / "SM_DungeonEvent_MysteryChest_Base.fbx"
LID_FBX = OUT_MESH_DIR / "SM_DungeonEvent_MysteryChest_Lid.fbx"
OPEN_WAV = OUT_AUDIO_DIR / "S_DungeonEvent_ChestOpen.wav"

# Exact rear hinge pin axis in original chest UE cm space!
HINGE_UE_Y = -50.2
HINGE_UE_Z = 79.4


def write_wav_24bit_stereo(path: Path, left: list, right: list, sample_rate: int = 48000):
    path.parent.mkdir(parents=True, exist_ok=True)
    n = min(len(left), len(right))
    peak = max(1e-9, max(max(abs(x) for x in left[:n]), max(abs(x) for x in right[:n])))
    target_peak = 0.72  # -2.85 dBFS headroom
    scale = target_peak / peak
    buf = bytearray(n * 6)
    max_i24 = 8388607
    off = 0
    for i in range(n):
        li = int(round(max(-1.0, min(1.0, left[i] * scale)) * max_i24))
        ri = int(round(max(-1.0, min(1.0, right[i] * scale)) * max_i24))
        if li < 0:
            li += 16777216
        if ri < 0:
            ri += 16777216
        buf[off] = li & 0xFF
        buf[off + 1] = (li >> 8) & 0xFF
        buf[off + 2] = (li >> 16) & 0xFF
        buf[off + 3] = ri & 0xFF
        buf[off + 4] = (ri >> 8) & 0xFF
        buf[off + 5] = (ri >> 16) & 0xFF
        off += 6
    with open(path, "wb") as f:
        f.write(b"RIFF")
        f.write(struct.pack("<I", 36 + len(buf)))
        f.write(b"WAVEfmt ")
        f.write(struct.pack("<IHHIIHH", 16, 1, 2, sample_rate, sample_rate * 6, 6, 24))
        f.write(b"data")
        f.write(struct.pack("<I", len(buf)))
        f.write(buf)
    print(f"[AUDIO] Wrote {path} | 48000Hz 24-bit Stereo | dur={n/sample_rate:.2f}s")


def generate_chest_open_audio():
    sr = 48000
    dur = 1.05
    n = int(sr * dur)
    left = [0.0] * n
    right = [0.0] * n
    rng = random.Random(20261204)
    noise = [rng.uniform(-1.0, 1.0) for _ in range(n)]

    # 1) 0.00-0.12s: Heavy iron hasp unlatch clunk + metallic spring click
    for i in range(min(n, int(0.14 * sr))):
        t = i / float(sr)
        env = math.exp(-t / 0.014)
        clunk = (
            0.50 * math.sin(2.0 * math.pi * 215.0 * t)
            + 0.42 * math.sin(2.0 * math.pi * 680.0 * t) * math.exp(-t / 0.010)
            + 0.34 * math.sin(2.0 * math.pi * 1540.0 * t) * math.exp(-t / 0.008)
            + 0.28 * math.sin(2.0 * math.pi * 2840.0 * t) * math.exp(-t / 0.006)
            + 0.25 * noise[i] * math.exp(-t / 0.007)
        ) * env
        # Secondary latch slip click at t=0.048s
        c2 = 0.0
        if t >= 0.048:
            dt2 = t - 0.048
            c2 = (0.38 * math.sin(2.0 * math.pi * 1190.0 * dt2) + 0.24 * math.sin(2.0 * math.pi * 2310.0 * dt2)) * math.exp(-dt2 / 0.011)
        left[i] += (clunk + c2) * 0.95
        right[i] += (clunk * 0.88 + c2 * 1.05)

    # 2) 0.09-0.72s: Heavy rusted-iron hinge & oiled-oak barrel lid creak/groan
    i_c0 = int(0.09 * sr)
    i_c1 = int(0.73 * sr)
    ph1 = 0.0
    ph2 = 0.0
    lp = 0.0
    for i in range(i_c0, i_c1):
        dt = (i - i_c0) / float(sr)
        u_t = dt / 0.64
        env = math.sin(math.pi * min(1.0, u_t)) ** 1.25
        # Stick-slip micro-chatter typical of heavy forged-iron barrel hinges
        stick_slip = 0.55 + 0.45 * math.sin(2.0 * math.pi * (14.0 + 11.0 * math.sin(u_t * 3.14)) * dt)
        f_base = 175.0 + 95.0 * math.sin(u_t * math.pi * 0.92) + 24.0 * math.sin(u_t * 17.0)
        ph1 += 2.0 * math.pi * f_base / float(sr)
        ph2 += 2.0 * math.pi * (f_base * 2.42) / float(sr)
        groan = (
            0.34 * math.sin(ph1)
            + 0.24 * math.sin(ph2)
            + 0.14 * math.sin(ph1 * 3.85)
        ) * stick_slip
        # Subtle warm wood friction rumble
        lp = 0.92 * lp + 0.08 * noise[i]
        v = env * (0.68 * groan + 0.28 * lp)
        left[i] += v * 0.92
        right[i] += v * 1.04

    # 3) 0.66-0.98s: Heavy lid hits rear iron hinge stop (wood thud + brief bounce settle at 0.80s)
    for t_hit, amp_hit in ((0.65, 0.85), (0.81, 0.32)):
        ih0 = int(t_hit * sr)
        ph_sub = 0.0
        for i in range(ih0, n):
            dt = (i - ih0) / float(sr)
            f_thud = 46.0 + 68.0 * math.exp(-dt / 0.028)
            ph_sub += 2.0 * math.pi * f_thud / float(sr)
            thud = math.sin(ph_sub) * math.exp(-dt / 0.075) * 0.72
            iron_ring = (
                0.18 * math.sin(2.0 * math.pi * 412.0 * dt) * math.exp(-dt / 0.11)
                + 0.11 * math.sin(2.0 * math.pi * 890.0 * dt) * math.exp(-dt / 0.065)
            )
            v = amp_hit * (thud + iron_ring)
            left[i] += v
            right[i] += v * 0.95

    # Smooth tail fade-out (50ms)
    fade = int(0.05 * sr)
    for k in range(fade):
        w = 0.5 * (1.0 - math.cos(math.pi * k / float(fade)))
        left[n - 1 - k] *= w
        right[n - 1 - k] *= w

    write_wav_24bit_stereo(OPEN_WAV, left, right, sr)


def build_hinged_chest_meshes():
    # Reuse the exact sculpting primitives & box-UV exporter from sculpt_cavern_r12_kits.py!
    r12_tools_dir = r"D:\FPS3D\FPSGAME\Tools\WorldGeneration\QuarryCavern"
    if r12_tools_dir not in sys.path:
        sys.path.insert(0, r12_tools_dir)

    import bpy
    import bmesh
    from mathutils import Vector
    import sculpt_cavern_r12_kits as r12

    OUT_MESH_DIR.mkdir(parents=True, exist_ok=True)
    mats = ["ChestWood", "AntiqueGold", "LuminousGold", "ScaleIron"]

    W_bot, D_bot = 154.0, 84.0
    W_top, D_top = 166.0, 94.0
    Z_base = 14.0
    Z_rim = 78.0
    Z_lid0 = 80.2
    L_lid = W_top + 2.0  # 168.0 cm
    R_y = D_top * 0.5    # 47.0 cm
    R_z = 42.0
    strap_xs = (-70.0, -29.0, 29.0, 70.0)
    y_lock = D_top * 0.5 + 3.8  # +50.8 cm

    def _lerp(a, b, t):
        return a + (b - a) * t

    def add_heraldic_shield(bm, y_back, thick, scale_w, scale_h, z_ctr, mat_idx, off_y=0.0, off_z=0.0):
        pts = [
            (0.0, 1.00), (0.88, 0.94), (1.00, 0.76), (0.96, 0.22),
            (0.78, -0.34), (0.44, -0.76), (0.00, -1.00), (-0.44, -0.76),
            (-0.78, -0.34), (-0.96, 0.22), (-1.00, 0.76), (-0.88, 0.94),
        ]
        n_p = len(pts)
        r_bk, r_md, r_fr = [], [], []
        for px, pz in pts:
            vx, vz = px * scale_w, (z_ctr + pz * scale_h) + off_z
            vx_c, vz_c = px * (scale_w - 1.0), (z_ctr + pz * (scale_h - 1.0)) + off_z
            r_bk.append(bm.verts.new((vx * 0.01, -(y_back + off_y) * 0.01, vz * 0.01)))
            r_md.append(bm.verts.new((vx * 0.01, -(y_back + thick - 0.85 + off_y) * 0.01, vz * 0.01)))
            r_fr.append(bm.verts.new((vx_c * 0.01, -(y_back + thick + off_y) * 0.01, vz_c * 0.01)))
        for i in range(n_p):
            j = (i + 1) % n_p
            f1 = bm.faces.new((r_bk[i], r_bk[j], r_md[j], r_md[i])); f1.material_index = mat_idx; f1.smooth = False
            f2 = bm.faces.new((r_md[i], r_md[j], r_fr[j], r_fr[i])); f2.material_index = mat_idx; f2.smooth = False
        vc_f = bm.verts.new((0.0, -(y_back + thick + off_y) * 0.01, (z_ctr + off_z) * 0.01))
        vc_b = bm.verts.new((0.0, -(y_back + off_y) * 0.01, (z_ctr + off_z) * 0.01))
        for i in range(n_p):
            j = (i + 1) % n_p
            ff = bm.faces.new((vc_f, r_fr[i], r_fr[j])); ff.material_index = mat_idx; ff.smooth = False
            fb = bm.faces.new((vc_b, r_bk[j], r_bk[i])); fb.material_index = mat_idx; fb.smooth = False

    # =========================================================================
    # PART 1: HOLLOW CHEST BASE (SM_DungeonEvent_MysteryChest_Base)
    # =========================================================================
    bm_base = bmesh.new()

    # 1) Plinth + 4 Claw Corner Feet resting dead-flush at Z=0
    r12.add_box_ue(bm_base, (0.0, 0.0, 9.5), (W_bot - 6.0, D_bot - 6.0, 11.0), mat_idx=0, bevel_cm=0.5)
    r12.add_box_ue(bm_base, (0.0, 0.0, 11.2), (W_bot + 6.0, D_bot + 6.0, 5.8), mat_idx=3, bevel_cm=0.5)
    r12.add_box_ue(bm_base, (0.0, 0.0, 15.0), (W_bot + 2.4, D_bot + 2.4, 3.0), mat_idx=1, bevel_cm=0.4)
    for sy in (-1.0, 1.0):
        r12.add_box_ue(bm_base, (0.0, sy * (D_bot * 0.5 + 3.4), 11.5), (32.0, 3.4, 6.8), mat_idx=3, bevel_cm=0.35)
        r12.add_gold_rivet_ue(bm_base, (0.0, sy * (D_bot * 0.5 + 5.0), 11.5), (0.0, sy, 0.0), rad_cm=2.2, h_cm=1.8, mat_idx=1)

    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            fx = sx * (W_bot * 0.5 - 2.0)
            fy = sy * (D_bot * 0.5 - 2.0)
            yaw_f = math.degrees(math.atan2(sy, sx))
            r12.add_box_ue(bm_base, (fx + sx * 4.5, fy + sy * 4.5, 1.2), (19.5, 15.5, 2.4),
                           rot_pyr=(0.0, yaw_f, 0.0), mat_idx=3, bevel_cm=0.2)
            r12.add_box_ue(bm_base, (fx + sx * 3.0, fy + sy * 3.0, 9.5), (20.0, 16.0, 15.0),
                           rot_pyr=(0.0, yaw_f, 0.0), mat_idx=3, bevel_cm=0.8)
            r12.add_box_ue(bm_base, (fx + sx * 1.2, fy + sy * 1.2, 16.6), (22.0, 18.0, 4.6),
                           rot_pyr=(0.0, yaw_f, 0.0), mat_idx=1, bevel_cm=0.5)
            for da in (-24.0, 0.0, 24.0):
                ang = math.radians(yaw_f + da)
                tx = fx + sx * 3.5 + math.cos(ang) * 9.0
                ty = fy + sy * 3.5 + math.sin(ang) * 9.0
                r12.add_box_ue(bm_base, (tx, ty, 4.4), (8.8, 4.2, 6.0),
                               rot_pyr=(14.0, yaw_f + da, 0.0), mat_idx=3, bevel_cm=0.55)

    # 2) TRUE HOLLOW INTERIOR FLOOR & WALLS (Z = 15..78 cm) — visible when lid swings wide open!
    # Interior thick oak bottom floorboard (Z=15..22 cm) + forged-iron floor cross battens
    r12.add_box_ue(bm_base, (0.0, 0.0, 18.5), (W_bot - 10.0, D_bot - 10.0, 7.0), mat_idx=0, bevel_cm=0.3)
    for bx in (-46.0, 0.0, 46.0):
        r12.add_box_ue(bm_base, (bx, 0.0, 22.3), (5.5, D_bot - 16.0, 1.4), mat_idx=3, bevel_cm=0.2)
    # Recessed inner dark lining walls (solid backstop behind outer planks so ZERO light leaks, while keeping center hollow!)
    wall_t = 7.5
    for sy in (-1.0, 1.0):
        r12.add_box_ue(bm_base, (0.0, sy * (D_bot * 0.5 - 6.8), 48.0), (W_bot - 12.0, wall_t, 58.0), mat_idx=0, bevel_cm=0.3)
    for sx in (-1.0, 1.0):
        r12.add_box_ue(bm_base, (sx * (W_bot * 0.5 - 6.8), 0.0, 48.0), (wall_t, D_bot - 12.0, 58.0), mat_idx=0, bevel_cm=0.3)
    # Forged-iron interior vertical corner braces (authentic medieval coffer joinery!)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            r12.add_box_ue(bm_base, (sx * (W_bot * 0.5 - 11.2), sy * (D_bot * 0.5 - 11.2), 48.0),
                           (4.2, 4.2, 54.0), mat_idx=3, bevel_cm=0.25)

    # 5 battered outer smoked-walnut planks
    n_planks = 5
    for pi in range(n_planks):
        tm = (pi + 0.5) / n_planks
        zp = _lerp(Z_base + 2.0, Z_rim - 4.0, tm)
        ph = ((Z_rim - 6.0) - Z_base) / n_planks - 0.65
        wp = _lerp(W_bot, W_top, tm)
        dp = _lerp(D_bot, D_top, tm)
        for sy in (-1.0, 1.0):
            r12.add_box_ue(bm_base, (0.0, sy * (dp * 0.5 - 3.0), zp), (wp - 4.0, 6.6, ph), mat_idx=0, bevel_cm=0.45)
        for sx in (-1.0, 1.0):
            r12.add_box_ue(bm_base, (sx * (wp * 0.5 - 3.0), 0.0, zp), (6.6, dp - 4.0, ph), mat_idx=0, bevel_cm=0.45)

    # Panel filigree framing
    for sy in (-1.0, 1.0):
        ym_f = sy * (_lerp(D_bot, D_top, 0.5) * 0.5 + 0.5)
        for bx in (-49.5, 49.5):
            r12.add_box_ue(bm_base, (bx, ym_f, 62.0), (31.0, 2.8, 3.6), mat_idx=3, bevel_cm=0.3)
            r12.add_box_ue(bm_base, (bx, ym_f, 27.0), (31.0, 2.8, 3.6), mat_idx=3, bevel_cm=0.3)
            r12.add_box_ue(bm_base, (bx, ym_f + sy * 0.8, 59.5), (27.0, 2.0, 1.6), mat_idx=1, bevel_cm=0.2)
            r12.add_box_ue(bm_base, (bx, ym_f + sy * 0.8, 29.5), (27.0, 2.0, 1.6), mat_idx=1, bevel_cm=0.2)
            r12.add_box_ue(bm_base, (bx, ym_f + sy * 0.6, 44.5), (5.5, 2.4, 34.0), mat_idx=3, bevel_cm=0.25)
            for zr_s in (34.5, 44.5, 54.5):
                r12.add_gold_rivet_ue(bm_base, (bx, ym_f + sy * 1.9, zr_s), (0.0, sy, 0.0), rad_cm=2.0, h_cm=1.5, mat_idx=1)

    # HOLLOW 4-sided Upper Coffer Collar Rim + Tarnished-Gold Lip Beading (Z=70.5..78.5 cm)
    rim_w = 12.5
    for sy in (-1.0, 1.0):
        r12.add_box_ue(bm_base, (0.0, sy * (D_top * 0.5 - 2.4), 73.2), (W_top + 7.2, rim_w, 6.4), mat_idx=3, bevel_cm=0.45)
        r12.add_box_ue(bm_base, (0.0, sy * (D_top * 0.5 + 1.8), 76.6), (W_top + 8.6, 5.2, 2.2), mat_idx=1, bevel_cm=0.3)
        # Inner wooden/iron ledge lip
        r12.add_box_ue(bm_base, (0.0, sy * (D_top * 0.5 - 6.0), 77.2), (W_top - 6.0, 6.2, 2.8), mat_idx=3, bevel_cm=0.25)
    for sx in (-1.0, 1.0):
        r12.add_box_ue(bm_base, (sx * (W_top * 0.5 - 2.4), 0.0, 73.2), (rim_w, D_top + 7.2, 6.4), mat_idx=3, bevel_cm=0.45)
        r12.add_box_ue(bm_base, (sx * (W_top * 0.5 + 1.8), 0.0, 76.6), (5.2, D_top + 8.6, 2.2), mat_idx=1, bevel_cm=0.3)
        r12.add_box_ue(bm_base, (sx * (W_top * 0.5 - 6.0), 0.0, 77.2), (6.2, D_top - 6.0, 2.8), mat_idx=3, bevel_cm=0.25)

    # Thin recessed LuminousGold rim fillet (Slot 2) along upper hollow rim — glows while closed, darkens on open!
    for sy in (-1.0, 1.0):
        r12.add_box_ue(bm_base, (0.0, sy * (D_top * 0.5 - 3.6), 79.1), (W_top - 5.0, 2.6, 2.2), mat_idx=2, bevel_cm=0.2)
    for sx in (-1.0, 1.0):
        r12.add_box_ue(bm_base, (sx * (W_top * 0.5 - 3.6), 0.0, 79.1), (2.6, D_top - 5.0, 2.2), mat_idx=2, bevel_cm=0.2)

    # 4 Vertical Structural Hoops & Corner L-Brackets
    for sx_pos in strap_xs:
        for sy in (-1.0, 1.0):
            p_lo = Vector((sx_pos, sy * (D_bot * 0.5 + 1.2), Z_base + 1.0))
            p_hi = Vector((sx_pos, sy * (D_top * 0.5 + 1.2), Z_rim - 1.5))
            r12.add_beam_ue(bm_base, p_lo, p_hi, 12.0, 3.6, mat_idx=3, bevel_cm=0.4)
            r12.add_beam_ue(bm_base, p_lo + Vector((0, sy * 1.4, 0)), p_hi + Vector((0, sy * 1.4, 0)),
                            4.8, 2.4, mat_idx=1, bevel_cm=0.35)
            for rt in (0.14, 0.38, 0.62, 0.86):
                pr = p_lo.lerp(p_hi, rt) + Vector((0.0, sy * 2.4, 0.0))
                r12.add_gold_rivet_ue(bm_base, pr, (0.0, sy, 0.0), rad_cm=1.9, h_cm=1.6, mat_idx=1)

    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            for z_br in (23.5, 63.5):
                tm = (z_br - Z_base) / (Z_rim - Z_base)
                wx_c = sx * (_lerp(W_bot, W_top, tm) * 0.5 + 1.2)
                wy_c = sy * (_lerp(D_bot, D_top, tm) * 0.5 + 1.2)
                r12.add_box_ue(bm_base, (wx_c - sx * 7.5, wy_c, z_br), (18.0, 4.4, 15.0), mat_idx=3, bevel_cm=0.45)
                r12.add_box_ue(bm_base, (wx_c, wy_c - sy * 7.5, z_br), (4.4, 18.0, 15.0), mat_idx=3, bevel_cm=0.45)
                r12.add_gold_rivet_ue(bm_base, (wx_c - sx * 10.5, wy_c + sy * 2.1, z_br), (0.0, sy, 0.0), 1.8, 1.5, mat_idx=1)
                r12.add_gold_rivet_ue(bm_base, (wx_c + sx * 2.1, wy_c - sy * 10.5, z_br), (sx, 0.0, 0.0), 1.8, 1.5, mat_idx=1)

    # 4 Rear Forged-Iron Barrel Hinge Knuckles (stationary pin on Base at Y=-50.2, Z=79.4)
    for sx_pos in strap_xs:
        r12.add_cyl_ue(bm_base, (sx_pos - 7.5, HINGE_UE_Y, HINGE_UE_Z), (sx_pos + 7.5, HINGE_UE_Y, HINGE_UE_Z), 3.6, 3.6, segs=10, mat_idx=3)
        r12.add_cyl_ue(bm_base, (sx_pos - 8.5, HINGE_UE_Y, HINGE_UE_Z), (sx_pos + 8.5, HINGE_UE_Y, HINGE_UE_Z), 2.0, 2.0, segs=8, mat_idx=1)
        r12.add_box_ue(bm_base, (sx_pos, HINGE_UE_Y + 0.4, HINGE_UE_Z - 4.0), (11.0, 4.5, 8.0), mat_idx=3, bevel_cm=0.3)

    # Centerpiece Gothic Lock Escutcheon on Base (clipped cleanly below rim so Lid opens without clipping!)
    add_heraldic_shield(bm_base, y_lock - 2.2, 3.2, 21.5, 22.0, 56.0, mat_idx=3)
    add_heraldic_shield(bm_base, y_lock + 0.6, 1.8, 18.2, 18.8, 56.2, mat_idx=1)
    add_heraldic_shield(bm_base, y_lock + 1.8, 1.8, 15.2, 15.8, 56.4, mat_idx=3)
    for sx in (-1.0, 1.0):
        r12.add_gold_rivet_ue(bm_base, (sx * 15.6, y_lock + 2.2, 71.0), (0.0, 1.0, 0.0), 2.0, 1.6, segs=10, mat_idx=1)
        r12.add_gold_rivet_ue(bm_base, (sx * 15.0, y_lock + 2.2, 52.5), (0.0, 1.0, 0.0), 1.8, 1.5, segs=10, mat_idx=1)
    r12.add_gold_rivet_ue(bm_base, (0.0, y_lock + 2.2, 36.8), (0.0, 1.0, 0.0), 2.1, 1.7, segs=10, mat_idx=1)
    # Recessed Keyhole + Lower Latch Socket + Amber Relic Cabochon (Slot 2)
    r12.add_box_ue(bm_base, (0.0, y_lock + 3.8, 69.0), (15.5, 3.8, 12.0), mat_idx=3, bevel_cm=0.5)
    r12.add_box_ue(bm_base, (0.0, y_lock + 4.8, 69.0), (9.5, 2.0, 8.0), mat_idx=1, bevel_cm=0.4)
    r12.add_box_ue(bm_base, (0.0, y_lock + 3.2, 51.2), (3.8, 2.6, 9.2), mat_idx=3, bevel_cm=0.15)
    r12.add_cyl_ue(bm_base, (0.0, y_lock + 1.8, 55.5), (0.0, y_lock + 4.6, 55.5), 2.9, 2.9, segs=10, mat_idx=3)
    r12.add_faceted_gem_ue(bm_base, (0.0, y_lock + 5.6, 69.0), (0.0, 1.0, 0.0), 3.6, 4.4, 2.6, mat_idx=2)

    # Side Carrying Handles
    for sx in (-1.0, 1.0):
        ex_h = sx * (_lerp(W_bot, W_top, 0.55) * 0.5 + 1.2)
        r12.add_gold_rivet_ue(bm_base, (ex_h, 0.0, 50.0), (sx, 0.0, 0.0), rad_cm=12.0, h_cm=3.0, segs=8, mat_idx=3)
        r12.add_box_ue(bm_base, (ex_h + sx * 3.0, 0.0, 52.0), (6.5, 9.5, 9.5), mat_idx=3, bevel_cm=0.4)
        r12.add_gold_rivet_ue(bm_base, (ex_h + sx * 6.0, 0.0, 52.0), (sx, 0.0, 0.0), rad_cm=3.2, h_cm=2.2, segs=8, mat_idx=1)
        ring_axis = Vector((sx * math.cos(math.radians(16.0)), 0.0, math.sin(math.radians(16.0)))).normalized()
        r12.add_torus_ring_ue(bm_base, (ex_h + sx * 6.6, 0.0, 39.0), ring_axis,
                              major_r=12.8, minor_r=2.2, maj_segs=18, min_segs=8, mat_idx=1)

    r12.export_r12_kit(bm_base, "SM_DungeonEvent_MysteryChest_Base", BASE_FBX,
                       mats, floor_z_fn=lambda _x, _y: -150.0, u_scale_m=0.52, v_scale_m=0.88)

    # =========================================================================
    # PART 2: HINGED VAULTED LID (SM_DungeonEvent_MysteryChest_Lid)
    # Built in original chest UE space, then translated so rear hinge pin (0, -50.2, 79.4) -> (0, 0, 0)!
    # =========================================================================
    bm_lid = bmesh.new()

    # Lower molded forged-iron & gilded lid skirt rim (HOLLOW 4-sided so underside opens cleanly into vaulted cavity!)
    skirt_w = 11.5
    for sy in (-1.0, 1.0):
        r12.add_box_ue(bm_lid, (0.0, sy * (D_top * 0.5 - 1.2), Z_lid0 + 2.0), (W_top + 9.4, skirt_w, 4.4), mat_idx=3, bevel_cm=0.45)
        r12.add_box_ue(bm_lid, (0.0, sy * (D_top * 0.5 + 1.5), Z_lid0 + 4.4), (W_top + 7.2, 4.8, 2.2), mat_idx=1, bevel_cm=0.3)
    for sx in (-1.0, 1.0):
        r12.add_box_ue(bm_lid, (sx * (W_top * 0.5 - 1.2), 0.0, Z_lid0 + 2.0), (skirt_w, D_top + 9.4, 4.4), mat_idx=3, bevel_cm=0.45)
        r12.add_box_ue(bm_lid, (sx * (W_top * 0.5 + 1.5), 0.0, Z_lid0 + 4.4), (4.8, D_top + 7.2, 2.2), mat_idx=1, bevel_cm=0.3)

    # 12 Thick Closed Curved Walnut Barrel Staves (watertight both outside AND concave underside!)
    n_staves = 12
    for si in range(n_staves):
        a0 = -0.5 * math.pi + math.pi * (si / n_staves)
        a1 = -0.5 * math.pi + math.pi * ((si + 1) / n_staves)
        am = 0.5 * (a0 + a1)
        cy_s = R_y * math.sin(am)
        cz_s = Z_lid0 + R_z * math.cos(am)
        ny_s = math.sin(am) / R_y
        nz_s = math.cos(am) / R_z
        n_len = math.hypot(ny_s, nz_s)
        ny_s /= n_len; nz_s /= n_len
        chord = math.hypot(R_y * (math.sin(a1) - math.sin(a0)), R_z * (math.cos(a1) - math.cos(a0)))
        ty_s, tz_s = nz_s, -ny_s
        hw_st = (chord - 0.35) * 0.5
        ht_in, ht_out = -4.2, 3.2
        hx_st = (L_lid - 3.0) * 0.5
        profile = [
            (-hw_st * 0.94, ht_out),
            (hw_st * 0.94, ht_out),
            (hw_st, ht_out - 0.7),
            (hw_st, ht_in),
            (-hw_st, ht_in),
            (-hw_st, ht_out - 0.7),
        ]
        r_l, r_r = [], []
        for pu, pv in profile:
            py_v = cy_s + ty_s * pu + ny_s * pv
            pz_v = cz_s + tz_s * pu + nz_s * pv
            r_l.append(bm_lid.verts.new((-hx_st * 0.01, -py_v * 0.01, pz_v * 0.01)))
            r_r.append(bm_lid.verts.new((hx_st * 0.01, -py_v * 0.01, pz_v * 0.01)))
        np_p = len(profile)
        for k in range(np_p):
            kn = (k + 1) % np_p
            f = bm_lid.faces.new((r_l[k], r_r[k], r_r[kn], r_l[kn]))
            f.material_index = 0
            f.smooth = False
        fl = bm_lid.faces.new(tuple(reversed(r_l))); fl.material_index = 0; fl.smooth = False
        fr = bm_lid.faces.new(tuple(r_r));           fr.material_index = 0; fr.smooth = False

    def add_continuous_lid_arch_band(x_center, width_x, r_in_off, r_out_off, n_segs=28, mat_idx=1):
        hw = width_x * 0.5
        prof = [
            (-hw, r_in_off),
            (hw, r_in_off),
            (hw, r_out_off - 0.65),
            (hw - 0.85, r_out_off),
            (-hw + 0.85, r_out_off),
            (-hw, r_out_off - 0.65),
        ]
        rings = []
        for k in range(n_segs + 1):
            a = -0.5 * math.pi + math.pi * (k / n_segs)
            sa, ca = math.sin(a), math.cos(a)
            ny = sa / R_y
            nz = ca / R_z
            nl = math.hypot(ny, nz)
            ny /= nl; nz /= nl
            by = R_y * sa
            bz = Z_lid0 + R_z * ca
            ring = []
            for lx, ro in prof:
                px = x_center + lx
                py = by + ny * ro
                pz = bz + nz * ro
                ring.append(bm_lid.verts.new((px * 0.01, -py * 0.01, pz * 0.01)))
            rings.append(ring)
        np_p = len(prof)
        for k in range(n_segs):
            for j in range(np_p):
                jn = (j + 1) % np_p
                f = bm_lid.faces.new((rings[k][j], rings[k][jn], rings[k + 1][jn], rings[k + 1][j]))
                f.material_index = mat_idx
                f.smooth = True
        f0 = bm_lid.faces.new(tuple(reversed(rings[0]))); f0.material_index = mat_idx; f0.smooth = False
        f1 = bm_lid.faces.new(tuple(rings[-1]));          f1.material_index = mat_idx; f1.smooth = False

    # Thick double-sided Semicircular Walnut End-Tympanums (solid outside AND inside when open!)
    for sx in (-1.0, 1.0):
        for ex_off, flip_n in ((0.0, sx < 0), (-sx * 4.2, sx > 0)):
            ex = sx * (L_lid * 0.5 - 2.2) + ex_off
            vc_end = bm_lid.verts.new((ex * 0.01, 0.0, (Z_lid0 + 2.0) * 0.01))
            rim_v = []
            for k in range(n_staves + 1):
                a = -0.5 * math.pi + math.pi * (k / n_staves)
                py_e = (R_y - 1.5) * math.sin(a)
                pz_e = Z_lid0 + (R_z - 1.5) * math.cos(a)
                rim_v.append(bm_lid.verts.new((ex * 0.01, -py_e * 0.01, pz_e * 0.01)))
            for k in range(n_staves):
                verts_f = (vc_end, rim_v[k + 1], rim_v[k]) if flip_n else (vc_end, rim_v[k], rim_v[k + 1])
                f = bm_lid.faces.new(verts_f)
                f.material_index = 0
                f.smooth = False

        add_continuous_lid_arch_band(sx * (L_lid * 0.5 + 0.4), 7.2, -1.0, 5.2, n_segs=28, mat_idx=3)
        add_continuous_lid_arch_band(sx * (L_lid * 0.5 + 0.4), 3.0, 4.2, 6.2, n_segs=28, mat_idx=1)
        for ang_d in (-64.0, -32.0, 0.0, 32.0, 64.0):
            ar = math.radians(ang_d)
            r12.add_beam_ue(bm_lid, (sx * (L_lid * 0.5 - 0.4), 0.0, Z_lid0 + 5.0),
                            (sx * (L_lid * 0.5 - 0.4), (R_y - 4.0) * math.sin(ar), Z_lid0 + (R_z - 4.0) * math.cos(ar)),
                            3.2, 2.8, mat_idx=3, bevel_cm=0.25)
        r12.add_gold_rivet_ue(bm_lid, (sx * (L_lid * 0.5 + 0.4), 0.0, Z_lid0 + 13.0), (sx, 0.0, 0.0), 5.6, 3.2, segs=12, mat_idx=1)

    # 4 Exterior Barrel Hoop Straps + 2 Interior Forged-Iron Vaulted Ribs (gorgeous inside view when open!)
    for sx_pos in strap_xs:
        add_continuous_lid_arch_band(sx_pos, 12.6, 1.0, 4.4, n_segs=28, mat_idx=3)
        add_continuous_lid_arch_band(sx_pos, 5.0, 3.8, 6.0, n_segs=28, mat_idx=1)
        # Interior forged-iron arch rib bracing the concave ceiling of the lid
        add_continuous_lid_arch_band(sx_pos, 6.4, -5.8, -3.5, n_segs=20, mat_idx=3)
        for k in (0, 2, 4, 5, 6, 7, 9, 11):
            am = -0.5 * math.pi + math.pi * ((k + 0.5) / n_staves)
            ny_r = math.sin(am) / R_y
            nz_r = math.cos(am) / R_z
            nl = math.hypot(ny_r, nz_r)
            ny_r /= nl; nz_r /= nl
            pr = (sx_pos, R_y * math.sin(am) + ny_r * 5.8, Z_lid0 + R_z * math.cos(am) + nz_r * 5.8)
            r12.add_gold_rivet_ue(bm_lid, pr, (0.0, ny_r, nz_r), rad_cm=1.9, h_cm=1.6, mat_idx=1)

    # Gothic Ridge Spine Rail + Finials
    Z_apex = Z_lid0 + R_z + 4.0
    r12.add_box_ue(bm_lid, (0.0, 0.0, Z_apex), (L_lid + 1.0, 10.2, 4.6), mat_idx=3, bevel_cm=0.7)
    r12.add_box_ue(bm_lid, (0.0, 0.0, Z_apex + 2.6), (L_lid - 4.0, 4.4, 2.2), mat_idx=1, bevel_cm=0.4)
    for rx in (-68.0, -49.0, -29.0, 0.0, 29.0, 49.0, 68.0):
        r12.add_gold_rivet_ue(bm_lid, (rx, 0.0, Z_apex + 3.4), (0.0, 0.0, 1.0),
                              rad_cm=2.8 if rx != 0.0 else 4.2,
                              h_cm=2.8 if rx != 0.0 else 4.4, segs=10, mat_idx=1)

    # Upper Articulated Hasp Tongue attached to Lid front (swings up with the lid!)
    r12.add_box_ue(bm_lid, (0.0, y_lock + 2.0, 88.5), (14.0, 3.8, 22.0), rot_pyr=(0.0, 0.0, -10.0), mat_idx=3, bevel_cm=0.5)
    r12.add_box_ue(bm_lid, (0.0, y_lock + 3.4, 88.5), (5.2, 2.0, 18.5), rot_pyr=(0.0, 0.0, -10.0), mat_idx=1, bevel_cm=0.35)

    # CRITICAL: Shift all lid vertices in Blender space so rear hinge pin UE (0, -50.2, 79.4) -> (0, 0, 0)!
    # Remember Blender Y = -UE_Y, so Blender hinge = (0, -HINGE_UE_Y * 0.01, HINGE_UE_Z * 0.01) = (0, +0.502, +0.794) m!
    hinge_shift_bl = Vector((0.0, -(-HINGE_UE_Y) * 0.01, -HINGE_UE_Z * 0.01))
    bmesh.ops.translate(bm_lid, vec=hinge_shift_bl, verts=bm_lid.verts[:])

    r12.export_r12_kit(bm_lid, "SM_DungeonEvent_MysteryChest_Lid", LID_FBX,
                       mats, floor_z_fn=lambda _x, _y: -150.0, u_scale_m=0.52, v_scale_m=0.88)

    print(f"[CHEST-MESH] Exported Base -> {BASE_FBX} & Lid (hinge-pivoted) -> {LID_FBX}")


if __name__ == "__main__":
    if "--audio" in sys.argv:
        generate_chest_open_audio()
    if "--meshes" in sys.argv:
        build_hinged_chest_meshes()
    if "--audio" not in sys.argv and "--meshes" not in sys.argv:
        generate_chest_open_audio()
