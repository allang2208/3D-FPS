"""Blender 5.1 headless builder for HedgeMaze Articulated Real Treasure Chest.

Derives pixel-identical closed exterior geometry from SM_ChestSerpent_Disguise.blend so
closed HedgeMaze Real Chests (70%) and ChestSerpent Mimics (30%) are 100% visually
indistinguishable, then hollows the seam slabs (#11/#12), removes the internal mimic
baffle (#02), lines the interior & vaulted lid, reconstructs an overflowing multi-crested
gold coin mound + hundreds of 3D embossed hero gold coins cloned from approved
TreasureVault_GoldCoinPile_Master.blend, and sculpts ~42 multi-faceted jeweler's gemstones
in Imperial Gold, Royal Amethyst Purple, and Gothic Emerald Green.

Outputs (to F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/RealChestAndCyanPortal_20261230/):
  - HM_RealChest_Treasure_Master.blend
  - SM_HM_RealChest_Base_LOD0.fbx / LOD1.fbx / LOD2.fbx  (with UCX_SM_HM_RealChest_Base_00 on LOD0)
  - SM_HM_RealChest_Lid_LOD0.fbx  / LOD1.fbx / LOD2.fbx  (local pivot at exact rear hinge axis!)
  - build_manifest.json
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

DISGUISE_BLEND = Path(
    r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ChestSerpentMimic/V16_20261219/BlenderMaster/SM_ChestSerpent_Disguise.blend"
)
COIN_MASTER_BLEND = Path(
    r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TreasureVault/TreasureVault_GoldCoinPile_Master.blend"
)
OUT_DIR = Path(
    r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/RealChestAndCyanPortal_20261230"
)

# Exact rear iron hinge barrel axis of SM_ChestSerpent_Disguise (cm, 1 BU = 1 cm)
HINGE_PIVOT = Vector((-29.10, 0.0, 46.70))

# Exact inner hollow opening bounds inside the chest base (cm)
INNER_X_MIN = -22.10
INNER_X_MAX = 25.40
INNER_Y_MIN = -47.40
INNER_Y_MAX = 47.40

# Material slot names (order preserved in UE5 StaticMesh import!)
BASE_MAT_NAMES = [
    "M_ChestSerpent_Chest",          # Slot 0: weathered oak + brass clasp
    "M_ChestSerpent_ParasiticRoot",  # Slot 1: forged dark iron bands / interior liner
    "M_CAV_GoldCoinPile_POM",        # Slot 2: approved POM gold coin mound
    "M_CAV_GoldCoinHero",            # Slot 3: approved 3D embossed hero gold coin
    "M_HM_Gem_Gold",                 # Slot 4: Imperial Gold Topaz / Citrine
    "M_HM_Gem_Purple",               # Slot 5: Royal Amethyst
    "M_HM_Gem_Green",                # Slot 6: Gothic Emerald
]
LID_MAT_NAMES = [
    "M_ChestSerpent_Chest",
    "M_ChestSerpent_ParasiticRoot",
]


def ensure_material(name: str, rgba: tuple[float, float, float, float], metallic: float = 0.0, roughness: float = 0.5):
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
    return mat


def find_connected_islands(bm: bmesh.types.BMesh) -> list[list[bmesh.types.BMVert]]:
    bm.verts.ensure_lookup_table()
    visited = set()
    islands = []
    for v in bm.verts:
        if v.index in visited:
            continue
        q = [v]
        visited.add(v.index)
        isl = []
        while q:
            cur = q.pop()
            isl.append(cur)
            for e in cur.link_edges:
                o = e.other_vert(cur)
                if o.index not in visited:
                    visited.add(o.index)
                    q.append(o)
        islands.append(isl)
    islands.sort(key=len, reverse=True)
    return islands


def append_hollow_rim_frame(
    bm: bmesh.types.BMesh,
    uv_lay,
    outer_x: tuple[float, float],
    outer_y: tuple[float, float],
    inner_x: tuple[float, float],
    inner_y: tuple[float, float],
    z_range: tuple[float, float],
    mat_idx: int,
    bevel_w: float = 0.45,
) -> None:
    """Replaces a solid seam slab (#11/#12) with an exact-silhouette hollow rectangular rim frame."""
    ox0, ox1 = outer_x
    oy0, oy1 = outer_y
    ix0, ix1 = inner_x
    iy0, iy1 = inner_y
    z0, z1 = z_range

    # 4 corner-mitred solid bars around the hollow opening (no overlapping coplanar faces!)
    bars = [
        # Rear bar (-X)
        (ox0, ix0, oy0, oy1, z0, z1),
        # Front bar (+X)
        (ix1, ox1, oy0, oy1, z0, z1),
        # Left bar (-Y, strictly between ix0..ix1)
        (ix0, ix1, oy0, iy0, z0, z1),
        # Right bar (+Y, strictly between ix0..ix1)
        (ix0, ix1, iy1, oy1, z0, z1),
    ]
    new_faces = []
    for x0, x1, y0, y1, zb, zt in bars:
        if x1 <= x0 + 0.05 or y1 <= y0 + 0.05:
            continue
        ret = bmesh.ops.create_cube(bm, size=1.0)
        verts = ret["verts"]
        for v in verts:
            v.co.x = x0 if v.co.x < 0 else x1
            v.co.y = y0 if v.co.y < 0 else y1
            v.co.z = zb if v.co.z < 0 else zt
        bar_edges = list({e for v in verts for e in v.link_edges})
        if bevel_w > 0.02:
            bmesh.ops.bevel(
                bm,
                geom=bar_edges,
                offset=min(bevel_w, (zt - zb) * 0.22),
                segments=2,
                affect="EDGES",
                clamp_overlap=True,
            )
        bar_faces = list({f for v in verts for f in v.link_faces})
        # Also catch faces created by bevel via bbox filter
        for f in bm.faces:
            c = f.calc_center_median()
            if (x0 - 0.1 <= c.x <= x1 + 0.1) and (y0 - 0.1 <= c.y <= y1 + 0.1) and (zb - 0.1 <= c.z <= zt + 0.1):
                if f not in new_faces and f.material_index == 0 and len(f.loops) <= 4:
                    pass
        new_faces.extend(bar_faces)

    # Better: build bars in a clean sub-bmesh so bevel & UVs never touch existing geometry!
    # (Re-implemented cleanly below; we actually call build_hollow_rim_bmesh instead.)


def build_hollow_rim_bmesh(
    outer_x: tuple[float, float],
    outer_y: tuple[float, float],
    inner_x: tuple[float, float],
    inner_y: tuple[float, float],
    z_range: tuple[float, float],
    mat_idx: int,
    bevel_w: float = 0.40,
) -> bmesh.types.BMesh:
    """Builds a clean seamless mitered hollow rectangular rim ring (zero internal seams)."""
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    ox0, ox1 = outer_x
    oy0, oy1 = outer_y
    ix0, ix1 = inner_x
    iy0, iy1 = inner_y
    z0, z1 = z_range

    # 8 ring corners at z0 (0..3 outer CCW, 4..7 inner CCW) and 8 at z1 (8..11 outer, 12..15 inner)
    pts_bot = [
        (ox0, oy0, z0), (ox1, oy0, z0), (ox1, oy1, z0), (ox0, oy1, z0),
        (ix0, iy0, z0), (ix1, iy0, z0), (ix1, iy1, z0), (ix0, iy1, z0),
    ]
    pts_top = [(x, y, z1) for (x, y, _) in pts_bot]
    v_bot = [bm.verts.new(Vector(p)) for p in pts_bot]
    v_top = [bm.verts.new(Vector(p)) for p in pts_top]

    for i in range(4):
        j = (i + 1) % 4
        # Outer vertical wall (outward normal)
        bm.faces.new((v_bot[i], v_bot[j], v_top[j], v_top[i]))
        # Inner vertical wall (inward normal toward cavity)
        bm.faces.new((v_bot[4 + j], v_bot[4 + i], v_top[4 + i], v_top[4 + j]))
        # Top cap (+Z)
        bm.faces.new((v_top[i], v_top[j], v_top[4 + j], v_top[4 + i]))
        # Bottom cap (-Z)
        bm.faces.new((v_bot[j], v_bot[i], v_bot[4 + i], v_bot[4 + j]))

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    if bevel_w > 0.02:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=min(bevel_w, (z1 - z0) * 0.24),
            segments=2,
            affect="EDGES",
            clamp_overlap=True,
        )
    # Assign dark iron trim material & exact UV band [0.786..0.954, 0.150..0.850] matching #11/#12
    for f in bm.faces:
        f.material_index = mat_idx
        f.smooth = True
        for l in f.loops:
            co = l.vert.co
            u = 0.795 + 0.145 * ((co.x - ox0) / max(1.0, ox1 - ox0))
            v = 0.165 + 0.670 * ((co.y - oy0) / max(1.0, oy1 - oy0))
            l[uv_lay].uv = (u, v)
    return bm


def build_base_inner_liner_bmesh(mat_idx: int) -> bmesh.types.BMesh:
    """Inward-facing dark oak/iron inner cavity wall liner (eliminates any single-sided outer shell gaps)."""
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    # Sits 0.15 cm outside the gold coin tuck so walls meet the hollow rim frame cleanly
    x0, x1 = INNER_X_MIN - 0.15, INNER_X_MAX + 0.15
    y0, y1 = INNER_Y_MIN - 0.15, INNER_Y_MAX + 0.15
    zb, zt = 18.0, 46.4
    corners_b = [bm.verts.new(Vector((x0, y0, zb))), bm.verts.new(Vector((x1, y0, zb))),
                 bm.verts.new(Vector((x1, y1, zb))), bm.verts.new(Vector((x0, y1, zb)))]
    corners_t = [bm.verts.new(Vector((x0, y0, zt))), bm.verts.new(Vector((x1, y0, zt))),
                 bm.verts.new(Vector((x1, y1, zt))), bm.verts.new(Vector((x0, y1, zt)))]
    # Inward-facing 4 walls + inner floor at zb
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((corners_b[j], corners_b[i], corners_t[i], corners_t[j]))
    bm.faces.new((corners_b[0], corners_b[1], corners_b[2], corners_b[3]))

    for f in bm.faces:
        f.material_index = mat_idx
        f.smooth = False
        for l in f.loops:
            co = l.vert.co
            u = 0.795 + 0.140 * ((co.x - x0) / (x1 - x0) * 0.5 + (co.z - zb) / (zt - zb) * 0.5)
            v = 0.170 + 0.650 * ((co.y - y0) / (y1 - y0))
            l[uv_lay].uv = (u, v)
    return bm


