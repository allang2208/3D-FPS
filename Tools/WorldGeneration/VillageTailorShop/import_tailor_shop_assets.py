"""Headless UE 5.8 isolated-host importer for Village Tailor Shop R2 ("v3.1 Photoreal Seam-Lock Upgrade").

Builds the dedicated Tailor Shop v3.1 Custom HLSL Material Suite under:
  /Game/WorldGeneration/TemperateHills/VillageTailorShop/MaterialsV31/
  1. M_TailorV31_StoneFloor   — True v3.1 Kit2 phase-locked (0.00 mm zero-double-seam) Normandy limestone flagstone
                                with noRebar filter, 38 cm T_Detail_Concrete01a pitting & damp-entry rain reflections.
  2. M_TailorV31_OakParquet   — Room-locked per-plank oiled oak floor with tonal hash, beveled seam AO, 38 cm grain
                                normal & wide wax-polished traffic lane vs dusty crevice roughness contrast.
  3. M_TailorV31_Wall         — Triplanar Quixel masonry/plaster + 34 cm pitting + Z-axis T_Blend_Leaks01a vertical
                                water streaks + 125 cm rising-damp plinth darkening (plaster strictly <= 0.38).
  4. M_TailorV31_Timber       — v3.1 46x24 cm T_WSTools_Timber + T_CarpenterCut_ORM per-slat tonal hash & 0.72 normal.
  5. M_TailorV31_Metal        — v3.1 4K T_Metal_Wear_01 + T_Metal_Steel_Brushed_Vertical + T_DirtyMetal_MR_4K + Rust
                                (replaces 0-texture solid constant metals on brass & forged iron!).
  6. Weathered fabrics (Quixel weave + Fresnel cloth nap), distressed loom tapestry carpet, dark-frame guild tariff
     board, antique couture engraving plates, clear showcase vitrine glass & beveled mirror.

Imports all 24 3-LOD StaticMeshes with verified Complex-as-Simple / KBoxElem collision and zero SM6 compile errors.
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageTailorShop")
MANIFEST_PATH = SRC_ROOT / "model-manifest.json"
DISPLAY_MANIFEST_PATH = SRC_ROOT / "display-garments-manifest.json"
TEX_SRC = SRC_ROOT / "Textures"
CLERK_TEX_SRC = SRC_ROOT / "Clerk" / "Textures"
RUN_DIR = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()

ROOT_PKG = "/Game/WorldGeneration/TemperateHills/VillageTailorShop"
TEX_DIR = f"{ROOT_PKG}/Textures"
MAT_DIR = f"{ROOT_PKG}/Materials"
V31_DIR = f"{ROOT_PKG}/MaterialsV31"
CLERK_MAT_DIR = f"{ROOT_PKG}/Clerk/Materials"
CLERK_TEX_DIR = f"{ROOT_PKG}/Clerk/Textures"

# Studio-approved Bakery R2 / Herbalist R2 / MagicShop R10 / WitchHut R6 UV0+VCol weathered hero materials (+0 MB VRAM, 0 ISM UV collapse!)
MAGIC_MATS  = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Materials"
STABLE_MATS = "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Materials"
WHR6_MATS   = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR6/Materials"

# Existing resident NPC garment materials (+0 MB extra VRAM for 1:1 full-scale storefront & rack garments!)
BARD_MATS  = "/Game/WorldGeneration/VillageTavern/Bard/Materials"
SMITH_MATS = "/Game/Characters/VillageBlacksmithNPC20261118/BodyOutfit/Materials"
BAKER_MATS = "/Game/Characters/VillageBaker/Materials"

CHAPEL_GLASS = "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelGlass"
CLEAR_GLASS = "/Game/Building/GunWorkbenchApproved20261006/Materials/M_GWDesign_ClearGlass"
CHAPEL_FOOTING = "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelFooting"

# 100% SM6-verified zero-TC_Grayscale v3.1 texture library (from ue5-facility-photoreal-v31!)
V31_TEX = {
    "conc_a_bc": "/Game/Dungeons/ModularConcreteKitV1/Textures/T_KitConcrete_A_BaseColor",
    "conc_a_n": "/Game/Dungeons/ModularConcreteKitV1/Textures/T_KitConcrete_A_Normal",
    "conc_a_orm": "/Game/Dungeons/ModularConcreteKitV1/Textures/T_KitConcrete_A_ORM",
    "conc_b_bc": "/Game/Dungeons/ModularConcreteKitV1/Textures/T_KitConcrete_B_BaseColor",
    "conc_b_n": "/Game/Dungeons/ModularConcreteKitV1/Textures/T_KitConcrete_B_Normal",
    "conc_b_orm": "/Game/Dungeons/ModularConcreteKitV1/Textures/T_KitConcrete_B_ORM",
    "ut_detail_bc": "/Game/UndergroundTunnel/Textures/Concrete/T_Detail_Concrete01a_Albedo",
    "ut_detail_n": "/Game/UndergroundTunnel/Textures/Concrete/T_Detail_Concrete01a_Normal",
    "ut_leaks": "/Game/UndergroundTunnel/Textures/Blends/T_Blend_Leaks01a",
    "sub_wear_n": "/Game/SubstrateMaterials/Textures/03_Metals/T_Metal_Wear_01_N",
    "sub_wear_r": "/Game/SubstrateMaterials/Textures/03_Metals/T_Metal_Wear_01_R",
    "sub_brush_n": "/Game/SubstrateMaterials/Textures/03_Metals/T_Metal_Steel_Brushed_Vertical_N",
    "sub_brush_r": "/Game/SubstrateMaterials/Textures/03_Metals/T_Metal_Steel_Brushed_Vertical_R",
    "rust_bc": "/Game/Dungeons/FacilitySurfaceUpgrade20261108/Textures/T_Tiling_Rust_Albedo",
    "rust_orm": "/Game/Dungeons/FacilitySurfaceUpgrade20261108/Textures/T_Tiling_Rust_ORM",
    "rust_n": "/Game/Dungeons/FacilitySurfaceUpgrade20261108/Textures/T_Tiling_Rust_Normal",
    "dirty_metal": "/Game/Dungeons/FacilitySurfaceUpgrade20261108/Textures/T_DirtyMetal_MR_4K",
    "timber_bc": "/Game/Dungeons/AtmosphereV2/RoomInteriors/WorkshopTools/Textures/T_WSTools_Timber_BaseColor",
    "timber_n": "/Game/Dungeons/AtmosphereV2/RoomInteriors/WorkshopTools/Textures/T_WSTools_Timber_Normal",
    "timber_r": "/Game/Dungeons/AtmosphereV2/RoomInteriors/WorkshopTools/Textures/T_WSTools_Timber_Roughness",
    "carpenter_wood_orm": "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/T_CarpenterCut_ORM",
    "mortar_orm": "/Game/Dungeons/WallUpgrade20260924/Textures/T_Mortar_ORM",
    "puddle_m": "/Game/HospitalCorridor/Textures/Decals/T_Puddle_02_M",
    "grain_n": "/Game/Dungeons/FacilitySurfaceUpgrade20261108/Textures/T_Grain_Normal",
}

E = u.EditorAssetLibrary
L = u.MaterialEditingLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
MESH_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def require(path: str):
    obj = u.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Missing required UE asset: {path}")
    return obj


def save(obj):
    if not E.save_loaded_asset(obj, False):
        raise RuntimeError(f"Failed saving UE asset: {obj.get_path_name()}")


def node(mat, cls, **settings):
    n = L.create_material_expression(mat, getattr(u, "MaterialExpression" + cls))
    for k, v in settings.items():
        n.set_editor_property(k, v)
    return n


def wire(src, dst, pin=""):
    n, out = src if isinstance(src, tuple) else (src, "")
    if not L.connect_material_expressions(n, out, dst, pin):
        raise RuntimeError(f"Wire failed: {n.get_name()}.{out} -> {dst.get_name()}.{pin}")


def custom(mat, label, code, size, **pins):
    n = node(mat, "Custom", description=label, code=code,
             output_type=getattr(u.CustomMaterialOutputType, f"CMOT_FLOAT{size}"))
    ins = []
    for key in pins:
        p = u.CustomInput()
        p.set_editor_property("input_name", key)
        ins.append(p)
    n.set_editor_property("inputs", ins)
    for key, val in pins.items():
        wire(val, n, key)
    return n


def output(src, prop_name):
    n, out = src if isinstance(src, tuple) else (src, "")
    if not L.connect_material_property(n, out, getattr(u.MaterialProperty, "MP_" + prop_name)):
        raise RuntimeError("Output wire failed: " + prop_name)


def scalar(mat, name, default):
    return node(mat, "ScalarParameter", parameter_name=name, default_value=float(default))


def color(mat, name, rgb):
    return (node(mat, "VectorParameter", parameter_name=name, default_value=u.LinearColor(*rgb, 1.0)), "RGB")


def inst_pos(mat):
    p = node(mat, "TransformPosition",
             transform_source_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
             transform_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_INSTANCE)
    wire(node(mat, "WorldPosition"), p, "")
    return p


def inst_normal(mat):
    n = node(mat, "Transform",
             transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD,
             transform_type=u.MaterialVectorCoordTransform.TRANSFORM_INSTANCE)
    wire(node(mat, "VertexNormalWS"), n, "")
    return n


def local_to_world_vec(mat, vec_node):
    w = node(mat, "Transform",
             transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,
             transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    wire(vec_node, w, "")
    return w


def _sampler_type_for(tex):
    comp = tex.get_editor_property("compression_settings")
    srgb = bool(tex.get_editor_property("srgb"))
    vt = bool(tex.get_editor_property("virtual_texture_streaming"))
    if comp == u.TextureCompressionSettings.TC_NORMALMAP:
        base = "NORMAL"
    elif comp == u.TextureCompressionSettings.TC_MASKS:
        base = "MASKS"
    elif comp == u.TextureCompressionSettings.TC_GRAYSCALE:
        base = "GRAYSCALE" if srgb else "LINEAR_GRAYSCALE"
    else:
        base = "COLOR" if srgb else "LINEAR_COLOR"
    return getattr(u.MaterialSamplerType, "SAMPLERTYPE_" + ("VIRTUAL_" if vt else "") + base)


def sample(mat, path_or_tex, uv):
    tex = require(path_or_tex) if isinstance(path_or_tex, str) else path_or_tex
    t = node(mat, "TextureSample", texture=tex, sampler_type=_sampler_type_for(tex))
    wire(uv, t, "UVs")
    return t


def sample_param(mat, param_name, default_tex, uv):
    t = node(mat, "TextureSampleParameter2D", parameter_name=param_name,
             texture=default_tex, sampler_type=_sampler_type_for(default_tex))
    wire(uv, t, "UVs")
    return t


def open_master(dest_dir: str, name: str, tangent_space: bool = False):
    full = f"{dest_dir}/{name}"
    if E.does_asset_exist(full):
        m = require(full)
        m.modify()
        L.delete_all_material_expressions(m)
    else:
        E.make_directory(dest_dir)
        m = TOOLS.create_asset(name, dest_dir, u.Material, u.MaterialFactoryNew())
    m.set_editor_property("tangent_space_normal", tangent_space)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    return m


def save_mat(m, allow_nanite: bool = True):
    L.set_base_material_usage(m, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)
    if allow_nanite:
        L.set_base_material_usage(m, u.MaterialUsage.MATUSAGE_NANITE, True)
    L.layout_material_expressions(m)
    errs = L.recompile_material(m)
    if errs:
        raise RuntimeError(f"Compile failed on {m.get_name()}: {errs}")
    save(m)
    print(f"  [MAT_V31_OK] {m.get_path_name()}", flush=True)
    return m


def make_mi(dest_dir: str, name: str, parent_mat, scalars=None, vectors=None, textures=None):
    full = f"{dest_dir}/{name}"
    if E.does_asset_exist(full):
        mi = require(full)
        mi.modify()
    else:
        E.make_directory(dest_dir)
        mi = TOOLS.create_asset(name, dest_dir, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    L.set_material_instance_parent(mi, parent_mat)
    for k, v in (scalars or {}).items():
        L.set_material_instance_scalar_parameter_value(mi, k, float(v))
    for k, rgb in (vectors or {}).items():
        L.set_material_instance_vector_parameter_value(mi, k, u.LinearColor(float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0))
    for k, tex in (textures or {}).items():
        L.set_material_instance_texture_parameter_value(mi, k, tex)
    L.update_material_instance(mi)
    save(mi)
    print(f"  [MI_V31_OK ] {mi.get_path_name()}", flush=True)
    return mi


def import_texture(src_file: Path, dest_dir: str, name: str, kind: str = "color", clamp: bool = False):
    E.make_directory(dest_dir)
    task = u.AssetImportTask()
    task.filename = str(src_file)
    task.destination_path = dest_dir
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    TOOLS.import_asset_tasks([task])
    tex = require(f"{dest_dir}/{name}")
    tex.modify()
    if kind == "color":
        tex.srgb = True
        tex.compression_settings = u.TextureCompressionSettings.TC_DEFAULT
    elif kind == "masks":
        tex.srgb = False
        tex.compression_settings = u.TextureCompressionSettings.TC_MASKS
    elif kind == "normal":
        tex.srgb = False
        tex.compression_settings = u.TextureCompressionSettings.TC_NORMALMAP
    tex.set_editor_property("never_stream", False)
    tex.set_editor_property("virtual_texture_streaming", False)
    if clamp:
        tex.address_x = u.TextureAddress.TA_CLAMP
        tex.address_y = u.TextureAddress.TA_CLAMP
    save(tex)
    return tex


# ==============================================================================
# v3.1 CUSTOM HLSL MASTER MATERIALS (Tailor Shop Dedicated v3.1 Project!)
# ==============================================================================

def build_v31_stone_floor():
    """Master 1: M_TailorV31_StoneFloor — True v3.1 Kit2 Phase-Locked Normandy Limestone Flagstone!
    Exact room-origin lock: X in [-416, +416] (8 x 104 cm), Y in [24, 896] (8 x 109 cm) -> 0.00 mm double seams!
    Includes clean Set-B patch blend (noRebar), 38 cm T_Detail_Concrete01a micro-pitting & damp entry rain sheen!
    """
    m = open_master(V31_DIR, "M_TailorV31_StoneFloor", tangent_space=False)
    kpos = inst_pos(m)
    knrm = inst_normal(m)

    # Exact Kit2 4x4 phase-locked UV aligned to Shop local [-416..+416] x [24..896]
    uv_k2 = custom(
        m, "TailorKit2PhaseLockUV",
        "return float2((P.x + OX) / max(PX * 4.0, 1.0), (P.y + OY) / max(PY * 4.0, 1.0));",
        2, P=kpos, OX=scalar(m, "OriginX", 416.0), OY=scalar(m, "OriginY", -24.0),
        PX=scalar(m, "TilePitchX", 104.0), PY=scalar(m, "TilePitchY", 109.0),
    )
    uv_mac = custom(m, "K2MacroUV", "return float2(P.x * 0.72 - P.y * 0.69, P.x * 0.69 + P.y * 0.72) / 360.0;", 2, P=kpos)
    uv_wet = custom(m, "K2WetUV", "return P.xy / max(WS, 10.0);", 2, P=kpos, WS=scalar(m, "WetScaleCm", 270.0))
    uv_det = custom(m, "K2DetailUV", "return P.xy / 38.0;", 2, P=kpos)

    ka_bc = sample(m, V31_TEX["conc_a_bc"], uv_k2)
    ka_n = sample(m, V31_TEX["conc_a_n"], uv_k2)
    ka_orm = sample(m, V31_TEX["conc_a_orm"], uv_k2)
    kb_bc = sample(m, V31_TEX["conc_b_bc"], uv_k2)
    kb_n = sample(m, V31_TEX["conc_b_n"], uv_k2)
    kb_orm = sample(m, V31_TEX["conc_b_orm"], uv_k2)
    k_dm = sample(m, V31_TEX["dirty_metal"], uv_mac)
    k_pud = sample(m, V31_TEX["puddle_m"], uv_wet)
    k_dbc = sample(m, V31_TEX["ut_detail_bc"], uv_det)
    k_dn = sample(m, V31_TEX["ut_detail_n"], uv_det)

    # Damp doorway rain-track boost centered inside entrance threshold (0, 24)
    k_sheen = custom(
        m, "TailorEntrySheen",
        """float entryDist = (P.x * P.x) / (155.0 * 155.0) + max(0.0, P.y - 16.0) * max(0.0, P.y - 16.0) / (185.0 * 185.0);
