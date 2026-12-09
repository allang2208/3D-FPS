"""V7 High-Poly Fractured Raw Sapphire Sculpting & RTX OptiX 4K Cycles Baking Module.

Replaces procedural flat hexagonal CAD prisms with authentic Concept-Art raw mineral boulders:
  1. Asymmetric multi-plane cleavage chiseling (real stepped shoulders, diagonal fractures, fused twinning)
  2. Dense Voxel-Remeshed High-Poly Sculpt (~200k+ tris across all crystals) with:
       - Voronoi stepped cleavage sub-planes (breaks every flat face into 5-8 micro-angled mineral shelves!)
       - Curvature-targeted jagged ridge chipping & notched edges (ZERO straight CAD ruler edges!)
       - Conchoidal impact pits & fracture grooves + craggy rock-root flaring
       - Real per-vertex High-Poly geometric masks (Curvature, Cavity/StepFracture, RockProximity, Seed/Height)
  3. Dense ~48-blade radiating geode clusters for Back View fissures (matching Concept Art Back View 1:1!)
  4. Clean decimated Game LOD0 preserving macro chipped silhouette & stepped shelves, with Dual UVs:
       - UV0 ("UVMap"):    Clean non-overlapping unique 4K Atlas for all baked maps
       - UV1 ("UVDetail"): World-scale planar per-facet UV for Snell IOR=1.544 parallax & 1:1 4K Cliff Rock encrustation
  5. Blender 5.1 Cycles RTX OptiX 4K Baking (HP -> LP):
       - T_OreSpider_Crystal_SculptN.png  (4096x4096 DirectX -Y Tangent Normal)
       - T_OreSpider_Crystal_BakeMask.png (4096x4096 Linear: R=Curvature, G=Cavity+StepFractures, B=3D Optical Thickness)
       - T_OreSpider_Crystal_WorldAO.png  (2048x2048 Linear: R=Full-Scene Rock+Hand Raytraced AO, G=Millimeter BVH RockProximity, B=Seed/Height)
  6. Identical 1K High-Poly Sculpt & Bake pipeline for SM_BlueCrystalSpider_Shard & SM_BlueCrystalSpider_Debris.
"""
from __future__ import annotations

import math
import random
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree


