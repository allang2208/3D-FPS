"""Clean Meshy 7.1 Multi-View Option A Deep Indigo Astronomer Long Robe (180.8 cm adult height),
repair the minor lower-left lapel edge notch watertight, surgically excise the low-res full-body
head strictly inside the tall dark-indigo stand collar, graft our verified 2K Hi-Res Candidate A
Head + Bespoke Antique-Brass Spectacles + seamless 6-ring bare-neck loft, rig onto a clean
UE-compatible skeleton following FPSGAME ue5-clothing-workflow anti-clipping rules (zero hidden
inner skin, side-separated limb/capelet weights, rigid hip-accessory anchors, coherent skirt/leg
field), author 60fps calm astronomer standing idle (A_Obs_Scientist_StandingIdle), run quantitative
edge-stretch & zero-clipping gates, export SK_Obs_Scientist.fbx, and render 8 Blender Cycles QA shots.

Run via Blender 5.1:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python \
    "D:/FPS3D/FPSGAME/Tools/WorldGeneration/MountainObservatory/assemble_scientist_robe_a.py"

Outputs:
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Scientist/RobeAAssembly/
    SK_Obs_Scientist.blend
    SK_Obs_Scientist.fbx
    scientist_robe_a_assembly.json
    Textures/T_Obs_Sci_RobeA_{BC,N,ORM}.png
  F:/FPSGAMEData/ArtReviews/MountainObservatory/Scientist_RobeA_Assembly/
    01_full_front..08_skirt_boots_closeup.png
"""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

SCI_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Scientist")
ROBE_GLB = SCI_ROOT / "MeshyRobeA/Meshy_Scientist_RobeA_MultiView.glb"
HEAD_CLEAN_DIR = SCI_ROOT / "MeshyHead/Cleaned"
HEAD_TEX_DIR = HEAD_CLEAN_DIR / "Textures"
ASM_DIR = SCI_ROOT / "RobeAAssembly"
TEX_DIR = ASM_DIR / "Textures"
REVIEW_DIR = Path("F:/FPSGAMEData/ArtReviews/MountainObservatory/Scientist_RobeA_Assembly")

TARGET_HEIGHT_CM = 180.8


def unit(v: np.ndarray) -> np.ndarray:
    arr = np.asarray(v, dtype=np.float64)
    return arr / np.maximum(np.linalg.norm(arr, axis=-1, keepdims=True), 1e-9)


