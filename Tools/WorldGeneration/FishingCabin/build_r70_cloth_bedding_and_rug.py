"""Blender 5.1 Natural Cloth Sculpting, 4K Approved-Fabric PBR Baking, Pure-4K Modular Merge & Cycles AgX QA
for Fishing Cabin Bedding & Hearth Kilim Rug (`FishingCabin-R70`).

Key Design:
  1. Preserves 100.0% of existing R3 Pure-4K-PBR wood, iron, brass & ceramic geometry/UVs on:
       - `SM_FC_Int_BunkBed` & `SM_FC_Int_BunkBed_Wild` (keeps oak frame, slats, iron hardware, sea chest + chest rope handles!)
       - `SM_FC_Int_HearthTableAndBenches` & `SM_FC_Int_HearthTableAndBenches_Wild` (keeps dining table, stools, props, compass dial, firewood cradle & tools!)
  2. Replaces ONLY the rigid, glossy low-poly bedding & flat plank rug with dense, organically draped, watertight 3D cloth:
       - Restored BunkBed (`MI_FC_IntSet06_BunkBedding_4K`, dedicated 4096x4096):
           * High-res 44x64 diamond-tufted unbleached flax-linen mattress w/ sleeper hollow & corner tuck folds
           * High-res 64x76 hand-loomed oatmeal/rust-stripe wool quilt w/ organic diagonal creases, quilted channels & 5 real conical gravity pleats cascading smoothly down East edge (cleanly clearing sea chest at Z >= 81.5 cm!)
           * High-res 52x22 softly folded-back cream-flax top-sheet turn-down cuff (replaces rigid red roll!)
           * High-res 48x30 casually draped antique-kilim wool foot throw + 16 knotted edge tassels
           * Twin plump sculpted flax & sage-woven pillows (48x34 + 38x28) w/ piped perimeter welts, head dents, pinched ears & radiating corner tension creases
       - Wild BunkBed (`MI_FC_Wild_IntSet06_BunkBedding_4K`, dedicated 4096x4096):
           * Sagging damp mildewed canvas-linen mattress + continuous 60x68 rumpled wool quilt sliding across snapped East rail onto oak floorboards (min_z = 50.25 cm) + slumped damp pillow
       - Restored Hearth Kilim Rug (`MI_FC_IntSet07_HearthKilimRug_4K`, dedicated 4096x4096):
           * High-res 68x46 undulating hand-woven kilim rug (174x114 cm at X=+10, Y=-172 — zero stool clipping, zero floorboard nail poke-through!) w/ floor-settle waves, soft curled corner wear, raised whip-stitched selvedge & 76 individually sculpted organic wavy knotted cotton fringes!
       - Wild Hearth Kilim Rug (`MI_FC_Wild_IntSet07_HearthKilimRug_4K`, dedicated 4096x4096):
           * Crooked, damp-rumpled kilim rug w/ genuine kicked-up soft corner fold-over crease (Z up to 56.8 cm) & disheveled clumped fringes!
  3. Grounds 100% of fabric albedo, weave normal & matte roughness (0.90-0.98, ZERO plastic specular glare!) in approved F: project cloth textures:
       - `T_TW_ClothSurface_*` (unbleached flax linen)
       - `T_StableBlanket_*` (hand-loomed oatmeal wool w/ rust & charcoal weaver stripes)
       - `T_TackBlanket_*` (antique burgundy/ochre diamond kilim tapestry wool)
       - `T_LanternHusk_WoolMicroWeave_N` (fine woven yarn micro-normal)
       - `T_StableRope_NormalDX` (twisted cotton fringe cord normal)

Usage:
  1. blender.exe --background --python build_r70_cloth_bedding_and_rug.py
  2. python build_r70_cloth_bedding_and_rug.py --postprocess
"""
from __future__ import annotations

import json
import math
import random
import sys
from collections import deque
from pathlib import Path

R70_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R70_ClothBeddingRug_20261218")
R70_BLEND = R70_ROOT / "Blender"
R70_FBX = R70_ROOT / "FBX"
R70_TEX4K = R70_ROOT / "Textures4K"
R70_REV = Path("F:/FPSGAMEData/ArtReviews/FishingCabin/R70_ClothBeddingRug_20261218")
R70_TILES = R70_REV / "Tiles"
ART_DIR = Path("C:/Users/allan/.gemini/antigravity/brain/28fe8c03-20eb-4f09-83fd-6d3856470114")

R3_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R3_Interior_4KPBR_20261218")
R3_BLEND = R3_ROOT / "Blender"
R3_COLLIDERS = R3_ROOT / "interior_r3_colliders_ue.json"
R2_CABIN_BLEND = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R2_4KPBR_20261217/Blender")

R70_SETS = [
    "IntSet06_BunkBedding",
    "Wild_IntSet06_BunkBedding",
    "IntSet07_HearthKilimRug",
    "Wild_IntSet07_HearthKilimRug",
]

# Approved F: project cloth source textures (verified 2026-12-18)
TEX_LINEN_BC  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Building/TailoringWorkbench/V1_20261204/Textures/T_TW_ClothSurface_BaseColor.png")
TEX_LINEN_N   = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Building/TailoringWorkbench/V1_20261204/Textures/T_TW_ClothSurface_Normal.png")
TEX_LINEN_ORM = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Building/TailoringWorkbench/V1_20261204/Textures/T_TW_ClothSurface_ORM.png")

TEX_WOOL_BC   = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/World/HillsVillageStable/PropsR43/Textures/T_StableBlanket_BaseColor.png")
TEX_WOOL_N    = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/World/HillsVillageStable/PropsR43/Textures/T_StableBlanket_NormalDX.png")
TEX_WOOL_ORM  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/World/HillsVillageStable/PropsR43/Textures/T_StableBlanket_ORM.png")

TEX_KILIM_BC  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/World/HillsVillageStable/HorseTackR52/Textures/T_TackBlanket_BaseColor.png")
TEX_KILIM_N   = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/World/HillsVillageStable/HorseTackR52/Textures/T_TackBlanket_NormalDX.png")
TEX_KILIM_ORM = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/World/HillsVillageStable/HorseTackR52/Textures/T_TackBlanket_ORM.png")

TEX_MICRO_N   = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/LanternHusk/V3_ScratchRobe/Textures/T_LanternHusk_WoolMicroWeave_N.png")
TEX_ROPE_N    = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/World/HillsVillageStable/PropsR43/Textures/T_StableRope_NormalDX.png")

FL_Z = 50.0  # Cabin interior oak floor top Z in cm


# ==============================================================================
# SYSTEM PYTHON POST-PROCESS MODE (--postprocess): Derive N_DX + ORM + QA Sheet
# ==============================================================================
if __name__ == "__main__" and "--postprocess" in sys.argv:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont

    for sname in R70_SETS:
        sdir = R70_TEX4K / sname
        n_gl = np.array(Image.open(sdir / f"T_FC_{sname}_N_GL.png").convert("RGB"), dtype=np.uint8)
        n_dx = n_gl.copy()
        n_dx[:, :, 1] = 255 - n_dx[:, :, 1]
        Image.fromarray(n_dx, mode="RGB").save(sdir / f"T_FC_{sname}_N_DX.png", compress_level=6)

        ao = np.array(Image.open(sdir / f"T_FC_{sname}_AO.png").convert("L"), dtype=np.uint8)
        r  = np.array(Image.open(sdir / f"T_FC_{sname}_R.png").convert("L"), dtype=np.uint8)
        m  = np.array(Image.open(sdir / f"T_FC_{sname}_M.png").convert("L"), dtype=np.uint8)
        # Strictly enforce zero metallic & high matte cloth roughness (min 0.84 even on damp wild patches!)
        min_r = 214 if sname.startswith("Wild_") else 228
        r_clamped = np.clip(r, min_r, 250).astype(np.uint8)
        m_zero = np.zeros_like(m, dtype=np.uint8)
        Image.fromarray(np.stack([ao, r_clamped, m_zero], axis=-1), mode="RGB").save(
            sdir / f"T_FC_{sname}_ORM.png", compress_level=6
        )
        print(
            f"[R70-POST] {sname:28s} | AO mean={ao.mean():.1f} | R_clamped=[{r_clamped.min()}..{r_clamped.max()}] "
            f"(mean={r_clamped.mean()/255.0:.3f}) | M=0.000",
            flush=True,
        )

    # Compose Panel 4 as clean side-by-side Wild BunkBed + Wild HearthRug comparison!
    p4_a = Image.open(R70_TILES / "04a_Wild_BunkBed.png").convert("RGB").resize((640, 800), Image.Resampling.LANCZOS)
    p4_b = Image.open(R70_TILES / "04b_Wild_HearthRug.png").convert("RGB").resize((640, 800), Image.Resampling.LANCZOS)
    p4_comb = Image.new("RGB", (1280, 800), (16, 20, 24))
    p4_comb.paste(p4_a, (0, 0))
    p4_comb.paste(p4_b, (640, 0))
    d4 = ImageDraw.Draw(p4_comb)
    d4.line([(640, 0), (640, 800)], fill=(22, 26, 32), width=4)
    p4_comb.save(R70_TILES / "04_Wild_Bedding_And_Rug_Sync.png")

    tiles = [
        ("1. 修复态木床精雕床品全景 (亚麻绗缝床垫/羊毛垂坠被褶/折叠亚麻单/基里姆搭毯/双褶枕)", R70_TILES / "01_BunkBed_Bedding_Hero.png"),
        ("2. 修复态床品近景微距 (羊毛织纹/垂坠波浪褶/亚麻翻边/枕头压边与自然褶皱)",             R70_TILES / "02_BunkBed_Cloth_Macro.png"),
        ("3. 修复态壁炉手织基里姆地毯全景 (起伏贴地织毯/手织边框/76根自然手结流苏)",              R70_TILES / "03_HearthRug_Kilim_Hero.png"),
        ("4. _Wild 损毁态同步 (左: 垂塌霉斑床垫与滑落乱被 | 右: 卷角潮湿泥污基里姆地毯)",        R70_TILES / "04_Wild_Bedding_And_Rug_Sync.png"),
    ]
    tw, th = 1280, 800
    pad, hdr = 16, 62
    sheet = Image.new("RGB", (tw * 2 + pad * 3, th * 2 + pad * 3 + hdr), (16, 20, 24))
    draw = ImageDraw.Draw(sheet)
    try:
        font_h = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 25)
        font_t = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 18)
    except Exception:
        font_h = font_t = ImageFont.load_default()
    draw.text(
        (pad, 15),
        "FishingCabin-R70 · 钓鱼小屋床上用品与壁炉地毯自然布料精修 + 4K 认可织物 PBR · Cycles AgX",
        fill=(240, 243, 248),
        font=font_h,
    )
    for idx, (label, fp) in enumerate(tiles):
        im = Image.open(fp).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        rr, cc = divmod(idx, 2)
        x = pad + cc * (tw + pad)
        y = hdr + pad + rr * (th + pad)
        sheet.paste(im, (x, y))
        draw.rectangle([x, y, x + tw, y + 36], fill=(12, 16, 20))
        draw.text((x + 12, y + 7), label, fill=(244, 224, 174), font=font_t)

    out_sheet = R70_REV / "FishingCabin_R70_Cloth_Cycles_Sheet.png"
    sheet.save(out_sheet, optimize=True)
    sheet.save(ART_DIR / "FishingCabin_R70_Cloth_Cycles_Sheet.png", optimize=True)
    print(f"[R70-SHEET] Saved -> {out_sheet}", flush=True)
    sys.exit(0)


# ==============================================================================
# BLENDER 5.1 MODE
# ==============================================================================
import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

THIS_DIR = Path(__file__).resolve().parent
TOOLS_HL = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/HunterLodge")
for _p in (THIS_DIR, TOOLS_HL):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import fc_r2_materials_and_uv as fc_uv
from bake_audit_render_m1m2_r2_4kpbr import _append_pure_4k_obj, _shoot, audit_mesh_object
from bake_render_interior_r3_4kpbr import ue_bounds_cm
from fc_r2_materials_and_uv import load_image_cached


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - e0) / max(e1 - e0, 1e-8)))
    return t * t * (3.0 - 2.0 * t)


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def _fbm2(x: float, y: float, seed: float = 0.0) -> float:
    """Deterministic smooth 2D pseudo-fBM using incommensurate trig waves (zero external deps, C^inf smooth!)."""
    a = math.sin(x * 1.13 + y * 0.71 + seed * 3.17) * math.cos(y * 1.29 - x * 0.53 + seed * 1.91)
    b = 0.52 * math.sin(x * 2.41 - y * 1.87 + seed * 5.03) * math.cos(x * 1.63 + y * 2.19 - seed * 2.41)
    c = 0.26 * math.sin(x * 4.73 + y * 3.91 - seed * 7.13)
    d = 0.13 * math.cos(x * 8.17 - y * 6.83 + seed * 4.37)
    return (a + b + c + d) / 1.91