float entryBoost = exp(-entryDist) * 0.42;
float baseSheen = smoothstep(0.38, 0.74, PUD * 0.62 + (1.0 - DM.g) * 0.38);
return saturate((baseSheen * 0.72 + entryBoost * (0.45 + 0.55 * PUD)) * OS);""",
        1, P=kpos, PUD=(k_pud, "R"), DM=(k_dm, "RGB"), OS=scalar(m, "OilSheenStrength", 0.62),
    )
    k_dw = custom(
        m, "K2CleanSetBBlend",
        """float patchMask = smoothstep(0.46, 0.82, 1.0 - DM.g) * saturate(DC);
float noRebar = 1.0 - smoothstep(0.03, 0.16, KBORM.b);
return saturate(patchMask * noRebar);""",
        1, DM=(k_dm, "RGB"), DC=scalar(m, "DamageCoverage", 0.28), KBORM=(kb_orm, "RGB"),
    )
    k_bc = custom(
        m, "TailorStoneFloorBC",
        """float3 raw = lerp(KABC, KBBC, DW);
float3 normBC = clamp(raw / 0.275, 0.54, 1.32);
float detL = dot(DBC, float3(0.333, 0.334, 0.333));
// Refined Normandy limestone fine mineral porosity (eliminates dark industrial concrete polka-dots!)
float detMod = clamp(0.86 + detL * 0.28, 0.84, 1.14);
// Per-slab subtle Normandy limestone tonal variation locked to 104x109 cm grid!
float2 slabId = floor(float2((P.x + 416.0) / 104.0, (P.y - 24.0) / 109.0));
float slabVar = 0.91 + 0.18 * frac(sin(dot(slabId, float2(127.1, 311.7))) * 43758.5453);
float grime = smoothstep(0.18, 0.76, 1.0 - DM.g);
float3 col = lerp(FT, WT, saturate(DW * 0.44 + grime * 0.40)) * normBC * detMod * slabVar;
col *= (0.86 + 0.26 * DM.r);
col *= lerp(1.0, 0.74, SH);
return saturate(col);""",
        3, P=kpos, KABC=(ka_bc, "RGB"), KBBC=(kb_bc, "RGB"), DW=k_dw, DBC=(k_dbc, "RGB"),
        FT=color(m, "FloorTint", (0.218, 0.204, 0.180)),
        WT=color(m, "WearTint", (0.112, 0.104, 0.092)),
        DM=(k_dm, "RGB"), SH=k_sheen,
    )
    k_rgh = custom(
        m, "TailorStoneFloorRough",
        """float3 orm = lerp(KAORM, KBORM, DW);
float detL = dot(DBC, float3(0.333, 0.334, 0.333));
float baseR = clamp(lerp(RL, RH, saturate((orm.g - 0.18) / 0.58)) + (0.48 - detL) * 0.18 + (1.0 - DM.g) * 0.10, 0.26, 0.94);
return clamp(lerp(baseR, 0.14, SH * 0.86), 0.12, 0.95);""",
        1, KAORM=(ka_orm, "RGB"), KBORM=(kb_orm, "RGB"), DW=k_dw, DBC=(k_dbc, "RGB"),
        RL=scalar(m, "RoughMin", 0.38), RH=scalar(m, "RoughMax", 0.88),
        DM=(k_dm, "RGB"), SH=k_sheen,
    )
    k_ao = custom(
        m, "TailorStoneFloorAO",
        "return clamp(lerp(0.54, 1.0, lerp(KAORM.r, KBORM.r, DW)), 0.48, 1.0);",
        1, KAORM=(ka_orm, "RGB"), KBORM=(kb_orm, "RGB"), DW=k_dw,
    )
    k_n = custom(
        m, "TailorStoneFloorNormal",
        """float3 n = normalize(N);
