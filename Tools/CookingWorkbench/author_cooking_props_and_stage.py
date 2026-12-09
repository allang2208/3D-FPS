"""Blender 5.1 Authoring Script — Chef Shop 4 Seasonings, Stir-Fry Hero Dish & 3D Tabletop Cookware.

Authors, bakes, exports (3 explicit LODs each), and renders 512x512 RGBA transparent Cycles icons for:
  1. 4 Shop Seasonings (Chef Barnaby's Spice Rack):
     - SM_Seasoning_Salt       (细海盐: glazed salt cellar + wooden lid/scoop + crystal sea salt)
     - SM_Seasoning_Sugar      (细蔗糖: honey-glazed wide jar + hemp tie + ivory cane sugar crystals)
     - SM_Seasoning_Oil        (菜籽清油: amber-gold glass pouring oil cruet + brass collar + cork)
     - SM_Seasoning_Vinegar    (陈酿香醋: dark stoneware vinegar jug + crimson wax seal + ear handle)
  2. First Stir-Fry Hero Dish:
     - SM_Dish_TomatoStirFryPork (西红柿小炒肉: stoneware plate + seared pork slices + tomato wedges + glossy jus + scallions)
     - Plus dedicated studio icon for dish_hunter_pot_stew (using real SM_TavernStewBowl FBX)
  3. Live Interactive 3D Tabletop Cookware (for CookingWorkbenchVisualComponent):
     - SM_CookingWok           (Chinese deep forged-iron stir-fry wok + riveted oak handle + helper loop)
     - SM_CookingSpatula       (Forged iron wok turner spatula + brass ferrule + oak handle)
     - SM_CookingStewPot       (Hammered burnished copper stewpot w/ twin bronze handles)
     - SM_CookingStewLid       (Domed hammered copper lid w/ bronze arch handle)
     - SM_CookingBrothSurface  (Rippled simmering broth surface disc)
     - SM_CookingPlate         (Clean empty stoneware serving plate for plating)
     - SM_CookingPiece_Meat    (Organic tossed pork slice for live wok physics)
     - SM_CookingPiece_Tomato  (Plump tossed tomato wedge for live wok physics)
     - SM_CookingPiece_Veggie  (Diced root vegetable cube for stew/simmer mode)
     - SM_CookingHeatLever     (Forged-iron & bronze stove damper heat control dial/lever)

All meshes obey blender-hardsurface-checklist.md:
  - Watertight closed manifolds, smooth shading + crisp bevels, 0.00 cm minZ floor alignment
  - Active UV layer named 'UVMap', 3 explicit LODs, vertex-color weathering ('Col')
  - 100% mapped to existing approved Tavern/Village materials OR zero-texture lightweight SM6 PBR shaders!
"""
from __future__ import annotations

import json
import math
import random
import shutil
import sys
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector

REPO_ROOT = Path(r"D:/FPS3D/FPSGAME")
TOOLS_TAVERN = REPO_ROOT / "Tools" / "WorldGeneration" / "VillageTavern"
sys.path.insert(0, str(TOOLS_TAVERN / "Upgrade20261130"))
sys.path.insert(0, str(TOOLS_TAVERN / "PolishV2_20261201"))

from kit_core import KitMesh, V, X, Y, Z, ue_to_bl
from build_v2_joinery_and_beds import add_lathed_post, add_iron_rivet
from build_v2_1f_kit import add_cylinder_segment

SRC_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish")
EXPORT_DIR = SRC_ROOT / "Export"
ICON_SRC_DIR = SRC_ROOT / "Icons"
ICON_GAME_DIR = REPO_ROOT / "Content" / "ColdSteelData" / "Icons" / "CookingWorkbench20261207"
REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/CookingWorkbench20261207")

for d in (EXPORT_DIR, ICON_SRC_DIR, ICON_GAME_DIR, REVIEW_DIR):
    d.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# 1. Cycles Photoreal Shaders (used for 512x512 Transparent Inventory Icons!)
#    Material names match UE 5.8 exact slot mapping in import_cooking_props_ue.py!
# ---------------------------------------------------------------------------
STUDIO_MAT_SPECS = {
    # Exact shared approved Tavern / Village materials
    "AgedOak":      ((0.28, 0.17, 0.09), 0.62, 0.0, 0.0),
    "DarkWood":     ((0.14, 0.08, 0.045), 0.58, 0.0, 0.0),
    "Iron":         ((0.085, 0.09, 0.095), 0.36, 0.90, 0.0),
    "WokIron":      ((0.065, 0.068, 0.074), 0.30, 0.92, 0.0),
    "Brass":        ((0.68, 0.48, 0.18), 0.28, 0.92, 0.0),
    "Copper":       ((0.76, 0.34, 0.16), 0.24, 0.94, 0.0),
    "AshGlaze":     ((0.76, 0.75, 0.70), 0.26, 0.0, 0.0),
    "HoneyGlaze":   ((0.64, 0.38, 0.12), 0.22, 0.0, 0.0),
    "Terracotta":   ((0.56, 0.25, 0.13), 0.68, 0.0, 0.0),
    "VinegarClay":  ((0.17, 0.095, 0.065), 0.34, 0.0, 0.0),
    "Linen":        ((0.78, 0.72, 0.60), 0.84, 0.0, 0.0),
    "Cork":         ((0.52, 0.36, 0.22), 0.86, 0.0, 0.0),
    # Dedicated lightweight seasoning/food PBR slots
    "SaltBand":     ((0.18, 0.30, 0.46), 0.24, 0.0, 0.0),
    "SaltCrystal":  ((0.92, 0.93, 0.94), 0.42, 0.0, 0.0),
    "SugarCrystal": ((0.94, 0.89, 0.76), 0.36, 0.0, 0.0),
    "OilGlass":     ((0.86, 0.58, 0.08), 0.10, 0.0, 0.68),
    "OilLiquid":    ((0.92, 0.66, 0.06), 0.08, 0.0, 0.0),
    "WaxRed":       ((0.58, 0.08, 0.06), 0.26, 0.0, 0.0),
    "SearedPork":   ((0.46, 0.20, 0.095), 0.26, 0.0, 0.0),
    "CookedTomato": ((0.84, 0.14, 0.045), 0.18, 0.0, 0.0),
    "TomatoSauce":  ((0.76, 0.17, 0.040), 0.12, 0.0, 0.0),
    "Scallion":     ((0.14, 0.56, 0.11), 0.32, 0.0, 0.0),
    "BrothSurface": ((0.46, 0.22, 0.08), 0.16, 0.0, 0.0),
    "VeggiePiece":  ((0.74, 0.54, 0.22), 0.48, 0.0, 0.0),
}


def build_studio_materials() -> dict[str, bpy.types.Material]:
    mats: dict[str, bpy.types.Material] = {}
    for name, (rgb, rough, metal, trans) in STUDIO_MAT_SPECS.items():
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bs.outputs["BSDF"], out.inputs["Surface"])

        # Subtle procedural micro-variation + bump so Cycles icons look genuinely tactile & photoreal!
        tc = nt.nodes.new("ShaderNodeTexCoord")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 38.0 if "Crystal" in name else (16.0 if name in ("AgedOak", "DarkWood") else 24.0)
        noise.inputs["Detail"].default_value = 6.0
        noise.inputs["Roughness"].default_value = 0.62
        nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])

        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.22
        ramp.color_ramp.elements[0].color = (rgb[0] * 0.72, rgb[1] * 0.72, rgb[2] * 0.72, 1.0)
        ramp.color_ramp.elements[1].position = 0.78
        ramp.color_ramp.elements[1].color = (min(1.0, rgb[0] * 1.18), min(1.0, rgb[1] * 1.18), min(1.0, rgb[2] * 1.18), 1.0)
        nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], bs.inputs["Base Color"])

        rmap = nt.nodes.new("ShaderNodeMapRange")
        rmap.inputs["From Min"].default_value = 0.2
        rmap.inputs["From Max"].default_value = 0.8
        rmap.inputs["To Min"].default_value = max(0.05, rough - 0.08)
        rmap.inputs["To Max"].default_value = min(0.96, rough + 0.08)
        nt.links.new(noise.outputs["Fac"], rmap.inputs["Value"])
        nt.links.new(rmap.outputs["Result"], bs.inputs["Roughness"])

        bs.inputs["Metallic"].default_value = metal
        if "Transmission Weight" in bs.inputs and trans > 0.0:
            bs.inputs["Transmission Weight"].default_value = trans
            bs.inputs["IOR"].default_value = 1.50
        if name in ("TomatoSauce", "CookedTomato", "SearedPork", "OilGlass", "AshGlaze", "HoneyGlaze", "SaltBand"):
            if "Coat Weight" in bs.inputs:
                bs.inputs["Coat Weight"].default_value = 0.48 if name in ("TomatoSauce", "CookedTomato", "SearedPork") else 0.30
                bs.inputs["Coat Roughness"].default_value = 0.14

        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.22 if "Crystal" in name else (0.14 if metal < 0.5 else 0.08)
        bump.inputs["Distance"].default_value = 0.0025
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bs.inputs["Normal"])

        m.diffuse_color = (*rgb, 1.0)
        mats[name] = m
    return mats


# ---------------------------------------------------------------------------
# 2. Shared Geometry Helpers (UE cm space -> KitMesh)
# ---------------------------------------------------------------------------
def add_hollow_vessel(km: KitMesh, cx: float, cy: float, z0: float,
                      outer_prof: list[tuple[float, float]], wall: float,
                      segs: int, mat: str, uv_scale: float = 36.0):
    rings_spec = [(z0, max(0.25, outer_prof[0][1] * 0.18))]
    for dz, r in outer_prof:
        rings_spec.append((z0 + dz, r))
    rim_z, rim_r = outer_prof[-1]
    rings_spec.append((z0 + rim_z, max(0.35, rim_r - wall)))
    for dz, r in reversed(outer_prof[1:-1]):
        rings_spec.append((z0 + max(wall + 0.25, dz), max(0.3, r - wall)))
    rings_spec.append((z0 + wall + 0.25, max(0.25, outer_prof[0][1] * 0.18)))

    rings = [
        [V((cx + r * math.cos(i * math.tau / segs), cy + r * math.sin(i * math.tau / segs), z)) for i in range(segs)]
        for z, r in rings_spec
    ]
    km.rings(rings, grain=Z, mat=mat, edge=0.0, smooth_sides=True, cap_bottom=True, cap_top=True, uv_scale_override=uv_scale)


