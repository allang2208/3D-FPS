"""Headless UE 5.8 Importer for VillageLayoutV2-R2 (AAA Nanite Upgrade: 7 Sculpted Nanite Meshes + 6 Calibrated 2K PBR Sets).

Creates / updates:
  /Game/WorldGeneration/TemperateHills/VillageDivisionV2/
    Textures/  6 x 2K DirectX PBR sets (18 textures, streaming ON, max=2048):
                 T_VDV2_CanvasAAA_{BC,N,ORM}
                 T_VDV2_BannerLinenAAA_{BC,N,ORM}
                 T_VDV2_HewnOakAAA_{BC,N,ORM}
                 T_VDV2_ForgedIronAAA_{BC,N,ORM}
                 T_VDV2_LimestoneAAA_{BC,N,ORM}
                 T_VDV2_RoofSlateAAA_{BC,N,ORM}
    Materials/ M_VDV2_AAA_Surface (3 samplers ONLY, ZERO RVT, BVHTree VertexColor R=AO / G=EdgeCurvature / B=0..25cm Mud,
                                   MPC_FPS_Weather live rain, RayTracingQualitySwitchReplace HWRT fast-path, Nanite+ISM ON)
               MI_VDV2_CanvasAAA
               MI_VDV2_BannerLinenAAA
               MI_VDV2_HewnOakAAA
               MI_VDV2_ForgedIronAAA
               MI_VDV2_LimestoneAAA
               MI_VDV2_RoofSlateAAA
               MI_VDV2_RopeHempAAA
    Meshes/    ALL 7 AAA Sculpted Nanite StaticMeshes (build_nanite=True, VertexColor REPLACE, walk-through/cover KBoxElem):
                 SM_VDV2_WallLeanToShed
                 SM_VDV2_TarpCrateStack_A
                 SM_VDV2_TarpCrateStack_B
                 SM_VDV2_ChevalDeFrise
                 SM_VDV2_StoneBollard
                 SM_VDV2_TailorLaneArch
                 SM_VDV2_TimberYardShed
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import unreal as u

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageDivisionV2")
MANIFEST_PATH = SRC_ROOT / "props_aaa_manifest.json"
TEX_SRC = SRC_ROOT / "TexturesAAA"
RECEIPT_PATH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/VillageLayoutV2-R1/ue5_import_receipt_aaa.json")

DEST_ROOT = "/Game/WorldGeneration/TemperateHills/VillageDivisionV2"
DEST_TEX = f"{DEST_ROOT}/Textures"
DEST_MAT = f"{DEST_ROOT}/Materials"
DEST_MESH = f"{DEST_ROOT}/Meshes"

MPC_WEATHER = "/Game/Weather/Materials/MPC_FPS_Weather"

TEX_FAMILIES = [
    ("T_VDV2_CanvasAAA",      2048),
    ("T_VDV2_BannerLinenAAA", 2048),
    ("T_VDV2_HewnOakAAA",     2048),
    ("T_VDV2_ForgedIronAAA",  2048),
    ("T_VDV2_LimestoneAAA",   2048),
    ("T_VDV2_RoofSlateAAA",   2048),
]

LIB = u.EditorAssetLibrary
ED = u.MaterialEditingLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()


def require(path: str):
    obj = u.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Missing required UE asset: {path}")
    return obj


def save(obj):
    if not LIB.save_loaded_asset(obj, False):
        raise RuntimeError(f"Failed saving UE asset: {obj.get_path_name()}")


def wire(src, dst, pin: str = ""):
    n, out = src if isinstance(src, tuple) else (src, "")
    if not ED.connect_material_expressions(n, out, dst, pin):
        raise RuntimeError(f"Wire failed: {n.get_name()}.{out} -> {dst.get_name()}.{pin}")


def import_texture(src_png: Path, asset_name: str, srgb: bool, comp, max_size: int = 2048):
    if not src_png.exists():
        raise RuntimeError(f"Missing source texture: {src_png}")
    pkg_path = f"{DEST_TEX}/{asset_name}"
    if LIB.does_asset_exist(pkg_path):
        existing = u.load_asset(pkg_path)
        if isinstance(existing, u.Texture2D):
            return existing

    task = u.AssetImportTask()
    task.filename = str(src_png)
    task.destination_path = DEST_TEX
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    TOOLS.import_asset_tasks([task])

    tex = u.load_asset(pkg_path)
    if not isinstance(tex, u.Texture2D):
        raise RuntimeError(f"Failed importing Texture2D: {pkg_path}")
    tex.modify()
    tex.set_editor_property("srgb", srgb)
    tex.set_editor_property("compression_settings", comp)
    tex.set_editor_property("max_texture_size", max_size)
    tex.set_editor_property("never_stream", False)
    if comp == u.TextureCompressionSettings.TC_NORMALMAP:
        tex.set_editor_property("flip_green_channel", False)
    save(tex)
    print(f"[TEX-IMPORT-AAA] {pkg_path} sRGB={srgb} max={max_size}", flush=True)
    return tex


def build_aaa_surface_master(default_bc, default_n, default_orm):
    """Build ONE blazing-fast 3-sampler SM6 AAA surface master (ZERO RVT, VertexColor AO+Curvature+Mud, HWRT fast-path)."""
    pkg_path = f"{DEST_MAT}/M_VDV2_AAA_Surface"
    if LIB.does_asset_exist(pkg_path):
        LIB.delete_asset(pkg_path)

    mat = TOOLS.create_asset("M_VDV2_AAA_Surface", DEST_MAT, u.Material, u.MaterialFactoryNew())
    if not isinstance(mat, u.Material):
        raise RuntimeError("Failed creating M_VDV2_AAA_Surface")

    mat.modify()
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_nanite", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)

    mpc_weather = require(MPC_WEATHER)

    # UV Tiling
    uv = ED.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1040, -180)
    uv_scale = ED.create_material_expression(mat, u.MaterialExpressionScalarParameter, -1040, -80)
    uv_scale.set_editor_property("parameter_name", "UVScale")
    uv_scale.set_editor_property("default_value", 1.0)
    uv_mul = ED.create_material_expression(mat, u.MaterialExpressionMultiply, -840, -140)
    wire(uv, uv_mul, "A")
    wire(uv_scale, uv_mul, "B")

    # 3 Parameterized PBR Texture Samplers ONLY (ZERO RVT!)
    s_bc = ED.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -560, -380)
    s_bc.set_editor_property("parameter_name", "BaseColorTex")
    s_bc.set_editor_property("texture", default_bc)
    s_bc.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    wire(uv_mul, s_bc, "UVs")

    s_orm = ED.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -560, -80)
    s_orm.set_editor_property("parameter_name", "ORMTex")
    s_orm.set_editor_property("texture", default_orm)
    s_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    wire(uv_mul, s_orm, "UVs")

    s_n = ED.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -560, 220)
    s_n.set_editor_property("parameter_name", "NormalTex")
    s_n.set_editor_property("texture", default_n)
    s_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    wire(uv_mul, s_n, "UVs")

    # Material Instance Scalar / Vector Controls
    tint = ED.create_material_expression(mat, u.MaterialExpressionVectorParameter, -560, -600)
    tint.set_editor_property("parameter_name", "BaseColorTint")
    tint.set_editor_property("default_value", u.LinearColor(1.0, 1.0, 1.0, 1.0))

    def mk_scalar(name: str, val: float, x: int, y: int):
        p = ED.create_material_expression(mat, u.MaterialExpressionScalarParameter, x, y)
        p.set_editor_property("parameter_name", name)
        p.set_editor_property("default_value", float(val))
        return p

    p_rmin    = mk_scalar("RoughnessMin",     0.42, -220, -340)
    p_rmax    = mk_scalar("RoughnessMax",     0.92, -220, -260)
    p_metal   = mk_scalar("MetallicScale",    0.00, -220, -180)
    p_wdark   = mk_scalar("WetDarken",        0.54, -220, -100)
    p_wrfloor = mk_scalar("WetRoughFloor",    0.20, -220,  -20)
    p_mud     = mk_scalar("MudStrength",      0.55, -220,   60)
    p_edge    = mk_scalar("EdgeWearStrength", 0.16, -220,  140)
    p_wvar    = mk_scalar("WorldVarStrength", 0.12, -220,  220)
    p_nstr    = mk_scalar("NormalStrength",   1.12, -220,  300)

    # Baked BVHTree VertexColor (R=AO, G=Curvature, B=0..25cm Mud Height Mask) + Live Weather + World Pos/Normal
    vcol_n = ED.create_material_expression(mat, u.MaterialExpressionVertexColor, -220, -460)
    wet_n = ED.create_material_expression(mat, u.MaterialExpressionCollectionParameter, -220, -560)
    wet_n.set_editor_property("collection", mpc_weather)
    wet_n.set_editor_property("parameter_name", "WeatherWetness")
    pos_n = ED.create_material_expression(mat, u.MaterialExpressionWorldPosition, -220, 400)
    pos_n.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    nrm_ws = ED.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -220, 490)

    # Custom HLSL: Full AAA PBR shading (BVHTree AO + Convex Edge Wear + Zero-RVT Capillary Mud + Live Rain)
    cust = ED.create_material_expression(mat, u.MaterialExpressionCustom, 260, -80)
    cust.set_editor_property("description", "VDV2_AAA_PBRWeatherAndVertexMask")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", r'''
float3 bc = InBC * InTint;
float texAO = saturate(InORM.r);
float vAO   = saturate(VCol.r);
float vCurv = saturate(VCol.g);
float vMudH = saturate(VCol.b);
float rough = lerp(RMin, RMax, saturate(InORM.g));
float metal = saturate(InORM.b * MetalScale);

#if PIXELSHADER && !RAYHITGROUPSHADER
float3 nrm = normalize(N_ws + float3(0.0, 0.0, 1e-4));

// 1) World-space macro tonal breakup so repeated crates/bollards/sheds look naturally varied
float worldNoise = 0.55 * sin(P.x * 0.017 + P.y * 0.013) + 0.45 * cos(P.x * 0.041 - P.y * 0.037);
bc *= (1.0 + worldNoise * clamp(WVarStr, 0.0, 0.25));

// 2) BVHTree Baked Contact AO crevice darkening + Convex Edge Curvature wear highlight!
float combAO = saturate(texAO * lerp(0.46, 1.04, vAO));
bc *= lerp(0.58, 1.03, combAO);
float wear = saturate(vCurv * EdgeStr * (0.75 + 0.25 * texAO));
bc *= (1.0 + wear * lerp(0.32, 0.58, metal));
rough = lerp(rough, max(0.22, rough - 0.14), wear * 0.65);

// 3) Zero-RVT 0..25cm Ground-Contact Capillary Mud & Damp Soil Splatter (baked in VertexColor.B!)
float rag = 0.14 * sin(P.x * 0.045 + P.y * 0.037) + 0.09 * cos(P.x * 0.11 - P.y * 0.09);
float mudMask = saturate((vMudH + rag * vMudH) * MudStr * smoothstep(-0.22, 0.15, nrm.z));
float3 mudDry = float3(0.050, 0.048, 0.041);
float3 mudWet = float3(0.020, 0.019, 0.016);
bc = lerp(bc, lerp(mudDry, mudWet, Wet), saturate(mudMask * lerp(0.56, 0.78, Wet)));
rough = lerp(rough, lerp(0.88, 0.32, Wet), saturate(mudMask * 0.85));
metal *= (1.0 - saturate(mudMask * 0.85));

// 4) Live MPC_FPS_Weather Rain Darkening & Wet Sheen (undersides stay dry via nrm.z!)
float upMask = smoothstep(-0.18, 0.45, nrm.z);
float streak = 0.80 + 0.20 * sin(P.x * 0.029 + P.y * 0.025) * cos(P.z * 0.011 - P.x * 0.019);
float wetEff = saturate(Wet * lerp(0.54, 1.0, upMask) * streak);
bc *= lerp(1.0, clamp(WetDark, 0.30, 0.96), wetEff * (1.0 - 0.55 * metal));
float wetRoughT = clamp(rough * 0.40, clamp(WetRFloor, 0.12, 0.55), 0.48);
rough = lerp(rough, min(rough, wetRoughT), wetEff * lerp(0.65, 0.96, upMask));

float3 tn = InN;
tn.xy *= NStr;
OutNormal = normalize(tn);
OutRough = clamp(rough, 0.14, 0.98);
OutMetal = metal;
OutAO = lerp(0.45, 1.0, combAO);
return clamp(bc, 0.008, 0.90);
#else
// Ultra-fast Lumen HWRT / RayTracing HitLighting fallback (zero rain/mud/trig ALU!)
OutNormal = float3(0.0, 0.0, 1.0);
OutRough = clamp(rough, 0.24, 0.92);
OutMetal = metal;
OutAO = lerp(0.55, 1.0, vAO);
return clamp(bc * lerp(0.58, 1.02, vAO), 0.008, 0.90);
#endif
''')

    pin_names = (
        "InBC", "InTint", "InORM", "InN", "VCol",
        "RMin", "RMax", "MetalScale", "WetDark", "WetRFloor",
        "MudStr", "EdgeStr", "WVarStr", "NStr", "Wet", "P", "N_ws",
    )
    pins = []
    for nm in pin_names:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        pins.append(ci)
    cust.set_editor_property("inputs", pins)

    outs = []
    for onm, otype in (
        ("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutMetal",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
    ):
        co = u.CustomOutput()
        co.set_editor_property("output_name", onm)
        co.set_editor_property("output_type", otype)
        outs.append(co)
    cust.set_editor_property("additional_outputs", outs)

    wire((s_bc, "RGB"), cust, "InBC")
    wire((tint, ""), cust, "InTint")
    wire((s_orm, "RGB"), cust, "InORM")
    wire((s_n, "RGB"), cust, "InN")
    wire((vcol_n, ""), cust, "VCol")
    wire(p_rmin, cust, "RMin")
    wire(p_rmax, cust, "RMax")
    wire(p_metal, cust, "MetalScale")
    wire(p_wdark, cust, "WetDark")
    wire(p_wrfloor, cust, "WetRFloor")
    wire(p_mud, cust, "MudStr")
    wire(p_edge, cust, "EdgeStr")
    wire(p_wvar, cust, "WVarStr")
    wire(p_nstr, cust, "NStr")
    wire(wet_n, cust, "Wet")
    wire(pos_n, cust, "P")
    wire(nrm_ws, cust, "N_ws")

    # Node-graph RayTracingQualitySwitchReplace for BaseColor & Roughness (guarantees minimal RT shader!)
    rt_bc_mul = ED.create_material_expression(mat, u.MaterialExpressionMultiply, 320, -420)
    wire((s_bc, "RGB"), rt_bc_mul, "A")
    wire((tint, ""), rt_bc_mul, "B")
    rt_sw_bc = ED.create_material_expression(mat, u.MaterialExpressionRayTracingQualitySwitch, 640, -240)
    rt_pins = [str(p) for p in ED.get_material_expression_input_names(rt_sw_bc)]
    wire((cust, "return"), rt_sw_bc, rt_pins[0])
    wire(rt_bc_mul, rt_sw_bc, rt_pins[1])

    c_rt_rough = ED.create_material_expression(mat, u.MaterialExpressionConstant, 380, 180)
    c_rt_rough.set_editor_property("r", 0.72)
    rt_sw_r = ED.create_material_expression(mat, u.MaterialExpressionRayTracingQualitySwitch, 640, 20)
    wire((cust, "OutRough"), rt_sw_r, rt_pins[0])
    wire(c_rt_rough, rt_sw_r, rt_pins[1])

    ED.connect_material_property(rt_sw_bc, "", u.MaterialProperty.MP_BASE_COLOR)
    ED.connect_material_property(rt_sw_r, "", u.MaterialProperty.MP_ROUGHNESS)
    ED.connect_material_property(cust, "OutMetal", u.MaterialProperty.MP_METALLIC)
    ED.connect_material_property(cust, "OutAO", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ED.connect_material_property(cust, "OutNormal", u.MaterialProperty.MP_NORMAL)

    ED.recompile_material(mat)
    save(mat)
    st = ED.get_statistics(mat)
    samplers = int(st.get_editor_property("num_samplers"))
    ps = int(st.get_editor_property("num_pixel_shader_instructions"))
    print(f"[MAT-MASTER-AAA] {pkg_path} samplers={samplers} ps={ps}", flush=True)
    return mat, {"samplers": samplers, "ps": ps}


def make_aaa_mi(
    name: str,
    parent,
    tex_set: dict,
    scalars: dict[str, float],
    vectors: dict[str, tuple[float, float, float, float]] | None = None,
):
    pkg_path = f"{DEST_MAT}/{name}"
    if LIB.does_asset_exist(pkg_path):
        LIB.delete_asset(pkg_path)
    mi = TOOLS.create_asset(name, DEST_MAT, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    mi.modify()
    ED.set_material_instance_parent(mi, parent)
    ED.set_material_instance_texture_parameter_value(mi, "BaseColorTex", tex_set["BC"])
    ED.set_material_instance_texture_parameter_value(mi, "NormalTex", tex_set["N"])
    ED.set_material_instance_texture_parameter_value(mi, "ORMTex", tex_set["ORM"])
    for k, v in scalars.items():
        ED.set_material_instance_scalar_parameter_value(mi, k, float(v))
    for k, rgba in (vectors or {}).items():
        ED.set_material_instance_vector_parameter_value(mi, k, u.LinearColor(*rgba))
    ED.update_material_instance(mi)
    save(mi)
    print(f"[MAT-MI-AAA] {pkg_path}", flush=True)
    return mi


def import_fbx_mesh(fbx_path: Path, asset_name: str, use_nanite: bool = True):
    pkg_path = f"{DEST_MESH}/{asset_name}"
    if LIB.does_asset_exist(pkg_path):
        if not LIB.delete_asset(pkg_path):
            raise RuntimeError(f"Failed deleting existing mesh: {pkg_path}")

    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal = False
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.set_editor_property("reset_to_fbx_on_material_conflict", True)

    data = opts.static_mesh_import_data
    data.combine_meshes = True
    data.convert_scene = True
    data.convert_scene_unit = True
    data.force_front_x_axis = False
    data.transform_vertex_to_absolute = True
    data.bake_pivot_in_vertex = False
    data.generate_lightmap_u_vs = False
    data.auto_generate_collision = False
    data.remove_degenerates = True
    data.build_nanite = use_nanite
    data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = DEST_MESH
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = False
    task.save = False
    task.options = opts
    task.factory = u.FbxFactory()
    TOOLS.import_asset_tasks([task])

    imported = task.get_objects()
    if len(imported) != 1 or not isinstance(imported[0], u.StaticMesh):
        raise RuntimeError(f"Expected 1 StaticMesh for {fbx_path}, got {imported}")
    return imported[0]


def make_kbox(cx: float, cy: float, cz: float, sx: float, sy: float, sz: float):
    box = u.KBoxElem()
    box.set_editor_property("center", u.Vector(float(cx), float(cy), float(cz)))
    box.set_editor_property("rotation", u.Rotator(roll=0.0, pitch=0.0, yaw=0.0))
    box.set_editor_property("x", float(sx))
    box.set_editor_property("y", float(sy))
    box.set_editor_property("z", float(sz))
    return box


def build_collision_boxes(name: str, bb: u.Box):
    min_x, min_y, min_z = float(bb.min.x), float(bb.min.y), float(bb.min.z)
    max_x, max_y, max_z = float(bb.max.x), float(bb.max.y), float(bb.max.z)
    cx = 0.5 * (min_x + max_x)
    cy = 0.5 * (min_y + max_y)
    sx = max_x - min_x
    sy = max_y - min_y
    z0 = max(0.0, min_z)

    if name == "SM_VDV2_TailorLaneArch":
        # Open 3.32m x 3.04m walk-through archway: Left post + Right post + Top lintel/slate hood ONLY!
        return [
            make_kbox(-178.0, cy, 158.0, 28.0, 28.0, 316.0),
            make_kbox( 178.0, cy, 158.0, 28.0, 28.0, 316.0),
            make_kbox(   0.0, cy, 338.0, sx,   80.0,  64.0),
        ]

    if name == "SM_VDV2_WallLeanToShed":
        y_rear = min_y + 10.0 if abs(min_y) < abs(max_y) else max_y - 10.0
        y_front = max_y - 24.0 if abs(min_y) < abs(max_y) else min_y + 24.0
        return [
            make_kbox(-116.0, y_rear,  120.0, 18.0, 18.0, 240.0),
            make_kbox( 116.0, y_rear,  120.0, 18.0, 18.0, 240.0),
            make_kbox(-116.0, y_front,  98.0, 18.0, 18.0, 196.0),
            make_kbox( 116.0, y_front,  98.0, 18.0, 18.0, 196.0),
            make_kbox(   0.0, cy,      232.0, sx,   sy,    30.0),
        ]

    if name == "SM_VDV2_TimberYardShed":
        front_is_pos_y = abs(max_y) > abs(min_y)
        y_front = 108.0 if front_is_pos_y else -108.0
        y_back = -108.0 if front_is_pos_y else 108.0
        y_wall = -114.0 if front_is_pos_y else 114.0
        return [
            make_kbox(-196.0, y_back,   108.0, 24.0, 24.0, 216.0),
            make_kbox(   0.0, y_back,   108.0, 24.0, 24.0, 216.0),
            make_kbox( 196.0, y_back,   108.0, 24.0, 24.0, 216.0),
            make_kbox(-196.0, y_front,  132.0, 24.0, 24.0, 264.0),
            make_kbox( 196.0, y_front,  132.0, 24.0, 24.0, 264.0),
            make_kbox(   0.0, y_wall,    62.0, 404.0, 16.0, 124.0),
            make_kbox(   0.0, cy,       268.0, sx,   sy,    38.0),
        ]

    if name in ("SM_VDV2_TarpCrateStack_A", "SM_VDV2_TarpCrateStack_B"):
        h_above = max(40.0, max_z - z0)
        return [make_kbox(cx, cy, z0 + 0.48 * h_above, sx * 0.86, sy * 0.80, h_above * 0.94)]

    if name == "SM_VDV2_ChevalDeFrise":
        h_above = max(50.0, max_z - z0)
        return [make_kbox(cx, cy, z0 + 0.48 * h_above, sx * 0.94, sy * 0.82, h_above * 0.92)]

    # SM_VDV2_StoneBollard
    h_above = max(40.0, max_z - z0)
    return [make_kbox(cx, cy, z0 + 0.50 * h_above, sx * 0.86, sy * 0.86, h_above)]


def apply_collision(mesh: u.StaticMesh, boxes: list[u.KBoxElem]):
    body = mesh.get_editor_property("body_setup")
    agg = body.get_editor_property("agg_geom")
    for k in ("convex_elems", "sphere_elems", "sphyl_elems"):
        agg.set_editor_property(k, [])
    agg.set_editor_property("box_elems", boxes)
    body.set_editor_property("agg_geom", agg)
    body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)
    cooked = u.GeometryScript_Collision.get_simple_collision_from_static_mesh(mesh)
    u.GeometryScript_Collision.set_simple_collision_of_static_mesh(
        cooked, mesh, u.GeometryScriptSetSimpleCollisionOptions()
    )


def main():
    for d in (DEST_ROOT, DEST_TEX, DEST_MAT, DEST_MESH):
        LIB.make_directory(d)

    # 1) Import all 6 calibrated 2K PBR texture families (18 textures, streaming ON)
    tex_bank = {}
    for fam, max_sz in TEX_FAMILIES:
        tex_bank[fam] = {
            "BC":  import_texture(TEX_SRC / f"{fam}_BC.png",  f"{fam}_BC",  True,  u.TextureCompressionSettings.TC_DEFAULT,   max_sz),
            "N":   import_texture(TEX_SRC / f"{fam}_N.png",   f"{fam}_N",   False, u.TextureCompressionSettings.TC_NORMALMAP, max_sz),
            "ORM": import_texture(TEX_SRC / f"{fam}_ORM.png", f"{fam}_ORM", False, u.TextureCompressionSettings.TC_MASKS,     max_sz),
        }

    # 2) Build ONE 3-sampler SM6 AAA Master + 7 Material Instances (ZERO RVT, ZERO Tavern cross-dependency!)
    master_aaa, master_stats = build_aaa_surface_master(
        tex_bank["T_VDV2_HewnOakAAA"]["BC"],
        tex_bank["T_VDV2_HewnOakAAA"]["N"],
        tex_bank["T_VDV2_HewnOakAAA"]["ORM"],
    )

    mi_map = {
        "CanvasTarp": make_aaa_mi(
            "MI_VDV2_CanvasAAA", master_aaa, tex_bank["T_VDV2_CanvasAAA"],
            scalars={"UVScale": 1.0, "RoughnessMin": 0.56, "RoughnessMax": 0.88, "MetallicScale": 0.0,
                     "WetDarken": 0.46, "WetRoughFloor": 0.22, "MudStrength": 0.65, "EdgeWearStrength": 0.14,
                     "WorldVarStrength": 0.12, "NormalStrength": 1.15},
            vectors={"BaseColorTint": (0.94, 0.96, 0.90, 1.0)},
        ),
        "BannerLinen": make_aaa_mi(
            "MI_VDV2_BannerLinenAAA", master_aaa, tex_bank["T_VDV2_BannerLinenAAA"],
            scalars={"UVScale": 1.0, "RoughnessMin": 0.68, "RoughnessMax": 0.92, "MetallicScale": 0.0,
                     "WetDarken": 0.52, "WetRoughFloor": 0.28, "MudStrength": 0.0, "EdgeWearStrength": 0.08,
                     "WorldVarStrength": 0.04, "NormalStrength": 1.05},
            vectors={"BaseColorTint": (1.00, 1.00, 1.00, 1.0)},
        ),
        "OakTimber": make_aaa_mi(
            "MI_VDV2_HewnOakAAA", master_aaa, tex_bank["T_VDV2_HewnOakAAA"],
            scalars={"UVScale": 1.0, "RoughnessMin": 0.58, "RoughnessMax": 0.90, "MetallicScale": 0.0,
                     "WetDarken": 0.54, "WetRoughFloor": 0.24, "MudStrength": 0.58, "EdgeWearStrength": 0.18,
                     "WorldVarStrength": 0.12, "NormalStrength": 1.18},
            vectors={"BaseColorTint": (0.94, 0.92, 0.89, 1.0)},
        ),
        "WroughtIron": make_aaa_mi(
            "MI_VDV2_ForgedIronAAA", master_aaa, tex_bank["T_VDV2_ForgedIronAAA"],
            scalars={"UVScale": 1.6, "RoughnessMin": 0.24, "RoughnessMax": 0.66, "MetallicScale": 1.0,
                     "WetDarken": 0.78, "WetRoughFloor": 0.16, "MudStrength": 0.26, "EdgeWearStrength": 0.24,
                     "WorldVarStrength": 0.08, "NormalStrength": 1.15},
            vectors={"BaseColorTint": (1.00, 1.00, 1.00, 1.0)},
        ),
        "AnchorStone": make_aaa_mi(
            "MI_VDV2_LimestoneAAA", master_aaa, tex_bank["T_VDV2_LimestoneAAA"],
            scalars={"UVScale": 1.1, "RoughnessMin": 0.62, "RoughnessMax": 0.92, "MetallicScale": 0.0,
                     "WetDarken": 0.54, "WetRoughFloor": 0.20, "MudStrength": 0.72, "EdgeWearStrength": 0.20,
                     "WorldVarStrength": 0.12, "NormalStrength": 1.22},
            vectors={"BaseColorTint": (0.94, 0.93, 0.89, 1.0)},
        ),
        "RoofSlate": make_aaa_mi(
            "MI_VDV2_RoofSlateAAA", master_aaa, tex_bank["T_VDV2_RoofSlateAAA"],
            scalars={"UVScale": 1.0, "RoughnessMin": 0.44, "RoughnessMax": 0.82, "MetallicScale": 0.0,
                     "WetDarken": 0.52, "WetRoughFloor": 0.16, "MudStrength": 0.0, "EdgeWearStrength": 0.16,
                     "WorldVarStrength": 0.10, "NormalStrength": 1.18},
            vectors={"BaseColorTint": (0.96, 0.97, 1.00, 1.0)},
        ),
        "RopeHemp": make_aaa_mi(
            "MI_VDV2_RopeHempAAA", master_aaa, tex_bank["T_VDV2_CanvasAAA"],
            scalars={"UVScale": 4.5, "RoughnessMin": 0.72, "RoughnessMax": 0.96, "MetallicScale": 0.0,
                     "WetDarken": 0.52, "WetRoughFloor": 0.32, "MudStrength": 0.35, "EdgeWearStrength": 0.10,
                     "WorldVarStrength": 0.08, "NormalStrength": 1.30},
            vectors={"BaseColorTint": (1.22, 1.08, 0.80, 1.0)},
        ),
    }

    # 3) Import all 7 AAA FBX meshes (ALL 7 Nanite ON!), bind AAA MIs, apply collisions & verify
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    mesh_records = []
    for row in manifest:
        name = row["name"]
        fbx_path = Path(row["fbx"])
        mesh = import_fbx_mesh(fbx_path, name, use_nanite=True)

        slot_bindings = {}
        for idx, slot in enumerate(mesh.static_materials):
            sname = str(slot.get_editor_property("imported_material_slot_name"))
            if sname not in mi_map:
                sname = str(slot.material_slot_name)
            if sname not in mi_map:
                raise RuntimeError(f"Unmapped material slot {sname!r} on {name}")
            mesh.set_material(idx, mi_map[sname])
            slot_bindings[sname] = mi_map[sname].get_path_name()

        ns = mesh.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", True)
        mesh.set_editor_property("nanite_settings", ns)

        bb = mesh.get_bounding_box()
        boxes = build_collision_boxes(name, bb)
        apply_collision(mesh, boxes)

        for idx, slot in enumerate(mesh.static_materials):
            if slot.material_interface is None:
                raise RuntimeError(f"Null material on {name} slot {idx}")

        src_sha = hashlib.sha256(fbx_path.read_bytes()).hexdigest()
        LIB.set_metadata_tag(mesh, "VillageLayoutV2AAASha", src_sha)
        save(mesh)

        ue_min = [round(float(bb.min.x), 2), round(float(bb.min.y), 2), round(float(bb.min.z), 2)]
        ue_max = [round(float(bb.max.x), 2), round(float(bb.max.y), 2), round(float(bb.max.z), 2)]
        ue_size = [round(ue_max[i] - ue_min[i], 2) for i in range(3)]
        rec = {
            "name": name,
            "package": f"{DEST_MESH}/{name}",
            "tris_src": int(row["tris"]),
            "nanite_enabled": bool(mesh.get_editor_property("nanite_settings").get_editor_property("enabled")),
            "ue_min_cm": ue_min,
            "ue_max_cm": ue_max,
            "ue_size_cm": ue_size,
            "collision_boxes": len(boxes),
            "materials": slot_bindings,
            "source_sha256": src_sha,
        }
        mesh_records.append(rec)
        print(f"[MESH-IMPORT-AAA] {name} tris={row['tris']} nanite={rec['nanite_enabled']} size={ue_size} boxes={len(boxes)}", flush=True)

    if hasattr(u, "ForestVillageRegion") and hasattr(u.ForestVillageRegion, "flush_all_shader_compilation"):
        u.ForestVillageRegion.flush_all_shader_compilation()

    RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    receipt = {
        "revision": "VillageLayoutV2-R2-AAA",
        "dest_root": DEST_ROOT,
        "master_surface": {"path": f"{DEST_MAT}/M_VDV2_AAA_Surface", **master_stats},
        "textures_2k": [f"{DEST_TEX}/{fam}_{ch}" for fam, _ in TEX_FAMILIES for ch in ("BC", "N", "ORM")],
        "meshes": mesh_records,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(f"VDV2_AAA_IMPORT_OK meshes={len(mesh_records)} samplers={master_stats['samplers']} ps={master_stats['ps']} receipt={RECEIPT_PATH}", flush=True)


if __name__ == "__main__":
    main()