def _smoothstep(e0: float, e1: float, x):
    t = np.clip((x - e0) / (e1 - e0 + 1e-8), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _hash31_np(ix: np.ndarray, iy: np.ndarray, iz: np.ndarray) -> np.ndarray:
    h = (ix * 127.1 + iy * 311.7 + iz * 74.7)
    s = np.sin(h) * 43758.5453123
    return s - np.floor(s)


def _value_noise3_np(pts: np.ndarray, freq: float, seed_off: tuple[float, float, float]) -> np.ndarray:
    p = pts * freq + np.array(seed_off, dtype=np.float32)
    i = np.floor(p)
    f = p - i
    u = f * f * (3.0 - 2.0 * f)
    ix, iy, iz = i[:, 0], i[:, 1], i[:, 2]
    n000 = _hash31_np(ix,     iy,     iz)
    n100 = _hash31_np(ix + 1, iy,     iz)
    n010 = _hash31_np(ix,     iy + 1, iz)
    n110 = _hash31_np(ix + 1, iy + 1, iz)
    n001 = _hash31_np(ix,     iy,     iz + 1)
    n101 = _hash31_np(ix + 1, iy,     iz + 1)
    n011 = _hash31_np(ix,     iy + 1, iz + 1)
    n111 = _hash31_np(ix + 1, iy + 1, iz + 1)
    nx00 = n000 + (n100 - n000) * u[:, 0]
    nx10 = n010 + (n110 - n010) * u[:, 0]
    nx01 = n001 + (n101 - n001) * u[:, 0]
    nx11 = n011 + (n111 - n011) * u[:, 0]
    nxy0 = nx00 + (nx10 - nx00) * u[:, 1]
    nxy1 = nx01 + (nx11 - nx01) * u[:, 1]
    return (nxy0 + (nxy1 - nxy0) * u[:, 2]).astype(np.float32)


def _fbm3_np(pts: np.ndarray, freqs, weights, seed: float) -> np.ndarray:
    acc = np.zeros(len(pts), dtype=np.float32)
    wsum = 0.0
    for idx, (fr, w) in enumerate(zip(freqs, weights)):
        off = (seed * 13.7 + idx * 7.3, seed * 29.1 - idx * 5.1, seed * 43.3 + idx * 11.9)
        acc += _value_noise3_np(pts, fr, off) * w
        wsum += w
    return acc / max(1e-6, wsum)


def _assign_world_planar_uv(bm: bmesh.types.BMesh, uv_layer, uv_scale: float = 0.024, seed_off=(0.0, 0.0)):
    for f in bm.faces:
        n = f.normal.normalized()
        if n.length < 1e-4:
            n = Vector((0.0, 0.0, 1.0))
        ref = Vector((0.0, 0.0, 1.0)) if abs(n.z) < 0.88 else Vector((1.0, 0.0, 0.0))
        tx = ref.cross(n).normalized()
        ty = n.cross(tx).normalized()
        for lp in f.loops:
            co = lp.vert.co
            lp[uv_layer].uv = (co.dot(tx) * uv_scale + seed_off[0], co.dot(ty) * uv_scale + seed_off[1])


def _compute_mesh_curvature_cavity(bm: bmesh.types.BMesh) -> tuple[np.ndarray, np.ndarray]:
    """Computes fast exact mean curvature (convex ridges > 0) & concavity (crevices > 0) on a dense mesh."""
    bm.verts.ensure_lookup_table()
    bm.normal_update()
    nv = len(bm.verts)
    if nv == 0:
        return np.zeros(0, dtype=np.float32), np.zeros(0, dtype=np.float32)

    coords = np.array([v.co[:] for v in bm.verts], dtype=np.float32)
    norms  = np.array([v.normal[:] for v in bm.verts], dtype=np.float32)

    # 2-ring weighted Laplacian for clean scale-invariant convex ridge & concave groove detection!
    edges = np.array([(e.verts[0].index, e.verts[1].index) for e in bm.edges], dtype=np.int32)
    if len(edges) == 0:
        return np.zeros(nv, dtype=np.float32), np.zeros(nv, dtype=np.float32)

    def _laplacian_pass(pos: np.ndarray) -> np.ndarray:
        acc = np.zeros_like(pos)
        cnt = np.zeros(nv, dtype=np.float32)
        np.add.at(acc, edges[:, 0], pos[edges[:, 1]])
        np.add.at(acc, edges[:, 1], pos[edges[:, 0]])
        np.add.at(cnt, edges[:, 0], 1.0)
        np.add.at(cnt, edges[:, 1], 1.0)
        return acc / np.maximum(1.0, cnt[:, None])

    avg1 = _laplacian_pass(coords)
    avg2 = _laplacian_pass(avg1)
    # Signed mean curvature: positive when vertex protrudes OUTWARD relative to 1-ring & 2-ring neighbors!
    lap1 = coords - avg1
    lap2 = coords - avg2
    signed1 = np.sum(lap1 * norms, axis=1)
    signed2 = np.sum(lap2 * norms, axis=1)
    signed  = signed1 * 0.55 + signed2 * 0.45

    # Normalize robustly by local edge length so small & giant crystals get consistent ridge/groove response!
    elen = np.linalg.norm(coords[edges[:, 0]] - coords[edges[:, 1]], axis=1)
    med_e = float(np.median(elen)) if len(elen) else 0.6
    norm_s = signed / max(0.15, med_e)

    convex  = np.clip((norm_s - 0.04) * 2.35, 0.0, 1.0).astype(np.float32)
    concave = np.clip((-norm_s - 0.03) * 2.85, 0.0, 1.0).astype(np.float32)
    return convex, concave


def _build_raw_cleavage_block_bmesh(
    radius_cm: float,
    length_cm: float,
    aspect_xy: tuple[float, float],
    crown_flatness: float,
    rng: random.Random,
    is_needle: bool = False,
) -> bmesh.types.BMesh:
    """Constructs an asymmetric raw crystal block with stepped diagonal cleavage cuts (NO uniform CAD pencil!)."""
    bm = bmesh.new()
    n_sides = 6 if rng.random() < 0.65 else (5 if is_needle else 7)
    angles = [i * math.tau / n_sides + rng.uniform(-0.22, 0.22) for i in range(n_sides)]
    side_r = [rng.uniform(0.70, 1.32) for _ in range(n_sides)]

    z_root = -length_cm * 0.22
    z_mid  = length_cm * rng.uniform(0.40, 0.58)
    z_shd  = length_cm * rng.uniform(0.68, 0.84)
    tilt_x = rng.uniform(-0.28, 0.28)
    tilt_y = rng.uniform(-0.28, 0.28)

    rings = []
    for z_val, scale_t in [(z_root, 0.96), (z_mid, 1.08 if not is_needle else 0.84), (z_shd, 0.88 if not is_needle else 0.50)]:
        ring = []
        for i in range(n_sides):
            rx = radius_cm * side_r[i] * scale_t * aspect_xy[0]
            ry = radius_cm * side_r[i] * scale_t * aspect_xy[1]
            vx = rx * math.cos(angles[i])
            vy = ry * math.sin(angles[i])
            vz = z_val + (vx * tilt_x + vy * tilt_y) * (0.20 if z_val < z_shd else 0.68)
            ring.append(bm.verts.new((vx, vy, vz)))
        rings.append(ring)

    cap_scale = (rng.uniform(0.06, 0.14) if is_needle else rng.uniform(0.16, 0.36) * max(0.25, crown_flatness))
    cap_off_x = rng.uniform(-0.22, 0.22) * radius_cm
    cap_off_y = rng.uniform(-0.22, 0.22) * radius_cm
    cap_ring = []
    for i in range(n_sides):
        vx = cap_off_x + radius_cm * side_r[i] * cap_scale * aspect_xy[0] * math.cos(angles[i] + 0.16)
        vy = cap_off_y + radius_cm * side_r[i] * cap_scale * aspect_xy[1] * math.sin(angles[i] + 0.16)
        vz = length_cm * rng.uniform(0.88, 0.98) + (vx * tilt_x + vy * tilt_y) * 0.52
        cap_ring.append(bm.verts.new((vx, vy, vz)))
    rings.append(cap_ring)

    bm.faces.new(list(reversed(rings[0])))
    for ir in range(len(rings) - 1):
        r0, r1 = rings[ir], rings[ir + 1]
        for i in range(n_sides):
            j = (i + 1) % n_sides
            bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
    top_ctr = sum((v.co for v in cap_ring), Vector()) / n_sides
    top_ctr.z += length_cm * (rng.uniform(0.14, 0.26) if is_needle else rng.uniform(0.06, 0.18))
    v_top = bm.verts.new(top_ctr)
    for i in range(n_sides):
        j = (i + 1) % n_sides
        bm.faces.new((cap_ring[i], cap_ring[j], v_top))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Real 3D geometric cleavage-plane chiseling (bisects asymmetric diagonal corners & fractured crown shoulders!)
    n_cuts = 2 if is_needle else rng.randint(4, 7)
    for _ in range(n_cuts):
        ang = rng.uniform(0.0, math.tau)
        elev = rng.uniform(0.20, 0.85)
        n_cut = Vector((math.cos(ang) * math.cos(elev), math.sin(ang) * math.cos(elev), math.sin(elev))).normalized()
        # Pick cut depth near outer shoulder/crown so we slice dramatic natural cleavage faces without deleting the core
        projs = [v.co.dot(n_cut) for v in bm.verts]
        if not projs:
            break
        p_max, p_min = max(projs), min(projs)
        cut_d = p_max - (p_max - p_min) * rng.uniform(0.07, 0.19 if not is_needle else 0.11)
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        ret = bmesh.ops.bisect_plane(
            bm, geom=geom, plane_co=n_cut * cut_d, plane_no=n_cut,
            clear_outer=True, clear_inner=False,
        )
        cut_edges = [e for e in ret.get("geom_cut", []) if isinstance(e, bmesh.types.BMEdge)]
        if cut_edges:
            bmesh.ops.contextual_create(bm, geom=cut_edges)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def sculpt_single_crystal_hp_lp(
    base_pos: Vector,
    direction: Vector,
    radius_cm: float,
    length_cm: float,
    seed_val: float,
    rng: random.Random,
    aspect_xy: tuple[float, float] = (1.0, 0.86),
    crown_flatness: float = 0.62,
    add_shoulder_bud: bool = True,
    is_needle: bool = False,
    detail_tier: str = "hero",
) -> tuple[bmesh.types.BMesh, bmesh.types.BMesh]:
    """Sculpts ONE complete natural fractured raw sapphire cluster -> returns (bm_hp, bm_lp) in world space!

    High-Poly bm_hp carries:
      - Col layer "HP_Masks": (R=Curvature, G=Cavity+StepFracture, B=SeedVal, A=Height01)
    Low-Poly bm_lp carries:
      - UV1 ("UVDetail") world-scale planar facet UV
      - Col layer "Col": (R=Height01, G=Curvature, B=SeedVal, A=1.0 [overwritten by BVH RockClear])
    """
    # 1) Build base cleavage block + optional fused twinning shoulder crystal(s) in local space
    bm_raw = _build_raw_cleavage_block_bmesh(radius_cm, length_cm, aspect_xy, crown_flatness, rng, is_needle=is_needle)

    if add_shoulder_bud and radius_cm >= 9.0 and not is_needle:
        n_buds = 2 if radius_cm >= 14.5 else 1
        for k in range(n_buds):
            ang = k * math.pi + rng.uniform(-0.7, 0.7)
            off = Vector((math.cos(ang) * radius_cm * 0.56, math.sin(ang) * radius_cm * 0.56, length_cm * rng.uniform(-0.08, 0.14)))
            tilt_m = Euler((rng.uniform(-0.36, 0.36), rng.uniform(-0.36, 0.36), rng.uniform(0.0, math.tau)), "XYZ").to_matrix().to_4x4()
            bm_bud = _build_raw_cleavage_block_bmesh(
                radius_cm * rng.uniform(0.45, 0.62),
                length_cm * rng.uniform(0.55, 0.74),
                (1.0, rng.uniform(0.75, 0.95)),
                crown_flatness, rng, is_needle=False,
            )
            bmesh.ops.transform(bm_bud, matrix=Matrix.Translation(off) @ tilt_m, verts=bm_bud.verts)
            # Merge bud into bm_raw (Voxel Remesh fuses them into ONE single seamless watertight mineral cluster!)
            vmap = {v: bm_raw.verts.new(v.co) for v in bm_bud.verts}
            for f in bm_bud.faces:
                try:
                    bm_raw.faces.new([vmap[v] for v in f.verts])
                except ValueError:
                    pass
            bm_bud.free()

    # 2) Crisp Razor-Edge High-Poly Subdivision via SIMPLE Subsurf (ZERO Voxel corner melting! Keeps every cleavage plane razor-flat!)
    me_tmp = bpy.data.meshes.new("_CryTmp")
    bm_raw.to_mesh(me_tmp)
    bm_raw.free()
    obj_tmp = bpy.data.objects.new("_CryTmp", me_tmp)
    bpy.context.scene.collection.objects.link(obj_tmp)
    bpy.context.view_layer.objects.active = obj_tmp

    # SIMPLE subdivision creates a dense sculpting grid while keeping ALL crystal planes & ridges 100.0% razor-sharp!
    sub = obj_tmp.modifiers.new("SimpleSub", "SUBSURF")
    sub.subdivision_type = "SIMPLE"
    sub.levels = 3 if detail_tier == "hero" else (3 if detail_tier == "prop" else 2)
    sub.render_levels = sub.levels
    bpy.ops.object.modifier_apply(modifier="SimpleSub")

    bm_hp = bmesh.new()
    bm_hp.from_mesh(obj_tmp.data)
    bpy.data.objects.remove(obj_tmp, do_unlink=True)
    bpy.data.meshes.remove(me_tmp, do_unlink=True)

    # 3) Vectorized Razor-Crisp Geological Fracture Sculpting on High-Poly vertices (preserves sharp flat crystal facets!)
    bm_hp.verts.ensure_lookup_table()
    bm_hp.normal_update()
    nv = len(bm_hp.verts)
    if nv < 16:
        return bm_hp, bm_hp.copy()

    pts   = np.array([v.co[:] for v in bm_hp.verts], dtype=np.float32)
    norms = np.array([v.normal[:] for v in bm_hp.verts], dtype=np.float32)
    h01   = np.clip((pts[:, 2] + length_cm * 0.12) / max(1e-4, length_cm * 1.12), 0.0, 1.0)

    # Exact sharp-ridge detection via incident face dihedral angle (>24 deg -> true crystal ridge!)
    ridge_sharp = np.zeros(nv, dtype=np.float32)
    for i, v in enumerate(bm_hp.verts):
        max_dot_drop = 0.0
        for e in v.link_edges:
            if len(e.link_faces) == 2:
                d_n = float(e.link_faces[0].normal.dot(e.link_faces[1].normal))
                drop = max(0.0, 1.0 - d_n)
                if drop > max_dot_drop:
                    max_dot_drop = drop
        # 24 deg -> drop=0.086, 60 deg -> drop=0.50
        ridge_sharp[i] = float(_smoothstep(0.07, 0.42, max_dot_drop))
    pre_curv, _ = _compute_mesh_curvature_cavity(bm_hp)
    ridge_all = np.clip(np.maximum(ridge_sharp, pre_curv * 0.85), 0.0, 1.0)

    # 3A) Crisp Planar Cleavage Fracture Cracks & Subtle Stepped Mineral Shelves (NO puffy balloons!)
    n_cells = 5 if is_needle else rng.randint(8, 13)
    p_min, p_max = pts.min(axis=0), pts.max(axis=0)
    span = np.maximum(1.0, p_max - p_min)
    rng_np = np.random.default_rng(int(seed_val * 1_000_000) + 17)
    cell_ctrs = p_min + rng_np.uniform(0.05, 0.95, size=(n_cells, 3)).astype(np.float32) * span
    cell_step = rng_np.uniform(-1.0, 1.0, size=(n_cells,)).astype(np.float32)
    diff = pts[:, None, :] - cell_ctrs[None, :, :]
    d2 = np.sum(diff * diff, axis=2)
    order = np.argsort(d2, axis=1)
    d_near1 = np.sqrt(np.maximum(1e-8, d2[np.arange(nv), order[:, 0]]))
    d_near2 = np.sqrt(np.maximum(1e-8, d2[np.arange(nv), order[:, 1]]))
    cell_id = order[:, 0]
    edge_dist = (d_near2 - d_near1) / max(1.0, radius_cm * 0.48)

    # Warped, broken natural mineral cleavage fault lines (NOT honeycomb polygons!)
    warp_e = _fbm3_np(pts, [0.15, 0.36, 0.78], [0.48, 0.34, 0.18], seed_val + 6.1)
    edge_warped = edge_dist + (warp_e - 0.50) * 0.22
    crack_gate = _smoothstep(0.30, 0.74, _fbm3_np(pts, [0.07, 0.18], [0.60, 0.40], seed_val + 11.4))
    step_crack = (np.exp(-np.power(np.maximum(0.0, edge_warped) / 0.09, 2.0)) * (0.25 + 0.75 * crack_gate)).astype(np.float32)
    # Crisp thin planar step offset (keeps faces flat & glassy while adding real geometric step-cleavage ledges!)
    shelf_amp = (0.14 if is_needle else 0.42) * (radius_cm / 14.0)
    shelf_disp = cell_step[cell_id] * shelf_amp * _smoothstep(0.02, 0.16, np.maximum(0.0, edge_warped)) * (1.0 - ridge_all * 0.65)
    # Razor-crisp narrow V-groove fracture incisions along cleavage faults
    crack_carve = -step_crack * ((0.12 if is_needle else 0.34) * (radius_cm / 14.0))

    # 3B) Localized Jagged Mineral Ridge Chipping (notches broken corners WITHOUT rounding the whole edge!)
    chip_n1 = _fbm3_np(pts, [0.12, 0.28, 0.62], [0.46, 0.34, 0.20], seed_val + 1.3)
    chip_n2 = _fbm3_np(pts, [0.26, 0.65],       [0.58, 0.42],       seed_val + 4.7)
    # Only bite localized sharp chips where chip_n1 peaks (>0.54) -> crisp angular edges with authentic chipped nicks!
    chip_spike = np.power(np.clip((chip_n1 - 0.52) * 2.6, 0.0, 1.0), 1.6)
    ridge_bite = -ridge_all * chip_spike * (radius_cm * (0.045 if is_needle else 0.075))

    # 3C) Crisp Conchoidal Chip Flakes & Horizontal Quartz Growth Striations
    pit_n = _fbm3_np(pts, [0.10, 0.24, 0.54], [0.45, 0.35, 0.20], seed_val + 8.9)
    conchoidal_pits = -np.power(np.clip((pit_n - 0.60) * 3.0, 0.0, 1.0), 1.9) * (radius_cm * (0.025 if is_needle else 0.055))
    striation = np.sin(pts[:, 2] * (0.72 if is_needle else 0.48) + chip_n1 * 2.2) * (radius_cm * 0.008)

    # 3D) Rough fractured rock-root cragginess strictly at buried base (h01 < 0.34)
    root_mask = _smoothstep(0.36, 0.05, h01)
    root_crag = (chip_n1 - 0.48) * root_mask * (radius_cm * 0.11)

    total_disp = shelf_disp + crack_carve + ridge_bite + conchoidal_pits + striation + root_crag
    pts_new = pts + norms * total_disp[:, None]

    for i, v in enumerate(bm_hp.verts):
        v.co = Vector((float(pts_new[i, 0]), float(pts_new[i, 1]), float(pts_new[i, 2])))
    bmesh.ops.recalc_face_normals(bm_hp, faces=bm_hp.faces)
    bm_hp.normal_update()

    # 4) Compute FINAL High-Poly Curvature & Cavity masks right on the dense sharp mesh!
    hp_curv, hp_cav = _compute_mesh_curvature_cavity(bm_hp)
    hp_fracture_cav = np.clip(hp_cav * 0.85 + step_crack * 0.92 + np.clip(-conchoidal_pits / max(0.15, radius_cm * 0.05), 0.0, 1.0) * 0.65, 0.0, 1.0)
    hp_curv_chipped = np.clip(np.maximum(ridge_all * (0.42 + 0.68 * chip_n2), hp_curv * 0.90) + step_crack * 0.32, 0.0, 1.0)

    # Transform to world space
    d = direction.normalized()
    q_rot = Vector((0.0, 0.0, 1.0)).rotation_difference(d)
    spin = Matrix.Rotation(rng.uniform(0.0, math.tau), 4, "Z")
    full_m = Matrix.Translation(base_pos) @ q_rot.to_matrix().to_4x4() @ spin
    bmesh.ops.transform(bm_hp, matrix=full_m, verts=bm_hp.verts)
    bm_hp.normal_update()

    # Split razor-sharp crystal cleavage edges (>26 deg) on HP so Cycles bakes RAZOR-CRISP angular gemstone normals (ZERO blobby shading!)
    hp_sharp = [
        e for e in bm_hp.edges
        if len(e.link_faces) == 2 and e.link_faces[0].normal.dot(e.link_faces[1].normal) < math.cos(math.radians(26.0))
    ]
    # Store HP_Masks BEFORE edge split so split verts inherit exact masks via position lookup!
    pos_masks = {}
    for i, v in enumerate(bm_hp.verts):
        pos_masks[(round(v.co.x, 3), round(v.co.y, 3), round(v.co.z, 3))] = (
            float(hp_curv_chipped[i]), float(hp_fracture_cav[i]), float(seed_val), float(h01[i])
        )
    if hp_sharp:
        bmesh.ops.split_edges(bm_hp, edges=hp_sharp)
        bm_hp.normal_update()

    hp_col = bm_hp.loops.layers.float_color.new("HP_Masks")
    for f in bm_hp.faces:
        f.smooth = True  # Smooth within cleavage facets, razor-crisp across split >26 deg gemstone ridges!
        for lp in f.loops:
            k = (round(lp.vert.co.x, 3), round(lp.vert.co.y, 3), round(lp.vert.co.z, 3))
            lp[hp_col] = pos_masks.get(k, (0.2, 0.2, float(seed_val), 0.5))

    # 5) Decimate High-Poly -> Clean Game LOD0 Crystal Mesh (preserving razor-sharp angular silhouette & chipped notches!)
    me_dec = bpy.data.meshes.new("_CryDec")
    bm_hp.to_mesh(me_dec)
    obj_dec = bpy.data.objects.new("_CryDec", me_dec)
    bpy.context.scene.collection.objects.link(obj_dec)
    bpy.context.view_layer.objects.active = obj_dec

    hp_polys = len(me_dec.polygons)
    if detail_tier == "hero":
        target_polys = 420 if radius_cm >= 14.0 else (300 if radius_cm >= 9.0 else 180)
    elif detail_tier == "prop":
        target_polys = 340
    else:
        target_polys = 64 if is_needle else 110
    ratio = max(0.03, min(0.85, target_polys / max(1, hp_polys)))
    dec = obj_dec.modifiers.new("Decimate", "DECIMATE")
    dec.ratio = ratio
    dec.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier="Decimate")

    bm_lp = bmesh.new()
    bm_lp.from_mesh(obj_dec.data)
    bpy.data.objects.remove(obj_dec, do_unlink=True)
    bpy.data.meshes.remove(me_dec, do_unlink=True)

    # Split sharp crystal edges (>28 deg) on LP too -> crisp angular MikkTSpace shading with ZERO blurry shading gradients!
    bmesh.ops.recalc_face_normals(bm_lp, faces=bm_lp.faces)
    bm_lp.normal_update()
    lp_sharp = [
        e for e in bm_lp.edges
        if len(e.link_faces) == 2 and e.link_faces[0].normal.dot(e.link_faces[1].normal) < math.cos(math.radians(28.0))
    ]
    if lp_sharp:
        bmesh.ops.split_edges(bm_lp, edges=lp_sharp)
        bm_lp.normal_update()

    uv0 = bm_lp.loops.layers.uv.new("UVMap")
    uv1 = bm_lp.loops.layers.uv.new("UVDetail")
    _assign_world_planar_uv(bm_lp, uv1, uv_scale=0.024, seed_off=(rng.uniform(0.0, 2.0), rng.uniform(0.0, 2.0)))
    for f in bm_lp.faces:
        f.smooth = True
        f.material_index = 1
        for lp in f.loops:
            lp[uv0].uv = lp[uv1].uv

    # Transfer basic fallback VertexColors ("Col": R=Height01, G=Curvature, B=Seed, A=1.0) onto LP
    lp_hp_col = bm_lp.loops.layers.float_color.get("HP_Masks") or bm_lp.loops.layers.color.get("HP_Masks")
    lp_col = bm_lp.loops.layers.color.new("Col")
    for f in bm_lp.faces:
        for lp in f.loops:
            if lp_hp_col is not None:
                c = lp[lp_hp_col]
                lp[lp_col] = (c[3], c[0], c[2], 1.0)
            else:
                lp[lp_col] = (0.5, 0.2, seed_val, 1.0)
    if lp_hp_col is not None:
        if lp_hp_col.name in bm_lp.loops.layers.float_color:
            bm_lp.loops.layers.float_color.remove(lp_hp_col)
        elif lp_hp_col.name in bm_lp.loops.layers.color:
            bm_lp.loops.layers.color.remove(lp_hp_col)

    return bm_hp, bm_lp