def add_bent_loop(km: KitMesh, pts: list[tuple[float, float, float]], r: float, segs: int, mat: str, subdivs: int = 4):
    """Smooth Catmull-Rom swept round tube handle/spout with zero segmented elbow seams!"""
    vpts = [Vector(p) for p in pts]
    if len(vpts) < 2:
        return
    # Pad endpoints for Catmull-Rom interpolation
    padded = [vpts[0] + (vpts[0] - vpts[1])] + vpts + [vpts[-1] + (vpts[-1] - vpts[-2])]
    smooth_pts = []
    for i in range(1, len(padded) - 2):
        p0, p1, p2, p3 = padded[i - 1], padded[i], padded[i + 1], padded[i + 2]
        steps = subdivs if i < len(padded) - 3 else subdivs + 1
        for k in range(steps):
            t = k / float(subdivs)
            t2, t3 = t * t, t * t * t
            q = 0.5 * ((2.0 * p1) + (-p0 + p2) * t + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2 + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3)
            smooth_pts.append(q)
    # Build parallel-transport Frenet frames -> watertight smooth curved tube
    rings = []
    n_pts = len(smooth_pts)
    prev_n = None
    for i, p in enumerate(smooth_pts):
        if i == 0:
            tan = (smooth_pts[1] - p).normalized()
        elif i == n_pts - 1:
            tan = (p - smooth_pts[-2]).normalized()
        else:
            tan = (smooth_pts[i + 1] - smooth_pts[i - 1]).normalized()
        if prev_n is None:
            ref = Vector((0, 1, 0)) if abs(tan.y) < 0.85 else Vector((1, 0, 0))
            nrm = (ref - tan * ref.dot(tan)).normalized()
        else:
            nrm = (prev_n - tan * prev_n.dot(tan))
            nrm = nrm.normalized() if nrm.length > 1e-5 else Vector((0, 1, 0))
        prev_n = nrm
        binrm = tan.cross(nrm).normalized()
        rings.append([
            V((p.x + r * (math.cos(a) * nrm.x + math.sin(a) * binrm.x),
               p.y + r * (math.cos(a) * nrm.y + math.sin(a) * binrm.y),
               p.z + r * (math.cos(a) * nrm.z + math.sin(a) * binrm.z)))
            for a in (s * math.tau / segs for s in range(segs))
        ])
    km.rings(rings, grain=Z, mat=mat, edge=0.0, smooth_sides=True, cap_bottom=True, cap_top=True, uv_scale_override=28.0)


def add_open_rim_band(km: KitMesh, cx: float, cy: float, z0: float, z1: float, r_in: float, r_out: float, segs: int, mat: str):
    """Hollow open-center decorative ceramic rim band (NEVER caps across the center of a plate/bowl!)."""
    rings = []
    for z, r in ((z0, r_out), (z1, r_out), (z1, r_in), (z0, r_in), (z0, r_out)):
        rings.append([V((cx + r * math.cos(i * math.tau / segs), cy + r * math.sin(i * math.tau / segs), z)) for i in range(segs)])
    km.rings(rings, grain=Z, mat=mat, edge=0.0, smooth_sides=True, cap_bottom=False, cap_top=False, uv_scale_override=34.0)


def add_organic_blob(km: KitMesh, rng: random.Random, center: tuple[float, float, float],
                     radii: tuple[float, float, float], rot_deg: tuple[float, float, float],
                     mat: str, segs_u: int = 12, segs_v: int = 8, crinkle: float = 0.14):
    """Watertight organic chunk/slice (meat slice, tomato wedge, crystal mound, veggie chunk)."""
    old_pose = km.pose
    km.pose = old_pose @ Matrix.Translation(V(center)) @ Euler(tuple(map(math.radians, rot_deg))).to_matrix().to_4x4()
    rx, ry, rz = radii
    ph1, ph2, ph3 = rng.uniform(0, math.tau), rng.uniform(0, math.tau), rng.uniform(0, math.tau)
    rings = []
    for iv in range(segs_v):
        # Latitude from -pi/2 + eps to +pi/2 - eps
        lat = -0.46 * math.pi + (iv / (segs_v - 1)) * (0.92 * math.pi)
        cl = math.cos(lat)
        sl = math.sin(lat)
        ring = []
        for iu in range(segs_u):
            lon = iu * math.tau / segs_u
            wob = 1.0 + crinkle * (0.6 * math.sin(2.0 * lon + ph1) * cl + 0.4 * math.cos(3.0 * lon + 2.0 * lat + ph2))
            ring.append(V((rx * cl * math.cos(lon) * wob, ry * cl * math.sin(lon) * wob, rz * sl * (1.0 + 0.5 * crinkle * math.sin(lon + ph3)))))
        rings.append(ring)
    km.rings(rings, grain=X, mat=mat, edge=0.0, smooth_sides=True, cap_bottom=True, cap_top=True, uv_scale_override=26.0)
    km.pose = old_pose


def add_tomato_wedge(km: KitMesh, rng: random.Random, center: tuple[float, float, float],
                     scale_cm: float, rot_deg: tuple[float, float, float], mat: str, lod: int):
    """Curved crescent-wedge tomato piece (distinct from flat meat slices!)."""
    old_pose = km.pose
    km.pose = old_pose @ Matrix.Translation(V(center)) @ Euler(tuple(map(math.radians, rot_deg))).to_matrix().to_4x4()
    segs_arc = 9 if lod == 0 else (6 if lod == 1 else 4)
    segs_x = 8 if lod == 0 else (6 if lod == 1 else 4)
    # Cross-section is a plump 85-degree pie wedge swept along a crescent arc!
    rings = []
    for i in range(segs_arc):
        t = i / (segs_arc - 1)
        ang = (t - 0.5) * 1.45
        bulge = max(0.22, math.sin(t * math.pi) ** 0.55)
        r_mid = 1.65 * scale_cm
        cx = r_mid * math.sin(ang)
        cy = r_mid * (math.cos(ang) - 0.82)
        ring = []
        for j in range(segs_x):
            a = j * math.tau / segs_x
            # Slightly triangular/plum-wedge cross section
            rad_y = 0.85 * scale_cm * bulge * (1.0 + 0.18 * math.cos(3.0 * a))
            rad_z = 0.72 * scale_cm * bulge * (1.0 + 0.12 * math.sin(2.0 * a))
            lx = math.cos(ang) * 0.0 - math.sin(ang) * (rad_y * math.cos(a))
            ly = math.cos(ang) * (rad_y * math.cos(a))
            lz = rad_z * math.sin(a)
            ring.append(V((cx + lx, cy + ly, lz)))
        rings.append(ring)
    km.rings(rings, grain=X, mat=mat, edge=0.0, smooth_sides=True, cap_bottom=True, cap_top=True, uv_scale_override=22.0)
    km.pose = old_pose


# ---------------------------------------------------------------------------
# 3. Asset Builders (Each returns KitMesh for given LOD)
# ---------------------------------------------------------------------------
def build_seasoning_salt(lod: int) -> KitMesh:
    """细海盐: Glazed stoneware salt cellar + indigo glaze band + ajar oak lid + tiny wooden scoop + white sea-salt crystals."""
    km = KitMesh("SM_Seasoning_Salt", seed=101, uv_scale_cm=38.0, bevel_enabled=(lod == 0))
    rng = random.Random(101)
    segs = 28 if lod == 0 else (16 if lod == 1 else 10)
    # Glazed ceramic body (Z = 0..12.2, radius max 5.6)
    add_hollow_vessel(km, 0, 0, 0.0, [
        (0.0, 4.1), (1.0, 4.7), (4.2, 5.6), (8.2, 5.5), (10.5, 4.9), (11.8, 5.25), (12.4, 5.05),
    ], wall=0.72, segs=segs, mat="AshGlaze", uv_scale=32.0)
    # Hand-painted indigo ceramic glaze stripe around belly (Z = 5.4..7.8)
    add_lathed_post(km, 0, 0, [(5.2, 5.66), (6.5, 5.72), (7.8, 5.64)], segs=segs, mat="SaltBand", smooth_sides=True, uv_scale=28.0)
    # Heaped crystalline white sea salt inside cellar mouth (Z = 9.8..13.2)
    add_lathed_post(km, 0, 0, [(9.5, 4.25), (11.2, 4.15), (12.4, 3.1), (13.3, 1.3), (13.6, 0.2)],
                    segs=segs, mat="SaltCrystal", smooth_sides=True, uv_scale=18.0)
    if lod < 2:
        for _ in range(10 if lod == 0 else 5):
            ang = rng.uniform(0, math.tau)
            rr = rng.uniform(0.4, 3.2)
            add_organic_blob(km, rng, (rr * math.cos(ang), rr * math.sin(ang), 12.1 + (3.4 - rr) * 0.32),
                             (0.65, 0.55, 0.45), (rng.uniform(0, 90), rng.uniform(0, 90), rng.uniform(0, 90)),
                             mat="SaltCrystal", segs_u=6, segs_v=5, crinkle=0.22)
    # Turned wooden lid leaning neatly tilted far back (+Y) to reveal glistening white sea salt & wooden scoop!
    km.pose = Matrix.Translation(V((0.0, 5.1, 12.6))) @ Euler((math.radians(-62.0), 0.0, 0.0)).to_matrix().to_4x4()
    add_lathed_post(km, 0, 0, [(0.0, 4.0), (0.6, 4.95), (1.4, 4.85), (1.9, 3.0), (2.2, 1.0), (3.3, 1.38), (3.8, 0.45)],
                    segs=segs, mat="AgedOak", smooth_sides=True, uv_scale=30.0)
    km.pose = Matrix.Identity(4)
    # Tiny carved oak salt scoop poking cleanly out front-left
    km.pose = Matrix.Translation(V((-1.4, -1.2, 12.4))) @ Euler((math.radians(40.0), math.radians(-24.0), math.radians(-30.0))).to_matrix().to_4x4()
    add_cylinder_segment(km, (0, 0, 0.0), (0, 0, 6.8), 0.38, segs=10, mat="AgedOak")
    add_hollow_vessel(km, 0, 0, -2.2, [(0.0, 0.85), (1.0, 1.45), (2.3, 1.55)], wall=0.24, segs=12, mat="AgedOak")
    km.pose = Matrix.Identity(4)
    km.add_collider((0.0, 0.0, 7.8), (11.5, 11.5, 15.6))
    return km


