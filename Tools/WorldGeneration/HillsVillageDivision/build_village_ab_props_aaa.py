"""Blender 5.1 3A Sculptural Nanite Builder for Village A+B Upgrade (9 Meshes):

Part A — Last Remaining Legacy Outdoor Props Upgraded to 3A Nanite (+0 MB VRAM):
  1. SM_VDV2_RoadLampPost        - Unified 3A Normandy streetlamp post (replaces 5 kitbashed primitives in AVillageRoadLamp!)
                                   Exact lantern bail fork at UE (+78, +-6.5, 268.5) gripping SM_Props_Lantern_02A cap at (+78, 0, 271)!
  2. SM_Gunshop_WaitingBench_R2  - 3A mortised Normandy street bench (backrest on UE +Y = Blender -Y, seat front UE -Y = Blender +Y!)
  3. SM_Gunshop_ShippingCrate_R3 - 3A heavy lidded timber shipping crate w/ strapped canvas roll, iron hasp & rope handles!
  4. SM_HL_FirewoodStack         - 3A mortised oak rack + 42 individually split quartered/halved firewood logs & kindling!
  5. SM_HL_ChoppingBlock         - 3A 24-flute buttressed oak stump w/ iron hoop, embedded bearded splitting axe & split billets!
  6. SM_HL_LogBench              - 3A hand-adzed split-log Normandy bench on notched saddle trestle legs w/ iron end straps!

Part B — Overhead Skyline & Garrison Storytelling Props:
  7. SM_VDV2_OverheadPennant_5m  - 5.2 m cross-street braided hemp catenary rope + 9 sculpted wind-rippled Normandy pennants!
  8. SM_VDV2_OverheadPennant_8m  - 8.2 m wide-street braided hemp catenary rope + 13 sculpted wind-rippled Normandy pennants!
  9. SM_VDV2_VillageNoticeBoard  - 3A slate-roofed Normandy garrison notice/bounty board w/ 6 curled 3D parchment flyers & wax seals!

NOTE on Blender -> UE handedness (axis_forward='-Y', axis_up='Z'):
  Blender (X, Y, Z) -> UE (X, -Y, Z).
  All asymmetric props explicitly account for Y -> -Y and are validated by UE bbox assertions upon import.
"""
from __future__ import annotations

import math
from pathlib import Path
import random
import sys
import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_village_p2_props_aaa as lib

OUT_FBX = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageAB_R1/FBX")
OUT_FBX.mkdir(parents=True, exist_ok=True)
BLEND_OUT = OUT_FBX.parent / "VillageAB_3A_Props.blend"


def _add_oct_plinth(mb: lib.AAABuilder, cx: float, cy: float, z0: float, z1: float, r_bot: float, r_top: float,
                    mat: str = "Limestone", seed: int = 1):
    """Carved chamfered octagonal Normandy limestone plinth base."""
    bm = mb.bm
    mi = mb.mat_idx[mat]
    rng = random.Random(seed)
    n = 8
    z_rings = [
        (z0, r_bot * 1.03),
        (z0 + (z1 - z0) * 0.20, r_bot),
        (z0 + (z1 - z0) * 0.78, r_top * 1.04),
        (z0 + (z1 - z0) * 0.92, r_top * 1.01),
        (z1, r_top * 0.88),
    ]
    rings = []
    for rz, rad in z_rings:
        ring = []
        for k in range(n):
            a = (k + 0.5) * 2.0 * math.pi / n
            ch = 1.0 + rng.uniform(-0.022, 0.022)
            ring.append(bm.verts.new(Vector((cx + math.cos(a) * rad * ch, cy + math.sin(a) * rad * ch, rz))))
        rings.append(ring)
    for j in range(len(rings) - 1):
        for k in range(n):
            kn = (k + 1) % n
            f = bm.faces.new((rings[j][k], rings[j][kn], rings[j + 1][kn], rings[j + 1][k]))
            f.material_index = mi
            f.smooth = False
    bm.faces.new(rings[0][::-1]).material_index = mi
    bm.faces.new(rings[-1]).material_index = mi


def _add_slate_shingle_slope(mb: lib.AAABuilder, x0: float, x1: float, y_ridge: float, y_eave: float,
                             z_ridge: float, z_eave: float, rows: int = 4, cols: int = 11, seed: int = 77):
    """Overlapping hand-split Normandy roof slate shingles along one pitched slope."""
    rng = random.Random(seed)
    dy = y_eave - y_ridge
    dz = z_eave - z_ridge
    slope_len = math.hypot(dy, dz)
    pitch_x = math.atan2(dz, dy)  # rotation around X
    span_x = x1 - x0
    tile_w = span_x / cols
    tile_h = (slope_len / rows) * 1.18
    for r in range(rows):
        t = (r + 0.52) / rows
        row_off = 0.5 * tile_w if (r % 2 == 1) else 0.0
        for c in range(cols):
            cx = x0 + (c + 0.5) * tile_w + (row_off if c < cols - 1 else 0.0)
            cx = min(x1 - tile_w * 0.42, max(x0 + tile_w * 0.42, cx))
            cy = y_ridge + dy * t
            cz = z_ridge + dz * t + 0.012 + (rows - 1 - r) * 0.004
            # Slight organic tile pitch & yaw jitter
            jit_z = rng.uniform(-0.002, 0.0025)
            jit_r = math.degrees(pitch_x) + rng.uniform(-1.4, 1.4) + (1.8 if dy > 0 else -1.8)
            mb.add_box(
                (cx, cy, cz + jit_z),
                (tile_w * 0.94, tile_h, 0.014),
                rot_deg=(jit_r, rng.uniform(-0.8, 0.8), rng.uniform(-1.0, 1.0)),
                mat="RoofSlate",
                bevel=0.0022,
            )


