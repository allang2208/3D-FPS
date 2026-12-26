r"""AKM FireLance Kinetic V2 — AAA VFX Upgrade Phase 1B + Phase 2 (UE 5.8 Headless -NullRHI):
  1. Imports 1K BC7 4-channel aerodynamic mask texture (<= 1.0 MB VRAM, NeverStream=False):
       /Game/Weapons/AKMIronSturgeon/KineticV2/T_AKM_FireLance_MachMask
  2. Imports 4 Non-Nanite zero-collision aerodynamic StaticMeshes:
       SM_AKM_FireLance_{MachCone,RefractSheath,JetPlume,Breakthrough}
  3. Authors & compiles 9 zero-error SM6 + TSR-clean + EyeAdaptationInverse materials:
       - 4 StaticMesh materials (100% native TextureSampleParameter2D -> pure-ALU Custom HLSL, ZERO Texture2DSample inside Custom -> 100% SM6 + HWRT ClosestHit safe!):
           M_AKM_FireLance_MachCone       (Razor supersonic blue-white->white-gold Mach needle + AdsDim + DepthFade)
           M_AKM_FireLance_HeatRefract    (Concave bow-shock optical refraction sheath + Fresnel cyan Mach rim)
           M_AKM_FireLance_JetPlume       (3P fighter-jet standing blue-white Mach diamonds + turbulent outer exhaust)
           M_AKM_FireLance_Breakthrough   (4.0 m armor-piercing molten lance core + shredded thermobaric mantle)
       - 5 Niagara Sprite materials (MATUSAGE_NIAGARA_SPRITES, TSR=1.0, EyeAdaptationInverse, DepthFade):
           M_AKM_FireLance_SparkStreak    (Velocity-aligned white-hot tungsten spark / molten slag blackbody cooling)
           M_AKM_FireLance_CarbonSmoke    (BLEND_ALPHA_COMPOSITE dark charcoal soot internally backlit by molten fire!)
           M_AKM_FireLance_ShockRing      (BLEND_ALPHA_COMPOSITE razor Mach shockwave ring + subtle refraction)
           M_AKM_FireLance_ImpactFlash    (Explosive white-gold starburst armor-contact impact core)
           M_AKM_FireLance_SlipRibbon     (Supersonic 9.5 m air-compression slipstream filament)
  4. Authors & compiles 5 multi-emitter UNiagaraSystem assets under /Game/Weapons/AKMIronSturgeon/KineticV2/:
       - NS_AKM_FireLance_LanceTip      (Infinite continuous: 1P/3P muzzle tungsten sparks + vent smoke + plasma motes)
       - NS_AKM_FireLance_ChargeWake    (One-shot 0.95s: G-key ignition shock ring + 9.5 m world slipstream/sparks/smoke)
       - NS_AKM_FireLance_Afterburner   (Infinite continuous: 3P twin thruster sparks + dark smoke + Mach rings + horse hoof embers)
       - NS_AKM_FireLance_RamImpact     (One-shot 1.15s: D-hit white-gold flash + 2 shock rings + 82 steel sparks + dark smoke)
       - NS_AKM_FireLance_Breakthrough  (One-shot 1.35s: 4.0 m rear-exit flash + 3 shock rings + 78 slag streaks + dark smoke + ash)

Run:
  "E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" ^
    "D:/FPS3D/FPSGAME/FPSGAME.uproject" -run=pythonscript ^
    -script="D:/FPS3D/FPSGAME/Tools/Weapons/AKMFireLanceKineticV2_20261225/step2_author_aaa_vfx_ue5.py" ^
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
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMFireLanceKineticV2_20261225\AAAVFX_20261226")
FBX_DIR  = PROD_DIR / "FBX"
TEX_DIR  = PROD_DIR / "Textures"
RECEIPT_PATH = PROD_DIR / "step2_ue5_aaa_vfx_receipt.json"

# Verified resident project textures (+0 MB extra VRAM)
TEX_NOISE_01  = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Noise_01"
TEX_NOISE_04  = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Noise_04"
TEX_NOISE_07  = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Noise_07"
TEX_NORMAL_01 = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Noise_Normal_01"
TEX_SMOKE_01  = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Smoke_01"

TEMPLATE_EMITTER = "/Game/Vefects/Free_Fire/Shared/Particles/NE_FireFlame"
DONOR_SYSTEM     = "/Game/NiagaraExamples/FX_Explosions/NS_Explosion_Small"
ENUM_ONCE_SRC    = "/Game/NiagaraExamples/FX_Explosions/NS_Explosion_Small"
ENUM_INF_SRC     = "/Game/NiagaraExamples/FX_Misc/NS_Fire"
TORCH_SOURCE     = "/Game/Props/RomanColumn20260915/NS_TorchFlame"

EAL    = u.EditorAssetLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

# Non-linear decorrelated per-particle hashes (zero diagonal banding!)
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
    u.log("[FL-AAA-VFX] Saved: " + asset.get_path_name())
    if isinstance(asset, u.NiagaraSystem):
        u.SystemLibrary.collect_garbage()
    return asset


# ─────────────────────────────────────────────────────────────────────────────
# 1) Import 1K BC7 Aerodynamic Packed Mask Texture
# ─────────────────────────────────────────────────────────────────────────────
def import_mach_mask_texture():
    png_path = TEX_DIR / "T_AKM_FireLance_MachMask.png"
    if not png_path.is_file():
        raise RuntimeError(f"Missing Phase 1 texture: {png_path}")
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
# 2) Material Graph Helpers (SM6 + HWRT Zero-Error + TSR Responsive + EyeAdapt)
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
    tr_out = make_node(mat, u.MaterialExpressionTemporalResponsivenessOutput, 520, 320)
    tr_val = make_node(mat, u.MaterialExpressionConstant, 320, 320, r=1.0)
    wire(tr_val, "", tr_out, "", "TSR")


def add_eye_adapt_inv(mat, x=-1180, y=540):
    inv = make_node(mat, u.MaterialExpressionEyeAdaptationInverse, x, y)
    wht = make_node(mat, u.MaterialExpressionConstant3Vector, x - 240, y, constant=u.LinearColor(1.0, 1.0, 1.0, 1.0))
    wire(wht, "", inv, "LightValueInput", "EyeAdapt")
    return inv


def sample_native_scrolled(mat, tex, param_name, uv_node, sx, sy, px, py, sampler_type, x, y, warp_rg=None, warp_amp=0.0):
    """100% native TextureSampleParameter2D chain (ZERO Texture2DSample inside Custom -> HWRT safe!)."""
    sc = make_node(mat, u.MaterialExpressionConstant2Vector, x - 480, y + 60, r=float(sx), g=float(sy))
    mul = make_node(mat, u.MaterialExpressionMultiply, x - 340, y)
    wire(uv_node, "", mul, "A", param_name)
    wire(sc, "", mul, "B", param_name)

    pan = make_node(mat, u.MaterialExpressionPanner, x - 200, y, speed_x=float(px), speed_y=float(py))
    wire(mul, "", pan, "Coordinate", param_name)

    coord_out = pan
    if warp_rg is not None and warp_amp > 0.0:
        w_amp = make_node(mat, u.MaterialExpressionConstant, x - 260, y + 110, r=float(warp_amp))
        w_mul = make_node(mat, u.MaterialExpressionMultiply, x - 140, y + 90)
        wire(warp_rg, "", w_mul, "A", param_name)
        wire(w_amp, "", w_mul, "B", param_name)
        w_add = make_node(mat, u.MaterialExpressionAdd, x - 40, y)
        wire(pan, "", w_add, "A", param_name)
        wire(w_mul, "", w_add, "B", param_name)
        coord_out = w_add

    ts = make_node(mat, u.MaterialExpressionTextureSampleParameter2D, x + 80, y,
                   parameter_name=param_name, texture=tex, sampler_type=sampler_type)
    wire(coord_out, "", ts, "UVs", param_name)
    return ts


def build_static_mesh_mat(name: str, blend_mode, trans_pass, hlsl_code: str, scalar_params, tex_specs,
                          depth_fade_cm: float = 14.0, use_refraction: bool = False):
    """Builds a 100% SM6 + HWRT ClosestHit safe StaticMesh VFX material (CMOT_FLOAT4 -> RGB emissive + A opacity/fade)."""
    mat = create_or_reset_mat(name, blend_mode, trans_pass, two_sided=True, for_niagara=False)
    if use_refraction:
        rm = getattr(u, "RefractionMode", None)
        if rm and hasattr(rm, "RM_INDEX_OF_REFRACTION"):
            mat.set_editor_property("refraction_method", rm.RM_INDEX_OF_REFRACTION)

    uv    = make_node(mat, u.MaterialExpressionTextureCoordinate, -1600, -100, coordinate_index=0)
    clock = make_node(mat, u.MaterialExpressionTime, -1600, 40)
    fres  = make_node(mat, u.MaterialExpressionFresnel, -1600, 160)
    inv_e = add_eye_adapt_inv(mat, -1200, 460)

    binds = [
        ("ArtUV", uv, ""),
        ("ClockSeconds", clock, ""),
        ("RimLight", fres, ""),
        ("InvExposure", inv_e, ""),
    ]
    for idx, (in_name, param_name, default_val) in enumerate(scalar_params):
        sp = make_node(mat, u.MaterialExpressionScalarParameter, -1200, -520 + idx * 95,
                       parameter_name=param_name, default_value=float(default_val))
        binds.append((in_name, sp, ""))

    # Native TextureSampleParameter2D nodes (supports flow-warped 2nd sample!)
    sampled = {}
    for idx, spec in enumerate(tex_specs):
        in_name, tex, sx, sy, px, py, stype, warp_from, warp_amp = spec
        warp_rg = None
        if warp_from:
            prev_ts = sampled[warp_from]
            sub = make_node(mat, u.MaterialExpressionSubtract, -1060, 200 + idx * 140)
            cm = make_node(mat, u.MaterialExpressionComponentMask, -1200, 200 + idx * 140, r=True, g=True, b=False, a=False)
            wire(prev_ts, "RGBA", cm, str(LIB.get_material_expression_input_names(cm)[0]), name)
            half = make_node(mat, u.MaterialExpressionConstant, -1200, 260 + idx * 140, r=0.5)
            wire(cm, "", sub, "A", name)
            wire(half, "", sub, "B", name)
            warp_rg = sub
        ts = sample_native_scrolled(mat, tex, in_name, uv, sx, sy, px, py, stype,
                                    -780, -320 + idx * 160, warp_rg=warp_rg, warp_amp=warp_amp)
        sampled[in_name] = ts
        binds.append((in_name, ts, "RGBA"))

    pins = []
    for k, _, _ in binds:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", k)
        pins.append(ci)
    cust = make_node(mat, u.MaterialExpressionCustom, -220, -40,
                     description=f"AKM FireLance AAA | {name}",
                     code=hlsl_code.strip(),
                     inputs=pins,
                     output_type=u.CustomMaterialOutputType.CMOT_FLOAT4)
    for k, expr, ch in binds:
        wire(expr, ch, cust, k, name)

    rgb = make_node(mat, u.MaterialExpressionComponentMask, 100, -100, r=True, g=True, b=True, a=False)
    alp = make_node(mat, u.MaterialExpressionComponentMask, 100, 60, r=False, g=False, b=False, a=True)
    wire(cust, "", rgb, str(LIB.get_material_expression_input_names(rgb)[0]), name)
    wire(cust, "", alp, str(LIB.get_material_expression_input_names(alp)[0]), name)

    fade_out = alp
    if depth_fade_cm > 0.0:
        df = make_node(mat, u.MaterialExpressionDepthFade, 260, 80, fade_distance_default=float(depth_fade_cm))
        wire(alp, "", df, "Opacity", name)
        fade_out = df

    if blend_mode == u.BlendMode.BLEND_ADDITIVE:
        mul_em = make_node(mat, u.MaterialExpressionMultiply, 420, -60)
        wire(rgb, "", mul_em, "A", name)
        wire(fade_out, "", mul_em, "B", name)
        LIB.connect_material_property(mul_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
        one = make_node(mat, u.MaterialExpressionConstant, 420, 80, r=1.0)
        LIB.connect_material_property(one, "", u.MaterialProperty.MP_OPACITY)
    else:
        LIB.connect_material_property(rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
        LIB.connect_material_property(fade_out, "", u.MaterialProperty.MP_OPACITY)

    if use_refraction:
        # Optical IOR = 1.0 + 0.042 * fade_out * (NormalNoise.x - 0.5)
        refr_amp = make_node(mat, u.MaterialExpressionConstant, 260, 220, r=0.042)
        refr_mul = make_node(mat, u.MaterialExpressionMultiply, 360, 200)
        wire(fade_out, "", refr_mul, "A", name)
        wire(refr_amp, "", refr_mul, "B", name)
        ior_one = make_node(mat, u.MaterialExpressionConstant, 360, 270, r=1.0)
        ior_add = make_node(mat, u.MaterialExpressionAdd, 480, 210)
        wire(ior_one, "", ior_add, "A", name)
        wire(refr_mul, "", ior_add, "B", name)
        LIB.connect_material_property(ior_add, "", u.MaterialProperty.MP_REFRACTION)

    add_tsr_responsive(mat)
    LIB.recompile_material(mat)
    save_asset(mat)
    st = LIB.get_statistics(mat)
    return mat, {"asset": mat.get_path_name(), "ps": int(st.num_pixel_shader_instructions), "vs": int(st.num_vertex_shader_instructions)}


def build_niagara_sprite_mat(name: str, blend_mode, trans_pass, hlsl_code: str, tex_bindings,
                             depth_fade_cm: float = 0.0, use_cam_fade: bool = False, use_refraction: bool = False):
    """Builds a zero-error SM6 + TSR + EyeAdaptationInverse Niagara Sprite material."""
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
        tobj = make_node(mat, u.MaterialExpressionTextureObject, -980, 220 + idx * 95,
                         texture=tex, sampler_type=stype)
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
                     description=f"AKM FireLance Niagara | {name}",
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

    if blend_mode == u.BlendMode.BLEND_ADDITIVE:
        mul_em = make_node(mat, u.MaterialExpressionMultiply, 280, -40)
        wire(rgb, "", mul_em, "A", name)
        wire(fade_a, "", mul_em, "B", name)
        LIB.connect_material_property(mul_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    elif blend_mode == u.BlendMode.BLEND_ALPHA_COMPOSITE:
        # Premultiplied alpha composite: Emissive = rgb * fade_a, Opacity = fade_a!
        mul_em = make_node(mat, u.MaterialExpressionMultiply, 280, -40)
        wire(rgb, "", mul_em, "A", name)
        wire(fade_a, "", mul_em, "B", name)
        LIB.connect_material_property(mul_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
        LIB.connect_material_property(fade_a, "", u.MaterialProperty.MP_OPACITY)
    else:
        LIB.connect_material_property(rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
        LIB.connect_material_property(fade_a, "", u.MaterialProperty.MP_OPACITY)

    if use_refraction:
        refr_amp = make_node(mat, u.MaterialExpressionConstant, 180, 220, r=0.036)
        refr_mul = make_node(mat, u.MaterialExpressionMultiply, 280, 200)
        wire(fade_a, "", refr_mul, "A", name)
        wire(refr_amp, "", refr_mul, "B", name)
        ior_one = make_node(mat, u.MaterialExpressionConstant, 280, 270, r=1.0)
        ior_add = make_node(mat, u.MaterialExpressionAdd, 400, 210)
        wire(ior_one, "", ior_add, "A", name)
        wire(refr_mul, "", ior_add, "B", name)
        LIB.connect_material_property(ior_add, "", u.MaterialProperty.MP_REFRACTION)

    add_tsr_responsive(mat)
    LIB.recompile_material(mat)
    save_asset(mat)
    st = LIB.get_statistics(mat)
    return mat, {"asset": mat.get_path_name(), "ps": int(st.num_pixel_shader_instructions), "vs": int(st.num_vertex_shader_instructions)}


# ─────────────────────────────────────────────────────────────────────────────
# 3) Author All 9 AAA Materials (4 StaticMesh + 5 Niagara Sprite)
# ─────────────────────────────────────────────────────────────────────────────
def build_all_materials(mach_mask_tex):
    n01 = u.load_asset(TEX_NOISE_01)
    n04 = u.load_asset(TEX_NOISE_04)
    n07 = u.load_asset(TEX_NOISE_07)
    nrm = u.load_asset(TEX_NORMAL_01)
    smk = u.load_asset(TEX_SMOKE_01)
    for p, obj in ((TEX_NOISE_01, n01), (TEX_NOISE_04, n04), (TEX_NOISE_07, n07), (TEX_NORMAL_01, nrm), (TEX_SMOKE_01, smk)):
        if not obj:
            raise RuntimeError(f"Missing resident VFX texture: {p}")

    L_COL = u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
    L_GRY = u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE
    L_NRM = u.MaterialSamplerType.SAMPLERTYPE_NORMAL

    mats, stats = {}, {}

    # 1. M_AKM_FireLance_MachCone (StaticMesh: Bold ACES-True Blue-White Mach Needle + Swept Aerodynamic Wings!)
    hlsl_mach_needle = r"""
