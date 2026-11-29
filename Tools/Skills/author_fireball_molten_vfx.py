"""Headless UE 5.8 authoring script for Fireball Molten Overcharge (熔核过载) bespoke VFX.

Storage contract (FPSGAME):
  - Formal UE assets: /Game/Skills/Fireball/MoltenCore20261128/
  - Production receipt: F:/FPSGAMEData/ArtProduction/FireballSpec20261128/R1/molten-vfx-receipt.json
  - Reuses existing project fire textures (T_VFX_Noise_01, T_MeteorWakeFields) — zero heavy new textures.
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
from build_fireball_outer_flame import enable_sprite_usage
from build_fire_magic_spline import compensate_exposure

DEST = "/Game/Skills/Fireball/MoltenCore20261128"
RECEIPT_PATH = Path("F:/FPSGAMEData/ArtProduction/FireballSpec20261128/R1/molten-vfx-receipt.json")
NOISE_TEX = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Noise_01"
MANTA_WAKE_TEX = "/Game/Skills/FireMagic20260921/MeteorCombustionV6/T_MeteorWakeFields"
SAMPLE_HLSL_PATH = ROOT / "Tools/Skills/meteor_combustion_v6_sample.hlsl"

EAL = u.EditorAssetLibrary
VEC4 = "/Script/CoreUObject.Vector4f"
SEED = "frac(float(Particles.UniqueID)*.61803398875)"
VAR = "frac(float(Particles.UniqueID)*.41421356237)"
VAR2 = "frac(float(Particles.UniqueID)*.75487766625)"
ANGLE = "(float(Particles.UniqueID)*2.39996323+.4)"
AGE = "Particles.Age"
N = "Particles.NormalizedAge"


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
        if not u.RainAssetEditor.compile_rain(asset):
            u.SystemLibrary.collect_garbage()
            if not u.RainAssetEditor.compile_rain(asset):
                raise RuntimeError("Niagara compile failed: " + asset.get_path_name())
    if not EAL.save_loaded_asset(asset, False):
        raise RuntimeError("Save failed: " + asset.get_path_name())
    u.log("MOLTEN_CORE_VFX_SAVED " + asset.get_path_name())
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

    return node, wire, out, custom


def build_molten_aura_material():
    """Superheated solar molten core corona (BLEND_ALPHA_COMPOSITE + single EyeAdaptationInverse)."""
    ap = f"{DEST}/M_FireballMoltenAura"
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
    ).items():
        mat.set_editor_property(k, v)
    enable_sprite_usage(mat)

    noise_tex = u.load_asset(NOISE_TEX)
    if not noise_tex:
        raise RuntimeError("Missing noise texture: " + NOISE_TEX)

    node, wire, out, custom = make_helpers(mat, "M_FireballMoltenAura")
    uv = node(u.MaterialExpressionTextureCoordinate)
    time = node(u.MaterialExpressionTime)
    pcol = node(u.MaterialExpressionParticleColor)
    dyn = node(u.MaterialExpressionDynamicParameter, param_names=["Phase", "Intensity", "CoronaSharp", "Unused"])
    noise_obj = node(
        u.MaterialExpressionTextureObject,
        texture=noise_tex,
        sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE,
    )

    res = custom(
        """float2 p = (UV - 0.5) * 2.0;
float r = length(p);
float ang = atan2(p.y, p.x) / 6.2831853 + 0.5;
float2 polar1 = float2(ang * 3.0 + T * 0.42 + Dynamic.x, r * 1.45 - T * 1.15);
float2 polar2 = float2(ang * 5.0 - T * 0.65 + Dynamic.x * 1.7, r * 2.2 - T * 1.65);
float n1 = Texture2DSample(NoiseTex, NoiseTexSampler, polar1).r;
float n2 = Texture2DSample(NoiseTex, NoiseTexSampler, polar2).r;
float turb = saturate(n1 * 0.62 + n2 * 0.38);

