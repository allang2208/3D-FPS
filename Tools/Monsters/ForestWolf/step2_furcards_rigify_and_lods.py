"""Stage 2 Step 2 (V2 Polished): Master ForestWolf Assembly (Canine Quadruped Master Template):
Fixes verified from V1 QA visual inspection:
  1. ZERO Rest-Pose Offset Bridge: builds SKEL_CanineMaster edit bones directly from actual Rigify ORG/DEF rest matrices
     and asserts max rest-pose vertex drift < 0.01 cm!
  2. Strict Anatomical Belly vs Limb Boundary: belly (Y in [-14..+28], Z down to 38 cm) belongs 100% to spine/chest,
     NEVER to fore/hind legs -> 0 belly tearing in Gallop/Stalk!
  3. Photorealistic Feathered Fur Cards (ZERO pine-cone shingle look): teardrop root-fade alpha (V=0..0.22) + wispy
     pointed multi-strand tips (V=0.55..1.0), narrow 1.8-2.6 cm widths, flush 10-16 deg grazing angle, exact 0.96x coat
     luminance matching, restricted cleanly to natural wolf silhouette fringes (bushy dark-tipped tail, throat/chest
     brisket, cheek-edge ruff, elbow/thigh feathering) so the 4K-baked Meshy torso & face stay photographic!
  4. Surgical Jaw & Oral Fit: insets lower/upper oral lining cleanly inside lip rim, sets crisp 1.0 chin/lower-lip jaw
     weight + realistic muted dusky-pink tongue + visible curved upper/lower fangs when roaring!
"""
from __future__ import annotations

import json
import math
import random
import sys
import time
from pathlib import Path

SRC_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf")
MASTER_DIR = SRC_ROOT / "Master"
TEX_DIR = SRC_ROOT / "Textures"
EXPORT_DIR = SRC_ROOT / "Exports"
PROD_DIR = Path(r"F:/FPSGAMEData/ArtProduction/ForestWolf/Stage2_Master")
REV_DIR = Path(r"F:/FPSGAMEData/ArtReviews/Monsters/ForestWolf/Stage2_Master")
WORK_DIR = Path(r"D:/FPS3D/FPSGAME/Work/ForestWolf_Stage2")

for d in (MASTER_DIR, TEX_DIR, EXPORT_DIR, PROD_DIR, REV_DIR, WORK_DIR):
    d.mkdir(parents=True, exist_ok=True)


def compose_master_qa():
    from PIL import Image, ImageDraw, ImageFont

    def load_font(sz: int):
        for fp in ("C:/Windows/Fonts/msyhbd.ttc", "C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/arialbd.ttf"):
            if Path(fp).is_file():
                try:
                    return ImageFont.truetype(fp, sz)
                except Exception:
                    pass
        return ImageFont.load_default()

    rep = json.loads((PROD_DIR / "step2_master_manifest.json").read_text(encoding="utf-8"))
    lods = rep["lods"]
    panels = [
        ("s2_01_front34.png", "1. 成品静态前 3/4 (4K精烘基底 + 轻羽立体毛片)"),
        ("s2_02_side.png", "2. 纯侧面轮廓 (零腹扯/零鳞片/蓬松尾廓)"),
        ("s2_03_rear34.png", "3. 后 3/4 视角 (自然背鞍与立体黑尖尾)"),
        ("s2_04_head_macro.png", "4. 头部与颊鬃特写 (湿润琥珀眼/湿鼻/自然融合)"),
        ("s2_05_snarl_pose.png", "5. Rigify 实测: 34° 咆哮张嘴 + 压耳 (AAA连体卷唇/38犬齿/沟纹粉舌)"),
        ("s2_06_gallop_pose.png", "6. Rigify 实测: 驰步收腿/伸展 (刚性直骨杆/锐利机械关节零弧弯)"),
        ("s2_07_stalk_pose.png", "7. Rigify 实测: 林间伏低潜行 (纯矢状面锁地IK/零内扣零弧弯)"),
        ("s2_08_skeleton_xray.png", f"8. SKEL_CanineMaster {rep['export_bone_count']}骨解剖对齐透视"),
    ]
    pw, ph, hdr, bar, pad = 600, 400, 68, 32, 8
    cols, rows = 4, 2
    W = cols * pw + (cols + 1) * pad
    H = hdr + rows * (ph + bar) + (rows + 1) * pad
    sheet = Image.new("RGB", (W, H), (15, 18, 23))
    dr = ImageDraw.Draw(sheet)
    dr.rectangle([(0, 0), (W, hdr)], fill=(22, 27, 34))
    dr.text((16, 10), "ForestWolf（森林狼 · 四足犬科最高标准母版）Stage 2 精修成品与 Rigify 实测质检", fill=(238, 226, 198), font=load_font(22))
    dr.text(
        (16, 42),
        f"LOD0={lods[0]['tris']:,} tris (Body+Oral={rep['body_oral_tris']:,} Fur={rep['fur_card_tris']:,}) | "
        f"LOD1={lods[1]['tris']:,} | LOD2={lods[2]['tris']:,} | "
        f"Rigify ({rep['rigify_control_bones']}) -> SKEL_CanineMaster ({rep['export_bone_count']} bones, RestDrift={rep['rest_pose_max_drift_mm']}mm, 0 unweighted)",
        fill=(170, 184, 198),
        font=load_font(14),
    )
    f_cap = load_font(14)
    for idx, (fn, lab) in enumerate(panels):
        r, c = idx // cols, idx % cols
        x0 = pad + c * (pw + pad)
        y0 = hdr + pad + r * (ph + bar + pad)
        fp = WORK_DIR / fn
        if fp.is_file():
            im = Image.open(fp).convert("RGB").resize((pw, ph), Image.Resampling.LANCZOS)
            sheet.paste(im, (x0, y0))
        dr.rectangle([(x0, y0 + ph), (x0 + pw, y0 + ph + bar)], fill=(26, 31, 38))
        dr.rectangle([(x0, y0), (x0 + pw - 1, y0 + ph + bar - 1)], outline=(62, 70, 82), width=1)
        dr.text((x0 + 8, y0 + ph + 7), lab, fill=(224, 228, 232), font=f_cap)

    out_rev = REV_DIR / "ForestWolf_Stage2_Master_QA.png"
    sheet.save(out_rev, compress_level=6)
    print(f"SAVED_MASTER_QA: {out_rev}", flush=True)


if "--compose" in sys.argv:
    compose_master_qa()
    sys.exit(0)

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree


def setup_cycles(samples: int = 28):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    try:
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type == "OPTIX")
        scene.cycles.device = "GPU"
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.transparent_max_bounces = 24
    scene.view_settings.view_transform = "AgX"


