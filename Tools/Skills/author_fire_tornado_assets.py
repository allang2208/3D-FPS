"""UE 5.8 authoring script for Fire Tornado (火龙卷) R2 Realistic Fire-Whirl VFX, meshes, materials, decals, and icon.

Storage contract (FPSGAME):
  - Formal UE assets: /Game/Skills/FireTornado20261128/ & /Game/ColdSteelData/Skills/fire_tornado_cold_steel
  - Editable sources: D:/FPS3D/FPSGAME/SourceAssets/FireTornado20261128/
  - Production receipt: F:/FPSGAMEData/ArtProduction/FireTornado20261128/R2/vfx-import-receipt.json
  - Safe execution: aborts cleanly if PIE is active (never corrupts/discards unsaved editor state).

R2 Realistic Fire-Whirl Upgrades:
  1. M_FireTornadoAimCorridor: fixed forward chevron direction (along + abs(lat) * 0.68).
  2. SM_FireTornadoFunnel + M_FireTornadoFunnel: triple-shell ground-suction-skirt fluted vortex
     with WPO helical billowing, BLEND_ALPHA_COMPOSITE (premultiplied dark soot rim + blazing
     DragonBreath R6 / Meteor V6 crimson-orange-amber fire + single EyeAdaptationInverse).
  3. SM_FireTornadoHeatHaze + M_FireTornadoHeatHaze: refractive scorching-air distortion envelope.
  4. M_FireTornadoFlame & M_FireTornadoBurstFlame: 64-frame Mantaflow RGBA combustion fields
     (T_MeteorWakeFields / T_MeteorImpactFields) with BLEND_ALPHA_COMPOSITE + single exposure comp.
  5. M_FireTornadoSmoke: volumetric lit dark-charcoal crown smoke with inner orange fire under-glow.
  6. M_FireTornadoScorch: molten lava-cracked footprint + cooling charred earth trail support (Heat param).
  7. NS_FireTornadoColumn: 6 coordinated radius-adaptive layers (IncandescentCore, MantaflowFlameBody,
     GroundSuctionCollar, OuterFlameWhips, EmberStorm, CrownSootPlume).
  8. NS_FireTornadoGather: punchier 3-layer staff-tip swirling fire vortex.
  9. NS_FireTornadoLaunchBurst: one-shot ground eruption blast on launch.
"""
import hashlib
import json
import os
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

DEST = "/Game/Skills/FireTornado20261128"
ICON_DEST = "/Game/ColdSteelData/Skills"
ICON_NAME = "fire_tornado_cold_steel"
ICON_PNG = ROOT / "Content/ColdSteelData/Skills/fire_tornado_cold_steel.png"
FUNNEL_OBJ = ROOT / "SourceAssets/FireTornado20261128/Meshes/SM_FireTornadoFunnel.obj"
HAZE_OBJ = ROOT / "SourceAssets/FireTornado20261128/Meshes/SM_FireTornadoHeatHaze.obj"
SAMPLE_HLSL_PATH = ROOT / "Tools/Skills/meteor_combustion_v6_sample.hlsl"
RECEIPT_PATH = Path("F:/FPSGAMEData/ArtProduction/FireTornado20261128/R2/vfx-import-receipt.json")

MANTA_WAKE_TEX = "/Game/Skills/FireMagic20260921/MeteorCombustionV6/T_MeteorWakeFields"
MANTA_IMPACT_TEX = "/Game/Skills/FireMagic20260921/MeteorCombustionV6/T_MeteorImpactFields"
NOISE_GRAY_TEX = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Noise_01"
WISP_TEX = "/Game/Realistic_Starter_VFX_Pack_Vol2/Textures/T_Smoke_Wisp"
HEAT_NORMAL_TEX = "/Game/Realistic_Starter_VFX_Pack_Vol2/Textures/T_NoiseNormal_A"

EAL = u.EditorAssetLibrary
VEC4 = "/Script/CoreUObject.Vector4f"
SEED = "frac(float(Particles.UniqueID)*.61803398875)"
VAR = "frac(float(Particles.UniqueID)*.41421356237)"
VAR2 = "frac(float(Particles.UniqueID)*.75487766625)"
ANGLE = "(float(Particles.UniqueID)*2.39996323+.4)"
AGE = "Particles.Age"
N = "Particles.NormalizedAge"


def abort_if_in_pie():
    # Headless commandlets (-run=pythonscript) have no LevelEditor UI; calling LevelEditorSubsystem crashes.
    try:
        cmdline = str(u.SystemLibrary.get_command_line()).lower()
        if "-run=" in cmdline or "-nullrhi" in cmdline:
            return
        les = u.get_editor_subsystem(u.LevelEditorSubsystem)
        if les and hasattr(les, "is_in_play_in_editor") and les.is_in_play_in_editor():
            raise RuntimeError("PIE_ACTIVE_ABORT: Stop Play-In-Editor before authoring/saving Fire Tornado R2 assets.")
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
        if not u.RainAssetEditor.compile_rain(asset):
            u.SystemLibrary.collect_garbage()
            if not u.RainAssetEditor.compile_rain(asset):
                raise RuntimeError("Niagara compile failed: " + asset.get_path_name())
    if not EAL.save_loaded_asset(asset, False):
        raise RuntimeError("Save failed (is PIE active or package locked?): " + asset.get_path_name())
    u.log("FIRE_TORNADO_R2_SAVED " + asset.get_path_name())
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


def import_icon():
    asset_path = f"{ICON_DEST}/{ICON_NAME}"
    if EAL.does_asset_exist(asset_path):
        return asset_path
    assert ICON_PNG.is_file(), f"Missing icon PNG: {ICON_PNG}"
    task = u.AssetImportTask()
    task.filename = str(ICON_PNG)
    task.destination_path = ICON_DEST
    task.destination_name = ICON_NAME
    task.automated = True
    task.replace_existing = True
    task.save = False
    TOOLS.import_asset_tasks([task])

    tex = u.load_asset(asset_path)
    assert tex is not None, f"Failed to load imported icon: {asset_path}"
    ref_tex = u.load_asset("/Game/ColdSteelData/Skills/fireball_ember_red")
    if ref_tex is not None:
        for prop in ("compression_settings", "lod_group", "srgb", "never_stream", "mip_gen_settings"):
            tex.set_editor_property(prop, ref_tex.get_editor_property(prop))
    else:
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("never_stream", True)
        tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    save_asset(tex)
    return asset_path


def import_vfx_mesh(obj_path: Path, asset_name: str, mat):
    assert obj_path.is_file(), f"Missing mesh OBJ: {obj_path}"
    task = u.AssetImportTask()
    task.filename = str(obj_path)
    task.destination_path = DEST
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_as_skeletal = False
    opts.static_mesh_import_data.auto_generate_collision = False
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.convert_scene = False
    opts.static_mesh_import_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    task.options = opts
    TOOLS.import_asset_tasks([task])

    mesh_path = f"{DEST}/{asset_name}"
    mesh = u.load_asset(mesh_path)
    assert mesh is not None, f"Failed to import mesh: {mesh_path}"
    mesh.set_material(0, mat)
    body = mesh.get_editor_property("body_setup")
    if body:
        body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)
    save_asset(mesh)
    return mesh_path


