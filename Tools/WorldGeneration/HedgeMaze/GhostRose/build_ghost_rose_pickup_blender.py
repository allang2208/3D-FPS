"""Blender 5.1 Builder, 3-LOD Exporter & 1x2 Icon Renderer for
「幽灵蔷薇 · 采摘花枝 (`ghost_rose` / `SM_HM_GRS_GhostRose_Pickup`)」.

Surgically harvests a clean upper blooming cutting segment (1 full glowing pale-cyan rose +
1 tall companion top bud + compound rose leaves + thorny curved cane) directly from the
approved GhostRose_Master_V1.blend, extends a sculpted thorny woody lower cane with a
34-deg oblique freshly cut stem end & balanced lower compound leaf, and produces:
  1. F:/.../GhostRose/Pickup_V1/GhostRose_Pickup_Master_V1.blend  (upright + ground resting)
  2. F:/.../GhostRose/Pickup_V1/SM_HM_GRS_GhostRose_Pickup.fbx    (3-LOD UE5 LODGroup, 42 cm ground pose)
  3. D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/Forageables/ghost_rose.png (512x1024 1x2 RGBA)
  4. F:/FPSGAMEData/ArtReviews/HedgeMaze/20261225-GhostRosePickup/ghost_rose_pickup_blender_QA.png

Reuses the exact existing 2K PBR maps (T_HM_GRS_Tree_BC/N/ORM) & M_HM_GRS_GhostRoseTree (+0 MB VRAM).

Usage:
  blender --background --python build_ghost_rose_pickup_blender.py -- --mode build
  python build_ghost_rose_pickup_blender.py --mode post
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import deque
from pathlib import Path

SRC_BLEND = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/GhostRose/GhostRose_Master_V1.blend")
TEX_DIR   = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/GhostRose/Textures")
TEX_BC    = TEX_DIR / "T_HM_GRS_Tree_BC.png"
TEX_N_GL  = TEX_DIR / "T_HM_GRS_Tree_N_GL.png"
TEX_ORM   = TEX_DIR / "T_HM_GRS_Tree_ORM.png"

OUT_DIR     = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/GhostRose/Pickup_V1")
MASTER_BLND = OUT_DIR / "GhostRose_Pickup_Master_V1.blend"
PICKUP_FBX  = OUT_DIR / "SM_HM_GRS_GhostRose_Pickup.fbx"
RAW_ICON    = OUT_DIR / "ghost_rose_pickup_raw_1024x2048.png"
GROUND_SHOT = OUT_DIR / "ghost_rose_pickup_ground_shot.png"
MACRO_SHOT  = OUT_DIR / "ghost_rose_pickup_macro_shot.png"
MANIFEST_P  = OUT_DIR / "ghost_rose_pickup_manifest.json"

REV_DIR   = Path(r"F:/FPSGAMEData/ArtReviews/HedgeMaze/20261225-GhostRosePickup")
QA_SHEET  = REV_DIR / "ghost_rose_pickup_blender_QA.png"

OUT_ICON    = Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/Forageables/ghost_rose.png")
IRIS_ICON   = Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/Forageables/sunken_spring_iris.png")
BOLETE_ICON = Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/Forageables/bolete_mushroom.png")

for d in (OUT_DIR, REV_DIR, OUT_ICON.parent):
    d.mkdir(parents=True, exist_ok=True)

# Verified exact cool-sage-grey upper-cane bark strip inside T_HM_GRS_Tree_BC.png (mean_rgb=[0.306,0.304,0.265] == upper cane [0.308,0.296,0.255]!)
BARK_U0, BARK_U1 = 0.538, 0.634
BARK_V0, BARK_V1 = 0.0195, 0.0272

TARGET_UPRIGHT_HEIGHT_M = 0.44  # 44 cm handheld long-stem cutting (matches SM_HM_T3_SpringIris_Pickup)


def extract_upper_cutting_verts(me):
    """Return boolean mask over mesh vertices for the clean upper blooming cutting + nearby detached petals/leaves."""
    import numpy as np

    n_v = len(me.vertices)
    co = np.array([v.co[:] for v in me.vertices], dtype=np.float64)

    # Position-weld UV-seam duplicates (0.5 mm grid)
    cell = np.round(co / 5e-4).astype(np.int64)
    pos_map = {}
    v2w = np.empty(n_v, dtype=np.int64)
    for i in range(n_v):
        k = (int(cell[i, 0]), int(cell[i, 1]), int(cell[i, 2]))
        w = pos_map.get(k)
        if w is None:
            w = len(pos_map)
            pos_map[k] = w
        v2w[i] = w

    n_w = len(pos_map)
    w_co = np.zeros((n_w, 3), dtype=np.float64)
    w_cnt = np.zeros(n_w, dtype=np.float64)
    np.add.at(w_co, v2w, co)
    np.add.at(w_cnt, v2w, 1.0)
    w_co /= np.maximum(w_cnt, 1.0)[:, None]

    adj = [set() for _ in range(n_w)]
    for e in me.edges:
        a, b = int(v2w[e.vertices[0]]), int(v2w[e.vertices[1]])
        if a != b:
            adj[a].add(b)
            adj[b].add(a)

    # Surgical cut barrier:
    #  - Main cane clean cut at Z = 1.605
    #  - Exclude the separate lower-right mid-bud stalk (Z < 1.83 and Y > 0.11)
    #  - Exclude the far-left lower bloom branch (Z < 1.80 and Y < -0.36)
    allowed = (
        (w_co[:, 2] >= 1.605)
        & ~((w_co[:, 2] < 1.83) & (w_co[:, 1] > 0.11))
        & ~((w_co[:, 2] < 1.80) & (w_co[:, 1] < -0.36))
    )

    s1 = int(np.argmin(np.linalg.norm(w_co - np.array([0.06, -0.20, 2.06]), axis=1)))
    s2 = int(np.argmin(np.linalg.norm(w_co - np.array([0.00, 0.23, 2.33]), axis=1)))

    vis = np.zeros(n_w, dtype=bool)
    q = deque()
    for s in (s1, s2):
        if allowed[s] and not vis[s]:
            vis[s] = True
            q.append(s)
    while q:
        u = q.popleft()
        for nb in adj[u]:
            if allowed[nb] and not vis[nb]:
                vis[nb] = True
                q.append(nb)

    main_pts = w_co[vis]

    # Measure clean circular core of the cut cane at Z in [1.612, 1.652] (reject thorn/petiole outliers > 2.0 cm!)
    cut_ring = main_pts[(main_pts[:, 2] >= 1.612) & (main_pts[:, 2] <= 1.652) & (main_pts[:, 1] >= -0.185) & (main_pts[:, 1] <= -0.105)]
    cut_center = np.median(cut_ring, axis=0)
    r_all = np.linalg.norm(cut_ring[:, :2] - cut_center[:2], axis=1)
    core_pts = cut_ring[r_all < 0.020]
    if len(core_pts) >= 12:
        cut_center = core_pts.mean(axis=0)
        cut_radius = float(np.median(np.linalg.norm(core_pts[:, :2] - cut_center[:2], axis=1)))
    else:
        cut_radius = 0.0138

    # Pull in small detached upper leaflets & top-bud inner petals within 4.5 cm of main sprig (Z_min > 1.80)
    comp_vis = vis.copy()
    added_comps = 0
    for s in range(n_w):
        if comp_vis[s] or w_co[s, 2] < 1.78:
            continue
        cq = deque([s])
        comp_vis[s] = True
        comp = []
        while cq:
            u = cq.popleft()
            comp.append(u)
            for nb in adj[u]:
                if not comp_vis[nb]:
                    comp_vis[nb] = True
                    cq.append(nb)
        cpts = w_co[comp]
        if len(comp) <= 1200 and cpts[:, 2].min() >= 1.80:
            # Subsample distance check to main_pts
            sample = cpts[:: max(1, len(cpts) // 24)]
            dmin = min(float(np.linalg.norm(main_pts - p, axis=1).min()) for p in sample)
            if dmin < 0.048:
                vis[comp] = True
                added_comps += 1

    # Also find the stem axis tangent just above the cut (Z in [1.61, 1.73], Y in [-0.20, -0.06])
    upper_stem = main_pts[(main_pts[:, 2] >= 1.66) & (main_pts[:, 2] <= 1.73) & (main_pts[:, 1] > -0.20) & (main_pts[:, 1] < -0.06)]
    upper_ctr = upper_stem.mean(axis=0) if len(upper_stem) > 10 else cut_center + np.array([0.0, 0.015, 0.09])
    tang_down = cut_center - upper_ctr
    tang_down /= max(float(np.linalg.norm(tang_down)), 1e-6)

    print(
        f"[Cut] Main+attached welded verts={int(vis.sum())} (+{added_comps} nearby leaf/petal comps) "
        f"cut_ctr=({cut_center[0]:+.4f},{cut_center[1]:+.4f},{cut_center[2]:+.4f}) "
        f"cut_r={cut_radius*100:.2f}cm tang_down=({tang_down[0]:+.2f},{tang_down[1]:+.2f},{tang_down[2]:+.2f})",
        flush=True,
    )
    return vis[v2w], cut_center, cut_radius, tang_down


def add_sculpted_thorn(bm, uv_layer, col_layer, origin, tangent, outward, length, base_r, segs_u=10, segs_v=7):
    """Build one curved gothic woody rose thorn protruding smoothly from the cane."""
    from mathutils import Vector

    t = tangent.normalized()
    n = (outward - t * outward.dot(t)).normalized()
    b = t.cross(n).normalized()

    rings = []
    for iv in range(segs_v + 1):
        s = iv / segs_v
        # Hook gently downward along -tangent (rose prickles curve backward!)
        c = origin + n * (length * s) - t * (length * 0.34 * (s ** 1.85))
        # Broad flared lenticular base tapering into a crisp needle point
        rx = base_r * ((1.0 - s) ** 1.25) * (1.25 if s < 0.25 else 1.0)
        ry = base_r * 0.58 * ((1.0 - s) ** 1.35)
        if iv == segs_v:
            v_tip = bm.verts.new(c)
            rings.append([v_tip])
        else:
            ring = []
            for iu in range(segs_u):
                ang = (2.0 * math.pi * iu) / segs_u
                p = c + t * (math.cos(ang) * rx) + b * (math.sin(ang) * ry)
                ring.append(bm.verts.new(p))
            rings.append(ring)

    def bark_uv(u01, v01):
        # Map v01 (length) along wider U axis (211 px bark grain) & u01 (circumference) along V axis
        uu = 1.0 - abs(2.0 * ((v01 * 1.4) % 1.0) - 1.0)
        vv = 1.0 - abs(2.0 * (u01 % 1.0) - 1.0)
        return (BARK_U0 + (BARK_U1 - BARK_U0) * uu, BARK_V0 + (BARK_V1 - BARK_V0) * vv)

    for iv in range(segs_v):
        v0 = iv / segs_v
        v1 = (iv + 1) / segs_v
        r0 = rings[iv]
        r1 = rings[iv + 1]
        if len(r1) == 1:
            tip = r1[0]
            for iu in range(segs_u):
                u0 = iu / segs_u
                u1 = (iu + 1) / segs_u
                try:
                    f = bm.faces.new((r0[iu], r0[(iu + 1) % segs_u], tip))
                    f.smooth = True
                    uvs = (bark_uv(u0, v0), bark_uv(u1, v0), bark_uv(0.5 * (u0 + u1), v1))
                    for lp, uv in zip(f.loops, uvs):
                        lp[uv_layer].uv = uv
                        lp[col_layer] = (0.0, 0.0, 0.0, 1.0)
                except ValueError:
                    pass
        else:
            for iu in range(segs_u):
                iu2 = (iu + 1) % segs_u
                u0 = iu / segs_u
                u1 = (iu + 1) / segs_u
                try:
                    f = bm.faces.new((r0[iu], r0[iu2], r1[iu2], r1[iu]))
                    f.smooth = True
                    uvs = (bark_uv(u0, v0), bark_uv(u1, v0), bark_uv(u1, v1), bark_uv(u0, v1))
                    for lp, uv in zip(f.loops, uvs):
                        lp[uv_layer].uv = uv
                        lp[col_layer] = (0.0, 0.0, 0.0, 1.0)
                except ValueError:
                    pass


def add_lower_thorny_cane(bm, uv_layer, col_layer, cut_center, cut_radius, tang_down):
    """Extend a graceful organic S-curved thorny woody lower cane seamlessly matching the upper cane's exact radius & bark grain."""
    from mathutils import Vector

    # Start 1.6 cm inside the real upper cane so the joint is 100% seamless with zero shoulder!
    p0 = Vector((float(cut_center[0]), float(cut_center[1]), float(cut_center[2]) + 0.016))
    # Graceful botanical S-curve continuing the upper cane's downward-right sweep down to a 1:1.95 cutting silhouette
    p1 = p0 + Vector((0.006, 0.042, -0.210))
    p2 = p0 + Vector((-0.008, 0.145, -0.450))
    p3 = p0 + Vector((0.002, 0.168, -0.665))

    def cubic(t):
        mt = 1.0 - t
        return (mt**3) * p0 + 3.0 * (mt**2) * t * p1 + 3.0 * mt * (t**2) * p2 + (t**3) * p3

    n_steps = 32
    segs = 20
    pts = [cubic(i / n_steps) for i in range(n_steps + 1)]
    # Match exact measured upper cane radius (~1.38 cm) tapering gently to 1.12 cm at cut tip!
    r0_base = max(0.0125, min(cut_radius * 0.98, 0.0152))
    r1_base = r0_base * 0.80

    # Build orthonormal frames along spine
    frames = []
    prev_n = Vector((1.0, 0.0, 0.0))
    for i in range(n_steps + 1):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == n_steps:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        n = (prev_n - t * prev_n.dot(t)).normalized()
        b = t.cross(n).normalized()
        prev_n = n
        frames.append((t, n, b))

    # Create rings with subtle woody bark flutes & oblique 34-deg botanical pruning bevel at bottom
    rings = []
    oblique_tilt = math.tan(math.radians(34.0))
    for i in range(n_steps + 1):
        s = i / n_steps
        t, n, b = frames[i]
        r_mid = r0_base * (1.0 - s) + r1_base * s
        if i == 0:
            r_mid *= 0.86
        elif i == 1:
            r_mid *= 0.96
        ring = []
        for j in range(segs):
            ang = (2.0 * math.pi * j) / segs
            ridge = 1.0 + (0.070 * math.sin(ang * 3.0 + s * 6.0) + 0.038 * math.cos(ang * 5.0 - s * 8.0)) * (1.0 - 0.55 * s)
            rad = r_mid * ridge
            radial = n * math.cos(ang) + b * math.sin(ang)
            p = pts[i] + radial * rad
            if s > 0.88:
                w_cut = (s - 0.88) / 0.12
                p = p + t * (math.sin(ang) * rad * oblique_tilt * w_cut)
            ring.append(bm.verts.new(p))
        rings.append(ring)

    def bark_uv(u01, v01):
        # Map length v01 along wide U bark grain (211 px), circumference u01 along V
        uu = 1.0 - abs(2.0 * ((v01 * 2.4) % 1.0) - 1.0)
        vv = 1.0 - abs(2.0 * (u01 % 1.0) - 1.0)
        return (BARK_U0 + (BARK_U1 - BARK_U0) * uu, BARK_V0 + (BARK_V1 - BARK_V0) * vv)

    for i in range(n_steps):
        v0 = i / n_steps
        v1 = (i + 1) / n_steps
        for j in range(segs):
            j2 = (j + 1) % segs
            u0 = j / segs
            u1 = (j + 1) / segs
            try:
                f = bm.faces.new((rings[i][j], rings[i][j2], rings[i + 1][j2], rings[i + 1][j]))
                f.smooth = True
                for lp, uv in zip(f.loops, (bark_uv(u0, v0), bark_uv(u1, v0), bark_uv(u1, v1), bark_uv(u0, v1))):
                    lp[uv_layer].uv = uv
                    lp[col_layer] = (0.0, 0.0, 0.0, 1.0)
            except ValueError:
                pass

    # Cap top end inside original stem (watertight) & cap oblique bottom pruning cut with beveled woody rim + flat pith
    t_bot, n_bot, b_bot = frames[-1]
    bot_center = sum((v.co for v in rings[-1]), Vector((0.0, 0.0, 0.0))) / len(rings[-1])
    inner_ring = []
    for v in rings[-1]:
        p_in = bot_center + (v.co - bot_center) * 0.72 + t_bot * 0.0018
        inner_ring.append(bm.verts.new(p_in))
    v_bot_ctr = bm.verts.new(bot_center + t_bot * 0.0022)

    for j in range(segs):
        j2 = (j + 1) % segs
        # Beveled bark edge
        try:
            f = bm.faces.new((rings[-1][j], rings[-1][j2], inner_ring[j2], inner_ring[j]))
            f.smooth = False
            for lp in f.loops:
                lp[uv_layer].uv = (BARK_U0 + 0.04, BARK_V0 + 0.04)
                lp[col_layer] = (0.0, 0.0, 0.0, 1.0)
        except ValueError:
            pass
        # Pith center fan
        try:
            f = bm.faces.new((inner_ring[j], inner_ring[j2], v_bot_ctr))
            f.smooth = False
            for lp in f.loops:
                lp[uv_layer].uv = (BARK_U0 + 0.08, BARK_V0 + 0.08)
                lp[col_layer] = (0.0, 0.0, 0.0, 1.0)
        except ValueError:
            pass

    # Top internal cap
    top_center = sum((v.co for v in rings[0]), Vector((0.0, 0.0, 0.0))) / len(rings[0])
    v_top_ctr = bm.verts.new(top_center)
    for j in range(segs):
        j2 = (j + 1) % segs
        try:
            f = bm.faces.new((rings[0][j2], rings[0][j], v_top_ctr))
            for lp in f.loops:
                lp[uv_layer].uv = (BARK_U0 + 0.05, BARK_V0 + 0.05)
                lp[col_layer] = (0.0, 0.0, 0.0, 1.0)
        except ValueError:
            pass

    # Add 5 gothic curved woody rose thorns naturally staggered along the lower cane
    thorn_specs = [
        (0.16, math.radians(-85.0), 0.036, 0.0092),
        (0.34, math.radians( 75.0), 0.042, 0.0102),
        (0.52, math.radians(-68.0), 0.036, 0.0090),
        (0.69, math.radians( 95.0), 0.038, 0.0092),
        (0.83, math.radians(-105.0), 0.030, 0.0080),
    ]
    for s_pos, az, tlen, trad in thorn_specs:
        idx = int(round(s_pos * n_steps))
        t, n, b = frames[idx]
        r_here = r0_base * (1.0 - s_pos) + r1_base * s_pos
        out_dir = (n * math.cos(az) + b * math.sin(az)).normalized()
        orig = pts[idx] + out_dir * (r_here * 0.65)
        add_sculpted_thorn(bm, uv_layer, col_layer, orig, t, out_dir, tlen, trad)

    # Explicitly verify outward face winding on every cane & thorn face (NEVER run global recalc_face_normals on open-cut Meshy upper sprig!)
    for i in range(n_steps):
        for j in range(segs):
            pass  # Checked via closed sub-bmesh recalc below!
    # Return an ideal graft point mid-lower-stem for a balanced companion compound leaf!
    leaf_idx = int(round(0.45 * n_steps))
    return pts[leaf_idx], frames[leaf_idx]


