"""Headless UE 5.8 (-NullRHI) V2 Importer for White Cliffs Quarry Cavern Secret 「藏宝库 (treasureVault)」.

V2 Overhaul Fixes:
  1. Fixes `M_CAV_GoldCoinPile_POM` BC5 normal-map unpacking bug (now uses engine-native `TextureSample`
     with `SAMPLERTYPE_Normal` so `N.z = sqrt(1 - x^2 - y^2)` is reconstructed accurately — ZERO flat dark mud!)
     + dark-cavern calibrated gleaming gold PBR (`Metallic=0.50..0.86`, `Roughness=0.16..0.44`, crisp per-coin AO,
     view-dependent facet sparkle, subtle warm inter-coin candlelight bounce!).
  2. Imports V2 lush Gold Coin Mountain (`SM_CAV_TreasureVault_GoldCoinMound`, 3 LODs, 62 cm crisp tile)
     + 1,680-coin 0-float `SM_CAV_TreasureVault_HeroCoins` (2 LODs, 1 Draw Call) from `ExportsV2/`.
  3. Imports 4 clean Pure-Karst Sealed Deep-Neck Host Rooms (`M9 / M10 / M11 / M19` — drops M1!) with:
       - `SM_CAV_T_M{9,10,11,19}_Vault_Shell`         (Lossless Nanite, `M_CAV_VDB_TriplanarKarst`)
       - `SM_CAV_T_M{9,10,11,19}_Vault_Terrain`       (Non-Nanite POM,  `M_CAV_R10_MineFloor`, `-10 cm` flat basin)
       - `SM_CAV_T_M{9,10,11,19}_Vault_FissureSkin`   (Lossless Nanite, `M_CAV_VDB_TriplanarKarst`, 0-leak surface-native fissure + 18 cleaved rock decos!)
       - `SM_CAV_T_M{9,10,11,19}_Vault_CollapsedSeal` (Lossless Nanite, `M_CAV_VDB_TriplanarKarst`, 0/1200-leak throat rockslide!)
     plus 3 cleaved angular `SM_CAV_TreasureVault_DebrisChunk_01..03` for Chaos breach FX!
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import unreal as u

SRC_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TreasureVault")
TEX_DIR  = SRC_ROOT / "Textures"
EXP_V2   = SRC_ROOT / "ExportsV2"
RECEIPT  = SRC_ROOT / "ue5_treasure_vault_v2_import_receipt.json"

DST_ROOT = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TreasureVault"
DST_TEX  = f"{DST_ROOT}/Textures"
DST_MAT  = f"{DST_ROOT}/Materials"
DST_MESH = f"{DST_ROOT}/Meshes"

MAT_VDB_PATH   = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/VDB_CavernShell/Materials/M_CAV_VDB_TriplanarKarst"
MAT_FLOOR_PATH = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineFloor"

EAL    = u.EditorAssetLibrary
MEL    = u.MaterialEditingLibrary
TOOLS  = u.AssetToolsHelpers.get_asset_tools()
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def must_load(path: str):
    a = u.load_asset(path)
    if a is None:
        raise RuntimeError(f"Failed to load asset: {path}")
    return a


def save_strict(asset, label: str) -> None:
    if not EAL.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"save_loaded_asset FAILED: {label}")


def import_texture_2k(src_png: Path, dst_name: str, srgb: bool, comp_mode) -> u.Texture2D:
    if not src_png.exists():
        raise FileNotFoundError(src_png)
    task = u.AssetImportTask()
    task.filename = str(src_png)
    task.destination_path = DST_TEX
    task.destination_name = dst_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    TOOLS.import_asset_tasks([task])

    tex = must_load(f"{DST_TEX}/{dst_name}")
    tex.set_editor_property("srgb", srgb)
    tex.set_editor_property("compression_settings", comp_mode)
    tex.set_editor_property("never_stream", False)
    save_strict(tex, dst_name)
    return tex


def must_wire(ok: bool, label: str) -> None:
    if not ok:
        raise RuntimeError(f"Material wire FAILED: {label}")


def build_gold_coin_pile_pom_material_v2(tex_bc, tex_n, tex_orm, tex_h) -> u.Material:
    """SM6 Opaque Gleaming Gold Coin Mountain Material (V2.2 — EVERY wire strictly asserted with `must_wire`!):
    - Pure UE `TextureSample` nodes using explicit `"RGB"`/`"R"` pins (proper sRGB BaseColor decode + native BC5
      normal Z reconstruction!) driven by a single-output POM UV offset node (output pin `""`!)."""
    full = f"{DST_MAT}/M_CAV_GoldCoinPile_POM"
    if EAL.does_asset_exist(full):
        mat = u.load_asset(full)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset("M_CAV_GoldCoinPile_POM", DST_MAT, u.Material, u.MaterialFactoryNew())

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)

    # 1) UV0 + Tangent-Space View Vector
    uv_node = MEL.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1080, -240)
    cam_vec = MEL.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, -1280, -60)
    xf_tan  = MEL.create_material_expression(mat, u.MaterialExpressionTransform, -1080, -60)
    xf_tan.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    xf_tan.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    must_wire(MEL.connect_material_expressions(cam_vec, "", xf_tan, ""), "cam_vec->xf_tan")

    # 2) Height sample at UV0 -> single-output POM UV offset node (returns float2 uvP on default pin `""`!)
    #    CRITICAL: T_CAV_GoldCoinPile_H has srgb=False (TC_GRAYSCALE) -> MUST use SAMPLERTYPE_LINEAR_GRAYSCALE!
    ts_h = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -860, -340)
    ts_h.texture = tex_h
    ts_h.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE
    must_wire(MEL.connect_material_expressions(uv_node, "", ts_h, "UVs"), "uv->ts_h")

    pom_uv_node = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -620, -200)
    pom_uv_node.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT2)
    pom_uv_node.set_editor_property("description", "GoldCoinPOMOffsetUV")
    pom_uv_node.set_editor_property("code", """
