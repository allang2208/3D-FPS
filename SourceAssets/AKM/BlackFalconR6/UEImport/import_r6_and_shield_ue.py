"""Headless UE 5.8 import for AKM Black Falcon R6.2 (A762-grade Jewel-Cut Sapphire Crystal + AAA Sci-Fi Full-Screen 1P & 3P Gun Shield).

Upgrades:
  1. T_BF_Crystal_R6_Fracture (1024px 4-channel linear RGBA: caustic / cleavage veins / depth / diamond glints)
  2. M_BF_Crystal_R6: A762 V4.4-grade SM6 3-Stratum Tangent-Space Gemstone Refraction Parallax!
       - Deep midnight-sapphire to royal-sapphire crystal heart (ZERO flat baby-blue plastic!)
       - Crisp glassy diamond specular (Metallic=0.30, Specular=0.68, Roughness=0.08..0.17)
       - Razor-thin internal cleavage veins + pinpoint diamond sparkle + EyeAdaptationInverse [0.38..2.15]
       - Dynamic ShieldCharge + DangerRed (shifts veins/core into fiery crimson-ruby when Gun Shield is critical!)
  3. SM_AKM_BlackFalcon_Exterior (R6.2 6-slot, 4 LODs, 5-row jewel-cut sapphire crystal clusters + titanium clasps)
  4. SM_AKM_GunShield_1P (Full-screen 1P ADS concave tactical visor dome attached to FirstPersonCamera)
     + SM_AKM_GunShield_Arc (Sleek chamfered-octagonal curved 3P/MP world shield attached to AKM WPN_root)
  5. M_AKM_GunShield_Arc (Shared AAA Sci-Fi SM6 Translucent Unlit Shader):
       - 1P Full-Screen Mode (IsFirstPerson=1): ViewportUV curved full-screen visor framing, 78% crystal-clear center,
         ultra-fine 46x26 photonic micro-hex edge filigree, segmented holographic tactical corner arcs & reticle ticks,
         subtle chromatic dispersion fringe, expanding hex-cell impact shockwave ripple, AND high-alert CRIMSON-RED
         crystalline fracture veins when DangerRed rises (sustained fire / near shatter)!
       - 3P World Mode (IsFirstPerson=0): Crisp chamfered-octagonal sci-fi holographic dome with double precision rim,
         fine photonic micro-hex lattice, glossy curved Fresnel, and synced crimson-red fracture state!
  6. Syncs updated R6.2 FramedFirearms icon PNG -> .uasset.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path
import unreal as ue

ART_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKMBlackFalcon/R6")
RELEASE_DIR = Path("F:/FPSGAMEData/ArtProduction/AKMBlackFalcon/R6_Release")
BEFORE_DIR = RELEASE_DIR / "Before"
CONTENT_ROOT = Path("F:/FPSGAMEData/Content")

BODY_FBX = ART_ROOT / "Body/SM_AKM_BlackFalcon_Exterior.fbx"
SHIELD_1P_FBX = ART_ROOT / "GunShield/SM_AKM_GunShield_1P.fbx"
SHIELD_3P_FBX = ART_ROOT / "GunShield/SM_AKM_GunShield_Arc.fbx"
FRACTURE_PNG = ART_ROOT / "Surface/T_BF_Crystal_R6_Fracture.png"
FINISH_PROFILE = ART_ROOT / "Surface/finish-profile.json"

BODY_PKG_DIR = "/Game/Weapons/AKMBlackFalcon/R3"
BODY_ASSET = f"{BODY_PKG_DIR}/SM_AKM_BlackFalcon_Exterior"
SURF_DIR = "/Game/Weapons/AKMBlackFalcon/R6/Surface"
SHIELD_DIR = "/Game/Weapons/AKMBlackFalcon/R6/GunShield"

METAL_SLOTS = ("BF_Coat", "BF_Steel", "BF_CobaltTrim", "BF_ForeBand", "BF_Liner")

ASSETS = ue.EditorAssetLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
GRAPH = ue.MaterialEditingLibrary
SM_SUB = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem) or ue.get_default_object(ue.StaticMeshEditorSubsystem)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_asset(asset) -> None:
    if not ASSETS.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed to save asset: {asset.get_path_name()}")


def ensure_asset(folder: str, name: str, asset_class, factory):
    pkg = f"{folder}/{name}"
    if ASSETS.does_asset_exist(pkg):
        loaded = ASSETS.load_asset(pkg)
        if loaded and isinstance(loaded, asset_class):
            return loaded
        ASSETS.delete_asset(pkg)
    return TOOLS.create_asset(name, folder, asset_class, factory)


def wire(src, src_pin: str, dst, dst_pin: str) -> None:
    if not GRAPH.connect_material_expressions(src, src_pin, dst, dst_pin):
        raise RuntimeError(f"Wire failed: {src.get_name()}.{src_pin} -> {dst.get_name()}.{dst_pin}")


def import_file(src: Path, folder: str, name: str, factory, options=None):
    task = ue.AssetImportTask()
    task.filename = str(src)
    task.destination_path = folder
    task.destination_name = name
    task.factory = factory
    task.automated = True
    task.save = False
    task.replace_existing = True
    task.replace_existing_settings = True
    if options is not None:
        task.options = options
    TOOLS.import_asset_tasks([task])
    if not task.imported_object_paths:
        raise RuntimeError(f"Import failed: {src} -> {folder}/{name}")
    obj = ASSETS.load_asset(f"{folder}/{name}")
    if not obj:
        raise RuntimeError(f"Missing imported asset: {folder}/{name}")
    return obj


def archive_r5_baseline() -> dict:
    BEFORE_DIR.mkdir(parents=True, exist_ok=True)
    receipt_path = BEFORE_DIR / "R5-before.json"
    rel = "Weapons/AKMBlackFalcon/R3/SM_AKM_BlackFalcon_Exterior.uasset"
    src = CONTENT_ROOT / rel
    dst = BEFORE_DIR / rel
    if not receipt_path.exists():
        if not src.exists():
            raise RuntimeError(f"Baseline R5 package missing: {src}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        info = {
            "source": str(src),
            "backup": str(dst),
            "sha256": sha256_file(dst),
            "size_bytes": dst.stat().st_size,
        }
        receipt_path.write_text(json.dumps(info, indent=2) + "\n", encoding="utf8")
        return info
    return json.loads(receipt_path.read_text(encoding="utf8"))


def import_r6_textures(profile: dict) -> tuple[dict, object]:
    ASSETS.make_directory(SURF_DIR)
    imported = {}
    for slot, info in profile["slots"].items():
        if slot == "BF_Crystal":
            continue  # Replaced by A762-grade 4-channel T_BF_Crystal_R6_Fracture parallax shader
        imported[slot] = {}
        for role in ("BaseColor", "NormalGL", "ORM"):
            p = Path(info[role])
            tex = import_file(p, SURF_DIR, p.stem, ue.TextureFactory())
            tex.set_editor_property("srgb", role == "BaseColor")
            tex.set_editor_property("lod_group", ue.TextureGroup.TEXTUREGROUP_WEAPON)
            tex.set_editor_property("address_x", ue.TextureAddress.TA_WRAP)
            tex.set_editor_property("address_y", ue.TextureAddress.TA_WRAP)
            tex.set_editor_property("never_stream", False)
            if role == "NormalGL":
                tex.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_NORMALMAP)
                tex.set_editor_property("flip_green_channel", True)
            elif role == "ORM":
                tex.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_MASKS)
            else:
                tex.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_DEFAULT)
            save_asset(tex)
            imported[slot][role] = tex

    # Import linear RGBA 4-channel gemstone fracture/depth/vein/sparkle map (A762 V4.4 standard)
    frac_tex = import_file(FRACTURE_PNG, SURF_DIR, "T_BF_Crystal_R6_Fracture", ue.TextureFactory())
    frac_tex.set_editor_property("srgb", False)
    frac_tex.set_editor_property("lod_group", ue.TextureGroup.TEXTUREGROUP_WEAPON)
    frac_tex.set_editor_property("address_x", ue.TextureAddress.TA_WRAP)
    frac_tex.set_editor_property("address_y", ue.TextureAddress.TA_WRAP)
    frac_tex.set_editor_property("never_stream", False)
    frac_tex.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_DEFAULT)
    save_asset(frac_tex)
    return imported, frac_tex


def build_metal_master(sample_textures: dict):
    mat = ensure_asset(SURF_DIR, "M_BF_R6_Metal", ue.Material, ue.MaterialFactoryNew())
    GRAPH.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)

    bc = GRAPH.create_material_expression(mat, ue.MaterialExpressionTextureSampleParameter2D, -560, -240)
    bc.set_editor_property("parameter_name", "BaseColor")
    bc.set_editor_property("texture", sample_textures["BaseColor"])
    bc.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_COLOR)

    tint = GRAPH.create_material_expression(mat, ue.MaterialExpressionVectorParameter, -560, -440)
    tint.set_editor_property("parameter_name", "BaseColorTint")
    tint.set_editor_property("default_value", ue.LinearColor(1.0, 1.0, 1.0, 1.0))

    bc_mul = GRAPH.create_material_expression(mat, ue.MaterialExpressionMultiply, -240, -260)
    wire(bc, "RGB", bc_mul, "A")
    wire(tint, "RGB", bc_mul, "B")
    GRAPH.connect_material_property(bc_mul, "", ue.MaterialProperty.MP_BASE_COLOR)

    nrm = GRAPH.create_material_expression(mat, ue.MaterialExpressionTextureSampleParameter2D, -560, 40)
    nrm.set_editor_property("parameter_name", "NormalGL")
    nrm.set_editor_property("texture", sample_textures["NormalGL"])
    nrm.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    GRAPH.connect_material_property(nrm, "RGB", ue.MaterialProperty.MP_NORMAL)

    orm = GRAPH.create_material_expression(mat, ue.MaterialExpressionTextureSampleParameter2D, -560, 320)
    orm.set_editor_property("parameter_name", "ORM")
    orm.set_editor_property("texture", sample_textures["ORM"])
    orm.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_MASKS)

    GRAPH.connect_material_property(orm, "R", ue.MaterialProperty.MP_AMBIENT_OCCLUSION)
    GRAPH.connect_material_property(orm, "G", ue.MaterialProperty.MP_ROUGHNESS)
    GRAPH.connect_material_property(orm, "B", ue.MaterialProperty.MP_METALLIC)

    GRAPH.recompile_material(mat)
    save_asset(mat)
    return mat


def build_metal_instances(metal_master, textures: dict) -> dict:
    tints = {
        "BF_Coat": ue.LinearColor(2.15, 2.22, 2.38, 1.0),
        "BF_Steel": ue.LinearColor(1.92, 2.00, 2.18, 1.0),
        "BF_CobaltTrim": ue.LinearColor(2.15, 2.40, 2.95, 1.0),
        "BF_ForeBand": ue.LinearColor(1.65, 1.72, 1.85, 1.0),
        "BF_Liner": ue.LinearColor(1.35, 1.38, 1.45, 1.0),
    }
    result = {}
    for slot in METAL_SLOTS:
        name = f"MI_{slot}_R6"
        inst = ensure_asset(SURF_DIR, name, ue.MaterialInstanceConstant, ue.MaterialInstanceConstantFactoryNew())
        GRAPH.set_material_instance_parent(inst, metal_master)
        for role in ("BaseColor", "NormalGL", "ORM"):
            GRAPH.set_material_instance_texture_parameter_value(inst, role, textures[slot][role])
        GRAPH.set_material_instance_vector_parameter_value(inst, "BaseColorTint", tints[slot])
        GRAPH.update_material_instance(inst)
        save_asset(inst)
        result[slot] = inst
    return result


def build_crystal_master(frac_tex):
    """Build M_BF_Crystal_R6 (R6.2): A762 V4.4-grade SM6 3-Stratum Internal Royal-Sapphire Gemstone Refraction Parallax!
    - Eliminates cheap flat glowing blue plastic completely.
    - Deep midnight-sapphire to jewel-box royal sapphire body + sharp diamond specular (Metallic=0.30, Spec=0.68, Rough=0.08..0.17).
    - 3-stratum view-ray parallax caustics + razor-thin internal cleavage veins + pinpoint diamond sparkle.
    - ShieldCharge (0.22..2.0) + DangerRed (0..1) shifts crystal veins & heart into urgent crimson-ruby when shield nears shatter!
    """
    hlsl = r"""