def clone_balanced_lower_leaf(src_obj, dst_bm, uv_layer, col_layer, graft_pt):
    """Clone one authentic compound 3-leaflet rose leaf from the upper-left sprig (Z=1.77..1.93, Y=-0.41..-0.16)
    and graft it cleanly onto the lower-right side of the extended cane for harmonious 1x2 silhouette balance."""
    import bmesh
    import numpy as np
    from mathutils import Euler, Matrix, Vector

    me = src_obj.data
    bm_tmp = bmesh.new()
    bm_tmp.from_mesh(me)
    bm_tmp.verts.ensure_lookup_table()
    bm_tmp.faces.ensure_lookup_table()

    src_uv = bm_tmp.loops.layers.uv.active
    src_col = bm_tmp.loops.layers.float_color.active or bm_tmp.loops.layers.color.active

    # Isolate the clean left compound leaf cluster at Y in [-0.42, -0.175], Z in [1.76, 1.935]
    # Keep only faces whose centroid falls inside that leaf box AND whose Col.R < 0.25 (zero petals!)
    keep_faces = []
    for f in bm_tmp.faces:
        c = f.calc_center_median()
        if -0.42 <= c.y <= -0.175 and 1.76 <= c.z <= 1.935 and -0.10 <= c.x <= 0.14:
            # Exclude main vertical cane core around Y > -0.195 & Z < 1.84
            if c.y > -0.192 and c.z < 1.845:
                continue
            r_mean = sum(lp[src_col][0] for lp in f.loops) / max(len(f.loops), 1) if src_col else 0.0
            if r_mean < 0.25:
                keep_faces.append(f)

    if len(keep_faces) < 40:
        bm_tmp.free()
        return 0

    # Find attachment pivot (rightmost vertex of that left leaf, closest to stem)
    used_verts = {v for f in keep_faces for v in f.verts}
    pivot = max(used_verts, key=lambda v: v.co.y).co.copy()

    # Mirror across Y (flip left leaf to point gracefully right-outward!), embed petiole 8 mm inside the cane!
    mat_to_origin = Matrix.Translation(-pivot)
    mat_flip = Matrix.Diagonal((1.0, -1.0, 1.0, 1.0))
    mat_rot = Euler((math.radians(-18.0), math.radians(8.0), math.radians(-16.0)), "XYZ").to_matrix().to_4x4()
    mat_scale = Matrix.Scale(0.82, 4)
    mat_place = Matrix.Translation(graft_pt + Vector((0.002, -0.006, 0.004)))
    xform = mat_place @ mat_rot @ mat_scale @ mat_flip @ mat_to_origin

    vmap = {}
    for v in used_verts:
        vmap[v.index] = dst_bm.verts.new(xform @ v.co)

    added = 0
    for f in keep_faces:
        # Because mat_flip has det = -1, reverse winding order to preserve outward normals!
        new_vs = [vmap[v.index] for v in reversed(f.verts)]
        try:
            nf = dst_bm.faces.new(new_vs)
            nf.smooth = True
            for lp_new, lp_old in zip(nf.loops, reversed(f.loops)):
                lp_new[uv_layer].uv = lp_old[src_uv].uv
                lp_new[col_layer] = (0.0, 0.0, 0.0, 1.0)
            added += 1
        except ValueError:
            pass

    bm_tmp.free()
    print(f"[Leaf] Grafted balanced lower-right compound leaf (+{added} faces)", flush=True)
    return added