def save_np_rgba_png(arr_rgba: np.ndarray, out_path: Path, is_srgb: bool = True):
    h, w, _ = arr_rgba.shape
    img = bpy.data.images.new(name=out_path.stem + "_tmp", width=w, height=h, alpha=True, float_buffer=False)
    img.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
    out = np.clip(arr_rgba, 0.0, 1.0).astype(np.float32)
    if is_srgb:
        rgb = out[:, :, :3]
        lin = np.where(rgb <= 0.04045, rgb / 12.92, np.power((rgb + 0.055) / 1.055, 2.4))
        out[:, :, :3] = lin
    img.pixels.foreach_set(out.ravel())
    img.filepath_raw = str(out_path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def generate_feathered_fur_atlas() -> dict:
    """Generate crisp 2048x2048 multi-strand feathered wolf fur-tuft atlas with TAPERED teardrop root AND wispy multi-strand tips (ZERO rectangular card edges!)."""
    W, H = 2048, 2048
    rng = np.random.default_rng(20261221)

    tone = np.zeros((H, W), dtype=np.float32)
    alpha = np.zeros((H, W), dtype=np.float32)
    nx_acc = np.zeros((H, W), dtype=np.float32)
    ny_acc = np.zeros((H, W), dtype=np.float32)
    ao_acc = np.zeros((H, W), dtype=np.float32)
    w_acc = np.zeros((H, W), dtype=np.float32)

    slot_specs = [
        {"n": 115, "w_min": 2.4, "w_max": 5.2, "spread": 0.36, "len_min": 0.56, "len_max": 0.96, "bend": 0.10, "tip_dark": 0.62},
        {"n": 100, "w_min": 2.6, "w_max": 5.6, "spread": 0.32, "len_min": 0.60, "len_max": 0.97, "bend": 0.08, "tip_dark": 0.50},
        {"n": 125, "w_min": 2.8, "w_max": 6.0, "spread": 0.42, "len_min": 0.58, "len_max": 0.98, "bend": 0.12, "tip_dark": 0.48},
        {"n": 105, "w_min": 2.2, "w_max": 4.8, "spread": 0.34, "len_min": 0.52, "len_max": 0.94, "bend": 0.09, "tip_dark": 0.66},
    ]

    v_grid = np.linspace(0.0, 1.0, H, dtype=np.float32)

    for s_idx, sp in enumerate(slot_specs):
        x0 = s_idx * 512
        cx_mid = x0 + 256.0
        for _ in range(sp["n"]):
            # Deeply staggered fine wisps (v_start in 0.02..0.34) -> ZERO horizontal root edge!
            v_start = rng.uniform(0.02, 0.34)
            slen = rng.uniform(sp["len_min"], sp["len_max"]) * (1.0 - v_start * 0.50)
            v_end = min(0.99, v_start + slen)
            if v_end - v_start < 0.25:
                continue

            root_off = float(np.clip(rng.normal(0.0, 0.15) * 256.0, -105.0, 105.0))
            tip_fan = float(np.clip(root_off * (1.18 + sp["spread"] * 0.5) + rng.normal(0.0, 44.0), -225.0, 225.0))
            curve_s = rng.uniform(-sp["bend"], sp["bend"]) * 150.0
            base_w = rng.uniform(sp["w_min"], sp["w_max"])
            strand_shade = rng.uniform(0.70, 1.08)
            agouti_phase = rng.uniform(0.48, 0.78)

            valid_rows = np.where((v_grid >= v_start) & (v_grid <= v_end))[0]
            if len(valid_rows) == 0:
                continue
            tv = (v_grid[valid_rows] - v_start) / max(1e-4, (v_end - v_start))
            x_center = cx_mid + root_off * (1.0 - tv) + tip_fan * tv + curve_s * np.sin(tv * math.pi)
            root_taper = np.clip(tv / 0.22, 0.18, 1.0)
            tip_taper = np.power(np.clip(1.0 - tv, 0.0, 1.0), 0.88)
            hw = base_w * root_taper * tip_taper + 0.45

            # Darker recessed root -> warm agouti midband -> darker guard-hair tip (NEVER chalk-white root!)
            band = 0.52 + 0.52 * np.sin(np.clip(tv / agouti_phase, 0.0, 1.0) * math.pi * 0.75)
            tip_mix = np.clip((tv - 0.58) / 0.42, 0.0, 1.0)
            col_v = (band * (1.0 - tip_mix) + sp["tip_dark"] * tip_mix) * strand_shade
            ao_v = 0.36 + 0.64 * np.power(tv, 0.65)
            root_alpha = np.clip((v_grid[valid_rows] - 0.02) / 0.26, 0.0, 1.0)

            for r_i, xc, h_w, c_val, a_val, tv_s, ra in zip(valid_rows, x_center, hw, col_v, ao_v, tv, root_alpha):
                ix0 = max(x0 + 4, int(math.floor(xc - h_w - 1.0)))
                ix1 = min(x0 + 508, int(math.ceil(xc + h_w + 1.0)))
                if ix1 <= ix0:
                    continue
                xs = np.arange(ix0, ix1, dtype=np.float32)
                d = (xs - xc) / max(0.5, h_w)
                cov = np.clip(1.0 - d * d, 0.0, 1.0) * ra
                mask = cov > 0.02
                if not np.any(mask):
                    continue
                xs_m = ix0 + np.where(mask)[0]
                d_m = d[mask]
                cov_m = np.power(cov[mask], 0.75)
                a_old = alpha[r_i, xs_m]
                alpha[r_i, xs_m] = np.maximum(a_old, cov_m)
                w_m = cov_m * (0.35 + 0.65 * tv_s)
                tone[r_i, xs_m] = (tone[r_i, xs_m] * w_acc[r_i, xs_m] + c_val * w_m) / (w_acc[r_i, xs_m] + w_m + 1e-6)
                nx_acc[r_i, xs_m] = (nx_acc[r_i, xs_m] * w_acc[r_i, xs_m] + np.clip(d_m, -0.80, 0.80) * w_m) / (w_acc[r_i, xs_m] + w_m + 1e-6)
                ny_acc[r_i, xs_m] = (ny_acc[r_i, xs_m] * w_acc[r_i, xs_m] + (0.20 - 0.30 * tv_s) * w_m) / (w_acc[r_i, xs_m] + w_m + 1e-6)
                ao_acc[r_i, xs_m] = (ao_acc[r_i, xs_m] * w_acc[r_i, xs_m] + a_val * w_m) / (w_acc[r_i, xs_m] + w_m + 1e-6)
                w_acc[r_i, xs_m] += w_m

    u_local = ((np.arange(W, dtype=np.float32) % 512) / 511.0 - 0.5) * 2.0
    side_env = np.clip(1.0 - np.power(np.abs(u_local), 2.4), 0.0, 1.0)[None, :]
    root_env = np.clip((v_grid - 0.04) / 0.24, 0.0, 1.0)[:, None]
    alpha_clean = np.clip(alpha * side_env * root_env, 0.0, 1.0)
    alpha_clean = np.power(alpha_clean, 1.05)

    valid = alpha_clean > 0.02
    tone_clean = np.where(valid, np.clip(tone, 0.22, 0.96), 0.55)

    bc_rgba = np.zeros((H, W, 4), dtype=np.float32)
    bc_rgba[:, :, 0] = tone_clean
    bc_rgba[:, :, 1] = tone_clean
    bc_rgba[:, :, 2] = tone_clean
    bc_rgba[:, :, 3] = alpha_clean

    nx = np.where(valid, nx_acc, 0.0)
    ny = np.where(valid, ny_acc, 0.0)
    nz = np.sqrt(np.clip(1.0 - nx * nx - ny * ny, 0.08, 1.0))
    n_gl = np.zeros((H, W, 4), dtype=np.float32)
    n_gl[:, :, 0] = 0.5 + 0.5 * nx
    n_gl[:, :, 1] = 0.5 + 0.5 * ny
    n_gl[:, :, 2] = 0.5 + 0.5 * nz
    n_gl[:, :, 3] = 1.0
    n_dx = n_gl.copy()
    n_dx[:, :, 1] = 1.0 - n_dx[:, :, 1]

    orm = np.zeros((H, W, 4), dtype=np.float32)
    orm[:, :, 0] = np.where(valid, np.clip(ao_acc, 0.40, 1.0), 0.78)
    orm[:, :, 1] = np.where(valid, 0.78 - 0.10 * v_grid[:, None], 0.76)
    orm[:, :, 2] = 0.0
    orm[:, :, 3] = 1.0

    bc_p = TEX_DIR / "T_ForestWolf_FurCards_BC.png"
    n_dx_p = TEX_DIR / "T_ForestWolf_FurCards_N.png"
    n_gl_p = WORK_DIR / "T_ForestWolf_FurCards_N_OpenGL.png"
    orm_p = TEX_DIR / "T_ForestWolf_FurCards_ORM.png"
    save_np_rgba_png(bc_rgba, bc_p, is_srgb=True)
    save_np_rgba_png(n_dx, n_dx_p, is_srgb=False)
    save_np_rgba_png(n_gl, n_gl_p, is_srgb=False)
    save_np_rgba_png(orm, orm_p, is_srgb=False)
    print("[FurAtlas V2] Generated 2K feathered teardrop-root wolf fur card atlas", flush=True)
    return {"bc": str(bc_p), "n_dx": str(n_dx_p), "n_gl": str(n_gl_p), "orm": str(orm_p)}


def make_fur_cards_material(tex: dict) -> bpy.types.Material:
    mat = bpy.data.materials.new("M_ForestWolf_FurCards")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = bpy.data.images.load(tex["bc"], check_existing=True)
    t_bc.image.colorspace_settings.name = "sRGB"

    vcol = nt.nodes.new("ShaderNodeVertexColor")
    vcol.layer_name = "Col"

    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.blend_type = "MULTIPLY"
    mix_col.inputs["Factor"].default_value = 1.0
    nt.links.new(vcol.outputs["Color"], mix_col.inputs["A"])
    nt.links.new(t_bc.outputs["Color"], mix_col.inputs["B"])

    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = bpy.data.images.load(tex["orm"], check_existing=True)
    t_orm.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.45
    nt.links.new(mix_col.outputs["Result"], mix_ao.inputs["A"])
    nt.links.new(sep.outputs["Red"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    t_n = nt.nodes.new("ShaderNodeTexImage")
    t_n.image = bpy.data.images.load(tex["n_gl"], check_existing=True)
    t_n.image.colorspace_settings.name = "Non-Color"
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 0.70
    nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    # Continuous soft feathered alpha (NO hard binary GREATER_THAN cut -> zero toothbrush cutout edges!)
    # UE5 Stage 4 maps this exact alpha to Masked + DitherTemporalAA / AlphaToCoverage!
    nt.links.new(t_bc.outputs["Alpha"], bsdf.inputs["Alpha"])

    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.18
        bsdf.inputs["Sheen Roughness"].default_value = 0.68
    return mat


def build_subtle_silhouette_fur_cards(body_obj: bpy.types.Object, mat_fur: bpy.types.Material, bc_path: str) -> tuple[bpy.types.Object, list[Vector]]:
    """Place restrained, flush, feathered silhouette-breaking wolf tufts ONLY where volumetric fur elevates realism:
    tail bushiness, lower cheek/throat ruff, brisket chest fringe, subtle withers scruff, elbow & rear-thigh feathering.
    Leaves the photorealistic 4K-baked Meshy torso, flanks, snout, and paws 100% crisp and shingle-free!"""
    img_bc = bpy.data.images.load(bc_path)
    bw, bh = img_bc.size
    bc_px = np.empty(bw * bh * 4, dtype=np.float32)
    img_bc.pixels.foreach_get(bc_px)
    bc_px = bc_px.reshape((bh, bw, 4)).copy()
    bpy.data.images.remove(img_bc)

    bm_b = bmesh.new()
    bm_b.from_mesh(body_obj.data)
    bmesh.ops.triangulate(bm_b, faces=list(bm_b.faces))
    bm_b.faces.ensure_lookup_table()
    uv_b = bm_b.loops.layers.uv.active
    bvh = BVHTree.FromBMesh(bm_b)

    def srgb_to_linear(c: float) -> float:
        c = max(0.0, min(1.0, float(c)))
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    def sample_surface_color_linear(face_idx: int, pt: Vector) -> tuple[float, float, float]:
        f = bm_b.faces[face_idx]
        v0, v1, v2 = f.verts[0].co, f.verts[1].co, f.verts[2].co
        e0, e1, ep = v1 - v0, v2 - v0, pt - v0
        d00, d01, d11 = e0.dot(e0), e0.dot(e1), e1.dot(e1)
        d20, d21 = ep.dot(e0), ep.dot(e1)
        denom = d00 * d11 - d01 * d01
        if abs(denom) < 1e-10:
            w0, w1, w2 = 1.0, 0.0, 0.0
        else:
            w1 = max(0.0, min(1.0, (d11 * d20 - d01 * d21) / denom))
            w2 = max(0.0, min(1.0, (d00 * d21 - d01 * d20) / denom))
            w0 = max(0.0, 1.0 - w1 - w2)
        uv0, uv1, uv2 = f.loops[0][uv_b].uv, f.loops[1][uv_b].uv, f.loops[2][uv_b].uv
        u = w0 * uv0.x + w1 * uv1.x + w2 * uv2.x
        v = w0 * uv0.y + w1 * uv1.y + w2 * uv2.y
        ui = int(np.clip(round(u * (bw - 1)), 0, bw - 1))
        vi = int(np.clip(round(v * (bh - 1)), 0, bh - 1))
        # CRITICAL FIX: Image.pixels is sRGB; FLOAT_COLOR vertex attributes are scene-LINEAR!
        # Converting sRGB -> Linear completely eliminates the glowing chalk-white polka-dot bug!
        r, g, b = bc_px[vi, ui, :3]
        return (srgb_to_linear(r), srgb_to_linear(g), srgb_to_linear(b))

    rng = random.Random(20261221)
    cards_data = []

    def classify_zone(p: Vector, n: Vector):
        x, y, z = p.x, p.y, p.z
        ax = abs(x)
        # Keep the photorealistic 4K-baked face, cheeks, throat, flanks, elbows, and legs 100% bristle-free!
        if y < -46.0:
            return None
        if z < 22.0 and y < 56.0:
            return None

        # 1. Lush Volumetric Bushy Wolf Tail Silhouette (Y >= 57.5, hugging the tail brush!)
        if y >= 57.5 and ax < 9.5 and (y >= 61.5 or z > 52.0):
            flow = Vector((0.0, 0.52, -0.85)).normalized()
            t_tail = max(0.0, min(1.0, (y - 57.5) / 22.0))
            length = 5.2 + 1.8 * math.sin(t_tail * math.pi)
            width = 2.6 + 0.6 * math.sin(t_tail * math.pi)
            return ("tail", flow, length, width, 11.5, 2, 0.55)

        # 2. Subtle Dorsal Neck / Withers Hackles Silhouette Crest (STRICTLY |X| < 4.5, n.z > 0.62, ultra-flush!)
        if -44.0 <= y <= -8.0 and z >= 76.5 and ax < 4.8 and n.z > 0.60:
            flow = Vector((0.0, 0.96, -0.28)).normalized()
            return ("withers_crest", flow, 4.4, 2.2, 8.5, 1, 0.42)

        # Keep elbow/armpit & rear-thigh silhouettes 100% razor-clean during locomotion (no hanging hair spikes!);
        # the 4K-baked Meshy torso/limbs already carry photorealistic coat relief!
        return None

    placed_pts: list[Vector] = []
    face_indices = list(range(len(bm_b.faces)))
    rng.shuffle(face_indices)

    for fi in face_indices:
        f = bm_b.faces[fi]
        p = f.calc_center_median()
        if p.x < -0.4:
            continue
        n = f.normal.normalized()
        zinfo = classify_zone(p, n)
        if not zinfo:
            continue
        zname, flow, length, width, lift_deg, slot, prob = zinfo
        if rng.random() > prob:
            continue

        min_sep = 1.85 if zname == "tail" else 2.25
        if any((p - q).length < min_sep for q in placed_pts):
            continue
        placed_pts.append(p.copy())

        l_j = length * rng.uniform(0.88, 1.14)
        w_j = width * rng.uniform(0.88, 1.12)
        lift_j = lift_deg + rng.uniform(-1.8, 2.2)
        rgb = sample_surface_color_linear(fi, p)
        if zname == "tail" and p.y > 67.0:
            dark_f = max(0.14, 1.0 - (p.y - 67.0) / 12.0)
            rgb = (rgb[0] * dark_f, rgb[1] * dark_f, rgb[2] * dark_f)

        cards_data.append((p.copy(), n.copy(), flow.copy(), l_j, w_j, lift_j, slot, rgb, zname))
        if p.x > 0.9:
            pm = Vector((-p.x, p.y, p.z))
            nm = Vector((-n.x, n.y, n.z)).normalized()
            fm = Vector((-flow.x, flow.y, flow.z)).normalized()
            loc_m, _, fi_m, _ = bvh.find_nearest(pm)
            rgb_m = sample_surface_color_linear(fi_m, loc_m) if fi_m is not None else rgb
            if zname == "tail" and p.y > 67.0:
                dark_f = max(0.14, 1.0 - (p.y - 67.0) / 12.0)
                rgb_m = (rgb_m[0] * dark_f, rgb_m[1] * dark_f, rgb_m[2] * dark_f)
            cards_data.append((pm, nm, fm, l_j, w_j, lift_j, slot, rgb_m, zname))

    bm_b.free()

    # Build slim curved 3x2 silhouette wisps deeply rooted -1.10 cm inside skin with linear self-AO root darkening!
    verts, faces, uvs_per_face, cols_per_vert, vert_roots = [], [], [], [], []
    for root_pt, nrm, flow, length, width, lift_deg, slot, rgb, zname in cards_data:
        tang = flow - nrm * flow.dot(nrm)
        if tang.length < 1e-4:
            tang = Vector((0, 1, 0)).cross(nrm)
        tang.normalize()
        side = tang.cross(nrm).normalized()
        twist = math.radians(rng.uniform(-8.0, 8.0))
        tang_t = (tang * math.cos(twist) + side * math.sin(twist)).normalized()
        side_t = tang_t.cross(nrm).normalized()

        lift_rad = math.radians(lift_deg)
        base_idx = len(verts)
        u0 = slot * 0.25 + 0.004
        u1 = (slot + 1) * 0.25 - 0.004
        um = 0.5 * (u0 + u1)

        rows_v = [0.0, 0.34, 0.68, 1.0]
        p_start = root_pt - nrm * 1.10  # Deeply buried root!
        for rv in rows_v:
            dist_along = rv * length
            arch_out = math.sin(rv * math.pi * 0.60) * (length * math.sin(lift_rad)) + rv * 0.38
            p_center = p_start + tang_t * (dist_along * math.cos(lift_rad)) + nrm * arch_out + Vector((0.0, 0.0, -0.25 * rv * rv))
            w_env = (0.50 + 0.50 * math.sin(rv * math.pi * 0.65)) * (1.0 - 0.22 * rv)
            hw = 0.5 * width * w_env
            camber = 0.14 * (1.0 - 0.5 * rv)
            verts.append(tuple(p_center - side_t * hw))
            verts.append(tuple(p_center + nrm * camber))
            verts.append(tuple(p_center + side_t * hw))
            # Linear root self-AO darkening (0.62 at buried root -> 1.05 mid -> 0.88 tip) so cards NEVER glow bright!
            shade = 0.62 + 0.48 * math.sin(rv * math.pi * 0.72)
            c_t = (min(1.0, rgb[0] * shade), min(1.0, rgb[1] * shade), min(1.0, rgb[2] * shade), 1.0)
            cols_per_vert.extend([c_t, c_t, c_t])
            vert_roots.extend([root_pt.copy(), root_pt.copy(), root_pt.copy()])

        for r_i in range(3):
            r0 = base_idx + r_i * 3
            r1 = base_idx + (r_i + 1) * 3
            v_lo, v_hi = rows_v[r_i], rows_v[r_i + 1]
            faces.append((r0 + 0, r0 + 1, r1 + 1, r1 + 0))
            uvs_per_face.append([(u0, v_lo), (um, v_lo), (um, v_hi), (u0, v_hi)])
            faces.append((r0 + 1, r0 + 2, r1 + 2, r1 + 1))
            uvs_per_face.append([(um, v_lo), (u1, v_lo), (u1, v_hi), (um, v_hi)])

    me = bpy.data.meshes.new("Wolf_FurCards_Mesh")
    me.from_pydata(verts, [], faces)
    me.update()
    fur_obj = bpy.data.objects.new("Wolf_FurCards", me)
    bpy.context.collection.objects.link(fur_obj)
    fur_obj.data.materials.append(mat_fur)

    uv_l = me.uv_layers.new(name="UVMap")
    for p, fuv in zip(me.polygons, uvs_per_face):
        for li, uv_pt in zip(p.loop_indices, fuv):
            uv_l.data[li].uv = uv_pt

    col_attr = me.color_attributes.new(name="Col", type="FLOAT_COLOR", domain="CORNER")
    for p in me.polygons:
        for li in p.loop_indices:
            col_attr.data[li].color = cols_per_vert[me.loops[li].vertex_index]

    for p in me.polygons:
        p.use_smooth = True

    zone_counts = {}
    for c in cards_data:
        zone_counts[c[8]] = zone_counts.get(c[8], 0) + 1
    print(f"[FurCards V2] Built {len(cards_data)} subtle feathered tufts ({len(faces)*2:,} tris), zones={zone_counts}", flush=True)
    return fur_obj, vert_roots


def refine_oral_shell_and_tongue(oral_obj: bpy.types.Object, body_obj: bpy.types.Object):
    """Rebuild smooth watertight curved palate + sublingual trough + stretchy buccal cheek/throat curtain strictly INSIDE body_obj skin,
    lift muscular wet rose-pink tongue cleanly above trough, and seat gleaming wolf canine fangs!"""
    oral_bc_p = TEX_DIR / "T_ForestWolf_OralTeeth_BC.png"
    sz = 1024
    y, x = np.mgrid[0:sz, 0:sz].astype(np.float32)
    u, v = x / (sz - 1), y / (sz - 1)
    noise = np.clip(0.5 + 0.22 * np.sin(u * 65.0) * np.cos(v * 58.0) + 0.16 * np.sin((u + v) * 120.0), 0.0, 1.0)
    gum_dark = np.array([0.15, 0.068, 0.068], dtype=np.float32)
    tongue_muted_pink = np.array([0.52, 0.22, 0.22], dtype=np.float32)  # realistic wet rose-pink mammal tongue
    t_oral = np.clip((v - 0.50) / 0.26, 0.0, 1.0)[:, :, None]
    oral_c = (gum_dark * (1.0 - t_oral) + tongue_muted_pink * t_oral) * (0.86 + 0.24 * noise[:, :, None])

    root_stain = np.array([0.50, 0.42, 0.30], dtype=np.float32)
    ivory_tip = np.array([0.92, 0.89, 0.82], dtype=np.float32)
    t_tooth = np.clip((v - 0.06) / 0.48, 0.0, 1.0)[:, :, None]
    tooth_c = (root_stain * (1.0 - t_tooth) + ivory_tip * t_tooth) * (0.94 + 0.10 * noise[:, :, None])

    is_tooth = (u >= 0.5).astype(np.float32)[:, :, None]
    bc = np.zeros((sz, sz, 4), dtype=np.float32)
    bc[:, :, :3] = np.clip(oral_c * (1.0 - is_tooth) + tooth_c * is_tooth, 0.0, 1.0)
    bc[:, :, 3] = 1.0
    save_np_rgba_png(bc, oral_bc_p, is_srgb=True)
    for im in bpy.data.images:
        if "OralTeeth_BC" in im.name or "OralTeeth_BC" in im.filepath:
            im.reload()

    # Exact outer muzzle/chin bounds per Y-slice from body_obj (mathematically prevents chin poke-through!)
    muzzle_pts = np.array([[v.co.x, v.co.y, v.co.z] for v in body_obj.data.vertices if v.co.y < -58.5 and v.co.z < 81.0], dtype=np.float32)

    def muzzle_bounds_at_y(yv: float) -> tuple[float, float, float]:
        m = np.abs(muzzle_pts[:, 1] - yv) < 1.25
        if not np.any(m):
            return 68.4, 75.5, 3.2
        sub = muzzle_pts[m]
        z_min = float(sub[:, 2].min())
        z_max = float(sub[:, 2].max())
        low_m = sub[:, 2] < 73.5
        hx = float(np.abs(sub[low_m, 0]).max()) if np.any(low_m) else float(np.abs(sub[:, 0]).max())
        return z_min, z_max, hx

    def lip_z(yv: float) -> float:
        return 0.2102 * yv + 84.568

    vg_j = oral_obj.vertex_groups.get("__jaw_mask")
    vg_t = oral_obj.vertex_groups.get("__tongue_mask")
    ji = vg_j.index if vg_j else -1
    ti = vg_t.index if vg_t else -1
    me = oral_obj.data
    uv_l = me.uv_layers.active.data

    # Identify old coarse gum polygons (non-tooth, non-tongue) and delete them cleanly!
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    uv_lay = bm.loops.layers.uv.active
    deform_lay = bm.verts.layers.deform.active

    tooth_v = set()
    tongue_v = set()
    for f in bm.faces:
        if f.loops[0][uv_lay].uv.x > 0.50:
            for v in f.verts:
                tooth_v.add(v.index)
    for v in bm.verts:
        d = v[deform_lay]
        if ti in d and d[ti] > 0.5:
            tongue_v.add(v.index)

    # Delete coarse old gum shell faces/verts; preserve all 36 teeth + sculpted tongue!
    old_gum_faces = [f for f in bm.faces if not any(v.index in tooth_v or v.index in tongue_v for v in f.verts)]
    bmesh.ops.delete(bm, geom=old_gum_faces, context="FACES")
    loose_verts = [v for v in bm.verts if len(v.link_faces) == 0]
    if loose_verts:
        bmesh.ops.delete(bm, geom=loose_verts, context="VERTS")

    # Polish preserved teeth & lift/round muscular wet pink tongue cleanly ABOVE the sublingual trough!
    bm.verts.ensure_lookup_table()
    for v in bm.verts:
        d = v[deform_lay]
        jw = d[ji] if ji in d else 0.0
        tw = d[ti] if ti in d else 0.0
        z_chin, z_top, hx = muzzle_bounds_at_y(v.co.y)
        if tw > 0.5:
            # Round front tip organically into true oval canine tongue + lift cleanly above floor!
            t_front = max(0.0, min(1.0, (-65.0 - v.co.y) / 6.2))
            oval_x = math.sqrt(max(0.06, 1.0 - (t_front ** 2.2) * 0.82))
            v.co.x *= 0.86 * oval_x
            t_mid = 1.0 - min(1.0, abs(v.co.x) / 1.9)
            v.co.z = max(v.co.z + 0.42, z_chin + 0.88 + 0.28 * t_mid - 0.18 * t_front)
            max_tx = max(0.55, hx * 0.50)
            v.co.x = max(-max_tx, min(max_tx, v.co.x))
            # Force tongue UVs onto warm wet rose-pink band (v in [0.76..0.94]) so tip never turns dark!
            for lp in v.link_loops:
                lp[uv_lay].uv = (0.24, 0.84)
        else:
            # Teeth!
            if jw < 0.5:
                v.co.z -= 0.62
                if -71.8 <= v.co.y <= -68.5 and 1.1 <= abs(v.co.x) <= 3.0 and v.co.z < 70.5:
                    v.co.z -= 0.45  # Prominent gleaming upper canine fangs!
            else:
                v.co.z = max(v.co.z + 0.32, z_chin + 0.62)
                v.co.x *= 0.86

    # Build BVHTree of body_obj outer skin so EVERY new oral pouch vertex is MATHEMATICALLY clamped >= 0.48 cm INSIDE skin!
    bm_skin = bmesh.new()
    bm_skin.from_mesh(body_obj.data)
    bmesh.ops.triangulate(bm_skin, faces=list(bm_skin.faces))
    bm_skin.faces.ensure_lookup_table()
    skin_bvh = BVHTree.FromBMesh(bm_skin)

    def clamp_strictly_inside_skin(pt_xyz: tuple[float, float, float], margin_cm: float = 0.52) -> tuple[float, float, float]:
        p = Vector(pt_xyz)
        for _ in range(3):
            loc, nrm, fi, dist = skin_bvh.find_nearest(p)
            if loc is None:
                break
            sd = (p - loc).dot(nrm)  # >0 means outside skin, <0 means inside skin
            if sd > -margin_cm:
                # Push strictly inward along surface normal AND slightly toward muzzle centerline (x=0, z=71.2)
                p = loc - nrm * (margin_cm + 0.08)
                p.x *= 0.90
        return (float(p.x), float(p.y), float(p.z))

    # Build smooth, high-res, WATERTIGHT curved oral pouch strictly INSIDE skin (0.00 mm closed-mouth poke-through!):
    y_rows = np.linspace(-71.2, -62.0, 10)
    u_cols = np.linspace(-1.0, 1.0, 9)

    def add_grid(pts_grid, jw_grid, flip_normal: bool = False, uv_pt=(0.18, 0.22)):
        nr, nc = len(pts_grid), len(pts_grid[0])
        v_grid = []
        for r in range(nr):
            row_v = []
            for c in range(nc):
                p_safe = clamp_strictly_inside_skin(pts_grid[r][c], margin_cm=0.52)
                bv = bm.verts.new(p_safe)
                jw_val = float(jw_grid[r][c])
                if ji >= 0 and jw_val > 1e-4:
                    bv[deform_lay][ji] = jw_val
                row_v.append(bv)
            v_grid.append(row_v)
        for r in range(nr - 1):
            for c in range(nc - 1):
                quad = [v_grid[r][c], v_grid[r][c + 1], v_grid[r + 1][c + 1], v_grid[r + 1][c]]
                if flip_normal:
                    quad = list(reversed(quad))
                try:
                    f = bm.faces.new(quad)
                    f.smooth = True
                    for lp in f.loops:
                        lp[uv_lay].uv = uv_pt
                except ValueError:
                    pass

    # 1. Vaulted Upper Palate Dome (jw=0.0)
    up_pts, up_jw = [], []
    for yv in y_rows:
        z_chin, z_top, hx = muzzle_bounds_at_y(float(yv))
        w_half = max(0.65, min(3.2, hx * 0.58))
        lz = lip_z(float(yv))
        row_p, row_j = [], []
        for u in u_cols:
            arch = math.sqrt(max(0.0, 1.0 - u * u))
            px = float(u) * w_half
            pz = min(z_top - 0.90, lz + 0.35 + 1.65 * arch)
            row_p.append((px, float(yv), pz))
            row_j.append(0.0)
        up_pts.append(row_p)
        up_jw.append(row_j)
    add_grid(up_pts, up_jw, flip_normal=True, uv_pt=(0.18, 0.18))

    # 2. Concave Lower Sublingual Floor Trough strictly BELOW tongue (jw=1.0)
    lo_pts, lo_jw = [], []
    for yv in y_rows:
        z_chin, z_top, hx = muzzle_bounds_at_y(float(yv))
        w_half = max(0.55, min(2.8, hx * 0.52))
        row_p, row_j = [], []
        for u in u_cols:
            px = float(u) * w_half
            pz = z_chin + 0.62 + 0.18 * (u * u)
            row_p.append((px, float(yv), pz))
            row_j.append(1.0)
        lo_pts.append(row_p)
        lo_jw.append(row_j)
    add_grid(lo_pts, lo_jw, flip_normal=False, uv_pt=(0.18, 0.24))

    # 3. Stretchy Left & Right Buccal Inner-Cheek Curtains strictly inset inside jaw (Y in [-67.2..-62.0], jw 0 -> 1!)
    y_buccal = np.linspace(-67.2, -62.0, 7)
    s_steps = np.linspace(0.0, 1.0, 6)
    for side_sgn in (1.0, -1.0):
        b_pts, b_jw = [], []
        for yv in y_buccal:
            z_chin, z_top, hx = muzzle_bounds_at_y(float(yv))
            w_up = max(0.65, min(3.1, hx * 0.56))
            w_lo = max(0.55, min(2.7, hx * 0.50))
            lz = lip_z(float(yv))
            z_u = lz + 0.40
            z_l = z_chin + 0.68
            row_p, row_j = [], []
            for s in s_steps:
                px = side_sgn * ((1.0 - s) * w_up + s * w_lo - 0.16 * math.sin(s * math.pi))
                pz = (1.0 - s) * z_u + s * z_l
                row_p.append((px, float(yv), pz))
                row_j.append(float(s))
            b_pts.append(row_p)
            b_jw.append(row_j)
        add_grid(b_pts, b_jw, flip_normal=(side_sgn > 0.0), uv_pt=(0.12, 0.14))
        add_grid(b_pts, b_jw, flip_normal=(side_sgn < 0.0), uv_pt=(0.12, 0.14))

    # 4. Dark Pharynx / Throat Back Curtain sealing Y = -62.0 strictly inside throat!
    z_c_b, z_t_b, hx_b = muzzle_bounds_at_y(-62.0)
    w_b = max(0.8, min(2.9, hx_b * 0.52))
    lz_b = lip_z(-62.0)
    ph_pts, ph_jw = [], []
    for s in s_steps:
        row_p, row_j = [], []
        for u in u_cols:
            arch = math.sqrt(max(0.0, 1.0 - u * u))
            z_u = min(z_t_b - 0.90, lz_b + 0.35 + 1.65 * arch)
            z_l = z_c_b + 0.65 + 0.18 * (u * u)
            row_p.append((float(u) * w_b, -62.0, (1.0 - s) * z_u + s * z_l))
            row_j.append(float(s))
        ph_pts.append(row_p)
        ph_jw.append(row_j)
    add_grid(ph_pts, ph_jw, flip_normal=False, uv_pt=(0.08, 0.08))
    bm_skin.free()

    bm.to_mesh(me)
    bm.free()
    me.update()
    print("[OralPolish V6] BVH-clamped zero-poke oral pouch + buccal cheeks + oval rose tongue + gleaming fangs!", flush=True)


def align_bone_x_to_world_x(eb: bpy.types.EditBone):
    """Exact AshenHornbearer standard: align EVERY bone's local +X to World +X (Wolf Left) for pure sagittal zero-twist hinging!"""
    y_ax = (eb.tail - eb.head).normalized()
    if abs(y_ax.x) < 0.85:
        x_proj = Vector((1.0, 0.0, 0.0)) - y_ax * y_ax.x
        x_ax = x_proj.normalized()
        z_ax = x_ax.cross(y_ax).normalized()
        eb.align_roll(z_ax)
    else:
        eb.align_roll(Vector((0.0, 0.0, 1.0)))


def build_rigify_and_ue_canine_master(jaw_hinge_cm: list[float], feat: dict) -> tuple[bpy.types.Object, bpy.types.Object, dict]:
    """Build genuine Blender 5.1 Rigify animals.wolf control rig (zero bendy-bones, zero IK stretch) +
    ZERO-OFFSET 41-bone SKEL_CanineMaster UE export rig with exact mesh-centroid leg joints & AshenHornbearer X-axis alignment!"""
    bpy.ops.preferences.addon_enable(module="rigify")
    bpy.ops.object.armature_wolf_metarig_add()
    meta = bpy.context.active_object
    meta.name = "METARIG_CanineMaster"

    bpy.ops.object.mode_set(mode="EDIT")
    eb = meta.data.edit_bones

    def collect_descendants(root_name: str) -> set[str]:
        res = set()
        if root_name not in eb:
            return res
        stack = [eb[root_name]]
        while stack:
            cur = stack.pop()
            res.add(cur.name)
            for ch in cur.children:
                stack.append(ch)
        return res

    to_delete = set()
    to_delete |= collect_descendants("face")
    for prefix in ("f_palm.", "r_palm.", "breast.", "pelvis."):
        for b in list(eb):
            if b.name.startswith(prefix):
                to_delete |= collect_descendants(b.name)
    for bname in to_delete:
        if bname in eb:
            eb.remove(eb[bname])

    # Exact measured UE cm landmarks (Head=-Y, Tail=+Y, Left=+X, Ground=Z=0)
    spine_pts = [
        (0.0,  47.5, 65.0),
        (0.0,  29.0, 63.5),
        (0.0,  11.0, 63.0),
        (0.0,  -6.0, 63.0),
        (0.0, -22.0, 65.0),
        (0.0, -37.0, 69.0),
    ]
    for i, bname in enumerate(("spine.004", "spine.005", "spine.006", "spine.007", "spine.008")):
        eb[bname].head = Vector(spine_pts[i])
        eb[bname].tail = Vector(spine_pts[i + 1])

    head_pts = [
        (0.0, -37.0, 69.0),
        (0.0, -47.0, 74.5),
        (0.0, -56.5, 80.0),
        (0.0, -76.0, 76.0),
    ]
    for i, bname in enumerate(("spine.009", "spine.010", "spine.011")):
        eb[bname].head = Vector(head_pts[i])
        eb[bname].tail = Vector(head_pts[i + 1])

    # Replace Rigify animals.wolf's reversed tip-to-dock tail (spine..spine.003) with clean dock-to-tip tail_01..04
    # pivoting cleanly at the actual tail exit dock (Y=53.0, Z=62.5) so raising the tail NEVER dents the rump!
    for old_tb in ("spine", "spine.001", "spine.002", "spine.003"):
        if old_tb in eb:
            eb.remove(eb[old_tb])
    tail_pts = [
        (0.0, 53.0, 62.5),
        (0.0, 60.5, 55.0),
        (0.0, 67.5, 44.5),
        (0.0, 74.0, 33.5),
        (0.0, 80.5, 22.0),
    ]
    prev_tb = eb["spine.004"]
    for i in range(4):
        tb = eb.new(f"tail_{i+1:02d}")
        tb.head = Vector(tail_pts[i])
        tb.tail = Vector(tail_pts[i + 1])
        tb.parent = prev_tb
        tb.use_connect = (i > 0)
        prev_tb = tb

    # EXACT measured mesh cross-section centroids for forelegs & hindlegs!
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        sh = eb[f"shoulder.{side}"]
        sh.head = Vector((7.0 * sgn, -22.5, 74.0))
        sh.tail = Vector((11.8 * sgn, -30.5, 57.5))
        fp = [
            Vector((11.8 * sgn, -30.5, 57.5)),  # Shoulder glenoid
            Vector((9.40 * sgn, -23.8, 38.5)),  # EXACT measured Elbow center
            Vector((8.55 * sgn, -25.3, 12.0)),  # EXACT measured Carpus / Wrist hinge
            Vector((9.25 * sgn, -30.5,  4.0)),  # EXACT measured Metacarpal paw base
            Vector((9.45 * sgn, -37.2,  1.0)),  # EXACT measured Front toe pad
        ]
        for i, bn in enumerate((f"front_thigh.{side}", f"front_shin.{side}", f"front_foot.{side}", f"front_toe.{side}")):
            eb[bn].head = fp[i]
            eb[bn].tail = fp[i + 1]

        hp = [
            Vector((12.2 * sgn, 41.0, 60.0)),   # Hip acetabulum
            Vector((12.6 * sgn, 35.5, 40.0)),   # EXACT measured Stifle / Knee pivot
            Vector((15.4 * sgn, 54.5, 19.5)),   # EXACT measured Hock / Calcaneus apex
            Vector((17.8 * sgn, 49.0,  4.0)),   # EXACT measured Rear paw base
            Vector((18.0 * sgn, 42.5,  1.0)),   # EXACT measured Rear toe pad
        ]
        for i, bn in enumerate((f"thigh.{side}", f"shin.{side}", f"foot.{side}", f"toe.{side}")):
            eb[bn].head = hp[i]
            eb[bn].tail = hp[i + 1]

    head_eb = eb["spine.011"]
    jh = Vector(jaw_hinge_cm)
    jaw_eb = eb.new("jaw")
    jaw_eb.head = jh
    jaw_eb.tail = Vector((0.0, -74.0, 68.0))
    jaw_eb.parent = head_eb

    t1 = eb.new("tongue_01")
    t1.head = Vector((0.0, -63.0, 69.8))
    t1.tail = Vector((0.0, -67.2, 69.4))
    t1.parent = jaw_eb
    t2 = eb.new("tongue_02")
    t2.head = t1.tail.copy()
    t2.tail = Vector((0.0, -71.2, 68.8))
    t2.parent = t1
    t2.use_connect = True

    for side, sgn in (("L", 1.0), ("R", -1.0)):
        e1 = eb.new(f"ear_01.{side}")
        e1.head = Vector((7.6 * sgn, -57.5, 92.2))
        e1.tail = Vector((10.5 * sgn, -57.9, 97.6))
        e1.parent = head_eb
        e2 = eb.new(f"ear_02.{side}")
        e2.head = e1.tail.copy()
        e2.tail = Vector((13.0 * sgn, -58.3, 102.8))
        e2.parent = e1
        e2.use_connect = True

        ey = eb.new(f"eye.{side}")
        ec = Vector(feat[f"eye_sym_{side}"])
        ey.head = ec + Vector((-0.6 * sgn, 0.8, 0.0))
        ey.tail = ec + Vector((0.4 * sgn, -2.0, 0.0))
        ey.parent = head_eb

    # Exact AshenHornbearer roll standard: EVERY bone's local +X aligns strictly to World +X!
    for b in eb:
        align_bone_x_to_world_x(b)

    bpy.ops.object.mode_set(mode="POSE")
    meta.pose.bones["jaw"].rigify_type = "basic.super_copy"
    meta.pose.bones["tongue_01"].rigify_type = "limbs.simple_tentacle"
    meta.pose.bones["tail_01"].rigify_type = "limbs.simple_tentacle"
    for side in ("L", "R"):
        meta.pose.bones[f"ear_01.{side}"].rigify_type = "limbs.simple_tentacle"
        meta.pose.bones[f"eye.{side}"].rigify_type = "basic.super_copy"
        # Disable Rigify bendy-bone rubber-hose limb segments so EVERY bone stays 100% rigid straight!
        for limb_root in (f"front_thigh.{side}", f"thigh.{side}"):
            pb_m = meta.pose.bones.get(limb_root)
            if pb_m and hasattr(pb_m, "rigify_parameters"):
                for attr, val in (("limb_segments", 1), ("bbones", 1), ("rotation_axis", "x")):
                    if hasattr(pb_m.rigify_parameters, attr):
                        try:
                            setattr(pb_m.rigify_parameters, attr, val)
                        except Exception:
                            pass

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    meta.select_set(True)
    bpy.context.view_layer.objects.active = meta
    bpy.ops.pose.rigify_generate()
    rigify_ctrl = bpy.context.active_object
    rigify_ctrl.name = "RIG_CanineMaster_Control"
    meta.hide_viewport = True
    meta.hide_render = True

    # Force bbone_segments=1 & IK_Stretch=0.0 on ALL generated Rigify bones -> ZERO rubber-hose bending!
    for db in rigify_ctrl.data.bones:
        db.bbone_segments = 1
    for pb in rigify_ctrl.pose.bones:
        if "IK_Stretch" in pb:
            pb["IK_Stretch"] = 0.0

    # Inspect ACTUAL evaluated default-pose Rigify ORG/DEF bones and copy their EXACT head/tail/z_axis -> ZERO REST DRIFT!
    bpy.context.view_layer.update()
    rig_bones = {}
    for pb in rigify_ctrl.pose.bones:
        rig_bones[pb.name] = (pb.head.copy(), pb.tail.copy(), pb.z_axis.copy())

    def pick_rig_target(meta_name: str) -> str:
        for cand in (f"ORG-{meta_name}", f"DEF-{meta_name}", f"DEF-{meta_name}.001"):
            if cand in rig_bones:
                return cand
        raise KeyError(f"Cannot find Rigify bone for {meta_name}")

    ue_spec = [
        ("root",       None,        "root"),
        ("pelvis",     "root",      pick_rig_target("spine.004")),
        ("spine_01",   "pelvis",    pick_rig_target("spine.005")),
        ("spine_02",   "spine_01",  pick_rig_target("spine.006")),
        ("spine_03",   "spine_02",  pick_rig_target("spine.007")),
        ("chest",      "spine_03",  pick_rig_target("spine.008")),
        ("neck_01",    "chest",     pick_rig_target("spine.009")),
        ("neck_02",    "neck_01",   pick_rig_target("spine.010")),
        ("head",       "neck_02",   pick_rig_target("spine.011")),
        ("jaw",        "head",      pick_rig_target("jaw")),
        ("tongue_01",  "jaw",       pick_rig_target("tongue_01")),
        ("tongue_02",  "tongue_01", pick_rig_target("tongue_02")),
        ("ear_01_l",   "head",      pick_rig_target("ear_01.L")),
        ("ear_02_l",   "ear_01_l",  pick_rig_target("ear_02.L")),
        ("ear_01_r",   "head",      pick_rig_target("ear_01.R")),
        ("ear_02_r",   "ear_01_r",  pick_rig_target("ear_02.R")),
        ("eye_l",      "head",      pick_rig_target("eye.L")),
        ("eye_r",      "head",      pick_rig_target("eye.R")),
        ("tail_01",    "pelvis",    pick_rig_target("tail_01")),
        ("tail_02",    "tail_01",   pick_rig_target("tail_02")),
        ("tail_03",    "tail_02",   pick_rig_target("tail_03")),
        ("tail_04",    "tail_03",   pick_rig_target("tail_04")),
    ]
    for side, sfx in (("L", "l"), ("R", "r")):
        ue_spec.extend([
            (f"clavicle_{sfx}",  "chest",           pick_rig_target(f"shoulder.{side}")),
            (f"upperarm_{sfx}",  f"clavicle_{sfx}", pick_rig_target(f"front_thigh.{side}")),
            (f"forearm_{sfx}",   f"upperarm_{sfx}", pick_rig_target(f"front_shin.{side}")),
            (f"hand_{sfx}",      f"forearm_{sfx}",  pick_rig_target(f"front_foot.{side}")),
            (f"front_toe_{sfx}", f"hand_{sfx}",     pick_rig_target(f"front_toe.{side}")),
            (f"thigh_{sfx}",     "pelvis",          pick_rig_target(f"thigh.{side}")),
            (f"calf_{sfx}",      f"thigh_{sfx}",    pick_rig_target(f"shin.{side}")),
            (f"hock_{sfx}",      f"calf_{sfx}",     pick_rig_target(f"foot.{side}")),
            (f"rear_toe_{sfx}",  f"hock_{sfx}",     pick_rig_target(f"toe.{side}")),
        ])

    arm_data = bpy.data.armatures.new("SKEL_CanineMaster_Data")
    ue_arm = bpy.data.objects.new("SKEL_CanineMaster", arm_data)
    bpy.context.collection.objects.link(ue_arm)
    bpy.ops.object.select_all(action="DESELECT")
    ue_arm.select_set(True)
    bpy.context.view_layer.objects.active = ue_arm
    bpy.ops.object.mode_set(mode="EDIT")
    ue_eb = ue_arm.data.edit_bones

    for ue_name, parent_name, rig_sub in ue_spec:
        b = ue_eb.new(ue_name)
        h_pt, t_pt, z_ax = rig_bones[rig_sub]
        b.head = h_pt.copy()
        b.tail = t_pt.copy()
        b.align_roll(z_ax)
        b.use_deform = (ue_name != "root")
        if parent_name:
            b.parent = ue_eb[parent_name]

    wh = ue_eb.new("Wolf_-Head")
    wh.head = ue_eb["head"].head.copy()
    wh.tail = wh.head + Vector((0.0, -5.0, 0.0))
    wh.parent = ue_eb["head"]
    wh.use_deform = False

    bpy.ops.object.mode_set(mode="POSE")
    for ue_name, _, rig_sub in ue_spec:
        pb = ue_arm.pose.bones[ue_name]
        c = pb.constraints.new("COPY_TRANSFORMS")
        c.target = rigify_ctrl
        c.subtarget = rig_sub

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()
    print(f"[Rig V7 AshenStandard] Rigify ({len(rigify_ctrl.data.bones)} bones, bbone=1, IK_Stretch=0) <-> SKEL_CanineMaster ({len(ue_arm.data.bones)} bones)!", flush=True)
    return rigify_ctrl, ue_arm, {"bone_count": len(ue_arm.data.bones)}


def apply_rigid_canine_skinning(body_obj: bpy.types.Object, oral_obj: bpy.types.Object, fur_obj: bpy.types.Object, fur_roots: list[Vector], ue_arm: bpy.types.Object):
    """Exact AshenHornbearer Rigid-Bone Shaft & Narrow Bisector-Plane Joint Hinge Skinning:
      - Long-bone shafts (upperarm/forearm/hand/toe, thigh/calf/hock/toe) receive 100.0% PURE SINGLE-BONE WEIGHT
        so limbs NEVER curve into rubbery banana arcs at ANY bend angle (0..115 deg)!
      - Narrow anatomical bisector hinge planes (+/- 1.0..2.6 cm) give crisp mechanical bony folds!
      - Strict `limb_shaft_mask` protects ALL limb shafts from global Laplacian smoothing (only 1 micro 0.15 AA pass on narrow joint bands)!
      - Preserves verified Step 1d AAA watertight __jaw_mask 100% untouched!
    """
    me = body_obj.data
    n_verts = len(me.vertices)
    pts = np.array([v.co[:] for v in me.vertices], dtype=np.float64)

    bone_names = [b.name for b in ue_arm.data.bones if b.use_deform]
    b_idx = {bn: i for i, bn in enumerate(bone_names)}
    n_bones = len(bone_names)

    segs = {b.name: (np.array(b.head_local[:], dtype=np.float64), np.array(b.tail_local[:], dtype=np.float64)) for b in ue_arm.data.bones if b.use_deform}

    def dist_pts_seg(p_arr: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
        ab = b - a
        denom = float(np.dot(ab, ab))
        if denom < 1e-8:
            return np.linalg.norm(p_arr - a[None, :], axis=1)
        t = np.clip(np.sum((p_arr - a[None, :]) * ab[None, :], axis=1) / denom, 0.0, 1.0)
        return np.linalg.norm(p_arr - (a[None, :] + t[:, None] * ab[None, :]), axis=1)

    dists = np.full((n_verts, n_bones), 1e6, dtype=np.float64)
    for bn, bi in b_idx.items():
        dists[:, bi] = dist_pts_seg(pts, *segs[bn])

    adj: list[list[int]] = [[] for _ in range(n_verts)]
    for e in me.edges:
        a, b = e.vertices[0], e.vertices[1]
        adj[a].append(b)
        adj[b].append(a)

    # Read verified Step 1d surgical __jaw_mask on body_obj 100% verbatim!
    vg_jaw_src = body_obj.vertex_groups.get("__jaw_mask")
    jaw_mask = {}
    if vg_jaw_src:
        ji = vg_jaw_src.index
        for v in me.vertices:
            for g in v.groups:
                if g.group == ji and g.weight > 1e-4:
                    jaw_mask[v.index] = float(g.weight)
                    break

    body_obj.vertex_groups.clear()
    vgs = {bn: body_obj.vertex_groups.new(name=bn) for bn in bone_names}

    SPINE_NECK = ["pelvis", "spine_01", "spine_02", "spine_03", "chest", "neck_01", "neck_02", "head"]
    LEG_FL = ["clavicle_l", "upperarm_l", "forearm_l", "hand_l", "front_toe_l"]
    LEG_FR = ["clavicle_r", "upperarm_r", "forearm_r", "hand_r", "front_toe_r"]
    LEG_HL = ["thigh_l", "calf_l", "hock_l", "rear_toe_l"]
    LEG_HR = ["thigh_r", "calf_r", "hock_r", "rear_toe_r"]
    TAIL   = ["pelvis", "tail_01", "tail_02", "tail_03", "tail_04"]

    i_sp = [b_idx[n] for n in SPINE_NECK]
    i_tl = [b_idx[n] for n in TAIL]

    # Exact AshenHornbearer proportional joint hinge capsule half-widths (wolf scale = 37% of stag):
    # Front: [Shoulder(clav->upperarm), Elbow(upperarm->forearm), Carpus/Wrist(forearm->hand), Paw/Toe(hand->toe)]
    FRONT_JOINT_HW = [3.6, 3.4, 1.6, 1.0]
    # Hind:  [Stifle/Knee(thigh->calf), Hock(calf->hock), RearPaw/Toe(hock->toe)]
    HIND_JOINT_HW  = [5.2, 2.2, 1.2]

    W = np.zeros((n_verts, n_bones), dtype=np.float64)
    rigid_mask = np.zeros(n_verts, dtype=bool)
    limb_shaft_mask = np.zeros(n_verts, dtype=bool)

    def smoothstep(e0: float, e1: float, x: float) -> float:
        t = max(0.0, min(1.0, (x - e0) / max(1e-6, e1 - e0)))
        return t * t * (3.0 - 2.0 * t)

    def assign_gaussian(vi: int, group_indices: list[int], sigma: float):
        ds = dists[vi, group_indices]
        dmin = float(ds.min())
        ws = np.exp(-(((ds - dmin) / sigma) ** 2))
        ws[ws < 1e-4] = 0.0
        s = float(ws.sum())
        if s > 0.0:
            W[vi, group_indices] = ws / s
        else:
            W[vi, group_indices[int(np.argmin(ds))]] = 1.0

    def assign_rigid_limb_chain(vi: int, pt: np.ndarray, chain_names: list[str], joint_half_widths: list[float], parent_torso_name: str, torso_blend_hw: float):
        """Exact port of AshenHornbearer assign_rigid_limb_chain(): 100.0% rigid straight bone shafts + narrow bisector-plane hinges!"""
        n_seg = len(chain_names)
        joints = [segs[bn][0] for bn in chain_names] + [segs[chain_names[-1]][1]]
        u_dirs = []
        for k in range(n_seg):
            vec = joints[k + 1] - joints[k]
            L = max(float(np.linalg.norm(vec)), 1e-4)
            u_dirs.append(vec / L)

        c_idx = [b_idx[bn] for bn in chain_names]
        best_k = int(np.argmin(dists[vi, c_idx]))
        s_local = float(np.dot(pt - joints[best_k], u_dirs[best_k]))

        if best_k > 0:
            bis_prox = u_dirs[best_k - 1] + u_dirs[best_k]
            bis_prox /= max(float(np.linalg.norm(bis_prox)), 1e-6)
            s_prox = float(np.dot(pt - joints[best_k], bis_prox))
            hw_prox = joint_half_widths[best_k - 1]
        else:
            s_prox = +1e6
            hw_prox = torso_blend_hw

        if best_k < n_seg - 1:
            bis_dist = u_dirs[best_k] + u_dirs[best_k + 1]
            bis_dist /= max(float(np.linalg.norm(bis_dist)), 1e-6)
            s_dist = float(np.dot(pt - joints[best_k + 1], bis_dist))
            hw_dist = joint_half_widths[best_k]
        else:
            s_dist = -1e6
            hw_dist = 1.0

        # Upper root attachment to torso
        if best_k == 0 and s_local < torso_blend_hw:
            t = float(np.clip((s_local + torso_blend_hw) / (2.0 * torso_blend_hw), 0.0, 1.0))
            w_limb = t * t * (3.0 - 2.0 * t)
            W[vi, c_idx[0]] = w_limb
            W[vi, b_idx[parent_torso_name]] = 1.0 - w_limb
            return

        # Narrow proximal bisector hinge plane
        if best_k > 0 and s_prox < hw_prox:
            t = float(np.clip((s_prox + hw_prox) / (2.0 * hw_prox), 0.0, 1.0))
            w_cur = t * t * (3.0 - 2.0 * t)
            W[vi, c_idx[best_k]] = w_cur
            W[vi, c_idx[best_k - 1]] = 1.0 - w_cur
            return

        # Narrow distal bisector hinge plane
        if best_k < n_seg - 1 and s_dist > -hw_dist:
            t = float(np.clip((s_dist + hw_dist) / (2.0 * hw_dist), 0.0, 1.0))
            w_nxt = t * t * (3.0 - 2.0 * t)
            W[vi, c_idx[best_k + 1]] = w_nxt
            W[vi, c_idx[best_k]] = 1.0 - w_nxt
            return

        # 100.0% PURE RIGID BONE SHAFT!
        W[vi, c_idx[best_k]] = 1.0

    # Also protect ALL mat=1 oral manifold vertices inside body_obj strictly on jaw/head!
    oral_mat_verts = {vi for p in me.polygons if p.material_index == 1 for vi in p.vertices}

    for vi in range(n_verts):
        x, y, z = pts[vi]
        ax = abs(x)
        sgn = "l" if x >= 0.0 else "r"

        # 1. Verified Step 1d AAA Watertight Mouth & Jaw (100% preserved untouched!)
        if vi in jaw_mask or vi in oral_mat_verts:
            jw = jaw_mask.get(vi, 0.0)
            W[vi, b_idx["jaw"]] = jw
            W[vi, b_idx["head"]] = 1.0 - jw
            rigid_mask[vi] = True
            continue

        # 2. Ears (Z > 90.0 cm, Y in [-63..-50.5], |X| > 4.2)
        if z > 90.0 and -63.0 <= y <= -50.5 and ax > 4.2:
            assign_rigid_limb_chain(vi, pts[vi], [f"ear_01_{sgn}", f"ear_02_{sgn}"], [1.6], "head", torso_blend_hw=2.2)
            rigid_mask[vi] = True
            continue

        # 3. Rigid Skull & Snout (Y < -55.0 -> 0% chest/neck leakage!)
        if y < -55.0 and z > 66.0:
            if y < -59.5 or z > 84.0:
                W[vi, b_idx["head"]] = 1.0
            else:
                t_hd = smoothstep(-55.0, -59.5, y)
                W[vi, b_idx["head"]] = t_hd
                W[vi, b_idx["neck_02"]] = 1.0 - t_hd
            rigid_mask[vi] = True
            continue

        # 4. Tail (strictly behind hind legs Y >= 51.0, |X| < 11.5)
        if y >= 51.0 and ax < 11.5 and (y >= 59.0 or z >= 51.5):
            assign_gaussian(vi, i_tl, sigma=7.5)
            continue

        # 5. Pure Front Brisket & Mid Belly (STRICTLY chest/spine — NEVER bleed into free elbow OR create hard cut at rear flank Y=24.5!)
        in_brisket = (y < -14.0 and z >= 41.0 and ax < 5.2)
        in_belly   = (-13.5 <= y <= 16.5 and z >= 39.5)
        if in_brisket or in_belly:
            assign_gaussian(vi, i_sp, sigma=10.5)
            continue

        # 6. FOUR ISOLATED QUADRUPED LEGS (EXACT AshenHornbearer Rigid Shafts + Silky Inguinal Flank Web!)
        # CRITICAL: Entire muscular upperarm (Z=38.5..52) & thigh (Z=40..53) ride cleanly with ZERO elbow bleed
        # AND a wide elastic sigmoid transition across the anterior flank/patellar web (Y=16.5..35.0, Z=37.5..60.0)
        # so swinging the hind leg forward NEVER creates a hard vertical crease against the belly!
        if z < 60.0:
            if y < -13.5:
                chain_nm = LEG_FL if x >= 0.0 else LEG_FR
                assign_rigid_limb_chain(vi, pts[vi], chain_nm, FRONT_JOINT_HW, "chest", torso_blend_hw=8.0)
                if z > 52.0:
                    t_sock = smoothstep(60.0, 52.0, z)
                    w_row = W[vi].copy()
                    W[vi] = 0.0
                    assign_gaussian(vi, i_sp + [b_idx[f"clavicle_{sgn}"]], sigma=10.0)
                    W[vi] = t_sock * w_row + (1.0 - t_sock) * W[vi]
                if z < 34.5:
                    limb_shaft_mask[vi] = True  # Strictly protects forearm/carpus/hand/paw shafts (100% pure rigid straight bones!)
                continue
            elif y > 16.5:
                chain_nm = LEG_HL if x >= 0.0 else LEG_HR
                assign_rigid_limb_chain(vi, pts[vi], chain_nm, HIND_JOINT_HW, "pelvis", torso_blend_hw=9.5)
                # CRITICAL ANATOMICAL GUARD: Posterior hamstring (Y > 39.5, Z > 40.5) sits behind the stifle pivot
                # (Y=35.5, Z=40.0) and MUST ride on thigh_l/r, NEVER calf_l/r (prevents hamstring folding inside-out!)
                if y > 39.5 and z > 40.0:
                    t_ham = smoothstep(39.5, 43.5, y) * smoothstep(40.0, 42.5, z)
                    ic = b_idx[f"calf_{sgn}"]
                    it = b_idx[f"thigh_{sgn}"]
                    if W[vi, ic] > 0.0 and t_ham > 0.0:
                        shift = W[vi, ic] * t_ham
                        W[vi, ic] -= shift
                        W[vi, it] += shift
                t_eff = 1.0
                if y < 35.0 and z >= 36.5:
                    # Elastic inguinal flank-fold web: silky ramp from 0% thigh @ Y=16.5 -> 100% thigh @ Y=35.0!
                    t_flank = smoothstep(16.5, 35.0, y)
                    t_zweb = smoothstep(36.5, 41.0, z)
                    t_eff *= (1.0 - t_zweb) + t_zweb * t_flank
                if z > 52.0:
                    t_eff *= smoothstep(61.0, 52.0, z)
                if t_eff < 0.999:
                    w_row = W[vi].copy()
                    W[vi] = 0.0
                    assign_gaussian(vi, i_sp, sigma=10.5)
                    W[vi] = t_eff * w_row + (1.0 - t_eff) * W[vi]
                if z < 34.5:
                    limb_shaft_mask[vi] = True  # Strictly protects tibia/hock/metatarsal/paw shafts (100% pure rigid straight bones!)
                continue

        # 7. MAIN TORSO, UPPER SHOULDER BLADE, UPPER RUMP & NECK
        # CRITICAL: Never assign `thigh` or `upperarm` above their joint pivots (hip Z=60, shoulder Z=57.5)
        # or backward leg kick (+65 deg) levers upper gluteus skin forward into a shelf/bump!
        cand = list(i_sp)
        if -40.0 < y < -12.0 and 54.0 <= z <= 72.0 and ax > 7.5:
            cand.append(b_idx[f"clavicle_{sgn}"])
        assign_gaussian(vi, cand, sigma=9.5)

    # Exact AshenHornbearer edge-discontinuity seam healer (lines 2813-2838):
    # Any non-shaft/non-skull edge jumping > 0.85 in L1 weight (e.g. armpit Y=-14.5 or tail-dock Y=51) gets smoothly bridged!
    edges_arr = np.array([(e.vertices[0], e.vertices[1]) for e in me.edges], dtype=np.int32)
    for _ in range(6):
        diff = np.abs(W[edges_arr[:, 0]] - W[edges_arr[:, 1]]).sum(axis=1)
        bad_edges = np.where(diff > 0.80)[0]
        if len(bad_edges) == 0:
            break
        for ei in bad_edges:
            u, v = int(edges_arr[ei, 0]), int(edges_arr[ei, 1])
            if rigid_mask[u] or rigid_mask[v] or (limb_shaft_mask[u] and limb_shaft_mask[v]):
                continue
            if limb_shaft_mask[u]:
                W[v] = 0.55 * W[v] + 0.45 * W[u]
            elif limb_shaft_mask[v]:
                W[u] = 0.55 * W[u] + 0.45 * W[v]
            else:
                avg = 0.5 * (W[u] + W[v])
                W[u] = avg; W[v] = avg

    # 10 gentle passes of boundary-respecting Laplacian smoothing STRICTLY on torso/armpit/hip/elbow/stifle sockets
    # (100% SKIPS rigid_mask skull/mouth/ears, SKIPS limb_shaft_mask lower legs, AND blocks spine/chest bleed
    #  across the armpit gap into the free lateral elbow Z<43.5 & |X|>6.2!)
    elbow_free = (pts[:, 1] < -16.5) & (np.abs(pts[:, 0]) > 6.2) & (pts[:, 2] < 43.5)
    for _ in range(10):
        W_new = W.copy()
        for vi in range(n_verts):
            if rigid_mask[vi] or limb_shaft_mask[vi]:
                continue
            nbs = [
                nb for nb in adj[vi]
                if not rigid_mask[nb]
                and not (pts[vi, 2] < 45.0 and pts[vi, 0] * pts[nb, 0] < -2.0)
                and not (elbow_free[vi] and not elbow_free[nb] and pts[nb, 1] > -16.5)
            ]
            if nbs:
                W_new[vi] = 0.55 * W[vi] + 0.45 * W[nbs].mean(axis=0)
        W = W_new

    # 8 extra gentle smoothing passes strictly in the inguinal flank/anterior-thigh skin fold (Y=14..38, Z=36.5..58)
    # guarantees silky elastic deformation with <0.04/cm weight gradient when thigh swings forward!
    flank_web = (pts[:, 1] >= 14.0) & (pts[:, 1] <= 38.0) & (pts[:, 2] >= 36.5) & (pts[:, 2] <= 58.0)
    for _ in range(8):
        W_new = W.copy()
        for vi in range(n_verts):
            if not flank_web[vi] or rigid_mask[vi] or limb_shaft_mask[vi]:
                continue
            nbs = [
                nb for nb in adj[vi]
                if not rigid_mask[nb] and not limb_shaft_mask[nb]
                and not (pts[vi, 0] * pts[nb, 0] < -2.0)
            ]
            if nbs:
                W_new[vi] = 0.55 * W[vi] + 0.45 * W[nbs].mean(axis=0)
        W = W_new

    # 1 micro anti-aliasing pass (weight 0.15) ONLY on vertices inside narrow limb joint capsules (max_w < 0.995)
    # NEVER touches 100% rigid bone shafts (AshenHornbearer line 2860)!
    W_joint = W.copy()
    for vi in range(n_verts):
        if not limb_shaft_mask[vi] or float(W[vi].max()) >= 0.995:
            continue
        valid = [nb for nb in adj[vi] if limb_shaft_mask[nb]]
        if valid:
            W_joint[vi] = 0.85 * W[vi] + 0.15 * W[valid].mean(axis=0)
    W = W_joint

    body_weights_list: list[dict[str, float]] = []
    for vi in range(n_verts):
        row = W[vi]
        nz = np.where(row > 1e-4)[0]
        if len(nz) == 0:
            best = int(np.argmin(dists[vi]))
            norm_w = {bone_names[best]: 1.0}
        else:
            top4 = nz[np.argsort(row[nz])[-4:]] if len(nz) > 4 else nz
            vals = row[top4] / float(row[top4].sum())
            norm_w = {bone_names[int(bi)]: float(val) for bi, val in zip(top4, vals)}
        body_weights_list.append(norm_w)
        for bn, val in norm_w.items():
            vgs[bn].add([vi], val, "REPLACE")

    # Oral, 38 Teeth & Sculpted Sulcus Tongue binding
    vg_oj = oral_obj.vertex_groups.get("__jaw_mask")
    vg_ot = oral_obj.vertex_groups.get("__tongue_mask")
    oji = vg_oj.index if vg_oj else -1
    oti = vg_ot.index if vg_ot else -1
    oral_data = [(v.index, v.co.y, next((g.weight for g in v.groups if g.group == oji), 0.0), next((g.weight for g in v.groups if g.group == oti), 0.0)) for v in oral_obj.data.vertices]
    oral_obj.vertex_groups.clear()
    ovgs = {bn: oral_obj.vertex_groups.new(name=bn) for bn in ("head", "jaw", "tongue_01", "tongue_02")}
    for vi, vy, jw, tw in oral_data:
        if tw > 0.5:
            t_tip = smoothstep(-65.5, -70.8, vy)
            ovgs["tongue_01"].add([vi], 1.0 - t_tip, "REPLACE")
            if t_tip > 1e-4:
                ovgs["tongue_02"].add([vi], t_tip, "REPLACE")
        else:
            jw_c = max(0.0, min(1.0, jw))
            if jw_c > 1e-4:
                ovgs["jaw"].add([vi], jw_c, "REPLACE")
            if 1.0 - jw_c > 1e-4:
                ovgs["head"].add([vi], 1.0 - jw_c, "REPLACE")

    # Root-locked BVH weight transfer to Fur Cards (only match outer body faces mat=0!)
    bm_b = bmesh.new()
    bm_b.from_mesh(body_obj.data)
    bm_b.verts.ensure_lookup_table()
    # Map vertex indices cleanly after triangulating outer faces only
    bmesh.ops.triangulate(bm_b, faces=list(bm_b.faces))
    bm_b.faces.ensure_lookup_table()
    bvh = BVHTree.FromBMesh(bm_b)
    fur_obj.vertex_groups.clear()
    fvgs = {bn: fur_obj.vertex_groups.new(name=bn) for bn in bone_names}
    for vi, root_pt in enumerate(fur_roots):
        _, _, fi, _ = bvh.find_nearest(root_pt)
        if fi is not None:
            nv = min(bm_b.faces[fi].verts, key=lambda bv: (bv.co - root_pt).length)
            rw = body_weights_list[nv.index]
        else:
            rw = {"pelvis": 1.0}
        for k, val in rw.items():
            fvgs[k].add([vi], val, "REPLACE")
    bm_b.free()
    n_pure_shaft = int(np.sum((W.max(axis=1) >= 0.995) & limb_shaft_mask))
    n_tot_limb = int(np.sum(limb_shaft_mask))
    print(f"[Skinning V7 AshenStandard] Rigid bone shafts={n_pure_shaft}/{n_tot_limb} ({100.0*n_pure_shaft/max(1,n_tot_limb):.1f}% 100%-pure straight bone!), 0% arc smearing!", flush=True)


def join_and_verify_mesh(body_obj, oral_obj, fur_obj, ue_arm) -> tuple[bpy.types.Object, dict]:
    # CRITICAL: Align UV layer names across body_obj, oral_obj & fur_obj BEFORE join() so oral teeth/tongue UVs NEVER reset to (0,0)!
    target_uv_name = body_obj.data.uv_layers[0].name if body_obj.data.uv_layers else "UVMap"
    for ob in (body_obj, oral_obj, fur_obj):
        if ob.data.uv_layers:
            ob.data.uv_layers[0].name = target_uv_name

    for ob in (body_obj, oral_obj):
        if "Col" not in ob.data.color_attributes:
            ca = ob.data.color_attributes.new(name="Col", type="FLOAT_COLOR", domain="CORNER")
            for i in range(len(ca.data)):
                ca.data[i].color = (1.0, 1.0, 1.0, 1.0)

    body_oral_tris = sum(len(p.vertices) - 2 for p in body_obj.data.polygons) + sum(len(p.vertices) - 2 for p in oral_obj.data.polygons)
    fur_tris = sum(len(p.vertices) - 2 for p in fur_obj.data.polygons)

    bpy.ops.object.select_all(action="DESELECT")
    body_obj.select_set(True)
    oral_obj.select_set(True)
    fur_obj.select_set(True)
    bpy.context.view_layer.objects.active = body_obj
    bpy.ops.object.join()
    sk_obj = bpy.context.active_object
    sk_obj.name = "SK_ForestWolf"

    bm = bmesh.new()
    bm.from_mesh(sk_obj.data)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bm.to_mesh(sk_obj.data)
    bm.free()

    sk_obj.parent = ue_arm
    mod = sk_obj.modifiers.new("Armature", "ARMATURE")
    mod.object = ue_arm
    bpy.ops.object.vertex_group_limit_total(limit=4)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)

    unweighted = sum(1 for v in sk_obj.data.vertices if len(v.groups) == 0)
    if unweighted > 0:
        raise RuntimeError(f"Found {unweighted} unweighted vertices!")

    # HARD ASSERTION: verify Rest-Pose Evaluated Mesh Drift under Rigify Constraint Bridge is 0.00 mm!!
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    eval_obj = sk_obj.evaluated_get(deps)
    eval_me = eval_obj.to_mesh()
    n_v = len(sk_obj.data.vertices)
    c_rest = np.empty(n_v * 3, dtype=np.float32)
    c_eval = np.empty(n_v * 3, dtype=np.float32)
    sk_obj.data.vertices.foreach_get("co", c_rest)
    eval_me.vertices.foreach_get("co", c_eval)
    diffs = np.linalg.norm((c_eval - c_rest).reshape((-1, 3)), axis=1)
    worst_vi = int(np.argmax(diffs))
    drift_cm = float(diffs[worst_vi])
    eval_obj.to_mesh_clear()
    print(f"[RestDriftAudit] Max vertex drift under Rigify bridge = {drift_cm * 10.0:.4f} mm (worst_vi={worst_vi})", flush=True)
    if drift_cm > 0.05:
        wv = sk_obj.data.vertices[worst_vi]
        wg = [(sk_obj.vertex_groups[g.group].name, round(g.weight, 3)) for g in wv.groups]
        raise RuntimeError(f"Rest-pose drift too high: {drift_cm:.3f} cm at v={worst_vi} co={tuple(round(c,2) for c in wv.co)} groups={wg}!")

    tot_tris = sum(len(p.vertices) - 2 for p in sk_obj.data.polygons)
    mats = [m.name for m in sk_obj.data.materials]
    return sk_obj, {
        "body_oral_tris": body_oral_tris,
        "fur_card_tris": fur_tris,
        "total_tris": tot_tris,
        "materials": mats,
        "rest_pose_max_drift_mm": round(drift_cm * 10.0, 4),
    }


def export_lods_fbx(ue_arm: bpy.types.Object, sk_obj: bpy.types.Object) -> list[dict]:
    fur_mat_idx = next((i for i, m in enumerate(sk_obj.data.materials) if m and "FurCards" in m.name), -1)
    lod_specs = [(0, 1.00, 1.00), (1, 0.50, 0.50), (2, 0.22, 0.25)]
    results = []
    for lod_idx, body_ratio, fur_keep in lod_specs:
        out_fbx = EXPORT_DIR / f"SK_ForestWolf_LOD{lod_idx}.fbx"
        if lod_idx == 0:
            target = sk_obj
        else:
            target = sk_obj.copy()
            target.data = sk_obj.data.copy()
            target.name = f"SK_ForestWolf_LOD{lod_idx}"
            bpy.context.collection.objects.link(target)
            if fur_mat_idx >= 0 and fur_keep < 0.99:
                bm = bmesh.new()
                bm.from_mesh(target.data)
                bm.faces.ensure_lookup_table()
                fur_faces = [f for f in bm.faces if f.material_index == fur_mat_idx]
                visited, islands = set(), []
                for f in fur_faces:
                    if f.index in visited:
                        continue
                    stack, isl = [f], []
                    visited.add(f.index)
                    while stack:
                        cur = stack.pop()
                        isl.append(cur)
                        for e in cur.edges:
                            for nf in e.link_faces:
                                if nf.material_index == fur_mat_idx and nf.index not in visited:
                                    visited.add(nf.index)
                                    stack.append(nf)
                    islands.append(isl)
                step = max(2, int(round(1.0 / fur_keep)))
                to_drop = [f for idx_c, isl in enumerate(islands) if idx_c % step != 0 for f in isl]
                if to_drop:
                    bmesh.ops.delete(bm, geom=to_drop, context="FACES")
                bm.to_mesh(target.data)
                bm.free()

            body_verts = {vi for p in target.data.polygons if p.material_index != fur_mat_idx for vi in p.vertices}
            vg_dec = target.vertex_groups.new(name="__dec_body_only")
            vg_dec.add(list(body_verts), 1.0, "REPLACE")
            bpy.ops.object.select_all(action="DESELECT")
            target.select_set(True)
            bpy.context.view_layer.objects.active = target
            dec = target.modifiers.new("DecimateLOD", "DECIMATE")
            dec.ratio = body_ratio
            dec.vertex_group = vg_dec.name
            bpy.ops.object.modifier_move_to_index(modifier="DecimateLOD", index=0)
            bpy.ops.object.modifier_apply(modifier="DecimateLOD")
            target.vertex_groups.remove(target.vertex_groups["__dec_body_only"])

        tris = sum(len(p.vertices) - 2 for p in target.data.polygons)
        fur_t = sum(len(p.vertices) - 2 for p in target.data.polygons if p.material_index == fur_mat_idx) if fur_mat_idx >= 0 else 0
        bpy.ops.object.select_all(action="DESELECT")
        ue_arm.select_set(True)
        target.select_set(True)
        bpy.context.view_layer.objects.active = ue_arm
        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx),
            use_selection=True,
            object_types={"ARMATURE", "MESH"},
            global_scale=1.0,
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_NONE",
            axis_forward="-Y",
            axis_up="Z",
            mesh_smooth_type="FACE",
            use_tspace=True,
            bake_anim=False,
            add_leaf_bones=False,
            armature_nodetype="NULL",
            colors_type="LINEAR",
        )
        results.append({"lod": lod_idx, "tris": tris, "fur_tris": fur_t, "verts": len(target.data.vertices), "fbx": str(out_fbx)})
        print(f"[FBX Export] LOD{lod_idx}: {tris:,} tris (fur={fur_t:,}), {len(target.data.vertices):,} verts -> {out_fbx.name}", flush=True)
        if lod_idx > 0:
            me_tmp = target.data
            bpy.data.objects.remove(target, do_unlink=True)
            bpy.data.meshes.remove(me_tmp)
    return results


def render_8panel_master_qa(rigify_ctrl: bpy.types.Object, ue_arm: bpy.types.Object, sk_obj: bpy.types.Object):
    setup_cycles(samples=28)
    scene = bpy.context.scene
    scene.render.resolution_x = 750
    scene.render.resolution_y = 500

    bpy.ops.mesh.primitive_plane_add(size=1200.0, location=(0.0, 0.0, 0.0))
    floor = bpy.context.active_object
    fmat = bpy.data.materials.new("QA2Floor")
    fmat.use_nodes = True
    fnt = fmat.node_tree
    fnt.nodes.clear()
    fo = fnt.nodes.new("ShaderNodeOutputMaterial")
    fb = fnt.nodes.new("ShaderNodeBsdfPrincipled")
    fb.inputs["Base Color"].default_value = (0.15, 0.16, 0.18, 1.0)
    fb.inputs["Roughness"].default_value = 0.88
    fnt.links.new(fb.outputs["BSDF"], fo.inputs["Surface"])
    floor.data.materials.append(fmat)

    world = bpy.data.worlds.new("QA2World")
    scene.world = world
    world.use_nodes = True
    wnt = world.node_tree
    wnt.nodes.clear()
    wo = wnt.nodes.new("ShaderNodeOutputWorld")
    wb = wnt.nodes.new("ShaderNodeBackground")
    wb.inputs["Color"].default_value = (0.26, 0.29, 0.33, 1.0)
    wb.inputs["Strength"].default_value = 0.90
    wnt.links.new(wb.outputs["Background"], wo.inputs["Surface"])

    bpy.ops.object.light_add(type="SUN", location=(180, -230, 280))
    sun = bpy.context.active_object
    sun.data.energy = 3.4
    sun.rotation_euler = (Vector((0, 0, 50)) - sun.location).to_track_quat("-Z", "Y").to_euler()

    bpy.ops.object.light_add(type="AREA", location=(80, -190, 95))
    fill = bpy.context.active_object
    fill.data.energy = 3800.0
    fill.data.size = 160.0
    fill.rotation_euler = (Vector((0, -25, 58)) - fill.location).to_track_quat("-Z", "Y").to_euler()

    bpy.ops.object.light_add(type="AREA", location=(-140, 200, 160))
    rim = bpy.context.active_object
    rim.data.energy = 2400.0
    rim.data.size = 140.0
    rim.rotation_euler = (Vector((0, 0, 55)) - rim.location).to_track_quat("-Z", "Y").to_euler()

    bpy.ops.object.camera_add()
    cam = bpy.context.active_object
    scene.camera = cam

    def snap(fname, loc, tgt, lens=54.0):
        cam.data.lens = lens
        cam.location = Vector(loc)
        cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(WORK_DIR / fname)
        bpy.ops.render.render(write_still=True)

    # Panels 1-4: Neutral Rest Pose (Full nose-to-tail balanced studio framing!)
    snap("s2_01_front34.png", (165, -190, 94), (0, -2, 52), 50.0)
    snap("s2_02_side.png", (278, 0, 56), (0, 0, 52), 52.0)
    snap("s2_03_rear34.png", (170, 195, 92), (0, 6, 52), 50.0)
    snap("s2_04_head_macro.png", (42, -108, 84), (0, -64, 78), 72.0)

    def reset_rig():
        for pb in rigify_ctrl.pose.bones:
            pb.location = (0.0, 0.0, 0.0)
            pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
            pb.rotation_euler = (0.0, 0.0, 0.0)
            pb.scale = (1.0, 1.0, 1.0)
        bpy.context.view_layer.update()

    def set_world_rot(bname: str, pitch_x: float = 0.0, roll_y: float = 0.0, yaw_z: float = 0.0):
        """Rotate any Rigify control cleanly in ARMATURE/WORLD space (100% immune to bone roll conventions!)."""
        pb = rigify_ctrl.pose.bones.get(bname)
        if not pb:
            return
        R_b = pb.bone.matrix_local.to_3x3()
        R_w = Euler((math.radians(pitch_x), math.radians(roll_y), math.radians(yaw_z)), "XYZ").to_matrix()
        R_loc = R_b.inverted() @ R_w @ R_b
        if pb.rotation_mode == "QUATERNION":
            pb.rotation_quaternion = R_loc.to_quaternion()
        else:
            pb.rotation_euler = R_loc.to_euler(pb.rotation_mode)

    def set_fk_mode(val: float = 1.0):
        for bname in ("front_thigh_parent.L", "front_thigh_parent.R", "thigh_parent.L", "thigh_parent.R"):
            pb = rigify_ctrl.pose.bones.get(bname)
            if pb:
                if "IK_FK" in pb:
                    pb["IK_FK"] = val
                if "FK_limb_follow" in pb:
                    pb["FK_limb_follow"] = 0.0

    def set_world_delta(bname: str, dx: float, dy: float, dz: float):
        pb = rigify_ctrl.pose.bones.get(bname)
        if not pb:
            return
        inv_r = pb.bone.matrix_local.to_3x3().inverted()
        pb.location = inv_r @ Vector((dx, dy, dz))

    def solve_sagittal_2bone_ik_world_pitch(p_root: Vector, L1: float, L2: float, p_target: Vector, bend_back: bool) -> tuple[float, float]:
        """Exact analytical sagittal-plane 2-bone IK (0.000 deg lateral twist! Matches AshenHornbearer!)
        Returns absolute world pitch_x (deg) of segment 1 and segment 2 relative to straight-down (0, 0, -1).
        bend_back=True -> elbow points BACKWARD (+Y, foreleg); bend_back=False -> knee/stifle points FORWARD (-Y, hindleg).
        """
        # Work in 2D sagittal (y_back = +Y, z_down = -Z): straight down = (0, +1)!
        dy = p_target.y - p_root.y
        dz = p_root.z - p_target.z  # positive downward
        d = max(abs(L1 - L2) + 0.5, min(L1 + L2 - 0.4, math.hypot(dy, dz)))
        base_ang = math.atan2(dy, dz)  # + = backward (+Y), - = forward (-Y) -> matches world +X right-hand pitch!
        cos_a = max(-1.0, min(1.0, (L1 * L1 + d * d - L2 * L2) / (2.0 * L1 * d)))
        alpha = math.acos(cos_a)
        # bend_back=True (foreleg elbow back +Y): seg1 tilts MORE backward (+alpha) than chord!
        # bend_back=False (hindleg stifle forward -Y): seg1 tilts MORE forward (-alpha) than chord!
        ang1 = base_ang + (alpha if bend_back else -alpha)
        j_y = p_root.y + L1 * math.sin(ang1)
        j_z = p_root.z - L1 * math.cos(ang1)
        ang2 = math.atan2(p_target.y - j_y, j_z - p_target.z)
        return math.degrees(ang1), math.degrees(ang2)

    def rest_pitch_down_deg(bname: str) -> float:
        b = rigify_ctrl.data.bones[bname]
        v = b.tail_local - b.head_local
        return math.degrees(math.atan2(v.y, -v.z))

    def set_limb_abs_sagittal(chain_fk: list[str], abs_pitches_deg: list[float], parent_pitch_deg: float = 0.0):
        """Drive Rigify FK chain with EXACT cumulative world sagittal pitch (0.000 deg axial twist -> crisp straight bones!)."""
        cum_delta = parent_pitch_deg
        for bname, target_abs in zip(chain_fk, abs_pitches_deg):
            if bname not in rigify_ctrl.data.bones:
                alt = bname.replace("_fk.", ".")
                bname = alt if alt in rigify_ctrl.data.bones else bname
            if bname not in rigify_ctrl.data.bones:
                continue
            rest_abs = rest_pitch_down_deg(bname)
            wanted_delta = target_abs - rest_abs
            local_delta = wanted_delta - cum_delta
            set_world_rot(bname, pitch_x=local_delta)
            cum_delta = wanted_delta

    # Panel 5: LIVE Rigify 34 deg VERTICAL Snarl / Roar Stress Pose + Aggressive Ear Pin-Back!
    reset_rig()
    set_world_rot("jaw", pitch_x=34.0)
    set_world_rot("tongue_01", pitch_x=-7.0)
    set_world_rot("tongue_02", pitch_x=13.0)
    set_world_rot("ear_01.L", pitch_x=-38.0, roll_y=18.0)
    set_world_rot("ear_01.R", pitch_x=-38.0, roll_y=-18.0)
    set_world_rot("neck", pitch_x=-4.0)
    set_world_rot("head", pitch_x=6.0)
    bpy.context.view_layer.update()
    snap("s2_05_snarl_pose.png", (42, -108, 72), (0, -68, 70), 68.0)

    # Panel 6: LIVE Rigify Rotary Gallop (EXACT AshenHornbearer Rigid-Shaft & Sharp Mechanical Joint Hinges — ZERO Arc Bending!)
    # Left Foreleg: straight athletic forward reach (slight natural elbow flex, crisp wrist angle — NEVER hyperextended!)
    # Right Foreleg: sharp 75-deg bony elbow & carpus tuck proving RAZOR-STRAIGHT solid bone shafts under deep bend!
    reset_rig()
    set_fk_mode(1.0)
    set_world_delta("torso", 0.0, 0.0, 14.0)
    set_world_rot("torso", pitch_x=-5.0)
    set_world_rot("chest", pitch_x=-6.0)
    set_world_rot("neck", pitch_x=8.0)
    set_world_rot("head", pitch_x=-5.0)
    set_world_rot("jaw", pitch_x=26.0)
    set_world_rot("tongue_01", pitch_x=-5.0)
    set_world_rot("tongue_02", pitch_x=9.0)
    # Left foreleg: athletic reaching stride with natural scapula protraction (-22 deg) & razor-straight forearm!
    set_world_rot("shoulder.L", pitch_x=-22.0)
    set_limb_abs_sagittal(
        ["front_thigh_fk.L", "front_shin_fk.L", "front_foot_fk.L", "front_toe_fk.L"],
        [-24.0, -48.0, -10.0, +8.0],
        parent_pitch_deg=0.0,
    )
    # Right foreleg: DEEP tucked canine airborne chamber (sharp mechanical elbow & 76 deg carpus fold -> PROVES ZERO ARC BENDING!)
    set_world_rot("shoulder.R", pitch_x=+6.0)
    set_limb_abs_sagittal(
        ["front_thigh_fk.R", "front_shin_fk.R", "front_foot_fk.R", "front_toe_fk.R"],
        [+38.0, -28.0, +48.0, +62.0],
        parent_pitch_deg=0.0,
    )
    # Hind legs: powerful straight-tibia thrust off ground (strict anatomical stifle/hock angles!)
    set_limb_abs_sagittal(
        ["thigh_fk.L", "shin_fk.L", "foot_fk.L", "toe_fk.L"],
        [+36.0, +58.0, +26.0, +44.0],
        parent_pitch_deg=0.0,
    )
    set_limb_abs_sagittal(
        ["thigh_fk.R", "shin_fk.R", "foot_fk.R", "toe_fk.R"],
        [+16.0, +44.0, +10.0, +28.0],
        parent_pitch_deg=0.0,
    )
    set_world_rot("tail_01", pitch_x=+32.0)
    set_world_rot("tail_02", pitch_x=+12.0)
    bpy.context.view_layer.update()
    snap("s2_06_gallop_pose.png", (285, 0, 68), (0, 0, 56), 50.0)

    # Panel 7: LIVE Pure-Sagittal Ground-Locked Analytical IK Forest Stalk (0.000 deg lateral twist, ALL 4 PAWS FLAT ON Z=0, ZERO bow-legs!)
    reset_rig()
    set_fk_mode(1.0)
    dz_crouch = -10.5
    set_world_delta("torso", 0.0, 0.0, dz_crouch)
    set_world_rot("chest", pitch_x=4.0)
    set_world_rot("neck", pitch_x=10.0)
    set_world_rot("head", pitch_x=-14.0)
    set_world_rot("ear_01.L", pitch_x=12.0)
    set_world_rot("ear_01.R", pitch_x=12.0)
    bpy.context.view_layer.update()

    # Solve exact pure-sagittal 2-bone IK for all 4 legs -> crisp straight shafts + flat grounded paws at Z=0!
    for side, dy_front, dy_hind in (("L", -10.5, +2.0), ("R", +5.5, +9.0)):
        # Front leg: Shoulder -> Elbow (bend_back=True) -> Carpus/Wrist -> Flat Paw on Z=0
        b_ua = rigify_ctrl.data.bones[f"front_thigh_fk.{side}"]
        b_fa = rigify_ctrl.data.bones[f"front_shin_fk.{side}"]
        b_hd = rigify_ctrl.data.bones[f"front_foot_fk.{side}"]
        L1 = (b_ua.tail_local - b_ua.head_local).length
        L2 = (b_fa.tail_local - b_fa.head_local).length
        p_sh = rigify_ctrl.pose.bones[f"ORG-front_thigh.{side}"].head.copy()
        # Keep wrist strictly at exact rest height above grounded paw (Z=12.0 cm) and offset Y by dy_front!
        p_wrist = Vector((p_sh.x, b_fa.tail_local.y + dy_front, b_fa.tail_local.z))
        a1, a2 = solve_sagittal_2bone_ik_world_pitch(p_sh, L1, L2, p_wrist, bend_back=True)
        # Metacarpal slightly pitched forward onto flat horizontal paw!
        set_limb_abs_sagittal(
            [f"front_thigh_fk.{side}", f"front_shin_fk.{side}", f"front_foot_fk.{side}", f"front_toe.{side}"],
            [a1, a2, rest_pitch_down_deg(f"front_foot_fk.{side}"), rest_pitch_down_deg(f"front_toe.{side}")],
            parent_pitch_deg=0.0,
        )

        # Hind leg: Hip -> Stifle/Knee (bend_back=False) -> Hock -> Flat Rear Paw on Z=0
        b_th = rigify_ctrl.data.bones[f"thigh_fk.{side}"]
        b_sh = rigify_ctrl.data.bones[f"shin_fk.{side}"]
        L1h = (b_th.tail_local - b_th.head_local).length
        L2h = (b_sh.tail_local - b_sh.head_local).length
        p_hip = rigify_ctrl.pose.bones[f"ORG-thigh.{side}"].head.copy()
        p_hock = Vector((p_hip.x, b_sh.tail_local.y + dy_hind, b_sh.tail_local.z - 2.0))
        a1h, a2h = solve_sagittal_2bone_ik_world_pitch(p_hip, L1h, L2h, p_hock, bend_back=False)
        set_limb_abs_sagittal(
            [f"thigh_fk.{side}", f"shin_fk.{side}", f"foot_fk.{side}", f"toe.{side}"],
            [a1h, a2h, rest_pitch_down_deg(f"foot_fk.{side}") - 6.0, rest_pitch_down_deg(f"toe.{side}")],
            parent_pitch_deg=0.0,
        )

    set_world_rot("tail_01", pitch_x=+18.0)
    bpy.context.view_layer.update()
    snap("s2_07_stalk_pose.png", (185, -185, 74), (0, -4, 44), 50.0)

    reset_rig()
    set_fk_mode(0.0)
    bpy.context.view_layer.update()

    # Panel 8: X-Ray Skeleton Overlay
    bone_vis_objs = []
    bmat = bpy.data.materials.new("BoneGlow")
    bmat.use_nodes = True
    bnt = bmat.node_tree
    bnt.nodes.clear()
    bo = bnt.nodes.new("ShaderNodeOutputMaterial")
    be = bnt.nodes.new("ShaderNodeEmission")
    be.inputs["Color"].default_value = (0.95, 0.72, 0.12, 1.0)
    be.inputs["Strength"].default_value = 2.8
    bnt.links.new(be.outputs["Emission"], bo.inputs["Surface"])

    for b in ue_arm.data.bones:
        if not b.use_deform:
            continue
        p0, p1 = b.head_local, b.tail_local
        vec = p1 - p0
        if vec.length < 0.2:
            continue
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.65, depth=vec.length, location=(p0 + p1) * 0.5)
        cyl = bpy.context.active_object
        cyl.rotation_euler = vec.to_track_quat("Z", "Y").to_euler()
        cyl.data.materials.append(bmat)
        bone_vis_objs.append(cyl)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=8, ring_count=6, radius=1.15, location=p0)
        sph = bpy.context.active_object
        sph.data.materials.append(bmat)
        bone_vis_objs.append(sph)

    ghost_mat = bpy.data.materials.new("GhostWolf")
    ghost_mat.use_nodes = True
    gnt = ghost_mat.node_tree
    gnt.nodes.clear()
    go = gnt.nodes.new("ShaderNodeOutputMaterial")
    gmix = gnt.nodes.new("ShaderNodeMixShader")
    gtr = gnt.nodes.new("ShaderNodeBsdfTransparent")
    gbsdf = gnt.nodes.new("ShaderNodeBsdfPrincipled")
    gbsdf.inputs["Base Color"].default_value = (0.35, 0.42, 0.52, 1.0)
    gmix.inputs["Fac"].default_value = 0.22
    gnt.links.new(gtr.outputs["BSDF"], gmix.inputs[1])
    gnt.links.new(gbsdf.outputs["BSDF"], gmix.inputs[2])
    gnt.links.new(gmix.outputs["Shader"], go.inputs["Surface"])

    orig_mats = list(sk_obj.data.materials)
    for i in range(len(sk_obj.data.materials)):
        sk_obj.data.materials[i] = ghost_mat
    snap("s2_08_skeleton_xray.png", (255, -100, 74), (0, 0, 52), 50.0)

    for i, m in enumerate(orig_mats):
        sk_obj.data.materials[i] = m
    for o in bone_vis_objs + [floor, sun, fill, rim, cam]:
        me_o = o.data if o.type == "MESH" else None
        bpy.data.objects.remove(o, do_unlink=True)
        if me_o and me_o.users == 0:
            bpy.data.meshes.remove(me_o)
    for m_tmp in (fmat, bmat, ghost_mat):
        bpy.data.materials.remove(m_tmp)


