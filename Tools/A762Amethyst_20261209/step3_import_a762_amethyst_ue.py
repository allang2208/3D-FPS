"""Step 3: Import A762 Legendary "Arcane Amethyst Energy System" (魔力紫水晶能量系统) into UE 5.8.

Creates under /Game/Weapons/A762/V2_20261209/Amethyst/ (auto-covered by existing AlwaysCook):
  - Textures/T_A762Amethyst_{Body,Handguard,FactoryRearGrip,FactoryStock_Metal,FactoryStock_Rubber,Magazine,Flash_Hider}_{BC,R,N,Mask}
  - Textures/T_A762Amethyst_{Body,Handguard,FactoryRearGrip}_H  (v3.2 Linear Height: TC_DEFAULT + TCQ_HIGHEST, NeverStream=False!)
  - Textures/T_A762Amethyst_Crystal_Fracture  (1024px internal facet fracture depth map)
  - Materials/M_A762Amethyst_ArmorPOM  (SM6 v3.2 Single-Sampler Micro-POM + MagEnergy + ConductionWave, TwoSided=False)
  - Materials/MI_A762Amethyst_{Body,Handguard,FactoryRearGrip,FactoryStock_Metal,FactoryStock_Rubber,Magazine,Flash_Hider}
  - Materials/M_A762Amethyst_Gold  (Metallic=0.94 Brushed Champagne Gold + Reload ConductionWave, TwoSided=False)
  - Materials/M_A762Amethyst_Crystal  (SM6 v3.2 Multi-Layer Internal Crystal Parallax + OverloadAlpha + ConductionWave + EyeAdaptationInverse)
  - VFX/SM_A762Amethyst_MuzzleFlash & VFX/M_A762Amethyst_MuzzleFlash (Realistic angular violet + champagne-gold energy flame)
  - Audio/S_A762Amethyst_ReloadChime (48kHz/24-bit crisp crystalline resonance chime)
  - SK_A762_Amethyst_Manny (11 slots: 0..8 index parity with SK_A762_Manny + 9 Gold + 10 Crystal, 4 LODs, Non-Nanite)
  - Syncs Content/ColdSteelData/modular_outfits.json (hide_source_materials: [7, 8] for 3P/MP).
"""
import array
import hashlib
import json
import shutil
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
PROD = Path(r"F:\FPSGAMEData\ArtProduction\A762Amethyst_20261209")
TEX_SRC = PROD / "Textures"
EXP_DIR = PROD / "Exports"
VFX_SRC = PROD / "VFX"
AUD_SRC = PROD / "Audio"

V2_GAME = "/Game/Weapons/A762/V2_20261209"
AM_GAME = f"{V2_GAME}/Amethyst"
SRC_SK = "/Game/Weapons/A762/Integrated20260920/SK_A762_Manny"
DST_SK = f"{AM_GAME}/SK_A762_Amethyst_Manny"

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
AU = u.GeometryScript_AssetUtils
Q = u.GeometryScript_MeshQueries
LU = u.GeometryScript_List
ED = u.GeometryScript_MeshEdits
UVS = u.GeometryScript_UVs
NRM = u.GeometryScript_Normals
MATS = u.GeometryScript_Materials
BW = u.GeometryScript_BoneWeights
S = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

REV_TAG = "A762Amethyst_20261209_v4_4"


def sha_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def persist(obj):
    obj.modify()
    if not E.save_loaded_asset(obj, False):
        raise RuntimeError(f"Save failed: {obj.get_path_name()}")
    return obj


def wire(src, spin: str, dst, dpin: str):
    if not L.connect_material_expressions(src, spin, dst, dpin):
        raise RuntimeError(f"Failed wiring {src.get_name()}.{spin} -> {dst.get_name()}.{dpin}")


def pick(result, cls):
    return next(x for x in result if isinstance(x, cls)) if isinstance(result, tuple) else result


def ids(fn, *args):
    return LU.convert_index_list_to_array(pick(fn(*args), u.GeometryScriptIndexList))


def check_ok(result, label):
    pins = [x for x in result if isinstance(x, u.GeometryScriptOutcomePins)] if isinstance(result, tuple) else []
    if pins and pins[0] != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f"{label} failed: {pins}")


def get_or_create_mat(dest_dir: str, name: str) -> u.Material:
    pkg = f"{dest_dir}/{name}"
    if E.does_asset_exist(pkg):
        mat = u.load_asset(pkg)
        L.delete_all_material_expressions(mat)
    else:
        mat = A.create_asset(name, dest_dir, u.Material, u.MaterialFactoryNew())
    if not isinstance(mat, u.Material):
        raise RuntimeError(f"Failed to create material {pkg}")
    return mat


def import_one_tex(fp: Path, dest_dir: str, tname: str, kind: str):
    if not fp.exists():
        raise FileNotFoundError(f"Missing texture PNG: {fp}")
    pkg = f"{dest_dir}/{tname}"
    fsha = sha_file(fp)
    existing = u.load_asset(pkg) if E.does_asset_exist(pkg) else None
    if existing is not None and E.get_metadata_tag(existing, "A762AmethystTexSHA") == fsha:
        return existing

    task = u.AssetImportTask()
    task.filename = str(fp)
    task.destination_path = dest_dir
    task.destination_name = tname
    task.automated = True
    task.replace_existing = True
    task.save = False
    A.import_asset_tasks([task])

    tx = u.load_asset(pkg)
    if not tx:
        raise RuntimeError(f"Texture import failed: {fp}")
    tx.set_editor_property("never_stream", False)
    tx.set_editor_property("virtual_texture_streaming", False)

    if kind == "BC":
        tx.set_editor_property("srgb", True)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
    elif kind == "R":
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_GRAYSCALE)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
    elif kind == "N":
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_NORMAL_MAP)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
        try:
            tx.set_editor_property("flip_green_channel", False)
        except Exception:
            pass
    elif kind == "H":
        # v3.2 Weapon Micro-POM Linear Height standard: TC_DEFAULT + TCQ_HIGHEST (NEVER TC_Grayscale!)
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tx.set_editor_property("compression_quality", u.TextureCompressionQuality.TCQ_HIGHEST)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_SPECULAR)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
        tx.set_editor_property("max_texture_size", 1024)
    elif kind == "Fracture":
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tx.set_editor_property("compression_no_alpha", False)
        tx.set_editor_property("address_x", u.TextureAddress.TA_WRAP)
        tx.set_editor_property("address_y", u.TextureAddress.TA_WRAP)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
    else:  # Mask (RGBA: R=Edge, G=Metallic, B=AO, A=MagCrystalMask)
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
        tx.set_editor_property("compression_no_alpha", False)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_SPECULAR)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)

    E.set_metadata_tag(tx, "A762AmethystTexSHA", fsha)
    persist(tx)
    u.log(f"IMPORTED_AMETHYST_TEX: {pkg} ({kind})")
    return tx


def import_all_textures():
    """Import V4.3 focused textures ONLY (Body 4K+H, Handguard 2K+H, Flash_Hider 1K, Crystal_Fracture 1K).
    Factory slots 2..5 (Grip, Stock_Metal, Stock_Rubber, Magazine) preserve factory SK_A762_Manny materials verbatim!
    """
    tex_dest = f"{AM_GAME}/Textures"
    out = {}
    h_slots = {"Body", "Handguard"}
    for short in ("Body", "Handguard", "Flash_Hider"):
        out[short] = {}
        for suf in ("BC", "R", "N", "Mask"):
            out[short][suf] = import_one_tex(TEX_SRC / f"T_A762Amethyst_{short}_{suf}.png", tex_dest, f"T_A762Amethyst_{short}_{suf}", suf)
        if short in h_slots:
            out[short]["H"] = import_one_tex(TEX_SRC / f"T_A762Amethyst_{short}_H.png", tex_dest, f"T_A762Amethyst_{short}_H", "H")
    out["CrystalFracture"] = import_one_tex(TEX_SRC / "T_A762Amethyst_Crystal_Fracture.png", tex_dest, "T_A762Amethyst_Crystal_Fracture", "Fracture")
    return out


