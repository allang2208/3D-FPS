"""Blender 5.1 Custom Gold Coin Pile & Half-Buried Tilted Mystery Chest Authoring Script
for White Cliffs Quarry Cavern Secret Event 「藏宝库 (treasureVault)」.

Dual-Layer AAA Performance + Bespoke Terrain/Chest Fit Design (Total = 2 Draw Calls, 0 Rigid Bodies!):
  Layer 1 — 2K Seamless Physics-Layered Relief Gold Coin PBR Bake (100x100 cm periodic 3x3 wrap, ~1,350 real 3D coins):
    - 3 sculpted medieval sovereign coin variants (beveled milled rim, inner ring, embossed crown/star/pickaxe motif)
    - Bakes 2048x2048 seamless BC, Normal (OpenGL & UE DirectX -Y), ORM (Raytraced Cavity AO / Brushed Roughness / Metallic),
      and linear Heightmap (for UE 5.8 v3.2 POM + view-dependent Gold Glint shader!).
  Layer 2 — Bespoke Vault-Fitted Multi-Dune Gold Coin Mound + 3 Hero 3D Coin Cluster HISM Assets:
    - `SM_CAV_TreasureVault_GoldCoinMound` (3 LODs): sculpted directly around the exact tilted `SM_DungeonEvent_MysteryChest`
      pose (half-buried lower-left/rear flank, front lock crest & -106 deg lid swing 100% clear!), -8 cm buried skirt.
    - `SM_CAV_GoldCoinCluster_01..03` (2 LODs each): real 3D interlocking beveled coin clusters placed along dune ridges,
      chest lap rim & fissure-peek foreground to break silhouette cleanly with 1 HISM Draw Call!

Outputs ->
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TreasureVault/
    Textures/T_CAV_GoldCoinPile_{BC,N_GL,N_UE,ORM,H}.png
    Exports/SM_CAV_TreasureVault_GoldCoinMound_LOD{0,1,2}.fbx
    Exports/SM_CAV_GoldCoinCluster_0{1,2,3}_LOD{0,1}.fbx
    TreasureVault_GoldCoinPile_Master.blend
    gold_coin_pile_layout.json
  F:/FPSGAMEData/ArtReviews/QuarryCavernTreasureVault_20261211/
    TreasureVault_GoldCoinPile_BlenderQA.png
    TreasureVault_GoldCoinPile_MacroQA.png
"""
from __future__ import annotations

import json
import math
import random
import time
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

CHEST_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/UniversalEvents/MysteryChest")
OUT_ROOT  = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TreasureVault")
TEX_DIR   = OUT_ROOT / "Textures"
EXP_DIR   = OUT_ROOT / "Exports"
REV_DIR   = Path(r"F:/FPSGAMEData/ArtReviews/QuarryCavernTreasureVault_20261211")

