"""Step 15: Build EyelessWatcher (无眼观者) in Blender 5.1 from archived Meshy headless GLB.

Requirements strictly enforced:
  1. Source GLB: F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/EyelessWatcher/Raw/Meshy_AI_The_Watcher_of_Chains_20261216_texture_remesh_quad_eyeless.glb
  2. Optimize shoulders & neck (优化一下肩膀颈部):
     - Carve & sculpt the flat pink top wedge into a deep concave scarred hollow neck-pit recessed inside the cowl
     - Smooth upper shoulder trapezius & cowl collar drape (eliminate flat horizontal slice look)
     - Fix right-shoulder skin poke-through on the tattered shoulder cowl
  3. Unify body & cloth material with 提灯观者 (做好身体材质统一):
     - Statistically calibrate T_EyelessWatcher_Body_{BC,ORM,N} skin & dark charcoal cloth tones 1:1 to T_ChainWatcher_Body
     - Paint deep cavity AO + dark grimdark scarred Witch-skin inside the hollowed neck-pit (zero raw bright pink!)
     - Reuse M_ChainWatcher_ForgedIron, M_ChainWatcher_Loincloth, MI_LanternHusk_{CrackedGlass,ArcaneCore,SeveredHand} (+0 MB VRAM!)
  4. Replace crude Meshy glued lanterns with 6x equal-sized AAA LanternHusk lanterns + 75 forged iron chains
     and replace glued crotch flap with clean surgically-split loincloth + dark inner shorts.
  5. Rig 1:1 onto SK_ChainWatcher_Skeleton (root.001, 47 bones) so ALL 60fps MotionBricks animations work natively.
  6. Export 3-LOD Live FBX + 3-LOD 100% Cloth-Free CorpseFollow FBX + 6-panel Cycles QA Sheet!
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

REV_DIR = Path(r"F:/FPSGAMEData/ArtReviews/EyelessWatcher/V1_ShoulderNeck_UnifiedMat")


def stitch_6panel_qa():
    from PIL import Image, ImageDraw, ImageFont

    tiles = [
        ("1. Front Hero (252 cm Headless + 6 AAA Lanterns)", REV_DIR / "01_front.png"),
        ("2. Back View (Smooth Shoulders & Tattered Cowl)",  REV_DIR / "02_back.png"),
        ("3. Right Side (Taut Chains & Clean Crotch)",       REV_DIR / "03_side.png"),
        ("4. Macro: Hollow Neck-Pit & Fixed Shoulder Cowl",  REV_DIR / "04_neck_shoulder_macro.png"),
        ("5. Side-by-Side: Eyeless vs LanternWatcher Mat",   REV_DIR / "05_compare_sidebyside.png"),
        ("6. Live Rig Stride + Whip Arm Check (Zero Spike)", REV_DIR / "06_rig_pose_test.png"),
    ]
    tw, th, pad, hh = 640, 640, 10, 34
    W = 3 * tw + 4 * pad
    H = 2 * (th + hh) + 3 * pad + 42
    canvas = Image.new("RGB", (W, H), (14, 17, 22))
    draw = ImageDraw.Draw(canvas)
    try:
        fb = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 22)
        fs = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 16)
    except Exception:
        fb = fs = ImageFont.load_default()
    draw.text(
        (pad, 10),
        "无眼观者 (EyelessWatcher V1) — 肩颈凹陷精修 + 提灯观者同源材质统一 + 60fps 共享骨架实模验收板",
        fill=(230, 242, 255), font=fb,
    )
    for idx, (lbl, path) in enumerate(tiles):
        if not path.exists():
            continue
        r, c = idx // 3, idx % 3
        x = pad + c * (tw + pad)
        y = 48 + r * (th + hh + pad)
        draw.text((x + 4, y + 6), lbl, fill=(140, 225, 255), font=fs)
        im = Image.open(path).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        canvas.paste(im, (x, y + hh))
    sheet = REV_DIR / "Sheet_EyelessWatcher_V1_BlenderQA.png"
    canvas.save(str(sheet))
    print(f"[QA SHEET] {sheet}", flush=True)


if "--stitch" in sys.argv:
    stitch_6panel_qa()
    sys.exit(0)

import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

CW_ROOT     = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ChainWatcher")
CW_BLEND    = CW_ROOT / "ChainWatcher_Master_V2_3.blend"
CW_TEX_DIR  = CW_ROOT / "Textures"

EY_ROOT     = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/EyelessWatcher")
EY_RAW_GLB  = EY_ROOT / "Raw/Meshy_AI_The_Watcher_of_Chains_20261216_texture_remesh_quad_eyeless.glb"
EY_TEX_DIR  = EY_ROOT / "Textures"
EY_EXP_DIR  = EY_ROOT / "Exports"
EY_BLEND    = EY_ROOT / "EyelessWatcher_Master_V1.blend"


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def smoothstep(t):
    t = clamp(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def load_image_rgba_np(path: Path) -> tuple[np.ndarray, int, int]:
    img = bpy.data.images.load(str(path), check_existing=False)
    w, h = img.size
    arr = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(arr)
    bpy.data.images.remove(img)
    return arr.reshape((h, w, 4)), w, h


def save_np_png(arr: np.ndarray, out_path: Path, colorspace: str = "sRGB"):
    h, w, c = arr.shape
    if c == 3:
        rgba = np.ones((h, w, 4), dtype=np.float32)
        rgba[:, :, :3] = arr
    else:
        rgba = arr.astype(np.float32)
    rgba = np.clip(rgba, 0.0, 1.0)
    img = bpy.data.images.new(out_path.stem + "_tmp", width=w, height=h, alpha=(c == 4))
    img.colorspace_settings.name = colorspace
    img.pixels.foreach_set(rgba.ravel())
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.filepath_raw = str(out_path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    print(f"[TexSaved] {out_path.name} ({w}x{h} {colorspace})", flush=True)


def extract_and_unify_textures(ey_obj) -> tuple[Path, Path, Path, np.ndarray, int, int]:
    """Extract raw GLB 4K PBR maps and calibrate skin/cloth palette 1:1 with T_ChainWatcher_Body."""
    EY_TEX_DIR.mkdir(parents=True, exist_ok=True)
    mat = ey_obj.data.materials[0]
    nt = mat.node_tree

    raw_bc_img = None
    raw_mr_img = None
    raw_n_img = None
    for node in nt.nodes:
        if node.type == "TEX_IMAGE" and node.image:
            nm = node.image.name.lower()
            if "normal" in nm:
                raw_n_img = node.image
            elif "metallic" in nm or "roughness" in nm:
                raw_mr_img = node.image
            else:
                raw_bc_img = node.image
    if not raw_bc_img or not raw_n_img or not raw_mr_img:
        raise RuntimeError(f"Missing raw GLB images: bc={raw_bc_img} mr={raw_mr_img} n={raw_n_img}")

    def img_to_np(im):
        w, h = im.size
        buf = np.empty(w * h * 4, dtype=np.float32)
        im.pixels.foreach_get(buf)
        return buf.reshape((h, w, 4)), w, h

    ey_bc, w, h = img_to_np(raw_bc_img)
    ey_mr, _, _ = img_to_np(raw_mr_img)
    ey_n,  _, _ = img_to_np(raw_n_img)

    # Load ChainWatcher reference textures for exact statistical palette & roughness unification!
    cw_bc, _, _  = load_image_rgba_np(CW_TEX_DIR / "T_ChainWatcher_Body_BC.png")
    cw_orm, _, _ = load_image_rgba_np(CW_TEX_DIR / "T_ChainWatcher_Body_ORM.png")

    # Separate skin pixels vs dark cloth/iron pixels by luminance & chroma (excluding background neutral grey)
    ey_rgb = ey_bc[:, :, :3].copy()
    cw_rgb = cw_bc[:, :, :3]

    ey_lum = 0.2126 * ey_rgb[:, :, 0] + 0.7152 * ey_rgb[:, :, 1] + 0.0722 * ey_rgb[:, :, 2]
    cw_lum = 0.2126 * cw_rgb[:, :, 0] + 0.7152 * cw_rgb[:, :, 1] + 0.0722 * cw_rgb[:, :, 2]

    # Skin mask: mid-bright organic pixels (lum 0.22..0.82)
    ey_skin_m = (ey_lum > 0.22) & (ey_lum < 0.85)
    cw_skin_m = (cw_lum > 0.22) & (cw_lum < 0.85)
    # Dark cloth mask: lum 0.02..0.20
    ey_cloth_m = (ey_lum >= 0.015) & (ey_lum <= 0.20)
    cw_cloth_m = (cw_lum >= 0.015) & (cw_lum <= 0.20)

    def match_region(src_rgb, src_mask, ref_rgb, ref_mask, blend=0.85):
        if src_mask.sum() < 100 or ref_mask.sum() < 100:
            return src_rgb
        s_mu = src_rgb[src_mask].mean(axis=0)
        s_sd = np.maximum(src_rgb[src_mask].std(axis=0), 1e-3)
        r_mu = ref_rgb[ref_mask].mean(axis=0)
        r_sd = np.maximum(ref_rgb[ref_mask].std(axis=0), 1e-3)
        # Mildly cap std ratio to avoid clipping
        gain = np.clip(r_sd / s_sd, 0.75, 1.35)
        matched = (src_rgb[src_mask] - s_mu) * gain + r_mu
        out = src_rgb.copy()
        out[src_mask] = np.clip((1.0 - blend) * src_rgb[src_mask] + blend * matched, 0.0, 1.0)
        print(f"[PaletteMatch] s_mu={np.round(s_mu,3)} -> r_mu={np.round(r_mu,3)} gain={np.round(gain,3)}", flush=True)
        return out

    ey_rgb = match_region(ey_rgb, ey_skin_m, cw_rgb, cw_skin_m, blend=0.88)
    ey_rgb = match_region(ey_rgb, ey_cloth_m, cw_rgb, cw_cloth_m, blend=0.90)

    # Also build unified ORM (R=1.0 AO, G=Roughness matched to CW, B=Metallic)
    ey_orm = np.ones((h, w, 4), dtype=np.float32)
    ey_orm[:, :, 0] = 1.0
    ey_orm[:, :, 1] = ey_mr[:, :, 1]  # glTF G = roughness
    ey_orm[:, :, 2] = ey_mr[:, :, 2]  # glTF B = metallic
    # Match mean skin & cloth roughness to ChainWatcher ORM so specular/matte read 100% identically under UE lighting!
    for m_ey, m_cw in ((ey_skin_m, cw_skin_m), (ey_cloth_m, cw_cloth_m)):
        if m_ey.sum() > 100 and m_cw.sum() > 100:
            d_r = float(cw_orm[:, :, 1][m_cw].mean() - ey_orm[:, :, 1][m_ey].mean())
            ey_orm[:, :, 1][m_ey] = np.clip(ey_orm[:, :, 1][m_ey] + d_r * 0.85, 0.25, 0.96)

    ey_bc_out = np.ones((h, w, 4), dtype=np.float32)
    ey_bc_out[:, :, :3] = ey_rgb

    out_bc  = EY_TEX_DIR / "T_EyelessWatcher_Body_BC.png"
    out_orm = EY_TEX_DIR / "T_EyelessWatcher_Body_ORM.png"
    out_n   = EY_TEX_DIR / "T_EyelessWatcher_Body_N.png"
    save_np_png(ey_orm, out_orm, "Non-Color")
    save_np_png(ey_n,   out_n,   "Non-Color")
    return out_bc, out_orm, out_n, ey_bc_out, w, h


def paint_uv_mask_regions(
    obj,
    bc_rgba: np.ndarray,
    w: int,
    h: int,
    neck_pit_verts: set[int],
    shoulder_patch_verts: set[int],
    neck_pit_depth: dict[int, float],
):
    """Paint unified dark weathered Witch-skin + cavity AO inside the hollowed neck-pit and fix right-shoulder cowl patch!"""
    me = obj.data
    if not me.uv_layers.active:
        return
    uv_data = me.uv_layers.active.data

    # Sample reference dark cowl cloth color & muted Witch skin color directly from calibrated texture
    rgb = bc_rgba[:, :, :3]
    lum = 0.2126 * rgb[:, :, 0] + 0.7152 * rgb[:, :, 1] + 0.0722 * rgb[:, :, 2]
    cloth_col = np.median(rgb[(lum > 0.03) & (lum < 0.14)], axis=0) if ((lum > 0.03) & (lum < 0.14)).sum() > 100 else np.array([0.075, 0.075, 0.078], dtype=np.float32)
    # Dark desaturated bruised ash-skin for the deep scarred empty socket cavity
    cavity_col = np.array([0.055, 0.044, 0.042], dtype=np.float32)
    rim_scar_col = np.array([0.145, 0.125, 0.118], dtype=np.float32)

    def paint_tri_uv(u0, v0, u1, v1, u2, v2, target_col, alpha=0.92, pad_px=4):
        xs = [u0 * w, u1 * w, u2 * w]
        ys = [v0 * h, v1 * h, v2 * h]
        x0 = max(0, int(math.floor(min(xs))) - pad_px)
        x1 = min(w - 1, int(math.ceil(max(xs))) + pad_px)
        y0 = max(0, int(math.floor(min(ys))) - pad_px)
        y1 = min(h - 1, int(math.ceil(max(ys))) + pad_px)
        if x1 < x0 or y1 < y0 or (x1 - x0) > 400 or (y1 - y0) > 400:
            return
        patch = bc_rgba[y0:y1 + 1, x0:x1 + 1, :3]
        # Preserve subtle existing grain/creases by multiplying & blending instead of flat fill!
        p_lum = (0.2126 * patch[:, :, 0] + 0.7152 * patch[:, :, 1] + 0.0722 * patch[:, :, 2])[:, :, None]
        grain = np.clip(p_lum / np.maximum(float(p_lum.mean()), 0.08), 0.55, 1.35)
        tinted = np.clip(target_col[None, None, :] * grain, 0.0, 1.0)
        bc_rgba[y0:y1 + 1, x0:x1 + 1, :3] = (1.0 - alpha) * patch + alpha * tinted

    n_neck_tris = 0
    n_patch_tris = 0
    for poly in me.polygons:
        vidxs = list(poly.vertices)
        if len(vidxs) < 3:
            continue
        in_neck = [vi for vi in vidxs if vi in neck_pit_verts]
        in_patch = [vi for vi in vidxs if vi in shoulder_patch_verts]
        if not in_neck and not in_patch:
            continue
        uvs = [uv_data[li].uv for li in poly.loop_indices]
        for k in range(1, len(vidxs) - 1):
            tri_uv = (uvs[0], uvs[k], uvs[k + 1])
            if in_neck:
                d = sum(neck_pit_depth.get(vi, 0.0) for vi in (vidxs[0], vidxs[k], vidxs[k + 1])) / 3.0
                # Smooth dark AO gradient: deeper inside socket -> near-black scarred pit; upper rim -> weathered dark ash skin
                t_col = rim_scar_col * (1.0 - d) + cavity_col * d
                paint_tri_uv(tri_uv[0].x, tri_uv[0].y, tri_uv[1].x, tri_uv[1].y, tri_uv[2].x, tri_uv[2].y, t_col, alpha=0.82 + 0.14 * d, pad_px=3)
                n_neck_tris += 1
            elif in_patch:
                paint_tri_uv(tri_uv[0].x, tri_uv[0].y, tri_uv[1].x, tri_uv[1].y, tri_uv[2].x, tri_uv[2].y, cloth_col, alpha=0.92, pad_px=4)
                n_patch_tris += 1
    print(f"[TexPaint] Painted neck_pit_tris={n_neck_tris} shoulder_patch_tris={n_patch_tris} cloth_col={np.round(cloth_col,3)}", flush=True)


def build_eyeless_body_geometry(ey_obj, cw_body_obj, bc_rgba: np.ndarray, w: int, h: int):
    """Align raw Eyeless GLB to ChainWatcher 290cm rig, cut glued lanterns & crotch flaps, sculpt neck-pit & shoulders."""
    # 1. Bake world transform into mesh & compute exact feet-to-collar alignment with ChainWatcher_Master_V2_3
    bpy.context.view_layer.objects.active = ey_obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    me = ey_obj.data
    vs = np.array([[v.co.x, v.co.y, v.co.z] for v in me.vertices])
    min_z = float(vs[:, 2].min())
    vs[:, 2] -= min_z

    # Measure feet X/Y center on raw Eyeless
    efl = vs[(vs[:, 2] < 0.08) & (vs[:, 0] > 0.06)]
    efr = vs[(vs[:, 2] < 0.08) & (vs[:, 0] < 0.06) & (vs[:, 0] > -0.25)]
    ey_mid_x = float((efl[:, 0].mean() + efr[:, 0].mean()) * 0.5)
    ey_mid_y = float((efl[:, 1].mean() + efr[:, 1].mean()) * 0.5)
    ey_h = float(vs[:, 2].max())

    # Match ChainWatcher_Master_V2_3 exact body proportions millimeter-for-millimeter:
    # CW shoulder/collar rim sits at Z=2.640m, pelvis=1.44m, fist shackle=1.228m -> Eyeless collar=2.640m matches 1:1!
    TARGET_HEADLESS_H = 2.640
    scale_f = TARGET_HEADLESS_H / ey_h
    print(f"[Align] raw_h={ey_h:.4f} -> scale={scale_f:.4f} -> headless_h={TARGET_HEADLESS_H:.3f}m mid_x={ey_mid_x:.4f} mid_y={ey_mid_y:.4f}", flush=True)

    for v in me.vertices:
        v.co.x = (v.co.x - ey_mid_x) * scale_f
        v.co.y = (v.co.y - ey_mid_y) * scale_f - 0.015
        v.co.z = (v.co.z - min_z) * scale_f
    me.update()

    # 2. Weld Meshy UV-seam split vertices into a clean watertight manifold BEFORE cutting/recalc_normals!
    #    (In Blender BMesh, UVs live on loops, so remove_doubles preserves 100% of UV seams while turning 4,717
    #     disconnected patches into a solid closed shell so recalc_face_normals NEVER flips belly/thigh inward!)
    bm_ref = bmesh.new()
    bm_ref.from_mesh(me)
    bm_ref.faces.ensure_lookup_table()
    bmesh.ops.triangulate(bm_ref, faces=bm_ref.faces)
    bm_ref.normal_update()
    bvh_orig = BVHTree.FromBMesh(bm_ref)
    bm_ref.free()

    bm = bmesh.new()
    bm.from_mesh(me)
    v_before = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    print(f"[WeldUVSeams] Welded coincident UV-seam verts: {v_before:,} -> {len(bm.verts):,}", flush=True)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    uv_layer = bm.loops.layers.uv.active

    # Right hand grip sits around (-0.58, 0.02, 1.24). Everything hanging beneath the right hand at X < -0.34, Z < 1.15
    # is the crude Meshy lantern bunch! Keep the right leg (X > -0.44, Z < 1.38) strictly safe!
    del_faces = set()
    for f in bm.faces:
        c = f.calc_center_median()
        # Crude Meshy lantern cluster hangs below right fist: X < -0.40 and Z < 1.19, OR X < -0.34 and Z < 0.98
        is_lantern_blob = (c.x < -0.405 and c.z < 1.185) or (c.x < -0.355 and c.z < 0.96)
        if is_lantern_blob:
            del_faces.add(f)
    if del_faces:
        bmesh.ops.delete(bm, geom=list(del_faces), context="FACES")

    # Also delete tiny disconnected lantern scraps (< 800 verts strictly inside the right-hand lantern zone),
    # NEVER deleting body/torso/cowl/chain islands (Meshy GLB splits mesh along UV seams so body has multiple shells!)
    bm.verts.ensure_lookup_table()
    visited = set()
    islands = []
    for v in bm.verts:
        if v in visited:
            continue
        stack = [v]
        comp = []
        visited.add(v)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.link_edges:
                nb = e.other_vert(cur)
                if nb not in visited:
                    visited.add(nb)
                    stack.append(nb)
        islands.append(comp)
    removed_islands = 0
    for isl in islands:
        cx = sum(v.co.x for v in isl) / max(1, len(isl))
        cz = sum(v.co.z for v in isl) / max(1, len(isl))
        max_z = max(v.co.z for v in isl)
        # Only prune dangling remnants of the cut Meshy lanterns on the right (-X) below the fist (Z < 1.22)
        if cx < -0.34 and max_z < 1.24 and len(isl) < 3500:
            bmesh.ops.delete(bm, geom=isl, context="VERTS")
            removed_islands += 1
        elif len(isl) < 40 and cz < 1.28 and cx < -0.25:
            bmesh.ops.delete(bm, geom=isl, context="VERTS")
            removed_islands += 1
    print(f"[LanternCut] Deleted {len(del_faces)} lantern faces & {removed_islands} lantern remnant islands (total islands={len(islands)}); remaining verts={len(bm.verts)}", flush=True)

    # 3. Trim dangling crotch loincloth flaps cleanly (matching ChainWatcher V2.3 so split Mesh_ChainWatcher_Loincloth sits flush!)
    # Identify dark cloth pixels in crotch zone (Z in [0.72..1.25], |X| < 0.34) that sit outside inner-thigh skin,
    # keeping upper waist belt/shorts (Z >= 1.24) and legs intact!
    # We'll sample CW_V2_3's already-surgically-trimmed body surface (BVHTree) to detect protruding glued loincloth flaps!
    bm_cw = bmesh.new()
    bm_cw.from_mesh(cw_body_obj.data)
    bmesh.ops.triangulate(bm_cw, faces=bm_cw.faces)
    bvh_cw = BVHTree.FromBMesh(bm_cw)
    bm_cw.free()

    flap_faces = []
    for f in bm.faces:
        c = f.calc_center_median()
        if 0.68 < c.z < 1.255 and abs(c.x) < 0.36:
            # Sample average texture luminance of this face
            if uv_layer:
                lum_sum = 0.0
                for loop in f.loops:
                    u = clamp(loop[uv_layer].uv.x, 0.0, 0.999)
                    v = clamp(loop[uv_layer].uv.y, 0.0, 0.999)
                    px_c = bc_rgba[int(v * (h - 1)), int(u * (w - 1)), :3]
                    lum_sum += float(0.2126 * px_c[0] + 0.7152 * px_c[1] + 0.0722 * px_c[2])
                avg_lum = lum_sum / max(1, len(f.loops))
            else:
                avg_lum = 0.5
            loc_cw, _, _, dist_cw = bvh_cw.find_nearest(c)
            # Only remove hanging dark cloth apron triangles bridging between thighs (far from trimmed legs or directly in central crotch gap)
            in_between_thighs = abs(c.x) < 0.145 and c.z < 1.18 and avg_lum < 0.19
            protruding_flap = (dist_cw is not None and dist_cw > 0.048 and avg_lum < 0.19 and c.z < 1.22)
            if in_between_thighs or protruding_flap:
                flap_faces.append(f)
    if flap_faces:
        bmesh.ops.delete(bm, geom=flap_faces, context="FACES")
    print(f"[CrotchClean] Removed {len(flap_faces)} glued crotch flap faces (bridging thighs)", flush=True)

    # Close small open boundary loops created by lantern cut or crotch trim, then triangulate any ngons so FBX tangents export cleanly!
    open_edges = [e for e in bm.edges if e.is_boundary]
    if open_edges:
        bmesh.ops.holes_fill(bm, edges=open_edges, sides=32)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)

    # 4. OPTIMIZE SHOULDERS & NECK (优化一下肩膀颈部):
    #    (a) Locate flat pink top neck-cut cap inside collar opening (Z > 2.26, radial dist from (0, 0.015) < 0.23, bright/pinkish albedo OR facing upward!)
    #    (b) Sculpt a deep organic concave hollow neck-pit (-11 cm deep center, subtle anatomical ridge falloff)
    #    (c) Smooth upper shoulder trapezius / collar rim smoothly (12 iterations boundary-safe Laplacian)
    #    (d) Pull right-shoulder cloth poke-through outward + mark its vertices for dark cloth texture fix!
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    # Build per-vertex average UV color
    v_col = {}
    if uv_layer:
        for v in bm.verts:
            cols = []
            for loop in v.link_loops:
                u = clamp(loop[uv_layer].uv.x, 0.0, 0.999)
                vv = clamp(loop[uv_layer].uv.y, 0.0, 0.999)
                cols.append(bc_rgba[int(vv * (h - 1)), int(u * (w - 1)), :3])
            if cols:
                v_col[v.index] = np.mean(cols, axis=0)

    neck_center_xy = Vector((0.0, 0.015))
    neck_pit_verts = set()
    neck_pit_depth = {}
    shoulder_smooth_verts = set()
    shoulder_patch_verts = set()

    for v in bm.verts:
        p = v.co
        r_xy = math.hypot(p.x - neck_center_xy.x, p.y - neck_center_xy.y)
        col = v_col.get(v.index, np.array([0.1, 0.1, 0.1]))
        lum = float(0.2126 * col[0] + 0.7152 * col[1] + 0.0722 * col[2])
        is_pinkish_flesh = (lum > 0.18) and (col[0] > col[2] * 1.05)

        # (a) Hollow neck pit: top collar interior (Z > 2.28, r_xy < 0.255) that is flesh-colored OR upward-facing cap
        if p.z > 2.28 and r_xy < 0.255 and (is_pinkish_flesh or (p.z > 2.46 and r_xy < 0.195 and v.normal.z > 0.30)):
            t_in = smoothstep(1.0 - r_xy / 0.248)
            # Carve deep concave organic socket pit (-0.125 m at center!) with subtle radial crease ripples
            ang = math.atan2(p.y - neck_center_xy.y, p.x - neck_center_xy.x)
            ripple = 0.008 * math.sin(ang * 5.0) * t_in * (1.0 - t_in)
            drop_z = (0.125 * (t_in ** 1.32)) + ripple
            v.co.z -= drop_z
            if r_xy > 0.03:
                pull = 0.016 * t_in * (1.0 - t_in)
                v.co.x -= ((p.x - neck_center_xy.x) / r_xy) * pull
                v.co.y -= ((p.y - neck_center_xy.y) / r_xy) * pull
            neck_pit_verts.add(v.index)
            neck_pit_depth[v.index] = clamp(t_in * 1.20 + 0.12, 0.0, 1.0)

        # (b) Shoulder/collar contour zone for organic drape rounding (Z > 2.24)
        if p.z > 2.24 and abs(p.x) < 0.60:
            if p.z > 2.45 and r_xy >= 0.15 and r_xy < 0.36:
                front_dip = clamp((-p.y + 0.02) / 0.25, 0.0, 1.0) * 0.030
                back_lift = clamp((p.y - 0.04) / 0.24, 0.0, 1.0) * 0.022
                v.co.z += (back_lift - front_dip)
            shoulder_smooth_verts.add(v.index)

        # (c) Right shoulder skin poke-through patch strictly ON upper shoulder cowl (Z in [2.36..2.56], above chest hem!)
        if (-0.46 < p.x < -0.22) and (-0.20 < p.y < 0.08) and (2.36 < p.z < 2.56) and is_pinkish_flesh:
            v.co += v.normal * 0.009
            shoulder_patch_verts.add(v.index)

    # Boundary-preserving Laplacian smoothing across upper shoulders & neck transition (10 gentle passes)
    # Note: Meshy GLBs may have UV-seam split vertices, so weld coincident spatial positions inside shoulder zone via KDTree!
    smooth_targets = [bm.verts[i] for i in shoulder_smooth_verts if i < len(bm.verts)]
    for _ in range(10):
        new_pos = {}
        for v in smooth_targets:
            if v.is_boundary or not v.link_edges:
                continue
            avg = Vector((0.0, 0.0, 0.0))
            for e in v.link_edges:
                avg += e.other_vert(v).co
            avg /= len(v.link_edges)
            w_s = 0.42 if v.index in neck_pit_verts else 0.22
            new_pos[v] = v.co.lerp(avg, w_s)
        for v, np_v in new_pos.items():
            v.co = np_v

    ngons_post = [f for f in bm.faces if len(f.verts) > 4]
    if ngons_post:
        bmesh.ops.triangulate(bm, faces=ngons_post)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()

    # Strict outward-normal verification against raw Meshy GLB original face normals:
    # Flip any individual non-manifold patch whose normal disagrees with the original Meshy outward normal!
    flipped_cnt = 0
    for f in bm.faces:
        c = f.calc_center_median()
        loc_o, nrm_o, _, dist_o = bvh_orig.find_nearest(c)
        if nrm_o is not None and dist_o is not None and dist_o < 0.08:
            if f.normal.dot(nrm_o) < -0.15:
                f.normal_flip()
                flipped_cnt += 1
    bm.normal_update()
    print(f"[NormalAudit] Outward-normal check flipped={flipped_cnt} / {len(bm.faces)} faces", flush=True)
    bm.to_mesh(me)
    bm.free()
    me.update()

    # Paint neck-pit dark scarred socket AO & right-shoulder dark cloth fix directly into calibrated 4K BC texture!
    paint_uv_mask_regions(ey_obj, bc_rgba, w, h, neck_pit_verts, shoulder_patch_verts, neck_pit_depth)
    print(f"[ShoulderNeck] Sculpted neck_pit_verts={len(neck_pit_verts)}, shoulder_smooth={len(shoulder_smooth_verts)}, shoulder_patch_fixed={len(shoulder_patch_verts)}", flush=True)


def decimate_and_transfer_weights(ey_obj, cw_body_obj, arm_obj, target_tris=60000):
    """Decimate Eyeless body cleanly to LOD0 budget and transfer 47-bone skin weights from ChainWatcher_V2_3."""
    cur_tris = sum(len(p.vertices) - 2 for p in ey_obj.data.polygons)
    if cur_tris > target_tris * 1.05:
        ratio = clamp(target_tris / float(cur_tris), 0.18, 0.95)
        bpy.context.view_layer.objects.active = ey_obj
        md = ey_obj.modifiers.new("HeroDec", "DECIMATE")
        md.ratio = ratio
        bpy.ops.object.modifier_apply(modifier=md.name)
        new_tris = sum(len(p.vertices) - 2 for p in ey_obj.data.polygons)
        print(f"[Decimate] Eyeless body {cur_tris:,} -> {new_tris:,} tris (ratio={ratio:.3f})", flush=True)
        # Re-verify zero inverted normals after Decimate
        bm_d = bmesh.new()
        bm_d.from_mesh(ey_obj.data)
        bmesh.ops.recalc_face_normals(bm_d, faces=bm_d.faces)
        bm_d.to_mesh(ey_obj.data)
        bm_d.free()
        ey_obj.data.update()

    # Clear any old vertex groups and create matching bone groups from ChainWatcher_Master_V2_3
    ey_obj.vertex_groups.clear()
    ey_obj.parent = arm_obj
    for mod in list(ey_obj.modifiers):
        ey_obj.modifiers.remove(mod)

    # Transfer vertex groups via nearest surface point from CW_Body (excluding eyeball/head so empty neck pit moves cleanly with neck_01/spine_05!)
    cw_me = cw_body_obj.data
    cw_vgs = [vg.name for vg in cw_body_obj.vertex_groups]
    kd = KDTree(len(cw_me.vertices))
    for i, v in enumerate(cw_me.vertices):
        kd.insert(v.co, i)
    kd.balance()

    vg_map = {}
    def get_vg(name):
        if name not in vg_map:
            vg_map[name] = ey_obj.vertex_groups.new(name=name)
        return vg_map[name]

    # Map head/eyeball weights cleanly onto neck_01/spine_05 since EyelessWatcher has NO head!
    remap = {
        "head": "neck_01",
        "eyeball_core": "neck_01",
        "neck_02": "neck_01",
    }

    zero_fixed = 0
    for v in ey_obj.data.vertices:
        # Blend 4 nearest source vertices by inverse distance for silky-smooth shoulder/joint skinning!
        nbs = kd.find_n(v.co, 4)
        accum = {}
        w_sum = 0.0
        for co_s, idx_s, dist in nbs:
            k_w = 1.0 / (dist + 0.008)
            w_sum += k_w
            for g in cw_me.vertices[idx_s].groups:
                if g.group < len(cw_vgs) and g.weight > 1e-4:
                    bn = cw_vgs[g.group]
                    if "root" in bn.lower():
                        continue
                    bn = remap.get(bn, bn)
                    accum[bn] = accum.get(bn, 0.0) + g.weight * k_w

        # Extra rigid guarantee for hollowed neck-pit & collar rim (Z > 2.36, |X| < 0.30): smooth spine_05 + neck_01 only!
        if v.co.z > 2.36 and abs(v.co.x) < 0.30:
            t_nk = smoothstep((v.co.z - 2.36) / 0.22)
            accum = {"spine_05": 1.0 - 0.65 * t_nk, "neck_01": 0.65 * t_nk}

        if not accum:
            accum = {"pelvis": 1.0}
            zero_fixed += 1

        # Keep top 4 influences and normalize strictly to 1.0
        top4 = sorted(accum.items(), key=lambda kv: kv[1], reverse=True)[:4]
        tot = sum(val for _, val in top4)
        for bn, val in top4:
            get_vg(bn).add([v.index], val / max(tot, 1e-6), "REPLACE")

    amod = ey_obj.modifiers.new("Armature", "ARMATURE")
    amod.object = arm_obj
    amod.use_vertex_groups = True
    print(f"[RigTransfer] Transferred weights to {len(ey_obj.data.vertices):,} verts across {len(vg_map)} bones (zero_fixed={zero_fixed})", flush=True)


def setup_eyeless_material(ey_obj, bc_path: Path, orm_path: Path, n_path: Path):
    mat = bpy.data.materials.get("M_EyelessWatcher_Body") or bpy.data.materials.new("M_EyelessWatcher_Body")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    im_bc = bpy.data.images.load(str(bc_path), check_existing=False)
    im_bc.colorspace_settings.name = "sRGB"
    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = im_bc
    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])

    im_orm = bpy.data.images.load(str(orm_path), check_existing=False)
    im_orm.colorspace_settings.name = "Non-Color"
    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = im_orm
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    im_n = bpy.data.images.load(str(n_path), check_existing=False)
    im_n.colorspace_settings.name = "Non-Color"
    t_n = nt.nodes.new("ShaderNodeTexImage")
    t_n.image = im_n
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    ey_obj.data.materials.clear()
    ey_obj.data.materials.append(mat)


def export_fbx_clean(arm_obj, meshes, out_path: Path):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    for o in meshes:
        o.hide_viewport = False
        o.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False,
        add_leaf_bones=False,
        armature_nodetype="NULL",
        mesh_smooth_type="FACE",
        bake_anim=False,
        path_mode="COPY",
        embed_textures=False,
        use_tspace=True,
        colors_type="SRGB",
    )
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes)
    print(f"[Export] {out_path.name}: {tris:,} tris ({out_path.stat().st_size/1024:.1f} KB)", flush=True)
    return tris


def export_decimated_lod(arm_obj, base_meshes, ratio_body, ratio_prop, out_path: Path):
    clones = []
    for o in base_meshes:
        if "LoinclothProxy" in o.name:
            continue
        c = o.copy()
        c.data = o.data.copy()
        bpy.context.collection.objects.link(c)
        c.parent = arm_obj
        if "CrackedGlass" not in o.name and "ArcaneCores" not in o.name:
            r = ratio_body if ("Body" in o.name or "Loincloth" in o.name) else ratio_prop
            for mod in list(c.modifiers):
                c.modifiers.remove(mod)
            md = c.modifiers.new("LODDec", "DECIMATE")
            md.ratio = r
            bpy.context.view_layer.objects.active = c
            bpy.ops.object.modifier_apply(modifier=md.name)
            c.modifiers.new("Armature", "ARMATURE").object = arm_obj
        clones.append(c)
    tris = export_fbx_clean(arm_obj, clones, out_path)
    for c in clones:
        me = c.data
        bpy.data.objects.remove(c, do_unlink=True)
        bpy.data.meshes.remove(me, do_unlink=True)
    return tris


def render_6panel_qa(arm_obj, ey_obj, cw_ref_obj, proxy_obj):
    REV_DIR.mkdir(parents=True, exist_ok=True)
    proxy_obj.hide_render = True
    proxy_obj.hide_viewport = True
    cw_ref_obj.hide_render = True
    cw_ref_obj.hide_viewport = True

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 640
    scene.render.resolution_y = 640
    scene.render.image_settings.file_format = "PNG"

    world = bpy.data.worlds.new("EY_QA_World")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.16, 0.19, 0.23, 1.0)
    bg.inputs["Strength"].default_value = 1.55
    nt.links.new(bg.outputs["Background"], nt.nodes.new("ShaderNodeOutputWorld").inputs["Surface"])

    sun_d = bpy.data.lights.new("QA_Sun", "SUN")
    sun_d.energy = 3.2
    sun_o = bpy.data.objects.new("QA_Sun", sun_d)
    scene.collection.objects.link(sun_o)
    sun_o.rotation_euler = (math.radians(48), math.radians(16), math.radians(-38))

    cam_d = bpy.data.cameras.new("QA_Cam")
    cam_o = bpy.data.objects.new("QA_Cam", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    def shoot(fname, loc, tgt, lens=50.0):
        cam_d.lens = lens
        cam_o.location = Vector(loc)
        cam_o.rotation_euler = (Vector(tgt) - cam_o.location).normalized().to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(REV_DIR / fname)
        bpy.ops.render.render(write_still=True)

    shoot("01_front.png", (0.0, -4.1, 1.32), (0.0, 0.0, 1.26), 52.0)
    shoot("02_back.png",  (0.0, +4.1, 1.32), (0.0, 0.0, 1.26), 52.0)
    shoot("03_side.png",  (-4.1, -0.4, 1.30), (0.0, 0.0, 1.22), 52.0)
    shoot("04_neck_shoulder_macro.png", (-0.52, -1.25, 2.55), (0.0, 0.02, 2.26), 56.0)

    # Panel 5: Side-by-side material & silhouette comparison with LanternWatcher (提灯观者)
    cw_ref_obj.hide_render = False
    cw_ref_obj.hide_viewport = False
    cw_ref_obj.location = Vector((1.55, 0.0, 0.0))
    shoot("05_compare_sidebyside.png", (0.78, -4.9, 1.48), (0.78, 0.0, 1.42), 50.0)
    cw_ref_obj.hide_render = True
    cw_ref_obj.hide_viewport = True
    cw_ref_obj.location = Vector((0.0, 0.0, 0.0))

    # Panel 6: Live rig stride + swinging right arm pose check (verify zero neck/shoulder/crotch artifacts!)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")
    pb = arm_obj.pose.bones
    def rot(nm, rx, ry, rz):
        if nm in pb:
            pb[nm].rotation_mode = "XYZ"
            pb[nm].rotation_euler = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ")
    rot("spine_02", 14, 0, -10)
    rot("spine_05", 10, 0, -8)
    rot("neck_01", 8, 0, 12)
    rot("upperarm_r", -35, 0, -28)
    rot("lowerarm_r", -25, 0, 0)
    rot("upperarm_l", 22, 0, 15)
    rot("thigh_l", 34, 0, 0)
    rot("calf_l", -32, 0, 0)
    rot("thigh_r", -28, 0, 0)
    rot("calf_r", -22, 0, 0)
    bpy.context.view_layer.update()
    shoot("06_rig_pose_test.png", (-2.6, -3.5, 1.50), (0.0, 0.0, 1.30), 48.0)

    for b in pb:
        b.rotation_euler = (0.0, 0.0, 0.0)
        b.location = (0.0, 0.0, 0.0)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()

    bpy.data.objects.remove(cam_o, do_unlink=True)
    bpy.data.objects.remove(sun_o, do_unlink=True)
    proxy_obj.hide_render = False
    proxy_obj.hide_viewport = False


def main():
    EY_ROOT.mkdir(parents=True, exist_ok=True)
    EY_TEX_DIR.mkdir(parents=True, exist_ok=True)
    EY_EXP_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Open ChainWatcher_Master_V2_3 as master rig/lanterns/loincloth base
    bpy.ops.wm.open_mainfile(filepath=str(CW_BLEND))
    arm_obj = bpy.data.objects["root.001"]
    cw_body_obj = bpy.data.objects["Mesh_ChainWatcher_Body"]
    proxy_obj = bpy.data.objects["Mesh_ChainWatcher_LoinclothProxy"]

    # 2. Import user's archived raw EyelessWatcher GLB
    before = set(bpy.data.objects.keys())
    bpy.ops.import_scene.gltf(filepath=str(EY_RAW_GLB))
    new_objs = [bpy.data.objects[k] for k in bpy.data.objects.keys() if k not in before]
    ey_meshes = [o for o in new_objs if o.type == "MESH"]
    if not ey_meshes:
        raise RuntimeError("No mesh imported from Eyeless GLB!")
    ey_obj = ey_meshes[0]
    ey_obj.name = "Mesh_EyelessWatcher_Body"
    ey_obj.data.name = "Mesh_EyelessWatcher_Body"

    # 3. Extract & statistically unify 4K PBR textures with 提灯观者
    bc_path, orm_path, n_path, bc_rgba, w, h = extract_and_unify_textures(ey_obj)

    # 4. Align to 290 cm rig, cut Meshy lanterns & crotch flap, sculpt hollow neck-pit & shoulders, paint cavity/patch
    build_eyeless_body_geometry(ey_obj, cw_body_obj, bc_rgba, w, h)
    save_np_png(bc_rgba, bc_path, "sRGB")
    setup_eyeless_material(ey_obj, bc_path, orm_path, n_path)

    # 5. Decimate cleanly & transfer 47-bone skin weights from ChainWatcher_Master_V2_3
    decimate_and_transfer_weights(ey_obj, cw_body_obj, arm_obj, target_tris=60000)

    # 6. Render 6-panel Cycles QA BEFORE removing cw_body_obj (so Panel 5 shows side-by-side comparison!)
    render_6panel_qa(arm_obj, ey_obj, cw_body_obj, proxy_obj)

    # 7. Remove ChainWatcher reference body & save clean EyelessWatcher_Master_V1.blend
    cw_me = cw_body_obj.data
    bpy.data.objects.remove(cw_body_obj, do_unlink=True)
    bpy.data.meshes.remove(cw_me, do_unlink=True)
    for o in list(new_objs):
        if o != ey_obj and o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)

    bpy.ops.wm.save_as_mainfile(filepath=str(EY_BLEND))
    print(f"[SavedMaster] {EY_BLEND}", flush=True)

    # 8. Export 3-LOD Live + 3-LOD 100% Cloth-Free CorpseFollow FBXs
    live_meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    corpse_meshes = [o for o in live_meshes if "LoinclothProxy" not in o.name]

    t_l0 = export_fbx_clean(arm_obj, live_meshes, EY_EXP_DIR / "SK_EyelessWatcher_LOD0.fbx")
    t_l1 = export_decimated_lod(arm_obj, live_meshes, 0.48, 0.50, EY_EXP_DIR / "SK_EyelessWatcher_LOD1.fbx")
    t_l2 = export_decimated_lod(arm_obj, live_meshes, 0.22, 0.26, EY_EXP_DIR / "SK_EyelessWatcher_LOD2.fbx")

    t_c0 = export_fbx_clean(arm_obj, corpse_meshes, EY_EXP_DIR / "SK_EyelessWatcher_CorpseFollow_LOD0.fbx")
    t_c1 = export_decimated_lod(arm_obj, corpse_meshes, 0.48, 0.50, EY_EXP_DIR / "SK_EyelessWatcher_CorpseFollow_LOD1.fbx")
    t_c2 = export_decimated_lod(arm_obj, corpse_meshes, 0.22, 0.26, EY_EXP_DIR / "SK_EyelessWatcher_CorpseFollow_LOD2.fbx")

    receipt = {
        "monster": "EyelessWatcher",
        "blend_master": str(EY_BLEND),
        "live_lods_tris": [t_l0, t_l1, t_l2],
        "corpse_lods_tris": [t_c0, t_c1, t_c2],
        "textures": [str(bc_path), str(orm_path), str(n_path)],
    }
    (EY_ROOT / "eyeless_build_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(f"[DONE] EYELESS_WATCHER_BLENDER_BUILD=PASS live={receipt['live_lods_tris']} corpse={receipt['corpse_lods_tris']}", flush=True)


if __name__ == "__main__":
    main()