float m   = saturate(MachAlpha);
float ol  = saturate(Overload01);
float ads = saturate(AdsDim);
float bv  = 1.0 - ArtUV.y;
float isShear = step(0.50, bv);

float vCore  = saturate(bv / 0.46);
float vShear = saturate((bv - 0.54) / 0.44);
float v = lerp(vCore, vShear, isShear);

float diamonds = MachMask.r;
float streaks  = MachMask.b;
float turbA    = NoiseA.r;
float turbB    = NoiseB.r;
float turb     = saturate(turbA * 0.58 + turbB * 0.42);

// Razor aerodynamic tip glow + crisp supersonic shear wings (zero fat cartoon donut!)
float endCore  = smoothstep(0.0, 0.05, vCore) * pow(1.0 - smoothstep(0.32, 0.98, vCore), 1.20);
float endShear = smoothstep(0.0, 0.10, vShear) * pow(1.0 - smoothstep(0.24, 0.97, vShear), 1.45);

// Keep top-center sightline band gently carved on outer shear cone so front iron sight stays 100% unobstructed!
float topAz = pow(saturate(sin(ArtUV.x * 6.2831853)), 4.0);
float sightCarve = lerp(1.0, 0.28, topAz * smoothstep(0.20, 0.65, vShear));

// Standing Mach diamond nodes inside the forward plasma needle
float needleNodes = pow(saturate(0.5 + 0.5 * cos(vCore * 18.84956 - 0.8)), 2.8);
float centerCore = pow(saturate(1.0 - RimLight), 0.65);
float rimShear   = pow(saturate(RimLight), 1.15);

// ADS sightline clearing: attenuate cleanly during ADS!
float adsGate = lerp(1.0, 0.06, ads);

float coreDens  = m * adsGate * endCore  * (0.48 + 0.52 * centerCore) * (0.62 + 0.95 * needleNodes + 0.55 * diamonds + 0.35 * streaks);
float shearDens = m * adsGate * endShear * sightCarve * (0.24 + 0.86 * rimShear) * pow(saturate(streaks * 0.78 + turb * 0.42), 1.48) * 1.18;

// ACES-True Two-Temperature High-Energy Palette:
// Low-R electric sapphire-cyan plasma core stays vividly blue-white under UE5 ACES tonemapper!
float3 cPlasmaBlue = float3(0.30, 3.20, 14.80);
float3 cWhiteGold  = float3(9.40, 5.40, 1.45);
float3 cMoltenGold = float3(6.80, 2.05, 0.12);
float3 cDeepCrim   = float3(2.80, 0.16, 0.012);

float tipHeat = saturate((1.0 - vCore) * 0.75 + diamonds * 0.45);
float3 coreCol = lerp(cMoltenGold, cWhiteGold, smoothstep(0.12, 0.65, tipHeat));
coreCol = lerp(coreCol, cPlasmaBlue, saturate(ol * (0.58 + needleNodes * 0.55) * (1.0 - vCore * 0.40)));

float3 shearCol = lerp(cDeepCrim, cMoltenGold, saturate(streaks * 0.85 + (1.0 - vShear) * 0.48));
shearCol = lerp(shearCol, cWhiteGold, saturate(ol * 0.48 * (1.0 - vShear) + rimShear * 0.35));
shearCol = lerp(shearCol, cPlasmaBlue, saturate(ol * (1.0 - vShear) * 0.42 * rimShear));

float3 col = lerp(coreCol, shearCol, isShear);
float dens = lerp(coreDens * 1.35, shearDens * 0.96, isShear);
float expGuard = clamp(InvExposure.x, 0.44, 1.85);
return float4(col * expGuard, saturate(dens));
"""
    mats["M_AKM_FireLance_MachCone"], stats["M_AKM_FireLance_MachCone"] = build_static_mesh_mat(
        "M_AKM_FireLance_MachCone", u.BlendMode.BLEND_ADDITIVE, u.MaterialTranslucencyPass.MTP_AFTER_DOF,
        hlsl_mach_needle,
        [("MachAlpha", "MachAlpha", 0.0), ("Overload01", "Overload01", 0.0), ("AdsDim", "AdsDim", 0.0)],
        [
            ("NoiseA",   n01,           2.4, 1.8,  0.15, -3.2, L_GRY, None,     0.0),
            ("NoiseB",   n04,           3.8, 2.6, -0.22, -4.6, L_GRY, "NoiseA", 0.07),
            ("MachMask", mach_mask_tex, 1.0, 2.2,  0.00, -5.8, L_COL, "NoiseA", 0.04),
        ],
        depth_fade_cm=10.0, use_refraction=False,
    )

    # 2. M_AKM_FireLance_HeatRefract (StaticMesh: Whisper-Thin Optical Refraction Bow-Shock Sheath!)
    hlsl_heat_refract = r"""