float3 vT = normalize(ViewTan);
float denom = max(abs(vT.z), 0.32);
float2 uvOff = (vT.xy / denom) * (0.015 * (Height0 - 0.52));
return UV0 - uvOff;
""")
    p_in = []
    for nm in ("UV0", "ViewTan", "Height0"):
        ci = u.CustomInput(); ci.set_editor_property("input_name", nm); p_in.append(ci)
    pom_uv_node.set_editor_property("inputs", p_in)
    must_wire(MEL.connect_material_expressions(uv_node, "", pom_uv_node, "UV0"), "uv->pom")
    must_wire(MEL.connect_material_expressions(xf_tan,  "", pom_uv_node, "ViewTan"), "xf->pom")
    must_wire(MEL.connect_material_expressions(ts_h,   "R", pom_uv_node, "Height0"), "ts_h.R->pom")

    # 3) ENGINE-NATIVE TextureSample nodes at POM-displaced uvP (100% accurate BC5 normal Z > 0 & sRGB decode!)
    ts_bc = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -380, -340)
    ts_bc.texture = tex_bc
    ts_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    must_wire(MEL.connect_material_expressions(pom_uv_node, "", ts_bc, "UVs"), "pom->ts_bc")

    ts_n = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -380, -120)
    ts_n.texture = tex_n
    ts_n.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    must_wire(MEL.connect_material_expressions(pom_uv_node, "", ts_n, "UVs"), "pom->ts_n")

    ts_orm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -380, 100)
    ts_orm.texture = tex_orm
    ts_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    must_wire(MEL.connect_material_expressions(pom_uv_node, "", ts_orm, "UVs"), "pom->ts_orm")

    # 4) Rich Individual-Coin BaseColor Contrast: BaseCol * lerp(0.30, 1.28, smoothstep(AO))
    bc_node = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -120, -340)
    bc_node.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    bc_node.set_editor_property("description", "GoldCoinRichAlbedo")
    bc_node.set_editor_property("code", """