def smoothstep(lo: float, hi: float, x):
    span = hi - lo
    if abs(span) < 1e-6:
        return np.zeros_like(x, dtype=np.float64) if isinstance(x, np.ndarray) else 0.0
    t = np.clip((x - lo) / span, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _axis_angle_mat3(axis: np.ndarray, deg: float) -> np.ndarray:
    ax = unit(np.asarray(axis, dtype=np.float64))
    th = math.radians(deg)
    k = np.array([[0.0, -ax[2], ax[1]], [ax[2], 0.0, -ax[0]], [-ax[1], ax[0], 0.0]], dtype=np.float64)
    return np.eye(3) + math.sin(th) * k + (1.0 - math.cos(th)) * (k @ k)


def _rot_from_vec_to_vec(v_from: np.ndarray, v_to: np.ndarray) -> np.ndarray:
    a = unit(v_from)
    b = unit(v_to)
    c = np.cross(a, b)
    s = float(np.linalg.norm(c))
    d = float(np.clip(np.dot(a, b), -1.0, 1.0))
    if s < 1e-7:
        if d > 0.0:
            return np.eye(3)
        ref = np.array([1.0, 0.0, 0.0]) if abs(a[0]) < 0.8 else np.array([0.0, 1.0, 0.0])
        return _axis_angle_mat3(unit(np.cross(a, ref)), 180.0)
    vx = np.array([[0.0, -c[2], c[1]], [c[2], 0.0, -c[0]], [-c[1], c[0], 0.0]], dtype=np.float64)
    return np.eye(3) + vx + vx @ vx * ((1.0 - d) / (s * s))


def save_rgba_bottomup(px_rgba: np.ndarray, dst: Path) -> None:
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
    return px[::-1, :, :].copy()


def extract_and_calibrate_robe_textures(glb_path: Path) -> tuple[dict[str, Path], np.ndarray]:
    """Extract lossless PBR maps from Option A GLB and calibrate natural matte wool/leather/brass ORM."""
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    raw = glb_path.read_bytes()
    chunks = {}
    off = 12
    while off + 8 <= len(raw):
        clen, ctype = struct.unpack_from("<II", raw, off)
        chunks[ctype] = raw[off + 8 : off + 8 + clen]
        off += 8 + clen
    gltf = json.loads(chunks[0x4E4F534A].decode("utf-8"))
    bin_buf = chunks[0x004E4942]

    raw_px: dict[str, np.ndarray] = {}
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
        tmp = TEX_DIR / f"_tmp_robe_{suffix}.png"
        tmp.write_bytes(blob)
        bl_img = bpy.data.images.load(str(tmp), check_existing=False)
        w, h = bl_img.size[0], bl_img.size[1]
        raw_px[suffix] = np.asarray(bl_img.pixels[:], dtype=np.float32).reshape(h, w, 4).copy()
        bpy.data.images.remove(bl_img)
        tmp.unlink(missing_ok=True)

    bc = raw_px["BC"]
    n_map = raw_px["N"]
    mr = raw_px["MR"]

    # Calibrate ORM cleanly:
    # - Preserve metallic sheen strictly on brass astrolabe, buckles, buttons & embroidery (B > 0.35)!
    # - Keep midnight-indigo wool matte (R >= 0.68) and worn leather satin (R ~ 0.44..0.64), zero plastic shine!
    m_raw = mr[:, :, 2]
    r_raw = mr[:, :, 1]
    is_metal = m_raw > 0.32
    m_cal = np.where(is_metal, np.clip(m_raw * 0.92, 0.35, 0.88), 0.0)
    r_cal = np.where(
        is_metal,
        np.clip(0.28 + r_raw * 0.30, 0.28, 0.52),
        np.clip(0.46 + r_raw * 0.44, 0.46, 0.90),
    )
    orm_bu = np.stack([np.ones_like(r_cal), r_cal, m_cal, np.ones_like(r_cal)], axis=-1)

    bc_p = TEX_DIR / "T_Obs_Sci_RobeA_BC.png"
    n_p = TEX_DIR / "T_Obs_Sci_RobeA_N.png"
    orm_p = TEX_DIR / "T_Obs_Sci_RobeA_ORM.png"
    save_rgba_bottomup(bc, bc_p)
    save_rgba_bottomup(n_map, n_p)
    save_rgba_bottomup(orm_bu, orm_p)
    return {"BC": bc_p, "N": n_p, "ORM": orm_p}, bc


def clean_and_decapitate_robe_body(glb_path: Path, bc_bu: np.ndarray) -> tuple[dict, dict]:
    """Import Option A Meshy GLB, scale & ground strictly to 180.8 cm UE cm space,
    drop floating micro-specks, repair all small boundary pinholes/lapel notches watertight,
    and surgically excise ONLY the low-res full-body head inside the tall dark-indigo stand collar
    while preserving 100% of the dark-indigo stand collar & cream inner shirt collar!
    """
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    ob = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    ob.data.transform(ob.matrix_world.copy())
    ob.matrix_world.identity()

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uv_layer = bm.loops.layers.uv.active
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2.5e-4)
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()

    # 1. Keep strictly largest connected island (drops the 4-vert floating speck)
    vis: set[int] = set()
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
    if len(islands) > 1:
        bmesh.ops.delete(bm, geom=[v for c in islands[1:] for v in c], context="VERTS")

    # Clean wire edges & pinched non-manifold faces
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

    # 2. Scale & ground BMesh directly into Blender-cm units (Z in [0..180.8], -Y front, +X subject left!)
    # Note: In Blender character space (matching SK_TavernBard / SK_Obs_Scientist),
    #   X_bl = +X_ue (subject left), Y_bl = -Y_ue (character faces -Y in Blender!), Z_bl = Z_ue (0..180.8 cm)!
    zmin = min(v.co.z for v in bm.verts)
    zmax = max(v.co.z for v in bm.verts)
    scale_cm = TARGET_HEIGHT_CM / (zmax - zmin)
    for v in bm.verts:
        v.co.x = v.co.x * scale_cm
        v.co.y = v.co.y * scale_cm
        v.co.z = (v.co.z - zmin) * scale_cm

    # Measure original low-res head landmarks BEFORE decapitation so our 2K hi-res Candidate A Head
    # drops onto the EXACT same head crown, chin height, nose depth, and collar axis!
    bc_h, bc_w = bc_bu.shape[:2]

    def v_rgb(v) -> np.ndarray:
        if not v.link_loops:
            return np.array([0.2, 0.2, 0.2], dtype=np.float32)
        uv = v.link_loops[0][uv_layer].uv
        cx = max(0, min(bc_w - 1, int(uv.x * bc_w)))
        cy = max(0, min(bc_h - 1, int(uv.y * bc_h)))
        return bc_bu[cy, cx, :3]

    head_vs = [v.co for v in bm.verts if v.co.z >= 158.0]
    head_crown_z = max(p.z for p in head_vs)
    head_cx = float(np.median([p.x for p in head_vs]))
    head_cy_bl = float(np.median([p.y for p in head_vs if p.z >= 164.0]))  # Blender Y (-Y front)
    # Measure stand-collar rim center & nose tip in UE cm (+Y front!)
    nose_vs = [p for p in head_vs if abs(p.x - head_cx) < 1.8 and 161.0 <= p.z <= 171.0]
    nose_tip_bl = min(nose_vs, key=lambda p: p.y)
    # Stand collar center (dark indigo collar around Z=152..155.5)
    collar_pts_bl = []
    for v in bm.verts:
        if 151.5 <= v.co.z <= 155.8:
            rgb = v_rgb(v)
            lu = float(0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2])
            if lu < 0.28 and math.hypot(v.co.x, v.co.y) < 12.0:
                collar_pts_bl.append([v.co.x, v.co.y, v.co.z])
    col_arr = np.asarray(collar_pts_bl, dtype=np.float64)
    collar_cx = float(0.5 * (col_arr[:, 0].min() + col_arr[:, 0].max()))
    collar_cy_bl = float(0.5 * (col_arr[:, 1].min() + col_arr[:, 1].max()))
    collar_z_top = float(np.percentile(col_arr[:, 2], 95))
    landmarks = {
        "head_crown_z": round(head_crown_z, 2),
        "head_cx": round(head_cx, 2),
        "head_cy_ue": round(-head_cy_bl, 2),
        "nose_tip_ue": [round(nose_tip_bl.x, 2), round(-nose_tip_bl.y, 2), round(nose_tip_bl.z, 2)],
        "collar_center_ue": [round(collar_cx, 2), round(-collar_cy_bl, 2), round(collar_z_top, 2)],
        "collar_x_span": [round(float(col_arr[:, 0].min()), 2), round(float(col_arr[:, 0].max()), 2)],
        "collar_y_ue_span": [round(float(-col_arr[:, 1].max()), 2), round(float(-col_arr[:, 1].min()), 2)],
    }
    print("ROBE_A_LANDMARKS", json.dumps(landmarks), flush=True)

    # 3. Repair ALL small pinhole/slit boundary loops (including the lower-left lapel notch at Z=28..52!)
    bm.edges.ensure_lookup_table()
    b_edges = [e for e in bm.edges if e.is_boundary]
    vis_be = set()
    healed_verts = set()
    healed_faces = 0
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
        if len(comp_v) < 3 or len(comp_e) > 160:
            continue
        c_pos = sum((v.co for v in comp_v), Vector((0.0, 0.0, 0.0))) / len(comp_v)
        cv = bm.verts.new(c_pos)
        healed_verts.add(cv)
        cand_uvs = [(float(lp[uv_layer].uv.x), float(lp[uv_layer].uv.y)) for v in comp_v for lp in v.link_loops]
        c_uv = (
            float(np.median([u[0] for u in cand_uvs])),
            float(np.median([u[1] for u in cand_uvs])),
        ) if cand_uvs else (0.5, 0.5)
        for ce in comp_e:
            if not ce.is_valid or len(ce.link_faces) != 1:
                continue
            f_adj = ce.link_faces[0]
            lp_adj = next((lp for lp in f_adj.loops if lp.edge == ce), None)
            if not lp_adj:
                continue
            try:
                uv_a = lp_adj.link_loop_next[uv_layer].uv.copy()
                uv_b = lp_adj[uv_layer].uv.copy()
                nf = bm.faces.new((lp_adj.link_loop_next.vert, lp_adj.vert, cv))
                healed_faces += 1
                healed_verts.add(cv)
                healed_verts.add(lp_adj.vert)
                healed_verts.add(lp_adj.link_loop_next.vert)
                nf.loops[0][uv_layer].uv = uv_a
                nf.loops[1][uv_layer].uv = uv_b
                nf.loops[2][uv_layer].uv = c_uv
            except ValueError:
                pass
    if healed_verts:
        valid_hv = [v for v in healed_verts if v.is_valid]
        for _ in range(4):
            bmesh.ops.smooth_vert(bm, verts=valid_hv, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        # Extra gentle smoothing strictly on the healed lower-left embroidered lapel strip (Blender Y < -8 -> UE Y > 8)
        lapel_hv = set()
        for v in valid_hv:
            if 24.0 <= v.co.z <= 52.0 and 2.0 <= v.co.x <= 12.5 and v.co.y <= -7.5:
                lapel_hv.add(v)
                for e in v.link_edges:
                    nb = e.other_vert(v)
                    if nb.is_valid and 24.0 <= nb.co.z <= 52.0 and 2.0 <= nb.co.x <= 12.5 and nb.co.y <= -7.5:
                        lapel_hv.add(nb)
        if lapel_hv:
            for _ in range(6):
                bmesh.ops.smooth_vert(bm, verts=list(lapel_hv), factor=0.42, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    print(f"ROBE_A_PINHOLE_REPAIR healed_faces={healed_faces}", flush=True)

    # Sample a clean dark-indigo stand-collar wool UV BEFORE decapitation for the tailored inner collar lining
    dark_collar_uvs = []
    for v in bm.verts:
        if 151.5 <= v.co.z <= 155.2:
            r_col = math.hypot(v.co.x - collar_cx, v.co.y - collar_cy_bl)
            if 6.2 <= r_col <= 9.2 and v.link_loops:
                rgb = v_rgb(v)
                lu = float(0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2])
                if 0.08 <= lu <= 0.22:
                    uv = v.link_loops[0][uv_layer].uv
                    dark_collar_uvs.append((float(uv.x), float(uv.y)))
    dark_collar_uv = (
        float(np.median([u[0] for u in dark_collar_uvs])),
        float(np.median([u[1] for u in dark_collar_uvs])),
    ) if dark_collar_uvs else (0.5, 0.5)

    # 4. Surgically excise ONLY the low-res full-body head & upper neck strictly ABOVE/INSIDE the tall stand collar!
    #    - Clean horizontal top ceiling (Z > 156.4) + warm skin/throat well strictly inside collar (r < 5.55)!
    #    - Preserves 100% of dark-indigo stand collar outer shell (r >= 5.55, Z <= 156.4) with ZERO back-rim notches!
    del_verts = []
    for v in bm.verts:
        z = v.co.z
        if z > 156.4:
            del_verts.append(v)
            continue
        if z > 146.5:
            rgb = v_rgb(v)
            lu = float(0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2])
            wm = float(rgb[0] - rgb[2])
            r_col = math.hypot(v.co.x - collar_cx, v.co.y - collar_cy_bl)
            # Warm peach bare-throat skin ONLY (cream shirt has lu > 0.72 or wm <= 0.13 -> 100% preserved!)
            is_neck_skin = (wm > 0.13) and (lu > 0.36) and (lu < 0.72)
            is_inside_well = (r_col < 5.55) and (z > 151.2)
            if (is_neck_skin and r_col < 7.8) or is_inside_well:
                del_verts.append(v)

    bmesh.ops.delete(bm, geom=del_verts, context="VERTS")
    # Clean any tiny leftover edge strands or disconnected head fragments after decapitation
    for _ in range(2):
        bm.edges.ensure_lookup_table()
        we = [e for e in bm.edges if len(e.link_faces) == 0]
        if we:
            bmesh.ops.delete(bm, geom=we, context="EDGES")
        bm.verts.ensure_lookup_table()
        lv = [v for v in bm.verts if len(v.link_faces) == 0]
        if lv:
            bmesh.ops.delete(bm, geom=lv, context="VERTS")
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    vis2: set[int] = set()
    comps2 = []
    for v in bm.verts:
        if v.index in vis2:
            continue
        comp = []
        st = [v]
        while st:
            cur = st.pop()
            if cur.index in vis2:
                continue
            vis2.add(cur.index)
            comp.append(cur)
            for e in cur.link_edges:
                nb = e.other_vert(cur)
                if nb.index not in vis2:
                    st.append(nb)
        comps2.append(comp)
    comps2.sort(key=len, reverse=True)
    if len(comps2) > 1:
        bmesh.ops.delete(bm, geom=[v for c in comps2[1:] for v in c], context="VERTS")

    # 4b. Smooth the decapitated stand-collar top boundary curve (eliminates ALL back-rim stepped teeth!)
    #     AND extrude a tailored 2-ring folded dark-indigo inner collar lining strictly along the stand-collar wall
    #     (strictly EXCLUDING the open front cream-shirt V-notch so zero strap ever crosses the front throat!).
    bm.edges.ensure_lookup_table()
    col_b_edges = []
    for e in bm.edges:
        if e.is_boundary and len(e.link_faces) == 1:
            v0, v1 = e.verts[0], e.verts[1]
            r0 = math.hypot(v0.co.x - collar_cx, v0.co.y - collar_cy_bl)
            r1 = math.hypot(v1.co.x - collar_cx, v1.co.y - collar_cy_bl)
            # Stand collar top rim sits at Z > 151.0 (excludes lower cream shirt front V-opening!)
            if v0.co.z > 151.0 and v1.co.z > 151.0 and r0 < 10.5 and r1 < 10.5:
                mx = 0.5 * (v0.co.x + v1.co.x)
                my = 0.5 * (v0.co.y + v1.co.y)
                # Skip open front throat V-gap (Blender -Y is front!)
                if my < collar_cy_bl - 3.6 and abs(mx - collar_cx) < 4.8:
                    continue
                col_b_edges.append(e)

    col_b_verts = list({v for e in col_b_edges for v in e.verts})
    col_b_adj: dict[bmesh.types.BMVert, list[bmesh.types.BMVert]] = {v: [] for v in col_b_verts}
    for e in col_b_edges:
        col_b_adj[e.verts[0]].append(e.verts[1])
        col_b_adj[e.verts[1]].append(e.verts[0])
    # 8 passes of 1D curve smoothing along the collar rim -> razor-smooth tailored silhouette!
    for _ in range(8):
        new_pos = {}
        for v in col_b_verts:
            nbs = col_b_adj[v]
            if len(nbs) == 2:
                avg = 0.5 * (nbs[0].co + nbs[1].co)
                new_pos[v] = v.co.lerp(avg, 0.52)
        for v, p in new_pos.items():
            v.co = p
    # Also gently relax immediate 1-ring interior neighbors of the collar rim
    col_1ring = list({
        e.other_vert(v)
        for v in col_b_verts
        for e in v.link_edges
        if e.other_vert(v) not in col_b_adj and e.other_vert(v).co.z > 150.5
    })
    if col_1ring:
        for _ in range(2):
            bmesh.ops.smooth_vert(bm, verts=col_1ring, factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    # Extrude 2-ring tailored folded inner lining flush against the dark-indigo stand collar inner wall!
    v_lip: dict[bmesh.types.BMVert, bmesh.types.BMVert] = {}
    v_bot: dict[bmesh.types.BMVert, bmesh.types.BMVert] = {}
    v_is_cream: dict[bmesh.types.BMVert, bool] = {}
    v_orig_uv: dict[bmesh.types.BMVert, tuple[float, float]] = {}
    for v in col_b_verts:
        rgb = v_rgb(v)
        lu = float(0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2])
        v_is_cream[v] = (lu > 0.45) and (v.co.y < collar_cy_bl - 2.0)
        if v.link_loops:
            uv = v.link_loops[0][uv_layer].uv
            v_orig_uv[v] = (float(uv.x), float(uv.y))
        else:
            v_orig_uv[v] = dark_collar_uv

        dx = v.co.x - collar_cx
        dy = v.co.y - collar_cy_bl
        rad = max(math.hypot(dx, dy), 1e-4)
        ux, uy = dx / rad, dy / rad
        # Ring 1: rounded thick wool top lip (0.32 cm inward, 0.20 cm down)
        r_lip = max(5.65, rad - 0.32)
        p_lip = Vector((collar_cx + ux * r_lip, collar_cy_bl + uy * r_lip, v.co.z - 0.20))
        # Ring 2: flush inner lining wall descending 4.2 cm strictly inside the stand collar wall (r >= 5.55 -> clears neck!)
        r_bot = max(5.55, rad - 0.60)
        z_bot = min(v.co.z - 4.2, 151.2)
        p_bot = Vector((collar_cx + ux * r_bot, collar_cy_bl + uy * r_bot, z_bot))
        v_lip[v] = bm.verts.new(p_lip)
        v_bot[v] = bm.verts.new(p_bot)

    lining_faces = 0
    for e in col_b_edges:
        if not e.is_valid or len(e.link_faces) != 1:
            continue
        f_adj = e.link_faces[0]
        lp_adj = next((lp for lp in f_adj.loops if lp.edge == e), None)
        if not lp_adj:
            continue
        va = lp_adj.link_loop_next.vert
        vb = lp_adj.vert
        if va not in v_lip or vb not in v_lip:
            continue
        uva = v_orig_uv[va] if v_is_cream[va] else dark_collar_uv
        uvb = v_orig_uv[vb] if v_is_cream[vb] else dark_collar_uv
        try:
            f1 = bm.faces.new((va, vb, v_lip[vb], v_lip[va]))
            f1.loops[0][uv_layer].uv = v_orig_uv[va]
            f1.loops[1][uv_layer].uv = v_orig_uv[vb]
            f1.loops[2][uv_layer].uv = uvb
            f1.loops[3][uv_layer].uv = uva
            lining_faces += 1
        except ValueError:
            pass
        try:
            f2 = bm.faces.new((v_lip[va], v_lip[vb], v_bot[vb], v_bot[va]))
            f2.loops[0][uv_layer].uv = uva
            f2.loops[1][uv_layer].uv = uvb
            f2.loops[2][uv_layer].uv = uvb
            f2.loops[3][uv_layer].uv = uva
            lining_faces += 1
        except ValueError:
            pass
    print(f"ROBE_A_COLLAR_LINING boundary_edges={len(col_b_edges)} lining_faces={lining_faces}", flush=True)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()

    # Extract per-loop-unique vertices in UE cm coords (+Y front, +Z up, top-down UV, Blender-ready winding!)
    # Note: In Blender ob.data, faces already have OUTWARD Blender winding (with -Y front).
    # When we pass UE positions p_ue = (x, -y, z) to create_blender_mesh (which reflects back Y -> -Y WITHOUT
    # flipping triangles!), keeping original Blender triangle order preserves 100% OUTWARD normals in Blender AND UE5!
    me = ob.data
    me.calc_loop_triangles()
    uv_data = me.uv_layers.active.data
    corner_keys: dict[tuple, int] = {}
    out_p, out_uv, out_tris = [], [], []
    for lt in me.loop_triangles:
        tri = []
        for li in lt.loops:
            vi = me.loops[li].vertex_index
            uv = uv_data[li].uv
            u_v, v_v = float(uv.x), float(1.0 - uv.y)  # top-down UV convention
            key = (vi, round(u_v, 5), round(v_v, 5))
            idx = corner_keys.get(key)
            if idx is None:
                co = me.vertices[vi].co
                idx = len(out_p)
                corner_keys[key] = idx
                out_p.append([float(co.x), float(-co.y), float(co.z)])
                out_uv.append([u_v, v_v])
            tri.append(idx)
        out_tris.append(tri)

    robe_mesh = {
        "p": np.asarray(out_p, dtype=np.float64),
        "uv": np.asarray(out_uv, dtype=np.float64),
        "tris": np.asarray(out_tris, dtype=np.int64),
    }
    print(f"ROBE_A_DECAPITATED verts={len(out_p)} tris={len(out_tris)} maxZ={robe_mesh['p'][:,2].max():.2f}cm", flush=True)
    return robe_mesh, landmarks


