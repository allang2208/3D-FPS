"""Step 8B: Headless UE 5.8 import & SM6 shader authoring for M16A2 Dawn Verdict:
  1) Import 7 bespoke Blender VFX StaticMeshes (Non-Nanite, NoCollision) into
     /Game/Weapons/M16A2/DawnVerdict_20261214/VFX/Meshes/
  2) Import 2K Sacred Covenant Sigil & 1K Caustic Lattice Noise textures (NeverStream=False) into
     /Game/Weapons/M16A2/DawnVerdict_20261214/VFX/Textures/
  3) Author 7 bespoke SM6 Additive Unlit HLSL VFX materials (ACES-calibrated liquid gold & sanctuary emerald):
       - M_M16Dawn_WaveDome      (Expanding 3.5m Fresnel golden energy dome + scrolling cathedral Voronoi lattice)
       - M_M16Dawn_WaveSigil     (Counter-rotating 2K Covenant mandala + travelling shockwave crest + ember dissolve)
       - M_M16Dawn_WaveShockRing (High-velocity razor shockwave front + streaky radial plasma wake)
       - M_M16Dawn_WaveCurtain   (Fluted 3.5m perimeter ascending cathedral sun-shaft veil)
       - M_M16Dawn_WaveCore      (3D ignition sunburst core + crossed cathedral light lances)
       - M_M16Dawn_HealHalo      (Ascending warm gold-emerald sanctuary healing halo on healed allies)
       - M_M16Dawn_VentRadiance  (Dazzling volumetric golden vent plumes on handguard & magwell gills when Ready!)
  4) Import 5 mastered 48kHz/24-bit WAV assets + ATT_M16Dawn_Wave_3D attenuation into
     /Game/Weapons/M16A2/DawnVerdict_20261214/Audio/
  5) Upgrade M_M16Dawn_Emissive & M_M16Dawn_Crystal with DawnReadyGlow + DawnCooldownDim + DawnSurge + AdsDim
     so cooling vents blaze dazzling radiant gold when Ready (5 stacks, off CD) and visibly dim during 10s CD!
"""
from __future__ import annotations

import hashlib
import json
import os
import traceback
from pathlib import Path

import unreal as u

A = u.AssetToolsHelpers.get_asset_tools()
E = u.EditorAssetLibrary
L = u.MaterialEditingLibrary

DV_GAME = "/Game/Weapons/M16A2/DawnVerdict_20261214"
VFX_GAME = f"{DV_GAME}/VFX"
VFX_MESH_GAME = f"{VFX_GAME}/Meshes"
VFX_TEX_GAME = f"{VFX_GAME}/Textures"
VFX_MAT_GAME = f"{VFX_GAME}/Materials"
AUDIO_GAME = f"{DV_GAME}/Audio"
MAT_GAME = f"{DV_GAME}/Materials"

SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M16DawnVerdict_20261214")
VFX_MESH_SRC = SRC_ROOT / "VFX" / "Meshes"
VFX_TEX_SRC = SRC_ROOT / "VFX" / "Textures"
AUDIO_SRC = SRC_ROOT / "Audio" / "Masters"
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\M16DawnVerdict_20261214")
PROD_DIR.mkdir(parents=True, exist_ok=True)

REV_TAG = "m16_dawn_wave_vfx_20261214_v1"


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def persist(obj):
    E.save_loaded_asset(obj, False)


def wire(src, sout, dst, din):
    if not L.connect_material_expressions(src, sout, dst, din):
        raise RuntimeError(f"Wire failed {src.get_name()}.{sout} -> {dst.get_name()}.{din}")


def wire_any(src, sout, dst, candidates):
    for nm in candidates:
        if L.connect_material_expressions(src, sout, dst, nm):
            return
    raise RuntimeError(f"Wire failed {src.get_name()}.{sout} -> {dst.get_name()}.{candidates}")


def get_or_create_mat(dest: str, name: str) -> u.Material:
    pkg = f"{dest}/{name}"
    if E.does_asset_exist(pkg):
        mat = u.load_asset(pkg)
        L.delete_all_material_expressions(mat)
    else:
        mat = A.create_asset(name, dest, u.Material, u.MaterialFactoryNew())
    return mat


def make_scalar(mat, name: str, default: float, x: int, y: int):
    node = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, x, y)
    node.set_editor_property("parameter_name", name)
    node.set_editor_property("default_value", float(default))
    return node


def make_eye_inv(mat, x: int, y: int, lo: float = 0.42, hi: float = 1.60):
    eye = L.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, x - 180, y)
    clp = L.create_material_expression(mat, u.MaterialExpressionClamp, x, y)
    clp.set_editor_property("min_default", float(lo))
    clp.set_editor_property("max_default", float(hi))
    wire(eye, "", clp, "")
    return clp


def make_tex_obj(mat, tex_asset, x: int, y: int, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR):
    node = L.create_material_expression(mat, u.MaterialExpressionTextureObject, x, y)
    node.set_editor_property("texture", tex_asset)
    node.set_editor_property("sampler_type", sampler_type)
    return node


def make_custom_node(mat, desc: str, code: str, input_names: list[str], extra_outputs: list[tuple[str, object]], x: int = -360, y: int = 0):
    c = L.create_material_expression(mat, u.MaterialExpressionCustom, x, y)
    c.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c.set_editor_property("description", desc)
    c.set_editor_property("code", code)
    c_in = []
    for nm in input_names:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        c_in.append(ci)
    c.set_editor_property("inputs", c_in)
    if extra_outputs:
        c_out = []
        for onm, otype in extra_outputs:
            co = u.CustomOutput()
            co.set_editor_property("output_name", onm)
            co.set_editor_property("output_type", otype)
            c_out.append(co)
        c.set_editor_property("additional_outputs", c_out)
    return c


# ─────────────────────────────────────────────────────────────────────────────
# 1. Import VFX Textures (NeverStream=False, TC_DEFAULT linear masks)
# ─────────────────────────────────────────────────────────────────────────────
def import_vfx_texture(src: Path, name: str, max_size: int = 2048):
    pkg = f"{VFX_TEX_GAME}/{name}"
    task = u.AssetImportTask()
    task.filename = str(src)
    task.destination_path = VFX_TEX_GAME
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    A.import_asset_tasks([task])
    tx = u.load_asset(pkg)
    if not tx:
        raise RuntimeError(f"Failed to import VFX texture {pkg}")
    tx.set_editor_property("never_stream", False)
    tx.set_editor_property("srgb", False)
    tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
    tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_EFFECTS)
    tx.set_editor_property("max_texture_size", max_size)
    if "Sigil" in name:
        tx.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
        tx.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
    else:
        tx.set_editor_property("address_x", u.TextureAddress.TA_WRAP)
        tx.set_editor_property("address_y", u.TextureAddress.TA_WRAP)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
    persist(tx)
    u.log(f"IMPORTED_VFX_TEX: {pkg} (MaxSize={max_size})")
    return tx


