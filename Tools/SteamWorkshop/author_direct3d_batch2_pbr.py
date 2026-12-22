"""Blender 5.1 Formal PBR Authoring, 2K Baking & Photoreal QA Renderer — Steam Workshop Direct3D Batch 2 (R3 Photoreal Scan Edition).

Processes the 3 Direct3D-V3 Batch-2 sculpted meshes into UE 5.8 Nanite-ready assets with
physically calibrated Linear->sRGB 2K PBR texture sets (_BC, _ORM [AO/Rough/Metal], _N [DirectX]):
  1. SM_SW_CollapsedBrickRubble   (06 — 2.40m wide x 1.05m tall)
  2. SM_SW_ScrapIronBin           (07 — 0.78m tall riveted oiled-oak & iron scrap crate)
  3. SM_SW_StoneMilestone         (08 — 1.38m tall chiseled granite milestone + blackened wrought-iron gear collar)

R3 Photoreal Upgrades over R2:
  - Fixed HP->LP normal bake ray cage (3-5mm precision cage + LP micro-bump fallback instead of 66mm cross-crack overshoot),
    completely eliminating missed-ray flat spots, overhang black triangles, and lost micro-surface relief.
  - Concave-crease connected-component whole-piece segmentation on 06 (rubble) & 07 (scrap heap) with KDTree LP->HP transfer:
    each sculpted brick, granite boulder, slate tile, oak beam, gear, wrench, and flange is shaded as one coherent piece
    (ZERO random Voronoi paint-splatter slicing bricks or wrenches in half!).
  - Calibrated to exact approved concept refs:
      06: Desaturated smoky Victorian red-brown kiln bricks + whole perimeter granite boulders + whole flat charcoal slate tiles
          + crevice lime mortar & furnace soot + porous brick/granite micro-bump.
      07: Rich oiled dark walnut-oak planks + matte blackened riveted iron + gritty dark matte foundry scrap (Roughness 0.56-0.90,
          ZERO liquid chrome!) with sand-cast iron pitting bump.
      08: Rugged chiseled dark-gray weathered granite with layered fractured rock micro-bump, damp plinth darkening,
          vertical lichen/moss streaks, and R2's razor-sharp 360-deg blackened wrought-iron collar/gear medallion/hitching ring.
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree

D3D_ROOT  = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/SteamWorkshop/Direct3DOutputs")
SRC_BASE  = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/SteamWorkshop")
BLEND_DIR = SRC_BASE / "PBR"
EXP_DIR   = SRC_BASE / "Export"
TEX_DIR   = Path(r"F:/FPSGAMEData/ArtProduction/SteamWorkshop/Textures")
REV_DIR   = Path(r"F:/FPSGAMEData/ArtReviews/SteamWorkshop")

for d in (BLEND_DIR, EXP_DIR, TEX_DIR, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)

TEX_RES = 2048


def srgb_to_lin(r: float, g: float, b: float, a: float = 1.0) -> tuple[float, float, float, float]:
    """Convert intuitive sRGB [0..1] color to exact Blender scene-linear RGBA."""
    def c(v: float) -> float:
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return (c(r), c(g), c(b), a)


def smoothstep(edge0, edge1, x):
    t = np.clip((x - edge0) / max(edge1 - edge0, 1e-6), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def import_and_prepare(glb_path: Path, name: str, target_dim: float, dim_axis: str = "H", decimate_ratio: float = 0.28):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    hp = bpy.context.view_layer.objects.active
    hp.name = f"{name}_HP"
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    me = hp.data
    n = len(me.vertices)
    co = np.empty(n * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(n, 3)
    cx = 0.5 * (co[:, 0].min() + co[:, 0].max())
    cy = 0.5 * (co[:, 1].min() + co[:, 1].max())
    minz = co[:, 2].min()
    co[:, 0] -= cx
    co[:, 1] -= cy
    co[:, 2] -= minz
    span_x = float(co[:, 0].max() - co[:, 0].min())
    span_y = float(co[:, 1].max() - co[:, 1].min())
    span_z = float(co[:, 2].max() - co[:, 2].min())
    ref_span = span_z if dim_axis == "H" else max(span_x, span_y)
    scale = target_dim / max(ref_span, 1e-4)
    co *= scale
    me.vertices.foreach_set("co", co.ravel())
    me.update()
    for p in me.polygons:
        p.use_smooth = True

    lp = hp.copy()
    lp.data = hp.data.copy()
    lp.name = name
    lp.data.name = name
    bpy.context.scene.collection.objects.link(lp)

    bpy.ops.object.select_all(action="DESELECT")
    lp.select_set(True)
    bpy.context.view_layer.objects.active = lp
    mod = lp.modifiers.new("Decimate", type="DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = decimate_ratio
    mod.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=mod.name)

    bm = bmesh.new()
    bm.from_mesh(lp.data)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=list(bm.edges))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(lp.data)
    bm.free()
    lp.data.update()
    for p in lp.data.polygons:
        p.use_smooth = True

    if not lp.data.uv_layers:
        lp.data.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.004, area_weight=0.0, correct_aspect=True, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode="OBJECT")

    n_lp = len(lp.data.vertices)
    co_lp = np.empty(n_lp * 3, dtype=np.float32)
    lp.data.vertices.foreach_get("co", co_lp)
    co_lp = co_lp.reshape(n_lp, 3)
    bounds = (co_lp.min(axis=0), co_lp.max(axis=0))
    return hp, lp, co_lp, bounds


def write_vertex_color(obj: bpy.types.Object, attr_name: str, rgba: np.ndarray) -> None:
    me = obj.data
    if attr_name in me.color_attributes:
        me.color_attributes.remove(me.color_attributes[attr_name])
    ca = me.color_attributes.new(name=attr_name, type="FLOAT_COLOR", domain="POINT")
    ca.data.foreach_set("color", np.clip(rgba, 0.0, 1.0).astype(np.float32).ravel())
    me.update()


def transfer_vcols_lp_to_hp(lp_co: np.ndarray, hp_co: np.ndarray, arrays: list[np.ndarray]) -> list[np.ndarray]:
    """Transfer exact vertex-color masks from LP to HP via built-in Blender KDTree (~0.25s for 125k verts)."""
    kd = KDTree(len(lp_co))
    for i, p in enumerate(lp_co):
        kd.insert((float(p[0]), float(p[1]), float(p[2])), i)
    kd.balance()
    idx = np.empty(len(hp_co), dtype=np.int32)
    for i, p in enumerate(hp_co):
        _, k, _ = kd.find((float(p[0]), float(p[1]), float(p[2])))
        idx[i] = k
    return [a[idx] for a in arrays]


def segment_pieces_by_crease(
    me: bpy.types.Mesh,
    co: np.ndarray,
    nrm: np.ndarray,
    active_mask: np.ndarray,
    crease_pct: float = 61.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Split a watertight sculpted mesh along concave V-creases into coherent individual chunks.
    Returns (piece_id [N], piece_hash [N] in [0..1], normalized_concavity [N] in [0..1]).
    """
    n = len(co)
    ne = len(me.edges)
    ev = np.empty(ne * 2, dtype=np.int32)
    me.edges.foreach_get("vertices", ev)
    ev = ev.reshape(ne, 2)
    u, v = ev[:, 0], ev[:, 1]

    nsum = np.zeros_like(co)
    ncnt = np.zeros(n, dtype=np.float32)
    np.add.at(nsum, u, co[v]); np.add.at(nsum, v, co[u])
    np.add.at(ncnt, u, 1.0);   np.add.at(ncnt, v, 1.0)
    lap = nsum / np.maximum(ncnt[:, None], 1.0) - co
    concav = np.sum(lap * nrm, axis=1)

    for _ in range(2):
        cs = np.zeros(n, dtype=np.float32)
        np.add.at(cs, u, concav[v]); np.add.at(cs, v, concav[u])
        concav = 0.5 * concav + 0.5 * (cs / np.maximum(ncnt, 1.0))

    act_vals = concav[active_mask]
    if len(act_vals) < 100:
        return np.zeros(n, dtype=np.int32), np.full(n, 0.5, dtype=np.float32), np.zeros(n, dtype=np.float32)

    thr = float(np.percentile(act_vals, crease_pct))
    is_crease = (~active_mask) | (concav > thr)

    parent = np.arange(n, dtype=np.int32)
    def find(a: int) -> int:
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    keep = (~is_crease[u]) & (~is_crease[v])
    for a, b in zip(u[keep].tolist(), v[keep].tolist()):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    roots = np.array([find(i) for i in range(n)], dtype=np.int32)
    # Assign -1 to crease/inactive vertices, then flood-fill 10 steps across edges so creases belong to neighboring chunk
    labels = np.where(is_crease, -1, roots)
    for _ in range(10):
        un = labels < 0
        if not np.any(un & active_mask):
            break
        # Propagate from u->v and v->u
        cand = labels.copy()
        m1 = (labels[u] >= 0) & (labels[v] < 0)
        cand[v[m1]] = labels[u[m1]]
        m2 = (labels[v] >= 0) & (labels[u] < 0)
        cand[u[m2]] = labels[v[m2]]
        labels = cand

    # Deterministic per-piece hash in [0..1]
    uniq, inv = np.unique(labels, return_inverse=True)
    # Knuth multiplicative hash -> float [0..1]
    h_vals = ((uniq.astype(np.uint64) * np.uint64(2654435761) + np.uint64(1013904223)) & np.uint64(0xFFFFFFFF)).astype(np.float64) / 4294967295.0
    h_vals[uniq < 0] = 0.45
    piece_hash = h_vals[inv].astype(np.float32)

    # Normalized crevice concavity [0..1] for mortar/soot accumulation
    c_lo = float(np.percentile(act_vals, 52.0))
    c_hi = float(np.percentile(act_vals, 92.0))
    concav_n = smoothstep(c_lo, c_hi, concav).astype(np.float32)
    return labels, piece_hash, concav_n


