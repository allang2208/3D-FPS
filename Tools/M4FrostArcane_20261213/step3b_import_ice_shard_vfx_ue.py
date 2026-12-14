"""
UE 5.8 Headless Import & SM6 Shader Builder for M4A1 Frost Arcane Ice Shard Projectile VFX:
  - /Game/Weapons/M4/FrostArcane_20261213/VFX/SM_M4Frost_IceShard      (Non-Nanite, NoCollision, +X forward)
  - /Game/Weapons/M4/FrostArcane_20261213/VFX/SM_M4Frost_IceShardTrail (Non-Nanite, NoCollision, -X trailing wake)
  - /Game/Weapons/M4/FrostArcane_20261213/VFX/M_M4Frost_IceShard       (SM6 pale-blue fluorescent faceted ice crystal)
  - /Game/Weapons/M4/FrostArcane_20261213/VFX/M_M4Frost_IceShardTrail  (SM6 additive pale-blue ballistic trajectory trail)

Reuses existing /Game/Weapons/M4/FrostArcane_20261213/Textures/T_M4Frost_Crystal_Fracture (ZERO extra texture VRAM!).
Run via:
  UnrealEditor-Cmd.exe D:\FPS3D\FPSGAME\FPSGAME.uproject -NullRHI -NoSound -Unattended -NoSplash -NoLoadStartupPackages -ExecutePythonScript=D:\FPS3D\FPSGAME\Tools\M4FrostArcane_20261213\step3b_import_ice_shard_vfx_ue.py
"""

import os
import sys
import unreal as u

VFX_GAME = "/Game/Weapons/M4/FrostArcane_20261213/VFX"
TEX_FRACTURE = "/Game/Weapons/M4/FrostArcane_20261213/Textures/T_M4Frost_Crystal_Fracture.T_M4Frost_Crystal_Fracture"
FBX_DIR = r"F:\FPSGAMEData\ArtProduction\M4FrostArcane_20261213\VFX"
REV_TAG = "M4Frost_IceShard_V2_20261213"

E = u.EditorAssetLibrary
L = u.MaterialEditingLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
SL = u.EditorStaticMeshLibrary if hasattr(u, "EditorStaticMeshLibrary") else None


def wire(src, src_pin, dst, dst_pin):
    L.connect_material_expressions(src, src_pin, dst, dst_pin)


def persist(asset):
    u.EditorAssetLibrary.save_loaded_asset(asset, only_if_is_dirty=False)


def get_or_create_mat(dest_path: str, mat_name: str) -> u.Material:
    full = f"{dest_path}/{mat_name}"
    if E.does_asset_exist(full):
        mat = E.load_asset(full)
        L.delete_all_material_expressions(mat)
    else:
        factory = u.MaterialFactoryNew()
        mat = AT.create_asset(mat_name, dest_path, u.Material, factory)
    assert isinstance(mat, u.Material), f"Failed creating material {full}"
    return mat