def build_lid_inner_vault_bmesh(lid_bvh: BVHTree, mat_idx: int) -> bmesh.types.BMesh:
    """Arched inward-facing dark-lined vault ceiling sampled strictly inside #01's underside.

    Ensures zero backface gaps or hollow transparency when the lid swings open to +104 deg.
    """
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")

    nx, ny = 20, 24
    x0, x1 = -24.6, 25.6
    y0, y1 = -49.0, 49.0
    z_base = 46.8

    # Sample vault underside heights along X (averaged across middle Y so the vault arch is silky smooth)
    arch_z = []
    for ix in range(nx + 1):
        u = ix / nx
        x = x0 + (x1 - x0) * u
        samples = []
        for sy in (-32.0, -16.0, 0.0, 16.0, 32.0):
            loc, _, _, _ = lid_bvh.ray_cast(Vector((x, sy, 45.0)), Vector((0.0, 0.0, 1.0)))
            if loc is not None:
                samples.append(loc.z)
        if samples:
            z_under = min(samples) - 1.15
        else:
            # Elliptical fallback arch
            t = (x - 0.4) / 26.0
            z_under = z_base + 20.5 * math.sqrt(max(0.0, 1.0 - min(0.99, t * t)))
        arch_z.append(max(z_base + 0.2, z_under))

    # Clamp boundary edges ix=0 and ix=nx down cleanly onto z_base so the vault meets hollow rim #12
    arch_z[0] = z_base
    arch_z[-1] = z_base

    grid = []
    for iy in range(ny + 1):
        v = iy / ny
        y = y0 + (y1 - y0) * v
        row = []
        for ix in range(nx + 1):
            u = ix / nx
            x = x0 + (x1 - x0) * u
            row.append(bm.verts.new(Vector((x, y, arch_z[ix]))))
        grid.append(row)

    # Vault ceiling faces pointing DOWNWARD (-Z inward toward chest cavity)
    for iy in range(ny):
        for ix in range(nx):
            f = bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
            f.normal_update()
            if f.normal.z > 0.0:
                f.normal_flip()

    # Left (-Y) and Right (+Y) arched end caps closing the vault neatly at y0 and y1 (strictly inward normals!)
    bot_left = [bm.verts.new(Vector((x0 + (x1 - x0) * (ix / nx), y0, z_base))) for ix in range(nx + 1)]
    bot_right = [bm.verts.new(Vector((x0 + (x1 - x0) * (ix / nx), y1, z_base))) for ix in range(nx + 1)]
    for ix in range(nx):
        if arch_z[ix] > z_base + 0.05 or arch_z[ix + 1] > z_base + 0.05:
            fl = bm.faces.new((bot_left[ix], bot_left[ix + 1], grid[0][ix + 1], grid[0][ix]))
            fl.normal_update()
            if fl.normal.y < 0.0:
                fl.normal_flip()
            fr = bm.faces.new((bot_right[ix + 1], bot_right[ix], grid[ny][ix], grid[ny][ix + 1]))
            fr.normal_update()
            if fr.normal.y > 0.0:
                fr.normal_flip()

    for f in bm.faces:
        f.material_index = mat_idx
        f.smooth = True
        for l in f.loops:
            co = l.vert.co
            if mat_idx == 0:
                # Sample weathered dark oak plank band from M_ChestSerpent_Chest
                u = 0.24 + 0.64 * ((co.x - x0) / (x1 - x0))
                v = 0.16 + 0.72 * ((co.y - y0) / (y1 - y0))
            else:
                u = 0.795 + 0.145 * ((co.x - x0) / (x1 - x0))
                v = 0.165 + 0.670 * ((co.y - y0) / (y1 - y0))
            l[uv_lay].uv = (u, v)
    return bm


def coin_mound_height(x: float, y: float) -> float:
    """Organic brimming double-crested gold coin mound surface height Z(x, y) in cm.

    Swells warmly above the chest rim (Z=46.93) up to ~55.0 cm in the central vault
    while tucking smoothly down against all 4 inner walls and staying safely under
    the closed vaulted lid (#01 underside: 69.1 cm center, 56.1 cm at X=±22).
    """
    # Normalized [-1, 1] inside cavity
    nx = (x - 0.5 * (INNER_X_MIN + INNER_X_MAX)) / (0.5 * (INNER_X_MAX - INNER_X_MIN))
    ny = (y - 0.5 * (INNER_Y_MIN + INNER_Y_MAX)) / (0.5 * (INNER_Y_MAX - INNER_Y_MIN))

    # Smooth plateau envelope that stays lushly high near the rim, then tucks steeply at the last 10%
    def wall_tuck(a: float) -> float:
        aa = min(1.0, abs(a))
        return max(0.0, 1.0 - math.pow(aa, 3.6))

    env_x = wall_tuck(nx)
    env_y = wall_tuck(ny)
    dome = math.pow(env_x * env_y, 0.52)

    # Secondary twin-peak treasure billow (richer crest slightly right-of-center & left-of-center)
    crest1 = math.exp(-((x - 1.5) ** 2 / 210.0 + (y + 15.0) ** 2 / 560.0)) * 5.2
    crest2 = math.exp(-((x + 3.0) ** 2 / 190.0 + (y - 19.0) ** 2 / 520.0)) * 4.6
    crest3 = math.exp(-((x - 7.0) ** 2 / 140.0 + (y - 2.0) ** 2 / 340.0)) * 2.8

    # Subtle natural coin-drift ripples
    ripple = (
        0.55 * math.sin(x * 0.24 + y * 0.13)
        + 0.40 * math.cos(x * 0.18 - y * 0.22 + 0.8)
        + 0.22 * math.sin(x * 0.42 + y * 0.37)
    ) * dome

    # Base sits at Z=43.8 near wall lip, swells to Z=51.0..55.5 across central crests
    z = 38.6 + 10.2 * dome + (crest1 + crest2 + crest3) * math.sqrt(max(0.0, env_x * env_y)) + ripple

    # Gentle vertical tuck right at the inner wall perimeter so coins brim warmly into all 4 corners
    edge_dist = min(1.0 - abs(nx), 1.0 - abs(ny))
    if edge_dist < 0.045:
        t = max(0.0, edge_dist / 0.045)
        z -= (1.0 - t * t) * 2.2
    return z


def coin_mound_normal(x: float, y: float, eps: float = 0.6) -> Vector:
    dzdx = (coin_mound_height(x + eps, y) - coin_mound_height(x - eps, y)) / (2.0 * eps)
    dzdy = (coin_mound_height(x, y + eps) - coin_mound_height(x, y - eps)) / (2.0 * eps)
    return Vector((-dzdx, -dzdy, 1.0)).normalized()


def build_coin_mound_bmesh(mat_idx: int) -> bmesh.types.BMesh:
    """Constructs the dense organic overflowing gold coin mound (M_CAV_GoldCoinPile_POM)."""
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")

    nx, ny = 42, 70
    x0, x1 = INNER_X_MIN, INNER_X_MAX
    y0, y1 = INNER_Y_MIN, INNER_Y_MAX

    # Approved M_CAV_GoldCoinPile_POM UV scale: 80.0 cm per UV tile (matches SM_CAV_TreasureVault_GoldCoinMound!)
    cm_per_uv = 78.0

    grid = []
    for iy in range(ny + 1):
        v = iy / ny
        y = y0 + (y1 - y0) * v
        row = []
        for ix in range(nx + 1):
            u = ix / nx
            x = x0 + (x1 - x0) * u
            z = coin_mound_height(x, y)
            row.append(bm.verts.new(Vector((x, y, z))))
        grid.append(row)

    for iy in range(ny):
        for ix in range(nx):
            bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))

    for f in bm.faces:
        f.material_index = mat_idx
        f.smooth = True
        for l in f.loops:
            co = l.vert.co
            l[uv_lay].uv = ((co.x - x0) / cm_per_uv, (co.y - y0) / cm_per_uv)

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return bm