# =============================================================================
# 1. SM_VDV2_RoadLampPost — Unified 3A Streetlamp Post for AVillageRoadLamp!
#    Contract: Upright at (0,0), Arm along +X to +96 cm at Z=286, Lantern bail at (+78, +-6.5, 268.5)
#    gripping SM_Props_Lantern_02A cap at (+78, 0, 271)!
# =============================================================================
def build_road_lamp_post(coll, mats):
    mb = lib.AAABuilder("SM_VDV2_RoadLampPost", ["OakTimber", "DarkOak", "Limestone", "WroughtIron", "RoofSlate"], mats)

    # Carved octagonal Normandy limestone foot plinth (buries -18cm for uneven curbs, rises to +42cm!)
    _add_oct_plinth(mb, 0.0, 0.0, -0.18, 0.42, 0.175, 0.135, mat="Limestone", seed=11)
    # Forged-iron collar flange anchoring timber post into plinth
    mb.add_box((0.0, 0.0, 0.435), (0.215, 0.215, 0.042), mat="WroughtIron", bevel=0.004)
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.add_box((sx * 0.105, sy * 0.105, 0.435), (0.024, 0.024, 0.024), mat="WroughtIron", bevel=0.003)

    # Hand-hewn chamfered oak upright post (z=0.38..3.08 m, 17.5 x 18.5 cm)
    mb.add_hewn_beam((0.0, 0.0, 0.38), (0.0, 0.0, 3.08), 0.175, 0.185, "OakTimber", segs=14, adze_amp=0.0028, bow_amp=0.002, chamfer=0.014, seed=21)
    # Lower dark weather-stained timber base sleeve & decorative iron collar bands
    for bz in (1.18, 2.02, 2.66):
        mb.add_box((0.0, 0.0, bz), (0.194, 0.204, 0.036), mat="WroughtIron", bevel=0.003)
        for sx in (-1, 1):
            mb.add_box((sx * 0.098, 0.0, bz), (0.016, 0.024, 0.020), mat="WroughtIron", bevel=0.002)

    # Heavy mortised oak cantilever arm along +X (x=-0.22..+0.96, z=2.87 m)
    mb.add_hewn_beam((-0.22, 0.0, 2.87), (0.96, 0.0, 2.87), 0.135, 0.145, "OakTimber", segs=10, adze_amp=0.0022, bow_amp=0.001, chamfer=0.012, seed=31)
    # Carved finial drop at outer arm end (+0.95) & rear tail chamfer block (-0.21)
    mb.add_box((0.95, 0.0, 2.86), (0.045, 0.115, 0.125), mat="DarkOak", bevel=0.008)
    mb.add_box((-0.21, 0.0, 2.87), (0.045, 0.118, 0.128), mat="DarkOak", bevel=0.008)

    # Mortised angled oak knee-brace ((0.03,0,2.18) -> (0.63,0,2.83)) + dark oak dowels
    mb.add_hewn_beam((0.03, 0.0, 2.18), (0.63, 0.0, 2.83), 0.100, 0.112, "OakTimber", segs=8, adze_amp=0.002, chamfer=0.010, seed=41)
    for px, pz in ((0.08, 2.28), (0.55, 2.80), (0.0, 2.87)):
        mb.add_cyl((px, -0.105, pz), (px, 0.105, pz), 0.013, 0.013, segs=8, mat="DarkOak")

    # Forged-iron L-gusset straps bolting upright to cantilever arm (both sides)
    for sy in (-1, 1):
        py = sy * 0.096
        mb.add_box((0.0, py, 2.87), (0.28, 0.014, 0.052), mat="WroughtIron", bevel=0.002)
        mb.add_box((0.0, py, 2.75), (0.052, 0.014, 0.26), mat="WroughtIron", bevel=0.002)

    # Decorative wrought-iron S-scroll under-bracket from upright (0.09, 2.48) to arm (0.78, 2.80)
    scroll_pts = []
    for k in range(22):
        t = k / 21.0
        sx = 0.09 + t * 0.69
        sz = 2.46 + t * 0.34 + 0.055 * math.sin(t * 2.0 * math.pi)
        scroll_pts.append(Vector((sx, 0.0, sz)))
    mb.add_rope_tube(scroll_pts, radius=0.010, segs=8, mat="WroughtIron", closed=False)

    # Forged-iron collar & forked lantern bail gripping SM_Props_Lantern_02A cap at EXACT UE (+78, +-6.5, 268.5)!
    mb.add_box((0.78, 0.0, 2.87), (0.068, 0.156, 0.162), mat="WroughtIron", bevel=0.004)
    mb.add_cyl((0.78, 0.0, 2.80), (0.78, 0.0, 2.765), 0.020, 0.016, segs=10, mat="WroughtIron")
    for sy in (-1, 1):
        bail_pts = [
            Vector((0.78, 0.0, 2.785)),
            Vector((0.78, sy * 0.036, 2.765)),
            Vector((0.78, sy * 0.064, 2.728)),
            Vector((0.78, sy * 0.065, 2.680)),
        ]
        mb.add_rope_tube(bail_pts, radius=0.009, segs=8, mat="WroughtIron", closed=False)
        mb.add_box((0.78, sy * 0.065, 2.685), (0.022, 0.020, 0.022), mat="WroughtIron", bevel=0.002)

    # Beveled dark-slate pyramid rain-cap finial atop upright post (z=3.06..3.20 m)
    mb.add_box((0.0, 0.0, 3.095), (0.255, 0.265, 0.038), mat="RoofSlate", bevel=0.005)
    mb.add_box((0.0, 0.0, 3.135), (0.190, 0.198, 0.042), mat="RoofSlate", bevel=0.006)
    mb.add_cyl((0.0, 0.0, 3.155), (0.0, 0.0, 3.205), 0.022, 0.006, segs=8, mat="WroughtIron")

    return mb.finalize_object(coll, mud_height_cm=28.0)


# =============================================================================
# 2. SM_Gunshop_WaitingBench_R2 — 3A Mortised Normandy Street Bench
#    Exact UE contract: X in [-80..+80], Y in [-22.5..+28.0] (UE +Y = BACKREST, UE -Y = SEAT FRONT!)
#    In Blender (axis_forward='-Y'): BACKREST at Blender -Y (-0.17..-0.275), SEAT FRONT at Blender +Y (+0.215)!
# =============================================================================
def build_waiting_bench(coll, mats):
    mb = lib.AAABuilder("SM_Gunshop_WaitingBench_R2", ["OakTimber", "SawnOak", "DarkOak", "WroughtIron"], mats)

    # 3 heavy trestle frame assemblies (left x=-0.68, center x=0.0, right x=+0.68)
    for lx in (-0.68, 0.0, 0.68):
        # Front leg (Blender +Y = UE -Y front!)
        mb.add_hewn_beam((lx, 0.175, -0.025), (lx, 0.155, 0.445), 0.068, 0.068, "DarkOak", segs=6, adze_amp=0.0018, chamfer=0.007, seed=101 + int(lx * 20))
        # Rear leg continuing seamlessly upward into slightly reclined backrest stile (Blender -Y = UE +Y back!)
        mb.add_hewn_beam((lx, -0.175, -0.025), (lx, -0.165, 0.445), 0.068, 0.068, "DarkOak", segs=6, adze_amp=0.0018, chamfer=0.007, seed=111 + int(lx * 20))
        mb.add_hewn_beam((lx, -0.165, 0.425), (lx, -0.255, 0.875), 0.064, 0.056, "DarkOak", segs=7, adze_amp=0.0018, chamfer=0.007, seed=121 + int(lx * 20))
        # Side seat bearer rail + lower H-stretcher
        mb.add_hewn_beam((lx, -0.175, 0.410), (lx, 0.180, 0.410), 0.056, 0.068, "OakTimber", segs=5, chamfer=0.006, seed=131 + int(lx * 20))
        mb.add_hewn_beam((lx, -0.165, 0.145), (lx, 0.165, 0.145), 0.044, 0.052, "DarkOak", segs=5, chamfer=0.005, seed=141 + int(lx * 20))
        # Forged iron L-strap bracing seat/back junction
        mb.add_box((lx, -0.168, 0.445), (0.076, 0.078, 0.040), mat="WroughtIron", bevel=0.003)

    # Full-length longitudinal under-seat apron & lower foot stretcher
    mb.add_hewn_beam((-0.72, 0.145, 0.395), (0.72, 0.145, 0.395), 0.036, 0.064, "DarkOak", segs=9, chamfer=0.005, seed=151)
    mb.add_hewn_beam((-0.72, -0.145, 0.395), (0.72, -0.145, 0.395), 0.036, 0.064, "DarkOak", segs=9, chamfer=0.005, seed=152)
    mb.add_hewn_beam((-0.70, 0.0, 0.145), (0.70, 0.0, 0.145), 0.044, 0.050, "DarkOak", segs=9, chamfer=0.005, seed=153)

    # 3 wide chamfered adze-planed oak seat planks (z=0.455 m, subtle ergonomic 1.5cm gaps!)
    for idx, sy in enumerate((0.155, 0.015, -0.120)):
        mb.add_hewn_beam((-0.795, sy, 0.455), (0.795, sy, 0.455), 0.122, 0.036, "SawnOak", segs=12, adze_amp=0.0014, bow_amp=0.001, chamfer=0.007, seed=160 + idx)
        for lx in (-0.68, 0.0, 0.68):
            mb.add_box((lx, sy, 0.474), (0.020, 0.020, 0.008), mat="WroughtIron", bevel=0.002)

    # 2 sculpted reclined backrest planks (Blender -Y = UE +Y!) + carved top crest rail
    for idx, (by, bz, bh) in enumerate(((-0.188, 0.605, 0.105), (-0.218, 0.770, 0.125))):
        mb.add_hewn_beam((-0.785, by, bz), (0.785, by, bz), 0.030, bh, "OakTimber", segs=12, adze_amp=0.0016, chamfer=0.006, seed=170 + idx)
        for lx in (-0.68, 0.0, 0.68):
            mb.add_box((lx, by + 0.016, bz), (0.022, 0.010, 0.022), mat="WroughtIron", bevel=0.002)

    # Curved carved oak armrests at both ends (x=-0.70, +0.70) supported by turned front posts
    for sx in (-1, 1):
        ax = sx * 0.70
        mb.add_hewn_beam((ax, 0.165, 0.455), (ax, 0.165, 0.635), 0.054, 0.054, "DarkOak", segs=5, chamfer=0.007, seed=180 + sx)
        mb.add_hewn_beam((ax, -0.205, 0.635), (ax, 0.210, 0.635), 0.068, 0.038, "OakTimber", segs=6, adze_amp=0.0014, chamfer=0.008, seed=185 + sx)

    # Forged iron corner straps on bench feet
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.add_box((sx * 0.68, sy * 0.172, 0.045), (0.076, 0.076, 0.030), mat="WroughtIron", bevel=0.0025)

    return mb.finalize_object(coll, mud_height_cm=22.0)


