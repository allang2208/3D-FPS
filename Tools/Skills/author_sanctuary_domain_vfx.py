"""Author all upgraded Sanctuary Domain (圣辉领域) VFX assets under /Game/Skills/SanctuaryDomain/.

Compatible with BOTH:
  - Live UE 5.8 editor via Tools/AssetPipeline/mcp_call_codex.ps1 -PythonScript
  - Headless UE 5.8 UnrealEditor-Cmd.exe -run=pythonscript

Assets authored (10 brand-new packages, ZERO edits to /Game/Skills/HolyLight/ or /Game/Skills/ThunderJudgment/):
  1. T_SanctuaryDomainArcaneV3     : 2048x2048 4-ch linear BC7 golden cathedral magic circle (ArcaneV3 standard, never_stream=True)
  2. M_Sanctuary_MagicCircleDecal  : UE 5.8 Substrate Deferred Decal (MD_DEFERRED_DECAL + SubstrateConvertToDecal.Coverage),
                                     ddx/ddy slope gate, +/-260 cm height fade, 3-layer counter-rotation, sequential reveal,
                                     travelling golden current, Cleanse/Judgment/Finale pulse wave, EyeAdaptationInverse, Base/CoreA/CoreB modes
  3. M_Sanctuary_FloatingHalo      : 3D holographic elevated outer golden rune halo ring (Translucent Unlit + DepthFade + NearCamFade + EyeAdaptationInverse)
  4. M_Sanctuary_LightCurtain      : Ascending cathedral sun-shaft perimeter veil (Additive Unlit + 16 vertical shafts + base anchor weld + DepthFade + NearCamFade + EyeAdaptationInverse)
  5. M_Sanctuary_Shockwave         : Crisp expanding golden holy shockwave crest + textured wake (Additive Unlit + DepthFade 32 cm + EyeAdaptationInverse)
  6. M_Sanctuary_FinaleBeam        : Core B Blazing Sanctuary soaring solar judgment sky-beam (Additive Unlit + spiral sun-streaks + soft top feather + DepthFade 48 cm + EyeAdaptationInverse)
  7. M_Sanctuary_ParticleMote      : Soft golden dust / ember / bokeh orb sprite (Additive Unlit + NiagaraSprites + DepthFade 14 cm + NearCamFade + EyeAdaptationInverse)
  8. M_Sanctuary_StarGlint         : Crisp 4-point celestial diamond star-sparkle sprite (Additive Unlit + NiagaraSprites + DepthFade 12 cm + NearCamFade + EyeAdaptationInverse)
  9. NS_Sanctuary_AmbientMotes     : 4-emitter analytic multi-layer floating particle system (InteriorRisingMotes + PerimeterSpiralEmbers + FloatingGoldBokeh + SacredStarGlints)
 10. NS_Sanctuary_PulseBurst       : 2-emitter one-shot radial wave & ascension star burst (Cleanse / JudgmentPulse / BlazingFinale)

Saves full SHA-256 receipt to:
  F:/FPSGAMEData/ArtProduction/SanctuaryDomain20261205/vfx_assets_receipt.json
"""
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
sys.path.insert(0, str(ROOT / "Tools/Skills"))

from build_fireball_assets import API, LIB, TOOLS, ref, emitters, setdata, put, assignments
from build_fireball_flames import trim, FLOAT, VEC2, VEC3, POSITION, COLOR
from build_fireball_flight import user_parameter, expression

DEST = "/Game/Skills/SanctuaryDomain"
REVISION = "SanctuaryDomainVFX_20261205"
SRC_ROOT = ROOT / "SourceAssets" / "SanctuaryDomainVFX_20261205"
HLSL_DIR = SRC_ROOT / "HLSL"
HLSL_DIR.mkdir(parents=True, exist_ok=True)
PNG_CIRCLE = SRC_ROOT / "T_SanctuaryDomainArcaneV3_2K.png"

RECEIPT_PATH = Path("F:/FPSGAMEData/ArtProduction/SanctuaryDomain20261205/vfx_assets_receipt.json")
RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)

NOISE_TEX_PATH = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Noise_01"
WISP_TEX_PATH = "/Game/Realistic_Starter_VFX_Pack_Vol2/Textures/T_Smoke_Wisp"
NIAGARA_TEMPLATE_ONCE = "/Game/NiagaraExamples/FX_Explosions/NS_Explosion_Small"
NIAGARA_TEMPLATE_LOOP = "/Game/NiagaraExamples/FX_Misc/NS_Fire"
NIAGARA_EMITTER = "/Game/NiagaraExamples/FX_Explosions/Emitters/NE_Core"
ENUM = "/Script/NiagaraEditor.NiagaraExt_StackInputData_Enum"

EAL = u.EditorAssetLibrary

# Distinct irrational low-discrepancy seeds per particle UniqueID
S1 = "frac((float(Particles.UniqueID)+.5)*.61803398875+.13)"
S2 = "frac((float(Particles.UniqueID)+.5)*.75487766623+.37)"
S3 = "frac((float(Particles.UniqueID)+.5)*.56984029099+.61)"
S4 = "frac((float(Particles.UniqueID)+.5)*.41421356237+.83)"


def disk_path(asset_path: str) -> Path:
    return ROOT / "Content" / (asset_path.split(".")[0].removeprefix("/Game/") + ".uasset")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def save_asset(asset):
    if isinstance(asset, u.Material):
        errors = LIB.recompile_material(asset)
        if isinstance(errors, (list, tuple)) and len(errors) > 0:
            raise RuntimeError(f"Material compile failed {asset.get_path_name()}:\n" + "\n".join(str(e) for e in errors))
    if isinstance(asset, u.NiagaraSystem):
        if not u.RainAssetEditor.compile_rain(asset):
            raise RuntimeError(f"Niagara compile failed {asset.get_path_name()}")
    if not EAL.save_loaded_asset(asset, False):
        raise RuntimeError(f"Save failed: {asset.get_path_name()}")
    print("SANCTUARY_VFX_SAVED", asset.get_path_name(), flush=True)


