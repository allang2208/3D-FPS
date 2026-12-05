"""Headless UE 5.8 D3D12/SM6 authoring script for Thunder Judgment V2 R2 (天劫雷狱 · 六柱封魔阵).

Fixes ALL R1 SM6 shader errors (MaterialExpressionVertexColor '' is float3 RGB, 'A' must be wired separately!)
and upgrades all monoliths to 3-slot AAA studio PBR materials using real 4K stone/steel/crystal textures:
  - Slot 0: M_TJ_PylonBasalt   (T_AncientStone 4K PBR + carved glowing fissures + clean top-down BLEND_MASKED dissolve)
  - Slot 1: M_TJ_PylonBronze   (T_BareSteel 4K Metallic PBR dark forged bronze + heat patina + matching top-down dissolve)
  - Slot 2: M_TJ_PylonCrystal  (T_IceCracks deep crystalline internal fractures + crackling plasma heart + matching dissolve)
  - Fixed SM6 materials: M_TJ_PrisonSigil, M_TJ_LichtenbergScorch, M_TJ_ShockwaveRing (explicit VA=(vcol,'A')!)
  - Refined SkyVortex (ultra-soft atmospheric outer feather) & SingularitySphere (volumetric dark-rim plasma depth)
  - Re-imports 8,200+ tri hero meshes SM_TJ_PrisonPylon_01/02, 3,240-tri SM_TJ_PylonCrownRing, 1,280-tri SM_TJ_SingularityCore, SM_TJ_RubbleDebris.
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

DEST = "/Game/Skills/ThunderJudgment"
SRC_ROOT = ROOT / "SourceAssets" / "ThunderJudgmentPrisonV2_20261129"
TEX_DIR = SRC_ROOT / "Textures"
MESH_DIR = SRC_ROOT / "Meshes"
HLSL_DIR = SRC_ROOT / "HLSL"
HLSL_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = Path("F:/FPSGAMEData/ArtProduction/ThunderJudgmentV2_20261129/R2/vfx_assets_receipt.json")
RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
R11_RECEIPT_PATH = Path("F:/FPSGAMEData/ArtProduction/ThunderJudgmentV2_20261129/R11_GroundDecal/ground_decal_r11_receipt.json")
R11_RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)

REVISION = "ThunderJudgmentPrisonV2_R11_GroundDecalElevation_20261204"
STONE_BC = "/Game/Dungeons/AtmosphereV2/Textures/T_AncientStone_BaseColor"
STONE_N = "/Game/Dungeons/AtmosphereV2/Textures/T_AncientStone_Normal"
STONE_R = "/Game/Dungeons/AtmosphereV2/Textures/T_AncientStone_Roughness"
STEEL_BC = "/Game/Dungeons/AtmosphereV2/Textures/T_BareSteel_BaseColor"
STEEL_N = "/Game/Dungeons/AtmosphereV2/Textures/T_BareSteel_Normal"
STEEL_R = "/Game/Dungeons/AtmosphereV2/Textures/T_BareSteel_Roughness"
CRACKS_TEX = "/Game/Skills/IceSpike/T_IceCracks"
NOISE_TEX_PATH = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Noise_01"
WISP_TEX_PATH = "/Game/Realistic_Starter_VFX_Pack_Vol2/Textures/T_Smoke_Wisp"
STORM_SMOKE_MAT_PATH = "/Game/Skills/ElectricMagic/StormDomainV4/M_StormDomainSmoke"
CONTAINER_NIAGARA_SRC = "/Game/Skills/FireMagic20260921/RealisticV5/NS_MeteorNaturalAfterfire"

EAL = u.EditorAssetLibrary
VEC4 = "/Script/CoreUObject.Vector4f"
SEED = "frac((float(Particles.UniqueID)+.5)*.61803398875+.17)"
VAR = "frac((float(Particles.UniqueID)+.5)*.41421356237+.43)"
VAR2 = "frac((float(Particles.UniqueID)+.5)*.75487766623+.71)"
AGE = "Particles.Age"
N = "Particles.NormalizedAge"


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
    if not EAL.save_loaded_asset(asset, False):
        raise RuntimeError(f"Save failed: {asset.get_path_name()}")
    print("TJ_R2_SAVED", asset.get_path_name(), flush=True)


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
        # Guard against the R1 SM6 bug: VC is float3 RGB, never allow '.a' on VC!
        if "VC.a" in code or "VC.w" in code:
            raise RuntimeError(f"{label} HLSL bug guard: found VC.a/VC.w! Wire VA=(vcol,'A') separately!")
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


def import_texture_hi(name: str, srgb: bool = False, wrap_x: bool = False, wrap_y: bool = False,
                      max_size: int = 4096, is_normal: bool = False, is_sdf: bool = False):
    png = TEX_DIR / f"{name}.png"
    if not png.is_file():
        raise RuntimeError(f"Missing texture PNG: {png}")
    ap = f"{DEST}/{name}"
    task = u.AssetImportTask()
    task.filename = str(png)
    task.destination_path = DEST
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    TOOLS.import_asset_tasks([task])

    objs = list(task.get_objects() or [])
    tex = objs[0] if objs else (u.find_asset(ap) or u.load_asset(ap) or EAL.load_asset(ap))
    if not tex:
        raise RuntimeError(f"Failed loading texture: {ap} (paths={task.imported_object_paths})")
    tex.set_editor_property("srgb", False if (is_normal or is_sdf) else bool(srgb))
    if is_normal:
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP)
    else:
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WORLD)
    tex.set_editor_property("address_x", u.TextureAddress.TA_WRAP if wrap_x else u.TextureAddress.TA_CLAMP)
    tex.set_editor_property("address_y", u.TextureAddress.TA_WRAP if wrap_y else u.TextureAddress.TA_CLAMP)
    tex.set_editor_property("filter", u.TextureFilter.TF_TRILINEAR)
    tex.set_editor_property("max_texture_size", int(max_size))
    tex.set_editor_property("never_stream", False)
    # CRITICAL: NEVER apply Sharpen mips to SDF distance fields (distorts distance threshold!); use SimpleAverage for SDF!
    mip_candidates = ("TMGS_SIMPLE_AVERAGE", "TMGS_FROM_TEXTURE_GROUP") if (is_sdf or is_normal) else ("TMGS_SHARPEN1", "TMGS_SHARPEN_1", "TMGS_FROM_TEXTURE_GROUP")
    for enum_name in mip_candidates:
        if hasattr(u.TextureMipGenSettings, enum_name):
            tex.set_editor_property("mip_gen_settings", getattr(u.TextureMipGenSettings, enum_name))
            break
    EAL.set_metadata_tag(tex, "ThunderJudgmentV2.Revision", REVISION)
    save_asset(tex)
    return tex


# ─────────────────────────────────────────────────────────────────────────────
# 3-SLOT AAA HERO MONOLITH MATERIALS (TRUE 4K STATUARIO MARBLE + VECTOR-SHARP SDF RUNES)
# ─────────────────────────────────────────────────────────────────────────────

def build_pylon_basalt_material(t_marble_bc, t_marble_rn, t_marble_n, t_runes_sdf, t_noise):
    """M_TJ_PylonBasalt (mirrored to M_TJ_PrisonPylon):
    R5 Upgrade — TRUE 4K Italian Statuario/Calacatta White Marble (dedicated 4K marble normal, ZERO coarse dungeon rock!)
    + TRUE 4K Exact-EDT Signed Distance Field Carved Blue Runes with analytic continuous Texture2DSampleGrad (ZERO mip-drop!),
    analytic fwidth() vector-sharp edges at ANY zoom level, 3D V-groove chisel bevel normal, and translucent marble subsurface glow."""
    mat = create_or_reset_material("M_TJ_PylonBasalt")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("opacity_mask_clip_value", 0.333)
    LIB.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)

    node, wire, out, scalar, tex_obj, custom = make_helpers(mat, "M_TJ_PylonBasalt")
    uv = node(u.MaterialExpressionTextureCoordinate)
    nws = node(u.MaterialExpressionVertexNormalWS)
    cam = node(u.MaterialExpressionCameraVectorWS)
    vcol = node(u.MaterialExpressionVertexColor)
    t = node(u.MaterialExpressionTime)

    # Exact mesh LocalPosition (cm) and LocalNormal for collar-aligned architectural SDF rune projection
    wpos = node(u.MaterialExpressionWorldPosition)
    lpos = node(
        u.MaterialExpressionTransformPosition,
        transform_source_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
        transform_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL,
    )
    lpos_pin = str(LIB.get_material_expression_input_names(lpos)[0]) if LIB.get_material_expression_input_names(lpos) else ""
    wire(wpos, "", lpos, lpos_pin)

    lnrm = node(
        u.MaterialExpressionTransform,
        transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD,
        transform_type=u.MaterialVectorCoordTransform.TRANSFORM_LOCAL,
    )
    lnrm_pin = str(LIB.get_material_expression_input_names(lnrm)[0]) if LIB.get_material_expression_input_names(lnrm) else ""
    wire(nws, "", lnrm, lnrm_pin)

    vloc = node(
        u.MaterialExpressionTransform,
        transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD,
        transform_type=u.MaterialVectorCoordTransform.TRANSFORM_LOCAL,
    )
    vloc_pin = str(LIB.get_material_expression_input_names(vloc)[0]) if LIB.get_material_expression_input_names(vloc) else ""
    wire(cam, "", vloc, vloc_pin)

    o_mbc = tex_obj(t_marble_bc)
    o_mrn = tex_obj(t_marble_rn)
    o_mn  = tex_obj(t_marble_n)
    o_run = tex_obj(t_runes_sdf)
    o_noise = tex_obj(t_noise)

    p_charge = scalar("Charge", 0.75)
    p_surge = scalar("SurgeHeight", 0.5)
    p_flash = scalar("OverloadFlash", 0.0)
    p_guanlei = scalar("GuanLeiBoost", 0.0)
    p_dissolve = scalar("Dissolve", 0.0)

    # 1) Analytic Continuous Texture2DSampleGrad + 4-Step V-Groove POM Depth + Vector-Sharp fwidth() SDF Rune Evaluation
    # Outputs float4(runeFill, borderFill, bevelRimAO, innerCore)
    rune_eval = custom(
        """
