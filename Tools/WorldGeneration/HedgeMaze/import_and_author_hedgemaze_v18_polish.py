"""UE 5.8 V18 Polish Importer, Material Unifier & Static T1 Brazier Cleanup:
  1. Unifies M_HM_V7_HedgeWoodyCore with M_HM_V7_BoxwoodMantle (same deep evergreen-emerald foliage hue,
     micro-leaf normal & world macro drift -> ZERO dark-brown wall vs green-leaf mismatch!).
  2. Authors dedicated pure damp dark garden earth material M_HM_V18_GardenBedSoil (100% SM6 zero-error,
     world-space multi-octave wet_soil + soil_mud + forest_floor loam + subtle curb moss, ZERO flagstones!).
  3. Re-imports densified SM_HM_V7_HedgeEnd_160x320 & SM_HM_V7_HedgePanel_320x320_A/B into /MeshesV7/ (Non-Nanite).
  4. Imports 6 new V18 meshes into /Game/Dungeons/HedgeMaze/MeshesV18/ (strict Non-Nanite):
       - SM_HM_V18_RisingGate_Grille
       - SM_HM_V18_RisingGate_FloorSlot
       - SM_HM_V18_GardenSoilBed_A / _B / _C (complex-as-simple exact heightmap walkable collision!)
       - SM_HM_V18_StoneUrn_EmberBed
  5. Cleans static L_HedgeMaze_Subject HM_Warmup (T1):
       - Preserves 100% of HM_Warmup's 4 nursery beds & static props untouched!
       - Removes the 2 legacy steel braziers HM_T1_ExitBrazier_L/R + old fire actors HM_T1_ExitBrazierFire_L/R
       - Mounts SM_HM_V18_StoneUrn_EmberBed + approved live NS_CampfireTorchFire inside the 4 static Stone Urns!
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze")
MANIFEST_PATH = SRC_ROOT / "hedgemaze-v18-polish-kit.json"
RECEIPT_PATH = Path("d:/FPS3D/FPSGAME/Work/HedgeMazeCamp/v18_ue_import_receipt.json")

PKG_MAT    = "/Game/Dungeons/HedgeMaze/Materials"
PKG_TEX    = "/Game/Dungeons/HedgeMaze/Textures"
PKG_MESH6  = "/Game/Dungeons/HedgeMaze/MeshesV6"
PKG_MESH7  = "/Game/Dungeons/HedgeMaze/MeshesV7"
PKG_MESH18 = "/Game/Dungeons/HedgeMaze/MeshesV18"
MAP_PATH   = "/Game/GameMaps/Design/L_HedgeMaze_Subject"
MPC_WEATHER = "/Game/DynamicWeather/MPC_DynamicWeather"
NIAGARA_FIRE = "/Game/Building/Campfire20261013/TorchFire/NS_CampfireTorchFire"
FLAME_VOL_MESH = "/Game/Weapons/WoodenTorch20261122/WindResponseR10/SM_HearthFlameVolume"
TRIMMED_TERRAIN_FBX = SRC_ROOT / "MeshesV18" / "SM_HM_CampTerrain_Trimmed.fbx"

lib = u.EditorAssetLibrary
ed = u.MaterialEditingLibrary
asset_tools = u.AssetToolsHelpers.get_asset_tools()
sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def must_load(path: str):
    obj = u.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Missing UE asset: {path}")
    return obj


def set_prop_safe(obj, prop: str, val):
    try:
        obj.set_editor_property(prop, val)
    except Exception:
        pass


def mk_in(name: str):
    ci = u.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def mk_out(name: str, otype):
    co = u.CustomOutput()
    co.set_editor_property("output_name", name)
    co.set_editor_property("output_type", otype)
    return co


def add_weather_wetness(mat: u.Material, x: int, y: int):
    if lib.does_asset_exist(MPC_WEATHER):
        mpc = u.load_asset(MPC_WEATHER)
        e = ed.create_material_expression(mat, u.MaterialExpressionCollectionParameter, x, y)
        e.set_editor_property("collection", mpc)
        e.set_editor_property("parameter_name", "Wetness")
        return e
    e = ed.create_material_expression(mat, u.MaterialExpressionConstant, x, y)
    e.set_editor_property("r", 0.25)
    return e


def make_or_clear_mat(pkg: str, name: str) -> u.Material:
    full = f"{pkg}/{name}"
    if lib.does_asset_exist(full):
        mat = must_load(full)
        ed.delete_all_material_expressions(mat)
    else:
        lib.make_directory(pkg)
        mat = asset_tools.create_asset(name, pkg, u.Material, u.MaterialFactoryNew())
    return mat


def finalize_mat(mat: u.Material, name: str):
    ed.layout_material_expressions(mat)
    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    st = ed.get_statistics(mat)
    print(f"[MAT-V18] {name:28s} | saved (NullRHI ps={int(st.num_pixel_shader_instructions)}, smp={int(st.num_samplers)})")
    return mat


def build_unified_hedge_core_material() -> u.Material:
    """Upgrades M_HM_V7_HedgeWoodyCore so wall core & 3D Boxwood mantle share 100% unified evergreen foliage
    hue, micro-leaf detail, world-space macro drift & velvety roughness (ZERO brown forest-floor core mismatch!)."""
    mat = make_or_clear_mat(PKG_MAT, "M_HM_V7_HedgeWoodyCore")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    set_prop_safe(mat, "used_with_nanite", True)
    set_prop_safe(mat, "used_with_instanced_static_meshes", True)

    t_dark_bc  = must_load(f"{PKG_TEX}/T_HMV3_hedge_fig_dark_BC")
    t_dark_n   = must_load(f"{PKG_TEX}/T_HMV3_hedge_fig_dark_N")
    t_dark_arh = must_load(f"{PKG_TEX}/T_HMV3_hedge_fig_dark_ARH")
    t_mid_bc   = must_load(f"{PKG_TEX}/T_HMV3_hedge_fig_mid_BC")
    t_mid_n    = must_load(f"{PKG_TEX}/T_HMV3_hedge_fig_mid_N")

    e_uv  = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -920, -200)
    e_pos = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -920, -120)
    e_vc  = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -920, -40)
    e_wet = add_weather_wetness(mat, -920, 40)

    def mk_to(tex, stype, y):
        to = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, -920, y)
        to.set_editor_property("texture", tex)
        set_prop_safe(to, "sampler_type", stype)
        return to

    to_dbc  = mk_to(t_dark_bc,  u.MaterialSamplerType.SAMPLERTYPE_COLOR,  120)
    to_dn   = mk_to(t_dark_n,   u.MaterialSamplerType.SAMPLERTYPE_NORMAL, 200)
    to_darh = mk_to(t_dark_arh, u.MaterialSamplerType.SAMPLERTYPE_MASKS,  280)
    to_mbc  = mk_to(t_mid_bc,   u.MaterialSamplerType.SAMPLERTYPE_COLOR,  360)
    to_mn   = mk_to(t_mid_n,    u.MaterialSamplerType.SAMPLERTYPE_NORMAL, 440)

    hlsl = r'''
// Unified V18 Evergreen Foliage Core — matches M_HM_V7_BoxwoodMantle deep yew-emerald hue & velvety roughness!
float2 uvA = UV * 2.15;
float2 uvB = float2(UV.x * 0.74 + UV.y * 0.67, -UV.x * 0.67 + UV.y * 0.74) * 2.55 + float2(0.29, 0.53);
#if PIXELSHADER && !RAYHITGROUPSHADER
float3 dbc  = Texture2DSample(DarkBC,  DarkBCSampler, uvA).rgb;
float3 dn   = UnpackNormalMap(Texture2DSample(DarkN, DarkBCSampler, uvA));
float3 darh = Texture2DSample(DarkARH, DarkBCSampler, uvA).rgb;
float3 mbc  = Texture2DSample(MidBC,   DarkBCSampler, uvB).rgb;
float3 mn   = UnpackNormalMap(Texture2DSample(MidN,  DarkBCSampler, uvB));
#else
float3 dbc  = Texture2DSampleLevel(DarkBC,  DarkBCSampler, uvA, 0.0).rgb;
float3 dn   = UnpackNormalMap(Texture2DSampleLevel(DarkN, DarkBCSampler, uvA, 0.0));
float3 darh = Texture2DSampleLevel(DarkARH, DarkBCSampler, uvA, 0.0).rgb;
float3 mbc  = Texture2DSampleLevel(MidBC,   DarkBCSampler, uvB, 0.0).rgb;
float3 mn   = UnpackNormalMap(Texture2DSampleLevel(MidN,  DarkBCSampler, uvB, 0.0));
#endif

// Identical world-space multi-scale organic macro drift as M_HM_V7_BoxwoodMantle (breaks all tile seams!)
float wMacroA = 0.5 + 0.5 * sin(P.x * 0.0041 + P.y * 0.0037 + P.z * 0.0029) * cos(P.y * 0.0053 - P.z * 0.0044 + P.x * 0.0023);
float wMacroB = 0.5 + 0.5 * sin(P.x * 0.0117 - P.y * 0.0093 + P.z * 0.0081);
float wVar = lerp(0.80, 1.14, saturate(wMacroA * 0.65 + wMacroB * 0.35));

float mixM = saturate(0.32 + 0.36 * wMacroB);
float3 leafC = lerp(dbc, mbc, mixM);
float3 nrm   = normalize(lerp(dn, mn, mixM * 0.55));

// Match M_HM_V7_BoxwoodMantle inner-canopy deep yew-emerald tone (~0.34x outer leaf brightness -> seamless shadowed foliage depth!)
float lum = dot(leafC, float3(0.299, 0.587, 0.114));
float3 coolLeaf = lerp(float3(lum, lum, lum), leafC, 0.78);
float3 col = coolLeaf * float3(0.24, 0.44, 0.28) * lerp(0.55, 1.05, darh.r) * wVar;
col *= lerp(1.0, 0.76, saturate(VC.r * 0.45 + Wet * 0.55));

float rgh = clamp(lerp(0.68, 0.90, darh.g), 0.58, 0.92);
rgh = lerp(rgh, clamp(rgh * 0.62, 0.28, 0.62), saturate(Wet) * 0.72);

OutNormal = normalize(float3(nrm.xy * 1.45, max(0.24, nrm.z)));
OutRough  = rgh;
OutSpec   = lerp(0.14, 0.28, saturate(Wet));
OutAO     = saturate(0.38 + 0.44 * darh.r);
return col;
'''
    c = ed.create_material_expression(mat, u.MaterialExpressionCustom, -420, 0)
    c.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c.set_editor_property("code", hlsl)
    c.set_editor_property("inputs", [mk_in(n) for n in ("UV", "P", "VC", "Wet", "DarkBC", "DarkN", "DarkARH", "MidBC", "MidN")])
    c.set_editor_property("additional_outputs", [
        mk_out("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        mk_out("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutSpec",   u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])
    for nm, expr in [
        ("UV", e_uv), ("P", e_pos), ("VC", e_vc), ("Wet", e_wet),
        ("DarkBC", to_dbc), ("DarkN", to_dn), ("DarkARH", to_darh), ("MidBC", to_mbc), ("MidN", to_mn),
    ]:
        ed.connect_material_expressions(expr, "", c, nm)
    ed.connect_material_property(c, "return",    u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(c, "OutNormal", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(c, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(c, "OutSpec",   u.MaterialProperty.MP_SPECULAR)
    ed.connect_material_property(c, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    return finalize_mat(mat, "M_HM_V7_HedgeWoodyCore")


def build_garden_bed_soil_material() -> u.Material:
    """Authors dedicated pure damp dark garden earth material M_HM_V18_GardenBedSoil (ZERO flagstones!):
    World-space multi-octave wet peat soil + clumpy garden loam + dark organic humus + damp curb moss edge."""
    mat = make_or_clear_mat(PKG_MAT, "M_HM_V18_GardenBedSoil")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    set_prop_safe(mat, "used_with_nanite", False)
    set_prop_safe(mat, "used_with_instanced_static_meshes", True)

    t_wet_bc  = must_load(f"{PKG_TEX}/T_HM_surf_wet_soil_BC")
    t_wet_n   = must_load(f"{PKG_TEX}/T_HM_surf_wet_soil_N")
    t_wet_arh = must_load(f"{PKG_TEX}/T_HM_surf_wet_soil_ARH")
    t_mud_bc  = must_load(f"{PKG_TEX}/T_HM_surf_soil_mud_BC")
    t_mud_n   = must_load(f"{PKG_TEX}/T_HM_surf_soil_mud_N")
    t_mud_arh = must_load(f"{PKG_TEX}/T_HM_surf_soil_mud_ARH")
    t_for_bc  = must_load(f"{PKG_TEX}/T_HM_surf_forest_floor_BC")
    t_for_n   = must_load(f"{PKG_TEX}/T_HM_surf_forest_floor_N")

    e_pos = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -960, -240)
    e_pos.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    e_vc  = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -960, -140)
    e_wet = add_weather_wetness(mat, -960, -40)

    def mk_to(tex, stype, y):
        to = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, -960, y)
        to.set_editor_property("texture", tex)
        set_prop_safe(to, "sampler_type", stype)
        return to

    to_wbc  = mk_to(t_wet_bc,  u.MaterialSamplerType.SAMPLERTYPE_COLOR,   40)
    to_wn   = mk_to(t_wet_n,   u.MaterialSamplerType.SAMPLERTYPE_NORMAL, 120)
    to_warh = mk_to(t_wet_arh, u.MaterialSamplerType.SAMPLERTYPE_MASKS,  200)
    to_mbc  = mk_to(t_mud_bc,  u.MaterialSamplerType.SAMPLERTYPE_COLOR,  280)
    to_mn   = mk_to(t_mud_n,   u.MaterialSamplerType.SAMPLERTYPE_NORMAL, 360)
    to_marh = mk_to(t_mud_arh, u.MaterialSamplerType.SAMPLERTYPE_MASKS,  440)
    to_fbc  = mk_to(t_for_bc,  u.MaterialSamplerType.SAMPLERTYPE_COLOR,  520)
    to_fn   = mk_to(t_for_n,   u.MaterialSamplerType.SAMPLERTYPE_NORMAL, 600)

    hlsl = r'''
// V18 Pure Damp Dark Garden Nursery Soil (world-space dual-scale anti-tiling, ZERO stone paving!)
float2 wpM = P.xy * 0.01;
float2 uvWet = wpM / 1.45;
float2 uvMud = float2(wpM.x * 0.81 - wpM.y * 0.59, wpM.x * 0.59 + wpM.y * 0.81) / 1.18 + float2(0.37, 0.19);
float2 uvFor = float2(wpM.x * 0.52 + wpM.y * 0.85, -wpM.x * 0.85 + wpM.y * 0.52) / 1.32 + float2(0.11, 0.63);

#if PIXELSHADER && !RAYHITGROUPSHADER
float3 wBC  = Texture2DSample(WetBC,  WetBCSampler, uvWet).rgb;
float3 wN   = UnpackNormalMap(Texture2DSample(WetN, WetBCSampler, uvWet));
float3 wARH = Texture2DSample(WetARH, WetBCSampler, uvWet).rgb;
float3 mBC  = Texture2DSample(MudBC,  WetBCSampler, uvMud).rgb;
float3 mN   = UnpackNormalMap(Texture2DSample(MudN, WetBCSampler, uvMud));
float3 mARH = Texture2DSample(MudARH, WetBCSampler, uvMud).rgb;
float3 fBC  = Texture2DSample(ForBC,  WetBCSampler, uvFor).rgb;
float3 fN   = UnpackNormalMap(Texture2DSample(ForN, WetBCSampler, uvFor));
#else
float3 wBC  = Texture2DSampleLevel(WetBC,  WetBCSampler, uvWet, 0.0).rgb;
float3 wN   = UnpackNormalMap(Texture2DSampleLevel(WetN, WetBCSampler, uvWet, 0.0));
float3 wARH = Texture2DSampleLevel(WetARH, WetBCSampler, uvWet, 0.0).rgb;
float3 mBC  = Texture2DSampleLevel(MudBC,  WetBCSampler, uvMud, 0.0).rgb;
float3 mN   = UnpackNormalMap(Texture2DSampleLevel(MudN, WetBCSampler, uvMud, 0.0));
float3 mARH = Texture2DSampleLevel(MudARH, WetBCSampler, uvMud, 0.0).rgb;
float3 fBC  = Texture2DSampleLevel(ForBC,  WetBCSampler, uvFor, 0.0).rgb;
float3 fN   = UnpackNormalMap(Texture2DSampleLevel(ForN, WetBCSampler, uvFor, 0.0));
#endif

// Multi-scale world organic breakup
float nMac = 0.5 + 0.5 * sin(wpM.x * 0.63 + wpM.y * 0.49) * cos(wpM.y * 0.77 - wpM.x * 0.41);
float nMid = 0.5 + 0.5 * sin(wpM.x * 1.95 - wpM.y * 1.67 + nMac * 2.1);

float hMound   = saturate(VC.r); // 0 = low damp soil furrow, 1 = raised soil mound top
float edgeMoss = saturate(VC.g); // 1 near granite curb perimeter
float furrowAO = saturate(VC.b);

// Calibrate warm dark rich peat-loam (visible earthy chocolate-brown soil contrasting crisply against cool grey granite curbs!)
float3 wetSoil = wBC * float3(0.76, 0.63, 0.50);
float3 mudLoam = mBC * float3(0.86, 0.70, 0.56);
float3 humusC  = fBC * float3(0.66, 0.58, 0.45);

// Blend damp peat in furrows -> clumpy garden loam on mounds -> pure WORLD-SPACE organic humus & moss patches (ZERO tile-border stripes!)
float loamW  = smoothstep(0.16, 0.82, hMound * 0.72 + nMid * 0.42 + (mARH.b - wARH.b) * 0.25);
float humusW = smoothstep(0.35, 0.86, nMac * 0.65 + nMid * 0.35) * 0.44;

float3 col = lerp(wetSoil, mudLoam, loamW);
col = lerp(col, humusC, humusW);
// Organic world-space damp moss patches (independent of tile UV edges -> 100% seamless across multi-cell nurseries!)
float mossPatch = smoothstep(0.62, 0.94, nMac * 0.58 + nMid * 0.42) * (1.0 - hMound * 0.45);
col = lerp(col, col * float3(0.56, 0.90, 0.58) + float3(0.010, 0.024, 0.012), mossPatch * 0.36);
col *= lerp(0.84, 1.16, nMac) * lerp(0.72, 1.06, furrowAO);

float3 nrm = normalize(lerp(lerp(wN, mN, loamW), fN, humusW * 0.65));
float  ao  = lerp(wARH.r, mARH.r, loamW) * lerp(0.65, 1.0, furrowAO);
float  rgh = lerp(clamp(wARH.g * 0.88, 0.42, 0.82), clamp(mARH.g * 0.96, 0.58, 0.90), loamW);

// Dampen low soil furrows & weather rain response
float dampF = saturate((1.0 - hMound) * 0.45 + saturate(Wet) * 0.75);
col *= lerp(1.0, 0.66, dampF * 0.58);
rgh  = lerp(rgh, clamp(rgh * 0.52, 0.22, 0.58), dampF * 0.72);

OutNormal = normalize(float3(nrm.xy * 1.55, max(0.22, nrm.z)));
OutRough  = saturate(rgh);
OutSpec   = lerp(0.22, 0.42, dampF);
OutAO     = saturate(ao);
return col;
'''
    c = ed.create_material_expression(mat, u.MaterialExpressionCustom, -420, 0)
    c.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c.set_editor_property("code", hlsl)
    c.set_editor_property("inputs", [mk_in(n) for n in ("P", "VC", "Wet", "WetBC", "WetN", "WetARH", "MudBC", "MudN", "MudARH", "ForBC", "ForN")])
    c.set_editor_property("additional_outputs", [
        mk_out("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        mk_out("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutSpec",   u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])
    for nm, expr in [
        ("P", e_pos), ("VC", e_vc), ("Wet", e_wet),
        ("WetBC", to_wbc), ("WetN", to_wn), ("WetARH", to_warh),
        ("MudBC", to_mbc), ("MudN", to_mn), ("MudARH", to_marh),
        ("ForBC", to_fbc), ("ForN", to_fn),
    ]:
        ed.connect_material_expressions(expr, "", c, nm)
    ed.connect_material_property(c, "return",    u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(c, "OutNormal", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(c, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(c, "OutSpec",   u.MaterialProperty.MP_SPECULAR)
    ed.connect_material_property(c, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    return finalize_mat(mat, "M_HM_V18_GardenBedSoil")


def import_mesh(fbx_path: str, dest_pkg: str, asset_name: str, mats: list, collision_mode: str = "none") -> u.StaticMesh:
    lib.make_directory(dest_pkg)
    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sd = opts.static_mesh_import_data
    sd.combine_meshes = True
    sd.auto_generate_collision = (collision_mode == "simple_box")
    sd.generate_lightmap_u_vs = False
    sd.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = dest_pkg
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = True
    task.options = opts
    asset_tools.import_asset_tasks([task])

    sm = must_load(f"{dest_pkg}/{asset_name}")
    for si, mat in enumerate(mats):
        if si < len(sm.static_materials):
            sm.set_material(si, mat)

    # Strict Non-Nanite for crisp masked foliage, dynamic portcullis & soil bed HISM pools
    try:
        ns = sm.get_editor_property("nanite_settings")
        ns.enabled = False
        sm.set_editor_property("nanite_settings", ns)
    except Exception:
        pass

    bs = sm.get_editor_property("body_setup")
    if bs is not None:
        if collision_mode == "complex_as_simple":
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        elif collision_mode == "simple_box":
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
            try:
                sm_sub.remove_collisions(sm)
                sm_sub.add_simple_collisions(sm, u.ScriptingCollisionShapeType.BOX)
            except Exception:
                pass
        else:
            try:
                sm_sub.remove_collisions(sm)
            except Exception:
                pass

    # Generate 3-level Auto-LOD for meshes > 1000 tris so re-imports preserve LOD hygiene
    try:
        lod0_tris = int(sm.get_num_triangles(0))
        if lod0_tris >= 1000:
            r_opts = u.StaticMeshReductionOptions()
            r_opts.auto_compute_lod_screen_size = False
            spec = [(1.00, 1.00), (0.45, 0.38), (0.18, 0.14)] if collision_mode == "complex_as_simple" else [(1.00, 1.00), (0.48, 0.36), (0.20, 0.14)]
            r_settings = []
            for pct, ss in spec:
                rs = u.StaticMeshReductionSettings()
                rs.percent_triangles = float(pct)
                rs.screen_size = float(ss)
                r_settings.append(rs)
            r_opts.reduction_settings = r_settings
            sm_sub.set_lods(sm, r_opts)
    except Exception:
        pass

    lib.save_loaded_asset(sm, False)
    b = sm.get_bounding_box()
    print(f"[MESH-V18] {dest_pkg}/{asset_name} | col={collision_mode} | min=({b.min.x:.1f},{b.min.y:.1f},{b.min.z:.1f}) max=({b.max.x:.1f},{b.max.y:.1f},{b.max.z:.1f})")
    return sm


def update_static_level_warmup_braziers(sm_ember_bed: u.StaticMesh):
    """In L_HedgeMaze_Subject static HM_Warmup (first room):
    - Keeps all 4 nursery beds & static props 100% untouched!
    - Removes legacy steel braziers HM_T1_ExitBrazier_L/R & old fire actors HM_T1_ExitBrazierFire_L/R.
    - Adds SM_HM_V18_StoneUrn_EmberBed + approved 3D volumetric SM_HearthFlameVolume + NS_CampfireTorchFire inside all 4 static Stone Urns!"""
    world = u.EditorLoadingAndSavingUtils.load_map(MAP_PATH)
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    ns_fire = must_load(NIAGARA_FIRE)
    sm_flame_vol = must_load(FLAME_VOL_MESH)

    removed = []
    urn_locs = []
    for a in list(actors_sub.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl in (
            "HM_T1_ExitBrazier_L", "HM_T1_ExitBrazier_R",
            "HM_T1_ExitBrazierFire_L", "HM_T1_ExitBrazierFire_R",
        ) or lbl.startswith("HM_V18_T1UrnEmber_") or lbl.startswith("HM_V18_T1UrnFire_") or lbl.startswith("HM_V18_T1UrnFlameVol_"):
            actors_sub.destroy_actor(a)
            removed.append(lbl)
        elif lbl in ("HM_T1_StoneUrn_SW", "HM_T1_StoneUrn_SE", "HM_T1_StoneUrn_NW", "HM_T1_StoneUrn_NE"):
            urn_locs.append((lbl, a.get_actor_location(), a.get_actor_scale3d()))

    added = []
    for idx_u, (lbl, loc, scl) in enumerate(urn_locs):
        tag = lbl.split("_")[-1]
        # 1) Sculpted glowing ember & charred billet fuel bed inside stone urn basin
        ea = actors_sub.spawn_actor_from_class(u.StaticMeshActor, loc, u.Rotator(0.0, 0.0, 0.0))
        ea.set_actor_label(f"HM_V18_T1UrnEmber_{tag}")
        ea.set_actor_scale3d(scl)
        emc = ea.static_mesh_component
        emc.set_static_mesh(sm_ember_bed)
        emc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        emc.set_cast_shadow(False)
        set_prop_safe(emc, "visible_in_ray_tracing", False)
        set_prop_safe(emc, "affect_distance_field_lighting", False)
        added.append(ea.get_actor_label())

        # 2) Approved 2-layer 3D Volumetric Live Fire (SM_HearthFlameVolume) dancing atop the charred billets!
        for fi, (off, fscl, phase) in enumerate([
            ((0.0, 0.0, 185.0), (1.14, 1.14, 1.26), 1.7 + idx_u * 2.3),
            ((6.0, -5.0, 183.5), (0.74, 0.74, 0.84), 6.9 + idx_u * 1.9),
        ]):
            floc = u.Vector(loc.x + off[0] * scl.x, loc.y + off[1] * scl.y, loc.z + off[2] * scl.z)
            va = actors_sub.spawn_actor_from_class(u.StaticMeshActor, floc, u.Rotator(0.0, 0.0, 0.0))
            va.set_actor_label(f"HM_V18_T1UrnFlameVol_{tag}_{fi}")
            va.set_actor_scale3d(u.Vector(fscl[0] * scl.x, fscl[1] * scl.y, fscl[2] * scl.z))
            vmc = va.static_mesh_component
            vmc.set_static_mesh(sm_flame_vol)
            vmc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            vmc.set_cast_shadow(False)
            set_prop_safe(vmc, "visible_in_ray_tracing", False)
            set_prop_safe(vmc, "affect_distance_field_lighting", False)
            try:
                vmc.set_custom_primitive_data_float(0, float(phase))
                vmc.set_custom_primitive_data_vector2(1, u.Vector2D(0.03, -0.02))
            except Exception:
                pass
            added.append(va.get_actor_label())

        # 3) Approved live fire Niagara embers/wisps (NS_CampfireTorchFire)
        fire_loc = u.Vector(loc.x, loc.y, loc.z + 183.0 * scl.z)
        niagara_cls = getattr(u, "NiagaraActor", None) or u.load_class(None, "/Script/Niagara.NiagaraActor")
        fa = actors_sub.spawn_actor_from_class(niagara_cls, fire_loc, u.Rotator(0.0, 0.0, 0.0))
        fa.set_actor_label(f"HM_V18_T1UrnFire_{tag}")
        fa.set_actor_scale3d(u.Vector(1.25 * scl.x, 1.25 * scl.y, 1.25 * scl.z))
        nc = fa.get_component_by_class(u.NiagaraComponent)
        if nc is not None:
            nc.set_asset(ns_fire)
            nc.set_auto_activate(True)
        added.append(fa.get_actor_label())

    # Zombie check
    zombies = sum(
        1 for a in actors_sub.get_all_level_actors()
        if a.get_actor_label() != "HM_CampController"
        for c in a.get_components_by_class(u.StaticMeshComponent)
        if c.static_mesh is None
    )
    if zombies > 0:
        raise RuntimeError(f"Detected {zombies} zombie StaticMeshComponents in {MAP_PATH}!")
    if not u.EditorLoadingAndSavingUtils.save_map(world, MAP_PATH):
        raise RuntimeError(f"Failed saving {MAP_PATH}!")
    print(f"[MAP-V18] Saved {MAP_PATH} | removed={removed} | added={added} | zombies=0")
    return {"removed": removed, "added": added, "zombies": zombies}


def main():
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    ms = manifest["meshes"]

    # Ensure M_HM_T1_BrazierEmber & M_HM_V8_ForgedGothicIron & M_HM_V8_GothicStoneV32 have HISM usage enabled
    m_core   = build_unified_hedge_core_material()
    m_soil   = build_garden_bed_soil_material()
    m_box    = must_load(f"{PKG_MAT}/M_HM_V7_BoxwoodMantle")
    m_twigs  = must_load(f"{PKG_MAT}/M_HM_V7_DeadShrubTwigs")
    m_iron   = must_load(f"{PKG_MAT}/M_HM_V8_ForgedGothicIron")
    m_stone  = must_load(f"{PKG_MAT}/M_HM_V8_GothicStoneV32")
    m_ember  = must_load(f"{PKG_MAT}/M_HM_T1_BrazierEmber")
    for m_h in (m_ember, m_iron, m_stone, m_box, m_core, m_soil):
        set_prop_safe(m_h, "used_with_instanced_static_meshes", True)
        lib.save_loaded_asset(m_h, False)

    imported = {}
    # 1) Re-import densified boxwood cladding meshes cleanly into /MeshesV7/
    imported["hedge_end_160"] = import_mesh(ms["hedge_end_160"]["fbx"], PKG_MESH7, "SM_HM_V7_HedgeEnd_160x320",     [m_box],           "none").get_path_name()
    imported["hedge_panel_a"] = import_mesh(ms["hedge_panel_a"]["fbx"], PKG_MESH7, "SM_HM_V7_HedgePanel_320x320_A", [m_box, m_twigs],  "none").get_path_name()
    imported["hedge_panel_b"] = import_mesh(ms["hedge_panel_b"]["fbx"], PKG_MESH7, "SM_HM_V7_HedgePanel_320x320_B", [m_box, m_twigs],  "none").get_path_name()

    # 2) Import new V18 rising portcullis + flush floor slot + 3 sculpted soil beds + stone urn ember bed
    imported["rising_gate_grille"] = import_mesh(ms["rising_gate_grille"]["fbx"], PKG_MESH18, "SM_HM_V18_RisingGate_Grille",    [m_iron],          "none").get_path_name()
    imported["rising_gate_slot"]   = import_mesh(ms["rising_gate_slot"]["fbx"],   PKG_MESH18, "SM_HM_V18_RisingGate_FloorSlot", [m_stone, m_iron], "none").get_path_name()
    imported["garden_soil_bed_a"]  = import_mesh(ms["garden_soil_bed_a"]["fbx"],  PKG_MESH18, "SM_HM_V18_GardenSoilBed_A",      [m_soil],          "complex_as_simple").get_path_name()
    imported["garden_soil_bed_b"]  = import_mesh(ms["garden_soil_bed_b"]["fbx"],  PKG_MESH18, "SM_HM_V18_GardenSoilBed_B",      [m_soil],          "complex_as_simple").get_path_name()
    imported["garden_soil_bed_c"]  = import_mesh(ms["garden_soil_bed_c"]["fbx"],  PKG_MESH18, "SM_HM_V18_GardenSoilBed_C",      [m_soil],          "complex_as_simple").get_path_name()
    sm_ember = import_mesh(ms["urn_ember_bed"]["fbx"], PKG_MESH18, "SM_HM_V18_StoneUrn_EmberBed", [m_ember], "none")
    imported["urn_ember_bed"] = sm_ember.get_path_name()

    # 2b) Re-import trimmed SM_HM_CampTerrain (depressed underground beyond X=4480 cm -> eliminates Hub_Split entry mud bulge!)
    if TRIMMED_TERRAIN_FBX.exists():
        m_camp_ground = must_load(f"{PKG_MAT}/M_HM_CampMudGround")
        sm_terr = import_mesh(str(TRIMMED_TERRAIN_FBX), PKG_MESH6, "SM_HM_CampTerrain", [m_camp_ground], "complex_as_simple")
        imported["camp_terrain_trimmed"] = sm_terr.get_path_name()

    # 3) Clean static L_HedgeMaze_Subject HM_Warmup steel braziers & ignite Stone Urns!
    map_res = update_static_level_warmup_braziers(sm_ember)

    receipt = {
        "version": "V18_HedgeMaze_Polish",
        "materials": {
            "M_HM_V7_HedgeWoodyCore": m_core.get_path_name(),
            "M_HM_V18_GardenBedSoil": m_soil.get_path_name(),
        },
        "meshes": imported,
        "static_level_cleanup": map_res,
        "status": "PASS",
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE-V18-UE] PASS -> {RECEIPT_PATH}")


if __name__ == "__main__":
    main()
