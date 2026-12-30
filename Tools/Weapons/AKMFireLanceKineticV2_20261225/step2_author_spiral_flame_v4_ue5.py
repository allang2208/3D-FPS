r"""AKM FireLance Realistic Spiral Flame V4 — Phase 2 (UE 5.8 Headless -NullRHI):
  Strictly VFX-only (ZERO edits to any AKM gun/rotor/weapon models!).

  V4 Realistic Delicate & Long-Afterglow Upgrade:
    1. Re-imports high-frequency 1024x1024 4-channel turbulent flame/pressure mask (BC7, NeverStream=False)
    2. Imports 4 V4 Non-Nanite zero-collision turbulent flame StaticMeshes (VertexColorImportOption.REPLACE)
    3. Authors & compiles 10 zero-error SM6 + HWRT-safe + TSR + EyeAdaptationInverse materials:
         - Physical cool-down dissolution (axial retraction + turbulent noise erosion + white->gold->orange->crimson cooling)
         - Restrained authentic oxy-fuel pale-white/blue-white core strictly in s < 0.14 at Tier 4 / Surge
         - Realistic torn dark charcoal soot (M_AKM_FireLance_CarbonSmoke — zero soft brown balls!)
         - Subtle optically-refractive heat compression wave (M_AKM_FireLance_ShockRing — zero bright gamey hoops!)
         - Realistic 0.96 s 4 m thermite breakthrough dissolution (zero straight neon light-rod!)
         - Dual-regime sparks & flickering cherry-red slow-cooling drifting embers (M_AKM_FireLance_SparkStreak)
    4. Authors & compiles 5 long-afterglow UNiagaraSystem assets (<= 120 live budget):
         - World-space embers & smoke NEVER multiplied by live User.Intensity in Update -> finish full 1.5-3.2 s cool-down!
         - NS_AKM_FireLance_LanceTip      (5 emitters: HelicalOrbit + FastSparks + NEW 1.2-2.2s LingeringEmbers + MicroWisps + 1.2-2.1s DarkVentSmoke)
         - NS_AKM_FireLance_ChargeWake    (One-shot 3.15s: 1 optical pulse + 0.55s ribbons + 0.8s sparks + NEW 1.5-2.5s corridor embers + 1.7-2.8s dark smoke)
         - NS_AKM_FireLance_Afterburner   (Infinite: longer exhaust sparks + 1.4-2.3s dark charcoal plume + subtle heat ripples + 0.9-1.6s hoof embers)
         - NS_AKM_FireLance_RamImpact     (One-shot 2.50s: flash + 1 subtle pulse + 56 steel sparks + NEW 20 lingering embers + 14 torn soot clouds)
         - NS_AKM_FireLance_Breakthrough  (One-shot 3.30s: flash + 1 subtle refractive wave + 62 slag cone + 20 1.8-2.9s dark smoke + 24 1.9-3.2s drifting embers)

Run:
  "E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" ^
    "D:/FPS3D/FPSGAME/FPSGAME.uproject" -run=pythonscript ^
    -script="D:/FPS3D/FPSGAME/Tools/Weapons/AKMFireLanceKineticV2_20261225/step2_author_spiral_flame_v4_ue5.py" ^
    -unattended -nop4 -NullRHI
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
sys.path.insert(0, str(ROOT / "Tools/Skills"))

from build_fireball_assets import API, LIB, TOOLS, ref, emitters, setdata, put, assignments
from build_fireball_flames import trim, FLOAT, VEC2, VEC3, POSITION, COLOR
from build_fireball_flight import user_parameter, expression
from build_fireball_slow_burn import smooth

DEST = "/Game/Weapons/AKMIronSturgeon/KineticV2"
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMFireLanceKineticV2_20261225\SpiralFlameV4_20261227")
FBX_DIR  = PROD_DIR / "FBX"
TEX_DIR  = PROD_DIR / "Textures"
RECEIPT_PATH = PROD_DIR / "step2_ue5_spiral_flame_v4_receipt.json"

TEX_NOISE_01 = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Noise_01"
TEX_NOISE_04 = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Noise_04"
TEX_NOISE_07 = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Noise_07"
TEX_SMOKE_01 = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Smoke_01"

TEMPLATE_EMITTER = "/Game/Vefects/Free_Fire/Shared/Particles/NE_FireFlame"
DONOR_SYSTEM     = "/Game/NiagaraExamples/FX_Explosions/NS_Explosion_Small"
ENUM_ONCE_SRC    = "/Game/NiagaraExamples/FX_Explosions/NS_Explosion_Small"
ENUM_INF_SRC     = "/Game/NiagaraExamples/FX_Misc/NS_Fire"
TORCH_SOURCE     = "/Game/Props/RomanColumn20260915/NS_TorchFlame"

EAL    = u.EditorAssetLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

SEED = "frac(sin(float(Particles.UniqueID)*12.9898+1.234)*43758.5453)"
VAR  = "frac(sin(float(Particles.UniqueID)*78.2330+5.678)*28461.7131)"
VAR2 = "frac(sin(float(Particles.UniqueID)*39.3467+9.012)*61923.3847)"
ANG  = "(frac(sin(float(Particles.UniqueID)*93.9891+2.718)*19427.193)*6.2831853)"
AGE  = "Particles.Age"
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
    u.log("[FL-SPIRAL-V4] Saved: " + asset.get_path_name())
    if isinstance(asset, u.NiagaraSystem):
        u.SystemLibrary.collect_garbage()
    return asset


def import_spiral_mask_texture():
    png_path = TEX_DIR / "T_AKM_FireLance_MachMask.png"
    if not png_path.is_file():
        raise RuntimeError(f"Missing Phase 1 V4 texture: {png_path}")
    EAL.make_directory(DEST)
    task = u.AssetImportTask()
    task.set_editor_property("filename", str(png_path))
    task.set_editor_property("destination_path", DEST)
    task.set_editor_property("destination_name", "T_AKM_FireLance_MachMask")
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    TOOLS.import_asset_tasks([task])

    tex = u.load_asset(f"{DEST}/T_AKM_FireLance_MachMask")
    if not tex:
        raise RuntimeError("Failed importing T_AKM_FireLance_MachMask")
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
    tex.set_editor_property("never_stream", False)
    tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
    tex.set_editor_property("address_x", u.TextureAddress.TA_WRAP)
    tex.set_editor_property("address_y", u.TextureAddress.TA_WRAP)
    save_asset(tex)
    return tex


# ─────────────────────────────────────────────────────────────────────────────
# Material Graph Helpers (SM6 + HWRT Zero-Error + TSR + EyeAdapt + WPO)
# ─────────────────────────────────────────────────────────────────────────────
def create_or_reset_mat(name: str, blend_mode, trans_pass, two_sided=True, for_niagara=False):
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
    mat.set_editor_property("two_sided", two_sided)
    mat.set_editor_property("disable_depth_test", False)
    mat.set_editor_property("output_translucent_velocity", False)
    mat.set_editor_property("enable_responsive_aa", True)
    if for_niagara:
        LIB.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_NIAGARA_SPRITES, True)
    else:
        LIB.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_STATIC_LIGHTING, True)
    return mat


def make_node(mat, cls, x, y, **props):
    n = LIB.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


def wire(src, ch, dst, pin, label="mat"):
    if not LIB.connect_material_expressions(src, ch, dst, pin):
        raise RuntimeError(f"{label}: failed wiring {ch} -> {pin}")


def add_tsr_responsive(mat):
    tr_out = make_node(mat, u.MaterialExpressionTemporalResponsivenessOutput, 560, 340)
    tr_val = make_node(mat, u.MaterialExpressionConstant, 360, 340, r=1.0)
    wire(tr_val, "", tr_out, "", "TSR")


def add_eye_adapt_inv(mat, x=-1260, y=560):
    inv = make_node(mat, u.MaterialExpressionEyeAdaptationInverse, x, y)
    wht = make_node(mat, u.MaterialExpressionConstant3Vector, x - 240, y, constant=u.LinearColor(1.0, 1.0, 1.0, 1.0))
    wire(wht, "", inv, "LightValueInput", "EyeAdapt")
    return inv


def sample_native_scrolled(
    mat, tex, param_name, uv_node, sx, sy, px, py, sampler_type, x, y,
    warp_rg=None, warp_amp=0.0, phase_scalar=None, phase_v_mult=0.0,
):
    sc = make_node(mat, u.MaterialExpressionConstant2Vector, x - 560, y + 60, r=float(sx), g=float(sy))
    mul = make_node(mat, u.MaterialExpressionMultiply, x - 420, y)
    wire(uv_node, "", mul, "A", param_name)
    wire(sc, "", mul, "B", param_name)

    pan = make_node(mat, u.MaterialExpressionPanner, x - 280, y, speed_x=float(px), speed_y=float(py))
    wire(mul, "", pan, "Coordinate", param_name)
    coord_out = pan

    if phase_scalar is not None and abs(phase_v_mult) > 1e-6:
        pm = make_node(mat, u.MaterialExpressionConstant, x - 360, y + 125, r=float(phase_v_mult))
        p_mul = make_node(mat, u.MaterialExpressionMultiply, x - 240, y + 115)
        wire(phase_scalar, "", p_mul, "A", param_name)
        wire(pm, "", p_mul, "B", param_name)
        zero_x = make_node(mat, u.MaterialExpressionConstant, x - 240, y + 170, r=0.0)
        app = make_node(mat, u.MaterialExpressionAppendVector, x - 140, y + 125)
        wire(zero_x, "", app, "A", param_name)
        wire(p_mul, "", app, "B", param_name)
        p_add = make_node(mat, u.MaterialExpressionAdd, x - 120, y)
        wire(coord_out, "", p_add, "A", param_name)
        wire(app, "", p_add, "B", param_name)
        coord_out = p_add

    if warp_rg is not None and warp_amp > 0.0:
        w_amp = make_node(mat, u.MaterialExpressionConstant, x - 180, y + 80, r=float(warp_amp))
        w_mul = make_node(mat, u.MaterialExpressionMultiply, x - 70, y + 70)
        wire(warp_rg, "", w_mul, "A", param_name)
        wire(w_amp, "", w_mul, "B", param_name)
        w_add = make_node(mat, u.MaterialExpressionAdd, x + 15, y)
        wire(coord_out, "", w_add, "A", param_name)
        wire(w_mul, "", w_add, "B", param_name)
        coord_out = w_add

    ts = make_node(
        mat, u.MaterialExpressionTextureSampleParameter2D, x + 120, y,
        parameter_name=param_name, texture=tex, sampler_type=sampler_type,
    )
    wire(coord_out, "", ts, "UVs", param_name)
    return ts


def build_static_mesh_mat(
    name: str, blend_mode, trans_pass, hlsl_code: str, scalar_params, tex_specs,
    depth_fade_cm: float = 12.0, use_refraction: bool = False, refract_amp: float = 0.022,
    wpo_hlsl: str | None = None,
):
    mat = create_or_reset_mat(name, blend_mode, trans_pass, two_sided=True, for_niagara=False)
    if use_refraction:
        rm = getattr(u, "RefractionMode", None)
        if rm and hasattr(rm, "RM_INDEX_OF_REFRACTION"):
            mat.set_editor_property("refraction_method", rm.RM_INDEX_OF_REFRACTION)

    uv    = make_node(mat, u.MaterialExpressionTextureCoordinate, -1720, -140, coordinate_index=0)
    vc    = make_node(mat, u.MaterialExpressionVertexColor, -1720, -20)
    vc4   = make_node(mat, u.MaterialExpressionAppendVector, -1520, -20)
    wire(vc, "", vc4, "A", name + "_VC_RGB")
    wire(vc, "A", vc4, "B", name + "_VC_A")
    clock = make_node(mat, u.MaterialExpressionTime, -1720, 100)
    fres  = make_node(mat, u.MaterialExpressionFresnel, -1720, 210)
    inv_e = add_eye_adapt_inv(mat, -1260, 520)

    binds = [
        ("ArtUV", uv, ""),
        ("VC", vc4, ""),
        ("ClockSeconds", clock, ""),
        ("RimLight", fres, ""),
        ("InvExposure", inv_e, ""),
    ]
    scalar_nodes = {}
    for idx, (in_name, param_name, default_val) in enumerate(scalar_params):
        sp = make_node(
            mat, u.MaterialExpressionScalarParameter, -1320, -560 + idx * 92,
            parameter_name=param_name, default_value=float(default_val),
        )
        scalar_nodes[in_name] = sp
        binds.append((in_name, sp, ""))

    sampled = {}
    for idx, spec in enumerate(tex_specs):
        in_name, tex, sx, sy, px, py, stype, warp_from, warp_amp, phase_key, phase_mult = spec
        warp_rg = None
        if warp_from:
            prev_ts = sampled[warp_from]
            cm = make_node(mat, u.MaterialExpressionComponentMask, -1240, 220 + idx * 145, r=True, g=True, b=False, a=False)
            wire(prev_ts, "RGBA", cm, str(LIB.get_material_expression_input_names(cm)[0]), name)
            half = make_node(mat, u.MaterialExpressionConstant, -1240, 280 + idx * 145, r=0.5)
            sub = make_node(mat, u.MaterialExpressionSubtract, -1100, 220 + idx * 145)
            wire(cm, "", sub, "A", name)
            wire(half, "", sub, "B", name)
            warp_rg = sub
        phase_node = scalar_nodes.get(phase_key) if phase_key else None
        ts = sample_native_scrolled(
            mat, tex, in_name, uv, sx, sy, px, py, stype,
            -760, -340 + idx * 165, warp_rg=warp_rg, warp_amp=warp_amp,
            phase_scalar=phase_node, phase_v_mult=phase_mult,
        )
        sampled[in_name] = ts
        binds.append((in_name, ts, "RGBA"))

    pins = []
    for k, _, _ in binds:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", k)
        pins.append(ci)
    cust = make_node(
        mat, u.MaterialExpressionCustom, -180, -40,
        description=f"AKM FireLance Spiral V4 | {name}",
        code=hlsl_code.strip(),
        inputs=pins,
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT4,
    )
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

    if blend_mode == u.BlendMode.BLEND_ADDITIVE:
        mul_em = make_node(mat, u.MaterialExpressionMultiply, 440, -60)
        wire(rgb, "", mul_em, "A", name)
        wire(fade_out, "", mul_em, "B", name)
        LIB.connect_material_property(mul_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
        one = make_node(mat, u.MaterialExpressionConstant, 440, 80, r=1.0)
        LIB.connect_material_property(one, "", u.MaterialProperty.MP_OPACITY)
    elif blend_mode == u.BlendMode.BLEND_ALPHA_COMPOSITE:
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
        wpo_cust = make_node(
            mat, u.MaterialExpressionCustom, 160, 480,
            description=f"WPO Flame Flutter | {name}",
            code=wpo_hlsl.strip(),
            inputs=wpo_pins,
            output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,
        )
        for k, expr, ch in wpo_binds:
            wire(expr, ch, wpo_cust, k, name + "_WPO")
        LIB.connect_material_property(wpo_cust, "", u.MaterialProperty.MP_WORLD_POSITION_OFFSET)

    add_tsr_responsive(mat)
    LIB.recompile_material(mat)
    save_asset(mat)
    st = LIB.get_statistics(mat)
    return mat, {
        "asset": mat.get_path_name(),
        "ps": int(st.num_pixel_shader_instructions),
        "vs": int(st.num_vertex_shader_instructions),
    }


def build_niagara_sprite_mat(
    name: str, blend_mode, trans_pass, hlsl_code: str, tex_bindings,
    depth_fade_cm: float = 0.0, use_cam_fade: bool = False, use_refraction: bool = False, refract_amp: float = 0.032,
):
    mat = create_or_reset_mat(name, blend_mode, trans_pass, two_sided=True, for_niagara=True)
    if use_refraction:
        rm = getattr(u, "RefractionMode", None)
        if rm and hasattr(rm, "RM_INDEX_OF_REFRACTION"):
            mat.set_editor_property("refraction_method", rm.RM_INDEX_OF_REFRACTION)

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
        tobj = make_node(
            mat, u.MaterialExpressionTextureObject, -980, 220 + idx * 95,
            texture=tex, sampler_type=stype,
        )
        binds.append((in_name, tobj, ""))
    if use_cam_fade:
        pd = make_node(mat, u.MaterialExpressionPixelDepth, -980, 620)
        binds.append(("DepthCM", pd, ""))

    pins = []
    for k, _, _ in binds:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", k)
        pins.append(ci)
    cust = make_node(
        mat, u.MaterialExpressionCustom, -420, -20,
        description=f"AKM FireLance Spiral V4 Niagara | {name}",
        code=hlsl_code.strip(),
        inputs=pins,
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT4,
    )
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

    if blend_mode == u.BlendMode.BLEND_ADDITIVE:
        mul_em = make_node(mat, u.MaterialExpressionMultiply, 280, -40)
        wire(rgb, "", mul_em, "A", name)
        wire(fade_a, "", mul_em, "B", name)
        LIB.connect_material_property(mul_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    elif blend_mode == u.BlendMode.BLEND_ALPHA_COMPOSITE:
        mul_em = make_node(mat, u.MaterialExpressionMultiply, 280, -40)
        wire(rgb, "", mul_em, "A", name)
        wire(fade_a, "", mul_em, "B", name)
        LIB.connect_material_property(mul_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
        LIB.connect_material_property(fade_a, "", u.MaterialProperty.MP_OPACITY)
    else:
        LIB.connect_material_property(rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
        LIB.connect_material_property(fade_a, "", u.MaterialProperty.MP_OPACITY)

    if use_refraction:
        r_amp = make_node(mat, u.MaterialExpressionConstant, 180, 220, r=float(refract_amp))
        r_mul = make_node(mat, u.MaterialExpressionMultiply, 280, 200)
        wire(fade_a, "", r_mul, "A", name)
        wire(r_amp, "", r_mul, "B", name)
        ior_one = make_node(mat, u.MaterialExpressionConstant, 280, 270, r=1.0)
        ior_add = make_node(mat, u.MaterialExpressionAdd, 400, 210)
        wire(ior_one, "", ior_add, "A", name)
        wire(r_mul, "", ior_add, "B", name)
        LIB.connect_material_property(ior_add, "", u.MaterialProperty.MP_REFRACTION)

    add_tsr_responsive(mat)
    LIB.recompile_material(mat)
    save_asset(mat)
    st = LIB.get_statistics(mat)
    return mat, {
        "asset": mat.get_path_name(),
        "ps": int(st.num_pixel_shader_instructions),
        "vs": int(st.num_vertex_shader_instructions),
    }


# ─────────────────────────────────────────────────────────────────────────────
# Author All 10 V4 Realistic Delicate Materials (4 StaticMesh + 6 Niagara Sprite)
# ─────────────────────────────────────────────────────────────────────────────
def build_all_materials(spiral_mask_tex):
    n01 = u.load_asset(TEX_NOISE_01)
    n04 = u.load_asset(TEX_NOISE_04)
    n07 = u.load_asset(TEX_NOISE_07)
    smk = u.load_asset(TEX_SMOKE_01)
    for p, obj in ((TEX_NOISE_01, n01), (TEX_NOISE_04, n04), (TEX_NOISE_07, n07), (TEX_SMOKE_01, smk)):
        if not obj:
            raise RuntimeError(f"Missing resident VFX texture: {p}")

    L_COL = u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
    L_GRY = u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE
    mats, stats = {}, {}

    # ── 1. M_AKM_FireLance_MachCone (V4: Realistic Turbulent Dissolution + Cooling Retraction + Oxy-Fuel Root!) ──
    wpo_mach_cone = r"""