def build_seasoning_sugar(lod: int) -> KitMesh:
    """细蔗糖: Warm honey-glaze wide apothecary sugar pot + twin lugs + brass rim + linen collar + fine ivory cane sugar."""
    km = KitMesh("SM_Seasoning_Sugar", seed=102, uv_scale_cm=38.0, bevel_enabled=(lod == 0))
    rng = random.Random(102)
    segs = 28 if lod == 0 else (16 if lod == 1 else 10)
    # Warm honey-glazed stoneware sugar jar (Z = 0..12.8)
    add_hollow_vessel(km, 0, 0, 0.0, [
        (0.0, 4.4), (1.2, 5.1), (5.0, 6.0), (8.8, 5.8), (11.0, 4.8), (12.2, 5.1), (12.8, 4.9),
    ], wall=0.72, segs=segs, mat="HoneyGlaze", uv_scale=34.0)
    # Turned antique-bronze neck band + twin tiny side ear lugs
    add_lathed_post(km, 0, 0, [(10.6, 5.05), (11.5, 5.15), (12.0, 5.05)], segs=segs, mat="Brass", smooth_sides=True, uv_scale=28.0)
    for sx in (-1.0, 1.0):
        add_bent_loop(km, [
            (sx * 5.6, 0.0, 8.8), (sx * 6.9, 0.0, 8.2), (sx * 6.9, 0.0, 6.4), (sx * 5.7, 0.0, 5.8),
        ], r=0.52, segs=8 if lod == 0 else 6, mat="HoneyGlaze")
    # Linen belly band label & cord tie
    add_lathed_post(km, 0, 0, [(3.6, 5.95), (5.4, 6.08), (7.2, 6.02)], segs=segs, mat="Linen", smooth_sides=True, uv_scale=30.0)
    # Heaped fine golden-ivory cane sugar inside mouth
    add_lathed_post(km, 0, 0, [(10.2, 4.15), (12.2, 3.85), (13.6, 2.2), (14.4, 0.35)],
                    segs=segs, mat="SugarCrystal", smooth_sides=True, uv_scale=18.0)
    if lod < 2:
        for _ in range(8 if lod == 0 else 4):
            ang = rng.uniform(0, math.tau)
            rr = rng.uniform(0.3, 2.8)
            add_organic_blob(km, rng, (rr * math.cos(ang), rr * math.sin(ang), 12.6 + (3.0 - rr) * 0.42),
                             (0.55, 0.52, 0.40), (rng.uniform(0, 90), rng.uniform(0, 90), 0),
                             mat="SugarCrystal", segs_u=6, segs_v=5, crinkle=0.18)
    # Turned wooden dome cap perched beside rim (+X/+Y)
    km.pose = Matrix.Translation(V((2.2, 2.2, 13.0))) @ Euler((math.radians(-30.0), math.radians(30.0), 0.0)).to_matrix().to_4x4()
    add_lathed_post(km, 0, 0, [(0.0, 3.9), (0.6, 4.85), (1.6, 4.5), (2.4, 2.2), (3.4, 1.35), (3.9, 0.4)],
                    segs=segs, mat="DarkWood", smooth_sides=True, uv_scale=30.0)
    km.pose = Matrix.Identity(4)
    km.add_collider((0.0, 0.0, 7.6), (13.0, 12.0, 15.2))
    return km


def build_seasoning_oil(lod: int) -> KitMesh:
    """菜籽清油: Tall slender amber-gold pouring oil cruet + curved pouring spout + looped handle + brass collar + cork."""
    km = KitMesh("SM_Seasoning_Oil", seed=103, uv_scale_cm=42.0, bevel_enabled=(lod == 0))
    segs = 28 if lod == 0 else (16 if lod == 1 else 10)
    # Inner golden oil core visible through glowing amber glass
    add_lathed_post(km, 0, 0, [
        (1.0, 3.6), (4.0, 4.7), (9.5, 4.6), (12.8, 3.2), (14.2, 1.75),
    ], segs=segs, mat="OilLiquid", smooth_sides=True, uv_scale=30.0)
    # Outer smooth blown amber glass bottle body with graceful narrow pouring neck (Z = 0..20.5)
    add_hollow_vessel(km, 0, 0, 0.0, [
        (0.0, 4.1), (0.6, 4.65), (2.2, 5.18), (4.6, 5.42), (7.2, 5.38), (9.6, 5.05),
        (11.6, 4.35), (13.2, 3.35), (14.4, 2.38), (15.6, 2.02), (18.4, 1.95), (19.6, 2.45), (20.4, 2.25),
    ], wall=0.38, segs=segs, mat="OilGlass", uv_scale=38.0)
    # Antiqued bronze collar + curved metal pouring spout (-X)
    add_lathed_post(km, 0, 0, [(18.4, 2.35), (19.5, 2.55), (20.2, 2.38)], segs=segs, mat="Brass", smooth_sides=True)
    add_bent_loop(km, [(-1.8, 0.0, 19.6), (-3.6, 0.0, 20.6), (-5.2, 0.0, 21.8)], r=0.58, segs=8, mat="Brass")
    # Graceful looped side glass/brass pouring handle (+X)
    add_bent_loop(km, [
        (2.1, 0.0, 17.5), (4.8, 0.0, 16.5), (6.4, 0.0, 13.0), (6.2, 0.0, 9.2), (5.0, 0.0, 7.6),
    ], r=0.58, segs=8 if lod == 0 else 6, mat="Brass")
    # Natural cork stopper + woven linen neck collar
    add_lathed_post(km, 0, 0, [(19.8, 1.55), (21.6, 1.78), (22.4, 1.65)], segs=segs, mat="Cork", smooth_sides=True)
    add_lathed_post(km, 0, 0, [(15.2, 2.28), (16.4, 2.42), (17.2, 2.22)], segs=segs, mat="Linen", smooth_sides=True)
    km.add_collider((0.0, 0.0, 11.2), (12.5, 11.0, 22.4))
    return km


def build_seasoning_vinegar(lod: int) -> KitMesh:
    """陈酿香醋: Dark chestnut stoneware vinegar jug + stout ear handle + crimson sealing wax neck + parchment label + cork."""
    km = KitMesh("SM_Seasoning_Vinegar", seed=104, uv_scale_cm=40.0, bevel_enabled=(lod == 0))
    segs = 28 if lod == 0 else (16 if lod == 1 else 10)
    # Deep smooth kiln-fired stoneware vinegar jug (Z = 0..18.5)
    add_hollow_vessel(km, 0, 0, 0.0, [
        (0.0, 4.5), (0.8, 5.1), (2.8, 5.75), (5.6, 6.12), (8.4, 6.02), (10.8, 5.50),
        (12.6, 4.55), (14.0, 3.30), (15.2, 2.38), (17.6, 2.20), (18.4, 2.65),
    ], wall=0.65, segs=segs, mat="VinegarClay", uv_scale=36.0)
    # Stout stoneware jug ear handle (+X)
    add_bent_loop(km, [
        (2.4, 0.0, 16.5), (5.4, 0.0, 15.8), (6.8, 0.0, 12.6), (6.4, 0.0, 9.6), (5.4, 0.0, 8.8),
    ], r=0.78, segs=8 if lod == 0 else 6, mat="VinegarClay")
    # Crimson sealing wax wrap around lip & neck (unmistakable aged vinegar badge!)
    add_lathed_post(km, 0, 0, [
        (15.8, 2.52), (16.8, 2.65), (18.2, 2.82), (19.0, 2.55), (19.4, 1.85),
    ], segs=segs, mat="WaxRed", smooth_sides=True, uv_scale=24.0)
    # Tapered cork bung top
    add_lathed_post(km, 0, 0, [(18.8, 1.55), (20.4, 1.72), (20.8, 1.52)], segs=segs, mat="Cork", smooth_sides=True)
    # Aged parchment front belly label + dark wax seal stamp
    add_lathed_post(km, 0, 0, [(4.6, 6.14), (7.6, 6.18), (9.8, 5.95)], segs=segs, mat="Linen", smooth_sides=True, uv_scale=28.0)
    add_lathed_post(km, 0, 0, [(7.2, 6.22), (7.8, 6.22)], segs=segs, mat="WaxRed", smooth_sides=True)
    km.add_collider((0.0, 0.0, 10.4), (13.0, 12.2, 20.8))
    return km


def build_cooking_plate(lod: int) -> KitMesh:
    """Empty rustic stoneware serving plate (26 cm diameter) used for plating dishes on the workbench."""
    km = KitMesh("SM_CookingPlate", seed=105, uv_scale_cm=42.0, bevel_enabled=(lod == 0))
    segs = 36 if lod == 0 else (20 if lod == 1 else 12)
    add_hollow_vessel(km, 0, 0, 0.0, [
        (0.0, 7.6), (0.6, 8.5), (1.4, 11.2), (2.5, 12.9), (3.1, 13.2),
    ], wall=0.68, segs=segs, mat="AshGlaze", uv_scale=38.0)
    # Open-center terracotta rim accent (never caps across plate interior!)
    add_open_rim_band(km, 0, 0, 2.72, 3.16, 12.45, 13.26, segs=segs, mat="Terracotta")
    km.add_collider((0.0, 0.0, 1.6), (26.5, 26.5, 3.2))
    return km


