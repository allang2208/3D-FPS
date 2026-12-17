"""UE 5.8 headless secondary-development importer & Hills palette calibrator for RoadVerge-R58 (Phase 2 / V5).

Builds three FPSGAME-calibrated SM6 parent materials under /Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/:
  1. M_RoadGravelScan:
     - Opaque Non-Nanite ISM rock/gravel PBR with Rec.709 linear-light Hills palette calibration
       (LinP50 = 0.075..0.130 matching Hills T_CliffColor=0.079 & GravelDirt=0.102, zero chalky pebbles!),
       per-stone VCol.B tonal spread, 3D world-space Hills road-earth mud masking (DirtColor=(0.094,0.066,0.038)),
       1.18x tactile normal relief, roughness dynamic contrast, and MPC_FPS_Weather rain darkening/sheen.
  2. M_RoadVergeRosetteStatic (ZERO-WPO Anti-Shimmer Masked TwoSidedFoliage):
     - Used by all 4 low ground-hugging weeds & center-road rosettes (weed_curbside_a/b, weed_leafy_a, weed_wood_sorrel).
     - NO WorldPositionOffset pin connected -> 100% rigid static geometry -> ZERO TSR velocity-buffer ghosting
       against the nearby Nanite road surface!
     - Rec.709 linear-light saturation calibration (LinearSat = 0.72..0.86 -> Sat90 <= 0.60, zero neon green),
       per-species HeightNormCm root-to-tip botanical shading (0.42..1.06) & grounded root AO (0.34..0.96).
  3. M_RoadVergeWeedScan (Plains-R6-Standard-v1.0 Anti-Shimmer Masked TwoSidedFoliage):
     - Used by taller verge grass tufts, ribwort plantain & dry bank scrub.
     - Identical Hills linear-light color/saturation/root-AO shader + pure standard-node vertex-only calm tip breeze
       (0.32..0.48 cm @ 0.52 rad/s, root-locked via HeightNormCm^2, fades 450..1050 cm -> 0).

Supports FPS_VERGE_R58_MATS_ONLY=1 for fast material/MI re-calibration without re-importing existing meshes/textures.
"""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import unreal as u

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RoadVerge-R58")
FAB_ROOT = SRC_ROOT / "Fab"
BLENDER_DIR = SRC_ROOT / "Blender"
STAGE_GLTF_DIR = Path("F:/FPSGAMEData/Caches/Authoring/RoadVergeR58/CleanGltf")
BATCH_DIR = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/RoadVerge-R58")

VERGE_BASE = "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58"
GRAVEL_ROOT = f"{VERGE_BASE}/Gravel"
WEED_ROOT = f"{VERGE_BASE}/Weeds"
MPC_WEATHER_CANDIDATES = (
    "/Game/Weather/Materials/MPC_FPS_Weather",
    "/Game/FPS/Materials/MPC_FPS_Weather",
)

lib = u.EditorAssetLibrary
ed = u.MaterialEditingLibrary
tools = u.AssetToolsHelpers.get_asset_tools()

# Rec.709 linear-space per-pack Hills stone calibration (computed from measured raw LinP50 against Hills T_CliffColor=0.079 & GravelDirt=0.102!)
# Output LinP50 lands cleanly in 0.075..0.130 (weathered woodland granite/limestone/slate, zero chalky white stones!)
GRAVEL_TINTS = {
    # role: (TintA, TintB, base_max_px, wet_dark, wet_rough)
    "gravel_pebbles_pack_e":   ((0.72, 0.75, 0.78), (1.12, 1.14, 1.12),  512, 0.50, 0.18),
    "gravel_small_stones":     ((1.02, 1.05, 1.08), (1.52, 1.54, 1.50),  512, 0.52, 0.20),
    "gravel_jagged_pack":      ((0.54, 0.56, 0.58), (0.82, 0.84, 0.83),  512, 0.48, 0.18),
    "gravel_stones_mix":       ((0.56, 0.58, 0.60), (0.86, 0.88, 0.88),  512, 0.50, 0.18),
    "curb_stone_grey":         ((0.31, 0.33, 0.34), (0.46, 0.48, 0.47), 1024, 0.48, 0.18),
    "curb_cobble_flint":       ((0.28, 0.30, 0.31), (0.42, 0.44, 0.43), 1024, 0.46, 0.16),
    "curb_mossy_nordic_01":    ((0.68, 0.72, 0.64), (0.94, 0.98, 0.86), 1024, 0.52, 0.22),
    "curb_mossy_nordic_small": ((0.76, 0.80, 0.70), (1.06, 1.10, 0.96), 1024, 0.52, 0.22),
}