float s = VC.g;
float strandPh = VC.a * 6.2831853;
float anchor = smoothstep(0.02, 0.18, s) * smoothstep(0.02, 0.14, 1.0 - s);
float isVeil  = 1.0 - smoothstep(0.12, 0.22, VC.r);
float isSpine = smoothstep(0.80, 0.96, VC.r);
float layerFlex = lerp(lerp(1.0, 0.48, isVeil), 0.16, isSpine);
float edgeFlex  = lerp(1.30, 0.65, VC.b);
float flow = T * (11.5 + 7.0 * saturate(Surge01)) + SwirlPhase * 6.2831853;
float w1 = sin(s * 19.5 - flow + strandPh);
float w2 = cos(s * 35.0 - flow * 1.52 - strandPh * 1.73);
float w3 = sin(s * 54.0 - flow * 2.10 + strandPh * 2.41) * 0.45;
float dispCM = (w1 * 0.28 + w2 * 0.15 + w3 * 0.08) * anchor * layerFlex * edgeFlex * (0.35 + 0.65 * saturate(MachAlpha));
float3 nrm = normalize(WNorm + float3(0.0, 0.0, 1e-4));
return nrm * dispCM;
"""

    hlsl_mach_cone = r"""
float m     = saturate(MachAlpha);
float ol    = saturate(Overload01);
float ads   = saturate(AdsDim);
float surge = saturate(Surge01);

float isSpine    = smoothstep(0.82, 0.96, VC.r);
float isVeil     = 1.0 - smoothstep(0.12, 0.22, VC.r);
float isFiligree = smoothstep(0.16, 0.26, VC.r) * (1.0 - smoothstep(0.38, 0.56, VC.r));
float isPrimary  = saturate(1.0 - isSpine - isVeil - isFiligree);
float s          = VC.g;
float edgeW      = VC.b;
float strandPh   = VC.a;

// High-frequency multi-octave domain-warped filaments (R) & organic tongue breakup (G)
float fil  = saturate(FlameMaskA.r * 0.58 + FlameMaskB.r * 0.58);
float tng  = saturate(FlameMaskA.g * 0.52 + FlameMaskB.g * 0.34 + WispTex.r * 0.34 - 0.14);
float filSharp = pow(fil, 2.05);
float microTear = saturate(WispTex.r * 0.65 + FlameMaskB.g * 0.55);

float shimmer = 0.84 + 0.16 * sin(ClockSeconds * (17.5 + 8.0 * surge) - s * 16.0 + strandPh * 6.2831853);

// PHYSICAL COOL-DOWN RETRACTION: as MachAlpha cools down (1.0 -> 0.0 over ~1.8 s),
// the flame recedes toward the barrel vents and fractures into dark crimson flickering wisps!
float coolFrac   = 1.0 - smoothstep(0.04, 0.62, m);
float axialReach = lerp(1.00, 0.40, coolFrac);
float rootIn     = smoothstep(0.0, lerp(0.09, 0.05, isSpine), s);
float tipErode   = 1.0 - smoothstep(axialReach * (0.72 - tng * 0.24), axialReach * 0.995, s);
float spineEnv   = smoothstep(0.0, 0.05, s) * pow(1.0 - smoothstep(axialReach * 0.26, axialReach * 0.995, s), 1.12);
float axialEnv   = lerp(rootIn * tipErode, spineEnv, isSpine);

// Progressive turbulent dissolution threshold (raises sharply during cool-down & ADS!)
float tierOpen  = smoothstep(0.08, 0.86, m);
float baseErode = lerp(0.56, 0.16, tierOpen) + isFiligree * 0.09 - isSpine * 0.07 - surge * 0.04;
float erodeTh   = baseErode + ads * 0.42;

// Multiplicative turbulent edge erosion (tears smooth ribbon edges into jagged licking tongues!)
// Low-frequency patchy dissolution during cool-down breaks flame into disconnected flickering embers!
float patchBreak  = smoothstep(0.18, 0.78, saturate(WarpNoise.r * 0.62 + WispTex.r * 0.56 - 0.14));
float coolPatch   = lerp(1.0, patchBreak, coolFrac * 0.85);
float centerFacing = pow(saturate(1.0 - RimLight), 1.12);
float veilFacing   = pow(saturate(1.0 - RimLight), 1.65);

float spineField  = (0.24 + 0.76 * centerFacing) * (0.22 + 0.88 * tng) * (0.40 + 0.94 * fil) * axialEnv * coolPatch;
float ribbonField = pow(max(0.0, edgeW), 0.78) * (0.18 + 1.16 * tng) * (0.36 + 0.96 * fil) * (0.62 + 0.56 * microTear) * axialEnv * coolPatch;
float veilField   = veilFacing * (0.20 + 0.92 * tng) * (0.36 + 0.74 * fil) * axialEnv * coolPatch;
float field       = ribbonField * (isPrimary + isFiligree) + spineField * isSpine + veilField * isVeil;

float flameBody = smoothstep(erodeTh + 0.04, erodeTh + 0.42, field);
float silkVeins = smoothstep(erodeTh + 0.22, erodeTh + 0.66, field * (0.72 + 0.60 * filSharp));
float hotPeaks  = pow(saturate(silkVeins * filSharp * 1.50), 1.65);
// Darker charred soot wisp clinging to the outer/cooling fringes!
float sootRim   = smoothstep(erodeTh - 0.14, erodeTh + 0.12, field) * (1.0 - flameBody * 0.84);

// Authentic Furnace Blackbody Palette + Subtle Cool-Down Temperature Shift (Gold -> Orange -> Cherry-Crimson!)
float3 cSoot      = float3(0.018, 0.004, 0.002);
float3 cCharRed   = float3(0.75,  0.014, 0.001);
float3 cDeepCrim  = float3(1.35,  0.040, 0.002);
float3 cFieryOrg  = float3(3.25,  0.44,  0.014);
float3 cAmberGld  = float3(5.10,  1.62,  0.12);
float3 cWhiteHot  = float3(7.60,  4.25,  1.15);
// Very restrained oxy-fuel oxidizer root strictly in s < 0.14 on L1 core at Tier 4 / Surge (NOT sci-fi blue!)
float3 cOxyRoot   = float3(4.20,  5.30,  7.40);

float tempScale = lerp(0.54, 1.00, smoothstep(0.08, 0.72, m));
float tipBoost  = smoothstep(0.60, 0.95, s) * 0.16 * isSpine * tempScale;
float heat = saturate((
    flameBody * 0.34
    + silkVeins * 0.36
    + hotPeaks * 0.36
    + isSpine * 0.20
    + ol * 0.15
    + surge * 0.12
    + tipBoost
    - isFiligree * 0.16
    - isVeil * 0.26
) * tempScale);

float3 fireCol = lerp(cCharRed, cDeepCrim, smoothstep(0.02, 0.20, heat));
fireCol = lerp(fireCol, cFieryOrg, smoothstep(0.18, 0.48, heat));
fireCol = lerp(fireCol, cAmberGld, smoothstep(0.46, 0.80, heat));
fireCol = lerp(fireCol, cWhiteHot, smoothstep(0.78, 0.99, heat) * saturate(0.22 + 0.58 * ol + 0.34 * isSpine + 0.28 * surge));

float oxyMask = isSpine * (1.0 - smoothstep(0.02, 0.15, s)) * saturate(ol * 0.75 + surge * 0.65) * smoothstep(0.55, 0.95, m);
fireCol = lerp(fireCol, cOxyRoot, oxyMask * 0.26);

// Translucent silk layering (rich depth without opaque paint slabs)
float layerAlpha = isSpine * 0.74 + isPrimary * 0.68 + isFiligree * 0.50 + isVeil * 0.22;
float adsGain    = lerp(1.0, 0.14, ads);
float mGain      = smoothstep(0.012, 0.22, m) * (0.38 + 0.62 * m);

float sootBoost = lerp(1.0, 1.45, coolFrac);
float alpha = saturate((flameBody * layerAlpha + sootRim * lerp(0.36, 0.16, isVeil) * sootBoost * (1.0 - isSpine * 0.65)) * mGain * adsGain);

float expGuard  = clamp(InvExposure.x, 0.42, 1.72);
float3 sootCol  = cSoot * lerp(1.0, expGuard, 0.16);
float3 fireEmit = fireCol * shimmer * (0.84 + 0.22 * ol + 0.18 * surge) * expGuard;
float3 col      = lerp(sootCol, fireEmit, saturate(flameBody * 1.10));