def build_dish_tomato_stir_fry_pork(lod: int) -> KitMesh:
    """西红柿小炒肉: Cream-glazed stoneware plate brimming with seared pork slices, ruby tomato wedges, glossy red-orange sauce & green scallions!"""
    km = KitMesh("SM_Dish_TomatoStirFryPork", seed=106, uv_scale_cm=42.0, bevel_enabled=(lod == 0))
    rng = random.Random(106)
    segs = 36 if lod == 0 else (20 if lod == 1 else 12)
    # 1. Wide cream-celadon stoneware serving plate + open-center terracotta rim pinstripe!
    add_hollow_vessel(km, 0, 0, 0.0, [
        (0.0, 7.6), (0.6, 8.5), (1.4, 11.2), (2.5, 12.9), (3.1, 13.2),
    ], wall=0.68, segs=segs, mat="AshGlaze", uv_scale=38.0)
    add_open_rim_band(km, 0, 0, 2.72, 3.16, 12.45, 13.26, segs=segs, mat="Terracotta")

    # 2. Glossy rich crimson-orange tomato-jus sauce pool across plate interior (Z = 0.9..2.2, leaves 2.4 cm clean glaze rim!)
    add_lathed_post(km, 0, 0, [
        (0.95, 9.4), (1.55, 9.8), (1.95, 8.4), (2.25, 4.8), (2.4, 0.8),
    ], segs=segs, mat="TomatoSauce", smooth_sides=True, uv_scale=24.0)

    # 3. 18 Caramelized Seared Pork Slices piled generously across the plate!
    pork_spots = [
        (-5.6, -2.5, 2.5, 3.1, 2.0, 0.78), ( 3.4, -4.8, 2.5, 3.0, 2.1, 0.76),
        ( 6.0,  1.2, 2.4, 2.9, 1.9, 0.74), (-2.2,  5.6, 2.5, 3.0, 2.0, 0.76),
        (-6.8,  2.4, 2.3, 2.8, 1.9, 0.72), ( 0.4, -0.6, 3.8, 3.1, 2.1, 0.82),
        (-3.2,  1.6, 4.2, 3.0, 2.0, 0.80), ( 2.8,  2.4, 4.0, 2.9, 2.0, 0.78),
        (-1.0, -4.0, 3.5, 2.8, 1.9, 0.76), ( 4.8, -2.0, 3.3, 2.8, 1.9, 0.74),
        (-4.5, -5.2, 2.4, 2.7, 1.8, 0.70), ( 1.8,  5.2, 2.6, 2.8, 1.9, 0.72),
        ( 0.2,  1.3, 5.2, 3.0, 2.0, 0.78), (-1.9, -1.3, 5.0, 2.9, 1.9, 0.76),
        ( 4.6,  4.2, 2.4, 2.6, 1.8, 0.70), (-5.2,  4.6, 2.3, 2.6, 1.8, 0.68),
        ( 2.4, -0.2, 4.8, 2.9, 1.9, 0.76), (-0.4,  3.6, 4.3, 2.8, 1.9, 0.74),
    ]
    pork_list = pork_spots if lod == 0 else (pork_spots[:12] if lod == 1 else pork_spots[:7])
    for px, py, pz, rx, ry, rz in pork_list:
        add_organic_blob(
            km, rng, (px, py, pz), (rx, ry, rz),
            (rng.uniform(-24, 24), rng.uniform(-24, 24), rng.uniform(0, 360)),
            mat="SearedPork", segs_u=12 if lod == 0 else 7, segs_v=8 if lod == 0 else 5, crinkle=0.16,
        )

    # 4. 16 Plump Ruby-Red Stewed Tomato Wedges gleaming on top & around the mound!
    tomato_spots = [
        ( 0.8, -2.8, 3.7, 1.65), (-4.2, -0.4, 3.8, 1.70), ( 4.0,  0.3, 3.6, 1.62),
        (-0.8,  3.4, 3.9, 1.68), ( 5.5,  3.4, 2.7, 1.55), (-5.8, -3.2, 2.7, 1.58),
        ( 2.6, -5.8, 2.6, 1.55), (-4.0,  4.6, 2.8, 1.58), ( 1.8,  1.0, 5.6, 1.65),
        (-2.0,  0.5, 5.7, 1.62), ( 0.0, -0.8, 6.2, 1.58), (-0.4,  2.2, 5.4, 1.55),
        ( 6.4, -1.2, 2.6, 1.50), (-6.4,  0.6, 2.6, 1.52), ( 0.4,  6.2, 2.6, 1.50),
        (-1.6, -5.8, 2.5, 1.48),
    ]
    tom_list = tomato_spots if lod == 0 else (tomato_spots[:10] if lod == 1 else tomato_spots[:6])
    for tx, ty, tz, sc in tom_list:
        add_tomato_wedge(
            km, rng, (tx, ty, tz), sc,
            (rng.uniform(-32, 32), rng.uniform(-32, 32), rng.uniform(0, 360)),
            mat="CookedTomato", lod=lod,
        )

    # 5. Vivid Emerald-Green Sliced Scallion Rings scattered across the glossy crown!
    if lod < 2:
        for _ in range(22 if lod == 0 else 10):
            ang = rng.uniform(0, math.tau)
            rr = rng.uniform(0.4, 7.6)
            gz = 6.5 - rr * 0.38 + rng.uniform(-0.15, 0.35)
            add_organic_blob(
                km, rng, (rr * math.cos(ang), rr * math.sin(ang), gz),
                (0.82, 0.56, 0.24), (rng.uniform(-25, 25), rng.uniform(-25, 25), rng.uniform(0, 360)),
                mat="Scallion", segs_u=6, segs_v=4, crinkle=0.10,
            )

    km.add_collider((0.0, 0.0, 3.8), (26.5, 26.5, 7.6))
    return km


def build_cooking_wok(lod: int) -> KitMesh:
    """中式熟铁炒锅: Deep hemispherical seasoned carbon-steel wok (35.6 cm dia) + OUTWARD riveted oak chef handle + helper ear!"""
    km = KitMesh("SM_CookingWok", seed=107, uv_scale_cm=45.0, bevel_enabled=(lod == 0))
    segs = 40 if lod == 0 else (22 if lod == 1 else 12)
    # 1. Deep curved seasoned carbon-steel wok belly (Z = 0..10.7, flat burner base R=7.2 -> flared rim R=17.8)
    add_hollow_vessel(km, 0, 0, 0.0, [
        (0.0, 7.2), (0.8, 9.6), (2.4, 12.6), (5.0, 15.1), (8.2, 16.7), (10.2, 17.4), (10.7, 17.8),
    ], wall=0.58, segs=segs, mat="WokIron", uv_scale=42.0)
    # Crisp rolled rim bead around upper perimeter for metallic highlight catch
    add_open_rim_band(km, 0, 0, 10.30, 10.85, 17.18, 17.98, segs=segs, mat="WokIron")

    # 2. Forged riveted iron bolster saddle & tapered outward socket along -Y rising +22.75 deg!
    km.box(-2.8, 2.8, -18.0, -16.6, 8.2, 10.6, mat="Iron", edge=0.14 if lod == 0 else 0.0, grain=X)
    add_cylinder_segment(km, (0.0, -17.0, 9.6), (0.0, -23.0, 12.15), 1.48, segs=12 if lod == 0 else 8, mat="Iron")
    if lod == 0:
        for rx in (-1.9, 0.0, 1.9):
            add_iron_rivet(km, rx, -17.95, 9.45, 0, -1, 0.25, r=0.52, h=0.35, mat="Brass")
    # Raised forged socket collar ring at bolster mouth
    # NOTE: Euler(+67.25 deg, 0, 0) maps local +Z -> (0, -sin(67.25), +cos(67.25)) = (0, -0.922, +0.387) = OUTWARD along -Y!
    handle_pose = Matrix.Translation(V((0.0, -22.4, 11.90))) @ Euler((math.radians(67.25), 0.0, 0.0)).to_matrix().to_4x4()
    km.pose = handle_pose
    add_lathed_post(km, 0, 0, [
        (-0.3, 1.58), (0.15, 1.82), (0.75, 1.82), (1.15, 1.56),
    ], segs=16 if lod == 0 else 10, mat="Iron", smooth_sides=True, uv_scale=28.0)

    # 3. Ergonomic turned aged-oak chef handle extending OUTWARD collinearly (Y = -23.2 .. -38.4, Z = 12.3 .. 18.6!)
    add_lathed_post(km, 0, 0, [
        (0.6, 1.46), (2.2, 1.56), (3.4, 1.62), (3.8, 1.54), (4.2, 1.64),
        (8.8, 1.84), (13.4, 1.96), (15.4, 1.86), (16.4, 1.62), (17.2, 1.10),
    ], segs=16 if lod == 0 else 10, mat="AgedOak", smooth_sides=True, uv_scale=34.0)
    # Solid antique-bronze end ferrule cap + forged brass hanging ring loop
    add_lathed_post(km, 0, 0, [
        (16.1, 1.82), (16.9, 1.72), (17.5, 1.32), (17.7, 0.55),
    ], segs=14 if lod == 0 else 8, mat="Brass", smooth_sides=True, uv_scale=24.0)
    if lod < 2:
        add_bent_loop(km, [
            (-0.75, 0.0, 17.4), (-1.45, 0.0, 19.3), (0.0, 0.0, 20.4), (1.45, 0.0, 19.3), (0.75, 0.0, 17.4),
        ], r=0.34, segs=8, mat="Brass", subdivs=3)
    km.pose = Matrix.Identity(4)

    # 4. Opposite forged-iron helper loop ear (+Y) with mounting saddle & brass rivets
    km.box(-5.0, 5.0, 16.6, 17.8, 8.6, 10.5, mat="Iron", edge=0.12 if lod == 0 else 0.0, grain=X)
    if lod == 0:
        for rx in (-3.2, 3.2):
            add_iron_rivet(km, rx, 17.75, 9.55, 0, 1, 0.2, r=0.46, h=0.30, mat="Brass")
    add_bent_loop(km, [
        (-4.2, 17.2, 9.7), (-4.7, 21.3, 11.2), (4.7, 21.3, 11.2), (4.2, 17.2, 9.7),
    ], r=0.68, segs=10 if lod == 0 else 6, mat="Iron")
    km.add_collider((0.0, -7.5, 9.0), (37.0, 61.0, 19.0))
    return km


