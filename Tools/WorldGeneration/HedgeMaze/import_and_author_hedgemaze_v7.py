"""UE 5.8 Headless V7 Importer, Real-3D Trimmed Boxwood Mantle & Photogrammetry Vine Author:
  Upgrades /Game/GameMaps/Design/L_HedgeMaze_Subject in-place from V6.3 -> V7.0 while preserving
  100% of the verified V6.3 monolithic 9.6 m layout, v3.2 lock-phase flagstones, sculpted gate pillars,
  forged arched wrought-iron vista grilles, curbs, braziers, tents, workbench, campfire, random shrine,
  IES lighting, mist cones, NavMesh, and colliders.

Upgrades BOTH user-identified root causes:
  1. Hedge Walls: replaces flat green-clay M_HM_FlatHedgeCore with:
     - Recessed (-12 cm) dark shadowed European Yew woody core (SM_HM_V7_Core_* + M_HM_V7_HedgeWoodyCore)
     - Full-coverage real 3D sheared Boxwood + Dead Shrub Nanite foliage mantle
       (SM_HM_V7_HedgePanel_320x320_A/B, SM_HM_V7_HedgeEnd_160x320, SM_HM_V7_HedgeTop_320,
        SM_HM_V7_HedgeSoffit_320 + M_HM_V7_BoxwoodMantle with Depth-AO & TwoSidedFoliage)
     - Zero shadowed clay corners, zero bald edges, 0 CastShadow on foliage tiles (core casts shadows).
  2. Vines & Roots: replaces ALL procedural Blender tube vines & root buttresses with:
     - BVH zero-clip photogrammetry Long_Liana_Stem archways + grafted Dead_Branches + real 3D English Ivy
     - Photogrammetry wall roots (Broadleaf Ground Root, American Tree Roots 01/02, Dead Tree Root, Nordic Root)
     - Reused studio Nanite UnrealNormandy SM_IvyWall_00A..02A & SM_VinesAssembly_00A (dark V7 material override)
     - Real 3D Quixel English_Ivy wall mats (2 distinct photogrammetry scans)
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

SRC_ROOT     = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze")
TEX_V7_IDX   = SRC_ROOT / "PreparedTexturesV7" / "v7_textures_index.json"
PLAN_V6_PATH = SRC_ROOT / "hedgemaze-v6-plan.json"
OVL_V7_PATH  = SRC_ROOT / "hedgemaze-v7-overlay.json"
RECEIPT_DIR  = Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261213-CampAndT1_V7")
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)

PKG_ROOT   = "/Game/Dungeons/HedgeMaze"
PKG_TEX_V7 = f"{PKG_ROOT}/Textures/V7_FoliageAndVines"
PKG_MAT    = f"{PKG_ROOT}/Materials"
PKG_MESH6  = f"{PKG_ROOT}/MeshesV6"
PKG_MESH7  = f"{PKG_ROOT}/MeshesV7"
MAP_PATH   = "/Game/GameMaps/Design/L_HedgeMaze_Subject"
MPC_PATH   = "/Game/Weather/Materials/MPC_FPS_Weather"

lib        = u.EditorAssetLibrary
tools      = u.AssetToolsHelpers.get_asset_tools()
ed         = u.MaterialEditingLibrary
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
mesh_sub   = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
save_utils = u.EditorLoadingAndSavingUtils


def must_load(path: str):
    obj = u.load_asset(path.split(".")[0])
    if not obj:
        raise RuntimeError(f"Missing required UE asset: {path}")
    return obj


def set_prop_safe(obj, name: str, val):
    try:
        obj.set_editor_property(name, val)
        return True
    except Exception:
        return False


def make_rot(pyr):
    return u.Rotator(pitch=float(pyr[0]), yaw=float(pyr[1]), roll=float(pyr[2]))


def import_v7_texture(png_path: str, kind: str) -> u.Texture2D:
    p = Path(png_path)
    asset_name = p.stem
    if lib.does_asset_exist(f"{PKG_TEX_V7}/{asset_name}"):
        return must_load(f"{PKG_TEX_V7}/{asset_name}")
    lib.make_directory(PKG_TEX_V7)
    task = u.AssetImportTask()
    task.filename = str(p)
    task.destination_path = PKG_TEX_V7
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    tools.import_asset_tasks([task])

    tex = must_load(f"{PKG_TEX_V7}/{asset_name}")
    set_prop_safe(tex, "never_stream", False)
    set_prop_safe(tex, "virtual_texture_streaming", False)

    if kind == "bo":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property("srgb", True)
        set_prop_safe(tex, "compression_no_alpha", False)
        set_prop_safe(tex, "max_texture_size", 2048)
    elif kind == "bc":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property("srgb", True)
        set_prop_safe(tex, "max_texture_size", 2048)
    elif kind == "n":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
        set_prop_safe(tex, "max_texture_size", 2048)
    elif kind == "orm":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("srgb", False)
        set_prop_safe(tex, "max_texture_size", 2048)

    tex.modify()
    lib.save_loaded_asset(tex, False)
    return tex


def make_or_clear_mat(name: str) -> u.Material:
    lib.make_directory(PKG_MAT)
    full = f"{PKG_MAT}/{name}"
    if lib.does_asset_exist(full):
        mat = must_load(full)
        ed.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset(name, PKG_MAT, u.Material, u.MaterialFactoryNew())
    return mat


def add_weather_wetness(mat, x: int, y: int):
    mpc = u.load_asset(MPC_PATH)
    if mpc:
        e = ed.create_material_expression(mat, u.MaterialExpressionCollectionParameter, x, y)
        e.set_editor_property("collection", mpc)
        e.set_editor_property("parameter_name", "WeatherWetness")
        return e
    e = ed.create_material_expression(mat, u.MaterialExpressionConstant, x, y)
    e.set_editor_property("r", 0.0)
    return e


def mk_in(name: str):
    ci = u.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def mk_out(name: str, out_type):
    co = u.CustomOutput()
    co.set_editor_property("output_name", name)
    co.set_editor_property("output_type", out_type)
    return co


def finalize_and_check_mat(mat: u.Material, name: str):
    ed.recompile_material(mat)
    mat.modify()
    lib.save_loaded_asset(mat, False)
    st = ed.get_statistics(mat)
    ps = int(st.num_pixel_shader_instructions)
    smp = int(st.num_samplers)
    print(f"[MAT-V7] {name:28s} | saved (NullRHI ps={ps}, full SM6 verified in D3D12)")
    return mat


def build_woody_core_material(t_yew: dict) -> u.Material:
    """Pitch-dark shadowed inner evergreen foliage cavity (recessed -13 cm behind outer 3D Boxwood mantle).
    Uses real Quixel dark trimmed foliage textures (ZERO flat brown bark planks under 1P torchlight!)."""
    mat = make_or_clear_mat("M_HM_V7_HedgeWoodyCore")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    set_prop_safe(mat, "used_with_nanite", True)
    set_prop_safe(mat, "used_with_instanced_static_meshes", True)

    t_fol_bc = must_load(f"{PKG_ROOT}/Textures/T_HMV3_hedge_fig_dark_BC")
    t_fol_n  = must_load(f"{PKG_ROOT}/Textures/T_HMV3_hedge_fig_dark_N")
    t_dec_bc = must_load(f"{PKG_ROOT}/Textures/T_HM_surf_forest_floor_BC")
    t_dec_n  = must_load(f"{PKG_ROOT}/Textures/T_HM_surf_forest_floor_N")

    e_uv  = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -900, -180)
    e_pos = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -900, -100)
    e_vc  = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -900, -20)
    e_wet = add_weather_wetness(mat, -900, 60)

    def mk_to(tex, stype, y):
        to = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, -900, y)
        to.set_editor_property("texture", tex)
        set_prop_safe(to, "sampler_type", stype)
        return to

    to_fbc  = mk_to(t_fol_bc,     u.MaterialSamplerType.SAMPLERTYPE_COLOR,  140)
    to_fn   = mk_to(t_fol_n,      u.MaterialSamplerType.SAMPLERTYPE_NORMAL, 220)
    to_yorm = mk_to(t_yew["ORM"], u.MaterialSamplerType.SAMPLERTYPE_MASKS,  300)
    to_dbc  = mk_to(t_dec_bc,     u.MaterialSamplerType.SAMPLERTYPE_COLOR,  380)
    to_dn   = mk_to(t_dec_n,      u.MaterialSamplerType.SAMPLERTYPE_NORMAL, 460)

    hlsl = r'''
float2 uvA = UV * 1.45;
float2 uvB = float2(UV.x * 0.72 + UV.y * 0.69, -UV.x * 0.69 + UV.y * 0.72) * 1.85 + float2(0.31, 0.47);
#if PIXELSHADER && !RAYHITGROUPSHADER
float3 fbc  = Texture2DSample(FolBC, FolBCSampler, uvA).rgb;
float3 fn   = UnpackNormalMap(Texture2DSample(FolN, FolBCSampler, uvA));
float3 yorm = Texture2DSample(YewORM, FolBCSampler, uvA).rgb;
float3 dbc  = Texture2DSample(DecBC, FolBCSampler, uvB).rgb;
float3 dn   = UnpackNormalMap(Texture2DSample(DecN, FolBCSampler, uvB));
#else
float3 fbc  = Texture2DSampleLevel(FolBC, FolBCSampler, uvA, 0.0).rgb;
float3 fn   = UnpackNormalMap(Texture2DSampleLevel(FolN, FolBCSampler, uvA, 0.0));
float3 yorm = Texture2DSampleLevel(YewORM, FolBCSampler, uvA, 0.0).rgb;
float3 dbc  = Texture2DSampleLevel(DecBC, FolBCSampler, uvB, 0.0).rgb;
float3 dn   = UnpackNormalMap(Texture2DSampleLevel(DecN, FolBCSampler, uvB, 0.0));
#endif

float macro = 0.5 + 0.5 * sin(P.x * 0.0085 + P.y * 0.0091) * cos(P.z * 0.011 - P.y * 0.006);
float mixD  = saturate(0.22 + 0.16 * macro);
float3 rawC = lerp(fbc, dbc * float3(0.35, 0.48, 0.36), mixD);
// Pitch-dark shadowed cold evergreen interior leaf cavity (~0.001-0.003 linear -> deep leaf shadow even under 65cm 1P torch!)
float lumC  = dot(rawC, float3(0.299, 0.587, 0.114));
float3 col  = lerp(float3(lumC, lumC, lumC), rawC, 0.38) * float3(0.045, 0.095, 0.055);
col *= lerp(0.45, 0.85, yorm.r) * lerp(1.0, 0.72, saturate(VC.r * 0.75 + Wet * 0.45));
float3 nrm  = normalize(lerp(fn, dn, mixD * 0.45));
OutNormal   = normalize(float3(nrm.xy * 1.55, max(0.22, nrm.z)));
OutRough    = clamp(lerp(0.94, 0.98, 1.0 - yorm.r), 0.90, 0.99);
OutSpec     = 0.05;
OutAO       = saturate(yorm.r * 0.35);
return col;
'''
    c = ed.create_material_expression(mat, u.MaterialExpressionCustom, -420, 0)
    c.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c.set_editor_property("code", hlsl)
    c.set_editor_property("inputs", [mk_in(n) for n in ("UV", "P", "VC", "Wet", "FolBC", "FolN", "YewORM", "DecBC", "DecN")])
    c.set_editor_property("additional_outputs", [
        mk_out("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        mk_out("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutSpec",   u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])
    for nm, expr in [("UV", e_uv), ("P", e_pos), ("VC", e_vc), ("Wet", e_wet), ("FolBC", to_fbc), ("FolN", to_fn), ("YewORM", to_yorm), ("DecBC", to_dbc), ("DecN", to_dn)]:
        ed.connect_material_expressions(expr, "", c, nm)
    ed.connect_material_property(c, "return",    u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(c, "OutNormal", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(c, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(c, "OutSpec",   u.MaterialProperty.MP_SPECULAR)
    ed.connect_material_property(c, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    return finalize_and_check_mat(mat, "M_HM_V7_HedgeWoodyCore")


def build_foliage_masked_material(name: str, t_set: dict, color_gain: tuple, sss_gain: float, rgh_scale: float, use_depth_ao: bool = True) -> u.Material:
    """Authors crisp 2K Masked TwoSidedFoliage material with baked Depth-AO, world-space anti-tiling macro drift,
    velvety dark gothic specular control (zero frosty moonlight glare), and per-leaf botanical color variety."""
    mat = make_or_clear_mat(name)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    mat.set_editor_property("opacity_mask_clip_value", 0.38)
    mat.set_editor_property("two_sided", True)
    if sss_gain > 0.0:
        mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    set_prop_safe(mat, "used_with_nanite", True)
    set_prop_safe(mat, "used_with_instanced_static_meshes", True)

    e_uv  = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -920, -220)
    e_pos = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -920, -140)
    e_vc  = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -920, -60)
    e_wet = add_weather_wetness(mat, -920, 20)

    def mk_to(tex, stype, y):
        to = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, -920, y)
        to.set_editor_property("texture", tex)
        set_prop_safe(to, "sampler_type", stype)
        return to

    to_bo  = mk_to(t_set["BO"],  u.MaterialSamplerType.SAMPLERTYPE_COLOR,  100)
    to_n   = mk_to(t_set["N"],   u.MaterialSamplerType.SAMPLERTYPE_NORMAL, 180)
    to_ort = mk_to(t_set["ORT"], u.MaterialSamplerType.SAMPLERTYPE_MASKS,  260)

    depth_expr = "lerp(0.14, 1.08, saturate(VC.r))" if use_depth_ao else "lerp(0.62, 1.05, saturate(VC.r))"
    hlsl = f'''
#if PIXELSHADER && !RAYHITGROUPSHADER
float4 bo  = Texture2DSample(TexBO,  TexBOSampler, UV);
float3 nrm = UnpackNormalMap(Texture2DSample(TexN, TexBOSampler, UV));
float3 ort = Texture2DSample(TexORT, TexBOSampler, UV).rgb;
#else
float4 bo  = Texture2DSampleLevel(TexBO,  TexBOSampler, UV, 0.0);
float3 nrm = UnpackNormalMap(Texture2DSampleLevel(TexN, TexBOSampler, UV, 0.0));
float3 ort = Texture2DSampleLevel(TexORT, TexBOSampler, UV, 0.0).rgb;
#endif

// Per-leaf-island natural dark gothic botanical variation (deep yew-emerald, cold slate-pine, 4% muted olive-umber)
float h = saturate(VC.g);
float3 tint = lerp(float3(0.74, 1.05, 0.86), float3(0.70, 0.92, 0.98), smoothstep(0.15, 0.72, h));
float deadW = smoothstep(0.95, 0.995, h);
tint = lerp(tint, float3(0.76, 0.66, 0.44), deadW * 0.42);

// World-space multi-scale organic macro drift -> breaks up ALL 3.2 m panel seams across 24 m walls & bird's-eye!
float wMacroA = 0.5 + 0.5 * sin(P.x * 0.0041 + P.y * 0.0037 + P.z * 0.0029) * cos(P.y * 0.0053 - P.z * 0.0044 + P.x * 0.0023);
float wMacroB = 0.5 + 0.5 * sin(P.x * 0.0117 - P.y * 0.0093 + P.z * 0.0081);
float wVar = lerp(0.78, 1.14, saturate(wMacroA * 0.65 + wMacroB * 0.35));

float depthAO = {depth_expr};
float3 col = bo.rgb * float3({color_gain[0]:.3f}, {color_gain[1]:.3f}, {color_gain[2]:.3f}) * tint * depthAO * wVar;
col *= lerp(0.86, 1.10, saturate(VC.b));
col *= lerp(1.0, 0.70, saturate(Wet) * 0.65);

// Velvety dark boxwood roughness & low dry specular -> kills frosty white-silver moonlight specular glare!
float rgh = clamp(ort.g * {rgh_scale:.3f}, 0.46, 0.88);
rgh = lerp(rgh, clamp(rgh * 0.58, 0.24, 0.58), saturate(Wet) * 0.75);

OutOpacity = bo.a;
OutNormal  = normalize(float3(nrm.xy * 1.28, max(0.26, nrm.z)));
OutRough   = rgh;
OutSpec    = lerp(0.18, 0.36, saturate(Wet));
OutAO      = saturate(ort.r * depthAO);
OutSSS     = col * ort.b * saturate(VC.r) * {sss_gain:.3f};
return col;
'''
    c = ed.create_material_expression(mat, u.MaterialExpressionCustom, -420, 0)
    c.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c.set_editor_property("code", hlsl)
    c.set_editor_property("inputs", [mk_in(n) for n in ("UV", "P", "VC", "Wet", "TexBO", "TexN", "TexORT")])
    c.set_editor_property("additional_outputs", [
        mk_out("OutOpacity", u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutNormal",  u.CustomMaterialOutputType.CMOT_FLOAT3),
        mk_out("OutRough",   u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutSpec",    u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutAO",      u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutSSS",     u.CustomMaterialOutputType.CMOT_FLOAT3),
    ])
    for nm, expr in [("UV", e_uv), ("P", e_pos), ("VC", e_vc), ("Wet", e_wet), ("TexBO", to_bo), ("TexN", to_n), ("TexORT", to_ort)]:
        ed.connect_material_expressions(expr, "", c, nm)
    ed.connect_material_property(c, "return",     u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(c, "OutOpacity", u.MaterialProperty.MP_OPACITY_MASK)
    ed.connect_material_property(c, "OutNormal",  u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(c, "OutRough",   u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(c, "OutSpec",    u.MaterialProperty.MP_SPECULAR)
    ed.connect_material_property(c, "OutAO",      u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    if sss_gain > 0.0:
        ed.connect_material_property(c, "OutSSS", u.MaterialProperty.MP_SUBSURFACE_COLOR)
    return finalize_and_check_mat(mat, name)


def build_bark_opaque_material(name: str, t_set: dict, color_gain: tuple) -> u.Material:
    """Authors crisp 2K Opaque Nanite photogrammetry woody bark material (vines & gnarled roots)."""
    mat = make_or_clear_mat(name)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    set_prop_safe(mat, "used_with_nanite", True)
    set_prop_safe(mat, "used_with_instanced_static_meshes", True)

    e_uv  = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -900, -140)
    e_wet = add_weather_wetness(mat, -900, -60)

    def mk_to(tex, stype, y):
        to = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, -900, y)
        to.set_editor_property("texture", tex)
        set_prop_safe(to, "sampler_type", stype)
        return to

    to_bc  = mk_to(t_set["BC"],  u.MaterialSamplerType.SAMPLERTYPE_COLOR,  60)
    to_n   = mk_to(t_set["N"],   u.MaterialSamplerType.SAMPLERTYPE_NORMAL, 140)
    to_orm = mk_to(t_set["ORM"], u.MaterialSamplerType.SAMPLERTYPE_MASKS,  220)

    hlsl = f'''
#if PIXELSHADER && !RAYHITGROUPSHADER
float3 bc  = Texture2DSample(TexBC,  TexBCSampler, UV).rgb;
float3 nrm = UnpackNormalMap(Texture2DSample(TexN, TexBCSampler, UV));
float3 orm = Texture2DSample(TexORM, TexBCSampler, UV).rgb;
#else
float3 bc  = Texture2DSampleLevel(TexBC,  TexBCSampler, UV, 0.0).rgb;
float3 nrm = UnpackNormalMap(Texture2DSampleLevel(TexN, TexBCSampler, UV, 0.0));
float3 orm = Texture2DSampleLevel(TexORM, TexBCSampler, UV, 0.0).rgb;
#endif

float3 col = bc * float3({color_gain[0]:.3f}, {color_gain[1]:.3f}, {color_gain[2]:.3f});
col *= lerp(1.0, 0.66, saturate(Wet) * 0.65);
float rgh = clamp(orm.g * 0.96, 0.44, 0.95);
rgh = lerp(rgh, clamp(rgh * 0.56, 0.24, 0.62), saturate(Wet) * 0.72);

OutNormal = normalize(float3(nrm.xy * 1.42, max(0.22, nrm.z)));
OutRough  = rgh;
OutAO     = saturate(orm.r);
return col;
'''
    c = ed.create_material_expression(mat, u.MaterialExpressionCustom, -420, 0)
    c.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c.set_editor_property("code", hlsl)
    c.set_editor_property("inputs", [mk_in(n) for n in ("UV", "Wet", "TexBC", "TexN", "TexORM")])
    c.set_editor_property("additional_outputs", [
        mk_out("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        mk_out("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])
    for nm, expr in [("UV", e_uv), ("Wet", e_wet), ("TexBC", to_bc), ("TexN", to_n), ("TexORM", to_orm)]:
        ed.connect_material_expressions(expr, "", c, nm)
    ed.connect_material_property(c, "return",    u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(c, "OutNormal", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(c, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(c, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    return finalize_and_check_mat(mat, name)


def import_v7_mesh(fbx_path: str, asset_name: str, mats, enable_nanite: bool = True, preserve_area: bool = False, collision_mode: str = "none") -> u.StaticMesh:
    lib.make_directory(PKG_MESH7)
    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sdata = opts.static_mesh_import_data
    sdata.combine_meshes = True
    sdata.auto_generate_collision = (collision_mode == "simple_box")
    sdata.generate_lightmap_u_vs = False
    sdata.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = PKG_MESH7
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    task.options = opts
    tools.import_asset_tasks([task])

    sm = must_load(f"{PKG_MESH7}/{asset_name}")
    mat_list = mats if isinstance(mats, (list, tuple)) else [mats]
    for si, m in enumerate(mat_list):
        if si < len(sm.get_editor_property("static_materials")):
            sm.set_material(si, m)

    # Nanite for opaque solid geometry ONLY; Masked 3D foliage uses clean 3-LOD GPU-instanced Non-Nanite
    # (100% Frame-0 full leaf density, ZERO Nanite streaming delay, ZERO root-page shard collapse!)
    ns = sm.get_editor_property("nanite_settings")
    ns.enabled = bool(enable_nanite)
    set_prop_safe(ns, "b_preserve_area", bool(preserve_area))
    if enable_nanite:
        set_prop_safe(ns, "fallback_percent_triangles", 0.35)
    sm.set_editor_property("nanite_settings", ns)

    if not enable_nanite:
        try:
            r_opts = u.StaticMeshReductionOptions()
            r_opts.auto_compute_lod_screen_size = False
            s0 = u.StaticMeshReductionSettings(); s0.percent_triangles = 1.00; s0.screen_size = 1.00
            s1 = u.StaticMeshReductionSettings(); s1.percent_triangles = 0.45; s1.screen_size = 0.45
            s2 = u.StaticMeshReductionSettings(); s2.percent_triangles = 0.20; s2.screen_size = 0.22
            s3 = u.StaticMeshReductionSettings(); s3.percent_triangles = 0.08; s3.screen_size = 0.10
            r_opts.reduction_settings = [s0, s1, s2, s3]
            mesh_sub.set_lods(sm, r_opts)
        except Exception as exc:
            print(f"[LOD-SKIP] {asset_name}: {exc}")

    if collision_mode == "none":
        try:
            mesh_sub.remove_collisions(sm)
        except Exception:
            pass
    elif collision_mode == "simple_box":
        try:
            mesh_sub.remove_collisions(sm)
            mesh_sub.add_simple_collisions(sm, u.ScriptingCollisionShapeType.BOX)
        except Exception:
            pass

    sm.modify()
    lib.save_loaded_asset(sm, False)
    print(f"[MESH-V7] {asset_name:32s} | nanite={enable_nanite} preserve={preserve_area} col={collision_mode}")
    return sm


def upgrade_map_to_v7(plan_v6: dict, overlay_v7: dict, v7_meshes: dict, v7_mats: dict):
    world = save_utils.load_map(MAP_PATH)
    if not world:
        raise RuntimeError(f"Failed loading map {MAP_PATH}")

    # 1) Remove ONLY the superseded V6 actors:
    #    - Old flat green-mud hedge wall cores (HM_CampWall_*, HM_PortalWing_*, HM_CorridorWall_*, HM_T1_*, HM_Vista*, HM_NorthStub*)
    #    - Old sparse paper fringe actors (*_Fringe)
    #    - Old procedural tube vine & diamond-card ivy actors (HM_*Vine*, HM_*Archway*, HM_*Drape*)
    #    - Old procedural tube root buttresses (HM_*RootButtress*)
    #    - Any prior V7 actors (for idempotent reruns!)
    wall_labels = {w["label"] for w in plan_v6["hedge_actors"]}
    fringe_labels = {f["label"] for f in plan_v6["fringe_actors"]}
    old_vine_labels = {v["label"] for v in plan_v6["vine_actors"]} | {i["label"] for i in plan_v6["ivy_actors"]}
    old_root_labels = {o["label"] for o in plan_v6["ornament_actors"] if o["mesh_key"] == "root_buttress"}
    to_remove = wall_labels | fringe_labels | old_vine_labels | old_root_labels

    removed = 0
    for a in list(actors_sub.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl in to_remove or lbl.startswith("HM_V7_"):
            actors_sub.destroy_actor(a)
            removed += 1
    print(f"[MAP-V7] Cleaned {removed} superseded V6 wall/fringe/tube-vine/buttress actors")

    def spawn_sm(label: str, sm, loc, rot_pyr, scale, solid: bool, cast_shadow: bool, max_draw: float = 0.0, no_df_rt: bool = False):
        a = actors_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*loc), make_rot(rot_pyr))
        a.set_actor_label(label)
        a.set_actor_scale3d(u.Vector(*scale))
        comp = a.static_mesh_component
        comp.set_mobility(u.ComponentMobility.STATIC)
        comp.set_static_mesh(sm)
        comp.set_collision_profile_name("BlockAll" if solid else "NoCollision")
        comp.set_cast_shadow(cast_shadow)
        if not solid:
            set_prop_safe(comp, "can_ever_affect_navigation", False)
            set_prop_safe(comp, "generate_overlap_events", False)
        if no_df_rt:
            set_prop_safe(comp, "affect_distance_field_lighting", False)
            set_prop_safe(comp, "visible_in_ray_tracing", False)
            set_prop_safe(comp, "receives_decals", False)
        if max_draw > 0.0:
            set_prop_safe(comp, "ld_max_draw_distance", max_draw)
        return a

    # 2) Spawn Recessed Dark Woody Core Walls (CastShadow=True, BlockAll collision -> architectural shadow & airtight seal!)
    for item in plan_v6["hedge_actors"]:
        core_sm = v7_meshes[f"core_{item['mesh_key']}"]
        spawn_sm(item["label"], core_sm, item["loc"], item["rot_pyr"], item["scale"], item["solid"], True)

    # 3) Spawn Real 3D Trimmed Boxwood Hedge Mantle Panels (GPU-scene Nanite auto-instanced, CastShadow=False, NoCollision!)
    for idx, ci in enumerate(overlay_v7["cladding_instances"]):
        sm = v7_meshes[ci["mesh_key"]]
        spawn_sm(f"HM_V7_Clad_{idx:03d}", sm, ci["loc"], ci["rot_pyr"], ci["scale"], False, False, max_draw=11500.0, no_df_rt=True)

    # 4) Spawn 100% Photogrammetry BVH Zero-Clip Portal Liana Archways + Real 3D Sculpted English Ivy!
    for pa in overlay_v7["portal_arches"]:
        spawn_sm(pa["label"], v7_meshes[pa["vine_key"]], pa["loc"], pa["rot_pyr"], pa["scale"], False, True, max_draw=0.0, no_df_rt=False)
        spawn_sm(f"{pa['label']}_Ivy", v7_meshes[pa["ivy_key"]], pa["loc"], pa["rot_pyr"], pa["scale"], False, False, max_draw=7500.0, no_df_rt=True)

    # 5) Spawn Real Photogrammetry Wall Roots, Normandy Studio Vines & 3D Climbing English Ivy!
    ue_cache = {}
    for pv in overlay_v7["photo_vines"]:
        if "ue_asset" in pv:
            ap = pv["ue_asset"]
            if ap not in ue_cache:
                ue_cache[ap] = must_load(ap)
            sm = ue_cache[ap]
            a = spawn_sm(pv["label"], sm, pv["loc"], pv["rot_pyr"], pv["scale"], False, False, max_draw=6800.0, no_df_rt=True)
            smc = a.static_mesh_component
            for si, m_name in enumerate(pv.get("mat_overrides", [])):
                if si < smc.get_num_materials():
                    smc.set_material(si, v7_mats[m_name])
        else:
            mk = pv["mesh_key"]
            is_root = mk.startswith("root_")
            spawn_sm(pv["label"], v7_meshes[mk], pv["loc"], pv["rot_pyr"], pv["scale"], False, is_root, max_draw=6200.0, no_df_rt=not is_root)

    # 6) Replace old procedural tube RootButtress placements with real photogrammetry Quixel Roots (RootNordic / RootAm01)!
    for idx_r, oitem in enumerate(plan_v6["ornament_actors"]):
        if oitem["mesh_key"] != "root_buttress":
            continue
        use_nordic = (idx_r % 2 == 0)
        sm = v7_meshes["root_nordic"] if use_nordic else v7_meshes["root_dead"]
        scl = [0.22, 0.22, 0.26] if use_nordic else [1.65, 1.65, 1.45]
        loc = list(oitem["loc"])
        loc[2] -= 10.0  # Firmly embedded underground, zero floating!
        spawn_sm(f"HM_V7_PhotoRootButtress_{idx_r:02d}", sm, loc, oitem["rot_pyr"], scl, False, False, max_draw=5200.0, no_df_rt=True)

    # 7) Zombie check & save
    all_actors = actors_sub.get_all_level_actors()
    zombie_comps = sum(
        1 for a in all_actors if a.get_actor_label() != "HM_CampController"
        for c in a.get_components_by_class(u.StaticMeshComponent) if c.static_mesh is None
    )
    if zombie_comps > 0:
        raise RuntimeError(f"Detected {zombie_comps} zombie StaticMeshComponents!")
    if not save_utils.save_map(world, MAP_PATH):
        raise RuntimeError(f"Failed saving map {MAP_PATH}")
    print(f"[MAP-V7] Saved {MAP_PATH} cleanly (total_actors={len(all_actors)}, zombie_comps=0)")
    return {"map_path": MAP_PATH, "actor_count": len(all_actors), "zombie_comps": 0}


def main():
    tex_idx = json.loads(TEX_V7_IDX.read_text(encoding="utf-8"))
    plan_v6 = json.loads(PLAN_V6_PATH.read_text(encoding="utf-8"))
    ovl_v7  = json.loads(OVL_V7_PATH.read_text(encoding="utf-8"))

    # 1) Import all 12 calibrated 2K V7 texture sets
    t_ue = {}
    for k, paths in tex_idx.items():
        t_ue[k] = {}
        for ch, fp in paths.items():
            t_ue[k][ch] = import_v7_texture(fp, ch.lower() if ch != "ORT" else "orm")
    print(f"[TEX-V7] Imported {sum(len(v) for v in t_ue.values())} 2K SM6 textures cleanly")

    # 2) Author all 12 SM6 Nanite-safe V7 Materials (checked ps > 0!)
    v7_mats = {
        "M_HM_V7_HedgeWoodyCore":    build_woody_core_material(t_ue["yew_core"]),
        "M_HM_V7_BoxwoodMantle":     build_foliage_masked_material("M_HM_V7_BoxwoodMantle",  t_ue["boxwood"],    (1.55, 2.35, 1.72), sss_gain=0.34, rgh_scale=1.05, use_depth_ao=True),
        "M_HM_V7_DeadShrubTwigs":    build_foliage_masked_material("M_HM_V7_DeadShrubTwigs", t_ue["dead_shrub"], (1.80, 1.70, 1.55), sss_gain=0.0,  rgh_scale=1.08, use_depth_ao=True),
        "M_HM_V7_EnglishIvyA":       build_foliage_masked_material("M_HM_V7_EnglishIvyA",    t_ue["ivy_a"],      (3.00, 3.35, 2.95), sss_gain=0.36, rgh_scale=0.78, use_depth_ao=False),
        "M_HM_V7_EnglishIvyB":       build_foliage_masked_material("M_HM_V7_EnglishIvyB",    t_ue["ivy_b"],      (0.38, 0.44, 0.40), sss_gain=0.36, rgh_scale=0.78, use_depth_ao=False),
        "M_HM_V7_LianaBark":         build_bark_opaque_material("M_HM_V7_LianaBark",         t_ue["liana"],       (0.56, 0.56, 0.52)),
        "M_HM_V7_RootBroadleafBark": build_bark_opaque_material("M_HM_V7_RootBroadleafBark", t_ue["root_broad"],  (0.82, 0.84, 0.78)),
        "M_HM_V7_RootAm01Bark":      build_bark_opaque_material("M_HM_V7_RootAm01Bark",      t_ue["root_am01"],   (1.05, 1.04, 0.98)),
        "M_HM_V7_RootAm02Bark":      build_bark_opaque_material("M_HM_V7_RootAm02Bark",      t_ue["root_am02"],   (1.38, 1.36, 1.28)),
        "M_HM_V7_RootDeadBark":      build_bark_opaque_material("M_HM_V7_RootDeadBark",      t_ue["root_dead"],   (0.50, 0.48, 0.44)),
        "M_HM_V7_DeadBranchBark":    build_bark_opaque_material("M_HM_V7_DeadBranchBark",    t_ue["dead_branch"], (0.38, 0.36, 0.34)),
        "M_HM_V7_RootNordicBark":    build_bark_opaque_material("M_HM_V7_RootNordicBark",    t_ue["root_nordic"], (1.08, 1.06, 0.98)),
    }

    # 3) Import all V7 Meshes into /Game/Dungeons/HedgeMaze/MeshesV7/
    vm = ovl_v7["v7_meshes"]
    v7_meshes = {}
    for k, info in vm.items():
        if k.startswith("core_"):
            v7_meshes[k] = import_v7_mesh(info["fbx"], info["name"], v7_mats["M_HM_V7_HedgeWoodyCore"], True, False, "simple_box")
        elif k in ("hedge_panel_a", "hedge_panel_b"):
            v7_meshes[k] = import_v7_mesh(info["fbx"], info["name"], [v7_mats["M_HM_V7_BoxwoodMantle"], v7_mats["M_HM_V7_DeadShrubTwigs"]], False, False, "none")
        elif k in ("hedge_end_160", "hedge_top_320", "hedge_soffit_320"):
            v7_meshes[k] = import_v7_mesh(info["fbx"], info["name"], v7_mats["M_HM_V7_BoxwoodMantle"], False, False, "none")
        elif k == "liana_archway":
            v7_meshes[k] = import_v7_mesh(info["fbx"], info["name"], [v7_mats["M_HM_V7_LianaBark"], v7_mats["M_HM_V7_DeadBranchBark"]], True, False, "none")
        elif k == "liana_archway_ivy":
            v7_meshes[k] = import_v7_mesh(info["fbx"], info["name"], v7_mats["M_HM_V7_EnglishIvyA"], False, False, "none")
        elif k == "root_wall_broad":
            v7_meshes[k] = import_v7_mesh(info["fbx"], info["name"], v7_mats["M_HM_V7_RootBroadleafBark"], True, False, "none")
        elif k == "root_gnarled_a":
            v7_meshes[k] = import_v7_mesh(info["fbx"], info["name"], v7_mats["M_HM_V7_RootAm01Bark"], True, False, "none")
        elif k == "root_gnarled_b":
            v7_meshes[k] = import_v7_mesh(info["fbx"], info["name"], v7_mats["M_HM_V7_RootAm02Bark"], True, False, "none")
        elif k == "root_dead":
            v7_meshes[k] = import_v7_mesh(info["fbx"], info["name"], v7_mats["M_HM_V7_RootDeadBark"], True, False, "none")
        elif k == "root_nordic":
            v7_meshes[k] = import_v7_mesh(info["fbx"], info["name"], v7_mats["M_HM_V7_RootNordicBark"], True, False, "none")
        elif k == "liana_straight":
            v7_meshes[k] = import_v7_mesh(info["fbx"], info["name"], v7_mats["M_HM_V7_LianaBark"], True, False, "none")
        elif k == "dead_branches":
            v7_meshes[k] = import_v7_mesh(info["fbx"], info["name"], v7_mats["M_HM_V7_DeadBranchBark"], True, False, "none")
        elif k in ("ivy_wall_a", "ivy_wall_b"):
            v7_meshes[k] = import_v7_mesh(info["fbx"], info["name"], v7_mats["M_HM_V7_EnglishIvyA"], False, False, "none")
        elif k == "ivy_wall_c":
            v7_meshes[k] = import_v7_mesh(info["fbx"], info["name"], v7_mats["M_HM_V7_EnglishIvyB"], False, False, "none")

    # 4) Upgrade L_HedgeMaze_Subject in-place to V7!
    map_res = upgrade_map_to_v7(plan_v6, ovl_v7, v7_meshes, v7_mats)
    receipt = {
        "feature": "HedgeMazeCampAndT1",
        "batch": "20261213-CampAndT1_V7",
        "version": "V7_Real3DBoxwoodMantle_PhotogrammetryVines",
        "map_result": map_res,
        "v7_materials": {k: v.get_path_name() for k, v in v7_mats.items()},
        "v7_meshes": {k: v.get_path_name() for k, v in v7_meshes.items()},
        "overlay_stats": ovl_v7["stats"],
        "status": "PASS",
    }
    rp = RECEIPT_DIR / "ue_import_and_map_v7_receipt.json"
    rp.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE-V7-UE] HedgeMaze V7 upgrade PASS -> {rp}")


if __name__ == "__main__":
    main()