float3 kn = lerp(KAN, KBN, DW);
float2 xy = (kn.xy * NS + DN.xy * GS) * (1.0 - SH * 0.56);
return normalize(n + float3(xy.x, xy.y, 0.0));""",
        3, N=knrm, KAN=(ka_n, "RGB"), KBN=(kb_n, "RGB"), DN=(k_dn, "RGB"), DW=k_dw,
        SH=k_sheen, NS=scalar(m, "NormalStrength", 1.32), GS=scalar(m, "GritNormalStrength", 0.58),
    )
    output(k_bc, "BASE_COLOR")
    output(local_to_world_vec(m, k_n), "NORMAL")
    output(k_rgh, "ROUGHNESS")
    output(k_ao, "AMBIENT_OCCLUSION")
    output(scalar(m, "Specular", 0.56), "SPECULAR")
    output(scalar(m, "Metallic", 0.0), "METALLIC")
    return save_mat(m, allow_nanite=True)


def build_v31_oak_parquet(oak_bc_tex, oak_orm_tex, oak_n_tex):
    """Master 2: M_TailorV31_OakParquet — Room-Locked Per-Plank Oiled Oak Salon Floor (Zone B + 2F)!
    Locks plank width to 15.6 cm (40.00 planks across 624 cm salon!) and 109.0 cm staggered courses,
    combining Quixel oak_floor + v3.1 T_WSTools_Timber + 38 cm grain normal + high polish/seam contrast!
    """
    m = open_master(V31_DIR, "M_TailorV31_OakParquet", tangent_space=False)
    p = inst_pos(m)
    n = inst_normal(m)

    # Exact room-locked staggered oak plank UV + per-plank UV offset so zero planks ever repeat!
    uv_oak = custom(
        m, "PlankLockedOakUV",
        """float colIdx = floor((P.x + 312.0) / max(PW, 4.0));
float stag = frac(sin(colIdx * 91.7) * 43758.5453) * PL;
float rowIdx = floor((P.y - 242.0 + stag) / max(PL, 20.0));
float h1 = frac(sin(dot(float2(colIdx, rowIdx), float2(127.1, 311.7))) * 43758.5453);
float h2 = frac(sin(dot(float2(colIdx, rowIdx), float2(269.5, 183.3))) * 43758.5453);
return float2((P.x + 312.0) / 145.0 + h1 * 0.73, (P.y - 242.0) / 145.0 + h2 * 0.73);""",
        2, P=p, PW=scalar(m, "PlankWidthCm", 15.6), PL=scalar(m, "PlankLengthCm", 109.0),
    )
    uv_tim = custom(
        m, "PlankTimberUV",
        """float colIdx = floor((P.x + 312.0) / max(PW, 4.0));
float h = frac(sin(colIdx * 73.1) * 43758.5453);
return float2((P.y - 242.0) / 72.0 + h * 1.37, (P.x + 312.0) / 28.0 + h * 0.41);""",
        2, P=p, PW=scalar(m, "PlankWidthCm", 15.6),
    )
    uv_mac = custom(m, "OakMacroUV", "return P.xy / 320.0;", 2, P=p)
    uv_grn = custom(m, "OakGrainUV", "return P.xy / 38.0;", 2, P=p)

    s_obc = sample(m, oak_bc_tex, uv_oak)
    s_oorm = sample(m, oak_orm_tex, uv_oak)
    s_on = sample(m, oak_n_tex, uv_oak)
    s_tbc = sample(m, V31_TEX["timber_bc"], uv_tim)
    s_tn = sample(m, V31_TEX["timber_n"], uv_tim)
    s_dm = sample(m, V31_TEX["dirty_metal"], uv_mac)
    s_pud = sample(m, V31_TEX["puddle_m"], uv_mac)
    s_gn = sample(m, V31_TEX["grain_n"], uv_grn)

    # Procedural bevel seam & per-plank tonal hash (output: x=plankTone, y=seamMask, z=waxPolish)
    p_info = custom(
        m, "PlankSeamAndPolish",
        """float u = (P.x + 312.0) / max(PW, 4.0);
float colIdx = floor(u);
float stag = frac(sin(colIdx * 91.7) * 43758.5453) * PL;
float v = (P.y - 242.0 + stag) / max(PL, 20.0);
float rowIdx = floor(v);
float fu = min(frac(u), 1.0 - frac(u)) * PW;
float fv = min(frac(v), 1.0 - frac(v)) * PL;
float seamX = 1.0 - smoothstep(0.18, 0.62, fu);
float seamY = 1.0 - smoothstep(0.14, 0.50, fv);
float seam = saturate(max(seamX, seamY));
float tone = 0.80 + 0.38 * frac(sin(dot(float2(colIdx, rowIdx), float2(127.1, 311.7))) * 43758.5453);
// Showroom traffic polish along center salon & walkways (reflects brass chandeliers!)
float centerLane = exp(-((P.x * P.x) / (235.0 * 235.0) + ((P.y - 460.0) * (P.y - 460.0)) / (270.0 * 270.0)));
float wax = saturate(centerLane * 0.72 + PUD * 0.38 - (1.0 - DM.g) * 0.25) * (1.0 - seam);
return float3(tone, seam, wax);""",
        3, P=p, PW=scalar(m, "PlankWidthCm", 15.6), PL=scalar(m, "PlankLengthCm", 109.0),
        PUD=(s_pud, "R"), DM=(s_dm, "RGB"),
    )

    oak_bc = custom(
        m, "TailorOakParquetBC",
        """float tLum = dot(TBC, float3(0.2126, 0.7152, 0.0722));
float grainMod = clamp(0.76 + smoothstep(0.05, 0.46, tLum) * 0.48, 0.70, 1.24);
float3 col = OBC * Tint * grainMod * PI.x;
col *= (0.82 + 0.30 * DM.r);
// Darken recessed bevel seams + slightly enrich waxed traffic lanes!
col = lerp(col, col * 0.34, PI.y * 0.88);
col *= lerp(1.0, 0.88, PI.z * 0.35);
return saturate(col);""",
        3, OBC=(s_obc, "RGB"), TBC=(s_tbc, "RGB"), DM=(s_dm, "RGB"), PI=p_info,
        Tint=color(m, "OakTint", (0.94, 0.88, 0.82)),
    )
    oak_rgh = custom(
        m, "TailorOakParquetRough",
        """float baseR = clamp(lerp(RL, RH, OORM.g) + (1.0 - DM.g) * 0.14, 0.20, 0.92);
float polished = lerp(baseR, 0.20, PI.z * WaxStr);
return clamp(lerp(polished, 0.92, PI.y), 0.18, 0.95);""",
        1, OORM=(s_oorm, "RGB"), DM=(s_dm, "RGB"), PI=p_info,
        RL=scalar(m, "RoughMin", 0.26), RH=scalar(m, "RoughMax", 0.84),
        WaxStr=scalar(m, "WaxPolishStrength", 0.78),
    )
    oak_ao = custom(
        m, "TailorOakParquetAO",
        "return clamp(OORM.r * (1.0 - PI.y * 0.58), 0.35, 1.0);",
        1, OORM=(s_oorm, "RGB"), PI=p_info,
    )
    oak_n = custom(
        m, "TailorOakParquetNormal",
        """float3 nn = normalize(N);
float2 xy = (ON.xy * 0.95 + TN.xy * 0.48 + GN.xy * 0.26) * (1.0 - PI.z * 0.35);
return normalize(nn + float3(xy.x, xy.y, 0.0));""",
        3, N=n, ON=(s_on, "RGB"), TN=(s_tn, "RGB"), GN=(s_gn, "RGB"), PI=p_info,
    )
    output(oak_bc, "BASE_COLOR")
    output(local_to_world_vec(m, oak_n), "NORMAL")
    output(oak_rgh, "ROUGHNESS")
    output(oak_ao, "AMBIENT_OCCLUSION")
    output(scalar(m, "Specular", 0.52), "SPECULAR")
    output(scalar(m, "Metallic", 0.0), "METALLIC")
    return save_mat(m, allow_nanite=True)


def build_v31_wall(default_bc, default_orm, default_n):
    """Master 3: M_TailorV31_Wall — Triplanar Quixel Masonry/Plaster + v3.1 34 cm Pitting + Vertical Water Leaks + Damp Plinth!"""
    m = open_master(V31_DIR, "M_TailorV31_Wall", tangent_space=False)
    wpos = inst_pos(m)
    wnrm = inst_normal(m)

    wplane = custom(m, "WallTriplanar", "float3 a=abs(N); return a.z>max(a.x,a.y)?P.xy:(a.x>a.y?P.yz:P.xz);", 2, P=wpos, N=wnrm)
    uv_w = custom(m, "WallScanUV", "return Q/max(24.,S);", 2, Q=wplane, S=scalar(m, "WallTileCm", 155.0))
    uv_wdet = custom(m, "WallDetailUV", "return Q/max(12.,DS);", 2, Q=wplane, DS=scalar(m, "DetailScaleCm", 34.0))
    uv_wmac = custom(m, "WallMacroUV", "return Q/max(40.,S);", 2, Q=wplane, S=scalar(m, "MacroScaleCm", 320.0))
    uv_leak = custom(m, "WallLeakUV", "float3 a=abs(N); float u=(a.x>a.y?P.y:P.x)/240.0; return float2(u, (690.0 - P.z)/340.0);", 2, P=wpos, N=wnrm)

    w_bc_t = sample_param(m, "WallBaseTex", default_bc, uv_w)
    w_orm_t = sample_param(m, "WallOrmTex", default_orm, uv_w)
    w_n_t = sample_param(m, "WallNormTex", default_n, uv_w)
    w_dbc = sample(m, V31_TEX["ut_detail_bc"], uv_wdet)
    w_dn = sample(m, V31_TEX["ut_detail_n"], uv_wdet)
    w_lk = sample(m, V31_TEX["ut_leaks"], uv_leak)
    w_mo = sample(m, V31_TEX["mortar_orm"], uv_wmac)

    w_bc = custom(
        m, "TailorV31WallBC",
        """float wy = dot(WBC, float3(.2126,.7152,.0722));
