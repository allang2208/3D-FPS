"""UE 5.8 authoring script for Meteor (陨星坠落) Cataclysm R9 VFX & Material Upgrade.

Storage contract (FPSGAME):
  - Formal UE assets: /Game/Skills/FireMagic20260921/MeteorCataclysmR8/ (in-place upgrade preserving runtime contract)
  - Zero edits to Hot Oil (NS_OilSeaOfFire), Bronze Torch (NS_TorchFlame), or Vefects source packages.
  - Zero new heavy textures: reuses scanned basalt PBR (T_Rock_M_02_CA/NA), Vefects fire noise/erosion,
    and Mantaflow combustion atlases (T_MeteorImpactFields, T_MeteorWakeFields).
  - Production receipt: F:/FPSGAMEData/ArtProduction/MeteorCataclysmR8_20261128/R9/vfx-import-receipt.json
  - Preserves all legacy V1-V7 assets untouched.

R9 Upgrades over R8.3:
  1. M_MeteorRockR8: Real scanned craggy basalt PBR (T_Rock_M_02_CA + T_Rock_M_02_NA + micro normal) replacing
     uniform Voronoi soccer-ball grid, driven by atmospheric leading-face ablation glow + natural rock cavity seams.
  2. M_MeteorTorchErosionR9 + MI_MeteorFlame01R9 / MI_MeteorFlame02R9 / MI_MeteorTrailFlameR9:
     Independent clones of Vefects/Hot-Oil M_VFX_Erosion + MI_TorchSoft_Flame01/02 with single EyeAdaptationInverse
     for daylight/night stability (zero modification to Hot Oil or Torch source assets).
  3. M_MeteorHeatHazeR9: Lightweight refractive air-shimmer sprite material (T_VFX_Noise_Normal_01).
  4. NS_MeteorMantleR8: Restored 48-point real SM_MeteorClosedRock surface-anchored rotating Vefects flame tongues
     + compact leading-face bow-shock arc + high-speed ablation sparks.
  5. NS_MeteorTrailR8: Aerodynamically tapered 5-layer supersonic comet wake (Vefects streaming core tapering
     width 1.0->0.18, peeled outer crimson tongues, lingering dark charcoal sky smoke, ballistic slag sparks, heat haze).
  6. NS_MeteorGroundFireR8: Cloned directly from Hot Oil's proven NS_TorchFlame/NS_OilSeaOfFire architecture
     (untouched NE_Flame_01 low sprawling fire sea + NE_Flame_02 tall crater/fissure tongues + Vefects NE_Sparkles)
     adapted to Meteor's fissured crater radius with outer-to-inner staged burnout, camera-distance anti-blob cap,
     sparse high-rising charcoal wisps, and scorching air heat-haze.
  7. M_MeteorScorchR8: Deepened charred basalt crater with Hot-Oil-inspired flowing lava convection ripples
     and irregular wide/hairline magma fissures contrasting crisply beneath the dancing flame tongues.
"""
import hashlib
import json
import sys
from pathlib import Path
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
sys.path.insert(0, str(ROOT / "Tools/Skills"))

from build_fireball_assets import API, LIB, TOOLS, ref, emitters, setdata, put, assignments
from build_fireball_torch_burn import setup_emitter
from build_fireball_flames import FLOAT, VEC2, VEC3, POSITION, COLOR
from build_fireball_flight import user_parameter, expression
from build_fireball_slow_burn import smooth
from build_fireball_outer_flame import enable_sprite_usage, connect
from build_fire_magic_spline import compensate_exposure
from meteor_renderer_bindings import bind_impact_attributes
from meteor_flight_surface_recipe import sample_surface, selection, rotate, sample_module

DEST = "/Game/Skills/FireMagic20260921/MeteorCataclysmR8"
RECEIPT_PATH = Path("F:/FPSGAMEData/ArtProduction/MeteorCataclysmR8_20261128/R9/vfx-import-receipt.json")
SAMPLE_HLSL_PATH = ROOT / "Tools/Skills/meteor_combustion_v6_sample.hlsl"

MANTA_WAKE_TEX = "/Game/Skills/FireMagic20260921/MeteorCombustionV6/T_MeteorWakeFields"
MANTA_IMPACT_TEX = "/Game/Skills/FireMagic20260921/MeteorCombustionV6/T_MeteorImpactFields"
NOISE_GRAY_TEX = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Noise_01"
HEAT_NORMAL_TEX = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Noise_Normal_01"
ROCK_CA_TEX = "/Game/RuralAustralia/StaticMeshes/Rocks/Rock_M_02/T_Rock_M_02_CA"
ROCK_NA_TEX = "/Game/RuralAustralia/StaticMeshes/Rocks/Rock_M_02/T_Rock_M_02_NA"

TORCH_DONOR = "/Game/Props/RomanColumn20260915/NS_TorchFlame"
VEF_EROSION_SRC = "/Game/Vefects/Free_Fire/Shared/Materials/M_VFX_Erosion"
TORCH_FLAME01_SRC = "/Game/Props/RomanColumn20260915/MI_TorchSoft_Flame01"
TORCH_FLAME02_SRC = "/Game/Props/RomanColumn20260915/MI_TorchSoft_Flame02"
VEF_SPARKLES_EMITTER = "/Game/Vefects/Free_Fire/Shared/Particles/NE_Sparkles"

EAL = u.EditorAssetLibrary
VEC4 = "/Script/CoreUObject.Vector4f"
HLSL_KIND = "/Script/NiagaraEditor.NiagaraExt_StackInputData_HlslExpression"
SEED = "frac(float(Particles.UniqueID)*.61803398875+.173)"
VAR = "frac(float(Particles.UniqueID)*.41421356237+.317)"
VAR2 = "frac(float(Particles.UniqueID)*.75487766625+.091)"
ANGLE = "(float(Particles.UniqueID)*2.39996323+.4)"
DIR = f"float3(cos({ANGLE}),sin({ANGLE}),0)"
AGE = "Particles.Age"
N = "Particles.NormalizedAge"


def abort_if_in_pie():
    try:
        cmdline = str(u.SystemLibrary.get_command_line()).lower()
        if "-run=" in cmdline or "-nullrhi" in cmdline:
            return
        les = u.get_editor_subsystem(u.LevelEditorSubsystem)
        if les and hasattr(les, "is_in_play_in_editor") and les.is_in_play_in_editor():
            raise RuntimeError("PIE_ACTIVE_ABORT")
    except RuntimeError:
        raise
    except Exception:
        pass


def sha256(path: Path) -> str:
    if not path.is_file():
        return ""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def disk_uasset(asset_path: str) -> Path:
    return ROOT / "Content" / (asset_path.split(".")[0].removeprefix("/Game/") + ".uasset")


def save_asset(asset):
    if isinstance(asset, u.NiagaraSystem):
        if not u.RainAssetEditor.compile_rain(asset, True):
            u.SystemLibrary.collect_garbage()
            if not u.RainAssetEditor.compile_rain(asset, True):
                raise RuntimeError("Niagara compile failed: " + asset.get_path_name())
    if not EAL.save_loaded_asset(asset, False):
        raise RuntimeError("Save failed: " + asset.get_path_name())
    u.log("METEOR_R9_SAVED " + asset.get_path_name())
    return asset


def create_or_reset_material(asset_path: str):
    if EAL.does_asset_exist(asset_path):
        mat = u.load_asset(asset_path)
        LIB.delete_all_material_expressions(mat)
    else:
        folder, name = asset_path.rsplit("/", 1)
        mat = TOOLS.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError("Failed to create/load material: " + asset_path)
    return mat


def copy_asset_fresh(src_path: str, dst_path: str, reuse_existing: bool = False):
    if EAL.does_asset_exist(dst_path):
        if reuse_existing:
            asset = u.load_asset(dst_path)
            if asset:
                return asset
        EAL.delete_asset(dst_path)
        u.SystemLibrary.collect_garbage()
    asset = EAL.duplicate_asset(src_path, dst_path)
    if not asset:
        raise RuntimeError(f"Failed to duplicate {src_path} -> {dst_path}")
    return asset


def make_helpers(mat, label: str):
    def node(cls, **props):
        n = LIB.create_material_expression(mat, cls)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def wire(src, ch, dst, pin):
        if not LIB.connect_material_expressions(src, ch, dst, pin):
            raise RuntimeError(f"{label} wire failed -> {pin}")

    def out(src, ch, prop):
        if not LIB.connect_material_property(src, ch, prop):
            raise RuntimeError(f"{label} output failed -> {prop}")

    def scalar(name, val):
        return node(u.MaterialExpressionScalarParameter, parameter_name=name, default_value=float(val))

    def vector(name, val):
        return node(u.MaterialExpressionVectorParameter, parameter_name=name, default_value=val)

    def custom(code, inputs, kind=u.CustomMaterialOutputType.CMOT_FLOAT1):
        pins = []
        for k in inputs:
            p = u.CustomInput()
            p.set_editor_property("input_name", k)
            pins.append(p)
        n = node(u.MaterialExpressionCustom, code=code, inputs=pins, output_type=kind)
        for k, (expr, ch) in inputs.items():
            wire(expr, ch, n, k)
        return n

    return node, wire, out, scalar, vector, custom


def compile_and_save_mat(mat, label: str):
    errors = [str(e) for e in LIB.recompile_material(mat)]
    if errors:
        raise RuntimeError(f"{label} compile failed:\n" + "\n".join(errors))
    if hasattr(u, "DragonBreathAuthorLibrary"):
        u.DragonBreathAuthorLibrary.compile_material_assets([mat])
    save_asset(mat)
    return mat


# ==============================================================================
# MATERIALS
# ==============================================================================

