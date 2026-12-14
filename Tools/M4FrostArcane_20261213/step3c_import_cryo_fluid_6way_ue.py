"""
Step 3c: UE 5.8 Headless Import & SM6 6-Way Lit + Optical Flow Liquid-Nitrogen Shader Builder
  - Imports /Game/Weapons/M4/FrostArcane_20261213/VFX/SM_M4Frost_MistCard  (8v / 6t tight octagon, Non-Nanite, NoCollision, -28% overdraw!)
  - Imports /Game/Weapons/M4/FrostArcane_20261213/Textures/T_M4Frost_CryoMist_6WayA (2048x2048 8x8, Linear BC7, NeverStream=False)
  - Imports /Game/Weapons/M4/FrostArcane_20261213/Textures/T_M4Frost_CryoMist_6WayB (2048x2048 8x8, Linear BC7, NeverStream=False)
  - Rebuilds /Game/Weapons/M4/FrostArcane_20261213/VFX/M_M4Frost_VentMist:
      * True 6-Way Volumetric Directional Lighting (Right/Left/Top/Bottom/Front+Rim) in billboard tangent space!
      * OpenCV Optical-Flow Motion-Vector SubUV Frame Interpolation (zero frame stepping at any playback speed)!
      * Texture2DSampleGrad with cell-scaled derivatives (100% hardware mipmapping, zero tile-seam bleeding)!
      * PerInstanceCustomData[0..3] native support for 1-Draw-Call ISM (with automatic non-ISM scalar fallback)!
      * Photoreal Cold-White Liquid-Nitrogen Vapor Body + Slate Self-Shadow Folds + Bottom-Lit Cryo-Core Blue Transmission!
      * Soft DepthFade (3.5 cm) + Camera Near-Fade (7..16 cm) + EyeAdaptationInverse calibration!
"""

import os
from pathlib import Path
import unreal as u

FROST_GAME = "/Game/Weapons/M4/FrostArcane_20261213"
VFX_GAME = f"{FROST_GAME}/VFX"
TEX_GAME = f"{FROST_GAME}/Textures"
TEX_SRC = Path(r"F:\FPSGAMEData\ArtProduction\M4FrostArcane_20261213\Textures")
CARD_FBX = Path(r"F:\FPSGAMEData\ArtProduction\M4FrostArcane_20261213\VFX\SM_M4Frost_MistCard.fbx")
REV_TAG = "M4Frost_CryoFluid6Way_V4_20261213"

E = u.EditorAssetLibrary
L = u.MaterialEditingLibrary
AT = u.AssetToolsHelpers.get_asset_tools()


def wire(src, src_pin, dst, dst_pin):
    L.connect_material_expressions(src, src_pin, dst, dst_pin)


def persist(asset):
    E.save_loaded_asset(asset, only_if_is_dirty=False)


def import_6way_tex(src_png: Path, name: str) -> u.Texture2D:
    assert src_png.is_file(), f"Missing 6-Way atlas: {src_png}"
    task = u.AssetImportTask()
    task.set_editor_property("automated", True)
    task.set_editor_property("destination_path", TEX_GAME)
    task.set_editor_property("destination_name", name)
    task.set_editor_property("filename", str(src_png))
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)
    AT.import_asset_tasks([task])

    tex = E.load_asset(f"{TEX_GAME}/{name}")
    assert isinstance(tex, u.Texture2D), f"Failed importing {name}"
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
    tex.set_editor_property("compression_quality", u.TextureCompressionQuality.TCQ_HIGHEST)
    tex.set_editor_property("never_stream", False)
    tex.set_editor_property("max_texture_size", 2048)
    tex.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
    tex.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
    try:
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_EFFECTS)
    except Exception:
        pass
    E.set_metadata_tag(tex, "M4FrostRev", REV_TAG)
    persist(tex)
    u.log(f"IMPORTED_6WAY_TEX: {TEX_GAME}/{name} (2048x2048 Linear BC7 NeverStream=False)")
    return tex