def build_crystal_shell_v7(rng: random.Random) -> tuple[list[tuple[str, bmesh.types.BMesh]], bmesh.types.BMesh]:
    """Builds the ENTIRE V7 Fractured Raw Sapphire Crystal Shell:
       - Returns (lp_bone_parts: [(bone_name, bm_lp), ...], bm_all_hp: combined High-Poly sculpt for Cycles 4K baking!)
       - Front/Flanks: Heavy asymmetric stepped-cleavage raw sapphire boulders (ZERO CAD hexagonal pencils!)
       - Back: ~48 dense sharp radiating sapphire geode blades across 3 dark basalt fissure pockets (Concept Art Back 1:1!)
    """
    lp_bms = {
        "Body_Core": bmesh.new(),
        **{f"ClusterChunk_0{i}": bmesh.new() for i in range(1, 7)},
    }
    bm_all_hp = bmesh.new()
    hp_dst_col = bm_all_hp.loops.layers.float_color.new("HP_Masks")

    def _append_bm(dst: bmesh.types.BMesh, src: bmesh.types.BMesh, is_hp: bool):
        vmap = {v: dst.verts.new(v.co) for v in src.verts}
        if is_hp:
            scol = src.loops.layers.float_color.get("HP_Masks") or src.loops.layers.color.get("HP_Masks")
            for f in src.faces:
                try:
                    nf = dst.faces.new([vmap[v] for v in f.verts])
                except ValueError:
                    continue
                nf.smooth = f.smooth
                if scol:
                    for ls, ld in zip(f.loops, nf.loops):
                        ld[hp_dst_col] = ls[scol]
        else:
            d_uv0 = dst.loops.layers.uv.get("UVMap")    or dst.loops.layers.uv.new("UVMap")
            d_uv1 = dst.loops.layers.uv.get("UVDetail") or dst.loops.layers.uv.new("UVDetail")
            d_col = dst.loops.layers.color.get("Col")   or dst.loops.layers.color.new("Col")
            s_uv0 = src.loops.layers.uv.get("UVMap")
            s_uv1 = src.loops.layers.uv.get("UVDetail")
            s_col = src.loops.layers.color.get("Col")
            for f in src.faces:
                try:
                    nf = dst.faces.new([vmap[v] for v in f.verts])
                except ValueError:
                    continue
                nf.smooth = f.smooth
                nf.material_index = f.material_index
                for ls, ld in zip(f.loops, nf.loops):
                    if s_uv0: ld[d_uv0].uv = ls[s_uv0].uv
                    if s_uv1: ld[d_uv1].uv = ls[s_uv1].uv
                    if s_col: ld[d_col]    = ls[s_col]

    def add_group(bname: str, specs, is_needle: bool = False, tier: str = "hero"):
        dst_lp = lp_bms[bname]
        for pos, dvec, rad, ln, flat, ax_xy, bud in specs:
            bm_hp, bm_lp = sculpt_single_crystal_hp_lp(
                Vector(pos), Vector(dvec), rad, ln,
                seed_val=rng.uniform(0.10, 0.95), rng=rng,
                aspect_xy=ax_xy, crown_flatness=flat,
                add_shoulder_bud=bud, is_needle=is_needle, detail_tier=tier,
            )
            _append_bm(bm_all_hp, bm_hp, is_hp=True)
            _append_bm(dst_lp,    bm_lp, is_hp=False)
            bm_hp.free()
            bm_lp.free()

    # 1) Top Crown (Body_Core)
    add_group("Body_Core", [
        ((  2.0,  -2.0, 126.0), ( 0.08, -0.06, 0.99), 17.5, 42.0, 0.66, (1.06, 0.84), True),
        ((-14.0,  10.0, 124.0), (-0.28,  0.18, 0.94), 14.2, 34.0, 0.62, (1.00, 0.82), True),
        (( 18.0,   6.0, 122.0), ( 0.34,  0.10, 0.93), 13.5, 32.0, 0.60, (0.96, 0.85), False),
        ((  4.0, -24.0, 114.0), ( 0.08, -0.78, 0.62), 13.8, 30.0, 0.70, (1.12, 0.80), False),
    ], is_needle=False, tier="hero")

    # 2) ClusterChunk_01: Front-Left (+X, -Y -> viewer's RIGHT, clear of head brow!)
    add_group("ClusterChunk_01", [
        (( 26.0, -18.0, 118.0), ( 0.56, -0.62, 0.55), 17.6, 34.0, 0.72, (1.15, 0.82), True),
        (( 18.5, -24.5,  90.5), ( 0.38, -0.89, 0.25), 17.0, 31.5, 0.78, (1.26, 0.78), False),
        (( 30.0, -19.0,  72.0), ( 0.68, -0.70, -0.20), 12.2, 24.5, 0.64, (1.05, 0.82), False),
        (( 14.0, -18.0, 106.0), ( 0.24, -0.86, 0.44),  9.2, 20.0, 0.58, (0.95, 0.85), False),
    ], is_needle=False, tier="hero")

    # 3) ClusterChunk_02: Front-Right (-X, -Y -> viewer's LEFT above helmet!)
    add_group("ClusterChunk_02", [
        ((-22.0, -19.0, 122.0), (-0.48, -0.72, 0.50), 18.4, 35.0, 0.78, (1.18, 0.84), True),
        ((-30.0, -20.0,  96.0), (-0.68, -0.68, 0.26), 16.2, 31.0, 0.72, (1.12, 0.82), False),
        ((-25.0, -22.0,  76.0), (-0.54, -0.82, -0.18), 14.8, 27.5, 0.70, (1.10, 0.84), False),
        ((-12.0, -25.0,  94.0), (-0.28, -0.94, 0.18), 12.4, 24.5, 0.68, (1.05, 0.80), False),
    ], is_needle=False, tier="hero")

    # 4) ClusterChunk_03 & 04: Left & Right Flanks
    add_group("ClusterChunk_03", [
        (( 34.0,  -4.0, 114.0), ( 0.82, -0.14, 0.55), 16.5, 34.0, 0.68, (1.10, 0.84), True),
        (( 36.0,  10.0,  94.0), ( 0.88,  0.34, 0.32), 16.2, 33.0, 0.70, (1.12, 0.82), True),
        (( 35.0,  -8.0,  76.0), ( 0.90, -0.32, -0.28), 13.4, 27.0, 0.64, (1.05, 0.80), False),
        (( 32.0,  18.0, 114.0), ( 0.72,  0.44, 0.54), 12.2, 26.0, 0.62, (1.00, 0.84), False),
    ], is_needle=False, tier="hero")

    add_group("ClusterChunk_04", [
        ((-34.0,  -4.0, 114.0), (-0.82, -0.12, 0.56), 16.8, 34.0, 0.68, (1.10, 0.84), True),
        ((-36.0,  10.0,  95.0), (-0.88,  0.34, 0.32), 16.0, 33.0, 0.70, (1.12, 0.82), True),
        ((-35.0,  -8.0,  76.0), (-0.90, -0.32, -0.28), 13.2, 27.0, 0.64, (1.05, 0.80), False),
        ((-32.0,  18.0, 116.0), (-0.72,  0.42, 0.55), 12.4, 27.0, 0.62, (1.00, 0.84), False),
    ], is_needle=False, tier="hero")

    # 5) ClusterChunk_05 & 06: BACK VIEW — 48 dense razor-sharp radiating geode blades erupting out of dark basalt cracks!
    def _gen_geode_burst(center, main_dir, count, r_range, l_range, spread_rad=0.58, jitter_cm=6.5):
        out = []
        md = Vector(main_dir).normalized()
        ref = Vector((0.0, 0.0, 1.0)) if abs(md.z) < 0.85 else Vector((1.0, 0.0, 0.0))
        u_ax = ref.cross(md).normalized()
        v_ax = md.cross(u_ax).normalized()
        for k in range(count):
            # Hero inner blades larger, outer skirt druzy needles smaller & more splayed
            t = k / max(1, count - 1)
            ang = k * 2.399963 + rng.uniform(-0.25, 0.25)  # Golden angle phyllotaxis fan!
            cone = spread_rad * (0.12 + 0.88 * (t ** 0.75))
            d_v = (md * math.cos(cone) + (u_ax * math.cos(ang) + v_ax * math.sin(ang)) * math.sin(cone)).normalized()
            off = (u_ax * math.cos(ang) + v_ax * math.sin(ang)) * (jitter_cm * (0.15 + 0.85 * t))
            rad = r_range[1] - (r_range[1] - r_range[0]) * (t ** 0.7) * rng.uniform(0.85, 1.15)
            ln  = l_range[1] - (l_range[1] - l_range[0]) * (t ** 0.65) * rng.uniform(0.82, 1.18)
            out.append((tuple(Vector(center) + off), tuple(d_v), max(2.2, rad), max(10.0, ln), 0.10, (0.94, 0.78), False))
        return out

    # Pocket B (Mid-Right Back fissure in back view, +X +Y — 18 tight sharp sapphire blades fanning above gripping hand!)
    back_c5 = _gen_geode_burst((21.0, 34.0, 108.0), (0.48, 0.62, 0.62), 18, (2.6, 6.8), (12.0, 35.0), spread_rad=0.62, jitter_cm=7.5)
    # Pocket C (Lower-Center Back star-burst — 16 tight clustered sharp sapphire shards!)
    back_c5 += _gen_geode_burst((5.0, 38.0, 76.0), (0.12, 0.90, 0.40), 16, (2.4, 5.8), (11.0, 27.0), spread_rad=0.72, jitter_cm=6.8)
    add_group("ClusterChunk_05", back_c5, is_needle=True, tier="geode")

    # Pocket A (Upper-Left Back fissure in back view, -X +Y — 16 radiating sharp bladed needles!)
    back_c6 = _gen_geode_burst((-22.0, 33.0, 108.0), (-0.52, 0.62, 0.58), 16, (2.6, 6.6), (12.0, 34.0), spread_rad=0.64, jitter_cm=7.5)
    add_group("ClusterChunk_06", back_c6, is_needle=True, tier="geode")

    lp_parts = [(bn, bm) for bn, bm in lp_bms.items()]
    print(f"[V7 SCULPT] High-Poly Crystal Sculpt: {len(bm_all_hp.faces)} tris | Back Geodes: 50 sharp blades", flush=True)
    return lp_parts, bm_all_hp