# =============================================================================
# 3. SM_Gunshop_ShippingCrate_R3 — 3A Heavy Lidded Normandy Shipping Crate + Strapped Canvas Roll
#    Exact UE contract: X in [-71.5..+71.5], Y in [-27.5..+28.0], Z in [-2.0..+93.5 cm]
# =============================================================================
def build_shipping_crate(coll, mats):
    mb = lib.AAABuilder("SM_Gunshop_ShippingCrate_R3", ["OakTimber", "SawnOak", "DarkOak", "WroughtIron", "CanvasTarp", "RopeHemp"], mats)

    X0, X1 = -0.695, 0.695
    Y0, Y1 = -0.265, 0.265
    Z0, Z1 = -0.020, 0.740

    # Bottom heavy skids (lift crate off damp mud, exact Z0=-0.020)
    for sx in (-0.56, 0.0, 0.56):
        mb.add_hewn_beam((sx, Y0 + 0.01, 0.018), (sx, Y1 - 0.01, 0.018), 0.078, 0.076, "DarkOak", segs=5, chamfer=0.007, seed=200 + int(sx * 20))

    # Recessed dark core box (zero see-through gaps!)
    mb.add_box((0.0, 0.0, 0.395), (1.30, 0.45, 0.63), mat="DarkOak", bevel=0.005)

    # 6 vertical framing stiles (4 corners + 2 mid)
    for px in (X0 + 0.035, 0.0, X1 - 0.035):
        for py in (Y0 + 0.032, Y1 - 0.032):
            mb.add_hewn_beam((px, py, 0.045), (px, py, Z1 - 0.02), 0.062, 0.062, "DarkOak", segs=7, chamfer=0.007, seed=210 + int((px + py) * 40))

    # 5 horizontal beveled side planks on front/back + flush cross-battens
    for sy in (-1, 1):
        py_s = sy * (0.265 - 0.014)
        for bi in range(5):
            bz = 0.115 + bi * 0.132
            mb.add_hewn_beam((X0 + 0.012, py_s, bz), (X1 - 0.012, py_s, bz), 0.026, 0.120, "SawnOak", segs=10, adze_amp=0.0018, chamfer=0.005, seed=220 + sy * 10 + bi)
        # Flush diagonal timber braces inside each bay
        mb.add_hewn_beam((X0 + 0.09, sy * 0.258, 0.14), (-0.08, sy * 0.258, 0.63), 0.046, 0.018, "OakTimber", segs=6, chamfer=0.004, seed=240 + sy)
        mb.add_hewn_beam((0.08, sy * 0.258, 0.63), (X1 - 0.09, sy * 0.258, 0.14), 0.046, 0.018, "OakTimber", segs=6, chamfer=0.004, seed=245 + sy)

    # 5 horizontal end planks + braided rope carry handles
    for sx in (-1, 1):
        px_s = sx * (0.695 - 0.014)
        for bi in range(5):
            bz = 0.115 + bi * 0.132
            mb.add_hewn_beam((px_s, Y0 + 0.012, bz), (px_s, Y1 - 0.012, bz), 0.026, 0.120, "SawnOak", segs=6, adze_amp=0.0018, chamfer=0.005, seed=250 + sx * 10 + bi)
        h_pts = [
            Vector((sx * 0.698, -0.095, 0.49)),
            Vector((sx * 0.720, -0.055, 0.44)),
            Vector((sx * 0.722,  0.055, 0.44)),
            Vector((sx * 0.698,  0.095, 0.49)),
        ]
        mb.add_rope_tube(h_pts, radius=0.0105, segs=8, mat="RopeHemp", closed=False)
        for hy in (-0.095, 0.095):
            mb.add_box((sx * 0.696, hy, 0.49), (0.018, 0.028, 0.028), mat="WroughtIron", bevel=0.002)

    # Heavy overhanging 5-plank beveled hinged crate lid (z=0.73..0.775 m)
    for di in range(5):
        dy = -0.212 + di * 0.106
        mb.add_hewn_beam((X0 - 0.015, dy, 0.752), (X1 + 0.015, dy, 0.752), 0.098, 0.036, "OakTimber", segs=10, adze_amp=0.0016, chamfer=0.005, seed=270 + di)

    # Forged-iron corner straps, top lid hinge straps & front double padlock hasps!
    for sx in (-1, 1):
        for sy in (-1, 1):
            for bz in (0.105, 0.685):
                mb.add_box((sx * 0.692, sy * 0.264, bz), (0.056, 0.056, 0.048), mat="WroughtIron", bevel=0.003)
    for hx in (-0.42, 0.42):
        # Lid iron hinge/strap wrapping over top & down front/back
        mb.add_box((hx, 0.0, 0.774), (0.050, 0.565, 0.014), mat="WroughtIron", bevel=0.002)
        mb.add_box((hx, 0.272, 0.690), (0.046, 0.018, 0.175), mat="WroughtIron", bevel=0.002)
        mb.add_box((hx, -0.272, 0.690), (0.046, 0.018, 0.175), mat="WroughtIron", bevel=0.002)
        # Staple loop & padlock clasp on front (+Y Blender -> -Y UE)
        mb.add_box((hx, 0.278, 0.625), (0.028, 0.022, 0.036), mat="WroughtIron", bevel=0.003)

    # Rolled waxed-canvas shelter tarp strapped neatly on top of the lid (z=0.77..0.935 m, matching 94cm height contract!)
    bm = mb.bm
    mi_cnv = mb.mat_idx["CanvasTarp"]
    roll_n, roll_s = 18, 14
    r_rings = []
    for s in range(roll_s + 1):
        t = s / roll_s
        rx = -0.52 + t * 1.04
        sag = -0.006 * math.sin(t * math.pi)
        bulge = 1.0 + 0.07 * math.sin(t * 3.0 * math.pi)
        ring = []
        for k in range(roll_n):
            a = 2.0 * math.pi * k / roll_n
            # Slightly flattened bottom where roll rests on wooden lid (z=0.77)
            ry = 0.01 + 0.095 * bulge * math.cos(a)
            rz = 0.850 + 0.082 * bulge * math.sin(a) + sag
            rz = max(0.768, rz)
            ring.append(bm.verts.new(Vector((rx, ry, rz))))
        r_rings.append(ring)
    for s in range(roll_s):
        for k in range(roll_n):
            kn = (k + 1) % roll_n
            f = bm.faces.new((r_rings[s][k], r_rings[s][kn], r_rings[s + 1][kn], r_rings[s + 1][k]))
            f.material_index = mi_cnv
            f.smooth = True
    bm.faces.new(r_rings[0][::-1]).material_index = mi_cnv
    bm.faces.new(r_rings[-1]).material_index = mi_cnv
    # 2 braided hemp tie ropes cinching the rolled tarp to the crate lid
    for tx in (-0.30, 0.30):
        t_pts = []
        for k in range(20):
            a = 2.0 * math.pi * k / 20
            ry = 0.01 + 0.104 * math.cos(a)
            rz = max(0.768, 0.850 + 0.089 * math.sin(a))
            t_pts.append(Vector((tx, ry, rz)))
        mb.add_rope_tube(t_pts, radius=0.009, segs=8, mat="RopeHemp", closed=True)

    return mb.finalize_object(coll, mud_height_cm=24.0)


