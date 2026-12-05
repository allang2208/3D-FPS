"""Blender 5.1 Modular Hero & Architectural Sculptor for Mine Room 02 V2 (R11_MineRoom02):
  "宽阔龙门绞车决战大厅" (Grand Wide-Span Hoist Gantry Arena, 48m x 42m x 18.5m).

Exports 9 precision-grounded, exact-collision (CTF_USE_COMPLEX_AS_SIMPLE) FBX kits under:
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R11_MineRoom02/

Kits:
  1. SM_CAV_R11_NorthDriftGallery     - 4-bay battered weathered-oak entry drift (Y=-7540..-8420, Z=+18->0)
  2. SM_CAV_R11_NorthTerraceAndStairs - 16m-wide North panoramic overlook terrace (Z=0) + 7.0m Grand Stairs (0->-360)
  3. SM_CAV_R11_HoistGantry           - 15m-tall, 13m x 11m extra-wide-span 4-post oak gantry + twin 2.8m iron sheaves
  4. SM_CAV_R11_SuspendedOreCage      - Tilted iron-barred ore cage (4.95m clear above floor) + haulage & winch chains
  5. SM_CAV_R11_WestCatwalkKit        - 5.2m-wide West perimeter catwalk (Z=0) + Mid-West (4.2m) & SW (4.8m) wide stairs
  6. SM_CAV_R11_DoubleDrumWinch       - Geared double-drum forged-iron & oak hoist winch anchored on West catwalk
  7. SM_CAV_R11_EastSwitchbackRamp    - 5.4m-wide 9.5-deg stone-walled timber haulage ramp (0 -> -180 -> -360 cm)
  8. SM_CAV_R11_OreBunkerHopper       - Elevated timber & forged-iron gravity ore-bin hopper & chute on Mid-East landing
  9. SM_CAV_R11_FloorRailLine         - Ground-conformed narrow-gauge oak sleepers + forged-iron tracks (North + Arena)

100% Unified Material Slots (reuses verified zero-error Mine Room 01 master materials):
  - DarkWood   -> M_CAV_R10_MineWeatheredOak
  - ScaleIron  -> MI_DarkForgedIron
  - MineRock   -> MI_CAV_R10_MineWallRock (all stone plinths, retaining walls, steps & ore chunks match floor!)
  - QuixelRope -> MI_CAV_Quixel_Rope
"""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix

TOOLS_DIR = Path(r"D:/FPS3D/FPSGAME/Tools/WorldGeneration/QuarryCavern")
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import build_cavern_r8_camp_and_terrain as R8

# Shared Spatial Constants (Exact UE World cm — Single Source of Truth for R11!)
M2_CTR_X  = 5550.0
M2_CTR_Y  = -10550.0
ENTRY_Z   = 18.0      # Seamless match to Mine Room 01 South Exit floor
UPPER_Z   = 0.0       # North Terrace & West Catwalk deck elevation
MID_Z     = -180.0    # East Mid-Level Ore Bunker platform elevation
PIT_Z     = -360.0    # Massive 26m x 22m wide-open dry central arena floor
SUMP_Z    = -428.0    # West-wall edge drainage trench bottom
WATER_Z   = -392.0    # West-wall seepage water surface

GANTRY_HX = 650.0     # 13.0 m wide pier spacing (12.0 m clear floor width!)
GANTRY_HY = 550.0     # 11.0 m deep pier spacing (10.0 m clear floor depth!)
SHEAVE_Z  = 1116.0    # Crown sheave center Z (top rim 1256cm -> 54+cm air gap below 1310cm karst ceiling ridge!)
CAGE_Z    = 155.0     # Suspended cage bottom at +135 cm -> 4.95 m clear combat headroom above -360!

WINCH_XY  = (3680.0, -10550.0)   # Centered on West Catwalk aligned straight with crown sheaves!
SOUTH_PORTAL_XY = (5550.0, -12520.0)


def _clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def add_box_ue(bm, center_ue, size_ue, rot_pyr=(0.0, 0.0, 0.0), mat_idx=0, bevel_cm=0.5):
    faces_before = set(bm.faces)
    res = R8.add_box_ue(bm, center_ue, size_ue, rot_pyr=rot_pyr, mat_idx=mat_idx, bevel_cm=bevel_cm)
    # Ensure EVERY newly created face (including bevel chamfers!) inherits exact mat_idx (fixes DarkWood leak on ScaleIron/DeckPlank/MineRock!)
    for f in bm.faces:
        if f not in faces_before:
            f.material_index = mat_idx
    return res


def add_beam_ue(bm, p0, p1, thick_y: float, thick_z: float, mat_idx=0, bevel_cm=0.4):
    """Creates a solid rectangular timber or iron beam spanning exact 3D UE points p0 -> p1."""
    v0 = Vector(p0)
    v1 = Vector(p1)
    dv = v1 - v0
    length = dv.length
    if length < 1e-2:
        return
    mid = (v0 + v1) * 0.5
    yaw = math.degrees(math.atan2(dv.y, dv.x))
    horiz = math.hypot(dv.x, dv.y)
    pitch = math.degrees(math.atan2(dv.z, max(1e-4, horiz)))
    add_box_ue(bm, (mid.x, mid.y, mid.z), (length, thick_y, thick_z),
               rot_pyr=(pitch, yaw, 0.0), mat_idx=mat_idx, bevel_cm=bevel_cm)


def add_cyl_ue(bm, p0, p1, r0: float, r1: float, segs=10, mat_idx=0, bend_cm=0.0):
    return R8.add_cylinder_ue(bm, p0, p1, r0, r1, segs=segs, mat_idx=mat_idx, bend_cm=bend_cm)


def add_chain_link_span(bm, p0, p1, link_r=4.2, segs=7, mat_idx=1, sag_cm=14.0):
    """Sculpts a bold readable dark forged-iron chain/cable span with realistic catenary sag & periodic link collars."""
    v0 = Vector(p0)
    v1 = Vector(p1)
    n_seg = max(6, int((v1 - v0).length / 75.0))
    pts = []
    for i in range(n_seg + 1):
        t = i / n_seg
        p = v0.lerp(v1, t)
        p.z -= sag_cm * 4.0 * t * (1.0 - t)
        pts.append(p)
    for i in range(n_seg):
        add_cyl_ue(bm, pts[i], pts[i + 1], link_r, link_r, segs=segs, mat_idx=mat_idx)
        # Periodic forged link bulge for silhouette readability at distance
        if i % 2 == 0:
            pm = pts[i].lerp(pts[i + 1], 0.5)
            d = (pts[i + 1] - pts[i]).normalized()
            add_cyl_ue(bm, pm - d * 6.5, pm + d * 6.5, link_r * 1.48, link_r * 1.48, segs=segs, mat_idx=mat_idx)


def add_spoked_sheave_wheel(bm, center_ue, radius_cm=138.0, rim_w=24.0, rim_thick=16.0, axis="X", mat_idx=1):
    """Sculpts a heavy spoked forged-iron mine winding sheave wheel centered at center_ue."""
    cx, cy, cz = center_ue
    n_seg = 24
    for i in range(n_seg):
        a0 = 2.0 * math.pi * i / n_seg
        a1 = 2.0 * math.pi * (i + 1) / n_seg
        if axis == "X":
            p0 = (cx, cy + radius_cm * math.cos(a0), cz + radius_cm * math.sin(a0))
            p1 = (cx, cy + radius_cm * math.cos(a1), cz + radius_cm * math.sin(a1))
            # Outer grooved flanges (left & right rim cheeks)
            for dx in (-rim_w * 0.42, rim_w * 0.42):
                add_beam_ue(bm, (p0[0] + dx, p0[1], p0[2]), (p1[0] + dx, p1[1], p1[2]), 6.0, rim_thick * 1.35, mat_idx=mat_idx, bevel_cm=0.3)
            add_beam_ue(bm, p0, p1, rim_w * 0.65, rim_thick * 0.72, mat_idx=mat_idx, bevel_cm=0.3)
        else:
            p0 = (cx + radius_cm * math.cos(a0), cy, cz + radius_cm * math.sin(a0))
            p1 = (cx + radius_cm * math.cos(a1), cy, cz + radius_cm * math.sin(a1))
            for dy in (-rim_w * 0.42, rim_w * 0.42):
                add_beam_ue(bm, (p0[0], p0[1] + dy, p0[2]), (p1[0], p1[1] + dy, p1[2]), 6.0, rim_thick * 1.35, mat_idx=mat_idx, bevel_cm=0.3)
            add_beam_ue(bm, p0, p1, rim_w * 0.65, rim_thick * 0.72, mat_idx=mat_idx, bevel_cm=0.3)
    # 8 radial forged-iron spokes + central hub
    for s in range(8):
        ang = 2.0 * math.pi * s / 8.0
        if axis == "X":
            pe = (cx, cy + (radius_cm - 8.0) * math.cos(ang), cz + (radius_cm - 8.0) * math.sin(ang))
        else:
            pe = (cx + (radius_cm - 8.0) * math.cos(ang), cy, cz + (radius_cm - 8.0) * math.sin(ang))
        add_beam_ue(bm, (cx, cy, cz), pe, 9.0, 9.0, mat_idx=mat_idx, bevel_cm=0.3)
    if axis == "X":
        add_cyl_ue(bm, (cx - rim_w * 0.85, cy, cz), (cx + rim_w * 0.85, cy, cz), 28.0, 28.0, segs=12, mat_idx=mat_idx)
    else:
        add_cyl_ue(bm, (cx, cy - rim_w * 0.85, cz), (cx, cy + rim_w * 0.85, cz), 28.0, 28.0, segs=12, mat_idx=mat_idx)


def add_faceted_ore_chunk(bm, center_ue, radius_cm: float, seed: int, mat_idx=2):
    """Sculpts a sharp angular cleaved charcoal-shale ore boulder chunk."""
    rng = random.Random(seed)
    ret = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=radius_cm * 0.01)
    verts = ret["verts"]
    sx = rng.uniform(0.78, 1.32)
    sy = rng.uniform(0.75, 1.28)
    sz = rng.uniform(0.62, 1.05)
    # 3 random cleavage planes to give crisp quarried shale facets
    planes = []
    for _ in range(3):
        n = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.8, 1.0))).normalized()
        planes.append((n, rng.uniform(0.55, 0.82) * radius_cm * 0.01))
    cx, cy, cz = center_ue[0] * 0.01, -center_ue[1] * 0.01, center_ue[2] * 0.01
    for v in verts:
        p = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
        for pn, pd in planes:
            proj = p.dot(pn)
            if proj > pd:
                p -= pn * (proj - pd) * 0.72
        v.co = Vector((p.x + cx, p.y + cy, p.z + cz))
    vset = set(verts)
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.material_index = mat_idx
            f.smooth = False


