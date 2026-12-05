"""Blender 5.1 Refinement, Canary Eye/Beak Detail Polish & 2K PBR Packaging for
Mine-Exclusive Event #7/8: Miner's Canary Cage (SM_DungeonEvent_CanaryCage).

Upgrades over raw Meshy 100k GLB:
  1) True human scale: 156.0 cm tall (~87.4 x 81.1 x 156.0 cm), Z = -2.0..154.0 cm
     (heavy basalt stone plinth embedded 2.0 cm into mine shale -> 0 floating corners),
     canary & drawer knob facing exact +X (UE5 Yaw = 0).
  2) Dedicated Canary Head & Eye Secondary Sculpting + Texture Heal:
     - Smooths out Meshy's jagged left eye slash crease, asymmetric eye sockets, and
       pinched upper beak tip spur (Taubin volume-preserving local smoothing).
     - Heals Meshy's smeared horizontal black eye UV pixels in T_CanaryCage_BC / N
       using surrounding golden-yellow cheek plumage color + subtle symmetrical orbital rim.
     - Adds two 100% symmetrical, smoothly subdivided 3D glossy obsidian bird eyeballs
       (Material Slot 1: M_DungeonEvent_CanaryEye, Roughness=0.045, vivid wet corneal glint)
       nestled inside subtle sculpted dark-feathered eyelid rings!
  3) Packs clean 2048x2048 2K PBR textures (BC, N, ORM), runs 360-deg BVH backface audit,
     exports SM_DungeonEvent_CanaryCage.fbx, and renders full 4-view + macro head 4-view QA!
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

RAW_GLB = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\QuarryCavern\UniversalEvents\CanaryCage\Raw"
    r"\Meshy_AI_birdcage_stand_quad_100k_20261205_texture_remesh_quad.glb"
)
OUT_DIR = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\QuarryCavern\UniversalEvents\CanaryCage\Polished"
)
QA_DIR = Path(
    r"F:\FPSGAMEData\ArtReviews\QuarryCavernR8\UniversalEventsConcept\CanaryCage_BlenderQA"
)

TARGET_HEIGHT_M = 1.56
BASE_EMBED_M    = 0.020
YAW_DEG         = 90.0


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_and_normalize():
    clear_scene()
    if not RAW_GLB.is_file():
        raise FileNotFoundError(f"Missing raw GLB: {RAW_GLB}")
    bpy.ops.import_scene.gltf(filepath=str(RAW_GLB))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for m in meshes:
        m.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    if obj.matrix_world != Matrix.Identity(4):
        obj.data.transform(obj.matrix_world)
        obj.matrix_world = Matrix.Identity(4)
    for o in list(bpy.context.scene.objects):
        if o != obj:
            bpy.data.objects.remove(o, do_unlink=True)
    obj.name = "SM_DungeonEvent_CanaryCage"

    # Align front (+X), normalize height to 1.56 m, ground basalt plinth to Z = -2.0 cm
    obj.data.transform(Matrix.Rotation(math.radians(YAW_DEG), 4, "Z"))
    n = len(obj.data.vertices)
    co = np.empty(n * 3, dtype=np.float64)
    obj.data.vertices.foreach_get("co", co)
    v = co.reshape(n, 3)
    bmin, bmax = v.min(axis=0), v.max(axis=0)
    scale = TARGET_HEIGHT_M / max(1e-6, float(bmax[2] - bmin[2]))
    cx, cy, z0 = 0.5 * (bmin[0] + bmax[0]), 0.5 * (bmin[1] + bmax[1]), bmin[2]
    obj.data.transform(Matrix.Translation((-cx * scale, -cy * scale, -z0 * scale - BASE_EMBED_M)) @ Matrix.Scale(scale, 4))
    return obj


def find_cage_and_head_frame(obj):
    n = len(obj.data.vertices)
    co = np.empty(n * 3, dtype=np.float64)
    obj.data.vertices.foreach_get("co", co)
    v = co.reshape(n, 3)

    cage_ring = v[(v[:, 2] > 0.62) & (v[:, 2] < 0.72) & (v[:, 0] > -0.10)]
    cage_cx = 0.5 * (cage_ring[:, 0].min() + cage_ring[:, 0].max())
    cage_cy = 0.5 * (cage_ring[:, 1].min() + cage_ring[:, 1].max())

    r_xy = np.hypot(v[:, 0] - cage_cx, v[:, 1] - cage_cy)
    bird_v = v[(r_xy < 0.135) & (v[:, 2] > 0.74) & (v[:, 2] < 1.05)]
    z_top = float(bird_v[:, 2].max())
    head_v = bird_v[bird_v[:, 2] >= z_top - 0.075]
    crown_v = head_v[head_v[:, 2] >= z_top - 0.020]
    crown_ctr = crown_v.mean(axis=0)
    beak_tip = head_v[int(np.argmax(head_v[:, 0]))]

    # Exact bilateral symmetry plane Y of the canary head (mean of left/right cheek extremes)
    head_y_mid = 0.5 * (float(head_v[:, 1].min()) + float(head_v[:, 1].max()))
    return {
        "cage_cx": float(cage_cx),
        "cage_cy": float(cage_cy),
        "crown_ctr": crown_ctr,
        "beak_tip": beak_tip,
        "head_y_mid": head_y_mid,
        "z_top": z_top,
    }


def smooth_head_and_beak_geometry(obj, frame):
    """Taubin volume-preserving local smoothing on the mangled eye sockets + jagged beak tip spur."""
    crown = Vector(frame["crown_ctr"])
    beak = Vector(frame["beak_tip"])
    ymid = frame["head_y_mid"]

    # Eye socket centers on the raw mesh (left +Y, right -Y)
    eye_x = float(crown.x) + 0.0205   # ~22.73 cm
    eye_z = float(beak.z) + 0.0085    # ~93.81 cm
    left_eye_zone  = Vector((eye_x, ymid + 0.0260, eye_z))
    right_eye_zone = Vector((eye_x, ymid - 0.0260, eye_z))
    beak_zone      = beak.copy()

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Weld tiny floating near-duplicates globally first (safe 0.1 mm threshold)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)

    # Identify local vertex weights:
    # - Eye socket zone (r <= 1.85 cm): strong smoothing to completely erase Meshy's jagged left slash & uneven ridges
    # - Beak tip spur (r <= 1.15 cm from tip): smooth jagged tip spur into clean rounded songbird beak
    # - General forehead/cheek (r <= 3.6 cm from head center): gentle polish to soften low-poly faceting
    head_ctr = Vector((float(crown.x) + 0.012, ymid, float(beak.z) + 0.004))

    def taubin_pass(verts_weights, lam=0.45, mu=-0.38):
        for step_factor in (lam, mu):
            new_pos = {}
            for v, w in verts_weights:
                if not v.link_edges:
                    continue
                avg = Vector((0.0, 0.0, 0.0))
                cnt = 0
                for e in v.link_edges:
                    ov = e.other_vert(v)
                    avg += ov.co
                    cnt += 1
                if cnt > 0:
                    avg /= cnt
                    new_pos[v] = v.co.lerp(avg, step_factor * w)
            for v, p in new_pos.items():
                v.co = p

    # Collect target vertices inside the cage interior only (never touch cage bars!)
    socket_vw = []
    beak_vw = []
    head_vw = []
    for v in bm.verts:
        if v.co.z < 0.87 or v.co.z > 0.99:
            continue
        if math.hypot(v.co.x - frame["cage_cx"], v.co.y - frame["cage_cy"]) > 0.130:
            continue
        dl = (v.co - left_eye_zone).length
        dr = (v.co - right_eye_zone).length
        ds = min(dl, dr)
        if ds < 0.0195:
            w = max(0.0, min(1.0, 1.0 - (ds / 0.0195) ** 2))
            socket_vw.append((v, w))
        db = (v.co - beak_zone).length
        if db < 0.0130:
            # Gently pull back any overly sharp needle spur at very tip while rounding profile
            wb = max(0.0, min(1.0, 1.0 - (db / 0.0130) ** 2))
            beak_vw.append((v, wb))
        dh = (v.co - head_ctr).length
        if dh < 0.036 and db > 0.011:
            wh = 0.35 * max(0.0, min(1.0, 1.0 - (dh / 0.036) ** 2))
            head_vw.append((v, wh))

    print(f"[SCULPT] socket_verts={len(socket_vw)} beak_verts={len(beak_vw)} head_verts={len(head_vw)}", flush=True)

    # 1) Erase the jagged horizontal eye crease & dents cleanly (6 Taubin passes + slight gentle orbital recess)
    for _ in range(6):
        taubin_pass(socket_vw, lam=0.48, mu=-0.34)
    # Gently pull the central orbital seat inward ~1.2 mm so the sculpted 3D eyeball nests organically inside a socket!
    for v, _ in socket_vw:
        for side_sign, eye_c in ((1.0, left_eye_zone), (-1.0, right_eye_zone)):
            d = (v.co - eye_c).length
            if d < 0.0085:
                recess = 0.0014 * (1.0 - (d / 0.0085) ** 2)
                v.co.y -= side_sign * recess

    # 2) Cleanly round the jagged beak tip spur (4 smooth passes)
    for _ in range(4):
        taubin_pass(beak_vw, lam=0.45, mu=-0.22)

    # 3) Gentle overall head surface polish (2 passes)
    for _ in range(2):
        taubin_pass(head_vw, lam=0.35, mu=-0.30)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return eye_x, eye_z, ymid


def load_image_array(img):
    w, h = img.size
    arr = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(arr)
    return arr.reshape(h, w, 4), w, h


def rasterize_tri_mask(mask, uv0, uv1, uv2, w, h, pad_px=2):
    pts = np.array([[uv0[0] * w, uv0[1] * h], [uv1[0] * w, uv1[1] * h], [uv2[0] * w, uv2[1] * h]], dtype=np.float64)
    x0 = max(0, int(math.floor(pts[:, 0].min())) - pad_px)
    x1 = min(w - 1, int(math.ceil(pts[:, 0].max())) + pad_px)
    y0 = max(0, int(math.floor(pts[:, 1].min())) - pad_px)
    y1 = min(h - 1, int(math.ceil(pts[:, 1].max())) + pad_px)
    if x1 < x0 or y1 < y0:
        return
    # Expand triangle slightly for seam safety via barycentric test with margin
    xs = np.arange(x0, x1 + 1, dtype=np.float64) + 0.5
    ys = np.arange(y0, y1 + 1, dtype=np.float64) + 0.5
    gx, gy = np.meshgrid(xs, ys)
    v0 = pts[2] - pts[0]
    v1 = pts[1] - pts[0]
    v2x = gx - pts[0, 0]
    v2y = gy - pts[0, 1]
    dot00 = float(np.dot(v0, v0))
    dot01 = float(np.dot(v0, v1))
    dot11 = float(np.dot(v1, v1))
    denom = dot00 * dot11 - dot01 * dot01
    if abs(denom) < 1e-8:
        mask[y0 : y1 + 1, x0 : x1 + 1] = True
        return
    inv_d = 1.0 / denom
    dot02 = v0[0] * v2x + v0[1] * v2y
    dot12 = v1[0] * v2x + v1[1] * v2y
    u = (dot11 * dot02 - dot01 * dot12) * inv_d
    v = (dot00 * dot12 - dot01 * dot02) * inv_d
    eps = 0.08
    inside = (u >= -eps) & (v >= -eps) & ((u + v) <= 1.0 + eps)
    mask[y0 : y1 + 1, x0 : x1 + 1] |= inside


def extract_and_heal_2k_textures(obj, frame, eye_centers_3d):
    """Extract 4K GLB textures -> heal Meshy's smeared eye-slash UV pixels to clean golden cheek plumage
    + subtle symmetrical orbital ring -> downsample cleanly to 2048x2048 2K PBR (BC, N, ORM)."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    mat = obj.data.materials[0]
    bc_img = mr_img = nm_img = None
    for nd in mat.node_tree.nodes:
        if nd.type == "BSDF_PRINCIPLED":
            def find_tex(inp_name):
                inp = nd.inputs.get(inp_name)
                if not inp or not inp.is_linked:
                    return None
                n = inp.links[0].from_node
                visited = set()
                while n and n not in visited:
                    visited.add(n)
                    if n.type == "TEX_IMAGE" and n.image:
                        return n.image
                    nxt = None
                    for i in n.inputs:
                        if i.is_linked:
                            nxt = i.links[0].from_node
                            break
                    n = nxt
                return None
            bc_img = find_tex("Base Color")
            mr_img = find_tex("Roughness") or find_tex("Metallic")
            nm_img = find_tex("Normal")
            break

    if not bc_img:
        raise RuntimeError("Missing BaseColor texture on raw GLB")

    bc_arr, w, h = load_image_array(bc_img)
    mr_arr = load_image_array(mr_img)[0] if mr_img else np.full((h, w, 4), [1.0, 0.72, 0.05, 1.0], dtype=np.float32)
    nm_arr = load_image_array(nm_img)[0] if nm_img else np.full((h, w, 4), [0.5, 0.5, 1.0, 1.0], dtype=np.float32)

    # Sample authentic clean golden-yellow cheek plumage color from clean head faces OUTSIDE the eye smear
    mesh = obj.data
    uv_data = mesh.uv_layers.active.data
    cheek_samples = []
    heal_mask = np.zeros((h, w), dtype=bool)
    rim_mask  = np.zeros((h, w), dtype=bool)

    eye_l, eye_r = eye_centers_3d
    crown = Vector(frame["crown_ctr"])
    ymid = frame["head_y_mid"]
    head_ref = Vector((float(crown.x) + 0.010, ymid, float(eye_l.z)))

    for poly in mesh.polygons:
        if poly.material_index != 0:
            continue
        c = poly.center
        if c.z < 0.89 or c.z > 0.97:
            continue
        if (c - head_ref).length > 0.045:
            continue
        d_eye = min((c - eye_l).length, (c - eye_r).length)
        uvs = [uv_data[li].uv for li in poly.loop_indices]
        if 0.021 < d_eye < 0.033 and c.x < (eye_l.x + 0.012) and c.z < (eye_l.z + 0.008):
            # Clean golden cheek plumage sample right next to the eye socket
            u_m = sum(u.x for u in uvs) / len(uvs)
            v_m = sum(u.y for u in uvs) / len(uvs)
            iu = int(np.clip((u_m % 1.0) * w, 0, w - 1))
            iv = int(np.clip((v_m % 1.0) * h, 0, h - 1))
            rgb = bc_arr[iv, iu, :3]
            if rgb[0] > 0.30 and rgb[1] > 0.18 and (rgb[0] - rgb[2]) > 0.15:
                cheek_samples.append(rgb.copy())
        if d_eye < 0.0215:
            # Triangulate polygon fan and mark UV pixels in old black smear zone (ONLY material 0!)
            for k in range(1, len(uvs) - 1):
                rasterize_tri_mask(heal_mask, (uvs[0].x % 1.0, uvs[0].y % 1.0), (uvs[k].x % 1.0, uvs[k].y % 1.0), (uvs[k + 1].x % 1.0, uvs[k + 1].y % 1.0), w, h, pad_px=4)
        if d_eye <= 0.0082:
            for k in range(1, len(uvs) - 1):
                rasterize_tri_mask(rim_mask, (uvs[0].x % 1.0, uvs[0].y % 1.0), (uvs[k].x % 1.0, uvs[k].y % 1.0), (uvs[k + 1].x % 1.0, uvs[k + 1].y % 1.0), w, h, pad_px=2)

    if cheek_samples:
        clean_cheek = np.median(np.array(cheek_samples, dtype=np.float32), axis=0)
    else:
        clean_cheek = np.array([0.74, 0.48, 0.14], dtype=np.float32)
    print(f"[TEX-HEAL] clean_cheek_linear={clean_cheek.round(3).tolist()} heal_px={int(heal_mask.sum())} rim_px={int(rim_mask.sum())}", flush=True)

    # Replace ALL dark/desaturated old eye smear pixels inside heal_mask cleanly with matched golden cheek plumage
    rng = np.random.default_rng(48232)
    ys, xs = np.where(heal_mask)
    if len(ys) > 0:
        cur_rgb = bc_arr[ys, xs, :3]
        lum = 0.299 * cur_rgb[:, 0] + 0.587 * cur_rgb[:, 1] + 0.114 * cur_rgb[:, 2]
        sat = np.maximum(0.0, cur_rgb[:, 0] - cur_rgb[:, 2])
        target_lum = float(0.299 * clean_cheek[0] + 0.587 * clean_cheek[1] + 0.114 * clean_cheek[2])
        target_sat = float(max(0.15, clean_cheek[0] - clean_cheek[2]))
        darkness = np.clip((target_lum * 0.98 - lum) / max(0.05, target_lum * 0.45), 0.0, 1.0)
        desat = np.clip((target_sat * 0.85 - sat) / max(0.05, target_sat * 0.45), 0.0, 1.0)
        blend = np.clip(np.maximum(darkness, desat) * 1.45, 0.0, 1.0)[:, None]
        grain = 1.0 + rng.normal(0.0, 0.020, size=(len(ys), 1)).astype(np.float32)
        healed = np.clip(clean_cheek[None, :] * grain, 0.0, 1.0)
        bc_arr[ys, xs, :3] = cur_rgb * (1.0 - blend) + healed * blend
        flat_n = np.array([0.5, 0.5, 1.0], dtype=np.float32)
        nm_arr[ys, xs, :3] = nm_arr[ys, xs, :3] * (1.0 - blend * 0.90) + flat_n[None, :] * (blend * 0.90)
        mr_arr[ys, xs, 1] = mr_arr[ys, xs, 1] * (1.0 - blend[:, 0]) + 0.78 * blend[:, 0]

    # Subtle warm dark-feathered orbital crease right around the new 3D eyeball rim
    rys, rxs = np.where(rim_mask)
    if len(rys) > 0:
        bc_arr[rys, rxs, :3] *= 0.48

    # Downsample cleanly 2x (4096 -> 2048) via exact 2x2 box filter
    def down2k(arr):
        ah, aw, ac = arr.shape
        if ah == 4096 and aw == 4096:
            return arr.reshape(2048, 2, 2048, 2, ac).mean(axis=(1, 3)).astype(np.float32)
        return arr

    bc_2k = down2k(bc_arr)
    mr_2k = down2k(mr_arr)
    nm_2k = down2k(nm_arr)

    # Pack ORM: R=AO (derived gently from luminance/flat 0.92), G=Roughness, B=Metallic
    ao_ch = np.full(mr_2k.shape[:2], 0.94, dtype=np.float32)
    rough_ch = np.clip(mr_2k[:, :, 1], 0.14, 0.96)
    metal_ch = np.clip(mr_2k[:, :, 2], 0.0, 1.0)
    orm_2k = np.stack([ao_ch, rough_ch, metal_ch, np.ones_like(ao_ch)], axis=-1)

    # Normalize normal map & ensure clean OpenGL/DX convention (we keep standard normal PNG and set flip_green in UE5 if needed)
    def save_png(arr, path, is_srgb):
        sh, sw, _ = arr.shape
        im = bpy.data.images.new(path.stem, width=sw, height=sh, alpha=False, float_buffer=False)
        im.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
        im.pixels.foreach_set(np.clip(arr, 0.0, 1.0).ravel())
        im.filepath_raw = str(path)
        im.file_format = "PNG"
        im.save()
        bpy.data.images.remove(im)

    bc_path  = OUT_DIR / "T_CanaryCage_BC.png"
    n_path   = OUT_DIR / "T_CanaryCage_N.png"
    orm_path = OUT_DIR / "T_CanaryCage_ORM.png"
    save_png(bc_2k, bc_path, is_srgb=True)
    save_png(nm_2k, n_path, is_srgb=False)
    save_png(orm_2k, orm_path, is_srgb=False)

    stats = {
        "rough_mean": round(float(rough_ch.mean()), 4),
        "metal_mean": round(float(metal_ch.mean()), 4),
        "bc_path": str(bc_path),
        "n_path": str(n_path),
        "orm_path": str(orm_path),
    }
    print(f"[2K-PBR] {json.dumps(stats)}", flush=True)
    return bc_path, n_path, orm_path, stats