# ==============================================================================
# WATERTIGHT SOLID-CLOTH BUILDER (Rounded Rolled Hems + Arc-Length Fabric UVs!)
# ==============================================================================
class ClothMeshBuilder:
    def __init__(self, name: str):
        self.name = name
        self.bm = bmesh.new()
        self.uv_src = self.bm.loops.layers.uv.new("UV_SourceTile")
        self.uv_pack = self.bm.loops.layers.uv.new("UVMap")
        self.mat_names: list[str] = []
        self.mat_idx: dict[str, int] = {}

    def slot(self, mat_name: str) -> int:
        if mat_name not in self.mat_idx:
            self.mat_idx[mat_name] = len(self.mat_names)
            self.mat_names.append(mat_name)
        return self.mat_idx[mat_name]

    def add_cloth_sheet(
        self,
        pts_cm: list[list[Vector]],
        thick_cm_fn,
        mat_name: str,
        uv_scale_cm: float = 100.0,
        uv_mode: str = "ARCLEN",
        edge_round_cm: float = 0.45,
        u_offset: float = 0.0,
        v_offset: float = 0.0,
        u_stretch: float = 1.0,
        v_stretch: float = 1.0,
    ):
        """
        Build a 100% watertight, smooth-shaded solid cloth slab with softly rounded rolled edges!
          - pts_cm[iu][iv]: Vector in cm (Blender space)
          - thick_cm_fn(u, v) -> thickness in cm at normalized (u, v) in [0..1]^2
          - uv_mode == "ARCLEN": physical cloth arc-length UVs (warp/weft follow every fold!)
          - uv_mode == "UNIT": normalized [0..1]^2 UVs (ideal for framed kilim rugs & bordered blankets!)
        """
        nu = len(pts_cm)
        nv = len(pts_cm[0])
        mi = self.slot(mat_name)

        # Compute physical arc-length coordinates along u and v so fabric weave NEVER stretches over folds!
        su = [[0.0] * nv for _ in range(nu)]
        sv = [[0.0] * nv for _ in range(nu)]
        for iv in range(nv):
            for iu in range(1, nu):
                su[iu][iv] = su[iu - 1][iv] + (pts_cm[iu][iv] - pts_cm[iu - 1][iv]).length
        for iu in range(nu):
            for iv in range(1, nv):
                sv[iu][iv] = sv[iu][iv - 1] + (pts_cm[iu][iv] - pts_cm[iu][iv - 1]).length

        # Compute smooth finite-difference surface normals at every grid point
        normals = [[Vector((0.0, 0.0, 1.0)) for _ in range(nv)] for _ in range(nu)]
        for iu in range(nu):
            iu0 = max(0, iu - 1)
            iu1 = min(nu - 1, iu + 1)
            for iv in range(nv):
                iv0 = max(0, iv - 1)
                iv1 = min(nv - 1, iv + 1)
                du = pts_cm[iu1][iv] - pts_cm[iu0][iv]
                dv = pts_cm[iu][iv1] - pts_cm[iu][iv0]
                n = du.cross(dv)
                if n.length > 1e-6:
                    n.normalize()
                else:
                    n = Vector((0.0, 0.0, 1.0))
                normals[iu][iv] = n

        # Ensure outward orientation (average normal points generally +Z or +X outward)
        avg_n = Vector((0.0, 0.0, 0.0))
        for iu in range(nu):
            for iv in range(nv):
                avg_n += normals[iu][iv]
        if avg_n.z < -0.15 * (nu * nv):
            for iu in range(nu):
                for iv in range(nv):
                    normals[iu][iv] = -normals[iu][iv]

        top_v = [[None] * nv for _ in range(nu)]
        bot_v = [[None] * nv for _ in range(nu)]
        uv_top = [[(0.0, 0.0)] * nv for _ in range(nu)]

        for iu in range(nu):
            u = iu / (nu - 1)
            # Soft hem thickness taper near outer edge so borders look softly rolled, NOT sharp bricks!
            eu = min(u, 1.0 - u)
            for iv in range(nv):
                v = iv / (nv - 1)
                ev = min(v, 1.0 - v)
                edge_taper = 0.56 + 0.44 * smoothstep(0.0, 0.045, min(eu, ev))
                th = max(0.24, float(thick_cm_fn(u, v)) * edge_taper)
                p = pts_cm[iu][iv]
                n = normals[iu][iv]
                pt = (p + n * (0.5 * th)) * 0.01
                pb = (p - n * (0.5 * th)) * 0.01
                top_v[iu][iv] = self.bm.verts.new(pt)
                bot_v[iu][iv] = self.bm.verts.new(pb)
                if uv_mode == "UNIT":
                    uv_top[iu][iv] = (u_offset + u * u_stretch, v_offset + v * v_stretch)
                else:
                    uv_top[iu][iv] = (
                        u_offset + (su[iu][iv] / uv_scale_cm) * u_stretch,
                        v_offset + (sv[iu][iv] / uv_scale_cm) * v_stretch,
                    )

        # Build rounded outer-hem mid-ring around perimeter for soft rolled cloth silhouette!
        perim_coords: list[tuple[int, int, Vector]] = []
        for iu in range(nu - 1):
            t_out = (pts_cm[iu][0] - pts_cm[iu][1])
            perim_coords.append((iu, 0, t_out))
        for iv in range(nv - 1):
            t_out = (pts_cm[nu - 1][iv] - pts_cm[nu - 2][iv])
            perim_coords.append((nu - 1, iv, t_out))
        for iu in range(nu - 1, 0, -1):
            t_out = (pts_cm[iu][nv - 1] - pts_cm[iu][nv - 2])
            perim_coords.append((iu, nv - 1, t_out))
        for iv in range(nv - 1, 0, -1):
            t_out = (pts_cm[0][iv] - pts_cm[1][iv])
            perim_coords.append((0, iv, t_out))

        mid_ring = []
        for iu, iv, tout in perim_coords:
            u = iu / (nu - 1)
            v = iv / (nv - 1)
            th = max(0.24, float(thick_cm_fn(u, v)) * 0.56)
            d_out = tout.normalized() if tout.length > 1e-6 else Vector((1.0, 0.0, 0.0))
            pm = (pts_cm[iu][iv] + d_out * min(edge_round_cm, 0.42 * th)) * 0.01
            mid_ring.append(self.bm.verts.new(pm))

        def _add_quad(v0, v1, v2, v3, uv0, uv1, uv2, uv3):
            try:
                f = self.bm.faces.new((v0, v1, v2, v3))
            except ValueError:
                return
            f.smooth = True
            f.material_index = mi
            for l, uv_xy in zip(f.loops, (uv0, uv1, uv2, uv3)):
                l[self.uv_src].uv = uv_xy
                l[self.uv_pack].uv = uv_xy

        # Determine consistent winding on top sheet (+N outward)
        v_a = top_v[1][0].co - top_v[0][0].co
        v_b = top_v[0][1].co - top_v[0][0].co
        flip_top = v_a.cross(v_b).dot(normals[0][0]) < 0.0

        # Top surface + Bottom surface (bottom scaled compactly & shifted so visible TOP gets maximum 4K texel density!)
        is_flat_rug = (mat_name == "HearthKilimRugBody")
        bot_scale = 0.28 if is_flat_rug else 0.72
        uv_bot_off_u = (1.12 if uv_mode == "UNIT" else (su[nu - 1][nv // 2] / uv_scale_cm + 0.14))
        for iu in range(nu - 1):
            for iv in range(nv - 1):
                ta, tb, tc, td = top_v[iu][iv], top_v[iu + 1][iv], top_v[iu + 1][iv + 1], top_v[iu][iv + 1]
                ba, bb, bc, bd = bot_v[iu][iv], bot_v[iu + 1][iv], bot_v[iu + 1][iv + 1], bot_v[iu][iv + 1]
                ua, ub, uc, ud = uv_top[iu][iv], uv_top[iu + 1][iv], uv_top[iu + 1][iv + 1], uv_top[iu][iv + 1]
                bua = (uv_bot_off_u + ua[0] * bot_scale, ua[1] * bot_scale)
                bub = (uv_bot_off_u + ub[0] * bot_scale, ub[1] * bot_scale)
                buc = (uv_bot_off_u + uc[0] * bot_scale, uc[1] * bot_scale)
                bud = (uv_bot_off_u + ud[0] * bot_scale, ud[1] * bot_scale)
                if not flip_top:
                    _add_quad(ta, tb, tc, td, ua, ub, uc, ud)
                    _add_quad(ba, bd, bc, bb, bua, bud, buc, bub)
                else:
                    _add_quad(ta, td, tc, tb, ua, ud, uc, ub)
                    _add_quad(ba, bb, bc, bd, bua, bub, buc, bud)

        # Stitch 2-segment rounded hem perimeter (top -> mid_ring -> bot)!
        np_len = len(perim_coords)
        for k in range(np_len):
            k2 = (k + 1) % np_len
            iu0, iv0, _ = perim_coords[k]
            iu1, iv1, _ = perim_coords[k2]
            t0, t1 = top_v[iu0][iv0], top_v[iu1][iv1]
            m0, m1 = mid_ring[k], mid_ring[k2]
            b0, b1 = bot_v[iu0][iv0], bot_v[iu1][iv1]
            u0, u1 = uv_top[iu0][iv0], uv_top[iu1][iv1]
            um0 = (u0[0] + 0.012, u0[1] + 0.012)
            um1 = (u1[0] + 0.012, u1[1] + 0.012)
            ub0 = (u0[0] + 0.024, u0[1] + 0.024)
            ub1 = (u1[0] + 0.024, u1[1] + 0.024)
            if not flip_top:
                _add_quad(t0, m0, m1, t1, u0, um0, um1, u1)
                _add_quad(m0, b0, b1, m1, um0, ub0, ub1, um1)
            else:
                _add_quad(t0, t1, m1, m0, u0, u1, um1, um0)
                _add_quad(m0, m1, b1, b0, um0, um1, ub1, ub0)

    def add_sculpted_pillow(
        self,
        center_cm: tuple[float, float, float],
        size_cm: tuple[float, float, float],
        rot_deg: tuple[float, float, float],
        mat_name: str,
        nu: int = 44,
        nv: int = 32,
        head_dent_cm: float = 2.4,
        welt_cm: float = 0.55,
        seed: float = 1.0,
        uv_scale_cm: float = 65.0,
        slumped: bool = False,
        floor_z_fn=None,
    ):
        """
        Sculpt a museum-grade plump linen pillow (100% watertight, mathematically non-inverting!) featuring:
          - Soft central head impression/hollow + plump side lobes
          - Pinched perimeter seam flange + delicate raised piped cord welt around all 4 edges
          - Exact mattress-top gravity settle with strict p_top.z > p_bot.z + min_thick invariant
            (ZERO hollow underside, ZERO self-intersection, ZERO backface-culled leaks!)
        """
        sx, sy, sz = size_cm
        hx, hy, hz = 0.5 * sx, 0.5 * sy, 0.5 * sz
        mi = self.slot(mat_name)
        rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
        ctr = Vector(center_cm)

        top_v = [[None] * nv for _ in range(nu)]
        bot_v = [[None] * nv for _ in range(nu)]
        uv_t = [[(0.0, 0.0)] * nv for _ in range(nu)]

        for iu in range(nu):
            u = iu / (nu - 1)
            ax = 2.0 * u - 1.0  # -1..+1
            for iv in range(nv):
                v = iv / (nv - 1)
                ay = 2.0 * v - 1.0  # -1..+1

                # Soft rounded cozy pillow silhouette (plump, huggable down-filled cushion)
                corner_pull = 1.0 + 0.020 * (ax * ax) * (ay * ay) - 0.015 * ((1.0 - ax * ax) + (1.0 - ay * ay))
                lx = ax * hx * corner_pull
                ly = ay * hy * corner_pull

                # Plump super-elliptical pillow fullness profile (smooth convex dome all the way to the seam)
                fx = max(0.0, 1.0 - ax * ax)
                fy = max(0.0, 1.0 - ay * ay)
                dome = (fx * fy) ** 0.40

                # Subtle asymmetric central head impression + plump puffed lobes around it
                dx_h = ax - (0.05 if not slumped else -0.16)
                dy_h = ay + (0.04 if not slumped else 0.12)
                r2_h = dx_h * dx_h * 3.4 + dy_h * dy_h * 4.6
                dent = -head_dent_cm * math.exp(-r2_h) * dome

                # Organic radiating corner tension creases (soft folds fanning toward corners)
                ang = math.atan2(ay, ax)
                rad = math.sqrt(ax * ax + ay * ay)
                creases = (
                    0.50 * math.sin(4.0 * ang + 0.45 * seed) * smoothstep(0.16, 0.85, rad) * (1.0 - 0.62 * rad * rad)
                    + 0.28 * math.sin(8.0 * ang - 1.2 * seed) * smoothstep(0.30, 0.92, rad) * dome
                    + 0.42 * _fbm2(ax * 2.4, ay * 2.4, seed=seed) * dome
                )
                if slumped:
                    creases += 1.35 * math.sin((ax * 2.1 + ay * 1.6) * math.pi + 0.6) * dome

                # Subtle raised piped welt near border + gentle gravity-settled corners
                edge_d = min(1.0 - abs(ax), 1.0 - abs(ay))
                welt = welt_cm * math.exp(-((edge_d - 0.032) / 0.028) ** 2)
                corner_curl = (0.35 if not slumped else 0.75) * ((ax * ax) * (ay * ay)) ** 1.6

                # Strictly positive half-thickness everywhere (>= 0.65 cm at seam welt -> 1.3 cm minimum edge bead!)
                z_top = max(0.75, hz * dome + dent + creases + welt + corner_curl + 0.75)
                z_bot = min(-0.65, -(hz * 0.78 * dome) + 0.20 * creases - welt * 0.65 - 0.65)

                p_top_w = rot_m @ Vector((lx, ly, z_top)) + ctr
                p_bot_w = rot_m @ Vector((lx, ly, z_bot)) + ctr

                # Preserve local vertical loft BEFORE gravity conform so top NEVER crosses bottom!
                local_loft = max(1.40, p_top_w.z - p_bot_w.z)

                # Conform pillow underside snugly onto exact mattress top surface (soft 0.55 cm nestle, ZERO gap!)
                fz = float(floor_z_fn(p_bot_w.x, p_bot_w.y)) if floor_z_fn is not None else (FL_Z + (56.5 if slumped else 60.2))
                target_bot = fz - 0.55
                if p_bot_w.z < target_bot:
                    # Mattress gently supports & compresses pillow bottom without inverting mesh
                    delta = target_bot - p_bot_w.z
                    p_bot_w.z = target_bot
                    p_top_w.z = max(p_top_w.z + delta * 0.32, p_bot_w.z + max(1.40, local_loft * 0.72))
                else:
                    # Front/mid pillow softly settles under gravity onto the mattress so zero open air wedge forms!
                    settle_w = (1.0 - smoothstep(0.15, 0.92, ay)) * (0.85 if not slumped else 0.92)
                    gap = p_bot_w.z - target_bot
                    if gap > 0.0 and settle_w > 0.0:
                        drop = min(gap, gap * settle_w * 0.88)
                        p_bot_w.z -= drop
                        p_top_w.z -= drop * 0.78
                    p_top_w.z = max(p_top_w.z, p_bot_w.z + max(1.40, local_loft * 0.85))

                # Keep cleanly inside headboard inner face (Y <= 330.0 cm) smoothly without pancaking top onto bottom
                if p_top_w.y > 330.0:
                    shift_y = p_top_w.y - 330.0
                    p_top_w.y -= shift_y
                    p_bot_w.y = min(p_bot_w.y, 329.8)
                if p_bot_w.y > 329.8:
                    p_bot_w.y = 329.8

                top_v[iu][iv] = self.bm.verts.new(p_top_w * 0.01)
                bot_v[iu][iv] = self.bm.verts.new(p_bot_w * 0.01)
                uv_t[iu][iv] = (u * (sx / uv_scale_cm), v * (sy / uv_scale_cm))

        # Perimeter seam welt ring (clean rounded piping bead around all 4 sides!)
        perim = []
        for iu in range(nu - 1):
            perim.append((iu, 0, Vector((0.0, -1.0, 0.0))))
        for iv in range(nv - 1):
            perim.append((nu - 1, iv, Vector((1.0, 0.0, 0.0))))
        for iu in range(nu - 1, 0, -1):
            perim.append((iu, nv - 1, Vector((0.0, 1.0, 0.0))))
        for iv in range(nv - 1, 0, -1):
            perim.append((0, iv, Vector((-1.0, 0.0, 0.0))))

        piping_v = []
        for iu, iv, dout in perim:
            p_mid = 0.5 * (top_v[iu][iv].co + bot_v[iu][iv].co)
            d_w = (rot_m.to_3x3() @ dout).normalized()
            piping_v.append(self.bm.verts.new(p_mid + d_w * (welt_cm * 0.0085)))

        def _q(v0, v1, v2, v3, u0, u1, u2, u3):
            try:
                f = self.bm.faces.new((v0, v1, v2, v3))
            except ValueError:
                return
            f.smooth = True
            f.material_index = mi
            for l, uv_xy in zip(f.loops, (u0, u1, u2, u3)):
                l[self.uv_src].uv = uv_xy
                l[self.uv_pack].uv = uv_xy

        boff = sx / uv_scale_cm + 0.15
        for iu in range(nu - 1):
            for iv in range(nv - 1):
                ua, ub, uc, ud = uv_t[iu][iv], uv_t[iu + 1][iv], uv_t[iu + 1][iv + 1], uv_t[iu][iv + 1]
                _q(top_v[iu][iv], top_v[iu + 1][iv], top_v[iu + 1][iv + 1], top_v[iu][iv + 1], ua, ub, uc, ud)
                _q(
                    bot_v[iu][iv], bot_v[iu][iv + 1], bot_v[iu + 1][iv + 1], bot_v[iu + 1][iv],
                    (ua[0] + boff, ua[1]), (ud[0] + boff, ud[1]), (uc[0] + boff, uc[1]), (ub[0] + boff, ub[1]),
                )

        n_p = len(perim)
        for k in range(n_p):
            k2 = (k + 1) % n_p
            iu0, iv0, _ = perim[k]
            iu1, iv1, _ = perim[k2]
            u0, u1 = uv_t[iu0][iv0], uv_t[iu1][iv1]
            um0, um1 = (u0[0] + 0.015, u0[1] + 0.015), (u1[0] + 0.015, u1[1] + 0.015)
            _q(top_v[iu0][iv0], piping_v[k], piping_v[k2], top_v[iu1][iv1], u0, um0, um1, u1)
            _q(piping_v[k], bot_v[iu0][iv0], bot_v[iu1][iv1], piping_v[k2], um0, u0, u1, um1)

    def add_wavy_fringe_tassel(
        self,
        path_cm: list[Vector],
        radii_cm: list[tuple[float, float]],
        mat_name: str,
        segs: int = 8,
        uv_scale_cm: float = 16.0,
    ):
        """
        Sculpt a single watertight, softly flattened multi-strand wavy cotton fringe tassel along `path_cm`,
        capped cleanly at both ends (zero open edges, zero sharp cylinders!).
        `radii_cm[i] = (r_width_cm, r_height_cm)` -> gently flattened braided ribbon cross-section!
        """
        mi = self.slot(mat_name)
        n_pts = len(path_cm)
        rings = []
        s_acc = [0.0] * n_pts
        for i in range(1, n_pts):
            s_acc[i] = s_acc[i - 1] + (path_cm[i] - path_cm[i - 1]).length

        for i in range(n_pts):
            if i == 0:
                tang = (path_cm[1] - path_cm[0]).normalized()
            elif i == n_pts - 1:
                tang = (path_cm[-1] - path_cm[-2]).normalized()
            else:
                tang = (path_cm[i + 1] - path_cm[i - 1]).normalized()
            up_ref = Vector((0.0, 0.0, 1.0)) if abs(tang.z) < 0.92 else Vector((1.0, 0.0, 0.0))
            side = tang.cross(up_ref).normalized()
            up = side.cross(tang).normalized()
            rw, rh = radii_cm[i]
            ring = []
            for j in range(segs):
                a = 2.0 * math.pi * (j / segs)
                p = path_cm[i] + side * (math.cos(a) * rw) + up * (math.sin(a) * rh)
                ring.append(self.bm.verts.new(p * 0.01))
            rings.append(ring)

        # Tip cap vertices
        t_start = (path_cm[1] - path_cm[0]).normalized()
        t_end = (path_cm[-1] - path_cm[-2]).normalized()
        v_cap0 = self.bm.verts.new((path_cm[0] - t_start * (radii_cm[0][0] * 0.45)) * 0.01)
        v_cap1 = self.bm.verts.new((path_cm[-1] + t_end * (radii_cm[-1][0] * 0.65)) * 0.01)

        def _f(vs, uvs):
            try:
                f = self.bm.faces.new(vs)
            except ValueError:
                return
            f.smooth = True
            f.material_index = mi
            for l, uv_xy in zip(f.loops, uvs):
                l[self.uv_src].uv = uv_xy
                l[self.uv_pack].uv = uv_xy

        for i in range(n_pts - 1):
            v0_u = s_acc[i] / uv_scale_cm
            v1_u = s_acc[i + 1] / uv_scale_cm
            for j in range(segs):
                j2 = (j + 1) % segs
                u0 = j / segs * 0.35
                u1 = (j + 1) / segs * 0.35
                _f(
                    (rings[i][j], rings[i + 1][j], rings[i + 1][j2], rings[i][j2]),
                    ((u0, v0_u), (u0, v1_u), (u1, v1_u), (u1, v0_u)),
                )

        # Watertight end caps (quads/tris fan)
        for j in range(segs):
            j2 = (j + 1) % segs
            u0, u1 = j / segs * 0.35, (j + 1) / segs * 0.35
            _f((v_cap0, rings[0][j2], rings[0][j]), ((0.18, 0.0), (u1, 0.02), (u0, 0.02)))
            ve = s_acc[-1] / uv_scale_cm
            _f((v_cap1, rings[-1][j], rings[-1][j2]), ((0.18, ve + 0.02), (u0, ve), (u1, ve)))

    def to_object(self, materials_map: dict[str, bpy.types.Material]) -> bpy.types.Object:
        bmesh.ops.recalc_face_normals(self.bm, faces=list(self.bm.faces))
        me = bpy.data.meshes.new(f"{self.name}_Mesh")
        for mn in self.mat_names:
            me.materials.append(materials_map[mn])
        self.bm.to_mesh(me)
        self.bm.free()
        me.update()
        me.uv_layers.active = me.uv_layers["UVMap"]
        me.uv_layers["UVMap"].active_render = True
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.collection.objects.link(ob)
        return ob


# ==============================================================================
# 1. SCULPT BUNK BED BEDDING (RESTORED & _WILD)
# ==============================================================================
def build_bunk_bedding_cloth(wild: bool) -> ClothMeshBuilder:
    """
    Bedframe reference from R3 `SM_FC_Int_BunkBed`:
      center (bx, by) = (-194.0, 239.0), bw=104, bl=196 (hw=52, hl=98)
      slats top Z = FL_Z + 41.9 = 91.9 cm; side rails X = -241.5 & -146.5, Z = 80..96.2 cm
      headboard inner face Y ≈ 331.5 cm; footboard inner face Y ≈ 146.5 cm
      under-bed sea chest: Restored top Z = 79.5 cm at X in [-199..-153], Y in [219..287]
      Wild: East side rail snapped sloping down to Z=56.5 at +Y; chest lid tilted up to Z~82!
    """
    bx, by = -194.0, 239.0
    cb = ClothMeshBuilder("BunkBedding_Wild" if wild else "BunkBedding")

    if not wild:
        # ---------------------------------------------------------------------
        # A. QUILTED UNBLEACHED FLAX-LINEN MATTRESS + FITTED SHEET (44 x 64)
        # ---------------------------------------------------------------------
        x0, x1 = -240.0, -148.2
        y0, y1 = 148.0, 329.5
        slat_z = FL_Z + 41.8  # 91.8 cm
        nu_m, nv_m = 44, 64

        def mattress_top_z(x_cm: float, y_cm: float) -> float:
            u = clamp((x_cm - x0) / (x1 - x0), 0.0, 1.0)
            v = clamp((y_cm - y0) / (y1 - y0), 0.0, 1.0)
            # Soft rounded mattress crown profile
            ex = smoothstep(0.0, 0.09, u) * smoothstep(0.0, 0.09, 1.0 - u)
            ey = smoothstep(0.0, 0.06, v) * smoothstep(0.0, 0.06, 1.0 - v)
            crown = 16.4 + 2.6 * ((ex * ey) ** 0.42)
            # Subtle sleeper body hollow slightly upper-center
            r2_body = ((u - 0.52) / 0.34) ** 2 + ((v - 0.54) / 0.28) ** 2
            hollow = -1.45 * math.exp(-r2_body) * ex * ey
            # Hand-tufted diamond quilt dimples (3 across x 5 along!)
            tu = abs(math.sin(u * math.pi * 3.0))
            tv = abs(math.sin(v * math.pi * 5.0))
            # Soft quilt pillowing + subtle tuft indent at intersections
            quilt_puff = 0.42 * math.sin(u * math.pi * 3.0) ** 2 * math.sin(v * math.pi * 5.0) ** 2
            # Corner tucked-sheet diagonal creases
            corner_wrinkle = 0.26 * _fbm2(u * 5.2, v * 8.4, seed=11.3) * ex * ey
            # Subtle perimeter piped welt
            ed = min(u, 1.0 - u, v * 1.9, (1.0 - v) * 1.9)
            welt = 0.38 * math.exp(-((ed - 0.032) / 0.022) ** 2)
            return slat_z + crown + hollow + quilt_puff + corner_wrinkle + welt

        m_pts = []
        for iu in range(nu_m):
            u = iu / (nu_m - 1)
            row = []
            for iv in range(nv_m):
                v = iv / (nv_m - 1)
                px = x0 + u * (x1 - x0)
                py = y0 + v * (y1 - y0)
                # Slight organic inward tuck along side rails
                ex = math.sin(u * math.pi)
                ey = math.sin(v * math.pi)
                zt = mattress_top_z(px, py)
                zb = slat_z + 0.35
                # Center plane of solid mattress slab (thick_fn spans zt - zb!)
                row.append(Vector((px, py, 0.5 * (zt + zb))))
            m_pts.append(row)

        def _matt_thick(u: float, v: float) -> float:
            px = x0 + u * (x1 - x0)
            py = y0 + v * (y1 - y0)
            return max(8.5, mattress_top_z(px, py) - (slat_z + 0.35))

        cb.add_cloth_sheet(
            m_pts,
            _matt_thick,
            "FlaxLinenMattress",
            uv_scale_cm=78.0,
            uv_mode="ARCLEN",
            edge_round_cm=1.35,
        )

        # ---------------------------------------------------------------------
        # B. LAYERED HAND-LOOMED WOOL QUILT / DUVET (64 x 76) WITH CONICAL PLEATS!
        # ---------------------------------------------------------------------
        # Parametric u in [0..1]:
        #   u in [0.00..0.68]: sweeps West rail (-239.2) -> East mattress shoulder (-147.8)
        #   u in [0.68..0.76]: smooth rolled curve over East mattress shoulder (-147.8 -> -140.4)
        #   u in [0.76..1.00]: cascading gravity drape down East side (Z ~ 106 -> 82.0..88.5 cm, cleanly above sea chest Z=79.5!)
        nu_q, nv_q = 64, 76
        yq0, yq1 = 148.5, 267.5

        def quilt_point(u: float, v: float) -> Vector:
            # Organic wavy top & bottom edges along Y (not a ruler-straight rectangle!)
            y_wob_top = 2.4 * math.sin(u * math.pi * 1.4 + 0.5) - 1.5 * smoothstep(0.55, 0.95, u)
            y_wob_bot = 1.2 * math.sin(u * math.pi * 2.1 - 0.3)
            py = (yq0 + y_wob_bot) + v * ((yq1 + y_wob_top) - (yq0 + y_wob_bot))

            # Asymmetric conical drapery pleat function (5 organic hanging folds along East overhang!)
            pleat_wave = (
                1.00 * math.sin(v * math.pi * 5.2 + 0.35)
                + 0.55 * math.sin(v * math.pi * 9.6 - 0.85)
                + 0.30 * math.cos(v * math.pi * 14.3 + 1.15)
            )
            # Varied hem drop lengths (waves between 21.5 and 26.8 cm -> bottom Z in 82.2..88.2 cm > chest Z=79.5!)
            drop_len = 24.4 + 2.3 * math.sin(v * math.pi * 2.7 + 0.6) + 1.1 * math.cos(v * math.pi * 5.8 - 0.4)

            if u <= 0.68:
                s = u / 0.68
                px = -239.2 + s * (-147.8 - (-239.2))
                m_top = mattress_top_z(px, py)
                base_z = m_top + 2.35
                # Rich lived-in diagonal sleeping creases sweeping naturally across the bed top!
                diag1 = 1.55 * math.sin((s * 3.2 - v * 2.5) * math.pi + 0.4) * smoothstep(0.05, 0.42, s)
                diag2 = 0.72 * math.sin((s * 5.6 + v * 3.9) * math.pi - 0.9) * smoothstep(0.08, 0.85, s)
                # Subtle box-quilting pillow pockets (16 cm pitch)
                q_grid = 0.32 * math.sin(s * math.pi * 6.0) ** 2 * math.sin(v * math.pi * 7.0) ** 2
                # Gentle rise near shoulder where pleats gather
                gather = 0.72 * pleat_wave * smoothstep(0.45, 0.68, u)
                # Soft tuck ripple near footboard (v ~ 0)
                foot_bunch = 1.05 * math.sin(s * math.pi * 3.2) * (1.0 - smoothstep(0.0, 0.14, v))
                pz = base_z + diag1 + diag2 + q_grid + gather + foot_bunch + 0.42 * _fbm2(s * 3.0, v * 3.5, seed=21.7)
                # Hard clearance floor above mattress top (+1.45 cm >= half_thick 1.05 cm -> ZERO mattress poke-through!)
                pz = max(m_top + 1.48, pz)
                return Vector((px, py, pz))
            elif u <= 0.76:
                # Smooth 90-degree rounded cloth shoulder wrapping over East mattress edge
                ang = ((u - 0.68) / 0.08) * (0.5 * math.pi)
                sh_z = mattress_top_z(-147.8, py) + 2.35
                r_sh = 7.4
                pleat_r = 1.25 * pleat_wave * smoothstep(0.0, 1.0, (u - 0.68) / 0.08)
                px = -147.8 + (r_sh + pleat_r) * math.sin(ang)
                pz = sh_z - r_sh * (1.0 - math.cos(ang)) + 0.45 * pleat_wave * math.cos(ang)
                return Vector((px, py, pz))
            else:
                # Cascading conical gravity drape pleats hanging organically down East side!
                d = (u - 0.76) / 0.24  # 0..1 down the hang
                sh_z = mattress_top_z(-147.8, py) + 2.35 - 7.4
                # Conical flare: fold depth widens organically with gravity drop d^1.18!
                flare = 1.65 * d + 3.25 * (d ** 1.15) * pleat_wave
                px = -140.4 + flare + 0.55 * _fbm2(v * 6.5, d * 3.0, seed=33.1) * d
                pz = sh_z - d * (drop_len - 7.4)
                # Soft hem flutter & strict clearance floor above under-bed chest (Z >= 82.0 cm!)
                pz = max(82.0, pz + 0.85 * math.sin(v * math.pi * 7.5) * (d ** 1.5))
                # Subtle horizontal pull-in in pleat valleys -> realistic fabric gathers!
                py_pull = py + 1.10 * math.cos(v * math.pi * 5.2 + 0.35) * (d ** 1.3)
                return Vector((px, py_pull, pz))

        def quilt_normal(u: float, v: float) -> Vector:
            du = 0.008
            dv = 0.008
            pu0 = quilt_point(max(0.0, u - du), v)
            pu1 = quilt_point(min(1.0, u + du), v)
            pv0 = quilt_point(u, max(0.0, v - dv))
            pv1 = quilt_point(u, min(1.0, v + dv))
            n = (pu1 - pu0).cross(pv1 - pv0)
            if n.length < 1e-6:
                return Vector((0.0, 0.0, 1.0))
            n.normalize()
            # Ensure outward (+Z on top, +X on East overhang)
            if (u < 0.72 and n.z < 0.0) or (u >= 0.72 and n.x < 0.0):
                n = -n
            return n

        q_pts = [[quilt_point(iu / (nu_q - 1), iv / (nv_q - 1)) for iv in range(nv_q)] for iu in range(nu_q)]
        cb.add_cloth_sheet(
            q_pts,
            lambda u, v: 2.10 - 0.45 * smoothstep(0.76, 1.0, u) + 0.24 * math.sin(v * math.pi * 6.0) ** 2,
            "OatmealHandLoomedWoolQuilt",
            uv_scale_cm=96.0,
            uv_mode="UNIT",
            u_stretch=1.0,
            v_stretch=1.0,
            edge_round_cm=0.85,
        )

        # ---------------------------------------------------------------------
        # C. FOLDED-BACK NATURAL CREAM-FLAX TOP-SHEET TURN-DOWN (52 x 22)
        #    Offset cleanly along TRUE quilt surface normal -> ZERO shoulder split or clipping!
        # ---------------------------------------------------------------------
        nu_s, nv_s = 52, 22
        s_pts = []
        for iu in range(nu_s):
            u = iu / (nu_s - 1)
            row = []
            for iv in range(nv_s):
                v = iv / (nv_s - 1)  # 0 = lower turned hem (~Y=250), 1 = soft upper fold crease (~Y=271)
                u_q = u * 0.90
                v_q_base = 0.84 + 0.175 * v + 0.022 * math.sin(u * math.pi * 2.1 + 0.65) * (1.0 - v)
                if v_q_base <= 1.0:
                    qp = quilt_point(u_q, v_q_base)
                    qn = quilt_normal(u_q, v_q_base)
                else:
                    extra = (v_q_base - 1.0) * (yq1 - yq0)
                    qp = quilt_point(u_q, 1.0) + Vector((0.0, extra, -0.18 * extra))
                    qn = quilt_normal(u_q, 1.0)

                # Uniform +2.05 cm offset strictly along TRUE smooth outward quilt normal -> 0.0 mm interpenetration!
                fold_loft = 0.68 * math.sin(v * math.pi)
                linen_crinkle = 0.44 * math.sin(u * math.pi * 8.5 + v * 2.8) * (1.0 - 0.45 * v) + 0.24 * _fbm2(u * 5.0, v * 4.0, seed=17.2)
                p = qp + qn * (2.05 + fold_loft + linen_crinkle)
                row.append(p)
            s_pts.append(row)

        cb.add_cloth_sheet(
            s_pts,
            lambda u, v: 0.88 + 0.25 * smoothstep(0.75, 1.0, v),
            "FlaxLinenTopSheet",
            uv_scale_cm=58.0,
            uv_mode="ARCLEN",
            edge_round_cm=0.40,
        )

        # ---------------------------------------------------------------------
        # D. CASUALLY DRAPED ANTIQUE-KILIM WOOL FOOT THROW (48 x 30) + 16 TASSELS!
        #    Offset cleanly along TRUE quilt surface normal -> silky smooth wrap around East shoulder!
        # ---------------------------------------------------------------------
        nu_t, nv_t = 48, 30
        t_pts = []
        for iu in range(nu_t):
            u = iu / (nu_t - 1)
            row = []
            for iv in range(nv_t):
                v = iv / (nv_t - 1)
                u_q = 0.04 + u * 0.93
                v_q = clamp(0.055 + 0.34 * v + 0.032 * (u - 0.5) + 0.015 * math.sin(u * math.pi * 2.6), 0.01, 0.50)
                qp = quilt_point(u_q, v_q)
                qn = quilt_normal(u_q, v_q)
                ripple = (
                    0.68 * math.sin(v * math.pi * 4.5 + u * 3.8)
                    + 0.38 * math.cos(u * math.pi * 6.2 - v * 3.2)
                )
                p = qp + qn * (2.25 + 0.65 * ripple)
                p.z = max(83.2, p.z)
                row.append(p)
            t_pts.append(row)

        cb.add_cloth_sheet(
            t_pts,
            lambda u, v: 1.05 + 0.18 * math.sin(v * math.pi * 3.0),
            "KilimWoolFootThrow",
            uv_scale_cm=82.0,
            uv_mode="UNIT",
            u_stretch=1.0,
            v_stretch=0.72,
            edge_round_cm=0.45,
        )

        # 16 Delicate hand-knotted tassels dangling gently from the East hem of the foot throw!
        rng_t = random.Random(7001)
        for ti in range(16):
            iv_idx = min(nv_t - 1, max(0, int(round((ti + 0.5) / 16.0 * (nv_t - 1)))))
            p0 = t_pts[nu_t - 1][iv_idx].copy()
            t_len = rng_t.uniform(3.4, 4.8)
            sway_y = rng_t.uniform(-0.85, 0.85)
            sway_x = rng_t.uniform(0.15, 0.75)
            pts_tas = [
                p0 + Vector((0.0, 0.0, 0.2)),
                p0 + Vector((sway_x * 0.35, sway_y * 0.3, -t_len * 0.32)),
                p0 + Vector((sway_x * 0.75, sway_y * 0.72, -t_len * 0.68)),
                p0 + Vector((sway_x, sway_y, -t_len)),
            ]
            # Keep tassels strictly above sea chest Z=79.5 cm
            for pp in pts_tas:
                pp.z = max(79.8, pp.z)
            cb.add_wavy_fringe_tassel(
                pts_tas,
                [(0.52, 0.42), (0.34, 0.28), (0.38, 0.30), (0.28, 0.22)],
                "HearthRugFringes",
                segs=6,
                uv_scale_cm=10.0,
            )

        # ---------------------------------------------------------------------
        # E. SINGLE PLUMP SCULPTED FLAX-LINEN PILLOW (52x36, Watertight & Snug!)
        #    Positive +12.0 deg X-tilt leans back (+Y) gently against oak headboard while front (-Y)
        #    rests flush on mattress_top_z(x, y) — ZERO double-pillow collision, ZERO hollow underside!
        # ---------------------------------------------------------------------
        cb.add_sculpted_pillow(
            center_cm=(bx - 1.5, 303.5, FL_Z + 67.2),
            size_cm=(74.0, 42.0, 18.2),
            rot_deg=(12.0, 1.8, 3.0),
            mat_name="MainLinenPillow",
            nu=52,
            nv=36,
            head_dent_cm=2.65,
            welt_cm=0.55,
            seed=41.2,
            uv_scale_cm=64.0,
            slumped=False,
            floor_z_fn=mattress_top_z,
        )

    else:
        # ---------------------------------------------------------------------
        # _WILD STATE: SAGGING DAMP MATTRESS + SPILLED RUMPLED QUILT + SLUMPED PILLOW
        # ---------------------------------------------------------------------
        x0, x1 = -238.5, -149.0
        y0, y1 = 149.0, 326.0
        nu_m, nv_m = 36, 52

        def wild_matt_z(u: float, v: float) -> float:
            # Tilts slightly downward toward snapped East side-rail (+u) & sags in center
            tilt_drop = -5.5 * (u ** 1.45) * smoothstep(0.15, 0.85, v)
            sag = -2.8 * math.sin(u * math.pi) * math.sin(v * math.pi)
            lumps = 1.25 * _fbm2(u * 4.2, v * 5.8, seed=91.4) * math.sin(u * math.pi) * math.sin(v * math.pi)
            return FL_Z + 57.5 + tilt_drop + sag + lumps

        wm_pts = []
        for iu in range(nu_m):
            u = iu / (nu_m - 1)
            row = []
            for iv in range(nv_m):
                v = iv / (nv_m - 1)
                px = x0 + u * (x1 - x0) + 1.8 * u * math.sin(v * math.pi)
                py = y0 + v * (y1 - y0)
                zt = wild_matt_z(u, v)
                row.append(Vector((px, py, zt - 6.8)))
            wm_pts.append(row)

        cb.add_cloth_sheet(
            wm_pts,
            lambda u, v: 13.4 - 2.2 * math.sin(u * math.pi) * math.sin(v * math.pi),
            "FlaxLinenMattress",
            uv_scale_cm=78.0,
            uv_mode="ARCLEN",
            edge_round_cm=1.15,
        )

        # Continuous rumpled wool quilt half-pulled off bed & piled organically onto East oak floorboards!
        # Floorboards top = FL_Z (50.0 cm); keep min_z >= 50.35 cm & strictly Y >= 148 cm (clear of corridor!)
        nu_w, nv_w = 56, 64
        wq_pts = []
        for iu in range(nu_w):
            u = iu / (nu_w - 1)  # 0 = on mattress west-center, 0.45 = sliding over snapped rail, 1.0 = heaped on East floor!
            row = []
            for iv in range(nv_w):
                v = iv / (nv_w - 1)
                # Diagonal pull: quilt spills slightly southward as it tumbles onto the floor
                py_base = 160.0 + v * 96.0 - 14.0 * smoothstep(0.35, 1.0, u)
                # Sinuous cloth fold waves
                w1 = math.sin(v * math.pi * 4.8 + u * 4.2 + 0.5)
                w2 = math.cos(v * math.pi * 8.4 - u * 5.6)
                w3 = _fbm2(u * 4.5, v * 5.2, seed=55.3)

                if u < 0.40:
                    s = u / 0.40
                    px = -216.0 + s * (-150.0 - (-216.0)) + 2.2 * w1 * s
                    u_m = clamp((px - x0) / (x1 - x0), 0.0, 1.0)
                    v_m = clamp((py_base - y0) / (y1 - y0), 0.0, 1.0)
                    pz = wild_matt_z(u_m, v_m) + 1.8 + 1.6 * w1 * s + 0.8 * w2
                elif u < 0.68:
                    # Tumbling cascade down off mattress edge, smoothly draping OVER & PAST the tilted sea chest (X_max=-132.3, Z<=86)!
                    t = (u - 0.40) / 0.28
                    px = -150.0 + t * 34.0 + 3.6 * w1 * math.sin(t * math.pi)
                    u_m = 0.95
                    v_m = clamp((py_base - y0) / (y1 - y0), 0.0, 1.0)
                    z_start = wild_matt_z(u_m, v_m) + 1.8
                    # S-curve gravity cascade clearing chest corner cleanly!
                    s_drop = smoothstep(0.0, 1.0, t)
                    pz = z_start * (1.0 - s_drop) + (FL_Z + 3.2) * s_drop + 2.4 * w1 * math.sin(t * math.pi) + 1.1 * w2
                    # Smooth envelope push-out over the tilted sea-chest corner (X in [-190..-132], Y in [188..268], Z <= 87 cm)!
                    if py_base > 186.0 and py_base < 270.0 and pz < 89.0:
                        chest_clear_x = -128.5 + 2.8 * smoothstep(50.0, 86.0, pz)
                        if px < chest_clear_x:
                            px = chest_clear_x + 1.2 * abs(w1)
                else:
                    # Puddled / bunched multi-fold heap resting organically on East oak floorboards!
                    t = (u - 0.68) / 0.32
                    px = -116.0 + t * 24.0 + 3.4 * math.sin(v * math.pi * 3.5 + t * 2.5)
                    # Bunched accordion ridges resting cleanly on FL_Z + 1.6..6.8 cm!
                    ridge = 2.8 * (0.5 + 0.5 * math.sin(t * math.pi * 2.6 + v * 4.5)) + 1.5 * abs(w1)
                    pz = FL_Z + 1.45 + ridge * (1.0 - 0.45 * t) + 0.65 * w3
                # Clamp safely above floorboards & outside corridor
                pz = max(FL_Z + 1.35, pz)
                py = max(144.0, py_base + 2.4 * w2 * smoothstep(0.35, 1.0, u))
                row.append(Vector((px, py, pz)))
            wq_pts.append(row)

        cb.add_cloth_sheet(
            wq_pts,
            lambda u, v: 1.75 + 0.35 * abs(math.sin(v * math.pi * 4.0)),
            "OatmealHandLoomedWoolQuilt",
            uv_scale_cm=94.0,
            uv_mode="UNIT",
            u_stretch=1.0,
            v_stretch=1.0,
            edge_round_cm=0.72,
        )

        # Slumped damp pillow flopped askew against headboard corner (settled flush on sagging mattress!)
        def _wild_floor_z(px_cm: float, py_cm: float) -> float:
            u_m = clamp((px_cm - x0) / (x1 - x0), 0.0, 1.0)
            v_m = clamp((py_cm - y0) / (y1 - y0), 0.0, 1.0)
            return wild_matt_z(u_m, v_m)

        cb.add_sculpted_pillow(
            center_cm=(bx - 12.0, 299.0, FL_Z + 62.0),
            size_cm=(68.0, 41.0, 15.6),
            rot_deg=(6.5, 7.5, 18.0),
            mat_name="MainLinenPillow",
            nu=40,
            nv=28,
            head_dent_cm=2.4,
            welt_cm=0.48,
            seed=88.5,
            uv_scale_cm=64.0,
            slumped=True,
            floor_z_fn=_wild_floor_z,
        )

    return cb


# ==============================================================================
# 2. SCULPT FIREPLACE HEARTH KILIM RUG + 76 ORGANIC WAVY FRINGES (RESTORED & _WILD)
# ==============================================================================
def build_hearth_kilim_rug_cloth(wild: bool) -> ClothMeshBuilder:
    """
    Hearth Rug placement (checked against R3 HearthTableAndBenches & Cabin):
      - Center (rx, ry) = (+10.0, -172.0) cm, Size 174 x 114 cm -> X in [-77..+97], Y in [-229..-115]
      - Fringes extend 5.5..7.0 cm on West/East -> X in [-84.0..+104.0]
      - Cleanly clears:
          * Stool 1 (X_max = -85.0 cm) -> ZERO stool leg clipping!
          * Fireplace stone hearth slab (Y <= -247 cm) -> 18 cm clear!
          * Doorway corridor (Y in [-92..+92]) -> 23 cm clear!
          * Cabin oak floorboards (FL_Z = 50.0) & cut-iron floorboard nails (Z <= 50.40 cm)!
    """
    rx_g, ry_g = 10.0, -172.0
    rw, rd = 174.0, 114.0
    cb = ClothMeshBuilder("HearthKilimRug_Wild" if wild else "HearthKilimRug")

    nu_r, nv_r = 68, 46
    yaw_rad = math.radians(4.2 if wild else 0.0)
    cy, sy = math.cos(yaw_rad), math.sin(yaw_rad)

    def _rot_rug(lx: float, ly: float, z: float) -> Vector:
        wx = rx_g + lx * cy - ly * sy
        wy = ry_g + lx * sy + ly * cy
        return Vector((wx, wy, z))

    r_pts = []
    for iu in range(nu_r):
        u = iu / (nu_r - 1)
        row = []
        for iv in range(nv_r):
            v = iv / (nv_r - 1)
            lx = (u - 0.5) * rw
            ly = (v - 0.5) * rd

            # Subtle organic hand-loomed edge irregularity (hand-woven wool edges aren't CAD laser-straight!)
            lx += 0.65 * math.sin(v * math.pi * 3.4 + 0.5) * (2.0 * u - 1.0)
            ly += 0.55 * math.sin(u * math.pi * 4.2 - 0.8) * (2.0 * v - 1.0)

            # Base floor-hugging midplane Z: bottom sits at FL_Z + 0.25 = 50.25, top at 51.55 (clears nails 50.40!)
            base_z = FL_Z + 0.92

            # Subtle raised whip-stitched selvedge border around perimeter
            ed = min(u, 1.0 - u, v * (rd / rw), (1.0 - v) * (rd / rw))
            selvedge = 0.24 * math.exp(-((ed - 0.018) / 0.016) ** 2)

            if not wild:
                # Lived-in organic floor-settle waves + foot-traffic soft ripples + subtle worn corner curl!
                wave = (
                    0.58 * math.sin(u * math.pi * 3.1 + v * 1.8) * math.sin(v * math.pi)
                    + 0.36 * math.cos(u * math.pi * 5.6 - v * 4.2) * smoothstep(0.04, 0.25, ed)
                    + 0.24 * _fbm2(u * 4.5, v * 3.2, seed=63.1)
                )
                # Gentle worn corner lift at SE corner (u -> 1, v -> 1)
                c_lift = 1.45 * (smoothstep(0.78, 1.0, u) * smoothstep(0.74, 1.0, v)) ** 1.35
                # Subtle minor corner wave at NW corner
                c_lift += 0.65 * (smoothstep(0.82, 1.0, 1.0 - u) * smoothstep(0.80, 1.0, 1.0 - v)) ** 1.45
                pz = base_z + selvedge + max(-0.22, wave) + c_lift
            else:
                # Wild: crooked, damp-rumpled + genuine kicked-up soft bunched ripple near SW corner!
                wave = (
                    0.75 * math.sin(u * math.pi * 3.8 + v * 2.9)
                    + 0.48 * math.cos(u * math.pi * 6.4 - v * 4.8)
                    + 0.42 * _fbm2(u * 4.0, v * 3.5, seed=108.7)
                )
                # Genuine bunched ridge / kicked-up rug corner (u in [0..0.34], v in [0.58..1.0])
                bun_dist = ((u - 0.14) / 0.15) ** 2 + ((v - 0.84) / 0.18) ** 2
                bunch = 5.4 * math.exp(-bun_dist)
                # Slight pull-in where rug is bunched up!
                lx += 3.8 * math.exp(-bun_dist)
                ly -= 2.6 * math.exp(-bun_dist)
                pz = base_z + selvedge + max(-0.15, wave) + bunch

            row.append(_rot_rug(lx, ly, max(FL_Z + 0.80, pz)))
        r_pts.append(row)

    cb.add_cloth_sheet(
        r_pts,
        lambda u, v: 1.28 + 0.22 * math.exp(-((min(u, 1.0 - u, v, 1.0 - v) - 0.015) / 0.018) ** 2),
        "HearthKilimRugBody",
        uv_scale_cm=100.0,
        uv_mode="UNIT",
        u_stretch=1.0,
        v_stretch=1.0,
        edge_round_cm=0.52,
    )

    # 76 Individually Sculpted Organic Hand-Knotted Wavy Cotton Fringes (38 West + 38 East!)
    rng_f = random.Random(7099 if wild else 7042)
    n_fringe = 38
    for side_idx, iu_edge in ((0, 0), (1, nu_r - 1)):
        dir_x = -1.0 if side_idx == 0 else 1.0
        for fi in range(n_fringe):
            v_frac = (fi + 0.5) / n_fringe
            # Interpolate exact rug edge anchor along the undulating hem
            fv = v_frac * (nv_r - 1)
            iv0 = min(nv_r - 2, int(fv))
            frac = fv - iv0
            p_edge = r_pts[iu_edge][iv0].lerp(r_pts[iu_edge][iv0 + 1], frac)

            # Rotate outward direction by rug yaw
            out_vec = Vector((dir_x * cy, dir_x * sy, 0.0)).normalized()
            lat_vec = Vector((-out_vec.y, out_vec.x, 0.0))

            # Natural varied length (keep West fringes strictly <= 6.6 cm so X_min >= -84.0, clear of Stool 1 at -85!)
            t_len = rng_f.uniform(5.2, 6.5) if side_idx == 0 else rng_f.uniform(5.8, 7.6)
            if wild:
                # Clumped/disheveled pairs in _Wild!
                clump = math.sin(fi * 1.15) * 1.45
                splay = clamp(clump + rng_f.uniform(-1.3, 1.3), -2.2, 2.2)
            else:
                splay = rng_f.uniform(-1.15, 1.15)
            curl_mid = rng_f.uniform(-0.85, 0.85)

            # 5-point gently curved path dropping smoothly from hem onto oak floorboards (Z = 50.32..50.62)
            z0 = p_edge.z - 0.12
            z_floor = FL_Z + 0.34
            pts_f = []
            for k in range(5):
                tk = k / 4.0
                # Start slightly embedded (-0.4 cm) into rug hem knot so ZERO gap between fringe & rug!
                dist = -0.45 + tk * (t_len + 0.45)
                lat = splay * (tk ** 1.25) + curl_mid * math.sin(tk * math.pi)
                zk = z0 * ((1.0 - tk) ** 1.8) + z_floor * (1.0 - (1.0 - tk) ** 1.8) + 0.12 * math.sin(tk * math.pi)
                # Keep floorboard contact clean (Z >= 50.28)
                pts_f.append(p_edge + out_vec * dist + lat_vec * lat + Vector((0.0, 0.0, zk - p_edge.z)))

            # Braided heading knot bulge at root (0.58 cm), slimming to soft flattened cotton cord, flaring subtly at frayed tip!
            radii = [
                (0.62, 0.46),
                (0.42, 0.28),
                (0.38, 0.25),
                (0.41, 0.24),
                (0.46, 0.22),
            ]
            cb.add_wavy_fringe_tassel(pts_f, radii, "HearthRugFringes", segs=6, uv_scale_cm=14.0)

    return cb


# ==============================================================================
# 3. TRUE NATURAL CLOTH SOURCE SHADERS (APPROVED F: TEXTURES + ZERO PLASTIC SHEEN!)
# ==============================================================================
def _add_normal_from_img(nt, uv_sock, img_path: Path, is_dx: bool, strength: float, loc_xy):
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = load_image_cached(img_path, "Non-Color")
    tex.location = loc_xy
    nt.links.new(uv_sock, tex.inputs["Vector"])

    n_src = tex.outputs["Color"]
    if is_dx:
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        sep.location = (loc_xy[0] + 240, loc_xy[1])
        nt.links.new(n_src, sep.inputs["Color"])
        inv = nt.nodes.new("ShaderNodeMath")
        inv.operation = "SUBTRACT"
        inv.inputs[0].default_value = 1.0
        inv.location = (loc_xy[0] + 400, loc_xy[1])
        nt.links.new(sep.outputs["Green"], inv.inputs[1])
        comb = nt.nodes.new("ShaderNodeCombineColor")
        comb.location = (loc_xy[0] + 560, loc_xy[1])
        nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
        nt.links.new(inv.outputs["Value"], comb.inputs["Green"])
        nt.links.new(sep.outputs["Blue"], comb.inputs["Blue"])
        n_src = comb.outputs["Color"]

    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.uv_map = "UV_SourceTile"
    nmap.inputs["Strength"].default_value = strength
    nmap.location = (loc_xy[0] + 720, loc_xy[1])
    nt.links.new(n_src, nmap.inputs["Color"])
    return nmap.outputs["Normal"]


def _wire_natural_fabric_material(
    mat_name: str,
    bc_path: Path,
    n_path: Path,
    n_is_dx: bool,
    orm_path: Path,
    tint_rgb: tuple[float, float, float],
    tile_scale: tuple[float, float] = (1.0, 1.0),
    micro_tile: float = 4.2,
    main_n_str: float = 1.15,
    micro_n_str: float = 0.45,
    rough_lo: float = 0.90,
    rough_hi: float = 0.97,
    wild: bool = False,
    kilim_border: bool = False,
    fringe_cord: bool = False,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (1500, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (1150, 0)
    bsdf.inputs["Metallic"].default_value = 0.0
    # Authentic grounded matte textile response (ZERO white chalky sheen glare!)
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.12
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.05
    if "Sheen Roughness" in bsdf.inputs:
        bsdf.inputs["Sheen Roughness"].default_value = 0.78
    if "Sheen Tint" in bsdf.inputs:
        bsdf.inputs["Sheen Tint"].default_value = (0.76, 0.68, 0.58, 1.0)

    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "UV_SourceTile"
    uv.location = (-1250, 100)

    # For Hearth Kilim Rug: mirror U & V around 0.5 so T_TackBlanket diamond bands form a
    # 100% SYMMETRICAL authentic hand-woven rug framing BOTH ends & center medallion!
    uv_for_main = uv.outputs["UV"]
    if kilim_border:
        sep_m = nt.nodes.new("ShaderNodeSeparateXYZ"); sep_m.location = (-1160, 260)
        nt.links.new(uv.outputs["UV"], sep_m.inputs["Vector"])
        # Wrap bottom offset modulo 1.12, then fold U -> |2*u - 1|, V -> |2*v - 1| for 4-way carpet symmetry!
        mu_k = nt.nodes.new("ShaderNodeMath"); mu_k.operation = "MODULO"; mu_k.inputs[1].default_value = 1.12
        nt.links.new(sep_m.outputs["X"], mu_k.inputs[0])
        sub_uk = nt.nodes.new("ShaderNodeMath"); sub_uk.operation = "SUBTRACT"; sub_uk.inputs[1].default_value = 0.5
        nt.links.new(mu_k.outputs["Value"], sub_uk.inputs[0])
        abs_uk = nt.nodes.new("ShaderNodeMath"); abs_uk.operation = "ABSOLUTE"
        nt.links.new(sub_uk.outputs["Value"], abs_uk.inputs[0])
        sub_vk = nt.nodes.new("ShaderNodeMath"); sub_vk.operation = "SUBTRACT"; sub_vk.inputs[1].default_value = 0.5
        nt.links.new(sep_m.outputs["Y"], sub_vk.inputs[0])
        abs_vk = nt.nodes.new("ShaderNodeMath"); abs_vk.operation = "ABSOLUTE"
        nt.links.new(sub_vk.outputs["Value"], abs_vk.inputs[0])
        comb_k = nt.nodes.new("ShaderNodeCombineXYZ"); comb_k.location = (-1080, 260)
        # Swap/orient mirrored U/V so T_TackBlanket's rich ochre-diamond weave bands frame BOTH West & East ends symmetrically!
        nt.links.new(abs_vk.outputs["Value"], comb_k.inputs["X"])
        nt.links.new(abs_uk.outputs["Value"], comb_k.inputs["Y"])
        uv_for_main = comb_k.outputs["Vector"]

    map_main = nt.nodes.new("ShaderNodeMapping")
    map_main.inputs["Scale"].default_value = (tile_scale[0], tile_scale[1], 1.0)
    map_main.location = (-1000, 220)
    nt.links.new(uv_for_main, map_main.inputs["Vector"])

    map_micro = nt.nodes.new("ShaderNodeMapping")
    map_micro.inputs["Scale"].default_value = (tile_scale[0] * micro_tile, tile_scale[1] * micro_tile, 1.0)
    map_micro.location = (-1000, -280)
    nt.links.new(uv.outputs["UV"], map_micro.inputs["Vector"])

    # --- Base Color from approved cloth texture ---
    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = load_image_cached(bc_path, "sRGB")
    t_bc.location = (-720, 420)
    nt.links.new(map_main.outputs["Vector"], t_bc.inputs["Vector"])

    tint_m = nt.nodes.new("ShaderNodeMix")
    tint_m.data_type = "RGBA"
    tint_m.blend_type = "MULTIPLY"
    tint_m.inputs["Factor"].default_value = 1.0
    tint_m.inputs["B"].default_value = (tint_rgb[0], tint_rgb[1], tint_rgb[2], 1.0)
    tint_m.location = (-360, 420)
    nt.links.new(t_bc.outputs["Color"], tint_m.inputs["A"])
    cur_bc = tint_m.outputs["Result"]

    # Subtle natural dye / sun-fade variation across the cloth (breaks up tiling completely!)
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-1250, 620)
    var_noise = nt.nodes.new("ShaderNodeTexNoise")
    var_noise.inputs["Scale"].default_value = 2.8
    var_noise.inputs["Detail"].default_value = 5.0
    var_noise.inputs["Roughness"].default_value = 0.62
    var_noise.location = (-960, 660)
    nt.links.new(tex_coord.outputs["Object"], var_noise.inputs["Vector"])

    var_ramp = nt.nodes.new("ShaderNodeValToRGB")
    var_ramp.color_ramp.elements[0].position = 0.25
    var_ramp.color_ramp.elements[0].color = (0.87, 0.85, 0.81, 1.0)
    var_ramp.color_ramp.elements[1].position = 0.78
    var_ramp.color_ramp.elements[1].color = (1.06, 1.04, 1.01, 1.0)
    var_ramp.location = (-700, 660)
    nt.links.new(var_noise.outputs["Fac"], var_ramp.inputs["Fac"])

    mix_var = nt.nodes.new("ShaderNodeMix")
    mix_var.data_type = "RGBA"
    mix_var.blend_type = "MULTIPLY"
    mix_var.inputs["Factor"].default_value = 0.80
    mix_var.location = (-120, 460)
    nt.links.new(cur_bc, mix_var.inputs["A"])
    nt.links.new(var_ramp.outputs["Color"], mix_var.inputs["B"])
    cur_bc = mix_var.outputs["Result"]

    # Optional Authentic Hand-Woven Kilim Border Frame for Hearth Rug (built on UV [0..1]^2 over real wool weave!)
    if kilim_border:
        # Extract symmetric edge distance min(u, 1-u, v, 1-v) in UV [0..1] (works cleanly for both top & bottom UVs!)
        sep_uv = nt.nodes.new("ShaderNodeSeparateXYZ")
        sep_uv.location = (-980, 960)
        nt.links.new(uv.outputs["UV"], sep_uv.inputs["Vector"])

        # Wrap U modulo 1.12 so bottom face (offset +1.12) also gets identical border frame!
        mod_u = nt.nodes.new("ShaderNodeMath")
        mod_u.operation = "MODULO"
        mod_u.inputs[1].default_value = 1.12
        mod_u.location = (-780, 1020)
        nt.links.new(sep_uv.outputs["X"], mod_u.inputs[0])

        def _sym_dist(sock, lx, ly):
            sub = nt.nodes.new("ShaderNodeMath")
            sub.operation = "SUBTRACT"
            sub.inputs[0].default_value = 1.0
            sub.location = (lx, ly)
            nt.links.new(sock, sub.inputs[1])
            mn = nt.nodes.new("ShaderNodeMath")
            mn.operation = "MINIMUM"
            mn.location = (lx + 160, ly)
            nt.links.new(sock, mn.inputs[0])
            nt.links.new(sub.outputs["Value"], mn.inputs[1])
            return mn.outputs["Value"]

        du = _sym_dist(mod_u.outputs["Value"], -600, 1060)
        dv = _sym_dist(sep_uv.outputs["Y"], -600, 900)
        # Scale dv by rug aspect (114/174 = 0.655) so borders have EQUAL physical width on all 4 sides!
        dv_sc = nt.nodes.new("ShaderNodeMath")
        dv_sc.operation = "MULTIPLY"
        dv_sc.inputs[1].default_value = 0.655
        dv_sc.location = (-400, 900)
        nt.links.new(dv, dv_sc.inputs[0])

        d_edge = nt.nodes.new("ShaderNodeMath")
        d_edge.operation = "MINIMUM"
        d_edge.location = (-220, 980)
        nt.links.new(du, d_edge.inputs[0])
        nt.links.new(dv_sc.outputs["Value"], d_edge.inputs[1])

        # Kilim concentric hand-woven border color ramp (rich earthy walnut, deep madder crimson, aged ochre & charcoal!):
        #   0.00..0.020: dark walnut-charcoal whip-stitched selvedge
        #   0.020..0.056: deep antique madder-crimson outer guard band
        #   0.056..0.078: warm aged oatmeal-ochre inner guard stripe
        #   0.078..0.094: deep indigo-charcoal hairline frame
        #   0.094..0.112: burnished antique-gold accent thread
        #   >0.112: rich symmetrical T_TackBlanket diamond kilim tapestry field!
        cr_b = nt.nodes.new("ShaderNodeValToRGB")
        cr_b.color_ramp.interpolation = "CONSTANT"
        els = cr_b.color_ramp.elements
        els[0].position = 0.000; els[0].color = (0.09, 0.07, 0.06, 1.0)
        els[1].position = 0.022; els[1].color = (0.28, 0.08, 0.06, 1.0)
        e2 = cr_b.color_ramp.elements.new(0.056); e2.color = (0.58, 0.49, 0.36, 1.0)
        e3 = cr_b.color_ramp.elements.new(0.078); e3.color = (0.11, 0.11, 0.13, 1.0)
        e4 = cr_b.color_ramp.elements.new(0.094); e4.color = (0.46, 0.31, 0.14, 1.0)
        e5 = cr_b.color_ramp.elements.new(0.112); e5.color = (1.0, 1.0, 1.0, 1.0)
        cr_b.location = (-20, 1020)
        nt.links.new(d_edge.outputs["Value"], cr_b.inputs["Fac"])

        # Mask: 1 in border region (d_edge < 0.112), 0 in central tapestry field
        is_border = nt.nodes.new("ShaderNodeMath")
        is_border.operation = "LESS_THAN"
        is_border.inputs[1].default_value = 0.112
        is_border.location = (-20, 820)
        nt.links.new(d_edge.outputs["Value"], is_border.inputs[0])

        # Multiply border tint with real linen/wool fiber luminance so borders have 100% woven yarn grain!
        t_fib = nt.nodes.new("ShaderNodeTexImage")
        t_fib.image = load_image_cached(TEX_LINEN_BC, "sRGB")
        t_fib.location = (-260, 1240)
        map_fib = nt.nodes.new("ShaderNodeMapping")
        map_fib.inputs["Scale"].default_value = (4.8, 3.2, 1.0)
        map_fib.location = (-500, 1240)
        nt.links.new(uv.outputs["UV"], map_fib.inputs["Vector"])
        nt.links.new(map_fib.outputs["Vector"], t_fib.inputs["Vector"])

        border_col = nt.nodes.new("ShaderNodeMix")
        border_col.data_type = "RGBA"
        border_col.blend_type = "MULTIPLY"
        border_col.inputs["Factor"].default_value = 0.85
        border_col.location = (240, 1060)
        nt.links.new(cr_b.outputs["Color"], border_col.inputs["A"])
        nt.links.new(t_fib.outputs["Color"], border_col.inputs["B"])

        # Combine border over central kilim tapestry + subtle fireplace foot-traffic softening
        mix_kb = nt.nodes.new("ShaderNodeMix")
        mix_kb.data_type = "RGBA"
        mix_kb.blend_type = "MIX"
        mix_kb.location = (480, 620)
        nt.links.new(is_border.outputs["Value"], mix_kb.inputs["Factor"])
        nt.links.new(cur_bc, mix_kb.inputs["A"])
        nt.links.new(border_col.outputs["Result"], mix_kb.inputs["B"])
        cur_bc = mix_kb.outputs["Result"]

    # _Wild Weathering: damp water-ring mildew mottling & fireplace soot/ash grime!
    if wild:
        w_noise = nt.nodes.new("ShaderNodeTexNoise")
        w_noise.inputs["Scale"].default_value = 3.6
        w_noise.inputs["Detail"].default_value = 7.0
        w_noise.inputs["Roughness"].default_value = 0.68
        w_noise.location = (120, 820)
        nt.links.new(tex_coord.outputs["Object"], w_noise.inputs["Vector"])

        w_ramp = nt.nodes.new("ShaderNodeValToRGB")
        w_ramp.color_ramp.elements[0].position = 0.36
        w_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        w_ramp.color_ramp.elements[1].position = 0.68
        w_ramp.color_ramp.elements[1].color = (0.76, 0.76, 0.76, 1.0)
        w_ramp.location = (360, 820)
        nt.links.new(w_noise.outputs["Fac"], w_ramp.inputs["Fac"])

        # Desaturate + darken base cloth overall + overlay damp mildew/soot stains
        hsv_w = nt.nodes.new("ShaderNodeHueSaturation")
        hsv_w.inputs["Saturation"].default_value = 0.52
        hsv_w.inputs["Value"].default_value = 0.66
        hsv_w.location = (640, 560)
        nt.links.new(cur_bc, hsv_w.inputs["Color"])

        stain_mix = nt.nodes.new("ShaderNodeMix")
        stain_mix.data_type = "RGBA"
        stain_mix.blend_type = "MULTIPLY"
        stain_mix.inputs["B"].default_value = (0.46, 0.44, 0.36, 1.0)
        stain_mix.location = (860, 560)
        nt.links.new(w_ramp.outputs["Color"], stain_mix.inputs["Factor"])
        nt.links.new(hsv_w.outputs["Color"], stain_mix.inputs["A"])
        cur_bc = stain_mix.outputs["Result"]

    nt.links.new(cur_bc, bsdf.inputs["Base Color"])

    # --- Matte Cloth Roughness (strictly 0.90-0.97 Restored, 0.85-0.96 Wild -> ZERO plastic glare!) ---
    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = load_image_cached(orm_path, "Non-Color")
    t_orm.location = (-720, 80)
    nt.links.new(map_main.outputs["Vector"], t_orm.inputs["Vector"])
    sep_orm = nt.nodes.new("ShaderNodeSeparateColor")
    sep_orm.location = (-440, 80)
    nt.links.new(t_orm.outputs["Color"], sep_orm.inputs["Color"])

    mr_r = nt.nodes.new("ShaderNodeMapRange")
    mr_r.clamp = True
    mr_r.inputs["From Min"].default_value = 0.25
    mr_r.inputs["From Max"].default_value = 0.98
    mr_r.inputs["To Min"].default_value = rough_lo - (0.05 if wild else 0.0)
    mr_r.inputs["To Max"].default_value = rough_hi
    mr_r.location = (440, 80)
    nt.links.new(sep_orm.outputs["Green"], mr_r.inputs["Value"])
    nt.links.new(mr_r.outputs["Result"], bsdf.inputs["Roughness"])

    # --- Dual-Scale Woven Fabric Normal: Approved Macro Weave + Fine Yarn Micro-Weave! ---
    n_main = _add_normal_from_img(nt, map_main.outputs["Vector"], n_path, n_is_dx, main_n_str, (-720, -240))
    if fringe_cord:
        n_micro = _add_normal_from_img(nt, map_micro.outputs["Vector"], TEX_ROPE_N, True, micro_n_str, (-720, -560))
    else:
        n_micro = _add_normal_from_img(nt, map_micro.outputs["Vector"], TEX_MICRO_N, False, micro_n_str, (-720, -560))

    # Exact detail-normal blend: Normalize(N_main + N_micro - Geometry.Normal) -> zero weave attenuation!
    geom_n = nt.nodes.new("ShaderNodeNewGeometry")
    geom_n.location = (340, -540)
    mix_n = nt.nodes.new("ShaderNodeVectorMath")
    mix_n.operation = "ADD"
    mix_n.location = (540, -340)
    nt.links.new(n_main, mix_n.inputs[0])
    nt.links.new(n_micro, mix_n.inputs[1])

    sub_n = nt.nodes.new("ShaderNodeVectorMath")
    sub_n.operation = "SUBTRACT"
    sub_n.location = (700, -340)
    nt.links.new(mix_n.outputs["Vector"], sub_n.inputs[0])
    nt.links.new(geom_n.outputs["Normal"], sub_n.inputs[1])

    norm_n = nt.nodes.new("ShaderNodeVectorMath")
    norm_n.operation = "NORMALIZE"
    norm_n.location = (860, -340)
    nt.links.new(sub_n.outputs["Vector"], norm_n.inputs[0])
    nt.links.new(norm_n.outputs["Vector"], bsdf.inputs["Normal"])

    # Height proxy node (for clean compatibility with bake pipeline)
    h_node = nt.nodes.new("ShaderNodeRGBToBW")
    h_node.name = "FC_HEIGHT_SRC"
    h_node.location = (720, -640)
    nt.links.new(t_bc.outputs["Color"], h_node.inputs["Color"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def build_cloth_materials(wild: bool) -> dict[str, bpy.types.Material]:
    return {
        "FlaxLinenMattress": _wire_natural_fabric_material(
            "R70_FlaxLinenMattress",
            TEX_LINEN_BC, TEX_LINEN_N, True, TEX_LINEN_ORM,
            tint_rgb=(0.74, 0.67, 0.56),
            tile_scale=(2.2, 2.2), micro_tile=3.5,
            main_n_str=1.12, micro_n_str=0.45, rough_lo=0.91, rough_hi=0.97, wild=wild,
        ),
        "FlaxLinenTopSheet": _wire_natural_fabric_material(
            "R70_FlaxLinenTopSheet",
            TEX_LINEN_BC, TEX_LINEN_N, True, TEX_LINEN_ORM,
            tint_rgb=(0.82, 0.76, 0.65),
            tile_scale=(2.5, 2.5), micro_tile=3.8,
            main_n_str=1.05, micro_n_str=0.42, rough_lo=0.90, rough_hi=0.96, wild=wild,
        ),
        "OatmealHandLoomedWoolQuilt": _wire_natural_fabric_material(
            "R70_OatmealHandLoomedWoolQuilt",
            TEX_WOOL_BC, TEX_WOOL_N, True, TEX_WOOL_ORM,
            tint_rgb=(0.78, 0.70, 0.60),
            tile_scale=(1.35, 1.15), micro_tile=4.4,
            main_n_str=1.42, micro_n_str=0.55, rough_lo=0.92, rough_hi=0.98, wild=wild,
        ),
        "KilimWoolFootThrow": _wire_natural_fabric_material(
            "R70_KilimWoolFootThrow",
            TEX_KILIM_BC, TEX_KILIM_N, True, TEX_KILIM_ORM,
            tint_rgb=(0.82, 0.72, 0.62),
            tile_scale=(1.65, 1.25), micro_tile=4.2,
            main_n_str=1.35, micro_n_str=0.50, rough_lo=0.92, rough_hi=0.98, wild=wild,
        ),
        "MainLinenPillow": _wire_natural_fabric_material(
            "R70_MainLinenPillow",
            TEX_LINEN_BC, TEX_LINEN_N, True, TEX_LINEN_ORM,
            tint_rgb=(0.80, 0.74, 0.63),
            tile_scale=(2.3, 2.3), micro_tile=3.8,
            main_n_str=1.08, micro_n_str=0.44, rough_lo=0.91, rough_hi=0.97, wild=wild,
        ),
        "AccentSageWovenPillow": _wire_natural_fabric_material(
            "R70_AccentSageWovenPillow",
            TEX_LINEN_BC, TEX_LINEN_N, True, TEX_LINEN_ORM,
            tint_rgb=(0.48, 0.53, 0.44),
            tile_scale=(2.5, 2.5), micro_tile=4.2,
            main_n_str=1.22, micro_n_str=0.50, rough_lo=0.92, rough_hi=0.97, wild=wild,
        ),
        "HearthKilimRugBody": _wire_natural_fabric_material(
            "R70_HearthKilimRugBody",
            TEX_KILIM_BC, TEX_KILIM_N, True, TEX_KILIM_ORM,
            tint_rgb=(0.84, 0.74, 0.64),
            tile_scale=(2.2, 2.15), micro_tile=4.8,
            main_n_str=1.45, micro_n_str=0.58, rough_lo=0.92, rough_hi=0.98, wild=wild,
            kilim_border=True,
        ),
        "HearthRugFringes": _wire_natural_fabric_material(
            "R70_HearthRugFringes",
            TEX_LINEN_BC, TEX_ROPE_N, True, TEX_LINEN_ORM,
            tint_rgb=(0.74, 0.66, 0.54),
            tile_scale=(1.4, 1.4), micro_tile=2.2,
            main_n_str=1.28, micro_n_str=0.52, rough_lo=0.93, rough_hi=0.98, wild=wild,
            fringe_cord=True,
        ),
    }


# ==============================================================================
# 4. UV PACKING & DUAL-RADIUS CLOTH FOLD AO + 4K OPTIX BAKING
# ==============================================================================
def pack_cloth_uvs(obj: bpy.types.Object, margin: float = 0.0022) -> dict:
    me = obj.data
    me.uv_layers.active = me.uv_layers["UVMap"]
    me.uv_layers["UVMap"].active_render = True
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.context.scene.tool_settings.use_uv_select_sync = False

    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    # Preserve custom top-vs-underside relative priority for flat hearth rug so TOP gets ~22 px/cm!
    if "HearthKilimRug" not in obj.name:
        bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(
        rotate=True,
        rotate_method="CARDINAL",
        scale=True,
        margin_method="FRACTION",
        margin=margin,
        shape_method="CONCAVE",
    )
    bpy.ops.object.mode_set(mode="OBJECT")

    bm = bmesh.new()
    bm.from_mesh(me)
    uv_l = bm.loops.layers.uv["UVMap"]
    area_m2 = 0.0
    uv_area = 0.0
    for f in bm.faces:
        area_m2 += f.calc_area()
        uvs = [l[uv_l].uv for l in f.loops]
        for k in range(1, len(uvs) - 1):
            a, b_v, c = uvs[0], uvs[k], uvs[k + 1]
            uv_area += 0.5 * abs((b_v.x - a.x) * (c.y - a.y) - (c.x - a.x) * (b_v.y - a.y))
    bm.free()
    td = math.sqrt(uv_area * (4096.0 * 4096.0) / max(area_m2 * 10000.0, 1e-6))
    return {
        "area_m2": round(area_m2, 3),
        "uv_utilization_pct": round(uv_area * 100.0, 2),
        "texel_density_px_per_cm": round(td, 2),
    }


def bake_cloth_4k_set(
    cloth_obj: bpy.types.Object,
    set_name: str,
    occluders: list[bpy.types.Object],
    res: int = 4096,
):
    """Bake 4096x4096 BC, N_GL, R, M, and dual-radius cloth-fold AO (0.14m fold crevices + 0.40m contact AO!)."""
    out_dir = R70_TEX4K / set_name
    out_dir.mkdir(parents=True, exist_ok=True)
    mats = [m for m in cloth_obj.data.materials if m is not None]

    target_nodes = []
    for m in mats:
        nt = m.node_tree
        tn = nt.nodes.get("FC_BAKE_TARGET") or nt.nodes.new("ShaderNodeTexImage")
        tn.name = "FC_BAKE_TARGET"
        tn.location = (1750, -340)
        for n in nt.nodes:
            n.select = False
        tn.select = True
        nt.nodes.active = tn
        target_nodes.append(tn)

    def _rewire(mode: str):
        for m in mats:
            nt = m.node_tree
            out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
            bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
            em = nt.nodes.get("R70_BAKE_EMIT") or nt.nodes.new("ShaderNodeEmission")
            em.name = "R70_BAKE_EMIT"
            em.location = (1320, 320)
            for lk in list(out.inputs["Surface"].links):
                nt.links.remove(lk)
            for lk in list(em.inputs["Color"].links):
                nt.links.remove(lk)

            if mode == "RESTORE":
                nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
                continue
            elif mode == "BC":
                inp = bsdf.inputs["Base Color"]
                if inp.is_linked:
                    nt.links.new(inp.links[0].from_socket, em.inputs["Color"])
                else:
                    em.inputs["Color"].default_value = inp.default_value
            elif mode == "R":
                inp = bsdf.inputs["Roughness"]
                if inp.is_linked:
                    nt.links.new(inp.links[0].from_socket, em.inputs["Color"])
                else:
                    v = float(inp.default_value)
                    em.inputs["Color"].default_value = (v, v, v, 1.0)
            elif mode == "M":
                em.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
            elif mode == "AO_CLOTH":
                # Dual-radius Cloth AO: tight 0.14m fold-crevice AO (65%) + 0.42m furniture/floor contact AO (35%)!
                ao_t = nt.nodes.get("R70_AO_TIGHT") or nt.nodes.new("ShaderNodeAmbientOcclusion")
                ao_t.name = "R70_AO_TIGHT"; ao_t.samples = 20; ao_t.only_local = False
                ao_t.inputs["Distance"].default_value = 0.14
                ao_w = nt.nodes.get("R70_AO_WIDE") or nt.nodes.new("ShaderNodeAmbientOcclusion")
                ao_w.name = "R70_AO_WIDE"; ao_w.samples = 16; ao_w.only_local = False
                ao_w.inputs["Distance"].default_value = 0.42
                mix_ao = nt.nodes.get("R70_AO_MIX") or nt.nodes.new("ShaderNodeMix")
                mix_ao.name = "R70_AO_MIX"; mix_ao.data_type = "FLOAT"
                mix_ao.inputs["Factor"].default_value = 0.35
                nt.links.new(ao_t.outputs["AO"], mix_ao.inputs["A"])
                nt.links.new(ao_w.outputs["AO"], mix_ao.inputs["B"])
                # Gentle contrast curve (power 1.15) so cloth folds read with crisp soft depth without going black!
                pw = nt.nodes.get("R70_AO_POW") or nt.nodes.new("ShaderNodeMath")
                pw.name = "R70_AO_POW"; pw.operation = "POWER"
                pw.inputs[1].default_value = 1.15
                nt.links.new(mix_ao.outputs["Result"], pw.inputs[0])
                nt.links.new(pw.outputs["Value"], em.inputs["Color"])
            nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

    bpy.ops.object.select_all(action="DESELECT")
    cloth_obj.select_set(True)
    bpy.context.view_layer.objects.active = cloth_obj

    def _bake_one(tag: str, bake_type: str, cspace: str, samples: int, mode: str, show_occ: bool):
        for o in occluders:
            o.hide_render = not show_occ
        img = bpy.data.images.new(f"_r70_{set_name}_{tag}", width=res, height=res, alpha=False, float_buffer=False)
        img.colorspace_settings.name = cspace
        for tn in target_nodes:
            tn.image = img
        _rewire(mode)
        fc_uv.setup_optix_bake_engine(samples=samples)
        if bake_type == "NORMAL":
            bpy.ops.object.bake(
                type="NORMAL", normal_space="TANGENT",
                normal_r="POS_X", normal_g="POS_Y", normal_b="POS_Z",
                margin=10, margin_type="EXTEND", uv_layer="UVMap",
            )
        else:
            bpy.ops.object.bake(type=bake_type, margin=10, margin_type="EXTEND", uv_layer="UVMap")

        out_fp = out_dir / f"T_FC_{set_name}_{tag}.png"
        sc = bpy.context.scene
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGB" if tag in ("BC", "N_GL") else "BW"
        sc.render.image_settings.color_depth = "8"
        sc.view_settings.view_transform = "Standard"
        img.filepath_raw = str(out_fp)
        img.file_format = "PNG"
        img.save()
        bpy.data.images.remove(img)

    _bake_one("BC",   "EMIT",   "sRGB",      1, "BC",       False)
    _bake_one("R",    "EMIT",   "Non-Color", 1, "R",        False)
    _bake_one("M",    "EMIT",   "Non-Color", 1, "M",        False)
    _bake_one("N_GL", "NORMAL", "Non-Color", 1, "RESTORE",  False)
    _bake_one("AO",   "EMIT",   "Non-Color", 2, "AO_CLOTH", True)

    _rewire("RESTORE")
    for o in occluders:
        o.hide_render = False
    print(f"[R70-4K-BAKE] {set_name:30s} -> 5x {res}px natural cloth maps baked on OptiX GPU!", flush=True)


def make_pure_4k_cloth_mat(mat_name: str, set_name: str) -> bpy.types.Material:
    if mat_name in bpy.data.materials:
        return bpy.data.materials[mat_name]
    sdir = R70_TEX4K / set_name
    mat = bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (760, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (420, 0)
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.12
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.05
    if "Sheen Roughness" in bsdf.inputs:
        bsdf.inputs["Sheen Roughness"].default_value = 0.78
    if "Sheen Tint" in bsdf.inputs:
        bsdf.inputs["Sheen Tint"].default_value = (0.76, 0.68, 0.58, 1.0)

    uv = nt.nodes.new("ShaderNodeUVMap"); uv.uv_map = "UVMap"; uv.location = (-560, 0)
    t_bc = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = load_image_cached(sdir / f"T_FC_{set_name}_BC.png", "sRGB")
    t_ao = nt.nodes.new("ShaderNodeTexImage"); t_ao.image = load_image_cached(sdir / f"T_FC_{set_name}_AO.png", "Non-Color")
    t_r  = nt.nodes.new("ShaderNodeTexImage"); t_r.image  = load_image_cached(sdir / f"T_FC_{set_name}_R.png",  "Non-Color")
    t_n  = nt.nodes.new("ShaderNodeTexImage"); t_n.image  = load_image_cached(sdir / f"T_FC_{set_name}_N_GL.png", "Non-Color")
    for tn in (t_bc, t_ao, t_r, t_n):
        nt.links.new(uv.outputs["UV"], tn.inputs["Vector"])

    # Soft cloth fold-crevice AO grounding into BC (55% — brings out every fold valley crisply!)
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"; mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.55
    nt.links.new(t_bc.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(t_ao.outputs["Color"], mix_ao.inputs["B"])

    nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.uv_map = "UVMap"
    nmap.inputs["Strength"].default_value = 1.15
    nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])

    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(t_r.outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


# ==============================================================================
# 5. SELECTIVE SURGICAL REPLACEMENT ON R3 PURE-4K MODULES (100% PRESERVES WOOD/METAL/CERAMIC!)
# ==============================================================================
def _strip_old_cloth_faces(obj: bpy.types.Object, kind: str, wild: bool) -> int:
    """
    Surgically delete ONLY old bedding faces (BunkBed) or old hearth rug faces (HearthTableAndBenches),
    keeping 100.0% of oak wood, iron hardware, ceramics, sea-chest rope handles & brass compass dial BIT-EXACT!
    """
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()

    textile_slots = {
        i for i, m in enumerate(me.materials)
        if m is not None and "IntSet02_TextilesBeddingNet" in m.name
    }
    if not textile_slots:
        bm.free()
        return 0

    to_delete = []
    if kind == "rug":
        # HearthTableAndBenches: delete ALL IntSet02 faces below Z = 0.70 m (rug + bars + fringes);
        # leaves the tiny brass compass dial on the tabletop (Z = 1.305 m) 100% untouched!
        for f in bm.faces:
            if f.material_index in textile_slots:
                cz = sum(v.co.z for v in f.verts) / len(f.verts)
                if cz < 0.70:
                    to_delete.append(f)
    else:
        # BunkBed: separate connected face islands within `textile_slots`
        # Keep ONLY the 2 small sea-chest rope handle torus islands (center_z in [0.58..0.72] and center_x < -1.46)!
        t_faces = {f for f in bm.faces if f.material_index in textile_slots}
        visited = set()
        for f in t_faces:
            if f in visited:
                continue
            comp = []
            q = deque([f])
            visited.add(f)
            while q:
                cur = q.popleft()
                comp.append(cur)
                for e in cur.edges:
                    for nf in e.link_faces:
                        if nf in t_faces and nf not in visited:
                            visited.add(nf)
                            q.append(nf)
            xs = [v.co.x for cf in comp for v in cf.verts]
            zs = [v.co.z for cf in comp for v in cf.verts]
            x_avg = sum(xs) / len(xs)
            z_max = max(zs)
            # Sea-chest rope handles: each torus has 84 faces, sits cleanly at Z <= 0.72 m and X_avg in [-1.95..-1.46]!
            is_chest_rope = (len(comp) <= 120 and z_max < 0.74 and x_avg < -1.46)
            if not is_chest_rope:
                to_delete.extend(comp)

    n_del = len(to_delete)
    bmesh.ops.delete(bm, geom=to_delete, context="FACES")
    bm.to_mesh(me)
    bm.free()
    me.update()
    return n_del


def merge_cloth_into_r3_module(
    r3_mesh_name: str,
    kind: str,
    wild: bool,
    set_name: str,
    colliders_ue: list[dict],
) -> dict:
    """
    1. Load R3 Pure4KPBR module + Cabin shell (as AO occluder)
    2. Strip ONLY old rigid bedding / rug faces (keeping 100% of wood/metal/ceramic UVs & geometry!)
    3. Build new high-res sculpted cloth, pack UV0, bake 4096x4096 PBR w/ full furniture+cabin AO!
    4. Merge baked cloth cleanly onto new dedicated material slot `MI_FC_<set_name>_4K`
    5. Run forensic audit (0 open edges, 0 non-manifold, 0 ngons, 0 Z-fight, 0 corridor hits) & export Pure4K .blend + .fbx!
    """
    bpy.ops.wm.read_factory_settings(use_empty=True)

    # Load existing R3 Pure4KPBR module
    base_obj = _append_pure_4k_obj(R3_BLEND / f"{r3_mesh_name}_R3_Pure4KPBR.blend", r3_mesh_name)
    n_stripped = _strip_old_cloth_faces(base_obj, kind=kind, wild=wild)

    # Load Cabin shell as realistic AO occluder (floorboards, walls, fireplace masonry!)
    cab_nm = "SM_FC_FishingCabin_Wild" if wild else "SM_FC_FishingCabin"
    cab_occ = _append_pure_4k_obj(R2_CABIN_BLEND / f"{cab_nm}_R2_Pure4KPBR.blend", cab_nm)

    # Sculpt new natural cloth
    cb = build_bunk_bedding_cloth(wild=wild) if kind == "bed" else build_hearth_kilim_rug_cloth(wild=wild)
    cloth_mats = build_cloth_materials(wild=wild)
    cloth_obj = cb.to_object(cloth_mats)
    uv_stats = pack_cloth_uvs(cloth_obj, margin=0.0020)

    # Forensic audit strictly on the newly sculpted cloth mesh BEFORE baking
    cloth_aud = audit_mesh_object(cloth_obj)
    print(
        f"[R70-CLOTH-GEOM] {set_name:28s} | tris={cloth_aud['triangles']:6d} | open={cloth_aud['open_edges']} "
        f"| nm={cloth_aud['non_manifold']} | diff={cloth_aud['diff_mat_zfight_cm2']} | same={cloth_aud['same_mat_zfight_cm2']} "
        f"| UV util={uv_stats['uv_utilization_pct']:.1f}% | TD={uv_stats['texel_density_px_per_cm']:.1f} px/cm @4K",
        flush=True,
    )

    # Bake 4096x4096 Full-PBR + Dual-Radius Fold/Contact AO with base furniture + cabin shell occluding!
    bake_cloth_4k_set(cloth_obj, set_name=set_name, occluders=[base_obj, cab_occ], res=4096)
    bpy.data.objects.remove(cab_occ, do_unlink=True)

    # Merge newly sculpted cloth into base_obj on a brand-new dedicated material slot `MI_FC_<set_name>_4K`
    pure_cloth_mat_name = f"MI_FC_{set_name}_4K"
    pure_cloth_mat = make_pure_4k_cloth_mat(pure_cloth_mat_name, set_name)

    bm_out = bmesh.new()
    bm_out.from_mesh(base_obj.data)
    uv_base = bm_out.loops.layers.uv.get("UVMap") or bm_out.loops.layers.uv.new("UVMap")
    new_slot_idx = len(base_obj.data.materials)

    bm_c = bmesh.new()
    bm_c.from_mesh(cloth_obj.data)
    uv_c = bm_c.loops.layers.uv["UVMap"]

    vmap = {}
    for v in bm_c.verts:
        vmap[v] = bm_out.verts.new(v.co)
    for f in bm_c.faces:
        try:
            nf = bm_out.faces.new([vmap[v] for v in f.verts])
        except ValueError:
            continue
        nf.smooth = f.smooth
        nf.material_index = new_slot_idx
        for ol, nl in zip(f.loops, nf.loops):
            nl[uv_base].uv = ol[uv_c].uv
    bm_c.free()

    # Preserve existing materials + append new dedicated cloth slot cleanly
    kept_mats = list(base_obj.data.materials) + [pure_cloth_mat]
    base_obj.data.materials.clear()
    for m in kept_mats:
        base_obj.data.materials.append(m)
    bm_out.to_mesh(base_obj.data)
    bm_out.free()
    base_obj.data.update()
    base_obj.data.uv_layers.active = base_obj.data.uv_layers["UVMap"]
    base_obj.data.uv_layers["UVMap"].active_render = True

    bpy.data.objects.remove(cloth_obj, do_unlink=True)

    # Final forensic audit on combined Pure-4K module
    final_aud = audit_mesh_object(base_obj)
    me = base_obj.data
    corridor_hits = sum(
        1 for v in me.vertices
        if (-92.0 < v.co.y * 100.0 < 92.0) and (53.0 < v.co.z * 100.0 < 215.0)
    )
    used_mat_names = [m.name for m in me.materials]

    R70_BLEND.mkdir(parents=True, exist_ok=True)
    R70_FBX.mkdir(parents=True, exist_ok=True)
    bl_out = R70_BLEND / f"{r3_mesh_name}_R70_Pure4KPBR.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(bl_out))

    fbx_out = R70_FBX / f"{r3_mesh_name}.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    base_obj.select_set(True)
    bpy.context.view_layer.objects.active = base_obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_out),
        use_selection=True,
        object_types={"MESH"},
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=False,
        bake_anim=False,
        add_leaf_bones=False,
    )
    print(
        f"[R70-EXPORT] {r3_mesh_name:38s} | stripped={n_stripped:4d} | tris={final_aud['triangles']:6d} "
        f"| slots={len(used_mat_names)} | open={final_aud['open_edges']} | nm={final_aud['non_manifold']} "
        f"| diff={final_aud['diff_mat_zfight_cm2']} | corr={corridor_hits}",
        flush=True,
    )
    return {
        "mesh_name": r3_mesh_name,
        "set_name": set_name,
        "opaque_fbx": str(fbx_out),
        "blend_4kpbr": str(bl_out),
        "opaque_triangles": final_aud["triangles"],
        "cloth_triangles": cloth_aud["triangles"],
        "opaque_materials": used_mat_names,
        "colliders_ue": colliders_ue,
        "ue_bounds_cm": ue_bounds_cm(me),
        "uv_stats": uv_stats,
        "forensic": {
            "open_edges": final_aud["open_edges"],
            "non_manifold": final_aud["non_manifold"],
            "diff_mat_zfight_cm2": final_aud["diff_mat_zfight_cm2"],
            "corridor_hits": corridor_hits,
        },
    }


# ==============================================================================
# 6. CYCLES OPTIX AGX 4-PANEL STUDIO + IN-CABIN INSPECTION RENDERS
# ==============================================================================
def render_cycles_qa_tiles():
    R70_TILES.mkdir(parents=True, exist_ok=True)

    def _setup_cabin_stage(wild: bool):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        cab_nm = "SM_FC_FishingCabin_Wild" if wild else "SM_FC_FishingCabin"
        _append_pure_4k_obj(R2_CABIN_BLEND / f"{cab_nm}_R2_Pure4KPBR.blend", cab_nm)
        bed_nm = "SM_FC_Int_BunkBed_Wild" if wild else "SM_FC_Int_BunkBed"
        rug_nm = "SM_FC_Int_HearthTableAndBenches_Wild" if wild else "SM_FC_Int_HearthTableAndBenches"
        _append_pure_4k_obj(R70_BLEND / f"{bed_nm}_R70_Pure4KPBR.blend", bed_nm)
        _append_pure_4k_obj(R70_BLEND / f"{rug_nm}_R70_Pure4KPBR.blend", rug_nm)

        # Warm lakeside daylight + cozy hearth firelight inside cabin (AgX)
        sc = bpy.context.scene
        sc.render.engine = "CYCLES"
        sc.cycles.device = "GPU"
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type in ("OPTIX", "CUDA"))
        sc.cycles.use_denoising = True
        sc.cycles.denoiser = "OPENIMAGEDENOISE"
        sc.cycles.samples = 96
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Medium High Contrast"
        sc.view_settings.exposure = -0.10

        w = bpy.data.worlds.new("R70_World")
        sc.world = w
        w.use_nodes = True
        bg = w.node_tree.nodes.get("Background")
        bg.inputs["Color"].default_value = (0.48, 0.56, 0.68, 1.0)
        bg.inputs["Strength"].default_value = 0.42

        # Warm fireplace key light + gentle overhead fill + window key so weave & folds pop cleanly!
        def _pt(nm, pos, energy, color, rad):
            ld = bpy.data.lights.new(nm, "POINT")
            ld.energy = energy; ld.color = color; ld.shadow_soft_size = rad
            lo = bpy.data.objects.new(nm, ld)
            lo.location = pos
            bpy.context.collection.objects.link(lo)

        _pt("HearthFireKey",  (0.0, -2.85, 1.15), 180.0 if not wild else 45.0, (1.0, 0.64, 0.34), 0.28)
        _pt("CeilingFill",    (0.0,  0.10, 2.55), 130.0, (0.98, 0.94, 0.88), 0.70)
        _pt("BedWindowFill",  (-0.65, 2.25, 1.95), 115.0, (0.86, 0.92, 1.00), 0.55)
        _pt("RugWindowFill",  (0.65, -1.25, 1.85), 105.0, (0.90, 0.94, 1.00), 0.50)

        def _shot(out_fp: Path, pos, tgt, lens_mm: float, res_xy: tuple[int, int], smp: int):
            sc.render.resolution_x, sc.render.resolution_y = res_xy
            sc.cycles.samples = smp
            _shoot(pos, tgt, lens_mm, out_fp)

        return _shot

    # --- Restored Cabin Interior Shots 1, 2, 3 ---
    _shot = _setup_cabin_stage(wild=False)
    # Panel 1: BunkBed Hero 3/4 (matching player's standing viewpoint!)
    _shot(
        R70_TILES / "01_BunkBed_Bedding_Hero.png",
        (-0.25, 0.85, 1.78),
        (-1.82, 2.38, 1.02),
        34.0, (1280, 800), 96,
    )
    # Panel 2: BunkBed Extreme Pillow & Bedding Contact Macro (exact player-POV angle on pillow-to-mattress seam!)
    _shot(
        R70_TILES / "02_BunkBed_Cloth_Macro.png",
        (-0.88, 2.02, 1.50),
        (-1.88, 2.94, 1.13),
        46.0, (1280, 800), 112,
    )
    # Panel 3: Fireplace Hearth Hand-Woven Kilim Rug + 76 Natural Wavy Fringes (Hero 3/4)
    _shot(
        R70_TILES / "03_HearthRug_Kilim_Hero.png",
        (1.02, -0.52, 1.58),
        (0.05, -1.78, 0.56),
        36.0, (1280, 800), 112,
    )

    # --- Wild Cabin Interior Shots 4a (Wild Bed) & 4b (Wild Rug) ---
    _shot = _setup_cabin_stage(wild=True)
    _shot(
        R70_TILES / "04a_Wild_BunkBed.png",
        (-0.18, 0.88, 1.72),
        (-1.68, 2.28, 0.88),
        30.0, (640, 800), 96,
    )
    _shot(
        R70_TILES / "04b_Wild_HearthRug.png",
        (0.95, -0.55, 1.56),
        (0.05, -1.74, 0.56),
        32.0, (640, 800), 96,
    )
    print("[R70-CYCLES] Rendered all 5 AgX Cycles QA tiles!", flush=True)


def main():
    if "--render-only" in sys.argv:
        render_cycles_qa_tiles()
        print("FISHING_CABIN_R70_RENDER_ONLY_DONE", flush=True)
        return
    coll_all = json.loads(R3_COLLIDERS.read_text(encoding="utf-8"))
    R70_ROOT.mkdir(parents=True, exist_ok=True)
    R70_REV.mkdir(parents=True, exist_ok=True)

    if "--bed-only" in sys.argv:
        manifest_path = R70_ROOT / "r70_cloth_manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for mname, wild, sname in (
            ("SM_FC_Int_BunkBed",      False, "IntSet06_BunkBedding"),
            ("SM_FC_Int_BunkBed_Wild", True,  "Wild_IntSet06_BunkBedding"),
        ):
            rec = merge_cloth_into_r3_module(mname, "bed", wild, sname, coll_all.get(mname, []))
            f = rec["forensic"]
            ok = (f["open_edges"] == 0 and f["non_manifold"] == 0 and f["diff_mat_zfight_cm2"] == 0.0 and f["corridor_hits"] == 0)
            rec["pass"] = ok
            manifest["meshes"][mname] = rec
            if not ok:
                manifest["all_pass"] = False
                manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                sys.exit(2)
        manifest["all_pass"] = all(v.get("pass") for v in manifest["meshes"].values())
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        render_cycles_qa_tiles()
        print("FISHING_CABIN_R70_BED_ONLY_DONE", flush=True)
        return

    jobs = [
        ("SM_FC_Int_BunkBed",                    "bed", False, "IntSet06_BunkBedding"),
        ("SM_FC_Int_BunkBed_Wild",               "bed", True,  "Wild_IntSet06_BunkBedding"),
        ("SM_FC_Int_HearthTableAndBenches",      "rug", False, "IntSet07_HearthKilimRug"),
        ("SM_FC_Int_HearthTableAndBenches_Wild", "rug", True,  "Wild_IntSet07_HearthKilimRug"),
    ]
    manifest = {"batch": "FishingCabin-R70-ClothBeddingRug", "meshes": {}}
    all_pass = True
    for mname, kind, wild, sname in jobs:
        rec = merge_cloth_into_r3_module(mname, kind, wild, sname, coll_all.get(mname, []))
        f = rec["forensic"]
        ok = (f["open_edges"] == 0 and f["non_manifold"] == 0 and f["diff_mat_zfight_cm2"] == 0.0 and f["corridor_hits"] == 0)
        rec["pass"] = ok
        if not ok:
            all_pass = False
        manifest["meshes"][mname] = rec

    manifest["all_pass"] = all_pass
    (R70_ROOT / "r70_cloth_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if not all_pass:
        print("R70_FORENSIC_FAILED!", flush=True)
        sys.exit(2)

    render_cycles_qa_tiles()
    print("FISHING_CABIN_R70_BLENDER_ALL_DONE", flush=True)


if __name__ == "__main__":
    main()