def import_static_mesh(fbx_path: str, asset_name: str) -> u.StaticMesh:
    assert os.path.isfile(fbx_path), f"Missing FBX: {fbx_path}"
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

    full = f"{VFX_GAME}/{asset_name}"
    if E.does_asset_exist(full):
        E.delete_asset(full)

    task = u.AssetImportTask()
    task.set_editor_property("automated", True)
    task.set_editor_property("destination_path", VFX_GAME)
    task.set_editor_property("destination_name", asset_name)
    task.set_editor_property("filename", fbx_path)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)

    opts = u.FbxImportUI()
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_as_skeletal", False)
    opts.set_editor_property("mesh_type_to_import", u.FBXImportType.FBXIT_STATIC_MESH)
    sm_data = opts.static_mesh_import_data
    sm_data.set_editor_property("combine_meshes", True)
    sm_data.set_editor_property("auto_generate_collision", False)
    sm_data.set_editor_property("import_uniform_scale", 1.0)
    sm_data.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    sm_data.set_editor_property("build_nanite", False)
    task.set_editor_property("options", opts)

    AT.import_asset_tasks([task])

    full = f"{VFX_GAME}/{asset_name}"
    sm = E.load_asset(full)
    assert isinstance(sm, u.StaticMesh), f"Failed importing StaticMesh: {full}"

    # Enforce Non-Nanite & NoCollision (VFX projectile geometry)
    try:
        nanite = sm.get_editor_property("nanite_settings")
        nanite.set_editor_property("enabled", False)
        sm.set_editor_property("nanite_settings", nanite)
    except Exception as ex:
        u.log_warning(f"nanite_settings note on {asset_name}: {ex}")

    try:
        sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
        sm_sub.remove_collisions(sm)
    except Exception:
        if SL:
            try:
                SL.remove_collisions(sm)
            except Exception:
                pass

    b = sm.get_bounding_box()
    mn, mx = b.min, b.max
    tris = 0
    try:
        sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
        tris = sm_sub.get_number_triangles(sm, 0)
    except Exception:
        pass
    u.log(
        f"IMPORTED_VFX_SM: {asset_name} bbox X=[{mn.x:.2f},{mx.x:.2f}] "
        f"Y=[{mn.y:.2f},{mx.y:.2f}] Z=[{mn.z:.2f},{mx.z:.2f}] cm tris={tris}"
    )
    return sm


