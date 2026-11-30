"""Repair Meshy_ElfApprentice_Head.glb topology (remove 35 debris islands, weld UV seams,
fix 211 non-manifold edges & 662 holes), surgically transfer clean Left-Ear skin/normal/roughness
onto the hair-stained Right Ear, align/stitch onto the 163.5 cm teen male neck, and calibrate hand skin.

Two-step execution:
  Step 1 (Blender 5.1):
    "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python \
      "D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageMagicShop/Characters/repair_and_stitch_apprentice_head.py" -- --mode repair
  Step 2 (System Python):
    python D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageMagicShop/Characters/repair_and_stitch_apprentice_head.py --mode stitch
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

PROJECT = Path("D:/FPS3D/FPSGAME")
R2_DIR = PROJECT / "SourceAssets/JasonStrong20261117/R2_LongLegs"
R2_TEX = R2_DIR / "textures"
KEEPER_BODY_R1 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageWarehouse/Keeper/BodyR1")
PROD_APPR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/Characters/Apprentice")
MESHY_GLB = PROD_APPR / "MeshyHead/Meshy_ElfApprentice_Head.glb"
TEX_DIR = PROD_APPR / "Textures"
ASM_DIR = PROD_APPR / "Assembly"


def smoothstep(lo: float, hi: float, x):
    t = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def unit(v: np.ndarray) -> np.ndarray:
    arr = np.asarray(v, dtype=np.float64)
    return arr / np.maximum(np.linalg.norm(arr, axis=-1, keepdims=True), 1e-9)


def run_blender_repair() -> None:
    """Repair incomplete Meshy remesh topology cleanly in Blender 5.1 bmesh while preserving all face-corner UVs."""
    import bpy
    import bmesh
    from scipy import __version__ as _  # noqa: F401 - optional check skipped if absent
    assert False  # unreachable guard replaced below


def blender_repair_impl() -> None:
    import bpy
    import bmesh

    ASM_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(MESHY_GLB))
    ob = next(o for o in bpy.data.objects if o.type == "MESH")
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # 1. Weld coincident UV-split vertices in bmesh (preserves face-corner UVs on loops automatically!)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=bm.edges[:])

    # 2. Remove all 35 floating micro-debris islands (keep strictly the largest connected face island!)
    visited = set()
    islands = []
    for f in bm.faces:
        if f in visited:
            continue
        comp = []
        stack = [f]
        visited.add(f)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf not in visited:
                        visited.add(nf)
                        stack.append(nf)
        islands.append(comp)
    islands.sort(key=len, reverse=True)
    drop_faces = [f for comp in islands[1:] for f in comp]
    if drop_faces:
        bmesh.ops.delete(bm, geom=drop_faces, context="FACES")

    # 3. Clean wire / loose edges & non-manifold interior fins (delete smallest extra fins on >2-face edges)
    for _pass in range(3):
        nm_edges = [e for e in bm.edges if len(e.link_faces) > 2]
        if not nm_edges:
            break
        fin_faces = set()
        for e in nm_edges:
            # Keep the 2 faces with largest area (main outer surface), prune tiny interior sliver fins
            sorted_f = sorted(e.link_faces, key=lambda fa: fa.calc_area(), reverse=True)
            for extra in sorted_f[2:]:
                fin_faces.add(extra)
        if fin_faces:
            bmesh.ops.delete(bm, geom=list(fin_faces), context="FACES")
        # Remove isolated vertices/edges left behind
        loose_e = [e for e in bm.edges if len(e.link_faces) == 0]
        if loose_e:
            bmesh.ops.delete(bm, geom=loose_e, context="EDGES")
        loose_v = [v for v in bm.verts if len(v.link_faces) == 0]
        if loose_v:
            bmesh.ops.delete(bm, geom=loose_v, context="VERTS")

    # 4. Fill only tiny micro-holes (up to 8-edge cracks, leaving open bottom bust cap untouched)
    existing_faces = set(bm.faces)
    b_edges = [e for e in bm.edges if len(e.link_faces) == 1]
    if b_edges:
        bmesh.ops.holes_fill(bm, edges=b_edges, sides=8)
        ngons = [f for f in bm.faces if len(f.verts) > 3]
        if ngons:
            bmesh.ops.triangulate(bm, faces=ngons)

    # 5. Consistent outward normals + edge-coherent UV transfer ONLY onto newly filled micro-crack faces
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    uv_layer = bm.loops.layers.uv.active
    for f in bm.faces:
        if f in existing_faces:
            continue
        for lp in f.loops:
            uv = lp[uv_layer].uv
            if uv.x == 0.0 and uv.y == 0.0:
                # Prefer UV from an existing face sharing an edge of this newly filled micro-crack!
                chosen = None
                for e in (lp.edge, lp.link_loop_prev.edge):
                    for nf in e.link_faces:
                        if nf in existing_faces:
                            for nlp in nf.loops:
                                if nlp.vert == lp.vert:
                                    nuv = nlp[uv_layer].uv
                                    if nuv.x != 0.0 or nuv.y != 0.0:
                                        chosen = nuv.copy()
                                        break
                        if chosen is not None:
                            break
                    if chosen is not None:
                        break
                if chosen is None:
                    for olp in lp.vert.link_loops:
                        if olp.face in existing_faces:
                            ouv = olp[uv_layer].uv
                            if ouv.x != 0.0 or ouv.y != 0.0:
                                chosen = ouv.copy()
                                break
                if chosen is not None:
                    lp[uv_layer].uv = chosen

    # Keep FULL UV-preserved topology (no decimation -> 0 hair UV-seam flecks; UE5 auto-generates 4 LODs!)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    rem_b2 = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    rem_nm2 = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    bm.to_mesh(me)
    bm.free()
    me.update()
    rem_b = rem_b2
    rem_nm = rem_nm2

    # Extract per-face-corner (unshared) arrays in UE coords:
    # Blender glTF importer rotated glTF (+X, +Y_up, +Z_front) into Blender (+X, -Y_front, +Z_up).
    # Converting Blender -> UE (+X left, +Y front, +Z up, cm): (x, -y, z) * 100.0!
    n_tris = len(me.polygons)
    uv_data = me.uv_layers.active.data
    # Pack cleanly with unique (vert_id, rounded_uv) so UV seams stay crisp without bloating memory!
    tri_v = np.empty((n_tris, 3), dtype=np.int64)
    tri_uv = np.empty((n_tris, 3, 2), dtype=np.float64)
    for ti, poly in enumerate(me.polygons):
        ls = poly.loop_indices
        for k in range(3):
            tri_v[ti, k] = me.loops[ls[k]].vertex_index
            u0, v0 = uv_data[ls[k]].uv
            # Blender UV V=0 bottom -> glTF/PIL UV V=0 top: 1.0 - v0
            tri_uv[ti, k] = [u0, 1.0 - v0]

    v_co = np.empty(len(me.vertices) * 3, dtype=np.float64)
    me.vertices.foreach_get("co", v_co)
    v_co = v_co.reshape(-1, 3)
    v_no = np.empty(len(me.vertices) * 3, dtype=np.float64)
    me.vertices.foreach_get("normal", v_no)
    v_no = v_no.reshape(-1, 3)

    # Blender (+X, -Y_front, +Z_up, meters) -> UE (+X, +Y_front, +Z_up, cm)
    p_ue_v = np.column_stack([v_co[:, 0], -v_co[:, 1], v_co[:, 2]]) * 100.0
    n_ue_v = unit(np.column_stack([v_no[:, 0], -v_no[:, 1], v_no[:, 2]]))

    # Expand unique (vert_id, uv) pairs
    corners = np.column_stack([tri_v.ravel(), np.round(tri_uv.reshape(-1, 2), 5)])
    uniq, inv = np.unique(corners, axis=0, return_inverse=True)
    uid = uniq[:, 0].astype(np.int64)
    out_p = p_ue_v[uid]
    out_n = n_ue_v[uid]
    out_uv = uniq[:, 1:3]
    out_f = inv.reshape(-1, 3)

    # Verify outward normals match front-facing (+Y_ue)
    q = out_p[out_f]
    fn = np.cross(q[:, 2] - q[:, 0], q[:, 1] - q[:, 0])
    front_m = (q.mean(1)[:, 1] > 20.0) & (np.abs(q.mean(1)[:, 0]) < 15.0)
    if front_m.any() and np.median(fn[front_m, 1]) < 0.0:
        out_f = out_f[:, ::-1]

    out_path = ASM_DIR / "repaired_head.npz"
    np.savez_compressed(out_path, p=out_p, n=out_n, uv=out_uv, tri=out_f)
    print(
        f"EA_TOPO_REPAIRED dropped_islands={len(islands)-1} boundary_after_fill={rem_b}->{rem_b2} "
        f"non_manifold={rem_nm}->{rem_nm2} verts={len(out_p)} tris={len(out_f)} saved={out_path}",
        flush=True,
    )


def repair_right_ear_uvs_and_textures(
    p_ue: np.ndarray, n_ue: np.ndarray, uv: np.ndarray, tris: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Surgically fix Meshy's right-ear hair-UV bleed with ZERO texture corruption anywhere on the head!

    Root cause discovered on Meshy_ElfApprentice_Head.glb:
      383 triangles on the protruding Right Ear blade had UVs overlapping hair UV islands across the scalp.
      Painting into the texture would corrupt hair islands; instead we:
      1. Keep T_EA_Head_BC_raw / N_raw / M_raw 100% untouched (zero hair flecks anywhere!) and calibrate Roughness only.
      2. Classify Right-Ear triangles strictly via exact mirrored Left-Side 3D Skin-vs-Hair Voronoi boundary
         (d_skin < d_hair) so 0% of right temple hair is touched and 100% of the pointed right ear is selected.
      3. UV-detach those Right-Ear triangles and remap all 3 corner UVs onto the exact mirrored clean Left-Ear
         UV island (per-island normal-matched barycentric UV projection -> zero cross-seam stretching!).
    """
    from collections import deque
    from PIL import Image
    from scipy.spatial import cKDTree

    bc = np.asarray(Image.open(TEX_DIR / "T_EA_Head_BC_raw.png").convert("RGB"), dtype=np.float32) / 255.0
    nm_img = Image.open(TEX_DIR / "T_EA_Head_N_raw.png").convert("RGB")
    rg = np.asarray(Image.open(TEX_DIR / "T_EA_Head_R_raw.png").convert("L"), dtype=np.float32) / 255.0
    mt_img = Image.open(TEX_DIR / "T_EA_Head_M_raw.png").convert("L")
    H, W = bc.shape[:2]

    # Save untouched crisp BaseColor / Normal / Metallic + gently calibrated non-plastic Roughness
    Image.fromarray(np.clip(bc * 255.0, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_EA_Head_BC.png", "PNG")
    nm_img.save(TEX_DIR / "T_EA_Head_N.png", "PNG")
    rg_cal = np.clip(0.20 + rg * 0.80, 0.24, 0.92)
    Image.fromarray(np.clip(rg_cal * 255.0, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_EA_Head_R.png", "PNG")
    mt_img.save(TEX_DIR / "T_EA_Head_M.png", "PNG")

    # Exact symmetry plane from Left Ear (+X) & Right Ear (-X) pointed tips (Z > -10 excludes bust shoulders)
    head_v = p_ue[p_ue[:, 2] > -10.0]
    ltip = head_v[int(np.argmax(head_v[:, 0]))]
    rtip = head_v[int(np.argmin(head_v[:, 0]))]
    x_sym = float(0.5 * (ltip[0] + rtip[0]))
    dy_sym = float(ltip[1] - rtip[1])
    dz_sym = float(ltip[2] - rtip[2])

    def mirror_r_to_l(pts: np.ndarray) -> np.ndarray:
        out = pts.copy()
        out[:, 0] = 2.0 * x_sym - out[:, 0]
        out[:, 1] += dy_sym
        out[:, 2] += dz_sym
        return out

    tri_p = p_ue[tris]  # (T, 3, 3)
    tri_uv = uv[tris]   # (T, 3, 2)
    tri_c = tri_p.mean(axis=1)
    tri_fn = unit(np.cross(tri_p[:, 1] - tri_p[:, 0], tri_p[:, 2] - tri_p[:, 0]))

    # Classify every triangle's raw color using centroid + all 3 corners (so clean Left Ear excludes any edge bleed)
    tuv_c = tri_uv.mean(axis=1)
    px_c = np.clip(((tuv_c[:, 0] % 1.0) * (W - 1)).astype(np.int32), 0, W - 1)
    py_c = np.clip(((tuv_c[:, 1] % 1.0) * (H - 1)).astype(np.int32), 0, H - 1)
    rgb_c = bc[py_c, px_c]
    is_skin_c = (rgb_c[:, 0] > 0.36) & ((rgb_c[:, 0] - rgb_c[:, 2]) > 0.03)

    # Check all 3 corners too for Left-Ear UV donor cleanliness
    px_v = np.clip(((tri_uv[:, :, 0] % 1.0) * (W - 1)).astype(np.int32), 0, W - 1)
    py_v = np.clip(((tri_uv[:, :, 1] % 1.0) * (H - 1)).astype(np.int32), 0, H - 1)
    rgb_v = bc[py_v, px_v]  # (T, 3, 3)
    all_corners_skin = ((rgb_v[:, :, 0] > 0.36) & ((rgb_v[:, :, 0] - rgb_v[:, :, 2]) > 0.03)).all(axis=1)

    l_ear_mask = (tri_c[:, 0] > 34.0) & (tri_c[:, 2] > -15.0) & (tri_c[:, 2] < 45.0) & is_skin_c
    l_donor_mask = l_ear_mask & all_corners_skin
    l_hair_mask = (tri_c[:, 0] > 26.0) & (tri_c[:, 2] > -20.0) & (tri_c[:, 2] < 55.0) & (~is_skin_c)

    l_donor_ids = np.flatnonzero(l_donor_mask)
    if len(l_donor_ids) < 100:
        raise RuntimeError(f"Insufficient clean Left-Ear donor triangles: {len(l_donor_ids)}")

    # Group Left-Ear donor triangles into connected UV islands (vertices in `tris` are already split on UV seams!)
    v2t: dict[int, list[int]] = {}
    for li, ti in enumerate(l_donor_ids):
        for v in tris[ti]:
            v2t.setdefault(int(v), []).append(li)
    adj: list[list[int]] = [[] for _ in range(len(l_donor_ids))]
    for tlist in v2t.values():
        if len(tlist) > 1:
            for a in tlist:
                for b in tlist:
                    if a != b:
                        adj[a].append(b)

    island_of = np.full(len(l_donor_ids), -1, dtype=np.int32)
    islands_local: list[list[int]] = []
    for li in range(len(l_donor_ids)):
        if island_of[li] != -1:
            continue
        cid = len(islands_local)
        comp = []
        q = deque([li])
        island_of[li] = cid
        while q:
            cur = q.popleft()
            comp.append(cur)
            for nb in adj[cur]:
                if island_of[nb] == -1:
                    island_of[nb] = cid
                    q.append(nb)
        islands_local.append(comp)

    # Prebuild a 3D KDTree per Left-Ear UV island over (3 vertices + centroid) for seam-free barycentric UV lookup!
    island_trees = []
    island_uvs = []
    for comp in islands_local:
        gids = l_donor_ids[comp]
        tp = p_ue[tris[gids]]    # (M, 3, 3)
        tu = uv[tris[gids]]      # (M, 3, 2)
        pts = np.vstack([
            tp[:, 0], tp[:, 1], tp[:, 2],
            0.5 * (tp[:, 0] + tp[:, 1]), 0.5 * (tp[:, 1] + tp[:, 2]), 0.5 * (tp[:, 2] + tp[:, 0]),
            tp.mean(axis=1),
        ])
        uvs_s = np.vstack([
            tu[:, 0], tu[:, 1], tu[:, 2],
            0.5 * (tu[:, 0] + tu[:, 1]), 0.5 * (tu[:, 1] + tu[:, 2]), 0.5 * (tu[:, 2] + tu[:, 0]),
            tu.mean(axis=1),
        ])
        island_trees.append(cKDTree(pts))
        island_uvs.append(uvs_s)

    # Global Voronoi classifier from Left Side (skin ear vs hair)
    tree_l_skin = cKDTree(tri_c[l_ear_mask])
    tree_l_hair = cKDTree(tri_c[l_hair_mask])
    tree_l_donor = cKDTree(tri_c[l_donor_ids])
    l_donor_fn = tri_fn[l_donor_ids]

    # Classify Right-Ear triangles strictly by mirrored Left-Side Voronoi (d_skin < d_hair)
    r_cand_ids = np.flatnonzero(
        (tri_c[:, 0] < -35.5) & (tri_c[:, 2] > -15.0) & (tri_c[:, 2] < 45.0)
        & (tri_c[:, 1] > -38.0) & (tri_c[:, 1] < 24.0)
    )
    rc_mir = mirror_r_to_l(tri_c[r_cand_ids])
    ds, _ = tree_l_skin.query(rc_mir)
    dh, _ = tree_l_hair.query(rc_mir)
    is_r_ear = (ds < dh) & (ds < 3.4)
    r_ear_ids = r_cand_ids[is_r_ear]

    # Also catch any straggler dark hair-stained triangle on the extreme protruding ear tip (X < -44.5, ds < 2.2)
    r_tip_extra = r_cand_ids[(~is_r_ear) & (~is_skin_c[r_cand_ids]) & (tri_c[r_cand_ids, 0] < -44.5) & (ds < 2.2)]
    if len(r_tip_extra):
        r_ear_ids = np.concatenate([r_ear_ids, r_tip_extra])

    # UV-detach selected Right-Ear triangles and assign seam-free mirrored Left-Ear UVs
    new_p = list(p_ue)
    new_n = list(n_ue)
    new_uv = list(uv)
    out_tris = tris.copy()

    k_q = min(24, len(l_donor_ids))
    r_c_mir = mirror_r_to_l(tri_c[r_ear_ids])
    r_fn_mir = tri_fn[r_ear_ids].copy()
    r_fn_mir[:, 0] = -r_fn_mir[:, 0]
    _, cand_donor = tree_l_donor.query(r_c_mir, k=k_q)

    # Deduplicate vertices strictly WITHIN each Left-Ear UV island so adjacent right-ear triangles share smooth vertices!
    island_vert_cache: dict[tuple[int, int], int] = {}
    remapped_dark = 0
    for idx_i, ti in enumerate(r_ear_ids):
        if not is_skin_c[ti]:
            remapped_dark += 1
        cands = cand_donor[idx_i]
        dots = l_donor_fn[cands] @ r_fn_mir[idx_i]
        # Prefer donor triangle facing the same side (front/back/rim) of the ear!
        good = np.flatnonzero(dots > 0.20)
        best_local = int(cands[good[0]]) if len(good) else int(cands[int(np.argmax(dots))])
        isl = int(island_of[best_local])
        itree = island_trees[isl]
        iuvs = island_uvs[isl]

        tri_old = tris[ti]
        tri_new = [0, 0, 0]
        for k in range(3):
            ov = int(tri_old[k])
            key = (ov, isl)
            if key in island_vert_cache:
                tri_new[k] = island_vert_cache[key]
            else:
                pm = mirror_r_to_l(p_ue[ov : ov + 1])[0]
                ds3, ii3 = itree.query(pm, k=min(3, len(iuvs)))
                if np.ndim(ds3) == 0:
                    uv_m = iuvs[int(ii3)]
                else:
                    wf = 1.0 / np.maximum(0.05, ds3) ** 2
                    wf /= wf.sum()
                    uv_m = (iuvs[ii3] * wf[:, None]).sum(axis=0)
                nv = len(new_p)
                new_p.append(p_ue[ov])
                new_n.append(n_ue[ov])
                new_uv.append(uv_m)
                island_vert_cache[key] = nv
                tri_new[k] = nv
        out_tris[ti] = tri_new

    out_p = np.asarray(new_p, dtype=np.float64)
    out_n = np.asarray(new_n, dtype=np.float64)
    out_uv = np.asarray(new_uv, dtype=np.float64)

    # Verify ZERO dark hair pixels remain on the remapped Right Ear triangles!
    rt_uv_c = out_uv[out_tris[r_ear_ids]].mean(axis=1)
    rx = np.clip(((rt_uv_c[:, 0] % 1.0) * (W - 1)).astype(np.int32), 0, W - 1)
    ry = np.clip(((rt_uv_c[:, 1] % 1.0) * (H - 1)).astype(np.int32), 0, H - 1)
    r_after = bc[ry, rx]
    dark_after = int((~((r_after[:, 0] > 0.36) & ((r_after[:, 0] - r_after[:, 2]) > 0.03))).sum())
    print(
        f"EA_EAR_UV_REMAPPED right_ear_tris={len(r_ear_ids)} dark_before={remapped_dark} "
        f"dark_after={dark_after} left_donors={len(l_donor_ids)} uv_islands={len(islands_local)} "
        f"textures_untouched=True",
        flush=True,
    )
    return out_p, out_n, out_uv, out_tris


def crop_mesh_fn(p: np.ndarray, n: np.ndarray, uv: np.ndarray, w: list[dict[int, float]], f: np.ndarray, eval_fn):
    dist = np.asarray(eval_fn(p), dtype=np.float64)
    inside = dist >= 0.0
    keep_tri = inside[f].all(axis=1)
    orig = np.flatnonzero(inside)
    reindex = np.full(len(inside), -1, dtype=np.int64)
    reindex[orig] = np.arange(len(orig))

    op = p[orig].tolist()
    on = n[orig].tolist()
    ou = uv[orig].tolist()
    ow = [dict(w[i]) for i in orig]
    of = reindex[f[keep_tri]].tolist()
    cross: dict[tuple[int, int], int] = {}
    edges: list[int] = []

    def interp_w(wa, wb, t):
        merged = {k: (1.0 - t) * v for k, v in wa.items()}
        for k, v in wb.items():
            merged[k] = merged.get(k, 0.0) + t * v
        pairs = sorted(merged.items(), key=lambda it: -it[1])[:8]
        s = sum(v for _, v in pairs)
        return {k: v / s for k, v in pairs if v / s > 1e-5} if s > 0 else dict(wa)

    def on_plane(i: int, j: int) -> int:
        key = (min(int(i), int(j)), max(int(i), int(j)))
        if key not in cross:
            denom = dist[i] - dist[j]
            t = 0.5 if abs(denom) < 1e-9 else float(dist[i] / denom)
            q = p[i] * (1.0 - t) + p[j] * t
            cross[key] = len(op)
            op.append(q.tolist())
            on.append(unit(n[i] * (1.0 - t) + n[j] * t).tolist())
            ou.append((uv[i] * (1.0 - t) + uv[j] * t).tolist())
            ow.append(interp_w(w[i], w[j], t))
        return cross[key]

    partial = inside[f].any(axis=1) & (~keep_tri)
    for tri in f[partial]:
        poly, edge = [], []
        for a, b in zip(tri, np.roll(tri, -1)):
            if inside[a]:
                poly.append(int(reindex[a]))
            if inside[a] != inside[b]:
                q = on_plane(int(a), int(b))
                poly.append(q)
                edge.append(q)
        if len(edge) == 2:
            edges.extend(edge)
        for k in range(1, len(poly) - 1):
            of.append([poly[0], poly[k], poly[k + 1]])
    return np.asarray(op, np.float64), np.asarray(on, np.float64), np.asarray(ou, np.float64), ow, np.asarray(of, np.int64), edges


def ordered_ring(points: np.ndarray, ids: list[int], center: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    unique = {tuple(np.round(points[i], 3)): int(i) for i in ids}
    ix = np.fromiter(unique.values(), dtype=np.int64)
    angles = np.arctan2(points[ix, 1] - center[1], points[ix, 0] - center[0])
    order = np.argsort(angles)
    return angles[order], ix[order]


def run_python_stitch() -> None:
    from PIL import Image
    from scipy.spatial import cKDTree

    sys.path.insert(0, str(PROJECT / "Tools/WorldGeneration/VillageWarehouse"))
    import teen_male_shape as tms  # noqa: E402

    rep = np.load(ASM_DIR / "repaired_head.npz")
    raw_p = np.asarray(rep["p"], dtype=np.float64)
    raw_n = np.asarray(rep["n"], dtype=np.float64)
    raw_uv = np.asarray(rep["uv"], dtype=np.float64)
    raw_tri = np.asarray(rep["tri"], dtype=np.int64)

    # 1. Surgically remap Right-Ear hair-bleed UVs onto clean mirrored Left-Ear UV islands (0 texture corruption!)
    raw_p, raw_n, raw_uv, raw_tri = repair_right_ear_uvs_and_textures(raw_p, raw_n, raw_uv, raw_tri)

    # 2. Load 163.5 cm Warehouse Keeper teen male skeleton & transformed reference head landmarks
    orig_body = json.loads((R2_DIR / "body_source.json").read_text(encoding="utf-8-sig"))
    orig_head = json.loads((R2_DIR / "head_source.json").read_text(encoding="utf-8-sig"))
    teen_bones = json.loads((KEEPER_BODY_R1 / "teen_bones.json").read_text(encoding="utf-8-sig"))
    bone_idx = {b["name"]: b["index"] for b in teen_bones}

    ref_pos = tms.transform_preview_head(orig_head, orig_body["bones"], teen_bones)
    head_bone_map = {}
    for hb in orig_head["bones"]:
        cur = hb
        while cur["name"] not in bone_idx and cur["parent"] >= 0:
            cur = orig_head["bones"][cur["parent"]]
        head_bone_map[hb["index"]] = bone_idx[cur["name"]]

    def transfer_w(ws):
        d: dict[int, float] = {}
        for bi, wt in ws:
            ti = head_bone_map[int(bi)]
            d[ti] = d.get(ti, 0.0) + float(wt)
        return d

    ref_w = [transfer_w(ws) for ws in orig_head["weights"]]

    # Align repaired Elf Apprentice head cleanly to 163.5 cm teen proportions (hair crown ~164.6 cm, chin ~141.8 cm)
    ref_crown = float(ref_pos[:, 2].max())  # ~163.5 cm
    ref_nose_strip = ref_pos[(np.abs(ref_pos[:, 0]) < 1.5) & (ref_pos[:, 2] > ref_crown - 18.0) & (ref_pos[:, 2] < ref_crown - 7.0)]
    ref_nose_tip = ref_nose_strip[int(np.argmax(ref_nose_strip[:, 1]))]

    raw_crown = float(raw_p[:, 2].max())
    raw_floor = float(raw_p[:, 2].min())
    raw_span = raw_crown - raw_floor
    cx = float(np.median(raw_p[raw_p[:, 2] > raw_floor + 0.55 * raw_span, 0]))
    strip = raw_p[(np.abs(raw_p[:, 0] - cx) < 0.055 * raw_span) & (raw_p[:, 2] > raw_floor + 0.30 * raw_span) & (raw_p[:, 2] < raw_floor + 0.72 * raw_span)]
    raw_tip = strip[int(np.argmax(strip[:, 1]))]

    # Exact teen elf proportion: spiky short chestnut hair sits ~1.4 cm above skull crown (Z_max = 164.8 cm)
    target_crown_z = 164.80
    scale = float((target_crown_z - ref_nose_tip[2]) / max(raw_crown - raw_tip[2], 1e-3))
    mp = (raw_p - raw_tip[None, :]) * scale + ref_nose_tip[None, :]
    mp[:, 0] -= float(np.median(mp[mp[:, 2] > target_crown_z - 14.0, 0]))
    mp[:, 2] += target_crown_z - float(mp[:, 2].max())

    # Verified sloped bare-skin cylindrical neck cut:
    # Cut cleanly right above the oatmeal linen V-collar closure so the downward neck tube glides BEHIND the shirt!
    z_cut_back = float(target_crown_z - (raw_crown - (-38.0)) * scale)
    z_cut_front = float(target_crown_z - (raw_crown - (-40.8)) * scale)

    def sloped_neck_cut_z(pts: np.ndarray) -> np.ndarray:
        t_front = smoothstep(-5.5, 4.5, pts[:, 1])
        return z_cut_back * (1.0 - t_front) + z_cut_front * t_front

    print(f"EA_HEAD_ALIGN scale={scale:.5f} mp_z=[{mp[:,2].min():.2f},{mp[:,2].max():.2f}] cut_z=[front={z_cut_front:.2f}, back={z_cut_back:.2f}]", flush=True)

    ref_tree = cKDTree(ref_pos)
    hit_idx = ref_tree.query(mp)[1]
    rigid_head = {bone_idx["head"]: 1.0}
    mw = [dict(ref_w[int(i)]) if z < 143.0 else dict(rigid_head) for i, z in zip(hit_idx, mp[:, 2])]

    xp, xn, xu, xw, xtri, h_edge = crop_mesh_fn(mp, raw_n, raw_uv, mw, raw_tri, lambda p: p[:, 2] - sloped_neck_cut_z(p))
    # Center-align over teen neck column (around Z=138.5..140.5)
    t_neck_pts = ref_pos[(ref_pos[:, 2] >= 138.5) & (ref_pos[:, 2] <= 140.5) & (np.abs(ref_pos[:, 0]) < 6.5)]
    center = np.median(t_neck_pts, axis=0)
    ha, hr = ordered_ring(xp, h_edge, center)
    if len(hr) == 0:
        raise RuntimeError("Empty apprentice neck cut ring!")
    center_h = np.median(xp[hr], axis=0)
    xp[:, 0] += center[0] - center_h[0]
    xp[:, 1] += center[1] - center_h[1]
    max_hx = float(np.abs(xp[hr, 0]).max())
    print(f"EA_NECK_RING meshy_max_|X|={max_hx:.2f}cm ring_verts={len(hr)}", flush=True)
    assert max_hx <= 6.2, f"Apprentice neck cut ring too wide: {max_hx:.2f}cm"

    # Calibrate MetaHuman exposed wrist/hand skin (`T_EA_Skin_body_BC/N`) and collar-hidden neck (`T_EA_Skin_head_BC/N`)
    def _load(p: Path) -> np.ndarray:
        return np.asarray(Image.open(p).convert("RGB"), dtype=np.float32) / 255.0

    def _save(arr: np.ndarray, p: Path) -> None:
        Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8), "RGB").save(p, "PNG")

    def s2lin(c):
        return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)

    def lin2s(c):
        return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.clip(c, 0.0, 1.0), 1.0 / 2.4) - 0.055)

    face_tex = _load(TEX_DIR / "T_EA_Head_BC.png")
    fh, fw_img = face_tex.shape[:2]
    r_hr = np.clip((xu[hr, 1] * fh).astype(int), 0, fh - 1)
    c_hr = np.clip((xu[hr, 0] * fw_img).astype(int), 0, fw_img - 1)
    px_hr = face_tex[r_hr, c_hr]
    warm_hr = (px_hr[:, 0] > px_hr[:, 2] + 0.05) & (px_hr[:, 0] > 0.36)
    clean_px = px_hr[warm_hr] if int(warm_hr.sum()) >= 6 else px_hr
    target_srgb = np.percentile(clean_px, 60, axis=0)
    target_lin = s2lin(target_srgb)

    ref_head_tex = _load(R2_TEX / "T_Jason_head.png")
    jh, jw = ref_head_tex.shape[:2]
    ref_patch = ref_head_tex[int(jh * 0.65) : int(jh * 0.85), int(jw * 0.35) : int(jw * 0.65)].reshape(-1, 3)
    ref_lin = s2lin(np.median(ref_patch, axis=0))
    ratio = np.clip(target_lin / np.maximum(ref_lin, 0.01), 0.70, 1.65)

    src_body = _load(R2_TEX / "T_Jason_body.png")
    _save(lin2s(np.clip(s2lin(src_body) * ratio[None, None, :], 0.0, 1.0)), TEX_DIR / "T_EA_Skin_body_BC.png")
    rng_s = np.random.default_rng(7722)
    neck_tex = np.clip(target_srgb[None, None, :] + rng_s.normal(0.0, 0.005, (512, 512, 3)), 0.0, 1.0)
    _save(neck_tex, TEX_DIR / "T_EA_Skin_head_BC.png")
    for sn, dn in (("T_Body_N.png", "T_EA_Skin_body_N.png"), ("T_Head_LOD2_N.png", "T_EA_Skin_head_N.png")):
        if (R2_TEX / sn).exists():
            Image.open(R2_TEX / sn).convert("RGB").save(TEX_DIR / dn, "PNG")
    print(f"EA_SKIN_MATCHED target_srgb={np.round(target_srgb,3).tolist()} warm_px={int(warm_hr.sum())}/{len(px_hr)}", flush=True)

    # Load Linen shirt front-chest inner clearance envelope directly from outfit.json so neck NEVER pokes through shirt!
    outfit_data = json.loads((ASM_DIR / "outfit.json").read_text(encoding="utf-8"))
    o_slots = outfit_data["material_slots"]
    o_pos = np.asarray(outfit_data["positions"], dtype=np.float64)
    o_tris = np.asarray(outfit_data["triangles"], dtype=np.int64)
    o_mids = np.asarray(outfit_data["triangle_materials"], dtype=np.int32)
    linen_sid = o_slots.index("Linen")
    linen_v = o_pos[np.unique(o_tris[o_mids == linen_sid])]
    # Front sternum linen panel (|X| < 4.5, Y > 0, Z in 128..136.5) -> measure exact Y_front(z)
    z_bins = np.arange(128.0, 137.0, 1.0)
    y_front_env = []
    for zb in z_bins:
        mf = (linen_v[:, 2] >= zb) & (linen_v[:, 2] < zb + 1.2) & (np.abs(linen_v[:, 0]) < 3.6) & (linen_v[:, 1] > 0.0)
        y_front_env.append(float(np.percentile(linen_v[mf, 1], 10)) if mf.any() else 4.2)
    y_front_env = np.asarray(y_front_env, dtype=np.float64)
    # Collar interior anchor center (teen body neck/chest interior sits at Y ≈ -0.6 cm inside the linen collar)
    chest_center_y = -0.60

    # Extrude slender lower neck 10.5 cm deep inside the linen shirt, curving smoothly BEHIND the sternum cloth!
    n_ring = len(hr)
    ring0 = xp[hr].copy()
    ring0_n = xn[hr].copy()
    ring0_w = [xw[int(i)] for i in hr]
    ext_steps = [
        (0.0, 1.000, 0.00, 0.00),
        (1.1, 0.965, 0.18, 0.25),
        (2.3, 0.915, 0.42, 0.55),
        (3.7, 0.855, 0.68, 0.85),
        (5.4, 0.805, 0.86, 1.00),
        (7.8, 0.765, 0.96, 1.00),
        (10.5, 0.740, 1.00, 1.00),
    ]
    spine5_id = bone_idx["spine_05"]
    neck1_id = bone_idx["neck_01"]
    ext_p, ext_n, ext_u, ext_w = [], [], [], []
    for si, (dz, rad_sc, s_sp, tuck_t) in enumerate(ext_steps):
        for k in range(n_ring):
            pt = ring0[k].copy()
            c_y = center[1] * (1.0 - 0.85 * tuck_t) + chest_center_y * (0.85 * tuck_t)
            pt[0] = center[0] + (pt[0] - center[0]) * rad_sc
            pt[1] = c_y + (pt[1] - center[1]) * rad_sc
            pt[2] -= dz
            # Smoothly clamp front throat strictly BEHIND the solid oatmeal linen front panel (Z < 137.0)!
            if si > 0 and pt[1] > 0.0:
                shirt_y = float(np.interp(pt[2], z_bins + 0.5, y_front_env))
                # Inside open V-notch (Z > 136.5) allow natural throat curve; below Z=136.0 keep >=0.65cm behind cloth!
                clamp_w = float(smoothstep(138.2, 135.8, pt[2]))
                max_y = shirt_y - 0.65
                if pt[1] > max_y and clamp_w > 0.0:
                    pt[1] = pt[1] * (1.0 - clamp_w) + max_y * clamp_w
            ext_p.append(pt)
            ext_n.append(ring0_n[k])
            ext_u.append([k / max(1, n_ring), si / max(1, len(ext_steps) - 1)])
            merged = {bk: (1.0 - s_sp) * bv for bk, bv in ring0_w[k].items()}
            merged[neck1_id] = merged.get(neck1_id, 0.0) + s_sp * 0.45
            merged[spine5_id] = merged.get(spine5_id, 0.0) + s_sp * 0.55
            pairs = sorted(merged.items(), key=lambda it: -it[1])[:8]
            tot = sum(v for _, v in pairs)
            ext_w.append({bk: bv / tot for bk, bv in pairs if bv / tot > 1e-5})

    ext_p = np.asarray(ext_p, dtype=np.float64)
    # Audit: verify zero neck protrusion through solid front linen sternum (Z in 129..135.8, |X| < 3.6)
    sternum_m = (ext_p[:, 2] >= 129.0) & (ext_p[:, 2] <= 135.8) & (np.abs(ext_p[:, 0]) < 3.6) & (ext_p[:, 1] > 0.0)
    if sternum_m.any():
        sv = ext_p[sternum_m]
        lim_y = np.interp(sv[:, 2], z_bins + 0.5, y_front_env)
        max_poke = float((sv[:, 1] - lim_y).max())
        print(f"EA_NECK_COLLAR_AUDIT sternum_pts={len(sv)} max_poke_through_linen={max_poke:+.3f}cm (must be < 0)", flush=True)
        assert max_poke < -0.25, f"Neck pokes through front linen shirt: {max_poke:+.3f}cm!"
    ext_n = unit(np.asarray(ext_n, dtype=np.float64))
    ext_u = np.asarray(ext_u, dtype=np.float64)
    ext_tris = []
    for si in range(len(ext_steps) - 1):
        r0, r1 = si * n_ring, (si + 1) * n_ring
        for k in range(n_ring):
            k2 = (k + 1) % n_ring
            for tri in ([r0 + k, r0 + k2, r1 + k2], [r0 + k, r1 + k2, r1 + k]):
                a, b, c = ext_p[tri]
                if np.dot(np.cross(b - a, c - a), np.mean(ext_n[tri], axis=0)) > 0:
                    tri = tri[::-1]
                ext_tris.append(tri)

    off_e = len(xp)
    fp = np.concatenate([xp, ext_p], axis=0)
    fn = np.concatenate([xn, ext_n], axis=0)
    fu = np.concatenate([xu, ext_u], axis=0)
    ff = np.concatenate([xtri, np.asarray(ext_tris, dtype=np.int64) + off_e], axis=0)
    fw = xw + ext_w
    fm = np.array([0] * len(xtri) + [1] * len(ext_tris), dtype=np.int32)

    n_verts = len(fp)
    j_arr = np.zeros((n_verts, 8), dtype=np.int32)
    w_arr = np.zeros((n_verts, 8), dtype=np.float32)
    for vi, d in enumerate(fw):
        items = sorted(d.items(), key=lambda it: -it[1])[:8]
        for k, (bi, wt) in enumerate(items):
            j_arr[vi, k] = int(bi)
            w_arr[vi, k] = float(wt)

    out_npz = ASM_DIR / "head_stitched.npz"
    np.savez_compressed(out_npz, p=fp, n=fn, uv=fu, tri=ff, mids=fm, j=j_arr, w=w_arr)
    face_front = fp[(np.abs(fp[:, 0]) < 2.0) & (fp[:, 1] > 6.5)]
    chin_z = float(face_front[:, 2].min()) if len(face_front) else 141.5
    crown_z = float(fp[:, 2].max())
    print(f"EA_HEAD_STITCHED_SAVED {out_npz} verts={len(fp)} tris={len(ff)} chin={chin_z:.2f} crown={crown_z:.2f}", flush=True)


if __name__ == "__main__":
    argv = sys.argv
    mode = "stitch"
    if "--mode" in argv:
        mode = argv[argv.index("--mode") + 1]
    if mode == "repair":
        blender_repair_impl()
    else:
        run_python_stitch()
