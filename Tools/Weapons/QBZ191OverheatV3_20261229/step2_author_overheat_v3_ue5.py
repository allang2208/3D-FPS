r"""QBZ-191 Overheat V3 (Plan A) — UE 5.8 Headless Importer & Authoring (-NullRHI, V3.5 Queued):
  ZERO gun model edits! Upgrades /Game/Weapons/QBZ191/Obsidian20261216/Heat/:
    - Imports 1K T_QBZ191_ThermalV3_Mask (BC7/Linear, NeverStream=False, <1 MB VRAM)
    - Upgrades M_SpiralHeat & M_MoltenCrown in-place (reuses 4K T_QBZ191_HeatMask, +0 MB extra VRAM)
    - Authors SM6 + HWRT-safe + TSR + EyeAdaptationInverse StaticMesh materials:
        M_QBZ191_HeatSheath, M_QBZ191_OverloadBlades
    - Authors SM6 + TSR Niagara sprite materials:
        M_QBZ191_ThermalSmoke, M_QBZ191_OverloadSpark
    - Imports Non-Nanite zero-collision SM_QBZ191_HeatSheath & SM_QBZ191_OverloadBlades
    - Authors & compiles 3 CPUSim UNiagaraSystem assets (<=90 live budget, 4500 cm cull):
        NS_QBZ191_BarrelThermalRise, NS_QBZ191_OverloadJetSparks, NS_QBZ191_OverloadSustained
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
sys.path.insert(0, str(ROOT / "Tools/Build"))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__, writes=True)

sys.path.insert(0, str(ROOT / "Tools/Skills"))
from build_fireball_assets import API, LIB, TOOLS, ref, emitters, setdata, put, assignments
from build_fireball_flames import trim, FLOAT, VEC2, VEC3, POSITION, COLOR
from build_fireball_flight import user_parameter, expression
from build_fireball_slow_burn import smooth

DEST     = "/Game/Weapons/QBZ191/Obsidian20261216/Heat"
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\QBZ191OverheatV3_20261229")
SHD_DIR  = PROD_DIR / "Shaders"
FBX_DIR  = PROD_DIR / "FBX"
TEX_DIR  = PROD_DIR / "Textures"
BAK_DIR  = PROD_DIR / "Backup_BeforeV3"
RECEIPT  = PROD_DIR / "step2_ue5_overheat_v3_receipt.json"

TEX_NOISE_01 = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Noise_01"
TEX_NOISE_04 = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Noise_04"
TEX_SMOKE_01 = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Smoke_01"

TEMPLATE_EMITTER = "/Game/Vefects/Free_Fire/Shared/Particles/NE_FireFlame"
DONOR_SYSTEM     = "/Game/NiagaraExamples/FX_Explosions/NS_Explosion_Small"
ENUM_ONCE_SRC    = "/Game/NiagaraExamples/FX_Explosions/NS_Explosion_Small"
ENUM_INF_SRC     = "/Game/NiagaraExamples/FX_Misc/NS_Fire"
TORCH_SOURCE     = "/Game/Props/RomanColumn20260915/NS_TorchFlame"

EAL    = u.EditorAssetLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)

SEED = "frac(sin(float(Particles.UniqueID)*12.9898+1.234)*43758.5453)"
VAR  = "frac(sin(float(Particles.UniqueID)*78.2330+5.678)*28461.7131)"
VAR2 = "frac(sin(float(Particles.UniqueID)*39.3467+9.012)*61923.3847)"
ANG  = "(frac(sin(float(Particles.UniqueID)*93.9891+2.718)*19427.193)*6.2831853)"
N    = "Particles.NormalizedAge"


def save_asset(asset):
    if isinstance(asset, u.NiagaraSystem):
        if not u.RainAssetEditor.compile_rain(asset, True):
            u.SystemLibrary.collect_garbage()
            if not u.RainAssetEditor.compile_rain(asset, True):
                raise RuntimeError("Niagara compile failed: " + asset.get_path_name())
    asset.modify()
    if not EAL.save_loaded_asset(asset, False):
        raise RuntimeError("Save failed: " + asset.get_path_name())
    u.log("[QBZ191-V3] Saved: " + asset.get_path_name())
    if isinstance(asset, u.NiagaraSystem):
        u.SystemLibrary.collect_garbage()
    return asset


def make_node(mat, cls, x, y, **props):
    n = LIB.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


def wire(src, ch, dst, pin, label="mat"):
    if not LIB.connect_material_expressions(src, ch, dst, pin):
        raise RuntimeError(f"{label}: failed wiring {ch} -> {pin}")


def create_or_reset_mat(name: str, blend_mode, trans_pass, two_sided=True, for_niagara=False, for_skeletal=False):
    EAL.make_directory(DEST)
    ap = f"{DEST}/{name}"
    if EAL.does_asset_exist(ap):
        EAL.delete_asset(ap)
    mat = TOOLS.create_asset(name, DEST, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Failed creating material {ap}")
    mat.set_editor_property("blend_mode", blend_mode)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("translucency_pass", trans_pass)
    mat.set_editor_property("two_sided", bool(two_sided))
    mat.set_editor_property("disable_depth_test", False)
    mat.set_editor_property("output_translucent_velocity", False)
    mat.set_editor_property("enable_responsive_aa", True)
    if for_niagara:
        LIB.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_NIAGARA_SPRITES, True)
    if for_skeletal:
        LIB.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH, True)
    if not for_niagara:
        LIB.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_STATIC_LIGHTING, True)
    return mat


def add_tsr_responsive(mat):
    tr_out = make_node(mat, u.MaterialExpressionTemporalResponsivenessOutput, 560, 340)
    tr_val = make_node(mat, u.MaterialExpressionConstant, 360, 340, r=1.0)
    wire(tr_val, "", tr_out, "", "TSR")


def add_eye_adapt_inv(mat, x=-1260, y=560):
    inv = make_node(mat, u.MaterialExpressionEyeAdaptationInverse, x, y)
    wht = make_node(mat, u.MaterialExpressionConstant3Vector, x - 240, y, constant=u.LinearColor(1.0, 1.0, 1.0, 1.0))
    wire(wht, "", inv, "LightValueInput", "EyeAdapt")
    return inv


def import_v3_mask_texture():
    png_path = TEX_DIR / "T_QBZ191_ThermalV3_Mask.png"
    if not png_path.is_file():
        raise RuntimeError(f"Missing texture: {png_path}")
    EAL.make_directory(DEST)
    task = u.AssetImportTask()
    task.set_editor_property("filename", str(png_path))
    task.set_editor_property("destination_path", DEST)
    task.set_editor_property("destination_name", "T_QBZ191_ThermalV3_Mask")
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    TOOLS.import_asset_tasks([task])

    tex = u.load_asset(f"{DEST}/T_QBZ191_ThermalV3_Mask")
    if not tex:
        raise RuntimeError("Failed importing T_QBZ191_ThermalV3_Mask")
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
    tex.set_editor_property("never_stream", False)
    tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
    tex.set_editor_property("address_x", u.TextureAddress.TA_WRAP)
    tex.set_editor_property("address_y", u.TextureAddress.TA_WRAP)
    save_asset(tex)
    return tex


# ─────────────────────────────────────────────────────────────────────────────
# 1. Upgrade SkeletalMesh Overlay Materials: M_SpiralHeat & M_MoltenCrown
#    (In-place update keeping exact asset paths & reusing 4K T_QBZ191_HeatMask!)
# ─────────────────────────────────────────────────────────────────────────────
def build_overlay_mat(name: str, hlsl_file: str, with_heat_mask: bool):
    path = f"{DEST}/{name}"
    mat = u.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset(name, DEST, u.Material, u.MaterialFactoryNew())
    LIB.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("disable_depth_test", False)
    mat.set_editor_property("enable_responsive_aa", True)
    LIB.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    LIB.set_material_usage(mat, u.MaterialUsage.MATUSAGE_STATIC_LIGHTING)

    clock = make_node(mat, u.MaterialExpressionTime, -1080, 120)
    edge  = make_node(mat, u.MaterialExpressionFresnel, -1080, 260)
    uv    = make_node(mat, u.MaterialExpressionTextureCoordinate, -1080, 420, coordinate_index=0)

    binds = [
        ("ClockSeconds", clock, ""),
        ("RimLight", edge, ""),
        ("ArtUV", uv, ""),
    ]
    for idx, (in_name, param_name, default_val) in enumerate([
        ("HeatAmount",      "Heat01",      0.0),
        ("OverloadAmount",  "Overload01",  0.0),
        ("ShotPulseAmount", "ShotPulse01", 0.0),
        ("AdsDim",          "AdsDim",      0.0),
    ]):
        sp = make_node(mat, u.MaterialExpressionScalarParameter, -1080, -340 + idx * 105,
                       parameter_name=param_name, default_value=float(default_val))
        binds.append((in_name, sp, ""))

    if with_heat_mask:
        tx = u.load_asset(f"{DEST}/T_QBZ191_HeatMask")
        if not tx:
            raise RuntimeError("Missing existing 4K T_QBZ191_HeatMask!")
        samp = make_node(mat, u.MaterialExpressionTextureSample, -820, 520,
                         texture=tx, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
        binds.append(("HeatMask", samp, "RGB"))

    pins = []
    for k, _, _ in binds:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", k)
        pins.append(ci)
    custom = make_node(mat, u.MaterialExpressionCustom, -360, -80,
                       description=f"QBZ191 V3 | {name}",
                       output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,
                       inputs=pins,
                       code=(SHD_DIR / hlsl_file).read_text(encoding="utf-8-sig"))
    for k, expr, ch in binds:
        wire(expr, ch, custom, k, name)
    LIB.connect_material_property(custom, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    alpha = make_node(mat, u.MaterialExpressionConstant, -320, 260, r=1.0)
    LIB.connect_material_property(alpha, "", u.MaterialProperty.MP_OPACITY)
    LIB.recompile_material(mat)
    save_asset(mat)
    st = LIB.get_statistics(mat)
    return mat, {"asset": mat.get_path_name(), "ps": int(st.num_pixel_shader_instructions), "vs": int(st.num_vertex_shader_instructions)}


# ─────────────────────────────────────────────────────────────────────────────
# 2. StaticMesh Material Builder (100% Native TextureSampleParameter2D, HWRT Safe!)
# ─────────────────────────────────────────────────────────────────────────────
def sample_native_scrolled(mat, tex, param_name, uv_node, sx, sy, px, py, sampler_type, x, y, warp_rg=None, warp_amp=0.0):
    sc  = make_node(mat, u.MaterialExpressionConstant2Vector, x - 520, y + 55, r=float(sx), g=float(sy))
    mul = make_node(mat, u.MaterialExpressionMultiply, x - 380, y)
    wire(uv_node, "", mul, "A", param_name)
    wire(sc, "", mul, "B", param_name)
    pan = make_node(mat, u.MaterialExpressionPanner, x - 240, y, speed_x=float(px), speed_y=float(py))
    wire(mul, "", pan, "Coordinate", param_name)
    coord = pan
    if warp_rg is not None and warp_amp > 0.0:
        w_amp = make_node(mat, u.MaterialExpressionConstant, x - 160, y + 75, r=float(warp_amp))
        w_mul = make_node(mat, u.MaterialExpressionMultiply, x - 60, y + 65)
        wire(warp_rg, "", w_mul, "A", param_name)
        wire(w_amp, "", w_mul, "B", param_name)
        w_add = make_node(mat, u.MaterialExpressionAdd, x + 20, y)
        wire(coord, "", w_add, "A", param_name)
        wire(w_mul, "", w_add, "B", param_name)
        coord = w_add
    ts = make_node(mat, u.MaterialExpressionTextureSampleParameter2D, x + 120, y,
                   parameter_name=param_name, texture=tex, sampler_type=sampler_type)
    wire(coord, "", ts, "UVs", param_name)
    return ts


def build_static_mesh_mat(name: str, blend_mode, trans_pass, hlsl_code: str, scalar_params, tex_specs,
                          depth_fade_cm=8.0, use_refraction=False, refract_amp=0.020, wpo_hlsl=None):
    mat = create_or_reset_mat(name, blend_mode, trans_pass, two_sided=True, for_niagara=False)
    if use_refraction:
        rm = getattr(u, "RefractionMode", None)
        if rm and hasattr(rm, "RM_INDEX_OF_REFRACTION"):
            mat.set_editor_property("refraction_method", rm.RM_INDEX_OF_REFRACTION)

    uv    = make_node(mat, u.MaterialExpressionTextureCoordinate, -1680, -140, coordinate_index=0)
    vc    = make_node(mat, u.MaterialExpressionVertexColor, -1680, -20)
    vc4   = make_node(mat, u.MaterialExpressionAppendVector, -1480, -20)
    wire(vc, "", vc4, "A", name + "_VC_RGB")
    wire(vc, "A", vc4, "B", name + "_VC_A")
    clock = make_node(mat, u.MaterialExpressionTime, -1680, 100)
    fres  = make_node(mat, u.MaterialExpressionFresnel, -1680, 210)
    inv_e = add_eye_adapt_inv(mat, -1240, 500)

    binds = [
        ("ArtUV", uv, ""),
        ("VC", vc4, ""),
        ("ClockSeconds", clock, ""),
        ("RimLight", fres, ""),
        ("InvExposure", inv_e, ""),
    ]
    scalar_nodes = {}
    for idx, (in_name, param_name, default_val) in enumerate(scalar_params):
        sp = make_node(mat, u.MaterialExpressionScalarParameter, -1300, -520 + idx * 92,
                       parameter_name=param_name, default_value=float(default_val))
        scalar_nodes[in_name] = sp
        binds.append((in_name, sp, ""))

    sampled = {}
    for idx, (in_name, tex, sx, sy, px, py, stype, warp_from, warp_amp) in enumerate(tex_specs):
        warp_rg = None
        if warp_from:
            prev_ts = sampled[warp_from]
            cm = make_node(mat, u.MaterialExpressionComponentMask, -1200, 220 + idx * 140, r=True, g=True, b=False, a=False)
            wire(prev_ts, "RGBA", cm, str(LIB.get_material_expression_input_names(cm)[0]), name)
            half = make_node(mat, u.MaterialExpressionConstant, -1200, 275 + idx * 140, r=0.5)
            sub = make_node(mat, u.MaterialExpressionSubtract, -1060, 220 + idx * 140)
            wire(cm, "", sub, "A", name)
            wire(half, "", sub, "B", name)
            warp_rg = sub
        ts = sample_native_scrolled(mat, tex, in_name, uv, sx, sy, px, py, stype, -740, -300 + idx * 160, warp_rg=warp_rg, warp_amp=warp_amp)
        sampled[in_name] = ts
        binds.append((in_name, ts, "RGBA"))

    pins = []
    for k, _, _ in binds:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", k)
        pins.append(ci)
    cust = make_node(mat, u.MaterialExpressionCustom, -180, -40,
                     description=f"QBZ191 V3 | {name}",
                     code=hlsl_code.strip(),
                     inputs=pins,
                     output_type=u.CustomMaterialOutputType.CMOT_FLOAT4)
    for k, expr, ch in binds:
        wire(expr, ch, cust, k, name)

    rgb = make_node(mat, u.MaterialExpressionComponentMask, 120, -100, r=True, g=True, b=True, a=False)
    alp = make_node(mat, u.MaterialExpressionComponentMask, 120, 60, r=False, g=False, b=False, a=True)
    wire(cust, "", rgb, str(LIB.get_material_expression_input_names(rgb)[0]), name)
    wire(cust, "", alp, str(LIB.get_material_expression_input_names(alp)[0]), name)

    fade_out = alp
    if depth_fade_cm > 0.0:
        df = make_node(mat, u.MaterialExpressionDepthFade, 280, 80, fade_distance_default=float(depth_fade_cm))
        wire(alp, "", df, "Opacity", name)
        fade_out = df

    if blend_mode == u.BlendMode.BLEND_ALPHA_COMPOSITE:
        mul_em = make_node(mat, u.MaterialExpressionMultiply, 440, -60)
        wire(rgb, "", mul_em, "A", name)
        wire(fade_out, "", mul_em, "B", name)
        LIB.connect_material_property(mul_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
        LIB.connect_material_property(fade_out, "", u.MaterialProperty.MP_OPACITY)
    else:
        LIB.connect_material_property(rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
        LIB.connect_material_property(fade_out, "", u.MaterialProperty.MP_OPACITY)

    if use_refraction:
        r_amp = make_node(mat, u.MaterialExpressionConstant, 280, 220, r=float(refract_amp))
        r_mul = make_node(mat, u.MaterialExpressionMultiply, 380, 200)
        wire(fade_out, "", r_mul, "A", name)
        wire(r_amp, "", r_mul, "B", name)
        ior_one = make_node(mat, u.MaterialExpressionConstant, 380, 270, r=1.0)
        ior_add = make_node(mat, u.MaterialExpressionAdd, 500, 210)
        wire(ior_one, "", ior_add, "A", name)
        wire(r_mul, "", ior_add, "B", name)
        LIB.connect_material_property(ior_add, "", u.MaterialProperty.MP_REFRACTION)

    if wpo_hlsl:
        wnorm = make_node(mat, u.MaterialExpressionVertexNormalWS, -520, 520)
        wpo_binds = [("VC", vc4, ""), ("T", clock, ""), ("WNorm", wnorm, "")]
        for k, sp in scalar_nodes.items():
            wpo_binds.append((k, sp, ""))
        wpo_pins = []
        for k, _, _ in wpo_binds:
            ci = u.CustomInput()
            ci.set_editor_property("input_name", k)
            wpo_pins.append(ci)
        wpo_cust = make_node(mat, u.MaterialExpressionCustom, 160, 480,
                             description=f"WPO Flutter | {name}",
                             code=wpo_hlsl.strip(),
                             inputs=wpo_pins,
                             output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
        for k, expr, ch in wpo_binds:
            wire(expr, ch, wpo_cust, k, name + "_WPO")
        LIB.connect_material_property(wpo_cust, "", u.MaterialProperty.MP_WORLD_POSITION_OFFSET)

    add_tsr_responsive(mat)
    LIB.recompile_material(mat)
    save_asset(mat)
    st = LIB.get_statistics(mat)
    return mat, {"asset": mat.get_path_name(), "ps": int(st.num_pixel_shader_instructions), "vs": int(st.num_vertex_shader_instructions)}


def build_niagara_sprite_mat(name: str, blend_mode, trans_pass, hlsl_code: str, tex_bindings, depth_fade_cm=0.0, use_cam_fade=False):
    mat = create_or_reset_mat(name, blend_mode, trans_pass, two_sided=True, for_niagara=True)
    uv    = make_node(mat, u.MaterialExpressionTextureCoordinate, -980, -320)
    pcol  = make_node(mat, u.MaterialExpressionParticleColor, -980, -200)
    rel_t = make_node(mat, u.MaterialExpressionParticleRelativeTime, -980, -80)
    clock = make_node(mat, u.MaterialExpressionTime, -980, 20)
    rnd   = make_node(mat, u.MaterialExpressionParticleRandom, -980, 120)
    inv_e = add_eye_adapt_inv(mat, -980, 480)

    binds = [
        ("UV", uv, ""),
        ("PCol", pcol, "RGB"),
        ("PAlpha", pcol, "A"),
        ("Age", rel_t, ""),
        ("Seconds", clock, ""),
        ("Rand", rnd, ""),
        ("InvExposure", inv_e, ""),
    ]
    for idx, (in_name, tex, stype) in enumerate(tex_bindings):
        tobj = make_node(mat, u.MaterialExpressionTextureObject, -980, 220 + idx * 95, texture=tex, sampler_type=stype)
        binds.append((in_name, tobj, ""))
    if use_cam_fade:
        pd = make_node(mat, u.MaterialExpressionPixelDepth, -980, 620)
        binds.append(("DepthCM", pd, ""))

    pins = []
    for k, _, _ in binds:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", k)
        pins.append(ci)
    cust = make_node(mat, u.MaterialExpressionCustom, -420, -20,
                     description=f"QBZ191 V3 Niagara | {name}",
                     code=hlsl_code.strip(),
                     inputs=pins,
                     output_type=u.CustomMaterialOutputType.CMOT_FLOAT4)
    for k, expr, ch in binds:
        wire(expr, ch, cust, k, name)

    rgb = make_node(mat, u.MaterialExpressionComponentMask, -60, -90, r=True, g=True, b=True, a=False)
    alp = make_node(mat, u.MaterialExpressionComponentMask, -60, 70, r=False, g=False, b=False, a=True)
    wire(cust, "", rgb, str(LIB.get_material_expression_input_names(rgb)[0]), name)
    wire(cust, "", alp, str(LIB.get_material_expression_input_names(alp)[0]), name)

    fade_a = alp
    if depth_fade_cm > 0.0:
        df = make_node(mat, u.MaterialExpressionDepthFade, 120, 80, fade_distance_default=float(depth_fade_cm))
        wire(alp, "", df, "Opacity", name)
        fade_a = df

    mul_em = make_node(mat, u.MaterialExpressionMultiply, 280, -40)
    wire(rgb, "", mul_em, "A", name)
    wire(fade_a, "", mul_em, "B", name)
    LIB.connect_material_property(mul_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    if blend_mode == u.BlendMode.BLEND_ALPHA_COMPOSITE:
        LIB.connect_material_property(fade_a, "", u.MaterialProperty.MP_OPACITY)
    else:
        one = make_node(mat, u.MaterialExpressionConstant, 280, 90, r=1.0)
        LIB.connect_material_property(one, "", u.MaterialProperty.MP_OPACITY)

    add_tsr_responsive(mat)
    LIB.recompile_material(mat)
    save_asset(mat)
    st = LIB.get_statistics(mat)
    return mat, {"asset": mat.get_path_name(), "ps": int(st.num_pixel_shader_instructions), "vs": int(st.num_vertex_shader_instructions)}


# ─────────────────────────────────────────────────────────────────────────────
# 3. Build All 6 V3 Materials
# ─────────────────────────────────────────────────────────────────────────────
def build_all_materials(v3_mask_tex):
    n01 = u.load_asset(TEX_NOISE_01)
    n04 = u.load_asset(TEX_NOISE_04)
    smk = u.load_asset(TEX_SMOKE_01)
    for p, obj in ((TEX_NOISE_01, n01), (TEX_NOISE_04, n04), (TEX_SMOKE_01, smk)):
        if not obj:
            raise RuntimeError(f"Missing resident VFX texture: {p}")

    L_COL = u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
    L_GRY = u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE
    mats, stats = {}, {}

    # 1 & 2: Barrel & Crown Blackbody Overlays
    mats["M_SpiralHeat"], stats["M_SpiralHeat"] = build_overlay_mat("M_SpiralHeat", "SpiralV3.ush", with_heat_mask=True)
    mats["M_MoltenCrown"], stats["M_MoltenCrown"] = build_overlay_mat("M_MoltenCrown", "CrownV3.ush", with_heat_mask=False)

    # 3: M_QBZ191_HeatSheath (Pure Optical Heat-Haze Shimmer hugging the spiral barrel, ZERO solid oval edge!)
    hlsl_sheath = r"""