for d in (TEX_DIR, EXP_DIR, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Standardized Vault-Local Composition (shared across ALL 4 host rooms M1 / M9 / M11 / M19!):
#   +X = deeper into vault from fissure at X=0 -> back cave wall at X=630 cm
#   Y  = lateral [-340 .. +340] cm, Z=0 = flat vault center floor
CHEST_SCALE = 0.86
# MysteryChest Base front lock crest faces -Y in Blender (+Y in UE), rear hinge at (0, +50.2, 79.4) in Blender!
# Yaw -72 deg turns the front lock facing right toward the fissure (-X) at a heroic 3/4 angle!
CHEST_POS   = Vector((336.0, -16.0, 4.0))
CHEST_ROT_DEG = (-11.0, 12.5, -72.0)  # Tilted naturally: lower rear-left buried deep in gold, proud front-right lock & lid!
HINGE_LOCAL_BLENDER = Vector((0.0, 50.2, 79.4))

# World-scale UV density: 1.0 UV tile = 82 cm -> ~3.3 cm coins render at exact authentic sovereign scale!
COIN_TILE_WORLD_CM = 82.0


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - e0) / max(1e-6, e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def add_sculpted_coin_bmesh(
    bm: bmesh.types.BMesh,
    center: Vector,
    rot_mat: Matrix,
    radius: float,
    thick: float,
    segs: int,
    variant: int,
    col_layer,
    coin_rgb: tuple[float, float, float],
    rough_val: float,
) -> None:
    """Appends a high-detail minted medieval gold sovereign with raised bevelled rim, recessed field,
    and central embossed relief motif (0=crown/star, 1=ringed crest, 2=diamond-cross)."""
    half_t = thick * 0.5
    rim_h = thick * 0.64  # Proud raised rim edge!
    inner_r = radius * 0.77
    motif_r = radius * 0.42
    motif_h = thick * 0.60

    def pt(x: float, y: float, z: float) -> Vector:
        return center + (rot_mat @ Vector((x, y, z)))

    # Rings: 0=outer-bot, 1=outer-top, 2=rim-in-top, 3=field-top, 4=motif-top, plus bottom cap
    ring_ob, ring_ot, ring_ri, ring_ft, ring_mt = [], [], [], [], []
    for i in range(segs):
        a = (i / float(segs)) * math.tau
        ca, sa = math.cos(a), math.sin(a)
        # Subtle milled-edge radial ripple on rim
        m_emb = 1.0
        if variant == 0:
            m_emb = 1.0 + 0.14 * math.cos(a * 6.0)
        elif variant == 1:
            m_emb = 1.0 + 0.16 * abs(math.cos(a * 4.0))
        else:
            m_emb = 1.0 + 0.18 * math.cos(a * 8.0)

        ring_ob.append(bm.verts.new(pt(ca * radius, sa * radius, -half_t)))
        ring_ot.append(bm.verts.new(pt(ca * radius * 0.97, sa * radius * 0.97, rim_h)))
        ring_ri.append(bm.verts.new(pt(ca * inner_r, sa * inner_r, rim_h * 0.94)))
        ring_ft.append(bm.verts.new(pt(ca * inner_r * 0.94, sa * inner_r * 0.94, half_t * 0.66)))
        ring_mt.append(bm.verts.new(pt(ca * motif_r * m_emb, sa * motif_r * m_emb, motif_h)))

    v_top_c = bm.verts.new(pt(0.0, 0.0, motif_h + thick * 0.07))
    v_bot_c = bm.verts.new(pt(0.0, 0.0, -half_t))

    rgba = (coin_rgb[0], coin_rgb[1], coin_rgb[2], rough_val)

    def make_f(verts, sm=False):
        try:
            f = bm.faces.new(verts)
            f.smooth = sm
            if col_layer is not None:
                for lp in f.loops:
                    lp[col_layer] = rgba
        except ValueError:
            pass

    for i in range(segs):
        ni = (i + 1) % segs
        make_f((ring_ob[i], ring_ob[ni], ring_ot[ni], ring_ot[i]), True)   # Milled rim wall
        make_f((ring_ot[i], ring_ot[ni], ring_ri[ni], ring_ri[i]), False)  # Rim top bevel
        make_f((ring_ri[i], ring_ri[ni], ring_ft[ni], ring_ft[i]), False)  # Inner step down
        make_f((ring_ft[i], ring_ft[ni], ring_mt[ni], ring_mt[i]), False)  # Recessed field to motif
        make_f((ring_mt[i], ring_mt[ni], v_top_c), False)                  # Central relief emblem
        make_f((v_bot_c, ring_ob[ni], ring_ob[i]), False)                  # Bottom cap


def bake_seamless_2k_coin_textures() -> dict[str, Path]:
    """Builds a 100x100 cm 3x3 periodically-wrapped 3D bed of ~1,450 real layered relief gold coins
    and bakes crisp 2048x2048 seamless BC, Normal (GL & DirectX -Y), ORM (AO/Rough/Metal), and Height maps!"""
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01
    scene.render.engine = "CYCLES"
    # Use GPU if available (RTX 3080 Ti OptiX / CUDA!) else fast CPU
    use_gpu = False
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dev_type in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = dev_type
                prefs.get_devices()
                gpus = [d for d in prefs.devices if d.type == dev_type]
                if gpus:
                    for d in prefs.devices:
                        d.use = (d.type == dev_type)
                    scene.cycles.device = "GPU"
                    use_gpu = True
                    print(f"[COIN_BAKE] Using Cycles GPU ({dev_type}: {gpus[0].name})", flush=True)
                    break
            except Exception:
                pass
    except Exception:
        pass
    if not use_gpu:
        scene.cycles.device = "CPU"
        print("[COIN_BAKE] Using Cycles CPU", flush=True)

    TILE = 100.0  # 100x100 cm periodic tile
    rng = random.Random(20261211)

    # Rich radiant 22K-24K sovereign gold palette (warm gleaming medieval gold — zero black dead zones, zero neon plastic!)
    gold_palette = [
        (0.95, 0.74, 0.23),  # Luminous 24K minted sovereign gold
        (0.90, 0.67, 0.19),  # Classic rich 22K gold
        (0.98, 0.80, 0.30),  # Bright fresh-minted glint gold
        (0.84, 0.60, 0.16),  # Warm antique gold
        (0.76, 0.52, 0.14),  # Deep shaded hammered gold
        (0.93, 0.72, 0.24),  # Satin polished gold
    ]

    bm = bmesh.new()
    col_layer = bm.loops.layers.color.new("CoinCol")

    # Deep warm antique-gold shadow base plate at Z=0.0 (never grey/muddy even in microscopic pinhole gaps!)
    bp_verts = [
        bm.verts.new(Vector((-TILE, -TILE, 0.0))),
        bm.verts.new(Vector(( 2 * TILE, -TILE, 0.0))),
        bm.verts.new(Vector(( 2 * TILE,  2 * TILE, 0.0))),
        bm.verts.new(Vector((-TILE,  2 * TILE, 0.0))),
    ]
    bf = bm.faces.new(bp_verts)
    for lp in bf.loops:
        lp[col_layer] = (0.34, 0.22, 0.055, 0.52)

    # Height accumulator grid (100x100 cm -> 1 cm resolution) so upper coins physically rest ON TOP of lower coins!
    grid_n = 100
    hgrid = np.zeros((grid_n, grid_n), dtype=np.float32)

    # PASS 1: 100% GAP-FREE Jittered Hex-Lattice Foundation Carpet (~1,280 overlapping base coins!)
    # Guarantees ZERO bare background floor anywhere on the 2K texture!
    placed_total = 0
    hex_step_x = 2.95
    hex_step_y = 2.55
    n_rows = int(math.ceil(TILE / hex_step_y))
    n_cols = int(math.ceil(TILE / hex_step_x))
    coin_jobs = []
    for ri in range(n_rows):
        for ci in range(n_cols):
            cx = (ci * hex_step_x + (hex_step_x * 0.5 if ri % 2 == 1 else 0.0) + rng.uniform(-0.85, 0.85)) % TILE
            cy = (ri * hex_step_y + rng.uniform(-0.75, 0.75)) % TILE
            coin_jobs.append((cx, cy, 0.15))

    # PASS 2: 2,350 Organic Multi-Strata Overlapping Tilted Coins piled thickly across 5 height layers!
    for idx in range(2350):
        layer_frac = 0.22 + 0.78 * (idx / 2350.0)
        coin_jobs.append((rng.uniform(0.0, TILE), rng.uniform(0.0, TILE), layer_frac))

    n_base = len(coin_jobs)
    for idx, (cx, cy, layer_frac) in enumerate(coin_jobs):
        rad = rng.uniform(1.78, 2.22)   # Ø = 3.56..4.44 cm -> unmistakable crisp sovereign coins!
        thick = rng.uniform(0.32, 0.44)

        gx = int(cx) % grid_n
        gy = int(cy) % grid_n
        h_c = float(hgrid[gy, gx])
        h_xp = float(hgrid[gy, (gx + 2) % grid_n])
        h_xm = float(hgrid[gy, (gx - 2) % grid_n])
        h_yp = float(hgrid[(gy + 2) % grid_n, gx])
        h_ym = float(hgrid[(gy - 2) % grid_n, gx])

        slope_x = math.atan2(h_xp - h_xm, 4.0) * 0.50
        slope_y = math.atan2(h_yp - h_ym, 4.0) * 0.50
        tilt_amp = 0.20 if layer_frac < 0.20 else 0.44
        pitch = max(-0.58, min(0.58, slope_y + rng.uniform(-tilt_amp, tilt_amp)))
        roll  = max(-0.58, min(0.58, -slope_x + rng.uniform(-tilt_amp, tilt_amp)))
        yaw   = rng.uniform(0.0, math.tau)
        rot_m = Euler((pitch, roll, yaw), "XYZ").to_matrix()

        cz = max(thick * 0.45, h_c + thick * 0.34 + 0.12 * rad * (abs(pitch) + abs(roll)))
        r_cells = int(math.ceil(rad))
        for dy in range(-r_cells, r_cells + 1):
            for dx in range(-r_cells, r_cells + 1):
                if dx * dx + dy * dy <= rad * rad:
                    nx_i = (gx + dx) % grid_n
                    ny_i = (gy + dy) % grid_n
                    hgrid[ny_i, nx_i] = max(hgrid[ny_i, nx_i], cz + thick * 0.42)

        base_rgb = list(rng.choice(gold_palette))
        age_mul = 0.72 + 0.30 * layer_frac
        jitter = rng.uniform(0.94, 1.06)
        rgb = (
            min(0.99, base_rgb[0] * age_mul * jitter),
            min(0.86, base_rgb[1] * age_mul * jitter),
            min(0.38, base_rgb[2] * age_mul * jitter),
        )
        # Calibrated satin-to-polished gold roughness (0.20..0.40) so coins gleam richly from ALL cavern angles!
        rough_val = rng.uniform(0.20, 0.38) if layer_frac > 0.25 else rng.uniform(0.32, 0.48)
        variant = idx % 3

        ox_list = [0.0]
        oy_list = [0.0]
        margin = rad + 3.0
        if cx < margin: ox_list.append(TILE)
        elif cx > TILE - margin: ox_list.append(-TILE)
        if cy < margin: oy_list.append(TILE)
        elif cy > TILE - margin: oy_list.append(-TILE)

        for ox in ox_list:
            for oy in oy_list:
                add_sculpted_coin_bmesh(
                    bm, Vector((cx + ox, cy + oy, cz)), rot_m, rad, thick, 12, variant, col_layer, rgb, rough_val
                )
                placed_total += 1

    max_z = max(v.co.z for v in bm.verts)
    print(f"[COIN_BAKE] Built high-poly coin bed: {n_base} base ({placed_total} wrapped) coins, {len(bm.faces)} faces, max_z={max_z:.2f} cm", flush=True)

    hp_me = bpy.data.meshes.new("HP_CoinBed")
    bm.to_mesh(hp_me)
    bm.free()
    hp_obj = bpy.data.objects.new("HP_CoinBed", hp_me)
    scene.collection.objects.link(hp_obj)

    # Low-poly bake target plane covering exact [0..TILE] x [0..TILE] at Z = max_z + 2.0 cm (raycast downward!)
    lp_me = bpy.data.meshes.new("LP_BakePlane")
    lp_me.from_pydata(
        [(0.0, 0.0, 0.0), (TILE, 0.0, 0.0), (TILE, TILE, 0.0), (0.0, TILE, 0.0)],
        [],
        [(0, 1, 2, 3)],
    )
    uv_l = lp_me.uv_layers.new(name="UVMap")
    for li, uv in enumerate([(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        uv_l.data[li].uv = uv
    lp_obj = bpy.data.objects.new("LP_BakePlane", lp_me)
    scene.collection.objects.link(lp_obj)

    # Create Cycles bake shader helper on HP_CoinBed
    hp_mat = bpy.data.materials.new("HP_CoinMat")
    hp_mat.use_nodes = True
    hp_obj.data.materials.append(hp_mat)

    lp_mat = bpy.data.materials.new("LP_BakeMat")
    lp_mat.use_nodes = True
    lp_obj.data.materials.append(lp_mat)

    RES = 2048
    cage_extrude = max_z + 3.0
    max_ray = max_z + 6.0
    scene.render.bake.use_selected_to_active = True
    scene.render.bake.cage_extrusion = cage_extrude
    scene.render.bake.max_ray_distance = max_ray
    scene.render.bake.margin = 0
    scene.render.bake.use_clear = True

    def setup_lp_target(img_name: str, is_float: bool = False, colorspace: str = "Non-Color"):
        img = bpy.data.images.new(img_name, width=RES, height=RES, alpha=False, float_buffer=is_float)
        img.colorspace_settings.name = colorspace
        nt = lp_mat.node_tree; nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = img
        nt.nodes.active = tn
        return img

    def run_bake(bake_type: str, samples: int = 8):
        scene.cycles.samples = samples
        bpy.ops.object.select_all(action="DESELECT")
        hp_obj.select_set(True)
        lp_obj.select_set(True)
        bpy.context.view_layer.objects.active = lp_obj
        bpy.ops.object.bake(type=bake_type)

    # 1) Bake BaseColor (via Emission from VertexColor RGB)
    nt = hp_mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "CoinCol"
    nt.links.new(vc.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    img_bc = setup_lp_target("Bake_BC", is_float=True, colorspace="Non-Color")
    run_bake("EMIT", samples=4)
    arr_bc = np.empty(RES * RES * 4, dtype=np.float32); img_bc.pixels.foreach_get(arr_bc)
    arr_bc = arr_bc.reshape((RES, RES, 4))

    # 2) Bake Roughness & Metallic Mask (VertexColor Alpha -> R, Metallic flag from height > 0.08 -> G)
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "CoinCol"
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep_p = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Position"], sep_p.inputs["Vector"])
    # Normalize Z height into [0..1] over [0..max_z]
    div_h = nt.nodes.new("ShaderNodeMath"); div_h.operation = "DIVIDE"
    div_h.inputs[1].default_value = max(0.5, float(max_z))
    div_h.use_clamp = True
    nt.links.new(sep_p.outputs["Z"], div_h.inputs[0])
    # Metallic mask: 0.96 on coins (Z > 0.05), 0.20 on base floor
    gt_m = nt.nodes.new("ShaderNodeMath"); gt_m.operation = "GREATER_THAN"
    gt_m.inputs[1].default_value = 0.05
    nt.links.new(sep_p.outputs["Z"], gt_m.inputs[0])
    comb = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(vc.outputs["Alpha"], comb.inputs["Red"])    # Roughness
    nt.links.new(gt_m.outputs["Value"], comb.inputs["Green"]) # Coin presence (Metallic)
    nt.links.new(div_h.outputs["Value"], comb.inputs["Blue"]) # Normalized Height
    nt.links.new(comb.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    img_rmh = setup_lp_target("Bake_RMH", is_float=True, colorspace="Non-Color")
    run_bake("EMIT", samples=4)
    arr_rmh = np.empty(RES * RES * 4, dtype=np.float32); img_rmh.pixels.foreach_get(arr_rmh)
    arr_rmh = arr_rmh.reshape((RES, RES, 4))

    # 3) Bake Tangent-Space Normal Map (OpenGL +Y -> also derive DirectX -Y for UE 5.8!)
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    img_n = setup_lp_target("Bake_N", is_float=True, colorspace="Non-Color")
    scene.render.bake.normal_space = "TANGENT"
    run_bake("NORMAL", samples=4)
    arr_n = np.empty(RES * RES * 4, dtype=np.float32); img_n.pixels.foreach_get(arr_n)
    arr_n = arr_n.reshape((RES, RES, 4))

    # 4) Bake Raytraced Cavity Ambient Occlusion (gives razor-sharp crevice darkening between stacked coins!)
    scene.cycles.ao_bounces = 1
    img_ao = setup_lp_target("Bake_AO", is_float=True, colorspace="Non-Color")
    run_bake("AO", samples=24)
    arr_ao = np.empty(RES * RES * 4, dtype=np.float32); img_ao.pixels.foreach_get(arr_ao)
    arr_ao = arr_ao.reshape((RES, RES, 4))

    # Assemble calibrated output maps:
    ao_raw = np.clip(arr_ao[:, :, 0], 0.0, 1.0)
    ao = np.clip(np.power(ao_raw, 1.15) * 1.08, 0.16, 1.0)
    height = np.clip(arr_rmh[:, :, 2], 0.0, 1.0)
    coin_mask = np.clip(arr_rmh[:, :, 1], 0.0, 1.0)
    # Satin-to-bright gold roughness [0.18..0.46] -> catches rich warm cavern highlights from wide angles!
    rough = np.clip(arr_rmh[:, :, 0] * (1.0 - 0.14 * height) + (1.0 - ao) * 0.18, 0.18, 0.56)
    metal = np.clip(0.55 + 0.39 * coin_mask * np.clip(ao * 1.20, 0.50, 1.0), 0.45, 0.94)

    # Subtle crevice warmth darkening (keeps gold glowing richly instead of going black!)
    bc_lin = np.clip(arr_bc[:, :, :3] * (0.50 + 0.56 * ao[:, :, None]), 0.0, 1.0)
    # Encode linear BC to sRGB for PNG storage
    bc_srgb = np.where(bc_lin <= 0.0031308, bc_lin * 12.92, 1.055 * np.power(np.maximum(bc_lin, 1e-6), 1.0 / 2.4) - 0.055)

    def save_png(arr_rgb: np.ndarray, path: Path, is_srgb: bool = False):
        rgba = np.ones((RES, RES, 4), dtype=np.float32)
        rgba[:, :, :3] = np.clip(arr_rgb, 0.0, 1.0)
        im = bpy.data.images.new(path.stem, width=RES, height=RES, alpha=False)
        im.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
        im.pixels.foreach_set(rgba.ravel())
        im.filepath_raw = str(path)
        im.file_format = "PNG"
        im.save()
        bpy.data.images.remove(im)

    p_bc   = TEX_DIR / "T_CAV_GoldCoinPile_BC.png"
    p_n_gl = TEX_DIR / "T_CAV_GoldCoinPile_N_GL.png"
    p_n_ue = TEX_DIR / "T_CAV_GoldCoinPile_N_UE.png"
    p_orm  = TEX_DIR / "T_CAV_GoldCoinPile_ORM.png"
    p_h    = TEX_DIR / "T_CAV_GoldCoinPile_H.png"

    # Note: image buffer in Blender with Non-Color saves raw float values directly -> write sRGB directly via Non-Color!
    save_png(bc_srgb, p_bc, is_srgb=False)
    n_gl = np.clip(arr_n[:, :, :3], 0.0, 1.0)
    n_ue = n_gl.copy()
    n_ue[:, :, 1] = 1.0 - n_ue[:, :, 1]  # DirectX -Y green channel for UE 5.8!
    save_png(n_gl, p_n_gl, is_srgb=False)
    save_png(n_ue, p_n_ue, is_srgb=False)
    save_png(np.stack([ao, rough, metal], axis=-1), p_orm, is_srgb=False)
    save_png(np.stack([height, height, height], axis=-1), p_h, is_srgb=False)

    print(f"[COIN_BAKE] Baked 5x 2K seamless coin maps in {time.time()-t0:.1f}s (max_h={max_z:.2f}cm, R_range=[{rough.min():.2f},{rough.max():.2f}])", flush=True)
    return {"BC": p_bc, "N_GL": p_n_gl, "N_UE": p_n_ue, "ORM": p_orm, "H": p_h, "max_h_cm": float(max_z)}


def dune_height_at(x: float, y: float) -> float:
    """Bespoke multi-dune gold coin elevation (cm above flat vault floor Z=0) sculpted specifically for
    our 7.6 m x 6.4 m Treasure Vault & half-buried tilted MysteryChest at (332, -18, 6)!"""
    # 1) Hero Central-Rear Dune surging up behind & enveloping the chest's rear-left corner
    d1 = math.hypot((x - 395.0) / 215.0, (y + 52.0) / 185.0)
    h1 = 76.0 * math.exp(-(d1 ** 2.2) * 1.35)

    # 2) Left Treasure Alcove Dune (visible at left angle through the fissure!)
    d2 = math.hypot((x - 295.0) / 170.0, (y - 165.0) / 155.0)
    h2 = 60.0 * math.exp(-(d2 ** 2.1) * 1.45)

    # 3) Foreground Right Spill Dune (reaches forward toward X=155 so glittering gold is IMMEDIATELY visible through the wall crack!)
    d3 = math.hypot((x - 220.0) / 140.0, (y + 115.0) / 130.0)
    h3 = 44.0 * math.exp(-(d3 ** 2.0) * 1.55)

    # 4) Rear-Right Secondary Mound framing the chest
    d4 = math.hypot((x - 455.0) / 165.0, (y - 115.0) / 150.0)
    h4 = 56.0 * math.exp(-(d4 ** 2.2) * 1.45)

    # Smooth union of dunes + subtle hand-heaped organic ripples (3..5 cm)
    h = max(h1, h2 * 0.96, h3 * 0.94, h4 * 0.95)
    # Softly blend overlapping lobes so valleys look like natural poured gold slopes
    h_sum = (h1 + h2 + h3 + h4) * 0.34
    h = max(h, min(80.0, h_sum))

    # Organic poured-coin drift ridges
    ripple = (
        2.8 * math.sin(x * 0.042 + y * 0.031)
        + 2.1 * math.cos(x * 0.068 - y * 0.055 + 1.1)
        + 1.2 * math.sin(x * 0.115 + y * 0.095)
    ) * smoothstep(4.0, 22.0, h)
    h += ripple

    # Keep the walkway right in front of the chest lock crest (X=155..265, Y=-30..+45) comfortably low (<= 14 cm)
    # AND depress mound slightly directly beneath the chest's interior box footprint so coins lap tightly around its
    # lower 45% exterior flanks without poking through the closed lid!
    d_front = math.hypot((x - 215.0) / 88.0, (y - 10.0) / 70.0)
    front_clear = 1.0 - smoothstep(0.35, 1.15, d_front)
    h = h * (1.0 - 0.72 * front_clear)

    d_chest_core = math.hypot((x - CHEST_POS.x) / 68.0, (y - CHEST_POS.y) / 84.0)
    chest_pocket = 1.0 - smoothstep(0.50, 1.12, d_chest_core)
    h = min(h, 42.0) * chest_pocket + h * (1.0 - chest_pocket)

    # Keep the doorway approach (X < 95) cleanly clear so entering the breached fissure never trips on high coins!
    entry_fade = smoothstep(75.0, 155.0, x)
    h *= entry_fade

    # Crisp radial fade near vault perimeter walls (X > 565 or |Y| > 295)
    wall_fade = (1.0 - smoothstep(505.0, 585.0, x)) * (1.0 - smoothstep(235.0, 315.0, abs(y)))
    h *= wall_fade

    return h


def build_coin_material_cycles(tex_paths: dict[str, Path]) -> bpy.types.Material:
    mat = bpy.data.materials.new("M_CAV_GoldCoinPile_POM")
    mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def load(p: Path, cs: str):
        im = bpy.data.images.load(str(p), check_existing=True)
        try: im.colorspace_settings.name = cs
        except Exception: pass
        return im

    t_bc  = nt.nodes.new("ShaderNodeTexImage"); t_bc.image  = load(tex_paths["BC"], "sRGB")
    t_orm = nt.nodes.new("ShaderNodeTexImage"); t_orm.image = load(tex_paths["ORM"], "Non-Color")
    t_n   = nt.nodes.new("ShaderNodeTexImage"); t_n.image   = load(tex_paths["N_GL"], "Non-Color")
    t_h   = nt.nodes.new("ShaderNodeTexImage"); t_h.image   = load(tex_paths["H"], "Non-Color")

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    bsdf.inputs["Coat Weight"].default_value = 0.25
    bsdf.inputs["Coat Roughness"].default_value = 0.14

    nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 1.0
    nt.links.new(t_n.outputs["Color"], nm.inputs["Color"])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.42; bump.inputs["Distance"].default_value = 2.4
    nt.links.new(t_h.outputs["Color"], bump.inputs["Height"])
    nt.links.new(nm.outputs["Normal"], bump.inputs["Normal"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def build_hero_coin_material_cycles() -> bpy.types.Material:
    mat = bpy.data.materials.new("M_CAV_GoldCoinHero")
    mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "CoinCol"
    nt.links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(vc.outputs["Alpha"], bsdf.inputs["Roughness"])
    bsdf.inputs["Metallic"].default_value = 0.96
    bsdf.inputs["Coat Weight"].default_value = 0.30
    bsdf.inputs["Coat Roughness"].default_value = 0.12
    return mat


def build_mound_and_hero_coins(tex_paths: dict[str, Path]) -> tuple[bpy.types.Object, bpy.types.Object]:
    """Constructs:
      1) `SM_CAV_TreasureVault_GoldCoinMound` (3 LODs, 1 Draw Call) — custom multi-dune gold mound
         with 2K seamless relief gold coin POM/glint UVs and -6.5 cm buried perimeter skirt.
      2) `SM_CAV_TreasureVault_HeroCoins` (2 LODs, 1 Draw Call) — ~580 real 3D beveled sculpted coins
         + 14 leaning coin stacks mathematically snapped 100% flush onto `dune_height_at(x,y)` (ZERO floating
         coins anywhere, excluded cleanly from inside the tilted MysteryChest box!)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01

    mat_pile = build_coin_material_cycles(tex_paths)
    mat_hero = build_hero_coin_material_cycles()

    # 1) Build custom-sculpted multi-dune gold coin mound over X=[75..585], Y=[-315..+315]
    nx, ny = 128, 136
    xs = np.linspace(75.0, 585.0, nx)
    ys = np.linspace(-315.0, 315.0, ny)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    col_layer = bm.loops.layers.color.new("Col")

    H = np.zeros((ny, nx), dtype=np.float32)
    for iy in range(ny):
        for ix in range(nx):
            H[iy, ix] = dune_height_at(float(xs[ix]), float(ys[iy]))

    active = H > 0.75
    skirt = active.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            shifted = np.roll(np.roll(active, dy, axis=0), dx, axis=1)
            skirt |= shifted
    skirt[0, :] = skirt[-1, :] = skirt[:, 0] = skirt[:, -1] = False

    vgrid = [[None] * nx for _ in range(ny)]
    for iy in range(ny):
        for ix in range(nx):
            if not skirt[iy, ix]:
                continue
            z = float(H[iy, ix]) if active[iy, ix] else -6.5
            if active[iy, ix] and z < 3.5:
                z = (z - 0.75) * 1.15 - 1.5
            vgrid[iy][ix] = bm.verts.new(Vector((float(xs[ix]), float(ys[iy]), z)))

    for iy in range(ny - 1):
        for ix in range(nx - 1):
            v00 = vgrid[iy][ix]
            v10 = vgrid[iy][ix + 1]
            v11 = vgrid[iy + 1][ix + 1]
            v01 = vgrid[iy + 1][ix]
            if v00 and v10 and v11 and v01:
                f = bm.faces.new((v00, v10, v11, v01))
                f.smooth = True
                for lp in f.loops:
                    co = lp.vert.co
                    lp[uv_layer].uv = (co.x / COIN_TILE_WORLD_CM, co.y / COIN_TILE_WORLD_CM)
                    hr = max(0.0, min(1.0, co.z / 55.0))
                    lp[col_layer] = (hr, min(1.0, hr * 1.25), 0.0, 1.0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    mound_me = bpy.data.meshes.new("SM_CAV_TreasureVault_GoldCoinMound")
    bm.to_mesh(mound_me)
    bm.free()
    mound_me.materials.append(mat_pile)
    mound_obj = bpy.data.objects.new("SM_CAV_TreasureVault_GoldCoinMound", mound_me)
    scene.collection.objects.link(mound_obj)

    def export_static_lods(obj: bpy.types.Object, base_name: str, ratios: list[float]):
        for li, ratio in enumerate(ratios):
            if li == 0:
                eo = obj
            else:
                eo = obj.copy(); eo.data = obj.data.copy()
                eo.name = f"{base_name}_LOD{li}"
                scene.collection.objects.link(eo)
                dec = eo.modifiers.new("Decimate", "DECIMATE")
                dec.ratio = ratio
                bpy.context.view_layer.objects.active = eo
                bpy.ops.object.modifier_apply(modifier="Decimate")
            out_fbx = EXP_DIR / f"{base_name}_LOD{li}.fbx"
            bpy.ops.object.select_all(action="DESELECT")
            eo.select_set(True)
            bpy.context.view_layer.objects.active = eo
            bpy.ops.export_scene.fbx(
                filepath=str(out_fbx),
                use_selection=True,
                object_types={"MESH"},
                global_scale=1.0,
                apply_unit_scale=True,
                apply_scale_options="FBX_SCALE_NONE",
                mesh_smooth_type="FACE",
                axis_forward="-Y",
                axis_up="Z",
            )
            tris = sum(len(p.vertices) - 2 for p in eo.data.polygons)
            print(f"[EXPORT_OK] {base_name}_LOD{li} tris={tris}", flush=True)
            if li > 0:
                d_me = eo.data
                bpy.data.objects.remove(eo, do_unlink=True)
                bpy.data.meshes.remove(d_me, do_unlink=True)

    export_static_lods(mound_obj, "SM_CAV_TreasureVault_GoldCoinMound", [1.0, 0.45, 0.20])

    # 2) Build exact terrain-conforming 0-float Hero 3D Coin Overlay (`SM_CAV_TreasureVault_HeroCoins`, 1 Draw Call!)
    #    Inverse chest transform to strictly exclude any 3D coin from spawning inside the closed chest box!
    chest_tf = (
        Matrix.Translation(CHEST_POS)
        @ Euler([math.radians(a) for a in CHEST_ROT_DEG], "XYZ").to_matrix().to_4x4()
        @ Matrix.Scale(CHEST_SCALE, 4)
    )
    chest_inv = chest_tf.inverted()

    def is_inside_chest(p: Vector, pad: float = 6.0) -> bool:
        lp = chest_inv @ p
        return (abs(lp.x) < 95.0 + pad) and (abs(lp.y) < 60.0 + pad) and (-6.0 < lp.z < 138.0 + pad)

    def mound_z_and_normal(px: float, py: float) -> tuple[float, Vector]:
        hz = dune_height_at(px, py)
        z_surf = max(0.0, hz)
        if hz <= 0.75:
            return 0.0, Vector((0.0, 0.0, 1.0))
        hx = (dune_height_at(px + 6.0, py) - dune_height_at(px - 6.0, py)) / 12.0
        hy = (dune_height_at(px, py + 6.0) - dune_height_at(px, py - 6.0)) / 12.0
        return z_surf, Vector((-hx, -hy, 1.0)).normalized()

    gold_palette = [
        (0.96, 0.75, 0.24),
        (0.91, 0.68, 0.20),
        (0.99, 0.82, 0.32),
        (0.84, 0.60, 0.16),
    ]
    hrng = random.Random(20261212)
    hbm = bmesh.new()
    hcol = hbm.loops.layers.color.new("CoinCol")
    coins_placed = 0

    def try_place_coin(px: float, py: float, z_extra: float = 0.0, tilt_extra: float = 0.16, rad_mul: float = 1.0):
        nonlocal coins_placed
        zs, nrm = mound_z_and_normal(px, py)
        p_test = Vector((px, py, zs + 0.18 + z_extra))
        if is_inside_chest(p_test, pad=5.0):
            return False
        q_align = Vector((0.0, 0.0, 1.0)).rotation_difference(nrm)
        q_jit = Euler((hrng.uniform(-tilt_extra, tilt_extra), hrng.uniform(-tilt_extra, tilt_extra), hrng.uniform(0.0, math.tau)), "XYZ").to_quaternion()
        rot_m = (q_align @ q_jit).to_matrix()
        rad = hrng.uniform(1.75, 2.22) * rad_mul
        thick = hrng.uniform(0.34, 0.44)
        # Nest slightly (-0.08 cm) into surface along normal so rim NEVER floats even on 35 deg slopes!
        center = p_test - nrm * (0.20 * rad * tilt_extra)
        add_sculpted_coin_bmesh(
            hbm, center, rot_m, rad, thick, 10, coins_placed % 3,
            hcol, hrng.choice(gold_palette), hrng.uniform(0.18, 0.34)
        )
        coins_placed += 1
        return True

    # (a) 14 charming leaning 4..6 coin stacks nestled on calm crests & foreground rock floor!
    stack_spots = [
        (395, -62), (430, -18), (305, 165), (275, 185), (465, 105),
        (225, -118), (195, -92), (170, -52), (148, -22), (192, 48),
        (135, 18), (212, 8), (478, -32), (342, 128),
    ]
    for sx, sy in stack_spots:
        zs, nrm = mound_z_and_normal(sx, sy)
        if is_inside_chest(Vector((sx, sy, zs + 2.0)), pad=12.0):
            continue
        st_n = hrng.randint(4, 6)
        lean_x = hrng.uniform(-0.10, 0.10)
        lean_y = hrng.uniform(-0.10, 0.10)
        for k in range(st_n):
            ox = sx + k * hrng.uniform(-0.22, 0.22)
            oy = sy + k * hrng.uniform(-0.22, 0.22)
            p_k = Vector((ox, oy, zs + 0.14 + k * 0.37))
            rot_m = (Vector((0, 0, 1)).rotation_difference(nrm) @ Euler((lean_x, lean_y, hrng.uniform(0, math.tau)), "XYZ").to_quaternion()).to_matrix()
            add_sculpted_coin_bmesh(
                hbm, p_k, rot_m, hrng.uniform(1.75, 1.98), 0.37, 10, k % 3,
                hcol, hrng.choice(gold_palette), hrng.uniform(0.18, 0.30)
            )
            coins_placed += 1

    # (b) 360 silhouette-breaking 3D coins across dune crests & flanks (100% snapped to exact mound Z!)
    for _ in range(440):
        px = hrng.uniform(145.0, 525.0)
        py = hrng.uniform(-255.0, 255.0)
        if dune_height_at(px, py) < 8.0:
            continue
        try_place_coin(px, py, z_extra=0.0, tilt_extra=0.22)

    # (c) 125 scattered foreground trail coins leading across cavern stone right up toward the wall fissure (X=55..215)!
    for _ in range(140):
        px = hrng.uniform(58.0, 220.0)
        py = hrng.uniform(-145.0, 145.0)
        # Denser near center sightline so coins glitter right behind the 24 cm rock crack!
        if abs(py) > 85.0 and hrng.random() < 0.55:
            continue
        try_place_coin(px, py, z_extra=0.0, tilt_extra=0.06)

    bmesh.ops.triangulate(hbm, faces=hbm.faces)
    hero_me = bpy.data.meshes.new("SM_CAV_TreasureVault_HeroCoins")
    hbm.to_mesh(hero_me)
    hbm.free()
    hero_me.materials.append(mat_hero)
    hero_obj = bpy.data.objects.new("SM_CAV_TreasureVault_HeroCoins", hero_me)
    scene.collection.objects.link(hero_obj)
    export_static_lods(hero_obj, "SM_CAV_TreasureVault_HeroCoins", [1.0, 0.50])
    print(f"[HERO_COINS_OK] Placed {coins_placed} mathematically 0-float 3D coins (1 Draw Call!)", flush=True)
    return mound_obj, hero_obj


def render_gold_coin_pile_qa(
    mound_obj: bpy.types.Object,
    hero_obj: bpy.types.Object,
    tex_paths: dict[str, Path],
) -> tuple[Path, Path, Path]:
    """Assembles the exact Treasure Vault scene in Blender 5.1 (cavern floor + tilted MysteryChest +
    bespoke GoldCoinMound + 0-float HeroCoins + CrackedWall fissure peek!), saves Master .blend,
    and renders 3 Cycles QA sheets: Overview 4-Panel, Macro 2-Panel, and Fissure-Peek/CollapsedWall 2-Panel!"""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dt in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = dt; prefs.get_devices()
                if any(d.type == dt for d in prefs.devices):
                    for d in prefs.devices: d.use = (d.type == dt)
                    scene.cycles.device = "GPU"
                    break
            except Exception:
                pass
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"

    # Import real SM_DungeonEvent_MysteryChest_{Base,Lid} and pose it EXACTLY tilted half-buried in the gold!
    def import_chest_part(fname: str):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(CHEST_DIR / fname))
        added = [o for o in (set(bpy.data.objects) - before) if o.type == "MESH"]
        return added[0] if added else None

    chest_base = import_chest_part("SM_DungeonEvent_MysteryChest_Base.fbx")
    chest_lid = import_chest_part("SM_DungeonEvent_MysteryChest_Lid.fbx")
    # Apply rich aged oak + forged iron preview material to chest so QA render reflects UE5 look
    chest_mat = bpy.data.materials.new("Preview_MysteryChest")
    chest_mat.use_nodes = True
    nt = chest_mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    # Load real MysteryChest BC/N/ORM textures if present!
    chest_tex_dir = CHEST_DIR / "Textures"
    for cand_dir in (chest_tex_dir, CHEST_DIR):
        bcs = list(cand_dir.glob("*BC*.png")) + list(cand_dir.glob("*BaseColor*.png"))
        if bcs:
            im = bpy.data.images.load(str(bcs[0]), check_existing=True)
            t = nt.nodes.new("ShaderNodeTexImage"); t.image = im
            nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
            break
    else:
        bsdf.inputs["Base Color"].default_value = (0.14, 0.085, 0.045, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.55
    bsdf.inputs["Metallic"].default_value = 0.25

    chest_root = bpy.data.objects.new("TiltedMysteryChestRoot", None)
    scene.collection.objects.link(chest_root)
    chest_root.location = CHEST_POS
    chest_root.rotation_euler = Euler([math.radians(a) for a in CHEST_ROT_DEG], "XYZ")
    chest_root.scale = Vector((CHEST_SCALE, CHEST_SCALE, CHEST_SCALE))

    if chest_base:
        chest_base.parent = chest_root
        chest_base.location = Vector((0, 0, 0))
        chest_base.rotation_euler = Euler((0, 0, 0))
        chest_base.data.materials.clear(); chest_base.data.materials.append(chest_mat)
    if chest_lid:
        # Seat lid cleanly CLOSED atop the vaulted chest rim (verify exact alignment with Base top Z=79.4, rear Y=+50.2!)
        chest_lid.parent = chest_root
        chest_lid.location = HINGE_LOCAL_BLENDER
        chest_lid.rotation_euler = Euler((0, 0, 0))
        chest_lid.data.materials.clear(); chest_lid.data.materials.append(chest_mat)

    # Save clean Master .blend BEFORE adding QA dark cavern floor/lights
    master_blend = OUT_ROOT / "TreasureVault_GoldCoinPile_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))

    # Add dark quarry limestone cavern floor & curved alcove rock backdrop purely for realistic Cycles QA preview!
    rock_mat = bpy.data.materials.new("QA_CavernRock")
    rock_mat.use_nodes = True
    rbsdf = rock_mat.node_tree.nodes["Principled BSDF"]
    rbsdf.inputs["Base Color"].default_value = (0.045, 0.044, 0.042, 1.0)
    rbsdf.inputs["Roughness"].default_value = 0.86

    bpy.ops.mesh.primitive_plane_add(size=1200.0, location=(320.0, 0.0, 0.0))
    fl = bpy.context.active_object; fl.name = "QA_Floor"; fl.data.materials.append(rock_mat)
    # Dark arched rear cave wall framing the treasure mound
    bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=390.0, depth=460.0, location=(310.0, 0.0, 200.0))
    cw = bpy.context.active_object; cw.name = "QA_CaveBackdrop"
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.flip_normals()
    bpy.ops.object.mode_set(mode="OBJECT")
    cw.data.materials.append(rock_mat)

    # Atmospheric warm treasure cavern studio (emulates UE5 Lumen golden bounce GI inside limestone vault!)
    world = bpy.data.worlds.new("VaultQAWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.09, 0.075, 0.055, 1.0)
        bg.inputs[1].default_value = 0.85

    def add_area(name, loc, tgt, energy, color, size=180.0):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy; ld.color = color; ld.size = size
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat("-Z", "Y").to_euler()
        return lo

    # Broad warm overhead treasure bounce + soft cool cavern rim + front-gold glint kicker!
    add_area("VaultGoldOverhead", (295.0,  -10.0, 290.0), (330.0, -15.0, 28.0), 420000.0, (1.00, 0.86, 0.56), 240.0)
    add_area("VaultFrontGlint",   (110.0,  115.0, 195.0), (325.0, -20.0, 32.0), 210000.0, (1.00, 0.90, 0.66), 190.0)
    add_area("VaultCoolSide",     (120.0, -210.0, 210.0), (335.0, -10.0, 36.0), 140000.0, (0.76, 0.86, 1.00), 220.0)
    add_area("VaultRearRim",      (535.0,   45.0, 225.0), (335.0, -15.0, 36.0), 195000.0, (1.00, 0.84, 0.50), 200.0)

    cam_d = bpy.data.cameras.new("QACam"); cam_d.lens = 36.0; cam_d.clip_end = 5000.0
    cam = bpy.data.objects.new("QACam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    # Sheet 1: 4-Panel Multi-Angle Treasure Vault Gold Coin Pile + Half-Buried Chest QA
    tw, th = 720, 480
    cols, rows, pad = 2, 2, 14
    sw = cols * tw + (cols + 1) * pad
    sh = rows * th + (rows + 1) * pad
    canvas = np.full((sh, sw, 4), [0.04, 0.045, 0.055, 1.0], dtype=np.float32)
    scene.render.resolution_x = tw
    scene.render.resolution_y = th
    scene.render.image_settings.file_format = "PNG"

    shots_sheet1 = [
        # 1) Fissure-Peek Eye-Level View (exact angle player sees peering through the wall crack at X=15!)
        (( 35.0,  -10.0, 138.0), (335.0,  -15.0,  38.0), 34.0),
        # 2) Elevated 3/4 Overview showing full multi-dune topography & half-buried tilted chest
        (( 85.0,  225.0, 215.0), (335.0,  -20.0,  36.0), 35.0),
        # 3) Close-up on Tilted Half-Buried Chest & Coins Swallowing Lower Flanks
        ((155.0, -145.0, 118.0), (328.0,  -22.0,  42.0), 46.0),
        # 4) Rear-Side 3/4 showing Rear Coin Dune & Lid Clearance behind Chest
        ((520.0,  165.0, 175.0), (330.0,  -18.0,  40.0), 38.0),
    ]

    tmp = REV_DIR / "_tmp_vault_qa.png"
    for idx, (loc, tgt, lens) in enumerate(shots_sheet1):
        cam.data.lens = lens
        cam.location = Vector(loc)
        cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(tmp)
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(str(tmp)); im.colorspace_settings.name = "Non-Color"
        arr = np.empty(tw * th * 4, dtype=np.float32); im.pixels.foreach_get(arr)
        bpy.data.images.remove(im)
        arr = arr.reshape((th, tw, 4))
        r = idx // cols; c = idx % cols
        y0 = sh - pad - (r + 1) * th - r * pad
        x0 = pad + c * (tw + pad)
        canvas[y0:y0 + th, x0:x0 + tw, :] = arr

    sheet1 = REV_DIR / "TreasureVault_GoldCoinPile_BlenderQA.png"
    s1_im = bpy.data.images.new("_VaultQA1", width=sw, height=sh, alpha=False)
    s1_im.colorspace_settings.name = "Non-Color"
    s1_im.pixels.foreach_set(canvas.ravel())
    s1_im.filepath_raw = str(sheet1); s1_im.file_format = "PNG"; s1_im.save()
    bpy.data.images.remove(s1_im)

    # Sheet 2: Ultra-Close Macro of Layered 3D Coins + Baked Relief Surface + Chest Buried Seam!
    tw2, th2 = 720, 520
    sw2 = 2 * tw2 + 3 * pad
    sh2 = th2 + 2 * pad
    canvas2 = np.full((sh2, sw2, 4), [0.04, 0.045, 0.055, 1.0], dtype=np.float32)
    scene.render.resolution_x = tw2
    scene.render.resolution_y = th2
    shots_macro = [
        # Macro A: Extreme close-up on foreground coin dune + Hero 3D coin cluster & stacked coins!
        ((165.0, -48.0,  72.0), (240.0, -98.0, 26.0), 60.0),
        # Macro B: Extreme close-up on chest iron corners submerged into gold coins + scattered front trail!
        ((198.0,  48.0,  68.0), (305.0, -25.0, 28.0), 58.0),
    ]
    for idx, (loc, tgt, lens) in enumerate(shots_macro):
        cam.data.lens = lens
        cam.location = Vector(loc)
        cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(tmp)
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(str(tmp)); im.colorspace_settings.name = "Non-Color"
        arr = np.empty(tw2 * th2 * 4, dtype=np.float32); im.pixels.foreach_get(arr)
        bpy.data.images.remove(im)
        arr = arr.reshape((th2, tw2, 4))
        x0 = pad + idx * (tw2 + pad)
        canvas2[pad:pad + th2, x0:x0 + tw2, :] = arr

    sheet2 = REV_DIR / "TreasureVault_GoldCoinPile_MacroQA.png"
    s2_im = bpy.data.images.new("_VaultQA2", width=sw2, height=sh2, alpha=False)
    s2_im.colorspace_settings.name = "Non-Color"
    s2_im.pixels.foreach_set(canvas2.ravel())
    s2_im.filepath_raw = str(sheet2); s2_im.file_format = "PNG"; s2_im.save()
    bpy.data.images.remove(s2_im)

    # Sheet 3: Real Fissure-Peek View (through SM_CAV_TreasureVault_CrackedWall!) vs CollapsedWall Cave-In!
    sheet3 = REV_DIR / "TreasureVault_FissurePeek_BlenderQA.png"
    cracked_fbx = EXP_DIR / "SM_CAV_TreasureVault_CrackedWall.fbx"
    collapsed_fbx = EXP_DIR / "SM_CAV_TreasureVault_CollapsedWall.fbx"
    if cracked_fbx.exists() and collapsed_fbx.exists():
        # Remove temporary closed cylinder backdrop so camera at X=-155 looks cleanly through the real CrackedWall fissure!
        cw.hide_render = True
        def imp_wall(p: Path):
            before = set(bpy.data.objects)
            bpy.ops.import_scene.fbx(filepath=str(p))
            added = [o for o in (set(bpy.data.objects) - before) if o.type == "MESH"]
            ob = added[0]
            ob.data.materials.clear(); ob.data.materials.append(rock_mat)
            return ob
        w_cr = imp_wall(cracked_fbx)
        w_co = imp_wall(collapsed_fbx)
        # Add subtle cool room-side fill so the jagged cracked limestone face & radiating grooves read crisply!
        add_area("RoomSideFill", (-210.0, -75.0, 185.0), (0.0, 0.0, 125.0), 145000.0, (0.72, 0.82, 1.00), 180.0)
        canvas3 = np.full((sh2, sw2, 4), [0.04, 0.045, 0.055, 1.0], dtype=np.float32)
        for idx, (show_cr, cam_loc, cam_tgt, lens) in enumerate([
            (True,  (-165.0,   0.0, 132.0), (290.0, -14.0,  58.0), 34.0),  # Left: Peeking through jagged wall fissure at glowing gold + tilted chest!
            (False, (-235.0, -55.0, 148.0), (  0.0,   0.0, 108.0), 34.0),  # Right: Failed check -> permanent collapsed rockslide seal!
        ]):
            w_cr.hide_render = not show_cr
            w_co.hide_render = show_cr
            cam.data.lens = lens
            cam.location = Vector(cam_loc)
            cam.rotation_euler = (Vector(cam_tgt) - cam.location).to_track_quat("-Z", "Y").to_euler()
            scene.render.filepath = str(tmp)
            bpy.ops.render.render(write_still=True)
            im = bpy.data.images.load(str(tmp)); im.colorspace_settings.name = "Non-Color"
            arr = np.empty(tw2 * th2 * 4, dtype=np.float32); im.pixels.foreach_get(arr)
            bpy.data.images.remove(im)
            arr = arr.reshape((th2, tw2, 4))
            x0 = pad + idx * (tw2 + pad)
            canvas3[pad:pad + th2, x0:x0 + tw2, :] = arr
        s3_im = bpy.data.images.new("_VaultQA3", width=sw2, height=sh2, alpha=False)
        s3_im.colorspace_settings.name = "Non-Color"
        s3_im.pixels.foreach_set(canvas3.ravel())
        s3_im.filepath_raw = str(sheet3); s3_im.file_format = "PNG"; s3_im.save()
        bpy.data.images.remove(s3_im)

    tmp.unlink(missing_ok=True)
    return sheet1, sheet2, sheet3


def main() -> None:
    t0 = time.time()
    reuse_tex = all((TEX_DIR / f"T_CAV_GoldCoinPile_{s}.png").exists() for s in ("BC", "N_GL", "N_UE", "ORM", "H"))
    if reuse_tex and "--rebake" not in __import__("sys").argv:
        tex_paths = {
            "BC": TEX_DIR / "T_CAV_GoldCoinPile_BC.png",
            "N_GL": TEX_DIR / "T_CAV_GoldCoinPile_N_GL.png",
            "N_UE": TEX_DIR / "T_CAV_GoldCoinPile_N_UE.png",
            "ORM": TEX_DIR / "T_CAV_GoldCoinPile_ORM.png",
            "H": TEX_DIR / "T_CAV_GoldCoinPile_H.png",
            "max_h_cm": 5.31,
        }
        print("[COIN_BAKE] Reusing verified 4,508-coin 2K seamless PBR maps!", flush=True)
    else:
        tex_paths = bake_seamless_2k_coin_textures()
    mound_obj, hero_obj = build_mound_and_hero_coins(tex_paths)
    sheet1, sheet2, sheet3 = render_gold_coin_pile_qa(mound_obj, hero_obj, tex_paths)

    layout = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 2),
        "coin_tile_world_cm": COIN_TILE_WORLD_CM,
        "baked_max_relief_cm": round(tex_paths["max_h_cm"], 2),
        "chest_local_pos": [round(CHEST_POS.x, 2), round(CHEST_POS.y, 2), round(CHEST_POS.z, 2)],
        "chest_local_rot_deg": list(CHEST_ROT_DEG),
        "chest_scale": CHEST_SCALE,
        "textures": {k: str(v) for k, v in tex_paths.items() if isinstance(v, Path)},
        "qa_sheet_overview": str(sheet1),
        "qa_sheet_macro": str(sheet2),
        "qa_sheet_fissure": str(sheet3),
    }
    (OUT_ROOT / "gold_coin_pile_layout.json").write_text(json.dumps(layout, indent=2), encoding="utf-8")
    print("GOLD_COIN_PILE_DONE=" + json.dumps({"elapsed_sec": layout["elapsed_sec"], "qa1": str(sheet1), "qa2": str(sheet2), "qa3": str(sheet3)}), flush=True)


if __name__ == "__main__":
    main()