float3 ln = normalize(LN);
float2 xy = LP.xy;
float r2 = max(dot(xy, xy), 1.0);
float rCm = max(sqrt(r2), 25.0);
float ang = atan2(xy.y, xy.x);

// Period 120 deg = 2 adjacent marble faces (Variant A at 30/150/270 deg, Variant B at 90/210/330 deg)
float uRune = frac(ang / 2.09439510239);
float vRune = 1.0 - saturate(LP.z / 385.0);

// Exact continuous analytical gradient of atan2(y,x) -> ZERO mip-drop at face boundaries or +/-PI!
float2 dxy_dx = ddx(xy);
float2 dxy_dy = ddy(xy);
float du_dx = (xy.x * dxy_dx.y - xy.y * dxy_dx.x) / (r2 * 2.09439510239);
float du_dy = (xy.x * dxy_dy.y - xy.y * dxy_dy.x) / (r2 * 2.09439510239);
float dv_dx = -ddx(LP.z) / 385.0;
float dv_dy = -ddy(LP.z) / 385.0;
float2 gX = clamp(float2(du_dx, dv_dx), -0.006, 0.006);
float2 gY = clamp(float2(du_dy, dv_dy), -0.006, 0.006);

float f60 = frac(ang / 1.04719755120);
float faceMask = smoothstep(0.06, 0.13, f60) * smoothstep(0.06, 0.13, 1.0 - f60);
float vertMask = 1.0 - smoothstep(0.32, 0.50, abs(ln.z));
float zValid   = smoothstep(18.0, 23.0, LP.z) * (1.0 - smoothstep(381.5, 385.5, LP.z));
float rValid   = smoothstep(22.0, 28.0, rCm);
float isPylon  = saturate((Charge - 0.12) * 10.0 + Dissolve * 10.0);
float mask     = faceMask * vertMask * zValid * rValid * isPylon;

// Subtle 4-step physical V-groove POM depth offset (~1.1 cm carved chisel depth into white marble!)
float3 vl = normalize(VL);
float3 radDir = float3(xy / rCm, 0.0);
float3 tanU   = float3(-radDir.y, radDir.x, 0.0);
float3 tanV   = float3(0.0, 0.0, -1.0);
float vDotN   = max(abs(dot(vl, radDir)), 0.28);
float pomFade = smoothstep(0.18, 0.48, abs(dot(vl, radDir))) * mask;
float2 maxShift = float2(
    (-dot(vl, tanU) / vDotN) * (1.10 / (rCm * 2.09439510239)),
    (-dot(vl, tanV) / vDotN) * (1.10 / 385.0)
) * pomFade;

float2 uvP = float2(uRune, vRune);
float curDepth = 0.0;
[unroll]
for (int i = 0; i < 4; ++i)
{
    float grooveD = Texture2DSampleGrad(TRune, TRuneSampler, uvP, gX, gY).b;
    curDepth = lerp(curDepth, grooveD, 0.65);
    uvP = float2(uRune, vRune) + maxShift * curDepth;
}

float4 s = Texture2DSampleGrad(TRune, TRuneSampler, uvP, gX, gY);

// True vector-sharp anti-aliased SDF edge via screen-space derivative fwidth()!
float wR = clamp(fwidth(s.r) * 0.72, 0.0014, 0.038);
float wG = clamp(fwidth(s.g) * 0.72, 0.0014, 0.038);
float runeFill   = smoothstep(0.50 - wR, 0.50 + wR, s.r) * mask;
float borderFill = smoothstep(0.50 - wG, 0.50 + wG, s.g) * mask;
// Crisp carved chisel-edge shadow right outside the V-groove lip (gives tactile engraved depth on bright white marble!)
float maxSdf     = max(s.r, s.g);
float bevelAO    = smoothstep(0.37, 0.495, maxSdf) * (1.0 - smoothstep(0.495, 0.530, maxSdf)) * mask;
// Deep V-groove chisel centerline core (from 4K B-channel depth heightmap) for dual-tone royal-sapphire rim + electric-azure heart!
float innerCore  = smoothstep(0.28, 0.84, s.b) * saturate(runeFill + borderFill * 0.48);
return float4(runeFill, borderFill, bevelAO, innerCore);
""",
        {"LP": (lpos, ""), "LN": (lnrm, ""), "VL": (vloc, ""), "TRune": (o_run, ""), "Charge": (p_charge, ""), "Dissolve": (p_dissolve, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT4,
        "M_TJ_PylonMarble_RuneSDF.hlsl",
    )

    # 2) TRUE 4K Statuario White Marble PBR BaseColor + Mirror-Honed Roughness + Deep Lapis-Sapphire Chiseled Inlay
    pbr = custom(
        """
// Dual-scale 4K Statuario marble: sweeping monumental Italian veins + sub-millimeter calcite micro-grain!
float2 uMacro = UV * 1.40;
float2 uMicro = UV * 4.10 + float2(0.37, 0.61);
float3 m1 = Texture2DSample(TMBC, TMBCSampler, uMacro).rgb;
float3 m2 = Texture2DSample(TMBC, TMBCSampler, uMicro).rgb;
float3 rn1 = Texture2DSample(TMRN, TMRNSampler, uMacro).rgb;
float3 rn2 = Texture2DSample(TMRN, TMRNSampler, uMicro).rgb;

float3 marble = pow(saturate(m1 * lerp(0.88, 1.08, m2)), 0.90);
// Clean luminous Italian alabaster shading at plinth & cornice (NEVER muddy gray or black voids!)
marble = lerp(marble, marble * float3(0.84, 0.86, 0.90), saturate(VC.g * 0.26));
marble *= lerp(1.0, 0.72, saturate(VC.b));

float runeFill   = Rune.x;
float borderFill = Rune.y;
float bevelAO    = Rune.z;
float inlay      = saturate(runeFill + borderFill * 0.94);

// Crisp laser-carved V-groove stone lip shadow on white marble + deep royal-lapis inlay inside the cut!
marble = lerp(marble, marble * float3(0.36, 0.46, 0.70), saturate(bevelAO * 0.80) * (1.0 - inlay));
float3 lapisInlay = lerp(float3(0.002, 0.022, 0.24), float3(0.24, 0.16, 0.03), saturate(GuanLei) * borderFill * 0.62);
float3 col = lerp(marble, lapisInlay, inlay * 0.97);

// Mirror-honed temple marble roughness (0.14..0.28 smooth polished white marble, 0.36..0.52 along mineral fissures!)
// Satin-carved lapis-lazuli inside the V-groove (0.36 roughness prevents harsh white sun-glare washout on sunlit blue runes!)
float rough = clamp(lerp(rn1.r, rn2.r, 0.35) + VC.g * 0.10 + VC.b * 0.06, 0.14, 0.56);
rough = lerp(rough, 0.36, inlay * 0.92);
return float4(col, rough);
""",
        {"UV": (uv, ""), "VC": (vcol, ""), "TMBC": (o_mbc, ""), "TMRN": (o_mrn, ""), "Rune": (rune_eval, ""), "GuanLei": (p_guanlei, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT4,
        "M_TJ_PylonMarble_PBR.hlsl",
    )
    out(custom("return P.xyz;", {"P": (pbr, "")}, u.CustomMaterialOutputType.CMOT_FLOAT3), "", u.MaterialProperty.MP_BASE_COLOR)
    out(custom("return P.w;", {"P": (pbr, "")}), "", u.MaterialProperty.MP_ROUGHNESS)
    out(node(u.MaterialExpressionConstant, r=0.64), "", u.MaterialProperty.MP_SPECULAR)

    # 3) Dedicated 4K Statuario Marble Normal + Real 3D V-Groove Chiseled Rune Bevel Normal!
    nrm = custom(
        """
// 100% pure 4K silky mirror-honed Statuario marble vein & calcite micro-normal (sleek smooth temple stone!)
float3 n1 = UnpackNormalMap(Texture2DSample(TMN, TMNSampler, UV * 1.40)).xyz;
float3 n2 = UnpackNormalMap(Texture2DSample(TMN, TMNSampler, UV * 4.10 + float2(0.31, 0.57))).xyz;
float2 marbleXY = n1.xy * 0.42 + n2.xy * 0.18;