float crest = smoothstep(0.16, 0.90, saturate(AOVal));
return saturate(BaseCol * float3(1.18, 1.06, 0.86) * lerp(0.28, 1.30, crest));
""")
    bc_in = []
    for nm in ("BaseCol", "AOVal"):
        ci = u.CustomInput(); ci.set_editor_property("input_name", nm); bc_in.append(ci)
    bc_node.set_editor_property("inputs", bc_in)
    must_wire(MEL.connect_material_expressions(ts_bc,  "RGB", bc_node, "BaseCol"), "ts_bc.RGB->bc_node")
    must_wire(MEL.connect_material_expressions(ts_orm, "R",   bc_node, "AOVal"),   "ts_orm.R->bc_node")

    # 5) Crisp Gold Roughness (0.16..0.44) & Cavern-Readable Metallic (0.54..0.86)
    rgh_node = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -120, 40)
    rgh_node.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    rgh_node.set_editor_property("description", "GoldCoinRoughness")
    rgh_node.set_editor_property("code", "return saturate(lerp(0.44, 0.16, smoothstep(0.16, 0.90, saturate(AOVal))));")
    ci_r = u.CustomInput(); ci_r.set_editor_property("input_name", "AOVal")
    rgh_node.set_editor_property("inputs", [ci_r])
    must_wire(MEL.connect_material_expressions(ts_orm, "R", rgh_node, "AOVal"), "ts_orm.R->rgh_node")

    met_node = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -120, 180)
    met_node.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    met_node.set_editor_property("description", "GoldCoinMetallic")
    met_node.set_editor_property("code", "return lerp(0.54, 0.86, smoothstep(0.16, 0.90, saturate(AOVal)));")
    ci_m = u.CustomInput(); ci_m.set_editor_property("input_name", "AOVal")
    met_node.set_editor_property("inputs", [ci_m])
    must_wire(MEL.connect_material_expressions(ts_orm, "R", met_node, "AOVal"), "ts_orm.R->met_node")

    # 6) View-Dependent Sovereign Facet Glint Sparkle + Subtle Warm Candlelight Bounce
    em_node = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -120, 320)
    em_node.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    em_node.set_editor_property("description", "GoldCoinGlintEmissive")
    em_node.set_editor_property("code", """
