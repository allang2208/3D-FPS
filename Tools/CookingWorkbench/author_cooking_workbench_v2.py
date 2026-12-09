"""Author AAA Photorealistic Cooking Workbench V2 (`SM_CookingWorkbench_V2`) in Blender 5.1 headless.

Directly matches the craft, bevels, 3D ashlar masonry, vertex-color weathering, and real-scanned
Normandy PBR contrast of HillsVillageTavern PolishV2 (`SM_TavernWashStand`, `SM_TavernCookHearth`,
`SM_TavernV2_BarCanopyRack`) with +0.0 MB new texture VRAM (100% approved UE5 material reuse!):

  - Footprint: ~218 cm (X) x 98 cm (Y) x 176 cm (Z) -> exact Voxel (11, 5, 9) cell contract
  - Worktop height: Z = 90.0 cm (butcher block) / 91.0 cm (cast-iron stove deck); minZ = 0.0 cm flush
  - Orientation: Front working side faces -Y (local); high gantry & stovepipe on rear +Y
  - Left/Center Carpentry (X = -108 .. +24 cm):
      * 4 stop-chamfered 9.5x9.5 cm DarkWood posts + stepped iron foot shoes + ogee corbel brackets
      * 9-plank beveled laminated oak butcher-block top (7.6 cm thick) + bolted iron end tie-straps
      * 2 recessed-panel drawers w/ antique-bronze cup pulls & iron escutcheons
      * Forged-iron left side towel rail w/ softly draped 2K woven linen kitchen cloth
      * Heavy slatted oak lower shelf w/ iron-hooped oak stave spice keg, tied woven linen flour sack,
        and REAL imported Tavern stoneware pitcher & stacked eating bowls
      * Grooved end-grain oak carving board w/ hand-forged butcher cleaver, REAL SM_TavernWoodSpoon,
        REAL crusty SM_Bread loaf, and 2 REAL SM_Harvest_Carrot roots; stone mortar & pestle + aged leather ledger
  - Right Hand-Laid 3D Stone Hearth Stove (X = +24 .. +108 cm):
      * 5 staggered courses of individual 8-corner hand-chamfered 3D ashlar stone blocks (M_TavernV2_ChimneyStone)
        over recessed dark mortar/soot core (M_ChimneyFlueSoot) — ZERO flat brick wallpaper!
      * Heavy stepped stone plinth + beveled cast-iron stove deck w/ twin concentric burner rings & bolts
      * Recessed arched firebox w/ glowing embers (M_StaffHearthEmber) behind iron grate bars & 18-deg ajar
        arched wrought-iron firebox door w/ forged strap hinges, rivets & bronze latch + ash drawer
      * Slender riveted wrought-iron stovepipe stub (R=7.8 cm) w/ base flange, slip-joint collar & bronze damper
      * Deep riveted burnished copper stockpot (tilted hammered lid revealing hearty M_TavernBarleyStew)
      * Seasoned cast-iron skillet sizzling REAL imported SM_RoastedLargeSteak (ZERO plastic cartoon props!)
  - Rear Timber & Iron Overhead Pot-Rack Gantry (X = -104 .. +24 cm, Y = +28..+44 cm, Z = 90..175 cm):
      * Stop-chamfered DarkWood uprights + carved ogee corbels + thick beveled AgedOak upper shelf + iron rail
      * Forged utensil bar w/ bronze S-hooks hanging copper saucepan, iron ladle, bronze skimmer & meat fork
      * Upper shelf stocked w/ 3 stacked REAL SM_TavernDish stoneware plates, REAL SM_TavernPitcher,
        3 olive-glazed apothecary spice bottles w/ corks, and a rustic terracotta crock

Strict Hard-Surface Checklist Compliance (blender-hardsurface-checklist.md):
  - All imported prop FBXs pick single matching LOD mesh, rename active UV layer to 'UVMap', normalize
    world transforms, and seat minZ to exact support surface (0.00 cm float / 0.00 cm clip).
  - Bakes 3D linear VertexColor weathering (`Col`: R=crevice, G=ground scuff, B=edge burnish) matching
    MI_TavernV2_WeatheredOak & MI_TavernV2_DarkJoinery.
  - Runs degenerate-face dissolve, bowtie/slot-poly audit, and writes explicit LOD0/LOD1/LOD2 + 4 box colliders.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

ROOT = Path(r"D:/FPS3D/FPSGAME")
sys.path.insert(0, str(ROOT / "Tools/WorldGeneration/VillageTavern/Upgrade20261130"))
sys.path.insert(0, str(ROOT / "Tools/WorldGeneration/VillageTavern/PolishV2_20261201"))

from kit_core import KitMesh, V, X, Y, Z, bake_vertex_weathering, ue_to_bl
from build_v2_joinery_and_beds import add_chamfered_post, add_iron_rivet, add_lathed_post, add_ogee_corbel
from build_v2_1f_kit import add_cylinder_segment, add_wine_bottle

SRC_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207")
EXPORT_DIR = SRC_ROOT / "ExportV2"
BLENDS_DIR = SRC_ROOT / "Blends"
REV_DIR = Path(r"F:/FPSGAMEData/ArtReviews/CookingWorkbench20261207")
for d in (EXPORT_DIR, BLENDS_DIR, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Real approved project prop FBX sources (0.0 MB new textures!)
PROP_FBX = {
    "steak": [
        Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/WildlifeLoot20261207/Export/SM_RoastedLargeSteak.fbx"),
        Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/WildlifeLoot20261207/Export/SM_RoastedLargeSteak_LOD1.fbx"),
        Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/WildlifeLoot20261207/Export/SM_RoastedLargeSteak_LOD2.fbx"),
    ],
    "bread": [Path(r"D:/FPS3D/FPSGAME/SourceAssets/Bread20261003/Export/SM_Bread.fbx")] * 3,
    "carrot": [
        Path(r"D:/FPS3D/FPSGAME/SourceAssets/CropHarvest20261111/Models/Harvest_Carrot_LOD0.fbx"),
        Path(r"D:/FPS3D/FPSGAME/SourceAssets/CropHarvest20261111/Models/Harvest_Carrot_LOD1.fbx"),
        Path(r"D:/FPS3D/FPSGAME/SourceAssets/CropHarvest20261111/Models/Harvest_Carrot_LOD2.fbx"),
    ],
    "dish": [Path(r"D:/FPS3D/FPSGAME/SourceAssets/HillsVillageTavern/StonewareDetail/SM_TavernDish.fbx")] * 3,
    "pitcher": [Path(r"D:/FPS3D/FPSGAME/SourceAssets/HillsVillageTavern/StonewareDetail/SM_TavernPitcher.fbx")] * 3,
    "bowl": [Path(r"D:/FPS3D/FPSGAME/SourceAssets/HillsVillageTavern/DiningBowls/SM_TavernEatingBowl.fbx")] * 3,
    "spoon": [Path(r"D:/FPS3D/FPSGAME/SourceAssets/HillsVillageTavern/EatingUtensils/SM_TavernWoodSpoon.fbx")] * 3,
}

# Preview colors in Blender (UE binds all slots 1:1 to real scanned Tavern/Village/Food materials!)
SLOT_PREVIEW_COLORS = {
    "DarkWood": (0.13, 0.085, 0.052),
    "AgedOak": (0.24, 0.155, 0.095),
    "HearthStone": (0.34, 0.30, 0.25),
    "Soot": (0.045, 0.042, 0.038),
    "Iron": (0.095, 0.095, 0.10),
    "Brass": (0.56, 0.41, 0.17),
    "Copper": (0.52, 0.23, 0.12),
    "Stoneware": (0.44, 0.38, 0.31),
    "Terracotta": (0.42, 0.22, 0.13),
    "Linen": (0.56, 0.49, 0.39),
    "Ledger": (0.28, 0.16, 0.09),
    "Ember": (0.95, 0.28, 0.04),
    "Pottage": (0.28, 0.18, 0.09),
    "Clay": (0.46, 0.37, 0.28),
    "OliveGlaze": (0.14, 0.22, 0.12),
    "AshGlaze": (0.42, 0.41, 0.36),
    "HoneyGlaze": (0.48, 0.31, 0.12),
    "EatingWood": (0.28, 0.18, 0.10),
    "M_RoastedLargeSteak": (0.32, 0.14, 0.08),
    "Bread": (0.52, 0.34, 0.16),
    "CarrotRoot": (0.72, 0.28, 0.06),
    "Stem": (0.18, 0.32, 0.10),
    "Leaf": (0.14, 0.30, 0.09),
}


def ensure_materials() -> dict[str, bpy.types.Material]:
    mats: dict[str, bpy.types.Material] = {}
    for name, rgb in SLOT_PREVIEW_COLORS.items():
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.diffuse_color = (*rgb, 1.0)
        mats[name] = m
    return mats


# ---------------------------------------------------------------------------
# 1. Hand-Chamfered 3D Ashlar Hearth Stone Helper (from KitchenHearth/author.py)
# ---------------------------------------------------------------------------
def add_ashlar_stone(km: KitMesh, rng: random.Random, x1: float, x2: float, y1: float, y2: float,
                     z1: float, z2: float, lod: int, mat: str = "HearthStone", wear: float = 0.72):
    """Single 8-corner hand-chamfered masonry stone block matching SM_TavernCookHearth."""
    dx, dy, dz = x2 - x1, y2 - y1, z2 - z1
    if dx < 1.0 or dy < 1.0 or dz < 1.0:
        return
    r = min(wear, min(dx, dy, dz) * 0.16)
    p, q, s, t = (r * rng.uniform(0.70, 1.30) for _ in range(4))
    if lod == 0:
        profiles = ((z1, r * 0.45), (z1 + r, 0.0), (z2 - r, 0.0), (z2, r * 0.48))
    elif lod == 1:
        profiles = ((z1, r * 0.35), (z1 + r, 0.0), (z2, r * 0.38))
    else:
        profiles = ((z1, 0.12), (z2, 0.12))
    ring_list = []
    for z, inset in profiles:
        a, b, c, d = x1 + inset, x2 - inset, y1 + inset, y2 - inset
        pts = [
            (a + p, c), (b - q, c), (b, c + q), (b, d - s),
            (b - s, d), (a + t, d), (a, d - t), (a, c + p),
        ]
        ring_list.append([V((px, py, z)) for px, py in pts])
    km.rings(ring_list, grain=X, mat=mat, edge=0.0, smooth_sides=False,
             cap_bottom=True, cap_top=True, uv_scale_override=135.0)


def add_stone_course_x(km: KitMesh, rng: random.Random, x_lo: float, x_hi: float, y1: float, y2: float,
                       z1: float, z2: float, count: int, lod: int, stagger: float = 0.0):
    """Horizontal staggered ashlar stone run along X."""
    span = x_hi - x_lo
    step = span / max(count, 1)
    cuts = [x_lo]
    for i in range(1, count):
        c = x_lo + i * step + stagger + rng.uniform(-2.2, 2.2)
        if cuts[-1] + 8.0 < c < x_hi - 8.0:
            cuts.append(c)
    cuts.append(x_hi)
    for a, b in zip(cuts, cuts[1:]):
        out_jitter = rng.uniform(-0.25, 0.32)
        add_ashlar_stone(km, rng, a + 0.14, b - 0.14, y1 + out_jitter, y2 + out_jitter * 0.4,
                         z1 + 0.14, z2 - 0.14, lod=lod, wear=0.72)


def add_stone_course_y(km: KitMesh, rng: random.Random, x1: float, x2: float, y_lo: float, y_hi: float,
                       z1: float, z2: float, count: int, lod: int, stagger: float = 0.0):
    """Horizontal staggered ashlar stone run along Y."""
    span = y_hi - y_lo
    step = span / max(count, 1)
    cuts = [y_lo]
    for i in range(1, count):
        c = y_lo + i * step + stagger + rng.uniform(-2.2, 2.2)
        if cuts[-1] + 8.0 < c < y_hi - 8.0:
            cuts.append(c)
    cuts.append(y_hi)
    for a, b in zip(cuts, cuts[1:]):
        out_jitter = rng.uniform(-0.25, 0.32)
        add_ashlar_stone(km, rng, x1 + out_jitter * 0.4, x2 + out_jitter, a + 0.14, b - 0.14,
                         z1 + 0.14, z2 - 0.14, lod=lod, wear=0.72)


# ---------------------------------------------------------------------------
# 2. High-Craft Culinary Vessel & Soft-Prop Helpers (UE cm space)
# ---------------------------------------------------------------------------
def add_hollow_vessel(km: KitMesh, cx: float, cy: float, z_base: float,
                      outer_profile: list[tuple[float, float]], wall: float,
                      segs: int, mat: str, uv_scale: float = 48.0):
    """Closed watertight thick-walled turned vessel (pot, skillet, mortar, crock)."""
    # outer_profile: list of (dz, radius) from bottom center outward/upward to rim
    rings_spec = [(z_base, max(0.3, outer_profile[0][1] * 0.15))]
    for dz, r in outer_profile:
        rings_spec.append((z_base + dz, r))
    # Inner lip & cavity down to inner floor
    rim_z, rim_r = outer_profile[-1]
    rings_spec.append((z_base + rim_z, max(0.5, rim_r - wall)))
    for dz, r in reversed(outer_profile[1:-1]):
        in_z = max(wall + 0.3, dz)
        in_r = max(0.4, r - wall)
        rings_spec.append((z_base + in_z, in_r))
    rings_spec.append((z_base + wall + 0.3, max(0.3, outer_profile[0][1] * 0.15)))

    ring_list = []
    for z, r in rings_spec:
        ring_list.append([
            V((cx + r * math.cos(i * math.tau / segs),
               cy + r * math.sin(i * math.tau / segs),
               z))
            for i in range(segs)
        ])
    km.rings(ring_list, grain=Z, mat=mat, edge=0.0, smooth_sides=True,
             cap_bottom=True, cap_top=True, uv_scale_override=uv_scale)


def add_bent_handle_loop(km: KitMesh, pts: list[tuple[float, float, float]], radius: float,
                         segs: int, mat: str):
    for a, b in zip(pts, pts[1:]):
        add_cylinder_segment(km, a, b, radius, segs=segs, mat=mat, smooth=True)


def add_draped_kitchen_towel(km: KitMesh, x_bar: float, y_center: float, z_bar: float,
                             width_y: float, drop_front: float, drop_back: float, lod: int):
    """Thick folded kitchen linen cloth draped naturally with organic soft waves over side iron bar."""
    n_u = 16 if lod == 0 else (10 if lod == 1 else 6)
    n_v = 22 if lod == 0 else (14 if lod == 1 else 8)
    thick = 0.55

    # Path parameter t in [0..1]: front bottom -> up to bar -> over semicircular bar -> down back
    pts_path = []
    r_bar = 1.45
    for iv in range(n_v):
        t = iv / (n_v - 1)
        if t < 0.40:
            s = t / 0.40
            # Outer hanging leaf (-X side of bar, gentle outward drape)
            z = (z_bar - drop_front) + s * drop_front
            x = x_bar - r_bar - 1.1 * (1.0 - s) ** 1.6
            nx, nz = -1.0, 0.0
        elif t <= 0.60:
            ang = math.pi * (1.0 - (t - 0.40) / 0.20)  # pi -> 0 over top of bar
            x = x_bar + r_bar * math.cos(ang)
            z = z_bar + r_bar * math.sin(ang)
            nx, nz = math.cos(ang), math.sin(ang)
        else:
            s = (t - 0.60) / 0.40
            z = z_bar - s * drop_back
            x = x_bar + r_bar + 0.65 * (s ** 1.4)
            nx, nz = 1.0, 0.0
        pts_path.append((x, z, nx, nz, t))

    # Build top & bottom offset sheets and stitch perimeter into watertight solid cloth!
    verts = []
    top_grid = []
    bot_grid = []
    for iv, (px, pz, nx, nz, t) in enumerate(pts_path):
        hang = min(1.0, abs(t - 0.5) / 0.35)
        row_t, row_b = [], []
        for iu in range(n_u):
            u = iu / (n_u - 1)
            yy = y_center + (u - 0.5) * width_y
            # Subtle realistic fabric folds increasing toward bottom hem
            fold = (0.75 * math.sin(u * math.tau * 2.0 + 0.6) + 0.35 * math.cos(u * math.tau * 3.0)) * hang
            hem_flare = 0.6 * (u - 0.5) * hang
            p_top = V((px + nx * (thick * 0.5 + fold), yy + hem_flare, pz + nz * (thick * 0.5)))
            p_bot = V((px + nx * (-thick * 0.5 + fold), yy + hem_flare, pz + nz * (-thick * 0.5)))
            row_t.append(len(verts)); verts.append(p_top)
            row_b.append(len(verts)); verts.append(p_bot)
        top_grid.append(row_t)
        bot_grid.append(row_b)

    faces = []
    smooth_set = set()
    for iv in range(n_v - 1):
        for iu in range(n_u - 1):
            # Outer sheet
            smooth_set.add(len(faces))
            faces.append((top_grid[iv][iu], top_grid[iv][iu + 1], top_grid[iv + 1][iu + 1], top_grid[iv + 1][iu]))
            # Inner sheet (reversed)
            smooth_set.add(len(faces))
            faces.append((bot_grid[iv][iu], bot_grid[iv + 1][iu], bot_grid[iv + 1][iu + 1], bot_grid[iv][iu + 1]))
    # Stitch 4 perimeter borders for watertight thickness
    for iu in range(n_u - 1):
        faces.append((top_grid[0][iu], bot_grid[0][iu], bot_grid[0][iu + 1], top_grid[0][iu + 1]))
        faces.append((top_grid[-1][iu], top_grid[-1][iu + 1], bot_grid[-1][iu + 1], bot_grid[-1][iu]))
    for iv in range(n_v - 1):
        faces.append((top_grid[iv][0], top_grid[iv + 1][0], bot_grid[iv + 1][0], bot_grid[iv][0]))
        faces.append((top_grid[iv][-1], bot_grid[iv][-1], bot_grid[iv + 1][-1], top_grid[iv + 1][-1]))

    km.solid(verts, faces, grain=Z, mat="Linen", edge=0.0, smooth_faces=smooth_set, uv_scale_override=55.0)


def add_front_counter_towel(km: KitMesh, x_center: float, y_edge: float, z_top: float,
                            width_x: float, top_len: float, drop_z: float, lod: int):
    """Folded woven linen kitchen towel resting on butcher block front corner & draping cleanly down (-Y)."""
    n_u = 14 if lod == 0 else (9 if lod == 1 else 5)
    n_v = 20 if lod == 0 else (12 if lod == 1 else 7)
    thick = 0.50
    r_turn = 1.15

    pts_path = []
    for iv in range(n_v):
        t = iv / (n_v - 1)
        if t < 0.42:
            # Flat resting on butcher-block top (Y from y_edge + top_len -> y_edge)
            s = t / 0.42
            yy = (y_edge + top_len) - s * top_len
            zz = z_top + 0.35
            ny, nz = 0.0, 1.0
        elif t <= 0.58:
            # Rounded C1 lip turning smoothly over front oak plank corner (angle pi/2 -> pi)
            ang = math.pi * 0.5 + ((t - 0.42) / 0.16) * (math.pi * 0.5)
            yy = y_edge + r_turn * math.cos(ang)
            zz = (z_top + 0.35 - r_turn) + r_turn * math.sin(ang)
            ny, nz = math.cos(ang), math.sin(ang)
        else:
            # Soft pleated front drape hanging flush past front plank edge (staying Y >= y_edge - 1.55!)
            s = (t - 0.58) / 0.42
            yy = (y_edge - r_turn) - 0.35 * (s ** 1.3)
            zz = (z_top + 0.35 - r_turn) - s * drop_z
            ny, nz = -1.0, 0.0
        pts_path.append((yy, zz, ny, nz, t))

    verts = []
    top_grid, bot_grid = [], []
    for iv, (py, pz, ny, nz, t) in enumerate(pts_path):
        hang = max(0.0, (t - 0.55) / 0.45)
        row_t, row_b = [], []
        for iu in range(n_u):
            u = iu / (n_u - 1)
            xx = x_center + (u - 0.5) * width_x
            fold = (0.55 * math.sin(u * math.tau * 2.0 + 0.4) + 0.25 * math.cos(u * math.tau * 3.0)) * hang
            p_top = V((xx, py + ny * (thick * 0.5 + fold), pz + nz * (thick * 0.5)))
            p_bot = V((xx, py + ny * (-thick * 0.5 + fold), pz + nz * (-thick * 0.5)))
            row_t.append(len(verts)); verts.append(p_top)
            row_b.append(len(verts)); verts.append(p_bot)
        top_grid.append(row_t)
        bot_grid.append(row_b)

    faces = []
    smooth_set = set()
    for iv in range(n_v - 1):
        for iu in range(n_u - 1):
            smooth_set.add(len(faces))
            faces.append((top_grid[iv][iu], top_grid[iv + 1][iu], top_grid[iv + 1][iu + 1], top_grid[iv][iu + 1]))
            smooth_set.add(len(faces))
            faces.append((bot_grid[iv][iu], bot_grid[iv][iu + 1], bot_grid[iv + 1][iu + 1], bot_grid[iv + 1][iu]))
    for iu in range(n_u - 1):
        faces.append((top_grid[0][iu], top_grid[0][iu + 1], bot_grid[0][iu + 1], bot_grid[0][iu]))
        faces.append((top_grid[-1][iu], bot_grid[-1][iu], bot_grid[-1][iu + 1], top_grid[-1][iu + 1]))
    for iv in range(n_v - 1):
        faces.append((top_grid[iv][0], bot_grid[iv][0], bot_grid[iv + 1][0], top_grid[iv + 1][0]))
        faces.append((top_grid[iv][-1], top_grid[iv + 1][-1], bot_grid[iv + 1][-1], bot_grid[iv][-1]))

    km.solid(verts, faces, grain=X, mat="Linen", edge=0.0, smooth_faces=smooth_set, uv_scale_override=55.0)


def add_flour_sack(km: KitMesh, cx: float, cy: float, z0: float, lod: int):
    """Plump organic tied burlap/linen flour sack resting on lower shelf."""
    segs = 20 if lod == 0 else (12 if lod == 1 else 8)
    prof = [
        (0.0, 11.5), (2.5, 14.5), (7.5, 16.0), (14.5, 15.2),
        (21.5, 12.8), (26.5, 8.6), (29.0, 5.2), (30.5, 4.6),
        (32.5, 6.8), (35.5, 8.4), (36.8, 6.2),
    ]
    ring_list = []
    for dz, r in prof:
        ring = []
        for i in range(segs):
            a = i * math.tau / segs
            # Organic lumpy flour-filled silhouette + pinched pleats at neck
            bulge = 1.0 + 0.08 * math.cos(2.0 * a + 0.4) + 0.05 * math.sin(3.0 * a)
            if dz > 27.0:
                bulge += 0.14 * math.sin(6.0 * a)
            ring.append(V((cx + r * bulge * math.cos(a), cy + r * 0.86 * bulge * math.sin(a), z0 + dz)))
        ring_list.append(ring)
    km.rings(ring_list, grain=Z, mat="Linen", edge=0.0, smooth_sides=True,
             cap_bottom=True, cap_top=True, uv_scale_override=55.0)
    # Dark leather/cord neck cinch tie
    add_lathed_post(km, cx, cy, [(z0 + 29.3, 5.4), (z0 + 30.2, 5.8), (z0 + 31.0, 5.4)],
                    segs=segs, mat="Ledger", smooth_sides=True, uv_scale=35.0)


def add_stave_keg(km: KitMesh, cx: float, cy: float, z0: float, lod: int):
    """Iron-hooped oak stave brine/spice keg on lower shelf."""
    segs = 20 if lod == 0 else (12 if lod == 1 else 8)
    prof = [
        (z0, 12.2), (z0 + 1.5, 12.6), (z0 + 8.0, 14.6), (z0 + 17.5, 15.4),
        (z0 + 27.0, 14.6), (z0 + 33.5, 12.6), (z0 + 35.0, 12.2),
    ]
    add_lathed_post(km, cx, cy, prof, segs=segs, mat="AgedOak", smooth_sides=True, uv_scale=65.0)
    # 3 forged iron barrel hoops
    for dz, hr in ((4.5, 13.85), (17.5, 15.85), (30.5, 13.85)):
        add_lathed_post(km, cx, cy, [(z0 + dz - 1.2, hr), (z0 + dz + 1.2, hr)],
                        segs=segs, mat="Iron", smooth_sides=True, uv_scale=45.0)
    # Brass spigot on front (-Y)
    add_cylinder_segment(km, (cx, cy - 14.2, z0 + 7.5), (cx, cy - 19.2, z0 + 7.5), 1.15, segs=8, mat="Brass")
    add_cylinder_segment(km, (cx, cy - 18.6, z0 + 7.5), (cx, cy - 18.6, z0 + 5.2), 0.75, segs=8, mat="Brass")
    add_cylinder_segment(km, (cx - 1.8, cy - 17.2, z0 + 9.2), (cx + 1.8, cy - 17.2, z0 + 9.2), 0.55, segs=6, mat="Brass")


# ---------------------------------------------------------------------------
# 3. Main KitMesh Builder (LOD0 / LOD1 / LOD2)
# ---------------------------------------------------------------------------
def build_workbench_core(lod: int, clean_stage: bool = False) -> KitMesh:
    km = KitMesh("SM_CookingWorkbench_V2", seed=20261208, uv_scale_cm=88.0,
                 wear_ground_cm=24.0, bevel_enabled=(lod == 0))
    rng = random.Random(20261208)
    ev = 0.28 if lod == 0 else 0.0
    ev_fine = 0.16 if lod == 0 else 0.0
    segs_hi = 28 if lod == 0 else (16 if lod == 1 else 10)
    segs_md = 16 if lod == 0 else (10 if lod == 1 else 6)
    segs_lo = 10 if lod == 0 else (7 if lod == 1 else 5)

    # =====================================================================
    # A. LEFT/CENTER HEAVY OAK BUTCHER-BLOCK TABLE (X = -108 .. +24, Y = -48 .. +48)
    #    Matches SM_TavernWashStand / SM_TavernV2_BarCanopyRack craft & contrast!
    # =====================================================================
    z_top = 90.0
    slab_th = 7.6
    z_apron_top = z_top - slab_th  # 82.4
    z_apron_bot = 63.0
    z_shelf = 22.0

    # 4 Stop-chamfered 9.5x9.5 cm monumental oak legs + forged iron floor shoes + rivets
    leg_positions = [(-101.0, -40.5), (-101.0, 40.5), (18.5, -40.5), (18.5, 40.5)]
    for lx, ly in leg_positions:
        # Forged iron protective floor shoe (Z = 0.0 .. 8.0)
        km.box(lx - 5.1, lx + 5.1, ly - 5.1, ly + 5.1, 0.0, 8.0, mat="Iron", edge=ev_fine, grain=Z)
        # Main stop-chamfered oak post (Z = 8.0 .. 82.6)
        add_chamfered_post(km, lx, ly, 8.0, z_apron_top + 0.2, 4.75, 4.75, 1.35, mat="DarkWood", edge=ev)
        # Forged iron ankle & hip banding rivets on front legs
        if lod == 0 and ly < 0:
            for rx in (-2.4, 2.4):
                add_iron_rivet(km, lx + rx, ly - 5.15, 4.2, 0, -1, 0, r=0.65, h=0.45, mat="Brass")
                add_iron_rivet(km, lx + rx, ly - 4.80, 74.0, 0, -1, 0, r=0.65, h=0.45, mat="Iron")

    # Heavy mortised apron rails (front recessed drawer frame, rear & sides)
    # Left & right side aprons
    km.box(-104.0, -98.0, -36.0, 36.0, z_apron_bot, z_apron_top, mat="DarkWood", edge=ev, grain=Y)
    km.box(15.5, 21.5, -36.0, 36.0, z_apron_bot, z_apron_top, mat="DarkWood", edge=ev, grain=Y)
    # Rear apron panel
    km.box(-97.0, 15.0, 37.5, 43.0, z_apron_bot, z_apron_top, mat="DarkWood", edge=ev, grain=X)
    # Front drawer rail dividers (top, bottom, center mullion)
    km.box(-97.0, 15.0, -44.2, -37.2, z_apron_top - 3.2, z_apron_top, mat="DarkWood", edge=ev, grain=X)
    km.box(-97.0, 15.0, -44.2, -37.2, z_apron_bot, z_apron_bot + 3.2, mat="DarkWood", edge=ev, grain=X)
    km.box(-43.5, -38.5, -44.2, -37.2, z_apron_bot + 3.0, z_apron_top - 3.0, mat="DarkWood", edge=ev, grain=Z)
    # Recessed dark drawer backing box (prevents seeing gaps)
    km.box(-96.0, 14.0, -39.5, 38.0, z_apron_bot + 1.0, z_apron_top - 1.0, mat="DarkWood", edge=0.0, grain=X)

    # 2 Molded Recessed-Panel Drawers + Antique-Bronze Cup Pulls
    for dx0, dx1 in ((-95.5, -44.5), (-37.5, 13.5)):
        d_cx = 0.5 * (dx0 + dx1)
        # Drawer recessed center panel (AgedOak contrast!)
        km.box(dx0 + 2.8, dx1 - 2.8, -44.6, -42.2, z_apron_bot + 5.8, z_apron_top - 5.8, mat="AgedOak", edge=ev_fine, grain=X)
        # Drawer molded outer stiles & rails (DarkWood)
        km.box(dx0, dx1, -45.6, -43.2, z_apron_top - 6.0, z_apron_top - 3.5, mat="DarkWood", edge=ev_fine, grain=X)
        km.box(dx0, dx1, -45.6, -43.2, z_apron_bot + 3.5, z_apron_bot + 6.0, mat="DarkWood", edge=ev_fine, grain=X)
        km.box(dx0, dx0 + 3.0, -45.6, -43.2, z_apron_bot + 5.8, z_apron_top - 5.8, mat="DarkWood", edge=ev_fine, grain=Z)
        km.box(dx1 - 3.0, dx1, -45.6, -43.2, z_apron_bot + 5.8, z_apron_top - 5.8, mat="DarkWood", edge=ev_fine, grain=Z)
        # Forged antique-bronze drawer cup pull + backing plate
        km.box(d_cx - 6.2, d_cx + 6.2, -46.2, -44.5, 71.2, 74.6, mat="Iron", edge=ev_fine, grain=X)
        add_bent_handle_loop(km, [
            (d_cx - 4.4, -45.6, 72.9),
            (d_cx - 3.6, -48.2, 72.5),
            (d_cx, -48.6, 72.2),
            (d_cx + 3.6, -48.2, 72.5),
            (d_cx + 4.4, -45.6, 72.9),
        ], radius=0.72, segs=segs_lo, mat="Brass")
        if lod == 0:
            add_iron_rivet(km, d_cx - 5.2, -46.25, 72.9, 0, -1, 0, r=0.55, h=0.4, mat="Brass")
            add_iron_rivet(km, d_cx + 5.2, -46.25, 72.9, 0, -1, 0, r=0.55, h=0.4, mat="Brass")

    # Carved Medieval Ogee Corbels under tabletop corners (front & flanks!)
    add_ogee_corbel(km, -101.0, -1.0, -43.0, -38.0, z_apron_bot + 2.0, z_apron_top, 6.2, mat="DarkWood", steps=7 if lod == 0 else 4)
    add_ogee_corbel(km, -101.0, -1.0, 38.0, 43.0, z_apron_bot + 2.0, z_apron_top, 6.2, mat="DarkWood", steps=7 if lod == 0 else 4)

    # Heavy Lower Stretchers & Individual Slatted Oak Shelf Planks (Z = 18..22.8)
    km.box(-102.0, 19.5, -43.0, -38.0, 17.0, 22.0, mat="DarkWood", edge=ev, grain=X)
    km.box(-102.0, 19.5, 38.0, 43.0, 17.0, 22.0, mat="DarkWood", edge=ev, grain=X)
    km.box(-103.5, -98.5, -38.5, 38.5, 17.0, 22.0, mat="DarkWood", edge=ev, grain=Y)
    km.box(16.0, 21.0, -38.5, 38.5, 17.0, 22.0, mat="DarkWood", edge=ev, grain=Y)
    # Center support cross-cleat
    km.box(-43.5, -38.5, -38.0, 38.0, 17.5, 21.6, mat="DarkWood", edge=ev_fine, grain=Y)
    # 7 beveled AgedOak shelf planks with visible air gaps (matches WashStand shelf!)
    n_slats = 7
    slat_y0, slat_y1 = -37.2, 37.2
    slat_step = (slat_y1 - slat_y0) / n_slats
    for k in range(n_slats):
        sy0 = slat_y0 + k * slat_step + 0.55
        sy1 = slat_y0 + (k + 1) * slat_step - 0.55
        dz_j = rng.uniform(-0.10, 0.10)
        km.box(-98.0, 15.8, sy0, sy1, 21.2, 23.6 + dz_j, mat="AgedOak", edge=ev_fine, grain=X)

    # Thick 7.6 cm Multi-Plank Laminated Butcher-Block Top (9 individually beveled oak planks!)
    n_planks = 9
    py0, py1 = -48.0, 48.0
    p_step = (py1 - py0) / n_planks
    for k in range(n_planks):
        y_a = py0 + k * p_step + 0.14
        y_b = py0 + (k + 1) * p_step - 0.14
        dz_j = rng.uniform(-0.08, 0.08)
        km.box(-108.0, 25.0, y_a, y_b, z_apron_top, z_top + dz_j, mat="AgedOak", edge=ev, grain=X)
    # Heavy DarkWood end breadboard battens + bolted forged-iron tie straps on left end (-108 cm)
    km.box(-109.2, -107.6, -47.2, 47.2, z_apron_top + 1.2, z_top - 1.2, mat="Iron", edge=ev_fine, grain=Y)
    if lod < 2:
        for ry in (-36.0, -12.0, 12.0, 36.0):
            add_iron_rivet(km, -109.25, ry, z_apron_top + 3.8, -1, 0, 0, r=1.15, h=0.75, mat="Brass")
    # Forged-iron front corner reinforcement angle brackets
    for sx in (-107.6, 20.5):
        km.box(sx - 1.0, sx + 5.0, -48.3, -47.2, z_apron_top + 1.4, z_top - 1.4, mat="Iron", edge=ev_fine, grain=X)

    # Left-Flank Forged-Iron Kitchen Towel Bar + Draped Woven Linen Cloth (tucked neatly under -108 cm slab overhang!)
    add_cylinder_segment(km, (-103.5, -24.0, 74.0), (-106.8, -24.0, 74.0), 0.85, segs=segs_lo, mat="Iron")
    add_cylinder_segment(km, (-103.5, 16.0, 74.0), (-106.8, 16.0, 74.0), 0.85, segs=segs_lo, mat="Iron")
    add_cylinder_segment(km, (-106.8, -25.5, 74.0), (-106.8, 17.5, 74.0), 0.90, segs=segs_lo, mat="Iron")
    add_draped_kitchen_towel(km, -106.8, -4.0, 74.0, width_y=27.0, drop_front=29.0, drop_back=23.0, lod=lod)

    # Front-edge folded woven linen kitchen cloth draped over tabletop overhang (echoes SM_TavernWashStand!)
    add_front_counter_towel(km, x_center=-92.0, y_edge=-48.0, z_top=z_top, width_x=22.0, top_len=21.0, drop_z=23.5, lod=lod)

    # =====================================================================
    # B. RIGHT HAND-LAID 3D ASHLAR STONE HEARTH STOVE (X = +24 .. +108, Y = -47 .. +47)
    #    100% real 3D chamfered masonry blocks matching SM_TavernCookHearth (ZERO flat brick!)
    # =====================================================================
    sx0, sx1 = 24.5, 108.0
    sy0, sy1 = -46.5, 46.5
    z_plinth = 10.5
    z_deck_bot = 86.2
    z_deck_top = 91.0

    # Recessed dark soot-mortar core split around open recessed firebox cavity (X=[46..86], Y=[sy0+1.5..sy0+17], Z=[31..67])!
    km.box(sx0 + 1.8, sx1 - 1.8, sy0 + 17.5, sy1 - 1.8, 0.0, z_deck_bot + 0.5, mat="Soot", edge=0.0, grain=Z)
    km.box(sx0 + 1.8, 45.2, sy0 + 1.8, sy0 + 18.0, 0.0, z_deck_bot + 0.5, mat="Soot", edge=0.0, grain=Z)
    km.box(86.8, sx1 - 1.8, sy0 + 1.8, sy0 + 18.0, 0.0, z_deck_bot + 0.5, mat="Soot", edge=0.0, grain=Z)
    km.box(44.5, 87.5, sy0 + 1.8, sy0 + 18.0, 0.0, 31.5, mat="Soot", edge=0.0, grain=X)
    km.box(44.5, 87.5, sy0 + 1.8, sy0 + 18.0, 66.5, z_deck_bot + 0.5, mat="Soot", edge=0.0, grain=X)

    # Stepped Stone Plinth Base (Z = 0.0 .. 10.5)
    add_stone_course_x(km, rng, sx0 - 1.0, sx1 + 1.0, sy0 - 1.2, sy0 + 12.0, 0.0, z_plinth, 3, lod, stagger=1.0)
    add_stone_course_x(km, rng, sx0 - 1.0, sx1 + 1.0, sy1 - 12.0, sy1 + 1.2, 0.0, z_plinth, 3, lod, stagger=-1.0)
    add_stone_course_y(km, rng, sx1 - 12.0, sx1 + 1.2, sy0 + 11.5, sy1 - 11.5, 0.0, z_plinth, 3, lod, stagger=0.0)
    add_stone_course_y(km, rng, sx0 - 1.0, sx0 + 10.0, sy0 + 11.5, sy1 - 11.5, 0.0, z_plinth, 3, lod, stagger=1.5)

    # 5 Staggered Courses of Individual Hand-Chamfered Ashlar Stone Blocks (Z = 10.5 .. 86.2)
    # Front (-Y) leaves a recessed firebox + ash-box opening in X = [45.0 .. 87.0], Z = [12.0 .. 68.0]!
    course_zs = [10.5, 25.6, 40.8, 56.0, 71.2, z_deck_bot]
    for ci, (za, zb) in enumerate(zip(course_zs, course_zs[1:])):
        stag = 4.5 if (ci % 2 == 1) else -4.5
        # Rear wall (+Y, continuous masonry)
        add_stone_course_x(km, rng, sx0, sx1, sy1 - 12.0, sy1, za, zb, 4, lod, stagger=stag)
        # Right outer flank (+X, continuous masonry)
        add_stone_course_y(km, rng, sx1 - 12.0, sx1, sy0, sy1 - 11.5, za, zb, 4, lod, stagger=-stag)
        # Left masonry pier facing butcher-block underside (X = 24.5 .. 35.5)
        add_stone_course_y(km, rng, sx0, sx0 + 11.0, sy0, sy1 - 11.5, za, zb, 4, lod, stagger=stag)
        # Front face (-Y): lintel course on top (ci == 4), flanking piers around firebox below!
        if ci == 4:
            # Heavy dressed keystone lintel stones across top of firebox!
            add_ashlar_stone(km, rng, sx0, 46.0, sy0, sy0 + 12.0, za + 0.2, zb - 0.2, lod, wear=1.0)
            add_ashlar_stone(km, rng, 46.4, 85.6, sy0 - 0.6, sy0 + 13.0, za + 0.2, zb - 0.2, lod, wear=1.15)
            add_ashlar_stone(km, rng, 86.0, sx1, sy0, sy0 + 12.0, za + 0.2, zb - 0.2, lod, wear=1.0)
        else:
            # Left & right stone piers flanking recessed cast-iron firebox
            add_ashlar_stone(km, rng, sx0, 44.8, sy0, sy0 + 12.0, za + 0.2, zb - 0.2, lod, wear=1.0)
            add_ashlar_stone(km, rng, 87.2, sx1, sy0, sy0 + 12.0, za + 0.2, zb - 0.2, lod, wear=1.0)

    # Recessed Cast-Iron Firebox Surround, Glowing Ember Bed, Grate Bars & Ajar Arched Firebox Door!
    fb_x0, fb_x1 = 44.5, 87.5
    fb_cx = 0.5 * (fb_x0 + fb_x1)  # 66.0
    # Heavy bolted cast-iron firebox frame plate (flush with front stone face Y = -46.8)
    km.box(fb_x0 - 2.0, fb_x0 + 3.5, sy0 - 1.2, sy0 + 4.0, 11.0, 71.5, mat="Iron", edge=ev_fine, grain=Z)
    km.box(fb_x1 - 3.5, fb_x1 + 2.0, sy0 - 1.2, sy0 + 4.0, 11.0, 71.5, mat="Iron", edge=ev_fine, grain=Z)
    km.box(fb_x0 - 2.0, fb_x1 + 2.0, sy0 - 1.2, sy0 + 4.0, 66.0, 71.5, mat="Iron", edge=ev_fine, grain=X)
    km.box(fb_x0 - 2.0, fb_x1 + 2.0, sy0 - 1.2, sy0 + 4.0, 26.0, 31.0, mat="Iron", edge=ev_fine, grain=X)
    km.box(fb_x0 - 2.0, fb_x1 + 2.0, sy0 - 1.2, sy0 + 4.0, 11.0, 14.5, mat="Iron", edge=ev_fine, grain=X)
    # Lower Pull-out Ash Pan Drawer (Z = 14.5 .. 26.0) with bronze knob
    km.box(fb_x0 + 3.8, fb_x1 - 3.8, sy0 - 1.8, sy0 + 1.5, 15.0, 25.5, mat="Iron", edge=ev_fine, grain=X)
    add_lathed_post(km, fb_cx, sy0 - 2.8, [(19.0, 0.8), (20.2, 1.8), (21.4, 0.8)], segs=segs_lo, mat="Brass")
    # Recessed Soot-Blackened Firebox Chamber + Rich Glowing Ember Coal Bed + Charred Logs behind Iron Grate Bars!
    km.box(fb_x0 + 3.0, fb_x1 - 3.0, sy0 + 1.5, sy0 + 17.5, 31.0, 34.5, mat="Soot", edge=0.0, grain=X)
    # Sculpted glowing ember coal mound rising high into grate window (Z = 34.0 .. 49.5 -> warm unmistakable glow!)
    ember_specs = [
        (53.0, sy0 + 6.5, 34.2, 6.2, 10.5),
        (60.5, sy0 + 8.0, 34.2, 7.0, 13.8),
        (67.0, sy0 + 7.2, 34.2, 7.6, 15.2),
        (73.5, sy0 + 8.5, 34.2, 6.8, 13.0),
        (79.5, sy0 + 6.8, 34.2, 5.8, 10.0),
        (64.0, sy0 + 12.2, 35.0, 9.5, 16.5),
    ]
    for ex, ey, ez, er, eh in (ember_specs if lod < 2 else ember_specs[::2]):
        add_lathed_post(km, ex, ey, [
            (ez, er), (ez + eh * 0.45, er * 0.92), (ez + eh * 0.82, er * 0.62), (ez + eh, er * 0.25),
        ], segs=10 if lod == 0 else 6, mat="Ember", smooth_sides=True, uv_scale=32.0)
    # Two crossed charred hardwood billets resting atop glowing coals
    add_cylinder_segment(km, (52.5, sy0 + 6.2, 41.5), (73.5, sy0 + 10.8, 49.5), 2.1, segs=7, mat="Soot")
    add_cylinder_segment(km, (79.0, sy0 + 6.8, 42.0), (59.0, sy0 + 11.5, 48.0), 1.9, segs=7, mat="Soot")

    # Flush Wrought-Iron Firebox Door with Open Barred Grate Window (Z = 36.0 .. 61.0 -> glowing coals clearly visible!)
    door_w = 34.0
    old_pose = km.pose
    km.pose = old_pose @ Matrix.Translation(V((49.0, sy0 - 0.6, 31.2)))
    # Outer iron door frame (left/right stiles, narrow bottom rail, top rail — wide open grate window Z=4.8..29.5!)
    km.box(0.0, 4.2, -1.6, 0.2, 0.0, 34.4, mat="Iron", edge=ev_fine, grain=Z)
    km.box(door_w - 4.2, door_w, -1.6, 0.2, 0.0, 34.4, mat="Iron", edge=ev_fine, grain=Z)
    km.box(0.0, door_w, -1.6, 0.2, 0.0, 4.8, mat="Iron", edge=ev_fine, grain=X)
    km.box(0.0, door_w, -1.6, 0.2, 29.5, 34.4, mat="Iron", edge=ev_fine, grain=X)
    # 5 slender forged vertical grate bars + mid crossbar framing glowing ember bed cleanly
    for bx in (8.0, 12.5, 17.0, 21.5, 26.0):
        add_cylinder_segment(km, (bx, -0.7, 4.5), (bx, -0.7, 29.8), 0.52, segs=6, mat="Iron")
    km.box(3.8, door_w - 3.8, -1.3, -0.1, 16.5, 18.0, mat="Iron", edge=ev_fine, grain=X)
    # Forged strap hinges + brass rivets + flush latch handle (stays strictly inside Y >= -49.5 cm!)
    for hz in (2.5, 31.8):
        km.box(-0.6, 18.0, -2.2, -1.4, hz - 1.4, hz + 1.4, mat="Iron", edge=ev_fine, grain=X)
        if lod == 0:
            for rx in (3.0, 10.0, 15.8):
                add_iron_rivet(km, rx, -2.25, hz, 0, -1, 0, r=0.58, h=0.38, mat="Brass")
    add_bent_handle_loop(km, [
        (door_w - 2.2, -1.6, 21.0), (door_w - 2.2, -3.7, 21.0),
        (door_w - 2.2, -3.7, 13.5), (door_w - 2.2, -1.6, 13.5),
    ], radius=0.60, segs=segs_lo, mat="Brass")
    km.pose = old_pose

    # Heavy Overhanging Beveled Cast-Iron Stove Deck (Z = 86.2 .. 91.0) + Twin Concentric Burner Rings!
    km.box(sx0 - 1.2, sx1 + 1.8, sy0 - 2.0, sy1 + 1.6, z_deck_bot, z_deck_top, mat="Iron", edge=ev, grain=X)
    # Decorative forged-iron fascia trim & bolts along front stove lip
    if lod < 2:
        for bx in (32.0, 50.0, 68.0, 86.0, 102.0):
            add_iron_rivet(km, bx, sy0 - 2.05, 88.6, 0, -1, 0, r=0.95, h=0.6, mat="Brass")
    # Concentric cast-iron stove burner rings (rear burner for copper stockpot, front burner for cast-iron skillet)
    for bx, by, br in ((58.0, 15.0, 15.5), (58.0, -18.5, 14.0)):
        add_lathed_post(km, bx, by, [(z_deck_top - 0.1, br + 1.6), (z_deck_top + 0.7, br + 1.1), (z_deck_top + 0.7, br - 0.8)],
                        segs=segs_md, mat="Iron", smooth_sides=True, uv_scale=45.0)
        add_lathed_post(km, bx, by, [(z_deck_top - 0.1, br * 0.58), (z_deck_top + 0.55, br * 0.52)],
                        segs=segs_md, mat="Soot", smooth_sides=True, uv_scale=45.0)

    # Slender Authentic Riveted Wrought-Iron Stovepipe Flue Stub (X = +91.0, Y = +28.0, Z = 91.0 .. 175.0)
    flue_x, flue_y = 91.0, 28.0
    flue_prof = [
        (z_deck_top, 11.5), (z_deck_top + 2.5, 11.2), (z_deck_top + 4.0, 8.8),  # Bolted cast-iron base collar
        (132.0, 8.2), (133.5, 9.1), (136.5, 9.1), (138.0, 8.0),                 # Ribbed slip-joint seam ring
        (171.5, 7.6), (173.0, 8.6), (175.0, 8.6), (175.5, 7.4),                 # Beveled upper lip
    ]
    add_lathed_post(km, flue_x, flue_y, flue_prof, segs=segs_hi, mat="Iron", smooth_sides=True, uv_scale=60.0)
    # Soot dark recess inside top of flue
    add_lathed_post(km, flue_x, flue_y, [(174.5, 6.4), (175.3, 6.4)], segs=segs_md, mat="Soot", smooth_sides=True)
    # Antique-bronze flue damper butterfly rod & coiled handle!
    add_cylinder_segment(km, (flue_x - 10.5, flue_y, 122.0), (flue_x + 10.5, flue_y, 122.0), 0.6, segs=6, mat="Iron")
    add_lathed_post(km, flue_x - 11.5, flue_y, [(119.5, 1.5), (122.0, 2.2), (124.5, 1.5)], segs=segs_lo, mat="Brass")
    if lod == 0:
        for i in range(8):
            a = i * math.tau / 8.0
            add_iron_rivet(km, flue_x + 9.2 * math.cos(a), flue_y + 9.2 * math.sin(a), 135.0,
                           math.cos(a), math.sin(a), 0, r=0.55, h=0.45, mat="Brass")

    # =====================================================================
    # C. REAR HEAVY TIMBER & FORGED-IRON POT-RACK GANTRY (X = -104 .. +24, Y = +26 .. +44, Z = 90 .. 175)
    #    Directly echoes SM_TavernV2_BarCanopyRack craft!
    # =====================================================================
    g_y = 35.5
    z_shelf_hi = 148.0
    z_rail_bar = 135.0
    for gx in (-100.0, 17.5):
        # Forged iron post base brackets bolted onto butcher block
        km.box(gx - 4.4, gx + 4.4, g_y - 4.4, g_y + 4.4, z_top - 0.2, z_top + 4.2, mat="Iron", edge=ev_fine, grain=Z)
        # Stop-chamfered DarkWood gantry upright post (Z = 94 .. 168)
        add_chamfered_post(km, gx, g_y, z_top + 4.0, 168.0, 3.6, 3.6, 1.0, mat="DarkWood", edge=ev)
        # Turned medieval oak finial cap atop each post (Z = 168 .. 175.8)
        add_lathed_post(km, gx, g_y, [
            (168.0, 3.4), (169.5, 4.1), (171.2, 2.6), (173.4, 3.5), (175.2, 1.8), (175.8, 0.4),
        ], segs=segs_md, mat="DarkWood", smooth_sides=True)
        # Carved ogee corbels supporting upper spice shelf
        corb_dir = 1.0 if gx < 0 else -1.0
        add_ogee_corbel(km, gx + corb_dir * 3.4, corb_dir, g_y - 2.6, g_y + 2.6,
                        z_shelf_hi - 16.0, z_shelf_hi - 1.5, 11.5, mat="DarkWood", steps=6 if lod == 0 else 4)

    # Heavy Rear Structural Cross-Beam & Forged Iron Retaining Back-Rail
    km.box(-103.0, 21.0, g_y + 2.2, g_y + 6.5, z_shelf_hi - 5.5, z_shelf_hi + 1.5, mat="DarkWood", edge=ev, grain=X)
    # Thick Beveled AgedOak Upper Spice Shelf (Z = 148.0 .. 152.0, Y = 22.0 .. 44.5)
    km.box(-105.5, 23.0, 22.0, 33.2, z_shelf_hi, z_shelf_hi + 4.0, mat="AgedOak", edge=ev, grain=X)
    km.box(-105.5, 23.0, 33.5, 44.5, z_shelf_hi, z_shelf_hi + 4.0, mat="AgedOak", edge=ev, grain=X)
    # Forged-iron front anti-slip spice retaining gallery rail (Z = 156.5) + posts
    add_cylinder_segment(km, (-101.0, 23.6, 157.0), (18.5, 23.6, 157.0), 0.65, segs=segs_lo, mat="Iron")
    for px in (-101.0, -61.0, -21.0, 18.5):
        add_cylinder_segment(km, (px, 23.6, z_shelf_hi + 3.8), (px, 23.6, 157.5), 0.62, segs=segs_lo, mat="Iron")
        if lod < 2:
            add_lathed_post(km, px, 23.6, [(157.2, 1.05), (158.8, 0.5)], segs=segs_lo, mat="Brass")

    # Hanging Forged-Iron Utensil Rail (Z = 135.0, Y = 29.0) + 4 Bronze S-Hooks + Hanging Cookware!
    add_cylinder_segment(km, (-98.0, 29.0, z_rail_bar), (15.5, 29.0, z_rail_bar), 1.05, segs=segs_lo, mat="Iron")
    for ux in (-96.5, 14.0):
        add_cylinder_segment(km, (ux, 29.0, z_rail_bar), (ux, g_y, z_rail_bar), 0.9, segs=segs_lo, mat="Iron")

    # 1) Hanging Burnished Copper Saucepan (X = -78)
    for hx in (-78.0, -52.0, -28.0, -4.0):
        add_cylinder_segment(km, (hx, 29.0, z_rail_bar + 1.4), (hx, 29.0, z_rail_bar - 4.4), 0.42, segs=6, mat="Brass")
    # Saucepan hanging vertically by iron handle at X=-78
    add_cylinder_segment(km, (-78.0, 28.4, 130.8), (-78.0, 28.4, 116.5), 0.72, segs=segs_lo, mat="Iron")
    # Pan body oriented face-forward (-Y) via local pose rotation
    km.pose = Matrix.Translation(V((-78.0, 27.6, 108.5))) @ Euler((math.radians(90.0), 0.0, 0.0)).to_matrix().to_4x4()
    add_hollow_vessel(km, 0.0, 0.0, -4.2, [(0.0, 7.6), (1.0, 8.2), (7.6, 8.6), (8.4, 9.1)], wall=0.85, segs=segs_md, mat="Copper")
    km.pose = Matrix.Identity(4)

    # 2) Hanging Forged-Iron Soup Ladle (X = -52)
    add_cylinder_segment(km, (-52.0, 29.0, 130.8), (-52.0, 29.0, 107.0), 0.55, segs=segs_lo, mat="Iron")
    km.pose = Matrix.Translation(V((-52.0, 27.2, 104.5))) @ Euler((math.radians(78.0), 0.0, 0.0)).to_matrix().to_4x4()
    add_hollow_vessel(km, 0.0, 0.0, -3.5, [(0.0, 2.2), (1.8, 4.4), (4.6, 5.2)], wall=0.55, segs=segs_lo, mat="Iron")
    km.pose = Matrix.Identity(4)

    # 3) Hanging Hammered Copper Basting Ladle / Dished Skimmer (X = -28)
    add_cylinder_segment(km, (-28.0, 29.0, 130.8), (-28.0, 29.0, 108.5), 0.52, segs=segs_lo, mat="Brass")
    km.pose = Matrix.Translation(V((-28.0, 27.6, 104.5))) @ Euler((math.radians(78.0), 0.0, 0.0)).to_matrix().to_4x4()
    add_hollow_vessel(km, 0.0, 0.0, -3.2, [(0.0, 2.2), (1.6, 4.8), (4.2, 5.8), (4.8, 6.2)], wall=0.55, segs=segs_md, mat="Copper")
    km.pose = Matrix.Identity(4)

    # 4) Hanging Two-Prong Forged Roasting Fork (X = -4)
    add_cylinder_segment(km, (-4.0, 29.0, 130.8), (-4.0, 29.0, 111.5), 0.52, segs=segs_lo, mat="Iron")
    add_cylinder_segment(km, (-4.0, 29.0, 112.0), (-6.2, 29.0, 108.8), 0.45, segs=6, mat="Iron")
    add_cylinder_segment(km, (-6.2, 29.0, 108.8), (-6.2, 29.0, 100.5), 0.36, segs=6, mat="Iron")
    add_cylinder_segment(km, (-4.0, 29.0, 112.0), (-1.8, 29.0, 108.8), 0.45, segs=6, mat="Iron")
    add_cylinder_segment(km, (-1.8, 29.0, 108.8), (-1.8, 29.0, 100.5), 0.36, segs=6, mat="Iron")

    # =====================================================================
    # D. HERO COOKWARE & CRAFT PROPS (STOVE + BUTCHER BLOCK + SHELVES)
    # =====================================================================
    # 1. Deep Riveted Burnished Copper Stockpot on Rear Burner (X = +58, Y = +15, Z = 91.1)
    pot_x, pot_y, pot_z = 58.0, 15.0, z_deck_top + 0.1
    add_hollow_vessel(km, pot_x, pot_y, pot_z, [
        (0.0, 12.6), (1.8, 13.8), (11.0, 14.8), (19.5, 14.4), (21.0, 15.3), (22.0, 14.9),
    ], wall=1.1, segs=segs_hi, mat="Copper", uv_scale=42.0)
    # Simmering Hearty Barley Stew surface inside stockpot (M_TavernBarleyStew!)
    add_lathed_post(km, pot_x, pot_y, [(pot_z + 16.2, 13.3), (pot_z + 17.2, 13.4)],
                    segs=segs_md, mat="Pottage", smooth_sides=True, uv_scale=30.0)
    # Twin forged bronze side handles on stockpot
    for sy in (-1.0, 1.0):
        add_bent_handle_loop(km, [
            (pot_x - 3.6, pot_y + sy * 14.3, pot_z + 16.5),
            (pot_x - 3.0, pot_y + sy * 18.2, pot_z + 17.8),
            (pot_x + 3.0, pot_y + sy * 18.2, pot_z + 17.8),
            (pot_x + 3.6, pot_y + sy * 14.3, pot_z + 16.5),
        ], radius=0.82, segs=segs_lo, mat="Brass")
    # Slightly ajar hammered copper lid resting at natural angle (reveals simmering stew!)
    km.pose = Matrix.Translation(V((pot_x + 2.8, pot_y + 2.2, pot_z + 22.1))) @ Euler((math.radians(10.0), math.radians(-11.0), 0.0)).to_matrix().to_4x4()
    add_lathed_post(km, 0.0, 0.0, [
        (0.0, 14.8), (0.8, 15.2), (2.4, 12.6), (3.8, 6.2), (4.2, 1.5),
    ], segs=segs_hi, mat="Copper", smooth_sides=True, uv_scale=42.0)
    add_bent_handle_loop(km, [(-3.2, 0.0, 3.6), (-2.4, 0.0, 6.6), (2.4, 0.0, 6.6), (3.2, 0.0, 3.6)],
                         radius=0.68, segs=segs_lo, mat="Brass")
    km.pose = Matrix.Identity(4)

    # 2. Heavy Seasoned Cast-Iron Skillet on Front Burner (omitted in clean_stage so live interactive Wok/StewPot owns the burner!)
    if not clean_stage:
        sk_x, sk_y, sk_z = 58.0, -18.5, z_deck_top + 0.1
        add_hollow_vessel(km, sk_x, sk_y, sk_z, [
            (0.0, 11.8), (0.9, 12.6), (4.8, 13.8), (5.5, 14.4),
        ], wall=0.95, segs=segs_hi, mat="Iron", uv_scale=45.0)
        # Long forged cast-iron skillet handle angling safely along -X inside deck perimeter (never protrudes past front edge!)
        km.pose = Matrix.Translation(V((sk_x, sk_y, sk_z + 4.4))) @ Euler((0.0, 0.0, math.radians(-162.0))).to_matrix().to_4x4()
        km.box(13.2, 29.5, -1.65, 1.65, -0.5, 0.95, mat="Iron", edge=ev_fine, grain=X)
        km.pose = Matrix.Identity(4)

    # 3. Heavy Grooved End-Grain Oak Carving Board (X = -60, Y = -4, Z = 90.0 .. 94.2)
    cb_x, cb_y, cb_z = -60.0, -4.0, z_top
    km.box(cb_x - 27.0, cb_x + 27.0, cb_y - 20.5, cb_y + 20.5, cb_z, cb_z + 4.0, mat="DarkWood", edge=ev, grain=X)
    # Recessed lighter oak cutting face framed by raised drip border
    km.box(cb_x - 24.0, cb_x + 24.0, cb_y - 17.5, cb_y + 17.5, cb_z + 3.6, cb_z + 4.25, mat="AgedOak", edge=ev_fine, grain=X)

    # 4. Hand-Forged Chef's Butcher Cleaver resting cleanly on Carving Board
    # Omitted in clean_stage so live interactive SM_CookingKnife owns the chopping board with zero duplicates!
    if not clean_stage:
        cl_pos = (-43.0, -11.5, cb_z + 4.3)
        cl_yaw = 24.0
        km.pose = Matrix.Translation(V(cl_pos)) @ Euler((0.0, 0.0, math.radians(cl_yaw))).to_matrix().to_4x4()
        # Wide rectangular beveled cleaver blade + hanging eye
        km.box(-10.5, 9.5, -4.2, 4.2, 0.0, 0.42, mat="Iron", edge=0.08 if lod == 0 else 0.0, grain=X)
        # Bolster + riveted DarkWood full-tang handle
        km.box(9.4, 11.2, -1.6, 1.6, -0.3, 0.9, mat="Brass", edge=0.06 if lod == 0 else 0.0, grain=X)
        km.box(11.0, 23.0, -1.75, 1.75, -0.55, 1.25, mat="DarkWood", edge=ev_fine, grain=X)
        if lod == 0:
            for rx in (13.5, 17.0, 20.5):
                add_iron_rivet(km, rx, 0.0, 1.30, 0, 0, 1, r=0.45, h=0.25, mat="Brass")
        km.pose = Matrix.Identity(4)

    # 5. Thick-Walled Stone Mortar & Pestle (X = -10, Y = +8, Z = 90.0) — omitted in clean_stage so active serving plate (-12, +10) has 0 clipping!
    if not clean_stage:
        add_hollow_vessel(km, -10.0, 8.0, z_top, [
            (0.0, 6.4), (2.2, 7.6), (7.0, 8.8), (11.5, 9.4), (12.6, 9.8),
        ], wall=2.0, segs=segs_md, mat="Stoneware", uv_scale=42.0)
        add_cylinder_segment(km, (-11.5, 7.5, z_top + 4.2), (-5.0, 11.0, z_top + 18.8), 1.65, segs=segs_lo, mat="Stoneware")

    # 6. Angled Open Leather Recipe Ledger on Oak Easel facing the cook (-Y!) (X = -93, Y = +11, Z = 90.0)
    km.pose = Matrix.Translation(V((-93.0, 11.0, z_top))) @ Euler((0.0, 0.0, math.radians(-18.0))).to_matrix().to_4x4()
    km.box(-10.5, 10.5, -8.0, 8.0, 0.0, 1.8, mat="DarkWood", edge=ev_fine, grain=X)
    km.box(-9.0, 9.0, 4.5, 7.5, 1.8, 12.2, mat="DarkWood", edge=ev_fine, grain=X)
    # Tilted leather book covers + warm aged-parchment open pages angled toward cook (-Y)!
    km.pose = km.pose @ Matrix.Translation(V((0.0, 0.0, 7.6))) @ Euler((math.radians(-32.0), 0.0, 0.0)).to_matrix().to_4x4()
    km.box(-12.5, 12.5, -9.0, 9.0, -0.8, 0.4, mat="Ledger", edge=ev_fine, grain=X)
    km.box(-11.6, -0.5, -8.2, 8.2, 0.4, 2.2, mat="Linen", edge=ev_fine, grain=X)
    km.box(0.5, 11.6, -8.2, 8.2, 0.4, 2.2, mat="Linen", edge=ev_fine, grain=X)
    km.box(-0.6, 0.6, -8.4, 8.4, 0.3, 1.5, mat="Ledger", edge=0.0, grain=Y)
    km.pose = Matrix.Identity(4)

    # 7. Lower Shelf Heavy Storage: Iron-Hooped Oak Spice Keg + Plump Tied Flour Sack!
    add_stave_keg(km, -74.0, 4.0, 23.6, lod)
    add_flour_sack(km, -38.0, 6.0, 23.6, lod)

    # 8. Upper Spice Shelf Vessels (Z = 152.0): 3 Warm Glazed Apothecary Bottles (Amber/Ash/Terracotta) + Herb Crock!
    z_us = z_shelf_hi + 4.0  # 152.0
    for bx, by, bh, br, bmat in (
        (-88.0, 34.0, 21.0, 4.2, "HoneyGlaze"),
        (-77.0, 32.0, 17.5, 3.6, "AshGlaze"),
        (-67.5, 35.0, 23.0, 4.5, "Terracotta"),
    ):
        add_wine_bottle(km, bx, by, z_us, bh, br, segs=segs_md, mat=bmat)
        # Dark cork stopper
        add_lathed_post(km, bx, by, [(z_us + bh - 0.5, br * 0.28), (z_us + bh + 2.2, br * 0.34)],
                        segs=segs_lo, mat="DarkWood", smooth_sides=True)
    # Rustic kiln-fired terracotta herb crock (X = -51.0)
    add_hollow_vessel(km, -51.0, 33.5, z_us, [
        (0.0, 5.8), (3.0, 7.6), (11.5, 8.2), (16.0, 6.8), (18.5, 7.2),
    ], wall=0.95, segs=segs_md, mat="Terracotta", uv_scale=42.0)

    # =====================================================================
    # E. 4 CLEAN SIMPLE BOX COLLIDERS (UE CM SPACE -> ZERO STUCK PLAYERS!)
    # =====================================================================
    km.add_collider((-42.0, 0.0, 45.0), (134.0, 96.0, 90.0))    # Butcher block body
    km.add_collider((66.0, 0.0, 45.5), (86.0, 95.0, 91.0))      # 3D Ashlar stone stove body
    km.add_collider((-41.0, 34.0, 133.0), (128.0, 24.0, 86.0))  # Rear overhead pot-rack gantry
    km.add_collider((91.0, 28.0, 133.0), (22.0, 22.0, 85.0))    # Stovepipe flue stub

    return km


# ---------------------------------------------------------------------------
# 4. Real Approved FBX Prop Loader & Exact Surface-Flush Placer (0.00 cm float!)
# ---------------------------------------------------------------------------
def load_real_prop_instance(fbx_path: Path, lod: int, target_ue_pos: tuple[float, float, float],
                            rot_deg_xyz: tuple[float, float, float], fit_max_cm: float | None,
                            mats_lib: dict[str, bpy.types.Material],
                            mat_remap: dict[str, str] | None = None,
                            prop_lod_bias: int = 0) -> bpy.types.Object:
    """Import an approved game prop FBX, select ONLY matching LOD, unify UVMap, seat minZ=target_z, bake Col."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    imported = [o for o in bpy.data.objects if o not in before]

    # Pick only non-UCX meshes; if FBX packs multiple LOD objects, choose exact LOD index + bias (keeps polycount crisp!)
    meshes = [o for o in imported if o.type == "MESH" and not o.name.startswith("UCX_")]
    meshes.sort(key=lambda o: -len(o.data.polygons))
    eff_lod = min(lod + prop_lod_bias, len(meshes) - 1)
    chosen = meshes[eff_lod]

    # Delete unused sibling LODs / empties cleanly
    for o in imported:
        if o != chosen:
            me = o.data if o.type == "MESH" else None
            bpy.data.objects.remove(o, do_unlink=True)
            if me and me.users == 0:
                bpy.data.meshes.remove(me, do_unlink=True)

    # Clear parent & bake existing FBX world matrix cleanly into vertices (blender-hardsurface-checklist.md L35!)
    bpy.ops.object.select_all(action="DESELECT")
    chosen.select_set(True)
    bpy.context.view_layer.objects.active = chosen
    if chosen.parent is not None:
        bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Lightweight decimate for very dense small tabletop props (> 2200 tris on LOD0 or any LOD1/LOD2)
    cur_tris = len(chosen.data.polygons)
    cap_tris = (2400 if lod == 0 else (950 if lod == 1 else 360))
    if cur_tris > cap_tris:
        dec = chosen.modifiers.new("Dec", "DECIMATE")
        dec.ratio = max(0.10, min(0.95, cap_tris / float(cur_tris)))
        bpy.ops.object.modifier_apply(modifier=dec.name)

    # Rename active UV layer to 'UVMap' so joining with KitMesh NEVER zeros out UVs (checklist L56!)
    me = chosen.data
    if me.uv_layers:
        active_uv = me.uv_layers.active or me.uv_layers[0]
        for uv in list(me.uv_layers):
            if uv != active_uv:
                me.uv_layers.remove(uv)
        active_uv.name = "UVMap"
    else:
        me.uv_layers.new(name="UVMap")

    # Apply requested rotation & optional longest-axis fit in Blender meters
    rot_m = Euler(tuple(map(math.radians, rot_deg_xyz)), "XYZ").to_matrix().to_4x4()
    me.transform(rot_m)
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    span_m = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs), 1e-4)
    if fit_max_cm is not None:
        sc = (fit_max_cm * 0.01) / span_m
        me.transform(Matrix.Scale(sc, 4))
        xs = [v.co.x for v in me.vertices]
        ys = [v.co.y for v in me.vertices]
        zs = [v.co.z for v in me.vertices]

    # Seat bottom-center (cx, cy, minZ) EXACTLY at UE target_ue_pos (converting UE cm -> Blender m w/ -Y flip!)
    cx_m = 0.5 * (min(xs) + max(xs))
    cy_m = 0.5 * (min(ys) + max(ys))
    minz_m = min(zs)
    tx, ty, tz = ue_to_bl(V(target_ue_pos))
    me.transform(Matrix.Translation(Vector((tx - cx_m, ty - cy_m, tz - minz_m))))

    # Normalize & map materials cleanly into our shared material library (capture per-face slots first!)
    old_names = [m.name.split(".")[0] if m else "Stoneware" for m in me.materials]
    face_slots = [p.material_index for p in me.polygons]
    mapped_names = []
    for nm in old_names:
        if mat_remap and nm in mat_remap:
            mapped_names.append(mat_remap[nm])
        elif nm == "YoungLeaf":
            mapped_names.append("Leaf")
        elif nm in mats_lib:
            mapped_names.append(nm)
        else:
            mapped_names.append("Stoneware")
    uniq = list(dict.fromkeys(mapped_names))
    me.materials.clear()
    for un in uniq:
        me.materials.append(mats_lib[un])
    for poly, old_i in zip(me.polygons, face_slots):
        poly.material_index = uniq.index(mapped_names[min(old_i, len(mapped_names) - 1)])

    # Triangulate & bake neutral vertex color attribute 'Col' so join keeps uniform attributes
    tri = chosen.modifiers.new("Tri", "TRIANGULATE")
    tri.quad_method = "BEAUTY"
    bpy.ops.object.modifier_apply(modifier=tri.name)
    bake_vertex_weathering(me, ground_band_cm=24.0)
    return chosen