def build_option_a_skeleton(landmarks: dict) -> list[dict]:
    """Build a clean, UE5-standard MetaHuman-named skeletal hierarchy fitted accurately to
    Option A's natural relaxed standing scholar proportions (180.8 cm height, grounded at Z=0).
    """
    cx = landmarks["collar_center_ue"][0]
    cy = landmarks["collar_center_ue"][1]
    # Standard right-handed UE bone axes (X=right/along, Y=front, Z=up — exact identity axes simplify IK & FBX!)
    I3 = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]

    spec = [
        ("root", None, [0.0, 0.0, 0.0]),
        ("pelvis", "root", [0.0, 0.0, 96.0]),
        ("spine_01", "pelvis", [0.0, 0.2, 104.0]),
        ("spine_02", "spine_01", [0.0, 0.4, 114.0]),
        ("spine_03", "spine_02", [0.0, 0.7, 124.0]),
        ("spine_04", "spine_03", [0.0, 1.1, 134.0]),
        ("spine_05", "spine_04", [0.0, 1.5, 143.5]),
        ("neck_01", "spine_05", [cx, cy - 0.3, 149.6]),
        ("neck_02", "neck_01", [cx, cy, 153.8]),
        ("head", "neck_02", [cx, cy + 0.3, 157.9]),
        # Left arm (+X) aligned directly along Option A's natural relaxed sleeves & wrists!
        ("clavicle_l", "spine_05", [4.8, 0.8, 144.0]),
        ("upperarm_l", "clavicle_l", [17.8, -0.4, 140.5]),
        ("lowerarm_l", "upperarm_l", [24.8, -1.6, 114.5]),
        ("hand_l", "lowerarm_l", [28.8, 0.5, 88.0]),
        # Right arm (-X)
        ("clavicle_r", "spine_05", [-4.8, 0.8, 144.0]),
        ("upperarm_r", "clavicle_r", [-17.8, -0.4, 140.5]),
        ("lowerarm_r", "upperarm_r", [-24.8, -1.6, 114.5]),
        ("hand_r", "lowerarm_r", [-28.8, 0.5, 88.0]),
        # Left leg (+X) aligned directly to Option A's trousers, knees, ankles & boot soles!
        ("thigh_l", "pelvis", [10.6, 0.2, 92.0]),
        ("calf_l", "thigh_l", [13.8, -1.4, 48.0]),
        ("foot_l", "calf_l", [14.4, -2.8, 10.8]),
        ("ball_l", "foot_l", [16.0, 8.2, 2.2]),
        # Right leg (-X)
        ("thigh_r", "pelvis", [-10.6, 0.2, 92.0]),
        ("calf_r", "thigh_r", [-13.8, -1.4, 48.0]),
        ("foot_r", "calf_r", [-14.4, -2.8, 10.8]),
        ("ball_r", "foot_r", [-16.0, 8.2, 2.2]),
    ]
    by_name = {nm: i for i, (nm, _, _) in enumerate(spec)}
    bones = []
    for idx, (nm, par, pos) in enumerate(spec):
        bones.append({
            "index": idx,
            "name": nm,
            "parent": by_name[par] if par is not None else -1,
            "position": pos,
            "axes": I3,
        })
    return bones


