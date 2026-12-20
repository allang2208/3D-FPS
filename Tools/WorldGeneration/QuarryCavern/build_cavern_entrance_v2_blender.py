"""Blender 5.1 AAA Hero Architecture & Prop Kit Builder for White Cliffs Quarry Cavern Entrance V2.

Replaces the legacy Cavern Entrance exterior portal, boxy minecart, crude tripod brazier,
blinding lantern orb, and dry warehouse props with cohesive 2026-12 flagship AAA craftsmanship
aligned with QuarryCamp R6, QuarryCavern R10, IronMine R8 & VillageDivisionUpgrade-R1:
  1. SM_CAV_ExtAdit_V2:
       - Hand-chiseled irregular ashlar 13-voussoir stone portal arch + carved keystone w/ iron hoist ring
       - Stepped battering stone wing-buttresses (-110 cm buried foundation skirts -> 0.0 cm float!)
       - Heavy mortised dark-oak portal bents + pitched timber/iron-strapped rain drip hood
       - Recessed craggy dark karst throat + spiked forged-iron portcullis (226 cm clear headroom)
         + forged ceiling pulley sheaves + hand-cranked spoked iron winch drum on right jamb
       - Ornate S-scroll wrought-iron gooseneck lantern brackets ((+74, +-198, 250))
       - TERRAIN-CONFORMED curving narrow-gauge I-profile steel mine rails + 22 oak crossties +
         bolted rail tie-plates + heavy oak-and-iron Rail Bumper Stop sampled 1:1 from R60 region.i16!
       - Hand-crafted weathered oak expedition signpost w/ pitched rain cap & buried stone plinth.
  2. SM_CAV_ExtMineCart_V2:
       - Parked wheels-on-rails (exact +-48 cm gauge!) on the curved siding spur with oak wheel chocks!
       - 20-seg flanged 6-spoke cast-iron rail wheels, forged axles, pillow-blocks & side hand-brake lever
       - Bolted oak underframe, curved steel bumper plates, drawbar hooks & draped coupling chain links
       - 5-tier flared beveled oak plank hopper, rolled steel top collar, 4 riveted vertical iron ribs
         (48 dome rivets), hinged front dump-chute gate w/ latch bar, curved rear push-handlebar
       - 42 multi-faceted angular fractured limestone & dark iron-vein ore chunks heaped inside!
  3. SM_CAV_ExtBrazier_V2:
       - Hand-chiseled octagonal cut-stone hearth pedestal (-45 cm buried skirt -> rock-solid on slope!)
       - 4 sweeping forged S-scroll iron buttress legs + bolted anchor plates + solid dished ash pan
       - 16-rib flared hammered-iron fire basket w/ riveted upper/lower hoops & twin drop-ring handles
       - Glowing sculpted charcoal/ember bed + 5 charred split oak logs (paired w/ NS_CampfireTorchFire!)
  4. SM_CAV_ExtLantern_V2:
       - 6-sided wrought-iron storm lantern cage w/ hanging bail ring hooking directly onto bracket tip
       - Stepped pyramidal vented chimney hood, 6 iron corner mullions, wire guard rings, oil bowl
       - Inner faceted amber glass core (bound to non-blinding EyeAdaptationInverse M_CAV_ExtLanternGlass!)
  5. SM_CAV_ExtSupplyBay_V2:
       - Grounded stone-sleeper & heavy oak duckboard staging pallet (-40 cm buried foundation!)
       - 2 bilged 20-seg oak staves provision barrels w/ 4 riveted forged-iron hoops & resting oil can
       - 2 stacked iron-cornered timber ore/powder crates w/ rope carry handles
       - 3 organic slumped/cinched burlap ore sacks w/ braided hemp neck ties
       - Leaning forged miner's pickaxe, iron crowbar, wooden iron-bound bucket & coiled hemp rope!

Run:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python \
      D:/FPS3D/FPSGAME/Tools/WorldGeneration/QuarryCavern/build_cavern_entrance_v2_blender.py
"""
from __future__ import annotations

import json
import math
import random
import struct
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

TOOLS_FV = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage")
PROPS_LIB = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageStable/PropsR43")
CAV_TOOLS = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/QuarryCavern")
sys.path.insert(0, str(PROPS_LIB))
sys.path.insert(0, str(TOOLS_FV))
sys.path.insert(0, str(CAV_TOOLS))

import props_geom as pg
import build_quarry_camp_arch as q_arch

OUT_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/EntranceV2/FBX")
R60_TER_I16 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryFloorUpgrade-R60/Terrain/region.i16")

QUARRY_CX_CM = -48400.0
QUARRY_CY_CM = 29000.0
QUARRY_CZ_CM = 1358.3344383239746
ENTRANCE_LOCAL_XY = (-1025.0, 1680.0)

pg.UV_SCALES_M.update({
    "Footing":      1.25,
    "Stone":        1.20,
    "LimeStone":    1.25,
    "FreshLime":    1.15,
    "WeatheredBed": 1.40,
    "CliffRock":    2.00,
    "CavBedrock":   1.55,
    "CavFloor":     1.30,
    "RailBallast":  1.15,
    "CavOre":       0.95,
    "Abyss":        2.00,
    "Ember":        0.55,
    "LanternGlass": 0.50,
    "DarkWood":     1.00,
    "Oak":          0.95,
    "OiledOak":     0.95,
    "Sawn":         0.95,
    "Endgrain":     0.24,
    "ScaleIron":    0.80,
    "Iron":         0.80,
    "Steel":        0.80,
    "Brass":        0.75,
    "Rope":         0.45,
    "Burlap":       0.75,
    # VillageDivisionV2 2K AAA PBR slots (+0.00 MB VRAM, BVHTree Vertex AO/Curv/Mud!)
    "ForgedIronAAA": 0.62,
    "WornSteelAAA":  0.62,
    "HewnOakAAA":    1.05,
    "DarkOakAAA":    1.05,
    "CanvasTarpAAA": 0.95,
    "RopeHempAAA":   0.26,
    "LimestoneAAA":  0.90,
})
pg.PREVIEW_COLORS.update({
    "Footing":      (0.34, 0.32, 0.28),
    "Stone":        (0.45, 0.42, 0.37),
    "LimeStone":    (0.62, 0.58, 0.50),
    "FreshLime":    (0.70, 0.66, 0.57),
    "WeatheredBed": (0.48, 0.45, 0.39),
    "CliffRock":    (0.44, 0.42, 0.38),
    "CavBedrock":   (0.18, 0.18, 0.19),
    "CavFloor":     (0.24, 0.22, 0.19),
    "RailBallast":  (0.38, 0.34, 0.27),
    "CavOre":       (0.16, 0.17, 0.20),
    "Abyss":        (0.01, 0.01, 0.01),
    "Ember":        (0.95, 0.32, 0.05),
    "LanternGlass": (1.00, 0.72, 0.30),
    "Burlap":       (0.42, 0.36, 0.27),
    "ForgedIronAAA": (0.11, 0.11, 0.12),
    "WornSteelAAA":  (0.34, 0.35, 0.37),
    "HewnOakAAA":    (0.36, 0.29, 0.22),
    "DarkOakAAA":    (0.22, 0.17, 0.13),
    "CanvasTarpAAA": (0.34, 0.35, 0.28),
    "RopeHempAAA":   (0.56, 0.47, 0.33),
    "LimestoneAAA":  (0.52, 0.49, 0.44),
})


def bake_vdv2_aaa_vcol(obj, ground_mud_height_cm=28.0, is_wall_mounted=False):
    """Exact BVHTree 24-ray AO (R) + Convex Edge Curvature (G) + 0..28cm Ground Mud (B) for M_VDV2_AAA_Surface!"""
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    bvh = BVHTree.FromBMesh(bm, epsilon=0.001)
    golden = math.pi * (3.0 - math.sqrt(5.0))
    n_rays = 24
    hemi_dirs = []
    for i in range(n_rays):
        z = 0.08 + 0.90 * ((i + 0.5) / n_rays)
        r = math.sqrt(max(0.0, 1.0 - z * z))
        th = golden * i
        hemi_dirs.append((r * math.cos(th), r * math.sin(th), z))

    vert_rgba = {}
    mud_span = max(12.0, float(ground_mud_height_cm))
    for v in bm.verts:
        vn = v.normal
        vn = vn.normalized() if vn.length_squared > 1e-6 else Vector((0.0, 0.0, 1.0))
        up = Vector((0.0, 0.0, 1.0)) if abs(vn.z) < 0.92 else Vector((1.0, 0.0, 0.0))
        t1 = up.cross(vn).normalized()
        t2 = vn.cross(t1).normalized()
        origin = v.co + vn * 0.012

        occ = 0.0
        for hx, hy, hz in hemi_dirs:
            d = (t1 * hx + t2 * hy + vn * hz).normalized()
            hit = bvh.ray_cast(origin, d, 0.62)
            if hit[0] is not None:
                occ += (1.0 - hit[3] / 0.62) ** 0.80
            elif (not is_wall_mounted) and d.z < -0.05 and origin.z > 0.01:
                t_g = -origin.z / d.z
                if 0.0 < t_g < 0.50:
                    occ += (1.0 - t_g / 0.50) * 0.50
        ao = max(0.24, min(1.0, 1.0 - (occ / n_rays) * 1.04))

        curv_sum = 0.0
        n_nbr = 0
        for e in v.link_edges:
            ov = e.other_vert(v)
            dv = ov.co - v.co
            dl = dv.length
            if dl > 1e-5:
                curv_sum += max(0.0, -dv.dot(vn) / dl)
                n_nbr += 1
        curv = min(1.0, (curv_sum / max(1, n_nbr)) * 2.9)

        h_cm = v.co.z * 100.0
        if is_wall_mounted:
            mud_mask = 0.0
        else:
            mud_mask = max(0.0, min(1.0, 1.0 - (h_cm - 2.0) / mud_span)) if h_cm > -15.0 else 0.0

        vert_rgba[v.index] = (ao, curv, mud_mask, 1.0)

    bm.free()

    for attr in list(mesh.color_attributes):
        mesh.color_attributes.remove(attr)
    col_attr = mesh.color_attributes.new(name="Col", type="FLOAT_COLOR", domain="CORNER")
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index
            col_attr.data[li].color = vert_rgba[vi]


def finish_vdv2_aaa(b, out_dir: Path, lod_ratios=(1.0, 0.55, 0.28)):
    """Run pg.AssetBuilder.finish() using exact M_VDV2_AAA_Surface BVHTree vertex-color encoding!"""
    orig = pg.bake_weathering_vcol
    pg.bake_weathering_vcol = bake_vdv2_aaa_vcol
    try:
        return b.finish(out_dir, lod_ratios=lod_ratios)
    finally:
        pg.bake_weathering_vcol = orig


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def build_r60_terrain_sampler():
    """Exact bilinear-triangle sampler on QuarryFloorUpgrade-R60/Terrain/region.i16 (cm)."""
    heights = struct.unpack("<" + str(1025 * 1025) + "h", R60_TER_I16.read_bytes())

    def gz_world(x_cm: float, y_cm: float) -> float:
        gx = max(0.0, min(1024.0, x_cm * 0.01 + 624.0))
        gy = max(0.0, min(1024.0, y_cm * 0.01 + 320.0))
        i0 = max(0, min(1023, int(math.floor(gx))))
        j0 = max(0, min(1023, int(math.floor(gy))))
        i = i0 if (-252 <= (i0 - 624) < 252) else (i0 & ~1)
        j = j0 if (-252 <= (j0 - 320) < 612) else (j0 & ~1)
        k = min(1024, i + (1 if (-252 <= (i - 624) < 252) else 2))
        l = min(1024, j + (1 if (-252 <= (j - 320) < 612) else 2))
        uf = (gx - i) / max(1, k - i)
        vf = (gy - j) / max(1, l - j)
        a = heights[j * 1025 + i]
        d = heights[l * 1025 + k]
        if uf >= vf:
            return float(a * (1.0 - uf) + heights[j * 1025 + k] * (uf - vf) + d * vf)
        return float(a * (1.0 - vf) + heights[l * 1025 + i] * (vf - uf) + d * uf)

    def gz_local(lx_cm: float, ly_cm: float) -> float:
        return gz_world(QUARRY_CX_CM - ly_cm, QUARRY_CY_CM + lx_cm) - QUARRY_CZ_CM

    return gz_local