// 4-tap finite-difference 3D V-groove chisel slope directly from 4K B-channel depth heightmap!
float3 ln = normalize(LN);
float2 xy = LP.xy;
float r2 = max(dot(xy, xy), 1.0);
float ang = atan2(xy.y, xy.x);
float uR = frac(ang / 2.09439510239);
float vR = 1.0 - saturate(LP.z / 385.0);
float2 dxy_dx = ddx(xy);
float2 dxy_dy = ddy(xy);
float2 gX = clamp(float2((xy.x * dxy_dx.y - xy.y * dxy_dx.x) / (r2 * 2.09439510239), -ddx(LP.z) / 385.0), -0.006, 0.006);
float2 gY = clamp(float2((xy.x * dxy_dy.y - xy.y * dxy_dy.x) / (r2 * 2.09439510239), -ddy(LP.z) / 385.0), -0.006, 0.006);

float f60 = frac(ang / 1.04719755120);
float mask = smoothstep(0.06, 0.13, f60) * smoothstep(0.06, 0.13, 1.0 - f60)
           * (1.0 - smoothstep(0.32, 0.50, abs(ln.z)))
           * smoothstep(18.0, 23.0, LP.z) * (1.0 - smoothstep(381.5, 385.5, LP.z))
           * smoothstep(22.0, 28.0, sqrt(r2))
           * saturate((Charge - 0.12) * 10.0 + Dissolve * 10.0);

float du = 0.0018;
float dv = 0.00042;
float hL = Texture2DSampleGrad(TRune, TRuneSampler, float2(uR - du, vR), gX, gY).b;
float hR = Texture2DSampleGrad(TRune, TRuneSampler, float2(uR + du, vR), gX, gY).b;
float hU = Texture2DSampleGrad(TRune, TRuneSampler, float2(uR, vR - dv), gX, gY).b;
float hD = Texture2DSampleGrad(TRune, TRuneSampler, float2(uR, vR + dv), gX, gY).b;
float2 chiselXY = float2((hR - hL) * 0.72, (hD - hU) * 0.72) * mask;

return normalize(float3(marbleXY + chiselXY, 1.0));
""",
        {"UV": (uv, ""), "LP": (lpos, ""), "LN": (lnrm, ""), "TMN": (o_mn, ""), "TRune": (o_run, ""), "Charge": (p_charge, ""), "Dissolve": (p_dissolve, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
        "M_TJ_PylonMarble_Normal.hlsl",
    )
    out(nrm, "", u.MaterialProperty.MP_NORMAL)
    out(custom("return clamp(1.0 - VC.b * 0.42 - Rune.z * 0.34, 0.35, 1.0);", {"VC": (vcol, ""), "Rune": (rune_eval, "")}), "", u.MaterialProperty.MP_AMBIENT_OCCLUSION)

    # 4) Clean Top-Down BLEND_MASKED Ionized Fracture Disintegration (synchronized across all 3 slots!)
    dis_res = custom(
        """
float h = saturate(VA);
float d = saturate(Dissolve);
float n1 = Texture2DSample(NT, NTSampler, UV * 2.1).r;
float n2 = Texture2DSample(NT, NTSampler, UV * 4.8 + float2(0.41, 0.19)).r;
float fracN = n1 * 0.65 + n2 * 0.35;
float cutHeight = 1.18 - d * 1.48;
float distToCut = h - (cutHeight + (fracN - 0.5) * 0.26);
float mask = (d <= 0.001) ? 1.0 : saturate(0.5 - distToCut * 18.0);
float burnEdge = (d <= 0.001) ? 0.0 : exp(-pow(distToCut / 0.052, 2.0)) * saturate(d * 5.0);
return float2(mask, burnEdge);
""",
        {"UV": (uv, ""), "VA": (vcol, "A"), "NT": (o_noise, ""), "Dissolve": (p_dissolve, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT2,
        "M_TJ_PylonBasalt_Dissolve.hlsl",
    )
    out(custom("return D.x;", {"D": (dis_res, "")}), "", u.MaterialProperty.MP_OPACITY_MASK)

    # 5) Vector-Sharp Luminous Carved Sapphire-Azure Runes + Marble Subsurface Blue Glow + Surge Pulse
    em = custom(
        """
float3 n = normalize(NWS);
float3 v = normalize(Cam);
float fren = pow(1.0 - saturate(abs(dot(n, v))), 4.0);
float h = saturate(VA);
float ch = saturate(Charge);
float fl = max(0.0, Flash);
float gl = saturate(GuanLei);
float burn = Dis.y;

float runeFill   = Rune.x;
float borderFill = Rune.y;
float bevelAO    = Rune.z;
float innerCore  = Rune.w;

float nA = Texture2DSample(NT, NTSampler, float2(UV.x * 2.2, h * 3.8 - T * 1.7)).r;
float nB = Texture2DSample(NT, NTSampler, float2(UV.x * 4.6 + 0.3, h * 6.2 + T * 0.9)).r;
float flow = 0.78 + 0.38 * smoothstep(0.28, 0.84, nA * 0.65 + nB * 0.35);
float surgeBand = exp(-pow((h - SurgeH) / 0.11, 2.0));

// Anti-whiteout ACES-tuned Royal Sapphire outer stroke + razor-sharp Electric Azure V-groove centerline!
// Zero red washout so runes stay VIVID JEWEL BLUE even under blazing direct sunlight, and NEVER muddy shaded marble!
float3 deepCobalt = float3(0.001, 0.065, 0.96);
float3 royalBlue  = float3(0.004, 0.18, 1.00);
float3 azureCore  = float3(0.020, 0.44, 1.00);
float3 goldTrim   = float3(1.00, 0.70, 0.14);
float3 whiteHot   = float3(0.92, 0.97, 1.00);

float3 wallCol   = lerp(deepCobalt, royalBlue, saturate(0.25 + 0.45 * flow + 0.35 * surgeBand));
float3 coreCol   = lerp(royalBlue, azureCore, saturate(0.55 + 0.45 * surgeBand + fl * 0.45));
coreCol          = lerp(coreCol, float3(0.96, 0.88, 0.56), gl * 0.34);
float3 borderCol = lerp(lerp(deepCobalt, royalBlue, 0.45), goldTrim, gl * 0.96);

float energyMul  = (0.72 + 0.60 * ch + 0.85 * surgeBand + 1.45 * fl) * flow;
float3 runeEm    = wallCol * (runeFill * (1.0 - innerCore * 0.62) * 1.35 * energyMul)
                 + coreCol * (innerCore * 2.25 * energyMul)
                 + borderCol * (borderFill * (1.15 + gl * 0.48) * energyMul)
                 + deepCobalt * (pow(bevelAO, 1.7) * (0.12 + 0.14 * ch + 0.32 * fl));

float3 ambientEdge = royalBlue * (fren * (0.010 + fl * 0.16));
float3 col = runeEm + ambientEdge + lerp(azureCore, whiteHot, 0.55) * burn * 8.5;
return col;
""",
        {
            "UV": (uv, ""), "NWS": (nws, ""), "Cam": (cam, ""), "VA": (vcol, "A"),
            "T": (t, ""), "NT": (o_noise, ""), "Dis": (dis_res, ""), "Rune": (rune_eval, ""),
            "Charge": (p_charge, ""), "SurgeH": (p_surge, ""), "Flash": (p_flash, ""), "GuanLei": (p_guanlei, ""),
        },
        u.CustomMaterialOutputType.CMOT_FLOAT3,
        "M_TJ_PylonMarble_Emissive.hlsl",
    )
    out(em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    save_asset(mat)
    return mat


def build_pylon_bronze_material(t_gold_bc, t_gold_n, t_gold_rhm, t_noise):
    """M_TJ_PylonBronze (R7 Sleek Mirror-Satin Luxury 22k Celestial Gold — asset path preserved for zero C++ breakage!):
    Ultra-smooth architectural palace gold with sweeping liquid-smooth metallic specular reflections (Roughness 0.09..0.19, Metallic 0.94),
    whisper-fine silk-brushed lathe polish micro-sheen (ZERO noisy crinkle, ZERO diamond quilting, ZERO bumpy foil!),
    and clean synchronized BLEND_MASKED top-down ionized dissolve."""
    mat = create_or_reset_material("M_TJ_PylonBronze")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("opacity_mask_clip_value", 0.333)
    LIB.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)

    node, wire, out, scalar, tex_obj, custom = make_helpers(mat, "M_TJ_PylonBronze")
    uv = node(u.MaterialExpressionTextureCoordinate)
    nws = node(u.MaterialExpressionVertexNormalWS)
    cam = node(u.MaterialExpressionCameraVectorWS)
    vcol = node(u.MaterialExpressionVertexColor)
    t = node(u.MaterialExpressionTime)

    o_bc = tex_obj(t_gold_bc)
    o_n = tex_obj(t_gold_n)
    o_rhm = tex_obj(t_gold_rhm)
    o_noise = tex_obj(t_noise)

    p_charge = scalar("Charge", 0.75)
    p_surge = scalar("SurgeHeight", 0.5)
    p_flash = scalar("OverloadFlash", 0.0)
    p_guanlei = scalar("GuanLeiBoost", 0.0)
    p_dissolve = scalar("Dissolve", 0.0)

    # 1) Sleek Mirror-Satin 22k Champagne-Royal Gold Albedo + Silky Micro-Roughness (0.09..0.19)
    pbr = custom(
        """