def build_cooking_spatula(lod: int) -> KitMesh:
    """Authentic Chinese curved forged-iron wok turner (中式锅铲) shaped to rest naturally INSIDE the wok bowl!
    Origin (0, 0, 0) = bottom-center of cupped shovel blade; shaft sweeps along -Y at +34.5 deg clearing the 10.7 cm wok rim."""
    km = KitMesh("SM_CookingSpatula", seed=108, uv_scale_cm=36.0, bevel_enabled=(lod == 0))
    # 1. Cupped & longitudinally curved forged-iron wok-turner shovel blade (X in [-4.2..+4.2], Y in [-4.0..+4.6])
    nx = 12 if lod == 0 else (6 if lod == 1 else 4)
    ny = 12 if lod == 0 else (6 if lod == 1 else 4)
    top_grid: list[list[Vector]] = []
    bot_grid: list[list[Vector]] = []
    for iy in range(ny + 1):
        v = iy / float(ny)  # 0 = rear throat (-4.0), 1 = front curved shovel lip (+4.6)
        y = -4.0 + v * 8.6
        # Taper cleanly at rear throat, widen generously toward front shovel edge with softly rounded front corners
        half_w = (2.1 + 2.25 * math.sin(min(1.0, v * 1.15) * math.pi * 0.5)) * (1.0 - 0.14 * (max(0.0, v - 0.72) / 0.28) ** 2)
        thick = 0.30 * (1.0 - v) + 0.11 * v
        z_long = 0.054 * ((y + 0.6) ** 2)
        t_row: list[Vector] = []
        b_row: list[Vector] = []
        for ix in range(nx + 1):
            u = (ix / float(nx)) * 2.0 - 1.0  # -1..+1
            x = u * half_w
            z_cup = 0.050 * (x * x)
            y_cur = y - (0.55 * (u * u) if v > 0.5 else 0.0) * ((v - 0.5) / 0.5)
            z_bot = z_long + z_cup
            b_row.append(V((x, y_cur, z_bot)))
            t_row.append(V((x, y_cur, z_bot + thick)))
        bot_grid.append(b_row)
        top_grid.append(t_row)

    # Assemble watertight manifold blade solid from top_grid & bot_grid
    pts: list[Vector] = []
    idx_top: list[list[int]] = []
    idx_bot: list[list[int]] = []
    for iy in range(ny + 1):
        rt, rb = [], []
        for ix in range(nx + 1):
            rt.append(len(pts)); pts.append(top_grid[iy][ix])
            rb.append(len(pts)); pts.append(bot_grid[iy][ix])
        idx_top.append(rt); idx_bot.append(rb)
    faces: list[tuple[int, int, int, int]] = []
    smooth_idx: set[int] = set()
    def add_oriented_quad(a: int, b: int, c: int, d: int, desired_out: Vector, smooth: bool = False):
        n = (pts[b] - pts[a]).cross(pts[c] - pts[a])
        if smooth:
            smooth_idx.add(len(faces))
        faces.append((a, d, c, b) if n.dot(desired_out) < 0.0 else (a, b, c, d))

    for iy in range(ny):
        for ix in range(nx):
            add_oriented_quad(idx_top[iy][ix], idx_top[iy][ix + 1], idx_top[iy + 1][ix + 1], idx_top[iy + 1][ix], V((0, 0, 1)), smooth=True)
            add_oriented_quad(idx_bot[iy][ix], idx_bot[iy + 1][ix], idx_bot[iy + 1][ix + 1], idx_bot[iy][ix + 1], V((0, 0, -1)), smooth=True)
    # Perimeter walls (rear -Y, front +Y, left -X, right +X) — crisp flat bevel rim!
    for ix in range(nx):
        add_oriented_quad(idx_bot[0][ix], idx_top[0][ix], idx_top[0][ix + 1], idx_bot[0][ix + 1], V((0, -1, 0)))
        add_oriented_quad(idx_bot[ny][ix + 1], idx_top[ny][ix + 1], idx_top[ny][ix], idx_bot[ny][ix], V((0, 1, 0)))
    for iy in range(ny):
        add_oriented_quad(idx_bot[iy + 1][0], idx_top[iy + 1][0], idx_top[iy][0], idx_bot[iy][0], V((-1, 0, 0)))
        add_oriented_quad(idx_bot[iy][nx], idx_top[iy][nx], idx_top[iy + 1][nx], idx_bot[iy + 1][nx], V((1, 0, 0)))
    km.solid(pts, faces, grain=Y, mat="WokIron", edge=0.0, smooth_faces=smooth_idx, uv_scale_override=26.0)

    # 2. Forged slender S-neck & stem rising at relaxed 29.5 deg along -Y -> kisses wok rim cleanly at y=-18.5, z=+10.05!
    add_bent_loop(km, [
        (0.0, -3.5, 0.78),
        (0.0, -7.2, 2.75),
        (0.0, -13.0, 6.25),
        (0.0, -18.5, 9.75),
        (0.0, -22.2, 11.75),
    ], r=0.52, segs=10 if lod == 0 else 6, mat="Iron", subdivs=4)

    # 3. Antique-bronze flanged bolster ferrule + ergonomic turned oak handle + brass end-cap & hanging eye
    # Euler(+61.5 deg, 0, 0) maps local +Z -> (0, -0.879, +0.477) = relaxed +28.5 deg elevation!
    km.pose = Matrix.Translation(V((0.0, -21.8, 11.55))) @ Euler((math.radians(61.5), 0.0, 0.0)).to_matrix().to_4x4()
    add_lathed_post(km, 0, 0, [
        (0.0, 0.68), (0.6, 1.15), (2.2, 1.24), (2.6, 1.38), (3.0, 1.28),
    ], segs=12 if lod == 0 else 8, mat="Brass", smooth_sides=True, uv_scale=24.0)
    add_lathed_post(km, 0, 0, [
        (2.8, 1.24), (5.5, 1.34), (10.5, 1.54), (14.0, 1.56), (15.5, 1.40), (16.1, 0.92),
    ], segs=14 if lod == 0 else 8, mat="AgedOak", smooth_sides=True, uv_scale=30.0)
    add_lathed_post(km, 0, 0, [
        (15.2, 1.46), (16.0, 1.36), (16.4, 0.95),
    ], segs=12 if lod == 0 else 8, mat="Brass", smooth_sides=True, uv_scale=22.0)
    if lod < 2:
        add_bent_loop(km, [
            (-0.55, 0.0, 16.2), (-1.05, 0.0, 17.8), (0.0, 0.0, 18.6), (1.05, 0.0, 17.8), (0.55, 0.0, 16.2),
        ], r=0.25, segs=6, mat="Brass", subdivs=3)
    km.pose = Matrix.Identity(4)

    km.add_collider((0.0, -14.5, 9.8), (9.5, 43.0, 20.5))
    return km


def build_cooking_stewpot(lod: int) -> KitMesh:
    """Hammered burnished copper stewpot (for SimmerStew mode, 28 cm dia, open top for visible broth)."""
    km = KitMesh("SM_CookingStewPot", seed=109, uv_scale_cm=42.0, bevel_enabled=(lod == 0))
    segs = 32 if lod == 0 else (18 if lod == 1 else 12)
    add_hollow_vessel(km, 0, 0, 0.0, [
        (0.0, 11.8), (1.8, 13.0), (10.0, 14.2), (16.5, 13.8), (18.0, 14.8), (18.8, 14.4),
    ], wall=0.95, segs=segs, mat="Copper", uv_scale=40.0)
    for sx in (-1.0, 1.0):
        add_bent_loop(km, [
            (sx * 13.8, -3.5, 14.2), (sx * 17.6, -3.0, 15.6), (sx * 17.6, 3.0, 15.6), (sx * 13.8, 3.5, 14.2),
        ], r=0.78, segs=8 if lod == 0 else 6, mat="Brass")
    km.add_collider((0.0, 0.0, 9.5), (34.0, 30.0, 19.0))
    return km


def build_cooking_stew_lid(lod: int) -> KitMesh:
    km = KitMesh("SM_CookingStewLid", seed=110, uv_scale_cm=40.0, bevel_enabled=(lod == 0))
    segs = 32 if lod == 0 else (18 if lod == 1 else 12)
    add_lathed_post(km, 0, 0, [
        (0.0, 14.2), (0.7, 14.6), (2.2, 12.2), (3.5, 6.2), (4.0, 1.5),
    ], segs=segs, mat="Copper", smooth_sides=True, uv_scale=40.0)
    add_bent_loop(km, [(-3.0, 0, 3.4), (-2.3, 0, 6.4), (2.3, 0, 6.4), (3.0, 0, 3.4)], r=0.65, segs=8, mat="Brass")
    km.add_collider((0.0, 0.0, 3.2), (29.5, 29.5, 6.5))
    return km


def build_broth_surface(lod: int) -> KitMesh:
    """Circular simmering broth disc with gentle wave ripple for stewpot interior."""
    km = KitMesh("SM_CookingBrothSurface", seed=111, uv_scale_cm=30.0, bevel_enabled=False)
    segs = 28 if lod == 0 else (16 if lod == 1 else 10)
    add_lathed_post(km, 0, 0, [(0.0, 12.6), (0.55, 12.8), (0.85, 9.5), (0.95, 4.5), (1.0, 0.4)],
                    segs=segs, mat="BrothSurface", smooth_sides=True, uv_scale=28.0)
    km.add_collider((0.0, 0.0, 0.5), (25.6, 25.6, 1.0))
    return km


def build_piece_meat(lod: int) -> KitMesh:
    """Single tossed pork slice (~5.8 x 4.0 x 1.5 cm) for live wok tossing physics."""
    km = KitMesh("SM_CookingPiece_Meat", seed=112, uv_scale_cm=22.0, bevel_enabled=False)
    rng = random.Random(112)
    add_organic_blob(km, rng, (0, 0, 0.78), (2.9, 2.0, 0.76), (0, 0, 0),
                     mat="SearedPork", segs_u=12 if lod == 0 else 8, segs_v=8 if lod == 0 else 5, crinkle=0.16)
    km.add_collider((0.0, 0.0, 0.8), (6.0, 4.2, 1.6))
    return km


def build_piece_tomato(lod: int) -> KitMesh:
    """Single tossed tomato wedge (~5.2 x 3.8 x 2.6 cm) for live wok tossing physics."""
    km = KitMesh("SM_CookingPiece_Tomato", seed=113, uv_scale_cm=20.0, bevel_enabled=False)
    rng = random.Random(113)
    add_tomato_wedge(km, rng, (0, 0, 1.25), 1.55, (0, 0, 0), mat="CookedTomato", lod=lod)
    km.add_collider((0.0, 0.0, 1.3), (5.5, 4.0, 2.6))
    return km


def build_piece_veggie(lod: int) -> KitMesh:
    """Chunky diced stew potato/carrot piece (~4.2 cm) for simmer/stew mode."""
    km = KitMesh("SM_CookingPiece_Veggie", seed=114, uv_scale_cm=22.0, bevel_enabled=False)
    rng = random.Random(114)
    add_organic_blob(km, rng, (0, 0, 1.55), (2.1, 1.8, 1.5), (12, -8, 20),
                     mat="VeggiePiece", segs_u=10 if lod == 0 else 6, segs_v=6 if lod == 0 else 4, crinkle=0.20)
    km.add_collider((0.0, 0.0, 1.5), (4.4, 3.8, 3.2))
    return km