def add_faceted_rock(b: pg.AssetBuilder, name: str, center, radii, mat="CliffRock",
                     rot_deg=(0.0, 0.0, 0.0), seed_off: float = 0.0, subdiv: int = 3, gentle: bool = False):
    """Craggy fractured limestone/ore rock (gentle=True avoids spiky origami faces on cliff collars)."""
    rx, ry, rz = float(radii[0]), float(radii[1]), float(radii[2])
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    seed = 31.7 + seed_off + sum(ord(c) * (i + 1) for i, c in enumerate(name)) * 0.17
    for v in bm.verts:
        p = v.co
        if gentle:
            n1 = math.sin(p.x * 2.2 + p.y * 1.9 + seed) * math.cos(p.z * 2.6 - p.x * 1.5 + seed * 0.7)
            n2 = math.sin(p.x * 4.4 - p.z * 3.8 + p.y * 3.2 + seed * 1.3)
            strata = 1.0 - abs(math.sin(p.z * 2.8 + p.x * 0.9 + seed * 0.5)) * 0.10
            sc = (0.90 + 0.11 * n1 + 0.04 * n2) * strata
        else:
            n1 = math.sin(p.x * 3.6 + p.y * 2.9 + seed) * math.cos(p.z * 4.5 - p.x * 2.3 + seed * 0.7)
            n2 = math.sin(p.x * 7.2 - p.z * 6.1 + p.y * 5.3 + seed * 1.3)
            strata = 1.0 - abs(math.sin(p.z * 4.2 + p.x * 1.4 + seed * 0.5)) * 0.22
            sc = (0.84 + 0.19 * n1 + 0.07 * n2) * strata
        z_sq = 0.86 if p.z < -0.52 else 1.0
        v.co = Vector((p.x * rx * sc, p.y * ry * sc, p.z * rz * sc * z_sq))
    c_vec = Vector(center)
    rot_m = Euler((math.radians(rot_deg[0]), math.radians(rot_deg[1]), math.radians(rot_deg[2])), "XYZ").to_matrix()
    for v in bm.verts:
        p_cm = c_vec + (rot_m @ v.co)
        v.co = pg.cm(b.to_asset_cm((p_cm.x, p_cm.y, p_cm.z)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(b.mats[mat])
    b._bake_smooth(obj, 62.0 if gentle else 34.0)
    b._uv_box(obj, long_axis=0)
    b.parts.append(obj)
    return obj


def add_faceted_rock_box(b: pg.AssetBuilder, name: str, center, size, mat="CavBedrock",
                         amp_cm: float = 14.0, cuts: int = 3):
    sx, sy, sz = float(size[0]), float(size[1]), float(size[2])
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector((sx, sy, sz)), verts=bm.verts)
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=cuts, use_grid_fill=True)
    seed = sum(ord(c) * (i + 3) for i, c in enumerate(name)) * 0.19
    for v in bm.verts:
        p = v.co * 0.01
        dx = amp_cm * math.sin(p.y * 2.1 + p.z * 1.7 + seed)
        dy = amp_cm * math.cos(p.x * 2.3 - p.z * 1.9 + seed * 1.2)
        dz = amp_cm * 0.65 * math.sin(p.x * 1.8 + p.y * 2.4 + seed * 0.8)
        v.co += Vector((dx, dy, dz))
    c_vec = Vector(center)
    for v in bm.verts:
        p_cm = c_vec + v.co
        v.co = pg.cm(b.to_asset_cm((p_cm.x, p_cm.y, p_cm.z)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(b.mats[mat])
    b._bake_smooth(obj, 42.0)
    b._uv_box(obj, long_axis=0)
    b.parts.append(obj)
    return obj


# Exact curving rail centerline in Entrance-local cm (X = forward into yard, Y = south/left when facing portal!)
# Straight inside throat (-310 -> +105), then smooth sweeping curve onto south siding (+105 -> +455) where
# SM_CAV_ExtMineCart_V2 sits WHEELS-ON-RAILS at siding station s_cart!
def eval_rail_curve():
    pts = []
    # 1) Straight throat & threshold (-310 .. +70)
    for x in (-310.0, -230.0, -150.0, -70.0, 0.0, 70.0):
        pts.append((x, 0.0))
    # 2) Sweeping graded siding curve out onto south flank (+70, 0) -> (+445, +285)
    # Keeps center portal apron Y in [-150..+120] 100% open & parks cart cleanly near (+335, +205)!
    n_arc = 14
    p0 = (70.0, 0.0)
    p1 = (190.0, 18.0)
    p2 = (305.0, 165.0)
    p3 = (445.0, 285.0)
    for i in range(1, n_arc + 1):
        t = i / float(n_arc)
        mt = 1.0 - t
        x = mt**3 * p0[0] + 3 * mt**2 * t * p1[0] + 3 * mt * t**2 * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt**2 * t * p1[1] + 3 * mt * t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def compute_cart_parking_pose(gz_local, ez: float):
    """Compute exact 3D rail-locked parking pose (roll=0.0, cleanly 40 cm clear of rail bumper stop!)
    so SM_CAV_ExtMineCart_V2's 4 flanged wheels lock 0.0 mm onto both steel rails!"""
    ex, ey = ENTRANCE_LOCAL_XY
    pts = eval_rail_curve()
    idx = 13
    p_prev = pts[idx - 1]
    p_cur = pts[idx]
    p_next = pts[idx + 1]
    tx = p_next[0] - p_prev[0]
    ty = p_next[1] - p_prev[1]
    tl = math.hypot(tx, ty)
    tx, ty = tx / tl, ty / tl
    yaw_deg = math.degrees(math.atan2(ty, tx))

    def center_rail_top_z(rx, ry):
        if rx <= 20.0:
            return 10.5
        t_b = max(0.0, min(1.0, (rx - 20.0) / 80.0))
        g_rel = gz_local(ex + rx, ey + ry) - ez
        return (1.0 - t_b) * 10.5 + t_b * (g_rel + 10.5)

    z_fwd = center_rail_top_z(p_cur[0] + tx * 46.0, p_cur[1] + ty * 46.0)
    z_aft = center_rail_top_z(p_cur[0] - tx * 46.0, p_cur[1] - ty * 46.0)
    z_mid = 0.5 * (z_fwd + z_aft)
    # In UE Rotator(pitch, yaw, roll): +pitch tilts +X UP!
    pitch_deg = math.degrees(math.atan2(z_fwd - z_aft, 92.0))
    return {
        "rx": round(p_cur[0], 2),
        "ry": round(p_cur[1], 2),
        "rz_rail_top": round(z_mid, 2),
        "yaw_deg": round(yaw_deg, 2),
        "pitch_deg": round(pitch_deg, 2),
        "roll_deg": 0.0,
    }


# =============================================================================
# 1) SM_CAV_ExtAdit_V2 — Monumental Stone/Timber Portal + Winch + Conformed Rails
# =============================================================================
def build_ext_adit_v2(out_dir: Path, gz_local, ez: float):
    b = pg.AssetBuilder("SM_CAV_ExtAdit_V2", seed=86101, ground_mud_cm=105.0)
    ex, ey = ENTRANCE_LOCAL_XY

    # 1) Recessed smooth-stratified White Cliffs rock brow collar tucked neatly behind stone arch (ZERO spiky origami faces!)
    brow_rocks = [
        ("ADV2_CliffL1",   (-155.0, -305.0,  90.0), (165.0, 130.0, 165.0), "CliffRock", (  4, -6,  10), 1.1),
        ("ADV2_CliffL2",   (-175.0, -315.0, 265.0), (175.0, 135.0, 150.0), "CliffRock", ( -6,  5, -12), 2.2),
        ("ADV2_CliffL3",   (-185.0, -235.0, 420.0), (185.0, 160.0, 125.0), "CliffRock", (  6, 10,  16), 3.3),
        ("ADV2_CliffR1",   (-155.0, +305.0,  90.0), (165.0, 130.0, 165.0), "CliffRock", ( -4,  6, -10), 4.4),
        ("ADV2_CliffR2",   (-175.0, +315.0, 265.0), (175.0, 135.0, 150.0), "CliffRock", (  6, -5,  12), 5.5),
        ("ADV2_CliffR3",   (-185.0, +235.0, 420.0), (185.0, 160.0, 125.0), "CliffRock", ( -6, 10, -16), 6.6),
        ("ADV2_CliffTopC", (-175.0,    0.0, 468.0), (200.0, 265.0, 120.0), "CliffRock", (  4, 12,   4), 7.7),
        ("ADV2_CliffTopB", (-265.0,    0.0, 485.0), (205.0, 340.0, 130.0), "CliffRock", ( -5,  6, -10), 8.8),
        ("ADV2_CliffBaseL",( -85.0, -295.0, -40.0), (125.0, 115.0,  98.0), "CliffRock", (  3,  4,  18), 9.1),
        ("ADV2_CliffBaseR",( -85.0, +300.0, -40.0), (125.0, 120.0,  98.0), "CliffRock", ( -3,  4, -20), 9.9),
    ]
    for rname, pos, rad, mat, rot, so in brow_rocks:
        add_faceted_rock(b, rname, pos, rad, mat=mat, rot_deg=rot, seed_off=so, subdiv=3, gentle=True)

    # 2) Hand-Chiseled Dressed-Stone Portal Arch (13 irregular ashlar voussoirs + oversized keystone w/ iron ring!)
    # Deeply buried foundation skirts (-110 cm Z) so ZERO stone block floats on quarry slopes!
    clear_w, clear_h, depth_cm = 368.0, 332.0, 118.0
    half_w = clear_w * 0.5
    spring_z = clear_h - 84.0
    n_courses = 5
    ch = spring_z / n_courses

    for side, sgn in (("L", -1.0), ("R", 1.0)):
        # Deeply buried stepped foundation footing (-110 .. +28 cm)
        q_arch.add_ashlar_block(
            b, f"ADV2_Footing_{side}", (+18.0, sgn * (half_w + 36.0), -41.0), (depth_cm + 26.0, 82.0, 138.0),
            mat="Footing", bevel_cm=1.6, chip_amp_cm=1.3,
        )
        # 5 alternating hand-chiseled quoined jamb courses
        for ci in range(n_courses):
            bw = 58.0 if (ci % 2 == 0) else 72.0
            bd = depth_cm + (10.0 if (ci % 2 == 0) else 2.0)
            q_arch.add_ashlar_block(
                b, f"ADV2_Quoin_{side}_{ci}",
                (+18.0, sgn * (half_w + bw * 0.5 - 2.0), (ci + 0.5) * ch),
                (bd, bw, ch - 2.0),
                mat="Stone" if (ci % 2 == 0) else "LimeStone",
                bevel_cm=1.5, chip_amp_cm=1.1,
            )
        # Molded stepped springer impost block
        q_arch.add_ashlar_block(
            b, f"ADV2_Impost_{side}", (+20.0, sgn * (half_w + 36.0), spring_z + 11.0), (depth_cm + 24.0, 80.0, 24.0),
            mat="FreshLime", bevel_cm=1.4, chip_amp_cm=0.9,
        )
        # Stepped battering stone wing buttresses flanking outer jambs (grounding portal organically into cliff!)
        for bi, (by_off, bh, bd_w) in enumerate(((108.0, 185.0, 96.0), (168.0, 118.0, 84.0))):
            q_arch.add_ashlar_block(
                b, f"ADV2_WingButt_{side}_{bi}",
                (+14.0 + bi * 14.0, sgn * (half_w + by_off), -45.0 + (bh + 45.0) * 0.5),
                (bd_w, 64.0, bh + 45.0),
                mat="Footing" if bi == 1 else "WeatheredBed",
                rot_deg=(0.0, 0.0, sgn * (-6.0 - bi * 5.0)),
                bevel_cm=1.6, chip_amp_cm=1.4,
            )
            # Sloped weathered coping cap on each wing buttress
            q_arch.add_ashlar_block(
                b, f"ADV2_WingCap_{side}_{bi}",
                (+16.0 + bi * 14.0, sgn * (half_w + by_off), bh + 6.0),
                (bd_w + 10.0, 72.0, 16.0),
                mat="Stone", rot_deg=(sgn * 14.0, 6.0, sgn * (-6.0 - bi * 5.0)),
                bevel_cm=1.2, chip_amp_cm=0.8,
            )

    # 13 Hand-Chiseled Elliptical Voussoirs + Carved Oversized Keystone + Forged Hoist Ring!
    rx_a = half_w + 27.0
    rz_a = (clear_h - spring_z) + 30.0
    n_vous = 13
    mid_v = n_vous // 2
    for vi in range(n_vous):
        frac = (vi + 0.5) / n_vous
        ang = math.pi * (1.0 - frac)
        vy = rx_a * math.cos(ang)
        vz = spring_z + rz_a * math.sin(ang)
        ty = -rx_a * math.sin(ang)
        tz = rz_a * math.cos(ang)
        roll_deg = math.degrees(math.atan2(tz, ty))
        is_key = (vi == mid_v)
        vw = 52.0 if is_key else 43.0
        vh = 70.0 if is_key else 52.0
        vd = (depth_cm + 28.0) if is_key else (depth_cm + 12.0)
        q_arch.add_ashlar_block(
            b, f"ADV2_Voussoir_{vi}",
            (+18.0 + (4.0 if is_key else 0.0), vy, vz + (8.0 if is_key else 0.0)),
            (vd, vw, vh),
            mat="FreshLime" if (is_key or vi % 2 == 0) else "Stone",
            rot_deg=(roll_deg, 0.0, 0.0),
            bevel_cm=1.6, chip_amp_cm=1.0,
        )
    # Forged-iron keystone medallion plate & hanging iron mooring ring
    b.block("ADV2_KeyPlate", (+88.0, 0.0, spring_z + rz_a + 6.0), (4.0, 22.0, 26.0), mat="ScaleIron", bevel_cm=0.4, segments=1)
    b.ring_torus("ADV2_KeyRing", (+93.0, 0.0, spring_z + rz_a - 2.0), 7.5, 1.5, mat="Iron", axis="X", major_segs=16, minor_segs=8)
    for kz in (-8.0, 8.0):
        for ky in (-7.0, 7.0):
            b.bolt((+90.5, ky, spring_z + rz_a + 6.0 + kz), axis="X", radius_cm=1.3, height_cm=1.0, mat="Iron")

    # 3) Recessed Sculpted Dark Karst Throat + Abyss Back Seal
    add_faceted_rock_box(b, "ADV2_ThroatL",    (-195.0, -218.0, 185.0), (340.0,  84.0, 410.0), mat="CavBedrock", amp_cm=15.0, cuts=3)
    add_faceted_rock_box(b, "ADV2_ThroatR",    (-195.0, +218.0, 185.0), (340.0,  84.0, 410.0), mat="CavBedrock", amp_cm=15.0, cuts=3)
    add_faceted_rock_box(b, "ADV2_ThroatRoof", (-195.0,    0.0, 372.0), (350.0, 480.0,  88.0), mat="CavBedrock", amp_cm=17.0, cuts=3)
    b.block("ADV2_ThroatFloor", (-170.0, 0.0, -28.0), (380.0, 404.0, 50.0), mat="CavFloor", bevel_cm=0.0, segments=1)
    b.block("ADV2_AbyssBack",   (-348.0, 0.0, 175.0), ( 14.0, 424.0, 395.0), mat="Abyss", bevel_cm=0.0, segments=1)

    # 4) Doubled Heavy Mortised Weathered-Oak Portal Bents + Pitched Plank Drip Canopy + Overhead Lagging
    for bname, bx_pos, post_sz, cw, ch_b, with_plinth in (
        ("ADV2_FrontBent",  +34.0, 30.0, 316.0, 298.0, True),
        ("ADV2_InnerBent", -118.0, 28.0, 310.0, 292.0, False),
    ):
        half_y = cw * 0.5 + post_sz * 0.5
        plinth_h = 30.0 if with_plinth else 0.0
        for side, sgn in (("L", -1.0), ("R", 1.0)):
            if with_plinth:
                q_arch.add_ashlar_block(
                    b, f"{bname}_Plinth_{side}", (bx_pos, sgn * half_y, -35.0 + (plinth_h + 35.0) * 0.5),
                    (post_sz + 16.0, post_sz + 16.0, plinth_h + 35.0),
                    mat="Footing", bevel_cm=1.4, chip_amp_cm=0.9,
                )
            ph = ch_b - plinth_h
            b.plank(f"{bname}_Post_{side}", (bx_pos, sgn * half_y, plinth_h + ph * 0.5), (post_sz, post_sz, ph), mat="DarkWood", wear=0.14, endgrain=True)
            # Bolted iron base shoe & upper collar strap
            b.block(f"{bname}_Shoe_{side}", (bx_pos, sgn * half_y, plinth_h + 12.0), (post_sz + 3.8, post_sz + 3.8, 16.0), mat="ScaleIron", bevel_cm=0.35, segments=1)
            b.block(f"{bname}_Collar_{side}", (bx_pos, sgn * half_y, ch_b - 14.0), (post_sz + 3.8, post_sz + 3.8, 10.5), mat="ScaleIron", bevel_cm=0.3, segments=1)
            for bxs in (-1.0, 1.0):
                b.bolt((bx_pos + bxs * (post_sz * 0.5 + 2.0), sgn * half_y, plinth_h + 12.0), axis="X", radius_cm=1.4, height_cm=1.0, mat="Iron")
                b.bolt((bx_pos + bxs * (post_sz * 0.5 + 2.0), sgn * half_y, ch_b - 14.0), axis="X", radius_cm=1.4, height_cm=1.0, mat="Iron")
            # Heavy diagonal mortised knee brace
            b.beam(
                f"{bname}_Brace_{side}",
                (bx_pos, sgn * (half_y - post_sz * 0.35), ch_b - 72.0),
                (bx_pos, sgn * (half_y - 72.0), ch_b + 2.0),
                18.0, 16.0, mat="Oak", wear=0.10, endgrain=True,
            )
        # Crown cap timber + forged splice plates
        cap_len = cw + post_sz * 2.0 + 46.0
        b.plank(f"{bname}_Cap", (bx_pos, 0.0, ch_b + post_sz * 0.5), (post_sz + 4.0, cap_len, post_sz), mat="DarkWood", wear=0.15, endgrain=True)
        for side, sgn in (("L", -1.0), ("R", 1.0)):
            b.block(f"{bname}_CapPlate_{side}", (bx_pos, sgn * (half_y - 4.0), ch_b + post_sz * 0.5), (post_sz + 7.2, 24.0, post_sz + 3.4), mat="ScaleIron", bevel_cm=0.3, segments=1)
            for bxs in (-1.0, 1.0):
                b.bolt((bx_pos + bxs * (post_sz * 0.5 + 3.8), sgn * (half_y - 4.0), ch_b + post_sz * 0.5), axis="X", radius_cm=1.5, height_cm=1.1, mat="Iron")

    # Overhead peeled round timber lagging poles + weathered plank drip canopy hood shedding rain off threshold!
    for li, ly in enumerate((-142, -106, -70, -35, 0, 35, 70, 106, 142)):
        r_pole = 8.4 * (0.93 + 0.14 * ((li * 29) % 10) / 10.0)
        b.lathe(
            f"ADV2_LagPole_{li}", (-32.0, float(ly), 332.0),
            [(-118.0, r_pole * 0.95), (-40.0, r_pole * 1.03), (40.0, r_pole * 0.98), (118.0, r_pole * 0.94)],
            mat="Oak" if (li % 2 == 0) else "DarkWood", axis="X", sides=10, cap_mat="Endgrain",
        )
    # Side timber cribbing planks inside throat
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        for zi in range(5):
            b.plank(f"ADV2_SideLag_{side}_{zi}", (-42.0, sgn * 176.0, 44.0 + zi * 54.0), (172.0, 8.5, 40.0), mat="DarkWood", wear=0.11, endgrain=True)

    # Cantilevered pitched oak rain-drip hood above portal lintel (+55 .. +132 cm, Z = 328 -> 304 cm)
    for bi, by in enumerate((-158.0, -54.0, +54.0, +158.0)):
        b.beam(f"ADV2_CanopyRafter_{bi}", (+48.0, by, 326.0), (+134.0, by, 302.0), 12.0, 14.0, mat="DarkWood", wear=0.08, endgrain=True)
        b.beam(f"ADV2_CanopyCorbel_{bi}", (+50.0, by, 286.0), (+116.0, by, 308.0), 10.0, 11.0, mat="Oak", wear=0.08, endgrain=True)
    # 5 overlapping weathered drip-hood planks + iron fascia straps
    for pi in range(5):
        frac = pi / 4.0
        px = 56.0 + frac * 76.0
        pz = 334.0 - frac * 22.0 + (pi % 2) * 1.2
        b.plank(f"ADV2_CanopyBoard_{pi}", (px, 0.0, pz), (22.0, 408.0, 4.6), mat="DarkWood" if (pi % 2 == 0) else "Oak", rot_deg=(0.0, 15.5, 0.0), wear=0.12, endgrain=True)
    b.block("ADV2_CanopyIronEdge", (+138.0, 0.0, 307.0), (4.5, 412.0, 7.5), mat="ScaleIron", rot_deg=(0.0, 15.5, 0.0), bevel_cm=0.25, segments=1)
    for ry in (-160.0, -80.0, 0.0, +80.0, +160.0):
        b.bolt((+140.5, ry, 306.5), axis="X", radius_cm=1.3, height_cm=0.9, mat="Iron")

    # 5) Heavy Forged-Iron Spiked Portcullis (clear headroom 226 cm) + Pulley Sheaves + Hand-Cranked Side Winch!
    gate_bot, gate_top = 226.0, 308.0
    b.block("ADV2_GateBeamBot", (-44.0, 0.0, gate_bot), (11.5, 328.0, 12.0), mat="ScaleIron", bevel_cm=0.4, segments=1)
    b.block("ADV2_GateBeamMid", (-44.0, 0.0, (gate_bot + gate_top) * 0.5), (9.0, 328.0, 9.5), mat="ScaleIron", bevel_cm=0.3, segments=1)
    b.block("ADV2_GateBeamTop", (-44.0, 0.0, gate_top - 4.0), (9.5, 328.0, 9.5), mat="ScaleIron", bevel_cm=0.3, segments=1)
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        b.block(f"ADV2_Guide_{side}", (-44.0, sgn * 166.0, 156.0), (15.0, 11.0, 308.0), mat="ScaleIron", bevel_cm=0.35, segments=1)
        # Hoist chain links ascending to forged ceiling pulley sheave
        for li in range(9):
            lz = gate_bot + 10.0 + li * 10.0
            b.ring_torus(
                f"ADV2_HoistLink_{side}_{li}", (-44.0, sgn * 116.0, lz),
                3.2, 0.95, mat="Iron", axis="X" if (li % 2 == 0) else "Y", major_segs=10, minor_segs=6,
            )
        # Overhead forged iron pulley sheave wheel
        b.lathe(f"ADV2_Pulley_{side}", (-44.0, sgn * 116.0, 318.0), [(-3.5, 11.0), (+3.5, 11.0)], mat="ScaleIron", axis="X", sides=14)
    for bi in range(11):
        by = -145.0 + bi * 29.0
        b.block(f"ADV2_GateBar_{bi}", (-44.0, by, (gate_bot + gate_top) * 0.5 - 3.0), (6.0, 6.0, (gate_top - gate_bot) + 16.0), mat="ScaleIron", bevel_cm=0.25, segments=1)
        b.lathe(f"ADV2_GateSpike_{bi}", (-44.0, by, gate_bot - 18.0), [(0.0, 0.25), (13.0, 3.6), (18.0, 3.6)], mat="Iron", axis="Z", sides=6)
        b.bolt((-37.5, by, gate_bot), axis="X", radius_cm=1.3, height_cm=0.9, mat="Iron")
        b.bolt((-37.5, by, (gate_bot + gate_top) * 0.5), axis="X", radius_cm=1.2, height_cm=0.8, mat="Iron")

    # Forged-iron wall-mounted Portcullis Hand-Winch Drum & Spoked Crank on North/Right inner jamb (+68, -196, 128)!
    b.push_xform((+68.0, -196.0, 128.0), (0.0, 0.0, 0.0))
    b.block("ADV2_WinchBack", (-4.0, 0.0, 0.0), (4.5, 32.0, 44.0), mat="ScaleIron", bevel_cm=0.35, segments=1)
    for sy in (-12.0, +12.0):
        b.block(f"ADV2_WinchArm_{int(sy+20)}", (+10.0, sy, 0.0), (26.0, 4.0, 12.0), mat="ScaleIron", bevel_cm=0.25, segments=1)
    b.lathe("ADV2_WinchDrum", (+18.0, 0.0, 0.0), [(-11.0, 9.5), (+11.0, 9.5)], mat="DarkWood", axis="Y", sides=14)
    for ri in range(5):
        b.ring_torus(f"ADV2_WinchCoil_{ri}", (+18.0, -8.0 + ri * 4.0, 0.0), 10.6, 1.35, mat="Rope", axis="Y", major_segs=14, minor_segs=6)
    b.lathe("ADV2_WinchRatchet", (+18.0, -14.0, 0.0), [(-1.8, 13.5), (+1.8, 13.5)], mat="Iron", axis="Y", sides=14)
    b.beam("ADV2_WinchCrankArm", (+18.0, +16.0, 0.0), (+18.0, +16.0, +24.0), 3.2, 3.2, mat="Iron")
    b.lathe("ADV2_WinchHandle", (+18.0, +25.0, +24.0), [(-9.0, 2.2), (+9.0, 2.2)], mat="Oak", axis="Y", sides=10)
    b.pop_xform()

    # 6) Ornate Forged Wrought-Iron S-Scroll Gooseneck Lantern Brackets (hook rings EXACTLY at (+74, +-198, 250)!)
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        b.push_xform((+44.0, sgn * 198.0, 248.0), (0.0, 0.0, 0.0))
        b.block(f"ADV2_LPlate_{side}", (2.5, 0.0, 0.0), (4.2, 13.0, 34.0), mat="ScaleIron", bevel_cm=0.3, segments=1)
        for bz in (-12.0, 0.0, +12.0):
            b.bolt((5.0, 0.0, bz), axis="X", radius_cm=1.3, height_cm=1.0, mat="Iron")
        b.block(f"ADV2_LArm_{side}", (18.5, 0.0, +9.0), (36.0, 4.2, 4.8), mat="ScaleIron", bevel_cm=0.25, segments=1)
        b.block(f"ADV2_LFinial_{side}", (37.5, 0.0, +9.5), (5.5, 4.0, 8.5), mat="Iron", bevel_cm=0.35, segments=1)
        brace_pts = pg.sample_beziers((4.0, 0.0, -13.0), [((14.0, 0.0, -11.0), (22.0, 0.0, +4.0), (31.0, 0.0, +8.0))], steps_per_seg=10)
        b.tube(f"ADV2_LScroll_{side}", brace_pts, radius_cm=1.7, mat="ScaleIron", sides=8)
        volute_pts = pg.sample_beziers((12.0, 0.0, +6.5), [((15.0, 0.0, -2.0), (9.0, 0.0, -5.0), (11.5, 0.0, +1.0))], steps_per_seg=8)
        b.tube(f"ADV2_LVolute_{side}", volute_pts, radius_cm=1.2, mat="Iron", sides=8)
        b.ring_torus(f"ADV2_LHook_{side}", (30.0, 0.0, +2.0), 3.8, 0.95, mat="Iron", axis="Y", major_segs=14, minor_segs=6)
        b.pop_xform()

    # 7) TERRAIN-CONFORMED Curving Narrow-Gauge Steel Mine Rails + 22 Oak Crossties + Heavy Bumper Stop!
    rail_pts = eval_rail_curve()

    def rail_base_z(rx, ry):
        if rx <= 20.0:
            return 0.0
        t_b = max(0.0, min(1.0, (rx - 20.0) / 80.0))
        g_rel = gz_local(ex + rx, ey + ry) - ez
        return t_b * (g_rel - 1.0)

    # Dense resampled polyline along the rail curve for silky-smooth flanged I-profile rails & oak sleepers!
    cum = [0.0]
    for i in range(len(rail_pts) - 1):
        cum.append(cum[-1] + math.hypot(rail_pts[i + 1][0] - rail_pts[i][0], rail_pts[i + 1][1] - rail_pts[i][1]))
    total_rail_len = cum[-1]

    def sample_curve(s_cm: float):
        s_cl = max(0.0, min(total_rail_len, s_cm))
        for i in range(len(cum) - 1):
            if cum[i] <= s_cl <= cum[i + 1]:
                t = (s_cl - cum[i]) / max(1e-6, cum[i + 1] - cum[i])
                x = rail_pts[i][0] + t * (rail_pts[i + 1][0] - rail_pts[i][0])
                y = rail_pts[i][1] + t * (rail_pts[i + 1][1] - rail_pts[i][1])
                dx = rail_pts[i + 1][0] - rail_pts[i][0]
                dy = rail_pts[i + 1][1] - rail_pts[i][1]
                dl = max(1e-6, math.hypot(dx, dy))
                return x, y, dx / dl, dy / dl
        return rail_pts[-1][0], rail_pts[-1][1], 1.0, 0.0

    # Transversely-level dark creosote-soaked oak crossties buried deeply (-18.8 cm underside, +5.25 cm top under tie-plates!)
    # Directly embedded into real porous quarry soil (M_QuarryWorkGround) -> ZERO synthetic ballast polygon ribbon or slope gaps!
    n_ties = int(total_rail_len / 44.0) + 1
    for ti in range(n_ties):
        s_pos = min(total_rail_len - 12.0, ti * 44.0 + 10.0)
        rx, ry, tx, ty = sample_curve(s_pos)
        nx, ny = -ty, tx
        yaw_d = math.degrees(math.atan2(ty, tx))
        z_c = rail_base_z(rx, ry)
        b.plank(
            f"ADV2_Tie_{ti}", (rx, ry, z_c - 6.75), (17.0, 142.0, 24.0),
            mat="DarkWood", rot_deg=(0.0, 0.0, yaw_d), wear=0.14, endgrain=True,
        )
        # Twin forged iron rail tie-plates & rail spikes at gauge +-48 cm!
        for sgn in (-1.0, 1.0):
            px = rx + nx * (sgn * 48.0)
            py = ry + ny * (sgn * 48.0)
            b.block(f"ADV2_TiePlate_{ti}_{int(sgn+2)}", (px, py, z_c + 5.6), (14.5, 11.5, 1.8), mat="ScaleIron", rot_deg=(0.0, 0.0, yaw_d), bevel_cm=0.15, segments=1)
            for sp_off in (-4.0, +4.0):
                b.bolt((px + nx * sp_off, py + ny * sp_off, z_c + 6.8), axis="Z", radius_cm=1.0, height_cm=1.2, mat="Iron")

    # Continuous flanged I-profile steel rails (left & right gauge +-48 cm, top at z_c + 10.5 cm -> matches cart_pose 1:1!)
    n_rseg = 24
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        for si in range(n_rseg):
            s0 = (si / float(n_rseg)) * total_rail_len
            s1 = ((si + 1) / float(n_rseg)) * total_rail_len
            x0, y0, tx0, ty0 = sample_curve(s0)
            x1, y1, tx1, ty1 = sample_curve(s1)
            p0x, p0y = x0 - ty0 * (sgn * 48.0), y0 + tx0 * (sgn * 48.0)
            p1x, p1y = x1 - ty1 * (sgn * 48.0), y1 + tx1 * (sgn * 48.0)
            z0 = rail_base_z(x0, y0)
            z1 = rail_base_z(x1, y1)
            b.beam(f"ADV2_RailFoot_{side}_{si}", (p0x, p0y, z0 + 6.4), (p1x, p1y, z1 + 6.4), 7.4, 2.0, mat="ScaleIron", wear=0.0, endgrain=False)
            b.beam(f"ADV2_RailHead_{side}_{si}", (p0x, p0y, z0 + 9.2), (p1x, p1y, z1 + 9.2), 4.4, 4.0, mat="Steel", wear=0.0, endgrain=False)

    # Heavy Bolted Oak-and-Iron Rail Bumper Stop at end of curved siding (s = total_rail_len - 18 cm)!
    bx_e, by_e, txe, tye = sample_curve(total_rail_len - 16.0)
    ze = rail_base_z(bx_e, by_e)
    yaw_e = math.degrees(math.atan2(tye, txe))
    b.push_xform((bx_e, by_e, ze), (0.0, 0.0, yaw_e))
    for sgn in (-1.0, 1.0):
        # Buried vertical timber bumper posts (-35 .. +62 cm) + angled thrust struts anchored to rear tie
        b.plank(f"ADV2_BumpPost_{int(sgn+2)}", (0.0, sgn * 48.0, 14.0), (18.0, 18.0, 98.0), mat="DarkWood", wear=0.14, endgrain=True)
        b.beam(f"ADV2_BumpStrut_{int(sgn+2)}", (+42.0, sgn * 48.0, -18.0), (-2.0, sgn * 48.0, 52.0), 14.0, 14.0, mat="Oak", wear=0.12, endgrain=True)
        b.block(f"ADV2_BumpPlate_{int(sgn+2)}", (-10.0, sgn * 48.0, 44.0), (3.5, 22.0, 22.0), mat="ScaleIron", bevel_cm=0.3, segments=1)
    # Cross timber buffer beam + riveted steel strike face
    b.plank("ADV2_BumpBeam", (-8.0, 0.0, 44.0), (20.0, 138.0, 22.0), mat="DarkWood", wear=0.14, endgrain=True)
    b.block("ADV2_BumpIronFace", (-19.0, 0.0, 44.0), (3.5, 134.0, 18.0), mat="ScaleIron", bevel_cm=0.3, segments=1)
    for by_b in (-52.0, -24.0, +24.0, +52.0):
        b.bolt((-21.2, by_b, 44.0), axis="X", radius_cm=1.5, height_cm=1.0, mat="Iron")
    b.pop_xform()

    # 8) Hand-Crafted Weathered Oak Expedition Warning Signpost (+148, +320) w/ Pitched Rain Cap & Buried Plinth!
    sx_p, sy_p = +148.0, +320.0
    sz_p = gz_local(ex + sx_p, ey + sy_p) - ez
    b.push_xform((sx_p, sy_p, sz_p), (0.0, 0.0, -16.0))
    q_arch.add_ashlar_block(b, "ADV2_SignPlinth", (0.0, 0.0, -12.0), (42.0, 42.0, 62.0), mat="Footing", bevel_cm=1.4, chip_amp_cm=1.0)
    b.plank("ADV2_SignPost", (0.0, 0.0, 110.0), (17.0, 17.0, 206.0), mat="DarkWood", wear=0.12, endgrain=True)
    b.block("ADV2_SignBaseIron", (0.0, 0.0, 24.0), (20.5, 20.5, 10.0), mat="ScaleIron", bevel_cm=0.25, segments=1)
    # Pitched miniature plank rain hood atop signpost
    b.plank("ADV2_SignHoodF", (+10.0, 0.0, 212.0), (26.0, 122.0, 4.5), mat="DarkWood", rot_deg=(0.0, 22.0, 0.0), wear=0.10, endgrain=True)
    b.plank("ADV2_SignHoodB", (-10.0, 0.0, 212.0), (26.0, 122.0, 4.5), mat="DarkWood", rot_deg=(0.0, -22.0, 0.0), wear=0.10, endgrain=True)
    b.plank("ADV2_SignPlankA", (+10.5, 0.0, 178.0), (5.0, 106.0, 28.0), mat="Oak", rot_deg=(0.0, 0.0, -1.8), wear=0.10, endgrain=True)
    b.plank("ADV2_SignPlankB", (+10.5, 0.0, 146.0), (5.0, 96.0, 25.0), mat="Sawn", rot_deg=(0.0, 0.0, +2.2), wear=0.10, endgrain=True)
    for sy_s in (-36.0, +36.0):
        b.block(f"ADV2_SignStrap_{int(sy_s+40)}", (+13.5, sy_s, 162.0), (2.2, 5.5, 62.0), mat="ScaleIron", bevel_cm=0.2, segments=1)
        b.bolt((+15.0, sy_s, 178.0), axis="X", radius_cm=1.1, height_cm=0.9, mat="Iron")
        b.bolt((+15.0, sy_s, 146.0), axis="X", radius_cm=1.1, height_cm=0.9, mat="Iron")
    b.pop_xform()

    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.28))