float3 vTS = normalize(ViewTS + float3(0.0, 0.0, 1e-4));
float viewN = saturate(vTS.z);
float fresnel = pow(1.0 - viewN, 3.3);
float rimEdge = pow(1.0 - viewN, 5.4);

// 3-stratum internal gemstone refraction parallax along view ray (true depth inside every cut facet!)
float2 par1 = -(vTS.xy / max(0.35, viewN)) * 0.052;
float2 par2 = -(vTS.xy / max(0.35, viewN)) * 0.128;

float4 s0 = Texture2DSample(FracTex, FracTexSampler, UV0 * 1.15);
float4 s1 = Texture2DSample(FracTex, FracTexSampler, UV0 * 1.60 + par1 + float2(0.19, 0.31));
float4 s2 = Texture2DSample(FracTex, FracTexSampler, UV0 * 2.30 + par2 + float2(0.47, -0.23));

// Smooth translucent caustic depth + razor-sharp internal cleavage fissures + pinpoint diamond sparkles
float caustic   = saturate(s0.r * 0.50 + s1.r * 0.35 + s2.r * 0.15);
float depthCore = saturate(s0.b * 0.44 + s1.b * 0.56);
float facet     = smoothstep(0.16, 0.88, caustic);
float deepVeins = pow(saturate(s1.g * 0.58 + s2.g * 0.84), 1.65);
float sparkle   = pow(saturate(s0.a * 0.65 + s2.a * 0.92), 2.10);

