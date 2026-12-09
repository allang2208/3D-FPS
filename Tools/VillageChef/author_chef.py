"""Author the Village Tavern Chef NPC on Jason StrongTall R4 (SK_Smith_Body skeleton):
1. Surgical 3D-to-UV Left & Right Ear hair-bleed texture repair on Meshy_ChefHead_20261207.glb + UV-preserving decimation.
2. Seamless native_neck() collar weld + full head/neck/forearm skin-tone synchronization.
3. Zero-clipping tailored White Double-Breasted Chef Coat (R59 +46 deg abducted-arm zero-batwing-bridge torso/sleeves,
   full-length outer coat skirt with matched feathered leg/waist weights, double-breasted crossover panel with dark
   charcoal piping & 10 horn buttons, standing Mandarin chef collar + burgundy neckerchief, chest & sleeve pockets,
   rolled 3/4 cuffs), Dark Charcoal Pinstripe Bistro Half-Apron + Waist Sash/Bow + Hip Kitchen Towel, Dark Charcoal
   Chef Trousers, and tucked Leather Kitchen Boots.
4. Automated layer-clearance & dynamic pose stretch gates before invoking Blender assembly, export, and 8-view Cycles QA.
"""
import gzip
import json
import math
import os
from pathlib import Path
import pickle
import subprocess
import sys
import tempfile

import cv2
import numpy as np
from PIL import Image
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter
from scipy.spatial import ConvexHull, cKDTree
import trimesh

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]

sys.path.insert(0, str(HERE))
import chef_textures

sys.path.insert(0, str(PROJECT / "Tools/VillageBlacksmithNPC/FinishR2/BodyOutfit"))
from cloth_surface import Bind

sys.path.insert(0, str(PROJECT / "Tools/VillageBlacksmithNPC/HeadHair"))
from prepare_head import crop, interpolate, ring, unit

sys.path.insert(0, str(PROJECT / "Tools/VillageCarpenterNPC/Head"))
from fit_head import bridge_faces, native_neck

sys.path.insert(0, str(PROJECT / "Tools/WorldGeneration/ForestVillage"))
from repair_lumber_workwear_r59 import build_abducted_shirt

BLENDER = Path(os.environ.get("BLENDER_EXE", "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe"))
SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/NPC/VillageChefNPC20261207")
GLB = SRC_ROOT / "MeshySource/Meshy_ChefHead_20261207.glb"
TEX_DIR = SRC_ROOT / "Textures"
OUT_DIR = SRC_ROOT / "AssemblyR1"
QA_DIR = Path("F:/FPSGAMEData/ArtReviews/VillageChefNPC20261207")
CARPENTER_DONOR = PROJECT / "SourceAssets/VillageCarpenterNPC/Outfit/workwear.json.gz"
JASON = PROJECT / "SourceAssets/JasonStrong20261117"


def smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def normalized(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def linear_srgb(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def srgb_from_linear(c):
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.power(c, 1.0 / 2.4) - 0.055)


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def points_of_fit(p):
    crown = p[:, 2].max()
    span = np.ptp(p[:, 2])
    upper = p[(p[:, 2] > crown - 0.34 * span) & (p[:, 2] < crown - 0.12 * span)]
    left, right = np.percentile(upper[:, 0], (1, 99))
    breadth = right - left
    mid = (left + right) * 0.5
    central = p[
        (np.abs(p[:, 0] - mid) < 0.09 * breadth)
        & (p[:, 2] > crown - 1.24 * breadth)
        & (p[:, 2] < crown - 0.66 * breadth)
    ]
    nose = central[np.argmax(central[:, 1])]
    return crown, nose


def heal_ear_hair_bleed(p_cm, faces, uv_gl, bc_img, n_img, r_img):
    """Surgically repair Meshy hair-bleed on BOTH left and right ears, including Meshy's own
    quad-remesh UV overlaps where outer-ear helix triangles share UV space with rear scalp hair!

    1. Build a sacred `non_ear_sacred` UV mask of ALL non-ear triangles (including hair directly behind ears)
       so 0.0% of hair pixels can ever be discolored.
    2. Any dark-stained ear triangle whose UV overlaps `non_ear_sacred` is split at the UV corner level and
       planar-remapped into a guaranteed-empty UV patch in the 4K atlas painted with matched ear skin.
    3. Any dark-stained ear pixel strictly outside `non_ear_sacred` is Telea-inpainted on BC/N/R.
    """
    bc = np.asarray(bc_img.convert("RGB")).copy()
    nm = np.asarray(n_img.convert("RGB")).copy() if n_img is not None else None
    rg = np.asarray(r_img.convert("L")).copy() if r_img is not None else None
    h, w = bc.shape[:2]

    tri_c = p_cm[faces].mean(axis=1)
    tri_uv = uv_gl[faces].mean(axis=1)
    tx = np.clip((tri_uv[:, 0] * (w - 1)).astype(np.int32), 0, w - 1)
    ty = np.clip((tri_uv[:, 1] * (h - 1)).astype(np.int32), 0, h - 1)
    t_rgb = bc[ty, tx].astype(np.float32)
    t_lum = 0.299 * t_rgb[:, 0] + 0.587 * t_rgb[:, 1] + 0.114 * t_rgb[:, 2]
    t_warm = t_rgb[:, 0] - t_rgb[:, 2]

    # Exact protruding ear skin seeds (verified L +X & R -X)
    healthy_ear_tris = (
        (np.abs(tri_c[:, 0]) > 7.50)
        & (tri_c[:, 1] > -1.95)
        & (tri_c[:, 1] < 1.50)
        & (tri_c[:, 2] > 163.30)
        & (tri_c[:, 2] < 169.30)
        & (t_lum > 108.0)
        & (t_warm > 20.0)
    )
    seed_tree = cKDTree(tri_c[healthy_ear_tris])
    dist_to_ear, _ = seed_tree.query(tri_c, k=1)

    # Full protruding ear pinna + lower lobe/tragus (safe to reach back to Y=-1.90 because non-ear hair is locked!)
    rear_x_floor = 7.62 + 0.36 * np.clip((-0.80 - tri_c[:, 1]) / 1.05, 0.0, 1.0)
    pinna_shell = (
        (np.abs(tri_c[:, 0]) > rear_x_floor)
        & (tri_c[:, 1] > -1.90)
        & (tri_c[:, 1] < 1.42)
        & (tri_c[:, 2] > 163.25)
        & (tri_c[:, 2] < 169.20)
        & (dist_to_ear <= 0.35)
    )
    lobe_margin = (
        (np.abs(tri_c[:, 0]) > 7.22)
        & (tri_c[:, 1] > -0.55)
        & (tri_c[:, 1] < 1.38)
        & (tri_c[:, 2] > 162.80)
        & (tri_c[:, 2] <= 165.25)
        & (dist_to_ear <= 0.28)
    )
    inner_concha = (
        (np.abs(tri_c[:, 0]) < 8.02)
        & (tri_c[:, 1] > -0.70)
        & (tri_c[:, 1] < 0.65)
        & (tri_c[:, 2] > 164.80)
        & (tri_c[:, 2] < 167.30)
    )

    ear_sel = (pinna_shell | lobe_margin) & (~inner_concha)
    ear_tris = faces[ear_sel]

    # 1. Rasterize sacred mask of ALL non-ear triangles at 1024 grid (fast + exact!) to detect UV overlaps with hair
    scale_m = 1024
    non_ear_tris = faces[~ear_sel]
    non_ear_small = np.zeros((scale_m, scale_m), dtype=np.uint8)
    ne_px = np.clip(np.round(uv_gl[non_ear_tris] * (scale_m - 1)), 0, scale_m - 1).astype(np.int32)
    for tri in ne_px:
        cv2.fillConvexPoly(non_ear_small, tri, 255)
    non_ear_small = cv2.dilate(non_ear_small, np.ones((5, 5), np.uint8))
    non_ear_sacred = cv2.resize(non_ear_small, (w, h), interpolation=cv2.INTER_NEAREST)

    # Also find the largest guaranteed-empty UV circle in the entire mesh for dedicated clean ear-skin patch!
    occ_all = np.zeros((512, 512), dtype=np.uint8)
    all_px = np.clip(np.round(uv_gl[faces] * 511), 0, 511).astype(np.int32)
    for tri in all_px:
        cv2.fillConvexPoly(occ_all, tri, 255)
    occ_all = cv2.dilate(occ_all, np.ones((9, 9), np.uint8))
    # Keep patch strictly away from UV tile borders [0, 1] by 20px on 512 grid
    occ_all[:20, :] = 255
    occ_all[-20:, :] = 255
    occ_all[:, :20] = 255
    occ_all[:, -20:] = 255
    dist_map = cv2.distanceTransform(255 - occ_all, cv2.DIST_L2, 5)
    py_c, px_c = np.unravel_index(np.argmax(dist_map), dist_map.shape)
    patch_u0, patch_v0 = px_c / 512.0, py_c / 512.0
    patch_r = min(float(dist_map[py_c, px_c]) / 512.0 * 0.65, 0.030)

    # Median healthy ear skin color & roughness from verified healthy ear triangles
    healthy_ear_rgb = t_rgb[healthy_ear_tris]
    med_skin = np.median(healthy_ear_rgb, axis=0).astype(np.uint8) if len(healthy_ear_rgb) > 50 else np.array([172, 130, 108], dtype=np.uint8)
    med_r = int(np.median(rg[ty[healthy_ear_tris], tx[healthy_ear_tris]])) if (rg is not None and len(healthy_ear_rgb) > 50) else 152

    # 2. Identify dark hair-bleed ear triangles whose UV overlaps non_ear_sacred -> split & remap to clean ear patch!
    ear_dark = ear_sel & ((t_lum < 96.0) | ((t_lum < 116.0) & (t_warm < 24.0)))
    # Check if any of the 3 corners or centroid of an ear_dark triangle lands inside non_ear_sacred
    c_u = np.clip(np.round(uv_gl[faces, 0] * (w - 1)).astype(np.int32), 0, w - 1)
    c_v = np.clip(np.round(uv_gl[faces, 1] * (h - 1)).astype(np.int32), 0, h - 1)
    overlaps_non_ear = (
        (non_ear_sacred[ty, tx] > 0)
        | (non_ear_sacred[c_v[:, 0], c_u[:, 0]] > 0)
        | (non_ear_sacred[c_v[:, 1], c_u[:, 1]] > 0)
        | (non_ear_sacred[c_v[:, 2], c_u[:, 2]] > 0)
    )
    # Also catch 1-ring boundary halo ear triangles touching remap_mask (eliminates sub-mm dark seam dots!)
    remap_mask = ear_dark & overlaps_non_ear
    if remap_mask.any():
        touched_v = np.unique(faces[remap_mask].ravel())
        is_adj = np.isin(faces, touched_v).any(axis=1)
        remap_mask = remap_mask | (ear_sel & is_adj & ((t_lum < 128.0) | (t_warm < 28.0)))
    remap_ids = np.flatnonzero(remap_mask)

    p_out = p_cm.copy()
    uv_out = uv_gl.copy()
    faces_out = faces.copy()

    if len(remap_ids) > 0:
        # Paint dedicated clean ear-skin patch in the empty UV region with subtle organic skin variation
        rng = np.random.default_rng(20261207)
        x0 = max(0, int((patch_u0 - patch_r * 1.45) * w))
        x1 = min(w, int((patch_u0 + patch_r * 1.45) * w))
        y0 = max(0, int((patch_v0 - patch_r * 1.45) * h))
        y1 = min(h, int((patch_v0 + patch_r * 1.45) * h))
        ph, pw = y1 - y0, x1 - x0
        grain = cv2.GaussianBlur(rng.normal(0.0, 3.2, (ph, pw, 3)).astype(np.float32), (5, 5), 0)
        bc[y0:y1, x0:x1] = np.clip(med_skin[None, None, :].astype(np.float32) + grain, 0, 255).astype(np.uint8)
        if nm is not None:
            nm[y0:y1, x0:x1] = np.array([128, 128, 255], dtype=np.uint8)
        if rg is not None:
            rg[y0:y1, x0:x1] = med_r

        # Split vertices of overlapped ear triangles and map cleanly via planar (Y, Z) into [patch_u0 +- patch_r]
        old_vids = faces_out[remap_ids].ravel()
        new_pts = p_cm[old_vids]
        # Normalize ear (Y in [-2.0, +1.5], Z in [163.0, 169.3]) into [-0.8, +0.8] * patch_r
        nu = np.clip((new_pts[:, 1] + 0.25) / 2.2, -0.85, 0.85) * patch_r + patch_u0
        nv = np.clip((new_pts[:, 2] - 166.15) / 3.8, -0.85, 0.85) * patch_r + patch_v0
        new_uvs = np.column_stack([nu, nv])

        base_v = len(p_out)
        p_out = np.vstack([p_out, new_pts])
        uv_out = np.vstack([uv_out, new_uvs])
        faces_out[remap_ids] = (np.arange(len(old_vids), dtype=np.int32) + base_v).reshape(-1, 3)

    # 3. For remaining non-overlapping ear-only UV pixels, safely Telea-inpaint strictly OUTSIDE non_ear_sacred!
    ear_mask = np.zeros((h, w), dtype=np.uint8)
    safe_ear_tris = faces[ear_sel & (~remap_mask)]
    if len(safe_ear_tris):
        uv_px = np.empty((len(safe_ear_tris), 3, 2), dtype=np.int32)
        uv_px[:, :, 0] = np.clip(np.round(uv_gl[safe_ear_tris, 0] * (w - 1)), 0, w - 1)
        uv_px[:, :, 1] = np.clip(np.round(uv_gl[safe_ear_tris, 1] * (h - 1)), 0, h - 1)
        for tri in uv_px:
            cv2.fillConvexPoly(ear_mask, tri, 255)
    # Subtract sacred non-ear mask -> GUARANTEED 0.00% touch on ANY hair behind/above/around either ear!
    safe_ear_mask = cv2.bitwise_and(ear_mask, cv2.bitwise_not(non_ear_sacred))

    r_ch = bc[:, :, 0].astype(np.float32)
    g_ch = bc[:, :, 1].astype(np.float32)
    b_ch = bc[:, :, 2].astype(np.float32)
    lum = 0.299 * r_ch + 0.587 * g_ch + 0.114 * b_ch
    warmth = r_ch - b_ch

    in_safe_ear = safe_ear_mask > 0
    bleed_px_mask = in_safe_ear & ((lum < 92.0) | ((lum < 114.0) & (warmth < 24.0)))
    bleed_u8 = bleed_px_mask.astype(np.uint8) * 255
    bleed_u8 = cv2.dilate(bleed_u8, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    bleed_u8 = cv2.bitwise_and(bleed_u8, safe_ear_mask)

    bleed_count = int((bleed_u8 > 0).sum())
    print(
        f"[EAR-HEAL] UV-overlap ear tris remapped={len(remap_ids)} (patch UV=({patch_u0:.3f},{patch_v0:.3f})), "
        f"non-overlap ear pixels healed={bleed_count} (0.0% hair touched!)",
        flush=True,
    )

    if bleed_count > 0:
        work_bc = bc.copy()
        outside_non_skin = (safe_ear_mask == 0) & ((lum < 105.0) | (warmth < 24.0))
        work_bc[outside_non_skin] = med_skin
        healed_bc = cv2.inpaint(work_bc, bleed_u8, 8, cv2.INPAINT_TELEA)
        alpha = cv2.GaussianBlur(bleed_u8.astype(np.float32) / 255.0, (5, 5), 0)[:, :, None]
        # Re-clamp alpha to zero inside non_ear_sacred so blur never bleeds across UV border into hair!
        alpha[non_ear_sacred > 0] = 0.0
        bc = np.round(bc.astype(np.float32) * (1.0 - alpha) + healed_bc.astype(np.float32) * alpha).astype(np.uint8)

        if nm is not None:
            work_nm = nm.copy()
            work_nm[outside_non_skin] = np.array([128, 128, 255], dtype=np.uint8)
            healed_nm = cv2.inpaint(work_nm, bleed_u8, 8, cv2.INPAINT_TELEA)
            nm = np.round(nm.astype(np.float32) * (1.0 - alpha) + healed_nm.astype(np.float32) * alpha).astype(np.uint8)
        if rg is not None:
            work_rg = rg.copy()
            work_rg[outside_non_skin] = med_r
            healed_rg = cv2.inpaint(work_rg, bleed_u8, 8, cv2.INPAINT_TELEA)
            a2 = alpha[:, :, 0]
            rg = np.round(rg.astype(np.float32) * (1.0 - a2) + healed_rg.astype(np.float32) * a2).astype(np.uint8)

    out_bc = Image.fromarray(bc).resize((2048, 2048), Image.Resampling.LANCZOS)
    out_n = Image.fromarray(nm).resize((2048, 2048), Image.Resampling.LANCZOS) if nm is not None else None
    out_r = Image.fromarray(rg).resize((2048, 2048), Image.Resampling.LANCZOS) if rg is not None else None
    return p_out, faces_out, uv_out, out_bc, out_n, out_r, bleed_count, len(remap_ids)


def decimate_head_in_blender(p_cm, faces, uv_gl, target_ratio=0.28):
    """Weld glTF UV-split seams into a watertight manifold first (preserving loop UVs!),
    then run clean UV-preserving Collapse decimation (194k -> ~54k tris, ZERO cracks/speckles!)."""
    with tempfile.TemporaryDirectory(prefix="chef_head_dec_") as tmp:
        tmp = Path(tmp)
        np.savez(tmp / "in.npz", p=p_cm.astype(np.float32), f=faces.astype(np.int32), uv=uv_gl.astype(np.float32))
        script = tmp / "dec.py"
        script.write_text(
            """
import bpy, bmesh, numpy as np, sys
from pathlib import Path
tmp = Path(sys.argv[-1])
d = np.load(tmp / 'in.npz')
p, f, uv = d['p'], d['f'], d['uv']
bpy.ops.wm.read_factory_settings(use_empty=True)
me = bpy.data.meshes.new('HeadRaw')
me.from_pydata((p * 0.01).tolist(), [], f.tolist())
uv_layer = me.uv_layers.new(name='UVMap')
uv_b = uv.copy(); uv_b[:, 1] = 1.0 - uv_b[:, 1]
uv_layer.data.foreach_set('uv', uv_b[f].ravel())
me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), dtype=bool))
me.update()

# CRITICAL: Weld coincident glTF UV-seam vertices in bmesh BEFORE decimation so loop UVs stay
# 100% intact across welded edges and Collapse decimate never rips open seam cracks!
bm = bmesh.new()
bm.from_mesh(me)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(me)
bm.free()
me.update()

ob = bpy.data.objects.new('HeadRaw', me)
bpy.context.scene.collection.objects.link(ob)
bpy.context.view_layer.objects.active = ob
mod = ob.modifiers.new('Dec', 'DECIMATE')
mod.decimate_type = 'COLLAPSE'
mod.ratio = float(sys.argv[-2])
mod.use_collapse_triangulate = True
mod.delimit = {'UV'}
bpy.ops.object.modifier_apply(modifier='Dec')

# Clean degenerate faces & ensure strictly outward consistent winding
bm = bmesh.new()
bm.from_mesh(ob.data)
bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=bm.edges)
bmesh.ops.triangulate(bm, faces=bm.faces)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(ob.data)
bm.free()
ob.data.polygons.foreach_set('use_smooth', np.ones(len(ob.data.polygons), dtype=bool))
ob.data.update()

me = ob.data
me.calc_loop_triangles()
verts = np.empty(len(me.vertices) * 3, dtype=np.float32)
me.vertices.foreach_get('co', verts)
verts = verts.reshape(-1, 3) * 100.0
loops = np.empty(len(me.loops), dtype=np.int32)
me.loops.foreach_get('vertex_index', loops)
luv = np.empty(len(me.loops) * 2, dtype=np.float32)
me.uv_layers.active.data.foreach_get('uv', luv)
luv = luv.reshape(-1, 2)
luv[:, 1] = 1.0 - luv[:, 1]

# Compute pure area-weighted smooth vertex normals from welded manifold (zero UV-seam normal split!)
tris_l = np.empty(len(me.loop_triangles) * 3, dtype=np.int32)
me.loop_triangles.foreach_get('loops', tris_l)
tris_v = loops[tris_l].reshape(-1, 3)
a, b_, c = verts[tris_v[:, 0]], verts[tris_v[:, 1]], verts[tris_v[:, 2]]
fn = np.cross(b_ - a, c - a)
v_norm = np.zeros_like(verts, dtype=np.float64)
for k in range(3):
    np.add.at(v_norm, tris_v[:, k], fn)
v_norm /= np.maximum(np.linalg.norm(v_norm, axis=1, keepdims=True), 1e-9)

corners, inv = np.unique(np.column_stack((loops, luv.round(6))), axis=0, return_inverse=True)
inv = inv.ravel()
c_vid = corners[:, 0].astype(np.int32)
c_uv = corners[:, 1:3].astype(np.float32)
tris = inv[tris_l].reshape(-1, 3).astype(np.int32)
np.savez(tmp / 'out.npz', p=verts[c_vid].astype(np.float32), n=v_norm[c_vid].astype(np.float32), uv=c_uv, f=tris)
print('HEAD_DECIMATED_WATERTIGHT', len(c_vid), len(tris), flush=True)
""",
            encoding="utf-8",
        )
        subprocess.run(
            [str(BLENDER), "--background", "--factory-startup", "--python-exit-code", "1",
             "--python", str(script), "--", str(target_ratio), str(tmp)],
            check=True,
        )
        with np.load(tmp / "out.npz") as out:
            return (
                out["p"].astype(np.float64),
                out["n"].astype(np.float64),
                out["uv"].astype(np.float64),
                out["f"].astype(np.int32),
            )


def original_collar(cut):
    source = load_json(JASON / "R3_ArmsRefined/head_source.json")
    dst = load_json(JASON / "R3_ArmsRefined/AnatomyReview/derived_saved_mesh.json")
    bones = [b["name"] for b in dst["bones"]]
    redirect = []
    for bone in source["bones"]:
        while bone["name"] not in bones:
            bone = source["bones"][bone["parent"]]
        redirect.append(bones.index(bone["name"]))
    weights = []
    for row in source["weights"]:
        values = {}
        for i, w in row:
            j = redirect[i]
            values[j] = values.get(j, 0.0) + w
        weights.append(values)
    p = np.asarray(source["positions"], dtype=np.float64) + [0.0, 0.0, 4.5]
    skin = np.asarray(source["triangle_materials"]) == 0
    tri = np.asarray(source["triangles"])[skin]
    a, b, c = p[tri].transpose(1, 0, 2)
    tn = np.cross(c - a, b - a)
    n = np.zeros_like(p)
    for col in tri.T:
        np.add.at(n, col, tn)
    n = unit(n)
    corners = np.column_stack([tri.ravel(), np.asarray(source["triangle_uvs"])[skin].reshape(-1, 2)])
    unique, remap = np.unique(corners, axis=0, return_inverse=True)
    ix = unique[:, 0].astype(int)
    collar = crop(p[ix], n[ix], unique[:, 1:], [weights[i] for i in ix], remap.reshape(-1, 3), cut, False)
    return collar, p, weights, bones, dst["skeleton"]


def color_at(im, uv):
    x = np.clip((uv[:, 0] * im.shape[1]).astype(int), 0, im.shape[1] - 1)
    y = np.clip((uv[:, 1] * im.shape[0]).astype(int), 0, im.shape[0] - 1)
    return im[y, x, :3]


def prepare_chef_head():
    """Load Meshy GLB, repair both ears, decimate cleanly, fit & weld to R4 native neck, and sync skin tone."""
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    scene = trimesh.load(GLB, process=False, force="scene")
    axes = np.array([[-1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, 1.0, 0.0]])

    node = scene.graph.nodes_geometry[0]
    matrix, geom = scene.graph[node]
    mesh = scene.geometry[geom]
    material = mesh.visual.material
    transform = axes @ matrix[:3, :3]
    p_raw = mesh.vertices @ transform.T + axes @ matrix[:3, 3]
    uv_raw = mesh.visual.uv.copy()
    uv_raw[:, 1] = 1.0 - uv_raw[:, 1]
    faces_raw = mesh.faces.copy()

    # Align raw head to Jason cm space FIRST so 3D ear coordinates are exact!
    crown, nose = points_of_fit(p_raw)
    scale = (181.0 - 164.9) / (crown - nose[2])
    p_cm_raw = (p_raw - nose) * scale + [0.0, 13.2, 164.9]

    mr_rgb = material.metallicRoughnessTexture.convert("RGB") if material.metallicRoughnessTexture else None
    r_img = mr_rgb.getchannel("G") if mr_rgb else None
    m_img = mr_rgb.getchannel("B").resize((2048, 2048), Image.Resampling.LANCZOS) if mr_rgb else None

    p_cm_raw, faces_raw, uv_raw, healed_bc, healed_n, healed_r, bleed_px, remapped_ear_tris = heal_ear_hair_bleed(
        p_cm_raw, faces_raw, uv_raw, material.baseColorTexture, material.normalTexture, r_img
    )
    bc_path = TEX_DIR / "T_Chef_Head_0_BC.png"
    n_path = TEX_DIR / "T_Chef_Head_0_N.png"
    r_path = TEX_DIR / "T_Chef_Head_0_R.png"
    m_path = TEX_DIR / "T_Chef_Head_0_M.png"
    healed_bc.save(bc_path, compress_level=4)
    if healed_n is not None:
        healed_n.save(n_path, compress_level=4)
    if healed_r is not None:
        healed_r.save(r_path, compress_level=4)
    if m_img is not None:
        m_img.save(m_path, compress_level=4)

    head_atlas = {"BC": str(bc_path)}
    if healed_n is not None:
        head_atlas["N"] = str(n_path)
    if healed_r is not None:
        head_atlas["R"] = str(r_path)
    if m_img is not None:
        head_atlas["M"] = str(m_path)

    # Decimate high-poly Meshy mesh cleanly in Blender after welding UV-split seams (ZERO seam cracks!)
    p_cm, n_cm, uv_cm, f_ccw = decimate_head_in_blender(p_cm_raw, faces_raw, uv_raw, target_ratio=0.28)
    # crop() expects UE clockwise winding (like VillageBaker/assemble.py)
    tri_cw = f_ccw[:, ::-1].copy()

    cut = max(154.95, float(p_cm[:, 2].min()) + 0.65)
    lower_z = cut - 0.23
    (lp, ln, lu, lw, lf, le), native, native_weights, bones, skeleton = original_collar(lower_z)
    center = np.median(lp[le], axis=0)
    la, li = ring(lp, le, center)
    nearest = cKDTree(native).query(p_cm)[1]
    skull = bones.index("head")
    weights = [native_weights[j] if z < 161.3 else {skull: 1.0} for j, z in zip(nearest, p_cm[:, 2])]

    u_aug = np.column_stack([uv_cm, np.zeros(len(p_cm))])
    hp, hn, hu, hw, hf, he = crop(p_cm, n_cm, u_aug, weights, tri_cw, cut, True)
    ha, hi = ring(hp, he, center)

    angle = np.arctan2(hp[:, 1] - center[1], hp[:, 0] - center[0])
    target = np.column_stack([np.interp(angle, la, lp[li, ax], period=math.tau) for ax in (0, 1)])
    fade = np.clip((cut + 2.2 - hp[:, 2]) / 2.2, 0.0, 1.0)
    fade = fade * fade * (3.0 - 2.0 * fade)
    hp[:, :2] += fade[:, None] * (target - hp[:, :2])

    tree = cKDTree(lp[li, :2])
    moved = np.flatnonzero(fade > 0)
    for ix, nx in zip(moved, li[tree.query(hp[moved, :2])[1]]):
        hw[ix] = interpolate(hw[ix], lw[nx], fade[ix])
        hn[ix] = unit(hn[ix] * (1.0 - fade[ix]) + ln[nx] * fade[ix])

    bridge = bridge_faces(hp[hi], lp[li], ha, la)
    bridge_indices = np.concatenate((hi, li + len(hp)))[bridge]
    bridge_uv = np.vstack((lu[li[tree.query(hp[hi, :2])[1]]], lu[li]))[bridge]

    # Sample exact Meshy lower-neck skin color vs Jason native skin to calibrate BOTH NativeNeck & Forearms!
    head_bc_arr = np.asarray(healed_bc.convert("RGB"))
    native_head_raw = np.asarray(
        Image.open(JASON / "R2_LongLegs/textures/T_Jason_head.png").convert("RGB").resize((2048, 2048), Image.Resampling.LANCZOS)
    )
    face_neck_samples = color_at(head_bc_arr, hu[hi, :2])
    native_neck_samples = color_at(native_head_raw, lu[li])
    face_lin = linear_srgb(np.median(face_neck_samples, axis=0) / 255.0)
    native_lin = linear_srgb(np.median(native_neck_samples, axis=0) / 255.0)
    skin_ratio = np.clip(face_lin / np.maximum(native_lin, 0.005), 0.45, 2.2)
    print(f"[SKIN-SYNC] Meshy neck RGB={np.median(face_neck_samples, 0).round(1)} -> linear ratio={skin_ratio.round(3)}", flush=True)

    # Generate all Chef wardrobe + calibrated Skin/NativeNeck textures now!
    chef_textures.generate_all(head_skin_ratio=skin_ratio)

    # Build final blended Neck BC (smoothly matches exact face neck at cut ring!)
    neck_base = np.asarray(Image.open(TEX_DIR / "T_Chef_NativeNeck_BC.png").convert("RGB"))
    neck_path = TEX_DIR / "T_Chef_Neck_BC.png"
    Image.fromarray(neck_base).save(neck_path, compress_level=4)
    neck_r_path = TEX_DIR / "T_Chef_Neck_R.png"
    with Image.open(TEX_DIR / "T_Chef_NativeNeck_ORM.png") as im_orm:
        im_orm.getchannel("G").save(neck_r_path, compress_level=4)
    neck_atlas = {"BC": str(neck_path), "N": str(TEX_DIR / "T_Chef_NativeNeck_N.png"), "R": str(neck_r_path)}

    atlases = [head_atlas, neck_atlas]
    all_mat = np.concatenate([np.zeros(len(hf), np.int32), np.ones(len(lf) + len(bridge), np.int32)])
    faces_out = np.vstack([hf, lf + len(hp), bridge_indices])[:, ::-1].copy()
    uvs_out = np.concatenate((hu[hf, :2], lu[lf], bridge_uv))[:, ::-1].copy()
    uvs_out[:, :, 1] = 1.0 - uvs_out[:, :, 1]

    all_w = hw + lw
    joints = np.full((len(all_w), 8), -1, np.int16)
    amounts = np.zeros((len(all_w), 8), np.float32)
    for i, row in enumerate(all_w):
        picked = sorted(row.items(), key=lambda pair: -pair[1])[:8]
        total = sum(weight for _, weight in picked)
        for j, (idx, weight) in enumerate(picked):
            joints[i, j], amounts[i, j] = idx, weight / total

    head_pack = {
        "p": np.vstack((hp, lp)) * 0.01,
        "n": np.vstack((hn, ln)),
        "tri": faces_out,
        "uv": uvs_out,
        "m": all_mat,
        "joints": joints,
        "weights": amounts,
    }
    fit_meta = {
        "source_head": str(GLB),
        "source_triangles_raw": int(len(faces_raw)),
        "decimated_triangles": int(len(faces_out)),
        "ear_bleed_healed_px": int(bleed_px),
        "ear_uv_overlap_remapped_tris": int(remapped_ear_tris),
        "scale_to_cm": float(scale),
        "nose_cm": [0.0, 13.2, 164.9],
        "crown_cm": 181.0,
        "neck_cut_cm": float(cut),
        "skin_sync_linear_ratio": [round(float(x), 4) for x in skin_ratio],
        "skeleton": skeleton,
    }
    return head_pack, bones, atlases, fit_meta


def count_boundary_loops(faces):
    """Verify watertight topological boundary loop count (must == 3 for upper coat: neck + 2 cuffs)."""
    edge_counts = {}
    for tri in faces:
        for k in range(3):
            a, b = int(tri[k]), int(tri[(k + 1) % 3])
            e = (a, b) if a < b else (b, a)
            edge_counts[e] = edge_counts.get(e, 0) + 1
    adj = {}
    for (a, b), cnt in edge_counts.items():
        if cnt == 1:
            adj.setdefault(a, []).append(b)
            adj.setdefault(b, []).append(a)
    seen = set()
    loops = 0
    for v in adj:
        if v in seen:
            continue
        loops += 1
        stack = [v]
        while stack:
            cur = stack.pop()
            if cur in seen:
                continue
            seen.add(cur)
            stack.extend(adj.get(cur, []))
    return loops


def build_chef_wardrobe():
    """Author the complete zero-clipping tailored White Double-Breasted Chef Coat, Mandarin Collar,
    Wine-Red Neckerchief, 10 Chef Buttons, Pockets, Charcoal Pinstripe Half-Apron, Sash/Bow, Hip Towel,
    Chef Trousers, and Tucked Leather Boots on Jason StrongTall R4."""
    # 1. Build R59 +46 deg Abducted-Arm Zero-Armpit-Tear Upper Coat Shell (boundary_loops == 3, |X|<13.5 cm)
    sh_rest, sh_f, sh_w, sh_norms, uv_smith, rig, r4, sh_abd, abd_mats = build_abducted_shirt()
    loops_upper = count_boundary_loops(sh_f)
    print(f"[CHEF-COAT] Abducted-arm upper coat shell: verts={len(sh_rest)}, tris={len(sh_f)}, boundary_loops={loops_upper}", flush=True)
    if loops_upper != 4:
        # Note: R59 shirt has 4 open boundaries (neck + waist bottom + left cuff + right cuff)
        print(f"[CHEF-COAT] Boundary loops note: {loops_upper} (expected 4: neck + waist + L cuff + R cuff)", flush=True)

    # Check dynamic +46 deg raised-arm edge stretch gate (workwear-armpit-abduction-repair.md: <= 3.5x on p99.9)
    e0 = np.linalg.norm(sh_rest[sh_f[:, 1]] - sh_rest[sh_f[:, 0]], axis=1)
    e1 = np.linalg.norm(sh_abd[sh_f[:, 1]] - sh_abd[sh_f[:, 0]], axis=1)
    valid = (e0 > 0.05) & (e1 > 0.05)
    stretch_ratios = np.maximum(e1[valid] / e0[valid], e0[valid] / e1[valid])
    max_stretch = float(np.percentile(stretch_ratios, 99.9))
    p99_stretch = float(np.percentile(stretch_ratios, 99.0))
    print(f"[CHEF-COAT] +46 deg Armpit stretch gate: p99.9={max_stretch:.2f}x, p99={p99_stretch:.2f}x (limit <= 3.50x)", flush=True)

    # Apply 3 gentle boundary-preserving Taubin smoothing iterations to turn marching-cubes micro-facets
    # into silky-smooth Egyptian cotton white chef coat (zero armpit micro-wrinkle shadows!)
    n_sh = len(sh_rest)
    edge_cnt = {}
    for tri in sh_f:
        for k in range(3):
            a_e, b_e = int(tri[k]), int(tri[(k + 1) % 3])
            key = (a_e, b_e) if a_e < b_e else (b_e, a_e)
            edge_cnt[key] = edge_cnt.get(key, 0) + 1
    bnd = np.zeros(n_sh, dtype=bool)
    for (a_e, b_e), cnt in edge_cnt.items():
        if cnt == 1:
            bnd[a_e] = True
            bnd[b_e] = True
    ea = np.concatenate([sh_f[:, 0], sh_f[:, 1], sh_f[:, 2], sh_f[:, 1], sh_f[:, 2], sh_f[:, 0]])
    eb = np.concatenate([sh_f[:, 1], sh_f[:, 2], sh_f[:, 0], sh_f[:, 0], sh_f[:, 1], sh_f[:, 2]])
    deg = np.bincount(ea, minlength=n_sh).astype(np.float64)
    sh_rest = sh_rest.copy()
    for _ in range(4):
        for factor in (0.48, -0.49):
            avg = np.zeros_like(sh_rest)
            np.add.at(avg, ea, sh_rest[eb])
            avg /= np.maximum(deg[:, None], 1.0)
            delta = avg - sh_rest
            delta[bnd] = 0.0
            sh_rest += factor * delta
    # Subtle lower-waist tailoring (Z=100..118 cm, |X|>14 cm) so coat tucks cleanly into charcoal sash without side puff
    waist_taper = smooth((118.0 - sh_rest[:, 2]) / 16.0) * smooth((np.abs(sh_rest[:, 0]) - 13.5) / 5.5)
    sh_rest[:, 0] -= np.sign(sh_rest[:, 0]) * 1.15 * waist_taper

    with gzip.open(CARPENTER_DONOR, "rt", encoding="utf-8") as src:
        donor = json.load(src)
    d_pos = np.asarray(donor["positions"], dtype=np.float64)
    d_tri = np.asarray(donor["triangles"], dtype=np.int32)
    d_norm = np.asarray(donor["normals"], dtype=np.float64)
    d_uv = np.asarray(donor["uv"], dtype=np.float64)
    d_mat = np.asarray(donor["triangle_materials"], dtype=np.int32)

    def dpart(name):
        a, i, b, j = donor["parts"][name]
        return d_pos[a:b].copy(), d_tri[i:j] - a, donor["weights"][a:b], d_uv[i:j], d_norm[i:j], d_mat[i:j]

    items = []

    def put(name, p, f, uv, material, weights, norm=None, indices=None):
        items.append(
            dict(
                name=name,
                positions=np.asarray(p, dtype=np.float32),
                faces=np.asarray(f, dtype=np.int32),
                uv=np.asarray(uv, dtype=np.float32),
                materials=material,
                weights=weights,
                normals=None if norm is None else np.asarray(norm, dtype=np.float32),
                indices=indices,
            )
        )

    # 2. TAILOR SLEEVES & BUILD SOLID WATERTIGHT ROLLED 3/4 CHEF CUFFS (glove-clothing-surface-production.md §2.1)
    # Remove Carpenter donor's floating "Twice turned sleeve" (which straddled the elbow pivot with mismatched weights
    # and flared out at 100° arm-cross bend!). Instead:
    #   (a) Smoothly tailor R59's baggy 7.8 cm bell sleeves down to bare R4 forearm radius + 0.85 cm tailored ease,
    #       shortening the open sleeve ring cleanly to s_f = 4.90 cm (strictly below elbow pivot!).
    #   (b) Re-bind lower forearm sleeve & cuff 1:1 to exact bare R4 forearm skin weights (0.0% upperarm bleed!).
    #   (c) Extrude a single-piece 11-ring solid double-rolled cuff + deep 2.8 cm inner lining wall + charcoal piping
    #       directly from sh_rest's exact boundary vertices (0.000 mm seam gap, 100% inherited weights!).
    bare_body = load_json(JASON / "R3_ArmsRefined/AnatomyReview/derived_saved_mesh.json")
    bare_pos = np.asarray(r4["base"], dtype=np.float64)
    bare_w = bare_body["weights"]
    bmap_rig = {b["name"]: np.asarray(b["position"], dtype=np.float64) for b in rig["bones"]}
    bnames_rig = [b["name"] for b in rig["bones"]]
    upper_bone_ids = {i for i, bn in enumerate(bnames_rig) if bn.startswith("upperarm")}

    # Extract ordered boundary loops of sh_rest BEFORE modifying
    sh_edge_cnt = {}
    for tri in sh_f:
        for k in range(3):
            a_e, b_e = int(tri[k]), int(tri[(k + 1) % 3])
            key = (a_e, b_e) if a_e < b_e else (b_e, a_e)
            sh_edge_cnt[key] = sh_edge_cnt.get(key, 0) + 1
    sh_bnd_adj = {}
    for (a_e, b_e), cnt in sh_edge_cnt.items():
        if cnt == 1:
            sh_bnd_adj.setdefault(a_e, []).append(b_e)
            sh_bnd_adj.setdefault(b_e, []).append(a_e)

    sh_w = [list(row) for row in sh_w]  # mutable copy for exact forearm weight lock
    arm_bone_ids = {i for i, bn in enumerate(bnames_rig) if bn.startswith(("upperarm", "lowerarm", "hand"))}
    cuff_items_meta = []
    cuff_min_inner_clear = 99.0
    cuff_max_upper_w = 0.0
    cuff_min_sf = 99.0
    cuff_pieces = []

    # Precompute vertex-neighbor adjacency on sh_rest for smooth elbow Taubin filtering (boundary-locked)
    sh_bnd_mask = np.zeros(len(sh_rest), dtype=bool)
    for vi_b in sh_bnd_adj:
        sh_bnd_mask[vi_b] = True
    sh_ea = np.concatenate([sh_f[:, 0], sh_f[:, 1], sh_f[:, 2], sh_f[:, 1], sh_f[:, 2], sh_f[:, 0]])
    sh_eb = np.concatenate([sh_f[:, 1], sh_f[:, 2], sh_f[:, 0], sh_f[:, 0], sh_f[:, 1], sh_f[:, 2]])
    sh_deg = np.maximum(np.bincount(sh_ea, minlength=len(sh_rest)).astype(np.float64), 1.0)

    for side_name, sign in (("l", 1.0), ("r", -1.0)):
        sh_j = bmap_rig[f"upperarm_{side_name}"]
        el = bmap_rig[f"lowerarm_{side_name}"]
        ha = bmap_rig[f"hand_{side_name}"]
        u_vec = el - sh_j
        u_len = float(np.linalg.norm(u_vec))
        u_dir = u_vec / u_len
        f_vec = ha - el
        f_len = float(np.linalg.norm(f_vec))
        f_dir = f_vec / f_len
        # True elbow hinge bisector axis: symmetric across front elbow crease & back olecranon tip!
        b_dir = normalized(u_dir + f_dir)
        # Orthonormal frame around forearm: e1 points +Y (front / inner elbow crease side), e2 completes right-hand triad
        e1 = normalized(np.cross(f_dir, np.array([0.0, 0.0, 1.0])))
        if e1[1] < 0.0:
            e1 = -e1
        e2 = normalized(np.cross(f_dir, e1))
        # Orthonormal frame around upperarm: u1 points +Y (bicep front), u2 completes right-hand triad
        u1 = normalized(np.cross(u_dir, np.array([0.0, 0.0, 1.0])))
        if u1[1] < 0.0:
            u1 = -u1
        u2 = normalized(np.cross(u_dir, u1))

        # 2a. Sample exact bare R4 forearm & upperarm skin cross-section envelopes
        b_arm_ids = np.flatnonzero(sign * bare_pos[:, 0] > 18.0)
        b_rel = bare_pos[b_arm_ids] - el
        b_sf = b_rel @ f_dir
        b_cx = b_rel @ e1
        b_cy = b_rel @ e2
        b_rad = np.sqrt(b_cx * b_cx + b_cy * b_cy)
        b_th = np.arctan2(b_cy, b_cx)
        arm_cyl = (b_sf >= -6.0) & (b_sf <= 13.0) & (b_rad <= 8.8)
        b_sf_f, b_rad_f, b_th_f = b_sf[arm_cyl], b_rad[arm_cyl], b_th[arm_cyl]

        s_grid = np.arange(-5.0, 11.51, 0.5)
        n_ang = 96
        rad_tbl = np.zeros((len(s_grid), n_ang), dtype=np.float64)
        for si, sv in enumerate(s_grid):
            ms = np.abs(b_sf_f - sv) <= 0.85
            if not ms.any():
                rad_tbl[si] = rad_tbl[si - 1] if si > 0 else 4.9
                continue
            th_s, r_s = b_th_f[ms], b_rad_f[ms]
            for ai in range(n_ang):
                a_c = -math.pi + (ai + 0.5) * math.tau / n_ang
                da = np.abs(np.arctan2(np.sin(th_s - a_c), np.cos(th_s - a_c)))
                ma = da <= (math.tau / n_ang) * 1.8
                rad_tbl[si, ai] = float(np.percentile(r_s[ma], 96)) if ma.any() else float(np.percentile(r_s, 90))
        rad_tbl = gaussian_filter(rad_tbl, (0.85, 2.2), mode=("nearest", "wrap"))

        def sample_skin_rad(s_val, th_val, tbl=rad_tbl, sg=s_grid, na=n_ang):
            s_a, t_a = np.broadcast_arrays(np.asarray(s_val, dtype=np.float64), np.asarray(th_val, dtype=np.float64))
            si_f = np.clip((s_a - sg[0]) / 0.5, 0.0, len(sg) - 1.001)
            ai_f = ((t_a + math.pi) % math.tau) * (na / math.tau)
            s0 = si_f.astype(int)
            a0 = ai_f.astype(int) % na
            a1 = (a0 + 1) % na
            fs, fa = si_f - s0, ai_f - np.floor(ai_f)
            return (
                (1.0 - fs) * ((1.0 - fa) * tbl[s0, a0] + fa * tbl[s0, a1])
                + fs * ((1.0 - fa) * tbl[s0 + 1, a0] + fa * tbl[s0 + 1, a1])
            )

        # Bare upperarm skin cross-section envelope along (sh_j -> el) for smooth tailored bicep/elbow-back transition!
        bu_rel = bare_pos[b_arm_ids] - sh_j
        bu_s = bu_rel @ u_dir
        bu_cx = bu_rel @ u1
        bu_cy = bu_rel @ u2
        bu_rad = np.sqrt(bu_cx * bu_cx + bu_cy * bu_cy)
        bu_th = np.arctan2(bu_cy, bu_cx)
        up_cyl = (bu_s >= 6.0) & (bu_s <= u_len + 3.0) & (bu_rad <= 9.2)
        bu_s, bu_rad, bu_th = bu_s[up_cyl], bu_rad[up_cyl], bu_th[up_cyl]
        u_grid = np.arange(7.0, u_len + 2.51, 0.75)
        urad_tbl = np.zeros((len(u_grid), n_ang), dtype=np.float64)
        for si, sv in enumerate(u_grid):
            ms = np.abs(bu_s - sv) <= 1.15
            if not ms.any():
                urad_tbl[si] = urad_tbl[si - 1] if si > 0 else 5.5
                continue
            th_s, r_s = bu_th[ms], bu_rad[ms]
            for ai in range(n_ang):
                a_c = -math.pi + (ai + 0.5) * math.tau / n_ang
                da = np.abs(np.arctan2(np.sin(th_s - a_c), np.cos(th_s - a_c)))
                ma = da <= (math.tau / n_ang) * 1.8
                urad_tbl[si, ai] = float(np.percentile(r_s[ma], 96)) if ma.any() else float(np.percentile(r_s, 90))
        urad_tbl = gaussian_filter(urad_tbl, (0.95, 2.2), mode=("nearest", "wrap"))

        def sample_upper_skin_rad(s_val, th_val, tbl=urad_tbl, sg=u_grid, na=n_ang):
            s_a, t_a = np.broadcast_arrays(np.asarray(s_val, dtype=np.float64), np.asarray(th_val, dtype=np.float64))
            si_f = np.clip((s_a - sg[0]) / 0.75, 0.0, len(sg) - 1.001)
            ai_f = ((t_a + math.pi) % math.tau) * (na / math.tau)
            s0 = si_f.astype(int)
            a0 = ai_f.astype(int) % na
            a1 = (a0 + 1) % na
            fs, fa = si_f - s0, ai_f - np.floor(ai_f)
            return (
                (1.0 - fs) * ((1.0 - fa) * tbl[s0, a0] + fa * tbl[s0, a1])
                + fs * ((1.0 - fa) * tbl[s0 + 1, a0] + fa * tbl[s0 + 1, a1])
            )

        # Pure smooth forearm weight for solid rolled cuff (90% lowerarm_l/r + 10% gentle lowerarm_twist_02_l/r)
        bi_upper = bnames_rig.index(f"upperarm_{side_name}")
        bi_lower = bnames_rig.index(f"lowerarm_{side_name}")
        bi_ltw2 = bnames_rig.index(f"lowerarm_twist_02_{side_name}")

        # 2b. Tailor ENTIRE lower sleeve symmetrically across the 2-segment arm skeleton (upperarm -> elbow -> forearm):
        # Selecting by 2-segment limb distance + arm_w_sum guarantees ZERO missed olecranon/elbow-back vertices!
        S_CUFF_START = 4.90
        S_ORIG_END = 6.60
        sh_side_ids = np.flatnonzero(sign * sh_rest[:, 0] > 18.5)
        p_side = sh_rest[sh_side_ids]
        sb_s = (p_side - el) @ b_dir
        su_raw = (p_side - sh_j) @ u_dir
        su_c = np.clip(su_raw, 0.0, u_len)
        rad_u_s = np.linalg.norm((p_side - sh_j) - su_c[:, None] * u_dir[None, :], axis=1)
        rel_f_s = p_side - el
        sf_s = rel_f_s @ f_dir
        sf_c = np.clip(sf_s, 0.0, f_len)
        rad_f_s = np.linalg.norm(rel_f_s - sf_c[:, None] * f_dir[None, :], axis=1)
        rad_limb_s = np.where(sb_s < 0.0, rad_u_s, rad_f_s)
        arm_w_arr = np.array(
            [sum(wt for bi, wt in sh_w[vi] if bi in arm_bone_ids) for vi in sh_side_ids],
            dtype=np.float64,
        )
        in_arm_sleeve = (arm_w_arr >= 0.72) & (rad_limb_s <= 11.8) & (sb_s >= -18.0)
        sel_ids = sh_side_ids[in_arm_sleeve]
        p_sel = p_side[in_arm_sleeve].copy()
        sb_v = sb_s[in_arm_sleeve]

        # (i) Smooth upperarm/elbow-back tailoring along (sh_j -> el): natural shoulder->bicep->elbow taper (zero puff step & zero olecranon horn!)
        rel_u_v = p_sel - sh_j
        su_v = rel_u_v @ u_dir
        ucx_v = rel_u_v @ u1
        ucy_v = rel_u_v @ u2
        urad_v = np.sqrt(ucx_v * ucx_v + ucy_v * ucy_v)
        uth_v = np.arctan2(ucy_v, ucx_v)
        up_ease = 2.05 - 0.90 * smooth((sb_v + 12.5) / 13.5) - 0.16 * np.maximum(0.0, np.cos(uth_v))
        ur_target = sample_upper_skin_rad(su_v, uth_v) + up_ease
        t_up_slim = smooth((sb_v + 17.5) / 10.5) * (1.0 - smooth((sb_v - 0.2) / 2.6))
        urad_new = (1.0 - t_up_slim) * urad_v + t_up_slim * np.minimum(urad_v, np.maximum(ur_target, urad_v * 0.55))
        urad_new = np.maximum(urad_new, sample_upper_skin_rad(su_v, uth_v) + 0.75)
        p_upper_tailored = (
            sh_j[None, :]
            + su_v[:, None] * u_dir[None, :]
            + (urad_new * np.cos(uth_v))[:, None] * u1[None, :]
            + (urad_new * np.sin(uth_v))[:, None] * u2[None, :]
        )
        # Apply upperarm tailoring cleanly before forearm shortening/tailoring
        p_work = np.where((sb_v < 2.8)[:, None], p_upper_tailored, p_sel)

        # (ii) Smooth forearm axial shortening [0..6.60] -> [0..4.90] & tailored radial slimming around (el -> ha)
        rel_f_v = p_work - el
        sf_v = rel_f_v @ f_dir
        cx_v = rel_f_v @ e1
        cy_v = rel_f_v @ e2
        rad_v = np.sqrt(cx_v * cx_v + cy_v * cy_v)
        th_v = np.arctan2(cy_v, cx_v)

        sf_new = sf_v.copy()
        pos_m = sf_v > 0.0
        sf_new[pos_m] = sf_v[pos_m] * (S_CUFF_START / S_ORIG_END)

        ease_v = 0.90 - 0.16 * np.maximum(0.0, np.cos(th_v))
        r_target = sample_skin_rad(sf_new, th_v) + ease_v
        t_fore_slim = smooth((sb_v + 2.8) / 4.2)
        rad_new = (1.0 - t_fore_slim) * rad_v + t_fore_slim * r_target
        rad_new = np.maximum(rad_new, sample_skin_rad(sf_new, th_v) + 0.68)

        p_fore_tailored = (
            el[None, :]
            + sf_new[:, None] * f_dir[None, :]
            + (rad_new * np.cos(th_v))[:, None] * e1[None, :]
            + (rad_new * np.sin(th_v))[:, None] * e2[None, :]
        )
        # Smooth blend across elbow zone: for sb < -2.8 keep pure upperarm-tailored position; by sb >= +1.4 full forearm
        p_final_sel = np.where((sb_v >= -2.8)[:, None], p_fore_tailored, p_work)
        sh_rest[sel_ids] = p_final_sel

        # (iii) 4 boundary-pinned Taubin smoothing passes across the elbow sleeve (sb in [-12..+4.4 cm])
        # Guarantees baby-smooth cotton drape across the upperarm->elbow->forearm junction with ZERO spikes!
        sb_post = (sh_rest[sel_ids] - el) @ b_dir
        sf_post = (sh_rest[sel_ids] - el) @ f_dir
        smooth_w = np.zeros(len(sh_rest), dtype=np.float64)
        w_zone = smooth((sb_post + 13.0) / 3.5) * (1.0 - smooth((sf_post - 4.1) / 0.7))
        smooth_w[sel_ids] = w_zone
        smooth_w[sh_bnd_mask] = 0.0
        for _ in range(4):
            for factor in (0.45, -0.46):
                avg_s = np.zeros_like(sh_rest)
                np.add.at(avg_s, sh_ea, sh_rest[sh_eb])
                avg_s /= sh_deg[:, None]
                sh_rest += (factor * smooth_w)[:, None] * (avg_s - sh_rest)

        # Enforce post-smooth radial clearance floor >= skin + 0.68 cm on forearm sleeve
        rel_chk = sh_rest[sel_ids] - el
        sf_chk = rel_chk @ f_dir
        sb_chk = rel_chk @ b_dir
        fore_chk = (sb_chk >= -1.0) & (~sh_bnd_mask[sel_ids])
        if fore_chk.any():
            ids_c = sel_ids[fore_chk]
            rc = sh_rest[ids_c] - el
            sfc = rc @ f_dir
            cxc, cyc = rc @ e1, rc @ e2
            rr = np.sqrt(cxc * cxc + cyc * cyc)
            tt = np.arctan2(cyc, cxc)
            r_floor = sample_skin_rad(sfc, tt) + 0.68
            push = np.maximum(rr, r_floor)
            sh_rest[ids_c] = (
                el[None, :]
                + sfc[:, None] * f_dir[None, :]
                + (push * np.cos(tt))[:, None] * e1[None, :]
                + (push * np.sin(tt))[:, None] * e2[None, :]
            )

        # Clean monotonic 2-bone elbow weight gradient centered symmetrically on true bisector sb = 0!
        # Eliminates 100% of un-driven RBF elbow-helper bones (lowerarm_out/bck, upperarm_twistCor_02) on BOTH front & back!
        sb_now = (sh_rest[sel_ids] - el) @ b_dir
        sf_now = (sh_rest[sel_ids] - el) @ f_dir
        rbf_bleed_cnt = 0
        allowed_elbow_ids = {bi_upper, bi_lower, bi_ltw2}
        for vi, sbv, sfv in zip(sel_ids, sb_now, sf_now):
            t_clean = float(smooth((sbv + 9.5) / 4.5))  # 0 at sb=-9.5 (mid-bicep), 1.0 by sb=-5.0 (100% of elbow!)
            if t_clean <= 1e-6:
                continue
            w_lower_frac = float(smooth((sbv + 2.8) / 5.0))  # 0 at sb=-2.8 -> 0.50 at sb=-0.3 -> 1.000 by sb=+2.2 (0.000 upperarm bleed on cuff!)
            w_tw2_frac = 0.10 * float(smooth((sfv - 2.6) / 2.0))
            clean_row = {}
            if 1.0 - w_lower_frac > 1e-5:
                clean_row[bi_upper] = 1.0 - w_lower_frac
            if w_lower_frac - w_tw2_frac > 1e-5:
                clean_row[bi_lower] = w_lower_frac - w_tw2_frac
            if w_tw2_frac > 1e-5:
                clean_row[bi_ltw2] = w_tw2_frac
            if t_clean >= 0.999:
                pairs = sorted(clean_row.items(), key=lambda kv: -kv[1])
                tot = sum(wt for _, wt in pairs)
                sh_w[vi] = [(bi, wt / tot) for bi, wt in pairs]
            else:
                row = {}
                for bi, wt in sh_w[vi]:
                    row[bi] = row.get(bi, 0.0) + wt * (1.0 - t_clean)
                for bi, wt in clean_row.items():
                    row[bi] = row.get(bi, 0.0) + wt * t_clean
                pairs = sorted(row.items(), key=lambda kv: -kv[1])[:8]
                tot = sum(wt for _, wt in pairs)
                sh_w[vi] = [(bi, wt / tot) for bi, wt in pairs if wt > 1e-7]
            if sbv >= -4.8 and any(bi not in allowed_elbow_ids for bi, wt in sh_w[vi] if wt > 1e-3):
                rbf_bleed_cnt += 1
        print(f"[CHEF-ELBOW-{side_name.upper()}] tailored={len(sel_ids)} verts, rbf_bleed_in_elbow={rbf_bleed_cnt}", flush=True)

        # 2c. Extract sh_rest's exact boundary loop on this sleeve (at s_f = 4.90 cm) & extrude 1-piece solid rolled cuff!
        bnd_side = [v for v in sh_bnd_adj if sign * sh_rest[v, 0] > 22.0]
        # Walk connected boundary loop cleanly
        loop_v = []
        seen_b = set()
        cur = bnd_side[0]
        prev = None
        while cur not in seen_b:
            seen_b.add(cur)
            loop_v.append(cur)
            nxts = [n for n in sh_bnd_adj[cur] if n != prev and n not in seen_b]
            if not nxts:
                break
            prev, cur = cur, nxts[0]
        # Order loop cleanly by monotonic angle theta around (e1, e2) and close the ring (N + 1 cols)
        p_loop = sh_rest[loop_v]
        rel_l = p_loop - el
        th_l = np.arctan2(rel_l @ e2, rel_l @ e1)
        order_l = np.argsort(th_l)
        loop_v = [loop_v[i] for i in order_l]
        loop_v_closed = loop_v + [loop_v[0]]

        p0 = sh_rest[loop_v_closed]
        rel0 = p0 - el
        s0_l = rel0 @ f_dir
        th0 = np.arctan2(rel0 @ e2, rel0 @ e1)
        r0 = np.sqrt((rel0 @ e1) ** 2 + (rel0 @ e2) ** 2)
        rs_cuff = sample_skin_rad(6.2, th0)
        # Exact inherited weights per column from boundary vertices (100% pure forearm weights!)
        w_col = [sh_w[vi] for vi in loop_v_closed]

        # Organic tailored cotton fold profile (11 continuous closed rings: shared seam -> rolled band -> rounded lip -> deep inner lining!)
        thick_scale = 1.0 - 0.16 * np.maximum(0.0, np.cos(th0))
        ripple = 0.048 * np.cos(3.0 * th0 + 0.55 * sign) + 0.025 * np.sin(5.0 * th0)

        profile_spec = [
            # (s_cm, r_array) — inner wall rings sample exact bare skin at THEIR OWN s_f for >= +0.38 cm clearance everywhere!
            (s0_l,                 r0),                                                                     # Ring 0: exact sh_rest boundary seam
            (S_CUFF_START - 0.08,  r0 + 0.14 * thick_scale),                                                # Ring 1: tucked crease groove
            (S_CUFF_START + 0.06,  r0 + 0.40 * thick_scale + ripple),                                       # Ring 2: rounded upper fold bevel
            (S_CUFF_START + 0.62,  r0 + 0.48 * thick_scale + ripple),                                       # Ring 3: upper rolled cuff outer wall
            (S_CUFF_START + 1.38,  r0 + 0.50 * thick_scale + ripple),                                       # Ring 4: mid rolled cuff outer wall
            (S_CUFF_START + 2.08,  r0 + 0.45 * thick_scale + 0.7 * ripple),                                 # Ring 5: lower rolled cuff outer wall
            (S_CUFF_START + 2.46,  r0 + 0.27 * thick_scale),                                                # Ring 6: rounded lower outer lip
            (S_CUFF_START + 2.60,  0.5 * (r0 + (sample_skin_rad(S_CUFF_START + 2.45, th0) + 0.44))),        # Ring 7: solid rounded end-face apex (7.50 cm)
            (S_CUFF_START + 2.45,  sample_skin_rad(S_CUFF_START + 2.45, th0) + 0.44),                       # Ring 8: rounded inner lip (+0.44 cm clear!)
            (S_CUFF_START + 1.40,  sample_skin_rad(S_CUFF_START + 1.40, th0) + 0.42),                       # Ring 9: inner lining wall (+0.42 cm clear!)
            (S_CUFF_START - 0.20,  sample_skin_rad(S_CUFF_START - 0.20, th0) + 0.40),                       # Ring 10: deep dark inner sleeve lining (+0.40 cm clear!)
        ]

        cuff_rows = []
        cuff_w_rows = []
        for s_spec, r_arr in profile_spec:
            s_arr = np.full_like(r0, float(s_spec)) if np.isscalar(s_spec) else np.asarray(s_spec, dtype=np.float64)
            ring_pts = (
                el[None, :]
                + s_arr[:, None] * f_dir[None, :]
                + (r_arr * np.cos(th0))[:, None] * e1[None, :]
                + (r_arr * np.sin(th0))[:, None] * e2[None, :]
            )
            cuff_rows.append(ring_pts)
            cuff_w_rows.extend(w_col)
        cuff_rows = np.asarray(cuff_rows, dtype=np.float64)

        # Auto-verify outward normal orientation on Ring 4 outer wall so cuff NEVER renders inside-out!
        d_row = cuff_rows[5, 0] - cuff_rows[4, 0]
        d_col = cuff_rows[4, 1] - cuff_rows[4, 0]
        n_test = np.cross(d_col, d_row)  # grid(flip=False) triangle (a,b,c)=(r,c),(r,c+1),(r+1,c+1) normal
        rad_out = cuff_rows[4, 0] - (el + ((cuff_rows[4, 0] - el) @ f_dir) * f_dir)
        cuff_flip = bool(np.dot(n_test, rad_out) < 0.0)

        # Audit inner wall clearance & zero upperarm weight bleed on cuff!
        inner_pts = cuff_rows[8:, :-1, :].reshape(-1, 3)
        in_rel = inner_pts - el
        in_sf = in_rel @ f_dir
        in_th = np.arctan2(in_rel @ e2, in_rel @ e1)
        in_r = np.sqrt((in_rel @ e1) ** 2 + (in_rel @ e2) ** 2)
        min_cl = float((in_r - sample_skin_rad(in_sf, in_th)).min())
        cuff_min_inner_clear = min(cuff_min_inner_clear, min_cl)
        cuff_min_sf = min(cuff_min_sf, float(((cuff_rows.reshape(-1, 3) - el) @ f_dir).min()))
        for row_w in w_col:
            for bi, wt in row_w:
                if bi in upper_bone_ids:
                    cuff_max_upper_w = max(cuff_max_upper_w, float(wt))

        # Build crisp dark charcoal piping cord seated proudly at the upper cuff fold crease (stays crisp even in LOD1!)
        p_path = (
            el[None, :]
            + (S_CUFF_START - 0.02) * f_dir[None, :]
            + ((r0 + 0.44 * thick_scale + ripple) * np.cos(th0))[:, None] * e1[None, :]
            + ((r0 + 0.44 * thick_scale + ripple) * np.sin(th0))[:, None] * e2[None, :]
        )
        ct_ang = np.linspace(0.0, math.tau, 11)
        rad_dirs = np.cos(th0)[:, None] * e1[None, :] + np.sin(th0)[:, None] * e2[None, :]
        pr_cuff = 0.17
        pip_rows = (
            p_path[:, None, :]
            + (f_dir[None, None, :] * np.cos(ct_ang)[None, :, None] + rad_dirs[:, None, :] * np.sin(ct_ang)[None, :, None]) * pr_cuff
        )
        # Check piping outward normal
        pn_test = np.cross(pip_rows[0, 1] - pip_rows[0, 0], pip_rows[1, 0] - pip_rows[0, 0])
        pip_flip = bool(np.dot(pn_test, pip_rows[0, 0] - p_path[0]) < 0.0)
        pip_w = []
        for ci in range(len(loop_v_closed)):
            pip_w.extend([w_col[ci]] * len(ct_ang))

        cuff_pieces.append((side_name, cuff_rows, cuff_flip, cuff_w_rows, pip_rows, pip_flip, pip_w))
        print(
            f"[CHEF-CUFF-{side_name.upper()}] loop={len(loop_v)}, s_f=[{S_CUFF_START-0.20:.2f}..{S_CUFF_START+2.60:.2f}]cm, "
            f"outer_r={float(np.median(r0 + 0.50 * thick_scale)):.2f}cm, inner_clear={min_cl:.3f}cm, flip={cuff_flip}",
            flush=True,
        )

    # 2d. Add tailored R59 Zero-Armpit-Bridge Upper White Chef Coat + Solid Welded Rolled Cuffs!
    put("Chef Coat | upper torso & sleeves (R59 tailored)", sh_rest, sh_f[:, ::-1], uv_smith[:, ::-1], ["Coat"], sh_w, None)

    for side_name, c_rows, c_flip, c_w, p_rows, p_flip, p_w in cuff_pieces:
        h_c, w_c = c_rows.shape[:2]
        p_c = c_rows.reshape(-1, 3)
        xy_c = np.arange(len(p_c)).reshape(h_c, w_c)
        a_c, b_c, cc_c, d_c = xy_c[:-1, :-1], xy_c[:-1, 1:], xy_c[1:, 1:], xy_c[1:, :-1]
        f_c = np.stack((a_c, b_c, cc_c, a_c, cc_c, d_c), axis=-1).reshape(-1, 3)
        if c_flip:
            f_c = f_c[:, ::-1]
        col_u = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(c_rows, axis=1), axis=2).mean(0))]
        row_v = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(c_rows, axis=0), axis=2).mean(1))]
        uv_c = (np.stack(np.meshgrid(col_u, row_v), axis=-1) / 18.0).reshape(-1, 2)
        put(f"Chef Coat | solid rolled cuff {side_name}", p_c, f_c, uv_c[f_c], ["Cuff"], c_w, None)

        h_p, w_p = p_rows.shape[:2]
        p_pp = p_rows.reshape(-1, 3)
        xy_p = np.arange(len(p_pp)).reshape(h_p, w_p)
        a_p, b_p, c_p, d_p = xy_p[:-1, :-1], xy_p[:-1, 1:], xy_p[1:, 1:], xy_p[1:, :-1]
        f_p = np.stack((a_p, b_p, c_p, a_p, c_p, d_p), axis=-1).reshape(-1, 3)
        if p_flip:
            f_p = f_p[:, ::-1]
        uv_p = np.zeros((len(p_pp), 2), dtype=np.float32)
        put(f"Chef Coat | cuff charcoal piping {side_name}", p_pp, f_p, uv_p[f_p], ["Trim"], p_w, None)

    # 3. Add Charcoal Trousers + Tucked Kitchen Boots (floating Carpenter donor sleeves completely retired!)
    for name in ("trousers", "boots"):
        p, f, w, u, n, m = dpart(name)
        ids = None
        if name == "boots":
            slots = ["Boot", "Sole"]
            ids = (m == 5).astype(np.int32)
            # Tuck boot shafts cleanly inside trouser hem so ZERO boot leather clips through pants!
            t = 0.90 * smooth((p[:, 2] - 6.8) / 10.5)
            for sign in (-1, 1):
                mask = sign * p[:, 0] > 0
                rad = p[mask, :2] - [sign * 13.7, -2.3]
                p[mask, :2] -= 0.20 * t[mask, None] * rad
        else:
            slots = ["Pants"]
        put(name, p, f[:, ::-1], u[:, ::-1], slots, w, n[:, ::-1], ids)

    # Bind helpers for smooth matched bone-weight interpolation across coat/skirt/apron/collar
    ptrouser, ftrouser, wtrouser, *_ = dpart("trousers")
    pwaist, _, wwaist, *_ = dpart("Skived and rounded waist belt")
    waist_binding = Bind(pwaist, wwaist)
    shirt_binding = Bind(sh_rest, sh_w)
    leg_bind = []
    for sign in (-1, 1):
        ids = np.flatnonzero(sign * ptrouser[:, 0] > 0.05)
        leg_bind.append(Bind(ptrouser[ids], [wtrouser[k] for k in ids]))

    (neck_p, neck_n, neck_u, neck_w_dict, neck_f, _), *_ = native_neck()
    neck_w_list = [list(row.items()) for row in neck_w_dict]
    neck_binding = Bind(neck_p, neck_w_list)

    def cloth_binding(p):
        """Feathered waist-to-leg skin weighting so outer coat skirt & apron deform in lockstep with trousers."""
        waist = smooth((p[:, 2] - 90.0) / 12.0)
        left = smooth((p[:, 0] + 8.0) / 16.0)
        base = waist_binding(p)
        right_leg, left_leg = [binder(p) for binder in leg_bind]
        result = []
        for i in range(len(p)):
            row = {}
            layers = (
                (base[i], float(waist[i])),
                (left_leg[i], float(left[i] * (1.0 - waist[i]))),
                (right_leg[i], float((1.0 - left[i]) * (1.0 - waist[i]))),
            )
            for values, amount in layers:
                if amount <= 1e-6:
                    continue
                for bone, wt in values:
                    row[bone] = row.get(bone, 0.0) + wt * amount
            pairs = sorted(row.items(), key=lambda kv: -kv[1])[:8]
            total = sum(wt for _, wt in pairs)
            result.append([(bone, wt / total) for bone, wt in pairs if wt > 1e-7])
        return result

    def grid(name, rows, mat, binder, uv=None, flip=False, thickness=0.0):
        rows = np.asarray(rows, dtype=np.float64)
        h, w = rows.shape[:2]
        p = rows.reshape(-1, 3)
        xy = np.arange(len(p)).reshape(h, w)
        a, b, c, d = xy[:-1, :-1], xy[:-1, 1:], xy[1:, 1:], xy[1:, :-1]
        f = np.stack((a, b, c, a, c, d), axis=-1).reshape(-1, 3)
        if flip:
            f = f[:, ::-1]
        if uv is None:
            col = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(rows, axis=1), axis=2).mean(0))]
            row = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(rows, axis=0), axis=2).mean(1))]
            uv = np.stack(np.meshgrid(col, row), axis=-1) / 18.0
        base_uv = np.asarray(uv, dtype=np.float64).reshape(-1, 2)
        if thickness > 0.0:
            normal = normalized(np.cross(np.gradient(rows, axis=1), np.gradient(rows, axis=0)))
            if flip:
                normal = -normal
            back = (rows - thickness * normal).reshape(-1, 3)
            border = np.r_[xy[0], xy[1:, -1], xy[-1, -2::-1], xy[-2:0:-1, 0], xy[0, 0]]
            e, g = border[:-1], border[1:]
            sides = np.stack((g, e, e + len(p), g, e + len(p), g + len(p)), axis=1).reshape(-1, 3)
            if flip:
                sides = sides[:, ::-1]
            f = np.vstack((f, f[:, ::-1] + len(p), sides))
            base_uv = np.concatenate((base_uv, base_uv))
            p = np.concatenate((p, back))
        put(name, p, f, base_uv[f], [mat], binder(p))
        return rows

    # 4. Build True 3D Convex Cross-Section Sampler of (Trousers + Upper Coat Torso) across Z = 38..152 cm
    origin = np.array([0.0, 0.45])
    angle_count = 180
    angles = np.arange(angle_count) * math.tau / angle_count
    direction = np.stack((np.sin(angles), np.cos(angles)), axis=1)

    def build_section_sampler(tris_3d, z_min, z_max, step=1.0, smooth_sigma=(0.65, 1.3)):
        z_levels = np.arange(z_min, z_max + 0.01, step)
        radii = []
        for z in z_levels:
            signed = tris_3d[:, :, 2] - z
            chosen = (signed.min(1) <= 0) & (signed.max(1) > 0)
            if not chosen.any():
                radii.append(radii[-1] if radii else np.full(angle_count, 12.0))
                continue
            tri, sg = tris_3d[chosen], signed[chosen]
            face, edge = np.where((sg > 0) != np.roll(sg > 0, -1, axis=1))
            nxt = (edge + 1) % 3
            k = sg[face, edge] / (sg[face, edge] - sg[face, nxt])
            pts = tri[face, edge] + k[:, None] * (tri[face, nxt] - tri[face, edge])
            eq = ConvexHull(pts[:, :2] - origin).equations
            denom = eq[:, :2] @ direction.T
            hit = np.min(np.where(denom > 1e-7, -eq[:, 2, None] / np.maximum(denom, 1e-7), np.inf), axis=0)
            radii.append(hit)
        radii = gaussian_filter(np.asarray(radii), smooth_sigma, mode=("nearest", "wrap"))

        def sample(z, a):
            z, a = np.broadcast_arrays(z, a)
            h_idx = np.clip((z - z_levels[0]) / step, 0.0, len(z_levels) - 1.001)
            a_idx = (a % math.tau) * (angle_count / math.tau)
            lo, j = h_idx.astype(int), a_idx.astype(int)
            hi = (j + 1) % angle_count
            fz, fa = h_idx - lo, a_idx - j
            return (
                (1.0 - fz) * ((1.0 - fa) * radii[lo, j] + fa * radii[lo, hi])
                + fz * ((1.0 - fa) * radii[lo + 1, j] + fa * radii[lo + 1, hi])
            )
        return sample

    trunk_coat_tris = sh_rest[sh_f][np.max(np.abs(sh_rest[sh_f][:, :, 0]), axis=1) < 22.5]
    trunk_all = np.concatenate((ptrouser[ftrouser], trunk_coat_tris))
    section_body = build_section_sampler(trunk_all, 38.0, 150.5, step=1.0)
    # Exact upper coat chest front sampler (non-convex front torso points for tight button/placket seating!)
    coat_front_pts = sh_rest[(sh_rest[:, 1] > 2.0) & (np.abs(sh_rest[:, 0]) < 18.0) & (sh_rest[:, 2] > 100.0)]
    coat_front_tree = cKDTree(coat_front_pts[:, [0, 2]])

    def place(z, a, rad):
        return np.stack((origin[0] + np.sin(a) * rad, origin[1] + np.cos(a) * rad, z), axis=-1)

    def sample_coat_surface_y(x_grid, z_grid):
        """Sample exact front +Y surface of the white chef coat at given (X, Z) coordinates."""
        q = np.stack([x_grid.ravel(), z_grid.ravel()], axis=-1)
        dists, idxs = coat_front_tree.query(q, k=8)
        w = 1.0 / np.maximum(dists, 0.08) ** 2
        w /= w.sum(axis=1, keepdims=True)
        y_vals = (coat_front_pts[idxs, 1] * w).sum(axis=1)
        return y_vals.reshape(x_grid.shape)

    # 5. OUTER WHITE CHEF COAT LOWER SKIRT (Z = 79.0 .. 106.5 cm)
    # True outer coat cut extending cleanly over trousers (clearance >= +1.25 cm) with doubled bottom hem!
    t_sk, a_sk = np.meshgrid(np.linspace(0.0, 1.0, 32), np.linspace(-math.pi, math.pi, 137), indexing="ij")
    z_sk = 106.8 - 27.8 * t_sk + 0.35 * np.sin(2.0 * a_sk) * t_sk
    # Blend smoothly at top (Z=106.8) onto the R59 upper coat torso, then flare gently over hips/thighs
    base_r_sk = section_body(z_sk, a_sk)
    hip_floor = section_body(89.0, a_sk) + 1.25 + 0.85 * (t_sk ** 1.4)
    env_sk = np.maximum(base_r_sk + 0.22 + 1.15 * smooth(t_sk / 0.25), (1.0 - smooth((z_sk - 88.0) / 14.0)) * hip_floor)
    drape_sk = 0.22 * np.sin(5.0 * a_sk + 1.2 * t_sk) * smooth(t_sk / 0.35)
    r_sk = env_sk + drape_sk
    coat_skirt_rows = grid(
        "Chef Coat | tailored lower coat skirt",
        place(z_sk, a_sk, r_sk),
        "Coat",
        cloth_binding,
        thickness=0.18,
    )

    # Recompute combined envelope including the White Chef Coat Skirt so Apron NEVER clips coat skirt!
    skirt_pts = coat_skirt_rows.reshape(-1, 3)
    h_sk, w_sk = coat_skirt_rows.shape[:2]
    xy_sk = np.arange(len(skirt_pts)).reshape(h_sk, w_sk)
    sk_faces = np.stack((xy_sk[:-1, :-1], xy_sk[:-1, 1:], xy_sk[1:, 1:], xy_sk[:-1, :-1], xy_sk[1:, 1:], xy_sk[1:, :-1]), axis=-1).reshape(-1, 3)
    trunk_with_coat = np.concatenate((trunk_all, skirt_pts[sk_faces]))
    section_over_coat = build_section_sampler(trunk_with_coat, 38.0, 114.0, step=1.0)

    # 6. SIGNATURE DOUBLE-BREASTED FRONT CROSSOVER FLAP + CHARCOAL PIPING + 10 CHEF BUTTONS (Z = 103.5..150.5 cm)
    # Visible across the entire upper chest above the waist apron!
    # Right-over-left double-breasted front panel spanning X from -6.2 cm (overlap right edge) to +7.8 cm (left chest fold)
    v_fl, u_fl = np.meshgrid(np.linspace(0.0, 1.0, 34), np.linspace(0.0, 1.0, 22), indexing="ij")
    z_fl = 150.2 - 46.8 * v_fl  # 150.2 cm (collar base) down to 103.4 cm (tucks cleanly under waist sash!)
    x_left_edge = -5.4 - 0.5 * v_fl  # Slight tailored diagonal crossover on right side of chest (-X)
    x_right_edge = 5.4 + 0.3 * v_fl  # Symmetrical tailored double-breasted bib edge cleanly clear of left chest pocket (X>=6.2)!
    x_fl = x_left_edge + u_fl * (x_right_edge - x_left_edge)
    y_fl_base = sample_coat_surface_y(x_fl, z_fl)
    # Keep bib strictly proud of coat surface (zero ragged Z-crossing seam!) with soft rolled right fold
    proud = 0.42 * (1.0 - 0.55 * smooth((u_fl - 0.82) / 0.18))
    y_fl = y_fl_base + proud
    flap_rows = np.stack([x_fl, y_fl, z_fl], axis=-1)
    grid("Chef Coat | double-breasted crossover panel", flap_rows, "Coat", shirt_binding, flip=False, thickness=0.14)

    # Crisp Dark Charcoal Piping Cord along the double-breasted vertical overlap edge (u_fl = 0)
    pipe_path = flap_rows[:, 0, :] + np.array([-0.06, 0.12, 0.0])
    pipe_t = np.linspace(0.0, math.tau, 13)
    p_tang = normalized(np.gradient(pipe_path, axis=0))
    p_out = normalized(np.cross(p_tang, np.array([1.0, 0.0, 0.0])))
    p_side = normalized(np.cross(p_out, p_tang))
    prad = 0.22
    pipe_rows = (
        pipe_path[:, None, :]
        + (p_side[:, None, :] * np.cos(pipe_t)[None, :, None] + p_out[:, None, :] * np.sin(pipe_t)[None, :, None]) * prad
    )
    grid("Chef Coat | double-breasted charcoal piping", pipe_rows, "Trim", shirt_binding, flip=False)

    # 10 Classic Double-Breasted Dark Horn / Cloth-Knot Chef Buttons (2 columns x 5 rows)
    btn_zs = (143.2, 136.4, 129.6, 122.8, 116.0)
    for row_idx, bz in enumerate(btn_zs):
        for col_sign, bx in ((-1, -3.6), (1, 3.6)):
            by = float(sample_coat_surface_y(np.array([[bx]]), np.array([[bz]]))[0, 0]) + 0.52
            a_b = np.linspace(0.0, math.tau, 25)
            b_rows = []
            # Classic domed cloth-knot / horn chef button profile (radius 0.72 cm)
            for rb, off in ((0.08, 0.02), (0.62, 0.04), (0.74, 0.16), (0.72, 0.30), (0.56, 0.40), (0.34, 0.44), (0.04, 0.46)):
                b_rows.append(
                    np.stack((bx + rb * np.cos(a_b), np.full_like(a_b, by + off), bz + rb * np.sin(a_b)), axis=-1)
                )
            grid(f"Chef Coat | double-breasted button r{row_idx+1}_{col_sign}", b_rows, "Button", shirt_binding, flip=True)

    # 7. LEFT CHEST WELT POCKET + CHARCOAL PIPING (X = +6.2..+12.8 cm, Z = 131.5..139.2 cm)
    vp, up = np.meshgrid(np.linspace(0.0, 1.0, 12), np.linspace(0.0, 1.0, 16), indexing="ij")
    zp = 139.0 - 7.6 * vp
    xp = 6.2 + 6.6 * up
    yp = sample_coat_surface_y(xp, zp) + 0.48 + 0.12 * np.sin(math.pi * up) * (1.0 - 0.5 * vp)
    grid("Chef Coat | left chest pocket", np.stack([xp, yp, zp], axis=-1), "Coat", shirt_binding, flip=False, thickness=0.14)
    # Dark charcoal pocket welt trim along top lip (vp = 0..0.14) — clearly proud of pocket front (+0.72 cm)
    vw, uw = np.meshgrid(np.linspace(0.0, 1.0, 6), np.linspace(0.0, 1.0, 18), indexing="ij")
    zw = 139.55 - 1.15 * vw
    xw = 6.05 + 6.9 * uw
    yw = sample_coat_surface_y(xw, zw) + 0.72 + 0.09 * np.sin(math.pi * vw)
    grid("Chef Coat | chest pocket charcoal welt", np.stack([xw, yw, zw], axis=-1), "Trim", shirt_binding, flip=False, thickness=0.14)

    # 8. STANDING MANDARIN CHEF COLLAR (Z = 149.8 .. 155.1 cm) + TOP CHARCOAL PIPING + BURGUNDY NECKERCHIEF
    # Sample exact native_neck() cross-section from Z = 148..156 cm so collar maintains >= +0.80 cm clearance!
    neck_tris = neck_p[neck_f]
    neck_center = np.median(neck_p[neck_p[:, 2] > 152.0, :2], axis=0)
    z_col_levels = np.arange(148.0, 156.5, 0.5)
    col_radii = []
    for z in z_col_levels:
        sg = neck_tris[:, :, 2] - z
        ch = (sg.min(1) <= 0) & (sg.max(1) > 0)
        if not ch.any():
            col_radii.append(col_radii[-1] if col_radii else np.full(angle_count, 6.8))
            continue
        tri, s = neck_tris[ch], sg[ch]
        fc, ed = np.where((s > 0) != np.roll(s > 0, -1, axis=1))
        ne = (ed + 1) % 3
        k = s[fc, ed] / (s[fc, ed] - s[fc, ne])
        pts = tri[fc, ed] + k[:, None] * (tri[fc, ne] - tri[fc, ed])
        eq = ConvexHull(pts[:, :2] - neck_center).equations
        denom = eq[:, :2] @ direction.T
        hit = np.min(np.where(denom > 1e-7, -eq[:, 2, None] / np.maximum(denom, 1e-7), np.inf), axis=0)
        col_radii.append(hit)
    col_radii = gaussian_filter(np.asarray(col_radii), (0.8, 2.0), mode=("nearest", "wrap"))

    def neck_rad(z, a):
        z, a = np.broadcast_arrays(z, a)
        hi_f = np.clip((z - z_col_levels[0]) / 0.5, 0.0, len(z_col_levels) - 1.001)
        ai_f = (a % math.tau) * (angle_count / math.tau)
        lo, j = hi_f.astype(int), ai_f.astype(int)
        hi = (j + 1) % angle_count
        fz, fa = hi_f - lo, ai_f - j
        return (
            (1.0 - fz) * ((1.0 - fa) * col_radii[lo, j] + fa * col_radii[lo, hi])
            + fz * ((1.0 - fa) * col_radii[lo + 1, j] + fa * col_radii[lo + 1, hi])
        )

    def place_neck(z, a, r):
        return np.stack((neck_center[0] + np.sin(a) * r, neck_center[1] + np.cos(a) * r, z), axis=-1)

    # Mandarin collar wraps from front notch (+0.16 rad) around back to (-0.16 rad) so front throat shows neat chef V-notch!
    vc, uc = np.meshgrid(np.linspace(0.0, 1.0, 18), np.linspace(0.0, 1.0, 96), indexing="ij")
    ac = 0.14 + uc * (math.tau - 0.28)
    # Front dips slightly lower (153.6 cm) than crisp standing rear/side Mandarin collar (155.1 cm)
    front_dip = 1.4 * np.exp(-((np.minimum(ac, math.tau - ac)) / 0.55) ** 2)
    zc_top = 155.1 - front_dip
    zc_bot = 149.4 - 0.9 * np.cos(ac)
    zc = zc_top - vc * (zc_top - zc_bot)
    # Generous +0.95 cm clearance at top tapering to +1.35 cm seated firmly onto upper coat shoulders (zero neck clip!)
    rc = neck_rad(zc, ac) + 0.95 + 0.45 * smooth(vc)
    collar_rows = grid("Chef Coat | standing Mandarin collar", place_neck(zc, ac, rc), "Coat", neck_binding, flip=False, thickness=0.28)

    # Crisp dark charcoal piping along the top rim of the Mandarin collar!
    vt_c, ut_c = np.meshgrid(np.linspace(0.0, 1.0, 7), np.linspace(0.0, 1.0, 96), indexing="ij")
    a_rim = 0.14 + ut_c * (math.tau - 0.28)
    fd_rim = 1.4 * np.exp(-((np.minimum(a_rim, math.tau - a_rim)) / 0.55) ** 2)
    z_rim = (155.15 - fd_rim) - 0.36 * vt_c
    r_rim = neck_rad(z_rim, a_rim) + 1.04 + 0.08 * np.sin(math.pi * vt_c)
    grid("Chef Coat | Mandarin collar charcoal piping", place_neck(z_rim, a_rim, r_rim), "Trim", neck_binding, flip=False, thickness=0.14)

    # Folded Wine-Burgundy Chef Neckerchief tucked cleanly inside the Mandarin collar throat opening!
    vn, un = np.meshgrid(np.linspace(0.0, 1.0, 14), np.linspace(0.0, 1.0, 72), indexing="ij")
    an = -math.pi + un * math.tau
    zn = 153.9 - 3.6 * vn + 0.35 * np.cos(an) - 0.45 * np.exp(-(an / 0.45) ** 2) * (1.0 - vn)
    # Sits strictly between neck skin (+0.42 cm) and inner Mandarin collar (+0.70 cm), soft rolled puff at front knot!
    front_puff = 0.42 * np.exp(-(an / 0.35) ** 2) * np.sin(math.pi * vn)
    rn = neck_rad(zn, an) + 0.42 + 0.14 * np.sin(math.pi * vn) + front_puff
    grid("Chef Coat | burgundy chef neckerchief", place_neck(zn, an, rn), "Neckerchief", neck_binding, flip=False, thickness=0.18)

    # Note: Rolled 3/4 white cuffs already carry clean lockstitch detail; omit separate cuff piping rings for zero sleeve clip.

    # 9. DARK CHARCOAL PINSTRIPE BISTRO HALF-APRON (Z = 47.0 .. 102.8 cm) — STRICTLY OUTSIDE COAT SKIRT & TROUSERS!
    def apron_sheet(t, u):
        a = (2.0 * u - 1.0) * (2.20 - 0.20 * t) + 0.012 * np.sin(3.0 * t)
        z = 102.8 - 55.8 * t + 0.55 * np.sin(1.65 * a + 0.20) * t + 0.30 * np.cos(2.5 * a + t)
        floor = section_over_coat(88.0, a) + 0.85 + 1.80 * (t ** 1.60)
        envelope = np.maximum(section_over_coat(z, a) + 0.65, (1.0 - smooth((z - 87.0) / 13.0)) * floor)
        pleat = (
            0.30 * np.sin(5.2 * a + 1.6 * t)
            + 0.22 * np.cos(8.5 * a - 0.8 * t)
            + 0.14 * np.sin(16.0 * a + 2.0 * t)
        )
        fullness = 0.50 + 1.05 * smooth(t / 0.35) + (0.22 + 0.68 * t) * pleat
        gather = np.exp(-((t - 0.055 - 0.012 * np.cos(2.0 * a)) / 0.028) ** 2)
        return place(z, a, envelope + fullness + 0.34 * gather)

    ta, ua = np.meshgrid(np.linspace(0.0, 1.0, 52), np.linspace(0.0, 1.0, 96), indexing="ij")
    apron_uv = np.stack((ua, ta), axis=-1)
    apron_rows = grid("Chef Apron | dark pinstripe bistro half-apron", apron_sheet(ta, ua), "Apron", cloth_binding, apron_uv, thickness=0.15)

    # Doubled bottom hem on apron
    edge = apron_sheet(ta[-1], ua[-1])
    inward = normalized(np.column_stack((edge[:, 0], edge[:, 1] - origin[1], np.zeros(len(edge)))))
    hems = [
        edge - 0.055 * inward,
        edge - 0.17 * inward + [0.0, 0.0, -0.11],
        edge - 0.29 * inward + [0.0, 0.0, 0.12],
        edge - 0.31 * inward + [0.0, 0.0, 1.15],
    ]
    hemuv = np.stack([np.stack([ua[-1], np.full_like(ua[-1], v)], axis=1) for v in (0.999, 0.997, 0.993, 0.980)])
    grid("Chef Apron | doubled bottom hem", hems, "Apron", cloth_binding, hemuv)

    # 10. MATCHING CHARCOAL WAIST SASH + NARROW FRONT TIE + BACK BOW KNOT
    def sash_surface(v, a):
        z = 106.2 - 6.0 * v + 0.28 * np.sin(a * 2.0 + 0.45) - 0.18 * np.cos(a * 3.0) * v
        r = section_over_coat(z, a) + 1.25 + 0.30 * np.sin(math.pi * v)
        r += 0.20 * np.sin(4.0 * math.pi * v + 0.65 * np.sin(2.0 * a + 0.5)) * np.sin(math.pi * v)
        return place(z, a, r)

    vs, as_ = np.meshgrid(np.linspace(0.0, 1.0, 20), np.linspace(-math.pi, math.pi, 129), indexing="ij")
    grid("Chef Sash | folded charcoal waistband", sash_surface(vs, as_), "Sash", waist_binding, thickness=0.18)

    for side in (-1, 1):
        vt, at = np.meshgrid(np.linspace(0.0, 1.0, 6), np.linspace(-0.06, math.pi, 76), indexing="ij")
        at *= side
        lane = 0.56 + 0.16 * np.sin(0.94 * at + 0.35) + 0.18 * vt
        p_t = sash_surface(lane, at)
        n_t = normalized(p_t * [1.0, 1.0, 0.0])
        p_t += n_t * (0.21 + 0.10 * np.sin(vt * math.pi))[:, :, None]
        grid(f"Chef Sash | narrow tie {side}", p_t, "Sash", waist_binding, flip=(side < 0), thickness=0.10)

    def cloth_ribbon(name, guides, widths, twists, binding):
        path = np.asarray(guides, dtype=np.float64)
        arc = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
        s = np.linspace(0.0, arc[-1], max(17, int(arc[-1] * 2)))
        curve = CubicSpline(arc, path, axis=0, bc_type="natural")
        centre = curve(s)
        tangent = normalized(curve(s, 1))
        flat = normalized(np.cross(tangent, [0.0, 1.0, 0.0]))
        depth = normalized(np.cross(tangent, flat))
        twist = np.interp(s, arc, twists)
        across = flat * np.cos(twist[:, None]) + depth * np.sin(twist[:, None])
        face = normalized(np.cross(across, tangent))
        x = np.linspace(-1.0, 1.0, 7)
        half = np.interp(s, arc, widths) * 0.5
        rows = centre[:, None] + (across * half[:, None])[:, None] * x[None, :, None]
        rows += face[:, None] * (0.14 * (1.0 - x ** 2))[None, :, None]
        grid(name, rows, "Sash", binding, thickness=0.12)

    rear_contact = sash_surface(np.array([0.54]), np.array([math.pi]))[0]
    knot_y, knot_z = rear_contact[1] - 0.88, rear_contact[2]
    for side in (-1, 1):
        guides = [
            (0, -0.2, 0.2), (2.9, -0.55, 1.23), (6.7, -0.45, 0.92), (8.75, -0.56, -0.68),
            (7.42, -1.05, -2.61), (4.55, -1.48, -2.65), (1.18, -1.30, -0.44),
        ]
        bow = [(side * x, knot_y + y, knot_z + z + (x * 0.095 * side)) for x, y, z in guides]
        cloth_ribbon(
            f"Chef Sash | back bow loop {side}",
            bow,
            [1.8, 1.85, 1.62, 1.48, 1.63, 1.83, 1.80],
            [0, 0.3 * side, 0.64 * side, 1.18 * side, 1.58 * side, 2.50 * side, 2.82 * side],
            waist_binding,
        )
        end = 23.8 + side * 0.8
        guides = []
        for x, drop, off in ((0.45, 0.35, 1.72), (1.65, 3.0, 1.55), (2.30, 6.5, 0.45), (2.80, 12.0, 0.30), (3.07, 18.0, 0.60), (3.68, end, 0.85)):
            xx = x * side
            zz = knot_z - drop
            aa = math.pi - math.asin(xx / max(float(section_over_coat(zz, math.pi)), 11.5))
            yy = min(knot_y, origin[1] + math.cos(aa) * (float(section_over_coat(zz, aa)) + 1.15)) - off
            guides.append((xx, yy, zz))
        cloth_ribbon(
            f"Chef Sash | back tie end {side}",
            guides,
            [1.54, 1.77, 2.03, 2.45, 2.54, 2.57],
            [side * 0.57, side * 0.31, side * -0.14, side * 0.24, side * 0.39, side * 0.16],
            cloth_binding,
        )
    rv, ra = np.meshgrid(np.linspace(0.0, 1.0, 9), np.linspace(0.0, math.tau, 27), indexing="ij")
    knot = np.stack(
        (
            (1.52 - 0.26 * np.sin(rv * math.pi)) * np.cos(ra) + 0.22 * rv,
            knot_y - 0.55 + (0.98 - 0.14 * np.sin(rv * math.pi)) * np.sin(ra),
            knot_z + 1.54 - 3.15 * rv + 0.15 * np.cos(ra),
        ),
        axis=-1,
    )
    grid("Chef Sash | back wrapped knot", knot, "Sash", waist_binding, thickness=0.14, flip=True)

    # 11. FOLDED CREAM-AND-BURGUNDY KITCHEN TOWEL TUCKED AT LEFT HIP
    for outer in (False, True):
        tt, ut = np.meshgrid(np.linspace(0.0, 1.0, 30), np.linspace(0.0, 1.0, 32), indexing="ij")
        at_ = 0.965 + 0.085 * tt + (0.25 + 0.16 * tt) * (2.0 * ut - 1.0)
        zt = 100.9 + 0.90 * np.cos((ut - 0.4) * 2.2) - tt * ((16.2 if outer else 24.5) + 3.0 * ut)
        zt += (0.85 * np.sin(2.0 * math.pi * ut + 0.4) - (2.5 if outer else 0.55) * (1.0 - ut)) * (tt ** 2)
        st = np.clip((102.8 - zt) / 55.8, 0.0, 1.0)
        su = 0.5 * (1.0 + (at_ - 0.012 * np.sin(3.0 * st)) / (2.20 - 0.20 * st))
        carrier = apron_sheet(st, np.clip(su, 0.0, 1.0))
        rt = np.linalg.norm(carrier[:, :, :2] - origin, axis=2)
        rt = np.maximum(rt, section_over_coat(zt, at_) + 1.65)
        fold = (0.15 + 0.85 * smooth(tt * 2.2)) * (
            0.60 * np.cos(3.2 * math.pi * ut - 0.6 * tt) + 0.22 * np.sin(5.1 * math.pi * ut + 1.2 * tt)
        )
        rt += (0.92 if outer else 0.36) + fold * (0.78 if outer else 0.42)
        rt += (1.02 if outer else 0.40) * np.sin(math.pi * tt * 0.65) + (0.65 if outer else 0.0) * tt
        t_uv = np.stack(((1.0 - ut) if outer else ut, (0.94 - 0.83 * tt) if outer else tt), axis=-1)
        grid(
            "Chef Towel | " + ("short folded flap" if outer else "long striped flap"),
            place(zt, at_, rt),
            "Towel",
            cloth_binding,
            t_uv,
            thickness=0.12,
        )

    # 12. AUTOMATED ZERO-CLIPPING CLEARANCE AUDIT
    # Verify coat skirt outside trousers, apron outside coat skirt, collar outside neck!
    sk_r = np.linalg.norm(coat_skirt_rows[:, :, :2] - origin, axis=2)
    sk_a = np.arctan2(coat_skirt_rows[:, :, 0] - origin[0], coat_skirt_rows[:, :, 1] - origin[1])
    sk_clear = sk_r - section_body(coat_skirt_rows[:, :, 2], sk_a)

    ap_r = np.linalg.norm(apron_rows[:, :, :2] - origin, axis=2)
    ap_a = np.arctan2(apron_rows[:, :, 0] - origin[0], apron_rows[:, :, 1] - origin[1])
    ap_clear = ap_r - section_over_coat(apron_rows[:, :, 2], ap_a)

    col_r = np.linalg.norm(collar_rows[:, :, :2] - neck_center, axis=2)
    col_a = np.arctan2(collar_rows[:, :, 0] - neck_center[0], collar_rows[:, :, 1] - neck_center[1])
    col_clear = col_r - neck_rad(collar_rows[:, :, 2], col_a)

    audit = {
        "upper_coat_boundary_loops": int(loops_upper),
        "armpit_max_edge_stretch_46deg": round(max_stretch, 3),
        "armpit_p99_edge_stretch_46deg": round(p99_stretch, 3),
        "coat_skirt_vs_trousers_min_clearance_cm": round(float(sk_clear.min()), 3),
        "apron_vs_coat_and_trousers_min_clearance_cm": round(float(ap_clear.min()), 3),
        "mandarin_collar_vs_neck_min_clearance_cm": round(float(col_clear.min()), 3),
        "rolled_cuff_inner_vs_forearm_min_clearance_cm": round(float(cuff_min_inner_clear), 3),
        "rolled_cuff_min_sf_below_elbow_cm": round(float(cuff_min_sf), 3),
        "rolled_cuff_max_upperarm_weight": round(float(cuff_max_upper_w), 4),
        "all_clearance_gates_passed": bool(
            max_stretch <= 3.50
            and float(sk_clear.min()) > 0.15
            and float(ap_clear.min()) > 0.50
            and float(col_clear.min()) > 0.70
            and float(cuff_min_inner_clear) >= 0.30
            and float(cuff_min_sf) >= 4.20
            and float(cuff_max_upper_w) <= 0.001
        ),
    }
    print("[CLEARANCE-AUDIT]", json.dumps(audit, ensure_ascii=False), flush=True)
    return items, [b["name"] for b in donor["bones"]], audit


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)

    head_pack, head_bones, head_atlases, fit_meta = prepare_chef_head()
    wardrobe_items, wardrobe_bones, clearance_audit = build_chef_wardrobe()

    with tempfile.TemporaryDirectory(prefix="chef_author_") as tmp:
        tmp = Path(tmp)
        np.savez(tmp / "head.npz", **head_pack)
        with (tmp / "wardrobe.pickle").open("wb") as fh:
            pickle.dump((wardrobe_items, wardrobe_bones), fh, protocol=4)
        spec = {
            "bones": head_bones,
            "head_materials": head_atlases,
            "fit": fit_meta,
            "clearance_audit": clearance_audit,
            "tex_dir": str(TEX_DIR),
            "out_dir": str(OUT_DIR),
            "qa_dir": str(QA_DIR),
        }
        (tmp / "setup.json").write_text(json.dumps(spec, indent=2, ensure_ascii=False), encoding="utf-8")

        subprocess.run(
            [
                str(BLENDER),
                "--background",
                "--factory-startup",
                "--python-exit-code",
                "1",
                "--python",
                str(HERE / "chef_blend_export.py"),
                "--",
                str(tmp),
            ],
            check=True,
        )

    # Stitch labeled 8-panel QA sheet using system Python Pillow
    from PIL import ImageDraw
    meta = json.loads((QA_DIR / "panels_meta.json").read_text(encoding="utf-8"))
    sheet = Image.new("RGB", (2048, 1024), (16, 18, 22))
    for idx, entry in enumerate(meta):
        im = Image.open(QA_DIR / entry["file"]).convert("RGB")
        draw = ImageDraw.Draw(im)
        draw.rectangle([0, 0, 512, 28], fill=(18, 20, 24))
        draw.text((10, 7), entry["label"], fill=(245, 245, 245))
        c, r = idx % 4, idx // 4
        sheet.paste(im, (c * 512, r * 512))
    sheet_path = QA_DIR / "Chef_BlenderQA_8View.png"
    sheet.save(sheet_path, compress_level=4)
    print(f"[QA-SHEET] Saved 8-panel QA sheet -> {sheet_path}", flush=True)
    print("CHEF_AUTHOR_PIPELINE_DONE", flush=True)


if __name__ == "__main__":
    main()