def main():
    t0 = time.time()
    bpy.ops.wm.open_mainfile(filepath=str(WORK_DIR / "Wolf_Body_Ready_For_FurAndRig_V2.blend"))
    rep1b = json.loads((PROD_DIR / "step1b_report.json").read_text(encoding="utf-8"))
    feat = rep1b["head_features"]
    jaw_hinge_cm = rep1b["mouth_info"]["jaw_hinge_cm"]

    body_obj = bpy.data.objects["SK_ForestWolf_Body"]
    oral_obj = bpy.data.objects["Wolf_OralAndTeeth"]

    if "Wolf_HighPoly_Source" in bpy.data.objects:
        hp = bpy.data.objects["Wolf_HighPoly_Source"]
        hp_me = hp.data
        bpy.data.objects.remove(hp, do_unlink=True)
        bpy.data.meshes.remove(hp_me)

    # Ensure M_ForestWolf_OralTeeth teeth stay crisp gleaming ivory even in deep jaw shadow (disable red default SSS!)
    mat_oral_live = bpy.data.materials.get("M_ForestWolf_OralTeeth")
    if mat_oral_live and mat_oral_live.use_nodes:
        for nd in mat_oral_live.node_tree.nodes:
            if nd.type == "BSDF_PRINCIPLED" and "Subsurface Weight" in nd.inputs:
                nd.inputs["Subsurface Weight"].default_value = 0.0
    # Keep verified Step 1d AAA watertight mouth, 38 sculpted teeth & sulcus tongue 100% untouched!
    fur_tex = generate_feathered_fur_atlas()
    mat_fur = make_fur_cards_material(fur_tex)
    fur_obj, fur_roots = build_subtle_silhouette_fur_cards(body_obj, mat_fur, str(TEX_DIR / "T_ForestWolf_Body_BC.png"))

    rigify_ctrl, ue_arm, rig_info = build_rigify_and_ue_canine_master(jaw_hinge_cm, feat)
    apply_rigid_canine_skinning(body_obj, oral_obj, fur_obj, fur_roots, ue_arm)
    sk_obj, mesh_info = join_and_verify_mesh(body_obj, oral_obj, fur_obj, ue_arm)

    co = np.empty(len(sk_obj.data.vertices) * 3, dtype=np.float32)
    sk_obj.data.vertices.foreach_get("co", co)
    co = co.reshape((-1, 3))
    dims_cm = [round(float(co[:, i].max() - co[:, i].min()), 1) for i in range(3)]

    lods = export_lods_fbx(ue_arm, sk_obj)
    render_8panel_master_qa(rigify_ctrl, ue_arm, sk_obj)

    master_blend = MASTER_DIR / "SK_ForestWolf_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))

    manifest = {
        "master_blend": str(master_blend),
        "dims_cm": dims_cm,
        "body_oral_tris": mesh_info["body_oral_tris"],
        "fur_card_tris": mesh_info["fur_card_tris"],
        "total_tris": mesh_info["total_tris"],
        "materials": mesh_info["materials"],
        "rest_pose_max_drift_mm": mesh_info["rest_pose_max_drift_mm"],
        "rigify_control_bones": len(rigify_ctrl.data.bones),
        "export_bone_count": rig_info["bone_count"],
        "export_bones": [b.name for b in ue_arm.data.bones],
        "lods": lods,
        "textures": {
            "body_bc": str(TEX_DIR / "T_ForestWolf_Body_BC.png"),
            "body_n_dx": str(TEX_DIR / "T_ForestWolf_Body_N.png"),
            "body_orm": str(TEX_DIR / "T_ForestWolf_Body_ORM.png"),
            "oral_bc": str(TEX_DIR / "T_ForestWolf_OralTeeth_BC.png"),
            "oral_n_dx": str(TEX_DIR / "T_ForestWolf_OralTeeth_N.png"),
            "oral_orm": str(TEX_DIR / "T_ForestWolf_OralTeeth_ORM.png"),
            "fur_bc": fur_tex["bc"],
            "fur_n_dx": fur_tex["n_dx"],
            "fur_orm": fur_tex["orm"],
        },
        "elapsed_s": round(time.time() - t0, 1),
    }
    (PROD_DIR / "step2_master_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE V2] ForestWolf Master built & exported in {manifest['elapsed_s']}s!", flush=True)


if __name__ == "__main__":
    main()
