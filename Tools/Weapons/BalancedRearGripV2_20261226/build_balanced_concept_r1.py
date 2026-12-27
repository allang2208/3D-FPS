r"""Balanced Rear Grip V2 (`balanced_reargrip` -> BPG-18M · Concept R1) — Pure Hard-Surface CAD Builder & Studio Cycles Renderer.

Design Goals:
  1. 100% Exact UGR-2 Universal Interface Cut-Face Match (Zero Adapter, Zero Protrusion):
     - Local origin (0, 0, 0) = 90 deg inner corner where flat receiver underside (Z=0) meets V6.3 rectangular trigger-guard rear leg (Y=0).
     - Top cut-face deck (Z = 0.00 mm): Exact UGR-2 Tapered-D cross-section:
         hw_front = 9.40 mm (18.80 mm), hw_rear = 10.40 mm (20.80 mm),
         Y_front = +0.15 mm, Y_rear = -33.60 mm, R_rear = 10.35 mm, R_front = 0.75 mm.
     - Dead-vertical front mating wall (Y = +0.15 mm) from Z = 0.00 down to Z = -34.80 mm -> 0.00 mm flush with all 11 platforms' V6.3 guards!
     - Strictly buried top-only light-blocker tenon (Z in [+0.05, +2.60] mm, inset 1.80 mm inside Tapered-D perimeter) -> ZERO external protrusion!
  2. Signature Solid Tactical Polymer Architecture (PA66-GF30 + Molded Elastomer Overmold + 6061-T6 Recessed Spec-Plate + Hinged Storage Trapdoor):
     - Athletic 18.0 deg tactical grip rake, full 101.8 mm height (fixing stubby 84.8 mm old mesh).
     - True 3D ergonomic hourglass contour: thumb-web relief (~23.8 mm) -> fuller rounded palm swell (~29.8 mm, <= 31.2 mm 1P/3P hand safe) -> flared pinky heel.
     - Recessed twin-flank angled chevron anti-slip panels + 13 crisp horizontal front serrations + 15 rear horizontal palm ribs.
     - Recessed 6061-T6 warm-tungsten CNC badge plate (`BPG-18M`) + stainless Torx fasteners + counterbored tactical bronze index pin.
     - Recessed hinged waterproof storage trapdoor + internal 17-4PH grip-bolt boss at angled heel base.
  3. Real Rifle Context Renders:
     - Mounted on real M4A1 V6.3 receiver (verifying 0.00 mm UGR-2 cut-face flush seating).
     - Mounted on real M16A2 V6.3 receiver BEFORE vs PROPOSED PLAN A FIX (demonstrating complete elimination of the +10.94 mm rear skirt overhang & +6.34 mm lateral step).

Storage Rules (WORKFLOW.md §4.1):
  - Script (D):        D:\FPS3D\FPSGAME\Tools\Weapons\BalancedRearGripV2_20261226\build_balanced_concept_r1.py
  - Temp Renders (D):  D:\FPS3D\FPSGAME\Work\BalancedRearGripV2_20261226\Concept_R1\Renders\
  - Master .blend (F): F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\BalancedRearGripV2_20261226\Concept_R1\BalancedRearGrip_ConceptR1.blend
"""
import array
import json
import math
import sys
import time
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix

sys.dont_write_bytecode = True

PHANTOM_TOOLS = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\PhantomRearGripV2_20261224")
if str(PHANTOM_TOOLS) not in sys.path:
    sys.path.insert(0, str(PHANTOM_TOOLS))

from phantom_grip_common_r2 import (
    S, u2b, ensure_col, finish_mesh, make_pbr_mat_r2,
)

# Exact UGR-2 Semicircular Tapered-D `倒 L` Constants (UE cm, 1:1 from step2_build_all18_rifles_blender.py)
L_HW_REAR  = 1.04   # 20.8 mm mid-rear width
L_HW_FRONT = 0.94   # 18.8 mm front seam width (exact match to V6.3 guard rear ear)
L_Y_REAR   = -3.36  # 33.6 mm total deck length ending in true 180 deg semicircle
L_R_REAR   = 1.035


def sample_tapered_d_2d(n_pts=48, hw_rear=L_HW_REAR, hw_front=L_HW_FRONT, y_rear=L_Y_REAR, y_front=0.0, r_front=0.10, r_rear=L_R_REAR):
    r_f = min(r_front, hw_front * 0.42, (y_front - y_rear) * 0.25)
    r_r = min(r_rear,  hw_rear  * 0.995, (y_front - y_rear) * 0.48)
    dense = []
    corners = [
        ( +hw_front - r_f, y_front - r_f, r_f, 0.0,           0.5 * math.pi),
        ( -hw_front + r_f, y_front - r_f, r_f, 0.5 * math.pi, math.pi),
        ( -hw_rear  + r_r, y_rear  + r_r, r_r, math.pi,       1.5 * math.pi),
        ( +hw_rear  - r_r, y_rear  + r_r, r_r, 1.5 * math.pi, 2.0 * math.pi),
    ]
    for cx, cy, rr, a0, a1 in corners:
        for s in range(12):
            a = a0 + (a1 - a0) * (s / 11.0)
            dense.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    dense = np.array(dense, dtype=np.float64)
    closed = np.vstack([dense, dense[0:1]])
    cum = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(closed, axis=0), axis=1))])
    tgt = np.linspace(0.0, cum[-1], n_pts, endpoint=False)
    return np.column_stack([np.interp(tgt, cum, closed[:, 0]), np.interp(tgt, cum, closed[:, 1])])

WORK_DIR   = Path(r"D:\FPS3D\FPSGAME\Work\BalancedRearGripV2_20261226\Concept_R1")
RENDER_DIR = WORK_DIR / "Renders"
DECAL_DIR  = WORK_DIR / "Decals"
PROD_DIR   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\BalancedRearGripV2_20261226\Concept_R1")
OLD_BAL_BIN = Path(r"D:\FPS3D\FPSGAME\Work\RearGripUGR2_V63\Meshes\SM_UGR2_Balanced.bin")
M4_V63_FBX  = Path(r"D:\FPS3D\FPSGAME\Work\RearGripUGR2_V63\RiflesFBX\m4a1_factory_v63.fbx")
M16_V63_FBX = Path(r"D:\FPS3D\FPSGAME\Work\RearGripUGR2_V63\RiflesFBX\m16a2_factory_v63.fbx")

for d in (RENDER_DIR, DECAL_DIR, PROD_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Exact UGR-2 Constants in mm (10x cm constants from step2_build_all18_rifles_blender.py)
UGR2_HW_FRONT_MM = L_HW_FRONT * 10.0   # 9.40 mm  (18.80 mm total)
UGR2_HW_REAR_MM  = L_HW_REAR  * 10.0   # 10.40 mm (20.80 mm total)
UGR2_Y_REAR_MM   = L_Y_REAR   * 10.0   # -33.60 mm
UGR2_R_REAR_MM   = L_R_REAR   * 10.0   # 10.35 mm
UGR2_Y_FRONT_MM  = +0.15               # +0.15 mm flush with V6.3 trigger guard rear leg


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / max(1e-8, e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def smootherstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / max(1e-8, e1 - e0)))
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def eval_pchip_1d(ctrl_z, ctrl_v, z_val):
    """Monotone-preserving PCHIP cubic interpolation (zero overshoot, zero ripples)."""
    cz = np.asarray(ctrl_z, dtype=np.float64)[::-1]
    cv = np.asarray(ctrl_v, dtype=np.float64)[::-1]
    n = len(cz)
    m = np.zeros(n, dtype=np.float64)
    for i in range(n):
        if i == 0:
            m[i] = (cv[1] - cv[0]) / (cz[1] - cz[0])
        elif i == n - 1:
            m[i] = (cv[-1] - cv[-2]) / (cz[-1] - cz[-2])
        else:
            d0 = (cv[i] - cv[i - 1]) / (cz[i] - cz[i - 1])
            d1 = (cv[i + 1] - cv[i]) / (cz[i + 1] - cz[i])
            m[i] = 0.0 if (d0 * d1 <= 0.0) else (2.0 / (1.0 / d0 + 1.0 / d1))
    z = float(np.clip(z_val, cz[0], cz[-1]))
    idx = int(np.clip(np.searchsorted(cz, z) - 1, 0, n - 2))
    h = cz[idx + 1] - cz[idx]
    t = (z - cz[idx]) / h
    t2 = t * t
    t3 = t2 * t
    return float(
        (2 * t3 - 3 * t2 + 1) * cv[idx]
        + (t3 - 2 * t2 + t) * h * m[idx]
        + (-2 * t3 + 3 * t2) * cv[idx + 1]
        + (t3 - t2) * h * m[idx + 1]
    )


# ==============================================================================
# 1. BPG-18M EXACT 3D ERGONOMIC ENVELOPE (UE mm, UGR-2 NATIVE ORIGIN!)
# ==============================================================================
CTRL_Z_MM   = [  0.0,  -8.0, -18.0, -28.0, -34.8, -39.5, -45.5, -58.0, -73.0, -87.0, -94.5, -101.8]
# Dead-vertical Y=+0.15 from Z=0..-34.8 mm -> 0.00 mm flush with ALL V6.3 rectangular guards!
# Smooth concave middle-finger high-tang undercut below Z=-34.8 mm, then sleek 18.0 deg tactical front rake!
CTRL_YF_MM  = [ +0.15, +0.15, +0.15, +0.15, +0.15, -1.65, -4.10, -8.55, -13.65, -18.25, -19.85, -20.80]
# Exact UGR-2 rear Y=-33.60 mm at Z=0 -> crisp concave thumb-web transition -> athletic palm swell -> crisp heel!
CTRL_YR_MM  = [-33.60,-33.90,-36.20,-40.30,-43.70,-46.10,-48.90,-54.20, -60.10, -64.80, -65.90, -64.50]
# Half-width (mm): Exact UGR-2 (9.40 / 10.40) at Z=0 -> thumb-web pinch -> 14.85 mm (29.7 mm) palm swell -> crisp tapered heel!
CTRL_HWF_MM = [  9.40,  9.58, 10.05, 10.65, 11.05, 11.65, 12.40, 13.40,  13.80,  13.35,  13.45,  12.50]
CTRL_HWR_MM = [ 10.40, 10.68, 11.55, 12.60, 13.25, 13.75, 14.25, 14.85,  14.80,  14.10,  14.05,  12.90]


