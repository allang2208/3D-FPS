"""Step 3: Import M4A1 Legendary "Frost Arcane" (霜穹秘仪枪身系统 · V2) into UE 5.8.

Creates under /Game/Weapons/M4/FrostArcane_20261213/:
  - Textures/T_M4Frost_{Body,Handguard}_{BC,R,N,Mask,H}  (NeverStream=False, v3.2 H=TC_DEFAULT+TCQ_HIGHEST max 1024)
  - Textures/T_M4Frost_Crystal_Fracture                  (1024px RGBA glacial crystal refraction/cleavage)
  - Materials/M_M4Frost_ArmorPOM + MI_M4Frost_{Body,Handguard} (SM6 v3.2 Micro-POM etched runes + cyan inlay glow)
  - Materials/M_M4Frost_Crystal                          (SM6 3-layer glacial sapphire-cyan crystal parallax)
  - Materials/M_M4Frost_Emissive                         (SM6 zone-graded cryo-core + under-rail seam + cryo-gills)
  - VFX/M_M4Frost_VentMist                               (Zero-texture SM6 slender rising frost vapor wisps)
  - SK_M4_FrostArcane_HK416                              (10 slots: 0..7 index parity + 8 Crystal + 9 Emissive, 2 UV sets, 4 LODs, Non-Nanite)
  - Syncs Content/ColdSteelData/modular_outfits.json     (hide_source_materials: [6, 7] for Jason & Kaitlin).
"""
import array
import hashlib
import json
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
PROD = Path(r"F:\FPSGAMEData\ArtProduction\M4FrostArcane_20261213")
TEX_SRC = PROD / "Textures"
EXP_DIR = PROD / "Exports"

FROST_GAME = "/Game/Weapons/M4/FrostArcane_20261213"
SRC_SK = "/Game/Weapons/M4HK416Replica/SK_M4_FoldingSights_HK416"
DST_SK = f"{FROST_GAME}/SK_M4_FrostArcane_HK416"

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

REV_TAG = "M4FrostArcane_20261213_v33"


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
    if existing is not None and E.get_metadata_tag(existing, "M4FrostTexSHA") == fsha:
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
    else:  # Mask RGBA: R=Edge, G=Metallic, B=AO, A=EtchedRuneGlow
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
        tx.set_editor_property("compression_no_alpha", False)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_SPECULAR)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)

    E.set_metadata_tag(tx, "M4FrostTexSHA", fsha)
    persist(tx)
    u.log(f"IMPORTED_M4FROST_TEX: {pkg} ({kind})")
    return tx


def import_all_textures():
    tex_dest = f"{FROST_GAME}/Textures"
    out = {}
    for short in ("Body", "Handguard"):
        out[short] = {}
        for suf in ("BC", "R", "N", "Mask", "H"):
            out[short][suf] = import_one_tex(TEX_SRC / f"T_M4Frost_{short}_{suf}.png", tex_dest, f"T_M4Frost_{short}_{suf}", suf)
    out["CrystalFracture"] = import_one_tex(TEX_SRC / "T_M4Frost_Crystal_Fracture.png", tex_dest, "T_M4Frost_Crystal_Fracture", "Fracture")
    return out