def make_decimated_lod(src_obj, name: str, target_tris: int):
    """Duplicate src_obj and collapse-decimate cleanly while preserving UVMap & Col vertex-color glow."""
    import bpy

    dup = src_obj.copy()
    dup.data = src_obj.data.copy()
    dup.name = name
    dup.data.name = name
    bpy.context.scene.collection.objects.link(dup)

    dup.data.calc_loop_triangles()
    cur_tris = len(dup.data.loop_triangles)
    if cur_tris > target_tris:
        ratio = max(0.03, min(1.0, target_tris / float(cur_tris)))
        mod = dup.modifiers.new("DecimateLOD", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = ratio
        mod.use_collapse_triangulate = True
        bpy.ops.object.select_all(action="DESELECT")
        dup.select_set(True)
        bpy.context.view_layer.objects.active = dup
        bpy.ops.object.modifier_apply(modifier=mod.name)

    # Verify Col.R glow survived decimation
    dup.data.calc_loop_triangles()
    ca = dup.data.color_attributes.get("Col")
    max_r = 0.0
    if ca and len(ca.data) > 0:
        import numpy as np
        arr = np.zeros(len(ca.data) * 4, dtype=np.float32)
        ca.data.foreach_get("color", arr)
        max_r = float(arr.reshape(-1, 4)[:, 0].max())
    print(f"[LOD] {name}: tris={len(dup.data.loop_triangles)} max_ColR={max_r:.3f}", flush=True)
    return dup


def export_lodgroup_fbx(base_name: str, lod_objs: list, out_path: Path):
    import bpy

    scene = bpy.context.scene
    root = bpy.data.objects.new(f"LODGroup_{base_name}", None)
    root.empty_display_type = "PLAIN_AXES"
    root["fbx_type"] = "LodGroup"
    scene.collection.objects.link(root)

    for ob in lod_objs:
        ob.parent = root

    bpy.ops.object.select_all(action="DESELECT")
    root.select_set(True)
    for ob in lod_objs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = root

    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True,
        object_types={"EMPTY", "MESH"},
        use_custom_props=True,
        add_leaf_bones=False,
        bake_anim=False,
        mesh_smooth_type="FACE",
        axis_forward="-Y",
        axis_up="Z",
        use_tspace=True,
        path_mode="STRIP",
    )

    for ob in lod_objs:
        ob.parent = None
    bpy.data.objects.remove(root, do_unlink=True)