# =============================================================================
# 4. SM_HL_FirewoodStack — 3A Mortised Timber Rack + 42 Individually Split Oak Logs
#    Exact UE contract: X in [-27..+27], Y in [-68..+68], Z in [-7..+83 cm]
# =============================================================================
def build_firewood_stack(coll, mats):
    mb = lib.AAABuilder("SM_HL_FirewoodStack", ["OakTimber", "SawnOak", "DarkOak", "WroughtIron", "RopeHemp"], mats)
    rng = random.Random(303)

    # Bottom raised timber ground runners (run along Y from -0.66 to +0.66, bury to -0.065!)
    for rx in (-0.175, 0.175):
        mb.add_hewn_beam((rx, -0.66, 0.00), (rx, 0.66, 0.00), 0.072, 0.130, "DarkOak", segs=10, adze_amp=0.0025, chamfer=0.008, seed=310 + int(rx * 20))

    # Left & Right A-frame upright oak end stakes (at Y=-0.64 and Y=+0.64, rising to Z=0.81!)
    for sy in (-1, 1):
        py = sy * 0.635
        for sx in (-1, 1):
            px = sx * 0.175
            mb.add_hewn_beam((px, py, -0.065), (px * 1.08, py, 0.815), 0.062, 0.062, "OakTimber", segs=8, adze_amp=0.0025, chamfer=0.008, seed=320 + sy * 5 + sx)
        # Cross-tie bar & diagonal kick-brace locking the end frame
        mb.add_hewn_beam((-0.20, py, 0.42), (0.20, py, 0.42), 0.042, 0.056, "DarkOak", segs=5, chamfer=0.005, seed=330 + sy)
        mb.add_hewn_beam((-0.20, py, 0.74), (0.20, py, 0.74), 0.040, 0.052, "DarkOak", segs=5, chamfer=0.005, seed=335 + sy)
        mb.add_box((0.18, py, 0.74), (0.032, 0.070, 0.032), mat="WroughtIron", bevel=0.003)
        mb.add_box((-0.18, py, 0.74), (0.032, 0.070, 0.032), mat="WroughtIron", bevel=0.003)

    # Helper: sculpted split-oak firewood billet (curved rough bark back + 2 flat bright split heartwood faces!)
    bm = mb.bm
    mi_bark = mb.mat_idx["DarkOak"]
    mi_split = mb.mat_idx["SawnOak"]
    mi_end = mb.mat_idx["OakTimber"]

    def add_split_log(cy: float, cz: float, length: float, rad: float, angle_deg: float, half_log: bool = False):
        x0, x1 = -length * 0.5 + rng.uniform(-0.025, 0.025), length * 0.5 + rng.uniform(-0.025, 0.025)
        ang0 = math.radians(angle_deg)
        # Cross-section profile in (Y, Z): wedge (quarter-split ~105 deg) or half-split (~170 deg)
        arc_span = math.radians(165.0 if half_log else 108.0)
        n_arc = 5
        prof = [(0.0, 0.0)] if not half_log else []
        for k in range(n_arc + 1):
            a = ang0 + (k / n_arc - 0.5) * arc_span
            r_j = rad * (1.0 + rng.uniform(-0.08, 0.08))
            prof.append((math.cos(a) * r_j, math.sin(a) * r_j))
        # Center profile around its own centroid
        my = sum(p[0] for p in prof) / len(prof)
        mz = sum(p[1] for p in prof) / len(prof)
        prof = [(p[0] - my, p[1] - mz) for p in prof]
        # 3 axial rings along X for slight natural twist/taper
        rings = []
        yaw_jit = math.radians(rng.uniform(-3.5, 3.5))
        for si, xf in enumerate((0.0, 0.5, 1.0)):
            xx = x0 + (x1 - x0) * xf
            tap = 1.0 + (xf - 0.5) * rng.uniform(-0.10, 0.10)
            dy_s = (xf - 0.5) * length * math.sin(yaw_jit)
            ring = []
            for py, pz in prof:
                ring.append(bm.verts.new(Vector((xx, cy + py * tap + dy_s, cz + pz * tap))))
            rings.append(ring)
        np = len(prof)
        for si in range(2):
            for k in range(np):
                kn = (k + 1) % np
                f = bm.faces.new((rings[si][k], rings[si][kn], rings[si + 1][kn], rings[si + 1][k]))
                # Flat split faces (incident to vertex 0 on quarter log, or closing chord on half log) get pale SawnOak!
                is_split = (k == 0 or kn == 0) if not half_log else (k == np - 1)
                f.material_index = mi_split if is_split else mi_bark
                f.smooth = not is_split
        bm.faces.new(rings[0][::-1]).material_index = mi_end
        bm.faces.new(rings[-1]).material_index = mi_end

    # Stack 6 staggered organic courses of split oak billets (42 individual logs, Y in [-0.57..+0.57], Z in [0.10..0.77]!)
    row_specs = [
        (0.115, 8, 0.072),
        (0.228, 8, 0.068),
        (0.340, 8, 0.068),
        (0.452, 7, 0.066),
        (0.562, 6, 0.064),
        (0.672, 5, 0.062),
    ]
    for ri, (rz, cnt, rbase) in enumerate(row_specs):
        span_y = 1.08 - ri * 0.04
        for i in range(cnt):
            frac = (i + 0.5) / cnt
            cy = -span_y * 0.5 + frac * span_y + rng.uniform(-0.015, 0.015)
            cz = rz + rng.uniform(-0.010, 0.012)
            rad = rbase * rng.uniform(0.88, 1.15)
            L = rng.uniform(0.45, 0.525)
            add_split_log(cy, cz, L, rad, rng.uniform(0.0, 360.0), half_log=(rng.random() < 0.35))

    return mb.finalize_object(coll, mud_height_cm=22.0)


