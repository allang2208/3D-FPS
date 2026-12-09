"""Phase 3 (Headless UE 5.8 Python): Import Astral Eclipse Crystal Dagger assets.

Creates isolated assets under /Game/Weapons/CrystalDagger20261206/LegendaryAstralEclipse/
plus the ColdSteel Legendary slot icon, without touching existing V4 universal rune assets:
- 18 2K Textures (Color sRGB BC7, Normal BC5 + FlipGreenChannel, Mask Linear BC7)
- Parent shader M_CrystalDaggerMark_AstralEclipse using astral_eclipse_pom.ush
- 6 MIs: MI_CrystalDagger_AstralEclipse_{Factory,Swift,HeavyBack,FoldedBalanced,CrescentRecurve,CrystalStrata}
- UI Icon: /Game/ColdSteelData/AttachmentIcons20260913/ue_crystal_dagger_blade_2_crystal_rune_astral_eclipse
- 6 VFX StaticMeshes (Nanite=False, NoCollision; assigns matching VFX materials)
- 6 SM6 VFX Materials (M_AstralCrystal_Mark, M_AstralCrescentRing, M_AstralSlashRift,
  M_AstralBladeMotes [PerInstanceCustomData -> VertexInterpolator], M_AstralShatterWave, M_AstralPrismNeedle)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import unreal as u

V4_DIR = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\MeleeUniversalRunesV4_20261208")
if str(V4_DIR) not in sys.path:
    sys.path.insert(0, str(V4_DIR))

import import_runes_v4_ue5 as v4  # noqa: E402

ASTRAL_DIR = Path(__file__).resolve().parent
HLSL_PATH = ASTRAL_DIR / "astral_eclipse_pom.ush"
OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\CrystalDaggerAstralEclipse_20261208")
BAKE_DIR = OUT_ROOT / "BakedMaps"
VFX_FBX_DIR = OUT_ROOT / "VFXMeshes"
ICON_PNG = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\AttachmentIcons20260913\ue_crystal_dagger_blade_2_crystal_rune_astral_eclipse.png")
V2_AUDIT = Path(r"F:\FPSGAMEData\ArtProduction\MeleeUniversalRunesV2_20261208\live_audit.json")
RECEIPT_PATH = OUT_ROOT / "import_receipt.json"

BASE_PKG = "/Game/Weapons/CrystalDagger20261206/LegendaryAstralEclipse"
TEX_PKG = f"{BASE_PKG}/Textures"
MAT_PKG = f"{BASE_PKG}/Materials"
VFX_PKG = f"{BASE_PKG}/VFX"
BASE_CRYSTAL_MAT = "/Game/Weapons/CrystalDagger20261206/Materials/M_CrystalDagger.M_CrystalDagger"

VARIANT_INFO = {
    "factory": "Factory",
    "swift_blade": "Swift",
    "heavy_back_blade": "HeavyBack",
    "folded_balanced_blade": "FoldedBalanced",
    "crescent_recurve_blade": "CrescentRecurve",
    "crystal_strata_blade": "CrystalStrata",
}

VFX_MESH_TO_MAT = [
    ("SM_AstralCrystal_ClusterS", "M_AstralCrystal_Mark"),
    ("SM_AstralCrystal_ClusterM", "M_AstralCrystal_Mark"),
    ("SM_AstralCrystal_CrownL", "M_AstralCrystal_Mark"),
    ("SM_AstralCrescentRing", "M_AstralCrescentRing"),
    ("SM_AstralShardNeedle", "M_AstralPrismNeedle"),
    ("SM_AstralShockRing", "M_AstralShatterWave"),
]

E = u.MaterialEditingLibrary
L = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()


def clear_exprs(mat):
    for expr in list(E.get_material_expressions(mat)):
        E.delete_material_expression(mat, expr)


def get_or_create_mat(pkg_dir: str, name: str):
    pkg_path = f"{pkg_dir}/{name}"
    mat = u.load_asset(pkg_path)
    if not isinstance(mat, u.Material):
        mat = T.create_asset(name, pkg_dir, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Failed to create/load material: {pkg_path}")
    return mat


def tex_obj_param(mat, name: str, tex, stype, x: int, y: int):
    p = E.create_material_expression(mat, u.MaterialExpressionTextureObjectParameter, x, y)
    p.set_editor_property("parameter_name", name)
    p.set_editor_property("texture", tex)
    p.set_editor_property("sampler_type", stype)
    return p


def vec_param(mat, name: str, col: tuple[float, float, float, float], x: int, y: int):
    vp = E.create_material_expression(mat, u.MaterialExpressionVectorParameter, x, y)
    vp.set_editor_property("parameter_name", name)
    vp.set_editor_property("default_value", u.LinearColor(*col))
    return vp


def sca_param(mat, name: str, val: float, x: int, y: int):
    sp = E.create_material_expression(mat, u.MaterialExpressionScalarParameter, x, y)
    sp.set_editor_property("parameter_name", name)
    sp.set_editor_property("default_value", float(val))
    return sp


def custom_hlsl(mat, x: int, y: int, desc: str, code: str, out_type, inputs_dict: dict[str, tuple]):
    node = E.create_material_expression(mat, u.MaterialExpressionCustom, x, y)
    node.set_editor_property("description", desc)
    node.set_editor_property("code", code)
    node.set_editor_property("output_type", out_type)
    pins = []
    for k in inputs_dict:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", k)
        pins.append(ci)
    node.set_editor_property("inputs", pins)
    for k, (src_node, src_pin) in inputs_dict.items():
        v4.wire(src_node, src_pin, node, k)
    return node


def build_astral_parent_material(dc, dn, dm, hlsl_code: str) -> u.Material:
    mat_name = "M_CrystalDaggerMark_AstralEclipse"
    mat = get_or_create_mat(MAT_PKG, mat_name)
    spec = v4.extract_base_pbr_spec(BASE_CRYSTAL_MAT)
    clear_exprs(mat)
    mat.set_editor_property("two_sided", spec["two_sided"])
    mat.set_editor_property("used_with_nanite", spec["used_with_nanite"])
    mat.set_editor_property("tangent_space_normal", True)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)

    created_samplers = {}
    y_cursor = -540

    def get_base_sampler(tex_path: str, stype):
        nonlocal y_cursor
        if tex_path not in created_samplers:
            t_obj = u.load_asset(tex_path)
            if not t_obj:
                raise RuntimeError(f"Missing base texture {tex_path}")
            n = E.create_material_expression(mat, u.MaterialExpressionTextureSample, -1200, y_cursor)
            n.set_editor_property("texture", t_obj)
            n.set_editor_property("sampler_type", stype)
            created_samplers[tex_path] = n
            y_cursor += 200
        return created_samplers[tex_path]

    bc_t, bc_pin, bc_st = spec["channels"]["base_color"]
    rg_t, rg_pin, rg_st = spec["channels"]["roughness"]
    mt_t, mt_pin, mt_st = spec["channels"]["metallic"]
    nm_t, nm_pin, nm_st = spec["channels"]["normal"]

    n_bc = get_base_sampler(bc_t, bc_st)
    n_rg = get_base_sampler(rg_t, rg_st)
    n_mt = get_base_sampler(mt_t, mt_st)
    n_nm = get_base_sampler(nm_t, nm_st)

    if "ao" in spec["channels"]:
        ao_t, ao_pin, ao_st = spec["channels"]["ao"]
        n_ao_node = get_base_sampler(ao_t, ao_st)
        n_ao_src = (n_ao_node, ao_pin)
    else:
        c_one = E.create_material_expression(mat, u.MaterialExpressionConstant, -1200, y_cursor)
        c_one.set_editor_property("r", 1.0)
        n_ao_src = (c_one, "")

    uv0 = E.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1620, 260)
    wpos = E.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1620, 360)
    wpos.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    lpos = E.create_material_expression(mat, u.MaterialExpressionTransformPosition, -1380, 440)
    lpos.set_editor_property("transform_source_type", u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
    lpos.set_editor_property("transform_type", u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
    v4.wire(wpos, "", lpos, "")

    cam_ws = E.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -1620, 560)
    vn_ws = E.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -1620, 660)
    n_time = E.create_material_expression(mat, u.MaterialExpressionTime, -1620, 760)

    p_rcol = tex_obj_param(mat, "RuneColor", dc, u.MaterialSamplerType.SAMPLERTYPE_COLOR, -1380, 620)
    p_rnrm = tex_obj_param(mat, "RuneNormal", dn, u.MaterialSamplerType.SAMPLERTYPE_NORMAL, -1380, 820)
    p_rmsk = tex_obj_param(mat, "RuneMask", dm, u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, -1380, 1020)

    p_gpri = vec_param(mat, "GlowColorPrimary", (0.42, 0.24, 1.00, 1.0), -1100, 640)
    p_gsec = vec_param(mat, "GlowColorSecondary", (0.42, 0.90, 1.00, 1.0), -1100, 820)
    p_axis = vec_param(mat, "FlowAxis", (0.14, 0.0, 0.99, 1.0), -1100, 1000)
    p_fmin = sca_param(mat, "FlowMin", 7.0, -900, 640)
    p_span = sca_param(mat, "FlowSpan", 20.0, -900, 720)
    p_depth = sca_param(mat, "DepthCm", 0.115, -900, 820)
    p_gstr = sca_param(mat, "GlowStrength", 2.0, -900, 920)
    p_spd = sca_param(mat, "FlowSpeed", 1.10, -900, 1020)
    p_prev = sca_param(mat, "PreviewTime", -1.0, -900, 1120)

    custom = E.create_material_expression(mat, u.MaterialExpressionCustom, -500, 160)
    custom.set_editor_property("code", hlsl_code)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT4)
    custom.set_editor_property("description", "AstralEclipse_POM_Iridescent")

    in_map = {
        "UV": (uv0, ""),
        "Position": (wpos, ""),
        "LocalPos": (lpos, ""),
        "Camera": (cam_ws, ""),
        "VertexNormal": (vn_ws, ""),
        "BaseCol": (n_bc, bc_pin),
        "BaseRough": (n_rg, rg_pin),
        "BaseMetal": (n_mt, mt_pin),
        "BaseNormal": (n_nm, nm_pin),
        "BaseAO": n_ao_src,
        "RuneColor": (p_rcol, ""),
        "RuneNormal": (p_rnrm, ""),
        "RuneMask": (p_rmsk, ""),
        "GlowColorPrimary": (p_gpri, "RGB"),
        "GlowColorSecondary": (p_gsec, "RGB"),
        "FlowAxis": (p_axis, "RGB"),
        "FlowMin": (p_fmin, ""),
        "FlowSpan": (p_span, ""),
        "DepthCm": (p_depth, ""),
        "GlowStrength": (p_gstr, ""),
        "FlowSpeed": (p_spd, ""),
        "PreviewTime": (p_prev, ""),
        "T": (n_time, ""),
    }
    in_pins = []
    for k in in_map.keys():
        ci = u.CustomInput()
        ci.set_editor_property("input_name", k)
        in_pins.append(ci)
    custom.set_editor_property("inputs", in_pins)

    out_pins = []
    for pname, width in (("NormalTangent", 3), ("Metallic", 1), ("Emissive", 3), ("AO", 1)):
        co = u.CustomOutput()
        co.set_editor_property("output_name", pname)
        co.set_editor_property("output_type", getattr(u.CustomMaterialOutputType, f"CMOT_FLOAT{width}"))
        out_pins.append(co)
    custom.set_editor_property("additional_outputs", out_pins)

    for k, (src, spin) in in_map.items():
        v4.wire(src, spin, custom, k)

    m_rgb = E.create_material_expression(mat, u.MaterialExpressionComponentMask, -240, 0)
    m_rgb.set_editor_properties({"r": True, "g": True, "b": True, "a": False})
    v4.wire(custom, "", m_rgb, "")

    m_rgh = E.create_material_expression(mat, u.MaterialExpressionComponentMask, -240, 100)
    m_rgh.set_editor_properties({"r": False, "g": False, "b": False, "a": True})
    v4.wire(custom, "", m_rgh, "")

    em_out_node, em_out_pin = custom, "Emissive"
    if spec["emissive_tex"]:
        em_t, em_st = spec["emissive_tex"]
        n_base_em = get_base_sampler(em_t, em_st)
        mul_em = E.create_material_expression(mat, u.MaterialExpressionMultiply, -240, 620)
        mul_em.set_editor_property("const_b", float(spec["emissive_scale"]))
        v4.wire(n_base_em, "RGB", mul_em, "A")
        add_em = E.create_material_expression(mat, u.MaterialExpressionAdd, -120, 560)
        v4.wire(mul_em, "", add_em, "A")
        v4.wire(custom, "Emissive", add_em, "B")
        em_out_node, em_out_pin = add_em, ""

    slab = E.create_material_expression(mat, u.MaterialExpressionSubstrateShadingModels, 140, 60)
    slab.set_editor_property("shading_model_override", u.MaterialShadingModel.MSM_DEFAULT_LIT)

    v4.wire(m_rgb, "", slab, "BaseColor")
    E.connect_material_property(m_rgb, "", u.MaterialProperty.MP_BASE_COLOR)
    v4.wire(m_rgh, "", slab, "Roughness")
    E.connect_material_property(m_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    v4.wire(custom, "Metallic", slab, "Metallic")
    E.connect_material_property(custom, "Metallic", u.MaterialProperty.MP_METALLIC)
    v4.wire(custom, "NormalTangent", slab, "Normal")
    E.connect_material_property(custom, "NormalTangent", u.MaterialProperty.MP_NORMAL)
    v4.wire(em_out_node, em_out_pin, slab, "Emissive Color")
    E.connect_material_property(em_out_node, em_out_pin, u.MaterialProperty.MP_EMISSIVE_COLOR)
    E.connect_material_property(custom, "AO", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    E.connect_material_property(slab, "", u.MaterialProperty.MP_FRONT_MATERIAL)

    errs = E.recompile_material(mat)
    if errs:
        raise RuntimeError(f"Compile error on {mat_name}: {errs}")
    L.set_metadata_tag(mat, "RuneRevision", "CrystalDaggerAstralEclipse_20261208")
    L.set_metadata_tag(mat, "OriginalPBR", BASE_CRYSTAL_MAT)
    v4.save(mat)
    return mat


def _compile_vfx_unlit(mat, blend_mode, rgb_node, rgb_pin: str, op_node, op_pin: str, is_instanced: bool = False):
    mat.set_editor_property("blend_mode", blend_mode)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("used_with_nanite", False)
    if is_instanced:
        E.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)
    E.connect_material_property(rgb_node, rgb_pin, u.MaterialProperty.MP_EMISSIVE_COLOR)
    E.connect_material_property(op_node, op_pin, u.MaterialProperty.MP_OPACITY)
    errs = E.recompile_material(mat)
    if errs:
        raise RuntimeError(f"VFX material compile error on {mat.get_name()}: {errs}")
    L.set_metadata_tag(mat, "RuneRevision", "CrystalDaggerAstralEclipse_20261208")
    v4.save(mat)
    return mat


def build_vfx_materials() -> dict[str, u.Material]:
    mats: dict[str, u.Material] = {}

    # 1. M_AstralCrystal_Mark (Translucent Unlit Fresnel violet->cyan crystal spikes)
    m1 = get_or_create_mat(VFX_PKG, "M_AstralCrystal_Mark")
    clear_exprs(m1)
    n_ws = E.create_material_expression(m1, u.MaterialExpressionPixelNormalWS, -900, -140)
    v_ws = E.create_material_expression(m1, u.MaterialExpressionCameraVectorWS, -900, -20)
    uv1 = E.create_material_expression(m1, u.MaterialExpressionTextureCoordinate, -900, 100)
    t1 = E.create_material_expression(m1, u.MaterialExpressionTime, -900, 220)
    p_pulse = sca_param(m1, "PulseStrength", 1.0, -900, 340)
    p_op1 = sca_param(m1, "OpacityScale", 0.88, -900, 440)
    p_em1 = sca_param(m1, "EmissiveBoost", 1.80, -900, 540)
    c1 = custom_hlsl(
        m1, -460, 0, "Astral crystal mark iridescent core + rim",
        """
        float ndv = saturate(abs(dot(normalize(N), normalize(V))));
        float rim = pow(1.0 - ndv, 1.8);
        float tip = saturate(1.0 - UV.y);
        float shimmer = 0.85 + 0.15 * sin(Time * 3.8 + UV.x * 6.2831);
        float3 colViolet = float3(0.30, 0.14, 0.96);
        float3 colCyan = float3(0.48, 0.94, 1.00);
        float3 col = lerp(colViolet, colCyan, saturate(rim * 0.72 + tip * 0.45));
        float energy = EmissiveBoost * PulseStrength * shimmer * (0.65 + 0.75 * rim + 0.40 * tip);
        float alpha = saturate(OpacityScale * (0.48 + 0.42 * rim + 0.25 * tip));
        return float4(min(col * energy, 2.4), alpha);
        """,
        u.CustomMaterialOutputType.CMOT_FLOAT4,
        {"N": (n_ws, ""), "V": (v_ws, ""), "UV": (uv1, ""), "Time": (t1, ""), "PulseStrength": (p_pulse, ""), "OpacityScale": (p_op1, ""), "EmissiveBoost": (p_em1, "")},
    )
    rgb1 = E.create_material_expression(m1, u.MaterialExpressionComponentMask, -180, -40)
    rgb1.set_editor_property("r", True); rgb1.set_editor_property("g", True); rgb1.set_editor_property("b", True); rgb1.set_editor_property("a", False)
    op1 = E.create_material_expression(m1, u.MaterialExpressionComponentMask, -180, 60)
    op1.set_editor_property("r", False); op1.set_editor_property("g", False); op1.set_editor_property("b", False); op1.set_editor_property("a", True)
    v4.wire(c1, "", rgb1, "")
    v4.wire(c1, "", op1, "")
    mats["M_AstralCrystal_Mark"] = _compile_vfx_unlit(m1, u.BlendMode.BLEND_TRANSLUCENT, rgb1, "", op1, "")

    # 2. M_AstralCrescentRing (Additive Unlit orbiting eclipse halo)
    m2 = get_or_create_mat(VFX_PKG, "M_AstralCrescentRing")
    clear_exprs(m2)
    uv2 = E.create_material_expression(m2, u.MaterialExpressionTextureCoordinate, -820, -40)
    t2 = E.create_material_expression(m2, u.MaterialExpressionTime, -820, 80)
    p_ra = sca_param(m2, "RingAlpha", 1.0, -820, 200)
    p_eb2 = sca_param(m2, "EmissiveBoost", 2.0, -820, 300)
    c2 = custom_hlsl(
        m2, -440, 0, "Astral crescent orbiting ring glow",
        """
        float arc = sin(saturate(UV.x) * 3.14159265);
        float edge = 1.0 - abs(UV.y * 2.0 - 1.0);
        float shimmer = 0.85 + 0.15 * sin(Time * 5.0 + UV.x * 12.566);
        float3 col = lerp(float3(0.42, 0.22, 1.00), float3(0.68, 0.96, 1.00), pow(edge, 1.4) * arc);
        float a = saturate(arc * pow(edge, 0.7) * RingAlpha);
        return float4(min(col * (EmissiveBoost * shimmer * a), 2.4), a);
        """,
        u.CustomMaterialOutputType.CMOT_FLOAT4,
        {"UV": (uv2, ""), "Time": (t2, ""), "RingAlpha": (p_ra, ""), "EmissiveBoost": (p_eb2, "")},
    )
    rgb2 = E.create_material_expression(m2, u.MaterialExpressionComponentMask, -160, -40)
    rgb2.set_editor_property("r", True); rgb2.set_editor_property("g", True); rgb2.set_editor_property("b", True); rgb2.set_editor_property("a", False)
    op2 = E.create_material_expression(m2, u.MaterialExpressionComponentMask, -160, 60)
    op2.set_editor_property("r", False); op2.set_editor_property("g", False); op2.set_editor_property("b", False); op2.set_editor_property("a", True)
    v4.wire(c2, "", rgb2, "")
    v4.wire(c2, "", op2, "")
    mats["M_AstralCrescentRing"] = _compile_vfx_unlit(m2, u.BlendMode.BLEND_ADDITIVE, rgb2, "", op2, "")

    # 3. M_AstralSlashRift (Additive Unlit, matches M_RuneRift exact params: SweepProgress, RiftFade, RiftStrength)
    m3 = get_or_create_mat(VFX_PKG, "M_AstralSlashRift")
    clear_exprs(m3)
    uv3 = E.create_material_expression(m3, u.MaterialExpressionTextureCoordinate, -860, -60)
    t3 = E.create_material_expression(m3, u.MaterialExpressionTime, -860, 60)
    p_swp = sca_param(m3, "SweepProgress", 1.0, -860, 180)
    p_fade = sca_param(m3, "RiftFade", 1.0, -860, 280)
    p_str = sca_param(m3, "RiftStrength", 0.25, -860, 380)
    c3 = custom_hlsl(
        m3, -440, 0, "Astral Eclipse slash ribbon matching M_RuneRift contract",
        """
        float head = 1.0 - smoothstep(max(SweepProgress - 0.14, 0.0), SweepProgress + 0.02, UV.x);
        float tail = smoothstep(max(SweepProgress - 0.72, -0.5), SweepProgress + 0.01, UV.x);
        float sweepMask = head * lerp(0.28, 1.0, tail) * step(UV.x, SweepProgress + 0.02);
        float bladeEdge = smoothstep(0.0, 0.35, UV.y) * smoothstep(1.0, 0.62, UV.y);
        float razorCore = smoothstep(0.55, 0.94, UV.y) * smoothstep(1.0, 0.93, UV.y);
        float3 colIndigo = float3(0.12, 0.06, 0.45);
        float3 colViolet = float3(0.44, 0.22, 1.00);
        float3 colCyan = float3(0.75, 0.96, 1.00);
        float3 col = lerp(colIndigo, colViolet, saturate(bladeEdge * 1.15));
        col = lerp(col, colCyan, saturate(razorCore + pow(tail, 2.0) * 0.45));
        float glint = pow(saturate(sin(UV.x * 48.0 - Time * 9.0) * cos(UV.y * 22.0 + Time * 5.0)), 6.0);
        col += float3(0.75, 0.92, 1.0) * (0.35 * glint);
        float inten = sweepMask * bladeEdge * RiftFade * clamp(RiftStrength * 14.0, 0.0, 2.8);
        return float4(min(col * inten, 2.4), saturate(inten));
        """,
        u.CustomMaterialOutputType.CMOT_FLOAT4,
        {"UV": (uv3, ""), "Time": (t3, ""), "SweepProgress": (p_swp, ""), "RiftFade": (p_fade, ""), "RiftStrength": (p_str, "")},
    )
    rgb3 = E.create_material_expression(m3, u.MaterialExpressionComponentMask, -160, -40)
    rgb3.set_editor_property("r", True); rgb3.set_editor_property("g", True); rgb3.set_editor_property("b", True); rgb3.set_editor_property("a", False)
    op3 = E.create_material_expression(m3, u.MaterialExpressionComponentMask, -160, 60)
    op3.set_editor_property("r", False); op3.set_editor_property("g", False); op3.set_editor_property("b", False); op3.set_editor_property("a", True)
    v4.wire(c3, "", rgb3, "")
    v4.wire(c3, "", op3, "")
    mats["M_AstralSlashRift"] = _compile_vfx_unlit(m3, u.BlendMode.BLEND_ADDITIVE, rgb3, "", op3, "")

    # 4. M_AstralBladeMotes (Additive ISM crystal motes: PerInstanceCustomData[0..1] -> VertexInterpolator!)
    m4 = get_or_create_mat(VFX_PKG, "M_AstralBladeMotes")
    clear_exprs(m4)
    uv4 = E.create_material_expression(m4, u.MaterialExpressionTextureCoordinate, -920, -140)
    t4 = E.create_material_expression(m4, u.MaterialExpressionTime, -920, -20)
    cd0 = E.create_material_expression(m4, u.MaterialExpressionPerInstanceCustomData, -1120, 120)
    cd0.set_editor_property("data_index", 0)
    cd0.set_editor_property("const_default_value", 0.25)
    vi0 = E.create_material_expression(m4, u.MaterialExpressionVertexInterpolator, -860, 120)
    v4.wire(cd0, "", vi0, "")

    cd1 = E.create_material_expression(m4, u.MaterialExpressionPerInstanceCustomData, -1120, 260)
    cd1.set_editor_property("data_index", 1)
    cd1.set_editor_property("const_default_value", 0.50)
    vi1 = E.create_material_expression(m4, u.MaterialExpressionVertexInterpolator, -860, 260)
    v4.wire(cd1, "", vi1, "")

    c4 = custom_hlsl(
        m4, -440, 0, "Astral blade ambient motes via VertexInterpolator PerInstanceCustomData",
        """
        float twinkle = 0.45 + 0.55 * sin(Time * 4.2 + Phase * 6.28318);
        float body = smoothstep(0.0, 0.25, UV.y) * smoothstep(1.0, 0.05, UV.y);
        float3 col = lerp(float3(0.42, 0.24, 1.00), float3(0.55, 0.94, 1.00), saturate(HueMix * 0.75 + UV.y * 0.5));
        float inten = twinkle * body * (0.9 + 0.9 * HueMix);
        return float4(min(col * inten, 2.2), saturate(inten));
        """,
        u.CustomMaterialOutputType.CMOT_FLOAT4,
        {"UV": (uv4, ""), "Time": (t4, ""), "Phase": (vi0, ""), "HueMix": (vi1, "")},
    )
    rgb4 = E.create_material_expression(m4, u.MaterialExpressionComponentMask, -160, -40)
    rgb4.set_editor_property("r", True); rgb4.set_editor_property("g", True); rgb4.set_editor_property("b", True); rgb4.set_editor_property("a", False)
    op4 = E.create_material_expression(m4, u.MaterialExpressionComponentMask, -160, 60)
    op4.set_editor_property("r", False); op4.set_editor_property("g", False); op4.set_editor_property("b", False); op4.set_editor_property("a", True)
    v4.wire(c4, "", rgb4, "")
    v4.wire(c4, "", op4, "")
    mats["M_AstralBladeMotes"] = _compile_vfx_unlit(m4, u.BlendMode.BLEND_ADDITIVE, rgb4, "", op4, "", is_instanced=True)

    # 5. M_AstralShatterWave (Additive Unlit expanding shockwave ring)
    m5 = get_or_create_mat(VFX_PKG, "M_AstralShatterWave")
    clear_exprs(m5)
    uv5 = E.create_material_expression(m5, u.MaterialExpressionTextureCoordinate, -820, -40)
    p_wp = sca_param(m5, "WaveProgress", 0.5, -820, 100)
    p_wa = sca_param(m5, "WaveAlpha", 1.0, -820, 220)
    c5 = custom_hlsl(
        m5, -440, 0, "Astral shatter expanding shockwave crest",
        """
        float r = saturate(UV.y);
        float crest = smoothstep(0.55, 0.92, r) * smoothstep(1.0, 0.94, r);
        float trail = smoothstep(0.0, 0.85, r) * 0.45;
        float3 col = lerp(float3(0.40, 0.18, 0.98), float3(0.76, 0.96, 1.00), saturate(crest * 1.4));
        float a = saturate((crest + trail) * WaveAlpha * (1.0 - 0.65 * WaveProgress));
        return float4(min(col * (2.2 * a), 2.4), a);
        """,
        u.CustomMaterialOutputType.CMOT_FLOAT4,
        {"UV": (uv5, ""), "WaveProgress": (p_wp, ""), "WaveAlpha": (p_wa, "")},
    )
    rgb5 = E.create_material_expression(m5, u.MaterialExpressionComponentMask, -160, -40)
    rgb5.set_editor_property("r", True); rgb5.set_editor_property("g", True); rgb5.set_editor_property("b", True); rgb5.set_editor_property("a", False)
    op5 = E.create_material_expression(m5, u.MaterialExpressionComponentMask, -160, 60)
    op5.set_editor_property("r", False); op5.set_editor_property("g", False); op5.set_editor_property("b", False); op5.set_editor_property("a", True)
    v4.wire(c5, "", rgb5, "")
    v4.wire(c5, "", op5, "")
    mats["M_AstralShatterWave"] = _compile_vfx_unlit(m5, u.BlendMode.BLEND_ADDITIVE, rgb5, "", op5, "")

    # 6. M_AstralPrismNeedle (Additive Unlit prism refraction beam & shard needle)
    m6 = get_or_create_mat(VFX_PKG, "M_AstralPrismNeedle")
    clear_exprs(m6)
    uv6 = E.create_material_expression(m6, u.MaterialExpressionTextureCoordinate, -820, -40)
    p_bp = sca_param(m6, "BeamProgress", 0.5, -820, 100)
    p_ba = sca_param(m6, "BeamAlpha", 1.0, -820, 220)
    c6 = custom_hlsl(
        m6, -440, 0, "Astral prism refraction crystal needle glow",
        """
        float lenFade = smoothstep(0.0, 0.15, UV.y) * smoothstep(1.0, 0.85, UV.y);
        float pulse = 0.70 + 0.30 * sin((UV.y - BeamProgress * 2.0) * 12.566);
        float3 col = lerp(float3(0.45, 0.22, 1.00), float3(0.75, 0.97, 1.00), smoothstep(0.2, 0.85, UV.y));
        float a = saturate(lenFade * BeamAlpha * (1.0 - 0.55 * BeamProgress));
        return float4(min(col * (2.2 * pulse * a), 2.4), a);
        """,
        u.CustomMaterialOutputType.CMOT_FLOAT4,
        {"UV": (uv6, ""), "BeamProgress": (p_bp, ""), "BeamAlpha": (p_ba, "")},
    )
    rgb6 = E.create_material_expression(m6, u.MaterialExpressionComponentMask, -160, -40)
    rgb6.set_editor_property("r", True); rgb6.set_editor_property("g", True); rgb6.set_editor_property("b", True); rgb6.set_editor_property("a", False)
    op6 = E.create_material_expression(m6, u.MaterialExpressionComponentMask, -160, 60)
    op6.set_editor_property("r", False); op6.set_editor_property("g", False); op6.set_editor_property("b", False); op6.set_editor_property("a", True)
    v4.wire(c6, "", rgb6, "")
    v4.wire(c6, "", op6, "")
    mats["M_AstralPrismNeedle"] = _compile_vfx_unlit(m6, u.BlendMode.BLEND_ADDITIVE, rgb6, "", op6, "")

    return mats


def import_vfx_meshes(vfx_mats: dict[str, u.Material]) -> dict[str, dict]:
    out = {}
    for sm_name, mat_name in VFX_MESH_TO_MAT:
        fbx = VFX_FBX_DIR / f"{sm_name}.fbx"
        if not fbx.exists():
            raise FileNotFoundError(f"Missing VFX FBX: {fbx}")
        task = u.AssetImportTask()
        task.filename = str(fbx)
        task.destination_path = VFX_PKG
        task.destination_name = sm_name
        task.automated = True
        task.replace_existing = True
        task.save = False
        opts = u.FbxImportUI()
        opts.import_mesh = True
        opts.import_materials = False
        opts.import_textures = False
        opts.import_as_skeletal = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        opts.automated_import_should_detect_type = False
        opts.static_mesh_import_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        opts.static_mesh_import_data.combine_meshes = True
        opts.static_mesh_import_data.generate_lightmap_u_vs = False
        opts.static_mesh_import_data.auto_generate_collision = False
        task.options = opts
        T.import_asset_tasks([task])

        mesh = u.load_asset(f"{VFX_PKG}/{sm_name}")
        if not isinstance(mesh, u.StaticMesh):
            raise RuntimeError(f"VFX StaticMesh import failed: {sm_name}")

        mesh.set_material(0, vfx_mats[mat_name])
        ns = mesh.get_editor_property("nanite_settings")
        ns.enabled = False
        mesh.set_editor_property("nanite_settings", ns)

        b = mesh.get_bounds()
        full_ext = [round(b.box_extent.x * 2.0, 2), round(b.box_extent.y * 2.0, 2), round(b.box_extent.z * 2.0, 2)]
        max_dim = max(full_ext)
        if sm_name == "SM_AstralShardNeedle" and not (90.0 <= max_dim <= 110.0):
            raise RuntimeError(f"SM_AstralShardNeedle expected ~100cm length, got {full_ext}")

        L.set_metadata_tag(mesh, "RuneRevision", "CrystalDaggerAstralEclipse_20261208")
        v4.save(mesh)
        out[sm_name] = {
            "path": mesh.get_path_name(),
            "nanite": bool(mesh.get_editor_property("nanite_settings").enabled),
            "size_cm": full_ext,
            "triangles": mesh.get_num_triangles(0),
            "material": vfx_mats[mat_name].get_path_name(),
        }
    return out


def main():
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    receipt = {
        "complete": False,
        "textures": [],
        "parent": "",
        "mis": [],
        "icon": "",
        "vfx_materials": [],
        "vfx_meshes": {},
        "errors": [],
    }
    try:
        audit = json.loads(V2_AUDIT.read_text(encoding="utf-8"))
        cd_blades = audit["weapons"]["crystal_dagger"]["blades"]
        hlsl_code = HLSL_PATH.read_text(encoding="utf-8")

        tex_sets = {}
        for variant, suffix in VARIANT_INFO.items():
            stem = f"T_CD_AstralEclipse_{suffix}"
            tc = v4.import_2k_tex(BAKE_DIR / f"{stem}_Color.png", f"{TEX_PKG}/{stem}_Color.{stem}_Color", "color")
            tn = v4.import_2k_tex(BAKE_DIR / f"{stem}_Normal.png", f"{TEX_PKG}/{stem}_Normal.{stem}_Normal", "normal")
            tm = v4.import_2k_tex(BAKE_DIR / f"{stem}.png", f"{TEX_PKG}/{stem}.{stem}", "mask")
            tex_sets[variant] = (tc, tn, tm)
            receipt["textures"].extend([tc.get_path_name(), tn.get_path_name(), tm.get_path_name()])

        dc, dn, dm = tex_sets["factory"]
        parent = build_astral_parent_material(dc, dn, dm, hlsl_code)
        receipt["parent"] = parent.get_path_name()

        for variant, suffix in VARIANT_INFO.items():
            bdata = cd_blades[variant]
            axis4, flow_span = v4.compute_blade_flow_params(bdata["mesh"], "crystal_dagger", variant)
            tc, tn, tm = tex_sets[variant]
            mi_name = f"MI_CrystalDagger_AstralEclipse_{suffix}"
            mi_pkg = f"{MAT_PKG}/{mi_name}"
            mi = u.load_asset(mi_pkg)
            if not isinstance(mi, u.MaterialInstanceConstant):
                mi = T.create_asset(mi_name, MAT_PKG, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
            ax, ay, az, p_min = axis4
            E.set_material_instance_parent(mi, parent)
            E.set_material_instance_texture_parameter_value(mi, "RuneColor", tc)
            E.set_material_instance_texture_parameter_value(mi, "RuneNormal", tn)
            E.set_material_instance_texture_parameter_value(mi, "RuneMask", tm)
            E.set_material_instance_vector_parameter_value(mi, "GlowColorPrimary", u.LinearColor(0.42, 0.24, 1.00, 1.0))
            E.set_material_instance_vector_parameter_value(mi, "GlowColorSecondary", u.LinearColor(0.42, 0.90, 1.00, 1.0))
            E.set_material_instance_vector_parameter_value(mi, "FlowAxis", u.LinearColor(ax, ay, az, 1.0))
            E.set_material_instance_scalar_parameter_value(mi, "FlowMin", p_min)
            E.set_material_instance_scalar_parameter_value(mi, "FlowSpan", flow_span)
            E.set_material_instance_scalar_parameter_value(mi, "DepthCm", 0.115)
            E.set_material_instance_scalar_parameter_value(mi, "GlowStrength", 2.0)
            E.set_material_instance_scalar_parameter_value(mi, "FlowSpeed", 1.10)
            E.update_material_instance(mi)
            L.set_metadata_tag(mi, "RuneRevision", "CrystalDaggerAstralEclipse_20261208")
            v4.save(mi)
            receipt["mis"].append(mi.get_path_name())

        icon_tex = v4.import_icon_tex(ICON_PNG, "ue_crystal_dagger_blade_2_crystal_rune_astral_eclipse")
        receipt["icon"] = icon_tex.get_path_name()

        vfx_mats = build_vfx_materials()
        receipt["vfx_materials"] = [m.get_path_name() for m in vfx_mats.values()]
        receipt["vfx_meshes"] = import_vfx_meshes(vfx_mats)

        receipt["complete"] = True
        RECEIPT_PATH.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
        u.log(f"ASTRAL_ECLIPSE_UE5_IMPORT_OK mis={len(receipt['mis'])} vfx_meshes={len(receipt['vfx_meshes'])}")
    except Exception as exc:
        receipt["errors"].append(repr(exc))
        RECEIPT_PATH.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
        raise


if __name__ == "__main__":
    main()