def add_flat_arc_strip(km: KitMesh, r_in: float, r_out: float, z0: float, z1: float,
                       ang_start_deg: float, ang_end_deg: float, steps: int, mat: str):
    """Watertight flat horizontal annular arc segment (in UE XY plane, Z in [z0..z1])."""
    pts: list[Vector] = []
    # For each angular step i, 4 verts: (in,z0), (out,z0), (out,z1), (in,z1)
    for i in range(steps + 1):
        a = math.radians(ang_start_deg + (ang_end_deg - ang_start_deg) * (i / float(steps)))
        ca, sa = math.cos(a), math.sin(a)
        pts.extend([
            V((r_in * ca, r_in * sa, z0)),
            V((r_out * ca, r_out * sa, z0)),
            V((r_out * ca, r_out * sa, z1)),
            V((r_in * ca, r_in * sa, z1)),
        ])
    faces: list[tuple[int, int, int, int]] = []
    # Note: ang goes from 0 -> -180 (decreasing angle = CW from +Z); KitMesh reverses winding for Y-flip.
    # Verify normal with cross product so every face always points strictly outward!
    def add_oriented_quad(a: int, b: int, c: int, d: int, desired_out: Vector):
        n = (pts[b] - pts[a]).cross(pts[c] - pts[a])
        # KitMesh reverses loop order AND flips Y, which preserves handedness of right-handed cross -> match desired_out!
        if n.dot(desired_out) < 0.0:
            faces.append((a, d, c, b))
        else:
            faces.append((a, b, c, d))

    for i in range(steps):
        k0, k1 = i * 4, (i + 1) * 4
        am = math.radians(ang_start_deg + (ang_end_deg - ang_start_deg) * ((i + 0.5) / float(steps)))
        rad_out = V((math.cos(am), math.sin(am), 0.0))
        add_oriented_quad(k0 + 3, k0 + 2, k1 + 2, k1 + 3, V((0, 0, 1)))    # Top
        add_oriented_quad(k0 + 0, k1 + 0, k1 + 1, k0 + 1, V((0, 0, -1)))   # Bottom
        add_oriented_quad(k0 + 1, k1 + 1, k1 + 2, k0 + 2, rad_out)         # Outer rim
        add_oriented_quad(k0 + 0, k0 + 3, k1 + 3, k1 + 0, -rad_out)        # Inner rim
    # End caps
    a0 = math.radians(ang_start_deg)
    t0 = V((-math.sin(a0), math.cos(a0), 0.0)) * (-1.0 if ang_end_deg < ang_start_deg else 1.0)
    add_oriented_quad(0, 1, 2, 3, -t0)
    ke = steps * 4
    ae = math.radians(ang_end_deg)
    te = V((-math.sin(ae), math.cos(ae), 0.0)) * (-1.0 if ang_end_deg < ang_start_deg else 1.0)
    add_oriented_quad(ke, ke + 1, ke + 2, ke + 3, te)
    km.solid(pts, faces, grain=Z, mat=mat, edge=0.0, smooth_faces=set(), uv_scale_override=26.0)


def build_heat_dial_base(lod: int) -> KitMesh:
    """Stationary 180-deg horizontal semicircular forged-iron & antique-bronze damper dial plate mounted flat on stove deck.
    Sweeps front semicircle from Far-Left (0 deg, +X = 0 Off) -> Front-Left (-60 deg = 1 Low) -> Front-Right (-120 deg = 2 Med) -> Far-Right (-180 deg, -X = 3 High)."""
    km = KitMesh("SM_CookingHeatDialBase", seed=116, uv_scale_cm=28.0, bevel_enabled=(lod == 0))
    arc_steps = 32 if lod == 0 else (18 if lod == 1 else 10)
    segs = 24 if lod == 0 else (12 if lod == 1 else 8)
    ev = 0.14 if lod == 0 else 0.0

    # 1. Flat semicircular cast-iron base escutcheon (R=7.2 cm front semicircle + rear mounting bar Y in [-0.35..+2.6])
    add_flat_arc_strip(km, 1.6, 7.20, 0.0, 0.92, 0.0, -180.0, arc_steps, mat="Iron")
    km.box(-7.20, 7.20, -0.35, 2.55, 0.0, 0.92, mat="Iron", edge=ev, grain=X)
    # Two forged antique-bronze mounting bolts anchoring the rear flange to the cast-iron stove deck
    if lod < 2:
        for bx in (-5.4, 5.4):
            add_lathed_post(km, bx, 1.25, [(0.90, 0.74), (1.32, 0.68), (1.46, 0.38)], segs=6, mat="Brass", smooth_sides=False)

    # 2. Raised semicircular antique-bronze 180-deg scale rail (R=5.35..6.35, Z=0.90..1.38)
    add_flat_arc_strip(km, 5.35, 6.35, 0.90, 1.38, 0.0, -180.0, arc_steps, mat="Brass")

    # 3. Four progressive tactile detent gear stops at exact 60-deg intervals: 0 deg (Off) -> -60 (Low) -> -120 (Med) -> -180 (High)!
    detents = [
        (   0.0, 0.62, 1.68, "Iron"),    # 0 关火 (Far Left)
        ( -60.0, 0.72, 1.80, "Brass"),   # 1 文火 (Front-Left)
        (-120.0, 0.85, 1.92, "Copper"),  # 2 中火 (Front-Right)
        (-180.0, 1.00, 2.05, "Copper"),  # 3 旺火 (Far Right - prominent high-heat copper stop!)
    ]
    r_det = 5.85
    for deg, rad, zh, dmat in detents:
        ar = math.radians(deg)
        dx, dy = r_det * math.cos(ar), r_det * math.sin(ar)
        add_lathed_post(km, dx, dy, [(0.92, rad * 1.12), (zh - 0.14, rad), (zh, rad * 0.65)],
                        segs=12 if lod == 0 else 6, mat=dmat, smooth_sides=True, uv_scale=18.0)
    if lod == 0:
        for deg in (-30.0, -90.0, -150.0):
            ar = math.radians(deg)
            add_lathed_post(km, r_det * math.cos(ar), r_det * math.sin(ar),
                            [(1.34, 0.36), (1.58, 0.26)], segs=8, mat="Brass", smooth_sides=True)

    # 4. Central stepped forged-iron bearing pedestal hub (Z = 0.0 .. 1.78)
    add_lathed_post(km, 0.0, 0.0, [
        (0.0, 2.60), (0.95, 2.48), (1.48, 2.15), (1.78, 1.82),
    ], segs=segs, mat="Iron", smooth_sides=True, uv_scale=24.0)

    km.add_collider((0.0, -2.2, 1.05), (15.0, 10.2, 2.2))
    return km


def build_cooking_knife(lod: int) -> KitMesh:
    """Authentic Chinese forged-steel chef cleaver (中式菜刀) designed for live chopping animations!
    Origin (0, 0, 0) = center of cutting edge bottom (blade vertical in XZ plane when upright, cutting edge along +X/-X,
    handle extending along +X so resting flat is simply Roll=+90 deg and chopping pivots cleanly on the cutting edge!)."""
    km = KitMesh("SM_CookingKnife", seed=117, uv_scale_cm=32.0, bevel_enabled=(lod == 0))
    ev = 0.08 if lod == 0 else 0.0

    # 1. Forged rectangular tapered cleaver blade (upright in XZ plane: X in [-10.5..+9.0], Z in [0.0..8.6], thin Y!)
    # Lower honed bright steel cutting bevel (Z = 0.0 .. 2.2, razor-thin edge Y = +-0.06 -> +-0.22)
    pts_edge = [
        V((-10.4, -0.05, 0.15)), V((9.0, -0.05, 0.0)), V((9.0, 0.05, 0.0)), V((-10.4, 0.05, 0.15)),
        V((-10.6, -0.22, 2.20)), V((9.1, -0.22, 2.20)), V((9.1, 0.22, 2.20)), V((-10.6, 0.22, 2.20)),
    ]
    def add_tapered_prism(verts: list[Vector], mat_name: str):
        f_list: list[tuple[int, int, int, int]] = []
        def q(a: int, b: int, c: int, d: int, out_v: Vector):
            n = (verts[b] - verts[a]).cross(verts[c] - verts[a])
            f_list.append((a, d, c, b) if n.dot(out_v) < 0.0 else (a, b, c, d))
        q(0, 1, 2, 3, V((0, 0, -1)))
        q(4, 5, 6, 7, V((0, 0, 1)))
        q(0, 1, 5, 4, V((0, -1, 0)))
        q(2, 3, 7, 6, V((0, 1, 0)))
        q(3, 0, 4, 7, V((-1, 0, 0)))
        q(1, 2, 6, 5, V((1, 0, 0)))
        km.solid(verts, f_list, grain=X, mat=mat_name, edge=0.0, smooth_faces=set(), uv_scale_override=26.0)

    add_tapered_prism(pts_edge, "WokIron")
    # Upper hand-hammered forged dark-iron cleaver body tapering smoothly to solid 0.56 cm spine (Z = 2.15 .. 8.55)
    pts_body = [
        V((-10.6, -0.22, 2.15)), V((9.1, -0.22, 2.15)), V((9.1, 0.22, 2.15)), V((-10.6, 0.22, 2.15)),
        V((-10.2, -0.30, 8.55)), V((9.0, -0.30, 8.35)), V((9.0, 0.30, 8.35)), V((-10.2, 0.30, 8.55)),
    ]
    add_tapered_prism(pts_body, "Iron")
    # Reinforced forged spine ridge + decorative brass hanging grommet near front-top corner
    km.box(-10.1, 9.0, -0.32, 0.32, 8.25, 8.65, mat="Iron", edge=ev, grain=X)
    if lod < 2:
        km.pose = Matrix.Translation(V((-8.2, 0.0, 6.8))) @ Euler((math.radians(90.0), 0.0, 0.0)).to_matrix().to_4x4()
        add_open_rim_band(km, 0.0, 0.0, -0.38, 0.38, 0.55, 0.92, segs=12 if lod == 0 else 8, mat="Brass")
        km.pose = Matrix.Identity(4)

    # 2. Forged tang neck + antique-bronze bolster ferrule (X = +9.0 .. +11.6, centered at Z = 5.8)
    km.box(8.8, 10.6, -0.45, 0.45, 4.7, 6.8, mat="Iron", edge=ev, grain=X)
    km.pose = Matrix.Translation(V((10.4, 0.0, 5.75))) @ Euler((0.0, math.radians(90.0), 0.0)).to_matrix().to_4x4()
    add_lathed_post(km, 0.0, 0.0, [
        (0.0, 1.05), (0.6, 1.38), (1.7, 1.44), (2.1, 1.28),
    ], segs=14 if lod == 0 else 8, mat="Brass", smooth_sides=True, uv_scale=22.0)

    # 3. Ergonomic turned walnut-wood full-tang chef handle (X = +12.3 .. +23.2) + brass end cap
    add_lathed_post(km, 0.0, 0.0, [
        (1.9, 1.28), (4.2, 1.46), (7.8, 1.68), (10.6, 1.62), (12.0, 1.38), (12.6, 0.92),
    ], segs=16 if lod == 0 else 8, mat="DarkWood", smooth_sides=True, uv_scale=28.0)
    add_lathed_post(km, 0.0, 0.0, [
        (11.9, 1.45), (12.6, 1.30), (12.9, 0.72),
    ], segs=12 if lod == 0 else 8, mat="Brass", smooth_sides=True, uv_scale=20.0)
    km.pose = Matrix.Identity(4)

    # Three crisp forged brass tang rivets along handle flank
    if lod == 0:
        for rx in (14.4, 17.6, 20.6):
            add_iron_rivet(km, rx, -1.52, 5.75, 0, -1, 0, r=0.38, h=0.20, mat="Brass")
            add_iron_rivet(km, rx,  1.52, 5.75, 0,  1, 0, r=0.38, h=0.20, mat="Brass")

    km.add_collider((6.0, 0.0, 4.4), (34.5, 4.2, 9.2))
    return km