# =============================================================================
# 5. SM_HL_ChoppingBlock — 3A 24-Flute Oak Stump + Embedded Bearded Splitting Axe + Split Billets
#    Exact UE contract: X in [-49..+45], Y in [-49..+37], Z in [-14..+116 cm]
# =============================================================================
def build_chopping_block(coll, mats):
    mb = lib.AAABuilder("SM_HL_ChoppingBlock", ["OakTimber", "SawnOak", "DarkOak", "WroughtIron", "ToolSteel"], mats)
    bm = mb.bm
    mi_bark = mb.mat_idx["DarkOak"]
    mi_top  = mb.mat_idx["SawnOak"]
    mi_oak  = mb.mat_idx["OakTimber"]
    rng = random.Random(404)

    # 24-flute gnarled buttressed oak chopping stump (z=-0.14..0.67 m, radius ~0.30..0.37 m at root flare)
    n_seg = 24
    z_levels = [-0.14, -0.02, 0.08, 0.22, 0.40, 0.56, 0.655, 0.672]
    rings = []
    flute_phases = [rng.uniform(0, 6.28) for _ in range(4)]
    for zi, rz in enumerate(z_levels):
        t = (rz + 0.14) / 0.812
        flare = 1.24 * ((1.0 - min(1.0, max(0.0, (rz + 0.10) / 0.34))) ** 1.7)
        base_r = 0.285 + 0.015 * math.sin(t * math.pi) + flare * 0.095
        if zi == len(z_levels) - 1:
            base_r *= 0.94  # top chamfer bevel
        ring = []
        for k in range(n_seg):
            a = 2.0 * math.pi * k / n_seg
            # Deep organic root buttresses at bottom + rugged bark flutes up trunk
            root_lobe = (0.048 * max(0.0, math.cos(5.0 * a + 0.4)) + 0.024 * math.sin(3.0 * a - 0.8)) * flare
            bark_ridge = 0.008 * math.sin(12.0 * a + flute_phases[0]) + 0.005 * math.cos(7.0 * a + rz * 6.0)
            rad = base_r + root_lobe + bark_ridge
            # Chop-scarred slightly concave top surface
            z_mod = rz + (rng.uniform(-0.004, 0.005) if zi >= len(z_levels) - 2 else 0.0)
            ring.append(bm.verts.new(Vector((math.cos(a) * rad, math.sin(a) * rad, z_mod))))
        rings.append(ring)

    for j in range(len(rings) - 1):
        is_top_bevel = (j == len(rings) - 2)
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            f = bm.faces.new((rings[j][k], rings[j][kn], rings[j + 1][kn], rings[j + 1][k]))
            f.material_index = mi_oak if is_top_bevel else mi_bark
            f.smooth = not is_top_bevel

    # Concentric top rings with hacked-wood center depression so top face shows crisp end-grain & axe kerf!
    ctr_v = bm.verts.new(Vector((0.0, 0.0, 0.666)))
    mid_ring = [bm.verts.new(Vector((v.co.x * 0.52, v.co.y * 0.52, 0.670 + rng.uniform(-0.003, 0.003)))) for v in rings[-1]]
    for k in range(n_seg):
        kn = (k + 1) % n_seg
        f1 = bm.faces.new((rings[-1][k], rings[-1][kn], mid_ring[kn], mid_ring[k]))
        f1.material_index = mi_top; f1.smooth = False
        f2 = bm.faces.new((mid_ring[k], mid_ring[kn], ctr_v))
        f2.material_index = mi_top; f2.smooth = False
    bm.faces.new(rings[0][::-1]).material_index = mi_bark

    # Heavy riveted wrought-iron anti-split binding hoop clamped around upper stump (z=0.565 m)
    hoop_pts = []
    for k in range(28):
        a = 2.0 * math.pi * k / 28
        hoop_pts.append(Vector((math.cos(a) * 0.300, math.sin(a) * 0.300, 0.565)))
    mb.add_rope_tube(hoop_pts, radius=0.012, segs=6, mat="WroughtIron", closed=True)

    # Embedded Forged-Iron Woodsman's Splitting Axe (bit buried cleanly 3cm into top at Z=0.64..0.76, curved oak handle up to Z=1.15!)
    # Sculpted curved ash/oak axe handle running from eye (0.04, -0.02, 0.72) up-back to (-0.28, -0.10, 1.14)
    axe_pts = []
    for s in range(16):
        t = s / 15.0
        hx = 0.05 - t * 0.36
        hy = -0.01 - t * 0.09 + 0.015 * math.sin(t * math.pi)
        hz = 0.72 + t * 0.43 - 0.028 * math.sin(t * math.pi * 1.15)
        axe_pts.append(Vector((hx, hy, hz)))
    # Build oval sculpted axe handle cross-section along axe_pts
    h_rings = []
    for s, p in enumerate(axe_pts):
        t = s / 15.0
        tang = (axe_pts[min(15, s + 1)] - axe_pts[max(0, s - 1)]).normalized()
        side = tang.cross(Vector((0, 0, 1))).normalized()
        up_h = side.cross(tang).normalized()
        # Swell at palm knob (t->1) and slight taper at neck
        rw = 0.016 + 0.005 * (t ** 2)
        rh = 0.024 + 0.008 * (t ** 3)
        ring = []
        for k in range(10):
            a = 2.0 * math.pi * k / 10
            ring.append(bm.verts.new(p + side * (math.cos(a) * rw) + up_h * (math.sin(a) * rh)))
        h_rings.append(ring)
    for s in range(15):
        for k in range(10):
            kn = (k + 1) % 10
            f = bm.faces.new((h_rings[s][k], h_rings[s][kn], h_rings[s + 1][kn], h_rings[s + 1][k]))
            f.material_index = mi_oak
            f.smooth = True
    bm.faces.new(h_rings[0][::-1]).material_index = mi_top
    bm.faces.new(h_rings[-1]).material_index = mi_top

    # Forged-iron axe head (poll + eye + flared wedge cheeks) + honed bright steel cutting edge buried in stump top!
    mb.add_box((0.06, -0.01, 0.725), (0.095, 0.044, 0.072), rot_deg=(0, 32, 14), mat="WroughtIron", bevel=0.006, segs=2)
    mb.add_box((0.095, 0.00, 0.675), (0.095, 0.024, 0.092), rot_deg=(0, 32, 14), mat="WroughtIron", bevel=0.004)
    # Bright ground ToolSteel bevel edge biting into the wood!
    mb.add_box((0.115, 0.005, 0.650), (0.048, 0.010, 0.098), rot_deg=(0, 32, 14), mat="ToolSteel", bevel=0.002)

    # 3 freshly split oak firewood billets resting/leaning solidly around the stump base (fills [-46..+44, -46..+35] organically!)
    billets = [
        ((-0.34, -0.26, 0.04), (-0.28, -0.18, 0.42), 0.085),
        (( 0.35, -0.20, 0.03), ( 0.28, -0.14, 0.38), 0.080),
        ((-0.26,  0.26, 0.05), ( 0.14,  0.30, 0.05), 0.078),
        (( 0.28,  0.22, 0.05), ( 0.40, -0.05, 0.05), 0.074),
    ]
    for bi, (p0, p1, w) in enumerate(billets):
        mb.add_hewn_beam(p0, p1, w, w * 0.78, "SawnOak" if bi % 2 == 0 else "OakTimber", segs=6, adze_amp=0.003, chamfer=0.012, seed=450 + bi)

    return mb.finalize_object(coll, mud_height_cm=26.0)