# ─────────────────────────────────────────────────────────────────────────────
# 2. Import 7 Bespoke VFX StaticMeshes (Non-Nanite, NoCollision)
# ─────────────────────────────────────────────────────────────────────────────
def import_vfx_static_mesh(src: Path, name: str):
    pkg = f"{VFX_MESH_GAME}/{name}"
    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sm_opts = opts.static_mesh_import_data
    sm_opts.combine_meshes = True
    sm_opts.auto_generate_collision = False
    sm_opts.generate_lightmap_u_vs = False
    sm_opts.build_nanite = False
    sm_opts.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sm_opts.import_uniform_scale = 1.0

    task = u.AssetImportTask()
    task.filename = str(src)
    task.destination_path = VFX_MESH_GAME
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opts
    A.import_asset_tasks([task])

    sm = u.load_asset(pkg)
    if not sm:
        raise RuntimeError(f"Failed to import VFX StaticMesh {pkg}")

    # Enforce Non-Nanite & NoCollision on the StaticMesh asset
    try:
        ns = sm.get_editor_property("nanite_settings")
        ns.enabled = False
        sm.set_editor_property("nanite_settings", ns)
    except Exception:
        pass
    try:
        bs = sm.get_editor_property("body_setup")
        if bs:
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)
            agg = bs.get_editor_property("agg_geom")
            if agg:
                for field in ("sphere_elems", "box_elems", "sphyl_elems", "convex_elems"):
                    try:
                        agg.set_editor_property(field, [])
                    except Exception:
                        pass
    except Exception:
        pass
    sm.set_editor_property("allow_cpu_access", False)
    persist(sm)
    u.log(f"IMPORTED_VFX_SM: {pkg}")
    return sm


# ─────────────────────────────────────────────────────────────────────────────
# 3. Author 7 Bespoke SM6 AAA Additive Unlit VFX Materials
# ─────────────────────────────────────────────────────────────────────────────
def configure_additive_unlit(mat: u.Material):
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_nanite", False)
    mat.set_editor_property("used_with_static_lighting", False)
    mat.set_editor_property("cast_ray_traced_shadows", False)