# ---------------------------------------------------------------------------
# Surgical Geometry & Whole-Piece Region Masks (R3 Precision)
# ---------------------------------------------------------------------------
def compute_masks_milestone(co: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Surgical R3 masks for SM_SW_StoneMilestone:
      MatMask:
        R = 100% solid 360-deg riveted wrought-iron collar + full circular gear/hammers medallion + side hitching rings & plates
        G = Rust weep streak zone directly below iron collar (22..58% Z)
        B = Upper cap weathering / lichen zone
        A = Bottom granite plinth damp dirt gradient
      PieceInfo: unused placeholder (zeros)
    """
    h = float(co[:, 2].max())
    zn = co[:, 2] / max(h, 1e-4)
    ax, ay = np.abs(co[:, 0]), np.abs(co[:, 1])

    m_lo = (zn >= 0.28) & (zn <= 0.44)
    m_hi = (zn >= 0.80) & (zn <= 0.90)
    hx_lo, hy_lo = np.percentile(ax[m_lo], 90), np.percentile(ay[m_lo], 90)
    hx_hi, hy_hi = np.percentile(ax[m_hi], 90), np.percentile(ay[m_hi], 90)
    t_z = (zn - 0.36) / (0.85 - 0.36)
    hx = hx_lo + (hx_hi - hx_lo) * t_z
    hy = hy_lo + (hy_hi - hy_lo) * t_z

    collar = smoothstep(0.574, 0.583, zn) * (1.0 - smoothstep(0.719, 0.728, zn))

    dz_med = (zn - 0.652) / 0.116
    dy_med = (ay / max(h, 1e-4)) / 0.114
    r_med  = np.sqrt(dz_med * dz_med + dy_med * dy_med)
    on_x_face = smoothstep(0.86, 0.93, ax / np.maximum(hx, 1e-4))
    medallion = (1.0 - smoothstep(0.96, 1.04, r_med)) * on_x_face

    rng_z = smoothstep(0.482, 0.498, zn) * (1.0 - smoothstep(0.722, 0.738, zn))
    rng_y = smoothstep(-0.002 * h, 0.006 * h, ay - hy)
    rng_x = 1.0 - smoothstep(0.082 * h, 0.105 * h, ax)
    ring = rng_z * rng_y * rng_x

    iron = np.clip(np.maximum(collar, np.maximum(medallion, ring)), 0.0, 1.0)
    rust_streak = smoothstep(0.20, 0.56, zn) * (1.0 - smoothstep(0.572, 0.585, zn)) * (1.0 - iron)
    cap_weather = smoothstep(0.72, 0.98, zn)
    plinth_damp = 1.0 - smoothstep(0.02, 0.24, zn)
    mat_mask = np.stack([iron, rust_streak, cap_weather, plinth_damp], axis=1)
    piece_info = np.zeros_like(mat_mask)
    return mat_mask, piece_info


def compute_masks_scrap_bin(me: bpy.types.Mesh, co: np.ndarray, nrm: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Surgical R3 masks for SM_SW_ScrapIronBin:
      MatMask:
        R = Overflowing interior scrap metal heap
        G = Riveted wrought-iron corner L-angles, top/bottom rim bands & side handles + mount plates
        B = Oiled dark oak planks
        A = Horizontal oak plank seam groove darkening
      PieceInfo:
        R = Whole-piece coherent hash inside scrap heap (each gear/wrench/pipe has ONE material!)
        G = Concave crevice factor for dark oil/soot accumulation
        B = Lower crate oil-grime gradient
        A = 1.0
    """
    h = float(co[:, 2].max())
    zn = co[:, 2] / max(h, 1e-4)
    ax, ay = np.abs(co[:, 0]), np.abs(co[:, 1])

    m_lo = (zn >= 0.30) & (zn <= 0.38)
    m_hi = (zn >= 0.62) & (zn <= 0.68)
    wx_lo, wy_lo = np.percentile(ax[m_lo], 88), np.percentile(ay[m_lo], 88)
    wx_hi, wy_hi = np.percentile(ax[m_hi], 88), np.percentile(ay[m_hi], 88)
    t_z = (zn - 0.34) / (0.65 - 0.34)
    wx = wx_lo + (wx_hi - wx_lo) * t_z
    wy = wy_lo + (wy_hi - wy_lo) * t_z

    above_rim = smoothstep(0.788, 0.806, zn)
    inside_top = smoothstep(0.60, 0.65, zn) * (1.0 - smoothstep(0.84, 0.90, ax / np.maximum(wx, 1e-4))) * (1.0 - smoothstep(0.84, 0.90, ay / np.maximum(wy, 1e-4)))
    scrap = np.clip(np.maximum(above_rim, inside_top), 0.0, 1.0)

    top_band = smoothstep(0.686, 0.706, zn) * (1.0 - smoothstep(0.790, 0.806, zn))
    bot_band = smoothstep(0.156, 0.176, zn) * (1.0 - smoothstep(0.268, 0.286, zn))
    rx = ax / np.maximum(wx, 1e-4)
    ry = ay / np.maximum(wy, 1e-4)
    corner_z = smoothstep(0.02, 0.05, zn) * (1.0 - smoothstep(0.79, 0.81, zn))
    corners = corner_z * smoothstep(0.755, 0.815, rx) * smoothstep(0.755, 0.815, ry)

    hdl_z = smoothstep(0.375, 0.402, zn) * (1.0 - smoothstep(0.625, 0.652, zn))
    hdl_y = smoothstep(0.002 * h, 0.012 * h, ay - wy)
    hdl_x = 1.0 - smoothstep(0.24 * h, 0.29 * h, ax)
    handles = hdl_z * hdl_y * hdl_x

    hardware = np.clip(np.maximum.reduce([top_band, bot_band, corners, handles]), 0.0, 1.0) * (1.0 - scrap)
    oak = np.clip(1.0 - scrap - hardware, 0.0, 1.0)

    seam = np.zeros_like(zn)
    for sz in (0.145, 0.292, 0.435, 0.568, 0.686):
        seam = np.maximum(seam, np.exp(-((zn - sz) / 0.011) ** 2))

    # Whole-piece segmentation strictly inside the scrap heap!
    _, p_hash, concav_n = segment_pieces_by_crease(me, co, nrm, scrap > 0.35, crease_pct=62.0)
    bot_grime = 1.0 - smoothstep(0.05, 0.35, zn)

    mat_mask = np.stack([scrap, hardware, oak, seam * oak], axis=1)
    piece_info = np.stack([p_hash, concav_n, bot_grime, np.ones_like(zn)], axis=1)
    return mat_mask, piece_info


def compute_masks_brick_rubble(me: bpy.types.Mesh, co: np.ndarray, nrm: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Whole-piece concave-crease segmented masks for SM_SW_CollapsedBrickRubble (ZERO half-painted bricks!):
      MatMask:
        R = Whole splintered oak timber beam at top crest
        G = Whole chunky granite foundation boulders on lower perimeter (100% single stone per boulder!)
        B = Whole flat thin dark-charcoal slate roof shingles on mid slope (100% single slate per tile!)
        A = Lower ground mud/soot dust gradient
      PieceInfo:
        R = Whole-piece brick kiln-tone hash [0..1] (every individual brick has its own unified clay shade!)
        G = Concave crevice groove mask [0..1] (for crumbling mortar & dark soot strictly inside joints!)
        B = Upward face exposure for thin eroded lime-mortar crust
        A = 1.0
    """
    h = float(co[:, 2].max())
    zn = co[:, 2] / max(h, 1e-4)
    rmax = float(np.sqrt(co[:, 0] ** 2 + co[:, 1] ** 2).max())
    rn = np.sqrt(co[:, 0] ** 2 + co[:, 1] ** 2) / max(rmax, 1e-4)
    xn = co[:, 0] / max(rmax, 1e-4)
    yn = co[:, 1] / max(rmax, 1e-4)

    # 1. Segment all sculpted pieces above flat ground underside (z > 0.04m)
    labels, p_hash, concav_n = segment_pieces_by_crease(me, co, nrm, co[:, 2] > 0.04, crease_pct=60.0)

    # 2. Geometric oak beam capsule at top crest
    p0 = np.array([0.04, -0.12, 0.77], dtype=np.float32)
    p1 = np.array([0.52, -0.05, 0.99], dtype=np.float32)
    pts = np.stack([xn, yn, zn], axis=1)
    ab = p1 - p0
    t_proj = np.clip(((pts - p0) @ ab) / float(np.dot(ab, ab)), 0.0, 1.0)
    d_beam = np.linalg.norm(pts - (p0 + t_proj[:, None] * ab), axis=1)
    beam = (1.0 - smoothstep(0.105, 0.145, d_beam)) * smoothstep(0.71, 0.78, zn)

    # 3. Classify WHOLE connected chunks into granite boulders vs charcoal slate shingles vs Victorian bricks!
    granite = np.zeros(len(co), dtype=np.float32)
    slate = np.zeros(len(co), dtype=np.float32)

    uniq, counts = np.unique(labels, return_counts=True)
    n_granite, n_slate = 0, 0
    for cid, cnt in zip(uniq.tolist(), counts.tolist()):
        if cid < 0 or cnt < 35:
            continue
        m = labels == cid
        # Skip flat bottom base disk (very large low-z component) or beam vertices
        z_mean = float(zn[m].mean())
        z_max = float(zn[m].max())
        r_mean = float(rn[m].mean())
        b_frac = float(beam[m].mean())
        if b_frac > 0.45:
            # Snap whole beam chunk cleanly into beam mask
            beam[m] = np.maximum(beam[m], 0.95)
            continue
        if cnt > 2200 or z_max < 0.09:
            continue

        # Normal coherence = |mean normal|: flat slate tiles have very high normal coherence!
        mean_n = nrm[m].mean(axis=0)
        flatness = float(np.linalg.norm(mean_n))
        up_n = float(mean_n[2])
        ph = float(p_hash[m][0])

        # Compute piece 3D extent (bounding box)
        ext = co[m].max(axis=0) - co[m].min(axis=0)
        vol = float(ext[0] * ext[1] * ext[2])
        min_dim = float(ext.min())
        max_dim = float(ext.max())

        # Whole chunky granite foundation stones on lower outer perimeter (matching ref_06: ~5-8 bulky perimeter blocks)
        if z_mean < 0.34 and r_mean > 0.62 and cnt >= 220 and vol > 0.010 and ph > 0.50:
            granite[m] = 1.0
            n_granite += 1
        # Whole flat dark-charcoal slate roof shingles on mid slopes (thin flat plates tilted outward)
        elif 0.22 <= z_mean <= 0.66 and flatness > 0.74 and up_n > 0.42 and (min_dim / max(max_dim, 1e-4) < 0.58) and cnt <= 650 and ph > 0.46:
            slate[m] = 1.0
            n_slate += 1

    # Soften granite/slate transitions by 1 edge ring so there is no jagged triangle staircase at crevices
    ne = len(me.edges)
    ev = np.empty(ne * 2, dtype=np.int32)
    me.edges.foreach_get("vertices", ev)
    ev = ev.reshape(ne, 2)
    u, v = ev[:, 0], ev[:, 1]
    ncnt = np.zeros(len(co), dtype=np.float32)
    np.add.at(ncnt, u, 1.0); np.add.at(ncnt, v, 1.0)
    for arr in (granite, slate):
        s = np.zeros(len(co), dtype=np.float32)
        np.add.at(s, u, arr[v]); np.add.at(s, v, arr[u])
        arr[:] = 0.65 * arr + 0.35 * (s / np.maximum(ncnt, 1.0))

    granite *= (1.0 - beam)
    slate *= (1.0 - beam) * (1.0 - granite)
    base_dust = 1.0 - smoothstep(0.0, 0.26, zn)
    up_mort = smoothstep(0.58, 0.85, nrm[:, 2]) * (1.0 - beam)

    print(f"  [06 Segment] whole_chunks={(counts>=35).sum()} granite_blocks={n_granite} slate_tiles={n_slate}", flush=True)
    mat_mask = np.stack([beam, granite, slate, base_dust], axis=1)
    piece_info = np.stack([p_hash, concav_n, up_mort, np.ones_like(zn)], axis=1)
    return mat_mask, piece_info


# ---------------------------------------------------------------------------
# Physically Calibrated Linear Cycles PBR Shaders (R3 Photoreal Scan!)
# ---------------------------------------------------------------------------
def build_milestone_material(name: str) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_co = nt.nodes.new("ShaderNodeTexCoord")
    geom   = nt.nodes.new("ShaderNodeNewGeometry")
    mask   = nt.nodes.new("ShaderNodeAttribute"); mask.attribute_name = "MatMask"
    sep_m  = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(mask.outputs["Color"], sep_m.inputs["Color"])
    ao     = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 16; ao.inputs["Distance"].default_value = 0.14

    edge_ramp = nt.nodes.new("ShaderNodeValToRGB")
    edge_ramp.color_ramp.elements[0].position = 0.508; edge_ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
    edge_ramp.color_ramp.elements[1].position = 0.558; edge_ramp.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(geom.outputs["Pointiness"], edge_ramp.inputs["Fac"])

    # --- 1. RUGGED CHISELED DARK-GRAY GRANITE (matching ref_08 — NOT pale cream limestone!) ---
    n_macro = nt.nodes.new("ShaderNodeTexNoise"); n_macro.inputs["Scale"].default_value = 5.5; n_macro.inputs["Detail"].default_value = 14.0; n_macro.inputs["Roughness"].default_value = 0.72
    nt.links.new(tex_co.outputs["Object"], n_macro.inputs["Vector"])
    n_grain = nt.nodes.new("ShaderNodeTexNoise"); n_grain.inputs["Scale"].default_value = 46.0; n_grain.inputs["Detail"].default_value = 15.0; n_grain.inputs["Roughness"].default_value = 0.78
    nt.links.new(tex_co.outputs["Object"], n_grain.inputs["Vector"])
    n_micro = nt.nodes.new("ShaderNodeTexNoise"); n_micro.inputs["Scale"].default_value = 175.0; n_micro.inputs["Detail"].default_value = 10.0; n_micro.inputs["Roughness"].default_value = 0.74
    nt.links.new(tex_co.outputs["Object"], n_micro.inputs["Vector"])

    # Fractured granite chisel facets for deep authentic stone normal relief
    v_rock = nt.nodes.new("ShaderNodeTexVoronoi"); v_rock.feature = "F1"; v_rock.inputs["Scale"].default_value = 18.0
    nt.links.new(tex_co.outputs["Object"], v_rock.inputs["Vector"])

    st_ramp = nt.nodes.new("ShaderNodeValToRGB")
    st_ramp.color_ramp.elements[0].position = 0.22; st_ramp.color_ramp.elements[0].color = srgb_to_lin(0.19, 0.185, 0.17)
    e1 = st_ramp.color_ramp.elements.new(0.52);     e1.color = srgb_to_lin(0.32, 0.31, 0.285)
    st_ramp.color_ramp.elements[2].position = 0.82; st_ramp.color_ramp.elements[2].color = srgb_to_lin(0.43, 0.415, 0.385)
    nt.links.new(n_macro.outputs["Fac"], st_ramp.inputs["Fac"])

    # Mineral dark/light granite crystal speckle (strong quartz & biotite contrast!)
    st_speck = nt.nodes.new("ShaderNodeMix"); st_speck.data_type = "RGBA"; st_speck.blend_type = "MULTIPLY"; st_speck.inputs["Factor"].default_value = 0.56
    nt.links.new(st_ramp.outputs["Color"], st_speck.inputs["A"])
    sp_r = nt.nodes.new("ShaderNodeMapRange"); sp_r.inputs["To Min"].default_value = 0.42; sp_r.inputs["To Max"].default_value = 1.22
    nt.links.new(n_grain.outputs["Fac"], sp_r.inputs["Value"])
    nt.links.new(sp_r.outputs["Result"], st_speck.inputs["B"])

    # Subtle chipped granite edges
    st_chip = nt.nodes.new("ShaderNodeMix"); st_chip.data_type = "RGBA"
    chip_f = nt.nodes.new("ShaderNodeMath"); chip_f.operation = "MULTIPLY"; chip_f.inputs[1].default_value = 0.42
    nt.links.new(edge_ramp.outputs["Color"], chip_f.inputs[0])
    nt.links.new(chip_f.outputs["Value"], st_chip.inputs["Factor"])
    nt.links.new(st_speck.outputs["Result"], st_chip.inputs["A"])
    st_chip.inputs["B"].default_value = srgb_to_lin(0.50, 0.49, 0.455)

    # Olive moss & vertical forest lichen streaks (on crown, shoulders, and plinth steps — ref_08!)
    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(geom.outputs["Normal"], sep_n.inputs["Vector"])
    map_moss = nt.nodes.new("ShaderNodeMapping"); map_moss.inputs["Scale"].default_value = (4.5, 4.5, 1.4)
    nt.links.new(tex_co.outputs["Object"], map_moss.inputs["Vector"])
    n_moss = nt.nodes.new("ShaderNodeTexNoise"); n_moss.inputs["Scale"].default_value = 3.2; n_moss.inputs["Detail"].default_value = 11.0; n_moss.inputs["Roughness"].default_value = 0.72
    nt.links.new(map_moss.outputs["Vector"], n_moss.inputs["Vector"])
    moss_up = nt.nodes.new("ShaderNodeMapRange"); moss_up.inputs["From Min"].default_value = -0.20; moss_up.inputs["From Max"].default_value = 0.65; moss_up.inputs["To Min"].default_value = 0.35; moss_up.inputs["To Max"].default_value = 1.0
    nt.links.new(sep_n.outputs["Z"], moss_up.inputs["Value"])
    moss_zone = nt.nodes.new("ShaderNodeMath"); moss_zone.operation = "MAXIMUM"; moss_zone.use_clamp = True
    nt.links.new(sep_m.outputs["Blue"], moss_zone.inputs[0]); nt.links.new(mask.outputs["Alpha"], moss_zone.inputs[1])
    moss_m0 = nt.nodes.new("ShaderNodeMath"); moss_m0.operation = "MULTIPLY"; moss_m0.use_clamp = True
    nt.links.new(n_moss.outputs["Fac"], moss_m0.inputs[0]); nt.links.new(moss_up.outputs["Result"], moss_m0.inputs[1])
    moss_m1 = nt.nodes.new("ShaderNodeMath"); moss_m1.operation = "MULTIPLY"; moss_m1.use_clamp = True
    nt.links.new(moss_m0.outputs["Value"], moss_m1.inputs[0]); nt.links.new(moss_zone.outputs["Value"], moss_m1.inputs[1])
    moss_r = nt.nodes.new("ShaderNodeValToRGB")
    moss_r.color_ramp.elements[0].position = 0.32; moss_r.color_ramp.elements[0].color = (0, 0, 0, 1)
    moss_r.color_ramp.elements[1].position = 0.62; moss_r.color_ramp.elements[1].color = (0.72, 0.72, 0.72, 1)
    nt.links.new(moss_m1.outputs["Value"], moss_r.inputs["Fac"])

    st_moss = nt.nodes.new("ShaderNodeMix"); st_moss.data_type = "RGBA"
    nt.links.new(moss_r.outputs["Color"], st_moss.inputs["Factor"])
    nt.links.new(st_chip.outputs["Result"], st_moss.inputs["A"])
    st_moss.inputs["B"].default_value = srgb_to_lin(0.22, 0.25, 0.145)

    # Vertical weeping iron-oxide rust streaks below collar
    map_stk = nt.nodes.new("ShaderNodeMapping"); map_stk.inputs["Scale"].default_value = (18.0, 18.0, 1.5)
    nt.links.new(tex_co.outputs["Object"], map_stk.inputs["Vector"])
    n_stk = nt.nodes.new("ShaderNodeTexNoise"); n_stk.inputs["Scale"].default_value = 2.8; n_stk.inputs["Detail"].default_value = 9.0
    nt.links.new(map_stk.outputs["Vector"], n_stk.inputs["Vector"])
    stk_r = nt.nodes.new("ShaderNodeValToRGB")
    stk_r.color_ramp.elements[0].position = 0.47; stk_r.color_ramp.elements[0].color = (0, 0, 0, 1)
    stk_r.color_ramp.elements[1].position = 0.70; stk_r.color_ramp.elements[1].color = (0.72, 0.72, 0.72, 1)
    nt.links.new(n_stk.outputs["Fac"], stk_r.inputs["Fac"])
    stk_fac = nt.nodes.new("ShaderNodeMath"); stk_fac.operation = "MULTIPLY"; stk_fac.use_clamp = True
    nt.links.new(stk_r.outputs["Color"], stk_fac.inputs[0]); nt.links.new(sep_m.outputs["Green"], stk_fac.inputs[1])

    st_final = nt.nodes.new("ShaderNodeMix"); st_final.data_type = "RGBA"
    nt.links.new(stk_fac.outputs["Value"], st_final.inputs["Factor"])
    nt.links.new(st_moss.outputs["Result"], st_final.inputs["A"])
    st_final.inputs["B"].default_value = srgb_to_lin(0.32, 0.16, 0.08)

    # Damp darker granite plinth base (ref_08!)
    st_damp = nt.nodes.new("ShaderNodeMix"); st_damp.data_type = "RGBA"; st_damp.blend_type = "MULTIPLY"
    damp_sc = nt.nodes.new("ShaderNodeMath"); damp_sc.operation = "MULTIPLY"; damp_sc.inputs[1].default_value = 0.48
    nt.links.new(mask.outputs["Alpha"], damp_sc.inputs[0])
    nt.links.new(damp_sc.outputs["Value"], st_damp.inputs["Factor"])
    nt.links.new(st_final.outputs["Result"], st_damp.inputs["A"])
    st_damp.inputs["B"].default_value = srgb_to_lin(0.45, 0.44, 0.41)

    # --- 2. BLACKENED FORGED WROUGHT IRON COLLAR + GEAR MEDALLION + RING ---
    n_rust = nt.nodes.new("ShaderNodeTexNoise"); n_rust.inputs["Scale"].default_value = 20.0; n_rust.inputs["Detail"].default_value = 13.0; n_rust.inputs["Roughness"].default_value = 0.74
    nt.links.new(tex_co.outputs["Object"], n_rust.inputs["Vector"])
    inv_ao = nt.nodes.new("ShaderNodeMath"); inv_ao.operation = "SUBTRACT"; inv_ao.inputs[0].default_value = 1.0
    nt.links.new(ao.outputs["AO"], inv_ao.inputs[1])
    rust_add = nt.nodes.new("ShaderNodeMath"); rust_add.operation = "ADD"; rust_add.use_clamp = True
    nt.links.new(inv_ao.outputs["Value"], rust_add.inputs[0])
    rust_sc = nt.nodes.new("ShaderNodeMath"); rust_sc.operation = "MULTIPLY"; rust_sc.inputs[1].default_value = 0.50
    nt.links.new(n_rust.outputs["Fac"], rust_sc.inputs[0]); nt.links.new(rust_sc.outputs["Value"], rust_add.inputs[1])
    rust_r = nt.nodes.new("ShaderNodeValToRGB")
    rust_r.color_ramp.elements[0].position = 0.48; rust_r.color_ramp.elements[0].color = (0, 0, 0, 1)
    rust_r.color_ramp.elements[1].position = 0.78; rust_r.color_ramp.elements[1].color = (0.85, 0.85, 0.85, 1)
    nt.links.new(rust_add.outputs["Value"], rust_r.inputs["Fac"])

    iron_base = nt.nodes.new("ShaderNodeMix"); iron_base.data_type = "RGBA"
    ir_ef = nt.nodes.new("ShaderNodeMath"); ir_ef.operation = "MULTIPLY"; ir_ef.inputs[1].default_value = 0.58
    nt.links.new(edge_ramp.outputs["Color"], ir_ef.inputs[0])
    nt.links.new(ir_ef.outputs["Value"], iron_base.inputs["Factor"])
    iron_base.inputs["A"].default_value = srgb_to_lin(0.15, 0.145, 0.14)
    iron_base.inputs["B"].default_value = srgb_to_lin(0.34, 0.33, 0.31)

    iron_col = nt.nodes.new("ShaderNodeMix"); iron_col.data_type = "RGBA"
    nt.links.new(rust_r.outputs["Color"], iron_col.inputs["Factor"])
    nt.links.new(iron_base.outputs["Result"], iron_col.inputs["A"])
    iron_col.inputs["B"].default_value = srgb_to_lin(0.31, 0.14, 0.07)

    final_bc = nt.nodes.new("ShaderNodeMix"); final_bc.data_type = "RGBA"
    nt.links.new(sep_m.outputs["Red"], final_bc.inputs["Factor"])
    nt.links.new(st_damp.outputs["Result"], final_bc.inputs["A"])
    nt.links.new(iron_col.outputs["Result"], final_bc.inputs["B"])

    ao_bc = nt.nodes.new("ShaderNodeMix"); ao_bc.data_type = "RGBA"; ao_bc.blend_type = "MULTIPLY"; ao_bc.inputs["Factor"].default_value = 0.50
    nt.links.new(final_bc.outputs["Result"], ao_bc.inputs["A"]); nt.links.new(ao.outputs["AO"], ao_bc.inputs["B"])
    nt.links.new(ao_bc.outputs["Result"], bsdf.inputs["Base Color"])

    # Roughness: granite 0.80..0.96, blackened forged iron 0.50..0.86
    st_rgh = nt.nodes.new("ShaderNodeMapRange"); st_rgh.inputs["To Min"].default_value = 0.80; st_rgh.inputs["To Max"].default_value = 0.96
    nt.links.new(n_grain.outputs["Fac"], st_rgh.inputs["Value"])
    ir_rgh = nt.nodes.new("ShaderNodeMapRange"); ir_rgh.inputs["To Min"].default_value = 0.50; ir_rgh.inputs["To Max"].default_value = 0.86
    nt.links.new(rust_r.outputs["Color"], ir_rgh.inputs["Value"])
    fin_rgh = nt.nodes.new("ShaderNodeMix"); fin_rgh.data_type = "FLOAT"
    nt.links.new(sep_m.outputs["Red"], fin_rgh.inputs["Factor"])
    nt.links.new(st_rgh.outputs["Result"], fin_rgh.inputs["A"]); nt.links.new(ir_rgh.outputs["Result"], fin_rgh.inputs["B"])
    nt.links.new(fin_rgh.outputs["Result"], bsdf.inputs["Roughness"])

    # Metallic: 0 on stone, 0.80 on clean iron -> 0.08 on rust
    ir_met = nt.nodes.new("ShaderNodeMapRange"); ir_met.inputs["To Min"].default_value = 0.80; ir_met.inputs["To Max"].default_value = 0.08
    nt.links.new(rust_r.outputs["Color"], ir_met.inputs["Value"])
    fin_met = nt.nodes.new("ShaderNodeMath"); fin_met.operation = "MULTIPLY"; fin_met.use_clamp = True
    nt.links.new(sep_m.outputs["Red"], fin_met.inputs[0]); nt.links.new(ir_met.outputs["Result"], fin_met.inputs[1])
    nt.links.new(fin_met.outputs["Value"], bsdf.inputs["Metallic"])

    # Rich layered chiseled granite bump vs forged iron scale bump!
    b_rock0 = nt.nodes.new("ShaderNodeMix"); b_rock0.data_type = "FLOAT"; b_rock0.inputs["Factor"].default_value = 0.52
    nt.links.new(v_rock.outputs["Distance"], b_rock0.inputs["A"]); nt.links.new(n_grain.outputs["Fac"], b_rock0.inputs["B"])
    b_rock = nt.nodes.new("ShaderNodeMix"); b_rock.data_type = "FLOAT"; b_rock.inputs["Factor"].default_value = 0.30
    nt.links.new(b_rock0.outputs["Result"], b_rock.inputs["A"]); nt.links.new(n_micro.outputs["Fac"], b_rock.inputs["B"])

    b_iron = nt.nodes.new("ShaderNodeMix"); b_iron.data_type = "FLOAT"; b_iron.inputs["Factor"].default_value = 0.45
    nt.links.new(n_rust.outputs["Fac"], b_iron.inputs["A"]); nt.links.new(n_micro.outputs["Fac"], b_iron.inputs["B"])

    b_h = nt.nodes.new("ShaderNodeMix"); b_h.data_type = "FLOAT"
    nt.links.new(sep_m.outputs["Red"], b_h.inputs["Factor"])
    nt.links.new(b_rock.outputs["Result"], b_h.inputs["A"]); nt.links.new(b_iron.outputs["Result"], b_h.inputs["B"])

    b_str = nt.nodes.new("ShaderNodeMix"); b_str.data_type = "FLOAT"
    nt.links.new(sep_m.outputs["Red"], b_str.inputs["Factor"])
    b_str.inputs["A"].default_value = 0.78  # crisp chiseled granite!
    b_str.inputs["B"].default_value = 0.42  # hammered iron scale!

    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Distance"].default_value = 0.009
    nt.links.new(b_str.outputs["Result"], bump.inputs["Strength"])
    nt.links.new(b_h.outputs["Result"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def build_scrap_bin_material(name: str) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_co = nt.nodes.new("ShaderNodeTexCoord")
    geom   = nt.nodes.new("ShaderNodeNewGeometry")
    mask   = nt.nodes.new("ShaderNodeAttribute"); mask.attribute_name = "MatMask"
    sep_m  = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(mask.outputs["Color"], sep_m.inputs["Color"])
    pinfo  = nt.nodes.new("ShaderNodeAttribute"); pinfo.attribute_name = "PieceInfo"
    sep_p  = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(pinfo.outputs["Color"], sep_p.inputs["Color"])
    ao     = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 16; ao.inputs["Distance"].default_value = 0.11

    edge_r = nt.nodes.new("ShaderNodeValToRGB")
    edge_r.color_ramp.elements[0].position = 0.510; edge_r.color_ramp.elements[0].color = (0, 0, 0, 1)
    edge_r.color_ramp.elements[1].position = 0.565; edge_r.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(geom.outputs["Pointiness"], edge_r.inputs["Fac"])

    # --- 1. OILED DARK WALNUT-OAK WORKSHOP PLANKS (matching ref_07!) ---
    map_w = nt.nodes.new("ShaderNodeMapping"); map_w.inputs["Scale"].default_value = (1.6, 1.6, 20.0)
    nt.links.new(tex_co.outputs["Object"], map_w.inputs["Vector"])
    n_wood = nt.nodes.new("ShaderNodeTexNoise"); n_wood.inputs["Scale"].default_value = 8.0; n_wood.inputs["Detail"].default_value = 15.0; n_wood.inputs["Distortion"].default_value = 0.72
    nt.links.new(map_w.outputs["Vector"], n_wood.inputs["Vector"])
    w_ramp = nt.nodes.new("ShaderNodeValToRGB")
    w_ramp.color_ramp.elements[0].position = 0.22; w_ramp.color_ramp.elements[0].color = srgb_to_lin(0.11, 0.075, 0.048)
    e1 = w_ramp.color_ramp.elements.new(0.54);     e1.color = srgb_to_lin(0.26, 0.175, 0.11)
    w_ramp.color_ramp.elements[2].position = 0.84; w_ramp.color_ramp.elements[2].color = srgb_to_lin(0.39, 0.27, 0.17)
    nt.links.new(n_wood.outputs["Fac"], w_ramp.inputs["Fac"])

    n_oil = nt.nodes.new("ShaderNodeTexNoise"); n_oil.inputs["Scale"].default_value = 5.5; n_oil.inputs["Detail"].default_value = 10.0; n_oil.inputs["Roughness"].default_value = 0.68
    nt.links.new(tex_co.outputs["Object"], n_oil.inputs["Vector"])
    oil_r = nt.nodes.new("ShaderNodeMapRange"); oil_r.inputs["From Min"].default_value = 0.28; oil_r.inputs["From Max"].default_value = 0.74; oil_r.inputs["To Min"].default_value = 0.30; oil_r.inputs["To Max"].default_value = 1.06
    nt.links.new(n_oil.outputs["Fac"], oil_r.inputs["Value"])
    oak_oil = nt.nodes.new("ShaderNodeMix"); oak_oil.data_type = "RGBA"; oak_oil.blend_type = "MULTIPLY"; oak_oil.inputs["Factor"].default_value = 0.74
    nt.links.new(w_ramp.outputs["Color"], oak_oil.inputs["A"]); nt.links.new(oil_r.outputs["Result"], oak_oil.inputs["B"])

    oak_seam = nt.nodes.new("ShaderNodeMix"); oak_seam.data_type = "RGBA"; oak_seam.blend_type = "MULTIPLY"
    nt.links.new(mask.outputs["Alpha"], oak_seam.inputs["Factor"])
    nt.links.new(oak_oil.outputs["Result"], oak_seam.inputs["A"])
    oak_seam.inputs["B"].default_value = srgb_to_lin(0.22, 0.18, 0.14)

    # --- 2. RIVETED BLACKENED WROUGHT IRON STRAPS & HANDLES ---
    n_ir = nt.nodes.new("ShaderNodeTexNoise"); n_ir.inputs["Scale"].default_value = 28.0; n_ir.inputs["Detail"].default_value = 14.0; n_ir.inputs["Roughness"].default_value = 0.76
    nt.links.new(tex_co.outputs["Object"], n_ir.inputs["Vector"])
    n_pit = nt.nodes.new("ShaderNodeTexNoise"); n_pit.inputs["Scale"].default_value = 140.0; n_pit.inputs["Detail"].default_value = 10.0; n_pit.inputs["Roughness"].default_value = 0.78
    nt.links.new(tex_co.outputs["Object"], n_pit.inputs["Vector"])

    inv_ao = nt.nodes.new("ShaderNodeMath"); inv_ao.operation = "SUBTRACT"; inv_ao.inputs[0].default_value = 1.0
    nt.links.new(ao.outputs["AO"], inv_ao.inputs[1])
    hw_rm = nt.nodes.new("ShaderNodeMath"); hw_rm.operation = "ADD"; hw_rm.use_clamp = True
    nt.links.new(inv_ao.outputs["Value"], hw_rm.inputs[0])
    hw_nsc = nt.nodes.new("ShaderNodeMath"); hw_nsc.operation = "MULTIPLY"; hw_nsc.inputs[1].default_value = 0.44
    nt.links.new(n_ir.outputs["Fac"], hw_nsc.inputs[0]); nt.links.new(hw_nsc.outputs["Value"], hw_rm.inputs[1])
    hw_rust = nt.nodes.new("ShaderNodeValToRGB")
    hw_rust.color_ramp.elements[0].position = 0.50; hw_rust.color_ramp.elements[0].color = (0, 0, 0, 1)
    hw_rust.color_ramp.elements[1].position = 0.78; hw_rust.color_ramp.elements[1].color = (0.72, 0.72, 0.72, 1)
    nt.links.new(hw_rm.outputs["Value"], hw_rust.inputs["Fac"])

    hw_base = nt.nodes.new("ShaderNodeMix"); hw_base.data_type = "RGBA"
    hw_ef = nt.nodes.new("ShaderNodeMath"); hw_ef.operation = "MULTIPLY"; hw_ef.inputs[1].default_value = 0.50
    nt.links.new(edge_r.outputs["Color"], hw_ef.inputs[0])
    nt.links.new(hw_ef.outputs["Value"], hw_base.inputs["Factor"])
    hw_base.inputs["A"].default_value = srgb_to_lin(0.15, 0.145, 0.14)
    hw_base.inputs["B"].default_value = srgb_to_lin(0.32, 0.31, 0.30)
    hw_col = nt.nodes.new("ShaderNodeMix"); hw_col.data_type = "RGBA"
    nt.links.new(hw_rust.outputs["Color"], hw_col.inputs["Factor"])
    nt.links.new(hw_base.outputs["Result"], hw_col.inputs["A"])
    hw_col.inputs["B"].default_value = srgb_to_lin(0.28, 0.135, 0.07)

    # --- 3. MATTE OILED FOUNDRY SCRAP METAL (WHOLE-PIECE HASH, DARK CAST-IRON & OXIDIZED STEEL, ZERO CHROME!) ---
    sc_pal = nt.nodes.new("ShaderNodeValToRGB")
    sc_pal.color_ramp.elements[0].position = 0.18; sc_pal.color_ramp.elements[0].color = srgb_to_lin(0.14, 0.135, 0.13)  # blackened cast-iron gear
    sp1 = sc_pal.color_ramp.elements.new(0.45);    sp1.color = srgb_to_lin(0.23, 0.14, 0.09)                             # oxidized dark-rust flange
    sp2 = sc_pal.color_ramp.elements.new(0.72);    sp2.color = srgb_to_lin(0.22, 0.215, 0.205)                           # matte gunmetal wrench
    sc_pal.color_ramp.elements[3].position = 0.92; sc_pal.color_ramp.elements[3].color = srgb_to_lin(0.32, 0.31, 0.295)  # dull scuffed steel pipe!
    nt.links.new(sep_p.outputs["Red"], sc_pal.inputs["Fac"])

    # Subtle grime mottling across each scrap piece
    sc_mott = nt.nodes.new("ShaderNodeMix"); sc_mott.data_type = "RGBA"; sc_mott.blend_type = "MULTIPLY"; sc_mott.inputs["Factor"].default_value = 0.45
    nt.links.new(sc_pal.outputs["Color"], sc_mott.inputs["A"])
    mt_r = nt.nodes.new("ShaderNodeMapRange"); mt_r.inputs["To Min"].default_value = 0.52; mt_r.inputs["To Max"].default_value = 1.15
    nt.links.new(n_ir.outputs["Fac"], mt_r.inputs["Value"])
    nt.links.new(mt_r.outputs["Result"], sc_mott.inputs["B"])

    # Tight machined edge glint (subtle, never broad chrome!)
    sc_edge = nt.nodes.new("ShaderNodeMix"); sc_edge.data_type = "RGBA"
    sc_ef = nt.nodes.new("ShaderNodeMath"); sc_ef.operation = "MULTIPLY"; sc_ef.inputs[1].default_value = 0.36
    nt.links.new(edge_r.outputs["Color"], sc_ef.inputs[0])
    nt.links.new(sc_ef.outputs["Value"], sc_edge.inputs["Factor"])
    nt.links.new(sc_mott.outputs["Result"], sc_edge.inputs["A"])
    sc_edge.inputs["B"].default_value = srgb_to_lin(0.42, 0.41, 0.39)

    # Dry foundry rust concentrating in concave crevices + noise
    sc_rm = nt.nodes.new("ShaderNodeMath"); sc_rm.operation = "ADD"; sc_rm.use_clamp = True
    nt.links.new(sep_p.outputs["Green"], sc_rm.inputs[0])
    sc_rn = nt.nodes.new("ShaderNodeMath"); sc_rn.operation = "MULTIPLY"; sc_rn.inputs[1].default_value = 0.72
    nt.links.new(n_ir.outputs["Fac"], sc_rn.inputs[0]); nt.links.new(sc_rn.outputs["Value"], sc_rm.inputs[1])
    sc_rust_fac = nt.nodes.new("ShaderNodeValToRGB")
    sc_rust_fac.color_ramp.elements[0].position = 0.46; sc_rust_fac.color_ramp.elements[0].color = (0, 0, 0, 1)
    sc_rust_fac.color_ramp.elements[1].position = 0.80; sc_rust_fac.color_ramp.elements[1].color = (0.78, 0.78, 0.78, 1)
    nt.links.new(sc_rm.outputs["Value"], sc_rust_fac.inputs["Fac"])

    sc_col = nt.nodes.new("ShaderNodeMix"); sc_col.data_type = "RGBA"
    nt.links.new(sc_rust_fac.outputs["Color"], sc_col.inputs["Factor"])
    nt.links.new(sc_edge.outputs["Result"], sc_col.inputs["A"])
    sc_col.inputs["B"].default_value = srgb_to_lin(0.25, 0.125, 0.068)  # earthy dark iron-oxide rust

    m_oh = nt.nodes.new("ShaderNodeMix"); m_oh.data_type = "RGBA"
    nt.links.new(sep_m.outputs["Green"], m_oh.inputs["Factor"])
    nt.links.new(oak_seam.outputs["Result"], m_oh.inputs["A"]); nt.links.new(hw_col.outputs["Result"], m_oh.inputs["B"])

    m_all = nt.nodes.new("ShaderNodeMix"); m_all.data_type = "RGBA"
    nt.links.new(sep_m.outputs["Red"], m_all.inputs["Factor"])
    nt.links.new(m_oh.outputs["Result"], m_all.inputs["A"]); nt.links.new(sc_col.outputs["Result"], m_all.inputs["B"])

    ao_bc = nt.nodes.new("ShaderNodeMix"); ao_bc.data_type = "RGBA"; ao_bc.blend_type = "MULTIPLY"; ao_bc.inputs["Factor"].default_value = 0.60
    nt.links.new(m_all.outputs["Result"], ao_bc.inputs["A"]); nt.links.new(ao.outputs["AO"], ao_bc.inputs["B"])
    nt.links.new(ao_bc.outputs["Result"], bsdf.inputs["Base Color"])

    # Roughness: oak 0.68..0.90, iron straps 0.52..0.85, foundry scrap 0.56..0.90 (MATTE GRITTY IRON, ZERO LIQUID CHROME!)
    r_oak = nt.nodes.new("ShaderNodeMapRange"); r_oak.inputs["To Min"].default_value = 0.68; r_oak.inputs["To Max"].default_value = 0.90
    nt.links.new(n_wood.outputs["Fac"], r_oak.inputs["Value"])
    r_hw = nt.nodes.new("ShaderNodeMapRange"); r_hw.inputs["To Min"].default_value = 0.52; r_hw.inputs["To Max"].default_value = 0.86
    nt.links.new(hw_rust.outputs["Color"], r_hw.inputs["Value"])
    r_sc = nt.nodes.new("ShaderNodeMapRange"); r_sc.inputs["To Min"].default_value = 0.56; r_sc.inputs["To Max"].default_value = 0.90
    nt.links.new(sc_rust_fac.outputs["Color"], r_sc.inputs["Value"])

    r_oh = nt.nodes.new("ShaderNodeMix"); r_oh.data_type = "FLOAT"
    nt.links.new(sep_m.outputs["Green"], r_oh.inputs["Factor"])
    nt.links.new(r_oak.outputs["Result"], r_oh.inputs["A"]); nt.links.new(r_hw.outputs["Result"], r_oh.inputs["B"])
    r_all = nt.nodes.new("ShaderNodeMix"); r_all.data_type = "FLOAT"
    nt.links.new(sep_m.outputs["Red"], r_all.inputs["Factor"])
    nt.links.new(r_oh.outputs["Result"], r_all.inputs["A"]); nt.links.new(r_sc.outputs["Result"], r_all.inputs["B"])
    nt.links.new(r_all.outputs["Result"], bsdf.inputs["Roughness"])

    # Metallic: 0 oak, 0.78->0.08 straps, 0.76->0.08 cast-iron scrap
    met_hw = nt.nodes.new("ShaderNodeMapRange"); met_hw.inputs["To Min"].default_value = 0.78; met_hw.inputs["To Max"].default_value = 0.08
    nt.links.new(hw_rust.outputs["Color"], met_hw.inputs["Value"])
    met_sc = nt.nodes.new("ShaderNodeMapRange"); met_sc.inputs["To Min"].default_value = 0.76; met_sc.inputs["To Max"].default_value = 0.08
    nt.links.new(sc_rust_fac.outputs["Color"], met_sc.inputs["Value"])

    m_hw_w = nt.nodes.new("ShaderNodeMath"); m_hw_w.operation = "MULTIPLY"
    nt.links.new(sep_m.outputs["Green"], m_hw_w.inputs[0]); nt.links.new(met_hw.outputs["Result"], m_hw_w.inputs[1])
    m_sc_w = nt.nodes.new("ShaderNodeMath"); m_sc_w.operation = "MULTIPLY"
    nt.links.new(sep_m.outputs["Red"], m_sc_w.inputs[0]); nt.links.new(met_sc.outputs["Result"], m_sc_w.inputs[1])
    m_tot = nt.nodes.new("ShaderNodeMath"); m_tot.operation = "ADD"; m_tot.use_clamp = True
    nt.links.new(m_hw_w.outputs["Value"], m_tot.inputs[0]); nt.links.new(m_sc_w.outputs["Value"], m_tot.inputs[1])
    nt.links.new(m_tot.outputs["Value"], bsdf.inputs["Metallic"])

    # Strong sand-cast iron pitting + wood grain micro-bump baked into 2K normal!
    b_met = nt.nodes.new("ShaderNodeMix"); b_met.data_type = "FLOAT"; b_met.inputs["Factor"].default_value = 0.45
    nt.links.new(n_ir.outputs["Fac"], b_met.inputs["A"]); nt.links.new(n_pit.outputs["Fac"], b_met.inputs["B"])
    b_mix = nt.nodes.new("ShaderNodeMix"); b_mix.data_type = "FLOAT"
    nt.links.new(sep_m.outputs["Blue"], b_mix.inputs["Factor"])
    nt.links.new(b_met.outputs["Result"], b_mix.inputs["A"]); nt.links.new(n_wood.outputs["Fac"], b_mix.inputs["B"])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.62; bump.inputs["Distance"].default_value = 0.005
    nt.links.new(b_mix.outputs["Result"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def build_brick_rubble_material(name: str) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_co = nt.nodes.new("ShaderNodeTexCoord")
    geom   = nt.nodes.new("ShaderNodeNewGeometry")
    mask   = nt.nodes.new("ShaderNodeAttribute"); mask.attribute_name = "MatMask"
    sep_m  = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(mask.outputs["Color"], sep_m.inputs["Color"])
    pinfo  = nt.nodes.new("ShaderNodeAttribute"); pinfo.attribute_name = "PieceInfo"
    sep_p  = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(pinfo.outputs["Color"], sep_p.inputs["Color"])
    ao     = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 16; ao.inputs["Distance"].default_value = 0.22

    edge_r = nt.nodes.new("ShaderNodeValToRGB")
    edge_r.color_ramp.elements[0].position = 0.512; edge_r.color_ramp.elements[0].color = (0, 0, 0, 1)
    edge_r.color_ramp.elements[1].position = 0.562; edge_r.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(geom.outputs["Pointiness"], edge_r.inputs["Fac"])

    # Multi-frequency porous clay, granite crystal, and gritty mortar textures
    n_clay = nt.nodes.new("ShaderNodeTexNoise"); n_clay.inputs["Scale"].default_value = 34.0; n_clay.inputs["Detail"].default_value = 15.0; n_clay.inputs["Roughness"].default_value = 0.80
    nt.links.new(tex_co.outputs["Object"], n_clay.inputs["Vector"])
    n_grit = nt.nodes.new("ShaderNodeTexNoise"); n_grit.inputs["Scale"].default_value = 135.0; n_grit.inputs["Detail"].default_value = 12.0; n_grit.inputs["Roughness"].default_value = 0.78
    nt.links.new(tex_co.outputs["Object"], n_grit.inputs["Vector"])
    v_rock = nt.nodes.new("ShaderNodeTexVoronoi"); v_rock.feature = "F1"; v_rock.inputs["Scale"].default_value = 16.0
    nt.links.new(tex_co.outputs["Object"], v_rock.inputs["Vector"])

    # --- 1. DESATURATED VICTORIAN KILN RED-BROWN BRICKS (DRIVEN BY WHOLE-PIECE HASH — ZERO HALF-PAINTED BRICKS!) ---
    br_pal = nt.nodes.new("ShaderNodeValToRGB")
    br_pal.color_ramp.elements[0].position = 0.14; br_pal.color_ramp.elements[0].color = srgb_to_lin(0.21, 0.115, 0.09)   # dark smoked kiln brick
    b1 = br_pal.color_ramp.elements.new(0.42);     b1.color = srgb_to_lin(0.32, 0.175, 0.135)                            # classic earthy red-brown brick
    b2 = br_pal.color_ramp.elements.new(0.72);     b2.color = srgb_to_lin(0.38, 0.22, 0.165)                             # dusty weathered terracotta
    br_pal.color_ramp.elements[3].position = 0.92; br_pal.color_ramp.elements[3].color = srgb_to_lin(0.28, 0.175, 0.14)  # muted umber-clay brick
    nt.links.new(sep_p.outputs["Red"], br_pal.inputs["Fac"])

    clay_mod = nt.nodes.new("ShaderNodeMapRange"); clay_mod.inputs["To Min"].default_value = 0.52; clay_mod.inputs["To Max"].default_value = 1.22
    nt.links.new(n_clay.outputs["Fac"], clay_mod.inputs["Value"])
    br_tex = nt.nodes.new("ShaderNodeMix"); br_tex.data_type = "RGBA"; br_tex.blend_type = "MULTIPLY"; br_tex.inputs["Factor"].default_value = 0.68
    nt.links.new(br_pal.outputs["Color"], br_tex.inputs["A"]); nt.links.new(clay_mod.outputs["Result"], br_tex.inputs["B"])

    # Chipped pale-clay worn brick edges
    br_chip = nt.nodes.new("ShaderNodeMix"); br_chip.data_type = "RGBA"
    bc_f = nt.nodes.new("ShaderNodeMath"); bc_f.operation = "MULTIPLY"; bc_f.inputs[1].default_value = 0.34
    nt.links.new(edge_r.outputs["Color"], bc_f.inputs[0])
    nt.links.new(bc_f.outputs["Value"], br_chip.inputs["Factor"])
    nt.links.new(br_tex.outputs["Result"], br_chip.inputs["A"])
    br_chip.inputs["B"].default_value = srgb_to_lin(0.45, 0.36, 0.30)

    # --- 2. WHOLE GRANITE FOUNDATION BOULDERS (MatMask.G = 100% WHOLE STONE!) ---
    st_col = nt.nodes.new("ShaderNodeMix"); st_col.data_type = "RGBA"
    nt.links.new(n_clay.outputs["Fac"], st_col.inputs["Factor"])
    st_col.inputs["A"].default_value = srgb_to_lin(0.20, 0.195, 0.18)
    st_col.inputs["B"].default_value = srgb_to_lin(0.36, 0.345, 0.315)

    # --- 3. WHOLE DARK CHARCOAL SLATE ROOF TILES (MatMask.B = 100% WHOLE SLATE!) ---
    sl_col = nt.nodes.new("ShaderNodeMix"); sl_col.data_type = "RGBA"
    nt.links.new(n_clay.outputs["Fac"], sl_col.inputs["Factor"])
    sl_col.inputs["A"].default_value = srgb_to_lin(0.13, 0.145, 0.165)
    sl_col.inputs["B"].default_value = srgb_to_lin(0.23, 0.245, 0.265)

    # --- 4. SPLINTERED DARK WEATHERED OAK BEAM STUB (MatMask.R) ---
    map_bm = nt.nodes.new("ShaderNodeMapping"); map_bm.inputs["Scale"].default_value = (1.6, 18.0, 18.0)
    nt.links.new(tex_co.outputs["Object"], map_bm.inputs["Vector"])
    n_bm = nt.nodes.new("ShaderNodeTexNoise"); n_bm.inputs["Scale"].default_value = 9.5; n_bm.inputs["Detail"].default_value = 14.0; n_bm.inputs["Distortion"].default_value = 0.45
    nt.links.new(map_bm.outputs["Vector"], n_bm.inputs["Vector"])
    bm_col = nt.nodes.new("ShaderNodeMix"); bm_col.data_type = "RGBA"
    nt.links.new(n_bm.outputs["Fac"], bm_col.inputs["Factor"])
    bm_col.inputs["A"].default_value = srgb_to_lin(0.12, 0.088, 0.062)
    bm_col.inputs["B"].default_value = srgb_to_lin(0.26, 0.20, 0.145)

    c1 = nt.nodes.new("ShaderNodeMix"); c1.data_type = "RGBA"
    nt.links.new(sep_m.outputs["Green"], c1.inputs["Factor"]); nt.links.new(br_chip.outputs["Result"], c1.inputs["A"]); nt.links.new(st_col.outputs["Result"], c1.inputs["B"])
    c2 = nt.nodes.new("ShaderNodeMix"); c2.data_type = "RGBA"
    nt.links.new(sep_m.outputs["Blue"], c2.inputs["Factor"]); nt.links.new(c1.outputs["Result"], c2.inputs["A"]); nt.links.new(sl_col.outputs["Result"], c2.inputs["B"])
    c3 = nt.nodes.new("ShaderNodeMix"); c3.data_type = "RGBA"
    nt.links.new(sep_m.outputs["Red"], c3.inputs["Factor"]); nt.links.new(c2.outputs["Result"], c3.inputs["A"]); nt.links.new(bm_col.outputs["Result"], c3.inputs["B"])

    # --- 5. PHYSICALLY GROUNDED LIME MORTAR & CREVICE FURNACE SOOT (NEVER RANDOM BLOBS!) ---
    # Lime mortar ONLY sits (a) in brick mortar crevices (PieceInfo.G) or (b) thin eroded dry crust on horizontal top faces!
    n_mort = nt.nodes.new("ShaderNodeTexNoise"); n_mort.inputs["Scale"].default_value = 26.0; n_mort.inputs["Detail"].default_value = 15.0; n_mort.inputs["Roughness"].default_value = 0.82
    nt.links.new(tex_co.outputs["Object"], n_mort.inputs["Vector"])
    m_crev = nt.nodes.new("ShaderNodeMath"); m_crev.operation = "MULTIPLY"; m_crev.use_clamp = True
    nt.links.new(sep_p.outputs["Green"], m_crev.inputs[0]); nt.links.new(n_mort.outputs["Fac"], m_crev.inputs[1])
    m_top = nt.nodes.new("ShaderNodeMath"); m_top.operation = "MULTIPLY"; m_top.use_clamp = True
    nt.links.new(sep_p.outputs["Blue"], m_top.inputs[0]); nt.links.new(n_mort.outputs["Fac"], m_top.inputs[1])
    m_top_s = nt.nodes.new("ShaderNodeMath"); m_top_s.operation = "MULTIPLY"; m_top_s.inputs[1].default_value = 0.62
    nt.links.new(m_top.outputs["Value"], m_top_s.inputs[0])
    m_raw = nt.nodes.new("ShaderNodeMath"); m_raw.operation = "MAXIMUM"; m_raw.use_clamp = True
    nt.links.new(m_crev.outputs["Value"], m_raw.inputs[0]); nt.links.new(m_top_s.outputs["Value"], m_raw.inputs[1])
    mort_r = nt.nodes.new("ShaderNodeValToRGB")
    mort_r.color_ramp.elements[0].position = 0.34; mort_r.color_ramp.elements[0].color = (0, 0, 0, 1)
    mort_r.color_ramp.elements[1].position = 0.62; mort_r.color_ramp.elements[1].color = (0.58, 0.58, 0.58, 1)
    nt.links.new(m_raw.outputs["Value"], mort_r.inputs["Fac"])

    c_mort = nt.nodes.new("ShaderNodeMix"); c_mort.data_type = "RGBA"
    nt.links.new(mort_r.outputs["Color"], c_mort.inputs["Factor"])
    nt.links.new(c3.outputs["Result"], c_mort.inputs["A"])
    c_mort.inputs["B"].default_value = srgb_to_lin(0.45, 0.42, 0.375)

    # Dark industrial furnace soot in deep occluded cavities & subtle moss patches
    inv_ao = nt.nodes.new("ShaderNodeMath"); inv_ao.operation = "SUBTRACT"; inv_ao.inputs[0].default_value = 1.0
    nt.links.new(ao.outputs["AO"], inv_ao.inputs[1])
    soot_m = nt.nodes.new("ShaderNodeMath"); soot_m.operation = "MULTIPLY"; soot_m.use_clamp = True
    nt.links.new(inv_ao.outputs["Value"], soot_m.inputs[0]); nt.links.new(n_clay.outputs["Fac"], soot_m.inputs[1])
    soot_r = nt.nodes.new("ShaderNodeValToRGB")
    soot_r.color_ramp.elements[0].position = 0.25; soot_r.color_ramp.elements[0].color = (0, 0, 0, 1)
    soot_r.color_ramp.elements[1].position = 0.65; soot_r.color_ramp.elements[1].color = (0.65, 0.65, 0.65, 1)
    nt.links.new(soot_m.outputs["Value"], soot_r.inputs["Fac"])
    c_soot = nt.nodes.new("ShaderNodeMix"); c_soot.data_type = "RGBA"
    nt.links.new(soot_r.outputs["Color"], c_soot.inputs["Factor"])
    nt.links.new(c_mort.outputs["Result"], c_soot.inputs["A"])
    c_soot.inputs["B"].default_value = srgb_to_lin(0.085, 0.075, 0.07)

    # Subtle damp forest moss tucked in crevices
    n_ms = nt.nodes.new("ShaderNodeTexNoise"); n_ms.inputs["Scale"].default_value = 6.5; n_ms.inputs["Detail"].default_value = 10.0
    nt.links.new(tex_co.outputs["Object"], n_ms.inputs["Vector"])
    ms_r = nt.nodes.new("ShaderNodeValToRGB")
    ms_r.color_ramp.elements[0].position = 0.64; ms_r.color_ramp.elements[0].color = (0, 0, 0, 1)
    ms_r.color_ramp.elements[1].position = 0.78; ms_r.color_ramp.elements[1].color = (0.50, 0.50, 0.50, 1)
    nt.links.new(n_ms.outputs["Fac"], ms_r.inputs["Fac"])
    c_ms = nt.nodes.new("ShaderNodeMix"); c_ms.data_type = "RGBA"
    nt.links.new(ms_r.outputs["Color"], c_ms.inputs["Factor"])
    nt.links.new(c_soot.outputs["Result"], c_ms.inputs["A"])
    c_ms.inputs["B"].default_value = srgb_to_lin(0.20, 0.24, 0.12)

    ao_bc = nt.nodes.new("ShaderNodeMix"); ao_bc.data_type = "RGBA"; ao_bc.blend_type = "MULTIPLY"; ao_bc.inputs["Factor"].default_value = 0.56
    nt.links.new(c_ms.outputs["Result"], ao_bc.inputs["A"]); nt.links.new(ao.outputs["AO"], ao_bc.inputs["B"])
    nt.links.new(ao_bc.outputs["Result"], bsdf.inputs["Base Color"])

    r_base = nt.nodes.new("ShaderNodeMapRange"); r_base.inputs["To Min"].default_value = 0.84; r_base.inputs["To Max"].default_value = 0.97
    nt.links.new(n_clay.outputs["Fac"], r_base.inputs["Value"])
    r_fin = nt.nodes.new("ShaderNodeMix"); r_fin.data_type = "FLOAT"
    nt.links.new(sep_m.outputs["Blue"], r_fin.inputs["Factor"])
    nt.links.new(r_base.outputs["Result"], r_fin.inputs["A"]); r_fin.inputs["B"].default_value = 0.72
    nt.links.new(r_fin.outputs["Result"], bsdf.inputs["Roughness"])
    bsdf.inputs["Metallic"].default_value = 0.0

    # Deep porous kiln-brick + fractured granite + splintered oak micro-bump baked into 2K normal!
    b_brick = nt.nodes.new("ShaderNodeMix"); b_brick.data_type = "FLOAT"; b_brick.inputs["Factor"].default_value = 0.45
    nt.links.new(n_clay.outputs["Fac"], b_brick.inputs["A"]); nt.links.new(n_grit.outputs["Fac"], b_brick.inputs["B"])
    b_stone = nt.nodes.new("ShaderNodeMix"); b_stone.data_type = "FLOAT"; b_stone.inputs["Factor"].default_value = 0.48
    nt.links.new(v_rock.outputs["Distance"], b_stone.inputs["A"]); nt.links.new(n_grit.outputs["Fac"], b_stone.inputs["B"])
    b1 = nt.nodes.new("ShaderNodeMix"); b1.data_type = "FLOAT"
    nt.links.new(sep_m.outputs["Green"], b1.inputs["Factor"])
    nt.links.new(b_brick.outputs["Result"], b1.inputs["A"]); nt.links.new(b_stone.outputs["Result"], b1.inputs["B"])
    b2 = nt.nodes.new("ShaderNodeMix"); b2.data_type = "FLOAT"
    nt.links.new(sep_m.outputs["Red"], b2.inputs["Factor"])
    nt.links.new(b1.outputs["Result"], b2.inputs["A"]); nt.links.new(n_bm.outputs["Fac"], b2.inputs["B"])

    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.74; bump.inputs["Distance"].default_value = 0.010
    nt.links.new(b2.outputs["Result"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


# ---------------------------------------------------------------------------
# Fast Calibrated 2K Baking + Precision Ray-Cage & LP-Bump Fallback Normal Bake
# ---------------------------------------------------------------------------
def bake_2k_pbr(hp: bpy.types.Object, lp: bpy.types.Object, proc_mat: bpy.types.Material, tex_prefix: str, mesh_rad: float) -> dict:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = False
    scene.render.bake.margin = 16
    scene.render.bake.margin_type = "EXTEND"

    lp.data.materials.clear()
    lp.data.materials.append(proc_mat)
    nt = proc_mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    out  = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    emit = nt.nodes.new("ShaderNodeEmission")

    def make_bake_img(nm: str, is_data: bool = False):
        img = bpy.data.images.new(nm, width=TEX_RES, height=TEX_RES, alpha=False, float_buffer=False)
        img.colorspace_settings.name = "Non-Color" if is_data else "sRGB"
        return img

    img_node = nt.nodes.new("ShaderNodeTexImage")
    nt.nodes.active = img_node

    def select_lp_only():
        hp.hide_render = True; hp.hide_viewport = True
        bpy.ops.object.select_all(action="DESELECT")
        lp.select_set(True)
        bpy.context.view_layer.objects.active = lp

    def bake_channel_emit(socket_name: str, img_name: str, is_data: bool, samples: int = 4):
        select_lp_only()
        img = make_bake_img(img_name, is_data=is_data)
        img_node.image = img
        nt.nodes.active = img_node
        src_in = bsdf.inputs[socket_name]
        for lk in list(emit.inputs["Color"].links): nt.links.remove(lk)
        if src_in.is_linked:
            nt.links.new(src_in.links[0].from_socket, emit.inputs["Color"])
        else:
            val = src_in.default_value
            emit.inputs["Color"].default_value = (val, val, val, 1.0) if isinstance(val, (int, float)) else tuple(val)
        for lk in list(out.inputs["Surface"].links): nt.links.remove(lk)
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])

        scene.cycles.samples = samples
        scene.render.bake.use_selected_to_active = False
        bpy.ops.object.bake(type="EMIT")
        px = np.empty(TEX_RES * TEX_RES * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        px = px.reshape(TEX_RES, TEX_RES, 4)
        return px, img

    # 1. BaseColor (exact Linear->sRGB PNG)
    _, img_bc = bake_channel_emit("Base Color", f"{tex_prefix}_BC", is_data=False, samples=8)
    bc_path = TEX_DIR / f"{tex_prefix}_BC.png"
    img_bc.filepath_raw = str(bc_path); img_bc.file_format = "PNG"; img_bc.save()

    # 2. Roughness & Metallic
    rgh_px, img_rgh = bake_channel_emit("Roughness", f"{tex_prefix}_RGH", is_data=True, samples=2)
    met_px, img_met = bake_channel_emit("Metallic",  f"{tex_prefix}_MET", is_data=True, samples=2)

    for lk in list(out.inputs["Surface"].links): nt.links.remove(lk)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # 3. Cycles AO (16 samples) -> ORM
    select_lp_only()
    img_ao = make_bake_img(f"{tex_prefix}_AO", is_data=True)
    img_node.image = img_ao; nt.nodes.active = img_node
    scene.cycles.samples = 16
    scene.render.bake.use_selected_to_active = False
    bpy.ops.object.bake(type="AO")
    ao_px = np.empty(TEX_RES * TEX_RES * 4, dtype=np.float32)
    img_ao.pixels.foreach_get(ao_px)
    ao_px = ao_px.reshape(TEX_RES, TEX_RES, 4)

    orm = np.ones((TEX_RES, TEX_RES, 4), dtype=np.float32)
    orm[:, :, 0] = np.clip(ao_px[:, :, 0], 0.0, 1.0)
    orm[:, :, 1] = np.clip(rgh_px[:, :, 0], 0.0, 1.0)
    orm[:, :, 2] = np.clip(met_px[:, :, 0], 0.0, 1.0)
    img_orm = make_bake_img(f"{tex_prefix}_ORM", is_data=True)
    img_orm.pixels.foreach_set(orm.ravel())
    orm_path = TEX_DIR / f"{tex_prefix}_ORM.png"
    img_orm.filepath_raw = str(orm_path); img_orm.file_format = "PNG"; img_orm.save()

    # 4a. Bake LP's own procedural micro-bump tangent normal (100% ray-safe fallback for deep undercuts!)
    select_lp_only()
    img_n_lp = make_bake_img(f"{tex_prefix}_N_LP", is_data=True)
    img_node.image = img_n_lp; nt.nodes.active = img_node
    scene.cycles.samples = 4
    scene.render.bake.use_selected_to_active = False
    scene.render.bake.normal_space = "TANGENT"
    scene.render.bake.normal_r = "POS_X"
    scene.render.bake.normal_g = "NEG_Y"
    scene.render.bake.normal_b = "POS_Z"
    bpy.ops.object.bake(type="NORMAL")
    n_lp_px = np.empty(TEX_RES * TEX_RES * 4, dtype=np.float32)
    img_n_lp.pixels.foreach_get(n_lp_px)
    n_lp_px = n_lp_px.reshape(TEX_RES, TEX_RES, 4)

    # 4b. Tangent-Space Normal HP -> LP (DirectX -Y) with tight 3-5mm precision ray cage!
    hp.hide_render = False; hp.hide_viewport = False
    hp.data.materials.clear(); hp.data.materials.append(proc_mat)
    bpy.ops.object.select_all(action="DESELECT")
    hp.select_set(True); lp.select_set(True); bpy.context.view_layer.objects.active = lp
    img_n = make_bake_img(f"{tex_prefix}_N", is_data=True)
    img_node.image = img_n; nt.nodes.active = img_node
    scene.cycles.samples = 4
    scene.render.bake.use_selected_to_active = True
    scene.render.bake.cage_extrusion = max(0.003, mesh_rad * 0.004)
    scene.render.bake.max_ray_distance = max(0.012, mesh_rad * 0.014)
    bpy.ops.object.bake(type="NORMAL")

    # Seamlessly replace any missed/inverted HP rays with LP's micro-bumped tangent normal (ZERO flat/black speckles!)
    npx = np.empty(TEX_RES * TEX_RES * 4, dtype=np.float32)
    img_n.pixels.foreach_get(npx)
    npx = npx.reshape(TEX_RES, TEX_RES, 4)
    bad = (npx[:, :, 2] < 0.42) | ((npx[:, :, 0] < 0.02) & (npx[:, :, 1] < 0.02) & (npx[:, :, 2] < 0.02))
    n_bad = int(np.sum(bad))
    if n_bad > 0:
        npx[bad] = n_lp_px[bad]
        still_bad = npx[:, :, 2] < 0.35
        if np.any(still_bad):
            npx[still_bad, 0] = 0.5; npx[still_bad, 1] = 0.5; npx[still_bad, 2] = 1.0; npx[still_bad, 3] = 1.0
        img_n.pixels.foreach_set(npx.ravel())
    n_path = TEX_DIR / f"{tex_prefix}_N.png"
    img_n.filepath_raw = str(n_path); img_n.file_format = "PNG"; img_n.save()

    for im in (img_rgh, img_met, img_ao, img_n_lp):
        bpy.data.images.remove(im)
    hp.hide_render = True; hp.hide_viewport = True
    return {"bc": str(bc_path), "orm": str(orm_path), "n": str(n_path), "sanitized_n_px": n_bad}


def wire_final_baked_pbr(obj: bpy.types.Object, mat_name: str, paths: dict) -> bpy.types.Material:
    mat = bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def load_img(p: str, cs: str):
        im = bpy.data.images.load(p, check_existing=False)
        im.colorspace_settings.name = cs
        return im

    t_bc = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = load_img(paths["bc"], "sRGB")
    t_orm = nt.nodes.new("ShaderNodeTexImage"); t_orm.image = load_img(paths["orm"], "Non-Color")
    sep = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])

    ao_m = nt.nodes.new("ShaderNodeMix"); ao_m.data_type = "RGBA"; ao_m.blend_type = "MULTIPLY"; ao_m.inputs["Factor"].default_value = 0.25
    nt.links.new(t_bc.outputs["Color"], ao_m.inputs["A"]); nt.links.new(sep.outputs["Red"], ao_m.inputs["B"])
    nt.links.new(ao_m.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    t_n = nt.nodes.new("ShaderNodeTexImage"); t_n.image = load_img(paths["n"], "Non-Color")
    sep_n = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(t_n.outputs["Color"], sep_n.inputs["Color"])
    inv_g = nt.nodes.new("ShaderNodeMath"); inv_g.operation = "SUBTRACT"; inv_g.inputs[0].default_value = 1.0
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    comb_n = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
    nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
    nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])
    nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = 1.0
    nt.links.new(comb_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    obj.data.materials.clear(); obj.data.materials.append(mat)
    return mat


def render_3views(obj: bpy.types.Object, tag: str, bmin: np.ndarray, bmax: np.ndarray, macro_target_rel: tuple[float, float, float]) -> None:
    scene = bpy.context.scene
    for o in list(bpy.data.objects):
        if o != obj:
            bpy.data.objects.remove(o, do_unlink=True)

    sz = bmax - bmin
    mid = 0.5 * (bmin + bmax)
    rad = float(max(sz[0], sz[1], sz[2]) * 0.5)

    bpy.ops.mesh.primitive_plane_add(size=rad * 16.0, location=(0.0, 0.0, 0.0))
    fl = bpy.context.active_object; fl.name = "StudioGround"
    fm = bpy.data.materials.new("GroundMat"); fm.use_nodes = True
    fbsdf = fm.node_tree.nodes["Principled BSDF"]
    fbsdf.inputs["Base Color"].default_value = srgb_to_lin(0.18, 0.165, 0.145)
    fbsdf.inputs["Roughness"].default_value = 0.92
    fl.data.materials.append(fm)

    scene.world = bpy.data.worlds.new("HillsWorld"); scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = srgb_to_lin(0.24, 0.27, 0.30)
    bg.inputs["Strength"].default_value = 0.55

    def add_area(nm, loc, tgt, energy, col, size):
        ld = bpy.data.lights.new(nm, type="AREA"); ld.energy = energy; ld.color = col; ld.size = size
        lo = bpy.data.objects.new(nm, ld); lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(lo)

    e_scale = (rad / 0.85) ** 2
    add_area("KeySun",  (rad * 2.8, -rad * 3.0, rad * 3.2), mid, 600.0 * e_scale, (1.0, 0.93, 0.82), rad * 1.6)
    add_area("SkyFill", (-rad * 3.2, -rad * 1.6, rad * 2.2), mid, 210.0 * e_scale, (0.80, 0.89, 1.0), rad * 2.4)
    add_area("WarmRim", (-rad * 1.0, rad * 3.4, rad * 2.4),  mid, 285.0 * e_scale, (1.0, 0.89, 0.74), rad * 1.8)

    cam_d = bpy.data.cameras.new("Cam"); cam_d.lens = 60.0
    cam_o = bpy.data.objects.new("Cam", cam_d); scene.collection.objects.link(cam_o); scene.camera = cam_o

    scene.render.engine = "CYCLES"; scene.cycles.device = "CPU"; scene.cycles.samples = 56
    scene.cycles.use_denoising = True; scene.cycles.max_bounces = 6
    scene.render.resolution_x = 640; scene.render.resolution_y = 640
    scene.render.image_settings.file_format = "PNG"; scene.render.image_settings.color_mode = "RGB"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = 0.12

    mt = Vector((bmin[0] + sz[0] * macro_target_rel[0], bmin[1] + sz[1] * macro_target_rel[1], bmin[2] + sz[2] * macro_target_rel[2]))
    views = [
        ("front", Vector((rad * 2.25, -rad * 2.45, mid[2] + rad * 1.15)), Vector(mid), 58.0),
        ("rear",  Vector((-rad * 2.25, rad * 2.45, mid[2] + rad * 1.15)), Vector(mid), 58.0),
        ("macro", mt + Vector((rad * 1.08, -rad * 1.14, rad * 0.38)),     mt,          68.0),
    ]
    for vtag, cloc, ctgt, lens in views:
        cam_d.lens = lens
        cam_o.location = cloc
        cam_o.rotation_euler = (ctgt - cloc).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(REV_DIR / f"_pbr_tmp_{tag}_{vtag}.png")
        bpy.ops.render.render(write_still=True)


def export_clean_fbx(obj: bpy.types.Object, fbx_path: Path) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        mesh_smooth_type="FACE",
        use_tspace=True,
        bake_anim=False,
        path_mode="STRIP",
    )


def main() -> None:
    t0 = time.time()
    specs = [
        ("06_collapsed_brick_rubble",   "SM_SW_CollapsedBrickRubble",   "T_SW_CollapsedBrickRubble",   "M_SW_CollapsedBrickRubble",
         D3D_ROOT / "mesh_20261221_121706_e5ebe1410613/shape.glb", 2.40, "W", (0.58, 0.42, 0.56)),
        ("07_scrap_iron_crate_bin",     "SM_SW_ScrapIronBin",           "T_SW_ScrapIronBin",           "M_SW_ScrapIronBin",
         D3D_ROOT / "mesh_20261221_121914_837d9ca2ca94/shape.glb", 0.78, "H", (0.50, 0.50, 0.78)),
        ("08_workshop_stone_milestone", "SM_SW_StoneMilestone",         "T_SW_StoneMilestone",         "M_SW_StoneMilestone",
         D3D_ROOT / "mesh_20261221_122111_90257b25c1b7/shape.glb", 1.38, "H", (0.54, 0.48, 0.62)),
    ]
    report = {}
    for tag, sm_name, tex_prefix, mat_name, glb, dim, axis, macro_rel in specs:
        ts = time.time()
        hp, lp, co_lp, (bmin, bmax) = import_and_prepare(glb, sm_name, dim, axis, decimate_ratio=0.28)
        rad = float(np.max(bmax - bmin) * 0.5)
        n_lp = len(lp.data.vertices)
        nrm_lp = np.empty(n_lp * 3, dtype=np.float32); lp.data.vertices.foreach_get("normal", nrm_lp); nrm_lp = nrm_lp.reshape(n_lp, 3)

        if tag == "06_collapsed_brick_rubble":
            mm_lp, pi_lp = compute_masks_brick_rubble(lp.data, co_lp, nrm_lp)
            proc_mat = build_brick_rubble_material(f"{mat_name}_Proc")
        elif tag == "07_scrap_iron_crate_bin":
            mm_lp, pi_lp = compute_masks_scrap_bin(lp.data, co_lp, nrm_lp)
            proc_mat = build_scrap_bin_material(f"{mat_name}_Proc")
        else:
            mm_lp, pi_lp = compute_masks_milestone(co_lp)
            proc_mat = build_milestone_material(f"{mat_name}_Proc")

        write_vertex_color(lp, "MatMask", mm_lp)
        write_vertex_color(lp, "PieceInfo", pi_lp)

        n_hp = len(hp.data.vertices)
        co_hp = np.empty(n_hp * 3, dtype=np.float32); hp.data.vertices.foreach_get("co", co_hp); co_hp = co_hp.reshape(n_hp, 3)
        mm_hp, pi_hp = transfer_vcols_lp_to_hp(co_lp, co_hp, [mm_lp, pi_lp])
        write_vertex_color(hp, "MatMask", mm_hp)
        write_vertex_color(hp, "PieceInfo", pi_hp)

        tex_paths = bake_2k_pbr(hp, lp, proc_mat, tex_prefix, rad)
        wire_final_baked_pbr(lp, mat_name, tex_paths)

        lp.data.calc_loop_triangles()
        tris = len(lp.data.loop_triangles)
        export_clean_fbx(lp, EXP_DIR / f"{sm_name}.fbx")
        bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_DIR / f"{sm_name}.blend"))

        render_3views(lp, tag, bmin, bmax, macro_rel)
        report[tag] = {
            "sm_name": sm_name,
            "tris": tris,
            "verts": len(lp.data.vertices),
            "size_cm": [round(float(x) * 100.0, 1) for x in (bmax - bmin)],
            "textures": tex_paths,
            "fbx": str(EXP_DIR / f"{sm_name}.fbx"),
            "blend": str(BLEND_DIR / f"{sm_name}.blend"),
            "elapsed_s": round(time.time() - ts, 1),
        }
        print(f"R3_BAKED_AND_RENDERED {tag} tris={tris} fallback_n={tex_paths['sanitized_n_px']} elapsed={report[tag]['elapsed_s']}s", flush=True)

    (SRC_BASE / "batch2-pbr-receipt.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"ALL_BATCH2_PBR_R3_DONE total_s={round(time.time() - t0, 1)}", flush=True)


if __name__ == "__main__":
    main()