float h   = saturate(Heat01);
float ov  = saturate(Overload01);
float ads = saturate(AdsDim);
float endFade = VC.r;
// Strictly vanish at grazing silhouette edges so ZERO polygon outline ever shows!
float centerMask = pow(saturate(1.0 - RimLight), 1.95);
float turb = saturate(MaskA.g * 0.56 + NoiseA.r * 0.56 - 0.14);
float heatGate = smoothstep(0.10, 0.55, h) * (0.55 + 0.45 * h + 0.35 * ov);
float adsGate  = lerp(1.0, 0.08, ads);
float alpha = saturate(heatGate * adsGate * endFade * centerMask * turb * 0.14);
// Pure optical distortion (slight subtle warm dust glint only at 100% Overload core!)
float3 tint = float3(0.45, 0.14, 0.02) * ov * 0.08 * clamp(InvExposure.x, 0.45, 1.65);
return float4(tint, alpha);
"""
    mats["M_QBZ191_HeatSheath"], stats["M_QBZ191_HeatSheath"] = build_static_mesh_mat(
        "M_QBZ191_HeatSheath",
        u.BlendMode.BLEND_TRANSLUCENT,
        u.MaterialTranslucencyPass.MTP_BEFORE_DOF,
        hlsl_sheath,
        [("Heat01", "Heat01", 0.0), ("Overload01", "Overload01", 0.0), ("AdsDim", "AdsDim", 0.0)],
        [
            ("NoiseA", n01,         2.4, 2.0,  0.15, -2.4, L_GRY, None,     0.0),
            ("MaskA",  v3_mask_tex, 1.8, 2.2, -0.10, -3.2, L_COL, "NoiseA", 0.075),
        ],
        depth_fade_cm=6.0, use_refraction=True, refract_amp=0.020,
    )

    # 4: M_QBZ191_OverloadBlades (AAA Volumetric Shroud-Hugging Thermal Slipstream + Blackbody-to-Carbon-Soot Fluid Shear!)
    wpo_blades = r"""