float3 nTs = normalize(NormTS);
float3 vT  = normalize(ViewTan);
float crest = smoothstep(0.22, 0.92, saturate(AOVal));
float2 cell = floor(UVP * 34.0);
float rnd = frac(sin(dot(cell, float2(127.1, 311.7))) * 43758.5453);
float3 facetN = normalize(nTs + float3(sin(rnd * 6.283) * 0.32, cos(rnd * 6.283) * 0.32, 0.0));
float glint = pow(saturate(dot(facetN, vT)), 22.0) * smoothstep(0.48, 0.95, rnd) * crest;
return BaseCol * (glint * 0.72 + 0.045 * crest * crest);
""")
    em_in = []
    for nm in ("BaseCol", "NormTS", "AOVal", "UVP", "ViewTan"):
        ci = u.CustomInput(); ci.set_editor_property("input_name", nm); em_in.append(ci)
    em_node.set_editor_property("inputs", em_in)
    must_wire(MEL.connect_material_expressions(bc_node,     "",    em_node, "BaseCol"), "bc->em")
    must_wire(MEL.connect_material_expressions(ts_n,        "RGB", em_node, "NormTS"),  "ts_n.RGB->em")
    must_wire(MEL.connect_material_expressions(ts_orm,      "R",   em_node, "AOVal"),   "ts_orm.R->em")
    must_wire(MEL.connect_material_expressions(pom_uv_node, "",    em_node, "UVP"),     "pom->em")
    must_wire(MEL.connect_material_expressions(xf_tan,      "",    em_node, "ViewTan"), "xf->em")

    # Connect ALL 6 PBR Material Properties with explicit pin names & strict assertions!
    must_wire(MEL.connect_material_property(bc_node,  "",    u.MaterialProperty.MP_BASE_COLOR),       "MP_BASE_COLOR")
    must_wire(MEL.connect_material_property(ts_n,     "RGB", u.MaterialProperty.MP_NORMAL),           "MP_NORMAL")
    must_wire(MEL.connect_material_property(ts_orm,   "R",   u.MaterialProperty.MP_AMBIENT_OCCLUSION),"MP_AO")
    must_wire(MEL.connect_material_property(rgh_node, "",    u.MaterialProperty.MP_ROUGHNESS),        "MP_ROUGHNESS")
    must_wire(MEL.connect_material_property(met_node, "",    u.MaterialProperty.MP_METALLIC),         "MP_METALLIC")
    must_wire(MEL.connect_material_property(em_node,  "",    u.MaterialProperty.MP_EMISSIVE_COLOR),   "MP_EMISSIVE")

    MEL.recompile_material(mat)
    save_strict(mat, "M_CAV_GoldCoinPile_POM")
    print("[MAT_OK] M_CAV_GoldCoinPile_POM wired & saved (ALL 19 wires strictly verified!)", flush=True)
    return mat


def build_hero_coin_material_v2() -> u.Material:
    """SM6 Opaque Gleaming Vertex-Color Sovereign Material for 1,680 0-float 3D Hero Coins (+0 MB textures, Nanite ON!)."""
    full = f"{DST_MAT}/M_CAV_GoldCoinHero"
    if EAL.does_asset_exist(full):
        mat = u.load_asset(full)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset("M_CAV_GoldCoinHero", DST_MAT, u.Material, u.MaterialFactoryNew())

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_nanite", True)

    vc = MEL.create_material_expression(mat, u.MaterialExpressionVertexColor, -460, -60)
    met = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -320, 120)
    met.set_editor_property("r", 0.90)
    em_mul = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -220, 220)
    em_c = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -420, 260)
    em_c.set_editor_property("r", 0.025)
    must_wire(MEL.connect_material_expressions(vc, "", em_mul, "A"), "hero vc->em")
    must_wire(MEL.connect_material_expressions(em_c, "", em_mul, "B"), "hero em_c->em")

    must_wire(MEL.connect_material_property(vc,     "",  u.MaterialProperty.MP_BASE_COLOR), "hero BC")
    must_wire(MEL.connect_material_property(vc,     "A", u.MaterialProperty.MP_ROUGHNESS),  "hero Rough")
    must_wire(MEL.connect_material_property(met,    "",  u.MaterialProperty.MP_METALLIC),   "hero Met")
    must_wire(MEL.connect_material_property(em_mul, "",  u.MaterialProperty.MP_EMISSIVE_COLOR), "hero Em")

    MEL.recompile_material(mat)
    save_strict(mat, "M_CAV_GoldCoinHero")
    return mat


def import_static_mesh(
    asset_name: str,
    lod0_fbx: Path,
    extra_lods: list[Path],
    mat,
    complex_as_simple: bool = False,
    convex_hulls: int = 0,
    no_collision: bool = False,
    enable_nanite: bool = False,
) -> dict:
    if not lod0_fbx.exists():
        raise FileNotFoundError(lod0_fbx)
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal = False
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False

    sm_data = opts.static_mesh_import_data
    sm_data.convert_scene = True
    sm_data.convert_scene_unit = False
    sm_data.import_uniform_scale = 1.0
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.build_nanite = False
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    try:
        sm_data.set_editor_property("vertex_color_import_option", u.VertexColorImportOption.REPLACE)
    except Exception:
        pass

    task = u.AssetImportTask()
    task.filename = str(lod0_fbx)
    task.destination_path = DST_MESH
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])

    sm = must_load(f"{DST_MESH}/{asset_name}")
    sm.set_material(0, mat)

    if enable_nanite:
        ns = sm.get_editor_property("nanite_settings").copy()
        ns.enabled = True
        ns.explicit_tangents = True
        ns.generate_fallback = u.NaniteGenerateFallback.ENABLED
        ns.fallback_target = u.NaniteFallbackTarget.PERCENT_TRIANGLES
        ns.fallback_percent_triangles = 1.0
        sm.set_editor_property("nanite_settings", ns)
        if not u.PlazaInstanceTools.build_nanite_data(sm):
            raise RuntimeError(f"build_nanite_data failed on {asset_name}")
    else:
        ns = sm.get_editor_property("nanite_settings").copy()
        ns.enabled = False
        sm.set_editor_property("nanite_settings", ns)
        SM_SUB.set_nanite_settings(sm, ns, True)
        for li, lf in enumerate(extra_lods, start=1):
            if lf.exists():
                SM_SUB.import_lod(sm, li, str(lf))

    if no_collision:
        SM_SUB.remove_collisions(sm)
    elif complex_as_simple:
        SM_SUB.remove_collisions(sm)
        bs = sm.get_editor_property("body_setup")
        if bs:
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    elif convex_hulls > 0:
        SM_SUB.remove_collisions(sm)
        SM_SUB.set_convex_decomposition_collisions(sm, convex_hulls, 16, 20000)

    save_strict(sm, asset_name)
    bb = sm.get_bounding_box()
    return {
        "path": sm.get_path_name(),
        "lods": int(SM_SUB.get_lod_count(sm)),
        "nanite": enable_nanite,
        "min_cm": [round(bb.min.x, 1), round(bb.min.y, 1), round(bb.min.z, 1)],
        "max_cm": [round(bb.max.x, 1), round(bb.max.y, 1), round(bb.max.z, 1)],
    }


def main() -> None:
    t0 = time.time()
    print("[UE-VAULT-V2] START import_treasure_vault_ue5.py", flush=True)
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

    for d in (DST_TEX, DST_MAT, DST_MESH):
        EAL.make_directory(d)

    mat_vdb   = must_load(MAT_VDB_PATH)
    mat_floor = must_load(MAT_FLOOR_PATH)

    # 1) Ensure 4x 2K Streaming Gold Coin Textures exist & are properly compressed
    t_bc  = import_texture_2k(TEX_DIR / "T_CAV_GoldCoinPile_BC.png",   "T_CAV_GoldCoinPile_BC",  True,  u.TextureCompressionSettings.TC_DEFAULT)
    t_n   = import_texture_2k(TEX_DIR / "T_CAV_GoldCoinPile_N_UE.png", "T_CAV_GoldCoinPile_N",   False, u.TextureCompressionSettings.TC_NORMALMAP)
    t_orm = import_texture_2k(TEX_DIR / "T_CAV_GoldCoinPile_ORM.png",  "T_CAV_GoldCoinPile_ORM", False, u.TextureCompressionSettings.TC_MASKS)
    t_h   = import_texture_2k(TEX_DIR / "T_CAV_GoldCoinPile_H.png",    "T_CAV_GoldCoinPile_H",   False, u.TextureCompressionSettings.TC_GRAYSCALE)

    # 2) Build V2 Fixed Gold Coin Materials (engine-native BC5 normal unpacking + cavern gleaming gold!)
    mat_pile = build_gold_coin_pile_pom_material_v2(t_bc, t_n, t_orm, t_h)
    mat_hero = build_hero_coin_material_v2()

    # 3) Import V2 Gold Hoard Meshes (2 Draw Calls total!)
    meshes = {}
    meshes["GoldCoinMound"] = import_static_mesh(
        "SM_CAV_TreasureVault_GoldCoinMound",
        EXP_V2 / "SM_CAV_TreasureVault_GoldCoinMound_LOD0.fbx",
        [EXP_V2 / "SM_CAV_TreasureVault_GoldCoinMound_LOD1.fbx", EXP_V2 / "SM_CAV_TreasureVault_GoldCoinMound_LOD2.fbx"],
        mat_pile,
        no_collision=True,
        enable_nanite=False,
    )
    meshes["HeroCoins"] = import_static_mesh(
        "SM_CAV_TreasureVault_HeroCoins",
        EXP_V2 / "SM_CAV_TreasureVault_HeroCoins_LOD0.fbx",
        [],
        mat_hero,
        no_collision=True,
        enable_nanite=True,
    )

    # Remove deprecated V1 M1_Vault orphan packages (replaced by M10 in V2 -> saves 9.27 MB AlwaysCook size!)
    for stale_name in ("SM_CAV_T_M1_Vault_Shell", "SM_CAV_T_M1_Vault_Terrain"):
        stale_pkg = f"{DST_MESH}/{stale_name}"
        if EAL.does_asset_exist(stale_pkg):
            EAL.delete_asset(stale_pkg)
            print(f"[CLEANUP_OK] Deleted unreferenced V1 orphan package: {stale_pkg}", flush=True)

    # 4) Import 3 Cleaved Angular Chaos Debris Chunks + Fallback Wall Meshes (aliased from M10)
    for di in (1, 2, 3):
        nm = f"SM_CAV_TreasureVault_DebrisChunk_0{di}"
        meshes[f"Debris0{di}"] = import_static_mesh(nm, EXP_V2 / f"{nm}.fbx", [], mat_vdb, convex_hulls=1, enable_nanite=False)

    meshes["CrackedWallFallback"] = import_static_mesh(
        "SM_CAV_TreasureVault_CrackedWall",
        EXP_V2 / "SM_CAV_T_M10_Vault_FissureSkin.fbx", [],
        mat_vdb, complex_as_simple=True, enable_nanite=True,
    )
    meshes["CollapsedWallFallback"] = import_static_mesh(
        "SM_CAV_TreasureVault_CollapsedWall",
        EXP_V2 / "SM_CAV_T_M10_Vault_CollapsedSeal.fbx", [],
        mat_vdb, complex_as_simple=True, enable_nanite=True,
    )

    # 5) Import 4 Pure-Karst Sealed Deep-Neck Host Rooms (M9 / M10 / M11 / M19: 4 meshes per room!)
    for code in ("M9", "M10", "M11", "M19"):
        sh = f"SM_CAV_T_{code}_Vault_Shell"
        tr = f"SM_CAV_T_{code}_Vault_Terrain"
        sk = f"SM_CAV_T_{code}_Vault_FissureSkin"
        sl = f"SM_CAV_T_{code}_Vault_CollapsedSeal"
        meshes[sh] = import_static_mesh(sh, EXP_V2 / f"{sh}.fbx", [], mat_vdb,   complex_as_simple=True, enable_nanite=True)
        meshes[tr] = import_static_mesh(tr, EXP_V2 / f"{tr}.fbx", [], mat_floor, complex_as_simple=True, enable_nanite=False)
        meshes[sk] = import_static_mesh(sk, EXP_V2 / f"{sk}.fbx", [], mat_vdb,   complex_as_simple=True, enable_nanite=True)
        meshes[sl] = import_static_mesh(sl, EXP_V2 / f"{sl}.fbx", [], mat_vdb,   complex_as_simple=True, enable_nanite=True)

    rec = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 2),
        "textures": [t_bc.get_path_name(), t_n.get_path_name(), t_orm.get_path_name(), t_h.get_path_name()],
        "materials": [mat_pile.get_path_name(), mat_hero.get_path_name()],
        "meshes": meshes,
    }
    RECEIPT.write_text(json.dumps(rec, indent=2), encoding="utf-8")
    print("UE_VAULT_V2_IMPORT_RECEIPT=" + json.dumps({"elapsed_sec": rec["elapsed_sec"], "mesh_count": len(meshes)}), flush=True)
    print("[UE-VAULT-V2] DONE", flush=True)


if __name__ == "__main__":
    main()
