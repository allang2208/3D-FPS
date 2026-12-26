"""Blender 5.1 Authoring Script: HedgeMaze Entry Camp (HM_Camp00) Model & Material Upgrade V2.

Rebuilds & upgrades all weak/rough Entry Camp assets to match HedgeMaze's top AAA Gothic standard
(SM_HM_A22_GatePillar / M_HM_HP_CryptArchStone / Quixel crates & barrels) while keeping 100% of
live gameplay anchors (HM_PlayerStart, ShrineAnchor=(0,0,26), WorkbenchAnchor=(-725.1,569.6,18.8),
CampfireAnchor=(-445,-255,-10)) and collision clearance strictly intact!

Outputs in F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/EntryCampUpgrade_20261225/:
  1. SM_HM_Camp_ShrineDais_V2.fbx          (Carved 2-tier radial Gothic limestone dais + bronze/iron compass inlay)
  2. SM_HM_Camp_CourtyardPath_V2.fbx       (Terrain-hugging broken flagstone stepping pathsfeathering from East Gate -> Dais -> Tents -> Campfire!)
  3. SM_HM_Camp_Tent_Workshop_V2.fbx       (Watertight catenary canvas tent + rolled entrance curtains + iron-bracketed oak frame + back-wall tool rack!)
  4. SM_HM_Camp_Tent_Quartermaster_V2.fbx  (Watertight catenary tent + clean +Y supply awning + woven rug + iron lantern hook!)
  5. SM_HM_Camp_FieldCot_V2.fbx            (Folding riveted oak cot + laced canvas + rumpled wool blanket + pillow + leather satchel!)
  6. SM_HM_Camp_SupplySacks_V2.fbx         (5 slumped sewn-seam burlap sacks on timber pallet + strapped leather trunk + oilcloth roll!)
  7. SM_HM_Camp_TableMapProps_V2.fbx       (Unrolled HedgeMaze expedition parchment map + brass compass + candle + inkwell + scroll tubes!)
  8. SM_HM_Camp_HearthAndWoodpile_V2.fbx   (Split-oak firewood logs w/ bark+heartwood + iron-banded chopping block w/ embedded hatchet + fieldstone hearth apron + provisions crate w/ kettle!)
  + HedgeMaze_EntryCamp_Upgrade_V2.blend + entry_camp_v2_blender_meta.json
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze")
TERRAIN_FBX = SRC_ROOT / "MeshesV18" / "SM_HM_CampTerrain_Trimmed.fbx"
OUT_DIR = SRC_ROOT / "EntryCampUpgrade_20261225"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def ue_to_bl(x_cm: float, y_cm: float, z_cm: float) -> Vector:
    return Vector((x_cm * 0.01, -y_cm * 0.01, z_cm * 0.01))


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def clamp01(v: float) -> float:
    return max(0.0, min(1.0, v))


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = clamp01((x - e0) / max(1e-6, e1 - e0))
    return t * t * (3.0 - 2.0 * t)


def hash2(ix: int, iy: int, seed: int = 0) -> float:
    n = (ix * 374761393 + iy * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFFFF) / 16777215.0


# ---------------------------------------------------------------------------
# Terrain Surface Sampler (Exact BVH raycast onto SM_HM_CampTerrain_Trimmed!)
# ---------------------------------------------------------------------------
def build_terrain_bvh() -> BVHTree | None:
    if not TERRAIN_FBX.exists():
        print("[WARN] Terrain FBX not found, falling back to Z=-4 cm", flush=True)
        return None
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(TERRAIN_FBX))
    objs = [o for o in bpy.data.objects if o.type == "MESH"]
    if not objs:
        return None
    bm = bmesh.new()
    bm.from_mesh(objs[0].data)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bvh


def sample_terrain_z_ue(bvh: BVHTree | None, x_cm: float, y_cm: float, fallback_z: float = -4.0) -> float:
    if bvh is None:
        return fallback_z
    origin = Vector((x_cm * 0.01, -y_cm * 0.01, 5.0))
    hit_loc, _, _, _ = bvh.ray_cast(origin, Vector((0.0, 0.0, -1.0)), 12.0)
    if hit_loc is not None:
        return float(hit_loc.z * 100.0)
    return fallback_z


# ---------------------------------------------------------------------------
# Solid Modeling Primitives (Blender 5.1 Bevel-Safe!)
# ---------------------------------------------------------------------------
def add_box_ue(
    bm: bmesh.types.BMesh,
    center_ue: tuple[float, float, float],
    size_ue: tuple[float, float, float],
    rot_pyr_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    mat_idx: int = 0,
    bevel_cm: float = 0.0,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    sx, sy, sz = size_ue
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    for v in verts:
        v.co.x *= sx * 0.01
        v.co.y *= sy * 0.01
        v.co.z *= sz * 0.01

    orig_faces = list({f for v in verts for f in v.link_faces})
    if bevel_cm > 0.04:
        edges = list({e for v in verts for e in v.link_edges})
        bev = bmesh.ops.bevel(
            bm, geom=edges, offset=bevel_cm * 0.01, offset_type="OFFSET",
            segments=1, profile=0.5, affect="EDGES", clamp_overlap=True,
        )
        faces = list(set([f for f in orig_faces if f.is_valid] + list(bev.get("faces", []))))
        verts = list({v for f in faces for v in f.verts})
        faces = list({f for v in verts for f in v.link_faces})
    else:
        faces = orig_faces

    pitch, yaw, roll = [math.radians(a) for a in rot_pyr_deg]
    rot_m = Euler((roll, pitch, -yaw), "XYZ").to_matrix().to_4x4()
    xf = Matrix.Translation(ue_to_bl(*center_ue)) @ rot_m
    for v in verts:
        v.co = xf @ v.co
    for f in faces:
        f.material_index = mat_idx
        f.smooth = smooth
    return faces


def add_beam_ue(
    bm: bmesh.types.BMesh,
    p0_ue: tuple[float, float, float],
    p1_ue: tuple[float, float, float],
    width_cm: float,
    height_cm: float,
    mat_idx: int = 0,
    bevel_cm: float = 0.35,
) -> list[bmesh.types.BMFace]:
    a = ue_to_bl(*p0_ue)
    b = ue_to_bl(*p1_ue)
    d = b - a
    length = d.length
    if length < 1e-4:
        return []
    x_ax = d.normalized()
    up_ref = Vector((0.0, 0.0, 1.0)) if abs(x_ax.z) < 0.94 else Vector((1.0, 0.0, 0.0))
    y_ax = up_ref.cross(x_ax).normalized()
    z_ax = x_ax.cross(y_ax).normalized()
    rot_m = Matrix((
        (x_ax.x, y_ax.x, z_ax.x, 0.0),
        (x_ax.y, y_ax.y, z_ax.y, 0.0),
        (x_ax.z, y_ax.z, z_ax.z, 0.0),
        (0.0,    0.0,    0.0,    1.0),
    ))
    mid = (a + b) * 0.5
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    for v in verts:
        v.co.x *= length
        v.co.y *= width_cm * 0.01
        v.co.z *= height_cm * 0.01

    orig_faces = list({f for v in verts for f in v.link_faces})
    if bevel_cm > 0.04:
        edges = list({e for v in verts for e in v.link_edges})
        bev = bmesh.ops.bevel(
            bm, geom=edges, offset=bevel_cm * 0.01, offset_type="OFFSET",
            segments=1, profile=0.5, affect="EDGES", clamp_overlap=True,
        )
        faces = list(set([f for f in orig_faces if f.is_valid] + list(bev.get("faces", []))))
        verts = list({v for f in faces for v in f.verts})
        faces = list({f for v in verts for f in v.link_faces})
    else:
        faces = orig_faces

    xf = Matrix.Translation(mid) @ rot_m
    for v in verts:
        v.co = xf @ v.co
    for f in faces:
        f.material_index = mat_idx
        f.smooth = False
    return faces


def add_cylinder_ue(
    bm: bmesh.types.BMesh,
    p0_ue: tuple[float, float, float],
    p1_ue: tuple[float, float, float],
    r0_cm: float,
    r1_cm: float,
    segs: int = 12,
    mat_idx: int = 0,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    a = ue_to_bl(*p0_ue)
    b = ue_to_bl(*p1_ue)
    d = b - a
    length = d.length
    if length < 1e-4:
        return []
    z_ax = d.normalized()
    ref = Vector((1.0, 0.0, 0.0)) if abs(z_ax.x) < 0.9 else Vector((0.0, 1.0, 0.0))
    x_ax = ref.cross(z_ax).normalized()
    y_ax = z_ax.cross(x_ax).normalized()
    rot_m = Matrix((
        (x_ax.x, y_ax.x, z_ax.x, 0.0),
        (x_ax.y, y_ax.y, z_ax.y, 0.0),
        (x_ax.z, y_ax.z, z_ax.z, 0.0),
        (0.0,    0.0,    0.0,    1.0),
    ))
    mid = (a + b) * 0.5
    res = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segs,
        radius1=r0_cm * 0.01, radius2=r1_cm * 0.01, depth=length,
        matrix=Matrix.Translation(mid) @ rot_m,
    )
    verts = res["verts"]
    faces = list({f for v in verts for f in v.link_faces})
    for f in faces:
        f.material_index = mat_idx
        f.smooth = smooth
    return faces


def add_lathe_ue(
    bm: bmesh.types.BMesh,
    origin_ue: tuple[float, float, float],
    profile_rz_cm: list[tuple[float, float]],
    segs: int = 24,
    mat_idx: int = 0,
    smooth: bool = True,
    cap_bottom: bool = True,
    cap_top: bool = True,
    close_profile_loop: bool = False,
    rot_pyr_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> list[bmesh.types.BMFace]:
    ox, oy, oz = origin_ue
    pitch, yaw, roll = [math.radians(a) for a in rot_pyr_deg]
    rot_m = Euler((roll, pitch, -yaw), "XYZ").to_matrix().to_4x4()
    xf = Matrix.Translation(ue_to_bl(ox, oy, oz)) @ rot_m

    rings = []
    for r_cm, z_cm in profile_rz_cm:
        r_safe = max(0.06, r_cm)
        ring = []
        for s in range(segs):
            ang = (s / float(segs)) * math.tau
            local = Vector((r_safe * math.cos(ang) * 0.01, -r_safe * math.sin(ang) * 0.01, z_cm * 0.01))
            ring.append(bm.verts.new(xf @ local))
        rings.append(ring)

    faces = []
    n_r = len(rings)
    for ri in range(n_r - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            faces.append(bm.faces.new((r0[s], r0[sn], r1[sn], r1[s])))
    if close_profile_loop and n_r >= 3:
        r0, r1 = rings[-1], rings[0]
        for s in range(segs):
            sn = (s + 1) % segs
            faces.append(bm.faces.new((r0[s], r0[sn], r1[sn], r1[s])))
    else:
        if cap_bottom and n_r > 0:
            faces.append(bm.faces.new(list(reversed(rings[0]))))
        if cap_top and n_r > 0:
            faces.append(bm.faces.new(list(rings[-1])))

    for f in faces:
        f.material_index = mat_idx
        f.smooth = smooth
    return faces


def add_tube_path_ue(
    bm: bmesh.types.BMesh,
    pts_ue: list[tuple[float, float, float]],
    radii_cm: list[float],
    segs: int = 8,
    mat_idx: int = 0,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    n = len(pts_ue)
    if n < 2:
        return []
    pts = [ue_to_bl(*p) for p in pts_ue]
    rings = []
    prev_up = None
    for i in range(n):
        if i == 0:
            tang = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            tang = (pts[-1] - pts[-2]).normalized()
        else:
            t0 = (pts[i] - pts[i - 1]).normalized()
            t1 = (pts[i + 1] - pts[i]).normalized()
            tang = (t0 + t1)
            tang = tang.normalized() if tang.length > 1e-5 else t0
        if prev_up is None:
            ref = Vector((0.0, 0.0, 1.0)) if abs(tang.z) < 0.9 else Vector((1.0, 0.0, 0.0))
            side = tang.cross(ref).normalized()
            up = side.cross(tang).normalized()
        else:
            side = tang.cross(prev_up)
            if side.length < 1e-4:
                ref = Vector((1.0, 0.0, 0.0)) if abs(tang.x) < 0.9 else Vector((0.0, 1.0, 0.0))
                side = tang.cross(ref)
            side.normalize()
            up = side.cross(tang).normalized()
        prev_up = up

        rad = radii_cm[i] * 0.01
        ring = []
        for s in range(segs):
            ang = (s / float(segs)) * math.tau
            p = pts[i] + (side * math.cos(ang) + up * math.sin(ang)) * rad
            ring.append(bm.verts.new(p))
        rings.append(ring)

    faces = []
    for i in range(n - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            faces.append(bm.faces.new((r0[s], r0[sn], r1[sn], r1[s])))
    faces.append(bm.faces.new(list(reversed(rings[0]))))
    faces.append(bm.faces.new(list(rings[-1])))
    for f in faces:
        f.material_index = mat_idx
        f.smooth = smooth
    return faces


def add_thick_surface_grid_ue(
    bm: bmesh.types.BMesh,
    grid_ue: list[list[tuple[float, float, float]]],
    thick_cm: float,
    mat_idx: int,
    smooth: bool = True,
    uv_mode: str = "none",
) -> list[bmesh.types.BMFace]:
    """Turn a 2D (nu x nv) grid of UE points into a 100% WATERTIGHT CLOSED SOLID thick canvas/fabric/paper shell!
    Zero single-sided backface holes, zero shadow leaks, zero z-fighting!
    uv_mode:
      'none' -> box-projected later by apply_slot_box_uvs
      'ij'   -> exact 0..1 UVs (u=tu, v=1-tv), protected via custom_uv face layer
      'ji'   -> exact 0..1 UVs (u=tv, v=1-tu), ideal when i runs Top->Bottom (-X->+X) & j runs Left->Right (+Y->-Y)
    """
    nu = len(grid_ue)
    nv = len(grid_ue[0])
    pts = [[ue_to_bl(*p) for p in row] for row in grid_ue]

    # Compute smooth per-grid-point normal
    nrms = [[Vector((0, 0, 1)) for _ in range(nv)] for _ in range(nu)]
    for i in range(nu):
        for j in range(nv):
            du = pts[min(nu - 1, i + 1)][j] - pts[max(0, i - 1)][j]
            dv = pts[i][min(nv - 1, j + 1)] - pts[i][max(0, j - 1)]
            n = du.cross(dv)
            nrms[i][j] = n.normalized() if n.length > 1e-6 else Vector((0, 0, 1))

    uv_lay = bm.loops.layers.uv.verify() if uv_mode in ("ij", "ji") else None
    cuv_lay = (bm.faces.layers.int.get("custom_uv") or bm.faces.layers.int.new("custom_uv")) if uv_mode in ("ij", "ji") else None

    ht = (thick_cm * 0.5) * 0.01
    top_v = [[bm.verts.new(pts[i][j] + nrms[i][j] * ht) for j in range(nv)] for i in range(nu)]
    bot_v = [[bm.verts.new(pts[i][j] - nrms[i][j] * ht) for j in range(nv)] for i in range(nu)]

    v_uv: dict[bmesh.types.BMVert, tuple[float, float]] = {}
    if uv_mode in ("ij", "ji"):
        for i in range(nu):
            tu = i / float(max(1, nu - 1))
            for j in range(nv):
                tv = j / float(max(1, nv - 1))
                uv_val = (tu, 1.0 - tv) if uv_mode == "ij" else (tv, 1.0 - tu)
                v_uv[top_v[i][j]] = uv_val
                v_uv[bot_v[i][j]] = uv_val

    faces = []
    for i in range(nu - 1):
        for j in range(nv - 1):
            faces.append(bm.faces.new((top_v[i][j], top_v[i + 1][j], top_v[i + 1][j + 1], top_v[i][j + 1])))
            faces.append(bm.faces.new((bot_v[i][j], bot_v[i][j + 1], bot_v[i + 1][j + 1], bot_v[i + 1][j])))
    # Stitch all 4 perimeter hems closed!
    for j in range(nv - 1):
        faces.append(bm.faces.new((top_v[0][j], top_v[0][j + 1], bot_v[0][j + 1], bot_v[0][j])))
        faces.append(bm.faces.new((bot_v[nu - 1][j], bot_v[nu - 1][j + 1], top_v[nu - 1][j + 1], top_v[nu - 1][j])))
    for i in range(nu - 1):
        faces.append(bm.faces.new((bot_v[i][0], bot_v[i + 1][0], top_v[i + 1][0], top_v[i][0])))
        faces.append(bm.faces.new((top_v[i][nv - 1], top_v[i + 1][nv - 1], bot_v[i + 1][nv - 1], bot_v[i][nv - 1])))

    for f in faces:
        f.material_index = mat_idx
        f.smooth = smooth
        if uv_lay is not None and cuv_lay is not None:
            f[cuv_lay] = 1
            for lp in f.loops:
                lp[uv_lay].uv = v_uv.get(lp.vert, (0.5, 0.5))
    return faces


def add_uv_disc_ue(
    bm: bmesh.types.BMesh,
    center_ue: tuple[float, float, float],
    radius_cm: float,
    thick_cm: float,
    segs: int,
    mat_idx: int,
    yaw_deg: float = 0.0,
) -> list[bmesh.types.BMFace]:
    """Closed solid circular dial disc with exact 0..1 planar UVs (North = -X_ue, East = -Y_ue at yaw=0)."""
    cx, cy, cz = center_ue
    yr = math.radians(yaw_deg)
    cyw, syw = math.cos(yr), math.sin(yr)
    uv_lay = bm.loops.layers.uv.verify()
    cuv_lay = bm.faces.layers.int.get("custom_uv") or bm.faces.layers.int.new("custom_uv")

    v_ct = bm.verts.new(ue_to_bl(cx, cy, cz + thick_cm))
    v_cb = bm.verts.new(ue_to_bl(cx, cy, cz))
    top_r, bot_r, ring_uv = [], [], []
    for s in range(segs):
        ang = (s / float(segs)) * math.tau
        cu, sv = math.cos(ang), math.sin(ang)
        # Base local UE offsets: North (+sv) -> -X_ue, East (+cu) -> -Y_ue
        dx0, dy0 = -sv * radius_cm, -cu * radius_cm
        dx = dx0 * cyw - dy0 * syw
        dy = dx0 * syw + dy0 * cyw
        top_r.append(bm.verts.new(ue_to_bl(cx + dx, cy + dy, cz + thick_cm)))
        bot_r.append(bm.verts.new(ue_to_bl(cx + dx, cy + dy, cz)))
        ring_uv.append((0.5 + 0.49 * cu, 0.5 + 0.49 * sv))

    faces = []
    for s in range(segs):
        sn = (s + 1) % segs
        ft = bm.faces.new((v_ct, top_r[s], top_r[sn]))
        fb = bm.faces.new((v_cb, bot_r[sn], bot_r[s]))
        fs = bm.faces.new((bot_r[s], bot_r[sn], top_r[sn], top_r[s]))
        for f in (ft, fb, fs):
            f.material_index = mat_idx
            f.smooth = False
            f[cuv_lay] = 1
        ft.loops[0][uv_lay].uv = (0.5, 0.5)
        ft.loops[1][uv_lay].uv = ring_uv[s]
        ft.loops[2][uv_lay].uv = ring_uv[sn]
        fb.loops[0][uv_lay].uv = (0.5, 0.5)
        fb.loops[1][uv_lay].uv = ring_uv[sn]
        fb.loops[2][uv_lay].uv = ring_uv[s]
        for lp in fs.loops:
            lp[uv_lay].uv = (0.04, 0.04)
        faces.extend([ft, fb, fs])
    return faces


# ---------------------------------------------------------------------------
# UV, Winding, 24-Ray BVH AO & Export Pipeline
# ---------------------------------------------------------------------------
def signed_volume_faces(faces) -> float:
    vol = 0.0
    for f in faces:
        if len(f.verts) >= 3:
            v0 = f.verts[0].co
            for i in range(1, len(f.verts) - 1):
                vol += v0.dot(f.verts[i].co.cross(f.verts[i + 1].co)) / 6.0
    return vol


def enforce_outward_winding_and_hash_islands(bm: bmesh.types.BMesh):
    bm.faces.index_update()
    seen = set()
    island_hashes, island_offsets = {}, {}
    isl_idx = 0
    for f in bm.faces:
        if f in seen:
            continue
        st, isl = [f], []
        seen.add(f)
        while st:
            cur = st.pop()
            isl.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf not in seen:
                        seen.add(nf)
                        st.append(nf)
        bmesh.ops.recalc_face_normals(bm, faces=isl)
        bm.normal_update()
        if signed_volume_faces(isl) < 0.0:
            bmesh.ops.reverse_faces(bm, faces=isl)
            bm.normal_update()
        cx = sum(fc.calc_center_median().x for fc in isl) / max(1, len(isl))
        cy = sum(fc.calc_center_median().y for fc in isl) / max(1, len(isl))
        cz = sum(fc.calc_center_median().z for fc in isl) / max(1, len(isl))
        h = hash2(int(round(cx * 37.0 + cz * 19.0)), int(round(cy * 41.0 + isl_idx)), seed=2512)
        ou = hash2(int(round(cx * 53.0)), int(round(cy * 29.0 + cz * 17.0)), seed=419)
        ov = hash2(int(round(cy * 61.0)), int(round(cx * 23.0 - cz * 31.0)), seed=733)
        for fc in isl:
            island_hashes[fc.index] = 0.08 + 0.86 * h
            island_offsets[fc.index] = (ou, ov)
        isl_idx += 1
    return island_hashes, island_offsets


def apply_slot_box_uvs(bm: bmesh.types.BMesh, mat_names: list[str], island_offsets: dict):
    uv_lay = bm.loops.layers.uv.verify()
    cuv_lay = bm.faces.layers.int.get("custom_uv")
    scales = []
    for nm in mat_names:
        if "CryptArchStone" in nm:
            scales.append(2.25)
        elif "Ashlar" in nm:
            scales.append(1.50)
        elif "Iron" in nm or "Brass" in nm or "Gold" in nm:
            scales.append(0.75)
        elif "FloorOak" in nm:
            scales.append(1.55)
        elif "Joinery" in nm or "Oak" in nm or "Heartwood" in nm:
            scales.append(1.15)
        elif "Canvas" in nm:
            scales.append(1.25)
        elif "KilimRug" in nm:
            scales.append(2.20)
        elif "Burlap" in nm or "Blanket" in nm or "Leather" in nm or "Rope" in nm:
            scales.append(0.75)
        elif "Parchment" in nm or "Journal" in nm or "Compass" in nm:
            scales.append(0.80)
        else:
            scales.append(1.00)

    for f in bm.faces:
        if cuv_lay is not None and f[cuv_lay] == 1:
            continue
        nm = mat_names[f.material_index] if f.material_index < len(mat_names) else ""
        sc = scales[f.material_index] if f.material_index < len(scales) else 1.0
        inv = 1.0 / max(0.05, sc)
        ou, ov = island_offsets.get(f.index, (0.0, 0.0)) if ("CryptArchStone" in nm or "Heartwood" in nm) else (0.0, 0.0)
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            p = lp.vert.co
            if az >= ax and az >= ay:
                lp[uv_lay].uv = (p.x * inv + ou, p.y * inv + ov)
            elif ax >= ay:
                lp[uv_lay].uv = (p.y * inv + ou, p.z * inv + ov)
            else:
                lp[uv_lay].uv = (p.x * inv + ou, p.z * inv + ov)


def bake_vertex_colors_and_bvh_ao(
    bm: bmesh.types.BMesh,
    mat_names: list[str],
    island_hashes: dict[int, float],
    ray_dist_m: float = 0.55,
    samples: int = 20,
    z_mud_max_m: float = 0.45,
):
    bm.verts.index_update()
    bm.faces.index_update()
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    bvh = BVHTree.FromBMesh(bm)
    vc_lay = bm.loops.layers.color.verify()

    golden = math.pi * (3.0 - math.sqrt(5.0))
    hemi = []
    for k in range(samples):
        z = 0.14 + 0.84 * ((k + 0.5) / samples)
        r = math.sqrt(max(0.0, 1.0 - z * z))
        ang = k * golden
        hemi.append((r * math.cos(ang), r * math.sin(ang), z))

    crypt_slots  = {i for i, nm in enumerate(mat_names) if "CryptArchStone" in nm}
    step_slots   = {i for i, nm in enumerate(mat_names) if "SteppingStone" in nm}
    iron_slots   = {i for i, nm in enumerate(mat_names) if "Iron" in nm}
    canvas_slots = {i for i, nm in enumerate(mat_names) if "Canvas" in nm}

    vert_ao = {}
    for v in bm.verts:
        n = v.normal
        if n.length < 1e-5:
            vert_ao[v.index] = 0.88
            continue
        n = n.normalized()
        ref = Vector((1.0, 0.0, 0.0)) if abs(n.x) < 0.85 else Vector((0.0, 1.0, 0.0))
        t1 = (ref - n * ref.dot(n)).normalized()
        t2 = n.cross(t1).normalized()
        origin = v.co + n * 0.004
        occ = 0.0
        for hx, hy, hz in hemi:
            d = (t1 * hx + t2 * hy + n * hz).normalized()
            hit_loc, _, _, hit_dist = bvh.ray_cast(origin, d, ray_dist_m)
            if hit_loc is not None:
                occ += 1.0 - (hit_dist / ray_dist_m) * 0.55
        vert_ao[v.index] = max(0.24, min(1.0, 1.0 - (occ / samples) * 0.78))

    for f in bm.faces:
        mi = f.material_index
        area_m2 = f.calc_area()
        is_chamfer = area_m2 < 0.018
        h_blk = island_hashes.get(f.index, 0.45)

        for lp in f.loops:
            p = lp.vert.co
            ao = vert_ao.get(lp.vert.index, 0.88)
            if mi in crypt_slots:
                edge_code = 0.88 if is_chamfer else 0.50
                lp[vc_lay] = (clamp01(ao), clamp01(h_blk), edge_code, 1.0)
            elif mi in step_slots:
                # VC.r = mud-edge blend (0 on flat top face, 1 on side/chamfer edges!), VC.g = per-stone tone hash, VC.b = BVH AO!
                edge_mud = clamp01(1.0 - smoothstep(0.62, 0.96, f.normal.z))
                lp[vc_lay] = (edge_mud, clamp01(h_blk), clamp01(ao), 1.0)
            elif mi in iron_slots:
                g_val = clamp01((0.76 if is_chamfer else 0.50) + smoothstep(0.6, 2.5, p.z) * 0.16)
                lp[vc_lay] = (0.24, g_val, clamp01(ao), 0.0)
            elif mi in canvas_slots:
                # VC.r = lower mud-splash grime weight (Z < z_mud_max_m), VC.g = seam/ridge wear, VC.b = BVH AO!
                mud_w = smoothstep(z_mud_max_m, -0.04, p.z)
                ridge_w = smoothstep(2.40, 3.15, p.z)
                lp[vc_lay] = (clamp01(mud_w), clamp01(ridge_w), clamp01(ao), 1.0)
            else:
                lp[vc_lay] = (clamp01(h_blk), 0.50, clamp01(ao), 1.0)


def export_bmesh_to_fbx(bm: bmesh.types.BMesh, name: str, mat_names: list[str], fbx_path: Path, z_mud_max_m: float = 0.45) -> dict:
    island_hashes, island_offsets = enforce_outward_winding_and_hash_islands(bm)
    bm.normal_update()
    apply_slot_box_uvs(bm, mat_names, island_offsets)
    bake_vertex_colors_and_bvh_ao(bm, mat_names, island_hashes, z_mud_max_m=z_mud_max_m)

    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bm.normal_update()

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for mname in mat_names:
        mat = bpy.data.materials.get(mname) or bpy.data.materials.new(mname)
        me.materials.append(mat)
    me.update()

    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_tspace=True,
        bake_anim=False,
        add_leaf_bones=False,
        colors_type="SRGB",
    )

    me.calc_loop_triangles()
    xs = [v.co.x * 100.0 for v in me.vertices]
    ys = [-v.co.y * 100.0 for v in me.vertices]
    zs = [v.co.z * 100.0 for v in me.vertices]
    info = {
        "name": name,
        "fbx": str(fbx_path),
        "tris": len(me.loop_triangles),
        "verts": len(me.vertices),
        "slots": mat_names,
        "min_cm": [round(min(xs), 1), round(min(ys), 1), round(min(zs), 1)],
        "max_cm": [round(max(xs), 1), round(max(ys), 1), round(max(zs), 1)],
    }
    print(f"[CAMP_V2] {name:34s} | tris={info['tris']:6d} | bounds={info['min_cm']}..{info['max_cm']}", flush=True)
    return info


# ---------------------------------------------------------------------------
# 1. Carved 2-Tier Gothic Circular Shrine Dais (replaces ugly SM_ChapelShrineRockPedestal!)
#    Actor placed at (0, 0, -8.0): local Z = +34.0 -> world Z_top = +26.0 cm (exact match to ShrineAnchorLocation!)
# ---------------------------------------------------------------------------
def build_shrine_dais_v2() -> dict:
    # Slots: 0=CryptArchStone, 1=Ashlar, 2=ForgedGothicIron, 3=AgedBrass
    bm = bmesh.new()
    rng = random.Random(2501)

    # Solid recessed core drum buried deep below terrain (Z_local = -14..+32.2 cm) -> zero gaps between paving slabs!
    add_lathe_ue(bm, (0, 0, 0), [(224.0, -14.0), (222.0, 12.0), (190.0, 13.5), (186.0, 31.8), (180.0, 32.5)], segs=32, mat_idx=1, smooth=False)

    # Tier 1 (Lower Step, Z_top = +16.5 cm): 28 individually beveled dressed radial limestone blocks (R = 186..226 cm)!
    n_t1 = 28
    for i in range(n_t1):
        ang_deg = i * (360.0 / n_t1)
        ang = math.radians(ang_deg)
        r_mid = 205.0
        dz = rng.uniform(-0.45, 0.45)
        add_box_ue(
            bm, (r_mid * math.cos(ang), r_mid * math.sin(ang), 6.5 + dz),
            (41.5, 44.8, 19.5), rot_pyr_deg=(rng.uniform(-0.3, 0.3), ang_deg, rng.uniform(-0.3, 0.3)),
            mat_idx=0, bevel_cm=1.35,
        )

    # Tier 2 Outer Coping Ring (Upper Step, Z_top = +33.8 cm -> world +25.8 cm): 24 dressed beveled Gothic coping slabs (R = 148..190 cm)!
    n_t2 = 24
    for i in range(n_t2):
        ang_deg = i * (360.0 / n_t2) + 7.5
        ang = math.radians(ang_deg)
        r_mid = 168.5
        dz = rng.uniform(-0.35, 0.35)
        add_box_ue(
            bm, (r_mid * math.cos(ang), r_mid * math.sin(ang), 23.8 + dz),
            (42.0, 42.6, 19.8), rot_pyr_deg=(rng.uniform(-0.25, 0.25), ang_deg, rng.uniform(-0.25, 0.25)),
            mat_idx=0, bevel_cm=1.35,
        )

    # Tier 2 Inner Paving Mosaic Ring (R = 88..147 cm, Z_top = +34.0 cm -> world +26.0 cm): 18 individual dressed flagstones!
    n_in = 18
    for i in range(n_in):
        ang_deg = i * (360.0 / n_in)
        ang = math.radians(ang_deg)
        r_mid = 117.5
        dz = rng.uniform(-0.22, 0.22)
        add_box_ue(
            bm, (r_mid * math.cos(ang), r_mid * math.sin(ang), 30.8 + dz),
            (58.0, 39.5, 6.4), rot_pyr_deg=(0.0, ang_deg, 0.0),
            mat_idx=0, bevel_cm=0.95,
        )

    # Center Octagonal Altar Sanctuary Core (top at Z=31.8 cm -> 2.3 cm below radial slabs, ZERO aerial z-fighting!)
    add_lathe_ue(bm, (0, 0, 0), [(91.0, 27.0), (89.0, 31.8)], segs=16, mat_idx=1, smooth=False)
    # 8 Beveled Radial Sanctuary Slabs + Central Capstone (Z_top = +34.1 cm -> world +26.1 cm!)
    add_lathe_ue(bm, (0, 0, 0), [(34.0, 31.2), (32.0, 34.15)], segs=8, mat_idx=0, smooth=False)
    for i in range(8):
        ang_deg = i * 45.0 + 22.5
        ang = math.radians(ang_deg)
        add_box_ue(
            bm, (56.0 * math.cos(ang), 56.0 * math.sin(ang), 32.1),
            (54.0, 44.0, 4.0), rot_pyr_deg=(0.0, ang_deg, 0.0), mat_idx=0, bevel_cm=0.8,
        )

    # Inlaid Forged-Iron & Aged-Brass Celestial Compass Ring framing the inner sanctuary (R = 90 cm & R = 147 cm, flush proud +0.6 cm!)
    for r_ring, rw, mi in ((90.0, 2.8, 2), (147.0, 3.2, 2), (93.8, 1.4, 3), (143.2, 1.4, 3)):
        add_lathe_ue(
            bm, (0, 0, 33.8),
            [(r_ring - rw * 0.5, -0.8), (r_ring + rw * 0.5, -0.8), (r_ring + rw * 0.4, 0.65), (r_ring - rw * 0.4, 0.65)],
            segs=48, mat_idx=mi, smooth=True, close_profile_loop=True,
        )
    # 8 Forged-Iron Gothic Compass Rays & Corner Medallion Bosses along the outer dais step
    for i in range(8):
        ang_deg = i * 45.0
        ang = math.radians(ang_deg)
        add_beam_ue(
            bm,
            (92.0 * math.cos(ang), 92.0 * math.sin(ang), 34.15),
            (145.5 * math.cos(ang), 145.5 * math.sin(ang), 34.15),
            2.4, 0.9, mat_idx=2, bevel_cm=0.2,
        )
        # Molded Gothic stone plinth block punctuating every 45 deg around the upper rim (low 6 cm decorative stop, walkable!)
        add_box_ue(
            bm, (186.0 * math.cos(ang), 186.0 * math.sin(ang), 25.0),
            (20.0, 20.0, 21.0), rot_pyr_deg=(0.0, ang_deg, 0.0), mat_idx=1, bevel_cm=1.1,
        )
        add_box_ue(
            bm, (186.0 * math.cos(ang), 186.0 * math.sin(ang), 36.2),
            (13.0, 13.0, 2.4), rot_pyr_deg=(0.0, ang_deg + 45.0, 0.0), mat_idx=3, bevel_cm=0.35,
        )

    # Organic weathered perimeter stone skirt blocks feathering the dais base smoothly into the mud!
    for i in range(20):
        ang = (i / 20.0) * math.tau + rng.uniform(-0.08, 0.08)
        rr = rng.uniform(225.0, 242.0)
        add_box_ue(
            bm, (rr * math.cos(ang), rr * math.sin(ang), rng.uniform(-3.0, 1.5)),
            (rng.uniform(22.0, 38.0), rng.uniform(18.0, 32.0), rng.uniform(7.0, 12.0)),
            rot_pyr_deg=(rng.uniform(-4.0, 4.0), math.degrees(ang) + rng.uniform(-25, 25), rng.uniform(-4.0, 4.0)),
            mat_idx=0, bevel_cm=1.2,
        )

    return export_bmesh_to_fbx(
        bm, "SM_HM_Camp_ShrineDais_V2",
        ["CryptArchStone", "Ashlar", "ForgedGothicIron", "AgedBrass"],
        OUT_DIR / "SM_HM_Camp_ShrineDais_V2.fbx",
    )


# ---------------------------------------------------------------------------
# 2. Terrain-Hugging Broken Flagstone Courtyard Stepping Paths (SM_HM_Camp_CourtyardPath_V2)
#    Seamlessly feathers East Gate Paving (X=960) -> Central Dais -> Tents -> Campfire -> Spawn!
# ---------------------------------------------------------------------------
def build_courtyard_path_v2(terrain_bvh: BVHTree | None) -> dict:
    bm = bmesh.new()
    rng = random.Random(2502)

    def add_flagstone_at(x: float, y: float, sx: float, sy: float, yaw_deg: float, proud_cm: float = 2.0):
        # Skip inside Shrine Dais R < 236 cm or inside Campfire center R < 95 cm from (-445,-255)
        if math.hypot(x, y) < 238.0:
            return
        if math.hypot(x - (-445.0), y - (-255.0)) < 105.0:
            return
        z_g = sample_terrain_z_ue(terrain_bvh, x, y, fallback_z=-4.0)
        thick = 11.0
        add_box_ue(
            bm, (x, y, z_g + proud_cm - thick * 0.5),
            (sx, sy, thick),
            rot_pyr_deg=(rng.uniform(-1.2, 1.2), yaw_deg, rng.uniform(-1.2, 1.2)),
            mat_idx=0, bevel_cm=1.25,
        )

    # A) Feathering apron breaking up the razor-straight East Gate Flagstone cutoff at X = 960, Y in [-240..+240]!
    for row_x in (955.0, 895.0, 835.0, 770.0, 700.0, 625.0, 545.0, 465.0, 385.0, 305.0):
        t_fade = clamp01((row_x - 280.0) / 680.0)  # dense near gate, gently broken-up toward shrine!
        n_across = 5 if row_x > 780 else (4 if row_x > 550 else 3)
        half_w = lerp(110.0, 210.0, t_fade)
        for j in range(n_across):
            u = (j / max(1, n_across - 1)) * 2.0 - 1.0 if n_across > 1 else 0.0
            px = row_x + rng.uniform(-16.0, 16.0)
            py = u * half_w + rng.uniform(-22.0, 22.0)
            if row_x < 780.0 and rng.random() < 0.22:
                continue
            sx = rng.uniform(52.0, 76.0)
            sy = rng.uniform(56.0, 84.0)
            add_flagstone_at(px, py, sx, sy, rng.uniform(-14.0, 14.0), proud_cm=rng.uniform(1.1, 1.85))

    # B) Stepping-stone paths radiating from Shrine Dais -> Workshop Tent, Quartermaster Tent, Campfire & PlayerSpawn!
    paths = [
        # Spawn (-820,-40) -> West side of Shrine Dais (-255,-15)
        [(-760, -35), (-650, -30), (-545, -22), (-445, -18), (-345, -15), (-268, -10)],
        # Shrine Dais -> Workshop Tent front opening (-485, 315)
        [(-185, 175), (-255, 225), (-330, 275), (-405, 325), (-470, 360)],
        # Shrine Dais -> Quartermaster Tent front opening (165, -525)
        [(85, -245), (115, -330), (145, -415), (180, -490), (225, -565)],
        # Shrine Dais -> Campfire hearth (-445, -255)
        [(-195, -145), (-265, -185), (-335, -220)],
    ]
    for pts in paths:
        for idx, (px, py) in enumerate(pts):
            # Main stepping stone + occasional companion side cobble
            yaw = rng.uniform(-22.0, 22.0)
            if idx + 1 < len(pts):
                yaw = math.degrees(math.atan2(pts[idx + 1][1] - py, pts[idx + 1][0] - px)) + rng.uniform(-12, 12)
            add_flagstone_at(px + rng.uniform(-12, 12), py + rng.uniform(-12, 12), rng.uniform(56, 76), rng.uniform(48, 68), yaw, proud_cm=rng.uniform(1.1, 1.85))
            if rng.random() < 0.65:
                ang_s = math.radians(yaw + 90.0 * (1 if idx % 2 == 0 else -1))
                add_flagstone_at(
                    px + math.cos(ang_s) * rng.uniform(48, 66),
                    py + math.sin(ang_s) * rng.uniform(48, 66),
                    rng.uniform(30, 46), rng.uniform(28, 42), yaw + rng.uniform(-25, 25), proud_cm=rng.uniform(0.9, 1.6),
                )

    return export_bmesh_to_fbx(
        bm, "SM_HM_Camp_CourtyardPath_V2",
        ["SteppingStone"],
        OUT_DIR / "SM_HM_Camp_CourtyardPath_V2.fbx",
    )


# ---------------------------------------------------------------------------
# 3 & 4. High-Craft Watertight Gothic Expedition Tents (Workshop & Quartermaster)
#    Exact 1:1 drop-in footprints, floor Z_top=+6.4 cm, front opening +X, ZERO roof holes, ZERO z-fighting!
# ---------------------------------------------------------------------------
def build_expedition_tent_v2(
    name: str,
    hx: float,          # half-length along X (Workshop=220, QM=192)
    hy: float,          # half-width along Y (Workshop=255, QM=225)
    eave_z: float,      # wall height at eaves (Workshop=194, QM=190)
    ridge_z: float,     # roof peak height (Workshop=320, QM=314)
    porch_ext: float,   # front porch overhang along +X (Workshop=85, QM=70)
    side_awning_y: float,  # extra +Y side supply awning width (Workshop=0, QM=158)
    canvas_slot_name: str,
    is_workshop: bool,
) -> dict:
    # Slots:
    #   0 = Canvas (M_HM_Camp_Canvas_Workshop_V2 / Quartermaster_V2)
    #   1 = DarkJoinery (MI_TavernV2_DarkJoinery - chamfered oak poles & rafters)
    #   2 = TentRope (M_StableWeatheredRope)
    #   3 = ForgedGothicIron (M_HM_V8_ForgedGothicIron - pole brackets, ridge straps, lantern hook, tools)
    #   4 = LeatherGear (M_HM_Camp_LeatherGear_V2 - corner reinforcement patches & tie straps)
    #   5 = FloorOak (M_TavernV2_FloorOak - dark aged plank deck!)
    #   6 = AccentWool (M_HM_Camp_WoolBlanket_V2 - tent interior rug / cloth rolls)
    bm = bmesh.new()
    rng = random.Random(2510 if is_workshop else 2520)

    floor_z = 6.4  # Exact match to original FloorOak top (+6.4 cm)!

    # --- A) Elevated Weathered Oak Plank Floor Deck (Z = -26 .. +6.4 cm -> buried cleanly on sloped mud!) ---
    # Perimeter timber sleeper sill skirt (deeply grounded!)
    add_box_ue(bm, (0.0, 0.0, -9.8), (hx * 2.0 - 6.0, hy * 2.0 - 6.0, 30.0), mat_idx=1, bevel_cm=0.8)
    # Individual beveled floorboards running along X with realistic 0.5 cm micro-gaps & subtle height variation!
    n_planks = 20 if is_workshop else 18
    plank_w = (hy * 2.0 - 14.0) / float(n_planks)
    for pi in range(n_planks):
        py = -hy + 7.0 + (pi + 0.5) * plank_w
        dz = rng.uniform(-0.18, 0.18)
        add_box_ue(bm, (0.0, py, floor_z - 1.6 + dz), (hx * 2.0 - 10.0, plank_w - 0.55, 3.2), mat_idx=5, bevel_cm=0.25)
    # Threshold entry step beam at +X front entrance
    add_box_ue(bm, (hx - 2.0, 0.0, floor_z - 1.2), (16.0, hy * 1.4, 4.4), mat_idx=1, bevel_cm=0.6)

    # --- B) Chamfered Oak Structural Timber Frame + Forged-Iron Corner Brackets & Bolted Straps! ---
    # 3 Ridge Posts (Back -hx, Mid 0, Front +hx? NO — keep front doorway open! Back -hx + Porch Front Flanks!)
    # Back center king-post (X = -hx + 6, Y = 0)
    add_cylinder_ue(bm, (-hx + 6.0, 0.0, -20.0), (-hx + 6.0, 0.0, ridge_z - 5.0), 5.6, 4.8, segs=8, mat_idx=1, smooth=False)
    # Main Ridge Beam spanning from Back Wall (-hx - 14) out over Front Porch (+hx + porch_ext - 4)! (dropped -10 cm so NEVER pokes through roof canvas!)
    add_beam_ue(bm, (-hx - 14.0, 0.0, ridge_z - 10.5), (hx + porch_ext - 4.0, 0.0, ridge_z - 10.5), 9.0, 10.5, mat_idx=1, bevel_cm=0.6)
    # Forged-iron ridge-cap strap brackets + hanging lantern iron ring at X = 0!
    for rx in (-hx + 6.0, 0.0, hx - 6.0):
        add_box_ue(bm, (rx, 0.0, ridge_z - 10.5), (12.0, 11.4, 12.2), mat_idx=3, bevel_cm=0.3)
    # Forged-iron hanging hook drop rod beneath ridge center (Z = ridge_z - 15 -> ridge_z - 32) so lantern hangs CLEANLY below wood!
    add_cylinder_ue(bm, (0.0, 0.0, ridge_z - 15.0), (0.0, 0.0, ridge_z - 32.0), 1.4, 1.1, segs=8, mat_idx=3, smooth=False)
    add_lathe_ue(bm, (0.0, 0.0, ridge_z - 35.0), [(3.2, -1.2), (4.4, 0.0), (3.2, 1.2), (2.2, 0.0)], segs=12, mat_idx=3, smooth=True, close_profile_loop=True, rot_pyr_deg=(90.0, 0.0, 0.0))

    # Side Wall Eave Beams + 3 Pairs of Chamfered Side Uprights + Diagonal Knee Braces + Roof Rafters!
    x_posts = [-hx + 6.0, 0.0, hx - 6.0]
    for sy in (-1.0, 1.0):
        ey = sy * (hy - 6.0)
        # Continuous eave plate beam (dropped cleanly beneath canvas eave!)
        add_beam_ue(bm, (-hx - 8.0, ey, eave_z - 9.0), (hx + porch_ext - 6.0, ey, eave_z - 9.0), 7.2, 8.0, mat_idx=1, bevel_cm=0.5)
        for px in x_posts:
            # Side vertical post
            add_cylinder_ue(bm, (px, ey, -22.0), (px, ey, eave_z - 9.0), 5.0, 4.4, segs=8, mat_idx=1, smooth=False)
            # Forged-iron post-to-eave strap & ground iron shoe
            add_box_ue(bm, (px, ey, eave_z - 9.5), (10.5, 10.0, 10.5), mat_idx=3, bevel_cm=0.3)
            add_box_ue(bm, (px, ey, floor_z + 3.5), (12.0, 12.0, 9.0), mat_idx=3, bevel_cm=0.3)
            # Sloped roof rafter recessed -9 cm beneath roof canvas sag -> ZERO timber poking through outer canvas!
            add_beam_ue(bm, (px, ey, eave_z - 9.5), (px, 0.0, ridge_z - 11.0), 6.2, 7.0, mat_idx=1, bevel_cm=0.45)
        # Front porch outer awning posts (+hx + porch_ext - 10)
        px_f = hx + porch_ext - 10.0
        add_cylinder_ue(bm, (px_f, ey, -22.0), (px_f, ey, eave_z - 9.5), 4.4, 3.8, segs=8, mat_idx=1, smooth=False)
        add_box_ue(bm, (px_f, ey, eave_z - 10.0), (9.0, 9.0, 8.5), mat_idx=3, bevel_cm=0.25)
        add_beam_ue(bm, (px_f, ey, eave_z - 9.5), (px_f, 0.0, ridge_z - 11.0), 5.2, 6.2, mat_idx=1, bevel_cm=0.4)
        # Diagonal forged-iron-bolted knee braces at front entrance
        add_beam_ue(bm, (hx - 6.0, ey, eave_z - 46.0), (hx - 6.0, sy * (hy - 48.0), eave_z + 10.0), 5.0, 5.0, mat_idx=1, bevel_cm=0.35)

    # --- C) WATERTIGHT CATENARY-DRAPED DOUBLE-WALLED CANVAS ROOF & SIDE WALLS (ZERO HOLES, ZERO Z-FIGHTING!) ---
    # Helper for organic roof sag between rafters (sags gently between x_posts, stays cleanly ABOVE all wooden rafters!)
    def roof_z_at(lx: float, ly: float) -> float:
        abs_y = abs(ly)
        t_y = clamp01(abs_y / max(1.0, hy + 8.0))
        z_lin = lerp(ridge_z + 2.0, eave_z + 2.0, t_y)
        span_y = math.sin(t_y * math.pi)
        rafter_wave = abs(math.sin(((lx + hx) / max(1.0, hx)) * math.pi))
        sag = 5.2 * span_y * (0.40 + 0.60 * rafter_wave)
        ripple = 0.65 * math.sin(lx * 0.055 + ly * 0.04) * span_y
        return z_lin - sag + ripple

    # C1) Main Pitched Roof Canopy (22 x 19 smooth thick solid grid, 2.8 cm thick!)
    nu_r, nv_r = 22, 19
    roof_grid = []
    for iu in range(nu_r):
        tu = iu / float(nu_r - 1)
        lx = lerp(-hx - 16.0, hx + porch_ext + 4.0, tu)
        row = []
        for iv in range(nv_r):
            tv = iv / float(nv_r - 1)
            ly = lerp(-hy - 14.0, hy + 14.0, tv)
            lz = roof_z_at(lx, ly)
            # Flared scalloped eave valance on free eaves ONLY (skip +Y edge when Quartermaster awning attaches cleanly underneath!)
            if iv == 0 or (iv == nv_r - 1 and side_awning_y <= 10.0):
                lz -= 9.0 + 1.5 * math.sin(lx * 0.08)
            row.append((lx, ly, lz))
        roof_grid.append(row)
    add_thick_surface_grid_ue(bm, roof_grid, thick_cm=2.8, mat_idx=0, smooth=True)

    # Reinforced Leather Ridge Cap Strip + Gable Peak Leather Patches (adds crisp craftsmanship detail!)
    ridge_grid = []
    for iu in range(16):
        lx = lerp(-hx - 16.5, hx + porch_ext + 4.5, iu / 15.0)
        row = []
        for ly in (-14.0, -6.0, 0.0, 6.0, 14.0):
            row.append((lx, ly, roof_z_at(lx, ly) + 1.6))
        ridge_grid.append(row)
    add_thick_surface_grid_ue(bm, ridge_grid, thick_cm=1.2, mat_idx=4, smooth=True)

    # C2) Left (-Y) & Right (+Y) Draped Vertical Canvas Side Walls (Z = -24 cm deep buried skirt -> eave_z + 3 cm tucked into roof!)
    for sy in (-1.0, 1.0):
        wall_grid = []
        nu_w, nv_w = 18, 12
        for iu in range(nu_w):
            tu = iu / float(nu_w - 1)
            lx = lerp(-hx - 2.0, hx + 2.0, tu)
            z_top = roof_z_at(lx, sy * (hy - 1.5)) + 2.5
            row = []
            for iv in range(nv_w):
                tv = iv / float(nv_w - 1)
                lz = lerp(-24.0, z_top, tv)
                # Subtle organic inward wind-billow mid-wall & flared buried bottom mud skirt!
                billow = -4.2 * math.sin(tv * math.pi) * (0.4 + 0.6 * abs(math.sin(tu * math.pi * 2.0)))
                skirt_flare = 8.0 * ((1.0 - tv) ** 3.2)
                ly = sy * (hy - 1.0 + billow + skirt_flare)
                row.append((lx, ly, lz))
            wall_grid.append(row)
        add_thick_surface_grid_ue(bm, wall_grid, thick_cm=2.0, mat_idx=0, smooth=True)

    # C3) Back Gable Wall (X = -hx, full height from Z=-24 right up into the pitched roof ridge -> 100% WATERTIGHT!)
    back_grid = []
    nu_b, nv_b = 17, 12
    for iu in range(nu_b):
        tu = iu / float(nu_b - 1)
        ly = lerp(-hy - 1.0, hy + 1.0, tu)
        z_top = roof_z_at(-hx, ly) + 3.0
        row = []
        for iv in range(nv_b):
            tv = iv / float(nv_b - 1)
            lz = lerp(-24.0, z_top, tv)
            billow = 3.6 * math.sin(tv * math.pi) * math.sin(tu * math.pi)
            skirt_flare = -7.5 * ((1.0 - tv) ** 3.0)
            lx = -hx + billow + skirt_flare
            row.append((lx, ly, lz))
        back_grid.append(row)
    add_thick_surface_grid_ue(bm, back_grid, thick_cm=2.0, mat_idx=0, smooth=True)

    # C4) Front Entrance Sculpted Tied-Back Curtain Flaps + Upper Gable Valance (X = +hx, wide welcoming walk-in!)
    # Upper triangular gable valance cleanly sealing top of doorway (from Z = eave_z - 8 up to roof ridge!)
    val_grid = []
    for iu in range(15):
        tu = iu / float(14)
        ly = lerp(-hy + 2.0, hy - 2.0, tu)
        z_top = roof_z_at(hx, ly) + 2.5
        z_bot = eave_z - 12.0 + 36.0 * math.sin(tu * math.pi)
        row = []
        for iv in range(5):
            tv = iv / 4.0
            row.append((hx + 1.5 * math.sin(tv * math.pi), ly, lerp(z_bot, z_top, tv)))
        val_grid.append(row)
    add_thick_surface_grid_ue(bm, val_grid, thick_cm=1.8, mat_idx=0, smooth=True)

    # Sculpted Draped & Tied-Back Entrance Curtain Flaps on Left & Right of doorway (tied with leather straps to front corner posts!)
    for sy in (-1.0, 1.0):
        curt_grid = []
        for iv in range(14):
            tv = iv / 13.0
            lz = lerp(-16.0, eave_z + 2.0, tv)
            # Curtain pinches dramatically outward toward the corner post at waist height (tv ~ 0.45)!
            pinch = math.exp(-((tv - 0.46) ** 2) / 0.045)
            inner_y = sy * lerp(hy * 0.56, hy * 0.88, pinch)
            outer_y = sy * (hy - 1.5)
            row = []
            for iu in range(7):
                tu = iu / 6.0
                ly = lerp(inner_y, outer_y, tu)
                pleat_x = 5.5 * math.sin(tu * math.pi * 3.0) * (0.4 + 0.6 * pinch)
                row.append((hx + 4.0 + pleat_x + 3.0 * pinch, ly, lz))
            curt_grid.append(row)
        add_thick_surface_grid_ue(bm, curt_grid, thick_cm=1.8, mat_idx=0, smooth=True)
        # Leather tie-back belt cinching each gathered curtain flap at Z = 96 cm!
        add_lathe_ue(
            bm, (hx + 5.0, sy * (hy - 14.0), 96.0),
            [(14.0, -2.5), (15.0, 0.0), (14.0, 2.5), (12.0, 0.0)],
            segs=16, mat_idx=4, smooth=True, close_profile_loop=True,
        )

    # C5) Quartermaster +Y Side Supply Awning (tucked cleanly beneath main eave w/ leather weather-flashing -> ZERO dark gap & ZERO z-fighting!)
    if side_awning_y > 10.0:
        aw_y0 = hy - 3.5
        aw_y1 = hy + side_awning_y
        aw_z0 = eave_z - 3.8
        aw_z1 = eave_z - 39.0
        aw_grid = []
        for iu in range(14):
            tu = iu / 13.0
            lx = lerp(-hx - 2.0, hx + 18.0, tu)
            row = []
            for iv in range(10):
                tv = iv / 9.0
                ly = lerp(aw_y0, aw_y1, tv)
                sag = 3.8 * math.sin(tv * math.pi) * (0.45 + 0.55 * abs(math.sin(tu * math.pi * 2.0)))
                lz = lerp(aw_z0, aw_z1, tv) - sag - (5.8 if iv == 9 else 0.0)
                row.append((lx, ly, lz))
            aw_grid.append(row)
        add_thick_surface_grid_ue(bm, aw_grid, thick_cm=2.8, mat_idx=0, smooth=True)
        # Stitched leather waterproof flashing strip overlapping both main roof eave & awning seam seamlessly!
        add_box_ue(bm, (8.0, hy + 8.0, eave_z - 0.1), (hx * 2.0 + 20.0, 20.0, 2.4), rot_pyr_deg=(0.0, 0.0, 18.0), mat_idx=4, bevel_cm=0.35)
        # 3 Oak Awning Support Posts + Recessed Eave Pole (-10 cm beneath canvas -> ZERO poking!) + Iron Caps + Knee Braces
        add_beam_ue(bm, (-hx - 2.0, aw_y1 - 10.0, aw_z1 - 10.5), (hx + 16.0, aw_y1 - 10.0, aw_z1 - 10.5), 5.6, 6.0, mat_idx=1, bevel_cm=0.4)
        for ax in (-hx + 4.0, 8.0, hx + 12.0):
            add_cylinder_ue(bm, (ax, aw_y1 - 10.0, -24.0), (ax, aw_y1 - 10.0, aw_z1 - 10.0), 4.2, 3.6, segs=8, mat_idx=1, smooth=False)
            add_box_ue(bm, (ax, aw_y1 - 10.0, aw_z1 - 10.5), (8.6, 8.6, 8.4), mat_idx=3, bevel_cm=0.25)
            # Guy rope + wooden tent peg anchoring each awning post!
            p0 = (ax, aw_y1 - 6.0, aw_z1 - 9.0)
            p1 = (ax + 12.0, aw_y1 + 52.0, -6.0)
            mid = (0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1]), 0.5 * (p0[2] + p1[2]) - 5.5)
            add_tube_path_ue(bm, [p0, mid, p1], [0.85, 0.85, 0.85], segs=6, mat_idx=2, smooth=True)
            add_cylinder_ue(bm, (p1[0] - 2.0, p1[1] - 4.0, -18.0), (p1[0] + 3.0, p1[1] + 6.0, 14.0), 2.1, 1.5, segs=6, mat_idx=1, smooth=False)

    # --- D) Natural Sagging Hemp Guy-Ropes, Tension Toggles & Angled Oak Tent Stakes around perimeter! ---
    for sy in (-1.0, 1.0):
        if side_awning_y > 10.0 and sy > 0.0:
            continue
        for px in (-hx + 12.0, 0.0, hx - 12.0, hx + porch_ext - 12.0):
            p0 = (px, sy * (hy + 4.0), eave_z - 6.0)
            p1 = (px + (18.0 if px > hx else 0.0), sy * (hy + 66.0), -6.0)
            mid = (0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1]), 0.5 * (p0[2] + p1[2]) - 6.5)
            add_tube_path_ue(bm, [p0, mid, p1], [0.9, 0.9, 0.9], segs=6, mat_idx=2, smooth=True)
            # Wooden rope tension slider toggle
            add_box_ue(bm, (lerp(p0[0], p1[0], 0.72), lerp(p0[1], p1[1], 0.72), lerp(p0[2], p1[2], 0.72) - 4.0), (3.0, 9.0, 3.0), rot_pyr_deg=(0.0, 0.0, sy * 38.0), mat_idx=1, bevel_cm=0.3)
            # Driven angled oak tent peg
            add_cylinder_ue(bm, (p1[0], p1[1] - sy * 5.0, -18.0), (p1[0], p1[1] + sy * 6.0, 15.0), 2.2, 1.6, segs=6, mat_idx=1, smooth=False)
            # Leather corner grommet patch + brass eyelet ring at rope anchor
            add_box_ue(bm, (px, sy * (hy + 1.5), eave_z - 4.5), (15.0, 3.2, 12.0), mat_idx=4, bevel_cm=0.35)
            add_lathe_ue(bm, (px, sy * (hy + 3.2), eave_z - 5.2), [(1.8, -0.5), (2.4, 0.0), (1.8, 0.5), (1.2, 0.0)], segs=10, mat_idx=7, smooth=True, close_profile_loop=True, rot_pyr_deg=(90.0, 0.0, 0.0))

    # --- E) Master-Craft Timber Shelving w/ Braces & Iron Brackets + Exact 0..1 UV 2K Kilim Rug w/ 3D Fringe! ---
    if is_workshop:
        # Back-wall Heavy Oak Expedition Tool Shelf (X = -hx+28, Y = -118..+68 -> 100% clear of Workbench at (0,-85)!)
        # Exact shelf top surfaces in tent local Z: floor_z+20.25 (26.65), floor_z+66.25 (72.65), floor_z+114.25 (120.65), floor_z+156.25 (162.65)
        rx = -hx + 28.0
        shelf_zs = (floor_z + 18.0, floor_z + 64.0, floor_z + 112.0, floor_z + 154.0)
        for sy_p in (-118.0, -25.0, 68.0):
            add_box_ue(bm, (rx, sy_p, floor_z + 78.0), (38.0, 7.0, 156.0), mat_idx=1, bevel_cm=0.45)
            # Forged-iron floor anchor shoe & front L-brackets at every shelf tier!
            add_box_ue(bm, (rx, sy_p, floor_z + 2.6), (40.5, 9.0, 5.2), mat_idx=3, bevel_cm=0.25)
            for sz in shelf_zs:
                add_box_ue(bm, (rx + 18.5, sy_p, sz - 2.8), (3.0, 9.2, 9.2), mat_idx=3, bevel_cm=0.2)
                add_cylinder_ue(bm, (rx + 19.6, sy_p, sz - 4.8), (rx + 21.0, sy_p, sz - 4.8), 1.0, 0.9, segs=6, mat_idx=3, smooth=False)
        for sz in shelf_zs:
            add_box_ue(bm, (rx, -25.0, sz), (40.0, 198.0, 4.5), mat_idx=5, bevel_cm=0.35)
            # Back safety lip strip along rear edge of each shelf
            add_box_ue(bm, (rx - 18.0, -25.0, sz + 3.4), (3.0, 194.0, 3.2), mat_idx=1, bevel_cm=0.2)
        # Diagonal mortised oak knee braces under shelves 2, 3, 4 on both outer bays
        for sz in shelf_zs[1:]:
            for sy_post, s_dir in ((-118.0, 1.0), (-25.0, -1.0), (-25.0, 1.0), (68.0, -1.0)):
                add_beam_ue(bm, (rx + 8.0, sy_post + s_dir * 3.5, sz - 18.0), (rx + 8.0, sy_post + s_dir * 20.0, sz - 2.2), 3.6, 3.6, mat_idx=1, bevel_cm=0.25)
        # 4 Forged-iron J-hooks along the outer upright faces for hanging workshop gear
        for sy_hk in (-121.8, 71.8):
            for hz in (floor_z + 88.0, floor_z + 132.0):
                s_out = -1.0 if sy_hk < 0 else 1.0
                add_tube_path_ue(
                    bm,
                    [(rx + 14.0, sy_hk, hz + 3.0), (rx + 14.0, sy_hk + s_out * 5.5, hz + 1.0), (rx + 14.0, sy_hk + s_out * 7.5, hz - 3.0), (rx + 14.0, sy_hk + s_out * 4.0, hz - 4.2)],
                    [0.9, 0.85, 0.75, 0.65], segs=6, mat_idx=3, smooth=True,
                )
        # 2 Strapped Rolled Waterproof Canvas Tarps on Shelf 3 right w/ concentric spiral-fold cores & aged brass cinch buckles!
        for ti, tz_off in enumerate((0.0, 14.5)):
            t_y0, t_y1 = (-104.0, -40.0) if ti == 0 else (-96.0, -46.0)
            tz_c = floor_z + 121.0 + tz_off
            tx_c = rx + (2.0 if ti == 0 else -1.0)
            add_cylinder_ue(bm, (tx_c, t_y0, tz_c), (tx_c, t_y1, tz_c), 7.6, 7.4, segs=18, mat_idx=0, smooth=True)
            # Layered inner rolled canvas core peeking slightly past each cut end
            add_cylinder_ue(bm, (tx_c, t_y0 - 0.8, tz_c), (tx_c, t_y1 + 0.8, tz_c), 4.6, 4.5, segs=14, mat_idx=4, smooth=True)
            add_cylinder_ue(bm, (tx_c, t_y0 - 1.3, tz_c), (tx_c, t_y1 + 1.3, tz_c), 2.1, 2.0, segs=10, mat_idx=1, smooth=True)
            for ty_b in (lerp(t_y0, t_y1, 0.24), lerp(t_y0, t_y1, 0.76)):
                add_lathe_ue(bm, (tx_c, ty_b, tz_c), [(7.7, -1.6), (8.4, 0.0), (7.7, 1.6), (7.1, 0.0)], segs=16, mat_idx=4, smooth=True, close_profile_loop=True, rot_pyr_deg=(90.0, 0.0, 0.0))
                # Brass buckle resting on the front (+X) side of each leather cinch strap
                add_box_ue(bm, (tx_c + 8.3, ty_b, tz_c + 0.6), (1.4, 3.8, 4.2), mat_idx=7, bevel_cm=0.2)
    else:
        # Quartermaster Interior: Exact 0..1 UV 2K Ornate Gothic-Persian Kilim Rug + 3D Braided Fringe Tassels!
        rug_cx, rug_cy, rug_z = 32.0, 48.0, floor_z + 0.75
        rug_w, rug_h = 224.0, 184.0
        ang_r = math.radians(4.0)
        ca, sa = math.cos(ang_r), math.sin(ang_r)
        rug_grid = []
        for iu in range(12):
            tu = iu / 11.0
            rx_l = lerp(-rug_w * 0.5, rug_w * 0.5, tu)
            row = []
            for iv in range(10):
                tv = iv / 9.0
                ry_l = lerp(rug_h * 0.5, -rug_h * 0.5, tv)
                # Subtle floor-hugging woven wool ripple (0.25 cm max)
                ripple = 0.25 * math.sin(tu * math.pi * 3.0 + tv * 2.0) * math.sin(tu * math.pi) * math.sin(tv * math.pi)
                wx = rug_cx + rx_l * ca - ry_l * sa
                wy = rug_cy + rx_l * sa + ry_l * ca
                row.append((wx, wy, rug_z + ripple))
            rug_grid.append(row)
        add_thick_surface_grid_ue(bm, rug_grid, thick_cm=1.35, mat_idx=6, smooth=True, uv_mode="ji")
        # 26 Hand-knotted 3D braided wool fringe tassels extending past BOTH short ends of the Kilim rug!
        for end_s in (-1.0, 1.0):
            for fi in range(26):
                ft = (fi + 0.5) / 26.0
                ry_l = lerp(-rug_h * 0.48, rug_h * 0.48, ft)
                r0x = end_s * (rug_w * 0.5 - 0.5)
                r1x = end_s * (rug_w * 0.5 + 7.2 + 1.1 * math.sin(fi * 2.3))
                dy_w = 0.8 * math.cos(fi * 1.9)
                p0 = (rug_cx + r0x * ca - ry_l * sa, rug_cy + r0x * sa + ry_l * ca, floor_z + 0.55)
                p1 = (rug_cx + r1x * ca - (ry_l + dy_w) * sa, rug_cy + r1x * sa + (ry_l + dy_w) * ca, floor_z + 0.38)
                add_cylinder_ue(bm, p0, p1, 0.45, 0.30, segs=5, mat_idx=2, smooth=True)

        # Back-corner expedition ledger cabinet w/ diagonal braces, back stop & forged-iron brackets!
        # Exact shelf tops: floor_z+20.0 (26.4), floor_z+60.0 (66.4), floor_z+98.0 (104.4), floor_z+136.0 (142.4)
        rx = -hx + 24.0
        q_zs = (floor_z + 18.0, floor_z + 58.0, floor_z + 96.0, floor_z + 134.0)
        for sy_p in (-24.0, 42.0):
            add_box_ue(bm, (rx, sy_p, floor_z + 68.0), (34.0, 6.5, 136.0), mat_idx=1, bevel_cm=0.4)
            add_box_ue(bm, (rx, sy_p, floor_z + 2.4), (36.5, 8.5, 4.8), mat_idx=3, bevel_cm=0.2)
            for sz in q_zs:
                add_box_ue(bm, (rx + 16.8, sy_p, sz - 2.4), (2.6, 8.2, 8.2), mat_idx=3, bevel_cm=0.18)
        for sz in q_zs:
            add_box_ue(bm, (rx, 9.0, sz), (36.0, 74.0, 4.0), mat_idx=5, bevel_cm=0.35)
            add_box_ue(bm, (rx - 16.0, 9.0, sz + 3.0), (2.6, 70.0, 2.8), mat_idx=1, bevel_cm=0.2)
        for sz in q_zs[1:]:
            for sy_post, s_dir in ((-24.0, 1.0), (42.0, -1.0)):
                add_beam_ue(bm, (rx + 6.0, sy_post + s_dir * 3.0, sz - 15.0), (rx + 6.0, sy_post + s_dir * 16.0, sz - 2.0), 3.0, 3.0, mat_idx=1, bevel_cm=0.2)
        # 3 Tied rolled expedition parchment/canvas tubes on top ledger shelf w/ leather straps
        for ri in range(3):
            ry_t = -8.0 + ri * 9.8
            add_cylinder_ue(bm, (rx - 12.0, ry_t, floor_z + 140.0), (rx + 12.0, ry_t, floor_z + 140.0), 3.8, 3.6, segs=14, mat_idx=0, smooth=True)
            add_lathe_ue(bm, (rx, ry_t, floor_z + 140.0), [(3.9, -1.0), (4.3, 0.0), (3.9, 1.0), (3.5, 0.0)], segs=12, mat_idx=4, smooth=True, close_profile_loop=True, rot_pyr_deg=(0.0, 90.0, 0.0))

    return export_bmesh_to_fbx(
        bm, name,
        [canvas_slot_name, "DarkJoinery", "TentRope", "ForgedGothicIron", "LeatherGear", "FloorOak", "KilimRug", "AgedBrass"],
        OUT_DIR / f"{name}.fbx",
        z_mud_max_m=0.52,
    )


# ---------------------------------------------------------------------------
# 5. Folding Riveted Oak Expedition Field Cot + Brass Grommet Lacing + Stitched Pillow + Strapped Satchel
#    Replaces HM_Tent2_Bedroll (SM_CAV_R8_CampBedroll, exact footprint ~200x105x65 cm!)
# ---------------------------------------------------------------------------
def build_field_cot_v2() -> dict:
    # Slots: 0=DarkJoinery, 1=CanvasQM, 2=WoolBlanket, 3=BurlapSack(pillow), 4=LeatherGear, 5=ForgedGothicIron, 6=AgedBrass, 7=TentRope
    bm = bmesh.new()

    cot_l, cot_w, cot_h = 198.0, 88.0, 42.0
    # 2 Longitudinal oak side rails w/ rounded end-caps + end crossbars
    for sy in (-1.0, 1.0):
        add_beam_ue(bm, (-cot_l * 0.5, sy * cot_w * 0.5, cot_h), (cot_l * 0.5, sy * cot_w * 0.5, cot_h), 6.2, 6.2, mat_idx=0, bevel_cm=0.55)
        for sx in (-1.0, 1.0):
            add_box_ue(bm, (sx * (cot_l * 0.5 + 1.0), sy * cot_w * 0.5, cot_h), (4.2, 7.2, 7.2), mat_idx=5, bevel_cm=0.35)
    for sx in (-1.0, 1.0):
        add_beam_ue(bm, (sx * (cot_l * 0.5 - 6.0), -cot_w * 0.5, cot_h - 1.5), (sx * (cot_l * 0.5 - 6.0), cot_w * 0.5, cot_h - 1.5), 5.5, 5.5, mat_idx=0, bevel_cm=0.45)

    # 3 Pairs of Folding X-Cross Oak Legs w/ Forged-Iron Pivot Bolts, Cross-Straps & Ground Iron Ferrules!
    for lx in (-74.0, 0.0, 74.0):
        add_beam_ue(bm, (lx, -cot_w * 0.48, cot_h - 2.0), (lx,  cot_w * 0.44, 0.0), 5.2, 5.2, mat_idx=0, bevel_cm=0.45)
        add_beam_ue(bm, (lx,  cot_w * 0.48, cot_h - 2.0), (lx, -cot_w * 0.44, 0.0), 5.2, 5.2, mat_idx=0, bevel_cm=0.45)
        # Forged-iron center pivot bolt w/ brass washer & top rail brackets
        add_cylinder_ue(bm, (lx - 4.2, 0.0, cot_h * 0.48), (lx + 4.2, 0.0, cot_h * 0.48), 2.4, 2.4, segs=12, mat_idx=5, smooth=True)
        add_cylinder_ue(bm, (lx - 4.6, 0.0, cot_h * 0.48), (lx + 4.6, 0.0, cot_h * 0.48), 1.4, 1.4, segs=10, mat_idx=6, smooth=True)
        # Forged-iron bottom foot ferrules grounding each leg cleanly onto oak floor
        for sy_f in (-1.0, 1.0):
            add_box_ue(bm, (lx, sy_f * cot_w * 0.43, 2.8), (6.4, 6.4, 5.8), mat_idx=5, bevel_cm=0.25)
            add_box_ue(bm, (lx, sy_f * cot_w * 0.5, cot_h), (10.2, 8.4, 8.4), mat_idx=5, bevel_cm=0.25)
    # Longitudinal forged-iron stabilizer spreader bars tying outer X-legs together
    add_beam_ue(bm, (-74.0, 0.0, cot_h * 0.48), (74.0, 0.0, cot_h * 0.48), 2.4, 2.8, mat_idx=5, bevel_cm=0.2)

    # Taut Sagging Canvas Sleeping Sling stretched between side rails (thick solid grid!)
    c_grid = []
    for iu in range(18):
        lx = lerp(-cot_l * 0.46, cot_l * 0.46, iu / 17.0)
        row = []
        for iv in range(11):
            tv = iv / 10.0
            ly = lerp(-cot_w * 0.47, cot_w * 0.47, tv)
            sag = 3.2 * math.sin(tv * math.pi)
            row.append((lx, ly, cot_h + 2.9 - sag))
        c_grid.append(row)
    add_thick_surface_grid_ue(bm, c_grid, thick_cm=2.0, mat_idx=1, smooth=True)

    # 14 Aged-Brass Eyelets + Laced Hemp Rail Cords securing the canvas sling to both oak side rails!
    for sy in (-1.0, 1.0):
        for gi in range(7):
            gx = lerp(-82.0, 82.0, gi / 6.0)
            # Brass grommet eyelet on canvas edge
            add_lathe_ue(bm, (gx, sy * (cot_w * 0.44), cot_h + 3.6), [(1.1, -0.4), (1.6, 0.0), (1.1, 0.4), (0.7, 0.0)], segs=10, mat_idx=6, smooth=True, close_profile_loop=True)
            # Hemp lash cord looping from eyelet around oak side rail
            add_tube_path_ue(
                bm,
                [
                    (gx - 1.8, sy * (cot_w * 0.44), cot_h + 3.8),
                    (gx - 0.6, sy * (cot_w * 0.54), cot_h + 3.2),
                    (gx + 0.6, sy * (cot_w * 0.54), cot_h - 3.6),
                    (gx + 1.8, sy * (cot_w * 0.44), cot_h - 2.6),
                ],
                [0.62, 0.62, 0.62, 0.62], segs=6, mat_idx=7, smooth=True,
            )

    # Sculpted Multi-Fold Rumpled Heavy Wool Blanket draped across lower 72% of cot & cascading off front flank!
    # Raised cleanly above canvas sling (cot_h + 7.6) with bounded troughs so ZERO canvas poke-through occurs!
    b_grid = []
    for iu in range(24):
        tu = iu / 23.0
        lx = lerp(-cot_l * 0.47, cot_l * 0.25, tu)
        row = []
        for iv in range(18):
            tv = iv / 17.0
            if tv <= 0.72:
                u_w = tv / 0.72
                ly = lerp(-cot_w * 0.49, cot_w * 0.52, u_w)
                rumple = (
                    3.2 * math.sin(tu * math.pi * 2.5 + 0.4) * math.sin(u_w * math.pi)
                    + 1.8 * math.cos(tu * math.pi * 5.2 - u_w * 4.2) * math.sin(u_w * math.pi)
                    + 0.9 * math.sin(tu * math.pi * 9.0 + u_w * 3.0) * math.sin(u_w * math.pi)
                    + (3.8 if tu > 0.86 else 0.0) * math.sin((tu - 0.86) / 0.14 * math.pi)
                )
                lz = max(cot_h + 4.9 - 2.2 * math.sin(u_w * math.pi), cot_h + 7.4 - 2.2 * math.sin(u_w * math.pi) + rumple)
            else:
                t_drop = (tv - 0.72) / 0.28
                ly = cot_w * 0.52 + 3.4 * math.sin(t_drop * math.pi * 0.62) + 2.4 * math.sin(tu * math.pi * 4.8) * t_drop
                lz = lerp(cot_h + 5.8, cot_h - 22.0, t_drop) - 2.4 * abs(math.sin(tu * math.pi * 3.2)) * t_drop
            row.append((lx, ly, lz))
        b_grid.append(row)
    add_thick_surface_grid_ue(bm, b_grid, thick_cm=2.6, mat_idx=2, smooth=True)

    # Plump Sculpted Pinched-Corner Stitched Linen Pillow w/ Center Head-Dent & Perimeter Piping Seam!
    p_cx, p_cy, p_cz = 65.0, 2.0, cot_h + 6.4
    p_grid = []
    for iu in range(16):
        tu = iu / 15.0
        ux = (tu - 0.5) * 2.0
        row = []
        for iv in range(16):
            tv = iv / 15.0
            vy = (tv - 0.5) * 2.0
            # Pinched pillow corners pull gently outward while sides bulge plumply
            corner_pinch = 1.0 + 0.10 * (ux * ux * vy * vy)
            lx = p_cx + ux * 19.5 * corner_pinch
            ly = p_cy + vy * 28.5 * corner_pinch
            puff = math.sin(tu * math.pi) * math.sin(tv * math.pi)
            dent = -3.4 * math.exp(-((tu - 0.5) ** 2 + (tv - 0.5) ** 2) / 0.055)
            crease = 0.75 * math.sin(tu * math.pi * 5.0) * math.sin(tv * math.pi)
            lz = p_cz + 9.2 * (puff ** 0.66) + dent + crease
            row.append((lx, ly, lz))
        p_grid.append(row)
    add_thick_surface_grid_ue(bm, p_grid, thick_cm=3.8, mat_idx=3, smooth=True)
    # Stitched braided piping seam tracing all 4 edges of the pillow
    piping_pts = []
    for k in range(24):
        ang = (k / 24.0) * math.tau
        ca, sa = math.cos(ang), math.sin(ang)
        # Superellipse contour for realistic stitched pillow hem
        sx = math.copysign(abs(ca) ** 0.45, ca) * 20.6
        sy = math.copysign(abs(sa) ** 0.45, sa) * 29.6
        piping_pts.append((p_cx + sx, p_cy + sy, p_cz + 0.8 + 0.7 * abs(ca * sa)))
    piping_pts.append(piping_pts[0])
    add_tube_path_ue(bm, piping_pts, [0.55] * len(piping_pts), segs=6, mat_idx=7, smooth=True)

    # Multi-Part Handcrafted Leather Expedition Satchel w/ Overhanging Flap, Twin Buckled Straps, Side Pouches & Handle!
    sat_rot = (4.0, 14.0, -5.0)
    sat_c = (-77.0, -14.0, cot_h + 13.0)
    # Main gusseted leather satchel body
    add_box_ue(bm, sat_c, (22.0, 36.0, 17.0), rot_pyr_deg=sat_rot, mat_idx=4, bevel_cm=2.8, smooth=True)
    # Overhanging curved front leather storm flap
    add_box_ue(bm, (-75.2, -14.0, cot_h + 19.2), (24.5, 37.8, 5.2), rot_pyr_deg=sat_rot, mat_idx=4, bevel_cm=1.6, smooth=True)
    add_box_ue(bm, (-65.6, -11.6, cot_h + 14.2), (3.2, 36.6, 11.2), rot_pyr_deg=sat_rot, mat_idx=4, bevel_cm=1.0, smooth=True)
    # Twin side gusset utility pockets
    for sy_g in (-32.5, 4.5):
        add_box_ue(bm, (-77.0 + (2.4 if sy_g < -14 else -2.4), sy_g, cot_h + 11.5), (14.5, 4.5, 11.5), rot_pyr_deg=sat_rot, mat_idx=4, bevel_cm=1.2, smooth=True)
    # Twin leather cinch straps + Aged-Brass Roller Buckles & Rivet Studs!
    for dy_s in (-10.0, 10.0):
        sy_s = -14.0 + dy_s
        add_box_ue(bm, (-76.5 - dy_s * 0.24, sy_s, cot_h + 13.6), (25.6, 3.2, 19.4), rot_pyr_deg=sat_rot, mat_idx=4, bevel_cm=0.35)
        # Aged-brass buckle frame & keeper on front face
        add_box_ue(bm, (-64.2 - dy_s * 0.24, sy_s + 2.8, cot_h + 10.8), (1.8, 4.4, 4.6), rot_pyr_deg=sat_rot, mat_idx=6, bevel_cm=0.2)
    # Arched stitched leather carry handle on top of flap
    add_tube_path_ue(
        bm,
        [(-76.0, -21.0, cot_h + 21.8), (-76.5, -18.5, cot_h + 26.2), (-77.0, -14.0, cot_h + 27.6), (-77.5, -9.5, cot_h + 26.2), (-78.0, -7.0, cot_h + 21.8)],
        [1.1, 1.15, 1.2, 1.15, 1.1], segs=8, mat_idx=4, smooth=True,
    )
    # Brass D-rings anchoring handle ends
    for h_pt in ((-76.0, -21.0, cot_h + 22.0), (-78.0, -7.0, cot_h + 22.0)):
        add_lathe_ue(bm, h_pt, [(1.2, -0.35), (1.7, 0.0), (1.2, 0.35), (0.8, 0.0)], segs=10, mat_idx=6, smooth=True, close_profile_loop=True)

    return export_bmesh_to_fbx(
        bm, "SM_HM_Camp_FieldCot_V2",
        ["DarkJoinery", "CanvasQM", "WoolBlanket", "LinenPillow", "LeatherGear", "ForgedGothicIron", "AgedBrass", "TentRope"],
        OUT_DIR / "SM_HM_Camp_FieldCot_V2.fbx",
    )


# ---------------------------------------------------------------------------
# 6. Realistic Slumped Burlap Grain Sacks + Strapped Leather Expedition Trunk + Oilcloth Roll
#    Replaces ugly clay-blob SM_Warehouse_SackBaleStack (HM_Tent2_Sacks)!
# ---------------------------------------------------------------------------
def add_sculpted_burlap_sack_ue(
    bm: bmesh.types.BMesh,
    base_ue: tuple[float, float, float],
    rx_cm: float,
    ry_cm: float,
    h_cm: float,
    rot_pyr_deg: tuple[float, float, float],
    sack_mat: int,
    rope_mat: int,
    seed: int = 0,
):
    """High-detail slumped burlap grain sack with plump bottom sag, stitched side creases, cinched rope neck & flared pleated ears!"""
    ox, oy, oz = base_ue
    pitch, yaw, roll = [math.radians(a) for a in rot_pyr_deg]
    xf = Matrix.Translation(ue_to_bl(ox, oy, oz)) @ Euler((roll, pitch, -yaw), "XYZ").to_matrix().to_4x4()

    # 13 vertical rings x 24 radial segments for organic weight slump + gathered rope neck!
    profile = [
        (0.00, 0.58, 0.58, 0.0),
        (0.06, 0.94, 0.92, 0.0),
        (0.16, 1.06, 1.04, 0.25),   # heavy gravity bulge near bottom!
        (0.32, 1.02, 0.98, 0.35),
        (0.50, 0.90, 0.85, 0.45),
        (0.68, 0.72, 0.66, 0.55),
        (0.80, 0.42, 0.38, 0.70),   # cinched neck taper
        (0.86, 0.26, 0.24, 0.85),   # tight hemp cord choke!
        (0.92, 0.38, 0.34, 1.00),   # gathered ruffled top frill
        (1.00, 0.44, 0.36, 1.15),   # soft pleated open rim
        (0.94, 0.14, 0.12, 0.30),   # recessed tied interior closure (zero flat paper cap!)
    ]
    n_s = 24
    rings = []
    for tz, sx_m, sy_m, fold_w in profile:
        z_l = tz * h_cm
        # Subtle gravity lean toward one side
        lean_x = 3.5 * (tz ** 1.6) * math.cos(seed * 1.9)
        lean_y = 3.5 * (tz ** 1.6) * math.sin(seed * 1.9)
        ring = []
        for s in range(n_s):
            ang = (s / float(n_s)) * math.tau
            # Organic fabric bunching pleats + stitched side seam ridge at ang=0 & pi!
            pleat = fold_w * (1.8 * math.sin(ang * 7.0 + seed) + 1.1 * math.cos(ang * 11.0 - seed * 0.7))
            seam_lip = 0.85 * (abs(math.cos(ang)) ** 12.0) * (1.0 - smoothstep(0.78, 0.92, tz))
            rr_x = max(1.0, rx_cm * sx_m + pleat + seam_lip)
            rr_y = max(1.0, ry_cm * sy_m + pleat * 0.85)
            local = Vector(((lean_x + rr_x * math.cos(ang)) * 0.01, -(lean_y + rr_y * math.sin(ang)) * 0.01, z_l * 0.01))
            ring.append(bm.verts.new(xf @ local))
        rings.append(ring)

    fs = []
    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        for s in range(n_s):
            sn = (s + 1) % n_s
            fs.append(bm.faces.new((r0[s], r0[sn], r1[sn], r1[s])))
    fs.append(bm.faces.new(list(reversed(rings[0]))))
    fs.append(bm.faces.new(list(rings[-1])))
    for f in fs:
        f.material_index = sack_mat
        f.smooth = True

    # Double-wrapped cinched hemp cord collar around neck (tz = 0.85)
    neck_z = 0.85 * h_cm
    neck_x = 3.5 * (0.85 ** 1.6) * math.cos(seed * 1.9)
    neck_y = 3.5 * (0.85 ** 1.6) * math.sin(seed * 1.9)
    r_choke = 0.27 * max(rx_cm, ry_cm) + 0.9
    for dz_c in (-0.9, 0.9):
        ring_c = []
        for s in range(18):
            ang = (s / 18.0) * math.tau
            p_l = Vector(((neck_x + r_choke * math.cos(ang)) * 0.01, -(neck_y + r_choke * math.sin(ang)) * 0.01, (neck_z + dz_c) * 0.01))
            ring_c.append(xf @ p_l)
        # Convert back to UE cm for tube sweep
        pts_ue = [(p.x * 100.0, -p.y * 100.0, p.z * 100.0) for p in ring_c] + [(ring_c[0].x * 100.0, -ring_c[0].y * 100.0, ring_c[0].z * 100.0)]
        add_tube_path_ue(bm, pts_ue, [0.95] * len(pts_ue), segs=6, mat_idx=rope_mat, smooth=True)


def build_supply_sacks_v2() -> dict:
    # Slatted Weathered Timber Supply Duckboard Pallet (Z = -6..+8.4 cm) for real Quixel Megascans Jute/Burlap Sacks & Rope Coil!
    # Slots: 0=DarkJoinery, 1=ForgedGothicIron
    bm = bmesh.new()

    for sy_b in (-40.0, 0.0, 40.0):
        add_box_ue(bm, (0.0, sy_b, 1.0), (118.0, 8.0, 8.0), mat_idx=0, bevel_cm=0.45)
    for ix in range(8):
        px = lerp(-52.0, 52.0, ix / 7.0)
        add_box_ue(bm, (px, 0.0, 6.8), (12.2, 96.0, 3.2), mat_idx=0, bevel_cm=0.35)
    # Forged-iron corner strap brackets reinforcing the pallet corners
    for sx in (-54.0, 54.0):
        for sy in (-42.0, 42.0):
            add_box_ue(bm, (sx, sy, 6.8), (8.5, 8.5, 4.0), mat_idx=1, bevel_cm=0.2)

    return export_bmesh_to_fbx(
        bm, "SM_HM_Camp_SupplySacks_V2",
        ["DarkJoinery", "ForgedGothicIron"],
        OUT_DIR / "SM_HM_Camp_SupplySacks_V2.fbx",
    )


# ---------------------------------------------------------------------------
# 7. Quartermaster Tabletop Expedition Kit V3 (2K Inked Maze Map, Hinged Compass w/ Dial,
#    Dripping Chamber Candlestick, Inkwell + Goose-Feather Quill, Magnifying Glass, Wax Seal & Scrolls!)
#    Pivot at round tabletop center Z=0 (R~53 cm, viewer approaches from +X looking toward -X!)
# ---------------------------------------------------------------------------
def build_table_map_props_v2() -> dict:
    # Slots: 0=ParchmentMap, 1=AgedBrass, 2=LeatherGear, 3=ForgedGothicIron, 4=BenchWax, 5=CandleFlame,
    #        6=CompassDial, 7=BurlapSack(quill feather), 8=WoolBlanket(crimson wax/ribbon)
    bm = bmesh.new()

    # 1) Unrolled Curled 2K Inked HedgeMaze Expedition Map (52 x 39 cm, exact 4:3 matching 2048x1536!)
    #    i runs Top->Bottom (lx: -13.5 -> +25.5), j runs Left->Right (ly: +22.0 -> -30.0) => du x dv = +Z_bl & right-side up!
    m_grid = []
    for iu in range(20):
        tu = iu / 19.0
        lx = lerp(-13.5, 25.5, tu)
        # Subtle cross-fold crease line at tu=0.5 matching painted map fold
        fold_h = 0.28 * math.exp(-((tu - 0.5) ** 2) / 0.0025)
        row = []
        for iv in range(24):
            tv = iv / 23.0
            ly = lerp(22.0, -30.0, tv)
            curl_l = 2.6 * (max(0.0, 0.13 - tv) / 0.13) ** 2.2
            curl_r = 2.2 * (max(0.0, tv - 0.87) / 0.13) ** 2.2
            fold_v = 0.24 * math.exp(-((tv - 0.5) ** 2) / 0.0022)
            wave = 0.36 * math.sin(tv * math.pi * 2.5) * math.cos(tu * math.pi * 2.0)
            row.append((lx, ly, 0.42 + curl_l + curl_r + fold_h + fold_v + wave))
        m_grid.append(row)
    add_thick_surface_grid_ue(bm, m_grid, thick_cm=0.28, mat_idx=0, smooth=True, uv_mode="ji")

    # 2) Hinged Open Antique Brass Surveyor's Compass w/ 32-pt Printed Dial, Diamond Needle & Raised Lid (+18.5, -22.5)
    cpx, cpy = 18.5, -22.5
    add_lathe_ue(bm, (cpx, cpy, 0.5), [(4.8, 0.0), (5.5, 0.6), (5.7, 1.5), (5.4, 2.3), (4.6, 2.4), (4.3, 1.8)], segs=28, mat_idx=1, smooth=True)
    # 0..1 UV 32-Point Compass Dial Face sitting PROUD above brass cup cap (Z=2.42..2.54 > 2.30)!
    add_uv_disc_ue(bm, (cpx, cpy, 2.42), radius_cm=4.22, thick_cm=0.14, segs=28, mat_idx=6, yaw_deg=14.0)
    # Sculpted Tapered Diamond Compass Needle (North crimson tip + South iron tail + brass pivot pin!)
    add_beam_ue(bm, (cpx, cpy, 2.72), (cpx - 3.3, cpy - 0.88, 2.72), 0.68, 0.22, mat_idx=8, bevel_cm=0.04)
    add_beam_ue(bm, (cpx, cpy, 2.72), (cpx + 3.3, cpy + 0.88, 2.72), 0.68, 0.22, mat_idx=3, bevel_cm=0.04)
    add_lathe_ue(bm, (cpx, cpy, 2.50), [(0.62, 0.0), (0.62, 0.42), (0.28, 0.68)], segs=12, mat_idx=1, smooth=True)
    # Hinged Brass Hinge Barrel + Open Domed Compass Cover Lid propped back at (-X) rim!
    add_cylinder_ue(bm, (cpx - 5.4, cpy - 1.4, 2.1), (cpx - 5.4, cpy + 1.4, 2.1), 0.55, 0.55, segs=10, mat_idx=1, smooth=True)
    add_lathe_ue(
        bm, (cpx - 6.8, cpy, 6.4),
        [(5.0, -0.5), (5.3, 0.1), (4.4, 0.9), (2.2, 1.3), (0.2, 1.4)],
        segs=24, mat_idx=1, smooth=True, rot_pyr_deg=(104.0, 0.0, 0.0),
    )
    # Pocket-watch Brass Bail Ring at front stem
    add_lathe_ue(bm, (cpx + 6.4, cpy, 1.4), [(1.4, -0.3), (1.8, 0.0), (1.4, 0.3), (1.0, 0.0)], segs=14, mat_idx=1, smooth=True, close_profile_loop=True)

    # 3) Rosewood-Handled Hollow-Frame Brass Magnifying Glass weighting top-left map corner (-9.5, +15.0)!
    mgx, mgy = -9.5, 15.0
    add_lathe_ue(bm, (mgx, mgy, 1.15), [(4.3, -0.65), (5.2, -0.35), (5.4, 0.0), (5.2, 0.35), (4.3, 0.65), (3.9, 0.0)], segs=24, mat_idx=1, smooth=True, close_profile_loop=True)
    # Brass ferrule + turned rosewood handle + brass pommel cap angling neatly toward (-14.5, +25.0)
    add_cylinder_ue(bm, (mgx - 2.3, mgy + 4.4, 1.15), (mgx - 3.3, mgy + 6.3, 1.15), 1.05, 0.95, segs=12, mat_idx=1, smooth=True)
    add_cylinder_ue(bm, (mgx - 3.3, mgy + 6.3, 1.15), (mgx - 7.4, mgy + 14.2, 1.15), 0.95, 1.35, segs=12, mat_idx=2, smooth=True)
    add_cylinder_ue(bm, (mgx - 7.4, mgy + 14.2, 1.15), (mgx - 8.2, mgy + 15.7, 1.15), 1.35, 0.85, segs=12, mat_idx=1, smooth=True)

    # 4) Ornate Gothic Brass Chamber Candlestick + Thumb-Ring Handle + 6 Melted Wax Drips + Flame (-23.5, -23.5)!
    cx, cy = -23.5, -23.5
    add_lathe_ue(
        bm, (cx, cy, 0.0),
        [(6.8, 0.0), (7.6, 0.4), (8.2, 1.3), (7.6, 1.9), (6.0, 1.4), (3.0, 1.6), (2.4, 3.6), (3.4, 5.0), (3.8, 5.5), (2.5, 5.4), (2.3, 3.6)],
        segs=24, mat_idx=1, smooth=True,
    )
    # Scrolled Brass Finger Thumb-Ring Carry Handle curving off right rim of saucer!
    add_tube_path_ue(
        bm,
        [
            (cx + 2.0, cy - 7.4, 1.4),
            (cx + 3.2, cy - 10.6, 3.0),
            (cx + 3.6, cy - 11.4, 6.0),
            (cx + 2.6, cy - 9.2, 7.6),
            (cx + 1.6, cy - 6.6, 5.6),
            (cx + 1.4, cy - 6.8, 2.2),
        ],
        [0.52, 0.46, 0.44, 0.44, 0.46, 0.50], segs=8, mat_idx=1, smooth=True,
    )
    # Irregularly Melted Beeswax Stub + 6 Organic 3D Melted Wax Drip Rivulets!
    add_lathe_ue(bm, (cx, cy, 3.8), [(2.35, 0.0), (2.45, 5.0), (2.32, 9.8), (2.05, 13.0), (1.35, 13.6), (0.55, 12.9)], segs=18, mat_idx=4, smooth=True)
    for di in range(6):
        ang = di * (math.tau / 6.0) + 0.35
        drip_len = 4.2 + (di % 3) * 2.6
        dx, dy = math.cos(ang), math.sin(ang)
        pts_d = [
            (cx + dx * 2.15, cy + dy * 2.15, 16.2),
            (cx + dx * 2.48, cy + dy * 2.48, 16.2 - drip_len * 0.45),
            (cx + dx * 2.52, cy + dy * 2.52, 16.2 - drip_len),
        ]
        add_tube_path_ue(bm, pts_d, [0.46, 0.52, 0.64], segs=7, mat_idx=4, smooth=True)
    # Wax pool puddle on saucer dish + curved charred wick + glowing teardrop flame
    add_lathe_ue(bm, (cx + 1.8, cy + 2.4, 1.35), [(2.8, 0.0), (2.6, 0.55), (1.4, 0.72)], segs=12, mat_idx=4, smooth=True)
    add_tube_path_ue(bm, [(cx, cy, 16.6), (cx + 0.15, cy - 0.1, 17.5), (cx + 0.35, cy - 0.25, 18.2)], [0.16, 0.14, 0.12], segs=6, mat_idx=3, smooth=True)
    add_lathe_ue(bm, (cx + 0.25, cy - 0.15, 17.8), [(0.28, 0.0), (1.28, 1.7), (1.05, 3.6), (0.14, 6.0)], segs=12, mat_idx=5, smooth=True)

    # 5) Faceted Octagonal Glass/Iron Inkwell + Hinged Brass Cap + Sculpted Arched Goose-Feather Quill (+28.5, +12.5)!
    ix, iy = 28.5, 12.5
    add_lathe_ue(bm, (ix, iy, 0.0), [(3.5, 0.0), (3.7, 1.4), (3.3, 3.8), (1.8, 4.9)], segs=8, mat_idx=3, smooth=False)
    add_lathe_ue(bm, (ix, iy, 4.7), [(1.85, 0.0), (2.05, 0.6), (1.85, 1.35), (1.35, 1.4)], segs=14, mat_idx=1, smooth=True)
    # Flipped-open hinged brass inkwell lid resting back on rim
    add_lathe_ue(bm, (ix - 2.1, iy + 0.6, 6.6), [(1.45, 0.0), (1.55, 0.45), (0.8, 0.75)], segs=12, mat_idx=1, smooth=True, rot_pyr_deg=(112.0, 20.0, 0.0))
    # Sculpted Arched Goose-Feather Quill Pen dipping into inkwell neck & sweeping gracefully outward!
    q_pts = [
        (ix + 0.1, iy + 0.1, 4.2),
        (ix - 0.9, iy + 2.4, 9.6),
        (ix - 2.6, iy + 6.4, 15.8),
        (ix - 5.2, iy + 11.4, 20.8),
        (ix - 8.4, iy + 16.4, 24.0),
        (ix - 11.6, iy + 20.4, 25.4),
    ]
    add_tube_path_ue(bm, q_pts, [0.16, 0.34, 0.36, 0.30, 0.22, 0.10], segs=7, mat_idx=7, smooth=True)
    # Brass dip-nib tip at quill base
    add_cylinder_ue(bm, (ix + 0.3, iy - 0.3, 3.0), (ix + 0.1, iy + 0.1, 4.5), 0.10, 0.24, segs=6, mat_idx=1, smooth=True)
    # Curved Asymmetric Sculpted Feather Vane fanning along the upper 70% of the quill shaft!
    vane_grid = []
    for iu in range(12):
        tu = iu / 11.0
        # Interpolate along spine from q_pts[2] to q_pts[5]
        s_f = lerp(1.6, 5.0, tu)
        i0 = min(4, int(s_f))
        frac = s_f - i0
        p_sp = Vector(q_pts[i0]).lerp(Vector(q_pts[i0 + 1]), frac)
        # Asymmetric vane width (narrow leading edge, lush trailing edge)
        env = math.sin(tu * math.pi) ** 0.72
        row = []
        for iv in range(5):
            tv = iv / 4.0
            lat = lerp(-1.3 * env, 2.9 * env, tv)
            # Slight feather barb notch near mid-vane
            notch = 0.65 if (0.55 < tu < 0.66 and tv > 0.65) else 1.0
            off = Vector((lat * 0.72 * notch, lat * 0.56 * notch, -0.35 * abs(lat)))
            row.append((p_sp.x + off.x, p_sp.y + off.y, p_sp.z + off.z))
        vane_grid.append(row)
    add_thick_surface_grid_ue(bm, vane_grid, thick_cm=0.18, mat_idx=7, smooth=True)

    # 6) Brass Wax-Seal Signet Stamp + Broken Crimson Sealing-Wax Stick + Dripped Seal Puddle (+30.5, -5.5)!
    sx_s, sy_s = 30.5, -5.5
    add_lathe_ue(bm, (sx_s, sy_s, 0.0), [(1.85, 0.0), (1.85, 0.9), (1.15, 2.2), (0.85, 3.2)], segs=16, mat_idx=1, smooth=True)
    add_lathe_ue(bm, (sx_s, sy_s, 3.1), [(0.92, 0.0), (1.35, 2.2), (1.65, 5.0), (1.25, 7.2), (0.4, 7.8)], segs=14, mat_idx=2, smooth=True)
    # Broken crimson wax stick lying beside stamp + circular wax seal stamped onto lower map edge!
    add_cylinder_ue(bm, (29.2, -13.0, 0.8), (34.4, -8.5, 0.8), 0.78, 0.75, segs=6, mat_idx=8, smooth=False)
    add_lathe_ue(bm, (23.2, -7.5, 0.65), [(2.1, 0.0), (2.2, 0.25), (1.6, 0.42), (1.5, 0.30)], segs=16, mat_idx=8, smooth=True)

    # 7) Two Rolled Expedition Scrolls w/ Turned Wood Rollers & Wax-Sealed Cord (100% INSIDE left curve of table!)
    for si, (sx, sy, yaw_d) in enumerate(((4.5, 32.5, -76.0), (9.5, 38.2, -82.0))):
        yr = math.radians(yaw_d)
        dx, dy = math.cos(yr), math.sin(yr)
        hl = 13.5
        p0 = (sx - hl * dx, sy - hl * dy, 3.1)
        p1 = (sx + hl * dx, sy + hl * dy, 3.1)
        if si == 0:
            # Rolled parchment scroll w/ hardwood scroll rod finials & crimson ribbon tie!
            add_cylinder_ue(bm, p0, p1, 3.0, 2.9, segs=16, mat_idx=0, smooth=True)
            add_cylinder_ue(bm, (sx - (hl + 2.8) * dx, sy - (hl + 2.8) * dy, 3.1), (sx + (hl + 2.8) * dx, sy + (hl + 2.8) * dy, 3.1), 1.05, 1.05, segs=10, mat_idx=2, smooth=True)
            # Crimson ribbon tie wrapping scroll midpoint + wax seal knob
            add_cylinder_ue(bm, (sx - 1.1 * dx, sy - 1.1 * dy, 3.1), (sx + 1.1 * dx, sy + 1.1 * dy, 3.1), 3.18, 3.18, segs=16, mat_idx=8, smooth=True)
        else:
            # Oiled leather dispatch tube w/ antique brass end-caps!
            add_cylinder_ue(bm, p0, p1, 3.1, 3.1, segs=16, mat_idx=2, smooth=True)
            for end_s in (-1.0, 1.0):
                e0 = (sx + end_s * (hl - 2.0) * dx, sy + end_s * (hl - 2.0) * dy, 3.1)
                e1 = (sx + end_s * (hl + 1.4) * dx, sy + end_s * (hl + 1.4) * dy, 3.1)
                add_cylinder_ue(bm, e0, e1, 3.35, 3.35, segs=16, mat_idx=1, smooth=True)

    return export_bmesh_to_fbx(
        bm, "SM_HM_Camp_TableMapProps_V2",
        ["ParchmentMap", "AgedBrass", "LeatherGear", "ForgedGothicIron", "BenchWax", "CandleFlame", "CompassDial", "LinenPillow", "WoolBlanket"],
        OUT_DIR / "SM_HM_Camp_TableMapProps_V2.fbx",
    )


# ---------------------------------------------------------------------------
# 7B. NEW Hero Asset #9: Illustrated Open Expedition Field Journal (SM_HM_Camp_OpenJournal_V2)
#     Replaces blank SM_AlchemyBook on Quartermaster Table & Shelf!
#     32 cm wide (Left->Right +Y->-Y) x 20 cm tall (Top->Bottom -X->+X), exact 0..1 UV 2K spread!
# ---------------------------------------------------------------------------
def build_open_journal_v2() -> dict:
    # Slots: 0=JournalPages, 1=LeatherGear, 2=AgedBrass, 3=LinenPillow(page block), 4=WoolBlanket(bookmark)
    bm = bmesh.new()

    bw_half = 16.4   # half total open width (32.8 cm)
    bh_half = 10.6   # half total height (21.2 cm)

    # 1) Hardcover Splayed Leather Boards (left +Y & right -Y) + Curved Ribbed Spine
    add_box_ue(bm, (0.0,  8.6, 0.55), (bh_half * 2.0, bw_half - 0.6, 0.95), rot_pyr_deg=(0.0, 0.0,  2.4), mat_idx=1, bevel_cm=0.22)
    add_box_ue(bm, (0.0, -8.6, 0.55), (bh_half * 2.0, bw_half - 0.6, 0.95), rot_pyr_deg=(0.0, 0.0, -2.4), mat_idx=1, bevel_cm=0.22)
    # Spine back strip + 4 raised binding ribs underneath
    add_box_ue(bm, (0.0, 0.0, 0.35), (bh_half * 2.0 + 0.2, 2.8, 0.9), mat_idx=1, bevel_cm=0.2)
    for rx_r in (-7.2, -2.4, 2.4, 7.2):
        add_box_ue(bm, (rx_r, 0.0, 0.15), (0.85, 3.1, 0.45), mat_idx=1, bevel_cm=0.1)

    # 2) 4 Embossed Aged-Brass Corner Clasps gripping the 4 outer corners of the leather folio
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            add_box_ue(bm, (sx * (bh_half - 1.3), sy * (bw_half - 1.3), 0.72), (3.1, 3.1, 1.22), mat_idx=2, bevel_cm=0.18)

    # 3) Thick Stepped Fanned Paper Page Blocks kept strictly BELOW arched spread spine trough (|y|>=2.0, Z_top<=2.05) -> ZERO poke-through!
    for sy_p in (-1.0, 1.0):
        add_box_ue(bm, (0.0, sy_p * 8.6, 1.48), (bh_half * 2.0 - 1.7, bw_half - 3.6, 1.24), rot_pyr_deg=(0.0, 0.0, sy_p * 1.4), mat_idx=3, bevel_cm=0.14)
        add_box_ue(bm, (0.0, sy_p * 8.8, 2.02), (bh_half * 2.0 - 2.1, bw_half - 4.2, 0.38), rot_pyr_deg=(0.0, 0.0, sy_p * 0.6), mat_idx=3, bevel_cm=0.08)

    # 4) Sculpted Arched Open Reading Spread (exact 0..1 UVs mapped to 2048x1024 T_HM_Camp_OpenJournal!)
    #    i runs Top->Bottom (lx: -9.5..+9.5), j runs Left->Right (ly: +15.0..-15.0) => du x dv = +Z_bl & right-side up!
    p_grid = []
    for iu in range(18):
        tu = iu / 17.0
        lx = lerp(-9.5, 9.5, tu)
        row = []
        for iv in range(30):
            tv = iv / 29.0
            ly = lerp(15.0, -15.0, tv)
            s_dist = abs(tv - 0.5) * 2.0  # 0 at spine, 1 at outer page edge
            arch = 1.65 * math.sin(clamp01(s_dist) * math.pi * 0.88) + 0.78 * s_dist
            turn_lift = 1.35 * (max(0.0, tv - 0.72) / 0.28) ** 2.0 * (max(0.0, tu - 0.55) / 0.45) ** 1.8
            lz = 1.78 + arch + turn_lift
            row.append((lx, ly, lz))
        p_grid.append(row)
    add_thick_surface_grid_ue(bm, p_grid, thick_cm=0.22, mat_idx=0, smooth=True, uv_mode="ji")

    # 5) Delicate Draping Crimson Silk Bookmark Ribbon cascading down spine crease & curling off bottom edge!
    rb_grid = []
    for iu in range(18):
        tu = iu / 17.0
        lx = lerp(-9.8, 16.0, tu)
        ly_c = 0.0 + 2.2 * smoothstep(0.58, 1.0, tu) * math.sin((tu - 0.58) * 4.5)
        if tu <= 0.62:
            lz_c = 2.06 + 0.10 * math.sin(tu * math.pi)
        else:
            t_out = (tu - 0.62) / 0.38
            lz_c = lerp(2.02, 0.22, smoothstep(0.0, 0.55, t_out)) + 0.18 * math.sin(t_out * math.pi * 2.0)
        row = []
        for iv in range(3):
            tv = iv / 2.0
            row.append((lx, ly_c + lerp(0.42, -0.42, tv), lz_c))
        rb_grid.append(row)
    add_thick_surface_grid_ue(bm, rb_grid, thick_cm=0.12, mat_idx=4, smooth=True)

    return export_bmesh_to_fbx(
        bm, "SM_HM_Camp_OpenJournal_V2",
        ["JournalPages", "LeatherGear", "AgedBrass", "LinenPillow", "WoolBlanket"],
        OUT_DIR / "SM_HM_Camp_OpenJournal_V2.fbx",
    )


# ---------------------------------------------------------------------------
# 7C. NEW Hero Asset #10: Inked Workshop Blueprint + Brass Oil Can + Iron Calipers (SM_HM_Camp_WorkshopBlueprint_V2)
#     Sits eye-level on Workshop Back-Wall Shelf 3 left bay!
# ---------------------------------------------------------------------------
def build_workshop_blueprint_v2() -> dict:
    # Slots: 0=ParchmentMap, 1=AgedBrass, 2=ForgedGothicIron, 3=LeatherGear
    bm = bmesh.new()

    # 1) Curled 32 x 24 cm Inked Expedition Schematic Sheet (0..1 UV mapped, exact 4:3!)
    s_grid = []
    for iu in range(14):
        tu = iu / 13.0
        lx = lerp(-12.0, 12.0, tu)
        row = []
        for iv in range(18):
            tv = iv / 17.0
            ly = lerp(16.0, -16.0, tv)
            curl = 2.0 * (max(0.0, 0.16 - tv) / 0.16) ** 2.1 + 1.6 * (max(0.0, tv - 0.84) / 0.16) ** 2.1
            wave = 0.32 * math.sin(tv * math.pi * 3.0) * math.cos(tu * math.pi * 2.0)
            row.append((lx, ly, 0.32 + curl + wave))
        s_grid.append(row)
    add_thick_surface_grid_ue(bm, s_grid, thick_cm=0.24, mat_idx=0, smooth=True, uv_mode="ji")

    # 2) Turned Antique Brass Long-Spout Workshop Oil Can weighting the right corner (+3, -13)!
    ox, oy = 3.0, -13.0
    add_lathe_ue(
        bm, (ox, oy, 0.0),
        [(4.4, 0.0), (4.6, 0.7), (4.4, 4.2), (3.8, 6.2), (1.8, 7.6), (1.6, 8.6), (1.9, 9.0), (1.1, 9.2)],
        segs=20, mat_idx=1, smooth=True,
    )
    # Long tapered angled brass spout rising gracefully toward (+9, -8, 17.5)
    add_cylinder_ue(bm, (ox, oy, 8.9), (ox + 5.6, oy + 4.4, 17.6), 0.72, 0.22, segs=10, mat_idx=1, smooth=True)
    # Curved forged-iron finger handle on opposite side of oil can
    add_tube_path_ue(
        bm,
        [(ox - 3.6, oy - 2.6, 5.4), (ox - 6.6, oy - 4.8, 5.0), (ox - 6.8, oy - 5.0, 2.2), (ox - 4.2, oy - 3.0, 1.4)],
        [0.44, 0.42, 0.42, 0.44], segs=7, mat_idx=2, smooth=True,
    )

    # 3) Forged-Iron Workshop Bow Calipers resting diagonally across upper-left corner of blueprint!
    px, py = -5.5, 9.5
    add_cylinder_ue(bm, (px, py, 0.4), (px, py, 1.45), 1.05, 1.05, segs=12, mat_idx=1, smooth=True)
    add_tube_path_ue(bm, [(px, py, 0.9), (px + 4.5, py + 2.8, 0.9), (px + 10.5, py + 1.8, 0.8), (px + 13.5, py - 1.0, 0.7)], [0.46, 0.42, 0.34, 0.16], segs=6, mat_idx=2, smooth=True)
    add_tube_path_ue(bm, [(px, py, 0.9), (px + 2.4, py - 4.4, 0.9), (px + 8.6, py - 5.6, 0.8), (px + 12.6, py - 3.4, 0.7)], [0.46, 0.42, 0.34, 0.16], segs=6, mat_idx=2, smooth=True)

    return export_bmesh_to_fbx(
        bm, "SM_HM_Camp_WorkshopBlueprint_V2",
        ["ParchmentMap", "AgedBrass", "ForgedGothicIron", "LeatherGear"],
        OUT_DIR / "SM_HM_Camp_WorkshopBlueprint_V2.fbx",
    )


# ---------------------------------------------------------------------------
# 8. Detailed Split-Oak Firewood Rack w/ Shingle Rain Hood + Organically Fluted Root-Flare Stump
#    Replaces HM_Campfire_FirewoodStack at (-615, -365, -7.7, yaw=38)
# ---------------------------------------------------------------------------
def build_hearth_and_woodpile_v2() -> dict:
    # Slots: 0=DarkJoinery, 1=SplitHeartwood, 2=ForgedGothicIron
    bm = bmesh.new()
    rng = random.Random(2508)

    # 1) Sturdy Timber Firewood Shelter Frame w/ Flush Pitched Timber-Shingle Rain Hood & Diagonal Knee Braces!
    #    Raised cleanly (+8 cm: back Z=85, front Z=74) & trimmed right eave -> ZERO axe-handle clipping, 100% flush shingle pitch!
    for sx in (-46.0, 46.0):
        add_cylinder_ue(bm, (sx, -20.0, -8.0), (sx, -20.0, 85.0), 3.7, 3.3, segs=10, mat_idx=0, smooth=False)
        add_cylinder_ue(bm, (sx,  20.0, -8.0), (sx,  20.0, 74.0), 3.7, 3.3, segs=10, mat_idx=0, smooth=False)
        add_beam_ue(bm, (sx, -21.0, 10.0), (sx, 21.0, 10.0), 5.0, 5.5, mat_idx=0, bevel_cm=0.4)
        add_beam_ue(bm, (sx, -21.0, 56.0), (sx, 21.0, 56.0), 4.5, 5.0, mat_idx=0, bevel_cm=0.4)
        # Sloped roof side rafter connecting back post (Z=85) smoothly down to front post (Z=74)
        add_beam_ue(bm, (sx, -26.0, 86.7), (sx, 24.0, 72.9), 4.8, 5.2, mat_idx=0, bevel_cm=0.35)
        s_in = -1.0 if sx > 0 else 1.0
        add_beam_ue(bm, (sx, -20.0, 42.0), (sx + s_in * 14.0, -20.0, 56.0), 3.4, 3.4, mat_idx=0, bevel_cm=0.25)
        add_beam_ue(bm, (sx,  20.0, 42.0), (sx + s_in * 14.0,  20.0, 56.0), 3.4, 3.4, mat_idx=0, bevel_cm=0.25)
    # Longitudinal floor rails & top purlins (trimmed +X end at +48 so clear of stump axe!)
    for sy in (-13.0, 13.0):
        add_beam_ue(bm, (-48.0, sy, 8.0), (48.0, sy, 8.0), 5.5, 5.5, mat_idx=0, bevel_cm=0.4)
    add_beam_ue(bm, (-52.0, -20.0, 83.2), (48.0, -20.0, 83.2), 4.8, 5.2, mat_idx=0, bevel_cm=0.35)
    add_beam_ue(bm, (-52.0,  20.0, 72.2), (48.0,  20.0, 72.2), 4.8, 5.2, mat_idx=0, bevel_cm=0.35)
    # 2 Flush Overlapped Courses of Chamfered Oak Roof Shingles sloping +15.4 deg cleanly parallel to rafters (-Y high -> +Y low)!
    for ci, (cy_m, cz_m, slope_r) in enumerate(((-12.0, 86.2, 15.4), (11.5, 79.4, 15.4))):
        n_sh = 9
        for si in range(n_sh):
            sh_x = lerp(-49.0, 44.0, si / float(n_sh - 1)) + (1.2 if ci == 1 else 0.0)
            dz_v = rng.uniform(-0.22, 0.22)
            add_box_ue(
                bm, (sh_x, cy_m, cz_m + dz_v), (11.4, 28.0, 2.2),
                rot_pyr_deg=(0.0, rng.uniform(-1.0, 1.0), slope_r + rng.uniform(-0.7, 0.7)),
                mat_idx=0, bevel_cm=0.28,
            )
    # Continuous timber ridge cap board along back eave
    add_box_ue(bm, (-2.0, -24.5, 89.2), (104.0, 7.0, 2.8), rot_pyr_deg=(0.0, 0.0, 15.4), mat_idx=0, bevel_cm=0.3)
    # Forged-iron rack corner strap brackets + hex bolts
    for sx in (-46.0, 46.0):
        for sy in (-20.0, 20.0):
            add_box_ue(bm, (sx, sy, 10.0), (8.6, 8.6, 7.6), mat_idx=2, bevel_cm=0.25)
            add_box_ue(bm, (sx, sy, 56.0), (8.4, 8.4, 6.4), mat_idx=2, bevel_cm=0.22)

    # 2) Organically Fluted 36-Segment Root-Flare Oak Chopping Stump (CX=78, CY=18, exact Z_top=+43.8 cm!)
    cx, cy = 78.0, 18.0
    n_st = 36
    z_rings = [(-8.0, 27.6, 1.00), (0.0, 24.4, 0.85), (8.0, 22.0, 0.52), (18.0, 21.1, 0.30), (30.0, 21.0, 0.28), (41.2, 21.4, 0.34), (43.0, 20.0, 0.25)]
    st_rings = []
    for z_l, r_base, root_w in z_rings:
        ring = []
        for s in range(n_st):
            ang = (s / float(n_st)) * math.tau
            root_flare = root_w * (2.8 * max(0.0, math.sin(ang * 5.0 + 0.6)) ** 1.6 + 1.4 * math.cos(ang * 3.0 - 0.4))
            bark_ridge = 0.78 * math.sin(ang * 11.0 + z_l * 0.03) + 0.48 * math.cos(ang * 17.0 - z_l * 0.02) + 0.26 * math.sin(ang * 23.0)
            rr = r_base + root_flare + bark_ridge
            ring.append(bm.verts.new(ue_to_bl(cx + rr * math.cos(ang), cy + rr * math.sin(ang), z_l)))
        st_rings.append(ring)
    st_faces = []
    for ri in range(len(st_rings) - 1):
        r0, r1 = st_rings[ri], st_rings[ri + 1]
        for s in range(n_st):
            sn = (s + 1) % n_st
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.material_index = 0
            f.smooth = True
            st_faces.append(f)
    fb_st = bm.faces.new(list(reversed(st_rings[0]))); fb_st.material_index = 0; fb_st.smooth = False
    ft_st = bm.faces.new(list(st_rings[-1])); ft_st.material_index = 0; ft_st.smooth = False

    # Irregular live-edge SplitHeartwood end-grain top cutting surface (exact Z_top = +43.8 cm!)
    top_bot_r, top_top_r = [], []
    for s in range(n_st):
        ang = (s / float(n_st)) * math.tau
        r_in = 18.8 + 0.55 * math.sin(ang * 11.0 + 1.2) + 0.35 * math.cos(ang * 17.0)
        d_crk = abs((ang - 4.45 + math.pi) % math.tau - math.pi)
        if d_crk < 0.12:
            r_in -= (1.0 - d_crk / 0.12) * 3.8
        top_bot_r.append(bm.verts.new(ue_to_bl(cx + r_in * math.cos(ang), cy + r_in * math.sin(ang), 42.5)))
        top_top_r.append(bm.verts.new(ue_to_bl(cx + (r_in - 0.35) * math.cos(ang), cy + (r_in - 0.35) * math.sin(ang), 43.8)))
    for s in range(n_st):
        sn = (s + 1) % n_st
        fs = bm.faces.new((top_bot_r[s], top_bot_r[sn], top_top_r[sn], top_top_r[s]))
        fs.material_index = 1; fs.smooth = True
    f_disc_t = bm.faces.new(list(top_top_r)); f_disc_t.material_index = 1; f_disc_t.smooth = False
    f_disc_b = bm.faces.new(list(reversed(top_bot_r))); f_disc_b.material_index = 1; f_disc_b.smooth = False

    # Double Forged-Iron Reinforcing Hoops + 12 Hex-Head Rivet Bolts around chopping stump!
    for hz in (15.0, 34.5):
        hr = 22.1 if hz < 20.0 else 22.0
        add_lathe_ue(bm, (cx, cy, hz), [(hr - 0.6, -2.1), (hr + 0.65, -2.1), (hr + 0.65, 2.1), (hr - 0.6, 2.1)], segs=36, mat_idx=2, smooth=True, close_profile_loop=True)
        for rv in range(6):
            rang = (rv / 6.0) * math.tau + (0.25 if hz > 20.0 else 0.0)
            rx_r = cx + (hr + 0.6) * math.cos(rang)
            ry_r = cy + (hr + 0.6) * math.sin(rang)
            add_cylinder_ue(bm, (rx_r - 0.6 * math.cos(rang), ry_r - 0.6 * math.sin(rang), hz), (rx_r + 0.9 * math.cos(rang), ry_r + 0.9 * math.sin(rang), hz), 1.05, 0.95, segs=6, mat_idx=2, smooth=False)

    # 3) Natural scattered split kindling wedges & bark chips grounding the chopping stump
    for ki in range(11):
        ang = rng.uniform(0.0, math.tau)
        rad = rng.uniform(27.0, 52.0)
        kx = cx + rad * math.cos(ang) * 0.85
        ky = cy + rad * math.sin(ang) * 0.85
        add_box_ue(
            bm, (kx, ky, 2.0), (rng.uniform(11.0, 22.0), rng.uniform(3.4, 6.2), rng.uniform(2.4, 4.4)),
            rot_pyr_deg=(rng.uniform(-5, 5), rng.uniform(0, 180), rng.uniform(-10, 10)),
            mat_idx=(1 if ki % 2 == 0 else 0), bevel_cm=0.35,
        )

    return export_bmesh_to_fbx(
        bm, "SM_HM_Camp_HearthAndWoodpile_V2",
        ["DarkJoinery", "SplitHeartwood", "ForgedGothicIron"],
        OUT_DIR / "SM_HM_Camp_HearthAndWoodpile_V2.fbx",
    )


def main():
    terrain_bvh = build_terrain_bvh()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0

    meta = {"version": "EntryCampUpgrade_V3_20261225", "assets": []}
    meta["assets"].append(build_shrine_dais_v2())
    meta["assets"].append(build_courtyard_path_v2(terrain_bvh))
    meta["assets"].append(build_expedition_tent_v2(
        "SM_HM_Camp_Tent_Workshop_V2",
        hx=220.0, hy=255.0, eave_z=194.0, ridge_z=320.0, porch_ext=88.0, side_awning_y=0.0,
        canvas_slot_name="CanvasWS", is_workshop=True,
    ))
    meta["assets"].append(build_expedition_tent_v2(
        "SM_HM_Camp_Tent_Quartermaster_V2",
        hx=192.0, hy=225.0, eave_z=190.0, ridge_z=314.0, porch_ext=72.0, side_awning_y=158.0,
        canvas_slot_name="CanvasQM", is_workshop=False,
    ))
    meta["assets"].append(build_field_cot_v2())
    meta["assets"].append(build_supply_sacks_v2())
    meta["assets"].append(build_table_map_props_v2())
    meta["assets"].append(build_open_journal_v2())
    meta["assets"].append(build_workshop_blueprint_v2())
    meta["assets"].append(build_hearth_and_woodpile_v2())

    blend_path = OUT_DIR / "HedgeMaze_EntryCamp_Upgrade_V2.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    meta_path = OUT_DIR / "entry_camp_v2_blender_meta.json"
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print("ENTRY_CAMP_V3_BLENDER_OK", str(meta_path), flush=True)


if __name__ == "__main__":
    main()