def build_ice_shard_material(fracture_tex: u.Texture2D) -> u.Material:
    """
    SM6 Opaque Pale-Blue Fluorescent Faceted Ice Crystal Shader (TwoSided=False, Instanced-Static-Mesh safe).
    Uses native MaterialExpressionFresnel (world-normal safe on faceted hard-edge crystal planes!)
    for unmistakable pale-blue fluorescence, frosty white-cyan spearhead tip, internal sapphire crystal
    fracture veins, and EyeAdaptationInverse calibration.
    """
    hlsl = """
    float fres = saturate(FresIn);

    // Dual-scale internal crystal fracture sampling (reuses T_M4Frost_Crystal_Fracture)
    float2 uvMain = UV0 * float2(2.2, 2.2);
    float2 uvShim = UV0 * float2(3.4, 3.4) + float2(-Time * 0.85, Time * 0.35);
    float f1 = Texture2DSample(TexFrac, TexFracSampler, uvMain).r;
    float f2 = Texture2DSample(TexFrac, TexFracSampler, uvShim).r;
    float veins = saturate(f1 * 0.72 + f2 * 0.58);
    float sparkle = pow(saturate(f1 * f2 * 2.4), 2.0);

    // Tip-to-tail glacial crystal gradient (UV0.x = 0 at razor spearhead tip, 1 at tapered tail)
    float tipHot = pow(saturate(1.0 - UV0.x), 1.45);
    float coreBand = smoothstep(0.04, 0.36, UV0.x) * (1.0 - smoothstep(0.58, 0.96, UV0.x));

    float3 deepGlacier = float3(0.015, 0.24, 0.85);
    float3 paleIceBlue = float3(0.08,  0.72, 1.00);
    float3 frostWhite  = float3(0.38,  0.92, 1.00);

    float3 baseCol = lerp(deepGlacier, paleIceBlue, saturate(0.35 + 0.45 * veins + 0.30 * tipHot));
    baseCol = lerp(baseCol, frostWhite, saturate(tipHot * 0.42 + fres * 0.45));

    // Vivid ACES-safe electric pale-blue fluorescence (rich blue halo + sparkling crystal fracture veins, bright from every tumble angle!)
    float pulse = 0.92 + 0.08 * sin(Time * 11.0 - UV0.x * 7.5);
    float3 fluorBody = float3(0.035, 0.58, 1.00);
    float3 fluorEdge = float3(0.24,  0.90, 1.00);
    float3 fluorCol  = lerp(fluorBody, fluorEdge, saturate(fres * 0.78 + tipHot * 0.50 + sparkle * 0.50));
    float fluorMask  = 0.62 + 1.85 * fres + 0.90 * veins * (0.55 + 0.45 * coreBand) + 0.72 * tipHot + 1.15 * sparkle;

    Emissive = fluorCol * fluorMask * 3.45 * pulse * max(0.0, GlowBoost) * EyeInv;
    RoughOut = lerp(0.06, 0.18, saturate(1.0 - veins * 0.75));
    return baseCol;
    """

    mat = get_or_create_mat(VFX_GAME, "M_M4Frost_IceShard")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", False)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -980, -140)
    uv0.set_editor_property("coordinate_index", 0)
    fres_node = L.create_material_expression(mat, u.MaterialExpressionFresnel, -980, -40)
    fres_node.set_editor_property("exponent", 2.15)
    fres_node.set_editor_property("base_reflect_fraction", 0.10)
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -980, 50)
    n_glow = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -980, 130)
    n_glow.set_editor_property("parameter_name", "GlowBoost")
    n_glow.set_editor_property("default_value", 1.0)
    n_eye = L.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -1160, 210)
    n_eclamp = L.create_material_expression(mat, u.MaterialExpressionClamp, -980, 210)
    n_eclamp.set_editor_property("min_default", 0.45)
    n_eclamp.set_editor_property("max_default", 2.40)
    wire(n_eye, "", n_eclamp, "")

    tex_obj = L.create_material_expression(mat, u.MaterialExpressionTextureObjectParameter, -980, 310)
    tex_obj.set_editor_property("parameter_name", "TexFrac")
    tex_obj.set_editor_property("texture", fracture_tex)
    tex_obj.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

    custom = L.create_material_expression(mat, u.MaterialExpressionCustom, -420, 20)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", "M4Frost_IceShardCrystalFluor")
    custom.set_editor_property("code", hlsl)
    c_in = []
    for nm in ("UV0", "FresIn", "Time", "GlowBoost", "EyeInv", "TexFrac"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        c_in.append(ci)
    custom.set_editor_property("inputs", c_in)
    co1 = u.CustomOutput()
    co1.set_editor_property("output_name", "Emissive")
    co1.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    co2 = u.CustomOutput()
    co2.set_editor_property("output_name", "RoughOut")
    co2.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    custom.set_editor_property("additional_outputs", [co1, co2])

    wire(uv0, "", custom, "UV0")
    wire(fres_node, "", custom, "FresIn")
    wire(t_node, "", custom, "Time")
    wire(n_glow, "", custom, "GlowBoost")
    wire(n_eclamp, "", custom, "EyeInv")
    wire(tex_obj, "", custom, "TexFrac")

    n_met = L.create_material_expression(mat, u.MaterialExpressionConstant, -160, 120)
    n_met.set_editor_property("r", 0.06)
    n_spec = L.create_material_expression(mat, u.MaterialExpressionConstant, -160, 190)
    n_spec.set_editor_property("r", 0.92)

    L.connect_material_property(custom, "", u.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(n_met, "", u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(n_spec, "", u.MaterialProperty.MP_SPECULAR)
    L.connect_material_property(custom, "RoughOut", u.MaterialProperty.MP_ROUGHNESS)
    L.connect_material_property(custom, "Emissive", u.MaterialProperty.MP_EMISSIVE_COLOR)

    L.recompile_material(mat)
    E.set_metadata_tag(mat, "M4FrostRev", REV_TAG)
    persist(mat)
    u.log("BUILT_M4FROST_ICESHARD_MAT: M_M4Frost_IceShard")
    return mat


def build_ice_shard_trail_material(fracture_tex: u.Texture2D) -> u.Material:
    """
    SM6 Additive Unlit Pale-Blue Fluorescent Ballistic Trajectory Ribbon (TwoSided=True).
    Connects BOTH MP_EMISSIVE_COLOR and MP_OPACITY (per UE additive translucent contract).
    """
    hlsl = """
    // UV0.x: 0=shard core head -> 1=feathered trailing tail
    // UV0.y: 0=outer blade edge, 0.5=center trajectory axis, 1=outer blade edge
    float distAxis = abs(UV0.y * 2.0 - 1.0);
    float coreLine = pow(saturate(1.0 - distAxis), 3.1);
    float midGlow  = pow(saturate(1.0 - distAxis), 1.55);
    float outerWis = pow(saturate(1.0 - distAxis), 0.95);

    // Smooth ballistic envelope: tight lock at shard waist, long graceful fading wake
    float headIn  = smoothstep(0.0, 0.045, UV0.x);
    float tailOut = pow(saturate(1.0 - UV0.x), 1.45);
    float env     = headIn * tailOut;

    // Fast backward-streaming pale-blue frost filaments & crystalline sparkle wake
    float2 uvFlow1 = float2(UV0.x * 2.8 - Time * 4.4, UV0.y * 1.6);
    float2 uvFlow2 = float2(UV0.x * 5.2 - Time * 7.2, UV0.y * 2.4 + 0.37);
    float s1 = Texture2DSample(TexFrac, TexFracSampler, uvFlow1).r;
    float s2 = Texture2DSample(TexFrac, TexFracSampler, uvFlow2).r;
    float wisps = saturate(0.45 + 0.72 * s1 + 0.42 * s2);
    float motes = pow(saturate(s1 * s2 * 2.4), 2.5) * smoothstep(0.08, 0.55, UV0.x);

    float intensity = (coreLine * 1.45 + midGlow * 0.68 * wisps + outerWis * 0.24 * s1 + motes * 1.35) * env;
    float alpha = saturate(intensity * saturate(TrailAlpha));

    float3 haloBlue  = float3(0.03, 0.46, 1.00);
    float3 paleFluor = float3(0.12, 0.80, 1.00);
    float3 whiteCyan = float3(0.42, 0.94, 1.00);

    float3 col = lerp(haloBlue, paleFluor, saturate(midGlow * 0.85 + 0.22));
    col = lerp(col, whiteCyan, saturate(coreLine * 0.72 + motes * 0.65));

    OpacityOut = alpha;
    return col * intensity * 4.20 * saturate(TrailAlpha) * max(0.0, GlowBoost) * EyeInv;
    """

    mat = get_or_create_mat(VFX_GAME, "M_M4Frost_IceShardTrail")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_nanite", False)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -980, -140)
    uv0.set_editor_property("coordinate_index", 0)
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -980, -40)
    n_alpha = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -980, 40)
    n_alpha.set_editor_property("parameter_name", "TrailAlpha")
    n_alpha.set_editor_property("default_value", 1.0)
    n_glow = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -980, 120)
    n_glow.set_editor_property("parameter_name", "GlowBoost")
    n_glow.set_editor_property("default_value", 1.0)
    n_eye = L.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -1160, 200)
    n_eclamp = L.create_material_expression(mat, u.MaterialExpressionClamp, -980, 200)
    n_eclamp.set_editor_property("min_default", 0.45)
    n_eclamp.set_editor_property("max_default", 2.40)
    wire(n_eye, "", n_eclamp, "")

    tex_obj = L.create_material_expression(mat, u.MaterialExpressionTextureObjectParameter, -980, 300)
    tex_obj.set_editor_property("parameter_name", "TexFrac")
    tex_obj.set_editor_property("texture", fracture_tex)
    tex_obj.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

    custom = L.create_material_expression(mat, u.MaterialExpressionCustom, -420, 20)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", "M4Frost_IceShardTrailFluor")
    custom.set_editor_property("code", hlsl)
    c_in = []
    for nm in ("UV0", "Time", "TrailAlpha", "GlowBoost", "EyeInv", "TexFrac"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        c_in.append(ci)
    custom.set_editor_property("inputs", c_in)
    co = u.CustomOutput()
    co.set_editor_property("output_name", "OpacityOut")
    co.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    custom.set_editor_property("additional_outputs", [co])

    wire(uv0, "", custom, "UV0")
    wire(t_node, "", custom, "Time")
    wire(n_alpha, "", custom, "TrailAlpha")
    wire(n_glow, "", custom, "GlowBoost")
    wire(n_eclamp, "", custom, "EyeInv")
    wire(tex_obj, "", custom, "TexFrac")

    L.connect_material_property(custom, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.connect_material_property(custom, "OpacityOut", u.MaterialProperty.MP_OPACITY)

    L.recompile_material(mat)
    E.set_metadata_tag(mat, "M4FrostRev", REV_TAG)
    persist(mat)
    u.log("BUILT_M4FROST_ICESHARD_TRAIL_MAT: M_M4Frost_IceShardTrail")
    return mat


def build_impact_burst_material(fracture_tex: u.Texture2D) -> u.Material:
    """
    SM6 Additive Unlit Frost Shatter Shockwave Ring + Radial Crystal Starburst Crack Flash (TwoSided=True).
    Used on both hard-surface (aligned to HitNormal) and enemy-hit shatter impacts (ZERO new textures!).
    """
    hlsl = """
    float2 p = (UV0 - 0.5) * 2.0;
    float r = length(p);
    float ang = atan2(p.y, p.x);

    float prog = saturate(Progress);
    float ringR = lerp(0.14, 0.88, sqrt(prog));
    float ringW = lerp(0.18, 0.055, prog);
    float ring = exp(-pow((r - ringR) / max(0.02, ringW), 2.0));

    // Radial jagged frost crystal fracture spikes & crystalline rime veins
    float rays1 = pow(saturate(0.5 + 0.5 * cos(ang * 7.0 + Seed * 2.1)), 5.0);
    float rays2 = pow(saturate(0.5 + 0.5 * cos(ang * 13.0 - Seed * 1.4 + r * 3.0)), 6.0);
    float2 fracUV = UV0 * 2.4 + float2(Seed * 0.13, -Seed * 0.09);
    float fTex = Texture2DSample(TexFrac, TexFracSampler, fracUV).g;

    float starMask = (rays1 * 0.85 + rays2 * 0.55) * smoothstep(0.95, 0.12, r) * (0.45 + 0.85 * fTex);
    float coreFlash = exp(-r * r * lerp(5.5, 16.0, prog)) * pow(1.0 - prog, 1.35);
    float rimeCracks = fTex * smoothstep(0.92, 0.20, r) * (1.0 - smoothstep(0.0, 0.08, r)) * 0.72;
    float outerCut = smoothstep(1.0, 0.78, r);

    float intensity = (ring * 1.35 + starMask * 1.10 + coreFlash * 1.85 + rimeCracks * 0.80) * outerCut;
    float alpha = saturate(intensity * saturate(BurstAlpha));

    float3 deepBlue = float3(0.02, 0.42, 1.00);
    float3 icyCyan  = float3(0.10, 0.80, 1.00);
    float3 hotFrost = float3(0.42, 0.94, 1.00);

    float3 col = lerp(deepBlue, icyCyan, saturate(ring * 0.75 + rimeCracks * 0.65));
    col = lerp(col, hotFrost, saturate(coreFlash * 0.85 + starMask * 0.45));

    OpacityOut = alpha;
    return col * intensity * 4.80 * saturate(BurstAlpha) * max(0.0, GlowBoost) * EyeInv;
    """

    mat = get_or_create_mat(VFX_GAME, "M_M4Frost_ImpactBurst")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_nanite", False)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -980, -140)
    uv0.set_editor_property("coordinate_index", 0)
    n_prog = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -980, -40)
    n_prog.set_editor_property("parameter_name", "Progress")
    n_prog.set_editor_property("default_value", 0.25)
    n_alpha = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -980, 40)
    n_alpha.set_editor_property("parameter_name", "BurstAlpha")
    n_alpha.set_editor_property("default_value", 1.0)
    n_glow = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -980, 120)
    n_glow.set_editor_property("parameter_name", "GlowBoost")
    n_glow.set_editor_property("default_value", 1.0)
    n_seed = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -980, 200)
    n_seed.set_editor_property("parameter_name", "Seed")
    n_seed.set_editor_property("default_value", 1.7)
    n_eye = L.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -1160, 280)
    n_eclamp = L.create_material_expression(mat, u.MaterialExpressionClamp, -980, 280)
    n_eclamp.set_editor_property("min_default", 0.45)
    n_eclamp.set_editor_property("max_default", 2.40)
    wire(n_eye, "", n_eclamp, "")

    tex_obj = L.create_material_expression(mat, u.MaterialExpressionTextureObjectParameter, -980, 380)
    tex_obj.set_editor_property("parameter_name", "TexFrac")
    tex_obj.set_editor_property("texture", fracture_tex)
    tex_obj.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

    custom = L.create_material_expression(mat, u.MaterialExpressionCustom, -420, 20)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", "M4Frost_ImpactBurstRing")
    custom.set_editor_property("code", hlsl)
    c_in = []
    for nm in ("UV0", "Progress", "BurstAlpha", "GlowBoost", "Seed", "EyeInv", "TexFrac"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        c_in.append(ci)
    custom.set_editor_property("inputs", c_in)
    co = u.CustomOutput()
    co.set_editor_property("output_name", "OpacityOut")
    co.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    custom.set_editor_property("additional_outputs", [co])

    wire(uv0, "", custom, "UV0")
    wire(n_prog, "", custom, "Progress")
    wire(n_alpha, "", custom, "BurstAlpha")
    wire(n_glow, "", custom, "GlowBoost")
    wire(n_seed, "", custom, "Seed")
    wire(n_eclamp, "", custom, "EyeInv")
    wire(tex_obj, "", custom, "TexFrac")

    L.connect_material_property(custom, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.connect_material_property(custom, "OpacityOut", u.MaterialProperty.MP_OPACITY)

    L.recompile_material(mat)
    E.set_metadata_tag(mat, "M4FrostRev", REV_TAG)
    persist(mat)
    u.log("BUILT_M4FROST_IMPACT_BURST_MAT: M_M4Frost_ImpactBurst")
    return mat


def main():
    fracture_tex = u.load_object(None, TEX_FRACTURE)
    assert isinstance(fracture_tex, u.Texture2D), f"Missing required texture: {TEX_FRACTURE}"

    mat_shard = build_ice_shard_material(fracture_tex)
    mat_trail = build_ice_shard_trail_material(fracture_tex)
    build_impact_burst_material(fracture_tex)

    sm_shard = import_static_mesh(os.path.join(FBX_DIR, "SM_M4Frost_IceShard.fbx"), "SM_M4Frost_IceShard")
    sm_trail = import_static_mesh(os.path.join(FBX_DIR, "SM_M4Frost_IceShardTrail.fbx"), "SM_M4Frost_IceShardTrail")

    # Assign our SM6 shaders directly onto slot 0 so defaults match everywhere (including ISM & QA)
    sm_shard.set_material(0, mat_shard)
    E.set_metadata_tag(sm_shard, "M4FrostRev", REV_TAG)
    persist(sm_shard)

    sm_trail.set_material(0, mat_trail)
    E.set_metadata_tag(sm_trail, "M4FrostRev", REV_TAG)
    persist(sm_trail)

    # Verify exact centimeter bounds & axis alignment (+X forward on shard, -X trailing on trail!)
    bs = sm_shard.get_bounding_box()
    bt = sm_trail.get_bounding_box()
    shard_len = bs.max.x - bs.min.x
    trail_len = bt.max.x - bt.min.x
    assert 18.0 < shard_len < 35.0, f"Shard X span unexpected (must be ~25 cm): {bs.min}..{bs.max}"
    assert -105.0 < bt.min.x < -90.0 and 0.0 < bt.max.x < 8.0 and 95.0 < trail_len < 110.0, f"Trail -X span unexpected (must be ~102 cm): {bt.min}..{bt.max}"
    u.log("M4FROST_ICESHARD_VFX_IMPORT_OK")


if __name__ == "__main__":
    main()