def build_wave_dome_mat(tex_noise):
    """Layer 2: Ethereal Translucent 3.5m Fresnel Golden Sacred Energy Dome (85% see-through interior, silky liquid-gold rim!)."""
    hlsl = """
    float3 vWS = normalize(Cam - P);
    float3 nWS = normalize(NrmWS);
    float ndv = abs(dot(nWS, vWS));
    // Ultra-refined Fresnel so interior stays crystal-clear in combat while outer silhouette gleams liquid gold!
    float fresnelRim  = pow(1.0 - ndv, 3.35);
    float fresnelMid  = pow(1.0 - ndv, 2.05);

    // UE flips Blender V: 1.0 - UV0.y gives true elevation [0=ground contact .. 1=zenith]!
    float elev = 1.0 - saturate(UV0.y);
    float baseRing = exp(-pow((elev - 0.075) / 0.055, 2.0));
    float lowerFade = smoothstep(0.00, 0.045, elev);
    float zenithFade = 1.0 - smoothstep(0.46, 0.92, elev);

    // Silky rising sacred energy streaks + subtle cathedral refraction filigree ONLY along the grazing Fresnel rim!
    float2 uvA = float2(UV0.x * 3.0 + Time * 0.14, elev * 1.8 - Time * 0.55);
    float2 uvB = float2(UV0.x * 5.0 - Time * 0.10, elev * 2.4 - Time * 0.36);
    float3 nA = Texture2DSample(TexNoise, TexNoiseSampler, uvA).rgb;
    float3 nB = Texture2DSample(TexNoise, TexNoiseSampler, uvB).rgb;

    float silkyFlow = saturate(nA.g * 0.65 + nB.g * 0.45);
    float fineCaustic = pow(saturate(nA.r * 0.55 + nB.r * 0.55), 2.8) * fresnelRim;
    float fbm = saturate(nA.b * 0.55 + nB.b * 0.45);

    // Sweeping golden purification crest travelling upward from ground to dome crown
    float sweepPos = lerp(0.05, 0.85, saturate(WaveProgress * 1.15));
    float sweepBand = exp(-pow((elev - sweepPos) / 0.085, 2.0)) * (1.0 - smoothstep(0.62, 1.0, WaveProgress));

    // Organic ember burn-out dissolve on the tail (Dissolve 0 -> 1)
    float burnMask = smoothstep(Dissolve - 0.14, Dissolve + 0.08, fbm * 0.78 + (1.0 - elev) * 0.22);
    float burnEdge = smoothstep(Dissolve - 0.16, Dissolve - 0.02, fbm * 0.78 + (1.0 - elev) * 0.22) * (1.0 - burnMask);

    float3 deepAmber = float3(0.84, 0.22, 0.006);
    float3 solarGold = float3(1.00, 0.55, 0.042);
    float3 dawnCore  = float3(1.00, 0.88, 0.44);

    float energy = (fresnelRim * 1.05 + baseRing * 0.85 + sweepBand * 0.90 + fresnelMid * silkyFlow * 0.34 + fineCaustic * 0.65);
    energy *= lowerFade * lerp(0.14, 1.0, zenithFade) * burnMask;

    float hot = saturate(baseRing * 0.70 + sweepBand * 0.80 + pow(fresnelRim, 2.0) * 0.55);
    float3 col = lerp(deepAmber, solarGold, saturate(energy * 0.95));
    col = lerp(col, dawnCore, pow(hot, 1.9));
    col += solarGold * burnEdge * 1.35 * lowerFade * fresnelMid;

    float alpha = saturate(energy * 0.74 + burnEdge * 0.45) * saturate(Fade);
    return col * alpha * 1.65 * EyeInv;
    """
    mat = get_or_create_mat(VFX_MAT_GAME, "M_M16Dawn_WaveDome")
    configure_additive_unlit(mat)
    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -940, -200)
    wpos = L.create_material_expression(mat, u.MaterialExpressionWorldPosition, -940, -120)
    cam = L.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -940, -40)
    nrm = L.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -940, 40)
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -940, 120)
    p_prog = make_scalar(mat, "WaveProgress", 0.45, -940, 200)
    p_fade = make_scalar(mat, "Fade", 1.0, -940, 280)
    p_diss = make_scalar(mat, "Dissolve", 0.0, -940, 360)
    t_noi = make_tex_obj(mat, tex_noise, -940, 440)
    eye = make_eye_inv(mat, -760, 560)

    c = make_custom_node(
        mat, "M16Dawn_WaveDome_HLSL", hlsl,
        ["UV0", "P", "Cam", "NrmWS", "Time", "WaveProgress", "Fade", "Dissolve", "TexNoise", "EyeInv"],
        [],
    )
    for nm, nd in (("UV0", uv0), ("P", wpos), ("Cam", cam), ("NrmWS", nrm), ("Time", t_node),
                   ("WaveProgress", p_prog), ("Fade", p_fade), ("Dissolve", p_diss), ("TexNoise", t_noi), ("EyeInv", eye)):
        wire(nd, "", c, nm)
    L.connect_material_property(c, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.recompile_material(mat)
    persist(mat)
    u.log("BUILT_VFX_MAT: M_M16Dawn_WaveDome")
    return mat


def build_wave_sigil_mat(tex_sigil, tex_noise):
    """Layer 3: Counter-Rotating 2K Sacred Covenant Mandala + Travelling Golden Shockwave Ring + Ember Burn."""
    hlsl = """
    float2 p = UV0 - float2(0.5, 0.5);
    float rad = length(p) * 2.0; // 0 at center, 1.0 at exact R=3.5m disc edge!
    float discMask = 1.0 - smoothstep(0.955, 1.00, rad);

    // Dual counter-rotation: outer astrolabe ring (>0.55) spins CW; inner octagonal star (<=0.55) spins CCW!
    float angOut =  Time * 0.24;
    float angIn  = -Time * 0.38;
    float co = cos(angOut), so = sin(angOut);
    float ci = cos(angIn),  si = sin(angIn);
    float2 uvOut = float2(p.x * co - p.y * so, p.x * so + p.y * co) + float2(0.5, 0.5);
    float2 uvIn  = float2(p.x * ci - p.y * si, p.x * si + p.y * ci) + float2(0.5, 0.5);

    float4 sOut = Texture2DSample(TexSigil, TexSigilSampler, clamp(uvOut, 0.001, 0.999));
    float4 sIn  = Texture2DSample(TexSigil, TexSigilSampler, clamp(uvIn,  0.001, 0.999));
    float splitMask = smoothstep(0.51, 0.57, rad);

    float sigilLine = lerp(sIn.r, sOut.r, splitMask);
    float sunburst  = lerp(sIn.g, sOut.g, splitMask);
    float burnNoise = lerp(sIn.b, sOut.b, 0.5);

    // Travelling golden purification shock-front crest sweeping 0.08 -> 0.96
    float frontR = lerp(0.08, 0.96, saturate(ShockProgress));
    float frontMask = smoothstep(frontR + 0.06, frontR - 0.14, rad); // Reveals sigil cleanly behind the shock front!
    float shockCrest = exp(-pow((rad - frontR) / 0.055, 2.0)) * (1.0 - smoothstep(0.75, 1.0, ShockProgress));

    // Crisp outer perimeter glow anchor so 3.5m gameplay radius is 100% readable
    float edgeLock = exp(-pow((rad - 0.928) / 0.032, 2.0)) * smoothstep(0.55, 0.92, ShockProgress);

    // Scrolling golden caustic shimmer across lines
    float3 noi = Texture2DSample(TexNoise, TexNoiseSampler, UV0 * 2.2 + float2(Time * 0.18, -Time * 0.15)).rgb;
    float shimmer = 0.85 + 0.35 * noi.r;

    // Organic ember-burn dissolve tail
    float dVal = burnNoise * 0.72 + noi.b * 0.28;
    float alive = smoothstep(Dissolve - 0.12, Dissolve + 0.06, dVal);
    float ember = smoothstep(Dissolve - 0.16, Dissolve - 0.02, dVal) * (1.0 - alive);

    float3 deepAmber = float3(0.78, 0.20, 0.005);
    float3 richGold  = float3(1.00, 0.54, 0.045);
    float3 champCore = float3(1.00, 0.90, 0.52);

    float lineBoost = sigilLine * (1.25 + shockCrest * 1.40) * shimmer;
    float fillGlow  = sunburst * 0.52 + edgeLock * 0.95 + shockCrest * 1.35;

    float3 col = deepAmber * fillGlow + lerp(richGold, champCore, pow(saturate(sigilLine * 0.85 + shockCrest * 0.75), 1.6)) * lineBoost;
    col += champCore * shockCrest * 0.85;
    col += float3(1.0, 0.48, 0.04) * ember * 2.2 * (sigilLine + 0.35);

    return col * frontMask * alive * discMask * saturate(Fade) * 2.05 * EyeInv;
    """
    mat = get_or_create_mat(VFX_MAT_GAME, "M_M16Dawn_WaveSigil")
    configure_additive_unlit(mat)
    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -940, -180)
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -940, -80)
    p_shock = make_scalar(mat, "ShockProgress", 0.88, -940, 20)
    p_fade = make_scalar(mat, "Fade", 1.0, -940, 100)
    p_diss = make_scalar(mat, "Dissolve", 0.0, -940, 180)
    t_sig = make_tex_obj(mat, tex_sigil, -940, 280)
    t_noi = make_tex_obj(mat, tex_noise, -940, 400)
    eye = make_eye_inv(mat, -760, 520)

    c = make_custom_node(
        mat, "M16Dawn_WaveSigil_HLSL", hlsl,
        ["UV0", "Time", "ShockProgress", "Fade", "Dissolve", "TexSigil", "TexNoise", "EyeInv"],
        [],
    )
    for nm, nd in (("UV0", uv0), ("Time", t_node), ("ShockProgress", p_shock), ("Fade", p_fade),
                   ("Dissolve", p_diss), ("TexSigil", t_sig), ("TexNoise", t_noi), ("EyeInv", eye)):
        wire(nd, "", c, nm)
    L.connect_material_property(c, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.recompile_material(mat)
    persist(mat)
    u.log("BUILT_VFX_MAT: M_M16Dawn_WaveSigil")
    return mat


def build_wave_shockring_mat(tex_noise):
    """Layer 4: High-Velocity Razor Golden Shockwave Blade + Streaky Plasma Wake."""
    hlsl = """
    // UE flips Blender V: 1.0 - UV0.y gives [0=inner wake tail .. 1=leading razor shock crest]!
    float v = 1.0 - saturate(UV0.y);
    float3 n1 = Texture2DSample(TexNoise, TexNoiseSampler, float2(UV0.x * 6.0 + Time * 0.25, v * 1.6 - Time * 1.85)).rgb;
    float3 n2 = Texture2DSample(TexNoise, TexNoiseSampler, float2(UV0.x * 10.0 - Time * 0.18, v * 2.4 - Time * 1.15)).rgb;

    float streaks = pow(saturate(n1.g * 0.65 + n2.r * 0.55), 1.35);
    float tailFade = smoothstep(0.00, 0.45, v) * (1.0 - smoothstep(0.95, 1.00, v));
    float razorCrest = exp(-pow((v - 0.87) / 0.075, 2.0));
    float wakeBody = pow(v, 1.55) * streaks * 0.92;

    float3 deepAmber = float3(0.85, 0.24, 0.006);
    float3 moltenGold = float3(1.00, 0.58, 0.06);
    float3 whiteGold  = float3(1.00, 0.92, 0.58);

    float intensity = (razorCrest * 1.55 + wakeBody * 0.95) * tailFade;
    float3 col = lerp(deepAmber, moltenGold, saturate(v * 0.95 + streaks * 0.25));
    col = lerp(col, whiteGold, pow(saturate(razorCrest), 1.4));

    return col * intensity * saturate(Fade) * 2.65 * EyeInv;
    """
    mat = get_or_create_mat(VFX_MAT_GAME, "M_M16Dawn_WaveShockRing")
    configure_additive_unlit(mat)
    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -940, -120)
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -940, -40)
    p_fade = make_scalar(mat, "Fade", 1.0, -940, 40)
    t_noi = make_tex_obj(mat, tex_noise, -940, 140)
    eye = make_eye_inv(mat, -760, 260)

    c = make_custom_node(
        mat, "M16Dawn_WaveShockRing_HLSL", hlsl,
        ["UV0", "Time", "Fade", "TexNoise", "EyeInv"],
        [],
    )
    for nm, nd in (("UV0", uv0), ("Time", t_node), ("Fade", p_fade), ("TexNoise", t_noi), ("EyeInv", eye)):
        wire(nd, "", c, nm)
    L.connect_material_property(c, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.recompile_material(mat)
    persist(mat)
    u.log("BUILT_VFX_MAT: M_M16Dawn_WaveShockRing")
    return mat


def build_wave_curtain_mat(tex_noise):
    """Layer 5: Feathery Ascending 8-Pillar Cathedral Sun-Shaft Light Curtain Veil (ZERO hard top edge!)."""
    hlsl = """
    float3 vWS = normalize(Cam - P);
    float3 nWS = normalize(NrmWS);
    float ndv = abs(dot(nWS, vWS));
    // Smooth grazing fade so cylinder edges dissolve invisibly into pure vertical sunbeams!
    float edgeSoft = smoothstep(0.08, 0.45, ndv);

    // UE flips Blender V: 1.0 - UV0.y gives true height [0=ground sigil ring .. 1=top soft feather]!
    float v = 1.0 - saturate(UV0.y);
    float baseContact = smoothstep(0.00, 0.06, v);
    // Silky feather fade to 0 well before top edge (v=0.84) -> ZERO hard straight cylinder rim!
    float topFade = pow(1.0 - smoothstep(0.06, 0.84, v), 2.45);
    float groundBand = exp(-pow((v - 0.04) / 0.042, 2.0));

    // 8 harmonic cathedral sun-pillar shafts + upward streaming wispy golden ribbons (NO Voronoi cells!)
    float pillars = pow(0.5 + 0.5 * cos(UV0.x * 6.2831853 * 8.0), 4.0);
    float3 n1 = Texture2DSample(TexNoise, TexNoiseSampler, float2(UV0.x * 4.0, v * 0.90 - Time * 0.85)).rgb;
    float3 n2 = Texture2DSample(TexNoise, TexNoiseSampler, float2(UV0.x * 8.0 + 0.31, v * 1.45 - Time * 0.55)).rgb;

    float ribbons = pow(saturate(n1.g * 0.68 + n2.g * 0.48), 1.45);
    float dustMotes = pow(saturate(n1.g * n2.b * 1.9), 4.5);

    float burn = smoothstep(Dissolve - 0.14, Dissolve + 0.10, n2.b * 0.72 + (1.0 - v) * 0.28);

    float3 warmAmber  = float3(0.86, 0.28, 0.012);
    float3 sacredGold = float3(1.00, 0.62, 0.085);
    float3 champMist  = float3(1.00, 0.91, 0.52);

    float shaftMask = (ribbons * (0.28 + 1.15 * pillars) + groundBand * 0.75 + dustMotes * 1.40) * baseContact * topFade;
    float3 col = lerp(warmAmber, sacredGold, saturate(ribbons * 0.85 + pillars * 0.50));
    col = lerp(col, champMist, saturate(groundBand * 0.55 + dustMotes * 0.95));

    return col * shaftMask * edgeSoft * burn * saturate(Fade) * 1.45 * EyeInv;
    """
    mat = get_or_create_mat(VFX_MAT_GAME, "M_M16Dawn_WaveCurtain")
    configure_additive_unlit(mat)
    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -940, -180)
    wpos = L.create_material_expression(mat, u.MaterialExpressionWorldPosition, -940, -100)
    cam = L.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -940, -20)
    nrm = L.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -940, 60)
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -940, 140)
    p_fade = make_scalar(mat, "Fade", 1.0, -940, 220)
    p_diss = make_scalar(mat, "Dissolve", 0.0, -940, 300)
    t_noi = make_tex_obj(mat, tex_noise, -940, 400)
    eye = make_eye_inv(mat, -760, 520)

    c = make_custom_node(
        mat, "M16Dawn_WaveCurtain_HLSL", hlsl,
        ["UV0", "P", "Cam", "NrmWS", "Time", "Fade", "Dissolve", "TexNoise", "EyeInv"],
        [],
    )
    for nm, nd in (("UV0", uv0), ("P", wpos), ("Cam", cam), ("NrmWS", nrm), ("Time", t_node),
                   ("Fade", p_fade), ("Dissolve", p_diss), ("TexNoise", t_noi), ("EyeInv", eye)):
        wire(nd, "", c, nm)
    L.connect_material_property(c, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.recompile_material(mat)
    persist(mat)
    u.log("BUILT_VFX_MAT: M_M16Dawn_WaveCurtain")
    return mat


def build_wave_core_mat(tex_noise):
    """Layer 1: Silky Volumetric Cathedral Sunburst Cross + Gaussian Solar Ignition Flash (ZERO polygon edges!)."""
    hlsl = """
    float2 p = (UV0 - float2(0.5, 0.5)) * 2.0; // [-1..1]x[-1..1]
    float r = length(p);
    // Tight circular fade guarantees ZERO quad corner/edge ever clips visibly!
    float boundFade = pow(1.0 - smoothstep(0.42, 0.88, r), 1.6);

    float coreFlash = exp(-pow(r / 0.14, 2.0));
    float corona    = exp(-pow(r / 0.36, 2.0)) * 0.58;

    float crossV = exp(-abs(p.x) * 18.0) * exp(-pow(abs(p.y) / 0.54, 2.0));
    float crossH = exp(-abs(p.y) * 20.0) * exp(-pow(abs(p.x) / 0.54, 2.0));
    float2 pd = float2(p.x + p.y, p.x - p.y) * 0.7071;
    float crossD = (exp(-abs(pd.x) * 24.0) + exp(-abs(pd.y) * 24.0)) * exp(-pow(r / 0.42, 2.0)) * 0.42;

    // Subtle organic energy flutter
    float3 noi = Texture2DSample(TexNoise, TexNoiseSampler, UV0 * 2.0 + float2(Time * 0.6, -Time * 1.2)).rgb;
    float shimmer = 0.86 + 0.28 * noi.g;

    float3 deepAmber = float3(0.95, 0.34, 0.012);
    float3 moltenGold = float3(1.00, 0.60, 0.065);
    float3 solarWhite = float3(1.00, 0.93, 0.60);

    float rays = (crossV * 1.35 + crossH * 1.15 + crossD) * shimmer;
    float intensity = (coreFlash * 1.85 + corona + rays) * boundFade;
    float3 col = lerp(deepAmber, moltenGold, saturate(corona + rays * 0.85));
    col = lerp(col, solarWhite, saturate(coreFlash * 0.92 + pow(saturate(crossV + crossH), 2.2) * 0.55));
    return col * intensity * saturate(Fade) * 2.85 * EyeInv;
    """
    mat = get_or_create_mat(VFX_MAT_GAME, "M_M16Dawn_WaveCore")
    configure_additive_unlit(mat)
    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -940, -120)
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -940, -40)
    p_fade = make_scalar(mat, "Fade", 1.0, -940, 40)
    t_noi = make_tex_obj(mat, tex_noise, -940, 140)
    eye = make_eye_inv(mat, -760, 260)

    c = make_custom_node(
        mat, "M16Dawn_WaveCore_HLSL", hlsl,
        ["UV0", "Time", "Fade", "TexNoise", "EyeInv"],
        [],
    )
    for nm, nd in (("UV0", uv0), ("Time", t_node), ("Fade", p_fade), ("TexNoise", t_noi), ("EyeInv", eye)):
        wire(nd, "", c, nm)
    L.connect_material_property(c, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.recompile_material(mat)
    persist(mat)
    u.log("BUILT_VFX_MAT: M_M16Dawn_WaveCore")
    return mat


def build_heal_halo_mat(tex_noise):
    """Layer 6: Ethereal Airy Emerald-Gold Ascending Sanctuary Healing Ring + Silky Wisps (ZERO opaque barrel!)."""
    hlsl = """
    // UE flips Blender V: 1.0 - UV0.y gives true bottom-to-top height [0=feet .. 1=head]!
    float v = 1.0 - saturate(UV0.y);
    float3 vWS = normalize(Cam - P);
    float3 nWS = normalize(NrmWS);
    float edgeSoft = smoothstep(0.10, 0.55, abs(dot(nWS, vWS)));

    // Feather invisibly at both bottom and top so it NEVER reads as a solid barrel!
    float vertEnv = smoothstep(0.00, 0.08, v) * pow(1.0 - smoothstep(0.28, 0.90, v), 1.85);

    float3 n1 = Texture2DSample(TexNoise, TexNoiseSampler, float2(UV0.x * 3.0 + Time * 0.28, v * 1.1 - Time * 1.45)).rgb;
    float3 n2 = Texture2DSample(TexNoise, TexNoiseSampler, float2(UV0.x * 5.0 - Time * 0.22, v * 1.7 - Time * 0.95)).rgb;

    // Crisp sleek ascending sanctuary heal ring + 6 delicate rising emerald-gold light strands (NO Voronoi net!)
    float ringPos  = lerp(0.08, 0.78, saturate(HealProgress));
    float ringBand = exp(-pow((v - ringPos) / 0.042, 2.0));
    float baseRing = exp(-pow((v - 0.06) / 0.032, 2.0)) * 0.70;
    float strands  = pow(0.5 + 0.5 * cos(UV0.x * 6.2831853 * 6.0 + v * 3.5), 4.0) * pow(saturate(n1.g * 0.7 + n2.g * 0.45), 1.6);
    float sparkles = pow(saturate(n1.g * n2.b * 2.2), 5.2);

    // Rich ACES-safe Sanctuary Emerald + Warm Champagne Gold (never chalky white!)
    float3 sanctuaryEmerald = float3(0.08, 0.92, 0.36);
    float3 warmDawnGold     = float3(1.00, 0.68, 0.10);
    float3 softMintCore     = float3(0.55, 1.00, 0.68);

    float goldWave = 0.5 + 0.5 * sin(UV0.x * 6.2831853 * 2.0 + Time * 3.2);
    float3 col = lerp(sanctuaryEmerald, warmDawnGold, saturate(0.22 + 0.38 * goldWave));
    col = lerp(col, softMintCore, saturate(ringBand * 0.45 + sparkles * 0.95));

    float energy = (ringBand * 1.35 + baseRing + strands * 0.85 + sparkles * 1.80) * vertEnv * edgeSoft;
    return col * energy * saturate(Fade) * 1.85 * EyeInv;
    """
    mat = get_or_create_mat(VFX_MAT_GAME, "M_M16Dawn_HealHalo")
    configure_additive_unlit(mat)
    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -940, -200)
    wpos = L.create_material_expression(mat, u.MaterialExpressionWorldPosition, -940, -120)
    cam = L.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -940, -40)
    nrm = L.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -940, 40)
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -940, 120)
    p_prog = make_scalar(mat, "HealProgress", 0.45, -940, 200)
    p_fade = make_scalar(mat, "Fade", 1.0, -940, 280)
    t_noi = make_tex_obj(mat, tex_noise, -940, 380)
    eye = make_eye_inv(mat, -760, 500)

    c = make_custom_node(
        mat, "M16Dawn_HealHalo_HLSL", hlsl,
        ["UV0", "P", "Cam", "NrmWS", "Time", "HealProgress", "Fade", "TexNoise", "EyeInv"],
        [],
    )
    for nm, nd in (("UV0", uv0), ("P", wpos), ("Cam", cam), ("NrmWS", nrm), ("Time", t_node),
                   ("HealProgress", p_prog), ("Fade", p_fade), ("TexNoise", t_noi), ("EyeInv", eye)):
        wire(nd, "", c, nm)
    L.connect_material_property(c, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.recompile_material(mat)
    persist(mat)
    u.log("BUILT_VFX_MAT: M_M16Dawn_HealHalo")
    return mat


def build_vent_radiance_mat(tex_noise):
    """Weapon Cooling-Vent Silky Conformal Volumetric Golden Glow Halo (pure radial Gaussian bloom, ZERO card edges!)."""
    hlsl = """
    float3 vWS = normalize(Cam - P);
    float3 nWS = normalize(NrmWS);
    // Smooth grazing fade ensures edge-on glow shells dissolve invisibly in 1P hip & 1P ADS (ZERO razor fin lines!)
    float viewSoft = pow(smoothstep(0.08, 0.62, abs(dot(nWS, vWS))), 1.25);

    // Radial elliptical Gaussian glow centered on (0.5, 0.5) -> silky glowing halo pouring directly out of each vent!
    float2 d = (UV0 - float2(0.5, 0.5)) * 2.0;
    float r2 = dot(d, d);
    float edgeKill = 1.0 - smoothstep(0.45, 0.96, sqrt(r2));
    float coreBloom = exp(-r2 * 4.2);
    float softAura  = exp(-r2 * 1.9) * 0.58;

    float3 n1 = Texture2DSample(TexNoise, TexNoiseSampler, float2(UV0.x * 2.0 - Time * 0.55, UV0.y * 2.0 - Time * 0.85)).rgb;
    float shimmer = 0.84 + 0.32 * n1.g;
    float spark   = pow(saturate(n1.r * n1.b * 2.2), 3.4) * softAura;
    float pulse   = 0.90 + 0.14 * sin(Time * 5.8 + UV0.x * 6.0);

    float ready = saturate(ReadyIntensity);
    float ads   = clamp(AdsDim, 0.08, 1.0);

    // ACES-safe blazing liquid solar gold (rich warm golden bloom, ZERO chalky white washout!)
    float3 deepAmber  = float3(0.95, 0.30, 0.006);
    float3 solarGold  = float3(1.00, 0.56, 0.025);
    float3 hotGold    = float3(1.00, 0.78, 0.140);

    float3 col = lerp(deepAmber, solarGold, saturate(coreBloom * 0.90 + softAura * 0.50));
    col = lerp(col, hotGold, saturate(pow(coreBloom, 1.8) * 0.75 + spark * 1.1));

    float gain = (coreBloom * 1.15 + softAura * shimmer + spark * 1.6) * edgeKill * viewSoft * pulse;
    return col * gain * ready * ads * 2.65 * EyeInv;
    """
    mat = get_or_create_mat(VFX_MAT_GAME, "M_M16Dawn_VentRadiance")
    configure_additive_unlit(mat)
    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -940, -200)
    wpos = L.create_material_expression(mat, u.MaterialExpressionWorldPosition, -940, -120)
    cam = L.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -940, -40)
    nrm = L.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -940, 40)
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -940, 120)
    p_rdy = make_scalar(mat, "ReadyIntensity", 1.0, -940, 200)
    p_ads = make_scalar(mat, "AdsDim", 1.0, -940, 280)
    t_noi = make_tex_obj(mat, tex_noise, -940, 380)
    eye = make_eye_inv(mat, -760, 500)

    c = make_custom_node(
        mat, "M16Dawn_VentRadiance_HLSL", hlsl,
        ["UV0", "P", "Cam", "NrmWS", "Time", "ReadyIntensity", "AdsDim", "TexNoise", "EyeInv"],
        [],
    )
    for nm, nd in (("UV0", uv0), ("P", wpos), ("Cam", cam), ("NrmWS", nrm), ("Time", t_node),
                   ("ReadyIntensity", p_rdy), ("AdsDim", p_ads), ("TexNoise", t_noi), ("EyeInv", eye)):
        wire(nd, "", c, nm)
    L.connect_material_property(c, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.recompile_material(mat)
    persist(mat)
    u.log("BUILT_VFX_MAT: M_M16Dawn_VentRadiance")
    return mat


# ─────────────────────────────────────────────────────────────────────────────
# 4. Import 5 Mastered 48kHz/24-bit WAV Audio Assets + 3D SoundAttenuation
# ─────────────────────────────────────────────────────────────────────────────
def import_audio_assets():
    wav_names = [
        "SW_M16Dawn_PurificationWave",
        "SW_M16Dawn_PurificationWave_3D",
        "SW_M16Dawn_ReadyChime",
        "SW_M16Dawn_AllyHeal",
        "SW_M16Dawn_AllyHeal_3D",
    ]
    imported = {}
    for nm in wav_names:
        src = AUDIO_SRC / f"{nm}.wav"
        if not src.exists():
            raise FileNotFoundError(f"Missing audio master {src}")
        pkg = f"{AUDIO_GAME}/{nm}"
        task = u.AssetImportTask()
        task.filename = str(src)
        task.destination_path = AUDIO_GAME
        task.destination_name = nm
        task.automated = True
        task.replace_existing = True
        task.replace_existing_settings = True
        task.save = False
        A.import_asset_tasks([task])
        sw = u.load_asset(pkg)
        if not sw:
            raise RuntimeError(f"Failed to import SoundWave {pkg}")
        sw.set_editor_property("looping", False)
        persist(sw)
        imported[nm] = pkg
        u.log(f"IMPORTED_AUDIO: {pkg}")

    # Create spatial 3D SoundAttenuation for Purification Wave & Ally Heal
    att_pkg = f"{AUDIO_GAME}/ATT_M16Dawn_Wave_3D"
    if E.does_asset_exist(att_pkg):
        att = u.load_asset(att_pkg)
    else:
        att = A.create_asset("ATT_M16Dawn_Wave_3D", AUDIO_GAME, u.SoundAttenuation, u.SoundAttenuationFactory())
    st = att.get_editor_property("attenuation")
    st.set_editor_property("attenuate", True)
    st.set_editor_property("spatialize", True)
    st.set_editor_property("distance_algorithm", u.AttenuationDistanceModel.NATURAL_SOUND)
    st.set_editor_property("attenuation_shape", u.AttenuationShape.SPHERE)
    st.set_editor_property("attenuation_shape_extents", u.Vector(380.0, 0.0, 0.0))
    st.set_editor_property("falloff_distance", 2800.0)
    att.set_editor_property("attenuation", st)
    persist(att)
    u.log(f"BUILT_ATTENUATION: {att_pkg}")
    return imported


# ─────────────────────────────────────────────────────────────────────────────
# 5. Step 3: Upgrade M_M16Dawn_Emissive & M_M16Dawn_Crystal for Ready-Blaze vs Cooldown-Dim
#    Parameters (100% backward compatible default values = approved V2 baseline!):
#      - DawnReadyGlow   (default 0.35): 0.0 = 0 stacks, 0.40..0.75 = stacks 1..4, 1.0 = READY TO TRIGGER BLAZE!
#      - DawnCooldownDim (default 0.0):  1.0 = ON 10s COOLDOWN (visibly dim dormant bronze-amber!)
#      - DawnSurge       (default 0.0):  0..1 = firing / detonation surge flare
#      - AdsDim          (default 1.0):  0.42 in 1P ADS (anti-glare), 1.0 in hip/3P
# ─────────────────────────────────────────────────────────────────────────────
def upgrade_weapon_emissive_material():
    hlsl = """
    float3 vTS = normalize(ViewTS + float3(0.0, 0.0, 1e-4));
    float viewN = saturate(vTS.z);
    float sg    = saturate(DawnSurge);
    float rdy   = saturate(DawnReadyGlow);
    float cdDim = saturate(DawnCooldownDim);
    float ads   = clamp(AdsDim, 0.28, 1.0);

    // Ready-to-Trigger state (rdy > 0.85 && cdDim < 0.2): crisp high-energy solar flow down cooling conduits!
    float readyBlaze = smoothstep(0.72, 1.0, rdy) * (1.0 - cdDim);
    float freq = lerp(2.0, 7.2, readyBlaze) + sg * 4.5;
    float flow = lerp(0.92, 0.84, readyBlaze) + lerp(0.08, 0.24, readyBlaze)
               * sin(Time * freq - UV0.x * lerp(4.5, 8.5, readyBlaze) + sin(UV0.y * 6.0) * 0.4);
    float coreRidge = pow(viewN, lerp(2.45, 1.65, readyBlaze));
    float bodyBand  = pow(viewN, lerp(1.25, 0.90, readyBlaze));

    // ACES-calibrated states:
    //   1) Cooldown Dimmed (cdDim=1): muted dark bronze with tiny dormant ember (0.14x gain)
    //   2) Baseline / Charging (0..4 stacks): rich liquid amber-gold (0.85..1.75x gain)
    //   3) Ready to Trigger (5 stacks, off CD): DAZZLING radiant molten gold + luminous champagne core (3.6x gain!)
    float3 dormantBronze = float3(0.032, 0.012, 0.003);
    float3 darkBronze    = float3(0.055, 0.012, 0.001);
    float3 liquidAmber   = float3(0.74,  0.23,  0.004);
    float3 moltenGold    = float3(1.00,  0.52,  0.022);
    float3 blazingGold   = float3(1.00,  0.60,  0.035);

    float3 baseCol = lerp(lerp(darkBronze, liquidAmber, bodyBand), dormantBronze, cdDim * 0.85);

    float3 activeEmit = lerp(lerp(darkBronze, liquidAmber, bodyBand), moltenGold, saturate(coreRidge * 0.85 + rdy * 0.30 + sg * 0.20));
    activeEmit = lerp(activeEmit, blazingGold, saturate(readyBlaze * (0.55 + 0.45 * coreRidge)));
    float3 coolEmit = lerp(dormantBronze, liquidAmber * 0.20, bodyBand * 0.55);

    // Rich ACES-safe golden bloom (5.2x saturated solar gold on Ready -> blazing golden halo, NEVER pale cream!)
    float activeGain = lerp(0.85, 1.85, rdy) + readyBlaze * 3.85 + sg * 1.45;
    float coolGain   = 0.16 + sg * 0.22;

    float3 finalEmit = lerp(activeEmit * activeGain, coolEmit * coolGain, cdDim);
    Emissive = finalEmit * flow * ads * EyeInv;
    return baseCol;
    """
    mat = get_or_create_mat(MAT_GAME, "M_M16Dawn_Emissive")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_nanite", False)
    L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -940, -200)
    cam_vec = L.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, -1140, -100)
    cam_ts = L.create_material_expression(mat, u.MaterialExpressionTransform, -940, -100)
    cam_ts.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    cam_ts.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    wire(cam_vec, "", cam_ts, "")
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -940, 0)
    p_sg = make_scalar(mat, "DawnSurge", 0.0, -940, 80)
    p_rdy = make_scalar(mat, "DawnReadyGlow", 0.35, -940, 160)
    p_cd = make_scalar(mat, "DawnCooldownDim", 0.0, -940, 240)
    p_ads = make_scalar(mat, "AdsDim", 1.0, -940, 320)
    eye = make_eye_inv(mat, -760, 420, 0.45, 1.55)

    custom = make_custom_node(
        mat, "M16Dawn_MoltenGoldConduit_V3_StateDriven", hlsl,
        ["UV0", "ViewTS", "Time", "DawnSurge", "DawnReadyGlow", "DawnCooldownDim", "AdsDim", "EyeInv"],
        [("Emissive", u.CustomMaterialOutputType.CMOT_FLOAT3)],
        x=-420, y=20,
    )
    for nm, nd in (("UV0", uv0), ("ViewTS", cam_ts), ("Time", t_node), ("DawnSurge", p_sg),
                   ("DawnReadyGlow", p_rdy), ("DawnCooldownDim", p_cd), ("AdsDim", p_ads), ("EyeInv", eye)):
        wire(nd, "", custom, nm)

    c_met = L.create_material_expression(mat, u.MaterialExpressionConstant, -160, 100)
    c_met.set_editor_property("r", 0.94)
    c_rgh = L.create_material_expression(mat, u.MaterialExpressionConstant, -160, 160)
    c_rgh.set_editor_property("r", 0.14)

    L.connect_material_property(custom, "", u.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(c_met, "", u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(c_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    L.connect_material_property(custom, "Emissive", u.MaterialProperty.MP_EMISSIVE_COLOR)

    L.recompile_material(mat)
    E.set_metadata_tag(mat, "M16DawnRev", REV_TAG)
    persist(mat)
    u.log("UPGRADED_WEAPON_MAT: M_M16Dawn_Emissive (ReadyBlaze + CooldownDim + AdsDim)")
    return mat


def upgrade_weapon_crystal_material():
    frac_tex = u.load_asset(f"{DV_GAME}/Textures/T_M16Dawn_Crystal_Fracture")
    if not frac_tex:
        raise RuntimeError("Missing T_M16Dawn_Crystal_Fracture!")

    hlsl = """
    float3 vWS = normalize(Cam - P);
    float3 vTS = normalize(ViewTS + float3(0.0, 0.0, 1e-4));
    float viewN = saturate(vTS.z);

    float3 flatN = vWS;
    #if PIXELSHADER && !RAYHITGROUPSHADER
    {
        float3 dpdx = ddx(P);
        float3 dpdy = ddy(P);
        float3 cN = cross(dpdx, dpdy);
        if (dot(cN, cN) > 1e-12) flatN = normalize(cN);
    }
    #endif
    if (dot(flatN, vWS) < 0.0) flatN = -flatN;
    float crownFace = saturate(dot(flatN, vWS));
    float fresnel = pow(1.0 - crownFace, 2.4);

    float3 L0 = normalize(float3( 0.42, -0.38,  0.82));
    float3 L1 = normalize(float3(-0.58,  0.46,  0.67));
    float3 L2 = normalize(float3( 0.22,  0.84, -0.49));
    float3 H0 = normalize(L0 + vWS);
    float3 H1 = normalize(L1 + vWS);
    float3 H2 = normalize(L2 + vWS);

    float diffFacet = saturate(dot(flatN, L0) * 0.58 + dot(flatN, L1) * 0.34 + 0.20);
    float specFacet = pow(saturate(dot(flatN, H0)), 18.0) * 1.15
                    + pow(saturate(dot(flatN, H1)), 22.0) * 0.85
                    + pow(saturate(dot(flatN, H2)), 26.0) * 0.65;

    float2 par1 = -(vTS.xy / max(0.38, viewN)) * 0.065;
    float2 par2 = -(vTS.xy / max(0.38, viewN)) * 0.155;
    float3 s0 = Texture2DSample(FracTex, FracTexSampler, UV0 * 1.15).rgb;
    float3 s1 = Texture2DSample(FracTex, FracTexSampler, UV0 * 1.65 + par1 + float2(0.19, 0.31)).rgb;
    float3 s2 = Texture2DSample(FracTex, FracTexSampler, UV0 * 2.35 + par2 + float2(0.41, -0.23)).rgb;

    float depthCloud = saturate(s0.g * 0.42 + s1.g * 0.38 + s2.g * 0.20);
    float veins = pow(saturate(s1.b * 0.55 + s2.b * 0.85), 1.85);
    float sparkle = pow(saturate(s0.r * 0.65 + s2.r * 0.95), 2.6);

    float sg    = saturate(DawnSurge);
    float rdy   = saturate(DawnReadyGlow);
    float cdDim = saturate(DawnCooldownDim);
    float ads   = clamp(AdsDim, 0.35, 1.0);
    float readyBlaze = smoothstep(0.72, 1.0, rdy) * (1.0 - cdDim);

    float breath = lerp(0.90, 0.85, readyBlaze) + lerp(0.10, 0.20, readyBlaze) * sin(Time * (2.2 + readyBlaze * 4.2 + sg * 4.0) + s2.g * 6.0);

    float3 deepCognac   = float3(0.12, 0.022, 0.001);
    float3 richAmber    = float3(0.66, 0.19,  0.004);
    float3 honeyGold    = float3(0.96, 0.42,  0.015);
    float3 citrineGlint = float3(1.00, 0.72,  0.14);

    float facetGrad = saturate(diffFacet * 0.72 + depthCloud * 0.28);
    float centerStar = pow(saturate(crownFace * (0.68 + 0.35 * depthCloud)), 3.2);

    float3 surfCol = lerp(deepCognac, richAmber, facetGrad * lerp(0.85, 0.42, cdDim));

    float stateScale = lerp(lerp(0.72, 1.32, rdy) + readyBlaze * 1.05, 0.22, cdDim);
    float3 bodyGlow  = lerp(deepCognac, richAmber, facetGrad) * (0.28 + 0.55 * depthCloud) * lerp(0.55, 1.15, sg);
    float3 starHeart = lerp(honeyGold, citrineGlint, 0.45 + 0.35 * readyBlaze) * centerStar * lerp(0.95, 2.05, sg);
    float3 facetPop  = lerp(honeyGold, citrineGlint, 0.65) * saturate(specFacet * 0.72 + sparkle * 0.65) * 0.95;
    float3 veinGlow  = honeyGold * veins * lerp(0.32, 0.85, sg);
    float3 rimEdge   = richAmber * fresnel * 0.35;

    Emissive = (bodyGlow + starHeart + facetPop + veinGlow + rimEdge) * stateScale * breath * ads * EyeInv;
    RoughOut = lerp(0.02, 0.07, 1.0 - facetGrad);
    return surfCol;
    """
    mat = get_or_create_mat(MAT_GAME, "M_M16Dawn_Crystal")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_CLEAR_COAT)
    mat.set_editor_property("use_material_attributes", True)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_nanite", False)
    L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)

    attrs = L.create_material_expression(mat, u.MaterialExpressionMakeMaterialAttributes, 300, 0)
    if not L.connect_material_property(attrs, "", u.MaterialProperty.MP_MATERIAL_ATTRIBUTES):
        raise RuntimeError("Failed MP_MATERIAL_ATTRIBUTES on M_M16Dawn_Crystal")

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -980, -280)
    wpos = L.create_material_expression(mat, u.MaterialExpressionWorldPosition, -980, -200)
    cam = L.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -980, -120)
    cam_vec = L.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, -1180, -40)
    cam_ts = L.create_material_expression(mat, u.MaterialExpressionTransform, -980, -40)
    cam_ts.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    cam_ts.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    wire(cam_vec, "", cam_ts, "")
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -980, 40)
    p_sg = make_scalar(mat, "DawnSurge", 0.0, -980, 120)
    p_rdy = make_scalar(mat, "DawnReadyGlow", 0.35, -980, 200)
    p_cd = make_scalar(mat, "DawnCooldownDim", 0.0, -980, 280)
    p_ads = make_scalar(mat, "AdsDim", 1.0, -980, 360)
    t_frac = make_tex_obj(mat, frac_tex, -980, 440)
    eye = make_eye_inv(mat, -760, 560, 0.45, 1.55)

    custom = make_custom_node(
        mat, "M16Dawn_Crystal_V3_StateDriven", hlsl,
        ["UV0", "P", "Cam", "ViewTS", "Time", "DawnSurge", "DawnReadyGlow", "DawnCooldownDim", "AdsDim", "FracTex", "EyeInv"],
        [("Emissive", u.CustomMaterialOutputType.CMOT_FLOAT3), ("RoughOut", u.CustomMaterialOutputType.CMOT_FLOAT1)],
        x=-380, y=40,
    )
    for nm, nd in (("UV0", uv0), ("P", wpos), ("Cam", cam), ("ViewTS", cam_ts), ("Time", t_node),
                   ("DawnSurge", p_sg), ("DawnReadyGlow", p_rdy), ("DawnCooldownDim", p_cd), ("AdsDim", p_ads),
                   ("FracTex", t_frac), ("EyeInv", eye)):
        wire(nd, "", custom, nm)

    c_met = L.create_material_expression(mat, u.MaterialExpressionConstant, -80, 80)
    c_met.set_editor_property("r", 0.04)
    c_spec = L.create_material_expression(mat, u.MaterialExpressionConstant, -80, 140)
    c_spec.set_editor_property("r", 0.92)
    c_cc = L.create_material_expression(mat, u.MaterialExpressionConstant, -80, 200)
    c_cc.set_editor_property("r", 1.0)
    c_ccr = L.create_material_expression(mat, u.MaterialExpressionConstant, -80, 260)
    c_ccr.set_editor_property("r", 0.015)

    wire(custom, "", attrs, "BaseColor")
    wire(c_met, "", attrs, "Metallic")
    wire(c_spec, "", attrs, "Specular")
    wire(custom, "RoughOut", attrs, "Roughness")
    wire(custom, "Emissive", attrs, "EmissiveColor")
    wire_any(c_cc, "", attrs, ("ClearCoat", "CustomData0"))
    wire_any(c_ccr, "", attrs, ("ClearCoatRoughness", "CustomData1"))

    L.recompile_material(mat)
    E.set_metadata_tag(mat, "M16DawnRev", REV_TAG)
    persist(mat)
    u.log("UPGRADED_WEAPON_MAT: M_M16Dawn_Crystal (ReadyBlaze + CooldownDim + AdsDim)")
    return mat