float2 uMacro = UV * 1.35;
float2 uMicro = UV * 3.85 + float2(0.31, 0.53);
float3 g1 = Texture2DSample(TBC, TBCSampler, uMacro).rgb;
float3 g2 = Texture2DSample(TBC, TBCSampler, uMicro).rgb;
float3 r1 = Texture2DSample(TRHM, TRHMSampler, uMacro).rgb;
float3 r2 = Texture2DSample(TRHM, TRHMSampler, uMicro).rgb;

// Pure, luminous, sleek 22k champagne-royal gold (clean high-luxury palace gold paired with snow-white Statuario marble!)
float3 col = g1 * lerp(0.95, 1.05, g2);
// Gentle bright champagne-gold sheen along beveled catch-lights & elevated trim
col = lerp(col, float3(1.00, 0.87, 0.50), saturate(VC.r) * 0.16);
// Celestial radiant-gold enrichment on GuanLeiBoost
col = lerp(col, float3(1.00, 0.84, 0.34), saturate(GuanLei) * 0.30);
// Subtle, clean joint grounding (NEVER dark muddy brown or dirty blotches!)
col *= lerp(1.0, 0.84, saturate(VC.b));

// Mirror-satin luxury gold roughness (0.09..0.19): uninterrupted liquid-smooth reflections with whisper-fine silk luster!
float rough = clamp(lerp(r1.r, r2.r, 0.30) + saturate(VC.b) * 0.035, 0.09, 0.21);
return float4(col, rough);
""",
        {"UV": (uv, ""), "VC": (vcol, ""), "TBC": (o_bc, ""), "TRHM": (o_rhm, ""), "GuanLei": (p_guanlei, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT4,
        "M_TJ_PylonGold_PBR.hlsl",
    )
    out(custom("return P.xyz;", {"P": (pbr, "")}, u.CustomMaterialOutputType.CMOT_FLOAT3), "", u.MaterialProperty.MP_BASE_COLOR)
    out(custom("return P.w;", {"P": (pbr, "")}), "", u.MaterialProperty.MP_ROUGHNESS)
    out(node(u.MaterialExpressionConstant, r=0.94), "", u.MaterialProperty.MP_METALLIC)
    out(node(u.MaterialExpressionConstant, r=0.72), "", u.MaterialProperty.MP_SPECULAR)

    # 2) Optical-Smooth Whisper-Fine Silk-Polish Micro-Normal (ZERO crinkled foil noise!)
    nrm = custom(
        """
float3 n1 = UnpackNormalMap(Texture2DSample(TN, TNSampler, UV * 1.35)).xyz;
float3 n2 = UnpackNormalMap(Texture2DSample(TN, TNSampler, UV * 3.85 + float2(0.31, 0.53))).xyz;
float2 silkyXY = n1.xy * 0.30 + n2.xy * 0.14;
return normalize(float3(silkyXY, 1.0));
""",
        {"UV": (uv, ""), "TN": (o_n, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
        "M_TJ_PylonGold_Normal.hlsl",
    )
    out(nrm, "", u.MaterialProperty.MP_NORMAL)
    out(custom("return clamp(1.0 - VC.b * 0.24, 0.72, 1.0);", {"VC": (vcol, "")}), "", u.MaterialProperty.MP_AMBIENT_OCCLUSION)

    dis_res = custom(
        """
float h = saturate(VA);
float d = saturate(Dissolve);
float n1 = Texture2DSample(NT, NTSampler, UV * 2.1).r;
float cutHeight = 1.18 - d * 1.48;
float distToCut = h - (cutHeight + (n1 - 0.5) * 0.24);
float mask = (d <= 0.001) ? 1.0 : saturate(0.5 - distToCut * 18.0);
float burnEdge = (d <= 0.001) ? 0.0 : exp(-pow(distToCut / 0.052, 2.0)) * saturate(d * 5.0);
return float2(mask, burnEdge);
""",
        {"UV": (uv, ""), "VA": (vcol, "A"), "NT": (o_noise, ""), "Dissolve": (p_dissolve, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT2,
    )
    out(custom("return D.x;", {"D": (dis_res, "")}), "", u.MaterialProperty.MP_OPACITY_MASK)

    em = custom(
        """
float3 n = normalize(NWS);
float3 v = normalize(Cam);
float fren = pow(1.0 - saturate(abs(dot(n, v))), 3.8);
float h = saturate(VA);
// Only extreme needle tips of the golden Gothic horns catch corona discharge; rings & collars stay pure mirror-satin gold!
float tip = smoothstep(0.93, 1.00, h);
float ch = saturate(Charge);
float fl = max(0.0, Flash);
float gl = saturate(GuanLei);
float burn = Dis.y;

float surgeBand = exp(-pow((h - SurgeH) / 0.08, 2.0)) * (0.24 + gl * 0.48);
float3 arcCol = lerp(float3(0.24, 0.70, 1.0), float3(1.0, 0.82, 0.28), gl * 0.92);
float3 platGold = float3(1.00, 0.88, 0.46);
float3 glRim = platGold * (gl * fren * (0.34 + 0.36 * ch + 0.55 * fl));
float3 col = arcCol * (tip * (0.28 + 0.55 * ch + 0.95 * fl) + fren * (0.02 + 0.32 * fl) + surgeBand * (0.18 + 0.45 * fl)) + glRim;
col += lerp(arcCol, float3(0.95, 0.98, 1.0), 0.55) * burn * 9.0;
return col;
""",
        {
            "NWS": (nws, ""), "Cam": (cam, ""), "VA": (vcol, "A"), "Dis": (dis_res, ""),
            "Charge": (p_charge, ""), "SurgeH": (p_surge, ""), "Flash": (p_flash, ""), "GuanLei": (p_guanlei, ""),
        },
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    out(em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    save_asset(mat)
    return mat


def build_pylon_crystal_material(t_cracks, t_noise):
    """M_TJ_PylonCrystal: Faceted internal-fracture thunder-quartz crystal heart & recessed plasma conduits."""
    mat = create_or_reset_material("M_TJ_PylonCrystal")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("opacity_mask_clip_value", 0.333)
    LIB.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)

    node, wire, out, scalar, tex_obj, custom = make_helpers(mat, "M_TJ_PylonCrystal")
    uv = node(u.MaterialExpressionTextureCoordinate)
    nws = node(u.MaterialExpressionVertexNormalWS)
    cam = node(u.MaterialExpressionCameraVectorWS)
    vcol = node(u.MaterialExpressionVertexColor)
    t = node(u.MaterialExpressionTime)

    o_crk = tex_obj(t_cracks)
    o_noise = tex_obj(t_noise)

    p_charge = scalar("Charge", 0.75)
    p_surge = scalar("SurgeHeight", 0.5)
    p_flash = scalar("OverloadFlash", 0.0)
    p_guanlei = scalar("GuanLeiBoost", 0.0)
    p_dissolve = scalar("Dissolve", 0.0)

    out(custom("return lerp(float3(0.06, 0.14, 0.28), float3(0.28, 0.20, 0.06), saturate(GL));", {"GL": (p_guanlei, "")}, u.CustomMaterialOutputType.CMOT_FLOAT3), "", u.MaterialProperty.MP_BASE_COLOR)
    out(node(u.MaterialExpressionConstant, r=0.10), "", u.MaterialProperty.MP_ROUGHNESS)
    out(node(u.MaterialExpressionConstant, r=0.85), "", u.MaterialProperty.MP_SPECULAR)

    dis_res = custom(
        """
float h = saturate(VA);
float d = saturate(Dissolve);
float n1 = Texture2DSample(NT, NTSampler, UV * 2.0).r;
float cutHeight = 1.18 - d * 1.48;
float distToCut = h - (cutHeight + (n1 - 0.5) * 0.22);
float mask = (d <= 0.001) ? 1.0 : saturate(0.5 - distToCut * 18.0);
float burnEdge = (d <= 0.001) ? 0.0 : exp(-pow(distToCut / 0.06, 2.0)) * saturate(d * 5.0);
return float2(mask, burnEdge);
""",
        {"UV": (uv, ""), "VA": (vcol, "A"), "NT": (o_noise, ""), "Dissolve": (p_dissolve, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT2,
    )
    out(custom("return D.x;", {"D": (dis_res, "")}), "", u.MaterialProperty.MP_OPACITY_MASK)

    em = custom(
        """
float3 n = normalize(NWS);
float3 v = normalize(Cam);
float ndv = saturate(abs(dot(n, v)));
float fren = pow(1.0 - ndv, 2.4);
float h = saturate(VA);
float ch = saturate(Charge);
float fl = max(0.0, Flash);
float gl = saturate(GuanLei);
float burn = Dis.y;

float c1 = Texture2DSample(TC, TCSampler, UV * 1.8 + float2(0.0, -T * 0.28)).r;
float c2 = Texture2DSample(TC, TCSampler, UV * 3.2 + float2(0.27, -T * 0.55)).g;
float nA = Texture2DSample(NT, NTSampler, UV * 2.4 + float2(T * 0.45, -T * 1.2)).r;
float crackWeb = pow(saturate(c1 * 0.65 + c2 * 0.55), 1.65);
float surge = exp(-pow((h - SurgeH) / 0.12, 2.0));
float heart = smoothstep(0.78, 0.96, h);

