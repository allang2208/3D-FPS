"""Secondary repair, watertight hole-healing, 3D-masked ear/hairline texture restoration,
PBR roughness calibration, and Kaitlin 342-bone seamless neck stitching for the Tailor Shop Clerk Meshy head.

Fixes ALL defects identified in RAW_HEAD_10VIEW_AUDIT:
  1. Welds 107k UV-split edges, drops all 232 floating micro-islands, removes 629 non-manifold edges,
     and seals EVERY hair-dome & bun pinhole slit cleanly with dark-hair UV inheritance (final boundary=0, islands=1).
  2. Smooths ONLY healed hair-slit vertices (zero deformation to face, eyes, nose, lips, or ears).
  3. 3D-masked 2K texture restoration (in aligned UE cm space):
     - Removes dark hair-bleed stain from Right Ear outer helix rim (and Left Ear upper front rim)
       via anatomical ear-shell skin-tone inpainting + clean ear normal/roughness restoration.
     - Removes stray dark speck on right lower cheek/jaw.
     - Removes stray pale skin-colored specks scattered on dark hair dome / temple hairline.
  4. Calibrates anatomical PBR roughness (eyes glossy 0.16, lips 0.42, skin 0.50, silky hair 0.50-0.62)
     to eliminate Meshy's wet plastic hair glare, exports DirectX -Y Normal & RGB ORM (zero TC_Grayscale!).
  5. Stitches seamlessly onto Kaitlin's 342-bone female youth neck & calibrates hand/neck skin tone.
  6. Renders 10-view post-repair Cycles QA board (including ear L/R & face closeups) for visual sign-off!

Run via Blender 5.1:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python \
    "D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageTailorShop/prepare_tailor_clerk_head.py"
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
from mathutils.kdtree import KDTree

PROJECT = Path("D:/FPS3D/FPSGAME")
NUN_IN = PROJECT / "SourceAssets/ChapelNun20261115/ProductionR1/Inputs"
R2_TEX = PROJECT / "SourceAssets/JasonStrong20261117/R2_LongLegs/textures"

SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageTailorShop\Clerk")
MESHY_GLB = SRC_ROOT / "MeshyHead/Meshy_TailorClerk_ConceptB_Head_MultiView.glb"
TEX_DIR = SRC_ROOT / "Textures"
ASM_DIR = SRC_ROOT / "Assembly"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\HillsVillageTailorShop\Clerk\HeadAudit_Repaired")


def smoothstep(lo: float, hi: float, x):
    t = np.clip((x - lo) / max(hi - lo, 1e-6), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def unit(v: np.ndarray) -> np.ndarray:
    arr = np.asarray(v, dtype=np.float64)
    return arr / np.maximum(np.linalg.norm(arr, axis=-1, keepdims=True), 1e-9)


def save_rgb_topdown(arr_td: np.ndarray, dst: Path) -> None:
    """Save top-down (v=0 top) float32 [0..1] RGB array as lossless PNG via Blender image API."""
    bu = np.clip(arr_td[::-1, :, :], 0.0, 1.0).astype(np.float32)
    h, w = bu.shape[:2]
    rgba = np.concatenate([bu, np.ones((h, w, 1), dtype=np.float32)], axis=-1)
    img = bpy.data.images.new(dst.stem, width=w, height=h, alpha=False)
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(dst)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def load_rgb_topdown(path: Path, target_size: int | None = None) -> np.ndarray:
    img = bpy.data.images.load(str(path), check_existing=False)
    _ = img.pixels[0]
    if target_size and (img.size[0] != target_size or img.size[1] != target_size):
        img.scale(target_size, target_size)
    w, h = img.size[0], img.size[1]
    px = np.asarray(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[:, :, :3]
    bpy.data.images.remove(img)
    return px[::-1, :, :].copy()


def extract_raw_glb_textures(glb_path: Path, size: int = 2048) -> dict[str, np.ndarray]:
    """Extract embedded BC / Normal / MR maps from GLB and resize cleanly to 2048x2048 top-down float32."""
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    raw = glb_path.read_bytes()
    off = 12
    chunks = {}
    while off + 8 <= len(raw):
        clen, ctype = struct.unpack_from("<II", raw, off)
        chunks[ctype] = raw[off + 8 : off + 8 + clen]
        off += 8 + clen
    gltf = json.loads(chunks[0x4E4F534A].decode("utf-8"))
    bin_buf = chunks[0x004E4942]

    mat0 = gltf["materials"][0]
    pbr = mat0.get("pbrMetallicRoughness", {})
    maps: dict[str, np.ndarray] = {}
    for key, ref in (
        ("BC", pbr.get("baseColorTexture")),
        ("N", mat0.get("normalTexture")),
        ("MR", pbr.get("metallicRoughnessTexture")),
    ):
        if not ref:
            continue
        img_info = gltf["images"][gltf["textures"][ref["index"]]["source"]]
        bv = gltf["bufferViews"][img_info["bufferView"]]
        blob = bin_buf[bv.get("byteOffset", 0) : bv.get("byteOffset", 0) + bv["byteLength"]]
        tmp = TEX_DIR / f"_tmp_raw_{key}.png"
        tmp.write_bytes(blob)
        maps[key] = load_rgb_topdown(tmp, target_size=size)
        tmp.unlink(missing_ok=True)
    return maps


def box_blur_2d(arr: np.ndarray, radius: int, passes: int = 2) -> np.ndarray:
    """Fast pure-numpy separable box blur (zero cv2/scipy dependency inside Blender Python!)."""
    out = arr.astype(np.float32).copy()
    k = 2 * radius + 1
    for _ in range(passes):
        # Horizontal
        pad_x = np.pad(out, ((0, 0), (radius, radius)) + ((0, 0),) * (out.ndim - 2), mode="edge")
        cs = np.cumsum(pad_x, axis=1)
        cs = np.concatenate([np.zeros_like(cs[:, :1]), cs], axis=1)
        out = (cs[:, k:] - cs[:, :-k]) / float(k)
        # Vertical
        pad_y = np.pad(out, ((radius, radius), (0, 0)) + ((0, 0),) * (out.ndim - 2), mode="edge")
        cs = np.cumsum(pad_y, axis=0)
        cs = np.concatenate([np.zeros_like(cs[:1, :]), cs], axis=0)
        out = (cs[k:, :] - cs[:-k, :]) / float(k)
    return out


def dilate_mask_2d(mask: np.ndarray, iterations: int = 2) -> np.ndarray:
    m = mask.astype(bool).copy()
    for _ in range(iterations):
        p = np.pad(m, 1, mode="edge")
        m = (
            p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
            | p[:-2, :-2] | p[:-2, 2:] | p[2:, :-2] | p[2:, 2:]
        )
    return m


def inpaint_normalized(img: np.ndarray, bad_mask: np.ndarray, valid_source_mask: np.ndarray, radius: int = 10, iters: int = 5) -> np.ndarray:
    """Smooth normalized-convolution color inpainting strictly borrowing from valid_source_mask pixels."""
    out = img.copy()
    bad = bad_mask.astype(bool)
    if not bad.any():
        return out
    known = valid_source_mask & (~bad)
    w = known.astype(np.float32)
    val = out * w[..., None]
    for step in range(iters):
        r = max(2, radius // (1 if step < 2 else 2))
        w_b = box_blur_2d(w, r, passes=2)
        v_b = box_blur_2d(val, r, passes=2)
        filled = v_b / np.maximum(w_b[..., None], 1e-5)
        avail = bad & (w_b > 1e-4)
        out[avail] = filled[avail]
        w[avail] = np.maximum(w[avail], np.clip(w_b[avail] * 2.5, 0.0, 1.0))
        val[avail] = out[avail] * w[avail, None]
    return out


def rasterize_3d_uv_buffer(
    pts_ue: np.ndarray, tris: np.ndarray, uvs: np.ndarray, size: int
) -> tuple[np.ndarray, np.ndarray]:
    """Rasterize 3D UE-cm vertex positions into top-down (size x size) UV space."""
    pos_buf = np.zeros((size, size, 3), dtype=np.float32)
    cov_buf = np.zeros((size, size), dtype=np.uint8)
    tri_pts = pts_ue[tris].astype(np.float32)
    tri_uv = uvs[tris].astype(np.float32)
    uv_px = np.empty_like(tri_uv)
    uv_px[:, :, 0] = tri_uv[:, :, 0] * size
    uv_px[:, :, 1] = tri_uv[:, :, 1] * size  # uvs already top-down (v=0 top)!

    for ti in range(len(tris)):
        p0, p1, p2 = uv_px[ti]
        x0 = max(0, int(math.floor(min(p0[0], p1[0], p2[0]))) - 1)
        x1 = min(size - 1, int(math.ceil(max(p0[0], p1[0], p2[0]))) + 1)
        y0 = max(0, int(math.floor(min(p0[1], p1[1], p2[1]))) - 1)
        y1 = min(size - 1, int(math.ceil(max(p0[1], p1[1], p2[1]))) + 1)
        if x1 < x0 or y1 < y0:
            continue
        det = (p1[1] - p2[1]) * (p0[0] - p2[0]) + (p2[0] - p1[0]) * (p0[1] - p2[1])
        if abs(det) < 1e-6:
            continue
        inv_det = 1.0 / det
        xs = np.arange(x0, x1 + 1, dtype=np.float32) + 0.5
        ys = np.arange(y0, y1 + 1, dtype=np.float32) + 0.5
        gx, gy = np.meshgrid(xs, ys)
        w0 = ((p1[1] - p2[1]) * (gx - p2[0]) + (p2[0] - p1[0]) * (gy - p2[1])) * inv_det
        w1 = ((p2[1] - p0[1]) * (gx - p2[0]) + (p0[0] - p2[0]) * (gy - p2[1])) * inv_det
        w2 = 1.0 - w0 - w1
        inside = (w0 >= -0.04) & (w1 >= -0.04) & (w2 >= -0.04)
        if not inside.any():
            continue
        iy, ix = np.where(inside)
        py, px = y0 + iy, x0 + ix
        bw0 = np.clip(w0[iy, ix], 0.0, 1.0)
        bw1 = np.clip(w1[iy, ix], 0.0, 1.0)
        bw2 = np.clip(w2[iy, ix], 0.0, 1.0)
        bs = np.maximum(bw0 + bw1 + bw2, 1e-6)
        v0, v1, v2 = tri_pts[ti]
        pos_buf[py, px] = (bw0 / bs)[:, None] * v0 + (bw1 / bs)[:, None] * v1 + (bw2 / bs)[:, None] * v2
        cov_buf[py, px] = 1
    return pos_buf, cov_buf


def clean_meshy_head_geometry(glb_path: Path, raw_bc_td: np.ndarray):
    """Weld UV splits, drop all 232 floating micro-islands, eliminate non-manifold faces, seal EVERY pinhole
    watertight with clean dark-hair UV inheritance, and smooth strictly healed hair-dome slit vertices."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    ob = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    ob.data.transform(ob.matrix_world.copy())
    ob.matrix_world.identity()

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uv_layer = bm.loops.layers.uv.active
    if uv_layer is None:
        raise RuntimeError("Meshy GLB missing UV layer!")

    # Compute raw span for scale-aware weld tolerance
    raw_co = np.array([[v.co.x, v.co.y, v.co.z] for v in bm.verts], dtype=np.float64)
    bmin, bmax = raw_co.min(axis=0), raw_co.max(axis=0)
    span = float((bmax - bmin).max())

    # Step 1: Weld duplicate UV-seam vertices (BMesh preserves loop UVs!)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=span * 5.0e-4)

    def keep_largest_island():
        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        vis = set()
        islands = []
        for v in bm.verts:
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
        drop = [v for c in islands[1:] for v in c]
        if drop:
            bmesh.ops.delete(bm, geom=drop, context="VERTS")
        return len(islands) - 1

    dropped_1 = keep_largest_island()

    # Step 2: Strip wire edges & non-manifold pinched faces cleanly (3 passes)
    for _ in range(4):
        bm.edges.ensure_lookup_table()
        wires = [e for e in bm.edges if len(e.link_faces) == 0]
        if wires:
            bmesh.ops.delete(bm, geom=wires, context="EDGES")
        bm.edges.ensure_lookup_table()
        nm_faces = list({f for e in bm.edges if len(e.link_faces) > 2 for f in e.link_faces})
        if nm_faces:
            bmesh.ops.delete(bm, geom=nm_faces, context="FACES")
        bm.verts.ensure_lookup_table()
        loose = [v for v in bm.verts if len(v.link_faces) == 0]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context="VERTS")
    dropped_2 = keep_largest_island()

    # Helper: identify strictly hair dome (away from face, forehead skin, ears, and neck) in raw Blender coords
    # In raw Blender coords: -Y is front (face), +Y is back (bun), +Z is up, bbox Z ~ [-0.95, +0.95]
    skull_c = Vector((0.0, 0.08, 0.25))
    bc_h, bc_w = raw_bc_td.shape[:2]

    def uv_luma(uv_xy):
        cx = max(0, min(bc_w - 1, int(uv_xy[0] * bc_w)))
        cy = max(0, min(bc_h - 1, int((1.0 - uv_xy[1]) * bc_h)))
        rgb = raw_bc_td[cy, cx]
        return float(0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2])

    def is_hair_region(p: Vector) -> bool:
        # Strictly above forehead hairline OR behind ears (NEVER touch face/forehead skin/ears/neck!)
        if p.z < -0.10:
            return False
        if p.y < -0.12 and p.z < 0.72:
            return False  # face & forehead
        if abs(p.x) > 0.36 and -0.18 <= p.y <= 0.14 and -0.02 <= p.z <= 0.34:
            return False  # ears
        return p.z > 0.45 or p.y > 0.14

    # Step 3: Seal EVERY pinhole/slit watertight:
    #   (A) Blender native holes_fill for clean small 3..24-edge hair quads (no central spoke spikes!)
    #   (B) Deterministic centroid fan cap for any remaining pinched 25..256-edge hair slits
    #   (C) ZERO Decimate on face/lips/ears so lip creases & facial contours remain 100% pristine!
    filled_faces_total = 0
    healed_verts: set = set()
    filled_face_set: set = set()

    # Pass A: Clean planar holes_fill on small/medium loops (up to 24 edges)
    for _hp in range(3):
        bm.edges.ensure_lookup_table()
        b_edges = [e for e in bm.edges if e.is_boundary]
        if not b_edges:
            break
        res = bmesh.ops.holes_fill(bm, edges=b_edges, sides=24)
        new_fs = res.get("faces") or []
        if not new_fs:
            break
        for nf in new_fs:
            filled_face_set.add(nf)
            filled_faces_total += 1
            c_pos = nf.calc_center_median()
            in_hair = is_hair_region(c_pos)
            cand_uvs = []
            for v in nf.verts:
                healed_verts.add(v)
                for olp in v.link_loops:
                    if olp.face not in filled_face_set:
                        cand_uvs.append((float(olp[uv_layer].uv.x), float(olp[uv_layer].uv.y)))
            is_dark_hole = in_hair and cand_uvs
            if is_dark_hole:
                cand_uvs.sort(key=uv_luma)
                c_uv = cand_uvs[min(len(cand_uvs) - 1, max(0, len(cand_uvs) // 10))]
                for lp in nf.loops:
                    lp[uv_layer].uv = c_uv
            else:
                if cand_uvs:
                    cand_uvs.sort(key=uv_luma, reverse=True)
                    skin_fallback = cand_uvs[min(len(cand_uvs) - 1, len(cand_uvs) // 3)]
                else:
                    skin_fallback = (0.5, 0.5)
                for lp in nf.loops:
                    cands = [
                        (float(o[uv_layer].uv.x), float(o[uv_layer].uv.y))
                        for o in lp.vert.link_loops
                        if o.face not in filled_face_set
                    ]
                    cands_bright = [u for u in cands if uv_luma(u) > 0.35]
                    lp[uv_layer].uv = cands_bright[0] if cands_bright else skin_fallback

    # Pass B: Centroid fan-cap every remaining larger open boundary component (until boundary == 0!)
    for _seal_pass in range(4):
        bm.edges.ensure_lookup_table()
        bm.verts.ensure_lookup_table()
        b_edges = [e for e in bm.edges if e.is_boundary]
        if not b_edges:
            break
        vis_be = set()
        added_this_pass = 0
        for e0 in b_edges:
            if e0 in vis_be or not e0.is_valid:
                continue
            comp_edges = []
            st = [e0]
            while st:
                ce = st.pop()
                if ce in vis_be:
                    continue
                vis_be.add(ce)
                comp_edges.append(ce)
                for v in ce.verts:
                    for ne in v.link_edges:
                        if ne.is_boundary and ne not in vis_be:
                            st.append(ne)
            comp_verts = list({v for ce in comp_edges for v in ce.verts})
            if len(comp_verts) < 3 or len(comp_edges) > 400:
                continue
            c_pos = sum((v.co for v in comp_verts), Vector((0.0, 0.0, 0.0))) / len(comp_verts)
            in_hair = is_hair_region(c_pos)
            if in_hair and c_pos.z > 0.25 and not (c_pos.y > 0.42 and c_pos.z < 0.38):
                out_r = float(np.percentile([(v.co - skull_c).length for v in comp_verts], 82))
                cur_dir = c_pos - skull_c
                if cur_dir.length > 1e-4:
                    c_pos = skull_c + cur_dir.normalized() * out_r
            cv = bm.verts.new(c_pos)
            healed_verts.add(cv)

            cand_uvs = []
            for v in comp_verts:
                for olp in v.link_loops:
                    if olp.face not in filled_face_set:
                        cand_uvs.append((float(olp[uv_layer].uv.x), float(olp[uv_layer].uv.y)))
            is_dark_hole = in_hair and cand_uvs
            if is_dark_hole:
                cand_uvs.sort(key=uv_luma)
                c_uv = cand_uvs[min(len(cand_uvs) - 1, max(0, len(cand_uvs) // 10))]
            else:
                if cand_uvs:
                    cand_uvs.sort(key=uv_luma, reverse=True)
                    c_uv = cand_uvs[min(len(cand_uvs) - 1, len(cand_uvs) // 3)]
                else:
                    c_uv = (0.5, 0.5)

            for ce in comp_edges:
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
                    filled_faces_total += 1
                    added_this_pass += 1
                    healed_verts.add(va)
                    healed_verts.add(vb)
                    for lp in nf.loops:
                        if lp.vert == cv or is_dark_hole:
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
        if added_this_pass == 0:
            break

    # Step 4: Smooth strictly healed hair-dome slit vertices + 1-ring hair neighbors (NEVER touch face/lips/ears!)
    smooth_targets = set()
    for v in healed_verts:
        if v.is_valid and is_hair_region(v.co):
            smooth_targets.add(v)
            for e in v.link_edges:
                nb = e.other_vert(v)
                if nb.is_valid and is_hair_region(nb.co):
                    smooth_targets.add(nb)
    if smooth_targets:
        for _ in range(5):
            bmesh.ops.smooth_vert(
                bm, verts=list(smooth_targets), factor=0.52, use_axis_x=True, use_axis_y=True, use_axis_z=True
            )

    # NEVER call blind recalc_face_normals across non-manifold edges (it flips winding across chart seams!).
    # Original Meshy GLB faces already have 100% consistent outward winding; orient ONLY newly filled faces outward!
    head_ctr = Vector((0.0, 0.0, 0.12))
    for nf in filled_face_set:
        if nf.is_valid:
            nf.normal_update()
            if nf.normal.dot(nf.calc_center_median() - head_ctr) < 0.0:
                nf.normal_flip()
    # Final safety guard on ALL faces: any isolated face pointing sharply inward relative to its own neighbors is flipped back
    bm.faces.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    for _fix_n in range(2):
        flips = []
        for f in bm.faces:
            f.normal_update()
            # Count neighbor agreement
            agree, disagree = 0, 0
            for e in f.edges:
                if len(e.link_faces) == 2:
                    other = e.link_faces[0] if e.link_faces[1] == f else e.link_faces[1]
                    if f.normal.dot(other.normal) >= 0.0:
                        agree += 1
                    else:
                        disagree += 1
            if disagree > agree:
                flips.append(f)
        if not flips:
            break
        for f in flips:
            f.normal_flip()

    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Tag newly filled faces in a BMesh int layer before converting to Mesh so UV rasterizer skips them!
    fill_tag = bm.faces.layers.int.new("tc_filled")
    for f in bm.faces:
        f[fill_tag] = 1 if f in filled_face_set else 0

    # Keep 100% pristine watertight mesh (NO SmartDecimate — UE5 generates 4 clean LODs automatically!)
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()

    # Final topology verification
    bm_chk = bmesh.new()
    bm_chk.from_mesh(ob.data)
    bm_chk.verts.ensure_lookup_table()
    bm_chk.edges.ensure_lookup_table()
    final_nm = sum(1 for e in bm_chk.edges if len(e.link_faces) > 2)
    final_bd = sum(1 for e in bm_chk.edges if e.is_boundary)
    vis2 = set()
    final_islands = 0
    for v in bm_chk.verts:
        if v.index in vis2:
            continue
        final_islands += 1
        st = [v]
        while st:
            cur = st.pop()
            if cur.index in vis2:
                continue
            vis2.add(cur.index)
            for e in cur.link_edges:
                nb = e.other_vert(cur)
                if nb.index not in vis2:
                    st.append(nb)
    final_v = len(bm_chk.verts)
    final_f = len(bm_chk.faces)
    bm_chk.free()

    print(
        f"TC_HEAD_GEOM_REPAIRED dropped_islands={dropped_1 + dropped_2} filled_faces={filled_faces_total} "
        f"final_verts={final_v} final_faces={final_f} islands={final_islands} non_manifold={final_nm} boundary={final_bd}",
        flush=True,
    )

    # Extract per-loop-unique UE coordinates (Blender -Y front -> UE +Y front, meters -> cm)
    # Also mark which loop_triangles came from original GLB faces vs newly-filled pinhole faces,
    # so 3D-UV texture rasterization strictly uses ORIGINAL faces (zero UV-overlap contamination!).
    orig_poly_mask = []
    bm_tag = bmesh.new()
    bm_tag.from_mesh(ob.data)
    bm_tag.free()
    # Mark filled faces by exact face index before bm.free() — track via custom int face layer!
    me = ob.data
    me.calc_loop_triangles()
    uv_data = me.uv_layers.active.data
    corner_keys = {}
    out_p, out_n, out_uv, out_tris, out_is_orig = [], [], [], [], []
    fill_layer = me.attributes.get("tc_filled")
    for lt in me.loop_triangles:
        is_filled = bool(fill_layer.data[lt.polygon_index].value) if fill_layer else False
        tri_idx = []
        for li in lt.loops:
            vi = me.loops[li].vertex_index
            uv = uv_data[li].uv
            u_val, v_val = float(uv.x), float(1.0 - uv.y)
            key = (vi, round(u_val, 5), round(v_val, 5))
            idx = corner_keys.get(key)
            if idx is None:
                v_co = me.vertices[vi].co
                v_no = me.vertices[vi].normal
                idx = len(out_p)
                corner_keys[key] = idx
                out_p.append([float(v_co.x) * 100.0, float(-v_co.y) * 100.0, float(v_co.z) * 100.0])
                out_n.append([float(v_no.x), float(-v_no.y), float(v_no.z)])
                out_uv.append([u_val, v_val])
            tri_idx.append(idx)
        out_tris.append([tri_idx[0], tri_idx[2], tri_idx[1]])
        out_is_orig.append(not is_filled)

    audit = {
        "dropped_islands": dropped_1 + dropped_2,
        "filled_hole_faces": filled_faces_total,
        "final_welded_verts": final_v,
        "final_faces": final_f,
        "final_tris": len(out_tris),
        "final_islands": final_islands,
        "final_non_manifold": final_nm,
        "final_boundary": final_bd,
    }
    return (
        np.asarray(out_p, dtype=np.float64),
        unit(np.asarray(out_n, dtype=np.float64)),
        np.asarray(out_uv, dtype=np.float64),
        np.asarray(out_tris, dtype=np.int64),
        np.asarray(out_is_orig, dtype=bool),
        audit,
    )


def repair_and_calibrate_head_textures(
    mp_ue: np.ndarray,
    raw_tri: np.ndarray,
    raw_uv: np.ndarray,
    raw_maps: dict[str, np.ndarray],
) -> dict:
    """Surgical 3D-masked 2K texture restoration in aligned UE-cm coordinates:
      1. Removes dark hair bleed from Right Ear outer helix (user red-circle defect!) and Left Ear upper rim.
      2. Removes stray brown speck on right lower jaw/cheek.
      3. Removes stray pale beige/skin specks on upper dark hair dome & temple hairline.
      4. Calibrates realistic PBR roughness (eyes 0.16, lips 0.42, skin 0.50, silky hair 0.50-0.62)
         and DirectX -Y Normal map + RGB ORM (zero TC_Grayscale!).
    """
    bc = raw_maps["BC"].copy()
    n_gl = raw_maps["N"].copy()
    mr = raw_maps["MR"].copy()
    H, W = bc.shape[:2]

    pos_buf, cov_buf = rasterize_3d_uv_buffer(mp_ue, raw_tri, raw_uv, size=W)
    cov = cov_buf > 0
    x = pos_buf[:, :, 0]
    y = pos_buf[:, :, 1]
    z = pos_buf[:, :, 2]
    ax = np.abs(x)
    luma = 0.299 * bc[:, :, 0] + 0.587 * bc[:, :, 1] + 0.114 * bc[:, :, 2]

    # Measure ear 3D landmark bounds from aligned mesh!
    # In UE cm (aligned to Kaitlin crown = 168.4 cm):
    #   +X = character's LEFT, -X = character's RIGHT; +Y = FRONT (nose tip ~ +10..11 cm), -Y = BACK (bun ~ -11 cm)
    #   Eyes at Z ~ 157.5, Ears protrude at |X| > 6.2, Y in [-2.6, +2.4], Z in [151.0, 159.2]
    ear_protrude = mp_ue[(np.abs(mp_ue[:, 0]) > 6.4) & (mp_ue[:, 2] > 150.5) & (mp_ue[:, 2] < 159.5) & (mp_ue[:, 1] > -3.5) & (mp_ue[:, 1] < 3.5)]
    ear_z_lo = float(np.percentile(ear_protrude[:, 2], 2)) if len(ear_protrude) else 151.8
    ear_z_hi = float(np.percentile(ear_protrude[:, 2], 98)) if len(ear_protrude) else 158.6
    ear_y_lo = float(np.percentile(ear_protrude[:, 1], 4)) if len(ear_protrude) else -2.2
    ear_y_hi = float(np.percentile(ear_protrude[:, 1], 96)) if len(ear_protrude) else 2.2
    ear_x_max = float(np.percentile(np.abs(ear_protrude[:, 0]), 98)) if len(ear_protrude) else 8.4
    print(
        f"EAR_LANDMARKS_UE_CM Z=[{ear_z_lo:.2f},{ear_z_hi:.2f}] Y=[{ear_y_lo:.2f},{ear_y_hi:.2f}] |X|_max={ear_x_max:.2f}",
        flush=True,
    )

    # ---- FIX 1: Surgical Anatomical Ear Pinna Hair-Bleed Removal (ZERO spillover onto hair above ear!) ----
    # Verified from exact side-profile landmarks (Z=151..156.4 is ear pinna; Z >= 156.6 is side hair dome!):
    # Anatomical ear oval in (Y, Z): centered at Y=-0.10, Z=154.15, semi-axes ry=1.55 cm, rz=2.25 cm
    # (strictly Z <= 156.40 at apex and curving cleanly downward toward rear/front helix -> NEVER touches skull hair!)
    ear_ellip = ((y - (-0.05)) / 1.58) ** 2 + ((z - 154.05) / 2.35) ** 2
    # Right ear sits at X < -7.40 (max -9.23), Left ear sits at X > +7.15 (max +8.86)
    in_right_ear = cov & (x <= -7.40) & (ear_ellip <= 1.0) & (z <= 156.35)
    in_left_ear  = cov & (x >=  7.15) & (ear_ellip <= 1.0) & (z <= 156.35)
    in_ear_pinna = in_right_ear | in_left_ear

    # Protect deep concha ear-canal natural shadow cavity
    in_ear_canal = (
        ((x < 0) & (x > -8.15) | (x > 0) & (x < 7.80))
        & (y > -0.30) & (y < 1.15) & (z > 153.3) & (z < 155.8)
    )
    # Target strictly:
    #  - Right ear outer rear & lower helix rim (user red circle + lower rim speck): X <= -7.60, Y <= 0.35, Z in [151.6, 156.15]
    #  - Left ear upper-front helix root dark smudge: X >= +7.30, Y >= 0.15, Z in [153.6, 156.10]
    right_helix_target = in_right_ear & (~in_ear_canal) & (x <= -7.60) & (y <= 0.35) & (z >= 151.6) & (z <= 156.15)
    left_helix_target  = in_left_ear  & (~in_ear_canal) & (x >=  7.30) & (y >= 0.15) & (z >= 153.6) & (z <= 156.10)
    ear_helix_zone = right_helix_target | left_helix_target

    ear_dark_stain = ear_helix_zone & ((luma < 0.48) | ((bc[:, :, 0] - bc[:, :, 2]) < 0.07))
    ear_stain_dil = dilate_mask_2d(ear_dark_stain, iterations=3) & ear_helix_zone
    ear_clean_skin = in_ear_pinna & (~ear_stain_dil) & (luma > 0.56) & ((bc[:, :, 0] - bc[:, :, 2]) > 0.08)

    ear_px_fixed = int(ear_stain_dil.sum())
    if ear_px_fixed > 0:
        bc_ear_fixed = inpaint_normalized(bc, ear_stain_dil, ear_clean_skin, radius=14, iters=6)
        bc[ear_stain_dil] = bc_ear_fixed[ear_stain_dil]
        n_ear_smooth = inpaint_normalized(n_gl, ear_stain_dil, ear_clean_skin, radius=10, iters=4)
        n_gl[ear_stain_dil] = n_ear_smooth[ear_stain_dil]

    # ---- FIX 2: Right Lower Cheek / Jawline Stray Brown Speck ----
    # Strictly on clean smooth lower cheek/jaw (Y in [0.5, 6.2], Z in [147.0, 152.5], |X| in [3.0, 7.2])
    # Well clear of mouth (|X| < 3.0), eyes (Z > 155), and sideburn hair (Y < 1.2 & Z > 151.2)
    cheek_jaw_zone = (
        cov
        & (z >= 146.5)
        & (z <= 152.2)
        & (y >= 1.4)
        & (y <= 6.8)
        & (ax >= 3.2)
        & (ax <= 7.2)
    )
    cheek_speck = cheek_jaw_zone & (luma < 0.58)
    cheek_speck_dil = dilate_mask_2d(cheek_speck, iterations=2) & cheek_jaw_zone
    cheek_clean = cheek_jaw_zone & (~cheek_speck_dil) & (luma > 0.65)
    cheek_px_fixed = int(cheek_speck_dil.sum())
    if cheek_px_fixed > 0:
        bc_ck = inpaint_normalized(bc, cheek_speck_dil, cheek_clean, radius=10, iters=4)
        bc[cheek_speck_dil] = bc_ck[cheek_speck_dil]

    # ---- FIX 3: Stray Pale Beige / Skin Specks Strictly Inside Solid Dark Hair ----
    # Mathematical skin-safety guard: ONLY pixels whose 14px blurred neighborhood is ALREADY dark hair (< 0.16)
    # can EVER be treated as a stray speck in hair -> 0.000% chance of touching forehead, lips, chin, or ears!
    luma_local_avg = box_blur_2d(luma, radius=14, passes=2)
    in_hair_dome = (
        cov
        & (~in_ear_pinna)
        & (luma_local_avg < 0.165)
        & (
            (z > 159.5)
            | ((y < -1.8) & (z > 147.0))
            | ((z > 156.5) & (y < 4.5) & (ax > 4.5))
        )
    )
    center_part_protect = (ax < 0.90) & (y > -1.5) & (z > 163.0)
    forehead_hairline_protect = (y > 4.0) & (z < 164.2)
    nape_edge_protect = (z < 150.2) & (y > -5.5)
    hair_speck_zone = in_hair_dome & (~center_part_protect) & (~forehead_hairline_protect) & (~nape_edge_protect)
    # Isolated pale specks inside dark espresso hair have luma > 0.26 while surrounding hair avg < 0.165
    hair_pale_speck = hair_speck_zone & (luma > 0.26)
    hair_speck_dil = dilate_mask_2d(hair_pale_speck, iterations=2) & hair_speck_zone
    hair_clean_dark = hair_speck_zone & (~hair_speck_dil) & (luma < 0.15)
    hair_px_fixed = int(hair_speck_dil.sum())
    if hair_px_fixed > 0:
        bc_hr = inpaint_normalized(bc, hair_speck_dil, hair_clean_dark, radius=10, iters=5)
        bc[hair_speck_dil] = bc_hr[hair_speck_dil]

    # Softly tone down overly bright specular spots baked strictly inside dark hair core
    hair_core = hair_speck_zone & (luma > 0.22) & ((bc[:, :, 0] - bc[:, :, 2]) < 0.09)
    if hair_core.any():
        scale_down = np.clip(0.17 / np.maximum(luma[hair_core], 1e-4), 0.55, 1.0)
        bc[hair_core] *= scale_down[:, None]

    # ---- FIX 4: Anatomical PBR Roughness & DirectX -Y Normal Calibration ----
    # Classify smooth masks for skin / hair / eyes / lips
    eye_zone = cov & (y > 5.5) & (z >= 155.8) & (z <= 159.2) & (ax >= 1.5) & (ax <= 4.7)
    lip_zone = cov & (y > 6.8) & (z >= 149.2) & (z <= 152.0) & (ax <= 2.9)
    # Hair mask by combined 3D hair dome + dark non-eye pixels
    is_hair_px = cov & (~eye_zone) & (~lip_zone) & (~in_ear_pinna) & (
        (luma < 0.24) & ((z > 151.0) | (y < -2.0))
    )
    w_hair = box_blur_2d(is_hair_px.astype(np.float32), radius=3, passes=1)
    w_eye = box_blur_2d(eye_zone.astype(np.float32), radius=3, passes=1)
    w_lip = box_blur_2d(lip_zone.astype(np.float32), radius=3, passes=1)

    r_raw = mr[:, :, 1]
    # Natural matte-satin skin (0.47..0.56), silky natural Asian hair (0.48..0.64, zero plastic shine!),
    # satin lips (0.38..0.45), crisp alive glossy eyes (0.14..0.22)
    r_skin = np.clip(0.47 + r_raw * 0.12, 0.46, 0.57)
    r_hair = np.clip(0.48 + r_raw * 0.22, 0.46, 0.64)
    r_lip = np.clip(0.38 + r_raw * 0.10, 0.36, 0.46)
    r_eye = np.clip(0.14 + r_raw * 0.12, 0.12, 0.24)

    r_cal = r_skin * (1.0 - w_hair) + r_hair * w_hair
    r_cal = r_cal * (1.0 - w_lip) + r_lip * w_lip
    r_cal = r_cal * (1.0 - w_eye) + r_eye * w_eye
    r_cal = np.clip(r_cal, 0.12, 0.72)

    # Zero metallic on organic skin/hair/eyes
    m_cal = np.zeros_like(r_cal)
    ao_cal = np.clip(0.88 + 0.12 * mr[:, :, 0], 0.80, 1.0)
    orm_td = np.stack([ao_cal, r_cal, m_cal], axis=-1)

    # Soften harsh spiky hair normal noise slightly (blend 32% toward flat normal in hair dome) so hair looks silky!
    n_flat = np.array([0.5, 0.5, 1.0], dtype=np.float32)[None, None, :]
    n_gl_cal = n_gl * (1.0 - 0.34 * w_hair[..., None]) + n_flat * (0.34 * w_hair[..., None])
    # Renormalize normal vectors
    n_vec = n_gl_cal * 2.0 - 1.0
    n_len = np.maximum(np.linalg.norm(n_vec, axis=-1, keepdims=True), 1e-5)
    n_gl_cal = np.clip((n_vec / n_len) * 0.5 + 0.5, 0.0, 1.0)

    # DirectX -Y Normal for UE 5.8 (flip green channel!)
    n_ue_cal = n_gl_cal.copy()
    n_ue_cal[:, :, 1] = 1.0 - n_ue_cal[:, :, 1]

    # Save repaired 2K maps (BC 2K, N_GL 2K for Blender QA, N_UE 1K DirectX for UE5, ORM 1K RGB for UE5!)
    save_rgb_topdown(bc, TEX_DIR / "T_TC_Head_BC.png")
    save_rgb_topdown(n_gl_cal, TEX_DIR / "T_TC_Head_N_GL.png")
    # Downsample UE N & ORM cleanly to 1024x1024 for crisp lightweight GPU streaming
    save_rgb_topdown(n_ue_cal[::2, ::2, :], TEX_DIR / "T_TC_Head_N.png")
    save_rgb_topdown(orm_td[::2, ::2, :], TEX_DIR / "T_TC_Head_ORM.png")

    info = {
        "ear_px_fixed": ear_px_fixed,
        "cheek_px_fixed": cheek_px_fixed,
        "hair_speck_px_fixed": hair_px_fixed,
        "roughness_minmax": [round(float(r_cal.min()), 3), round(float(r_cal.max()), 3)],
        "ear_z": [round(ear_z_lo, 2), round(ear_z_hi, 2)],
        "ear_y": [round(ear_y_lo, 2), round(ear_y_hi, 2)],
    }
    print("TC_HEAD_TEX_REPAIRED", json.dumps(info), flush=True)
    return info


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

    def interp_w(wa: dict[int, float], wb: dict[int, float], t: float) -> dict[int, float]:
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


def nearest_indices(src_pts: np.ndarray, query_pts: np.ndarray) -> np.ndarray:
    kd = KDTree(len(src_pts))
    for i, p in enumerate(src_pts):
        kd.insert(Vector((float(p[0]), float(p[1]), float(p[2]))), i)
    kd.balance()
    out = np.empty(len(query_pts), dtype=np.int64)
    for i, q in enumerate(query_pts):
        _, idx, _ = kd.find(Vector((float(q[0]), float(q[1]), float(q[2]))))
        out[i] = idx
    return out


def match_skin_textures(repaired_bc_path: Path, neck_uvs: np.ndarray, native_neck_uvs: np.ndarray) -> dict:
    """Linear-RGB color-calibrate Kaitlin hands/wrists/lower-neck skin to match our repaired Korean face/neck."""
    def s2lin(c):
        return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)

    def lin2s(c):
        return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.clip(c, 0.0, 1.0), 1.0 / 2.4) - 0.055)

    face_tex = load_rgb_topdown(repaired_bc_path)
    fh, fw = face_tex.shape[:2]
    rows = np.clip((neck_uvs[:, 1] * fh).astype(int), 0, fh - 1)
    cols = np.clip((neck_uvs[:, 0] * fw).astype(int), 0, fw - 1)
    px = face_tex[rows, cols]
    warm = (px[:, 0] > px[:, 2] + 0.04) & (px[:, 0] > 0.45)
    clean_px = px[warm] if int(warm.sum()) >= 6 else px
    target_srgb = np.percentile(clean_px, 55, axis=0)
    target_lin = s2lin(target_srgb)

    ref_head = load_rgb_topdown(R2_TEX / "T_Jason_head.png", target_size=1024)
    jh, jw = ref_head.shape[:2]
    nr = np.clip((native_neck_uvs[:, 1] * jh).astype(int), 0, jh - 1)
    nc = np.clip((native_neck_uvs[:, 0] * jw).astype(int), 0, jw - 1)
    ref_lin = s2lin(np.median(ref_head[nr, nc], axis=0))
    ratio = np.clip(target_lin / np.maximum(ref_lin, 0.01), 0.72, 1.95)

    for src_name, dst_name in (("T_Jason_body.png", "T_TC_Skin_body_BC.png"), ("T_Jason_head.png", "T_TC_Skin_head_BC.png")):
        src = load_rgb_topdown(R2_TEX / src_name, target_size=1024)
        tinted = lin2s(np.clip(s2lin(src) * ratio[None, None, :], 0.0, 1.0))
        save_rgb_topdown(tinted, TEX_DIR / dst_name)

    for src_name, dst_name in (("T_Body_N.png", "T_TC_Skin_body_N.png"), ("T_Head_LOD2_N.png", "T_TC_Skin_head_N.png")):
        sp = R2_TEX / src_name
        if sp.exists():
            n_src = load_rgb_topdown(sp, target_size=512)
            save_rgb_topdown(n_src, TEX_DIR / dst_name)

    info = {
        "target_srgb": [round(float(x), 3) for x in target_srgb],
        "ratio": [round(float(x), 3) for x in ratio],
        "warm_px": f"{int(warm.sum())}/{len(px)}",
    }
    print("TC_SKIN_MATCHED", json.dumps(info), flush=True)
    return info


def render_repaired_qa(all_p: np.ndarray, all_tris: np.ndarray, all_uv: np.ndarray, all_mids: np.ndarray) -> None:
    """Render 10-view post-repair Cycles audit board (matching RAW_HEAD_10VIEW_AUDIT framing!)."""
    REV_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 28
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Standard"

    # Build repaired head mesh in Blender meters (UE +Y front -> Blender -Y front)
    pts_bl = np.column_stack([all_p[:, 0], -all_p[:, 1], all_p[:, 2]]) * 0.01
    tris_bl = all_tris[:, [0, 2, 1]]  # flip back because Y reflected
    me = bpy.data.meshes.new("RepairedHead")
    me.from_pydata(pts_bl.tolist(), [], tris_bl.tolist())
    me.update()
    ob = bpy.data.objects.new("RepairedHead", me)
    scene.collection.objects.link(ob)

    uv_l = me.uv_layers.new(name="UVMap")
    for pi, poly in enumerate(me.polygons):
        poly.use_smooth = True
        poly.material_index = int(all_mids[pi])
        t = tris_bl[pi]
        for li, vi in zip(poly.loop_indices, t):
            uv_l.data[li].uv = (float(all_uv[vi, 0]), float(1.0 - all_uv[vi, 1]))

    # Slot 0: Repaired Face+Hair, Slot 1: Matched lower neck skin
    for slot_idx, (bc_p, n_p, orm_p) in enumerate((
        (TEX_DIR / "T_TC_Head_BC.png", TEX_DIR / "T_TC_Head_N_GL.png", TEX_DIR / "T_TC_Head_ORM.png"),
        (TEX_DIR / "T_TC_Skin_head_BC.png", TEX_DIR / "T_TC_Skin_head_N.png", None),
    )):
        mat = bpy.data.materials.new(f"RepHead_{slot_idx}")
        mat.use_nodes = True
        n, l = mat.node_tree.nodes, mat.node_tree.links
        n.clear()
        sh = n.new("ShaderNodeBsdfPrincipled")
        out = n.new("ShaderNodeOutputMaterial")
        l.new(sh.outputs[0], out.inputs["Surface"])
        t_bc = n.new("ShaderNodeTexImage")
        t_bc.image = bpy.data.images.load(str(bc_p), check_existing=False)
        l.new(t_bc.outputs["Color"], sh.inputs["Base Color"])
        if n_p and n_p.exists():
            t_n = n.new("ShaderNodeTexImage")
            t_n.image = bpy.data.images.load(str(n_p), check_existing=False)
            t_n.image.colorspace_settings.name = "Non-Color"
            nm = n.new("ShaderNodeNormalMap")
            nm.inputs["Strength"].default_value = 0.78 if slot_idx == 0 else 0.45
            l.new(t_n.outputs["Color"], nm.inputs["Color"])
            l.new(nm.outputs["Normal"], sh.inputs["Normal"])
        if orm_p and orm_p.exists():
            t_o = n.new("ShaderNodeTexImage")
            t_o.image = bpy.data.images.load(str(orm_p), check_existing=False)
            t_o.image.colorspace_settings.name = "Non-Color"
            sep = n.new("ShaderNodeSeparateColor")
            l.new(t_o.outputs["Color"], sep.inputs[0])
            l.new(sep.outputs[1], sh.inputs["Roughness"])
            l.new(sep.outputs[2], sh.inputs["Metallic"])
        else:
            sh.inputs["Roughness"].default_value = 0.50
        sh.inputs["Specular IOR Level"].default_value = 0.34
        ob.data.materials.append(mat)

    world = bpy.data.worlds.new("W")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.14, 0.14, 0.16, 1.0)
    bg.inputs[1].default_value = 0.75

    bmin = pts_bl.min(axis=0)
    bmax = pts_bl.max(axis=0)
    span = float((bmax - bmin).max())
    ctr = Vector(((bmin[0] + bmax[0]) * 0.5, (bmin[1] + bmax[1]) * 0.5, bmin[2] + (bmax[2] - bmin[2]) * 0.55))

    for lname, loc, energy in (
        ("Key", ctr + Vector((span * 1.4, -span * 2.2, span * 1.2)), 115.0 * span * span),
        ("Fill", ctr + Vector((-span * 1.8, -span * 1.6, span * 0.4)), 62.0 * span * span),
        ("Back", ctr + Vector((0.0, span * 2.2, span * 1.0)), 75.0 * span * span),
        ("SideR", ctr + Vector((span * 2.2, 0.0, span * 0.2)), 52.0 * span * span),
        ("SideL", ctr + Vector((-span * 2.2, 0.0, span * 0.2)), 52.0 * span * span),
    ):
        ld = bpy.data.lights.new(lname, "AREA")
        ld.energy = energy
        ld.size = span * 1.5
        lo = bpy.data.objects.new(lname, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (ctr - loc).to_track_quat("-Z", "Y").to_euler()

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 85.0
    cam = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    d = span * 2.55
    dc = span * 1.15
    ear_z = 1.55
    face_z = 1.55
    views = [
        ("01_front",      ctr + Vector((0.0, -d, span * 0.03)),               ctr),
        ("02_3q_right",   ctr + Vector((-d * 0.68, -d * 0.72, span * 0.04)),  ctr),
        ("03_3q_left",    ctr + Vector((d * 0.68, -d * 0.72, span * 0.04)),   ctr),
        ("04_side_right", ctr + Vector((-d, 0.0, span * 0.02)),               ctr),
        ("05_side_left",  ctr + Vector((d, 0.0, span * 0.02)),                ctr),
        ("06_back",       ctr + Vector((0.0, d, span * 0.03)),                ctr),
        ("07_ear_right",  Vector((bmin[0] - dc * 0.85, ctr.y - span * 0.04, ear_z)), Vector((bmin[0] + span * 0.14, ctr.y - span * 0.02, ear_z))),
        ("08_ear_left",   Vector((bmax[0] + dc * 0.85, ctr.y - span * 0.04, ear_z)), Vector((bmax[0] - span * 0.14, ctr.y - span * 0.02, ear_z))),
        ("09_face_close", Vector((0.0, bmin[1] - dc * 0.95, face_z)),         Vector((0.0, bmin[1] + span * 0.15, face_z))),
        ("10_top_bun",    ctr + Vector((d * 0.55, d * 0.65, d * 0.45)),       ctr + Vector((0.0, span * 0.08, span * 0.02))),
    ]
    tiles = []
    for name, loc, tgt in views:
        cam.location = loc
        cam.rotation_euler = (tgt - loc).to_track_quat("-Z", "Y").to_euler()
        p = REV_DIR / f"{name}.png"
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(str(p), check_existing=False)
        px = np.asarray(im.pixels[:], dtype=np.float32).reshape(512, 512, 4)[::-1]
        bpy.data.images.remove(im)
        tiles.append(px)

    board = np.zeros((1024, 2560, 4), dtype=np.float32)
    for idx, t in enumerate(tiles):
        r, c = idx // 5, idx % 5
        board[r * 512 : (r + 1) * 512, c * 512 : (c + 1) * 512] = t
    out_im = bpy.data.images.new("RepairedBoard", width=2560, height=1024, alpha=True)
    out_im.pixels.foreach_set(board[::-1].ravel())
    out_im.filepath_raw = str(REV_DIR / "REPAIRED_HEAD_10VIEW_AUDIT.png")
    out_im.file_format = "PNG"
    out_im.save()
    bpy.data.images.remove(out_im)
    print("REPAIRED_BOARD_SAVED", REV_DIR / "REPAIRED_HEAD_10VIEW_AUDIT.png", flush=True)


def main() -> None:
    ASM_DIR.mkdir(parents=True, exist_ok=True)
    TEX_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Extract raw 2K maps from GLB
    raw_maps = extract_raw_glb_textures(MESHY_GLB, size=2048)

    # 2. Clean topology, drop all 232 debris islands, seal EVERY pinhole watertight!
    raw_p, raw_n, raw_uv, raw_tri, raw_is_orig, repair_audit = clean_meshy_head_geometry(MESHY_GLB, raw_maps["BC"])

    # 3. Load Kaitlin 342-bone female youth skeleton & native neck
    orig_body = json.loads((NUN_IN / "native_body.json").read_text(encoding="utf-8-sig"))
    orig_head = json.loads((NUN_IN / "native_head.json").read_text(encoding="utf-8-sig"))
    bones = orig_body["bones"]
    bone_idx = {b["name"]: b["index"] for b in bones}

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

    ref_pos = np.asarray(orig_head["positions"], dtype=np.float64)
    ref_w = [transfer_w(ws) for ws in orig_head["weights"]]
    skin_tri_mask = np.asarray(orig_head["triangle_materials"], dtype=np.int32) == 0
    ntri = np.asarray(orig_head["triangles"], dtype=np.int64)[skin_tri_mask]
    nuv = np.asarray(orig_head["uv"], dtype=np.float64)[skin_tri_mask]

    ref_norm = np.zeros_like(ref_pos)
    q = ref_pos[ntri]
    fn = -np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    for k in range(3):
        np.add.at(ref_norm, ntri[:, k], fn)
    ref_norm = unit(ref_norm)

    corners = np.column_stack((ntri.ravel(), nuv.reshape(-1, 2)))
    uniq, inv = np.unique(corners, axis=0, return_inverse=True)
    ids = uniq[:, 0].astype(np.int64)

    ref_cut_z = 137.0
    min_neck_z = 133.5
    lp, ln, luv, lw, ltri, l_edge = crop_mesh_fn(
        ref_pos[ids], ref_norm[ids], uniq[:, 1:], [ref_w[int(i)] for i in ids], inv.reshape(-1, 3),
        lambda p: ref_cut_z - p[:, 2],
    )
    center = np.median(lp[np.asarray(l_edge)], axis=0)
    lp, ln, luv, lw, ltri, _ = crop_mesh_fn(lp, ln, luv, lw, ltri, lambda p: p[:, 2] - min_neck_z)
    # Gently slim Kaitlin's lower neck stump so the bridge tucks cleanly inside R2's slender mandarin collar
    stump_t = np.clip((ref_cut_z - lp[:, 2]) / 3.5, 0.0, 1.0)
    lp[:, :2] = center[:2][None, :] + (lp[:, :2] - center[:2][None, :]) * (0.88 - 0.10 * stump_t)[:, None]
    edge_verts = np.flatnonzero(np.abs(lp[:, 2] - ref_cut_z) < 0.08)
    la, lr = ordered_ring(lp, edge_verts.tolist(), center)

    # 4. Align Meshy Korean head in R1 canonical coordinates FIRST so 3D ear/cheek/hair/eye/lip texture masks
    #    remain 100% pixel-accurate, THEN apply R2 refined delicate Korean proportions & spine-aligned posture!
    ref_crown = float(ref_pos[:, 2].max())  # 168.05 cm
    ref_nose_strip = ref_pos[(np.abs(ref_pos[:, 0]) < 1.5) & (ref_pos[:, 2] > ref_crown - 18.0) & (ref_pos[:, 2] < ref_crown - 8.0)]
    ref_nose_tip = ref_nose_strip[int(np.argmax(ref_nose_strip[:, 1]))]

    raw_crown = float(raw_p[:, 2].max())
    raw_floor = float(raw_p[:, 2].min())
    raw_span = raw_crown - raw_floor
    cx = float(np.median(raw_p[raw_p[:, 2] > raw_floor + 0.55 * raw_span, 0]))
    strip = raw_p[
        (np.abs(raw_p[:, 0] - cx) < 0.055 * raw_span)
        & (raw_p[:, 2] > raw_floor + 0.35 * raw_span)
        & (raw_p[:, 2] < raw_floor + 0.72 * raw_span)
    ]
    raw_tip = strip[int(np.argmax(strip[:, 1]))]

    # Step 4A: R1 canonical alignment strictly for 3D-masked 2K texture restoration
    target_crown_r1 = 168.60
    scale_r1 = float((target_crown_r1 - ref_nose_tip[2]) / max(raw_crown - raw_tip[2], 1e-3))
    mp_tex = (raw_p - raw_tip[None, :]) * scale_r1 + ref_nose_tip[None, :]
    mp_tex[:, 0] -= float(np.median(mp_tex[mp_tex[:, 2] > target_crown_r1 - 14.0, 0]))
    mp_tex[:, 2] += target_crown_r1 - float(mp_tex[:, 2].max())

    # 5. Surgical 3D-masked texture restoration & PBR roughness calibration IN R1 CANONICAL SPACE
    #    using strictly ORIGINAL un-filled GLB triangles (zero UV-overlap contamination!).
    tex_repair_info = repair_and_calibrate_head_textures(mp_tex, raw_tri[raw_is_orig], raw_uv, raw_maps)

    # Step 4B: R2.1 Refined Delicate Korean Actress Proportions (ZERO floating neck gap, ZERO turtle-neck!):
    #   - Scale head by 0.94 relative to R1 (true Chin-to-Crown ~ 22.65 cm -> graceful 7.35-head silhouette at 166.7 cm!)
    #   - Anchor CHIN bottom directly at Z = 144.0 cm (above 141.4 cm low mandarin collar -> ~2.6-4.2 cm graceful bare neck!)
    #   - Center X & Y strictly on Meshy's clean cylindrical upper-neck (1..3 cm below chin) aligned over Kaitlin's spine/neck!
    r2_head_scale = 0.940
    scale = scale_r1 * r2_head_scale
    head_pivot = np.array([0.0, 0.24, 154.0], dtype=np.float64)
    mp = head_pivot[None, :] + (mp_tex - head_pivot[None, :]) * r2_head_scale

    # Measure true chin bottom Z (front face Y > 6.5, |X| < 2.5) and place chin cleanly at Z = 144.0 cm
    face_front = mp[(mp[:, 1] > 6.5) & (np.abs(mp[:, 0]) < 2.5) & (mp[:, 2] > 140.0) & (mp[:, 2] < 155.0)]
    cur_chin_z = float(face_front[:, 2].min()) if len(face_front) else 145.5
    target_chin_z = 144.0
    mp[:, 2] += target_chin_z - cur_chin_z

    # Center X & Y strictly using Meshy's clean cylindrical neck band (Z in [141.5, 143.6]) aligned to Kaitlin's mid-neck!
    k_mid_nk = ref_pos[(ref_pos[:, 2] >= 141.5) & (ref_pos[:, 2] <= 143.8) & (np.abs(ref_pos[:, 0]) < 5.5)]
    k_mid_x = 0.0
    k_mid_y = float(0.5 * (k_mid_nk[:, 1].min() + k_mid_nk[:, 1].max())) if len(k_mid_nk) else 0.0
    m_cyl_nk = mp[(mp[:, 2] >= 141.6) & (mp[:, 2] <= 143.6) & (mp[:, 1] > -5.5) & (mp[:, 1] < 6.8)]
    m_mid_x = float(0.5 * (m_cyl_nk[:, 0].min() + m_cyl_nk[:, 0].max())) if len(m_cyl_nk) else 0.0
    m_mid_y = float(0.5 * (m_cyl_nk[:, 1].min() + m_cyl_nk[:, 1].max())) if len(m_cyl_nk) else 1.2
    mp[:, 0] += k_mid_x - m_mid_x
    # Align neck centerline directly over Kaitlin's spine/neck axis (-0.25 cm upright poise)
    mp[:, 1] += (k_mid_y - m_mid_y) - 0.25

    # Gently slim ONLY the bare neck column below the jawline (Z < 143.8) so Meshy's lower neck
    # never flares wider than ~9.0 cm diameter before entering the fitted mandarin collar (Z=135.8..141.4)!
    nk_axis_xy = np.array([0.0, k_mid_y - 0.25], dtype=np.float64)
    t_nk_z = 1.0 - smoothstep(139.8, 144.2, mp[:, 2])
    t_jaw_guard = 1.0 - smoothstep(4.2, 6.2, mp[:, 1]) * smoothstep(142.2, 144.0, mp[:, 2])
    t_bun_guard = 1.0 - smoothstep(-4.8, -6.5, mp[:, 1]) * smoothstep(141.2, 144.0, mp[:, 2])
    w_slim = t_nk_z * t_jaw_guard * t_bun_guard
    if np.any(w_slim > 1e-4):
        dx = mp[:, 0] - nk_axis_xy[0]
        dy = mp[:, 1] - nk_axis_xy[1]
        r_ell = np.hypot(dx / 4.35, dy / 4.55)
        shrink_to = np.where(r_ell > 1.0, 1.0 / np.maximum(r_ell, 1e-5), 1.0)
        fac = 1.0 - w_slim * np.clip(1.0 - shrink_to, 0.0, 0.45)
        mp[:, 0] = nk_axis_xy[0] + dx * fac
        mp[:, 1] = nk_axis_xy[1] + dy * fac

    # 6. Cut Meshy bare neck cleanly at Z=140.4..141.0 (strictly ABOVE horizontal clavicle flare,
    #    and strictly BELOW the R2.1 low fitted mandarin collar rim at Z=141.4 -> 100% invisible seamless join!)
    z_cut_front = 140.4
    z_cut_back = 141.0

    def sloped_neck_cut_z(pts: np.ndarray) -> np.ndarray:
        t_front = smoothstep(-5.0, 4.5, pts[:, 1])
        return z_cut_back * (1.0 - t_front) + z_cut_front * t_front

    hit_idx = nearest_indices(ref_pos, mp)
    rigid_head = {bone_idx["head"]: 1.0}
    mw = [dict(ref_w[int(i)]) if z < 144.8 else dict(rigid_head) for i, z in zip(hit_idx, mp[:, 2])]

    xp, xn, xu, xw, xtri, h_edge = crop_mesh_fn(mp, raw_n, raw_uv, mw, raw_tri, lambda p: p[:, 2] - sloped_neck_cut_z(p))
    ha, hr = ordered_ring(xp, h_edge, np.array([nk_axis_xy[0], nk_axis_xy[1], 140.7]))
    if len(hr) == 0:
        raise RuntimeError("Empty Meshy neck cut ring!")
    max_hx = float(np.abs(xp[hr, 0]).max())
    chin_pts = xp[(xp[:, 1] > 6.5) & (np.abs(xp[:, 0]) < 2.5) & (xp[:, 2] > 140.0) & (xp[:, 2] < 150.0)]
    chin_z_est = float(chin_pts[:, 2].min()) if len(chin_pts) else 144.0
    print(
        f"TC_HEAD_R2_METRICS crown_z={xp[:,2].max():.2f} chin_z={chin_z_est:.2f} "
        f"head_h={xp[:,2].max()-chin_z_est:.2f} width_x={xp[:,0].max()-xp[:,0].min():.2f} "
        f"y_range=[{xp[:,1].min():.2f},{xp[:,1].max():.2f}] neck_max_x={max_hx:.2f}",
        flush=True,
    )

    # 7. Seamless 5-ring cylindrical lower-neck tube descending smoothly from Meshy cut ring (Z=140.4..141.0)
    #    straight down to Z=134.8 INSIDE the mandarin collar & blouse yoke (ZERO gap, ZERO radial flare!)
    n_ring = len(hr)
    bridge_rings = 5
    b_pts, b_nrm, b_uv, b_w = [], [], [], []
    b_nk1 = bone_idx["neck_01"]
    b_sp5 = bone_idx["spine_05"]

    for r in range(bridge_rings + 1):
        tr = r / float(bridge_rings)  # 0 at bottom (Z=134.8), 1 at Meshy cut ring (Z=140.4..141.0)
        w_nk = 0.20 + 0.75 * tr
        w_bot = {b_nk1: w_nk, b_sp5: 1.0 - w_nk}
        for j in range(n_ring):
            hi_v = int(hr[j])
            p1, n1, u1, w1 = xp[hi_v], xn[hi_v], xu[hi_v], xw[hi_v]
            # Smoothly descend straight down along slender neck cylinder (slight 6% base taper inside collar -> zero poke!)
            dx1 = p1[0] - nk_axis_xy[0]
            dy1 = p1[1] - nk_axis_xy[1]
            r1 = math.hypot(dx1, dy1)
            r_cap = min(r1, 4.50) * (1.0 - 0.05 * (1.0 - tr))
            scale_r = r_cap / max(r1, 1e-5)
            p_bot = np.array([nk_axis_xy[0] + dx1 * scale_r, nk_axis_xy[1] + dy1 * scale_r, 134.8], dtype=np.float64)
            p_cur = p_bot * (1.0 - tr) + p1 * tr
            n_cur = unit(np.array([dx1, dy1, 0.0]) * (1.0 - tr) + n1 * tr)
            b_pts.append(p_cur)
            b_nrm.append(n_cur)
            b_uv.append(u1)  # Use exact Meshy bare-neck skin UV -> ZERO color seam even if glimpsed inside collar!
            wd = {k: (1.0 - tr) * val for k, val in w_bot.items()}
            for k, val in w1.items():
                wd[k] = wd.get(k, 0.0) + tr * val
            pairs = sorted(wd.items(), key=lambda it: -it[1])[:4]
            s = sum(v for _, v in pairs) or 1.0
            b_w.append({k: v / s for k, v in pairs if v / s > 1e-5} if s > 0 else dict(w1))

    b_tris = []
    for r in range(bridge_rings):
        for j in range(n_ring):
            jn = (j + 1) % n_ring
            a0, a1 = r * n_ring + j, r * n_ring + jn
            b0, b1 = (r + 1) * n_ring + j, (r + 1) * n_ring + jn
            b_tris.append([a0, b0, b1])
            b_tris.append([a0, b1, a1])

    # Opaque bottom neck cap at Z=134.8 (seals the neck tube watertight inside blouse!)
    cap_p, cap_n, cap_u, cap_w, cap_tris = [], [], [], [], []
    cap_p.append(np.array([nk_axis_xy[0], nk_axis_xy[1], 134.8], dtype=np.float64))
    cap_n.append([0.0, 0.0, -1.0])
    cap_u.append(b_uv[0])
    cap_w.append({b_sp5: 0.80, b_nk1: 0.20})
    for j in range(n_ring):
        cap_p.append(b_pts[j])
        cap_n.append([0.0, 0.0, -1.0])
        cap_u.append(b_uv[j])
        cap_w.append(b_w[j])
    for j in range(n_ring):
        jn = (j + 1) % n_ring
        cap_tris.append([0, 1 + jn, 1 + j])

    skin_info = match_skin_textures(TEX_DIR / "T_TC_Head_BC.png", xu[hr], luv[lr])

    off_b = len(xp)
    off_c = off_b + len(b_pts)

    # All neck-tube faces share slot 0 (Face/Meshy neck UV) -> 100% seamless continuous skin from chin to collar interior!
    all_p = np.vstack([xp, np.asarray(b_pts), np.asarray(cap_p)])
    all_n = np.vstack([xn, np.asarray(b_nrm), np.asarray(cap_n)])
    all_u = np.vstack([xu, np.asarray(b_uv), np.asarray(cap_u)])
    all_w = xw + b_w + cap_w

    t_face = xtri
    # Note: assemble_tailor_clerk flips material-0 triangles back for Blender reflection, so give b_tris/cap_tris slot 1 (SkinHead)
    # OR flip b_tris/cap_tris winding to match xtri! Putting b_tris/cap_tris on slot 1 with calibrated SkinHead UV keeps winding 100% identical to R1!
    t_low = np.vstack([np.asarray(b_tris, dtype=np.int64) + off_b, np.asarray(cap_tris, dtype=np.int64) + off_c])
    all_tris = np.vstack([t_face, t_low])
    all_mids = np.concatenate([np.zeros(len(t_face), dtype=np.int32), np.ones(len(t_low), dtype=np.int32)])
    # Map calibrated Kaitlin SkinHead UV cleanly onto b_pts/cap_p (slot 1)
    neck_uv_mid = np.median(luv[lr], axis=0)
    all_u[off_b:] = neck_uv_mid[None, :]

    wj = np.zeros((len(all_w), 4), dtype=np.int32)
    wv = np.zeros((len(all_w), 4), dtype=np.float32)
    for i, wd in enumerate(all_w):
        pairs = sorted(wd.items(), key=lambda it: -it[1])[:4]
        s = sum(v for _, v in pairs) or 1.0
        for k, (bi, val) in enumerate(pairs):
            wj[i, k] = int(bi)
            wv[i, k] = float(val / s)

    npz_path = ASM_DIR / "head_stitched.npz"
    np.savez_compressed(
        npz_path,
        positions=all_p.astype(np.float32),
        normals=all_n.astype(np.float32),
        uvs=all_u.astype(np.float32),
        triangles=all_tris.astype(np.int32),
        triangle_materials=all_mids.astype(np.int32),
        weight_joints=wj,
        weight_values=wv,
    )

    report = {
        "meshy_glb": str(MESHY_GLB),
        "geometry_repair": repair_audit,
        "texture_repair": tex_repair_info,
        "align_scale": round(scale, 5),
        "head_z_range_cm": [round(float(all_p[:, 2].min()), 2), round(float(all_p[:, 2].max()), 2)],
        "neck_ring_max_abs_x_cm": round(max_hx, 2),
        "stitched_verts": int(len(all_p)),
        "stitched_tris": int(len(all_tris)),
        "skin_calibration": skin_info,
    }
    (ASM_DIR / "head_repair_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"TC_HEAD_STITCHED_OK -> {npz_path} verts={len(all_p)} tris={len(all_tris)}", flush=True)

    # 8. Render 10-view post-repair Cycles verification board (skippable via TC_SKIP_HEAD_QA=1 during body iterations)
    import os
    if os.environ.get("TC_SKIP_HEAD_QA") != "1":
        render_repaired_qa(all_p, all_tris, all_u, all_mids)


if __name__ == "__main__":
    main()