# =============================================================================
# 2) SM_CAV_ExtMineCart_V2 — Hero 3A Forged-Ironwork & Oak Quarry Ore Cart (Gauge +-48 cm!)
# =============================================================================
def build_ext_minecart_v2(out_dir: Path):
    """Wheel tread bottom sits cleanly at Z=0.0 cm (exact rail head contact!), gauge = +-48 cm.
    Upgraded R62: True BVHTree-baked M_VDV2_AAA_Surface 2K forged iron, brushed steel & hewn oak!"""
    b = pg.AssetBuilder("SM_CAV_ExtMineCart_V2", seed=86102, ground_mud_cm=32.0)

    # 1) 4 Heavy Cast-Iron 8-Spoke Flanged Mine Wheels + Cast-Iron Journal Axle Boxes & Leaf Springs!
    W_R = 20.0
    for ax in (-46.0, +46.0):
        # Heavy machined forged steel axle shaft
        b.lathe(f"MC2_Axle_{int(ax+50)}", (ax, 0.0, W_R), [(-58.0, 3.6), (+58.0, 3.6)], mat="WornSteelAAA", axis="Y", sides=14)
        # Cast-iron journal axle boxes, pedestal horn-plates, bolted bottom keep-bar & curved leaf springs!
        for sy in (-36.0, +36.0):
            sgn_y = -1.0 if sy < 0 else 1.0
            # Pedestal horn-plate cheeks bolting axle box up to steel chassis sill
            b.block(f"MC2_HornL_{int(ax+50)}_{int(sy+40)}", (ax - 9.5, sy, W_R + 5.5), (3.4, 9.5, 19.0), mat="ForgedIronAAA", bevel_cm=0.35, segments=1)
            b.block(f"MC2_HornR_{int(ax+50)}_{int(sy+40)}", (ax + 9.5, sy, W_R + 5.5), (3.4, 9.5, 19.0), mat="ForgedIronAAA", bevel_cm=0.35, segments=1)
            b.block(f"MC2_KeepBar_{int(ax+50)}_{int(sy+40)}", (ax, sy, W_R - 4.8), (24.0, 8.0, 2.8), mat="ForgedIronAAA", bevel_cm=0.25, segments=1)
            # Rounded cast-iron journal bearing box + hinged oil filler cap
            b.block(f"MC2_JBox_{int(ax+50)}_{int(sy+40)}", (ax, sy, W_R + 1.2), (14.8, 12.2, 12.8), mat="ForgedIronAAA", bevel_cm=0.8, segments=1)
            b.block(f"MC2_OilCap_{int(ax+50)}_{int(sy+40)}", (ax, sy + sgn_y * 6.4, W_R + 2.0), (8.2, 2.2, 7.6), mat="WornSteelAAA", rot_deg=(sgn_y * 14.0, 0.0, 0.0), bevel_cm=0.3, segments=1)
            # Multi-leaf forged spring pack tucked between journal box and chassis sill
            for li, (lw, lz) in enumerate(((28.0, W_R + 9.0), (22.0, W_R + 10.6), (16.0, W_R + 12.0))):
                b.block(f"MC2_Leaf_{int(ax+50)}_{int(sy+40)}_{li}", (ax, sy, lz), (lw, 6.2, 1.4), mat="ForgedIronAAA", bevel_cm=0.15, segments=1)
            b.block(f"MC2_SpringClamp_{int(ax+50)}_{int(sy+40)}", (ax, sy, W_R + 10.4), (5.0, 7.6, 5.2), mat="WornSteelAAA", bevel_cm=0.25, segments=1)
            for b_off in (-9.5, +9.5):
                b.bolt((ax + b_off, sy, W_R - 6.6), axis="Z", radius_cm=1.15, height_cm=1.0, mat="WornSteelAAA")

        for wy in (-48.0, +48.0):
            sgn_w = -1.0 if wy < 0 else 1.0
            # Cast-iron wheel inner rail-guide flange (R=22.3 cm inside gauge!) + recessed rim belly
            b.lathe(
                f"MC2_WheelRim_{int(ax+50)}_{int(wy+50)}", (ax, wy, W_R),
                [
                    (-4.0 * sgn_w, 22.3), (-2.3 * sgn_w, 22.3), (-1.9 * sgn_w, W_R),
                    (+3.8 * sgn_w, W_R), (+3.8 * sgn_w, 14.8), (+1.8 * sgn_w, 15.8),
                    (-1.8 * sgn_w, 15.8), (-4.0 * sgn_w, 14.8),
                ],
                mat="ForgedIronAAA", axis="Y", sides=24,
            )
            # Bright rolled brushed-steel running tire tread (exact outer radius W_R -> bottom Z=0.0!)
            b.lathe(
                f"MC2_WheelTread_{int(ax+50)}_{int(wy+50)}", (ax, wy, W_R),
                [(-1.8 * sgn_w, W_R + 0.12), (+3.6 * sgn_w, W_R + 0.12), (+3.6 * sgn_w, W_R - 1.1), (-1.8 * sgn_w, W_R - 1.1)],
                mat="WornSteelAAA", axis="Y", sides=24,
            )
            # Heavy ribbed cast-iron hub boss + hex axle nut + cotter pin
            b.lathe(
                f"MC2_WheelHub_{int(ax+50)}_{int(wy+50)}", (ax, wy, W_R),
                [(-5.6, 6.2), (-4.0, 7.6), (+4.0, 7.6), (+5.6, 6.2)],
                mat="ForgedIronAAA", axis="Y", sides=16,
            )
            b.lathe(f"MC2_AxleNut_{int(ax+50)}_{int(wy+50)}", (ax, wy + sgn_w * 6.4, W_R), [(-1.8, 3.8), (+1.8, 3.8)], mat="WornSteelAAA", axis="Y", sides=6)
            # 8 sculpted cast-iron curved/tapered wheel spokes + 4 rim balance rivets
            for si in range(8):
                ang = si * math.tau / 8.0
                b.beam(
                    f"MC2_Spoke_{int(ax+50)}_{int(wy+50)}_{si}",
                    (ax + 5.6 * math.cos(ang), wy, W_R + 5.6 * math.sin(ang)),
                    (ax + 15.8 * math.cos(ang), wy, W_R + 15.8 * math.sin(ang)),
                    2.4, 3.2, mat="ForgedIronAAA", wear=0.0, endgrain=False,
                )

    # Oak wheel-chock wedges tucked cleanly under front rail wheels (bottom Z=0.0!)
    for wy in (-48.0, +48.0):
        b.block(f"MC2_Chock_{int(wy+50)}", (+65.0, wy, 3.8), (14.0, 9.5, 7.6), mat="HewnOakAAA", rot_deg=(0.0, -24.0, 0.0), bevel_cm=0.5, segments=1)

    # 2) Detailed Toothed Ratchet Side Hand-Brake + Cast-Iron Curved Brake Shoes on Rear Wheels!
    for wy in (-48.0, +48.0):
        # Curved cast-iron brake shoe pressing rear wheel rim + hanger link
        b.block(f"MC2_BrakeShoe_{int(wy+50)}", (-67.0, wy, 19.0), (5.5, 8.6, 15.0), mat="ForgedIronAAA", rot_deg=(0.0, 14.0, 0.0), bevel_cm=0.5, segments=1)
        b.beam(f"MC2_BrakeHang_{int(wy+50)}", (-66.0, wy, 25.0), (-64.0, wy, 34.0), 2.4, 2.4, mat="ForgedIronAAA")
    # Transverse brake cross-shaft tying left & right shoes
    b.lathe("MC2_BrakeCross", (-67.0, 0.0, 21.0), [(-54.0, 1.8), (+54.0, 1.8)], mat="WornSteelAAA", axis="Y", sides=10)
    # Toothed arched steel ratchet quadrant mounted on right chassis flank (+Y)
    for ti in range(9):
        ang_q = math.radians(-30.0 + ti * 8.5)
        qx = -78.0 + 22.0 * math.sin(ang_q)
        qz = 38.0 + 22.0 * math.cos(ang_q)
        b.block(f"MC2_BrakeTooth_{ti}", (qx, +54.5, qz), (3.4, 2.2, 4.2), mat="WornSteelAAA", rot_deg=(0.0, math.degrees(ang_q), 0.0), bevel_cm=0.15, segments=1)
    # Curved quadrant backing plate & forged brake lever with ergonomic grip + linkage rod
    b.block("MC2_BrakeQuad", (-78.0, +53.0, 48.0), (24.0, 2.2, 16.0), mat="ForgedIronAAA", bevel_cm=0.35, segments=1)
    b.beam("MC2_BrakeLever", (-78.0, +56.0, 34.0), (-92.0, +58.5, 76.0), 2.4, 3.4, mat="ForgedIronAAA")
    b.lathe("MC2_BrakeGrip", (-92.5, +59.5, 76.5), [(-5.5, 1.8), (+5.5, 1.8)], mat="WornSteelAAA", axis="Y", sides=10)
    b.beam("MC2_BrakeRod", (-67.0, +54.0, 21.0), (-78.0, +56.0, 36.0), 2.0, 2.0, mat="WornSteelAAA")

    # 3) Heavy Riveted Steel C-Channel Underframe + Oak Chassis Beams + Twin Cast-Iron Spring Buffers + Chain!
    for sy in (-34.0, +34.0):
        sgn_y = -1.0 if sy < 0 else 1.0
        b.plank(f"MC2_LongBeam_{int(sy+40)}", (0.0, sy, 32.5), (182.0, 12.5, 13.0), mat="DarkOakAAA", wear=0.09, endgrain=False)
        # Rolled steel outer C-channel rail bolted along oak sill (top flange + web + bottom flange!)
        oy_ch = sy + sgn_y * 7.8
        b.block(f"MC2_ChanWeb_{int(sy+40)}", (0.0, oy_ch, 32.5), (186.0, 1.8, 13.4), mat="ForgedIronAAA", bevel_cm=0.2, segments=1)
        b.block(f"MC2_ChanTop_{int(sy+40)}", (0.0, oy_ch + sgn_y * 2.2, 38.4), (186.0, 5.2, 1.9), mat="ForgedIronAAA", bevel_cm=0.2, segments=1)
        b.block(f"MC2_ChanBot_{int(sy+40)}", (0.0, oy_ch + sgn_y * 2.2, 26.6), (186.0, 5.2, 1.9), mat="ForgedIronAAA", bevel_cm=0.2, segments=1)
        # Chassis rivet line along steel channel web
        for bx_r in (-78.0, -56.0, -34.0, -12.0, +12.0, +34.0, +56.0, +78.0):
            b.bolt((bx_r, oy_ch + sgn_y * 1.2, 32.5), axis="Y", radius_cm=1.05, height_cm=0.85, mat="WornSteelAAA")

    for sx in (-80.0, -46.0, 0.0, +46.0, +80.0):
        b.plank(f"MC2_CrossBeam_{int(sx+85)}", (sx, 0.0, 33.0), (12.0, 88.0, 11.5), mat="DarkOakAAA", wear=0.08, endgrain=False)

    # Heavy riveted steel end headstocks, twin cast-iron spring buffers & drawbar clevis!
    for sgn in (-1.0, 1.0):
        b.block(f"MC2_Headstock_{int(sgn+2)}", (sgn * 93.0, 0.0, 32.5), (4.2, 92.0, 14.5), mat="ForgedIronAAA", bevel_cm=0.35, segments=1)
        b.block(f"MC2_HeadLipTop_{int(sgn+2)}", (sgn * 94.5, 0.0, 39.0), (6.5, 92.5, 2.0), mat="ForgedIronAAA", bevel_cm=0.2, segments=1)
        b.block(f"MC2_HeadLipBot_{int(sgn+2)}", (sgn * 94.5, 0.0, 26.0), (6.5, 92.5, 2.0), mat="ForgedIronAAA", bevel_cm=0.2, segments=1)
        # Twin cast-iron cylindrical buffer housings + flanged steel strike plates + 4 corner bolts
        for by_b in (-29.0, +29.0):
            b.block(f"MC2_BufBase_{int(sgn+2)}_{int(by_b+30)}", (sgn * 95.8, by_b, 32.5), (2.2, 16.0, 12.8), mat="ForgedIronAAA", bevel_cm=0.25, segments=1)
            b.lathe(
                f"MC2_BufCyl_{int(sgn+2)}_{int(by_b+30)}", (sgn * 96.5, by_b, 32.5),
                [(0.0, 6.0), (sgn * 5.0, 5.2), (sgn * 6.5, 4.4), (sgn * 8.2, 7.6), (sgn * 10.2, 7.2)],
                mat="WornSteelAAA", axis="X", sides=14,
            )
            for bdy in (-5.8, +5.8):
                for bdz in (-4.4, +4.4):
                    b.bolt((sgn * 97.2, by_b + bdy, 32.5 + bdz), axis="X", radius_cm=0.9, height_cm=0.75, mat="WornSteelAAA")
        # Heavy forged drawbar clevis + drop pin + draw-ring
        b.block(f"MC2_ClevisTop_{int(sgn+2)}", (sgn * 98.5, 0.0, 35.0), (10.5, 11.5, 2.4), mat="ForgedIronAAA", bevel_cm=0.25, segments=1)
        b.block(f"MC2_ClevisBot_{int(sgn+2)}", (sgn * 98.5, 0.0, 29.5), (10.5, 11.5, 2.4), mat="ForgedIronAAA", bevel_cm=0.25, segments=1)
        b.lathe(f"MC2_ClevisPin_{int(sgn+2)}", (sgn * 101.0, 0.0, 32.2), [(-4.8, 1.5), (+4.8, 1.5), (+5.8, 2.6), (+6.8, 2.6)], mat="WornSteelAAA", axis="Z", sides=10)
        b.ring_torus(f"MC2_DrawRing_{int(sgn+2)}", (sgn * 104.5, 0.0, 31.0), 5.6, 1.35, mat="WornSteelAAA", axis="Z", major_segs=14, minor_segs=6)

    # Draped 6-link forged steel coupling chain hanging cleanly from front drawbar (+X end)
    for li, (cx_l, cz_l) in enumerate(((109.5, 27.5), (113.0, 22.8), (115.5, 17.8), (117.2, 13.0), (118.2, 8.6), (118.8, 4.8))):
        b.ring_torus(f"MC2_Chain_{li}", (cx_l, 0.0, cz_l), 3.6, 1.0, mat="WornSteelAAA", axis="X" if (li % 2 == 0) else "Y", major_segs=12, minor_segs=6)

    # 4) Flared 5-Tier Hewn Oak Hopper + Crisp L-Angle Corner Irons + Diagonal X-Straps + Rolled Steel U-Rim!
    for bi in range(5):
        b.plank(f"MC2_Floor_{bi}", (0.0, -36.0 + bi * 18.0, 41.0), (166.0, 16.6, 5.2), mat="DarkOakAAA", wear=0.08, endgrain=False)

    # Side walls: 5 chamfered boards + rolled steel U-channel top rim + 4 beveled vertical iron ribs + diagonal X-braces!
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        for pi in range(5):
            pz = 50.0 + pi * 14.2
            py = sgn * (46.0 + pi * 2.4)
            b.plank(
                f"MC2_SideP_{side}_{pi}", (0.0, py, pz), (166.0 + pi * 2.6, 5.4, 12.8),
                mat="DarkOakAAA" if (pi in (0, 2, 4)) else "HewnOakAAA",
                rot_deg=(sgn * -9.5, 0.0, 0.0), wear=0.10, endgrain=False,
            )
        # Rolled steel U-channel upper rim collar (top cap + outer downturned lip + inner lip!)
        b.block(f"MC2_RimTop_{side}", (0.0, sgn * 56.2, 115.4), (181.0, 8.4, 2.4), mat="ForgedIronAAA", bevel_cm=0.3, segments=1)
        b.block(f"MC2_RimOut_{side}", (0.0, sgn * 59.8, 112.4), (181.0, 1.8, 7.2), mat="ForgedIronAAA", bevel_cm=0.2, segments=1)
        b.block(f"MC2_RimIn_{side}",  (0.0, sgn * 52.6, 112.6), (179.0, 1.6, 6.2), mat="ForgedIronAAA", bevel_cm=0.2, segments=1)
        # Rim rivets along outer flange
        for rx_r in (-76.0, -52.0, -24.0, 0.0, +24.0, +52.0, +76.0):
            b.bolt((rx_r, sgn * 60.9, 112.4), axis="Y", radius_cm=1.0, height_cm=0.8, mat="WornSteelAAA")

        # Horizontal riveted lower skirt iron band tying hopper base to steel chassis
        b.block(f"MC2_LowBand_{side}", (0.0, sgn * 48.2, 46.5), (170.0, 1.8, 6.8), mat="ForgedIronAAA", rot_deg=(sgn * -9.5, 0.0, 0.0), bevel_cm=0.2, segments=1)

        # 4 precision beveled forged-iron vertical structural ribs + bolted bottom L-knees + domed steel rivets!
        for rx in (-66.0, -22.0, +22.0, +66.0):
            b.block(f"MC2_Strap_{side}_{int(rx+70)}", (rx, sgn * 52.6, 79.5), (5.2, 2.0, 70.5), mat="ForgedIronAAA", rot_deg=(sgn * -9.5, 0.0, 0.0), bevel_cm=0.28, segments=1)
            # Flared bottom iron knee bracket bolting rib to steel chassis C-channel
            b.block(f"MC2_RibKnee_{side}_{int(rx+70)}", (rx, sgn * 46.5, 42.2), (6.4, 8.8, 4.2), mat="ForgedIronAAA", bevel_cm=0.25, segments=1)
            # 5 rivets + washer bosses aligned to every single side plank!
            for pi in range(5):
                rz = 50.0 + pi * 14.2
                ry_r = sgn * (48.4 + pi * 2.4 + 2.0)
                b.bolt((rx, ry_r, rz), axis="Y", radius_cm=1.15, height_cm=0.95, mat="WornSteelAAA")

        # Crisp wrought-iron diagonal truss cross-braces inside left & right bays!
        for bx0, bx1 in ((-65.0, -23.0), (+23.0, +65.0)):
            b.beam(
                f"MC2_DiagA_{side}_{int(bx0+70)}",
                (bx0, sgn * 49.0, 50.0), (bx1, sgn * 57.6, 108.0),
                3.2, 1.3, mat="ForgedIronAAA", wear=0.0, endgrain=False,
            )
            b.beam(
                f"MC2_DiagB_{side}_{int(bx0+70)}",
                (bx1, sgn * 49.0, 50.0), (bx0, sgn * 57.6, 108.0),
                3.2, 1.3, mat="ForgedIronAAA", wear=0.0, endgrain=False,
            )
            # Center crossing rivet boss
            b.bolt((0.5 * (bx0 + bx1), sgn * 54.0, 79.0), axis="Y", radius_cm=1.25, height_cm=1.0, mat="WornSteelAAA")

    # End walls: 5 planks + U-channel rim + twin horizontal riveted iron bands + vertical end stiffeners!
    for end_s, sgn in (("F", +1.0), ("B", -1.0)):
        for pi in range(5):
            pz = 50.0 + pi * 14.2
            px = sgn * (80.0 + pi * 2.0)
            b.plank(
                f"MC2_EndP_{end_s}_{pi}", (px, 0.0, pz), (5.4, 90.0 + pi * 4.8, 12.8),
                mat="DarkOakAAA" if (pi % 2 == 0) else "HewnOakAAA",
                rot_deg=(0.0, sgn * 7.5, 0.0), wear=0.10, endgrain=False,
            )
        b.block(f"MC2_EndRimTop_{end_s}", (sgn * 89.2, 0.0, 115.4), (8.4, 119.0, 2.4), mat="ForgedIronAAA", bevel_cm=0.3, segments=1)
        b.block(f"MC2_EndRimOut_{end_s}", (sgn * 92.8, 0.0, 112.4), (1.8, 121.0, 7.2), mat="ForgedIronAAA", bevel_cm=0.2, segments=1)
        # Double horizontal forged steel belt bands + 2 vertical end stiffeners!
        for ez_b, ex_b, ew_b in ((58.0, 84.4, 96.0), (92.0, 88.8, 106.0)):
            b.block(f"MC2_EndBand_{end_s}_{int(ez_b)}", (sgn * ex_b, 0.0, ez_b), (1.8, ew_b, 5.4), mat="ForgedIronAAA", rot_deg=(0.0, sgn * 7.5, 0.0), bevel_cm=0.2, segments=1)
            for ey_r in (-36.0, -14.0, +14.0, +36.0):
                b.bolt((sgn * (ex_b + 1.1), ey_r, ez_b), axis="X", radius_cm=1.05, height_cm=0.85, mat="WornSteelAAA")
        for ey_st in (-26.0, +26.0):
            b.block(f"MC2_EndRib_{end_s}_{int(ey_st+30)}", (sgn * 86.8, ey_st, 79.5), (1.9, 4.8, 69.0), mat="ForgedIronAAA", rot_deg=(0.0, sgn * 7.5, 0.0), bevel_cm=0.2, segments=1)

    # Precision L-Profile Forged Angle-Iron Corner Brackets (thin crisp 2-flange steel angles + corner gussets + bolts!)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            # Side-facing wing of L-angle (thin 1.6 cm x 7.2 cm wide!)
            b.block(
                f"MC2_AngleSide_{int(sx+2)}_{int(sy+2)}",
                (sx * 84.5, sy * 53.5, 79.5), (7.6, 1.8, 72.0),
                mat="ForgedIronAAA", rot_deg=(sy * -9.5, sx * 7.2, 0.0), bevel_cm=0.22, segments=1,
            )
            # End-facing wing of L-angle (thin 1.6 cm x 7.2 cm wide!)
            b.block(
                f"MC2_AngleEnd_{int(sx+2)}_{int(sy+2)}",
                (sx * 87.6, sy * 50.2, 79.5), (1.8, 7.6, 72.0),
                mat="ForgedIronAAA", rot_deg=(sy * -9.5, sx * 7.2, 0.0), bevel_cm=0.22, segments=1,
            )
            # Heavy corner top-rim splice plate & bottom gusset cleat
            b.block(f"MC2_CornerCap_{int(sx+2)}_{int(sy+2)}", (sx * 89.2, sy * 56.2, 116.2), (12.0, 12.0, 2.2), mat="WornSteelAAA", bevel_cm=0.25, segments=1)
            for pi in range(5):
                rz = 50.0 + pi * 14.2
                frac = pi / 4.0
                b.bolt((sx * (81.5 + frac * 6.5), sy * (49.2 + frac * 9.5 + 1.4), rz), axis="Y", radius_cm=1.05, height_cm=0.85, mat="WornSteelAAA")
                b.bolt((sx * (84.8 + frac * 7.5), sy * (46.8 + frac * 9.2), rz), axis="X", radius_cm=1.05, height_cm=0.85, mat="WornSteelAAA")

    # Front hinged dump-chute locking bar + cam-latch handle (+X) & rear tubular forged push-handlebar (-X)
    b.block("MC2_DumpLatch", (+91.5, 0.0, 62.0), (2.6, 98.0, 4.8), mat="WornSteelAAA", bevel_cm=0.25, segments=1)
    for dy_c in (-38.0, +38.0):
        b.block(f"MC2_DumpHook_{int(dy_c+40)}", (+90.0, dy_c, 62.0), (5.5, 3.6, 7.5), mat="ForgedIronAAA", bevel_cm=0.2, segments=1)
    b.beam("MC2_DumpHandle", (+91.5, +49.0, 62.0), (+92.0, +58.0, 82.0), 2.4, 2.4, mat="WornSteelAAA")
    b.tube("MC2_PushHandle", [(-88.0, -40.0, 106.0), (-104.0, -38.0, 114.0), (-104.0, +38.0, 114.0), (-88.0, +40.0, 106.0)], radius_cm=2.0, mat="WornSteelAAA", sides=10)

    # 5) Rich Multi-Faceted Fractured Quarry Limestone & Dark Iron-Vein Ore Heap (42 sharp chunks!)
    rng = random.Random(86102)
    for oi in range(42):
        ox = rng.uniform(-74.0, 74.0)
        oy = rng.uniform(-44.0, 44.0)
        crown = max(0.0, 1.0 - 0.55 * (ox / 78.0) ** 2 - 0.55 * (oy / 48.0) ** 2)
        oz = 96.0 + 30.0 * crown + rng.uniform(-5.0, 5.0)
        rx_o = rng.uniform(11.0, 21.0)
        ry_o = rng.uniform(10.0, 18.0)
        rz_o = rng.uniform(9.0, 16.0)
        mat_o = "CavOre" if (oi % 3 != 0) else "WeatheredBed"
        add_faceted_rock(
            b, f"MC2_Ore_{oi}", (ox, oy, oz), (rx_o, ry_o, rz_o), mat=mat_o,
            rot_deg=(rng.uniform(-40, 40), rng.uniform(-40, 40), rng.uniform(0, 360)),
            seed_off=oi * 1.73, subdiv=2,
        )

    b.add_collider((0.0, 0.0, 62.0), (188.0, 118.0, 124.0))
    return finish_vdv2_aaa(b, out_dir, lod_ratios=(1.0, 0.55, 0.28))


