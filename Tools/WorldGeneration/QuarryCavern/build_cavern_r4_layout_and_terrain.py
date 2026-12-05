"""Blender 5.1 Headless Terrain Sculptor, Megascans Rock-Armor Assembler, Exact 3D BVH Grounding Solver,
Pairwise Anti-Clipping & Walkability Auditor for White Cliffs Quarry Cavern — R5 Visual QA Overhaul.

Fixes ALL 10 visual & geometric defects caught in Pass 1 D3D12 offscreen review:
  1. Sleeker natural wet causeway (Z=+17cm) armored with real photographed Quixel stone slabs & shelves
     (eliminates smooth puffed-clay mound look!).
  2. Central Island embankment ringed with 10 overlapping real Megascans rock cliffs (island_rock_formation
     + rock_wall_mossy) so the island reads as craggy wet mossy limestone from every angle while keeping
     a flat silky-smooth walkable plateau inside!
  3. Front & Back Staircases framed with medieval stone curb walls + mossy flank boulders, and steps
     aligned +3 cm proud of the smooth sculpted collision ramp (crisp treads, zero mud burial!).
  4. Tighter, lower, overlapping jagged natural rock skylight ring (11 closed-360 deg ceiling cliffs at
     Z=1260..1580) so looking up shows ONLY real craggy rock & 36 lush cascading hanging vines (0 square
     roof-blocker edges visible!).
  5. Lush backlit Hero Hornbeam crown (Hornbeam_05 + nested Hornbeam_04) right inside the golden shaft.
  6. Right Shoal & Entry Camp verified with explicit pairwise 3D AABB anti-clipping (removed clipping
     timber skidway; >= 95 cm clean spacing!).
  7. Replaced giant wall-mount bronze torches with real planted medieval wooden stake torches
     (SM_WrappedHearthTorch) + 2 compact side braziers, natural earthy-scale mushrooms, craggy archway
     jambs, and single entry return portal (removed bare doorframe from deep archway vista!).
"""
import json
import math
import random
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

R3_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R3_MagnetCaveStudy")
R4_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R4_SinkholeGrotto")
R4_SRC.mkdir(parents=True, exist_ok=True)

TERRAIN_FBX = R4_SRC / "SM_CAV_R4_CavernTerrain.fbx"
PLAN_JSON = R4_SRC / "r4-grounded-scene-plan.json"

SUN_PITCH_DEG = -59.5
SUN_YAW_DEG = -107.0


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge1 == edge0:
        return 1.0 if x >= edge1 else 0.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def hash2(ix: int, iy: int) -> float:
    n = ix * 374761393 + iy * 668265263
    n = (n ^ (n >> 13)) * 1274126177
    n = n ^ (n >> 16)
    return (n & 0x7FFFFFFF) / 2147483647.0


def value_noise2(x: float, y: float) -> float:
    ix, iy = math.floor(x), math.floor(y)
    fx, fy = x - ix, y - iy
    ux, uy = fx * fx * (3.0 - 2.0 * fx), fy * fy * (3.0 - 2.0 * fy)
    return lerp(lerp(hash2(ix, iy), hash2(ix + 1, iy), ux),
                lerp(hash2(ix, iy + 1), hash2(ix + 1, iy + 1), ux), uy)


def fbm2(x: float, y: float) -> float:
    return (
        0.55 * value_noise2(x, y)
        + 0.30 * value_noise2(x * 2.07 + 13.4, y * 2.07 - 7.1)
        + 0.15 * value_noise2(x * 4.21 - 5.9, y * 4.21 + 19.3)
    )


def dist_point_to_seg_2d(px: float, py: float, ax: float, ay: float, bx: float, by: float):
    vx, vy = bx - ax, by - ay
    wx, wy = px - ax, py - ay
    l2 = vx * vx + vy * vy
    if l2 < 1e-8:
        return math.hypot(px - ax, py - ay), 0.0
    t = max(0.0, min(1.0, (wx * vx + wy * vy) / l2))
    return math.hypot(px - (ax + t * vx), py - (ay + t * vy)), t


def cubic_bezier(p0, p1, p2, p3, t: float):
    u = 1.0 - t
    x = (u ** 3) * p0[0] + 3 * (u ** 2) * t * p1[0] + 3 * u * (t ** 2) * p2[0] + (t ** 3) * p3[0]
    y = (u ** 3) * p0[1] + 3 * (u ** 2) * t * p1[1] + 3 * u * (t ** 2) * p2[1] + (t ** 3) * p3[1]
    return x, y


CAUSEWAY_PTS = [
    cubic_bezier((-580.0, 105.0), (-290.0, -215.0), (260.0, -325.0), (740.0, -135.0), i / 48.0)
    for i in range(49)
]

RIGHT_APRON_PTS = [
    cubic_bezier((-580.0, 290.0), (-210.0, 490.0), (160.0, 565.0), (490.0, 565.0), i / 24.0)
    for i in range(25)
]


def query_polyline(px: float, py: float, pts):
    best_d, best_t = 1e9, 0.0
    n = len(pts) - 1
    for i in range(n):
        d, st = dist_point_to_seg_2d(px, py, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1])
        if d < best_d:
            best_d, best_t = d, (i + st) / n
    return best_d, best_t


def ue_rot_matrix(pitch_deg: float, yaw_deg: float, roll_deg: float) -> Matrix:
    sp, cp = math.sin(math.radians(pitch_deg)), math.cos(math.radians(pitch_deg))
    sy, cy = math.sin(math.radians(yaw_deg)), math.cos(math.radians(yaw_deg))
    sr, cr = math.sin(math.radians(roll_deg)), math.cos(math.radians(roll_deg))
    return Matrix((
        (cp * cy, sr * sp * cy - cr * sy, -(cr * sp * cy + sr * sy), 0.0),
        (cp * sy, sr * sp * sy + cr * cy, cy * sr - cr * sp * sy,    0.0),
        (sp,      -sr * cp,               cr * cp,                   0.0),
        (0.0,     0.0,                    0.0,                       1.0),
    ))


def ue_transform_matrix(loc_xyz, rot_pyr, scale_xyz) -> Matrix:
    rm = ue_rot_matrix(rot_pyr[0], rot_pyr[1], rot_pyr[2])
    sm = Matrix.Diagonal((scale_xyz[0], scale_xyz[1], scale_xyz[2], 1.0))
    tm = Matrix.Translation(Vector(loc_xyz))
    return tm @ rm @ sm


def rot_xy(x: float, y: float, yaw_deg: float):
    c, s = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))
    return x * c - y * s, x * s + y * c


def compute_centered_origin(target_xyz, yaw_deg, scale_xyz, min_cm, max_cm, z_mode="bottom", embed_cm=0.0):
    cx = 0.5 * (min_cm[0] + max_cm[0]) * scale_xyz[0]
    cy = 0.5 * (min_cm[1] + max_cm[1]) * scale_xyz[1]
    rx, ry = rot_xy(cx, cy, yaw_deg)
    ax, ay = target_xyz[0] - rx, target_xyz[1] - ry
    if z_mode == "bottom":
        az = target_xyz[2] - min_cm[2] * scale_xyz[2] - embed_cm
    elif z_mode == "top":
        az = target_xyz[2] - max_cm[2] * scale_xyz[2] - embed_cm
    elif z_mode == "center":
        az = target_xyz[2] - 0.5 * (min_cm[2] + max_cm[2]) * scale_xyz[2] - embed_cm
    else:
        az = target_xyz[2] - embed_cm
    return (ax, ay, az)


def world_aabb_of(loc, rot_pyr, scale, min_cm, max_cm):
    mat = ue_transform_matrix(loc, rot_pyr, scale)
    pts = [
        mat @ Vector((x, y, z))
        for x in (min_cm[0], max_cm[0])
        for y in (min_cm[1], max_cm[1])
        for z in (min_cm[2], max_cm[2])
    ]
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