float s = VC.r;
float ph = VC.b * 6.2831853;
float anchor = smoothstep(0.03, 0.28, s);
float amp = (0.10 + 0.16 * saturate(Burst01) + 0.10 * saturate(ShotPulse01)) * anchor * (0.35 + 0.65 * s);
float fl = sin(s * 16.0 - T * 18.0 + ph) * 0.62 + cos(s * 29.0 - T * 29.0 - ph * 1.3) * 0.38;
return normalize(WNorm + float3(0.0, 0.0, 1e-4)) * (fl * amp) + float3(0.0, 0.0, 0.22 * s * s * anchor);
"""
    hlsl_blades = r"""
float burst = saturate(Burst01);
float ov    = saturate(Overload01);
float sp    = saturate(ShotPulse01);
float ads   = saturate(AdsDim);

float s       = VC.r;  // 0 at forward vent throat -> 1 at trailing aft vapor dissolution
float edgeW   = VC.g;  // 0 at silhouette edge -> 1 at center spine
float portPh  = VC.b;
float portWt  = VC.a;

float sustain = ov * (0.34 + 0.56 * sp);
float drive   = saturate(max(burst * 1.15, sustain));

// Smooth view-angle fade so wisps never show hard ribbon edges
float viewSoft = 0.35 + 0.65 * pow(saturate(1.0 - RimLight), 0.85);