def assemble_lod(lod: int, mats: dict[str, bpy.types.Material], clean_stage: bool = False) -> tuple[bpy.types.Object, list[dict]]:
    km = build_workbench_core(lod, clean_stage=clean_stage)
    colliders = list(km.colliders)
    core_obj = km.build_object(mats, lod=lod)

    # Assemble REAL approved Tavern & Food props directly onto support surfaces (0.00 cm float!)
    prop_objs = [core_obj]

    if not clean_stage:
        # 1. REAL Seared Large Steak sizzling inside cast-iron skillet (X=58, Y=-18.5)
        prop_objs.append(load_real_prop_instance(
            PROP_FBX["steak"][lod], lod,
            target_ue_pos=(58.0, -18.5, 92.65),
            rot_deg_xyz=(0.0, 0.0, 36.0),
            fit_max_cm=19.8,
            mats_lib=mats,
        ))

        # 2. REAL Crusty Tavern Bread Loaf on grooved oak carving board (X=-73, Y=-7, board top Z=94.25)
        prop_objs.append(load_real_prop_instance(
            PROP_FBX["bread"][lod], lod,
            target_ue_pos=(-72.5, -6.5, 94.25),
            rot_deg_xyz=(0.0, 90.0, -16.0),
            fit_max_cm=19.5,
            mats_lib=mats,
        ))

        # 3. Two REAL Freshly Pulled Carrots resting on carving board beside cleaver (board top Z=94.25)
        prop_objs.append(load_real_prop_instance(
            PROP_FBX["carrot"][lod], lod,
            target_ue_pos=(-58.0, 5.5, 94.25),
            rot_deg_xyz=(90.0, 0.0, 108.0),
            fit_max_cm=23.0,
            mats_lib=mats,
        ))
        if lod < 2:
            prop_objs.append(load_real_prop_instance(
                PROP_FBX["carrot"][lod], lod,
                target_ue_pos=(-55.5, 1.5, 94.25),
                rot_deg_xyz=(90.0, 0.0, 82.0),
                fit_max_cm=21.0,
                mats_lib=mats,
            ))

        # 4. REAL Carved Tavern Wooden Cooking Spoon resting on carving board front edge (Z=94.25)
        prop_objs.append(load_real_prop_instance(
            PROP_FBX["spoon"][lod], lod,
            target_ue_pos=(-68.0, -16.5, 94.25),
            rot_deg_xyz=(0.0, 0.0, 12.0),
            fit_max_cm=21.0,
            mats_lib=mats,
        ))

        # 5. REAL Tavern Stoneware Prep Bowl on butcher block (X=-12, Y=-18, Z=90.0)
        prop_objs.append(load_real_prop_instance(
            PROP_FBX["bowl"][lod], lod,
            target_ue_pos=(-11.5, -18.0, 90.0),
            rot_deg_xyz=(0.0, 0.0, 35.0),
            fit_max_cm=17.5,
            mats_lib=mats,
        ))

    # 6. Lower Shelf (Z=23.6): REAL Tavern Stoneware Pitcher + 2 Stacked Tavern Eating Bowls!
    prop_objs.append(load_real_prop_instance(
        PROP_FBX["pitcher"][lod], lod,
        target_ue_pos=(-6.0, 4.0, 23.6),
        rot_deg_xyz=(0.0, 0.0, -40.0),
        fit_max_cm=24.0,
        mats_lib=mats,
    ))
    prop_objs.append(load_real_prop_instance(
        PROP_FBX["bowl"][lod], lod,
        target_ue_pos=(-6.0, -21.0, 23.6),
        rot_deg_xyz=(0.0, 0.0, 15.0),
        fit_max_cm=18.5,
        mats_lib=mats,
    ))
    if lod < 2:
        prop_objs.append(load_real_prop_instance(
            PROP_FBX["bowl"][lod], lod,
            target_ue_pos=(-6.0, -21.0, 27.2),
            rot_deg_xyz=(0.0, 0.0, 68.0),
            fit_max_cm=18.0,
            mats_lib=mats,
        ))

    # 7. Upper Spice Shelf (Z=152.0): 3 Stacked REAL Tavern Stoneware Dishes + REAL Tavern Stoneware Pitcher!
    for si, (syaw, dz) in enumerate(((12.0, 0.0), (-26.0, 2.0), (44.0, 4.0))):
        if lod == 2 and si > 0:
            continue
        prop_objs.append(load_real_prop_instance(
            PROP_FBX["dish"][lod], lod,
            target_ue_pos=(1.0, 33.0, 152.0 + dz),
            rot_deg_xyz=(0.0, 0.0, syaw),
            fit_max_cm=21.5,
            mats_lib=mats,
        ))
    prop_objs.append(load_real_prop_instance(
        PROP_FBX["pitcher"][lod], lod,
        target_ue_pos=(-28.0, 33.5, 152.0),
        rot_deg_xyz=(0.0, 0.0, -68.0),
        fit_max_cm=21.5,
        mats_lib=mats,
    ))

    # Join all parts cleanly into one single StaticMesh object for this LOD
    bpy.ops.object.select_all(action="DESELECT")
    for o in prop_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = core_obj
    bpy.ops.object.join()
    core_obj.name = f"SM_CookingWorkbench_V2_LOD{lod}"
    core_obj.data.name = core_obj.name

    # Dissolve zero-area degenerate slivers cleanly (blender-hardsurface-checklist.md L21!)
    bm = bmesh.new()
    bm.from_mesh(core_obj.data)
    bmesh.ops.dissolve_degenerate(bm, dist=5e-5, edges=bm.edges[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(core_obj.data)
    bm.free()
    core_obj.data.update()

    return core_obj, colliders


def create_ucx_boxes(colliders: list[dict]) -> list[bpy.types.Object]:
    ucx_objs = []
    for idx, c in enumerate(colliders):
        cx, cy, cz = c["center"]
        sx, sy, sz = c["size"]
        hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
        pts_ue = [
            (cx - hx, cy - hy, cz - hz), (cx + hx, cy - hy, cz - hz),
            (cx + hx, cy + hy, cz - hz), (cx - hx, cy + hy, cz - hz),
            (cx - hx, cy - hy, cz + hz), (cx + hx, cy - hy, cz + hz),
            (cx + hx, cy + hy, cz + hz), (cx - hx, cy + hy, cz + hz),
        ]
        verts = [ue_to_bl(V(p)) for p in pts_ue]
        faces = [
            (3, 2, 1, 0), (4, 5, 6, 7),
            (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
        ]
        me = bpy.data.meshes.new(f"UCX_SM_CookingWorkbench_V2_{idx:02d}")
        me.from_pydata(verts, [], faces)
        me.update()
        ob = bpy.data.objects.new(f"UCX_SM_CookingWorkbench_V2_{idx:02d}", me)
        bpy.context.collection.objects.link(ob)
        ucx_objs.append(ob)
    return ucx_objs


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    mats = ensure_materials()

    lod_records = []
    colliders = []
    bounds_min = [0.0, 0.0, 0.0]
    bounds_max = [0.0, 0.0, 0.0]
    size_cm = [0.0, 0.0, 0.0]
    slot_polys: dict[str, int] = {}

    clean_stage = ("--clean-stage" in sys.argv)
    base_name = "SM_CookingWorkbench_V2_CleanStage" if clean_stage else "SM_CookingWorkbench_V2"

    for lod in (0, 1, 2):
        # Clean scene per LOD to avoid leftover objects
        for ob in list(bpy.data.objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        for me in list(bpy.data.meshes):
            if me.users == 0:
                bpy.data.meshes.remove(me, do_unlink=True)

        obj, cols = assemble_lod(lod, mats, clean_stage=clean_stage)
        if lod == 0:
            colliders = cols
            xs = [v.co.x * 100.0 for v in obj.data.vertices]
            ys = [-v.co.y * 100.0 for v in obj.data.vertices]
            zs = [v.co.z * 100.0 for v in obj.data.vertices]
            bounds_min = [round(min(xs), 2), round(min(ys), 2), round(min(zs), 2)]
            bounds_max = [round(max(xs), 2), round(max(ys), 2), round(max(zs), 2)]
            size_cm = [round(bounds_max[i] - bounds_min[i], 2) for i in range(3)]
            slot_names = [m.name for m in obj.data.materials]
            counts = [0] * len(slot_names)
            for poly in obj.data.polygons:
                counts[poly.material_index] += 1
            slot_polys = {sn: cnt for sn, cnt in zip(slot_names, counts) if cnt > 0}
            # Assert UV layer exists and minZ sits flush on floor
            assert "UVMap" in obj.data.uv_layers, "Missing UVMap on LOD0!"
            assert abs(bounds_min[2]) <= 0.15, f"LOD0 minZ not flush on floor: {bounds_min[2]}"
            assert 205.0 <= size_cm[0] <= 228.0 and 92.0 <= size_cm[1] <= 104.0 and 170.0 <= size_cm[2] <= 180.0, (
                f"LOD0 bounds out of Voxel (11,5,9) contract: {size_cm}"
            )
            if not clean_stage:
                # Save editable Blender master for LOD0 + UCX preview, then export CLEAN LOD0 mesh
                ucx_objs = create_ucx_boxes(colliders)
                bpy.ops.wm.save_as_mainfile(filepath=str(BLENDS_DIR / "CookingWorkbench_V2.blend"), compress=True)
                for uo in ucx_objs:
                    me_u = uo.data
                    bpy.data.objects.remove(uo, do_unlink=True)
                    bpy.data.meshes.remove(me_u, do_unlink=True)
            bpy.ops.object.select_all(action="DESELECT")
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj
            out_fbx = EXPORT_DIR / f"{base_name}_LOD0.fbx"
        else:
            bpy.ops.object.select_all(action="DESELECT")
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj
            out_fbx = EXPORT_DIR / f"{base_name}_LOD{lod}.fbx"

        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx),
            use_selection=True,
            object_types={"MESH"},
            axis_forward="-Y",
            axis_up="Z",
            mesh_smooth_type="FACE",
            use_tspace=True,
            bake_anim=False,
            add_leaf_bones=False,
            colors_type="LINEAR",
        )
        tris = len(obj.data.polygons)
        lod_records.append({
            "level": lod,
            "file": str(out_fbx),
            "triangles": tris,
            "sha256": hashlib.sha256(out_fbx.read_bytes()).hexdigest()[:16],
        })
        print(f"[CW-V2] Exported {base_name} LOD{lod}: tris={tris} -> {out_fbx.name}", flush=True)

    manifest = {
        "name": base_name,
        "size_cm": size_cm,
        "bounds_min_cm": bounds_min,
        "bounds_max_cm": bounds_max,
        "slot_polys": slot_polys,
        "colliders": colliders,
        "lods": lod_records,
        "new_textures_vram_mb": 0.0,
    }
    manifest_path = EXPORT_DIR / ("workbench_v2_cleanstage_manifest.json" if clean_stage else "workbench_v2_manifest.json")
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"CW_V2_AUTHOR_DONE ({base_name}):", json.dumps({
        "size_cm": size_cm,
        "min_cm": bounds_min,
        "max_cm": bounds_max,
        "slots": len(slot_polys),
        "lods": [(r["level"], r["triangles"]) for r in lod_records],
    }), flush=True)


if __name__ == "__main__":
    main()