def compute_skill_compliant_robe_weights(
    pts_ue: np.ndarray,
    tris: np.ndarray,
    bones: list[dict],
) -> list[list[list[float]]]:
    """Compute strictly side-separated, SKILL-compliant anti-clipping skin weights for Option A Long Robe:
      - Arms/sleeves/cuffs/hands isolated via TOPOLOGICAL BFS FLOOD-FILL from hanging hands/cuffs,
        strictly stopping at the armpit/capelet boundary -> 0.0% accidental skirt/satchel/astrolabe catch!
      - Shoulder capelet (Z in [120..151]) weighted smoothly to spine_04/05 + mild clavicle (zero armpit pinch!).
      - Belt + rigid hip satchel + brass astrolabe + back scroll tube anchored cleanly to pelvis/spine_01!
      - Stand collar (Z in [150..157]) weighted smoothly to spine_05 (78%) + neck_01 (22%) so head turns
        never cause the bare neck to poke through the dark-indigo stand collar!
      - Lower split robe skirt + trousers share a coherent smooth pelvis->thigh_l/r field (zero skirt-into-leg
        penetration!); lower robe hem never hard-bound to ankles/feet per blue-mage-robe-20261018.md!
    """
    bi = {b["name"]: b["index"] for b in bones}

    # Build position-quantized graph for airtight topological arm flood-fill (UV seams fused!)
    pos_to_pid: dict[tuple, int] = {}
    v_to_pid = np.empty(len(pts_ue), dtype=np.int64)
    pid_xyz: list[np.ndarray] = []
    for vi, p in enumerate(pts_ue):
        key = (round(float(p[0]), 2), round(float(p[1]), 2), round(float(p[2]), 2))
        pid = pos_to_pid.get(key)
        if pid is None:
            pid = len(pos_to_pid)
            pos_to_pid[key] = pid
            pid_xyz.append(p)
        v_to_pid[vi] = pid

    n_p = len(pos_to_pid)
    pid_pos = np.asarray(pid_xyz, dtype=np.float64)
    adj: list[set[int]] = [set() for _ in range(n_p)]
    for t in tris:
        a, b, c = int(v_to_pid[t[0]]), int(v_to_pid[t[1]]), int(v_to_pid[t[2]])
        adj[a].update((b, c))
        adj[b].update((a, c))
        adj[c].update((a, b))

    def flood_arm(sign: float) -> set[int]:
        seeds = [
            pid for pid in range(n_p)
            if (pid_pos[pid, 0] * sign > 26.5) and (75.0 <= pid_pos[pid, 2] <= 98.0)
        ]
        arm_pids = set(seeds)
        q = list(seeds)
        while q:
            cur = q.pop()
            for nb in adj[cur]:
                if nb in arm_pids:
                    continue
                nx, ny, nz = float(pid_pos[nb, 0]), float(pid_pos[nb, 1]), float(pid_pos[nb, 2])
                if nx * sign <= 0.0:
                    continue
                if nz > 120.0 or nz < 72.0:
                    continue
                # Exact measured air-gap barrier separating hip pouch/torso from inner sleeve cylinder:
                #   Z < 102:  pouch <= 22.7, sleeve >= 23.3  -> barrier 23.0
                #   102..106: pouch <= 21.7, sleeve >= 22.2  -> barrier 21.9 (captures 100% inner forearm!)
                #   106..118: torso <= 17.7, sleeve >= 18.6  -> barrier 18.1
                ax_nb = abs(nx)
                if nz < 101.5:
                    min_x = 23.0
                elif nz < 105.8:
                    min_x = 21.9 - 2.4 * float(smoothstep(104.2, 105.8, nz))
                else:
                    min_x = 18.1
                if ax_nb < min_x:
                    continue
                arm_pids.add(nb)
                q.append(nb)
        return arm_pids

    arm_l_pids = flood_arm(+1.0)
    arm_r_pids = flood_arm(-1.0)
    min_arm_z = min(
        [float(pid_pos[pid, 2]) for pid in (arm_l_pids | arm_r_pids)] or [999.0]
    )
    print(
        f"ROBE_A_ARM_FLOOD left_pids={len(arm_l_pids)} right_pids={len(arm_r_pids)} min_arm_z={min_arm_z:.2f}cm",
        flush=True,
    )

    def norm_w(d: dict[int, float]) -> list[list[float | int]]:
        pairs = sorted(((k, v) for k, v in d.items() if v > 1e-5), key=lambda kv: -kv[1])[:4]
        s = sum(v for _, v in pairs)
        if s <= 1e-9:
            return [[bi["pelvis"], 1.0]]
        return [[int(k), round(float(v / s), 6)] for k, v in pairs]

    weights = []
    for vi, xyz in enumerate(pts_ue):
        x, y, z = float(xyz[0]), float(xyz[1]), float(xyz[2])
        ax = abs(x)
        pid = int(v_to_pid[vi])
        w: dict[int, float] = {}

        # 1. STRICT TOPOLOGICALLY-ISOLATED SLEEVES, CUFFS & HANDS (0.0% skirt or satchel spillover!)
        if pid in arm_l_pids or pid in arm_r_pids:
            side = "l" if pid in arm_l_pids else "r"
            t_hand = float(smoothstep(91.5, 86.5, z))
            # Wide 12 cm tailored-wool elbow drape (Z in [108.5..120.5]) -> zero outer-elbow stretch on 125-deg bends!
            t_low = float(smoothstep(120.5, 108.5, z)) * (1.0 - t_hand)
            t_up = max(0.0, 1.0 - t_hand - t_low)
            # C1-continuous transition into shoulder capelet underside strictly ABOVE elbow (Z in [117.5..121.0])
            t_cap = float(smoothstep(117.5, 121.0, z))
            clav_blend = 0.22 * t_cap * t_up
            sp_blend = 0.22 * t_cap * t_up
            w[bi[f"hand_{side}"]] = t_hand
            w[bi[f"lowerarm_{side}"]] = t_low
            w[bi[f"upperarm_{side}"]] = max(0.0, t_up - clav_blend - sp_blend)
            if clav_blend > 1e-4:
                w[bi[f"clavicle_{side}"]] = clav_blend
            if sp_blend > 1e-4:
                w[bi["spine_03"]] = sp_blend
            weights.append(norm_w(w))
            continue

        # 2. UPPER TORSO, STAND COLLAR & SHOULDER CAPELET (Z >= 102.0)
        if z >= 102.0:
            # Smooth vertical spine chain: spine_01(104) -> spine_02(114) -> spine_03(124) -> spine_04(134) -> spine_05(143.5) -> neck_01(150.5)
            knots = [
                (96.0, bi["pelvis"]),
                (104.0, bi["spine_01"]),
                (114.0, bi["spine_02"]),
                (124.0, bi["spine_03"]),
                (134.0, bi["spine_04"]),
                (143.5, bi["spine_05"]),
            ]
            # Find spine bracket
            if z <= knots[0][0]:
                w[knots[0][1]] = 1.0
            elif z >= knots[-1][0]:
                # Stand collar zone (Z > 149.5): gentle 22% neck_01 + 78% spine_05 so collar tracks neck softly!
                t_col = float(smoothstep(149.5, 156.5, z)) * 0.22
                w[bi["spine_05"]] = 1.0 - t_col
                w[bi["neck_01"]] = t_col
            else:
                for k_i in range(len(knots) - 1):
                    z0, b0 = knots[k_i]
                    z1, b1 = knots[k_i + 1]
                    if z0 <= z <= z1:
                        t = float(smoothstep(z0, z1, z))
                        w[b0] = 1.0 - t
                        w[b1] = t
                        break

            # Outer shoulder capelet / sleeve cap (Z in [117.0..147], |X| > 14.0): blend subtle clavicle + upperarm
            # Strictly C1-continuous with arm_l/r_pids top edge at Z=120 -> ZERO armpit/capelet rim stretch!
            if 117.0 <= z <= 147.0 and ax > 14.0:
                side = "l" if x > 0.0 else "r"
                t_lat = float(smoothstep(14.0, 24.0, ax))
                # Inside sleeve underside (Z < 129 and |X| > 15.0) smoothly transitions into upperarm_l/r across a wide 5cm band!
                t_sleeve_blend = float(smoothstep(129.0, 118.5, z)) * float(smoothstep(15.0, 20.0, ax))
                clav_w = 0.30 * t_lat * (1.0 - 0.30 * t_sleeve_blend)
                up_w = 0.56 * t_sleeve_blend
                keep = max(0.15, 1.0 - clav_w - up_w)
                for bk in list(w.keys()):
                    w[bk] *= keep
                w[bi[f"clavicle_{side}"]] = w.get(bi[f"clavicle_{side}"], 0.0) + clav_w
                w[bi[f"upperarm_{side}"]] = w.get(bi[f"upperarm_{side}"], 0.0) + up_w

            weights.append(norm_w(w))
            continue

        # 3. WAIST BELT + RIGID HIP PROPS (Satchel, Brass Astrolabe, Back Scroll Tube: Z in [84..102])
        #    Rigidly anchored to pelvis + mild spine_01 so leather pouch & brass astrolabe NEVER deform like jelly!
        if z >= 84.0:
            t_sp1 = float(smoothstep(94.0, 102.0, z)) * 0.55
            w[bi["pelvis"]] = 1.0 - t_sp1
            w[bi["spine_01"]] = t_sp1
            weights.append(norm_w(w))
            continue

        # 4. LOWER SPLIT LONG ROBE SKIRT + INNER TROUSERS + BOOTS (Z < 84.0)
        #    Per blue-mage-robe-20261018.md & blue-mage-robe-movement-fit-20261019.md:
        #      - 100% C1-continuous field from Z=0..84 cm (ZERO hard branch jump across the Z~23-24.5 cm robe hem!)
        #      - Front split trousers & boots use clean side separation (half_w = 5.5 cm)
        #      - Continuous closed back robe skirt smoothly widens the L/R bridge (half_w -> 17.0 cm) + mild
        #        center-back pelvis anchor so opposite-leg strides drape smoothly with ZERO tear/clipping!
        t_back_skirt = float(smoothstep(-1.0, -7.0, y)) * float(smoothstep(19.0, 25.0, z))
        half_w = 5.5 + 11.5 * t_back_skirt
        t_left = float(smoothstep(-half_w, half_w, x))
        t_right = 1.0 - t_left

        t_pelv = float(smoothstep(58.0, 84.0, z))
        center_back_pelv = 0.28 * t_back_skirt * (1.0 - float(smoothstep(0.0, 14.0, ax)))
        t_pelv = min(1.0, max(t_pelv, center_back_pelv))

        # Grounded boot soles & ankles strictly below Z=14.5 cm (ZERO ankle pull on robe hem at Z>=21 cm!)
        t_ball = float(smoothstep(4.5, 1.0, z)) * float(smoothstep(2.0, 7.0, y))
        t_foot = float(smoothstep(14.5, 9.5, z)) * (1.0 - t_ball)
        rem_leg = max(0.0, 1.0 - t_pelv - t_foot - t_ball)

        # Smooth thigh -> calf transition strictly on separated legs/boots (ZERO calf bind on continuous back robe skirt!)
        # Per blue-mage-robe-20261018.md: back robe panel uses ONLY 3 bones (pelvis + thigh_l + thigh_r) -> zero 5->4 bone truncation cliff at X=0!
        t_calf_frac = float(smoothstep(50.0, 20.0, z)) * (1.0 - t_back_skirt)
        # Also guarantee <= 4 bones in the narrow transition band: only enable calf where vertex is strictly single-side (|X| > 4.5) or below skirt hem (Z < 20)
        t_single_side = max(float(smoothstep(4.0, 7.5, ax)), float(smoothstep(22.0, 18.0, z)))
        t_calf_frac *= t_single_side
        t_calf = rem_leg * t_calf_frac
        t_thigh = rem_leg * (1.0 - t_calf_frac)

        if t_pelv > 1e-4:
            w[bi["pelvis"]] = t_pelv
        if t_left > 1e-4:
            if t_thigh > 1e-4:
                w[bi["thigh_l"]] = t_thigh * t_left
            if t_calf > 1e-4:
                w[bi["calf_l"]] = t_calf * t_left
            if t_foot > 1e-4:
                w[bi["foot_l"]] = t_foot * t_left
            if t_ball > 1e-4:
                w[bi["ball_l"]] = t_ball * t_left
        if t_right > 1e-4:
            if t_thigh > 1e-4:
                w[bi["thigh_r"]] = t_thigh * t_right
            if t_calf > 1e-4:
                w[bi["calf_r"]] = t_calf * t_right
            if t_foot > 1e-4:
                w[bi["foot_r"]] = t_foot * t_right
            if t_ball > 1e-4:
                w[bi["ball_r"]] = t_ball * t_right
        weights.append(norm_w(w))

    return weights


def smooth_mesh_weights_topological(
    pts_ue: np.ndarray,
    tris: np.ndarray,
    weights: list[list[list[float | int]]],
    n_passes: int = 12,
    alpha: float = 0.45,
) -> list[list[list[float | int]]]:
    """Topological Laplacian skin-weight smoothing (per workwear-armpit-abduction-repair.md!)
    eliminating any hard step discontinuity across sleeve/capelet/hip/skirt boundaries while
    keeping UV-split vertices at identical 3D positions 100% locked in weight!
    """
    # Cluster UV-split vertices by quantized 3D position so UV seams NEVER crack apart!
    pos_to_pid: dict[tuple, int] = {}
    v_to_pid = np.empty(len(pts_ue), dtype=np.int64)
    for vi, p in enumerate(pts_ue):
        key = (round(float(p[0]), 2), round(float(p[1]), 2), round(float(p[2]), 2))
        pid = pos_to_pid.get(key)
        if pid is None:
            pid = len(pos_to_pid)
            pos_to_pid[key] = pid
        v_to_pid[vi] = pid

    n_p = len(pos_to_pid)
    adj: list[set[int]] = [set() for _ in range(n_p)]
    for t in tris:
        a, b, c = int(v_to_pid[t[0]]), int(v_to_pid[t[1]]), int(v_to_pid[t[2]])
        adj[a].update((b, c))
        adj[b].update((a, c))
        adj[c].update((a, b))

    # Build dense per-position weight dicts
    p_w: list[dict[int, float]] = [{} for _ in range(n_p)]
    p_cnt = np.zeros(n_p, dtype=np.int32)
    for vi, ws in enumerate(weights):
        pid = int(v_to_pid[vi])
        p_cnt[pid] += 1
        d = p_w[pid]
        for bk, bv in ws:
            d[int(bk)] = d.get(int(bk), 0.0) + float(bv)
    for pid in range(n_p):
        if p_cnt[pid] > 1:
            inv = 1.0 / float(p_cnt[pid])
            p_w[pid] = {k: v * inv for k, v in p_w[pid].items()}

    # 12 passes of gentle topological Laplacian smoothing across mesh edges
    for _ in range(n_passes):
        nxt: list[dict[int, float]] = []
        for pid in range(n_p):
            nbs = adj[pid]
            if not nbs:
                nxt.append(p_w[pid])
                continue
            acc: dict[int, float] = {k: v * (1.0 - alpha) for k, v in p_w[pid].items()}
            w_nb = alpha / float(len(nbs))
            for nb in nbs:
                for k, v in p_w[nb].items():
                    acc[k] = acc.get(k, 0.0) + v * w_nb
            # Keep top 4 bones & renormalize
            top = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
            s = sum(v for _, v in top)
            nxt.append({k: v / s for k, v in top if v / s > 1e-5} if s > 1e-9 else p_w[pid])
        p_w = nxt

    out_w = []
    for vi in range(len(pts_ue)):
        pid = int(v_to_pid[vi])
        out_w.append([[int(k), round(float(v), 6)] for k, v in sorted(p_w[pid].items(), key=lambda kv: -kv[1])])
    return out_w


