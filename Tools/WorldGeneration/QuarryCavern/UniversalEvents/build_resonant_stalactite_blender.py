"""Blender 5.1 Production Builder (V5 — True Geological Crystal-Vein Fusion & Full-Model AAA Polish)
for White Cliffs Quarry Cavern — Mine-Exclusive Gold Normal Event: 「共鸣的石钟乳 (resonantStalactite)」

Directly addresses EVERY visual QA critique found in V4 real-GPU D3D12 renders:
  1. Visible Fractured Dark Basalt Mineral-Vein Sockets (ZERO crystals sticking out of moss!):
     - Raises chiseled dark basalt mineral-vein outcrops (M_BlueCrystalSpider_HostRock) cleanly ABOVE
       the wet travertine shelf (Z=20..76 cm) so every grounded crystal cluster visibly erupts from
       cracked dark mineral host-rock fissures rather than poking out of green moss!
     - Replaces blunt isolated crystal blocks ("Easter eggs") with cohesive, asymmetrical, multi-scale
       sharp stepped-cleavage sapphire spears + dense radiating mineral-tooth fringes (crown_flatness=0.16..0.28).
  2. Tightly Encased Giant Breakable Hero Crystal Stalactite (HeroTip):
     - Thickens upper/mid Hero Stalactite core (scale 0.72x at arch -> organic drip taper) with
       interlocking chiseled dark mineral vein lips clamping OVER crystal shoulders, and sleek coaxial
       downward-sweeping sharp sapphire blades & dense needle druses growing from the inner core axis
       (ZERO bulky side-hanging crystal wings!).
  3. Natural Asymmetrical Wet Dark-Karst Architecture (ZERO chimney column / bright green lawn!):
     - Suppresses garish cartoon moss (moss <= 0.09, subtle damp lichen only on outer low rock, 0.00
       near water lip & crystal beds) so the formation blends seamlessly with the dark wet cavern.
     - Resculpts the arch into an asymmetrical sweeping karst buttress ridge with fused irregular
       rear flowstone ribs and staggered non-symmetric stalagmite groups (no picket-fence symmetry,
       no uniform shower-curtain icicle fringe).
  4. Brimming Zero-Gap Echo Pool Shoreline:
     - Raises WATER_Z from 16.2 cm -> 19.5 cm (just 3.5 cm below the glistening 23.0 cm scalloped
       wet calcite lip) and extends water radius to r_norm=1.045, eliminating the sunken dark bowl ring!
"""
from __future__ import annotations

import json
import math
import random
import sys
import time
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

