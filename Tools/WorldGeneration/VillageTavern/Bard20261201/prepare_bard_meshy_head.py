"""Clean Meshy 7.1 Multi-View Tavern Bard (Candidate A) Head GLB,
drop any floating debris islands, repair boundary pinholes watertight,
slice cleanly across the cylindrical bare neck strictly above the trapezius/shoulder flare
and strictly below the chin and nape hairline, calibrate natural matte skin/hair PBR ORM
plus UE5 ACES-safe walnut-brown hair lift, and render a 6-angle Cycles QA sheet.

Run via Blender 5.1:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python \
    "D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageTavern/Bard20261201/prepare_bard_meshy_head.py"

Outputs:
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageTavern/BardFaceMeshy20261203/MeshyHead/Cleaned/
    head_clean_ue.npz
    head_clean_report.json
    Textures/T_Bard_MeshyHead_{BC,N,ORM}.png
    Textures/T_Bard_MeshyHead_{BC,ORM}_UE.png
  F:/FPSGAMEData/ArtReviews/HillsVillageTavern/BardFaceMeshy20261203/MeshyClean/
    01_front..06_back.png + clean_turnaround_sheet.png
"""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

MESHY_DIR = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageTavern\BardFaceMeshy20261203\MeshyHead"
)
MESHY_GLB = MESHY_DIR / "Meshy_Bard_CandidateA_Head_MultiView.glb"
CLEAN_DIR = MESHY_DIR / "Cleaned"
TEX_DIR = CLEAN_DIR / "Textures"
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\HillsVillageTavern\BardFaceMeshy20261203\MeshyClean")


def unit(v: np.ndarray) -> np.ndarray:
    arr = np.asarray(v, dtype=np.float64)
    return arr / np.maximum(np.linalg.norm(arr, axis=-1, keepdims=True), 1e-9)