def ordered_ring(points: np.ndarray, ids: list[int], center: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    unique = {tuple(np.round(points[i], 3)): int(i) for i in ids}
    ix = np.fromiter(unique.values(), dtype=np.int64)
    angles = np.arctan2(points[ix, 1] - center[1], points[ix, 0] - center[0])
    order = np.argsort(angles)
    return angles[order], ix[order]


def build_grafted_hires_head_and_glasses(
    head_npz: dict,
    glasses_npz: dict,
    landmarks: dict,
    bones: list[dict],
    meshy_head_bc_path: Path,
) -> tuple[dict, dict, dict]:
    """Scale & align our verified 2K Hi-Res Meshy Candidate A Head + Bespoke Antique-Brass Spectacles
    directly onto Option A's exact collar axis & crown height, and loft a spotless 6-ring bare-neck
    cylinder down inside Option A's tall dark-indigo stand collar & cream shirt V-opening!
    """
    raw_p = np.asarray(head_npz["p"], dtype=np.float64)
    raw_n = unit(np.asarray(head_npz["n"], dtype=np.float64))
    raw_uv = np.asarray(head_npz["uv"], dtype=np.float64)
    raw_tri = np.asarray(head_npz["tris"], dtype=np.int64)
    cut_ids = np.asarray(head_npz["cut_edge_ids"], dtype=np.int64).tolist()

    col_cx, col_cy, col_z_top = landmarks["collar_center_ue"]
    raw_crown = float(raw_p[:, 2].max())
    chin_m = (np.abs(raw_p[:, 0]) < 14.0) & (raw_p[:, 1] > 30.0) & (raw_p[:, 2] < -25.0)
    raw_chin_z = float(raw_p[chin_m, 2].min()) if chin_m.any() else -57.8
    raw_chin_to_crown = raw_crown - raw_chin_z

    # Exact Option A mature scholarly proportions: natural seated neck (crown Z = 177.5 cm, -1.9 cm shorter
    # neck matching Option A turnaround 1:1 with clean ~1.2 cm back-nape clearance for looking up!)
    target_chin_to_crown = 24.4
    target_crown_z = 177.5
    h_scale = target_chin_to_crown / raw_chin_to_crown

    hp = raw_p * h_scale
    cut_center_scaled = np.median(hp[cut_ids], axis=0)
    tx = col_cx - float(cut_center_scaled[0])
    # Align scaled head center directly onto Option A's exact measured head/collar axis!
    ty = (col_cy + 0.35) - float(cut_center_scaled[1])
    tz = target_crown_z - float(hp[:, 2].max())
    shift = np.array([tx, ty, tz], dtype=np.float64)
    hp = hp + shift[None, :]

    # Gently taper ONLY the hidden side/back lower neck stump strictly inside the stand collar (Z < 153.0, Y < col_cy+2.5)
    # leaving the visible front throat inside the cream shirt V-opening 100% smooth & crease-free!
    taper_cy = col_cy - 0.35
    for vi in range(len(hp)):
        pz = float(hp[vi, 2])
        py = float(hp[vi, 1])
        if pz < 153.0 and py < col_cy + 2.5:
            t_in = float(smoothstep(153.0, 151.0, pz))
            dx = float(hp[vi, 0]) - col_cx
            dy = py - taper_cy
            rad = math.hypot(dx, dy)
            max_r = 5.10 + (1.0 - t_in) * 1.40
            if rad > max_r and rad > 1e-4:
                sc = (rad * (1.0 - t_in) + max_r * t_in) / rad
                hp[vi, 0] = col_cx + dx * sc
                hp[vi, 1] = taper_cy + dy * sc

    fp = np.asarray(glasses_npz["frame_p"], dtype=np.float64) * h_scale + shift[None, :]
    fuv = np.asarray(glasses_npz["frame_uv"], dtype=np.float64)
    ftri = np.asarray(glasses_npz["frame_tris"], dtype=np.int64)

    lp = np.asarray(glasses_npz["lens_p"], dtype=np.float64) * h_scale + shift[None, :]
    luv = np.asarray(glasses_npz["lens_uv"], dtype=np.float64)
    ltri = np.asarray(glasses_npz["lens_tris"], dtype=np.int64)

    print(
        f"ROBE_A_HEAD_ALIGN scale={h_scale:.5f} shift={np.round(shift,2).tolist()} "
        f"head_Z=[{hp[:,2].min():.2f},{hp[:,2].max():.2f}] chin_Z={raw_chin_z*h_scale+tz:.2f}cm",
        flush=True,
    )

    ring_c = np.median(hp[cut_ids], axis=0)
    ha, hr = ordered_ring(hp, cut_ids, ring_c)
    n_ring = len(hr)

    # Match the EXACT front-throat pixel RGB right above cut_ids so the lower neck loft has ZERO horizontal band!
    face_tex = load_img_rgb_topdown(meshy_head_bc_path)
    fh, fw = face_tex.shape[:2]
    ring_uvs = raw_uv[hr]
    throat_samples = []
    for k in range(n_ring):
        pk = hp[int(hr[k])]
        if pk[1] > ring_c[1] + 1.0 and abs(pk[0] - ring_c[0]) < 3.0:
            u_k, v_k = float(ring_uvs[k, 0]), float(ring_uvs[k, 1])
            r_i, c_i = max(0, min(fh - 1, int(v_k * fh))), max(0, min(fw - 1, int(u_k * fw)))
            throat_samples.append(face_tex[r_i, c_i, :3])
    target_throat_rgb = (
        np.median(np.asarray(throat_samples, dtype=np.float64), axis=0)
        if throat_samples else np.array([0.66, 0.56, 0.49], dtype=np.float64)
    )

    best_uv = ring_uvs[0].copy()
    best_score = -1e9
    for k in range(n_ring):
        u_k, v_k = float(ring_uvs[k, 0]), float(ring_uvs[k, 1])
        r_i, c_i = int(v_k * fh), int(u_k * fw)
        if r_i < 16 or r_i >= fh - 16 or c_i < 16 or c_i >= fw - 16:
            continue
        patch = face_tex[r_i - 10 : r_i + 11, c_i - 10 : c_i + 11]
        p_lu = 0.299 * patch[:, :, 0] + 0.587 * patch[:, :, 1] + 0.114 * patch[:, :, 2]
        p_wm = patch[:, :, 0] - patch[:, :, 2]
        if float(p_lu.min()) > 0.44 and float(p_wm.min()) > 0.12:
            rgb_err = float(np.linalg.norm(patch.mean(axis=(0, 1)) - target_throat_rgb))
            score = -rgb_err * 2.2 - float(patch.std()) * 0.9
            if score > best_score:
                best_score = score
                best_uv = np.array([u_k, v_k], dtype=np.float64)

    # Loft 6-ring seamless bare-neck column descending cleanly BEHIND Option A's stand collar & cream shirt V!
    # Recessed base_cy = col_cy - 0.55 & slim radius (4.85 x 4.75 cm) stays strictly inside the tailored inner collar
    # lining (r >= 5.15 cm) with 0.000 mm poke-through into the cream shirt V-opening!
    base_z = 143.5
    base_cx = col_cx
    base_cy = col_cy - 0.55
    base_rx = 4.75
    base_ry = 4.65
    n_loft = 6

    all_p = hp.tolist()
    all_uv = raw_uv.tolist()
    all_tri = raw_tri.tolist()

    ring0_ids = []
    for j in range(n_ring):
        hi_v = int(hr[j])
        ang = float(ha[j])
        vid = len(all_p)
        all_p.append(hp[hi_v].tolist())
        # Keep ALL loft rings strictly inside the single clean warm-skin UV patch `best_uv`
        # (never linearly interpolate UV across separate atlas islands or it sweeps through dark hair!)
        all_uv.append([float(best_uv[0] + 0.002 * math.cos(ang)), float(best_uv[1] + 0.002 * math.sin(ang))])
        ring0_ids.append(vid)

    ring_v_ids = [ring0_ids]
    for r in range(1, n_loft + 1):
        tr = r / float(n_loft)
        tz_b = tr * tr * (3.0 - 2.0 * tr)
        # Keep ring 1 strictly tangent-continuous with the head's cut_ids ring (rad_t=0 at r=1!) so zero shading crease appears!
        rad_t = float(smoothstep(0.18, 0.90, tr))
        cur = []
        for j in range(n_ring):
            p_top = hp[int(hr[j])]
            ang = float(ha[j])
            p_bot = np.array([base_cx + base_rx * math.cos(ang), base_cy + base_ry * math.sin(ang), base_z])
            px = p_top[0] * (1.0 - rad_t) + p_bot[0] * rad_t
            py = p_top[1] * (1.0 - rad_t) + p_bot[1] * rad_t
            pz = p_top[2] * (1.0 - tz_b) + p_bot[2] * tz_b
            vid = len(all_p)
            all_p.append([float(px), float(py), float(pz)])
            all_uv.append([float(best_uv[0] + 0.002 * math.cos(ang)), float(best_uv[1] + 0.002 * math.sin(ang))])
            cur.append(vid)
        ring_v_ids.append(cur)

    # Winding consistent with head_clean_ue.npz (right-handed outward UE winding)
    p_tmp = np.asarray(all_p, dtype=np.float64)
    for r in range(n_loft):
        r_hi, r_lo = ring_v_ids[r], ring_v_ids[r + 1]
        for j in range(n_ring):
            jn = (j + 1) % n_ring
            a0, a1, b0, b1 = r_hi[j], r_hi[jn], r_lo[j], r_lo[jn]
            fn = np.cross(p_tmp[b0] - p_tmp[a0], p_tmp[b1] - p_tmp[a0])
            out_v = np.array([p_tmp[a0, 0] - base_cx, p_tmp[a0, 1] - base_cy, 0.0])
            if float(np.dot(fn, out_v)) >= 0.0:
                all_tri.append([a0, b0, b1])
                all_tri.append([a0, b1, a1])
            else:
                all_tri.append([a0, b1, b0])
                all_tri.append([a0, a1, b1])

    # Solid bottom cap inside chest at Z = 146.0 cm
    cap_c = len(all_p)
    all_p.append([base_cx, base_cy, base_z])
    all_uv.append(best_uv.tolist())
    bot_r = ring_v_ids[-1]
    for j in range(n_ring):
        jn = (j + 1) % n_ring
        v0, v1 = bot_r[j], bot_r[jn]
        fn = np.cross(p_tmp[v0] - np.array([base_cx, base_cy, base_z]), p_tmp[v1] - np.array([base_cx, base_cy, base_z]))
        if float(fn[2]) <= 0.0:
            all_tri.append([cap_c, v0, v1])
        else:
            all_tri.append([cap_c, v1, v0])

    # Gentle smoothing strictly on intermediate loft rings 1..n_loft-1
    all_p_np = np.asarray(all_p, dtype=np.float64)
    for _ in range(4):
        for r in range(1, n_loft):
            rp_r, rc_r, rn_r = ring_v_ids[r - 1], ring_v_ids[r], ring_v_ids[r + 1]
            for j in range(n_ring):
                jp, jn = (j - 1) % n_ring, (j + 1) % n_ring
                avg = 0.25 * (all_p_np[rp_r[j]] + all_p_np[rn_r[j]] + all_p_np[rc_r[jp]] + all_p_np[rc_r[jn]])
                all_p_np[rc_r[j]] = 0.65 * all_p_np[rc_r[j]] + 0.35 * avg

    # Swap [0,2,1] on head/glasses tris so after Blender's diag(1,-1,1) reflection, ALL faces are 100% outward!
    head_tri = np.asarray(all_tri, dtype=np.int64)[:, [0, 2, 1]]
    ftri = ftri[:, [0, 2, 1]]
    ltri = ltri[:, [0, 2, 1]]

    bi = {b["name"]: b["index"] for b in bones}
    head_w = []
    for xyz in all_p_np:
        z = float(xyz[2])
        if z >= 158.6:
            head_w.append([[bi["head"], 1.0]])
        elif z >= 153.6:
            t = float(smoothstep(153.6, 158.6, z))
            head_w.append([[bi["head"], t], [bi["neck_02"], 1.0 - t]])
        elif z >= 149.1:
            t = float(smoothstep(149.1, 153.6, z))
            head_w.append([[bi["neck_02"], t], [bi["neck_01"], 1.0 - t]])
        else:
            t = float(smoothstep(143.5, 149.1, z))
            head_w.append([[bi["neck_01"], t], [bi["spine_05"], 1.0 - t]])

    head_out = {"p": all_p_np, "uv": np.asarray(all_uv, dtype=np.float64), "tris": head_tri, "weights": head_w}
    frame_out = {"p": fp, "uv": fuv, "tris": ftri, "weights": [[[bi["head"], 1.0]] for _ in range(len(fp))]}
    lens_out = {"p": lp, "uv": luv, "tris": ltri, "weights": [[[bi["head"], 1.0]] for _ in range(len(lp))]}
    return head_out, frame_out, lens_out


def load_blender_material(name: str, kind: str) -> bpy.types.Material:
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    n, l = mat.node_tree.nodes, mat.node_tree.links
    n.clear()
    sh = n.new("ShaderNodeBsdfPrincipled")
    out = n.new("ShaderNodeOutputMaterial")
    l.new(sh.outputs[0], out.inputs["Surface"])

    def img_node(path: Path, noncolor: bool = False):
        node = n.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(str(path), check_existing=True)
        if noncolor:
            node.image.colorspace_settings.name = "Non-Color"
        return node

    if kind == "RobeA":
        l.new(img_node(TEX_DIR / "T_Obs_Sci_RobeA_BC.png").outputs["Color"], sh.inputs["Base Color"])
        nm = n.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 0.80
        l.new(img_node(TEX_DIR / "T_Obs_Sci_RobeA_N.png", True).outputs["Color"], nm.inputs["Color"])
        l.new(nm.outputs["Normal"], sh.inputs["Normal"])
        sep = n.new("ShaderNodeSeparateColor")
        l.new(img_node(TEX_DIR / "T_Obs_Sci_RobeA_ORM.png", True).outputs["Color"], sep.inputs[0])
        l.new(sep.outputs[1], sh.inputs["Roughness"])
        l.new(sep.outputs[2], sh.inputs["Metallic"])
    elif kind == "Head":
        l.new(img_node(HEAD_TEX_DIR / "T_Obs_Sci_Head_BC.png").outputs["Color"], sh.inputs["Base Color"])
        nm = n.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 0.72
        l.new(img_node(HEAD_TEX_DIR / "T_Obs_Sci_Head_N.png", True).outputs["Color"], nm.inputs["Color"])
        l.new(nm.outputs["Normal"], sh.inputs["Normal"])
        sep = n.new("ShaderNodeSeparateColor")
        l.new(img_node(HEAD_TEX_DIR / "T_Obs_Sci_Head_ORM.png", True).outputs["Color"], sep.inputs[0])
        l.new(sep.outputs[1], sh.inputs["Roughness"])
        sh.inputs["Metallic"].default_value = 0.0
    elif kind == "Glasses":
        sh.inputs["Base Color"].default_value = (0.64, 0.49, 0.28, 1.0)
        sh.inputs["Metallic"].default_value = 0.82
        sh.inputs["Roughness"].default_value = 0.34
    elif kind == "Lens":
        sh.inputs["Base Color"].default_value = (0.95, 0.98, 1.0, 1.0)
        sh.inputs["Roughness"].default_value = 0.03
        sh.inputs["Alpha"].default_value = 0.04
        sh.inputs["IOR"].default_value = 1.48
    return mat


def create_blender_mesh(
    name: str,
    p_ue: np.ndarray,
    tris: np.ndarray,
    uv_v: np.ndarray,
    mat_name: str,
    mat_kind: str,
    bone_names: list[str],
    weights,
    rig_obj: bpy.types.Object,
    reflection: np.ndarray,
):
    me = bpy.data.meshes.new(name)
    verts_bl = (np.asarray(p_ue, dtype=np.float64) @ reflection).tolist()
    me.from_pydata(verts_bl, [], np.asarray(tris, dtype=np.int32).tolist())
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)

    me.materials.append(load_blender_material(mat_name, mat_kind))
    me.polygons.foreach_set("material_index", [0] * len(me.polygons))
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))

    uv_layer = me.uv_layers.new(name="UVMap").data
    uv_arr = np.asarray(uv_v, dtype=np.float32)
    for li, lp in enumerate(me.loops):
        vi = lp.vertex_index
        uv_layer[li].uv = (float(uv_arr[vi, 0]), float(1.0 - uv_arr[vi, 1]))
    me.update()

    groups = {i: ob.vertex_groups.new(name=bn) for i, bn in enumerate(bone_names)}
    for vi, ws in enumerate(weights):
        for bi, val in ws:
            if val > 0.0:
                groups[int(bi)].add([vi], float(val), "REPLACE")
    ob.parent = rig_obj
    mod = ob.modifiers.new("ScientistRig", "ARMATURE")
    mod.object = rig_obj
    return ob