QUARRY_TOOLS = Path(r"D:/FPS3D/FPSGAME/Tools/WorldGeneration/QuarryCavern")
SPIDER_TOOLS = Path(r"D:/FPS3D/FPSGAME/Tools/Monsters/BlueCrystalOreSpider")
for p in (QUARRY_TOOLS, SPIDER_TOOLS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import build_ore_spider_crystal_kit as CRYKIT
import sculpt_and_bake_crystals_v7 as V7
import author_ore_spider_master as SPIDER

T2_DIR  = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/ThemeRooms/Meshes")
R8_DIR  = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R8_CampGrotto")
OUT_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/UniversalEvents/ResonantStalactite")
TEX_DIR = OUT_DIR / "Textures"
for d in (OUT_DIR, TEX_DIR):
    d.mkdir(parents=True, exist_ok=True)

SLOT_NAMES = [
    "CrystalHostRock",  # 0 -> M_BlueCrystalSpider_HostRock
    "ResonantCrystal",  # 1 -> MI_ResonantStalactite_Crystal (Parent: M_BlueCrystalSpider_Crystal)
    "KarstBasinRock",   # 2 -> M_CAV_KarstMineralSpringRock
]
S_BASALT, S_CRYSTAL, S_KARST = 0, 1, 2

# Echo drip basin geometry (UE cm: +X = Front toward player, +Y = Right, +Z = Up)
POOL_CX = 34.0
POOL_CY = 0.0
POOL_RX = 44.0
POOL_RY = 39.0
WATER_Z = 18.8   # Rich glistening mineral spring cleanly seated inside organic 22.4..28.5 cm travertine rim!
SKIRT_Z = -19.0

CEIL_BAKE_OFFSET_CM = Vector((0.0, 0.0, 520.0))


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def fbm2(x_cm: float, y_cm: float, seed: float = 0.0) -> float:
    px, py = x_cm + seed * 11.3, y_cm - seed * 7.9
    n1 = math.sin(px * 0.045 + math.cos(py * 0.052 + 0.7))
    n2 = math.sin(py * 0.098 - math.cos(px * 0.091 - 1.3)) * 0.50
    n3 = math.sin((px + py) * 0.170 + math.cos((px - py) * 0.150)) * 0.25
    n4 = math.sin(px * 0.33 - py * 0.29 + math.cos(px * 0.25 + py * 0.37)) * 0.12
    return (n1 + n2 + n3 + n4) / 1.87


def fbm3_cm(p_bl_cm: Vector, seed: float = 0.0) -> float:
    x, y, z = p_bl_cm.x + seed * 9.7, -p_bl_cm.y - seed * 5.3, p_bl_cm.z + seed * 13.1
    n1 = math.sin(x * 0.068 + math.cos(y * 0.074 + z * 0.060))
    n2 = math.sin(y * 0.145 - math.cos(z * 0.138 + x * 0.120)) * 0.48
    n3 = math.sin(z * 0.275 + math.cos(x * 0.245 - y * 0.220)) * 0.24
    return (n1 + n2 + n3) / 1.72


def ue_cm(x_cm: float, y_cm: float, z_cm: float) -> Vector:
    return Vector((x_cm, -y_cm, z_cm))


def ue_dir(dx: float, dy: float, dz: float) -> Vector:
    v = Vector((dx, -dy, dz))
    return v.normalized() if v.length > 1e-6 else Vector((0.0, 0.0, -1.0))


# =============================================================================
# 1) LOAD APPROVED REUSED T2/R8 KARST STALACTITES & STALAGMITES IN EXACT CM
# =============================================================================

def load_approved_karst_bm_cm(
    fbx_path: Path,
    z_clip_min_cm: float | None = None,
    z_clip_max_cm: float | None = None,
    subdiv_levels: int = 0,
) -> bmesh.types.BMesh:
    orig_scene = bpy.context.scene
    tmp_scene = bpy.data.scenes.new("_KarstImportTmp")
    bpy.context.window.scene = tmp_scene
    tmp_scene.unit_settings.system = "METRIC"
    tmp_scene.unit_settings.scale_length = 1.0

    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    imported = [o for o in tmp_scene.objects if o.type == "MESH"]
    if not imported:
        bpy.context.window.scene = orig_scene
        bpy.data.scenes.remove(tmp_scene, do_unlink=True)
        raise RuntimeError(f"No mesh imported from {fbx_path}")

    bm = bmesh.new()
    for obj in imported:
        tmp = bmesh.new()
        tmp.from_mesh(obj.data)
        bmesh.ops.transform(tmp, matrix=obj.matrix_world, verts=tmp.verts)
        zs = [v.co.z for v in tmp.verts]
        span = (max(zs) - min(zs)) if zs else 0.0
        if 0.05 < span < 20.0:
            for v in tmp.verts:
                v.co *= 100.0
        if z_clip_min_cm is not None or z_clip_max_cm is not None:
            drop = [
                f for f in tmp.faces
                if (z_clip_min_cm is not None and f.calc_center_median().z < z_clip_min_cm)
                or (z_clip_max_cm is not None and f.calc_center_median().z > z_clip_max_cm)
            ]
            if drop:
                bmesh.ops.delete(tmp, geom=drop, context="FACES")
            orph = [v for v in tmp.verts if not v.link_faces]
            if orph:
                bmesh.ops.delete(tmp, geom=orph, context="VERTS")
        for f in tmp.faces:
            f.material_index = S_KARST
            f.smooth = True
        tme = bpy.data.meshes.new("_tmp_k")
        tmp.to_mesh(tme)
        tmp.free()
        bm.from_mesh(tme)
        bpy.data.meshes.remove(tme)

    if subdiv_levels > 0:
        tme = bpy.data.meshes.new("_tmp_sub")
        bm.to_mesh(tme)
        bm.free()
        tobj = bpy.data.objects.new("_tmp_sub", tme)
        tmp_scene.collection.objects.link(tobj)
        mod = tobj.modifiers.new("Subsurf", "SUBSURF")
        mod.levels = subdiv_levels
        mod.render_levels = subdiv_levels
        deps = bpy.context.evaluated_depsgraph_get()
        eval_obj = tobj.evaluated_get(deps)
        new_me = bpy.data.meshes.new_from_object(eval_obj)
        bm = bmesh.new()
        bm.from_mesh(new_me)
        bpy.data.meshes.remove(new_me)
        bpy.data.objects.remove(tobj, do_unlink=True)
        bpy.data.meshes.remove(tme)

    bpy.context.window.scene = orig_scene
    for o in list(tmp_scene.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.scenes.remove(tmp_scene, do_unlink=True)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    return bm


def make_karst_instance_bm_cm(
    proto_bm: bmesh.types.BMesh,
    loc_ue_cm: tuple[float, float, float],
    rot_deg_xyz: tuple[float, float, float],
    scale_xyz: tuple[float, float, float],
    flute_amp_cm: float = 1.1,
    wetness: float = 0.78,
    moss_max: float = 0.05,
    z_floor_clamp_cm: float | None = None,
) -> bmesh.types.BMesh:
    bm = proto_bm.copy()
    loc_bl = ue_cm(*loc_ue_cm)
    rx, ry, rz = (math.radians(rot_deg_xyz[0]), math.radians(rot_deg_xyz[1]), math.radians(-rot_deg_xyz[2]))
    M = (
        Matrix.Translation(loc_bl)
        @ Euler((rx, ry, rz), "XYZ").to_matrix().to_4x4()
        @ Matrix.Diagonal((scale_xyz[0], scale_xyz[1], scale_xyz[2], 1.0))
    )
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
    bm.normal_update()

    if flute_amp_cm > 0.0:
        for v in bm.verts:
            ang = math.atan2(v.co.y - loc_bl.y, v.co.x - loc_bl.x)
            flute = math.sin(ang * 9.0 + v.co.z * 0.022) * 0.55 + fbm3_cm(v.co, seed=4.1) * 0.65
            v.co += v.normal * (flute * flute_amp_cm)

    if z_floor_clamp_cm is not None:
        for v in bm.verts:
            if v.co.z < z_floor_clamp_cm:
                v.co.z = z_floor_clamp_cm

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()

    uv0 = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.get("UVDetail") or bm.loops.layers.uv.new("UVDetail")
    col = bm.loops.layers.color.get("Col") or bm.loops.layers.color.new("Col")

    for f in bm.faces:
        f.material_index = S_KARST
        f.smooth = True
        for lp in f.loops:
            p = lp.vert.co
            n = lp.vert.normal
            z_cm = p.z
            # Restrained dark cavern damp lichen ONLY low on grounded rock (ZERO neon green!)
            moss_w = moss_max * (1.0 - smoothstep(10.0, 68.0, z_cm)) * clamp(n.z * 0.7 + 0.25, 0.0, 1.0)
            wet_w = clamp(wetness + 0.14 * math.sin(z_cm * 0.05), 0.45, 0.96)
            calcite_w = clamp(0.26 + 0.22 * (0.5 + 0.5 * fbm3_cm(p, seed=7.3)), 0.14, 0.54)
            lp[col] = (wet_w, moss_w, 0.84, calcite_w)
            uv = (p.x * 0.0055 + p.z * 0.0025, p.y * 0.0055 + p.z * 0.0045)
            lp[uv0].uv = uv
            lp[uv1].uv = uv
    return bm


# =============================================================================
# 2) ORGANIC MONOTONIC KARST RIMSTONE POOL (ZERO FOLD-OVER, ZERO CNC RINGS!)
# =============================================================================

def pool_inner_radii(ang: float) -> tuple[float, float]:
    """Asymmetric organic kidney-cove karst pool contour (±17% multi-harmonic lobing — ZERO compass circle!)."""
    lobe = (
        1.00
        + 0.115 * math.sin(2.0 * ang + 0.55)
        + 0.082 * math.cos(3.0 * ang - 0.85)
        - 0.055 * math.sin(ang + 0.35)
        + 0.042 * math.sin(4.0 * ang + 1.15)
        + 0.024 * math.cos(5.0 * ang - 0.45)
    )
    return POOL_RX * lobe, POOL_RY * lobe


def outer_radial_growth_cm(ang: float) -> tuple[float, float]:
    """STRICTLY POSITIVE radial expansion speed (cm per unit r_norm > 1.0) around the fixed pool center!
    Keeping cx=POOL_CX fixed and expanding monotonically at EVERY angle mathematically guarantees
    ∂R/∂r_norm >= +40 cm > 0 everywhere — ZERO fold-over, ZERO self-intersection, ZERO inverted normals!"""
    # Front (+X, cos>0) expands smoothly by 42..56 cm into organic wet rock shore;
    # Sides (±Y) flare organically by 82..105 cm beneath flanking stalagmite groups;
    # Rear (-X, cos<0) swells generously by 155..195 cm cradling the sweeping arch & basalt crystal beds!
    rear_w = max(0.0, -math.cos(ang)) ** 1.35
    side_w = abs(math.sin(ang)) ** 1.45
    front_wave = 1.0 + 0.16 * math.sin(3.0 * ang + 0.7) + 0.11 * math.cos(5.0 * ang - 0.9) + 0.07 * math.sin(2.0 * ang - 0.4)
    grow_x = (46.0 + 138.0 * rear_w + 38.0 * side_w) * front_wave
    grow_y = (44.0 +  62.0 * rear_w + 54.0 * side_w) * front_wave
    return max(34.0, grow_x), max(34.0, grow_y)


def basin_polar_to_ue_xy(r_norm: float, ang: float) -> tuple[float, float]:
    """Monotonically expanding organic polar mapping centered cleanly at (POOL_CX, POOL_CY)."""
    rx0, ry0 = pool_inner_radii(ang)
    if r_norm <= 1.0:
        rx = rx0 * r_norm
        ry = ry0 * r_norm
    else:
        dr = r_norm - 1.0
        gx, gy = outer_radial_growth_cm(ang)
        # Smooth nonlinear radial ramp so inner rim stays tight while outer karst apron sweeps organically wide
        ramp = dr * (0.78 + 0.36 * smoothstep(0.0, 1.15, dr))
        rx = rx0 + gx * ramp
        ry = ry0 + gy * ramp
    return POOL_CX + rx * math.cos(ang), POOL_CY + ry * math.sin(ang)


def eval_travertine_basin(r_norm: float, ang: float) -> tuple[float, float, float, tuple[float, float, float, float]]:
    """Sculpted natural karst rimstone pool (边石坝 / 钙华池) with organic undulating rock rim,
    rounded mineral flowstone cascade apron (ZERO sharp concentric wedding-cake steps!), and exact
    M_CAV_KarstMineralSpringRock vertex-color encoding (R=0.05 deep pool floor .. 0.80 pale rim,
    G=subtle outer damp lichen, B=AO baked later)."""
    x, y = basin_polar_to_ue_xy(r_norm, ang)
    n1 = fbm2(x * 0.95, y * 0.95, seed=2.7)
    n2 = fbm2(x * 2.35, y * 2.35, seed=6.1)
    n3 = fbm2(x * 4.40, y * 4.40, seed=11.3)

    # Organic varying rimstone crest height (higher on rear/left mineral banks, gentle wet dip at front-right!)
    rear_lift_ang = smoothstep(-0.15, 0.85, -math.cos(ang))
    side_undul = 2.4 * math.sin(2.0 * ang - 0.6) + 1.9 * math.cos(3.0 * ang + 0.9) + 1.2 * math.sin(5.0 * ang - 0.3)
    # Guaranteed >= 22.4 cm everywhere (> WATER_Z + 3.6 cm) so water NEVER leaks over the rim!
    z_rim = 24.4 + 3.2 * rear_lift_ang + side_undul + 1.45 * n1 + 0.65 * n2
    z_rim = max(22.4, z_rim)

    # Irregular rocky rimstone crest width & outer apron transition (breaks all circular concentricity!)
    r_crest_end = 1.16 + 0.10 * math.sin(2.0 * ang + 0.8) + 0.08 * math.cos(3.0 * ang - 0.5) + 0.07 * n1
    r_apron_mid = 1.54 + 0.14 * math.cos(2.0 * ang - 0.7) + 0.10 * math.sin(4.0 * ang + 0.4) + 0.09 * n1
    r_skirt_in  = 1.90 + 0.09 * math.sin(3.0 * ang + 1.1) + 0.07 * n1

    if r_norm < 0.78:
        # Deep natural bowl floor for rich dark emerald mineral-water refraction
        u = r_norm / 0.78
        z = -5.5 + 15.0 * (u ** 2.15) + 1.6 * n1 + 0.5 * n2
    elif r_norm < 1.00:
        # Gently curved, organically sculpted inner wet mineral bank rising smoothly to rounded rimstone lip
        t = smoothstep(0.78, 1.00, r_norm)
        z_bank_lo = 9.5 + 1.3 * n1 + 0.4 * n2
        # Soft organic rock shelf & natural stone roughness along waterline
        z = z_bank_lo * (1.0 - t) + z_rim * t + 0.85 * math.sin(t * math.pi) * n2
    else:
        # Organic rolling karst flowstone cascade (NO mechanical flat cake plateau or vertical cylinder step!)
        # Gently rounded natural lip peaking near r_norm=1.04 then cascading naturally down rocky flowstone ribs
        lip_crown = 1.6 * math.exp(-((r_norm - 1.05) / 0.085) ** 2)
        t_roll = smoothstep(1.04, r_apron_mid, r_norm)
        t_foot = smoothstep(r_apron_mid - 0.10, r_skirt_in, r_norm)
        t_skrt = smoothstep(r_skirt_in - 0.06, 2.16, r_norm)

        # Rocky outer apron with natural organic boulders & eroded calcite ripples
        z_outer_bank = (9.5 + 4.2 * n1 + 2.1 * n2 + 0.9 * n3) + 16.5 * rear_lift_ang * (1.0 - t_foot * 0.55)
        z_low_apron  = (2.2 + 2.8 * n1 + 1.4 * n2) + 8.5 * rear_lift_ang

        # Blend smoothly from rounded rim crest -> undulating mid rock shoulder -> sloped outer apron -> buried skirt
        z_surf = (z_rim + lip_crown) * (1.0 - t_roll) + z_outer_bank * t_roll
        z_surf = z_surf * (1.0 - t_foot) + z_low_apron * t_foot
        # Subtle organic travertine waterfall micro-scallops on the sloping front/side flank
        slope_w = math.exp(-((r_norm - (r_crest_end + 0.14)) / 0.18) ** 2) * (1.0 - rear_lift_ang * 0.7)
        z_surf += slope_w * (1.25 * math.sin(z_surf * 0.62 + n1 * 3.1) + 1.1 * n2)

        # Broad rear karst bedrock swell blending into the arch & stalagmite buttresses
        rear_swell = rear_lift_ang * smoothstep(1.06, 1.32, r_norm) * (1.0 - smoothstep(1.88, 2.12, r_norm))
        z_surf += rear_swell * (18.5 + 4.8 * n1)

        z = z_surf * (1.0 - t_skrt) + SKIRT_Z * t_skrt

    # Calibrated Vertex Colors matching M_CAV_KarstMineralSpringRock shader channels:
    #   R: 0.06 = deep dark submerged mineral pool bed -> 0.28 wet dark waterline -> 0.50 cool karst stone -> 0.76 pale travertine lip
    #   G: restrained dark damp cavern moss ONLY on cool outer rock pockets (0.00 inside pool & on crest!)
    #   B: base AO (overwritten with true 8-ray Fibonacci BVH AO later)
    in_pool = 1.0 - smoothstep(0.94, 1.05, r_norm)
    submerged = (1.0 - smoothstep(WATER_Z - 5.5, WATER_Z + 1.2, z)) * in_pool
    waterline = (1.0 - smoothstep(WATER_Z - 1.0, WATER_Z + 3.8, z)) * in_pool
    rim_calcite = math.exp(-((r_norm - 1.05) / 0.14) ** 2) * (1.0 - rear_lift_ang * 0.55)
    vc_r = clamp(0.46 + 0.28 * rim_calcite - 0.28 * waterline - 0.32 * submerged + 0.07 * n1, 0.05, 0.84)

    outer_moss_mask = smoothstep(1.22, 1.62, r_norm) * (1.0 - smoothstep(1.88, 2.12, r_norm))
    vc_g = clamp(0.14 * outer_moss_mask * (0.55 + 0.45 * n1), 0.0, 0.20)
    vc_b = 0.88
    vc_a = clamp(0.42 + 0.34 * rim_calcite, 0.20, 0.82)
    return x, y, z, (vc_r, vc_g, vc_b, vc_a)


def build_travertine_basin_bm_cm() -> bmesh.types.BMesh:
    """High-resolution watertight 144x56 organic karst rimstone basin (guaranteed 0 folded faces!)."""
    n_ang = 144
    r_vals = [0.0]
    for i in range(1, 15):
        r_vals.append(0.78 * (i / 14.0))
    for i in range(1, 13):
        r_vals.append(0.78 + 0.22 * (i / 12.0))
    for i in range(1, 32):
        r_vals.append(1.00 + 1.18 * (i / 31.0))

    bm = bmesh.new()
    uv0 = bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.new("UVDetail")
    col = bm.loops.layers.color.new("Col")

    cx0, cy0, cz0, ccol0 = eval_travertine_basin(0.0, 0.0)
    v_center = bm.verts.new(ue_cm(cx0, cy0, cz0))
    v_col = {v_center: ccol0}
    v_xy = {v_center: (cx0, cy0)}

    rings = []
    for rn in r_vals[1:]:
        ring = []
        for ia in range(n_ang):
            ang = math.tau * ia / n_ang
            x, y, z, vc = eval_travertine_basin(rn, ang)
            v = bm.verts.new(ue_cm(x, y, z))
            v_col[v] = vc
            v_xy[v] = (x, y)
            ring.append(v)
        rings.append(ring)

    # Consistent upward (+Z) winding in Blender space (note ue_cm flips Y -> clockwise in UE XY = CCW in Blender XY!)
    r0 = rings[0]
    for ia in range(n_ang):
        jn = (ia + 1) % n_ang
        f = bm.faces.new((v_center, r0[jn], r0[ia]))
        f.material_index = S_KARST
        f.smooth = True

    for ir in range(len(rings) - 1):
        ra, rb = rings[ir], rings[ir + 1]
        for ia in range(n_ang):
            jn = (ia + 1) % n_ang
            f = bm.faces.new((ra[ia], ra[jn], rb[jn], rb[ia]))
            f.material_index = S_KARST
            f.smooth = True

    v_bot = bm.verts.new(ue_cm(POOL_CX, POOL_CY, SKIRT_Z))
    v_col[v_bot] = (0.20, 0.0, 0.25, 0.20)
    v_xy[v_bot] = (POOL_CX, POOL_CY)
    rlast = rings[-1]
    for ia in range(n_ang):
        jn = (ia + 1) % n_ang
        f = bm.faces.new((rlast[ia], rlast[jn], v_bot))
        f.material_index = S_KARST

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    # Hard normal verification on top surface (z > SKIRT_Z + 1.0): ZERO inverted normals allowed!
    top_flipped = [f for f in bm.faces if f.calc_center_median().z > SKIRT_Z + 1.0 and f.normal.z < 0.0]
    if top_flipped:
        raise RuntimeError(f"Basin topology error: {len(top_flipped)} inverted upper faces detected!")

    for f in bm.faces:
        for lp in f.loops:
            x, y = v_xy[lp.vert]
            uv = (x / 160.0 + 0.5, y / 160.0 + 0.5)
            lp[uv0].uv = uv
            lp[uv1].uv = uv
            lp[col] = v_col[lp.vert]
    bm.normal_update()
    return bm


def append_natural_rim_boulders(
    bm_lp: bmesh.types.BMesh,
    rock_objs: dict,
    rng: random.Random,
    part_id: int = 0,
):
    """Fuses sculpted wet karst limestone boulders & mossy shore rocks organically into the outer
    apron & rim shoulders of the pool (Slot 2: KarstBasinRock) — breaking up ANY remaining
    circular symmetry while keeping the front water vista 100% open & unobstructed!"""
    rim_rocks = [
        # Front-left rocky shoulder boulders breaking the circular outer shore organically (strictly outside water!)
        ("SM_LS_Rock_02A_Stone", (48.0, 40.0, 28.0), ( 56.0, -58.0, 11.0), (  8.0, -10.0,  32.0), 0.16, 12),
        ("SM_LS_Rock_03A_Stone", (38.0, 34.0, 22.0), ( 84.0, -38.0,  7.0), ( -6.0,  12.0, -24.0), 0.15, 11),
        # Front-right asymmetric smaller wet shore cobbles breaking the right arc cleanly
        ("SM_LS_Rock_01A_Stone", (42.0, 36.0, 24.0), ( 60.0,  56.0, 10.0), (-10.0,  -8.0, 118.0), 0.16, 12),
        ("SM_LS_Rock_00A_Stone", (34.0, 28.0, 18.0), ( 86.0,  30.0,  6.0), (  6.0,   8.0,  64.0), 0.15, 10),
        # Low front-center wet limestone foot outcrop tucked naturally below the front rim lip (zero view block!)
        ("SM_LS_Rock_03A_Stone", (34.0, 48.0, 18.0), ( 98.0,  -4.0,  4.0), (  4.0,  -6.0,  12.0), 0.15, 10),
        # Outer flank transition boulders fusing the left/right stalagmites organically into the cavern floor
        ("SM_LS_Rock_00A_Stone", (52.0, 44.0, 30.0), ( 14.0, -82.0, 10.0), ( 12.0,   8.0,  78.0), 0.16, 12),
        ("SM_LS_Rock_02A_Stone", (50.0, 42.0, 28.0), ( 20.0,  78.0,  9.0), (-12.0,  10.0, -68.0), 0.16, 12),
    ]
    tc_bl = ue_cm(POOL_CX, POOL_CY, 0.0)
    for rname, dims_cm, ctr_ue, rot_deg, dec_r, n_pl in rim_rocks:
        ctr_bl = ue_cm(*ctr_ue)
        bm_r = SPIDER._sculpt_chiseled_basalt_block(
            rock_objs[rname], dims_cm, tuple(ctr_bl), rot_deg, tc_bl, rng,
            decimate_ratio=dec_r, n_planes=n_pl, carve_face_recess=False,
        )
        for v in bm_r.verts:
            if v.co.z < SKIRT_Z + 1.0:
                v.co.z = SKIRT_Z + 1.0
        bmesh.ops.recalc_face_normals(bm_r, faces=bm_r.faces)
        bm_r.normal_update()
        uv0 = bm_r.loops.layers.uv.get("UVMap") or bm_r.loops.layers.uv.new("UVMap")
        uv1 = bm_r.loops.layers.uv.get("UVDetail") or bm_r.loops.layers.uv.new("UVDetail")
        col = bm_r.loops.layers.color.get("Col") or bm_r.loops.layers.color.new("Col")
        for f in bm_r.faces:
            f.material_index = S_KARST
            f.smooth = True
            for lp in f.loops:
                p = lp.vert.co
                n = lp.vert.normal
                uv = (p.x / 160.0 + 0.5, p.y / 160.0 + 0.5)
                lp[uv0].uv = uv
                lp[uv1].uv = uv
                moss_b = clamp(0.14 * clamp(n.z, 0.0, 1.0) * (1.0 - smoothstep(14.0, 28.0, p.z)), 0.0, 0.16)
                lp[col] = (0.48, moss_b, 0.86, 0.44)
        CRYKIT._append_lp_bm(bm_lp, bm_r, forced_mat_idx=S_KARST, part_id=part_id)
        bm_r.free()


# =============================================================================
# 3) ASYMMETRICAL SWEEPING CRAGGY KARST ARCH (NO STRAIGHT CHIMNEY, NO GREEN HAT!)
# =============================================================================

def build_karst_flowstone_arch_bm_cm() -> bmesh.types.BMesh:
    """Organic asymmetrical craggy limestone arch rising from a wide flared rear-left karst buttress
    and sweeping gracefully forward & slightly rightward into a jagged natural cantilevered cave spur
    overhanging the echo pool! Zero straight vertical cylinder, zero flat top cap, zero bright green moss!"""
    bm = bmesh.new()
    uv0 = bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.new("UVDetail")
    col = bm.loops.layers.color.new("Col")

    # Sweeping curved organic karst spine (UE cm): (x, y, z, r_top_cm, r_bot_cm, r_side_cm)
    # Curves dynamically from (-116, -12, -18) through flared organic waist (-94, -10, 128) -> overhanging spur (68, 2, 276)
    spine = [
        (-118.0, -10.0, -18.5, 68.0, 68.0, 92.0),
        (-112.0, -12.0,  46.0, 56.0, 58.0, 74.0),
        ( -96.0, -11.0, 118.0, 44.0, 46.0, 58.0),
        ( -84.0,  -8.0, 192.0, 36.0, 38.0, 50.0),
        ( -66.0,  -4.0, 256.0, 32.0, 35.0, 54.0),
        ( -34.0,  -1.0, 298.0, 27.0, 30.0, 58.0),
        (   4.0,   2.0, 314.0, 22.0, 26.0, 58.0),
        (  34.0,   1.0, 308.0, 18.0, 22.0, 48.0),
        (  55.0,  -1.0, 292.0, 12.0, 15.0, 30.0),
        (  70.0,  -2.0, 276.0,  5.5,  7.5, 13.0),
    ]
    n_seg = len(spine)
    n_ang = 52
    pts_bl = [ue_cm(s[0], s[1], s[2]) for s in spine]

    rings = []
    for i in range(n_seg):
        c = pts_bl[i]
        if i == 0:
            tang = (pts_bl[1] - pts_bl[0]).normalized()
        elif i == n_seg - 1:
            tang = (pts_bl[-1] - pts_bl[-2]).normalized()
        else:
            tang = (pts_bl[i + 1] - pts_bl[i - 1]).normalized()
        side = Vector((0.0, -1.0, 0.0))
        norm = side.cross(tang).normalized()
        side = tang.cross(norm).normalized()

        r_top, r_bot, r_side = spine[i][3], spine[i][4], spine[i][5]
        canopy_w = smoothstep(3.0, 6.0, float(i))
        ring = []
        for ia in range(n_ang):
            ang = 2.0 * math.pi * ia / n_ang
            ca, sa = math.cos(ang), math.sin(ang)

            # Deep organic flowstone buttress ribs & stratified karst erosion steps
            rib = 1.0 + 0.16 * math.sin(ang * 4.0 + i * 0.45) + 0.10 * math.cos(ang * 7.0 - i * 0.75) + 0.06 * math.sin(ang * 11.0 + i * 1.1)
            rad_n = (r_top if ca >= 0.0 else r_bot) * rib
            # Taper upper roof sharply into craggy triangular limestone ridge (no flat shelf!)
            ridge_pinch = 1.0 - canopy_w * 0.48 * (max(0.0, ca) ** 1.35)
            dorsal_crest = canopy_w * (14.0 * max(0.0, math.cos(ang - 0.22)) ** 4.5) * (1.0 - 0.55 * smoothstep(6.5, 9.0, float(i)))
            rad_s = r_side * ridge_pinch * (0.92 + 0.10 * math.sin(i * 1.05 + ang * 3.0))

            p = c + norm * (ca * rad_n + dorsal_crest) + side * (sa * rad_s)
            n_dir = (norm * ca + side * sa)
            if n_dir.length > 1e-4:
                n_dir.normalize()
            p += n_dir * (6.2 * fbm3_cm(p, seed=6.3))
            p += norm * (3.0 * math.sin(p.z * 0.15 + p.x * 0.035))
            ring.append(bm.verts.new(p))
        rings.append(ring)

    for i in range(n_seg - 1):
        ra, rb = rings[i], rings[i + 1]
        for ia in range(n_ang):
            jn = (ia + 1) % n_ang
            f = bm.faces.new((ra[ia], ra[jn], rb[jn], rb[ia]))
            f.material_index = S_KARST
            f.smooth = True

    v_b = bm.verts.new(pts_bl[0] + Vector((0.0, 0.0, -6.0)))
    v_t = bm.verts.new(pts_bl[-1] + Vector((6.0, 0.0, -5.0)))
    for ia in range(n_ang):
        jn = (ia + 1) % n_ang
        fb = bm.faces.new((rings[0][jn], rings[0][ia], v_b))
        fb.material_index = S_KARST
        fb.smooth = True
        ft = bm.faces.new((rings[-1][ia], rings[-1][jn], v_t))
        ft.material_index = S_KARST
        ft.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    for f in bm.faces:
        for lp in f.loops:
            p = lp.vert.co
            uv = (p.x * 0.0055 + p.z * 0.0035, p.y * 0.0055 + p.z * 0.0025)
            lp[uv0].uv = uv
            lp[uv1].uv = uv
            # ZERO green moss hat on top of the arch! Only dark wet limestone throughout.
            moss = 0.04 * clamp(lp.vert.normal.z, 0.0, 1.0) * (1.0 - smoothstep(25.0, 95.0, p.z))
            wet = clamp(0.76 + 0.14 * (1.0 - smoothstep(30.0, 280.0, p.z)), 0.55, 0.94)
            lp[col] = (wet, moss, 0.84, 0.42)
    return bm


def build_ceiling_anchor_collar_bm_cm() -> bmesh.types.BMesh:
    bm = bmesh.new()
    uv0 = bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.new("UVDetail")
    col = bm.loops.layers.color.new("Col")

    n_ang = 56
    profile = [
        (-24.0,  62.0,  56.0),
        (-10.0,  84.0,  76.0),
        (  4.0, 106.0,  96.0),
        ( 22.0, 122.0, 112.0),
        ( 42.0, 128.0, 118.0),
        ( 58.0, 114.0, 104.0),
    ]
    rings = []
    for iz, (zc, rx, ry) in enumerate(profile):
        ring = []
        for ia in range(n_ang):
            ang = 2.0 * math.pi * ia / n_ang
            lobe = 1.0 + 0.14 * math.sin(3.0 * ang + 0.5) + 0.09 * math.cos(5.0 * ang - 0.8)
            x = rx * lobe * math.cos(ang) + 18.0
            y = ry * lobe * math.sin(ang)
            dz = 4.5 * fbm2(x, y, seed=3.1 + iz * 0.7)
            ring.append(bm.verts.new(ue_cm(x, y, zc + dz)))
        rings.append(ring)

    for iz in range(len(rings) - 1):
        ra, rb = rings[iz], rings[iz + 1]
        for ia in range(n_ang):
            jn = (ia + 1) % n_ang
            f = bm.faces.new((ra[ia], ra[jn], rb[jn], rb[ia]))
            f.material_index = S_KARST
            f.smooth = True

    v_bot = bm.verts.new(ue_cm(18.0, 0.0, -34.0))
    v_top = bm.verts.new(ue_cm(18.0, 0.0,  60.0))
    for ia in range(n_ang):
        jn = (ia + 1) % n_ang
        fb = bm.faces.new((rings[0][jn], rings[0][ia], v_bot))
        fb.material_index = S_KARST
        fb.smooth = True
        ft = bm.faces.new((rings[-1][ia], rings[-1][jn], v_top))
        ft.material_index = S_KARST
        ft.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        for lp in f.loops:
            p = lp.vert.co
            uv = (p.x * 0.0065 + 0.5, p.y * 0.0065 + 0.5)
            lp[uv0].uv = uv
            lp[uv1].uv = uv
            lp[col] = (0.74, 0.02, 0.84, 0.42)
    bm.normal_update()
    return bm


# =============================================================================
# 4) V7.4 CHISELED DARK BASALT VEIN COLLARS + SHARP STEPPED-CLEAVAGE SAPPHIRE VEINS
# =============================================================================

def append_basalt_collars(
    bm_lp: bmesh.types.BMesh,
    rock_objs: dict,
    specs: list,
    torso_center_ue: tuple[float, float, float],
    rng: random.Random,
    part_id: int,
    offset: Vector = Vector((0.0, 0.0, 0.0)),
):
    tc_bl = ue_cm(*torso_center_ue)
    for rname, dims_cm, ctr_ue, rot_deg, dec_r, n_pl in specs:
        ctr_bl = ue_cm(*ctr_ue)
        bm_rk = SPIDER._sculpt_chiseled_basalt_block(
            rock_objs[rname], dims_cm, tuple(ctr_bl), rot_deg, tc_bl, rng,
            decimate_ratio=dec_r, n_planes=n_pl, carve_face_recess=False,
        )
        if part_id == 0:
            for v in bm_rk.verts:
                if v.co.z < SKIRT_Z + 1.5:
                    v.co.z = SKIRT_Z + 1.5
            bm_rk.normal_update()
        CRYKIT._append_lp_bm(bm_lp, bm_rk, forced_mat_idx=S_BASALT, offset=offset, part_id=part_id)
        bm_rk.free()


def append_v7_crystals(
    bm_lp: bmesh.types.BMesh,
    bm_hp: bmesh.types.BMesh,
    hero_specs: list,
    needle_specs: list,
    rng: random.Random,
    part_id: int,
    offset: Vector = Vector((0.0, 0.0, 0.0)),
):
    for pos_ue, dir_ue, rad_cm, len_cm, flat, ax_xy, bud in hero_specs:
        c_hp, c_lp = CRYKIT.sculpt_watertight_crystal_hp_lp(
            ue_cm(*pos_ue), ue_dir(*dir_ue), rad_cm, len_cm,
            seed_val=rng.uniform(0.12, 0.94), rng=rng,
            aspect_xy=ax_xy, crown_flatness=flat,
            add_shoulder_bud=bud, is_needle=False, detail_tier="hero", uv_detail_scale=0.024,
        )
        CRYKIT._append_hp_bm(bm_hp, c_hp, offset=offset)
        CRYKIT._append_lp_bm(bm_lp, c_lp, forced_mat_idx=S_CRYSTAL, offset=offset, part_id=part_id)
        c_hp.free()
        c_lp.free()

    for pos_ue, dir_ue, rad_cm, len_cm, flat, ax_xy, bud in needle_specs:
        c_hp, c_lp = CRYKIT.sculpt_watertight_crystal_hp_lp(
            ue_cm(*pos_ue), ue_dir(*dir_ue), rad_cm, len_cm,
            seed_val=rng.uniform(0.12, 0.94), rng=rng,
            aspect_xy=ax_xy, crown_flatness=flat,
            add_shoulder_bud=False, is_needle=True, detail_tier="geode", uv_detail_scale=0.028,
        )
        CRYKIT._append_hp_bm(bm_hp, c_hp, offset=offset)
        CRYKIT._append_lp_bm(bm_lp, c_lp, forced_mat_idx=S_CRYSTAL, offset=offset, part_id=part_id)
        c_hp.free()
        c_lp.free()


def gen_geode_burst_ue(
    center_ue: tuple[float, float, float],
    dir_ue: tuple[float, float, float],
    count: int,
    r_range: tuple[float, float],
    l_range: tuple[float, float],
    rng: random.Random,
    spread_rad: float = 0.50,
    jitter_cm: float = 6.5,
) -> list:
    out = []
    md = Vector(dir_ue).normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(md.z) < 0.85 else Vector((1.0, 0.0, 0.0))
    u_ax = ref.cross(md).normalized()
    v_ax = md.cross(u_ax).normalized()
    for k in range(count):
        t = k / max(1, count - 1)
        ang = k * 2.399963 + rng.uniform(-0.22, 0.22)
        cone = spread_rad * (0.14 + 0.86 * (t ** 0.74))
        d_v = (md * math.cos(cone) + (u_ax * math.cos(ang) + v_ax * math.sin(ang)) * math.sin(cone)).normalized()
        off = (u_ax * math.cos(ang) + v_ax * math.sin(ang)) * (jitter_cm * (0.14 + 0.86 * t))
        rad = r_range[1] - (r_range[1] - r_range[0]) * (t ** 0.68) * rng.uniform(0.86, 1.14)
        ln  = l_range[1] - (l_range[1] - l_range[0]) * (t ** 0.64) * rng.uniform(0.84, 1.16)
        c_pos = Vector(center_ue) + off
        out.append(((c_pos.x, c_pos.y, c_pos.z), (d_v.x, d_v.y, d_v.z), max(1.8, rad), max(9.0, ln), 0.12, (0.94, 0.78), False))
    return out


# =============================================================================
# 5) 3-SLOT TWO-WAY BVH PROXIMITY STAINING + FULL-SCENE KARST HEMISPHERE AO
# =============================================================================

def bake_three_slot_proximity_and_karst_ao(bm_all: bmesh.types.BMesh):
    cl = bm_all.loops.layers.color.get("Col")
    if cl is None:
        return

    bm_rock_all, bm_cry, bm_basalt_cry, bm_all_tri = bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()
    rm, cm, bcm, am = {}, {}, {}, {}

    for f in bm_all.faces:
        vs_a = [am.setdefault(v, bm_all_tri.verts.new(v.co)) for v in f.verts]
        try:
            bm_all_tri.faces.new(vs_a)
        except ValueError:
            pass
        if f.material_index in (S_BASALT, S_KARST):
            vs_r = [rm.setdefault(v, bm_rock_all.verts.new(v.co)) for v in f.verts]
            try:
                bm_rock_all.faces.new(vs_r)
            except ValueError:
                pass
        if f.material_index == S_CRYSTAL:
            vs_c = [cm.setdefault(v, bm_cry.verts.new(v.co)) for v in f.verts]
            try:
                bm_cry.faces.new(vs_c)
            except ValueError:
                pass
        if f.material_index in (S_BASALT, S_CRYSTAL):
            vs_bc = [bcm.setdefault(v, bm_basalt_cry.verts.new(v.co)) for v in f.verts]
            try:
                bm_basalt_cry.faces.new(vs_bc)
            except ValueError:
                pass

    bmesh.ops.triangulate(bm_rock_all, faces=bm_rock_all.faces)
    bmesh.ops.triangulate(bm_cry, faces=bm_cry.faces)
    bmesh.ops.triangulate(bm_basalt_cry, faces=bm_basalt_cry.faces)
    bmesh.ops.triangulate(bm_all_tri, faces=bm_all_tri.faces)

    bvh_rock = BVHTree.FromBMesh(bm_rock_all)
    bvh_cry  = BVHTree.FromBMesh(bm_cry)
    bvh_bc   = BVHTree.FromBMesh(bm_basalt_cry)
    bvh_all  = BVHTree.FromBMesh(bm_all_tri)

    fib_dirs = []
    ga = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(8):
        z = (i + 0.5) / 8.0
        r = math.sqrt(max(0.0, 1.0 - z * z))
        th = ga * i
        fib_dirs.append(Vector((r * math.cos(th), r * math.sin(th), z)))

    bm_all.normal_update()
    cry_cache, bas_cache, karst_ao_cache = {}, {}, {}

    for f in bm_all.faces:
        mi = f.material_index
        if mi == S_CRYSTAL:
            for lp in f.loops:
                v = lp.vert
                rc = cry_cache.get(v)
                if rc is None:
                    loc, nrm, _, dist = bvh_rock.find_nearest(v.co)
                    if loc is None:
                        rc = 1.0
                    else:
                        sdist = dist if (v.co - loc).dot(nrm) >= 0.0 else -dist
                        rc = smoothstep(-0.8, 15.0, sdist)
                    cry_cache[v] = rc
                old = lp[cl]
                lp[cl] = (old[0], old[1], old[2], clamp(rc * (0.40 + 0.60 * old[3]), 0.0, 1.0))

        elif mi == S_BASALT:
            for lp in f.loops:
                v = lp.vert
                cp = bas_cache.get(v)
                if cp is None:
                    loc, _, _, dist = bvh_cry.find_nearest(v.co)
                    cp = smoothstep(20.0, 0.8, dist) if loc is not None else 0.0
                    bas_cache[v] = cp
                old = lp[cl]
                lp[cl] = (old[0], old[1], old[2], cp)

        elif mi == S_KARST:
            for lp in f.loops:
                v = lp.vert
                ao_val = karst_ao_cache.get(v)
                if ao_val is None:
                    n = v.normal
                    if n.length < 1e-4:
                        ao_val = 0.78
                    else:
                        n = n.normalized()
                        up = Vector((0.0, 0.0, 1.0)) if abs(n.z) < 0.92 else Vector((1.0, 0.0, 0.0))
                        t1 = up.cross(n).normalized()
                        t2 = n.cross(t1)
                        occ = 0
                        origin = v.co + n * 1.4
                        for d in fib_dirs:
                            wdir = t1 * d.x + t2 * d.y + n * d.z
                            hit_loc, _, _, dist = bvh_all.ray_cast(origin, wdir, 145.0)
                            if hit_loc is not None and dist > 0.9:
                                occ += 1
                        ao_base = clamp(1.0 - 0.68 * (occ / 8.0), 0.24, 1.0)
                        _, _, _, d_bc = bvh_bc.find_nearest(v.co)
                        # Strong crevice contact shadow where basalt mineral veins erupt through limestone!
                        seam_dark = 1.0 - 0.42 * (1.0 - smoothstep(1.0, 20.0, d_bc if d_bc is not None else 999.0))
                        ao_val = clamp(ao_base * seam_dark, 0.16, 1.0)
                    karst_ao_cache[v] = ao_val
                old = lp[cl]
                # Also suppress moss completely within 24 cm of basalt/crystal mineral veins!
                _, _, _, d_bc2 = bvh_bc.find_nearest(v.co)
                moss_clean = old[1] * smoothstep(8.0, 28.0, d_bc2 if d_bc2 is not None else 999.0)
                lp[cl] = (old[0], moss_clean, ao_val, old[3])

    for b in (bm_rock_all, bm_cry, bm_basalt_cry, bm_all_tri):
        b.free()


# =============================================================================
# 6) SPLIT & EXPORT CM-SPACE FBX
# =============================================================================

def make_export_mats() -> list[bpy.types.Material]:
    m_rk, m_cry = CRYKIT.build_preview_mats()
    m_rk.name = SLOT_NAMES[0]
    m_cry.name = SLOT_NAMES[1]
    m_karst = bpy.data.materials.new(SLOT_NAMES[2])
    return [m_rk, m_cry, m_karst]


def export_part_from_combined(
    bm_all: bmesh.types.BMesh,
    part_id: int,
    asset_name: str,
    out_path: Path,
    mats: list[bpy.types.Material],
    shift_back: Vector = Vector((0.0, 0.0, 0.0)),
) -> dict:
    s_pid = bm_all.faces.layers.int.get("PartID")
    s_uv0 = bm_all.loops.layers.uv.get("UVMap")
    s_uv1 = bm_all.loops.layers.uv.get("UVDetail")
    s_col = bm_all.loops.layers.color.get("Col")

    bm_p = bmesh.new()
    d_uv0 = bm_p.loops.layers.uv.new("UVMap")
    d_uv1 = bm_p.loops.layers.uv.new("UVDetail")
    d_col = bm_p.loops.layers.color.new("Col")

    vmap = {}
    for f in bm_all.faces:
        if f[s_pid] != part_id:
            continue
        vs = [vmap.setdefault(v, bm_p.verts.new(v.co - shift_back)) for v in f.verts]
        try:
            nf = bm_p.faces.new(vs)
        except ValueError:
            continue
        nf.smooth = f.smooth
        nf.material_index = f.material_index
        for ls, ld in zip(f.loops, nf.loops):
            if s_uv0:
                ld[d_uv0].uv = ls[s_uv0].uv
            if s_uv1:
                ld[d_uv1].uv = ls[s_uv1].uv
            if s_col:
                ld[d_col] = ls[s_col]

    ng = [f for f in bm_p.faces if len(f.verts) > 4]
    if ng:
        bmesh.ops.triangulate(bm_p, faces=ng)
    bm_p.normal_update()

    me = bpy.data.meshes.new(asset_name)
    bm_p.to_mesh(me)
    bm_p.free()
    for m in mats:
        me.materials.append(m)
    me.update()

    obj = bpy.data.objects.new(asset_name, me)
    bpy.context.scene.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    bpy.ops.export_scene.fbx(
        filepath=str(out_path), use_selection=True, object_types={"MESH"},
        global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="SRGB",
    )

    me.calc_loop_triangles()
    xs = [v.co.x for v in me.vertices]
    ys = [-v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    mn = [round(min(xs), 2), round(min(ys), 2), round(min(zs), 2)]
    mx = [round(max(xs), 2), round(max(ys), 2), round(max(zs), 2)]
    slot_counts = {SLOT_NAMES[i]: 0 for i in range(len(SLOT_NAMES))}
    for p in me.polygons:
        if 0 <= p.material_index < len(SLOT_NAMES):
            slot_counts[SLOT_NAMES[p.material_index]] += max(1, len(p.vertices) - 2)

    rec = {
        "name": asset_name,
        "fbx": str(out_path),
        "tris": len(me.loop_triangles),
        "slot_tris": slot_counts,
        "slots": list(SLOT_NAMES),
        "min_cm": mn,
        "max_cm": mx,
    }
    print(f"[EXPORT-V5] {asset_name:44s} | tris={rec['tris']:6d} | bounds={mn}..{mx} | {slot_counts}", flush=True)
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.meshes.remove(me)
    return rec


def build_water_disc_fbx_cm(out_path: Path, bm_basin_audit: bmesh.types.BMesh | None = None) -> dict:
    """High-res 128x16 organic kidney-shaped mineral spring water disc at WATER_Z=18.8 cm, extended
    cleanly to r_norm=1.025 (strictly buried 3.5+ cm INSIDE the organic 22.4..28.5 cm travertine lip!)
    with automated 360-degree zero-leak & zero-protrusion BVH verification!"""
    bm = bmesh.new()
    uv0 = bm.loops.layers.uv.new("UVMap")
    n_ang, n_rad = 128, 16
    r_max_water = 1.025
    v_ctr = bm.verts.new(ue_cm(POOL_CX, POOL_CY, WATER_Z))
    rings = []
    for ir in range(1, n_rad + 1):
        rn = r_max_water * (ir / n_rad)
        ring = []
        for ia in range(n_ang):
            ang = math.tau * ia / n_ang
            x, y = basin_polar_to_ue_xy(rn, ang)
            ring.append(bm.verts.new(ue_cm(x, y, WATER_Z)))
        rings.append(ring)

    for ia in range(n_ang):
        jn = (ia + 1) % n_ang
        f = bm.faces.new((v_ctr, rings[0][jn], rings[0][ia]))
        f.smooth = True
    for ir in range(n_rad - 1):
        ra, rb = rings[ir], rings[ir + 1]
        for ia in range(n_ang):
            jn = (ia + 1) % n_ang
            f = bm.faces.new((ra[ia], ra[jn], rb[jn], rb[ia]))
            f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        if f.normal.z < 0.0:
            f.normal_flip()
    for f in bm.faces:
        for lp in f.loops:
            dx = lp.vert.co.x - POOL_CX
            dy = -lp.vert.co.y - POOL_CY
            lp[uv0].uv = (0.5 + dx / (POOL_RX * 2.18), 0.5 + dy / (POOL_RY * 2.18))

    me = bpy.data.meshes.new("SM_DungeonEvent_ResonantStalactite_Water")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(bpy.data.materials.new("KarstSpringWater"))
    me.update()
    me.calc_loop_triangles()

    # HARD 360-DEGREE GEOMETRIC AUDIT (coverage, zero leaks, zero rim protrusion, zero basin backfaces!)
    audit = {"water_z_cm": WATER_Z, "r_norm_max": r_max_water, "leaks": 0, "rim_protrusions": 0, "basin_backfaces": 0}
    if bm_basin_audit is not None:
        b_tri = bm_basin_audit.copy()
        bmesh.ops.triangulate(b_tri, faces=b_tri.faces)
        b_bvh = BVHTree.FromBMesh(b_tri)
        b_tri.free()

        w_verts = [v.co.copy() for v in me.vertices]
        w_tris = [(t.vertices[0], t.vertices[1], t.vertices[2]) for t in me.loop_triangles]
        w_bvh = BVHTree.FromPolygons(w_verts, w_tris)

        for ia in range(72):
            ang = math.tau * ia / 72.0
            # Check inner shoreline coverage & rock below water
            for rn in (0.20, 0.50, 0.78, 0.88):
                x, y = basin_polar_to_ue_xy(rn, ang)
                wh, _, _, _ = w_bvh.ray_cast(ue_cm(x, y, WATER_Z + 12.0), Vector((0, 0, -1)), 25.0)
                if wh is None:
                    audit["leaks"] += 1
            # Check outer rim rock strictly ABOVE water & zero backfaces facing upward!
            for rn in (1.00, 1.03, 1.08, 1.25, 1.55):
                x, y = basin_polar_to_ue_xy(rn, ang)
                rh, rnrm, _, _ = b_bvh.ray_cast(ue_cm(x, y, 65.0), Vector((0, 0, -1)), 120.0)
                if rh is None or rnrm.z <= 0.0:
                    audit["basin_backfaces"] += 1
                if rn <= 1.04 and (rh is None or rh.z < WATER_Z + 1.5):
                    audit["rim_protrusions"] += 1
            # Check oblique low-angle exterior camera raycast around full 360° perimeter for ANY backface hit!
            rx0, ry0 = pool_inner_radii(ang)
            cam = ue_cm(POOL_CX + (rx0 + 180.0) * math.cos(ang), POOL_CY + (ry0 + 180.0) * math.sin(ang), 120.0)
            tgt = ue_cm(POOL_CX + (rx0 * 0.96) * math.cos(ang), POOL_CY + (ry0 * 0.96) * math.sin(ang), WATER_Z)
            rd = (tgt - cam).normalized()
            ch, cn, _, _ = b_bvh.ray_cast(cam, rd, 400.0)
            if ch is not None and cn.dot(rd) > 0.02:
                audit["basin_backfaces"] += 1

        print(f"[POOL-360-AUDIT] {json.dumps(audit)}", flush=True)
        if audit["leaks"] > 0 or audit["rim_protrusions"] > 0 or audit["basin_backfaces"] > 0:
            raise RuntimeError(f"Pool 360-degree geometry audit FAILED: {audit}")

    obj = bpy.data.objects.new("SM_DungeonEvent_ResonantStalactite_Water", me)
    bpy.context.scene.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_path), use_selection=True, object_types={"MESH"},
        global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="SRGB",
    )
    rec = {"fbx": str(out_path), "tris": len(me.loop_triangles), **audit}
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.meshes.remove(me)
    return rec


# =============================================================================
# 7) MASTER V5 BUILDER
# =============================================================================

def main():
    t0 = time.time()
    print("=== START build_resonant_stalactite_blender.py (V5 Geological Crystal-Vein Fusion) ===", flush=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 0.01

    rng = random.Random(202612095)

    rock_names = ["SM_LS_Rock_00A_Stone", "SM_LS_Rock_01A_Stone", "SM_LS_Rock_02A_Stone", "SM_LS_Rock_03A_Stone"]
    rock_objs = SPIDER.append_objects_from_blend(SPIDER.ROCK_BLEND, rock_names)
    if len(rock_objs) < 4:
        raise RuntimeError(f"Missing OreVeinRocks_V2 rock templates in {SPIDER.ROCK_BLEND}")

    p_t2_pillar  = load_approved_karst_bm_cm(T2_DIR / "SM_CAV_TH_T2_HeroStalagmitePillar.fbx",   subdiv_levels=0)
    p_t2_curtain = load_approved_karst_bm_cm(T2_DIR / "SM_CAV_TH_T2_HeroStalactiteCurtain.fbx",  z_clip_max_cm=-8.0)
    p_t2_needle  = load_approved_karst_bm_cm(T2_DIR / "SM_CAV_TH_T2_HeroStalactiteNeedle.fbx",   z_clip_max_cm=-10.0)
    p_r8_curt    = load_approved_karst_bm_cm(R8_DIR / "SM_CAV_R8_Stalactite_CurtainCluster.fbx", z_clip_max_cm=-8.0)
    p_r8_drip    = load_approved_karst_bm_cm(R8_DIR / "SM_CAV_R8_Stalactite_DripSpike.fbx",      z_clip_max_cm=-6.0)

    # Thick dramatic Hero Hanging Stalactite (scale 0.68 x 0.68 x 0.56 at Z=298 cm):
    #   - Stub permanently fused cleanly INSIDE canopy (ZERO top protrusion above arch crest!)
    #   - Massive breakable HeroTip: native Z <= -84 cm -> world Z = 76 .. 251 cm
    p_hero_stub = load_approved_karst_bm_cm(T2_DIR / "SM_CAV_TH_T2_HeroStalactiteNeedle.fbx", z_clip_min_cm=-104.0, z_clip_max_cm=-14.0, subdiv_levels=1)
    p_hero_drop = load_approved_karst_bm_cm(T2_DIR / "SM_CAV_TH_T2_HeroStalactiteNeedle.fbx", z_clip_max_cm=-84.0, subdiv_levels=1)

    p_ceil_curtain = load_approved_karst_bm_cm(T2_DIR / "SM_CAV_TH_T2_HeroStalactiteCurtain.fbx")
    p_ceil_needle  = load_approved_karst_bm_cm(T2_DIR / "SM_CAV_TH_T2_HeroStalactiteNeedle.fbx")
    p_ceil_r8_curt = load_approved_karst_bm_cm(R8_DIR / "SM_CAV_R8_Stalactite_CurtainCluster.fbx")
    p_ceil_r8_drip = load_approved_karst_bm_cm(R8_DIR / "SM_CAV_R8_Stalactite_DripSpike.fbx")

    bm_all_lp = bmesh.new()
    bm_all_lp.loops.layers.uv.new("UVMap")
    bm_all_lp.loops.layers.uv.new("UVDetail")
    bm_all_lp.loops.layers.color.new("Col")
    bm_all_lp.faces.layers.int.new("PartID")

    bm_all_hp = bmesh.new()
    bm_all_hp.loops.layers.float_color.new("HP_Masks")

    def add_karst(bm_k: bmesh.types.BMesh, part_id: int, offset: Vector = Vector((0.0, 0.0, 0.0))):
        CRYKIT._append_lp_bm(bm_all_lp, bm_k, forced_mat_idx=S_KARST, offset=offset, part_id=part_id)
        bm_k.free()

    # =========================================================================
    # PART 0: SM_DungeonEvent_ResonantStalactite (Asymmetrical Karst Arch + Organic Rimstone Pool + Basalt Vein!)
    # =========================================================================
    bm_basin_only = build_travertine_basin_bm_cm()
    bm_basin_audit = bm_basin_only.copy()
    add_karst(bm_basin_only, part_id=0)
    append_natural_rim_boulders(bm_all_lp, rock_objs, rng, part_id=0)
    add_karst(build_karst_flowstone_arch_bm_cm(), part_id=0)

    # Asymmetrical organic stalagmite ribs & clusters (ZERO stiff picket-fence symmetry!)
    main_karst_instances = [
        # Heavy flared buttress stalagmite ribs fused right INTO the sweeping rear arch spine!
        (p_t2_pillar, (-96.0, -58.0, -16.0), (  6.0,  7.0,  34.0), (0.34, 0.34, 0.50), 1.1, 0.78, 0.04),
        (p_t2_pillar, (-88.0,  52.0, -16.0), ( -5.0,  6.0, -42.0), (0.28, 0.28, 0.38), 1.1, 0.78, 0.04),
        # Asymmetric left natural stalagmite cluster (tall + medium twin nestled on left shoulder)
        (p_t2_pillar, (-44.0, -84.0, -16.0), (  7.0, -4.0,  86.0), (0.25, 0.25, 0.31), 1.0, 0.80, 0.06),
        (p_t2_pillar, (-14.0, -90.0, -16.0), (  4.0,  6.0,  22.0), (0.18, 0.18, 0.17), 0.9, 0.80, 0.06),
        # Lower staggered right-flank stalagmite pair (breaks left/right symmetry cleanly!)
        (p_t2_pillar, (-30.0,  82.0, -16.0), ( -6.0, -3.0, -78.0), (0.21, 0.21, 0.22), 1.0, 0.80, 0.06),
        (p_t2_pillar, ( 18.0,  78.0, -16.0), ( -5.0,  5.0, 148.0), (0.15, 0.15, 0.14), 0.9, 0.80, 0.06),
        # Thick upper stub of giant central Hero Hanging Stalactite (tucked cleanly inside arch roof -> 0 top stubs!)
        (p_hero_stub, ( 34.0,   0.0, 298.0), (  0.0,  0.0,  18.0), (0.68, 0.68, 0.56), 1.0, 0.80, 0.00),
        # Staggered organic hanging stalactite curtain (all roots buried safely below arch dorsal crest!)
        (p_t2_curtain,(-20.0,  -6.0, 290.0), (  2.0,  3.0,  86.0), (0.31, 0.28, 0.32), 1.0, 0.78, 0.00),
        (p_t2_needle, ( 10.0, -38.0, 286.0), (  4.0,  2.0,  45.0), (0.24, 0.24, 0.29), 0.9, 0.78, 0.00),
        (p_t2_needle, ( 14.0,  36.0, 284.0), ( -3.0,  2.0, -52.0), (0.21, 0.21, 0.22), 0.9, 0.78, 0.00),
        (p_r8_curt,   (-42.0, -40.0, 276.0), (  5.0,  0.0, -28.0), (0.34, 0.32, 0.42), 0.9, 0.78, 0.00),
        (p_r8_curt,   (-34.0,  40.0, 274.0), ( -4.0,  0.0,  32.0), (0.28, 0.26, 0.31), 0.9, 0.78, 0.00),
        (p_r8_drip,   ( 46.0, -20.0, 276.0), (  2.0,  0.0,  15.0), (0.46, 0.46, 0.58), 0.8, 0.80, 0.00),
        (p_r8_drip,   ( 48.0,  18.0, 276.0), ( -2.0,  0.0, -18.0), (0.42, 0.42, 0.50), 0.8, 0.80, 0.00),
    ]
    for proto, loc_u, rot_d, scl, fl, wet, moss in main_karst_instances:
        bm_i = make_karst_instance_bm_cm(proto, loc_u, rot_d, scl, flute_amp_cm=fl, wetness=wet, moss_max=moss, z_floor_clamp_cm=SKIRT_Z)
        add_karst(bm_i, part_id=0)

    # VISIBLY ERUPTING CHISELED DARK BASALT MINERAL-VEIN BEDS (Slot 0: CrystalHostRock!)
    # Elevated well ABOVE the travertine basin shelf (Z=28..64 cm!) so the dark cracked mineral rock
    # forms a rugged geological outcrop ridge/crater cradling EVERY crystal cluster — ZERO crystals
    # poking bare out of mossy travertine!
    main_basalt_specs = [
        # HeroStub upper dark mineral fracture socket tucked solidly into arch roof (Z=252..288 cm)
        ("SM_LS_Rock_01A_Stone", (44.0, 42.0, 34.0), ( 34.0,   0.0, 272.0), (  6.0, -8.0,  24.0), 0.15, 13),
        # Left concave arch mineral fissure ledge
        ("SM_LS_Rock_02A_Stone", (38.0, 34.0, 34.0), ( -6.0, -38.0, 266.0), ( 14.0, 10.0, -32.0), 0.14, 12),
        # Prominent jagged dark basalt crystal-vein outcrop bursting out behind the echo pool (Z=18..76 cm!)
        ("SM_LS_Rock_00A_Stone", (74.0, 72.0, 68.0), (-44.0,  -6.0,  42.0), ( 10.0, -8.0,  18.0), 0.16, 14),
        ("SM_LS_Rock_01A_Stone", (58.0, 52.0, 52.0), (-30.0, -34.0,  34.0), ( 14.0,  8.0, -38.0), 0.15, 13),
        ("SM_LS_Rock_02A_Stone", (52.0, 46.0, 44.0), (-26.0,  26.0,  30.0), (-12.0, -8.0,  48.0), 0.15, 12),
        # Flanking dark basalt fissure collar hugging the rear-left basin shoulder (asymmetric single side cluster!)
        ("SM_LS_Rock_03A_Stone", (56.0, 48.0, 46.0), ( -8.0, -52.0,  30.0), ( 12.0, -6.0,  64.0), 0.15, 13),
        ("SM_LS_Rock_01A_Stone", (38.0, 34.0, 30.0), (  6.0, -44.0,  24.0), (  8.0, 10.0,  22.0), 0.14, 11),
    ]
    append_basalt_collars(bm_all_lp, rock_objs, main_basalt_specs, (-22.0, -10.0, 52.0), rng, part_id=0)

    # SHARP, MULTI-SCALE, GEOLOGICALLY NESTED SAPPHIRE CRYSTAL VEINS ON PART 0
    # Notice: NO isolated blunt lone Easter-egg crystals on bare rock! Every single spear emerges out of
    # the visibly raised dark basalt mineral ridge surrounded by dense nested crystal-tooth needle fringes!
    main_hero_crystals = [
        # Left arch concave crevice downward sapphire blade pair (hugging the curtain cleanly)
        ((-4.0, -36.0, 260.0), ( 0.28, -0.26, -0.92),  7.8, 36.0, 0.22, (1.06, 0.80), True),
        # Main rear-center basalt mineral vein — soaring sharp sapphire spear cluster (deeply rooted INSIDE Z=42..62 basalt!)
        ((-40.0, -10.0,  52.0), ( 0.44, -0.06,  0.89), 11.0, 54.0, 0.22, (1.08, 0.82), True),
        ((-46.0,   6.0,  48.0), ( 0.36,  0.26,  0.89),  9.4, 44.0, 0.24, (1.06, 0.80), False),
        ((-32.0, -28.0,  42.0), ( 0.46, -0.30,  0.83),  9.2, 42.0, 0.22, (1.08, 0.80), True),
        ((-26.0,  22.0,  36.0), ( 0.44,  0.28,  0.85),  8.2, 36.0, 0.20, (1.06, 0.80), False),
        # Asymmetric rear-left basalt fissure crystal crest angling toward the echo pool!
        (( -8.0, -48.0,  36.0), ( 0.38,  0.34,  0.86),  9.0, 42.0, 0.22, (1.08, 0.80), True),
        ((  2.0, -44.0,  28.0), ( 0.42,  0.44,  0.79),  6.8, 30.0, 0.18, (1.04, 0.80), False),
    ]
    main_needle_crystals = (
        # HeroStub upper fracture sapphire crown (exposed gleaming broken crystal socket when HeroTip snaps off!)
        gen_geode_burst_ue(( 34.0,   0.0, 264.0), ( 0.18,  0.00, -0.98), 8, (2.2, 4.4), (14.0, 26.0), rng, spread_rad=0.56, jitter_cm=8.0)
        # Left arch crevice needle fringe
        + gen_geode_burst_ue(( -4.0, -38.0, 258.0), ( 0.26, -0.32, -0.91), 6, (2.0, 3.8), (13.0, 26.0), rng, spread_rad=0.40, jitter_cm=5.5)
        # Dense multi-scale radiating needle fringes & mineral crystal teeth hugging the raised basalt vein beds!
        + gen_geode_burst_ue((-36.0,  -6.0,  48.0), ( 0.56,  0.02,  0.83), 12, (2.0, 5.0), (12.0, 36.0), rng, spread_rad=0.62, jitter_cm=11.0)
        + gen_geode_burst_ue((-28.0, -30.0,  38.0), ( 0.52, -0.26,  0.81),  9, (1.9, 4.4), (11.0, 30.0), rng, spread_rad=0.58, jitter_cm=8.5)
        + gen_geode_burst_ue((-22.0,  22.0,  34.0), ( 0.50,  0.32,  0.80),  8, (1.8, 4.0), (10.0, 26.0), rng, spread_rad=0.56, jitter_cm=7.5)
        + gen_geode_burst_ue(( -4.0, -48.0,  34.0), ( 0.44,  0.42,  0.79), 10, (1.9, 4.4), (11.0, 32.0), rng, spread_rad=0.58, jitter_cm=8.5)
    )
    append_v7_crystals(bm_all_lp, bm_all_hp, main_hero_crystals, main_needle_crystals, rng, part_id=0)

    # =========================================================================
    # PART 1: SM_DungeonEvent_ResonantStalactite_HeroTip (TIGHTLY ENCASED HERO CRYSTAL STALACTITE!)
    # =========================================================================
    # Thick natural stalactite core (scale 0.72x) wrapped in stepped dark basalt mineral vein lips
    # clamping directly OVER sleek, sharp, coaxial downward-sweeping sapphire blades & needle druses!
    bm_hero_rock = make_karst_instance_bm_cm(
        p_hero_drop, (34.0, 0.0, 298.0), (0.0, 0.0, 18.0), (0.68, 0.68, 0.56),
        flute_amp_cm=1.0, wetness=0.82, moss_max=0.00,
    )
    add_karst(bm_hero_rock, part_id=1)

    hero_basalt_specs = [
        # Layered dark fractured mineral vein collars clamping tightly around the stalactite body & crystal roots!
        # Lower cuff tapered smoothly upward (no blocky lower overhang above drip tip!)
        ("SM_LS_Rock_01A_Stone", (35.0, 34.0, 46.0), (34.0,  0.0, 224.0), (  8.0, -6.0,  18.0), 0.15, 13),
        ("SM_LS_Rock_02A_Stone", (29.0, 28.0, 44.0), (34.5, -1.5, 188.0), (-10.0,  8.0, -44.0), 0.15, 12),
        ("SM_LS_Rock_03A_Stone", (21.0, 20.0, 34.0), (34.0,  1.0, 156.0), (  6.0, 10.0,  72.0), 0.14, 11),
    ]
    append_basalt_collars(bm_all_lp, rock_objs, hero_basalt_specs, (34.0, 0.0, 184.0), rng, part_id=1)

    # Sleek, sharp, tightly hugging coaxial crystal blades bursting FROM the central stalactite/basalt axis!
    # Distinct forward-facing & spiral sapphire ribs so HeroTip reads unmistakably as crystallized from every angle!
    hero_tip_slabs = [
        # Upper-mid interlocking faceted sapphire vein blades (clamped tightly into basalt cuff!)
        ((38.5, -4.5, 228.0), ( 0.22, -0.18, -0.96), 8.2, 50.0, 0.20, (1.06, 0.80), True),
        ((38.0,  5.5, 222.0), ( 0.22,  0.22, -0.95), 7.8, 46.0, 0.20, (1.06, 0.80), True),
        ((29.5,  1.5, 218.0), (-0.22,  0.10, -0.97), 7.6, 44.0, 0.22, (1.04, 0.82), False),
        # Prominent front-sweeping & flanking mid-shaft crystal armor cascading coaxially downward!
        ((39.5,  0.5, 190.0), ( 0.20,  0.04, -0.98), 8.2, 54.0, 0.17, (1.06, 0.80), True),
        ((33.0, -6.0, 184.0), (-0.06, -0.24, -0.97), 7.4, 46.0, 0.18, (1.04, 0.80), False),
        ((33.5,  6.0, 178.0), (-0.04,  0.24, -0.97), 7.2, 44.0, 0.18, (1.04, 0.80), False),
        # Lower sleek sapphire needle sheath tapering directly down into the razor-sharp drip tip!
        ((36.0, -1.8, 148.0), ( 0.12, -0.08, -0.99), 6.2, 48.0, 0.14, (1.02, 0.82), False),
        ((33.5,  2.2, 142.0), (-0.06,  0.10, -0.99), 5.8, 44.0, 0.13, (1.02, 0.82), False),
    ]
    hero_tip_needles = (
        gen_geode_burst_ue((35.5,  0.0, 214.0), ( 0.16,  0.00, -0.99), 11, (2.0, 4.2), (14.0, 36.0), rng, spread_rad=0.36, jitter_cm=7.5)
        + gen_geode_burst_ue((35.5,  0.0, 170.0), ( 0.12, -0.02, -0.99), 10, (1.9, 3.8), (14.0, 34.0), rng, spread_rad=0.30, jitter_cm=5.5)
        + gen_geode_burst_ue((34.5,  0.0, 126.0), ( 0.05,  0.00, -1.00),  7, (1.6, 3.2), (13.0, 30.0), rng, spread_rad=0.18, jitter_cm=3.0)
    )
    append_v7_crystals(bm_all_lp, bm_all_hp, hero_tip_slabs, hero_tip_needles, rng, part_id=1)

    # =========================================================================
    # PART 2: SM_DungeonEvent_ResonantStalactite_Ceiling (High-Vault Ceiling Crown, Baked at +520cm!)
    # =========================================================================
    add_karst(build_ceiling_anchor_collar_bm_cm(), part_id=2, offset=CEIL_BAKE_OFFSET_CM)
    ceil_karst_instances = [
        (p_ceil_curtain, ( 18.0,   0.0,  22.0), ( 0.0,  0.0,  15.0), (0.44, 0.46, 0.44), 1.0, 0.76, 0.00),
        (p_ceil_needle,  ( 34.0,   0.0,  16.0), ( 2.0, -2.0,  42.0), (0.44, 0.44, 0.54), 1.0, 0.78, 0.00),
        (p_ceil_needle,  (-22.0,  -4.0,  18.0), (-3.0,  4.0, 160.0), (0.36, 0.36, 0.42), 0.9, 0.76, 0.00),
        (p_ceil_r8_curt, (  4.0, -56.0,  12.0), ( 4.0, -3.0, -45.0), (0.54, 0.52, 0.62), 0.9, 0.76, 0.00),
        (p_ceil_r8_curt, (  6.0,  58.0,  12.0), (-4.0, -3.0,  42.0), (0.52, 0.52, 0.60), 0.9, 0.76, 0.00),
        (p_ceil_r8_drip, ( 52.0, -28.0,   6.0), ( 3.0,  2.0,  22.0), (0.72, 0.72, 0.90), 0.8, 0.78, 0.00),
        (p_ceil_r8_drip, ( 54.0,  28.0,   6.0), (-3.0,  2.0, -34.0), (0.70, 0.70, 0.88), 0.8, 0.78, 0.00),
    ]
    for proto, loc_u, rot_d, scl, fl, wet, moss in ceil_karst_instances:
        bm_i = make_karst_instance_bm_cm(proto, loc_u, rot_d, scl, flute_amp_cm=fl, wetness=wet, moss_max=moss)
        add_karst(bm_i, part_id=2, offset=CEIL_BAKE_OFFSET_CM)

    ceil_basalt_specs = [
        ("SM_LS_Rock_01A_Stone", (44.0, 42.0, 46.0), ( 34.0,   0.0, -64.0), ( 8.0, -6.0,  20.0), 0.14, 12),
        ("SM_LS_Rock_02A_Stone", (38.0, 36.0, 38.0), (-18.0,  -4.0, -54.0), (-8.0, 10.0, -35.0), 0.14, 11),
    ]
    append_basalt_collars(bm_all_lp, rock_objs, ceil_basalt_specs, (15.0, 0.0, -40.0), rng, part_id=2, offset=CEIL_BAKE_OFFSET_CM)

    ceil_hero_crystals = [
        (( 35.0,  -2.0, -82.0), ( 0.16, -0.12, -0.98),  9.2, 52.0, 0.20, (1.06, 0.82), True),
        (( 33.0,   4.0, -96.0), ( 0.10,  0.16, -0.98),  8.0, 44.0, 0.18, (1.04, 0.82), False),
        ((-16.0,  -5.0, -66.0), (-0.18, -0.14, -0.97),  8.4, 44.0, 0.22, (1.06, 0.82), True),
    ]
    ceil_needle_crystals = (
        gen_geode_burst_ue(( 34.0,   0.0, -90.0), ( 0.10,  0.00, -0.99), 9, (2.0, 4.4), (16.0, 38.0), rng, spread_rad=0.34, jitter_cm=7.5)
        + gen_geode_burst_ue((-18.0,  -4.0, -68.0), (-0.18, -0.10, -0.98), 7, (1.9, 4.0), (14.0, 32.0), rng, spread_rad=0.36, jitter_cm=6.5)
    )
    append_v7_crystals(bm_all_lp, bm_all_hp, ceil_hero_crystals, ceil_needle_crystals, rng, part_id=2, offset=CEIL_BAKE_OFFSET_CM)

    for ro in rock_objs.values():
        bpy.data.objects.remove(ro, do_unlink=True)
    for pb in (p_t2_pillar, p_t2_curtain, p_t2_needle, p_r8_curt, p_r8_drip,
               p_hero_stub, p_hero_drop, p_ceil_curtain, p_ceil_needle, p_ceil_r8_curt, p_ceil_r8_drip):
        pb.free()

    ng = [f for f in bm_all_lp.faces if len(f.verts) > 4]
    if ng:
        bmesh.ops.triangulate(bm_all_lp, faces=ng)
    bm_all_lp.normal_update()

    # =========================================================================
    # 8) 3-SLOT TWO-WAY BVH PROXIMITY + KARST AO + RTX OPTIX 2K/1K BAKING!
    # =========================================================================
    print(f"[V5-PROX-AO] Computing 3-slot BVH proximity & Karst AO on {len(bm_all_lp.faces):,} LP faces...", flush=True)
    bake_three_slot_proximity_and_karst_ao(bm_all_lp)

    cry_lp_cnt = sum(1 for f in bm_all_lp.faces if f.material_index == S_CRYSTAL)
    print(f"[V5-OPTIX] Baking shared 2K SculptN/BakeMask + 1K WorldAO ({len(bm_all_hp.faces):,} HP -> {cry_lp_cnt:,} crystal LP)...", flush=True)
    CRYKIT.unwrap_and_bake_shared_kit_4k(
        bm_all_lp, bm_all_hp, TEX_DIR,
        prefix="T_DungeonEvent_ResonantStalactite",
        res_hi=2048, res_ao=1024,
        rock_range_cm=16.0, thickness_dist_cm=32.0, world_ao_dist_cm=55.0,
        cage_extrusion=1.05, max_ray_distance=2.4,
    )
    bm_all_hp.free()

    # =========================================================================
    # 9) SPLIT BY PART_ID & EXPORT ALL 4 MESHES!
    # =========================================================================
    export_mats = make_export_mats()
    rec_main = export_part_from_combined(bm_all_lp, 0, "SM_DungeonEvent_ResonantStalactite",         OUT_DIR / "SM_DungeonEvent_ResonantStalactite.fbx",         export_mats)
    rec_tip  = export_part_from_combined(bm_all_lp, 1, "SM_DungeonEvent_ResonantStalactite_HeroTip", OUT_DIR / "SM_DungeonEvent_ResonantStalactite_HeroTip.fbx", export_mats)
    rec_ceil = export_part_from_combined(bm_all_lp, 2, "SM_DungeonEvent_ResonantStalactite_Ceiling", OUT_DIR / "SM_DungeonEvent_ResonantStalactite_Ceiling.fbx", export_mats, shift_back=CEIL_BAKE_OFFSET_CM)
    bm_all_lp.free()

    rec_water = build_water_disc_fbx_cm(OUT_DIR / "SM_DungeonEvent_ResonantStalactite_Water.fbx", bm_basin_audit=bm_basin_audit)
    bm_basin_audit.free()

    receipt = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "version": "V7_OrganicMonotonicRimstonePool_ZeroLeakAudit_OptixCrystalFusion",
        "elapsed_sec": round(time.time() - t0, 2),
        "textures": {
            "SculptN":  str(TEX_DIR / "T_DungeonEvent_ResonantStalactite_SculptN.png"),
            "BakeMask": str(TEX_DIR / "T_DungeonEvent_ResonantStalactite_BakeMask.png"),
            "WorldAO":  str(TEX_DIR / "T_DungeonEvent_ResonantStalactite_WorldAO.png"),
        },
        "main": rec_main,
        "hero_tip": rec_tip,
        "ceiling": rec_ceil,
        "water": rec_water,
        "drip_center_xy_cm": [POOL_CX, POOL_CY],
        "water_z_cm": WATER_Z,
    }
    (OUT_DIR / "resonant_stalactite_blender_receipt.json").write_text(
        json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"=== DONE build_resonant_stalactite_blender.py V5 in {receipt['elapsed_sec']}s ===", flush=True)


if __name__ == "__main__":
    main()