float edgeKill = 1.0 - smoothstep(0.68, 0.99, r);
float rays = pow(saturate(turb * 1.15), max(0.8, Dynamic.z));
float core = exp(-r * r * 7.5);
float corona = exp(-r * r * 2.6) * (0.45 + 0.85 * rays);
float rimFlare = exp(-pow((r - 0.48) / 0.16, 2.0)) * rays * 0.72;

float density = saturate((core * 1.15 + corona * 0.82 + rimFlare * 0.65) * edgeKill) * A;
float heat = saturate(core * 1.15 + corona * 0.55 + rimFlare * 0.35);

float3 c = lerp(float3(0.75, 0.04, 0.004), float3(2.35, 0.42, 0.025), smoothstep(0.08, 0.42, heat));
c = lerp(c, float3(3.60, 1.38, 0.22), smoothstep(0.40, 0.76, heat));
c = lerp(c, float3(4.80, 3.20, 1.25), smoothstep(0.74, 0.99, heat));
return float4(c * max(0.2, Dynamic.y) * RGB, density);""",
        {"UV": (uv, ""), "T": (time, ""), "RGB": (pcol, "RGB"), "A": (pcol, "A"), "Dynamic": (dyn, "RGBA"), "NoiseTex": (noise_obj, "")},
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

    out(df, "", u.MaterialProperty.MP_OPACITY)
    out(premult, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    errors = [str(e) for e in LIB.recompile_material(mat)]
    if errors:
        raise RuntimeError("M_FireballMoltenAura compile failed:\n" + "\n".join(errors))
    save_asset(mat)
    return mat


def build_molten_ring_material():
    """High-energy molten solar shock & compression ring (BLEND_ALPHA_COMPOSITE + single EyeAdaptationInverse)."""
    ap = f"{DEST}/M_FireballMoltenRing"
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
    ).items():
        mat.set_editor_property(k, v)
    enable_sprite_usage(mat)

    noise_tex = u.load_asset(NOISE_TEX)
    if not noise_tex:
        raise RuntimeError("Missing noise texture: " + NOISE_TEX)

    node, wire, out, custom = make_helpers(mat, "M_FireballMoltenRing")
    uv = node(u.MaterialExpressionTextureCoordinate)
    time = node(u.MaterialExpressionTime)
    pcol = node(u.MaterialExpressionParticleColor)
    dyn = node(u.MaterialExpressionDynamicParameter, param_names=["Phase", "RingRadius", "RingWidth", "Intensity"])
    noise_obj = node(
        u.MaterialExpressionTextureObject,
        texture=noise_tex,
        sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE,
    )

    res = custom(
        """float2 p = (UV - 0.5) * 2.0;
float r = length(p);
float ang = atan2(p.y, p.x) / 6.2831853 + 0.5;
float n1 = Texture2DSample(NoiseTex, NoiseTexSampler, float2(ang * 4.0 + T * 1.1 + Dynamic.x, r * 2.0 - T * 0.9)).r;
float n2 = Texture2DSample(NoiseTex, NoiseTexSampler, float2(ang * 7.0 - T * 1.5, r * 3.0 + Dynamic.x)).r;
float turb = saturate(n1 * 0.60 + n2 * 0.40);

float targetR = clamp(Dynamic.y, 0.25, 0.85);
float width = max(0.05, Dynamic.z);
float warpR = r + (turb - 0.5) * width * 0.72;
float band = exp(-pow((warpR - targetR) / width, 2.0));
float edgeKill = 1.0 - smoothstep(0.84, 0.99, r);

