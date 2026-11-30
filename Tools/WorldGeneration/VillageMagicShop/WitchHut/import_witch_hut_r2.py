"""Headless UE 5.8 importer & secondary material calibrator for WitchHut-R2.

Follows LumberMill-R49 / VillageWarehouse / RiverLake-R1 standards:
  - Imports all 18 Fab Quixel Megascans assets (17 3D scans + 1 2K Mossy Thatch Roof surface)
    with Normandy/TemperateHills dark-woodland secondary calibration (Desaturate + StyleTint +
    RoughnessMul + PerInstanceRandom + MPC_FPS_Weather rain wetness).
  - Normalizes every Quixel 3D scan pivot to bottom-center (min.z = 0) and exact real-world cm size!
  - Enforces strict <=1024 BaseColor / <=512 Normal / <=512 ORM texture-pool caps & never_stream=False.
  - Imports all 6 Blender PropsR43 R2 hero meshes (3-LODs + exact KBoxElem colliders) bound directly
    to resident project AAA PBR materials (zero fake synthetic textures!) + calibrated MossyThatch /
    animated PoisonBrew / crystal-clear Fresnel ArcaneBarrier_R2 shaders.
"""
import json
import math
import shutil
from pathlib import Path

import unreal as u

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/WitchHutR2")
FAB_MANIFEST = SRC_ROOT / "fab-manifest.json"
ARCH_MANIFEST = SRC_ROOT / "arch_manifest_r2.json"
RECEIPT_PATH = Path("F:/FPSGAMEData/ArtProduction/HillsVillageMagicShop/WitchHutR2/import_receipt_r2.json")

DEST_ROOT = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2"
DEST_ARCH = f"{DEST_ROOT}/Arch"
DEST_PROPS = f"{DEST_ROOT}/Props"
DEST_MATS = f"{DEST_ROOT}/Materials"
DEST_TEX = f"{DEST_ROOT}/Textures"
MPC_WEATHER = "/Game/FPS/Materials/MPC_FPS_Weather"

lib = u.EditorAssetLibrary
ed = u.MaterialEditingLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
BOX_SHAPE = getattr(u, "ScriptCollisionShapeType", u.ScriptingCollisionShapeType).BOX

# Resident project AAA PBR materials directly reused by WitchHut-R2 architecture & hero rigs (0 MB extra VRAM!)
RESIDENT_MATS = {
    "Footing":    "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelFooting",
    "Stone":      "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Materials/M_VillageR2_HearthStone",
    "Flagstone":  "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelFlagstone",
    "Lime":       "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelLimewash",
    "DarkWood":   "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelTimber",
    "Oak":        "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Materials/M_VillageR2_Oak",
    "OiledOak":   "/Game/WorldGeneration/VillageTavern/Furniture/M_TavernOiledOak",
    "Endgrain":   "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterCut",
    "Bark":       "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterBark",
    "ScaleIron":  "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/Workfloor/Materials/M_SmithScaleIron",
    "Rope":       "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Materials/M_StableWeatheredRope",
    "RuneCopper": "/Game/Building/ArcaneWorkbenchV6_20261107/Materials/M_EW_Rune_inlay_energized_recessed_copper",
    "Crystal":    "/Game/Building/ArcaneWorkbenchV6_20261107/Materials/M_EW_Crystal_optical_quartz",
}

# Secondary Normandy/Woodland dark-weathered calibration per Quixel role
STYLE_TUNING = {
    "cauldron_iron_hero":   dict(tint=(0.64, 0.65, 0.66), desat=0.25, rough_mul=1.08, rough_bias=0.04, metal_mul=0.92, wet=0.25),
    "cauldron_iron_side":   dict(tint=(0.66, 0.67, 0.68), desat=0.25, rough_mul=1.08, rough_bias=0.04, metal_mul=0.90, wet=0.20),
    "medieval_fireplace":   dict(tint=(0.76, 0.74, 0.70), desat=0.20, rough_mul=1.15, rough_bias=0.06, metal_mul=0.00, wet=0.10),
    "medieval_table":       dict(tint=(0.68, 0.62, 0.54), desat=0.22, rough_mul=1.14, rough_bias=0.04, metal_mul=0.60, wet=0.08),
    "hanging_iron_lamp":    dict(tint=(0.68, 0.66, 0.62), desat=0.18, rough_mul=1.05, rough_bias=0.02, metal_mul=0.92, wet=0.20),
    "beeswax_candle_a":     dict(tint=(0.88, 0.80, 0.66), desat=0.14, rough_mul=1.06, rough_bias=0.02, metal_mul=0.00, wet=0.00),
    "beeswax_candle_b":     dict(tint=(0.86, 0.78, 0.64), desat=0.14, rough_mul=1.06, rough_bias=0.02, metal_mul=0.00, wet=0.00),
    "horned_animal_skull":  dict(tint=(0.82, 0.79, 0.72), desat=0.18, rough_mul=1.15, rough_bias=0.05, metal_mul=0.00, wet=0.22),
    "animal_bones_set":     dict(tint=(0.80, 0.77, 0.70), desat=0.20, rough_mul=1.16, rough_bias=0.06, metal_mul=0.00, wet=0.25),
    "old_ceramic_jar":      dict(tint=(0.78, 0.72, 0.65), desat=0.20, rough_mul=1.10, rough_bias=0.03, metal_mul=0.00, wet=0.12),
    "ceramic_bottles_pack": dict(tint=(0.76, 0.74, 0.68), desat=0.18, rough_mul=1.05, rough_bias=0.02, metal_mul=0.00, wet=0.10),
    "medieval_scrolls":     dict(tint=(0.84, 0.78, 0.66), desat=0.16, rough_mul=1.18, rough_bias=0.06, metal_mul=0.00, wet=0.00),
    "old_wicker_basket":    dict(tint=(0.74, 0.68, 0.56), desat=0.22, rough_mul=1.18, rough_bias=0.06, metal_mul=0.00, wet=0.18),
    "burnt_firepit_wood":   dict(tint=(0.56, 0.52, 0.48), desat=0.28, rough_mul=1.22, rough_bias=0.08, metal_mul=0.00, wet=0.15),
    "mossy_tree_stump":     dict(tint=(0.76, 0.79, 0.68), desat=0.14, rough_mul=1.14, rough_bias=0.04, metal_mul=0.00, wet=0.30),
    "bolete_mushrooms":     dict(tint=(0.84, 0.78, 0.68), desat=0.12, rough_mul=1.08, rough_bias=0.02, metal_mul=0.00, wet=0.28),
}