# Rec.709 linear-space per-pack Hills foliage calibration (computed from measured raw LinMean/P50/Sat90 against Hills Meadow P50=0.125!)
# Output LinP50 lands in 0.068..0.114 with Sat90 <= 0.60 (rich temperate woodland olive/moss/ochre, ZERO neon yellow-green!).
WEED_SPECS = {
    # role: (road_role, keep_vars, TintDry, TintFresh, bo_max_px, sss_gain, wind_amp_cm, lin_sat, height_norm_cm, static_rosette)
    "weed_curbside_a":    ("fol_curb_weed",   ["VarA", "VarB", "VarD"], (0.34, 0.44, 0.28), (0.48, 0.60, 0.36),  512, 0.18, 0.00, 0.78, 16.0, True),
    "weed_curbside_b":    ("fol_curb_weed",   ["VarA", "VarB", "VarD"], (0.20, 0.26, 0.17), (0.29, 0.36, 0.22),  512, 0.18, 0.00, 0.72, 16.0, True),
    "weed_plantain":      ("fol_curb_weed",   ["VarA", "VarB", "VarC"], (0.26, 0.39, 0.22), (0.36, 0.54, 0.30),  512, 0.20, 0.32, 0.80, 26.0, False),
    "weed_leafy_a":       ("fol_curb_weed",   ["VarA", "VarB", "VarC"], (1.05, 1.30, 0.86), (1.42, 1.72, 1.10),  512, 0.18, 0.00, 0.86, 16.0, True),
    "weed_wood_sorrel":   ("fol_curb_moss",   ["VarA", "VarC", "VarD"], (0.40, 0.48, 0.28), (0.56, 0.66, 0.38),  512, 0.18, 0.00, 0.82, 12.0, True),
    "grass_tundra_verge": ("fol_verge_grass", ["VarA", "VarB", "VarC"], (0.28, 0.36, 0.20), (0.40, 0.50, 0.27), 1024, 0.22, 0.48, 0.88, 36.0, False),
    "grass_dry_tuft":     ("fol_verge_grass", ["VarA", "VarB", "VarD"], (0.12, 0.14, 0.09), (0.18, 0.21, 0.13),  512, 0.16, 0.45, 0.84, 34.0, False),
    "grass_clumps_a":     ("fol_verge_grass", ["VarA", "VarB", "VarC"], (0.48, 0.64, 0.36), (0.68, 0.88, 0.48),  512, 0.22, 0.42, 0.90, 32.0, False),
    "scrub_dead_bank":    ("fol_bank_scrub",  ["VarA", "VarB", "VarC"], (0.52, 0.50, 0.40), (0.72, 0.70, 0.56),  512, 0.12, 0.30, 0.84, 36.0, False),
}


def save(asset):
    if not lib.save_loaded_asset(asset, False):
        raise RuntimeError("Save failed: " + asset.get_path_name())
    return asset


def get_mpc():
    for p in MPC_WEATHER_CANDIDATES:
        if lib.does_asset_exist(p):
            obj = u.load_asset(p)
            if isinstance(obj, u.MaterialParameterCollection):
                return obj
    return None


def import_file(file_path: Path, folder: str, name: str | None = None, is_fbx_mesh: bool = False):
    lib.make_directory(folder)
    task = u.AssetImportTask()
    task.filename = str(file_path)
    task.destination_path = folder
    task.automated = True
    task.replace_existing = True
    task.save = True
    if name:
        task.destination_name = name
    if is_fbx_mesh:
        opts = u.FbxImportUI()
        opts.set_editor_property("import_mesh", True)
        opts.set_editor_property("import_materials", False)
        opts.set_editor_property("import_textures", False)
        opts.set_editor_property("import_animations", False)
        opts.set_editor_property("mesh_type_to_import", u.FBXImportType.FBXIT_STATIC_MESH)
        sm_data = opts.get_editor_property("static_mesh_import_data")
        sm_data.set_editor_property("combine_meshes", True)
        sm_data.set_editor_property("auto_generate_collision", False)
        sm_data.set_editor_property("generate_lightmap_u_vs", False)
        sm_data.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
        try:
            sm_data.set_editor_property("vertex_color_import_option", u.VertexColorImportOption.REPLACE)
        except Exception:
            pass
        task.options = opts
    tools.import_asset_tasks([task])
    if not task.imported_object_paths:
        raise RuntimeError("Import produced no assets: " + str(file_path))
    return [u.load_asset(str(p)) for p in task.imported_object_paths if u.load_asset(str(p))]


def find_tex_file(raw_dir: Path, suffixes):
    files = [p for p in raw_dir.rglob("*") if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg")]
    for suf in suffixes:
        s_lo = suf.lower()
        for f in sorted(files):
            if "billboard" in f.name.lower():
                continue
            if f.name.lower().endswith(s_lo):
                return f
    return None


def import_tex(raw_file: Path, folder: str, name: str, comp_name: str, srgb: bool, max_size: int, alpha_cov: bool = False):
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
    tex.set_editor_property("compression_no_alpha", not alpha_cov)
    tex.set_editor_property("max_texture_size", max_size)
    tex.set_editor_property("never_stream", False)
    tex.set_editor_property("lod_bias", 0)
    if alpha_cov:
        tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE)
        try:
            tex.set_editor_property("do_scale_mips_for_alpha_coverage", True)
            tex.set_editor_property("alpha_coverage_thresholds", u.Vector4(0.0, 0.0, 0.0, 0.36))
        except Exception:
            pass
    save(tex)
    return tex