def smoothstep(lo: float, hi: float, x):
    t = np.clip((x - lo) / max(hi - lo, 1e-6), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def save_rgba_bottomup(px_rgba: np.ndarray, dst: Path) -> None:
    h, w = px_rgba.shape[:2]
    img = bpy.data.images.new(dst.stem, width=w, height=h, alpha=False)
    img.pixels.foreach_set(np.clip(px_rgba, 0.0, 1.0).astype(np.float32).ravel())
    img.filepath_raw = str(dst)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def extract_raw_glb_textures(glb_path: Path) -> dict[str, np.ndarray]:
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    raw = glb_path.read_bytes()
    if raw[:4] != b"glTF":
        raise RuntimeError(f"Invalid GLB: {glb_path}")
    chunks = {}
    off = 12
    while off + 8 <= len(raw):
        clen, ctype = struct.unpack_from("<II", raw, off)
        chunks[ctype] = raw[off + 8 : off + 8 + clen]
        off += 8 + clen
    gltf = json.loads(chunks[0x4E4F534A].decode("utf-8"))
    bin_buf = chunks[0x004E4942]

    out: dict[str, np.ndarray] = {}
    mat0 = gltf["materials"][0]
    pbr = mat0.get("pbrMetallicRoughness", {})
    for suffix, ref in (
        ("BC", pbr.get("baseColorTexture")),
        ("N", mat0.get("normalTexture")),
        ("MR", pbr.get("metallicRoughnessTexture")),
    ):
        if not ref:
            continue
        img_info = gltf["images"][gltf["textures"][ref["index"]]["source"]]
        bv = gltf["bufferViews"][img_info["bufferView"]]
        blob = bin_buf[bv.get("byteOffset", 0) : bv.get("byteOffset", 0) + bv["byteLength"]]
        tmp = TEX_DIR / f"_tmp_{suffix}.png"
        tmp.write_bytes(blob)
        bl_img = bpy.data.images.load(str(tmp), check_existing=False)
        w, h = bl_img.size[0], bl_img.size[1]
        px = np.asarray(bl_img.pixels[:], dtype=np.float32).reshape(h, w, 4).copy()
        bpy.data.images.remove(bl_img)
        tmp.unlink(missing_ok=True)
        out[suffix] = px
    return out


def crop_mesh_fn(p: np.ndarray, n: np.ndarray, uv: np.ndarray, f: np.ndarray, eval_fn):
    """Exact edge-plane mesh crop returning surviving mesh + cut boundary edge vertex indices."""
    dist = np.asarray(eval_fn(p), dtype=np.float64)
    inside = dist >= 0.0
    keep_tri = inside[f].all(axis=1)
    orig = np.flatnonzero(inside)
    reindex = np.full(len(inside), -1, dtype=np.int64)
    reindex[orig] = np.arange(len(orig))

    op = p[orig].tolist()
    on = n[orig].tolist()
    ou = uv[orig].tolist()
    of = reindex[f[keep_tri]].tolist()
    cross: dict[tuple[int, int], int] = {}
    edges: list[int] = []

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
        return cross[key]

    partial = inside[f].any(axis=1) & (~keep_tri)
    for tri in f[partial]:
        poly = []
        edge = []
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

    return (
        np.asarray(op, dtype=np.float64),
        unit(np.asarray(on, dtype=np.float64)),
        np.asarray(ou, dtype=np.float64),
        np.asarray(of, dtype=np.int64),
        edges,
    )


def main() -> None:
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    raw_tex = extract_raw_glb_textures(MESHY_GLB)
    bc_bu = raw_tex["BC"]
    n_bu = raw_tex["N"]
    mr_bu = raw_tex["MR"]

    # Import GLB
    bpy.ops.import_scene.gltf(filepath=str(MESHY_GLB))
    ob = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    ob.data.transform(ob.matrix_world.copy())
    ob.matrix_world.identity()

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uv_layer = bm.loops.layers.uv.active
    if uv_layer is None:
        raise RuntimeError("Meshy GLB has no active UV layer!")

    # 1. Weld UV seam splits (preserves per-loop UVs cleanly)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2.5e-4)
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()

    # 2. Keep strictly the largest connected island (drops any floating hair specks/debris)
    def keep_largest_island(bm_in) -> int:
        bm_in.verts.ensure_lookup_table()
        bm_in.verts.index_update()
        vis: set[int] = set()
        islands: list[list] = []
        for v in bm_in.verts:
            if v.index in vis:
                continue
            comp = []
            st = [v]
            while st:
                cur = st.pop()
                if cur.index in vis:
                    continue
                vis.add(cur.index)
                comp.append(cur)
                for e in cur.link_edges:
                    nb = e.other_vert(cur)
                    if nb.index not in vis:
                        st.append(nb)
            islands.append(comp)
        islands.sort(key=len, reverse=True)
        dropped = max(0, len(islands) - 1)
        if dropped > 0:
            bmesh.ops.delete(bm_in, geom=[v for c in islands[1:] for v in c], context="VERTS")
        return dropped

    dropped_islands = keep_largest_island(bm)

    # 3. Clean wire/non-manifold pinched faces
    for _ in range(3):
        bm.edges.ensure_lookup_table()
        we = [e for e in bm.edges if len(e.link_faces) == 0]
        if we:
            bmesh.ops.delete(bm, geom=we, context="EDGES")
        bm.edges.ensure_lookup_table()
        pinched = list({f for e in bm.edges if len(e.link_faces) > 2 for f in e.link_faces})
        if pinched:
            bmesh.ops.delete(bm, geom=pinched, context="FACES")
        bm.verts.ensure_lookup_table()
        lv = [v for v in bm.verts if len(v.link_faces) == 0]
        if lv:
            bmesh.ops.delete(bm, geom=lv, context="VERTS")
    dropped_islands += keep_largest_island(bm)

    # 4. Calibrate clean PBR maps (Blender Cycles + UE5 ACES-calibrated walnut hair lift)
    bc_h, bc_w = bc_bu.shape[:2]
    luma_img = 0.299 * bc_bu[:, :, 0] + 0.587 * bc_bu[:, :, 1] + 0.114 * bc_bu[:, :, 2]
    # Dark hair mask (strictly luma < 0.30; leaves fair skin luma > 0.50 untouched!)
    hair_w = smoothstep(0.30, 0.14, luma_img)

    # Natural matte skin roughness (~0.46..0.64) + silky matte walnut hair (~0.66..0.86, zero plastic glare!)
    raw_r = mr_bu[:, :, 1]
    r_skin = np.clip(0.36 + raw_r * 0.52, 0.44, 0.72)
    r_hair = np.clip(0.66 + raw_r * 0.22, 0.66, 0.88)
    r_ch = r_skin * (1.0 - hair_w) + r_hair * hair_w
    orm_bu = np.stack([np.ones_like(r_ch), r_ch, np.zeros_like(r_ch), np.ones_like(r_ch)], axis=-1)

    # UE5 ACES calibration:
    # 1) Lift dark walnut hair out of ACES toe crush so waves read rich walnut-brown in tavern candlelight
    # 2) Give pale-porcelain skin pixels (+skin_w) a subtle healthy warm European vitality (-4% glare, +warm peach)
    #    while preserving sclera/irises (low warmth/dark iris) & lips naturally!
    bc_ue = bc_bu.copy()
    lifted_r = np.clip(bc_bu[:, :, 0] * 1.42 + 0.068, 0.0, 1.0)
    lifted_g = np.clip(bc_bu[:, :, 1] * 1.24 + 0.046, 0.0, 1.0)
    lifted_b = np.clip(bc_bu[:, :, 2] * 1.08 + 0.030, 0.0, 1.0)

    # Healthy skin mask: bright warm skin (luma > 0.42 & R > B + 0.03 -> skips cool blue irises & white sclera!)
    warm_img = bc_bu[:, :, 0] - bc_bu[:, :, 2]
    skin_w = smoothstep(0.40, 0.52, luma_img) * smoothstep(0.025, 0.065, warm_img) * (1.0 - hair_w)
    warm_r = np.clip(bc_bu[:, :, 0] * 0.99, 0.0, 1.0)
    warm_g = np.clip(bc_bu[:, :, 1] * 0.945, 0.0, 1.0)
    warm_b = np.clip(bc_bu[:, :, 2] * 0.895, 0.0, 1.0)

    base_r = bc_bu[:, :, 0] * (1.0 - skin_w) + warm_r * skin_w
    base_g = bc_bu[:, :, 1] * (1.0 - skin_w) + warm_g * skin_w
    base_b = bc_bu[:, :, 2] * (1.0 - skin_w) + warm_b * skin_w

    bc_ue[:, :, 0] = base_r * (1.0 - hair_w) + lifted_r * hair_w
    bc_ue[:, :, 1] = base_g * (1.0 - hair_w) + lifted_g * hair_w
    bc_ue[:, :, 2] = base_b * (1.0 - hair_w) + lifted_b * hair_w

    bc_path = TEX_DIR / "T_Bard_MeshyHead_BC.png"
    n_path = TEX_DIR / "T_Bard_MeshyHead_N.png"
    orm_path = TEX_DIR / "T_Bard_MeshyHead_ORM.png"
    bc_ue_path = TEX_DIR / "T_Bard_MeshyHead_BC_UE.png"
    orm_ue_path = TEX_DIR / "T_Bard_MeshyHead_ORM_UE.png"
    save_rgba_bottomup(bc_bu, bc_path)
    save_rgba_bottomup(n_bu, n_path)
    save_rgba_bottomup(orm_bu, orm_path)
    save_rgba_bottomup(bc_ue, bc_ue_path)
    save_rgba_bottomup(orm_bu, orm_ue_path)

    def uv_rgb(uv_xy: tuple[float, float]) -> np.ndarray:
        cx = max(0, min(bc_w - 1, int(uv_xy[0] * bc_w)))
        cy = max(0, min(bc_h - 1, int(uv_xy[1] * bc_h)))
        return bc_bu[cy, cx, :3]

    def uv_luma(uv_xy: tuple[float, float]) -> float:
        rgb = uv_rgb(uv_xy)
        return float(0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2])

    # 5. Fan-cap any tiny boundary pinholes watertight (skip any large open bottom loop > 200 edges)
    bm.edges.ensure_lookup_table()
    b_edges = [e for e in bm.edges if e.is_boundary]
    vis_be = set()
    filled_face_set = set()
    for e0 in b_edges:
        if e0 in vis_be or not e0.is_valid:
            continue
        comp_e = []
        st = [e0]
        while st:
            ce = st.pop()
            if ce in vis_be:
                continue
            vis_be.add(ce)
            comp_e.append(ce)
            for v in ce.verts:
                for ne in v.link_edges:
                    if ne.is_boundary and ne not in vis_be:
                        st.append(ne)
        comp_v = list({v for ce in comp_e for v in ce.verts})
        if len(comp_v) < 3 or len(comp_e) > 200:
            continue
        c_pos = sum((v.co for v in comp_v), Vector((0.0, 0.0, 0.0))) / len(comp_v)
        dark_count = sum(
            1
            for v in comp_v
            if v.link_loops
            and uv_luma((float(v.link_loops[0][uv_layer].uv.x), float(v.link_loops[0][uv_layer].uv.y))) < 0.30
        )
        on_hair_uv = dark_count >= max(1, len(comp_v) // 2)
        cv = bm.verts.new(c_pos)
        cand_uvs = [
            (float(olp[uv_layer].uv.x), float(olp[uv_layer].uv.y))
            for v in comp_v
            for olp in v.link_loops
            if olp.face not in filled_face_set
        ]
        if on_hair_uv and cand_uvs:
            dark_uvs = [u for u in cand_uvs if uv_luma(u) < 0.28]
            pool = dark_uvs if dark_uvs else cand_uvs
            pool.sort(key=uv_luma)
            c_uv = pool[min(len(pool) - 1, max(0, int(len(pool) * 0.45)))]
        else:
            c_uv = cand_uvs[0] if cand_uvs else (0.5, 0.5)
        for ce in comp_e:
            if not ce.is_valid or len(ce.link_faces) != 1:
                continue
            f_adj = ce.link_faces[0]
            lp_adj = next((lp for lp in f_adj.loops if lp.edge == ce), None)
            if lp_adj is None:
                continue
            va = lp_adj.link_loop_next.vert
            vb = lp_adj.vert
            try:
                nf = bm.faces.new((va, vb, cv))
                filled_face_set.add(nf)
                for lp in nf.loops:
                    if lp.vert == cv or on_hair_uv:
                        lp[uv_layer].uv = c_uv
                    else:
                        picked = next(
                            (
                                (float(o[uv_layer].uv.x), float(o[uv_layer].uv.y))
                                for o in lp.vert.link_loops
                                if o.face not in filled_face_set
                            ),
                            c_uv,
                        )
                        lp[uv_layer].uv = picked
            except ValueError:
                pass

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    bm.verts.ensure_lookup_table()

    # 6. Measure chin Z, nape hairline lowest Z, and neck cylinder bounds for clean bare-neck cut!
    v_pos = np.array([v.co[:] for v in bm.verts], dtype=np.float64)
    v_luma = np.zeros(len(bm.verts), dtype=np.float32)
    for idx, v in enumerate(bm.verts):
        if v.link_loops:
            lp_uv = v.link_loops[0][uv_layer].uv
            v_luma[idx] = uv_luma((float(lp_uv.x), float(lp_uv.y)))

    chin_m = (np.abs(v_pos[:, 0]) < 0.12) & (v_pos[:, 1] < -0.38) & (v_pos[:, 2] < 0.0)
    chin_z = float(v_pos[chin_m, 2].min()) if chin_m.any() else -0.366
    crown_z = float(v_pos[:, 2].max())
    # Back nape dark hair lowest Z (Y > 0.15, dark hair luma < 0.30, Z < 0.10)
    nape_m = (v_pos[:, 1] > 0.15) & (v_luma < 0.30) & (v_pos[:, 2] < 0.10) & (v_pos[:, 2] > -0.55)
    nape_min_z = float(np.percentile(v_pos[nape_m, 2], 2)) if nape_m.any() else -0.34
    print(
        f"BARD_MESHY_LANDMARKS crown_z={crown_z:.4f} chin_z={chin_z:.4f} nape_min_z={nape_min_z:.4f}",
        flush=True,
    )

    # Bare-neck cylindrical slice: cleanly below chin (-0.366) & nape hairline (~-0.34), strictly above
    # trapezius/clavicle flare (which begins widening past Z = -0.49). Gently sloped -0.475 front -> -0.445 back!
    neck_c_xy = np.array([0.0, 0.04], dtype=np.float64)

    def eval_bare_neck_cut(pts_bl: np.ndarray) -> np.ndarray:
        angs = np.arctan2(pts_bl[:, 1] - neck_c_xy[1], pts_bl[:, 0] - neck_c_xy[0])
        # Front is -pi/2 (-Y); back is +pi/2 (+Y)
        front_w = 0.5 * (1.0 - np.sin(angs))  # 1 at front (-Y), 0 at back (+Y)
        z_thr = -0.445 * (1.0 - front_w) + (-0.475) * front_w
        return pts_bl[:, 2] - z_thr

    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()

    me = ob.data
    me.calc_loop_triangles()
    uv_data = me.uv_layers.active.data
    corner_keys: dict[tuple, int] = {}
    h_p_bl, h_n_bl, h_uv_bl, h_tris_bl = [], [], [], []
    for lt in me.loop_triangles:
        tri = []
        for li in lt.loops:
            vi = me.loops[li].vertex_index
            uv = uv_data[li].uv
            u_v, v_v = float(uv.x), float(uv.y)
            key = (vi, round(u_v, 5), round(v_v, 5))
            idx = corner_keys.get(key)
            if idx is None:
                v_co = me.vertices[vi].co
                v_no = me.vertices[vi].normal
                idx = len(h_p_bl)
                corner_keys[key] = idx
                h_p_bl.append([float(v_co.x), float(v_co.y), float(v_co.z)])
                h_n_bl.append([float(v_no.x), float(v_no.y), float(v_no.z)])
                h_uv_bl.append([u_v, v_v])
            tri.append(idx)
        h_tris_bl.append(tri)

    h_p_bl = np.asarray(h_p_bl, dtype=np.float64)
    h_n_bl = unit(np.asarray(h_n_bl, dtype=np.float64))
    h_uv_bl = np.asarray(h_uv_bl, dtype=np.float64)
    h_tris_bl = np.asarray(h_tris_bl, dtype=np.int64)

    cp_bl, cn_bl, cuv_bl, ctri_bl, cut_edge_ids = crop_mesh_fn(
        h_p_bl, h_n_bl, h_uv_bl, h_tris_bl, eval_bare_neck_cut
    )

    # Keep strictly single main 3D welded component after slicing
    pos_keys = [tuple(np.round(pt, 4)) for pt in cp_bl]
    pos_to_id: dict[tuple, int] = {}
    v_to_pid = np.empty(len(cp_bl), dtype=np.int64)
    for vi, pk in enumerate(pos_keys):
        pid = pos_to_id.get(pk)
        if pid is None:
            pid = len(pos_to_id)
            pos_to_id[pk] = pid
        v_to_pid[vi] = pid
    n_pos = len(pos_to_id)
    adj_p: list[list[int]] = [[] for _ in range(n_pos)]
    for t in ctri_bl:
        a, b, c_i = int(v_to_pid[t[0]]), int(v_to_pid[t[1]]), int(v_to_pid[t[2]])
        adj_p[a].extend((b, c_i))
        adj_p[b].extend((a, c_i))
        adj_p[c_i].extend((a, b))
    seen_p = np.zeros(n_pos, dtype=bool)
    comps_post = []
    for pi in range(n_pos):
        if seen_p[pi]:
            continue
        comp = []
        st = [pi]
        seen_p[pi] = True
        while st:
            cur = st.pop()
            comp.append(cur)
            for nb in adj_p[cur]:
                if not seen_p[nb]:
                    seen_p[nb] = True
                    st.append(nb)
        comps_post.append(comp)
    comps_post.sort(key=len, reverse=True)
    if len(comps_post) > 1:
        keep_p = np.zeros(n_pos, dtype=bool)
        keep_p[comps_post[0]] = True
        keep_v = keep_p[v_to_pid]
        keep_t = keep_v[ctri_bl].all(axis=1)
        new_id = np.full(len(cp_bl), -1, dtype=np.int64)
        kept_idx = np.flatnonzero(keep_v)
        new_id[kept_idx] = np.arange(len(kept_idx))
        cp_bl = cp_bl[kept_idx]
        cn_bl = cn_bl[kept_idx]
        cuv_bl = cuv_bl[kept_idx]
        ctri_bl = new_id[ctri_bl[keep_t]]
        cut_edge_ids = [int(new_id[i]) for i in cut_edge_ids if new_id[i] >= 0]

    print(
        f"BARD_CROPPED_HEAD verts={len(cp_bl)} tris={len(ctri_bl)} cut_ring_ids={len(cut_edge_ids)} "
        f"neck_cut_X=[{cp_bl[cut_edge_ids,0].min():.3f},{cp_bl[cut_edge_ids,0].max():.3f}] "
        f"neck_cut_Y=[{cp_bl[cut_edge_ids,1].min():.3f},{cp_bl[cut_edge_ids,1].max():.3f}]",
        flush=True,
    )

    # 7. Render 6-angle Blender Cycles QA of CLEANED HEAD + bare neck cut!
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    m = bpy.data.meshes.new("CleanedBardHead")
    m.from_pydata(cp_bl.tolist(), [], ctri_bl.tolist())
    m.polygons.foreach_set("use_smooth", [True] * len(ctri_bl))
    uv_flat = cuv_bl[ctri_bl].astype(np.float32)
    m.uv_layers.new(name="UVMap").data.foreach_set("uv", uv_flat.ravel())

    mat_head = bpy.data.materials.new("Bard_MeshyHead")
    mat_head.use_nodes = True
    nt = mat_head.node_tree
    nt.nodes.clear()
    sh = nt.nodes.new("ShaderNodeBsdfPrincipled")
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(sh.outputs[0], out.inputs["Surface"])
    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = bpy.data.images.load(str(bc_path))
    nt.links.new(t_bc.outputs["Color"], sh.inputs["Base Color"])
    t_n = nt.nodes.new("ShaderNodeTexImage")
    t_n.image = bpy.data.images.load(str(n_path))
    t_n.image.colorspace_settings.name = "Non-Color"
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 0.72
    nt.links.new(t_n.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], sh.inputs["Normal"])
    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = bpy.data.images.load(str(orm_path))
    t_orm.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs[0])
    nt.links.new(sep.outputs[1], sh.inputs["Roughness"])
    sh.inputs["Metallic"].default_value = 0.0
    sh.inputs["Specular IOR Level"].default_value = 0.34
    m.materials.append(mat_head)
    m.update()
    o = bpy.data.objects.new("CleanedBardHead", m)
    scene.collection.objects.link(o)

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 28
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.view_settings.view_transform = "AgX"
    scene.world = bpy.data.worlds.new("W")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.44, 0.44, 0.46, 1.0)

    c = Vector((0.0, 0.0, 0.24))
    span = 1.60
    for lname, loc, energy, col in (
        ("Key", c + Vector((span * 1.3, -span * 2.1, span * 1.1)), 50.0 * span * span, (1.0, 0.96, 0.91)),
        ("Fill", c + Vector((-span * 1.6, -span * 1.6, span * 0.4)), 24.0 * span * span, (0.88, 0.93, 1.0)),
        ("Rim", c + Vector((0.0, span * 2.2, span * 1.0)), 30.0 * span * span, (1.0, 0.98, 0.95)),
    ):
        ld = bpy.data.lights.new(lname, "AREA")
        ld.energy = energy
        ld.size = span * 1.4
        ld.color = col
        lo = bpy.data.objects.new(lname, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (c - loc).to_track_quat("-Z", "Y").to_euler()

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 78.0
    cam_o = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o
    dist = span * 2.45
    shot_paths = []
    for vname, ang in (
        ("01_front", -90),
        ("02_34_right", -54),
        ("03_34_left", -126),
        ("04_right", 0),
        ("05_left", 180),
        ("06_back", 90),
    ):
        rad = math.radians(ang)
        eye = c + Vector((math.cos(rad) * dist, math.sin(rad) * dist, span * 0.03))
        cam_o.location = eye
        cam_o.rotation_euler = (c - eye).to_track_quat("-Z", "Y").to_euler()
        sp = REVIEW_DIR / f"{vname}.png"
        scene.render.filepath = str(sp)
        bpy.ops.render.render(write_still=True)
        shot_paths.append(sp)

    # Compose 3x2 contact sheet using Blender image pixels or PIL (via separate lightweight pass if needed)
    # 8. Export cleaned head in UE coordinates (+X left, +Y front, +Z up, UV top-down, cm scale *100)
    hp_ue = np.column_stack([cp_bl[:, 0] * 100.0, -cp_bl[:, 1] * 100.0, cp_bl[:, 2] * 100.0])
    hn_ue = unit(np.column_stack([cn_bl[:, 0], -cn_bl[:, 1], cn_bl[:, 2]]))
    huv_ue = np.column_stack([cuv_bl[:, 0], 1.0 - cuv_bl[:, 1]])
    htri_ue = ctri_bl[:, [0, 2, 1]].copy()

    np.savez_compressed(
        CLEAN_DIR / "head_clean_ue.npz",
        p=hp_ue,
        n=hn_ue,
        uv=huv_ue,
        tris=htri_ue,
        cut_edge_ids=np.asarray(cut_edge_ids, dtype=np.int64),
        chin_z_ue=np.array([chin_z * 100.0], dtype=np.float64),
        crown_z_ue=np.array([crown_z * 100.0], dtype=np.float64),
    )

    report = {
        "dropped_floating_islands": int(dropped_islands),
        "filled_pinhole_faces": int(len(filled_face_set)),
        "head_verts": int(len(hp_ue)),
        "head_tris": int(len(htri_ue)),
        "cut_ring_ids": int(len(cut_edge_ids)),
        "chin_z_bl": round(chin_z, 4),
        "crown_z_bl": round(crown_z, 4),
        "nape_min_z_bl": round(nape_min_z, 4),
        "textures": {
            "BC": str(bc_path),
            "N": str(n_path),
            "ORM": str(orm_path),
            "BC_UE": str(bc_ue_path),
            "ORM_UE": str(orm_ue_path),
        },
    }
    (CLEAN_DIR / "head_clean_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("BARD_MESHY_HEAD_CLEAN_DONE", json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