def build_armor_pom_master(mat_dest: str, default_pack: dict) -> u.Material:
    """Build M_A762Amethyst_ArmorPOM: SM6 v3.2 single-sampler tangent-space micro-POM
    (hex honeycomb grip & panel bevel relief) + dynamic MagEnergy (dim/surge translucent amethyst mag)
    + upward Reload ConductionWave shimmer!
    """
    pom_hlsl = """
    float distCam = length(P - Cam);
    float distFade = 1.0 - smoothstep(140.0, 280.0, distCam);

    float3 vTS = normalize(ViewTS + float3(0.0, 0.0, 1e-4));
    float viewN = saturate(vTS.z);
    float grazeFade = smoothstep(0.16, 0.40, viewN);

    float2 uvHit = UV;
    float hitH = 0.65;
    float pomShadow = 1.0;
    float2 gradUV = float2(0.0, 0.0);

    float3 bc = float3(0.7, 0.7, 0.72);
    float3 nBl = float3(0.0, 0.0, 1.0);
    float rVal = 0.38;
    float4 msk = float4(0.0, 0.0, 1.0, 0.0);

    #if PIXELSHADER && !RAYHITGROUPSHADER
    {
        float2 gx = ddx(UV);
        float2 gy = ddy(UV);
        // v3.2 suppress-spike 1.40x mip bias during height trace -> crisp hex micro-POM, zero aliasing!
        float2 gxH = gx * 1.40;
        float2 gyH = gy * 1.40;

        float pomDepthCm = clamp(POM_DepthCm, 0.0, 0.16) * distFade * grazeFade;
        [branch] if (pomDepthCm > 0.006)
        {
            float span = max(8.0, UVSpan_Cm);
            float2 maxOffCm = -(vTS.xy) * (pomDepthCm / max(0.38, viewN));
            float offLen = length(maxOffCm);
            if (offLen > 0.18) maxOffCm *= (0.18 / offLen);
            float2 maxOffUV = maxOffCm / span;

            const int STEPS = 10;
            float invS = 1.0 / (float)STEPS;
            float prevT = 0.0, curT = 0.50;
            float curH = 0.65;
            bool hitFound = false;

            [loop] for (int i = 0; i <= STEPS; ++i)
            {
                float t = (float)i * invS;
                float2 uT = clamp(UV + (t - 0.50) * maxOffUV, float2(0.001, 0.001), float2(0.999, 0.999));
                float hT = Texture2DSampleGrad(TexH, TexHSampler, uT, gxH, gyH).r;
                if ((1.0 - t) <= hT) { curT = t; curH = hT; hitFound = true; break; }
                prevT = t; curH = hT;
            }
            float hitT = curT;
            if (hitFound && curT > 0.0)
            {
                float loT = prevT, hiT = curT;
                [unroll] for (int b = 0; b < 3; ++b)
                {
                    float midT = 0.5 * (loT + hiT);
                    float2 uM = clamp(UV + (midT - 0.50) * maxOffUV, float2(0.001, 0.001), float2(0.999, 0.999));
                    float hM = Texture2DSampleGrad(TexH, TexHSampler, uM, gxH, gyH).r;
                    if (hM >= (1.0 - midT)) { hiT = midT; curH = hM; } else { loT = midT; }
                }
                hitT = 0.5 * (loT + hiT);
            }
            uvHit = clamp(UV + (hitT - 0.50) * maxOffUV, float2(0.001, 0.001), float2(0.999, 0.999));
            hitH = curH;

            float2 shDirUV = float2(0.032, -0.036) / span * distFade;
            float shOcc = 0.0;
            [unroll] for (int s = 1; s <= 3; ++s)
            {
                float sf = (float)s * 0.3333;
                float2 uS = clamp(uvHit + shDirUV * sf, float2(0.001, 0.001), float2(0.999, 0.999));
                float hSh = Texture2DSampleGrad(TexH, TexHSampler, uS, gxH, gyH).r;
                shOcc = max(shOcc, (hSh - (hitH + sf * 0.16)) * 2.1);
            }
            pomShadow = clamp(1.0 - shOcc * 0.34 * distFade, 0.62, 1.0);

            float eps = 0.0014;
            float hXp = Texture2DSampleGrad(TexH, TexHSampler, clamp(uvHit + float2(eps, 0.0), 0.001, 0.999), gxH, gyH).r;
            float hYp = Texture2DSampleGrad(TexH, TexHSampler, clamp(uvHit + float2(0.0, eps), 0.001, 0.999), gxH, gyH).r;
            gradUV = float2(hitH - hXp, hitH - hYp) * (0.24 * distFade);
        }

        bc   = Texture2DSampleGrad(TexBC,   TexHSampler, uvHit, gx, gy).rgb;
        nBl  = UnpackNormalMap(Texture2DSampleGrad(TexN, TexHSampler, uvHit, gx, gy));
        rVal = Texture2DSampleGrad(TexR,    TexHSampler, uvHit, gx, gy).r;
        msk  = Texture2DSampleGrad(TexMask, TexHSampler, uvHit, gx, gy);
    }
    #else
    {
        bc   = Texture2DSampleLevel(TexBC,   TexHSampler, uvHit, 1.0).rgb;
        nBl  = UnpackNormalMap(Texture2DSampleLevel(TexN, TexHSampler, uvHit, 1.0));
        rVal = Texture2DSampleLevel(TexR,    TexHSampler, uvHit, 1.0).r;
        msk  = Texture2DSampleLevel(TexMask, TexHSampler, uvHit, 1.0);
    }
    #endif

    float finalAO = clamp(lerp(0.36, 1.0, msk.b) * pomShadow, 0.32, 1.0);
    float met = saturate(msk.g) * MetallicScale;
    float rough = clamp(rVal * RoughnessScale, 0.12, 0.92);

    // V4.4 Focused Upward Reload Conduction Shimmer along lower magwell bevel seams ONLY (zero white/gray wash on porcelain!)
    float zNorm = 1.0 - UV1.y;
    float waveDist = abs(zNorm - ConductionWave);
    float lowerFocus = smoothstep(0.76, 0.22, zNorm);
    float waveBand = exp(-waveDist * waveDist * 115.0) * lowerFocus * step(-0.04, ConductionWave) * step(ConductionWave, 1.25);
    float3 waveEmit = float3(0.60, 0.12, 1.0) * waveBand * (0.12 + 0.90 * msk.r) * ConductionMask;

    float3 col = saturate(bc * lerp(0.56, 1.03, finalAO));
    Metallic = met;
    AO = finalAO;
    Emissive = waveEmit * EyeInv;
    NormalTS = normalize(float3(nBl.xy * NormalStrength + gradUV, max(0.28, nBl.z)));
    return float4(col, rough);
    """

    mat = get_or_create_mat(mat_dest, "M_A762Amethyst_ArmorPOM")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_nanite", False)
    mat.set_editor_property("tangent_space_normal", True)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -960, -140)
    uv0.set_editor_property("coordinate_index", 0)
    uv1 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -960, -60)
    uv1.set_editor_property("coordinate_index", 1)
    wpos = L.create_material_expression(mat, u.MaterialExpressionWorldPosition, -960, 40)
    wpos.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    cam_pos = L.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -960, 120)
    cam_vec = L.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, -1160, 220)
    cam_ts = L.create_material_expression(mat, u.MaterialExpressionTransform, -960, 220)
    cam_ts.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    cam_ts.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    wire(cam_vec, "", cam_ts, "")

    n_eye = L.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -1120, 320)
    n_eclamp = L.create_material_expression(mat, u.MaterialExpressionClamp, -960, 320)
    n_eclamp.set_editor_property("min_default", 0.38)
    n_eclamp.set_editor_property("max_default", 2.15)
    wire(n_eye, "", n_eclamp, "")

    def tex_p(name, tex, stype, yoff):
        n = L.create_material_expression(mat, u.MaterialExpressionTextureObjectParameter, -960, yoff)
        n.set_editor_property("parameter_name", name)
        n.set_editor_property("texture", tex)
        n.set_editor_property("sampler_type", stype)
        return n

    def sca_p(name, val, yoff):
        n = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -680, yoff)
        n.set_editor_property("parameter_name", name)
        n.set_editor_property("default_value", float(val))
        return n

    inputs_cfg = [
        ("UV", uv0, ""),
        ("UV1", uv1, ""),
        ("P", wpos, ""),
        ("Cam", cam_pos, ""),
        ("ViewTS", cam_ts, ""),
        ("EyeInv", n_eclamp, ""),
        ("TexBC", tex_p("TexBC", default_pack["BC"], u.MaterialSamplerType.SAMPLERTYPE_COLOR, 440), ""),
        ("TexN", tex_p("TexN", default_pack["N"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, 540), ""),
        ("TexR", tex_p("TexR", default_pack["R"], u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE, 640), ""),
        ("TexMask", tex_p("TexMask", default_pack["Mask"], u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, 740), ""),
        ("TexH", tex_p("TexH", default_pack["H"], u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, 840), ""),
        ("POM_DepthCm", sca_p("POM_DepthCm", 0.085, -140), ""),
        ("UVSpan_Cm", sca_p("UVSpan_Cm", 38.0, -70), ""),
        ("NormalStrength", sca_p("NormalStrength", 1.15, 0), ""),
        ("MetallicScale", sca_p("MetallicScale", 1.0, 70), ""),
        ("RoughnessScale", sca_p("RoughnessScale", 1.0, 140), ""),
        ("OverloadAlpha", sca_p("OverloadAlpha", 0.0, 210), ""),
        ("ConductionWave", sca_p("ConductionWave", -1.0, 280), ""),
        ("ConductionMask", sca_p("ConductionMask", 0.0, 350), ""),
    ]

    custom = L.create_material_expression(mat, u.MaterialExpressionCustom, -320, 40)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT4)
    custom.set_editor_property("description", "V32_Weapon_Armor_MicroPOM")
    custom.set_editor_property("code", pom_hlsl)

    c_inputs = []
    for nm, _, _ in inputs_cfg:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        c_inputs.append(ci)
    custom.set_editor_property("inputs", c_inputs)

    out_defs = [
        ("Metallic", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("AO", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("Emissive", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("NormalTS", u.CustomMaterialOutputType.CMOT_FLOAT3),
    ]
    c_outs = []
    for onm, otype in out_defs:
        co = u.CustomOutput()
        co.set_editor_property("output_name", onm)
        co.set_editor_property("output_type", otype)
        c_outs.append(co)
    custom.set_editor_property("additional_outputs", c_outs)

    for nm, node, spin in inputs_cfg:
        wire(node, spin, custom, nm)

    m_rgb = L.create_material_expression(mat, u.MaterialExpressionComponentMask, -80, -40)
    m_rgb.set_editor_property("r", True); m_rgb.set_editor_property("g", True); m_rgb.set_editor_property("b", True); m_rgb.set_editor_property("a", False)
    wire(custom, "", m_rgb, "")

    m_a = L.create_material_expression(mat, u.MaterialExpressionComponentMask, -80, 40)
    m_a.set_editor_property("r", False); m_a.set_editor_property("g", False); m_a.set_editor_property("b", False); m_a.set_editor_property("a", True)
    wire(custom, "", m_a, "")

    n_spec = L.create_material_expression(mat, u.MaterialExpressionConstant, -80, 120)
    n_spec.set_editor_property("r", 0.52)

    L.connect_material_property(m_rgb, "", u.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(custom, "Metallic", u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(n_spec, "", u.MaterialProperty.MP_SPECULAR)
    L.connect_material_property(m_a, "", u.MaterialProperty.MP_ROUGHNESS)
    L.connect_material_property(custom, "NormalTS", u.MaterialProperty.MP_NORMAL)
    L.connect_material_property(custom, "AO", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    L.connect_material_property(custom, "Emissive", u.MaterialProperty.MP_EMISSIVE_COLOR)

    L.recompile_material(mat)
    E.set_metadata_tag(mat, "A762AmethystRev", REV_TAG)
    persist(mat)
    u.log("BUILT_AMETHYST_MASTER: M_A762Amethyst_ArmorPOM (SM6 v3.2 Micro-POM)")
    return mat


def build_armor_mi(mname, mat_dest, parent, pack, fallback_h, pom_cm, uv_span, nrm_str, cond_mask):
    pkg = f"{mat_dest}/{mname}"
    if E.does_asset_exist(pkg):
        mi = u.load_asset(pkg)
        L.clear_all_material_instance_parameters(mi)
        mi.set_editor_property("parent", parent)
    else:
        mi = A.create_asset(mname, mat_dest, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        mi.set_editor_property("parent", parent)

    bpo = mi.get_editor_property("base_property_overrides")
    bpo.set_editor_property("override_two_sided", True)
    bpo.set_editor_property("two_sided", False)
    mi.set_editor_property("base_property_overrides", bpo)

    L.set_material_instance_texture_parameter_value(mi, "TexBC", pack["BC"])
    L.set_material_instance_texture_parameter_value(mi, "TexN", pack["N"])
    L.set_material_instance_texture_parameter_value(mi, "TexR", pack["R"])
    L.set_material_instance_texture_parameter_value(mi, "TexMask", pack["Mask"])
    L.set_material_instance_texture_parameter_value(mi, "TexH", pack.get("H", fallback_h))
    L.set_material_instance_scalar_parameter_value(mi, "POM_DepthCm", float(pom_cm))
    L.set_material_instance_scalar_parameter_value(mi, "UVSpan_Cm", float(uv_span))
    L.set_material_instance_scalar_parameter_value(mi, "NormalStrength", float(nrm_str))
    L.set_material_instance_scalar_parameter_value(mi, "ConductionMask", float(cond_mask))
    L.set_material_instance_scalar_parameter_value(mi, "OverloadAlpha", 0.0)
    L.set_material_instance_scalar_parameter_value(mi, "ConductionWave", -1.0)

    L.update_material_instance(mi)
    E.set_metadata_tag(mi, "A762AmethystRev", REV_TAG)
    persist(mi)
    u.log(f"BUILT_AMETHYST_MI: {pkg} (POM={pom_cm:.3f}cm)")
    return mi


def build_gold_material(mat_dest: str) -> u.Material:
    """Dedicated Metallic=0.94 Brushed Champagne-Gold trim & magwell conduction material (TwoSided=False)."""
    hlsl = """
    float zNorm = 1.0 - UV1.y;
    // Fine anisotropic brushed satin grain along world UV0 + rich warm horology-grade 18K champagne-gold CNC sheen!
    float grain = sin(UV0.y * 480.0 + sin(UV0.x * 36.0) * 1.5) * 0.5 + 0.5;
    float3 goldBase = float3(0.88, 0.64, 0.24) * (0.88 + 0.16 * grain);
    // V4.4 Focused sharp royal-violet conduction pulse traveling up the gold magwell rim (no bleached white bolt catch!)
    float waveDist = abs(zNorm - ConductionWave);
    float magwellPath = smoothstep(0.82, 0.18, zNorm);
    float waveBand = exp(-waveDist * waveDist * 98.0) * magwellPath * step(-0.05, ConductionWave) * step(ConductionWave, 1.25);
    float3 pulseCol = lerp(float3(0.66, 0.14, 1.0), float3(0.95, 0.66, 1.0), pow(saturate(waveBand), 1.6)) * waveBand * 4.8 * EyeInv;
    Emissive = pulseCol;
    RoughOut = lerp(0.24, 0.33, grain);
    return goldBase;
    """
    mat = get_or_create_mat(mat_dest, "M_A762Amethyst_Gold")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_nanite", False)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -780, -100)
    uv0.set_editor_property("coordinate_index", 0)
    uv1 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -780, -20)
    uv1.set_editor_property("coordinate_index", 1)
    n_wave = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -780, 60)
    n_wave.set_editor_property("parameter_name", "ConductionWave")
    n_wave.set_editor_property("default_value", -1.0)
    n_eye = L.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -940, 140)
    n_eclamp = L.create_material_expression(mat, u.MaterialExpressionClamp, -780, 140)
    n_eclamp.set_editor_property("min_default", 0.38)
    n_eclamp.set_editor_property("max_default", 2.15)
    wire(n_eye, "", n_eclamp, "")

    custom = L.create_material_expression(mat, u.MaterialExpressionCustom, -420, 0)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", "ChampagneGold_Conduction")
    custom.set_editor_property("code", hlsl)
    c_in = []
    for nm in ("UV0", "UV1", "ConductionWave", "EyeInv"):
        ci = u.CustomInput(); ci.set_editor_property("input_name", nm); c_in.append(ci)
    custom.set_editor_property("inputs", c_in)
    co1 = u.CustomOutput(); co1.set_editor_property("output_name", "Emissive"); co1.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    co2 = u.CustomOutput(); co2.set_editor_property("output_name", "RoughOut"); co2.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    custom.set_editor_property("additional_outputs", [co1, co2])

    wire(uv0, "", custom, "UV0")
    wire(uv1, "", custom, "UV1")
    wire(n_wave, "", custom, "ConductionWave")
    wire(n_eclamp, "", custom, "EyeInv")

    n_met = L.create_material_expression(mat, u.MaterialExpressionConstant, -180, 100)
    n_met.set_editor_property("r", 0.96)
    n_spec = L.create_material_expression(mat, u.MaterialExpressionConstant, -180, 160)
    n_spec.set_editor_property("r", 0.62)

    L.connect_material_property(custom, "", u.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(n_met, "", u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(n_spec, "", u.MaterialProperty.MP_SPECULAR)
    L.connect_material_property(custom, "RoughOut", u.MaterialProperty.MP_ROUGHNESS)
    L.connect_material_property(custom, "Emissive", u.MaterialProperty.MP_EMISSIVE_COLOR)

    L.recompile_material(mat)
    E.set_metadata_tag(mat, "A762AmethystRev", REV_TAG)
    persist(mat)
    u.log("BUILT_AMETHYST_GOLD: M_A762Amethyst_Gold (Metallic=0.94)")
    return mat


def build_crystal_parallax_material(mat_dest: str, frac_tex) -> u.Material:
    """Build M_A762Amethyst_Crystal (V4.4): SM6 v3.2 Multi-Layer Internal Gemstone Refraction Parallax!
    - Deep jewel-box royal-amethyst refraction (ZERO chunky mosaic, ZERO pastel pink washout even at Overload=1.0!).
    - Crisp facet edge Fresnel gleam + pinpoint diamond-dust glints + razor-thin internal violet-white lightning veins!
    - UV1.x > 0.5 identifies AM_Magwell_CrystalConduit so MagEnergy dims it on MagOut & surges it on MagInsert!
    - EyeAdaptationInverse [0.38..2.15]: crisp realistic sparkle day & night, zero white-out!
    """
    hlsl = """
    float3 vTS = normalize(ViewTS + float3(0.0, 0.0, 1e-4));
    float viewN = saturate(vTS.z);
    float fresnel = pow(1.0 - viewN, 3.2);
    float rimEdge = pow(1.0 - viewN, 5.2);

    // V4.4 3-stratum translucent gemstone refraction parallax along view ray!
    float2 par1 = -(vTS.xy / max(0.35, viewN)) * 0.048;
    float2 par2 = -(vTS.xy / max(0.35, viewN)) * 0.118;

    float4 s0 = Texture2DSample(FracTex, FracTexSampler, UV0 * 1.15);
    float4 s1 = Texture2DSample(FracTex, FracTexSampler, UV0 * 1.55 + par1 + float2(0.19, 0.31));
    float4 s2 = Texture2DSample(FracTex, FracTexSampler, UV0 * 2.20 + par2 + float2(0.47, -0.23));

    // Smooth translucent caustic depth + razor-sharp internal cleavage fissures + pinpoint sparkles
    float caustic = saturate(s0.r * 0.50 + s1.r * 0.35 + s2.r * 0.15);
    float depthCore = saturate(s0.b * 0.45 + s1.b * 0.55);
    float facet = smoothstep(0.16, 0.88, caustic);
    float deepVeins = pow(saturate(s1.g * 0.58 + s2.g * 0.82), 1.55);
    float sparkle = pow(saturate(s0.a * 0.65 + s2.a * 0.90), 2.0);

    float ov = saturate(OverloadAlpha);
    // Animated crackling violet-white internal cleavage lightning arcs as OverloadAlpha builds!
    float arcWave = 0.5 + 0.5 * sin(Time * (5.2 + ov * 14.0) + UV0.x * 24.0 + s2.r * 12.0);
    float arcFlash = pow(saturate(deepVeins * (0.35 + 0.90 * arcWave)), 1.9);

    // V4.4 Deep Saturated Royal-Amethyst palette (stays rich violet even at 20-stack overload — NEVER washed pink!)
    float3 obsidianViolet = float3(0.025, 0.002, 0.095);
    float3 royalAmethyst  = float3(0.32,  0.022, 0.80);
    float3 vividViolet    = float3(0.56,  0.085, 1.00);
    float3 arcWhite       = float3(0.95,  0.76,  1.00);

    // Magwell inner crystal conduit ring (UV1.x > 0.5) responds directly to MagEnergy (dims on MagOut, surges on MagInsert!)
    float isMagConduit = saturate((UV1.x - 0.5) * 4.0);
    float magScale = lerp(1.0, lerp(0.08, 1.05, saturate(MagEnergy)) + max(0.0, MagEnergy - 1.0) * 2.1, isMagConduit);

    float3 surfCol = lerp(obsidianViolet, royalAmethyst, facet * 0.78 + fresnel * 0.25) * lerp(1.0, lerp(0.30, 1.05, saturate(MagEnergy)), isMagConduit);

    // Rich internal gemstone refraction glow (base stays deep royal violet; crackling arcs provide violet-white peak contrast!)
    float baseIntensity = lerp(0.46, 1.55, ov);
    float3 internalGlow = lerp(float3(0.22, 0.014, 0.68), vividViolet, facet * depthCore) * (0.28 + 0.72 * depthCore) * baseIntensity;
    float3 veinArc = lerp(float3(0.58, 0.14, 1.0), arcWhite, smoothstep(0.32, 0.88, ov)) * arcFlash * lerp(0.32, 5.2, ov);
    float3 rimGlint = lerp(float3(0.72, 0.30, 1.0), arcWhite, ov * 0.55) * (rimEdge * 0.95 + sparkle * 1.85);

    // Focused Reload Conduction ignition flash sweeping upward from magwell conduit into receiver core!
    float zNorm = 1.0 - UV1.y;
    float waveBand = exp(-pow(zNorm - ConductionWave, 2.0) * 34.0) * step(-0.04, ConductionWave) * step(ConductionWave, 1.35);
    float3 condFlash = lerp(float3(0.72, 0.22, 1.0), arcWhite, saturate(waveBand)) * waveBand * 5.2;

    Emissive = ((internalGlow + veinArc + rimGlint) * magScale + condFlash) * EyeInv;
    RoughOut = lerp(0.11, 0.19, 1.0 - facet);
    return surfCol;
    """
    mat = get_or_create_mat(mat_dest, "M_A762Amethyst_Crystal")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_nanite", False)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -920, -140)
    uv0.set_editor_property("coordinate_index", 0)
    uv1 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -920, -60)
    uv1.set_editor_property("coordinate_index", 1)
    cam_vec = L.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, -1120, 40)
    cam_ts = L.create_material_expression(mat, u.MaterialExpressionTransform, -920, 40)
    cam_ts.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    cam_ts.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    wire(cam_vec, "", cam_ts, "")
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -920, 120)

    n_ov = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -920, 200)
    n_ov.set_editor_property("parameter_name", "OverloadAlpha")
    n_ov.set_editor_property("default_value", 0.14)
    n_mag = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -920, 260)
    n_mag.set_editor_property("parameter_name", "MagEnergy")
    n_mag.set_editor_property("default_value", 1.0)
    n_wave = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -920, 320)
    n_wave.set_editor_property("parameter_name", "ConductionWave")
    n_wave.set_editor_property("default_value", -1.0)

    n_eye = L.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -1100, 390)
    n_eclamp = L.create_material_expression(mat, u.MaterialExpressionClamp, -920, 390)
    n_eclamp.set_editor_property("min_default", 0.38)
    n_eclamp.set_editor_property("max_default", 2.15)
    wire(n_eye, "", n_eclamp, "")

    n_tex = L.create_material_expression(mat, u.MaterialExpressionTextureObjectParameter, -920, 480)
    n_tex.set_editor_property("parameter_name", "FracTex")
    n_tex.set_editor_property("texture", frac_tex)
    n_tex.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

    custom = L.create_material_expression(mat, u.MaterialExpressionCustom, -420, 40)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", "V44_Amethyst_GemParallax")
    custom.set_editor_property("code", hlsl)
    c_in = []
    for nm in ("UV0", "UV1", "ViewTS", "Time", "OverloadAlpha", "MagEnergy", "ConductionWave", "EyeInv", "FracTex"):
        ci = u.CustomInput(); ci.set_editor_property("input_name", nm); c_in.append(ci)
    custom.set_editor_property("inputs", c_in)
    co1 = u.CustomOutput(); co1.set_editor_property("output_name", "Emissive"); co1.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    co2 = u.CustomOutput(); co2.set_editor_property("output_name", "RoughOut"); co2.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    custom.set_editor_property("additional_outputs", [co1, co2])

    wire(uv0, "", custom, "UV0")
    wire(uv1, "", custom, "UV1")
    wire(cam_ts, "", custom, "ViewTS")
    wire(t_node, "", custom, "Time")
    wire(n_ov, "", custom, "OverloadAlpha")
    wire(n_mag, "", custom, "MagEnergy")
    wire(n_wave, "", custom, "ConductionWave")
    wire(n_eclamp, "", custom, "EyeInv")
    wire(n_tex, "", custom, "FracTex")

    n_met = L.create_material_expression(mat, u.MaterialExpressionConstant, -160, 120)
    n_met.set_editor_property("r", 0.30)
    n_spec = L.create_material_expression(mat, u.MaterialExpressionConstant, -160, 180)
    n_spec.set_editor_property("r", 0.68)

    L.connect_material_property(custom, "", u.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(n_met, "", u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(n_spec, "", u.MaterialProperty.MP_SPECULAR)
    L.connect_material_property(custom, "RoughOut", u.MaterialProperty.MP_ROUGHNESS)
    L.connect_material_property(custom, "Emissive", u.MaterialProperty.MP_EMISSIVE_COLOR)

    L.recompile_material(mat)
    E.set_metadata_tag(mat, "A762AmethystRev", REV_TAG)
    persist(mat)
    u.log("BUILT_AMETHYST_CRYSTAL: M_A762Amethyst_Crystal (V4.4 Gem Parallax + MagConduit)")
    return mat


def build_muzzle_flash_assets():
    """Import realistic angular crystalline violet+champagne-gold muzzle flash SM + Additive Unlit material!"""
    vfx_dest = f"{AM_GAME}/VFX"
    # 1) Material: champagne-gold core (UV.x=0..0.38) -> vivid violet crystalline prongs (UV.x=0.38..1.0)!
    # CRITICAL UE 5.8 BLEND_ADDITIVE contract: MUST connect BOTH MP_EMISSIVE_COLOR and MP_OPACITY!
    hlsl = """
    float u = saturate(UV.x);
    float edge = 1.0 - abs(UV.y - 0.5) * 1.65;
    float facet = smoothstep(0.0, 0.34, edge);
    // Internal crystalline plasma filament streaks (organic jagged fire rather than flat cartoon gradient!)
    float fil = 0.68 + 0.32 * sin(UV.y * 22.0 + u * 16.0) * cos(u * 26.0 - UV.y * 10.0);
    float3 hotWhiteGold = float3(1.0, 0.95, 0.72);
    float3 goldCore     = float3(1.0, 0.76, 0.26);
    float3 violetProng  = float3(0.64, 0.12, 1.00);
    float3 deepTip      = float3(0.38, 0.04, 0.88);
    float3 col = lerp(hotWhiteGold, goldCore, smoothstep(0.0, 0.24, u));
    col = lerp(col, violetProng, smoothstep(0.22, 0.56, u));
    col = lerp(col, deepTip, smoothstep(0.62, 0.96, u));
    float ridge = pow(saturate(facet), 0.78);
    float alpha = saturate(pow(1.0 - u, 1.15) * (0.42 + 0.58 * ridge) * fil * Opacity);
    AlphaOut = alpha;
    return col * alpha * Intensity * EyeInv;
    """
    mat = get_or_create_mat(vfx_dest, "M_A762Amethyst_MuzzleFlash")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)

    uv = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -700, -80)
    n_op = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -700, 0)
    n_op.set_editor_property("parameter_name", "Opacity"); n_op.set_editor_property("default_value", 1.0)
    n_int = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -700, 80)
    n_int.set_editor_property("parameter_name", "Intensity"); n_int.set_editor_property("default_value", 6.5)
    n_eye = L.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -880, 160)
    n_eclamp = L.create_material_expression(mat, u.MaterialExpressionClamp, -700, 160)
    n_eclamp.set_editor_property("min_default", 0.45); n_eclamp.set_editor_property("max_default", 2.25)
    wire(n_eye, "", n_eclamp, "")

    custom = L.create_material_expression(mat, u.MaterialExpressionCustom, -360, 0)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", "Amethyst_AngularMuzzleFlash")
    custom.set_editor_property("code", hlsl)
    c_in = []
    for nm in ("UV", "Opacity", "Intensity", "EyeInv"):
        ci = u.CustomInput(); ci.set_editor_property("input_name", nm); c_in.append(ci)
    custom.set_editor_property("inputs", c_in)
    co_a = u.CustomOutput()
    co_a.set_editor_property("output_name", "AlphaOut")
    co_a.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    custom.set_editor_property("additional_outputs", [co_a])
    wire(uv, "", custom, "UV")
    wire(n_op, "", custom, "Opacity")
    wire(n_int, "", custom, "Intensity")
    wire(n_eclamp, "", custom, "EyeInv")
    L.connect_material_property(custom, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.connect_material_property(custom, "AlphaOut", u.MaterialProperty.MP_OPACITY)
    L.recompile_material(mat)
    persist(mat)

    # 1b) Dedicated Vent Mist Material (M_A762Amethyst_VentMist): Slender wispy rising cold arcane vapor tendrils!
    mist_hlsl = """
    // Stretched vertical vapor tendril profile (slender rising wisps from upper vents, NOT round purple smoke blobs!)
    float2 p = (UV - 0.5) * float2(2.65, 2.05);
    float curl = sin(p.y * 3.8 + Seed) * 0.22 + cos(p.y * 7.2 + Seed * 1.7) * 0.10;
    float r = length(float2(p.x + curl, p.y));
    float w1 = sin((p.x + curl) * 5.6 + Seed) * cos(p.y * 3.6 + Seed * 1.7);
    float w2 = sin((p.x + curl) * 11.5 + sin(p.y * 6.8) + Seed * 2.4);
    float w3 = sin(p.x * 18.0 + p.y * 13.0 + Seed * 3.1);
    float tendril = saturate(0.56 + 0.26 * w1 + 0.14 * w2 + 0.08 * w3);
    float edge = saturate(1.0 - r + w1 * 0.16);
    float mask = smoothstep(0.05, 0.52, edge) * tendril * saturate(edge * 1.45);
    return mask * Opacity;
    """
    m_mist = get_or_create_mat(vfx_dest, "M_A762Amethyst_VentMist")
    m_mist.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m_mist.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    m_mist.set_editor_property("two_sided", True)
    muv = L.create_material_expression(m_mist, u.MaterialExpressionTextureCoordinate, -900, -160)
    mseed = L.create_material_expression(m_mist, u.MaterialExpressionScalarParameter, -900, -80)
    mseed.set_editor_property("parameter_name", "Seed"); mseed.set_editor_property("default_value", 1.3)
    mop = L.create_material_expression(m_mist, u.MaterialExpressionScalarParameter, -900, 0)
    mop.set_editor_property("parameter_name", "Opacity"); mop.set_editor_property("default_value", 0.28)
    mcustom = L.create_material_expression(m_mist, u.MaterialExpressionCustom, -560, -100)
    mcustom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    mcustom.set_editor_property("description", "Amethyst_VentMistMask")
    mcustom.set_editor_property("code", mist_hlsl)
    mc_in = []
    for nm in ("UV", "Seed", "Opacity"):
        ci = u.CustomInput(); ci.set_editor_property("input_name", nm); mc_in.append(ci)
    mcustom.set_editor_property("inputs", mc_in)
    wire(muv, "", mcustom, "UV"); wire(mseed, "", mcustom, "Seed"); wire(mop, "", mcustom, "Opacity")
    mfade = L.create_material_expression(m_mist, u.MaterialExpressionDepthFade, -280, -100)
    mfade.set_editor_property("fade_distance_default", 2.0)
    wire(mcustom, "", mfade, "Opacity")
    L.connect_material_property(mfade, "", u.MaterialProperty.MP_OPACITY)

    mtint = L.create_material_expression(m_mist, u.MaterialExpressionVectorParameter, -900, 140)
    mtint.set_editor_property("parameter_name", "Tint"); mtint.set_editor_property("default_value", u.LinearColor(0.58, 0.16, 1.0, 1.0))
    mem = L.create_material_expression(m_mist, u.MaterialExpressionScalarParameter, -900, 260)
    mem.set_editor_property("parameter_name", "Emission"); mem.set_editor_property("default_value", 1.8)
    meye = L.create_material_expression(m_mist, u.MaterialExpressionEyeAdaptationInverse, -900, 340)
    meclamp = L.create_material_expression(m_mist, u.MaterialExpressionClamp, -700, 340)
    meclamp.set_editor_property("min_default", 0.45); meclamp.set_editor_property("max_default", 2.40)
    wire(meye, "", meclamp, "")
    mm1 = L.create_material_expression(m_mist, u.MaterialExpressionMultiply, -520, 180)
    wire(mtint, "", mm1, "A"); wire(mem, "", mm1, "B")
    mm2 = L.create_material_expression(m_mist, u.MaterialExpressionMultiply, -280, 220)
    wire(mm1, "", mm2, "A"); wire(meclamp, "", mm2, "B")
    L.connect_material_property(mm2, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.recompile_material(m_mist)
    persist(m_mist)
    u.log("BUILT_AMETHYST_VENT_MIST: M_A762Amethyst_VentMist")

    # 2) Import SM_A762Amethyst_MuzzleFlash.fbx (classic FbxFactory, Nanite=False, NoCollision, 1 LOD)
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    fbx_p = VFX_SRC / "SM_A762Amethyst_MuzzleFlash.fbx"
    task = u.AssetImportTask()
    task.filename = str(fbx_p)
    task.destination_path = vfx_dest
    task.destination_name = "SM_A762Amethyst_MuzzleFlash"
    task.automated = True
    task.replace_existing = True
    task.save = False
    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.auto_generate_collision = False
    # Blender exported 24.0 local units with object scale 0.01 (0.24m) -> scale x100 to exact 24.0 cm in UE!
    opts.static_mesh_import_data.import_uniform_scale = 100.0
    task.options = opts
    A.import_asset_tasks([task])

    sm = u.load_asset(f"{vfx_dest}/SM_A762Amethyst_MuzzleFlash")
    if not sm:
        raise RuntimeError("Failed to import SM_A762Amethyst_MuzzleFlash")
    bb = sm.get_bounding_box()
    bb_sz = bb.max - bb.min
    u.log(f"MUZZLE_FLASH_BBOX_CM: ({bb_sz.x:.2f}, {bb_sz.y:.2f}, {bb_sz.z:.2f})")
    if bb_sz.x < 12.0 or bb_sz.x > 40.0:
        raise RuntimeError(f"SM_A762Amethyst_MuzzleFlash unexpected cm size: {bb_sz}")
    sm.set_material(0, mat)
    try:
        ns = sm.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", False)
        sm.set_editor_property("nanite_settings", ns)
    except Exception:
        pass
    try:
        SM_SUB.remove_collisions(sm)
    except Exception:
        pass
    persist(sm)
    u.log("IMPORTED_AMETHYST_MUZZLE_FLASH: SM_A762Amethyst_MuzzleFlash + M_A762Amethyst_MuzzleFlash")


def import_reload_chime_audio():
    wav_p = AUD_SRC / "S_A762Amethyst_ReloadChime.wav"
    if not wav_p.exists():
        raise FileNotFoundError(f"Missing reload chime WAV: {wav_p}")
    aud_dest = f"{AM_GAME}/Audio"
    task = u.AssetImportTask()
    task.filename = str(wav_p)
    task.destination_path = aud_dest
    task.destination_name = "S_A762Amethyst_ReloadChime"
    task.automated = True
    task.replace_existing = True
    task.save = False
    A.import_asset_tasks([task])
    snd = u.load_asset(f"{aud_dest}/S_A762Amethyst_ReloadChime")
    if not snd:
        raise RuntimeError("Failed to import S_A762Amethyst_ReloadChime")
    persist(snd)
    u.log(f"IMPORTED_AMETHYST_AUDIO: {snd.get_path_name()}")


def append_bin_to_dm(dm, bin_path: Path, slot_idx: int, bone_weights_map):
    with bin_path.open("rb") as f:
        head = json.loads(f.readline().decode("utf-8"))
        nv, nt, n_uv = head["vertices"], head["triangles"], head["uv_sets"]

        def rd(code, cnt):
            arr = array.array(code)
            arr.fromfile(f, cnt)
            return arr

        pos = rd("f", nv * 3)
        tri = rd("i", nt * 3)
        nrm = rd("f", nt * 9)
        uvs = [rd("f", nt * 6) for _ in range(n_uv)]

    # Ensure 100% manifold topology for UE DynamicMesh: if any triangle reuses a directed edge
    # or exceeds 2 incident faces on an undirected edge (e.g. pinched crystal facet apex), detach its 3 corners
    # into fresh vertices (zero triangle loss; per-triangle normals & UVs are set explicitly below).
    pos_list = [(pos[3 * i], pos[3 * i + 1], pos[3 * i + 2]) for i in range(nv)]
    tri_list = []
    dir_edges = set()
    undir_counts = {}
    split_tris = 0
    for i in range(nt):
        a, b, c = int(tri[3 * i]), int(tri[3 * i + 1]), int(tri[3 * i + 2])
        if a == b or b == c or c == a:
            continue
        es = ((a, b), (b, c), (c, a))
        ues = tuple((x, y) if x < y else (y, x) for x, y in es)
        conflict = any(e in dir_edges for e in es) or any(undir_counts.get(ue, 0) >= 2 for ue in ues)
        if conflict:
            base_idx = len(pos_list)
            pos_list.append(pos_list[a])
            pos_list.append(pos_list[b])
            pos_list.append(pos_list[c])
            tri_list.append((base_idx, base_idx + 1, base_idx + 2, i))
            split_tris += 1
        else:
            for e, ue in zip(es, ues):
                dir_edges.add(e)
                undir_counts[ue] = undir_counts.get(ue, 0) + 1
            tri_list.append((a, b, c, i))
    if split_tris:
        u.log(f"MANIFOLD_DETACHED: {bin_path.name} split_tris={split_tris} (verts {nv}->{len(pos_list)})")

    verts_in = LU.convert_array_to_vector_list([u.Vector(p[0], p[1], p[2]) for p in pos_list])
    v_ids = ids(ED.add_vertices_to_mesh, dm, verts_in, True)

    bname = head.get("bone")
    if bname and bone_weights_map is not None:
        bw_list = bone_weights_map[bname]
        for vid in v_ids:
            BW.set_vertex_bone_weights(dm, vid, bw_list)

    tris_in = LU.convert_array_to_triangle_list([
        u.IntVector(v_ids[a], v_ids[b], v_ids[c]) for (a, b, c, _) in tri_list
    ])
    t_ids = ids(ED.add_triangles_to_mesh, dm, tris_in, 0, True)
    if len(t_ids) != len(tri_list) or any(t < 0 for t in t_ids):
        raise RuntimeError(f"Append triangles failed on {bin_path.name}: got {len(t_ids)} vs {len(tri_list)} (bad={sum(1 for t in t_ids if t < 0)})")

    for tid, (_, _, _, orig_i) in zip(t_ids, tri_list):
        MATS.set_triangle_material_id(dm, tid, int(slot_idx), True)
        b9 = orig_i * 9
        gn = u.GeometryScriptTriangle()
        gn.vector0 = u.Vector(nrm[b9], nrm[b9 + 1], nrm[b9 + 2])
        gn.vector1 = u.Vector(nrm[b9 + 3], nrm[b9 + 4], nrm[b9 + 5])
        gn.vector2 = u.Vector(nrm[b9 + 6], nrm[b9 + 7], nrm[b9 + 8])
        NRM.set_mesh_triangle_normals(dm, tid, gn, True)
        b6 = orig_i * 6
        for ch, ch_arr in enumerate(uvs):
            guv = u.GeometryScriptUVTriangle()
            guv.uv0 = u.Vector2D(ch_arr[b6], ch_arr[b6 + 1])
            guv.uv1 = u.Vector2D(ch_arr[b6 + 2], ch_arr[b6 + 3])
            guv.uv2 = u.Vector2D(ch_arr[b6 + 4], ch_arr[b6 + 5])
            UVS.set_mesh_triangle_u_vs(dm, ch, tid, guv, True)
    return len(tri_list)


def build_sk_amethyst(mats, manifest):
    """Build SK_A762_Amethyst_Manny using V4.3 focused scope:
    - ALWAYS read base DynamicMesh LOD0 & preserved factory slots from SRC_SK (SK_A762_Manny)!
    - PRESERVE VERBATIM (geometry + factory materials):
        slot 2 (M_A762_FactoryRearGrip), slot 3 (M_A762_FactoryStock_Metal),
        slot 4 (M_A762_FactoryStock_Rubber), slot 5 (M_A762_Magazine),
        slot 7 (MI_Manny_01), slot 8 (MI_Manny_02).
    - REPLACE ONLY:
        slot 0 (M_A762_Body), slot 1 (M_A762_Handguard), slot 6 (M_A762_Flash_Hider),
        plus APPEND slot 9 (M_A762_Amethyst_Gold) & slot 10 (M_A762_Amethyst_Crystal).
    """
    src_sk = u.load_asset(SRC_SK)
    if not src_sk:
        raise RuntimeError(f"Failed to load factory source {SRC_SK}")
    if E.does_asset_exist(DST_SK):
        sk = u.load_asset(DST_SK)
    else:
        sk = A.duplicate_asset("SK_A762_Amethyst_Manny", AM_GAME, src_sk)
    if not sk:
        raise RuntimeError(f"Failed to load/duplicate {DST_SK}")

    dm = u.DynamicMesh()
    check_ok(
        AU.copy_mesh_from_skeletal_mesh(
            src_sk, dm,
            u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
            u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
        ),
        "Read factory SRC_SK (SK_A762_Manny) LOD0",
    )

    src_slots = [str(m.material_slot_name) for m in src_sk.materials]
    src_mats = [m.material_interface for m in src_sk.materials]
    expected_base = [
        "M_A762_Body",
        "M_A762_Handguard",
        "M_A762_FactoryRearGrip",
        "M_A762_FactoryStock_Metal",
        "M_A762_FactoryStock_Rubber",
        "M_A762_Magazine",
        "M_A762_Flash_Hider",
        "MI_Manny_01",
        "MI_Manny_02",
    ]
    if src_slots[:9] != expected_base:
        raise RuntimeError(f"Unexpected SRC_SK slot layout: {src_slots}")

    # V4.4 Slim UV sets: strictly 2 channels (UV0 + UV1) -> ~30% leaner vertex buffer & uasset size!
    UVS.set_num_uv_sets(dm, 2)
    u.log("SLIMMED_UV_SETS: strictly 2 channels (UV0 + UV1)")

    bi_ret = BW.get_all_bones_info(dm)
    bones_arr = bi_ret[1] if isinstance(bi_ret, tuple) else bi_ret
    bone_name_to_idx = {str(b.name): int(b.index) for b in bones_arr}
    bone_weights_map = {}
    for bn in ("WPN_root", "WPN_bolt", "WPN_SOCKET_Magazine", "WPN_Trigger"):
        bw = u.GeometryScriptBoneWeight()
        bw.bone_index = bone_name_to_idx[bn]
        bw.weight = 1.0
        bone_weights_map[bn] = [bw]

    # Delete ONLY slots replaced by V4.3 (0=Body, 1=Handguard, 6=Flash_Hider); preserve factory slots 2,3,4,5,7,8 verbatim!
    replace_slot_indices = {0, 1, 6}
    all_tids = ids(Q.get_all_triangle_i_ds, dm)
    to_delete = []
    preserved_factory_tris = 0
    arm_tri_count = 0
    for tid in all_tids:
        ret = MATS.get_triangle_material_id(dm, tid)
        mid = int(ret[0]) if isinstance(ret, tuple) else int(ret)
        if mid in replace_slot_indices:
            to_delete.append(tid)
        elif mid in (7, 8):
            arm_tri_count += 1
        else:
            preserved_factory_tris += 1
    ED.delete_triangles_from_mesh(dm, LU.convert_array_to_index_list(to_delete), True)
    u.log(f"FACTORY_PRESERVED: kept_factory_gun_tris={preserved_factory_tris} (slots 2..5) arm_tris={arm_tri_count} (slots 7..8) deleted_replaced_tris={len(to_delete)}")

    # Exact 11-slot order (0..8 match SK_A762_Manny index-for-index + 9 Gold + 10 Crystal!)
    new_slot_names = [
        "M_A762_Body",
        "M_A762_Handguard",
        "M_A762_FactoryRearGrip",
        "M_A762_FactoryStock_Metal",
        "M_A762_FactoryStock_Rubber",
        "M_A762_Magazine",
        "M_A762_Flash_Hider",
        "MI_Manny_01",
        "MI_Manny_02",
        "M_A762_Amethyst_Gold",
        "M_A762_Amethyst_Crystal",
    ]
    new_materials = [
        mats["M_A762_Body"],
        mats["M_A762_Handguard"],
        src_mats[2],  # Factory V2 Rear Grip preserved verbatim!
        src_mats[3],  # Factory V2 Stock Metal preserved verbatim!
        src_mats[4],  # Factory V2 Stock Rubber preserved verbatim!
        src_mats[5],  # Factory V2 Magazine preserved verbatim!
        mats["M_A762_Flash_Hider"],
        src_mats[7],  # Manny Arm 01
        src_mats[8],  # Manny Arm 02
        mats["M_A762_Amethyst_Gold"],
        mats["M_A762_Amethyst_Crystal"],
    ]

    added_amethyst_tris = 0
    for part in manifest["amethyst_parts"]:
        sidx = new_slot_names.index(part["slot"])
        nt = append_bin_to_dm(dm, EXP_DIR / part["file"], sidx, bone_weights_map)
        added_amethyst_tris += nt
        u.log(f"APPENDED_AMETHYST: {part['name']} -> slot[{sidx}] {part['slot']} ({nt} tris)")

    old_lods = int(S.get_lod_count(sk))
    if old_lods > 1:
        S.remove_lods(sk, list(range(old_lods - 1, 0, -1)))

    b0 = S.get_lod_build_settings(sk, 0)
    b0.set_editor_property("use_full_precision_u_vs", True)
    b0.set_editor_property("recompute_normals", False)
    b0.set_editor_property("recompute_tangents", True)
    S.set_lod_build_settings(sk, 0, b0)

    copy_opts = u.GeometryScriptCopyMeshToAssetOptions(
        replace_materials=True,
        new_materials=new_materials,
        new_material_slot_names=new_slot_names,
        enable_recompute_normals=False,
        enable_recompute_tangents=True,
        enable_remove_degenerates=False,
        use_original_vertex_order=True,
    )
    check_ok(
        AU.copy_mesh_to_skeletal_mesh(dm, sk, copy_opts, u.GeometryScriptMeshWriteLOD(lod_index=0)),
        "Write SK_A762_Amethyst_Manny LOD0",
    )

    sk.set_editor_property("lod_settings", None)
    if not S.regenerate_lod(sk, 4, True, False):
        raise RuntimeError("regenerate_lod(4) failed on SK_A762_Amethyst_Manny")

    E.set_metadata_tag(sk, "A762AmethystRev", REV_TAG)
    persist(sk)
    final_lods = int(S.get_lod_count(sk))
    total_gun_tris = added_amethyst_tris + preserved_factory_tris
    u.log(f"SAVED_SK_A762_AMETHYST: amethyst_tris={added_amethyst_tris} factory_gun_tris={preserved_factory_tris} total_gun_tris={total_gun_tris} arm_tris={arm_tri_count} total={total_gun_tris + arm_tri_count} slots={len(new_slot_names)} lods={final_lods}")
    return {
        "asset": DST_SK,
        "amethyst_tris": added_amethyst_tris,
        "factory_gun_tris": preserved_factory_tris,
        "gun_tris": total_gun_tris,
        "arm_tris": arm_tri_count,
        "total_tris": total_gun_tris + arm_tri_count,
        "slots": new_slot_names,
        "lods": final_lods,
    }


def sync_modular_outfits():
    mo_path = ROOT / "Content/ColdSteelData/modular_outfits.json"
    data = json.loads(mo_path.read_text(encoding="utf-8-sig"))
    base_key = "/Game/Weapons/A762/Integrated20260920/SK_A762_Manny.SK_A762_Manny"
    am_key = f"{DST_SK}.SK_A762_Amethyst_Manny"
    base_prof = dict(data["profiles"][base_key])
    base_prof["hide_source_materials"] = [7, 8]
    data["profiles"][am_key] = base_prof
    for variant in data.get("body_variants", {}).values():
        vprofs = variant.get("profiles", {})
        if base_key in vprofs:
            vbase = dict(vprofs[base_key])
            vbase["hide_source_materials"] = [7, 8]
            vprofs[base_key]["hide_source_materials"] = [7, 8]
            vprofs[am_key] = vbase
    mo_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    u.log(f"SYNCED_MODULAR_OUTFITS: {am_key} hide_source_materials=[7, 8]")
    return am_key


def cleanup_v3_orphan_assets():
    """Archive & cleanly delete obsolete V3 FactoryRearGrip/FactoryStock/Magazine assets (saves ~11.68 MB AlwaysCook!)."""
    orphan_pkgs = []
    for short in ("FactoryRearGrip", "FactoryStock_Metal", "FactoryStock_Rubber", "Magazine"):
        orphan_pkgs.append(f"{AM_GAME}/Materials/MI_A762Amethyst_{short}")
        for suf in ("BC", "R", "N", "Mask"):
            orphan_pkgs.append(f"{AM_GAME}/Textures/T_A762Amethyst_{short}_{suf}")
        if short == "FactoryRearGrip":
            orphan_pkgs.append(f"{AM_GAME}/Textures/T_A762Amethyst_{short}_H")

    trash_dir = ROOT / "trash/A762Amethyst_V3Orphans_20261213"
    deleted, skipped = [], []
    manifest_entries = []
    for pkg in orphan_pkgs:
        if not E.does_asset_exist(pkg):
            continue
        refs = [str(r) for r in E.find_package_referencers_for_asset(pkg, False)]
        # Ignore internal self-referencers between our own orphan MIs & orphan textures!
        ext_refs = [r for r in refs if r not in orphan_pkgs]
        if ext_refs:
            skipped.append({"pkg": pkg, "external_refs": ext_refs})
            u.log_warning(f"ORPHAN_SKIP_REFERENCED: {pkg} -> {ext_refs}")
            continue
        rel = pkg.replace("/Game/", "") + ".uasset"
        disk_src = ROOT / "Content" / rel
        if disk_src.exists():
            trash_dir.mkdir(parents=True, exist_ok=True)
            dst_bak = trash_dir / disk_src.name
            shutil.copy2(disk_src, dst_bak)
            manifest_entries.append({
                "pkg": pkg,
                "archive": str(dst_bak),
                "size": disk_src.stat().st_size,
                "sha256": sha_file(disk_src),
            })
        if E.delete_asset(pkg):
            deleted.append(pkg)
            u.log(f"DELETED_V3_ORPHAN: {pkg}")
        else:
            skipped.append({"pkg": pkg, "error": "delete_asset returned False"})
    if manifest_entries:
        (ROOT / "Work_V3Orphan_Recovery_Manifest.json").unlink(missing_ok=True)
        # Store recovery manifest outside trash directory per WORKFLOW.md section 4
        (PROD / "v3_orphan_cleanup_manifest_20261213.json").write_text(
            json.dumps({"deleted_count": len(deleted), "entries": manifest_entries, "skipped": skipped}, indent=2),
            encoding="utf-8",
        )
    u.log(f"V3_ORPHAN_CLEANUP_DONE: deleted={len(deleted)} skipped={len(skipped)}")
    return {"deleted": len(deleted), "skipped": len(skipped)}


def main():
    manifest = json.loads((EXP_DIR / "manifest.json").read_text(encoding="utf-8"))
    tex_map = import_all_textures()
    mat_dest = f"{AM_GAME}/Materials"

    master_armor = build_armor_pom_master(mat_dest, tex_map["Body"])
    fallback_h = tex_map["Body"]["H"]

    mats = {
        "M_A762_Body":             build_armor_mi("MI_A762Amethyst_Body",        mat_dest, master_armor, tex_map["Body"],        fallback_h, pom_cm=0.085, uv_span=38.0, nrm_str=1.20, cond_mask=1.0),
        "M_A762_Handguard":        build_armor_mi("MI_A762Amethyst_Handguard",   mat_dest, master_armor, tex_map["Handguard"],   fallback_h, pom_cm=0.085, uv_span=32.0, nrm_str=1.18, cond_mask=0.5),
        "M_A762_Flash_Hider":      build_armor_mi("MI_A762Amethyst_Flash_Hider", mat_dest, master_armor, tex_map["Flash_Hider"], fallback_h, pom_cm=0.000, uv_span=14.0, nrm_str=1.05, cond_mask=0.0),
        "M_A762_Amethyst_Gold":    build_gold_material(mat_dest),
        "M_A762_Amethyst_Crystal": build_crystal_parallax_material(mat_dest, tex_map["CrystalFracture"]),
    }

    build_muzzle_flash_assets()
    import_reload_chime_audio()
    sk_res = build_sk_amethyst(mats, manifest)
    mo_key = sync_modular_outfits()
    cleanup_res = cleanup_v3_orphan_assets()

    receipt = {
        "rev": REV_TAG,
        "sk_a762_amethyst": sk_res,
        "modular_outfits_key": mo_key,
        "orphan_cleanup": cleanup_res,
    }
    (PROD / "stage3_ue_import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log("A762_AMETHYST_UE_IMPORT_COMPLETE")


if __name__ == "__main__":
    main()