def setup_preview_material(mat, emission_strength: float = 0.52):
    """Configure Blender Cycles PBR + soft cyan petal glow matching UE5 M_HM_GRS_GhostRoseTree."""
    import bpy

    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_bc = nt.nodes.new("ShaderNodeTexImage")
    tex_bc.image = bpy.data.images.load(str(TEX_BC), check_existing=True)
    tex_bc.image.colorspace_settings.name = "sRGB"

    # Subtle botanical contrast & clean dark-value preservation
    mul_bc = nt.nodes.new("ShaderNodeMix")
    mul_bc.data_type = "RGBA"
    mul_bc.blend_type = "MULTIPLY"
    mul_bc.inputs["Factor"].default_value = 1.0
    mul_bc.inputs["B"].default_value = (0.94, 0.96, 0.96, 1.0)
    nt.links.new(tex_bc.outputs["Color"], mul_bc.inputs["A"])
    nt.links.new(mul_bc.outputs["Result"], bsdf.inputs["Base Color"])

    tex_orm = nt.nodes.new("ShaderNodeTexImage")
    tex_orm.image = bpy.data.images.load(str(TEX_ORM), check_existing=True)
    tex_orm.image.colorspace_settings.name = "Non-Color"
    sep_orm = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex_orm.outputs["Color"], sep_orm.inputs["Color"])
    nt.links.new(sep_orm.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep_orm.outputs["Blue"], bsdf.inputs["Metallic"])

    tex_n = nt.nodes.new("ShaderNodeTexImage")
    tex_n.image = bpy.data.images.load(str(TEX_N_GL), check_existing=True)
    tex_n.image.colorspace_settings.name = "Non-Color"
    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.inputs["Strength"].default_value = 0.85
    nt.links.new(tex_n.outputs["Color"], nrm.inputs["Color"])
    nt.links.new(nrm.outputs["Normal"], bsdf.inputs["Normal"])

    # Gentle ghostly cyan petal emission driven by Col.R (never blows out petal folds!)
    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "Col"
    sep_vc = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(attr.outputs["Color"], sep_vc.inputs["Color"])
    pow_vc = nt.nodes.new("ShaderNodeMath")
    pow_vc.operation = "POWER"
    pow_vc.inputs[1].default_value = 1.25
    nt.links.new(sep_vc.outputs["Red"], pow_vc.inputs[0])

    mul_em = nt.nodes.new("ShaderNodeMath")
    mul_em.operation = "MULTIPLY"
    mul_em.inputs[1].default_value = emission_strength
    nt.links.new(pow_vc.outputs["Value"], mul_em.inputs[0])

    bsdf.inputs["Emission Color"].default_value = (0.16, 0.94, 0.88, 1.0)
    nt.links.new(mul_em.outputs["Value"], bsdf.inputs["Emission Strength"])