def build_heat_lever(lod: int) -> KitMesh:
    """Flat-plane 180-deg left-to-right rotating stove damper lever (rotates around local +Z Yaw: 0 deg Left -> -180 deg Right!).
    Modeled pointing straight LEFT (+X) at Yaw=0 deg so FRotator(0, -180*Heat01, 0) sweeps cleanly across the front semicircle!"""
    km = KitMesh("SM_CookingHeatLever", seed=115, uv_scale_cm=28.0, bevel_enabled=(lod == 0))
    segs = 24 if lod == 0 else (12 if lod == 1 else 8)
    ev = 0.12 if lod == 0 else 0.0

    # 1. Turned antique-bronze central rotary cap & hex spindle bolt resting atop bearing hub (Z = 1.74 .. 3.22)
    add_lathed_post(km, 0.0, 0.0, [
        (1.74, 2.02), (2.48, 1.94), (2.82, 1.56), (3.10, 1.05), (3.26, 0.56),
    ], segs=segs, mat="Brass", smooth_sides=True, uv_scale=22.0)

    # 2. Horizontal flat-plane forged-iron & bronze damper arm extending along +X (Far Left at Yaw=0!)
    km.box(-1.0, 7.8, -0.82, 0.82, 2.12, 2.76, mat="Iron", edge=ev, grain=X)
    km.box(1.6, 6.1, -0.38, 0.38, 2.72, 3.04, mat="Brass", edge=0.06 if lod == 0 else 0.0, grain=X)

    # 3. Tactile upright turned-oak thumb grip knob at outer tip (X = +7.3, Y = 0.0, Z = 2.68 .. 6.15 cm)
    add_lathed_post(km, 7.3, 0.0, [
        (2.66, 0.96), (3.14, 1.08), (3.42, 0.80),
    ], segs=12 if lod == 0 else 8, mat="Brass", smooth_sides=True, uv_scale=18.0)
    add_lathed_post(km, 7.3, 0.0, [
        (3.32, 0.92), (4.05, 1.44), (4.92, 1.62), (5.68, 1.42), (6.08, 0.80), (6.18, 0.28),
    ], segs=18 if lod == 0 else 8, mat="AgedOak", smooth_sides=True, uv_scale=24.0)

    km.add_collider((3.6, 0.0, 4.0), (11.2, 4.0, 4.8))
    return km


# ---------------------------------------------------------------------------
# 4. Studio 512x512 Transparent Icon Renderer (Auto-Calibrated Luma, RTX OptiX)
# ---------------------------------------------------------------------------
def configure_cycles_optix():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA", "NONE"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            if backend != "NONE" and any(d.type == backend for d in prefs.devices):
                for d in prefs.devices:
                    d.use = (d.type == backend)
                sc.cycles.device = "GPU"
                break
        except Exception:
            continue
    else:
        sc.cycles.device = "CPU"
    sc.cycles.use_denoising = True


def measure_icon_luma(png_path: Path) -> tuple[float, float, float]:
    img = bpy.data.images.load(str(png_path), check_existing=False)
    w, h = img.size
    arr = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    bpy.data.images.remove(img)
    mask = arr[:, :, 3] > 0.1
    if not np.any(mask):
        return 0.05, 0.0, 0.0
    rgb = arr[mask, :3]
    luma_lin = float(np.mean(0.2126 * rgb[:, 0] + 0.7152 * rgb[:, 1] + 0.0722 * rgb[:, 2]))
    ys, xs = np.where(mask)
    return luma_lin, float(xs.max() - xs.min() + 1) / float(w), float(ys.max() - ys.min() + 1) / float(h)


def render_icon(ob: bpy.types.Object, icon_id: str, cam_offset: tuple[float, float, float],
                target_luma_srgb: float = 116.0, fill_target: float = 0.87) -> dict:
    sc = bpy.context.scene
    for o in list(sc.objects):
        if o.type in ("LIGHT", "CAMERA"):
            bpy.data.objects.remove(o, do_unlink=True)
        elif o.type == "MESH":
            o.hide_render = (o != ob)
    ob.hide_render = False
    bpy.context.view_layer.update()

    coords = np.array([tuple(ob.matrix_world @ v.co) for v in ob.data.vertices], dtype=np.float64)
    center = Vector((coords.min(0) + coords.max(0)) * 0.5)
    span = max(0.05, float(np.max(coords.max(0) - coords.min(0))))

    cd = bpy.data.cameras.new("IconCam")
    cd.type = "ORTHO"
    cd.clip_start = 0.001
    cam = bpy.data.objects.new("IconCam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.location = center + Vector(cam_offset).normalized() * (span * 3.4)
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()

    inv = cam.matrix_world.inverted()
    proj = np.array([tuple(inv @ Vector(p)) for p in coords], dtype=np.float64)
    lo, hi = proj.min(0), proj.max(0)
    cd.ortho_scale = float(max(hi[0] - lo[0], hi[1] - lo[1]) / fill_target)
    cam.location += cam.rotation_euler.to_matrix() @ Vector(((lo[0] + hi[0]) * 0.5, (lo[1] + hi[1]) * 0.5, 0.0))
    bpy.context.view_layer.update()

    basis = cam.rotation_euler.to_matrix()
    for lname, off, power, lsize, rgb in (
        ("Key",  (-0.85,  0.75,  1.45), 42.0, 1.25, (1.00, 0.96, 0.90)),
        ("Fill", ( 0.95,  0.22,  1.25), 24.0, 1.60, (0.90, 0.94, 1.00)),
        ("RimR", ( 0.85,  0.65, -0.82), 34.0, 0.95, (0.98, 0.95, 0.90)),
        ("RimL", (-0.85,  0.55, -0.82), 26.0, 1.00, (0.94, 0.96, 1.00)),
    ):
        ld = bpy.data.lights.new(lname, "AREA")
        ld.energy = power * span * span
        ld.size = lsize * span
        ld.color = rgb
        lo_l = bpy.data.objects.new(lname, ld)
        sc.collection.objects.link(lo_l)
        lo_l.location = center + basis @ (Vector(off) * span)
        lo_l.rotation_euler = (center - lo_l.location).to_track_quat("-Z", "Y").to_euler()

    world = bpy.data.worlds.get("StudioWorld") or bpy.data.worlds.new("StudioWorld")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.44, 0.45, 0.48, 1.0)
        bg.inputs[1].default_value = 0.36
    sc.world = world

    sc.render.resolution_x = 512
    sc.render.resolution_y = 512
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = -0.15
    sc.view_settings.gamma = 1.0

    out_png = ICON_SRC_DIR / f"{icon_id}.png"
    target_lin = ((target_luma_srgb / 255.0 + 0.055) / 1.055) ** 2.4
    sc.render.filepath = str(out_png)
    luma_lin, fx, fy = 0.1, 0.0, 0.0
    for attempt in range(3):
        sc.cycles.samples = 32 if attempt < 2 else 72
        bpy.ops.render.render(write_still=True)
        luma_lin, fx, fy = measure_icon_luma(out_png)
        if attempt == 2:
            break
        delta = math.log2(max(target_lin, 1e-6) / max(luma_lin, 1e-6))
        if abs(delta) < 0.12:
            sc.cycles.samples = 72
            bpy.ops.render.render(write_still=True)
            luma_lin, fx, fy = measure_icon_luma(out_png)
            break
        sc.view_settings.exposure += float(max(-1.6, min(1.6, delta * 0.88)))

    game_png = ICON_GAME_DIR / f"{icon_id}.png"
    shutil.copy2(out_png, game_png)
    luma_srgb = (1.055 * (luma_lin ** (1.0 / 2.4)) - 0.055) * 255.0
    print(f"[ICON] {icon_id}.png luma_srgb={luma_srgb:.1f} fill=({fx:.2f},{fy:.2f}) -> {game_png}")
    return {"icon_id": icon_id, "file": str(game_png), "luma_srgb": round(luma_srgb, 1), "fill": [round(fx, 2), round(fy, 2)]}


# ---------------------------------------------------------------------------
# 5. Main Export Pipeline (All 15 Assets + 5 Studio Icons + Manifest)
# ---------------------------------------------------------------------------
ASSETS = [
    ("SM_Seasoning_Salt",           build_seasoning_salt,            ("seasoning_salt",            (-0.55, -0.82, 0.56), 132.0)),
    ("SM_Seasoning_Sugar",          build_seasoning_sugar,           ("seasoning_sugar",           (-0.55, -0.82, 0.58), 124.0)),
    ("SM_Seasoning_Oil",            build_seasoning_oil,             ("seasoning_oil",             (-0.35, -0.88, 0.36), 122.0)),
    ("SM_Seasoning_Vinegar",        build_seasoning_vinegar,         ("seasoning_vinegar",         (-0.42, -0.86, 0.40), 108.0)),
    ("SM_Dish_TomatoStirFryPork",   build_dish_tomato_stir_fry_pork, ("dish_tomato_stir_fry_pork", (-0.32, -0.72, 0.88), 118.0)),
    ("SM_CookingPlate",             build_cooking_plate,             None),
    ("SM_CookingWok",               build_cooking_wok,               None),
    ("SM_CookingSpatula",           build_cooking_spatula,           None),
    ("SM_CookingStewPot",           build_cooking_stewpot,           None),
    ("SM_CookingStewLid",           build_cooking_stew_lid,          None),
    ("SM_CookingBrothSurface",      build_broth_surface,             None),
    ("SM_CookingPiece_Meat",        build_piece_meat,                None),
    ("SM_CookingPiece_Tomato",      build_piece_tomato,              None),
    ("SM_CookingPiece_Veggie",      build_piece_veggie,              None),
    ("SM_CookingHeatLever",         build_heat_lever,                None),
    ("SM_CookingHeatDialBase",      build_heat_dial_base,            None),
    ("SM_CookingKnife",             build_cooking_knife,             None),
]


def export_fbx_clean(ob: bpy.types.Object, filepath: Path):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(
        filepath=str(filepath),
        use_selection=True,
        object_types={"MESH"},
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        bake_anim=False,
        path_mode="AUTO",
    )