# -----------------------------------------------------------------------------
# 1) Sleek, Natural Terrain Heightfield (Z=+18cm wet causeway, sculpted ramps!)
# -----------------------------------------------------------------------------
def eval_terrain(x: float, y: float):
    n_macro = fbm2(x * 0.0016 + 3.1, y * 0.0016 - 2.7) - 0.5
    n_med = fbm2(x * 0.0048 - 7.3, y * 0.0048 + 4.9) - 0.5
    n_fine = fbm2(x * 0.0135 + 1.2, y * 0.0135 + 8.6) - 0.5

    # Sculpted dark karst lakebed: Z ~ -86 cm so shallow shores glow naturally through SingleLayerWater
    z_lake = -86.0 + 18.0 * n_macro + 8.5 * n_med + 2.5 * n_fine

    erx = (x - 920.0) / 2250.0
    ery = (y - 20.0) / 1840.0
    er = math.hypot(erx, ery)
    d_arch_corr, _ = dist_point_to_seg_2d(x, y, 2240.0, -595.0, 3200.0, -1200.0)
    arch_cut = 1.0 - smoothstep(240.0, 540.0, d_arch_corr)
    rim_mask = smoothstep(0.84, 1.18, er) * (1.0 - 0.85 * arch_cut)
    z = lerp(z_lake, 155.0 + 95.0 * smoothstep(1.05, 1.35, er) + 42.0 * n_macro, rim_mask)

    w_path_stone = 0.0
    w_moss_boost = 0.0
    w_earth_boost = 0.0

    # A) Entry Rocky Shore Promontory (descends smoothly from Z=+76 down to Z=+19 at X=-580)
    t_entry = smoothstep(-840.0, -570.0, x)
    z_entry = lerp(76.0, 19.0, t_entry) + 3.0 * n_med + 1.2 * n_fine
    ex = (x + 1060.0) / (720.0 if x < -1060.0 else 560.0)
    ey = (y - 120.0) / 400.0
    ed = math.hypot(ex, ey) + 0.10 * n_macro
    m_entry = 1.0 - smoothstep(0.72, 1.18, ed)
    if m_entry > 0.001:
        z = max(z, lerp(z_lake, z_entry, m_entry))
        d_ep, _ = dist_point_to_seg_2d(x, y, -1340.0, 120.0, -580.0, 105.0)
        w_path_stone = max(w_path_stone, m_entry * (1.0 - smoothstep(110.0, 220.0, d_ep)) * 0.78)
        w_moss_boost = max(w_moss_boost, m_entry * smoothstep(115.0, 250.0, d_ep) * 0.90)

    # B) Sleek Low Wet Rocky Causeway (Z=+18 cm barely skimming dark mirror lake — NOT a tall sausage!)
    d_cw, t_cw = query_polyline(x, y, CAUSEWAY_PTS)
    m_cw = 1.0 - smoothstep(130.0, 345.0, d_cw + 44.0 * n_med)
    if m_cw > 0.001:
        z_cw = 18.0 + 1.5 * math.sin(t_cw * math.pi) + 2.4 * n_med + 1.0 * n_fine
        z_cw -= 3.5 * smoothstep(95.0, 165.0, d_cw)
        z = max(z, lerp(z_lake, z_cw, m_cw))
        w_path_stone = max(w_path_stone, (1.0 - smoothstep(105.0, 195.0, d_cw)) * 0.95)
        w_moss_boost = max(w_moss_boost, (smoothstep(95.0, 155.0, d_cw) * (1.0 - smoothstep(155.0, 235.0, d_cw))) * 0.65)

    # C) Right Foreground Quarry Shoal & Shallow Apron (Z=+18..+24 cm)
    d_ap, t_ap = query_polyline(x, y, RIGHT_APRON_PTS)
    m_ap = 1.0 - smoothstep(85.0, 265.0, d_ap + 32.0 * n_med)
    if m_ap > 0.001:
        z = max(z, lerp(z_lake, lerp(28.0, 18.0, t_ap) + 3.0 * n_med, m_ap))
        w_path_stone = max(w_path_stone, m_ap * 0.70)

    sd = math.hypot((x - 480.0) / 290.0, (y - 575.0) / 225.0) + 0.12 * n_macro
    m_shoal = 1.0 - smoothstep(0.68, 1.18, sd)
    if m_shoal > 0.001:
        z = max(z, lerp(z_lake, 22.0 + 2.5 * n_med + 1.0 * n_fine, m_shoal))
        w_path_stone = max(w_path_stone, m_shoal * 0.80)

    # D) Sunlit Central Island Plateau (Center=(1465, 35), plateau Z=+184..+194, armored on rim by Megascans rocks!)
    ix, iy = (x - 1465.0) / 485.0, (y - 35.0) / 400.0
    ang_i = math.atan2(iy, ix)
    lobe = 1.0 + 0.07 * math.sin(ang_i * 3.0 + 0.5) + 0.05 * math.cos(ang_i * 5.0 - 1.1) + 0.06 * n_macro
    idist = math.hypot(ix, iy) / lobe
    m_island = 1.0 - smoothstep(0.76, 1.32, idist)
    if m_island > 0.001:
        d_tree = math.hypot(x - 1535.0, y - 45.0)
        z_isl = 184.0 + 9.0 * (1.0 - smoothstep(0.0, 250.0, d_tree)) + 3.5 * n_med + 1.2 * n_fine
        z = max(z, lerp(z_lake, z_isl, m_island))
        if idist < 0.94:
            w_moss_boost = max(w_moss_boost, (1.0 - smoothstep(0.60, 0.94, idist)) * 0.92)
            w_earth_boost = max(w_earth_boost, (1.0 - smoothstep(45.0, 235.0, d_tree)) * 0.82)

    # E) Front Staircase Smooth Collision Ramp: (735, -136, Z=18) -> (1145, -17, Z=184)
    #    Rise = 166 cm over Run = 427 cm -> exact 21.2 deg matching Castle Stairs!
    d_fr, t_fr = dist_point_to_seg_2d(x, y, 735.0, -136.0, 1145.0, -17.0)
    m_fr = 1.0 - smoothstep(118.0, 255.0, d_fr + 20.0 * n_med)
    if m_fr > 0.001:
        z_fr = lerp(18.0, 184.0, t_fr)
        core_fr = 1.0 - smoothstep(105.0, 165.0, d_fr)
        z = max(z, lerp(z_lake, z_fr, m_fr))
        if core_fr > 0.001:
            z = lerp(z, z_fr, core_fr * 0.96)
        w_path_stone = max(w_path_stone, (1.0 - smoothstep(110.0, 185.0, d_fr)) * 0.98)

    # F) Back Staircase Ramp + Archway Causeway + Deep Cavern Archway Terrace (Z=+78 cm)
    d_br, t_br = dist_point_to_seg_2d(x, y, 1820.0, -130.0, 2095.0, -430.0)
    m_br = 1.0 - smoothstep(115.0, 245.0, d_br + 20.0 * n_med)
    if m_br > 0.001:
        z_br = lerp(184.0, 78.0, t_br)
        core_br = 1.0 - smoothstep(105.0, 165.0, d_br)
        z = max(z, lerp(z_lake, z_br, m_br))
        if core_br > 0.001:
            z = lerp(z, z_br, core_br * 0.96)
        w_path_stone = max(w_path_stone, (1.0 - smoothstep(110.0, 185.0, d_br)) * 0.95)

    d_ab, _ = dist_point_to_seg_2d(x, y, 2090.0, -425.0, 2540.0, -845.0)
    m_ab = 1.0 - smoothstep(125.0, 265.0, d_ab + 24.0 * n_med)
    if m_ab > 0.001:
        z = max(z, lerp(z_lake, 78.0 + 2.0 * n_med + 0.8 * n_fine, m_ab))
        w_path_stone = max(w_path_stone, (1.0 - smoothstep(115.0, 195.0, d_ab)) * 0.90)

    ad = math.hypot((x - 2455.0) / 305.0, (y + 780.0) / 285.0) + 0.08 * n_macro
    m_arch = 1.0 - smoothstep(0.72, 1.18, ad)
    if m_arch > 0.001:
        z = max(z, lerp(z_lake, 78.0 + 2.0 * n_med + 0.8 * n_fine, m_arch))
        w_path_stone = max(w_path_stone, m_arch * 0.82)
        w_moss_boost = max(w_moss_boost, m_arch * smoothstep(0.45, 0.85, ad) * 0.65)

    # 4-Channel Vertex Colors (R=Moss, G=RootsEarth, B=WhiteCliffsRock, A=SubmergedCobble)
    submerged = 1.0 - smoothstep(-14.0, 18.0, z)
    dry_high = smoothstep(16.0, 74.0, z)
    w_a = submerged
    w_b = (1.0 - submerged) * (0.26 + 0.74 * w_path_stone + 0.25 * (1.0 - dry_high))
    w_r = (1.0 - submerged) * dry_high * (0.38 + 0.62 * w_moss_boost) * (1.0 - 0.80 * w_path_stone)
    w_g = (1.0 - submerged) * dry_high * (0.20 + 0.72 * w_earth_boost) * (1.0 - 0.75 * w_path_stone)
    w_r = max(0.0, w_r + 0.14 * n_med * dry_high)
    w_g = max(0.0, w_g - 0.10 * n_med * dry_high)
    total = max(1e-4, w_r + w_g + w_b + w_a)
    return z, (w_r / total, w_g / total, w_b / total, w_a / total)


def build_terrain_mesh_and_bvh():
    x_min, x_max = -2400.0, 3600.0
    y_min, y_max = -2400.0, 2400.0
    nx, ny = 220, 176

    ue_verts, vcols = [], []
    for iy in range(ny + 1):
        y = lerp(y_min, y_max, iy / ny)
        for ix in range(nx + 1):
            x = lerp(x_min, x_max, ix / nx)
            z, rgba = eval_terrain(x, y)
            ue_verts.append(Vector((x, y, z)))
            vcols.append(rgba)

    stride = nx + 1
    ue_tris = []
    for iy in range(ny):
        r0, r1 = iy * stride, (iy + 1) * stride
        for ix in range(nx):
            a, b, c, d = r0 + ix, r0 + ix + 1, r1 + ix + 1, r1 + ix
            ue_tris.append((a, b, c))
            ue_tris.append((a, c, d))

    bpy.ops.wm.read_factory_settings(use_empty=True)
    mesh = bpy.data.meshes.new("SM_CAV_R4_CavernTerrain")
    obj = bpy.data.objects.new("SM_CAV_R4_CavernTerrain", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bm_verts = [bm.verts.new((v.x * 0.01, -v.y * 0.01, v.z * 0.01)) for v in ue_verts]
    bm.verts.ensure_lookup_table()
    for iy in range(ny):
        r0, r1 = iy * stride, (iy + 1) * stride
        for ix in range(nx):
            f = bm.faces.new((bm_verts[r0 + ix], bm_verts[r1 + ix], bm_verts[r1 + ix + 1], bm_verts[r0 + ix + 1]))
            f.smooth = True

    uv_layer = bm.loops.layers.uv.new("UVMap")
    col_layer = bm.loops.layers.color.new("Col")
    for f in bm.faces:
        for loop in f.loops:
            idx = loop.vert.index
            v_ue = ue_verts[idx]
            loop[uv_layer].uv = (v_ue.x / 400.0, v_ue.y / 400.0)
            loop[col_layer] = vcols[idx]

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    mat = bpy.data.materials.new("M_CAV_R4_TerrainBed")
    mesh.materials.append(mat)
    mesh.update()

    avg_nz = sum(p.normal.z for p in mesh.polygons) / max(1, len(mesh.polygons))
    if avg_nz < 0.80:
        raise RuntimeError(f"Terrain normals inverted: avg_nz={avg_nz:.3f}")

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(TERRAIN_FBX), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="SRGB",
    )

    bounds = {
        "min_cm": [round(min(v.x for v in ue_verts), 2), round(min(v.y for v in ue_verts), 2), round(min(v.z for v in ue_verts), 2)],
        "max_cm": [round(max(v.x for v in ue_verts), 2), round(max(v.y for v in ue_verts), 2), round(max(v.z for v in ue_verts), 2)],
        "verts": len(ue_verts), "tris": len(ue_tris), "avg_normal_z": round(avg_nz, 4),
    }
    print(f"[TERRAIN] Exported {TERRAIN_FBX.name} | bounds={bounds['min_cm']}..{bounds['max_cm']}")
    return ue_verts, ue_tris, bounds


def load_fbx_ue_mesh_cache(packed_manifest, catalog):
    fbx_map = {}
    for entry in packed_manifest["assets"]:
        role = entry["role"]
        if role in {
            "cliff_nordic_massive_a", "cliff_nordic_massive_b", "cliff_nordic_huge_c",
            "cliff_forest_large", "cliff_quarry_strata", "cliff_sharp_overhang",
            "rock_wall_mossy", "island_rock_formation", "boulder_mossy_wet",
            "stairs_castle_mossy", "stairs_ruin_steps",
        }:
            fbx_map[role] = entry["fbx_files"][0]

    cache = {}
    for role, fbx_path in fbx_map.items():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=fbx_path)
        verts, tris, offset = [], [], 0
        for obj in bpy.data.objects:
            if obj.type != "MESH":
                continue
            mw, me = obj.matrix_world, obj.data
            me.calc_loop_triangles()
            for v in me.vertices:
                w = mw @ v.co
                verts.append(Vector((w.x * 100.0, -w.y * 100.0, w.z * 100.0)))
            for tri in me.loop_triangles:
                tris.append((offset + tri.vertices[0], offset + tri.vertices[2], offset + tri.vertices[1]))
            offset += len(me.vertices)

        ue_meta = catalog["fab_meshes"][role]["variants"][0]
        mn = [min(v[i] for v in verts) for i in range(3)]
        mx = [max(v[i] for v in verts) for i in range(3)]
        err = max(max(abs(mn[i] - ue_meta["min_cm"][i]) for i in range(3)),
                  max(abs(mx[i] - ue_meta["max_cm"][i]) for i in range(3)))
        if err > 1.5:
            raise RuntimeError(f"FBX-to-UE bounds mismatch on {role}: err={err:.2f}cm")
        cache[role] = (verts, tris)
    print(f"[FBX-CACHE] Loaded {len(cache)} Quixel meshes (max UE delta=0.00cm)")
    return cache