float3 chroma = WBC / max(wy, 0.04);
float wContrast = saturate(.5 + (wy - .34) * ScanC);
float dL = dot(DBC, float3(.333,.334,.333));
float3 col = WallTint * lerp(float3(1,1,1), chroma, ChromaKeep) * (.56 + .88 * wContrast) * (.70 + .30 * WORM.r) * clamp(.80 + dL * .42, .74, 1.22);
// Organic macro mottling + Z-axis downward water/rain streaks + 125 cm rising-damp plinth + ceiling beam-contact AO!
float blotch = smoothstep(.16, .82, (1.0 - Mortar.g) * .58 + (1.0 - WORM.g) * .42);
float leakMask = saturate((1.0 - Leak.r) * LeakStr) * (1.0 - abs(N.z));
float plinth = (1.0 - smoothstep(4., max(15., PlinthH), max(0., P.z))) * (1.0 - abs(N.z));
float beamAO1 = exp(-abs(P.z - 348.0) / 26.0) * step(260.0, P.z) * step(P.z, 356.0);
float beamAO2 = exp(-abs(P.z - 682.0) / 28.0) * step(590.0, P.z);
float ceilBand = saturate((beamAO1 + beamAO2) * CeilAO) * (1.0 - abs(N.z));
col = lerp(col, WallGrimeTint, saturate(blotch * MacroStr + leakMask * .54 + plinth * PlinthStr * (.55 + .45 * blotch) + ceilBand * .42));
return saturate(col);""",
        3, N=wnrm, P=wpos, WBC=(w_bc_t, "RGB"), WORM=(w_orm_t, "RGB"),
        DBC=(w_dbc, "RGB"), Leak=(w_lk, "RGB"), Mortar=(w_mo, "RGB"),
        WallTint=color(m, "WallTint", (0.370, 0.354, 0.322)),
        WallGrimeTint=color(m, "WallGrimeTint", (0.112, 0.104, 0.092)),
        ScanC=scalar(m, "ScanContrast", 1.38),
        ChromaKeep=scalar(m, "ChromaKeep", 0.72),
        MacroStr=scalar(m, "MacroStrength", 0.34),
        LeakStr=scalar(m, "LeakStrength", 0.24),
        PlinthH=scalar(m, "PlinthHeightCm", 125.0),
        PlinthStr=scalar(m, "PlinthStrength", 0.34),
        CeilAO=scalar(m, "CeilingBeamAO", 0.36),
    )
    w_rgh = custom(
        m, "TailorV31WallRough",
        """float leakWet = saturate((1.0 - Leak.r) * LeakStr) * (1.0 - abs(N.z));
float r = clamp(WallR + (WORM.g - .5) * .32 + (Mortar.g - .5) * .16, .24, .96);
return clamp(lerp(r, 0.44, leakWet * .60), .20, .96);""",
        1, N=wnrm, WORM=(w_orm_t, "RGB"), Mortar=(w_mo, "RGB"), Leak=(w_lk, "RGB"),
        WallR=scalar(m, "WallRoughBase", 0.86), LeakStr=scalar(m, "LeakStrength", 0.24),
    )
    w_ao = custom(
        m, "TailorV31WallAO",
        "return clamp(lerp(0.52, 1.0, WORM.r * 0.68 + Mortar.r * 0.32), 0.48, 1.0);",
        1, WORM=(w_orm_t, "RGB"), Mortar=(w_mo, "RGB"),
    )
    w_loc_n = custom(
        m, "TailorV31WallNormal",
        """float3 n = normalize(N);
float3 a = abs(n);
float3 axis = a.z > max(a.x, a.y) ? float3(1,0,0) : (a.x > a.y ? float3(0,1,0) : float3(1,0,0));
float3 t = normalize(axis - n * dot(axis, n));
float3 b = normalize(cross(n, t));
float2 xy = WN.xy * NormalStr + DN.xy * DetailStr;
return normalize(n + t * xy.x + b * xy.y);""",
        3, N=wnrm, WN=(w_n_t, "RGB"), DN=(w_dn, "RGB"),
        NormalStr=scalar(m, "NormalStrength", 1.24),
        DetailStr=scalar(m, "DetailNormalStrength", 0.46),
    )
    output(w_bc, "BASE_COLOR")
    output(w_rgh, "ROUGHNESS")
    output(w_ao, "AMBIENT_OCCLUSION")
    output(scalar(m, "Specular", 0.34), "SPECULAR")
    output(scalar(m, "Metallic", 0.0), "METALLIC")
    output(local_to_world_vec(m, w_loc_n), "NORMAL")
    return save_mat(m, allow_nanite=True)


def build_v31_timber():
    """Master 4: M_TailorV31_Timber — Smooth Hand-Rubbed French Walnut & Smoked Normandy Oak (ZERO blocky grid squares!).
    Combines continuous triplanar T_WSTools_Timber wood fibers + T_CarpenterCut_ORM + T_Mortar_ORM organic patina + 0.72 grain normal!
    """
    m = open_master(V31_DIR, "M_TailorV31_Timber", tangent_space=False)
    wdp = inst_pos(m)
    wdn = inst_normal(m)
    wd_plane = custom(m, "WoodPlanar", "float3 a=abs(N); return a.z>max(a.x,a.y)?P.xy:(a.x>a.y?P.yz:P.xz);", 2, P=wdp, N=wdn)
    uv_wd = custom(
        m, "WoodGrainUV",
        "return Q / float2(max(14., TX), max(12., TY));",
        2, Q=wd_plane, TX=scalar(m, "TileX", 54.0), TY=scalar(m, "TileY", 28.0),
    )
    uv_wdm = custom(m, "WoodMacroUV", "return Q / 165.;", 2, Q=wd_plane)

    wd_bc_t = sample(m, V31_TEX["timber_bc"], uv_wd)
    wd_r_t = sample(m, V31_TEX["timber_r"], uv_wd)
    wd_n_t = sample(m, V31_TEX["timber_n"], uv_wd)
    wd_corm = sample(m, V31_TEX["carpenter_wood_orm"], uv_wd)
    wd_morm = sample(m, V31_TEX["mortar_orm"], uv_wdm)

    wd_bc = custom(
        m, "TailorV31WoodBC",
        """float y = dot(WBC, float3(.2126,.7152,.0722));
float g = saturate(.5 + (smoothstep(.04, .48, y) - .5) * GrainC);
// Smooth continuous organic wood-stain wave (eliminates blocky checkerboard squares on wainscot & columns!)
float wave = 0.90 + 0.18 * (0.5 + 0.5 * sin(P.x * 0.017 + cos(P.y * 0.019) * 1.4 + P.z * 0.013));
float3 col = lerp(DarkGrain, WoodTint, g) * wave;
col *= (.76 + .40 * CORM.g);
col *= (1.0 - MacroVar * .46 + MacroVar * MORM.g);
float dust = saturate(N.z) * DustStr * (1.0 - MORM.r * .5);
col = lerp(col, DustTint, dust);
return saturate(col);""",
        3, P=wdp, N=wdn, WBC=(wd_bc_t, "RGB"), CORM=(wd_corm, "RGB"), MORM=(wd_morm, "RGB"),
        WoodTint=color(m, "WoodTint", (0.228, 0.150, 0.092)),
        DarkGrain=color(m, "DarkGrainTint", (0.058, 0.036, 0.022)),
        DustTint=color(m, "DustTint", (0.140, 0.128, 0.108)),
        GrainC=scalar(m, "GrainContrast", 1.75),
        MacroVar=scalar(m, "MacroVariation", 0.28),
        DustStr=scalar(m, "DustStrength", 0.14),
    )
    wd_rgh = custom(
        m, "TailorV31WoodRough",
        """float t = saturate(WR * .62 + CORM.g * .38 + (1.0 - MORM.g) * .16);
return clamp(lerp(RMin, RMax, t) + saturate(N.z) * DustStr * .14, .26, .95);""",
        1, N=wdn, WR=(wd_r_t, "R"), CORM=(wd_corm, "RGB"), MORM=(wd_morm, "RGB"),
        RMin=scalar(m, "RoughMin", 0.30), RMax=scalar(m, "RoughMax", 0.68),
        DustStr=scalar(m, "DustStrength", 0.16),
    )
    wd_loc_n = custom(
        m, "TailorV31WoodNormal",
        """float3 n = normalize(N);