def load_fbx_ue_mesh(fbx_path: Path):
    """Loads any FBX into UE-space (verts, tris) matching UE5 FBX import coordinate & winding convention."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    verts, tris = [], []
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        mw, me = obj.matrix_world, obj.data
        me.calc_loop_triangles()
        base = len(verts)
        for v in me.vertices:
            w = mw @ v.co
            verts.append(Vector((w.x * 100.0, -w.y * 100.0, w.z * 100.0)))
        for tri in me.loop_triangles:
            tris.append((base + tri.vertices[0], base + tri.vertices[2], base + tri.vertices[1]))
    return verts, tris


def _hash_u32(x: int) -> float:
    x = (x ^ 0x27D4EB2D) & 0xFFFFFFFF
    x = ((x >> 15) ^ x) * 0x85EBCA6B & 0xFFFFFFFF
    x = ((x >> 13) ^ x) * 0xC2B2AE35 & 0xFFFFFFFF
    x = (x >> 16) ^ x
    return (x & 0xFFFFFF) / float(0x1000000)


def export_r11_kit(bm, asset_name: str, fbx_path: Path, mat_names: list[str],
                   floor_z_fn=None, world_offset_xy=(0.0, 0.0),
                   u_scale_m=0.78, v_scale_m=1.62):
    """Exports a sculpted R11 kit with TRUE per-island PCA grain-aligned UVs, randomized per-board UV
    offset/flip/scale breakup (ZERO plank repetition!), and ground-contact damp/AO/age Vertex Colors (SRGB)!
      VC.r = 1.0 - mud_hem (bottom 0..60cm floor/water contact grime & capillary dampness!)
      VC.g = crevice_AO    (natural contact shadowing near floor & under joints!)
      VC.b = per_piece_age (unique deterministic board tone seed for M_CAV_R10_MineWeatheredOak / MI_*!)"""
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.verts.index_update()

    # 1) Connected mesh islands (each board, beam, post, sleeper, stone block gets independent UVs & tone!)
    n_verts = len(bm.verts)
    vert_island = [-1] * n_verts
    islands = []
    for v0 in bm.verts:
        vi0 = v0.index
        if vert_island[vi0] >= 0:
            continue
        iid = len(islands)
        stack = [v0]
        vert_island[vi0] = iid
        iverts = []
        while stack:
            cur = stack.pop()
            iverts.append(cur)
            for e in cur.link_edges:
                ov = e.other_vert(cur)
                oi = ov.index
                if vert_island[oi] < 0:
                    vert_island[oi] = iid
                    stack.append(ov)
        islands.append(iverts)

    # 2) Exact 3D PCA principal grain direction + randomized UV offset, mirror-flip, stretch & board tone per island!
    island_grain = []
    island_rand = []
    for iid, iverts in enumerate(islands):
        n_iv = len(iverts)
        cx = sum(v.co.x for v in iverts) / max(1, n_iv)
        cy = sum(v.co.y for v in iverts) / max(1, n_iv)
        cz = sum(v.co.z for v in iverts) / max(1, n_iv)
        cxx = cyy = czz = cxy = cxz = cyz = 0.0
        for v in iverts:
            dx, dy, dz = v.co.x - cx, v.co.y - cy, v.co.z - cz
            cxx += dx * dx; cyy += dy * dy; czz += dz * dz
            cxy += dx * dy; cxz += dx * dz; cyz += dy * dz
        cov = np.array([[cxx, cxy, cxz], [cxy, cyy, cyz], [cxz, cyz, czz]], dtype=np.float64)
        _, evecs = np.linalg.eigh(cov)
        ev = evecs[:, 2]
        gdir = Vector((float(ev[0]), float(ev[1]), float(ev[2])))
        if gdir.length < 1e-6:
            gdir = Vector((0.0, 0.0, 1.0))
        else:
            gdir.normalize()
        if abs(gdir.z) >= max(abs(gdir.x), abs(gdir.y)):
            if gdir.z < 0.0: gdir = -gdir
        elif abs(gdir.y) >= abs(gdir.x):
            if gdir.y < 0.0: gdir = -gdir
        else:
            if gdir.x < 0.0: gdir = -gdir
        island_grain.append(gdir)

        seed_base = (
            int(round(cx * 43.0)) * 73856093
            ^ int(round(cy * 47.0)) * 19349663
            ^ int(round(cz * 53.0)) * 83492791
            ^ (iid * 2654435761)
        )
        u_off  = _hash_u32(seed_base + 11) * 5.3
        v_off  = _hash_u32(seed_base + 29) * 5.3
        u_flip = -1.0 if _hash_u32(seed_base + 41) < 0.5 else 1.0
        v_flip = -1.0 if _hash_u32(seed_base + 67) < 0.5 else 1.0
        sc_jit = 0.86 + 0.30 * _hash_u32(seed_base + 83)
        tone   = _hash_u32(seed_base + 101)
        island_rand.append((u_off, v_off, u_flip, v_flip, sc_jit, tone))

    # 3) Write PCA grain-aligned UVs & floor-contact damp/AO/board-tone Vertex Colors!
    uv_layer = bm.loops.layers.uv.new("UVMap")
    col_layer = bm.loops.layers.color.new("Col")
    wood_slots = {
        i for i, mn in enumerate(mat_names)
        if any(w in mn.lower() for w in ("wood", "oak", "timber", "plank", "sleeper"))
    }
    wx0, wy0 = float(world_offset_xy[0]), float(world_offset_xy[1])

    # Pre-cache vertex floor heights to keep export super fast even for 12k-tri kits
    vert_mud_ao = {}
    if floor_z_fn is not None:
        # Quantize XY to 16 cm grid cache so repeated nearby vertices reuse BVH lookups!
        fz_cache = {}
        for v in bm.verts:
            ux = v.co.x * 100.0 + wx0
            uy = -v.co.y * 100.0 + wy0
            uz = v.co.z * 100.0
            ck = (int(round(ux / 16.0)), int(round(uy / 16.0)))
            fz = fz_cache.get(ck)
            if fz is None:
                fz = float(floor_z_fn(ux, uy))
                fz_cache[ck] = fz
            # Also account for West seepage trench capillary water-wicking (X < 4060, Y in [-11550..-9180])!
            h_floor = uz - fz
            mud = _clamp(1.0 - h_floor / 58.0, 0.0, 1.0)
            if ux < 4080.0 and -11580.0 <= uy <= -9120.0:
                h_water = uz - WATER_Z
                mud = max(mud, _clamp(1.0 - h_water / 88.0, 0.0, 1.0))
            ao = _clamp(0.56 + 0.40 * _clamp(h_floor / 72.0, 0.0, 1.0), 0.52, 0.96)
            vert_mud_ao[v.index] = (mud, ao)

    for f in bm.faces:
        iid = vert_island[f.verts[0].index]
        gdir = island_grain[iid]
        u_off, v_off, u_flip, v_flip, sc_jit, tone = island_rand[iid]
        n = f.normal
        is_wood = (f.material_index in wood_slots)
        if is_wood:
            if abs(n.dot(gdir)) > 0.85:
                ref = Vector((1.0, 0.0, 0.0)) if abs(gdir.x) < 0.8 else Vector((0.0, 1.0, 0.0))
                t_u = gdir.cross(ref).normalized()
                t_v = gdir.cross(t_u).normalized()
            else:
                t_v = gdir
                t_u = n.cross(t_v)
                if t_u.length < 1e-5:
                    t_u = Vector((1.0, 0.0, 0.0))
                else:
                    t_u.normalize()
            for lp in f.loops:
                co = lp.vert.co
                uu = (co.dot(t_u) * u_flip) / (u_scale_m * sc_jit) + u_off
                vv = (co.dot(t_v) * v_flip) / (v_scale_m * sc_jit) + v_off
                lp[uv_layer].uv = (uu, vv)
                mud, ao = vert_mud_ao.get(lp.vert.index, (0.0, 0.92))
                # Subtle underside darkening on soffits/under-edges for crisp structural depth
                ao_f = _clamp(ao * (0.86 if n.z < -0.5 else 1.0), 0.44, 0.96)
                lp[col_layer] = (_clamp(1.0 - mud, 0.05, 0.98), ao_f, _clamp(tone, 0.02, 0.98), 1.0)
        else:
            anx, any_, anz = abs(n.x), abs(n.y), abs(n.z)
            for lp in f.loops:
                co = lp.vert.co
                if anz >= anx and anz >= any_:
                    lp[uv_layer].uv = (co.x / 1.45, co.y / 1.45)
                elif anx >= any_:
                    lp[uv_layer].uv = (co.y / 1.45, co.z / 1.45)
                else:
                    lp[uv_layer].uv = (co.x / 1.45, co.z / 1.45)
                mud, ao = vert_mud_ao.get(lp.vert.index, (0.0, 0.94))
                lp[col_layer] = (_clamp(1.0 - mud, 0.08, 0.98), ao, 0.50, 1.0)

    # Export to FBX with SRGB Vertex Colors (matching UE5 import_vcols=True exact bounds!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new(asset_name)
    bm.to_mesh(me)
    bm.free()
    for mname in mat_names:
        mat = bpy.data.materials.new(mname)
        me.materials.append(mat)
    me.update()

    obj = bpy.data.objects.new(asset_name, me)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="SRGB",
    )

    me.calc_loop_triangles()
    ue_v = [Vector((v.co.x * 100.0, -v.co.y * 100.0, v.co.z * 100.0)) for v in me.vertices]
    ue_t = [(t.vertices[0], t.vertices[2], t.vertices[1]) for t in me.loop_triangles]
    mn = [round(min(v[i] for v in ue_v), 2) for i in range(3)]
    mx = [round(max(v[i] for v in ue_v), 2) for i in range(3)]
    meta = {
        "name": asset_name,
        "fbx": str(fbx_path),
        "min_cm": mn,
        "max_cm": mx,
        "size_cm": [round(mx[i] - mn[i], 2) for i in range(3)],
        "tris": len(ue_t),
    }
    print(f"[KIT-R11] {asset_name} -> {fbx_path.name} | size_cm={meta['size_cm']} tris={meta['tris']} islands={len(islands)}")
    return meta, (ue_v, ue_t)


# =============================================================================
# 1) NORTH CONNECTING TIMBER DRIFT GALLERY (Y=-7540..-8400, Z=+18 -> 0 cm)
# =============================================================================
def sculpt_north_drift_gallery(fbx_path: Path, floor_z_fn=None):
    """4 heavy battered weathered-oak mine bents + staggered open-slat lagging connecting Mine01 -> Mine02."""
    bm = bmesh.new()
    # Slots: 0=DarkWood, 1=ScaleIron
    bent_ys = (-7560.0, -7830.0, -8100.0, -8370.0)
    rng = random.Random(11001)

    for bi, by in enumerate(bent_ys):
        t = bi / max(1, len(bent_ys) - 1)
        zf = _lerp(ENTRY_Z, UPPER_Z, t)
        # Battered side posts (±204cm floor -> ±178cm cap at zf + 345cm) + deeply buried sills (-48 cm)
        for sx in (-1.0, 1.0):
            p_bot = (M2_CTR_X + sx * 204.0, by, zf - 48.0)
            p_top = (M2_CTR_X + sx * 178.0, by, zf + 345.0)
            add_beam_ue(bm, p_bot, p_top, 30.0, 30.0, mat_idx=0, bevel_cm=0.7)
            # Forged-iron collar strap + stone-side timber footing shoe
            add_box_ue(bm, (M2_CTR_X + sx * 194.0, by, zf + 22.0), (36.0, 34.0, 16.0), mat_idx=1, bevel_cm=0.3)
            # 45-deg knee brace into cap beam
            add_beam_ue(bm, (M2_CTR_X + sx * 184.0, by, zf + 245.0),
                        (M2_CTR_X + sx * 96.0, by, zf + 335.0), 22.0, 22.0, mat_idx=0, bevel_cm=0.5)
            # Forged-iron knee gusset strap
            add_box_ue(bm, (M2_CTR_X + sx * 176.0, by, zf + 334.0), (34.0, 36.0, 20.0), mat_idx=1, bevel_cm=0.3)
        # Heavy cap lintel beam
        add_box_ue(bm, (M2_CTR_X, by, zf + 354.0), (416.0, 32.0, 34.0), mat_idx=0, bevel_cm=0.7)
        add_box_ue(bm, (M2_CTR_X, by, zf + 354.0), (22.0, 36.0, 38.0), mat_idx=1, bevel_cm=0.3)

    # Staggered open-slat wall & crown lagging spanning between bents (craggy rock peeks organically behind!)
    for bi in range(len(bent_ys) - 1):
        y0, y1 = bent_ys[bi], bent_ys[bi + 1]
        z0 = _lerp(ENTRY_Z, UPPER_Z, bi / (len(bent_ys) - 1))
        z1 = _lerp(ENTRY_Z, UPPER_Z, (bi + 1) / (len(bent_ys) - 1))
        for sx in (-1.0, 1.0):
            for h_off in (55.0, 128.0, 204.0, 282.0):
                px_off = _lerp(206.0, 184.0, h_off / 345.0) + rng.uniform(-3.0, 3.0)
                add_beam_ue(bm, (M2_CTR_X + sx * px_off, y0 + 12.0, z0 + h_off),
                            (M2_CTR_X + sx * px_off, y1 - 12.0, z1 + h_off), 10.0, 28.0, mat_idx=0, bevel_cm=0.4)
        # Crown overhead lagging beams (5 spaced planks -> dramatic rock shadow between slats)
        for lx in (-150.0, -78.0, 0.0, 78.0, 150.0):
            add_beam_ue(bm, (M2_CTR_X + lx, y0 + 14.0, z0 + 378.0 + rng.uniform(-2, 2)),
                        (M2_CTR_X + lx, y1 - 14.0, z1 + 378.0 + rng.uniform(-2, 2)), 30.0, 12.0, mat_idx=0, bevel_cm=0.4)

    return export_r11_kit(bm, "SM_CAV_R11_NorthDriftGallery", fbx_path, ["DarkWood", "ScaleIron"], floor_z_fn=floor_z_fn)


# =============================================================================
# 2) NORTH PANORAMIC OVERLOOK TERRACE (16m+ WIDE, Z=0) + 7.0m WIDE GRAND STAIRS (0 -> -360)
# =============================================================================
def sculpt_north_terrace_and_stairs(fbx_path: Path, floor_z_fn=None, vdb_sdf_fn=None):
    """Spacious North stone-and-timber overlook terrace spanning full cavern width from NW rock wall
    to NE rock wall (Z=0), with symmetric rock-fitted NE & NW corner timber deck landings closing
    both open pits seamlessly into West Catwalk & East Switchback Ramp, NE rail extension + bolted
    bumper stop, stepped battered stone retaining foundation down to Z=-455 cm, staggered multi-board
    oak deck planks (DeckPlank slot), clean zero-clip balustrades, and 7.0m Grand Stairs!"""
    bm = bmesh.new()
    # Slots: 0=DarkWood (structural), 1=ScaleIron, 2=MineRock, 3=DeckPlank (walkable boards & treads!)
    rng = random.Random(11002)
    if vdb_sdf_fn is None:
        import build_cavern_vdb_shell as _vdb
        vdb_sdf_fn = _vdb.eval_point_sdf

    # Helper: find rock-tucked outer X boundary along a given Y row so planks tuck 24-38cm cleanly into curved VDB wall!
    def _wing_rock_x(y_val: float, x_start: float, x_limit: float, step: float):
        x_best = x_start
        x = x_start
        while (step > 0 and x <= x_limit) or (step < 0 and x >= x_limit):
            sdf0 = float(vdb_sdf_fn(x, y_val, UPPER_Z))
            # Stop ~32cm inside rock wall so zero gap shows while never poking outside outer shell!
            if sdf0 <= 32.0:
                x_best = x
            else:
                # Include one 28cm tuck past zero-crossing then stop
                x_best = x
                break
            x += step
        return x_best

    # A) Solid Cut-Stone Retaining Sub-Structure Foundation plunging to Z=-455 cm (strictly X=3980..7080 -> 0 overlap with EastRamp/WestCatwalk!)
    add_box_ue(bm, (5530.0, -8680.0, -236.0), (3100.0, 610.0, 438.0), mat_idx=2, bevel_cm=1.2)
    # Continuous stepped battered masonry footing plinth along South cliff toe (merges smoothly into raised terrain berm!)
    for x0_f, x1_f in [(3980.0, 5180.0), (5920.0, 7080.0)]:
        add_box_ue(bm, (0.5 * (x0_f + x1_f), -9026.0, -372.0), (x1_f - x0_f, 120.0, 152.0), mat_idx=2, bevel_cm=2.2)
    # Protruding masonry buttress pilasters + splayed lower stone footings + rough corner quoins
    for bi, bx in enumerate((4180.0, 4660.0, 5130.0, 5970.0, 6440.0, 6920.0)):
        add_box_ue(bm, (bx, -9015.0, -215.0), (88.0, 82.0, 430.0), mat_idx=2, bevel_cm=1.5)
        add_box_ue(bm, (bx, -9048.0, -356.0), (124.0, 138.0, 168.0), mat_idx=2, bevel_cm=2.0)
        # Angular quarried talus boulders fused at buttress foot for seamless organic bedrock transition
        add_faceted_ore_chunk(bm, (bx - 48.0, -9098.0, PIT_Z - 6.0), 38.0, 11200 + bi * 2, mat_idx=2)
        add_faceted_ore_chunk(bm, (bx + 46.0, -9104.0, PIT_Z - 8.0), 34.0, 11201 + bi * 2, mat_idx=2)

    # B) Main Center North Terrace Staggered Rough-Sawn Oak Plank Deck Surface (X=3980..7080, Y=-8400..-9000, Z=0.0!)
    #    Stops cleanly at X=3980 (WestCatwalk seam) & X=7080 (EastRamp west edge -> ZERO diagonal curb clipping!)
    add_box_ue(bm, (5530.0, -8690.0, -13.0), (3100.0, 620.0, 18.0), mat_idx=0, bevel_cm=0.5)
    n_planks = 20
    pw = 600.0 / n_planks
    for i in range(n_planks):
        py = -8400.0 - (i + 0.5) * pw
        x_cur = 3980.0
        first_len = rng.uniform(190.0, 390.0) if (i % 2 == 1) else rng.uniform(310.0, 440.0)
        seg_idx = 0
        while x_cur < 7078.0:
            seg_len = first_len if seg_idx == 0 else rng.uniform(280.0, 440.0)
            x_nxt = min(7080.0, x_cur + seg_len)
            if 7080.0 - x_nxt < 110.0:
                x_nxt = 7080.0
            pz = -2.0 + rng.uniform(-0.32, 0.32)
            add_box_ue(bm, (0.5 * (x_cur + x_nxt), py, pz), ((x_nxt - x_cur) - 0.8, pw - 0.5, 4.2), mat_idx=3, bevel_cm=0.35)
            x_cur = x_nxt
            seg_idx += 1

    # B2) SYMMETRIC NE & NW ROCK-FITTED CORNER TIMBER LANDING EXTENSIONS (closes BOTH open wall gaps seamlessly!)
    #     - NE Wing: X = 7080 -> curved East/North rock wall, Y = -8350 .. -9000 (100% flush Z=0 with NorthTerrace & EastRamp hinge!)
    #     - NW Wing: curved West/North rock wall -> X = 3980, Y = -8350 .. -9000 (100% flush Z=0 with NorthTerrace & WestCatwalk!)
    #     ZERO coplanar overlap, ZERO vertical step at seams, ZERO air drop-offs!
    for side_tag, y_south_stop, x_join, x_outer_lim, x_step in [
        ("NE", -9000.0, 7080.0, 7880.0,  20.0),
        ("NW", -9000.0, 3980.0, 3180.0, -20.0),
    ]:
        y_north_top = -8350.0
        n_wrows = int(round((y_north_top - y_south_stop) / 30.0))
        row_h = (y_north_top - y_south_stop) / max(1, n_wrows)
        for ri in range(n_wrows):
            ry = y_north_top - (ri + 0.5) * row_h
            # Skip rows deep inside North solid rock wall
            if float(vdb_sdf_fn(x_join + (60.0 if side_tag == "NE" else -60.0), ry, UPPER_Z)) > 48.0:
                continue
            x_wall = _wing_rock_x(ry, x_join, x_outer_lim, x_step)
            xa, xb = (min(x_join, x_wall), max(x_join, x_wall))
            if xb - xa < 40.0:
                continue
            # Solid timber sub-deck joist slab under row (Z = -22..-4 cm)
            add_box_ue(bm, (0.5 * (xa + xb), ry, -13.0), (xb - xa + 4.0, row_h + 1.0, 18.0), mat_idx=0, bevel_cm=0.4)
            # Staggered 2-board rough-hewn DeckPlank top surface flush at Z = 0.0 cm!
            span_w = xb - xa
            if span_w > 290.0:
                split_x = xa + span_w * (rng.uniform(0.36, 0.48) if (ri % 2 == 0) else rng.uniform(0.52, 0.64))
                segs = [(xa, split_x), (split_x, xb)]
            else:
                segs = [(xa, xb)]
            for sx0, sx1 in segs:
                add_box_ue(bm, (0.5 * (sx0 + sx1), ry, -2.0 + rng.uniform(-0.30, 0.30)),
                           ((sx1 - sx0) - 0.8, row_h - 0.5, 4.2), mat_idx=3, bevel_cm=0.35)

        # Heavy perimeter structural joists & grounded foundations under each wing!
        if side_tag == "NE":
            # Solid cut-stone retaining foundation under NE landing matching North Terrace & East Ramp masonry (to Z=-455!)
            add_box_ue(bm, (7440.0, -8705.0, -236.0), (620.0, 590.0, 438.0), mat_idx=2, bevel_cm=1.4)
            # Heavy oak cross-joists under NE deck
            for jy in (-8560.0, -8780.0, -8990.0):
                add_box_ue(bm, (7440.0, jy, -30.0), (620.0, 26.0, 28.0), mat_idx=0, bevel_cm=0.5)
            # Seamless narrow-gauge rail extension North from East Ramp hinge (Y=-9002 -> -8630) + Heavy Oak/Iron Bumper Stop!
            for r_off in (-48.0, 48.0):
                add_beam_ue(bm, (7350.0 + r_off, -9002.0, 4.5), (7350.0 + r_off, -8630.0, 4.5), 7.2, 8.2, mat_idx=1, bevel_cm=0.2)
            # Rail end sleepers + rugged forged-iron & oak buffer stop block before North rock wall (no dangling rail ends!)
            for sy_t in (-8950.0, -8885.0, -8820.0, -8755.0, -8690.0, -8630.0):
                add_box_ue(bm, (7350.0, sy_t, 1.4), (154.0, 20.0, 3.6), mat_idx=0, bevel_cm=0.35)
                for r_off in (-48.0, 48.0):
                    add_box_ue(bm, (7350.0 + r_off, sy_t, 3.8), (14.0, 21.0, 1.6), mat_idx=1, bevel_cm=0.15)
            # Bolted A-frame oak & iron buffer beam at Y=-8618
            for sx_b in (-68.0, 68.0):
                add_beam_ue(bm, (7350.0 + sx_b, -8628.0, 0.0), (7350.0 + sx_b, -8608.0, 62.0), 18.0, 18.0, mat_idx=0, bevel_cm=0.4)
                add_beam_ue(bm, (7350.0 + sx_b, -8560.0, 0.0), (7350.0 + sx_b, -8608.0, 56.0), 16.0, 16.0, mat_idx=0, bevel_cm=0.4)
                add_box_ue(bm, (7350.0 + sx_b, -8612.0, 48.0), (22.0, 24.0, 12.0), mat_idx=1, bevel_cm=0.2)
            add_box_ue(bm, (7350.0, -8616.0, 50.0), (178.0, 24.0, 24.0), mat_idx=0, bevel_cm=0.5)
            add_box_ue(bm, (7350.0, -8629.0, 50.0), (168.0, 5.0, 18.0), mat_idx=1, bevel_cm=0.2)
            # Clean single 90-deg corner post joining North Terrace East balustrade (7084, -8984) -> East Ramp rail (7092, -9000)!
            add_box_ue(bm, (7090.0, -8992.0, 52.0), (22.0, 22.0, 108.0), mat_idx=0, bevel_cm=0.5)
            add_box_ue(bm, (7090.0, -8992.0, 94.0), (25.0, 25.0, 6.0), mat_idx=1, bevel_cm=0.2)
        else:
            # Symmetric NW Wing heavy timber support bents + deeply rooted splayed stone footings (to Z=-520 cm!)
            for jy in (-8560.0, -8780.0, -8992.0):
                add_box_ue(bm, (3660.0, jy, -32.0), (660.0, 26.0, 28.0), mat_idx=0, bevel_cm=0.5)
                for px in (3440.0, 3700.0, 3952.0):
                    add_beam_ue(bm, (px, jy, -518.0), (px, jy, -22.0), 28.0, 28.0, mat_idx=0, bevel_cm=0.6)
                    add_box_ue(bm, (px, jy, PIT_Z - 32.0), (56.0, 56.0, 108.0), mat_idx=2, bevel_cm=1.4)
                    add_box_ue(bm, (px, jy, PIT_Z - 76.0), (80.0, 80.0, 76.0), mat_idx=2, bevel_cm=2.2)
                    add_box_ue(bm, (px, jy, PIT_Z + 22.0), (36.0, 36.0, 10.0), mat_idx=1, bevel_cm=0.3)
            # Symmetric heavy oak perimeter curb & rock-side knee beam along NW landing
            add_box_ue(bm, (3660.0, -8480.0, 10.0), (540.0, 20.0, 20.0), mat_idx=0, bevel_cm=0.5)

    # Heavy fascia edge beam along Y=-9000 (spanning X=3960..7100)
    add_box_ue(bm, (5530.0, -9002.0, -14.0), (3140.0, 26.0, 32.0), mat_idx=0, bevel_cm=0.6)

    # C) Sturdy Waist-High Oak & Stone Balustrades along South Terrace Edge
    #    - West balustrade X=3966..5180 meets WestCatwalk east rail cleanly at corner post (3966, -8984)!
    #    - East balustrade X=5920..7084 meets EastRamp corner transition post cleanly at (7084, -8984)!
    for x0, x1 in [(3966.0, 5180.0), (5920.0, 7084.0)]:
        span = x1 - x0
        xc = 0.5 * (x0 + x1)
        add_box_ue(bm, (xc, -8984.0, 98.0), (span + 12.0, 18.0, 12.0), mat_idx=0, bevel_cm=0.5)
        add_box_ue(bm, (xc, -8984.0, 52.0), (span, 12.0, 10.0), mat_idx=0, bevel_cm=0.4)
        add_box_ue(bm, (xc, -8984.0, 10.0), (span, 18.0, 14.0), mat_idx=0, bevel_cm=0.4)
        n_post = max(2, int(round(span / 190.0)))
        for pi in range(n_post + 1):
            px = _lerp(x0, x1, pi / n_post)
            add_box_ue(bm, (px, -8984.0, 52.0), (18.0, 18.0, 106.0), mat_idx=0, bevel_cm=0.5)
            add_box_ue(bm, (px, -8984.0, 94.0), (21.0, 21.0, 6.0), mat_idx=1, bevel_cm=0.2)

    # Heavy Cut-Stone Newel Pillars framing the 7.0m Grand Stair head (X=5165 & X=5935, Y=-8985)
    for nx in (5165.0, 5935.0):
        add_box_ue(bm, (nx, -8985.0, 62.0), (54.0, 54.0, 130.0), mat_idx=2, bevel_cm=1.5)
        add_box_ue(bm, (nx, -8985.0, 129.0), (64.0, 64.0, 16.0), mat_idx=2, bevel_cm=1.2)

    # D) 7.0 m-WIDE GRAND STONE-AND-TIMBER STAIRS (X=5200..5900, Y=-9000..-9620, Z=0 -> -360 cm!)
    n_steps = 18
    y_top, y_bot = -9000.0, -9620.0
    step_run = (y_top - y_bot) / n_steps
    step_rise = (UPPER_Z - PIT_Z) / n_steps
    for si in range(n_steps):
        sy_front = y_top - (si + 1) * step_run
        sy_back  = y_top - si * step_run + 12.0
        sz_top   = UPPER_Z - (si + 1) * step_rise
        sz_bot   = PIT_Z - 75.0  # deeply rooted below undulating pit floor
        sy_c = 0.5 * (sy_front + sy_back)
        sy_len = sy_back - sy_front
        sz_c = 0.5 * (sz_top + sz_bot)
        sz_h = sz_top - sz_bot
        add_box_ue(bm, (M2_CTR_X, sy_c, sz_c - 3.0), (704.0, sy_len, sz_h - 6.0), mat_idx=2, bevel_cm=0.8)
        # Split each 7.0m oak tread into 2 staggered rough-hewn DeckPlank boards!
        split_x = M2_CTR_X + rng.uniform(-110.0, 110.0)
        for bx0, bx1 in [(M2_CTR_X - 350.0, split_x), (split_x, M2_CTR_X + 350.0)]:
            add_box_ue(bm, (0.5 * (bx0 + bx1), sy_front + step_run * 0.52, sz_top - 3.2 + rng.uniform(-0.2, 0.2)),
                       ((bx1 - bx0) - 0.8, step_run + 3.6, 6.4), mat_idx=3, bevel_cm=0.4)

    # Heavy Cut-Stone Flanking Cheek Walls + Ground-Contact Footing Collars along both sides of Grand Stairs
    for sx in (-1.0, 1.0):
        cx = M2_CTR_X + sx * 372.0
        for seg in range(6):
            t0, t1 = seg / 6.0, (seg + 1) / 6.0
            yy0, yy1 = _lerp(y_top, y_bot, t0), _lerp(y_top, y_bot, t1)
            zz_top = _lerp(UPPER_Z + 72.0, PIT_Z + 82.0, 0.5 * (t0 + t1))
            zz_bot = PIT_Z - 75.0
            add_box_ue(bm, (cx, 0.5 * (yy0 + yy1), 0.5 * (zz_top + zz_bot)),
                       (46.0, abs(yy1 - yy0) + 14.0, zz_top - zz_bot), mat_idx=2, bevel_cm=1.4)
        add_beam_ue(bm, (cx, y_top, UPPER_Z + 98.0), (cx, y_bot - 15.0, PIT_Z + 96.0), 24.0, 14.0, mat_idx=0, bevel_cm=0.5)
        # Bottom cut-stone foot newel pillar + splayed ground footing slab
        add_box_ue(bm, (cx, y_bot - 22.0, PIT_Z + 38.0), (58.0, 58.0, 148.0), mat_idx=2, bevel_cm=1.4)
        add_box_ue(bm, (cx, y_bot - 22.0, PIT_Z - 16.0), (88.0, 88.0, 82.0), mat_idx=2, bevel_cm=2.0)

    return export_r11_kit(bm, "SM_CAV_R11_NorthTerraceAndStairs", fbx_path,
                          ["DarkWood", "ScaleIron", "MineRock", "DeckPlank"], floor_z_fn=floor_z_fn)


# =============================================================================
# 3) COLOSSAL 15m EXTRA-WIDE-SPAN 4-POST OAK HOIST GANTRY (13m x 11m PIER SPACING!)
# =============================================================================
def sculpt_hoist_gantry(fbx_path: Path, floor_z_fn=None):
    """Monumental 15m-tall weathered dark oak 4-post Mine Hoist Gantry centered at local (0, 0, 0)
    (placed at world (5550, -10550, 0)). Features deeply rooted splayed stepped stone footings +
    quarried corner buttress boulders so plinths emerge organically out of the undulating bedrock!"""
    bm = bmesh.new()
    # Slots: 0=DarkWood, 1=ScaleIron, 2=MineRock
    top_z = 1000.0
    plinth_top = PIT_Z + 125.0
    base_hx, base_hy = GANTRY_HX, GANTRY_HY
    top_hx, top_hy   = GANTRY_HX - 90.0, GANTRY_HY - 75.0
    rng = random.Random(11003)

    def post_pt(sx: float, sy: float, z: float):
        t = _clamp((z - plinth_top) / max(1.0, top_z - plinth_top), 0.0, 1.0)
        return (sx * _lerp(base_hx, top_hx, t), sy * _lerp(base_hy, top_hy, t), z)

    # 4 Massive Splayed Stone Plinths + Quarried Footing Boulders + Battered Oak Corner Posts
    pier_idx = 0
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            px0, py0 = sx * base_hx, sy * base_hy
            # Broad splayed lower rock footing plunging deeply to PIT_Z - 88 cm (-448 cm -> 0 gap on any mound!)
            add_box_ue(bm, (px0, py0, PIT_Z - 26.0), (186.0, 186.0, 124.0), mat_idx=2, bevel_cm=3.5)
            # Mid cut-stone masonry block + stepped collar cap
            add_box_ue(bm, (px0, py0, PIT_Z + 28.0), (146.0, 146.0, 148.0), mat_idx=2, bevel_cm=2.2)
            add_box_ue(bm, (px0, py0, plinth_top - 26.0), (116.0, 116.0, 58.0), mat_idx=2, bevel_cm=1.8)
            add_box_ue(bm, (px0, py0, plinth_top + 6.0), (126.0, 126.0, 18.0), mat_idx=2, bevel_cm=1.2)
            # 6 angular quarried stone talus quoins hugging the plinth-to-floor perimeter (kills 90-deg box edge!)
            for qi in range(6):
                ang = (2.0 * math.pi * qi / 6.0) + rng.uniform(-0.22, 0.22)
                qrad = rng.uniform(76.0, 102.0)
                add_faceted_ore_chunk(
                    bm, (px0 + qrad * math.cos(ang), py0 + qrad * math.sin(ang), PIT_Z + rng.uniform(-2.0, 12.0)),
                    rng.uniform(32.0, 48.0), 11300 + pier_idx * 10 + qi, mat_idx=2,
                )
            pier_idx += 1
            # Heavy iron base anchor shoe + corner bolts
            add_box_ue(bm, (px0, py0, plinth_top + 28.0), (54.0, 54.0, 26.0), mat_idx=1, bevel_cm=0.5)
            add_box_ue(bm, (px0, py0, plinth_top + 16.0), (74.0, 74.0, 6.0), mat_idx=1, bevel_cm=0.3)
            # Massive battered oak corner column (44 cm thick!)
            p_bot = post_pt(sx, sy, plinth_top + 8.0)
            p_top = post_pt(sx, sy, top_z + 25.0)
            add_beam_ue(bm, p_bot, p_top, 44.0, 44.0, mat_idx=0, bevel_cm=1.2)
            for cz in (PIT_Z + 260.0, 180.0, 520.0, 840.0, top_z - 12.0):
                cp = post_pt(sx, sy, cz)
                add_box_ue(bm, cp, (52.0, 52.0, 18.0), mat_idx=1, bevel_cm=0.4)

    # HIGH-OVERHEAD N/S ARCH CROSS-BEAMS & KNEE BRACES (strictly Z >= +520 cm = 8.8m clear above arena floor!)
    for sy in (-1.0, 1.0):
        for bz in (820.0, top_z):
            pL = post_pt(-1.0, sy, bz)
            pR = post_pt(+1.0, sy, bz)
            add_beam_ue(bm, (pL[0] - 50.0, pL[1], bz), (pR[0] + 50.0, pR[1], bz), 40.0, 44.0, mat_idx=0, bevel_cm=1.0)
        # Dramatic diagonal oak knee struts framing the wide 12m arch (Z=+460 -> +820 -> +1080)
        for sx in (-1.0, 1.0):
            add_beam_ue(bm, post_pt(sx, sy, 480.0), (sx * 260.0, post_pt(sx, sy, 820.0)[1], 820.0), 32.0, 32.0, mat_idx=0, bevel_cm=0.8)
            add_beam_ue(bm, post_pt(sx, sy, 820.0), (sx * 160.0, post_pt(sx, sy, top_z)[1], top_z), 28.0, 28.0, mat_idx=0, bevel_cm=0.7)
            # Iron joint gusset plates
            add_box_ue(bm, post_pt(sx, sy, 820.0), (58.0, 52.0, 52.0), mat_idx=1, bevel_cm=0.4)

    # E/W SIDE STRUCTURAL CROSS-BEAMS & BOLD X-BRACING (above Z = +180 cm = 5.4m clear above arena floor!)
    for sx in (-1.0, 1.0):
        for bz in (220.0, 560.0, 860.0, top_z):
            pN = post_pt(sx, +1.0, bz)
            pS = post_pt(sx, -1.0, bz)
            add_beam_ue(bm, (pN[0], pN[1] + 35.0, bz), (pS[0], pS[1] - 35.0, bz), 36.0, 38.0, mat_idx=0, bevel_cm=0.9)
        # Double tier X-braces on East & West side faces (signature industrial mine silhouette!)
        for z_lo, z_hi in [(220.0, 560.0), (560.0, 860.0), (860.0, top_z)]:
            add_beam_ue(bm, post_pt(sx, +1.0, z_lo), post_pt(sx, -1.0, z_hi), 24.0, 24.0, mat_idx=0, bevel_cm=0.6)
            add_beam_ue(bm, post_pt(sx, -1.0, z_lo), post_pt(sx, +1.0, z_hi), 24.0, 24.0, mat_idx=0, bevel_cm=0.6)
            # Center X-junction forged-iron plate
            xm = 0.5 * (post_pt(sx, 1.0, z_lo)[0] + post_pt(sx, 1.0, z_hi)[0])
            add_box_ue(bm, (xm, 0.0, 0.5 * (z_lo + z_hi)), (34.0, 42.0, 42.0), mat_idx=1, bevel_cm=0.4)

    # CROWN OPEN-SLOT SHEAVE DECK (TRUE INDUSTRIAL HEADFRAME — ZERO BEAMS CROSSING WHEEL SLOT!)
    # Twin wheels spin in X-Z plane at Y=0 (Y in [-16,+16]cm, X in [-307..-23] & [+23..+307]cm, Z in [1054..1338]cm).
    # 1) Twin Parallel E-W Main Sheave Girders at Y = -58 & +58 cm (inner faces at Y = ±41 cm -> 25+ cm air clearance!)
    for by_s in (-58.0, 58.0):
        add_beam_ue(bm, (-top_hx - 20.0, by_s, top_z + 36.0), (top_hx + 20.0, by_s, top_z + 36.0), 34.0, 40.0, mat_idx=0, bevel_cm=0.8)
    # 2) Outer N-S Framing Girders STRICTLY OUTSIDE the wheels at X = ±372 cm (inner face 355 cm -> 48 cm past ±307 rim!)
    for bx_out in (-372.0, 372.0):
        add_beam_ue(bm, (bx_out, -top_hy - 20.0, top_z + 36.0), (bx_out, top_hy + 20.0, top_z + 36.0), 34.0, 38.0, mat_idx=0, bevel_cm=0.8)
    # 3) Outer E-W Tie Beams STRICTLY OUTSIDE wheel slot at Y = ±245 cm
    for by_out in (-245.0, 245.0):
        add_beam_ue(bm, (-top_hx, by_out, top_z + 12.0), (top_hx, by_out, top_z + 12.0), 30.0, 32.0, mat_idx=0, bevel_cm=0.7)
    # 4) Short N-S Load-Transfer Beams strictly OUTSIDE Y in [-41, +41] under pillow-block lines X = ±165 cm!
    for bx_t in (-165.0, 165.0):
        add_beam_ue(bm, (bx_t, -top_hy, top_z + 12.0), (bx_t, -74.0, top_z + 12.0), 28.0, 32.0, mat_idx=0, bevel_cm=0.7)
        add_beam_ue(bm, (bx_t,  74.0,   top_z + 12.0), (bx_t,  top_hy, top_z + 12.0), 28.0, 32.0, mat_idx=0, bevel_cm=0.7)

    # TWIN GIANT 2.8m-DIAMETER SPOKED FORGED-IRON WINDING SHEAVE WHEELS (X=-165 & X=+165, Y=0, Z=SHEAVE_Z=1196!)
    # Mounted cleanly on bolted forged-iron A-frame pillow-block pedestals sitting ON TOP of the Y=±58 girders!
    for wx in (-165.0, 165.0):
        add_spoked_sheave_wheel(bm, (wx, 0.0, SHEAVE_Z), radius_cm=140.0, rim_w=24.0, rim_thick=16.0, axis="Y", mat_idx=1)
        # Independent Y-axis forged-iron axle shaft bridging both Y=±58 pillow-block pedestals!
        add_cyl_ue(bm, (wx, -82.0, SHEAVE_Z), (wx, 82.0, SHEAVE_Z), 13.0, 13.0, segs=14, mat_idx=1)
        for py_s in (-58.0, 58.0):
            # Bolted iron base plate on girder top (Z = top_z + 56 = 1136) + tapered pedestal + round bearing cap at SHEAVE_Z!
            add_box_ue(bm, (wx, py_s, top_z + 60.0), (88.0, 38.0, 10.0), mat_idx=1, bevel_cm=0.4)
            add_box_ue(bm, (wx, py_s, 0.5 * (top_z + 64.0 + SHEAVE_Z)), (56.0, 26.0, (SHEAVE_Z - (top_z + 64.0)) + 6.0), mat_idx=1, bevel_cm=0.6)
            add_cyl_ue(bm, (wx, py_s - 15.0, SHEAVE_Z), (wx, py_s + 15.0, SHEAVE_Z), 24.0, 24.0, segs=14, mat_idx=1)
    # Top transfer chain bridging cleanly over the twin sheave crowns
    add_chain_link_span(bm, (-165.0, 0.0, SHEAVE_Z + 140.0), (165.0, 0.0, SHEAVE_Z + 140.0), link_r=4.2, mat_idx=1, sag_cm=3.0)

    # Bolted Forged-Iron West Backstay Guide Roller Assembly ON TOP of West gantry top beam (X=-top_hx=-560, Z=top_z+19=1099)
    # Deflects twin winch drive cables cleanly OVER the West gantry beam and OUTSIDE all battered posts & X-braces!
    gr_x = -top_hx
    gr_z = top_z + 48.0  # 1128 cm -> bottom of R=22cm rollers sits at 1106 cm (7 cm above beam top 1099!)
    add_box_ue(bm, (gr_x, 0.0, top_z + 23.0), (42.0, 78.0, 8.0), mat_idx=1, bevel_cm=0.3)
    for gy_b in (-34.0, 0.0, 34.0):
        add_box_ue(bm, (gr_x, gy_b, top_z + 38.0), (28.0, 8.0, 32.0), mat_idx=1, bevel_cm=0.3)
    add_cyl_ue(bm, (gr_x, -38.0, gr_z), (gr_x, 38.0, gr_z), 6.0, 6.0, segs=10, mat_idx=1)
    for gy_r in (-18.0, 18.0):
        add_cyl_ue(bm, (gr_x, gy_r - 7.0, gr_z), (gr_x, gy_r + 7.0, gr_z), 21.0, 21.0, segs=16, mat_idx=1)
        for fl_o in (-7.0, 7.0):
            add_cyl_ue(bm, (gr_x, gy_r + fl_o - 1.5, gr_z), (gr_x, gy_r + fl_o + 1.5, gr_z), 26.0, 26.0, segs=16, mat_idx=1)

    return export_r11_kit(bm, "SM_CAV_R11_HoistGantry", fbx_path, ["DarkWood", "ScaleIron", "MineRock"],
                          floor_z_fn=floor_z_fn, world_offset_xy=(M2_CTR_X, M2_CTR_Y))


# =============================================================================
# 4) HIGH-SUSPENDED TILTED IRON-BARRED ORE CAGE + VERTICAL & WINCH HAULAGE CHAINS
# =============================================================================
def sculpt_suspended_ore_cage(fbx_path: Path):
    """Heavy tilted iron-barred timber Ore Cage suspended HIGH at Z=CAGE_Z (+155 cm -> 4.95 m clear
    combat headroom above -360 pit floor!), packed with dark shale ore chunks + twin haulage chains
    to crown sheaves + twin taut drive chains stretching straight to the West Double-Drum Winch!
    Local origin = (0, 0, 0) placed at world (M2_CTR_X, M2_CTR_Y, 0)."""
    bm = bmesh.new()
    # Slots: 0=DarkWood, 1=ScaleIron, 2=MineRock

    # Build tilted cage in its own transform around (0, 0, CAGE_Z + 95)
    cage_c = Vector((0.0, 0.0, CAGE_Z + 98.0))
    tilt_m = Matrix.Rotation(math.radians(8.5), 4, "Y") @ Matrix.Rotation(math.radians(-4.5), 4, "X")

    def xf(pt):
        v = tilt_m @ Vector(pt)
        return (cage_c.x + v.x, cage_c.y + v.y, cage_c.z + v.z)

    hx, hy, hz = 122.0, 108.0, 96.0
    # Heavy oak floor deck planks inside cage
    for i in range(6):
        ly = _lerp(-hy + 16.0, hy - 16.0, i / 5.0)
        add_beam_ue(bm, xf((-hx, ly, -hz)), xf((hx, ly, -hz)), 32.0, 14.0, mat_idx=0, bevel_cm=0.4)
    # Bottom & top forged-iron perimeter frames + 4 vertical corner angles
    for cz in (-hz, 0.0, hz):
        add_beam_ue(bm, xf((-hx, -hy, cz)), xf((+hx, -hy, cz)), 10.0, 12.0, mat_idx=1, bevel_cm=0.3)
        add_beam_ue(bm, xf((-hx, +hy, cz)), xf((+hx, +hy, cz)), 10.0, 12.0, mat_idx=1, bevel_cm=0.3)
        add_beam_ue(bm, xf((-hx, -hy, cz)), xf((-hx, +hy, cz)), 10.0, 12.0, mat_idx=1, bevel_cm=0.3)
        add_beam_ue(bm, xf((+hx, -hy, cz)), xf((+hx, +hy, cz)), 10.0, 12.0, mat_idx=1, bevel_cm=0.3)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            add_beam_ue(bm, xf((sx * hx, sy * hy, -hz)), xf((sx * hx, sy * hy, +hz)), 14.0, 14.0, mat_idx=1, bevel_cm=0.3)
    # Iron cage vertical bars on all 4 walls
    for bx in (-80.0, -40.0, 0.0, 40.0, 80.0):
        for sy in (-hy, hy):
            add_cyl_ue(bm, xf((bx, sy, -hz)), xf((bx, sy, hz)), 2.8, 2.8, segs=6, mat_idx=1)
    for by in (-68.0, -34.0, 0.0, 34.0, 68.0):
        for sx in (-hx, hx):
            add_cyl_ue(bm, xf((sx, by, -hz)), xf((sx, by, hz)), 2.8, 2.8, segs=6, mat_idx=1)
    # 16 cleaved dark charcoal-shale ore chunks piled inside the bottom half of the cage!
    rng = random.Random(11004)
    for oi in range(16):
        ox = rng.uniform(-hx * 0.72, hx * 0.72)
        oy = rng.uniform(-hy * 0.68, hy * 0.68)
        oz = -hz + rng.uniform(22.0, 64.0)
        add_faceted_ore_chunk(bm, xf((ox, oy, oz)), rng.uniform(24.0, 42.0), 11400 + oi, mat_idx=2)

    # 4 corner bridle chains converging to heavy forged shackle hook above cage
    hook_pt = (0.0, 0.0, CAGE_Z + 295.0)
    add_box_ue(bm, hook_pt, (28.0, 28.0, 36.0), mat_idx=1, bevel_cm=0.5)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            add_chain_link_span(bm, xf((sx * hx, sy * hy, hz)), hook_pt, link_r=3.6, mat_idx=1, sag_cm=3.0)

    # Twin vertical forged-iron haulage chains climbing cleanly through the open 82cm crown slot into both sheave grooves!
    add_chain_link_span(bm, (hook_pt[0] - 12.0, 0.0, hook_pt[2]), (-165.0, 0.0, SHEAVE_Z - 138.0), link_r=4.6, mat_idx=1, sag_cm=0.0)
    add_chain_link_span(bm, (hook_pt[0] + 12.0, 0.0, hook_pt[2]), (+165.0, 0.0, SHEAVE_Z - 138.0), link_r=4.6, mat_idx=1, sag_cm=0.0)

    # Twin forged-iron drive cables running cleanly OVER the West gantry backstay guide rollers (-560, ±18, 1072)
    # and then straight down OUTSIDE the West battered face & X-braces to the West Double-Drum Winch (ZERO beam clipping!)
    winch_rel_x = WINCH_XY[0] - M2_CTR_X  # -1870 cm
    for dy_s, dy_g, dy_w in [(-12.0, -18.0, -42.0), (+12.0, +18.0, +42.0)]:
        add_chain_link_span(bm, (-165.0, dy_s, SHEAVE_Z + 140.0), (-560.0, dy_g, 1072.0), link_r=4.0, mat_idx=1, sag_cm=3.0)
        add_chain_link_span(bm, (-578.0, dy_g, 1060.0), (winch_rel_x + 40.0, dy_w, UPPER_Z + 114.0), link_r=4.0, mat_idx=1, sag_cm=11.0)

    return export_r11_kit(bm, "SM_CAV_R11_SuspendedOreCage", fbx_path, ["DarkWood", "ScaleIron", "MineRock"])


# =============================================================================
# 5) WEST 5.2m-WIDE ELEVATED CATWALK + MID-WEST (4.2m) & SW (4.8m) WIDE STAIRS
# =============================================================================
def sculpt_west_catwalk_kit(fbx_path: Path, floor_z_fn=None, vdb_sdf_fn=None):
    """5.2 m-wide weathered oak upper perimeter gallery along West cliff (VDB rock wall..X=3980, Y=-9000..-11550, Z=0),
    with rock-fitted West edge (ZERO wall-gap holes!), staggered multi-board DeckPlank surface, deeply rooted splayed
    stone footings into West trench floor (-520 cm), and TWO wide descending timber staircases (Mid-West 4.2m + SW 4.8m)!"""
    bm = bmesh.new()
    # Slots: 0=DarkWood, 1=ScaleIron, 2=MineRock, 3=DeckPlank
    rng = random.Random(11005)
    if vdb_sdf_fn is None:
        import build_cavern_vdb_shell as _vdb
        vdb_sdf_fn = _vdb.eval_point_sdf
    x0, x1 = 3440.0, 3980.0
    y_n, y_s = -9000.0, -11550.0
    xc = 0.5 * (x0 + x1)
    w_x = x1 - x0  # 540 cm

    def _west_rock_x(y_val: float):
        x_best = x0
        x = x0
        while x >= 3160.0:
            if float(vdb_sdf_fn(x, y_val, UPPER_Z)) <= 32.0:
                x_best = x
            else:
                x_best = x
                break
            x -= 20.0
        return min(x0, x_best)

    # A) Continuous rock-fitted timber deck sub-frame (Z=-22..-4) + staggered 2-board DeckPlank rows (Z=-4..0 cm!)
    n_planks = 76
    pw = (y_n - y_s) / n_planks
    for i in range(n_planks):
        py = y_n - (i + 0.5) * pw
        x_row_w = _west_rock_x(py)
        add_box_ue(bm, (0.5 * (x_row_w + x1), py, -14.0), ((x1 - x_row_w) + 2.0, pw + 0.8, 20.0), mat_idx=0, bevel_cm=0.4)
        # Staggered butt joint alternating left/right of center -> completely eliminates repetitive stripes!
        sx_split = 0.5 * (x_row_w + x1) + (rng.uniform(35.0, 135.0) if (i % 2 == 0) else rng.uniform(-135.0, -35.0))
        for bx0, bx1 in [(x_row_w + 2.0, sx_split), (sx_split, x1 - 2.0)]:
            add_box_ue(bm, (0.5 * (bx0 + bx1), py, -2.0 + rng.uniform(-0.30, 0.30)),
                       ((bx1 - bx0) - 0.8, pw - 0.4, 4.2), mat_idx=3, bevel_cm=0.35)

    # Heavy support bents every ~315 cm plunging down to Z=-520 cm with splayed stepped stone footings!
    # (NW Wing already provides bent at Y=-8992 -> start WestCatwalk bents at Y=-9280!)
    bent_ys = [_lerp(-9280.0, y_s, i / 7.0) for i in range(8)]
    for by in bent_ys:
        add_box_ue(bm, (xc, by, -34.0), (w_x + 12.0, 28.0, 28.0), mat_idx=0, bevel_cm=0.6)
        for px in (x0 + 36.0, xc, x1 - 28.0):
            add_beam_ue(bm, (px, by, -518.0), (px, by, -22.0), 28.0, 28.0, mat_idx=0, bevel_cm=0.6)
            # Stepped splayed stone footing plinths deeply embedded in sump/arena bed (0 sharp cut!)
            add_box_ue(bm, (px, by, PIT_Z - 32.0), (56.0, 56.0, 108.0), mat_idx=2, bevel_cm=1.4)
            add_box_ue(bm, (px, by, PIT_Z - 76.0), (80.0, 80.0, 76.0), mat_idx=2, bevel_cm=2.2)
            add_box_ue(bm, (px, by, PIT_Z + 22.0), (36.0, 36.0, 10.0), mat_idx=1, bevel_cm=0.3)
        add_beam_ue(bm, (x1 - 28.0, by, -165.0), (x1 - 150.0, by, -34.0), 20.0, 20.0, mat_idx=0, bevel_cm=0.4)
        add_beam_ue(bm, (x0 + 36.0, by, -165.0), (x0 + 158.0, by, -34.0), 20.0, 20.0, mat_idx=0, bevel_cm=0.4)
    for lx in (x0 + 36.0, x1 - 28.0):
        add_box_ue(bm, (lx, 0.5 * (y_n + y_s), -58.0), (24.0, y_n - y_s, 26.0), mat_idx=0, bevel_cm=0.5)

    # Arena-facing East Railing along X=3966 (leaving clean 4.2m opening at Mid-West Stair Y=-9400..-9820!)
    for ry0, ry1 in [(-8980.0, -9390.0), (-9830.0, -11530.0)]:
        rlen = ry0 - ry1
        ryc = 0.5 * (ry0 + ry1)
        add_box_ue(bm, (x1 - 14.0, ryc, 96.0), (16.0, rlen + 12.0, 12.0), mat_idx=0, bevel_cm=0.4)
        add_box_ue(bm, (x1 - 14.0, ryc, 50.0), (11.0, rlen, 10.0), mat_idx=0, bevel_cm=0.4)
        add_box_ue(bm, (x1 - 14.0, ryc, 10.0), (16.0, rlen, 14.0), mat_idx=0, bevel_cm=0.4)
        np_r = max(2, int(round(rlen / 200.0)))
        for pi in range(np_r + 1):
            py = _lerp(ry0, ry1, pi / np_r)
            add_box_ue(bm, (x1 - 14.0, py, 50.0), (16.0, 16.0, 102.0), mat_idx=0, bevel_cm=0.4)
            add_box_ue(bm, (x1 - 14.0, py, 92.0), (19.0, 19.0, 5.0), mat_idx=1, bevel_cm=0.2)

    # B) MID-WEST 4.2 m-WIDE TIMBER STAIRCASE descending East (+X) from X=3980 -> 4580, Y=-9400..-9820, Z=0 -> -360!
    n_mw = 18
    mw_x0, mw_x1 = 3980.0, 4580.0
    mw_yc, mw_w = -9610.0, 420.0
    mw_run = (mw_x1 - mw_x0) / n_mw
    mw_rise = (UPPER_Z - PIT_Z) / n_mw
    for si in range(n_mw):
        sx_f = mw_x0 + (si + 1) * mw_run
        sx_b = mw_x0 + si * mw_run - 10.0
        sz_t = UPPER_Z - (si + 1) * mw_rise
        add_box_ue(bm, (0.5 * (sx_f + sx_b), mw_yc, sz_t - 6.0), (sx_f - sx_b, mw_w, 12.0), mat_idx=3, bevel_cm=0.4)
        add_box_ue(bm, (sx_f - 4.0, mw_yc, sz_t - mw_rise * 0.5), (8.0, mw_w - 6.0, mw_rise + 4.0), mat_idx=0, bevel_cm=0.3)
    for sy_side in (mw_yc - mw_w * 0.5 - 10.0, mw_yc + mw_w * 0.5 + 10.0):
        add_beam_ue(bm, (mw_x0 - 10.0, sy_side, UPPER_Z - 18.0), (mw_x1 + 10.0, sy_side, PIT_Z - 14.0), 22.0, 38.0, mat_idx=0, bevel_cm=0.6)
        add_beam_ue(bm, (mw_x0, sy_side, UPPER_Z + 92.0), (mw_x1 + 10.0, sy_side, PIT_Z + 92.0), 14.0, 12.0, mat_idx=0, bevel_cm=0.4)
        for f_t in (0.35, 0.72, 1.0):
            fx = _lerp(mw_x0, mw_x1, f_t)
            fz = _lerp(UPPER_Z, PIT_Z, f_t)
            add_beam_ue(bm, (fx, sy_side, PIT_Z - 78.0), (fx, sy_side, fz + 94.0), 18.0, 18.0, mat_idx=0, bevel_cm=0.4)
            add_box_ue(bm, (fx, sy_side, PIT_Z - 14.0), (40.0, 40.0, 62.0), mat_idx=2, bevel_cm=1.4)

    # C) SW 4.8 m-WIDE TIMBER STAIRCASE descending South (-Y) from Y=-11550 -> -12150, X=3480..3960, Z=0 -> -360!
    n_sw = 18
    sw_y0, sw_y1 = -11550.0, -12150.0
    sw_xc, sw_w = 3720.0, 480.0
    sw_run = (sw_y0 - sw_y1) / n_sw
    sw_rise = (UPPER_Z - PIT_Z) / n_sw
    for si in range(n_sw):
        sy_f = sw_y0 - (si + 1) * sw_run
        sy_b = sw_y0 - si * sw_run + 10.0
        sz_t = UPPER_Z - (si + 1) * sw_rise
        add_box_ue(bm, (sw_xc, 0.5 * (sy_f + sy_b), sz_t - 6.0), (sw_w, sy_b - sy_f, 12.0), mat_idx=3, bevel_cm=0.4)
        add_box_ue(bm, (sw_xc, sy_f + 4.0, sz_t - sw_rise * 0.5), (sw_w - 6.0, 8.0, sw_rise + 4.0), mat_idx=0, bevel_cm=0.3)
    for sx_side in (sw_xc - sw_w * 0.5 - 10.0, sw_xc + sw_w * 0.5 + 10.0):
        add_beam_ue(bm, (sx_side, sw_y0 + 10.0, UPPER_Z - 18.0), (sx_side, sw_y1 - 10.0, PIT_Z - 14.0), 22.0, 38.0, mat_idx=0, bevel_cm=0.6)
        add_beam_ue(bm, (sx_side, sw_y0, UPPER_Z + 92.0), (sx_side, sw_y1 - 10.0, PIT_Z + 92.0), 14.0, 12.0, mat_idx=0, bevel_cm=0.4)
        for f_t in (0.35, 0.72, 1.0):
            fy = _lerp(sw_y0, sw_y1, f_t)
            fz = _lerp(UPPER_Z, PIT_Z, f_t)
            add_beam_ue(bm, (sx_side, fy, PIT_Z - 78.0), (sx_side, fy, fz + 94.0), 18.0, 18.0, mat_idx=0, bevel_cm=0.4)
            add_box_ue(bm, (sx_side, fy, PIT_Z - 14.0), (40.0, 40.0, 62.0), mat_idx=2, bevel_cm=1.4)

    return export_r11_kit(bm, "SM_CAV_R11_WestCatwalkKit", fbx_path,
                          ["DarkWood", "ScaleIron", "MineRock", "DeckPlank"], floor_z_fn=floor_z_fn)


# =============================================================================
# 6) GEARED DOUBLE-DRUM FORGED-IRON & OAK HOIST WINCH (Anchored on West Catwalk!)
# =============================================================================
def sculpt_double_drum_winch(fbx_path: Path):
    """Heavy industrial medieval mine double-drum cable winch (local origin at base center Z=0)."""
    bm = bmesh.new()
    # Slots: 0=DarkWood, 1=ScaleIron, 2=QuixelRope
    # Heavy bolted oak skid base (Z=-4..+18 cm) + forged-iron deck anchor plates
    for sy in (-78.0, 0.0, 78.0):
        add_box_ue(bm, (0.0, sy, 8.0), (225.0, 26.0, 24.0), mat_idx=0, bevel_cm=0.6)
        for ax in (-104.0, 104.0):
            add_box_ue(bm, (ax, sy, 4.0), (22.0, 34.0, 8.0), mat_idx=1, bevel_cm=0.2)
    for sx in (-92.0, 92.0):
        add_box_ue(bm, (sx, 0.0, 14.0), (28.0, 194.0, 22.0), mat_idx=0, bevel_cm=0.6)
        add_box_ue(bm, (sx, 0.0, 24.0), (32.0, 198.0, 5.0), mat_idx=1, bevel_cm=0.2)

    # 3 Heavy Oak A-Frame Cheek Stands supporting the twin drum axle at Z = +106 cm
    for sy in (-82.0, 0.0, 82.0):
        add_beam_ue(bm, (-86.0, sy, 14.0), (0.0, sy, 118.0), 22.0, 24.0, mat_idx=0, bevel_cm=0.5)
        add_beam_ue(bm, (+86.0, sy, 14.0), (0.0, sy, 118.0), 22.0, 24.0, mat_idx=0, bevel_cm=0.5)
        add_box_ue(bm, (0.0, sy, 108.0), (52.0, 26.0, 34.0), mat_idx=1, bevel_cm=0.5)  # Iron axle pillow block

    # Twin Large Wound Cable Drums (Y=-42 & Y=+42, R=48 cm!) + Iron End Flanges + Wound Cable Coils
    add_cyl_ue(bm, (0.0, -118.0, 106.0), (0.0, 118.0, 106.0), 11.0, 11.0, segs=12, mat_idx=1)
    for dy_c in (-42.0, 42.0):
        add_cyl_ue(bm, (0.0, dy_c - 30.0, 106.0), (0.0, dy_c + 30.0, 106.0), 42.0, 42.0, segs=16, mat_idx=0)
        # Wound iron/hemp hawser coils wrapped tightly around drum
        for ci in range(7):
            cy = _lerp(dy_c - 24.0, dy_c + 24.0, ci / 6.0)
            add_cyl_ue(bm, (0.0, cy - 3.6, 106.0), (0.0, cy + 3.6, 106.0), 47.0, 47.0, segs=16, mat_idx=2)
        # Heavy forged-iron end flanges
        for fl in (-30.0, 30.0):
            add_cyl_ue(bm, (0.0, dy_c + fl - 3.5, 106.0), (0.0, dy_c + fl + 3.5, 106.0), 62.0, 62.0, segs=18, mat_idx=1)

    # Large Spoked Spur Gear Wheel + Hand Crank Lever on North & South outer axle ends
    add_spoked_sheave_wheel(bm, (0.0, -104.0, 106.0), radius_cm=68.0, rim_w=12.0, rim_thick=10.0, axis="Y", mat_idx=1)
    add_spoked_sheave_wheel(bm, (0.0, +104.0, 106.0), radius_cm=68.0, rim_w=12.0, rim_thick=10.0, axis="Y", mat_idx=1)
    # Forged-iron crank arm + wooden grip handle
    add_beam_ue(bm, (0.0, 116.0, 106.0), (54.0, 116.0, 148.0), 8.0, 12.0, mat_idx=1, bevel_cm=0.3)
    add_cyl_ue(bm, (54.0, 116.0, 148.0), (54.0, 152.0, 148.0), 5.0, 5.0, segs=8, mat_idx=0)

    return export_r11_kit(bm, "SM_CAV_R11_DoubleDrumWinch", fbx_path, ["DarkWood", "ScaleIron", "QuixelRope"],
                          floor_z_fn=lambda _x, _y: 0.0)


# =============================================================================
# 7) EAST 5.4m-WIDE SWEEPING GENTLE HAULAGE RAMP (0 -> -180 -> -360 cm)
# =============================================================================
def sculpt_east_switchback_ramp(fbx_path: Path, floor_z_fn=None):
    """5.4 m-wide sweeping stone-walled timber haulage ramp along the East cliff with staggered DeckPlank
    boards (ZERO repetition!), stepped battered stone toe footing skirt & deeply rooted foundations (-455 cm)!"""
    bm = bmesh.new()
    # Slots: 0=DarkWood, 1=ScaleIron, 2=MineRock, 3=DeckPlank
    rng = random.Random(11007)

    def build_ramp_leg(p0_xy, z0: float, p1_xy, z1: float, width_cm: float, n_slices: int, has_rails: bool):
        dx = p1_xy[0] - p0_xy[0]
        dy = p1_xy[1] - p0_xy[1]
        horiz = math.hypot(dx, dy)
        yaw = math.degrees(math.atan2(dy, dx))
        pitch = math.degrees(math.atan2(z1 - z0, horiz))
        nx, ny = -dy / horiz, dx / horiz
        step_len = horiz / n_slices

        # Continuous cut-stone retaining wall mass plunging down to PIT_Z - 95 cm + splayed arena-facing toe plinth!
        for i in range(n_slices):
            tm = (i + 0.5) / n_slices
            cx = _lerp(p0_xy[0], p1_xy[0], tm)
            cy = _lerp(p0_xy[1], p1_xy[1], tm)
            zt = _lerp(z0, z1, tm) - 10.0
            zb = PIT_Z - 95.0
            if zt > zb + 8.0:
                add_box_ue(bm, (cx, cy, 0.5 * (zt + zb)), (step_len + 26.0, width_cm - 2.0, zt - zb),
                           rot_pyr=(0.0, yaw, 0.0), mat_idx=2, bevel_cm=1.0)
                # Splayed lower stone footing toe hugging undulating pit floor!
                toe_top = min(zt - 12.0, PIT_Z + 38.0)
                if toe_top > zb + 16.0:
                    add_box_ue(bm, (cx - nx * 18.0, cy - ny * 18.0, 0.5 * (toe_top + zb)),
                               (step_len + 30.0, width_cm + 42.0, toe_top - zb),
                               rot_pyr=(0.0, yaw, 0.0), mat_idx=2, bevel_cm=2.2)

        # Continuous sloped solid timber sub-deck + staggered 2-board rough-hewn DeckPlank cross-planks!
        full_len = math.hypot(horiz, z1 - z0)
        mcx = 0.5 * (p0_xy[0] + p1_xy[0])
        mcy = 0.5 * (p0_xy[1] + p1_xy[1])
        mcz = 0.5 * (z0 + z1) - 8.0
        add_box_ue(bm, (mcx, mcy, mcz), (full_len + 14.0, width_cm, 16.0),
                   rot_pyr=(pitch, yaw, 0.0), mat_idx=0, bevel_cm=0.5)

        n_p = max(14, int(full_len / 34.0))
        hw = width_cm * 0.5 - 2.0
        for pi in range(n_p):
            t = (pi + 0.5) / n_p
            px = _lerp(p0_xy[0], p1_xy[0], t)
            py = _lerp(p0_xy[1], p1_xy[1], t)
            pz = _lerp(z0, z1, t) - 1.8
            lat_split = rng.uniform(35.0, 125.0) if (pi % 2 == 0) else rng.uniform(-125.0, -35.0)
            for l0, l1 in [(-hw, lat_split), (lat_split, hw)]:
                lm = 0.5 * (l0 + l1)
                add_box_ue(bm, (px + nx * lm, py + ny * lm, pz + rng.uniform(-0.28, 0.28)),
                           (34.2, (l1 - l0) - 0.8, 3.8), rot_pyr=(pitch, yaw, 0.0), mat_idx=3, bevel_cm=0.35)

        # Low timber wheel-guard curb beams along both edges (trimmed cleanly at ramp start so ZERO corner clip!)
        for s_lat in (-1.0, 1.0):
            lat = s_lat * (width_cm * 0.5 - 12.0)
            p_a = (p0_xy[0] + nx * lat, p0_xy[1] + ny * lat, z0 + 11.0)
            p_b = (p1_xy[0] + nx * lat, p1_xy[1] + ny * lat, z1 + 11.0)
            add_beam_ue(bm, p_a, p_b, 18.0, 20.0, mat_idx=0, bevel_cm=0.5)

        if z0 >= -10.0:
            # West arena-side handrail along East Ramp (nx=+1 when running South -> lat = -half_w + 12 = West edge X=7092!)
            lat = -(width_cm * 0.5 - 12.0)
            p_ra = (p0_xy[0] + nx * lat, p0_xy[1] + ny * lat, z0 + 92.0)
            p_rb = (p1_xy[0] + nx * lat, p1_xy[1] + ny * lat, z1 + 92.0)
            add_beam_ue(bm, p_ra, p_rb, 16.0, 12.0, mat_idx=0, bevel_cm=0.4)
            add_beam_ue(bm, (p_ra[0], p_ra[1], z0 + 50.0), (p_rb[0], p_rb[1], z1 + 50.0), 11.0, 10.0, mat_idx=0, bevel_cm=0.4)
            for k in range(6):
                tk = k / 5.0
                px = _lerp(p0_xy[0], p1_xy[0], tk) + nx * lat
                py = _lerp(p0_xy[1], p1_xy[1], tk) + ny * lat
                pz = _lerp(z0, z1, tk)
                add_box_ue(bm, (px, py, pz + 48.0), (16.0, 16.0, 96.0), mat_idx=0, bevel_cm=0.4)
                add_box_ue(bm, (px, py, pz + 90.0), (19.0, 19.0, 5.0), mat_idx=1, bevel_cm=0.2)

        if has_rails:
            for r_off in (-48.0, 48.0):
                ra = (p0_xy[0] + nx * r_off, p0_xy[1] + ny * r_off, z0 + 4.5)
                rb = (p1_xy[0] + nx * r_off, p1_xy[1] + ny * r_off, z1 + 4.5)
                add_beam_ue(bm, ra, rb, 7.0, 8.0, mat_idx=1, bevel_cm=0.2)

    # 1) Upper East Ramp (starts flush at Y=-9000 meeting NE Wing flat landing at Z=0 -> ZERO step, ZERO diagonal clip!)
    build_ramp_leg((7350.0, -9000.0), UPPER_Z, (7350.0, -10050.0), MID_Z, width_cm=540.0, n_slices=10, has_rails=True)

    # 2) Mid-East Turning & Ore-Bunker Platform (X=7000..7700, Y=-10040..-10660, Z=-180 cm)
    add_box_ue(bm, (7350.0, -10350.0, 0.5 * (MID_Z - 14.0 + PIT_Z - 95.0)), (704.0, 640.0, (MID_Z - 14.0) - (PIT_Z - 95.0)), mat_idx=2, bevel_cm=1.2)
    add_box_ue(bm, (7325.0, -10350.0, PIT_Z - 26.0), (756.0, 676.0, 136.0), mat_idx=2, bevel_cm=2.4)
    add_box_ue(bm, (7350.0, -10350.0, MID_Z - 9.0), (708.0, 642.0, 18.0), mat_idx=0, bevel_cm=0.5)
    for i in range(18):
        py = _lerp(-10050.0, -10650.0, i / 17.0)
        sx_s = 7350.0 + (rng.uniform(45.0, 155.0) if (i % 2 == 0) else rng.uniform(-155.0, -45.0))
        for bx0, bx1 in [(6999.0, sx_s), (sx_s, 7701.0)]:
            add_box_ue(bm, (0.5 * (bx0 + bx1), py, MID_Z - 1.8 + rng.uniform(-0.28, 0.28)),
                       ((bx1 - bx0) - 0.8, 34.4, 3.8), mat_idx=3, bevel_cm=0.35)
    add_beam_ue(bm, (7010.0, -10040.0, MID_Z + 14.0), (7010.0, -10660.0, MID_Z + 14.0), 20.0, 22.0, mat_idx=0, bevel_cm=0.5)

    # 3) Lower East Sweeping Ramp
    build_ramp_leg((7350.0, -10650.0), MID_Z, (7120.0, -11820.0), PIT_Z, width_cm=540.0, n_slices=10, has_rails=True)

    return export_r11_kit(bm, "SM_CAV_R11_EastSwitchbackRamp", fbx_path,
                          ["DarkWood", "ScaleIron", "MineRock", "DeckPlank"], floor_z_fn=floor_z_fn)


# =============================================================================
# 8) ELEVATED GRAVITY ORE-BIN HOPPER & CHUTE (Mid-East Platform against East Wall)
# =============================================================================
def sculpt_ore_bunker_hopper(fbx_path: Path):
    """Heavy braced weathered-oak gravity ore-bin hopper & angled discharge chute with bolted iron foot shoes."""
    bm = bmesh.new()
    # Slots: 0=DarkWood, 1=ScaleIron, 2=MineRock
    for sx in (-82.0, 82.0):
        for sy in (-96.0, 96.0):
            add_beam_ue(bm, (sx, sy, -18.0), (sx, sy, 232.0), 24.0, 24.0, mat_idx=0, bevel_cm=0.5)
            # Bolted forged-iron deck anchor foot collar (clean contact transition to Mid-East wood platform!)
            add_box_ue(bm, (sx, sy, 7.0), (38.0, 38.0, 14.0), mat_idx=1, bevel_cm=0.3)
            add_box_ue(bm, (sx, sy, 2.0), (48.0, 48.0, 5.0), mat_idx=1, bevel_cm=0.2)
    for bz in (65.0, 155.0, 222.0):
        add_box_ue(bm, (0.0, -96.0, bz), (188.0, 20.0, 20.0), mat_idx=0, bevel_cm=0.4)
        add_box_ue(bm, (0.0, +96.0, bz), (188.0, 20.0, 20.0), mat_idx=0, bevel_cm=0.4)
        add_box_ue(bm, (-82.0, 0.0, bz), (20.0, 212.0, 20.0), mat_idx=0, bevel_cm=0.4)
        add_box_ue(bm, (+82.0, 0.0, bz), (20.0, 212.0, 20.0), mat_idx=0, bevel_cm=0.4)

    for zi, (z_c, wx, wy) in enumerate([(235.0, 185.0, 210.0), (275.0, 212.0, 238.0), (315.0, 238.0, 266.0), (355.0, 262.0, 290.0)]):
        add_box_ue(bm, (0.0, -wy * 0.5, z_c), (wx, 14.0, 42.0), mat_idx=0, bevel_cm=0.4)
        add_box_ue(bm, (0.0, +wy * 0.5, z_c), (wx, 14.0, 42.0), mat_idx=0, bevel_cm=0.4)
        add_box_ue(bm, (-wx * 0.5, 0.0, z_c), (14.0, wy, 42.0), mat_idx=0, bevel_cm=0.4)
        add_box_ue(bm, (+wx * 0.5, 0.0, z_c), (14.0, wy, 42.0), mat_idx=0, bevel_cm=0.4)
        if zi in (0, 2, 3):
            add_box_ue(bm, (0.0, -wy * 0.5 - 6.0, z_c), (wx + 18.0, 5.0, 8.0), mat_idx=1, bevel_cm=0.2)
            add_box_ue(bm, (0.0, +wy * 0.5 + 6.0, z_c), (wx + 18.0, 5.0, 8.0), mat_idx=1, bevel_cm=0.2)
            add_box_ue(bm, (-wx * 0.5 - 6.0, 0.0, z_c), (5.0, wy + 18.0, 8.0), mat_idx=1, bevel_cm=0.2)
    add_box_ue(bm, (0.0, 0.0, 224.0), (186.0, 210.0, 14.0), mat_idx=0, bevel_cm=0.4)
    rng = random.Random(11008)
    for oi in range(14):
        add_faceted_ore_chunk(bm, (rng.uniform(-90, 90), rng.uniform(-102, 102), rng.uniform(330, 382)),
                              rng.uniform(26.0, 44.0), 11800 + oi, mat_idx=2)

    add_beam_ue(bm, (-75.0, 0.0, 224.0), (-218.0, 0.0, 146.0), 108.0, 12.0, mat_idx=0, bevel_cm=0.4)
    for sy in (-56.0, 56.0):
        add_beam_ue(bm, (-75.0, sy, 248.0), (-218.0, sy, 168.0), 10.0, 46.0, mat_idx=0, bevel_cm=0.4)
    add_box_ue(bm, (-104.0, 0.0, 242.0), (8.0, 118.0, 74.0), mat_idx=1, bevel_cm=0.3)
    add_beam_ue(bm, (-104.0, 64.0, 242.0), (-155.0, 78.0, 315.0), 7.0, 7.0, mat_idx=1, bevel_cm=0.2)

    return export_r11_kit(bm, "SM_CAV_R11_OreBunkerHopper", fbx_path, ["DarkWood", "ScaleIron", "MineRock"],
                          floor_z_fn=lambda _x, _y: 0.0)


# =============================================================================
# 9) CONTINUOUS GROUND-CONFORMED NARROW-GAUGE RAIL LINE (Dark Creosote Sleepers + Ballast Berm!)
# =============================================================================
def sculpt_floor_rail_line(fbx_path: Path, sample_z_fn):
    """Builds ground-conformed narrow-gauge railway along X=5550:
      - Dedicated RailSleeper slot (MI_CAV_R10_MineRailSleeper -> darker creosote-tarred, rust-stained ties!)
      - Continuous organic sculpted crushed-shale ballast berm (MineRock -> MI_CAV_R11_MineWallRockPit)
        embedding the lower half of every tie naturally into undulating quarry bedrock!
      - Dual forged-iron rail bars + iron rail-spike tie plates!"""
    bm = bmesh.new()
    # Slots: 0=RailSleeper, 1=ScaleIron, 2=MineRock (crushed-shale ballast bed!)
    rng = random.Random(11009)

    def add_ballast_berm(y_start: float, y_end: float, n_seg: int):
        """Sculpts a tapered trapezoidal crushed-shale gravel berm with organic rock irregularity."""
        # Profile cross-section (lat_x, dz_above_sample): outer toe (-128, -22) -> shoulder (-82, +2.2) -> center (0, +3.6) -> (+82, +2.2) -> (+128, -22)
        prof = [(-128.0, -22.0), (-92.0, -2.5), (-76.0, 2.2), (0.0, 3.2), (76.0, 2.2), (92.0, -2.5), (128.0, -22.0)]
        rings = []
        for i in range(n_seg + 1):
            y = _lerp(y_start, y_end, i / n_seg)
            zc = sample_z_fn(M2_CTR_X, y)
            # Taper ends down cleanly into terrain
            end_fade = min(1.0, i / 2.0, (n_seg - i) / 2.0)
            row = []
            for pi, (lx, dz) in enumerate(prof):
                jit_x = rng.uniform(-7.0, 7.0) if pi in (0, 1, 5, 6) else rng.uniform(-2.0, 2.0)
                jit_z = rng.uniform(-1.6, 1.8) if pi in (1, 2, 3, 4, 5) else 0.0
                wx = M2_CTR_X + lx + jit_x
                wz = sample_z_fn(wx, y) + (dz + jit_z) * end_fade if pi in (0, 6) else (zc + (dz + jit_z) * end_fade - (1.0 - end_fade) * 8.0)
                row.append(bm.verts.new((wx * 0.01, -y * 0.01, wz * 0.01)))
            rings.append(row)
        for i in range(n_seg):
            r0, r1 = rings[i], rings[i + 1]
            for j in range(len(prof) - 1):
                f = bm.faces.new((r0[j], r0[j + 1], r1[j + 1], r1[j]))
                f.material_index = 2
                f.smooth = True

    def add_rail_segment(y_start: float, y_end: float, step_cm=64.0, with_ballast=True):
        n_sl = max(4, int(round(abs(y_start - y_end) / step_cm)))
        ys = [_lerp(y_start, y_end, i / n_sl) for i in range(n_sl + 1)]
        if with_ballast:
            add_ballast_berm(y_start, y_end, max(12, n_sl * 2))
        for y in ys:
            zl = sample_z_fn(M2_CTR_X - 58.0, y)
            zr = sample_z_fn(M2_CTR_X + 58.0, y)
            zc = 0.5 * (zl + zr)
            roll = math.degrees(math.atan2(zr - zl, 116.0))
            yaw_jit = rng.uniform(-1.6, 1.6)
            # Creosote cross-tie half-buried in ballast berm + iron spike tie-plates!
            add_box_ue(bm, (M2_CTR_X, y, zc + 1.2), (156.0, 21.0, 15.0),
                       rot_pyr=(0.0, yaw_jit, roll), mat_idx=0, bevel_cm=0.5)
            for r_off in (-48.0, 48.0):
                add_box_ue(bm, (M2_CTR_X + r_off, y, zc + 9.0), (14.0, 22.0, 1.8),
                           rot_pyr=(0.0, yaw_jit, roll), mat_idx=1, bevel_cm=0.15)
        for r_off in (-48.0, 48.0):
            for i in range(len(ys) - 1):
                ya, yb = ys[i], ys[i + 1]
                za = sample_z_fn(M2_CTR_X + r_off, ya) + 10.2
                zb = sample_z_fn(M2_CTR_X + r_off, yb) + 10.2
                add_beam_ue(bm, (M2_CTR_X + r_off, ya, za), (M2_CTR_X + r_off, yb, zb), 7.2, 8.2, mat_idx=1, bevel_cm=0.2)

    # North Drift rock section gets ballast; North Terrace wood deck (Y=-8420..-8920) skips ballast so oak planks show cleanly!
    add_rail_segment(-7420.0, -8380.0, step_cm=64.0, with_ballast=True)
    add_rail_segment(-8380.0, -8920.0, step_cm=64.0, with_ballast=False)
    add_rail_segment(-9720.0, -12960.0, step_cm=64.0, with_ballast=True)

    return export_r11_kit(bm, "SM_CAV_R11_FloorRailLine", fbx_path,
                          ["RailSleeper", "ScaleIron", "MineRock"], floor_z_fn=sample_z_fn)
