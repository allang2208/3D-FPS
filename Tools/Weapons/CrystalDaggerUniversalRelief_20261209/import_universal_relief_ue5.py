"""Headless UE 5.8 Importer for All 18 Crystal Dagger Universal Runes (V4 Hybrid: CAD Slim Shells x v3.2 Micro-POM).

Imports 12 v3.2 Cycles-baked PBR+H textures (3 runes x {BC, N, ORM, H}) with TC_DEFAULT/TC_NORMALMAP
(never_stream=False, zero TC_Grayscale), compiles 3 shared SM6 parent materials (upgrading
M_CrystalRuneRelief_Bed with single-sampler tangent-space micro-POM), builds 3 rune MIs
(MI_CrystalRuneV4_{Wing,Knot,Peaks}), and imports all 18 StaticMeshes (3 runes x 6 blades)
under /Game/Weapons/CrystalDagger20261206/CommonRunes/Relief3D/.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import unreal as u

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\CrystalDaggerUniversalRelief_20261209")
FBX_DIR = PROD_DIR / "FBX"
V4_TEX_DIR = PROD_DIR / "V4_HybridRelief" / "03_BakedPBR" / "UE5_Ready"
RECEIPT_PATH = PROD_DIR / "ue5_import_receipt.json"

RELIEF_PKG = "/Game/Weapons/CrystalDagger20261206/CommonRunes/Relief3D"
RELIEF_MAT_PKG = f"{RELIEF_PKG}/Materials"
RELIEF_TEX_PKG = f"{RELIEF_PKG}/Textures"

RUNE_SUFFIXES = [
    ("knife_mark_wing", "Wing"),
    ("knife_mark_knot", "Knot"),
    ("knife_mark_peaks", "Peaks"),
]

VARIANT_SUFFIXES = [
    ("factory", "Factory"),
    ("swift_blade", "Swift"),
    ("heavy_back_blade", "HeavyBack"),
    ("folded_balanced_blade", "FoldedBalanced"),
    ("crescent_recurve_blade", "CrescentRecurve"),
    ("crystal_strata_blade", "CrystalStrata"),
]

SLOT_NAMES = [
    "M_CrystalRuneRelief_Metal",
    "M_CrystalRuneRelief_Bed",
    "M_CrystalRuneRelief_Emissive",
]

LOD_CONFIG = (
    (1.00, 1.000),
    (0.38, 0.280),
    (0.14, 0.120),
    (0.05, 0.045),
)

REVISION_TAG = "CrystalDaggerUniversal_HybridV4_CADxV32"

E = u.MaterialEditingLibrary
L = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def wire(src, spin: str, dst, dpin: str):
    if not E.connect_material_expressions(src, spin, dst, dpin):
        raise RuntimeError(f"Failed wiring {src.get_name()}.{spin} -> {dst.get_name()}.{dpin}")


def wire_vc_alpha(vc_node, dst_node, dst_pin: str):
    for cand in ("Alpha", "A"):
        if E.connect_material_expressions(vc_node, cand, dst_node, dst_pin):
            return
    raise RuntimeError(f"Failed wiring VertexColor alpha to {dst_node.get_name()}.{dst_pin}")


def save_asset(asset):
    pkg = asset.get_outermost().get_name()
    L.save_asset(pkg, only_if_is_dirty=False)


def get_or_create_mat(pkg_dir: str, name: str) -> u.Material:
    pkg_path = f"{pkg_dir}/{name}"
    mat = u.load_asset(pkg_path)
    if not isinstance(mat, u.Material):
        mat = T.create_asset(name, pkg_dir, u.Material, u.MaterialFactoryNew())
    if not isinstance(mat, u.Material):
        raise RuntimeError(f"Failed to create/load material: {pkg_path}")
    return mat


def import_v4_textures() -> dict[str, dict[str, u.Texture2D]]:
    """Import 12 v3.2 Cycles-baked PBR+H textures (never_stream=False, zero TC_Grayscale)."""
    imported: dict[str, dict[str, u.Texture2D]] = {}
    for _rune_id, rtag in RUNE_SUFFIXES:
        pack: dict[str, u.Texture2D] = {}
        for suffix in ("BC", "N", "ORM", "H"):
            tex_name = f"T_Rune{rtag}_{suffix}"
            png_path = V4_TEX_DIR / f"{tex_name}.png"
            if not png_path.exists():
                raise FileNotFoundError(f"Missing V4 texture: {png_path}")

            task = u.AssetImportTask()
            task.filename = str(png_path)
            task.destination_path = RELIEF_TEX_PKG
            task.destination_name = tex_name
            task.automated = True
            task.replace_existing = True
            task.replace_existing_settings = True
            task.save = False
            T.import_asset_tasks([task])

            tex = u.load_asset(f"{RELIEF_TEX_PKG}/{tex_name}.{tex_name}")
            if not isinstance(tex, u.Texture2D):
                raise RuntimeError(f"Texture import failed: {RELIEF_TEX_PKG}/{tex_name}")

            tex.modify()
            addr = u.TextureAddress.TA_WRAP if rtag == "Peaks" else u.TextureAddress.TA_CLAMP
            tex.set_editor_property("address_x", addr)
            tex.set_editor_property("address_y", addr)
            tex.set_editor_property("never_stream", False)
            tex.set_editor_property("virtual_texture_streaming", False)
            if suffix == "BC":
                tex.set_editor_property("srgb", True)
                tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
                tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
                tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
                tex.set_editor_property("max_texture_size", 2048)
            elif suffix == "N":
                tex.set_editor_property("srgb", False)
                tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
                tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_NORMAL_MAP)
                tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
                tex.set_editor_property("max_texture_size", 2048)
            elif suffix == "ORM":
                tex.set_editor_property("srgb", False)
                tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
                tex.set_editor_property("compression_no_alpha", False)
                tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_SPECULAR)
                tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
                tex.set_editor_property("max_texture_size", 1024)
            else:  # "H" (linear height - NEVER TC_Grayscale!)
                tex.set_editor_property("srgb", False)
                tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
                tex.set_editor_property("compression_quality", u.TextureCompressionQuality.TCQ_HIGHEST)
                tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_SPECULAR)
                tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
                tex.set_editor_property("max_texture_size", 1024)

            L.set_metadata_tag(tex, "RuneRevision", REVISION_TAG)
            save_asset(tex)
            pack[suffix] = tex
        imported[rtag] = pack
    return imported


def _build_bed_micropom_parent(wing_pack: dict[str, u.Texture2D]) -> u.Material:
    """Build M_CrystalRuneRelief_Bed as SM6 single-sampler tangent-space weapon micro-POM master."""
    bed_hlsl = """
    float distCam = length(P - Cam);
    float distFade = 1.0 - smoothstep(140.0, 280.0, distCam);

    float3 vTS = normalize(ViewTS + float3(0.0, 0.0, 1e-4));
    float viewN = saturate(vTS.z);
    float grazeFade = smoothstep(0.14, 0.38, viewN);

    float2 spanCm = max(float2(0.5, 0.5), float2(UVSpanX_Cm, UVSpanY_Cm));
    float2 uvHit = (ClampUV > 0.5) ? clamp(UV, float2(0.002, 0.002), float2(0.998, 0.998)) : UV;
    float hitH = 0.5;
    float pomShadow = 1.0;
    float2 gradUV = float2(0.0, 0.0);

    float3 bc = float3(0.15, 0.15, 0.15);
    float3 nBl = float3(0.0, 0.0, 1.0);
    float4 orm = float4(0.85, 0.45, 0.05, 0.0);

    #if PIXELSHADER && !RAYHITGROUPSHADER
    {
        float2 gx = ddx(UV);
        float2 gy = ddy(UV);
        float2 gxH = gx * 1.40;
        float2 gyH = gy * 1.40;

        float pomDepthCm = clamp(POM_DepthCm, 0.0, 0.22) * distFade * grazeFade;
        [branch] if (pomDepthCm > 0.008)
        {
            float2 maxOffCm = -(vTS.xy) * (pomDepthCm / max(0.38, viewN));
            float offLen = length(maxOffCm);
            if (offLen > 0.24) maxOffCm *= (0.24 / offLen);
            float2 maxOffUV = maxOffCm / spanCm;

            const int STEPS = 12;
            float invS = 1.0 / (float)STEPS;
            float prevT = 0.0, curT = 0.50;
            float curH = 0.50;
            bool hitFound = false;

            [loop] for (int i = 0; i <= STEPS; ++i)
            {
                float t = (float)i * invS;
                float2 uT = UV + (t - 0.50) * maxOffUV;
                if (ClampUV > 0.5) uT = clamp(uT, float2(0.002, 0.002), float2(0.998, 0.998));
                float hT = Texture2DSampleGrad(TexH, TexHSampler, uT, gxH, gyH).r;
                if ((1.0 - t) <= hT) { curT = t; curH = hT; hitFound = true; break; }
                prevT = t; curH = hT;
            }
            float hitT = curT;
            if (hitFound && curT > 0.0)
            {
                float loT = prevT, hiT = curT;
                [unroll] for (int b = 0; b < 4; ++b)
                {
                    float midT = 0.5 * (loT + hiT);
                    float2 uM = UV + (midT - 0.50) * maxOffUV;
                    if (ClampUV > 0.5) uM = clamp(uM, float2(0.002, 0.002), float2(0.998, 0.998));
                    float hM = Texture2DSampleGrad(TexH, TexHSampler, uM, gxH, gyH).r;
                    if (hM >= (1.0 - midT)) { hiT = midT; curH = hM; } else { loT = midT; }
                }
                hitT = 0.5 * (loT + hiT);
            }
            uvHit = UV + (hitT - 0.50) * maxOffUV;
            if (ClampUV > 0.5) uvHit = clamp(uvHit, float2(0.002, 0.002), float2(0.998, 0.998));
            hitH = curH;

            float2 shDirUV = float2(0.035, -0.040) / spanCm * distFade;
            float shOcc = 0.0;
            [unroll] for (int s = 1; s <= 4; ++s)
            {
                float sf = (float)s * 0.25;
                float2 uS = uvHit + shDirUV * sf;
                if (ClampUV > 0.5) uS = clamp(uS, float2(0.002, 0.002), float2(0.998, 0.998));
                float hSh = Texture2DSampleGrad(TexH, TexHSampler, uS, gxH, gyH).r;
                shOcc = max(shOcc, (hSh - (hitH + sf * 0.14)) * 2.2);
            }
            pomShadow = clamp(1.0 - shOcc * 0.36 * distFade, 0.58, 1.0);
        }
        else
        {
            hitH = Texture2DSampleGrad(TexH, TexHSampler, uvHit, gxH, gyH).r;
        }

        float eps = 0.0022;
        float hXp = Texture2DSampleGrad(TexH, TexHSampler, uvHit + float2(eps, 0.0), gxH, gyH).r;
        float hYp = Texture2DSampleGrad(TexH, TexHSampler, uvHit + float2(0.0, eps), gxH, gyH).r;
        gradUV = float2(hitH - hXp, hitH - hYp) * (0.28 * distFade);

        bc = Texture2DSampleGrad(TexBC, TexHSampler, uvHit, gx, gy).rgb;
        nBl = UnpackNormalMap(Texture2DSampleGrad(TexN, TexHSampler, uvHit, gx, gy));
        orm = Texture2DSampleGrad(TexORM, TexHSampler, uvHit, gx, gy);
    }
    #else
    {
        bc = Texture2DSampleLevel(TexBC, TexHSampler, uvHit, 1.0).rgb;
        nBl = UnpackNormalMap(Texture2DSampleLevel(TexN, TexHSampler, uvHit, 1.0));
        orm = Texture2DSampleLevel(TexORM, TexHSampler, uvHit, 1.0);
    }
    #endif

    float vcAO = lerp(0.76, 1.0, pow(saturate(VCA), 0.48));
    float finalAO = clamp(lerp(0.42, 1.0, orm.r) * pomShadow * vcAO, 0.38, 1.0);
    float3 bcLift = pow(max(bc, float3(1e-4, 1e-4, 1e-4)), 0.68) * AlbedoGain * TintRGB.rgb;
    float3 col = saturate(bcLift * lerp(0.78, 1.10, finalAO));
    float met = saturate(orm.b) * MetallicScale;
    float rough = clamp(lerp(0.26, 0.64, orm.g), 0.22, 0.74);
    Metallic = met;
    AO = finalAO;
    float sheenFill = lerp(SheenBoost * 0.48, SheenBoost, met) * finalAO * (0.78 + 0.32 * (1.0 - viewN));
    float pulse = 1.0 + 0.09 * sin(Time * PulseSpeed);
    float emitMask = pow(saturate(orm.a), 1.05);
    Emissive = col * sheenFill + bc * (emitMask * GlowBoost * pulse);
    NormalTS = normalize(float3(nBl.xy * NormalStrength + gradUV, max(0.25, nBl.z)));
    return float4(col, rough);
    """

    mat = get_or_create_mat(RELIEF_MAT_PKG, "M_CrystalRuneRelief_Bed")
    for expr in list(E.get_material_expressions(mat)):
        E.delete_material_expression(mat, expr)

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_nanite", False)
    mat.set_editor_property("tangent_space_normal", True)

    uv_node = E.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -920, -40)
    vc = E.create_material_expression(mat, u.MaterialExpressionVertexColor, -920, 60)
    wpos = E.create_material_expression(mat, u.MaterialExpressionWorldPosition, -920, 180)
    wpos.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    cam_pos = E.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -920, 260)
    cam_vec = E.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, -1120, 360)
    cam_ts = E.create_material_expression(mat, u.MaterialExpressionTransform, -920, 360)
    cam_ts.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    cam_ts.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    wire(cam_vec, "", cam_ts, "")
    time_node = E.create_material_expression(mat, u.MaterialExpressionTime, -920, 460)

    def _tex_param(pname: str, tex: u.Texture2D, stype, y_off: int):
        p = E.create_material_expression(mat, u.MaterialExpressionTextureObjectParameter, -920, y_off)
        p.set_editor_property("parameter_name", pname)
        p.set_editor_property("texture", tex)
        p.set_editor_property("sampler_type", stype)
        return p

    def _sca_param(pname: str, val: float, y_off: int):
        p = E.create_material_expression(mat, u.MaterialExpressionScalarParameter, -680, y_off)
        p.set_editor_property("parameter_name", pname)
        p.set_editor_property("default_value", float(val))
        return p

    def _vec_param(pname: str, rgba: tuple[float, float, float, float], y_off: int):
        vp = E.create_material_expression(mat, u.MaterialExpressionVectorParameter, -680, y_off)
        vp.set_editor_property("parameter_name", pname)
        vp.set_editor_property("default_value", u.LinearColor(*rgba))
        return vp

    in_map: dict[str, tuple] = {
        "UV": (uv_node, ""),
        "VC": (vc, ""),
        "VCA": (vc, "__ALPHA__"),
        "P": (wpos, ""),
        "Cam": (cam_pos, ""),
        "ViewTS": (cam_ts, ""),
        "Time": (time_node, ""),
        "TexBC": (_tex_param("TexBC", wing_pack["BC"], u.MaterialSamplerType.SAMPLERTYPE_COLOR, 560), ""),
        "TexN": (_tex_param("TexN", wing_pack["N"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, 680), ""),
        "TexORM": (_tex_param("TexORM", wing_pack["ORM"], u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, 800), ""),
        "TexH": (_tex_param("TexH", wing_pack["H"], u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, 920), ""),
        "POM_DepthCm": (_sca_param("POM_DepthCm", 0.090, 220), ""),
        "NormalStrength": (_sca_param("NormalStrength", 1.25, 290), ""),
        "UVSpanX_Cm": (_sca_param("UVSpanX_Cm", 3.2, 360), ""),
        "UVSpanY_Cm": (_sca_param("UVSpanY_Cm", 13.5, 430), ""),
        "ClampUV": (_sca_param("ClampUV", 1.0, 500), ""),
        "GlowBoost": (_sca_param("GlowBoost", 2.6, 570), ""),
        "AlbedoGain": (_sca_param("AlbedoGain", 1.68, 640), ""),
        "PulseSpeed": (_sca_param("PulseSpeed", 1.4, 710), ""),
        "MetallicScale": (_sca_param("MetallicScale", 0.50, 780), ""),
        "SheenBoost": (_sca_param("SheenBoost", 0.22, 850), ""),
        "TintRGB": (_vec_param("TintRGB", (1.0, 1.0, 1.0, 1.0), 940), "RGB"),
    }

    custom = E.create_material_expression(mat, u.MaterialExpressionCustom, -420, 140)
    custom.set_editor_property("description", "CrystalRuneV4_MicroPOM")
    custom.set_editor_property("code", bed_hlsl)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT4)

    in_pins = []
    for k in in_map.keys():
        ci = u.CustomInput()
        ci.set_editor_property("input_name", k)
        in_pins.append(ci)
    custom.set_editor_property("inputs", in_pins)

    out_pins = []
    for pname, width in (("Metallic", 1), ("Emissive", 3), ("AO", 1), ("NormalTS", 3)):
        co = u.CustomOutput()
        co.set_editor_property("output_name", pname)
        co.set_editor_property("output_type", getattr(u.CustomMaterialOutputType, f"CMOT_FLOAT{width}"))
        out_pins.append(co)
    custom.set_editor_property("additional_outputs", out_pins)

    for k, (src, spin) in in_map.items():
        if spin == "__ALPHA__":
            wire_vc_alpha(src, custom, k)
        else:
            wire(src, spin, custom, k)

    m_rgb = E.create_material_expression(mat, u.MaterialExpressionComponentMask, -180, 40)
    m_rgb.set_editor_properties({"r": True, "g": True, "b": True, "a": False})
    wire(custom, "", m_rgb, "")

    m_rgh = E.create_material_expression(mat, u.MaterialExpressionComponentMask, -180, 140)
    m_rgh.set_editor_properties({"r": False, "g": False, "b": False, "a": True})
    wire(custom, "", m_rgh, "")

    slab = E.create_material_expression(mat, u.MaterialExpressionSubstrateShadingModels, 140, 80)
    slab.set_editor_property("shading_model_override", u.MaterialShadingModel.MSM_DEFAULT_LIT)

    wire(m_rgb, "", slab, "BaseColor")
    E.connect_material_property(m_rgb, "", u.MaterialProperty.MP_BASE_COLOR)
    wire(m_rgh, "", slab, "Roughness")
    E.connect_material_property(m_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    wire(custom, "Metallic", slab, "Metallic")
    E.connect_material_property(custom, "Metallic", u.MaterialProperty.MP_METALLIC)
    wire(custom, "NormalTS", slab, "Normal")
    E.connect_material_property(custom, "NormalTS", u.MaterialProperty.MP_NORMAL)
    wire(custom, "Emissive", slab, "Emissive Color")
    E.connect_material_property(custom, "Emissive", u.MaterialProperty.MP_EMISSIVE_COLOR)
    E.connect_material_property(custom, "AO", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    E.connect_material_property(slab, "", u.MaterialProperty.MP_FRONT_MATERIAL)

    errs = E.recompile_material(mat)
    if errs:
        raise RuntimeError(f"Compile error on M_CrystalRuneRelief_Bed (MicroPOM): {errs}")
    L.set_metadata_tag(mat, "RuneRevision", REVISION_TAG)
    save_asset(mat)
    return mat


def create_v4_material_instances(parent_bed: u.Material, textures: dict[str, dict[str, u.Texture2D]]) -> dict[str, u.MaterialInstanceConstant]:
    """Create MI_CrystalRuneV4_{Wing,Knot,Peaks} pointing to their baked v3.2 PBR+H maps."""
    specs = {
        "Wing": (
            {"POM_DepthCm": 0.090, "NormalStrength": 1.28, "UVSpanX_Cm": 3.2, "UVSpanY_Cm": 13.5, "ClampUV": 1.0, "GlowBoost": 2.0, "AlbedoGain": 1.68, "MetallicScale": 0.48, "SheenBoost": 0.22},
            (1.18, 1.04, 0.84, 1.0),
        ),
        "Knot": (
            {"POM_DepthCm": 0.095, "NormalStrength": 1.30, "UVSpanX_Cm": 3.2, "UVSpanY_Cm": 14.0, "ClampUV": 1.0, "GlowBoost": 2.6, "AlbedoGain": 1.82, "MetallicScale": 0.52, "SheenBoost": 0.24},
            (0.98, 1.06, 1.24, 1.0),
        ),
        "Peaks": (
            {"POM_DepthCm": 0.105, "NormalStrength": 1.40, "UVSpanX_Cm": 3.2, "UVSpanY_Cm": 3.2, "ClampUV": 0.0, "GlowBoost": 4.8, "AlbedoGain": 1.75, "MetallicScale": 0.35, "SheenBoost": 0.14},
            (1.02, 1.04, 1.08, 1.0),
        ),
    }
    mis: dict[str, u.MaterialInstanceConstant] = {}
    for rtag, (scalars, tint) in specs.items():
        mi_name = f"MI_CrystalRuneV4_{rtag}"
        full = f"{RELIEF_MAT_PKG}/{mi_name}"
        if L.does_asset_exist(full):
            mi = u.load_asset(full)
        else:
            mi = T.create_asset(mi_name, RELIEF_MAT_PKG, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        if not isinstance(mi, u.MaterialInstanceConstant):
            raise RuntimeError(f"Failed creating MaterialInstanceConstant: {full}")

        E.set_material_instance_parent(mi, parent_bed)
        pack = textures[rtag]
        for param_name, suffix in (("TexBC", "BC"), ("TexN", "N"), ("TexORM", "ORM"), ("TexH", "H")):
            E.set_material_instance_texture_parameter_value(mi, param_name, pack[suffix])
        for pname, pval in scalars.items():
            E.set_material_instance_scalar_parameter_value(mi, pname, float(pval))
        E.set_material_instance_vector_parameter_value(mi, "TintRGB", u.LinearColor(*tint))
        E.update_material_instance(mi)
        L.set_metadata_tag(mi, "RuneRevision", REVISION_TAG)
        save_asset(mi)
        mis[rtag] = mi
    return mis


def build_vc_sm6_material(
    name: str,
    hlsl_body: str,
    extra_inputs: dict[str, tuple] | None = None,
) -> u.Material:
    mat = get_or_create_mat(RELIEF_MAT_PKG, name)
    for expr in list(E.get_material_expressions(mat)):
        E.delete_material_expression(mat, expr)

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_nanite", False)
    mat.set_editor_property("tangent_space_normal", True)

    uv_node = E.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -780, 40)
    vc = E.create_material_expression(mat, u.MaterialExpressionVertexColor, -780, 140)

    custom = E.create_material_expression(mat, u.MaterialExpressionCustom, -420, 120)
    custom.set_editor_property("description", name)
    custom.set_editor_property("code", hlsl_body)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT4)

    in_map: dict[str, tuple] = {"UV": (uv_node, ""), "VC": (vc, ""), "VCA": (vc, "__ALPHA__")}
    if extra_inputs:
        for k, val in extra_inputs.items():
            if k == "ScalarGlow":
                sp = E.create_material_expression(mat, u.MaterialExpressionScalarParameter, -780, 280)
                sp.set_editor_property("parameter_name", "GlowStrength")
                sp.set_editor_property("default_value", float(val[0]))
                in_map[k] = (sp, "")
            elif k == "ScalarPulse":
                sp = E.create_material_expression(mat, u.MaterialExpressionScalarParameter, -780, 360)
                sp.set_editor_property("parameter_name", "PulseSpeed")
                sp.set_editor_property("default_value", float(val[0]))
                in_map[k] = (sp, "")
            elif k == "Time":
                tn = E.create_material_expression(mat, u.MaterialExpressionTime, -780, 440)
                in_map[k] = (tn, "")

    in_pins = []
    for k in in_map.keys():
        ci = u.CustomInput()
        ci.set_editor_property("input_name", k)
        in_pins.append(ci)
    custom.set_editor_property("inputs", in_pins)

    out_pins = []
    for pname, width in (("Metallic", 1), ("Emissive", 3), ("AO", 1), ("NormalTS", 3)):
        co = u.CustomOutput()
        co.set_editor_property("output_name", pname)
        co.set_editor_property("output_type", getattr(u.CustomMaterialOutputType, f"CMOT_FLOAT{width}"))
        out_pins.append(co)
    custom.set_editor_property("additional_outputs", out_pins)

    for k, (src, spin) in in_map.items():
        if spin == "__ALPHA__":
            wire_vc_alpha(src, custom, k)
        else:
            wire(src, spin, custom, k)

    m_rgb = E.create_material_expression(mat, u.MaterialExpressionComponentMask, -180, 40)
    m_rgb.set_editor_properties({"r": True, "g": True, "b": True, "a": False})
    wire(custom, "", m_rgb, "")

    m_rgh = E.create_material_expression(mat, u.MaterialExpressionComponentMask, -180, 140)
    m_rgh.set_editor_properties({"r": False, "g": False, "b": False, "a": True})
    wire(custom, "", m_rgh, "")

    slab = E.create_material_expression(mat, u.MaterialExpressionSubstrateShadingModels, 140, 80)
    slab.set_editor_property("shading_model_override", u.MaterialShadingModel.MSM_DEFAULT_LIT)

    wire(m_rgb, "", slab, "BaseColor")
    E.connect_material_property(m_rgb, "", u.MaterialProperty.MP_BASE_COLOR)
    wire(m_rgh, "", slab, "Roughness")
    E.connect_material_property(m_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    wire(custom, "Metallic", slab, "Metallic")
    E.connect_material_property(custom, "Metallic", u.MaterialProperty.MP_METALLIC)
    wire(custom, "NormalTS", slab, "Normal")
    E.connect_material_property(custom, "NormalTS", u.MaterialProperty.MP_NORMAL)
    wire(custom, "Emissive", slab, "Emissive Color")
    E.connect_material_property(custom, "Emissive", u.MaterialProperty.MP_EMISSIVE_COLOR)
    E.connect_material_property(custom, "AO", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    E.connect_material_property(slab, "", u.MaterialProperty.MP_FRONT_MATERIAL)

    errs = E.recompile_material(mat)
    if errs:
        raise RuntimeError(f"Compile error on {name}: {errs}")
    L.set_metadata_tag(mat, "RuneRevision", REVISION_TAG)
    save_asset(mat)
    return mat


def build_relief_materials(wing_pack: dict[str, u.Texture2D]) -> list[u.Material]:
    metal_hlsl = """
    float2 p = UV * float2(620.0, 140.0);
    float2 q = float2(UV.x * 290.0 - UV.y * 410.0, UV.x * 410.0 + UV.y * 290.0);
    float sp = sin(p.x); float cp = cos(p.x); float spy = sin(p.y); float cpy = cos(p.y);
    float sq = sin(q.x); float cq = cos(q.x); float sqy = sin(q.y); float cqy = cos(q.y);
    float g = 0.5 + 0.30 * sp * cpy + 0.20 * sq * cqy;
    float gx = 0.024 * cp * cpy + 0.016 * cq * cqy;
    float gy = -0.016 * sp * spy - 0.012 * sq * sqy;
    float3 col = saturate(pow(saturate(VC.rgb), 0.56) * 1.42);
    float lum = dot(col, float3(0.299, 0.587, 0.114));
    float ao = pow(saturate(VCA), 0.60);
    float rough = clamp(lerp(0.38, 0.22, saturate(lum)) + (g - 0.5) * 0.04, 0.18, 0.46);
    Metallic = lerp(0.36, 0.56, ao);
    Emissive = col * (0.22 * (0.50 + 0.50 * ao));
    AO = lerp(0.58, 1.0, ao);
    NormalTS = normalize(float3(gx, gy, 1.0));
    return float4(col, rough);
    """
    m_metal = build_vc_sm6_material("M_CrystalRuneRelief_Metal", metal_hlsl)
    m_bed = _build_bed_micropom_parent(wing_pack)

    emissive_hlsl = """
    float a = saturate(VCA);
    float pulse = 1.0 + 0.10 * sin(Time * ScalarPulse);
    Metallic = 0.0;
    Emissive = VC.rgb * (pow(a, 1.15) * ScalarGlow * pulse);
    AO = 1.0;
    NormalTS = float3(0.0, 0.0, 1.0);
    return float4(VC.rgb, lerp(0.32, 0.05, a));
    """
    m_emissive = build_vc_sm6_material(
        "M_CrystalRuneRelief_Emissive",
        emissive_hlsl,
        extra_inputs={"ScalarGlow": (2.4,), "ScalarPulse": (1.4,), "Time": ()},
    )
    return [m_metal, m_bed, m_emissive]


def import_relief_mesh(fbx_path: Path, mesh_name: str, mats: list[u.MaterialInterface]) -> dict:
    if not fbx_path.exists():
        raise FileNotFoundError(f"Missing FBX: {fbx_path}")

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH

    sd = opts.static_mesh_import_data
    sd.combine_meshes = True
    sd.auto_generate_collision = False
    sd.generate_lightmap_u_vs = False
    sd.convert_scene = True
    sd.convert_scene_unit = True
    sd.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = RELIEF_PKG
    task.destination_name = mesh_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opts
    task.factory = u.FbxFactory()
    T.import_asset_tasks([task])

    mesh = u.load_asset(f"{RELIEF_PKG}/{mesh_name}.{mesh_name}")
    if not isinstance(mesh, u.StaticMesh):
        raise RuntimeError(f"StaticMesh import failed: {RELIEF_PKG}/{mesh_name}")

    slots = list(mesh.get_editor_property("static_materials"))
    if len(slots) != 3:
        raise RuntimeError(f"Expected 3 material slots on {mesh_name}, got {len(slots)}")
    for idx, (slot, mat, sname) in enumerate(zip(slots, mats, SLOT_NAMES)):
        slot.set_editor_property("material_slot_name", u.Name(sname))
        slot.set_editor_property("material_interface", mat)
        mesh.set_material(idx, mat)
    mesh.set_editor_property("static_materials", slots)

    ns = mesh.get_editor_property("nanite_settings")
    ns.enabled = False
    mesh.set_editor_property("nanite_settings", ns)

    if hasattr(SM_SUB, "remove_collisions"):
        SM_SUB.remove_collisions(mesh)

    red = u.StaticMeshReductionOptions()
    red.auto_compute_lod_screen_size = False
    red.reduction_settings = [
        u.StaticMeshReductionSettings(percent_triangles=p, screen_size=s)
        for p, s in LOD_CONFIG
    ]
    if SM_SUB.set_lods(mesh, red) != len(LOD_CONFIG):
        raise RuntimeError(f"Failed generating {len(LOD_CONFIG)} LODs on {mesh_name}")

    for lod_idx in range(len(LOD_CONFIG)):
        bs = SM_SUB.get_lod_build_settings(mesh, lod_idx)
        bs.set_editor_property("recompute_normals", False)
        bs.set_editor_property("recompute_tangents", False if lod_idx == 0 else True)
        bs.set_editor_property("use_mikk_t_space", True)
        bs.set_editor_property("use_high_precision_tangent_basis", True)
        bs.set_editor_property("use_full_precision_u_vs", True)
        SM_SUB.set_lod_build_settings(mesh, lod_idx, bs)

    L.set_metadata_tag(mesh, "RuneRevision", REVISION_TAG)
    save_asset(mesh)

    lod_tris = [int(mesh.get_num_triangles(i)) for i in range(int(SM_SUB.get_lod_count(mesh)))]
    b = mesh.get_bounds()
    return {
        "path": mesh.get_path_name(),
        "nanite": bool(mesh.get_editor_property("nanite_settings").enabled),
        "lods": len(lod_tris),
        "lod_triangles": lod_tris,
        "slots": [str(s.get_editor_property("material_slot_name")) for s in mesh.get_editor_property("static_materials")],
        "bounds_cm": [round(b.box_extent.x * 2.0, 3), round(b.box_extent.y * 2.0, 3), round(b.box_extent.z * 2.0, 3)],
    }


def main():
    mats_only = os.environ.get("FPS_UNIV_RELIEF_MATS_ONLY") == "1"
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    receipt = {
        "complete": False,
        "revision": REVISION_TAG,
        "textures": {},
        "materials": [],
        "material_instances": [],
        "meshes": {},
        "errors": [],
    }
    if mats_only and RECEIPT_PATH.exists():
        try:
            prev = json.loads(RECEIPT_PATH.read_text(encoding="utf-8"))
            if isinstance(prev.get("meshes"), dict):
                receipt["meshes"] = prev["meshes"]
        except Exception:
            pass
    try:
        textures = import_v4_textures()
        for rtag, pack in textures.items():
            receipt["textures"][rtag] = {s: t.get_path_name() for s, t in pack.items()}

        mats = build_relief_materials(textures["Wing"])
        receipt["materials"] = [m.get_path_name() for m in mats]

        mis = create_v4_material_instances(mats[1], textures)
        receipt["material_instances"] = [m.get_path_name() for m in mis.values()]

        if not mats_only:
            for rune_id, rune_tag in RUNE_SUFFIXES:
                mesh_mats = [mats[0], mis[rune_tag], mats[2]]
                for variant_id, var_tag in VARIANT_SUFFIXES:
                    sm_name = f"SM_CrystalDagger_Rune{rune_tag}_{var_tag}"
                    fbx_path = FBX_DIR / f"{sm_name}.fbx"
                    receipt["meshes"][f"{rune_id}__{variant_id}"] = import_relief_mesh(fbx_path, sm_name, mesh_mats)

        receipt["complete"] = True
        RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
        u.log(
            f"CRYSTAL_DAGGER_UNIVERSAL_UE5_IMPORT_OK mats_only={mats_only} "
            f"textures={sum(len(v) for v in receipt['textures'].values())} "
            f"mis={len(receipt['material_instances'])} meshes={len(receipt['meshes'])} mats={len(receipt['materials'])}"
        )
    except Exception as exc:
        receipt["errors"].append(repr(exc))
        RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
        raise


if __name__ == "__main__":
    main()