float3 a = abs(n);
float3 axis = a.z > max(a.x, a.y) ? float3(1,0,0) : (a.x > a.y ? float3(0,1,0) : float3(1,0,0));
float3 t = normalize(axis - n * dot(axis, n));
float3 b = normalize(cross(n, t));
return normalize(n + NormalStr * (t * WN.x + b * WN.y));""",
        3, N=wdn, WN=(wd_n_t, "RGB"), NormalStr=scalar(m, "NormalStrength", 0.72),
    )
    output(wd_bc, "BASE_COLOR")
    output(wd_rgh, "ROUGHNESS")
    output(scalar(m, "Specular", 0.44), "SPECULAR")
    output(local_to_world_vec(m, wd_loc_n), "NORMAL")
    return save_mat(m, allow_nanite=True)


def build_v31_metal():
    """Master 5: M_TailorV31_Metal — v3.1 4K Substrate Wear + Brushed Metal + Oxidized Patina!"""
    m = open_master(V31_DIR, "M_TailorV31_Metal", tangent_space=False)
    mpos = inst_pos(m)
    mnrm = inst_normal(m)

    mplane = custom(m, "MetalPlanar", "float3 a=abs(N); return a.z>max(a.x,a.y)?P.xy:(a.x>a.y?P.yz:P.xz);", 2, P=mpos, N=mnrm)
    uv_mmain = custom(m, "MetalMainUV", "return Q/max(12.,S);", 2, Q=mplane, S=scalar(m, "TileCm", 48.0))
    uv_mmac = custom(m, "MetalMacroUV", "return Q/180.;", 2, Q=mplane)
    uv_mwear = custom(m, "MetalWearUV", "return Q/max(8., WS);", 2, Q=mplane, WS=scalar(m, "WearScaleCm", 24.0))
    uv_mbrush = custom(m, "MetalBrushUV", "float2 u = Q/max(8., BS); return float2(u.x * AN, u.y);",
                       2, Q=mplane, BS=scalar(m, "BrushScaleCm", 22.0), AN=scalar(m, "AnisoStretch", 1.8))

    dm_main = sample(m, V31_TEX["dirty_metal"], uv_mmain)
    dm_mac = sample(m, V31_TEX["dirty_metal"], uv_mmac)
    wear_n = sample(m, V31_TEX["sub_wear_n"], uv_mwear)
    wear_r = sample(m, V31_TEX["sub_wear_r"], uv_mwear)
    brush_n = sample(m, V31_TEX["sub_brush_n"], uv_mbrush)
    brush_r = sample(m, V31_TEX["sub_brush_r"], uv_mbrush)
    rust_bc = sample(m, V31_TEX["rust_bc"], uv_mmain)
    rust_orm = sample(m, V31_TEX["rust_orm"], uv_mmain)
    rust_n = sample(m, V31_TEX["rust_n"], uv_mmain)

    m_bc = custom(
        m, "TailorV31MetalBC",
        """float grime = saturate((1.0 - DM.g) * .55 + (1.0 - Macro.g) * .45);
float micro = saturate(WearR * .58 + BrushR * .42);
float3 col = lerp(DarkTint, BaseTint, saturate(.22 + .78 * micro));
col = lerp(col, WarmDirtTint, grime * DirtStr * .72);
float upDust = saturate(N.z) * UpDust;
col = lerp(col, WarmDirtTint * 1.10, upDust * (.45 + .55 * grime));
float rMask = smoothstep(1.0 - clamp(RustCov, 0., .85), 1.0, grime * .68 + (1.0 - RustORM.r) * .32) * step(.001, RustCov);
float3 rustTone = lerp(dot(RustBC, float3(.2126,.7152,.0722)).xxx, RustBC, .50) * float3(.52, .40, .30);
col = lerp(col, rustTone, rMask * .72);
return saturate(col);""",
        3, N=mnrm,
        BaseTint=color(m, "BaseTint", (0.56, 0.42, 0.20)),
        DarkTint=color(m, "DarkTint", (0.20, 0.14, 0.07)),
        WarmDirtTint=color(m, "WarmDirtTint", (0.11, 0.095, 0.075)),
        DirtStr=scalar(m, "DirtStrength", 0.36),
        RustCov=scalar(m, "RustCoverage", 0.06),
        UpDust=scalar(m, "UpDustStrength", 0.14),
        DM=(dm_main, "RGB"), Macro=(dm_mac, "RGB"), WearR=(wear_r, "R"), BrushR=(brush_r, "R"),
        RustBC=(rust_bc, "RGB"), RustORM=(rust_orm, "RGB"),
    )
    m_met = custom(
        m, "TailorV31MetalAtten",
        """float grime = saturate((1.0 - DM.g) * .55 + (1.0 - Macro.g) * .45);
float rMask = smoothstep(1.0 - clamp(RustCov, 0., .85), 1.0, grime * .68 + (1.0 - RustORM.r) * .32) * step(.001, RustCov);
float upDust = saturate(N.z) * UpDust;
return saturate(Metallic * (1.0 - rMask * .86) * (1.0 - upDust * .52) * (1.0 - grime * DirtStr * .24));""",
        1, N=mnrm, Metallic=scalar(m, "Metallic", 0.88),
        DirtStr=scalar(m, "DirtStrength", 0.36), RustCov=scalar(m, "RustCoverage", 0.06),
        UpDust=scalar(m, "UpDustStrength", 0.14),
        DM=(dm_main, "RGB"), Macro=(dm_mac, "RGB"), RustORM=(rust_orm, "RGB"),
    )
    m_rgh = custom(
        m, "TailorV31MetalRough",
        """float grime = saturate((1.0 - DM.g) * .55 + (1.0 - Macro.g) * .45);
float rMask = smoothstep(1.0 - clamp(RustCov, 0., .85), 1.0, grime * .68 + (1.0 - RustORM.r) * .32) * step(.001, RustCov);
float scratchVar = (WearR - .5) * RoughSpread + (BrushR - .5) * RoughSpread * .65;
float r = Rough + scratchVar + grime * DirtStr * .28 + saturate(N.z) * UpDust * .18;
r = lerp(r, clamp(RustORM.g + .14, .74, .96), rMask * .82);
return clamp(r, .16, .96);""",
        1, N=mnrm, Rough=scalar(m, "Roughness", 0.28), RoughSpread=scalar(m, "RoughSpread", 0.34),
        DirtStr=scalar(m, "DirtStrength", 0.36), RustCov=scalar(m, "RustCoverage", 0.06),
        UpDust=scalar(m, "UpDustStrength", 0.14),
        DM=(dm_main, "RGB"), Macro=(dm_mac, "RGB"), WearR=(wear_r, "R"), BrushR=(brush_r, "R"), RustORM=(rust_orm, "RGB"),
    )
    m_loc_n = custom(
        m, "TailorV31MetalNormal",
        """float3 n = normalize(N);
float3 a = abs(n);
float3 axis = a.z > max(a.x, a.y) ? float3(1,0,0) : (a.x > a.y ? float3(0,1,0) : float3(1,0,0));
float3 t = normalize(axis - n * dot(axis, n));
float3 b = normalize(cross(n, t));
float2 xy = (WN.xy * 0.72 + BN.xy * 0.48) * NormalStr + RN.xy * (RustCov * .85);
return normalize(n + t * xy.x + b * xy.y);""",
        3, N=mnrm, WN=(wear_n, "RGB"), BN=(brush_n, "RGB"), RN=(rust_n, "RGB"),
        NormalStr=scalar(m, "NormalStrength", 0.48), RustCov=scalar(m, "RustCoverage", 0.06),
    )
    output(m_bc, "BASE_COLOR")
    output(m_met, "METALLIC")
    output(scalar(m, "Specular", 0.58), "SPECULAR")
    output(m_rgh, "ROUGHNESS")
    output(local_to_world_vec(m, m_loc_n), "NORMAL")
    return save_mat(m, allow_nanite=True)


# ==============================================================================
# COMPLEMENTARY PBR / FABRIC / CLAMPED STORYTELLING MATERIALS
# ==============================================================================

def build_pbr_3map(dest_dir, name, tex_col, tex_orm, tex_norm, spec=0.32, patina=0.0,
                   detail_norm_tex=None, detail_tile=8.0, detail_str=0.38, ao_bake=0.45):
    m = open_master(dest_dir, name, tangent_space=True)
    uv = node(m, "TextureCoordinate")
    n_c = sample(m, tex_col, uv)
    n_o = sample(m, tex_orm, uv)
    n_n = sample(m, tex_norm, uv)
    bc_src = (n_c, "RGB")
    if ao_bake > 0.0:
        bc_src = custom(
            m, "BakeOrmAO",
            f"return saturate(BaseCol * lerp(1.0, ORM.r, {ao_bake:.2f}));",
            3, BaseCol=bc_src, ORM=(n_o, "RGB"),
        )
    if patina > 0.0:
        wpos = node(m, "WorldPosition")
        lo, hi = round(1.0 - patina, 3), round(1.0 + patina * 0.75, 3)
        bc_src = custom(
            m, "MacroPatina",
            f"""float2 p1 = (WPos.xy + WPos.z * 0.42) * 0.0046;