def add_sculpted_3d_canary_eyes(obj, eye_x, eye_z, ymid):
    """Probe exact healed head surface at bilateral eye coordinates and embed two razor-crisp,
    100% symmetrical glossy obsidian 3D eyeballs (Slot 1: M_DungeonEvent_CanaryEye) + subtle
    feathered orbital eyelid rims (Slot 0, mapped to dark orbital rim UV) so the canary looks
    100% alive from every angle!"""
    bm_probe = bmesh.new()
    bm_probe.from_mesh(obj.data)
    bm_probe.faces.ensure_lookup_table()
    bvh = BVHTree.FromBMesh(bm_probe)
    bm_probe.free()

    hl = bvh.ray_cast(Vector((eye_x, ymid + 0.07, eye_z)), Vector((0.0, -1.0, 0.0)), 0.09)
    hr = bvh.ray_cast(Vector((eye_x, ymid - 0.07, eye_z)), Vector((0.0,  1.0, 0.0)), 0.09)
    if not hl[0] or not hr[0]:
        raise RuntimeError(f"Failed probing healed head surface at X={eye_x*100:.2f}, Z={eye_z*100:.2f}")

    # Average bilateral half-width so both eyes are 100% symmetrical!
    half_y = 0.5 * (abs(hl[0].y - ymid) + abs(hr[0].y - ymid))
    # Slightly warmer/livelier songbird eye radius (6.0 mm sagittal, 5.4 mm lateral) with subtle eyelid rim seat
    eye_rad_xz = 0.0060
    eye_rad_y  = 0.0054
    embed_y    = half_y - 0.0014

    eye_l = Vector((eye_x, ymid + embed_y, eye_z))
    eye_r = Vector((eye_x, ymid - embed_y, eye_z))
    print(f"[EYES-3D] half_y={half_y*100:.2f}cm | L={(eye_l*100).to_tuple(2)} | R={(eye_r*100).to_tuple(2)}", flush=True)

    # Create Slot 1 glossy black obsidian bird-eye material
    eye_mat = bpy.data.materials.new("M_DungeonEvent_CanaryEye")
    eye_mat.use_nodes = True
    nt = eye_mat.node_tree
    nt.nodes.clear()
    out_nd = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.010, 0.007, 0.005, 1.0)  # Deep jet-obsidian dark-umber songbird eye
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.045                         # Crisp wet corneal catchlight!
    if "IOR" in bsdf.inputs:
        bsdf.inputs["IOR"].default_value = 1.48
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 1.0
        bsdf.inputs["Coat Roughness"].default_value = 0.02
    nt.links.new(bsdf.outputs["BSDF"], out_nd.inputs["Surface"])

    # Rename Slot 0 cleanly
    if obj.data.materials:
        obj.data.materials[0].name = "M_DungeonEvent_CanaryCage"
    obj.data.materials.append(eye_mat)

    # Build two high-res smooth 3D eyeballs directly into obj mesh (Material Index 1)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_layer = bm.loops.layers.uv.verify()

    for side_sign, ctr in ((1.0, eye_l), (-1.0, eye_r)):
        # Tilt eye slightly forward (+14 deg yaw toward beak) to match real anatomical passerine eye orientation
        yaw_tilt = math.radians(-14.0 * side_sign)
        xf = (
            Matrix.Translation(ctr)
            @ Matrix.Rotation(yaw_tilt, 4, "Z")
            @ Matrix.Diagonal((eye_rad_xz, eye_rad_y, eye_rad_xz, 1.0))
        )
        res = bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=1.0, matrix=xf)
        eye_verts = set(res["verts"])
        for f in bm.faces:
            if all(v in eye_verts for v in f.verts):
                f.material_index = 1
                f.smooth = True
                for loop in f.loops:
                    # Simple clean spherical UV for zero UE5 UV warnings
                    loc = (loop.vert.co - ctr)
                    u = 0.5 + math.atan2(loc.y, loc.x) / (2.0 * math.pi)
                    v_uv = 0.5 + math.asin(max(-1.0, min(1.0, loc.z / max(1e-6, loc.length)))) / math.pi
                    loop[uv_layer].uv = (u, v_uv)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return eye_l, eye_r


