"""Step 7b: Import Golden Bullet VFX meshes & author 5 SM6 additive golden materials in UE 5.8.
Destination (already inside DirectoriesToAlwaysCook):
  /Game/Weapons/DesertEagle/SovereignPyre_20261227/VFX/Meshes/
  /Game/Weapons/DesertEagle/SovereignPyre_20261227/VFX/Materials/
"""
import os
import unreal as u

SRC_DIR = r"F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleSovereignPyre_20261227/VFX"
MESH_DST = "/Game/Weapons/DesertEagle/SovereignPyre_20261227/VFX/Meshes"
MAT_DST  = "/Game/Weapons/DesertEagle/SovereignPyre_20261227/VFX/Materials"

E = u.EditorAssetLibrary
L = u.MaterialEditingLibrary
AT = u.AssetToolsHelpers.get_asset_tools()


def import_vfx_mesh(name: str):
    fbx = os.path.join(SRC_DIR, f"{name}.fbx")
    assert os.path.exists(fbx), f"Missing FBX: {fbx}"
    task = u.AssetImportTask()
    task.filename = fbx
    task.destination_path = MESH_DST
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = True
    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.auto_generate_collision = False
    opts.static_mesh_import_data.build_nanite = False
    opts.static_mesh_import_data.generate_lightmap_u_vs = False
    opts.static_mesh_import_data.import_uniform_scale = 1.0
    task.options = opts
    AT.import_asset_tasks([task])
    asset_path = f"{MESH_DST}/{name}"
    sm = u.load_asset(asset_path)
    assert isinstance(sm, u.StaticMesh), f"Failed to import StaticMesh: {asset_path}"
    return sm


def ensure_material(name: str, use_ism: bool = False):
    path = f"{MAT_DST}/{name}"
    if E.does_asset_exist(path):
        mat = u.load_asset(path)
    else:
        factory = u.MaterialFactoryNew()
        mat = AT.create_asset(name, MAT_DST, u.Material, factory)
    assert isinstance(mat, u.Material), f"Failed to create Material: {path}"
    L.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_instanced_static_meshes", bool(use_ism))
    return mat


def make_custom_input(name: str):
    ci = u.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def create_custom(mat, desc: str, code: str, inputs: dict, out_dim: int, x: int, y: int):
    ex = L.create_material_expression(mat, u.MaterialExpressionCustom, x, y)
    ex.set_editor_property("description", desc)
    ex.set_editor_property("code", code)
    ex.set_editor_property("output_type", getattr(u.CustomMaterialOutputType, f"CMOT_FLOAT{out_dim}"))
    ex.set_editor_property("inputs", [make_custom_input(k) for k in inputs.keys()])
    for name, (src, pin) in inputs.items():
        assert L.connect_material_expressions(src, pin, ex, name), f"Wire failed {desc}.{name}"
    return ex


def mk_scalar(mat, pname: str, default: float, x: int, y: int):
    sp = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, x, y)
    sp.set_editor_property("parameter_name", pname)
    sp.set_editor_property("default_value", float(default))
    return sp


def finalize_mat(mat, name: str):
    L.recompile_material(mat)
    assert E.save_asset(f"{MAT_DST}/{name}", only_if_is_dirty=False), f"Save failed {name}"
    print(f"SAVED_MAT {MAT_DST}/{name}")