return float4(col, alpha);
"""
    mats["M_AKM_FireLance_MachCone"], stats["M_AKM_FireLance_MachCone"] = build_static_mesh_mat(
        "M_AKM_FireLance_MachCone",
        u.BlendMode.BLEND_ALPHA_COMPOSITE,
        u.MaterialTranslucencyPass.MTP_BEFORE_DOF,
        hlsl_mach_cone,
        [
            ("MachAlpha",  "MachAlpha",  0.0),
            ("Overload01", "Overload01", 0.0),
            ("AdsDim",     "AdsDim",     0.0),
            ("SwirlPhase", "SwirlPhase", 0.0),
            ("Surge01",    "Surge01",    0.0),
        ],
        [
            ("WarpNoise",  n01,             1.8, 1.5,  0.22, -2.6, L_GRY, None,        0.0,   "SwirlPhase", -1.0),
            ("FlameMaskA", spiral_mask_tex, 1.3, 1.6,  0.00, -3.9, L_COL, "WarpNoise", 0.110, "SwirlPhase", -2.0),
            ("FlameMaskB", spiral_mask_tex, 2.5, 2.8,  0.16, -5.6, L_COL, "WarpNoise", 0.075, "SwirlPhase", -3.0),
            ("WispTex",    n04,             3.0, 2.5, -0.20, -4.6, L_GRY, "WarpNoise", 0.075, "SwirlPhase", -1.0),
        ],
        depth_fade_cm=8.0, use_refraction=False, wpo_hlsl=wpo_mach_cone,
    )

    # ── 2. M_AKM_FireLance_HeatRefract (V4.1: Pure Optical Heat Haze — ZERO Silhouette Oval Ring!) ──
    hlsl_heat_refract = r"""
float m   = saturate(MachAlpha);
float ads = saturate(AdsDim);
float s   = VC.g;

// Fade cleanly to ZERO at grazing silhouette edges (centerMask = 1-Rim) so the mesh NEVER traces an oval outline!
float endFade    = smoothstep(0.02, 0.20, s) * pow(1.0 - smoothstep(0.38, 0.96, s), 1.50);
float centerMask = pow(saturate(1.0 - RimLight), 1.85);
float turb       = saturate(NoiseA.r * 0.55 + NoiseB.r * 0.55 - 0.16);
float fil        = smoothstep(0.28, 0.85, FlameMaskA.r * 0.6 + turb * 0.6);

float adsGate = lerp(1.0, 0.04, ads);
float alpha   = saturate(smoothstep(0.04, 0.42, m) * adsGate * endFade * centerMask * turb * fil * 0.10);

// Pure invisible optical refraction (zero glowing shell outline against dark skies!)
return float4(float3(0.0, 0.0, 0.0), alpha);
"""
    mats["M_AKM_FireLance_HeatRefract"], stats["M_AKM_FireLance_HeatRefract"] = build_static_mesh_mat(
        "M_AKM_FireLance_HeatRefract",
        u.BlendMode.BLEND_TRANSLUCENT,
        u.MaterialTranslucencyPass.MTP_BEFORE_DOF,
        hlsl_heat_refract,
        [
            ("MachAlpha",  "MachAlpha",  0.0),
            ("Overload01", "Overload01", 0.0),
            ("AdsDim",     "AdsDim",     0.0),
            ("SwirlPhase", "SwirlPhase", 0.0),
        ],
        [
            ("NoiseA",     n01,             2.6, 2.2,  0.18, -3.5, L_GRY, None,     0.0,   "SwirlPhase", -1.0),
            ("NoiseB",     n07,             4.2, 3.0, -0.16, -5.0, L_GRY, "NoiseA", 0.060, "SwirlPhase", -2.0),
            ("FlameMaskA", spiral_mask_tex, 1.3, 1.6,  0.00, -4.2, L_COL, "NoiseA", 0.045, "SwirlPhase", -2.0),
        ],
        depth_fade_cm=11.0, use_refraction=True, refract_amp=0.022,
    )

    # ── 3. M_AKM_FireLance_JetPlume (3P/Horse Twin Furnace Jets w/ Smooth 0.55 s Throttle-Down Cooling!) ──
    wpo_jet = r"""
float s = VC.g;
float strandPh = VC.a * 6.2831853;
float anchor = smoothstep(0.03, 0.22, s);
float layerFlex = lerp(1.0, 0.22, smoothstep(0.25, 0.95, VC.r));
float w1 = sin(s * 15.0 - T * 16.5 + strandPh);
float w2 = cos(s * 26.0 - T * 23.0 - strandPh * 1.5);
float dispCM = (w1 * 1.50 + w2 * 0.80) * anchor * layerFlex * (0.30 + 0.70 * saturate(Throttle01));
float3 nrm = normalize(WNorm + float3(0.0, 0.0, 1e-4));
return nrm * dispCM;
"""

    hlsl_jet_plume = r"""
float th = saturate(Throttle01);
float isSpine    = smoothstep(0.82, 0.96, VC.r);
float isVeil     = 1.0 - smoothstep(0.12, 0.22, VC.r);
float isFiligree = smoothstep(0.16, 0.26, VC.r) * (1.0 - smoothstep(0.38, 0.56, VC.r));
float isPrimary  = saturate(1.0 - isSpine - isVeil - isFiligree);
float s          = VC.g;
float edgeW      = VC.b;

float fil = saturate(FlameMaskA.r * 0.58 + FlameMaskB.r * 0.58);
float tng = saturate(FlameMaskA.g * 0.52 + FlameMaskB.g * 0.34 + WispTex.r * 0.32 - 0.14);
float filSharp = pow(fil, 2.0);

float coolFrac  = 1.0 - smoothstep(0.06, 0.72, th);
float reach     = lerp(1.00, 0.38, coolFrac);
float nozzleHot = exp(-s * 5.8) * th;
float rootIn    = smoothstep(0.0, 0.06, s);
float tailErode = 1.0 - smoothstep(reach * (0.62 - tng * 0.26), reach * 0.99, s);
float axialEnv  = rootIn * tailErode;

float centerFacing = pow(saturate(1.0 - RimLight), 1.08);
float veilFacing   = pow(saturate(1.0 - RimLight), 1.60);
float spineField   = (0.26 + 0.74 * centerFacing) * (0.26 + 0.86 * tng) * (0.42 + 0.90 * fil + nozzleHot * 0.42) * axialEnv;
float ribbonField  = pow(max(0.0, edgeW), 0.76) * (0.20 + 1.14 * tng) * (0.38 + 0.94 * fil) * axialEnv;
float veilField    = veilFacing * (0.20 + 0.90 * tng) * (0.36 + 0.72 * fil) * axialEnv;
float field        = ribbonField * (isPrimary + isFiligree) + spineField * isSpine + veilField * isVeil;

float erodeTh   = lerp(0.52, 0.15, smoothstep(0.05, 0.78, th)) + isFiligree * 0.08 - isSpine * 0.07;
float flameBody = smoothstep(erodeTh + 0.04, erodeTh + 0.40, field);
float silkVeins = smoothstep(erodeTh + 0.20, erodeTh + 0.64, field * (0.72 + 0.58 * filSharp));
float hotPeaks  = pow(saturate(silkVeins * filSharp * 1.48), 1.60);
float sootRim   = smoothstep(erodeTh - 0.14, erodeTh + 0.12, field) * (1.0 - flameBody * 0.84);

float3 cSoot     = float3(0.018, 0.004, 0.002);
float3 cCharRed  = float3(0.80,  0.016, 0.001);
float3 cDeepCrim = float3(1.35,  0.042, 0.003);
float3 cFieryOrg = float3(3.40,  0.48,  0.016);
float3 cAmberGld = float3(5.40,  1.72,  0.14);
float3 cWhiteHot = float3(8.20,  4.65,  1.25);

float tempScale = lerp(0.52, 1.00, smoothstep(0.08, 0.75, th));
float heat = saturate((flameBody * 0.34 + silkVeins * 0.34 + hotPeaks * 0.32 + nozzleHot * 0.44 + isSpine * 0.20 - s * 0.34 - isFiligree * 0.16 - isVeil * 0.24) * tempScale);
float3 fireCol = lerp(cCharRed, cDeepCrim, smoothstep(0.02, 0.20, heat));
fireCol = lerp(fireCol, cFieryOrg, smoothstep(0.18, 0.46, heat));
fireCol = lerp(fireCol, cAmberGld, smoothstep(0.44, 0.78, heat));
fireCol = lerp(fireCol, cWhiteHot, smoothstep(0.76, 0.99, heat));

float layerAlpha = isSpine * 0.78 + isPrimary * 0.72 + isFiligree * 0.54 + isVeil * 0.24;
float alpha = saturate((flameBody * layerAlpha + sootRim * lerp(0.40, 0.18, isVeil) * (1.0 - isSpine * 0.62)) * smoothstep(0.015, 0.22, th));
float expGuard = clamp(InvExposure.x, 0.40, 1.72);
float3 col = lerp(cSoot * lerp(1.0, expGuard, 0.18), fireCol * expGuard, saturate(flameBody * 1.12));
return float4(col, alpha);
"""
    mats["M_AKM_FireLance_JetPlume"], stats["M_AKM_FireLance_JetPlume"] = build_static_mesh_mat(
        "M_AKM_FireLance_JetPlume",
        u.BlendMode.BLEND_ALPHA_COMPOSITE,
        u.MaterialTranslucencyPass.MTP_BEFORE_DOF,
        hlsl_jet_plume,
        [("Throttle01", "Throttle01", 1.0)],
        [
            ("WarpNoise",  n01,             1.8, 1.6,  0.16, -4.8, L_GRY, None,        0.0,   None, 0.0),
            ("FlameMaskA", spiral_mask_tex, 1.2, 1.4,  0.00, -6.0, L_COL, "WarpNoise", 0.095, None, 0.0),
            ("FlameMaskB", spiral_mask_tex, 2.0, 2.2, -0.20, -7.8, L_COL, "WarpNoise", 0.070, None, 0.0),
            ("WispTex",    n04,             2.8, 2.4,  0.22, -6.5, L_GRY, "WarpNoise", 0.065, None, 0.0),
        ],
        depth_fade_cm=15.0, use_refraction=False, wpo_hlsl=wpo_jet,
    )

    # ── 4. M_AKM_FireLance_Breakthrough (V4: 0.96 s Realistic Thermite Jet — Sustained Roar -> Charred Dissolution!) ──
    wpo_brk = r"""
float s = VC.g;
float strandPh = VC.a * 6.2831853;
float anchor = smoothstep(0.02, 0.14, s) * smoothstep(0.02, 0.12, 1.0 - s);
float layerFlex = lerp(1.0, 0.24, smoothstep(0.25, 0.95, VC.r));
float w1 = sin(s * 16.5 - T * 16.0 + strandPh);
float w2 = cos(s * 29.0 - T * 22.0 - strandPh * 1.6);
float billow = (1.0 + 0.55 * saturate(Progress01));
float dispCM = (w1 * 4.2 + w2 * 2.2) * anchor * layerFlex * billow;
float3 nrm = normalize(WNorm + float3(0.0, 0.0, 1e-4));
return nrm * dispCM;
"""

    hlsl_breakthrough = r"""
float p     = saturate(Progress01);
float inten = max(0.0, Intensity);
float isSpine    = smoothstep(0.82, 0.96, VC.r);
float isVeil     = 1.0 - smoothstep(0.12, 0.22, VC.r);
float isFiligree = smoothstep(0.16, 0.26, VC.r) * (1.0 - smoothstep(0.38, 0.56, VC.r));
float isPrimary  = saturate(1.0 - isSpine - isVeil - isFiligree);
float s          = VC.g;
float edgeW      = VC.b;

// 0.96 s physical arc:
//   p = 0.00..0.14: violent drilling punch racing 0 -> 4.0 m
//   p = 0.14..0.48: roaring turbulent molten thermite eruption (sustained fullness!)
//   p = 0.48..1.00: turbulent cool-down dissolution into dark crimson wisps & charred soot!
float lead = p * 5.20 + 0.22;
float frontMask = 1.0 - smoothstep(max(0.02, lead - 0.30), lead, s);
float coolDown  = smoothstep(0.32, 0.98, p);
float life      = smoothstep(0.0, 0.03, p) * pow(1.0 - smoothstep(0.45, 1.0, p), 1.15);

float fil = saturate(FlameMaskA.r * 0.58 + FlameMaskB.r * 0.58);
float tng = saturate(FlameMaskA.g * 0.52 + FlameMaskB.g * 0.34 + WispTex.r * 0.34 - 0.14);
float filSharp = pow(fil, 2.0);

float exitHot  = exp(-s * 6.5) * (1.0 - coolDown * 0.90);
float rootIn   = smoothstep(0.0, lerp(0.05, 0.14, isSpine), s);
// Tail tears inward organically as pressure drops
float tailCut  = lerp(0.995, 0.62, coolDown * 0.65);
float tipErode = 1.0 - smoothstep(tailCut * (0.68 - tng * 0.26), tailCut, s);
float axialEnv = frontMask * rootIn * tipErode;

// Patchy low-frequency breakup during late cool-down destroys uniform crisscross mesh symmetry!
float patchMask    = smoothstep(0.26, 0.80, saturate(WarpNoise.r * 0.64 + WispTex.r * 0.56 - 0.16));
float coolPatch    = lerp(1.0, patchMask, pow(coolDown, 0.85) * 0.96);

float centerFacing = pow(saturate(1.0 - RimLight), 1.25);
float veilFacing   = pow(saturate(1.0 - RimLight), 1.55);
// Spine dissolves faster than outer turbulent embers (NO neon light-rod or solid white spearhead!)
float spineFade    = 1.0 - smoothstep(0.14, 0.52, p);
float spineField   = (0.16 + 0.84 * centerFacing) * (0.14 + 0.96 * tng) * (0.30 + 1.02 * fil + exitHot * 0.18) * axialEnv * spineFade * coolPatch;
float ribbonField  = pow(max(0.0, edgeW), 0.78) * (0.16 + 1.20 * tng) * (0.34 + 0.98 * fil) * axialEnv * coolPatch;
float veilField    = veilFacing * (0.20 + 0.96 * tng) * (0.34 + 0.78 * fil) * axialEnv * coolPatch;
float field        = ribbonField * (isPrimary + isFiligree) + spineField * isSpine + veilField * isVeil;

float erodeTh   = lerp(0.14, 0.68, pow(p, 1.18)) + isFiligree * 0.08 - isSpine * 0.04;
float flameBody = smoothstep(erodeTh + 0.04, erodeTh + 0.40, field);
float silkVeins = smoothstep(erodeTh + 0.20, erodeTh + 0.64, field * (0.72 + 0.58 * filSharp));
float hotPeaks  = pow(saturate(silkVeins * filSharp * 1.48), 1.65);
// Heavy realistic charred soot veil taking over as flame cools!
float sootRim   = smoothstep(erodeTh - 0.16, erodeTh + 0.14, field) * (1.0 - flameBody * 0.78);