# =============================================================================
# 3) SM_CAV_ExtLantern_V2 — Hand-Forged 6-Sided Caged Storm Lantern (Zero White Glare!)
# =============================================================================
def build_ext_lantern_v2(out_dir: Path):
    """Origin Z=0.0 is TOP HANGING RING CENTER -> hangs directly on gooseneck bracket tip (+74, +-198, 250)!"""
    b = pg.AssetBuilder("SM_CAV_ExtLantern_V2", seed=86104, ground_mud_cm=0.0)

    # Top forged hanging bail ring & chain link (Z = 0 .. -10 cm)
    b.ring_torus("LN2_BailRing", (0.0, 0.0, -2.5), 3.4, 0.85, mat="Iron", axis="Y", major_segs=14, minor_segs=6)
    b.lathe("LN2_Finial", (0.0, 0.0, -10.5), [(0.0, 4.2), (3.5, 2.2), (6.5, 3.0), (8.5, 1.2)], mat="ScaleIron", axis="Z", sides=10)

    # Stepped hexagonal vented storm chimney cowl (Z = -10.5 .. -24 cm)
    b.lathe(
        "LN2_Hood", (0.0, 0.0, -24.0),
        [(0.0, 17.5), (2.0, 17.8), (4.5, 15.2), (9.5, 9.8), (12.5, 7.0), (14.0, 4.2)],
        mat="ScaleIron", axis="Z", sides=6,
    )
    # Upper & lower octagonal iron cage collars (Z = -24 .. -50 cm)
    b.lathe("LN2_TopCollar", (0.0, 0.0, -26.0), [(0.0, 15.0), (2.8, 15.0), (2.8, 13.0), (0.0, 13.0)], mat="ScaleIron", axis="Z", sides=6)
    b.lathe("LN2_BotCollar", (0.0, 0.0, -50.5), [(0.0, 13.2), (3.2, 13.2), (3.2, 11.2), (0.0, 11.2)], mat="ScaleIron", axis="Z", sides=6)
    # 6 vertical wrought-iron cage mullions + mid horizontal protective iron guard wire ring!
    for mi in range(6):
        ang = mi * math.tau / 6.0
        ca, sa = math.cos(ang), math.sin(ang)
        b.beam(
            f"LN2_Mullion_{mi}",
            (14.0 * ca, 14.0 * sa, -25.0),
            (12.2 * ca, 12.2 * sa, -50.0),
            1.7, 1.7, mat="ScaleIron", wear=0.0, endgrain=False,
        )
    b.ring_torus("LN2_MidGuard", (0.0, 0.0, -37.5), 13.5, 0.65, mat="Iron", axis="Z", major_segs=18, minor_segs=6)

    # Lower hammered-iron oil reservoir bowl & bottom finial knob (Z = -50.5 .. -60.5 cm)
    b.lathe(
        "LN2_OilBowl", (0.0, 0.0, -58.5),
        [(0.0, 0.0), (0.0, 3.0), (2.0, 8.5), (5.5, 12.2), (8.2, 12.8)],
        mat="ScaleIron", axis="Z", sides=12,
    )
    # Inner warm amber frosted-glass core + central brass wick burner cup!
    b.lathe(
        "LN2_GlassCore", (0.0, 0.0, -48.5),
        [(0.0, 8.8), (11.0, 10.6), (22.5, 11.4)],
        mat="LanternGlass", axis="Z", sides=6,
    )
    b.lathe("LN2_WickBurner", (0.0, 0.0, -49.0), [(0.0, 4.2), (4.5, 3.2), (6.5, 1.8)], mat="Brass", axis="Z", sides=10)

    return b.finish(out_dir, lod_ratios=(1.0, 0.55))