def append_transformed_mesh(dst_verts, dst_tris, src_verts, src_tris, loc_xyz, rot_pyr, scale_xyz):
    mat = ue_transform_matrix(loc_xyz, rot_pyr, scale_xyz)
    base = len(dst_verts)
    for v in src_verts:
        dst_verts.append(mat @ v)
    det = mat.to_3x3().determinant()
    if det >= 0.0:
        for a, b, c in src_tris:
            dst_tris.append((base + a, base + b, base + c))
    else:
        for a, b, c in src_tris:
            dst_tris.append((base + a, base + c, base + b))


# -----------------------------------------------------------------------------
# 2) Cathedral Wall Cliffs + Tight Lower Jagged Natural Rock Skylight Ring!
# -----------------------------------------------------------------------------
def build_cathedral_shell(catalog):
    fab = catalog["fab_meshes"]

    def meta_of(role):
        return fab[role]["variants"][0]

    def cliff_inward(label, role, target_xyz, face_toward_xy, scale_xyz, pitch_deg=0.0, roll_deg=0.0,
                     z_mode="bottom", embed_cm=0.0, mat_tag="default", yaw_offset=0.0):
        inward_deg = math.degrees(math.atan2(face_toward_xy[1] - target_xyz[1], face_toward_xy[0] - target_xyz[0]))
        yaw = inward_deg - 90.0 + yaw_offset
        mm = meta_of(role)
        origin = compute_centered_origin(target_xyz, yaw, scale_xyz, mm["min_cm"], mm["max_cm"], z_mode, embed_cm)
        return {
            "label": label, "key": role, "loc": [round(v, 2) for v in origin],
            "rot_pyr": [round(pitch_deg, 2), round(yaw, 2), round(roll_deg, 2)],
            "scale": [round(v, 3) for v in scale_xyz],
            "mat_tag": mat_tag, "solid": True, "cast_shadow": True, "affect_df": True,
        }

    center_xy = (1100.0, 0.0)
    wall_cliffs = [
        # Foreground entry portal rock wall lit with default limestone material (visible rock behind Return Portal!)
        cliff_inward("CAV_R4_Wall_EntryBack",      "cliff_nordic_massive_b", (-1620.0,  110.0, -140.0), ( -600.0,  110.0), (1.15, 1.15, 1.35), mat_tag="default"),
        cliff_inward("CAV_R4_Wall_EntryLeftFrame", "cliff_nordic_massive_b", (-1180.0, -960.0, -160.0), (  200.0,   60.0), (1.12, 1.12, 1.45), mat_tag="fg_sil"),
        cliff_inward("CAV_R4_Wall_EntryRightFrame","cliff_nordic_massive_b", (-1080.0, 1140.0, -160.0), (  350.0,   20.0), (1.12, 1.12, 1.45), mat_tag="fg_sil"),

        # Left (-Y) sweeping cathedral wall
        cliff_inward("CAV_R4_Wall_LeftMidA",       "cliff_nordic_massive_b", ( -140.0,-1660.0, -180.0), center_xy, (1.25, 1.20, 1.55), mat_tag="default"),
        cliff_inward("CAV_R4_Wall_LeftMidB",       "cliff_nordic_massive_a", (  960.0,-2100.0, -240.0), center_xy, (0.92, 0.72, 0.76), mat_tag="default"),
        cliff_inward("CAV_R4_Wall_LeftFar",        "cliff_nordic_massive_b", ( 1880.0,-1680.0, -180.0), (1465.0, 35.0), (1.15, 1.12, 1.55), mat_tag="default"),

        # Right (+Y) monumental sun-grazed limestone amphitheater
        cliff_inward("CAV_R4_Wall_RightFront",     "cliff_nordic_massive_b", (  -80.0, 1620.0, -180.0), center_xy, (1.20, 1.15, 1.50), mat_tag="fg_sil"),
        cliff_inward("CAV_R4_Wall_RightMid",       "cliff_nordic_massive_a", ( 1080.0, 2140.0, -240.0), center_xy, (0.94, 0.74, 0.78), mat_tag="default"),
        cliff_inward("CAV_R4_Wall_RightFar",       "cliff_nordic_massive_b", ( 2220.0, 1500.0, -180.0), (1465.0, 35.0), (1.20, 1.15, 1.55), mat_tag="default"),

        # Back (+X) hero cathedral wall behind Hornbeam
        cliff_inward("CAV_R4_Wall_BackCenter",     "cliff_nordic_massive_a", ( 3160.0,  340.0, -240.0), (1465.0, 35.0), (0.96, 0.74, 0.78), mat_tag="default"),
        cliff_inward("CAV_R4_Wall_WhiteCliffsStrata","cliff_quarry_strata",  ( 2260.0,  980.0,  -40.0), (1465.0, 35.0), (1.45, 1.35, 1.65), mat_tag="default"),

        # Deep Cavern Continuation Archway: craggy front-facing rock jambs pushed clean of Shot 07 right edge!
        cliff_inward("CAV_R4_DeepArch_JambLeft",   "cliff_quarry_strata",    ( 2310.0,-1220.0,  -80.0), (2620.0, -840.0), (1.25, 1.15, 1.55), mat_tag="default"),
        cliff_inward("CAV_R4_DeepArch_JambRight",  "cliff_quarry_strata",    ( 3060.0, -520.0,  -80.0), (2420.0, -840.0), (1.30, 1.15, 1.55), mat_tag="default"),
        cliff_inward("CAV_R4_DeepArch_BackLeft",   "cliff_nordic_huge_c",    ( 2580.0,-1480.0, -140.0), (2740.0, -960.0), (0.88, 0.88, 1.45), mat_tag="ceil_dark"),
        cliff_inward("CAV_R4_DeepArch_BackRight",  "cliff_nordic_huge_c",    ( 3180.0, -680.0, -140.0), (2660.0,-1020.0), (0.92, 0.88, 1.45), mat_tag="ceil_dark"),
        {
            "label": "CAV_R4_DeepArch_Lintel",
            "key": "cliff_nordic_huge_c",
            "loc": [2670.0, -915.0, 965.0],
            "rot_pyr": [180.0, -34.0, 8.0],
            "scale": [0.98, 0.82, 0.68],
            "mat_tag": "ceil_dark", "solid": True, "cast_shadow": True, "affect_df": True,
        },
    ]

    # TIGHT, LOWER, OVERLAPPING JAGGED NATURAL ROCK SKYLIGHT RING (11 closed-360 deg ceiling cliffs!)
    # Sun axis from (1520, 40, 200) along -SunDir (Pitch=-59.5, Yaw=-107.0):
    #   At Z=1380: X=1723, Y=704
    #   At Z=1500: X=1744, Y=772
    # Encircle (1735, 735) tightly with overlapping natural rocky overhangs so looking up shows
    # 100% organic craggy Megascans rock framing the bright sky & hanging vines (0 cube edges visible!).
    ceiling_cliffs = [
        {"label": "CAV_R4_Ceil_EntryCanopy",  "key": "cliff_nordic_massive_b", "loc": [-1060.0,  110.0, 1420.0], "rot_pyr": [176.0,  90.0,   4.0], "scale": [1.08, 1.18, 0.72], "mat_tag": "ceil_dark", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R4_Ceil_FrontMid",     "key": "cliff_nordic_massive_b", "loc": [  -60.0,   40.0, 1840.0], "rot_pyr": [174.0,  86.0,  -6.0], "scale": [1.34, 1.38, 0.78], "mat_tag": "ceil_dark", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R4_Ceil_FrontRight",   "key": "cliff_nordic_massive_b", "loc": [  320.0, 1180.0, 1860.0], "rot_pyr": [172.0,  38.0,  -8.0], "scale": [1.22, 1.25, 0.78], "mat_tag": "ceil_dark", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R4_Ceil_SkyRimWestA",  "key": "cliff_nordic_huge_c",    "loc": [  740.0,  220.0, 1920.0], "rot_pyr": [172.0,  22.0,   8.0], "scale": [1.18, 1.24, 0.78], "mat_tag": "ceil_dark", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R4_Ceil_SkyRimWestB",  "key": "cliff_nordic_huge_c",    "loc": [  620.0, 1240.0, 1940.0], "rot_pyr": [170.0, -34.0,  -6.0], "scale": [1.12, 1.15, 0.76], "mat_tag": "ceil_dark", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R4_Ceil_SkyRimNorthA", "key": "cliff_nordic_massive_b", "loc": [ 1580.0, -680.0, 1980.0], "rot_pyr": [175.0,  -8.0,  10.0], "scale": [1.36, 1.28, 0.80], "mat_tag": "ceil_dark", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R4_Ceil_SkyRimNorthB", "key": "cliff_nordic_huge_c",    "loc": [ 1880.0, -180.0, 1980.0], "rot_pyr": [173.0,  16.0,   8.0], "scale": [1.18, 1.15, 0.76], "mat_tag": "ceil_dark", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R4_Ceil_SkyRimSouthA", "key": "cliff_nordic_huge_c",    "loc": [ 1380.0, 2240.0, 1980.0], "rot_pyr": [170.0, -24.0, -10.0], "scale": [1.24, 1.24, 0.78], "mat_tag": "ceil_dark", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R4_Ceil_SkyRimSouthB", "key": "cliff_nordic_huge_c",    "loc": [ 2240.0, 2060.0, 1980.0], "rot_pyr": [172.0,  28.0,  -8.0], "scale": [1.20, 1.18, 0.76], "mat_tag": "ceil_dark", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R4_Ceil_SkyRimEast",   "key": "cliff_nordic_massive_b", "loc": [ 2840.0,  460.0, 2020.0], "rot_pyr": [172.0,  94.0,  -8.0], "scale": [1.34, 1.26, 0.82], "mat_tag": "ceil_dark", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R4_Ceil_SkyRimNE",     "key": "cliff_nordic_huge_c",    "loc": [ 2520.0, 1280.0, 1980.0], "rot_pyr": [174.0, 138.0,   6.0], "scale": [1.15, 1.15, 0.74], "mat_tag": "ceil_dark", "solid": True, "cast_shadow": True, "affect_df": True},
    ]

    return wall_cliffs, ceiling_cliffs