float chg = saturate(ShieldCharge * 0.55);
float red = saturate(DangerRed);
float pulseFreq = lerp(3.4, 13.5, max(chg * 0.5, red));
float arcWave = 0.5 + 0.5 * sin(Time * pulseFreq + UV0.x * 22.0 + s2.r * 11.0);
float arcFlash = pow(saturate(deepVeins * (0.34 + 0.92 * arcWave)), 1.95);

// Deep Saturated Royal-Sapphire Gemstone Palette (ACES-calibrated: deep luxury jewel blue, zero blown-out white!)
float3 obsidianSapphire = float3(0.002, 0.008, 0.050);
float3 royalSapphire    = float3(0.008, 0.110, 0.720);
float3 vividAzure       = float3(0.032, 0.340, 1.000);
float3 glintIce         = float3(0.380, 0.780, 1.000);

// Critical / Breaking Crimson-Ruby Overload Palette (pure ACES crimson, zero salmon/peach!)
float3 obsidianRuby = float3(0.060, 0.002, 0.004);
float3 crimsonRuby  = float3(0.720, 0.008, 0.012);
float3 vividScarlet = float3(1.000, 0.035, 0.018);
float3 glintHot     = float3(1.000, 0.240, 0.085);

float3 deepBase = lerp(obsidianSapphire, obsidianRuby, red);
float3 midGem   = lerp(royalSapphire,    crimsonRuby,  red);
float3 peakGem  = lerp(vividAzure,       vividScarlet, red);
float3 specTip  = lerp(glintIce,         glintHot,     red);

// Dark rich translucent crystal surface color (lets flat geometric facets catch crisp real lighting!)
float3 surfCol = lerp(deepBase, midGem, facet * 0.74 + fresnel * 0.26);

// Restrained luxury internal glow (NOT flat blown-out LED!): deep heart + sharp cleavage arcs + crisp facet glints
float chargeScale = lerp(0.24, 1.30, saturate(ShieldCharge * 0.60));
float3 internalGlow = lerp(midGem * 0.55, peakGem, facet * depthCore) * (0.20 + 0.80 * depthCore) * 0.46 * chargeScale;
float3 veinArc      = lerp(peakGem, specTip, smoothstep(0.45, 0.95, max(chg, red))) * arcFlash * lerp(0.32, 2.15, max(chg, red));
float3 rimGlint     = lerp(peakGem, specTip, 0.45) * (rimEdge * 0.68 + sparkle * 1.15) * max(0.50, chargeScale);