float3 cSoot     = float3(0.016, 0.005, 0.003);
float3 cCharRed  = float3(0.85,  0.018, 0.002);
float3 cDeepCrim = float3(1.45,  0.045, 0.003);
float3 cFieryOrg = float3(3.55,  0.50,  0.018);
float3 cAmberGld = float3(5.40,  1.72,  0.14);
float3 cWhiteHot = float3(7.40,  4.25,  1.10);

float tempScale = lerp(1.00, 0.38, coolDown);
float heat = saturate((flameBody * 0.34 + silkVeins * 0.34 + hotPeaks * 0.34 + exitHot * 0.20 + isSpine * 0.16 - s * 0.22 - isFiligree * 0.14 - isVeil * 0.24) * tempScale);
float3 fireCol = lerp(cCharRed, cDeepCrim, smoothstep(0.02, 0.20, heat));
fireCol = lerp(fireCol, cFieryOrg, smoothstep(0.18, 0.46, heat));
fireCol = lerp(fireCol, cAmberGld, smoothstep(0.44, 0.78, heat));
fireCol = lerp(fireCol, cWhiteHot, smoothstep(0.80, 0.99, heat) * (1.0 - coolDown * 0.88));

float layerAlpha = isSpine * 0.76 + isPrimary * 0.72 + isFiligree * 0.56 + isVeil * 0.32;
float sootWeight = lerp(0.44, 0.74, coolDown) * lerp(1.0, 0.45, isSpine);
float alpha = saturate((flameBody * layerAlpha + sootRim * sootWeight) * life);
float expGuard = clamp(InvExposure.x, 0.38, 1.72);
float3 col = lerp(cSoot * lerp(1.0, expGuard, 0.16), fireCol * inten * expGuard, saturate(flameBody * 1.08));
return float4(col, alpha);
"""
    mats["M_AKM_FireLance_Breakthrough"], stats["M_AKM_FireLance_Breakthrough"] = build_static_mesh_mat(
        "M_AKM_FireLance_Breakthrough",
        u.BlendMode.BLEND_ALPHA_COMPOSITE,
        u.MaterialTranslucencyPass.MTP_BEFORE_DOF,
        hlsl_breakthrough,
        [("Progress01", "Progress01", 0.0), ("Intensity", "Intensity", 1.0)],
        [
            ("WarpNoise",  n01,             1.8, 2.0,  0.16, -4.0, L_GRY, None,        0.0,   None, 0.0),
            ("FlameMaskA", spiral_mask_tex, 1.2, 1.6,  0.00, -4.8, L_COL, "WarpNoise", 0.105, None, 0.0),
            ("FlameMaskB", spiral_mask_tex, 2.2, 2.6, -0.22, -6.6, L_COL, "WarpNoise", 0.075, None, 0.0),
            ("WispTex",    n04,             2.8, 3.0,  0.20, -5.2, L_GRY, "WarpNoise", 0.070, None, 0.0),
        ],
        depth_fade_cm=16.0, use_refraction=False, wpo_hlsl=wpo_brk,
    )

    # ── 5. M_AKM_FireLance_SparkStreak (Ultra-Fine Needle Sparks + Flickering Slow-Cooling Cherry Embers!) ──
    hlsl_spark = r"""
float2 p = UV * 2.0 - 1.0;
float y = UV.y;
float width = lerp(0.18, 0.040, pow(y, 0.56));
float xCore = exp(-pow(abs(p.x) / max(0.025, width), 2.0));
float head  = exp(-(pow(p.x / 0.20, 2.0) + pow((y - 0.11) / 0.085, 2.0)));
float tail  = smoothstep(0.02, 0.09, y) * pow(1.0 - smoothstep(0.14, 0.96, y), 1.60);

float sizzle = Texture2DSample(NoiseTex, NoiseTexSampler, float2(UV.x * 3.0 + Rand * 5.3, y * 4.5 - Seconds * 7.8)).r;
// Organic coal-glow flicker (stronger subtle scintillation as embers cool late in life!)
float emberBlink = lerp(0.84 + 0.16 * sin(Seconds * 28.0 + Rand * 43.0), 0.52 + 0.48 * sin(Seconds * (11.0 + 14.0 * Rand) + Rand * 61.0), smoothstep(0.35, 0.85, Age));
float clip = (1.0 - smoothstep(0.76, 0.98, abs(p.x))) * (1.0 - smoothstep(0.88, 0.99, y)) * smoothstep(0.01, 0.05, y);

float shape = saturate((head * 1.28 + xCore * tail * (0.68 + 0.52 * sizzle)) * clip);
float alpha = saturate(shape * emberBlink * PAlpha);

// Realistic Cooling Curve: Incandescent White-Gold -> Molten Orange -> Deep Glowing Cherry Coal
float3 cBirth  = float3(6.60, 3.45, 0.82);
float3 cMid    = float3(4.10, 0.78, 0.038);
float3 cCherry = float3(1.85, 0.075, 0.005);
float3 cAshRed = float3(0.72, 0.018, 0.002);
float3 bb = lerp(cBirth, cMid, smoothstep(0.04, 0.36, Age));
bb = lerp(bb, cCherry, smoothstep(0.36, 0.72, Age));
bb = lerp(bb, cAshRed, smoothstep(0.72, 0.98, Age));
float3 col = lerp(bb, float3(8.5, 5.5, 1.9), saturate(head * (1.0 - Age * 0.78))) * PCol;

float expGuard = clamp(InvExposure.x, 0.42, 1.85);
return float4(col * expGuard, alpha);
"""
    mats["M_AKM_FireLance_SparkStreak"], stats["M_AKM_FireLance_SparkStreak"] = build_niagara_sprite_mat(
        "M_AKM_FireLance_SparkStreak",
        u.BlendMode.BLEND_ADDITIVE,
        u.MaterialTranslucencyPass.MTP_AFTER_DOF,
        hlsl_spark,
        [("NoiseTex", n07, L_GRY)],
        depth_fade_cm=0.0, use_cam_fade=False, use_refraction=False,
    )

    # ── 6. M_AKM_FireLance_CarbonSmoke (V4.1: Shredded Matte Charcoal Smoke — ZERO Glowing Round Balls!) ──
    hlsl_smoke = r"""
float2 p = UV * 2.0 - 1.0;
float r = length(p);
if (r > 0.99) return float4(0, 0, 0, 0);

// Aggressive 2-octave curl-warp & angular breakup destroys all circular sprite outlines!
float ang = atan2(p.y, p.x) / 6.2831853 + 0.5;
float2 nUV1 = UV * 2.35 + float2(Seconds * 0.16 + Rand * 3.7, -Seconds * 0.24 + Rand * 2.1);
float t1 = Texture2DSample(NoiseTex, NoiseTexSampler, nUV1).r;
float2 nUV2 = UV * 4.85 + float2(-Seconds * 0.28 + Rand * 6.1, -Seconds * 0.34 + Rand * 4.9) + (t1 - 0.5) * 0.24;
float t2 = Texture2DSample(NoiseTex, NoiseTexSampler, nUV2).r;
float2 sUV = saturate(UV + float2(t1 - 0.5, t2 - 0.5) * 0.28);
float smkTex = Texture2DSample(SmokeTex, SmokeTexSampler, sUV).r;

// Strongly irregular shredded silhouette (NO round cotton-ball edges!)
float rWarp  = r + (t1 - 0.5) * 0.54 + (t2 - 0.5) * 0.34;
float radial = pow(1.0 - smoothstep(0.06, 0.88, rWarp), 1.35);
float billow = saturate(smkTex * 0.46 + t1 * 0.44 + t2 * 0.42 - 0.22);

// Progressive wispy dissolution as smoke ages (1.5-3.0 s) so it tears into thin realistic smoke curls!
float field = radial * (0.14 + 1.24 * billow);
float erode = lerp(0.18, 0.64, pow(Age, 1.05));
float mask  = smoothstep(erode, erode + 0.36, field);
float camFade = smoothstep(26.0, 118.0, DepthCM);
float alpha = saturate(mask * PAlpha * camFade);

// Authentic matte dark gunpowder charcoal & cool backlit slate-ash (reads cleanly in both daylight & dusk!)
float3 cDeepSoot = float3(0.015, 0.016, 0.019);
float3 cCoolAsh  = float3(0.088, 0.086, 0.092);
float3 soot = lerp(cDeepSoot, cCoolAsh, saturate(billow * 0.62 + t2 * 0.22));

// Subtle asymmetric ember under-lighting ONLY in deep crevices when very young (NEVER glowing orange balls!)
float underGlow = pow(saturate(1.0 - rWarp * 1.85), 3.4) * smoothstep(0.42, 0.90, t2) * pow(saturate(1.0 - billow), 1.8);
float3 fireLight = PCol * underGlow * 1.10;

float expGuard = clamp(InvExposure.x, 0.36, 1.68);
float3 finalCol = soot * lerp(1.0, expGuard, 0.24) + fireLight * expGuard;
return float4(finalCol, alpha);
"""
    mats["M_AKM_FireLance_CarbonSmoke"], stats["M_AKM_FireLance_CarbonSmoke"] = build_niagara_sprite_mat(
        "M_AKM_FireLance_CarbonSmoke",
        u.BlendMode.BLEND_ALPHA_COMPOSITE,
        u.MaterialTranslucencyPass.MTP_BEFORE_DOF,
        hlsl_smoke,
        [("NoiseTex", n04, L_GRY), ("SmokeTex", smk, L_GRY)],
        depth_fade_cm=22.0, use_cam_fade=True, use_refraction=False,
    )

    # ── 7. M_AKM_FireLance_ShockRing (V4.1: Fleeting Optical Air-Compression Haze — ZERO Geometric Hoops!) ──
    hlsl_ring = r"""
float2 p = UV * 2.0 - 1.0;
float r = length(p);
if (r > 0.99) return float4(0, 0, 0, 0);

float ang = atan2(p.y, p.x) / 6.2831853 + 0.5;
float n1 = Texture2DSample(NoiseTex, NoiseTexSampler, float2(ang * 5.0 + Rand * 2.3 + Seconds * 0.6, r * 3.0 - Seconds * 2.0)).r;
float n2 = Texture2DSample(NoiseTex, NoiseTexSampler, float2(UV.x * 3.2 - Seconds * 0.4, UV.y * 3.2 + Rand * 4.1)).r;
float ringMask = Texture2DSample(MaskTex, MaskTexSampler, saturate(UV + (n1 - 0.5) * 0.12)).b;

// Heavily shredded turbulent pressure ripple (purely fleeting optical shimmer, zero continuous wire hoop!)
float breakup = smoothstep(0.40, 0.88, n1 * 0.55 + n2 * 0.55);
float clip  = (1.0 - smoothstep(0.84, 0.99, r)) * smoothstep(0.24, 0.48, r);
float alpha = saturate(ringMask * breakup * clip * 0.14 * PAlpha);

float3 cVapor = float3(0.14, 0.09, 0.06);
float3 cEdge  = float3(0.45, 0.22, 0.07) * PCol;
float3 col = lerp(cVapor, cEdge, saturate(pow(ringMask, 2.0) * (1.0 - Age)));
float expGuard = clamp(InvExposure.x, 0.36, 1.35);
return float4(col * expGuard, alpha);
"""
    mats["M_AKM_FireLance_ShockRing"], stats["M_AKM_FireLance_ShockRing"] = build_niagara_sprite_mat(
        "M_AKM_FireLance_ShockRing",
        u.BlendMode.BLEND_ALPHA_COMPOSITE,
        u.MaterialTranslucencyPass.MTP_BEFORE_DOF,
        hlsl_ring,
        [("NoiseTex", n01, L_GRY), ("MaskTex", spiral_mask_tex, L_COL)],
        depth_fade_cm=12.0, use_cam_fade=False, use_refraction=True, refract_amp=0.042,
    )

    # ── 8. M_AKM_FireLance_ImpactFlash (Incandescent Starburst Armor-Strike Core) ──
    hlsl_flash = r"""
float2 p = UV * 2.0 - 1.0;
float r = length(p);
if (r > 0.99) return float4(0, 0, 0, 0);

float ang = atan2(p.y, p.x);
float n1 = Texture2DSample(NoiseTex, NoiseTexSampler, float2(ang / 6.28318 + 0.5 + Rand, r * 2.2 - Seconds * 2.8)).r;
float softCore = Texture2DSample(MaskTex, MaskTexSampler, UV).a;

float nucleus = exp(-r * r * 26.0);
float corona  = softCore * (0.62 + 0.58 * n1);
float rays    = pow(saturate(0.5 + 0.5 * cos(ang * 6.0 + Rand * 19.0)), 7.0) * exp(-r * 4.2);
float hFlare  = exp(-pow(p.y / 0.055, 2.0)) * exp(-abs(p.x) * 3.2) * 0.58;
float clip    = 1.0 - smoothstep(0.76, 0.98, r);

float3 cHot   = float3(11.5, 8.8, 5.0);
float3 cGold  = float3(7.4, 2.6, 0.26);
float3 cCrim  = float3(3.0, 0.22, 0.020);
float3 col = cHot * (nucleus + hFlare * 0.75) + cGold * (corona * 0.80 + rays * 1.10) + cCrim * (corona * 0.45 * r);
col *= PCol;

float alpha = saturate((nucleus + corona * 0.62 + rays * 0.60 + hFlare * 0.50) * clip * PAlpha);
float expGuard = clamp(InvExposure.x, 0.38, 1.85);
return float4(col * expGuard, alpha);
"""
    mats["M_AKM_FireLance_ImpactFlash"], stats["M_AKM_FireLance_ImpactFlash"] = build_niagara_sprite_mat(
        "M_AKM_FireLance_ImpactFlash",
        u.BlendMode.BLEND_ADDITIVE,
        u.MaterialTranslucencyPass.MTP_AFTER_DOF,
        hlsl_flash,
        [("NoiseTex", n01, L_GRY), ("MaskTex", spiral_mask_tex, L_COL)],
        depth_fade_cm=0.0, use_cam_fade=False, use_refraction=False,
    )

    # ── 9. M_AKM_FireLance_SlipRibbon (V4: Realistic Turbulent Cooling Dash Flame Trails!) ──
    hlsl_slip = r"""
float2 p = UV * 2.0 - 1.0;
float y = UV.y;
float4 msk = Texture2DSample(MaskTex, MaskTexSampler, float2(UV.x * 1.5 + Rand, y * 2.2 - Seconds * 4.8));
float n7   = Texture2DSample(NoiseTex, NoiseTexSampler, float2(UV.x * 2.8, y * 3.8 - Seconds * 6.0 + Rand)).r;