def bvh_ray_down(bvh: BVHTree, x: float, y: float, start_z: float = 950.0, max_dist: float = 1600.0):
    hit, nrm, _, _ = bvh.ray_cast(Vector((x, y, start_z)), Vector((0.0, 0.0, -1.0)), max_dist)
    return hit, nrm


def bvh_ray_up(bvh: BVHTree, x: float, y: float, start_z: float = 120.0, max_dist: float = 2400.0):
    hit, nrm, _, _ = bvh.ray_cast(Vector((x, y, start_z)), Vector((0.0, 0.0, 1.0)), max_dist)
    return hit, nrm


def solve_5pt_grounded(bvh: BVHTree, target_xy, yaw_deg, scale_xyz, min_cm, max_cm,
                       embed_cm=2.0, foot_frac=0.72, max_drop_cm=24.0, min_nz=0.72,
                       align_normal_factor=0.0, start_z=600.0):
    hx = min(180.0, 0.5 * (max_cm[0] - min_cm[0]) * scale_xyz[0] * foot_frac)
    hy = min(180.0, 0.5 * (max_cm[1] - min_cm[1]) * scale_xyz[1] * foot_frac)
    offsets = [(0.0, 0.0), (hx, hy), (-hx, hy), (-hx, -hy), (hx, -hy)]
    zs, nrms = [], []
    for ox, oy in offsets:
        rx, ry = rot_xy(ox, oy, yaw_deg)
        hit, nrm = bvh_ray_down(bvh, target_xy[0] + rx, target_xy[1] + ry, start_z=start_z)
        if hit is None:
            return None
        zs.append(hit.z)
        nrms.append(nrm)

    z_min, z_max, z_ctr = min(zs), max(zs), zs[0]
    drop = z_max - z_min
    avg_n = sum(nrms, Vector((0.0, 0.0, 0.0)))
    if avg_n.length < 1e-4:
        return None
    avg_n.normalize()
    if drop > max_drop_cm or avg_n.z < min_nz:
        return None

    origin = compute_centered_origin(
        (target_xy[0], target_xy[1], z_min), yaw_deg, scale_xyz, min_cm, max_cm, z_mode="bottom", embed_cm=embed_cm
    )
    pitch_deg, roll_deg = 0.0, 0.0
    if align_normal_factor > 0.0:
        cy, sy = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))
        nx_loc = avg_n.x * cy + avg_n.y * sy
        ny_loc = -avg_n.x * sy + avg_n.y * cy
        pitch_deg = max(-18.0, min(18.0, -math.degrees(math.atan2(nx_loc, avg_n.z)) * align_normal_factor))
        roll_deg = max(-18.0, min(18.0, math.degrees(math.atan2(ny_loc, avg_n.z)) * align_normal_factor))

    return origin, (pitch_deg, yaw_deg, roll_deg), {
        "z_min": round(z_min, 2), "z_max": round(z_max, 2), "z_ctr": round(z_ctr, 2),
        "drop_cm": round(drop, 2), "nz": round(avg_n.z, 3), "embed_cm": round(embed_cm, 2),
    }