# =============================================================================
# 6. SM_HL_LogBench — 3A Hand-Adzed Split-Log Normandy Bench
#    Exact UE contract: X in [-22..+22], Y in [-94..+94], Z in [-5..+46 cm]
# =============================================================================
def build_log_bench(coll, mats):
    mb = lib.AAABuilder("SM_HL_LogBench", ["OakTimber", "SawnOak", "DarkOak", "WroughtIron"], mats)
    bm = mb.bm
    mi_top  = mb.mat_idx["SawnOak"]
    mi_bark = mb.mat_idx["DarkOak"]
    mi_end  = mb.mat_idx["OakTimber"]

    # Sculpted half-round split oak log seat running along Y (-0.935..+0.935 m), flat adzed top at Z=0.458 m!
    segs_y = 18
    n_arc = 11
    rings = []
    for s in range(segs_y + 1):
        t = s / segs_y
        yy = -0.935 + t * 1.870
        bow_x = 0.012 * math.sin(t * math.pi)
        taper = 1.0 + 0.05 * math.cos(t * math.pi)
        hw = 0.210 * taper
        depth = 0.165 * taper
        ring = []
        # Flat adzed top deck (3 points across X for subtle organic hand-planed micro-undulation)
        for ux in (-0.94, 0.0, 0.94):
            ring.append(bm.verts.new(Vector((bow_x + ux * hw, yy, 0.456 + 0.002 * math.sin(t * 7.0 + ux)))))
        # Rounded rough-bark underside semi-ellipse from +hw around bottom to -hw
        for k in range(1, n_arc):
            a = math.pi * k / n_arc  # 0 (+X) -> pi (-X)
            px = math.cos(a) * hw
            pz = -math.sin(a) * depth
            bark_j = 0.0045 * math.sin(a * 9.0 + yy * 5.0)
            ring.append(bm.verts.new(Vector((bow_x + px, yy, 0.448 + pz + bark_j))))
        rings.append(ring)

    np = len(rings[0])
    for s in range(segs_y):
        for k in range(np):
            kn = (k + 1) % np
            f = bm.faces.new((rings[s][k], rings[s][kn], rings[s + 1][kn], rings[s + 1][k]))
            is_top = (k in (0, 1))
            f.material_index = mi_top if is_top else mi_bark
            f.smooth = not is_top
    bm.faces.new(rings[0][::-1]).material_index = mi_end
    bm.faces.new(rings[-1]).material_index = mi_end

    # Twin notched round-log saddle trestle legs (at Y=-0.62 and Y=+0.62, buried down to -0.048!)
    for sy in (-1, 1):
        ly = sy * 0.62
        mb.add_hewn_beam((0.0, ly, -0.048), (0.0, ly, 0.340), 0.365, 0.185, "DarkOak", segs=7, adze_amp=0.004, chamfer=0.032, seed=510 + sy)
        # Tapered oak through-tenon wedges & forged-iron end-check straps
        mb.add_box((0.0, sy * 0.875, 0.375), (0.425, 0.032, 0.165), mat="WroughtIron", bevel=0.003)
        mb.add_cyl((-0.14, ly, 0.43), (-0.14, ly, 0.462), 0.016, 0.014, segs=8, mat="DarkOak")
        mb.add_cyl(( 0.14, ly, 0.43), ( 0.14, ly, 0.462), 0.016, 0.014, segs=8, mat="DarkOak")

    # Longitudinal under-seat oak stretcher locking both saddle legs together
    mb.add_hewn_beam((0.0, -0.68, 0.145), (0.0, 0.68, 0.145), 0.085, 0.090, "OakTimber", segs=10, adze_amp=0.002, chamfer=0.012, seed=525)

    return mb.finalize_object(coll, mud_height_cm=22.0)


# =============================================================================
# 7 & 8. SM_VDV2_OverheadPennant_{5m,8m} — Cross-Street Normandy Overhead Pennant Lines (+0 MB VRAM!)
#    Spans along X ([-span/2 .. +span/2]), anchored at Z=0 at both ends with natural catenary sag!
# =============================================================================
def build_overhead_pennant_line(coll, mats, name: str, span_m: float, sag_m: float, n_flags: int, seed: int, with_masts: bool = False):
    slot_list = ["RopeHemp", "BannerLinen", "CanvasTarp", "WroughtIron"]
    if with_masts:
        slot_list += ["OakTimber", "DarkOak", "Limestone", "RoofSlate"]
    mb = lib.AAABuilder(name, slot_list, mats)
    bm = mb.bm
    rng = random.Random(seed)
    half = span_m * 0.5
    rope_z = 4.42 if with_masts else 0.0

    # Optional self-supporting twin 4.55m chamfered oak banner masts + carved limestone plinths (for wide streets!)
    if with_masts:
        for sx in (-1, 1):
            mx = sx * half
            _add_oct_plinth(mb, mx, 0.0, -0.22, 0.42, 0.175, 0.130, mat="Limestone", seed=seed + sx * 7)
            mb.add_box((mx, 0.0, 0.435), (0.20, 0.20, 0.040), mat="WroughtIron", bevel=0.004)
            mb.add_hewn_beam((mx, 0.0, 0.38), (mx, 0.0, 4.58), 0.155, 0.155, "OakTimber", segs=16, adze_amp=0.0028, bow_amp=0.003, chamfer=0.013, seed=seed + 20 + sx)
            for bz in (1.45, 2.85, 4.38):
                mb.add_box((mx, 0.0, bz), (0.174, 0.174, 0.036), mat="WroughtIron", bevel=0.003)
            # Slate pyramid weather finial cap at z=4.58..4.70 m
            mb.add_box((mx, 0.0, 4.60), (0.23, 0.23, 0.036), mat="RoofSlate", bevel=0.005)
            mb.add_box((mx, 0.0, 4.64), (0.16, 0.16, 0.038), mat="RoofSlate", bevel=0.005)
            mb.add_cyl((mx, 0.0, 4.66), (mx, 0.0, 4.73), 0.018, 0.005, segs=8, mat="WroughtIron")

    # Catenary braided hemp rope spanning [-half .. +half] at height rope_z!
    n_pts = 54
    rope_pts = []
    for k in range(n_pts):
        t = k / (n_pts - 1)
        u = t * 2.0 - 1.0  # -1..+1
        rx = u * (half - (0.08 if with_masts else 0.0))
        rz = rope_z - sag_m * (1.0 - u * u)
        ry = 0.045 * math.sin(t * math.pi)  # gentle breeze bow
        rope_pts.append(Vector((rx, ry, rz)))
    mb.add_rope_tube(rope_pts, radius=0.013, segs=9, mat="RopeHemp", closed=False)

    # Wrought-iron wall-anchor eyebolts at both ends
    for sx in (-1, 1):
        ax = sx * (half - (0.08 if with_masts else 0.0))
        mb.add_box((ax, 0.0, rope_z), (0.035, 0.065, 0.065), mat="WroughtIron", bevel=0.003)
        ring_pts = [Vector((ax - sx * 0.035 + 0.024 * math.cos(a), 0.0, rope_z + 0.024 * math.sin(a))) for a in [2.0 * math.pi * i / 12 for i in range(12)]]
        mb.add_rope_tube(ring_pts, radius=0.007, segs=6, mat="WroughtIron", closed=True)

    # Sculpted double-sided 6mm weathered Normandy linen/canvas swallowtail & triangular pennants!
    eff_half = half - (0.08 if with_masts else 0.0)
    for fi in range(n_flags):
        frac = (fi + 0.5) / n_flags
        # Keep ends clear of walls/masts by 8%
        t = 0.08 + frac * 0.84
        u = t * 2.0 - 1.0
        cx = u * eff_half
        cz_top = rope_z - sag_m * (1.0 - u * u) - 0.008
        cy_top = 0.045 * math.sin(t * math.pi)
        w = rng.uniform(0.24, 0.34)
        h = rng.uniform(0.36, 0.52)
        mat_name = "BannerLinen" if (fi % 3 != 1) else "CanvasTarp"
        mi = mb.mat_idx[mat_name]
        swallow = (fi % 2 == 0)

        # Build double-sided 6mm wind-rippled flag cloth grid (5x7)
        nu, nv = 4, 6
        phase = rng.uniform(0.0, 6.28)
        wind_tilt = rng.uniform(0.05, 0.13)
        th = 0.0055
        fg, bg = [], []
        for j in range(nv + 1):
            vv = j / nv  # 0=top rope, 1=bottom tip
            row_f, row_b = [], []
            # Taper width toward bottom tip (triangular or swallowtail!)
            w_scale = (1.0 - 0.82 * vv) if not swallow else (1.0 - 0.30 * vv)
            for i in range(nu + 1):
                uu = i / nu - 0.5  # -0.5..+0.5
                fx = cx + uu * w * w_scale
                # Swallowtail V-notch at bottom center
                v_notch = (0.14 * (1.0 - abs(uu) * 2.0) * (vv ** 2)) if swallow else 0.0
                fz = cz_top - (vv - v_notch) * h
                ripple = (0.022 * math.sin(vv * 4.5 + phase) + 0.010 * math.cos(uu * 5.0 + vv * 3.0)) * vv
                fy = cy_top + wind_tilt * vv + ripple
                row_f.append(bm.verts.new(Vector((fx, fy + th * 0.5, fz))))
                row_b.append(bm.verts.new(Vector((fx, fy - th * 0.5, fz))))
            fg.append(row_f)
            bg.append(row_b)
        for j in range(nv):
            for i in range(nu):
                f1 = bm.faces.new((fg[j][i], fg[j][i + 1], fg[j + 1][i + 1], fg[j + 1][i]))
                f1.material_index = mi; f1.smooth = True
                f2 = bm.faces.new((bg[j][i], bg[j + 1][i], bg[j + 1][i + 1], bg[j][i + 1]))
                f2.material_index = mi; f2.smooth = True
        # Seal outer edges so cloth is 100% solid watertight
        for i in range(nu):
            bm.faces.new((fg[0][i], bg[0][i], bg[0][i + 1], fg[0][i + 1])).material_index = mi
            bm.faces.new((fg[nv][i + 1], bg[nv][i + 1], bg[nv][i], fg[nv][i])).material_index = mi
        for j in range(nv):
            bm.faces.new((fg[j + 1][0], bg[j + 1][0], bg[j][0], fg[j][0])).material_index = mi
            bm.faces.new((fg[j][nu], bg[j][nu], bg[j + 1][nu], fg[j + 1][nu])).material_index = mi

    return mb.finalize_object(coll, mud_height_cm=26.0 if with_masts else 0.0)


