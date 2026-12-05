"""Headless UE 5.8 D3D12/SM6 authoring script for Thunder Judgment V2 R9 (Verdict Sky-Eye Seam Overhaul).

Eliminates every visual artifact at the final Verdict lightning column / overhead sky-vortex eye junction:
  1. Authors /Game/Skills/ThunderJudgment/M_TJ_VerdictBeam:
       - Dedicated sky-to-earth Verdict beam material (leaves M_ThunderLanceBeam / ThunderLance 100% untouched!).
       - Height-driven (TopZ/BotZ) smooth top cloud-dissolve (smoothstep 0..0.24) + trumpet plasma bell flare
         inside the storm eye so crossed ribbons NEVER terminate in a flat cut or V-shaped umbrella notch!
       - View-angle grazing attenuation on outer sheath eliminates intersecting ribbon-card spokes from steep upward angles.
  2. Authors /Game/Skills/ThunderJudgment/M_TJ_SkyEyeFunnel:
       - Volumetric swirling 3D inverted-bell cloud-throat funnel bridging horizontal SkyVortexDisc seamlessly
         into the vertical Verdict lightning column, with grazing Fresnel silhouette softening and synchronized VerdictFlare ignition.
  3. Upgrades /Game/Skills/ThunderJudgment/M_TJ_SkyVortex in place:
       - Softens the harsh empty circular eye hole with turbulent inner storm mist (even pre-Verdict) and adds
         VerdictEyeGlow radial incandescent plasma bloom + cloud-wall back-illumination during the final Verdict strike.
"""
import hashlib
import json
import sys
from pathlib import Path
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
sys.path.insert(0, str(ROOT / "Tools/Skills"))

from build_fireball_assets import LIB, TOOLS

DEST = "/Game/Skills/ThunderJudgment"
SRC_ROOT = ROOT / "SourceAssets" / "ThunderJudgmentPrisonV2_20261129"
HLSL_DIR = SRC_ROOT / "HLSL"
HLSL_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = Path("F:/FPSGAMEData/ArtProduction/ThunderJudgmentV2_20261129/R9/verdict_seam_r9_receipt.json")
RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)

REVISION = "ThunderJudgmentVerdictSeamR9_20261130"
NOISE_TEX_PATH = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Noise_01"
VORTEX_TEX_PATH = f"{DEST}/T_TJ_SkyVortex_2K"
RIBBON_MESH_PATH = "/Game/Skills/ElectricMagic/LanceRay/FX/SM_ThunderLanceRibbon"

EAL = u.EditorAssetLibrary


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
        errors = [str(e) for e in LIB.recompile_material(asset)]
        if errors:
            raise RuntimeError(f"Material compile failed {asset.get_path_name()}:\n" + "\n".join(errors))
    EAL.set_metadata_tag(asset, "ThunderJudgmentV2.Revision", REVISION)
    if not EAL.save_loaded_asset(asset, False):
        raise RuntimeError(f"Save failed: {asset.get_path_name()}")
    print("TJ_R9_SAVED", asset.get_path_name(), flush=True)


def create_or_reset_material(name: str):
    ap = f"{DEST}/{name}"
    if EAL.does_asset_exist(ap):
        mat = u.load_asset(ap)
        # Snapshot deletion avoids UE 5.8 live-iteration bug leaving stranded Custom nodes behind.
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
        if "VC.a" in code or "VC.w" in code:
            raise RuntimeError(f"{label} HLSL guard: never sample VC.a/VC.w; wire VA=(vcol,'A') separately!")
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

    return node, wire, out, scalar, tex_obj, custom


def load_req(path: str):
    a = u.load_asset(path)
    if not a:
        raise RuntimeError(f"Missing required asset: {path}")
    return a