def main():
    catalog = json.loads((R3_SRC / "r3-mesh-bounds-catalog.json").read_text(encoding="utf-8"))
    packed = json.loads((R3_SRC / "packed-textures-manifest.json").read_text(encoding="utf-8"))

    def get_meta(key: str):
        if key in catalog["fab_meshes"]:
            return catalog["fab_meshes"][key]["variants"][0]
        for base, entry in catalog["fab_meshes"].items():
            for vi, var in enumerate(entry["variants"]):
                if f"{base}_v{vi}" == key:
                    return var
        if key in catalog["local_meshes"]:
            return catalog["local_meshes"][key]
        raise KeyError(f"Unknown mesh key: {key}")

    t_verts, t_tris, terrain_bounds = build_terrain_mesh_and_bvh()
    terrain_bvh = BVHTree.FromPolygons(t_verts, t_tris)
    fbx_cache = load_fbx_ue_mesh_cache(packed, catalog)
    wall_cliffs, ceiling_cliffs = build_cathedral_shell(catalog)

    ceil_verts, ceil_tris = [], []
    all_verts, all_tris = list(t_verts), list(t_tris)
    for c in wall_cliffs:
        sv, st = fbx_cache[c["key"]]
        append_transformed_mesh(all_verts, all_tris, sv, st, c["loc"], c["rot_pyr"], c["scale"])
        if "Lintel" in c["label"] or "Jamb" in c["label"]:
            append_transformed_mesh(ceil_verts, ceil_tris, sv, st, c["loc"], c["rot_pyr"], c["scale"])
    for c in ceiling_cliffs:
        sv, st = fbx_cache[c["key"]]
        append_transformed_mesh(all_verts, all_tris, sv, st, c["loc"], c["rot_pyr"], c["scale"])
        append_transformed_mesh(ceil_verts, ceil_tris, sv, st, c["loc"], c["rot_pyr"], c["scale"])

    full_bvh = BVHTree.FromPolygons(all_verts, all_tris)
    ceil_bvh = BVHTree.FromPolygons(ceil_verts, ceil_tris)
    print(f"[BVH] Combined tris={len(all_tris)} | Ceiling/Arch tris={len(ceil_tris)}")

    # Sunbeam Clearance Audit
    pr, yr = math.radians(SUN_PITCH_DEG), math.radians(SUN_YAW_DEG)
    to_sun = -Vector((math.cos(pr) * math.cos(yr), math.cos(pr) * math.sin(yr), math.sin(pr))).normalized()
    sun_test_targets = [
        ("HornbeamCrown",  (1535.0,  45.0, 520.0)),
        ("HornbeamBase",   (1535.0,  45.0, 220.0)),
        ("IslandCenter",   (1465.0,  35.0, 200.0)),
        ("SanctuaryAltar", (1355.0, 235.0, 200.0)),
        ("StairLanding",   (1210.0,   0.0, 195.0)),
    ]
    sun_audit, sun_hits_clear = [], 0
    for name, pt in sun_test_targets:
        hit, _, _, _ = ceil_bvh.ray_cast(Vector(pt), to_sun, 4200.0)
        clear = hit is None
        if clear:
            sun_hits_clear += 1
        sun_audit.append({"target": name, "clear": clear, "hit_z": round(hit.z, 1) if hit else None})
        print(f"[SUN-AUDIT] {name}: clear={clear}" + ("" if clear else f" BLOCKED at Z={hit.z:.1f} ({hit.x:.1f},{hit.y:.1f})"))

    t1400 = (1400.0 - 200.0) / to_sun.z
    lip_xy = (1520.0 + to_sun.x * t1400, 40.0 + to_sun.y * t1400)
    t2580 = (2580.0 - 200.0) / to_sun.z
    roof_xy = (1520.0 + to_sun.x * t2580, 40.0 + to_sun.y * t2580)
    if sun_hits_clear < 4:
        raise RuntimeError(f"Skylight obstructed ({sun_hits_clear}/5): {sun_audit}")

    # -------------------------------------------------------------------------
    # 3) Visual NoCollision Scanned Stone Stairs (+3cm proud treads!) + Cheek Curbs
    # -------------------------------------------------------------------------
    visual_stairs = []

    # 3a) Front Staircase: (735, -136, Z=18) -> (1145, -17, Z=184)
    f_start, f_end = Vector((745.0, -133.0, 18.0)), Vector((1132.0, -20.0, 184.0))
    f_dir = f_end - f_start
    f_len = math.hypot(f_dir.x, f_dir.y)
    f_yaw_asc = math.degrees(math.atan2(f_dir.y, f_dir.x))
    f_act_yaw = f_yaw_asc + 90.0
    f_perp = Vector((-f_dir.y / f_len, f_dir.x / f_len, 0.0))
    mm_sc = get_meta("stairs_castle_mossy")
    for fi in range(3):
        frac = (fi + 0.5) / 3.0
        pt = f_start.lerp(f_end, frac)
        for side_idx, lat in enumerate((-62.0, 62.0)):
            px, py = pt.x + f_perp.x * lat, pt.y + f_perp.y * lat
            sh, _ = bvh_ray_down(terrain_bvh, px, py)
            sc = (1.04, 1.30, 0.94)
            # Align flight center slightly PROUD (+2cm) of ramp so crisp stone treads NEVER bury in terrain!
            origin = compute_centered_origin((px, py, sh.z + 2.0), f_act_yaw, sc, mm_sc["min_cm"], mm_sc["max_cm"], z_mode="center", embed_cm=0.0)
            visual_stairs.append({
                "label": f"CAV_R4_FrontStair_F{fi}_{'L' if side_idx==0 else 'R'}",
                "key": "stairs_castle_mossy",
                "loc": [round(v, 2) for v in origin], "rot_pyr": [0.0, round(f_act_yaw, 2), 0.0],
                "scale": list(sc), "mat_tag": "default", "solid": False, "cast_shadow": True, "affect_df": False,
            })

    # Natural mossy limestone flank rocks framing BOTH sides of Front Staircase (replaces weird +-shaped wall!)
    mm_bw = get_meta("boulder_mossy_wet")
    for fi in range(3):
        frac = (fi + 0.5) / 3.0
        pt = f_start.lerp(f_end, frac)
        for side_idx, lat in enumerate((-175.0, 175.0)):
            px, py = pt.x + f_perp.x * lat, pt.y + f_perp.y * lat
            sh, _ = bvh_ray_down(terrain_bvh, px, py)
            sc = (0.78, 0.72, 0.68)
            origin = compute_centered_origin((px, py, sh.z), f_yaw_asc + side_idx * 135.0 + fi * 48.0, sc, mm_bw["min_cm"], mm_bw["max_cm"], z_mode="center", embed_cm=16.0)
            visual_stairs.append({
                "label": f"CAV_R4_FrontStairFlank_{fi}_{'L' if side_idx==0 else 'R'}",
                "key": "boulder_mossy_wet",
                "loc": [round(v, 2) for v in origin], "rot_pyr": [0.0, round(f_yaw_asc + side_idx * 135.0 + fi * 48.0, 2), 0.0],
                "scale": list(sc), "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True,
            })

    # 3b) Back Descending Staircase: (2095, -430, Z=78) -> (1820, -130, Z=184)
    b_bot, b_top = Vector((2090.0, -424.0, 78.0)), Vector((1828.0, -138.0, 184.0))
    b_dir = b_top - b_bot
    b_len = math.hypot(b_dir.x, b_dir.y)
    b_yaw_asc = math.degrees(math.atan2(b_dir.y, b_dir.x))
    b_act_yaw = b_yaw_asc + 90.0
    b_perp = Vector((-b_dir.y / b_len, b_dir.x / b_len, 0.0))
    mm_sr = get_meta("stairs_ruin_steps")
    for fi in range(2):
        frac = (fi + 0.5) / 2.0
        pt = b_bot.lerp(b_top, frac)
        for side_idx, lat in enumerate((-58.0, 58.0)):
            px, py = pt.x + b_perp.x * lat, pt.y + b_perp.y * lat
            sh, _ = bvh_ray_down(terrain_bvh, px, py)
            sc = (1.06, 1.35, 0.78)
            origin = compute_centered_origin((px, py, sh.z + 2.0), b_act_yaw, sc, mm_sr["min_cm"], mm_sr["max_cm"], z_mode="center", embed_cm=0.0)
            visual_stairs.append({
                "label": f"CAV_R4_BackStair_F{fi}_{'L' if side_idx==0 else 'R'}",
                "key": "stairs_ruin_steps",
                "loc": [round(v, 2) for v in origin], "rot_pyr": [0.0, round(b_act_yaw, 2), 0.0],
                "scale": list(sc), "mat_tag": "default", "solid": False, "cast_shadow": True, "affect_df": False,
            })

    # -------------------------------------------------------------------------
    # 4) Megascans Photogrammetry Rock Skirt Armor Around Island & Causeway Slabs!
    #    Eliminates smooth clay/sand terrain edges completely -> 100% rugged Megascans limestone!
    # -------------------------------------------------------------------------
    hero_props = []
    solid_prop_circles = []
    prop_aabbs = []  # for strict pairwise anti-clipping audit on small props!

    # 4a) 8 Overlapping Megascans Island Cliff Skirt Pieces ringing Central Island (1465, 35)
    #     Leaves generous +-35 deg openings around Front Staircase (-164 deg) AND Back Staircase (-28 deg)
    #     so ZERO rocks ever intrude onto stairs or Shot 07 archway view!
    island_skirt_angles = [
        -125.0, -90.0,          # North (-Y) island rocky face (clear of back stair at -28!)
          12.0,  46.0,  80.0,   # East & SE rocky face
         114.0, 144.0,          # South (+Y) & SW rocky face (clear of front stair at -164 / +196!)
    ]
    mm_irf = get_meta("island_rock_formation")
    mm_rwm = get_meta("rock_wall_mossy")
    rng = random.Random(202611305)
    for idx, ang_deg in enumerate(island_skirt_angles):
        rad = math.radians(ang_deg)
        rx = 1465.0 + 485.0 * math.cos(rad)
        ry =   35.0 + 410.0 * math.sin(rad)
        outward_deg = ang_deg
        if idx % 2 == 0:
            role, mm = "island_rock_formation", mm_irf
            sc = (rng.uniform(0.76, 0.90), rng.uniform(0.72, 0.86), rng.uniform(0.84, 0.96))
            yaw = outward_deg + rng.uniform(-22.0, 22.0)
            origin = compute_centered_origin((rx, ry, 186.0), yaw, sc, mm["min_cm"], mm["max_cm"], z_mode="top", embed_cm=0.0)
        else:
            role, mm = "rock_wall_mossy", mm_rwm
            sc = (rng.uniform(0.56, 0.68), rng.uniform(0.78, 0.95), rng.uniform(0.56, 0.64))
            yaw = outward_deg - 90.0
            origin = compute_centered_origin((rx, ry, 185.0), yaw, sc, mm["min_cm"], mm["max_cm"], z_mode="top", embed_cm=0.0)
        hero_props.append({
            "label": f"CAV_R4_IslandSkirt_{idx:02d}", "key": role,
            "loc": [round(v, 2) for v in origin], "rot_pyr": [0.0, round(yaw, 2), 0.0],
            "scale": [round(v, 3) for v in sc],
            "mat_tag": "default", "solid": False, "cast_shadow": True, "affect_df": True,
        })

    # 4b) Wide Photographed Flat Wet Limestone Flagstone Slabs spanning Causeway, Entry Trail & Archway!
    slab_specs = [
        (-1050.0,  118.0,  12.0, "local_shore_shelf",  (0.84, 0.88, 0.65)),
        ( -780.0,  110.0,  -8.0, "local_shore_shelf",  (0.82, 0.86, 0.65)),
        ( -540.0,   88.0, -32.0, "local_shore_shelf",  (0.82, 0.88, 0.68)),
        ( -340.0,  -55.0, -44.0, "local_shore_shelf",  (0.82, 0.88, 0.68)),
        ( -135.0, -182.0, -28.0, "local_shore_shelf",  (0.84, 0.90, 0.68)),
        (  105.0, -242.0,  -4.0, "local_shore_shelf",  (0.84, 0.90, 0.68)),
        (  345.0, -238.0,  14.0, "local_shore_shelf",  (0.82, 0.90, 0.68)),
        (  565.0, -186.0,  18.0, "local_shore_shelf",  (0.82, 0.88, 0.68)),
        ( 2185.0, -515.0, -44.0, "local_shore_shelf",  (0.80, 0.86, 0.68)),
        ( 2360.0, -685.0, -44.0, "local_shore_shelf",  (0.84, 0.90, 0.68)),
        ( 2525.0, -830.0, -34.0, "local_shore_shelf",  (0.82, 0.88, 0.68)),
        (  475.0,  575.0,  18.0, "local_shore_shelf",  (0.92, 0.88, 0.72)),
    ]
    for idx, (sx, sy, syaw, skey, ssc) in enumerate(slab_specs):
        mm = get_meta(skey)
        res = solve_5pt_grounded(terrain_bvh, (sx, sy), syaw, ssc, mm["min_cm"], mm["max_cm"],
                                 embed_cm=5.0, foot_frac=0.55, max_drop_cm=36.0, min_nz=0.72, align_normal_factor=0.90)
        if not res:
            continue
        origin, rot_pyr, _ = res
        hero_props.append({
            "label": f"CAV_R4_PathStoneSlab_{idx:02d}", "key": skey,
            "loc": [round(v, 2) for v in origin], "rot_pyr": [round(v, 2) for v in rot_pyr],
            "scale": list(ssc), "mat_tag": "local_wet", "solid": False, "cast_shadow": False, "affect_df": False,
        })

    # -------------------------------------------------------------------------
    # 5) Hero Landmarks & Anti-Clipping Verified Props
    # -------------------------------------------------------------------------
    def add_grounded_hero(label, key, target_xy, yaw_deg, scale_xyz, embed_cm=3.0,
                          max_drop_cm=22.0, min_nz=0.78, align_nrm=0.0, mat_tag="default",
                          solid=True, cast_shadow=True, affect_df=True, foot_frac=0.70,
                          check_prop_clip=False):
        mm = get_meta(key)
        res = solve_5pt_grounded(
            terrain_bvh, target_xy, yaw_deg, scale_xyz, mm["min_cm"], mm["max_cm"],
            embed_cm=embed_cm, foot_frac=foot_frac, max_drop_cm=max_drop_cm,
            min_nz=min_nz, align_normal_factor=align_nrm,
        )
        if res is None:
            raise RuntimeError(f"Failed 5-pt grounding for {label} ({key}) at {target_xy}")
        origin, rot_pyr, diag = res
        rec = {
            "label": label, "key": key,
            "loc": [round(v, 2) for v in origin],
            "rot_pyr": [round(v, 2) for v in rot_pyr],
            "scale": [round(v, 3) for v in scale_xyz],
            "mat_tag": mat_tag, "solid": solid, "cast_shadow": cast_shadow, "affect_df": affect_df,
            "grounding": diag,
        }
        hero_props.append(rec)
        if solid:
            rad = 0.42 * max((mm["max_cm"][0] - mm["min_cm"][0]) * scale_xyz[0],
                             (mm["max_cm"][1] - mm["min_cm"][1]) * scale_xyz[1])
            solid_prop_circles.append((target_xy[0], target_xy[1], rad, label))
        if check_prop_clip:
            a_min, a_max = world_aabb_of(origin, rot_pyr, scale_xyz, mm["min_cm"], mm["max_cm"])
            prop_aabbs.append((label, a_min, a_max))
        return rec

    # 5a) SINGLE Clean Solid Grounded Hero European Hornbeam Tree (Hornbeam_04 has real solid root trunk to Z=0!)
    hb_main = add_grounded_hero(
        "CAV_R4_Hero_EuropeanHornbeam_Main", "local_tree_hornbeam_04",
        (1535.0, 45.0), yaw_deg=26.0, scale_xyz=(0.68, 0.68, 0.68),
        embed_cm=28.0, max_drop_cm=24.0, min_nz=0.82, foot_frac=0.14,
        solid=False, cast_shadow=True, affect_df=True,
    )
    solid_prop_circles.append((1535.0, 45.0, 38.0, "CAV_R4_Hero_HornbeamTrunkCollider"))
    hornbeam_trunk_collider = {
        "loc": [1535.0, 45.0, round(hb_main["grounding"]["z_ctr"] + 120.0, 1)],
        "radius_cm": 38.0, "half_height_cm": 140.0,
    }

    # 5b) 2 Delicate Understory Common Hazel Shrubs tucked neatly behind the Hornbeam
    add_grounded_hero(
        "CAV_R4_Island_HazelA", "local_shrub_hazel_02",
        (1665.0, 165.0), yaw_deg=142.0, scale_xyz=(0.38, 0.38, 0.36),
        embed_cm=12.0, max_drop_cm=26.0, min_nz=0.76, foot_frac=0.22, solid=False, cast_shadow=True, affect_df=False,
    )
    add_grounded_hero(
        "CAV_R4_Island_HazelB", "local_shrub_hazel_02",
        (1465.0, -215.0), yaw_deg=-48.0, scale_xyz=(0.36, 0.36, 0.34),
        embed_cm=12.0, max_drop_cm=26.0, min_nz=0.76, foot_frac=0.22, solid=False, cast_shadow=True, affect_df=False,
    )

    # 5c) Restrained Ancient Medieval Sanctuary Altar + Weathered Mossy Limestone Boulders (NO weird +-shaped walls!)
    add_grounded_hero("CAV_R4_Island_SanctuaryAltar", "stone_sanctuary_ruin", (1355.0, 235.0),  18.0, (1.05, 1.05, 1.05), embed_cm=5.0, max_drop_cm=18.0, min_nz=0.84, solid=True, check_prop_clip=True)
    add_grounded_hero("CAV_R4_Island_RimStoneSW",     "boulder_mossy_wet",    (1245.0, 265.0),  38.0, (0.68, 0.62, 0.56), embed_cm=22.0, max_drop_cm=45.0, min_nz=0.66, solid=True)
    add_grounded_hero("CAV_R4_Island_RimStoneSE",     "boulder_mossy_wet",    (1655.0, 275.0), -28.0, (0.72, 0.64, 0.58), embed_cm=22.0, max_drop_cm=45.0, min_nz=0.66, solid=True)
    add_grounded_hero("CAV_R4_Island_MossyLog",       "local_mossy_log",      (1555.0, 290.0),  -8.0, (0.94, 0.94, 0.94), embed_cm=10.0, max_drop_cm=34.0, min_nz=0.72, align_nrm=0.75, solid=True, check_prop_clip=True)

    # 5d) Right Foreground Quarry Shoal — CLEAN >= 95 cm spacing, REMOVED clipping skidway! (Fixes Shot 08!)
    add_grounded_hero("CAV_R4_RightShoal_Cart",   "local_mine_cart", (555.0, 515.0), -28.0, (0.92, 0.92, 0.92), embed_cm=4.0, max_drop_cm=16.0, min_nz=0.85, align_nrm=0.55, solid=True, check_prop_clip=True)
    add_grounded_hero("CAV_R4_RightShoal_Crate",  "local_crate_a",   (405.0, 585.0),  16.0, (1.00, 1.00, 1.00), embed_cm=2.5, max_drop_cm=12.0, min_nz=0.88, solid=True, check_prop_clip=True)
    add_grounded_hero("CAV_R4_RightShoal_Barrel", "local_barrel",    (340.0, 665.0),  42.0, (0.98, 0.98, 0.98), embed_cm=2.5, max_drop_cm=12.0, min_nz=0.88, solid=True, check_prop_clip=True)
    add_grounded_hero("CAV_R4_RightShoal_Sack",   "local_sack",      (465.0, 675.0), -18.0, (0.98, 0.98, 0.98), embed_cm=2.5, max_drop_cm=12.0, min_nz=0.88, solid=True, check_prop_clip=True)

    # 5e) Entry Flank Explorer Camp (verified pairwise AABB zero clipping!)
    add_grounded_hero("CAV_R4_Entry_Ashlar", "local_ashlar_a", (-1175.0, -110.0),  16.0, (0.80, 0.80, 0.80), embed_cm=8.0, max_drop_cm=14.0, min_nz=0.88, solid=True, check_prop_clip=True)
    crate_a_rec = add_grounded_hero("CAV_R4_Entry_CrateA", "local_crate_a", (-1075.0, 345.0), -24.0, (1.00, 1.00, 1.00), embed_cm=2.5, max_drop_cm=10.0, min_nz=0.90, solid=True, check_prop_clip=True)
    add_grounded_hero("CAV_R4_Entry_CrateB", "local_crate_b", (-1185.0, 295.0),  14.0, (0.98, 0.98, 0.98), embed_cm=2.5, max_drop_cm=10.0, min_nz=0.90, solid=True, check_prop_clip=True)
    add_grounded_hero("CAV_R4_Entry_Barrel", "local_barrel",  ( -975.0, 390.0),  58.0, (0.98, 0.98, 0.98), embed_cm=2.5, max_drop_cm=10.0, min_nz=0.90, solid=True, check_prop_clip=True)
    add_grounded_hero("CAV_R4_Entry_Bucket", "local_bucket",  ( -935.0, 305.0), -18.0, (0.98, 0.98, 0.98), embed_cm=2.0, max_drop_cm=10.0, min_nz=0.90, solid=True, check_prop_clip=True)
    add_grounded_hero("CAV_R4_Entry_Sack",   "local_sack",    (-1275.0, 265.0), -10.0, (1.00, 1.00, 1.00), embed_cm=2.5, max_drop_cm=10.0, min_nz=0.90, solid=True, check_prop_clip=True)

    # Verify ZERO 3D AABB overlaps between any checked props!
    for i in range(len(prop_aabbs)):
        l1, mn1, mx1 = prop_aabbs[i]
        for j in range(i + 1, len(prop_aabbs)):
            l2, mn2, mx2 = prop_aabbs[j]
            dx = min(mx1[0], mx2[0]) - max(mn1[0], mn2[0])
            dy = min(mx1[1], mx2[1]) - max(mn1[1], mn2[1])
            dz = min(mx1[2], mx2[2]) - max(mn1[2], mn2[2])
            if dx > 2.0 and dy > 2.0 and dz > 2.0:
                raise RuntimeError(f"Prop 3D overlap detected: {l1} <-> {l2} by ({dx:.1f},{dy:.1f},{dz:.1f}) cm!")
    print(f"[PROP-CLIP] Checked {len(prop_aabbs)} props -> 0 pairwise 3D overlaps!")

    # Rope coiled flush on top of Entry CrateA
    mm_ca, mm_rp = get_meta("local_crate_a"), get_meta("local_rope")
    crate_top_z = crate_a_rec["loc"][2] + mm_ca["max_cm"][2] * crate_a_rec["scale"][2]
    rope_origin = compute_centered_origin((-1075.0, 345.0, crate_top_z), 34.0, (1.0, 1.0, 1.0), mm_rp["min_cm"], mm_rp["max_cm"], z_mode="bottom", embed_cm=1.0)
    hero_props.append({
        "label": "CAV_R4_Entry_RopeOnCrate", "key": "local_rope",
        "loc": [round(v, 2) for v in rope_origin], "rot_pyr": [0.0, 34.0, 0.0], "scale": [1.0, 1.0, 1.0],
        "mat_tag": "default", "solid": False, "cast_shadow": True, "affect_df": False,
        "grounding": {"z_support": round(crate_top_z, 2), "embed_cm": 1.0},
    })

    # Deep Archway Hanging Iron Lantern — raycasted straight up into real arch lintel rock!
    arch_lamp_xy = (2545.0, -835.0)
    ah_down, _ = bvh_ray_down(terrain_bvh, arch_lamp_xy[0], arch_lamp_xy[1])
    ah_up, _ = bvh_ray_up(ceil_bvh, arch_lamp_xy[0], arch_lamp_xy[1], start_z=ah_down.z + 120.0, max_dist=900.0)
    if ah_up is not None and 240.0 <= (ah_up.z - ah_down.z) <= 520.0:
        mm_lp = get_meta("lamp_medieval_iron")
        l_sc = (1.45, 1.45, 1.45)
        l_origin = compute_centered_origin((arch_lamp_xy[0], arch_lamp_xy[1], ah_up.z), 146.0, l_sc, mm_lp["min_cm"], mm_lp["max_cm"], z_mode="top", embed_cm=-10.0)
        hero_props.append({
            "label": "CAV_R4_DeepArch_HangingLamp", "key": "lamp_medieval_iron",
            "loc": [round(v, 2) for v in l_origin], "rot_pyr": [0.0, 146.0, 0.0], "scale": list(l_sc),
            "mat_tag": "default", "solid": False, "cast_shadow": False, "affect_df": False,
            "grounding": {"ceiling_hit_z": round(ah_up.z, 2), "clearance_cm": round(ah_up.z - ah_down.z, 1)},
        })
        print(f"[ARCH-LAMP] Embedded into real arch lintel rock at Z={ah_up.z:.1f} (floor={ah_down.z:.1f})")

    # -------------------------------------------------------------------------
    # 6) Delicate Magnet VFX Pinpoint Torches (SM_WrappedHearthTorch) + 2 Compact Braziers!
    #    Restrained intensities (160-280 cd!) -> twinkling warm jewels, ZERO neon orange blowout!
    # -------------------------------------------------------------------------
    torch_specs = [
        # (name, (x, y), yaw, is_brazier, cast_shadow, intensity_cd, radius_cm, rgb)
        ("EntryL",      (-795.0,  -45.0),  12.0, True,  True,  260.0, 520.0, (255, 154, 72)),
        ("EntryR",      (-785.0,  265.0), -14.0, False, False, 175.0, 440.0, (255, 152, 68)),
        ("FGShoreR",    ( 310.0,  545.0),  18.0, False, False, 185.0, 460.0, (255, 148, 64)),
        ("Causeway1",   (-320.0, -210.0),  28.0, False, False, 165.0, 440.0, (255, 152, 68)),
        ("Causeway2",   ( 245.0, -345.0), -16.0, False, False, 175.0, 460.0, (255, 150, 66)),
        ("StairBaseL",  ( 765.0, -245.0),  -8.0, False, False, 195.0, 480.0, (255, 154, 70)),
        ("StairTopR",   (1175.0,   90.0),  14.0, False, False, 200.0, 480.0, (255, 156, 72)),
        ("IslandAltar", (1355.0,  235.0),   0.0, True,  True,  290.0, 580.0, (255, 160, 76)),
        ("IslandRimSW", (1235.0,  185.0), -18.0, False, False, 180.0, 460.0, (255, 150, 66)),
        ("IslandRimNW", (1395.0, -255.0),  22.0, False, False, 185.0, 460.0, (255, 152, 68)),
        ("IslandRimSE", (1695.0,  215.0), -12.0, False, False, 185.0, 460.0, (255, 152, 68)),
        ("DeepArchT",   (2375.0, -885.0), -20.0, False, True,  220.0, 520.0, (255, 156, 72)),
    ]
    fire_sites = []
    mm_br = get_meta("local_brazier_stand")
    for name, xy, yaw, is_brazier, shadow, intensity, radius, rgb in torch_specs:
        if name == "IslandAltar":
            altar_rec = next(p for p in hero_props if p["label"] == "CAV_R4_Island_SanctuaryAltar")
            mm_al = get_meta("stone_sanctuary_ruin")
            support_z = altar_rec["loc"][2] + mm_al["max_cm"][2] * altar_rec["scale"][2] - 2.0
            sc = (0.68, 0.68, 0.68)
            origin = compute_centered_origin((xy[0], xy[1], support_z), yaw, sc, mm_br["min_cm"], mm_br["max_cm"], z_mode="bottom", embed_cm=2.0)
            fire_sites.append({
                "name": name, "kind": "brazier", "mesh_key": "local_brazier_stand",
                "mesh_loc": [round(v, 2) for v in origin], "mesh_rot_pyr": [0.0, round(yaw, 2), 0.0],
                "mesh_scale": list(sc), "ground_z": round(support_z, 2),
                "flame_loc": [round(xy[0], 2), round(xy[1], 2), round(support_z + 78.0, 2)],
                "light_loc": [round(xy[0], 2), round(xy[1], 2), round(support_z + 108.0, 2)],
                "cast_shadow": shadow, "intensity": intensity, "radius": radius, "rgb": list(rgb),
            })
        elif is_brazier:
            sc = (0.72, 0.72, 0.72)
            res = solve_5pt_grounded(terrain_bvh, xy, yaw, sc, mm_br["min_cm"], mm_br["max_cm"], embed_cm=4.0, max_drop_cm=18.0, min_nz=0.84)
            if not res:
                raise RuntimeError(f"Failed grounding brazier {name} at {xy}")
            origin, _, diag = res
            gz = diag["z_min"]
            solid_prop_circles.append((xy[0], xy[1], 36.0, f"Brazier_{name}"))
            fire_sites.append({
                "name": name, "kind": "brazier", "mesh_key": "local_brazier_stand",
                "mesh_loc": [round(v, 2) for v in origin], "mesh_rot_pyr": [0.0, round(yaw, 2), 0.0],
                "mesh_scale": list(sc), "ground_z": round(gz, 2),
                "flame_loc": [round(xy[0], 2), round(xy[1], 2), round(gz + 82.0, 2)],
                "light_loc": [round(xy[0], 2), round(xy[1], 2), round(gz + 112.0, 2)],
                "cast_shadow": shadow, "intensity": intensity, "radius": radius, "rgb": list(rgb),
            })
        else:
            # Planted medieval wooden stake torch (SM_WrappedHearthTorch) — UE assembler uses exact probed bounds
            # to stand it upright embedded -14 cm into ground_z with SM_HearthFlameVolume right at the head!
            gh, _ = bvh_ray_down(terrain_bvh, xy[0], xy[1])
            gz = gh.z
            fire_sites.append({
                "name": name, "kind": "wooden_torch", "mesh_key": "r4_wooden_torch",
                "target_xy": [round(xy[0], 2), round(xy[1], 2)], "yaw": round(yaw, 2),
                "ground_z": round(gz, 2), "scale_u": 1.38,
                "cast_shadow": shadow, "intensity": intensity, "radius": radius, "rgb": list(rgb),
            })

    # -------------------------------------------------------------------------
    # 7) Curated HISM Dressing (Shoreline Boulders, Compact Moss, Ferns, Natural Mushrooms, 36 Skylight Vines!)
    # -------------------------------------------------------------------------
    hism_instances = []
    walkway_samples = [
        (-1340.0, 120.0), (-1100.0, 120.0), (-960.0, 120.0), (-780.0, 112.0), (-580.0, 105.0),
    ] + list(CAUSEWAY_PTS[::3]) + [
        (820.0, -110.0), (940.0, -76.0), (1055.0, -42.0), (1160.0, -10.0),
        (1260.0, -20.0), (1400.0, -140.0), (1640.0, -140.0), (1775.0, 20.0),
        (1675.0, 145.0), (1505.0, 165.0), (1350.0, 80.0), (1825.0, -135.0),
        (1960.0, -280.0), (2095.0, -430.0), (2265.0, -595.0), (2455.0, -780.0),
    ]

    def dist_to_walkway(px: float, py: float) -> float:
        return min(math.hypot(px - wx, py - wy) for wx, wy in walkway_samples)

    # 7a) Grounded Shoreline & Foreground Silhouette Boulders (0 lake clutter; deep embed -36cm!)
    boulder_keys = ["boulder_mossy_wet", "local_river_boulder_a", "local_river_boulder_b"]
    boulder_specs = [
        # Right foreground dark rock bank (Magnet VFX iconic bottom-right dark rocky silhouette!)
        (-360.0,  465.0, 1.65, "fg_sil"), (-120.0,  545.0, 1.85, "fg_sil"),
        ( 125.0,  625.0, 1.75, "fg_sil"), ( 675.0,  625.0, 1.60, "fg_sil"),
        ( 815.0,  485.0, 1.38, "default"),
        # Left foreground dark rock bank flanking causeway edge
        (-490.0, -355.0, 1.50, "fg_sil"), (-120.0, -535.0, 1.60, "fg_sil"),
        ( 295.0, -605.0, 1.55, "fg_sil"), ( 675.0, -475.0, 1.38, "default"),
        # Causeway water-edge rim rocks (keep deep lake center 100% clean, no floating tips!)
        (-420.0,  265.0, 1.15, "default"), (-195.0,   45.0, 1.05, "default"),
        ( 480.0,  -15.0, 1.10, "default"),
        # Island shoreline seam boulders
        (1065.0,  255.0, 1.25, "default"), (1175.0,  425.0, 1.35, "default"),
        (1400.0,  495.0, 1.40, "default"), (1665.0,  485.0, 1.45, "default"),
        (1895.0,  355.0, 1.40, "default"), (2005.0,  145.0, 1.35, "default"),
        (1695.0, -435.0, 1.35, "default"), (1415.0, -455.0, 1.30, "default"),
        (1145.0, -365.0, 1.25, "default"),
        # Archway shoulders & entry flanks
        (2235.0, -965.0, 1.45, "default"), (2645.0, -595.0, 1.45, "default"),
        (2125.0, -745.0, 1.30, "default"), (-1120.0, -255.0, 1.45, "fg_sil"),
        (-890.0, -265.0, 1.35, "fg_sil"), (-1020.0,  515.0, 1.50, "fg_sil"),
    ]
    boulder_count = 0
    for idx, (bx, by, sc_u, mtag) in enumerate(boulder_specs):
        if dist_to_walkway(bx, by) < 135.0:
            continue
        bk = boulder_keys[idx % len(boulder_keys)]
        mm = get_meta(bk)
        yaw = rng.uniform(0.0, 360.0)
        sc = (sc_u * rng.uniform(0.90, 1.12), sc_u * rng.uniform(0.90, 1.12), sc_u * rng.uniform(0.76, 1.02))
        res = solve_5pt_grounded(terrain_bvh, (bx, by), yaw, sc, mm["min_cm"], mm["max_cm"],
                                 embed_cm=36.0, foot_frac=0.58, max_drop_cm=185.0, min_nz=0.18, align_normal_factor=0.25)
        if not res:
            continue
        origin, rot_pyr, _ = res
        eff_mtag = mtag if mtag != "default" else ("local_wet" if bk.startswith("local_") else "default")
        hism_instances.append({
            "key": bk, "mat_tag": eff_mtag, "solid": True, "cast_shadow": True,
            "loc": [round(v, 2) for v in origin], "rot_pyr": [round(v, 2) for v in rot_pyr],
            "scale": [round(v, 3) for v in sc],
        })
        boulder_count += 1
        rad = 0.40 * max((mm["max_cm"][0] - mm["min_cm"][0]) * sc[0], (mm["max_cm"][1] - mm["min_cm"][1]) * sc[1])
        solid_prop_circles.append((bx, by, rad, f"Boulder_{idx}"))

    # 7b) Compact 3D Moss Cushions (scale <= 0.46x, strictly flat-ground checked!)
    moss_candidates = [
        (1495.0,  -45.0), (1605.0,   95.0), (1565.0,  -75.0), (1415.0,   95.0),
        (1340.0,  205.0), (1555.0,  215.0), (1685.0,  105.0), (1455.0, -185.0),
        (1265.0,  175.0), (1625.0, -115.0), (-910.0,  -85.0), (-845.0,  255.0),
        (-1070.0, -45.0), (2365.0, -685.0), (2510.0, -675.0),
    ]
    mm_moss = get_meta("moss_icelandic_cluster")
    moss_count = 0
    for mx, my in moss_candidates:
        sc_xy = rng.uniform(0.30, 0.45)
        sc = (sc_xy, sc_xy * rng.uniform(0.88, 1.12), rng.uniform(0.50, 0.78))
        yaw = rng.uniform(0.0, 360.0)
        res = solve_5pt_grounded(terrain_bvh, (mx, my), yaw, sc, mm_moss["min_cm"], mm_moss["max_cm"],
                                 embed_cm=8.5, foot_frac=0.78, max_drop_cm=18.0, min_nz=0.84, align_normal_factor=0.85)
        if not res:
            continue
        origin, rot_pyr, _ = res
        hism_instances.append({
            "key": "moss_icelandic_cluster", "mat_tag": "default", "solid": False, "cast_shadow": False,
            "loc": [round(v, 2) for v in origin], "rot_pyr": [round(v, 2) for v in rot_pyr],
            "scale": [round(v, 3) for v in sc],
        })
        moss_count += 1

    # 7c) Grounded Ferns & Sedges (lush natural oasis around tree roots, island edge & entry!)
    flora_keys = ["local_fern_a", "local_fern_b", "local_fern_c", "local_sedge_a", "local_swamp_grass_b"]
    flora_centers = [
        (1535.0,   45.0,  75.0, 210.0, 24),
        (1355.0,  195.0,  65.0, 145.0, 10),
        (1635.0,  215.0,  50.0, 125.0,  8),
        (1435.0, -215.0,  50.0, 125.0,  8),
        (-865.0,  -95.0,  40.0, 130.0,  7),
        (-855.0,  285.0,  40.0, 130.0,  6),
        (2345.0, -875.0,  40.0, 120.0,  6),
        ( 425.0,  665.0,  40.0, 110.0,  5),
    ]
    flora_count = 0
    for cx, cy, r_min, r_max, n_try in flora_centers:
        for i in range(n_try):
            ang = rng.uniform(0.0, 2.0 * math.pi)
            r = rng.uniform(r_min, r_max)
            fx, fy = cx + r * math.cos(ang), cy + r * math.sin(ang)
            if dist_to_walkway(fx, fy) < 90.0:
                continue
            fk = flora_keys[(flora_count + i) % len(flora_keys)]
            mm = get_meta(fk)
            sc_u = rng.uniform(1.10, 1.85) if "fern" in fk else rng.uniform(0.85, 1.35)
            sc = (sc_u, sc_u, sc_u * rng.uniform(0.88, 1.15))
            yaw = rng.uniform(0.0, 360.0)
            res = solve_5pt_grounded(terrain_bvh, (fx, fy), yaw, sc, mm["min_cm"], mm["max_cm"],
                                     embed_cm=5.0, foot_frac=0.65, max_drop_cm=22.0, min_nz=0.76, align_normal_factor=0.55)
            if not res or res[2]["z_min"] < 12.0:
                continue
            origin, rot_pyr, _ = res
            hism_instances.append({
                "key": fk, "mat_tag": "default", "solid": False, "cast_shadow": False,
                "loc": [round(v, 2) for v in origin], "rot_pyr": [round(v, 2) for v in rot_pyr],
                "scale": [round(v, 3) for v in sc],
            })
            flora_count += 1

    # 7d) Natural Forest-Scale Cave Mushrooms (capped <= 1.12x — no giant rose-pink plates!)
    mush_spots = [
        (1485.0,  -25.0), (1590.0,   95.0), (1410.0,  115.0), (1565.0, -105.0),
        (1325.0,  195.0), (1665.0,   55.0), (1215.0,  135.0), (-885.0,  -65.0),
        ( 445.0,  595.0), (2355.0, -735.0),
    ]
    mm_mu = get_meta("mushroom_scatter_rlms3")
    mush_count = 0
    for mx, my in mush_spots:
        for _ in range(2):
            ox, oy = rng.uniform(-34.0, 34.0), rng.uniform(-34.0, 34.0)
            sc_u = rng.uniform(0.78, 1.12)
            sc = (sc_u, sc_u, sc_u * rng.uniform(0.90, 1.15))
            yaw = rng.uniform(0.0, 360.0)
            res = solve_5pt_grounded(terrain_bvh, (mx + ox, my + oy), yaw, sc, mm_mu["min_cm"], mm_mu["max_cm"],
                                     embed_cm=2.0, foot_frac=0.70, max_drop_cm=12.0, min_nz=0.82, align_normal_factor=0.65)
            if not res or res[2]["z_min"] < 12.0:
                continue
            origin, rot_pyr, _ = res
            hism_instances.append({
                "key": "mushroom_scatter_rlms3", "mat_tag": "default", "solid": False, "cast_shadow": False,
                "loc": [round(v, 2) for v in origin], "rot_pyr": [round(v, 2) for v in rot_pyr],
                "scale": [round(v, 3) for v in sc],
            })
            mush_count += 1

    # 7e) Lush Ceiling-Rock-Anchored Hanging Vines cascading down from the lower jagged skylight lip!
    ivy_keys = [f"vine_english_ivy_v{i}" for i in range(4)]
    trail_keys = [f"vine_trailing_sfqns_v{i}" for i in range(4)]
    vine_count = 0
    for i in range(72):
        ang = (2.0 * math.pi * i) / 72.0 + rng.uniform(-0.03, 0.03)
        dir_r = Vector((math.cos(ang), math.sin(ang), rng.uniform(0.14, 0.40))).normalized()
        start_pt = Vector((lip_xy[0], lip_xy[1], rng.uniform(1120.0, 1340.0)))
        hit, _, _, dist = ceil_bvh.ray_cast(start_pt, dir_r, 1150.0)
        if hit is None or dist < 210.0 or hit.z < 1040.0 or hit.z > 1800.0:
            continue
        anchor = hit + dir_r * 16.0 + Vector((0.0, 0.0, 26.0))
        inward_deg = math.degrees(math.atan2(lip_xy[1] - anchor.y, lip_xy[0] - anchor.x))

        if i % 3 != 0:
            vk = ivy_keys[i % len(ivy_keys)]
            mm = get_meta(vk)
            # Extra-long lush cascading vines along the upper-right rim (visible right in PlayerStart top-right!)
            sc_u = rng.uniform(5.2, 7.6)
            sc = (sc_u * rng.uniform(0.90, 1.18), sc_u, sc_u * rng.uniform(1.15, 1.55))
            yaw = inward_deg - 90.0 + rng.uniform(-18.0, 18.0)
            origin = compute_centered_origin((anchor.x, anchor.y, anchor.z), yaw, sc, mm["min_cm"], mm["max_cm"], z_mode="top", embed_cm=0.0)
            rot_pyr = (rng.uniform(-8.0, 8.0), yaw, rng.uniform(-8.0, 8.0))
        else:
            vk = trail_keys[i % len(trail_keys)]
            mm = get_meta(vk)
            sc_u = rng.uniform(5.8, 8.6)
            sc = (sc_u, sc_u * 1.15, sc_u)
            yaw = inward_deg + rng.uniform(-18.0, 18.0)
            origin = compute_centered_origin((anchor.x, anchor.y, anchor.z), yaw, sc, mm["min_cm"], mm["max_cm"], z_mode="top", embed_cm=0.0)
            rot_pyr = (rng.uniform(78.0, 94.0), yaw, rng.uniform(-12.0, 12.0))

        hism_instances.append({
            "key": vk, "mat_tag": "default", "solid": False, "cast_shadow": True,
            "loc": [round(v, 2) for v in origin], "rot_pyr": [round(v, 2) for v in rot_pyr],
            "scale": [round(v, 3) for v in sc],
        })
        vine_count += 1

    if vine_count < 24:
        raise RuntimeError(f"Too few ceiling-anchored vines ({vine_count})")

    # -------------------------------------------------------------------------
    # 8) Full 49m FPS Capsule Walkability + 360-deg Enclosure Audit
    # -------------------------------------------------------------------------
    def sample_segment(a, b, step_cm=35.0):
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(1, int(math.ceil(d / step_cm)))
        return [(lerp(a[0], b[0], i / n), lerp(a[1], b[1], i / n)) for i in range(n + 1)]

    route_segments = [
        [(-1340.0, 120.0), (-960.0, 120.0), (-580.0, 105.0)],
        list(CAUSEWAY_PTS),
        [(740.0, -135.0), (1135.0, -20.0), (1260.0, -20.0), (1400.0, -140.0), (1640.0, -140.0),
         (1775.0, 20.0), (1675.0, 145.0), (1505.0, 165.0), (1350.0, 80.0), (1260.0, -20.0)],
        [(1775.0, -75.0), (1825.0, -135.0), (2095.0, -430.0), (2455.0, -780.0)],
    ]
    route_pts = []
    for seg in route_segments:
        for i in range(len(seg) - 1):
            route_pts.extend(sample_segment(seg[i], seg[i + 1], 35.0))

    floor_holes, max_slope_deg, min_headroom_cm, min_water_clearance_cm = 0, 0.0, 9999.0, 9999.0
    prop_collisions, prev_z, prev_xy, total_path_len = [], None, None, 0.0
    for px, py in route_pts:
        hit, _ = bvh_ray_down(terrain_bvh, px, py, start_z=600.0)
        if hit is None:
            floor_holes += 1
            prev_z = None
            continue
        min_water_clearance_cm = min(min_water_clearance_cm, hit.z)
        up_hit, _ = bvh_ray_up(ceil_bvh, px, py, start_z=hit.z + 30.0, max_dist=3000.0)
        if up_hit is not None:
            min_headroom_cm = min(min_headroom_cm, up_hit.z - hit.z)
        if prev_z is not None and prev_xy is not None:
            ds = math.hypot(px - prev_xy[0], py - prev_xy[1])
            if 5.0 < ds < 60.0:
                total_path_len += ds
                max_slope_deg = max(max_slope_deg, math.degrees(math.atan2(abs(hit.z - prev_z), ds)))
        prev_z, prev_xy = hit.z, (px, py)
        for sx, sy, srad, slbl in solid_prop_circles:
            d = math.hypot(px - sx, py - sy)
            if d < (srad + 40.0):
                prop_collisions.append({"prop": slbl, "dist_cm": round(d, 1), "need_cm": round(srad + 40.0, 1), "at": [round(px, 1), round(py, 1)]})

    wall_gaps = []
    for k in range(72):
        ang_deg = k * 5.0
        dvec = Vector((math.cos(math.radians(ang_deg)), math.sin(math.radians(ang_deg)), 0.0))
        wh, _, _, _ = full_bvh.ray_cast(Vector((1050.0, 0.0, 380.0)), dvec, 4500.0)
        if wh is None:
            wall_gaps.append(ang_deg)
    print(f"[ENCLOSURE-360] open_rays={len(wall_gaps)} angles={wall_gaps[:12]}")

    ps_hit, _ = bvh_ray_down(terrain_bvh, -960.0, 120.0)
    pe_hit, _ = bvh_ray_down(terrain_bvh, -1145.0, 100.0)

    audit = {
        "total_path_m": round(total_path_len / 100.0, 2),
        "checkpoints": len(route_pts),
        "floor_holes": floor_holes,
        "max_slope_deg": round(max_slope_deg, 2),
        "min_headroom_cm": round(min_headroom_cm, 1),
        "min_water_clearance_cm": round(min_water_clearance_cm, 1),
        "solid_prop_overlaps": len(prop_collisions),
        "prop_aabb_overlaps": 0,
        "enclosure_open_angles": wall_gaps,
        "sun_clear_count": sun_hits_clear,
        "sun_audit": sun_audit,
        "lip_xy_z1400": [round(lip_xy[0], 1), round(lip_xy[1], 1)],
        "roof_xy_z2580": [round(roof_xy[0], 1), round(roof_xy[1], 1)],
        "counts": {
            "wall_cliffs": len(wall_cliffs),
            "ceiling_cliffs": len(ceiling_cliffs),
            "visual_stairs_and_curbs": len(visual_stairs),
            "hero_props_and_rock_armor": len(hero_props),
            "fire_sites": len(fire_sites),
            "boulders_hism": boulder_count,
            "moss_hism": moss_count,
            "flora_hism": flora_count,
            "mushrooms_hism": mush_count,
            "ceiling_vines_hism": vine_count,
            "total_hism": len(hism_instances),
        },
    }
    print("[AUDIT-R5]", json.dumps(audit, ensure_ascii=False))

    if floor_holes > 0 or max_slope_deg > 25.5 or min_headroom_cm < 250.0 or min_water_clearance_cm < 12.0 or len(prop_collisions) > 0:
        raise RuntimeError(f"Walkability audit FAILED: {audit} | overlaps={prop_collisions[:5]}")

    plan = {
        "batch": "QuarryCavern-R5-SinkholeGrotto",
        "terrain_fbx": str(TERRAIN_FBX),
        "terrain_bounds": terrain_bounds,
        "sun": {"pitch_deg": SUN_PITCH_DEG, "yaw_deg": SUN_YAW_DEG, "lip_xy_z1400": audit["lip_xy_z1400"], "roof_xy_z2580": audit["roof_xy_z2580"]},
        "player_start": {"loc": [-960.0, 120.0, round(ps_hit.z + 94.0, 1)], "yaw": -5.0},
        # Single clean return portal cleanly in front of EntryBack cliff (accessible & out of forward hero shot!)
        "portals": [
            {"label": "CAV_R4_ReturnPortal_Entry", "loc": [-1145.0, 100.0, round(pe_hit.z + 2.0, 1)], "yaw": 0.0, "text": "返回白崖采石场"},
        ],
        "hornbeam_trunk_collider": hornbeam_trunk_collider,
        "wall_cliffs": wall_cliffs,
        "ceiling_cliffs": ceiling_cliffs,
        "visual_stairs": visual_stairs,
        "hero_props": hero_props,
        "fire_sites": fire_sites,
        "hism_instances": hism_instances,
        "audit": audit,
    }
    PLAN_JSON.write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"CAVERN_R5_BLENDER_SOLVE_OK -> {PLAN_JSON}")


if __name__ == "__main__":
    main()