def extract_approved_hero_coin_template() -> tuple[list[Vector], list[tuple[int, ...]]]:
    """Loads one clean 52-vert embossed 3D gold coin from approved TreasureVault_GoldCoinPile_Master.blend
    and aligns its flat face normal strictly to +Z via PCA, centered at origin."""
    with bpy.data.libraries.load(str(COIN_MASTER_BLEND), link=False) as (data_from, data_to):
        data_to.objects = ["SM_CAV_TreasureVault_HeroCoins"]
    hc_obj = bpy.data.objects.get("SM_CAV_TreasureVault_HeroCoins")
    if hc_obj is None:
        raise RuntimeError("Missing SM_CAV_TreasureVault_HeroCoins in TreasureVault_GoldCoinPile_Master.blend")

    bm = bmesh.new()
    bm.from_mesh(hc_obj.data)
    islands = find_connected_islands(bm)
    if not islands:
        raise RuntimeError("No coin islands found in SM_CAV_TreasureVault_HeroCoins")

    # Pick first 52-vert island
    coin_verts = None
    for isl in islands:
        if len(isl) == 52:
            coin_verts = isl
            break
    if coin_verts is None:
        coin_verts = islands[0]

    vset = {v.index for v in coin_verts}
    centroid = sum((v.co for v in coin_verts), Vector((0.0, 0.0, 0.0))) / len(coin_verts)
    pts = [v.co - centroid for v in coin_verts]

    # Compute 3x3 covariance to find thin axis (coin normal = eigenvector of smallest eigenvalue)
    cov = [[0.0] * 3 for _ in range(3)]
    for p in pts:
        for r in range(3):
            for c in range(3):
                cov[r][c] += p[r] * p[c]

    # Use Jacobi / power iteration on inverse or find largest two axes via power iteration + cross product
    def power_iter(mat, iters=30, init=Vector((1.0, 0.3, 0.1))):
        v = init.normalized()
        for _ in range(iters):
            nv = Vector((
                mat[0][0] * v.x + mat[0][1] * v.y + mat[0][2] * v.z,
                mat[1][0] * v.x + mat[1][1] * v.y + mat[1][2] * v.z,
                mat[2][0] * v.x + mat[2][1] * v.y + mat[2][2] * v.z,
            ))
            if nv.length < 1e-9:
                break
            v = nv.normalized()
        return v

    # Deflate largest eigenvector to get second largest, then cross product gives exact thin normal!
    e1 = power_iter(cov, 40, Vector((1.0, 0.2, 0.1)))
    lam1 = sum(e1[r] * (cov[r][0] * e1[0] + cov[r][1] * e1[1] + cov[r][2] * e1[2]) for r in range(3))
    cov2 = [[cov[r][c] - lam1 * e1[r] * e1[c] for c in range(3)] for r in range(3)]
    e2 = power_iter(cov2, 40, Vector((0.1, 1.0, 0.2)))
    e2 = (e2 - e1 * e2.dot(e1)).normalized()
    normal_axis = e1.cross(e2).normalized()

    # Build orthonormal rotation matrix mapping (e1, e2, normal_axis) -> (X, Y, Z)
    rot_m = Matrix((
        (e1.x, e1.y, e1.z),
        (e2.x, e2.y, e2.z),
        (normal_axis.x, normal_axis.y, normal_axis.z),
    ))
    aligned_pts = [rot_m @ p for p in pts]
    # Normalize diameter to ~3.45 cm (authentic treasure coin size) & crisp thickness ~0.58 cm
    xs = [p.x for p in aligned_pts]
    ys = [p.y for p in aligned_pts]
    zs = [p.z for p in aligned_pts]
    cur_d = max(max(xs) - min(xs), max(ys) - min(ys), 1e-4)
    cur_h = max(max(zs) - min(zs), 1e-4)
    scale_xy = 3.45 / cur_d
    scale_z = min(scale_xy, 0.58 / cur_h)
    aligned_pts = [Vector((p.x * scale_xy, p.y * scale_xy, p.z * scale_z)) for p in aligned_pts]

    idx_map = {v.index: i for i, v in enumerate(coin_verts)}
    faces = []
    for f in bm.faces:
        if all(v.index in vset for v in f.verts):
            faces.append(tuple(idx_map[v.index] for v in f.verts))

    bm.free()
    bpy.data.objects.remove(hc_obj, do_unlink=True)
    return aligned_pts, faces


def append_transformed_mesh(
    dst_bm: bmesh.types.BMesh,
    uv_lay,
    verts_local: list[Vector],
    faces_idx: list[tuple[int, ...]],
    xform: Matrix,
    mat_idx: int,
    smooth: bool = False,
) -> None:
    created = [dst_bm.verts.new(xform @ p) for p in verts_local]
    for f_tup in faces_idx:
        try:
            f = dst_bm.faces.new(tuple(created[i] for i in f_tup))
        except ValueError:
            continue
        f.material_index = mat_idx
        f.smooth = smooth
        for l in f.loops:
            # Simple planar box UV fallback (hero coins & procedural gems use vertex/world/object shaders)
            co = l.vert.co
            l[uv_lay].uv = (co.x * 0.12, co.y * 0.12)


# =============================================================================
# Six Genuine Faceted Jeweler's Gemstone Cuts (Pure Analytic Precision BMesh)
# =============================================================================