Emissive = (internalGlow + veinArc + rimGlint) * EyeInv;
RoughOut = lerp(0.06, 0.15, 1.0 - facet);
return surfCol;
"""
    mat = ensure_asset(SURF_DIR, "M_BF_Crystal_R6", ue.Material, ue.MaterialFactoryNew())
    GRAPH.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)

    uv0 = GRAPH.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -920, -140)
    uv0.set_editor_property("coordinate_index", 0)

    cam_vec = GRAPH.create_material_expression(mat, ue.MaterialExpressionCameraVectorWS, -1120, 20)
    cam_ts = GRAPH.create_material_expression(mat, ue.MaterialExpressionTransform, -920, 20)
    cam_ts.set_editor_property("transform_source_type", ue.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    cam_ts.set_editor_property("transform_type", ue.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    wire(cam_vec, "", cam_ts, "")

    t_node = GRAPH.create_material_expression(mat, ue.MaterialExpressionTime, -920, 110)

    p_charge = GRAPH.create_material_expression(mat, ue.MaterialExpressionScalarParameter, -920, 190)
    p_charge.set_editor_property("parameter_name", "ShieldCharge")
    p_charge.set_editor_property("default_value", 1.0)

    p_red = GRAPH.create_material_expression(mat, ue.MaterialExpressionScalarParameter, -920, 270)
    p_red.set_editor_property("parameter_name", "DangerRed")
    p_red.set_editor_property("default_value", 0.0)

    eye = GRAPH.create_material_expression(mat, ue.MaterialExpressionEyeAdaptationInverse, -1100, 360)
    eye_clamp = GRAPH.create_material_expression(mat, ue.MaterialExpressionClamp, -920, 360)
    eye_clamp.set_editor_property("min_default", 0.38)
    eye_clamp.set_editor_property("max_default", 2.15)
    wire(eye, "", eye_clamp, "")

    n_tex = GRAPH.create_material_expression(mat, ue.MaterialExpressionTextureObjectParameter, -920, 460)
    n_tex.set_editor_property("parameter_name", "FracTex")
    n_tex.set_editor_property("texture", frac_tex)
    n_tex.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

    custom = GRAPH.create_material_expression(mat, ue.MaterialExpressionCustom, -420, 60)
    custom.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", "R62_Sapphire_GemParallax")
    custom.set_editor_property("code", hlsl.strip())

    c_in = []
    for nm in ("UV0", "ViewTS", "Time", "ShieldCharge", "DangerRed", "EyeInv", "FracTex"):
        ci = ue.CustomInput()
        ci.set_editor_property("input_name", nm)
        c_in.append(ci)
    custom.set_editor_property("inputs", c_in)

    co1 = ue.CustomOutput()
    co1.set_editor_property("output_name", "Emissive")
    co1.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
    co2 = ue.CustomOutput()
    co2.set_editor_property("output_name", "RoughOut")
    co2.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT1)
    custom.set_editor_property("additional_outputs", [co1, co2])

    wire(uv0, "", custom, "UV0")
    wire(cam_ts, "", custom, "ViewTS")
    wire(t_node, "", custom, "Time")
    wire(p_charge, "", custom, "ShieldCharge")
    wire(p_red, "", custom, "DangerRed")
    wire(eye_clamp, "", custom, "EyeInv")
    wire(n_tex, "", custom, "FracTex")

    n_met = GRAPH.create_material_expression(mat, ue.MaterialExpressionConstant, -160, 120)
    n_met.set_editor_property("r", 0.30)
    n_spec = GRAPH.create_material_expression(mat, ue.MaterialExpressionConstant, -160, 180)
    n_spec.set_editor_property("r", 0.68)

    GRAPH.connect_material_property(custom, "", ue.MaterialProperty.MP_BASE_COLOR)
    GRAPH.connect_material_property(n_met, "", ue.MaterialProperty.MP_METALLIC)
    GRAPH.connect_material_property(n_spec, "", ue.MaterialProperty.MP_SPECULAR)
    GRAPH.connect_material_property(custom, "RoughOut", ue.MaterialProperty.MP_ROUGHNESS)
    GRAPH.connect_material_property(custom, "Emissive", ue.MaterialProperty.MP_EMISSIVE_COLOR)

    GRAPH.recompile_material(mat)
    save_asset(mat)
    return mat


def build_gun_shield_material(frac_tex):
    """Build M_AKM_GunShield_Arc (R6.2): Next-Gen AAA Sci-Fi Full-Screen 1P Tactical Visor + 3P Hard-Surface Dome!
    - Zero cartoon blur ring, zero chunky arcade hexagons!
    - 1P Full-Screen Mode (IsFirstPerson=1): Uses ScreenPosition (ViewportUV) curved visor projection so it spans
      100% edge-to-edge of the entire screen across all optics & FOVs, keeping central 78% razor-clear optical glass
      while framing the curved periphery with fine 46x26 photonic micro-hex filigree, segmented sci-fi corner arcs,
      subtle calibration ticks, chromatic edge refraction, hex-illuminated impact ripples, and dramatic CRIMSON-RED
      fracture webs when DangerRed rises (sustained fire / near shatter)!
    - 3P World Mode (IsFirstPerson=0): Crisp chamfered-octagonal sci-fi holographic dome with twin razor-sharp bezel
      rails, corner energy lock nodes, micro-hex photonic lattice, glossy Fresnel, and synced crimson fracture state!
    """
    ASSETS.make_directory(SHIELD_DIR)
    mat = ensure_asset(SHIELD_DIR, "M_AKM_GunShield_Arc", ue.Material, ue.MaterialFactoryNew())
    GRAPH.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)

    uv = GRAPH.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1020, -260)
    scr_pos = GRAPH.create_material_expression(mat, ue.MaterialExpressionScreenPosition, -1020, -140)
    time_node = GRAPH.create_material_expression(mat, ue.MaterialExpressionTime, -1020, -20)
    cam_vec = GRAPH.create_material_expression(mat, ue.MaterialExpressionCameraVectorWS, -1020, 80)
    pix_nrm = GRAPH.create_material_expression(mat, ue.MaterialExpressionPixelNormalWS, -1020, 180)

    def make_scalar(name: str, default: float, y: int):
        p = GRAPH.create_material_expression(mat, ue.MaterialExpressionScalarParameter, -1020, y)
        p.set_editor_property("parameter_name", name)
        p.set_editor_property("default_value", default)
        return p

    p_deploy    = make_scalar("DeployAlpha", 1.0, 280)
    p_integrity = make_scalar("Integrity", 1.0, 360)
    p_danger    = make_scalar("DangerRed", 0.0, 440)
    p_hit       = make_scalar("HitFlash", 0.0, 520)
    p_regen     = make_scalar("RegenPulse", 0.0, 600)
    p_isfp      = make_scalar("IsFirstPerson", 1.0, 680)

    eye = GRAPH.create_material_expression(mat, ue.MaterialExpressionEyeAdaptationInverse, -1200, 770)
    eye_clamp = GRAPH.create_material_expression(mat, ue.MaterialExpressionClamp, -1020, 770)
    eye_clamp.set_editor_property("min_default", 0.42)
    eye_clamp.set_editor_property("max_default", 1.85)
    wire(eye, "", eye_clamp, "")

    n_frac = GRAPH.create_material_expression(mat, ue.MaterialExpressionTextureObjectParameter, -1020, 860)
    n_frac.set_editor_property("parameter_name", "FracTex")
    n_frac.set_editor_property("texture", frac_tex)
    n_frac.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

    hlsl = r"""
float dep = saturate(DeployAlpha);
float integ = saturate(Integrity);
float red = saturate(DangerRed);
float hf = saturate(HitFlash);
float reg = saturate(RegenPulse);
float fpFactor = saturate(IsFirstPerson);

// ACES-Calibrated AAA Sci-Fi Palette:
//   Healthy  : Deep Sapphire + Razor Electric Glacial Cyan + subtle optical ice-blue glint
//   Strained : Deep Ruby-Crimson shift (kept low-G/B so UE 5.8 ACES renders VIVID CRIMSON, NEVER salmon/peach!)
float stressPulse = 0.5 + 0.5 * sin(Time * (7.2 + red * 8.0));
float3 colDeepBlue = float3(0.008, 0.165, 0.840);
float3 colRimCyan  = float3(0.065, 0.720, 1.000);
float3 colSpecIce  = float3(0.520, 0.900, 1.000);

float3 colDeepRed  = float3(0.720, 0.006, 0.008);
float3 colRimRed   = float3(1.000, 0.020, 0.014);
float3 colSpecHot  = float3(1.000, 0.125, 0.045);