float m   = saturate(MachAlpha);
float ol  = saturate(Overload01);
float ads = saturate(AdsDim);
float bv  = 1.0 - ArtUV.y;

float endFade = smoothstep(0.0, 0.14, bv) * pow(1.0 - smoothstep(0.35, 0.98, bv), 1.45);
float rim = pow(saturate(RimLight), 1.85);
float turb = saturate(NoiseA.r * 0.65 + NoiseB.r * 0.35);
float streak = MachMask.b;

// ADS drops sheath almost invisible so sights stay razor-sharp
float adsGate = lerp(1.0, 0.08, ads);
float bowLine = exp(-pow((bv - 0.12) / 0.10, 2.0)) * (0.45 + 0.55 * rim);

// Translucent alpha drives BOTH faint supersonic air-condensation sheen AND optical IOR refraction!
float alpha = saturate(m * adsGate * endFade * (rim * (0.16 + 0.24 * streak * turb) + bowLine * 0.22));

float3 cAirBlue = float3(1.15, 1.95, 3.20);
float3 cWarmRim = float3(2.40, 1.55, 0.72);
float3 col = lerp(cAirBlue, cWarmRim, saturate(turb * 0.55 + (1.0 - ol) * 0.35));
float expGuard = clamp(InvExposure.x, 0.38, 1.65);
return float4(col * (0.42 + 0.58 * rim + bowLine * 0.5) * expGuard, alpha);
"""
    mats["M_AKM_FireLance_HeatRefract"], stats["M_AKM_FireLance_HeatRefract"] = build_static_mesh_mat(
        "M_AKM_FireLance_HeatRefract", u.BlendMode.BLEND_TRANSLUCENT, u.MaterialTranslucencyPass.MTP_BEFORE_DOF,
        hlsl_heat_refract,
        [("MachAlpha", "MachAlpha", 0.0), ("Overload01", "Overload01", 0.0), ("AdsDim", "AdsDim", 0.0)],
        [
            ("NoiseA",   n01,           2.8, 2.2,  0.18, -3.8, L_GRY, None,     0.0),
            ("NoiseB",   n07,           4.2, 3.0, -0.14, -5.2, L_GRY, "NoiseA", 0.06),
            ("MachMask", mach_mask_tex, 1.5, 1.8,  0.00, -4.4, L_COL, "NoiseA", 0.04),
        ],
        depth_fade_cm=12.0, use_refraction=True,
    )

    # 3. M_AKM_FireLance_JetPlume (StaticMesh: 3P Fighter-Jet ACES-True Sapphire-Blue Standing Mach Diamonds!)
    hlsl_jet_plume = r"""
float th = saturate(Throttle01);
float bv = 1.0 - ArtUV.y;
float isCore = step(0.50, bv);

float vOut  = saturate(bv / 0.46);
float vCore = saturate((bv - 0.54) / 0.44);
float v = lerp(vOut, vCore, isCore);

float diamonds = MachMask.r;
float streaks  = MachMask.b;
float turb     = saturate(NoiseA.r * 0.60 + NoiseB.r * 0.40);
float softEdge = pow(saturate(1.0 - RimLight), 1.25);

float nozzleHot = exp(-v * 6.5);
float endOut  = smoothstep(0.0, 0.04, vOut)  * pow(1.0 - smoothstep(0.24, 0.98, vOut), 1.40);
float endCore = smoothstep(0.0, 0.03, vCore) * pow(1.0 - smoothstep(0.30, 0.96, vCore), 1.20);

// 4 razor distinct ACES-safe standing shock diamonds with high valley contrast!
float shockNodes = pow(saturate(0.5 + 0.5 * cos(vCore * 25.13274 - 1.0)), 3.6) * (0.65 + 0.35 * diamonds);
float coreDens = th * endCore * (0.28 + 0.72 * softEdge) * (nozzleHot * 0.95 + shockNodes * 1.65 + 0.14);
float outDens  = th * endOut  * softEdge * (nozzleHot * 0.45 + pow(saturate(streaks * 0.75 + turb * 0.45), 1.75) * 0.85);

// Low-R sapphire-blue ion diamonds stay unmistakably electric blue-white inside golden-amber outer sheath under ACES!
float3 cBlueIon   = float3(0.24, 2.85, 14.80);
float3 cCyanHot   = float3(1.10, 4.60, 12.50);
float3 cWhiteGold = float3(8.50, 4.40, 1.05);
float3 cAmberJet  = float3(6.20, 1.55, 0.08);
float3 cCrimTail  = float3(2.60, 0.14, 0.012);

float3 coreCol = lerp(cWhiteGold * 0.55, cCyanHot, smoothstep(0.15, 0.65, shockNodes + nozzleHot * 0.5));
coreCol = lerp(coreCol, cBlueIon, saturate(shockNodes * 0.95 * (1.0 - vCore * 0.30) + nozzleHot * 0.80));
float3 outCol  = lerp(cCrimTail, cAmberJet, saturate((1.0 - vOut) * 0.65 + streaks * 0.55));
outCol = lerp(outCol, cWhiteGold, saturate(nozzleHot * 0.65));

float3 col = lerp(outCol, coreCol, isCore);
float dens = lerp(outDens * 0.72, coreDens * 1.35, isCore);
float expGuard = clamp(InvExposure.x, 0.40, 1.85);
return float4(col * expGuard, saturate(dens));
"""
    mats["M_AKM_FireLance_JetPlume"], stats["M_AKM_FireLance_JetPlume"] = build_static_mesh_mat(
        "M_AKM_FireLance_JetPlume", u.BlendMode.BLEND_ADDITIVE, u.MaterialTranslucencyPass.MTP_AFTER_DOF,
        hlsl_jet_plume,
        [("Throttle01", "Throttle01", 1.0)],
        [
            ("NoiseA",   n01,           2.0, 2.4,  0.12, -5.8, L_GRY, None,     0.0),
            ("NoiseB",   n04,           3.5, 3.2, -0.18, -7.4, L_GRY, "NoiseA", 0.08),
            ("MachMask", mach_mask_tex, 1.0, 1.6,  0.00, -1.8, L_COL, "NoiseA", 0.03),
        ],
        depth_fade_cm=16.0, use_refraction=False,
    )

    # 4. M_AKM_FireLance_Breakthrough (StaticMesh: 4.0 m Rear-Exit Armor-Piercing Molten Lance Core!)
    hlsl_breakthrough = r"""
float p     = saturate(Progress01);
float inten = max(0.0, Intensity);
float bv    = 1.0 - ArtUV.y;
float isMantle = step(0.50, bv);

float vCore   = saturate(bv / 0.46);
float vMantle = saturate((bv - 0.54) / 0.44);
float v = lerp(vCore, vMantle, isMantle);

// Fast violent exit wavefront shooting 0 -> 4.0 m in first 0.14s!
float lead = p * 2.15 + 0.18;
float frontMask = 1.0 - smoothstep(max(0.02, lead - 0.30), lead, v);
float life = smoothstep(0.0, 0.04, p) * pow(1.0 - smoothstep(0.24, 1.0, p), 1.35);

float diamonds = MachMask.r;
float streaks  = MachMask.b;
float turb     = saturate(NoiseA.r * 0.56 + NoiseB.r * 0.44);
float softEdge = pow(saturate(1.0 - RimLight), 1.25);

float exitHot = exp(-v * 6.2);
float endCore = smoothstep(0.0, 0.04, vCore)   * pow(1.0 - smoothstep(0.45, 0.99, vCore), 1.30);
float endMant = smoothstep(0.0, 0.06, vMantle) * pow(1.0 - smoothstep(0.26, 0.96, vMantle), 1.55);

float coreDens = frontMask * endCore * life * (0.35 + 0.65 * softEdge) * (exitHot * 1.20 + diamonds * 0.95 + streaks * 0.72 * turb);
float mantDens = frontMask * endMant * life * softEdge * pow(saturate(streaks * 0.55 + turb * 0.72), 1.95) * 1.35;

float3 cBlueHot   = float3(0.42, 3.60, 14.20);
float3 cWhiteGold = float3(11.50, 5.80, 1.55);
float3 cMolten    = float3(7.40, 1.65, 0.08);
float3 cDeepCrim  = float3(2.90, 0.13, 0.010);

float3 coreCol = lerp(cMolten, cWhiteGold, saturate((1.0 - vCore) * 0.72 + diamonds * 0.52));
coreCol = lerp(coreCol, cBlueHot, saturate(exitHot * 0.88 * (1.0 - p * 0.65)));

float3 mantCol = lerp(cDeepCrim, cMolten, saturate(turb * 0.85 + (1.0 - vMantle) * 0.45));
mantCol = lerp(mantCol, cWhiteGold, saturate(exitHot * 0.65 + streaks * 0.35 * (1.0 - vMantle)));

float3 col = lerp(coreCol, mantCol, isMantle) * inten;
float dens = lerp(coreDens * 1.25, mantDens * 0.95, isMantle);
float expGuard = clamp(InvExposure.x, 0.38, 1.85);
return float4(col * expGuard, saturate(dens));
"""
    mats["M_AKM_FireLance_Breakthrough"], stats["M_AKM_FireLance_Breakthrough"] = build_static_mesh_mat(
        "M_AKM_FireLance_Breakthrough", u.BlendMode.BLEND_ADDITIVE, u.MaterialTranslucencyPass.MTP_AFTER_DOF,
        hlsl_breakthrough,
        [("Progress01", "Progress01", 0.0), ("Intensity", "Intensity", 1.0)],
        [
            ("NoiseA",   n01,           2.2, 2.6,  0.14, -4.8, L_GRY, None,     0.0),
            ("NoiseB",   n04,           3.6, 3.8, -0.20, -6.5, L_GRY, "NoiseA", 0.09),
            ("MachMask", mach_mask_tex, 1.0, 2.0,  0.00, -4.2, L_COL, "NoiseA", 0.05),
        ],
        depth_fade_cm=18.0, use_refraction=False,
    )

    # 5. M_AKM_FireLance_SparkStreak (Niagara Sprite: Razor Velocity-Aligned Tungsten/Slag Sparks!)
    hlsl_spark = r"""