float alpha = saturate(band * (0.65 + 0.55 * turb) * edgeKill) * A;
float heat = saturate(band * 0.95 + turb * 0.28);
float3 c = lerp(float3(1.45, 0.14, 0.01), float3(3.40, 1.15, 0.16), smoothstep(0.15, 0.65, heat));
c = lerp(c, float3(5.0, 3.35, 1.35), smoothstep(0.65, 0.98, heat));
return float4(c * max(0.3, Dynamic.w) * RGB, alpha);""",
        {"UV": (uv, ""), "T": (time, ""), "RGB": (pcol, "RGB"), "A": (pcol, "A"), "Dynamic": (dyn, "RGBA"), "NoiseTex": (noise_obj, "")},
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

    out(df, "", u.MaterialProperty.MP_OPACITY)
    out(premult, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    errors = [str(e) for e in LIB.recompile_material(mat)]
    if errors:
        raise RuntimeError("M_FireballMoltenRing compile failed:\n" + "\n".join(errors))
    save_asset(mat)
    return mat


def build_molten_spark_material():
    ap = f"{DEST}/M_FireballMoltenSpark"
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

    node, wire, out, custom = make_helpers(mat, "M_FireballMoltenSpark")
    uv = node(u.MaterialExpressionTextureCoordinate)
    pcol = node(u.MaterialExpressionParticleColor)
    shape = custom(
        """float2 p = (UV - 0.5) * 2.0;
float r2 = p.x * p.x * 3.4 + p.y * p.y * 1.08;
float edgeKill = 1.0 - smoothstep(0.55, 0.98, length(p));
float core = exp(-r2 * 6.0);
float halo = exp(-r2 * 1.9) * 0.52;
float m = saturate(core + halo) * edgeKill * A;
return float4(RGB * (1.6 + core * 3.4) * m, m);""",
        {"UV": (uv, ""), "RGB": (pcol, "RGB"), "A": (pcol, "A")},
        u.CustomMaterialOutputType.CMOT_FLOAT4,
    )
    rgb = custom("return S.xyz;", {"S": (shape, "")}, u.CustomMaterialOutputType.CMOT_FLOAT3)
    alp = custom("return S.w;", {"S": (shape, "")}, u.CustomMaterialOutputType.CMOT_FLOAT1)

    df = node(u.MaterialExpressionDepthFade, fade_distance_default=8.0)
    df_pin = str(LIB.get_material_expression_input_names(df)[0])
    wire(alp, "", df, df_pin)
    out(rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    out(df, "", u.MaterialProperty.MP_OPACITY)
    compensate_exposure(mat)

    errors = [str(e) for e in LIB.recompile_material(mat)]
    if errors:
        raise RuntimeError("M_FireballMoltenSpark compile failed:\n" + "\n".join(errors))
    save_asset(mat)
    return mat


def build_molten_flame_material():
    """Mantaflow high-heat orbital solar flame ribbons for Molten Overcharge."""
    ap = f"{DEST}/M_FireballMoltenFlame"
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
    ).items():
        mat.set_editor_property(k, v)
    enable_sprite_usage(mat)

    tex = u.load_asset(MANTA_WAKE_TEX)
    if not tex:
        raise RuntimeError("Missing Mantaflow atlas: " + MANTA_WAKE_TEX)
    sample_hlsl = SAMPLE_HLSL_PATH.read_text(encoding="utf-8")

    node, wire, out, custom = make_helpers(mat, "M_FireballMoltenFlame")
    uv = node(u.MaterialExpressionTextureCoordinate)
    dyn = node(u.MaterialExpressionDynamicParameter, param_names=["SourceAge", "Mirror", "Energy", "Unused"])
    pcol = node(u.MaterialExpressionParticleColor)
    atlas = node(u.MaterialExpressionTextureObject, texture=tex, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)

    fields = custom(sample_hlsl, {"UV": (uv, ""), "Dynamic": (dyn, "RGBA"), "Atlas": (atlas, "")}, u.CustomMaterialOutputType.CMOT_FLOAT4)
    opacity = custom(
        "float f = max(0.0, Fields.r - 0.004); return (1.0 - exp(-f * 5.8)) * Alpha;",
        {"Fields": (fields, ""), "Alpha": (pcol, "A")},
        u.CustomMaterialOutputType.CMOT_FLOAT1,
    )
    df = node(u.MaterialExpressionDepthFade, fade_distance_default=8.0)
    df_pin = str(LIB.get_material_expression_input_names(df)[0])
    wire(opacity, "", df, df_pin)

    thermal = custom(
        """float f = max(0.0, Fields.r - 0.004);