def build_rock_material():
    """R9: Real scanned basalt PBR (T_Rock_M_02_CA/NA) + atmospheric leading-face ablation cap + natural rock cavity seams."""
    ap = f"{DEST}/M_MeteorRockR8"
    mat = create_or_reset_material(ap)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)

    ca_tex = u.load_asset(ROCK_CA_TEX)
    na_tex = u.load_asset(ROCK_NA_TEX)
    noise_tex = u.load_asset(NOISE_GRAY_TEX)
    if not ca_tex or not na_tex or not noise_tex:
        raise RuntimeError("Missing scanned rock PBR or noise textures for M_MeteorRockR8")

    node, wire, out, scalar, vector, custom = make_helpers(mat, "M_MeteorRockR8")
    uv = node(u.MaterialExpressionTextureCoordinate)
    wnorm = node(u.MaterialExpressionVertexNormalWS)
    time = node(u.MaterialExpressionTime)
    heat_p = scalar("Heat", 1.0)
    flight_dir = vector("FlightDir", u.LinearColor(0.0, 0.0, -1.0, 0.0))

    # Scanned PBR albedo/roughness + tangent-space macro & micro rock normals (T_Rock_M_02_NA is packed Linear Color RG!)
    ca_samp = node(u.MaterialExpressionTextureSample, texture=ca_tex, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    wire(uv, "", ca_samp, "UVs")
    na_macro = node(u.MaterialExpressionTextureSample, texture=na_tex, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    wire(uv, "", na_macro, "UVs")

    uv_micro = custom("return UV * 4.5;", {"UV": (uv, "")}, u.CustomMaterialOutputType.CMOT_FLOAT2)
    na_micro = node(u.MaterialExpressionTextureSample, texture=na_tex, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    wire(uv_micro, "", na_micro, "UVs")

    noise_obj = node(
        u.MaterialExpressionTextureObject,
        texture=noise_tex,
        sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE,
    )

    # Unpack Linear-Color RG normal channels and blend macro + micro scanned normals for sharp craggy basalt relief
    rock_n = custom(
        """float2 mxy = Macro.rg * 2.0 - 1.0;
float2 dxy = Micro.rg * 2.0 - 1.0;
float2 xy = (mxy + dxy * 0.42) * 1.15;
float z = sqrt(saturate(1.0 - dot(xy, xy)));
return normalize(float3(xy, max(0.25, z)));""",
        {"Macro": (na_macro, "RGB"), "Micro": (na_micro, "RGB")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )

    # Thermal ablation field: leading face white-hot atmospheric compression + irregular deep rock crevices
    thermal = custom(
        """float lum = dot(CARGB, float3(0.299, 0.587, 0.114));
float roughScan = CAA;
float slope = saturate(length(NA.xy) * 1.45);
float n1 = Texture2DSample(NoiseTex, NoiseTexSampler, UV * 1.65 + float2(0.11, 0.37)).r;
float n2 = Texture2DSample(NoiseTex, NoiseTexSampler, UV * 4.40 + float2(-0.23, 0.19) + n1 * 0.25).r;
float nFlow = Texture2DSample(NoiseTex, NoiseTexSampler, UV * 2.80 + float2(0.0, -T * 0.45)).r;

// True rock cavity crevices (irregular, clustered by low-freq patch mask so broad dark basalt slabs remain cold)
float cavity = saturate((0.52 - lum) * 2.4 + slope * 0.42);
float patchGate = smoothstep(0.36, 0.78, n1 * 0.65 + n2 * 0.35);
float seam = smoothstep(0.34, 0.86, cavity + (n2 - 0.5) * 0.35) * patchGate;
float seamCore = smoothstep(0.62, 0.94, cavity + (n2 - 0.42) * 0.28) * patchGate;

// Atmospheric re-entry leading-face ablation cap (turns off automatically when FlightDir == 0 on broken debris!)
float fdLen = length(FlightDir);
float3 fd = fdLen > 0.01 ? (FlightDir / fdLen) : float3(0.0, 0.0, 0.0);
float leadDot = dot(normalize(WNorm), fd);
float leadMask = smoothstep(-0.08, 0.86, leadDot + (n1 - 0.5) * 0.30 + (nFlow - 0.5) * 0.16) * saturate(fdLen * 4.0);
float bowPlasma = pow(leadMask, 1.85) * (0.65 + 0.35 * nFlow);
// Trailing flank embers fade smoothly toward the dark charred rear face
float flankHeat = smoothstep(-0.45, 0.55, leadDot) * 0.72 + 0.28;

float h = saturate(Heat);
float pulse = 0.86 + 0.14 * sin(T * 7.2 + n1 * 6.283);
float glow = saturate(bowPlasma * 1.05 + seam * flankHeat * (0.68 + 0.35 * leadMask) * pulse) * h;
float core = saturate(pow(leadMask, 3.0) * 0.95 + seamCore * flankHeat * 0.80) * h;
return float4(glow, core, lum, roughScan);""",
        {
            "UV": (uv, ""),
            "CARGB": (ca_samp, "RGB"),
            "CAA": (ca_samp, "A"),
            "NA": (rock_n, ""),
            "WNorm": (wnorm, ""),
            "FlightDir": (flight_dir, "RGB"),
            "Heat": (heat_p, ""),
            "T": (time, ""),
            "NoiseTex": (noise_obj, ""),
        },
        u.CustomMaterialOutputType.CMOT_FLOAT4,
    )

    # Charred volcanic basalt base color preserving authentic scan variation & sunlit mineral edges
    base = custom(
        """float3 gray = dot(CARGB, float3(0.2126, 0.7152, 0.0722)).xxx;
float3 charred = lerp(gray, CARGB, 0.32) * float3(0.18, 0.15, 0.135);
charred = clamp(charred, float3(0.018, 0.015, 0.014), float3(0.12, 0.095, 0.082));
return lerp(charred, float3(0.22, 0.045, 0.012), saturate(M.x * 0.85));""",
        {"CARGB": (ca_samp, "RGB"), "M": (thermal, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    rough = custom(
        "return lerp(clamp(0.68 + M.w * 0.28, 0.68, 0.96), 0.34, saturate(M.x));",
        {"M": (thermal, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT1,
    )
    spec = node(u.MaterialExpressionConstant, r=0.28)
    emit_raw = custom(
        """float m = saturate(M.x);
float c0 = saturate(M.y);
float3 col = lerp(float3(0.75, 0.032, 0.002), float3(2.45, 0.36, 0.018), smoothstep(0.08, 0.52, m));
col = lerp(col, float3(4.6, 1.55, 0.24), smoothstep(0.50, 0.88, m + c0 * 0.25));
col = lerp(col, float3(6.8, 3.8, 1.35), smoothstep(0.75, 0.99, c0));
return col * (m * 2.2 + c0 * 3.8);""",
        {"M": (thermal, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    inv = node(u.MaterialExpressionEyeAdaptationInverse)
    inv_pin = str(LIB.get_material_expression_input_names(inv)[0])
    wire(emit_raw, "", inv, inv_pin)

    slab = node(u.MaterialExpressionSubstrateShadingModels, shading_model_override=u.MaterialShadingModel.MSM_DEFAULT_LIT)
    slab_pins = [str(p) for p in LIB.get_material_expression_input_names(slab)]
    for pin, expr in [("BaseColor", base), ("Normal", rock_n), ("Roughness", rough), ("Specular", spec)]:
        if pin in slab_pins:
            wire(expr, "", slab, pin)
    epin = next((p for p in slab_pins if "emissive" in p.lower()), None)
    if epin:
        wire(inv, "", slab, epin)

    out(base, "", u.MaterialProperty.MP_BASE_COLOR)
    out(rock_n, "", u.MaterialProperty.MP_NORMAL)
    out(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    out(spec, "", u.MaterialProperty.MP_SPECULAR)
    out(inv, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    out(slab, "", u.MaterialProperty.MP_FRONT_MATERIAL)
    return compile_and_save_mat(mat, "M_MeteorRockR8")


def build_torch_erosion_materials():
    """R9: Independent clones of Vefects/Hot-Oil M_VFX_Erosion + MI_TorchSoft_Flame01/02 with single EyeAdaptationInverse.

    Never edits /Game/Vefects/... or /Game/Props/RomanColumn20260915/... or HotOil assets.
    """
    parent_path = f"{DEST}/M_MeteorTorchErosionR9"
    parent = copy_asset_fresh(VEF_EROSION_SRC, parent_path, reuse_existing=True)
    parent.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    parent.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_BEFORE_DOF)
    parent.set_editor_property("output_translucent_velocity", False)
    parent.set_editor_property("is_translucency_velocity_from_depth", False)
    parent.set_editor_property("enable_responsive_aa", True)
    parent.set_editor_property("disable_depth_test", False)
    parent.set_editor_property("two_sided", True)
    enable_sprite_usage(parent)

    # Single EyeAdaptationInverse on EmissiveColor (exact proven pattern from M_FireballTorchErosion)
    if not any(isinstance(n, u.MaterialExpressionEyeAdaptationInverse) for n in LIB.get_material_expressions(parent)):
        old_emit = LIB.get_material_property_input_node(parent, u.MaterialProperty.MP_EMISSIVE_COLOR)
        old_pin = str(LIB.get_material_property_input_node_output_name(parent, u.MaterialProperty.MP_EMISSIVE_COLOR) or "")
        inv = LIB.create_material_expression(parent, u.MaterialExpressionEyeAdaptationInverse)
        inv_pin = str(LIB.get_material_expression_input_names(inv)[0])
        if not LIB.connect_material_expressions(old_emit, old_pin, inv, inv_pin):
            raise RuntimeError("M_MeteorTorchErosionR9 failed to wire EyeAdaptationInverse")
        if not LIB.connect_material_property(inv, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
            raise RuntimeError("M_MeteorTorchErosionR9 failed to connect MP_EMISSIVE_COLOR")
    compile_and_save_mat(parent, "M_MeteorTorchErosionR9")

    # 1. Low sprawling ground fire sea material (Hot Oil NE_Flame_01 clone)
    mi1 = copy_asset_fresh(TORCH_FLAME01_SRC, f"{DEST}/MI_MeteorFlame01R9", reuse_existing=True)
    LIB.set_material_instance_parent(mi1, parent)
    for k, v in [
        ("Emissive_Intensity", 5.2),
        ("DepthFade", 24.0),
        ("Noises_OpacityBoost", 1.25),
        ("Noise_01_Speed_X", 0.42),
        ("Noise_01_Speed_Y", 0.68),
    ]:
        LIB.set_material_instance_scalar_parameter_value(mi1, k, float(v))
    enable_sprite_usage(parent, mi1)
    LIB.update_material_instance(mi1)
    save_asset(mi1)

    # 2. Tall roaring core/fissure flame tongue material (Hot Oil NE_Flame_02 clone)
    mi2 = copy_asset_fresh(TORCH_FLAME02_SRC, f"{DEST}/MI_MeteorFlame02R9", reuse_existing=True)
    LIB.set_material_instance_parent(mi2, parent)
    for k, v in [
        ("Emissive_Intensity", 7.4),
        ("DepthFade", 18.0),
        ("Noises_OpacityBoost", 1.22),
        ("Noise_01_Speed_X", 0.48),
        ("Noise_01_Speed_Y", 0.80),
    ]:
        LIB.set_material_instance_scalar_parameter_value(mi2, k, float(v))
    enable_sprite_usage(parent, mi2)
    LIB.update_material_instance(mi2)
    save_asset(mi2)

    # 3. High-speed supersonic comet trail & rock mantle tongue material
    mi_trail = copy_asset_fresh(TORCH_FLAME02_SRC, f"{DEST}/MI_MeteorTrailFlameR9", reuse_existing=True)
    LIB.set_material_instance_parent(mi_trail, parent)
    for k, v in [
        ("Emissive_Intensity", 6.4),
        ("DepthFade", 10.0),
        ("Noises_OpacityBoost", 1.18),
        ("Noise_01_Speed_X", 0.28),
        ("Noise_01_Speed_Y", 1.20),
    ]:
        LIB.set_material_instance_scalar_parameter_value(mi_trail, k, float(v))
    enable_sprite_usage(parent, mi_trail)
    LIB.update_material_instance(mi_trail)
    save_asset(mi_trail)

    return parent, mi1, mi2, mi_trail


def build_heat_haze_material():
    """R9: Lightweight scorching air refraction sprite material (self-contained, zero Vefects edits)."""
    ap = f"{DEST}/M_MeteorHeatHazeR9"
    mat = create_or_reset_material(ap)
    for k, v in dict(
        blend_mode=u.BlendMode.BLEND_TRANSLUCENT,
        shading_model=u.MaterialShadingModel.MSM_UNLIT,
        two_sided=True,
        disable_depth_test=False,
        refraction_method=u.RefractionMode.RM_INDEX_OF_REFRACTION,
        translucency_pass=u.MaterialTranslucencyPass.MTP_BEFORE_DOF,
        refraction_depth_bias=2.0,
        enable_responsive_aa=True,
        output_translucent_velocity=False,
        is_translucency_velocity_from_depth=False,
    ).items():
        mat.set_editor_property(k, v)
    enable_sprite_usage(mat)

    noise_n = u.load_asset(HEAT_NORMAL_TEX)
    if not noise_n:
        raise RuntimeError("Missing heat-haze normal texture: " + HEAT_NORMAL_TEX)

    node, wire, out, scalar, vector, custom = make_helpers(mat, "M_MeteorHeatHazeR9")
    uv = node(u.MaterialExpressionTextureCoordinate)
    time = node(u.MaterialExpressionTime)
    pcol = node(u.MaterialExpressionParticleColor)
    strength_p = scalar("HeatStrength", 0.042)

    uv_a = custom("return UV * 2.2 + float2(T * 0.24, -T * 0.95);", {"UV": (uv, ""), "T": (time, "")}, u.CustomMaterialOutputType.CMOT_FLOAT2)
    uv_b = custom("return UV * 3.6 + float2(-T * 0.31, -T * 1.45);", {"UV": (uv, ""), "T": (time, "")}, u.CustomMaterialOutputType.CMOT_FLOAT2)
    samp_a = node(u.MaterialExpressionTextureSample, texture=noise_n, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    samp_b = node(u.MaterialExpressionTextureSample, texture=noise_n, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    wire(uv_a, "", samp_a, "UVs")
    wire(uv_b, "", samp_b, "UVs")

    blend_n = custom(
        "float3 n = float3((A.xy + B.xy * 0.65) * 0.55, max(0.35, A.z)); return normalize(n);",
        {"A": (samp_a, "RGB"), "B": (samp_b, "RGB")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    mask = custom(
        "float r = length((UV - 0.5) * 2.0); float radial = (1.0 - smoothstep(0.28, 0.96, r)); return radial * radial * A;",
        {"UV": (uv, ""), "A": (pcol, "A")},
        u.CustomMaterialOutputType.CMOT_FLOAT1,
    )
    df = node(u.MaterialExpressionDepthFade, fade_distance_default=22.0)
    df_pin = str(LIB.get_material_expression_input_names(df)[0])
    wire(mask, "", df, df_pin)

    ior = custom("return 1.0 + M * S;", {"M": (df, ""), "S": (strength_p, "")})
    op = custom("return M * 0.012;", {"M": (df, "")})

    out(blend_n, "", u.MaterialProperty.MP_NORMAL)
    out(ior, "", u.MaterialProperty.MP_REFRACTION)
    out(op, "", u.MaterialProperty.MP_OPACITY)
    return compile_and_save_mat(mat, "M_MeteorHeatHazeR9")


def build_mantaflow_flame_material(mat_name: str, tex_path: str, energy_boost: float, smoke_dark_weight: float):
    """BLEND_ALPHA_COMPOSITE Mantaflow 64-frame realistic combustion with dark body contrast & single EyeAdaptationInverse."""
    ap = f"{DEST}/{mat_name}"
    mat = create_or_reset_material(ap)
    for k, v in dict(
        blend_mode=u.BlendMode.BLEND_ALPHA_COMPOSITE,
        shading_model=u.MaterialShadingModel.MSM_UNLIT,
        translucency_pass=u.MaterialTranslucencyPass.MTP_BEFORE_DOF,
        two_sided=True,
        disable_depth_test=False,
        enable_responsive_aa=True,
        allow_front_layer_translucency=False,
        output_translucent_velocity=False,
        is_translucency_velocity_from_depth=False,
    ).items():
        mat.set_editor_property(k, v)
    enable_sprite_usage(mat)

    tex = u.load_asset(tex_path)
    if not tex:
        raise RuntimeError("Missing Mantaflow atlas: " + tex_path)
    sample_hlsl = SAMPLE_HLSL_PATH.read_text(encoding="utf-8")

    node, wire, out, scalar, vector, custom = make_helpers(mat, mat_name)
    uv = node(u.MaterialExpressionTextureCoordinate)
    dyn = node(u.MaterialExpressionDynamicParameter, param_names=["SourceAge", "Mirror", "Energy", "SmokeMix"])
    pcol = node(u.MaterialExpressionParticleColor)
    atlas = node(u.MaterialExpressionTextureObject, texture=tex, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)

    fields = custom(
        sample_hlsl,
        {"UV": (uv, ""), "Dynamic": (dyn, "RGBA"), "Atlas": (atlas, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT4,
    )
    opacity = custom(
        f"""float f = max(0.0, Fields.r - 0.004);
float s = max(0.0, Fields.b - 0.007);
float flameOp = 1.0 - exp(-f * 4.3);
float smokeOp = (1.0 - exp(-s * 2.8)) * saturate(Dynamic.w) * {smoke_dark_weight:.3f};
return saturate(max(flameOp, smokeOp)) * Alpha;""",
        {"Fields": (fields, ""), "Dynamic": (dyn, "RGBA"), "Alpha": (pcol, "A")},
        u.CustomMaterialOutputType.CMOT_FLOAT1,
    )
    df = node(u.MaterialExpressionDepthFade, fade_distance_default=18.0)
    df_pin = str(LIB.get_material_expression_input_names(df)[0])
    wire(opacity, "", df, df_pin)

    thermal = custom(
        f"""float f = max(0.0, Fields.r - 0.004);
float flameOp = 1.0 - exp(-f * 4.3);
float heat = saturate(Fields.g * 0.78 + sqrt(saturate(Fields.r)) * 0.22);
float3 c = lerp(float3(0.38, 0.008, 0.001), float3(1.35, 0.11, 0.005), smoothstep(0.10, 0.44, heat));
c = lerp(c, float3(2.45, 0.36, 0.016), smoothstep(0.42, 0.76, heat));
c = lerp(c, float3(4.20, 1.45, 0.26), smoothstep(0.76, 0.99, heat));
float fold = lerp(1.0, 0.54 + 0.46 * smoothstep(0.48, 0.96, heat), 1.0 - exp(-f * 2.5));
return c * (0.95 + 3.8 * heat * heat) * fold * {energy_boost:.3f} * max(0.0, Dynamic.z) * flameOp * Tint;""",
        {"Fields": (fields, ""), "Tint": (pcol, "RGB"), "Dynamic": (dyn, "RGBA")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    inv = node(u.MaterialExpressionEyeAdaptationInverse)
    inv_pin = str(LIB.get_material_expression_input_names(inv)[0])
    wire(thermal, "", inv, inv_pin)

    premult = node(u.MaterialExpressionMultiply)
    wire(inv, "", premult, "A")
    wire(df, "", premult, "B")

    out(df, "", u.MaterialProperty.MP_OPACITY)
    out(premult, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    return compile_and_save_mat(mat, mat_name)


def build_volumetric_smoke_material():
    """Substrate-lit dark volcanic charcoal ash/smoke plume with incandescent orange crater under-glow."""
    ap = f"{DEST}/M_MeteorSmokeR8"
    mat = create_or_reset_material(ap)
    for k, v in dict(
        blend_mode=u.BlendMode.BLEND_TRANSLUCENT,
        shading_model=u.MaterialShadingModel.MSM_DEFAULT_LIT,
        translucency_lighting_mode=u.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL,
        translucency_pass=u.MaterialTranslucencyPass.MTP_BEFORE_DOF,
        two_sided=True,
        disable_depth_test=False,
        enable_responsive_aa=True,
        allow_front_layer_translucency=False,
        output_translucent_velocity=False,
        is_translucency_velocity_from_depth=False,
    ).items():
        mat.set_editor_property(k, v)
    enable_sprite_usage(mat)

    tex = u.load_asset(MANTA_IMPACT_TEX)
    if not tex:
        raise RuntimeError("Missing Mantaflow smoke atlas: " + MANTA_IMPACT_TEX)
    sample_hlsl = SAMPLE_HLSL_PATH.read_text(encoding="utf-8")

    node, wire, out, scalar, vector, custom = make_helpers(mat, "M_MeteorSmokeR8")
    uv = node(u.MaterialExpressionTextureCoordinate)
    dyn = node(u.MaterialExpressionDynamicParameter, param_names=["SourceAge", "Mirror", "UnderGlow", "Unused"])
    pcol = node(u.MaterialExpressionParticleColor)
    atlas = node(u.MaterialExpressionTextureObject, texture=tex, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)

    fields = custom(
        sample_hlsl,
        {"UV": (uv, ""), "Dynamic": (dyn, "RGBA"), "Atlas": (atlas, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT4,
    )
    opacity = custom(
        "float v = max(0.0, Fields.b - 0.0035); return (1.0 - exp(-v * 3.8)) * Alpha;",
        {"Fields": (fields, ""), "Alpha": (pcol, "A")},
        u.CustomMaterialOutputType.CMOT_FLOAT1,
    )
    df = node(u.MaterialExpressionDepthFade, fade_distance_default=22.0)
    df_pin = str(LIB.get_material_expression_input_names(df)[0])
    wire(opacity, "", df, df_pin)

    tint = custom(
        "return Tint * lerp(0.55, 1.40, Fields.a);",
        {"Fields": (fields, ""), "Tint": (pcol, "RGB")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    underglow = custom(
        """float bottom = 1.0 - smoothstep(0.06, 0.92, UV.y);
float rim = smoothstep(0.12, 0.85, Fields.a);
float mass = saturate(Fields.b * 3.0);
float g = saturate(Dynamic.z) * mass * (bottom * 0.95 + rim * 0.28);
return float3(2.45, 0.30, 0.018) * g;""",
        {"UV": (uv, ""), "Fields": (fields, ""), "Dynamic": (dyn, "RGBA")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    inv = node(u.MaterialExpressionEyeAdaptationInverse)
    inv_pin = str(LIB.get_material_expression_input_names(inv)[0])
    wire(underglow, "", inv, inv_pin)

    rough = node(u.MaterialExpressionConstant, r=1.0)
    spec = node(u.MaterialExpressionConstant, r=0.0)
    slab = node(u.MaterialExpressionSubstrateShadingModels, shading_model_override=u.MaterialShadingModel.MSM_DEFAULT_LIT)
    slab_pins = [str(p) for p in LIB.get_material_expression_input_names(slab)]
    for pin, expr in [("BaseColor", tint), ("Roughness", rough), ("Specular", spec), ("Opacity", df)]:
        if pin in slab_pins:
            wire(expr, "", slab, pin)
    epin = next((p for p in slab_pins if "emissive" in p.lower()), None)
    if epin:
        wire(inv, "", slab, epin)

    out(df, "", u.MaterialProperty.MP_OPACITY)
    out(tint, "", u.MaterialProperty.MP_BASE_COLOR)
    out(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    out(spec, "", u.MaterialProperty.MP_SPECULAR)
    out(inv, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    out(slab, "", u.MaterialProperty.MP_FRONT_MATERIAL)
    return compile_and_save_mat(mat, "M_MeteorSmokeR8")


def build_spark_material():
    ap = f"{DEST}/M_MeteorSparkR8"
    mat = create_or_reset_material(ap)
    for k, v in dict(
        blend_mode=u.BlendMode.BLEND_ADDITIVE,
        shading_model=u.MaterialShadingModel.MSM_UNLIT,
        translucency_pass=u.MaterialTranslucencyPass.MTP_BEFORE_DOF,
        two_sided=True,
        output_translucent_velocity=False,
    ).items():
        mat.set_editor_property(k, v)
    enable_sprite_usage(mat)

    node, wire, out, scalar, vector, custom = make_helpers(mat, "M_MeteorSparkR8")
    uv = node(u.MaterialExpressionTextureCoordinate)
    pcol = node(u.MaterialExpressionParticleColor)

    shape = custom(
        """float2 p = (UV - 0.5) * 2.0;
float r2 = p.x * p.x * 3.8 + p.y * p.y * 1.05;
float edgeKill = 1.0 - smoothstep(0.60, 0.98, length(p));
float core = exp(-r2 * 6.2);
float halo = exp(-r2 * 1.9) * 0.42;
float m = saturate(core + halo) * edgeKill * A;
return float4(RGB * (1.8 + core * 3.8) * m, m);""",
        {"UV": (uv, ""), "RGB": (pcol, "RGB"), "A": (pcol, "A")},
        u.CustomMaterialOutputType.CMOT_FLOAT4,
    )
    rgb = custom("return S.xyz;", {"S": (shape, "")}, u.CustomMaterialOutputType.CMOT_FLOAT3)
    alp = custom("return S.w;", {"S": (shape, "")}, u.CustomMaterialOutputType.CMOT_FLOAT1)

    df = node(u.MaterialExpressionDepthFade, fade_distance_default=10.0)
    df_pin = str(LIB.get_material_expression_input_names(df)[0])
    wire(alp, "", df, df_pin)

    out(rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    out(df, "", u.MaterialProperty.MP_OPACITY)
    compensate_exposure(mat)
    return compile_and_save_mat(mat, "M_MeteorSparkR8")


def build_flash_material():
    """Soft organic incandescent flash / compact bow-shock arc (zero cartoon spikes)."""
    ap = f"{DEST}/M_MeteorFlashR8"
    mat = create_or_reset_material(ap)
    for k, v in dict(
        blend_mode=u.BlendMode.BLEND_ADDITIVE,
        shading_model=u.MaterialShadingModel.MSM_UNLIT,
        translucency_pass=u.MaterialTranslucencyPass.MTP_BEFORE_DOF,
        two_sided=True,
        output_translucent_velocity=False,
    ).items():
        mat.set_editor_property(k, v)
    enable_sprite_usage(mat)

    node, wire, out, scalar, vector, custom = make_helpers(mat, "M_MeteorFlashR8")
    uv = node(u.MaterialExpressionTextureCoordinate)
    pcol = node(u.MaterialExpressionParticleColor)
    dyn = node(u.MaterialExpressionDynamicParameter, param_names=["Age", "Energy", "Unused1", "Unused2"])

    shape = custom(
        """float2 p = (UV - 0.5) * 2.0;
float r = length(p);
float edge = 1.0 - smoothstep(0.65, 0.99, r);
float core = exp(-r * r * 7.2);
float glow = exp(-r * r * 2.15) * 0.46;
float m = saturate(core + glow) * edge * A;
float3 col = lerp(RGB, float3(1.0, 0.96, 0.85), core * 0.72);
return float4(col * max(0.0, Dyn.y) * m, m);""",
        {"UV": (uv, ""), "RGB": (pcol, "RGB"), "A": (pcol, "A"), "Dyn": (dyn, "RGBA")},
        u.CustomMaterialOutputType.CMOT_FLOAT4,
    )
    rgb = custom("return S.xyz;", {"S": (shape, "")}, u.CustomMaterialOutputType.CMOT_FLOAT3)
    alp = custom("return S.w;", {"S": (shape, "")}, u.CustomMaterialOutputType.CMOT_FLOAT1)

    df = node(u.MaterialExpressionDepthFade, fade_distance_default=18.0)
    df_pin = str(LIB.get_material_expression_input_names(df)[0])
    wire(alp, "", df, df_pin)

    out(rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    out(df, "", u.MaterialProperty.MP_OPACITY)
    compensate_exposure(mat)
    return compile_and_save_mat(mat, "M_MeteorFlashR8")


def build_blast_wave_material():
    """Smooth aerodynamic ground shockwave disc with subtle noise breakup (zero macaroni squiggles)."""
    ap = f"{DEST}/M_MeteorBlastWaveR8"
    mat = create_or_reset_material(ap)
    for k, v in dict(
        blend_mode=u.BlendMode.BLEND_ALPHA_COMPOSITE,
        shading_model=u.MaterialShadingModel.MSM_UNLIT,
        translucency_pass=u.MaterialTranslucencyPass.MTP_BEFORE_DOF,
        two_sided=True,
        disable_depth_test=False,
        enable_responsive_aa=True,
        output_translucent_velocity=False,
    ).items():
        mat.set_editor_property(k, v)
    enable_sprite_usage(mat)

    noise_tex = u.load_asset(NOISE_GRAY_TEX)
    node, wire, out, scalar, vector, custom = make_helpers(mat, "M_MeteorBlastWaveR8")
    uv = node(u.MaterialExpressionTextureCoordinate)
    pcol = node(u.MaterialExpressionParticleColor)
    dyn = node(u.MaterialExpressionDynamicParameter, param_names=["Phase", "Energy", "RingRadius", "Unused"])
    noise_obj = node(
        u.MaterialExpressionTextureObject,
        texture=noise_tex,
        sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE,
    )

    res = custom(
        """float2 p = UV - 0.5;
float r = length(p);
float ang = atan2(p.y, p.x);
float ph = saturate(Dyn.x);
float n1 = Texture2DSample(NoiseTex, NoiseTexSampler, UV * 3.2 + float2(ph * 0.25, -ph * 0.18)).r;
float n2 = Texture2DSample(NoiseTex, NoiseTexSampler, float2(ang / 6.283185 + 0.5, r * 2.5 - ph * 0.6)).r;
float front = lerp(0.18, 0.455, 1.0 - pow(1.0 - ph, 2.2)) + (n1 - 0.5) * 0.022;
float outerCut = 1.0 - smoothstep(front, front + 0.032, r);
float innerTrail = smoothstep(front - 0.15, front - 0.012, r);
float leadRim = exp(-pow((r - front) / 0.024, 2.0));
float body = (outerCut * innerTrail * 0.62 + leadRim * 0.92) * (0.62 + 0.48 * n2);
float fadeEdge = 1.0 - smoothstep(0.45, 0.495, r);
float alpha = saturate(body * fadeEdge * A);
float3 hot = lerp(RGB * 0.72, float3(1.0, 0.44, 0.08), saturate(leadRim * (1.0 - ph * 0.65)));
return float4(hot * max(0.0, Dyn.y), alpha);""",
        {"UV": (uv, ""), "RGB": (pcol, "RGB"), "A": (pcol, "A"), "Dyn": (dyn, "RGBA"), "NoiseTex": (noise_obj, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT4,
    )
    rgb = custom("return R.xyz;", {"R": (res, "")}, u.CustomMaterialOutputType.CMOT_FLOAT3)
    alp = custom("return R.w;", {"R": (res, "")}, u.CustomMaterialOutputType.CMOT_FLOAT1)

    df = node(u.MaterialExpressionDepthFade, fade_distance_default=8.0)
    df_pin = str(LIB.get_material_expression_input_names(df)[0])
    wire(alp, "", df, df_pin)

    inv = node(u.MaterialExpressionEyeAdaptationInverse)
    inv_pin = str(LIB.get_material_expression_input_names(inv)[0])
    wire(rgb, "", inv, inv_pin)

    premult = node(u.MaterialExpressionMultiply)
    wire(inv, "", premult, "A")
    wire(df, "", premult, "B")

    out(premult, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    out(df, "", u.MaterialProperty.MP_OPACITY)
    return compile_and_save_mat(mat, "M_MeteorBlastWaveR8")


def build_scorch_decal_material():
    """R9: Deep charred crater decal with Hot-Oil-inspired animated lava convection ripples & irregular magma fissures."""
    ap = f"{DEST}/M_MeteorScorchR8"
    mat = create_or_reset_material(ap)
    mat.set_editor_property("material_domain", u.MaterialDomain.MD_DEFERRED_DECAL)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)

    noise_tex = u.load_asset(NOISE_GRAY_TEX)
    node, wire, out, scalar, vector, custom = make_helpers(mat, "M_MeteorScorchR8")
    uv = node(u.MaterialExpressionTextureCoordinate)
    world = node(u.MaterialExpressionWorldPosition)
    time = node(u.MaterialExpressionTime)
    noise_obj = node(
        u.MaterialExpressionTextureObject,
        texture=noise_tex,
        sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE,
    )
    seed = scalar("ImpactSeed", 0.37)
    center = vector("ImpactCenter", u.LinearColor(0.0, 0.0, 0.0, 1.0))
    normal = vector("SurfaceNormal", u.LinearColor(0.0, 0.0, 1.0, 1.0))
    fade = scalar("ScarFade", 1.0)
    heat = scalar("ImpactHeat", 1.0)

    field = custom(
        """float2 p = (UV - 0.5) * 2.0;
float r = length(p);
float ang = atan2(p.y, p.x);
float n1 = Texture2DSample(NoiseTex, NoiseTexSampler, World.xy / 220.0 + Seed).r;
float n2 = Texture2DSample(NoiseTex, NoiseTexSampler, World.xy / 82.0 - Seed * 1.7).r;
float n3 = Texture2DSample(NoiseTex, NoiseTexSampler, World.xy / 34.0 + float2(0.37, 0.71)).r;
// Hot-Oil-inspired live flowing thermal convection sheen inside the molten hearth
float conv1 = Texture2DSample(NoiseTex, NoiseTexSampler, World.xy / 135.0 + float2(T * 0.09, -T * 0.15) + (n1 - 0.5) * 0.35).r;
float conv2 = Texture2DSample(NoiseTex, NoiseTexSampler, World.xy / 64.0 + float2(-T * 0.12, -T * 0.22) + conv1 * 0.30).r;
float convFlow = pow(saturate(conv1 * 0.54 + conv2 * 0.62), 1.85);

// Multi-lobe scorched outer silhouette matching the 5-arm fissure flame sea
float lobe = 0.06 * sin(ang * 5.0 + Seed * 9.0) + 0.04 * cos(ang * 3.0 - Seed * 5.0);
float edge = 1.0 - smoothstep(0.62, 0.99, r + (n1 - 0.5) * 0.24 + lobe);

// Irregular radiating main fractures + secondary warped basalt cracks (high dark-crust vs lava contrast)
float rayAng = abs(sin((ang + (n1 - 0.5) * 0.48 + Seed * 6.283) * 2.5));
float mainRay = (1.0 - smoothstep(0.02, 0.17, rayAng)) * smoothstep(0.08, 0.28, r) * (1.0 - smoothstep(0.45, 0.88, r));

float2 warp = (float2(n1, n2) - 0.5) * 1.35 + (n3 - 0.5) * 0.38;
float2 q = p * 3.4 + warp + float2(Seed * 17.1, Seed * 9.7);
float2 cell = floor(q), f = frac(q);
float d1 = 20.0, d2 = 20.0;
float cellHash = 0.0;
for (int y = -1; y <= 1; y++)
for (int x = -1; x <= 1; x++)
{
    float2 id = cell + float2(x, y);
    float2 rnd = frac(sin(float2(dot(id, float2(127.1, 311.7)), dot(id, float2(269.5, 183.3)))) * 43758.5453);
    float2 delta = float2(x, y) + 0.12 + 0.76 * rnd - f;
    float d = dot(delta, delta);
    if (d < d1) { d2 = d1; d1 = d; cellHash = rnd.x; } else { d2 = min(d2, d); }
}
float gap = sqrt(d2) - sqrt(d1);
float radialHeat = pow(saturate(1.0 - r * 1.05), 1.55);
float crackGate = smoothstep(0.28, 0.82, n2 * 0.60 + cellHash * 0.45 + mainRay * 0.55);
float crackWide = (1.0 - smoothstep(0.012, 0.072, gap)) * (radialHeat + mainRay * 0.42) * crackGate;
float crackHair = (1.0 - smoothstep(0.004, 0.028, gap)) * (radialHeat + mainRay * 0.55) * crackGate;

// Central molten hearth broken by dark charred basalt slabs + live flowing convection glow
float hearth = (1.0 - smoothstep(0.08, 0.44, r + (n1 - 0.5) * 0.20)) * smoothstep(0.32, 0.76, n2 * 0.48 + convFlow * 0.58 + (1.0 - r) * 0.36);
float rayEmber = mainRay * smoothstep(0.26, 0.78, convFlow * 0.65 + n2 * 0.45) * 0.62;
float pulse = 0.84 + 0.16 * sin(T * 4.2 + n1 * 6.283 - r * 4.5);
float magma = saturate((hearth * (0.72 + 0.48 * convFlow) + crackWide * 0.78 + crackHair * 0.85 + rayEmber) * pulse) * edge;

float soot = saturate(edge * (0.82 + 0.20 * (1.0 - smoothstep(0.10, 0.88, r)) + 0.12 * n2));
float bowl = -0.36 * exp(-r * r * 3.2);
float rim = 0.18 * exp(-pow((r - 0.66) * 6.5, 2.0)) * (0.55 + 0.45 * n1);
float2 grad = p * (bowl + rim) + float2(n1 - 0.5, n2 - 0.5) * 0.085 * edge;
return float4(magma, soot, grad);""",
        {"UV": (uv, ""), "World": (world, ""), "T": (time, ""), "Seed": (seed, ""), "NoiseTex": (noise_obj, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT4,
    )

    opacity = custom(
        "return saturate(max(F.y, F.x * 0.95)) * Fade * (1.0 - smoothstep(35.0, 75.0, abs(dot(World - Center, N))));",
        {"F": (field, ""), "Fade": (fade, ""), "World": (world, ""), "Center": (center, "RGB"), "N": (normal, "RGB")},
        u.CustomMaterialOutputType.CMOT_FLOAT1,
    )
    base = custom(
        "return lerp(float3(0.026, 0.020, 0.017), float3(0.008, 0.007, 0.006), saturate(F.y * 0.95 + F.x * 0.45));",
        {"F": (field, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    relief = custom("return normalize(float3(F.zw, 1.0));", {"F": (field, "")}, u.CustomMaterialOutputType.CMOT_FLOAT3)
    glow = custom(
        """float m = saturate(F.x) * saturate(Heat) * saturate(Fade);
float3 c = lerp(float3(0.88, 0.042, 0.002), float3(2.65, 0.42, 0.018), smoothstep(0.08, 0.55, m));
c = lerp(c, float3(4.5, 1.85, 0.34), smoothstep(0.58, 0.98, m));
return c * m * 2.15;""",
        {"F": (field, ""), "Heat": (heat, ""), "Fade": (fade, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    inv = node(u.MaterialExpressionEyeAdaptationInverse)
    inv_pin = str(LIB.get_material_expression_input_names(inv)[0])
    wire(glow, "", inv, inv_pin)
    rough = node(u.MaterialExpressionConstant, r=0.92)
    spec = node(u.MaterialExpressionConstant, r=0.06)

    slab = node(u.MaterialExpressionSubstrateShadingModels, shading_model_override=u.MaterialShadingModel.MSM_DEFAULT_LIT)
    for pin, expr in [("BaseColor", base), ("Normal", relief), ("Roughness", rough), ("Specular", spec), ("Opacity", opacity)]:
        wire(expr, "", slab, pin)
    slab_pins = [str(p) for p in LIB.get_material_expression_input_names(slab)]
    epin = next((p for p in slab_pins if "emissive" in p.lower()), None)
    if epin:
        wire(inv, "", slab, epin)
    decal = node(u.MaterialExpressionSubstrateConvertToDecal)
    dpin = str(LIB.get_material_expression_input_names(decal)[0])
    wire(slab, "", decal, dpin)

    for prop, expr in [
        (u.MaterialProperty.MP_BASE_COLOR, base),
        (u.MaterialProperty.MP_NORMAL, relief),
        (u.MaterialProperty.MP_ROUGHNESS, rough),
        (u.MaterialProperty.MP_SPECULAR, spec),
        (u.MaterialProperty.MP_OPACITY, opacity),
        (u.MaterialProperty.MP_EMISSIVE_COLOR, inv),
        (u.MaterialProperty.MP_FRONT_MATERIAL, decal),
    ]:
        out(expr, "", prop)
    return compile_and_save_mat(mat, "M_MeteorScorchR8")


# ==============================================================================
# NIAGARA HELPERS
# ==============================================================================

def create_clean_system(name: str, params, bounds_min, bounds_max, burst_container=False, defaults=None):
    ap = f"{DEST}/{name}"
    container_src = (
        "/Game/Skills/FireMagic20260921/MeteorImpactReferenceV7/NS_MeteorPressureV7"
        if burst_container
        else "/Game/Skills/FireMagic20260921/RealisticV5/NS_MeteorNaturalAfterfire"
    )
    if burst_container and EAL.does_asset_exist(ap):
        EAL.delete_asset(ap)
        u.SystemLibrary.collect_garbage()
    s = u.load_asset(ap) if EAL.does_asset_exist(ap) else EAL.duplicate_asset(container_src, ap)
    if not s:
        raise RuntimeError(f"Failed to create NiagaraSystem {ap}")
    for e in emitters(s):
        API.call_method("RemoveEmitter", (ref(s, e),))
    existing_vars = {
        str(v.get_editor_property("name"))
        for v in API.call_method("GetUserVariables", (s,)).get_editor_property("user_variables")
    }
    if defaults:
        values = [{"name": "User." + k, "type": typ, "value": val} for k, typ, val in defaults]
        ok = False
        if hasattr(u, "RainAssetEditor") and hasattr(u.RainAssetEditor, "set_fluid_user_defaults"):
            ok = bool(u.RainAssetEditor.set_fluid_user_defaults(s, json.dumps(values)))
        if not ok:
            for k, typ, _ in defaults:
                if ("User." + k) not in existing_vars:
                    user_parameter(s, k, typ)
    else:
        for key, typ in params:
            if ("User." + key) not in existing_vars:
                user_parameter(s, key, typ)
    if burst_container or name in ("NS_MeteorMantleR8", "NS_MeteorTrailR8"):
        s.set_editor_property("warmup_time", 0.0)
        s.set_editor_property("warmup_tick_count", 0)
        s.set_editor_property("determinism", False)
    else:
        s.set_editor_property("warmup_time", 0.30)
        s.set_editor_property("warmup_tick_count", 5)
        s.set_editor_property("determinism", False)
    if burst_container:
        tpl = u.load_asset("/Game/Skills/FireMagic20260921/MeteorImpactReferenceV7/NS_MeteorPressureV7")
        if tpl:
            et = tpl.get_editor_property("effect_type")
            if et:
                s.set_editor_property("effect_type", et)
            once_val = u.RainAssetEditor.read_input(tpl, "", "SystemUpdateScript", "SystemState", "Loop Behavior")
            if once_val:
                put(s, "", "SystemUpdateScript", "SystemState", "Loop Behavior", once_val, "/Script/NiagaraEditor.NiagaraExt_StackInputData_Enum")
        put(s, "", "SystemUpdateScript", "SystemState", "Loop Duration", "(Value=5.0)")
        if abs(float(s.get_editor_property("warmup_time"))) > 1e-4:
            raise RuntimeError(f"Burst system {name} still has nonzero warmup_time!")
    s.set_editor_property("fixed_bounds", u.Box(min=u.Vector(*bounds_min), max=u.Vector(*bounds_max)))
    u.log(
        f"METEOR_R9_SYSTEM_CFG {name} burst={burst_container} "
        f"warmup={s.get_editor_property('warmup_time'):.3f} ticks={s.get_editor_property('warmup_tick_count')}"
    )
    return s


def add_continuous_layer(
    s, name, mat, rate_expr: str, local: bool, spawn: dict, update: dict,
    alignment="CustomAlignment", facing="FaceCamera", pivot_y=0.5, sort_hint=1,
):
    setup_emitter(s, name, mat, 10, local)
    expression(s, name, "EmitterUpdateScript", "SpawnRate", "SpawnRate", rate_expr)
    setdata(
        "SetRendererData",
        u.NiagaraExt_RendererData,
        ref(s, name, renderer=0),
        {
            "SubImageSize": {"X": 1, "Y": 1},
            "bSubImageBlend": False,
            "PivotInUVSpace": {"X": 0.5, "Y": pivot_y},
            "Alignment": alignment,
            "FacingMode": facing,
            "SortOrderHint": sort_hint,
            "bEnableCameraDistanceCulling": True,
            "MinCameraDistance": 0.0,
            "MaxCameraDistance": 16000.0,
        },
    )
    assignments(s, name, "ParticleSpawnScript", spawn)
    assignments(s, name, "ParticleUpdateScript", update)


def add_burst_layer(
    s, name, mat, count_expr: str, delay: float, loop_duration: float, local: bool,
    spawn: dict, update: dict, alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, sort_hint=1,
):
    from build_fireball_flames import trim
    API.call_method("AddEmitter", (s, u.load_asset("/Game/NiagaraExamples/FX_Explosions/Emitters/NE_Core"), name))
    trim(s, name, {
        "EmitterUpdateScript": ["EmitterState"],
        "ParticleSpawnScript": ["InitializeParticle"],
        "ParticleUpdateScript": ["ParticleState"],
    })
    for script in ["ParticleSpawnScript", "ParticleUpdateScript"]:
        EAL.remove_metadata_tag(s, "Fireball.Assignments." + name + "." + script)
    setdata("SetEmitterData", u.NiagaraExt_EmitterData, ref(s, name),
            {"bLocalSpace": local, "SimTarget": "CPUSim", "bInterpolatedSpawning": False})
    setdata(
        "SetRendererData",
        u.NiagaraExt_RendererData,
        ref(s, name, renderer=0),
        {
            "Material": mat.get_path_name(),
            "MaterialUserParamBinding": {"Parameter": {"Name": "None"}},
            "SubImageSize": {"X": 1, "Y": 1},
            "bSubImageBlend": False,
            "PivotInUVSpace": {"X": 0.5, "Y": pivot_y},
            "Alignment": alignment,
            "FacingMode": facing,
            "SortOrderHint": sort_hint,
            "bCastShadows": False,
            "bUseMaterialCutoutTexture": False,
            "CutoutTexture": None,
            "bEnableCameraDistanceCulling": True,
            "MinCameraDistance": 0.0,
            "MaxCameraDistance": 16000.0,
        },
    )
    tpl = u.load_asset("/Game/NiagaraExamples/FX_Explosions/NS_Explosion_Small")
    for key in ["Life Cycle Mode", "Loop Behavior"]:
        val = u.RainAssetEditor.read_input(tpl, "Explosion", "EmitterUpdateScript", "EmitterState", key)
        val = val.replace("NewEnumerator0", "NewEnumerator1").replace('"System"', '"Self"').replace('"Infinite"', '"Once"')
        put(s, name, "EmitterUpdateScript", "EmitterState", key, val, "/Script/NiagaraEditor.NiagaraExt_StackInputData_Enum")
    put(s, name, "EmitterUpdateScript", "EmitterState", "Loop Duration", f"(Value={loop_duration})")
    API.call_method("AddModule", (ref(s, name, "EmitterUpdateScript"), u.load_asset("/Niagara/Modules/Emitter/SpawnBurst_Instantaneous")))
    expression(s, name, "EmitterUpdateScript", "SpawnBurst_Instantaneous", "Spawn Count", count_expr)
    put(s, name, "EmitterUpdateScript", "SpawnBurst_Instantaneous", "Spawn Time", f"(Value={delay})")
    assignments(s, name, "ParticleSpawnScript", spawn)
    assignments(s, name, "ParticleUpdateScript", update)
    if facing == "CustomFacingVector":
        r = ref(s, name, renderer=0)
        vals = json.loads(API.call_method("GetRendererData", (r,)).get_editor_property("property_values"))
        b = vals["SpriteFacingBinding"]
        b["rootName"] = "SpriteFacing"
        b["paramMapVariable"]["name"] = "Particles.SpriteFacing"
        b["dataSetName"] = "SpriteFacing"
        b["cachedDisplayName"] = "Particles.SpriteFacing"
        b["bindingSourceMode"] = "ImplicitFromSource"
        setdata("SetRendererData", u.NiagaraExt_RendererData, r, {"SpriteFacingBinding": b})


def append_set_params(system, emitter, stage, tag_name, fields):
    """Append a tagged SetParameters module at the end of a donor emitter's script without disturbing native curves."""
    tag = f"MeteorR9.{emitter}.{stage}.{tag_name}"
    module = EAL.get_metadata_tag(system, tag)
    field_prop = "particle_spawn_script" if stage == "ParticleSpawnScript" else "particle_update_script"
    topology = API.call_method("GetEmitterTopology", (ref(system, emitter),))
    names = [str(m.get_editor_property("module_name")) for m in topology.get_editor_property(field_prop).get_editor_property("modules")]
    if not module or module not in names:
        entries = []
        for fld, kind in fields:
            entry = u.NiagaraExt_SetParameterEntry()
            entry.import_text(f'(Variable=(Name="{fld}",Type=(ClassStructOrEnum="{kind}",UnderlyingType=2)))')
            entries.append(entry)
        result = API.call_method("AddSetParametersModule", (ref(system, emitter, stage), entries))
        module = str(result.get_editor_property("module_name"))
        EAL.set_metadata_tag(system, tag, module)
    return module


# ==============================================================================
# NIAGARA SYSTEMS (5)
# ==============================================================================

def build_mantle_niagara(trail_flame_mat, flash_mat, spark_mat, rock_profile):
    """R9 NS_MeteorMantleR8: 48-point real rock surface-anchored Vefects fire tongues + sharp bow-shock arc + ablation sparks."""
    s = create_clean_system(
        "NS_MeteorMantleR8",
        [("Fade", FLOAT), ("FlightDirection", VEC3), ("FlightSpeed", FLOAT),
         ("RockAxisX", VEC3), ("RockAxisY", VEC3), ("RockAxisZ", VEC3)],
        (-180, -180, -180),
        (180, 180, 260),
    )
    env = smooth("0", ".08", N) + "*(1-" + smooth(".52", "1", N) + ")"
    fdir = "normalize(User.FlightDirection + float3(0,0,-0.001))"

    # 1. Compact, sharper atmospheric compression bow-shock cupping the leading face
    bow_common = {
        "Particles.Position": (POSITION, f"{fdir} * 32.0 + float3(cos({ANGLE}), sin({ANGLE}), 0) * (8.0 * {SEED})"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, f"-{fdir}"),
        "Particles.SpriteRotation": (FLOAT, f"{VAR}*360.0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(118, 102) * (0.88 + 0.22 * {VAR})"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, 0.62, 0.16, 0.68 * saturate(User.Fade) * {env})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4({N}, 2.8, 0, 0)"),
    }
    add_continuous_layer(
        s, "BowShockGlow", flash_mat, "20.0 * saturate(User.Fade)", True,
        {"Particles.Lifetime": (FLOAT, "0.12"), **bow_common},
        bow_common, alignment="Unaligned", pivot_y=0.5, sort_hint=3,
    )

    # 2. 48-point surface-anchored rotating Vefects erosion flame tongues shearing off the rock
    anchor = rotate("Particles.MeteorSurfaceAnchor")
    surf_n = rotate("Particles.MeteorSurfaceNormal")
    tongue_vis = {
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(64 + 28*{VAR}, 130 + 54*{SEED}) * float2(lerp(1.05, 0.36, {N}), lerp(0.88, 1.38, {N}))"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, lerp(0.62, 0.08, {N}), lerp(0.18, 0.008, {N}), 0.88 * saturate(User.Fade) * {env})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(0.02 + 0.76 * pow({N}, 1.35), 1.0, 1.0, 1.0)"),
        "Particles.MaterialRandom": (FLOAT, VAR),
    }
    tongue_rooted = {
        "Particles.Position": (POSITION, f"{anchor} - {fdir} * ({AGE} * (82.0 + 52.0 * {SEED}))"),
        "Particles.SpriteAlignment": (VEC3, f"normalize(-{fdir} + {surf_n} * 0.28 + float3(0,0,0.001))"),
    }
    add_continuous_layer(
        s, "RockSurfaceTongues", trail_flame_mat, "125.0 * saturate(User.Fade)", True,
        {"Particles.Lifetime": (FLOAT, f"0.17 + 0.09 * {VAR}"), **tongue_vis},
        {**tongue_vis, **tongue_rooted}, alignment="CustomAlignment", pivot_y=0.84, sort_hint=2,
    )
    # Inject real 48-point mesh surface anchor sampling right into RockSurfaceTongues spawn script BEFORE Root sets Position
    EAL.remove_metadata_tag(s, "Meteor.FlightSurface.RockSurfaceTongues.Samples")
    sample_module(s, "RockSurfaceTongues", "Samples", {
        "Particles.MeteorSurfaceAnchor": (VEC3, selection(rock_profile["points"], "position")),
        "Particles.MeteorSurfaceNormal": (VEC3, selection(rock_profile["points"], "normal")),
    })
    EAL.remove_metadata_tag(s, "Meteor.FlightSurface.RockSurfaceTongues.Root")
    sample_module(s, "RockSurfaceTongues", "Root", {
        "Particles.Position": (POSITION, anchor),
        "Particles.SpriteAlignment": (VEC3, f"normalize(-{fdir} + {surf_n} * 0.28 + float3(0,0,0.001))"),
    })

    # 3. High-speed ablation slag sparks shearing off the heated rock perimeter
    z_s = f"({SEED}*1.5 - 0.75)"
    rad_xy = f"sqrt(max(0.05, 1.0 - ({z_s})*({z_s})))"
    surf = f"float3({rad_xy}*cos({ANGLE}), {rad_xy}*sin({ANGLE}), {z_s})"
    ab_pos = f"{surf} * (38.0 + 18.0 * {N}) - {fdir} * ({AGE} * (210.0 + 160.0 * {SEED}))"
    ab_common = {
        "Particles.Position": (POSITION, ab_pos),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, f"-{fdir}"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(3.6 + 2.2*{VAR}, 24.0 + 28.0*{SEED}) * (1.0 - 0.45*{N})"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, lerp(0.84, 0.16, {N}), lerp(0.36, 0.015, {N}), 0.96 * saturate(User.Fade) * (1.0 - {smooth('.45','1',N)}))"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4({N}, 1.0, 0, 0)"),
    }
    add_continuous_layer(
        s, "AblationEmbers", spark_mat, "58.0 * saturate(User.Fade)", True,
        {"Particles.Lifetime": (FLOAT, f"0.18 + 0.14 * {VAR2}"), **ab_common},
        ab_common, alignment="CustomAlignment", pivot_y=0.5, sort_hint=4,
    )

    bind_impact_attributes(s)
    return save_asset(s)


def build_trail_niagara(trail_flame_mat, flame01_mat, manta_flame_mat, smoke_mat, spark_mat, heat_haze_mat):
    """R9 NS_MeteorTrailR8: Aerodynamically tapered 5-layer supersonic comet wake (Vefects tongues + dark charcoal smoke + sparks + heat haze)."""
    s = create_clean_system(
        "NS_MeteorTrailR8",
        [("Fade", FLOAT), ("FlightDirection", VEC3), ("FlightSpeed", FLOAT),
         ("PreviousPosition", POSITION), ("CurrentPosition", POSITION), ("VisualScale", FLOAT)],
        (-2800, -2800, -2800),
        (2800, 2800, 2800),
    )
    sc = "max(User.VisualScale, 1.0)"
    fdir = "normalize(User.FlightDirection + float3(0,0,-0.001))"
    # Quick post-impact flame collapse multiplier (when User.Fade drops to 0 on impact, lingering trail flames cool rapidly!)
    live_cool = "lerp(0.38, 1.0, saturate(User.Fade))"
    env_fire = smooth("0", ".04", N) + "*(1-" + smooth(".36", "1", N) + ")"
    env_smoke = smooth("0", ".10", N) + "*(1-" + smooth(".42", "1", N) + ")"

    # Build orthonormal cross basis perpendicular to FlightDirection so radial offset wraps the 28-deg slanted trajectory cleanly!
    side_a = f"normalize(cross({fdir}, float3(0,0,1) + float3(0.001,0,0)))"
    side_b = f"normalize(cross({fdir}, {side_a}))"
    ring_dir = f"({side_a} * cos({ANGLE}) + {side_b} * sin({ANGLE}))"

    # 1. Aerodynamically Tapered Vefects Flowing Comet Core (lush roaring base -> razor-sharp flickering flame tail!)
    core_off = f"{ring_dir} * (8.0 + 16.0 * {SEED}) * {sc}"
    core_w = f"(98.0 + 34.0 * {VAR}) * {sc} * lerp(1.08, 0.16, pow({N}, 0.85))"
    core_h = f"(158.0 + 66.0 * {SEED}) * {sc} * lerp(0.90, 1.56, {N})"
    core_app = {
        "Particles.SpriteAlignment": (VEC3, f"-{fdir}"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2({core_w}, {core_h})"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, lerp(0.64, 0.06, pow({N}, 0.85)), lerp(0.18, 0.005, {N}), 0.90 * {env_fire} * {live_cool})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(0.02 + 0.86 * pow({N}, 1.35), 1.0, 1.0, 1.0)"),
        "Particles.MaterialRandom": (FLOAT, VAR),
    }
    add_continuous_layer(
        s, "CometCoreStream", trail_flame_mat, f"clamp(User.FlightSpeed / ({sc} * 5.0), 145.0, 320.0) * saturate(User.Fade)", False,
        {
            "Particles.Lifetime": (FLOAT, f"0.18 + 0.10 * {SEED}"),
            "Particles.Position": (POSITION, f"lerp(User.PreviousPosition, User.CurrentPosition, {SEED}) + {core_off}"),
            "Particles.Velocity": (VEC3, f"-{fdir} * (95.0 + 65.0 * {VAR}) + {core_off} * 0.45"),
            **core_app,
        },
        {
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.Velocity": (VEC3, "Particles.Velocity * exp(-4.0 * Engine.DeltaTime)"),
            **core_app,
        },
        alignment="CustomAlignment", pivot_y=0.80, sort_hint=3,
    )

    # 2. Torn Outer Crimson Flame Tongues peeling asymmetrically off the slipstream flanks
    torn_off = f"{ring_dir} * (16.0 + 24.0 * {VAR}) * {sc}"
    torn_w = f"(82.0 + 34.0 * {SEED}) * {sc} * lerp(1.0, 0.14, pow({N}, 0.78))"
    torn_h = f"(136.0 + 58.0 * {VAR2}) * {sc} * lerp(0.84, 1.48, {N})"
    torn_app = {
        "Particles.SpriteAlignment": (VEC3, f"normalize(-{fdir} + {ring_dir} * (0.18 + 0.16 * {N}))"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2({torn_w}, {torn_h})"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, lerp(0.36, 0.03, {N}), lerp(0.05, 0.002, {N}), 0.68 * {env_fire} * {live_cool})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(0.04 + 0.86 * pow({N}, 1.30), 1.0, 1.0, 1.0)"),
        "Particles.MaterialRandom": (FLOAT, SEED),
    }
    add_continuous_layer(
        s, "TornFlameTongues", flame01_mat, f"clamp(User.FlightSpeed / ({sc} * 10.5), 65.0, 145.0) * saturate(User.Fade)", False,
        {
            "Particles.Lifetime": (FLOAT, f"0.20 + 0.11 * {VAR}"),
            "Particles.Position": (POSITION, f"lerp(User.PreviousPosition, User.CurrentPosition, {VAR}) + {torn_off}"),
            "Particles.Velocity": (VEC3, f"-{fdir} * (55.0 + 45.0 * {SEED}) + {torn_off} * 1.15"),
            **torn_app,
        },
        {
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.Velocity": (VEC3, "Particles.Velocity * exp(-3.6 * Engine.DeltaTime)"),
            **torn_app,
        },
        alignment="CustomAlignment", pivot_y=0.76, sort_hint=2,
    )

    # 3. Continuous Dark Volcanic Charcoal Smoke Streak (dense overlapping ribbon across the 28-deg sky, zero beaded dots!)
    sm_off = f"{ring_dir} * (8.0 + 20.0 * {SEED}) * {sc}"
    sm_app = {
        "Particles.SpriteAlignment": (VEC3, "float3(0,0,1)"),
        "Particles.SpriteRotation": (FLOAT, f"{VAR}*360.0 + {AGE}*(18.0 - 36.0*{SEED})"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(108, 120) * {sc} * (0.85 + 0.30 * {VAR}) * (0.72 + 1.38 * pow({N}, 0.78))"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(0.11, 0.10, 0.095, 0.72 * {env_smoke})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(0.18 + 0.82 * {N}, {SEED}, 0.38 * pow(1.0 - {N}, 2.6), 0)"),
    }
    add_continuous_layer(
        s, "VolcanicWakeSmoke", smoke_mat, f"clamp(User.FlightSpeed / ({sc} * 8.0), 90.0, 165.0) * saturate(User.Fade)", False,
        {
            "Particles.Lifetime": (FLOAT, f"1.30 + 0.80 * {SEED}"),
            "Particles.Position": (POSITION, f"lerp(User.PreviousPosition, User.CurrentPosition, {VAR2}) + {sm_off}"),
            "Particles.Velocity": (VEC3, f"-{fdir} * 26.0 + {sm_off} * 0.65 + float3(0,0,34)"),
            **sm_app,
        },
        {
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.Velocity": (VEC3, "Particles.Velocity * exp(-1.55 * Engine.DeltaTime) + float3(0,0,22) * Engine.DeltaTime"),
            **sm_app,
        },
        alignment="Unaligned", pivot_y=0.5, sort_hint=0,
    )

    # 4. Luminous Dragged Slag Sparks shearing out of the supersonic wake
    sp_off = f"{ring_dir} * (14.0 + 30.0 * {VAR}) * {sc}"
    sp_app = {
        "Particles.SpriteAlignment": (VEC3, "normalize(Particles.Velocity + float3(0,0,-0.001))"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(4.0 + 2.6*{VAR}, 28.0 + 38.0*{SEED}) * (1.0 - 0.42*{N})"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, lerp(0.84, 0.14, {N}), lerp(0.32, 0.012, {N}), 0.96 * (1.0 - {smooth('.48','1',N)}))"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4({N}, 1.0, 0, 0)"),
    }
    add_continuous_layer(
        s, "TrailSparks", spark_mat, "115.0 * saturate(User.Fade)", False,
        {
            "Particles.Lifetime": (FLOAT, f"0.48 + 0.42 * {SEED}"),
            "Particles.Position": (POSITION, f"lerp(User.PreviousPosition, User.CurrentPosition, {SEED}) + {sp_off}"),
            "Particles.Velocity": (VEC3, f"{fdir} * (110.0 + 180.0 * {VAR}) + {sp_off} * 1.65"),
            **sp_app,
        },
        {
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.Velocity": (VEC3, "Particles.Velocity * exp(-1.65 * Engine.DeltaTime) + float3(0,0,-420) * Engine.DeltaTime"),
            **sp_app,
        },
        alignment="CustomAlignment", pivot_y=0.5, sort_hint=4,
    )

    # 5. Subtle Scorching Air Refraction Envelope trailing the meteor
    hz_app = {
        "Particles.SpriteAlignment": (VEC3, f"-{fdir}"),
        "Particles.SpriteRotation": (FLOAT, f"{VAR}*360.0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(115, 175) * {sc} * lerp(0.85, 1.35, {N})"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1,1,1, 0.75 * {smooth('0','.12',N)} * (1.0 - {smooth('.50','1',N)}))"),
    }
    add_continuous_layer(
        s, "TrailHeatHaze", heat_haze_mat, "20.0 * saturate(User.Fade)", False,
        {
            "Particles.Lifetime": (FLOAT, f"0.22 + 0.12 * {VAR}"),
            "Particles.Position": (POSITION, f"lerp(User.PreviousPosition, User.CurrentPosition, {VAR})"),
            "Particles.Velocity": (VEC3, f"-{fdir} * 30.0"),
            **hz_app,
        },
        {
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            **hz_app,
        },
        alignment="Unaligned", pivot_y=0.5, sort_hint=5,
    )

    bind_impact_attributes(s)
    return save_asset(s)


def build_pre_impact_niagara(blast_wave_mat, spark_mat):
    """NS_MeteorPreImpactR8: grounded convergence shimmer & swirling pre-impact embers during 0.65s fall."""
    s = create_clean_system(
        "NS_MeteorPreImpactR8",
        [],
        (-1600, -1600, -120),
        (1600, 1600, 500),
        burst_container=True,
        defaults=[("ImpactRadius", FLOAT, "(Value=652.5)"), ("FallSeconds", FLOAT, "(Value=0.65)")],
    )
    r_in = "max(250.0, User.ImpactRadius)"

    ring_common = {
        "Particles.Position": (POSITION, "float3(0,0,10)"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteFacing": (VEC3, "float3(0,0,1)"),
        "Particles.SpriteAlignment": (VEC3, "float3(0,1,0)"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(1,1) * ({r_in} * 2.15 * lerp(1.0, 0.22, pow({N}, 1.35)))"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, 0.32, 0.04, 0.54 * {smooth('0','.18',N)} * (1.0 - {smooth('.88','1',N)}))"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(1.0 - {N}, 1.75 * (0.4 + 0.6 * {N}), 0, 0)"),
    }
    add_burst_layer(
        s, "ConvergenceHeatRing", blast_wave_mat, "1", 0.0, 0.8, True,
        {"Particles.Lifetime": (FLOAT, "max(0.25, User.FallSeconds)"), **ring_common},
        ring_common, alignment="CustomAlignment", facing="CustomFacingVector", pivot_y=0.5, sort_hint=2,
    )

    theta = f"({ANGLE} + {AGE} * 3.8)"
    rad = f"({r_in} * (0.18 + 0.65 * {SEED}) * (1.0 - 0.55 * {N}))"
    emb_pos = f"float3(cos({theta})*{rad}, sin({theta})*{rad}, 8.0 + {AGE} * (120.0 + 180.0 * {VAR}))"
    emb_common = {
        "Particles.Position": (POSITION, emb_pos),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, "float3(0,0,1)"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(5.0 + 3.0*{VAR}, 12.0 + 14.0*{SEED}) * (1.0 - 0.35*{N})"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, 0.62, 0.14, 0.85 * {smooth('0','.15',N)} * (1.0 - {smooth('.75','1',N)}))"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4({N}, 1.0, 0, 0)"),
    }
    add_burst_layer(
        s, "PreImpactEmbers", spark_mat, "24", 0.02, 0.8, True,
        {"Particles.Lifetime": (FLOAT, "max(0.20, User.FallSeconds * (0.65 + 0.35 * " + VAR + "))"), **emb_common},
        emb_common, alignment="CustomAlignment", pivot_y=0.5, sort_hint=3,
    )

    bind_impact_attributes(s)
    return save_asset(s)


def build_impact_niagara(burst_mat, flame_mat, smoke_mat, flash_mat, blast_wave_mat, spark_mat):
    """NS_MeteorImpactR8: 9-layer grounded 3D volcanic dome + mushroom fire stem + full-radius blast skirt + towering dark ash canopy."""
    s = create_clean_system(
        "NS_MeteorImpactR8",
        [],
        (-2200, -2200, -400),
        (2200, 2200, 1800),
        burst_container=True,
        defaults=[
            ("ImpactRadius", FLOAT, "(Value=652.5)"),
            ("LocalUp", VEC3, "(X=0,Y=0,Z=1)"),
            ("SurfaceHit", FLOAT, "(Value=1)"),
            ("DetailReduction", FLOAT, "(Value=0)"),
            ("Wind", VEC3, "(X=0,Y=0,Z=0)"),
            ("WetImpact", FLOAT, "(Value=0)"),
        ],
    )
    R = "max(260.0, User.ImpactRadius)"
    H = "clamp(sqrt(User.ImpactRadius / 652.5), 0.82, 1.35)"
    DETAIL = "(1.0 - saturate(User.DetailReduction))"
    WIND = f"User.Wind * ({AGE} - 0.35 * (1.0 - exp(-{AGE} / 0.35)))"

    # 1. Blinding white-gold grounded hemispherical contact ignition flash
    flash_common = {
        "Particles.Position": (POSITION, f"User.LocalUp * (85.0 * {H})"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, "User.LocalUp"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(780, 560) * {H} * (0.55 + 0.55 * (1.0 - exp(-{AGE} * 32.0)))"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, 0.86, 0.56, 0.96 * (1.0 - {smooth('.15','1',N)}))"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4({N}, 9.5 * exp(-{N} * 4.5) + 0.4, 0, 0)"),
    }
    add_burst_layer(
        s, "ImpactCoreFlash", flash_mat, "1", 0.0, 3.8, True,
        {"Particles.Lifetime": (FLOAT, "0.22"), **flash_common},
        flash_common, alignment="Unaligned", pivot_y=0.62, sort_hint=6,
    )

    # 2. Grounded 3D Volcanic Fire Dome (10 overlapping bottom-anchored Mantaflow bursts)
    dome_rad = f"{R} * (0.03 + (0.24 + 0.14 * {SEED}) * (1.0 - exp(-{AGE} * 8.0)))"
    dome_pos = f"{DIR} * {dome_rad} + User.LocalUp * (4.0 + {AGE} * (55.0 + 45.0 * {VAR}) * {H})"
    dome_common = {
        "Particles.Position": (POSITION, dome_pos),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, "User.LocalUp"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(540 + 210*{VAR}, 510 + 220*{SEED}) * {H} * (0.50 + 0.68 * (1.0 - exp(-{AGE} * 9.5)))"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, 0.84, 0.66, 0.96 * {smooth('0','.05',N)} * (1.0 - {smooth('.50','1',N)}))"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(0.03 + 0.85 * pow({N}, 0.78), {SEED}, (1.75 * exp(-{N} * 1.6) + 0.25), 0.78)"),
    }
    add_burst_layer(
        s, "VolcanicDomeCore", burst_mat, f"floor((6 + 4 * {DETAIL}) + 0.5)", 0.01, 3.8, True,
        {"Particles.Lifetime": (FLOAT, f"0.85 + 0.36 * {VAR}"), **dome_common},
        dome_common, alignment="Unaligned", pivot_y=0.90, sort_hint=4,
    )

    # 3. Connected Volcanic Fire Stem
    stem_rad = f"{R} * (0.03 + (0.14 + 0.12 * {VAR}) * pow({N}, 0.68))"
    stem_z = f"(22.0 + (175.0 + 145.0 * {SEED}) * (1.0 - exp(-{AGE} * 3.8)) * {H})"
    stem_common = {
        "Particles.Position": (POSITION, f"{DIR} * {stem_rad} + User.LocalUp * {stem_z} + {WIND} * 0.35"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, "User.LocalUp"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(380 + 180*{SEED}, 380 + 180*{VAR}) * {H} * (0.55 + 0.60 * pow({N}, 0.65))"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, 0.72, 0.50, 0.90 * {smooth('0','.07',N)} * (1.0 - {smooth('.46','1',N)}))"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(0.06 + 0.84 * pow({N}, 0.82), {SEED}, (1.35 * pow(1.0 - {N}, 1.25) + 0.12), 0.88)"),
    }
    add_burst_layer(
        s, "RisingFireStemPlume", burst_mat, f"floor((5 + 3 * {DETAIL}) + 0.5)", 0.025, 3.8, True,
        {"Particles.Lifetime": (FLOAT, f"0.72 + 0.32 * {VAR2}"), **stem_common},
        stem_common, alignment="Unaligned", pivot_y=0.82, sort_hint=3,
    )

    # 4. Continuous Ground-Hugging Blast Skirt
    skirt_rad = f"{R} * (0.12 + (0.58 + 0.16 * {SEED}) * (1.0 - exp(-{AGE} * 6.8)))"
    skirt_common = {
        "Particles.Position": (POSITION, f"{DIR} * {skirt_rad} + User.LocalUp * (4.0 + 30.0 * {N} * {H})"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, "User.LocalUp"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(410 + 140*{VAR}, 215 + 95*{SEED}) * {H} * (0.60 + 0.52 * (1.0 - exp(-{AGE} * 7.5)))"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, 0.64, 0.42, 0.82 * {smooth('0','.05',N)} * (1.0 - {smooth('.44','1',N)}))"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(0.08 + 0.88 * pow({N}, 0.82), {VAR}, (1.18 * pow(1.0 - {N}, 1.25) + 0.14), 0.82)"),
    }
    add_burst_layer(
        s, "GroundBlastSkirt", burst_mat, f"floor((10 + 8 * {DETAIL}) + 0.5)", 0.012, 3.8, True,
        {"Particles.Lifetime": (FLOAT, f"0.60 + 0.28 * {VAR}"), **skirt_common},
        skirt_common, alignment="Unaligned", pivot_y=0.90, sort_hint=3,
    )

    # 5. Smooth Supersonic Aerodynamic Blast Disc along ground
    wave_common = {
        "Particles.Position": (POSITION, "User.LocalUp * 12.0"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteFacing": (VEC3, "float3(0,0,1)"),
        "Particles.SpriteAlignment": (VEC3, "float3(0,1,0)"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(1,1) * ({R} * 2.30)"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(lerp(float3(1.0, 0.42, 0.08), float3(0.46, 0.26, 0.16), {smooth('.15','.80',N)}), 0.84 * (1.0 - {smooth('.32','1',N)}))"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4({N}, 2.4 * exp(-{N} * 3.5) + 0.28, 0, 0)"),
    }
    add_burst_layer(
        s, "SupersonicBlastRing", blast_wave_mat, "(User.SurfaceHit > 0.5 ? 1 : 0)", 0.01, 3.8, True,
        {"Particles.Lifetime": (FLOAT, "0.52"), **wave_common},
        wave_common, alignment="CustomAlignment", facing="CustomFacingVector", pivot_y=0.5, sort_hint=2,
    )

    # 6. Towering Volcanic Ash & Soot Mushroom Plume
    sm_fade = f"{smooth('0','.10',N)} * (1.0 - {smooth('.46','1',N)})"
    sm_rad = f"{R} * (0.04 + (0.28 + 0.22 * {SEED}) * (1.0 - exp(-{AGE} * 2.4)))"
    sm_z = f"(95.0 + (240.0 + 210.0 * {VAR}) * (1.0 - exp(-{AGE} * 1.65)) * {H} + {AGE} * 55.0)"
    sm_common = {
        "Particles.Position": (POSITION, f"{DIR} * {sm_rad} + User.LocalUp * {sm_z} + {WIND}"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, "User.LocalUp"),
        "Particles.SpriteRotation": (FLOAT, f"{VAR}*360.0 + {AGE}*(14.0 - 28.0*{SEED})"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(430 + 190*{SEED}, 390 + 180*{VAR}) * {H} * (0.68 + 0.70 * {N})"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(lerp(float3(0.24, 0.20, 0.18), float3(0.42, 0.45, 0.47), saturate(User.WetImpact)), 0.90 * {sm_fade})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(0.18 + 0.82 * {N}, {SEED}, 1.55 * pow(1.0 - {N}, 1.05), 0)"),
    }
    add_burst_layer(
        s, "MushroomSootPlume", smoke_mat, f"floor((9 + 7 * {DETAIL}) + 0.5)", 0.12, 3.8, True,
        {"Particles.Lifetime": (FLOAT, f"2.25 + 1.10 * {VAR}"), **sm_common},
        sm_common, alignment="Unaligned", pivot_y=0.5, sort_hint=1,
    )

    # 7. Ground Perimeter Dust Surge Wave
    dust_rad = f"{R} * (0.20 + (0.74 + 0.22 * {SEED}) * (1.0 - exp(-{AGE} * 4.5)))"
    dust_common = {
        "Particles.Position": (POSITION, f"{DIR} * {dust_rad} + User.LocalUp * (36.0 + {AGE} * (48.0 + 30.0 * {VAR})) + {WIND}"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, "User.LocalUp"),
        "Particles.SpriteRotation": (FLOAT, f"{SEED}*360.0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(380 + 140*{VAR}, 210 + 90*{SEED}) * {H} * (0.72 + 0.62 * {N})"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(0.28, 0.21, 0.16, 0.78 * {sm_fade})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(0.24 + 0.76 * {N}, {VAR}, 0.95 * pow(1.0 - {N}, 1.2), 0)"),
    }
    add_burst_layer(
        s, "GroundDustSurge", smoke_mat, f"(User.WetImpact < 0.5 ? floor((8 + 6 * {DETAIL}) + 0.5) : 0)", 0.02, 3.8, True,
        {"Particles.Lifetime": (FLOAT, f"1.10 + 0.55 * {VAR}"), **dust_common},
        dust_common, alignment="Unaligned", pivot_y=0.72, sort_hint=0,
    )

    # 8. Ballistic Incandescent Magma Splinters
    spd = f"(580.0 + 820.0 * {SEED})"
    upv = f"(480.0 + 660.0 * {VAR})"
    drag = "1.12"
    travel = f"((1.0 - exp(-{drag} * {AGE})) / {drag})"
    z_ball = f"(28.0 + ({upv}) * {AGE} - 490.0 * {AGE} * {AGE})"
    vel_ball = f"({DIR} * ({spd}) * exp(-{drag} * {AGE}) + User.LocalUp * (({upv}) - 980.0 * {AGE}))"
    gfade = f"(User.SurfaceHit > 0.5 ? saturate(({z_ball} - 4.0) / 22.0) : 1.0)"
    spl_common = {
        "Particles.Position": (POSITION, f"{DIR} * (24.0 + ({spd}) * {travel}) + User.LocalUp * max(4.0, {z_ball})"),
        "Particles.Velocity": (VEC3, vel_ball),
        "Particles.SpriteAlignment": (VEC3, f"normalize({vel_ball} + float3(0,0,0.001))"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(6.5 + 3.8*{VAR}, clamp(length({vel_ball}) * 0.048, 18.0, 74.0)) * (1.0 - 0.28*{N})"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, lerp(0.76, 0.12, {N}), lerp(0.24, 0.01, {N}), 0.98 * (1.0 - {smooth('.62','1',N)}) * {gfade})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4({N}, 1.0, 0, 0)"),
    }
    add_burst_layer(
        s, "BallisticMagmaSplinters", spark_mat, f"floor((24 + 18 * {DETAIL}) + 0.5)", 0.012, 3.8, True,
        {"Particles.Lifetime": (FLOAT, f"0.72 + 0.52 * {SEED}"), **spl_common},
        spl_common, alignment="CustomAlignment", pivot_y=0.5, sort_hint=5,
    )

    # 9. Floating Thermal Updraft Cinder Embers
    eth = f"({ANGLE} + {AGE} * (0.9 + 1.4 * {VAR2}))"
    erad = f"{R} * (0.08 + 0.62 * {SEED} + 0.22 * {N})"
    ez = f"(32.0 + {AGE} * (180.0 + 240.0 * {VAR}) * {H})"
    fl_common = {
        "Particles.Position": (POSITION, f"float3(cos({eth})*{erad}, sin({eth})*{erad}, {ez}) + {WIND}"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, "User.LocalUp"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(6.5 + 4.5*{VAR}, 9.5 + 8.5*{SEED}) * (1.0 - 0.35*{N})"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, lerp(0.74, 0.14, {N}), lerp(0.22, 0.01, {N}), 0.90 * {smooth('0','.08',N)} * (1.0 - {smooth('.58','1',N)}))"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4({N}, 1.0, 0, 0)"),
    }
    add_burst_layer(
        s, "FloatingCinderEmbers", spark_mat, f"floor((16 + 12 * {DETAIL}) + 0.5)", 0.06, 3.8, True,
        {"Particles.Lifetime": (FLOAT, f"1.65 + 1.15 * {VAR}"), **fl_common},
        fl_common, alignment="CustomAlignment", pivot_y=0.5, sort_hint=5,
    )

    bind_impact_attributes(s)
    return save_asset(s)


def build_ground_fire_niagara(flame01_mat, flame02_mat, smoke_mat, heat_haze_mat):
    """R9 NS_MeteorGroundFireR8: Cloned directly from Hot Oil's proven NS_TorchFlame / NS_OilSeaOfFire architecture!

    Preserves 100% of Hot Oil's native Vefects NE_Flame_01 (low fire sea), NE_Flame_02 (tall tongues),
    and NE_Sparkles modules, color curves, erosion dynamics, and velocity motion — adapted cleanly to
    Meteor's fissured crater radius with staged outer-to-inner burnout, sparse charcoal wisps, and heat haze.
    """
    ap = f"{DEST}/NS_MeteorGroundFireR8"
    # Fresh duplicate from untouched bronze-torch donor (exact same lineage as NS_OilSeaOfFire)
    s = copy_asset_fresh(TORCH_DONOR, ap)
    primary, secondary, detail = "NE_Flame_01", "NE_Flame_02", "NE_Sparkles"

    # Keep only NE_Flame_01 & NE_Flame_02 from NS_TorchFlame, then add Vefects NE_Sparkles (exact NS_OilSeaOfFire trio)
    for name in list(emitters(s)):
        if name not in (primary, secondary):
            API.call_method("RemoveEmitter", (ref(s, name),))
    sp_asset = u.load_asset(VEF_SPARKLES_EMITTER)
    if not sp_asset:
        raise RuntimeError("Missing Vefects sparkles emitter: " + VEF_SPARKLES_EMITTER)
    API.call_method("AddEmitter", (s, sp_asset, detail))

    # Expose Meteor GroundFire user parameters (preserving all existing C++ parameter names + new ViewEye/FieldDuration)
    existing_vars = API.call_method("GetUserVariables", (s,)).export_text()
    for pname, ptype in [
        ("Radius", FLOAT),
        ("FuelLevel", FLOAT),
        ("VisualFade", FLOAT),
        ("FieldAge", FLOAT),
        ("FieldDuration", FLOAT),
        ("Wind", VEC3),
        ("ViewEye", VEC4),
    ]:
        if ("User." + pname) not in existing_vars:
            user_parameter(s, pname, ptype)

    # Set clean defaults so preview/editor inspection works even before C++ binds parameters
    if hasattr(u, "RainAssetEditor") and hasattr(u.RainAssetEditor, "set_fluid_user_defaults"):
        defaults = [
            {"name": "User.Radius", "type": FLOAT, "value": "(Value=558.0)"},
            {"name": "User.FuelLevel", "type": FLOAT, "value": "(Value=1.0)"},
            {"name": "User.VisualFade", "type": FLOAT, "value": "(Value=1.0)"},
            {"name": "User.FieldAge", "type": FLOAT, "value": "(Value=0.0)"},
            {"name": "User.FieldDuration", "type": FLOAT, "value": "(Value=6.0)"},
            {"name": "User.Wind", "type": VEC3, "value": "(X=0,Y=0,Z=0)"},
            {"name": "User.ViewEye", "type": VEC4, "value": "(X=900,Y=-1200,Z=430,W=0.25)"},
        ]
        u.RainAssetEditor.set_fluid_user_defaults(s, json.dumps(defaults))

    spawn, update = "ParticleSpawnScript", "ParticleUpdateScript"
    bounds_dict = {"min": {"x": -1400, "y": -1400, "z": -120}, "max": {"x": 1400, "y": 1400, "z": 750}, "isValid": True}
    R = "max(180.0, User.Radius)"
    FUEL = "saturate(User.FuelLevel)"
    VFADE = "saturate(User.VisualFade)"
    # Staged outer-to-inner burnout: perimeter retreats as FuelLevel drops in the final ~1.5s
    ACTIVE_R = f"({R} * lerp(0.34, 0.92, pow({FUEL}, 0.72)))"
    AREA_SCALE = f"clamp({R} / 558.0, 0.72, 1.45)"
    wind_expr = f"(HlslExpression=\"Particles.Position + User.Wind * Engine.DeltaTime * (0.25 + 0.75 * {N})\")"

    # Multi-lobe fissured crater distribution (breaks uniform ring into blazing pockets + glowing dark gaps!)
    lobe_low = f"(0.78 + 0.22 * sin({ANGLE} * 5.0 + {SEED} * 3.1))"
    low_rad = f"({ACTIVE_R} * sqrt({VAR}) * {lobe_low})"
    low_pos = f"float3(cos({ANGLE}) * {low_rad}, sin({ANGLE}) * {low_rad}, 14.0)"

    # Tall leaping tongues: 62% concentrated in molten crater core (0..0.46 R) + 38% along 5 radiating fissure rays
    ray_idx = f"floor(frac(float(Particles.UniqueID) * 0.27182818) * 5.0)"
    ray_ang = f"({ray_idx} * 1.25663706 + ({VAR2} - 0.5) * 0.34)"
    is_core = f"({SEED} < 0.62)"
    high_ang = f"({is_core} ? {ANGLE} : {ray_ang})"
    high_rad = f"({is_core} ? ({ACTIVE_R} * 0.48 * sqrt({VAR})) : ({ACTIVE_R} * lerp(0.32, 0.80, {VAR})))"
    high_pos = f"float3(cos({high_ang}) * {high_rad}, sin({high_ang}) * {high_rad}, 28.0)"

    # Configure NE_Flame_01 (Low Sprawling Sea of Fire) & NE_Flame_02 (Tall Leaping Tongues) — exact Hot Oil lineage!
    flame_configs = (
        (primary, flame01_mat, f"175.0 * {FUEL} * {AREA_SCALE}", 0.88, 0.78, 1.18, 2.75, 1.72, low_pos),
        (secondary, flame02_mat, f"85.0 * {FUEL} * {AREA_SCALE}", 1.05, 0.85, 1.30, 1.80, 3.35, high_pos),
    )

    for emitter, mat, rate_expr, curve_scale, life_min, life_max, width_mul, height_mul, pos_code in flame_configs:
        put(s, emitter, "EmitterUpdateScript", "SpawnRate", "SpawnRate", f'(HlslExpression="{rate_expr}")', HLSL_KIND)
        put(s, emitter, spawn, "InitializeParticle", "Lifetime Min", f"(Value={life_min:.4f})")
        put(s, emitter, spawn, "InitializeParticle", "Lifetime Max", f"(Value={life_max:.4f})")
        put(s, emitter, update, "ScaleSpriteSize", "Uniform Curve Scale", f"(Value={curve_scale:.4f})")

        size_var = "Particles.MeteorFireSize"
        scale_jitter = f"(0.78 + 0.46 * {VAR2})"
        # Near-camera anti-blob cap (exact Hot Oil OilView principle) + clean VFADE shrinkage on extinguish
        cap = "max(72.0, length(Particles.Position - User.ViewEye.xyz) * max(0.20, User.ViewEye.w))"
        size_hlsl = (
            f"float2(min(Particles.SpriteSize.x * {width_mul:.3f} * {scale_jitter}, {cap}), "
            f"Particles.SpriteSize.y * {height_mul:.3f} * {scale_jitter}) * {VFADE}"
        )

        place = append_set_params(s, emitter, spawn, "Place", [("Particles.Position", POSITION), (size_var, VEC2)])
        put(s, emitter, spawn, place, "Particles.Position", f'(HlslExpression="{pos_code}")', HLSL_KIND)
        put(s, emitter, spawn, place, size_var, f'(HlslExpression="{size_hlsl}")', HLSL_KIND)

        resize = append_set_params(s, emitter, update, "Size", [(size_var, VEC2)])
        put(s, emitter, update, resize, size_var, f'(HlslExpression="{size_hlsl}")', HLSL_KIND)

        drift = append_set_params(s, emitter, update, "Drift", [("Particles.Position", POSITION)])
        put(s, emitter, update, drift, "Particles.Position", wind_expr, HLSL_KIND)

        renderer = ref(s, emitter, renderer=0)
        props = json.loads(API.call_method("GetRendererData", (renderer,)).get_editor_property("property_values"))
        binding = props["SpriteSizeBinding"]
        binding["rootName"] = binding["dataSetName"] = "MeteorFireSize"
        binding["paramMapVariable"]["name"] = binding["cachedDisplayName"] = size_var
        setdata(
            "SetRendererData",
            u.NiagaraExt_RendererData,
            renderer,
            {
                "Material": mat.get_path_name(),
                "MaterialUserParamBinding": {"Parameter": {"Name": "None"}},
                "SpriteSizeBinding": binding,
                "bCastShadows": False,
                "SortOrderHint": 2 if emitter == primary else 3,
                "bEnableCameraDistanceCulling": True,
                "MinCameraDistance": 0.0,
                "MaxCameraDistance": 16000.0,
            },
        )
        setdata(
            "SetEmitterData",
            u.NiagaraExt_EmitterData,
            ref(s, emitter),
            {"bLocalSpace": True, "CalculateBoundsMode": "Fixed", "FixedBounds": bounds_dict},
        )

    # Configure NE_Sparkles (exact Hot Oil Vefects sparkles layer across the crater)
    sp_topo = API.call_method("GetEmitterTopology", (ref(s, detail),))
    sp_eu_mods = [str(m.get_editor_property("module_name")) for m in sp_topo.get_editor_property("emitter_update_script").get_editor_property("modules")]
    if "SpawnBurst_Instantaneous" in sp_eu_mods:
        API.call_method("RemoveModule", (ref(s, detail, "EmitterUpdateScript", "SpawnBurst_Instantaneous"),))
    put(s, detail, "EmitterUpdateScript", "SpawnRate", "SpawnRate", f'(HlslExpression="72.0 * {FUEL} * {AREA_SCALE}")', HLSL_KIND)
    put(s, detail, spawn, "InitializeParticle", "Lifetime Min", "(Value=0.6500)")
    put(s, detail, spawn, "InitializeParticle", "Lifetime Max", "(Value=1.2000)")

    sp_rad = f"({ACTIVE_R} * sqrt({VAR2}) * 0.96)"
    sp_pos = f"float3(cos({ANGLE}) * {sp_rad}, sin({ANGLE}) * {sp_rad}, 10.0 + 18.0 * {SEED})"
    sp_place = append_set_params(s, detail, spawn, "Place", [("Particles.Position", POSITION)])
    put(s, detail, spawn, sp_place, "Particles.Position", f'(HlslExpression="{sp_pos}")', HLSL_KIND)
    sp_drift = append_set_params(s, detail, update, "Drift", [("Particles.Position", POSITION)])
    put(s, detail, update, sp_drift, "Particles.Position", wind_expr, HLSL_KIND)
    setdata(
        "SetRendererData",
        u.NiagaraExt_RendererData,
        ref(s, detail, renderer=0),
        {
            "bCastShadows": False,
            "SortOrderHint": 4,
            "bEnableCameraDistanceCulling": True,
            "MinCameraDistance": 0.0,
            "MaxCameraDistance": 16000.0,
        },
    )
    setdata(
        "SetEmitterData",
        u.NiagaraExt_EmitterData,
        ref(s, detail),
        {"bLocalSpace": True, "CalculateBoundsMode": "Fixed", "FixedBounds": bounds_dict},
    )

    # 4th Layer: Sparse, High-Rising Charcoal Volcanic Ash Wisps (lifts above flame tips without smothering them!)
    env_s = smooth("0", ".20", N) + "*(1-" + smooth(".45", "1", N) + ")"
    sm_rad = f"({ACTIVE_R} * sqrt({SEED}) * 0.68)"
    sm_pos = f"float3(cos({ANGLE})*{sm_rad}, sin({ANGLE})*{sm_rad}, 110.0 + {AGE} * (135.0 + 95.0 * {VAR})) + User.Wind * ({AGE} * 0.85)"
    sm_common = {
        "Particles.Position": (POSITION, sm_pos),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, "float3(0,0,1)"),
        "Particles.SpriteRotation": (FLOAT, f"{VAR}*360.0 + {AGE}*(14.0 - 28.0*{SEED})"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(205 + 115*{VAR}, 215 + 125*{SEED}) * (0.72 + 0.85 * {N})"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(0.11, 0.10, 0.095, 0.42 * {VFADE} * {env_s})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(0.22 + 0.78 * {N}, {SEED}, 0.58 * pow(1.0 - {N}, 1.30), 0)"),
    }
    add_continuous_layer(
        s, "CraterRisingSmoke", smoke_mat, f"10.0 * {FUEL}", True,
        {"Particles.Lifetime": (FLOAT, f"1.55 + 0.85 * {VAR}"), **sm_common},
        sm_common, alignment="Unaligned", pivot_y=0.5, sort_hint=1,
    )

    # 5th Layer: Scorching Air Heat-Haze Refraction shimmering above the crater flames
    hz_rad = f"({ACTIVE_R} * sqrt({VAR}) * 0.82)"
    hz_pos = f"float3(cos({ANGLE})*{hz_rad}, sin({ANGLE})*{hz_rad}, 42.0 + {AGE} * (110.0 + 85.0 * {SEED})) + User.Wind * ({AGE} * 0.55)"
    hz_common = {
        "Particles.Position": (POSITION, hz_pos),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, "float3(0,0,1)"),
        "Particles.SpriteRotation": (FLOAT, f"{SEED}*360.0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(175 + 85*{VAR}, 215 + 95*{SEED}) * (0.80 + 0.45 * {N})"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1,1,1, 0.80 * {VFADE} * {smooth('0','.16',N)} * (1.0 - {smooth('.58','1',N)}))"),
    }
    add_continuous_layer(
        s, "CraterHeatHaze", heat_haze_mat, f"12.0 * {FUEL}", True,
        {"Particles.Lifetime": (FLOAT, f"0.95 + 0.55 * {VAR}"), **hz_common},
        hz_common, alignment="Unaligned", pivot_y=0.5, sort_hint=5,
    )

    # Gentle warmup so the Hot Oil flame sea is already roaring upward immediately on impact
    s.set_editor_property("warmup_time", 0.35)
    s.set_editor_property("warmup_tick_count", 6)
    s.set_editor_property("determinism", False)
    s.set_editor_property("bFixedBounds", True)
    s.set_editor_property("fixed_bounds", u.Box(min=u.Vector(-1400, -1400, -120), max=u.Vector(1400, 1400, 750)))

    # Bind explicit attributes ONLY on the two newly added layers (preserve NE_Flame_01/02/NE_Sparkles native Vefects bindings untouched!)
    bind_impact_attributes(s, ["CraterRisingSmoke", "CraterHeatHaze"])
    return save_asset(s)


def run():
    abort_if_in_pie()
    EAL.make_directory(DEST)
    rock_profile = sample_surface()

    rock_mat = build_rock_material()
    torch_parent, flame01_mat, flame02_mat, trail_flame_mat = build_torch_erosion_materials()
    heat_haze_mat = build_heat_haze_material()
    flame_mat = build_mantaflow_flame_material("M_MeteorFlameR8", MANTA_WAKE_TEX, energy_boost=1.42, smoke_dark_weight=0.52)
    burst_mat = build_mantaflow_flame_material("M_MeteorBurstR8", MANTA_IMPACT_TEX, energy_boost=1.55, smoke_dark_weight=0.60)
    smoke_mat = build_volumetric_smoke_material()
    spark_mat = build_spark_material()
    flash_mat = build_flash_material()
    blast_wave_mat = build_blast_wave_material()
    scorch_mat = build_scorch_decal_material()

    mantle_ns = build_mantle_niagara(trail_flame_mat, flash_mat, spark_mat, rock_profile)
    trail_ns = build_trail_niagara(trail_flame_mat, flame01_mat, flame_mat, smoke_mat, spark_mat, heat_haze_mat)
    pre_ns = build_pre_impact_niagara(blast_wave_mat, spark_mat)
    impact_ns = build_impact_niagara(burst_mat, flame_mat, smoke_mat, flash_mat, blast_wave_mat, spark_mat)
    ground_ns = build_ground_fire_niagara(flame01_mat, flame02_mat, smoke_mat, heat_haze_mat)

    assets = [
        rock_mat, torch_parent, flame01_mat, flame02_mat, trail_flame_mat, heat_haze_mat,
        flame_mat, burst_mat, smoke_mat, spark_mat, flash_mat, blast_wave_mat, scorch_mat,
        mantle_ns, trail_ns, pre_ns, impact_ns, ground_ns,
    ]
    entries = []
    for a in assets:
        p = a.get_path_name().split(".")[0]
        f = disk_uasset(p)
        entries.append(dict(asset=p, file=str(f), size=f.stat().st_size if f.is_file() else 0, sha256=sha256(f)))

    RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    receipt = dict(
        revision="MeteorCataclysmR9_20261128",
        dest=DEST,
        asset_count=len(entries),
        assets=entries,
        new_textures=0,
        reused_sources=[
            ROCK_CA_TEX, ROCK_NA_TEX, VEF_EROSION_SRC, TORCH_FLAME01_SRC, TORCH_FLAME02_SRC,
            TORCH_DONOR, VEF_SPARKLES_EMITTER, HEAT_NORMAL_TEX, MANTA_WAKE_TEX, MANTA_IMPACT_TEX, NOISE_GRAY_TEX,
        ],
    )
    RECEIPT_PATH.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    u.log("METEOR_R9_ALL_COMPLETE " + str(RECEIPT_PATH))


if __name__ == "__main__":
    run()