def build_crosshair_mat():
    mat = ensure_material("M_DE50_GoldCrosshair", use_ism=False)
    c_uv = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -520, -60)
    c_time = L.create_material_expression(mat, u.MaterialExpressionTime, -520, 40)
    p_fade = mk_scalar(mat, "Fade", 1.0, -520, 140)
    p_int  = mk_scalar(mat, "InterestLevel", 0.0, -520, 240)
    p_pop  = mk_scalar(mat, "PulsePop", 0.0, -520, 340)

    HLSL = """
float r = saturate(UV.x);
float tier = saturate(UV.y);
float lvl = saturate(InterestLevel);
float pulse = 0.88 + 0.12 * sin(T * (4.2 + lvl * 8.0) - r * 5.0);
float glint = 0.92 + 0.08 * sin(T * 10.0 + r * 12.0);
// ACES-calibrated zero-blue 24K sovereign gold (reads rich royal gold, hot center pinpoint!)
float3 goldDeep = float3(1.00, 0.38, 0.003);
float3 goldRich = float3(1.00, 0.56, 0.012);
float3 goldHot  = float3(1.00, 0.78, 0.080);
float centerCore = smoothstep(0.84, 1.0, tier);
float3 col = lerp(goldDeep, goldRich, saturate(tier * 0.75 + lvl * 0.25));
col = lerp(col, goldHot, saturate(centerCore * 0.85 + PulsePop * 0.45));
float power = (2.4 + tier * 1.8 + centerCore * 2.4 + lvl * 1.9 + PulsePop * 3.2) * pulse * glint * saturate(Fade);
return col * power;
""".strip()

    ex = create_custom(
        mat, "GoldCrosshairEmit", HLSL,
        {"UV": (c_uv, ""), "T": (c_time, ""), "Fade": (p_fade, ""), "InterestLevel": (p_int, ""), "PulsePop": (p_pop, "")},
        3, 40, 0,
    )
    L.connect_material_property(ex, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    finalize_mat(mat, "M_DE50_GoldCrosshair")
    return mat


def build_pillar_mat():
    mat = ensure_material("M_DE50_GoldPillar", use_ism=False)
    c_uv   = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -560, -120)
    c_time = L.create_material_expression(mat, u.MaterialExpressionTime, -560, -20)
    c_cam  = L.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, -560, 80)
    c_nrm  = L.create_material_expression(mat, u.MaterialExpressionPixelNormalWS, -560, 180)
    p_fade = mk_scalar(mat, "PillarFade", 1.0, -560, 280)
    p_core = mk_scalar(mat, "CoreBoost", 0.0, -560, 380)
    p_int  = mk_scalar(mat, "InterestLevel", 0.5, -560, 480)

    HLSL = """
float u = UV.x;
float v = saturate(UV.y);
// Soft silhouette edge via facing ratio (zero hard cylinder edges!)
float facing = saturate(abs(dot(normalize(Nrm), normalize(Cam))));
float edgeSoft = pow(facing, lerp(1.55, 1.15, saturate(CoreBoost)));
// Smooth bottom anchor + long heavenly top feather
float vBot = smoothstep(0.0, 0.06, v);
float vTop = pow(saturate(1.0 - v), 1.35);
// Animated upward-scrolling fluted sovereign gold sun-shaft streaks
float ray1 = 0.55 + 0.45 * sin(u * 6.2831853 * 12.0 + T * 2.2 - v * 7.5);
float ray2 = 0.62 + 0.38 * sin(u * 6.2831853 * 5.0 - T * 3.1 + v * 4.2);
float surge = 0.85 + 0.15 * sin(v * 18.0 - T * 16.0);
float flutes = lerp(ray1 * ray2, 1.0, saturate(CoreBoost) * 0.65);
float3 outerGold = float3(1.00, 0.42, 0.005);
float3 innerGold = float3(1.00, 0.74, 0.070);
float3 col = lerp(outerGold, innerGold, saturate(CoreBoost * 0.78 + (1.0 - v) * 0.28 * facing));
float strength = lerp(3.6, 8.2, saturate(CoreBoost)) * (1.0 + saturate(InterestLevel) * 0.45);
return col * (edgeSoft * vBot * vTop * flutes * surge * strength * saturate(PillarFade));
""".strip()

    ex = create_custom(
        mat, "GoldPillarEmit", HLSL,
        {
            "UV": (c_uv, ""), "T": (c_time, ""), "Cam": (c_cam, ""), "Nrm": (c_nrm, ""),
            "PillarFade": (p_fade, ""), "CoreBoost": (p_core, ""), "InterestLevel": (p_int, ""),
        },
        3, 60, 0,
    )
    L.connect_material_property(ex, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    finalize_mat(mat, "M_DE50_GoldPillar")
    return mat


def build_shock_ring_mat():
    mat = ensure_material("M_DE50_GoldShockRing", use_ism=False)
    c_uv   = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -520, -60)
    c_time = L.create_material_expression(mat, u.MaterialExpressionTime, -520, 40)
    p_fade = mk_scalar(mat, "RingFade", 1.0, -520, 140)
    p_int  = mk_scalar(mat, "InterestLevel", 0.5, -520, 240)

    HLSL = """
float u = UV.x;
float v = saturate(UV.y);
// Razor blazing sovereign gold shock crest + molten amber trailing wake
float crest = exp(-pow((v - 0.76) / 0.085, 2.0));
float trail = smoothstep(0.05, 0.62, v) * (1.0 - smoothstep(0.76, 0.98, v));
float flares = 0.70 + 0.30 * sin(u * 6.2831853 * 16.0 + T * 5.0) * sin(u * 6.2831853 * 7.0 - T * 3.0);
float3 colTrail = float3(1.00, 0.34, 0.002);
float3 colCrest = float3(1.00, 0.72, 0.045);
float3 col = lerp(colTrail, colCrest, saturate(crest * 1.15));
float mask = (crest * 1.55 + trail * 0.48) * flares;
float power = (4.2 + saturate(InterestLevel) * 2.6) * saturate(RingFade);
return col * (mask * power);
""".strip()

    ex = create_custom(
        mat, "GoldShockRingEmit", HLSL,
        {"UV": (c_uv, ""), "T": (c_time, ""), "RingFade": (p_fade, ""), "InterestLevel": (p_int, "")},
        3, 40, 0,
    )
    L.connect_material_property(ex, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    finalize_mat(mat, "M_DE50_GoldShockRing")
    return mat


def build_core_mat():
    mat = ensure_material("M_DE50_GoldCore", use_ism=False)
    c_time = L.create_material_expression(mat, u.MaterialExpressionTime, -540, -100)
    c_cam  = L.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, -540, 0)
    c_nrm  = L.create_material_expression(mat, u.MaterialExpressionPixelNormalWS, -540, 100)
    p_fade = mk_scalar(mat, "CoreFade", 1.0, -540, 200)
    p_pow  = mk_scalar(mat, "CorePower", 10.0, -540, 300)

    HLSL = """
float facing = saturate(abs(dot(normalize(Nrm), normalize(Cam))));
float fresnel = pow(1.0 - facing, 2.2);
float center = pow(facing, 1.8);
float flicker = 0.90 + 0.10 * sin(T * 18.0);
float3 rimCol = float3(1.00, 0.36, 0.003);
float3 midCol = float3(1.00, 0.74, 0.055);
float3 col = lerp(rimCol, midCol, saturate(center * 1.15));
float mask = saturate(center * 0.85 + fresnel * 1.15);
return col * (mask * CorePower * 0.55 * flicker * saturate(CoreFade));
""".strip()

    ex = create_custom(
        mat, "GoldCoreEmit", HLSL,
        {"T": (c_time, ""), "Cam": (c_cam, ""), "Nrm": (c_nrm, ""), "CoreFade": (p_fade, ""), "CorePower": (p_pow, "")},
        3, 60, 0,
    )
    L.connect_material_property(ex, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    finalize_mat(mat, "M_DE50_GoldCore")
    return mat


def build_spark_mat():
    mat = ensure_material("M_DE50_GoldSpark", use_ism=True)
    c_uv   = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -560, -100)
    c_time = L.create_material_expression(mat, u.MaterialExpressionTime, -560, 0)
    c_cd0  = L.create_material_expression(mat, u.MaterialExpressionPerInstanceCustomData, -560, 120)
    c_cd0.set_editor_property("data_index", 0)
    c_cd0.set_editor_property("const_default_value", 1.0)
    c_cd1  = L.create_material_expression(mat, u.MaterialExpressionPerInstanceCustomData, -560, 240)
    c_cd1.set_editor_property("data_index", 1)
    c_cd1.set_editor_property("const_default_value", 0.5)

    HLSL = """
float u = saturate(UV.x);
float fade = saturate(InstFade);
float hot  = saturate(InstHot);
// Rich 24K liquid gold sparks/motes under ACES Filmic (zero-blue amber body -> bright champagne gold tip!)
float tip = smoothstep(0.15, 0.90, u);
float twinkle = 0.80 + 0.20 * sin(T * 13.0 + hot * 19.0 + UV.y * 6.28318);
float3 emberGold = float3(1.00, 0.36, 0.002);
float3 brightGold = float3(1.00, 0.72, 0.045);
float3 col = lerp(emberGold, brightGold, saturate(hot * 0.52 + tip * 0.40));
float power = (2.8 + hot * 4.2) * (0.50 + 0.50 * tip) * twinkle * fade;
return col * power;
""".strip()

    ex = create_custom(
        mat, "GoldSparkEmit", HLSL,
        {"UV": (c_uv, ""), "T": (c_time, ""), "InstFade": (c_cd0, ""), "InstHot": (c_cd1, "")},
        3, 60, 0,
    )
    L.connect_material_property(ex, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    finalize_mat(mat, "M_DE50_GoldSpark")
    return mat


def main():
    m_cross = build_crosshair_mat()
    m_pil   = build_pillar_mat()
    m_ring  = build_shock_ring_mat()
    m_core  = build_core_mat()
    m_spark = build_spark_mat()

    pairs = [
        ("SM_DE50_GoldCrosshair", m_cross),
        ("SM_DE50_GoldPillar",    m_pil),
        ("SM_DE50_GoldShockRing", m_ring),
        ("SM_DE50_GoldCore",      m_core),
        ("SM_DE50_GoldSpark",     m_spark),
    ]
    for mesh_name, mat in pairs:
        sm = import_vfx_mesh(mesh_name)
        sm.set_material(0, mat)
        assert E.save_asset(f"{MESH_DST}/{mesh_name}", only_if_is_dirty=False), f"Save failed {mesh_name}"
        print(f"BOUND_AND_SAVED {MESH_DST}/{mesh_name} -> {mat.get_name()}")

    print("ALL_GOLDEN_BULLET_VFX_ASSETS_IMPORTED_OK")


if __name__ == "__main__":
    main()