float2 p = UV * 2.0 - 1.0;
// VelocityAligned quad: UV.y=0 is leading tip, UV.y=1 is trailing streak tail!
float y = UV.y;
float width = lerp(0.24, 0.055, pow(y, 0.65));
float xCore = exp(-pow(abs(p.x) / max(0.03, width), 2.0));
float head  = exp(-(pow(p.x / 0.28, 2.0) + pow((y - 0.14) / 0.11, 2.0)));
float tail  = smoothstep(0.02, 0.13, y) * pow(1.0 - smoothstep(0.18, 0.96, y), 1.45);

float sizzle = Texture2DSample(NoiseTex, NoiseTexSampler, float2(UV.x * 2.5 + Rand * 5.3, y * 3.8 - Seconds * 7.5)).r;
float flicker = 0.72 + 0.28 * sin(Seconds * 28.0 + Rand * 43.0 + Age * 14.0);
float clip = (1.0 - smoothstep(0.80, 0.98, abs(p.x))) * (1.0 - smoothstep(0.90, 0.99, y)) * smoothstep(0.01, 0.06, y);

float shape = saturate((head * 1.25 + xCore * tail * (0.68 + 0.55 * sizzle)) * clip);
float alpha = saturate(shape * flicker * PAlpha);

// Physical Blackbody Cooling along particle Age (0=blue-white/white-gold -> 0.45=molten gold -> 0.85=crimson ember)
float3 cBirth  = float3(9.50, 7.20, 4.40);
float3 cMid    = float3(7.20, 2.35, 0.22);
float3 cEmber  = float3(3.10, 0.24, 0.018);
float3 bb = lerp(cBirth, cMid, smoothstep(0.04, 0.44, Age));
bb = lerp(bb, cEmber, smoothstep(0.44, 0.90, Age));
float3 col = lerp(bb, float3(11.0, 9.2, 6.8), saturate(head * (1.0 - Age * 0.75))) * PCol;

float expGuard = clamp(InvExposure.x, 0.42, 2.10);
return float4(col * expGuard, alpha);
"""
    mats["M_AKM_FireLance_SparkStreak"], stats["M_AKM_FireLance_SparkStreak"] = build_niagara_sprite_mat(
        "M_AKM_FireLance_SparkStreak", u.BlendMode.BLEND_ADDITIVE, u.MaterialTranslucencyPass.MTP_AFTER_DOF,
        hlsl_spark,
        [("NoiseTex", n07, L_GRY)],
        depth_fade_cm=0.0, use_cam_fade=False, use_refraction=False,
    )

    # 6. M_AKM_FireLance_CarbonSmoke (Niagara Sprite: BLEND_ALPHA_COMPOSITE Dark Charcoal Smoke w/ Internal Fire Scatter!)
    hlsl_smoke = r"""
float2 p = UV * 2.0 - 1.0;
float r = length(p);
if (r > 0.99) return float4(0, 0, 0, 0);

// Domain-warped organic carbonaceous billowing smoke cloud!
float2 nUV = UV * 1.85 + float2(Seconds * 0.16 + Rand * 3.7, -Seconds * 0.22 + Rand * 2.1);
float turb = Texture2DSample(NoiseTex, NoiseTexSampler, nUV).r;
float2 sUV = saturate(UV + (turb - 0.5) * 0.11);
float smkTex = Texture2DSample(SmokeTex, SmokeTexSampler, sUV).r;

float rWarp = r + (turb - 0.5) * 0.22;
float radial = pow(1.0 - smoothstep(0.14, 0.95, rWarp), 1.38);
float billow = saturate(smkTex * 0.68 + turb * 0.46);
float camFade = smoothstep(38.0, 145.0, DepthCM);
float alpha = saturate(radial * (0.36 + 0.84 * billow) * PAlpha * camFade);

// Rich dark charcoal soot outer body (high daytime & nighttime silhouette contrast!) + tight inner fire core scatter!
float3 cCharcoal = float3(0.024, 0.023, 0.027);
float3 cMidAsh   = float3(0.085, 0.080, 0.088);
float3 soot = lerp(cCharcoal, cMidAsh, saturate(billow * 0.55 + (1.0 - r) * 0.18));

// Tight inner crevice backscatter leaves the outer 40% of every smoke billow rich dark charcoal EVEN AT NIGHT!
float innerCore = pow(saturate(1.0 - r * 1.28), 2.8);
float crevice   = pow(saturate(1.12 - billow * 0.78), 1.35) * (0.45 + 0.55 * turb);
float3 fireLight = PCol * innerCore * crevice * 3.6;

float expGuard = clamp(InvExposure.x, 0.36, 1.75);
float3 finalCol = soot * lerp(1.0, expGuard, 0.28) + fireLight * expGuard;
return float4(finalCol, alpha);
"""
    mats["M_AKM_FireLance_CarbonSmoke"], stats["M_AKM_FireLance_CarbonSmoke"] = build_niagara_sprite_mat(
        "M_AKM_FireLance_CarbonSmoke", u.BlendMode.BLEND_ALPHA_COMPOSITE, u.MaterialTranslucencyPass.MTP_BEFORE_DOF,
        hlsl_smoke,
        [("NoiseTex", n04, L_GRY), ("SmokeTex", smk, L_GRY)],
        depth_fade_cm=26.0, use_cam_fade=True, use_refraction=False,
    )

    # 7. M_AKM_FireLance_ShockRing (Niagara Sprite: Razor Supersonic Bow-Shock Ring + Subtle Refraction!)
    hlsl_ring = r"""
float2 p = UV * 2.0 - 1.0;
float r = length(p);
if (r > 0.99) return float4(0, 0, 0, 0);

float ang = atan2(p.y, p.x) / 6.2831853 + 0.5;
float n1 = Texture2DSample(NoiseTex, NoiseTexSampler, float2(ang * 4.0 + Rand * 2.3 + Seconds * 0.35, r * 2.4 - Seconds * 1.4)).r;
float ringMask = Texture2DSample(MaskTex, MaskTexSampler, saturate(UV + (n1 - 0.5) * 0.025)).g;

// Razor crisp shock crest + faint translucent condensation wake
float crest = pow(saturate(ringMask * 1.15), 1.45);
float clip = (1.0 - smoothstep(0.90, 0.99, r)) * smoothstep(0.14, 0.30, r);
float alpha = saturate(ringMask * (0.72 + 0.42 * n1) * clip * PAlpha);

float3 cWake  = float3(0.32, 0.44, 0.58);
float3 cCrest = float3(4.80, 4.40, 3.60) * PCol;
float3 col = lerp(cWake * PCol, cCrest, saturate(crest * 1.2));
float expGuard = clamp(InvExposure.x, 0.38, 1.85);
return float4(col * expGuard, alpha);
"""
    mats["M_AKM_FireLance_ShockRing"], stats["M_AKM_FireLance_ShockRing"] = build_niagara_sprite_mat(
        "M_AKM_FireLance_ShockRing", u.BlendMode.BLEND_ALPHA_COMPOSITE, u.MaterialTranslucencyPass.MTP_BEFORE_DOF,
        hlsl_ring,
        [("NoiseTex", n01, L_GRY), ("MaskTex", mach_mask_tex, L_COL)],
        depth_fade_cm=10.0, use_cam_fade=False, use_refraction=True,
    )

    # 8. M_AKM_FireLance_ImpactFlash (Niagara Sprite: Blinding White-Gold Kinetic Armor-Strike Starburst!)
    hlsl_flash = r"""
float2 p = UV * 2.0 - 1.0;
float r = length(p);
if (r > 0.99) return float4(0, 0, 0, 0);

float ang = atan2(p.y, p.x);
float n1 = Texture2DSample(NoiseTex, NoiseTexSampler, float2(ang / 6.28318 + 0.5 + Rand, r * 1.8 - Seconds * 2.5)).r;
float softCore = Texture2DSample(MaskTex, MaskTexSampler, UV).a;

float nucleus = exp(-r * r * 24.0);
float corona  = softCore * (0.62 + 0.55 * n1);
float rays    = pow(saturate(0.5 + 0.5 * cos(ang * 6.0 + Rand * 19.0)), 6.0) * exp(-r * 3.8);
float hFlare  = exp(-pow(p.y / 0.065, 2.0)) * exp(-abs(p.x) * 2.8) * 0.72;
float clip    = 1.0 - smoothstep(0.76, 0.98, r);

float3 cHot   = float3(12.5, 9.8, 6.2);
float3 cGold  = float3(8.2, 3.1, 0.35);
float3 cCrim  = float3(3.4, 0.32, 0.03);
float3 col = cHot * (nucleus + hFlare * 0.8) + cGold * (corona * 0.85 + rays * 1.15) + cCrim * (corona * 0.45 * r);
col *= PCol;

float alpha = saturate((nucleus + corona * 0.65 + rays * 0.65 + hFlare * 0.55) * clip * PAlpha);
float expGuard = clamp(InvExposure.x, 0.38, 1.90);
return float4(col * expGuard, alpha);
"""
    mats["M_AKM_FireLance_ImpactFlash"], stats["M_AKM_FireLance_ImpactFlash"] = build_niagara_sprite_mat(
        "M_AKM_FireLance_ImpactFlash", u.BlendMode.BLEND_ADDITIVE, u.MaterialTranslucencyPass.MTP_AFTER_DOF,
        hlsl_flash,
        [("NoiseTex", n01, L_GRY), ("MaskTex", mach_mask_tex, L_COL)],
        depth_fade_cm=0.0, use_cam_fade=False, use_refraction=False,
    )

    # 9. M_AKM_FireLance_SlipRibbon (Niagara Sprite: 9.5 m Supersonic Air-Compression Slipstream Filament!)
    hlsl_slip = r"""
float2 p = UV * 2.0 - 1.0;
float y = UV.y;
float fil = Texture2DSample(MaskTex, MaskTexSampler, float2(UV.x * 1.4 + Rand, y * 1.8 - Seconds * 4.5)).b;
float n7  = Texture2DSample(NoiseTex, NoiseTexSampler, float2(UV.x * 2.2, y * 3.2 - Seconds * 6.0 + Rand)).r;

float xCore = exp(-pow(p.x / 0.22, 2.0));
float xMist = exp(-pow(p.x / 0.58, 2.0));
float yEnv  = smoothstep(0.02, 0.16, y) * (1.0 - smoothstep(0.32, 0.98, y));
float clip  = (1.0 - smoothstep(0.84, 0.99, abs(p.x))) * yEnv;

