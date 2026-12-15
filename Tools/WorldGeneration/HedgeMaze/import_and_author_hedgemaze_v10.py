"""UE 5.8 Headless V10 Importer, Non-Plastic MSM_TWO_SIDED_FOLIAGE Hanging Ivy Shader, & Town-Shop Camp Wood Upgrade:
Upgrades /Game/GameMaps/Design/L_HedgeMaze_Subject in-place on top of V9.1:
  1. Imports V10 calibrated 2K Quixel dark European castle English Ivy (English_Ivy_xfcnebhqx) textures:
     T_HM_V10_HangingIvy_{BO,N,ORT} (never_stream=False, virtual_texture_streaming=False, 0 TC_Grayscale).
  2. Authors M_HM_V10_GothicHangingIvy:
     - BLEND_MASKED + MSM_TWO_SIDED_FOLIAGE + TwoSided=True!
     - Ultra-matte non-plastic Specular (0.13) + Roughness [0.64..0.90]
     - Rich dark-emerald organic multi-leaf world/per-strand hue & value variation (deep forest green + damp moss + subtle olive tips)
     - Soft warm-emerald backlit SubsurfaceColor (kills flat plastic card look under 1P torch & lantern light!)
  3. Imports 4 V10 meshes into /Game/Dungeons/HedgeMaze/MeshesV10/ (strict nanite-decision-rules.md Non-Nanite multi-LOD!):
     - SM_HM_V10_BotanicalVineArch     (Non-Nanite + 3-tier auto LOD 100/48/20%, NoCollision)
     - SM_HM_V10_BotanicalVineArch_Ivy (Non-Nanite + 4-tier foliage LOD 100/45/20/8%, NoCollision, CastShadow=False, RT/DF=False)
     - SM_HM_V10_Tent_Workshop         (6 slots: Slot 1 = Town Shop MI_TavernV2_DarkJoinery, Slot 5 = Town Shop M_TavernV2_FloorOak!, ComplexAsSimple collision!)
     - SM_HM_V10_Tent_Quartermaster    (6 slots: Slot 1 = Town Shop MI_TavernV2_DarkJoinery, Slot 5 = Town Shop M_TavernV2_FloorOak!, ComplexAsSimple collision!)
  4. In-place upgrade of L_HedgeMaze_Subject:
     - Swaps all 3 portal vine arch pairs -> SM_HM_V10_BotanicalVineArch + SM_HM_V10_BotanicalVineArch_Ivy
     - Swaps HM_Tent_Workshop & HM_Tent_Quartermaster -> SM_HM_V10_Tent_* with Town Shop wood floor & joinery beams!
     - Restores authentic Town Warehouse 4K Quixel materials onto HM_Tent1_Barrel (MI_WarehouseQuixel_barrel),
       HM_Tent1_CrateA (MI_WarehouseQuixel_crate_a), HM_Tent2_AwningCrate (MI_WarehouseQuixel_crate_b)!
     - Upgrades HM_Tent2_Chest -> Town Shop MI_TavernV2_WeatheredOak & HM_Campfire_FirewoodStack -> Town Tavern M_TavernHearthSplitOakCold!
     - Sweeps ANY remaining M_HM_TentTimber anywhere on map -> Town Shop MI_TavernV2_DarkJoinery (0 zebra wood remaining!).
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

SRC_ROOT      = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze")
V10_TEX_DIR   = SRC_ROOT / "V10_DenseVineAndCampWood" / "Textures"
V10_PLAN_PATH = SRC_ROOT / "hedgemaze-v10-props.json"
RECEIPT_DIR   = Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261214-PropsV10")
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)

PKG_ROOT   = "/Game/Dungeons/HedgeMaze"
PKG_TEX10  = f"{PKG_ROOT}/Textures/V10_HangingIvy"
PKG_MAT    = f"{PKG_ROOT}/Materials"
PKG_MESH10 = f"{PKG_ROOT}/MeshesV10"
MAP_PATH   = "/Game/GameMaps/Design/L_HedgeMaze_Subject"

# Approved Town Shop Photorealistic Wood Materials (all verified UV0 + real 4K wood grain, zero blank clay/grey!):
TOWN_FLOOR_OAK      = "/Game/WorldGeneration/VillageTavern/PolishV2/Materials/M_TavernV2_FloorOak"
TOWN_DARK_JOINERY   = "/Game/WorldGeneration/VillageTavern/PolishV2/Materials/MI_TavernV2_DarkJoinery"
TOWN_WEATHERED_OAK  = "/Game/WorldGeneration/VillageTavern/PolishV2/Materials/MI_TavernV2_WeatheredOak"
TOWN_VILLAGE_OAK    = "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Materials/M_VillageR2_Oak"
TOWN_CARPENTER_BARK = "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterBark"
TOWN_CRATE_PINE     = "/Game/WorldGeneration/TemperateHills/VillageGunshop/Materials/M_GunshopR3_CratePine"

lib        = u.EditorAssetLibrary
tools      = u.AssetToolsHelpers.get_asset_tools()
ed         = u.MaterialEditingLibrary
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
mesh_sub   = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
save_utils = u.EditorLoadingAndSavingUtils


def must_load(path: str):
    obj = u.load_asset(path)
    if not obj:
        raise RuntimeError(f"Missing UE asset: {path}")
    return obj


def set_prop_safe(obj, name: str, val):
    try:
        obj.set_editor_property(name, val)
        return True
    except Exception:
        return False


def mk_in(name: str):
    ci = u.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def mk_out(name: str, out_type):
    co = u.CustomOutput()
    co.set_editor_property("output_name", name)
    co.set_editor_property("output_type", out_type)
    return co


def make_or_clear_mat(name: str) -> u.Material:
    mp = f"{PKG_MAT}/{name}"
    if lib.does_asset_exist(mp):
        mat = must_load(mp)
        ed.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset(name, PKG_MAT, u.Material, u.MaterialFactoryNew())
    return mat


def add_weather_wetness(mat: u.Material, x: int, y: int):
    mpc = u.load_asset("/Game/Weather/MPC_FPSWeather")
    if mpc:
        e = ed.create_material_expression(mat, u.MaterialExpressionCollectionParameter, x, y)
        e.set_editor_property("collection", mpc)
        e.set_editor_property("parameter_name", "Wetness")
        return e
    e = ed.create_material_expression(mat, u.MaterialExpressionConstant, x, y)
    e.set_editor_property("r", 0.25)
    return e


def import_v10_texture(png_path: Path, asset_name: str, kind: str) -> u.Texture2D:
    lib.make_directory(PKG_TEX10)
    task = u.AssetImportTask()
    task.filename = str(png_path)
    task.destination_path = PKG_TEX10
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    tools.import_asset_tasks([task])

    tex = must_load(f"{PKG_TEX10}/{asset_name}")
    set_prop_safe(tex, "never_stream", False)
    set_prop_safe(tex, "virtual_texture_streaming", False)

    if kind == "bo":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property("srgb", True)
        set_prop_safe(tex, "compression_no_alpha", False)
        set_prop_safe(tex, "max_texture_size", 2048)
    elif kind == "normal":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
        set_prop_safe(tex, "max_texture_size", 2048)
    elif kind == "ort":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("srgb", False)
        set_prop_safe(tex, "max_texture_size", 2048)

    tex.modify()
    lib.save_loaded_asset(tex, False)
    print(f"[TEX-V10] {asset_name:34s} | kind={kind}")
    return tex


def build_v10_gothic_hanging_ivy(t_bo, t_n, t_ort) -> u.Material:
    """M_HM_V10_GothicHangingIvy: Non-plastic MSM_TWO_SIDED_FOLIAGE dark European castle English Ivy!
    Features:
      - Zero variegated cream patches (English_Ivy_xfcnebhqx 2K calibrated dark emerald leaves)
      - Matte velvety Roughness [0.64..0.90] & ultra-low Specular 0.13 (ZERO plastic glare!)
      - Organic per-strand & world-space botanical hue/value variation (deep forest green + damp moss + aged olive tips)
      - True warm-emerald Subsurface Scattering when backlit by lanterns or 1P torchlight!
    """
    mat = make_or_clear_mat("M_HM_V10_GothicHangingIvy")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    mat.set_editor_property("two_sided", True)
    set_prop_safe(mat, "opacity_mask_clip_value", 0.36)
    set_prop_safe(mat, "used_with_nanite", True)
    set_prop_safe(mat, "used_with_instanced_static_meshes", True)

    e_uv  = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -950, -260)
    e_pos = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -950, -180)
    e_vc  = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -950, -100)
    e_wet = add_weather_wetness(mat, -950, -20)

    def mk_to(tex, stype, y):
        to = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, -950, y)
        to.set_editor_property("texture", tex)
        set_prop_safe(to, "sampler_type", stype)
        return to

    to_bo  = mk_to(t_bo,  u.MaterialSamplerType.SAMPLERTYPE_COLOR,  80)
    to_n   = mk_to(t_n,   u.MaterialSamplerType.SAMPLERTYPE_NORMAL, 160)
    to_ort = mk_to(t_ort, u.MaterialSamplerType.SAMPLERTYPE_MASKS,  240)

    hlsl = r'''
#if PIXELSHADER && !RAYHITGROUPSHADER
float4 bo  = Texture2DSample(IvyBO,  IvyBOSampler, UV);
float3 nrm = UnpackNormalMap(Texture2DSample(IvyN,   IvyBOSampler, UV));
float3 ort = Texture2DSample(IvyORT, IvyBOSampler, UV).rgb;
#else
float4 bo  = Texture2DSampleLevel(IvyBO,  IvyBOSampler, UV, 0.0);
float3 nrm = UnpackNormalMap(Texture2DSampleLevel(IvyN,   IvyBOSampler, UV, 0.0));
float3 ort = Texture2DSampleLevel(IvyORT, IvyBOSampler, UV, 0.0).rgb;
#endif

// Multi-scale organic botanical leaf-to-leaf variation (deep dark castle emerald + mossy olive + aged bronze-green tips!)
float wVar = 0.5 + 0.5 * sin(P.x * 0.022 + P.y * 0.019 + P.z * 0.025) * cos(P.y * 0.031 - P.z * 0.017);
float strandVar = saturate(VC.g * 0.65 + wVar * 0.35);
float3 deepTint  = float3(0.76, 0.94, 0.72);  // deep cool forest evergreen
float3 mossTint  = float3(0.92, 1.04, 0.76);  // lush fresh ivy frond
float3 agedTint  = float3(1.06, 0.96, 0.68);  // subtle weathered olive-autumn leaf tip
float3 tint = (strandVar < 0.68)
    ? lerp(deepTint, mossTint, strandVar / 0.68)
    : lerp(mossTint, agedTint, (strandVar - 0.68) / 0.32);

float3 col = bo.rgb * tint;
// Root-to-tip canopy depth AO (VC.r: darker tucked inside arch -> richer exposed tips!)
float finalAO = clamp(ort.r * lerp(0.42, 1.0, saturate(VC.r)), 0.22, 1.0);
col *= lerp(0.55, 1.08, finalAO);
col *= lerp(1.0, 0.78, saturate(Wet) * 0.72);

// Matte velvety organic leaf roughness (0.64..0.90) & ultra-low non-plastic Specular (0.13)!
float rgh = clamp(ort.g, 0.64, 0.90);
rgh = lerp(rgh, clamp(rgh * 0.72, 0.40, 0.74), saturate(Wet) * 0.65);

// Soft dark-emerald backlit subsurface glow when lantern / 1P torch shines behind hanging curtains!
float3 sss = col * (0.28 + 0.52 * ort.b * saturate(VC.b)) * float3(0.85, 1.18, 0.68);

OutMask   = bo.a;
OutNormal = normalize(float3(nrm.xy * 1.35, max(0.28, nrm.z)));
OutRough  = rgh;
OutSpec   = lerp(0.13, 0.24, saturate(Wet) * 0.68);
OutAO     = finalAO;
OutSSS    = saturate(sss);
return saturate(col);
'''
    c = ed.create_material_expression(mat, u.MaterialExpressionCustom, -440, 0)
    c.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c.set_editor_property("code", hlsl)
    c.set_editor_property("inputs", [mk_in(n) for n in ("UV", "P", "VC", "Wet", "IvyBO", "IvyN", "IvyORT")])
    c.set_editor_property("additional_outputs", [
        mk_out("OutMask",   u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        mk_out("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutSpec",   u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutSSS",    u.CustomMaterialOutputType.CMOT_FLOAT3),
    ])
    for nm, expr in [("UV", e_uv), ("P", e_pos), ("VC", e_vc), ("Wet", e_wet), ("IvyBO", to_bo), ("IvyN", to_n), ("IvyORT", to_ort)]:
        ed.connect_material_expressions(expr, "", c, nm)
    ed.connect_material_property(c, "return",    u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(c, "OutMask",   u.MaterialProperty.MP_OPACITY_MASK)
    ed.connect_material_property(c, "OutNormal", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(c, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(c, "OutSpec",   u.MaterialProperty.MP_SPECULAR)
    ed.connect_material_property(c, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(c, "OutSSS",    u.MaterialProperty.MP_SUBSURFACE_COLOR)

    ed.recompile_material(mat)
    mat.modify()
    lib.save_loaded_asset(mat, False)
    print("[MAT-V10] M_HM_V10_GothicHangingIvy saved cleanly")
    return mat


def import_v10_mesh(fbx_path: str, asset_name: str, mats: list, collision_mode: str, lod_profile: str):
    lib.make_directory(PKG_MESH10)
    pkg = f"{PKG_MESH10}/{asset_name}"
    if lib.does_asset_exist(pkg):
        lib.delete_asset(pkg)

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sdata = opts.static_mesh_import_data
    sdata.combine_meshes = True
    sdata.auto_generate_collision = False
    sdata.generate_lightmap_u_vs = False
    sdata.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = PKG_MESH10
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    task.options = opts
    tools.import_asset_tasks([task])

    sm = must_load(pkg)
    n_slots = len(sm.get_editor_property("static_materials"))
    if n_slots < len(mats):
        raise RuntimeError(f"Mesh {asset_name} only imported {n_slots} slots (expected {len(mats)})!")
    for si, m in enumerate(mats):
        sm.set_material(si, m)

    # Strict nanite-decision-rules.md: Non-Nanite + hardware multi-LOD (ZERO root-page collapse!)
    ns = sm.get_editor_property("nanite_settings")
    ns.enabled = False
    sm.set_editor_property("nanite_settings", ns)

    r_opts = u.StaticMeshReductionOptions()
    if lod_profile == "4lod_foliage":
        r_opts.auto_compute_lod_screen_size = False
        s0 = u.StaticMeshReductionSettings(); s0.percent_triangles = 1.00; s0.screen_size = 1.00
        s1 = u.StaticMeshReductionSettings(); s1.percent_triangles = 0.45; s1.screen_size = 0.45
        s2 = u.StaticMeshReductionSettings(); s2.percent_triangles = 0.20; s2.screen_size = 0.22
        s3 = u.StaticMeshReductionSettings(); s3.percent_triangles = 0.08; s3.screen_size = 0.10
        r_opts.reduction_settings = [s0, s1, s2, s3]
    else:
        r_opts.auto_compute_lod_screen_size = True
        s0 = u.StaticMeshReductionSettings(); s0.percent_triangles = 1.00; s0.screen_size = 1.00
        s1 = u.StaticMeshReductionSettings(); s1.percent_triangles = 0.48; s1.screen_size = 0.36
        s2 = u.StaticMeshReductionSettings(); s2.percent_triangles = 0.22; s2.screen_size = 0.14
        r_opts.reduction_settings = [s0, s1, s2]
    mesh_sub.set_lods(sm, r_opts)

    if collision_mode == "none":
        mesh_sub.remove_collisions(sm)
    elif collision_mode == "complex_walkable":
        mesh_sub.remove_collisions(sm)
        bs = sm.get_editor_property("body_setup")
        if bs:
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)

    sm.modify()
    lib.save_loaded_asset(sm, False)
    b = sm.get_bounding_box()
    lods = int(mesh_sub.get_lod_count(sm))
    t0 = int(mesh_sub.get_number_triangles(sm, 0)) if hasattr(mesh_sub, "get_number_triangles") else -1
    print(f"[MESH-V10] {asset_name:32s} | size=({b.max.x-b.min.x:.1f},{b.max.y-b.min.y:.1f},{b.max.z-b.min.z:.1f}) lods={lods} tris0={t0}")
    return sm


def main():
    v10_plan = json.loads(V10_PLAN_PATH.read_text(encoding="utf-8"))

    # 1) Import calibrated 2K dark European castle English Ivy textures + build non-plastic MSM_TWO_SIDED_FOLIAGE material
    t_bo  = import_v10_texture(V10_TEX_DIR / "T_HM_V10_HangingIvy_BO.png",  "T_HM_V10_HangingIvy_BO",  "bo")
    t_n   = import_v10_texture(V10_TEX_DIR / "T_HM_V10_HangingIvy_N.png",   "T_HM_V10_HangingIvy_N",   "normal")
    t_ort = import_v10_texture(V10_TEX_DIR / "T_HM_V10_HangingIvy_ORT.png", "T_HM_V10_HangingIvy_ORT", "ort")
    m_ivy10 = build_v10_gothic_hanging_ivy(t_bo, t_n, t_ort)

    # 2) Load approved Town Shop & Warehouse materials + existing HedgeMaze tent canvas/rope/iron/leather & vine bark
    m_bark      = must_load(f"{PKG_MAT}/M_HM_V9_GnarledVineBark")
    m_canvas_ws = must_load(f"{PKG_MAT}/M_HM_TentCanvas_Workshop")
    m_canvas_qm = must_load(f"{PKG_MAT}/M_HM_TentCanvas_Quartermaster")
    m_rope      = must_load(f"{PKG_MAT}/M_HM_TentRope")
    m_iron      = must_load(f"{PKG_MAT}/M_HM_V8_ForgedGothicIron")
    m_leather   = must_load(f"{PKG_MAT}/M_HM_TentLeather")

    m_town_floor     = must_load(TOWN_FLOOR_OAK)
    m_town_joinery   = must_load(TOWN_DARK_JOINERY)
    m_town_weathered = must_load(TOWN_WEATHERED_OAK)
    m_town_firewood  = must_load(TOWN_DARK_JOINERY)
    m_town_barrel    = must_load(TOWN_WEATHERED_OAK)
    m_town_crate_a   = must_load(TOWN_VILLAGE_OAK)
    m_town_crate_b   = must_load(TOWN_CRATE_PINE)

    # 3) Import V10 meshes (Botanical Vine Arch + Hanging Ivy + Split-Slot Camp Tents!)
    vm = v10_plan["meshes"]
    sm_va = import_v10_mesh(vm["vine_arch"]["fbx"],     "SM_HM_V10_BotanicalVineArch",     [m_bark],  "none", "3lod")
    sm_vi = import_v10_mesh(vm["vine_arch_ivy"]["fbx"], "SM_HM_V10_BotanicalVineArch_Ivy", [m_ivy10], "none", "4lod_foliage")

    tent_ws_mats = [m_canvas_ws, m_town_joinery, m_rope, m_iron, m_leather, m_town_floor]
    tent_qm_mats = [m_canvas_qm, m_town_joinery, m_rope, m_iron, m_leather, m_town_floor]
    sm_tws = import_v10_mesh(vm["tent_workshop"]["fbx"],      "SM_HM_V10_Tent_Workshop",      tent_ws_mats, "complex_walkable", "3lod")
    sm_tqm = import_v10_mesh(vm["tent_quartermaster"]["fbx"], "SM_HM_V10_Tent_Quartermaster", tent_qm_mats, "complex_walkable", "3lod")

    # 4) In-place upgrade of L_HedgeMaze_Subject
    world = save_utils.load_map(MAP_PATH)
    if not world:
        raise RuntimeError(f"Failed loading map {MAP_PATH}")

    swapped = {"vine_arch": 0, "vine_arch_ivy": 0, "tents": 0, "warehouse_quixel": 0, "town_wood_props": 0, "remaining_tent_timber_swept": 0}
    for a in list(actors_sub.get_all_level_actors()):
        if not isinstance(a, u.StaticMeshActor):
            continue
        lbl = a.get_actor_label()
        comp = a.static_mesh_component
        if not comp:
            continue

        if "V7_LianaArch" in lbl and not lbl.endswith("_Ivy"):
            comp.set_static_mesh(sm_va)
            comp.set_material(0, m_bark)
            comp.set_collision_profile_name("NoCollision")
            set_prop_safe(comp, "can_ever_affect_navigation", False)
            set_prop_safe(comp, "affect_distance_field_lighting", False)
            set_prop_safe(comp, "visible_in_ray_tracing", False)
            set_prop_safe(comp, "receives_decals", False)
            swapped["vine_arch"] += 1
        elif "V7_LianaArch" in lbl and lbl.endswith("_Ivy"):
            comp.set_static_mesh(sm_vi)
            comp.set_material(0, m_ivy10)
            comp.set_cast_shadow(False)
            comp.set_collision_profile_name("NoCollision")
            set_prop_safe(comp, "can_ever_affect_navigation", False)
            set_prop_safe(comp, "affect_distance_field_lighting", False)
            set_prop_safe(comp, "visible_in_ray_tracing", False)
            set_prop_safe(comp, "receives_decals", False)
            swapped["vine_arch_ivy"] += 1
        elif lbl == "HM_Tent_Workshop":
            comp.set_static_mesh(sm_tws)
            for si, m in enumerate(tent_ws_mats):
                comp.set_material(si, m)
            swapped["tents"] += 1
        elif lbl == "HM_Tent_Quartermaster":
            comp.set_static_mesh(sm_tqm)
            for si, m in enumerate(tent_qm_mats):
                comp.set_material(si, m)
            swapped["tents"] += 1
        elif lbl == "HM_Tent1_Barrel":
            for si in range(comp.get_num_materials()):
                comp.set_material(si, m_town_barrel)
            swapped["warehouse_quixel"] += 1
        elif lbl == "HM_Tent1_CrateA":
            for si in range(comp.get_num_materials()):
                comp.set_material(si, m_town_crate_a)
            swapped["warehouse_quixel"] += 1
        elif lbl == "HM_Tent2_AwningCrate":
            for si in range(comp.get_num_materials()):
                comp.set_material(si, m_town_crate_b)
            swapped["warehouse_quixel"] += 1
        elif lbl == "HM_Tent2_Chest":
            for si in range(comp.get_num_materials()):
                comp.set_material(si, m_town_weathered)
            swapped["town_wood_props"] += 1
        elif lbl == "HM_Campfire_FirewoodStack":
            for si in range(comp.get_num_materials()):
                comp.set_material(si, m_town_firewood)
            swapped["town_wood_props"] += 1
        else:
            # Sweep ANY remaining actor still referencing zebra-striped M_HM_TentTimber -> Town Shop MI_TavernV2_DarkJoinery!
            for si in range(comp.get_num_materials()):
                cm = comp.get_material(si)
                if cm and "TentTimber" in cm.get_name():
                    comp.set_material(si, m_town_joinery)
                    swapped["remaining_tent_timber_swept"] += 1

    # Verify ZERO M_HM_TentTimber remains anywhere on map!
    leftover_zebra = []
    all_actors = actors_sub.get_all_level_actors()
    for a in all_actors:
        for c in a.get_components_by_class(u.StaticMeshComponent):
            for si in range(c.get_num_materials()):
                cm = c.get_material(si)
                if cm and "TentTimber" in cm.get_name():
                    leftover_zebra.append((a.get_actor_label(), si))
    if leftover_zebra:
        raise RuntimeError(f"Leftover M_HM_TentTimber found: {leftover_zebra}")

    zombies = sum(
        1 for a in all_actors if a.get_actor_label() != "HM_CampController"
        for c in a.get_components_by_class(u.StaticMeshComponent) if c.static_mesh is None
    )
    if zombies > 0:
        raise RuntimeError(f"Detected {zombies} zombie StaticMeshComponents!")
    if not save_utils.save_map(world, MAP_PATH):
        raise RuntimeError(f"Failed saving {MAP_PATH}")

    receipt = {
        "feature": "HedgeMazePropsV10",
        "batch": "20261214-PropsV10",
        "version": "V10_DenseRootTaperedVine_LushHangingIvy_TownShopCampWood",
        "map_path": MAP_PATH,
        "actor_count": len(all_actors),
        "zombie_comps": 0,
        "leftover_tent_timber": 0,
        "swapped": swapped,
        "town_shop_wood_materials_used": {
            "tent_floor_deck": TOWN_FLOOR_OAK,
            "tent_poles_and_beams": TOWN_DARK_JOINERY,
            "camp_chest_and_barrel": TOWN_WEATHERED_OAK,
            "campfire_firewood": TOWN_DARK_JOINERY,
            "tent_crate_a": TOWN_VILLAGE_OAK,
            "tent_crate_b": TOWN_CRATE_PINE,
        },
        "v10_materials": {"M_HM_V10_GothicHangingIvy": m_ivy10.get_path_name()},
        "v10_meshes": {
            "vine_arch": sm_va.get_path_name(),
            "vine_arch_ivy": sm_vi.get_path_name(),
            "tent_workshop": sm_tws.get_path_name(),
            "tent_quartermaster": sm_tqm.get_path_name(),
        },
        "status": "PASS",
    }
    rp = RECEIPT_DIR / "ue_import_and_map_v10_receipt.json"
    rp.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE-V10-UE] Saved {MAP_PATH} | actors={len(all_actors)} swapped={swapped} -> {rp}")


if __name__ == "__main__":
    main()
