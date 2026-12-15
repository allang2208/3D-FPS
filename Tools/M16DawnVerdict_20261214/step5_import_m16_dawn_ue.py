"""Step 5: UE 5.8 Headless Import, SM6 Material Authoring, Live BareSkinV9 Arm Parity,
4-Level Safe Non-Nanite LODs, UI Icon Texture2D Import & Config Sync
for M16A2 Legendary Body Conversion "晨曦裁决 · 圣契枪身系统" (M16DawnVerdict_20261214).

Creates under /Game/Weapons/M16A2/DawnVerdict_20261214/:
  - Textures/T_M16Dawn_{Body,Handguard}_{BC,ORM,N,H}    (4K/1K streaming, NeverStream=False)
  - Textures/T_M16Dawn_Crystal_Fracture                 (1K crystal refraction/sparkle map)
  - Materials/M_M16Dawn_ArmorMaster                     (SM6 ClearCoat + v3.2 Micro-POM + BVH AO + WeaponWetness)
  - Materials/MI_M16Dawn_{Body,Handguard}               (4K PBR instances)
  - Materials/M_M16Dawn_Crystal                         (SM6 3-layer brilliant-cut Golden Citrine crystal parallax)
  - Materials/M_M16Dawn_Emissive                        (SM6 molten dawn-gold Fresnel conduit & gills + gentle breath)
  - DA_M16_DawnVerdict_LODSettings                      (4 safe Non-Nanite LODs: 1.0/0.18/0.08/0.03)
  - SK_M16_DawnVerdict_Manny                            (Exact SK_M16_Manny_Skeleton, live BareSkinV9 arms,
                                                         live M16 factory furniture materials, 4 LODs, Non-Nanite)
Imports UI Texture2Ds:
  - /Game/ColdSteelData/AttachmentIcons20260913/ue_m16a2_receiver_m16a2_dawn_verdict_system
  - /Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_m16a2_receiver_m16a2_dawn_verdict_system
  - /Game/ColdSteelData/Icons/ue_m16a2_m16a2_dawn_verdict_system
Syncs:
  - Content/ColdSteelData/modular_outfits.json          (Jason + Kaitlin exact hide_source_materials)
  - Config/DefaultGame.ini                              (+DirectoriesToAlwaysCook)
"""
import copy
import hashlib
import json
import re
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
PROD = Path(r"F:\FPSGAMEData\ArtProduction\M16DawnVerdict_20261214")
TEX_SRC = PROD / "Textures"
FBX_PATH = PROD / "Exports" / "SK_M16_DawnVerdict_Manny.fbx"

DV_GAME = "/Game/Weapons/M16A2/DawnVerdict_20261214"
M16_SKEL_PATH = "/Game/Weapons/M16A2/Gameplay20260919/SK_M16_Manny_Skeleton"
M16_SRC_SK_PATH = "/Game/Weapons/M16A2/Gameplay20260919/SK_M16_Manny"
DST_SK_NAME = "SK_M16_DawnVerdict_Manny"
DST_SK_PATH = f"{DV_GAME}/{DST_SK_NAME}"
REV_TAG = "M16DawnVerdict_20261214_v1"

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
G = u.GeometryScript_AssetUtils
M = u.GeometryScript_Materials
ED = u.GeometryScript_MeshEdits
Q = u.GeometryScript_MeshQueries
UVS = u.GeometryScript_UVs
S = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
SAVE = u.EditorLoadingAndSavingUtils


def sha_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def persist(obj):
    obj.modify()
    pkg = obj.get_outermost()
    if not (SAVE.save_packages([pkg], False) or E.save_loaded_asset(obj, False)):
        raise RuntimeError(f"Save failed: {obj.get_path_name()}")
    return obj


def wire(src, spin: str, dst, dpin: str):
    if not L.connect_material_expressions(src, spin, dst, dpin):
        raise RuntimeError(f"Failed wiring {src.get_name()}.{spin} -> {dst.get_name()}.{dpin}")


def wire_any(src, spin: str, dst, candidates):
    for dpin in candidates:
        if L.connect_material_expressions(src, spin, dst, dpin):
            return dpin
    raise RuntimeError(f"Failed wiring {src.get_name()}.{spin} -> {dst.get_name()}.{candidates}")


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
    fsha = sha_file(fp) + f"_{kind}_{REV_TAG}"
    existing = u.load_asset(pkg) if E.does_asset_exist(pkg) else None
    if existing is not None and E.get_metadata_tag(existing, "M16DawnTexSHA") == fsha:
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
    elif kind == "ORM":
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_SPECULAR)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
    elif kind == "N":
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_NORMAL_MAP)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
        try:
            # Synthesized directly in DX image-Y-down gradient convention (nx=-gx, ny=-gy)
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
        tx.set_editor_property("address_x", u.TextureAddress.TA_WRAP)
        tx.set_editor_property("address_y", u.TextureAddress.TA_WRAP)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)

    E.set_metadata_tag(tx, "M16DawnTexSHA", fsha)
    persist(tx)
    u.log(f"IMPORTED_M16DAWN_TEX: {pkg} ({kind})")
    return tx


def import_all_textures():
    tex_dest = f"{DV_GAME}/Textures"
    out = {}
    for short in ("Body", "Handguard"):
        out[short] = {}
        for suf in ("BC", "ORM", "N", "H"):
            out[short][suf] = import_one_tex(
                TEX_SRC / f"T_M16Dawn_{short}_{suf}.png",
                tex_dest,
                f"T_M16Dawn_{short}_{suf}",
                suf,
            )
    out["CrystalFracture"] = import_one_tex(
        TEX_SRC / "T_M16Dawn_Crystal_Fracture.png",
        tex_dest,
        "T_M16Dawn_Crystal_Fracture",
        "Fracture",
    )
    return out