float fil = msk.r;
float tng = msk.g;
float xCore = exp(-pow(p.x / 0.18, 2.0));
float xWisp = exp(-pow(p.x / 0.50, 2.0));
float yEnv  = smoothstep(0.02, 0.14, y) * pow(1.0 - smoothstep(0.24, 0.98, y), 1.30);
float clip  = (1.0 - smoothstep(0.84, 0.99, abs(p.x))) * yEnv;

float field = (xCore * 0.70 + xWisp * 0.36) * (0.38 + 0.76 * fil * (0.45 + 0.55 * tng) * n7);
float erode = lerp(0.14, 0.52, pow(Age, 1.15));
float core  = smoothstep(erode + 0.04, erode + 0.36, field);
float soot  = smoothstep(erode - 0.10, erode + 0.10, field) * (1.0 - core * 0.80);

float3 cSoot = float3(0.024, 0.006, 0.002);
float3 cFire = lerp(float3(1.80, 0.10, 0.006), float3(6.80, 2.85, 0.42), saturate((xCore * 0.65 + fil * 0.35) * (1.0 - Age * 0.65))) * PCol;
float expGuard = clamp(InvExposure.x, 0.38, 1.75);
float3 col = lerp(cSoot * lerp(1.0, expGuard, 0.18), cFire * expGuard, saturate(core * 1.12));
float alpha = saturate((core * 0.74 + soot * 0.42) * clip * PAlpha);
return float4(col, alpha);
"""
    mats["M_AKM_FireLance_SlipRibbon"], stats["M_AKM_FireLance_SlipRibbon"] = build_niagara_sprite_mat(
        "M_AKM_FireLance_SlipRibbon",
        u.BlendMode.BLEND_ALPHA_COMPOSITE,
        u.MaterialTranslucencyPass.MTP_BEFORE_DOF,
        hlsl_slip,
        [("NoiseTex", n07, L_GRY), ("MaskTex", spiral_mask_tex, L_COL)],
        depth_fade_cm=8.0, use_cam_fade=False, use_refraction=False,
    )

    # ── 10. M_AKM_FireLance_FlameWisp (Delicate Torn Licking Micro-Flame Tendrils) ──
    hlsl_wisp = r"""
float2 p = UV * 2.0 - 1.0;
float y = UV.y;
float2 flowUV = float2(UV.x * 1.6 + Rand * 3.1, y * 2.0 - Seconds * 4.0 + Rand * 2.3);
float n4 = Texture2DSample(NoiseTex, NoiseTexSampler, flowUV * 1.4).r;
float4 msk = Texture2DSample(MaskTex, MaskTexSampler, flowUV + (n4 - 0.5) * 0.18);

float fil = msk.r;
float tng = msk.g;
float xEnv = exp(-pow(p.x / lerp(0.30, 0.14, y), 2.0));
float yEnv = smoothstep(0.02, 0.16, y) * pow(1.0 - smoothstep(0.22, 0.97, y), 1.35);
float field = xEnv * yEnv * (0.24 + 0.96 * tng) * (0.40 + 0.90 * fil);
float erode = lerp(0.14, 0.58, pow(Age, 1.10));

float core = smoothstep(erode + 0.04, erode + 0.34, field);
float soot = smoothstep(erode - 0.10, erode + 0.12, field) * (1.0 - core * 0.80);

float3 cSoot = float3(0.022, 0.005, 0.002);
float3 cRed  = float3(1.15,  0.036, 0.002);
float3 cOrg  = float3(3.10,  0.44,  0.016);
float3 cGold = float3(4.90,  1.52,  0.12);
float heat = saturate(core * 0.52 + fil * 0.34 - Age * 0.62);
float3 fire = lerp(cRed, cOrg, smoothstep(0.08, 0.50, heat));
fire = lerp(fire, cGold, smoothstep(0.50, 0.90, heat)) * PCol;