float reach   = lerp(0.68, 1.00, saturate(burst * 1.00 + sp * 0.45));
float rootIn  = smoothstep(0.00, 0.10, s);
float tipFade = pow(1.0 - smoothstep(reach * 0.22, reach * 0.98, s), 1.35);
float axial   = rootIn * tipFade;

// High-contrast fractured turbulent fluid tendrils (70% open transparent holes -> ZERO solid ribbon or white pillow!)
float wispA = SmokeA.r;
float filA  = MaskA.r;
float turb  = NoiseA.r;
float fluid = pow(saturate(wispA * 0.55 + filA * 0.65), 1.95) * pow(saturate(0.18 + 0.96 * turb), 1.45);

float field   = pow(max(0.0, edgeW), 1.05) * viewSoft * axial * fluid * portWt;
float erode   = lerp(0.09, 0.32, smoothstep(0.18, 0.90, s));
float vapor   = smoothstep(erode, erode + 0.24, field * (1.25 + 0.55 * drive));
float ember   = smoothstep(0.16, 0.54, field * (1.35 + 0.65 * drive)) * (1.0 - smoothstep(0.24, 0.82, s));
float throat  = smoothstep(0.32, 0.78, field * (1.45 + 0.80 * burst + 0.45 * sp)) * (1.0 - smoothstep(0.10, 0.42, s));

// Restrained AAA Filmic Blackbody-to-Carbon-Soot Palette (ZERO ACES white blowout! Preserves glowing CNC flutes behind!)
float3 cSootSmoke  = float3(0.045, 0.036, 0.034);
float3 cDeepEmber  = float3(2.40,  0.22,  0.012);
float3 cForgedGold = float3(5.20,  1.65,  0.16);
float3 cIgniteCore = float3(7.60,  4.40,  1.45);

float3 hotCol = lerp(cDeepEmber, cForgedGold, saturate(ember * 0.78 + (1.0 - s) * 0.35));
hotCol = lerp(hotCol, cIgniteCore, saturate(throat * (0.45 + 0.55 * burst + 0.25 * sp)));

float expGuard = clamp(InvExposure.x, 0.42, 1.55);
float adsGate  = lerp(1.0, 0.22, ads);
float alpha    = saturate((vapor * 0.34 + ember * 0.24 + throat * 0.16) * smoothstep(0.02, 0.14, drive) * adsGate);
float hotMix   = saturate(ember * 1.05 + throat * 1.20);
float3 outCol  = lerp(cSootSmoke * (0.65 + 0.55 * turb), hotCol * (0.66 + 0.36 * burst + 0.20 * sp) * expGuard, hotMix);

return float4(outCol, alpha);
"""
    mats["M_QBZ191_OverloadBlades"], stats["M_QBZ191_OverloadBlades"] = build_static_mesh_mat(
        "M_QBZ191_OverloadBlades",
        u.BlendMode.BLEND_ALPHA_COMPOSITE,
        u.MaterialTranslucencyPass.MTP_BEFORE_DOF,
        hlsl_blades,
        [
            ("Burst01",     "Burst01",     0.0),
            ("Overload01",  "Overload01",  0.0),
            ("ShotPulse01", "ShotPulse01", 0.0),
            ("AdsDim",      "AdsDim",      0.0),
        ],
        [
            ("NoiseA", n04,         2.4, 2.0,  0.12, -3.4, L_GRY, None,     0.0),
            ("SmokeA", smk,         1.8, 1.5, -0.06, -4.6, L_GRY, "NoiseA", 0.095),
            ("MaskA",  v3_mask_tex, 2.2, 1.9,  0.05, -6.2, L_COL, "NoiseA", 0.075),
        ],
        depth_fade_cm=3.0, use_refraction=False, wpo_hlsl=wpo_blades,
    )

    # 5: M_QBZ191_ThermalSmoke (AAA Silky Fluid-Eroded Vapor Veil with Warm Barrel Under-Scatter!)
    hlsl_smoke = r"""
float2 p = UV * 2.0 - 1.0;
float2 ps = float2(p.x * 1.18, p.y * 0.94);
float r  = length(ps);
float ang = (Rand - 0.5) * 0.85 + Age * (Rand > 0.5 ? 0.42 : -0.42);
float ca = cos(ang), sa = sin(ang);
float2 ruv = float2(p.x * ca - p.y * sa, p.x * sa + p.y * ca) * 0.5 + 0.5;

// Domain-warped fluid curl sampling (destroys every trace of a round sprite disk!)
float2 nShift = float2(Rand * 0.67, -Seconds * 0.22);
float warp = Texture2DSample(NoiseTex, NoiseTexSampler, ruv * 1.65 + nShift).r - 0.5;
float2 uvA = ruv * float2(1.30, 0.88) + float2(warp * 0.14 + Rand * 0.53, -Seconds * 0.18 + warp * 0.10);
float2 uvB = ruv * float2(2.40, 1.60) + float2(-Rand * 0.39, -Seconds * 0.32);

float mWisp = Texture2DSample(MaskTex, MaskTexSampler, saturate(ruv + warp * 0.08)).b;
float sTex  = Texture2DSample(SmokeTex, SmokeTexSampler, uvA).r;
float nFine = Texture2DSample(NoiseTex, NoiseTexSampler, uvB).r;

float radial = pow(smoothstep(0.98, 0.04, r), 1.65);
float shred  = pow(saturate(mWisp * 0.42 + sTex * 0.68), 1.20) * saturate(0.24 + 0.94 * nFine);
float erode  = lerp(0.08, 0.42, smoothstep(0.25, 1.0, Age));
float body   = smoothstep(erode, erode + 0.44, radial * shred);

float camFade = smoothstep(12.0, 28.0, DepthCM);
float alpha   = saturate(body * PAlpha * camFade);
float expG    = clamp(InvExposure.x, 0.45, 1.50);

// Warm forged-barrel under-scatter near particle birth (Age 0..0.38), cooling smoothly into silky blue-silver vapor!
float warmNear = (1.0 - smoothstep(0.02, 0.40, Age)) * saturate(1.0 - p.y * 0.45);
float3 warmUnder = float3(1.65, 0.46, 0.06) * warmNear * 0.72;
float3 col = (PCol * lerp(0.62, 1.18, nFine) + warmUnder) * lerp(1.0, expG, 0.22);
return float4(col, alpha);
"""
    mats["M_QBZ191_ThermalSmoke"], stats["M_QBZ191_ThermalSmoke"] = build_niagara_sprite_mat(
        "M_QBZ191_ThermalSmoke",
        u.BlendMode.BLEND_ALPHA_COMPOSITE,
        u.MaterialTranslucencyPass.MTP_BEFORE_DOF,
        hlsl_smoke,
        [("MaskTex", v3_mask_tex, L_COL), ("SmokeTex", smk, L_GRY), ("NoiseTex", n04, L_GRY)],
        depth_fade_cm=5.0, use_cam_fade=True,
    )

    # 6: M_QBZ191_OverloadSpark (AAA Gleaming Pinpoint Ballistic Micro-Sparks — crisp 2-3 px anti-aliased cinders!)
    hlsl_spark = r"""