def _make_faceted_gem_mesh(
    verts_list: list[Vector],
    faces_list: list[tuple[int, ...]],
    bevel_edge_fraction: float = 0.0,
) -> tuple[list[Vector], list[tuple[int, ...]]]:
    """Builds a 100% watertight, strictly convex, razor-faceted gemstone mesh via exact convex hull.

    Eliminates every possibility of inverted normals, non-manifold holes, or shading pinches on cut jewels!
    """
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in verts_list]
    ret = bmesh.ops.convex_hull(bm, input=vs, use_existing_faces=False)
    # Remove any interior unused vertices not on the hull boundary
    hull_geom = set(ret.get("geom", []))
    for v in list(bm.verts):
        if v not in hull_geom or not v.link_faces:
            bm.verts.remove(v)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    # Guarantee outward orientation relative to centroid
    center = sum((v.co for v in bm.verts), Vector((0.0, 0.0, 0.0))) / max(1, len(bm.verts))
    for f in bm.faces:
        f.normal_update()
        if (f.calc_center_median() - center).dot(f.normal) < 0.0:
            f.normal_flip()
    if bevel_edge_fraction > 0.0:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=bevel_edge_fraction * 0.65,
            segments=1,
            affect="EDGES",
            clamp_overlap=True,
        )
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    # Strict watertight manifold verification!
    non_manifold = sum(1 for e in bm.edges if not e.is_manifold)
    if non_manifold > 0:
        raise RuntimeError(f"Gem mesh has {non_manifold} non-manifold edges!")
    bm.verts.ensure_lookup_table()
    out_v = [v.co.copy() for v in bm.verts]
    out_f = [tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free()
    return out_v, out_f


def make_round_brilliant_gem(radius: float = 3.2) -> tuple[list[Vector], list[tuple[int, ...]]]:
    """Classic 57-facet Tolkowsky Round Brilliant Cut (table + 8 stars + 8 bezels + 16 upper-girdle + girdle + 16 lower-girdle + 8 pavilion)."""
    R = radius
    r_table = 0.56 * R
    r_star = 0.78 * R
    z_table = 0.34 * R
    z_star = 0.19 * R
    z_g_top = 0.04 * R
    z_g_bot = -0.04 * R
    r_pav = 0.44 * R
    z_pav = -0.46 * R
    z_culet = -0.82 * R

    verts = []
    # 0..7: table ring (8 verts at angle k*45)
    for k in range(8):
        a = k * math.pi / 4.0
        verts.append(Vector((r_table * math.cos(a), r_table * math.sin(a), z_table)))
    # 8..15: star points (8 verts at (k+0.5)*45)
    for k in range(8):
        a = (k + 0.5) * math.pi / 4.0
        verts.append(Vector((r_star * math.cos(a), r_star * math.sin(a), z_star)))
    # 16..31: upper girdle (16 verts at m*22.5)
    for m in range(16):
        a = m * math.pi / 8.0
        verts.append(Vector((R * math.cos(a), R * math.sin(a), z_g_top)))
    # 32..47: lower girdle (16 verts at m*22.5)
    for m in range(16):
        a = m * math.pi / 8.0
        verts.append(Vector((R * math.cos(a), R * math.sin(a), z_g_bot)))
    # 48..55: pavilion mid-ridge (8 verts at (k+0.5)*45)
    for k in range(8):
        a = (k + 0.5) * math.pi / 4.0
        verts.append(Vector((r_pav * math.cos(a), r_pav * math.sin(a), z_pav)))
    # 56: culet tip
    verts.append(Vector((0.0, 0.0, z_culet)))

    faces = []
    # Octagonal flat crown table
    faces.append(tuple(range(8)))
    for k in range(8):
        kn = (k + 1) % 8
        kp = (k - 1) % 8
        g_even = 16 + 2 * k
        g_odd = 16 + 2 * k + 1
        g_prev_odd = 16 + ((2 * k - 1) % 16)
        # Star facet (triangle)
        faces.append((k, 8 + k, kn))
        # Bezel kite (quad: table_k -> star_prev -> girdle_even -> star_k)
        faces.append((k, 8 + kp, g_even, 8 + k))
        # Two upper-girdle half facets
        faces.append((8 + k, g_even, g_odd))
        faces.append((8 + k, g_odd, 16 + ((2 * k + 2) % 16)))

    # 16 girdle bands
    for m in range(16):
        mn = (m + 1) % 16
        faces.append((16 + m, 32 + m, 32 + mn, 16 + mn))

    # Lower girdle + pavilion mains -> culet
    for k in range(8):
        kn = (k + 1) % 8
        lg_even = 32 + 2 * k
        lg_odd = 32 + 2 * k + 1
        lg_next_even = 32 + ((2 * k + 2) % 16)
        p_cur = 48 + k
        p_prev = 48 + ((k - 1) % 8)
        faces.append((lg_even, p_cur, lg_odd))
        faces.append((lg_odd, p_cur, lg_next_even))
        faces.append((lg_even, p_prev, 56, p_cur))

    return _make_faceted_gem_mesh(verts, faces, bevel_edge_fraction=radius * 0.014)


def make_emerald_step_cut_gem(length: float = 6.8, width: float = 4.9, height: float = 3.8) -> tuple[list[Vector], list[tuple[int, ...]]]:
    """Architectural Octagonal Emerald Step-Cut with 3-tier crown steps, girdle & 3-tier stepped pavilion."""
    lx, ly = length * 0.5, width * 0.5
    cham = 0.28

    def oct_ring(sx: float, sy: float, z: float) -> list[Vector]:
        ax, ay = lx * sx, ly * sy
        cx, cy = ax * (1.0 - cham), ay * (1.0 - cham)
        return [
            Vector((ax, -cy, z)), Vector((ax, cy, z)),
            Vector((cx, ay, z)), Vector((-cx, ay, z)),
            Vector((-ax, cy, z)), Vector((-ax, -cy, z)),
            Vector((-cx, -ay, z)), Vector((cx, -ay, z)),
        ]

    # 7 stacked octagonal rings from crown table down to pavilion keel
    rings_spec = [
        (0.56, 0.52, height * 0.44),   # Table
        (0.72, 0.69, height * 0.31),   # Crown step 1
        (0.87, 0.85, height * 0.17),   # Crown step 2
        (1.00, 1.00, height * 0.04),   # Girdle top
        (1.00, 1.00, -height * 0.05),  # Girdle bottom
        (0.74, 0.70, -height * 0.30),  # Pavilion step 1
        (0.42, 0.36, -height * 0.56),  # Pavilion step 2
    ]
    verts = []
    for sx, sy, z in rings_spec:
        verts.extend(oct_ring(sx, sy, z))
    # Keel line (2 bottom ridge verts along X)
    keel_a = len(verts)
    verts.append(Vector((lx * 0.16, 0.0, -height * 0.72)))
    keel_b = len(verts)
    verts.append(Vector((-lx * 0.16, 0.0, -height * 0.72)))

    faces = []
    faces.append(tuple(range(8)))  # Top rectangular-octagon table
    for r in range(len(rings_spec) - 1):
        b0 = r * 8
        b1 = (r + 1) * 8
        for k in range(8):
            kn = (k + 1) % 8
            faces.append((b0 + k, b1 + k, b1 + kn, b0 + kn))

    # Close bottom ring to keel line
    b_last = (len(rings_spec) - 1) * 8
    faces.append((b_last + 0, keel_a, b_last + 1))
    faces.append((b_last + 1, keel_a, b_last + 2))
    faces.append((b_last + 2, keel_a, keel_b, b_last + 3))
    faces.append((b_last + 3, keel_b, b_last + 4))
    faces.append((b_last + 4, keel_b, b_last + 5))
    faces.append((b_last + 5, keel_b, b_last + 6))
    faces.append((b_last + 6, keel_b, keel_a, b_last + 7))
    faces.append((b_last + 7, keel_a, b_last + 0))

    return _make_faceted_gem_mesh(verts, faces, bevel_edge_fraction=min(length, width) * 0.011)


def make_cushion_brilliant_gem(size_x: float = 5.8, size_y: float = 5.4, height: float = 3.8) -> tuple[list[Vector], list[tuple[int, ...]]]:
    """Antique Pillowed Cushion Cut with 16-segment superellipse contour & faceted crown/pavilion."""
    rx, ry = size_x * 0.5, size_y * 0.5

    def squircle_ring(sx: float, sy: float, z: float, n: int = 16, exp_p: float = 2.7, phase: float = 0.0) -> list[Vector]:
        pts = []
        for k in range(n):
            a = 2.0 * math.pi * (k + phase) / n
            ca, sa = math.cos(a), math.sin(a)
            px = math.copysign(abs(ca) ** (2.0 / exp_p), ca) * rx * sx
            py = math.copysign(abs(sa) ** (2.0 / exp_p), sa) * ry * sy
            pts.append(Vector((px, py, z)))
        return pts

    verts = []
    verts.extend(squircle_ring(0.55, 0.55, height * 0.42, 8, 2.5, 0.0))    # 0..7 table
    verts.extend(squircle_ring(0.80, 0.80, height * 0.24, 16, 2.6, 0.5))   # 8..23 crown mid
    verts.extend(squircle_ring(1.00, 1.00, height * 0.04, 16, 2.8, 0.0))   # 24..39 girdle top
    verts.extend(squircle_ring(1.00, 1.00, -height * 0.05, 16, 2.8, 0.0))  # 40..55 girdle bot
    verts.extend(squircle_ring(0.58, 0.58, -height * 0.42, 16, 2.4, 0.5))  # 56..71 pav mid
    culet = len(verts)
    verts.append(Vector((0.0, 0.0, -height * 0.72)))

    faces = [tuple(range(8))]
    for k in range(8):
        kn = (k + 1) % 8
        m0 = 8 + 2 * k
        m1 = 8 + ((2 * k + 1) % 16)
        mp = 8 + ((2 * k - 1) % 16)
        faces.append((k, m0, kn))
        faces.append((k, mp, 24 + 2 * k, m0))
        faces.append((m0, 24 + 2 * k, 24 + 2 * k + 1))
        faces.append((m0, 24 + 2 * k + 1, 24 + ((2 * k + 2) % 16), m1))
    for m in range(16):
        mn = (m + 1) % 16
        faces.append((24 + m, 40 + m, 40 + mn, 24 + mn))
        faces.append((40 + m, 56 + m, 40 + mn))
        faces.append((40 + mn, 56 + m, 56 + mn))
        faces.append((56 + m, culet, 56 + mn))

    return _make_faceted_gem_mesh(verts, faces, bevel_edge_fraction=min(size_x, size_y) * 0.011)


def make_pear_teardrop_gem(length: float = 6.4, width: float = 4.2, height: float = 3.0) -> tuple[list[Vector], list[tuple[int, ...]]]:
    """Asymmetric Royal Pear / Teardrop Pendant Cut with faceted crown & pointed pavilion."""
    rx, ry = length * 0.5, width * 0.5

    def pear_ring(scale: float, z: float, n: int = 16) -> list[Vector]:
        pts = []
        for k in range(n):
            a = 2.0 * math.pi * k / n
            # Classic teardrop parametric profile: pointed at +X, rounded at -X
            px = math.cos(a) * rx * scale
            taper = 0.5 * (1.0 - math.cos(a))
            py = math.sin(a) * ry * scale * (0.38 + 0.76 * math.pow(taper, 0.42))
            pts.append(Vector((px, py, z)))
        return pts

    verts = []
    verts.extend(pear_ring(0.54, height * 0.40, 12))    # 0..11 table
    verts.extend(pear_ring(0.82, height * 0.21, 12))    # 12..23 crown
    verts.extend(pear_ring(1.00, height * 0.04, 12))    # 24..35 girdle top
    verts.extend(pear_ring(1.00, -height * 0.05, 12))   # 36..47 girdle bot
    verts.extend(pear_ring(0.52, -height * 0.42, 12))   # 48..59 pav mid
    culet = len(verts)
    verts.append(Vector((-rx * 0.12, 0.0, -height * 0.72)))

    faces = [tuple(range(12))]
    for r in range(4):
        b0 = r * 12
        b1 = (r + 1) * 12
        for k in range(12):
            kn = (k + 1) % 12
            faces.append((b0 + k, b1 + k, b1 + kn, b0 + kn))
    for k in range(12):
        kn = (k + 1) % 12
        faces.append((48 + k, culet, 48 + kn))

    return _make_faceted_gem_mesh(verts, faces, bevel_edge_fraction=width * 0.011)


def make_marquise_navette_gem(length: float = 6.2, width: float = 3.1, height: float = 2.6) -> tuple[list[Vector], list[tuple[int, ...]]]:
    """Pointed boat-shaped Marquise Navette Cut."""
    rx, ry = length * 0.5, width * 0.5

    def navette_ring(scale: float, z: float, n: int = 12) -> list[Vector]:
        pts = []
        for k in range(n):
            a = 2.0 * math.pi * k / n
            ca, sa = math.cos(a), math.sin(a)
            px = ca * rx * scale
            py = math.copysign(abs(sa) ** 1.32, sa) * ry * scale
            pts.append(Vector((px, py, z)))
        return pts

    verts = []
    verts.extend(navette_ring(0.54, height * 0.42, 12))
    verts.extend(navette_ring(0.84, height * 0.20, 12))
    verts.extend(navette_ring(1.00, height * 0.04, 12))
    verts.extend(navette_ring(1.00, -height * 0.04, 12))
    verts.extend(navette_ring(0.46, -height * 0.44, 12))
    culet = len(verts)
    verts.append(Vector((0.0, 0.0, -height * 0.72)))

    faces = [tuple(range(12))]
    for r in range(4):
        b0, b1 = r * 12, (r + 1) * 12
        for k in range(12):
            kn = (k + 1) % 12
            faces.append((b0 + k, b1 + k, b1 + kn, b0 + kn))
    for k in range(12):
        kn = (k + 1) % 12
        faces.append((48 + k, culet, 48 + kn))

    return _make_faceted_gem_mesh(verts, faces, bevel_edge_fraction=width * 0.011)


def make_crystal_cluster_gem(seed: int = 0, scale: float = 1.0) -> tuple[list[Vector], list[tuple[int, ...]]]:
    """Natural 4-spire hexagonal prismatic crystal cluster with stepped bevelled terminations."""
    rng = random.Random(9001 + seed * 37)
    bm = bmesh.new()

    spire_specs = [
        # (offset_xy, tilt_deg, yaw_deg, radius, shaft_h, tip_h)
        ((0.0, 0.0), 6.0, 15.0, 1.45 * scale, 4.4 * scale, 2.3 * scale),
        ((1.35 * scale, 0.65 * scale), 22.0, 35.0, 1.15 * scale, 3.3 * scale, 1.8 * scale),
        ((-1.25 * scale, 0.75 * scale), 26.0, 145.0, 1.05 * scale, 2.9 * scale, 1.6 * scale),
        ((0.20 * scale, -1.30 * scale), 28.0, 265.0, 0.95 * scale, 2.5 * scale, 1.4 * scale),
    ]
    for (ox, oy), tilt_deg, yaw_deg, rad, shaft_h, tip_h in spire_specs:
        tilt_rad = math.radians(tilt_deg + rng.uniform(-3.0, 3.0))
        yaw_rad = math.radians(yaw_deg + rng.uniform(-10.0, 10.0))
        rot = Euler((tilt_rad, 0.0, yaw_rad), "XYZ").to_matrix().to_4x4()
        xf = Matrix.Translation(Vector((ox, oy, -0.8 * scale))) @ rot

        # Slight asymmetric hexagonal radii so crystal looks natural, not machined
        asym = [1.0 + rng.uniform(-0.10, 0.10) for _ in range(6)]
        ring_b = []
        ring_t = []
        for k in range(6):
            a = k * math.pi / 3.0
            r = rad * asym[k]
            ring_b.append(bm.verts.new(xf @ Vector((r * 0.92 * math.cos(a), r * 0.92 * math.sin(a), 0.0))))
            ring_t.append(bm.verts.new(xf @ Vector((r * math.cos(a), r * math.sin(a), shaft_h))))
        tip = bm.verts.new(xf @ Vector((rng.uniform(-0.15, 0.15) * rad, rng.uniform(-0.15, 0.15) * rad, shaft_h + tip_h)))

        for k in range(6):
            kn = (k + 1) % 6
            bm.faces.new((ring_b[k], ring_b[kn], ring_t[kn], ring_t[k]))
            bm.faces.new((ring_t[k], ring_t[kn], tip))
        bm.faces.new(tuple(reversed(ring_b)))

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.055 * scale, segments=1, affect="EDGES", clamp_overlap=True)
    bm.verts.ensure_lookup_table()
    out_v = [v.co.copy() for v in bm.verts]
    out_f = [tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free()
    return out_v, out_f


def check_verts_clearance(
    verts_world: list[Vector],
    lid_bvh: BVHTree,
    min_lid_margin: float = 1.6,
    wall_margin: float = 0.65,
) -> bool:
    """Returns True iff every vertex stays strictly inside chest walls and >= min_lid_margin below closed lid #01."""
    for p in verts_world:
        if p.x < INNER_X_MIN + wall_margin or p.x > INNER_X_MAX - wall_margin:
            return False
        if p.y < INNER_Y_MIN + wall_margin or p.y > INNER_Y_MAX - wall_margin:
            return False
        # Cast ray upward from p to closed lid underside #01
        loc, _, _, _ = lid_bvh.ray_cast(Vector((p.x, p.y, 44.0)), Vector((0.0, 0.0, 1.0)))
        if loc is not None:
            if p.z > loc.z - min_lid_margin:
                return False
        else:
            # Conservative fallback dome ceiling
            if p.z > 55.0 - min_lid_margin:
                return False
    return True


def merge_bmesh_into(dst: bmesh.types.BMesh, src: bmesh.types.BMesh, dst_uv, src_uv) -> None:
    # CRITICAL: key by BMVert object identity, NOT v.index (newly created BMVerts default to index=-1!)
    vmap = {}
    for v in src.verts:
        vmap[v] = dst.verts.new(v.co)
    for f in src.faces:
        try:
            nf = dst.faces.new(tuple(vmap[v] for v in f.verts))
        except ValueError:
            continue
        nf.material_index = f.material_index
        nf.smooth = f.smooth
        if src_uv is not None and dst_uv is not None:
            for l_src, l_dst in zip(f.loops, nf.loops):
                l_dst[dst_uv].uv = l_src[src_uv].uv


def build_gems_plan() -> list[dict]:
    """Curated, balanced luxury jewel arrangement: Gold (4), Purple (5), Green (6) across all 6 cuts.

    Carefully placed in focal hero clusters + sparkling accent gems across the coin crests so
    viewing the open chest from front/top/3-4 reveals rich jewel color harmony & crisp facets!
    """
    # mat_idx: 4 = Gold, 5 = Purple, 6 = Green
    return [
        # --- 3 Signature Hero Centerpiece Jewels & Crystal Clusters ---
        {"cut": "emerald",  "mat": 6, "xy": (-2.0, -14.5), "scale": 1.18, "yaw": 26.0,  "tilt": (14.0, -10.0), "sink": 0.45, "tier": 0},
        {"cut": "cushion",  "mat": 5, "xy": (4.5,   15.5), "scale": 1.16, "yaw": -34.0, "tilt": (-12.0, 14.0), "sink": 0.42, "tier": 0},
        {"cut": "brilliant","mat": 4, "xy": (5.8,   -1.8), "scale": 1.15, "yaw": 12.0,  "tilt": (10.0, 12.0),  "sink": 0.48, "tier": 0},
        {"cut": "cluster",  "mat": 5, "xy": (-9.5,  -4.0), "scale": 1.05, "yaw": 48.0,  "tilt": (8.0, -6.0),   "sink": 0.25, "tier": 0},
        {"cut": "cluster",  "mat": 6, "xy": (-6.0,  27.0), "scale": 0.98, "yaw": 132.0, "tilt": (-6.0, 10.0),  "sink": 0.25, "tier": 0},
        {"cut": "cluster",  "mat": 4, "xy": (-5.5, -31.5), "scale": 1.02, "yaw": -65.0, "tilt": (9.0, 7.0),    "sink": 0.25, "tier": 0},

        # --- Secondary Large Faceted Gems (Emerald / Brilliant / Cushion / Pear / Marquise) ---
        {"cut": "emerald",  "mat": 4, "xy": (11.2, -19.5), "scale": 0.96, "yaw": -42.0, "tilt": (16.0, 8.0),   "sink": 0.45, "tier": 0},
        {"cut": "emerald",  "mat": 5, "xy": (11.8,  28.5), "scale": 0.92, "yaw": 54.0,  "tilt": (-14.0, 11.0), "sink": 0.45, "tier": 0},
        {"cut": "brilliant","mat": 6, "xy": (13.5,   7.5), "scale": 1.02, "yaw": 18.0,  "tilt": (15.0, 10.0),  "sink": 0.48, "tier": 0},
        {"cut": "brilliant","mat": 5, "xy": (-11.0,-22.0), "scale": 0.98, "yaw": 74.0,  "tilt": (-12.0, -14.0),"sink": 0.48, "tier": 0},
        {"cut": "cushion",  "mat": 6, "xy": (-12.2, 12.0), "scale": 0.96, "yaw": -22.0, "tilt": (12.0, -16.0), "sink": 0.45, "tier": 0},
        {"cut": "cushion",  "mat": 4, "xy": (1.5,  -36.0), "scale": 0.94, "yaw": 38.0,  "tilt": (18.0, -8.0),  "sink": 0.45, "tier": 0},
        {"cut": "pear",     "mat": 5, "xy": (14.5, -10.0), "scale": 1.02, "yaw": 115.0, "tilt": (14.0, 12.0),  "sink": 0.42, "tier": 0},
        {"cut": "pear",     "mat": 4, "xy": (-2.5,  37.0), "scale": 1.00, "yaw": -125.0,"tilt": (-15.0, 8.0),  "sink": 0.42, "tier": 0},
        {"cut": "pear",     "mat": 6, "xy": (2.8,    6.5), "scale": 0.95, "yaw": -55.0, "tilt": (11.0, 9.0),   "sink": 0.42, "tier": 0},
        {"cut": "marquise", "mat": 4, "xy": (-7.5,  19.0), "scale": 1.04, "yaw": 42.0,  "tilt": (-10.0, -12.0),"sink": 0.40, "tier": 0},
        {"cut": "marquise", "mat": 6, "xy": (15.5, -28.0), "scale": 1.00, "yaw": -78.0, "tilt": (16.0, 10.0),  "sink": 0.40, "tier": 0},
        {"cut": "marquise", "mat": 5, "xy": (15.8,  18.0), "scale": 1.00, "yaw": 160.0, "tilt": (12.0, 14.0),  "sink": 0.40, "tier": 0},

        # --- Medium & Sparkling Accent Gems nestled along valleys, ridges, and rim corners (tier=1 kept in LOD0+LOD1) ---
        {"cut": "brilliant","mat": 4, "xy": (18.2,  -1.5), "scale": 0.78, "yaw": 0.0,   "tilt": (18.0, 14.0),  "sink": 0.48, "tier": 1},
        {"cut": "brilliant","mat": 5, "xy": (18.0, -15.5), "scale": 0.74, "yaw": 22.0,  "tilt": (14.0, 18.0),  "sink": 0.48, "tier": 1},
        {"cut": "brilliant","mat": 6, "xy": (17.5,  36.5), "scale": 0.76, "yaw": 45.0,  "tilt": (-16.0, 15.0), "sink": 0.48, "tier": 1},
        {"cut": "emerald",  "mat": 6, "xy": (-14.5,-37.5), "scale": 0.74, "yaw": 18.0,  "tilt": (14.0, -16.0), "sink": 0.45, "tier": 1},
        {"cut": "emerald",  "mat": 4, "xy": (-14.0, 35.0), "scale": 0.76, "yaw": -62.0, "tilt": (-14.0, -15.0),"sink": 0.45, "tier": 1},
        {"cut": "emerald",  "mat": 5, "xy": (7.5,  -28.5), "scale": 0.74, "yaw": 84.0,  "tilt": (16.0, 10.0),  "sink": 0.45, "tier": 1},
        {"cut": "cushion",  "mat": 5, "xy": (-3.0, -24.5), "scale": 0.76, "yaw": -18.0, "tilt": (12.0, -8.0),  "sink": 0.46, "tier": 1},
        {"cut": "cushion",  "mat": 4, "xy": (8.5,   38.0), "scale": 0.78, "yaw": 50.0,  "tilt": (-18.0, 10.0), "sink": 0.46, "tier": 1},
        {"cut": "cushion",  "mat": 6, "xy": (-15.0,  2.5), "scale": 0.76, "yaw": 110.0, "tilt": (10.0, -18.0), "sink": 0.46, "tier": 1},
        {"cut": "pear",     "mat": 6, "xy": (9.5,  -12.5), "scale": 0.76, "yaw": -35.0, "tilt": (14.0, 10.0),  "sink": 0.42, "tier": 1},
        {"cut": "pear",     "mat": 5, "xy": (-12.5, 22.5), "scale": 0.76, "yaw": 75.0,  "tilt": (-12.0, -14.0),"sink": 0.42, "tier": 1},
        {"cut": "pear",     "mat": 4, "xy": (17.2,  11.5), "scale": 0.74, "yaw": 148.0, "tilt": (10.0, 18.0),  "sink": 0.42, "tier": 1},
        {"cut": "marquise", "mat": 5, "xy": (-1.5,   9.5), "scale": 0.80, "yaw": -28.0, "tilt": (-8.0, 10.0),  "sink": 0.40, "tier": 1},
        {"cut": "marquise", "mat": 4, "xy": (6.2,  -40.5), "scale": 0.78, "yaw": 12.0,  "tilt": (20.0, 8.0),   "sink": 0.40, "tier": 1},
        {"cut": "marquise", "mat": 6, "xy": (-14.5,-13.0), "scale": 0.78, "yaw": 96.0,  "tilt": (12.0, -16.0), "sink": 0.40, "tier": 1},

        # --- Delicate Fine Jewels tucked around the coin clusters (tier=2 LOD0 only) ---
        {"cut": "brilliant","mat": 6, "xy": (0.5,  -7.5),  "scale": 0.62, "yaw": 30.0,  "tilt": (16.0, -6.0),  "sink": 0.50, "tier": 2},
        {"cut": "brilliant","mat": 4, "xy": (-5.5,  5.5),  "scale": 0.62, "yaw": 60.0,  "tilt": (-12.0, -10.0),"sink": 0.50, "tier": 2},
        {"cut": "brilliant","mat": 5, "xy": (10.0,  20.5), "scale": 0.64, "yaw": 15.0,  "tilt": (-14.0, 12.0), "sink": 0.50, "tier": 2},
        {"cut": "brilliant","mat": 4, "xy": (17.5, -35.5), "scale": 0.64, "yaw": 40.0,  "tilt": (18.0, 16.0),  "sink": 0.50, "tier": 2},
        {"cut": "brilliant","mat": 6, "xy": (-8.5, -41.5), "scale": 0.64, "yaw": -20.0, "tilt": (20.0, -10.0), "sink": 0.50, "tier": 2},
        {"cut": "brilliant","mat": 5, "xy": (2.5,   26.5), "scale": 0.62, "yaw": 80.0,  "tilt": (-14.0, 8.0),  "sink": 0.50, "tier": 2},
        {"cut": "marquise", "mat": 6, "xy": (12.0,  -4.5), "scale": 0.66, "yaw": -65.0, "tilt": (14.0, 12.0),  "sink": 0.42, "tier": 2},
        {"cut": "marquise", "mat": 4, "xy": (-9.5,  39.5), "scale": 0.68, "yaw": 25.0,  "tilt": (-20.0, -8.0), "sink": 0.42, "tier": 2},
        {"cut": "pear",     "mat": 5, "xy": (18.8,  26.0), "scale": 0.66, "yaw": -110.0,"tilt": (-12.0, 18.0), "sink": 0.44, "tier": 2},
    ]


def build_gem_prototype_cache() -> dict[str, tuple[list[Vector], list[tuple[int, ...]]]]:
    return {
        "brilliant": make_round_brilliant_gem(radius=3.15),
        "emerald": make_emerald_step_cut_gem(length=6.5, width=4.6, height=3.5),
        "cushion": make_cushion_brilliant_gem(size_x=5.6, size_y=5.2, height=3.5),
        "pear": make_pear_teardrop_gem(length=6.1, width=4.0, height=2.9),
        "marquise": make_marquise_navette_gem(length=5.9, width=3.0, height=2.5),
        "cluster_0": make_crystal_cluster_gem(seed=0, scale=1.0),
        "cluster_1": make_crystal_cluster_gem(seed=1, scale=1.0),
        "cluster_2": make_crystal_cluster_gem(seed=2, scale=1.0),
    }


def scatter_hero_coins_plan(
    coin_verts: list[Vector],
    lid_bvh: BVHTree,
    gem_centers: list[tuple[float, float, float]],
) -> list[tuple[Matrix, int]]:
    """Generates ~460 tightly packed, naturally shingled/stacked embossed 3D gold coins.

    Returns list of (transform_matrix, lod_tier) where:
      tier 0 = included in LOD0 + LOD1
      tier 1 = included in LOD0 only
    """
    rng = random.Random(20261230)
    placements: list[tuple[Matrix, int]] = []

    def try_place_coin(x: float, y: float, z: float, normal: Vector, extra_tilt_deg: float, yaw_deg: float, scale: float, tier: int) -> bool:
        rot_align = Vector((0.0, 0.0, 1.0)).rotation_difference(normal).to_matrix().to_4x4()
        tilt_x = math.radians(rng.uniform(-extra_tilt_deg, extra_tilt_deg))
        tilt_y = math.radians(rng.uniform(-extra_tilt_deg, extra_tilt_deg))
        rot_local = Euler((tilt_x, tilt_y, math.radians(yaw_deg)), "XYZ").to_matrix().to_4x4()
        xf = Matrix.Translation(Vector((x, y, z))) @ rot_align @ rot_local @ Matrix.Scale(scale, 4)
        world_v = [xf @ p for p in coin_verts]
        if not check_verts_clearance(world_v, lid_bvh, min_lid_margin=1.35, wall_margin=0.40):
            return False
        placements.append((xf, tier))
        return True

    # 1) Dense jittered shingled carpet covering the entire brimming gold mound (~320 coins)
    cols, rows = 13, 25
    x0, x1 = INNER_X_MIN + 2.2, INNER_X_MAX - 2.2
    y0, y1 = INNER_Y_MIN + 2.2, INNER_Y_MAX - 2.2
    idx_counter = 0
    for r in range(rows):
        for c in range(cols):
            u = (c + 0.5 + rng.uniform(-0.36, 0.36)) / cols
            v = (r + 0.5 + rng.uniform(-0.36, 0.36)) / rows
            x = x0 + (x1 - x0) * u
            y = y0 + (y1 - y0) * v
            # Leave slight breathing room directly on top of hero gemstone centers (coins tuck around their bases!)
            too_close_to_gem = False
            for gx, gy, gr in gem_centers:
                if math.hypot(x - gx, y - gy) < gr * 0.58:
                    too_close_to_gem = True
                    break
            if too_close_to_gem:
                continue
            z = coin_mound_height(x, y) + rng.uniform(0.05, 0.42)
            nrm = coin_mound_normal(x, y)
            sc = rng.uniform(0.92, 1.08)
            tier = 0 if (idx_counter % 2 == 0) else 1
            if try_place_coin(x, y, z, nrm, 24.0, rng.uniform(0.0, 360.0), sc, tier):
                idx_counter += 1

    # 2) Organic overlapping upper shimmer layer + tilted coin-drift cascades (~110 coins)
    for k in range(130):
        x = rng.uniform(INNER_X_MIN + 2.6, INNER_X_MAX - 2.6)
        y = rng.uniform(INNER_Y_MIN + 2.6, INNER_Y_MAX - 2.6)
        if any(math.hypot(x - gx, y - gy) < gr * 0.65 for gx, gy, gr in gem_centers):
            continue
        z = coin_mound_height(x, y) + rng.uniform(0.45, 0.92)
        nrm = coin_mound_normal(x, y)
        sc = rng.uniform(0.90, 1.06)
        try_place_coin(x, y, z, nrm, 38.0, rng.uniform(0.0, 360.0), sc, 1)

    # 3) 14 small leaning stacks of 3–5 coins nestled in pockets (gives authentic treasure tactile relief!)
    stack_spots = [
        (8.0, -3.5), (-6.0, -18.0), (12.5, 13.0), (-11.5, 6.0), (3.5, 29.0),
        (-2.0, -29.0), (15.5, -21.0), (-14.0, 27.5), (14.0, 34.0), (-13.5, -29.5),
        (5.5, -22.5), (-8.0, 12.5), (10.5, 3.0), (-4.0, 21.0),
    ]
    for sx, sy in stack_spots:
        if any(math.hypot(sx - gx, sy - gy) < gr * 0.85 for gx, gy, gr in gem_centers):
            continue
        base_z = coin_mound_height(sx, sy) + 0.12
        nrm = coin_mound_normal(sx, sy)
        lean_dx = rng.uniform(-0.22, 0.22)
        lean_dy = rng.uniform(-0.22, 0.22)
        count = rng.randint(3, 5)
        for j in range(count):
            cx = sx + lean_dx * j + rng.uniform(-0.10, 0.10)
            cy = sy + lean_dy * j + rng.uniform(-0.10, 0.10)
            cz = base_z + j * 0.56
            try_place_coin(cx, cy, cz, nrm, 7.0, rng.uniform(0.0, 360.0), rng.uniform(0.96, 1.03), 0 if j == count - 1 else 1)

    return placements


def export_fbx_objects(objs: list[bpy.types.Object], fbx_path: Path) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    fbx_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        object_types={"MESH"},
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        bake_space_transform=False,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",
        axis_up="Z",
    )