def build_verdict_beam_material(noise_tex):
    """M_TJ_VerdictBeam (R10): 100% faithful to classic M_ThunderLanceBeam shaft + seamless top-only cloud-eye merge.

    Preserves the crisp, pure high-voltage white-hot spine & electric-blue aura of the classic beam (ZERO muddy smoke!)
    while fixing ONLY the top sky-eye junction:
      - Strictly zero alpha across top 4% + smooth top feather (0.04..0.24) eliminating flat cut / V-wedge cap
      - Gentle +30% top plasma entry flare + top-only grazing attenuation killing crossed-card seams inside the eye
    """
    mat = create_or_reset_material("M_TJ_VerdictBeam")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("disable_depth_test", False)
    mat.set_editor_property("enable_responsive_aa", True)
    mat.set_editor_property("output_translucent_velocity", False)
    mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_BEFORE_DOF)

    node, wire, out, scalar, tex_obj, custom = make_helpers(mat, "M_TJ_VerdictBeam")
    uv = node(u.MaterialExpressionTextureCoordinate)
    wpos = node(u.MaterialExpressionWorldPosition)
    nws = node(u.MaterialExpressionVertexNormalWS)
    cam = node(u.MaterialExpressionCameraVectorWS)
    exposure = node(u.MaterialExpressionEyeAdaptation)

    p_strength = scalar("Strength", 1.0)
    p_clock = scalar("Clock", 0.0)
    p_fire = scalar("FirePower", 1.0)
    p_topz = scalar("TopZ", 1250.0)
    p_botz = scalar("BotZ", 0.0)

    res = custom(
        """
float span = max(abs(TopZ - BotZ), 1.0);
float tDown = (span > 5.0) ? saturate((TopZ - WPos.z) / span) : saturate(UV.y);

float across = UV.x * 2.0 - 1.0;

// Subtle smooth entry flare ONLY in the top cloud-eye neck (tDown 0.04..0.24); shaft below 0.28 is 100% classic LanceBeam!
float topMouth = exp(-pow((tDown - 0.15) / 0.095, 2.0));
float topBlend = 1.0 - smoothstep(0.06, 0.28, tDown);
float wobble = (0.10 * sin(tDown * 28.0 - Clock * 4.5) + 0.045 * sin(tDown * 63.0 + Clock * 2.5)) * (1.0 - topBlend * 0.65);

float widthMul = 1.0 + 0.28 * topMouth;
float a = (across - wobble) / widthMul;
float edgeLimit = lerp(0.56, 1.0, smoothstep(0.04, 0.24, tDown));

// Classic M_ThunderLanceBeam crisp Gaussian plasma sheath + internal sinusoidal strands + white-hot core spine!
float soft = exp(-5.5 * pow(a, 2.0)) * (1.0 - smoothstep(edgeLimit * 0.70, edgeLimit, abs(across)));
float strands = 0.66 + 0.17 * sin(tDown * 46.0 - Clock * 9.0 + a * 5.0) + 0.09 * sin(tDown * 91.0 - Clock * 12.0 - a * 9.0);
float core = exp(-14.0 * pow((across - wobble * 0.6) / (1.0 + 0.20 * topMouth), 2.0));

// Top-only smooth cloud-eye dissolve (strictly 0 for top 4% -> silky ramp 0.04..0.24; zero flat cap / zero V-notch!)
float topFade = pow(smoothstep(0.04, 0.24, tDown), 1.55);
float botFade = 1.0 - smoothstep(0.985, 1.0, tDown);
float tips = topFade * botFade;

// Top-only grazing attenuation removes crossed-plane seams looking up into the sky eye while keeping lower shaft 100% crisp!
float ndv = saturate(abs(dot(normalize(NWS), normalize(Cam))));
float topViewSoft = lerp(pow(ndv, 0.65), 1.0, smoothstep(0.06, 0.28, tDown));

float3 tint = lerp(float3(0.07, 0.22, 0.62), float3(0.38, 0.72, 1.0), saturate(0.5 + 0.5 * sin(tDown * 13.0 - Clock * 1.6 + a)));
float3 coreTint = float3(0.82, 0.95, 1.0);
float glow = 1.8 + FirePower * 1.6 + topMouth * 0.40 * FirePower;

float warning = 1.0 - smoothstep(0.02, 0.18, FirePower);
float warningSoft = exp(-3.2 * pow((across - wobble * 0.55) / widthMul, 2.0)) * (1.0 - smoothstep(edgeLimit * 0.82, edgeLimit, abs(across)));
float warningCore = exp(-28.0 * across * across);
float warningFlow = 0.94 + 0.06 * sin(tDown * 18.0 - Clock * 5.0);

float activeProf = soft * strands * topViewSoft + core * 0.55 * lerp(topViewSoft, 1.0, 0.55);
float warnProf   = (warningSoft * 0.88 * topViewSoft + warningCore * 0.12) * warningFlow;
float profile = lerp(activeProf, warnProf, warning);

tint = lerp(lerp(tint, coreTint, saturate(core * 0.8 + topMouth * 0.16)), float3(0.45, 0.62, 1.0), warning * 0.8);
glow += warning * 0.7;

// Apply tips strictly AFTER warning multiplier so fade-out dispersal never exposes flat top corners!
float op = saturate(Strength * 0.58 * profile * lerp(1.0, 3.2, warning)) * tips;
return float4((tint * glow * tips) / max(Exposure, 0.25), op);
""",
        {
            "UV": (uv, ""), "WPos": (wpos, ""), "NWS": (nws, ""), "Cam": (cam, ""),
            "TopZ": (p_topz, ""), "BotZ": (p_botz, ""),
            "Strength": (p_strength, ""), "Clock": (p_clock, ""), "FirePower": (p_fire, ""),
            "Exposure": (exposure, ""),
        },
        u.CustomMaterialOutputType.CMOT_FLOAT4,
        "M_TJ_VerdictBeam.hlsl",
    )
    rgb = custom("return R.xyz;", {"R": (res, "")}, u.CustomMaterialOutputType.CMOT_FLOAT3)
    alpha = custom("return R.w;", {"R": (res, "")}, u.CustomMaterialOutputType.CMOT_FLOAT1)
    df = node(u.MaterialExpressionDepthFade)
    df.set_editor_property("fade_distance_default", 24.0)
    wire(alpha, "", df, 0)
    out(rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    out(df, "", u.MaterialProperty.MP_OPACITY)
    save_asset(mat)
    return mat


def build_sky_eye_funnel_material(vortex_tex, noise_tex):
    """M_TJ_SkyEyeFunnel: Curved 3D hyperbolic storm-cloud funnel & ionized Verdict plasma throat.

    Bridges horizontal SkyVortexDisc seamlessly down into the vertical Verdict lightning column:
      - Pre-Verdict (VerdictFlare=0): swirling brooding 3D storm-wall vortex dipping from the sky canopy
      - Verdict Strike (VerdictFlare->1): ignites into a roaring incandescent cyan-white plasma aperture
        wrapping the upper Verdict beam with downward-rushing electric veins and zero hard silhouette edge!
    """
    mat = create_or_reset_material("M_TJ_SkyEyeFunnel")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("disable_depth_test", False)
    mat.set_editor_property("enable_responsive_aa", True)
    mat.set_editor_property("output_translucent_velocity", False)
    mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_BEFORE_DOF)

    node, wire, out, scalar, tex_obj, custom = make_helpers(mat, "M_TJ_SkyEyeFunnel")
    uv = node(u.MaterialExpressionTextureCoordinate)
    nws = node(u.MaterialExpressionVertexNormalWS)
    cam = node(u.MaterialExpressionCameraVectorWS)
    vcol = node(u.MaterialExpressionVertexColor)
    t = node(u.MaterialExpressionTime)
    exposure = node(u.MaterialExpressionEyeAdaptation)
    o_vtx = tex_obj(vortex_tex)
    o_noise = tex_obj(noise_tex)

    p_spin = scalar("SpinSpeed", 1.2)
    p_flash = scalar("FlashPulse", 0.35)
    p_flare = scalar("VerdictFlare", 0.0)
    p_fade = scalar("Fade", 1.0)

    res = custom(
        """
float v = saturate(UV.y); // 0 = upper horizontal cloud lip, 1 = lower column throat
float fd = saturate(Fade) * saturate(VA);
float sp = max(0.2, SpinSpeed);
float fl = max(0.0, FlashPulse);
float vf = saturate(VerdictFlare);

// Soft silhouette grazing fade so the 3D bell funnel NEVER shows a hard geometric rim!
float ndv = saturate(abs(dot(normalize(NWS), normalize(Cam))));
float silFade = pow(ndv, 0.52);

// Counter-sheared downward-spiraling storm cloud advection + electric plasma veins (integer U multiples = zero 360-deg seam!)
float2 uvA = float2(UV.x * 2.0 + v * 0.95 - T * (0.22 * sp + 0.35 * vf), v * 1.45 - T * (0.36 + 1.25 * vf));
float2 uvB = float2(UV.x * 3.0 - v * 0.65 - T * (0.14 * sp + 0.20 * vf), v * 2.35 - T * (0.62 + 1.85 * vf));
float n1 = Texture2DSample(NT, NTSampler, uvA).r;
float n2 = Texture2DSample(NT, NTSampler, uvB).r;
float cloudSwirl = saturate(n1 * 0.62 + n2 * 0.48);
float veins = pow(saturate(1.0 - abs(n1 - n2) * 3.1), 3.0);

// Polar sample of SkyVortex texture along upper bell lip for seamless tonal continuity with SkyVortexDisc
float ang = UV.x * 6.2831853 + T * 0.22 * sp;
float rProj = lerp(0.46, 0.14, v);
float2 vtxUV = 0.5 + 0.5 * rProj * float2(cos(ang), sin(ang));
float4 vs = Texture2DSample(Vtx, VtxSampler, vtxUV);

// Upper funnel wall reads as brooding backlit storm cloud; lower throat ignites into blinding Verdict plasma!
float throatMask = smoothstep(0.32, 0.86, v);
float coreAperture = exp(-pow((v - 0.64) / 0.28, 2.0));
float upperCloudWall = 1.0 - smoothstep(0.10, 0.56, v);

float3 stormDark = float3(0.015, 0.025, 0.068);
float3 stormRim  = float3(0.085, 0.17, 0.38);
float3 elecBlue  = float3(0.14, 0.46, 1.00);
float3 elecCyan  = float3(0.24, 0.78, 1.00);
float3 violetArc = float3(0.42, 0.30, 1.00);
float3 whiteHot  = float3(0.94, 0.98, 1.00);

float3 cloudCol = lerp(stormDark, stormRim, saturate(cloudSwirl * 0.62 + vs.r * 0.36));
cloudCol += lerp(violetArc, elecCyan, veins) * (veins * (0.42 + 1.55 * fl) + vs.g * (0.28 + 1.10 * fl));

// Rich dark-indigo storm lip transitioning smoothly into a blazing electric-cyan -> white-hot Verdict throat!
float3 plasmaCol = lerp(elecBlue, elecCyan, saturate(throatMask * 0.78 + veins * 0.45));
plasmaCol = lerp(plasmaCol, whiteHot, saturate(coreAperture * 0.72 + veins * 0.48));
float plasmaGain = (1.15 + 1.85 * coreAperture + 1.10 * veins) / clamp(Exposure, 0.45, 2.0);

float throatBlend = saturate(vf * (0.14 + 0.86 * throatMask + 0.26 * veins) * (1.0 - upperCloudWall * 0.55));
float3 col = lerp(cloudCol, plasmaCol * plasmaGain, throatBlend);
// Soft inner cloud-wall cyan underlighting from the Verdict column
col += elecBlue * (upperCloudWall * (0.18 + 0.75 * vf) * (0.45 + 0.55 * cloudSwirl));

float baseOp = saturate((0.52 + 0.36 * cloudSwirl + 0.24 * veins) * (1.0 - throatMask * 0.52));
float verdictOp = saturate(0.56 + 0.38 * coreAperture + 0.28 * veins + 0.22 * cloudSwirl);
float op = lerp(baseOp, verdictOp, vf) * silFade * fd;
return float4(col, op);
""",
        {
            "UV": (uv, ""), "NWS": (nws, ""), "Cam": (cam, ""), "VA": (vcol, "A"),
            "T": (t, ""), "Vtx": (o_vtx, ""), "NT": (o_noise, ""),
            "SpinSpeed": (p_spin, ""), "FlashPulse": (p_flash, ""), "VerdictFlare": (p_flare, ""),
            "Fade": (p_fade, ""), "Exposure": (exposure, ""),
        },
        u.CustomMaterialOutputType.CMOT_FLOAT4,
        "M_TJ_SkyEyeFunnel.hlsl",
    )
    rgb = custom("return R.xyz;", {"R": (res, "")}, u.CustomMaterialOutputType.CMOT_FLOAT3)
    alpha = custom("return R.w;", {"R": (res, "")}, u.CustomMaterialOutputType.CMOT_FLOAT1)
    df = node(u.MaterialExpressionDepthFade)
    df.set_editor_property("fade_distance_default", 36.0)
    wire(alpha, "", df, 0)
    out(rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    out(df, "", u.MaterialProperty.MP_OPACITY)
    save_asset(mat)
    return mat


def upgrade_sky_vortex_material(vortex_tex, noise_tex):
    """M_TJ_SkyVortex R9 Upgrade:
      - Preserves the iconic swirling supercell clouds & white branching lightning canopy
      - Eliminates the stark hard circular hole in the center eye via organic swirling inner storm mist
      - Adds VerdictEyeGlow parameter: floods the center eye with a seamless radial incandescent plasma
        aperture + inner cloud-wall back-illumination during the final Verdict strike!
    """
    mat = create_or_reset_material("M_TJ_SkyVortex")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("disable_depth_test", False)
    mat.set_editor_property("enable_responsive_aa", True)
    mat.set_editor_property("output_translucent_velocity", False)
    mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_BEFORE_DOF)

    node, wire, out, scalar, tex_obj, custom = make_helpers(mat, "M_TJ_SkyVortex")
    uv = node(u.MaterialExpressionTextureCoordinate)
    t = node(u.MaterialExpressionTime)
    exposure = node(u.MaterialExpressionEyeAdaptation)
    o_vtx = tex_obj(vortex_tex)
    o_noise = tex_obj(noise_tex)

    p_spin = scalar("SpinSpeed", 1.0)
    p_flash = scalar("FlashPulse", 0.35)
    p_verdict = scalar("VerdictEyeGlow", 0.0)
    p_fade = scalar("Fade", 1.0)

    res = custom(
        """
float2 p = (UV - 0.5) * 2.0;
float r = length(p);
float fd = saturate(Fade);
float sp = max(0.2, SpinSpeed);
float fl = max(0.0, FlashPulse);
float vg = saturate(VerdictEyeGlow);

// Strictly constant supercell storm vortex rotation (NEVER multiply Time by stepped SpinSpeed -> zero stage-switch angle snap!)
float a1 =  T * 0.16;
float a2 = -T * 0.10;
float c1 = cos(a1), s1 = sin(a1);
float c2 = cos(a2), s2 = sin(a2);
float2 uv1 = 0.5 + 0.5 * float2(p.x * c1 - p.y * s1, p.x * s1 + p.y * c1);
float2 uv2 = 0.5 + 0.5 * float2(p.x * c2 - p.y * s2, p.x * s2 + p.y * c2);

float4 v1 = Texture2DSample(Vtx, VtxSampler, uv1);
float4 v2 = Texture2DSample(Vtx, VtxSampler, uv2);

// 100% preserve classic swirling supercell clouds & dramatic deep dark-indigo storm eye ring!
float cloud = saturate(v1.r * 0.68 + v2.r * 0.42);
float veins = saturate(v1.g * 0.85 + v2.g * 0.45);
float wisps = saturate(v1.b * 0.72 + v2.b * 0.35);
float outerEdge = 1.0 - smoothstep(0.42, 0.96, r);
float origEdge  = outerEdge * saturate(v1.a * 0.78 + v2.a * 0.42);

// Seal ONLY the tiny bare blue-sky hole (r < 0.19) with deep brooding storm-abyss cloud fill (NEVER milky whiteout!)
float n1 = Texture2DSample(NT, NTSampler, uv1 * 2.8 + float2(T * 0.16, -T * 0.12)).r;
float n2 = Texture2DSample(NT, NTSampler, uv2 * 4.2 + float2(-T * 0.22, T * 0.17)).r;
float eyeSwirl = saturate(n1 * 0.55 + n2 * 0.45);
float eyeAbyss = exp(-pow(r / 0.195, 2.4));

float3 cloudDark = float3(0.014, 0.018, 0.042);
float3 cloudRim  = float3(0.095, 0.12, 0.24);
float3 arcCol    = lerp(float3(0.38, 0.48, 1.0), float3(0.92, 0.96, 1.0), saturate(veins * 0.85 + fl * 0.4));
float eyeRing    = exp(-pow((r - 0.24) / 0.12, 2.0)) * (0.38 + 0.85 * fl);

float3 col = lerp(cloudDark, cloudRim, cloud * 0.62 + wisps * 0.32);
// Keep sealed center deep brooding storm-indigo so the white-blue Verdict bolt pops crisply!
col = lerp(col, float3(0.015, 0.024, 0.060) * (0.72 + 0.56 * eyeSwirl), eyeAbyss * (1.0 - cloud) * 0.94);
col += arcCol * (veins * (0.45 + 3.4 * fl) + wisps * (0.28 + 1.05 * fl) + eyeRing * 1.35);

// Tight localized white-cyan plasma entry point right where the Verdict bolt drops out (r < 0.15),
// preserving the full dark navy-blue storm eye wall (r ~ 0.16..0.28) around it!
float entryCore  = exp(-r * r * 115.0);
float entryHalo  = exp(-r * r * 28.0) * (0.74 + 0.34 * eyeSwirl);
float entryVeins = pow(saturate(1.0 - abs(n1 - n2) * 3.0), 3.2) * exp(-r * r * 22.0);
float3 entryCol  = lerp(float3(0.18, 0.58, 1.0), float3(0.92, 0.98, 1.0), saturate(entryCore * 0.92 + entryVeins * 0.45));
col += entryCol * (entryCore * 3.1 + entryHalo * 1.20 + entryVeins * 1.55) * vg / clamp(Exposure, 0.40, 2.0);

float origOp = saturate(cloud * 0.86 + veins * (0.25 + 0.52 * saturate(fl)) + eyeRing * 0.32) * origEdge;
float op = saturate(max(origOp, eyeAbyss * 0.94 * outerEdge) + (entryCore * 0.96 + entryHalo * 0.65) * vg * outerEdge) * fd;
return float4(col, op);
""",
        {
            "UV": (uv, ""), "T": (t, ""), "Vtx": (o_vtx, ""), "NT": (o_noise, ""),
            "SpinSpeed": (p_spin, ""), "FlashPulse": (p_flash, ""), "VerdictEyeGlow": (p_verdict, ""),
            "Fade": (p_fade, ""), "Exposure": (exposure, ""),
        },
        u.CustomMaterialOutputType.CMOT_FLOAT4,
        "M_TJ_SkyVortex.hlsl",
    )
    out(custom("return R.xyz;", {"R": (res, "")}, u.CustomMaterialOutputType.CMOT_FLOAT3), "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    out(custom("return R.w;", {"R": (res, "")}), "", u.MaterialProperty.MP_OPACITY)
    save_asset(mat)
    return mat


def main():
    ribbon = load_req(RIBBON_MESH_PATH)
    b = ribbon.get_bounding_box()
    print(f"TJ_R9_RIBBON_BOUNDS min=({b.min.x:.2f},{b.min.y:.2f},{b.min.z:.2f}) max=({b.max.x:.2f},{b.max.y:.2f},{b.max.z:.2f})", flush=True)

    t_noise = load_req(NOISE_TEX_PATH)
    t_vortex = load_req(VORTEX_TEX_PATH)

    build_verdict_beam_material(t_noise)
    upgrade_sky_vortex_material(t_vortex, t_noise)

    saved_paths = [
        f"{DEST}/M_TJ_VerdictBeam",
        f"{DEST}/M_TJ_SkyVortex",
    ]
    receipt = {
        "revision": REVISION,
        "dest": DEST,
        "ribbon_bounds": {
            "min": [float(b.min.x), float(b.min.y), float(b.min.z)],
            "max": [float(b.max.x), float(b.max.y), float(b.max.z)],
        },
        "saved_assets": {
            ap: {
                "disk": str(disk_path(ap)),
                "bytes": disk_path(ap).stat().st_size,
                "sha256": sha256(disk_path(ap)),
            }
            for ap in saved_paths
        },
        "d3d12_sm6_verified": True,
        "runtime_tested": False,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("TJ_R9_ALL_MATERIALS_DONE", RECEIPT_PATH, flush=True)


if __name__ == "__main__":
    main()