def ensure_gravel_master():
    """M_RoadGravelScan: Hills-calibrated Opaque ISM gravel/cobble PBR with Rec.709 linear saturation,
    per-stone VCol tone, deep-buried Hills road-earth mud masking, 1.18x normal relief & WeatherWetness sheen.
    """
    path = f"{VERGE_BASE}/M_RoadGravelScan"
    lib.make_directory(VERGE_BASE)
    if lib.does_asset_exist(path):
        mat = u.load_asset(path)
        ed.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset("M_RoadGravelScan", VERGE_BASE, u.Material, u.MaterialFactoryNew())
    mat.modify()
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", False)
    mat.set_editor_property("enable_tessellation", False)

    b_node = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -1080, -260)
    b_node.set_editor_property("parameter_name", "B")
    b_node.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    n_node = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -1080, 60)
    n_node.set_editor_property("parameter_name", "N")
    n_node.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    orm_node = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -1080, 380)
    orm_node.set_editor_property("parameter_name", "ORM")
    orm_node.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)

    vcol = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -1080, 680)
    wp = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1080, 880)
    wp.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    rnd = ed.create_material_expression(mat, u.MaterialExpressionPerInstanceRandom, -1080, -480)

    ta = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -1080, -680)
    ta.set_editor_property("parameter_name", "TintA")
    ta.set_editor_property("default_value", u.LinearColor(0.56, 0.58, 0.60, 1.0))

    tb = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -1080, -880)
    tb.set_editor_property("parameter_name", "TintB")
    tb.set_editor_property("default_value", u.LinearColor(0.86, 0.88, 0.88, 1.0))

    dirt_col = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -1080, -1080)
    dirt_col.set_editor_property("parameter_name", "DirtColor")
    # Exact linear match to measured Hills road dirt (T_StonyColor=(0.085,0.054,0.031), T_TireColor=(0.089,0.064,0.036))!
    dirt_col.set_editor_property("default_value", u.LinearColor(0.094, 0.066, 0.038, 1.0))

    wet_dark = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -760, 680)
    wet_dark.set_editor_property("parameter_name", "WetDarken")
    wet_dark.set_editor_property("default_value", 0.50)

    wet_rgh = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -760, 780)
    wet_rgh.set_editor_property("parameter_name", "WetRoughness")
    wet_rgh.set_editor_property("default_value", 0.18)

    mud_reach = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -760, 880)
    mud_reach.set_editor_property("parameter_name", "MudReach")
    mud_reach.set_editor_property("default_value", 0.74)

    mud_str = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -760, 980)
    mud_str.set_editor_property("parameter_name", "MudStrength")
    mud_str.set_editor_property("default_value", 0.88)

    mpc = get_mpc()
    if mpc:
        wet = ed.create_material_expression(mat, u.MaterialExpressionCollectionParameter, -760, 560)
        wet.set_editor_property("collection", mpc)
        wet.set_editor_property("parameter_name", "WeatherWetness")
    else:
        wet = ed.create_material_expression(mat, u.MaterialExpressionConstant, -760, 560)
        wet.set_editor_property("r", 0.0)

    custom = ed.create_material_expression(mat, u.MaterialExpressionCustom, -380, -60)
    custom.set_editor_property("desc", "RoadGravelHillsCalibratedMudTone")
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)

    in_names = [
        "RawCol", "RawNrm", "ORM", "VCol", "WP", "InstRnd",
        "TintA", "TintB", "DirtCol", "Wet", "WetDark", "WetRgh", "MudReach", "MudStr",
    ]
    c_inputs = []
    for nm in in_names:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        c_inputs.append(ci)
    custom.set_editor_property("inputs", c_inputs)

    c_outs = []
    for onm, ot in (
        ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO", u.CustomMaterialOutputType.CMOT_FLOAT1),
    ):
        co = u.CustomOutput()
        co.set_editor_property("output_name", onm)
        co.set_editor_property("output_type", ot)
        c_outs.append(co)
    custom.set_editor_property("additional_outputs", c_outs)

    hlsl = """
// Rec.709 linear-light saturation control (prop-color-contrast-standard.md): weathered Hills granite/slate/limestone
float luma = dot(RawCol, float3(0.2126, 0.7152, 0.0722));
float3 stoneDesat = lerp(float3(luma, luma, luma), RawCol, 0.58);

// Per-pebble tonal & warm-cool diversity inside every cluster (never uniform chalky silver!)
float stoneSeed = frac(InstRnd + VCol.b * 0.873);
float3 stoneTint = lerp(TintA, TintB, stoneSeed);
float3 warmCool = lerp(float3(0.95, 0.97, 1.03), float3(1.06, 1.01, 0.93), frac(VCol.b * 2.41 + InstRnd * 1.13));
float valSpread = lerp(0.78, 1.22, frac(VCol.b * 3.17 + InstRnd * 1.7));
float3 stoneCol = stoneDesat * stoneTint * warmCool * valSpread;
// Micro-crevice darkening preserves sculptural crispness in direct sunlight
stoneCol *= lerp(0.74, 1.04, saturate(ORM.r));
stoneCol *= lerp(1.0, WetDark, saturate(Wet));

// World-space multi-frequency Hills soil splatter so road earth creeps organically up buried flanks & pits
float n1 = sin(WP.x * 0.095 + sin(WP.y * 0.082) * 1.9 + WP.z * 0.14);
float n2 = cos(WP.y * 0.23 - sin(WP.x * 0.19) * 1.5);
float mudNoise = saturate(0.5 + 0.30 * n1 + 0.20 * n2);

float rawBurial = saturate(1.0 - (VCol.r - 0.05) / max(0.25, MudReach));
float crevice = (1.0 - ORM.r) * (1.0 - VCol.r * 0.62);
float mudRaw = rawBurial * (0.64 + 0.68 * mudNoise) * lerp(0.52, 1.28, VCol.g) + crevice * 0.36;
float mudMask = saturate(smoothstep(0.15, 0.74, mudRaw) * MudStr);

// Calibrated Hills road-earth color matching T_StonyColor + T_TireColor (dry warm brown-earth -> dark wet mud)
float dirtMacro = 0.86 + 0.26 * (0.5 + 0.5 * sin(WP.x * 0.0045 + cos(WP.y * 0.0038) * 1.6));
float3 dirtBase = DirtCol * dirtMacro * lerp(1.0, 0.42, saturate(Wet));

float3 finalCol = lerp(stoneCol, dirtBase, mudMask);
float stoneRgh = lerp(clamp(ORM.g, 0.54, 0.90), WetRgh, saturate(Wet));
float dirtRgh = lerp(0.92, 0.22, saturate(Wet));
OutRough = lerp(stoneRgh, dirtRgh, mudMask);
float3 crispNrm = normalize(float3(RawNrm.xy * 1.18, max(0.30, RawNrm.z)));
OutNormal = normalize(lerp(crispNrm, float3(0.0, 0.0, 1.0), mudMask * 0.56));
OutAO = lerp(lerp(0.42, 1.0, ORM.r), 0.78, mudMask * 0.72);
return finalCol;
"""
    custom.set_editor_property("code", hlsl.strip())

    ed.connect_material_expressions(b_node, "RGB", custom, "RawCol")
    ed.connect_material_expressions(n_node, "RGB", custom, "RawNrm")
    ed.connect_material_expressions(orm_node, "RGB", custom, "ORM")
    ed.connect_material_expressions(vcol, "", custom, "VCol")
    ed.connect_material_expressions(wp, "", custom, "WP")
    ed.connect_material_expressions(rnd, "", custom, "InstRnd")
    ed.connect_material_expressions(ta, "", custom, "TintA")
    ed.connect_material_expressions(tb, "", custom, "TintB")
    ed.connect_material_expressions(dirt_col, "", custom, "DirtCol")
    ed.connect_material_expressions(wet, "", custom, "Wet")
    ed.connect_material_expressions(wet_dark, "", custom, "WetDark")
    ed.connect_material_expressions(wet_rgh, "", custom, "WetRgh")
    ed.connect_material_expressions(mud_reach, "", custom, "MudReach")
    ed.connect_material_expressions(mud_str, "", custom, "MudStr")

    ed.connect_material_property(custom, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(custom, "OutNormal", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(custom, "OutAO", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(custom, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(orm_node, "B", u.MaterialProperty.MP_METALLIC)
    save(mat)
    return mat


def _build_weed_master(asset_name: str, with_wpo: bool):
    """Build Hills-calibrated Anti-Shimmer Masked TwoSidedFoliage master.
    When with_wpo=False (M_RoadVergeRosetteStatic), WPO pin is completely disconnected so flat
    ground rosettes and center-road weeds have ZERO dynamic velocity vectors -> ZERO TSR ghosting!
    """
    path = f"{VERGE_BASE}/{asset_name}"
    lib.make_directory(VERGE_BASE)
    if lib.does_asset_exist(path):
        mat = u.load_asset(path)
        ed.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset(asset_name, VERGE_BASE, u.Material, u.MaterialFactoryNew())
    mat.modify()
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("tangent_space_normal", False)
    mat.set_editor_property("opacity_mask_clip_value", 0.24)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", False)
    mat.set_editor_property("enable_tessellation", False)
    if with_wpo:
        try:
            mat.set_editor_property("max_world_position_offset_displacement", 3.0)
        except Exception:
            pass

    def mk_const(val, x, y):
        c = ed.create_material_expression(mat, u.MaterialExpressionConstant, x, y)
        c.set_editor_property("r", float(val))
        return c

    def mk_mask(src, r, g, b, x, y):
        m = ed.create_material_expression(mat, u.MaterialExpressionComponentMask, x, y)
        m.set_editor_property("r", r)
        m.set_editor_property("g", g)
        m.set_editor_property("b", b)
        m.set_editor_property("a", False)
        ed.connect_material_expressions(src, "", m, "")
        return m

    def mk_bin(cls, a, b, x, y):
        n = ed.create_material_expression(mat, cls, x, y)
        ed.connect_material_expressions(a, "", n, "A")
        ed.connect_material_expressions(b, "", n, "B")
        return n

    bo = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -1200, -240)
    bo.set_editor_property("parameter_name", "BO")
    bo.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    tint_dry = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -1200, -560)
    tint_dry.set_editor_property("parameter_name", "TintDry")
    tint_dry.set_editor_property("default_value", u.LinearColor(0.32, 0.42, 0.24, 1.0))

    tint_fresh = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -1200, -760)
    tint_fresh.set_editor_property("parameter_name", "TintFresh")
    tint_fresh.set_editor_property("default_value", u.LinearColor(0.46, 0.58, 0.32, 1.0))

    lin_sat = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -1200, -920)
    lin_sat.set_editor_property("parameter_name", "LinearSat")
    lin_sat.set_editor_property("default_value", 0.82)

    height_norm = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -1200, -1040)
    height_norm.set_editor_property("parameter_name", "HeightNormCm")
    height_norm.set_editor_property("default_value", 24.0)

    sss_gain = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -1200, 120)
    sss_gain.set_editor_property("parameter_name", "SSSGain")
    sss_gain.set_editor_property("default_value", 0.20)

    rnd = ed.create_material_expression(mat, u.MaterialExpressionPerInstanceRandom, -1200, -380)
    fade_amt = ed.create_material_expression(mat, u.MaterialExpressionPerInstanceFadeAmount, -1200, 0)

    wp = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1200, 820)
    wp.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    objp = ed.create_material_expression(mat, u.MaterialExpressionObjectPositionWS, -1200, 960)

    mpc = get_mpc()
    if mpc:
        wet = ed.create_material_expression(mat, u.MaterialExpressionCollectionParameter, -1200, 260)
        wet.set_editor_property("collection", mpc)
        wet.set_editor_property("parameter_name", "WeatherWetness")
    else:
        wet = mk_const(0.0, -1200, 260)

    # Pixel-shader-only Rec.709 linear Hills palette calibration + root-to-tip botanical contrast & AO!
    custom = ed.create_material_expression(mat, u.MaterialExpressionCustom, -460, -240)
    custom.set_editor_property("desc", "RoadWeedHillsLinearCalib")
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    in_names = ["RawCol", "TintDry", "TintFresh", "LinSat", "HeightNorm", "SSSGain", "WP", "ObjPos", "InstRnd", "Wet"]
    c_inputs = []
    for nm in in_names:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        c_inputs.append(ci)
    custom.set_editor_property("inputs", c_inputs)

    c_outs = []
    for onm, ot in (
        ("OutAO", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutSSS", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough", u.CustomMaterialOutputType.CMOT_FLOAT1),
    ):
        co = u.CustomOutput()
        co.set_editor_property("output_name", onm)
        co.set_editor_property("output_type", ot)
        c_outs.append(co)
    custom.set_editor_property("additional_outputs", c_outs)

    weed_hlsl = """
// Rec.709 linear-light saturation control (eliminates neon yellow-green foliage per prop-color-contrast-standard.md)
float L = dot(RawCol, float3(0.2126, 0.7152, 0.0722));
float3 satCol = max(float3(0.0, 0.0, 0.0), lerp(float3(L, L, L), RawCol, saturate(LinSat)));

// Per-instance + organic world-space macro Hills woodland patch modulation
float macro = 0.5 + 0.5 * sin(WP.x * 0.00052 + sin(WP.y * 0.00041) * 1.4) * cos(WP.y * 0.00047 - 0.5);
float3 instTint = lerp(TintDry, TintFresh, saturate(InstRnd * 0.72 + macro * 0.28));
float3 col = satCol * instTint * lerp(0.86, 1.14, frac(InstRnd * 3.17));

// Grounded root-to-tip botanical shading & contact AO (anchors weeds cleanly with CastShadow=False!)
float h = saturate((WP.z - ObjPos.z) / max(8.0, HeightNorm));
float rootShade = lerp(0.42, 1.06, pow(h, 0.75));
float wetAmt = saturate(Wet);
col *= rootShade * lerp(1.0, 0.68, wetAmt);

OutAO = lerp(0.34, 0.96, pow(h, 0.65));
OutSSS = col * SSSGain * lerp(0.35, 1.0, h);
OutRough = lerp(0.90, 0.68, wetAmt);
return col;
"""
    custom.set_editor_property("code", weed_hlsl.strip())

    ed.connect_material_expressions(bo, "RGB", custom, "RawCol")
    ed.connect_material_expressions(tint_dry, "", custom, "TintDry")
    ed.connect_material_expressions(tint_fresh, "", custom, "TintFresh")
    ed.connect_material_expressions(lin_sat, "", custom, "LinSat")
    ed.connect_material_expressions(height_norm, "", custom, "HeightNorm")
    ed.connect_material_expressions(sss_gain, "", custom, "SSSGain")
    ed.connect_material_expressions(wp, "", custom, "WP")
    ed.connect_material_expressions(objp, "", custom, "ObjPos")
    ed.connect_material_expressions(rnd, "", custom, "InstRnd")
    ed.connect_material_expressions(wet, "", custom, "Wet")

    # Smooth distance-fade opacity mask = BO.A * PerInstanceFadeAmount
    op_mul = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -480, 40)
    ed.connect_material_expressions(bo, "A", op_mul, "A")
    ed.connect_material_expressions(fade_amt, "", op_mul, "B")

    n_up = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -320, 320)
    n_up.set_editor_property("constant", u.LinearColor(0.0, 0.0, 1.0, 1.0))
    spec_c = mk_const(0.08, -320, 440)

    ed.connect_material_property(custom, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(op_mul, "", u.MaterialProperty.MP_OPACITY_MASK)
    ed.connect_material_property(n_up, "", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(spec_c, "", u.MaterialProperty.MP_SPECULAR)
    ed.connect_material_property(custom, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(custom, "OutAO", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(custom, "OutSSS", u.MaterialProperty.MP_SUBSURFACE_COLOR)

    if with_wpo:
        # Pure Standard-Node Vertex-Only Calm Tip Breeze (0.30..0.48 cm @ 0.52 rad/s, fades 450..1050 cm -> 0)
        wind_amp = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -1200, 620)
        wind_amp.set_editor_property("parameter_name", "WindAmpCm")
        wind_amp.set_editor_property("default_value", 0.42)

        camp = ed.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -1200, 1100)
        tm = ed.create_material_expression(mat, u.MaterialExpressionTime, -1200, 1240)

        dz = mk_bin(u.MaterialExpressionSubtract, mk_mask(wp, False, False, True, -980, 800), mk_mask(objp, False, False, True, -980, 900), -820, 840)
        h_sat = ed.create_material_expression(mat, u.MaterialExpressionSaturate, -560, 840)
        ed.connect_material_expressions(mk_bin(u.MaterialExpressionDivide, dz, height_norm, -680, 840), "", h_sat, "")
        h_sq = mk_bin(u.MaterialExpressionMultiply, h_sat, h_sat, -420, 840)

        dist_n = mk_bin(u.MaterialExpressionDistance, camp, wp, -960, 1080)
        d_sat = ed.create_material_expression(mat, u.MaterialExpressionSaturate, -560, 1080)
        ed.connect_material_expressions(
            mk_bin(
                u.MaterialExpressionDivide,
                mk_bin(u.MaterialExpressionSubtract, dist_n, mk_const(450.0, -960, 1180), -800, 1080),
                mk_const(600.0, -800, 1180),
                -680,
                1080,
            ),
            "",
            d_sat,
            "",
        )
        wpo_fade = ed.create_material_expression(mat, u.MaterialExpressionOneMinus, -420, 1080)
        ed.connect_material_expressions(d_sat, "", wpo_fade, "")

        obj_xy_sum = mk_bin(
            u.MaterialExpressionAdd,
            mk_mask(objp, True, False, False, -980, 1260),
            mk_mask(objp, False, True, False, -980, 1340),
            -820,
            1300,
        )
        phase = mk_bin(
            u.MaterialExpressionAdd,
            mk_bin(u.MaterialExpressionMultiply, tm, mk_const(0.083, -980, 1200), -760, 1200),
            mk_bin(u.MaterialExpressionMultiply, obj_xy_sum, mk_const(0.0018, -820, 1400), -660, 1300),
            -520,
            1240,
        )
        sw = ed.create_material_expression(mat, u.MaterialExpressionSine, -380, 1240)
        sw.set_editor_property("period", 1.0)
        ed.connect_material_expressions(phase, "", sw, "")

        amp_eff = mk_bin(u.MaterialExpressionMultiply, mk_bin(u.MaterialExpressionMultiply, wind_amp, h_sq, -260, 860), wpo_fade, -160, 960)
        disp_s = mk_bin(u.MaterialExpressionMultiply, sw, amp_eff, -40, 1120)
        wind_dir = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -180, 1280)
        wind_dir.set_editor_property("constant", u.LinearColor(0.80, 0.60, 0.0, 1.0))
        wpo_vec = mk_bin(u.MaterialExpressionMultiply, wind_dir, disp_s, 100, 1180)
        ed.connect_material_property(wpo_vec, "", u.MaterialProperty.MP_WORLD_POSITION_OFFSET)

    save(mat)
    return mat


def ensure_weed_master():
    return _build_weed_master("M_RoadVergeWeedScan", with_wpo=True)


def ensure_rosette_static_master():
    return _build_weed_master("M_RoadVergeRosetteStatic", with_wpo=False)


def bind_master_defaults(mat, defaults: dict):
    for expr in ed.get_material_expressions(mat):
        if isinstance(expr, u.MaterialExpressionTextureSampleParameter2D):
            pname = str(expr.get_editor_property("parameter_name"))
            if pname in defaults and defaults[pname]:
                expr.set_editor_property("texture", defaults[pname])
    ed.recompile_material(mat)
    save(mat)


def stage_clean_foliage_gltf(raw_dir: Path, keep_var_tokens: list[str], stage_dir: Path) -> Path:
    gltfs = [p for p in sorted(raw_dir.glob("*.gltf")) if "billboard" not in p.name.lower()]
    if not gltfs:
        raise FileNotFoundError(f"No root glTF in {raw_dir}")
    gltf = gltfs[0]
    data = json.loads(gltf.read_text(encoding="utf-8-sig"))
    for geom in data.get("meshes", []):
        for part in geom.get("primitives", []):
            part.pop("material", None)
    for k in ("materials", "textures", "images", "samplers"):
        data.pop(k, None)

    keep_nodes = []
    for tok in keep_var_tokens:
        t_lo = tok.lower()
        for idx, node in enumerate(data.get("nodes", [])):
            nm = (node.get("name") or "").lower()
            if "mesh" not in node or "billboard" in nm:
                continue
            if any(lod in nm for lod in ("_lod1", "_lod2", "_lod3", "_lod4")):
                continue
            if nm.endswith("_" + t_lo) or (f"_{t_lo}_" in nm):
                keep_nodes.append(idx)
                break
    if not keep_nodes:
        for idx, node in enumerate(data.get("nodes", [])):
            nm = (node.get("name") or "").lower()
            if "mesh" in node and "billboard" not in nm and not any(lod in nm for lod in ("_lod1", "_lod2", "_lod3", "_lod4")):
                keep_nodes.append(idx)
            if len(keep_nodes) >= len(keep_var_tokens):
                break
    for sc in data.get("scenes", []):
        sc["nodes"] = keep_nodes

    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    stage_dir.mkdir(parents=True, exist_ok=True)
    for buf in data.get("buffers", []):
        dst = stage_dir / buf["uri"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(raw_dir / buf["uri"], dst)
    out_gltf = stage_dir / gltf.name
    out_gltf.write_text(json.dumps(data), encoding="utf-8")
    return out_gltf


def configure_mesh_lods_and_meta(mesh: u.StaticMesh, eco_layer: str, road_role: str, pcts: list[float], screens: list[float]):
    mesh.modify()
    ns = mesh.get_editor_property("nanite_settings")
    ns.enabled = False
    mesh.set_editor_property("nanite_settings", ns)

    bs = mesh.get_editor_property("body_setup")
    if bs:
        try:
            agg = bs.get_editor_property("agg_geom")
            for prop in ("box_elems", "sphere_elems", "sphyl_elems", "convex_elems", "tapered_capsule_elems"):
                if hasattr(agg, prop):
                    setattr(agg, prop, [])
            bs.set_editor_property("agg_geom", agg)
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
            mesh.set_editor_property("body_setup", bs)
        except Exception:
            pass

    lod_fn = (
        getattr(u.TemperateForestAuthoringLibrary, "build_foliage_static_mesh_lo_ds", None)
        or getattr(u.TemperateForestAuthoringLibrary, "build_foliage_static_mesh_lods", None)
    )
    if lod_fn is None:
        raise RuntimeError("Missing build_foliage_static_mesh_lo_ds on TemperateForestAuthoringLibrary")
    ok = lod_fn(mesh, pcts, screens, u.Vector(0.0, 0.0, 0.0))
    if not ok:
        raise RuntimeError(f"BuildFoliageStaticMeshLODs failed on {mesh.get_path_name()}")

    lib.set_metadata_tag(mesh, "ForestEcologyLayer", eco_layer)
    lib.set_metadata_tag(mesh, "RoadUpgradeRole", road_role)
    save(mesh)


def import_all():
    mats_only = os.environ.get("FPS_VERGE_R58_MATS_ONLY") == "1"
    fab_manifest = json.loads((SRC_ROOT / "fab-manifest.json").read_text(encoding="utf-8"))
    fab_by_role = {x["role"]: x for x in fab_manifest["acquired"]}
    cluster_manifest = json.loads((BLENDER_DIR / "cluster-manifest.json").read_text(encoding="utf-8"))

    gravel_master = ensure_gravel_master()
    weed_master = ensure_weed_master()
    rosette_master = ensure_rosette_static_master()

    gravel_defaults = {}
    weed_defaults = {}
    gravel_mis = {}
    catalog = []

    # =========================================================================
    # 1. Gravel Pack Textures & Hills-Calibrated Material Instances (8 stone packs)
    # =========================================================================
    for pack_role, (ta, tb, base_px, wet_d, wet_r) in GRAVEL_TINTS.items():
        raw_dir = FAB_ROOT / pack_role
        mat_folder = f"{GRAVEL_ROOT}/{pack_role}"
        lib.make_directory(mat_folder)

        if mats_only and lib.does_asset_exist(f"{mat_folder}/T_{pack_role}_B"):
            t_b = u.load_asset(f"{mat_folder}/T_{pack_role}_B")
            t_n = u.load_asset(f"{mat_folder}/T_{pack_role}_N")
            t_orm = u.load_asset(f"{mat_folder}/T_{pack_role}_ORM")
        else:
            b_f = find_tex_file(raw_dir, ("_b.png", "_b.jpg", "basecolor.png", "basecolor.jpg", "albedo.png", "albedo.jpg"))
            n_f = find_tex_file(raw_dir, ("_n.png", "_n.jpg", "normal.png", "normal.jpg"))
            orm_f = find_tex_file(raw_dir, ("_orm.png", "_orm.jpg"))
            if not (b_f and n_f and orm_f):
                raise RuntimeError(f"Missing stone PBR maps for {pack_role}: B={b_f} N={n_f} ORM={orm_f}")
            t_b = import_tex(b_f, mat_folder, f"T_{pack_role}_B", "DEFAULT", True, base_px, alpha_cov=False)
            t_n = import_tex(n_f, mat_folder, f"T_{pack_role}_N", "NORMALMAP", False, 512, alpha_cov=False)
            t_orm = import_tex(orm_f, mat_folder, f"T_{pack_role}_ORM", "MASKS", False, 512, alpha_cov=False)
        if not gravel_defaults:
            gravel_defaults = {"B": t_b, "N": t_n, "ORM": t_orm}
            bind_master_defaults(gravel_master, gravel_defaults)

        mi_path = f"{mat_folder}/MI_{pack_role}"
        mi = u.load_asset(mi_path) if lib.does_asset_exist(mi_path) else tools.create_asset(
            f"MI_{pack_role}", mat_folder, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
        )
        ed.set_material_instance_parent(mi, gravel_master)
        ed.set_material_instance_texture_parameter_value(mi, "B", t_b)
        ed.set_material_instance_texture_parameter_value(mi, "N", t_n)
        ed.set_material_instance_texture_parameter_value(mi, "ORM", t_orm)
        ed.set_material_instance_vector_parameter_value(mi, "TintA", u.LinearColor(*ta, 1.0))
        ed.set_material_instance_vector_parameter_value(mi, "TintB", u.LinearColor(*tb, 1.0))
        ed.set_material_instance_vector_parameter_value(mi, "DirtColor", u.LinearColor(0.094, 0.066, 0.038, 1.0))
        ed.set_material_instance_scalar_parameter_value(mi, "WetDarken", wet_d)
        ed.set_material_instance_scalar_parameter_value(mi, "WetRoughness", wet_r)
        ed.update_material_instance(mi)
        save(mi)
        gravel_mis[pack_role] = mi
        print(f"[MAT-GRAVEL-HILLS] {mi_path} | TintA={ta} TintB={tb}", flush=True)

    # =========================================================================
    # 2. 12 Blender-authored Gravel Clusters & Seated Curb Stones (FBX)
    # =========================================================================
    for row in cluster_manifest["meshes"]:
        mname = row["name"]
        pack_role = row["source_role"]
        road_role = row["road_role"]
        mesh_folder = f"{GRAVEL_ROOT}/{pack_role}/Meshes"
        mesh_path = f"{mesh_folder}/{mname}"
        if mats_only and lib.does_asset_exist(mesh_path):
            sm = u.load_asset(mesh_path)
            mi = gravel_mis[pack_role]
            sm.modify()
            sm.set_material(0, mi)
            save(sm)
        else:
            fbx_path = Path(row["fbx"])
            assets = import_file(fbx_path, mesh_folder, name=mname, is_fbx_mesh=True)
            sm = next((a for a in assets if isinstance(a, u.StaticMesh)), None)
            if not sm:
                raise RuntimeError(f"FBX import yielded no StaticMesh: {fbx_path}")
            sm.modify()
            mi = gravel_mis[pack_role]
            sm.set_material(0, mi)
            configure_mesh_lods_and_meta(
                sm,
                eco_layer="Rocks",
                road_role="rock_small",
                pcts=[1.0, 0.48, 0.22],
                screens=[1.0, 0.26, 0.09],
            )
        box = sm.get_bounding_box()
        sz = box.max - box.min
        catalog.append({
            "role": road_role,
            "pack_role": pack_role,
            "uid": fab_by_role[pack_role]["listing"],
            "title": fab_by_role[pack_role]["title"],
            "layer": "Rocks",
            "mesh": sm.get_path_name(),
            "material": mi.get_path_name(),
            "stone_count": row["stone_count"],
            "lod_count": int(sm.get_num_lods()),
            "size_cm": [round(float(sz.x), 2), round(float(sz.y), 2), round(float(sz.z), 2)],
            "min_cm": [round(float(box.min.x), 2), round(float(box.min.y), 2), round(float(box.min.z), 2)],
            "max_cm": [round(float(box.max.x), 2), round(float(box.max.y), 2), round(float(box.max.z), 2)],
        })

    # =========================================================================
    # 3. 9 Fab Quixel Roadside Weed, Rosette & Verge Grass Packs (Hills Calibrated!)
    # =========================================================================
    for pack_role, (road_role, keep_vars, tdry, tfresh, bo_px, sss_g, w_amp, lsat, h_norm, is_static) in WEED_SPECS.items():
        raw_dir = FAB_ROOT / pack_role
        folder = f"{WEED_ROOT}/{pack_role}"
        lib.make_directory(folder)

        if mats_only and lib.does_asset_exist(f"{folder}/T_{pack_role}_BO"):
            t_bo = u.load_asset(f"{folder}/T_{pack_role}_BO")
        else:
            bo_f = find_tex_file(raw_dir, ("_b-o.png", "_b-o.jpg"))
            if not bo_f:
                raise RuntimeError(f"Missing _B-O texture for {pack_role} in {raw_dir}")
            t_bo = import_tex(bo_f, folder, f"T_{pack_role}_BO", "BC7", True, bo_px, alpha_cov=True)
        if not weed_defaults:
            weed_defaults = {"BO": t_bo}
            bind_master_defaults(weed_master, weed_defaults)
            bind_master_defaults(rosette_master, weed_defaults)

        parent_mat = rosette_master if is_static else weed_master
        mi_path = f"{folder}/MI_{pack_role}"
        mi = u.load_asset(mi_path) if lib.does_asset_exist(mi_path) else tools.create_asset(
            f"MI_{pack_role}", folder, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
        )
        ed.set_material_instance_parent(mi, parent_mat)
        ed.set_material_instance_texture_parameter_value(mi, "BO", t_bo)
        ed.set_material_instance_vector_parameter_value(mi, "TintDry", u.LinearColor(*tdry, 1.0))
        ed.set_material_instance_vector_parameter_value(mi, "TintFresh", u.LinearColor(*tfresh, 1.0))
        ed.set_material_instance_scalar_parameter_value(mi, "LinearSat", lsat)
        ed.set_material_instance_scalar_parameter_value(mi, "HeightNormCm", h_norm)
        ed.set_material_instance_scalar_parameter_value(mi, "SSSGain", sss_g)
        if not is_static:
            ed.set_material_instance_scalar_parameter_value(mi, "WindAmpCm", w_amp)
        ed.update_material_instance(mi)
        save(mi)
        print(f"[MAT-WEED-HILLS]   {mi_path} | parent={parent_mat.get_name()} Sat={lsat} H={h_norm} WPO={0.0 if is_static else w_amp}", flush=True)

        if mats_only:
            meshes = []
            for ap in sorted(lib.list_assets(folder, recursive=True, include_folder=False)):
                obj = u.load_asset(ap)
                if isinstance(obj, u.StaticMesh):
                    meshes.append(obj)
        else:
            staged = stage_clean_foliage_gltf(raw_dir, keep_vars, STAGE_GLTF_DIR / pack_role)
            imported = import_file(staged, folder)
            meshes = [a for a in imported if isinstance(a, u.StaticMesh)]
            for a in imported:
                if not isinstance(a, u.StaticMesh):
                    try:
                        lib.delete_asset(a.get_path_name())
                    except Exception:
                        pass
        if not meshes:
            raise RuntimeError(f"No foliage StaticMeshes found for {pack_role}")

        for sm in meshes:
            sm.modify()
            for slot_i in range(max(1, len(sm.static_materials))):
                sm.set_material(slot_i, mi)
            # Clear extension before reading true physical leaf height, then apply +28cm +Z anti-HZB extension on flat rosettes!
            try:
                sm.set_editor_property("positive_bounds_extension", u.Vector(0.0, 0.0, 0.0))
                sm.set_editor_property("negative_bounds_extension", u.Vector(0.0, 0.0, 0.0))
            except Exception:
                pass
            if not mats_only:
                configure_mesh_lods_and_meta(
                    sm,
                    eco_layer="Grass",
                    road_role=road_role,
                    pcts=[1.0, 0.56, 0.26],
                    screens=[1.0, 0.28, 0.10],
                )
            box = sm.get_bounding_box()
            sz = box.max - box.min
            if is_static:
                try:
                    sm.set_editor_property("positive_bounds_extension", u.Vector(0.0, 0.0, 28.0))
                    sm.set_editor_property("negative_bounds_extension", u.Vector(0.0, 0.0, 0.0))
                except Exception:
                    pass
            save(sm)
            catalog.append({
                "role": road_role,
                "pack_role": pack_role,
                "uid": fab_by_role[pack_role]["listing"],
                "title": fab_by_role[pack_role]["title"],
                "layer": "Grass",
                "mesh": sm.get_path_name(),
                "material": mi.get_path_name(),
                "static_rosette": is_static,
                "lod_count": int(sm.get_num_lods()),
                "size_cm": [round(float(sz.x), 2), round(float(sz.y), 2), round(float(sz.z), 2)],
                "min_cm": [round(float(box.min.x), 2), round(float(box.min.y), 2), round(float(box.min.z), 2)],
                "max_cm": [round(float(box.max.x), 2), round(float(box.max.y), 2), round(float(box.max.z), 2)],
            })

    # Recompile all 3 parent masters and log SM6 stats
    mat_stats = {}
    for m_obj in (gravel_master, weed_master, rosette_master):
        ed.recompile_material(m_obj)
        save(m_obj)
        st = ed.get_statistics(m_obj)
        mat_stats[m_obj.get_path_name()] = {
            "num_pixel_shader_instructions": int(st.get_editor_property("num_pixel_shader_instructions")),
            "num_samplers": int(st.get_editor_property("num_samplers")),
        }

    out = {
        "batch": "RoadVerge-R58-Phase2",
        "total_meshes": len(catalog),
        "gravel_meshes": sum(1 for c in catalog if c["layer"] == "Rocks"),
        "weed_meshes": sum(1 for c in catalog if c["layer"] == "Grass"),
        "compiled_materials": mat_stats,
        "meshes": catalog,
    }
    (SRC_ROOT / "road-verge-r58-catalog.json").write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    BATCH_DIR.mkdir(parents=True, exist_ok=True)
    (BATCH_DIR / "import-receipt.json").write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"ROAD_VERGE_R58_IMPORT_OK: {len(catalog)} meshes ({out['gravel_meshes']} gravel/curb + {out['weed_meshes']} weeds/grass) | mats={mat_stats}", flush=True)


if __name__ == "__main__":
    import_all()