# =============================================================================
# 9. SM_VDV2_VillageNoticeBoard — 3A Slate-Roofed Normandy Garrison Notice & Bounty Board
#    Front faces UE -Y (= Blender +Y!). Back is UE +Y (= Blender -Y).
#    6 sculpted curled 3D parchment flyers mapped cleanly to the 4 quadrants of T_VDV2_NoticePaperAAA_BC!
# =============================================================================
def build_village_notice_board(coll, mats):
    mb = lib.AAABuilder(
        "SM_VDV2_VillageNoticeBoard",
        ["OakTimber", "SawnOak", "DarkOak", "Limestone", "RoofSlate", "WroughtIron", "RopeHemp", "NoticePaper"],
        mats,
    )
    bm = mb.bm
    uv_l = mb.uv_layer
    c_l = mb.custom_uv

    # Twin carved Normandy limestone foot plinths (x=-0.72, +0.72, buried -0.18..+0.34 m)
    for sx in (-1, 1):
        _add_oct_plinth(mb, sx * 0.72, 0.0, -0.18, 0.34, 0.165, 0.125, mat="Limestone", seed=700 + sx)
        # Main vertical chamfered oak posts (z=0.30..2.06 m)
        mb.add_hewn_beam((sx * 0.72, 0.0, 0.30), (sx * 0.72, 0.0, 2.06), 0.135, 0.135, "OakTimber", segs=12, adze_amp=0.0025, chamfer=0.012, seed=710 + sx)
        # Iron foot collar & post-head gusset bands
        mb.add_box((sx * 0.72, 0.0, 0.36), (0.160, 0.160, 0.038), mat="WroughtIron", bevel=0.003)
        mb.add_box((sx * 0.72, 0.0, 1.88), (0.156, 0.156, 0.036), mat="WroughtIron", bevel=0.003)
        # Angled knee braces supporting roof eaves
        mb.add_hewn_beam((sx * 0.72, 0.0, 1.56), (sx * 0.72,  0.22, 1.94), 0.070, 0.075, "DarkOak", segs=5, chamfer=0.007, seed=720 + sx)
        mb.add_hewn_beam((sx * 0.72, 0.0, 1.56), (sx * 0.72, -0.22, 1.94), 0.070, 0.075, "DarkOak", segs=5, chamfer=0.007, seed=725 + sx)

    # Framed notice box housing (x=-0.67..+0.67, z=0.88..1.88 m)
    mb.add_hewn_beam((-0.74, 0.0, 0.89), (0.74, 0.0, 0.89), 0.120, 0.095, "DarkOak", segs=10, chamfer=0.008, seed=730)
    mb.add_hewn_beam((-0.74, 0.0, 1.88), (0.74, 0.0, 1.88), 0.115, 0.095, "DarkOak", segs=10, chamfer=0.008, seed=731)
    # Recessed beveled backing planks (front surface at Blender y = +0.028 m!)
    for bi in range(6):
        bz = 0.995 + bi * 0.158
        mb.add_hewn_beam((-0.66, 0.0, bz), (0.66, 0.0, bz), 0.056, 0.146, "SawnOak", segs=9, adze_amp=0.0016, chamfer=0.005, seed=740 + bi)
    # Small projecting wooden ledger sill at bottom front (+Y Blender -> -Y UE front!)
    mb.add_hewn_beam((-0.70, 0.085, 0.865), (0.70, 0.085, 0.865), 0.135, 0.042, "OakTimber", segs=9, chamfer=0.006, seed=750)
    # Forged-iron decorative frame corner L-brackets
    for sx in (-1, 1):
        for sz in (0.93, 1.84):
            mb.add_box((sx * 0.65, 0.046, sz), (0.095, 0.016, 0.042), mat="WroughtIron", bevel=0.002)
            mb.add_box((sx * 0.65, -0.046, sz), (0.095, 0.016, 0.042), mat="WroughtIron", bevel=0.002)

    # Double-pitched Normandy slate rain hood (ridge at z=2.24, eaves at y=+-0.36, z=1.93 m)
    mb.add_hewn_beam((-0.90, 0.0, 2.20), (0.90, 0.0, 2.20), 0.090, 0.105, "DarkOak", segs=10, chamfer=0.008, seed=760)
    for rx in (-0.84, -0.42, 0.0, 0.42, 0.84):
        mb.add_hewn_beam((rx, 0.0, 2.20), (rx,  0.34, 1.94), 0.058, 0.068, "DarkOak", segs=5, chamfer=0.005, seed=765 + int(rx * 10))
        mb.add_hewn_beam((rx, 0.0, 2.20), (rx, -0.34, 1.94), 0.058, 0.068, "DarkOak", segs=5, chamfer=0.005, seed=770 + int(rx * 10))
    _add_slate_shingle_slope(mb, -0.88, 0.88, 0.0,  0.36, 2.23, 1.93, rows=4, cols=11, seed=780)
    _add_slate_shingle_slope(mb, -0.88, 0.88, 0.0, -0.36, 2.23, 1.93, rows=4, cols=11, seed=781)
    # Dark slate ridge cap tiles
    for ci in range(7):
        cx = -0.78 + ci * 0.26
        mb.add_box((cx, 0.0, 2.265), (0.24, 0.115, 0.036), mat="RoofSlate", bevel=0.006)

    # 6 Layered Curled 3D Parchment Flyers pinned to the FRONT face (Blender y=+0.034..+0.044 m -> UE front -Y!)
    # UV Quadrants (u0, v0, u1, v1) on our 2x2 Notice Parchment Sheet (v=1 top in Blender UV!):
    #   Q0 Top-Left (Map):    (0.02, 0.52, 0.48, 0.98)
    #   Q1 Top-Right (Bounty):(0.52, 0.52, 0.98, 0.98)
    #   Q2 Bot-Left (Ledger): (0.02, 0.02, 0.48, 0.48)
    #   Q3 Bot-Right (Notice):(0.52, 0.02, 0.98, 0.48)
    quads = [
        (0.02, 0.52, 0.48, 0.98),
        (0.52, 0.52, 0.98, 0.98),
        (0.02, 0.02, 0.48, 0.48),
        (0.52, 0.02, 0.98, 0.48),
    ]
    flyers = [
        # (cx, cz, w, h, roll_deg, y_layer, quad_idx, curl_amp)
        (-0.37, 1.54, 0.34, 0.40,  3.5, 0.034, 0, 0.016),  # Frontier map (top-left)
        ( 0.04, 1.52, 0.32, 0.42, -2.5, 0.036, 1, 0.018),  # Bandit bounty poster (top-center)
        ( 0.40, 1.56, 0.29, 0.36,  4.0, 0.035, 3, 0.014),  # Curfew requisition (top-right)
        (-0.33, 1.15, 0.30, 0.32, -4.5, 0.039, 2, 0.017),  # Trade ledger (bot-left, overlaps map bottom slightly!)
        ( 0.06, 1.13, 0.28, 0.30,  5.0, 0.040, 3, 0.015),  # Secondary notice (bot-center)
        ( 0.38, 1.18, 0.31, 0.34, -3.0, 0.038, 1, 0.016),  # Wanted notice (bot-right)
    ]
    mi_paper = mb.mat_idx["NoticePaper"]
    for fi, (cx, cz, fw, fh, rot_d, yl, qi, curl) in enumerate(flyers):
        u0, v0, u1, v1 = quads[qi]
        rad = math.radians(rot_d)
        ca, sa = math.cos(rad), math.sin(rad)
        nu, nv = 5, 6
        pth = 0.0035
        fg, bg = [], []
        for j in range(nv + 1):
            tv = j / nv  # 0=bottom, 1=top
            rf, rb = [], []
            for i in range(nu + 1):
                tu = i / nu  # 0=left, 1=right
                lx = (tu - 0.5) * fw
                lz = (tv - 0.5) * fh
                rx = cx + lx * ca - lz * sa
                rz = cz + lx * sa + lz * ca
                # Natural lifted lower corners + subtle paper ripple wave (pinned at top!)
                corner_curl = curl * ((1.0 - tv) ** 1.9) * (0.45 + 0.55 * abs(tu - 0.5) * 2.0)
                wave = 0.003 * math.sin(tu * 4.0 + fi) * (1.0 - tv)
                ry = yl + corner_curl + wave
                rf.append(bm.verts.new(Vector((rx, ry + pth, rz))))
                rb.append(bm.verts.new(Vector((rx, ry, rz))))
            fg.append(rf)
            bg.append(rb)
        for j in range(nv):
            for i in range(nu):
                uu0 = u0 + (u1 - u0) * (i / nu)
                uu1 = u0 + (u1 - u0) * ((i + 1) / nu)
                vv0 = v0 + (v1 - v0) * (j / nv)
                vv1 = v0 + (v1 - v0) * ((j + 1) / nv)
                # Front face (+Y Blender -> -Y UE front! Flip winding so normal faces +Y Blender / -Y UE!)
                #Wait: in Blender (X right, Z up), normal +Y requires clockwise in XZ -> (fg[j][i], fg[j+1][i], fg[j+1][i+1], fg[j][i+1])!
                f1 = bm.faces.new((fg[j][i], fg[j + 1][i], fg[j + 1][i + 1], fg[j][i + 1]))
                f1.material_index = mi_paper; f1.smooth = True; f1[c_l] = 1
                # Flip U horizontally because Blender +X facing +Y is viewed from +Y looking toward -Y (so +X is on viewer's LEFT!)
                for lp, uv in zip(f1.loops, ((u1 - (uu0 - u0), vv0), (u1 - (uu0 - u0), vv1), (u1 - (uu1 - u0), vv1), (u1 - (uu1 - u0), vv0))):
                    lp[uv_l].uv = uv
                f2 = bm.faces.new((bg[j][i], bg[j][i + 1], bg[j + 1][i + 1], bg[j + 1][i]))
                f2.material_index = mi_paper; f2.smooth = True; f2[c_l] = 1
                for lp, uv in zip(f2.loops, ((uu0, vv0), (uu1, vv0), (uu1, vv1), (uu0, vv1))):
                    lp[uv_l].uv = uv
        # Forged-iron nailhead pin at top center of each parchment sheet!
        px_pin = cx - (fh * 0.44) * sa
        pz_pin = cz + (fh * 0.44) * ca
        mb.add_cyl((px_pin, yl - 0.004, pz_pin), (px_pin, yl + 0.011, pz_pin), 0.009, 0.006, segs=8, mat="WroughtIron")

    # Hanging iron lantern hook on right post + small braided hemp rope coil hanging from left post!
    mb.add_cyl((0.79, 0.0, 1.72), (0.91, 0.0, 1.72), 0.012, 0.010, segs=8, mat="WroughtIron")
    mb.add_cyl((0.90, 0.0, 1.72), (0.90, 0.0, 1.65), 0.009, 0.008, segs=8, mat="WroughtIron")
    loop_pts = [Vector((-0.805, 0.06 * math.cos(a), 1.48 + 0.14 * math.sin(a))) for a in [2.0 * math.pi * k / 24 for k in range(24)]]
    mb.add_rope_tube(loop_pts, radius=0.010, segs=8, mat="RopeHemp", closed=True)

    return mb.finalize_object(coll, mud_height_cm=26.0)