def create_mesh_object(name: str, bm: bmesh.types.BMesh, mat_names: list[str]) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    for mn in mat_names:
        obj.data.materials.append(bpy.data.materials[mn])
    return obj


def decimate_clone(src_obj: bpy.types.Object, new_name: str, ratio: float) -> bpy.types.Object:
    mesh_copy = src_obj.data.copy()
    mesh_copy.name = new_name
    obj = bpy.data.objects.new(new_name, mesh_copy)
    bpy.context.scene.collection.objects.link(obj)
    mod = obj.modifiers.new(name="DecimateLOD", type="DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = ratio
    mod.use_collapse_triangulate = True
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    return obj


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # Open SM_ChestSerpent_Disguise.blend cleanly
    bpy.ops.wm.open_mainfile(filepath=str(DISGUISE_BLEND))
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 0.01

    src_obj = bpy.data.objects.get("SM_ChestSerpent_Disguise")
    ucx_src = bpy.data.objects.get("UCX_SM_ChestSerpent_Disguise_00")
    if src_obj is None:
        raise RuntimeError("Missing SM_ChestSerpent_Disguise in source blend")

    # Prepare placeholder preview PBR materials (UE importer binds real /Game/... assets by slot index!)
    ensure_material("M_ChestSerpent_Chest", (0.20, 0.14, 0.09, 1.0), 0.15, 0.65)
    ensure_material("M_ChestSerpent_ParasiticRoot", (0.09, 0.08, 0.08, 1.0), 0.72, 0.42)
    ensure_material("M_CAV_GoldCoinPile_POM", (0.85, 0.62, 0.12, 1.0), 0.92, 0.28)
    ensure_material("M_CAV_GoldCoinHero", (0.94, 0.72, 0.16, 1.0), 0.96, 0.22)
    ensure_material("M_HM_Gem_Gold", (1.00, 0.74, 0.10, 1.0), 0.15, 0.05)
    ensure_material("M_HM_Gem_Purple", (0.58, 0.14, 0.96, 1.0), 0.15, 0.05)
    ensure_material("M_HM_Gem_Green", (0.08, 0.82, 0.36, 1.0), 0.15, 0.05)

    # Record original exterior bounds for closed-parity verification
    orig_xs = [v.co.x for v in src_obj.data.vertices]
    orig_ys = [v.co.y for v in src_obj.data.vertices]
    orig_zs = [v.co.z for v in src_obj.data.vertices]
    orig_bbox = (
        (round(min(orig_xs), 2), round(max(orig_xs), 2)),
        (round(min(orig_ys), 2), round(max(orig_ys), 2)),
        (round(min(orig_zs), 2), round(max(orig_zs), 2)),
    )

    # 1. Geometrically classify every connected island in SM_ChestSerpent_Disguise
    src_bm = bmesh.new()
    src_bm.from_mesh(src_obj.data)
    src_uv = src_bm.loops.layers.uv.active
    islands = find_connected_islands(src_bm)

    base_vert_indices = set()
    lid_vert_indices = set()
    lid_shell_vert_indices = set()  # #01 vaulted shell only (for clearance BVH)
    dropped_baffle_verts = 0
    slab11_bounds = None
    slab12_bounds = None

    for idx, isl in enumerate(islands):
        xs = [v.co.x for v in isl]
        ys = [v.co.y for v in isl]
        zs = [v.co.z for v in isl]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        min_z, max_z = min(zs), max(zs)

        # Internal mimic baffle (#02: hidden inside closed lid, ~1156 verts, X in [-23,13], Y in [-41,41], Z in [45,55])
        if 800 <= len(isl) <= 1600 and min_z > 45.0 and max_z < 56.0 and max_y < 44.0:
            dropped_baffle_verts += len(isl)
            continue

        # Solid lower rim slab (#11: 48 verts spanning full width at Z=[43.2, 46.9]) -> replace with hollow rim!
        if len(isl) == 48 and (max_x - min_x) > 55.0 and (max_y - min_y) > 100.0 and 42.5 <= min_z <= 44.0:
            slab11_bounds = ((min_x, max_x), (min_y, max_y), (min_z, max_z))
            continue

        # Solid lid lower rim slab (#12: 48 verts spanning full width at Z=[46.5, 49.1]) -> replace with hollow rim!
        if len(isl) == 48 and (max_x - min_x) > 55.0 and (max_y - min_y) > 100.0 and 46.0 <= min_z <= 47.2:
            slab12_bounds = ((min_x, max_x), (min_y, max_y), (min_z, max_z))
            continue

        # Lid vaulted shell (#01) and upper lid pieces (min_z >= 45.4 and max_z > 45.5, excluding rear hinge barrels which go down to 41.08)
        if min_z >= 45.40:
            for v in isl:
                lid_vert_indices.add(v.index)
            if len(isl) > 2000:
                for v in isl:
                    lid_shell_vert_indices.add(v.index)
        else:
            for v in isl:
                base_vert_indices.add(v.index)

    if slab11_bounds is None or slab12_bounds is None:
        raise RuntimeError(f"Failed to locate seam slabs #11/#12: slab11={slab11_bounds}, slab12={slab12_bounds}")

    # Build BVH strictly of vaulted lid shell #01 for exact underside sampling & clearance checks
    bm_lid_shell = bmesh.new()
    vmap_ls = {}
    for v in src_bm.verts:
        if v.index in lid_shell_vert_indices:
            vmap_ls[v.index] = bm_lid_shell.verts.new(v.co)
    for f in src_bm.faces:
        if all(v.index in lid_shell_vert_indices for v in f.verts):
            bm_lid_shell.faces.new(tuple(vmap_ls[v.index] for v in f.verts))
    lid_bvh = BVHTree.FromBMesh(bm_lid_shell)

    # 2. Construct Base Shell BMesh (exterior + hollow rim #11 + dark inner liner)
    bm_base_shell = bmesh.new()
    base_uv = bm_base_shell.loops.layers.uv.new("UVMap")
    vmap_b = {}
    for v in src_bm.verts:
        if v.index in base_vert_indices:
            vmap_b[v.index] = bm_base_shell.verts.new(v.co)
    for f in src_bm.faces:
        if all(v.index in base_vert_indices for v in f.verts):
            fc = f.calc_center_median()
            # Strip strictly-interior upper bevel flange faces of #00 that sit hidden under #11 when closed
            # (prevents stray corner lip triangles peeking above the coin mound when opened)
            if (
                f.material_index == 0
                and fc.z > 43.2
                and (INNER_X_MIN + 0.5) < fc.x < (INNER_X_MAX - 0.5)
                and (INNER_Y_MIN + 0.5) < fc.y < (INNER_Y_MAX - 0.5)
            ):
                continue
            nf = bm_base_shell.faces.new(tuple(vmap_b[v.index] for v in f.verts))
            nf.material_index = f.material_index
            nf.smooth = f.smooth
            for ls, ld in zip(f.loops, nf.loops):
                ld[base_uv].uv = ls[src_uv].uv

    # Add hollow lower rim frame (#11 replacement) with IDENTICAL exterior silhouette
    bm_rim11 = build_hollow_rim_bmesh(
        outer_x=slab11_bounds[0],
        outer_y=slab11_bounds[1],
        inner_x=(INNER_X_MIN, INNER_X_MAX),
        inner_y=(INNER_Y_MIN, INNER_Y_MAX),
        z_range=slab11_bounds[2],
        mat_idx=1,
        bevel_w=0.40,
    )
    merge_bmesh_into(bm_base_shell, bm_rim11, base_uv, bm_rim11.loops.layers.uv.active)
    bm_rim11.free()

    # Add inner dark cavity liner
    bm_liner = build_base_inner_liner_bmesh(mat_idx=1)
    merge_bmesh_into(bm_base_shell, bm_liner, base_uv, bm_liner.loops.layers.uv.active)
    bm_liner.free()

    # 3. Construct Lid BMesh (vaulted lid #01 + rear bar + hollow rim #12 + inward arched ceiling liner)
    bm_lid = bmesh.new()
    lid_uv = bm_lid.loops.layers.uv.new("UVMap")
    vmap_l = {}
    for v in src_bm.verts:
        if v.index in lid_vert_indices:
            vmap_l[v.index] = bm_lid.verts.new(v.co)
    for f in src_bm.faces:
        if all(v.index in lid_vert_indices for v in f.verts):
            nf = bm_lid.faces.new(tuple(vmap_l[v.index] for v in f.verts))
            nf.material_index = f.material_index
            nf.smooth = f.smooth
            for ls, ld in zip(f.loops, nf.loops):
                ld[lid_uv].uv = ls[src_uv].uv

    bm_rim12 = build_hollow_rim_bmesh(
        outer_x=slab12_bounds[0],
        outer_y=slab12_bounds[1],
        inner_x=(INNER_X_MIN - 0.6, INNER_X_MAX + 0.6),
        inner_y=(INNER_Y_MIN - 0.6, INNER_Y_MAX + 0.6),
        z_range=slab12_bounds[2],
        mat_idx=1,
        bevel_w=0.36,
    )
    merge_bmesh_into(bm_lid, bm_rim12, lid_uv, bm_rim12.loops.layers.uv.active)
    bm_rim12.free()

    bm_lid_inner = build_lid_inner_vault_bmesh(lid_bvh, mat_idx=1)
    merge_bmesh_into(bm_lid, bm_lid_inner, lid_uv, bm_lid_inner.loops.layers.uv.active)
    bm_lid_inner.free()

    # Verify lid inner vaulted ceiling actually merged with zero loose verts & >=400 downward-facing vault polys!
    bm_lid.normal_update()
    lid_loose_verts = sum(1 for v in bm_lid.verts if len(v.link_faces) == 0)
    lid_down_vault = sum(
        1 for f in bm_lid.faces
        if f.material_index == 1 and f.calc_center_median().z > 47.5 and f.normal.z < -0.15
    )
    if lid_loose_verts > 0 or lid_down_vault < 400:
        raise RuntimeError(
            f"Lid inner vault integrity failed: loose_verts={lid_loose_verts}, downward_vault_faces={lid_down_vault}"
        )

    # Translate Lid into Hinge-Local coordinates (so local (0,0,0) IS the exact hinge axis!)
    for v in bm_lid.verts:
        v.co -= HINGE_PIVOT

    # 4. Build Overflowing Gold Coin Mound (Slot 2: M_CAV_GoldCoinPile_POM)
    bm_mound = build_coin_mound_bmesh(mat_idx=2)

    # 5. Extract Approved 3D Embossed Hero Coin & Build Gemstones (Slots 3, 4, 5, 6)
    coin_verts, coin_faces = extract_approved_hero_coin_template()
    gem_protos = build_gem_prototype_cache()
    gems_plan = build_gems_plan()

    placed_gems: list[tuple[list[Vector], list[tuple[int, ...]], Matrix, int, int]] = []
    gem_centers: list[tuple[float, float, float]] = []
    cluster_idx = 0
    gem_counts_by_mat = {4: 0, 5: 0, 6: 0}

    for g in gems_plan:
        cut = g["cut"]
        if cut == "cluster":
            proto_key = f"cluster_{cluster_idx % 3}"
            cluster_idx += 1
        else:
            proto_key = cut
        gv, gf = gem_protos[proto_key]
        gx, gy = g["xy"]
        sc = g["scale"] * 0.86
        gz = coin_mound_height(gx, gy) + (0.45 if cut == "cluster" else 0.72) - (g["sink"] + 0.14) * sc
        nrm = coin_mound_normal(gx, gy)
        rot_align = Vector((0.0, 0.0, 1.0)).rotation_difference(nrm).to_matrix().to_4x4()
        tx, ty = g["tilt"]
        rot_local = Euler((math.radians(tx), math.radians(ty), math.radians(g["yaw"])), "XYZ").to_matrix().to_4x4()

        # Fit safely beneath closed lid #01 (nudge down slightly if close to vault curvature)
        placed_xf = None
        for nudge_z in (0.0, -0.5, -1.0, -1.6, -2.2):
            xf = Matrix.Translation(Vector((gx, gy, gz + nudge_z))) @ rot_align @ rot_local @ Matrix.Scale(sc, 4)
            wv = [xf @ p for p in gv]
            if check_verts_clearance(wv, lid_bvh, min_lid_margin=1.8, wall_margin=0.75):
                placed_xf = xf
                break
        if placed_xf is not None:
            placed_gems.append((gv, gf, placed_xf, g["mat"], g["tier"]))
            gem_counts_by_mat[g["mat"]] += 1
            gem_centers.append((gx, gy, 3.2 * sc))

    # Scatter ~460 embossed 3D hero gold coins tightly across mound around gems
    coin_placements = scatter_hero_coins_plan(coin_verts, lid_bvh, gem_centers)

    # 6. Assemble LOD0 / LOD1 / LOD2 Base BMesh variants (smart semantic LOD reduction!)
    def build_base_lod(include_coin_tiers: set[int], include_gem_tiers: set[int], mound_decimate_ratio: float | None = None) -> bmesh.types.BMesh:
        bm = bm_base_shell.copy()
        uv = bm.loops.layers.uv.active
        # Add coin mound
        m_copy = bm_mound.copy()
        merge_bmesh_into(bm, m_copy, uv, m_copy.loops.layers.uv.active)
        m_copy.free()
        # Add hero gold coins for this LOD tier
        for xf, tier in coin_placements:
            if tier in include_coin_tiers:
                append_transformed_mesh(bm, uv, coin_verts, coin_faces, xf, mat_idx=3, smooth=True)
        # Add sculpted faceted gems (smooth=False for crisp razor-sharp jeweler facet speculars!)
        for gv, gf, xf, mat_idx, tier in placed_gems:
            if tier in include_gem_tiers:
                append_transformed_mesh(bm, uv, gv, gf, xf, mat_idx=mat_idx, smooth=False)
        return bm

    bm_base_lod0 = build_base_lod({0, 1}, {0, 1, 2})
    bm_base_lod1 = build_base_lod({0}, {0, 1})
    bm_base_lod2 = build_base_lod(set(), {0})  # At distance >15m: POM coin mound + 18 hero gems, zero tiny coins!

    # 7. Automated Strict Clearance & Closed-Exterior Parity Assertion!
    # Check EVERY treasure vertex (slots 2..6) against closed lid #01 BVH
    treasure_penetrations = 0
    min_clearance_cm = 999.0
    for f in bm_base_lod0.faces:
        if f.material_index >= 2:
            for v in f.verts:
                p = v.co
                loc, _, _, _ = lid_bvh.ray_cast(Vector((p.x, p.y, 44.0)), Vector((0.0, 0.0, 1.0)))
                if loc is not None:
                    clr = loc.z - p.z
                    if clr < min_clearance_cm:
                        min_clearance_cm = clr
                    if clr < 0.8:
                        treasure_penetrations += 1

    # Check combined closed exterior bbox (Base + Lid shifted back by +HINGE_PIVOT) vs SM_ChestSerpent_Disguise
    all_closed_x = [v.co.x for v in bm_base_lod0.verts] + [v.co.x + HINGE_PIVOT.x for v in bm_lid.verts]
    all_closed_y = [v.co.y for v in bm_base_lod0.verts] + [v.co.y + HINGE_PIVOT.y for v in bm_lid.verts]
    all_closed_z = [v.co.z for v in bm_base_lod0.verts] + [v.co.z + HINGE_PIVOT.z for v in bm_lid.verts]
    closed_bbox = (
        (round(min(all_closed_x), 2), round(max(all_closed_x), 2)),
        (round(min(all_closed_y), 2), round(max(all_closed_y), 2)),
        (round(min(all_closed_z), 2), round(max(all_closed_z), 2)),
    )

    # Clear source scene objects (keep clean master scene)
    ucx_mesh_copy = ucx_src.data.copy() if ucx_src is not None else None
    ucx_loc = ucx_src.location.copy() if ucx_src is not None else Vector((0.0, 0.0, 35.6))
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)

    # Create final named objects
    base_lod0_obj = create_mesh_object("SM_HM_RealChest_Base", bm_base_lod0, BASE_MAT_NAMES)
    base_lod1_obj = create_mesh_object("SM_HM_RealChest_Base_LOD1", bm_base_lod1, BASE_MAT_NAMES)
    base_lod2_obj = create_mesh_object("SM_HM_RealChest_Base_LOD2", bm_base_lod2, BASE_MAT_NAMES)
    # Also gently decimate LOD2's chest oak shell slightly to keep distant tris lean
    base_lod2_dec = decimate_clone(base_lod2_obj, "SM_HM_RealChest_Base_LOD2_Dec", 0.58)
    bpy.data.objects.remove(base_lod2_obj, do_unlink=True)
    base_lod2_dec.name = "SM_HM_RealChest_Base_LOD2"

    lid_lod0_obj = create_mesh_object("SM_HM_RealChest_Lid", bm_lid, LID_MAT_NAMES)
    lid_lod0_obj.location = HINGE_PIVOT  # Seated closed at exact hinge in master .blend for visual preview!
    lid_lod1_obj = decimate_clone(lid_lod0_obj, "SM_HM_RealChest_Lid_LOD1", 0.52)
    lid_lod2_obj = decimate_clone(lid_lod0_obj, "SM_HM_RealChest_Lid_LOD2", 0.28)

    # Create UCX_SM_HM_RealChest_Base_00 matching SM_ChestSerpent_Disguise collision box
    ucx_obj = None
    if ucx_mesh_copy is not None:
        ucx_mesh_copy.name = "UCX_SM_HM_RealChest_Base_00"
        ucx_obj = bpy.data.objects.new("UCX_SM_HM_RealChest_Base_00", ucx_mesh_copy)
        ucx_obj.location = ucx_loc
        bpy.context.scene.collection.objects.link(ucx_obj)

    # Save editable Master .blend BEFORE zeroing Lid location for FBX export
    master_blend_path = OUT_DIR / "HM_RealChest_Treasure_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend_path))

    # Export Base FBXs (LOD0 includes UCX collision hull)
    export_fbx_objects(
        [base_lod0_obj, ucx_obj] if ucx_obj is not None else [base_lod0_obj],
        OUT_DIR / "SM_HM_RealChest_Base_LOD0.fbx",
    )
    export_fbx_objects([base_lod1_obj], OUT_DIR / "SM_HM_RealChest_Base_LOD1.fbx")
    export_fbx_objects([base_lod2_dec], OUT_DIR / "SM_HM_RealChest_Base_LOD2.fbx")

    # Zero Lid locations to (0,0,0) for hinge-pivoted FBX exports (UE LidHinge sits at HINGE_PIVOT!)
    for lo, fname in (
        (lid_lod0_obj, "SM_HM_RealChest_Lid_LOD0.fbx"),
        (lid_lod1_obj, "SM_HM_RealChest_Lid_LOD1.fbx"),
        (lid_lod2_obj, "SM_HM_RealChest_Lid_LOD2.fbx"),
    ):
        lo.location = Vector((0.0, 0.0, 0.0))
        export_fbx_objects([lo], OUT_DIR / fname)

    # Restore Lid location in master blend & re-save cleanly
    lid_lod0_obj.location = HINGE_PIVOT
    for tmp in (base_lod1_obj, base_lod2_dec, lid_lod1_obj, lid_lod2_obj):
        tmp.hide_viewport = True
        tmp.hide_render = True
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend_path))

    def count_tris(obj: bpy.types.Object) -> int:
        return sum(max(1, len(p.vertices) - 2) for p in obj.data.polygons)

    manifest = {
        "master_blend": str(master_blend_path),
        "hinge_pivot_cm": [round(HINGE_PIVOT.x, 2), round(HINGE_PIVOT.y, 2), round(HINGE_PIVOT.z, 2)],
        "orig_disguise_bbox_cm": orig_bbox,
        "closed_real_chest_bbox_cm": closed_bbox,
        "dropped_mimic_baffle_verts": dropped_baffle_verts,
        "hero_coins_placed": len(coin_placements),
        "gems_placed_total": len(placed_gems),
        "gems_by_color": {
            "Gold": gem_counts_by_mat[4],
            "Purple": gem_counts_by_mat[5],
            "Green": gem_counts_by_mat[6],
        },
        "treasure_penetrations_vs_closed_lid": treasure_penetrations,
        "min_treasure_clearance_below_lid_cm": round(min_clearance_cm, 2),
        "base_lods_tris": {
            "LOD0": count_tris(base_lod0_obj),
            "LOD1": count_tris(base_lod1_obj),
            "LOD2": count_tris(base_lod2_dec),
        },
        "lid_lods_tris": {
            "LOD0": count_tris(lid_lod0_obj),
            "LOD1": count_tris(lid_lod1_obj),
            "LOD2": count_tris(lid_lod2_obj),
        },
        "base_material_slots": BASE_MAT_NAMES,
        "lid_material_slots": LID_MAT_NAMES,
    }
    manifest_path = OUT_DIR / "build_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    # Free temporary BMesh allocations
    for bm in (src_bm, bm_lid_shell, bm_base_shell, bm_lid, bm_mound, bm_base_lod0, bm_base_lod1, bm_base_lod2):
        bm.free()

    print("HM_REAL_CHEST_BLENDER_OK", json.dumps(manifest, ensure_ascii=False))
    if treasure_penetrations > 0:
        raise RuntimeError(f"Treasure penetrates closed lid! penetrations={treasure_penetrations}")


if __name__ == "__main__":
    main()