def bpg_profile_mm(z_mm):
    yf  = eval_pchip_1d(CTRL_Z_MM, CTRL_YF_MM,  z_mm)
    yr  = eval_pchip_1d(CTRL_Z_MM, CTRL_YR_MM,  z_mm)
    hwf = eval_pchip_1d(CTRL_Z_MM, CTRL_HWF_MM, z_mm)
    hwr = eval_pchip_1d(CTRL_Z_MM, CTRL_HWR_MM, z_mm)
    return yf, yr, hwf, hwr


def sample_bpg_cross_section_2d(z_mm, n_pts=72, scale_xy=1.0, inset_mm=0.0):
    """Smooth hybrid cross-section:
      - At Z = 0.0 mm: EXACT UGR-2 Tapered-D (`sample_tapered_d_2d`, 18.8->20.8 x 33.6 mm, R_rear=10.35 mm).
      - Below Z = -20 mm: sculpted tactical polymer section with slight ergonomic cheek crowning,
        crisp upper bevel transitions, and rounded backstrap/frontstrap radii.
    """
    yf, yr, hwf, hwr = bpg_profile_mm(z_mm)
    hwf_e = max(1.5, hwf * scale_xy - inset_mm)
    hwr_e = max(1.5, hwr * scale_xy - inset_mm)
    cy = 0.5 * (yf + yr)
    yf_e = cy + (yf - cy) * scale_xy - inset_mm
    yr_e = cy + (yr - cy) * scale_xy + inset_mm

    # Blend smoothly from exact UGR-2 Tapered-D at Z=0 into rounded ergonomic tactical grip below Z=-18 mm
    t_ergo = smootherstep(-2.0, -30.0, z_mm)
    # Front corner radius: crisp 0.75 mm at Z=0 (UGR-2) -> ergonomic 3.6 mm rounded finger-pad below Z=-34.8 mm
    t_front_r = smootherstep(-31.0, -44.0, z_mm)
    r_front_cm = (0.75 + 2.85 * t_front_r) * 0.1
    r_rear_cm  = min(hwr_e * 0.985, (10.35 + 2.85 * t_ergo)) * 0.1

    xy_cm = sample_tapered_d_2d(
        n_pts=n_pts,
        hw_rear=hwr_e * 0.1,
        hw_front=hwf_e * 0.1,
        y_rear=yr_e * 0.1,
        y_front=yf_e * 0.1,
        r_front=r_front_cm,
        r_rear=r_rear_cm,
    )
    xy_mm = xy_cm * 10.0

    # Subtle ergonomic palm-belly crowning on mid/lower flanks (gives rich 3D tactile fullness!)
    palm_w = smootherstep(-22.0, -52.0, z_mm) * (1.0 - smootherstep(-84.0, -98.0, z_mm))
    if palm_w > 1e-4 and inset_mm <= 0.05:
        span = max(8.0, yf_e - yr_e)
        u_y = np.clip((xy_mm[:, 1] - yr_e) / span, 0.0, 1.0)
        # Crown peaks around mid-chord u=0.45 (where the palm & finger pads rest), stays 0 at front/rear edges
        crown = np.sin(np.pi * u_y) ** 1.4
        xy_mm[:, 0] *= (1.0 + 0.055 * palm_w * crown)

    return xy_mm


def add_loft_rings_mm(bm, rings_mm, cap_start=True, cap_end=True):
    """Add watertight quad-loft from list of rings in UE mm coordinates."""
    bm_rings = []
    for ring in rings_mm:
        bm_rings.append([bm.verts.new(u2b(px, py, pz)) for (px, py, pz) in ring])
    n = len(bm_rings[0])
    for r0, r1 in zip(bm_rings[:-1], bm_rings[1:]):
        for k in range(n):
            kn = (k + 1) % n
            try:
                f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
                f.smooth = True
            except ValueError:
                pass
    if cap_start:
        try:
            f = bm.faces.new(tuple(reversed(bm_rings[0])))
            f.smooth = False
        except ValueError:
            pass
    if cap_end:
        try:
            f = bm.faces.new(tuple(bm_rings[-1]))
            f.smooth = False
        except ValueError:
            pass


def ensure_outward_normals(bm):
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    visited = set()
    for f0 in bm.faces:
        if f0 in visited:
            continue
        isl = []
        st = [f0]
        visited.add(f0)
        while st:
            f = st.pop()
            isl.append(f)
            for e in f.edges:
                for nf in e.link_faces:
                    if nf not in visited:
                        visited.add(nf)
                        st.append(nf)
        vol = 0.0
        for f in isl:
            vs = [v.co for v in f.verts]
            for k in range(1, len(vs) - 1):
                vol += vs[0].dot(vs[k].cross(vs[k + 1])) / 6.0
        if vol < 0.0:
            bmesh.ops.reverse_faces(bm, faces=isl)


def build_mesh_ob(name, bm, col, mat, smooth_deg=34.0, weighted=True):
    ensure_outward_normals(bm)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    return finish_mesh(me, ob, col, mat, smooth_deg=smooth_deg, weighted=weighted)


