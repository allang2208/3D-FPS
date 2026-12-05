"""Blender 5.1 AAA authoring pipeline for Village Tailor Shop (Plot 08, `Village_08_TailorShop`).

Builds the expanded 2-storey Normandy Tailor Atelier (8.80 x 9.20 m, matching 06_Bakery / 07_MagicShop / 09_Gunshop):
  - Architecture (8 meshes, 3 LODs, zero-overlap rough cutouts, UCX collision where appropriate):
      SM_TailorShop_Shell, SM_TailorShop_Floors, SM_TailorShop_Roof, SM_TailorShop_Stair,
      SM_TailorShop_Joinery, SM_TailorShop_DoorLeaf_L, SM_TailorShop_DoorLeaf_R, SM_TailorShop_TradeSign
  - Bespoke Tailor Atelier Fixtures & Display Stands (10 meshes, Z_min == 0.0 zero-float verified!):
      SM_TailorShop_ArmorStand, SM_TailorShop_Mannequin, SM_TailorShop_BoltRack,
      SM_TailorShop_GarmentRack, SM_TailorShop_Counter, SM_TailorShop_DisplayCabinet,
      SM_TailorShop_FittingMirror, SM_TailorShop_Stool, SM_TailorShop_DraftingDesk,
      SM_TailorShop_Chair, SM_TailorShop_PatternBoard, SM_TailorShop_Chandelier
  - Renders 5 Blender EEVEE QA preview views to F:/FPSGAMEData/ArtReviews/HillsVillageTailorShop/R1/
    and renders the 256x256 transparent RGBA village construction card icon to:
      D:/FPS3D/FPSGAME/Content/UI/VillageConstruction/tailor_shop.png

Local coordinate convention (exact match with MagicShop/Bakery, UE cm):
  Origin (0, 0, 0) = Center of front entrance doorway threshold at 1F floor height.
  +Y = inward (0..920 cm); +X = right (-440..+440 cm); +Z = Up.
  1F floor Z = 0.0, 2F floor Z = 370.0, 2F eave Z = 685.0, ridge Z = 995.0.
  Placed at Plot 08 with yaw = 180 deg so local -Y (front) faces World +Y (South courtyard toward 03_Herbalist & North Lane).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Vector

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "VillageStable/PropsR43"))

import props_geom  # noqa: E402
from props_geom import AssetBuilder, cm  # noqa: E402

# Register Tailor Shop Quixel-derived material slots into props_geom UV & preview tables
TAILOR_UV = {
    "TailorStoneDado": 1.45,
    "TailorStoneRubble": 1.35,
    "TailorStoneFloorV31": 1.04,
    "TailorLimePlaster": 1.50,
    "TailorInteriorPlaster": 1.50,
    "TailorOakFloor": 1.85,
    "TailorBeamTimber": 0.95,
    "TailorCabinetWalnut": 0.90,
    "TailorRoofTiles": 1.65,
    "TailorFabricLinen": 0.45,
    "TailorFabricIndigo": 0.48,
    "TailorFabricClaret": 0.48,
    "TailorFabricSage": 0.48,
    "TailorFabricOchre": 0.48,
    "TailorCanvasLinen": 0.45,
    "TailorLeather": 0.48,
    "TailorCarpet": 2.40,
    "TailorTradeSign": 1.00,
    "TailorPatternBoard": 1.00,
    "TailorCouturePlate": 1.00,
    "TailorBrass": 0.36,
    "TailorIron": 0.42,
    "TailorBeeswax": 0.28,
    "TailorStoneware": 0.45,
    "TailorGlass": 0.90,
    "TailorClearGlass": 0.90,
    "TailorMirror": 1.00,
    "TailorLiveMirror": 1.00,
    "ChapelFooting": 1.25,
}
TAILOR_PREVIEW = {
    "TailorStoneDado": (0.30, 0.28, 0.25),
    "TailorStoneRubble": (0.25, 0.23, 0.21),
    "TailorStoneFloorV31": (0.22, 0.21, 0.19),
    "TailorLimePlaster": (0.38, 0.36, 0.32),
    "TailorInteriorPlaster": (0.37, 0.35, 0.32),
    "TailorOakFloor": (0.24, 0.18, 0.12),
    "TailorBeamTimber": (0.14, 0.085, 0.052),
    "TailorCabinetWalnut": (0.28, 0.18, 0.10),
    "TailorRoofTiles": (0.25, 0.20, 0.16),
    "TailorFabricLinen": (0.38, 0.34, 0.29),
    "TailorFabricIndigo": (0.12, 0.16, 0.22),
    "TailorFabricClaret": (0.24, 0.09, 0.10),
    "TailorFabricSage": (0.15, 0.20, 0.15),
    "TailorFabricOchre": (0.33, 0.24, 0.13),
    "TailorCanvasLinen": (0.50, 0.44, 0.35),
    "TailorLeather": (0.21, 0.14, 0.09),
    "TailorCarpet": (0.26, 0.15, 0.15),
    "TailorTradeSign": (0.20, 0.22, 0.26),
    "TailorPatternBoard": (0.34, 0.30, 0.24),
    "TailorCouturePlate": (0.38, 0.34, 0.28),
    "TailorBrass": (0.58, 0.42, 0.17),
    "TailorIron": (0.12, 0.125, 0.135),
    "TailorBeeswax": (0.72, 0.64, 0.44),
    "TailorStoneware": (0.36, 0.28, 0.21),
    "TailorGlass": (0.52, 0.62, 0.68),
    "TailorClearGlass": (0.64, 0.72, 0.78),
    "TailorMirror": (0.34, 0.37, 0.40),
    "TailorLiveMirror": (0.48, 0.52, 0.56),
    "ChapelFooting": (0.28, 0.26, 0.24),
}
props_geom.UV_SCALES_M.update(TAILOR_UV)
props_geom.PREVIEW_COLORS.update(TAILOR_PREVIEW)

OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageTailorShop")
EXCHANGE_DIR = OUT_ROOT / "Exchange"
TEX_DIR = OUT_ROOT / "Textures"
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\HillsVillageTailorShop\R2_V31")
UI_ICON_PATH = PROJECT / "Content/UI/VillageConstruction/tailor_shop.png"
EXCHANGE_DIR.mkdir(parents=True, exist_ok=True)
REVIEW_DIR.mkdir(parents=True, exist_ok=True)
UI_ICON_PATH.parent.mkdir(parents=True, exist_ok=True)

# Exact architectural dimensions (UE cm, matching Village 2-storey shop standard)
W_OUT = 440.0
WALL_T = 24.0
W_IN = W_OUT - WALL_T  # 416.0
Y_FRONT = 0.0
Y_IN0 = WALL_T         # 24.0
Y_BACK = 920.0
Y_IN1 = Y_BACK - WALL_T  # 896.0
Z_1F = 0.0
Z_2F = 370.0
SLAB_T = 18.0
Z_EAVE = 685.0
Z_RIDGE = 995.0

# 5 Interactive AColdSteelWindow openings (exact 148 x 162 cm Bakery casement reveal!)
INTERACTIVE_WINDOWS = [
    ("N2W", "N", -236.0, 448.0, 610.0, 148.0),
    ("N2E", "N",  236.0, 448.0, 610.0, 148.0),
    ("W1S", "W",  640.0,  95.0, 257.0, 148.0),
    ("E2N", "E",  294.0, 448.0, 610.0, 148.0),
    ("S2W", "S", -201.0, 448.0, 610.0, 148.0),
]


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def add_box(b: AssetBuilder, label, x0, x1, y0, y1, z0, z1, mat, bevel=0.32):
    if x1 - x0 < 0.2 or y1 - y0 < 0.2 or z1 - z0 < 0.2:
        return None
    cx, cy, cz = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)
    sx, sy, sz = x1 - x0, y1 - y0, z1 - z0
    return b.block(label, (cx, cy, cz), (sx, sy, sz), mat=mat, bevel_cm=min(bevel, min(sx, sy, sz) * 0.18), segments=1)


def add_planar_uv_box(b: AssetBuilder, label, center, size, mat, rot_deg=(0.0, 0.0, 0.0)):
    obj = b.block(label, center, size, mat=mat, rot_deg=rot_deg, bevel_cm=min(0.18, min(size) * 0.16), segments=1)
    data = obj.data
    uv_layer = data.uv_layers.active or data.uv_layers.new(name="UV0")
    xs = [v.co.x for v in data.vertices]
    ys = [v.co.y for v in data.vertices]
    zs = [v.co.z for v in data.vertices]
    dx, dy, dz = max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)
    x0, y0, z0 = min(xs), min(ys), min(zs)
    for poly in data.polygons:
        for li in poly.loop_indices:
            co = data.vertices[data.loops[li].vertex_index].co
            if dz <= dx and dz <= dy:
                u = (co.x - x0) / max(dx, 1e-5)
                v = (co.y - y0) / max(dy, 1e-5)
            elif dy <= dx and dy <= dz:
                u = (co.x - x0) / max(dx, 1e-5)
                v = (co.z - z0) / max(dz, 1e-5)
            else:
                u = (co.y - y0) / max(dy, 1e-5)
                if poly.normal.x < 0.0:
                    u = 1.0 - u
                v = (co.z - z0) / max(dz, 1e-5)
            uv_layer.data[li].uv = (max(0.0, min(1.0, u)), max(0.0, min(1.0, v)))
    return obj


def add_glass_quad_y(b: AssetBuilder, label, x0, x1, y_plane, z0, z1, mat, pad=0.18):
    """Watertight thin glass pane in XZ plane (0.4 cm thick, edges buried 0.3 cm inside opaque mullions, paired with one-sided glass -> 1 translucent layer per ray, zero edge glint!)."""
    xa, xb = x0 - 0.30, x1 + 0.30
    za, zb = z0 - 0.30, z1 + 0.30
    if xb - xa < 0.5 or zb - za < 0.5:
        return None
    return add_box(b, label, xa, xb, y_plane - 0.20, y_plane + 0.20, za, zb, mat, bevel=0.0)


def add_glass_quad_x(b: AssetBuilder, label, x_plane, y0, y1, z0, z1, mat, pad=0.18):
    """Watertight thin glass pane in YZ plane (0.4 cm thick, edges buried 0.3 cm inside opaque mullions, paired with one-sided glass -> 1 translucent layer per ray!)."""
    ya, yb = y0 - 0.30, y1 + 0.30
    za, zb = z0 - 0.30, z1 + 0.30
    if yb - ya < 0.5 or zb - za < 0.5:
        return None
    return add_box(b, label, x_plane - 0.20, x_plane + 0.20, ya, yb, za, zb, mat, bevel=0.0)


def add_glass_quad_z(b: AssetBuilder, label, x0, x1, y0, y1, z_plane, mat, pad=0.18):
    """Watertight thin glass pane in XY plane (for horizontal vitrine tops, edges buried 0.3 cm inside brass top rails!)."""
    xa, xb = x0 - 0.30, x1 + 0.30
    ya, yb = y0 - 0.30, y1 + 0.30
    if xb - xa < 0.5 or yb - ya < 0.5:
        return None
    return add_box(b, label, xa, xb, ya, yb, z_plane - 0.20, z_plane + 0.20, mat, bevel=0.0)


def add_wall_with_openings(b: AssetBuilder, tag, axis, fixed_lo, fixed_hi, u_min, u_max, z_min, z_max, openings, mat, bevel=0.22):
    zs = sorted({z_min, z_max} | {z for _, _, z0, z1 in openings for z in (z0, z1) if z_min <= z <= z_max})
    idx = 0
    for za, zb in zip(zs[:-1], zs[1:]):
        if zb - za < 0.5:
            continue
        zm = 0.5 * (za + zb)
        cuts = sorted((max(u_min, u0), min(u_max, u1)) for u0, u1, z0, z1 in openings if z0 < zm < z1 and u1 > u_min and u0 < u_max)
        cur = u_min
        spans = []
        for c0, c1 in cuts:
            if c0 > cur + 0.5:
                spans.append((cur, c0))
            cur = max(cur, c1)
        if u_max > cur + 0.5:
            spans.append((cur, u_max))
        for ua, ub in spans:
            idx += 1
            if axis == "Y":
                add_box(b, f"{tag}_{idx}", ua, ub, fixed_lo, fixed_hi, za, zb, mat, bevel=bevel)
            else:
                add_box(b, f"{tag}_{idx}", fixed_lo, fixed_hi, ua, ub, za, zb, mat, bevel=bevel)


def add_gable_prism(b: AssetBuilder, label, y0, y1, half_w, z_base, z_peak, mat):
    verts = [
        (-half_w, y0, z_base), (half_w, y0, z_base), (0.0, y0, z_peak),
        (-half_w, y1, z_base), (half_w, y1, z_base), (0.0, y1, z_peak),
    ]
    faces = [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)]
    obj = b._new_mesh_obj(label, verts, faces, mat)
    b._bake_smooth(obj, 35.0)
    b._uv_box(obj, long_axis=0)
    return obj


def add_sloped_slab(b: AssetBuilder, label, p0_xz, p1_xz, y0, y1, thick, mat, tile_m=1.65):
    x0, z0 = p0_xz
    x1, z1 = p1_xz
    dx, dz = x1 - x0, z1 - z0
    L = math.hypot(dx, dz)
    tx, tz = dx / L, dz / L
    nx, nz = -dz / L, dx / L
    if nz < 0:
        nx, nz = -nx, -nz
    verts = [
        (x0, y0, z0), (x1, y0, z1), (x1 + nx * thick, y0, z1 + nz * thick), (x0 + nx * thick, y0, z0 + nz * thick),
        (x0, y1, z0), (x1, y1, z1), (x1 + nx * thick, y1, z1 + nz * thick), (x0 + nx * thick, y1, z0 + nz * thick),
    ]
    faces = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    obj = b._new_mesh_obj(label, verts, faces, mat)
    b._bake_smooth(obj, 35.0)
    # Exact roof-slope planar UV mapping so Quixel roof tiles run horizontally along ridge & shingle down the slope!
    data = obj.data
    uv_layer = data.uv_layers.active or data.uv_layers.new(name="UV0")
    scale_cm = tile_m * 100.0
    for poly in data.polygons:
        for li in poly.loop_indices:
            co = data.vertices[data.loops[li].vertex_index].co
            # Blender space: x_ue = co.x*100, y_ue = -co.y*100, z_ue = co.z*100
            ux = co.x * 100.0
            uy = -co.y * 100.0
            uz = co.z * 100.0
            slope_s = (ux - x0) * tx + (uz - z0) * tz
            # Orient shingle courses downward along the roof slope (ridge = top, eave = bottom)
            u = uy / scale_cm
            v = (-slope_s if dz < 0 else slope_s) / scale_cm
            uv_layer.data[li].uv = (u, v)
    return obj


# ==============================================================================
# 1. REPAIRED ARCHITECTURE (8 MESHES)
# ==============================================================================

def build_shell(out_dir: Path):
    b = AssetBuilder("SM_TailorShop_Shell", seed=8401, ground_mud_cm=36.0)

    # Buried perimeter footings (-95..-24 cm, strictly flush inside stone dado with matching rubble stone!)
    add_box(b, "Footing_N", -W_OUT - 3.0, W_OUT + 3.0, -3.0, Y_IN0, -95.0, -24.0, "TailorStoneRubble", bevel=0.3)
    add_box(b, "Footing_S", -W_OUT - 3.0, W_OUT + 3.0, Y_IN1, Y_BACK + 3.0, -95.0, -24.0, "TailorStoneRubble", bevel=0.3)
    add_box(b, "Footing_W", -W_OUT - 3.0, -W_IN, Y_IN0, Y_IN1, -95.0, -24.0, "TailorStoneRubble", bevel=0.3)
    add_box(b, "Footing_E",  W_IN,  W_OUT + 3.0, Y_IN0, Y_IN1, -95.0, -24.0, "TailorStoneRubble", bevel=0.3)

    # Exterior Normandy Rubble Stone Dado (-24..72, extending seamlessly into terrain!) + Ashlar Cut-Stone Drip Cap (72..77)
    # Back face embedded 0.5 cm inside outer wall so ZERO coplanar faces sit at Y=0/Y=920/X=+-440!
    add_wall_with_openings(b, "Dado_N", "Y", -3.4, 0.5, -W_OUT - 3.4, W_OUT + 3.4, -24.0, 72.0, [(-102.2, 102.2, -25, 80)], "TailorStoneRubble", bevel=0.0)
    add_box(b, "Dado_S", -W_OUT - 3.4, W_OUT + 3.4, Y_BACK - 0.5, Y_BACK + 3.4, -24.0, 72.0, "TailorStoneRubble", bevel=0.2)
    add_box(b, "Dado_W", -W_OUT - 3.4, -W_OUT + 0.5, 0.0, Y_BACK, -24.0, 72.0, "TailorStoneRubble", bevel=0.2)
    add_box(b, "Dado_E",  W_OUT - 0.5,  W_OUT + 3.4, 0.0, Y_BACK, -24.0, 72.0, "TailorStoneRubble", bevel=0.2)

    add_wall_with_openings(
        b, "DadoCap_N", "Y", -4.8, 0.5, -W_OUT - 4.8, W_OUT + 4.8, 72.0, 77.0,
        [(-102.2, 102.2, 70, 80), (-365.2, -164.8, 70, 80), (164.8, 365.2, 70, 80)],
        "TailorStoneDado", bevel=0.4,
    )
    add_box(b, "DadoCap_S", -W_OUT - 4.8, W_OUT + 4.8, Y_BACK - 0.5, Y_BACK + 4.8, 72.0, 77.0, "TailorStoneDado", bevel=0.4)
    add_box(b, "DadoCap_W", -W_OUT - 4.8, -W_OUT + 0.5, 0.0, Y_BACK, 72.0, 77.0, "TailorStoneDado", bevel=0.4)
    add_box(b, "DadoCap_E",  W_OUT - 0.5,  W_OUT + 4.8, 0.0, Y_BACK, 72.0, 77.0, "TailorStoneDado", bevel=0.4)

    # Rough masonry/plaster wall cutouts inset 0.8 cm INSIDE the outer edge of every solid Joinery surround
    # (special-dungeon-interiors.md anti-flicker standard: wall reveal edge buried 8 mm behind casing -> ZERO coplanar Z-fighting & ZERO LOD hairline leaks!)
    north_openings = [
        (-90.2, 90.2, 0.0, 305.2),          # Double Doorway + Transom (surround -91..91, 0..306)
        (-365.2, -164.8, 72.8, 293.2),      # West Storefront Display Window Bay (surround -366..-164, 72..294)
        (164.8, 365.2, 72.8, 293.2),        # East Storefront Display Window Bay (surround 164..366, 72..294)
        (-315.2, -156.8, 441.8, 618.2),     # N2W interactive casement (surround -316..-156, 441..619)
        (156.8, 315.2, 441.8, 618.2),       # N2E interactive casement (surround 156..316, 441..619)
        (-61.2, 61.2, 468.8, 629.2),        # N2C fixed center atelier window (surround -62..62, 468..630)
    ]
    west_openings = [
        (560.8, 719.2, 88.8, 265.2),        # W1S interactive casement (surround 560..720, 88..266)
        (260.8, 409.2, 448.8, 617.2),       # W2N fixed 2F atelier daylight window (surround 260..410, 448..618)
    ]
    east_openings = [
        (214.8, 373.2, 441.8, 618.2),       # E2N interactive casement (surround 214..374, 441..619)
    ]
    south_openings = [
        (299.8, 400.2, 203.8, 346.2),       # S1L fixed staircase landing window (surround 299..401, 203..347)
        (-280.2, -121.8, 441.8, 618.2),     # S2W interactive casement (surround -281..-121, 441..619)
    ]

    # Exterior half (12 cm thick) = TailorLimePlaster;
    # Interior half (12 cm thick) = R2 Normandy Stone-Masonry Craft Backing (SW Workbench alcove, South rear, SE Stairwell)
    # + v3.1 aged lime plaster on Showroom & 2F Salon walls — strictly zero overlap & bevel=0.0!
    add_wall_with_openings(b, "WallExt_N", "Y", Y_FRONT, 12.0, -W_OUT, W_OUT, 0, Z_EAVE, north_openings, "TailorLimePlaster", bevel=0.0)
    add_wall_with_openings(b, "WallInt_N", "Y", 12.0, Y_IN0, -W_IN, W_IN, 0, Z_EAVE, north_openings, "TailorInteriorPlaster", bevel=0.0)
    add_wall_with_openings(b, "WallExt_S", "Y", Y_BACK - 12.0, Y_BACK, -W_OUT, W_OUT, 0, Z_EAVE, south_openings, "TailorLimePlaster", bevel=0.0)
    add_wall_with_openings(b, "WallInt_S1_Stone", "Y", Y_IN1, Y_BACK - 12.0, -W_IN, W_IN, 0, 352.0, south_openings, "TailorStoneRubble", bevel=0.0)
    add_wall_with_openings(b, "WallInt_S2_Plast", "Y", Y_IN1, Y_BACK - 12.0, -W_IN, W_IN, 352.0, Z_EAVE, south_openings, "TailorInteriorPlaster", bevel=0.0)
    add_wall_with_openings(b, "WallExt_W", "X", -W_OUT, -W_OUT + 12.0, 12.0, Y_BACK - 12.0, 0, Z_EAVE, west_openings, "TailorLimePlaster", bevel=0.0)
    add_wall_with_openings(b, "WallInt_W1_Front", "X", -W_OUT + 12.0, -W_IN, Y_IN0, 530.0, 0, 352.0, west_openings, "TailorInteriorPlaster", bevel=0.0)
    add_wall_with_openings(b, "WallInt_W1_Stone", "X", -W_OUT + 12.0, -W_IN, 530.0, Y_IN1, 0, 352.0, west_openings, "TailorStoneRubble", bevel=0.0)
    add_wall_with_openings(b, "WallInt_W2_Plast", "X", -W_OUT + 12.0, -W_IN, Y_IN0, Y_IN1, 352.0, Z_EAVE, west_openings, "TailorInteriorPlaster", bevel=0.0)
    add_wall_with_openings(b, "WallExt_E", "X", W_OUT - 12.0, W_OUT, 12.0, Y_BACK - 12.0, 0, Z_EAVE, east_openings, "TailorLimePlaster", bevel=0.0)
    add_wall_with_openings(b, "WallInt_E1_Front", "X", W_IN, W_OUT - 12.0, Y_IN0, 455.0, 0, 352.0, east_openings, "TailorInteriorPlaster", bevel=0.0)
    add_wall_with_openings(b, "WallInt_E1_Stone", "X", W_IN, W_OUT - 12.0, 455.0, Y_IN1, 0, 352.0, east_openings, "TailorStoneRubble", bevel=0.0)
    add_wall_with_openings(b, "WallInt_E2_Plast", "X", W_IN, W_OUT - 12.0, Y_IN0, Y_IN1, 352.0, Z_EAVE, east_openings, "TailorInteriorPlaster", bevel=0.0)

    add_gable_prism(b, "GableExt_N", Y_FRONT, 12.0, W_OUT, Z_EAVE, Z_RIDGE, "TailorLimePlaster")
    add_gable_prism(b, "GableInt_N", 12.0, Y_IN0, W_IN, Z_EAVE, Z_RIDGE, "TailorInteriorPlaster")
    add_gable_prism(b, "GableExt_S", Y_BACK - 12.0, Y_BACK, W_OUT, Z_EAVE, Z_RIDGE, "TailorLimePlaster")
    add_gable_prism(b, "GableInt_S", Y_IN1, Y_BACK - 12.0, W_IN, Z_EAVE, Z_RIDGE, "TailorInteriorPlaster")

    # Alternating Normandy Ashlar Stone Corner Quoins (split cleanly around timber string courses!)
    quoin_bands = [(82, 118), (128, 164), (174, 210), (220, 256), (266, 302), (312, 348),
                   (382, 418), (428, 464), (474, 510), (520, 556), (566, 602), (612, 648)]
    for cx_s in (-1, 1):
        for cy_s, yq in ((-1, Y_FRONT), (1, Y_BACK)):
            for i, (qz0, qz1) in enumerate(quoin_bands):
                wx = 34 if i % 2 == 0 else 22
                wy = 22 if i % 2 == 0 else 34
                x0 = (-W_OUT - 3.5) if cx_s < 0 else (W_OUT - wx + 3.5)
                x1 = (-W_OUT + wx - 3.5) if cx_s < 0 else (W_OUT + 3.5)
                y0 = (yq - 3.5) if cy_s < 0 else (yq - wy + 3.5)
                y1 = (yq + wy - 3.5) if cy_s < 0 else (yq + 3.5)
                add_box(b, f"Quoin_{cx_s}_{cy_s}_{i}", x0, x1, y0, y1, qz0, qz1, "TailorStoneDado", bevel=0.45)

    # Exterior Normandy half-timber string courses (1F/2F belt at Z=354..378, eave beam Z=672..688), embedded 0.5 cm inside wall
    for z_belt, h_belt, proj in ((354, 24, 5.5), (672, 16, 6.0)):
        add_box(b, f"Belt_N_{z_belt}", -W_OUT - proj, W_OUT + proj, -proj, 0.5, z_belt, z_belt + h_belt, "TailorBeamTimber")
        add_box(b, f"Belt_S_{z_belt}", -W_OUT - proj, W_OUT + proj, Y_BACK - 0.5, Y_BACK + proj, z_belt, z_belt + h_belt, "TailorBeamTimber")
        add_box(b, f"Belt_W_{z_belt}", -W_OUT - proj, -W_OUT + 0.5, 0.0, Y_BACK, z_belt, z_belt + h_belt, "TailorBeamTimber")
        add_box(b, f"Belt_E_{z_belt}",  W_OUT - 0.5, W_OUT + proj, 0.0, Y_BACK, z_belt, z_belt + h_belt, "TailorBeamTimber")

    # Vertical exterior Normandy half-timber posts (West south post shifted 740->758 for generous 38 cm W1S open-swing clearance!)
    for tx in (-385, -135, 135, 385):
        add_box(b, f"ExtPostN_1F_{tx}", tx - 8, tx + 8, -4.5, 0.5, 77.2, 353.8, "TailorBeamTimber")
        add_box(b, f"ExtPostN_2F_{tx}", tx - 8, tx + 8, -4.5, 0.5, 378.2, 671.8, "TailorBeamTimber")
    for ty in (190, 460, 758):
        add_box(b, f"ExtPostW_1F_{ty}", -W_OUT - 4.5, -W_OUT + 0.5, ty - 8, ty + 8, 77.2, 353.8, "TailorBeamTimber")
        add_box(b, f"ExtPostW_2F_{ty}", -W_OUT - 4.5, -W_OUT + 0.5, ty - 8, ty + 8, 378.2, 671.8, "TailorBeamTimber")
        add_box(b, f"ExtPostE_1F_{ty}", W_OUT - 0.5, W_OUT + 4.5, ty - 8, ty + 8, 77.2, 353.8, "TailorBeamTimber")
        add_box(b, f"ExtPostE_2F_{ty}", W_OUT - 0.5, W_OUT + 4.5, ty - 8, ty + 8, 378.2, 671.8, "TailorBeamTimber")

    # Exterior Gable Half-Timbering (classic Normandy vertical king + collar tie + angled queen struts)
    for gy_k, gy_t, gy_s, tag_g in ((-5.0, -4.2, -5.2, "N"), (Y_BACK + 5.0, Y_BACK + 4.2, Y_BACK + 5.2, "S")):
        b.beam(f"GableKing_{tag_g}", (0, gy_k, 688), (0, gy_k, 982), 10, 10, mat="TailorBeamTimber", wear=0.02)
        b.beam(f"GableTie_{tag_g}", (-340, gy_t, 758), (340, gy_t, 758), 8.4, 10, mat="TailorBeamTimber", wear=0.02)
        for sx in (-1, 1):
            b.beam(f"GableStrut_{tag_g}_{sx}", (sx * 165, gy_s, 688), (sx * 165, gy_s, 872), 10.4, 10, mat="TailorBeamTimber", wear=0.02)
            b.beam(f"GableBrace_{tag_g}_{sx}", (sx * 24, gy_t, 758), (sx * 165, gy_t, 864), 8.2, 9, mat="TailorBeamTimber", wear=0.02)
            b.beam(f"GableLowBrace_{tag_g}_{sx}", (sx * 172, gy_t, 690), (sx * 310, gy_t, 756), 8.2, 9, mat="TailorBeamTimber", wear=0.02)

    # R2 TRUE 3D Recessed-Panel Carved Walnut Wainscoting + Molded Baseboard + Projecting Chair-Rail!
    # Exposed Normandy rubble stone walls (S1, SW alcove W1 Y>530, SE stair E1 Y>455) get a clean low oak stone-plinth skirt
    # so the rugged stone masonry reads all the way down to the v3.1 limestone floor apron!
    def add_wainscot(tag, axis, face_in, inward_sign, u0, u1, z_floor, h_dado, ops, stone_skirt_only=False):
        def _depth(d0, d1):
            return (face_in + d0, face_in + d1) if inward_sign > 0 else (face_in - d1, face_in - d0)

        sk_lo, sk_hi = _depth(-0.4, 4.8)
        add_wall_with_openings(b, f"Skirt_{tag}", axis, sk_lo, sk_hi, u0, u1, z_floor, z_floor + 14.0, ops, "TailorBeamTimber", bevel=0.35)
        if stone_skirt_only:
            return
        # Strictly non-overlapping 3D recessed wainscot layers (ZERO coplanar overlap between WainBk, WainTR, ChairBd, Chair, or WallInt!)
        bk_lo, bk_hi = _depth(0.25, 1.8)
        fr_lo, fr_hi = _depth(1.85, 3.6)
        pq_lo, pq_hi = _depth(1.85, 2.95)
        ch_lo, ch_hi = _depth(-0.4, 5.4)
        bd_lo, bd_hi = _depth(1.85, 4.4)
        z_bot = z_floor + 14.0
        z_top = z_floor + h_dado - 3.5
        add_wall_with_openings(b, f"WainBk_{tag}", axis, bk_lo, bk_hi, u0, u1, z_bot, z_top, ops, "TailorBeamTimber", bevel=0.0)
        add_wall_with_openings(b, f"WainBR_{tag}", axis, fr_lo, fr_hi, u0, u1, z_bot, z_bot + 8.5, ops, "TailorCabinetWalnut", bevel=0.20)
        add_wall_with_openings(b, f"WainTR_{tag}", axis, fr_lo, fr_hi, u0, u1, z_top - 8.5, z_top - 1.6, ops, "TailorCabinetWalnut", bevel=0.20)
        add_wall_with_openings(b, f"ChairBd_{tag}", axis, bd_lo, bd_hi, u0, u1, z_top - 1.5, z_top, ops, "TailorBeamTimber", bevel=0.16)
        add_wall_with_openings(b, f"Chair_{tag}", axis, ch_lo, ch_hi, u0, u1, z_top + 0.05, z_floor + h_dado + 2.4, ops, "TailorBeamTimber", bevel=0.32)

        # Split horizontal span cleanly around any openings intersecting panel band [z_bot+8.5, z_top-8.5]
        z_p0, z_p1 = z_bot + 8.5, z_top - 8.5
        if z_p1 - z_p0 >= 16.0:
            cuts = sorted((max(u0, o0), min(u1, o1)) for o0, o1, oz0, oz1 in ops if oz0 < z_p1 and oz1 > z_p0 and o1 > u0 and o0 < u1)
            cur = u0
            spans = []
            for c0, c1 in cuts:
                if c0 > cur + 14.0:
                    spans.append((cur, c0))
                cur = max(cur, c1)
            if u1 > cur + 14.0:
                spans.append((cur, u1))
            s_idx = 0
            for sa, sb in spans:
                span_len = sb - sa
                n_bays = max(1, int(round(span_len / 68.0)))
                bay_w = span_len / n_bays
                stile_w = min(8.6, bay_w * 0.20)
                for bi in range(n_bays + 1):
                    su = sa + bi * bay_w
                    xa = max(sa, su - stile_w * (0.5 if 0 < bi < n_bays else (0.0 if bi == 0 else 1.0)))
                    xb = min(sb, su + stile_w * (0.5 if 0 < bi < n_bays else (1.0 if bi == 0 else 0.0)))
                    s_idx += 1
                    if axis == "Y":
                        add_box(b, f"Stile_{tag}_{s_idx}", xa, xb, fr_lo, fr_hi, z_p0, z_p1, "TailorCabinetWalnut", bevel=0.20)
                    else:
                        add_box(b, f"Stile_{tag}_{s_idx}", fr_lo, fr_hi, xa, xb, z_p0, z_p1, "TailorCabinetWalnut", bevel=0.20)
                for bi in range(n_bays):
                    pa = sa + bi * bay_w + (stile_w if bi == 0 else stile_w * 0.5) + 4.0
                    pb = sa + (bi + 1) * bay_w - (stile_w if bi == n_bays - 1 else stile_w * 0.5) - 4.0
                    if pb - pa >= 12.0 and (z_p1 - z_p0) >= 22.0:
                        if axis == "Y":
                            add_box(b, f"Plaque_{tag}_{s_idx}_{bi}", pa, pb, pq_lo, pq_hi, z_p0 + 4.5, z_p1 - 4.5, "TailorCabinetWalnut", bevel=0.55)
                        else:
                            add_box(b, f"Plaque_{tag}_{s_idx}_{bi}", pq_lo, pq_hi, pa, pb, z_p0 + 4.5, z_p1 - 4.5, "TailorCabinetWalnut", bevel=0.55)

    add_wainscot("N1", "Y", Y_IN0, +1, -W_IN + 4.8, W_IN - 4.8, Z_1F, 76, [(-92, 92, 0, 260), (-366, -164, 0, 82), (164, 366, 0, 82)])
    add_wainscot("S1", "Y", Y_IN1, -1, -W_IN + 4.8, 286.0,      Z_1F, 114, [], stone_skirt_only=True)
    add_wainscot("W1_Show",  "X", -W_IN, +1, Y_IN0, 530.0,      Z_1F, 114, [])
    add_wainscot("W1_Stone", "X", -W_IN, +1, 530.0, Y_IN1,      Z_1F, 114, [(556, 724, 86, 268)], stone_skirt_only=True)
    add_wainscot("E1_Show",  "X",  W_IN, -1, Y_IN0, 455.0,      Z_1F, 114, [])
    add_wainscot("E1_Stone", "X",  W_IN, -1, 455.0, 502.0,      Z_1F, 114, [], stone_skirt_only=True)
    add_wainscot("N2", "Y", Y_IN0, +1, -W_IN + 4.8, W_IN - 4.8, Z_2F, 74, [(-316.5, -155.5, 440.5, 456.0), (155.5, 316.5, 440.5, 456.0)])
    add_wainscot("S2", "Y", Y_IN1, -1, -W_IN + 4.8, W_IN - 4.8, Z_2F, 74, [(-281.5, -120.5, 440.5, 456.0)])
    add_wainscot("W2", "X", -W_IN, +1, Y_IN0,       Y_IN1,      Z_2F, 74, [(259.5, 410.5, 447.5, 460.0)])
    add_wainscot("E2", "X",  W_IN, -1, Y_IN0,       Y_IN1,      Z_2F, 74, [(213.5, 374.5, 440.5, 456.0)])

    # Interior Structural Wall Pilasters, Chamfered Timber Knee-Brace Corbels & Crown Beams!
    for py in (365, 530, 775):
        z_start = 116.0 if py <= 530 else 14.0
        add_box(b, f"PilW1_{py}", -W_IN, -W_IN + 8.5, py - 8.0, py + 8.0, z_start, 344.0, "TailorBeamTimber", bevel=0.35)
        b.beam(f"CorbelW1_{py}", (-W_IN + 7.5, py, 294.0), (-W_IN + 48.0, py, 346.0), 10.0, 12.0, mat="TailorBeamTimber", wear=0.02)
    for py in (105, 455):
        add_box(b, f"PilE1_{py}", W_IN - 8.5, W_IN, py - 8.0, py + 8.0, 116.0, 344.0, "TailorBeamTimber", bevel=0.35)
        b.beam(f"CorbelE1_{py}", (W_IN - 7.5, py, 294.0), (W_IN - 48.0, py, 346.0), 10.0, 12.0, mat="TailorBeamTimber", wear=0.02)
    for py in (190, 500, 780):
        add_box(b, f"PilW2_{py}", -W_IN, -W_IN + 8.5, py - 8.0, py + 8.0, 446.0, 676.0, "TailorBeamTimber", bevel=0.35)
        b.beam(f"CorbelW2_{py}", (-W_IN + 7.5, py, 628.0), (-W_IN + 46.0, py, 678.0), 10.0, 12.0, mat="TailorBeamTimber", wear=0.02)
    for py in (520, 690):
        add_box(b, f"PilE2_{py}", W_IN - 8.5, W_IN, py - 8.0, py + 8.0, 446.0, 676.0, "TailorBeamTimber", bevel=0.35)
        b.beam(f"CorbelE2_{py}", (W_IN - 7.5, py, 628.0), (W_IN - 46.0, py, 678.0), 10.0, 12.0, mat="TailorBeamTimber", wear=0.02)

    add_box(b, "CrownN_344", -W_IN + 9.0, W_IN - 9.0, Y_IN0,     Y_IN0 + 9, 344.0, 352.0, "TailorBeamTimber")
    add_box(b, "CrownS_344", -W_IN + 9.0, 12.0,       Y_IN1 - 9, Y_IN1,     344.0, 352.0, "TailorBeamTimber")
    add_box(b, "CrownW_344", -W_IN,       -W_IN + 9,  Y_IN0,     Y_IN1,     344.0, 352.0, "TailorBeamTimber")
    add_box(b, "CrownE_344",  W_IN - 9,   W_IN,       Y_IN0,     496.0,     344.0, 352.0, "TailorBeamTimber")
    add_box(b, "CrownN_676", -W_IN + 9.0, W_IN - 9.0, Y_IN0,     Y_IN0 + 9, 676.0, 684.0, "TailorBeamTimber")
    add_box(b, "CrownS_676", -W_IN + 9.0, W_IN - 9.0, Y_IN1 - 9, Y_IN1,     676.0, 684.0, "TailorBeamTimber")
    add_box(b, "CrownW_676", -W_IN,       -W_IN + 9,  Y_IN0,     Y_IN1,     676.0, 684.0, "TailorBeamTimber")
    add_box(b, "CrownE_676",  W_IN - 9,   W_IN,       Y_IN0,     Y_IN1,     676.0, 684.0, "TailorBeamTimber")

    return b.finish(out_dir, lod_ratios=(1.0, 0.88, 0.72))


def build_floors(out_dir: Path):
    b = AssetBuilder("SM_TailorShop_Floors", seed=8402, ground_mud_cm=12.0)

    # ==================== R2 v3.1 PHASE-LOCKED DUAL-ZONE 1F FLOOR (0.00 mm ZERO DOUBLE SEAM!) ====================
    # Interior bounds: X in [-416, +416] (832 cm = 8 x 104 cm EXACT), Y in [24, 896] (872 cm = 8 x 109 cm EXACT)!
    # Zone A (v3.1 Kit2 Phase-Locked Normandy Limestone Flagstone): Entry vestibule [24..242], Perimeter apron
    # (West [-416..-312], East [+312..+416], South [787..896]) + Exterior Porch Steps — 0.00 mm overlap with Zone B!
    add_box(b, "Floor1F_StoneEntry", -W_IN,  W_IN,  Y_IN0, 242.0, -14.0, 0.0, "TailorStoneFloorV31", bevel=0.0)
    add_box(b, "Floor1F_StoneWest",  -W_IN, -312.0, 242.0, 787.0, -14.0, 0.0, "TailorStoneFloorV31", bevel=0.0)
    add_box(b, "Floor1F_StoneEast",   312.0, W_IN,  242.0, 787.0, -14.0, 0.0, "TailorStoneFloorV31", bevel=0.0)
    add_box(b, "Floor1F_StoneSouth", -W_IN,  W_IN,  787.0, Y_IN1, -14.0, 0.0, "TailorStoneFloorV31", bevel=0.0)

    # Zone B (v3.1 Phase-Locked Per-Plank Oiled Oak Parquet Salon): X in [-312..+312] (6x104 cm), Y in [242..787] (5x109 cm)
    add_box(b, "Floor1F_OakSalon",   -312.0, 312.0, 242.0, 787.0, -14.0, 0.0, "TailorOakFloor", bevel=0.0)

    # Flush Inlaid Dark-Walnut & Brushed-Brass Transition Curb framing Zone A <-> Zone B cleanly (bottom buried -0.4 cm -> ZERO Z=0 coplanarity!)
    add_box(b, "CurbN_Wood",  -316.0,  316.0, 238.0, 246.0, -0.40, 0.36, "TailorBeamTimber", bevel=0.08)
    add_box(b, "CurbN_Brass", -312.8,  312.8, 241.2, 242.8,  0.38, 0.54, "TailorBrass",      bevel=0.04)
    add_box(b, "CurbS_Wood",  -316.0,  283.5, 783.0, 791.0, -0.40, 0.36, "TailorBeamTimber", bevel=0.08)
    add_box(b, "CurbS_Brass", -312.8,  283.0, 786.2, 787.8,  0.38, 0.54, "TailorBrass",      bevel=0.04)
    add_box(b, "CurbW_Wood",  -316.0, -308.0, 246.2, 782.8, -0.40, 0.36, "TailorBeamTimber", bevel=0.08)
    add_box(b, "CurbW_Brass", -312.8, -311.2, 243.0, 786.0,  0.38, 0.54, "TailorBrass",      bevel=0.04)
    add_box(b, "CurbE_Wood",   308.0,  316.0, 246.2, 502.0, -0.40, 0.36, "TailorBeamTimber", bevel=0.08)
    add_box(b, "CurbE_Brass",  311.2,  312.8, 243.0, 502.0,  0.38, 0.54, "TailorBrass",      bevel=0.04)

    # Doorway Threshold & Exterior Limestone Entry Steps (continuous v3.1 limestone material!)
    add_box(b, "Floor1F_Threshold", -91.0, 91.0, -3.5, Y_IN0, -14.0, 0.4, "TailorBeamTimber", bevel=0.25)
    add_box(b, "Threshold_Brass", -84.5, 84.5, -2.6, -0.4, 0.42, 0.62, "TailorBrass", bevel=0.06)
    add_box(b, "EntryStep_Upper", -116.0, 116.0, -44.0, -3.5, -18.0, -2.0, "TailorStoneFloorV31", bevel=0.45)
    add_box(b, "EntryStep_Lower", -134.0, 134.0, -76.0, -44.0, -24.0, -10.0, "TailorStoneFloorV31", bevel=0.45)

    # 1F Weathered Loom Atelier Carpet Runner: 4 HOLLOW walnut perimeter strips around planar rug (ZERO double-sheet Z-fighting!)
    add_box(b, "Rug1F_BrdN", -74.0,  74.0, 260.0, 263.8, 0.16, 0.56, "TailorCabinetWalnut", bevel=0.10)
    add_box(b, "Rug1F_BrdS", -74.0,  74.0, 544.2, 548.0, 0.16, 0.56, "TailorCabinetWalnut", bevel=0.10)
    add_box(b, "Rug1F_BrdW", -74.0, -70.2, 264.0, 544.0, 0.16, 0.56, "TailorCabinetWalnut", bevel=0.10)
    add_box(b, "Rug1F_BrdE",  70.2,  74.0, 264.0, 544.0, 0.16, 0.56, "TailorCabinetWalnut", bevel=0.10)
    add_planar_uv_box(b, "Rug1F_Runner", (0.0, 404.0, 0.48), (140.0, 280.0, 0.62), "TailorCarpet")

    # 2F Floor Slab (Oak floorboards on top Z=355..370, Dark timber coffered 1F ceiling Z=352..355)
    add_box(b, "Floor2F_North", -W_IN, W_IN, Y_IN0, 496.0, Z_2F - SLAB_T + 3.0, Z_2F, "TailorOakFloor", bevel=0.12)
    add_box(b, "Floor2F_MidW",  -W_IN, 280.0, 496.0, 764.0, Z_2F - SLAB_T + 3.0, Z_2F, "TailorOakFloor", bevel=0.12)
    add_box(b, "Floor2F_SW",    -W_IN,  12.0, 764.0, Y_IN1, Z_2F - SLAB_T + 3.0, Z_2F, "TailorOakFloor", bevel=0.12)
    add_box(b, "Ceil2F_North",  -W_IN, W_IN, Y_IN0, 496.0, Z_2F - SLAB_T, Z_2F - SLAB_T + 3.0, "TailorBeamTimber", bevel=0.12)
    add_box(b, "Ceil2F_MidW",   -W_IN, 280.0, 496.0, 764.0, Z_2F - SLAB_T, Z_2F - SLAB_T + 3.0, "TailorBeamTimber", bevel=0.12)
    add_box(b, "Ceil2F_SW",     -W_IN,  12.0, 764.0, Y_IN1, Z_2F - SLAB_T, Z_2F - SLAB_T + 3.0, "TailorBeamTimber", bevel=0.12)

    # 1F Exposed Structural Timber Ceiling Beams (strictly butt-joined inside Crown beams & below Z=351.7 -> ZERO coplanar Z-fighting!)
    for by in (175, 345, 496):
        add_box(b, f"CeilBeam_X_{by}", -W_IN + 9.2, W_IN - 9.2, by - 9, by + 9, 336.0, 351.7, "TailorBeamTimber", bevel=0.3)
    add_box(b, "CeilBeam_X_764", -W_IN + 9.2, 280.0, 755.0, 773.0, 336.0, 351.7, "TailorBeamTimber", bevel=0.3)
    for bx in (-150, 140):
        for si, (ya, yb) in enumerate(((Y_IN0 + 9.2, 165.8), (184.2, 335.8), (354.2, 486.8), (505.2, 754.8))):
            add_box(b, f"CeilBeam_Y_{bx}_{si}", bx - 8, bx + 8, ya, yb, 340.0, 351.7, "TailorBeamTimber", bevel=0.3)

    # 2F Bespoke Fitting Salon Carpet: 4 HOLLOW perimeter border strips around carpet (ZERO sheet-on-sheet Z-fighting!)
    add_box(b, "Rug2F_BrdN", -196.0,  196.0, 188.0, 191.8, Z_2F + 0.18, Z_2F + 0.58, "TailorCabinetWalnut", bevel=0.10)
    add_box(b, "Rug2F_BrdS", -196.0,  196.0, 576.2, 580.0, Z_2F + 0.18, Z_2F + 0.58, "TailorCabinetWalnut", bevel=0.10)
    add_box(b, "Rug2F_BrdW", -196.0, -192.2, 192.0, 576.0, Z_2F + 0.18, Z_2F + 0.58, "TailorCabinetWalnut", bevel=0.10)
    add_box(b, "Rug2F_BrdE",  192.2,  196.0, 192.0, 576.0, Z_2F + 0.18, Z_2F + 0.58, "TailorCabinetWalnut", bevel=0.10)
    add_planar_uv_box(b, "Rug2F_Salon", (0.0, 384.0, Z_2F + 0.50), (384.0, 384.0, 0.62), "TailorCarpet")

    return b.finish(out_dir, lod_ratios=(1.0, 0.78, 0.52))


def build_roof(out_dir: Path):
    b = AssetBuilder("SM_TailorShop_Roof", seed=8403, ground_mud_cm=0.0, is_wall_mounted=True)
    slope = (Z_RIDGE - Z_EAVE) / W_OUT
    x_tip = 478.0
    z_tip = Z_RIDGE - x_tip * slope
    y_ro0, y_ro1 = -38.0, Y_BACK + 38.0

    # Weathered Normandy Clay/Slate Roof Tiles + Dark Timber Underside Soffit
    add_sloped_slab(b, "Tiles_W", (-x_tip, z_tip + 6), (0.0, Z_RIDGE + 6), y_ro0, y_ro1, 14.0, "TailorRoofTiles")
    add_sloped_slab(b, "Tiles_E", (0.0, Z_RIDGE + 6), (x_tip, z_tip + 6), y_ro0, y_ro1, 14.0, "TailorRoofTiles")
    add_sloped_slab(b, "Soffit_W", (-x_tip + 10, z_tip - 2.5), (0.0, Z_RIDGE - 2.5), y_ro0 + 6, y_ro1 - 6, 8.5, "TailorBeamTimber")
    add_sloped_slab(b, "Soffit_E", (0.0, Z_RIDGE - 2.5), (x_tip - 10, z_tip - 2.5), y_ro0 + 6, y_ro1 - 6, 8.5, "TailorBeamTimber")

    add_box(b, "RidgeCap", -10, 10, y_ro0 - 1.2, y_ro1 + 1.2, Z_RIDGE + 14, Z_RIDGE + 27, "TailorStoneDado", bevel=0.5)
    for fy, tag_f in ((y_ro0 + 14, "N"), (y_ro1 - 14, "S")):
        b.lathe(f"Finial_{tag_f}", (0, fy, Z_RIDGE + 23), [
            (0, 7.5), (8, 4.5), (18, 8.0), (26, 3.6), (46, 2.8), (54, 6.0), (68, 0.0)
        ], mat="TailorIron", axis="Z", sides=12)

    for by, tag_b in ((y_ro0 + 8.0, "N"), (y_ro1 - 8.0, "S")):
        b.beam(f"BargeW_{tag_b}", (-x_tip - 4, by, z_tip + 2), (-1.5, by, Z_RIDGE + 9), 12, 22, mat="TailorBeamTimber", wear=0.02)
        b.beam(f"BargeE_{tag_b}", (x_tip + 4, by, z_tip + 2), (1.5, by, Z_RIDGE + 9), 12, 22, mat="TailorBeamTimber", wear=0.02)

    # Exposed 2F Oak Scissor Roof Trusses (TrussTie at Y=255, 480, 680, 820 for Chandelier mounting!)
    b.beam("RidgePurlin", (0, Y_IN0, Z_RIDGE - 18), (0, Y_IN1, Z_RIDGE - 18), 16, 22, mat="TailorBeamTimber", wear=0.02)
    for sx in (-1, 1):
        b.beam(f"MidPurlin_{sx}", (sx * 220, Y_IN0, 828), (sx * 220, Y_IN1, 828), 14, 18, mat="TailorBeamTimber", wear=0.02)
    for ty in (255, 480, 680, 820):
        b.beam(f"TrussTie_{ty}", (-W_IN, ty, 700), (W_IN, ty, 700), 16, 18, mat="TailorBeamTimber", wear=0.02)
        b.beam(f"TrussKing_{ty}", (0, ty, 718), (0, ty, Z_RIDGE - 18), 12, 12, mat="TailorBeamTimber", wear=0.02)
        add_box(b, f"TrussIron_{ty}", -12, 12, ty - 9.2, ty + 9.2, 694, 718, "TailorIron", bevel=0.2)
        for sx in (-1, 1):
            b.beam(f"TrussRaf_{ty}_{sx}", (sx * W_IN, ty, 686), (0, ty, Z_RIDGE - 10), 13, 18, mat="TailorBeamTimber", wear=0.02)
            b.beam(f"TrussStrut_{ty}_{sx}", (0, ty, 755), (sx * 190, ty, 845), 10, 12, mat="TailorBeamTimber", wear=0.02)

    # Normandy Brick-Stone Chimney Stack on rear-East slope (cozy craft shop silhouette!)
    add_box(b, "ChimneyShaft", 245, 335, 675, 765, 680, 1085, "TailorStoneRubble", bevel=0.5)
    add_box(b, "ChimneyCap",   238, 342, 668, 772, 1085, 1104, "TailorStoneDado", bevel=0.45)
    add_box(b, "ChimneyFlue",  265, 315, 695, 745, 1104, 1136, "TailorStoneDado", bevel=0.35)

    # Front Entrance Portico Canopy (corbel supported; gable strictly tucked beneath sloped roof underside -> zero eave poke!)
    add_sloped_slab(b, "Portico_W", (-136, 316), (0, 376), -84, 4, 10.0, "TailorRoofTiles")
    add_sloped_slab(b, "Portico_E", (0, 376), (136, 316), -84, 4, 10.0, "TailorRoofTiles")
    add_gable_prism(b, "Portico_Gable", -78, -71, 118, 314, 366, "TailorBeamTimber")
    add_box(b, "Portico_Ridge", -6, 6, -86, 2.8, 380, 390, "TailorStoneDado", bevel=0.3)
    for sx in (-1, 1):
        add_box(b, f"CorbelPost_{sx}", sx * 118 - 8, sx * 118 + 8, -14, 2, 232, 304, "TailorBeamTimber")
        add_box(b, f"CorbelArm_{sx}", sx * 118 - 8, sx * 118 + 8, -76, 2, 304, 318, "TailorBeamTimber")
        b.beam(f"CorbelBrace_{sx}", (sx * 118, -10, 240), (sx * 118, -68, 308), 11, 11, mat="TailorBeamTimber", wear=0.02)

    # Signature Tailor Shop Striped Fabric Storefront Awnings over BayW & BayE display windows!
    for side, (x0, x1) in (("W", (-368.0, -162.0)), ("E", (162.0, 368.0))):
        n_stripes = 7
        sw = (x1 - x0) / n_stripes
        for i in range(n_stripes):
            xa = x0 + i * sw
            xb = xa + sw
            mat_s = "TailorFabricClaret" if i % 2 == 0 else "TailorFabricLinen"
            # Sloped awning canopy from (Y=-1, Z=328) down to (Y=-64, Z=292)
            verts = [
                (xa, -1.0, 328.0), (xb, -1.0, 328.0), (xb, -64.0, 292.0), (xa, -64.0, 292.0),
                (xa, -1.0, 325.0), (xb, -1.0, 325.0), (xb, -64.0, 289.0), (xa, -64.0, 289.0),
            ]
            faces = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
            o = b._new_mesh_obj(f"Awning_{side}_{i}", verts, faces, mat_s)
            b._bake_smooth(o, 35.0)
            b._uv_box(o, long_axis=0)
            # Scalloped front valance drop (Z=272..292)
            add_box(b, f"Valance_{side}_{i}", xa, xb, -65.0, -62.5, 272.0, 292.0, mat_s, bevel=0.15)
        # Wrought iron awning support arms, decorative scroll brackets & timber fascia trim!
        for ax in (x0 + 6.0, x1 - 6.0):
            b.beam(f"AwningArm_{side}_{int(ax)}", (ax, -2.0, 250.0), (ax, -62.0, 290.0), 3.4, 3.4, mat="TailorIron", wear=0.02)
            b.ring_torus(f"AwningScroll_{side}_{int(ax)}", (ax, -24.0, 282.0), 7.5, 1.3, mat="TailorIron", axis="X", major_segs=14, minor_segs=6)
        add_box(b, f"AwningHeader_{side}", x0 - 3, x1 + 3, -6.0, 0.0, 325.0, 334.0, "TailorBeamTimber", bevel=0.28)
        add_box(b, f"AwningTrimBar_{side}", x0 - 1, x1 + 1, -66.2, -64.4, 290.0, 293.0, "TailorBrass", bevel=0.08)

    return b.finish(out_dir, lod_ratios=(1.0, 0.72, 0.45))


def build_stair(out_dir: Path):
    b = AssetBuilder("SM_TailorShop_Stair", seed=8404, ground_mud_cm=15.0)
    f1_y0, t1, rise = 505.0, 26.5, 18.5
    for i in range(10):
        z_top = (i + 1) * rise
        ya = f1_y0 + i * t1
        yb = ya + t1
        add_box(b, f"F1_Body_{i}", 286.0, 414.0, ya, yb, 0.0, z_top - 3.6, "TailorBeamTimber", bevel=0.15)
        yb_t = 768.0 if i == 9 else (yb + 0.5)
        add_box(b, f"F1_Tread_{i}", 284.0, 415.0, ya - 2.5, yb_t, z_top - 3.6, z_top, "TailorCabinetWalnut", bevel=0.35)
        add_box(b, f"F1_Runner_{i}", 314.0, 386.0, ya - 1.5, min(yb_t, yb + 0.2), z_top, z_top + 0.7, "TailorFabricClaret", bevel=0.12)
        b.beam(f"F1_Rod_{i}", (310.0, yb - 0.8, z_top + 1.4), (390.0, yb - 0.8, z_top + 1.4), 1.4, 1.4, mat="TailorBrass", wear=0.0)

    add_box(b, "Landing_Body", 286.0, 414.0, 770.0, 894.0, 0.0, 181.4, "TailorBeamTimber", bevel=0.2)
    add_box(b, "Landing_Top", 284.0, 415.0, 768.0, 895.0, 181.4, 185.0, "TailorCabinetWalnut", bevel=0.35)
    add_box(b, "Landing_Rug", 310.0, 390.0, 792.0, 872.0, 185.0, 185.7, "TailorFabricClaret", bevel=0.15)

    # Under-stair recessed-panel linen storage cupboard doors with brass ring handles!
    for py, ph in ((615, 72), (710, 118), (825, 146)):
        add_box(b, f"UnderCabFrame_{py}", 283.2, 286.0, py - 34, py + 34, 14, ph, "TailorCabinetWalnut", bevel=0.28)
        add_box(b, f"UnderCabRec_{py}",   282.4, 283.4, py - 26, py + 26, 21, ph - 7, "TailorBeamTimber", bevel=0.18)
        add_box(b, f"UnderCabPlq_{py}",   281.8, 282.6, py - 21, py + 21, 26, ph - 12, "TailorCabinetWalnut", bevel=0.38)
        b.lathe(f"UnderEsc_{py}", (281.8, py - 27, 14 + (ph - 14) * 0.5), [(-0.4, 2.8), (0.8, 2.2)], mat="TailorBrass", axis="X", sides=12)
        b.ring_torus(f"UnderPull_{py}", (280.6, py - 27, 14 + (ph - 14) * 0.5 - 2.6), 2.4, 0.55, mat="TailorBrass", axis="X", major_segs=14, minor_segs=6)

    f2_x0, t2 = 286.0, 27.0
    for i in range(10):
        z_top = 185.0 + (i + 1) * rise
        xa = f2_x0 - (i + 1) * t2
        xb = f2_x0 - i * t2
        z_under = max(165.0, z_top - 32.0)
        add_box(b, f"F2_Body_{i}", xa, xb, 770.0, 894.0, z_under, z_top - 3.6, "TailorBeamTimber", bevel=0.15)
        add_box(b, f"F2_Tread_{i}", xa - 0.5, xb + 2.5, 768.0, 895.0, z_top - 3.6, z_top, "TailorCabinetWalnut", bevel=0.35)
        add_box(b, f"F2_Runner_{i}", xa - 0.2, xb + 1.5, 796.0, 868.0, z_top, z_top + 0.7, "TailorFabricClaret", bevel=0.12)
        b.beam(f"F2_Rod_{i}", (xa + 0.8, 792.0, z_top + 1.4), (xa + 0.8, 872.0, z_top + 1.4), 1.4, 1.4, mat="TailorBrass", wear=0.0)

    add_box(b, "StairSupportBase", 11, 33, 773.2, 793.0, 0.0, 14.0, "TailorBeamTimber", bevel=0.3)
    add_box(b, "StairSupportCol",  14, 30, 774.2, 790.0, 14.0, 344.0, "TailorBeamTimber", bevel=0.4)
    add_box(b, "StairSupportCap",  11, 33, 773.2, 793.0, 344.0, 351.4, "TailorCabinetWalnut", bevel=0.25)

    def add_newel(label, x, y, z_base, h=102.0):
        add_box(b, f"{label}_Post", x - 5.5, x + 5.5, y - 5.5, y + 5.5, z_base, z_base + h - 3.0, "TailorBeamTimber", bevel=0.45)
        add_box(b, f"{label}_Collar", x - 6.6, x + 6.6, y - 6.6, y + 6.6, z_base + h - 3.0, z_base + h + 0.5, "TailorBrass", bevel=0.2)
        add_box(b, f"{label}_CapBase", x - 7.0, x + 7.0, y - 7.0, y + 7.0, z_base + h + 0.5, z_base + h + 4.5, "TailorBeamTimber", bevel=0.4)
        add_box(b, f"{label}_CapTop", x - 4.8, x + 4.8, y - 4.8, y + 4.8, z_base + h + 4.5, z_base + h + 8.0, "TailorCabinetWalnut", bevel=0.5)

    add_newel("Newel_F1Bot", 286, 505, 0.0, 102.0)
    add_newel("Newel_Land", 286, 770, 185.0, 100.0)
    add_newel("Newel_F2Top", 16, 770, 370.0, 96.0)

    b.beam("Handrail_F1", (286, 505, 96), (286, 770, 279), 7.5, 6.0, mat="TailorCabinetWalnut", wear=0.01)
    for i in range(1, 10):
        by = 505.0 + i * t1
        bz = i * rise
        hr_z = 96.0 + (i / 10.0) * (279.0 - 96.0)
        b.beam(f"BalF1_{i}", (286, by, bz - 1.5), (286, by, hr_z), 2.4, 2.4, mat="TailorIron", wear=0.0)

    b.beam("Handrail_F2", (286, 770, 279), (16, 770, 464), 7.5, 6.0, mat="TailorCabinetWalnut", wear=0.01)
    for i in range(1, 10):
        bx = 286.0 - i * t2
        bz = 185.0 + i * rise
        hr_z = 279.0 + (i / 10.0) * (464.0 - 279.0)
        b.beam(f"BalF2_{i}", (bx, 770, bz - 1.5), (bx, 770, hr_z), 2.4, 2.4, mat="TailorIron", wear=0.0)

    add_newel("Newel_2F_NW", 280, 496, Z_2F, 96.0)
    add_newel("Newel_2F_NE", 405, 496, Z_2F, 96.0)
    add_newel("Newel_2F_Mid", 280, 764, Z_2F, 96.0)

    def add_balustrade_seg(tag, p0, p1):
        v0, v1 = Vector(p0), Vector(p1)
        dv = v1 - v0
        dist = dv.length
        dir_v = dv / dist
        q0 = v0 + dir_v * 5.5
        q1 = v1 - dir_v * 5.5
        b.beam(f"{tag}_Curb", (q0.x, q0.y, Z_2F + 4), (q1.x, q1.y, Z_2F + 4), 7.6, 7.6, mat="TailorBeamTimber", wear=0.0)
        b.beam(f"{tag}_Rail", (q0.x, q0.y, Z_2F + 90), (q1.x, q1.y, Z_2F + 90), 8.2, 6.2, mat="TailorCabinetWalnut", wear=0.0)
        n_sp = max(2, int(dist / 18.0))
        for k in range(1, n_sp):
            p = v0.lerp(v1, k / n_sp)
            b.beam(f"{tag}_Sp_{k}", (p.x, p.y, Z_2F + 7.8), (p.x, p.y, Z_2F + 86.9), 2.3, 2.3, mat="TailorIron", wear=0.0)

    add_balustrade_seg("Bal2F_N", (280, 496, 0), (405, 496, 0))
    add_balustrade_seg("Bal2F_W", (280, 496, 0), (280, 764, 0))
    add_balustrade_seg("Bal2F_S", (16, 764, 0), (280, 764, 0))

    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.28))


def build_joinery(out_dir: Path):
    b = AssetBuilder("SM_TailorShop_Joinery", seed=8405, ground_mud_cm=20.0)

    def add_subdivided_glazing(tag, x_stops, z_stops, y_lo, y_hi, bar_mat, bar_half_t=1.6, bar_y_pad=2.4, glass_mat="TailorGlass"):
        y_mid = 0.5 * (y_lo + y_hi)
        for vi, vx in enumerate(x_stops[1:-1]):
            add_box(b, f"{tag}_MulV_{vi}", vx - bar_half_t, vx + bar_half_t,
                    y_lo - bar_y_pad, y_hi + bar_y_pad, z_stops[0], z_stops[-1], bar_mat, bevel=0.10)
        for hi, hz in enumerate(z_stops[1:-1]):
            for si in range(len(x_stops) - 1):
                xa = x_stops[si] + (bar_half_t if si > 0 else 0.0)
                xb = x_stops[si + 1] - (bar_half_t if si + 1 < len(x_stops) - 1 else 0.0)
                add_box(b, f"{tag}_MulH_{hi}_{si}", xa, xb,
                        y_lo - bar_y_pad, y_hi + bar_y_pad, hz - bar_half_t, hz + bar_half_t, bar_mat, bevel=0.10)
        for zi in range(len(z_stops) - 1):
            za = z_stops[zi] + (bar_half_t if zi > 0 else 0.0)
            zb = z_stops[zi + 1] - (bar_half_t if zi + 1 < len(z_stops) - 1 else 0.0)
            for si in range(len(x_stops) - 1):
                xa = x_stops[si] + (bar_half_t if si > 0 else 0.0)
                xb = x_stops[si + 1] - (bar_half_t if si + 1 < len(x_stops) - 1 else 0.0)
                add_glass_quad_y(b, f"{tag}_Pane_{zi}_{si}", xa, xb, y_mid, za, zb, glass_mat, pad=0.16)

    def add_subdivided_glazing_x(tag, y_stops, z_stops, x_lo, x_hi, bar_mat, bar_half_t=1.6, bar_x_pad=2.4, glass_mat="TailorGlass"):
        x_mid = 0.5 * (x_lo + x_hi)
        for vi, vy in enumerate(y_stops[1:-1]):
            add_box(b, f"{tag}_MulV_{vi}", x_lo - bar_x_pad, x_hi + bar_x_pad,
                    vy - bar_half_t, vy + bar_half_t, z_stops[0], z_stops[-1], bar_mat, bevel=0.10)
        for hi, hz in enumerate(z_stops[1:-1]):
            for si in range(len(y_stops) - 1):
                ya = y_stops[si] + (bar_half_t if si > 0 else 0.0)
                yb = y_stops[si + 1] - (bar_half_t if si + 1 < len(y_stops) - 1 else 0.0)
                add_box(b, f"{tag}_MulH_{hi}_{si}", x_lo - bar_x_pad, x_hi + bar_x_pad,
                        ya, yb, hz - bar_half_t, hz + bar_half_t, bar_mat, bevel=0.10)
        for zi in range(len(z_stops) - 1):
            za = z_stops[zi] + (bar_half_t if zi > 0 else 0.0)
            zb = z_stops[zi + 1] - (bar_half_t if zi + 1 < len(z_stops) - 1 else 0.0)
            for si in range(len(y_stops) - 1):
                ya = y_stops[si] + (bar_half_t if si > 0 else 0.0)
                yb = y_stops[si + 1] - (bar_half_t if si + 1 < len(y_stops) - 1 else 0.0)
                add_glass_quad_x(b, f"{tag}_Pane_{zi}_{si}", x_mid, ya, yb, za, zb, glass_mat, pad=0.16)

    # Front Double Entrance Frame (-91..91, Z=0..306; back of stone exterior trim embedded 0.6 cm inside wall!)
    add_box(b, "DoorJamb_L", -91.0, -85.0, -2.5, Y_IN0 + 2.5, 0.4, 248.0, "TailorBeamTimber", bevel=0.30)
    add_box(b, "DoorJamb_R",  85.0,  91.0, -2.5, Y_IN0 + 2.5, 0.4, 248.0, "TailorBeamTimber", bevel=0.30)
    add_box(b, "DoorTrim_L", -103.0, -91.0, -5.5, 0.6, 0.0, 306.0, "TailorStoneDado", bevel=0.45)
    add_box(b, "DoorTrim_R",   91.0, 103.0, -5.5, 0.6, 0.0, 306.0, "TailorStoneDado", bevel=0.45)
    add_box(b, "DoorLintel", -91.0, 91.0, -3.5, Y_IN0 + 3.5, 248.0, 256.0, "TailorBeamTimber", bevel=0.35)
    add_box(b, "DoorTransJamb_L", -91.0, -85.0, -2.5, Y_IN0 + 2.5, 256.0, 306.0, "TailorBeamTimber", bevel=0.25)
    add_box(b, "DoorTransJamb_R",  85.0,  91.0, -2.5, Y_IN0 + 2.5, 256.0, 306.0, "TailorBeamTimber", bevel=0.25)
    add_box(b, "DoorHeader", -105.0, 105.0, -6.5, 0.6, 306.0, 318.0, "TailorStoneDado", bevel=0.45)
    add_subdivided_glazing("DoorTransom", [-85.0, -42.5, 0.0, 42.5, 85.0], [256.0, 281.0, 306.0], 11.2, 13.0, "TailorBeamTimber", bar_half_t=1.8, bar_y_pad=2.2, glass_mat="TailorGlass")

    # 1F Storefront Display Bays (crystal-clear single-face TailorClearGlass showcase glazing + deep Z=78.5 stage!)
    for side, (x0, x1), pad_mat in (("W", (-360.0, -170.0), "TailorFabricClaret"), ("E", (170.0, 360.0), "TailorFabricIndigo")):
        add_box(b, f"BaySillExt_{side}", x0 - 6.0, x1 + 6.0, -9.5, Y_IN0 + 1.5, 72.0, 80.0, "TailorStoneDado", bevel=0.45)
        add_box(b, f"BayHead_{side}", x0 - 6.0, x1 + 6.0, -6.0, Y_IN0 + 3.5, 285.0, 294.0, "TailorBeamTimber", bevel=0.35)
        add_box(b, f"BayJambL_{side}", x0 - 6.0, x0, -3.5, Y_IN0 + 2.5, 80.0, 285.0, "TailorBeamTimber", bevel=0.30)
        add_box(b, f"BayJambR_{side}", x1, x1 + 6.0, -3.5, Y_IN0 + 2.5, 80.0, 285.0, "TailorBeamTimber", bevel=0.30)
        # Deep 72 cm carved paneled storefront showcase stage (Z=0..78.5, fielded oak rear apron, brass edge lip!)
        add_box(b, f"BayPlinth_{side}", x0 - 4.0, x1 + 4.0, Y_IN0 - 0.5, 97.0, 0.0, 10.0, "TailorBeamTimber", bevel=0.30)
        add_box(b, f"BayBox_{side}",    x0 - 4.0, x1 + 4.0, Y_IN0 - 0.5, 95.5, 10.0, 72.5, "TailorBeamTimber", bevel=0.25)
        add_box(b, f"BayTop_{side}",    x0 - 5.0, x1 + 5.0, Y_IN0 - 0.5, 98.0, 72.5, 76.2, "TailorCabinetWalnut", bevel=0.35)
        # Fielded paneled back face (+Y=95.5..97.2) visible inside the shop + corner pilasters & brass trim!
        for px in (x0 + 2.0, 0.5 * (x0 + x1), x1 - 2.0):
            add_box(b, f"BayPil_{side}_{int(px)}", px - 3.5, px + 3.5, 95.0, 97.6, 10.0, 72.5, "TailorBeamTimber", bevel=0.20)
        for bx in (x0 + (x1 - x0) * 0.26, x0 + (x1 - x0) * 0.74):
            add_box(b, f"BayPanM_{side}_{int(bx)}", bx - 36.0, bx + 36.0, 95.3, 96.8, 18.0, 64.0, "TailorCabinetWalnut", bevel=0.24)
            add_box(b, f"BayPanF_{side}_{int(bx)}", bx - 29.0, bx + 29.0, 96.4, 97.5, 24.0, 58.0, "TailorBeamTimber", bevel=0.20)
        add_box(b, f"BayBrassTrim_{side}", x0 - 3.0, x1 + 3.0, 97.2, 98.4, 71.0, 72.4, "TailorBrass", bevel=0.06)
        add_box(b, f"BayPad_{side}", x0, x1, Y_IN0 + 1.5, 94.5, 76.25, 78.5, pad_mat, bevel=0.22)
        # Brass edging rail framing the velvet boutique display deck
        add_box(b, f"BayPadRailS_{side}", x0, x1, 93.8, 95.2, 76.25, 79.0, "TailorBrass", bevel=0.08)
        add_box(b, f"BayTransomBar_{side}", x0, x1, 6.5, 17.5, 232.0, 239.0, "TailorBeamTimber", bevel=0.25)
        xm1 = x0 + (x1 - x0) / 3.0
        xm2 = x0 + (x1 - x0) * 2.0 / 3.0
        add_subdivided_glazing(f"BayLow_{side}", [x0, xm1, xm2, x1], [80.0, 232.0], 11.2, 13.0, "TailorBeamTimber", bar_half_t=1.8, bar_y_pad=2.2, glass_mat="TailorClearGlass")
        add_subdivided_glazing(f"BayTop_{side}", [x0, xm1, xm2, x1], [239.0, 285.0], 11.2, 13.0, "TailorBeamTimber", bar_half_t=1.8, bar_y_pad=2.2, glass_mat="TailorClearGlass")

    # Fixed windows: N2C, W2N, S1L (single-plane glazing -> zero double-translucent haze or flicker!)
    add_box(b, "N2C_Sill", -62.0, 62.0, -8.5, Y_IN0 + 4.5, 468.0, 476.0, "TailorStoneDado", bevel=0.35)
    add_box(b, "N2C_Head", -62.0, 62.0, -6.0, Y_IN0 + 3.5, 620.0, 630.0, "TailorBeamTimber", bevel=0.35)
    add_box(b, "N2C_JambL", -62.0, -56.0, -3.5, Y_IN0 + 2.5, 476.0, 620.0, "TailorBeamTimber", bevel=0.25)
    add_box(b, "N2C_JambR",  56.0,  62.0, -3.5, Y_IN0 + 2.5, 476.0, 620.0, "TailorBeamTimber", bevel=0.25)
    add_subdivided_glazing("N2C", [-56.0, 0.0, 56.0], [476.0, 548.0, 620.0], 11.2, 13.0, "TailorBeamTimber", bar_half_t=1.8, bar_y_pad=2.2)

    add_box(b, "W2N_Sill", -W_OUT - 8.5, -W_IN + 4.5, 260.0, 410.0, 448.0, 456.0, "TailorStoneDado", bevel=0.35)
    add_box(b, "W2N_Head", -W_OUT - 6.0, -W_IN + 3.5, 260.0, 410.0, 610.0, 618.0, "TailorBeamTimber", bevel=0.35)
    add_box(b, "W2N_JambL", -W_OUT - 3.5, -W_IN + 2.5, 260.0, 266.0, 456.0, 610.0, "TailorBeamTimber", bevel=0.25)
    add_box(b, "W2N_JambR", -W_OUT - 3.5, -W_IN + 2.5, 404.0, 410.0, 456.0, 610.0, "TailorBeamTimber", bevel=0.25)
    add_subdivided_glazing_x("W2N", [266.0, 335.0, 404.0], [456.0, 533.0, 610.0], -W_OUT + 11.2, -W_OUT + 13.0, "TailorBeamTimber", bar_half_t=1.8, bar_x_pad=2.2)

    add_box(b, "S1L_Sill", 299.0, 401.0, Y_IN1 - 4.5, Y_BACK + 8.0, 203.0, 211.0, "TailorStoneDado", bevel=0.35)
    add_box(b, "S1L_Head", 299.0, 401.0, Y_IN1 - 3.5, Y_BACK + 5.5, 338.0, 347.0, "TailorBeamTimber", bevel=0.35)
    add_box(b, "S1L_JambL", 299.0, 305.0, Y_IN1 - 2.5, Y_BACK + 3.5, 211.0, 338.0, "TailorBeamTimber", bevel=0.25)
    add_box(b, "S1L_JambR", 395.0, 401.0, Y_IN1 - 2.5, Y_BACK + 3.5, 211.0, 338.0, "TailorBeamTimber", bevel=0.25)
    add_subdivided_glazing("S1L", [305.0, 350.0, 395.0], [211.0, 274.5, 338.0], Y_IN1 + 11.2, Y_IN1 + 13.0, "TailorBeamTimber", bar_half_t=1.8, bar_y_pad=2.2)

    # All 5 Interactive AColdSteelWindow Surrounds (exact Bakery 11 cm pintle seat + 7.5 cm interior sill ledge + rebated weather-stop!)
    # Closed casement sash sits at 5.7..10.4 cm outside outer wall face -> clears WinJL/JR (5.0 cm), WinHead (5.4 cm) & WinStop (4.6 cm)
    # while lapping 0.9 cm over WinStop on all 4 sides -> ZERO daylight gap when closed, ZERO clipping at 0..96 deg open!
    for name, wall, cu, zs, zh, w in INTERACTIVE_WINDOWS:
        u0, u1 = cu - w * 0.5, cu + w * 0.5
        if wall in ("N", "S"):
            sill_y0, sill_y1 = (-9.5, Y_IN0 + 7.5) if wall == "N" else (Y_IN1 - 7.5, Y_BACK + 9.5)
            head_y0, head_y1 = (-5.4, Y_IN0 + 5.5) if wall == "N" else (Y_IN1 - 5.5, Y_BACK + 5.4)
            jamb_y0, jamb_y1 = (-5.0, Y_IN0 + 5.0) if wall == "N" else (Y_IN1 - 5.0, Y_BACK + 5.0)
            stop_y0, stop_y1 = (-4.6, 2.0)         if wall == "N" else (Y_BACK - 2.0, Y_BACK + 4.6)
            add_box(b, f"WinSill_{name}", u0 - 6.0, u1 + 6.0, sill_y0, sill_y1, zs - 7.0, zs, "TailorStoneDado", bevel=0.35)
            add_box(b, f"WinHead_{name}", u0 - 6.0, u1 + 6.0, head_y0, head_y1, zh, zh + 9.0, "TailorBeamTimber", bevel=0.35)
            add_box(b, f"WinJL_{name}",   u0 - 6.0, u0,       jamb_y0, jamb_y1, zs, zh, "TailorBeamTimber", bevel=0.22)
            add_box(b, f"WinJR_{name}",   u1,       u1 + 6.0, jamb_y0, jamb_y1, zs, zh, "TailorBeamTimber", bevel=0.22)
            # Inner rebated weather-stop sealing the closed casement perimeter (strictly behind closed sash!)
            add_box(b, f"WinStopL_{name}", u0,       u0 + 2.6, stop_y0, stop_y1, zs,       zh,       "TailorBeamTimber", bevel=0.12)
            add_box(b, f"WinStopR_{name}", u1 - 2.6, u1,       stop_y0, stop_y1, zs,       zh,       "TailorBeamTimber", bevel=0.12)
            add_box(b, f"WinStopT_{name}", u0 + 2.6, u1 - 2.6, stop_y0, stop_y1, zh - 2.0, zh,       "TailorBeamTimber", bevel=0.12)
            add_box(b, f"WinStopB_{name}", u0 + 2.6, u1 - 2.6, stop_y0, stop_y1, zs,       zs + 1.8, "TailorBeamTimber", bevel=0.12)
        else:
            sill_x0, sill_x1 = (-W_OUT - 9.5, -W_IN + 7.5) if wall == "W" else (W_IN - 7.5, W_OUT + 9.5)
            head_x0, head_x1 = (-W_OUT - 5.4, -W_IN + 5.5) if wall == "W" else (W_IN - 5.5, W_OUT + 5.4)
            jamb_x0, jamb_x1 = (-W_OUT - 5.0, -W_IN + 5.0) if wall == "W" else (W_IN - 5.0, W_OUT + 5.0)
            stop_x0, stop_x1 = (-W_OUT - 4.6, -W_OUT + 2.0) if wall == "W" else (W_OUT - 2.0, W_OUT + 4.6)
            add_box(b, f"WinSill_{name}", sill_x0, sill_x1, u0 - 6.0, u1 + 6.0, zs - 7.0, zs, "TailorStoneDado", bevel=0.35)
            add_box(b, f"WinHead_{name}", head_x0, head_x1, u0 - 6.0, u1 + 6.0, zh, zh + 9.0, "TailorBeamTimber", bevel=0.35)
            add_box(b, f"WinJL_{name}",   jamb_x0, jamb_x1, u0 - 6.0, u0,       zs, zh, "TailorBeamTimber", bevel=0.22)
            add_box(b, f"WinJR_{name}",   jamb_x0, jamb_x1, u1,       u1 + 6.0, zs, zh, "TailorBeamTimber", bevel=0.22)
            add_box(b, f"WinStopL_{name}", stop_x0, stop_x1, u0,       u0 + 2.6, zs,       zh,       "TailorBeamTimber", bevel=0.12)
            add_box(b, f"WinStopR_{name}", stop_x0, stop_x1, u1 - 2.6, u1,       zs,       zh,       "TailorBeamTimber", bevel=0.12)
            add_box(b, f"WinStopT_{name}", stop_x0, stop_x1, u0 + 2.6, u1 - 2.6, zh - 2.0, zh,       "TailorBeamTimber", bevel=0.12)
            add_box(b, f"WinStopB_{name}", stop_x0, stop_x1, u0 + 2.6, u1 - 2.6, zs,       zs + 1.8, "TailorBeamTimber", bevel=0.12)

    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.25))


def build_door_leaf(out_dir: Path, side: str):
    assert side in ("L", "R")
    sgn = 1.0 if side == "L" else -1.0
    w, h, t, z0_clr = 84.5, 247.4, 5.8, 1.2
    b = AssetBuilder(f"SM_TailorShop_DoorLeaf_{side}", seed=8410 + (0 if side == "L" else 1), ground_mud_cm=32.0)

    def ybox(lbl, y_a, y_b, x0, x1, z0, z1, mat, bev=0.25):
        lo, hi = sorted((sgn * y_a, sgn * y_b))
        return add_box(b, lbl, x0, x1, lo, hi, z0, z1, mat, bevel=bev)

    ybox("StileHinge", 0.0, 14.0, -t * 0.5, t * 0.5, z0_clr, h, "TailorBeamTimber")
    ybox("StileMeet", w - 14.0, w, -t * 0.5, t * 0.5, z0_clr, h, "TailorBeamTimber")
    ybox("RailBot", 14.0, w - 14.0, -t * 0.5, t * 0.5, z0_clr, 28.0, "TailorBeamTimber")
    ybox("RailMid", 14.0, w - 14.0, -t * 0.5, t * 0.5, 132.0, 152.0, "TailorBeamTimber")
    ybox("RailTop", 14.0, w - 14.0, -t * 0.5, t * 0.5, 222.0, h, "TailorBeamTimber")
    ybox("LowPanel", 14.0, w - 14.0, -1.6, 1.6, 28.0, 132.0, "TailorCabinetWalnut", bev=0.2)
    ym, bt = w * 0.5, 1.4
    ybox("GlassMulV", ym - bt, ym + bt, -1.8, 1.8, 152.0, 222.0, "TailorBeamTimber", bev=0.1)
    ybox("GlassMulH_L", 14.0, ym - bt, -1.8, 1.8, 185.5, 188.5, "TailorBeamTimber", bev=0.1)
    ybox("GlassMulH_R", ym + bt, w - 14.0, -1.8, 1.8, 185.5, 188.5, "TailorBeamTimber", bev=0.1)
    for zi, (za, zb) in enumerate(((152.0, 185.5), (188.5, 222.0))):
        for si, (ya, yb) in enumerate(((14.0, ym - bt), (ym + bt, w - 14.0))):
            lo_y, hi_y = sorted((sgn * ya, sgn * yb))
            add_glass_quad_x(b, f"GlassPane_{zi}_{si}", 0.0, lo_y, hi_y, za, zb, "TailorGlass", pad=0.16)
    for hz in (20.0, 142.0, 234.0):
        ybox(f"StrapF_{int(hz)}", 0.8, 38.0, -t * 0.5 - 0.9, -t * 0.5, hz - 2.8, hz + 2.8, "TailorIron", bev=0.15)
        ybox(f"StrapB_{int(hz)}", 0.8, 38.0,  t * 0.5,        t * 0.5 + 0.9, hz - 2.8, hz + 2.8, "TailorIron", bev=0.15)
    for fx in (-1.0, 1.0):
        b.lathe(f"Escutcheon_{int(fx)}", (fx * (t * 0.5 + 0.5), sgn * (w - 11.0), 108.0),
                [(-0.5, 4.8), (0.8, 4.0), (1.2, 2.0)], mat="TailorBrass", axis="X", sides=14)
        b.ring_torus(f"PullRing_{int(fx)}", (fx * (t * 0.5 + 3.0), sgn * (w - 11.0), 102.0),
                     4.6, 0.85, mat="TailorBrass", axis="X", major_segs=18, minor_segs=8)
    b.add_collider((0.0, sgn * w * 0.5, h * 0.5), (t + 2.0, w, h))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


def build_trade_sign(out_dir: Path):
    """Hanging wrought-iron bracket + carved oak guild sign with planar 0..1 UVs on both sides!"""
    b = AssetBuilder("SM_TailorShop_TradeSign", seed=8412, ground_mud_cm=0.0, is_wall_mounted=True)
    # Wall plate at Y=0, arm extends out to Y=-108 (outward in front of wall!)
    add_box(b, "WallPlate", -6.0, 6.0, -3.5, 0.5, -28.0, 28.0, "TailorIron", bevel=0.3)
    b.beam("TopArm", (0, -2.0, 16.0), (0, -108.0, 16.0), 4.2, 4.2, mat="TailorIron", wear=0.02)
    b.beam("Brace",  (0, -2.0, -20.0), (0, -68.0, 16.0), 3.4, 3.4, mat="TailorIron", wear=0.02)
    b.ring_torus("ScrollA", (0, -34.0, 6.0), 9.0, 1.6, mat="TailorIron", axis="X", major_segs=16, minor_segs=8)
    b.ring_torus("ScrollB", (0, -104.0, 22.0), 5.5, 1.5, mat="TailorIron", axis="X", major_segs=14, minor_segs=8)
    # Hanging rings
    for ry in (-32.0, -88.0):
        b.ring_torus(f"RingT_{int(-ry)}", (0, ry, 10.5), 4.0, 1.1, mat="TailorIron", axis="Y", major_segs=14, minor_segs=6)
        b.ring_torus(f"RingB_{int(-ry)}", (0, ry, 4.0),  4.0, 1.1, mat="TailorIron", axis="X", major_segs=14, minor_segs=6)
    # Oak sign frame & double-sided planar-UV sign face (80 x 80 cm hanging from Z=-82..0)
    add_box(b, "FrameTop", -3.4, 3.4, -102.0, -18.0, -4.0, 2.0, "TailorBeamTimber", bevel=0.25)
    add_box(b, "FrameBot", -3.4, 3.4, -102.0, -18.0, -84.0, -78.0, "TailorBeamTimber", bevel=0.25)
    add_box(b, "FrameL",   -3.4, 3.4, -102.0, -96.0, -78.0, -4.0, "TailorBeamTimber", bevel=0.25)
    add_box(b, "FrameR",   -3.4, 3.4, -24.0,  -18.0, -78.0, -4.0, "TailorBeamTimber", bevel=0.25)
    add_planar_uv_box(b, "SignBoard", (0.0, -60.0, -41.0), (4.2, 72.0, 74.0), "TailorTradeSign")
    return b.finish(out_dir, lod_ratios=(1.0, 0.60, 0.30))


# ==============================================================================
# 2. BESPOKE TAILOR ATELIER SHOWROOM FIXTURES (12 MESHES, Z_min == 0.0!)
# ==============================================================================

def build_armor_stand(out_dir: Path):
    """Hero two-tier octagonal walnut & brass display plinth with slim museum armature column for full plate ensembles.
    Plinth top Z=24.0 (boots & gauntlets), slim shaft through inner-leg gap (Z=24..96),
    compact internal shoulder yoke strictly inside torso cavity (|X|<=11, Z=148..152.5), neck finial at Z=174.
    """
    b = AssetBuilder("SM_TailorShop_ArmorStand", seed=8420, ground_mud_cm=10.0)
    # Stepped octagonal base plinth (Z=0..24)
    b.lathe("PlinthBot", (0, 0, 0.0), [(0.0, 56.0), (10.0, 56.0), (12.0, 52.0)], mat="TailorBeamTimber", axis="Z", sides=8, cap_mat="TailorBeamTimber")
    b.lathe("PlinthMid", (0, 0, 12.0), [(0.0, 48.0), (10.0, 48.0), (12.0, 45.0)], mat="TailorCabinetWalnut", axis="Z", sides=8, cap_mat="TailorFabricClaret")
    b.ring_torus("PlinthBrass", (0, 0, 23.6), 44.5, 1.2, mat="TailorBrass", axis="Z", major_segs=16, minor_segs=6)
    # Slim turned walnut museum display column at Y=+2.0 (clears inner boots, inner thighs, pelvis & helmet cavity!)
    b.lathe("CenterPost", (0, 2.0, 24.0), [
        (0.0, 7.2), (3.5, 6.2), (7.0, 3.6), (11.0, 2.2),
        (36.0, 1.85), (68.0, 1.75), (76.0, 2.4),
        (124.0, 2.4), (132.0, 2.6), (144.0, 2.2), (148.0, 2.6), (150.0, 0.0)
    ], mat="TailorCabinetWalnut", axis="Z", sides=14)
    b.ring_torus("PostBrassCollar", (0, 2.0, 25.0), 6.8, 0.9, mat="TailorBrass", axis="Z", major_segs=14, minor_segs=6)
    # Compact internal shoulder hanger strictly concealed inside cuirass/tunic/plate-carrier torso cavity (|X|<=11, Z=136..140 -> 0 protrusion on all 3 stands!)
    add_box(b, "ShoulderBar", -11.0, 11.0, 0.2, 3.8, 136.0, 140.0, "TailorCabinetWalnut", bevel=0.3)
    b.add_collider((0, 0, 82.0), (96.0, 96.0, 164.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.25))


def _add_multiplank_top(b: AssetBuilder, tag: str, x0, x1, y0, y1, z0, z1, n_planks=4, mat="TailorCabinetWalnut", border_mat="TailorBeamTimber"):
    """Bakery/Herbalist R2-grade multi-plank beveled oiled-oak tabletop with mitered walnut apron molding."""
    h = z1 - z0
    cz = 0.5 * (z0 + z1)
    # Mitered perimeter trim lip slightly proud below slab
    add_box(b, f"{tag}_TrimF", x0 + 0.8, x1 - 0.8, y0, y0 + 2.4, z0 - 1.4, z0 + 0.2, border_mat, bevel=0.18)
    add_box(b, f"{tag}_TrimB", x0 + 0.8, x1 - 0.8, y1 - 2.4, y1, z0 - 1.4, z0 + 0.2, border_mat, bevel=0.18)
    add_box(b, f"{tag}_TrimL", x0, x0 + 2.4, y0, y1, z0 - 1.4, z0 + 0.2, border_mat, bevel=0.18)
    add_box(b, f"{tag}_TrimR", x1 - 2.4, x1, y0, y1, z0 - 1.4, z0 + 0.2, border_mat, bevel=0.18)
    # Individual beveled planks along X with crisp 0.28 cm plank groove reveals!
    span_y = y1 - y0
    pw = span_y / float(n_planks)
    for pi in range(n_planks):
        py0 = y0 + pi * pw + (0.14 if pi > 0 else 0.0)
        py1 = y0 + (pi + 1) * pw - (0.14 if pi < n_planks - 1 else 0.0)
        b.plank(f"{tag}_Plank_{pi}", (0.5 * (x0 + x1), 0.5 * (py0 + py1), cz),
                (x1 - x0, py1 - py0, h), mat=mat, wear=0.05, endgrain=False)


def _add_cup_pull(b: AssetBuilder, tag: str, cx, y_face, cz, axis_sign=-1.0):
    """Sculpted antique-bronze drawer cup pull with beveled backplate & twin rivets."""
    # axis_sign=-1 means front face faces -Y (customer/viewer side)
    ys = axis_sign
    add_box(b, f"{tag}_Plate", cx - 5.2, cx + 5.2,
            min(y_face, y_face + ys * 0.7), max(y_face, y_face + ys * 0.7),
            cz - 2.2, cz + 2.2, "TailorBrass", bevel=0.10)
    b.bolt((cx - 3.8, y_face + ys * 0.8, cz), axis="Y", radius_cm=0.55, height_cm=0.35, mat="TailorBrass")
    b.bolt((cx + 3.8, y_face + ys * 0.8, cz), axis="Y", radius_cm=0.55, height_cm=0.35, mat="TailorBrass")
    pts = [
        (cx - 3.0, y_face + ys * 0.4, cz + 0.5),
        (cx - 2.2, y_face + ys * 2.5, cz - 0.8),
        (cx,       y_face + ys * 2.9, cz - 1.4),
        (cx + 2.2, y_face + ys * 2.5, cz - 0.8),
        (cx + 3.0, y_face + ys * 0.4, cz + 0.5),
    ]
    b.tube(f"{tag}_Bail", pts, 0.55, mat="TailorBrass", sides=8)


def _add_ribbed_spool(b: AssetBuilder, tag: str, x, y, z0, h_tot, r_flange, thread_mat):
    """Turned walnut sewing spool with 7 concentric wound thread ribs (zero smooth cylinder look!)."""
    r_core = r_flange * 0.58
    b.lathe(f"{tag}_Wood", (x, y, z0), [
        (0.0, r_flange), (0.8, r_flange), (1.3, r_core),
        (h_tot - 1.3, r_core), (h_tot - 0.8, r_flange), (h_tot, r_flange)
    ], mat="TailorBeamTimber", axis="Z", sides=16, cap_mat="TailorCabinetWalnut")
    prof = []
    n_ribs = 7
    z_a, z_b = 1.35, h_tot - 1.35
    r_th = r_flange * 0.88
    for ri in range(n_ribs):
        t0 = ri / n_ribs
        tm = (ri + 0.5) / n_ribs
        t1 = (ri + 1.0) / n_ribs
        if ri == 0:
            prof.append((z_a, r_th * 0.86))
        prof.append((z_a + (z_b - z_a) * tm, r_th))
        prof.append((z_a + (z_b - z_a) * t1, r_th * 0.87))
    b.lathe(f"{tag}_Thread", (x, y, z0), prof, mat=thread_mat, axis="Z", sides=16)


def _add_folded_cloth_pillow(b: AssetBuilder, tag: str, cx, cy, z0, sx, sy, sz, mat):
    """Softly pillowed folded fabric parcel via thick_grid (rounded arched fold spine, zero sharp blockout cube!)."""
    nx, ny = 8, 6
    grid = []
    for ix in range(nx):
        u = ix / (nx - 1) - 0.5
        row = []
        for iy in range(ny):
            v = iy / (ny - 1) - 0.5
            # Soft crown arch + rounded tucked edges
            edge_x = math.cos(u * math.pi)
            edge_y = math.cos(v * math.pi)
            crown = (edge_x * edge_y) ** 0.55
            # Slight diagonal hand-folded crease ripple
            fold = 0.14 * math.sin((u * 2.4 + v * 1.1) * math.pi)
            z = z0 + sz * (0.28 + 0.72 * crown) + fold
            row.append((cx + u * sx, cy + v * sy, z))
        grid.append(row)
    b.thick_grid(tag, grid, thick_cm=max(0.8, sz * 0.55), mat=mat)


def _add_tailor_shears_3d(b: AssetBuilder, tag: str, cx, cy, z0, yaw_deg=0.0, scale=1.0):
    """Sculpted brass & forged-iron master tailor shears with curved ergonomic finger bows & tapered blades."""
    b.push_xform((cx, cy, z0), (0.0, 0.0, yaw_deg))
    s = scale
    # Two crossed tapered forged-steel blades meeting at brass pivot screw (0, 0)
    b.beam(f"{tag}_BlA", (-4.0 * s, -0.8 * s, 0.45 * s), (12.5 * s,  1.2 * s, 0.45 * s), 1.35 * s, 0.35 * s, mat="TailorIron", wear=0.0, endgrain=False)
    b.beam(f"{tag}_BlB", (-4.0 * s,  0.8 * s, 0.85 * s), (12.5 * s, -1.2 * s, 0.85 * s), 1.35 * s, 0.35 * s, mat="TailorIron", wear=0.0, endgrain=False)
    # Curved antique-brass shanks & asymmetric thumb/finger loops
    b.tube(f"{tag}_ShkA", [(-3.5 * s, -0.8 * s, 0.45 * s), (-7.5 * s, -2.2 * s, 0.55 * s), (-9.8 * s, -2.8 * s, 0.55 * s)], 0.48 * s, mat="TailorBrass", sides=8)
    b.tube(f"{tag}_ShkB", [(-3.5 * s,  0.8 * s, 0.85 * s), (-7.2 * s,  2.2 * s, 0.85 * s), (-9.2 * s,  2.8 * s, 0.85 * s)], 0.48 * s, mat="TailorBrass", sides=8)
    b.ring_torus(f"{tag}_BowThumb", (-11.6 * s, -3.2 * s, 0.55 * s), 2.1 * s, 0.42 * s, mat="TailorBrass", axis="Z", major_segs=16, minor_segs=8)
    b.ring_torus(f"{tag}_BowFing",  (-11.4 * s,  3.2 * s, 0.85 * s), 2.6 * s, 0.45 * s, mat="TailorBrass", axis="Z", major_segs=16, minor_segs=8)
    b.lathe(f"{tag}_Pivot", (0.5 * s, 0.0, 0.1 * s), [(0.0, 0.9 * s), (1.25 * s, 0.9 * s), (1.45 * s, 0.0)], mat="TailorBrass", axis="Z", sides=12)
    b.pop_xform()


def _add_scrolled_corbel(b: AssetBuilder, tag: str, x, y_wall, z_top, proj_y=26.0, drop_z=24.0):
    """Forged-iron curved S-scroll wall bracket (cubic Bezier sweep, replaces straight diagonal wood stick!)."""
    # Wall cleat backplate + decorative scrolled iron strut + inner C-volute
    add_box(b, f"{tag}_Plate", x - 2.2, x + 2.2, y_wall - 1.6, y_wall, z_top - drop_z - 2.0, z_top + 1.0, "TailorIron", bevel=0.18)
    b.bolt((x, y_wall - 1.9, z_top - 4.0), axis="Y", radius_cm=0.65, height_cm=0.45, mat="TailorBrass")
    b.bolt((x, y_wall - 1.9, z_top - drop_z + 2.0), axis="Y", radius_cm=0.65, height_cm=0.45, mat="TailorBrass")
    pts_main = props_geom.sample_beziers(
        (x, y_wall - 1.2, z_top - drop_z + 2.0),
        [((x, y_wall - proj_y * 0.45, z_top - drop_z * 0.72),
          (x, y_wall - proj_y * 0.72, z_top - drop_z * 0.18),
          (x, y_wall - proj_y, z_top - 0.6))],
        steps_per_seg=12,
    )
    b.tube(f"{tag}_Arch", pts_main, 1.15, mat="TailorIron", sides=10)
    pts_curl = props_geom.sample_beziers(
        (x, y_wall - proj_y * 0.52, z_top - drop_z * 0.44),
        [((x, y_wall - proj_y * 0.25, z_top - drop_z * 0.48),
          (x, y_wall - proj_y * 0.16, z_top - drop_z * 0.14),
          (x, y_wall - proj_y * 0.36, z_top - 2.0))],
        steps_per_seg=10,
    )
    b.tube(f"{tag}_Volute", pts_curl, 0.75, mat="TailorBrass", sides=8)


def build_mannequin(out_dir: Path):
    """R3 Sculpted French Dressmaker's Form: 28-sided hourglass canvas-linen bust w/ stitched princess seams,
    woven waist tape, fluted antique-bronze neck finial & scrolled turned-walnut tripod pedestal."""
    b = AssetBuilder("SM_TailorShop_Mannequin", seed=8421, ground_mud_cm=10.0)
    # Turned baluster central column & collar (Z=14..78)
    b.lathe("Hub", (0, 0, 12.0), [
        (0.0, 4.2), (3.0, 6.8), (8.0, 7.6), (13.0, 5.4), (18.0, 6.2), (24.0, 3.6), (62.0, 3.2), (66.0, 4.4)
    ], mat="TailorBeamTimber", axis="Z", sides=20)
    b.ring_torus("HeightCollar", (0, 0, 54.0), 3.6, 0.85, mat="TailorBrass", axis="Z", major_segs=18, minor_segs=8)
    b.lathe("WingBolt", (4.2, 0.0, 54.0), [(0.0, 0.7), (2.2, 0.7), (3.0, 1.5)], mat="TailorBrass", axis="X", sides=10)
    # 3 Curved scrolled cabriole tripod legs with antique-bronze claw sabots
    for k in range(3):
        a = math.radians(k * 120.0 + 30.0)
        ca, sa = math.cos(a), math.sin(a)
        pts = props_geom.sample_beziers(
            (ca * 5.2, sa * 5.2, 22.0),
            [((ca * 13.5, sa * 13.5, 20.0), (ca * 17.5, sa * 17.5, 9.5), (ca * 24.5, sa * 24.5, 2.2))],
            steps_per_seg=10,
        )
        b.tube(f"Leg_{k}", pts, 2.05, mat="TailorCabinetWalnut", sides=12)
        b.lathe(f"Foot_{k}", (ca * 24.5, sa * 24.5, 0.0), [(0.0, 3.1), (2.2, 2.8), (3.6, 2.1)], mat="TailorBrass", axis="Z", sides=14)
    # Sculpted 28-sided anatomical hourglass dressmaker canvas-linen torso (Z=76..150)
    b.lathe("LinenTorso", (0, 0, 76.0), [
        (0.0, 15.8), (5.0, 17.8), (12.0, 18.2), (20.0, 14.6), (26.0, 13.0), (34.0, 15.4),
        (44.0, 18.0), (54.0, 19.4), (62.0, 17.2), (68.0, 11.2), (71.5, 7.4), (74.5, 6.2)
    ], mat="TailorCanvasLinen", axis="Z", sides=28, cap_mat="TailorBeamTimber")
    # Dark braided couture fitting waist tape & princess-seam tailor marker bands!
    b.ring_torus("WaistTape", (0, 0, 102.0), 13.15, 0.42, mat="TailorFabricClaret", axis="Z", major_segs=28, minor_segs=6)
    b.ring_torus("HipTape",   (0, 0, 88.0),  18.25, 0.36, mat="TailorFabricIndigo", axis="Z", major_segs=28, minor_segs=6)
    b.ring_torus("HemTrim",   (0, 0, 76.4),  15.90, 0.55, mat="TailorBeamTimber",   axis="Z", major_segs=24, minor_segs=6)
    # Turned fluted antique-bronze neck cap & ornate acorn finial (Z=150..165)
    b.lathe("NeckFinial", (0, 0, 150.0), [
        (0.0, 6.8), (2.0, 6.4), (3.5, 5.0), (6.5, 3.9), (9.5, 5.4), (12.5, 4.2), (15.0, 0.3)
    ], mat="TailorBrass", axis="Z", sides=20)
    b.ring_torus("NeckRing", (0, 0, 150.5), 6.7, 0.55, mat="TailorBrass", axis="Z", major_segs=20, minor_segs=8)
    b.add_collider((0, 0, 82.0), (48.0, 48.0, 164.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.25))


def build_bolt_rack(out_dir: Path):
    """R3 Normandy Apothecary Cloth-Bolt Cabinet (188 x 54 x 236 cm): lower fielded drawers w/ bronze cup pulls,
    fluted pilasters, stepped cornice, brass shelf label plaques, spiraled bolts & cascading draped cloth swags!"""
    b = AssetBuilder("SM_TailorShop_BoltRack", seed=8422, ground_mud_cm=10.0)
    w_half, d_half, h_tot = 90.0, 26.0, 236.0
    # Stepped plinth base + carcass + fluted side/center pilasters + multi-tier crown cornice
    add_box(b, "Plinth",     -w_half - 1.5, w_half + 1.5, -d_half - 1.5, d_half + 1.0, 0.0, 9.5, "TailorBeamTimber", bevel=0.30)
    add_box(b, "PlinthMold", -w_half - 0.5, w_half + 0.5, -d_half - 0.6, d_half + 0.5, 9.5, 12.0, "TailorCabinetWalnut", bevel=0.18)
    add_box(b, "SideL",  -w_half, -w_half + 5.2, -d_half, d_half, 12.0, h_tot - 12.0, "TailorBeamTimber", bevel=0.22)
    add_box(b, "SideR",   w_half - 5.2, w_half,  -d_half, d_half, 12.0, h_tot - 12.0, "TailorBeamTimber", bevel=0.22)
    add_box(b, "MidDiv", -2.6, 2.6, -d_half + 1.5, d_half - 2.0, 12.0, h_tot - 12.0, "TailorBeamTimber", bevel=0.18)
    add_box(b, "Back",   -w_half + 5.0, w_half - 5.0, d_half - 3.2, d_half, 12.0, h_tot - 12.0, "TailorBeamTimber", bevel=0.15)
    # Fluted front pilasters with bronze studs & capitals
    for px in (-w_half + 2.6, 0.0, w_half - 2.6):
        add_box(b, f"Pil_{int(px)}", px - 3.2, px + 3.2, -d_half - 1.4, -d_half + 0.5, 12.0, h_tot - 12.0, "TailorCabinetWalnut", bevel=0.22)
        add_box(b, f"PilCap_{int(px)}", px - 4.0, px + 4.0, -d_half - 2.2, -d_half + 0.5, h_tot - 18.0, h_tot - 12.0, "TailorBeamTimber", bevel=0.22)
        b.bolt((px, -d_half - 2.4, h_tot - 15.0), axis="Y", radius_cm=0.85, height_cm=0.55, mat="TailorBrass")
    # Multi-tier crown cornice + brass frieze accent
    add_box(b, "CorniceLo", -w_half - 2.0, w_half + 2.0, -d_half - 2.5, d_half + 1.0, h_tot - 12.0, h_tot - 7.0, "TailorCabinetWalnut", bevel=0.25)
    add_box(b, "CorniceHi", -w_half - 4.5, w_half + 4.5, -d_half - 5.0, d_half + 1.2, h_tot - 7.0, h_tot, "TailorBeamTimber", bevel=0.40)
    add_box(b, "CorniceBrass", -w_half - 1.0, w_half + 1.0, -d_half - 3.0, -d_half - 2.2, h_tot - 8.2, h_tot - 7.0, "TailorBrass", bevel=0.06)

    # Lower double fielded-panel drawers (Z=12..46) with antique-bronze cup pulls (replaces bare floor cubby!)
    add_box(b, "DrawerTop", -w_half + 5.0, w_half - 5.0, -d_half + 0.5, d_half - 3.0, 46.0, 49.5, "TailorCabinetWalnut", bevel=0.22)
    for bx in (-44.0, 44.0):
        add_box(b, f"DrwBox_{int(bx)}", bx - 39.0, bx + 39.0, -d_half + 1.0, d_half - 4.0, 12.5, 45.8, "TailorBeamTimber", bevel=0.18)
        add_box(b, f"DrwMold_{int(bx)}", bx - 36.0, bx + 36.0, -d_half - 0.4, -d_half + 1.2, 16.0, 42.5, "TailorCabinetWalnut", bevel=0.22)
        add_box(b, f"DrwFld_{int(bx)}", bx - 30.0, bx + 30.0, -d_half - 1.1, -d_half - 0.1, 20.0, 38.5, "TailorBeamTimber", bevel=0.18)
        _add_cup_pull(b, f"DrwPull_{int(bx)}", bx, -d_half - 1.2, 29.5, axis_sign=-1.0)

    shelves_z = [49.5, 96.0, 142.0, 188.0]
    for si, sz in enumerate(shelves_z):
        if si > 0:
            add_box(b, f"Shelf_{si}", -w_half + 5.0, w_half - 5.0, -d_half + 0.5, d_half - 3.0, sz - 3.4, sz, "TailorCabinetWalnut", bevel=0.22)
            # Small antique-brass fabric-type label plaque on each shelf lip!
            for lx in (-44.0, 44.0):
                add_box(b, f"Label_{si}_{int(lx)}", lx - 7.5, lx + 7.5, -d_half - 0.5, -d_half + 0.6, sz - 3.0, sz - 0.5, "TailorBrass", bevel=0.06)

    fabrics = ["TailorFabricClaret", "TailorFabricIndigo", "TailorFabricOchre", "TailorFabricSage", "TailorFabricLinen", "TailorLeather"]
    # 3 Middle shelves (Z=49.5, 96.0, 142.0): High-craft spiraled fabric bolts with turned wooden core dowels, twine bands & draped cloth swags!
    for si, sz in enumerate((49.5, 96.0, 142.0)):
        for bay_i, cx in enumerate((-44.0, 44.0)):
            f0 = fabrics[(si * 3 + bay_i * 2) % len(fabrics)]
            f1 = fabrics[(si * 3 + bay_i * 2 + 1) % len(fabrics)]
            f2 = fabrics[(si * 3 + bay_i * 2 + 2) % len(fabrics)]
            r_b = 7.3
            for ri, (ry, rz, rr, fm, hl) in enumerate((
                (-9.5, sz + r_b, r_b, f0, 35.0),
                ( 8.5, sz + r_b, r_b, f1, 35.0),
                (-0.5, sz + r_b * 2.66, r_b * 0.90, f2, 33.0),
            )):
                # Gently organic wrapped bolt profile + protruding turned walnut core rod + twine tie rings
                b.lathe(f"HBolt_{si}_{bay_i}_{ri}", (cx, ry, rz), [
                    (-hl, rr * 0.94), (-hl + 2.5, rr), (-hl * 0.35, rr * 1.02), (0.0, rr * 0.98),
                    (hl * 0.35, rr * 1.02), (hl - 2.5, rr), (hl, rr * 0.94)
                ], mat=fm, axis="X", sides=20, cap_mat=fm)
                b.lathe(f"Core_{si}_{bay_i}_{ri}", (cx, ry, rz), [(-hl - 2.2, 1.9), (hl + 2.2, 1.9)], mat="TailorBeamTimber", axis="X", sides=10, cap_mat="TailorCabinetWalnut")
                for tx in (-hl * 0.55, hl * 0.55):
                    b.ring_torus(f"Tie_{si}_{bay_i}_{ri}_{int(tx)}", (cx + tx, ry, rz), rr * 1.01, 0.32, mat="TailorBrass", axis="X", major_segs=18, minor_segs=6)
            # Soft draped cloth tail cascading organically over the shelf front edge on alternating showcase bolts!
            if (si + bay_i) % 2 == 0:
                sw_grid = []
                w_sw = 26.0
                for ix in range(9):
                    u = ix / 8.0 - 0.5
                    wave = 0.85 * math.sin(u * math.pi * 4.0)
                    row = []
                    for iy in range(7):
                        t = iy / 6.0
                        if t < 0.35:
                            tt = t / 0.35
                            py = -9.5 - r_b * math.sin(tt * 1.35) - tt * 10.0
                            pz = sz + r_b + r_b * math.cos(tt * 1.35) * 0.96
                        else:
                            tt = (t - 0.35) / 0.65
                            py = -d_half - 1.2 - 1.6 * math.sin(tt * math.pi) + wave * tt
                            pz = sz + r_b * 0.3 - tt * 14.5
                        row.append((cx + u * w_sw, py, pz))
                    sw_grid.append(row)
                b.thick_grid(f"BoltSwag_{si}_{bay_i}", sw_grid, thick_cm=0.75, mat=f0)

    # Top shelf (Z=188.0): Soft pillow-folded cloth bundles + ceramic spool jar!
    for fi, fx in enumerate((-62.0, -24.0, 26.0, 62.0)):
        for k in range(3):
            fmat = fabrics[(fi + k) % len(fabrics)]
            _add_folded_cloth_pillow(b, f"Fold_{fi}_{k}", fx, -2.0, 188.0 + k * 4.4, 26.0 - k * 1.4, 28.0 - k * 1.2, 4.4, fmat)

    b.add_collider((0, 0, h_tot * 0.5), (w_half * 2 + 4, d_half * 2 + 4, h_tot))
    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.25))


def build_garment_rack(out_dir: Path):
    """R3 Savile-Row Boutique Walnut & Antique-Bronze Garment Rack (236 x 56 x 220 cm)!
    Widened to 236 cm w/ CoatRod raised to Z=174 cm & HatShelf at Z=198 cm so 4 FULL-SCALE 1:1 NPC garments
    hang cleanly with ZERO shrinking and ZERO sleeve overlap!
    """
    b = AssetBuilder("SM_TailorShop_GarmentRack", seed=8423, ground_mud_cm=10.0)
    w_h, d_h = 118.0, 28.0
    # Heavy sculpted trestle feet + chamfered walnut uprights + diagonal carved knee braces + bronze corner brackets
    for sx, lbl in ((-1.0, "L"), (1.0, "R")):
        px = sx * (w_h - 4.0)
        add_box(b, f"Foot_{lbl}", px - 4.5, px + 4.5, -d_h, d_h, 0.0, 7.5, "TailorBeamTimber", bevel=0.35)
        add_box(b, f"FootStep_{lbl}", px - 3.8, px + 3.8, -d_h + 4.0, d_h - 4.0, 7.5, 11.5, "TailorCabinetWalnut", bevel=0.25)
        # Turned bronze foot endcaps
        for fy in (-d_h + 2.5, d_h - 2.5):
            b.bolt((px, fy, 7.8), axis="Z", radius_cm=1.1, height_cm=0.65, mat="TailorBrass")
        # Heavy fluted walnut upright post + turned top finial
        add_box(b, f"Post_{lbl}", px - 3.6, px + 3.6, -4.6, 4.6, 11.5, 214.0, "TailorBeamTimber", bevel=0.35)
        add_box(b, f"PostTrim_{lbl}", px - 4.2, px + 4.2, -5.2, 5.2, 162.0, 174.0, "TailorCabinetWalnut", bevel=0.22)
        b.lathe(f"Finial_{lbl}", (px, 0.0, 214.0), [(0.0, 4.2), (2.5, 3.0), (5.5, 4.4), (9.5, 0.4)], mat="TailorBrass", axis="Z", sides=16)
        # Curved wrought-iron trestle braces front & back
        for fy_sgn in (-1.0, 1.0):
            pts = props_geom.sample_beziers(
                (px, fy_sgn * (d_h - 5.5), 11.5),
                [((px, fy_sgn * 14.0, 22.0), (px, fy_sgn * 9.0, 36.0), (px, fy_sgn * 4.2, 48.0))],
                steps_per_seg=8,
            )
            b.tube(f"Brace_{lbl}_{int(fy_sgn)}", pts, 1.25, mat="TailorIron", sides=10)
        # Upper diagonal oak brace supporting hat shelf
        b.beam(f"TopBrace_{lbl}", (px - sx * 3.0, 0.0, 174.0), (px - sx * 24.0, 0.0, 194.0), 4.0, 4.6, mat="TailorBeamTimber", wear=0.02, endgrain=False)

    # Lower slatted 5-plank Oiled Oak boot deck (top Z=16.0) with bronze rivets!
    add_box(b, "BootRailF", -w_h + 7.0, w_h - 7.0, -d_h + 4.5, -d_h + 8.5, 10.5, 14.5, "TailorBeamTimber", bevel=0.22)
    add_box(b, "BootRailB", -w_h + 7.0, w_h - 7.0,  d_h - 8.5,  d_h - 4.5, 10.5, 14.5, "TailorBeamTimber", bevel=0.22)
    for si in range(5):
        sy = -d_h + 7.5 + si * 10.2
        b.plank(f"BootSlat_{si}", (0.0, sy, 15.2), (w_h * 2 - 14.0, 8.0, 2.0), mat="TailorCabinetWalnut", wear=0.05, endgrain=False)

    # Upper multi-plank Hat & Helmet Display Shelf (top Z=198.0) + carved back gallery + antique-bronze front guard rail!
    _add_multiplank_top(b, "HatDeck", -w_h - 2.0, w_h + 2.0, -d_h + 2.0, d_h - 2.0, 194.0, 198.0, n_planks=3, mat="TailorCabinetWalnut", border_mat="TailorBeamTimber")
    add_box(b, "CrownBack", -w_h - 2.0, w_h + 2.0, d_h - 5.2, d_h - 2.0, 198.0, 218.0, "TailorBeamTimber", bevel=0.30)
    add_box(b, "CrownCap",  -w_h - 3.5, w_h + 3.5, d_h - 6.8, d_h - 1.2, 216.0, 220.0, "TailorCabinetWalnut", bevel=0.30)
    b.lathe("HatGuardBar", (0.0, -d_h + 4.5, 205.5), [(-w_h + 4.0, 0.75), (w_h - 4.0, 0.75)], mat="TailorBrass", axis="X", sides=12)
    for gx in (-w_h + 12.0, -56.0, 0.0, 56.0, w_h - 12.0):
        b.lathe(f"GuardPost_{int(gx)}", (gx, -d_h + 4.5, 198.0), [(0.0, 1.3), (2.0, 0.7), (8.2, 0.7), (9.5, 1.1)], mat="TailorBrass", axis="Z", sides=10)

    # Heavy turned antique-bronze garment hanging rod at Z=174.0 w/ decorative flanged wall rosettes
    b.lathe("CoatRod", (0.0, 0.0, 174.0), [(-w_h + 7.0, 2.15), (w_h - 7.0, 2.15)], mat="TailorBrass", axis="X", sides=18)
    for sx in (-1.0, 1.0):
        b.lathe(f"RodFlange_{int(sx)}", (sx * (w_h - 7.5), 0.0, 174.0), [(0.0, 4.4), (-sx * 2.2, 3.2)], mat="TailorBrass", axis="X", sides=16)

    b.add_collider((0, 0, 110.0), (w_h * 2 + 4, d_h * 2 + 2, 220.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.25))


def build_counter(out_dir: Path):
    """R3 Bakery/Herbalist-Grade Master Tailor Showcase Counter (226 x 82 x 94 cm + glass vitrine Z=94..122)!
    Features 5-plank hand-planed Oiled Oak countertop, fluted walnut pilasters w/ capitals & bronze studs,
    customer antique-bronze foot rail, recessed fielded panels, staff drawers w/ cup pulls, AND museum-grade
    sculpted haberdashery inside the glass vitrine (16-pin velvet pincushion bowl, 6 ribbed thread spools,
    forged master shears, pillow-folded brocade swatches & open curved-page order ledger w/ inkwell & quill)!"""
    b = AssetBuilder("SM_TailorShop_Counter", seed=8424, ground_mud_cm=10.0)
    w_h, d_h, h_top = 110.0, 38.0, 94.0

    # Stepped plinth + oiled-oak molding
    add_box(b, "Plinth",     -w_h + 0.5, w_h - 0.5, -d_h + 0.5, d_h - 0.5, 0.0, 9.5, "TailorBeamTimber", bevel=0.30)
    add_box(b, "PlinthMold", -w_h + 1.8, w_h - 1.8, -d_h + 1.8, d_h - 1.8, 9.5, 11.8, "TailorCabinetWalnut", bevel=0.18)

    # Structural carcass & deep front display cubbies (top shelf Z=52, bottom Z=14)
    add_box(b, "BodyCore", -w_h + 3.5, w_h - 3.5, -3.5, d_h - 4.0, 11.8, h_top - 5.2, "TailorBeamTimber", bevel=0.20)
    add_box(b, "FrontShelfBot", -w_h + 9.0, w_h - 9.0, -d_h + 3.5, -3.5, 10.5, 14.0, "TailorCabinetWalnut", bevel=0.20)
    add_box(b, "FrontShelfMid", -w_h + 9.0, w_h - 9.0, -d_h + 4.5, -3.5, 48.2, 52.0, "TailorCabinetWalnut", bevel=0.22)
    add_box(b, "ShelfBrassLip", -w_h + 9.0, w_h - 9.0, -d_h + 3.6, -d_h + 4.6, 51.0, 52.2, "TailorBrass", bevel=0.06)

    # 3 Carved fluted walnut front pilasters with stepped capitals, plinth blocks & antique-bronze rosettes!
    for px, ptag in ((-w_h + 6.5, "L"), (0.0, "M"), (w_h - 6.5, "R")):
        add_box(b, f"Pil_{ptag}",     px - 4.4, px + 4.4, -d_h + 1.8, -3.5, 11.8, h_top - 5.2, "TailorBeamTimber", bevel=0.25)
        add_box(b, f"PilBase_{ptag}", px - 5.2, px + 5.2, -d_h + 1.0, -3.5, 11.8, 17.5, "TailorCabinetWalnut", bevel=0.22)
        add_box(b, f"PilCap_{ptag}",  px - 5.2, px + 5.2, -d_h + 1.0, -3.5, h_top - 12.2, h_top - 5.2, "TailorCabinetWalnut", bevel=0.24)
        b.bolt((px, -d_h + 0.6, h_top - 8.7), axis="Y", radius_cm=1.35, height_cm=0.75, mat="TailorBrass")
        b.bolt((px, -d_h + 0.6, 14.6), axis="Y", radius_cm=1.05, height_cm=0.60, mat="TailorBrass")

    # Side fielded raised panels (West & East ends, >= 0.9 cm stepped relief + corner bronze studs!)
    for sx, stag in ((-w_h + 3.5, "W"), (w_h - 3.5, "E")):
        sgn = -1.0 if sx < 0 else 1.0
        add_box(b, f"SideMold_{stag}", sx + sgn * 0.2, sx + sgn * 1.6, -d_h + 9.0, d_h - 9.0, 19.0, h_top - 13.0, "TailorCabinetWalnut", bevel=0.24)
        add_box(b, f"SideFld_{stag}",  sx + sgn * 1.2, sx + sgn * 2.4, -d_h + 15.0, d_h - 15.0, 25.0, h_top - 19.0, "TailorBeamTimber", bevel=0.22)
        for dy in (-d_h + 18.0, d_h - 18.0):
            for dz in (28.0, h_top - 22.0):
                b.bolt((sx + sgn * 2.6, dy, dz), axis="X", radius_cm=0.75, height_cm=0.45, mat="TailorBrass")

    # Staff-side (+Y) 3 paneled cash/haberdashery drawers w/ curved bronze cup pulls + lower shelf!
    for di, dx in enumerate((-68.0, 0.0, 68.0)):
        add_box(b, f"StaffDrw_{di}", dx - 30.0, dx + 30.0, d_h - 4.4, d_h - 2.6, h_top - 22.0, h_top - 7.0, "TailorCabinetWalnut", bevel=0.22)
        _add_cup_pull(b, f"StaffPull_{di}", dx, d_h - 2.5, h_top - 14.5, axis_sign=1.0)
        add_box(b, f"StaffDoor_{di}", dx - 30.0, dx + 30.0, d_h - 4.4, d_h - 2.8, 16.0, h_top - 24.5, "TailorCabinetWalnut", bevel=0.22)
        b.bolt((dx, d_h - 2.5, 42.0), axis="Y", radius_cm=1.1, height_cm=0.85, mat="TailorBrass")

    # Customer-facing antique-bronze foot rail tucked cleanly along front plinth (Y = -d_h - 1.2 -> inside overhang!)
    b.lathe("FootRail", (0.0, -d_h - 0.8, 14.8), [(-w_h + 14.0, 1.05), (w_h - 14.0, 1.05)], mat="TailorBrass", axis="X", sides=14)
    for fx in (-w_h + 18.0, 0.0, w_h - 18.0):
        b.beam(f"RailBrk_{int(fx)}", (fx, -d_h + 2.0, 14.8), (fx, -d_h - 0.8, 14.8), 1.4, 1.4, mat="TailorBrass", wear=0.0, endgrain=False)

    # 5-Plank Hand-Planed Beveled Oiled-Oak Countertop (Z=89..94) + brass front inlaid rail!
    add_box(b, "FrontTrimBrass", -w_h + 3.0, w_h - 3.0, -d_h - 2.0, -d_h - 1.1, h_top - 6.6, h_top - 5.2, "TailorBrass", bevel=0.06)
    _add_multiplank_top(b, "CounterTop", -w_h - 3.0, w_h + 3.0, -d_h - 3.0, d_h + 3.0, h_top - 4.8, h_top, n_planks=5, mat="TailorCabinetWalnut", border_mat="TailorBeamTimber")

    # ===== Left Bay: Clear-Glass & Antique-Brass Haberdashery Showcase Vitrine (X=-104..-44, Z=94..122)! =====
    vx0, vx1, vy0, vy1, vz0, vz1 = -104.0, -44.0, -30.0, 22.0, h_top + 0.12, h_top + 28.12
    add_box(b, "VitBase",   vx0, vx1, vy0, vy1, vz0, vz0 + 2.4, "TailorBeamTimber", bevel=0.22)
    add_box(b, "VitTrimB",  vx0 - 0.4, vx1 + 0.4, vy0 - 0.4, vy1 + 0.4, vz0 + 1.8, vz0 + 2.5, "TailorBrass", bevel=0.06)
    add_box(b, "VitVelvet", vx0 + 2.0, vx1 - 2.0, vy0 + 2.0, vy1 - 2.0, vz0 + 2.45, vz0 + 3.25, "TailorFabricClaret", bevel=0.12)
    for cx in (vx0 + 0.9, vx1 - 0.9):
        for cy in (vy0 + 0.9, vy1 - 0.9):
            add_box(b, f"VitPost_{int(cx)}_{int(cy)}", cx - 0.85, cx + 0.85, cy - 0.85, cy + 0.85, vz0 + 2.55, vz1 - 1.65, "TailorBrass", bevel=0.10)
            b.lathe(f"VitKnob_{int(cx)}_{int(cy)}", (cx, cy, vz1), [(0.0, 1.3), (1.0, 1.4), (2.2, 0.2)], mat="TailorBrass", axis="Z", sides=10)
    add_box(b, "VitTopN", vx0, vx1, vy0, vy0 + 1.8, vz1 - 1.6, vz1, "TailorBrass", bevel=0.10)
    add_box(b, "VitTopS", vx0, vx1, vy1 - 1.8, vy1, vz1 - 1.6, vz1, "TailorBrass", bevel=0.10)
    add_box(b, "VitTopW", vx0, vx0 + 1.8, vy0 + 1.85, vy1 - 1.85, vz1 - 1.6, vz1, "TailorBrass", bevel=0.10)
    add_box(b, "VitTopE", vx1 - 1.8, vx1, vy0 + 1.85, vy1 - 1.85, vz1 - 1.6, vz1, "TailorBrass", bevel=0.10)
    add_glass_quad_z(b, "VitGlassTop",   vx0 + 1.8, vx1 - 1.8, vy0 + 1.8, vy1 - 1.8, vz1 - 0.8, "TailorClearGlass", pad=0.12)
    add_glass_quad_y(b, "VitGlassFront", vx0 + 1.8, vx1 - 1.8, vy0 + 0.9, vz0 + 2.55, vz1 - 1.65, "TailorClearGlass", pad=0.12)
    add_glass_quad_x(b, "VitGlassW",     vx0 + 0.9, vy0 + 1.8, vy1 - 1.8, vz0 + 2.55, vz1 - 1.65, "TailorClearGlass", pad=0.12)
    add_glass_quad_x(b, "VitGlassE",     vx1 - 0.9, vy0 + 1.8, vy1 - 1.8, vz0 + 2.55, vz1 - 1.65, "TailorClearGlass", pad=0.12)

    # SCULPTED HABERDASHERY TREASURES INSIDE VITRINE (replaces all primitive flat cones/boxes!):
    # 1. Footed fluted antique-bronze pincushion pedestal + tufted burgundy velvet dome + 16 brass/pearl pins!
    pc_x, pc_y, pc_z = -76.0, -5.0, vz0 + 3.25
    b.lathe("PincushionFoot", (pc_x, pc_y, pc_z), [
        (0.0, 5.2), (1.0, 4.8), (2.2, 3.0), (3.8, 5.8), (4.6, 6.2), (5.2, 5.6)
    ], mat="TailorBrass", axis="Z", sides=22)
    b.lathe("PincushionDome", (pc_x, pc_y, pc_z + 4.4), [
        (0.0, 5.5), (1.8, 5.8), (3.8, 4.8), (5.2, 2.8), (5.9, 0.2)
    ], mat="TailorFabricClaret", axis="Z", sides=22)
    for pi in range(16):
        ang = pi * 2.39996
        r_p = 1.2 + (pi % 4) * 1.05
        tilt = 0.22 + (pi % 4) * 0.14
        px0, py0, pz0 = pc_x + math.cos(ang) * r_p, pc_y + math.sin(ang) * r_p, pc_z + 9.2 - r_p * 0.42
        px1, py1, pz1 = px0 + math.cos(ang) * math.sin(tilt) * 3.4, py0 + math.sin(ang) * math.sin(tilt) * 3.4, pz0 + math.cos(tilt) * 3.4
        b.beam(f"PinShaft_{pi}", (px0, py0, pz0), (px1, py1, pz1), 0.16, 0.16, mat="TailorIron", wear=0.0, endgrain=False)
        b.lathe(f"PinHead_{pi}", (px1, py1, pz1 - 0.35), [(0.0, 0.05), (0.35, 0.46), (0.70, 0.05)],
                mat=("TailorBrass" if pi % 2 == 0 else "TailorCanvasLinen"), axis="Z", sides=8)
    # 2. Six realistic 7-ribbed turned walnut thread spools (varying heights & colors) + brass thimble!
    for si, (sx, sy, sh, sr, fm) in enumerate((
        (-95.0,  7.0, 9.2, 2.9, "TailorFabricIndigo"),
        (-87.0, 14.0, 8.0, 2.6, "TailorFabricOchre"),
        (-96.0, -10.0, 7.6, 2.5, "TailorFabricSage"),
        (-88.0, -18.0, 6.8, 2.4, "TailorFabricClaret"),
        (-54.0, 12.0, 8.8, 2.8, "TailorFabricLinen"),
        (-64.0, 14.0, 7.2, 2.5, "TailorFabricIndigo"),
    )):
        _add_ribbed_spool(b, f"VitSpool_{si}", sx, sy, vz0 + 3.25, sh, sr, fm)
    b.lathe("VitThimble", (-84.0, -12.0, vz0 + 3.25), [(0.0, 1.3), (2.4, 1.05), (3.0, 0.2)], mat="TailorBrass", axis="Z", sides=14)
    # 3. High-craft sculpted master tailor shears lying on the front-right velvet deck!
    _add_tailor_shears_3d(b, "VitShears", -62.0, -16.5, vz0 + 3.30, yaw_deg=-24.0, scale=1.02)
    # 4. Three softly pillowed folded brocade cloth swatches (ZERO sharp cube look!) tied w/ brass band
    for k, fm in enumerate(("TailorFabricIndigo", "TailorFabricOchre", "TailorFabricSage")):
        _add_folded_cloth_pillow(b, f"VitSwatch_{k}", -56.0, 1.0, vz0 + 3.25 + k * 2.35, 16.5 - k * 0.8, 17.0 - k * 0.6, 2.4, fm)

    # ===== Center/Right Bay: Saddle-Leather Work Mat (clear for 3 glove pairs) + Brass Yardstick + Curved Open Order Ledger! =====
    add_box(b, "LeatherMat", -40.0, 48.0, -24.0, 22.0, h_top + 0.08, h_top + 0.68, "TailorLeather", bevel=0.18)
    for cx in (-37.5, 45.5):
        for cy in (-21.5, 19.5):
            b.rivet((cx, cy, h_top + 0.72), axis="Z", radius_cm=0.55, height_cm=0.25, mat="TailorBrass")
    add_box(b, "Yardstick", -36.0, 44.0, -33.6, -30.2, h_top + 0.08, h_top + 0.85, "TailorBrass", bevel=0.10)
    # Open curved-page tailor's order ledger (X=54..80, Y=6..28 -> keeps candlestick at (+86,-13) 100% clear!)
    add_box(b, "LedgerCover", 53.0, 81.0, 5.5, 29.0, h_top + 0.08, h_top + 1.45, "TailorLeather", bevel=0.18)
    # Curved left & right open parchment pages via thick_grid!
    pg_grid = []
    for ix in range(11):
        u = ix / 10.0
        arch = math.sin((u * 2.0 % 1.0) * math.pi) * 1.45 if ix not in (0, 5, 10) else 0.0
        row = []
        for iy in range(5):
            v = iy / 4.0
            row.append((54.5 + u * 25.0, 7.0 + v * 20.5, h_top + 1.75 + arch))
        pg_grid.append(row)
    b.thick_grid("LedgerPages", pg_grid, thick_cm=0.65, mat="TailorPatternBoard")
    # Ceramic inkwell & brass-nibbed quill beside ledger
    b.lathe("Inkwell", (49.0, 23.0, h_top + 0.08), [(0.0, 2.2), (1.8, 2.4), (3.4, 1.3), (4.4, 1.5)], mat="TailorStoneware", axis="Z", sides=14)
    b.tube("Quill", [(49.0, 23.0, h_top + 3.6), (47.5, 25.5, h_top + 11.5), (45.2, 28.0, h_top + 17.5)], 0.25, mat="TailorCanvasLinen", sides=6)
    # Soft pillow-folded fabric swatches at far-right rear (X=+86..+106, Y=+6..+26)
    for k, fm in enumerate(("TailorFabricIndigo", "TailorFabricClaret")):
        _add_folded_cloth_pillow(b, f"Swatch_{k}", 96.0, 16.0, h_top + 0.08 + k * 2.95, 19.0 - k * 1.0, 19.0 - k * 1.0, 3.0, fm)

    b.add_collider((0, 0, h_top * 0.5), (w_h * 2 + 6, d_h * 2 + 6, h_top))
    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.25))


def build_display_cabinet(out_dir: Path):
    """R3 Normandy 3-Bay Artisan Credenza (172 x 54 x 92 cm, Bakery R2 LoftSideboard craft standard!):
    Multi-plank oiled-oak top, 4 fluted walnut pilasters w/ studs, 3 bronze-pull drawers & 3 fielded doors!"""
    b = AssetBuilder("SM_TailorShop_DisplayCabinet", seed=8425, ground_mud_cm=10.0)
    w_h, d_h, h_top = 84.0, 25.0, 92.0
    add_box(b, "Plinth",     -w_h + 0.5, w_h - 0.5, -d_h + 0.5, d_h - 0.5, 0.0, 9.0, "TailorBeamTimber", bevel=0.28)
    add_box(b, "PlinthMold", -w_h + 1.6, w_h - 1.6, -d_h + 1.6, d_h - 1.6, 9.0, 11.2, "TailorCabinetWalnut", bevel=0.16)
    add_box(b, "Body",       -w_h + 2.5, w_h - 2.5, -d_h + 2.8, d_h - 2.5, 11.2, h_top - 4.4, "TailorBeamTimber", bevel=0.20)
    _add_multiplank_top(b, "CredenzaTop", -w_h - 2.2, w_h + 2.2, -d_h - 2.2, d_h + 2.2, h_top - 4.4, h_top, n_planks=3, mat="TailorCabinetWalnut", border_mat="TailorBeamTimber")
    # 4 Fluted walnut pilasters w/ bronze studs
    for px in (-w_h + 4.5, -27.0, 27.0, w_h - 4.5):
        add_box(b, f"Pil_{int(px)}", px - 3.0, px + 3.0, -d_h + 1.0, -d_h + 3.2, 11.2, h_top - 4.4, "TailorBeamTimber", bevel=0.22)
        b.bolt((px, -d_h + 0.7, h_top - 8.0), axis="Y", radius_cm=0.85, height_cm=0.50, mat="TailorBrass")
    # 3 Upper drawers w/ bronze cup pulls + 3 Lower recessed fielded doors w/ bronze drop rings!
    for di, dx in enumerate((-53.5, 0.0, 53.5)):
        add_box(b, f"Drw_{di}", dx - 22.0, dx + 22.0, -d_h + 1.4, -d_h + 3.0, 68.0, 84.0, "TailorCabinetWalnut", bevel=0.20)
        _add_cup_pull(b, f"DrwPull_{di}", dx, -d_h + 1.3, 76.0, axis_sign=-1.0)
        add_box(b, f"DoorMold_{di}", dx - 22.0, dx + 22.0, -d_h + 1.6, -d_h + 3.0, 15.0, 65.0, "TailorCabinetWalnut", bevel=0.22)
        add_box(b, f"DoorFld_{di}",  dx - 17.0, dx + 17.0, -d_h + 0.9, -d_h + 1.9, 20.0, 60.0, "TailorBeamTimber", bevel=0.18)
        b.lathe(f"DoorEsc_{di}", (dx + 14.0, -d_h + 0.6, 40.0), [(0.0, 1.8), (0.6, 1.4)], mat="TailorBrass", axis="Y", sides=12)
        b.ring_torus(f"DoorRing_{di}", (dx + 14.0, -d_h - 0.5, 37.5), 2.1, 0.38, mat="TailorBrass", axis="Y", major_segs=14, minor_segs=6)
    b.add_collider((0, 0, h_top * 0.5), (w_h * 2 + 4, d_h * 2 + 4, h_top))
    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.25))


def build_fitting_mirror(out_dir: Path):
    """2F Bespoke Walkable Fitting Dais (Z=0..14) + Grand Tri-Fold Walnut & Live Optical Mirror (Z=14..222)!
    Center glass (TailorLiveMirror): X=[-32..+32], Z=[23..203], front plane Y=16.50 facing -Y (64 x 180 cm) ->
    driven by UTavernMirrorReflectionComponent (exact 1:1 head-to-toe real-time optical reflection!).
    ZERO frame/glass coplanarity & walkable podium UCX collider so players can step right onto the dais!
    """
    b = AssetBuilder("SM_TailorShop_FittingMirror", seed=8426, ground_mud_cm=8.0)
    # Walkable raised fitting podium extending forward (-Y) so player steps onto it cleanly!
    add_box(b, "PodiumBase", -88.0, 88.0, -72.0, 32.0, 0.0, 12.0, "TailorBeamTimber", bevel=0.40)
    add_box(b, "PodiumPad",  -82.0, 82.0, -66.0, 26.0, 12.15, 14.0, "TailorFabricClaret", bevel=0.25)

    # Center full-length mirror: true 4-sided recessed walnut frame + brass inner fillet + rear backer + recessed live glass!
    add_box(b, "MirC_Back",   -38.0,  38.0, 18.6, 24.0, 14.1, 212.0, "TailorBeamTimber", bevel=0.25)
    add_box(b, "MirC_StileL", -38.0, -32.2, 15.2, 18.5, 14.1, 212.0, "TailorCabinetWalnut", bevel=0.30)
    add_box(b, "MirC_StileR",  32.2,  38.0, 15.2, 18.5, 14.1, 212.0, "TailorCabinetWalnut", bevel=0.30)
    add_box(b, "MirC_RailB",  -32.1,  32.1, 15.2, 18.5, 14.1,  22.8, "TailorCabinetWalnut", bevel=0.30)
    add_box(b, "MirC_RailT",  -32.1,  32.1, 15.2, 18.5, 203.2, 212.0, "TailorCabinetWalnut", bevel=0.30)
    # Gilded brass inner bevel slip framing the live optical glass cleanly (0.5 cm lip proud of Y=16.5 glass!)
    add_box(b, "MirC_LipL",   -32.2, -31.0, 15.8, 17.6,  22.8, 203.2, "TailorBrass", bevel=0.08)
    add_box(b, "MirC_LipR",    31.0,  32.2, 15.8, 17.6,  22.8, 203.2, "TailorBrass", bevel=0.08)
    add_box(b, "MirC_LipB",   -30.9,  30.9, 15.8, 17.6,  22.8,  24.0, "TailorBrass", bevel=0.08)
    add_box(b, "MirC_LipT",   -30.9,  30.9, 15.8, 17.6, 202.0, 203.2, "TailorBrass", bevel=0.08)
    # Carved stepped crown cornice above center mirror
    add_box(b, "MirC_Crown",  -42.0,  42.0, 14.0, 25.0, 212.1, 222.0, "TailorBeamTimber", bevel=0.45)
    add_box(b, "MirC_Finial", -40.0,  40.0, 13.6, 14.4, 212.5, 214.0, "TailorBrass", bevel=0.08)
    # LIVE OPTICAL MIRROR GLASS: exact front plane Y=16.50, X=[-32..+32], Z=[23..203] (0.9 cm clear of MirC_Back Y=18.6!)
    add_box(b, "MirC_Glass",  -31.9,  31.9, 16.50, 17.70, 23.0, 203.0, "TailorLiveMirror", bevel=0.0)

    # Angled side wings (left & right hinged 26 deg inward): true recessed 4-sided frame + brass slip + smoky antique mirror!
    for sgn, lbl in ((-1.0, "L"), (1.0, "R")):
        ang = -sgn * 26.0
        # Hinge cleanly beside center stile outer edge (X = sgn*38.5, Y = 18.5)
        hx, hy = sgn * 38.5, 18.5
        rad = math.radians(ang)
        ca, sa = math.cos(rad), math.sin(rad)

        def wpt(lx, ly, lz):
            return (hx + lx * ca - ly * sa, hy + lx * sa + ly * ca, lz)

        def wbox(nm, lx0, lx1, ly0, ly1, lz0, lz1, mat, bev=0.22):
            cx_l, cy_l, cz_l = 0.5 * (lx0 + lx1), 0.5 * (ly0 + ly1), 0.5 * (lz0 + lz1)
            sx, sy, sz = abs(lx1 - lx0), abs(ly1 - ly0), abs(lz1 - lz0)
            b.block(nm, wpt(cx_l, cy_l, cz_l), (sx, sy, sz), mat=mat, rot_deg=(0, 0, ang), bevel_cm=bev, segments=1)

        # Local wing X runs outward from hinge: 0..42 * sgn
        xa, xb = (0.5, 41.5) if sgn > 0 else (-41.5, -0.5)
        xi0, xi1 = (5.0, 37.0) if sgn > 0 else (-37.0, -5.0)
        wbox(f"MirW_{lbl}_Back",   xa, xb,  0.4,  4.8,  15.0, 205.0, "TailorBeamTimber", bev=0.20)
        wbox(f"MirW_{lbl}_StileA", xa, xi0, -2.4,  0.3,  15.0, 205.0, "TailorCabinetWalnut", bev=0.25)
        wbox(f"MirW_{lbl}_StileB", xi1, xb, -2.4,  0.3,  15.0, 205.0, "TailorCabinetWalnut", bev=0.25)
        wbox(f"MirW_{lbl}_RailB",  xi0, xi1, -2.4,  0.3,  15.0,  22.5, "TailorCabinetWalnut", bev=0.25)
        wbox(f"MirW_{lbl}_RailT",  xi0, xi1, -2.4,  0.3, 197.5, 205.0, "TailorCabinetWalnut", bev=0.25)
        # Wing antique beveled mercury glass (0.8 cm clear of wing backer -> ZERO coplanar Z-fighting!)
        wbox(f"MirW_{lbl}_Glass",  xi0 + 0.1, xi1 - 0.1, -1.4, -0.3, 22.6, 197.4, "TailorMirror", bev=0.04)
        # Brass hinge barrels joining wing cleanly to center frame
        for hz in (42.0, 112.0, 182.0):
            b.lathe(f"MirHinge_{lbl}_{int(hz)}", (sgn * 38.4, 16.0, hz), [(-3.0, 1.1), (3.0, 1.1)], mat="TailorBrass", axis="Z", sides=10)

    # Walkable podium dais collider (Z=0..14) + slim rear mirror cabinet & wing bumpers (player can step right onto dais!)
    b.add_collider((0.0, -20.0, 7.0),   (176.0, 104.0, 14.0))
    b.add_collider((0.0,  20.0, 118.0), (80.0,   12.0, 208.0))
    b.add_collider((-57.0, 10.0, 110.0), (42.0,  10.0, 192.0), yaw_deg=26.0)
    b.add_collider(( 57.0, 10.0, 110.0), (42.0,  10.0, 192.0), yaw_deg=-26.0)
    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.25))


def build_stool(out_dir: Path):
    """R3 Turned Baluster Walnut & Tufted Claret-Velvet Tailor Fitting Stool w/ 20 Brass Studs (R=22, H=48 cm)."""
    b = AssetBuilder("SM_TailorShop_Stool", seed=8427, ground_mud_cm=8.0)
    for k in range(4):
        a = math.radians(k * 90.0 + 45.0)
        ca, sa = math.cos(a), math.sin(a)
        pts = props_geom.sample_beziers(
            (ca * 14.5, sa * 14.5, 37.0),
            [((ca * 16.0, sa * 16.0, 24.0), (ca * 17.5, sa * 17.5, 11.0), (ca * 19.2, sa * 19.2, 2.4))],
            steps_per_seg=8,
        )
        b.tube(f"Leg_{k}", pts, 2.0, mat="TailorBeamTimber", sides=12)
        b.lathe(f"Foot_{k}", (ca * 19.2, sa * 19.2, 0.0), [(0.0, 2.5), (2.4, 2.3), (3.4, 1.9)], mat="TailorBrass", axis="Z", sides=12)
    b.ring_torus("Stretcher", (0, 0, 15.5), 16.5, 1.25, mat="TailorBrass", axis="Z", major_segs=24, minor_segs=8)
    b.lathe("SeatFrame", (0, 0, 35.0), [(0.0, 20.6), (1.4, 21.8), (4.8, 21.8), (6.0, 21.0)], mat="TailorCabinetWalnut", axis="Z", sides=28, cap_mat="TailorBeamTimber")
    b.lathe("Cushion",   (0, 0, 40.8), [(0.0, 21.2), (2.5, 21.8), (5.5, 20.4), (7.4, 14.5), (8.0, 5.0), (7.3, 0.2)], mat="TailorFabricClaret", axis="Z", sides=28)
    b.lathe("TuftBtn",   (0, 0, 47.6), [(0.0, 1.4), (0.8, 1.3), (1.1, 0.2)], mat="TailorBrass", axis="Z", sides=12)
    for ti in range(20):
        ang = 2.0 * math.pi * ti / 20.0
        b.lathe(f"Stud_{ti}", (21.7 * math.cos(ang), 21.7 * math.sin(ang), 40.6),
                [(0.0, 0.55), (0.4, 0.48), (0.65, 0.05)], mat="TailorBrass", axis="Z", sides=8)
    b.add_collider((0, 0, 24.0), (44.0, 44.0, 48.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.25))


def build_drafting_desk(out_dir: Path):
    """R3 2F Master Tailor Pattern Drafting Desk (178 x 86 x 78 cm): multi-plank beveled oak top w/ brass corners,
    6 fielded walnut drawers w/ bronze cup pulls, brass T-square, sculpted shears, spool stand & cascading cloth bolt!"""
    b = AssetBuilder("SM_TailorShop_DraftingDesk", seed=8428, ground_mud_cm=8.0)
    w_h, d_h, h_top = 88.0, 42.0, 78.0
    for sx, lbl in ((-1, "L"), (1, "R")):
        x0, x1 = (sx * 44.0, sx * 84.0) if sx > 0 else (sx * 84.0, sx * 44.0)
        cx_p = 0.5 * (x0 + x1)
        add_box(b, f"Plinth_{lbl}", x0 - 1.0, x1 + 1.0, -d_h + 2.5, d_h - 2.5, 0.0, 7.5, "TailorBeamTimber", bevel=0.28)
        add_box(b, f"Ped_{lbl}", x0, x1, -d_h + 4.0, d_h - 4.0, 7.5, h_top - 4.6, "TailorBeamTimber", bevel=0.22)
        for dz in (18.5, 39.0, 59.5):
            add_box(b, f"DrwM_{lbl}_{int(dz)}", x0 + 2.5, x1 - 2.5, -d_h + 2.4, -d_h + 4.2, dz - 8.2, dz + 8.2, "TailorCabinetWalnut", bevel=0.20)
            add_box(b, f"DrwF_{lbl}_{int(dz)}", x0 + 5.5, x1 - 5.5, -d_h + 1.8, -d_h + 2.8, dz - 5.2, dz + 5.2, "TailorBeamTimber", bevel=0.16)
            _add_cup_pull(b, f"DrwP_{lbl}_{int(dz)}", cx_p, -d_h + 1.7, dz, axis_sign=-1.0)
    add_box(b, "BackPanel", -44.0, 44.0, d_h - 8.0, d_h - 4.2, 12.0, h_top - 4.6, "TailorBeamTimber", bevel=0.20)
    add_box(b, "KneeApron", -44.0, 44.0, -d_h + 6.0, -d_h + 10.0, h_top - 12.0, h_top - 4.6, "TailorCabinetWalnut", bevel=0.18)
    _add_multiplank_top(b, "DeskTop", -w_h, w_h, -d_h, d_h, h_top - 4.6, h_top, n_planks=4, mat="TailorCabinetWalnut", border_mat="TailorBeamTimber")
    # Brass corner reinforcement L-brackets on desktop corners
    for cx in (-w_h + 2.5, w_h - 2.5):
        for cy in (-d_h + 2.5, d_h - 2.5):
            add_box(b, f"CornerBr_{int(cx)}_{int(cy)}", cx - 2.6, cx + 2.6, cy - 2.6, cy + 2.6, h_top - 4.8, h_top + 0.18, "TailorBrass", bevel=0.06)

    # Unrolled oat-linen cutting cloth + pattern sheet + brass T-square + shears + 3 ribbed spools!
    add_box(b, "DraftCloth", -56.0, 46.0, -30.0, 28.0, h_top + 0.05, h_top + 0.55, "TailorCanvasLinen", bevel=0.15)
    add_planar_uv_box(b, "DraftSheet", (-14.0, -2.0, h_top + 0.85), (66.0, 44.0, 0.35), "TailorPatternBoard")
    # Brass pattern drafting T-square & tailor shears
    add_box(b, "TSqHead", -54.0, -49.0, -22.0, 14.0, h_top + 0.58, h_top + 1.25, "TailorBrass", bevel=0.08)
    add_box(b, "TSqBlade", -49.0, 8.0, -6.5, -2.5, h_top + 0.58, h_top + 1.05, "TailorBrass", bevel=0.06)
    _add_tailor_shears_3d(b, "DeskShears", 28.0, -18.0, h_top + 0.58, yaw_deg=35.0, scale=1.08)
    for si, (sx, sy, fm) in enumerate(((-74.0, -22.0, "TailorFabricClaret"), (-66.0, -26.0, "TailorFabricOchre"), (-72.0, -12.0, "TailorFabricIndigo"))):
        _add_ribbed_spool(b, f"DeskSpool_{si}", sx, sy, h_top + 0.08, 8.2, 2.7, fm)
    # Indigo wool bolt with draped cloth tail cascading down over right desk edge!
    b.lathe("DeskBolt", (68.0, 4.0, h_top + 6.2), [(-26.0, 5.8), (-20.0, 6.2), (20.0, 6.2), (26.0, 5.8)], mat="TailorFabricIndigo", axis="Y", sides=20, cap_mat="TailorFabricIndigo")
    b.lathe("DeskBoltCore", (68.0, 4.0, h_top + 6.2), [(-28.2, 1.8), (28.2, 1.8)], mat="TailorBeamTimber", axis="Y", sides=10, cap_mat="TailorCabinetWalnut")
    drp = []
    for iy in range(8):
        v = iy / 7.0 - 0.5
        row = []
        for ix in range(7):
            t = ix / 6.0
            if t < 0.35:
                tt = t / 0.35
                px = 68.0 + 6.2 + tt * (w_h - 74.2 + 1.0)
                pz = h_top + 0.65
            else:
                tt = (t - 0.35) / 0.65
                px = w_h + 1.4 + 0.9 * math.sin(v * math.pi * 3.0) * tt
                pz = h_top - tt * 24.0
            row.append((px, 4.0 + v * 38.0, pz))
        drp.append(row)
    b.thick_grid("DeskClothCascade", drp, thick_cm=0.75, mat="TailorFabricIndigo")
    b.add_collider((0, 0, h_top * 0.5), (w_h * 2, d_h * 2, h_top))
    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.25))


def build_chair(out_dir: Path):
    """R3 Normandy Master Tailor Walnut & Tufted-Leather Armchair w/ Turned Legs, Pierced Splats & Brass Tacks!"""
    b = AssetBuilder("SM_TailorShop_Chair", seed=8429, ground_mud_cm=8.0)
    # Turned front legs + gently angled tapered back stiles + H-stretcher rails
    for lx in (-21.0, 21.0):
        b.lathe(f"LegF_{int(lx)}", (lx, -20.5, 0.0), [
            (0.0, 1.8), (3.0, 2.2), (18.0, 2.3), (22.0, 3.0), (26.0, 2.2), (43.0, 2.6)
        ], mat="TailorBeamTimber", axis="Z", sides=14)
        b.beam(f"LegBLo_{int(lx)}", (lx, 20.5, 0.0), (lx, 20.0, 44.0), 4.6, 4.6, mat="TailorBeamTimber", wear=0.02, endgrain=False)
        b.beam(f"LegBHi_{int(lx)}", (lx, 20.0, 44.0), (lx, 23.0, 99.0), 4.4, 4.2, mat="TailorBeamTimber", wear=0.02, endgrain=False)
        b.lathe(f"BackFin_{int(lx)}", (lx, 23.0, 99.0), [(0.0, 2.4), (2.2, 2.8), (4.6, 0.4)], mat="TailorBrass", axis="Z", sides=12)
        b.beam(f"SideStr_{int(lx)}", (lx, -20.0, 15.0), (lx, 20.0, 15.0), 2.6, 2.6, mat="TailorBeamTimber", wear=0.02, endgrain=False)
    b.beam("MidStr", (-21.0, 0.0, 15.0), (21.0, 0.0, 15.0), 2.8, 2.6, mat="TailorBeamTimber", wear=0.02, endgrain=False)
    # Molded seat frame + plush tufted saddle-leather seat cushion + 16 brass tacks!
    add_box(b, "SeatFrame", -24.5, 24.5, -23.5, 22.5, 41.5, 46.8, "TailorCabinetWalnut", bevel=0.38)
    _add_folded_cloth_pillow(b, "SeatCushion", 0.0, -0.5, 46.4, 45.0, 42.0, 5.2, "TailorLeather")
    for tx in (-20.0, -10.0, 0.0, 10.0, 20.0):
        b.bolt((tx, -23.6, 45.6), axis="Y", radius_cm=0.65, height_cm=0.42, mat="TailorBrass")
    # Arched crest rail + 3 pierced vertical walnut splats + tufted leather backrest!
    add_box(b, "BackBotRail", -20.5, 20.5, 19.2, 22.4, 54.0, 59.0, "TailorCabinetWalnut", bevel=0.25)
    add_box(b, "BackCrest",   -22.5, 22.5, 21.0, 24.6, 89.0, 98.0, "TailorCabinetWalnut", bevel=0.45)
    for sx in (-10.0, 0.0, 10.0):
        b.beam(f"Splat_{int(sx)}", (sx, 20.8, 58.0), (sx, 22.6, 90.0), 4.2, 1.8, mat="TailorBeamTimber", wear=0.02, endgrain=False)
    _add_folded_cloth_pillow(b, "BackPad", 0.0, 19.8, 60.0, 34.0, 4.0, 27.0, "TailorLeather")
    b.add_collider((0, 0, 50.0), (50.0, 48.0, 100.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.25))


def build_pattern_board(out_dir: Path):
    """R3 Wall-mounted molded walnut sewing pattern & tariff board (140 x 8 x 96 cm) w/ chalk tray & hanging shears!"""
    b = AssetBuilder("SM_TailorShop_PatternBoard", seed=8430, ground_mud_cm=0.0, is_wall_mounted=True)
    add_box(b, "FrameT", -70.0, 70.0, -4.4, 3.0,  42.5,  48.0, "TailorBeamTimber", bevel=0.35)
    add_box(b, "FrameB", -70.0, 70.0, -4.4, 3.0, -48.0, -42.5, "TailorBeamTimber", bevel=0.35)
    add_box(b, "FrameL", -70.0, -64.5, -4.4, 3.0, -42.5, 42.5, "TailorBeamTimber", bevel=0.35)
    add_box(b, "FrameR",  64.5,  70.0, -4.4, 3.0, -42.5, 42.5, "TailorBeamTimber", bevel=0.35)
    # Gilded brass inner fillet slip + corner bronze studs + bottom tailor chalk ledge!
    add_box(b, "FilT", -64.5, 64.5, -3.2, -1.5,  41.2,  42.5, "TailorBrass", bevel=0.08)
    add_box(b, "FilB", -64.5, 64.5, -3.2, -1.5, -42.5, -41.2, "TailorBrass", bevel=0.08)
    add_box(b, "FilL", -64.5, -63.2, -3.2, -1.5, -41.2, 41.2, "TailorBrass", bevel=0.08)
    add_box(b, "FilR",  63.2,  64.5, -3.2, -1.5, -41.2, 41.2, "TailorBrass", bevel=0.08)
    add_box(b, "ChalkTray", -66.0, 66.0, -9.2, -4.2, -47.8, -45.2, "TailorCabinetWalnut", bevel=0.22)
    for cx in (-67.2, 67.2):
        for cz in (-45.2, 45.2):
            b.bolt((cx, -4.7, cz), axis="Y", radius_cm=1.1, height_cm=0.55, mat="TailorBrass")
    add_planar_uv_box(b, "BoardFace", (0.0, -0.8, 0.0), (126.4, 2.8, 82.4), "TailorPatternBoard")
    return b.finish(out_dir, lod_ratios=(1.0, 0.60, 0.30))


def build_chandelier(out_dir: Path):
    """R3 Forged Wrought-Iron & Antique-Brass 6-Candle Atelier Wheel Chandelier w/ S-Scroll Filigree & Beeswax Candles!"""
    b = AssetBuilder("SM_TailorShop_Chandelier", seed=8431, ground_mud_cm=0.0, is_wall_mounted=True)
    b.lathe("CeilingRose", (0, 0, 0.0), [
        (0.0, 10.5), (-3.5, 9.0), (-6.5, 5.2), (-22.0, 2.0), (-42.0, 3.8), (-46.0, 2.2), (-68.0, 2.4), (-76.0, 5.8), (-84.0, 0.4)
    ], mat="TailorIron", axis="Z", sides=18)
    b.ring_torus("WheelOuter", (0, 0, -68.0), 42.5, 2.3, mat="TailorIron", axis="Z", major_segs=32, minor_segs=10)
    b.ring_torus("WheelInner", (0, 0, -68.0), 37.0, 0.9, mat="TailorBrass", axis="Z", major_segs=32, minor_segs=8)
    b.ring_torus("WheelTrimT", (0, 0, -65.6), 42.5, 0.65, mat="TailorBrass", axis="Z", major_segs=32, minor_segs=6)
    for k in range(6):
        a = math.radians(k * 60.0)
        ca, sa = math.cos(a), math.sin(a)
        cx, cy = 42.5 * ca, 42.5 * sa
        # Curved wrought-iron suspension scroll arm + decorative inner spoke
        pts_arm = props_geom.sample_beziers(
            (ca * 3.0, sa * 3.0, -18.0),
            [((ca * 18.0, sa * 18.0, -34.0), (ca * 34.0, sa * 34.0, -48.0), (cx, cy, -66.5))],
            steps_per_seg=10,
        )
        b.tube(f"Arm_{k}", pts_arm, 1.05, mat="TailorIron", sides=8)
        b.beam(f"Spoke_{k}", (ca * 3.0, sa * 3.0, -68.0), (ca * 37.0, sa * 37.0, -68.0), 1.4, 1.4, mat="TailorIron", wear=0.0, endgrain=False)
        b.bolt((cx + ca * 2.4, cy + sa * 2.4, -68.0), axis="Z", radius_cm=1.1, height_cm=0.65, mat="TailorBrass")
        # Turned fluted brass drip bobeche + real tapered beeswax candle + warm glass hurricane shade!
        b.lathe(f"Cup_{k}", (cx, cy, -66.5), [(0.0, 2.2), (1.8, 6.2), (3.4, 6.8), (4.6, 5.2)], mat="TailorBrass", axis="Z", sides=16)
        b.lathe(f"Candle_{k}", (cx, cy, -62.5), [(0.0, 2.0), (9.5, 1.85), (10.5, 1.4), (10.8, 0.1)], mat="TailorBeeswax", axis="Z", sides=14)
        b.lathe(f"Globe_{k}", (cx, cy, -63.0), [(0.0, 4.6), (5.5, 6.2), (12.5, 4.8), (15.0, 4.4)], mat="TailorGlass", axis="Z", sides=16, cap_mat=None)
    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.25))


# ==================== 4 R3 BESPOKE COUTURE STORYTELLING FIXTURES ====================

def build_high_shelf(out_dir: Path):
    """R3 Forged-Iron S-Scroll Corbel High Shelf (146 x 34 x 62 cm) stocked w/ pillow-folded wool stacks,
    beribboned round hatboxes, ceramic studio jars & upright ribbon rolls!"""
    b = AssetBuilder("SM_TailorShop_HighShelf", seed=8432, ground_mud_cm=0.0, is_wall_mounted=True)
    add_box(b, "Cleat", -72.0, 72.0, -3.4, 0.0, -14.0, 14.0, "TailorBeamTimber", bevel=0.25)
    _add_multiplank_top(b, "ShelfDeck", -73.0, 73.0, -33.0, 0.0, 0.0, 4.4, n_planks=2, mat="TailorCabinetWalnut", border_mat="TailorBeamTimber")
    # Brass front rail guard
    b.lathe("FrontGuard", (0.0, -31.0, 8.8), [(-70.0, 0.6), (70.0, 0.6)], mat="TailorBrass", axis="X", sides=10)
    for gx in (-66.0, 0.0, 66.0):
        b.lathe(f"GuardP_{int(gx)}", (gx, -31.0, 4.4), [(0.0, 1.0), (5.0, 0.6)], mat="TailorBrass", axis="Z", sides=8)
    for bx in (-58.0, 0.0, 58.0):
        _add_scrolled_corbel(b, f"Corbel_{int(bx)}", bx, 0.0, 0.0, proj_y=26.0, drop_z=23.0)
    # Left: 3 softly pillowed folded wool cloth bundles
    for k, fm in enumerate(("TailorFabricIndigo", "TailorFabricLinen", "TailorFabricClaret")):
        _add_folded_cloth_pillow(b, f"WoolL_{k}", -47.0, -16.0, 4.4 + k * 5.2, 32.0 - k * 1.4, 22.0 - k * 0.8, 5.2, fm)
    # Center: Two stacked vintage Normandy hatboxes with overhanging lids, satin bands & brass clasps
    b.lathe("HatBoxA", (0.0, -16.5, 4.4), [(0.0, 13.8), (14.8, 13.8), (15.2, 14.8), (18.8, 14.8)], mat="TailorLeather", axis="Z", sides=24, cap_mat="TailorLeather")
    b.ring_torus("HatBandA", (0.0, -16.5, 19.3), 14.6, 0.55, mat="TailorBrass", axis="Z", major_segs=24, minor_segs=6)
    b.lathe("HatBoxB", (-2.0, -16.5, 23.2), [(0.0, 10.6), (11.0, 10.6), (11.4, 11.5), (14.6, 11.5)], mat="TailorFabricOchre", axis="Z", sides=24, cap_mat="TailorFabricOchre")
    b.ring_torus("HatBandB", (-2.0, -16.5, 34.8), 11.3, 0.48, mat="TailorBrass", axis="Z", major_segs=20, minor_segs=6)
    # Right: Stoneware button/dye crock + 2 ribbed cloth rolls!
    b.lathe("StudioJar", (33.0, -16.0, 4.4), [(0.0, 6.2), (8.0, 8.2), (16.0, 7.6), (20.0, 5.5), (22.5, 6.4)], mat="TailorStoneware", axis="Z", sides=18, cap_mat="TailorBeamTimber")
    for ri, (rx, rh, fm) in enumerate(((49.0, 26.0, "TailorFabricClaret"), (62.0, 21.0, "TailorFabricSage"))):
        b.lathe(f"ShelfRoll_{ri}", (rx, -16.0, 4.4), [(0.0, 5.8), (rh, 5.8)], mat=fm, axis="Z", sides=18, cap_mat="TailorBeamTimber")
        b.ring_torus(f"RollTie_{ri}", (rx, -16.0, 4.4 + rh * 0.5), 5.95, 0.35, mat="TailorBrass", axis="Z", major_segs=18, minor_segs=6)
    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.25))


def build_wall_sconce(out_dir: Path):
    """R3 Forged-Iron S-Scroll & Antique-Brass Wall Candle Sconce w/ Real Beeswax Taper (wick at 0,-18,+17.6!)."""
    b = AssetBuilder("SM_TailorShop_WallSconce", seed=8433, ground_mud_cm=0.0, is_wall_mounted=True)
    add_box(b, "BackPlate", -5.2, 5.2, -2.0, 0.0, -16.0, 16.0, "TailorIron", bevel=0.45)
    add_box(b, "BrassShield", -3.4, 3.4, -2.8, -1.8, -11.0, 11.5, "TailorBrass", bevel=0.30)
    for rz in (-13.0, 13.0):
        b.bolt((0.0, -2.4, rz), axis="Y", radius_cm=0.85, height_cm=0.55, mat="TailorBrass")
    pts_arm = props_geom.sample_beziers(
        (0.0, -2.0, -5.0),
        [((0.0, -10.0, -11.0), (0.0, -16.0, -4.0), (0.0, -18.0, 1.5))],
        steps_per_seg=10,
    )
    b.tube("ArmScroll", pts_arm, 1.15, mat="TailorIron", sides=10)
    b.ring_torus("UnderVolute", (0.0, -7.8, -8.5), 3.6, 0.72, mat="TailorIron", axis="X", major_segs=16, minor_segs=8)
    b.lathe("DripCup", (0.0, -18.0, 0.8), [(0.0, 2.0), (1.4, 5.6), (3.0, 6.2), (4.0, 4.4)], mat="TailorBrass", axis="Z", sides=18)
    b.lathe("WaxStub", (0.0, -18.0, 4.2), [(0.0, 2.4), (5.0, 2.3), (11.2, 2.1), (12.4, 1.5), (12.8, 0.1)], mat="TailorBeeswax", axis="Z", sides=16)
    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.28))


def build_couture_frame(out_dir: Path):
    """R3 Carved Stepped Walnut & Gilded-Brass Inner-Slip Framed Antique Couture Engraving (68 x 6 x 90 cm)."""
    b = AssetBuilder("SM_TailorShop_CoutureFrame", seed=8434, ground_mud_cm=0.0, is_wall_mounted=True)
    add_box(b, "OuterT", -34.0, 34.0, -5.2, 0.0,  38.5,  45.0, "TailorBeamTimber", bevel=0.40)
    add_box(b, "OuterB", -34.0, 34.0, -5.2, 0.0, -45.0, -38.5, "TailorBeamTimber", bevel=0.40)
    add_box(b, "OuterL", -34.0, -27.5, -5.2, 0.0, -38.5, 38.5, "TailorBeamTimber", bevel=0.40)
    add_box(b, "OuterR",  27.5,  34.0, -5.2, 0.0, -38.5, 38.5, "TailorBeamTimber", bevel=0.40)
    add_box(b, "StepT",  -31.0, 31.0, -6.0, -4.6,  40.5,  43.0, "TailorCabinetWalnut", bevel=0.22)
    add_box(b, "StepB",  -31.0, 31.0, -6.0, -4.6, -43.0, -40.5, "TailorCabinetWalnut", bevel=0.22)
    add_box(b, "StepL",  -31.0, -28.5, -6.0, -4.6, -40.5, 40.5, "TailorCabinetWalnut", bevel=0.22)
    add_box(b, "StepR",   28.5,  31.0, -6.0, -4.6, -40.5, 40.5, "TailorCabinetWalnut", bevel=0.22)
    for cx in (-31.0, 31.0):
        for cz in (-42.0, 42.0):
            b.bolt((cx, -6.2, cz), axis="Y", radius_cm=1.1, height_cm=0.55, mat="TailorBrass")
    add_box(b, "LipT", -27.5, 27.5, -3.6, -1.6,  37.0,  38.6, "TailorBrass", bevel=0.10)
    add_box(b, "LipB", -27.5, 27.5, -3.6, -1.6, -38.6, -37.0, "TailorBrass", bevel=0.10)
    add_box(b, "LipL", -27.5, -25.9, -3.6, -1.6, -37.0, 37.0, "TailorBrass", bevel=0.10)
    add_box(b, "LipR",  25.9,  27.5, -3.6, -1.6, -37.0, 37.0, "TailorBrass", bevel=0.10)
    add_planar_uv_box(b, "EngravingFace", (0.0, -1.6, 0.0), (51.8, 2.2, 74.0), "TailorCouturePlate")
    return b.finish(out_dir, lod_ratios=(1.0, 0.60, 0.30))


def build_fitting_alcove(out_dir: Path):
    """R3 2F Luxury Sculpted Velvet Fitting Pavilion (224 x 130 x 252 cm, Z_min=0.0) framing SM_TailorShop_FittingMirror!
    Turned walnut columns, stepped cornice w/ antique-bronze trim, braided gold rope tiebacks w/ sculpted tassels,
    and TRUE CONTINUOUS 3D SINUSOIDAL PLEATED VELVET DRAPERY via thick_grid (zero straight cylinder sticks!)!"""
    b = AssetBuilder("SM_TailorShop_FittingAlcove", seed=8435, ground_mud_cm=8.0)
    wx, y_back, y_front, h_top = 102.0, 38.0, -76.0, 246.0
    for sx in (-wx, wx):
        for sy, stag in ((y_back, "B"), (y_front, "F")):
            add_box(b, f"ColBase_{int(sx)}_{stag}", sx - 7.0, sx + 7.0, sy - 7.0, sy + 7.0, 0.0, 14.0, "TailorBeamTimber", bevel=0.35)
            add_box(b, f"ColPlin_{int(sx)}_{stag}", sx - 5.8, sx + 5.8, sy - 5.8, sy + 5.8, 14.0, 18.0, "TailorCabinetWalnut", bevel=0.22)
            b.lathe(f"ColShaft_{int(sx)}_{stag}", (sx, sy, 18.0), [
                (0.0, 5.2), (6.0, 4.4), (h_top - 38.0, 4.2), (h_top - 32.0, 5.2)
            ], mat="TailorCabinetWalnut", axis="Z", sides=16)
            add_box(b, f"ColCap_{int(sx)}_{stag}", sx - 7.2, sx + 7.2, sy - 7.2, sy + 7.2, h_top - 14.0, h_top - 8.0, "TailorBeamTimber", bevel=0.32)
            b.ring_torus(f"ColBrass_{int(sx)}_{stag}", (sx, sy, h_top - 15.0), 5.0, 0.65, mat="TailorBrass", axis="Z", major_segs=16, minor_segs=6)

    # Stepped crown canopy cornice + pleated burgundy velvet valance w/ antique-bronze lower fillet
    add_box(b, "CanopyF", -wx - 8.5, wx + 8.5, y_front - 8.0, y_front + 6.5, h_top - 8.0, h_top + 4.5, "TailorBeamTimber", bevel=0.45)
    add_box(b, "CanopyB", -wx - 8.5, wx + 8.5, y_back - 6.5, y_back + 8.0, h_top - 8.0, h_top + 4.5, "TailorBeamTimber", bevel=0.45)
    add_box(b, "CanopyL", -wx - 8.0, -wx + 6.5, y_front + 6.7, y_back - 6.7, h_top - 8.0, h_top + 4.5, "TailorBeamTimber", bevel=0.45)
    add_box(b, "CanopyR",  wx - 6.5,  wx + 8.0, y_front + 6.7, y_back - 6.7, h_top - 8.0, h_top + 4.5, "TailorBeamTimber", bevel=0.45)
    add_box(b, "ValanceF", -wx + 5.5, wx - 5.5, y_front - 7.2, y_front - 4.4, h_top - 24.5, h_top - 8.1, "TailorFabricClaret", bevel=0.25)
    add_box(b, "ValanceTrim", -wx + 5.5, wx - 5.5, y_front - 7.8, y_front - 7.0, h_top - 25.8, h_top - 23.8, "TailorBrass", bevel=0.06)

    # Turned antique-bronze curtain rod & 14 rings
    b.lathe("CurtainRod", (0.0, y_front + 0.5, h_top - 13.0), [(-wx + 6.0, 1.85), (wx - 6.0, 1.85)], mat="TailorBrass", axis="X", sides=16)
    for rx in (-92, -85, -78, -71, -64, -57, 57, 64, 71, 78, 85, 92):
        b.ring_torus(f"RodRing_{rx}", (float(rx), y_front + 0.5, h_top - 13.0), 2.8, 0.45, mat="TailorBrass", axis="X", major_segs=14, minor_segs=6)

    # TRUE CONTINUOUS 3D SCULPTED PLEATED VELVET DRAPERY (sinusoidal folds cinched smoothly at Z=104 tieback!)
    for sgn, stag in ((-1.0, "L"), (1.0, "R")):
        nu, nv = 17, 15
        d_grid = []
        for iv in range(nv):
            tv = iv / (nv - 1)  # 0 at top rod (h_top-15) -> 1 at floor (2.0)
            z = (h_top - 15.0) * (1.0 - tv) + 2.0 * tv
            # Smooth Gaussian pinch centered right at Z=104 cm!
            pinch = math.exp(-((z - 104.0) / 42.0) ** 2)
            # Curtain outer edge stays near post (wx - 7.5); inner edge sweeps gracefully outward at tieback!
            x_outer = sgn * (wx - 7.5)
            width_top = 42.0
            width_cur = width_top * (1.0 - 0.62 * pinch) * (0.94 + 0.14 * tv)
            x_inner = x_outer - sgn * width_cur
            row = []
            for iu in range(nu):
                tu = iu / (nu - 1)
                px = x_outer * (1.0 - tu) + x_inner * tu
                # Deep velvety sinusoidal pleats damped cleanly inside the brass tieback cinch
                pleat_amp = 4.2 * (1.0 - 0.48 * pinch) * (0.75 + 0.35 * tv)
                py = y_front + 0.5 + pleat_amp * math.sin(tu * math.pi * 5.0)
                row.append((px, py, z))
            d_grid.append(row)
        b.thick_grid(f"VelvetDrape_{stag}", d_grid, thick_cm=1.5, mat="TailorFabricClaret")

        # Braided gold rope tieback cinching the velvet drape + hanging sculpted tassel!
        tie_x = sgn * (wx - 15.5)
        tie_pts = [(tie_x + 9.2 * math.cos(math.radians(a)), y_front + 0.5 + 7.2 * math.sin(math.radians(a)), 104.0) for a in range(0, 360, 20)]
        b.rope_braid(f"TieCord_{stag}", tie_pts, radius_cm=1.05, mat="TailorBrass", cyclic=True)
        b.lathe(f"Tassel_{stag}", (sgn * (wx - 24.5), y_front - 3.5, 86.0), [
            (0.0, 2.2), (8.0, 1.4), (11.5, 2.0), (14.5, 0.7), (18.0, 0.5)
        ], mat="TailorBrass", axis="Z", sides=14)

        # Continuous sinusoidal pleated canvas-linen side privacy drapery (zero boxy stripes!)
        s_grid = []
        for iv in range(7):
            tv = iv / 6.0
            z = (h_top - 10.0) * (1.0 - tv) + 3.0 * tv
            row = []
            for iu in range(15):
                tu = iu / 14.0
                py = (y_front + 8.0) * (1.0 - tu) + (y_back - 8.0) * tu
                px = sgn * (wx - 3.2 - 2.4 * math.sin(tu * math.pi * 7.0))
                row.append((px, py, z))
            s_grid.append(row)
        b.thick_grid(f"SideDrape_{stag}", s_grid, thick_cm=1.1, mat="TailorCanvasLinen")

    # Rear dark claret velvet backdrop behind the tri-fold mirror
    add_box(b, "BackBackdrop", -wx + 6.5, wx - 6.5, y_back - 2.0, y_back + 1.5, 14.1, h_top - 8.2, "TailorFabricClaret", bevel=0.25)
    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.25))


# ==============================================================================
# 3. BLENDER EEVEE PREVIEW & 256x256 TRANSPARENT UI CARD ICON
# ==============================================================================

def setup_preview_materials():
    tex_map = {
        "TailorStoneDado": "T_Tailor_StoneDado_BaseColor.png",
        "TailorStoneRubble": "T_Tailor_StoneRubble_BaseColor.png",
        "TailorStoneFloorV31": "T_Tailor_StoneDado_BaseColor.png",
        "TailorLimePlaster": "T_Tailor_LimePlaster_BaseColor.png",
        "TailorInteriorPlaster": "T_Tailor_InteriorPlaster_BaseColor.png",
        "TailorOakFloor": "T_Tailor_OakFloor_BaseColor.png",
        "TailorBeamTimber": "T_Tailor_BeamTimber_BaseColor.png",
        "TailorCabinetWalnut": "T_Tailor_CabinetWalnut_BaseColor.png",
        "TailorRoofTiles": "T_Tailor_RoofTiles_BaseColor.png",
        "TailorFabricLinen": "T_Tailor_FabricLinen_BaseColor.png",
        "TailorFabricIndigo": "T_Tailor_FabricIndigo_BaseColor.png",
        "TailorFabricClaret": "T_Tailor_FabricClaret_BaseColor.png",
        "TailorFabricSage": "T_Tailor_FabricSage_BaseColor.png",
        "TailorFabricOchre": "T_Tailor_FabricOchre_BaseColor.png",
        "TailorLeather": "T_Tailor_Leather_BaseColor.png",
        "TailorCarpet": "T_Tailor_Carpet_BaseColor.png",
        "TailorTradeSign": "T_Tailor_TradeSign_BaseColor.png",
        "TailorPatternBoard": "T_Tailor_PatternBoard_BaseColor.png",
        "TailorCouturePlate": "T_Tailor_CouturePlate_BaseColor.png",
        "ChapelFooting": "T_Tailor_StoneRubble_BaseColor.png",
    }
    for mat in bpy.data.materials:
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not bsdf:
            continue
        base_name = mat.name.split(".")[0]
        if base_name in tex_map:
            tp = TEX_DIR / tex_map[base_name]
            if tp.exists():
                im_node = nt.nodes.new("ShaderNodeTexImage")
                im_node.image = bpy.data.images.load(str(tp), check_existing=True)
                nt.links.new(im_node.outputs["Color"], bsdf.inputs["Base Color"])
                bsdf.inputs["Roughness"].default_value = 0.88 if any(k in base_name for k in ("Fabric", "Plaster", "Roof", "Stone", "Carpet")) else 0.54
                if "Specular IOR Level" in bsdf.inputs and "Roof" in base_name:
                    bsdf.inputs["Specular IOR Level"].default_value = 0.15
        elif base_name == "TailorBrass":
            bsdf.inputs["Base Color"].default_value = (0.62, 0.49, 0.24, 1.0)
            bsdf.inputs["Metallic"].default_value = 0.85
            bsdf.inputs["Roughness"].default_value = 0.34
        elif base_name == "TailorIron":
            bsdf.inputs["Base Color"].default_value = (0.15, 0.15, 0.16, 1.0)
            bsdf.inputs["Metallic"].default_value = 0.82
            bsdf.inputs["Roughness"].default_value = 0.48
        elif base_name in ("TailorGlass", "TailorClearGlass"):
            bsdf.inputs["Base Color"].default_value = (0.55, 0.66, 0.72, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.08 if base_name == "TailorClearGlass" else 0.12
            if "Alpha" in bsdf.inputs:
                bsdf.inputs["Alpha"].default_value = 0.22 if base_name == "TailorClearGlass" else 0.32
        elif base_name in ("TailorMirror", "TailorLiveMirror"):
            bsdf.inputs["Base Color"].default_value = (0.42, 0.45, 0.49, 1.0) if base_name == "TailorLiveMirror" else (0.32, 0.35, 0.38, 1.0)
            bsdf.inputs["Metallic"].default_value = 0.94
            bsdf.inputs["Roughness"].default_value = 0.05


def setup_render(w, h, transparent=False):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    scene.render.film_transparent = transparent
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    world = bpy.data.worlds.new("TailorWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.48, 0.56, 0.66, 1.0)
        bg.inputs[1].default_value = 0.65
    sun_d = bpy.data.lights.new("Sun", type="SUN")
    sun_d.energy = 3.2
    sun_d.color = (1.0, 0.95, 0.86)
    sun_o = bpy.data.objects.new("Sun", sun_d)
    bpy.context.collection.objects.link(sun_o)
    sun_o.rotation_euler = Euler((math.radians(48), math.radians(15), math.radians(-38)), "XYZ")
    cam_d = bpy.data.cameras.new("Cam")
    cam_o = bpy.data.objects.new("Cam", cam_d)
    bpy.context.collection.objects.link(cam_o)
    scene.camera = cam_o
    return cam_o


def aim_camera(cam, loc, target, lens=35.0):
    cam.location = Vector(loc)
    d = Vector(target) - cam.location
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens


def import_placed(by_name, name, loc_cm, yaw_deg=0.0):
    fbx = by_name[name]["lods"][0]["file"]
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=fbx)
    added = [o for o in bpy.data.objects if o not in before]
    for o in added:
        if o.name.startswith("UCX_"):
            bpy.data.objects.remove(o, do_unlink=True)
            continue
        # props_geom exports FBX with UE cm -> Blender m (Y flipped to -Y in Blender scene)
        o.location = Vector((loc_cm[0] * 0.01, -loc_cm[1] * 0.01, loc_cm[2] * 0.01))
        o.rotation_euler = Euler((0.0, 0.0, math.radians(-yaw_deg)), "XYZ")


def render_qa_and_icon(by_name):
    clear_scene()
    for nm in ("SM_TailorShop_Shell", "SM_TailorShop_Floors", "SM_TailorShop_Roof", "SM_TailorShop_Stair", "SM_TailorShop_Joinery"):
        import_placed(by_name, nm, (0, 0, 0), 0.0)
    import_placed(by_name, "SM_TailorShop_DoorLeaf_L", (-84.5, 12.0, 0.0), -90.0)
    import_placed(by_name, "SM_TailorShop_DoorLeaf_R", ( 84.5, 12.0, 0.0), -90.0)
    import_placed(by_name, "SM_TailorShop_TradeSign",  (-142.0, 0.0, 344.0), 0.0)
    # Interior showroom furniture
    import_placed(by_name, "SM_TailorShop_ArmorStand", (-165.0, 265.0, 0.0), 15.0)
    import_placed(by_name, "SM_TailorShop_ArmorStand", ( 165.0, 265.0, 0.0), -15.0)
    import_placed(by_name, "SM_TailorShop_BoltRack",   (-383.0, 225.0, 0.0), 90.0)
    import_placed(by_name, "SM_TailorShop_GarmentRack",( 380.0, 240.0, 0.0), -90.0)
    import_placed(by_name, "SM_TailorShop_Counter",    (-45.0, 748.0, 0.0), 0.0)
    import_placed(by_name, "SM_TailorShop_Mannequin",  (-265.0, 56.0, 78.5), 180.0)
    import_placed(by_name, "SM_TailorShop_Mannequin",  ( 265.0, 56.0, 78.5), 180.0)
    import_placed(by_name, "SM_TailorShop_PatternBoard", (-45.0, 892.0, 188.0), 0.0)
    # 2F Fitting Salon & Atelier (Mirror cleanly against solid West-South wall facing sunlit East windows!)
    import_placed(by_name, "SM_TailorShop_FittingMirror", (-325.0, 620.0, 370.0), 90.0)
    import_placed(by_name, "SM_TailorShop_Stool",         (-185.0, 540.0, 370.0), 0.0)
    import_placed(by_name, "SM_TailorShop_Mannequin",     (-160.0, 130.0, 370.0), 160.0)
    import_placed(by_name, "SM_TailorShop_DraftingDesk",  (295.0, 225.0, 370.0), -90.0)
    import_placed(by_name, "SM_TailorShop_Chair",         (215.0, 225.0, 370.0), -90.0)
    import_placed(by_name, "SM_TailorShop_BoltRack",      (165.0, 102.0, 370.0), 180.0)
    import_placed(by_name, "SM_TailorShop_DisplayCabinet",(-145.0, 862.0, 370.0), 0.0)
    for cloc in ((0.0, 248.0, 352.0), (-45.0, 620.0, 352.0), (0.0, 255.0, 692.0), (0.0, 480.0, 692.0)):
        import_placed(by_name, "SM_TailorShop_Chandelier", cloc, 0.0)

    setup_preview_materials()
    cam = setup_render(1280, 800, transparent=False)

    for lname, lloc, energy in (
        ("L1N", (0.0, -2.5, 2.8), 260.0),
        ("L1S", (-0.5, -6.2, 2.8), 260.0),
        ("L2N", (0.0, -2.5, 6.1), 280.0),
        ("L2S", (-0.5, -5.0, 6.1), 260.0),
    ):
        ld = bpy.data.lights.new(lname, type="POINT")
        ld.energy = energy
        ld.color = (1.0, 0.88, 0.72)
        lo = bpy.data.objects.new(lname, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = Vector(lloc)

    # 1. Exterior Hero 3/4
    aim_camera(cam, (-10.8, 12.6, 7.6), (0.0, -4.4, 4.3), lens=36.0)
    bpy.context.scene.render.filepath = str(REVIEW_DIR / "B01_Exterior_34.png")
    bpy.ops.render.render(write_still=True)

    # 2. 256x256 Transparent RGBA Construction Card Icon (for Chapel Nun panel!)
    bpy.context.scene.render.resolution_x = 256
    bpy.context.scene.render.resolution_y = 256
    bpy.context.scene.render.film_transparent = True
    bpy.context.scene.render.image_settings.color_mode = "RGBA"
    aim_camera(cam, (-11.8, 13.8, 8.6), (0.0, -4.5, 4.3), lens=38.0)
    bpy.context.scene.render.filepath = str(UI_ICON_PATH)
    bpy.ops.render.render(write_still=True)

    bpy.context.scene.render.resolution_x = 1280
    bpy.context.scene.render.resolution_y = 800
    bpy.context.scene.render.film_transparent = False
    bpy.context.scene.render.image_settings.color_mode = "RGB"

    # 3. 1F Showroom Entry looking inward
    aim_camera(cam, (0.0, -0.5, 1.72), (-0.3, -6.4, 1.32), lens=24.0)
    bpy.context.scene.render.filepath = str(REVIEW_DIR / "B02_1F_Showroom.png")
    bpy.ops.render.render(write_still=True)

    # 4. 2F Fitting Salon & Drafting Atelier (looking toward Fitting Mirror + Draft Desk + Sunlit Windows!)
    aim_camera(cam, (2.4, -5.8, 5.42), (-2.2, -5.2, 4.65), lens=24.0)
    bpy.context.scene.render.filepath = str(REVIEW_DIR / "B03_2F_Atelier.png")
    bpy.ops.render.render(write_still=True)
    print(f"BLENDER_QA_RENDERED dir={REVIEW_DIR} icon={UI_ICON_PATH}")


def main():
    targets = [
        ("Architecture", True,  build_shell),
        ("Architecture", True,  build_floors),
        ("Architecture", True,  build_roof),
        ("Architecture", True,  build_stair),
        ("Architecture", True,  build_joinery),
        ("Architecture", False, lambda d: build_door_leaf(d, "L")),
        ("Architecture", False, lambda d: build_door_leaf(d, "R")),
        ("Architecture", False, build_trade_sign),
        ("Fixtures",     False, build_armor_stand),
        ("Fixtures",     False, build_mannequin),
        ("Fixtures",     False, build_bolt_rack),
        ("Fixtures",     False, build_garment_rack),
        ("Fixtures",     False, build_counter),
        ("Fixtures",     False, build_display_cabinet),
        ("Fixtures",     False, build_fitting_mirror),
        ("Fixtures",     False, build_stool),
        ("Fixtures",     False, build_drafting_desk),
        ("Fixtures",     False, build_chair),
        ("Fixtures",     False, build_pattern_board),
        ("Fixtures",     False, build_chandelier),
        ("Fixtures",     False, build_high_shelf),
        ("Fixtures",     False, build_wall_sconce),
        ("Fixtures",     False, build_couture_frame),
        ("Fixtures",     False, build_fitting_alcove),
    ]
    import os
    only_mesh = os.environ.get("TAILOR_ONLY_MESH", "").strip()
    mpath = OUT_ROOT / "model-manifest.json"
    if only_mesh:
        existing_manifest = json.loads(mpath.read_text(encoding="utf-8")) if mpath.is_file() else {"project": "HillsVillageTailorShop", "models": []}
        by_name = {m["name"]: m for m in existing_manifest.get("models", [])}
        matched = False
        for subdir, complex_col, fn in targets:
            if only_mesh != "SM_TailorShop_ArmorStand" or fn is not build_armor_stand:
                if fn.__name__ != only_mesh:
                    continue
            clear_scene()
            out_sub = EXCHANGE_DIR / subdir
            out_sub.mkdir(parents=True, exist_ok=True)
            info = fn(out_sub)
            info["dest_subdir"] = subdir
            info["complex_collision"] = complex_col
            if abs(info["bounds_min_cm"][2]) > 0.3:
                raise RuntimeError(f"Zero-float violation on {info['name']}: Z_min={info['bounds_min_cm'][2]}")
            by_name[info["name"]] = info
            matched = True
            print(f"  [MESH-ONLY] {info['name']:30s} | tris={info['lods'][0]['triangles']:6d} | size={[round(v,1) for v in info['size_cm']]} | zmin={info['bounds_min_cm'][2]:.2f} | open={info['open_edges']}")
        if not matched:
            raise RuntimeError(f"TAILOR_ONLY_MESH not found: {only_mesh}")
        models = list(by_name.values())
        manifest = {"project": "HillsVillageTailorShop", "count": len(models), "models": models}
        mpath.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"BLENDER_AUTHOR_ONLY_DONE mesh={only_mesh} manifest={mpath}")
        return

    models = []
    by_name = {}
    for subdir, complex_col, fn in targets:
        clear_scene()
        out_sub = EXCHANGE_DIR / subdir
        out_sub.mkdir(parents=True, exist_ok=True)
        info = fn(out_sub)
        info["dest_subdir"] = subdir
        info["complex_collision"] = complex_col
        if subdir == "Fixtures" and info["name"] not in (
            "SM_TailorShop_PatternBoard", "SM_TailorShop_Chandelier",
            "SM_TailorShop_HighShelf", "SM_TailorShop_WallSconce", "SM_TailorShop_CoutureFrame",
        ):
            if abs(info["bounds_min_cm"][2]) > 0.3:
                raise RuntimeError(f"Zero-float violation on {info['name']}: Z_min={info['bounds_min_cm'][2]}")
        models.append(info)
        by_name[info["name"]] = info
        print(f"  [MESH] {info['name']:30s} | tris={info['lods'][0]['triangles']:6d} | size={[round(v,1) for v in info['size_cm']]} | zmin={info['bounds_min_cm'][2]:.2f} | open={info['open_edges']}")

    manifest = {
        "project": "HillsVillageTailorShop",
        "count": len(models),
        "models": models,
    }
    mpath = OUT_ROOT / "model-manifest.json"
    mpath.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    if os.environ.get("TAILOR_SKIP_ICON") != "1":
        render_qa_and_icon(by_name)
    print(f"BLENDER_AUTHOR_DONE meshes={len(models)} manifest={mpath}")


if __name__ == "__main__":
    main()