def main():
    # 1. Import 2K Sigil & 1K Noise textures
    tex_sigil = import_vfx_texture(VFX_TEX_SRC / "T_M16Dawn_SacredSigil_2K.png", "T_M16Dawn_SacredSigil_2K", 2048)
    tex_noise = import_vfx_texture(VFX_TEX_SRC / "T_M16Dawn_WaveNoise_1K.png", "T_M16Dawn_WaveNoise_1K", 1024)

    # 2. Import all 7 bespoke VFX StaticMeshes
    mesh_names = [
        "SM_M16Dawn_WaveDome",
        "SM_M16Dawn_WaveSigil",
        "SM_M16Dawn_WaveShockRing",
        "SM_M16Dawn_WaveCurtain",
        "SM_M16Dawn_WaveCore",
        "SM_M16Dawn_HealHalo",
        "SM_M16Dawn_VentRadiance",
    ]
    meshes = {}
    for nm in mesh_names:
        meshes[nm] = import_vfx_static_mesh(VFX_MESH_SRC / f"{nm}.fbx", nm)

    # 3. Build all 7 bespoke SM6 VFX Materials and bind default material onto each StaticMesh!
    mat_map = {
        "SM_M16Dawn_WaveDome":      build_wave_dome_mat(tex_noise),
        "SM_M16Dawn_WaveSigil":     build_wave_sigil_mat(tex_sigil, tex_noise),
        "SM_M16Dawn_WaveShockRing": build_wave_shockring_mat(tex_noise),
        "SM_M16Dawn_WaveCurtain":   build_wave_curtain_mat(tex_noise),
        "SM_M16Dawn_WaveCore":      build_wave_core_mat(tex_noise),
        "SM_M16Dawn_HealHalo":      build_heal_halo_mat(tex_noise),
        "SM_M16Dawn_VentRadiance":  build_vent_radiance_mat(tex_noise),
    }
    for sm_name, mat in mat_map.items():
        sm = meshes[sm_name]
        sm.set_material(0, mat)
        persist(sm)

    # 4. Import 5 mastered WAV assets + 3D SoundAttenuation
    audio_map = import_audio_assets()

    # 5. Upgrade weapon M_M16Dawn_Emissive & M_M16Dawn_Crystal for Ready-Blaze vs Cooldown-Dim
    upgrade_weapon_emissive_material()
    upgrade_weapon_crystal_material()

    # Save receipt
    receipt = {
        "rev": REV_TAG,
        "vfx_meshes": [f"{VFX_MESH_GAME}/{k}" for k in mesh_names],
        "vfx_textures": [f"{VFX_TEX_GAME}/T_M16Dawn_SacredSigil_2K", f"{VFX_TEX_GAME}/T_M16Dawn_WaveNoise_1K"],
        "vfx_materials": [f"{VFX_MAT_GAME}/{m.get_name()}" for m in mat_map.values()],
        "audio": audio_map,
        "attenuation": f"{AUDIO_GAME}/ATT_M16Dawn_Wave_3D",
        "upgraded_weapon_materials": [f"{MAT_GAME}/M_M16Dawn_Emissive", f"{MAT_GAME}/M_M16Dawn_Crystal"],
    }
    (PROD_DIR / "wave_vfx_import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log("STEP8B_ALL_VFX_AUDIO_AND_WEAPON_MATS_COMPLETE")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        u.log_error(traceback.format_exc())
        raise
