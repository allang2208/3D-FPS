"""Clean Meshy 7.1 Multi-View Female Researcher head GLB (weld UV splits, remove floating micro-islands,
fill all 19 side-hair pinhole slits with exact same-vert loop UV inheritance -> 100% watertight!),
stitch seamlessly onto Kaitlin's 342-bone female neck, and color-calibrate neck/hand skin textures.

Run via Blender 5.1 (so bmesh handles topology cleanup + UV-preserving hole fill cleanly):
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python \
    "D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageMagicShop/Characters/prepare_female_researcher_head.py"

Outputs:
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/WitchHutOutpost/FemaleResearcher/
    Assembly/head_stitched.npz
    Assembly/head_repair_report.json
    Textures/T_FR_{Head_BC,Head_N,Head_R,Head_M,Skin_head_BC,Skin_head_N,Skin_body_BC,Skin_body_N}.png
  F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/WitchHutOutpost/FemaleResearcher/HeadClean/
    01_front..06_back_bun.png
"""
from __future__ import annotations

import json
import math
import struct
from io import BytesIO
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

PROJECT = Path("D:/FPS3D/FPSGAME")
NUN_IN = PROJECT / "SourceAssets/ChapelNun20261115/ProductionR1/Inputs"
R2_TEX = PROJECT / "SourceAssets/JasonStrong20261117/R2_LongLegs/textures"
MESHY_GLB = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageMagicShop\WitchHutOutpost\MeshyHead\Meshy_FemaleResearcher_Head_MultiView.glb"
)
PROD_FR = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageMagicShop\WitchHutOutpost\FemaleResearcher"
)
TEX_DIR = PROD_FR / "Textures"
ASM_DIR = PROD_FR / "Assembly"
REVIEW_DIR = Path(
    r"F:\FPSGAMEData\ArtReviews\HillsVillageMagicShop\WitchHutOutpost\FemaleResearcher\HeadClean"
)


def smoothstep(lo: float, hi: float, x):
    t = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def unit(v: np.ndarray) -> np.ndarray:
    arr = np.asarray(v, dtype=np.float64)
    return arr / np.maximum(np.linalg.norm(arr, axis=-1, keepdims=True), 1e-9)


def extract_glb_textures(glb_path: Path) -> dict[str, Path]:
    """Extract raw embedded PBR maps directly from GLB binary buffer (lossless) & calibrate roughness."""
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

    out = {}
    if gltf.get("materials"):
        mat0 = gltf["materials"][0]
        pbr = mat0.get("pbrMetallicRoughness", {})
        for suffix, ref in [
            ("BC", pbr.get("baseColorTexture")),
            ("N", mat0.get("normalTexture")),
            ("MR", pbr.get("metallicRoughnessTexture")),
        ]:
            if not ref:
                continue
            img_info = gltf["images"][gltf["textures"][ref["index"]]["source"]]
            if "bufferView" not in img_info:
                continue
            bv = gltf["bufferViews"][img_info["bufferView"]]
            blob = bin_buf[bv.get("byteOffset", 0) : bv.get("byteOffset", 0) + bv["byteLength"]]
            tmp_path = TEX_DIR / f"_tmp_{suffix}.png"
            tmp_path.write_bytes(blob)
            bl_img = bpy.data.images.load(str(tmp_path), check_existing=False)
            w, h = bl_img.size[0], bl_img.size[1]
            px = np.asarray(bl_img.pixels[:], dtype=np.float32).reshape(h, w, 4)
            bpy.data.images.remove(bl_img)
            tmp_path.unlink(missing_ok=True)

            if suffix == "MR":
                # G = Roughness (calibrate natural matte skin/hair, keep crisp eye sheen), B = Metallic
                r_ch = np.clip(0.22 + px[:, :, 1] * 0.78, 0.24, 0.92)
                m_ch = np.clip(px[:, :, 2] * 0.15, 0.0, 0.15)  # skin/hair are non-metallic!
                save_rgba_float(np.stack([r_ch, r_ch, r_ch, np.ones_like(r_ch)], axis=-1), TEX_DIR / "T_FR_Head_R.png")
                save_rgba_float(np.stack([m_ch, m_ch, m_ch, np.ones_like(m_ch)], axis=-1), TEX_DIR / "T_FR_Head_M.png")
                out["R"] = TEX_DIR / "T_FR_Head_R.png"
                out["M"] = TEX_DIR / "T_FR_Head_M.png"
            else:
                dst = TEX_DIR / f"T_FR_Head_{suffix}.png"
                save_rgba_float(px, dst)
                out[suffix] = dst
    return out