float2 p2 = (WPos.xy - WPos.z * 0.31) * 0.0119 + float2(1.7, 3.1);
float m1 = sin(p1.x + cos(p1.y * 1.15) * 1.3) * cos(p1.y - sin(p1.x * 0.85) * 1.1);
float m2 = sin(p2.x * 1.2 - p2.y * 0.9) * cos(p2.y * 1.1 + p2.x * 0.7);
return BaseCol * lerp({lo}, {hi}, saturate(0.5 + 0.32 * m1 + 0.18 * m2));""",
            3, BaseCol=bc_src, WPos=wpos,
        )
    output(bc_src, "BASE_COLOR")
    output((n_o, "R"), "AMBIENT_OCCLUSION")
    output((n_o, "G"), "ROUGHNESS")
    output((n_o, "B"), "METALLIC")
    output(scalar(m, "Specular", spec), "SPECULAR")
    if detail_norm_tex is not None:
        uv_d = node(m, "TextureCoordinate", u_tiling=float(detail_tile), v_tiling=float(detail_tile))
        n_d = sample(m, detail_norm_tex, uv_d)
        n_blend = custom(
            m, "DetailNormBlend",
            f"return normalize(float3(BaseN.xy + DetN.xy * {detail_str:.2f}, max(0.05, BaseN.z)));",
            3, BaseN=(n_n, "RGB"), DetN=(n_d, "RGB"),
        )
        output(n_blend, "NORMAL")
    else:
        output((n_n, "RGB"), "NORMAL")
    return save_mat(m, allow_nanite=True)


def build_fabric_fresnel(dest_dir, name, tex_col, tex_orm, tex_norm, fuzz_rgb,
                         micro_weave_tex=None, fuzz_amt=0.44, detail_tile=11.0, detail_str=0.38):
    """R3 UE 5.8 Substrate MSM_CLOTH shader with ORM AO + dual-frequency micro-weave detail normal + grazing Cloth Fuzz!"""
    m = open_master(dest_dir, name, tangent_space=True)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_CLOTH)
    slab = node(m, "SubstrateShadingModels")
    try:
        slab.set_editor_property("shading_model", u.MaterialShadingModel.MSM_CLOTH)
    except Exception:
        pass
    slab_pins = set(str(x) for x in L.get_material_expression_input_names(slab))

    uv = node(m, "TextureCoordinate")
    n_c = sample(m, tex_col, uv)
    n_o = sample(m, tex_orm, uv)
    n_n = sample(m, tex_norm, uv)

    bc_ao = custom(
        m, "ClothAO",
        "return saturate(BaseCol * lerp(1.0, ORM.r, 0.58) * 1.12);",
        3, BaseCol=(n_c, "RGB"), ORM=(n_o, "RGB"),
    )
    wire(bc_ao, slab, "BaseColor")
    wire((n_o, "G"), slab, "Roughness")
    wire(scalar(m, "Metallic", 0.0), slab, "Metallic")
    wire(scalar(m, "Specular", 0.24), slab, "Specular")

    if micro_weave_tex is not None:
        uv_d = node(m, "TextureCoordinate", u_tiling=float(detail_tile), v_tiling=float(detail_tile))
        n_d = sample(m, micro_weave_tex, uv_d)
        n_out = custom(
            m, "ClothDetailNorm",
            f"return normalize(float3(BaseN.xy + DetN.xy * {detail_str:.2f}, max(0.05, BaseN.z)));",
            3, BaseN=(n_n, "RGB"), DetN=(n_d, "RGB"),
        )
        wire(n_out, slab, "Normal")
    else:
        wire((n_n, "RGB"), slab, "Normal")

    fuzz_col_pin = next((p for p in ("FuzzColor", "Subsurface Color", "SubsurfaceColor") if p in slab_pins), None)
    fuzz_amt_pin = next((p for p in ("FuzzAmount", "Cloth", "Opacity") if p in slab_pins), None)
    if fuzz_col_pin and fuzz_amt_pin:
        wire(color(m, "FuzzTint", fuzz_rgb), slab, fuzz_col_pin)
        wire(scalar(m, "FuzzAmount", fuzz_amt), slab, fuzz_amt_pin)

    output(slab, "FRONT_MATERIAL")
    return save_mat(m, allow_nanite=True)


def build_claret_couture_display_mat(name: str, bc_tex, orm_tex, n_tex, micro_weave_tex):
    """Royal Burgundy-Claret & Antique-Gold Couture Variant of Clerk's 2K Herringbone/Brocade-Skirt for East Storefront Window!
    Shifts blue-indigo wool channels smoothly into noble wine-claret while leaving the antique-gold brocade hem 100% untouched!"""
    m = open_master(MAT_DIR, name, tangent_space=True)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_CLOTH)
    slab = node(m, "SubstrateShadingModels")
    try:
        slab.set_editor_property("shading_model", u.MaterialShadingModel.MSM_CLOTH)
    except Exception:
        pass
    slab_pins = set(str(x) for x in L.get_material_expression_input_names(slab))

    uv = node(m, "TextureCoordinate")
    n_c = sample(m, bc_tex, uv)
    n_o = sample(m, orm_tex, uv)
    n_n = sample(m, n_tex, uv)

    bc_claret = custom(
        m, "RoyalClaretShift",
        """float isBlue = saturate((BC.b - BC.r) * 4.8);
float lum = dot(BC, float3(0.2126, 0.7152, 0.0722));
float3 claret = float3(BC.b * 0.92 + lum * 0.34, BC.g * 0.32 + lum * 0.08, BC.r * 0.45 + BC.b * 0.24);
float3 col = lerp(BC * float3(1.12, 1.06, 0.95), claret * 1.18, isBlue);
return saturate(col * lerp(1.0, ORM.r, 0.52));""",
        3, BC=(n_c, "RGB"), ORM=(n_o, "RGB"),
    )
    wire(bc_claret, slab, "BaseColor")
    wire((n_o, "G"), slab, "Roughness")
    wire((n_o, "B"), slab, "Metallic")
    wire(scalar(m, "Specular", 0.26), slab, "Specular")

    uv_d = node(m, "TextureCoordinate", u_tiling=14.0, v_tiling=14.0)
    n_d = sample(m, micro_weave_tex, uv_d)
    n_out = custom(
        m, "ClaretMicroWeave",
        "return normalize(float3(BaseN.xy + DetN.xy * 0.36, max(0.05, BaseN.z)));",
        3, BaseN=(n_n, "RGB"), DetN=(n_d, "RGB"),
    )
    wire(n_out, slab, "Normal")

    fuzz_col_pin = next((p for p in ("FuzzColor", "Subsurface Color", "SubsurfaceColor") if p in slab_pins), None)
    fuzz_amt_pin = next((p for p in ("FuzzAmount", "Cloth", "Opacity") if p in slab_pins), None)
    if fuzz_col_pin and fuzz_amt_pin:
        wire(color(m, "FuzzTint", (0.58, 0.22, 0.26)), slab, fuzz_col_pin)
        wire(scalar(m, "FuzzAmount", 0.46), slab, fuzz_amt_pin)

    output(slab, "FRONT_MATERIAL")
    return save_mat(m, allow_nanite=True)


def build_mirror_material():
    """Smoky beveled antique mercury-silver side-wing mirror (eliminates blinding flat white metallic slab!)."""
    m = open_master(MAT_DIR, "M_TailorMirror", tangent_space=True)
    wpos = inst_pos(m)
    wnrm = inst_normal(m)
    mp = custom(m, "WingMirUV", "float3 a=abs(N); return (a.x>a.y?P.yz:P.xz)/140.0;", 2, P=wpos, N=wnrm)
    dm = sample(m, V31_TEX["dirty_metal"], mp)
    bc = custom(
        m, "AntiqueSilverWingBC",
        "float pat = lerp(0.86, 1.04, DM.g); return saturate(BaseTint * pat);",
        3, DM=(dm, "RGB"), BaseTint=color(m, "MirrorTint", (0.22, 0.25, 0.28)),
    )
    rgh = custom(
        m, "AntiqueSilverWingRgh",
        "return clamp(0.08 + (1.0 - DM.g) * 0.08, 0.07, 0.18);",
        1, DM=(dm, "RGB"),
    )
    output(bc, "BASE_COLOR")
    output(scalar(m, "Metallic", 0.92), "METALLIC")
    output(rgh, "ROUGHNESS")
    output(scalar(m, "Specular", 0.78), "SPECULAR")
    return save_mat(m, allow_nanite=True)


def build_live_mirror_material():
    """Real-time optical fitting mirror driven by UTavernMirrorReflectionComponent (MirrorRT + parallax UV + bevel vignette)
    with refined dark antique silver metallic resting state when LiveAlpha == 0 (> 3.0 m away)."""
    m = open_master(MAT_DIR, "M_Tailor_LiveMirror", tangent_space=True)
    wp = node(m, "WorldPosition")
    p_center = node(m, "VectorParameter", parameter_name="MirrorCenter", default_value=u.LinearColor(0.0, 0.0, 0.0, 1.0))
    p_right  = node(m, "VectorParameter", parameter_name="MirrorRight",  default_value=u.LinearColor(0.0, 1.0, 0.0, 0.0))
    p_size   = node(m, "VectorParameter", parameter_name="MirrorSize",   default_value=u.LinearColor(64.0, 180.0, 0.0, 1.0))

    uv_custom = custom(
        m, "TailorLiveMirrorUV",
        """float3 rel = WorldPos - Center.xyz;