def create_or_reset_material(name: str):
    ap = f"{DEST}/{name}"
    if EAL.does_asset_exist(ap):
        mat = u.load_asset(ap)
        for old in list(LIB.get_material_expressions(mat)):
            LIB.delete_material_expression(mat, old)
    else:
        mat = TOOLS.create_asset(name, DEST, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Failed creating/loading material: {ap}")
    return mat


def make_helpers(mat, label: str):
    def node(cls, **props):
        n = LIB.create_material_expression(mat, cls)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def wire(src, ch, dst, pin):
        if isinstance(pin, int):
            pin = str(LIB.get_material_expression_input_names(dst)[pin])
        if not LIB.connect_material_expressions(src, ch, dst, pin):
            raise RuntimeError(f"{label} wire failed -> {pin}")

    def out(src, ch, prop):
        if not LIB.connect_material_property(src, ch, prop):
            raise RuntimeError(f"{label} output failed -> {prop}")

    def scalar(name, val):
        return node(u.MaterialExpressionScalarParameter, parameter_name=name, default_value=float(val))

    def tex_obj(tex):
        o = node(u.MaterialExpressionTextureObject)
        o.set_editor_property("texture", tex)
        return o

    def custom(code: str, inputs: dict, kind=u.CustomMaterialOutputType.CMOT_FLOAT1, hlsl_name=None):
        if hlsl_name:
            (HLSL_DIR / hlsl_name).write_text(code.strip() + "\n", encoding="utf-8")
        n = node(u.MaterialExpressionCustom)
        n.set_editor_property("code", code)
        n.set_editor_property("output_type", kind)
        pins = []
        for k in inputs:
            p = u.CustomInput()
            p.set_editor_property("input_name", k)
            pins.append(p)
        n.set_editor_property("inputs", pins)
        for k, (expr, ch) in inputs.items():
            wire(expr, ch, n, k)
        return n

    def inv_exposure(expr_rgb):
        inv = node(u.MaterialExpressionEyeAdaptationInverse)
        wire(expr_rgb, "", inv, 0)
        return inv

    def depth_fade(expr_op, dist_cm: float):
        df = node(u.MaterialExpressionDepthFade)
        df.set_editor_property("fade_distance_default", float(dist_cm))
        wire(expr_op, "", df, 0)
        return df

    def premul_additive_outputs(em_rgb, op_raw, fade_dist_cm: float):
        """UE 5.8 Substrate (r.Substrate=1) BLEND_ADDITIVE does NOT multiply Emissive by MP_OPACITY!
        Explicitly multiply Emissive by DepthFade(Opacity) before EyeAdaptationInverse so zero-opacity
        regions & depth intersections fade to pure transparent 0.0 with ZERO solid wall artifacts."""
        df = depth_fade(op_raw, fade_dist_cm)
        mul = node(u.MaterialExpressionMultiply)
        wire(em_rgb, "", mul, "A")
        wire(df, "", mul, "B")
        out(inv_exposure(mul), "", u.MaterialProperty.MP_EMISSIVE_COLOR)
        out(df, "", u.MaterialProperty.MP_OPACITY)

    return node, wire, out, scalar, tex_obj, custom, inv_exposure, depth_fade, premul_additive_outputs


def _wire_substrate_decal(mat, label: str, node, wire, out, base, rough, spec, emissive_inv, cov):
    """Explicit UE 5.8 Substrate Deferred Decal graph with verified Coverage wiring (R11 standard)."""
    slab = node(
        u.MaterialExpressionSubstrateShadingModels,
        shading_model_override=u.MaterialShadingModel.MSM_DEFAULT_LIT,
    )
    slab_pins = [str(p) for p in LIB.get_material_expression_input_names(slab)]
    for pin, expr in [("BaseColor", base), ("Roughness", rough), ("Specular", spec), ("Opacity", cov)]:
        if pin in slab_pins:
            wire(expr, "", slab, pin)
    epin = next((p for p in slab_pins if "emissive" in p.lower()), None)
    if not epin:
        raise RuntimeError(f"{label}: missing emissive pin on SubstrateShadingModels (pins={slab_pins})")
    wire(emissive_inv, "", slab, epin)

    decal = node(u.MaterialExpressionSubstrateConvertToDecal)
    decal_pins = [str(p) for p in LIB.get_material_expression_input_names(decal)]
    wire(slab, "", decal, decal_pins[0])
    cov_pin = next((p for p in decal_pins if p.lower() == "coverage"), None)
    if not cov_pin:
        raise RuntimeError(f"{label}: missing Coverage pin on SubstrateConvertToDecal (pins={decal_pins})")
    wire(cov, "", decal, cov_pin)

    out(base, "", u.MaterialProperty.MP_BASE_COLOR)
    out(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    out(spec, "", u.MaterialProperty.MP_SPECULAR)
    out(emissive_inv, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    out(cov, "", u.MaterialProperty.MP_OPACITY)
    out(decal, "", u.MaterialProperty.MP_FRONT_MATERIAL)

    front = LIB.get_material_property_input_node(mat, u.MaterialProperty.MP_FRONT_MATERIAL)
    if not isinstance(front, u.MaterialExpressionSubstrateConvertToDecal):
        raise RuntimeError(f"{label}: MP_FRONT_MATERIAL is not SubstrateConvertToDecal")
    wired = dict(zip(decal_pins, LIB.get_inputs_for_material_expression(mat, front)))
    if wired.get(cov_pin) is None:
        raise RuntimeError(f"{label}: SubstrateConvertToDecal.{cov_pin} is disconnected!")


# =============================================================================
# 1. IMPORT 2K 4-CHANNEL LINEAR BC7 GOLDEN MAGIC CIRCLE TEXTURE
# =============================================================================

def import_magic_circle_texture():
    if not PNG_CIRCLE.is_file():
        raise RuntimeError(f"Missing source PNG: {PNG_CIRCLE}")
    asset_name = "T_SanctuaryDomainArcaneV3"
    ap = f"{DEST}/{asset_name}"
    task = u.AssetImportTask()
    task.filename = str(PNG_CIRCLE)
    task.destination_path = DEST
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    TOOLS.import_asset_tasks([task])

    tex = u.load_asset(ap) or EAL.load_asset(ap)
    if not tex:
        raise RuntimeError(f"Failed loading imported texture: {ap}")

    # Exact ArcaneCirclesV3 standard: Linear BC7, clamped edges, trilinear + Sharpen2, never_stream=True (~4 MB)
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
    tex.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
    tex.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
    tex.set_editor_property("filter", u.TextureFilter.TF_TRILINEAR)
    tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_EFFECTS)
    tex.set_editor_property("max_texture_size", 2048)
    tex.set_editor_property("never_stream", True)
    for enum_name in ("TMGS_SHARPEN2", "TMGS_SHARPEN_2", "TMGS_SHARPEN1", "TMGS_FROM_TEXTURE_GROUP"):
        if hasattr(u.TextureMipGenSettings, enum_name):
            tex.set_editor_property("mip_gen_settings", getattr(u.TextureMipGenSettings, enum_name))
            break
    EAL.set_metadata_tag(tex, "SanctuaryDomainVFX.Revision", REVISION)
    save_asset(tex)
    return tex


# =============================================================================
# 2. M_Sanctuary_MagicCircleDecal — PIXEL-ACCURATE SUBSTRATE GOLDEN GROUND SIGIL
# =============================================================================

def build_magic_circle_decal_material(tex_circle):
    mat = create_or_reset_material("M_Sanctuary_MagicCircleDecal")
    mat.set_editor_property("material_domain", u.MaterialDomain.MD_DEFERRED_DECAL)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("disable_depth_test", False)

    node, wire, out, scalar, tex_obj, custom, inv_exposure, _, _ = make_helpers(mat, "M_Sanctuary_MagicCircleDecal")
    world = node(u.MaterialExpressionWorldPosition)
    t = node(u.MaterialExpressionTime)
    o_sig = tex_obj(tex_circle)

    p_center = node(
        u.MaterialExpressionVectorParameter,
        parameter_name="Center",
        default_value=u.LinearColor(0.0, 0.0, 0.0, 1.0),
    )
    p_rad = scalar("Radius", 400.0)
    p_maxh = scalar("MaxHeightZ", 260.0)
    p_prog = scalar("Progress", 1.0)
    p_fade = scalar("Fade", 1.0)
    p_mode = scalar("Mode", 0.0)          # 0 = Base Gold, 1 = Core A Radiant Citadel, 2 = Core B Blazing Solar
    p_pwave = scalar("PulseWave", 0.0)    # 0..1 expanding ring wave progress
    p_pstr = scalar("PulseStrength", 0.0) # 0..2 pulse flare amplitude
    p_pkind = scalar("PulseKind", 0.0)    # 1 = Cleanse, 2 = JudgmentPulse, 3 = BlazingFinale

    res = custom(
        """
float3 delta = World - Center;
float rad = max(60.0, Radius);
float2 p = delta.xy / rad;
float r = length(p);
float ang = atan2(p.y, p.x);

// True per-pixel world surface normal from depth derivatives: reject walls & stair risers!
float3 cN = cross(ddx(World), ddy(World));
float cLen = length(cN);
float3 geoN = (cLen > 1e-6) ? (cN / cLen) : float3(0.0, 0.0, 1.0);
float slopeMask = smoothstep(0.45, 0.72, abs(geoN.z));

// Vertical projection height band (+/-260 cm default) prevents bleed across multi-story floors
float maxH = max(80.0, MaxHeightZ);
float heightMask = 1.0 - smoothstep(maxH * 0.78, maxH, abs(delta.z));

float prog = saturate(Progress);
float fd = saturate(Fade);
float isCitadel = saturate(1.0 - abs(Mode - 1.0));
float isBlazing = saturate(Mode - 1.0);
float pStr = max(0.0, PulseStrength);
float pWav = saturate(PulseWave);

// Smooth radial cast bloom-in + leading golden inscription wave-front (silky fadeout, zero hard step pop!)
float reveal = 1.0 - smoothstep(prog * 1.14 - 0.16, prog * 1.14 + 0.02, r);
float castWave = exp(-pow((r - prog * 1.02) / 0.050, 2.0)) * smoothstep(1.0, 0.84, prog);
float outerClip = (1.0 - smoothstep(0.972, 0.996, r)) * step(r, 1.015);
float geoGate = reveal * outerClip * slopeMask * heightMask * fd;

// Strictly constant serene counter-rotating angular velocities (NEVER multiply Time by a varying scalar -> zero phase-whip!)
float aOut  =  T * 0.14;
float aRune = -T * 0.20;
float aIn   =  T * 0.09;

float cO = cos(aOut),  sO = sin(aOut);
float cR = cos(aRune), sR = sin(aRune);
float cI = cos(aIn),   sI = sin(aIn);

float2 uvOut  = saturate(0.5 + 0.5 * float2(p.x * cO - p.y * sO, p.x * sO + p.y * cO));
float2 uvRune = saturate(0.5 + 0.5 * float2(p.x * cR - p.y * sR, p.x * sR + p.y * cR));
float2 uvIn   = saturate(0.5 + 0.5 * float2(p.x * cI - p.y * sI, p.x * sI + p.y * cI));

float4 sOut  = Texture2DSample(Sig, SigSampler, uvOut);
float4 sRune = Texture2DSample(Sig, SigSampler, uvRune);
float4 sIn   = Texture2DSample(Sig, SigSampler, uvIn);

// Band masks strictly matching generate_sanctuary_domain_textures.py band_splits=(0.580, 0.780)
float mIn   = 1.0 - smoothstep(0.572, 0.588, r);
float mOut  = smoothstep(0.772, 0.788, r);
float mRune = smoothstep(0.572, 0.588, r) * (1.0 - mOut);

// Sequential layer ignition on cast
float ignIn   = lerp(0.68, 1.0, smoothstep(0.00, 0.30, prog));
float ignRune = lerp(0.50, 1.0, smoothstep(0.10, 0.55, prog));
float ignOut  = lerp(0.45, 1.0, smoothstep(0.22, 0.72, prog));

float coreOut  = sOut.r  * ignOut;
float coreRune = sRune.g * ignRune * mRune;
float coreIn   = sIn.b   * ignIn   * mIn;
float coreMask = saturate(max(max(coreOut, coreRune), coreIn));
float glowMask = saturate(sOut.a * mOut * ignOut + sRune.a * mRune * ignRune + sIn.a * mIn * ignIn);

// Travelling dual-helix sacred light current gliding along engraved strokes
float wave1 = pow(saturate(0.5 + 0.5 * cos(ang * 4.0 - T * 2.5)), 3.6);
float wave2 = pow(saturate(0.5 + 0.5 * cos(ang * 8.0 + T * 1.9)), 4.6);
float breath = 0.90 + 0.10 * sin(T * 2.8);
float energyFlow = breath * (1.0 + wave1 * 0.44 + wave2 * 0.30);

// Expanding pulse wave ring across the sigil on Cleanse (1) / JudgmentPulse (2) / BlazingFinale (3)
float pulseRing = exp(-pow((r - pWav * 1.08) / 0.068, 2.0)) * pStr * (1.0 - pWav * 0.50);
float pulseGlow = exp(-pow((r - pWav * 1.04) / 0.160, 2.0)) * pStr * 0.36 * (1.0 - pWav * 0.65);

// Gentle consecrated golden ground pool radiance (keeps open ground textures crisp and natural!)
float perimeterBed = exp(-pow((r - 0.925) / 0.078, 2.0)) * 0.24;
float centerHalo   = exp(-pow((r - 0.165) / 0.055, 2.0)) * 0.18;
float softWash     = (1.0 - smoothstep(0.15, 0.98, r)) * 0.075;
float ambientBed   = (perimeterBed + centerHalo + softWash) * breath;

// Anti-whiteout ACES Sacred Gold Palettes for Base / Core A (Citadel) / Core B (Blazing)
float3 baseAura  = float3(1.00, 0.58, 0.06);
float3 baseLine  = float3(1.00, 0.76, 0.16);
float3 baseCore  = float3(1.00, 0.94, 0.66);

float3 citAura   = float3(1.00, 0.76, 0.24);
float3 citLine   = float3(1.00, 0.90, 0.50);
float3 citCore   = float3(1.00, 0.98, 0.88);

float3 blzAura   = float3(1.00, 0.38, 0.03);
float3 blzLine   = float3(1.00, 0.66, 0.10);
float3 blzCore   = float3(1.00, 0.90, 0.44);

float3 auraCol = lerp(baseAura, citAura, isCitadel);
auraCol = lerp(auraCol, blzAura, isBlazing);

float3 strokeCol = lerp(baseLine, citLine, isCitadel);
strokeCol = lerp(strokeCol, blzLine, isBlazing);

float3 hotCol = lerp(baseCore, citCore, isCitadel);
hotCol = lerp(hotCol, blzCore, isBlazing);

// Pulse tint shift (ivory-gold for Cleanse, bright solar-gold for Judgment, fiery amber-gold for Finale)
float3 pulseCol = (PulseKind > 2.5) ? float3(1.00, 0.54, 0.08)
                : (PulseKind > 1.5) ? float3(1.00, 0.78, 0.20)
                : float3(1.00, 0.94, 0.72);

// Incandescent engraved centerline core inside vibrant cathedral gold stroke halo (soft shoulder prevents white clip!)
float3 finalStroke = lerp(strokeCol, hotCol, pow(coreMask, 1.18) * 0.56);
float3 emRaw = (
    auraCol * (glowMask * 1.32 + ambientBed * 1.05) * energyFlow
  + finalStroke * (coreMask * 2.45) * energyFlow
  + pulseCol * (pulseRing * 1.75 + pulseGlow * 0.85 + castWave * 1.95)
) * (1.0 + 0.14 * isBlazing + 0.10 * saturate(pStr));
float3 em = (emRaw / (1.0 + emRaw * 0.14)) * geoGate;

// Tight 16% warm-bronze stroke-hugging contrast backing for razor readability even under midday sun;
// open floor stays 100% transparent!
float rimDark = smoothstep(0.10, 0.86, glowMask) * 0.16;
float cov = saturate(rimDark + coreMask * 0.92 + glowMask * 0.28 + ambientBed * 0.45 + pulseRing * 0.68 + castWave * 0.58) * geoGate;

return float4(em, cov);
""",
        {
            "World": (world, ""),
            "Center": (p_center, "RGB"),
            "Radius": (p_rad, ""),
            "MaxHeightZ": (p_maxh, ""),
            "T": (t, ""),
            "Sig": (o_sig, ""),
            "Progress": (p_prog, ""),
            "Fade": (p_fade, ""),
            "Mode": (p_mode, ""),
            "PulseWave": (p_pwave, ""),
            "PulseStrength": (p_pstr, ""),
            "PulseKind": (p_pkind, ""),
        },
        u.CustomMaterialOutputType.CMOT_FLOAT4,
        "M_Sanctuary_MagicCircleDecal.hlsl",
    )

    em_raw = custom("return R.xyz;", {"R": (res, "")}, u.CustomMaterialOutputType.CMOT_FLOAT3)
    cov = custom("return R.w;", {"R": (res, "")}, u.CustomMaterialOutputType.CMOT_FLOAT1)
    base = custom(
        "return lerp(float3(0.055, 0.036, 0.006), float3(0.072, 0.055, 0.018), saturate(1.0 - abs(M - 1.0)));",
        {"M": (p_mode, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    rough = custom("return lerp(0.84, 0.26, saturate(C * 1.15));", {"C": (cov, "")})
    spec = node(u.MaterialExpressionConstant, r=0.38)
    em_inv = inv_exposure(em_raw)

    _wire_substrate_decal(mat, "M_Sanctuary_MagicCircleDecal", node, wire, out, base, rough, spec, em_inv, cov)
    EAL.set_metadata_tag(mat, "SanctuaryDomainVFX.Revision", REVISION)
    save_asset(mat)
    return mat


# =============================================================================
# 3. M_Sanctuary_FloatingHalo — 3D ELEVATED HOLOGRAPHIC OUTER RUNE CROWN
# =============================================================================

def build_floating_halo_material(tex_circle):
    mat = create_or_reset_material("M_Sanctuary_FloatingHalo")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("disable_depth_test", False)
    mat.set_editor_property("output_translucent_velocity", False)
    mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_BEFORE_DOF)

    node, wire, out, scalar, tex_obj, custom, inv_exposure, depth_fade, premul_additive = make_helpers(mat, "M_Sanctuary_FloatingHalo")
    uv = node(u.MaterialExpressionTextureCoordinate)
    depth = node(u.MaterialExpressionPixelDepth)
    t = node(u.MaterialExpressionTime)
    o_sig = tex_obj(tex_circle)

    p_fade = scalar("Fade", 1.0)
    p_mode = scalar("Mode", 0.0)
    p_pstr = scalar("PulseStrength", 0.0)

    res = custom(
        """
float2 p = (UV - 0.5) * 2.0;
float r = length(p);
float ang = atan2(p.y, p.x);
float fd = saturate(Fade);
float isCitadel = saturate(1.0 - abs(Mode - 1.0));
float isBlazing = saturate(Mode - 1.0);
float pStr = max(0.0, PulseStrength);

// Strict hollow interior (r < 0.580 is 0.0) -> crisp hovering outer golden rune crown ONLY!
float innerClear = smoothstep(0.580, 0.602, r);
float outerClip  = (1.0 - smoothstep(0.972, 0.995, r)) * step(r, 0.996);
float nearCam    = smoothstep(55.0, 150.0, Depth);
float gate       = innerClear * outerClip * nearCam * fd;

// Strictly constant smooth counter-rotation (never multiply Time by varying params -> zero phase-whip!)
float aOut  = -T * 0.16;
float aRune =  T * 0.24;
float cO = cos(aOut),  sO = sin(aOut);
float cR = cos(aRune), sR = sin(aRune);

float2 uvOut  = saturate(0.5 + 0.5 * float2(p.x * cO - p.y * sO, p.x * sO + p.y * cO));
float2 uvRune = saturate(0.5 + 0.5 * float2(p.x * cR - p.y * sR, p.x * sR + p.y * cR));

float4 sOut  = Texture2DSample(Sig, SigSampler, uvOut);
float4 sRune = Texture2DSample(Sig, SigSampler, uvRune);

float mOut  = smoothstep(0.772, 0.788, r);
float mRune = 1.0 - mOut;

float coreMask = saturate(max(sOut.r * mOut, sRune.g * mRune));
float glowMask = saturate(sOut.a * mOut + sRune.a * mRune);

float wave = 0.85 + 0.30 * pow(saturate(0.5 + 0.5 * cos(ang * 6.0 - T * 2.8)), 3.0);

float3 colA = lerp(float3(1.00, 0.76, 0.22), float3(1.00, 0.90, 0.52), isCitadel);
colA = lerp(colA, float3(1.00, 0.62, 0.12), isBlazing);
float3 hot = lerp(colA, float3(1.00, 0.97, 0.84), pow(coreMask, 1.1) * 0.58);

float3 em = (colA * glowMask * 0.95 + hot * coreMask * 2.35) * wave * (1.0 + 0.22 * saturate(pStr));
float op = saturate(coreMask * 0.58 + glowMask * 0.20) * (0.58 + 0.12 * saturate(pStr)) * gate;
return float4(em, op);
""",
        {"UV": (uv, ""), "Depth": (depth, ""), "T": (t, ""), "Sig": (o_sig, ""), "Fade": (p_fade, ""), "Mode": (p_mode, ""), "PulseStrength": (p_pstr, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT4,
        "M_Sanctuary_FloatingHalo.hlsl",
    )

    em_raw = custom("return R.xyz;", {"R": (res, "")}, u.CustomMaterialOutputType.CMOT_FLOAT3)
    op_raw = custom("return R.w;", {"R": (res, "")})
    premul_additive(em_raw, op_raw, 16.0)
    EAL.set_metadata_tag(mat, "SanctuaryDomainVFX.Revision", REVISION)
    save_asset(mat)
    return mat


# =============================================================================
# 4. M_Sanctuary_LightCurtain — ASCENDING CATHEDRAL SUN-SHAFT LIGHT VEIL
# =============================================================================

def build_light_curtain_material(tex_noise):
    mat = create_or_reset_material("M_Sanctuary_LightCurtain")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("disable_depth_test", False)
    mat.set_editor_property("output_translucent_velocity", False)
    mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_BEFORE_DOF)

    node, wire, out, scalar, tex_obj, custom, inv_exposure, depth_fade, premul_additive = make_helpers(mat, "M_Sanctuary_LightCurtain")
    uv = node(u.MaterialExpressionTextureCoordinate)
    depth = node(u.MaterialExpressionPixelDepth)
    nws = node(u.MaterialExpressionPixelNormalWS)
    cam = node(u.MaterialExpressionCameraVectorWS)
    t = node(u.MaterialExpressionTime)
    o_noise = tex_obj(tex_noise)

    p_fade = scalar("Fade", 1.0)
    p_mode = scalar("Mode", 0.0)
    p_pstr = scalar("PulseStrength", 0.0)
    p_op = scalar("OpacityScale", 0.24)

    res = custom(
        """
float h = saturate(UV.y);
float a = UV.x * 6.2831853;
float fd = saturate(Fade);
float isCitadel = saturate(1.0 - abs(Mode - 1.0));
float isBlazing = saturate(Mode - 1.0);
float pStr = max(0.0, PulseStrength);

// Grazing rim weighting: airy transparent center window so magic circle & particles inside read crystal clear!
float2 n2 = NormalWS.xy / max(length(NormalWS.xy), 0.0001);
float2 v2 = ViewDir.xy  / max(length(ViewDir.xy),  0.0001);
float facing = saturate(abs(dot(n2, v2)));
float rim = pow(1.0 - facing, 1.65);
float body = 0.22 + 0.78 * rim;

// Sleek vertically-stretched ascending cathedral golden sun-shafts (16 radiant light beams, zero puffy blobs!)
float n1 = Texture2DSample(NT, NTSampler, float2(UV.x * 7.0 + T * 0.02, h * 0.55 - T * 0.30)).r;
float n2s = Texture2DSample(NT, NTSampler, float2(UV.x * 13.0 - T * 0.03, h * 0.85 - T * 0.45)).r;
float shafts = 0.22 + 0.78 * pow(saturate(0.5 + 0.5 * sin(a * 16.0 + T * 0.35 + (n1 - 0.5) * 1.1)), 2.8);
float rays = smoothstep(0.22, 0.82, n1 * 0.55 + n2s * 0.45);

// Luminous golden base seam welding veil cleanly to outer magic circle + ultra-silky exponential top dissolve (ZERO top rim!)
float baseAnchor = exp(-h * 18.0) * smoothstep(0.0, 0.014, h) * 1.35;
float midVeil    = smoothstep(0.0, 0.035, h) * pow(1.0 - smoothstep(0.02, 0.88, h), 2.35) * shafts * (0.38 + 0.62 * rays);
float topFeather = 1.0 - smoothstep(0.68, 0.94, h);

// Keep 1P view inside domain 100% clear
float nearCam = smoothstep(65.0, 200.0, Depth);
float mask = saturate(baseAnchor * 0.72 + midVeil * 1.15) * body * topFeather * nearCam * OpacityScale * fd;

float3 baseCol = lerp(float3(1.00, 0.66, 0.12), float3(1.00, 0.92, 0.54), saturate(baseAnchor * 0.55 + rim * 0.28));
float3 citCol  = lerp(float3(1.00, 0.82, 0.34), float3(1.00, 0.98, 0.86), saturate(baseAnchor * 0.55 + rim * 0.34));
float3 blzCol  = lerp(float3(1.00, 0.46, 0.05), float3(1.00, 0.84, 0.30), saturate(baseAnchor * 0.55 + rim * 0.30));

float3 col = lerp(baseCol, citCol, isCitadel);
col = lerp(col, blzCol, isBlazing);

float3 em = col * (2.35 + 1.05 * baseAnchor + 1.25 * pStr);
return float4(em, saturate(mask * (1.0 + 0.50 * pStr)));
""",
        {
            "UV": (uv, ""), "Depth": (depth, ""), "NormalWS": (nws, ""), "ViewDir": (cam, ""),
            "T": (t, ""), "NT": (o_noise, ""), "Fade": (p_fade, ""), "Mode": (p_mode, ""),
            "PulseStrength": (p_pstr, ""), "OpacityScale": (p_op, ""),
        },
        u.CustomMaterialOutputType.CMOT_FLOAT4,
        "M_Sanctuary_LightCurtain.hlsl",
    )

    em_raw = custom("return R.xyz;", {"R": (res, "")}, u.CustomMaterialOutputType.CMOT_FLOAT3)
    op_raw = custom("return R.w;", {"R": (res, "")})
    premul_additive(em_raw, op_raw, 42.0)
    EAL.set_metadata_tag(mat, "SanctuaryDomainVFX.Revision", REVISION)
    save_asset(mat)
    return mat


# =============================================================================
# 5. M_Sanctuary_Shockwave — EXPANDING GOLDEN HOLY PULSE WAVE
# =============================================================================

def build_shockwave_material(tex_noise):
    mat = create_or_reset_material("M_Sanctuary_Shockwave")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("disable_depth_test", False)
    mat.set_editor_property("output_translucent_velocity", False)
    mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_BEFORE_DOF)

    node, wire, out, scalar, tex_obj, custom, inv_exposure, depth_fade, premul_additive = make_helpers(mat, "M_Sanctuary_Shockwave")
    uv = node(u.MaterialExpressionTextureCoordinate)
    depth = node(u.MaterialExpressionPixelDepth)
    t = node(u.MaterialExpressionTime)
    o_noise = tex_obj(tex_noise)

    p_fade = scalar("Fade", 1.0)
    p_prog = scalar("WaveProgress", 0.3)
    p_kind = scalar("PulseKind", 2.0)

    res = custom(
        """
float h = saturate(UV.y);
float wp = saturate(WaveProgress);
float fd = saturate(Fade);
float nearCam = smoothstep(35.0, 115.0, Depth);

float n1 = Texture2DSample(NT, NTSampler, float2(UV.x * 3.0 + T * 0.85, h * 2.2 - T * 1.9)).r;
float n2 = Texture2DSample(NT, NTSampler, float2(UV.x * 6.0 - T * 1.15, h * 3.6 - T * 2.8)).r;
float swirl = smoothstep(0.24, 0.86, n1 * 0.55 + n2 * 0.45);

float crest = exp(-pow((h - 0.14) / 0.085, 2.0));
float plume = smoothstep(0.02, 0.12, h) * pow(1.0 - smoothstep(0.14, 0.92, h), 1.85) * (0.28 + 0.72 * swirl);

float3 cCleanse = float3(1.00, 0.94, 0.72);
float3 cJudge   = float3(1.00, 0.80, 0.24);
float3 cFinale  = float3(1.00, 0.54, 0.08);
float3 col = (PulseKind > 2.5) ? cFinale : ((PulseKind > 1.5) ? cJudge : cCleanse);
float3 hot = lerp(col, float3(1.00, 0.98, 0.90), saturate(crest * 0.78));

float gain = (PulseKind > 2.5) ? 3.8 : ((PulseKind > 1.5) ? 2.9 : 2.1);
float op = saturate(crest * 0.78 + plume * 0.48) * (1.0 - wp * 0.35) * nearCam * fd;
return float4(hot * gain, op);
""",
        {"UV": (uv, ""), "Depth": (depth, ""), "T": (t, ""), "NT": (o_noise, ""), "Fade": (p_fade, ""), "WaveProgress": (p_prog, ""), "PulseKind": (p_kind, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT4,
        "M_Sanctuary_Shockwave.hlsl",
    )

    em_raw = custom("return R.xyz;", {"R": (res, "")}, u.CustomMaterialOutputType.CMOT_FLOAT3)
    op_raw = custom("return R.w;", {"R": (res, "")})
    premul_additive(em_raw, op_raw, 32.0)
    EAL.set_metadata_tag(mat, "SanctuaryDomainVFX.Revision", REVISION)
    save_asset(mat)
    return mat


# =============================================================================
# 6. M_Sanctuary_FinaleBeam — CORE B BLAZING SANCTUARY SOLAR JUDGMENT PILLAR
# =============================================================================

def build_finale_beam_material(tex_noise):
    mat = create_or_reset_material("M_Sanctuary_FinaleBeam")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("disable_depth_test", False)
    mat.set_editor_property("output_translucent_velocity", False)
    mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_BEFORE_DOF)

    node, wire, out, scalar, tex_obj, custom, inv_exposure, depth_fade, premul_additive = make_helpers(mat, "M_Sanctuary_FinaleBeam")
    uv = node(u.MaterialExpressionTextureCoordinate)
    depth = node(u.MaterialExpressionPixelDepth)
    nws = node(u.MaterialExpressionPixelNormalWS)
    cam = node(u.MaterialExpressionCameraVectorWS)
    t = node(u.MaterialExpressionTime)
    o_noise = tex_obj(tex_noise)

    p_fade = scalar("Fade", 1.0)
    p_age = scalar("EffectAge", 0.0)

    res = custom(
        """
float h = saturate(UV.y);
float a = UV.x * 6.2831853;
float fd = saturate(Fade);
float nearCam = smoothstep(32.0, 120.0, Depth);

// Soft cylindrical cross-section falloff (incandescent golden solar core down center, zero hard edge!)
float2 n2 = NormalWS.xy / max(length(NormalWS.xy), 0.0001);
float2 v2 = ViewDir.xy  / max(length(ViewDir.xy),  0.0001);
float facing = saturate(abs(dot(n2, v2)));
float rSq = 1.0 - facing * facing;
float radial = (exp(-4.2 * rSq) - exp(-4.2)) / (1.0 - exp(-4.2));
float innerCore = pow(facing, 4.0);

// Sleek vertically stretched celestial solar light shafts (ZERO cloudy grey blobs!)
float n1 = Texture2DSample(NT, NTSampler, float2(UV.x * 7.0 + T * 0.18, h * 0.40 - T * 1.45)).r;
float n2s = Texture2DSample(NT, NTSampler, float2(UV.x * 13.0 - T * 0.24, h * 0.68 - T * 2.10)).r;
float rayHarm = 0.52 + 0.48 * pow(saturate(0.5 + 0.5 * sin(a * 14.0 - T * 2.2 + (n1 - 0.5) * 1.4)), 2.4);
float streaks = (0.58 + 0.52 * smoothstep(0.20, 0.85, n1 * 0.55 + n2s * 0.45)) * rayHarm;

float botFlare = 1.0 + exp(-h * 12.0) * 0.85;
float botFade  = smoothstep(0.0, 0.025, h);
float topFade  = pow(1.0 - smoothstep(0.52, 0.98, h), 1.85);

// Rich sovereign solar gold -> bright amber-gold -> warm golden-ivory heart (NEVER dull grey!)
float3 goldRim = float3(1.00, 0.44, 0.03);
float3 sunMid  = float3(1.00, 0.74, 0.14);
float3 sunCore = float3(1.00, 0.94, 0.56);

float3 col = lerp(goldRim, sunMid, saturate(radial * 0.80 + streaks * 0.20));
col = lerp(col, sunCore, saturate(innerCore * 0.82));

float op = saturate(radial * streaks * botFlare * botFade * topFade * nearCam) * fd * 0.72;
return float4(col * (2.65 + 2.25 * innerCore), op);
""",
        {"UV": (uv, ""), "Depth": (depth, ""), "NormalWS": (nws, ""), "ViewDir": (cam, ""), "T": (t, ""), "NT": (o_noise, ""), "Fade": (p_fade, ""), "Age": (p_age, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT4,
        "M_Sanctuary_FinaleBeam.hlsl",
    )

    em_raw = custom("return R.xyz;", {"R": (res, "")}, u.CustomMaterialOutputType.CMOT_FLOAT3)
    op_raw = custom("return R.w;", {"R": (res, "")})
    premul_additive(em_raw, op_raw, 48.0)
    EAL.set_metadata_tag(mat, "SanctuaryDomainVFX.Revision", REVISION)
    save_asset(mat)
    return mat


# =============================================================================
# 7 & 8. NIAGARA SPRITE MATERIALS (M_Sanctuary_ParticleMote & M_Sanctuary_StarGlint)
# =============================================================================

def build_particle_mote_material(tex_wisp):
    mat = create_or_reset_material("M_Sanctuary_ParticleMote")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("disable_depth_test", False)
    mat.set_editor_property("output_translucent_velocity", False)
    mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_BEFORE_DOF)
    LIB.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_NIAGARA_SPRITES, True)

    node, wire, out, _, tex_obj, custom, inv_exposure, depth_fade, premul_additive = make_helpers(mat, "M_Sanctuary_ParticleMote")
    uv = node(u.MaterialExpressionTextureCoordinate)
    pcol = node(u.MaterialExpressionParticleColor)
    depth = node(u.MaterialExpressionPixelDepth)
    o_wisp = tex_obj(tex_wisp)

    op_raw = custom(
        """
float2 p = (UV - 0.5) * 2.0;
float r = length(p);
float edgeKill = 1.0 - smoothstep(0.66, 0.96, r);
float w = Texture2DSample(W, WSampler, UV).r;
float core = exp(-r * r * 11.5);
float halo = exp(-r * r * 3.1) * (0.52 + 0.58 * w);
float nearCam = smoothstep(36.0, 98.0, D);
return saturate(core + halo * 0.55) * edgeKill * A * nearCam;
""",
        {"UV": (uv, ""), "W": (o_wisp, ""), "A": (pcol, "A"), "D": (depth, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT1,
        "M_Sanctuary_ParticleMote_Op.hlsl",
    )
    em_raw = custom(
        """
float r = length((UV - 0.5) * 2.0);
float core = exp(-r * r * 12.5);
float3 hot = lerp(RGB, float3(1.00, 0.98, 0.88), core * 0.68);
return hot * (2.2 + core * 3.6);
""",
        {"UV": (uv, ""), "RGB": (pcol, "RGB")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
        "M_Sanctuary_ParticleMote_Em.hlsl",
    )
    premul_additive(em_raw, op_raw, 14.0)
    EAL.set_metadata_tag(mat, "SanctuaryDomainVFX.Revision", REVISION)
    save_asset(mat)
    return mat


def build_star_glint_material():
    mat = create_or_reset_material("M_Sanctuary_StarGlint")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("disable_depth_test", False)
    mat.set_editor_property("output_translucent_velocity", False)
    mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_BEFORE_DOF)
    LIB.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_NIAGARA_SPRITES, True)

    node, wire, out, _, _, custom, inv_exposure, depth_fade, premul_additive = make_helpers(mat, "M_Sanctuary_StarGlint")
    uv = node(u.MaterialExpressionTextureCoordinate)
    pcol = node(u.MaterialExpressionParticleColor)
    depth = node(u.MaterialExpressionPixelDepth)

    op_raw = custom(
        """
float2 p = (UV - 0.5) * 2.0;
float r = length(p);
float ax = abs(p.x);
float ay = abs(p.y);
// Crisp 4-point celestial diamond star-glint + soft circular bloom core
float rayH = exp(-ay * 15.0) * exp(-ax * 3.0);
float rayV = exp(-ax * 15.0) * exp(-ay * 3.0);
float diag = exp(-(ax + ay) * 6.5) * 0.55;
float core = exp(-r * r * 18.0);
float bloom = exp(-r * r * 4.5) * 0.34;
float edgeKill = 1.0 - smoothstep(0.76, 0.98, r);
float nearCam = smoothstep(38.0, 102.0, D);
return saturate(core + max(rayH, rayV) * 0.92 + diag + bloom) * edgeKill * A * nearCam;
""",
        {"UV": (uv, ""), "A": (pcol, "A"), "D": (depth, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT1,
        "M_Sanctuary_StarGlint_Op.hlsl",
    )
    em_raw = custom(
        """
float r = length((UV - 0.5) * 2.0);
float core = exp(-r * r * 16.0);
float3 hot = lerp(RGB, float3(1.00, 0.99, 0.92), saturate(core * 0.78 + 0.16));
return hot * (2.6 + core * 4.2);
""",
        {"UV": (uv, ""), "RGB": (pcol, "RGB")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
        "M_Sanctuary_StarGlint_Em.hlsl",
    )
    premul_additive(em_raw, op_raw, 12.0)
    EAL.set_metadata_tag(mat, "SanctuaryDomainVFX.Revision", REVISION)
    save_asset(mat)
    return mat


# =============================================================================
# 9 & 10. NIAGARA SYSTEMS (NS_Sanctuary_AmbientMotes & NS_Sanctuary_PulseBurst)
# =============================================================================

def _lifecycle_enums(continuous: bool):
    if continuous:
        src = u.load_asset(NIAGARA_TEMPLATE_LOOP)
        loop = None
        mode = None
        for em in emitters(src):
            top = API.call_method("GetEmitterTopology", (ref(src, em),))
            mods = top.get_editor_property("emitter_update_script").get_editor_property("modules")
            if any(str(v.get_editor_property("module_name")) == "EmitterState" for v in mods):
                loop = u.RainAssetEditor.read_input(src, em, "EmitterUpdateScript", "EmitterState", "Loop Behavior")
                mode = u.RainAssetEditor.read_input(src, em, "EmitterUpdateScript", "EmitterState", "Life Cycle Mode")
                break
        if not loop or not mode:
            raise RuntimeError("Missing EmitterState loop config in NS_Fire")
        return {
            "Life Cycle Mode": mode.replace("NewEnumerator0", "NewEnumerator1").replace('"System"', '"Self"'),
            "Loop Behavior": loop,
        }
    src = u.load_asset(NIAGARA_TEMPLATE_ONCE)
    res = {
        k: u.RainAssetEditor.read_input(src, "Explosion", "EmitterUpdateScript", "EmitterState", k)
        for k in ("Life Cycle Mode", "Loop Behavior")
    }
    res["Life Cycle Mode"] = res["Life Cycle Mode"].replace("NewEnumerator0", "NewEnumerator1").replace('"System"', '"Self"')
    res["Loop Behavior"] = res["Loop Behavior"].replace("NewEnumerator0", "NewEnumerator1").replace('"Infinite"', '"Once"')
    return res


def _empty_system(name: str, continuous: bool):
    ap = f"{DEST}/{name}"
    tmpl = NIAGARA_TEMPLATE_LOOP if continuous else NIAGARA_TEMPLATE_ONCE
    sys_obj = u.load_asset(ap) if EAL.does_asset_exist(ap) else EAL.duplicate_asset(tmpl, ap)
    if not sys_obj:
        raise RuntimeError(f"Failed loading/duplicating Niagara template {tmpl} for {ap}")
    for em in emitters(sys_obj):
        API.call_method("RemoveEmitter", (ref(sys_obj, em),))
        for stage in ("ParticleSpawnScript", "ParticleUpdateScript"):
            EAL.remove_metadata_tag(sys_obj, f"Fireball.Assignments.{em}.{stage}")
    sys_loop = u.RainAssetEditor.read_input(sys_obj, "", "SystemUpdateScript", "SystemState", "Loop Behavior")
    if continuous:
        sys_loop = sys_loop.replace("NewEnumerator1", "NewEnumerator0").replace('"Once"', '"Infinite"')
    else:
        sys_loop = sys_loop.replace("NewEnumerator0", "NewEnumerator1").replace('"Infinite"', '"Once"')
    put(sys_obj, "", "SystemUpdateScript", "SystemState", "Loop Behavior", sys_loop, ENUM)
    print(f"NIAGARA_SYS_STATE {name} continuous={continuous} loop={sys_loop}", flush=True)
    return sys_obj


def _add_analytic_sprite_emitter(
    system,
    name: str,
    material,
    rate_expr=None,
    burst_expr=None,
    life_expr: str = "2.0",
    spawn_pos_expr: str = "float3(0,0,0)",
    update_pos_expr: str = "float3(0,0,0)",
    size_spawn_expr: str = "float2(8,8)",
    size_update_expr: str = "float2(8,8)",
    color_spawn_expr: str = "float4(1,0.8,0.25,1)",
    color_update_expr: str = "float4(1,0.8,0.25,1)",
    rot_expr: str = "0",
    continuous: bool = True,
    loop_dur: str = "2.0",
):
    API.call_method("AddEmitter", (system, u.load_asset(NIAGARA_EMITTER), name))
    trim(system, name, {
        "EmitterUpdateScript": ["EmitterState"],
        "ParticleSpawnScript": ["InitializeParticle"],
        "ParticleUpdateScript": ["ParticleState"],
    })
    setdata("SetEmitterData", u.NiagaraExt_EmitterData, ref(system, name), {
        "bLocalSpace": True,
        "SimTarget": "CPUSim",
        "bInterpolatedSpawning": False,
    })
    setdata("SetRendererData", u.NiagaraExt_RendererData, ref(system, name, renderer=0), {
        "Material": material.get_path_name(),
        "MaterialUserParamBinding": {"Parameter": {"Name": "None"}},
        "SubImageSize": {"X": 1, "Y": 1},
        "bSubImageBlend": False,
        "Alignment": "Unaligned",
        "FacingMode": "FaceCamera",
        "SortMode": "ViewDepth",
        "bCastShadows": False,
        "CutoutTexture": None,
        "bUseMaterialCutoutTexture": False,
        "MotionVectorSetting": "Disable",
    })
    for k, v in _lifecycle_enums(continuous).items():
        put(system, name, "EmitterUpdateScript", "EmitterState", k, v, ENUM)
    expression(system, name, "EmitterUpdateScript", "EmitterState", "Loop Duration", loop_dur)

    spawn_mod = "SpawnRate" if rate_expr is not None else "SpawnBurst_Instantaneous"
    API.call_method("AddModule", (ref(system, name, "EmitterUpdateScript"), u.load_asset("/Niagara/Modules/Emitter/" + spawn_mod)))
    expression(
        system,
        name,
        "EmitterUpdateScript",
        spawn_mod,
        "SpawnRate" if rate_expr is not None else "Spawn Count",
        str(rate_expr if rate_expr is not None else burst_expr),
    )
    if burst_expr is not None:
        put(system, name, "EmitterUpdateScript", spawn_mod, "Spawn Time", "(Value=0)")

    assignments(system, name, "ParticleSpawnScript", {
        "Particles.Lifetime": (FLOAT, str(life_expr)),
        "Particles.Position": (POSITION, str(spawn_pos_expr)),
        "Particles.SpriteSize": (VEC2, str(size_spawn_expr)),
        "Particles.Color": (COLOR, str(color_spawn_expr)),
        "Particles.SpriteRotation": (FLOAT, str(rot_expr)),
        "Particles.SubImageIndex": (FLOAT, "0"),
    })
    assignments(system, name, "ParticleUpdateScript", {
        "Particles.Position": (POSITION, str(update_pos_expr)),
        "Particles.SpriteSize": (VEC2, str(size_update_expr)),
        "Particles.Color": (COLOR, str(color_update_expr)),
        "Particles.SpriteRotation": (FLOAT, str(rot_expr)),
        "Particles.SubImageIndex": (FLOAT, "0"),
    })


def build_ambient_motes_system(m_mote, m_star):
    sys_obj = _empty_system("NS_Sanctuary_AmbientMotes", continuous=True)
    for pname in ("Radius", "Fade", "PulseBoost", "Mode"):
        user_parameter(sys_obj, pname, FLOAT)

    rad_safe = "((User.Radius>10.0)?User.Radius:380.0)"
    fade_safe = "saturate(User.Fade)"
    # Mode-adaptive sacred golden RGB expression (0=Royal Gold, 1=Citadel Platinum-Gold, 2=Blazing Solar Amber)
    rgb_main = (
        "lerp(lerp(float3(1.0,0.78,0.22),float3(1.0,0.91,0.52),saturate(1.0-abs(User.Mode-1.0))),"
        "float3(1.0,0.56,0.10),saturate(User.Mode-1.0))"
    )
    rgb_bright = (
        "lerp(lerp(float3(1.0,0.92,0.58),float3(1.0,0.98,0.88),saturate(1.0-abs(User.Mode-1.0))),"
        "float3(1.0,0.84,0.34),saturate(User.Mode-1.0))"
    )
    env = "(saturate(Particles.NormalizedAge*5.5)*saturate((1.0-Particles.NormalizedAge)*2.8))"

    # 1) InteriorRisingMotes — lush rising golden motes across entire magic circle disk
    r1 = f"(sqrt({S2})*{rad_safe}*0.96)"
    th1 = f"({S1}*6.2831853+Particles.Age*(0.28+0.34*{S3}))"
    z1 = f"(6.0+{S4}*22.0+Particles.Age*(52.0+46.0*{S3}))"
    p1_spawn = f"float3(cos({S1}*6.2831853)*{r1},sin({S1}*6.2831853)*{r1},6.0+{S4}*22.0)"
    p1_upd = f"float3(cos({th1})*{r1},sin({th1})*{r1},{z1})"
    sz1 = f"float2(4.2+6.8*{S4},4.2+6.8*{S4})*(0.75+0.35*sin(Particles.NormalizedAge*3.14159))"
    tw1 = f"(0.72+0.28*sin(Particles.Age*9.0+{S1}*19.0))"
    col1 = f"float4(lerp({rgb_main},{rgb_bright},{S4}*0.65),{env}*{tw1}*{fade_safe}*(0.76+0.24*saturate(User.PulseBoost)))"
    _add_analytic_sprite_emitter(
        sys_obj, "InteriorRisingMotes", m_mote,
        rate_expr=f"56.0*{fade_safe}*(1.0+0.65*saturate(User.PulseBoost))",
        life_expr=f"1.9+1.3*{S3}",
        spawn_pos_expr=p1_spawn, update_pos_expr=p1_upd,
        size_spawn_expr=sz1, size_update_expr=sz1,
        color_spawn_expr=col1, color_update_expr=col1,
        rot_expr=f"{S2}*360.0", continuous=True,
    )

    # 2) PerimeterSpiralEmbers — spiraling golden embers hugging the outer magic circle bezel & light veil
    r2 = f"((0.88+0.13*{S2})*{rad_safe})"
    th2 = f"({S1}*6.2831853-Particles.Age*(0.52+0.38*{S4}))"
    z2 = f"(4.0+Particles.Age*(78.0+62.0*{S3}))"
    p2_spawn = f"float3(cos({S1}*6.2831853)*{r2},sin({S1}*6.2831853)*{r2},4.0)"
    p2_upd = f"float3(cos({th2})*{r2},sin({th2})*{r2},{z2})"
    sz2 = f"float2(3.8+4.2*{S3},6.5+7.5*{S4})*(1.0-Particles.NormalizedAge*0.42)"
    col2 = f"float4(lerp({rgb_main},{rgb_bright},0.38+0.42*{S3}),{env}*{fade_safe}*(0.84+0.25*saturate(User.PulseBoost)))"
    _add_analytic_sprite_emitter(
        sys_obj, "PerimeterSpiralEmbers", m_mote,
        rate_expr=f"48.0*{fade_safe}*(1.0+0.75*saturate(User.PulseBoost))",
        life_expr=f"1.6+1.1*{S4}",
        spawn_pos_expr=p2_spawn, update_pos_expr=p2_upd,
        size_spawn_expr=sz2, size_update_expr=sz2,
        color_spawn_expr=col2, color_update_expr=col2,
        rot_expr="0", continuous=True,
    )

    # 3) FloatingGoldBokeh — dreamy warm translucent golden bokeh orbs drifting gracefully through mid-air
    r3 = f"((0.16+0.78*sqrt({S2}))*{rad_safe})"
    th3 = f"({S1}*6.2831853+Particles.Age*(0.16+0.18*{S3}))"
    z3 = f"(26.0+{S4}*125.0+Particles.Age*(18.0+16.0*{S3})+sin(Particles.Age*2.4+{S1}*12.0)*10.0)"
    p3_spawn = f"float3(cos({S1}*6.2831853)*{r3},sin({S1}*6.2831853)*{r3},26.0+{S4}*125.0)"
    p3_upd = f"float3(cos({th3})*{r3},sin({th3})*{r3},{z3})"
    sz3 = f"float2(15.0+14.0*{S4},15.0+14.0*{S4})*(0.80+0.28*sin(Particles.NormalizedAge*3.14159))"
    col3 = f"float4({rgb_main},{env}*0.34*{fade_safe})"
    _add_analytic_sprite_emitter(
        sys_obj, "FloatingGoldBokeh", m_mote,
        rate_expr=f"16.0*{fade_safe}",
        life_expr=f"2.8+1.5*{S3}",
        spawn_pos_expr=p3_spawn, update_pos_expr=p3_upd,
        size_spawn_expr=sz3, size_update_expr=sz3,
        color_spawn_expr=col3, color_update_expr=col3,
        rot_expr=f"{S3}*360.0", continuous=True,
    )

    # 4) SacredStarGlints — crisp twinkling 4-point diamond stars hovering & rising above the runes!
    r4 = f"((0.20+0.78*sqrt({S2}))*{rad_safe})"
    th4 = f"({S1}*6.2831853+Particles.Age*0.18)"
    z4 = f"(12.0+{S4}*88.0+Particles.Age*(34.0+32.0*{S3}))"
    p4_spawn = f"float3(cos({S1}*6.2831853)*{r4},sin({S1}*6.2831853)*{r4},12.0+{S4}*88.0)"
    p4_upd = f"float3(cos({th4})*{r4},sin({th4})*{r4},{z4})"
    tw4 = f"pow(saturate(sin(Particles.NormalizedAge*3.14159)),1.4)*(0.65+0.35*sin(Particles.Age*13.0+{S1}*23.0))"
    sz4 = f"float2(7.0+9.5*{S3},7.0+9.5*{S3})*(0.55+0.65*sin(Particles.NormalizedAge*3.14159))"
    col4 = f"float4({rgb_bright},{tw4}*{fade_safe}*(0.88+0.30*saturate(User.PulseBoost)))"
    _add_analytic_sprite_emitter(
        sys_obj, "SacredStarGlints", m_star,
        rate_expr=f"38.0*{fade_safe}*(1.0+0.95*saturate(User.PulseBoost))",
        life_expr=f"1.0+0.9*{S4}",
        spawn_pos_expr=p4_spawn, update_pos_expr=p4_upd,
        size_spawn_expr=sz4, size_update_expr=sz4,
        color_spawn_expr=col4, color_update_expr=col4,
        rot_expr=f"{S1}*90.0+Particles.Age*22.0", continuous=True,
    )

    sys_obj.set_editor_property("fixed_bounds", u.Box(min=u.Vector(-950, -950, -120), max=u.Vector(950, 950, 620)))
    EAL.set_metadata_tag(sys_obj, "SanctuaryDomainVFX.Revision", REVISION)
    save_asset(sys_obj)
    return sys_obj


def build_pulse_burst_system(m_mote, m_star):
    sys_obj = _empty_system("NS_Sanctuary_PulseBurst", continuous=False)
    for pname in ("Radius", "Kind"):
        user_parameter(sys_obj, pname, FLOAT)

    rad_safe = "((User.Radius>10.0)?User.Radius:380.0)"
    rgb_kind = (
        "((User.Kind>2.5)?float3(1.0,0.56,0.10):((User.Kind>1.5)?float3(1.0,0.82,0.24):float3(1.0,0.95,0.74)))"
    )
    env = "(saturate(Particles.NormalizedAge*9.0)*pow(saturate(1.0-Particles.NormalizedAge),1.55))"

    # 1) RadialWaveSparks — sweeping golden ring wave across the whole magic circle
    th = f"({S1}*6.2831853+Particles.Age*0.45)"
    rr = f"lerp(0.16,1.06+0.12*{S2},pow(Particles.NormalizedAge,0.68))*{rad_safe}"
    zz = f"(10.0+Particles.Age*(65.0+75.0*{S3})*((User.Kind>2.5)?1.65:1.0))"
    p1_s = f"float3(cos({S1}*6.2831853)*{rad_safe}*0.16,sin({S1}*6.2831853)*{rad_safe}*0.16,10.0)"
    p1_u = f"float3(cos({th})*{rr},sin({th})*{rr},{zz})"
    sz1 = f"float2(5.5+6.5*{S4},5.5+6.5*{S4})*(1.15-0.55*Particles.NormalizedAge)"
    col1 = f"float4({rgb_kind},{env}*0.92)"
    _add_analytic_sprite_emitter(
        sys_obj, "RadialWaveSparks", m_mote,
        burst_expr="56", life_expr=f"0.62+0.36*{S3}",
        spawn_pos_expr=p1_s, update_pos_expr=p1_u,
        size_spawn_expr=sz1, size_update_expr=sz1,
        color_spawn_expr=col1, color_update_expr=col1,
        rot_expr=f"{S2}*360.0", continuous=False, loop_dur="1.4",
    )

    # 2) AscensionStarPlume — vertical fountain of golden 4-point star-glints (dramatic on Finale!)
    r2 = f"(sqrt({S2})*{rad_safe}*((User.Kind>2.5)?0.85:0.95))"
    th2 = f"({S1}*6.2831853-Particles.Age*0.55)"
    z2 = f"(12.0+Particles.Age*(135.0+145.0*{S3})*((User.Kind>2.5)?1.95:((User.Kind>1.5)?1.25:0.85)))"
    p2_s = f"float3(cos({S1}*6.2831853)*{r2},sin({S1}*6.2831853)*{r2},12.0)"
    p2_u = f"float3(cos({th2})*{r2},sin({th2})*{r2},{z2})"
    sz2 = f"float2(9.0+11.0*{S4},9.0+11.0*{S4})*((User.Kind>2.5)?1.35:1.0)*(0.6+0.6*sin(Particles.NormalizedAge*3.14159))"
    col2 = f"float4(lerp({rgb_kind},float3(1.0,0.98,0.90),0.45),{env})"
    _add_analytic_sprite_emitter(
        sys_obj, "AscensionStarPlume", m_star,
        burst_expr="44", life_expr=f"0.78+0.55*{S4}",
        spawn_pos_expr=p2_s, update_pos_expr=p2_u,
        size_spawn_expr=sz2, size_update_expr=sz2,
        color_spawn_expr=col2, color_update_expr=col2,
        rot_expr=f"{S3}*90.0+Particles.Age*35.0", continuous=False, loop_dur="1.6",
    )

    sys_obj.set_editor_property("fixed_bounds", u.Box(min=u.Vector(-950, -950, -120), max=u.Vector(950, 950, 820)))
    EAL.set_metadata_tag(sys_obj, "SanctuaryDomainVFX.Revision", REVISION)
    save_asset(sys_obj)
    return sys_obj


def main():
    EAL.make_directory(DEST)
    tex_noise = u.load_asset(NOISE_TEX_PATH)
    tex_wisp = u.load_asset(WISP_TEX_PATH)
    if not tex_noise or not tex_wisp:
        raise RuntimeError(f"Missing shared noise/wisp textures: noise={bool(tex_noise)} wisp={bool(tex_wisp)}")

    tex_circle = import_magic_circle_texture()
    m_decal = build_magic_circle_decal_material(tex_circle)
    m_halo = build_floating_halo_material(tex_circle)
    m_curtain = build_light_curtain_material(tex_noise)
    m_shock = build_shockwave_material(tex_noise)
    m_finale = build_finale_beam_material(tex_noise)
    m_mote = build_particle_mote_material(tex_wisp)
    m_star = build_star_glint_material()
    ns_ambient = build_ambient_motes_system(m_mote, m_star)
    ns_pulse = build_pulse_burst_system(m_mote, m_star)

    all_paths = [
        f"{DEST}/T_SanctuaryDomainArcaneV3",
        f"{DEST}/M_Sanctuary_MagicCircleDecal",
        f"{DEST}/M_Sanctuary_FloatingHalo",
        f"{DEST}/M_Sanctuary_LightCurtain",
        f"{DEST}/M_Sanctuary_Shockwave",
        f"{DEST}/M_Sanctuary_FinaleBeam",
        f"{DEST}/M_Sanctuary_ParticleMote",
        f"{DEST}/M_Sanctuary_StarGlint",
        f"{DEST}/NS_Sanctuary_AmbientMotes",
        f"{DEST}/NS_Sanctuary_PulseBurst",
    ]
    saved = {}
    for ap in all_paths:
        dp = disk_path(ap)
        if not dp.is_file():
            raise RuntimeError(f"Missing saved uasset on disk: {dp}")
        saved[ap] = {"disk": str(dp), "bytes": dp.stat().st_size, "sha256": sha256(dp)}

    receipt = {
        "revision": REVISION,
        "saved_at": datetime.now().isoformat(),
        "dest": DEST,
        "source_png": {"disk": str(PNG_CIRCLE), "bytes": PNG_CIRCLE.stat().st_size, "sha256": sha256(PNG_CIRCLE)},
        "substrate_decal_coverage_verified": True,
        "eye_adaptation_inverse_all_emissive": True,
        "never_stream_magic_circle_2k": True,
        "saved_assets": saved,
        "runtime_tested": False,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("SANCTUARY_DOMAIN_VFX_ALL_DONE", str(RECEIPT_PATH), "count=", len(saved), flush=True)


if __name__ == "__main__":
    main()