def build_armor_master(mat_dest: str, default_pack: dict) -> u.Material:
    """SM6 ClearCoat + v3.2 Single-Sampler Micro-POM + BVH Vertex AO + WeaponWetness."""
    hlsl = """
    float distCam = length(P - Cam);
    float distFade = 1.0 - smoothstep(140.0, 280.0, distCam);

    float3 vTS = normalize(ViewTS + float3(0.0, 0.0, 1e-4));
    float viewN = saturate(vTS.z);
    float grazeFade = smoothstep(0.18, 0.42, viewN);

    float2 uvHit = UV;
    float hitH = 0.72;
    float pomShadow = 1.0;
    float2 gradUV = float2(0.0, 0.0);

    float3 bc = float3(0.55, 0.52, 0.46);
    float3 nBl = float3(0.0, 0.0, 1.0);
    float3 orm = float3(1.0, 0.36, 0.05);

    #if PIXELSHADER && !RAYHITGROUPSHADER
    {
        float2 gx = ddx(UV);
        float2 gy = ddy(UV);
        float2 gxH = gx * 1.40;
        float2 gyH = gy * 1.40;

        float pomDepthCm = clamp(POM_DepthCm, 0.0, 0.10) * distFade * grazeFade;
        [branch] if (pomDepthCm > 0.004)
        {
            float span = max(8.0, UVSpan_Cm);
            float2 maxOffCm = -(vTS.xy) * (pomDepthCm / max(0.40, viewN));
            float offLen = length(maxOffCm);
            if (offLen > 0.12) maxOffCm *= (0.12 / offLen);
            float2 maxOffUV = maxOffCm / span;

            const int STEPS = 8;
            float invS = 1.0 / (float)STEPS;
            float prevT = 0.0, curT = 0.50;
            float curH = 0.72;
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

            float2 shDirUV = float2(0.024, -0.028) / span * distFade;
            float shOcc = 0.0;
            [unroll] for (int s = 1; s <= 3; ++s)
            {
                float sf = (float)s * 0.3333;
                float2 uS = clamp(uvHit + shDirUV * sf, float2(0.001, 0.001), float2(0.999, 0.999));
                float hSh = Texture2DSampleGrad(TexH, TexHSampler, uS, gxH, gyH).r;
                shOcc = max(shOcc, (hSh - (hitH + sf * 0.18)) * 1.85);
            }
            pomShadow = clamp(1.0 - shOcc * 0.28 * distFade, 0.70, 1.0);

            float eps = 0.0012;
            float hXp = Texture2DSampleGrad(TexH, TexHSampler, clamp(uvHit + float2(eps, 0.0), 0.001, 0.999), gxH, gyH).r;
            float hYp = Texture2DSampleGrad(TexH, TexHSampler, clamp(uvHit + float2(0.0, eps), 0.001, 0.999), gxH, gyH).r;
            gradUV = float2(hitH - hXp, hitH - hYp) * (0.20 * distFade);
        }

        bc  = Texture2DSampleGrad(TexBC,  TexHSampler, uvHit, gx, gy).rgb;
        nBl = UnpackNormalMap(Texture2DSampleGrad(TexN, TexHSampler, uvHit, gx, gy));
        orm = Texture2DSampleGrad(TexORM, TexHSampler, uvHit, gx, gy).rgb;
    }
    #else
    {
        bc  = Texture2DSampleLevel(TexBC,  TexHSampler, uvHit, 1.0).rgb;
        nBl = UnpackNormalMap(Texture2DSampleLevel(TexN, TexHSampler, uvHit, 1.0));
        orm = Texture2DSampleLevel(TexORM, TexHSampler, uvHit, 1.0).rgb;
    }
    #endif

    // Combine baked Cycles AO (ORM.R) with 24-ray BVH vertex AO (VtxAO) & POM cavity shadow
    float bvhAO = lerp(0.58, 1.0, saturate(VtxAO));
    float finalAO = clamp(lerp(0.28, 1.0, orm.r * bvhAO) * pomShadow, 0.22, 1.0);
    float met = saturate(orm.b * MetallicScale);
    float roughBase = clamp(orm.g * RoughnessScale, 0.14, 0.90);
    float rough = lerp(roughBase, 0.10, saturate(WeaponWetness) * 0.75);

    // Subtle museum satin ceramic clearcoat (suppressed inside dark rough cavities)
    float ccMask = saturate((0.68 - roughBase) * 2.5) * (1.0 - met * 0.45);
    CoatOut = clamp(0.16 * ccMask + saturate(WeaponWetness) * 0.45, 0.0, 0.65);

    // Warm ivory ceramic stays sculpted and clean under ACES without chalk blowout
    float3 col = saturate(bc * lerp(0.50, 1.02, finalAO));
    Metallic = met;
    AO = finalAO;
    NormalTS = normalize(float3(nBl.xy * NormalStrength + gradUV, max(0.32, nBl.z)));
    return float4(col, rough);
    """

    mat = get_or_create_mat(mat_dest, "M_M16Dawn_ArmorMaster")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_CLEAR_COAT)
    mat.set_editor_property("use_material_attributes", True)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_nanite", False)
    mat.set_editor_property("tangent_space_normal", True)
    L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)

    attrs = L.create_material_expression(mat, u.MaterialExpressionMakeMaterialAttributes, 340, 0)
    if not L.connect_material_property(attrs, "", u.MaterialProperty.MP_MATERIAL_ATTRIBUTES):
        raise RuntimeError("Failed MP_MATERIAL_ATTRIBUTES on M_M16Dawn_ArmorMaster")

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -980, -160)
    uv0.set_editor_property("coordinate_index", 0)
    wpos = L.create_material_expression(mat, u.MaterialExpressionWorldPosition, -980, -40)
    wpos.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    cam_pos = L.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -980, 40)
    cam_vec = L.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, -1180, 140)
    cam_ts = L.create_material_expression(mat, u.MaterialExpressionTransform, -980, 140)
    cam_ts.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    cam_ts.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    wire(cam_vec, "", cam_ts, "")
    vcol = L.create_material_expression(mat, u.MaterialExpressionVertexColor, -980, 240)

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
        ("P", wpos, ""),
        ("Cam", cam_pos, ""),
        ("ViewTS", cam_ts, ""),
        ("VtxAO", vcol, "R"),
        ("TexBC", tex_p("TexBC", default_pack["BC"], u.MaterialSamplerType.SAMPLERTYPE_COLOR, 360), ""),
        ("TexORM", tex_p("TexORM", default_pack["ORM"], u.MaterialSamplerType.SAMPLERTYPE_MASKS, 460), ""),
        ("TexN", tex_p("TexN", default_pack["N"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, 560), ""),
        ("TexH", tex_p("TexH", default_pack["H"], u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, 660), ""),
        ("POM_DepthCm", sca_p("POM_DepthCm", 0.055, -140), ""),
        ("UVSpan_Cm", sca_p("UVSpan_Cm", 40.0, -70), ""),
        ("NormalStrength", sca_p("NormalStrength", 1.05, 0), ""),
        ("MetallicScale", sca_p("MetallicScale", 1.0, 70), ""),
        ("RoughnessScale", sca_p("RoughnessScale", 1.0, 140), ""),
        ("WeaponWetness", sca_p("WeaponWetness", 0.0, 210), ""),
    ]

    custom = L.create_material_expression(mat, u.MaterialExpressionCustom, -320, 40)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT4)
    custom.set_editor_property("description", "M16Dawn_ArmorMaster_MicroPOM")
    custom.set_editor_property("code", hlsl)
    c_in = []
    for nm, _, _ in inputs_cfg:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        c_in.append(ci)
    custom.set_editor_property("inputs", c_in)
    c_outs = []
    for onm, otype in (
        ("Metallic", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("AO", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("CoatOut", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("NormalTS", u.CustomMaterialOutputType.CMOT_FLOAT3),
    ):
        co = u.CustomOutput()
        co.set_editor_property("output_name", onm)
        co.set_editor_property("output_type", otype)
        c_outs.append(co)
    custom.set_editor_property("additional_outputs", c_outs)

    for nm, node, spin in inputs_cfg:
        wire(node, spin, custom, nm)

    m_rgb = L.create_material_expression(mat, u.MaterialExpressionComponentMask, -60, -40)
    m_rgb.set_editor_property("r", True)
    m_rgb.set_editor_property("g", True)
    m_rgb.set_editor_property("b", True)
    m_rgb.set_editor_property("a", False)
    wire(custom, "", m_rgb, "")

    m_a = L.create_material_expression(mat, u.MaterialExpressionComponentMask, -60, 40)
    m_a.set_editor_property("r", False)
    m_a.set_editor_property("g", False)
    m_a.set_editor_property("b", False)
    m_a.set_editor_property("a", True)
    wire(custom, "", m_a, "")

    c_spec = L.create_material_expression(mat, u.MaterialExpressionConstant, -60, 120)
    c_spec.set_editor_property("r", 0.56)
    c_ccr = L.create_material_expression(mat, u.MaterialExpressionConstant, -60, 200)
    c_ccr.set_editor_property("r", 0.22)

    wire(m_rgb, "", attrs, "BaseColor")
    wire(custom, "Metallic", attrs, "Metallic")
    wire(c_spec, "", attrs, "Specular")
    wire(m_a, "", attrs, "Roughness")
    wire(custom, "NormalTS", attrs, "Normal")
    wire(custom, "AO", attrs, "AmbientOcclusion")
    wire_any(custom, "CoatOut", attrs, ("ClearCoat", "CustomData0"))
    wire_any(c_ccr, "", attrs, ("ClearCoatRoughness", "CustomData1"))

    L.recompile_material(mat)
    E.set_metadata_tag(mat, "M16DawnRev", REV_TAG)
    persist(mat)
    u.log("BUILT_M16DAWN_MASTER: M_M16Dawn_ArmorMaster")
    return mat


def build_armor_mi(mname, mat_dest, parent, pack, pom_cm, uv_span, nrm_str):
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

    for pname, key in (("TexBC", "BC"), ("TexORM", "ORM"), ("TexN", "N"), ("TexH", "H")):
        L.set_material_instance_texture_parameter_value(mi, pname, pack[key])
    L.set_material_instance_scalar_parameter_value(mi, "POM_DepthCm", float(pom_cm))
    L.set_material_instance_scalar_parameter_value(mi, "UVSpan_Cm", float(uv_span))
    L.set_material_instance_scalar_parameter_value(mi, "NormalStrength", float(nrm_str))

    L.update_material_instance(mi)
    E.set_metadata_tag(mi, "M16DawnRev", REV_TAG)
    persist(mi)
    u.log(f"BUILT_M16DAWN_MI: {pkg} (POM={pom_cm:.3f}cm)")
    return mi


def build_crystal_material(mat_dest: str, frac_tex) -> u.Material:
    """SM6 3-Layer Brilliant-Cut Translucent-Look Honey-Amber / Citrine Gemstone Core (ACES-calibrated!).
    Uses true 3D flat-facet normals (ddx/ddy of WorldPos) for crisp 24-facet diamond light/dark contrast,
    rich cognac-amber outer pavilion bevels, deep internal parallax fractures & tight solar star heart!
    """
    hlsl = """
    float3 vWS = normalize(Cam - P);
    float3 vTS = normalize(ViewTS + float3(0.0, 0.0, 1e-4));
    float viewN = saturate(vTS.z);

    // True geometric 24-facet crystal plane normal for jewel-grade sharp facet-to-facet contrast!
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

    // 3 virtual jewel studio key/rim/sparkle lights to light alternating crystal facets differently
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

    // 3-layer internal tangent-space crystal cleavage & caustic refraction parallax
    float2 par1 = -(vTS.xy / max(0.38, viewN)) * 0.065;
    float2 par2 = -(vTS.xy / max(0.38, viewN)) * 0.155;
    float3 s0 = Texture2DSample(FracTex, FracTexSampler, UV0 * 1.15).rgb;
    float3 s1 = Texture2DSample(FracTex, FracTexSampler, UV0 * 1.65 + par1 + float2(0.19, 0.31)).rgb;
    float3 s2 = Texture2DSample(FracTex, FracTexSampler, UV0 * 2.35 + par2 + float2(0.41, -0.23)).rgb;

    float depthCloud = saturate(s0.g * 0.42 + s1.g * 0.38 + s2.g * 0.20);
    float veins = pow(saturate(s1.b * 0.55 + s2.b * 0.85), 1.85);
    float sparkle = pow(saturate(s0.r * 0.65 + s2.r * 0.95), 2.6);

    float sg = saturate(DawnSurge);
    float breath = 0.90 + 0.10 * sin(Time * (2.2 + sg * 5.0) + s2.g * 6.0);

    // ACES-calibrated deep burnt cognac -> rich honey-amber -> molten solar gold (R:G ~ 2.5:1 prevents cream washout!)
    float3 deepCognac   = float3(0.12, 0.022, 0.001);
    float3 richAmber    = float3(0.66, 0.19,  0.004);
    float3 honeyGold    = float3(0.96, 0.42,  0.015);
    float3 citrineGlint = float3(1.00, 0.72,  0.14);

    // Outer steeper bevel facets stay deep dark cognac-amber; center crown facets glow warm honey-gold!
    float facetGrad = saturate(diffFacet * 0.72 + depthCloud * 0.28);
    float centerStar = pow(saturate(crownFace * (0.68 + 0.35 * depthCloud)), 3.2);

    float3 surfCol = lerp(deepCognac, richAmber, facetGrad * 0.85);

    // Restrained ACES-safe internal radiance (total 0.18..1.85 so every single triangular facet reads vividly!)
    float3 bodyGlow  = lerp(deepCognac, richAmber, facetGrad) * (0.28 + 0.55 * depthCloud) * lerp(0.55, 1.15, sg);
    float3 starHeart = lerp(honeyGold, citrineGlint, 0.45) * centerStar * lerp(0.95, 2.05, sg);
    float3 facetPop  = lerp(honeyGold, citrineGlint, 0.65) * saturate(specFacet * 0.72 + sparkle * 0.65) * 0.95;
    float3 veinGlow  = honeyGold * veins * lerp(0.32, 0.85, sg);
    float3 rimEdge   = richAmber * fresnel * 0.35;

    Emissive = (bodyGlow + starHeart + facetPop + veinGlow + rimEdge) * breath * EyeInv;
    RoughOut = lerp(0.02, 0.07, 1.0 - facetGrad);
    return surfCol;
    """
    mat = get_or_create_mat(mat_dest, "M_M16Dawn_Crystal")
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

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -920, -200)
    uv0.set_editor_property("coordinate_index", 0)
    wpos = L.create_material_expression(mat, u.MaterialExpressionWorldPosition, -920, -120)
    wpos.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    cam_pos = L.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -920, -40)
    cam_vec = L.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, -1120, 40)
    cam_ts = L.create_material_expression(mat, u.MaterialExpressionTransform, -920, 40)
    cam_ts.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    cam_ts.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    wire(cam_vec, "", cam_ts, "")
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -920, 120)
    n_sg = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -920, 200)
    n_sg.set_editor_property("parameter_name", "DawnSurge")
    n_sg.set_editor_property("default_value", 0.0)
    n_eye = L.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -1100, 280)
    n_eclamp = L.create_material_expression(mat, u.MaterialExpressionClamp, -920, 280)
    n_eclamp.set_editor_property("min_default", 0.45)
    n_eclamp.set_editor_property("max_default", 1.55)
    wire(n_eye, "", n_eclamp, "")
    n_tex = L.create_material_expression(mat, u.MaterialExpressionTextureObjectParameter, -920, 380)
    n_tex.set_editor_property("parameter_name", "FracTex")
    n_tex.set_editor_property("texture", frac_tex)
    n_tex.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

    custom = L.create_material_expression(mat, u.MaterialExpressionCustom, -420, 40)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", "M16Dawn_GoldenCrystalParallax_V2")
    custom.set_editor_property("code", hlsl)
    c_in = []
    for nm in ("UV0", "P", "Cam", "ViewTS", "Time", "DawnSurge", "EyeInv", "FracTex"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        c_in.append(ci)
    custom.set_editor_property("inputs", c_in)
    co1 = u.CustomOutput()
    co1.set_editor_property("output_name", "Emissive")
    co1.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    co2 = u.CustomOutput()
    co2.set_editor_property("output_name", "RoughOut")
    co2.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    custom.set_editor_property("additional_outputs", [co1, co2])

    wire(uv0, "", custom, "UV0")
    wire(wpos, "", custom, "P")
    wire(cam_pos, "", custom, "Cam")
    wire(cam_ts, "", custom, "ViewTS")
    wire(t_node, "", custom, "Time")
    wire(n_sg, "", custom, "DawnSurge")
    wire(n_eclamp, "", custom, "EyeInv")
    wire(n_tex, "", custom, "FracTex")

    c_met = L.create_material_expression(mat, u.MaterialExpressionConstant, -80, 100)
    c_met.set_editor_property("r", 0.25)
    c_spec = L.create_material_expression(mat, u.MaterialExpressionConstant, -80, 160)
    c_spec.set_editor_property("r", 0.90)
    c_cc = L.create_material_expression(mat, u.MaterialExpressionConstant, -80, 220)
    c_cc.set_editor_property("r", 1.0)
    c_ccr = L.create_material_expression(mat, u.MaterialExpressionConstant, -80, 280)
    c_ccr.set_editor_property("r", 0.015)

    wire(custom, "", attrs, "BaseColor")
    wire(c_met, "", attrs, "Metallic")
    wire(c_spec, "", attrs, "Specular")
    wire(custom, "RoughOut", attrs, "Roughness")
    wire(custom, "Emissive", attrs, "EmissiveColor")
    wire_any(c_cc, "", attrs, ("ClearCoat", "CustomData0"))
    wire_any(c_ccr, "", attrs, ("ClearCoatRoughness", "CustomData1"))

    L.recompile_material(mat)
    E.set_metadata_tag(mat, "M16DawnRev", REV_TAG + "_v2")
    persist(mat)
    u.log("BUILT_M16DAWN_CRYSTAL: M_M16Dawn_Crystal (V2 ACES Honey-Amber Facets)")
    return mat


def build_emissive_material(mat_dest: str) -> u.Material:
    """SM6 Molten Dawn-Gold Metallic Conduit & Recessed Magwell Gills (ACES-calibrated rich liquid gold!)."""
    hlsl = """
    float3 vTS = normalize(ViewTS + float3(0.0, 0.0, 1e-4));
    float viewN = saturate(vTS.z);
    float sg = saturate(DawnSurge);

    float flow = 0.92 + 0.08 * sin(Time * (2.2 + sg * 5.0) - UV0.x * 4.5 + sin(UV0.y * 6.0) * 0.4);
    float coreRidge = pow(viewN, 2.45);
    float bodyBand  = pow(viewN, 1.25);

    // ACES-calibrated cylindrical molten gold: deep dark burnished bronze shadows + rich amber-gold ridge!
    float3 darkBronze  = float3(0.055, 0.012, 0.001);
    float3 liquidAmber = float3(0.72,  0.23,  0.005);
    float3 moltenGold  = float3(1.00,  0.58,  0.055);

    float3 baseCol = lerp(darkBronze, liquidAmber, bodyBand);
    float3 emitCol = lerp(lerp(darkBronze, liquidAmber, bodyBand), moltenGold, saturate(coreRidge * 0.85 + sg * 0.20));
    float gain = lerp(1.18, 2.35, sg);

    Emissive = emitCol * gain * flow * EyeInv;
    return baseCol;
    """
    mat = get_or_create_mat(mat_dest, "M_M16Dawn_Emissive")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_nanite", False)
    L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -920, -120)
    uv0.set_editor_property("coordinate_index", 0)
    cam_vec = L.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, -1120, 0)
    cam_ts = L.create_material_expression(mat, u.MaterialExpressionTransform, -920, 0)
    cam_ts.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    cam_ts.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    wire(cam_vec, "", cam_ts, "")
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -920, 100)
    n_sg = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -920, 180)
    n_sg.set_editor_property("parameter_name", "DawnSurge")
    n_sg.set_editor_property("default_value", 0.0)
    n_eye = L.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -1100, 260)
    n_eclamp = L.create_material_expression(mat, u.MaterialExpressionClamp, -920, 260)
    n_eclamp.set_editor_property("min_default", 0.45)
    n_eclamp.set_editor_property("max_default", 1.55)
    wire(n_eye, "", n_eclamp, "")

    custom = L.create_material_expression(mat, u.MaterialExpressionCustom, -420, 20)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", "M16Dawn_MoltenGoldConduit_V2")
    custom.set_editor_property("code", hlsl)
    c_in = []
    for nm in ("UV0", "ViewTS", "Time", "DawnSurge", "EyeInv"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        c_in.append(ci)
    custom.set_editor_property("inputs", c_in)
    co = u.CustomOutput()
    co.set_editor_property("output_name", "Emissive")
    co.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("additional_outputs", [co])

    wire(uv0, "", custom, "UV0")
    wire(cam_ts, "", custom, "ViewTS")
    wire(t_node, "", custom, "Time")
    wire(n_sg, "", custom, "DawnSurge")
    wire(n_eclamp, "", custom, "EyeInv")

    c_met = L.create_material_expression(mat, u.MaterialExpressionConstant, -160, 100)
    c_met.set_editor_property("r", 0.94)
    c_rgh = L.create_material_expression(mat, u.MaterialExpressionConstant, -160, 160)
    c_rgh.set_editor_property("r", 0.14)

    L.connect_material_property(custom, "", u.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(c_met, "", u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(c_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    L.connect_material_property(custom, "Emissive", u.MaterialProperty.MP_EMISSIVE_COLOR)

    L.recompile_material(mat)
    E.set_metadata_tag(mat, "M16DawnRev", REV_TAG + "_v2")
    persist(mat)
    u.log("BUILT_M16DAWN_EMISSIVE: M_M16Dawn_Emissive (V2 ACES Molten Amber-Gold)")
    return mat


def ensure_lod_settings() -> u.SkeletalMeshLODSettings:
    policy_path = f"{DV_GAME}/DA_M16_DawnVerdict_LODSettings"
    if E.does_asset_exist(policy_path):
        policy = u.load_asset(policy_path)
    else:
        factory = u.DataAssetFactory()
        factory.set_editor_property("data_asset_class", u.SkeletalMeshLODSettings)
        policy = A.create_asset("DA_M16_DawnVerdict_LODSettings", DV_GAME, u.SkeletalMeshLODSettings, factory)
    levels = []
    for screen, tri_pct, max_dev in (
        (1.00, 1.00, 0.00),
        (0.18, 0.50, 0.00),
        (0.08, 0.22, 0.25),
        (0.03, 0.10, 0.50),
    ):
        grp = u.SkeletalMeshLODGroupSettings()
        rs = grp.get_editor_property("reduction_settings")
        for field, val in (
            ("base_lod", 0),
            ("num_of_triangles_percentage", float(tri_pct)),
            ("num_of_vert_percentage", 1.0),
            ("max_deviation_percentage", float(max_dev)),
            ("max_bones_per_vertex", 8),
            ("enforce_bone_boundaries", True),
            ("merge_coincident_vert_bones", False),
            ("welding_threshold", 0.0),
            ("recalc_normals", False),
            ("lock_edges", True),
        ):
            try:
                rs.set_editor_property(field, val)
            except Exception as ex:
                u.log_warning(f"LODSettings {field}: {ex}")
        grp.set_editor_property("screen_size", u.PerPlatformFloat(default=float(screen)))
        grp.set_editor_property("reduction_settings", rs)
        levels.append(grp)
    policy.set_editor_property("lod_groups", levels)
    persist(policy)
    return policy


def import_skeletal_mesh(dv_mats: dict):
    m16_skel = u.load_asset(M16_SKEL_PATH)
    src_sk = u.load_asset(M16_SRC_SK_PATH)
    if not m16_skel or not src_sk:
        raise RuntimeError(f"Missing live M16 assets: skel={m16_skel}, src={src_sk}")

    # Collect exact live factory materials by slot name from live SK_M16_Manny
    src_mat_by_name = {
        str(m.material_slot_name): m.material_interface
        for m in src_sk.materials
    }
    src_arm_indices = [
        i for i, m in enumerate(src_sk.materials)
        if "Manny" in str(m.material_slot_name)
    ]
    if len(src_arm_indices) != 2:
        raise RuntimeError(f"Expected 2 arm slots on live SK_M16_Manny, got {src_arm_indices}")

    fbx_sha = sha_file(FBX_PATH)
    existing_sk = u.load_asset(DST_SK_PATH) if E.does_asset_exist(DST_SK_PATH) else None
    need_fbx = (
        existing_sk is None
        or E.get_metadata_tag(existing_sk, "M16DawnFBXSHA") != fbx_sha
        or E.get_metadata_tag(existing_sk, "M16DawnRev") != REV_TAG
        or int(S.get_lod_count(existing_sk)) != 4
    )

    if need_fbx:
        temp_fbx_name = f"{DST_SK_NAME}_TempFBX"
        temp_fbx_path = f"{DV_GAME}/{temp_fbx_name}"
        flag = "Interchange.FeatureFlags.Import.FBX"
        prev_flag = u.SystemLibrary.get_console_variable_int_value(flag)
        u.SystemLibrary.execute_console_command(None, f"{flag} 0")
        try:
            if E.does_asset_exist(temp_fbx_path):
                E.delete_asset(temp_fbx_path)

            opt = u.FbxImportUI()
            opt.automated_import_should_detect_type = False
            opt.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
            opt.import_as_skeletal = True
            opt.import_mesh = True
            opt.import_animations = False
            opt.import_materials = False
            opt.import_textures = False
            opt.create_physics_asset = False
            opt.skeleton = m16_skel
            opt.skeletal_mesh_import_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
            opt.skeletal_mesh_import_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
            opt.skeletal_mesh_import_data.set_editor_property("use_t0_as_ref_pose", False)

            task = u.AssetImportTask()
            task.filename = str(FBX_PATH)
            task.destination_path = DV_GAME
            task.destination_name = temp_fbx_name
            task.automated = True
            task.replace_existing = True
            task.replace_existing_settings = True
            task.save = False
            task.options = opt
            task.factory = u.FbxFactory()
            A.import_asset_tasks([task])
        finally:
            u.SystemLibrary.execute_console_command(None, f"{flag} {prev_flag}")
        fbx_sk = u.load_asset(temp_fbx_path)
        if not isinstance(fbx_sk, u.SkeletalMesh):
            raise RuntimeError(f"Failed importing temporary FBX {temp_fbx_path}")

        # Duplicate live SK_M16_Manny to inherit 100% bit-exact 108-bone rifle-grip RefSkeleton
        # (prevents 58-bone A-pose RefSkeleton mismatch that explodes BareSkinV9 & 1P outfit arms!)
        if existing_sk is not None:
            E.delete_loaded_asset(existing_sk)
            existing_sk = None
            u.SystemLibrary.collect_garbage()
        if E.does_asset_exist(DST_SK_PATH):
            E.delete_asset(DST_SK_PATH)
            u.SystemLibrary.collect_garbage()
        sk = E.duplicate_asset(M16_SRC_SK_PATH, DST_SK_PATH)
        if not isinstance(sk, u.SkeletalMesh):
            raise RuntimeError(f"Failed duplicating {M16_SRC_SK_PATH} -> {DST_SK_PATH}")
    else:
        u.log("FBX_SHA_MATCH: reusing existing 4-LOD SK_M16_DawnVerdict_Manny and refreshing bindings")
        sk = existing_sk
        fbx_sk = None

    if not isinstance(sk, u.SkeletalMesh):
        raise RuntimeError(f"Failed importing {DST_SK_PATH}")
    if sk.skeleton != m16_skel:
        raise RuntimeError(f"Skeleton mismatch! Got {sk.skeleton}, expected {m16_skel}")

    # Canonical 10-slot order matching modular_outfits.json hide_source_materials=[8, 9]
    CUSTOM_SLOTS = ["MI_M16Dawn_Body", "MI_M16Dawn_Handguard", "M_M16Dawn_Crystal", "M_M16Dawn_Emissive"]
    KEEP_SRC_SLOTS = ["M_M16_Magazine", "M_M16_Flash_Hider", "M_M16_PistolGrip", "M_M16_Stock", "MI_Manny_01", "MI_Manny_02"]
    canon_names = [
        "M_M16_Magazine",
        "M_M16_Flash_Hider",
        "M_M16_PistolGrip",
        "M_M16_Stock",
        "MI_M16Dawn_Body",
        "MI_M16Dawn_Handguard",
        "M_M16Dawn_Crystal",
        "M_M16Dawn_Emissive",
        "MI_Manny_01",
        "MI_Manny_02",
    ]
    bound_mats = []
    for nm in canon_names:
        mat_asset = dv_mats.get(nm) if nm in dv_mats else src_mat_by_name.get(nm)
        if mat_asset is None:
            raise RuntimeError(f"Unmapped material slot on SK_M16_DawnVerdict_Manny: {nm}")
        bound_mats.append(mat_asset)
    arm_indices = [8, 9]

    if need_fbx:
        # Merge ONLY the 4 Dawn Verdict custom WPN_* slots from temp FBX onto live SK_M16_Manny
        # (preserving SK_M16_Manny's exact RefSkeleton, BareSkinV9 arms, and factory removable parts!)
        dm_dst, out1 = G.copy_mesh_from_skeletal_mesh(
            fbx_sk, u.DynamicMesh(),
            u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
            u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
        )
        if out1 != u.GeometryScriptOutcomePins.SUCCESS:
            raise RuntimeError("Failed reading temporary FBX LOD0")

        dm_live_base, out2 = G.copy_mesh_from_skeletal_mesh(
            src_sk, u.DynamicMesh(),
            u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
            u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
        )
        if out2 != u.GeometryScriptOutcomePins.SUCCESS:
            raise RuntimeError("Failed reading live SK_M16_Manny LOD0")

        fbx_slot_names = [re.sub(r"[._]\d{3}$", "", str(s.material_slot_name)) for s in fbx_sk.materials]
        for idx, nm in enumerate(fbx_slot_names):
            if nm not in CUSTOM_SLOTS:
                M.delete_triangles_by_material_id(dm_dst, idx, True)

        src_slot_names = [str(s.material_slot_name) for s in src_sk.materials]
        for idx, nm in enumerate(src_slot_names):
            if nm not in KEEP_SRC_SLOTS:
                M.delete_triangles_by_material_id(dm_live_base, idx, True)

        uv_dst = int(Q.get_num_uv_sets(dm_dst))
        uv_base = int(Q.get_num_uv_sets(dm_live_base))
        target_uvs = max(uv_dst, uv_base)
        if uv_dst < target_uvs:
            UVS.set_num_uv_sets(dm_dst, target_uvs)
        if uv_base < target_uvs:
            UVS.set_num_uv_sets(dm_live_base, target_uvs)

        for idx, nm in enumerate(src_slot_names):
            if nm in KEEP_SRC_SLOTS:
                M.remap_material_i_ds(dm_live_base, idx, 1000 + canon_names.index(nm))
        for i in range(len(canon_names)):
            M.remap_material_i_ds(dm_live_base, 1000 + i, i)

        for idx, nm in enumerate(fbx_slot_names):
            if nm in CUSTOM_SLOTS:
                M.remap_material_i_ds(dm_dst, idx, 1000 + canon_names.index(nm))
        for i in range(len(canon_names)):
            M.remap_material_i_ds(dm_dst, 1000 + i, i)

        ED.append_mesh(dm_live_base, dm_dst, u.Transform(), True)

        write_opts = u.GeometryScriptCopyMeshToAssetOptions(
            replace_materials=True,
            new_materials=bound_mats,
            new_material_slot_names=canon_names,
            enable_recompute_normals=False,
            enable_recompute_tangents=True,
            enable_remove_degenerates=False,
            bone_hierarchy_mismatch_handling=u.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON,
        )
        _, out3 = G.copy_mesh_to_skeletal_mesh(dm_live_base, sk, write_opts, u.GeometryScriptMeshWriteLOD(lod_index=0))
        if out3 != u.GeometryScriptOutcomePins.SUCCESS:
            raise RuntimeError("Failed writing merged BareSkinV9 LOD0 to SK_M16_DawnVerdict_Manny")
        E.delete_asset(temp_fbx_path)

        sk.set_editor_property("physics_asset", None)

        b0 = S.get_lod_build_settings(sk, 0)
        b0.set_editor_property("use_full_precision_u_vs", True)
        b0.set_editor_property("use_high_precision_tangent_basis", True)
        b0.set_editor_property("recompute_normals", False)
        b0.set_editor_property("recompute_tangents", True)
        S.set_lod_build_settings(sk, 0, b0)

        lod_policy = ensure_lod_settings()
        sk.set_editor_property("lod_settings", lod_policy)
        if not S.regenerate_lod(sk, 4, True, False):
            raise RuntimeError("regenerate_lod(4) failed on SK_M16_DawnVerdict_Manny")

        for li in range(int(S.get_lod_count(sk))):
            try:
                bli = S.get_lod_build_settings(sk, li)
                bli.set_editor_property("use_full_precision_u_vs", True)
                bli.set_editor_property("use_high_precision_tangent_basis", True)
                bli.set_editor_property("recompute_normals", False)
                bli.set_editor_property("recompute_tangents", True)
                S.set_lod_build_settings(sk, li, bli)
            except Exception as ex:
                u.log_warning(f"LOD{li} build settings note: {ex}")
    else:
        # Refresh slot materials cleanly
        slots = list(sk.materials)
        for i, slot in enumerate(slots):
            slot.material_slot_name = canon_names[i]
            slot.material_interface = bound_mats[i]
            slots[i] = slot
        sk.set_editor_property("materials", slots)

    E.set_metadata_tag(sk, "M16DawnRev", REV_TAG)
    E.set_metadata_tag(sk, "M16DawnFBXSHA", fbx_sha)
    E.set_metadata_tag(sk, "BareArmsDefault", "BareSkinV9 copied from live SK_M16_Manny")
    persist(sk)

    final_lods = int(S.get_lod_count(sk))
    slot_summary = [
        (i, str(m.material_slot_name), m.material_interface.get_path_name() if m.material_interface else None)
        for i, m in enumerate(sk.materials)
    ]
    u.log(f"SAVED_SK_M16_DAWN: lods={final_lods} arm_indices={arm_indices} slots={len(slot_summary)}")
    for row in slot_summary:
        u.log(f"  SLOT[{row[0]}]: {row[1]} -> {row[2]}")

    # Sync Content/ColdSteelData/modular_outfits.json for BOTH Jason AND Kaitlin!
    mo_path = ROOT / "Content/ColdSteelData/modular_outfits.json"
    mo_data = json.loads(mo_path.read_text(encoding="utf-8-sig"))
    base_key = f"{M16_SRC_SK_PATH}.SK_M16_Manny"
    dawn_key = f"{DST_SK_PATH}.{DST_SK_NAME}"

    if base_key not in mo_data.get("profiles", {}):
        raise RuntimeError(f"Missing base M16 key in modular_outfits.json: {base_key}")
    jason_prof = copy.deepcopy(mo_data["profiles"][base_key])
    jason_prof["hide_source_materials"] = arm_indices
    mo_data["profiles"][dawn_key] = jason_prof

    synced_variants = ["default(jason)"]
    for vname, variant in mo_data.get("body_variants", {}).items():
        vprofs = variant.get("profiles", {})
        if base_key in vprofs:
            vprof = copy.deepcopy(vprofs[base_key])
            vprof["hide_source_materials"] = arm_indices
            vprofs[dawn_key] = vprof
            synced_variants.append(vname)

    mo_path.write_text(json.dumps(mo_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    u.log(f"SYNCED_MODULAR_OUTFITS: {dawn_key} hide_source_materials={arm_indices} variants={synced_variants}")

    # Sync Config/DefaultGame.ini (+DirectoriesToAlwaysCook)
    ini_path = ROOT / "Config/DefaultGame.ini"
    ini_txt = ini_path.read_text(encoding="utf-8")
    cook_line = f'+DirectoriesToAlwaysCook=(Path="{DV_GAME}")'
    if cook_line not in ini_txt:
        anchor = '+DirectoriesToAlwaysCook=(Path="/Game/Weapons/M16A2/Gameplay20260919")'
        if anchor in ini_txt:
            ini_txt = ini_txt.replace(anchor, anchor + "\n" + cook_line, 1)
        else:
            ini_txt = ini_txt.replace(
                "[/Script/UnrealEd.ProjectPackagingSettings]",
                "[/Script/UnrealEd.ProjectPackagingSettings]\n" + cook_line,
                1,
            )
        ini_path.write_text(ini_txt, encoding="utf-8")
        u.log(f"SYNCED_DEFAULT_GAME_INI: {cook_line}")

    return {
        "asset": dawn_key,
        "skeleton": m16_skel.get_path_name(),
        "lods": final_lods,
        "arm_indices": arm_indices,
        "synced_outfit_variants": synced_variants,
        "slots": slot_summary,
        "rev": REV_TAG,
    }


def import_ui_icon_assets():
    """Import the 3 generated PNG icons as Texture2D UI assets matching HK416/M4A1 layout."""
    specs = [
        (
            ROOT / "Content/ColdSteelData/AttachmentIcons20260913/ue_m16a2_receiver_m16a2_dawn_verdict_system.png",
            "/Game/ColdSteelData/AttachmentIcons20260913",
            "ue_m16a2_receiver_m16a2_dawn_verdict_system",
        ),
        (
            ROOT / "Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_m16a2_receiver_m16a2_dawn_verdict_system.png",
            "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms",
            "ue_m16a2_receiver_m16a2_dawn_verdict_system",
        ),
        (
            ROOT / "Content/ColdSteelData/Icons/ue_m16a2_m16a2_dawn_verdict_system.png",
            "/Game/ColdSteelData/Icons",
            "ue_m16a2_m16a2_dawn_verdict_system",
        ),
    ]
    imported = []
    for png, dest, name in specs:
        if not png.exists():
            raise FileNotFoundError(f"Missing icon PNG: {png}")
        task = u.AssetImportTask()
        task.filename = str(png)
        task.destination_path = dest
        task.destination_name = name
        task.automated = True
        task.replace_existing = True
        task.save = False
        A.import_asset_tasks([task])
        tx = u.load_asset(f"{dest}/{name}")
        if not isinstance(tx, u.Texture2D):
            raise RuntimeError(f"Failed importing icon Texture2D: {dest}/{name}")
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
        tx.set_editor_property("never_stream", True)
        tx.set_editor_property("srgb", True)
        persist(tx)
        imported.append(tx.get_path_name())
        u.log(f"IMPORTED_UI_ICON: {tx.get_path_name()}")
    return imported


def main():
    tex_map = import_all_textures()
    mat_dest = f"{DV_GAME}/Materials"

    master_armor = build_armor_master(mat_dest, tex_map["Body"])
    dv_mats = {
        "MI_M16Dawn_Body":      build_armor_mi("MI_M16Dawn_Body",      mat_dest, master_armor, tex_map["Body"],      pom_cm=0.055, uv_span=40.0, nrm_str=1.05),
        "MI_M16Dawn_Handguard": build_armor_mi("MI_M16Dawn_Handguard", mat_dest, master_armor, tex_map["Handguard"], pom_cm=0.045, uv_span=36.0, nrm_str=1.05),
        "M_M16Dawn_Crystal":    build_crystal_material(mat_dest, tex_map["CrystalFracture"]),
        "M_M16Dawn_Emissive":   build_emissive_material(mat_dest),
    }

    sk_info = import_skeletal_mesh(dv_mats)
    ui_icons = import_ui_icon_assets()

    receipt = {
        "rev": REV_TAG,
        "textures": {
            "Body": {k: v.get_path_name() for k, v in tex_map["Body"].items()},
            "Handguard": {k: v.get_path_name() for k, v in tex_map["Handguard"].items()},
            "CrystalFracture": tex_map["CrystalFracture"].get_path_name(),
        },
        "materials": {
            "M_M16Dawn_ArmorMaster": master_armor.get_path_name(),
            **{k: v.get_path_name() for k, v in dv_mats.items()},
        },
        "skeletal_mesh": sk_info,
        "ui_icons": ui_icons,
    }
    (PROD / "ue_import_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log("M16_DAWN_VERDICT_UE_IMPORT_COMPLETE")


if __name__ == "__main__":
    main()