float3 coreCol = lerp(colDeepBlue, colDeepRed, smoothstep(0.12, 0.78, red));
float3 rimCol  = lerp(colRimCyan,  colRimRed,  smoothstep(0.10, 0.72, red));
float3 specCol = lerp(colSpecIce,  colSpecHot, smoothstep(0.18, 0.80, red));

// =========================================================================
// BRANCH A: FULL-SCREEN 1P AAA SCI-FI ENERGY VISOR (Edge-Hugging, ZERO Goggle Loop!)
// =========================================================================
float2 suv = ScreenUV;
float2 sp = suv * 2.0 - 1.0; // -1..+1 across full viewport!
float r2 = dot(sp, sp);
float2 curvedP = sp * (1.0 + 0.045 * r2);
float2 absP = abs(curvedP);

// True viewport-hugging superellipse (center=0, true screen borders=1.0 -> NO floating inner oval!)
float dEdge = pow(pow(absP.x, 6.0) + pow(absP.y, 6.0), 1.0 / 6.0);
float ellipR = length(float2(sp.x * 0.88, sp.y * 1.05));

// Fast futuristic deploy wave sweeping upward & outward from bottom-center rifle emitter
float deployDist1P = length(float2((suv.x - 0.5) * 1.12, (1.02 - suv.y) * 0.94)) * 0.88;
float revealFront1P = dep * 1.40;
float reveal1P = (1.0 - smoothstep(revealFront1P - 0.12, revealFront1P + 0.01, deployDist1P)) * smoothstep(0.0, 0.06, dep);
float revealWave1P = exp(-pow((deployDist1P - revealFront1P) * 24.0, 2.0)) * smoothstep(0.02, 0.18, dep) * (1.0 - smoothstep(0.86, 1.0, dep));

// Ultra-fine precision 52x30 photonic micro-hex lattice (sleek military hard-light glass)
float2 hp1 = float2(curvedP.x * 26.0, curvedP.y * 15.0);
float2 hr = float2(1.0, 1.7320508);
float2 hh = hr * 0.5;
float2 ha1 = fmod(abs(hp1) + 48.0, hr) - hh;
float2 hb1 = fmod(abs(hp1 - hh) + 48.0, hr) - hh;
float2 gv1 = (dot(ha1, ha1) < dot(hb1, hb1)) ? ha1 : hb1;
float hexEdge1 = 0.5 - max(dot(abs(gv1), normalize(hr)), abs(gv1.x));
float hexLine1P = smoothstep(0.038, 0.008, hexEdge1);
float2 hexIdVec1 = floor(hp1 - gv1 + 24.0);
float hexCellId = frac(sin(dot(hexIdVec1, float2(127.1, 311.7))) * 43758.5453);

// Subtle holographic scanline micro-grain & energy phase flow
float scanShimmer = 0.78 + 0.22 * sin(suv.y * 320.0 - Time * 5.0);
float flowPhase = 0.5 + 0.5 * sin(ellipR * 8.0 - Time * 2.0 + hexCellId * 6.283);

// Edge-hugging optical falloff: central ~78% is dead-clear aiming glass; outer rim holds the hard-light field
float perimBand = smoothstep(0.70, 1.04, dEdge);
float tightBorder = smoothstep(0.88, 1.03, dEdge);
float flankWash = smoothstep(0.72, 1.02, absP.x) * (1.0 - smoothstep(0.84, 1.02, absP.y));

// Architectural SEGMENTED Sci-Fi Framing (4 razor-thin corner brackets + twin side telemetry arcs, OPEN top/bottom!)
float cornerRegion = smoothstep(0.64, 0.78, absP.x) * smoothstep(0.56, 0.72, absP.y);
float cornerOuter  = smoothstep(0.011, 0.0022, abs(dEdge - 0.972)) * cornerRegion;
float cornerEcho   = smoothstep(0.006, 0.0014, abs(dEdge - 0.946)) * cornerRegion * 0.55;
float cornerVertex = smoothstep(0.86, 0.97, absP.x) * smoothstep(0.82, 0.95, absP.y) * cornerOuter;

// Sleek curved left/right flank telemetry hairlines + fine vernier ticks (only on vertical mid-flanks!)
float sideRegion = smoothstep(0.82, 0.92, absP.x) * (1.0 - smoothstep(0.36, 0.50, absP.y));
float sideLine   = smoothstep(0.0075, 0.0016, abs(absP.x - 0.968)) * sideRegion;
float tickPat    = smoothstep(0.18, 0.04, abs(frac(suv.y * 28.0) - 0.5));
float sideTicks  = smoothstep(0.012, 0.0025, abs(absP.x - 0.948)) * tickPat * sideRegion * 0.85;

// Razor-thin edge refraction catchlight right along the true viewport glass perimeter
float glassEdgeRim = smoothstep(0.955, 1.015, dEdge) * (0.45 + 0.55 * flowPhase);

// Expanding hex-cell shockwave ripple on blocked hit (crisp individual micro-hex illumination, no thick fog!)
float hitFront1P = (1.0 - hf) * 1.08;
float hitBand1P = exp(-pow((ellipR - hitFront1P) * 13.0, 2.0)) * hf;
float hitHexSpark1P = hitBand1P * (0.18 + 1.55 * hexLine1P + 0.35 * step(0.68, hexCellId) * smoothstep(0.42, 0.85, ellipR));

// AAA Critical-Red Destabilizing Hex Tiles + Razor-Thin Geometric Corner Fracture Hairlines (ZERO fleshy blobs!)
float cellTick = floor(Time * 9.0);
float cellNoise = frac(sin(dot(hexIdVec1 + cellTick * 0.37, float2(41.3, 289.1))) * 43758.5453);
float unstableCell1P = step(lerp(0.98, 0.58, red), cellNoise) * smoothstep(0.74, 0.99, dEdge) * smoothstep(0.20, 0.70, red);
float unstableEdge1P = hexLine1P * smoothstep(0.68, 0.98, dEdge) * smoothstep(0.15, 0.72, red) * (0.65 + 0.55 * stressPulse);