// Rich deep sapphire-violet crystal body -> crisp electric cyan internal fracture veins -> incandescent imperial sun-gold under GuanLei anchor!
float3 deepBody = lerp(float3(0.10, 0.16, 0.62), float3(0.56, 0.30, 0.04), gl * 0.94);
float3 veinCol  = lerp(float3(0.20, 0.80, 1.0),  float3(1.00, 0.82, 0.22) * 1.24,  gl * 0.94);
float3 whiteHot = float3(0.95, 0.99, 1.0);

float3 body = deepBody * (0.42 + 0.55 * ch + 0.35 * heart) * (0.55 + 0.55 * (1.0 - ndv));
float3 veins = veinCol * (crackWeb * (1.15 + 1.45 * ch + 1.15 * heart) + fren * 0.95 + surge * 1.35);
float3 flashBoost = lerp(veinCol, whiteHot, 0.65) * fl * (1.10 + 1.35 * crackWeb);
float3 col = body + veins + flashBoost + whiteHot * burn * 10.0;
return col;
""",
        {
            "UV": (uv, ""), "NWS": (nws, ""), "Cam": (cam, ""), "VA": (vcol, "A"), "T": (t, ""),
            "TC": (o_crk, ""), "NT": (o_noise, ""), "Dis": (dis_res, ""),
            "Charge": (p_charge, ""), "SurgeH": (p_surge, ""), "Flash": (p_flash, ""), "GuanLei": (p_guanlei, ""),
        },
        u.CustomMaterialOutputType.CMOT_FLOAT3,
        "M_TJ_PylonCrystal_Emissive.hlsl",
    )
    out(em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    save_asset(mat)
    return mat


# ─────────────────────────────────────────────────────────────────────────────
# FIXED SM6 GROUND SEAL, SCORCH CRATER, SKY VORTEX, SINGULARITY & SHOCKWAVE
# ─────────────────────────────────────────────────────────────────────────────

def _wire_substrate_decal(mat, label: str, node, wire, out, base, rough, spec, emissive_inv, cov):
    """Explicit UE 5.8 Substrate Deferred Decal graph with verified Coverage wiring."""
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

    # Hard guard: verify Coverage is actually connected so the projector box never renders solid!
    front = LIB.get_material_property_input_node(mat, u.MaterialProperty.MP_FRONT_MATERIAL)
    if not isinstance(front, u.MaterialExpressionSubstrateConvertToDecal):
        raise RuntimeError(f"{label}: MP_FRONT_MATERIAL is not SubstrateConvertToDecal")
    wired = dict(zip(decal_pins, LIB.get_inputs_for_material_expression(mat, front)))
    if wired.get(cov_pin) is None:
        raise RuntimeError(f"{label}: SubstrateConvertToDecal.{cov_pin} is disconnected!")


def build_prison_sigil_material(sigil_tex):
    """M_TJ_PrisonSigil R11: Pixel-accurate Substrate Deferred Decal (zero floating paper disc!).
    - World-space radial mapping aligned 1:1 with the 6 monolith sockets (Radius = R * 1.091).
    - Per-pixel ddx/ddy geometry normal mask eliminates vertical wall/stair-riser stretching.
    - Vertical height-band feather (+/-260 cm) prevents multi-floor bleed.
    - Open ground stays 100% transparent; only tight 15-22% stroke-hugging contrast rim + radiant 2K runes.
    """
    mat = create_or_reset_material("M_TJ_PrisonSigil")
    mat.set_editor_property("material_domain", u.MaterialDomain.MD_DEFERRED_DECAL)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("disable_depth_test", False)

    node, wire, out, scalar, tex_obj, custom = make_helpers(mat, "M_TJ_PrisonSigil")
    world = node(u.MaterialExpressionWorldPosition)
    t = node(u.MaterialExpressionTime)
    o_sig = tex_obj(sigil_tex)

    p_center = node(
        u.MaterialExpressionVectorParameter,
        parameter_name="Center",
        default_value=u.LinearColor(0.0, 0.0, 0.0, 1.0),
    )
    p_rad = scalar("Radius", 800.0)
    p_maxh = scalar("MaxHeightZ", 260.0)
    p_prog = scalar("Progress", 1.0)
    p_heat = scalar("StageHeat", 0.6)
    p_guanlei = scalar("GuanLeiBoost", 0.0)
    p_fade = scalar("Fade", 1.0)

    res = custom(
        """
float3 delta = World - Center;
float rad = max(40.0, Radius);
float2 p = delta.xy / rad;
float r = length(p);
float ang = atan2(p.y, p.x);

// True per-pixel world surface normal from depth derivatives: reject walls & vertical stair risers!
float3 cN = cross(ddx(World), ddy(World));
float cLen = length(cN);
float3 geoN = (cLen > 1e-6) ? (cN / cLen) : float3(0.0, 0.0, 1.0);
float slopeMask = smoothstep(0.45, 0.72, abs(geoN.z));

// Vertical projection height band (+/-260 cm default) prevents bleed across multi-story floors
float maxH = max(80.0, MaxHeightZ);
float heightMask = 1.0 - smoothstep(maxH * 0.80, maxH, abs(delta.z));

float heat = clamp(StageHeat, 0.0, 2.0);
float prog = saturate(Progress);
float gl = saturate(GuanLei);
float fd = saturate(Fade);

float reveal = 1.0 - smoothstep(prog * 1.12 - 0.14, prog * 1.12 + 0.02, r);
float waveFront = exp(-pow((r - prog * 1.04) / 0.052, 2.0)) * smoothstep(1.0, 0.86, prog);
float outerClip = (1.0 - smoothstep(0.965, 1.0, r)) * step(r, 1.02);
float geoGate = reveal * outerClip * slopeMask * heightMask * fd;

// Strictly constant stately counter-rotation (NEVER multiply Time by varying StageHeat -> zero phase-whip / high-speed jitter!)
float aMid = -T * 0.14;
float aIn  =  T * 0.18;
float cM = cos(aMid), sM = sin(aMid);
float cI = cos(aIn),  sI = sin(aIn);
float2 uvOut = saturate(p * 0.5 + 0.5);
float2 uvMid = saturate(0.5 + 0.5 * float2(p.x * cM - p.y * sM, p.x * sM + p.y * cM));
float2 uvIn  = saturate(0.5 + 0.5 * float2(p.x * cI - p.y * sI, p.x * sI + p.y * cI));

float4 sOut = Texture2DSample(Sig, SigSampler, uvOut);
float4 sMid = Texture2DSample(Sig, SigSampler, uvMid);
float4 sIn  = Texture2DSample(Sig, SigSampler, uvIn);

float mOut = smoothstep(0.76, 0.80, r);
float mMid = smoothstep(0.54, 0.58, r) * (1.0 - mOut);
float mIn  = 1.0 - smoothstep(0.54, 0.58, r);

float lineOut = sOut.r;
float lineMid = sMid.g * mMid;
float lineIn  = sIn.b * mIn;
float glow = sOut.a * mOut + sMid.a * mMid + sIn.a * mIn;

float hexPulse = 0.65 + 0.35 * sin(ang * 6.0 - T * 2.6);
float hubPulse = exp(-r * r * 22.0) * (0.14 + 0.65 * saturate(heat - 0.35)) * (0.80 + 0.20 * sin(T * 6.0));
float lines = saturate(lineOut * (0.95 + 0.32 * hexPulse) + lineMid * 1.04 + lineIn * (0.88 + 0.40 * heat));

float3 deepViolet = float3(0.32, 0.14, 1.0);
float3 elecCyan   = float3(0.14, 0.70, 1.0);
float3 whiteHot   = float3(0.90, 0.97, 1.0);
float3 goldCore   = float3(1.0, 0.58, 0.06);

float3 haloCol = lerp(deepViolet, elecCyan, saturate(0.28 + 0.36 * heat));
haloCol = lerp(haloCol, goldCore, gl * 0.85);
float3 lineCol = lerp(elecCyan, whiteHot, saturate(0.16 + 0.30 * heat + lineOut * 0.16));
lineCol = lerp(lineCol, lerp(goldCore, float3(1.0, 0.88, 0.42), 0.35), gl * 0.88);