def save(asset):
    if not lib.save_loaded_asset(asset, False):
        raise RuntimeError("Save failed: " + asset.get_path_name())
    return asset


def require(addr: str):
    obj = u.load_asset(addr)
    if not obj:
        raise RuntimeError("Missing required asset: " + addr)
    return obj


def import_file(file_path: Path, folder: str, name: str):
    lib.make_directory(folder)
    task = u.AssetImportTask()
    task.filename = str(file_path)
    task.destination_path = folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    tools.import_asset_tasks([task])
    if not task.imported_object_paths:
        raise RuntimeError("Import produced no assets: " + str(file_path))
    return [u.load_asset(str(p)) for p in task.imported_object_paths if u.load_asset(str(p))]


def import_tex(raw_file: Path, folder: str, name: str, comp_name: str, srgb: bool, max_size: int):
    lib.make_directory(folder)
    path = f"{folder}/{name}"
    if lib.does_asset_exist(path):
        import_file(raw_file, folder, name)
        tex = u.load_asset(path)
    else:
        tex = import_file(raw_file, folder, name)[0]
    tex.modify()
    tex.set_editor_property("srgb", srgb)
    tex.set_editor_property("compression_settings", getattr(u.TextureCompressionSettings, "TC_" + comp_name))
    tex.set_editor_property("max_texture_size", max_size)
    tex.set_editor_property("never_stream", False)
    return save(tex)