def render_studio_shots(upright_obj, ground_obj):
    """Render 1) official 1024x2048 1x2 RGBA icon, 2) 3/4 ground pickup shot, 3) cut-stem & hero-bloom macro."""
    import bpy
    from mathutils import Vector

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for dev in prefs.devices:
            dev.use = True
    except Exception:
        pass
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Base Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = 0.12

    w = bpy.data.worlds.new("IconStudioWorld")
    nt = w.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs[0].default_value = (0.14, 0.17, 0.20, 1.0)
    bg.inputs[1].default_value = 0.72
    outn = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs[0], outn.inputs[0])
    scene.world = w

    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return lo

    lights = [
        add_area("KeyLight",  ( 0.85, -0.55, 0.70), (0.0, 0.0, 0.22), 26.0, 0.55, (0.98, 0.99, 1.00)),
        add_area("FillLight", ( 0.75,  0.65, 0.24), (0.0, 0.0, 0.22), 11.0, 0.70, (0.78, 0.92, 0.98)),
        add_area("RimLight",  (-0.70,  0.35, 0.65), (0.0, 0.0, 0.24), 18.0, 0.45, (0.65, 0.96, 1.00)),
        add_area("BotBounce", ( 0.45, -0.10, -0.25),(0.0, 0.0, 0.18),  4.5, 0.60, (0.85, 0.92, 0.95)),
    ]

    cam_d = bpy.data.cameras.new("StudioCam")
    cam = bpy.data.objects.new("StudioCam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    # 1) Official 1x2 transparent backpack icon (1024x2048 -> 512x1024) from upright_obj!
    upright_obj.hide_render = False
    ground_obj.hide_render = True

    pts = [upright_obj.matrix_world @ Vector(c) for c in upright_obj.bound_box]
    ys = [p.y for p in pts]
    zs = [p.z for p in pts]
    y_mid = 0.5 * (min(ys) + max(ys))
    z_mid = 0.5 * (min(zs) + max(zs))
    span_y = max(ys) - min(ys)
    span_z = max(zs) - min(zs)

    # Orthographic 1:2 portrait camera looking from +X toward -X (with tiny 4-deg 3/4 lift for depth!)
    cam_d.type = "ORTHO"
    # In portrait 1024x2048, ortho_scale corresponds to the LONGER axis (height = 2048)!
    cam_d.ortho_scale = max(span_z / 0.87, (span_y * 2.0) / 0.86)
    cam.location = Vector((1.25, y_mid - 0.03, z_mid + 0.04))
    cam.rotation_euler = (Vector((0.0, y_mid, z_mid)) - cam.location).to_track_quat("-Z", "Y").to_euler()

    scene.render.resolution_x = 1024
    scene.render.resolution_y = 2048
    scene.render.film_transparent = True
    scene.cycles.samples = 96
    scene.render.filepath = str(RAW_ICON)
    bpy.ops.render.render(write_still=True)
    print(f"[Render] Saved raw 1x2 icon -> {RAW_ICON}", flush=True)

    # 2) 3/4 ground pickup preview resting on dark dungeon stone slab
    upright_obj.hide_render = True
    ground_obj.hide_render = False

    bpy.ops.mesh.primitive_plane_add(size=1.8, location=(0.0, 0.0, 0.0))
    floor = bpy.context.active_object
    fmat = bpy.data.materials.new("DarkStoneFloor")
    fbsdf = fmat.node_tree.nodes.get("Principled BSDF")
    if fbsdf:
        fbsdf.inputs["Base Color"].default_value = (0.016, 0.020, 0.024, 1.0)
        fbsdf.inputs["Roughness"].default_value = 0.88
        if "Specular IOR Level" in fbsdf.inputs:
            fbsdf.inputs["Specular IOR Level"].default_value = 0.18
    floor.data.materials.append(fmat)

    gpts = [ground_obj.matrix_world @ Vector(c) for c in ground_obj.bound_box]
    gctr = sum(gpts, Vector((0.0, 0.0, 0.0))) / 8.0
    cam_d.type = "PERSP"
    cam_d.lens = 58.0
    cam.location = gctr + Vector((0.42, -0.34, 0.34))
    cam.rotation_euler = (gctr - cam.location).to_track_quat("-Z", "Y").to_euler()

    scene.render.resolution_x = 960
    scene.render.resolution_y = 720
    scene.render.film_transparent = False
    scene.cycles.samples = 64
    scene.render.filepath = str(GROUND_SHOT)
    bpy.ops.render.render(write_still=True)

    # 3) Close-up macro of freshly cut lower stem + thorns + lower grafted leaf
    upright_obj.hide_render = False
    ground_obj.hide_render = True
    floor.hide_render = True
    cam.location = Vector((0.46, y_mid - 0.06, 0.14))
    cam.rotation_euler = (Vector((0.0, y_mid, 0.15)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.resolution_x = 800
    scene.render.resolution_y = 800
    scene.cycles.samples = 48
    scene.render.filepath = str(MACRO_SHOT)
    bpy.ops.render.render(write_still=True)

    bpy.data.objects.remove(floor, do_unlink=True)
    bpy.data.objects.remove(cam, do_unlink=True)
    for lo in lights:
        bpy.data.objects.remove(lo, do_unlink=True)


def run_build():
    import bmesh
    import bpy
    import numpy as np
    from mathutils import Euler, Matrix, Vector

    bpy.ops.wm.open_mainfile(filepath=str(SRC_BLEND))
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"

    src_obj = bpy.data.objects.get("SM_HM_GRS_GhostRoseTree")
    if not src_obj:
        raise RuntimeError("SM_HM_GRS_GhostRoseTree not found in GhostRose_Master_V1.blend")

    # 1. Surgically extract the upper blooming hero cutting via welded graph flood-fill
    keep_mask, cut_center, cut_radius, tang_down = extract_upper_cutting_verts(src_obj.data)

    # Read authentic petal glow Col attribute from POINT or CORNER domain BEFORE copying into BMesh!
    src_me = src_obj.data
    n_src_v = len(src_me.vertices)
    vert_col_rgba = np.zeros((n_src_v, 4), dtype=np.float32)
    vert_col_rgba[:, 3] = 1.0
    src_ca = src_me.color_attributes.get("Col")
    if src_ca and len(src_ca.data) > 0:
        raw_c = np.zeros(len(src_ca.data) * 4, dtype=np.float32)
        src_ca.data.foreach_get("color", raw_c)
        raw_c = raw_c.reshape(-1, 4)
        if src_ca.domain == "POINT":
            vert_col_rgba = raw_c
        else:
            vi_l = np.zeros(len(src_me.loops), dtype=np.int64)
            src_me.loops.foreach_get("vertex_index", vi_l)
            vc_sum = np.zeros((n_src_v, 4), dtype=np.float32)
            vc_cnt = np.zeros(n_src_v, dtype=np.float32)
            np.add.at(vc_sum, vi_l, raw_c)
            np.add.at(vc_cnt, vi_l, 1.0)
            vert_col_rgba = vc_sum / np.maximum(vc_cnt, 1.0)[:, None]
    print(f"[Col] Loaded source Col ({src_ca.domain if src_ca else 'NONE'}): max_R={float(vert_col_rgba[:,0].max()):.3f}", flush=True)

    # Copy kept geometry into fresh BMesh preserving exact UVMap & Col vertex color glow!
    bm_src = bmesh.new()
    bm_src.from_mesh(src_me)
    bm_src.verts.ensure_lookup_table()
    bm_src.faces.ensure_lookup_table()
    src_uv = bm_src.loops.layers.uv.active

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    col_layer = bm.loops.layers.float_color.new("Col")

    vmap = {}
    for f in bm_src.faces:
        if all(keep_mask[v.index] for v in f.verts):
            vs = []
            for v in f.verts:
                nv = vmap.get(v.index)
                if nv is None:
                    nv = bm.verts.new(v.co.copy())
                    vmap[v.index] = nv
                vs.append(nv)
            try:
                nf = bm.faces.new(vs)
                nf.smooth = f.smooth
                for lp_n, lp_o in zip(nf.loops, f.loops):
                    lp_n[uv_layer].uv = lp_o[src_uv].uv
                    c_v = vert_col_rgba[lp_o.vert.index]
                    lp_n[col_layer] = (float(c_v[0]), float(c_v[1]), float(c_v[2]), 1.0)
            except ValueError:
                pass
    bm_src.free()
    print(f"[Extract] Upper sprig faces={len(bm.faces)} verts={len(bm.verts)}", flush=True)

    # Gently bend the wide upper-right companion bud branch ~14 deg inward around the fork (0, -0.09, 1.78)
    # so the sprig achieves an ideal slender ~1:1.92 botanical proportion matching a 1x2 inventory slot!
    fork_pivot = Vector((0.0, -0.09, 1.78))
    for v in bm.verts:
        if v.co.z > 1.76 and v.co.y > -0.10:
            wz = max(0.0, min(1.0, (v.co.z - 1.76) / 0.18))
            wy = max(0.0, min(1.0, (v.co.y - (-0.10)) / 0.14))
            w = wz * wz * (3.0 - 2.0 * wz) * wy * wy * (3.0 - 2.0 * wy)
            ang = math.radians(14.5 * w)  # Rotate around +X: positive X-rot tilts (+Y,+Z) toward -Y (inward!)
            rel = v.co - fork_pivot
            ca_a, sa_a = math.cos(ang), math.sin(ang)
            v.co = fork_pivot + Vector((rel.x, rel.y * ca_a - rel.z * sa_a, rel.y * sa_a + rel.z * ca_a))

    # 2. Extend graceful S-curved thorny woody lower cane in a closed BMesh, orient ONLY new cane/thorn faces outward, then merge!
    bm_cane = bmesh.new()
    cane_uv = bm_cane.loops.layers.uv.new("UVMap")
    cane_col = bm_cane.loops.layers.float_color.new("Col")
    graft_pt, _ = add_lower_thorny_cane(bm_cane, cane_uv, cane_col, cut_center, cut_radius, tang_down)
    bmesh.ops.recalc_face_normals(bm_cane, faces=bm_cane.faces)

    # Merge oriented lower cane & thorns into bm (preserving 100% original outward winding of extracted Meshy faces!)
    cmap = {}
    for v in bm_cane.verts:
        cmap[v.index] = bm.verts.new(v.co.copy())
    for f in bm_cane.faces:
        try:
            nf = bm.faces.new([cmap[v.index] for v in f.verts])
            nf.smooth = f.smooth
            for lp_n, lp_o in zip(nf.loops, f.loops):
                lp_n[uv_layer].uv = lp_o[cane_uv].uv
                lp_n[col_layer] = tuple(lp_o[cane_col])
        except ValueError:
            pass
    bm_cane.free()

    # 3. Graft 1 balanced compound rose leaf onto lower-right of the cane (winding already reversed for mirror!)
    clone_balanced_lower_leaf(src_obj, bm, uv_layer, col_layer, graft_pt)
    bm.normal_update()

    # 4. Normalize upright specimen to real-world 44.0 cm height, centered XY, MinZ = 0, front facing +X!
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    raw_h = max(zs) - min(zs)
    raw_w = max(ys) - min(ys)
    scale_f = TARGET_UPRIGHT_HEIGHT_M / max(raw_h, 1e-4)
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    zmin = min(zs)

    bmesh.ops.translate(bm, vec=Vector((-cx, -cy, -zmin)), verts=bm.verts)
    bmesh.ops.scale(bm, vec=Vector((scale_f, scale_f, scale_f)), verts=bm.verts)
    # Slight graceful 4-deg tilt in YZ so the cutting flows dynamically up-right in the 1x2 slot
    bmesh.ops.rotate(bm, cent=Vector((0.0, 0.0, 0.22)), matrix=Matrix.Rotation(math.radians(-3.5), 3, "X"), verts=bm.verts)
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    bmesh.ops.translate(bm, vec=Vector((-0.5 * (min(xs) + max(xs)), -0.5 * (min(ys) + max(ys)), -min(zs))), verts=bm.verts)

    final_w = (max(ys) - min(ys)) * 100.0
    final_h = (max(zs) - min(zs)) * 100.0
    final_d = (max(xs) - min(xs)) * 100.0
    print(f"[Norm] Upright cutting: raw=({raw_w:.3f}x{raw_h:.3f}m, ratio={raw_h/raw_w:.2f}) -> final=({final_d:.1f} x {final_w:.1f} x {final_h:.1f} cm)", flush=True)

    # Build clean material & scene containing ONLY our new pickup assets
    mat = bpy.data.materials.new("M_HM_GRS_GhostRoseTree")
    setup_preview_material(mat, emission_strength=0.48)

    me_up = bpy.data.meshes.new("GhostRose_Pickup_Upright")
    bm.to_mesh(me_up)
    bm.free()
    me_up.materials.append(mat)
    me_up.uv_layers.active_index = 0
    me_up.uv_layers[0].active_render = True
    me_up.color_attributes.active_color_index = 0
    me_up.color_attributes.render_color_index = 0
    me_up.update(calc_edges=True)

    # Remove old tree/motes objects from scene so Master .blend stays clean
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)

    ob_up = bpy.data.objects.new("GhostRose_Pickup_Upright", me_up)
    scene.collection.objects.link(ob_up)

    # 5. Build Ground-Resting World Pickup mesh (`SM_HM_GRS_GhostRose_Pickup`)
    # Rotate -78 deg around Y so the glowing +X bloom face looks UPWARD toward +Z and the thorny stem rests on Z=0!
    bm_g = bmesh.new()
    bm_g.from_mesh(me_up)
    tf_ground = Matrix.Rotation(math.radians(14.0), 4, "Z") @ Matrix.Rotation(math.radians(-78.0), 4, "Y") @ Matrix.Scale(0.95, 4)
    bmesh.ops.transform(bm_g, matrix=tf_ground, verts=bm_g.verts)
    gxs = [v.co.x for v in bm_g.verts]
    gys = [v.co.y for v in bm_g.verts]
    gzs = [v.co.z for v in bm_g.verts]
    bmesh.ops.translate(bm_g, vec=Vector((-0.5 * (min(gxs) + max(gxs)), -0.5 * (min(gys) + max(gys)), -min(gzs))), verts=bm_g.verts)
    g_dim = ((max(gxs) - min(gxs)) * 100.0, (max(gys) - min(gys)) * 100.0, (max(gzs) - min(gzs)) * 100.0)
    print(f"[Ground] Pickup resting dims: ({g_dim[0]:.1f} x {g_dim[1]:.1f} x {g_dim[2]:.1f} cm)", flush=True)

    me_g = bpy.data.meshes.new("SM_HM_GRS_GhostRose_Pickup_Raw")
    bm_g.to_mesh(me_g)
    bm_g.free()
    me_g.materials.append(mat)
    me_g.uv_layers.active_index = 0
    me_g.uv_layers[0].active_render = True
    me_g.color_attributes.active_color_index = 0
    me_g.color_attributes.render_color_index = 0
    me_g.update(calc_edges=True)

    ob_g_raw = bpy.data.objects.new("SM_HM_GRS_GhostRose_Pickup_Raw", me_g)
    scene.collection.objects.link(ob_g_raw)

    # 6. Build 3 clean LODs (LOD0 ~14.5k, LOD1 ~4.6k, LOD2 ~1.5k) preserving UVMap & Col.R glow!
    lod0 = make_decimated_lod(ob_g_raw, "SM_HM_GRS_GhostRose_Pickup_LOD0", 14500)
    lod1 = make_decimated_lod(ob_g_raw, "SM_HM_GRS_GhostRose_Pickup_LOD1", 4600)
    lod2 = make_decimated_lod(ob_g_raw, "SM_HM_GRS_GhostRose_Pickup_LOD2", 1500)
    bpy.data.objects.remove(ob_g_raw, do_unlink=True)

    export_lodgroup_fbx("SM_HM_GRS_GhostRose_Pickup", [lod0, lod1, lod2], PICKUP_FBX)
    lod_tris = [len(o.data.loop_triangles) for o in (lod0, lod1, lod2)]
    print(f"[Export] {PICKUP_FBX} LOD_tris={lod_tris}", flush=True)

    # Hide LOD1/LOD2 for studio renders & save clean Master .blend
    lod1.hide_render = True
    lod1.hide_viewport = True
    lod2.hide_render = True
    lod2.hide_viewport = True

    render_studio_shots(ob_up, lod0)

    ob_up.hide_render = False
    lod0.hide_render = False
    bpy.ops.wm.save_as_mainfile(filepath=str(MASTER_BLND))

    manifest = {
        "revision": "GhostRose_Pickup_V1_20261225",
        "source_blend": str(SRC_BLEND),
        "master_blend": str(MASTER_BLND),
        "pickup_fbx": str(PICKUP_FBX),
        "lods_tris": lod_tris,
        "upright_cm": [round(final_d, 2), round(final_w, 2), round(final_h, 2)],
        "ground_cm": [round(g_dim[0], 2), round(g_dim[1], 2), round(g_dim[2], 2)],
        "reuse_material": "/Game/Dungeons/HedgeMaze/GhostRose/Materials/M_HM_GRS_GhostRoseTree",
        "icon_png": str(OUT_ICON),
    }
    MANIFEST_P.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"GHOST_ROSE_PICKUP_BUILD_OK=1 lod_tris={lod_tris}", flush=True)


def run_post():
    """Downscale 1024x2048 -> 512x1024 1x2 official icon & compose visual QA comparison board."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter

    raw = Image.open(RAW_ICON).convert("RGBA")
    # Clean crop to visible alpha bbox & refit cleanly into 1024x2048 canvas with generous balanced margins
    arr = np.array(raw)
    ys, xs = np.nonzero(arr[:, :, 3] > 8)
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    cropped = raw.crop((x0, y0, x1, y1))

    # Target ~88% height / ~88% width max inside 512x1024 (matching sunken_spring_iris & bolete_mushroom!)
    tw, th = 512, 1024
    scale = min((tw * 0.88) / cropped.width, (th * 0.90) / cropped.height)
    nw = max(1, int(round(cropped.width * scale)))
    nh = max(1, int(round(cropped.height * scale)))
    resized = cropped.resize((nw, nh), Image.Resampling.LANCZOS)

    canvas = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    ox = (tw - nw) // 2
    oy = (th - nh) // 2
    canvas.paste(resized, (ox, oy), resized)

    # Subtle cyan bloom halo around glowing petals only (strictly keeping clean dark silhouette!)
    out_arr = np.array(canvas, dtype=np.float32)
    alpha = out_arr[:, :, 3] / 255.0
    rgb = out_arr[:, :, :3] / 255.0
    # Detect bright cool-cyan petals (luma > 0.65 & cool tint)
    lum = rgb[:, :, 0] * 0.2126 + rgb[:, :, 1] * 0.7152 + rgb[:, :, 2] * 0.0722
    petal_mask = np.clip((lum - 0.62) / 0.28, 0.0, 1.0) * alpha
    glow_img = Image.fromarray(np.clip(petal_mask * 255.0, 0, 255).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=9.0))
    g = (np.array(glow_img, dtype=np.float32) / 255.0) * 0.22
    halo = np.zeros_like(out_arr)
    halo[:, :, 0] = 72.0
    halo[:, :, 1] = 235.0
    halo[:, :, 2] = 230.0
    halo[:, :, 3] = np.clip(g * 255.0, 0, 255)
    halo_im = Image.fromarray(halo.astype(np.uint8), mode="RGBA")
    final_im = Image.alpha_composite(halo_im, canvas)
    final_im.save(OUT_ICON)
    print(f"[Icon] Saved official 512x1024 1x2 icon -> {OUT_ICON} (fill={nw/tw:.2f}x{nh/th:.2f})", flush=True)

    # Compose 4-panel QA board: New Icon | Side-by-Side Ref (Iris & Bolete) | Ground Pickup | Cut Stem Macro
    W, H = 1920, 1080
    board = Image.new("RGB", (W, H), (22, 26, 31))
    dr = ImageDraw.Draw(board)

    def draw_slot(im_rgba, x, y, w, h, title):
        dr.rectangle([x, y, x + w, y + h], fill=(30, 35, 42), outline=(92, 106, 122), width=2)
        sc = min((w - 20) / im_rgba.width, (h - 46) / im_rgba.height)
        rw, rh = max(1, int(im_rgba.width * sc)), max(1, int(im_rgba.height * sc))
        sub = im_rgba.resize((rw, rh), Image.Resampling.LANCZOS)
        px = x + (w - rw) // 2
        py = y + 36 + (h - 44 - rh) // 2
        if sub.mode == "RGBA":
            bg = Image.new("RGB", (rw, rh), (30, 35, 42))
            bg.paste(sub, (0, 0), sub)
            board.paste(bg, (px, py))
        else:
            board.paste(sub, (px, py))
        dr.text((x + 12, y + 10), title, fill=(226, 232, 238))

    # Left: 3 reference 1x2 slots side-by-side (New Ghost Rose vs Sunken Spring Iris vs Bolete Mushroom)
    draw_slot(final_im, 20, 20, 340, 720, "NEW Ghost Rose (1x2 Cutting)")
    if IRIS_ICON.exists():
        draw_slot(Image.open(IRIS_ICON).convert("RGBA"), 374, 20, 340, 720, "REF Sunken Spring Iris (1x2)")
    if BOLETE_ICON.exists():
        draw_slot(Image.open(BOLETE_ICON).convert("RGBA"), 728, 20, 340, 720, "REF Bolete Mushroom (1x2)")

    # Right top: Ground pickup 3/4 resting shot
    if GROUND_SHOT.exists():
        draw_slot(Image.open(GROUND_SHOT).convert("RGB"), 1084, 20, 816, 520, "3D World Pickup (Resting on Stone Floor)")
    # Right bottom: Cut stem & thorn macro
    if MACRO_SHOT.exists():
        draw_slot(Image.open(MACRO_SHOT).convert("RGB"), 1084, 554, 816, 506, "Macro: Cut Stem / Thorns / Lower Leaf")

    # Bottom-left: Live-scale Cold Steel inventory slot mockup (64x128 & 96x192)
    dr.rectangle([20, 756, 1068, 1060], fill=(18, 21, 26), outline=(80, 92, 106), width=2)
    dr.text((34, 768), "Cold Steel Inventory 1x2 Slot Readability Preview (64x128 & 96x192)", fill=(218, 194, 130))
    for idx, (label, im_p) in enumerate([("Ghost Rose", final_im), ("Spring Iris", Image.open(IRIS_ICON).convert("RGBA")), ("Bolete", Image.open(BOLETE_ICON).convert("RGBA"))]):
        bx = 44 + idx * 336
        # 64x128
        dr.rectangle([bx, 810, bx + 68, 942], fill=(28, 33, 40), outline=(146, 112, 212) if idx == 0 else (90, 104, 120), width=2)
        s1 = im_p.resize((64, 128), Image.Resampling.LANCZOS)
        b1 = Image.new("RGB", (64, 128), (28, 33, 40)); b1.paste(s1, (0, 0), s1)
        board.paste(b1, (bx + 2, 812))
        # 96x192
        dr.rectangle([bx + 88, 810, bx + 188, 1006], fill=(28, 33, 40), outline=(146, 112, 212) if idx == 0 else (90, 104, 120), width=2)
        s2 = im_p.resize((96, 192), Image.Resampling.LANCZOS)
        b2 = Image.new("RGB", (96, 192), (28, 33, 40)); b2.paste(s2, (0, 0), s2)
        board.paste(b2, (bx + 90, 812))
        dr.text((bx, 1018), label, fill=(210, 218, 226))

    board.save(QA_SHEET)
    print(f"[QA] Saved Blender QA sheet -> {QA_SHEET}", flush=True)


def main():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["build", "post"], required=True)
    args = ap.parse_args(argv)
    if args.mode == "build":
        run_build()
    else:
        run_post()


if __name__ == "__main__":
    main()