# =============================================================================
# 4) SM_CAV_ExtSupplyBay_V2 — 3A Quarry Crates, 20-Stave Casks, Canvas Tarp, Sacks & Tools!
# =============================================================================
def build_ext_supply_bay_v2(out_dir: Path):
    """Upgraded R62 3A Supply Bay (BVHTree AO + M_VDV2_AAA_Surface 2K PBR, ZERO toy yellow bottle, ZERO blocky cubes!).
    Z=0.0 is ground datum; hand-chiseled limestone sleepers bury -48 cm underground -> ZERO float!"""
    b = pg.AssetBuilder("SM_CAV_ExtSupplyBay_V2", seed=86105, ground_mud_cm=34.0)

    # 1) Grounded Hand-Chiseled Limestone Sleeper Curbs (-48 .. +8 cm) + 7-Plank Adzed Oak Duckboard Pallet
    for sx in (-88.0, 0.0, +88.0):
        q_arch.add_ashlar_block(
            b, f"SB2_StoneSleeper_{int(sx+90)}", (sx, 0.0, -20.0), (28.0, 156.0, 56.0),
            mat="LimestoneAAA", bevel_cm=1.3, chip_amp_cm=1.0,
        )
    for pi in range(7):
        py = -66.0 + pi * 22.0
        b.plank(f"SB2_DeckPlank_{pi}", (0.0, py, 11.2), (220.0, 19.6, 5.0), mat="DarkOakAAA" if (pi % 2 == 0) else "HewnOakAAA", wear=0.14, endgrain=False)
        for sx_n in (-88.0, 0.0, +88.0):
            b.bolt((sx_n, py, 14.0), axis="Z", radius_cm=0.85, height_cm=0.55, mat="WornSteelAAA")

    # 2) Helper: 3A Coopered 20-Individual-Stave Oak Cask w/ Chamfered Staves, Croze Chime, Bung & 4 Riveted Iron Hoops!
    def add_coopered_cask(tag, pos, rot_deg=(0.0, 0.0, 0.0), scale=1.0):
        b.push_xform(pos, rot_deg)
        s = scale
        n_staves = 20
        # 20 individual curved chamfered staves so EVERY stave seam catches real specular & BVHTree AO!
        for si in range(n_staves):
            ang = si * math.tau / n_staves
            deg = math.degrees(ang)
            mat_st = "HewnOakAAA" if (si % 3 != 0) else "DarkOakAAA"
            # Build 4 vertically-tapered stacked segments per stave following true bilge curve (R=28.2->35.2->28.2)
            seg_specs = (
                ( 0.0, 23.5, 28.4, 33.4, +11.5),
                (23.5, 47.0, 33.4, 35.4,  +4.8),
                (47.0, 70.5, 35.4, 33.4,  -4.8),
                (70.5, 94.0, 33.4, 28.4, -11.5),
            )
            for k, (z0, z1, r0, r1, tilt_d) in enumerate(seg_specs):
                zm = 0.5 * (z0 + z1) * s
                rm = 0.5 * (r0 + r1) * s
                w_st = (math.tau * rm / n_staves) * 0.90  # crisp 10% stave seam groove!
                h_st = (z1 - z0 + 1.2) * s
                ca, sa = math.cos(ang), math.sin(ang)
                b.block(
                    f"{tag}_Stv_{si}_{k}", (rm * ca, rm * sa, zm),
                    (3.4 * s, w_st, h_st), mat=mat_st,
                    rot_deg=(0.0, tilt_d, deg), bevel_cm=0.32 * s, segments=1,
                )
        # Inner solid oak core liner preventing any pinhole light leak between stave bevels
        b.lathe(
            f"{tag}_InnerLiner", (0.0, 0.0, 2.0 * s),
            [(0.0, 26.2 * s), (22.0 * s, 31.2 * s), (45.0 * s, 33.0 * s), (68.0 * s, 31.2 * s), (88.0 * s, 26.2 * s)],
            mat="DarkOakAAA", axis="Z", sides=18,
        )
        # Recessed multi-board oak top head + wooden bung plug!
        for hi in range(5):
            hy = (-20.0 + hi * 10.0) * s
            hlen = 2.0 * math.sqrt(max(16.0, (26.6 * s) ** 2 - hy ** 2))
            b.block(f"{tag}_HeadBoard_{hi}", (0.0, hy, 88.2 * s), (hlen, 9.2 * s, 2.4 * s), mat="HewnOakAAA" if (hi % 2 == 0) else "DarkOakAAA", bevel_cm=0.25 * s, segments=1)
        b.lathe(f"{tag}_Bung", (10.0 * s, 4.0 * s, 89.2 * s), [(0.0, 2.6 * s), (2.4 * s, 2.2 * s)], mat="DarkOakAAA", axis="Z", sides=10)
        # 4 thin crisp forged-iron barrel hoops + overlapping riveted lap-plates!
        for hi, (hz, hr) in enumerate(((7.5, 31.4), (27.5, 35.4), (66.5, 35.4), (86.5, 31.4))):
            b.lathe(
                f"{tag}_Hoop_{hi}", (0.0, 0.0, hz * s),
                [(0.0, (hr + 0.4) * s), (0.0, (hr + 1.5) * s), (4.2 * s, (hr + 1.5) * s), (4.2 * s, (hr + 0.4) * s)],
                mat="ForgedIronAAA", axis="Z", sides=24,
            )
            # Riveted lap-joint strap & dual dome rivets
            b.block(f"{tag}_HoopLap_{hi}", ((hr + 1.6) * s, 0.0, (hz + 2.1) * s), (1.0 * s, 6.2 * s, 4.5 * s), mat="ForgedIronAAA", bevel_cm=0.15 * s, segments=1)
            for ry_b in (-1.6 * s, +1.6 * s):
                b.bolt(((hr + 2.2) * s, ry_b, (hz + 2.1) * s), axis="X", radius_cm=0.75 * s, height_cm=0.65 * s, mat="WornSteelAAA")
        b.pop_xform()

    add_coopered_cask("SB2_BarrelMain", (-64.0, -26.0, 13.6), (0.0, 0.0, 22.0), scale=1.00)
    add_coopered_cask("SB2_BarrelSide", (-18.0, -44.0, 13.6), (0.0, 0.0, -34.0), scale=0.82)

    # Atop Main Barrel: Coiled Braided Hemp Rope + Heavy Forged Quarry Sledgehammer (REPLACES toy yellow bottle!)
    for ri in range(4):
        b.ring_torus(f"SB2_TopRope_{ri}", (-68.0, -28.0, 104.2 + ri * 2.5), 14.5 - ri * 1.1, 1.55, mat="RopeHempAAA", axis="Z", major_segs=18, minor_segs=6)
    b.push_xform((-52.0, -20.0, 106.2), (6.0, -4.0, -38.0))
    b.lathe("SB2_SledgeHandle", (0.0, 0.0, 0.0), [(-26.0, 1.7), (0.0, 1.9), (+26.0, 2.1)], mat="HewnOakAAA", axis="X", sides=10)
    b.block("SB2_SledgeHead", (+20.0, 0.0, 0.0), (8.2, 16.5, 8.2), mat="ForgedIronAAA", bevel_cm=1.3, segments=2)
    b.block("SB2_SledgeFaceL", (+20.0, -8.5, 0.0), (6.2, 1.4, 6.2), mat="WornSteelAAA", bevel_cm=0.35, segments=1)
    b.block("SB2_SledgeFaceR", (+20.0, +8.5, 0.0), (6.2, 1.4, 6.2), mat="WornSteelAAA", bevel_cm=0.35, segments=1)
    b.pop_xform()

    # 3) HERO CRATE #1 (Lower Heavy Iron-Bound Quarry Blasting-Supply Chest: 98 x 64 x 56 cm!)
    #    True individual recessed planks, chamfered stiles/rails, X-braces, thin forged L-angle corner clasps,
    #    long forged strap hinges, front hasp + cast-iron padlock & recessed forged bail drop-handles!
    def add_hero_ironbound_chest(tag, pos, size, yaw_deg=0.0):
        sx, sy, sz = size
        b.push_xform(pos, (0.0, 0.0, yaw_deg))
        # Inner solid shadow-backing box inset -3.8 cm so real plank gaps read deep dark!
        b.block(f"{tag}_Core", (0.0, 0.0, sz * 0.5), (sx - 7.8, sy - 7.8, sz - 6.0), mat="DarkOakAAA", bevel_cm=0.2, segments=1)

        # Individual chamfered horizontal oak side & end planks inset -2.2 cm inside outer frame!
        n_pl = 5
        pl_h = (sz - 12.0) / n_pl
        for pi in range(n_pl):
            pz = 6.0 + (pi + 0.5) * pl_h
            mat_p = "HewnOakAAA" if (pi % 2 == 0) else "DarkOakAAA"
            for cy_s in (-1.0, 1.0):
                b.block(f"{tag}_SidePl_{int(cy_s+2)}_{pi}", (0.0, cy_s * (sy * 0.5 - 2.6), pz), (sx - 10.0, 2.8, pl_h - 0.65), mat=mat_p, bevel_cm=0.32, segments=1)
            for cx_s in (-1.0, 1.0):
                b.block(f"{tag}_EndPl_{int(cx_s+2)}_{pi}", (cx_s * (sx * 0.5 - 2.6), 0.0, pz), (2.8, sy - 10.0, pl_h - 0.65), mat=mat_p, bevel_cm=0.32, segments=1)

        # Heavy chamfered outer corner stiles + top/bottom structural rails + diagonal cross-battens!
        for cx_s in (-1.0, 1.0):
            for cy_s in (-1.0, 1.0):
                b.plank(f"{tag}_Stile_{int(cx_s+2)}_{int(cy_s+2)}", (cx_s * (sx * 0.5 - 3.2), cy_s * (sy * 0.5 - 3.2), sz * 0.5 - 1.5), (6.6, 6.6, sz - 3.0), mat="DarkOakAAA", wear=0.07, endgrain=False)
        for cz_r in (3.6, sz - 6.0):
            for cy_s in (-1.0, 1.0):
                b.plank(f"{tag}_RailX_{int(cy_s+2)}_{int(cz_r)}", (0.0, cy_s * (sy * 0.5 - 2.2), cz_r), (sx - 2.0, 4.8, 6.4), mat="DarkOakAAA", wear=0.07, endgrain=False)
            for cx_s in (-1.0, 1.0):
                b.plank(f"{tag}_RailY_{int(cx_s+2)}_{int(cz_r)}", (cx_s * (sx * 0.5 - 2.2), 0.0, cz_r), (4.8, sy - 2.0, 6.4), mat="DarkOakAAA", wear=0.07, endgrain=False)
        # Diagonal X-brace oak battens on front & back faces + center vertical divider batten
        for cy_s in (-1.0, 1.0):
            b.beam(f"{tag}_DiagA_{int(cy_s+2)}", (-sx * 0.42, cy_s * (sy * 0.5 - 1.2), 7.0), (+sx * 0.42, cy_s * (sy * 0.5 - 1.2), sz - 9.0), 2.6, 5.4, mat="DarkOakAAA", wear=0.06, endgrain=False)
            b.beam(f"{tag}_DiagB_{int(cy_s+2)}", (+sx * 0.42, cy_s * (sy * 0.5 - 1.2), 7.0), (-sx * 0.42, cy_s * (sy * 0.5 - 1.2), sz - 9.0), 2.6, 5.4, mat="DarkOakAAA", wear=0.06, endgrain=False)
        # Center vertical cleats on ends
        for cx_s in (-1.0, 1.0):
            b.block(f"{tag}_EndCleat_{int(cx_s+2)}", (cx_s * (sx * 0.5 - 1.3), 0.0, sz * 0.5 - 1.5), (2.4, 7.2, sz - 12.0), mat="DarkOakAAA", bevel_cm=0.3, segments=1)

        # Multi-plank overhanging hinged battened lid (Z = sz - 2.5 .. sz + 1.2)
        for li in range(4):
            ly = -sy * 0.375 + li * (sy * 0.25)
            b.block(f"{tag}_LidPl_{li}", (0.0, ly, sz - 0.8), (sx + 2.4, sy * 0.238, 3.2), mat="HewnOakAAA" if (li % 2 == 0) else "DarkOakAAA", bevel_cm=0.32, segments=1)
        for lx_c in (-sx * 0.34, +sx * 0.34):
            b.block(f"{tag}_LidCleat_{int(lx_c+50)}", (lx_c, 0.0, sz + 1.4), (7.5, sy + 2.6, 2.2), mat="DarkOakAAA", bevel_cm=0.28, segments=1)

        # Thin CRISP Forged L-Angle Iron Corner Clasps + Rivets (1.1 cm thick, ZERO chunky cubes!)
        for cx_s in (-1.0, 1.0):
            for cy_s in (-1.0, 1.0):
                for cz_b in (4.0, sz - 5.5):
                    # X-wing and Y-wing forming a true sharp L-bracket
                    b.block(f"{tag}_IronLX_{int(cx_s+2)}_{int(cy_s+2)}_{int(cz_b)}", (cx_s * (sx * 0.5 - 4.8), cy_s * (sy * 0.5 + 0.5), cz_b), (11.5, 1.1, 5.4), mat="ForgedIronAAA", bevel_cm=0.16, segments=1)
                    b.block(f"{tag}_IronLY_{int(cx_s+2)}_{int(cy_s+2)}_{int(cz_b)}", (cx_s * (sx * 0.5 + 0.5), cy_s * (sy * 0.5 - 4.8), cz_b), (1.1, 11.5, 5.4), mat="ForgedIronAAA", bevel_cm=0.16, segments=1)
                    b.bolt((cx_s * (sx * 0.5 - 7.8), cy_s * (sy * 0.5 + 1.2), cz_b), axis="Y", radius_cm=0.85, height_cm=0.65, mat="WornSteelAAA")
                    b.bolt((cx_s * (sx * 0.5 + 1.2), cy_s * (sy * 0.5 - 7.8), cz_b), axis="X", radius_cm=0.85, height_cm=0.65, mat="WornSteelAAA")
                # Vertical forged corner binding strap running full height
                b.block(f"{tag}_IronVX_{int(cx_s+2)}_{int(cy_s+2)}", (cx_s * (sx * 0.5 - 1.6), cy_s * (sy * 0.5 + 0.4), sz * 0.5 - 1.2), (4.0, 1.0, sz - 4.0), mat="ForgedIronAAA", bevel_cm=0.14, segments=1)
                b.block(f"{tag}_IronVY_{int(cx_s+2)}_{int(cy_s+2)}", (cx_s * (sx * 0.5 + 0.4), cy_s * (sy * 0.5 - 1.6), sz * 0.5 - 1.2), (1.0, 4.0, sz - 4.0), mat="ForgedIronAAA", bevel_cm=0.14, segments=1)

        # Twin long forged iron lid strap-hinges + front hasp latch + staple + cast-iron padlock!
        for hx in (-sx * 0.28, +sx * 0.28):
            b.block(f"{tag}_HingeTop_{int(hx+50)}", (hx, 0.0, sz + 1.1), (4.6, sy + 2.8, 1.1), mat="ForgedIronAAA", bevel_cm=0.16, segments=1)
            b.block(f"{tag}_HingeBack_{int(hx+50)}", (hx, +sy * 0.5 + 0.9, sz - 9.5), (4.6, 1.1, 19.0), mat="ForgedIronAAA", bevel_cm=0.16, segments=1)
            b.lathe(f"{tag}_HingePin_{int(hx+50)}", (hx, +sy * 0.5 + 1.4, sz - 0.5), [(-3.0, 1.25), (+3.0, 1.25)], mat="WornSteelAAA", axis="X", sides=8)
            for hy_r in (-sy * 0.34, 0.0, +sy * 0.34):
                b.bolt((hx, hy_r, sz + 1.9), axis="Z", radius_cm=0.8, height_cm=0.55, mat="WornSteelAAA")
        # Front heavy forged iron hasp + staple + hanging cast-iron padlock (faces -Y toward viewer!)
        b.block(f"{tag}_HaspTop", (0.0, -sy * 0.5 + 4.0, sz + 1.2), (6.0, 12.0, 1.2), mat="ForgedIronAAA", bevel_cm=0.18, segments=1)
        b.block(f"{tag}_HaspDrop", (0.0, -sy * 0.5 - 1.2, sz - 6.5), (5.8, 1.3, 15.5), mat="ForgedIronAAA", bevel_cm=0.2, segments=1)
        b.block(f"{tag}_LockPlate", (0.0, -sy * 0.5 - 0.6, sz - 12.5), (12.0, 1.0, 9.5), mat="ForgedIronAAA", bevel_cm=0.16, segments=1)
        b.ring_torus(f"{tag}_LockStaple", (0.0, -sy * 0.5 - 2.6, sz - 11.8), 2.4, 0.65, mat="WornSteelAAA", axis="X", major_segs=10, minor_segs=6)
        b.block(f"{tag}_PadlockBody", (0.0, -sy * 0.5 - 3.6, sz - 17.5), (6.8, 2.8, 7.8), mat="ForgedIronAAA", bevel_cm=0.45, segments=1)
        b.ring_torus(f"{tag}_PadlockShackle", (0.0, -sy * 0.5 - 3.6, sz - 12.6), 2.3, 0.6, mat="WornSteelAAA", axis="Y", major_segs=12, minor_segs=6)

        # Authentic Recessed Forged-Iron Bail Drop-Handles on Both Ends (NO weird floating donut rings!)
        for cx_s in (-1.0, 1.0):
            ex_p = cx_s * (sx * 0.5 + 0.5)
            # Riveted iron escutcheon backplate
            b.block(f"{tag}_HandPlate_{int(cx_s+2)}", (ex_p, 0.0, sz * 0.56), (1.1, 20.5, 9.2), mat="ForgedIronAAA", bevel_cm=0.18, segments=1)
            for hy_b in (-7.6, +7.6):
                b.bolt((ex_p + cx_s * 0.7, hy_b, sz * 0.56 + 2.4), axis="X", radius_cm=0.75, height_cm=0.55, mat="WornSteelAAA")
                b.bolt((ex_p + cx_s * 0.7, hy_b, sz * 0.56 - 2.4), axis="X", radius_cm=0.75, height_cm=0.55, mat="WornSteelAAA")
            # Twin forged hinge eyelets + U-shaped hanging drop-bail handle resting naturally downward!
            for hy_l in (-5.2, +5.2):
                b.block(f"{tag}_HandLug_{int(cx_s+2)}_{int(hy_l+10)}", (ex_p + cx_s * 1.4, hy_l, sz * 0.56 + 1.0), (2.6, 2.2, 2.8), mat="ForgedIronAAA", bevel_cm=0.2, segments=1)
            bail_pts = [
                (ex_p + cx_s * 2.0, -5.2, sz * 0.56 + 0.8),
                (ex_p + cx_s * 3.0, -5.8, sz * 0.56 - 4.8),
                (ex_p + cx_s * 3.2, -3.5, sz * 0.56 - 7.6),
                (ex_p + cx_s * 3.2, +3.5, sz * 0.56 - 7.6),
                (ex_p + cx_s * 3.0, +5.8, sz * 0.56 - 4.8),
                (ex_p + cx_s * 2.0, +5.2, sz * 0.56 + 0.8),
            ]
            b.tube(f"{tag}_HandBail_{int(cx_s+2)}", bail_pts, radius_cm=0.92, mat="WornSteelAAA", sides=8)
        b.pop_xform()

    add_hero_ironbound_chest("SB2_CrateBot", (+44.0, -14.0, 13.6), (98.0, 64.0, 56.0), yaw_deg=+32.0)

    # 4) HERO CRATE #2 (Upper Half-Open Slatted Quarry Ore & Blasting-Wedge Crate: 74 x 50 x 40 cm!)
    #    Real open-gap oak slats, crisp forged iron L-straps, braided hemp lashing rope & 3D mining contents inside!
    def add_slatted_tool_crate(tag, pos, size, yaw_deg=0.0):
        sx, sy, sz = size
        b.push_xform(pos, (0.0, 0.0, yaw_deg))
        # Bottom floor boards (3 planks)
        for fi in range(3):
            fy = -sy * 0.32 + fi * (sy * 0.32)
            b.block(f"{tag}_Floor_{fi}", (0.0, fy, 1.8), (sx - 4.0, sy * 0.30, 3.0), mat="DarkOakAAA", bevel_cm=0.25, segments=1)
        # 4 internal chamfered corner posts
        for cx_s in (-1.0, 1.0):
            for cy_s in (-1.0, 1.0):
                b.plank(f"{tag}_Post_{int(cx_s+2)}_{int(cy_s+2)}", (cx_s * (sx * 0.5 - 3.4), cy_s * (sy * 0.5 - 3.4), sz * 0.5), (5.4, 5.4, sz), mat="DarkOakAAA", wear=0.08, endgrain=False)
                # Thin crisp iron L-corner protectors top & bottom
                for cz_c in (4.5, sz - 4.5):
                    b.block(f"{tag}_CorX_{int(cx_s+2)}_{int(cy_s+2)}_{int(cz_c)}", (cx_s * (sx * 0.5 - 3.6), cy_s * (sy * 0.5 + 0.5), cz_c), (8.8, 0.95, 4.2), mat="ForgedIronAAA", bevel_cm=0.14, segments=1)
                    b.block(f"{tag}_CorY_{int(cx_s+2)}_{int(cy_s+2)}_{int(cz_c)}", (cx_s * (sx * 0.5 + 0.5), cy_s * (sy * 0.5 - 3.6), cz_c), (0.95, 8.8, 4.2), mat="ForgedIronAAA", bevel_cm=0.14, segments=1)
                    b.bolt((cx_s * (sx * 0.5 - 6.0), cy_s * (sy * 0.5 + 1.1), cz_c), axis="Y", radius_cm=0.72, height_cm=0.55, mat="WornSteelAAA")
                    b.bolt((cx_s * (sx * 0.5 + 1.1), cy_s * (sy * 0.5 - 6.0), cz_c), axis="X", radius_cm=0.72, height_cm=0.55, mat="WornSteelAAA")
        # 4 spaced horizontal chamfered oak slats on all 4 walls (real 1.5 cm gaps between slats!)
        for si in range(4):
            sz_s = 5.2 + si * 9.8
            mat_s = "HewnOakAAA" if (si in (1, 2)) else "DarkOakAAA"
            for cy_s in (-1.0, 1.0):
                b.block(f"{tag}_SlatX_{int(cy_s+2)}_{si}", (0.0, cy_s * (sy * 0.5 - 1.1), sz_s), (sx, 2.2, 7.6), mat=mat_s, bevel_cm=0.28, segments=1)
            for cx_s in (-1.0, 1.0):
                b.block(f"{tag}_SlatY_{int(cx_s+2)}_{si}", (cx_s * (sx * 0.5 - 1.1), 0.0, sz_s), (2.2, sy - 4.4, 7.6), mat=mat_s, bevel_cm=0.28, segments=1)
        # Diagonal brace across front & back
        for cy_s in (-1.0, 1.0):
            b.beam(f"{tag}_Brace_{int(cy_s+2)}", (-sx * 0.42, cy_s * (sy * 0.5 + 0.2), 5.5), (+sx * 0.42, cy_s * (sy * 0.5 + 0.2), sz - 5.5), 1.8, 4.6, mat="DarkOakAAA", wear=0.06, endgrain=False)
        # Half-open askew wooden lid boards covering rear half (reveals 3D quarry ore & steel wedges inside!)
        b.block(f"{tag}_LidA", (-12.0, +4.0, sz + 1.2), (sx * 0.52, sy + 2.0, 2.4), mat="HewnOakAAA", rot_deg=(0.0, 0.0, -5.0), bevel_cm=0.28, segments=1)
        b.block(f"{tag}_LidB", (+14.0, +16.0, sz + 2.8), (sx * 0.48, sy * 0.42, 2.4), mat="DarkOakAAA", rot_deg=(12.0, -6.0, 16.0), bevel_cm=0.28, segments=1)
        # Real 3D fractured quarry ore chunks + forged steel rock-splitting wedges & chisel inside open half!
        ore_in = [
            (+16.0, -8.0, 13.0, (11.0, 9.5, 9.0)),
            (+24.0, +2.0, 15.0, (10.0, 11.0, 10.0)),
            (+8.0, -12.0, 12.0, (9.5, 8.5, 8.0)),
            (+18.0, -3.0, 23.0, (10.5, 9.0, 8.5)),
            (+6.0,  -4.0, 19.0, (8.5, 9.0, 8.0)),
        ]
        for oi, (ox, oy, oz, rads) in enumerate(ore_in):
            add_faceted_rock(b, f"{tag}_Ore_{oi}", (ox, oy, oz), rads, mat="CavOre" if (oi % 2 == 0) else "LimestoneAAA", rot_deg=(oi * 27.0, oi * 19.0, oi * 53.0), seed_off=oi * 2.1, subdiv=2)
        # Forged steel quarry splitting wedges & pry-chisel sticking visibly out of the open crate!
        for wi, (wx, wy, wz, rot_w) in enumerate(((+20.0, -14.0, 31.0, (16.0, -24.0, 22.0)), (+10.0, -16.0, 29.0, (-12.0, -32.0, -18.0)))):
            b.block(f"{tag}_Wedge_{wi}", (wx, wy, wz), (4.2, 4.2, 18.0), mat="WornSteelAAA", rot_deg=rot_w, bevel_cm=0.5, segments=1)
        b.beam(f"{tag}_ChiselRod", (+2.0, -15.0, 16.0), (+28.0, -10.0, 44.0), 2.0, 2.0, mat="WornSteelAAA", wear=0.0, endgrain=False)

        # Braided hemp lashing rope wrapped cleanly around the crate perimeter (both sides + top knot!)
        rope_loop = [
            (-16.0, -sy * 0.5 - 1.6, 2.0), (-16.0, -sy * 0.5 - 1.6, sz + 2.8),
            (-16.0, +sy * 0.5 + 1.6, sz + 2.8), (-16.0, +sy * 0.5 + 1.6, 2.0),
            (-16.0, -sy * 0.5 - 1.6, 2.0),
        ]
        b.tube(f"{tag}_RopeLash", rope_loop, radius_cm=1.15, mat="RopeHempAAA", sides=8)
        b.ring_torus(f"{tag}_RopeKnot", (-16.0, -4.0, sz + 3.6), 2.8, 1.15, mat="RopeHempAAA", axis="Z", major_segs=10, minor_segs=6)
        b.pop_xform()

    add_slatted_tool_crate("SB2_CrateTop", (+44.0, -15.0, 70.6), (74.0, 50.0, 40.0), yaw_deg=+16.0)

    # 5) Neatly Folded Watertight Oilskin Rain Tarp Bundle resting cleanly atop Rear Keg (-18, -44, Z=79..91)
    #    (strictly clear of CrateBot & CrateTop -> ZERO cloth/crate intersection!)
    bm_tarp = bmesh.new()
    nu, nv = 18, 16
    x_min, x_max = -40.0, +4.0
    y_min, y_max = -66.0, -22.0
    top_grid = []
    bot_grid = []
    t_thick = 0.80
    for iv in range(nv + 1):
        fv = iv / float(nv)
        row_t, row_b = [], []
        for iu in range(nu + 1):
            fu = iu / float(nu)
            tx = x_min + fu * (x_max - x_min)
            ty = y_min + fv * (y_max - y_min)
            d_keg = math.hypot((tx + 18.0) / 25.0, (ty + 44.0) / 25.0)
            # Snug draped rain cap hugging top rim of BarrelSide (Z~88) and draping cleanly down 28 cm over its rim!
            if d_keg <= 0.82:
                h_base = 91.5 - 1.5 * (d_keg ** 2)
                edge_drop = 0.0
            else:
                t_dr = min(1.0, (d_keg - 0.82) / 0.36)
                h_base = 90.0 - 34.0 * (t_dr ** 1.35)
                edge_drop = t_dr
            ang_k = math.atan2(ty + 44.0, tx + 18.0)
            fold = (1.6 * math.sin(ang_k * 7.0 + 0.6) + 0.9 * math.cos(ang_k * 11.0)) * (0.15 + 0.85 * edge_drop)
            tz = max(54.0, h_base + fold)
            r_flare = 1.0 + 0.08 * edge_drop
            tx_d = -18.0 + (tx + 18.0) * r_flare
            ty_d = -44.0 + (ty + 44.0) * r_flare
            row_t.append(bm_tarp.verts.new(pg.cm(b.to_asset_cm((tx_d, ty_d, tz)))))
            row_b.append(bm_tarp.verts.new(pg.cm(b.to_asset_cm((tx_d, ty_d, tz - t_thick)))))
        top_grid.append(row_t)
        bot_grid.append(row_b)
    for iv in range(nv):
        for iu in range(nu):
            bm_tarp.faces.new((top_grid[iv][iu], top_grid[iv][iu + 1], top_grid[iv + 1][iu + 1], top_grid[iv + 1][iu]))
            bm_tarp.faces.new((bot_grid[iv][iu], bot_grid[iv + 1][iu], bot_grid[iv + 1][iu + 1], bot_grid[iv][iu + 1]))
    for iu in range(nu):
        bm_tarp.faces.new((top_grid[0][iu], bot_grid[0][iu], bot_grid[0][iu + 1], top_grid[0][iu + 1]))
        bm_tarp.faces.new((top_grid[nv][iu + 1], bot_grid[nv][iu + 1], bot_grid[nv][iu], top_grid[nv][iu]))
    for iv in range(nv):
        bm_tarp.faces.new((top_grid[iv + 1][0], bot_grid[iv + 1][0], bot_grid[iv][0], top_grid[iv][0]))
        bm_tarp.faces.new((top_grid[iv][nu], bot_grid[iv][nu], bot_grid[iv + 1][nu], top_grid[iv + 1][nu]))
    bmesh.ops.recalc_face_normals(bm_tarp, faces=bm_tarp.faces)
    m_tarp = bpy.data.meshes.new("SB2_CanvasTarp")
    bm_tarp.to_mesh(m_tarp)
    bm_tarp.free()
    o_tarp = bpy.data.objects.new("SB2_CanvasTarp", m_tarp)
    bpy.context.collection.objects.link(o_tarp)
    o_tarp.data.materials.append(b.mats["CanvasTarpAAA"])
    b._bake_smooth(o_tarp, 65.0)
    b._uv_box(o_tarp, long_axis=0)
    b.parts.append(o_tarp)

    # 6) 2 Organic Slumped & Cinched Burlap Ore/Lime Sacks (cleanly tucked at front-left of staging pallet!)
    def add_burlap_sack(tag, pos, radii, rot_deg=(0.0, 0.0, 0.0), seed_off=0.0):
        rx, ry, rz = radii
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
        sd = 19.4 + seed_off
        for v in bm.verts:
            p = v.co
            if p.z > 0.58:
                neck_t = (p.z - 0.58) / 0.42
                pinch = 0.34 + 0.24 * (neck_t ** 1.4)
            else:
                pinch = 1.0 + 0.16 * max(0.0, -p.z)
            fold = 1.0 + 0.09 * math.sin(math.atan2(p.y, p.x) * 5.0 + p.z * 4.0 + sd) + 0.05 * math.cos(p.z * 9.0 + sd)
            z_flat = -0.82 if p.z < -0.78 else p.z
            v.co = Vector((p.x * rx * pinch * fold, p.y * ry * pinch * fold, (z_flat + 0.82) * rz * 0.55))
        c_vec = Vector(pos)
        rot_m = Euler((math.radians(rot_deg[0]), math.radians(rot_deg[1]), math.radians(rot_deg[2])), "XYZ").to_matrix()
        for v in bm.verts:
            p_cm = c_vec + (rot_m @ v.co)
            v.co = pg.cm(b.to_asset_cm((p_cm.x, p_cm.y, p_cm.z)))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new(tag)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(tag, mesh)
        bpy.context.collection.objects.link(obj)
        obj.data.materials.append(b.mats["Burlap"])
        b._bake_smooth(obj, 48.0)
        b._uv_box(obj, long_axis=2)
        b.parts.append(obj)
        b.push_xform(pos, rot_deg)
        b.ring_torus(f"{tag}_Tie", (0.0, 0.0, rz * 0.78), min(rx, ry) * 0.36, 1.4, mat="RopeHempAAA", axis="Z", major_segs=14, minor_segs=6)
        b.pop_xform()

    add_burlap_sack("SB2_SackA", (-34.0, +34.0, 13.6), (25.0, 21.0, 68.0), rot_deg=(-8.0, 5.0, 18.0), seed_off=1.1)
    add_burlap_sack("SB2_SackB", ( +2.0, +42.0, 13.6), (24.0, 20.0, 60.0), rot_deg=(7.0, -9.0, -32.0), seed_off=2.4)

    # 7) Leaning Forged Quarry Pickaxe & Octagonal Steel Crowbar (tucked cleanly against Main Barrel, ZERO crate occlusion!)
    b.push_xform((-94.0, +8.0, 13.6), (-12.0, +16.0, 28.0))
    b.lathe("SB2_PickHandle", (0.0, 0.0, 44.0), [(-44.0, 1.9), (0.0, 2.2), (+44.0, 2.5)], mat="HewnOakAAA", axis="Z", sides=10)
    b.block("SB2_PickEye", (0.0, 0.0, 84.0), (8.2, 5.8, 8.4), mat="ForgedIronAAA", bevel_cm=0.45, segments=1)
    b.beam("SB2_PickSpikeA", (0.0, 0.0, 84.0), (-26.0, 0.0, 77.0), 3.8, 2.4, mat="ForgedIronAAA", wear=0.0, endgrain=False)
    b.beam("SB2_PickSpikeB", (0.0, 0.0, 84.0), (+24.0, 0.0, 78.0), 4.8, 1.6, mat="WornSteelAAA", wear=0.0, endgrain=False)
    b.pop_xform()

    # Heavy octagonal steel quarry prybar leaning neatly beside far-right deck edge (100% clear of crates!)
    b.beam("SB2_PryBar", (+104.0, -28.0, 13.6), (+92.0, -44.0, 108.0), 2.4, 2.4, mat="WornSteelAAA", wear=0.0, endgrain=False)

    # Coiled braided hemp rope stack resting on deck corner
    for ri in range(4):
        b.ring_torus(f"SB2_RopeCoil_{ri}", (+88.0, -48.0, 15.6 + ri * 2.9), 16.5 - ri * 1.3, 1.8, mat="RopeHempAAA", axis="Z", major_segs=18, minor_segs=6)

    b.add_collider((0.0, 0.0, 56.0), (222.0, 158.0, 114.0))
    return finish_vdv2_aaa(b, out_dir, lod_ratios=(1.0, 0.55))


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    # Remove retired SM_CAV_ExtBrazier_V2 FBXs (replaced by HedgeMaze SM_HM_A35_CryptBrazier!)
    for old_f in OUT_DIR.glob("SM_CAV_ExtBrazier_V2*.fbx"):
        old_f.unlink()

    gz_local = build_r60_terrain_sampler()
    ex, ey = ENTRANCE_LOCAL_XY
    ez = gz_local(ex + 290.0, ey) - 1.0
    cart_pose = compute_cart_parking_pose(gz_local, ez)

    builders = [
        ("SM_CAV_ExtAdit_V2",      lambda d: build_ext_adit_v2(d, gz_local, ez)),
        ("SM_CAV_ExtMineCart_V2",  build_ext_minecart_v2),
        ("SM_CAV_ExtLantern_V2",   build_ext_lantern_v2),
        ("SM_CAV_ExtSupplyBay_V2", build_ext_supply_bay_v2),
    ]
    manifest = {
        "anchor_local_xy": [ex, ey],
        "anchor_ez": round(ez, 2),
        "cart_rail_pose": cart_pose,
        "meshes": [],
    }
    for mname, fn in builders:
        clear_scene()
        info = fn(OUT_DIR)
        manifest["meshes"].append(info)
        print(
            f"[CAV-ENT-V2] {info['name']:26s} | tris={info['lods'][0]['triangles']:6d} | "
            f"size_cm={info['size_cm']} | mats={len(info['materials'])}",
            flush=True,
        )

    mpath = OUT_DIR / "entrance-v2-manifest.json"
    mpath.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"CAVERN_ENTRANCE_V2_BLENDER_DONE -> {mpath} | cart_pose={cart_pose}", flush=True)


if __name__ == "__main__":
    main()