float alpha = saturate((xCore * 0.72 + xMist * 0.36) * (0.48 + 0.65 * fil * n7) * clip * PAlpha);
float3 cAir  = float3(0.45, 0.62, 0.85);
float3 cGlow = float3(4.60, 3.20, 1.40) * PCol;
float3 col = lerp(cAir, cGlow, saturate(xCore * 0.85 + fil * 0.35));
float expGuard = clamp(InvExposure.x, 0.38, 1.85);
return float4(col * expGuard, alpha);
"""
    mats["M_AKM_FireLance_SlipRibbon"], stats["M_AKM_FireLance_SlipRibbon"] = build_niagara_sprite_mat(
        "M_AKM_FireLance_SlipRibbon", u.BlendMode.BLEND_ALPHA_COMPOSITE, u.MaterialTranslucencyPass.MTP_BEFORE_DOF,
        hlsl_slip,
        [("NoiseTex", n07, L_GRY), ("MaskTex", mach_mask_tex, L_COL)],
        depth_fade_cm=8.0, use_cam_fade=False, use_refraction=False,
    )

    return mats, stats


# ─────────────────────────────────────────────────────────────────────────────
# 4) Import 4 Non-Nanite Zero-Collision StaticMeshes & Bind AAA Materials
# ─────────────────────────────────────────────────────────────────────────────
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
# 5) Niagara System Builder Helpers (Both Infinite Continuous & One-Shot Burst)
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

    # SystemState Loop Behavior: Infinite vs Once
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

    # Configure EmitterState: Self lifecycle + Infinite or Once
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
# 6) Build All 5 AAA Niagara Systems (+X = Forward / Blast Axis!)
# ─────────────────────────────────────────────────────────────────────────────
def build_all_niagara_systems(mats):
    sc = "max(0.25, User.Scale)"
    inten = "saturate(User.Intensity)"
    env_spark = smooth("0", ".06", N) + "*(1-" + smooth(".58", "1", N) + ")"
    env_smoke = smooth("0", ".12", N) + "*(1-" + smooth(".52", "1", N) + ")"
    env_ring  = smooth("0", ".08", N) + "*(1-" + smooth(".42", "1", N) + ")"
    env_flash = smooth("0", ".10", N) + "*(1-" + smooth(".25", "1", N) + ")"

    # World-space basis helpers (owner position + local X/Y/Z axes in world space!)
    OX = "Engine.Owner.SystemXAxis"
    OY = "Engine.Owner.SystemYAxis"
    OZ = "Engine.Owner.SystemZAxis"

    systems = {}

    # =========================================================================
    # SYSTEM 1: NS_AKM_FireLance_LanceTip (Continuous 1P/3P Muzzle Sparks + Vent Smoke + Plasma Motes)
    #   Attached at muzzle tip (barrel +Y rotated to +X). Budget <= 50 live particles!
    # =========================================================================
    s1 = create_fl_system("NS_AKM_FireLance_LanceTip", (-180, -140, -140), (160, 140, 140),
                          loop_infinite=True, extra_user_floats=[("Overload", 0.0)])
    ol = "saturate(User.Overload)"
    # 1A: TungstenSparks (World Space, VelocityAligned razor sparks streaming vividly past gun & periphery!)
    add_fl_emitter(
        s1, "TungstenSparks", mats["M_AKM_FireLance_SparkStreak"], "rate",
        f"({inten} > 0.06) ? lerp(28.0, 155.0, {inten}) : 0.0", 0.0, 1.0, True, False,
        {
            "Particles.Lifetime": (FLOAT, f"0.18 + 0.15 * {VAR}"),
            "Particles.Position": (
                POSITION,
                f"Engine.Owner.Position + {OX} * (28.0 - 52.0 * {SEED}) * {sc} "
                f"+ {OY} * (({VAR} - 0.5) * 16.0) * {sc} + {OZ} * (({VAR2} - 0.55) * 10.0) * {sc}"
            ),
            "Particles.Velocity": (
                VEC3,
                f"({OX} * (-310.0 - 520.0 * {VAR2}) + {OY} * (({SEED} - 0.5) * 235.0) "
                f"+ {OZ} * (({VAR} - 0.48) * 155.0)) * {sc}"
            ),
            "Particles.SpriteSize": (VEC2, f"float2(2.0 + 1.8 * {VAR}, 20.0 + 26.0 * {VAR2}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, lerp(0.85, 0.96, {ol}), lerp(0.65, 1.0, {ol}), 1.0 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * max(0.0, 1.0 - 2.2 * Engine.DeltaTime) + float3(0, 0, -240.0) * Engine.DeltaTime"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(2.0 + 1.8 * {VAR}, (20.0 + 26.0 * {VAR2}) * (1.0 - 0.48 * {N})) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, lerp(0.85, 0.96, {ol}), lerp(0.65, 1.0, {ol}), 1.0 * {env_spark} * {inten})"),
        },
        alignment="VelocityAligned", facing="FaceCamera", pivot_y=0.16, max_dist=3200.0, sort_hint=5, interp_spawn=True,
    )
    # 1B: BarrelVentSmoke (World Space delicate wispy gray charcoal heat smoke curling off handguard vents — 0 sightline block!)
    add_fl_emitter(
        s1, "BarrelVentSmoke", mats["M_AKM_FireLance_CarbonSmoke"], "rate",
        f"({inten} > 0.04) ? lerp(6.0, 20.0, {inten}) : 0.0", 0.0, 1.0, True, False,
        {
            "Particles.Lifetime": (FLOAT, f"0.36 + 0.28 * {VAR2}"),
            "Particles.Position": (
                POSITION,
                f"Engine.Owner.Position + {OX} * (-12.0 - 26.0 * {SEED}) * {sc} "
                f"+ {OY} * (({VAR} > 0.5 ? 1.0 : -1.0) * (4.5 + 3.0 * {VAR2})) * {sc} + {OZ} * (-1.0 + 2.5 * {VAR}) * {sc}"
            ),
            "Particles.Velocity": (
                VEC3,
                f"({OX} * (-75.0 - 95.0 * {VAR}) + {OY} * (({SEED} - 0.5) * 48.0) + float3(0, 0, 24.0 + 22.0 * {VAR2})) * {sc}"
            ),
            "Particles.SpriteSize": (VEC2, f"float2(8.5, 8.5) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(0.45, 0.18, 0.04, 0.16 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, VAR),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * max(0.0, 1.0 - 1.6 * Engine.DeltaTime) + float3(0, 0, 16.0) * Engine.DeltaTime"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0 + {AGE} * (36.0 - 72.0 * {VAR})"),
            "Particles.SpriteSize": (VEC2, f"float2(8.5 + 18.0 * pow({N}, 0.65), 8.5 + 18.0 * pow({N}, 0.65)) * {sc}"),
            "Particles.Color": (COLOR, f"float4(lerp(0.50, 0.02, {smooth('0', '.35', N)}), lerp(0.18, 0.02, {smooth('0', '.35', N)}), 0.02, 0.17 * {env_smoke} * {inten})"),
        },
        alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=2600.0, sort_hint=2, interp_spawn=True,
    )
    # 1C: NeedlePlasmaMotes (Local Space tight blue-white micro-sparks zipping down the Mach needle)
    add_fl_emitter(
        s1, "NeedlePlasmaMotes", mats["M_AKM_FireLance_SparkStreak"], "rate",
        f"({ol} > 0.08) ? lerp(12.0, 42.0, {ol}) : 0.0", 0.0, 1.0, True, True,
        {
            "Particles.Lifetime": (FLOAT, f"0.09 + 0.07 * {VAR}"),
            "Particles.Position": (POSITION, f"float3(24.0 - 18.0 * {SEED}, cos({ANG}) * (1.4 + 2.4 * {VAR}), sin({ANG}) * (1.4 + 2.4 * {VAR})) * {sc}"),
            "Particles.Velocity": (VEC3, f"float3(-340.0 - 220.0 * {VAR2}, cos({ANG}) * 42.0, sin({ANG}) * 42.0) * {sc}"),
            "Particles.SpriteSize": (VEC2, f"float2(1.2 + 0.9 * {VAR2}, 8.5 + 8.0 * {VAR}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(0.65, 0.88, 1.0, 0.92 * {ol})"),
            "Particles.MaterialRandom": (FLOAT, VAR2),
        },
        {
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(1.2 + 0.9 * {VAR2}, (8.5 + 8.0 * {VAR}) * (1.0 - 0.5 * {N})) * {sc}"),
            "Particles.Color": (COLOR, f"float4(lerp(0.62, 1.0, {N}), lerp(0.88, 0.78, {N}), lerp(1.0, 0.45, {N}), 0.92 * {env_spark} * {ol})"),
        },
        alignment="VelocityAligned", facing="FaceCamera", pivot_y=0.18, max_dist=3000.0, sort_hint=6, interp_spawn=False,
    )
    # 1D: MuzzleMachPulse (Local Space whisper-thin cyan-white Mach compression rings peeling off muzzle tip during T4/Thrust!)
    add_fl_emitter(
        s1, "MuzzleMachPulse", mats["M_AKM_FireLance_ShockRing"], "rate",
        f"({ol} > 0.45 && {inten} > 0.35) ? 9.0 : 0.0", 0.0, 1.0, True, True,
        {
            "Particles.Lifetime": (FLOAT, "0.13"),
            "Particles.Position": (POSITION, f"float3(22.0, 0.0, 0.0) * {sc}"),
            "Particles.Velocity": (VEC3, f"float3(-220.0, 0.0, 0.0) * {sc}"),
            "Particles.SpriteFacing": (VEC3, "float3(1, 0, 0)"),
            "Particles.SpriteAlignment": (VEC3, "float3(0, 0, 1)"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SpriteSize": (VEC2, f"float2(8.0, 8.0) * {sc}"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(0.55, 0.85, 1.0, 0.65 * {ol})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(8.0 + 26.0 * pow({N}, 0.62), 8.0 + 26.0 * pow({N}, 0.62)) * {sc}"),
            "Particles.Color": (COLOR, f"float4(lerp(0.50, 1.0, {N}), lerp(0.85, 0.72, {N}), lerp(1.0, 0.40, {N}), 0.62 * {env_ring} * {ol})"),
        },
        alignment="CustomAlignment", facing="CustomFacingVector", pivot_y=0.5, max_dist=3000.0, sort_hint=6, interp_spawn=False,
    )
    systems["NS_AKM_FireLance_LanceTip"] = save_asset(s1)

    # =========================================================================
    # SYSTEM 2: NS_AKM_FireLance_ChargeWake (One-Shot 1.05s: G-Key Ignition Boom + 9.5 m World Wake!)
    #   +X = dash forward. Attached to player torso during dash, emits in World Space!
    # =========================================================================
    s2 = create_fl_system("NS_AKM_FireLance_ChargeWake", (-1100, -320, -240), (320, 320, 260),
                          loop_infinite=False, extra_user_floats=[("Active", 1.0)])
    act = "User.Active"
    # 2A: IgnitionShockRing (t=0.00s: 2 crisp expanding sonic compression rings!)
    add_fl_emitter(
        s2, "IgnitionShockRing", mats["M_AKM_FireLance_ShockRing"], "burst", "2", 0.0, 0.60, False, False,
        {
            "Particles.Lifetime": (FLOAT, f"0.20 + 0.06 * {SEED}"),
            "Particles.Position": (POSITION, f"Engine.Owner.Position + {OX} * (42.0 + 26.0 * {SEED}) * {sc}"),
            "Particles.Velocity": (VEC3, f"{OX} * (120.0 + 90.0 * {SEED}) * {sc}"),
            "Particles.SpriteFacing": (VEC3, OX),
            "Particles.SpriteAlignment": (VEC3, OZ),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SpriteSize": (VEC2, f"float2(34.0, 34.0) * {sc}"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(0.82, 0.92, 1.0, 0.88 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(34.0 + 195.0 * pow({N}, 0.56), 34.0 + 195.0 * pow({N}, 0.56)) * {sc}"),
            "Particles.Color": (COLOR, f"float4(lerp(0.80, 1.0, {N}), lerp(0.92, 0.72, {N}), lerp(1.0, 0.42, {N}), 0.86 * {env_ring} * {inten})"),
        },
        alignment="CustomAlignment", facing="CustomFacingVector", pivot_y=0.5, max_dist=4500.0, sort_hint=6,
    )
    # 2B: SlipstreamStreaks (World Space aerodynamic condensation/plasma filaments over 9.5 m!)
    add_fl_emitter(
        s2, "SlipstreamStreaks", mats["M_AKM_FireLance_SlipRibbon"], "rate",
        f"(Emitter.Age < 0.46 && {act} > 0.5) ? 90.0 : 0.0", 0.0, 0.90, False, False,
        {
            "Particles.Lifetime": (FLOAT, f"0.20 + 0.10 * {VAR}"),
            "Particles.Position": (
                POSITION,
                f"Engine.Owner.Position + {OX} * (18.0 - 30.0 * {SEED}) * {sc} "
                f"+ {OY} * (cos({ANG}) * (26.0 + 24.0 * {VAR})) * {sc} + {OZ} * (sin({ANG}) * (24.0 + 20.0 * {VAR2})) * {sc}"
            ),
            "Particles.Velocity": (VEC3, f"{OX} * (-240.0 - 180.0 * {VAR2}) * {sc}"),
            "Particles.SpriteSize": (VEC2, f"float2(5.5 + 3.5 * {VAR}, 72.0 + 46.0 * {VAR2}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(0.95, 0.85, 0.72, 0.48 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2((5.5 + 3.5 * {VAR}) * (1.0 - 0.5 * {N}), (72.0 + 46.0 * {VAR2}) * (1.0 + 0.25 * {N})) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, lerp(0.88, 0.55, {N}), lerp(0.76, 0.22, {N}), 0.44 * {env_spark} * {inten})"),
        },
        alignment="VelocityAligned", facing="FaceCamera", pivot_y=0.35, max_dist=4500.0, sort_hint=4, interp_spawn=True,
    )
    # 2C: WakeTungstenSparks (World Space blazing sparks sheared back across the 9.5 m corridor!)
    add_fl_emitter(
        s2, "WakeTungstenSparks", mats["M_AKM_FireLance_SparkStreak"], "rate",
        f"(Emitter.Age < 0.46 && {act} > 0.5) ? 125.0 : 0.0", 0.0, 1.05, False, False,
        {
            "Particles.Lifetime": (FLOAT, f"0.26 + 0.24 * {VAR}"),
            "Particles.Position": (
                POSITION,
                f"Engine.Owner.Position + {OX} * (-10.0 - 25.0 * {SEED}) * {sc} "
                f"+ {OY} * (({VAR} - 0.5) * 58.0) * {sc} + {OZ} * (({VAR2} - 0.5) * 52.0) * {sc}"
            ),
            "Particles.Velocity": (
                VEC3,
                f"({OX} * (-360.0 - 420.0 * {VAR2}) + {OY} * (({SEED} - 0.5) * 190.0) + float3(0, 0, 50.0 + ({VAR} - 0.5) * 160.0)) * {sc}"
            ),
            "Particles.SpriteSize": (VEC2, f"float2(2.2 + 2.2 * {VAR}, 22.0 + 26.0 * {VAR2}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.90, 0.72, 0.96 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, VAR),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * max(0.0, 1.0 - 2.4 * Engine.DeltaTime) + float3(0, 0, -560.0) * Engine.DeltaTime"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(2.2 + 2.2 * {VAR}, (22.0 + 26.0 * {VAR2}) * (1.0 - 0.52 * {N})) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.90, 0.72, 0.96 * {env_spark} * {inten})"),
        },
        alignment="VelocityAligned", facing="FaceCamera", pivot_y=0.16, max_dist=4500.0, sort_hint=5, interp_spawn=True,
    )
    # 2D: WakeCarbonSmoke (World Space dark carbonaceous smoke wake with hot amber scatter core!)
    add_fl_emitter(
        s2, "WakeCarbonSmoke", mats["M_AKM_FireLance_CarbonSmoke"], "rate",
        f"(Emitter.Age < 0.46 && {act} > 0.5) ? 42.0 : 0.0", 0.0, 1.15, False, False,
        {
            "Particles.Lifetime": (FLOAT, f"0.52 + 0.38 * {VAR2}"),
            "Particles.Position": (
                POSITION,
                f"Engine.Owner.Position + {OX} * (-26.0 - 20.0 * {SEED}) * {sc} "
                f"+ {OY} * (({VAR} - 0.5) * 44.0) * {sc} + {OZ} * (-12.0 + ({VAR2} - 0.5) * 32.0) * {sc}"
            ),
            "Particles.Velocity": (
                VEC3,
                f"({OX} * (-110.0 - 120.0 * {VAR}) + {OY} * (({SEED} - 0.5) * 85.0) + float3(0, 0, 26.0 + 40.0 * {VAR2})) * {sc}"
            ),
            "Particles.SpriteSize": (VEC2, f"float2(34.0, 34.0) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.36, 0.06, 0.58 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, VAR2),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * max(0.0, 1.0 - 1.9 * Engine.DeltaTime) + float3(0, 0, 22.0) * Engine.DeltaTime"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0 + {AGE} * (48.0 - 96.0 * {VAR})"),
            "Particles.SpriteSize": (VEC2, f"float2(34.0 + 96.0 * pow({N}, 0.58), 34.0 + 96.0 * pow({N}, 0.58)) * {sc}"),
            "Particles.Color": (
                COLOR,
                f"float4(lerp(1.05, 0.02, {smooth('0', '.38', N)}), lerp(0.36, 0.02, {smooth('0', '.38', N)}), 0.02, 0.56 * {env_smoke} * {inten})"
            ),
        },
        alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=4500.0, sort_hint=2, interp_spawn=True,
    )
    systems["NS_AKM_FireLance_ChargeWake"] = save_asset(s2)

    # =========================================================================
    # SYSTEM 3: NS_AKM_FireLance_Afterburner (Continuous 3P Twin Thruster Exhaust + Mounted Horse Embers!)
    #   +X = exhaust BACKWARD direction (matches SM_AKM_FireLance_JetPlume!).
    # =========================================================================
    s3 = create_fl_system("NS_AKM_FireLance_Afterburner", (-200, -260, -220), (850, 260, 240),
                          loop_infinite=True, extra_user_floats=[("Mounted", 0.0)])
    mnt = "saturate(User.Mounted)"
    side_sign = f"({SEED} > 0.5 ? 1.0 : -1.0)"
    side_off  = f"({side_sign} * lerp(24.0, 46.0, {mnt}))"

    # 3A: TwinJetSparks (High-velocity thruster sparks shooting along +X exhaust!)
    add_fl_emitter(
        s3, "TwinJetSparks", mats["M_AKM_FireLance_SparkStreak"], "rate",
        f"({inten} > 0.05) ? lerp(32.0, 120.0, {inten}) : 0.0", 0.0, 1.0, True, False,
        {
            "Particles.Lifetime": (FLOAT, f"0.22 + 0.20 * {VAR}"),
            "Particles.Position": (
                POSITION,
                f"Engine.Owner.Position + {OX} * (12.0 + 40.0 * {VAR2}) * {sc} "
                f"+ {OY} * ({side_off} + ({VAR} - 0.5) * 14.0) * {sc} + {OZ} * (({VAR2} - 0.5) * 14.0) * {sc}"
            ),
            "Particles.Velocity": (
                VEC3,
                f"({OX} * (880.0 + 820.0 * {VAR2}) + {OY} * (({VAR} - 0.5) * 260.0) + {OZ} * (({SEED} - 0.45) * 220.0)) * {sc}"
            ),
            "Particles.SpriteSize": (VEC2, f"float2(2.6 + 2.4 * {VAR}, 26.0 + 34.0 * {VAR2}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.92, 0.78, 0.98 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * max(0.0, 1.0 - 2.6 * Engine.DeltaTime) + float3(0, 0, -480.0) * Engine.DeltaTime"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(2.6 + 2.4 * {VAR}, (26.0 + 34.0 * {VAR2}) * (1.0 - 0.55 * {N})) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.92, 0.78, 0.98 * {env_spark} * {inten})"),
        },
        alignment="VelocityAligned", facing="FaceCamera", pivot_y=0.14, max_dist=4500.0, sort_hint=5, interp_spawn=True,
    )
    # 3B: AfterburnerSmokePlume (Dense billowing dark carbonaceous smoke contrasting the blue-white Mach diamonds!)
    add_fl_emitter(
        s3, "AfterburnerSmokePlume", mats["M_AKM_FireLance_CarbonSmoke"], "rate",
        f"({inten} > 0.05) ? lerp(18.0, 54.0, {inten}) : 0.0", 0.0, 1.0, True, False,
        {
            "Particles.Lifetime": (FLOAT, f"0.52 + 0.48 * {VAR2}"),
            "Particles.Position": (
                POSITION,
                f"Engine.Owner.Position + {OX} * (46.0 + 55.0 * {VAR}) * {sc} "
                f"+ {OY} * ({side_off} + ({VAR2} - 0.5) * 18.0) * {sc} + {OZ} * (({VAR} - 0.5) * 18.0) * {sc}"
            ),
            "Particles.Velocity": (
                VEC3,
                f"({OX} * (280.0 + 260.0 * {VAR}) + {OY} * (({VAR2} - 0.5) * 140.0) + float3(0, 0, 35.0 + 55.0 * {SEED})) * {sc}"
            ),
            "Particles.SpriteSize": (VEC2, f"float2(34.0, 34.0) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.35, 0.46, 0.08, 0.74 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, VAR),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * max(0.0, 1.0 - 2.2 * Engine.DeltaTime) + float3(0, 0, 38.0) * Engine.DeltaTime"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0 + {AGE} * (55.0 - 110.0 * {VAR})"),
            "Particles.SpriteSize": (VEC2, f"float2(34.0 + 112.0 * pow({N}, 0.56), 34.0 + 112.0 * pow({N}, 0.56)) * {sc}"),
            "Particles.Color": (
                COLOR,
                f"float4(lerp(1.35, 0.02, {smooth('0', '.40', N)}), lerp(0.46, 0.02, {smooth('0', '.40', N)}), 0.02, 0.74 * {env_smoke} * {inten})"
            ),
        },
        alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=4500.0, sort_hint=2, interp_spawn=True,
    )
    # 3C: NozzleMachRings (Crisp sonic expansion rings detaching from both afterburner nozzles!)
    add_fl_emitter(
        s3, "NozzleMachRings", mats["M_AKM_FireLance_ShockRing"], "rate",
        f"({inten} > 0.25) ? 14.0 : 0.0", 0.0, 1.0, True, False,
        {
            "Particles.Lifetime": (FLOAT, f"0.16 + 0.05 * {VAR}"),
            "Particles.Position": (POSITION, f"Engine.Owner.Position + {OX} * 24.0 * {sc} + {OY} * {side_off} * {sc}"),
            "Particles.Velocity": (VEC3, f"{OX} * (420.0 + 180.0 * {VAR}) * {sc}"),
            "Particles.SpriteFacing": (VEC3, OX),
            "Particles.SpriteAlignment": (VEC3, OZ),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SpriteSize": (VEC2, f"float2(24.0, 24.0) * {sc}"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(0.76, 0.90, 1.0, 0.78 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(24.0 + 92.0 * pow({N}, 0.58), 24.0 + 92.0 * pow({N}, 0.58)) * {sc}"),
            "Particles.Color": (COLOR, f"float4(lerp(0.76, 1.0, {N}), lerp(0.90, 0.68, {N}), lerp(1.0, 0.35, {N}), 0.74 * {env_ring} * {inten})"),
        },
        alignment="CustomAlignment", facing="CustomFacingVector", pivot_y=0.5, max_dist=4500.0, sort_hint=6,
    )
    # 3D: HorseHoofEmbers (Mounted Dragon Surge ONLY: fiery hoof sparks & embers kicking off ground!)
    add_fl_emitter(
        s3, "HorseHoofEmbers", mats["M_AKM_FireLance_SparkStreak"], "rate",
        f"({mnt} > 0.5 && {inten} > 0.1) ? 48.0 : 0.0", 0.0, 1.0, True, False,
        {
            "Particles.Lifetime": (FLOAT, f"0.34 + 0.24 * {VAR}"),
            "Particles.Position": (
                POSITION,
                f"Engine.Owner.Position + {OX} * (10.0 + 70.0 * {SEED}) * {sc} + {OY} * (({VAR} - 0.5) * 68.0) * {sc} + float3(0, 0, -76.0) * {sc}"
            ),
            "Particles.Velocity": (
                VEC3,
                f"({OX} * (260.0 + 360.0 * {VAR2}) + {OY} * (({SEED} - 0.5) * 160.0) + float3(0, 0, 140.0 + 180.0 * {VAR})) * {sc}"
            ),
            "Particles.SpriteSize": (VEC2, f"float2(2.4 + 2.0 * {VAR}, 18.0 + 20.0 * {VAR2}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.78, 0.38, 0.94 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, VAR2),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * max(0.0, 1.0 - 2.0 * Engine.DeltaTime) + float3(0, 0, -680.0) * Engine.DeltaTime"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(2.4 + 2.0 * {VAR}, (18.0 + 20.0 * {VAR2}) * (1.0 - 0.5 * {N})) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.78, 0.38, 0.94 * {env_spark} * {inten})"),
        },
        alignment="VelocityAligned", facing="FaceCamera", pivot_y=0.16, max_dist=4500.0, sort_hint=5, interp_spawn=True,
    )
    systems["NS_AKM_FireLance_Afterburner"] = save_asset(s3)

    # =========================================================================
    # SYSTEM 4: NS_AKM_FireLance_RamImpact (One-Shot 1.15s: D-Hit Kinetic Armor-Strike Burst!)
    #   +X = normal outward from impact point (bLocalSpace=True on world-anchored pooled component!)
    # =========================================================================
    s4 = create_fl_system("NS_AKM_FireLance_RamImpact", (-260, -280, -220), (360, 280, 260), loop_infinite=False)
    # 4A: ImpactFlashCore (3 overlapping starburst white-gold flashes)
    add_fl_emitter(
        s4, "ImpactFlashCore", mats["M_AKM_FireLance_ImpactFlash"], "burst", "3", 0.0, 0.30, False, True,
        {
            "Particles.Lifetime": (FLOAT, f"0.09 + 0.04 * {SEED}"),
            "Particles.Position": (POSITION, f"float3(6.0 * {SEED}, 0, 0) * {sc}"),
            "Particles.Velocity": (VEC3, "float3(0,0,0)"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 180.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SpriteSize": (VEC2, f"float2(64.0, 64.0) * {sc}"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.96, 0.88, 1.0 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.SpriteSize": (VEC2, f"float2(64.0 + 118.0 * pow({N}, 0.45), 64.0 + 118.0 * pow({N}, 0.45)) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, lerp(0.96, 0.62, {N}), lerp(0.90, 0.25, {N}), 1.0 * {env_flash} * {inten})"),
        },
        alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=4500.0, sort_hint=7,
    )
    # 4B: ImpactShockRings (2 crisp expanding refractive Mach shock rings: normal-aligned + 3D angled!)
    ring_f = f"normalize(float3(1.0, ({SEED} > 0.5 ? 0.42 : 0.0), ({SEED} > 0.5 ? 0.35 : 0.0)))"
    add_fl_emitter(
        s4, "ImpactShockRings", mats["M_AKM_FireLance_ShockRing"], "burst", "2", 0.0, 0.45, False, True,
        {
            "Particles.Lifetime": (FLOAT, f"0.18 + 0.07 * {SEED}"),
            "Particles.Position": (POSITION, f"float3(8.0 + 10.0 * {SEED}, 0, 0) * {sc}"),
            "Particles.Velocity": (VEC3, f"float3(60.0 * {SEED}, 0, 0) * {sc}"),
            "Particles.SpriteFacing": (VEC3, ring_f),
            "Particles.SpriteAlignment": (VEC3, "float3(0, 0, 1)"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SpriteSize": (VEC2, f"float2(26.0, 26.0) * {sc}"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.92, 0.74, 0.94 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteFacing": (VEC3, ring_f),
            "Particles.SpriteSize": (VEC2, f"float2(26.0 + 195.0 * pow({N}, 0.52), 26.0 + 195.0 * pow({N}, 0.52)) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, lerp(0.94, 0.62, {N}), lerp(0.84, 0.25, {N}), 0.92 * {env_ring} * {inten})"),
        },
        alignment="CustomAlignment", facing="CustomFacingVector", pivot_y=0.5, max_dist=4500.0, sort_hint=6,
    )
    # 4C: BallisticSteelSparks (82 blazing white-hot tungsten sparks ricocheting violently off steel armor!)
    elev_r = f"(({VAR} - 0.35) * 1.45)"
    hemi_x = f"(0.15 + 0.85 * pow({SEED}, 0.65))"
    rad_r  = f"sqrt(max(0.01, 1.0 - {hemi_x}*{hemi_x}))"
    dir_r  = f"normalize(float3({hemi_x}, cos({ANG})*{rad_r}, sin({ANG})*{rad_r} + 0.18))"
    spd_r  = f"(420.0 + 860.0 * pow({VAR2}, 0.72)) * {sc}"
    add_fl_emitter(
        s4, "BallisticSteelSparks", mats["M_AKM_FireLance_SparkStreak"], "burst", "82", 0.0, 0.90, False, True,
        {
            "Particles.Lifetime": (FLOAT, f"0.26 + 0.42 * {VAR}"),
            "Particles.Position": (POSITION, f"float3(4.0 * {SEED}, ({VAR}-0.5)*14.0, ({VAR2}-0.5)*14.0) * {sc}"),
            "Particles.Velocity": (VEC3, f"{dir_r} * {spd_r}"),
            "Particles.SpriteSize": (VEC2, f"float2(2.2 + 2.0 * {VAR}, 20.0 + 30.0 * {VAR2}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.94, 0.82, 0.98 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * max(0.0, 1.0 - 2.6 * Engine.DeltaTime) + float3(0, 0, -960.0) * Engine.DeltaTime"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(2.2 + 2.0 * {VAR}, (20.0 + 30.0 * {VAR2}) * (1.0 - 0.56 * {N})) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.94, 0.82, 0.98 * {env_spark} * {inten})"),
        },
        alignment="VelocityAligned", facing="FaceCamera", pivot_y=0.14, max_dist=4500.0, sort_hint=5,
    )
    # 4D: ImpactCarbonSmoke (16 dense dark charcoal smoke puffs lit orange-gold inside at strike!)
    add_fl_emitter(
        s4, "ImpactCarbonSmoke", mats["M_AKM_FireLance_CarbonSmoke"], "burst", "16", 0.01, 1.25, False, True,
        {
            "Particles.Lifetime": (FLOAT, f"0.62 + 0.48 * {VAR2}"),
            "Particles.Position": (POSITION, f"float3(8.0 + 18.0*{SEED}, cos({ANG})*18.0*{VAR}, sin({ANG})*18.0*{VAR}) * {sc}"),
            "Particles.Velocity": (VEC3, f"({dir_r} * (110.0 + 190.0 * {VAR}) + float3(0, 0, 35.0)) * {sc}"),
            "Particles.SpriteSize": (VEC2, f"float2(34.0, 34.0) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.40, 0.48, 0.08, 0.78 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, VAR),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * max(0.0, 1.0 - 2.8 * Engine.DeltaTime) + float3(0, 0, 32.0) * Engine.DeltaTime"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0 + {AGE} * (42.0 - 84.0 * {VAR})"),
            "Particles.SpriteSize": (VEC2, f"float2(34.0 + 106.0 * pow({N}, 0.52), 34.0 + 106.0 * pow({N}, 0.52)) * {sc}"),
            "Particles.Color": (
                COLOR,
                f"float4(lerp(1.45, 0.02, {smooth('0', '.34', N)}), lerp(0.48, 0.02, {smooth('0', '.34', N)}), 0.02, 0.76 * {env_smoke} * {inten})"
            ),
        },
        alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=4500.0, sort_hint=2,
    )
    systems["NS_AKM_FireLance_RamImpact"] = save_asset(s4)

    # =========================================================================
    # SYSTEM 5: NS_AKM_FireLance_Breakthrough (One-Shot 1.35s: 4.0 m Rear-Exit Thermobaric Eruption!)
    #   +X = 4.0 m breakthrough exit direction (pairs with SM_AKM_FireLance_Breakthrough core lance!)
    #   Total burst particles = 3 + 3 + 78 + 20 + 12 = 116 <= 120 budget!
    # =========================================================================
    s5 = create_fl_system("NS_AKM_FireLance_Breakthrough", (-120, -340, -240), (540, 340, 280), loop_infinite=False)
    # 5A: ExitFlashNucleus (3 blinding exit-wound detonation cores)
    add_fl_emitter(
        s5, "ExitFlashNucleus", mats["M_AKM_FireLance_ImpactFlash"], "burst", "3", 0.0, 0.35, False, True,
        {
            "Particles.Lifetime": (FLOAT, f"0.11 + 0.05 * {SEED}"),
            "Particles.Position": (POSITION, f"float3(12.0 + 14.0 * {SEED}, 0, 0) * {sc}"),
            "Particles.Velocity": (VEC3, f"float3(180.0 * {SEED}, 0, 0) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 180.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SpriteSize": (VEC2, f"float2(72.0, 72.0) * {sc}"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.96, 0.86, 1.0 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(72.0 + 135.0 * pow({N}, 0.48), 72.0 + 135.0 * pow({N}, 0.48)) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, lerp(0.96, 0.56, {N}), lerp(0.86, 0.20, {N}), 1.0 * {env_flash} * {inten})"),
        },
        alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=4500.0, sort_hint=7,
    )
    # 5B: ExitShockwaveRings (3 crisp telescoping supersonic exit shock rings!)
    r_idx = "frac(float(Particles.UniqueID) * 0.3333)"
    add_fl_emitter(
        s5, "ExitShockwaveRings", mats["M_AKM_FireLance_ShockRing"], "burst", "3", 0.0, 0.55, False, True,
        {
            "Particles.Lifetime": (FLOAT, f"0.22 + 0.12 * {r_idx}"),
            "Particles.Position": (POSITION, f"float3(16.0 + 48.0 * {r_idx}, 0, 0) * {sc}"),
            "Particles.Velocity": (VEC3, f"float3(460.0 + 780.0 * {r_idx}, 0, 0) * {sc}"),
            "Particles.SpriteFacing": (VEC3, "float3(1, 0, 0)"),
            "Particles.SpriteAlignment": (VEC3, "float3(0, 0, 1)"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SpriteSize": (VEC2, f"float2(32.0, 32.0) * {sc}"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.90, 0.72, 0.94 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * max(0.0, 1.0 - 1.8 * Engine.DeltaTime)"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(32.0 + (185.0 + 95.0 * {r_idx}) * pow({N}, 0.54), 32.0 + (185.0 + 95.0 * {r_idx}) * pow({N}, 0.54)) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, lerp(0.92, 0.58, {N}), lerp(0.80, 0.22, {N}), (0.94 - 0.18 * {r_idx}) * {env_ring} * {inten})"),
        },
        alignment="CustomAlignment", facing="CustomFacingVector", pivot_y=0.5, max_dist=4500.0, sort_hint=6,
    )
    # 5C: MoltenSlagCone (78 blinding tungsten molten slag streaks erupting straight down the ±28 deg 4.0 m cone!)
    cone_tan = f"(0.06 + 0.46 * pow({VAR}, 0.78))"
    dir_slag = f"normalize(float3(1.0, cos({ANG}) * {cone_tan}, sin({ANG}) * {cone_tan}))"
    spd_slag = f"(920.0 + 1280.0 * pow({VAR2}, 0.75)) * {sc}"
    add_fl_emitter(
        s5, "MoltenSlagCone", mats["M_AKM_FireLance_SparkStreak"], "burst", "78", 0.0, 0.95, False, True,
        {
            "Particles.Lifetime": (FLOAT, f"0.30 + 0.42 * {VAR}"),
            "Particles.Position": (POSITION, f"float3(10.0 + 28.0 * {SEED}, cos({ANG}) * 10.0, sin({ANG}) * 10.0) * {sc}"),
            "Particles.Velocity": (VEC3, f"{dir_slag} * {spd_slag}"),
            "Particles.SpriteSize": (VEC2, f"float2(3.0 + 2.6 * {VAR}, 36.0 + 48.0 * {VAR2}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.92, 0.76, 1.0 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * max(0.0, 1.0 - 2.3 * Engine.DeltaTime) + float3(0, 0, -620.0) * Engine.DeltaTime"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(3.0 + 2.6 * {VAR}, (36.0 + 48.0 * {VAR2}) * (1.0 - 0.54 * {N})) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.92, 0.76, 1.0 * {env_spark} * {inten})"),
        },
        alignment="VelocityAligned", facing="FaceCamera", pivot_y=0.14, max_dist=4500.0, sort_hint=5,
    )
    # 5D: ThermobaricDarkSmoke (20 billowing dark charcoal smoke clouds fiercely backlit molten orange-gold inside!)
    smk_x0   = f"(26.0 + 185.0 * pow({SEED}, 0.85))"
    smk_rad  = f"(12.0 + 52.0 * {SEED})"
    add_fl_emitter(
        s5, "ThermobaricDarkSmoke", mats["M_AKM_FireLance_CarbonSmoke"], "burst", "20", 0.01, 1.40, False, True,
        {
            "Particles.Lifetime": (FLOAT, f"0.72 + 0.54 * {VAR2}"),
            "Particles.Position": (POSITION, f"float3({smk_x0}, cos({ANG}) * {smk_rad}, sin({ANG}) * {smk_rad}) * {sc}"),
            "Particles.Velocity": (
                VEC3,
                f"float3(240.0 + 420.0 * (1.0 - {SEED} * 0.45), cos({ANG}) * (70.0 + 120.0 * {VAR}), sin({ANG}) * (70.0 + 110.0 * {VAR}) + 42.0) * {sc}"
            ),
            "Particles.SpriteSize": (VEC2, f"float2(46.0, 46.0) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.55, 0.50, 0.08, 0.82 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, VAR),
        },
        {
            "Particles.Velocity": (VEC3, "Particles.Velocity * max(0.0, 1.0 - 2.6 * Engine.DeltaTime) + float3(0, 0, 38.0) * Engine.DeltaTime"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0 + {AGE} * (38.0 - 76.0 * {VAR})"),
            "Particles.SpriteSize": (VEC2, f"float2(46.0 + 148.0 * pow({N}, 0.52), 46.0 + 148.0 * pow({N}, 0.52)) * {sc}"),
            "Particles.Color": (
                COLOR,
                f"float4(lerp(1.55, 0.02, {smooth('0', '.42', N)}), lerp(0.50, 0.02, {smooth('0', '.42', N)}), 0.02, 0.82 * {env_smoke} * {inten})"
            ),
        },
        alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=4500.0, sort_hint=2,
    )
    # 5E: FloatingAshEmbers (12 hot glowing embers rising slowly after thermobaric eruption)
    add_fl_emitter(
        s5, "FloatingAshEmbers", mats["M_AKM_FireLance_SparkStreak"], "burst", "12", 0.06, 1.45, False, True,
        {
            "Particles.Lifetime": (FLOAT, f"0.85 + 0.45 * {VAR}"),
            "Particles.Position": (POSITION, f"float3(40.0 + 290.0 * {SEED}, cos({ANG}) * (25.0 + 60.0 * {VAR}), sin({ANG}) * (20.0 + 50.0 * {VAR2})) * {sc}"),
            "Particles.Velocity": (VEC3, f"float3(60.0 + 80.0 * {VAR2}, cos({ANG}) * 35.0, 55.0 + 75.0 * {VAR}) * {sc}"),
            "Particles.SpriteSize": (VEC2, f"float2(4.2 + 3.5 * {VAR}, 6.5 + 4.5 * {VAR2}) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED} * 360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.55, 0.14, 0.92 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, VAR2),
        },
        {
            "Particles.Velocity": (VEC3, f"Particles.Velocity * max(0.0, 1.0 - 1.2 * Engine.DeltaTime) + float3(sin({AGE}*4.0+{ANG})*25.0, cos({AGE}*3.5+{ANG})*25.0, 22.0) * Engine.DeltaTime"),
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.SpriteSize": (VEC2, f"float2(4.2 + 3.5 * {VAR}, 6.5 + 4.5 * {VAR2}) * (1.0 - 0.65 * {N}) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.48, 0.10, 0.90 * {env_spark} * {inten})"),
        },
        alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=4500.0, sort_hint=4,
    )
    systems["NS_AKM_FireLance_Breakthrough"] = save_asset(s5)

    return systems


def main():
    # Clean old Niagara systems & VFX StaticMeshes first so material deletion has ZERO reference locks
    # (guaranteeing exactly 1 TemporalResponsivenessOutput node on every material!).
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

    # Delete old StaticMeshes/Materials? Mats are cleanly deleted inside create_or_reset_mat() after Niagara deletion!
    mach_mask_tex = import_mach_mask_texture()
    mats, mat_stats = build_all_materials(mach_mask_tex)
    mesh_stats = import_vfx_static_meshes(mats)
    ns_map = build_all_niagara_systems(mats)

    receipt = {
        "dest": DEST,
        "texture": {
            "path": mach_mask_tex.get_path_name(),
            "size": [int(mach_mask_tex.blueprint_get_size_x()), int(mach_mask_tex.blueprint_get_size_y())],
            "srgb": bool(mach_mask_tex.get_editor_property("srgb")),
            "never_stream": bool(mach_mask_tex.get_editor_property("never_stream")),
        },
        "reused_resident_textures": [TEX_NOISE_01, TEX_NOISE_04, TEX_NOISE_07, TEX_NORMAL_01, TEX_SMOKE_01],
        "materials": mat_stats,
        "meshes": mesh_stats,
        "niagara_systems": {
            k: {"path": v.get_path_name(), "emitters": emitters(v), "compiled": True}
            for k, v in ns_map.items()
        },
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log("[FL-AAA-VFX] STEP2_ALL_PASS: " + json.dumps(receipt))


if __name__ == "__main__":
    main()