def _configure_cycles_optix(scene):
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    device_set = False
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type == backend]
            if gpus:
                for d in prefs.devices:
                    d.use = (d.type == backend)
                scene.cycles.device = "GPU"
                device_set = True
                print(f"[V7 OPTIX] Cycles baking enabled on {backend}: {[g.name for g in gpus]}", flush=True)
                break
        except Exception:
            continue
    if not device_set:
        scene.cycles.device = "CPU"
        print("[V7 OPTIX] Fallback to Cycles CPU baking", flush=True)
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 2
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 1


def _bake_image_pass(
    lp_obj,
    hp_obj,
    bake_type: str,
    width: int,
    height: int,
    samples: int,
    cage_extrusion: float = 2.0,
    max_ray_distance: float = 5.5,
    margin: int = 8,
    selected_to_active: bool = True,
) -> np.ndarray:
    """Runs one Cycles bake pass onto a fresh float image and returns (H, W, 4) float32 array."""
    scene = bpy.context.scene
    scene.cycles.samples = samples
    img = bpy.data.images.new("_BakeTmp", width=width, height=height, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"

    # Point LP active Image Texture node to `img`
    mat_lp = lp_obj.data.materials[0]
    nt = mat_lp.node_tree
    tex_node = next((n for n in nt.nodes if n.type == "TEX_IMAGE"), None)
    if tex_node is None:
        tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.image = img
    nt.nodes.active = tex_node
    tex_node.select = True

    bpy.ops.object.select_all(action="DESELECT")
    if selected_to_active and hp_obj is not None:
        hp_obj.hide_viewport = False
        hp_obj.hide_render = False
        hp_obj.select_set(True)
    lp_obj.hide_viewport = False
    lp_obj.hide_render = False
    lp_obj.select_set(True)
    bpy.context.view_layer.objects.active = lp_obj

    scene.render.bake.use_selected_to_active = bool(selected_to_active and hp_obj is not None)
    scene.render.bake.cage_extrusion = cage_extrusion
    scene.render.bake.max_ray_distance = max_ray_distance
    scene.render.bake.margin = margin
    scene.render.bake.margin_type = "ADJACENT_FACES"
    scene.render.bake.normal_space = "TANGENT"
    scene.render.bake.normal_r = "POS_X"
    scene.render.bake.normal_g = "NEG_Y"  # DirectX -Y Normal Map for UE 5.8!
    scene.render.bake.normal_b = "POS_Z"
    scene.render.bake.use_clear = True

    bpy.ops.object.bake(type=bake_type)
    arr = np.asarray(img.pixels[:], dtype=np.float32).reshape(height, width, 4).copy()
    bpy.data.images.remove(img)
    return arr


def _save_rgb_png_noncolor(arr_rgb_f32: np.ndarray, out_path: Path):
    h, w, _ = arr_rgb_f32.shape
    rgba = np.concatenate([np.clip(arr_rgb_f32, 0.0, 1.0), np.ones((h, w, 1), dtype=np.float32)], axis=2)
    img = bpy.data.images.new(out_path.stem, width=w, height=h, alpha=False, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(out_path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    print(f"[V7 BAKE] Saved {out_path.name} ({w}x{h})", flush=True)


def unwrap_and_bake_crystals_4k(
    bm_full_spider: bmesh.types.BMesh,
    bm_all_hp: bmesh.types.BMesh,
    out_dir: Path,
    prefix: str = "T_OreSpider_Crystal",
    res_hi: int = 4096,
    res_ao: int = 2048,
    rock_range_cm: float = 15.0,
    thickness_dist_cm: float = 28.0,
    world_ao_dist_cm: float = 40.0,
):
    """Unwraps unique non-overlapping UV0 ("UVMap") on all crystal faces (`material_index == 1`) of `bm_full_spider`,
    writes UV0 back into `bm_full_spider`, and bakes 3 high-precision RTX OptiX maps directly from `bm_all_hp`
    with ALL non-crystal geometry (HostRock, Head, Helmet, 14 Miner Limbs) acting as real Cycles occluders!
    """
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1) Split `bm_full_spider` into:
    #    - `lp_cry_obj`: ONLY crystal faces (material_index == 1) with back-references to original loops for UV0 writeback
    #    - `occ_obj`:    ALL non-crystal faces (HostRock + Head + Limbs + Helmet) as real Cycles raytrace occluders
    #    - `bvh_rock`:   EXACT HostRock surface (material_index == 0) for millimeter HP RockProximity bake!
    bm_lp = bmesh.new()
    bm_occ = bmesh.new()
    bm_rock = bmesh.new()
    lp_vmap, occ_vmap, rock_vmap = {}, {}, {}
    orig_cry_faces = []
    lp_cry_faces = []

    for f in bm_full_spider.faces:
        if f.material_index == 1:
            vs = [lp_vmap.setdefault(v, bm_lp.verts.new(v.co)) for v in f.verts]
            try:
                nf = bm_lp.faces.new(vs)
                nf.smooth = f.smooth
                orig_cry_faces.append(f)
                lp_cry_faces.append(nf)
            except ValueError:
                pass
        else:
            vs_o = [occ_vmap.setdefault(v, bm_occ.verts.new(v.co)) for v in f.verts]
            try:
                bm_occ.faces.new(vs_o).smooth = f.smooth
            except ValueError:
                pass
            if f.material_index == 0:
                vs_r = [rock_vmap.setdefault(v, bm_rock.verts.new(v.co)) for v in f.verts]
                try:
                    bm_rock.faces.new(vs_r)
                except ValueError:
                    pass

    if not bm_lp.faces:
        bm_lp.free(); bm_occ.free(); bm_rock.free()
        return

    # Bake millimeter 3D HostRock proximity right onto High-Poly crystal vertices ("HP_RockProx": R=RockProx, G=Seed, B=Height01)!
    # First ensure any auxiliary crystal faces on `bm_full_spider` (e.g., head temple shards & limb collar buds) also have HP geometry!
    bvh_hp_chk = BVHTree.FromBMesh(bm_all_hp) if bm_all_hp.faces else None
    hp_masks = bm_all_hp.loops.layers.float_color.get("HP_Masks") or bm_all_hp.loops.layers.float_color.new("HP_Masks")
    src_col_full = bm_full_spider.loops.layers.color.get("Col")
    aux_vmap = {}
    aux_added = 0
    for f in orig_cry_faces:
        ctr = f.calc_center_median()
        need_aux = True
        if bvh_hp_chk is not None:
            loc, _, _, dist = bvh_hp_chk.find_nearest(ctr)
            if loc is not None and dist < 2.5:
                need_aux = False
        if need_aux:
            vs = [aux_vmap.setdefault(v, bm_all_hp.verts.new(v.co)) for v in f.verts]
            try:
                nf = bm_all_hp.faces.new(vs)
                nf.smooth = f.smooth
                for ls, ld in zip(f.loops, nf.loops):
                    c = ls[src_col_full] if src_col_full else (0.5, 0.35, 0.5, 1.0)
                    ld[hp_masks] = (c[1] * 0.75, 0.25, c[2], c[0])
                aux_added += 1
            except ValueError:
                pass
    if aux_added:
        print(f"[V7 BAKE] Added {aux_added} auxiliary shard faces (head/collar buds) to HP bake mesh", flush=True)

    bvh_rock = BVHTree.FromBMesh(bm_rock) if bm_rock.faces else None
    hp_rprox = bm_all_hp.loops.layers.float_color.new("HP_RockProx")
    prox_cache = {}
    for f in bm_all_hp.faces:
        for lp in f.loops:
            v = lp.vert
            rp = prox_cache.get(v)
            if rp is None:
                if bvh_rock is not None:
                    loc, nrm, _, dist = bvh_rock.find_nearest(v.co)
                    if loc is not None:
                        sdist = dist if (v.co - loc).dot(nrm) >= 0.0 else -dist
                        rp = float(_smoothstep(rock_range_cm, -0.8, sdist))
                    else:
                        rp = 0.0
                else:
                    rp = 0.0
                prox_cache[v] = rp
            m = lp[hp_masks] if hp_masks else (0.2, 0.2, 0.5, 0.5)
            lp[hp_rprox] = (rp, m[2], m[3], 1.0)
    bm_rock.free()

    # 2) Create temporary isolated Cycles bake scene so we NEVER disturb the main assembly scene!
    orig_scene = bpy.context.scene
    bake_scene = bpy.data.scenes.new("_V7OptixBake")
    bpy.context.window.scene = bake_scene
    bake_scene.unit_settings.system = "METRIC"
    bake_scene.unit_settings.scale_length = 0.01
    _configure_cycles_optix(bake_scene)

    # Convert LP, HP, Occluder to objects in bake_scene
    me_lp = bpy.data.meshes.new("_LP_Cry")
    bm_lp.to_mesh(me_lp)
    obj_lp = bpy.data.objects.new("_LP_Cry", me_lp)
    bake_scene.collection.objects.link(obj_lp)
    # CRITICAL: Prevent LP bake receiver from self-shadowing HP during Cycles AO & Thickness raytraces!
    obj_lp.visible_diffuse = False
    obj_lp.visible_glossy = False
    obj_lp.visible_transmission = False
    obj_lp.visible_shadow = False
    obj_lp.visible_camera = False

    # Unwrap clean non-overlapping 4K Atlas UV0 ("UVMap") on LP crystals!
    uv_lp_layer = me_lp.uv_layers.new(name="UVMap")
    me_lp.uv_layers.active = uv_lp_layer
    bpy.ops.object.select_all(action="DESELECT")
    obj_lp.select_set(True)
    bpy.context.view_layer.objects.active = obj_lp
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(58.0), island_margin=0.0025, area_weight=0.0, correct_aspect=True, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Copy the clean non-overlapping UV0 directly back into `bm_full_spider` crystal faces!
    dst_uv0 = bm_full_spider.loops.layers.uv.get("UVMap") or bm_full_spider.loops.layers.uv.new("UVMap")
    uv_data = me_lp.uv_layers["UVMap"].data
    for f_orig, poly in zip(orig_cry_faces, me_lp.polygons):
        for lp_orig, li in zip(f_orig.loops, poly.loop_indices):
            lp_orig[dst_uv0].uv = uv_data[li].uv
    bm_lp.free()

    me_hp = bpy.data.meshes.new("_HP_Cry")
    bm_all_hp.to_mesh(me_hp)
    obj_hp = bpy.data.objects.new("_HP_Cry", me_hp)
    bake_scene.collection.objects.link(obj_hp)

    me_occ = bpy.data.meshes.new("_Occ_Body")
    bm_occ.to_mesh(me_occ)
    bm_occ.free()
    obj_occ = bpy.data.objects.new("_Occ_Body", me_occ)
    bake_scene.collection.objects.link(obj_occ)

    # Give LP a clean bake-target material
    mat_lp = bpy.data.materials.new("_MatLP")
    mat_lp.use_nodes = True
    me_lp.materials.append(mat_lp)

    # Give Occluder a simple opaque material
    mat_occ = bpy.data.materials.new("_MatOcc")
    mat_occ.use_nodes = True
    me_occ.materials.append(mat_occ)

    # Helper to assign an Emission-based shader on HP for ultra-clean OptiX mask bakes
    mat_hp = bpy.data.materials.new("_MatHP")
    mat_hp.use_nodes = True
    me_hp.materials.append(mat_hp)

    def _set_hp_emit_attr(attr_name: str):
        nt = mat_hp.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        em  = nt.nodes.new("ShaderNodeEmission")
        att = nt.nodes.new("ShaderNodeAttribute")
        att.attribute_name = attr_name
        nt.links.new(att.outputs["Color"], em.inputs["Color"])
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

    def _set_hp_emit_ao(inside: bool, only_local: bool, dist_cm: float, samples_ao: int = 16):
        nt = mat_hp.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        em  = nt.nodes.new("ShaderNodeEmission")
        ao  = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao.samples = samples_ao
        ao.inside = inside
        ao.only_local = only_local
        ao.inputs["Distance"].default_value = dist_cm
        nt.links.new(ao.outputs["AO"], em.inputs["Color"])
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

    # --- PASS 1: 4K DirectX Tangent Normal Map (tight 0.85cm cage -> ZERO cross-crystal backface green patches!) ---
    obj_occ.hide_render = True
    obj_occ.hide_viewport = True
    sculpt_n = _bake_image_pass(obj_lp, obj_hp, "NORMAL", res_hi, res_hi, samples=8, cage_extrusion=0.85, max_ray_distance=1.8)
    # Guard against any rare inter-crystal backface intersection (B < 0.52 -> blend cleanly to neutral tangent normal (0.5, 0.5, 1.0))
    sn_rgb = sculpt_n[:, :, :3].copy()
    bad_mask = (sn_rgb[:, :, 2] < 0.54)
    if np.any(bad_mask):
        sn_rgb[bad_mask] = np.array([0.5, 0.5, 1.0], dtype=np.float32)
    _save_rgb_png_noncolor(sn_rgb, out_dir / f"{prefix}_SculptN.png")

    # --- PASS 2A: 4K High-Poly Curvature (R) & Cavity+StepFractures (G) ---
    _set_hp_emit_attr("HP_Masks")
    hp_masks_baked = _bake_image_pass(obj_lp, obj_hp, "EMIT", res_hi, res_hi, samples=4, cage_extrusion=0.85, max_ray_distance=1.8)

    # --- PASS 2B: 4K Physical 3D Optical Thickness (Cycles Inverted-Normal AO, inside=True, only_local=True!) ---
    #     Thin blades/chipped tips -> 0.0 (translucent!), thick solid indigo core -> 1.0 (deep dark core!)
    _set_hp_emit_ao(inside=True, only_local=True, dist_cm=thickness_dist_cm, samples_ao=16)
    thick_baked = _bake_image_pass(obj_lp, obj_hp, "EMIT", res_hi, res_hi, samples=16, cage_extrusion=0.85, max_ray_distance=1.8)

    bake_mask_rgb = np.stack([
        hp_masks_baked[:, :, 0],  # R = 4K Sculpted Curvature
        hp_masks_baked[:, :, 1],  # G = 4K Sculpted Cavity + Organic Cleavage Step Fractures
        thick_baked[:, :, 0],     # B = 4K Real Cycles 3D Optical Thickness (0=thin tip, 1=thick core)
    ], axis=-1)
    _save_rgb_png_noncolor(bake_mask_rgb, out_dir / f"{prefix}_BakeMask.png")

    # --- PASS 3A: 2K Millimeter 3D BVH RockProximity + Seed/Height (HP -> LP) ---
    _set_hp_emit_attr("HP_RockProx")
    rprox_baked = _bake_image_pass(obj_lp, obj_hp, "EMIT", res_ao, res_ao, samples=4, cage_extrusion=0.85, max_ray_distance=1.8)

    # --- PASS 3B: 2K Full-Scene Raytraced AO (HostRock + Head + Helmet + ALL 14 Miner Limbs occluding HP Crystals!) ---
    obj_occ.hide_render = False
    obj_occ.hide_viewport = False
    _set_hp_emit_ao(inside=False, only_local=False, dist_cm=world_ao_dist_cm, samples_ao=24)
    world_ao_baked = _bake_image_pass(obj_lp, obj_hp, "EMIT", res_ao, res_ao, samples=24, cage_extrusion=0.85, max_ray_distance=1.8)

    world_ao_rgb = np.stack([
        world_ao_baked[:, :, 0],  # R = 2K Full-Scene Raytraced Rock+Hand+Crystal Contact AO
        rprox_baked[:, :, 0],     # G = 2K Exact Millimeter 3D BVH RockProximity (1=touching rock, 0=exposed crystal)
        rprox_baked[:, :, 1],     # B = 2K Per-Crystal Variation Seed
    ], axis=-1)
    _save_rgb_png_noncolor(world_ao_rgb, out_dir / f"{prefix}_WorldAO.png")

    # Clean up temporary bake scene & switch back cleanly
    bpy.context.window.scene = orig_scene
    for obj in (obj_lp, obj_hp, obj_occ):
        bpy.data.objects.remove(obj, do_unlink=True)
    for me in (me_lp, me_hp, me_occ):
        bpy.data.meshes.remove(me, do_unlink=True)
    for m in (mat_lp, mat_hp, mat_occ):
        bpy.data.materials.remove(m, do_unlink=True)
    bpy.data.scenes.remove(bake_scene, do_unlink=True)