// Razor-sharp glass shatter hairlines strictly in outer edges/corners (high threshold -> crisp thin lines ONLY!)
float2 fracUV1P = curvedP * float2(1.15, 0.72) + float2(0.5, 0.5);
float4 fracS1 = Texture2DSample(FracTex, FracTexSampler, fracUV1P);
float4 fracS2 = Texture2DSample(FracTex, FracTexSampler, fracUV1P * 1.95 + float2(0.31, -0.22));
float sharpCrack1P = pow(smoothstep(0.62, 0.94, max(fracS1.g, fracS2.g * 0.92)), 2.2);
float crackEdgeMask = smoothstep(lerp(0.92, 0.72, red), 1.00, dEdge) * smoothstep(0.25, 0.82, red);
float activeCracks1P = sharpCrack1P * crackEdgeMask * (0.75 + 0.55 * stressPulse);

// Subtle upward regen recharge sweep across perimeter
float regScan1P = exp(-pow(((1.0 - suv.y) - frac(Time * 0.65)) * 22.0, 2.0)) * reg * (0.20 + 0.80 * perimBand);

// Combine 1P full-screen AAA sci-fi visor (crisp optical glass + razor framing + pure ACES crimson alert!)
float hexField1P = hexLine1P * (perimBand * 0.68 + flankWash * 0.28) * (0.58 + 0.42 * flowPhase) * scanShimmer;
float frameLines1P = cornerOuter * 1.25 + cornerEcho + sideLine * 0.95 + sideTicks;

float3 col1P = coreCol * (perimBand * 0.55 + tightBorder * 0.65 + hexField1P * 0.55 + unstableCell1P * 0.85)
             + rimCol  * (frameLines1P * 1.10 + glassEdgeRim * 0.65 + hexField1P * 0.88 + unstableEdge1P * 1.25
                          + revealWave1P * 1.65 + regScan1P * 0.95)
             + specCol * (cornerVertex * 1.05 + hitHexSpark1P * 1.20 + activeCracks1P * 1.45)
             + colRimRed * (activeCracks1P * 1.15 + red * tightBorder * stressPulse * 0.65);

float op1P = perimBand * lerp(0.11, 0.18, red)
           + tightBorder * lerp(0.12, 0.24, red)
           + hexField1P * 0.14
           + frameLines1P * 0.36
           + glassEdgeRim * 0.18
           + revealWave1P * 0.26
           + hitHexSpark1P * 0.20
           + unstableCell1P * 0.16
           + unstableEdge1P * 0.18
           + activeCracks1P * 0.42
           + regScan1P * 0.10;
op1P = saturate(min(op1P, lerp(0.36, 0.52, red))) * reveal1P;
float3 em1P = col1P * 0.88 * EyeAdapt * reveal1P;

// =========================================================================
// BRANCH B: 3P / MP WORLD CHAMFERED-OCTAGONAL SCI-FI CURVED SHIELD
// =========================================================================
float2 u3 = UV;
float2 p3 = u3 * 2.0 - 1.0;
float2 ap3 = abs(p3);
float dOct = max(max(ap3.x * 1.01, ap3.y * 1.02), (ap3.x + ap3.y) * 0.785);
float outerCut3P = 1.0 - smoothstep(0.955, 0.995, dOct);

// Double razor-sharp holographic energy rails + corner emitter lock nodes
float mainRail3P  = smoothstep(0.022, 0.004, abs(dOct - 0.946));
float innerRail3P = smoothstep(0.012, 0.0025, abs(dOct - 0.885)) * 0.65;
float edgeGlow3P  = smoothstep(0.74, 0.95, dOct) * outerCut3P;
float nodeCorners = smoothstep(0.55, 0.86, ap3.x) * smoothstep(0.45, 0.80, ap3.y) * mainRail3P;

// Deploy radial unfurl from rifle mount center (0.5, 0.38)
float depDist3P = length(float2((u3.x - 0.5) * 1.15, (u3.y - 0.38) * 1.05)) * 1.38;
float revFront3P = dep * 1.32;
float reveal3P = (1.0 - smoothstep(revFront3P - 0.12, revFront3P + 0.02, depDist3P)) * smoothstep(0.0, 0.08, dep);
float revWave3P = exp(-pow((depDist3P - revFront3P) * 20.0, 2.0)) * smoothstep(0.02, 0.18, dep) * (1.0 - smoothstep(0.86, 1.0, dep));

// Fine 28x18 photonic micro-hex field + glossy curved Fresnel
float ndotv = saturate(abs(dot(normalize(PixNormal), normalize(CamVec))));
float fresnel3P = pow(1.0 - ndotv, 2.40);
float2 hp3 = float2(u3.x * 28.0, u3.y * 18.0);
float2 ha3 = fmod(abs(hp3) + 24.0, hr) - hh;
float2 hb3 = fmod(abs(hp3 - hh) + 24.0, hr) - hh;
float2 gv3 = (dot(ha3, ha3) < dot(hb3, hb3)) ? ha3 : hb3;
float hexEdge3 = 0.5 - max(dot(abs(gv3), normalize(hr)), abs(gv3.x));
float hexLine3P = smoothstep(0.036, 0.007, hexEdge3);
float2 hexIdVec3 = floor(hp3 - gv3 + 16.0);
float hexCell3 = frac(sin(dot(hexIdVec3, float2(127.1, 311.7))) * 43758.5453);
float wave3P = 0.5 + 0.5 * sin(dOct * 10.0 - Time * 2.3 + u3.x * 5.0);

// 3P blocked-hit hex shockwave + crisp unstable hex cells & razor fracture lines (pure ACES crimson!)
float hitBand3P = exp(-pow((dOct - (1.0 - hf) * 0.96) * 14.0, 2.0)) * hf;
float cellNoise3 = frac(sin(dot(hexIdVec3 + cellTick * 0.37, float2(41.3, 289.1))) * 43758.5453);
float unstableCell3P = step(lerp(0.98, 0.60, red), cellNoise3) * smoothstep(0.20, 0.72, red);
float4 f3a = Texture2DSample(FracTex, FracTexSampler, u3 * 1.25);
float4 f3b = Texture2DSample(FracTex, FracTexSampler, u3 * 2.10 + float2(0.31, 0.17));
float cracks3P = pow(smoothstep(0.62, 0.94, max(f3a.g, f3b.g * 0.92)), 2.2) * smoothstep(0.22, 0.78, red) * (0.75 + 0.50 * stressPulse);
float regScan3P = exp(-pow((u3.y - frac(Time * 0.75)) * 18.0, 2.0)) * reg * 0.65;