def main():
    lib.clear_scene()
    mats = lib.make_all_mats()
    mats["CanvasTarp"]  = lib.make_pbr_mat("CanvasTarp",  lib.VDV2_TEX, "T_VDV2_CanvasAAA",      uv_scale=2.0, tint=(0.86, 0.88, 0.78, 1.0))
    mats["BannerLinen"] = lib.make_pbr_mat("BannerLinen", lib.VDV2_TEX, "T_VDV2_BannerLinenAAA", uv_scale=1.5, tint=(0.94, 0.90, 0.82, 1.0))
    mats["ToolSteel"]   = lib.make_pbr_mat("ToolSteel",   lib.VDV2_TEX, "T_VDV2_ForgedIronAAA",  base_override=(0.64, 0.66, 0.69, 1.0), metallic_mul=0.95, rough_override=0.28)
    mats["NoticePaper"] = lib.make_pbr_mat("NoticePaper", lib.VDV2_TEX, "T_VDV2_BannerLinenAAA", base_override=(0.82, 0.74, 0.58, 1.0), rough_override=0.86)
    coll = bpy.context.scene.collection

    builders = [
        ("SM_VDV2_RoadLampPost",        lambda: build_road_lamp_post(coll, mats)),
        ("SM_Gunshop_WaitingBench_R2",  lambda: build_waiting_bench(coll, mats)),
        ("SM_Gunshop_ShippingCrate_R3", lambda: build_shipping_crate(coll, mats)),
        ("SM_HL_FirewoodStack",         lambda: build_firewood_stack(coll, mats)),
        ("SM_HL_ChoppingBlock",         lambda: build_chopping_block(coll, mats)),
        ("SM_HL_LogBench",              lambda: build_log_bench(coll, mats)),
        ("SM_VDV2_OverheadPennant_5m",  lambda: build_overhead_pennant_line(coll, mats, "SM_VDV2_OverheadPennant_5m", 5.2, 0.42, 9,  601, with_masts=False)),
        ("SM_VDV2_OverheadPennant_8m",  lambda: build_overhead_pennant_line(coll, mats, "SM_VDV2_OverheadPennant_8m", 7.6, 0.56, 13, 602, with_masts=True)),
        ("SM_VDV2_VillageNoticeBoard",  lambda: build_village_notice_board(coll, mats)),
    ]

    for name, fn in builders:
        obj = fn()
        fbx_path = OUT_FBX / f"{name}.fbx"
        lib.export_fbx(obj, fbx_path)
        verts = [Vector(v.co) for v in obj.data.vertices]
        mn = Vector((min(v.x for v in verts), min(v.y for v in verts), min(v.z for v in verts)))
        mx = Vector((max(v.x for v in verts), max(v.y for v in verts), max(v.z for v in verts)))
        tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
        print(f"[AB-BUILD] {name:30s} tris={tris:6,d} min_cm={[round(x*100,2) for x in mn]} max_cm={[round(x*100,2) for x in mx]}", flush=True)

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_OUT))
    print("VILLAGE_AB_BLENDER_OK count=9", flush=True)


if __name__ == "__main__":
    main()