def add_cylinder_mm(bm, p0_mm, p1_mm, radius_mm, segs=24, bevel_mm=0.25):
    v0 = np.asarray(p0_mm, dtype=np.float64)
    v1 = np.asarray(p1_mm, dtype=np.float64)
    axis = v1 - v0
    L = float(np.linalg.norm(axis))
    if L < 1e-4:
        return
    ez = axis / L
    ref = np.array([0.0, 0.0, 1.0]) if abs(ez[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    ex = np.cross(ref, ez)
    ex /= np.linalg.norm(ex)
    ey = np.cross(ez, ex)
    angs = np.linspace(0.0, 2.0 * math.pi, segs, endpoint=False)
    cb = min(bevel_mm, L * 0.25, radius_mm * 0.35)
    rings = []
    for s, r in ((0.0, radius_mm - cb), (cb, radius_mm), (L - cb, radius_mm), (L, radius_mm - cb)):
        c = v0 + ez * s
        rings.append([tuple(c + (math.cos(a) * ex + math.sin(a) * ey) * r) for a in angs])
    add_loft_rings_mm(bm, rings, cap_start=True, cap_end=True)


def add_torx_screw_mm(bm, center_mm, normal_x_sign, head_r=1.55, head_h=0.52):
    cx, cy, cz = center_mm
    sgn = 1.0 if normal_x_sign >= 0 else -1.0
    angs = np.linspace(0.0, 2.0 * math.pi, 24, endpoint=False)
    rings = []
    for dx, r_base, star_amp in (
        (-0.90,           head_r * 0.94, 0.0),
        (+0.06,           head_r,        0.0),
        (+head_h,         head_r * 0.85, 0.0),
        (+head_h + 0.03,  head_r * 0.54, 0.14),
        (+0.08,           head_r * 0.44, 0.18),
    ):
        ring = [
            (
                cx + sgn * dx,
                cy + r_base * (1.0 + star_amp * math.cos(6.0 * a)) * math.cos(a),
                cz + r_base * (1.0 + star_amp * math.cos(6.0 * a)) * math.sin(a),
            )
            for a in angs
        ]
        if sgn < 0:
            ring = list(reversed(ring))
        rings.append(ring)
    add_loft_rings_mm(bm, rings, cap_start=True, cap_end=True)


def surface_x_at_yz(y_mm, z_mm):
    """Query exact outer +X surface coordinate of BPG-18M polymer shell at given (y_mm, z_mm)."""
    xy = sample_bpg_cross_section_2d(z_mm, n_pts=96)
    pos = xy[xy[:, 0] >= 0.0]
    order = np.argsort(pos[:, 1])
    ys = pos[order, 1]
    xs = pos[order, 0]
    return float(np.interp(np.clip(y_mm, ys[0], ys[-1]), ys, xs))


# ==============================================================================
# 2. CALIBRATED MULTI-TIER PBR MATERIALS (ESR-24M / PHANTOM-SL CONTRAST STANDARD)
# ==============================================================================
def build_bpg_materials():
    """Calibrated Dark Military-Spec Firearm Polymer + Deep Graphite TPE Elastomer + CNC Tungsten Hardware:
      - PA66-GF30 Polymer Body:      Dark tactical charcoal slate, linear (0.015, 0.016, 0.018) -> rich Magpul/BCM black-charcoal!
      - Secondary Polymer Accent:    Slightly lighter technical dark slate (0.025, 0.027, 0.030) -> crisp frame/heel contrast!
      - TPE Anti-Slip Elastomer:     Deep matte vulcanized rubber (0.0065, 0.0070, 0.0078), M=0.00, R=0.84
      - 6061-T6 Warm Tungsten Plate: CNC anodized gunmetal-tungsten (0.072, 0.075, 0.080), M=0.78, R=0.32
      - Dark Anodized Badge Bed:     Recessed dark slate inlay behind laser text (0.018, 0.020, 0.023), M=0.55, R=0.42
      - Black Nitride Steel Rim:     Dark steel base latch & hardware (0.028, 0.030, 0.034), M=0.86, R=0.28
      - 17-4PH Satin Stainless:      Torx screws & internal grip bolt (0.240, 0.248, 0.258), M=0.95, R=0.22
      - Anodized Tactical Bronze:    Subtle military-spec index pin (0.320, 0.165, 0.042), M=0.84, R=0.24
    """
    return {
        "polymer":      make_pbr_mat_r2("M_BPG18M_PA66_Slate",      (0.015, 0.016, 0.018), metallic=0.00, roughness=0.52, rough_spread=0.050, grain_scale=1900.0, grain_amp=0.016, specular=0.48, ao_floor=0.44),
        "polymer_lite": make_pbr_mat_r2("M_BPG18M_PA66_Frame",      (0.026, 0.028, 0.031), metallic=0.00, roughness=0.46, rough_spread=0.045, grain_scale=1750.0, grain_amp=0.013, specular=0.50, ao_floor=0.48),
        "elastomer":    make_pbr_mat_r2("M_BPG18M_TPE_Elastomer",   (0.0065,0.0070,0.0078),metallic=0.00, roughness=0.84, rough_spread=0.040, grain_scale=2800.0, grain_amp=0.026, specular=0.20, ao_floor=0.38),
        "tungsten":     make_pbr_mat_r2("M_BPG18M_Alu6061_Tungsten",(0.072, 0.075, 0.080), metallic=0.78, roughness=0.32, rough_spread=0.045, grain_scale=1250.0, grain_amp=0.008, aniso=0.28, coat=0.04, ao_floor=0.52),
        "badge_bed":    make_pbr_mat_r2("M_BPG18M_BadgeDarkBed",    (0.018, 0.020, 0.023), metallic=0.55, roughness=0.42, rough_spread=0.035, grain_scale=1600.0, grain_amp=0.005, ao_floor=0.50),
        "nitride":      make_pbr_mat_r2("M_BPG18M_NitrideSteel",    (0.028, 0.030, 0.034), metallic=0.86, roughness=0.28, rough_spread=0.045, grain_scale=1450.0, grain_amp=0.006, aniso=0.34, ao_floor=0.46),
        "hardware":     make_pbr_mat_r2("M_BPG18M_Stainless_174PH", (0.240, 0.248, 0.258), metallic=0.95, roughness=0.22, rough_spread=0.038, grain_scale=1800.0, grain_amp=0.004, aniso=0.44, ao_floor=0.56),
        "bronze_pin":   make_pbr_mat_r2("M_BPG18M_AnodizedBronze",  (0.320, 0.165, 0.042), metallic=0.84, roughness=0.24, rough_spread=0.035, grain_scale=1200.0, grain_amp=0.003, coat=0.12, ao_floor=0.58),
        "cavity":       make_pbr_mat_r2("M_BPG18M_CavityDark",      (0.004, 0.0045,0.005), metallic=0.18, roughness=0.88, rough_spread=0.030, grain_scale=700.0,  grain_amp=0.003, ao_floor=0.32),
        "tenon":        make_pbr_mat_r2("M_BPG18M_UGR2Tenon",       (0.032, 0.034, 0.038), metallic=0.62, roughness=0.42, rough_spread=0.040, grain_scale=1400.0, grain_amp=0.008, ao_floor=0.48),
    }


def generate_bpg_nameplate_decal(out_path):
    """Razor-sharp 2048x560 laser-etched spec-plate decal for BPG-18M."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists():
        return out_path
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGBA", (2048, 560), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)

    def load_f(sz, bold=True):
        for p in (
            "C:/Windows/Fonts/bahnschrift.ttf",
            "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
            "C:/Windows/Fonts/consolab.ttf",
        ):
            if Path(p).exists():
                return ImageFont.truetype(p, sz)
        return ImageFont.load_default()

    # Left vertical ordnance index bar (subtle warm bronze accent bar!)
    dr.rectangle([48, 56, 78, 492], fill=(224, 166, 92, 248))
    dr.text((134, 42), "BPG-18M", fill=(240, 243, 248, 252), font=load_f(192, True))
    dr.line([(134, 268), (1950, 268)], fill=(195, 202, 210, 210), width=7)
    dr.text((134, 300), "PA66-GF30 POLYMER  ·  18.0° BALANCED", fill=(226, 230, 236, 240), font=load_f(80, False))
    dr.text((134, 408), "UGR-2 STD  ·  SN B26-18R1  ·  T15  ·  20 IN-LBS", fill=(204, 210, 218, 222), font=load_f(64, False))
    im.save(str(out_path))
    return out_path


# ==============================================================================
# 3. BUILD ALL 7 PRECISION SUB-ASSEMBLIES OF BPG-18M (CONCEPT R1)
# ==============================================================================
def build_ugr2_top_tenon(col, mats):
    """Strictly buried top-only UGR-2 light-blocker tenon (Z in [+0.00, +2.60] mm, inset 1.80 mm)."""
    bm = bmesh.new()
    xy_cm = sample_tapered_d_2d(
        48,
        hw_rear=(UGR2_HW_REAR_MM - 1.80) * 0.1,
        hw_front=(UGR2_HW_FRONT_MM - 1.80) * 0.1,
        y_rear=(UGR2_Y_REAR_MM + 2.10) * 0.1,
        y_front=-1.60 * 0.1,
        r_front=0.075,
        r_rear=(UGR2_HW_REAR_MM - 1.80) * 0.095,
    )
    xy = xy_cm * 10.0
    cy = float(xy[:, 1].mean())
    rings = []
    for z, sc in ((0.00, 1.00), (1.95, 1.00), (2.60, 0.90)):
        rings.append([(float(x * sc), float(cy + (y - cy) * sc), z) for x, y in xy])
    add_loft_rings_mm(bm, rings, cap_start=True, cap_end=True)
    return build_mesh_ob("BPG_00_UGR2_HiddenTenon", bm, col, mats["tenon"], smooth_deg=32.0)


def build_polymer_core(col, mats):
    """Monolithic solid PA66-GF30 tactical polymer chassis with exact UGR-2 Z=0.00 cut-face deck,
    dead-vertical Z=0..-34.8 mm front guard wall, ergonomic hourglass palm swell, and sculpted heel transition.
    """
    bm = bmesh.new()
    # Dense Z-stations around UGR-2 deck, trigger-guard undercut, palm swell, and heel lip
    zs = [
         0.00, -0.45, -1.50, -4.00, -8.00, -13.00, -18.50, -24.50, -30.50,
       -34.80, -36.80, -39.50, -43.50, -49.00, -56.00, -64.00, -72.00, -80.00,
       -87.50, -91.50, -93.80,
    ]
    rings = []
    for z in zs:
        xy = sample_bpg_cross_section_2d(z, n_pts=72)
        # Subtle recessed structural shadow groove right below upper collar (Z=-19..-21.5 mm)
        groove = math.exp(-((z + 20.5) / 1.35) ** 2) * 0.28
        if groove > 0.02:
            # Only groove the side flanks, keep front Y=+0.15 strictly flush!
            u_front = np.clip((xy[:, 1] - (-12.0)) / 12.0, 0.0, 1.0)
            side_mask = 1.0 - (u_front ** 2)
            xy[:, 0] -= np.sign(xy[:, 0]) * groove * side_mask
        rings.append([(float(x), float(y), float(z)) for x, y in xy])
    add_loft_rings_mm(bm, rings, cap_start=True, cap_end=True)
    return build_mesh_ob("BPG_01_PolymerCore", bm, col, mats["polymer"], smooth_deg=36.0)


def build_upper_collar_bezel(col, mats):
    """Raised precision-molded polymer structural shoulder frames & thumb-rest index shelves on both flanks."""
    bm = bmesh.new()
    # Sleek structural shoulder bezel wrapping the lower perimeter of the upper collar (Z=-19..-23.5 mm)
    # and twin angled chamfer frames framing the recessed tactile side grip inserts!
    for sgn in (+1.0, -1.0):
        # Upper thumb-rest shelf ridge (Z=-17.5..-25.0 mm, running from rear tang toward mid-front)
        z_sh = np.linspace(-17.8, -24.5, 10)
        y_hi_arr = np.linspace(-33.0, -37.2, 10)
        y_lo_arr = np.linspace(-4.5,  -7.5,  10)
        # Build crisp beveled structural frame rim outlining the side elastomer pocket!
        # Pocket corners in (Y, Z) mm — sleek forward-canted tactical parallelogram matching 18 deg rake!
        poly_yz = np.array([
            [-11.0, -31.0],  # top-front
            [-33.5, -28.0],  # top-rear
            [-54.5, -84.0],  # bot-rear
            [-23.5, -86.5],  # bot-front
        ], dtype=np.float64)
        # Rounded corners via subdivision
        ctr = poly_yz.mean(axis=0)
        # Construct closed perimeter rail (frame width 2.2 mm, proud by 0.65 mm on polymer shell)
        def sample_rounded_quad(quad, r_frac=0.14, segs_corner=4):
            pts = []
            for i in range(4):
                p0 = quad[(i - 1) % 4]
                p1 = quad[i]
                p2 = quad[(i + 1) % 4]
                a = p1 + (p0 - p1) * r_frac
                b = p1 + (p2 - p1) * r_frac
                for s in range(segs_corner + 1):
                    t = s / float(segs_corner)
                    # Quadratic Bezier corner fillet
                    q = (1 - t) ** 2 * a + 2 * (1 - t) * t * p1 + t ** 2 * b
                    pts.append(q)
            return np.array(pts, dtype=np.float64)

        loop_out = sample_rounded_quad(poly_yz, r_frac=0.13, segs_corner=5)
        # Offset inward by 2.3 mm for inner bezel rim
        vecs = loop_out - ctr[None, :]
        lens = np.linalg.norm(vecs, axis=1, keepdims=True)
        loop_in = loop_out - (vecs / np.maximum(lens, 1e-4)) * 2.4

        # Loft 4-point beveled frame strip along closed perimeter
        n_lp = len(loop_out)
        bm_rings = []
        for k in range(n_lp):
            yo, zo = loop_out[k]
            yi, zi = loop_in[k]
            ym, zm = 0.5 * (yo + yi), 0.5 * (zo + zi)
            xo = surface_x_at_yz(yo, zo)
            xi = surface_x_at_yz(yi, zi)
            xm = surface_x_at_yz(ym, zm)
            # 4-station chamfered cross-section (buried base -> proud outer bevel -> proud inner bevel -> buried inner)
            # Proud by +0.78 mm so 100% continuous perimeter frame clears the +0.34 mm elastomer pad everywhere!
            sec = [
                (sgn * (xo - 0.55), yo, zo),
                (sgn * (xo + 0.68), yo + (yi - yo) * 0.20, zo + (zi - zo) * 0.20),
                (sgn * (xm + 0.78), yi + (yo - yi) * 0.24, zi + (zo - zi) * 0.24),
                (sgn * (xi - 0.50), yi, zi),
            ]
            if sgn < 0:
                sec = list(reversed(sec))
            bm_rings.append([bm.verts.new(u2b(*p)) for p in sec])
        for k in range(n_lp):
            kn = (k + 1) % n_lp
            r0, r1 = bm_rings[k], bm_rings[kn]
            for j in range(4):
                jn = (j + 1) % 4
                try:
                    f = bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
                    f.smooth = True
                except ValueError:
                    pass

    return build_mesh_ob("BPG_01b_StructuralBezel", bm, col, mats["polymer_lite"], smooth_deg=32.0)


def build_side_elastomer_panels(col, mats):
    """Recessed twin-flank matte deep-graphite TPE grip panels with 11 crisp angled chevron anti-slip bars!"""
    bm = bmesh.new()

    def panel_yz_bounds(u_z):
        """u_z in [0, 1] from top (Z=-31) to bottom (Z=-84)."""
        z_front = -32.2 + (-85.2 - (-32.2)) * u_z
        z_rear  = -29.5 + (-82.8 - (-29.5)) * u_z
        y_front = -12.6 + (-24.6 - (-12.6)) * u_z
        y_rear  = -32.0 + (-53.0 - (-32.0)) * u_z
        return y_front, z_front, y_rear, z_rear

    for sgn in (+1.0, -1.0):
        # 1) Recessed elastomer backing pad conforming strictly to curved 3D palm contour!
        nu, nv = 18, 12
        grid_out = []
        grid_in  = []
        for iu in range(nu):
            uz = iu / float(nu - 1)
            yf, zf, yr, zr = panel_yz_bounds(uz)
            row_o, row_i = [], []
            for iv in range(nv):
                vy = iv / float(nv - 1)
                py = yr + (yf - yr) * vy
                pz = zr + (zf - zr) * vy
                sx = surface_x_at_yz(py, pz)
                # Edge taper so backing sits cleanly tucked under structural bezel
                e_m = math.sin(math.pi * uz) ** 0.35 * math.sin(math.pi * vy) ** 0.35
                row_o.append(bm.verts.new(u2b(sgn * (sx + 0.14 + 0.18 * e_m), py, pz)))
                row_i.append(bm.verts.new(u2b(sgn * (sx - 0.85), py, pz)))
            grid_out.append(row_o)
            grid_in.append(row_i)

        for iu in range(nu - 1):
            for iv in range(nv - 1):
                q_o = (grid_out[iu][iv], grid_out[iu + 1][iv], grid_out[iu + 1][iv + 1], grid_out[iu][iv + 1])
                q_i = (grid_in[iu][iv], grid_in[iu][iv + 1], grid_in[iu + 1][iv + 1], grid_in[iu + 1][iv])
                if sgn < 0:
                    q_o = tuple(reversed(q_o))
                    q_i = tuple(reversed(q_i))
                bm.faces.new(q_o).smooth = True
                bm.faces.new(q_i).smooth = False
        # Close perimeter walls of pad
        for iv in range(nv - 1):
            for row0, row1, rev in ((grid_out[0], grid_in[0], False), (grid_out[-1], grid_in[-1], True)):
                q = (row0[iv], row0[iv + 1], row1[iv + 1], row1[iv])
                if rev ^ (sgn < 0):
                    q = tuple(reversed(q))
                bm.faces.new(q).smooth = False
        for iu in range(nu - 1):
            for col_idx, rev in ((0, True), (nv - 1, False)):
                q = (grid_out[iu][col_idx], grid_out[iu + 1][col_idx], grid_in[iu + 1][col_idx], grid_in[iu][col_idx])
                if rev ^ (sgn < 0):
                    q = tuple(reversed(q))
                bm.faces.new(q).smooth = False

        # 2) 11 Crisp Trapezoidal Chevron Tactile Bars on each side panel (high-precision molded grip texture!)
        for k in range(11):
            uz_c = 0.08 + 0.84 * (k / 10.0)
            half_du = 0.025
            yf0, zf0, yr0, zr0 = panel_yz_bounds(uz_c - half_du)
            yf1, zf1, yr1, zr1 = panel_yz_bounds(uz_c + half_du)
            rings_bar = []
            # Subtle forward-pointing chevron apex at vy=0.45 for tactical directional grip!
            for iv in range(11):
                vy = 0.07 + 0.86 * (iv / 10.0)
                chev_dz = -1.35 * (1.0 - abs(vy - 0.48) * 1.95)  # crisp subtle chevron angle
                py_top = yr0 + (yf0 - yr0) * vy
                pz_top = zr0 + (zf0 - zr0) * vy + chev_dz
                py_bot = yr1 + (yf1 - yr1) * vy
                pz_bot = zr1 + (zf1 - zr1) * vy + chev_dz
                py_mid = 0.5 * (py_top + py_bot)
                pz_mid = 0.5 * (pz_top + pz_bot)
                sx_t = surface_x_at_yz(py_top, pz_top)
                sx_m = surface_x_at_yz(py_mid, pz_mid)
                sx_b = surface_x_at_yz(py_bot, pz_bot)
                end_t = smoothstep(0.07, 0.16, vy) * (1.0 - smoothstep(0.84, 0.93, vy))
                h_rib = 0.68 * end_t
                # 6-point chamfered trapezoidal bar section
                sec = [
                    (sgn * (sx_t - 0.15),              py_top, pz_top),
                    (sgn * (sx_t + 0.18 + h_rib * 0.4), py_top + (py_mid - py_top) * 0.25, pz_top + (pz_mid - pz_top) * 0.25),
                    (sgn * (sx_m + 0.24 + h_rib),       py_top + (py_mid - py_top) * 0.62, pz_top + (pz_mid - pz_top) * 0.62),
                    (sgn * (sx_m + 0.24 + h_rib),       py_bot + (py_mid - py_bot) * 0.62, pz_bot + (pz_mid - pz_bot) * 0.62),
                    (sgn * (sx_b + 0.18 + h_rib * 0.4), py_bot + (py_mid - py_bot) * 0.25, pz_bot + (pz_mid - pz_bot) * 0.25),
                    (sgn * (sx_b - 0.15),              py_bot, pz_bot),
                ]
                if sgn < 0:
                    sec = list(reversed(sec))
                rings_bar.append(sec)
            add_loft_rings_mm(bm, rings_bar, cap_start=True, cap_end=True)

    return build_mesh_ob("BPG_02_SideElastomerPanels", bm, col, mats["elastomer"], smooth_deg=26.0)


def build_front_antislip_strap(col, mats):
    """Flush front rubberized strap (Z=-36.5..-90.5 mm, strictly below Z=-34.8 mm guard wall!)
    with 13 razor-crisp horizontal trapezoidal anti-slip serrations!"""
    bm = bmesh.new()

    def front_arc_ring(z_mm, y_push_mm, hw_scale=0.66):
        yf, yr, hwf, hwr = bpg_profile_mm(z_mm)
        hw = hwf * hw_scale
        pts = []
        # Rounded front strap arch (11 pts front + 2 buried back)
        for k in range(11):
            ang = -0.5 * math.pi + math.pi * (k / 10.0)
            x = hw * math.sin(ang)
            y = (yf - 2.6) + (2.6 + y_push_mm) * (math.cos(ang) ** 0.72)
            pts.append((x, y, z_mm))
        pts.append((+hw * 0.88, yf - 4.8, z_mm))
        pts.append((-hw * 0.88, yf - 4.8, z_mm))
        return pts

    # Continuous base strap
    zs_base = np.linspace(-36.4, -90.5, 28)
    rings_base = []
    for z in zs_base:
        e_t = smoothstep(-36.4, -38.5, z) * (1.0 - smoothstep(-88.5, -90.5, z))
        rings_base.append(front_arc_ring(float(z), 0.18 + 0.16 * e_t, hw_scale=0.64))
    add_loft_rings_mm(bm, rings_base, cap_start=True, cap_end=True)

    # 13 razor-crisp horizontal anti-slip trapezoidal serrations
    for zr in np.linspace(-39.2, -87.4, 13):
        rings_r = []
        for dz, push, hws in (
            (-1.25, -0.10, 0.61),
            (-0.82, +0.72, 0.65),
            ( 0.00, +0.92, 0.66),
            (+0.82, +0.72, 0.65),
            (+1.25, -0.10, 0.61),
        ):
            rings_r.append(front_arc_ring(float(zr + dz), push, hw_scale=hws))
        add_loft_rings_mm(bm, rings_r, cap_start=True, cap_end=True)

    return build_mesh_ob("BPG_03_FrontAntiSlipStrap", bm, col, mats["elastomer"], smooth_deg=26.0)


def build_rear_backstrap_insert(col, mats):
    """Modular-style contoured rear palm backstrap (Z=-29.5..-90.0 mm) with 14 crisp horizontal palm traction ribs.
    Samples EXACT `sample_bpg_cross_section_2d` rear contour + outward normal offset -> 0.00% z-fighting bleed!
    """
    bm = bmesh.new()

    def rear_arc_ring(z_mm, push_mm, hw_scale=0.66):
        yf, yr, hwf, hwr = bpg_profile_mm(z_mm)
        xy = sample_bpg_cross_section_2d(z_mm, n_pts=144)
        ymid = 0.5 * (yf + yr)
        # Extract rear contour points (y < ymid), sorted cleanly from -X to +X
        rear = xy[xy[:, 1] < ymid]
        order = np.argsort(rear[:, 0])
        rx, ry = rear[order, 0], rear[order, 1]
        hw = hwr * hw_scale
        xs_sample = np.linspace(-hw, +hw, 15)
        ys_sample = np.interp(xs_sample, rx, ry)
        pts = []
        for i in range(len(xs_sample)):
            # Compute local 2D outward tangent -> outward normal (pointing roughly -Y / ±X)
            i0 = max(0, i - 1)
            i1 = min(len(xs_sample) - 1, i + 1)
            tx = xs_sample[i1] - xs_sample[i0]
            ty = ys_sample[i1] - ys_sample[i0]
            ln = max(1e-6, math.hypot(tx, ty))
            # Moving -X -> +X along rear arc: outward normal pointing toward -Y is (ty/ln, -tx/ln)
            nx, ny = ty / ln, -tx / ln
            # Smooth feather at lateral edges so backstrap tucks seamlessly into polymer shell
            u_edge = abs(xs_sample[i]) / max(1e-4, hw)
            w_e = 1.0 - 0.18 * (u_edge ** 2)
            px = xs_sample[i] + nx * (push_mm * w_e)
            py = ys_sample[i] + ny * (push_mm * w_e)
            pts.append((float(px), float(py), float(z_mm)))
        # Cleanly buried inner return wall inside solid polymer core
        pts.append((float(+hw * 0.85), float(ys_sample[-1] + 3.2), float(z_mm)))
        pts.append((float(-hw * 0.85), float(ys_sample[0]  + 3.2), float(z_mm)))
        return list(reversed(pts))

    zs_base = np.linspace(-29.5, -90.0, 28)
    rings_base = []
    for z in zs_base:
        e_t = smoothstep(-29.5, -31.8, z) * (1.0 - smoothstep(-87.8, -90.0, z))
        rings_base.append(rear_arc_ring(float(z), 0.16 + 0.24 * e_t, hw_scale=0.64))
    add_loft_rings_mm(bm, rings_base, cap_start=True, cap_end=True)

    # 14 crisp horizontal palm-pressure traction ribs (strictly conformal to PolymerCore!)
    for zr in np.linspace(-33.0, -86.6, 14):
        rings_r = []
        for dz, push, hws in (
            (-1.05, +0.20, 0.59),
            (-0.65, +0.82, 0.62),
            ( 0.00, +1.00, 0.63),
            (+0.65, +0.82, 0.62),
            (+1.05, +0.20, 0.59),
        ):
            rings_r.append(rear_arc_ring(float(zr + dz), push, hw_scale=hws))
        add_loft_rings_mm(bm, rings_r, cap_start=True, cap_end=True)

    return build_mesh_ob("BPG_04_RearBackstrapInsert", bm, col, mats["elastomer"], smooth_deg=26.0)


def build_aluminum_spec_plates_and_decals(col, mats, decal_png):
    """Recessed 6061-T6 warm-tungsten CNC aluminum upper spec-plates + recessed dark-anodized bed + razor-sharp decal."""
    bm_frame = bmesh.new()
    bm_bed   = bmesh.new()
    # Sleek chamfered parallelogram spec plate on upper cheek (Z in [-4.6, -16.8] mm, Y in [-3.8, -26.4] mm)
    plate_yz = np.array([
        [ -3.8,  -4.6],
        [-25.6,  -4.6],
        [-28.2, -16.8],
        [ -5.2, -16.8],
    ], dtype=np.float64)
    c_yz = plate_yz.mean(axis=0)

    # Build conformal subdivided plate grid (NOT planar n-gon cap!) so ZERO curvature clipping against curved cheek!
    for sgn in (+1.0, -1.0):
        # 1) Outer beveled 6061-T6 tungsten frame (side walls + perimeter bevel)
        rings = []
        for dx, sc in ((-0.80, 1.04), (+0.16, 1.00), (+0.50, 0.94)):
            ring = []
            for py, pz in plate_yz:
                q_yz = c_yz + (np.array([py, pz]) - c_yz) * sc
                sx = surface_x_at_yz(float(q_yz[0]), float(q_yz[1]))
                ring.append((sgn * (sx + dx), float(q_yz[0]), float(q_yz[1])))
            if sgn < 0:
                ring = list(reversed(ring))
            rings.append(ring)
        add_loft_rings_mm(bm_frame, rings, cap_start=True, cap_end=False)

        # Conformal curved front cap on frame + recessed dark bed (8x5 bilinear conformal grid!)
        def add_conformal_quad_grid(bm_tgt, quad_yz, sc_in, dx_out, dx_back):
            nu, nv = 10, 6
            q = c_yz[None, :] + (quad_yz - c_yz[None, :]) * sc_in
            p00, p10, p11, p01 = q[0], q[1], q[2], q[3]
            go, gb = [], []
            for j in range(nv):
                v = j / float(nv - 1)
                ro, rb = [], []
                for i in range(nu):
                    u = i / float(nu - 1)
                    pt = (1 - u) * (1 - v) * p00 + u * (1 - v) * p10 + u * v * p11 + (1 - u) * v * p01
                    sx = surface_x_at_yz(float(pt[0]), float(pt[1]))
                    ro.append(bm_tgt.verts.new(u2b(sgn * (sx + dx_out), float(pt[0]), float(pt[1]))))
                    rb.append(bm_tgt.verts.new(u2b(sgn * (sx + dx_back), float(pt[0]), float(pt[1]))))
                go.append(ro)
                gb.append(rb)
            for j in range(nv - 1):
                for i in range(nu - 1):
                    qo = (go[j][i], go[j][i + 1], go[j + 1][i + 1], go[j + 1][i])
                    qb = (gb[j][i], gb[j + 1][i], gb[j + 1][i + 1], gb[j][i + 1])
                    if sgn < 0:
                        qo = tuple(reversed(qo))
                        qb = tuple(reversed(qb))
                    bm_tgt.faces.new(qo).smooth = True
                    bm_tgt.faces.new(qb).smooth = False

        add_conformal_quad_grid(bm_frame, plate_yz, 0.94, +0.50, -0.40)
        # Inner dark-anodized inset bed cleanly proud at +0.54 mm!
        bed_yz = np.array([
            [ -8.2,  -5.6],
            [-22.2,  -5.6],
            [-23.8, -15.6],
            [ -9.0, -15.6],
        ], dtype=np.float64)
        add_conformal_quad_grid(bm_bed, bed_yz, 1.00, +0.56, +0.10)

    ob_plate = build_mesh_ob("BPG_05_AluminumSpecPlates", bm_frame, col, mats["tungsten"], smooth_deg=28.0)
    ob_bed   = build_mesh_ob("BPG_05a_BadgeDarkBed",    bm_bed,   col, mats["badge_bed"], smooth_deg=28.0)

    # Create laser-etched nameplate decals floating cleanly +0.10 mm above conformal dark bed (ZERO clipping!)
    decals = []
    if Path(decal_png).exists():
        img = bpy.data.images.load(str(decal_png), check_existing=True)
        img.colorspace_settings.name = "sRGB"
        mat_d = bpy.data.materials.new("M_BPG18M_LaserDecal")
        mat_d.use_nodes = True
        nt = mat_d.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = (0.82, 0.84, 0.88, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.20
        bsdf.inputs["Roughness"].default_value = 0.34
        trans = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        tex.extension = "CLIP"
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(tex.outputs["Alpha"], mix.inputs["Fac"])
        nt.links.new(trans.outputs["BSDF"], mix.inputs[1])
        nt.links.new(bsdf.outputs["BSDF"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

        y_lo, y_hi = -22.2, -9.2
        z_lo, z_hi = -14.8, -6.6
        for side_name, sgn in (("Port", +1.0), ("Stbd", -1.0)):
            bm_d = bmesh.new()
            nu, nv = 12, 6
            grid = []
            for j in range(nv):
                v = j / float(nv - 1)
                pz = z_lo + (z_hi - z_lo) * v
                row = []
                for i in range(nu):
                    u = i / float(nu - 1)
                    py = (y_hi + (y_lo - y_hi) * u) if sgn > 0 else (y_lo + (y_hi - y_lo) * u)
                    sx = surface_x_at_yz(py, pz) + 0.66
                    row.append(bm_d.verts.new(u2b(sgn * sx, py, pz)))
                grid.append(row)
            uv_lay = bm_d.loops.layers.uv.new("UVMap")
            for j in range(nv - 1):
                for i in range(nu - 1):
                    v00, v10, v11, v01 = grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]
                    f = bm_d.faces.new((v00, v10, v11, v01) if sgn > 0 else (v00, v01, v11, v10))
                    f.smooth = True
                    coords = [
                        (i / (nu - 1), j / (nv - 1)),
                        ((i + 1) / (nu - 1), j / (nv - 1)),
                        ((i + 1) / (nu - 1), (j + 1) / (nv - 1)),
                        (i / (nu - 1), (j + 1) / (nv - 1)),
                    ]
                    if sgn < 0:
                        coords = [coords[0], coords[3], coords[2], coords[1]]
                    for lp, uv_c in zip(f.loops, coords):
                        lp[uv_lay].uv = uv_c
            me_d = bpy.data.meshes.new(f"BPG_05b_Decal_{side_name}")
            bm_d.to_mesh(me_d)
            bm_d.free()
            me_d.materials.append(mat_d)
            ob_d = bpy.data.objects.new(f"BPG_05b_Decal_{side_name}", me_d)
            col.objects.link(ob_d)
            decals.append(ob_d)

    return [ob_plate, ob_bed] + decals


def build_hardware_fasteners(col, mats):
    """17-4PH stainless Torx fasteners + counterbored anodized tactical bronze micro-index pin."""
    bm_hw = bmesh.new()
    bm_bz = bmesh.new()
    bm_rn = bmesh.new()

    for sgn in (+1.0, -1.0):
        # 1) Upper spec-plate front-lower & rear-upper Torx T10 stainless bolts
        for by, bz, r_b in ((-6.8, -14.2, 1.38), (-24.0, -7.0, 1.38)):
            sx = surface_x_at_yz(by, bz) + 0.50
            add_torx_screw_mm(bm_hw, (sgn * sx, by, bz), sgn, head_r=r_b, head_h=0.48)

        # 2) Counterbored steel bezel ring + anodized tactical bronze index pin on upper rear bridge
        py_p, pz_p = -26.2, -13.8
        sx_p = surface_x_at_yz(py_p, pz_p) + 0.50
        # Steel ring collar
        add_cylinder_mm(bm_rn, (sgn * (sx_p - 0.6), py_p, pz_p), (sgn * (sx_p + 0.36), py_p, pz_p), 1.38, segs=24, bevel_mm=0.22)
        # Anodized bronze core pin
        add_cylinder_mm(bm_bz, (sgn * (sx_p - 0.3), py_p, pz_p), (sgn * (sx_p + 0.56), py_p, pz_p), 0.92, segs=24, bevel_mm=0.20)

        # 3) Lower backstrap & front-strap cross-lock Torx retention pins (mechanical authenticity!)
        for by, bz, r_b in ((-19.5, -89.2, 1.32), (-59.0, -88.2, 1.32)):
            sx = surface_x_at_yz(by, bz) + 0.08
            add_torx_screw_mm(bm_hw, (sgn * sx, by, bz), sgn, head_r=r_b, head_h=0.45)

    return [
        build_mesh_ob("BPG_06a_TorxFasteners", bm_hw, col, mats["hardware"], smooth_deg=28.0),
        build_mesh_ob("BPG_06b_BronzePinRing", bm_rn, col, mats["nitride"],  smooth_deg=28.0),
        build_mesh_ob("BPG_06c_BronzeIndexPin",bm_bz, col, mats["bronze_pin"], smooth_deg=28.0),
    ]


def build_heel_collar_and_storage_trapdoor(col, mats):
    """Subtly flared tactical pinky heel rim (Z=-92..-101.8 mm) + hinged waterproof storage trapdoor
    with serrated thumb latch + visible internal 17-4PH stainless grip-bolt hex socket!"""
    # 1) Flared polymer/nitride heel collar rim
    bm_rim = bmesh.new()
    heel_stations = [
        (-91.2, 1.000,  0.00),
        (-93.6, 1.032, -0.30),
        (-96.6, 1.055, -0.55),
        (-99.5, 1.035, -0.35),
        (-101.8, 0.960, 0.00),
    ]
    rings = []
    for z, sc, y_sh in heel_stations:
        xy = sample_bpg_cross_section_2d(z, n_pts=72, scale_xy=sc)
        rings.append([(float(x), float(y + y_sh), float(z)) for x, y in xy])
    add_loft_rings_mm(bm_rim, rings, cap_start=True, cap_end=True)
    ob_rim = build_mesh_ob("BPG_07a_FlaredHeelCollar", bm_rim, col, mats["polymer_lite"], smooth_deg=30.0)

    # 2) Recessed bottom storage trapdoor plate (dark nitride steel / reinforced polymer cap)
    bm_cap = bmesh.new()
    rings_cap = []
    for z, inset in ((-101.0, 2.2), (-102.2, 2.4), (-102.9, 3.0)):
        xy = sample_bpg_cross_section_2d(-100.8, n_pts=48, inset_mm=inset)
        rings_cap.append([(float(x), float(y), float(z)) for x, y in xy])
    add_loft_rings_mm(bm_cap, rings_cap, cap_start=True, cap_end=True)

    # Rear hinge knuckle + front serrated thumb release latch on bottom trapdoor
    add_cylinder_mm(bm_cap, (-6.8, -59.5, -102.4), (+6.8, -59.5, -102.4), 1.45, segs=18, bevel_mm=0.28)
    for ky in np.linspace(-25.5, -31.5, 4):
        add_cylinder_mm(bm_cap, (-5.4, float(ky), -102.9), (+5.4, float(ky), -102.9), 0.52, segs=12, bevel_mm=0.14)
    ob_cap = build_mesh_ob("BPG_07b_StorageTrapdoor", bm_cap, col, mats["nitride"], smooth_deg=28.0)

    # 3) Recessed stainless hex bolt boss visible in center-front of bottom plate (authentic AR/UGR-2 lock screw!)
    bm_bolt = bmesh.new()
    add_cylinder_mm(bm_bolt, (0.0, -42.5, -100.5), (0.0, -42.5, -103.1), 4.6, segs=24, bevel_mm=0.45)
    ob_bolt = build_mesh_ob("BPG_07c_HeelBoltBoss", bm_bolt, col, mats["hardware"], smooth_deg=26.0)

    bm_hex = bmesh.new()
    add_cylinder_mm(bm_hex, (0.0, -42.5, -102.5), (0.0, -42.5, -103.3), 2.55, segs=6, bevel_mm=0.10)
    ob_hex = build_mesh_ob("BPG_07d_HeelHexSocket", bm_hex, col, mats["cavity"], smooth_deg=20.0)

    return [ob_rim, ob_cap, ob_bolt, ob_hex]


def build_bpg18m_assembly(col, mats, decal_png):
    objs = []
    objs.append(build_ugr2_top_tenon(col, mats))
    objs.append(build_polymer_core(col, mats))
    objs.append(build_upper_collar_bezel(col, mats))
    objs.append(build_side_elastomer_panels(col, mats))
    objs.append(build_front_antislip_strap(col, mats))
    objs.append(build_rear_backstrap_insert(col, mats))
    objs.extend(build_aluminum_spec_plates_and_decals(col, mats, decal_png))
    objs.extend(build_hardware_fasteners(col, mats))
    objs.extend(build_heel_collar_and_storage_trapdoor(col, mats))
    return objs


# ==============================================================================
# 4. LOAD OLD SM_UGR2_Balanced.bin FOR DIRECT BEFORE-vs-AFTER COMPARISON
# ==============================================================================
def load_old_balanced_bin(col):
    if not OLD_BAL_BIN.exists():
        return None
    with OLD_BAL_BIN.open("rb") as f:
        head = json.loads(f.readline().decode("utf-8"))
        nv, nt = int(head["vertices"]), int(head["triangles"])
        pos = array.array("f")
        pos.fromfile(f, nv * 3)
        tri = array.array("i")
        tri.fromfile(f, nt * 3)
    verts_b = [u2b(pos[i * 3] * 10.0, pos[i * 3 + 1] * 10.0, pos[i * 3 + 2] * 10.0) for i in range(nv)]
    faces = [(tri[i * 3], tri[i * 3 + 1], tri[i * 3 + 2]) for i in range(nt)]
    me = bpy.data.meshes.new("OLD_SM_UGR2_Balanced")
    me.from_pydata(verts_b, [], faces)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    mat_old = make_pbr_mat_r2("M_Legacy_OldBalanced", (0.048, 0.050, 0.054), metallic=0.04, roughness=0.58, grain_scale=900.0, grain_amp=0.008)
    me.materials.append(mat_old)
    ob = bpy.data.objects.new("OLD_SM_UGR2_Balanced", me)
    col.objects.link(ob)
    return ob


# ==============================================================================
# 5. LOAD REAL M4A1 V6.3 & M16A2 V6.3 RECEIVERS + LIVE M16 PLAN A FIX PREVIEW!
# ==============================================================================
def load_rifle_v63_in_grip_space(col, fbx_path, mount_t_cm, mount_s, mats, tag_name, apply_m16_plan_a_fix=False):
    """Import real V6.3 rifle SkeletalMesh, strip factory pistol grip + hands/arms, transform into
    UGR-2 grip-local space (so BPG-18M sits at origin 0,0,0!).
    When `apply_m16_plan_a_fix=True`, deletes M16A2's protruding flared skirt (Z in [0, 15.5] mm, Y in [-45, +0.2] mm)
    and lofts the proposed Plan A C² CNC Receiver-to-UGR2 Tapered Boss flush onto exact UGR-2 Tapered-D!
    """
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path), use_anim=False)
    added = [o for o in bpy.data.objects if o not in before]
    arm = next((o for o in added if o.type == "ARMATURE"), None)
    ob  = max([o for o in added if o.type == "MESH"], key=lambda o: len(o.data.vertices))
    bm_wpn = arm.matrix_world @ arm.data.bones["WPN_root"].matrix_local if (arm and "WPN_root" in arm.data.bones) else Matrix.Identity(4)
    loc_w, rot_w, _ = bm_wpn.decompose()
    wpn_ortho = rot_w.to_matrix().to_4x4()
    wpn_ortho.translation = loc_w
    ob_to_wpn = wpn_ortho.inverted() @ ob.matrix_world
    for o in added:
        if o != ob:
            bpy.data.objects.remove(o, do_unlink=True)
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    col.objects.link(ob)
    ob.name = tag_name

    # Clear armature modifier & transform directly into UGR-2 grip-local space (meters)
    ob.parent = None
    ob.matrix_world = Matrix.Identity(4)
    for mod in list(ob.modifiers):
        ob.modifiers.remove(mod)

    T_mm = np.array(mount_t_cm, dtype=np.float64) * 10.0
    S_arr = np.array(mount_s, dtype=np.float64)
    me = ob.data
    mnames = [m.name if m else "" for m in me.materials]

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Convert every vertex into UGR-2 grip-local mm -> Blender m
    loc_mm = np.zeros((len(bm.verts), 3), dtype=np.float64)
    for vi, v in enumerate(bm.verts):
        pw = ob_to_wpn @ v.co
        p_ue_mm = np.array([pw.x * 1000.0, -pw.y * 1000.0, pw.z * 1000.0])
        p_loc = (p_ue_mm - T_mm) / S_arr
        loc_mm[vi] = p_loc
        v.co = u2b(*p_loc)

    # Identify faces to hide: bare arms, factory pistol grip, and far distant parts (>180 mm away)
    del_faces = set()
    for f in bm.faces:
        mn = mnames[f.material_index] if f.material_index < len(mnames) else ""
        if any(k in mn for k in ("BareSkin", "furniture", "Grip_Default", "FactoryRearGrip", "PistolGrip", "Q191_Seat")):
            # Keep handguard/stock if needed; on M16 slot 9 is factory pistol grip, slot 11 is buttstock
            if "furniture" in mn:
                # Check if face is in pistol grip zone (Z < +1.5 mm and Y > -110 mm)
                zs = [loc_mm[v.index][2] for v in f.verts]
                ys = [loc_mm[v.index][1] for v in f.verts]
                if max(zs) < 1.5 and min(ys) > -115.0:
                    del_faces.add(f)
            else:
                del_faces.add(f)

    # If M16A2 Plan A Fix Preview: remove protruding flared receiver skirt (Z in [-1, 15.8] mm, Y in [-46, +0.2] mm)
    # and seamlessly loft the integrated C² Receiver-to-UGR2 CNC Tapered Boss!
    if apply_m16_plan_a_fix:
        recv_mi = next((i for i, mn in enumerate(mnames) if "receiver" in mn.lower()), -1)
        if recv_mi >= 0:
            for f in bm.faces:
                if f.material_index != recv_mi:
                    continue
                pts = np.array([loc_mm[v.index] for v in f.verts])
                cy = float(pts[:, 1].mean())
                cz = float(pts[:, 2].mean())
                mxz = float(pts[:, 2].max())
                mxy = float(pts[:, 1].max())
                mny = float(pts[:, 1].min())
                # Delete rear flared skirt & overhanging side walls below true receiver floor (Z < +15.8 mm, Y <= +0.5 mm)
                if mxz < 16.2 and mxy <= 0.6 and mny >= -47.0 and cz < 14.5:
                    del_faces.add(f)
                # Also clip rear concave tail flare island extending up to Z=18.2 mm behind Y=-34.0 mm
                elif mxy < -12.0 and mny >= -46.5 and mxz < 18.8:
                    del_faces.add(f)

    if del_faces:
        bmesh.ops.delete(bm, geom=list(del_faces), context="FACES")

    bm.to_mesh(me)
    bm.free()
    me.materials.clear()
    for mn in mnames:
        if "Trig" in mn:
            me.materials.append(mats["hardware"])
        elif "UGR2" in mn:
            me.materials.append(mats["nitride"])
        elif "magazine" in mn.lower():
            me.materials.append(mats["polymer_lite"])
        else:
            me.materials.append(mats["nitride"])
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()

    out_objs = [ob]
    if apply_m16_plan_a_fix:
        # Build the proposed Plan A CNC Integrated Receiver-to-UGR2 Tapered Boss!
        # Bridges seamlessly from M16 true lower receiver floor (Z=+15.8 mm, |X|=12.4 mm, Y=[-41.0, +0.8] mm)
        # smoothly down (C²) onto EXACT UGR-2 Tapered-D (Z=0.00 mm, |X|=9.4->10.4 mm, Y=[-33.6, +0.15] mm)!
        bm_boss = bmesh.new()
        rings_b = []
        # 12 smooth C² stations from Z=-0.3 mm (seated flush into grip top) up to Z=+17.5 mm (locked into receiver)
        z_stations = np.linspace(-0.20, 17.50, 14)
        for z in z_stations:
            # S-curve transition: stays tight to UGR-2 near bottom, sweeps gracefully into receiver underside at top!
            t = smootherstep(0.0, 15.8, z)
            hwr = UGR2_HW_REAR_MM  + (12.45 - UGR2_HW_REAR_MM)  * t
            hwf = UGR2_HW_FRONT_MM + (12.35 - UGR2_HW_FRONT_MM) * t
            yr  = UGR2_Y_REAR_MM   + (-41.20 - UGR2_Y_REAR_MM)  * (t ** 1.25)
            yf  = UGR2_Y_FRONT_MM  + (+1.10  - UGR2_Y_FRONT_MM) * t
            rr  = min(hwr * 0.98, UGR2_R_REAR_MM + 0.8 * t)
            xy_cm = sample_tapered_d_2d(48, hw_rear=hwr * 0.1, hw_front=hwf * 0.1, y_rear=yr * 0.1, y_front=yf * 0.1, r_front=0.075, r_rear=rr * 0.1)
            xy_mm = xy_cm * 10.0
            rings_b.append([(float(x), float(y), float(z)) for x, y in xy_mm])
        add_loft_rings_mm(bm_boss, rings_b, cap_start=True, cap_end=True)
        ob_boss = build_mesh_ob("M16_PlanA_IntegratedUGR2Boss", bm_boss, col, mats["nitride"], smooth_deg=34.0)
        out_objs.append(ob_boss)

    return out_objs


# ==============================================================================
# 6. STUDIO CYCLES CPU RENDERER (ZERO GPU VRAM CONTENTION WITH OPEN UE5 EDITOR!)
# ==============================================================================
def setup_studio_gpu(bg_color=(0.88, 0.90, 0.92), bg_strength=0.38, samples=48, exposure=-0.02, light_scale=1.22):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = exposure

    world = bpy.data.worlds.get("BPGConceptStudioWorld") or bpy.data.worlds.new("BPGConceptStudioWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg  = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (*bg_color, 1.0)
    bg.inputs["Strength"].default_value = bg_strength
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    lcol = ensure_col("StudioLights")
    for o in list(lcol.objects):
        bpy.data.objects.remove(o, do_unlink=True)

    def add_area(name, loc_mm, tgt_mm, energy, sx_m, sy_m, col_rgb=(1.0, 1.0, 1.0)):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy * light_scale
        ld.shape = "RECTANGLE"
        ld.size = sx_m
        ld.size_y = sy_m
        ld.color = col_rgb
        lo = bpy.data.objects.new(name, ld)
        lcol.objects.link(lo)
        lo.location = u2b(*loc_mm)
        lo.rotation_euler = (u2b(*tgt_mm) - lo.location).to_track_quat("-Z", "Y").to_euler()
        return lo

    tgt = (0.0, -30.0, -50.0)
    add_area("KeyPort",   ( 380,  220,  180), tgt, 9.2,  0.34, 0.34, (1.00, 0.99, 0.96))
    add_area("KeyStbd",   (-360, -260,  160), tgt, 7.2,  0.34, 0.34, (0.95, 0.98, 1.00))
    add_area("RimTop",    (  40, -300,  280), tgt, 11.2, 0.16, 0.48, (1.00, 1.00, 1.00))
    add_area("FillLow",   ( 240,  220, -280), tgt, 3.6,  0.40, 0.30, (0.92, 0.95, 1.00))
    add_area("FrontGraz", (  40,  340,  -20), tgt, 4.4,  0.24, 0.36, (0.98, 0.99, 1.00))
    return scene


def render_cam(scene, name, loc_mm, tgt_mm, res=(1400, 1080), lens=68.0, ortho_scale=None,
               transparent=False, up_axis="Y"):
    cd = bpy.data.cameras.new(name)
    if ortho_scale is not None:
        cd.type = "ORTHO"
        cd.ortho_scale = ortho_scale
    else:
        cd.type = "PERSP"
        cd.lens = lens
    cd.clip_start = 0.005
    cd.clip_end = 10.0
    cam = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(cam)
    cam.location = u2b(*loc_mm)
    direction = u2b(*tgt_mm) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", up_axis).to_euler()
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.film_transparent = transparent
    out_p = RENDER_DIR / f"{name}.png"
    scene.render.filepath = str(out_p)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam, do_unlink=True)
    bpy.data.cameras.remove(cd)
    print(f"  RENDERED {out_p.name} ({res[0]}x{res[1]})", flush=True)
    return out_p


def main():
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_bpg_materials()
    decal_png = generate_bpg_nameplate_decal(DECAL_DIR / "decal_bpg18m_nameplate_r1.png")

    col_new = ensure_col("BPG18M_ConceptR1")
    objs_new = build_bpg18m_assembly(col_new, mats, decal_png)

    # Audit exact bounds, top-deck cross-section match, and manifold integrity
    deps = bpy.context.evaluated_depsgraph_get()
    all_pts = []
    top_pts = []
    total_tris = 0
    for o in objs_new:
        eo = o.evaluated_get(deps)
        me = eo.to_mesh()
        me.calc_loop_triangles()
        total_tris += len(me.loop_triangles)
        for v in me.vertices:
            co = eo.matrix_world @ v.co
            p_mm = (co.x * 1000.0, -co.y * 1000.0, co.z * 1000.0)
            all_pts.append(p_mm)
            if o.name == "BPG_01_PolymerCore" and abs(p_mm[2]) < 0.05:
                top_pts.append(p_mm)
        eo.to_mesh_clear()

    pts_np = np.array(all_pts)
    top_np = np.array(top_pts)
    bmin = pts_np.min(0).round(2).tolist()
    bmax = pts_np.max(0).round(2).tolist()
    top_x_max = round(float(np.abs(top_np[:, 0]).max()), 2)
    top_y_min = round(float(top_np[:, 1].min()), 2)
    top_y_max = round(float(top_np[:, 1].max()), 2)
    web_w  = round(2.0 * surface_x_at_yz(-20.0, -18.0), 1)
    palm_w = round(2.0 * surface_x_at_yz(-34.0, -60.0), 1)

    print(
        f"BPG18M_CONCEPT_R1_BUILT: objs={len(objs_new)} tris={total_tris:,} "
        f"bounds_mm={bmin}..{bmax} TOP_DECK(X_half={top_x_max}mm Y=[{top_y_min},{top_y_max}]mm) "
        f"web_w={web_w}mm palm_w={palm_w}mm",
        flush=True,
    )

    # Save clean Master .blend on F: drive
    blend_out = PROD_DIR / "BalancedRearGrip_ConceptR1.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
    print(f"SAVED_CONCEPT_R1_BLEND: {blend_out}", flush=True)

    meta = {
        "designation": "BPG-18M",
        "objs": len(objs_new),
        "tris": int(total_tris),
        "min_mm": bmin,
        "max_mm": bmax,
        "top_x_half_mm": top_x_max,
        "top_y_min_mm": top_y_min,
        "top_y_max_mm": top_y_max,
        "web_width_mm": web_w,
        "palm_width_mm": palm_w,
        "ugr2_spec": {
            "hw_front_mm": UGR2_HW_FRONT_MM,
            "hw_rear_mm": UGR2_HW_REAR_MM,
            "y_rear_mm": UGR2_Y_REAR_MM,
            "y_front_mm": UGR2_Y_FRONT_MM,
            "r_rear_mm": UGR2_R_REAR_MM,
        },
    }
    (PROD_DIR / "concept_r1_meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    # --------------------------------------------------------------------------
    # STUDIO RENDER SUITE (CPU 24-THREAD + OIDN, ZERO GPU CONTENTION)
    # --------------------------------------------------------------------------
    scene = setup_studio_gpu(bg_color=(0.88, 0.90, 0.92), bg_strength=0.40, samples=48, exposure=-0.02, light_scale=1.24)
    ctr_full = (0.0, -32.0, -50.0)

    # 1) Hero 3/4 Port-Front & Starboard-Rear
    render_cam(scene, "01_hero_port_34",     ( 245,  175,  -15), ctr_full, res=(1200, 960), lens=66.0, transparent=True)
    render_cam(scene, "02_hero_stbd_rear34", (-240, -245,  -10), ctr_full, res=(1200, 960), lens=66.0, transparent=True)

    # 2) Exact Orthographic 4-Views + Top-Down UGR-2 Cut-Face Ortho!
    render_cam(scene, "03_ortho_port",  ( 280, -32.0, -50.0), ctr_full, res=(860, 960), ortho_scale=0.142, transparent=True)
    render_cam(scene, "04_ortho_stbd",  (-280, -32.0, -50.0), ctr_full, res=(860, 960), ortho_scale=0.142, transparent=True)
    render_cam(scene, "05_ortho_front", (   0,  260.0, -50.0), ctr_full, res=(540, 960), ortho_scale=0.142, transparent=True)
    render_cam(scene, "06_ortho_rear",  (   0, -320.0, -50.0), ctr_full, res=(540, 960), ortho_scale=0.142, transparent=True)
    # Top-Down isometric/ortho view showcasing exact UGR-2 Tapered-D flat cut-face & recessed tenon!
    render_cam(scene, "06b_top_ugr2_cutface", ( 85,  55,  155), (0.0, -17.0, -4.0), res=(820, 740), lens=78.0, transparent=True)

    # 3) Dark Studio Precision Macro Closeups (4 Macros)
    setup_studio_gpu(bg_color=(0.07, 0.08, 0.10), bg_strength=0.34, samples=56, exposure=+0.08, light_scale=1.28)
    render_cam(scene, "07_macro_ugr2_bridge", ( 98,   34,    6), (0.0, -15.0,  -9.0), res=(960, 720), lens=80.0)
    render_cam(scene, "08_macro_side_panel",  (118,   12,  -48), (0.0, -31.0, -56.0), res=(960, 720), lens=78.0)
    render_cam(scene, "09_macro_front_ribs",  ( 84,   98,  -54), (0.0,  -9.0, -60.0), res=(960, 720), lens=78.0)
    # Macro D: Flared Heel + Hinged Waterproof Trapdoor + Internal Grip-Bolt Boss (with soft under-light)
    lcol = ensure_col("StudioLights")
    ld_u = bpy.data.lights.new("FillUnderHeel", type="AREA")
    ld_u.energy = 5.4
    ld_u.shape = "RECTANGLE"
    ld_u.size = 0.24
    ld_u.size_y = 0.24
    ld_u.color = (1.00, 0.99, 0.97)
    lo_u = bpy.data.objects.new("FillUnderHeel", ld_u)
    lcol.objects.link(lo_u)
    lo_u.location = u2b(120, -120, -240)
    lo_u.rotation_euler = (u2b(0, -42, -100) - lo_u.location).to_track_quat("-Z", "Y").to_euler()
    render_cam(scene, "10_macro_heel_trapdoor", ( 76, -102, -182), (0.0, -42.0, -98.0), res=(960, 720), lens=72.0)
    bpy.data.objects.remove(lo_u, do_unlink=True)
    bpy.data.lights.remove(ld_u)

    # 4) BEFORE (Old Lumpy SM_UGR2_Balanced) Side-by-Side
    setup_studio_gpu(bg_color=(0.88, 0.90, 0.92), bg_strength=0.40, samples=40, exposure=-0.02, light_scale=1.24)
    col_old = ensure_col("OLD_Balanced_Ref")
    ob_old = load_old_balanced_bin(col_old)
    if ob_old:
        for o in objs_new:
            o.hide_render = True
        render_cam(scene, "11_before_old_balanced", (245, 175, -15), (0.0, -32.0, -44.0), res=(960, 860), lens=66.0, transparent=True)
        ob_old.hide_render = True
        for o in objs_new:
            o.hide_render = False

    # 5) Exploded 7-Part Mechanical Assembly View
    offsets_mm = {
        "BPG_00_UGR2_HiddenTenon":    (  0.0,   0.0, +18.0),
        "BPG_01_PolymerCore":         (  0.0,   0.0,   0.0),
        "BPG_01b_StructuralBezel":    (  0.0,   0.0,   0.0),
        "BPG_02_SideElastomerPanels": (  0.0,   0.0,   0.0),
        "BPG_03_FrontAntiSlipStrap":  (  0.0, +24.0,  -4.0),
        "BPG_04_RearBackstrapInsert": (  0.0, -26.0,  +2.0),
        "BPG_05_AluminumSpecPlates":  (  0.0,   0.0,   0.0),
        "BPG_05a_BadgeDarkBed":       (  0.0,   0.0,   0.0),
        "BPG_05b_Decal_Port":         (  0.0,   0.0,   0.0),
        "BPG_05b_Decal_Stbd":         (  0.0,   0.0,   0.0),
        "BPG_07a_FlaredHeelCollar":   (  0.0,  -2.0, -14.0),
        "BPG_07b_StorageTrapdoor":    (  0.0,  -4.0, -28.0),
        "BPG_07c_HeelBoltBoss":       (  0.0,  -4.0, -34.0),
        "BPG_07d_HeelHexSocket":      (  0.0,  -4.0, -34.0),
    }
    saved_locs = {}
    for o in objs_new:
        saved_locs[o.name] = o.location.copy()
        if o.name in offsets_mm:
            o.location = u2b(*offsets_mm[o.name])
    render_cam(scene, "12_exploded_assembly", (335, 215, -18), (0.0, -32.0, -52.0), res=(1200, 960), lens=62.0, transparent=True)
    for o in objs_new:
        o.location = saved_locs[o.name]

    # 6) Real Rifle UGR-2 Fit Renders:
    #    (a) M4A1 V6.3 x BPG-18M (0.00 mm flush UGR-2 seam)
    #    (b) M16A2 V6.3 CURRENT BUG (Before) x BPG-18M (shows +10.94 mm protruding flared skirt!)
    #    (c) M16A2 V6.3 PROPOSED PLAN A FIX (After) x BPG-18M (shows flush CNC receiver boss!)
    setup_studio_gpu(bg_color=(0.07, 0.08, 0.10), bg_strength=0.38, samples=48, exposure=+0.06, light_scale=1.55)

    # (a) M4A1 V6.3 Real Mount
    col_m4 = ensure_col("M4A1_V63_Context")
    m4_objs = load_rifle_v63_in_grip_space(col_m4, M4_V63_FBX, (0.0, 2.41, 2.10), (1.00, 0.94, 1.00), mats, "M4A1_V63_Host", apply_m16_plan_a_fix=False)
    render_cam(scene, "13_mounted_m4a1_ugr2", (248, 86, -12), (0.0, 2.0, -30.0), res=(1200, 900), lens=68.0)
    for o in m4_objs:
        o.hide_render = True

    # (b) M16A2 V6.3 BEFORE (Current Bug)
    col_m16_before = ensure_col("M16A2_Before_Context")
    m16_b_objs = load_rifle_v63_in_grip_space(col_m16_before, M16_V63_FBX, (0.0, 2.98, 1.65), (1.00, 1.00, 1.00), mats, "M16A2_Before_Host", apply_m16_plan_a_fix=False)
    render_cam(scene, "14a_m16_before_side", (240, 10, -14), (0.0, -4.0, -18.0), res=(960, 760), lens=72.0)
    render_cam(scene, "14b_m16_before_r34",  (175, -135, 16), (0.0, -14.0, -8.0), res=(960, 760), lens=72.0)
    for o in m16_b_objs:
        o.hide_render = True

    # (c) M16A2 V6.3 AFTER (Proposed Plan A Fix!)
    col_m16_after = ensure_col("M16A2_PlanA_Context")
    m16_a_objs = load_rifle_v63_in_grip_space(col_m16_after, M16_V63_FBX, (0.0, 2.98, 1.65), (1.00, 1.00, 1.00), mats, "M16A2_PlanA_Host", apply_m16_plan_a_fix=True)
    render_cam(scene, "15a_m16_plana_side", (240, 10, -14), (0.0, -4.0, -18.0), res=(960, 760), lens=72.0)
    render_cam(scene, "15b_m16_plana_r34",  (175, -135, 16), (0.0, -14.0, -8.0), res=(960, 760), lens=72.0)

    print(f"BPG18M_CONCEPT_R1_ALL_RENDERS_DONE total={time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