float3 col3P = coreCol * (0.50 + 0.45 * wave3P + hexLine3P * 0.52 + unstableCell3P * 0.85)
             + rimCol  * (mainRail3P * 1.35 + innerRail3P * 0.85 + edgeGlow3P * 0.42 + fresnel3P * 0.88
                          + hexLine3P * (0.34 + 0.58 * edgeGlow3P) + revWave3P * 1.55 + regScan3P * 0.95)
             + specCol * (nodeCorners * 1.05 + hitBand3P * (0.85 + 1.05 * hexLine3P) + cracks3P * 1.25)
             + colRimRed * (cracks3P * 1.15 + red * mainRail3P * stressPulse * 0.65);

float op3P = 0.14 + edgeGlow3P * 0.15 + mainRail3P * 0.56 + innerRail3P * 0.24 + fresnel3P * 0.26
           + hexLine3P * (0.14 + 0.16 * edgeGlow3P) + revWave3P * 0.30 + hitBand3P * 0.26
           + unstableCell3P * 0.16 + cracks3P * 0.36 + regScan3P * 0.12;
op3P = saturate(min(op3P, 0.66)) * outerCut3P * reveal3P;
float3 em3P = col3P * 1.02 * EyeAdapt * outerCut3P * reveal3P;

// Select clean 1P Full-Screen vs 3P World presentation
float3 finalEmissive = lerp(em3P, em1P, fpFactor);
float  finalOpacity  = lerp(op3P, op1P, fpFactor);
return float4(finalEmissive, finalOpacity);
"""
    custom = GRAPH.create_material_expression(mat, ue.MaterialExpressionCustom, -140, 120)
    custom.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT4)
    custom.set_editor_property("description", "AKM_SciFi_FullScreen1P_3P_GunShield")
    custom.set_editor_property("code", hlsl.strip())

    inputs = [
        ("UV", uv, ""),
        ("ScreenUV", scr_pos, ""),
        ("Time", time_node, ""),
        ("CamVec", cam_vec, ""),
        ("PixNormal", pix_nrm, ""),
        ("DeployAlpha", p_deploy, ""),
        ("Integrity", p_integrity, ""),
        ("DangerRed", p_danger, ""),
        ("HitFlash", p_hit, ""),
        ("RegenPulse", p_regen, ""),
        ("IsFirstPerson", p_isfp, ""),
        ("EyeAdapt", eye_clamp, ""),
        ("FracTex", n_frac, ""),
    ]
    custom_inputs = []
    for name, _, _ in inputs:
        ci = ue.CustomInput()
        ci.set_editor_property("input_name", name)
        custom_inputs.append(ci)
    custom.set_editor_property("inputs", custom_inputs)
    for name, expr, out_pin in inputs:
        wire(expr, out_pin, custom, name)

    mask_rgb = GRAPH.create_material_expression(mat, ue.MaterialExpressionComponentMask, 160, 80)
    mask_rgb.set_editor_property("r", True)
    mask_rgb.set_editor_property("g", True)
    mask_rgb.set_editor_property("b", True)
    mask_rgb.set_editor_property("a", False)
    wire(custom, "", mask_rgb, "")
    GRAPH.connect_material_property(mask_rgb, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)

    mask_a = GRAPH.create_material_expression(mat, ue.MaterialExpressionComponentMask, 160, 220)
    mask_a.set_editor_property("r", False)
    mask_a.set_editor_property("g", False)
    mask_a.set_editor_property("b", False)
    mask_a.set_editor_property("a", True)
    wire(custom, "", mask_a, "")
    GRAPH.connect_material_property(mask_a, "", ue.MaterialProperty.MP_OPACITY)

    GRAPH.recompile_material(mat)
    save_asset(mat)
    return mat


def make_fbx_options(scale: float = 1.0):
    opts = ue.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.import_mesh = True
    opts.override_full_name = True
    fbx = opts.static_mesh_import_data
    fbx.combine_meshes = True
    fbx.convert_scene = True
    fbx.convert_scene_unit = True
    fbx.remove_degenerates = True
    fbx.generate_lightmap_u_vs = False
    fbx.auto_generate_collision = False
    fbx.force_front_x_axis = False
    fbx.reorder_material_to_fbx_order = True
    fbx.normal_import_method = ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    fbx.import_uniform_scale = scale
    return opts


def import_body_mesh(material_map: dict) -> dict:
    ue.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    if ASSETS.does_asset_exist(BODY_ASSET):
        ASSETS.delete_asset(BODY_ASSET)
    mesh = import_file(BODY_FBX, BODY_PKG_DIR, "SM_AKM_BlackFalcon_Exterior", ue.FbxFactory(), make_fbx_options(1.0))

    slots = list(mesh.get_editor_property("static_materials"))
    for idx, slot in enumerate(slots):
        key = str(slot.material_slot_name)
        if key not in material_map:
            raise RuntimeError(f"Unmapped R6.2 slot idx={idx} name={key}")
        slot.material_interface = material_map[key]
    mesh.set_editor_property("static_materials", slots)

    lod_spec = ((1.0, 1.0), (0.45, 0.35), (0.18, 0.14), (0.08, 0.05))
    red_opts = ue.StaticMeshReductionOptions()
    red_opts.auto_compute_lod_screen_size = False
    red_opts.reduction_settings = [
        ue.StaticMeshReductionSettings(percent_triangles=r, screen_size=s)
        for r, s in lod_spec
    ]
    SM_SUB.set_lods(mesh, red_opts)

    lod0 = SM_SUB.get_lod_build_settings(mesh, 0)
    lod0.set_editor_property("use_full_precision_u_vs", True)
    lod0.set_editor_property("use_high_precision_tangent_basis", True)
    lod0.set_editor_property("recompute_normals", False)
    lod0.set_editor_property("recompute_tangents", False)
    SM_SUB.set_lod_build_settings(mesh, 0, lod0)

    nanite = mesh.get_editor_property("nanite_settings")
    if nanite is not None:
        nanite.set_editor_property("enabled", False)
        mesh.set_editor_property("nanite_settings", nanite)

    SM_SUB.remove_collisions(mesh)
    mesh.set_editor_property("allow_cpu_access", False)
    save_asset(mesh)

    bounds = mesh.get_bounding_box()
    return {
        "asset": mesh.get_path_name(),
        "lod_count": int(mesh.get_num_lods()),
        "lod_triangles": [int(mesh.get_num_triangles(i)) for i in range(int(mesh.get_num_lods()))],
        "bounds_min": [round(float(bounds.min.x), 3), round(float(bounds.min.y), 3), round(float(bounds.min.z), 3)],
        "bounds_max": [round(float(bounds.max.x), 3), round(float(bounds.max.y), 3), round(float(bounds.max.z), 3)],
        "slots": {str(s.material_slot_name): s.material_interface.get_path_name() for s in mesh.get_editor_property("static_materials")},
    }


def import_shield_static_mesh(fbx_path: Path, name: str, shield_mat, two_lods: bool) -> dict:
    ASSETS.make_directory(SHIELD_DIR)
    ue.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    pkg = f"{SHIELD_DIR}/{name}"
    if ASSETS.does_asset_exist(pkg):
        ASSETS.delete_asset(pkg)
    mesh = import_file(fbx_path, SHIELD_DIR, name, ue.FbxFactory(), make_fbx_options(1.0))

    slots = list(mesh.get_editor_property("static_materials"))
    for slot in slots:
        slot.material_interface = shield_mat
    mesh.set_editor_property("static_materials", slots)

    if two_lods:
        red_opts = ue.StaticMeshReductionOptions()
        red_opts.auto_compute_lod_screen_size = False
        red_opts.reduction_settings = [
            ue.StaticMeshReductionSettings(percent_triangles=1.0, screen_size=1.0),
            ue.StaticMeshReductionSettings(percent_triangles=0.30, screen_size=0.18),
        ]
        SM_SUB.set_lods(mesh, red_opts)

    lod0 = SM_SUB.get_lod_build_settings(mesh, 0)
    lod0.set_editor_property("use_full_precision_u_vs", True)
    lod0.set_editor_property("use_high_precision_tangent_basis", True)
    lod0.set_editor_property("recompute_normals", False)
    lod0.set_editor_property("recompute_tangents", False)
    SM_SUB.set_lod_build_settings(mesh, 0, lod0)

    nanite = mesh.get_editor_property("nanite_settings")
    if nanite is not None:
        nanite.set_editor_property("enabled", False)
        mesh.set_editor_property("nanite_settings", nanite)

    SM_SUB.remove_collisions(mesh)
    mesh.set_editor_property("allow_cpu_access", False)
    save_asset(mesh)

    bounds = mesh.get_bounding_box()
    return {
        "asset": mesh.get_path_name(),
        "lod_count": int(mesh.get_num_lods()),
        "lod_triangles": [int(mesh.get_num_triangles(i)) for i in range(int(mesh.get_num_lods()))],
        "bounds_min": [round(float(bounds.min.x), 3), round(float(bounds.min.y), 3), round(float(bounds.min.z), 3)],
        "bounds_max": [round(float(bounds.max.x), 3), round(float(bounds.max.y), 3), round(float(bounds.max.z), 3)],
    }


def main() -> None:
    RELEASE_DIR.mkdir(parents=True, exist_ok=True)
    if os.environ.get("R62_SHADERS_ONLY") == "1":
        frac_tex = ASSETS.load_asset(f"{SURF_DIR}/T_BF_Crystal_R6_Fracture")
        if not frac_tex:
            raise RuntimeError("Missing T_BF_Crystal_R6_Fracture for shaders-only update")
        crystal_master = build_crystal_master(frac_tex)
        shield_mat = build_gun_shield_material(frac_tex)
        print("AKM_R62_SHADERS_ONLY_OK", json.dumps({
            "crystal_material": crystal_master.get_path_name(),
            "shield_material": shield_mat.get_path_name(),
        }), flush=True)
        return

    baseline = archive_r5_baseline()
    profile = json.loads(FINISH_PROFILE.read_text(encoding="utf8"))

    textures, frac_tex = import_r6_textures(profile)
    metal_master = build_metal_master(textures["BF_Coat"])
    metal_instances = build_metal_instances(metal_master, textures)
    crystal_master = build_crystal_master(frac_tex)

    material_map = dict(metal_instances)
    material_map["BF_Crystal"] = crystal_master

    body_info = import_body_mesh(material_map)
    shield_mat = build_gun_shield_material(frac_tex)
    shield_1p_info = import_shield_static_mesh(SHIELD_1P_FBX, "SM_AKM_GunShield_1P", shield_mat, two_lods=False)
    shield_3p_info = import_shield_static_mesh(SHIELD_3P_FBX, "SM_AKM_GunShield_Arc", shield_mat, two_lods=True)

    # Sync updated R6.2 Gunsmith framed icon PNG -> UE Texture2D .uasset
    icon_png = Path("D:/FPS3D/FPSGAME/Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_akm_receiver_black_falcon_chassis.png")
    icon_pkg_path = None
    if icon_png.exists():
        icon_tex = import_file(
            icon_png,
            "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms",
            "ue_akm_receiver_black_falcon_chassis",
            ue.TextureFactory(),
        )
        icon_tex.set_editor_property("srgb", True)
        icon_tex.set_editor_property("lod_group", ue.TextureGroup.TEXTUREGROUP_UI)
        icon_tex.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_EDITOR_ICON)
        save_asset(icon_tex)
        icon_pkg_path = icon_tex.get_path_name()

    receipt = {
        "revision": "Black Falcon R6.2 — A762-Grade Sapphire Jewel Crystals + Full-Screen 1P & 3P Sci-Fi Gun Shield + Red Critical State",
        "baseline_r5_backup": baseline,
        "body_mesh": body_info,
        "shield_1p_mesh": shield_1p_info,
        "shield_3p_mesh": shield_3p_info,
        "shield_material": shield_mat.get_path_name(),
        "crystal_material": crystal_master.get_path_name(),
        "fracture_texture": frac_tex.get_path_name(),
        "framed_icon_uasset": icon_pkg_path,
    }
    (RELEASE_DIR / "import_receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf8")
    print("AKM_R62_UE_IMPORT_OK", json.dumps(receipt, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