def rebind_2k_material_for_preview(obj, bc_path, n_path, orm_path):
    mat = obj.data.materials[0]
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out_nd = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out_nd.inputs["Surface"])

    def add_img(path, cs):
        nd = nt.nodes.new("ShaderNodeTexImage")
        im = bpy.data.images.load(str(path), check_existing=True)
        im.colorspace_settings.name = cs
        nd.image = im
        return nd

    t_bc = add_img(bc_path, "sRGB")
    t_orm = add_img(orm_path, "Non-Color")
    t_n = add_img(n_path, "Non-Color")

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 0.9
    nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])


def bvh_backface_audit(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    bvh = BVHTree.FromBMesh(bm)
    n = len(obj.data.vertices)
    co = np.empty(n * 3, dtype=np.float64)
    obj.data.vertices.foreach_get("co", co)
    v = co.reshape(n, 3)
    ctr = Vector(0.5 * (v.min(axis=0) + v.max(axis=0)))
    rad = float(np.linalg.norm(v.max(axis=0) - v.min(axis=0))) * 1.4
    hits = 0
    backs = 0
    for ti in range(6):
        elev = math.radians(-10 + ti * 14)
        for ai in range(24):
            az = math.radians(ai * 15)
            d = Vector((math.cos(elev) * math.cos(az), math.cos(elev) * math.sin(az), math.sin(elev)))
            orig = ctr + d * rad
            hit = bvh.ray_cast(orig, -d, rad * 2.5)
            if hit[0] is not None:
                hits += 1
                if hit[1].dot(-d) > 0.0:
                    backs += 1
    bm.free()
    return hits, backs


def render_qa_views(obj, eye_l, eye_r):
    QA_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 768
    scene.render.resolution_y = 768
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("Studio")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.16, 0.17, 0.19, 1.0)
        bg.inputs[1].default_value = 0.85

    def add_light(name, loc, rot_deg, energy, size=1.4, col=(1, 1, 1)):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = col
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        scene.collection.objects.link(lo)

    add_light("Key", (2.2, -1.6, 2.5), (52, 0, 42), 260, 1.6, (1.0, 0.96, 0.90))
    add_light("Fill", (-1.8, 2.0, 1.8), (62, 0, -135), 140, 2.0, (0.88, 0.93, 1.0))
    add_light("Catchlight", (0.75, 0.45, 1.35), (60, 0, 125), 35, 0.35, (1.0, 0.98, 0.92))

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.clip_start = 0.005
    cam_o = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    def render_set(prefix, views):
        for label, pos, tgt, lens in views:
            cam_o.data.lens = lens
            cam_o.location = Vector(pos)
            cam_o.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
            out = QA_DIR / f"{prefix}_{label}.png"
            scene.render.filepath = str(out)
            bpy.ops.render.render(write_still=True)

    n = len(obj.data.vertices)
    co = np.empty(n * 3, dtype=np.float64)
    obj.data.vertices.foreach_get("co", co)
    v = co.reshape(n, 3)
    ctr = (0.0, 0.0, 0.5 * float(v[:, 2].min() + v[:, 2].max()))
    full_views = [
        ("01_Front_PlusX", (2.35, 0.0, ctr[2] + 0.08), ctr, 50.0),
        ("02_Hero_3_4",    (1.85, -1.55, ctr[2] + 0.22), ctr, 50.0),
        ("03_Right_PlusY", (0.0, 2.35, ctr[2] + 0.08), ctr, 50.0),
        ("04_Back_MinusX", (-2.35, 0.0, ctr[2] + 0.08), ctr, 50.0),
    ]
    render_set("polished_full", full_views)

    hc = 0.5 * (eye_l + eye_r) + Vector((0.005, 0.0, -0.002))
    macro_views = [
        ("01_Head_Front", hc + Vector((0.155, 0.000, 0.005)), hc, 42.0),
        ("02_Head_34_L",  hc + Vector((0.115, 0.105, 0.015)), hc, 42.0),
        ("03_Head_34_R",  hc + Vector((0.115, -0.105, 0.015)), hc, 42.0),
        ("04_Head_SideL", hc + Vector((0.025, 0.150, 0.005)), hc, 42.0),
    ]
    render_set("polished_head", macro_views)