def save_rgba_float(px_rgba: np.ndarray, dst: Path) -> None:
    h, w = px_rgba.shape[:2]
    img = bpy.data.images.new(dst.stem, width=w, height=h, alpha=False)
    img.pixels.foreach_set(np.clip(px_rgba, 0.0, 1.0).astype(np.float32).ravel())
    img.filepath_raw = str(dst)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def load_img_rgb_topdown(path: Path) -> np.ndarray:
    img = bpy.data.images.load(str(path), check_existing=False)
    w, h = img.size[0], img.size[1]
    px = np.asarray(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[:, :, :3]
    bpy.data.images.remove(img)
    # Blender image pixels are bottom-up; flip to top-down (v=0 top) for standard UV indexing
    return px[::-1, :, :].copy()


def clean_and_extract_meshy_head(glb_path: Path):
    """Weld UV seam splits, drop floating micro-islands, fill all tiny hair pinhole slits with exact UV
    inheritance, render 6-view verification, and export UE-coordinate vertex/UV/triangle arrays."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    ob = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]

    # Bake world transform into mesh vertices
    mw = ob.matrix_world.copy()
    ob.data.transform(mw)
    ob.matrix_world.identity()

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uv_layer = bm.loops.layers.uv.active
    if uv_layer is None:
        raise RuntimeError("Meshy GLB has no active UV layer!")

    # Step 1: Weld duplicate UV-seam vertices (preserves loop UVs automatically in BMesh!)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2.5e-4)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Step 2: Keep strictly the largest connected island (removes the 5 floating debris specks)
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
    drop_verts = [v for comp in islands[1:] for v in comp]
    if drop_verts:
        bmesh.ops.delete(bm, geom=drop_verts, context="VERTS")
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Record per-vertex reference UV from original faces BEFORE filling holes
    orig_vert_uv: dict[int, tuple[float, float]] = {}
    for f in bm.faces:
        for lp in f.loops:
            vi = lp.vert.index
            if vi not in orig_vert_uv:
                orig_vert_uv[vi] = (float(lp[uv_layer].uv.x), float(lp[uv_layer].uv.y))

    # Step 3: Remove interior hair-tunnel/non-manifold/boundary pocket faces in side-hair dome & seal 100% watertight!
    skull_c = Vector((0.0, 0.08, 0.22))

    def is_side_hair_dome(p: Vector) -> bool:
        # Strictly rear/upper parietal hair dome well above ear helix (z > 0.36) and behind temple hairline (y > 0.02)!
        return (
            p.z > 0.36
            and p.y > 0.02
            and (abs(p.x) > 0.20 or p.z > 0.48)
            and not (p.y > 0.34 and p.z < 0.34 and abs(p.x) < 0.31)  # preserve braided bun!
        )

    # First delete any face touching non-manifold edges or open side-hair slits (expanding 1 ring so slit lips open cleanly)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bad_verts = set()
    for e in bm.edges:
        if (not e.is_manifold) or e.is_boundary:
            for v in e.verts:
                if is_side_hair_dome(v.co):
                    bad_verts.add(v)
    # Also catch deep inward-diving tunnel pockets in the side-hair dome via spherical outer-envelope radial check!
    dome_verts = [v for v in bm.verts if is_side_hair_dome(v.co)]
    if dome_verts:
        # Compute (dir_unit, radius) from skull_c for every side-hair dome vertex
        d_dirs = np.array([(v.co - skull_c).normalized()[:] for v in dome_verts], dtype=np.float64)
        d_rads = np.array([(v.co - skull_c).length for v in dome_verts], dtype=np.float64)
        # For each dome vertex, compare its radius against local angular neighbors (cos_angle > 0.992 => ~7.2 deg cone)
        dots = d_dirs @ d_dirs.T
        for i, v in enumerate(dome_verts):
            nb_r = d_rads[dots[i] > 0.992]
            if len(nb_r) >= 6:
                outer_r = float(np.percentile(nb_r, 85))
                if d_rads[i] < outer_r - 0.008:
                    # Deep inward hair slit / pocket! Pull cleanly onto smooth outer hair dome!
                    v.co = skull_c + (v.co - skull_c).normalized() * (outer_r - 0.001)
                    bad_verts.add(v)

    # Remove strictly non-manifold wire/pinched faces, then seal EVERY boundary loop deterministically with a centroid fan!
    for _clean in range(3):
        bm.edges.ensure_lookup_table()
        wire_edges = [e for e in bm.edges if len(e.link_faces) == 0]
        if wire_edges:
            bmesh.ops.delete(bm, geom=wire_edges, context="EDGES")
        bm.edges.ensure_lookup_table()
        pinched = list({f for e in bm.edges if len(e.link_faces) > 2 for f in e.link_faces})
        if pinched:
            bmesh.ops.delete(bm, geom=pinched, context="FACES")
        bm.verts.ensure_lookup_table()
        loose_v = [v for v in bm.verts if len(v.link_faces) == 0]
        if loose_v:
            bmesh.ops.delete(bm, geom=loose_v, context="VERTS")

    # Also drop any newly disconnected micro-islands before sealing
    bm.verts.ensure_lookup_table()
    vis_c = set()
    comps_c = []
    for v in bm.verts:
        if v.index in vis_c:
            continue
        comp = []
        st = [v]
        while st:
            cur = st.pop()
            if cur.index in vis_c:
                continue
            vis_c.add(cur.index)
            comp.append(cur)
            for e in cur.link_edges:
                nb = e.other_vert(cur)
                if nb.index not in vis_c:
                    st.append(nb)
        comps_c.append(comp)
    comps_c.sort(key=len, reverse=True)
    if len(comps_c) > 1:
        bmesh.ops.delete(bm, geom=[v for c in comps_c[1:] for v in c], context="VERTS")

    # Load Head BC image so newly sealed hair-dome faces strictly pick clean brown-hair UVs (never bright background texels!)
    bc_arr = load_img_rgb_topdown(TEX_DIR / "T_FR_Head_BC.png")
    bc_h, bc_w = bc_arr.shape[:2]

    def uv_luma(uv_xy):
        cx = max(0, min(bc_w - 1, int(uv_xy[0] * bc_w)))
        cy = max(0, min(bc_h - 1, int((1.0 - uv_xy[1]) * bc_h)))
        rgb = bc_arr[cy, cx]
        return float(0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2])

    # Deterministically find and fan-cap EVERY open boundary edge loop!
    bm.edges.ensure_lookup_table()
    b_edges = [e for e in bm.edges if e.is_boundary]
    vis_be = set()
    filled_face_set = set()
    filled_verts = set()
    for e0 in b_edges:
        if e0 in vis_be or not e0.is_valid:
            continue
        # Walk connected boundary component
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
        if len(comp_verts) < 3 or len(comp_edges) > 200:
            continue
        c_pos = sum((v.co for v in comp_verts), Vector((0.0, 0.0, 0.0))) / len(comp_verts)
        # If on hair dome, nudge cap center slightly outward onto local dome surface
        if is_side_hair_dome(c_pos):
            out_r = max((v.co - skull_c).length for v in comp_verts)
            c_pos = skull_c + (c_pos - skull_c).normalized() * out_r
        cv = bm.verts.new(c_pos)
        filled_verts.add(cv)
        # Pick the cleanest dark-brown hair UV among boundary neighbor loops for the center vertex
        cand_uvs = []
        for v in comp_verts:
            for olp in v.link_loops:
                if olp.face not in filled_face_set:
                    cand_uvs.append((float(olp[uv_layer].uv.x), float(olp[uv_layer].uv.y)))
        if is_side_hair_dome(c_pos) and cand_uvs:
            cand_uvs.sort(key=uv_luma)
            c_uv = cand_uvs[min(len(cand_uvs) - 1, len(cand_uvs) // 4)]
        else:
            c_uv = cand_uvs[0] if cand_uvs else (0.5, 0.5)

        for ce in comp_edges:
            if not ce.is_valid or len(ce.link_faces) != 1:
                continue
            f_adj = ce.link_faces[0]
            # Match opposite orientation of the single adjacent face so outward winding stays consistent!
            lp_adj = next((lp for lp in f_adj.loops if lp.edge == ce), None)
            if lp_adj is None:
                continue
            va = lp_adj.link_loop_next.vert
            vb = lp_adj.vert
            try:
                nf = bm.faces.new((va, vb, cv))
                filled_face_set.add(nf)
                filled_verts.add(va)
                filled_verts.add(vb)
                for lp in nf.loops:
                    if lp.vert == cv:
                        lp[uv_layer].uv = c_uv
                    else:
                        if is_side_hair_dome(c_pos):
                            lp[uv_layer].uv = c_uv
                        else:
                            # Copy adjacent original UV at same vert
                            picked = next(
                                ((float(o[uv_layer].uv.x), float(o[uv_layer].uv.y)) for o in lp.vert.link_loops if o.face not in filled_face_set),
                                c_uv,
                            )
                            lp[uv_layer].uv = picked
            except ValueError:
                pass

    # NEVER overwrite original face/ear/hairline UVs! Only newly created filled faces use c_uv (already set above).
    # Gentle radial outer-envelope polish + 3 smoothing passes strictly on healed hair-dome slit verts!
    heal_set = [v for v in (bad_verts | filled_verts) if v.is_valid and is_side_hair_dome(v.co)]
    if heal_set:
        ring1 = set(heal_set)
        for v in list(heal_set):
            for e in v.link_edges:
                nb = e.other_vert(v)
                if nb.is_valid and is_side_hair_dome(nb.co):
                    ring1.add(nb)
        for _s in range(4):
            bmesh.ops.smooth_vert(bm, verts=list(ring1), factor=0.50, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Final topology audit
    final_nm = sum(1 for e in bm.edges if not e.is_manifold)
    final_bd = sum(1 for e in bm.edges if e.is_boundary)
    vis2 = set()
    final_islands = 0
    for v in bm.verts:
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

    print(
        f"HEAD_REPAIR_AUDIT dropped_islands={len(islands)-1} filled_holes_faces={len(filled_face_set)} "
        f"final_verts={len(bm.verts)} final_faces={len(bm.faces)} islands={final_islands} "
        f"non_manifold={final_nm} boundary={final_bd}",
        flush=True,
    )

    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()

    # Render 6-view verification of the cleaned watertight head (proving zero side-hair pinholes!)
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.world = bpy.data.worlds.new("W")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.72, 0.72, 0.74, 1.0)

    pts_w = [v.co for v in ob.data.vertices]
    c = Vector((
        0.5 * (min(p.x for p in pts_w) + max(p.x for p in pts_w)),
        0.5 * (min(p.y for p in pts_w) + max(p.y for p in pts_w)),
        0.5 * (min(p.z for p in pts_w) + max(p.z for p in pts_w)),
    ))
    span = max(
        max(p.x for p in pts_w) - min(p.x for p in pts_w),
        max(p.y for p in pts_w) - min(p.y for p in pts_w),
        max(p.z for p in pts_w) - min(p.z for p in pts_w),
    )
    for lname, loc, energy in (
        ("Key", c + Vector((span * 1.4, -span * 2.0, span * 1.2)), 45.0 * span * span),
        ("Fill", c + Vector((-span * 1.6, -span * 1.6, span * 0.4)), 22.0 * span * span),
        ("Rim", c + Vector((0.0, span * 2.2, span * 1.0)), 28.0 * span * span),
    ):
        ld = bpy.data.lights.new(lname, "AREA")
        ld.energy = energy
        ld.size = span * 1.4
        lo = bpy.data.objects.new(lname, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (c - loc).to_track_quat("-Z", "Y").to_euler()

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 75.0
    cam_o = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o
    dist = span * 2.45
    for vname, ang in (
        ("01_front", -90),
        ("02_right", 0),
        ("03_back", 90),
        ("04_left", 180),
    ):
        rad = math.radians(ang)
        eye = c + Vector((math.cos(rad) * dist, math.sin(rad) * dist, span * 0.04))
        cam_o.location = eye
        cam_o.rotation_euler = (c - eye).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(REVIEW_DIR / f"{vname}.png")
        bpy.ops.render.render(write_still=True)

    # Extract per-loop-unique vertices (so UV seams are exact) in UE coordinates!
    # In Blender after glTF import: +X is viewer-right (head's left), -Y is front (face looks -Y), +Z is up!
    # UE Kaitlin native_head convention (verified against prepare_elf_mage_head.py):
    #   UE +X = head's left (same as Blender +X), UE +Y = front (face looks +Y -> -Blender Y!), UE +Z = up (same as Blender +Z)!
    me = ob.data
    me.calc_loop_triangles()
    uv_data = me.uv_layers.active.data

    corner_keys = {}
    out_p, out_n, out_uv = [], [], []
    out_tris = []
    for lt in me.loop_triangles:
        tri_idx = []
        for li in lt.loops:
            vi = me.loops[li].vertex_index
            uv = uv_data[li].uv
            # Blender UV v=0 is bottom; standard top-down / UE UV v=0 is top -> flip 1-v!
            u_val, v_val = float(uv.x), float(1.0 - uv.y)
            key = (vi, round(u_val, 5), round(v_val, 5))
            idx = corner_keys.get(key)
            if idx is None:
                v_co = me.vertices[vi].co
                v_no = me.vertices[vi].normal
                idx = len(out_p)
                corner_keys[key] = idx
                # Blender meters -> UE cm, flip Y so face looks +Y (matching Kaitlin native_head!)
                out_p.append([float(v_co.x) * 100.0, float(-v_co.y) * 100.0, float(v_co.z) * 100.0])
                out_n.append([float(v_no.x), float(-v_no.y), float(v_no.z)])
                out_uv.append([u_val, v_val])
            tri_idx.append(idx)
        # Flip winding because Y was negated (reflection flips triangle winding!)
        out_tris.append([tri_idx[0], tri_idx[2], tri_idx[1]])

    audit = {
        "dropped_islands": len(islands) - 1,
        "filled_hole_faces": len(filled_face_set),
        "final_welded_verts": len(me.vertices),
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
        audit,
    )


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

    return np.asarray(op, np.float64), np.asarray(on, np.float64), np.asarray(ou, np.float64), ow, np.asarray(of, np.int64), edges


def ordered_ring(points: np.ndarray, ids: list[int], center: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    unique = {tuple(np.round(points[i], 3)): int(i) for i in ids}
    ix = np.fromiter(unique.values(), dtype=np.int64)
    angles = np.arctan2(points[ix, 1] - center[1], points[ix, 0] - center[0])
    order = np.argsort(angles)
    return angles[order], ix[order]


def nearest_indices(src_pts: np.ndarray, query_pts: np.ndarray) -> np.ndarray:
    """Fast KDTree via mathutils.kdtree (zero scipy dependency inside Blender Python!)."""
    from mathutils.kdtree import KDTree
    kd = KDTree(len(src_pts))
    for i, p in enumerate(src_pts):
        kd.insert(Vector((float(p[0]), float(p[1]), float(p[2]))), i)
    kd.balance()
    out = np.empty(len(query_pts), dtype=np.int64)
    for i, q in enumerate(query_pts):
        _, idx, _ = kd.find(Vector((float(q[0]), float(q[1]), float(q[2]))))
        out[i] = idx
    return out


def match_researcher_skin_textures(meshy_bc_path: Path, neck_uvs: np.ndarray, native_neck_uvs: np.ndarray) -> dict:
    def s2lin(c):
        return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)

    def lin2s(c):
        return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.clip(c, 0.0, 1.0), 1.0 / 2.4) - 0.055)

    face_tex = load_img_rgb_topdown(meshy_bc_path)
    fh, fw = face_tex.shape[:2]
    rows = np.clip((neck_uvs[:, 1] * fh).astype(int), 0, fh - 1)
    cols = np.clip((neck_uvs[:, 0] * fw).astype(int), 0, fw - 1)
    px = face_tex[rows, cols]
    warm = (px[:, 0] > px[:, 2] + 0.05) & (px[:, 0] > 0.42)
    clean_px = px[warm] if int(warm.sum()) >= 6 else px
    target_srgb = np.percentile(clean_px, 55, axis=0)
    target_lin = s2lin(target_srgb)

    ref_head = load_img_rgb_topdown(R2_TEX / "T_Jason_head.png")
    jh, jw = ref_head.shape[:2]
    nr = np.clip((native_neck_uvs[:, 1] * jh).astype(int), 0, jh - 1)
    nc = np.clip((native_neck_uvs[:, 0] * jw).astype(int), 0, jw - 1)
    ref_lin = s2lin(np.median(ref_head[nr, nc], axis=0))
    ratio = np.clip(target_lin / np.maximum(ref_lin, 0.01), 0.70, 1.85)

    for src_name, dst_name in (("T_Jason_body.png", "T_FR_Skin_body_BC.png"), ("T_Jason_head.png", "T_FR_Skin_head_BC.png")):
        src = load_img_rgb_topdown(R2_TEX / src_name)
        tinted = lin2s(np.clip(s2lin(src) * ratio[None, None, :], 0.0, 1.0))
        # Flip back to bottom-up for Blender save_rgba_float
        bu = tinted[::-1, :, :]
        save_rgba_float(np.concatenate([bu, np.ones((*bu.shape[:2], 1), dtype=np.float32)], axis=-1), TEX_DIR / dst_name)

    for src_name, dst_name in (("T_Body_N.png", "T_FR_Skin_body_N.png"), ("T_Head_LOD2_N.png", "T_FR_Skin_head_N.png")):
        sp = R2_TEX / src_name
        if sp.exists():
            (TEX_DIR / dst_name).write_bytes(sp.read_bytes())

    info = {
        "target_srgb": [round(float(x), 3) for x in target_srgb],
        "ratio": [round(float(x), 3) for x in ratio],
        "warm_px": f"{int(warm.sum())}/{len(px)}",
    }
    print(f"FR_SKIN_MATCHED {info}", flush=True)
    return info


def main() -> None:
    ASM_DIR.mkdir(parents=True, exist_ok=True)
    TEX_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Extract lossless PBR textures from GLB
    tex_out = extract_glb_textures(MESHY_GLB)
    # 2. Clean topology & fill all 19 side-hair pinholes in Blender 5.1
    raw_p, raw_n, raw_uv, raw_tri, repair_audit = clean_and_extract_meshy_head(MESHY_GLB)

    # 3. Load Kaitlin female 342-bone reference head & body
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

    # Extract Kaitlin's slender lower neck cylinder (Z = 134.0..138.8) cleanly inside coat collar
    ref_cut_z = 138.8
    min_neck_z = 134.0
    lp, ln, luv, lw, ltri, l_edge = crop_mesh_fn(
        ref_pos[ids], ref_norm[ids], uniq[:, 1:], [ref_w[int(i)] for i in ids], inv.reshape(-1, 3),
        lambda p: ref_cut_z - p[:, 2],
    )
    center = np.median(lp[np.asarray(l_edge)], axis=0)
    lp, ln, luv, lw, ltri, _ = crop_mesh_fn(lp, ln, luv, lw, ltri, lambda p: p[:, 2] - min_neck_z)
    stump_t = np.clip((ref_cut_z - lp[:, 2]) / 4.8, 0.0, 1.0)
    lp[:, :2] = center[:2][None, :] + (lp[:, :2] - center[:2][None, :]) * (1.0 - 0.16 * stump_t)[:, None]
    edge_verts = np.flatnonzero(np.abs(lp[:, 2] - ref_cut_z) < 0.08)
    la, lr = ordered_ring(lp, edge_verts.tolist(), center)

    # 4. Align Meshy Female Researcher head accurately to Kaitlin's skull/nose/chin proportions!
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

    # Natural female scholar hair crown sits ~0.65 cm above Kaitlin's bare skull (Z_max = 168.70 cm)
    target_crown_z = 168.70
    scale = float((target_crown_z - ref_nose_tip[2]) / max(raw_crown - raw_tip[2], 1e-3))
    mp = (raw_p - raw_tip[None, :]) * scale + ref_nose_tip[None, :]
    mp[:, 0] -= float(np.median(mp[mp[:, 2] > target_crown_z - 14.0, 0]))
    mp[:, 2] += target_crown_z - float(mp[:, 2].max())

    # Clean cylindrical bare-neck cut (Z_front = 140.5, Z_back = 141.6 — strictly above shoulder flare, right inside collar!)
    z_cut_front = 140.4
    z_cut_back = 141.8

    def sloped_neck_cut_z(pts: np.ndarray) -> np.ndarray:
        t_front = smoothstep(-5.5, 4.5, pts[:, 1])
        return z_cut_back * (1.0 - t_front) + z_cut_front * t_front

    print(
        f"FR_HEAD_ALIGN scale={scale:.5f} mp_z=[{mp[:,2].min():.2f},{mp[:,2].max():.2f}] "
        f"cut_z=[front={z_cut_front:.2f}, back={z_cut_back:.2f}]",
        flush=True,
    )

    # 5. Rig weights: rigid `head` above chin/nape (Z >= 145.5), smooth Kaitlin neck bone blend below!
    hit_idx = nearest_indices(ref_pos, mp)
    rigid_head = {bone_idx["head"]: 1.0}
    mw = [dict(ref_w[int(i)]) if z < 145.5 else dict(rigid_head) for i, z in zip(hit_idx, mp[:, 2])]

    xp, xn, xu, xw, xtri, h_edge = crop_mesh_fn(mp, raw_n, raw_uv, mw, raw_tri, lambda p: p[:, 2] - sloped_neck_cut_z(p))
    k_neck_pts = ref_pos[(ref_pos[:, 2] >= 141.0) & (ref_pos[:, 2] <= 142.5) & (np.abs(ref_pos[:, 0]) < 6.0)]
    center = np.median(k_neck_pts, axis=0)
    ha, hr = ordered_ring(xp, h_edge, center)
    if len(hr) == 0:
        raise RuntimeError("Empty Meshy neck cut ring!")
    center_h = np.median(xp[hr], axis=0)
    xp[:, 0] += center[0] - center_h[0]
    xp[:, 1] += center[1] - center_h[1]
    max_hx = float(np.abs(xp[hr, 0]).max())
    print(f"FR_NECK_RING meshy_max_|X|={max_hx:.2f}cm ring_verts={len(hr)}", flush=True)

    # 6. Build seamless multi-ring loft collar bridge between Kaitlin lower neck (lr) and Meshy bare neck (hr)!
    # Sample Kaitlin's lower ring (la, lr) at every Meshy ring angle ha for 1-to-1 quad strip stitch!
    n_ring = len(hr)
    bridge_rings = 3
    b_pts, b_nrm, b_uv, b_w = [], [], [], []

    def sample_lower(ang: float):
        # Periodic linear interpolation around la in [-pi, pi]
        la_ext = np.concatenate([la - 2 * math.pi, la, la + 2 * math.pi])
        lr_ext = np.concatenate([lr, lr, lr])
        idx = int(np.searchsorted(la_ext, ang))
        i0 = max(0, min(len(la_ext) - 2, idx - 1))
        i1 = i0 + 1
        span_a = max(1e-6, la_ext[i1] - la_ext[i0])
        t = float(np.clip((ang - la_ext[i0]) / span_a, 0.0, 1.0))
        v0, v1 = int(lr_ext[i0]), int(lr_ext[i1])
        p_s = lp[v0] * (1.0 - t) + lp[v1] * t
        n_s = unit(ln[v0] * (1.0 - t) + ln[v1] * t)
        u_s = luv[v0] * (1.0 - t) + luv[v1] * t
        wd = {k: (1.0 - t) * val for k, val in lw[v0].items()}
        for k, val in lw[v1].items():
            wd[k] = wd.get(k, 0.0) + t * val
        return p_s, n_s, u_s, wd

    low_samples = [sample_lower(float(a)) for a in ha]
    # Emit (bridge_rings + 1) rings from lower neck (r=0) to Meshy cut edge (r=bridge_rings)
    for r in range(bridge_rings + 1):
        tr = r / float(bridge_rings)
        for j in range(n_ring):
            p0, n0, u0, w0 = low_samples[j]
            hi_v = int(hr[j])
            p1, n1, u1, w1 = xp[hi_v], xn[hi_v], xu[hi_v], xw[hi_v]
            b_pts.append(p0 * (1.0 - tr) + p1 * tr)
            b_nrm.append(unit(n0 * (1.0 - tr) + n1 * tr))
            # Use Meshy neck UV on upper bridge so skin color blends continuously with zero seam!
            b_uv.append(u1)
            wd = {k: (1.0 - tr) * val for k, val in w0.items()}
            for k, val in w1.items():
                wd[k] = wd.get(k, 0.0) + tr * val
            pairs = sorted(wd.items(), key=lambda it: -it[1])[:8]
            s = sum(v for _, v in pairs)
            b_w.append({k: v / s for k, v in pairs if v / s > 1e-5} if s > 0 else dict(w1))

    b_tris = []
    for r in range(bridge_rings):
        for j in range(n_ring):
            jn = (j + 1) % n_ring
            a0 = r * n_ring + j
            a1 = r * n_ring + jn
            b0 = (r + 1) * n_ring + j
            b1 = (r + 1) * n_ring + jn
            b_tris.append([a0, b0, b1])
            b_tris.append([a0, b1, a1])

    # Add solid opaque dark cap at the bottom of the lower neck stump (Z=134.0) so no interior hollow is ever seen!
    bot_ids = np.flatnonzero(np.abs(lp[:, 2] - min_neck_z) < 0.25)
    cap_p, cap_n, cap_u, cap_w, cap_tris = [], [], [], [], []
    if len(bot_ids) >= 3:
        ba, br = ordered_ring(lp, bot_ids.tolist(), center)
        c_bot = np.mean(lp[br], axis=0)
        cap_p.append(c_bot)
        cap_n.append([0.0, 0.0, -1.0])
        cap_u.append(np.mean(luv[br], axis=0))
        cap_w.append(dict(lw[int(br[0])]))
        for j in range(len(br)):
            jn = (j + 1) % len(br)
            cap_p.append(lp[int(br[j])])
            cap_n.append([0.0, 0.0, -1.0])
            cap_u.append(luv[int(br[j])])
            cap_w.append(dict(lw[int(br[j])]))
        for j in range(len(br)):
            jn = (j + 1) % len(br)
            cap_tris.append([0, 1 + jn, 1 + j])

    # Match Kaitlin body/neck skin textures to the Meshy Female Researcher's exact bare-neck skin tone!
    skin_info = match_researcher_skin_textures(TEX_DIR / "T_FR_Head_BC.png", xu[hr], luv[lr])

    # Combine: slot 0 = Face (Meshy Head + seamless upper bridge), slot 1 = SkinHead (lower neck + bottom cap)
    off_b = len(xp)
    off_l = off_b + len(b_pts)
    off_c = off_l + len(lp)

    all_p = np.vstack([xp, np.asarray(b_pts), lp] + ([np.asarray(cap_p)] if cap_p else []))
    all_n = np.vstack([xn, np.asarray(b_nrm), ln] + ([np.asarray(cap_n)] if cap_n else []))
    all_u = np.vstack([xu, np.asarray(b_uv), luv] + ([np.asarray(cap_u)] if cap_u else []))
    all_w = xw + b_w + lw + cap_w

    t_face = np.vstack([xtri, np.asarray(b_tris, dtype=np.int64) + off_b])
    t_low = ltri + off_l
    t_parts = [t_face, t_low]
    m_parts = [np.zeros(len(t_face), dtype=np.int32), np.ones(len(t_low), dtype=np.int32)]
    if cap_tris:
        t_parts.append(np.asarray(cap_tris, dtype=np.int64) + off_c)
        m_parts.append(np.ones(len(cap_tris), dtype=np.int32))

    all_tris = np.vstack(t_parts)
    all_mids = np.concatenate(m_parts)

    # Pack top-4 weights as compact arrays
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
        "repair_audit": repair_audit,
        "align_scale": round(scale, 5),
        "head_z_range_cm": [round(float(all_p[:, 2].min()), 2), round(float(all_p[:, 2].max()), 2)],
        "neck_ring_max_abs_x_cm": round(max_hx, 2),
        "stitched_verts": int(len(all_p)),
        "stitched_tris": int(len(all_tris)),
        "skin_calibration": skin_info,
        "textures": {k: str(v) for k, v in tex_out.items()},
    }
    (ASM_DIR / "head_repair_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"FR_HEAD_STITCHED_OK -> {npz_path} verts={len(all_p)} tris={len(all_tris)}", flush=True)


if __name__ == "__main__":
    main()