float expGuard = clamp(InvExposure.x, 0.38, 1.68);
float3 col = lerp(cSoot * lerp(1.0, expGuard, 0.18), fire * expGuard, saturate(core * 1.10));
float alpha = saturate((core * 0.56 + soot * 0.34) * PAlpha);
return float4(col, alpha);
"""
    mats["M_AKM_FireLance_FlameWisp"], stats["M_AKM_FireLance_FlameWisp"] = build_niagara_sprite_mat(
        "M_AKM_FireLance_FlameWisp",
        u.BlendMode.BLEND_ALPHA_COMPOSITE,
        u.MaterialTranslucencyPass.MTP_BEFORE_DOF,
        hlsl_wisp,
        [("NoiseTex", n04, L_GRY), ("MaskTex", spiral_mask_tex, L_COL)],
        depth_fade_cm=10.0, use_cam_fade=False, use_refraction=False,
    )

    return mats, stats


def import_vfx_static_meshes(mats):
    mesh_specs = [
        ("SM_AKM_FireLance_MachCone",      "SM_AKM_FireLance_MachCone.fbx",      mats["M_AKM_FireLance_MachCone"]),
        ("SM_AKM_FireLance_RefractSheath", "SM_AKM_FireLance_RefractSheath.fbx", mats["M_AKM_FireLance_HeatRefract"]),
        ("SM_AKM_FireLance_JetPlume",      "SM_AKM_FireLance_JetPlume.fbx",      mats["M_AKM_FireLance_JetPlume"]),
        ("SM_AKM_FireLance_Breakthrough",  "SM_AKM_FireLance_Breakthrough.fbx",  mats["M_AKM_FireLance_Breakthrough"]),
    ]
    out = {}
    for name, fbx_name, mat in mesh_specs:
        fbx_path = FBX_DIR / fbx_name
        if not fbx_path.is_file():
            raise RuntimeError(f"Missing FBX: {fbx_path}")
        opts = u.FbxImportUI()
        opts.set_editor_property("import_mesh", True)
        opts.set_editor_property("import_as_skeletal", False)
        opts.set_editor_property("import_materials", False)
        opts.set_editor_property("import_textures", False)
        opts.set_editor_property("automated_import_should_detect_type", False)
        sm_data = opts.static_mesh_import_data
        sm_data.set_editor_property("combine_meshes", True)
        sm_data.set_editor_property("auto_generate_collision", False)
        sm_data.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
        sm_data.set_editor_property("vertex_color_import_option", u.VertexColorImportOption.REPLACE)

        task = u.AssetImportTask()
        task.set_editor_property("filename", str(fbx_path))
        task.set_editor_property("destination_path", DEST)
        task.set_editor_property("destination_name", name)
        task.set_editor_property("replace_existing", True)
        task.set_editor_property("automated", True)
        task.set_editor_property("save", False)
        task.set_editor_property("options", opts)
        TOOLS.import_asset_tasks([task])

        sm = u.load_asset(f"{DEST}/{name}")
        if not sm:
            raise RuntimeError(f"Failed importing {name}")
        ns = sm.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", False)
        sm.set_editor_property("nanite_settings", ns)
        SM_SUB.remove_collisions(sm)
        if len(sm.static_materials) > 0:
            sm.set_material(0, mat)
        save_asset(sm)
        out[name] = {"path": sm.get_path_name(), "tris": int(sm.get_num_triangles(0)), "nanite": False}
    return out


# ─────────────────────────────────────────────────────────────────────────────
# Niagara System Builder Helpers
# ─────────────────────────────────────────────────────────────────────────────
def create_fl_system(name: str, bounds_min, bounds_max, loop_infinite: bool, extra_user_floats=()):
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


def add_fl_emitter(
    s, e_name: str, mat, mode: str, spawn_expr: str, spawn_time: float,
    loop_duration: float, loop_infinite: bool, local_space: bool,
    spawn_map: dict, update_map: dict,
    alignment="Unaligned", facing="FaceCamera", pivot_y=0.5,
    max_dist=4500.0, sort_hint=1, interp_spawn=False,
):
    enum_once = u.load_asset(ENUM_ONCE_SRC)
    enum_inf  = u.load_asset(ENUM_INF_SRC)
    torch     = u.load_asset(TORCH_SOURCE)
    align_binding = json.loads(
        API.call_method("GetRendererData", (ref(torch, "NE_Flame_01", renderer=0),)).get_editor_property("property_values")
    )["SpriteAlignmentBinding"]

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
        "bInterpolatedSpawning": bool(interp_spawn),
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
    rdata = {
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
    }
    if alignment == "CustomAlignment":
        rdata["SpriteAlignmentBinding"] = align_binding
    setdata("SetRendererData", u.NiagaraExt_RendererData, rref, rdata)

    if facing == "CustomFacingVector":
        vals = json.loads(API.call_method("GetRendererData", (rref,)).get_editor_property("property_values"))
        fb = vals["SpriteFacingBinding"]
        fb["rootName"] = "SpriteFacing"
        fb["paramMapVariable"]["name"] = "Particles.SpriteFacing"
        fb["dataSetName"] = "SpriteFacing"
        fb["cachedDisplayName"] = "Particles.SpriteFacing"
        setdata("SetRendererData", u.NiagaraExt_RendererData, rref, {"SpriteFacingBinding": fb})


# ─────────────────────────────────────────────────────────────────────────────
# Build All 5 V4 Long-Afterglow Niagara Systems (<= 120 live budget!)
# ─────────────────────────────────────────────────────────────────────────────
def build_all_niagara_systems(mats):
    sc = "max(0.25, User.Scale)"
    inten = "saturate(User.Intensity)"
    env_spark = smooth("0", ".06", N) + "*(1-" + smooth(".62", "1", N) + ")"
    env_ember = smooth("0", ".08", N) + "*(1-" + smooth(".68", "1", N) + ")"
    env_wisp  = smooth("0", ".12", N) + "*(1-" + smooth(".52", "1", N) + ")"
    env_smoke = smooth("0", ".10", N) + "*(1-" + smooth(".58", "1", N) + ")"
    env_ring  = smooth("0", ".08", N) + "*(1-" + smooth(".48", "1", N) + ")"
    env_flash = smooth("0", ".09", N) + "*(1-" + smooth(".26", "1", N) + ")"

    OX = "Engine.Owner.SystemXAxis"
    OY = "Engine.Owner.SystemYAxis"
    OZ = "Engine.Owner.SystemZAxis"

    systems = {}

    # =========================================================================
    # SYSTEM 1: NS_AKM_FireLance_LanceTip (5 Emitters — Long-Lingering Embers & Fine Dark Smoke!)
    #   World-space emitters do NOT multiply Update alpha by live User.Intensity, so every emitted
    #   ember/spark/smoke puff completes its full 1.2-2.2 s cool-down naturally even after stopping!
    # =========================================================================
    s1 = create_fl_system(
        "NS_AKM_FireLance_LanceTip", (-260, -220, -200), (220, 220, 220),
        loop_infinite=True, extra_user_floats=[("Overload", 0.0)],
    )
    ol = "saturate(User.Overload)"

    # 1A: HelicalOrbitSparks (Local Space: Ultra-fine 0.30-0.54 cm glittering fire threads hugging cone)
    hx_0  = f"(-10.0 + 16.0 * {SEED})"
    hx_v  = f"(40.0 + 12.0 * {VAR2})"
    hr_n  = f"((2.2 + 1.9 * {VAR}) * (1.0 - 0.80 * {N}) + 0.65 * {N} * {N})"
    hth_w = f"(11.0 + 5.5 * {VAR2} + 4.0 * {ol})"
    hth_n = f"({ANG} + {hth_w} * {N})"
    add_fl_emitter(
        s1, "HelicalOrbitSparks", mats["M_AKM_FireLance_SparkStreak"], "rate",
        f"({inten} > 0.04) ? lerp(14.0, 58.0, {inten}) : 0.0", 0.0, 1.0, True, True,
        {
            "Particles.Lifetime": (FLOAT, f"0.20 + 0.10 * {VAR}"),
            "Particles.Position": (
                POSITION,
                f"float3({hx_0}, (2.2 + 1.9 * {VAR}) * cos({ANG}), (2.2 + 1.9 * {VAR}) * sin({ANG})) * {sc}"
            ),
            "Particles.Velocity": (
                VEC3,
                f"float3({hx_v}, -(2.2 + 1.9 * {VAR}) * {hth_w} * sin({ANG}), (2.2 + 1.9 * {VAR}) * {hth_w} * cos({ANG})) * {sc}"
            ),
            "Particles.SpriteSize": (VEC2, f"float2(0.30 + 0.24 * {VAR}, 4.5 + 5.5 * {VAR2}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, lerp(0.72, 0.94, {ol}), lerp(0.28, 0.68, {ol}), 0.96 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Position": (
                POSITION,
                f"float3({hx_0} + {hx_v} * {N}, {hr_n} * cos({hth_n}), {hr_n} * sin({hth_n})) * {sc}"
            ),
            "Particles.Velocity": (
                VEC3,
                f"float3({hx_v}, -{hr_n} * {hth_w} * sin({hth_n}), {hr_n} * {hth_w} * cos({hth_n})) * {sc}"
            ),
            "Particles.SpriteSize": (VEC2, f"float2(0.30 + 0.24 * {VAR}, (4.5 + 5.5 * {VAR2}) * (1.0 - 0.45 * {N})) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, lerp(0.72, 0.94, {ol}), lerp(0.28, 0.68, {ol}), 0.94 * {env_spark} * {inten})"),
        },
        alignment="VelocityAligned", facing="FaceCamera", pivot_y=0.16, max_dist=3200.0, sort_hint=6, interp_spawn=False,
    )

    # 1B: TrailingEmberSparks (World Space: Razor-fine fast steel sparks streaming back, natural 0.35-0.55 s fade!)
    add_fl_emitter(
        s1, "TrailingEmberSparks", mats["M_AKM_FireLance_SparkStreak"], "rate",
        f"({inten} > 0.05) ? lerp(10.0, 42.0, {inten}) : 0.0", 0.0, 1.0, True, False,
        {
            "Particles.Lifetime": (FLOAT, f"0.35 + 0.20 * {VAR}"),
            "Particles.Position": (
                POSITION,
                f"Engine.Owner.Position + {OX} * (-6.0 + 36.0 * {SEED}) * {sc} "
                f"+ ({OY} * cos({ANG}) + {OZ} * sin({ANG})) * (1.3 + 2.4 * (1.0 - {SEED})) * {sc}"
            ),
            "Particles.Velocity": (
                VEC3,
                f"({OX} * (-125.0 - 195.0 * {VAR2}) "
                f"+ ({OY} * (-sin({ANG})) + {OZ} * cos({ANG})) * (48.0 + 44.0 * {VAR}) "
                f"+ ({OY} * cos({ANG}) + {OZ} * sin({ANG})) * (14.0 + 18.0 * {VAR2})) * {sc}"
            ),
            "Particles.SpriteSize": (VEC2, f"float2(0.32 + 0.26 * {VAR}, 5.5 + 7.0 * {VAR2}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, lerp(0.68, 0.92, {ol}), lerp(0.24, 0.62, {ol}), 0.94)"),
            "Particles.MaterialRandom": (FLOAT, VAR),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * max(0.0, 1.0 - 2.9 * Engine.DeltaTime) + float3(0, 0, -160.0) * Engine.DeltaTime"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(0.32 + 0.26 * {VAR}, (5.5 + 7.0 * {VAR2}) * (1.0 - 0.58 * {N})) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.72, 0.26, 0.94 * {env_spark})"),
        },
        alignment="VelocityAligned", facing="FaceCamera", pivot_y=0.16, max_dist=3200.0, sort_hint=5, interp_spawn=True,
    )

    # 1C: LingeringDriftingEmbers (World Space: Slow-cooling flickering cherry-orange embers lingering 1.15-1.90 s!)
    add_fl_emitter(
        s1, "LingeringDriftingEmbers", mats["M_AKM_FireLance_SparkStreak"], "rate",
        f"({inten} > 0.03) ? lerp(8.0, 22.0, {inten}) : 0.0", 0.0, 1.0, True, False,
        {
            "Particles.Lifetime": (FLOAT, f"1.15 + 0.75 * {VAR2}"),
            "Particles.Position": (
                POSITION,
                f"Engine.Owner.Position + {OX} * (-8.0 + 34.0 * {SEED}) * {sc} "
                f"+ ({OY} * cos({ANG}) + {OZ} * sin({ANG})) * (1.6 + 2.8 * {VAR}) * {sc}"
            ),
            "Particles.Velocity": (
                VEC3,
                f"({OX} * (-18.0 - 38.0 * {VAR}) "
                f"+ ({OY} * (-sin({ANG})) + {OZ} * cos({ANG})) * (14.0 + 18.0 * {VAR2}) "
                f"+ float3(0, 0, 14.0 + 20.0 * {SEED})) * {sc}"
            ),
            "Particles.SpriteSize": (VEC2, f"float2(0.85 + 0.65 * {VAR}, 1.65 + 1.35 * {VAR2}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, "float4(1.0, 0.62, 0.16, 0.94)"),
            "Particles.MaterialRandom": (FLOAT, VAR2),
        },
        {
            "Particles.Velocity": (
                VEC3,
                f"Particles.Velocity * max(0.0, 1.0 - 1.55 * Engine.DeltaTime) "
                f"+ float3(sin({AGE}*4.2+{ANG})*18.0, cos({AGE}*3.7+{ANG})*18.0, 14.0 + 8.0*sin({AGE}*2.8+{SEED}*6.28)) * Engine.DeltaTime"
            ),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(0.85 + 0.65 * {VAR}, 1.65 + 1.35 * {VAR2}) * (1.0 - 0.52 * {N}) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, lerp(0.66, 0.24, {N}), lerp(0.20, 0.03, {N}), 0.94 * {env_ember})"),
        },
        alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=3000.0, sort_hint=5, interp_spawn=True,
    )

    # 1D: MicroFlameWisps (World Space: Velocity-aligned torn flame tongues licking off cone, 0.20-0.34 s)
    add_fl_emitter(
        s1, "MicroFlameWisps", mats["M_AKM_FireLance_FlameWisp"], "rate",
        f"({inten} > 0.10) ? lerp(10.0, 28.0, {inten}) : 0.0", 0.0, 1.0, True, False,
        {
            "Particles.Lifetime": (FLOAT, f"0.20 + 0.14 * {VAR2}"),
            "Particles.Position": (
                POSITION,
                f"Engine.Owner.Position + {OX} * (-6.0 + 34.0 * {SEED}) * {sc} "
                f"+ ({OY} * cos({ANG}) + {OZ} * sin({ANG})) * (1.2 + 1.9 * (1.0 - {SEED})) * {sc}"
            ),
            "Particles.Velocity": (
                VEC3,
                f"({OX} * (-52.0 - 70.0 * {VAR}) "
                f"+ ({OY} * (-sin({ANG})) + {OZ} * cos({ANG})) * (32.0 + 26.0 * {VAR2}) "
                f"+ float3(0, 0, 12.0 + 14.0 * {VAR})) * {sc}"
            ),
            "Particles.SpriteSize": (VEC2, f"float2(1.3 + 0.8 * {VAR}, 4.8 + 4.2 * {VAR2}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, "float4(1.0, 0.66, 0.22, 0.66)"),
            "Particles.MaterialRandom": (FLOAT, VAR2),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * max(0.0, 1.0 - 2.4 * Engine.DeltaTime) + float3(0, 0, 16.0) * Engine.DeltaTime"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2((1.3 + 0.8 * {VAR}) * (1.0 + 0.42 * {N}), (4.8 + 4.2 * {VAR2}) * (1.0 + 0.45 * {N})) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, lerp(0.68, 0.24, {N}), lerp(0.24, 0.04, {N}), 0.64 * {env_wisp})"),
        },
        alignment="VelocityAligned", facing="FaceCamera", pivot_y=0.30, max_dist=2800.0, sort_hint=4, interp_spawn=True,
    )

    # 1E: BarrelVentSmoke (World Space: Delicate curling dark charcoal heat-smoke lingering 1.15-1.90 s — clear of sights!)
    add_fl_emitter(
        s1, "BarrelVentSmoke", mats["M_AKM_FireLance_CarbonSmoke"], "rate",
        f"({inten} > 0.03) ? lerp(4.0, 10.0, {inten}) : 0.0", 0.0, 1.0, True, False,
        {
            "Particles.Lifetime": (FLOAT, f"1.15 + 0.75 * {VAR2}"),
            "Particles.Position": (
                POSITION,
                f"Engine.Owner.Position + {OX} * (-14.0 + 14.0 * {SEED}) * {sc} "
                f"+ {OY} * (({VAR} > 0.5 ? 1.0 : -1.0) * (3.6 + 2.0 * {VAR2})) * {sc} + {OZ} * (-1.4 + 1.8 * {VAR}) * {sc}"
            ),
            "Particles.Velocity": (
                VEC3,
                f"({OX} * (-26.0 - 38.0 * {VAR}) + {OY} * (({SEED} - 0.5) * 24.0) + float3(0, 0, 18.0 + 16.0 * {VAR2})) * {sc}"
            ),
            "Particles.SpriteSize": (VEC2, f"float2(5.5, 5.5) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, "float4(0.32, 0.09, 0.02, 0.34)"),
            "Particles.MaterialRandom": (FLOAT, VAR),
        },
        {
            "Particles.Velocity": (
                VEC3,
                f"Particles.Velocity * max(0.0, 1.0 - 1.45 * Engine.DeltaTime) + float3(sin({AGE}*2.6+{ANG})*10.0, cos({AGE}*2.2+{ANG})*10.0, 16.0) * Engine.DeltaTime"
            ),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0 + {AGE} * (34.0 - 68.0 * {VAR})"),
            "Particles.SpriteSize": (VEC2, f"float2(5.5 + 17.5 * pow({N}, 0.62), 5.5 + 17.5 * pow({N}, 0.62)) * {sc}"),
            "Particles.Color": (COLOR, f"float4(lerp(0.32, 0.015, {smooth('0', '.22', N)}), lerp(0.09, 0.015, {smooth('0', '.22', N)}), 0.015, 0.34 * {env_smoke})"),
        },
        alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=2600.0, sort_hint=2, interp_spawn=True,
    )
    systems["NS_AKM_FireLance_LanceTip"] = save_asset(s1)

    # =========================================================================
    # SYSTEM 2: NS_AKM_FireLance_ChargeWake (One-Shot 3.15s: 9.5 m Corridor Lingering Fire, Embers & Dark Smoke!)
    # =========================================================================
    s2 = create_fl_system(
        "NS_AKM_FireLance_ChargeWake", (-1150, -340, -240), (340, 340, 280),
        loop_infinite=False, extra_user_floats=[("Active", 1.0)],
    )
    act = "User.Active"
    # 2A: IgnitionShockRing (1 subtle optical refractive compression wave)
    add_fl_emitter(
        s2, "IgnitionShockRing", mats["M_AKM_FireLance_ShockRing"], "burst", "1", 0.0, 0.45, False, False,
        {
            "Particles.Lifetime": (FLOAT, "0.24"),
            "Particles.Position": (POSITION, f"Engine.Owner.Position + {OX} * 44.0 * {sc}"),
            "Particles.Velocity": (VEC3, f"{OX} * 145.0 * {sc}"),
            "Particles.SpriteFacing": (VEC3, OX),
            "Particles.SpriteAlignment": (VEC3, OZ),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SpriteSize": (VEC2, f"float2(34.0, 34.0) * {sc}"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.72, 0.30, 0.72 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(34.0 + 195.0 * pow({N}, 0.56), 34.0 + 195.0 * pow({N}, 0.56)) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, lerp(0.72, 0.32, {N}), lerp(0.32, 0.06, {N}), 0.70 * {env_ring} * {inten})"),
        },
        alignment="CustomAlignment", facing="CustomFacingVector", pivot_y=0.5, max_dist=4500.0, sort_hint=6,
    )
    # 2B: SlipstreamStreaks (Turbulent cooling fire trails along 9.5 m corridor, 0.42-0.68 s!)
    add_fl_emitter(
        s2, "SlipstreamStreaks", mats["M_AKM_FireLance_SlipRibbon"], "rate",
        f"(Emitter.Age < 0.48 && {act} > 0.5) ? 56.0 : 0.0", 0.0, 1.30, False, False,
        {
            "Particles.Lifetime": (FLOAT, f"0.42 + 0.26 * {VAR}"),
            "Particles.Position": (
                POSITION,
                f"Engine.Owner.Position + {OX} * (14.0 - 28.0 * {SEED}) * {sc} "
                f"+ {OY} * (cos({ANG}) * (24.0 + 22.0 * {VAR})) * {sc} + {OZ} * (sin({ANG}) * (22.0 + 18.0 * {VAR2})) * {sc}"
            ),
            "Particles.Velocity": (
                VEC3,
                f"({OX} * (-190.0 - 150.0 * {VAR2}) + ({OY} * (-sin({ANG})) + {OZ} * cos({ANG})) * (68.0 + 50.0 * {VAR})) * {sc}"
            ),
            "Particles.SpriteSize": (VEC2, f"float2(4.2 + 2.8 * {VAR}, 58.0 + 40.0 * {VAR2}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.72, 0.28, 0.60 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * max(0.0, 1.0 - 2.2 * Engine.DeltaTime) + float3(0, 0, 16.0) * Engine.DeltaTime"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2((4.2 + 2.8 * {VAR}) * (1.0 - 0.45 * {N}), (58.0 + 40.0 * {VAR2}) * (1.0 + 0.25 * {N})) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, lerp(0.76, 0.28, {N}), lerp(0.32, 0.05, {N}), 0.58 * {env_spark} * {inten})"),
        },
        alignment="VelocityAligned", facing="FaceCamera", pivot_y=0.35, max_dist=4500.0, sort_hint=4, interp_spawn=True,
    )
    # 2C: WakeTungstenSparks (Fast fine steel sparks sheared back, 0.55-0.95 s!)
    add_fl_emitter(
        s2, "WakeTungstenSparks", mats["M_AKM_FireLance_SparkStreak"], "rate",
        f"(Emitter.Age < 0.48 && {act} > 0.5) ? 76.0 : 0.0", 0.0, 1.60, False, False,
        {
            "Particles.Lifetime": (FLOAT, f"0.55 + 0.40 * {VAR}"),
            "Particles.Position": (
                POSITION,
                f"Engine.Owner.Position + {OX} * (-10.0 - 26.0 * {SEED}) * {sc} "
                f"+ {OY} * (({VAR} - 0.5) * 56.0) * {sc} + {OZ} * (({VAR2} - 0.5) * 48.0) * {sc}"
            ),
            "Particles.Velocity": (
                VEC3,
                f"({OX} * (-290.0 - 360.0 * {VAR2}) + ({OY} * (-sin({ANG})) + {OZ} * cos({ANG})) * (110.0 + 90.0 * {SEED}) + float3(0, 0, 50.0 + ({VAR} - 0.5) * 110.0)) * {sc}"
            ),
            "Particles.SpriteSize": (VEC2, f"float2(0.95 + 0.90 * {VAR}, 15.0 + 19.0 * {VAR2}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.84, 0.48, 0.96 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, VAR),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * max(0.0, 1.0 - 2.3 * Engine.DeltaTime) + float3(0, 0, -440.0) * Engine.DeltaTime"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(0.95 + 0.90 * {VAR}, (15.0 + 19.0 * {VAR2}) * (1.0 - 0.58 * {N})) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.84, 0.48, 0.96 * {env_spark} * {inten})"),
        },
        alignment="VelocityAligned", facing="FaceCamera", pivot_y=0.16, max_dist=4500.0, sort_hint=5, interp_spawn=True,
    )
    # 2D: WakeLingeringEmbers (NEW! Slow-drifting flickering cherry embers hanging across 9.5 m corridor for 1.45-2.45 s!)
    add_fl_emitter(
        s2, "WakeLingeringEmbers", mats["M_AKM_FireLance_SparkStreak"], "rate",
        f"(Emitter.Age < 0.50 && {act} > 0.5) ? 52.0 : 0.0", 0.0, 3.05, False, False,
        {
            "Particles.Lifetime": (FLOAT, f"1.45 + 1.00 * {VAR2}"),
            "Particles.Position": (
                POSITION,
                f"Engine.Owner.Position + {OX} * (-16.0 - 24.0 * {SEED}) * {sc} "
                f"+ {OY} * (({VAR} - 0.5) * 62.0) * {sc} + {OZ} * (-18.0 + ({VAR2} - 0.3) * 44.0) * {sc}"
            ),
            "Particles.Velocity": (
                VEC3,
                f"({OX} * (-55.0 - 75.0 * {VAR}) + {OY} * (({SEED} - 0.5) * 64.0) + float3(0, 0, 28.0 + 42.0 * {VAR2})) * {sc}"
            ),
            "Particles.SpriteSize": (VEC2, f"float2(1.45 + 1.25 * {VAR}, 2.6 + 2.2 * {VAR2}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.58, 0.14, 0.94 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, VAR2),
        },
        {
            "Particles.Velocity": (
                VEC3,
                f"Particles.Velocity * max(0.0, 1.0 - 1.35 * Engine.DeltaTime) + float3(sin({AGE}*3.6+{ANG})*26.0, cos({AGE}*3.1+{ANG})*26.0, 18.0) * Engine.DeltaTime"
            ),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(1.45 + 1.25 * {VAR}, 2.6 + 2.2 * {VAR2}) * (1.0 - 0.55 * {N}) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, lerp(0.62, 0.18, {N}), lerp(0.16, 0.02, {N}), 0.92 * {env_ember} * {inten})"),
        },
        alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=4500.0, sort_hint=5, interp_spawn=True,
    )
    # 2E: WakeCarbonSmoke (Torn billowing dark charcoal smoke lingering 1.65-2.75 s along 9.5 m corridor!)
    add_fl_emitter(
        s2, "WakeCarbonSmoke", mats["M_AKM_FireLance_CarbonSmoke"], "rate",
        f"(Emitter.Age < 0.50 && {act} > 0.5) ? 42.0 : 0.0", 0.0, 3.30, False, False,
        {
            "Particles.Lifetime": (FLOAT, f"1.65 + 1.10 * {VAR2}"),
            "Particles.Position": (
                POSITION,
                f"Engine.Owner.Position + {OX} * (-26.0 - 22.0 * {SEED}) * {sc} "
                f"+ {OY} * (({VAR} - 0.5) * 48.0) * {sc} + {OZ} * (-14.0 + ({VAR2} - 0.5) * 34.0) * {sc}"
            ),
            "Particles.Velocity": (
                VEC3,
                f"({OX} * (-85.0 - 95.0 * {VAR}) + {OY} * (({SEED} - 0.5) * 72.0) + float3(0, 0, 22.0 + 34.0 * {VAR2})) * {sc}"
            ),
            "Particles.SpriteSize": (VEC2, f"float2(34.0, 34.0) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.10, 0.32, 0.04, 0.62 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, VAR2),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * max(0.0, 1.0 - 1.55 * Engine.DeltaTime) + float3(0, 0, 18.0) * Engine.DeltaTime"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0 + {AGE} * (32.0 - 64.0 * {VAR})"),
            "Particles.SpriteSize": (VEC2, f"float2(34.0 + 115.0 * pow({N}, 0.54), 34.0 + 115.0 * pow({N}, 0.54)) * {sc}"),
            "Particles.Color": (
                COLOR,
                f"float4(lerp(1.10, 0.015, {smooth('0', '.26', N)}), lerp(0.32, 0.015, {smooth('0', '.26', N)}), 0.015, 0.60 * {env_smoke} * {inten})"
            ),
        },
        alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=4500.0, sort_hint=2, interp_spawn=True,
    )
    systems["NS_AKM_FireLance_ChargeWake"] = save_asset(s2)

    # =========================================================================
    # SYSTEM 3: NS_AKM_FireLance_Afterburner (3P/Horse Twin Thruster — Longer Smoke & Embers!)
    # =========================================================================
    s3 = create_fl_system(
        "NS_AKM_FireLance_Afterburner", (-220, -280, -240), (920, 280, 260),
        loop_infinite=True, extra_user_floats=[("Mounted", 0.0)],
    )
    mnt = "saturate(User.Mounted)"
    side_sign = f"({SEED} > 0.5 ? 1.0 : -1.0)"
    side_off  = f"({side_sign} * lerp(24.0, 46.0, {mnt}))"

    # 3A: TwinJetSparks (World Space — natural 0.42-0.75 s fade independent of live User.Intensity!)
    add_fl_emitter(
        s3, "TwinJetSparks", mats["M_AKM_FireLance_SparkStreak"], "rate",
        f"({inten} > 0.05) ? lerp(22.0, 78.0, {inten}) : 0.0", 0.0, 1.0, True, False,
        {
            "Particles.Lifetime": (FLOAT, f"0.42 + 0.33 * {VAR}"),
            "Particles.Position": (
                POSITION,
                f"Engine.Owner.Position + {OX} * (12.0 + 38.0 * {VAR2}) * {sc} "
                f"+ {OY} * ({side_off} + cos({ANG}) * 7.5) * {sc} + {OZ} * (sin({ANG}) * 7.5) * {sc}"
            ),
            "Particles.Velocity": (
                VEC3,
                f"({OX} * (680.0 + 640.0 * {VAR2}) + ({OY} * (-sin({ANG})) + {OZ} * cos({ANG})) * (150.0 + 115.0 * {VAR}) + {OZ} * (({SEED} - 0.45) * 130.0)) * {sc}"
            ),
            "Particles.SpriteSize": (VEC2, f"float2(1.05 + 1.05 * {VAR}, 18.0 + 24.0 * {VAR2}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, "float4(1.0, 0.84, 0.48, 0.96)"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * max(0.0, 1.0 - 2.4 * Engine.DeltaTime) + float3(0, 0, -400.0) * Engine.DeltaTime"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(1.05 + 1.05 * {VAR}, (18.0 + 24.0 * {VAR2}) * (1.0 - 0.58 * {N})) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.84, 0.48, 0.96 * {env_spark})"),
        },
        alignment="VelocityAligned", facing="FaceCamera", pivot_y=0.14, max_dist=4500.0, sort_hint=5, interp_spawn=True,
    )
    # 3B: AfterburnerSmokePlume (1.35-2.25 s dark charcoal wake!)
    add_fl_emitter(
        s3, "AfterburnerSmokePlume", mats["M_AKM_FireLance_CarbonSmoke"], "rate",
        f"({inten} > 0.05) ? lerp(10.0, 24.0, {inten}) : 0.0", 0.0, 1.0, True, False,
        {
            "Particles.Lifetime": (FLOAT, f"1.35 + 0.90 * {VAR2}"),
            "Particles.Position": (
                POSITION,
                f"Engine.Owner.Position + {OX} * (46.0 + 54.0 * {VAR}) * {sc} "
                f"+ {OY} * ({side_off} + ({VAR2} - 0.5) * 18.0) * {sc} + {OZ} * (({VAR} - 0.5) * 18.0) * {sc}"
            ),
            "Particles.Velocity": (
                VEC3,
                f"({OX} * (210.0 + 210.0 * {VAR}) + {OY} * (({VAR2} - 0.5) * 110.0) + float3(0, 0, 28.0 + 42.0 * {SEED})) * {sc}"
            ),
            "Particles.SpriteSize": (VEC2, f"float2(34.0, 34.0) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, "float4(1.25, 0.38, 0.05, 0.72)"),
            "Particles.MaterialRandom": (FLOAT, VAR),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * max(0.0, 1.0 - 1.8 * Engine.DeltaTime) + float3(0, 0, 26.0) * Engine.DeltaTime"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0 + {AGE} * (38.0 - 76.0 * {VAR})"),
            "Particles.SpriteSize": (VEC2, f"float2(34.0 + 125.0 * pow({N}, 0.54), 34.0 + 125.0 * pow({N}, 0.54)) * {sc}"),
            "Particles.Color": (
                COLOR,
                f"float4(lerp(1.25, 0.015, {smooth('0', '.28', N)}), lerp(0.38, 0.015, {smooth('0', '.28', N)}), 0.015, 0.70 * {env_smoke})"
            ),
        },
        alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=4500.0, sort_hint=2, interp_spawn=True,
    )
    # 3C: NozzleMachRings (Subtle refractive pressure ripples — zero bright hoops!)
    add_fl_emitter(
        s3, "NozzleMachRings", mats["M_AKM_FireLance_ShockRing"], "rate",
        f"({inten} > 0.30) ? 8.0 : 0.0", 0.0, 1.0, True, False,
        {
            "Particles.Lifetime": (FLOAT, f"0.18 + 0.06 * {VAR}"),
            "Particles.Position": (POSITION, f"Engine.Owner.Position + {OX} * 24.0 * {sc} + {OY} * {side_off} * {sc}"),
            "Particles.Velocity": (VEC3, f"{OX} * (380.0 + 150.0 * {VAR}) * {sc}"),
            "Particles.SpriteFacing": (VEC3, OX),
            "Particles.SpriteAlignment": (VEC3, OZ),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SpriteSize": (VEC2, f"float2(24.0, 24.0) * {sc}"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, "float4(1.0, 0.70, 0.28, 0.58)"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(24.0 + 92.0 * pow({N}, 0.58), 24.0 + 92.0 * pow({N}, 0.58)) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, lerp(0.70, 0.30, {N}), lerp(0.28, 0.06, {N}), 0.56 * {env_ring})"),
        },
        alignment="CustomAlignment", facing="CustomFacingVector", pivot_y=0.5, max_dist=4500.0, sort_hint=6,
    )
    # 3D: HorseHoofEmbers (0.85-1.55 s glowing embers!)
    add_fl_emitter(
        s3, "HorseHoofEmbers", mats["M_AKM_FireLance_SparkStreak"], "rate",
        f"({mnt} > 0.5 && {inten} > 0.1) ? 26.0 : 0.0", 0.0, 1.0, True, False,
        {
            "Particles.Lifetime": (FLOAT, f"0.85 + 0.70 * {VAR}"),
            "Particles.Position": (
                POSITION,
                f"Engine.Owner.Position + {OX} * (10.0 + 68.0 * {SEED}) * {sc} + {OY} * (({VAR} - 0.5) * 66.0) * {sc} + float3(0, 0, -76.0) * {sc}"
            ),
            "Particles.Velocity": (
                VEC3,
                f"({OX} * (200.0 + 280.0 * {VAR2}) + {OY} * (({SEED} - 0.5) * 140.0) + float3(0, 0, 110.0 + 145.0 * {VAR})) * {sc}"
            ),
            "Particles.SpriteSize": (VEC2, f"float2(1.2 + 1.1 * {VAR}, 12.0 + 14.0 * {VAR2}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, "float4(1.0, 0.72, 0.28, 0.94)"),
            "Particles.MaterialRandom": (FLOAT, VAR2),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * max(0.0, 1.0 - 1.85 * Engine.DeltaTime) + float3(0, 0, -480.0) * Engine.DeltaTime"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(1.2 + 1.1 * {VAR}, (12.0 + 14.0 * {VAR2}) * (1.0 - 0.62 * {N})) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.70, 0.24, 0.94 * {env_ember})"),
        },
        alignment="VelocityAligned", facing="FaceCamera", pivot_y=0.16, max_dist=4500.0, sort_hint=5, interp_spawn=True,
    )
    systems["NS_AKM_FireLance_Afterburner"] = save_asset(s3)

    # =========================================================================
    # SYSTEM 4: NS_AKM_FireLance_RamImpact (One-Shot 2.50s: Metallic Strike + 2.2s Lingering Embers & Soot!)
    #   Total = 3 + 1 + 56 + 20 + 14 = 94 <= 120 budget!
    # =========================================================================
    s4 = create_fl_system("NS_AKM_FireLance_RamImpact", (-280, -300, -240), (380, 300, 280), loop_infinite=False)
    add_fl_emitter(
        s4, "ImpactFlashCore", mats["M_AKM_FireLance_ImpactFlash"], "burst", "3", 0.0, 0.32, False, True,
        {
            "Particles.Lifetime": (FLOAT, f"0.11 + 0.05 * {SEED}"),
            "Particles.Position": (POSITION, f"float3(6.0 * {SEED}, 0, 0) * {sc}"),
            "Particles.Velocity": (VEC3, "float3(0,0,0)"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 180.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SpriteSize": (VEC2, f"float2(58.0, 58.0) * {sc}"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.94, 0.78, 1.0 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.SpriteSize": (VEC2, f"float2(58.0 + 115.0 * pow({N}, 0.46), 58.0 + 115.0 * pow({N}, 0.46)) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, lerp(0.94, 0.52, {N}), lerp(0.78, 0.16, {N}), 1.0 * {env_flash} * {inten})"),
        },
        alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=4500.0, sort_hint=7,
    )
    add_fl_emitter(
        s4, "ImpactShockRings", mats["M_AKM_FireLance_ShockRing"], "burst", "1", 0.0, 0.45, False, True,
        {
            "Particles.Lifetime": (FLOAT, "0.22"),
            "Particles.Position": (POSITION, f"float3(10.0, 0, 0) * {sc}"),
            "Particles.Velocity": (VEC3, f"float3(48.0, 0, 0) * {sc}"),
            "Particles.SpriteFacing": (VEC3, "float3(1, 0, 0)"),
            "Particles.SpriteAlignment": (VEC3, "float3(0, 0, 1)"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SpriteSize": (VEC2, f"float2(28.0, 28.0) * {sc}"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.78, 0.40, 0.76 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(28.0 + 195.0 * pow({N}, 0.54), 28.0 + 195.0 * pow({N}, 0.54)) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, lerp(0.78, 0.36, {N}), lerp(0.40, 0.08, {N}), 0.74 * {env_ring} * {inten})"),
        },
        alignment="CustomAlignment", facing="CustomFacingVector", pivot_y=0.5, max_dist=4500.0, sort_hint=6,
    )
    hemi_x = f"(0.15 + 0.85 * pow({SEED}, 0.65))"
    rad_r  = f"sqrt(max(0.01, 1.0 - {hemi_x}*{hemi_x}))"
    dir_r  = f"normalize(float3({hemi_x}, cos({ANG})*{rad_r}, sin({ANG})*{rad_r} + 0.18))"
    spd_r  = f"(400.0 + 820.0 * pow({VAR2}, 0.72)) * {sc}"
    add_fl_emitter(
        s4, "BallisticSteelSparks", mats["M_AKM_FireLance_SparkStreak"], "burst", "56", 0.0, 1.10, False, True,
        {
            "Particles.Lifetime": (FLOAT, f"0.38 + 0.47 * {VAR}"),
            "Particles.Position": (POSITION, f"float3(4.0 * {SEED}, ({VAR}-0.5)*14.0, ({VAR2}-0.5)*14.0) * {sc}"),
            "Particles.Velocity": (VEC3, f"{dir_r} * {spd_r}"),
            "Particles.SpriteSize": (VEC2, f"float2(0.90 + 0.90 * {VAR}, 15.0 + 24.0 * {VAR2}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.88, 0.62, 0.98 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * max(0.0, 1.0 - 2.4 * Engine.DeltaTime) + float3(0, 0, -860.0) * Engine.DeltaTime"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(0.90 + 0.90 * {VAR}, (15.0 + 24.0 * {VAR2}) * (1.0 - 0.58 * {N})) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.88, 0.62, 0.98 * {env_spark} * {inten})"),
        },
        alignment="VelocityAligned", facing="FaceCamera", pivot_y=0.14, max_dist=4500.0, sort_hint=5,
    )
    add_fl_emitter(
        s4, "ImpactLingeringEmbers", mats["M_AKM_FireLance_SparkStreak"], "burst", "20", 0.02, 2.40, False, True,
        {
            "Particles.Lifetime": (FLOAT, f"1.35 + 0.90 * {VAR}"),
            "Particles.Position": (POSITION, f"float3(6.0 + 18.0*{SEED}, cos({ANG})*22.0*{VAR}, sin({ANG})*22.0*{VAR2}) * {sc}"),
            "Particles.Velocity": (VEC3, f"({dir_r} * (95.0 + 150.0 * {VAR2}) + float3(0, 0, 55.0 + 65.0 * {VAR})) * {sc}"),
            "Particles.SpriteSize": (VEC2, f"float2(1.5 + 1.3 * {VAR}, 2.8 + 2.4 * {VAR2}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.58, 0.14, 0.94 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, VAR2),
        },
        {
            "Particles.Velocity": (
                VEC3,
                f"Particles.Velocity * max(0.0, 1.0 - 1.5 * Engine.DeltaTime) + float3(sin({AGE}*3.8+{ANG})*24.0, cos({AGE}*3.2+{ANG})*24.0, -45.0) * Engine.DeltaTime"
            ),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(1.5 + 1.3 * {VAR}, 2.8 + 2.4 * {VAR2}) * (1.0 - 0.56 * {N}) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, lerp(0.62, 0.16, {N}), lerp(0.16, 0.02, {N}), 0.92 * {env_ember} * {inten})"),
        },
        alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=4500.0, sort_hint=5,
    )
    add_fl_emitter(
        s4, "ImpactCarbonSmoke", mats["M_AKM_FireLance_CarbonSmoke"], "burst", "14", 0.01, 2.45, False, True,
        {
            "Particles.Lifetime": (FLOAT, f"1.35 + 0.85 * {VAR2}"),
            "Particles.Position": (POSITION, f"float3(8.0 + 20.0*{SEED}, cos({ANG})*18.0*{VAR}, sin({ANG})*18.0*{VAR}) * {sc}"),
            "Particles.Velocity": (VEC3, f"({dir_r} * (95.0 + 160.0 * {VAR}) + float3(0, 0, 32.0)) * {sc}"),
            "Particles.SpriteSize": (VEC2, f"float2(34.0, 34.0) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.30, 0.40, 0.05, 0.76 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, VAR),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * max(0.0, 1.0 - 2.1 * Engine.DeltaTime) + float3(0, 0, 26.0) * Engine.DeltaTime"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0 + {AGE} * (30.0 - 60.0 * {VAR})"),
            "Particles.SpriteSize": (VEC2, f"float2(34.0 + 122.0 * pow({N}, 0.50), 34.0 + 122.0 * pow({N}, 0.50)) * {sc}"),
            "Particles.Color": (
                COLOR,
                f"float4(lerp(1.30, 0.015, {smooth('0', '.24', N)}), lerp(0.40, 0.015, {smooth('0', '.24', N)}), 0.015, 0.74 * {env_smoke} * {inten})"
            ),
        },
        alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=4500.0, sort_hint=2,
    )
    systems["NS_AKM_FireLance_RamImpact"] = save_asset(s4)

    # =========================================================================
    # SYSTEM 5: NS_AKM_FireLance_Breakthrough (One-Shot 3.30s: Realistic 4 m Thermite Eruption + 3s Ash/Smoke!)
    #   ZERO bright gamey hoops (only 1 ultra-subtle optical compression wave)!
    #   Total burst particles = 3 + 1 + 62 + 20 + 24 = 110 <= 120 budget!
    # =========================================================================
    s5 = create_fl_system("NS_AKM_FireLance_Breakthrough", (-140, -380, -260), (580, 380, 320), loop_infinite=False)
    add_fl_emitter(
        s5, "ExitFlashNucleus", mats["M_AKM_FireLance_ImpactFlash"], "burst", "3", 0.0, 0.38, False, True,
        {
            "Particles.Lifetime": (FLOAT, f"0.13 + 0.06 * {SEED}"),
            "Particles.Position": (POSITION, f"float3(12.0 + 14.0 * {SEED}, 0, 0) * {sc}"),
            "Particles.Velocity": (VEC3, f"float3(160.0 * {SEED}, 0, 0) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 180.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SpriteSize": (VEC2, f"float2(64.0, 64.0) * {sc}"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.92, 0.74, 1.0 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(64.0 + 125.0 * pow({N}, 0.48), 64.0 + 125.0 * pow({N}, 0.48)) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, lerp(0.92, 0.46, {N}), lerp(0.74, 0.12, {N}), 1.0 * {env_flash} * {inten})"),
        },
        alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=4500.0, sort_hint=7,
    )
    # 5B: ExitShockwaveRings (Fleeting 0.11 s optical supersonic air-compression ripple right at exit wound — ZERO lingering hoops!)
    add_fl_emitter(
        s5, "ExitShockwaveRings", mats["M_AKM_FireLance_ShockRing"], "burst", "1", 0.0, 0.25, False, True,
        {
            "Particles.Lifetime": (FLOAT, "0.11"),
            "Particles.Position": (POSITION, f"float3(18.0, 0, 0) * {sc}"),
            "Particles.Velocity": (VEC3, f"float3(220.0, 0, 0) * {sc}"),
            "Particles.SpriteFacing": (VEC3, "float3(1, 0, 0)"),
            "Particles.SpriteAlignment": (VEC3, "float3(0, 0, 1)"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SpriteSize": (VEC2, f"float2(18.0, 18.0) * {sc}"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(0.75, 0.48, 0.18, 0.42 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * max(0.0, 1.0 - 2.6 * Engine.DeltaTime)"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(18.0 + 92.0 * pow({N}, 0.56), 18.0 + 92.0 * pow({N}, 0.56)) * {sc}"),
            "Particles.Color": (COLOR, f"float4(0.75, lerp(0.48, 0.18, {N}), lerp(0.18, 0.04, {N}), 0.40 * {env_ring} * {inten})"),
        },
        alignment="CustomAlignment", facing="CustomFacingVector", pivot_y=0.5, max_dist=4500.0, sort_hint=6,
    )
    # 5C: MoltenSlagCone (56 fine swirling-to-spreading molten thermite slag streaks, 0.58-1.25 s!)
    cone_tan = f"(0.06 + 0.44 * pow({VAR}, 0.76))"
    dir_slag = f"normalize(float3(1.0, cos({ANG}) * {cone_tan} - sin({ANG}) * 0.22, sin({ANG}) * {cone_tan} + cos({ANG}) * 0.22))"
    spd_slag = f"(760.0 + 1150.0 * pow({VAR2}, 0.75)) * {sc}"
    add_fl_emitter(
        s5, "MoltenSlagCone", mats["M_AKM_FireLance_SparkStreak"], "burst", "56", 0.0, 1.45, False, True,
        {
            "Particles.Lifetime": (FLOAT, f"0.58 + 0.67 * {VAR}"),
            "Particles.Position": (POSITION, f"float3(10.0 + 28.0 * {SEED}, cos({ANG}) * 10.0, sin({ANG}) * 10.0) * {sc}"),
            "Particles.Velocity": (VEC3, f"{dir_slag} * {spd_slag}"),
            "Particles.SpriteSize": (VEC2, f"float2(1.10 + 1.10 * {VAR}, 22.0 + 34.0 * {VAR2}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.84, 0.50, 1.0 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Velocity": (
                VEC3,
                "Particles.Velocity * max(0.0, 1.0 - 2.1 * Engine.DeltaTime) "
                "+ float3(0, -Particles.Velocity.z * 1.6, Particles.Velocity.y * 1.6 - 480.0) * Engine.DeltaTime"
            ),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(1.10 + 1.10 * {VAR}, (22.0 + 34.0 * {VAR2}) * (1.0 - 0.62 * {N})) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.84, 0.50, 1.0 * {env_spark} * {inten})"),
        },
        alignment="VelocityAligned", facing="FaceCamera", pivot_y=0.14, max_dist=4500.0, sort_hint=5,
    )
    # 5D: ThermobaricDarkSmoke (26 cohesive shredded dark charcoal smoke plumes hugging jet, lingering 1.85-2.95 s!)
    smk_x0  = f"(28.0 + 245.0 * pow({SEED}, 0.85))"
    smk_rad = f"(8.0 + 34.0 * {SEED})"
    add_fl_emitter(
        s5, "ThermobaricDarkSmoke", mats["M_AKM_FireLance_CarbonSmoke"], "burst", "26", 0.01, 3.20, False, True,
        {
            "Particles.Lifetime": (FLOAT, f"1.85 + 1.10 * {VAR2}"),
            "Particles.Position": (POSITION, f"float3({smk_x0}, cos({ANG}) * {smk_rad}, sin({ANG}) * {smk_rad}) * {sc}"),
            "Particles.Velocity": (
                VEC3,
                f"float3(165.0 + 280.0 * (1.0 - {SEED} * 0.45), cos({ANG}) * (36.0 + 62.0 * {VAR}), sin({ANG}) * (36.0 + 58.0 * {VAR}) + 28.0) * {sc}"
            ),
            "Particles.SpriteSize": (VEC2, f"float2(30.0, 30.0) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(0.55, 0.14, 0.015, 0.82 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, VAR),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * max(0.0, 1.0 - 2.0 * Engine.DeltaTime) + float3(0, 0, 26.0) * Engine.DeltaTime"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0 + {AGE} * (28.0 - 56.0 * {VAR})"),
            "Particles.SpriteSize": (VEC2, f"float2(30.0 + 112.0 * pow({N}, 0.54), 30.0 + 112.0 * pow({N}, 0.54)) * {sc}"),
            "Particles.Color": (
                COLOR,
                f"float4(lerp(0.55, 0.015, {smooth('0', '.16', N)}), lerp(0.14, 0.015, {smooth('0', '.16', N)}), 0.015, 0.80 * {env_smoke} * {inten})"
            ),
        },
        alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=4500.0, sort_hint=2,
    )
    # 5E: FloatingAshEmbers (28 slow-drifting crisp glowing cherry embers lingering 1.95-3.25 s!)
    add_fl_emitter(
        s5, "FloatingAshEmbers", mats["M_AKM_FireLance_SparkStreak"], "burst", "28", 0.04, 3.45, False, True,
        {
            "Particles.Lifetime": (FLOAT, f"1.95 + 1.30 * {VAR}"),
            "Particles.Position": (POSITION, f"float3(32.0 + 335.0 * {SEED}, cos({ANG}) * (18.0 + 62.0 * {VAR}), sin({ANG}) * (16.0 + 54.0 * {VAR2})) * {sc}"),
            "Particles.Velocity": (VEC3, f"float3(48.0 + 74.0 * {VAR2}, cos({ANG}) * 32.0, 38.0 + 64.0 * {VAR}) * {sc}"),
            "Particles.SpriteSize": (VEC2, f"float2(2.6 + 2.2 * {VAR}, 4.6 + 3.4 * {VAR2}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.62, 0.16, 0.98 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, VAR2),
        },
        {
            "Particles.Velocity": (VEC3, f"Particles.Velocity * max(0.0, 1.0 - 1.05 * Engine.DeltaTime) + float3(sin({AGE}*3.2+{ANG})*24.0, cos({AGE}*2.8+{ANG})*24.0, 18.0) * Engine.DeltaTime"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(2.6 + 2.2 * {VAR}, 4.6 + 3.4 * {VAR2}) * (1.0 - 0.52 * {N}) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, lerp(0.64, 0.20, {N}), lerp(0.18, 0.03, {N}), 0.96 * {env_ember} * {inten})"),
        },
        alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=4500.0, sort_hint=4,
    )
    systems["NS_AKM_FireLance_Breakthrough"] = save_asset(s5)

    return systems


def main():
    for old_name in (
        "NS_AKM_FireLance_LanceTip",
        "NS_AKM_FireLance_ChargeWake",
        "NS_AKM_FireLance_Afterburner",
        "NS_AKM_FireLance_RamImpact",
        "NS_AKM_FireLance_Breakthrough",
        "SM_AKM_FireLance_MachCone",
        "SM_AKM_FireLance_RefractSheath",
        "SM_AKM_FireLance_JetPlume",
        "SM_AKM_FireLance_Breakthrough",
    ):
        ap = f"{DEST}/{old_name}"
        if EAL.does_asset_exist(ap):
            EAL.delete_asset(ap)
    u.SystemLibrary.collect_garbage()

    spiral_mask_tex = import_spiral_mask_texture()
    mats, mat_stats = build_all_materials(spiral_mask_tex)
    mesh_stats = import_vfx_static_meshes(mats)
    ns_map = build_all_niagara_systems(mats)

    receipt = {
        "version": "SpiralFlameV4_20261227",
        "dest": DEST,
        "texture": {
            "path": spiral_mask_tex.get_path_name(),
            "size": [int(spiral_mask_tex.blueprint_get_size_x()), int(spiral_mask_tex.blueprint_get_size_y())],
            "srgb": bool(spiral_mask_tex.get_editor_property("srgb")),
            "never_stream": bool(spiral_mask_tex.get_editor_property("never_stream")),
        },
        "reused_resident_textures": [TEX_NOISE_01, TEX_NOISE_04, TEX_NOISE_07, TEX_SMOKE_01],
        "materials": mat_stats,
        "meshes": mesh_stats,
        "niagara_systems": {
            k: {"path": v.get_path_name(), "emitters": emitters(v), "compiled": True}
            for k, v in ns_map.items()
        },
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log("[FL-SPIRAL-V4] STEP2_ALL_PASS: " + json.dumps(receipt))


if __name__ == "__main__":
    main()