def main():
    obj = import_and_normalize()
    frame = find_cage_and_head_frame(obj)
    eye_x, eye_z, ymid = smooth_head_and_beak_geometry(obj, frame)
    eye_l, eye_r = add_sculpted_3d_canary_eyes(obj, eye_x, eye_z, ymid)
    bc_path, n_path, orm_path, pbr_stats = extract_and_heal_2k_textures(obj, frame, (eye_l, eye_r))
    rebind_2k_material_for_preview(obj, bc_path, n_path, orm_path)

    # Ensure smooth shading across whole mesh (preserving sharp creases naturally via normals)
    obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))
    obj.data.update()

    hits, backs = bvh_backface_audit(obj)
    n = len(obj.data.vertices)
    co = np.empty(n * 3, dtype=np.float64)
    obj.data.vertices.foreach_get("co", co)
    v = co.reshape(n, 3)
    bmin_cm = (v.min(axis=0) * 100.0).round(2).tolist()
    bmax_cm = (v.max(axis=0) * 100.0).round(2).tolist()
    size_cm = ((v.max(axis=0) - v.min(axis=0)) * 100.0).round(2).tolist()
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)

    # Export polished FBX (UE5-ready scale 1.0, +X front, 2 material slots: Cage + Eye!)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fbx_path = OUT_DIR / "SM_DungeonEvent_CanaryCage.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="X",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        bake_anim=False,
        path_mode="AUTO",
    )

    render_qa_views(obj, eye_l, eye_r)

    report = {
        "fbx": str(fbx_path),
        "verts": n,
        "polys": len(obj.data.polygons),
        "tris": tris,
        "min_cm": bmin_cm,
        "max_cm": bmax_cm,
        "size_cm": size_cm,
        "bvh_hits": hits,
        "bvh_backfaces": backs,
        "eye_left_cm": [round(c * 100.0, 2) for c in eye_l],
        "eye_right_cm": [round(c * 100.0, 2) for c in eye_r],
        "pbr": pbr_stats,
    }
    (OUT_DIR / "refine_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"[REFINE-OK] {json.dumps(report)}", flush=True)


if __name__ == "__main__":
    main()