float heat = saturate(Fields.g * 0.72 + sqrt(saturate(Fields.r)) * 0.28);
float3 c = lerp(float3(0.95, 0.05, 0.005), float3(2.40, 0.45, 0.028), smoothstep(0.06, 0.36, heat));
c = lerp(c, float3(3.85, 1.45, 0.22), smoothstep(0.34, 0.72, heat));
c = lerp(c, float3(4.90, 3.10, 1.15), smoothstep(0.70, 0.98, heat));
return c * (1.40 + 4.2 * heat * heat) * max(0.0, Dynamic.z) * Tint;""",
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

    errors = [str(e) for e in LIB.recompile_material(mat)]
    if errors:
        raise RuntimeError("M_FireballMoltenFlame compile failed:\n" + "\n".join(errors))
    save_asset(mat)
    return mat


def create_clean_system(name: str, params, bounds_min, bounds_max):
    ap = f"{DEST}/{name}"
    container_src = "/Game/Skills/FireMagic20260921/RealisticV5/NS_MeteorNaturalAfterfire"
    s = u.load_asset(ap) if EAL.does_asset_exist(ap) else EAL.duplicate_asset(container_src, ap)
    if not s:
        raise RuntimeError(f"Failed to create NiagaraSystem {ap}")
    for e in emitters(s):
        API.call_method("RemoveEmitter", (ref(s, e),))
    for key, typ in params:
        user_parameter(s, key, typ)
    s.set_editor_property("fixed_bounds", u.Box(min=u.Vector(*bounds_min), max=u.Vector(*bounds_max)))
    return s


def add_continuous_layer(s, name, mat, rate_expr: str, local: bool, spawn: dict, update: dict, alignment="Unaligned", pivot_y=0.5, sort_hint=1):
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
            "SortOrderHint": sort_hint,
        },
    )
    assignments(s, name, "ParticleSpawnScript", spawn)
    assignments(s, name, "ParticleUpdateScript", update)


def add_burst_layer(s, name, mat, count: int, delay: float, loop_duration: float, local: bool, spawn: dict, update: dict, alignment="Unaligned", pivot_y=0.5, sort_hint=1):
    setup_emitter(s, name, mat, 0, local)
    API.call_method("RemoveModule", (ref(s, name, "EmitterUpdateScript", "SpawnRate"),))
    API.call_method("AddModule", (ref(s, name, "EmitterUpdateScript"), u.load_asset("/Niagara/Modules/Emitter/SpawnBurst_Instantaneous")))
    put(s, name, "EmitterUpdateScript", "SpawnBurst_Instantaneous", "Spawn Count", f"(Value={count})", "/Script/Niagara.NiagaraInt32")
    put(s, name, "EmitterUpdateScript", "SpawnBurst_Instantaneous", "Spawn Time", f"(Value={delay})")
    tpl = u.load_asset("/Game/NiagaraExamples/FX_Explosions/NS_Explosion_Small")
    for key in ["Life Cycle Mode", "Loop Behavior"]:
        val = u.RainAssetEditor.read_input(tpl, "Explosion", "EmitterUpdateScript", "EmitterState", key)
        if key == "Life Cycle Mode":
            val = val.replace("NewEnumerator0", "NewEnumerator1").replace('"System"', '"Self"')
        else:
            val = val.replace("NewEnumerator0", "NewEnumerator1").replace('"Infinite"', '"Once"')
        put(s, name, "EmitterUpdateScript", "EmitterState", key, val, "/Script/NiagaraEditor.NiagaraExt_StackInputData_Enum")
    put(s, name, "EmitterUpdateScript", "EmitterState", "Loop Duration", f"(Value={loop_duration})")
    setdata(
        "SetRendererData",
        u.NiagaraExt_RendererData,
        ref(s, name, renderer=0),
        {
            "SubImageSize": {"X": 1, "Y": 1},
            "bSubImageBlend": False,
            "PivotInUVSpace": {"X": 0.5, "Y": pivot_y},
            "Alignment": alignment,
            "SortOrderHint": sort_hint,
        },
    )
    assignments(s, name, "ParticleSpawnScript", spawn)
    assignments(s, name, "ParticleUpdateScript", update)


def build_molten_upgrade_niagara(aura_mat, ring_mat, spark_mat):
    """One-shot 3.0s Molten Overcharge ignition burst (inward collapse -> solar flare -> shock ring -> spark bloom)."""
    s = create_clean_system("NS_FireballMoltenUpgrade", [("Scale", FLOAT)], (-140, -140, -140), (140, 140, 140))
    sc = "max(0.35, User.Scale)"
    fade_in_out = f"{smooth('0', '.16', N)}*(1-{smooth('.52', '1', N)})"
    sharp_out = f"(1-{smooth('.35', '1', N)})"

    # 1. Rapid inward compression ring (0.00 -> 0.16s) snapping thermal energy into the orb
    imp_common = {
        "Particles.Position": (POSITION, "float3(0,0,0)"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, "float3(0,0,1)"),
        "Particles.SpriteRotation": (FLOAT, f"{VAR}*360.0 + {AGE}*280.0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(115, 115) * lerp(1.0, 0.18, pow({N}, 0.72)) * {sc}"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, 0.88, 0.65, 0.92 * {fade_in_out})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4({SEED}, 0.72, 0.10, 1.45)"),
    }
    add_burst_layer(s, "ImplosionRing", ring_mat, 2, 0.0, 1.0, True, {"Particles.Lifetime": (FLOAT, "0.17"), **imp_common}, imp_common, sort_hint=2)

    # 2. Solar molten starburst ignition flash at peak compression (0.12s)
    fl_common = {
        "Particles.Position": (POSITION, "float3(0,0,0)"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, "float3(0,0,1)"),
        "Particles.SpriteRotation": (FLOAT, f"{VAR}*360.0 + {AGE}*90.0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(96, 96) * (0.45 + 0.85*(1-exp(-{AGE}*16))) * {sc}"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, 0.96, 0.88, 0.98 * {sharp_out})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4({SEED}, 1.85 - 1.1*{N}, 1.35, 0)"),
    }
    add_burst_layer(s, "CoreIgnitionFlash", aura_mat, 2, 0.11, 1.0, True, {"Particles.Lifetime": (FLOAT, "0.34"), **fl_common}, fl_common, sort_hint=3)

    # 3. Expanding fiery corona shock ring signaling overcharge completion (0.12s)
    sh_common = {
        "Particles.Position": (POSITION, "float3(0,0,0)"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, "float3(0,0,1)"),
        "Particles.SpriteRotation": (FLOAT, f"{VAR2}*360.0 - {AGE}*180.0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(148, 148) * (0.20 + 0.88*(1-exp(-{AGE}*9.5))) * {sc}"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, 0.90, 0.72, 0.95 * {sharp_out})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4({VAR}, 0.74, 0.08 + 0.06*{N}, 1.70)"),
    }
    add_burst_layer(s, "OverchargeShockRing", ring_mat, 2, 0.12, 1.0, True, {"Particles.Lifetime": (FLOAT, "0.42"), **sh_common}, sh_common, sort_hint=2)

    # 4. Outward spiraling incandescent molten sparks (36 crisp streaks)
    z_dir = f"({SEED}*1.7 - 0.85)"
    xy_r = f"sqrt(max(0.02, 1.0 - ({z_dir})*({z_dir})))"
    ang = f"({ANGLE} + {AGE}*(4.5 + 3.0*{VAR}))"
    dist = f"(12.0 + (48.0 + 38.0*{VAR2}) * (1 - exp(-{AGE}*7.2))) * {sc}"
    sp_dir = f"normalize(float3({xy_r}*cos({ang}), {xy_r}*sin({ang}), {z_dir}))"
    sp_common = {
        "Particles.Position": (POSITION, f"{sp_dir} * {dist}"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, sp_dir),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(2.6, 14.0) * (0.65 + 0.65*{SEED}) * (1 - 0.55*{N}) * {sc}"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(4.4, 1.85, 0.42, 0.98 * {sharp_out})"),
    }
    add_burst_layer(s, "IgnitionSparks", spark_mat, 36, 0.11, 1.0, True, {"Particles.Lifetime": (FLOAT, f"0.40 + 0.28*{VAR}"), **sp_common}, sp_common, alignment="CustomAlignment", sort_hint=4)

    save_asset(s)
    return s


def build_molten_core_niagara(aura_mat, ring_mat, flame_mat, spark_mat):
    """Persistent Molten Overcharge orbital corona attached to the supercharged fireball during hover & flight."""
    s = create_clean_system("NS_FireballMoltenCore", [("Scale", FLOAT), ("Flight", FLOAT)], (-120, -120, -120), (120, 120, 120))
    sc = "max(0.35, User.Scale)"
    env = f"{smooth('0', '.16', N)}*(1-{smooth('.56', '1', N)})"

    # 1. Blazing solar corona halo breathing around the core
    h_common = {
        "Particles.Position": (POSITION, "float3(0,0,0)"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, "float3(0,0,1)"),
        "Particles.SpriteRotation": (FLOAT, f"{VAR}*360.0 + {AGE}*(65.0 - 130.0*{SEED})"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(64, 64) * (0.90 + 0.22*{VAR2}) * (0.92 + 0.14*{N}) * {sc}"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, 0.92, 0.78, 0.76 * {env})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4({SEED}, 1.35, 1.45, 0)"),
    }
    add_continuous_layer(s, "MoltenSolarHalo", aura_mat, "10.0", True, {"Particles.Lifetime": (FLOAT, f"0.46 + 0.18*{SEED}"), **h_common}, h_common, sort_hint=1)

    # 2. Tilted orbital solar flame ring A (tight fast crimson-gold plasma belt)
    oa_th = f"({VAR}*6.2831853 + {AGE}*(11.0 + 2.5*{SEED}))"
    oa_r = f"(21.0 + 5.0*{VAR2} - 3.0*saturate(User.Flight)) * {sc}"
    oa_pos = f"float3(cos({oa_th})*{oa_r}*0.82 - sin({oa_th})*{oa_r}*0.25, sin({oa_th})*{oa_r}, cos({oa_th})*{oa_r}*0.56)"
    oa_tan = f"normalize(float3(-sin({oa_th})*0.82 - cos({oa_th})*0.25, cos({oa_th}), -sin({oa_th})*0.56))"
    oa_common = {
        "Particles.Position": (POSITION, oa_pos),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, oa_tan),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(14, 30) * (0.80 + 0.35*{SEED}) * {sc}"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, 0.92, 0.80, 0.92 * {env})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(frac({VAR} + {AGE}*1.1), {SEED}, 1.45 - 0.50*{N}, 0)"),
    }
    add_continuous_layer(s, "OrbitalCoronaA", flame_mat, "34.0", True, {"Particles.Lifetime": (FLOAT, f"0.32 + 0.14*{VAR2}"), **oa_common}, oa_common, alignment="CustomAlignment", pivot_y=0.62, sort_hint=2)

    # 3. Counter-tilted orbital solar flame ring B (criss-crossing plasma orbit)
    ob_th = f"({VAR2}*6.2831853 - {AGE}*(10.2 + 2.2*{VAR}))"
    ob_r = f"(23.0 + 5.5*{SEED} - 3.0*saturate(User.Flight)) * {sc}"
    ob_pos = f"float3(cos({ob_th})*{ob_r}*0.78, sin({ob_th})*{ob_r}*0.86, -cos({ob_th})*{ob_r}*0.62 + sin({ob_th})*{ob_r}*0.48)"
    ob_tan = f"normalize(float3(-sin({ob_th})*0.78, cos({ob_th})*0.86, sin({ob_th})*0.62 + cos({ob_th})*0.48))"
    ob_common = {
        "Particles.Position": (POSITION, ob_pos),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, ob_tan),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(13, 28) * (0.78 + 0.35*{VAR}) * {sc}"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, 0.86, 0.72, 0.86 * {env})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(frac({SEED} + {AGE}*1.05), {VAR}, 1.35 - 0.45*{N}, 0)"),
    }
    add_continuous_layer(s, "OrbitalCoronaB", flame_mat, "30.0", True, {"Particles.Lifetime": (FLOAT, f"0.34 + 0.14*{SEED}"), **ob_common}, ob_common, alignment="CustomAlignment", pivot_y=0.62, sort_hint=2)

    # 4. Volatile golden-white molten sparks orbiting & trailing off the core
    sp_th = f"({ANGLE} + {AGE}*(13.0 + 4.0*{SEED}))"
    sp_r = f"(16.0 + 24.0*{N}*(0.7 + 0.5*{VAR2})) * {sc}"
    sp_z = f"(({SEED}*2.0 - 1.0)*18.0 + {AGE}*(32.0*(1-saturate(User.Flight)))) * {sc}"
    sp_back = f"(-saturate(User.Flight) * {AGE} * 155.0 * {sc})"
    sp_pos = f"float3({sp_back} + cos({sp_th})*{sp_r}*(1-0.45*saturate(User.Flight)), sin({sp_th})*{sp_r}, {sp_z})"
    sp_align = f"normalize(lerp(float3(-sin({sp_th}), cos({sp_th}), 0.45), float3(-1.0, 0.15*cos({sp_th}), 0.15*sin({sp_th})), saturate(User.Flight)))"
    sp_common = {
        "Particles.Position": (POSITION, sp_pos),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, sp_align),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(2.4, 11.5) * (0.60 + 0.75*{VAR}) * {sc}"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(4.2, 1.75, 0.36, 0.98 * {env})"),
    }
    add_continuous_layer(s, "MoltenCrownSparks", spark_mat, "46.0", True, {"Particles.Lifetime": (FLOAT, f"0.36 + 0.24*{VAR2}"), **sp_common}, sp_common, alignment="CustomAlignment", sort_hint=3)

    save_asset(s)
    return s


def main():
    EAL.make_directory(DEST)
    aura_mat = build_molten_aura_material()
    ring_mat = build_molten_ring_material()
    spark_mat = build_molten_spark_material()
    flame_mat = build_molten_flame_material()
    upgrade_ns = build_molten_upgrade_niagara(aura_mat, ring_mat, spark_mat)
    core_ns = build_molten_core_niagara(aura_mat, ring_mat, flame_mat, spark_mat)

    saved_paths = [
        aura_mat.get_path_name().split(".")[0],
        ring_mat.get_path_name().split(".")[0],
        spark_mat.get_path_name().split(".")[0],
        flame_mat.get_path_name().split(".")[0],
        upgrade_ns.get_path_name().split(".")[0],
        core_ns.get_path_name().split(".")[0],
    ]
    RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    receipt = {
        "feature": "FireballSpec20261128",
        "batch": "R1",
        "skillId": "fireball",
        "reusedTextures": [NOISE_TEX, MANTA_WAKE_TEX],
        "assets": [
            {"package": p, "disk": str(disk_uasset(p)), "sha256": sha256(disk_uasset(p))}
            for p in saved_paths
        ],
        "runtimeTested": False,
        "visualReviewedInGame": False,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    u.log("MOLTEN_CORE_VFX_COMPLETE count=" + str(len(saved_paths)) + " receipt=" + str(RECEIPT_PATH))


if __name__ == "__main__":
    main()