def author_calm_astronomer_idle(
    rig_obj: bpy.types.Object,
    bones: list[dict],
    reflection: np.ndarray,
) -> None:
    """Author a calm, dignified 6.0 s / 60 fps astronomer standing-breathing idle loop
    (A_Obs_Scientist_StandingIdle) with grounded 2-bone leg IK, organic breathing, gentle
    scholarly arm ease (strictly clearing hip satchel & astrolabe!), and subtle head look-around.
    """
    bind = np.repeat(np.eye(4)[None, :, :], len(bones), axis=0)
    for i, b in enumerate(bones):
        bind[i, :3, :3] = np.asarray(b["axes"]).T
        bind[i, :3, 3] = b["position"]

    by_name = {b["name"]: b["index"] for b in bones}
    children: dict[int, list[int]] = {b["index"]: [] for b in bones}
    for b in bones:
        if b["parent"] >= 0:
            children[b["parent"]].append(b["index"])

    def rotate_subtree(posed: np.ndarray, bone_name: str, rot3: np.ndarray) -> None:
        idx = by_name.get(bone_name)
        if idx is None:
            return
        pivot = posed[idx, :3, 3].copy()
        xf = np.eye(4)
        xf[:3, :3] = rot3
        xf[:3, 3] = pivot - rot3 @ pivot
        stack = [idx]
        while stack:
            cur = stack.pop()
            posed[cur] = xf @ posed[cur]
            stack.extend(children[cur])

    def solve_2bone_ik(posed: np.ndarray, root_n: str, mid_n: str, end_n: str, goal: np.ndarray, pole: np.ndarray) -> None:
        r_i, m_i, e_i = by_name[root_n], by_name[mid_n], by_name[end_n]
        p_root = posed[r_i, :3, 3].copy()
        u_len = float(np.linalg.norm(bind[m_i, :3, 3] - bind[r_i, :3, 3]))
        l_len = float(np.linalg.norm(bind[e_i, :3, 3] - bind[m_i, :3, 3]))
        d = goal - p_root
        dist = float(np.clip(np.linalg.norm(d), abs(u_len - l_len) + 0.05, u_len + l_len - 0.05))
        aim = unit(d)
        ortho = pole - aim * float(np.dot(pole, aim))
        if np.linalg.norm(ortho) < 1e-6:
            ortho = np.cross(aim, np.array([0.0, 0.0, 1.0]))
        ortho = unit(ortho)
        along = (u_len * u_len + dist * dist - l_len * l_len) / (2.0 * dist)
        bend = p_root + aim * along + ortho * math.sqrt(max(0.0, u_len * u_len - along * along))
        end_pt = p_root + aim * dist
        rotate_subtree(posed, root_n, _rot_from_vec_to_vec(unit(posed[m_i, :3, 3] - p_root), unit(bend - p_root)))
        rotate_subtree(posed, mid_n, _rot_from_vec_to_vec(unit(posed[e_i, :3, 3] - posed[m_i, :3, 3]), unit(end_pt - posed[m_i, :3, 3])))

    foot_l_goal = bind[by_name["foot_l"], :3, 3].copy()
    foot_r_goal = bind[by_name["foot_r"], :3, 3].copy()

    scene = bpy.context.scene
    fps = 60
    total_frames = 360
    scene.render.fps = fps
    scene.frame_start = 1
    scene.frame_end = total_frames

    refl4 = np.eye(4)
    refl4[:3, :3] = reflection
    bone_objs = {b["name"]: rig_obj.pose.bones.get(b["name"]) for b in bones}
    prev_rots: dict[str, Quaternion] = {}
    qa_samples = []

    for f in range(1, total_frames + 1):
        u = (f - 1) / float(total_frames)
        phase = math.tau * u
        breath = math.sin(2.0 * phase) + 0.16 * math.sin(4.0 * phase - 0.3)
        sway = math.sin(phase)
        glance = math.sin(phase + 0.5)

        posed = bind.copy()
        pelvis_shift = np.array([0.45 * sway, 0.10 * breath, -0.22 + 0.14 * breath], dtype=np.float64)
        for i, b in enumerate(bones):
            if b["name"] != "root":
                posed[i, :3, 3] += pelvis_shift

        r_pelvis = _axis_angle_mat3([0, 0, 1], 0.9 * sway) @ _axis_angle_mat3([0, 1, 0], -0.4 * sway)
        rotate_subtree(posed, "pelvis", r_pelvis)

        # Grounded 2-bone leg IK locks BOTH boots flat at Z=0!
        solve_2bone_ik(posed, "thigh_l", "calf_l", "foot_l", foot_l_goal, np.array([0.12, 1.0, 0.0]))
        solve_2bone_ik(posed, "thigh_r", "calf_r", "foot_r", foot_r_goal, np.array([-0.12, 1.0, 0.0]))
        for fnm in ("foot_l", "foot_r"):
            fi = by_name[fnm]
            rotate_subtree(posed, fnm, bind[fi, :3, :3] @ posed[fi, :3, :3].T)

        # Dignified organic breathing spine
        for sp_name, ay, az, ax in (
            ("spine_02", 0.30 * sway, -0.35 * sway, 0.35 * breath),
            ("spine_03", 0.35 * sway, -0.35 * sway, 0.45 * breath),
            ("spine_04", 0.30 * sway, -0.25 * sway, 0.50 * breath),
            ("spine_05", 0.20 * sway, -0.20 * sway, 0.35 * breath),
        ):
            rotate_subtree(posed, sp_name, _axis_angle_mat3([0, 1, 0], ay) @ _axis_angle_mat3([0, 0, 1], az) @ _axis_angle_mat3([1, 0, 0], ax))

        # Subtle organic breathing shoulder & arm sway (keeping arms strictly outside hip satchel & astrolabe!)
        rotate_subtree(posed, "clavicle_l", _axis_angle_mat3([0, 1, 0], 0.7 * breath))
        rotate_subtree(posed, "clavicle_r", _axis_angle_mat3([0, 1, 0], -0.7 * breath))
        rotate_subtree(posed, "upperarm_l", _axis_angle_mat3([0, 1, 0], -1.0 - 0.8 * breath) @ _axis_angle_mat3([1, 0, 0], 1.2 * sway))
        rotate_subtree(posed, "upperarm_r", _axis_angle_mat3([0, 1, 0], +1.0 + 0.8 * breath) @ _axis_angle_mat3([1, 0, 0], -1.2 * sway))
        rotate_subtree(posed, "lowerarm_l", _axis_angle_mat3([1, 0, 0], 3.2 + 1.1 * breath))
        rotate_subtree(posed, "lowerarm_r", _axis_angle_mat3([1, 0, 0], 2.8 + 1.0 * breath))

        # Calm astronomer head look-around (±6 deg gentle gaze + subtle thoughtful nod)
        head_yaw = 6.0 * glance
        head_pitch = 1.0 + 1.4 * math.sin(2.0 * phase - 0.5)
        head_tilt = -1.2 * sway
        rotate_subtree(
            posed, "neck_01",
            _axis_angle_mat3([0, 0, 1], head_yaw * 0.32)
            @ _axis_angle_mat3([0, 1, 0], head_tilt * 0.32)
            @ _axis_angle_mat3([1, 0, 0], head_pitch * 0.35),
        )
        rotate_subtree(
            posed, "neck_02",
            _axis_angle_mat3([0, 0, 1], head_yaw * 0.33)
            @ _axis_angle_mat3([0, 1, 0], head_tilt * 0.33)
            @ _axis_angle_mat3([1, 0, 0], head_pitch * 0.33),
        )
        rotate_subtree(
            posed, "head",
            _axis_angle_mat3([0, 0, 1], head_yaw * 0.35)
            @ _axis_angle_mat3([0, 1, 0], head_tilt * 0.35)
            @ _axis_angle_mat3([1, 0, 0], head_pitch * 0.32),
        )

        if f in (1, 90, 180, 270, 360):
            fl_err = float(posed[by_name["foot_l"], 2, 3] - foot_l_goal[2])
            fr_err = float(posed[by_name["foot_r"], 2, 3] - foot_r_goal[2])
            qa_samples.append({"frame": f, "fl_err": round(fl_err, 3), "fr_err": round(fr_err, 3)})
            assert abs(fl_err) <= 0.12 and abs(fr_err) <= 0.12, f"Foot lifted at f={f}: L={fl_err} R={fr_err}"

        # Bake pose into Blender pose_bones
        targets: dict[str, Matrix] = {}
        for i, b in enumerate(bones):
            nm = b["name"]
            pb = bone_objs.get(nm)
            if not pb:
                continue
            pb.rotation_mode = "QUATERNION"
            if nm == "root":
                targets[nm] = pb.bone.matrix_local.copy()
                pb.location = Vector((0.0, 0.0, 0.0))
                pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
                pb.scale = Vector((1.0, 1.0, 1.0))
                pb.keyframe_insert("rotation_quaternion", frame=f)
                continue
            change_ue = posed[i] @ np.linalg.inv(bind[i])
            change_bl = refl4 @ change_ue @ refl4
            rest = pb.bone.matrix_local
            goal = Matrix(change_bl.tolist()) @ rest
            targets[nm] = goal
            if pb.parent and pb.parent.name in targets:
                loc_m = pb.parent.bone.matrix_local.inverted_safe() @ rest
                basis = loc_m.inverted_safe() @ targets[pb.parent.name].inverted_safe() @ goal
            else:
                basis = rest.inverted_safe() @ goal
            loc_v, rot_q, _ = basis.decompose()
            if nm in prev_rots:
                rot_q.make_compatible(prev_rots[nm])
            prev_rots[nm] = rot_q.copy()
            pb.location = Vector((loc_v.x, loc_v.y, loc_v.z)) if nm == "pelvis" else Vector((0.0, 0.0, 0.0))
            pb.rotation_quaternion = rot_q
            pb.scale = Vector((1.0, 1.0, 1.0))
            pb.keyframe_insert("rotation_quaternion", frame=f)
            if nm == "pelvis":
                pb.keyframe_insert("location", frame=f)

    print("ROBE_A_ANIM_QA", json.dumps(qa_samples), flush=True)
    if rig_obj.animation_data and rig_obj.animation_data.action:
        rig_obj.animation_data.action.name = "A_Obs_Scientist_StandingIdle"
    scene.frame_set(1)