def build_funnel_material():
    """R2 Hero Funnel Material: BLEND_ALPHA_COMPOSITE + WPO swirling turbulence + crimson-orange-amber fire + dark soot contrast."""
    ap = f"{DEST}/M_FireTornadoFunnel"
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

    noise_tex = u.load_asset(NOISE_GRAY_TEX)
    wisp_tex = u.load_asset(WISP_TEX)
    if not noise_tex or not wisp_tex:
        raise RuntimeError("Missing base fire noise textures for M_FireTornadoFunnel")

    node, wire, out, scalar, vector, custom = make_helpers(mat, "M_FireTornadoFunnel")
    uv = node(u.MaterialExpressionTextureCoordinate)
    time = node(u.MaterialExpressionTime)
    cam_vec = node(u.MaterialExpressionCameraVectorWS)
    wnorm = node(u.MaterialExpressionVertexNormalWS)
    noise_obj = node(
        u.MaterialExpressionTextureObject,
        texture=noise_tex,
        sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE,
    )
    wisp_obj = node(u.MaterialExpressionTextureObject, texture=wisp_tex)

    fade = scalar("Fade", 1.0)
    swirl = scalar("SwirlSpeed", 2.15)
    rise = scalar("RiseSpeed", 1.25)
    intensity = scalar("Intensity", 1.15)

    # Analytic vertex-shader WPO for live swirling billow & tornadic sway (zero foot drift at v=0)
    wpo = custom(
        """float u = UV.x;
float v = UV.y;
float anchor = smoothstep(0.02, 0.22, v);
float wave1 = sin(u * 18.849556 + v * 12.566371 - T * Swirl * 5.6);
float wave2 = cos(u * 31.415927 - v * 9.424778 - T * Swirl * 7.9);
float radial = (wave1 * 13.5 + wave2 * 6.8) * anchor;
float3 nrm = normalize(WNorm + float3(0.0, 0.0, 1e-4));
float3 sway = float3(sin(v * 4.4 - T * 4.6), cos(v * 3.8 - T * 4.1), 0.0) * (17.0 * v * v);
return (nrm * radial + sway) * clamp(Intensity, 0.25, 1.35);""",
        {"UV": (uv, ""), "T": (time, ""), "WNorm": (wnorm, ""), "Swirl": (swirl, ""), "Intensity": (intensity, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )

    # Pixel shader: domain-warped helical flame ribbons + dark charred soot border + DragonBreath R6 thermal palette
    fields = custom(
        """float u = UV.x;
float v = UV.y;
float2 warpUV = float2(u * 2.2 - T * Swirl * 0.55, v * 1.15 - T * Rise * 0.68);
float wSample = Texture2DSample(NoiseTex, NoiseTexSampler, warpUV).r;
float2 warp = (wSample - 0.5) * float2(0.16, 0.14);

float2 uv1 = float2(u * 3.2 - T * Swirl, v * 1.55 - T * Rise) + warp;
float2 uv2 = float2(u * 5.8 - T * Swirl * 1.48 + 0.31, v * 2.65 - T * Rise * 1.42 + 0.17) - warp * 0.7;
float2 uv3 = float2(u * 2.4 + T * Swirl * 0.30, v * 1.35 - T * Rise * 0.85) + warp * 0.5;

float n1 = Texture2DSample(NoiseTex, NoiseTexSampler, uv1).r;
float n2 = Texture2DSample(NoiseTex, NoiseTexSampler, uv2).r;
float wisp = Texture2DSample(WispTex, WispTexSampler, uv3).r;

// Dual intertwined spiral flame bands climbing furiously up the funnel
float sp1 = sin((u * 3.0 + v * 2.4) * 6.2831853 - T * Swirl * 5.6 + wSample * 3.2) * 0.5 + 0.5;
float sp2 = sin((u * 5.0 + v * 1.8) * 6.2831853 - T * Swirl * 7.8 - wSample * 2.4) * 0.5 + 0.5;
float turb = saturate(n1 * 0.50 + n2 * 0.32 + wisp * 0.28);
float ribbon = saturate(turb * 0.74 + sp1 * 0.38 + sp2 * 0.20 - 0.14);

// Ground-anchored fiery foot + violently torn licking upper flame crown
float baseIn = smoothstep(0.0, 0.05, v);
float topErode = 1.0 - smoothstep(0.62 - turb * 0.24, 0.99, v);
float vertMask = baseIn * topErode;

// Noise-eroded silhouette (preserves full bold thickness while preventing hard cone edge)
float ndv = abs(dot(normalize(CamVec), normalize(WNorm)));
float edgeMask = smoothstep(0.05, 0.32, ndv + turb * 0.26);

// Separate hot blazing fire core vs dark smoky crimson border for strong daytime contrast
float flameCore = saturate(smoothstep(0.24, 0.86, ribbon) * 1.15);
float sootRim = saturate(smoothstep(0.14, 0.58, turb * 0.82 + wisp * 0.42) * (1.0 - flameCore * 0.65));

// DragonBreath R6 / Meteor V6 fiery red-orange-amber blackbody ramp (no washed-out yellow body)
float heat = saturate(flameCore * (1.16 - 0.26 * v) + (1.0 - v) * 0.22 + sp2 * 0.12);
float3 c = lerp(float3(0.42, 0.018, 0.002), float3(1.55, 0.19, 0.011), smoothstep(0.08, 0.38, heat));
c = lerp(c, float3(2.65, 0.54, 0.028), smoothstep(0.34, 0.72, heat));
c = lerp(c, float3(3.60, 1.32, 0.18), smoothstep(0.70, 0.98, heat));

float alpha = saturate((flameCore * 0.94 + sootRim * 0.54) * vertMask * edgeMask) * saturate(Fade);
float3 emit = c * (0.95 + 1.85 * flameCore * flameCore) * Intensity * (0.18 + 0.82 * flameCore);
return float4(emit, alpha);""",
        {
            "UV": (uv, ""),
            "T": (time, ""),
            "CamVec": (cam_vec, ""),
            "WNorm": (wnorm, ""),
            "NoiseTex": (noise_obj, ""),
            "WispTex": (wisp_obj, ""),
            "Fade": (fade, ""),
            "Swirl": (swirl, ""),
            "Rise": (rise, ""),
            "Intensity": (intensity, ""),
        },
        u.CustomMaterialOutputType.CMOT_FLOAT4,
    )

    rgb = custom("return F.xyz;", {"F": (fields, "")}, u.CustomMaterialOutputType.CMOT_FLOAT3)
    alp = custom("return F.w;", {"F": (fields, "")}, u.CustomMaterialOutputType.CMOT_FLOAT1)

    df = node(u.MaterialExpressionDepthFade, fade_distance_default=22.0)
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
    out(wpo, "", u.MaterialProperty.MP_WORLD_POSITION_OFFSET)

    errors = [str(e) for e in LIB.recompile_material(mat)]
    if errors:
        raise RuntimeError("M_FireTornadoFunnel compile failed:\n" + "\n".join(errors))
    save_asset(mat)
    return mat


def build_heat_haze_material():
    """R2 Scorching Air Refraction Shell (same proven IOR technique as Fireball/M_FluidHoverHeatHalo)."""
    ap = f"{DEST}/M_FireTornadoHeatHaze"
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

    noise_n = u.load_asset(HEAT_NORMAL_TEX)
    if not noise_n:
        raise RuntimeError("Missing heat-haze normal texture: " + HEAT_NORMAL_TEX)

    node, wire, out, scalar, vector, custom = make_helpers(mat, "M_FireTornadoHeatHaze")
    uv = node(u.MaterialExpressionTextureCoordinate)
    time = node(u.MaterialExpressionTime)
    cam_vec = node(u.MaterialExpressionCameraVectorWS)
    wnorm = node(u.MaterialExpressionVertexNormalWS)
    fade_p = scalar("Fade", 1.0)
    strength_p = scalar("HeatStrength", 0.048)

    uv_a = custom(
        "return UV * float2(3.4, 2.4) + float2(-T * 1.15, -T * 1.75);",
        {"UV": (uv, ""), "T": (time, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT2,
    )
    uv_b = custom(
        "return UV * float2(5.2, 3.6) + float2(T * 0.65, -T * 2.35);",
        {"UV": (uv, ""), "T": (time, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT2,
    )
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
        """float v = UV.y;
float vert = smoothstep(0.0, 0.14, v) * (1.0 - smoothstep(0.76, 0.99, v));
float ndv = abs(dot(normalize(CamVec), normalize(WNorm)));
float rim = pow(saturate(ndv), 0.72);
float turb = 0.65 + 0.35 * saturate((A.y + B.x) * 0.5 + 0.5);
return vert * rim * turb * saturate(Fade);""",
        {"UV": (uv, ""), "CamVec": (cam_vec, ""), "WNorm": (wnorm, ""), "A": (samp_a, "RGB"), "B": (samp_b, "RGB"), "Fade": (fade_p, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT1,
    )
    df = node(u.MaterialExpressionDepthFade, fade_distance_default=26.0)
    df_pin = str(LIB.get_material_expression_input_names(df)[0])
    wire(mask, "", df, df_pin)

    ior = custom("return 1.0 + M * S;", {"M": (df, ""), "S": (strength_p, "")})
    op = custom("return M * 0.018;", {"M": (df, "")})

    out(blend_n, "", u.MaterialProperty.MP_NORMAL)
    out(ior, "", u.MaterialProperty.MP_REFRACTION)
    out(op, "", u.MaterialProperty.MP_OPACITY)

    errors = [str(e) for e in LIB.recompile_material(mat)]
    if errors:
        raise RuntimeError("M_FireTornadoHeatHaze compile failed:\n" + "\n".join(errors))
    save_asset(mat)
    return mat


def build_mantaflow_fire_material(mat_name: str, atlas_path: str, energy_boost: float = 1.0):
    """R2 Mantaflow 64-frame RGBA combustion sprite material (BLEND_ALPHA_COMPOSITE + single EyeAdaptationInverse)."""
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

    tex = u.load_asset(atlas_path)
    if not tex:
        raise RuntimeError("Missing Mantaflow combustion atlas: " + atlas_path)
    sample_hlsl = SAMPLE_HLSL_PATH.read_text(encoding="utf-8")

    node, wire, out, scalar, vector, custom = make_helpers(mat, mat_name)
    uv = node(u.MaterialExpressionTextureCoordinate)
    dyn = node(u.MaterialExpressionDynamicParameter, param_names=["SourceAge", "Mirror", "Energy", "SmokeRim"])
    pcol = node(u.MaterialExpressionParticleColor)
    atlas = node(u.MaterialExpressionTextureObject, texture=tex, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)

    fields = custom(
        sample_hlsl,
        {"UV": (uv, ""), "Dynamic": (dyn, "RGBA"), "Atlas": (atlas, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT4,
    )
    opacity = custom(
        """float f = max(0.0, Fields.r - 0.004);
float s = max(0.0, Fields.b - 0.012);
float flameOp = 1.0 - exp(-f * 5.6);
float smokeOp = (1.0 - exp(-s * 1.95)) * saturate(Dynamic.w);
return saturate(flameOp + smokeOp * (1.0 - flameOp * 0.72)) * Alpha;""",
        {"Fields": (fields, ""), "Dynamic": (dyn, "RGBA"), "Alpha": (pcol, "A")},
        u.CustomMaterialOutputType.CMOT_FLOAT1,
    )
    df = node(u.MaterialExpressionDepthFade, fade_distance_default=12.0)
    df_pin = str(LIB.get_material_expression_input_names(df)[0])
    wire(opacity, "", df, df_pin)

    thermal = custom(
        f"""float f = max(0.0, Fields.r - 0.004);
float flameOp = 1.0 - exp(-f * 5.6);
float heat = saturate(Fields.g * 0.70 + sqrt(saturate(Fields.r)) * 0.30);
float3 c = lerp(float3(0.55, 0.020, 0.002), float3(1.55, 0.21, 0.012), smoothstep(0.08, 0.40, heat));
c = lerp(c, float3(2.65, 0.56, 0.030), smoothstep(0.36, 0.74, heat));
c = lerp(c, float3(3.55, 1.32, 0.19), smoothstep(0.70, 0.98, heat));
return c * (1.35 + 4.8 * heat * heat) * {energy_boost:.3f} * max(0.0, Dynamic.z) * flameOp * Tint;""",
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
        raise RuntimeError(f"{mat_name} compile failed:\n" + "\n".join(errors))
    save_asset(mat)
    return mat


def build_volumetric_smoke_material():
    """R2 Volumetric Lit Charcoal Crown Smoke with bottom-lit orange fire bounce (Substrate + TLM_VOLUMETRIC_NON_DIRECTIONAL)."""
    ap = f"{DEST}/M_FireTornadoSmoke"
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

    node, wire, out, scalar, vector, custom = make_helpers(mat, "M_FireTornadoSmoke")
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
        "float v = max(0.0, Fields.b - 0.005); return (1.0 - exp(-v * 2.55)) * Alpha;",
        {"Fields": (fields, ""), "Alpha": (pcol, "A")},
        u.CustomMaterialOutputType.CMOT_FLOAT1,
    )
    df = node(u.MaterialExpressionDepthFade, fade_distance_default=18.0)
    df_pin = str(LIB.get_material_expression_input_names(df)[0])
    wire(opacity, "", df, df_pin)

    tint = custom(
        "return Tint * lerp(0.48, 1.24, Fields.a);",
        {"Fields": (fields, ""), "Tint": (pcol, "RGB")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    underglow = custom(
        """float bottom = 1.0 - smoothstep(0.10, 0.82, UV.y);
float smokeMass = saturate(Fields.b * 2.2);
float g = saturate(Dynamic.z) * bottom * smokeMass * (0.40 + 0.60 * Fields.a);
return float3(2.20, 0.36, 0.024) * g;""",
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
    emissive_pin = next((p for p in slab_pins if "emissive" in p.lower()), None)
    if emissive_pin:
        wire(inv, "", slab, emissive_pin)

    out(df, "", u.MaterialProperty.MP_OPACITY)
    out(tint, "", u.MaterialProperty.MP_BASE_COLOR)
    out(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    out(spec, "", u.MaterialProperty.MP_SPECULAR)
    out(inv, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    out(slab, "", u.MaterialProperty.MP_FRONT_MATERIAL)

    errors = [str(e) for e in LIB.recompile_material(mat)]
    if errors:
        raise RuntimeError("M_FireTornadoSmoke compile failed:\n" + "\n".join(errors))
    save_asset(mat)
    return mat


def build_ember_material():
    ap = f"{DEST}/M_FireTornadoEmber"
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

    node, wire, out, scalar, vector, custom = make_helpers(mat, "M_FireTornadoEmber")
    uv = node(u.MaterialExpressionTextureCoordinate)
    pcol = node(u.MaterialExpressionParticleColor)

    shape = custom(
        """float2 p = (UV - 0.5) * 2.0;
float r2 = p.x * p.x * 3.1 + p.y * p.y * 1.12;
float edgeKill = 1.0 - smoothstep(0.58, 0.98, length(p));
float core = exp(-r2 * 5.6);
float halo = exp(-r2 * 1.85) * 0.48;
float m = saturate(core + halo) * edgeKill * A;
return float4(RGB * (1.45 + core * 3.1) * m, m);""",
        {"UV": (uv, ""), "RGB": (pcol, "RGB"), "A": (pcol, "A")},
        u.CustomMaterialOutputType.CMOT_FLOAT4,
    )
    rgb = custom("return S.xyz;", {"S": (shape, "")}, u.CustomMaterialOutputType.CMOT_FLOAT3)
    alp = custom("return S.w;", {"S": (shape, "")}, u.CustomMaterialOutputType.CMOT_FLOAT1)

    df = node(u.MaterialExpressionDepthFade, fade_distance_default=12.0)
    df_pin = str(LIB.get_material_expression_input_names(df)[0])
    wire(alp, "", df, df_pin)

    out(rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    out(df, "", u.MaterialProperty.MP_OPACITY)
    compensate_exposure(mat)

    errors = [str(e) for e in LIB.recompile_material(mat)]
    if errors:
        raise RuntimeError("M_FireTornadoEmber compile failed:\n" + "\n".join(errors))
    save_asset(mat)
    return mat


def build_aim_corridor_decal():
    """Floating player-plane launch corridor aim material (MD_SURFACE, TwoSided, Unlit Translucent)
    with FORWARD-pointing animated chevrons and obstacle-linger vortex ring at along == Length."""
    ap = f"{DEST}/M_FireTornadoAimCorridor"
    mat = create_or_reset_material(ap)
    for k, v in dict(
        material_domain=u.MaterialDomain.MD_SURFACE,
        blend_mode=u.BlendMode.BLEND_TRANSLUCENT,
        shading_model=u.MaterialShadingModel.MSM_UNLIT,
        translucency_pass=u.MaterialTranslucencyPass.MTP_BEFORE_DOF,
        two_sided=True,
        disable_depth_test=False,
        output_translucent_velocity=False,
        is_translucency_velocity_from_depth=False,
    ).items():
        mat.set_editor_property(k, v)

    node, wire, out, scalar, vector, custom = make_helpers(mat, "M_FireTornadoAimCorridor")
    world = node(u.MaterialExpressionWorldPosition)
    time = node(u.MaterialExpressionTime)

    start_pos = vector("StartPos", u.LinearColor(0.0, 0.0, 0.0, 1.0))
    fwd_dir = vector("ForwardDir", u.LinearColor(1.0, 0.0, 0.0, 1.0))
    right_dir = vector("RightDir", u.LinearColor(0.0, 1.0, 0.0, 1.0))
    length_p = scalar("Length", 1200.0)
    half_w = scalar("HalfWidth", 160.0)
    blocked_p = scalar("BlockedStop", 0.0)
    fade_p = scalar("Fade", 1.0)
    tint = vector("Tint", u.LinearColor(0.95, 0.20, 0.07, 1.0))

    res = custom(
        """float3 delta = World - StartPos;
float3 fwd = normalize(float3(ForwardDir.x, ForwardDir.y, 0.0) + float3(1e-5, 0, 0));
float3 rgt = normalize(float3(RightDir.x, RightDir.y, 0.0) + float3(0, 1e-5, 0));
float along = dot(delta, fwd);
float lat = dot(delta, rgt);
float len = max(0.0, Length);
float hw = max(20.0, HalfWidth);

// Stadium/capsule SDF representing the exact swept damage corridor on the player's plane
float clamped = clamp(along, 0.0, len);
float distEdge = length(float2(along - clamped, lat));
float lineW = max(3.5, fwidth(distEdge) * 1.45);
float border = 1.0 - smoothstep(lineW, lineW * 2.2, abs(distEdge - hw));

// Crisp inner launch ring at start so player sees tornado spawn footprint
float startRingD = length(float2(along, lat));
float startRing = (1.0 - smoothstep(lineW * 0.85, lineW * 1.85, abs(startRingD - hw * 0.86))) * 0.55;

// Endpoint / obstacle linger vortex ring at along == len (pulses brightly when BlockedStop > 0.5)
float endRingD = length(float2(along - len, lat));
float pulse = 0.78 + 0.22 * sin(T * 7.5);
float blk = saturate(BlockedStop);
float endRing = (1.0 - smoothstep(lineW * 0.85, lineW * 2.0, abs(endRingD - hw * 0.86))) * lerp(0.32, 0.92 * pulse, blk);
float endCore = exp(-pow(endRingD / max(24.0, hw * 0.38), 2.0)) * 0.38 * pulse * blk;

// Animated FORWARD chevrons along centerline: tip (lat=0) leads ahead of outer wings
float hasRun = smoothstep(55.0, 140.0, len);
float inCorr = (1.0 - smoothstep(hw * 0.52, hw * 0.88, abs(lat)))
             * smoothstep(0.0, 55.0, along)
             * (1.0 - smoothstep(max(0.0, len - 55.0), max(1.0, len), along))
             * hasRun;
float cPhase = frac((along + abs(lat) * 0.68) / 145.0 - T * 2.3);
float chev = smoothstep(0.74, 0.90, cPhase) * (1.0 - smoothstep(0.90, 0.99, cPhase)) * inCorr;

// Subtle warm translucent plane fill + crisp capsule outer clip (renders cleanly over castle walls & open air)
float fill = (1.0 - smoothstep(hw - lineW, hw, distEdge)) * 0.085;
float edgeClip = 1.0 - smoothstep(hw + lineW * 2.4, hw + lineW * 4.0, distEdge);

float op = saturate(border * 0.94 + startRing + endRing + endCore + chev * 0.82 + fill) * edgeClip * saturate(Fade);
float boost = 1.35 + border * 0.70 + chev * 1.35 + endRing * 0.95 + endCore * 1.25;
float3 col = lerp(Tint, float3(1.0, 0.58, 0.14), saturate(endCore * 1.6 + chev * 0.45));
return float4(col * boost, op);""",
        {
            "World": (world, ""),
            "T": (time, ""),
            "StartPos": (start_pos, "RGB"),
            "ForwardDir": (fwd_dir, "RGB"),
            "RightDir": (right_dir, "RGB"),
            "Length": (length_p, ""),
            "HalfWidth": (half_w, ""),
            "BlockedStop": (blocked_p, ""),
            "Fade": (fade_p, ""),
            "Tint": (tint, "RGB"),
        },
        u.CustomMaterialOutputType.CMOT_FLOAT4,
    )
    rgb = custom("return R.xyz;", {"R": (res, "")}, u.CustomMaterialOutputType.CMOT_FLOAT3)
    alp = custom("return R.w;", {"R": (res, "")}, u.CustomMaterialOutputType.CMOT_FLOAT1)

    out(rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    out(alp, "", u.MaterialProperty.MP_OPACITY)
    compensate_exposure(mat)

    errors = [str(e) for e in LIB.recompile_material(mat)]
    if errors:
        raise RuntimeError("M_FireTornadoAimCorridor compile failed:\n" + "\n".join(errors))
    save_asset(mat)
    return mat


def build_ground_scorch_decal():
    """R2 Molten-Crack Ground Scorch Decal (drives both active fiery foot Heat=1 and cooling scorched wake Heat->0)."""
    ap = f"{DEST}/M_FireTornadoScorch"
    mat = create_or_reset_material(ap)
    mat.set_editor_property("material_domain", u.MaterialDomain.MD_DEFERRED_DECAL)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)

    noise_tex = u.load_asset(NOISE_GRAY_TEX)
    if not noise_tex:
        raise RuntimeError("Missing noise texture for M_FireTornadoScorch")

    node, wire, out, scalar, vector, custom = make_helpers(mat, "M_FireTornadoScorch")
    world = node(u.MaterialExpressionWorldPosition)
    time = node(u.MaterialExpressionTime)
    noise_obj = node(
        u.MaterialExpressionTextureObject,
        texture=noise_tex,
        sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE,
    )
    center = vector("Center", u.LinearColor(0.0, 0.0, 0.0, 1.0))
    radius = scalar("Radius", 160.0)
    fade = scalar("Fade", 1.0)
    heat_p = scalar("Heat", 1.0)

    res = custom(
        """float3 delta = World - Center;
float d = length(delta.xy);
float r = max(20.0, Radius);
float nr = d / r;
float ang = atan2(delta.y, delta.x);
float h = saturate(Heat);

// World-anchored scorched cracks so trailing wake never slides across ground
float n1 = Texture2DSample(NoiseTex, NoiseTexSampler, World.xy / 150.0).r;
float n2 = Texture2DSample(NoiseTex, NoiseTexSampler, World.xy / 58.0 + float2(0.37, 0.71)).r;
float cracks = smoothstep(0.60, 0.86, 1.0 - abs(n1 - 0.5) * 2.0) * (0.55 + 0.45 * n2);
float swirl = sin(ang * 5.0 - T * 7.5 + nr * 8.0 + n1 * 3.0) * 0.5 + 0.5;
float floorBand = 1.0 - smoothstep(85.0, 120.0, abs(delta.z));

// Charred soot base persists as Heat cools; glowing cracks & swirling damage ring cool from molten to ash
float scorchEdge = 1.0 - smoothstep(0.55 - n1 * 0.14, 1.04, nr);
float eye = exp(-nr * nr * 3.8) * (0.55 + 0.45 * swirl);
float ring = exp(-pow((nr - 0.89) / 0.12, 2.0)) * (0.45 + 0.55 * swirl) * smoothstep(0.15, 0.65, h);
float glow = saturate((eye * 0.85 + ring * 0.90 + cracks * scorchEdge * 1.15) * h);

float3 emberCol = lerp(float3(0.85, 0.07, 0.005), float3(2.45, 0.48, 0.025), smoothstep(0.12, 0.60, glow));
emberCol = lerp(emberCol, float3(3.60, 1.35, 0.22), smoothstep(0.62, 0.98, glow));
float op = saturate(scorchEdge * (0.58 + 0.24 * n2) + glow * 0.72) * floorBand * saturate(Fade);
return float4(emberCol * glow * 1.65, op);""",
        {
            "World": (world, ""),
            "T": (time, ""),
            "NoiseTex": (noise_obj, ""),
            "Center": (center, "RGB"),
            "Radius": (radius, ""),
            "Fade": (fade, ""),
            "Heat": (heat_p, ""),
        },
        u.CustomMaterialOutputType.CMOT_FLOAT4,
    )
    base = custom("return float3(0.025, 0.012, 0.008);", {}, u.CustomMaterialOutputType.CMOT_FLOAT3)
    rgb = custom("return R.xyz;", {"R": (res, "")}, u.CustomMaterialOutputType.CMOT_FLOAT3)
    alp = custom("return R.w;", {"R": (res, "")}, u.CustomMaterialOutputType.CMOT_FLOAT1)

    out(base, "", u.MaterialProperty.MP_BASE_COLOR)
    out(rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    out(alp, "", u.MaterialProperty.MP_OPACITY)

    errors = [str(e) for e in LIB.recompile_material(mat)]
    if errors:
        raise RuntimeError("M_FireTornadoScorch compile failed:\n" + "\n".join(errors))
    save_asset(mat)
    return mat


def create_clean_system(name: str, params, bounds_min, bounds_max):
    ap = f"{DEST}/{name}"
    container_src = "/Game/Skills/FireMagic20260921/RealisticV5/NS_MeteorNaturalAfterfire"
    s = u.load_asset(ap) if EAL.does_asset_exist(ap) else EAL.duplicate_asset(container_src, ap)
    if not s:
        raise RuntimeError(f"Failed to create NiagaraSystem {ap} from {container_src}")
    for e in emitters(s):
        API.call_method("RemoveEmitter", (ref(s, e),))
    for key, typ in params:
        user_parameter(s, key, typ)
    s.set_editor_property("fixed_bounds", u.Box(min=u.Vector(*bounds_min), max=u.Vector(*bounds_max)))
    return s


def add_continuous_layer(
    s, name, mat, rate_expr: str, local: bool, spawn: dict, update: dict,
    alignment="CustomAlignment", pivot_y=0.5, sort_hint=1, cols=1, rows=1,
):
    setup_emitter(s, name, mat, 10, local)
    expression(s, name, "EmitterUpdateScript", "SpawnRate", "SpawnRate", rate_expr)
    setdata(
        "SetRendererData",
        u.NiagaraExt_RendererData,
        ref(s, name, renderer=0),
        {
            "SubImageSize": {"X": cols, "Y": rows},
            "bSubImageBlend": cols > 1 or rows > 1,
            "PivotInUVSpace": {"X": 0.5, "Y": pivot_y},
            "Alignment": alignment,
            "SortOrderHint": sort_hint,
            "bEnableCameraDistanceCulling": True,
            "MinCameraDistance": 0.0,
            "MaxCameraDistance": 12000.0,
        },
    )
    assignments(s, name, "ParticleSpawnScript", spawn)
    assignments(s, name, "ParticleUpdateScript", update)


def add_burst_layer(
    s, name, mat, count: int, delay: float, loop_duration: float, local: bool,
    spawn: dict, update: dict, alignment="Unaligned", pivot_y=0.5, sort_hint=1,
):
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


def build_gather_niagara(flame_mat, ember_mat):
    """R2 Staff-Tip Charging Mini-Tornado: crisp roaring Mantaflow micro-vortex + orbiting flame whips + dense sparks."""
    s = create_clean_system(
        "NS_FireTornadoGather",
        [("Scale", FLOAT), ("Strength", FLOAT)],
        (-110, -110, -60),
        (110, 110, 140),
    )
    env = smooth("0", ".14", N) + "*(1-" + smooth(".56", "1", N) + ")"
    sc = "max(.20, User.Scale)"
    st = "saturate(User.Strength)"

    # 1. Tight roaring inner micro-funnel
    theta = f"({VAR}*6.2831853 + {AGE}*(12.5 - 3.0*{N}))"
    rad = f"{sc} * lerp(3.5, 21.0, pow({N}, 0.72)) * (.80 + .34*{SEED})"
    z_pos = f"{sc} * (-6.0 + 58.0 * {N})"
    pos = f"float3(cos({theta})*{rad}, sin({theta})*{rad}, {z_pos})"
    tang = f"normalize(float3(-sin({theta})*0.62, cos({theta})*0.62, 1.0))"
    core_common = {
        "Particles.Position": (POSITION, pos),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, tang),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(20, 38) * (.78 + .38*{VAR2}) * {sc}"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, 0.92, 0.85, 0.95 * {st} * {env})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(frac({VAR} + {AGE}*1.15), {SEED}, 1.35 - 0.55*{N}, 0.25)"),
    }
    add_continuous_layer(
        s, "GatherCoreFlame", flame_mat, f"42.0 * {st}", True,
        {"Particles.Lifetime": (FLOAT, f"0.42 + 0.20*{SEED}"), **core_common},
        core_common, alignment="CustomAlignment", pivot_y=0.66, sort_hint=2,
    )

    # 2. Outer flame tongues swirling tightly around staff crystal
    w_theta = f"({VAR2}*6.2831853 + {AGE}*(9.5 + 2.5*{SEED}))"
    w_rad = f"{sc} * lerp(10.0, 29.0, pow({N}, 0.65)) * (.85 + .25*{VAR})"
    w_z = f"{sc} * (2.0 + 52.0 * {N})"
    w_common = {
        "Particles.Position": (POSITION, f"float3(cos({w_theta})*{w_rad}, sin({w_theta})*{w_rad}, {w_z})"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, f"normalize(float3(-sin({w_theta})*0.85, cos({w_theta})*0.85, 0.72))"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(16, 42) * (.75 + .40*{SEED}) * {sc}"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, 0.84, 0.72, 0.80 * {st} * {env})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(frac({SEED} + {AGE}*0.95), {VAR}, 1.05 - 0.45*{N}, 0.40)"),
    }
    add_continuous_layer(
        s, "GatherOuterWhips", flame_mat, f"24.0 * {st}", True,
        {"Particles.Lifetime": (FLOAT, f"0.46 + 0.22*{VAR2}"), **w_common},
        w_common, alignment="CustomAlignment", pivot_y=0.68, sort_hint=1,
    )

    # 3. Orbiting incandescent sparks sucked upward
    e_theta = f"({VAR}*6.2831853 + {AGE}*(14.0 + 4.5*{SEED}))"
    e_rad = f"{sc} * (6.5 + 28.0*{N}*(0.65 + 0.55*{VAR2}))"
    e_z = f"{sc} * (-8.0 + 64.0*{N})"
    e_common = {
        "Particles.Position": (POSITION, f"float3(cos({e_theta})*{e_rad}, sin({e_theta})*{e_rad}, {e_z})"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, f"normalize(float3(-sin({e_theta}), cos({e_theta}), 0.65))"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(3.0, 10.5) * (.60 + .70*{SEED}) * {sc}"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(3.4, 1.05, 0.16, 0.98 * {st} * {env})"),
    }
    add_continuous_layer(
        s, "GatherEmbers", ember_mat, f"44.0 * {st}", True,
        {"Particles.Lifetime": (FLOAT, f"0.38 + 0.28*{VAR2}"), **e_common},
        e_common, alignment="CustomAlignment", pivot_y=0.5, sort_hint=3,
    )

    save_asset(s)
    return s


def build_column_niagara(wake_flame_mat, impact_flame_mat, smoke_mat, ember_mat):
    """R2 6-Layer Realistic Fire-Whirl Column:
      1. IncandescentCore   (high-velocity blazing inner spine)
      2. MantaflowFlameBody (dense billowing red-orange combustion wall)
      3. GroundSuctionCollar(wide floor-skimming inward vortex fire skirt)
      4. OuterFlameWhips    (whipped outer flame ribbons signaling exact damage radius)
      5. EmberStorm         (dense incandescent sparks streaming back along -ForwardDir)
      6. CrownSootPlume     (bold dark charcoal crown smoke with inner fire under-glow for daytime contrast)
    """
    s = create_clean_system(
        "NS_FireTornadoColumn",
        [
            ("Radius", FLOAT),
            ("Height", FLOAT),
            ("Intensity", FLOAT),
            ("ForwardDir", VEC3),
            ("MoveSpeed", FLOAT),
        ],
        (-760, -760, -160),
        (760, 760, 1180),
    )

    env = smooth("0", ".12", N) + "*(1-" + smooth(".58", "1", N) + ")"
    scale_r = "max(0.78, User.Radius / 160.0)"
    scale_h = "max(0.78, User.Height / 420.0)"
    # Sub-linear radius-adaptive density so Lv20 stays thick without unbounded particle explosion
    rate_m = "clamp(sqrt(max(0.5, User.Radius / 160.0)), 0.85, 1.45) * saturate(User.Intensity)"

    # 1. IncandescentCore: blazing tight inner thermal spine
    ic_theta = f"({VAR}*6.2831853 + {AGE}*(11.2 - 2.8*{N} + 1.8*{SEED}))"
    ic_rad = f"User.Radius * lerp(0.14, 0.50, pow({N}, 0.78)) * (0.72 + 0.40*{SEED})"
    ic_z = f"User.Height * (0.02 + 0.90 * pow({N}, 0.88))"
    ic_lag = f"(-User.ForwardDir * ({N} * {N} * min(User.MoveSpeed * 0.08, 45.0)))"
    ic_common = {
        "Particles.Position": (POSITION, f"float3(cos({ic_theta})*{ic_rad}, sin({ic_theta})*{ic_rad}, {ic_z}) + {ic_lag}"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, f"normalize(float3(-sin({ic_theta})*0.55, cos({ic_theta})*0.55, 1.0))"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(86, 162) * (0.82 + 0.34*{VAR2}) * (0.74 + 0.44*{N}) * {scale_r}"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, 0.94, 0.88, 0.96 * saturate(User.Intensity) * {env})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(frac({VAR} + {AGE}*1.05), {SEED}, 1.55 - 0.55*{N}, 0.22)"),
    }
    add_continuous_layer(
        s, "IncandescentCore", wake_flame_mat, f"56.0 * {rate_m}", True,
        {"Particles.Lifetime": (FLOAT, f"0.58 + 0.24*{SEED}"), **ic_common},
        ic_common, alignment="CustomAlignment", pivot_y=0.68, sort_hint=2,
    )

    # 2. MantaflowFlameBody: thick roaring red-orange combustion body filling the vortex wall
    fb_theta = f"({VAR2}*6.2831853 + {AGE}*(7.6 - 2.1*{N} + 1.5*{VAR}))"
    fb_rad = f"User.Radius * lerp(0.38, 0.92, pow({N}, 0.70)) * (0.80 + 0.28*{SEED})"
    fb_z = f"User.Height * (0.04 + 0.98 * pow({N}, 0.92))"
    fb_lag = f"(-User.ForwardDir * ({N} * min(User.MoveSpeed * 0.14, 78.0)))"
    fb_common = {
        "Particles.Position": (POSITION, f"float3(cos({fb_theta})*{fb_rad}, sin({fb_theta})*{fb_rad}, {fb_z}) + {fb_lag}"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, f"normalize(float3(-sin({fb_theta})*0.72, cos({fb_theta})*0.72, 0.92))"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(124, 198) * (0.80 + 0.36*{SEED}) * (0.72 + 0.48*{N}) * {scale_r}"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, 0.88, 0.78, 0.92 * saturate(User.Intensity) * {env})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(frac({SEED} + {AGE}*0.88), {VAR2}, 1.20 - 0.50*{N}, 0.46)"),
    }
    add_continuous_layer(
        s, "MantaflowFlameBody", wake_flame_mat, f"70.0 * {rate_m}", True,
        {"Particles.Lifetime": (FLOAT, f"0.76 + 0.32*{VAR2}"), **fb_common},
        fb_common, alignment="CustomAlignment", pivot_y=0.66, sort_hint=1,
    )

    # 3. GroundSuctionCollar: wide floor-hugging swirling vortex skirt sweeping inward & up off the terrain
    gs_theta = f"({ANGLE} + {AGE}*(11.8 + 2.8*{SEED}))"
    gs_rad = f"User.Radius * lerp(1.18, 0.38, pow({N}, 0.68)) * (0.84 + 0.24*{VAR})"
    gs_z = f"(22.0 + 88.0 * pow({N}, 1.25)) * {scale_h}"
    gs_env = smooth("0", ".15", N) + "*(1-" + smooth(".52", "1", N) + ")"
    gs_common = {
        "Particles.Position": (POSITION, f"float3(cos({gs_theta})*{gs_rad}, sin({gs_theta})*{gs_rad}, {gs_z})"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, f"normalize(float3(-sin({gs_theta})*0.92 - cos({gs_theta})*0.35, cos({gs_theta})*0.92 - sin({gs_theta})*0.35, 0.28 + 0.55*{N}))"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(142, 98) * (0.80 + 0.35*{VAR2}) * (0.78 + 0.38*{N}) * {scale_r}"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, 0.86, 0.74, 0.90 * saturate(User.Intensity) * {gs_env})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(saturate({N}*0.92 + 0.04), {VAR}, 1.25 - 0.55*{N}, 0.52)"),
    }
    add_continuous_layer(
        s, "GroundSuctionCollar", impact_flame_mat, f"44.0 * {rate_m}", True,
        {"Particles.Lifetime": (FLOAT, f"0.50 + 0.22*{SEED}"), **gs_common},
        gs_common, alignment="CustomAlignment", pivot_y=0.58, sort_hint=1,
    )

    # 4. OuterFlameWhips: dramatic whipped flame tongues communicating exact outer damage radius
    ow_theta = f"({VAR}*6.2831853 + {AGE}*(6.2 - 1.6*{N} + 1.6*{VAR2}))"
    ow_rad = f"User.Radius * lerp(0.76, 1.12, pow({N}, 0.62)) * (0.90 + 0.16*{SEED})"
    ow_z = f"User.Height * (0.08 + 0.95 * {N})"
    ow_lag = f"(-User.ForwardDir * ({N} * min(User.MoveSpeed * 0.18, 95.0)))"
    ow_common = {
        "Particles.Position": (POSITION, f"float3(cos({ow_theta})*{ow_rad}, sin({ow_theta})*{ow_rad}, {ow_z}) + {ow_lag}"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, f"normalize(float3(-sin({ow_theta})*0.88, cos({ow_theta})*0.88, 0.68))"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(72, 186) * (0.78 + 0.36*{VAR}) * (0.68 + 0.48*{N}) * {scale_r}"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, 0.80, 0.66, 0.82 * saturate(User.Intensity) * {env})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(frac({VAR2} + {AGE}*0.92), {SEED}, 1.05 - 0.50*{N}, 0.38)"),
    }
    add_continuous_layer(
        s, "OuterFlameWhips", wake_flame_mat, f"32.0 * {rate_m}", True,
        {"Particles.Lifetime": (FLOAT, f"0.68 + 0.30*{VAR}"), **ow_common},
        ow_common, alignment="CustomAlignment", pivot_y=0.70, sort_hint=1,
    )

    # 5. EmberStorm: dense torrent of blazing elongated cinders flung outward & trailing behind
    em_theta = f"({VAR}*6.2831853 + {AGE}*(10.5 - 2.4*{N} + 3.6*{SEED}))"
    em_rad = f"User.Radius * (0.45 + 1.02 * pow({N}, 0.62)) * (0.72 + 0.55*{VAR2})"
    em_z = f"User.Height * (0.04 + 1.18 * {N})"
    em_lag = f"(-User.ForwardDir * ({N} * min(User.MoveSpeed * 0.32, 185.0)))"
    em_common = {
        "Particles.Position": (POSITION, f"float3(cos({em_theta})*{em_rad}, sin({em_theta})*{em_rad}, {em_z}) + {em_lag}"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, f"normalize(float3(-sin({em_theta}), cos({em_theta}), 0.42))"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(7.5, 29.0) * (0.58 + 0.80*{SEED}) * {scale_r}"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(3.6, 1.12, 0.16, 0.98 * saturate(User.Intensity) * {env})"),
    }
    add_continuous_layer(
        s, "EmberStorm", ember_mat, f"92.0 * {rate_m}", True,
        {"Particles.Lifetime": (FLOAT, f"0.68 + 0.46*{VAR2}"), **em_common},
        em_common, alignment="CustomAlignment", pivot_y=0.5, sort_hint=3,
    )

    # 6. CrownSootPlume: bold dark-charcoal billowing upper smoke crown with orange fire under-glow
    sm_theta = f"({ANGLE} + {AGE}*(3.8 - 1.3*{N}))"
    sm_rad = f"User.Radius * lerp(0.58, 1.44, pow({N}, 0.85)) * (0.82 + 0.30*{SEED})"
    sm_z = f"User.Height * (0.36 + 0.92 * {N})"
    sm_lag = f"(-User.ForwardDir * ({N} * min(User.MoveSpeed * 0.42, 240.0)))"
    sm_env = smooth("0", ".18", N) + "*(1-" + smooth(".52", "1", N) + ")"
    sm_common = {
        "Particles.Position": (POSITION, f"float3(cos({sm_theta})*{sm_rad}, sin({sm_theta})*{sm_rad}, {sm_z}) + {sm_lag}"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, "float3(0,0,1)"),
        "Particles.SpriteRotation": (FLOAT, f"{VAR}*360.0 + {AGE}*(52.0 - 104.0*{SEED})"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(185, 185) * (0.75 + 0.62*{N}) * (0.82 + 0.34*{VAR2}) * {scale_r}"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(0.085, 0.072, 0.068, 0.58 * saturate(User.Intensity) * {sm_env})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(0.14 + 0.84*{N}, {VAR}, max(0.0, 0.85 - 1.15*{N}), 0)"),
    }
    add_continuous_layer(
        s, "CrownSootPlume", smoke_mat, f"30.0 * {rate_m}", True,
        {"Particles.Lifetime": (FLOAT, f"1.25 + 0.50*{SEED}"), **sm_common},
        sm_common, alignment="Unaligned", pivot_y=0.5, sort_hint=0,
    )

    save_asset(s)
    return s


def build_launch_burst_niagara(impact_flame_mat, smoke_mat, ember_mat):
    """R2 One-Shot Launch Ignition Eruption: eruptive ground fire ring + upward combustion blast + spark shower + soot ring."""
    s = create_clean_system(
        "NS_FireTornadoLaunchBurst",
        [("Radius", FLOAT), ("Height", FLOAT)],
        (-700, -700, -120),
        (700, 700, 900),
    )

    scale_r = "max(0.75, User.Radius / 160.0)"
    scale_h = "max(0.75, User.Height / 420.0)"
    fire_fade = f"(1-{smooth('.56','1',N)})"
    smoke_fade = f"{smooth('0','.10',N)}*(1-{smooth('.46','1',N)})"

    # 1. Central rising ignition eruption column
    b_ang = f"({ANGLE} + {AGE}*6.5)"
    b_rad = f"User.Radius * (0.10 + (0.48 + 0.22*{SEED}) * (1 - exp(-{AGE}*7.5)))"
    b_z = f"(45.0 + {AGE} * (280.0 + 160.0*{VAR})) * {scale_h}"
    b_common = {
        "Particles.Position": (POSITION, f"float3(cos({b_ang})*{b_rad}, sin({b_ang})*{b_rad}, {b_z})"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, "float3(0,0,1)"),
        "Particles.SpriteRotation": (FLOAT, f"{VAR}*360.0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(175, 225) * (0.78 + 0.34*{VAR2}) * (0.65 + 0.45*(1-exp(-{AGE}*10))) * {scale_r}"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, 0.94, 0.86, 0.94 * {fire_fade})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4({N}, {VAR}, 1.55 - 0.65*{N}, 0.35)"),
    }
    add_burst_layer(
        s, "IgnitionCoreBlast", impact_flame_mat, 8, 0.0, 1.8, True,
        {"Particles.Lifetime": (FLOAT, f"0.58 + 0.24*{SEED}"), **b_common},
        b_common, alignment="Unaligned", pivot_y=0.60, sort_hint=2,
    )

    # 2. Ground radial fire shock ring skimming out to full tornado radius
    r_ang = f"({ANGLE} + {AGE}*4.2)"
    r_rad = f"User.Radius * (0.18 + (0.98 + 0.16*{SEED}) * (1 - exp(-{AGE}*8.5)))"
    r_z = f"(22.0 + 46.0*{N}) * {scale_h}"
    r_common = {
        "Particles.Position": (POSITION, f"float3(cos({r_ang})*{r_rad}, sin({r_ang})*{r_rad}, {r_z})"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, f"normalize(float3(cos({r_ang}), sin({r_ang}), 0.22))"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(128, 92) * (0.78 + 0.34*{VAR}) * (0.72 + 0.42*{N}) * {scale_r}"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, 0.86, 0.72, 0.88 * {fire_fade})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4({N}, {SEED}, 1.35 - 0.65*{N}, 0.48)"),
    }
    add_burst_layer(
        s, "IgnitionGroundRing", impact_flame_mat, 14, 0.01, 1.8, True,
        {"Particles.Lifetime": (FLOAT, f"0.48 + 0.22*{VAR2}"), **r_common},
        r_common, alignment="CustomAlignment", pivot_y=0.55, sort_hint=1,
    )

    # 3. Skyward incandescent spark eruption
    sp_ang = f"({ANGLE} + {AGE}*(7.5 + 3.5*{SEED}))"
    sp_rad = f"User.Radius * (0.20 + (0.95 + 0.55*{VAR2}) * (1 - exp(-{AGE}*5.2)))"
    sp_z = f"(20.0 + {AGE}*(420.0 + 360.0*{SEED}) - 190.0*{AGE}*{AGE}) * {scale_h}"
    sp_common = {
        "Particles.Position": (POSITION, f"float3(cos({sp_ang})*{sp_rad}, sin({sp_ang})*{sp_rad}, max(8.0, {sp_z}))"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, f"normalize(float3(-sin({sp_ang})*0.7, cos({sp_ang})*0.7, 0.85))"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(7.0, 32.0) * (0.55 + 0.85*{VAR}) * {scale_r}"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(3.8, 1.18, 0.18, 0.98 * {fire_fade})"),
    }
    add_burst_layer(
        s, "IgnitionSparkEruption", ember_mat, 44, 0.0, 1.8, True,
        {"Particles.Lifetime": (FLOAT, f"0.58 + 0.46*{VAR2}"), **sp_common},
        sp_common, alignment="CustomAlignment", pivot_y=0.5, sort_hint=3,
    )

    # 4. Dark charcoal ground shock-smoke rolling out
    ds_ang = f"({ANGLE} + {AGE}*2.4)"
    ds_rad = f"User.Radius * (0.35 + (1.05 + 0.28*{SEED}) * (1 - exp(-{AGE}*4.5)))"
    ds_z = f"(36.0 + {AGE}*(75.0 + 45.0*{VAR})) * {scale_h}"
    ds_common = {
        "Particles.Position": (POSITION, f"float3(cos({ds_ang})*{ds_rad}, sin({ds_ang})*{ds_rad}, {ds_z})"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, "float3(0,0,1)"),
        "Particles.SpriteRotation": (FLOAT, f"{VAR}*360.0 + {AGE}*(45.0 - 90.0*{SEED})"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(165, 130) * (0.75 + 0.42*{VAR2}) * (0.70 + 0.55*{N}) * {scale_r}"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(0.11, 0.092, 0.082, 0.54 * {smoke_fade})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(0.16 + 0.84*{N}, {VAR}, max(0.0, 0.90 - 1.3*{N}), 0)"),
    }
    add_burst_layer(
        s, "IgnitionSootPuff", smoke_mat, 10, 0.025, 1.8, True,
        {"Particles.Lifetime": (FLOAT, f"0.95 + 0.45*{SEED}"), **ds_common},
        ds_common, alignment="Unaligned", pivot_y=0.5, sort_hint=0,
    )

    save_asset(s)
    return s


def main():
    abort_if_in_pie()
    EAL.make_directory(DEST)
    EAL.make_directory(ICON_DEST)

    if os.environ.get("FIRE_TORNADO_ONLY_CORRIDOR") == "1":
        corridor_mat = build_aim_corridor_decal()
        pkg = corridor_mat.get_path_name().split(".")[0]
        r3_receipt = Path("F:/FPSGAMEData/ArtProduction/FireTornado20261128/R3/corridor-plane-receipt.json")
        r3_receipt.parent.mkdir(parents=True, exist_ok=True)
        r3_receipt.write_text(json.dumps({
            "feature": "FireTornado20261128",
            "batch": "R3_PlaneCorridor",
            "skillId": "fireTornado",
            "assets": [{"package": pkg, "disk": str(disk_uasset(pkg)), "sha256": sha256(disk_uasset(pkg))}],
            "runtimeTested": False,
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        u.log("FIRE_TORNADO_R3_CORRIDOR_COMPLETE pkg=" + pkg + " receipt=" + str(r3_receipt))
        return

    icon_asset = import_icon()
    funnel_mat = build_funnel_material()
    funnel_mesh = import_vfx_mesh(FUNNEL_OBJ, "SM_FireTornadoFunnel", funnel_mat)
    haze_mat = build_heat_haze_material()
    haze_mesh = import_vfx_mesh(HAZE_OBJ, "SM_FireTornadoHeatHaze", haze_mat)
    ember_mat = build_ember_material()
    wake_flame_mat = build_mantaflow_fire_material("M_FireTornadoFlame", MANTA_WAKE_TEX, energy_boost=1.08)
    impact_flame_mat = build_mantaflow_fire_material("M_FireTornadoBurstFlame", MANTA_IMPACT_TEX, energy_boost=1.18)
    smoke_mat = build_volumetric_smoke_material()
    corridor_mat = build_aim_corridor_decal()
    scorch_mat = build_ground_scorch_decal()
    gather_ns = build_gather_niagara(wake_flame_mat, ember_mat)
    column_ns = build_column_niagara(wake_flame_mat, impact_flame_mat, smoke_mat, ember_mat)
    burst_ns = build_launch_burst_niagara(impact_flame_mat, smoke_mat, ember_mat)

    saved_paths = [
        icon_asset,
        funnel_mesh,
        funnel_mat.get_path_name().split(".")[0],
        haze_mesh,
        haze_mat.get_path_name().split(".")[0],
        ember_mat.get_path_name().split(".")[0],
        wake_flame_mat.get_path_name().split(".")[0],
        impact_flame_mat.get_path_name().split(".")[0],
        smoke_mat.get_path_name().split(".")[0],
        corridor_mat.get_path_name().split(".")[0],
        scorch_mat.get_path_name().split(".")[0],
        gather_ns.get_path_name().split(".")[0],
        column_ns.get_path_name().split(".")[0],
        burst_ns.get_path_name().split(".")[0],
    ]
    RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    receipt = {
        "feature": "FireTornado20261128",
        "batch": "R2",
        "style": "RealisticFireWhirl",
        "skillId": "fireTornado",
        "funnelObj": str(FUNNEL_OBJ),
        "funnelObjSha256": sha256(FUNNEL_OBJ),
        "heatHazeObj": str(HAZE_OBJ),
        "heatHazeObjSha256": sha256(HAZE_OBJ),
        "reusedAtlases": [MANTA_WAKE_TEX, MANTA_IMPACT_TEX, NOISE_GRAY_TEX, WISP_TEX, HEAT_NORMAL_TEX],
        "assets": [
            {"package": p, "disk": str(disk_uasset(p)), "sha256": sha256(disk_uasset(p))}
            for p in saved_paths
        ],
        "runtimeTested": False,
        "visualReviewedInGame": False,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    u.log("FIRE_TORNADO_R2_ASSETS_COMPLETE count=" + str(len(saved_paths)) + " receipt=" + str(RECEIPT_PATH))


if __name__ == "__main__":
    main()