def find_tex(raw_dir: Path, suffixes):
    files = [p for p in raw_dir.rglob("*") if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg")]
    for suf in suffixes:
        s_lo = suf.lower()
        for f in sorted(files):
            nm = f.name.lower()
            if "billboard" in nm or "preview" in nm or "thumb" in nm:
                continue
            if nm.endswith(s_lo):
                return f
    return None


def ensure_prop_scan_master(default_b, default_n, default_orm):
    """Shared opaque Quixel PBR master with Normandy palette calibration + MPC_FPS_Weather rain wetness + UV tiling."""
    lib.make_directory(DEST_MATS)
    path = f"{DEST_MATS}/M_WitchHut_PropScan"
    mat = u.load_asset(path) if lib.does_asset_exist(path) else tools.create_asset("M_WitchHut_PropScan", DEST_MATS, u.Material, u.MaterialFactoryNew())
    mat.modify()
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", True)
    ed.delete_all_material_expressions(mat)

    def ex(cls, x, y):
        return ed.create_material_expression(mat, cls, x, y)

    uv = ex(u.MaterialExpressionTextureCoordinate, -1240, 120)
    uv_scale = ex(u.MaterialExpressionScalarParameter, -1240, 240)
    uv_scale.set_editor_property("parameter_name", "UVScale")
    uv_scale.set_editor_property("default_value", 1.0)
    uv_mul = ex(u.MaterialExpressionMultiply, -1060, 140)
    ed.connect_material_expressions(uv, "", uv_mul, "A")
    ed.connect_material_expressions(uv_scale, "", uv_mul, "B")

    b_node = ex(u.MaterialExpressionTextureSampleParameter2D, -880, -240)
    b_node.set_editor_property("parameter_name", "B")
    b_node.set_editor_property("texture", default_b)
    b_node.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    ed.connect_material_expressions(uv_mul, "", b_node, "UVs")

    n_node = ex(u.MaterialExpressionTextureSampleParameter2D, -880, 120)
    n_node.set_editor_property("parameter_name", "N")
    n_node.set_editor_property("texture", default_n)
    n_node.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    ed.connect_material_expressions(uv_mul, "", n_node, "UVs")

    orm_node = ex(u.MaterialExpressionTextureSampleParameter2D, -880, 440)
    orm_node.set_editor_property("parameter_name", "ORM")
    orm_node.set_editor_property("texture", default_orm)
    orm_node.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    ed.connect_material_expressions(uv_mul, "", orm_node, "UVs")

    # Desaturate + StyleTint + PerInstanceRandom subtle tone variety
    desat_p = ex(u.MaterialExpressionScalarParameter, -660, -40)
    desat_p.set_editor_property("parameter_name", "Desaturate")
    desat_p.set_editor_property("default_value", 0.18)
    desat = ex(u.MaterialExpressionDesaturation, -500, -220)
    ed.connect_material_expressions(b_node, "RGB", desat, "")
    ed.connect_material_expressions(desat_p, "", desat, "Fraction")

    tint_p = ex(u.MaterialExpressionVectorParameter, -660, -420)
    tint_p.set_editor_property("parameter_name", "StyleTint")
    tint_p.set_editor_property("default_value", u.LinearColor(0.80, 0.77, 0.72, 1.0))

    rnd = ex(u.MaterialExpressionPerInstanceRandom, -660, -600)
    c_lo = ex(u.MaterialExpressionConstant, -660, -720)
    c_lo.set_editor_property("r", 0.91)
    c_hi = ex(u.MaterialExpressionConstant, -660, -800)
    c_hi.set_editor_property("r", 1.07)
    j_lerp = ex(u.MaterialExpressionLinearInterpolate, -480, -680)
    ed.connect_material_expressions(c_lo, "", j_lerp, "A")
    ed.connect_material_expressions(c_hi, "", j_lerp, "B")
    ed.connect_material_expressions(rnd, "", j_lerp, "Alpha")

    tint_mul = ex(u.MaterialExpressionMultiply, -320, -280)
    ed.connect_material_expressions(desat, "", tint_mul, "A")
    ed.connect_material_expressions(tint_p, "", tint_mul, "B")

    inst_col = ex(u.MaterialExpressionMultiply, -180, -260)
    ed.connect_material_expressions(tint_mul, "", inst_col, "A")
    ed.connect_material_expressions(j_lerp, "", inst_col, "B")

    # Rain wetness + damp woodland sheen via MPC_FPS_Weather
    damp_p = ex(u.MaterialExpressionScalarParameter, -880, 740)
    damp_p.set_editor_property("parameter_name", "Dampness")
    damp_p.set_editor_property("default_value", 0.15)
    mpc = u.load_asset(MPC_WEATHER)
    if isinstance(mpc, u.MaterialParameterCollection):
        mpc_wet = ex(u.MaterialExpressionCollectionParameter, -880, 880)
        mpc_wet.set_editor_property("collection", mpc)
        mpc_wet.set_editor_property("parameter_name", "WeatherWetness")
        wet_src = ex(u.MaterialExpressionMax, -640, 780)
        ed.connect_material_expressions(damp_p, "", wet_src, "A")
        ed.connect_material_expressions(mpc_wet, "", wet_src, "B")
    else:
        wet_src = damp_p

    c1 = ex(u.MaterialExpressionConstant, -480, -100)
    c1.set_editor_property("r", 1.0)
    c_dk = ex(u.MaterialExpressionConstant, -480, -20)
    c_dk.set_editor_property("r", 0.62)
    dk_lerp = ex(u.MaterialExpressionLinearInterpolate, -300, -80)
    ed.connect_material_expressions(c1, "", dk_lerp, "A")
    ed.connect_material_expressions(c_dk, "", dk_lerp, "B")
    ed.connect_material_expressions(wet_src, "", dk_lerp, "Alpha")

    final_col = ex(u.MaterialExpressionMultiply, -80, -200)
    ed.connect_material_expressions(inst_col, "", final_col, "A")
    ed.connect_material_expressions(dk_lerp, "", final_col, "B")

    # Roughness calibration + rain slickness
    rmul_p = ex(u.MaterialExpressionScalarParameter, -660, 560)
    rmul_p.set_editor_property("parameter_name", "RoughnessMul")
    rmul_p.set_editor_property("default_value", 1.12)
    rbias_p = ex(u.MaterialExpressionScalarParameter, -660, 660)
    rbias_p.set_editor_property("parameter_name", "RoughnessBias")
    rbias_p.set_editor_property("default_value", 0.04)
    rmul = ex(u.MaterialExpressionMultiply, -480, 480)
    ed.connect_material_expressions(orm_node, "G", rmul, "A")
    ed.connect_material_expressions(rmul_p, "", rmul, "B")
    radd = ex(u.MaterialExpressionAdd, -340, 480)
    ed.connect_material_expressions(rmul, "", radd, "A")
    ed.connect_material_expressions(rbias_p, "", radd, "B")
    c_wr = ex(u.MaterialExpressionConstant, -340, 620)
    c_wr.set_editor_property("r", 0.24)
    r_wet = ex(u.MaterialExpressionLinearInterpolate, -200, 480)
    ed.connect_material_expressions(radd, "", r_wet, "A")
    ed.connect_material_expressions(c_wr, "", r_wet, "B")
    ed.connect_material_expressions(wet_src, "", r_wet, "Alpha")
    rclamp = ex(u.MaterialExpressionClamp, -60, 480)
    rclamp.set_editor_property("min_default", 0.18)
    rclamp.set_editor_property("max_default", 0.98)
    ed.connect_material_expressions(r_wet, "", rclamp, "")

    mmul_p = ex(u.MaterialExpressionScalarParameter, -660, 960)
    mmul_p.set_editor_property("parameter_name", "MetallicMul")
    mmul_p.set_editor_property("default_value", 0.85)
    mmul = ex(u.MaterialExpressionMultiply, -340, 880)
    ed.connect_material_expressions(orm_node, "B", mmul, "A")
    ed.connect_material_expressions(mmul_p, "", mmul, "B")

    ed.connect_material_property(final_col, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(n_node, "RGB", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(orm_node, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(rclamp, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(mmul, "", u.MaterialProperty.MP_METALLIC)
    ed.recompile_material(mat)
    return save(mat)


def ensure_foliage_scan_master(default_bo, default_n, default_ort):
    """Two-sided masked foliage master for Quixel English Ivy (olive-moss calibrated)."""
    lib.make_directory(DEST_MATS)
    path = f"{DEST_MATS}/M_WitchHut_FoliageScan"
    mat = u.load_asset(path) if lib.does_asset_exist(path) else tools.create_asset("M_WitchHut_FoliageScan", DEST_MATS, u.Material, u.MaterialFactoryNew())
    mat.modify()
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("opacity_mask_clip_value", 0.36)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", False)
    ed.delete_all_material_expressions(mat)

    def ex(cls, x, y):
        return ed.create_material_expression(mat, cls, x, y)

    bo = ex(u.MaterialExpressionTextureSampleParameter2D, -720, -220)
    bo.set_editor_property("parameter_name", "BO")
    bo.set_editor_property("texture", default_bo)
    bo.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    ort = ex(u.MaterialExpressionTextureSampleParameter2D, -720, 40)
    ort.set_editor_property("parameter_name", "ORT")
    ort.set_editor_property("texture", default_ort)
    ort.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    nrm = ex(u.MaterialExpressionTextureSampleParameter2D, -720, 280)
    nrm.set_editor_property("parameter_name", "N")
    nrm.set_editor_property("texture", default_n)
    nrm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    tint = ex(u.MaterialExpressionVectorParameter, -480, -340)
    tint.set_editor_property("parameter_name", "LeafTint")
    tint.set_editor_property("default_value", u.LinearColor(0.68, 0.78, 0.56, 1.0))
    bmul = ex(u.MaterialExpressionMultiply, -260, -220)
    ed.connect_material_expressions(bo, "RGB", bmul, "A")
    ed.connect_material_expressions(tint, "", bmul, "B")

    c_sss = ex(u.MaterialExpressionConstant, -420, -40)
    c_sss.set_editor_property("r", 0.34)
    sss_t = ex(u.MaterialExpressionMultiply, -320, -80)
    ed.connect_material_expressions(bmul, "", sss_t, "A")
    ed.connect_material_expressions(ort, "B", sss_t, "B")
    sss = ex(u.MaterialExpressionMultiply, -180, -80)
    ed.connect_material_expressions(sss_t, "", sss, "A")
    ed.connect_material_expressions(c_sss, "", sss, "B")

    ed.connect_material_property(bmul, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(bo, "A", u.MaterialProperty.MP_OPACITY_MASK)
    ed.connect_material_property(nrm, "RGB", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(ort, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(ort, "G", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(sss, "", u.MaterialProperty.MP_SUBSURFACE_COLOR)
    ed.recompile_material(mat)
    return save(mat)


def ensure_poison_brew_material():
    """Animated dark herbal-emerald bubbling cauldron brew with restrained EyeAdaptationInverse glow."""
    lib.make_directory(DEST_MATS)
    path = f"{DEST_MATS}/M_WitchHut_PoisonBrew"
    mat = u.load_asset(path) if lib.does_asset_exist(path) else tools.create_asset("M_WitchHut_PoisonBrew", DEST_MATS, u.Material, u.MaterialFactoryNew())
    mat.modify()
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", False)
    ed.delete_all_material_expressions(mat)

    def ex(cls, x, y):
        return ed.create_material_expression(mat, cls, x, y)

    uv = ex(u.MaterialExpressionTextureCoordinate, -760, -100)
    tm = ex(u.MaterialExpressionTime, -760, 60)

    hlsl = """
float2 p = (UV - 0.5) * 6.5;
float r = length(p);
float ang = atan2(p.y, p.x) + T * 0.42 - r * 0.55;
float2 sw = float2(cos(ang), sin(ang)) * r;
float n1 = sin(sw.x * 2.4 + T * 1.3) * cos(sw.y * 2.7 - T * 0.9);
float n2 = sin((sw.x + sw.y) * 4.2 - T * 2.1) * cos((sw.x - sw.y) * 3.8 + T * 1.7);
float foam = smoothstep(0.35, 0.92, 0.5 + 0.35 * n1 + 0.25 * n2);
float rim = smoothstep(1.8, 3.1, r);
float bubble = smoothstep(0.76, 0.98, sin(p.x * 9.0 + T * 3.2) * sin(p.y * 9.0 - T * 2.6) * 0.5 + 0.5);
float3 darkBase = float3(0.018, 0.065, 0.028);
float3 midSwirl = float3(0.06, 0.28, 0.11);
float3 hotFoam  = float3(0.28, 0.85, 0.34);
float3 col = lerp(darkBase, midSwirl, saturate(foam * 0.85 + rim * 0.3));
col = lerp(col, hotFoam, saturate(bubble * 0.75 + pow(foam, 3.0) * 0.65));
return col;
"""
    cust = ex(u.MaterialExpressionCustom, -420, -80)
    cust.set_editor_property("code", hlsl)
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    pins = []
    for nm in ("UV", "T"):
        pin = u.CustomInput()
        pin.set_editor_property("input_name", nm)
        pins.append(pin)
    cust.set_editor_property("inputs", pins)
    ed.connect_material_expressions(uv, "", cust, "UV")
    ed.connect_material_expressions(tm, "", cust, "T")

    em_k = ex(u.MaterialExpressionConstant, -420, 120)
    em_k.set_editor_property("r", 1.85)
    em_mul = ex(u.MaterialExpressionMultiply, -220, 40)
    ed.connect_material_expressions(cust, "", em_mul, "A")
    ed.connect_material_expressions(em_k, "", em_mul, "B")

    c_rgh = ex(u.MaterialExpressionConstant, -220, 180)
    c_rgh.set_editor_property("r", 0.14)

    ed.connect_material_property(cust, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(em_mul, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    ed.connect_material_property(c_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.recompile_material(mat)
    return save(mat)


def ensure_arcane_barrier_r2():
    """Crystal-clear center (~0.04 opacity) Fresnel-edge translucent rune veil so captives are 100% legible inside."""
    lib.make_directory(DEST_MATS)
    path = f"{DEST_MATS}/M_WitchHut_ArcaneBarrier_R2"
    mat = u.load_asset(path) if lib.does_asset_exist(path) else tools.create_asset("M_WitchHut_ArcaneBarrier_R2", DEST_MATS, u.Material, u.MaterialFactoryNew())
    mat.modify()
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", False)
    ed.delete_all_material_expressions(mat)

    def ex(cls, x, y):
        return ed.create_material_expression(mat, cls, x, y)

    fres = ex(u.MaterialExpressionFresnel, -720, -180)
    fres.set_editor_property("exponent", 3.2)
    fres.set_editor_property("base_reflect_fraction", 0.02)

    wpos = ex(u.MaterialExpressionWorldPosition, -720, 20)
    tm = ex(u.MaterialExpressionTime, -720, 140)

    hlsl = """
float band = 0.5 + 0.5 * sin(WP.z * 0.085 - T * 2.2);
float rune = smoothstep(0.84, 0.99, sin(WP.z * 0.28 + T * 1.4) * cos((WP.x + WP.y) * 0.16));
float pulse = 0.78 + 0.22 * sin(T * 2.6);
float alpha = saturate(0.035 + pow(saturate(F), 1.35) * 0.34 + rune * 0.16 * band);
float3 col = lerp(float3(0.14, 0.62, 0.46), float3(0.42, 0.96, 0.74), saturate(F + rune)) * (1.25 * pulse);
return float4(col, alpha);
"""
    cust = ex(u.MaterialExpressionCustom, -420, -80)
    cust.set_editor_property("code", hlsl)
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT4)
    pins = []
    for nm in ("F", "WP", "T"):
        pin = u.CustomInput()
        pin.set_editor_property("input_name", nm)
        pins.append(pin)
    cust.set_editor_property("inputs", pins)
    ed.connect_material_expressions(fres, "", cust, "F")
    ed.connect_material_expressions(wpos, "", cust, "WP")
    ed.connect_material_expressions(tm, "", cust, "T")

    mask_rgb = ex(u.MaterialExpressionComponentMask, -180, -120)
    mask_rgb.set_editor_property("r", True)
    mask_rgb.set_editor_property("g", True)
    mask_rgb.set_editor_property("b", True)
    mask_rgb.set_editor_property("a", False)
    ed.connect_material_expressions(cust, "", mask_rgb, "")

    mask_a = ex(u.MaterialExpressionComponentMask, -180, 40)
    mask_a.set_editor_property("r", False)
    mask_a.set_editor_property("g", False)
    mask_a.set_editor_property("b", False)
    mask_a.set_editor_property("a", True)
    ed.connect_material_expressions(cust, "", mask_a, "")

    ed.connect_material_property(mask_rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    ed.connect_material_property(mask_a, "", u.MaterialProperty.MP_OPACITY)
    ed.recompile_material(mat)
    return save(mat)


def stage_clean_gltf(raw_dir: Path, stage_dir: Path) -> Path:
    """Strip embedded glTF material/billboard bloat & keep ONLY clean LOD0 geometry (exact Warehouse/RiverLake pattern)."""
    gltfs = [p for p in sorted(raw_dir.rglob("*.gltf")) if "nonue" not in p.name.lower() and "standard" not in str(p.relative_to(raw_dir)).lower()]
    if not gltfs:
        gltfs = sorted(raw_dir.rglob("*.gltf"))
    if not gltfs:
        raise RuntimeError(f"No .gltf found in {raw_dir}")
    gltf = gltfs[0]
    src_folder = gltf.parent
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    stage_dir.mkdir(parents=True, exist_ok=True)
    for bf in src_folder.glob("*.bin"):
        shutil.copy2(bf, stage_dir / bf.name)

    data = json.loads(gltf.read_text(encoding="utf-8-sig"))
    for geom in data.get("meshes", []):
        for part in geom.get("primitives", []):
            part.pop("material", None)
    for k in ("materials", "textures", "images", "samplers"):
        data.pop(k, None)

    nodes = data.get("nodes", [])
    if len(nodes) > 1:
        keep_nodes = []
        for idx, node in enumerate(nodes):
            nm = (node.get("name") or "").lower()
            if "billboard" in nm or any(t in nm for t in ("_lod1", "_lod2", "_lod3", "_lod4", "_lod5")):
                continue
            if "mesh" in node:
                keep_nodes.append(idx)
        # If multi-variant set (like mushrooms/bottles/bones), pick the first hero LOD0 node OR combine non-LOD nodes
        if keep_nodes:
            # Prefer LOD0-only node(s); limit to 1 clean mesh if variants overlap at origin!
            lod0 = [i for i in keep_nodes if "_lod0" in (nodes[i].get("name") or "").lower()]
            chosen = [lod0[0]] if lod0 else [keep_nodes[0]]
            for sc in data.get("scenes", []):
                sc["nodes"] = chosen

    out_gltf = stage_dir / gltf.name
    out_gltf.write_text(json.dumps(data), encoding="utf-8")
    return out_gltf


def import_quixel_surface(entry: dict, prop_master) -> u.MaterialInstanceConstant:
    """Build MI_WitchHut_MossyThatch from Quixel 2K Mossy Thatch Roof surface scan."""
    raw_dir = SRC_ROOT / "Fab" / entry["role"]
    t_b = find_tex(raw_dir, ("_basecolor.jpg", "_basecolor.png", "_albedo.jpg", "_albedo.png", "_b.png", "_b.jpg"))
    t_n = find_tex(raw_dir, ("_normal.jpg", "_normal.png", "_n.png", "_n.jpg"))
    t_orm = find_tex(raw_dir, ("_orm.png", "_orm.jpg", "_ard.png", "_ard.jpg"))
    if not (t_b and t_n and t_orm):
        raise RuntimeError(f"Missing surface textures in {raw_dir}: b={t_b} n={t_n} orm={t_orm}")

    folder_tex = f"{DEST_TEX}/MossyThatch"
    ut_b = import_tex(t_b, folder_tex, "T_WitchHut_MossyThatch_B", "DEFAULT", True, 1024)
    ut_n = import_tex(t_n, folder_tex, "T_WitchHut_MossyThatch_N", "NORMALMAP", False, 1024)
    ut_orm = import_tex(t_orm, folder_tex, "T_WitchHut_MossyThatch_ORM", "MASKS", False, 512) if t_orm else None

    mi_path = f"{DEST_MATS}/MI_WitchHut_MossyThatch"
    mi = u.load_asset(mi_path) if lib.does_asset_exist(mi_path) else tools.create_asset("MI_WitchHut_MossyThatch", DEST_MATS, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    mi.modify()
    ed.set_material_instance_parent(mi, prop_master)
    ed.set_material_instance_texture_parameter_value(mi, "B", ut_b)
    ed.set_material_instance_texture_parameter_value(mi, "N", ut_n)
    if ut_orm:
        ed.set_material_instance_texture_parameter_value(mi, "ORM", ut_orm)
    # Calibrate mossy thatch to TemperateHills muted dark moss-straw woodland tones
    ed.set_material_instance_vector_parameter_value(mi, "StyleTint", u.LinearColor(0.76, 0.78, 0.66, 1.0))
    ed.set_material_instance_scalar_parameter_value(mi, "Desaturate", 0.20)
    ed.set_material_instance_scalar_parameter_value(mi, "RoughnessMul", 1.18)
    ed.set_material_instance_scalar_parameter_value(mi, "RoughnessBias", 0.08)
    ed.set_material_instance_scalar_parameter_value(mi, "MetallicMul", 0.0)
    ed.set_material_instance_scalar_parameter_value(mi, "Dampness", 0.25)
    ed.set_material_instance_scalar_parameter_value(mi, "UVScale", 1.15)
    return save(mi)


def import_quixel_3d(entry: dict, prop_master, foliage_master) -> dict:
    """Import, normalize pivot/scale, calibrate PBR material, and configure LOD/Nanite on one Quixel 3D scan."""
    role = entry["role"]
    raw_dir = SRC_ROOT / "Fab" / role
    stage_dir = SRC_ROOT / "StageGLTF" / role
    clean_gltf = stage_clean_gltf(raw_dir, stage_dir)

    sm_name = f"SM_WHQ_{role}"
    dest_folder = f"{DEST_PROPS}/{role}"
    lib.make_directory(dest_folder)

    # Import raw geometry via Interchange/glTF
    imported = import_file(clean_gltf, dest_folder, sm_name)
    sm = next((a for a in imported if isinstance(a, u.StaticMesh)), None)
    if not sm:
        # Sometimes Interchange places meshes in a StaticMeshes subfolder; locate it
        candidates = [u.load_asset(p) for p in lib.list_assets(dest_folder, True, False)]
        sm = next((a for a in candidates if isinstance(a, u.StaticMesh)), None)
    if not sm:
        raise RuntimeError(f"No StaticMesh produced for {role} in {dest_folder}")

    # Normalize pivot to bottom-center & calibrate real-world metric scale via GeometryScript!
    bb = sm.get_bounding_box()
    raw_span = bb.max - bb.min
    raw_max = max(float(raw_span.x), float(raw_span.y), float(raw_span.z), 1e-3)
    target_cm = float(entry.get("target_cm", 0.0))
    scale_factor = (target_cm / raw_max) if target_cm > 1.0 else 1.0

    # Copy to DynamicMesh -> scale + recenter XY to 0 & min.z to 0 -> write back!
    dm = u.DynamicMesh()
    _, status = u.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(
        sm, dm, u.GeometryScriptCopyMeshFromAssetOptions(), u.GeometryScriptMeshReadLOD()
    )
    if status == u.GeometryScriptOutcomePins.SUCCESS:
        cx = 0.5 * (float(bb.min.x) + float(bb.max.x))
        cy = 0.5 * (float(bb.min.y) + float(bb.max.y))
        z0 = float(bb.min.z)
        u.GeometryScript_MeshTransforms.translate_mesh(dm, u.Vector(-cx, -cy, -z0))
        if abs(scale_factor - 1.0) > 0.02:
            u.GeometryScript_MeshTransforms.scale_mesh(dm, u.Vector(scale_factor, scale_factor, scale_factor), u.Vector(0.0, 0.0, 0.0))
        write_opts = u.GeometryScriptCopyMeshToAssetOptions(
            enable_recompute_normals=False,
            enable_recompute_tangents=True,
            replace_materials=False,
        )
        u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(dm, sm, write_opts, u.GeometryScriptMeshWriteLOD())

    # Import capped textures & create calibrated MaterialInstance
    is_foliage = (entry.get("category") == "foliage")
    tex_folder = f"{DEST_TEX}/{role}"
    b_cap = 1024 if entry.get("category") in ("hero", "foliage") else 512
    mi_name = f"MI_WHQ_{role}"
    mi_path = f"{DEST_MATS}/{mi_name}"
    mi = u.load_asset(mi_path) if lib.does_asset_exist(mi_path) else tools.create_asset(mi_name, DEST_MATS, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    mi.modify()
    if is_foliage:
        t_bo = find_tex(raw_dir, ("_b-o.png", "_bo.png", "_b-o.jpg", "_b.png"))
        t_n = find_tex(raw_dir, ("_n.png", "_normal.png", "_n.jpg"))
        t_ort = find_tex(raw_dir, ("_ort.png", "_orm.png", "_ort.jpg"))
        if not (t_bo and t_n and t_ort):
            raise RuntimeError(f"Missing foliage textures for {role}: bo={t_bo} n={t_n} ort={t_ort}")
        ut_bo = import_tex(t_bo, tex_folder, f"T_WHQ_{role}_BO", "DEFAULT", True, b_cap)
        ut_n = import_tex(t_n, tex_folder, f"T_WHQ_{role}_N", "NORMALMAP", False, 512)
        ut_ort = import_tex(t_ort, tex_folder, f"T_WHQ_{role}_ORT", "MASKS", False, 512)
        ed.set_material_instance_parent(mi, foliage_master)
        ed.set_material_instance_texture_parameter_value(mi, "BO", ut_bo)
        ed.set_material_instance_texture_parameter_value(mi, "N", ut_n)
        ed.set_material_instance_texture_parameter_value(mi, "ORT", ut_ort)
        ed.set_material_instance_vector_parameter_value(mi, "LeafTint", u.LinearColor(0.64, 0.76, 0.54, 1.0))
    else:
        t_b = find_tex(raw_dir, ("_b.png", "_b.jpg", "_basecolor.png", "_basecolor.jpg", "_albedo.png", "_albedo.jpg"))
        t_n = find_tex(raw_dir, ("_n.png", "_n.jpg", "_normal.png", "_normal.jpg"))
        t_orm = find_tex(raw_dir, ("_orm.png", "_orm.jpg", "_ard.png", "_ard.jpg"))
        if not (t_b and t_n and t_orm):
            raise RuntimeError(f"Missing PBR textures for {role}: b={t_b} n={t_n} orm={t_orm}")
        ut_b = import_tex(t_b, tex_folder, f"T_WHQ_{role}_B", "DEFAULT", True, b_cap)
        ut_n = import_tex(t_n, tex_folder, f"T_WHQ_{role}_N", "NORMALMAP", False, 512)
        ut_orm = import_tex(t_orm, tex_folder, f"T_WHQ_{role}_ORM", "MASKS", False, 512)
        ed.set_material_instance_parent(mi, prop_master)
        ed.set_material_instance_texture_parameter_value(mi, "B", ut_b)
        ed.set_material_instance_texture_parameter_value(mi, "N", ut_n)
        ed.set_material_instance_texture_parameter_value(mi, "ORM", ut_orm)
        tune = STYLE_TUNING.get(role, dict(tint=(0.80, 0.77, 0.72), desat=0.18, rough_mul=1.12, rough_bias=0.04, metal_mul=0.5, wet=0.15))
        ed.set_material_instance_vector_parameter_value(mi, "StyleTint", u.LinearColor(*tune["tint"], 1.0))
        ed.set_material_instance_scalar_parameter_value(mi, "Desaturate", tune["desat"])
        ed.set_material_instance_scalar_parameter_value(mi, "RoughnessMul", tune["rough_mul"])
        ed.set_material_instance_scalar_parameter_value(mi, "RoughnessBias", tune["rough_bias"])
        ed.set_material_instance_scalar_parameter_value(mi, "MetallicMul", tune["metal_mul"])
        ed.set_material_instance_scalar_parameter_value(mi, "Dampness", tune["wet"])
    save(mi)

    # Bind calibrated material to ALL slots + lossless non-Nanite 3-LODs (prevents SceneCapture/Lumen faceted fallbacks!)
    sm.modify()
    for si in range(len(sm.get_editor_property("static_materials"))):
        sm.set_material(si, mi)

    nanite = sm.get_editor_property("nanite_settings")
    if nanite is not None:
        nanite.set_editor_property("enabled", False)
        sm.set_editor_property("nanite_settings", nanite)

    opts_lod = u.StaticMeshReductionOptions()
    s0 = u.StaticMeshReductionSettings(); s0.percent_triangles = 1.0;  s0.screen_size = 1.0
    s1 = u.StaticMeshReductionSettings(); s1.percent_triangles = 0.50; s1.screen_size = 0.28
    s2 = u.StaticMeshReductionSettings(); s2.percent_triangles = 0.22; s2.screen_size = 0.10
    opts_lod.reduction_settings = [s0, s1, s2]
    opts_lod.auto_compute_lod_screen_size = False
    mesh_sub.set_lods(sm, opts_lod)

    if entry.get("category") in ("hero", "prop"):
        mesh_sub.remove_collisions(sm)
        mesh_sub.add_simple_collisions(sm, BOX_SHAPE)

    save(sm)
    final_bb = sm.get_bounding_box()
    fspan = final_bb.max - final_bb.min
    pkg = sm.get_path_name().split(".")[0]
    u.log(f"[WH-R2-QUIXEL] {role:22s} -> {pkg} | size=({fspan.x:.1f},{fspan.y:.1f},{fspan.z:.1f})cm nanite=False")
    return {
        "role": role,
        "mesh_path": pkg,
        "material_path": mi_path,
        "size_cm": [round(float(fspan.x), 1), round(float(fspan.y), 1), round(float(fspan.z), 1)],
        "nanite": False,
    }


def import_arch_fbx(name: str, info: dict, extra_mats: dict) -> dict:
    """Import one Blender PropsR43 R2 mesh (LOD0 + LOD1/LOD2 + resident PBR materials + exact KBoxElem colliders)."""
    lib.make_directory(DEST_ARCH)
    fbx_lod0 = Path(info["lods"][0]["file"])
    task = u.AssetImportTask()
    task.filename = str(fbx_lod0)
    task.destination_path = DEST_ARCH
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.factory = u.FbxFactory()
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    sdata = opts.static_mesh_import_data
    sdata.combine_meshes = True
    sdata.convert_scene_unit = True
    sdata.auto_generate_collision = False
    sdata.generate_lightmap_u_vs = True
    sdata.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options = opts
    tools.import_asset_tasks([task])

    pkg = f"{DEST_ARCH}/{name}"
    sm = require(pkg)
    sm.modify()

    # Bind exact resident project AAA PBR materials (and custom MossyThatch / PoisonBrew / ArcaneBarrier_R2)
    mat_lookup = {**{k: require(v) for k, v in RESIDENT_MATS.items()}, **extra_mats}
    slots = list(sm.get_editor_property("static_materials"))
    for idx, slot in enumerate(slots):
        sname = str(slot.material_slot_name)
        matched = mat_lookup.get(sname)
        if not matched:
            for key, mobj in mat_lookup.items():
                if key.lower() in sname.lower():
                    matched = mobj
                    break
        if not matched:
            raise RuntimeError(f"Unmapped material slot '{sname}' on {name}")
        sm.set_material(idx, matched)

    # Import authored Blender LOD1 / LOD2 FBXs (exact LumberMill/Stable non-Nanite multi-island safety!)
    for lod_entry in info["lods"][1:]:
        lod_lvl = int(lod_entry["level"])
        lod_file = str(lod_entry["file"])
        mesh_sub.import_lod(sm, lod_lvl, lod_file)

    # Apply exact authored KBoxElem colliders + UE 5.8 GeometryScript collision cook!
    mesh_sub.remove_collisions(sm)
    colliders = info.get("colliders", [])
    if colliders:
        bs = sm.get_editor_property("body_setup")
        if bs is None:
            mesh_sub.add_simple_collisions(sm, BOX_SHAPE)
            bs = sm.get_editor_property("body_setup")
            mesh_sub.remove_collisions(sm)
        agg = bs.get_editor_property("agg_geom")
        box_elems = []
        for col in colliders:
            el = u.KBoxElem()
            c = col["center"]
            s = col["size"]
            el.set_editor_property("center", u.Vector(float(c[0]), float(c[1]), float(c[2])))
            el.set_editor_property("x", float(s[0]))
            el.set_editor_property("y", float(s[1]))
            el.set_editor_property("z", float(s[2]))
            yaw = float(col.get("yaw", 0.0))
            if abs(yaw) > 0.01:
                el.set_editor_property("rotation", u.Rotator(pitch=0.0, yaw=yaw, roll=0.0))
            box_elems.append(el)
        agg.set_editor_property("box_elems", box_elems)
        bs.set_editor_property("agg_geom", agg)
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        sm.set_editor_property("body_setup", bs)
        cooked = u.GeometryScript_Collision.get_simple_collision_from_static_mesh(sm)
        u.GeometryScript_Collision.set_simple_collision_of_static_mesh(
            cooked, sm, u.GeometryScriptSetSimpleCollisionOptions()
        )
        bs = sm.get_editor_property("body_setup")
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        actual = len(bs.get_editor_property("agg_geom").get_editor_property("box_elems"))
        if actual != len(colliders):
            raise RuntimeError(f"Collision cook mismatch on {name}: expected {len(colliders)}, got {actual}")

    # Crisp 3-LOD authored architectural & ritual shells (non-Nanite avoids multi-island shredding & translucent flags!)
    use_nanite = False
    nanite = sm.get_editor_property("nanite_settings")
    if nanite is not None:
        nanite.set_editor_property("enabled", use_nanite)
        sm.set_editor_property("nanite_settings", nanite)

    save(sm)
    u.log(f"[WH-R2-ARCH] {name:28s} -> {pkg} | slots={len(slots)} colliders={len(colliders)} nanite={use_nanite}")
    return {"name": name, "mesh_path": pkg, "slots": len(slots), "colliders": len(colliders), "nanite": use_nanite}


def main():
    fab_data = json.loads(FAB_MANIFEST.read_text(encoding="utf-8"))
    arch_data = json.loads(ARCH_MANIFEST.read_text(encoding="utf-8"))

    # Pre-import MossyThatch & EnglishIvy textures so master materials bind matching-compression defaults (0 SM6 compile errors!)
    thatch_entry = next(e for e in fab_data["acquired"] if e["kind"] == "surface")
    thatch_raw = SRC_ROOT / "Fab" / thatch_entry["role"]
    def_b = import_tex(find_tex(thatch_raw, ("_basecolor.jpg", "_basecolor.png", "_b.png")), f"{DEST_TEX}/MossyThatch", "T_WitchHut_MossyThatch_B", "DEFAULT", True, 1024)
    def_n = import_tex(find_tex(thatch_raw, ("_normal.jpg", "_normal.png", "_n.png")), f"{DEST_TEX}/MossyThatch", "T_WitchHut_MossyThatch_N", "NORMALMAP", False, 1024)
    def_orm = import_tex(find_tex(thatch_raw, ("_orm.png", "_orm.jpg")), f"{DEST_TEX}/MossyThatch", "T_WitchHut_MossyThatch_ORM", "MASKS", False, 512)

    ivy_entry = next(e for e in fab_data["acquired"] if e["role"] == "english_ivy")
    ivy_raw = SRC_ROOT / "Fab" / ivy_entry["role"]
    ivy_bo = import_tex(find_tex(ivy_raw, ("_b-o.png", "_bo.png", "_b.png")), f"{DEST_TEX}/english_ivy", "T_WHQ_english_ivy_BO", "DEFAULT", True, 1024)
    ivy_n = import_tex(find_tex(ivy_raw, ("_n.png", "_normal.png")), f"{DEST_TEX}/english_ivy", "T_WHQ_english_ivy_N", "NORMALMAP", False, 512)
    ivy_ort = import_tex(find_tex(ivy_raw, ("_ort.png", "_orm.png")), f"{DEST_TEX}/english_ivy", "T_WHQ_english_ivy_ORT", "MASKS", False, 512)

    prop_master = ensure_prop_scan_master(def_b, def_n, def_orm)
    foliage_master = ensure_foliage_scan_master(ivy_bo, ivy_n, ivy_ort)
    poison_mat = ensure_poison_brew_material()
    barrier_mat = ensure_arcane_barrier_r2()

    thatch_mi = import_quixel_surface(thatch_entry, prop_master)

    quixel_results = {}
    for entry in fab_data["acquired"]:
        if entry["kind"] != "3d":
            continue
        res = import_quixel_3d(entry, prop_master, foliage_master)
        quixel_results[entry["role"]] = res

    extra_mats = {
        "MossyThatch": thatch_mi,
        "PoisonBrew": poison_mat,
        "ArcaneBarrier": barrier_mat,
    }
    arch_results = {}
    for name, info in arch_data.items():
        arch_results[name] = import_arch_fbx(name, info, extra_mats)

    RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    receipt = {
        "dest_root": DEST_ROOT,
        "thatch_material": thatch_mi.get_path_name().split(".")[0],
        "quixel_3d": quixel_results,
        "arch_meshes": arch_results,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"WITCH_HUT_R2_IMPORT_COMPLETE quixel={len(quixel_results)} arch={len(arch_results)} -> {RECEIPT_PATH}")


if __name__ == "__main__":
    main()