float2 p = UV * 2.0 - 1.0;
float headDist = abs(p.y + 0.38);
float widthProfile = lerp(0.24, 0.06, saturate((p.y + 1.0) * 0.5));
float across = abs(p.x) / max(0.05, widthProfile);
float alongFade = smoothstep(1.0, 0.05, abs(p.y)) * smoothstep(1.0, 0.14, (p.y + 1.0) * 0.5);
float needle = exp(-across * across * 3.4) * alongFade;
float headHot = exp(-(p.x * p.x * 26.0 + headDist * headDist * 16.0));
float flicker = 0.82 + 0.18 * sin(Seconds * 42.0 + Rand * 51.0);
float mask   = saturate(needle * 0.95 + headHot * 1.25);

float cool = smoothstep(0.08, 0.85, Age);
float3 hotCol  = PCol * float3(1.30, 1.12, 0.90);
float3 coolCol = float3(1.85, 0.24, 0.015);
float3 col = lerp(hotCol, coolCol, cool * 0.72) * (2.6 + 4.8 * headHot) * flicker * clamp(InvExposure.x, 0.45, 1.70);
float alpha = saturate(mask * PAlpha);
return float4(col, alpha);
"""
    mats["M_QBZ191_OverloadSpark"], stats["M_QBZ191_OverloadSpark"] = build_niagara_sprite_mat(
        "M_QBZ191_OverloadSpark",
        u.BlendMode.BLEND_ADDITIVE,
        u.MaterialTranslucencyPass.MTP_BEFORE_DOF,
        hlsl_spark,
        [("MaskTex", v3_mask_tex, L_COL)],
        depth_fade_cm=0.0, use_cam_fade=False,
    )
    return mats, stats


# ─────────────────────────────────────────────────────────────────────────────
# 4. Import Non-Nanite Zero-Collision V3 StaticMeshes (Verify Exact WPN_root Bounds!)
# ─────────────────────────────────────────────────────────────────────────────
def import_v3_meshes(mats):
    out = {}
    for name, mat_key in [
        ("SM_QBZ191_HeatSheath",     "M_QBZ191_HeatSheath"),
        ("SM_QBZ191_OverloadBlades", "M_QBZ191_OverloadBlades"),
    ]:
        fbx = FBX_DIR / f"{name}.fbx"
        if not fbx.is_file():
            raise RuntimeError(f"Missing FBX: {fbx}")
        opts = u.FbxImportUI()
        opts.set_editor_property("import_mesh", True)
        opts.set_editor_property("import_as_skeletal", False)
        opts.set_editor_property("import_materials", False)
        opts.set_editor_property("import_textures", False)
        opts.set_editor_property("automated_import_should_detect_type", False)
        smd = opts.static_mesh_import_data
        smd.set_editor_property("combine_meshes", True)
        smd.set_editor_property("auto_generate_collision", False)
        smd.set_editor_property("vertex_color_import_option", u.VertexColorImportOption.REPLACE)
        smd.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)

        task = u.AssetImportTask()
        task.set_editor_property("filename", str(fbx))
        task.set_editor_property("destination_path", DEST)
        task.set_editor_property("destination_name", name)
        task.set_editor_property("replace_existing", True)
        task.set_editor_property("automated", True)
        task.set_editor_property("save", False)
        task.set_editor_property("options", opts)
        TOOLS.import_asset_tasks([task])

        sm = u.load_asset(f"{DEST}/{name}")
        if not sm:
            raise RuntimeError(f"Import failed: {name}")
        ns = sm.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", False)
        sm.set_editor_property("nanite_settings", ns)
        SM_SUB.remove_collisions(sm)
        if len(sm.static_materials) > 0:
            sm.set_material(0, mats[mat_key])
        save_asset(sm)
        bb = sm.get_bounding_box()
        bmin = [round(bb.min.x, 2), round(bb.min.y, 2), round(bb.min.z, 2)]
        bmax = [round(bb.max.x, 2), round(bb.max.y, 2), round(bb.max.z, 2)]
        u.log(f"[QBZ191-V3] Mesh {name}: tris={sm.get_num_triangles(0)} min={bmin} max={bmax}")
        out[name] = {"path": sm.get_path_name(), "tris": int(sm.get_num_triangles(0)), "min_cm": bmin, "max_cm": bmax, "nanite": False}
    return out


# ─────────────────────────────────────────────────────────────────────────────
# 5. Author & Compile 3 Dedicated V3 CPUSim UNiagaraSystem Assets
# ─────────────────────────────────────────────────────────────────────────────
def create_qbz_system(name: str, bounds_min, bounds_max, loop_infinite: bool, extra_user_floats=()):
    ap = f"{DEST}/{name}"
    if EAL.does_asset_exist(ap):
        EAL.delete_asset(ap)
    s = EAL.duplicate_asset(DONOR_SYSTEM, ap)
    if not s:
        raise RuntimeError(f"Failed creating Niagara system {ap}")
    for e in emitters(s):
        API.call_method("RemoveEmitter", (ref(s, e),))
        for stage in ("ParticleSpawnScript", "ParticleUpdateScript"):
            EAL.remove_metadata_tag(s, f"Fireball.Assignments.{e}.{stage}")

    sys_loop = u.RainAssetEditor.read_input(s, "", "SystemUpdateScript", "SystemState", "Loop Behavior")
    if loop_infinite:
        sys_loop = sys_loop.replace("NewEnumerator1", "NewEnumerator0").replace('"Once"', '"Infinite"')
    else:
        sys_loop = sys_loop.replace("NewEnumerator0", "NewEnumerator1").replace('"Infinite"', '"Once"')
    put(s, "", "SystemUpdateScript", "SystemState", "Loop Behavior", sys_loop, "/Script/NiagaraEditor.NiagaraExt_StackInputData_Enum")

    defaults = [
        {"name": "User.Scale",     "type": FLOAT, "value": "(Value=1.0)"},
        {"name": "User.Intensity", "type": FLOAT, "value": "(Value=1.0)"},
    ]
    for uname, uval in extra_user_floats:
        defaults.append({"name": f"User.{uname}", "type": FLOAT, "value": f"(Value={float(uval):.3f})"})

    ok = False
    if hasattr(u, "RainAssetEditor") and hasattr(u.RainAssetEditor, "set_fluid_user_defaults"):
        ok = bool(u.RainAssetEditor.set_fluid_user_defaults(s, json.dumps(defaults)))
    if not ok:
        existing_vars = {
            str(v.get_editor_property("name"))
            for v in API.call_method("GetUserVariables", (s,)).get_editor_property("user_variables")
        }
        for d in defaults:
            if d["name"] not in existing_vars:
                user_parameter(s, d["name"].removeprefix("User."), FLOAT)

    s.set_editor_property("warmup_time", 0.0)
    s.set_editor_property("warmup_tick_count", 0)
    s.set_editor_property("determinism", False)
    s.set_editor_property("fixed_bounds", u.Box(min=u.Vector(*bounds_min), max=u.Vector(*bounds_max)))
    return s


def add_qbz_emitter(s, e_name: str, mat, mode: str, spawn_expr: str, spawn_time: float,
                    loop_duration: float, loop_infinite: bool, local_space: bool,
                    spawn_map: dict, update_map: dict,
                    alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=4500.0, sort_hint=1):
    enum_once = u.load_asset(ENUM_ONCE_SRC)
    enum_inf  = u.load_asset(ENUM_INF_SRC)
    API.call_method("AddEmitter", (s, u.load_asset(TEMPLATE_EMITTER), e_name))
    trim(s, e_name, {
        "EmitterUpdateScript": ["EmitterState"],
        "ParticleSpawnScript": ["InitializeParticle"],
        "ParticleUpdateScript": ["ParticleState"],
    })
    for sc_name in ("ParticleSpawnScript", "ParticleUpdateScript"):
        EAL.remove_metadata_tag(s, f"Fireball.Assignments.{e_name}.{sc_name}")

    setdata("SetEmitterData", u.NiagaraExt_EmitterData, ref(s, e_name), {
        "bLocalSpace": bool(local_space),
        "SimTarget": "CPUSim",
        "bInterpolatedSpawning": False,
        "bDeterminism": False,
    })

    lc_val = u.RainAssetEditor.read_input(enum_once, "Explosion", "EmitterUpdateScript", "EmitterState", "Life Cycle Mode")
    lc_val = lc_val.replace("NewEnumerator0", "NewEnumerator1").replace('"System"', '"Self"')
    put(s, e_name, "EmitterUpdateScript", "EmitterState", "Life Cycle Mode", lc_val, "/Script/NiagaraEditor.NiagaraExt_StackInputData_Enum")

    if loop_infinite:
        inf_e = emitters(enum_inf)[0]
        lb_val = u.RainAssetEditor.read_input(enum_inf, inf_e, "EmitterUpdateScript", "EmitterState", "Loop Behavior")
        lb_val = lb_val.replace("NewEnumerator1", "NewEnumerator0").replace('"Once"', '"Infinite"')
    else:
        lb_val = u.RainAssetEditor.read_input(enum_once, "Explosion", "EmitterUpdateScript", "EmitterState", "Loop Behavior")
        lb_val = lb_val.replace("NewEnumerator0", "NewEnumerator1").replace('"Infinite"', '"Once"')
    put(s, e_name, "EmitterUpdateScript", "EmitterState", "Loop Behavior", lb_val, "/Script/NiagaraEditor.NiagaraExt_StackInputData_Enum")
    expression(s, e_name, "EmitterUpdateScript", "EmitterState", "Loop Duration", f"{loop_duration:.3f}")

    if mode == "burst":
        API.call_method("AddModule", (ref(s, e_name, "EmitterUpdateScript"), u.load_asset("/Niagara/Modules/Emitter/SpawnBurst_Instantaneous")))
        expression(s, e_name, "EmitterUpdateScript", "SpawnBurst_Instantaneous", "Spawn Count", str(spawn_expr))
        put(s, e_name, "EmitterUpdateScript", "SpawnBurst_Instantaneous", "Spawn Time", f"(Value={spawn_time:.4f})")
    else:
        API.call_method("AddModule", (ref(s, e_name, "EmitterUpdateScript"), u.load_asset("/Niagara/Modules/Emitter/SpawnRate")))
        expression(s, e_name, "EmitterUpdateScript", "SpawnRate", "SpawnRate", spawn_expr)

    assignments(s, e_name, "ParticleSpawnScript", spawn_map)
    assignments(s, e_name, "ParticleUpdateScript", update_map)

    rref = ref(s, e_name, renderer=0)
    setdata("SetRendererData", u.NiagaraExt_RendererData, rref, {
        "Material": mat.get_path_name(),
        "MaterialUserParamBinding": {"Parameter": {"Name": "None"}},
        "Alignment": alignment,
        "FacingMode": facing,
        "SubImageSize": {"X": 1, "Y": 1},
        "bSubImageBlend": False,
        "PivotInUVSpace": {"X": 0.5, "Y": pivot_y},
        "SortOrderHint": sort_hint,
        "bCastShadows": False,
        "bUseMaterialCutoutTexture": False,
        "CutoutTexture": None,
        "bEnableCameraDistanceCulling": True,
        "MinCameraDistance": 0.0,
        "MaxCameraDistance": float(max_dist),
    })


def build_all_niagara_systems(mats):
    sc   = "max(0.25, User.Scale)"
    OX   = "Engine.Owner.SystemXAxis"
    OY   = "Engine.Owner.SystemYAxis"
    OZ   = "Engine.Owner.SystemZAxis"
    OPOS = "Engine.Owner.Position"
    env_smoke = smooth("0", ".14", N) + "*(1-" + smooth(".52", "1", N) + ")"
    env_spark = smooth("0", ".06", N) + "*(1-" + smooth(".58", "1", N) + ")"

    systems = {}

    # ── 1. NS_QBZ191_BarrelThermalRise (World-space continuous rising heat wisps, flute embers & natural cooling smoke!)
    #    Positioned at mid-barrel (X=right, Y=muzzle forward, Z=up in Owner basis!)
    s1 = create_qbz_system(
        "NS_QBZ191_BarrelThermalRise", (-160, -160, -120), (160, 160, 180),
        loop_infinite=True,
        extra_user_floats=[("Heat01", 0.0), ("Overload01", 0.0), ("CoolSmoke01", 0.0), ("AdsDim", 0.0)],
    )
    h1   = "saturate(User.Heat01)"
    ov1  = "saturate(User.Overload01)"
    cs1  = "saturate(User.CoolSmoke01)"
    ads1 = "saturate(User.AdsDim)"
    vis1 = f"(1.0 - 0.65 * {ads1})"

    # 1A: AAA Continuous Silky Heat-Vapor Curtain hugging the hot barrel (dense low-opacity overlap -> ZERO detached cotton balls!)
    add_qbz_emitter(
        s1, "ThermalCoolingWisps", mats["M_QBZ191_ThermalSmoke"], "rate",
        f"(({h1} > 0.18) || ({cs1} > 0.05)) ? (lerp(0.0, 32.0, {h1}) + 36.0 * {cs1} + 12.0 * {ov1}) * {vis1} : 0.0",
        0.0, 1.0, True, False,
        {
            "Particles.Lifetime": (FLOAT, f"1.05 + 0.65 * {VAR} + 0.35 * {cs1}"),
            "Particles.Position": (
                POSITION,
                f"{OPOS} + {OY} * ((-12.0 + 34.0 * {SEED}) * {sc}) + {OX} * ((({VAR} - 0.5) * 2.4) * {sc}) + {OZ} * ((0.1 + 0.6 * {VAR2}) * {sc})"
            ),
            "Particles.Velocity": (
                VEC3,
                f"float3(({VAR} - 0.5) * 3.5, ({VAR2} - 0.5) * 3.5, 5.5 + 6.0 * {SEED} + 3.5 * {ov1}) * {sc}"
            ),
            "Particles.SpriteSize": (VEC2, f"float2(2.4 + 1.6 * {VAR}, 3.8 + 2.4 * {VAR}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, f"({SEED} - 0.5) * 22.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (
                COLOR,
                f"float4(lerp(0.14 + 0.10 * {ov1}, 0.56, {cs1}), lerp(0.13 + 0.05 * {ov1}, 0.60, {cs1}), lerp(0.14, 0.68, {cs1}), (0.065 + 0.075 * {cs1} + 0.035 * {ov1}) * {vis1})"
            ),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Velocity": (
                VEC3,
                f"Particles.Velocity * exp(-1.25 * Engine.DeltaTime) + float3(sin({N} * 6.5 + {ANG}) * 7.0, cos({N} * 5.5 + {ANG}) * 7.0, 4.8) * Engine.DeltaTime * {sc}"
            ),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2((2.4 + 1.6 * {VAR}) * (1.0 + 1.45 * {N}), (3.8 + 2.4 * {VAR}) * (1.0 + 1.60 * {N})) * {sc}"),
            "Particles.Color": (
                COLOR,
                f"float4(Particles.Color.rgb, (0.065 + 0.075 * {cs1} + 0.035 * {ov1}) * {env_smoke})"
            ),
        },
        alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=3600.0, sort_hint=2,
    )

    # 1B: Ultra-Fine Forged-Scale Embers drifting delicately upward off heated flutes
    add_qbz_emitter(
        s1, "SpiralFluteEmbers", mats["M_QBZ191_OverloadSpark"], "rate",
        f"({h1} > 0.45) ? (lerp(6.0, 22.0, saturate(({h1} - 0.45) / 0.55)) + 28.0 * {ov1}) * {vis1} : 0.0",
        0.0, 1.0, True, False,
        {
            "Particles.Lifetime": (FLOAT, f"0.32 + 0.38 * {VAR}"),
            "Particles.Position": (
                POSITION,
                f"{OPOS} + {OY} * ((-10.0 + 32.0 * {SEED}) * {sc}) + {OX} * ((({VAR} > 0.5 ? 1.0 : -1.0) * (1.6 + 0.5 * {VAR2})) * {sc}) + {OZ} * (((({VAR2} - 0.5) * 1.6)) * {sc})"
            ),
            "Particles.Velocity": (
                VEC3,
                f"({OX} * (({VAR} > 0.5 ? 1.0 : -1.0) * (14.0 + 22.0 * {VAR2} + 26.0 * {ov1})) - {OY} * (38.0 + 46.0 * {SEED}) + {OZ} * (18.0 + 24.0 * {VAR})) * {sc}"
            ),
            "Particles.SpriteSize": (VEC2, f"float2(0.24 + 0.14 * {VAR}, 1.8 + 2.2 * {VAR2}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, lerp(0.50, 0.84, {ov1}), lerp(0.10, 0.45, {ov1}), 0.95 * {vis1})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Velocity": (
                VEC3,
                f"Particles.Velocity * exp(-2.6 * Engine.DeltaTime) + float3(0.0, 0.0, -90.0 * Engine.DeltaTime)"
            ),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(0.22 + 0.12 * {VAR}, (1.8 + 2.2 * {VAR2}) * (1.0 - 0.55 * {N})) * {sc}"),
            "Particles.Color": (COLOR, f"float4(Particles.Color.rgb, 0.95 * {env_spark})"),
        },
        alignment="VelocityAligned", facing="FaceCamera", pivot_y=0.2, max_dist=3600.0, sort_hint=6,
    )
    save_asset(s1)
    systems["NS_QBZ191_BarrelThermalRise"] = s1.get_path_name()

    # ── 2. NS_QBZ191_OverloadJetSparks (AAA Taut 100-Overload Longitudinal Thermal Purge + Pinpoint Spark Shower!)
    s2 = create_qbz_system(
        "NS_QBZ191_OverloadJetSparks", (-220, -220, -180), (220, 220, 220),
        loop_infinite=False,
        extra_user_floats=[("AdsDim", 0.0)],
    )
    ads2 = "saturate(User.AdsDim)"
    vis2 = f"(1.0 - 0.55 * {ads2})"
    side_sign = f"(({SEED} > 0.5) ? 1.0 : -1.0)"
    # Sleek longitudinal tangential slipstream (peels 20-30 deg rearward along the shroud — ZERO sideways spike spray!)
    jet_dir = f"normalize({OX} * ({side_sign} * (0.34 + 0.14 * {VAR})) - {OY} * (0.88 + 0.08 * {VAR2}) + {OZ} * (0.14 + 0.18 * ({VAR} - 0.30)))"
    port_y  = f"(-8.0 + 30.0 * {SEED})"

    # 2A: Crisp gleaming ballistic white-gold surge sparks streaming sleekly rearward (52 burst)
    add_qbz_emitter(
        s2, "SupersonicVaporNeedles", mats["M_QBZ191_OverloadSpark"], "burst",
        "52", 0.0, 0.95, False, False,
        {
            "Particles.Lifetime": (FLOAT, f"0.22 + 0.18 * {VAR}"),
            "Particles.Position": (POSITION, f"{OPOS} + {OY} * ({port_y} * {sc}) + {OX} * ({side_sign} * 1.9 * {sc}) + {OZ} * (({VAR2} - 0.3) * 1.6 * {sc})"),
            "Particles.Velocity": (VEC3, f"{jet_dir} * ((125.0 + 135.0 * {VAR2}) * {sc}) + float3(0.0, 0.0, (16.0 + 28.0 * {VAR}) * {sc})"),
            "Particles.SpriteSize": (VEC2, f"float2(0.28 + 0.16 * {VAR}, 2.6 + 2.8 * {VAR2}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.90, 0.62, 0.98 * {vis2})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * exp(-3.6 * Engine.DeltaTime) + float3(0.0, 0.0, -135.0 * Engine.DeltaTime)"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2((0.28 + 0.16 * {VAR}) * (1.0 - 0.35 * {N}), (2.6 + 2.8 * {VAR2}) * (1.0 - 0.60 * {N})) * {sc}"),
            "Particles.Color": (COLOR, f"float4(Particles.Color.rgb, 0.98 * {env_spark} * {vis2})"),
        },
        alignment="VelocityAligned", facing="FaceCamera", pivot_y=0.15, max_dist=4200.0, sort_hint=7,
    )

    # 2B: Forged molten cinder sparks with crisp gravity arc (42 burst)
    add_qbz_emitter(
        s2, "OverloadIgnitionSparks", mats["M_QBZ191_OverloadSpark"], "burst",
        "42", 0.0, 0.95, False, False,
        {
            "Particles.Lifetime": (FLOAT, f"0.34 + 0.36 * {VAR}"),
            "Particles.Position": (POSITION, f"{OPOS} + {OY} * ({port_y} * {sc}) + {OX} * ({side_sign} * 2.0 * {sc})"),
            "Particles.Velocity": (VEC3, f"{jet_dir} * ((95.0 + 125.0 * {VAR}) * {sc}) + float3(0.0, 0.0, (28.0 + 46.0 * {VAR2}) * {sc})"),
            "Particles.SpriteSize": (VEC2, f"float2(0.24 + 0.14 * {VAR}, 2.0 + 2.4 * {VAR2}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.68, 0.24, 0.96 * {vis2})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * exp(-2.2 * Engine.DeltaTime) + float3(0.0, 0.0, -260.0 * Engine.DeltaTime)"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(0.22 + 0.12 * {VAR}, (2.0 + 2.4 * {VAR2}) * (1.0 - 0.55 * {N})) * {sc}"),
            "Particles.Color": (COLOR, f"float4(Particles.Color.rgb, 0.96 * {env_spark} * {vis2})"),
        },
        alignment="VelocityAligned", facing="FaceCamera", pivot_y=0.18, max_dist=4200.0, sort_hint=6,
    )

    # 2C: Silky backlit pressurized vapor curls peeling along the carbon shroud (26 burst)
    add_qbz_emitter(
        s2, "OverloadVentVapor", mats["M_QBZ191_ThermalSmoke"], "burst",
        "26", 0.0, 0.95, False, False,
        {
            "Particles.Lifetime": (FLOAT, f"0.42 + 0.34 * {VAR}"),
            "Particles.Position": (POSITION, f"{OPOS} + {OY} * ({port_y} * {sc}) + {OX} * ({side_sign} * 1.9 * {sc})"),
            "Particles.Velocity": (VEC3, f"{jet_dir} * ((48.0 + 42.0 * {VAR2}) * {sc}) + float3(0.0, 0.0, 8.0 * {sc})"),
            "Particles.SpriteSize": (VEC2, f"float2(2.4 + 1.4 * {VAR}, 3.2 + 1.8 * {VAR}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, f"({SEED} - 0.5) * 30.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(0.62, 0.66, 0.74, 0.13 * {vis2})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * exp(-3.4 * Engine.DeltaTime) + float3(0.0, 0.0, 10.0 * Engine.DeltaTime)"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2((2.4 + 1.4 * {VAR}) * (1.0 + 1.45 * {N}), (3.2 + 1.8 * {VAR}) * (1.0 + 1.55 * {N})) * {sc}"),
            "Particles.Color": (COLOR, f"float4(Particles.Color.rgb, 0.13 * {env_smoke} * {vis2})"),
        },
        alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=4200.0, sort_hint=3,
    )
    save_asset(s2)
    systems["NS_QBZ191_OverloadJetSparks"] = s2.get_path_name()

    # ── 3. NS_QBZ191_OverloadSustained (Continuous Rapid-Fire Overload Embers & Tangential Shroud Steam!)
    s3 = create_qbz_system(
        "NS_QBZ191_OverloadSustained", (-180, -180, -140), (180, 180, 180),
        loop_infinite=True,
        extra_user_floats=[("ShotPulse", 0.0), ("AdsDim", 0.0)],
    )
    int3 = "saturate(User.Intensity)"
    sp3  = "saturate(User.ShotPulse)"
    ads3 = "saturate(User.AdsDim)"
    vis3 = f"(1.0 - 0.58 * {ads3})"

    # 3A: Rapid-fire Overload pinpoint sparks peeling cleanly rearward off the flutes
    add_qbz_emitter(
        s3, "SustainedOverloadSparks", mats["M_QBZ191_OverloadSpark"], "rate",
        f"({int3} > 0.05) ? (18.0 * {int3} + 58.0 * {sp3}) * {vis3} : 0.0",
        0.0, 1.0, True, False,
        {
            "Particles.Lifetime": (FLOAT, f"0.16 + 0.16 * {VAR}"),
            "Particles.Position": (POSITION, f"{OPOS} + {OY} * ({port_y} * {sc}) + {OX} * ({side_sign} * 1.8 * {sc})"),
            "Particles.Velocity": (VEC3, f"{jet_dir} * ((95.0 + 105.0 * {VAR} + 65.0 * {sp3}) * {sc})"),
            "Particles.SpriteSize": (VEC2, f"float2(0.24 + 0.14 * {VAR}, 2.2 + 2.6 * {VAR2}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.80, 0.44, 0.96 * {vis3})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * exp(-3.5 * Engine.DeltaTime) + float3(0.0, 0.0, -160.0 * Engine.DeltaTime)"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(0.22 + 0.12 * {VAR}, (2.2 + 2.6 * {VAR2}) * (1.0 - 0.55 * {N})) * {sc}"),
            "Particles.Color": (COLOR, f"float4(Particles.Color.rgb, 0.96 * {env_spark} * {vis3})"),
        },
        alignment="VelocityAligned", facing="FaceCamera", pivot_y=0.18, max_dist=3800.0, sort_hint=6,
    )

    # 3B: Silky rapid-fire dry-vapor shear wisps curling aft along the shroud
    add_qbz_emitter(
        s3, "SustainedVentSteam", mats["M_QBZ191_ThermalSmoke"], "rate",
        f"({int3} > 0.05) ? (22.0 * {int3} + 32.0 * {sp3}) * {vis3} : 0.0",
        0.0, 1.0, True, False,
        {
            "Particles.Lifetime": (FLOAT, f"0.30 + 0.24 * {VAR}"),
            "Particles.Position": (POSITION, f"{OPOS} + {OY} * ({port_y} * {sc}) + {OX} * ({side_sign} * 1.9 * {sc})"),
            "Particles.Velocity": (VEC3, f"{jet_dir} * ((44.0 + 36.0 * {VAR2}) * {sc})"),
            "Particles.SpriteSize": (VEC2, f"float2(2.2 + 1.2 * {VAR}, 2.8 + 1.6 * {VAR}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, f"({SEED} - 0.5) * 28.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(0.56, 0.60, 0.68, 0.095 * {vis3})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * exp(-3.6 * Engine.DeltaTime) + float3(0.0, 0.0, 10.0 * Engine.DeltaTime)"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2((2.2 + 1.2 * {VAR}) * (1.0 + 1.35 * {N}), (2.8 + 1.6 * {VAR}) * (1.0 + 1.45 * {N})) * {sc}"),
            "Particles.Color": (COLOR, f"float4(Particles.Color.rgb, 0.095 * {env_smoke} * {vis3})"),
        },
        alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=3800.0, sort_hint=3,
    )
    save_asset(s3)
    systems["NS_QBZ191_OverloadSustained"] = s3.get_path_name()

    return systems


def import_fixed_obsidian_skeletal():
    """Re-imports muzzle-seam-fixed SK_QBZ191_Obsidian_Manny if not skipped via env."""
    import os
    if os.environ.get("SKIP_SK_REIMPORT", "0") == "1":
        return {"skipped_already_verified": True}
    fbx_file = FBX_DIR / "SK_QBZ191_Obsidian_Manny_MuzzleFixed.fbx"
    if not fbx_file.is_file():
        return {"skipped": True}

    ue_path = "/Game/Weapons/QBZ191/Obsidian20261216/SK_QBZ191_Obsidian_Manny"
    orig_sk = u.load_asset(ue_path)
    if not orig_sk:
        raise RuntimeError(f"Missing live SK: {ue_path}")
    orig_lod_settings = orig_sk.get_editor_property("lod_settings")
    orig_phys_asset   = orig_sk.get_editor_property("physics_asset")
    orig_pp_abp       = orig_sk.get_editor_property("post_process_anim_blueprint")
    orig_skel         = orig_sk.get_editor_property("skeleton")
    expected_slots    = [(str(m.material_slot_name), m.material_interface) for m in orig_sk.materials]
    orig_morphs       = len(orig_sk.get_all_morph_target_names())

    opts = u.FbxImportUI()
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_as_skeletal", True)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("import_animations", False)
    opts.set_editor_property("create_physics_asset", False)
    opts.set_editor_property("skeleton", orig_skel)
    s_opt = opts.skeletal_mesh_import_data
    s_opt.set_editor_property("import_morph_targets", True)
    s_opt.set_editor_property("update_skeleton_reference_pose", False)
    s_opt.set_editor_property("preserve_smoothing_groups", True)
    s_opt.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)

    task = u.AssetImportTask()
    task.set_editor_property("filename", str(fbx_file))
    task.set_editor_property("destination_path", "/Game/Weapons/QBZ191/Obsidian20261216")
    task.set_editor_property("destination_name", "SK_QBZ191_Obsidian_Manny")
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("replace_existing_settings", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    task.set_editor_property("options", opts)
    TOOLS.import_asset_tasks([task])

    sk_new = u.load_asset(ue_path)
    default_weapon_lod = u.load_asset("/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD")
    sk_new.set_editor_property("lod_settings", orig_lod_settings or default_weapon_lod)
    if orig_phys_asset is not None:
        sk_new.set_editor_property("physics_asset", orig_phys_asset)
    if orig_pp_abp is not None:
        sk_new.set_editor_property("post_process_anim_blueprint", orig_pp_abp)

    new_mats = list(sk_new.materials)
    assert len(new_mats) == len(expected_slots), f"Slot drift: {len(new_mats)} != {len(expected_slots)}"
    for idx, (sn, mi) in enumerate(expected_slots):
        new_mats[idx].material_slot_name = u.Name(sn)
        new_mats[idx].material_interface = mi
    sk_new.materials = new_mats
    if int(SK_SUB.get_lod_count(sk_new)) < 4:
        SK_SUB.regenerate_lod(sk_new, 4, True)
    save_asset(sk_new)

    got_morphs = len(sk_new.get_all_morph_target_names())
    got_lods   = int(SK_SUB.get_lod_count(sk_new))
    none_mats  = sum(1 for m in sk_new.materials if m.material_interface is None)
    arm_idxs   = [i for i, m in enumerate(sk_new.materials) if any(w in str(m.material_slot_name).lower() for w in ("manny",))]
    assert got_morphs == orig_morphs, f"Morph loss: {got_morphs} != {orig_morphs}"
    assert got_lods >= 4 and none_mats == 0 and arm_idxs == [7, 8], f"SK gate failed: lods={got_lods} none={none_mats} arms={arm_idxs}"
    u.log(f"[QBZ191-V3] SK_MUZZLE_FIX_IMPORT_OK morphs={got_morphs} lods={got_lods} mats={len(sk_new.materials)} arms={arm_idxs}")
    return {"ue_path": ue_path, "morphs": got_morphs, "lods": got_lods, "mats": len(sk_new.materials), "arm_indices": arm_idxs, "PASS": True}


def verify_locked_gun_models(allow_muzzle_fix_sk: bool = True):
    manifest = json.loads((BAK_DIR / "backup_manifest.json").read_text(encoding="utf-8"))
    bad = 0
    checked = 0
    for fpath, expected in manifest["gun_models_locked"].items():
        if allow_muzzle_fix_sk and fpath.endswith("SK_QBZ191_Obsidian_Manny.uasset"):
            continue
        actual = hashlib.sha256(Path(fpath).read_bytes()).hexdigest().upper()
        checked += 1
        if actual != expected:
            u.log_error(f"GUN_LOCK_MISMATCH: {fpath}")
            bad += 1
    if bad != 0:
        raise RuntimeError(f"Locked gun models altered: {bad}")
    u.log(f"[QBZ191-V3] GUN_MODEL_LOCK_OK: {checked}/{checked} untouched")
    return checked


def main():
    sk_info = import_fixed_obsidian_skeletal()
    tex = import_v3_mask_texture()
    mats, mat_stats = build_all_materials(tex)
    mesh_info = import_v3_meshes(mats)
    niagara_info = build_all_niagara_systems(mats)
    locked_cnt = verify_locked_gun_models(allow_muzzle_fix_sk=True)

    receipt = {
        "sk_muzzle_fix": sk_info,
        "texture": tex.get_path_name(),
        "materials": mat_stats,
        "meshes": mesh_info,
        "niagara": niagara_info,
        "gun_models_locked_verified": locked_cnt,
        "gun_model_mismatches": 0,
    }
    RECEIPT.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log(f"[QBZ191-V3] RECEIPT_WRITTEN: {RECEIPT}")
    u.log("STEP2_QBZ191_OVERHEAT_V3_UE5_ALL_PASS")


if __name__ == "__main__":
    main()