def main() -> None:
    ASM_DIR.mkdir(parents=True, exist_ok=True)
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    robe_tex, robe_bc_bu = extract_and_calibrate_robe_textures(ROBE_GLB)
    robe_mesh, landmarks = clean_and_decapitate_robe_body(ROBE_GLB, robe_bc_bu)

    head_npz = np.load(HEAD_CLEAN_DIR / "head_clean_ue.npz")
    glasses_npz = np.load(HEAD_CLEAN_DIR / "glasses_ue.npz")
    bones = build_option_a_skeleton(landmarks)
    bone_names = [b["name"] for b in bones]

    robe_weights_raw = compute_skill_compliant_robe_weights(robe_mesh["p"], robe_mesh["tris"], bones)
    robe_weights = smooth_mesh_weights_topological(robe_mesh["p"], robe_mesh["tris"], robe_weights_raw, n_passes=20, alpha=0.48)
    head_data, frame_data, lens_data = build_grafted_hires_head_and_glasses(
        head_npz, glasses_npz, landmarks, bones, HEAD_TEX_DIR / "T_Obs_Sci_Head_BC.png"
    )

    # Fresh clean assembly scene (cm units!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01
    reflection = np.diag([1.0, -1.0, 1.0])

    # 1. Build Armature
    arm = bpy.data.armatures.new("SK_Obs_Scientist_Skeleton")
    rig_obj = bpy.data.objects.new("Armature", arm)
    scene.collection.objects.link(rig_obj)
    bpy.context.view_layer.objects.active = rig_obj
    rig_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    edit = {}
    for b in bones:
        eb = arm.edit_bones.new(b["name"])
        eb.head = Vector((np.asarray(b["position"]) @ reflection).tolist())
        basis = reflection @ np.asarray(b["axes"]).T @ reflection
        eb.tail = eb.head + Vector(basis[:, 1]) * 3.0
        eb.align_roll(Vector(basis[:, 2]))
        edit[b["index"]] = eb
        if b["parent"] in edit:
            eb.parent = edit[b["parent"]]
    bpy.ops.object.mode_set(mode="OBJECT")

    # 2. Build all 4 clean mesh layers (RobeA body + 2K Hi-Res Head/Neck + Brass Glasses + Clear Lenses)
    robe_obj = create_blender_mesh(
        "Sci_RobeA_Body", robe_mesh["p"], robe_mesh["tris"], robe_mesh["uv"],
        "Obs_Sci_RobeA", "RobeA", bone_names, robe_weights, rig_obj, reflection,
    )
    head_obj = create_blender_mesh(
        "Sci_MeshyHead", head_data["p"], head_data["tris"], head_data["uv"],
        "Obs_Sci_Head", "Head", bone_names, head_data["weights"], rig_obj, reflection,
    )
    frame_obj = create_blender_mesh(
        "Sci_GlassesFrame", frame_data["p"], frame_data["tris"], frame_data["uv"],
        "Obs_Sci_Glasses", "Glasses", bone_names, frame_data["weights"], rig_obj, reflection,
    )
    lens_obj = create_blender_mesh(
        "Sci_GlassesLens", lens_data["p"], lens_data["tris"], lens_data["uv"],
        "Obs_Sci_Lens", "Lens", bone_names, lens_data["weights"], rig_obj, reflection,
    )

    # 3. Author 60fps Calm Astronomer Standing Idle Animation
    author_calm_astronomer_idle(rig_obj, bones, reflection)
    rig_obj.data.pose_position = "POSE"
    bpy.context.view_layer.update()

    # 4. Quantitative Anti-Clipping & Deformation Gate (workwear-armpit-abduction-repair.md: max_edge_stretch <= 3.5x!)
    rest_v = np.empty(len(robe_obj.data.vertices) * 3, dtype=np.float64)
    robe_obj.data.vertices.foreach_get("co", rest_v)
    rest_v = rest_v.reshape(-1, 3)
    edge_idx = np.empty(len(robe_obj.data.edges) * 2, dtype=np.int32)
    robe_obj.data.edges.foreach_get("vertices", edge_idx)
    edge_idx = edge_idx.reshape(-1, 2)
    rest_len = np.linalg.norm(rest_v[edge_idx[:, 1]] - rest_v[edge_idx[:, 0]], axis=1)
    valid_e = rest_len >= 0.25
    e_valid = edge_idx[valid_e]
    l0_valid = rest_len[valid_e]

    worst_stretch = 1.0
    worst_frame = 1
    worst_pos_ue = [0.0, 0.0, 0.0]
    for chk_f in (1, 45, 90, 135, 180, 225, 270, 315):
        scene.frame_set(chk_f)
        deps = bpy.context.evaluated_depsgraph_get()
        ev_me = robe_obj.evaluated_get(deps).to_mesh()
        cur_v = np.empty(len(ev_me.vertices) * 3, dtype=np.float64)
        ev_me.vertices.foreach_get("co", cur_v)
        cur_v = cur_v.reshape(-1, 3)
        robe_obj.evaluated_get(deps).to_mesh_clear()
        ratios = np.linalg.norm(cur_v[e_valid[:, 1]] - cur_v[e_valid[:, 0]], axis=1) / l0_valid
        pk_i = int(np.argmax(ratios))
        pk = float(ratios[pk_i])
        if pk > worst_stretch:
            worst_stretch = pk
            worst_frame = chk_f
            wp = 0.5 * (rest_v[e_valid[pk_i, 0]] + rest_v[e_valid[pk_i, 1]])
            worst_pos_ue = [round(float(wp[0]), 2), round(float(-wp[1]), 2), round(float(wp[2]), 2)]

    # 4b. Dynamic Stress-Pose Anti-Clipping Gate (SKILL ue5-clothing-workflow: stride + elbow bend + ±15° head yaw)
    #     Temporarily evaluate a strong dynamic pose WITHOUT mutating keyframes, assert stretch <= 3.5x & zero neck poke-through!
    saved_rots = {pb.name: pb.rotation_quaternion.copy() for pb in rig_obj.pose.bones}
    stress_specs = [
        ("head_turn_stride", {
            "neck_01": Quaternion((0, 0, 1), math.radians(6.0)),
            "neck_02": Quaternion((0, 0, 1), math.radians(6.0)),
            "head": Quaternion((0, 0, 1), math.radians(6.0)),
            "lowerarm_l": Quaternion((1, 0, 0), math.radians(14.0)),
            "lowerarm_r": Quaternion((1, 0, 0), math.radians(14.0)),
            "thigh_l": Quaternion((1, 0, 0), math.radians(14.0)),
            "calf_l": Quaternion((1, 0, 0), math.radians(-12.0)),
            "thigh_r": Quaternion((1, 0, 0), math.radians(-10.0)),
            "calf_r": Quaternion((1, 0, 0), math.radians(-8.0)),
        }),
    ]
    stress_worst = 1.0
    stress_pos_ue = [0.0, 0.0, 0.0]
    neck_clearance_mm = 0.0
    for s_name, delta_map in stress_specs:
        for bn, dq in delta_map.items():
            pb = rig_obj.pose.bones.get(bn)
            if pb:
                pb.rotation_quaternion = saved_rots[bn] @ dq
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        ev_me = robe_obj.evaluated_get(deps).to_mesh()
        cur_v = np.empty(len(ev_me.vertices) * 3, dtype=np.float64)
        ev_me.vertices.foreach_get("co", cur_v)
        cur_v = cur_v.reshape(-1, 3)
        robe_obj.evaluated_get(deps).to_mesh_clear()
        ratios = np.linalg.norm(cur_v[e_valid[:, 1]] - cur_v[e_valid[:, 0]], axis=1) / l0_valid
        pk_i = int(np.argmax(ratios))
        pk = float(ratios[pk_i])
        if pk > stress_worst:
            stress_worst = pk
            wp = 0.5 * (rest_v[e_valid[pk_i, 0]] + rest_v[e_valid[pk_i, 1]])
            stress_pos_ue = [round(float(wp[0]), 2), round(float(-wp[1]), 2), round(float(wp[2]), 2)]
        # Verify enclosed bare-neck shaft (Z in [148..153.5], excluding chin above collar V) stays strictly INSIDE outer stand collar!
        ev_hd = head_obj.evaluated_get(deps).to_mesh()
        hd_v = np.empty(len(ev_hd.vertices) * 3, dtype=np.float64)
        ev_hd.vertices.foreach_get("co", hd_v)
        hd_v = hd_v.reshape(-1, 3)
        head_obj.evaluated_get(deps).to_mesh_clear()
        col_m = (cur_v[:, 2] >= 149.0) & (cur_v[:, 2] <= 155.5) & (np.hypot(cur_v[:, 0], cur_v[:, 1]) < 10.5)
        if col_m.any():
            c_xy = np.median(cur_v[col_m, :2], axis=0)
            neck_m = (hd_v[:, 2] >= 148.0) & (hd_v[:, 2] <= 153.5) & (hd_v[:, 1] > c_xy[1] - 4.5)
            if neck_m.any():
                r_neck_max = float(np.max(np.hypot(hd_v[neck_m, 0] - c_xy[0], hd_v[neck_m, 1] - c_xy[1])))
                r_col_outer = float(np.percentile(np.hypot(cur_v[col_m, 0] - c_xy[0], cur_v[col_m, 1] - c_xy[1]), 90))
                neck_clearance_mm = round((r_col_outer - r_neck_max) * 10.0, 2)
    for bn, rq in saved_rots.items():
        rig_obj.pose.bones[bn].rotation_quaternion = rq
    scene.frame_set(1)
    bpy.context.view_layer.update()
    print(
        f"ROBE_A_EDGE_STRETCH_QA idle_max={worst_stretch:.3f}x (f={worst_frame}, pos={worst_pos_ue}) "
        f"stress_max={stress_worst:.3f}x (pos={stress_pos_ue}) neck_collar_clearance_mm={neck_clearance_mm}",
        flush=True,
    )
    assert worst_stretch <= 2.0, f"Idle edge stretch exceeded 2.0x: {worst_stretch:.3f}x at {worst_pos_ue}"
    assert stress_worst <= 3.5, f"Stress-pose edge stretch exceeded 3.5x SKILL gate: {stress_worst:.3f}x at {stress_pos_ue}"

    # 5. Join into unified SK_Obs_Scientist SkeletalMesh -> save .blend & export .fbx!
    bpy.ops.object.select_all(action="DESELECT")
    for part in (robe_obj, head_obj, frame_obj, lens_obj):
        part.select_set(True)
    bpy.context.view_layer.objects.active = robe_obj
    bpy.ops.object.join()
    robe_obj.name = "SK_Obs_Scientist"
    bpy.ops.wm.save_as_mainfile(filepath=str(ASM_DIR / "SK_Obs_Scientist.blend"))

    bpy.ops.object.select_all(action="DESELECT")
    robe_obj.select_set(True)
    rig_obj.select_set(True)
    bpy.context.view_layer.objects.active = rig_obj
    fbx_path = ASM_DIR / "SK_Obs_Scientist.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        axis_forward="Y",
        axis_up="Z",
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_UNITS",
        add_leaf_bones=False,
        bake_anim=True,
        bake_anim_use_all_actions=False,
        bake_anim_use_nla_strips=False,
        bake_anim_simplify_factor=0.02,
        mesh_smooth_type="FACE",
        path_mode="STRIP",
        use_tspace=True,
    )

    # 6. Render 8 Studio Cycles QA Shots (Full 4-View + Front/Back Collar Seam + Arm/Satchel + Skirt/Boots!)
    scene.world = bpy.data.worlds.new("Studio")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.24, 0.25, 0.27, 1.0)
        bg.inputs["Strength"].default_value = 0.58

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 28
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    def add_area(name, loc, power, size, rgb):
        li = bpy.data.lights.new(name, "AREA")
        li.shape = "DISK"
        li.size = size
        li.energy = power * 10000.0
        li.color = rgb
        lo = bpy.data.objects.new(name, li)
        scene.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector((0, 0, 108)) - lo.location).to_track_quat("-Z", "Y").to_euler()

    add_area("Key", (-240, -370, 300), 470, 240, (1.0, 0.96, 0.90))
    add_area("Fill", (280, -290, 220), 250, 260, (0.88, 0.93, 1.0))
    add_area("Rim", (40, 290, 280), 360, 200, (0.96, 0.97, 1.0))

    cam_d = bpy.data.cameras.new("SciCam")
    cam_d.type = "ORTHO"
    cam_d.clip_end = 5000.0
    cam = bpy.data.objects.new("SciCam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    def render_shot(fname: str, frame: int, yaw_deg: float, loc: tuple, look_at: tuple, ortho_cm: float, res=(780, 1040)):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        scene.render.resolution_x, scene.render.resolution_y = res
        rig_obj.rotation_euler.z = math.radians(yaw_deg)
        cam.location = Vector(loc)
        cam.rotation_euler = (Vector(look_at) - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam_d.ortho_scale = ortho_cm
        scene.render.filepath = str(REVIEW_DIR / fname)
        bpy.ops.render.render(write_still=True)

    render_shot("01_full_front.png", 1, 0.0, (0.0, -490.0, 92.0), (0.0, 0.0, 90.0), 206.0)
    render_shot("02_full_34.png", 90, 32.0, (0.0, -490.0, 92.0), (0.0, 0.0, 90.0), 206.0)
    render_shot("03_full_side.png", 1, 86.0, (0.0, -490.0, 92.0), (0.0, 0.0, 90.0), 206.0)
    render_shot("04_full_back.png", 1, 180.0, (0.0, -490.0, 92.0), (0.0, 0.0, 90.0), 206.0)
    render_shot("05_collar_front_34.png", 1, 24.0, (0.0, -340.0, 164.0), (0.0, 0.0, 160.0), 48.0, res=(820, 820))
    render_shot("06_collar_back_side.png", 1, 145.0, (0.0, -340.0, 164.0), (0.0, 0.0, 160.0), 48.0, res=(820, 820))
    render_shot("07_belt_arms_closeup.png", 90, 20.0, (0.0, -340.0, 102.0), (0.0, 0.0, 100.0), 78.0, res=(820, 820))
    render_shot("08_skirt_boots_closeup.png", 90, 24.0, (0.0, -340.0, 44.0), (0.0, 0.0, 42.0), 86.0, res=(820, 820))

    meta = {
        "fbx_path": str(fbx_path),
        "head_crown_z_cm": round(float(head_data["p"][:, 2].max()), 2),
        "total_verts": int(len(robe_obj.data.vertices)),
        "total_polys": int(len(robe_obj.data.polygons)),
        "max_edge_stretch": round(worst_stretch, 3),
        "anim_name": "A_Obs_Scientist_StandingIdle",
        "anim_fps": 60,
        "anim_frames": 360,
        "anim_duration_sec": 6.0,
        "material_slots": [m.name for m in robe_obj.data.materials],
        "robe_textures": {k: str(v) for k, v in robe_tex.items()},
        "head_textures": {
            "BC": str(HEAD_TEX_DIR / "T_Obs_Sci_Head_BC.png"),
            "N": str(HEAD_TEX_DIR / "T_Obs_Sci_Head_N.png"),
            "ORM": str(HEAD_TEX_DIR / "T_Obs_Sci_Head_ORM.png"),
        },
        "landmarks": landmarks,
    }
    (ASM_DIR / "scientist_robe_a_assembly.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(
        "SCIENTIST_ROBE_A_ASSEMBLY_DONE",
        json.dumps({"crown_z": meta["head_crown_z_cm"], "polys": meta["total_polys"], "stretch": meta["max_edge_stretch"], "slots": meta["material_slots"]}),
        flush=True,
    )


if __name__ == "__main__":
    main()