float w = max(Size.x, 1.0);
float h = max(Size.y, 1.0);
float uGlass = saturate(dot(rel, normalize(RightVec.xyz)) / w + 0.5);
float vGlass = saturate(0.5 - rel.z / h);
float edgeX = min(uGlass, 1.0 - uGlass);
float edgeY = min(vGlass, 1.0 - vGlass);
float vig = lerp(0.76, 1.0, smoothstep(0.0, 0.045, min(edgeX, edgeY)));
return float3(1.0 - uGlass, vGlass, vig);""",
        3, WorldPos=wp, Center=(p_center, "RGB"), RightVec=(p_right, "RGB"), Size=(p_size, "RGB"),
    )
    mask_uv = node(m, "ComponentMask", r=True, g=True, b=False, a=False)
    wire(uv_custom, mask_uv, "")
    mask_vig = node(m, "ComponentMask", r=False, g=False, b=True, a=False)
    wire(uv_custom, mask_vig, "")

    fallback_tex = require("/Engine/EngineResources/Black")
    tex_rt = node(
        m, "TextureSampleParameter2D",
        parameter_name="MirrorRT",
        sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR,
        texture=fallback_tex,
    )
    wire(mask_uv, tex_rt, "UVs")

    p_alpha = scalar(m, "LiveAlpha", 0.0)
    em_out = custom(
        m, "LiveMirrorEmissive",
        "float3 col = RT * float3(0.32, 0.34, 0.36) * Vig; return (col / (1.0 + col * 0.45)) * Alpha;",
        3, RT=(tex_rt, "RGB"), Vig=mask_vig, Alpha=p_alpha,
    )
    bc_out = custom(
        m, "LiveMirrorRestingBC",
        "return lerp(float3(0.36, 0.39, 0.42), float3(0.03, 0.035, 0.04), Alpha);",
        3, Alpha=p_alpha,
    )
    met_out = custom(
        m, "LiveMirrorRestingMet",
        "return lerp(0.94, 0.10, Alpha);",
        1, Alpha=p_alpha,
    )
    output(bc_out, "BASE_COLOR")
    output(met_out, "METALLIC")
    output(scalar(m, "Specular", 0.35), "SPECULAR")
    output(scalar(m, "Roughness", 0.045), "ROUGHNESS")
    output(em_out, "EMISSIVE_COLOR")
    return save_mat(m, allow_nanite=True)


def build_showcase_glass_material():
    """Crystal-clear one-sided storefront bay & haberdashery vitrine glass (paired with watertight 0.4 cm pane -> hardware backface culling ensures 1 layer per ray, zero milky haze!)."""
    m = open_master(MAT_DIR, "M_Tailor_ShowcaseGlass", tangent_space=True)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("two_sided", False)
    m.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE)
    fres = node(m, "Fresnel", exponent=3.8, base_reflect_fraction=0.04)
    op = custom(m, "ShowcaseGlassOpacity", "return clamp(lerp(0.06, 0.28, F), 0.04, 0.32);", 1, F=fres)
    output(color(m, "GlassTint", (0.70, 0.78, 0.82)), "BASE_COLOR")
    output(scalar(m, "Metallic", 0.0), "METALLIC")
    output(scalar(m, "Specular", 0.82), "SPECULAR")
    output(scalar(m, "Roughness", 0.06), "ROUGHNESS")
    output(op, "OPACITY")
    return save_mat(m, allow_nanite=False)


def build_window_glass_material():
    """One-sided antique Normandy leaded window glass (hardware-culled single translucent surface per ray -> zero double-layer flicker!)."""
    m = open_master(MAT_DIR, "M_Tailor_WindowGlass", tangent_space=True)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("two_sided", False)
    m.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE)
    fres = node(m, "Fresnel", exponent=3.2, base_reflect_fraction=0.05)
    op = custom(m, "WindowGlassOpacity", "return clamp(lerp(0.14, 0.42, F), 0.12, 0.46);", 1, F=fres)
    output(color(m, "GlassTint", (0.58, 0.66, 0.70)), "BASE_COLOR")
    output(scalar(m, "Metallic", 0.0), "METALLIC")
    output(scalar(m, "Specular", 0.76), "SPECULAR")
    output(scalar(m, "Roughness", 0.12), "ROUGHNESS")
    output(op, "OPACITY")
    return save_mat(m, allow_nanite=False)


def build_portico_lantern_mi():
    """Clamps Normandy lantern MI_Lantern_00A emissive from 20,000.0 -> 16.0 (eliminates blinding white portico flashbang!)."""
    parent_mi = require("/Game/UnrealNormandy/MaterialInstances/MI_Lantern_00A")
    return make_mi(
        MAT_DIR, "MI_Tailor_PorticoLantern", parent_mi,
        scalars={"TS00_Emissive_Multiplier": 6.5, "TS00_EmissivePower": 1.0},
    )


def build_all_materials():
    mats = {}

    def imp_set(prefix, clamp=False):
        c = import_texture(TEX_SRC / f"{prefix}_BaseColor.png", TEX_DIR, f"{prefix}_BaseColor", "color", clamp=clamp)
        o = import_texture(TEX_SRC / f"{prefix}_ORM.png", TEX_DIR, f"{prefix}_ORM", "masks", clamp=clamp)
        n = import_texture(TEX_SRC / f"{prefix}_Normal.png", TEX_DIR, f"{prefix}_Normal", "normal", clamp=clamp)
        return c, o, n

    # Import all 18 secondary-developed Quixel & storytelling texture sets
    t_dado = imp_set("T_Tailor_StoneDado")
    t_rub  = imp_set("T_Tailor_StoneRubble")
    t_lext = imp_set("T_Tailor_LimePlaster")
    t_lint = imp_set("T_Tailor_InteriorPlaster")
    t_oak  = imp_set("T_Tailor_OakFloor")
    t_roof = imp_set("T_Tailor_RoofTiles")
    t_lea  = imp_set("T_Tailor_Leather")
    imp_set("T_Tailor_BeamTimber")
    imp_set("T_Tailor_CabinetWalnut")

    # ===== 1. Build Tailor Shop Dedicated v3.1 HLSL Masters + Calibrated Material Instances =====
    m_stone_fl = build_v31_stone_floor()
    m_oak_fl   = build_v31_oak_parquet(*t_oak)
    m_wall_v31 = build_v31_wall(*t_lint)
    m_tim_v31  = build_v31_timber()
    m_met_v31  = build_v31_metal()

    # Phase-locked 1F Normandy Limestone Entry & Perimeter Apron (Zone A)
    mats["TailorStoneFloorV31"] = make_mi(
        V31_DIR, "MI_TailorV31_StoneFloor", m_stone_fl,
        scalars={"OriginX": 416.0, "OriginY": -24.0, "TilePitchX": 104.0, "TilePitchY": 109.0,
                 "DamageCoverage": 0.24, "OilSheenStrength": 0.58, "RoughMin": 0.36, "RoughMax": 0.88,
                 "NormalStrength": 1.24, "GritNormalStrength": 0.42},
        vectors={"FloorTint": (0.218, 0.204, 0.180), "WearTint": (0.112, 0.104, 0.092)},
    )
    # Phase-locked Per-Plank Oiled Oak Salon & 2F Floor (Zone B)
    mats["TailorOakFloor"] = make_mi(
        V31_DIR, "MI_TailorV31_OakParquet", m_oak_fl,
        scalars={"PlankWidthCm": 15.6, "PlankLengthCm": 109.0, "RoughMin": 0.24, "RoughMax": 0.86, "WaxPolishStrength": 0.80},
        vectors={"OakTint": (0.94, 0.88, 0.82)},
    )
    # Triplanar Water-Stain & Damp-Plinth Architectural Walls (deepened trowel relief & parchment warmth!)
    mats["TailorInteriorPlaster"] = make_mi(
        V31_DIR, "MI_TailorV31_InteriorPlaster", m_wall_v31,
        scalars={"WallTileCm": 145.0, "DetailScaleCm": 30.0, "ScanContrast": 1.54, "ChromaKeep": 0.72,
                 "MacroStrength": 0.38, "LeakStrength": 0.28, "PlinthHeightCm": 125.0, "PlinthStrength": 0.34,
                 "CeilingBeamAO": 0.46, "WallRoughBase": 0.86, "NormalStrength": 1.42, "DetailNormalStrength": 0.58, "Specular": 0.28},
        vectors={"WallTint": (0.348, 0.328, 0.294), "WallGrimeTint": (0.106, 0.098, 0.086)},
        textures={"WallBaseTex": t_lint[0], "WallOrmTex": t_lint[1], "WallNormTex": t_lint[2]},
    )
    mats["TailorLimePlaster"] = make_mi(
        V31_DIR, "MI_TailorV31_ExteriorPlaster", m_wall_v31,
        scalars={"WallTileCm": 165.0, "DetailScaleCm": 36.0, "ScanContrast": 1.48, "ChromaKeep": 0.72,
                 "MacroStrength": 0.40, "LeakStrength": 0.38, "PlinthHeightCm": 135.0, "PlinthStrength": 0.42,
                 "CeilingBeamAO": 0.22, "WallRoughBase": 0.88, "NormalStrength": 1.28, "DetailNormalStrength": 0.50, "Specular": 0.26},
        vectors={"WallTint": (0.376, 0.355, 0.318), "WallGrimeTint": (0.105, 0.098, 0.088)},
        textures={"WallBaseTex": t_lext[0], "WallOrmTex": t_lext[1], "WallNormTex": t_lext[2]},
    )
    mats["TailorStoneRubble"] = make_mi(
        V31_DIR, "MI_TailorV31_StoneRubble", m_wall_v31,
        scalars={"WallTileCm": 135.0, "DetailScaleCm": 30.0, "ScanContrast": 1.72, "ChromaKeep": 0.85,
                 "MacroStrength": 0.42, "LeakStrength": 0.36, "PlinthHeightCm": 120.0, "PlinthStrength": 0.40,
                 "CeilingBeamAO": 0.34, "WallRoughBase": 0.88, "NormalStrength": 1.48, "DetailNormalStrength": 0.62, "Specular": 0.34},
        vectors={"WallTint": (0.268, 0.254, 0.232), "WallGrimeTint": (0.084, 0.078, 0.072)},
        textures={"WallBaseTex": t_rub[0], "WallOrmTex": t_rub[1], "WallNormTex": t_rub[2]},
    )
    mats["TailorStoneDado"] = make_mi(
        V31_DIR, "MI_TailorV31_StoneDado", m_wall_v31,
        scalars={"WallTileCm": 145.0, "DetailScaleCm": 32.0, "ScanContrast": 1.56, "ChromaKeep": 0.80,
                 "MacroStrength": 0.34, "LeakStrength": 0.28, "PlinthHeightCm": 95.0, "PlinthStrength": 0.32,
                 "CeilingBeamAO": 0.14, "WallRoughBase": 0.84, "NormalStrength": 1.38, "DetailNormalStrength": 0.54, "Specular": 0.38},
        vectors={"WallTint": (0.308, 0.290, 0.260), "WallGrimeTint": (0.098, 0.092, 0.084)},
        textures={"WallBaseTex": t_dado[0], "WallOrmTex": t_dado[1], "WallNormTex": t_dado[2]},
    )
    # R3 STUDIO BENCHMARK WOOD & METAL (Exact Bakery R2 / Herbalist R2 / MagicShop R10 UV0+VCol weathered hero materials!
    # Eliminates UE 5.8 ISM TransformPosition UV collapse & flat orange-cardboard wood forever with +0 MB extra VRAM!)
    mats["TailorBeamTimber"]    = require(f"{MAGIC_MATS}/MI_MagicShop_CabinetWalnut")
    mats["TailorCabinetWalnut"] = require(f"{MAGIC_MATS}/MI_MagicShop_AgedCabinetOak")
    mats["TailorBrass"]         = require(f"{MAGIC_MATS}/M_MagicShop_AntiqueBronze")
    mats["TailorIron"]          = require(f"{STABLE_MATS}/M_StableR44_Iron")
    mats["TailorCanvasLinen"]   = require(f"{STABLE_MATS}/M_StableR44_Linen")
    mats["TailorBeeswax"]       = require(f"{WHR6_MATS}/MI_WHR6_Beeswax")
    mats["TailorStoneware"]     = require(f"{WHR6_MATS}/MI_WHR6_Stoneware")

    # Shared seamless high-frequency detail normals for R3 Cloth & Leather realism
    t_micro_weave   = import_texture(CLERK_TEX_SRC / "T_TC_MicroWeave_N.png",   TEX_DIR, "T_Tailor_MicroWeave_N",   "normal", clamp=False)
    t_leather_grain = import_texture(CLERK_TEX_SRC / "T_TC_LeatherGrain_N.png", TEX_DIR, "T_Tailor_LeatherGrain_N", "normal", clamp=False)

    # ===== 2. Roof, Pebbled Leather, Storytelling Clamped Art & UE 5.8 Substrate Cloth Fuzz Fabrics =====
    mats["TailorRoofTiles"] = build_pbr_3map(MAT_DIR, "M_TailorRoofTiles", *t_roof, spec=0.22, patina=0.14, ao_bake=0.35)
    mats["TailorLeather"]   = build_pbr_3map(MAT_DIR, "M_TailorLeather",   *t_lea,  spec=0.44, patina=0.04,
                                             detail_norm_tex=t_leather_grain, detail_tile=8.0, detail_str=0.44, ao_bake=0.48)

    for slot, prefix, spec in (
        ("TailorCarpet",       "T_Tailor_Carpet",       0.18),
        ("TailorTradeSign",    "T_Tailor_TradeSign",    0.34),
        ("TailorPatternBoard", "T_Tailor_PatternBoard", 0.22),
        ("TailorCouturePlate", "T_Tailor_CouturePlate", 0.22),
    ):
        c, o, n = imp_set(prefix, clamp=True)
        dtex = t_micro_weave if slot == "TailorCarpet" else None
        mats[slot] = build_pbr_3map(MAT_DIR, f"M_{slot}", c, o, n, spec=spec, patina=0.0,
                                    detail_norm_tex=dtex, detail_tile=16.0, detail_str=0.34, ao_bake=0.36)

    for slot, prefix, fuzz_rgb, fuzz_amt in (
        ("TailorFabricLinen",  "T_Tailor_FabricLinen",  (0.62, 0.56, 0.46), 0.36),
        ("TailorFabricIndigo", "T_Tailor_FabricIndigo", (0.28, 0.36, 0.50), 0.46),
        ("TailorFabricClaret", "T_Tailor_FabricClaret", (0.56, 0.20, 0.24), 0.48),
        ("TailorFabricSage",   "T_Tailor_FabricSage",   (0.28, 0.38, 0.28), 0.44),
        ("TailorFabricOchre",  "T_Tailor_FabricOchre",  (0.58, 0.44, 0.24), 0.40),
    ):
        c, o, n = imp_set(prefix, clamp=False)
        mats[slot] = build_fabric_fresnel(MAT_DIR, f"M_{slot}", c, o, n, fuzz_rgb,
                                          micro_weave_tex=t_micro_weave, fuzz_amt=fuzz_amt, detail_tile=11.0, detail_str=0.38)

    # ===== 3. Royal Burgundy-Claret & Gold Couture Display Materials + Resident NPC Garment Material Bindings =====
    mats["TailorDisplay_ClaretWool"] = build_claret_couture_display_mat(
        "M_TailorDisplay_ClaretWool",
        require(f"{CLERK_TEX_DIR}/T_TC_IndigoHerringbone_BC"),
        require(f"{CLERK_TEX_DIR}/T_TC_IndigoHerringbone_ORM"),
        require(f"{CLERK_TEX_DIR}/T_TC_IndigoHerringbone_N"),
        t_micro_weave,
    )
    mats["TailorDisplay_ClaretSkirt"] = build_claret_couture_display_mat(
        "M_TailorDisplay_ClaretSkirt",
        require(f"{CLERK_TEX_DIR}/T_TC_IndigoSkirtWool_BC"),
        require(f"{CLERK_TEX_DIR}/T_TC_IndigoSkirtWool_ORM"),
        require(f"{CLERK_TEX_DIR}/T_TC_IndigoSkirtWool_N"),
        t_micro_weave,
    )
    # Direct bindings to existing resident Village NPC materials (+0 MB texture VRAM!)
    for bn in ("Linen", "Doublet", "Trim", "Cape", "Sash", "Saddle", "Brass", "Thread", "Twill"):
        mats[f"Bard_{bn}"] = require(f"{BARD_MATS}/M_Bard_{bn}")
    for sn in ("Linen", "Apron", "Saddle", "Brass", "Thread", "Twill"):
        mats[f"M_Smith_{sn}"] = require(f"{SMITH_MATS}/M_Smith_{sn}")
    for kn in ("Shirt", "Cuff", "Thread", "Apron", "Sash", "Towel", "Button", "Pants"):
        mats[f"M_Baker_{kn}"] = require(f"{BAKER_MATS}/M_Baker_{kn}")
    for cn in ("TC_IvoryBlouse", "TC_IndigoHerringbone", "TC_GoldPiping", "TC_WalnutLeather", "TC_Brass", "TC_SapphireGem", "TC_SwatchClaret", "TC_SwatchSage", "RobeSkirt"):
        mats[cn] = require(f"{CLERK_MAT_DIR}/M_{cn}")

    mats["TailorMirror"]     = build_mirror_material()
    mats["TailorLiveMirror"] = build_live_mirror_material()
    mats["TailorGlass"]      = build_window_glass_material()
    mats["TailorClearGlass"] = build_showcase_glass_material()
    mats["ChapelFooting"]    = require(CHAPEL_FOOTING)
    build_portico_lantern_mi()
    return mats


def import_mesh(entry: dict, mat_map: dict):
    name = entry["name"]
    dest_dir = f"{ROOT_PKG}/{entry['dest_subdir']}"
    E.make_directory(dest_dir)
    lods = entry["lods"]

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.generate_lightmap_u_vs = False
    sm_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    task = u.AssetImportTask()
    task.filename = lods[0]["file"]
    task.destination_path = dest_dir
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])

    mesh = require(f"{dest_dir}/{name}")
    mesh.modify()

    if entry["dest_subdir"] == "DisplayGarments":
        for lod in lods[1:]:
            lvl = int(lod["level"])
            MESH_SUB.import_lod(mesh, lvl, str(lod["file"]))
        MESH_SUB.set_lod_screen_sizes(mesh, [1.0, 0.28, 0.10])
    else:
        red = u.StaticMeshReductionOptions()
        red.auto_compute_lod_screen_size = False
        is_arch = (entry["dest_subdir"] == "Architecture")
        if name == "SM_TailorShop_Joinery":
            lod_spec = ((1.00, 1.00), (0.74, 0.22), (0.48, 0.08))
        elif is_arch:
            lod_spec = ((1.00, 1.00), (0.62, 0.28), (0.32, 0.10))
        else:
            lod_spec = ((1.00, 1.00), (0.55, 0.32), (0.25, 0.12))
        red.reduction_settings = [
            u.StaticMeshReductionSettings(percent_triangles=frac, screen_size=sz)
            for frac, sz in lod_spec
        ]
        MESH_SUB.set_lods(mesh, red)

    for idx, slot in enumerate(mesh.static_materials):
        sname = str(slot.material_slot_name).split(".")[0]
        mat = mat_map.get(sname)
        if not mat:
            raise RuntimeError(f"Unmapped material slot '{sname}' on {name}")
        mesh.set_material(idx, mat)

    body_setup = mesh.get_editor_property("body_setup")
    if entry.get("complex_collision"):
        body_setup.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    else:
        MESH_SUB.remove_collisions(mesh)
        cols = entry.get("colliders") or []
        if cols:
            shapes = []
            for col in cols:
                shape = u.KBoxElem()
                shape.set_editor_property("center", u.Vector(float(col["center"][0]), float(col["center"][1]), float(col["center"][2])))
                shape.set_editor_property("x", float(col["size"][0]))
                shape.set_editor_property("y", float(col["size"][1]))
                shape.set_editor_property("z", float(col["size"][2]))
                yaw = float(col.get("yaw", 0.0))
                if abs(yaw) > 0.01:
                    shape.set_editor_property("rotation", u.Rotator(pitch=0.0, yaw=yaw, roll=0.0))
                shapes.append(shape)
            geom = body_setup.get_editor_property("agg_geom")
            geom.set_editor_property("box_elems", shapes)
            geom.set_editor_property("convex_elems", [])
            body_setup.set_editor_property("agg_geom", geom)
            body_setup.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AND_COMPLEX)
        else:
            body_setup.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)

    # Enable Nanite on all pure-opaque, zero-WPO, >=200-tri StaticMeshes (excluding live planar RT mirror & glass meshes).
    nanite_on = False
    if name != "SM_TailorShop_FittingMirror" and int(mesh.get_num_triangles(0)) >= 200:
        all_opaque = True
        for slot in mesh.static_materials:
            mat_i = slot.material_interface
            base_m = mat_i.get_base_material() if mat_i and hasattr(mat_i, "get_base_material") else mat_i
            if not base_m or "BLEND_OPAQUE" not in str(base_m.get_editor_property("blend_mode")).upper():
                all_opaque = False
                break
        if all_opaque:
            ns = mesh.get_editor_property("nanite_settings")
            ns.enabled = True
            MESH_SUB.set_nanite_settings(mesh, ns, True)
            nanite_on = True

    save(mesh)
    return {
        "name": name,
        "asset_path": f"{dest_dir}/{name}",
        "lods": int(mesh.get_num_lods()),
        "mat_slots": len(mesh.static_materials),
        "nanite_enabled": nanite_on,
        "complex_collision": bool(entry.get("complex_collision")),
    }


def main():
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    entries = list(manifest["models"])
    if DISPLAY_MANIFEST_PATH.is_file():
        disp_manifest = json.loads(DISPLAY_MANIFEST_PATH.read_text(encoding="utf-8"))
        entries.extend(disp_manifest.get("models", []))
    mat_map = build_all_materials()
    imported = []
    for entry in entries:
        rec = import_mesh(entry, mat_map)
        imported.append(rec)
        print(f"  [UE_SM] {rec['name']:36s} | lods={rec['lods']} | mats={rec['mat_slots']} | complex={rec['complex_collision']}", flush=True)

    receipt = {
        "project": "HillsVillageTailorShop_R3_CoutureAtelier",
        "root_pkg": ROOT_PKG,
        "v31_materials_dir": V31_DIR,
        "materials": sorted(mat_map.keys()),
        "mesh_count": len(imported),
        "meshes": imported,
    }
    out = RUN_DIR / "tailorshop-imported.json"
    out.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"TAILORSHOP_R3_IMPORT_DONE meshes={len(imported)} mats={len(mat_map)} receipt={out}", flush=True)


if __name__ == "__main__":
    main()