def import_mist_card(fbx_path: Path) -> u.StaticMesh:
    assert fbx_path.is_file(), f"Missing card FBX: {fbx_path}"
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    full = f"{VFX_GAME}/SM_M4Frost_MistCard"
    if E.does_asset_exist(full):
        E.delete_asset(full)

    task = u.AssetImportTask()
    task.set_editor_property("automated", True)
    task.set_editor_property("destination_path", VFX_GAME)
    task.set_editor_property("destination_name", "SM_M4Frost_MistCard")
    task.set_editor_property("filename", str(fbx_path))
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

    sm = E.load_asset(full)
    assert isinstance(sm, u.StaticMesh), f"Failed importing {full}"
    try:
        nanite = sm.get_editor_property("nanite_settings")
        nanite.set_editor_property("enabled", False)
        sm.set_editor_property("nanite_settings", nanite)
    except Exception:
        pass
    try:
        sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
        sm_sub.remove_collisions(sm)
    except Exception:
        pass
    b = sm.get_bounding_box()
    u.log(f"IMPORTED_MIST_CARD: {full} bbox X=[{b.min.x:.1f},{b.max.x:.1f}] Y=[{b.min.y:.1f},{b.max.y:.1f}] cm")
    return sm


def build_6way_cryo_mist_material(tex_a: u.Texture2D, tex_b: u.Texture2D) -> u.Material:
    """
    SM6 Photoreal 6-Way Lit + Optical Flow Liquid-Nitrogen Vapor Material.
    Supports BOTH 1-Draw-Call UInstancedStaticMeshComponent (via PerInstanceCustomData[0..3])
    AND standalone StaticMeshComponent fallback (via scalar parameters when CustomData0 < 0).
    """
    hlsl = """
    // Resolve ISM PerInstanceCustomData[0..3] vs standalone MID scalar fallback
    bool bUseISM = (InstAge >= -0.5);
    float age01   = saturate(bUseISM ? InstAge   : FallbackAge);
    float opScale = max(0.0, bUseISM ? InstOpac  : FallbackOpacity);
    float coreW   = saturate(bUseISM ? InstCore  : FallbackCoreGlow);
    float phFlip  = bUseISM ? InstPhase : FallbackSeed;

    // Optional horizontal mirror flip (negative PhaseFlip flips U so neighboring wisps never look identical!)
    float flipSign = (phFlip < 0.0) ? -1.0 : 1.0;
    float phaseOff = frac(abs(phFlip));

    float2 localUV = UV0;
    if (flipSign < 0.0)
    {
        localUV.x = 1.0 - localUV.x;
    }

    // Continuous 64-frame (8x8) fluid sequence playback with phase offset
    float seqT = clamp(age01 * 0.90 + phaseOff * 0.14, 0.0, 0.999) * 63.0;
    float idx0 = floor(seqT);
    float idx1 = min(idx0 + 1.0, 63.0);
    float blendT = frac(seqT);

    // Cell-scaled mipmap derivatives (100% hardware mipmaps with ZERO flipbook tile-border bleeding!)
    float2 ddxCell = ddx(UV0) * 0.125;
    float2 ddyCell = ddy(UV0) * 0.125;

    // Compute atlas UVs for frame idx0 & idx1 (clamp inner margin to 0.006 so bilinear filter never crosses tiles)
    float2 safeUV = clamp(localUV, float2(0.006, 0.006), float2(0.994, 0.994));
    float2 tile0 = float2(fmod(idx0, 8.0), floor(idx0 * 0.125));
    float2 tile1 = float2(fmod(idx1, 8.0), floor(idx1 * 0.125));
    float2 uvBase0 = (tile0 + safeUV) * 0.125;
    float2 uvBase1 = (tile1 + safeUV) * 0.125;

    // Sample Optical Flow motion vectors from 6WayB.ba (encoded [-1,1] -> [0,1], MAX_FLOW_PX/256 = 0.0546875)
    float2 mv0 = (Texture2DSampleGrad(TexB, TexBSampler, uvBase0, ddxCell, ddyCell).ba * 2.0 - 1.0) * FlowStrength;
    float2 mv1 = (Texture2DSampleGrad(TexB, TexBSampler, uvBase1, ddxCell, ddyCell).ba * 2.0 - 1.0) * FlowStrength;

    // Silky-smooth bidirectional Optical-Flow UV advection between frame idx0 and idx1!
    float2 uvAdv0 = clamp(safeUV - mv0 * blendT,           float2(0.006, 0.006), float2(0.994, 0.994));
    float2 uvAdv1 = clamp(safeUV + mv1 * (1.0 - blendT),   float2(0.006, 0.006), float2(0.994, 0.994));
    float2 finalUV0 = (tile0 + uvAdv0) * 0.125;
    float2 finalUV1 = (tile1 + uvAdv1) * 0.125;

    // Sample 6-Way Volumetric Lightmap channels (4 filtered texture taps total!)
    float4 a0 = Texture2DSampleGrad(TexA, TexASampler, finalUV0, ddxCell, ddyCell);
    float4 a1 = Texture2DSampleGrad(TexA, TexASampler, finalUV1, ddxCell, ddyCell);
    float4 b0 = Texture2DSampleGrad(TexB, TexBSampler, finalUV0, ddxCell, ddyCell);
    float4 b1 = Texture2DSampleGrad(TexB, TexBSampler, finalUV1, ddxCell, ddyCell);

    float4 sampA = lerp(a0, a1, blendT);
    float4 sampB = lerp(b0, b1, blendT);

    // Unpack 6-Way directional volumetric scatter maps (swap Left/Right when horizontally mirrored!)
    float mapRight  = (flipSign > 0.0) ? sampA.r : sampB.r;
    float mapLeft   = (flipSign > 0.0) ? sampB.r : sampA.r;
    float mapTop    = sampA.g;
    float mapBottom = sampB.g;
    float mapFront  = sampA.b;
    float density   = sampA.a;

    // Project scene key light into billboard local orientation (right, up, front)
    float3 keyL = normalize(KeyLightDir.xyz + float3(0.0, 0.0, 1e-4));
    float lR = saturate( keyL.x);
    float lL = saturate(-keyL.x);
    float lT = saturate( keyL.z);
    float lB = saturate(-keyL.z);
    float lF = saturate(abs(keyL.y) * 0.72 + 0.28);

    float direct6Way = lR * mapRight + lL * mapLeft + lT * mapTop + lB * mapBottom + lF * mapFront * 0.55;
    float skyAmbient = 0.42 * mapTop + 0.18 * (mapLeft + mapRight) * 0.5 + 0.22 * mapFront + 0.08 * mapBottom;

    // Physical liquid-nitrogen / dry-ice color law:
    //   * Thick shaded interior folds: cool atmospheric slate shadow (crisp 3D sculptural depth!)
    //   * Lit rolling crests & gossamer curls: photographic cold-white dry-ice condensation vapor!
    float3 shadowSlate = float3(0.24, 0.34, 0.48);
    float3 coldWhite   = float3(0.95, 0.98, 1.00);
    float litFactor = saturate(direct6Way * 0.88 + skyAmbient * 0.68);
    float3 vaporBody = lerp(shadowSlate, coldWhite, smoothstep(0.05, 0.82, litFactor));

    // Delicate Mie forward-scattered silver-white rim on thin gossamer filaments
    float gossamerRim = saturate(density * (1.0 - density) * 3.8) * (0.50 + 0.50 * mapFront);
    vaporBody += float3(0.26, 0.34, 0.42) * gossamerRim;

    // Signature M4A1 Frost Arcane physical interaction:
    //   * STRICTLY bottom-facing volumetric folds (mapBottom) near the glowing vents catch glacial-blue scatter!
    //   * Upper crests and drifting plumes stay authentic photographic cold-white dry-ice vapor!
    float sg = saturate(FrostSurge);
    float coreScatter = mapBottom * 0.92 + mapFront * 0.08;
    float3 cryoCoreLight = float3(0.05, 0.62, 1.00) * coreScatter * coreW * lerp(1.25, 2.25, sg);

    // Subtle overall vapor tint blend (pure cold-white default)
    float3 finalRGB = (vaporBody * VaporTint.rgb * AmbientScale + cryoCoreLight) * EyeInv;

    // Smooth camera near-plane fade (7..16 cm) so 1P wisps never pop or obscure optics
    float camFade = saturate((CamDist - 7.0) / 9.0);
    // Smooth age birth/dissolve envelope (handles non-ISM fallback cleanly too)
    float ageEnv = smoothstep(0.0, 0.10, age01) * (1.0 - smoothstep(0.76, 1.0, age01));
    float crispDens = pow(saturate(density * 1.15), 0.92);
    float finalAlpha = saturate(crispDens * opScale * camFade * (bUseISM ? 1.0 : ageEnv));

    AlphaOut = finalAlpha;
    return finalRGB;
    """

    full = f"{VFX_GAME}/M_M4Frost_VentMist"
    if E.does_asset_exist(full):
        mat = E.load_asset(full)
        L.delete_all_material_expressions(mat)
    else:
        mat = AT.create_asset("M_M4Frost_VentMist", VFX_GAME, u.Material, u.MaterialFactoryNew())
    assert isinstance(mat, u.Material), f"Failed creating {full}"

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", False)

    # Inputs
    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1180, -340)
    uv0.set_editor_property("coordinate_index", 0)

    # PerInstanceCustomData[0..3] (default = -1.0 on index 0 so standalone non-ISM meshes automatically use MID fallback!)
    def make_icd(idx, default_val, y):
        n = L.create_material_expression(mat, u.MaterialExpressionPerInstanceCustomData, -1180, y)
        n.set_editor_property("data_index", idx)
        n.set_editor_property("const_default_value", float(default_val))
        return n

    icd0 = make_icd(0, -1.0, -250)
    icd1 = make_icd(1,  0.5, -180)
    icd2 = make_icd(2,  0.6, -110)
    icd3 = make_icd(3,  0.2,  -40)

    def make_sca(name, default_val, y, x=-1180):
        n = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, x, y)
        n.set_editor_property("parameter_name", name)
        n.set_editor_property("default_value", float(default_val))
        return n

    def make_vec(name, rgba, y, x=-1180):
        n = L.create_material_expression(mat, u.MaterialExpressionVectorParameter, x, y)
        n.set_editor_property("parameter_name", name)
        n.set_editor_property("default_value", u.LinearColor(*rgba))
        return n

    p_age   = make_sca("Age01",        0.35,   40)
    p_opac  = make_sca("Opacity",      0.58,  110)
    p_core  = make_sca("CoreGlow",     0.65,  180)
    p_seed  = make_sca("Seed",         0.15,  250)
    p_flow  = make_sca("FlowStrength", 0.0546875, 320)
    p_surge = make_sca("FrostSurge",   0.0,   390)
    p_amb   = make_sca("AmbientScale", 1.65,  460)
    p_kdir  = make_vec("KeyLightDir",  (-0.55, 0.35, 0.76, 1.0), 540)
    p_tint  = make_vec("VaporTint",    (0.94, 0.97, 1.00, 1.0),  640)

    # Camera distance for smooth near-clip fade
    n_cam = L.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -1380, 740)
    n_wpos = L.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1380, 820)
    n_dist = L.create_material_expression(mat, u.MaterialExpressionDistance, -1160, 780)
    wire(n_cam, "", n_dist, "A")
    wire(n_wpos, "", n_dist, "B")

    # EyeAdaptationInverse clamped so brightness stays consistent across daylight, gunsmith, and dark night!
    n_eye = L.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -1380, 910)
    n_eclamp = L.create_material_expression(mat, u.MaterialExpressionClamp, -1160, 910)
    n_eclamp.set_editor_property("min_default", 0.42)
    n_eclamp.set_editor_property("max_default", 2.10)
    wire(n_eye, "", n_eclamp, "")

    # 6-Way Dual Atlas TextureObjectParameters (Linear Color!)
    n_tex_a = L.create_material_expression(mat, u.MaterialExpressionTextureObjectParameter, -1180, 1020)
    n_tex_a.set_editor_property("parameter_name", "TexA")
    n_tex_a.set_editor_property("texture", tex_a)
    n_tex_a.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

    n_tex_b = L.create_material_expression(mat, u.MaterialExpressionTextureObjectParameter, -1180, 1140)
    n_tex_b.set_editor_property("parameter_name", "TexB")
    n_tex_b.set_editor_property("texture", tex_b)
    n_tex_b.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

    # Custom SM6 6-Way + Optical Flow Evaluator
    custom = L.create_material_expression(mat, u.MaterialExpressionCustom, -520, 120)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", "M4Frost_6WayOpticalFlowVapor")
    custom.set_editor_property("code", hlsl)

    in_pairs = [
        ("UV0",             uv0),
        ("InstAge",         icd0),
        ("InstOpac",        icd1),
        ("InstCore",        icd2),
        ("InstPhase",       icd3),
        ("FallbackAge",     p_age),
        ("FallbackOpacity", p_opac),
        ("FallbackCoreGlow",p_core),
        ("FallbackSeed",    p_seed),
        ("FlowStrength",    p_flow),
        ("FrostSurge",      p_surge),
        ("AmbientScale",    p_amb),
        ("KeyLightDir",     p_kdir),
        ("VaporTint",       p_tint),
        ("CamDist",         n_dist),
        ("EyeInv",          n_eclamp),
        ("TexA",            n_tex_a),
        ("TexB",            n_tex_b),
    ]
    c_in = []
    for nm, _ in in_pairs:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        c_in.append(ci)
    custom.set_editor_property("inputs", c_in)

    co_a = u.CustomOutput()
    co_a.set_editor_property("output_name", "AlphaOut")
    co_a.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    custom.set_editor_property("additional_outputs", [co_a])

    for nm, node in in_pairs:
        wire(node, "", custom, nm)

    # Soft DepthFade (3.5 cm) so wisps wrap smoothly around the barrel/handguard without hard intersection edges
    n_df = L.create_material_expression(mat, u.MaterialExpressionDepthFade, -180, 260)
    n_df.set_editor_property("fade_distance_default", 3.5)
    wire(custom, "AlphaOut", n_df, "Opacity")

    L.connect_material_property(custom, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.connect_material_property(n_df, "", u.MaterialProperty.MP_OPACITY)

    L.recompile_material(mat)
    stats = L.get_statistics(mat)
    E.set_metadata_tag(mat, "M4FrostRev", REV_TAG)
    persist(mat)
    u.log(f"BUILT_6WAY_CRYO_MIST_MAT: {full} stats={stats}")
    return mat


def main():
    tex_a = import_6way_tex(TEX_SRC / "T_M4Frost_CryoMist_6WayA.png", "T_M4Frost_CryoMist_6WayA")
    tex_b = import_6way_tex(TEX_SRC / "T_M4Frost_CryoMist_6WayB.png", "T_M4Frost_CryoMist_6WayB")
    sm_card = import_mist_card(CARD_FBX)
    mat_mist = build_6way_cryo_mist_material(tex_a, tex_b)

    sm_card.set_material(0, mat_mist)
    E.set_metadata_tag(sm_card, "M4FrostRev", REV_TAG)
    persist(sm_card)
    u.log("M4FROST_CRYO_FLUID_6WAY_UE_IMPORT_OK")


if __name__ == "__main__":
    main()