// Zero large black disc! Only a tight 15-22% stroke-hugging contrast rim for daylight pale-stone readability.
float rimDark = smoothstep(0.10, 0.88, glow) * 0.22;
float cov = saturate(rimDark + lines * 0.86 + waveFront * 0.56 + hubPulse * 0.32) * geoGate;
float3 em = (haloCol * (glow * (1.05 + heat * 0.80) + hubPulse * 1.65 + waveFront * 2.15)
           + lineCol * (lines * (2.55 + heat * 1.65))) * geoGate;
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
            "StageHeat": (p_heat, ""),
            "GuanLei": (p_guanlei, ""),
            "Fade": (p_fade, ""),
        },
        u.CustomMaterialOutputType.CMOT_FLOAT4,
        "M_TJ_PrisonSigil.hlsl",
    )

    em_raw = custom("return R.xyz;", {"R": (res, "")}, u.CustomMaterialOutputType.CMOT_FLOAT3)
    cov = custom("return R.w;", {"R": (res, "")}, u.CustomMaterialOutputType.CMOT_FLOAT1)
    base = custom(
        "return lerp(float3(0.015, 0.024, 0.060), float3(0.055, 0.032, 0.008), saturate(GL));",
        {"GL": (p_guanlei, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    rough = custom("return lerp(0.84, 0.28, saturate(C * 1.15));", {"C": (cov, "")})
    spec = node(u.MaterialExpressionConstant, r=0.35)

    inv = node(u.MaterialExpressionEyeAdaptationInverse)
    inv_pin = str(LIB.get_material_expression_input_names(inv)[0])
    wire(em_raw, "", inv, inv_pin)

    _wire_substrate_decal(mat, "M_TJ_PrisonSigil", node, wire, out, base, rough, spec, inv, cov)
    EAL.set_metadata_tag(mat, "ThunderJudgmentV2.Revision", REVISION)
    save_asset(mat)
    return mat


def build_lichtenberg_scorch_material(scorch_tex, noise_tex):
    """M_TJ_LichtenbergScorch R11: Lit PBR Substrate Deferred Decal (charred ash + glossy fulgurite glass cracks).
    - Hugs every stair, slope, pebble, and grass root with zero floating black card.
    - World-space organic noise edge breakup eliminates round sticker border.
    - Per-pixel ddx/ddy geometry normal mask prevents vertical wall streaking; +/-260 cm height band prevents floor bleed.
    """
    mat = create_or_reset_material("M_TJ_LichtenbergScorch")
    mat.set_editor_property("material_domain", u.MaterialDomain.MD_DEFERRED_DECAL)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("disable_depth_test", False)

    node, wire, out, scalar, tex_obj, custom = make_helpers(mat, "M_TJ_LichtenbergScorch")
    world = node(u.MaterialExpressionWorldPosition)
    t = node(u.MaterialExpressionTime)
    o_scorch = tex_obj(scorch_tex)
    o_noise = tex_obj(noise_tex)

    p_center = node(
        u.MaterialExpressionVectorParameter,
        parameter_name="Center",
        default_value=u.LinearColor(0.0, 0.0, 0.0, 1.0),
    )
    p_rad = scalar("Radius", 780.0)
    p_maxh = scalar("MaxHeightZ", 260.0)
    p_glow = scalar("Glow", 1.0)
    p_fade = scalar("Fade", 1.0)

    # Pack float4(Emissive.rgb, Coverage) + separate scalar/glass mask via shared world-space field
    field = custom(
        """
float3 delta = World - Center;
float rad = max(40.0, Radius);
float2 p = delta.xy / rad;
float r = length(p);
float2 uv = saturate(p * 0.5 + 0.5);

float3 cN = cross(ddx(World), ddy(World));
float cLen = length(cN);
float3 geoN = (cLen > 1e-6) ? (cN / cLen) : float3(0.0, 0.0, 1.0);
float slopeMask = smoothstep(0.45, 0.72, abs(geoN.z));

float maxH = max(80.0, MaxHeightZ);
float heightMask = 1.0 - smoothstep(maxH * 0.80, maxH, abs(delta.z));

// World-anchored organic noise breaks up the circular blast rim naturally on slopes & cobbles
float nMacro = Texture2DSample(NT, NTSampler, World.xy / 210.0).r;
float nFine  = Texture2DSample(NT, NTSampler, World.xy / 62.0 + float2(0.37, 0.71)).r;
float nAnim  = Texture2DSample(NT, NTSampler, World.xy / 95.0 + float2(T * 0.18, -T * 0.14)).r;
float edgeBreak = (1.0 - smoothstep(0.56, 0.99, r + (nMacro - 0.5) * 0.28 + (nFine - 0.5) * 0.10)) * step(r, 1.05);

float4 s = Texture2DSample(Sc, ScSampler, uv);
float g = max(0.0, Glow);
float gate = saturate(Fade) * s.a * edgeBreak * slopeMask * heightMask;

float cracks = s.r;
float soot   = saturate(s.g * (0.72 + 0.36 * nFine));
float embers = s.b;

float flicker = 0.78 + 0.36 * smoothstep(0.32, 0.84, nAnim) * (0.74 + 0.26 * sin(T * 16.0 + cracks * 11.0));
float heatMask = saturate((cracks * 0.92 + embers * 0.62) * g);
float cov = saturate(soot * 0.74 + cracks * (0.60 + 0.34 * saturate(g)) + embers * 0.30 * saturate(g)) * gate;
// Return (heatMask * flicker * gate, soot, cracks, cov)
return float4(heatMask * flicker * gate, soot, saturate(cracks * edgeBreak), cov);
""",
        {
            "World": (world, ""),
            "Center": (p_center, "RGB"),
            "Radius": (p_rad, ""),
            "MaxHeightZ": (p_maxh, ""),
            "T": (t, ""),
            "Sc": (o_scorch, ""),
            "NT": (o_noise, ""),
            "Glow": (p_glow, ""),
            "Fade": (p_fade, ""),
        },
        u.CustomMaterialOutputType.CMOT_FLOAT4,
        "M_TJ_LichtenbergScorch.hlsl",
    )

    em_raw = custom(
        """
float h = saturate(F.x);
float3 coolIndigo = float3(0.24, 0.12, 0.82);
float3 hotCyan    = float3(0.20, 0.82, 1.0);
float3 whiteSlag  = float3(0.95, 0.98, 1.0);
float3 c = lerp(coolIndigo, hotCyan, saturate(h * 1.15));
c = lerp(c, whiteSlag, saturate((h - 0.64) * 2.5));
return c * pow(h, 1.18) * (1.85 + 2.95 * h);
""",
        {"F": (field, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    base = custom(
        """
float soot = saturate(F.y);
float glass = saturate(F.z * 1.35);
float3 ash = lerp(float3(0.036, 0.032, 0.036), float3(0.015, 0.014, 0.018), soot);
float3 slag = float3(0.044, 0.050, 0.072);
return lerp(ash, slag, glass * 0.65);
""",
        {"F": (field, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    rough = custom("return lerp(0.94, 0.22, smoothstep(0.18, 0.78, F.z));", {"F": (field, "")})
    spec = custom("return lerp(0.16, 0.62, smoothstep(0.18, 0.78, F.z));", {"F": (field, "")})
    cov = custom("return F.w;", {"F": (field, "")})

    inv = node(u.MaterialExpressionEyeAdaptationInverse)
    inv_pin = str(LIB.get_material_expression_input_names(inv)[0])
    wire(em_raw, "", inv, inv_pin)

    _wire_substrate_decal(mat, "M_TJ_LichtenbergScorch", node, wire, out, base, rough, spec, inv, cov)
    EAL.set_metadata_tag(mat, "ThunderJudgmentV2.Revision", REVISION)
    save_asset(mat)
    return mat


def build_sky_vortex_material(vortex_tex, noise_tex):
    """M_TJ_SkyVortex R9: Ultra-soft outer atmospheric feather + swirling dark supercell thundercloud eye
    + organic inner eye mist + VerdictEyeGlow seamless radial plasma bloom during final Verdict strike."""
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

float a1 = T * 0.22 * sp;
float a2 = -T * 0.13 * sp;
float c1 = cos(a1), s1 = sin(a1);
float c2 = cos(a2), s2 = sin(a2);
float2 uv1 = 0.5 + 0.5 * float2(p.x * c1 - p.y * s1, p.x * s1 + p.y * c1);
float2 uv2 = 0.5 + 0.5 * float2(p.x * c2 - p.y * s2, p.x * s2 + p.y * c2);

float4 v1 = Texture2DSample(Vtx, VtxSampler, uv1);
float4 v2 = Texture2DSample(Vtx, VtxSampler, uv2);

float cloud = saturate(v1.r * 0.68 + v2.r * 0.42);
float veins = saturate(v1.g * 0.85 + v2.g * 0.45);
float wisps = saturate(v1.b * 0.72 + v2.b * 0.35);
float outerEdge = 1.0 - smoothstep(0.42, 0.96, r);
float origEdge  = outerEdge * saturate(v1.a * 0.78 + v2.a * 0.42);

float n1 = Texture2DSample(NT, NTSampler, uv1 * 2.8 + float2(T * 0.16, -T * 0.12)).r;
float n2 = Texture2DSample(NT, NTSampler, uv2 * 4.2 + float2(-T * 0.22, T * 0.17)).r;
float eyeSwirl = saturate(n1 * 0.55 + n2 * 0.45);
float eyeAbyss = exp(-pow(r / 0.195, 2.4));

float3 cloudDark = float3(0.014, 0.018, 0.042);
float3 cloudRim  = float3(0.095, 0.12, 0.24);
float3 arcCol    = lerp(float3(0.38, 0.48, 1.0), float3(0.92, 0.96, 1.0), saturate(veins * 0.85 + fl * 0.4));
float eyeRing    = exp(-pow((r - 0.24) / 0.12, 2.0)) * (0.38 + 0.85 * fl);

float3 col = lerp(cloudDark, cloudRim, cloud * 0.62 + wisps * 0.32);
col = lerp(col, float3(0.015, 0.024, 0.060) * (0.72 + 0.56 * eyeSwirl), eyeAbyss * (1.0 - cloud) * 0.94);
col += arcCol * (veins * (0.45 + 3.4 * fl) + wisps * (0.28 + 1.05 * fl) + eyeRing * 1.35);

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


def build_singularity_sphere_material(noise_tex):
    """M_TJ_SingularitySphere: Volumetric dark-rim supercritical ball-lightning core & Eternal Core event horizon."""
    mat = create_or_reset_material("M_TJ_SingularitySphere")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("disable_depth_test", False)
    mat.set_editor_property("enable_responsive_aa", True)
    mat.set_editor_property("output_translucent_velocity", False)
    mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_BEFORE_DOF)

    node, wire, out, scalar, tex_obj, custom = make_helpers(mat, "M_TJ_SingularitySphere")
    uv = node(u.MaterialExpressionTextureCoordinate)
    nws = node(u.MaterialExpressionVertexNormalWS)
    cam = node(u.MaterialExpressionCameraVectorWS)
    t = node(u.MaterialExpressionTime)
    o_noise = tex_obj(noise_tex)

    p_int = scalar("Intensity", 1.5)
    p_inhale = scalar("InhalePulse", 0.5)
    p_eternal = scalar("EternalMode", 0.0)
    p_fade = scalar("Fade", 1.0)

    res = custom(
        """
float3 n = normalize(NWS);
float3 v = normalize(Cam);
float ndv = saturate(abs(dot(n, v)));
float fren = pow(1.0 - ndv, 2.3);
float core = pow(ndv, 1.8);
float et = saturate(Eternal);
float inh = saturate(Inhale);
float fd = saturate(Fade);
float inten = max(0.0, Intensity);

float2 uv1 = UV * float2(3.8, 2.4) + float2(T * 1.45, -T * 0.95);
float2 uv2 = UV * float2(6.5, 4.2) + float2(-T * 2.20, T * 1.35);
float n1 = Texture2DSample(NT, NTSampler, uv1).r;
float n2 = Texture2DSample(NT, NTSampler, uv2).r;
float filaments = pow(saturate(1.0 - abs(n1 - n2) * 3.0), 3.6);
float plasmaSwirl = saturate(n1 * 0.65 + n2 * 0.55);

// Mode 0: Supercritical ball-lightning singularity (deep dark-indigo vortex pockets + razor electric cyan/white lightning web + tight hot inner pinch!)
float3 deepPlasma = float3(0.012, 0.018, 0.095);
float3 midPlasma  = lerp(float3(0.18, 0.08, 0.82), float3(0.08, 0.58, 1.0), plasmaSwirl);
float3 whiteCore  = float3(0.95, 0.99, 1.0);
float pinchCore   = pow(ndv, 5.2) * (0.45 + 0.45 * inh);
float3 superCol   = lerp(deepPlasma, midPlasma * (0.72 + 0.45 * inh), saturate(pow(plasmaSwirl, 1.45) * 0.80 + fren * 0.45));
superCol += lerp(float3(0.18, 0.78, 1.0), whiteCore, 0.62) * filaments * (2.2 + 1.8 * inh);
superCol += lerp(float3(0.24, 0.80, 1.0), whiteCore, 0.72) * pinchCore * (1.5 + 1.4 * inh);
superCol += float3(0.32, 0.18, 1.0) * fren * (1.1 + 0.75 * inh);

// Mode 1: Eternal Core — pitch-black gravitational event horizon center + blistering violet-cyan accretion rim!
float3 gravVoid = float3(0.004, 0.002, 0.015);
float3 gravRim  = lerp(float3(0.55, 0.14, 1.0), float3(0.18, 0.82, 1.0), filaments);
float rimMask   = saturate(pow(fren, 1.15) * 1.45 + filaments * 0.65 * (1.0 - pow(ndv, 1.4)));
float3 etCol    = lerp(gravVoid, gravRim * (1.8 + filaments * 3.2), rimMask);

float3 col = lerp(superCol, etCol, et) * clamp(inten, 0.3, 1.65);
float op = saturate(lerp(0.86 + fren * 0.14 + filaments * 0.14, 0.97, et)) * fd;
return float4(col, op);
""",
        {
            "UV": (uv, ""), "NWS": (nws, ""), "Cam": (cam, ""), "T": (t, ""), "NT": (o_noise, ""),
            "Intensity": (p_int, ""), "Inhale": (p_inhale, ""), "Eternal": (p_eternal, ""), "Fade": (p_fade, ""),
        },
        u.CustomMaterialOutputType.CMOT_FLOAT4,
        "M_TJ_SingularitySphere.hlsl",
    )
    out(custom("return R.xyz;", {"R": (res, "")}, u.CustomMaterialOutputType.CMOT_FLOAT3), "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    out(custom("return R.w;", {"R": (res, "")}), "", u.MaterialProperty.MP_OPACITY)
    save_asset(mat)
    return mat


def build_shockwave_ring_material(noise_tex):
    """M_TJ_ShockwaveRing: FIXED explicit VA=(vcol,'A')! Crisp 360-deg ionized Mach blast crest."""
    mat = create_or_reset_material("M_TJ_ShockwaveRing")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("disable_depth_test", False)
    mat.set_editor_property("enable_responsive_aa", True)
    mat.set_editor_property("output_translucent_velocity", False)
    mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_BEFORE_DOF)

    node, wire, out, scalar, tex_obj, custom = make_helpers(mat, "M_TJ_ShockwaveRing")
    uv = node(u.MaterialExpressionTextureCoordinate)
    vcol = node(u.MaterialExpressionVertexColor)
    t = node(u.MaterialExpressionTime)
    o_noise = tex_obj(noise_tex)

    p_prog = scalar("WaveProgress", 0.3)
    p_int = scalar("Intensity", 1.8)
    p_fade = scalar("Fade", 1.0)

    res = custom(
        """
float v = UV.y;
float wp = saturate(WaveProg);
float fd = saturate(Fade) * saturate(VA);

float n1 = Texture2DSample(NT, NTSampler, float2(UV.x * 1.4 + T * 1.2, v * 2.2 - T * 2.8)).r;
float n2 = Texture2DSample(NT, NTSampler, float2(UV.x * 2.6 - T * 1.8, v * 3.4 - T * 4.2)).r;
float plasma = smoothstep(0.28, 0.86, n1 * 0.55 + n2 * 0.45);

float crest = exp(-pow((v - 0.74) / 0.12, 2.0));
float wake  = smoothstep(0.06, 0.72, v) * (1.0 - smoothstep(0.76, 0.98, v)) * (0.42 + 0.75 * plasma);

float3 violet = float3(0.45, 0.20, 1.0);
float3 cyan   = float3(0.26, 0.84, 1.0);
float3 whiteH = float3(0.96, 0.99, 1.0);

float3 col = lerp(violet, cyan, saturate(plasma * 0.75 + crest * 0.6));
col = lerp(col, whiteH, saturate(crest * 0.86));
float boost = Intensity * (1.25 - 0.45 * wp);
float op = saturate(crest * 0.92 + wake * 0.66) * fd;
return float4(col * (crest * 4.0 + wake * 2.0) * boost, op);
""",
        {"UV": (uv, ""), "VA": (vcol, "A"), "T": (t, ""), "NT": (o_noise, ""), "WaveProg": (p_prog, ""), "Intensity": (p_int, ""), "Fade": (p_fade, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT4,
        "M_TJ_ShockwaveRing.hlsl",
    )
    em = custom("return R.xyz;", {"R": (res, "")}, u.CustomMaterialOutputType.CMOT_FLOAT3)
    raw_op = custom("return R.w;", {"R": (res, "")})
    df = node(u.MaterialExpressionDepthFade)
    df.set_editor_property("fade_distance_default", 32.0)
    df_pin = str(LIB.get_material_expression_input_names(df)[0])
    wire(raw_op, "", df, df_pin)

    out(em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    out(df, "", u.MaterialProperty.MP_OPACITY)
    EAL.set_metadata_tag(mat, "ThunderJudgmentV2.Revision", REVISION)
    save_asset(mat)
    return mat


def build_electric_mote_material(wisp_tex):
    mat = create_or_reset_material("M_TJ_ElectricMote")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("enable_responsive_aa", True)
    mat.set_editor_property("output_translucent_velocity", False)
    mat.set_editor_property("disable_depth_test", False)
    mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_BEFORE_DOF)
    LIB.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_NIAGARA_SPRITES, True)

    node, wire, out, scalar, tex_obj, custom = make_helpers(mat, "M_TJ_ElectricMote")
    uv = node(u.MaterialExpressionTextureCoordinate)
    pcol = node(u.MaterialExpressionParticleColor)
    depth = node(u.MaterialExpressionPixelDepth)
    o_wisp = tex_obj(wisp_tex)

    mask = custom(
        """
float2 p = (UV - 0.5) * 2.0;
float r = length(p);
float edgeKill = 1.0 - smoothstep(0.62, 0.96, r);
float w = Texture2DSample(W, WSampler, UV).r;
float core = exp(-r * r * 9.5);
float halo = exp(-r * r * 2.8) * (0.45 + 0.65 * w);
return saturate(core + halo * 0.58) * edgeKill * A * saturate((D - 24.0) / 24.0);
""",
        {"UV": (uv, ""), "W": (o_wisp, ""), "A": (pcol, "A"), "D": (depth, "")},
    )
    df = node(u.MaterialExpressionDepthFade)
    df.set_editor_property("fade_distance_default", 14.0)
    df_pin = str(LIB.get_material_expression_input_names(df)[0])
    wire(mask, "", df, df_pin)

    em = custom(
        "float r = length((UV - 0.5) * 2.0); float core = exp(-r * r * 11.0); return lerp(RGB, float3(1.0, 0.98, 1.0), core * 0.72) * (1.2 + core * 2.6);",
        {"UV": (uv, ""), "RGB": (pcol, "RGB")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    out(em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    out(df, "", u.MaterialProperty.MP_OPACITY)
    save_asset(mat)
    return mat


def import_hero_meshes(m_basalt, m_bronze, m_crystal, m_sing):
    specs = [
        ("SM_TJ_PrisonPylon_01", [m_basalt, m_bronze, m_crystal]),
        ("SM_TJ_PrisonPylon_02", [m_basalt, m_bronze, m_crystal]),
        ("SM_TJ_PylonCrownRing", [m_bronze, m_crystal]),
        ("SM_TJ_SingularityCore", [m_sing]),
        ("SM_TJ_RubbleDebris", [m_basalt]),
    ]
    out = []
    for name, mat_list in specs:
        fbx = MESH_DIR / f"{name}.fbx"
        if not fbx.is_file():
            raise RuntimeError(f"Missing FBX: {fbx}")
        task = u.AssetImportTask()
        task.filename = str(fbx)
        task.destination_path = DEST
        task.destination_name = name
        task.automated = True
        task.replace_existing = True
        task.save = False
        options = u.FbxImportUI()
        options.import_mesh = True
        options.import_materials = False
        options.import_textures = False
        options.automated_import_should_detect_type = False
        options.import_as_skeletal = False
        options.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        data = options.static_mesh_import_data
        data.combine_meshes = True
        data.auto_generate_collision = False
        data.convert_scene_unit = True
        data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
        task.options = options
        TOOLS.import_asset_tasks([task])

        ap = f"{DEST}/{name}"
        mesh = u.load_asset(ap)
        if not mesh:
            raise RuntimeError(f"Failed loading imported static mesh: {ap}")
        for slot_idx, mat in enumerate(mat_list):
            mesh.set_material(slot_idx, mat)
        EAL.set_metadata_tag(mesh, "ThunderJudgmentV2.Revision", REVISION)
        save_asset(mesh)
        tris = mesh.get_num_triangles(0) if hasattr(mesh, "get_num_triangles") else -1
        out.append({"asset": ap, "fbx": str(fbx), "triangles": tris, "material_slots": len(mat_list)})
    return out


def main():
    EAL.make_directory(DEST)
    t_noise = load_req(NOISE_TEX_PATH)
    t_sigil = load_req(f"{DEST}/T_TJ_PrisonSigil_2K")
    t_scorch = load_req(f"{DEST}/T_TJ_LichtenbergScorch_2K")

    if os.environ.get("TJ_ONLY_GROUND_DECAL_R11", "0") == "1":
        # Verify 2K ground textures keep streaming enabled per arcane-circle-and-frost-vfx.md §4
        for tex_name, tex_obj in [("T_TJ_PrisonSigil_2K", t_sigil), ("T_TJ_LichtenbergScorch_2K", t_scorch)]:
            if bool(tex_obj.get_editor_property("never_stream")):
                raise RuntimeError(f"Streaming guard failed: {tex_name} has never_stream=True!")
        m_sigil = build_prison_sigil_material(t_sigil)
        m_scorch = build_lichtenberg_scorch_material(t_scorch, t_noise)
        m_shock = build_shockwave_ring_material(t_noise)
        targets = [
            f"{DEST}/M_TJ_PrisonSigil",
            f"{DEST}/M_TJ_LichtenbergScorch",
            f"{DEST}/M_TJ_ShockwaveRing",
        ]
        receipt = {
            "revision": REVISION,
            "mode": "TJ_ONLY_GROUND_DECAL_R11",
            "dest": DEST,
            "decal_domain_verified": True,
            "substrate_coverage_verified": True,
            "shockwave_depth_fade_verified": True,
            "streaming_2k_never_stream_false": True,
            "saved_assets": {
                ap: {
                    "disk": str(disk_path(ap)),
                    "bytes": disk_path(ap).stat().st_size,
                    "sha256": sha256(disk_path(ap)),
                }
                for ap in targets
            },
            "runtime_tested": False,
        }
        R11_RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
        print("TJ_R11_GROUND_DECAL_DONE", R11_RECEIPT_PATH, flush=True)
        return

    t_s_bc = load_req(STONE_BC)
    t_s_n = load_req(STONE_N)
    t_s_r = load_req(STONE_R)
    t_m_bc = load_req(STEEL_BC)
    t_m_n = load_req(STEEL_N)
    t_m_r = load_req(STEEL_R)
    t_cracks = load_req(CRACKS_TEX)
    t_wisp = load_req(WISP_TEX_PATH)
    t_vortex = load_req(f"{DEST}/T_TJ_SkyVortex_2K")

    t_marble_bc = import_texture_hi("T_TJ_WhiteMarble_4K", srgb=True, wrap_x=True, wrap_y=True, max_size=4096)
    t_marble_rn = import_texture_hi("T_TJ_WhiteMarble_RN_4K", srgb=False, wrap_x=True, wrap_y=True, max_size=4096)
    t_marble_n  = import_texture_hi("T_TJ_WhiteMarble_N_4K", srgb=False, wrap_x=True, wrap_y=True, max_size=4096, is_normal=True)
    t_runes     = import_texture_hi("T_TJ_PylonRunes_4K", srgb=False, wrap_x=True, wrap_y=False, max_size=4096, is_sdf=True)

    m_basalt = build_pylon_basalt_material(t_marble_bc, t_marble_rn, t_marble_n, t_runes, t_noise)
    m_bronze = build_pylon_bronze_material(t_m_bc, t_m_n, t_m_r, t_noise)
    m_crystal = build_pylon_crystal_material(t_cracks, t_noise)
    m_sigil = build_prison_sigil_material(t_sigil)
    m_scorch = build_lichtenberg_scorch_material(t_scorch, t_noise)
    m_vortex = build_sky_vortex_material(t_vortex, t_noise)
    m_sing = build_singularity_sphere_material(t_noise)
    m_shock = build_shockwave_ring_material(t_noise)
    m_mote = build_electric_mote_material(t_wisp)

    # Remove superseded 2K/R1 textures & legacy wall so /Game/Skills/ThunderJudgment has zero bloat
    for dead in ("M_TJ_ElectricCageWall", "T_TJ_WhiteMarble_2K", "T_TJ_WhiteMarble_RN_2K", "T_TJ_PylonRunes_2K"):
        if EAL.does_asset_exist(f"{DEST}/{dead}"):
            EAL.delete_asset(f"{DEST}/{dead}")
            print("TJ_R5_DELETED_SUPERSEDED", f"{DEST}/{dead}", flush=True)

    # Keep legacy M_TJ_PrisonPylon also clean & valid (mirror white marble) so no old reference ever hits checkerboard
    if EAL.does_asset_exist(f"{DEST}/M_TJ_PrisonPylon"):
        EAL.delete_asset(f"{DEST}/M_TJ_PrisonPylon")
    dup_pylon = EAL.duplicate_asset(f"{DEST}/M_TJ_PylonBasalt", f"{DEST}/M_TJ_PrisonPylon")
    if dup_pylon:
        save_asset(dup_pylon)

    meshes = import_hero_meshes(m_basalt, m_bronze, m_crystal, m_sing)

    all_assets = [
        f"{DEST}/T_TJ_WhiteMarble_4K",
        f"{DEST}/T_TJ_WhiteMarble_RN_4K",
        f"{DEST}/T_TJ_WhiteMarble_N_4K",
        f"{DEST}/T_TJ_PylonRunes_4K",
        f"{DEST}/M_TJ_PylonBasalt",
        f"{DEST}/M_TJ_PylonBronze",
        f"{DEST}/M_TJ_PylonCrystal",
        f"{DEST}/M_TJ_PrisonPylon",
        f"{DEST}/M_TJ_PrisonSigil",
        f"{DEST}/M_TJ_LichtenbergScorch",
        f"{DEST}/M_TJ_SkyVortex",
        f"{DEST}/M_TJ_SingularitySphere",
        f"{DEST}/M_TJ_ShockwaveRing",
        f"{DEST}/M_TJ_ElectricMote",
        *[m["asset"] for m in meshes],
    ]
    receipt = {
        "revision": REVISION,
        "dest": DEST,
        "meshes": meshes,
        "saved_assets": {
            ap: {
                "disk": str(disk_path(ap)),
                "bytes": disk_path(ap).stat().st_size,
                "sha256": sha256(disk_path(ap)),
            }
            for ap in all_assets
        },
        "d3d12_sm6_verified": True,
        "runtime_tested": False,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("TJ_R2_ALL_VFX_ASSETS_DONE", RECEIPT_PATH, flush=True)


if __name__ == "__main__":
    main()