def build_armor_pom_master(mat_dest: str, default_pack: dict) -> u.Material:
    """SM6 v3.2 Single-Sampler Tangent-Space Micro-POM for etched arcane frost runes + subtle glowing cyan inlay."""
    pom_hlsl = """
    float distCam = length(P - Cam);
    float distFade = 1.0 - smoothstep(140.0, 280.0, distCam);

    float3 vTS = normalize(ViewTS + float3(0.0, 0.0, 1e-4));
    float viewN = saturate(vTS.z);
    float grazeFade = smoothstep(0.16, 0.40, viewN);

    float2 uvHit = UV;
    float hitH = 0.78;
    float pomShadow = 1.0;
    float2 gradUV = float2(0.0, 0.0);

    float3 bc = float3(0.58, 0.68, 0.76);
    float3 nBl = float3(0.0, 0.0, 1.0);
    float rVal = 0.30;
    float4 msk = float4(0.0, 0.85, 1.0, 0.0);

    #if PIXELSHADER && !RAYHITGROUPSHADER
    {
        float2 gx = ddx(UV);
        float2 gy = ddy(UV);
        float2 gxH = gx * 1.40;
        float2 gyH = gy * 1.40;

        float pomDepthCm = clamp(POM_DepthCm, 0.0, 0.14) * distFade * grazeFade;
        [branch] if (pomDepthCm > 0.005)
        {
            float span = max(8.0, UVSpan_Cm);
            float2 maxOffCm = -(vTS.xy) * (pomDepthCm / max(0.38, viewN));
            float offLen = length(maxOffCm);
            if (offLen > 0.15) maxOffCm *= (0.15 / offLen);
            float2 maxOffUV = maxOffCm / span;

            const int STEPS = 10;
            float invS = 1.0 / (float)STEPS;
            float prevT = 0.0, curT = 0.50;
            float curH = 0.78;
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

            float2 shDirUV = float2(0.028, -0.032) / span * distFade;
            float shOcc = 0.0;
            [unroll] for (int s = 1; s <= 3; ++s)
            {
                float sf = (float)s * 0.3333;
                float2 uS = clamp(uvHit + shDirUV * sf, float2(0.001, 0.001), float2(0.999, 0.999));
                float hSh = Texture2DSampleGrad(TexH, TexHSampler, uS, gxH, gyH).r;
                shOcc = max(shOcc, (hSh - (hitH + sf * 0.18)) * 2.0);
            }
            pomShadow = clamp(1.0 - shOcc * 0.30 * distFade, 0.66, 1.0);

            float eps = 0.0012;
            float hXp = Texture2DSampleGrad(TexH, TexHSampler, clamp(uvHit + float2(eps, 0.0), 0.001, 0.999), gxH, gyH).r;
            float hYp = Texture2DSampleGrad(TexH, TexHSampler, clamp(uvHit + float2(0.0, eps), 0.001, 0.999), gxH, gyH).r;
            gradUV = float2(hitH - hXp, hitH - hYp) * (0.22 * distFade);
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

    float finalAO = clamp(lerp(0.22, 1.0, msk.b) * pomShadow, 0.20, 1.0);
    float met = saturate(msk.g) * MetallicScale;
    float rough = clamp(rVal * RoughnessScale, 0.16, 0.92);

    // Vivid ACES-safe icy-blue arcane hairline glow inside etched CNC grooves (unmistakable blue at rest, surges on firing!)
    float surge = saturate(FrostSurge);
    float runePulse = 0.88 + 0.12 * sin(Time * 2.6 + UV1.x * 8.0);
    float3 runeCol = lerp(float3(0.035, 0.62, 1.00), float3(0.20, 0.90, 1.00), surge * 0.65);
    float3 runeEmit = runeCol * saturate(msk.a) * lerp(1.65, 3.85, surge) * runePulse * RuneGlowScale * EyeInv;

    float3 col = saturate(bc * lerp(0.46, 1.04, finalAO));
    Metallic = met;
    AO = finalAO;
    Emissive = runeEmit;
    NormalTS = normalize(float3(nBl.xy * NormalStrength + gradUV, max(0.30, nBl.z)));
    return float4(col, rough);
    """

    mat = get_or_create_mat(mat_dest, "M_M4Frost_ArmorPOM")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_nanite", False)
    mat.set_editor_property("tangent_space_normal", True)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -980, -160)
    uv0.set_editor_property("coordinate_index", 0)
    uv1 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -980, -80)
    uv1.set_editor_property("coordinate_index", 1)
    wpos = L.create_material_expression(mat, u.MaterialExpressionWorldPosition, -980, 20)
    wpos.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    cam_pos = L.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -980, 100)
    cam_vec = L.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, -1180, 200)
    cam_ts = L.create_material_expression(mat, u.MaterialExpressionTransform, -980, 200)
    cam_ts.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    cam_ts.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    wire(cam_vec, "", cam_ts, "")
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -980, 280)

    n_eye = L.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -1160, 360)
    n_eclamp = L.create_material_expression(mat, u.MaterialExpressionClamp, -980, 360)
    n_eclamp.set_editor_property("min_default", 0.38)
    n_eclamp.set_editor_property("max_default", 2.15)
    wire(n_eye, "", n_eclamp, "")

    def tex_p(name, tex, stype, yoff):
        n = L.create_material_expression(mat, u.MaterialExpressionTextureObjectParameter, -980, yoff)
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
        ("Time", t_node, ""),
        ("EyeInv", n_eclamp, ""),
        ("TexBC", tex_p("TexBC", default_pack["BC"], u.MaterialSamplerType.SAMPLERTYPE_COLOR, 460), ""),
        ("TexN", tex_p("TexN", default_pack["N"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, 560), ""),
        ("TexR", tex_p("TexR", default_pack["R"], u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE, 660), ""),
        ("TexMask", tex_p("TexMask", default_pack["Mask"], u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, 760), ""),
        ("TexH", tex_p("TexH", default_pack["H"], u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, 860), ""),
        ("POM_DepthCm", sca_p("POM_DepthCm", 0.075, -140), ""),
        ("UVSpan_Cm", sca_p("UVSpan_Cm", 36.0, -70), ""),
        ("NormalStrength", sca_p("NormalStrength", 1.15, 0), ""),
        ("MetallicScale", sca_p("MetallicScale", 1.0, 70), ""),
        ("RoughnessScale", sca_p("RoughnessScale", 1.0, 140), ""),
        ("RuneGlowScale", sca_p("RuneGlowScale", 1.0, 210), ""),
        ("FrostSurge", sca_p("FrostSurge", 0.0, 280), ""),
    ]

    custom = L.create_material_expression(mat, u.MaterialExpressionCustom, -320, 40)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT4)
    custom.set_editor_property("description", "V32_M4Frost_Armor_MicroPOM")
    custom.set_editor_property("code", pom_hlsl)
    c_in = []
    for nm, _, _ in inputs_cfg:
        ci = u.CustomInput(); ci.set_editor_property("input_name", nm); c_in.append(ci)
    custom.set_editor_property("inputs", c_in)
    c_outs = []
    for onm, otype in (
        ("Metallic", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("AO", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("Emissive", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("NormalTS", u.CustomMaterialOutputType.CMOT_FLOAT3),
    ):
        co = u.CustomOutput(); co.set_editor_property("output_name", onm); co.set_editor_property("output_type", otype); c_outs.append(co)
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
    n_spec.set_editor_property("r", 0.56)

    L.connect_material_property(m_rgb, "", u.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(custom, "Metallic", u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(n_spec, "", u.MaterialProperty.MP_SPECULAR)
    L.connect_material_property(m_a, "", u.MaterialProperty.MP_ROUGHNESS)
    L.connect_material_property(custom, "NormalTS", u.MaterialProperty.MP_NORMAL)
    L.connect_material_property(custom, "AO", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    L.connect_material_property(custom, "Emissive", u.MaterialProperty.MP_EMISSIVE_COLOR)

    L.recompile_material(mat)
    E.set_metadata_tag(mat, "M4FrostRev", REV_TAG)
    persist(mat)
    u.log("BUILT_M4FROST_MASTER: M_M4Frost_ArmorPOM")
    return mat


def build_armor_mi(mname, mat_dest, parent, pack, pom_cm, uv_span, nrm_str, rune_glow):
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

    for pname, key in (("TexBC", "BC"), ("TexN", "N"), ("TexR", "R"), ("TexMask", "Mask"), ("TexH", "H")):
        L.set_material_instance_texture_parameter_value(mi, pname, pack[key])
    L.set_material_instance_scalar_parameter_value(mi, "POM_DepthCm", float(pom_cm))
    L.set_material_instance_scalar_parameter_value(mi, "UVSpan_Cm", float(uv_span))
    L.set_material_instance_scalar_parameter_value(mi, "NormalStrength", float(nrm_str))
    L.set_material_instance_scalar_parameter_value(mi, "RuneGlowScale", float(rune_glow))
    L.set_material_instance_scalar_parameter_value(mi, "FrostSurge", 0.0)

    L.update_material_instance(mi)
    E.set_metadata_tag(mi, "M4FrostRev", REV_TAG)
    persist(mi)
    u.log(f"BUILT_M4FROST_MI: {pkg} (POM={pom_cm:.3f}cm)")
    return mi


def build_crystal_material(mat_dest: str, frac_tex) -> u.Material:
    """SM6 3-Layer Glacial Sapphire-to-Ice-Cyan Gemstone Parallax Refraction (TwoSided=False)."""
    hlsl = """
    float3 vTS = normalize(ViewTS + float3(0.0, 0.0, 1e-4));
    float viewN = saturate(vTS.z);
    float fresnel = pow(1.0 - viewN, 2.8);
    float rimEdge = pow(1.0 - viewN, 4.8);

    float2 par1 = -(vTS.xy / max(0.35, viewN)) * 0.052;
    float2 par2 = -(vTS.xy / max(0.35, viewN)) * 0.125;

    float4 s0 = Texture2DSample(FracTex, FracTexSampler, UV0 * 1.15);
    float4 s1 = Texture2DSample(FracTex, FracTexSampler, UV0 * 1.55 + par1 + float2(0.17, 0.29));
    float4 s2 = Texture2DSample(FracTex, FracTexSampler, UV0 * 2.15 + par2 + float2(0.43, -0.21));

    float caustic = saturate(s0.r * 0.48 + s1.r * 0.36 + s2.r * 0.16);
    float depthCore = saturate(s0.b * 0.44 + s1.b * 0.56);
    float facet = smoothstep(0.14, 0.88, caustic);
    float iceVeins = pow(saturate(s1.g * 0.56 + s2.g * 0.82), 1.55);
    float sparkle = pow(saturate(s0.a * 0.65 + s2.a * 0.90), 2.0);

    float sg = saturate(FrostSurge);
    float breath = 0.84 + 0.16 * sin(Time * (2.6 + sg * 7.0) + UV0.x * 16.0 + s2.r * 9.0);
    float veinFlash = pow(saturate(iceVeins * (0.42 + 0.78 * breath)), 1.75);

    float3 deepSapphire = float3(0.004, 0.045, 0.34);
    float3 glacialBlue  = float3(0.018, 0.44,  1.00);
    float3 vividCyan    = float3(0.055, 0.76,  1.00);
    float3 frostPeak    = float3(0.26,  0.90,  1.00);

    // ACES-safe electric glacial blue crystal (low Red preserves rich sapphire->cyan bloom instead of washing white!)
    float heartCore = pow(saturate(viewN * (0.62 + 0.48 * depthCore)), 2.2);
    float3 surfCol = lerp(deepSapphire, glacialBlue, facet * 0.72 + fresnel * 0.28);
    float baseInt = lerp(1.95, 3.80, sg);
    float3 internalGlow = lerp(float3(0.012, 0.34, 1.00), vividCyan, facet * depthCore) * (0.38 + 0.62 * depthCore) * baseInt;
    float3 heartGlow = lerp(vividCyan, frostPeak, 0.72) * heartCore * lerp(3.40, 5.80, sg);
    float3 veinArc = lerp(vividCyan, frostPeak, smoothstep(0.18, 0.82, sg)) * veinFlash * lerp(1.85, 5.60, sg);
    float3 rimGlint = lerp(vividCyan, frostPeak, 0.55) * (rimEdge * 2.20 + sparkle * 3.40);

    Emissive = (internalGlow + heartGlow + veinArc + rimGlint) * EyeInv;
    RoughOut = lerp(0.04, 0.10, 1.0 - facet);
    return surfCol;
    """
    mat = get_or_create_mat(mat_dest, "M_M4Frost_Crystal")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_nanite", False)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -920, -120)
    uv0.set_editor_property("coordinate_index", 0)
    cam_vec = L.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, -1120, 0)
    cam_ts = L.create_material_expression(mat, u.MaterialExpressionTransform, -920, 0)
    cam_ts.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    cam_ts.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    wire(cam_vec, "", cam_ts, "")
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -920, 100)
    n_sg = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -920, 180)
    n_sg.set_editor_property("parameter_name", "FrostSurge")
    n_sg.set_editor_property("default_value", 0.0)
    n_eye = L.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -1100, 260)
    n_eclamp = L.create_material_expression(mat, u.MaterialExpressionClamp, -920, 260)
    n_eclamp.set_editor_property("min_default", 0.38)
    n_eclamp.set_editor_property("max_default", 2.15)
    wire(n_eye, "", n_eclamp, "")
    n_tex = L.create_material_expression(mat, u.MaterialExpressionTextureObjectParameter, -920, 360)
    n_tex.set_editor_property("parameter_name", "FracTex")
    n_tex.set_editor_property("texture", frac_tex)
    n_tex.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

    custom = L.create_material_expression(mat, u.MaterialExpressionCustom, -420, 40)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", "M4Frost_CrystalParallax")
    custom.set_editor_property("code", hlsl)
    c_in = []
    for nm in ("UV0", "ViewTS", "Time", "FrostSurge", "EyeInv", "FracTex"):
        ci = u.CustomInput(); ci.set_editor_property("input_name", nm); c_in.append(ci)
    custom.set_editor_property("inputs", c_in)
    co1 = u.CustomOutput(); co1.set_editor_property("output_name", "Emissive"); co1.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    co2 = u.CustomOutput(); co2.set_editor_property("output_name", "RoughOut"); co2.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    custom.set_editor_property("additional_outputs", [co1, co2])

    wire(uv0, "", custom, "UV0")
    wire(cam_ts, "", custom, "ViewTS")
    wire(t_node, "", custom, "Time")
    wire(n_sg, "", custom, "FrostSurge")
    wire(n_eclamp, "", custom, "EyeInv")
    wire(n_tex, "", custom, "FracTex")

    n_met = L.create_material_expression(mat, u.MaterialExpressionConstant, -160, 120)
    n_met.set_editor_property("r", 0.28)
    n_spec = L.create_material_expression(mat, u.MaterialExpressionConstant, -160, 180)
    n_spec.set_editor_property("r", 0.72)

    L.connect_material_property(custom, "", u.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(n_met, "", u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(n_spec, "", u.MaterialProperty.MP_SPECULAR)
    L.connect_material_property(custom, "RoughOut", u.MaterialProperty.MP_ROUGHNESS)
    L.connect_material_property(custom, "Emissive", u.MaterialProperty.MP_EMISSIVE_COLOR)

    L.recompile_material(mat)
    E.set_metadata_tag(mat, "M4FrostRev", REV_TAG)
    persist(mat)
    u.log("BUILT_M4FROST_CRYSTAL: M_M4Frost_Crystal")
    return mat


def build_emissive_material(mat_dest: str) -> u.Material:
    """Zone-graded internal cryo-core + under-rail seam + rear/magwell cryo-gills (TwoSided=False)."""
    hlsl = """
    float3 vTS = normalize(ViewTS + float3(0.0, 0.0, 1e-4));
    float viewN = saturate(vTS.z);
    float zone = UV1.x; // 0.0=Handguard Cryo-Cells, 0.5=Under-Rail Seam, 1.0=Magwell/Rear Vents
    float sg = saturate(FrostSurge);

    // ACES-safe electric glacial blue-cyan glow (low Red keeps unmistakable vivid frost-blue bloom without white washout!)
    float flow = 0.86 + 0.14 * sin(Time * (2.8 + sg * 7.0) - UV0.x * 5.2 + sin(UV0.y * 8.0) * 0.6);
    float frostGrain = 0.88 + 0.12 * sin(UV0.x * 26.0 + UV0.y * 19.0) * cos(UV0.y * 23.0 - UV0.x * 14.0);
    float ribGrad = pow(viewN, 1.15);
    float coreHot = pow(viewN, 2.3);

    float3 deepBlue   = float3(0.004, 0.16, 0.92);
    float3 glacialCyn = float3(0.022, 0.64, 1.00);
    float3 icePeak    = float3(0.18,  0.88, 1.00);

    float3 baseCol = lerp(deepBlue, glacialCyn, ribGrad);
    float3 hotCol  = lerp(glacialCyn, icePeak, saturate(coreHot * 0.85 + sg * 0.35));

    float isCore = 1.0 - smoothstep(0.18, 0.35, zone);
    float isSeam = smoothstep(0.25, 0.45, zone) * (1.0 - smoothstep(0.65, 0.85, zone));
    float zoneGain = lerp(3.65, 5.45, isCore);
    zoneGain = lerp(zoneGain, 3.25, isSeam);

    float surgeBoost = lerp(1.0, 2.20, sg);
    Emissive = lerp(baseCol, hotCol, saturate(0.42 + 0.58 * ribGrad)) * zoneGain * flow * frostGrain * surgeBoost * EyeInv;
    return baseCol * 0.28;
    """
    mat = get_or_create_mat(mat_dest, "M_M4Frost_Emissive")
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
    n_sg = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -920, 200)
    n_sg.set_editor_property("parameter_name", "FrostSurge")
    n_sg.set_editor_property("default_value", 0.0)
    n_eye = L.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -1100, 280)
    n_eclamp = L.create_material_expression(mat, u.MaterialExpressionClamp, -920, 280)
    n_eclamp.set_editor_property("min_default", 0.38)
    n_eclamp.set_editor_property("max_default", 2.15)
    wire(n_eye, "", n_eclamp, "")

    custom = L.create_material_expression(mat, u.MaterialExpressionCustom, -420, 20)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", "M4Frost_ZoneCryoEmissive")
    custom.set_editor_property("code", hlsl)
    c_in = []
    for nm in ("UV0", "UV1", "ViewTS", "Time", "FrostSurge", "EyeInv"):
        ci = u.CustomInput(); ci.set_editor_property("input_name", nm); c_in.append(ci)
    custom.set_editor_property("inputs", c_in)
    co = u.CustomOutput(); co.set_editor_property("output_name", "Emissive"); co.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("additional_outputs", [co])

    wire(uv0, "", custom, "UV0")
    wire(uv1, "", custom, "UV1")
    wire(cam_ts, "", custom, "ViewTS")
    wire(t_node, "", custom, "Time")
    wire(n_sg, "", custom, "FrostSurge")
    wire(n_eclamp, "", custom, "EyeInv")

    n_met = L.create_material_expression(mat, u.MaterialExpressionConstant, -160, 100)
    n_met.set_editor_property("r", 0.12)
    n_rgh = L.create_material_expression(mat, u.MaterialExpressionConstant, -160, 160)
    n_rgh.set_editor_property("r", 0.16)

    L.connect_material_property(custom, "", u.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(n_met, "", u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(n_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    L.connect_material_property(custom, "Emissive", u.MaterialProperty.MP_EMISSIVE_COLOR)

    L.recompile_material(mat)
    E.set_metadata_tag(mat, "M4FrostRev", REV_TAG)
    persist(mat)
    u.log("BUILT_M4FROST_EMISSIVE: M_M4Frost_Emissive")
    return mat


def build_vent_mist_material() -> u.Material:
    """Zero-texture SM6 procedural slender rising cryogenic frost vapor tendrils for cooling vents!"""
    vfx_dest = f"{FROST_GAME}/VFX"
    mist_hlsl = """
    // Rich swirling cryogenic frost vapor plume emerging from cooling louvers & shatter bursts (ACES-safe icy-blue glow!)
    float2 p = (UV - 0.5) * float2(2.25, 2.05);
    float curl = sin(p.y * 3.6 + Seed) * 0.22 + cos(p.y * 7.2 + Seed * 1.7) * 0.11;
    float r = length(float2(p.x + curl, p.y));
    float w1 = sin((p.x + curl) * 5.2 + Seed) * cos(p.y * 3.2 + Seed * 1.6);
    float w2 = sin((p.x + curl) * 10.8 + sin(p.y * 5.8) + Seed * 2.3);
    float w3 = sin(p.x * 16.5 + p.y * 11.5 + Seed * 3.1);
    float tendril = saturate(0.72 + 0.22 * w1 + 0.12 * w2 + 0.08 * w3);
    float edge = saturate(1.0 - r + w1 * 0.18);
    float mask = smoothstep(0.04, 0.48, edge) * tendril * saturate(edge * 1.65);
    CoreOut = smoothstep(0.16, 0.68, edge);
    return saturate(mask * Opacity * 1.45);
    """
    m_mist = get_or_create_mat(vfx_dest, "M_M4Frost_VentMist")
    m_mist.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m_mist.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    m_mist.set_editor_property("two_sided", True)

    muv = L.create_material_expression(m_mist, u.MaterialExpressionTextureCoordinate, -920, -160)
    mseed = L.create_material_expression(m_mist, u.MaterialExpressionScalarParameter, -920, -80)
    mseed.set_editor_property("parameter_name", "Seed"); mseed.set_editor_property("default_value", 1.5)
    mop = L.create_material_expression(m_mist, u.MaterialExpressionScalarParameter, -920, 0)
    mop.set_editor_property("parameter_name", "Opacity"); mop.set_editor_property("default_value", 0.24)

    mcustom = L.create_material_expression(m_mist, u.MaterialExpressionCustom, -580, -100)
    mcustom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    mcustom.set_editor_property("description", "M4Frost_CryoVentMist")
    mcustom.set_editor_property("code", mist_hlsl)
    mc_in = []
    for nm in ("UV", "Seed", "Opacity"):
        ci = u.CustomInput(); ci.set_editor_property("input_name", nm); mc_in.append(ci)
    mcustom.set_editor_property("inputs", mc_in)
    co_c = u.CustomOutput(); co_c.set_editor_property("output_name", "CoreOut"); co_c.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    mcustom.set_editor_property("additional_outputs", [co_c])
    wire(muv, "", mcustom, "UV"); wire(mseed, "", mcustom, "Seed"); wire(mop, "", mcustom, "Opacity")

    mfade = L.create_material_expression(m_mist, u.MaterialExpressionDepthFade, -280, -120)
    mfade.set_editor_property("fade_distance_default", 2.5)
    wire(mcustom, "", mfade, "Opacity")
    L.connect_material_property(mfade, "", u.MaterialProperty.MP_OPACITY)

    # Vivid icy-blue outer mist halo -> luminous frost-cyan core (ACES-safe low Red!)
    mtint = L.create_material_expression(m_mist, u.MaterialExpressionVectorParameter, -920, 120)
    mtint.set_editor_property("parameter_name", "Tint"); mtint.set_editor_property("default_value", u.LinearColor(0.05, 0.66, 1.0, 1.0))
    mcore = L.create_material_expression(m_mist, u.MaterialExpressionConstant3Vector, -920, 220)
    mcore.set_editor_property("constant", u.LinearColor(0.32, 0.88, 1.0, 1.0))
    mlerp = L.create_material_expression(m_mist, u.MaterialExpressionLinearInterpolate, -580, 160)
    wire(mtint, "", mlerp, "A"); wire(mcore, "", mlerp, "B"); wire(mcustom, "CoreOut", mlerp, "Alpha")

    mem = L.create_material_expression(m_mist, u.MaterialExpressionScalarParameter, -920, 310)
    mem.set_editor_property("parameter_name", "Emission"); mem.set_editor_property("default_value", 2.65)
    meye = L.create_material_expression(m_mist, u.MaterialExpressionEyeAdaptationInverse, -920, 390)
    meclamp = L.create_material_expression(m_mist, u.MaterialExpressionClamp, -700, 390)
    meclamp.set_editor_property("min_default", 0.45); meclamp.set_editor_property("max_default", 2.40)
    wire(meye, "", meclamp, "")

    mm1 = L.create_material_expression(m_mist, u.MaterialExpressionMultiply, -380, 190)
    wire(mlerp, "", mm1, "A"); wire(mem, "", mm1, "B")
    mm2 = L.create_material_expression(m_mist, u.MaterialExpressionMultiply, -200, 230)
    wire(mm1, "", mm2, "A"); wire(meclamp, "", mm2, "B")
    L.connect_material_property(mm2, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    L.recompile_material(m_mist)
    E.set_metadata_tag(m_mist, "M4FrostRev", REV_TAG)
    persist(m_mist)
    u.log("BUILT_M4FROST_VENT_MIST: M_M4Frost_VentMist")
    return m_mist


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
        raise RuntimeError(f"Append triangles failed on {bin_path.name}")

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


def build_sk_m4_frost(mats, manifest):
    """Build SK_M4_FrostArcane_HK416 preserving factory slots 0,1,4,5,6,7 verbatim, replacing 2 & 3, appending 8 & 9."""
    src_sk = u.load_asset(SRC_SK)
    if not src_sk:
        raise RuntimeError(f"Failed to load source {SRC_SK}")
    if E.does_asset_exist(DST_SK):
        sk = u.load_asset(DST_SK)
    else:
        sk = A.duplicate_asset("SK_M4_FrostArcane_HK416", FROST_GAME, src_sk)
    if not sk:
        raise RuntimeError(f"Failed to create {DST_SK}")

    dm = u.DynamicMesh()
    check_ok(
        AU.copy_mesh_from_skeletal_mesh(
            src_sk, dm,
            u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
            u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
        ),
        "Read factory SK_M4_FoldingSights_HK416 LOD0",
    )

    src_slots = [str(m.material_slot_name) for m in src_sk.materials]
    src_mats = [m.material_interface for m in src_sk.materials]
    expected_base = [
        "Flash_Hider_001",
        "Grip_Default_001",
        "Keymod_material_001",
        "Body_001",
        "Magazine_Light_001",
        "Classic_Stock_001",
        "MI_Manny_01",
        "MI_Manny_02",
    ]
    if src_slots[:8] != expected_base:
        raise RuntimeError(f"Unexpected M4 SRC_SK slot layout: {src_slots}")

    UVS.set_num_uv_sets(dm, 2)

    bi_ret = BW.get_all_bones_info(dm)
    bones_arr = bi_ret[1] if isinstance(bi_ret, tuple) else bi_ret
    bone_name_to_idx = {str(b.name): int(b.index) for b in bones_arr}
    bone_weights_map = {}
    for bn in ("WPN_root", "WPN_bolt", "WPN_ChargingHandle", "WPN_BoltCatch", "WPN_Trigger"):
        bw = u.GeometryScriptBoneWeight()
        bw.bone_index = bone_name_to_idx[bn]
        bw.weight = 1.0
        bone_weights_map[bn] = [bw]

    # Delete ONLY slots 2 (Keymod_material_001) and 3 (Body_001); preserve 0,1,4,5,6,7 verbatim!
    replace_slot_indices = {2, 3}
    all_tids = ids(Q.get_all_triangle_i_ds, dm)
    to_delete = []
    preserved_factory_tris = 0
    arm_tri_count = 0
    for tid in all_tids:
        ret = MATS.get_triangle_material_id(dm, tid)
        mid = int(ret[0]) if isinstance(ret, tuple) else int(ret)
        if mid in replace_slot_indices:
            to_delete.append(tid)
        elif mid in (6, 7):
            arm_tri_count += 1
        else:
            preserved_factory_tris += 1
    ED.delete_triangles_from_mesh(dm, LU.convert_array_to_index_list(to_delete), True)
    u.log(f"FACTORY_PRESERVED: kept_gun_tris={preserved_factory_tris} arm_tris={arm_tri_count} deleted_replaced={len(to_delete)}")

    new_slot_names = [
        "Flash_Hider_001",
        "Grip_Default_001",
        "Keymod_material_001",
        "Body_001",
        "Magazine_Light_001",
        "Classic_Stock_001",
        "MI_Manny_01",
        "MI_Manny_02",
        "M_M4Frost_Crystal",
        "M_M4Frost_Emissive",
    ]
    new_materials = [
        src_mats[0],  # Factory Flash Hider
        src_mats[1],  # Factory Rear Grip
        mats["Keymod_material_001"],
        mats["Body_001"],
        src_mats[4],  # Factory Magazine
        src_mats[5],  # Factory Classic Stock
        src_mats[6],  # Manny Arm 01
        src_mats[7],  # Manny Arm 02
        mats["M_M4Frost_Crystal"],
        mats["M_M4Frost_Emissive"],
    ]

    added_frost_tris = 0
    for part in manifest["frost_parts"]:
        sidx = new_slot_names.index(part["slot"])
        nt = append_bin_to_dm(dm, EXP_DIR / part["file"], sidx, bone_weights_map)
        added_frost_tris += nt
        u.log(f"APPENDED_M4FROST: {part['name']} -> slot[{sidx}] {part['slot']} ({nt} tris)")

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
        "Write SK_M4_FrostArcane_HK416 LOD0",
    )

    sk.set_editor_property("lod_settings", None)
    if not S.regenerate_lod(sk, 4, True, False):
        raise RuntimeError("regenerate_lod(4) failed on SK_M4_FrostArcane_HK416")

    E.set_metadata_tag(sk, "M4FrostRev", REV_TAG)
    persist(sk)
    final_lods = int(S.get_lod_count(sk))
    total_gun_tris = added_frost_tris + preserved_factory_tris
    u.log(f"SAVED_SK_M4_FROST: frost_tris={added_frost_tris} factory_gun_tris={preserved_factory_tris} total_gun_tris={total_gun_tris} arm_tris={arm_tri_count} total={total_gun_tris + arm_tri_count} slots={len(new_slot_names)} lods={final_lods}")
    return {
        "asset": DST_SK,
        "frost_tris": added_frost_tris,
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
    base_key = f"{SRC_SK}.SK_M4_FoldingSights_HK416"
    frost_key = f"{DST_SK}.SK_M4_FrostArcane_HK416"
    base_prof = dict(data["profiles"][base_key])
    base_prof["hide_source_materials"] = [6, 7]
    data["profiles"][frost_key] = base_prof
    for variant in data.get("body_variants", {}).values():
        vprofs = variant.get("profiles", {})
        if base_key in vprofs:
            vbase = dict(vprofs[base_key])
            vbase["hide_source_materials"] = [6, 7]
            vprofs[frost_key] = vbase
    mo_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    u.log(f"SYNCED_MODULAR_OUTFITS: {frost_key} hide_source_materials=[6, 7]")
    return frost_key


def main():
    manifest = json.loads((EXP_DIR / "manifest.json").read_text(encoding="utf-8"))
    tex_map = import_all_textures()
    mat_dest = f"{FROST_GAME}/Materials"

    master_armor = build_armor_pom_master(mat_dest, tex_map["Body"])
    mats = {
        "Body_001":             build_armor_mi("MI_M4Frost_Body",      mat_dest, master_armor, tex_map["Body"],      pom_cm=0.075, uv_span=36.0, nrm_str=1.18, rune_glow=1.0),
        "Keymod_material_001":  build_armor_mi("MI_M4Frost_Handguard", mat_dest, master_armor, tex_map["Handguard"], pom_cm=0.060, uv_span=32.0, nrm_str=1.15, rune_glow=0.85),
        "M_M4Frost_Crystal":    build_crystal_material(mat_dest, tex_map["CrystalFracture"]),
        "M_M4Frost_Emissive":   build_emissive_material(mat_dest),
    }
    build_vent_mist_material()
    sk_res = build_sk_m4_frost(mats, manifest)
    mo_key = sync_modular_outfits()

    receipt = {
        "rev": REV_TAG,
        "sk_m4_frost": sk_res,
        "modular_outfits_key": mo_key,
    }
    (PROD / "stage3_ue_import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log("M4_FROST_UE_IMPORT_COMPLETE")


if __name__ == "__main__":
    main()