def render_stove_controls_qa(mats: dict[str, bpy.types.Material], objs: dict[str, bpy.types.Object]):
    """Render 4-panel Cycles visual QA contact sheet proving zero-fold wok handle, in-wok spatula, and 180-deg flat switch."""
    sc = bpy.context.scene
    for o in list(sc.objects):
        if o.type in ("LIGHT", "CAMERA") or o.name.startswith("QA_"):
            bpy.data.objects.remove(o, do_unlink=True)
        elif o.type == "MESH":
            o.hide_render = True
            o.hide_viewport = True

    # Build a dark cast-iron stove deck slab in Blender space (UE X=[24..108], Y=[-48.5..20], Z=[86..91] centered at burner (58,-18.5,91))
    # Use burner center (0,0,0) as reference origin in Blender metres (UE Y flipped -> Blender Y = -UE_Y/100)
    def ue_loc(x_cm: float, y_cm: float, z_cm: float) -> Vector:
        return Vector((x_cm * 0.01, -y_cm * 0.01, z_cm * 0.01))

    def ue_yaw_rot(yaw_deg: float) -> Euler:
        # UE +Yaw rotates +X -> +Y; in Blender (with Y flipped), UE +Yaw corresponds to Blender -Z rotation!
        return Euler((0.0, 0.0, math.radians(-yaw_deg)), "XYZ")

    def make_instance(name: str, src: bpy.types.Object, loc_cm: tuple[float, float, float], yaw_deg: float = 0.0) -> bpy.types.Object:
        dup = bpy.data.objects.new(name, src.data)
        sc.collection.objects.link(dup)
        dup.location = ue_loc(*loc_cm)
        dup.rotation_euler = ue_yaw_rot(yaw_deg)
        dup.hide_render = False
        return dup

    # Cast-iron stove deck mockup around burner center (0, 0, 0)
    bpy.ops.mesh.primitive_cube_add(size=1.0)
    deck = bpy.context.active_object
    deck.name = "QA_StoveDeck"
    deck.scale = (0.86, 0.72, 0.05)
    deck.location = ue_loc(8.0, 4.0, -2.65)
    deck.data.materials.append(mats["Iron"])

    # Main hero assembly: Wok (Yaw=+34 -> outward handle front-left!) + Spatula INSIDE wok (Yaw=-38 -> front-right!) + 180-deg Switch
    wok = make_instance("QA_Wok", objs["SM_CookingWok"], (0.0, 0.0, 0.0), yaw_deg=34.0)
    spat = make_instance("QA_Spatula", objs["SM_CookingSpatula"], (-1.5, 2.2, 1.55), yaw_deg=-38.0)
    dial = make_instance("QA_DialBase", objs["SM_CookingHeatDialBase"], (-2.0, -22.2, -0.15), yaw_deg=0.0)
    lever = make_instance("QA_HeatLever", objs["SM_CookingHeatLever"], (-2.0, -22.2, -0.15), yaw_deg=-120.0)

    # Studio 3-point lighting
    world = bpy.data.worlds.get("QAWorld") or bpy.data.worlds.new("QAWorld")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.14, 0.13, 0.12, 1.0)
        bg.inputs[1].default_value = 0.55
    sc.world = world

    for lname, pos_cm, tgt_cm, power, lsize, rgb in (
        ("Key",  (-55.0, -85.0, 95.0), (0.0, -8.0, 8.0), 110.0, 0.70, (1.00, 0.94, 0.84)),
        ("Fill", ( 75.0, -65.0, 70.0), (0.0, -8.0, 8.0),  55.0, 0.90, (0.86, 0.92, 1.00)),
        ("Rim",  ( 20.0,  65.0, 75.0), (0.0, -8.0, 8.0),  85.0, 0.65, (1.00, 0.88, 0.74)),
    ):
        ld = bpy.data.lights.new(f"QA_{lname}", "AREA")
        ld.energy = power
        ld.size = lsize
        ld.color = rgb
        lo = bpy.data.objects.new(f"QA_{lname}", ld)
        sc.collection.objects.link(lo)
        lo.location = ue_loc(*pos_cm)
        lo.rotation_euler = (ue_loc(*tgt_cm) - lo.location).to_track_quat("-Z", "Y").to_euler()

    cd = bpy.data.cameras.new("QA_Cam")
    cd.lens = 42.0
    cam = bpy.data.objects.new("QA_Cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam

    sc.render.resolution_x = 768
    sc.render.resolution_y = 576
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.cycles.samples = 48
    sc.view_settings.view_transform = "AgX"

    def shoot(path: Path, eye_cm, aim_cm, lens: float = 42.0):
        cd.lens = lens
        cam.location = ue_loc(*eye_cm)
        cam.rotation_euler = (ue_loc(*aim_cm) - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)

    tmp_dir = REVIEW_DIR / "StoveControlsQA_Tiles"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    p1, p2, p3, p4 = [tmp_dir / f"tile_{i}.png" for i in range(1, 5)]

    # Shot 1: Exact Chef POV (looking down-forward at Wok + In-Wok Spatula + 180-deg Heat Switch)
    shoot(p1, (-28.0, -92.0, 74.0), (2.0, -10.0, 8.0), lens=44.0)
    # Shot 2: Low Side-Front Macro showing outward Wok handle + Spatula resting inside bowl & kissing rim cleanly!
    shoot(p2, (-46.0, -64.0, 26.0), (2.0, -4.0, 10.0), lens=48.0)

    # Shot 3: Overhead close-up of 180-deg Switch showing ALL 4 gears simultaneously (ghosted 0/-60/-120/-180!)
    wok.hide_render = True; spat.hide_render = True
    extra_levers = []
    for deg in (0.0, -60.0, -180.0):
        extra_levers.append(make_instance(f"QA_Lever_{int(deg)}", objs["SM_CookingHeatLever"], (-2.0, -22.2, -0.15), yaw_deg=deg))
    shoot(p3, (-2.0, -39.5, 25.5), (-2.0, -24.0, 2.0), lens=50.0)
    for el in extra_levers:
        bpy.data.objects.remove(el, do_unlink=True)

    # Shot 4: Wok + Spatula Top-Down 3/4 Craftsmanship Macro
    wok.hide_render = False; spat.hide_render = False
    dial.hide_render = True; lever.hide_render = True
    shoot(p4, (38.0, -68.0, 48.0), (-2.0, -6.0, 9.0), lens=46.0)

    # Compose 2x2 contact sheet using pure Blender bpy.data.images + numpy (zero external deps!)
    W, H = 768, 576
    canvas = np.zeros((H * 2, W * 2, 4), dtype=np.float32)
    canvas[:, :, 3] = 1.0
    placements = [(p1, 0, H), (p2, W, H), (p3, 0, 0), (p4, W, 0)]  # Blender image Y=0 is bottom row
    for fp, ox, oy in placements:
        im = bpy.data.images.load(str(fp), check_existing=False)
        arr = np.array(im.pixels[:], dtype=np.float32).reshape(H, W, 4)
        canvas[oy:oy + H, ox:ox + W, :] = arr
        bpy.data.images.remove(im)
    out_sheet = REVIEW_DIR / "StoveControlsAndWok_QA.png"
    sheet_im = bpy.data.images.new("StoveControlsQA", width=W * 2, height=H * 2, alpha=False)
    sheet_im.pixels.foreach_set(canvas.ravel())
    sheet_im.filepath_raw = str(out_sheet)
    sheet_im.file_format = "PNG"
    sheet_im.save()
    bpy.data.images.remove(sheet_im)
    print(f"[QA_SHEET] Saved -> {out_sheet}")


def main():
    only_stove = "--only-stove-controls" in sys.argv
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0
    configure_cycles_optix()
    mats = build_studio_materials()

    man_path = EXPORT_DIR / "cooking_props_manifest.json"
    if only_stove and man_path.exists():
        manifest = json.loads(man_path.read_text(encoding="utf-8"))
    else:
        manifest = {"assets": {}, "icons": []}

    stove_subset = {"SM_CookingWok", "SM_CookingSpatula", "SM_CookingHeatLever", "SM_CookingHeatDialBase", "SM_CookingKnife"}
    target_assets = [a for a in ASSETS if (not only_stove or a[0] in stove_subset)]
    kept_lod0: dict[str, bpy.types.Object] = {}

    for name, builder, icon_spec in target_assets:
        lod_entries = []
        colliders = []
        slot_names = []
        bounds_cm = {}
        lod0_obj = None

        for lod in (0, 1, 2):
            km = builder(lod)
            ob = km.build_object(mats, lod=lod)
            ob.name = name if lod == 0 else f"{name}_LOD{lod}"
            tri_cnt = sum(len(p.vertices) - 2 for p in ob.data.polygons)
            fp = EXPORT_DIR / f"{name}_LOD{lod}.fbx"
            export_fbx_clean(ob, fp)
            lod_entries.append({"lod": lod, "tris": tri_cnt, "file": str(fp)})
            if lod == 0:
                colliders = list(km.colliders)
                slot_names = [m.name.split(".")[0] for m in ob.data.materials]
                xs = [v.co.x * 100.0 for v in ob.data.vertices]
                ys = [-v.co.y * 100.0 for v in ob.data.vertices]
                zs = [v.co.z * 100.0 for v in ob.data.vertices]
                bounds_cm = {
                    "min": [round(min(xs), 2), round(min(ys), 2), round(min(zs), 2)],
                    "max": [round(max(xs), 2), round(max(ys), 2), round(max(zs), 2)],
                    "size": [round(max(xs) - min(xs), 2), round(max(ys) - min(ys), 2), round(max(zs) - min(zs), 2)],
                }
                lod0_obj = ob
            else:
                me = ob.data
                bpy.data.objects.remove(ob, do_unlink=True)
                if me and me.users == 0:
                    bpy.data.meshes.remove(me, do_unlink=True)

        if icon_spec and lod0_obj and not only_stove:
            icon_id, cam_off, tgt_luma = icon_spec
            manifest["icons"].append(render_icon(lod0_obj, icon_id, cam_off, target_luma_srgb=tgt_luma))

        if only_stove and lod0_obj:
            kept_lod0[name] = lod0_obj
        elif lod0_obj:
            me = lod0_obj.data
            bpy.data.objects.remove(lod0_obj, do_unlink=True)
            if me and me.users == 0:
                bpy.data.meshes.remove(me, do_unlink=True)

        manifest["assets"][name] = {
            "lods": lod_entries,
            "slots": slot_names,
            "colliders": colliders,
            "bounds_cm": bounds_cm,
        }
        print(f"[COOK_PROP] {name} size={bounds_cm['size']} tris={[e['tris'] for e in lod_entries]} slots={len(slot_names)}")

    man_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    if only_stove and len(kept_lod0) >= 4 and "--no-qa" not in sys.argv:
        render_stove_controls_qa(mats, kept_lod0)
    print(f"COOK_PROPS_AUTHOR_DONE: assets={len(manifest['assets'])} icons={len(manifest['icons'])} manifest={man_path}")


if __name__ == "__main__":
    main()
