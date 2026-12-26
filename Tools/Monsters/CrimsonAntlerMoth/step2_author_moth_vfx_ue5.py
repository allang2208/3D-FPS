"""Step 2: UE 5.8 Headless (-NullRHI) Authoring of CrimsonAntlerMoth Attack VFX:
  - 5 zero-error SM6 TSR-clean VFX materials (+0 MB new texture VRAM, reusing resident T_VFX_Noise_01):
      M_Moth_WindSlash, M_Moth_ScaleDust, M_Moth_SleepMist, M_Moth_AmberCore, M_Moth_LullabyWave
  - 2 multi-layer compiled Niagara Systems (0 dynamic lights/shadows, distance culled):
      1) /Game/Monsters/CrimsonAntlerMoth/VFX/NS_Moth_WingGust (Attack #2: 5 emitters)
      2) /Game/Monsters/CrimsonAntlerMoth/VFX/NS_Moth_Lullaby  (Attack #3: 5 emitters)
  - Wires AnimNotify_PlayNiagaraEffect onto AS_CrimsonAntlerMoth_Attack_WingGust & Skill_Lullaby.

Coordinate space (verified from Step 1 receipt):
  +X = Moth forward (head), ±Y = Wingspan (±95 cm), +Z = Up.

Run:
  "E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" ^
    "D:/FPS3D/FPSGAME/FPSGAME.uproject" -run=pythonscript ^
    -script="D:/FPS3D/FPSGAME/Tools/Monsters/CrimsonAntlerMoth/step2_author_moth_vfx_ue5.py" ^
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

DEST = "/Game/Monsters/CrimsonAntlerMoth/VFX"
ANIM_DEST = "/Game/Monsters/CrimsonAntlerMoth/Animations"
NOISE_TEX_PATH = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Noise_01"
TEMPLATE_EMITTER = "/Game/Vefects/Free_Fire/Shared/Particles/NE_FireFlame"
DONOR_SYSTEM = "/Game/NiagaraExamples/FX_Explosions/NS_Explosion_Small"
ENUM_SOURCE = "/Game/NiagaraExamples/FX_Explosions/NS_Explosion_Small"
TORCH_SOURCE = "/Game/Props/RomanColumn20260915/NS_TorchFlame"

RECEIPT_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CrimsonAntlerMoth")
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = RECEIPT_DIR / "ue5_vfx_author_receipt.json"

EAL = u.EditorAssetLibrary
VEC4 = "/Script/CoreUObject.Vector4f"

# Non-linear decorrelated per-particle hashes (zero linear diagonal rows!)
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
    if not EAL.save_loaded_asset(asset, False):
        raise RuntimeError("Save failed: " + asset.get_path_name())
    u.log("[MOTH-VFX] Saved: " + asset.get_path_name())
    return asset


def reset_mat(name: str, blend_mode, two_sided=True):
    EAL.make_directory(DEST)
    ap = f"{DEST}/{name}"
    if EAL.does_asset_exist(ap):
        EAL.delete_asset(ap)
    mat = TOOLS.create_asset(name, DEST, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Failed creating material {ap}")
    mat.set_editor_property("blend_mode", blend_mode)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_AFTER_DOF)
    mat.set_editor_property("two_sided", two_sided)
    mat.set_editor_property("disable_depth_test", False)
    mat.set_editor_property("output_translucent_velocity", False)
    mat.set_editor_property("enable_responsive_aa", True)
    LIB.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_NIAGARA_SPRITES, True)
    return mat


def add_tsr_responsive(mat):
    tr_out = LIB.create_material_expression(mat, u.MaterialExpressionTemporalResponsivenessOutput, 420, 260)
    tr_val = LIB.create_material_expression(mat, u.MaterialExpressionConstant, 220, 260)
    tr_val.set_editor_property("r", 1.0)
    LIB.connect_material_expressions(tr_val, "", tr_out, "")


def make_custom_float4_mat(name: str, blend_mode, hlsl_code: str, noise_tex, use_depth_fade: float = 0.0, use_cam_fade: bool = False):
    mat = reset_mat(name, blend_mode)

    def node(cls, x, y, **props):
        n = LIB.create_material_expression(mat, cls, x, y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def wire(src, ch, dst, pin):
        if not LIB.connect_material_expressions(src, ch, dst, pin):
            raise RuntimeError(f"{name}: wire failed -> {pin}")

    uv = node(u.MaterialExpressionTextureCoordinate, -920, -260)
    pcol = node(u.MaterialExpressionParticleColor, -920, -140)
    rel_t = node(u.MaterialExpressionParticleRelativeTime, -920, -20)
    t_expr = node(u.MaterialExpressionTime, -920, 80)
    rnd = node(u.MaterialExpressionParticleRandom, -920, 180)
    noise_obj = node(u.MaterialExpressionTextureObject, -920, 300,
                     texture=noise_tex,
                     sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE)
    inv_exp = node(u.MaterialExpressionEyeAdaptationInverse, -920, 440)
    white = node(u.MaterialExpressionConstant3Vector, -1180, 440, constant=u.LinearColor(1.0, 1.0, 1.0, 1.0))
    wire(white, "", inv_exp, "LightValueInput")

    inputs = [
        ("UV", uv, ""),
        ("PCol", pcol, "RGB"),
        ("PAlpha", pcol, "A"),
        ("Age", rel_t, ""),
        ("Seconds", t_expr, ""),
        ("Rand", rnd, ""),
        ("NoiseTex", noise_obj, ""),
        ("InvExposure", inv_exp, ""),
    ]
    if use_cam_fade:
        pdepth = node(u.MaterialExpressionPixelDepth, -920, 560)
        inputs.append(("DepthCM", pdepth, ""))

    pins = []
    for k, _, _ in inputs:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", k)
        pins.append(ci)

    cust = node(u.MaterialExpressionCustom, -420, 0,
                description=f"CrimsonAntlerMoth VFX | {name}",
                code=hlsl_code.strip(),
                inputs=pins,
                output_type=u.CustomMaterialOutputType.CMOT_FLOAT4)
    for k, expr, ch in inputs:
        wire(expr, ch, cust, k)

    rgb = node(u.MaterialExpressionComponentMask, -60, -80, r=True, g=True, b=True, a=False)
    alp = node(u.MaterialExpressionComponentMask, -60, 80, r=False, g=False, b=False, a=True)
    wire(cust, "", rgb, str(LIB.get_material_expression_input_names(rgb)[0]))
    wire(cust, "", alp, str(LIB.get_material_expression_input_names(alp)[0]))

    LIB.connect_material_property(rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    if blend_mode == u.BlendMode.BLEND_ADDITIVE:
        # Additive blends via Emissive * Alpha (pre-multiplied cleanly inside HLSL or Opacity pin)
        mul_em = node(u.MaterialExpressionMultiply, 160, -40)
        wire(rgb, "", mul_em, "A")
        wire(alp, "", mul_em, "B")
        LIB.connect_material_property(mul_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    else:
        if use_depth_fade > 0.0:
            df = node(u.MaterialExpressionDepthFade, 160, 80, fade_distance_default=float(use_depth_fade))
            wire(alp, "", df, "Opacity")
            LIB.connect_material_property(df, "", u.MaterialProperty.MP_OPACITY)
        else:
            LIB.connect_material_property(alp, "", u.MaterialProperty.MP_OPACITY)

    add_tsr_responsive(mat)
    LIB.recompile_material(mat)
    save_asset(mat)
    st = LIB.get_statistics(mat)
    return mat, {"asset": mat.get_path_name(), "ps": int(st.num_pixel_shader_instructions), "vs": int(st.num_vertex_shader_instructions)}


def build_all_vfx_materials():
    noise_tex = u.load_asset(NOISE_TEX_PATH)
    if not noise_tex:
        raise RuntimeError(f"Missing resident noise texture: {NOISE_TEX_PATH}")

    # 1. M_Moth_WindSlash: broad sweeping curved crimson-rose wind-gust crescent wave with golden scale edge!
    hlsl_wind = r"""
float2 p = UV * 2.0 - 1.0;
// Broad curved crescent wind-gust arc: bow forward along -Y (leading edge curves forward)
float bow = p.x * p.x * 0.82;
float yArc = p.y + bow - 0.24;
float xMask = 1.0 - smoothstep(0.58, 0.98, abs(p.x));

float2 nUV1 = float2(UV.x * 2.2 + Rand * 3.1, UV.y * 1.6 - Seconds * 2.6 - Age * 1.8);
float2 nUV2 = float2(UV.x * 4.5 - Rand * 1.7, UV.y * 3.0 - Seconds * 4.0);
float n1 = Texture2DSample(NoiseTex, NoiseTexSampler, nUV1).r;
float n2 = Texture2DSample(NoiseTex, NoiseTexSampler, nUV2).r;
float streak = saturate(0.42 + 0.58 * (n1 * 0.65 + n2 * 0.35));

// Crisp leading crescent rim + broad feathered crimson aerodynamic wake
float leadEdge = exp(-pow((yArc + (n1 - 0.5) * 0.11) / 0.11, 2.0));
float midRibbon = exp(-pow((yArc - 0.22 + (n2 - 0.5) * 0.14) / 0.20, 2.0)) * (0.45 + 0.55 * n1);
float trailWake = smoothstep(-0.22, 0.12, yArc) * (1.0 - smoothstep(0.12, 0.95, yArc)) * (0.30 + 0.70 * streak);
float shape = saturate(leadEdge * 1.05 + midRibbon * 0.65 + trailWake * 0.58) * xMask;

float clip = (1.0 - smoothstep(0.84, 0.99, abs(p.x))) * (1.0 - smoothstep(0.84, 0.99, abs(p.y)));
float alpha = saturate(shape * clip * PAlpha);

float3 cCrimson = float3(1.15, 0.18, 0.38);
float3 cRose    = float3(1.55, 0.42, 0.58);
float3 cGoldRim = float3(2.05, 1.25, 0.68);
float3 col = lerp(cCrimson, cRose, saturate(midRibbon + n1 * 0.35));
col = lerp(col, cGoldRim, saturate(leadEdge * 0.72 + n2 * 0.20)) * PCol;
float expGuard = clamp(InvExposure.x, 0.36, 1.9);
return float4(col * expGuard, alpha);
"""

    # 2. M_Moth_ScaleDust: delicate iridescent diamond-faceted crimson/gold moth scale flake!
    hlsl_scale = r"""
float2 p = UV * 2.0 - 1.0;
// Soft faceted moth-scale diamond silhouette (not a generic ping-pong ball!)
float d = abs(p.x) * 1.18 + abs(p.y) * 0.88;
float r = length(p);
float facet = 1.0 - smoothstep(0.32, 0.92, lerp(d, r, 0.35));
float core = exp(-r * r * 9.0);
float twinkle = 0.58 + 0.42 * sin(Seconds * 14.0 + Rand * 37.0 + Age * 11.0);
float alpha = saturate((facet * 0.85 + core * 0.65) * twinkle * PAlpha);

float3 cCore = lerp(PCol, float3(1.9, 1.45, 0.95), core * 0.62);
float expGuard = clamp(InvExposure.x, 0.42, 2.3);
return float4(cCore * 1.65 * expGuard, alpha);
"""

    # 3. M_Moth_SleepMist: low-hugging moody crimson-plum hypnotic sleep-pollen fog cloud!
    hlsl_mist = r"""
float2 p = UV * 2.0 - 1.0;
float r = length(p);
if (r > 0.99) return float4(0, 0, 0, 0);

float2 nUV1 = UV * 1.7 + float2(Seconds * 0.14 + Rand * 2.3, -Seconds * 0.11 + Rand * 1.7);
float2 nUV2 = UV * 3.1 + float2(-Seconds * 0.22 + Rand * 4.1, Seconds * 0.18);
float n1 = Texture2DSample(NoiseTex, NoiseTexSampler, nUV1).r;
float n2 = Texture2DSample(NoiseTex, NoiseTexSampler, nUV2).r;
float cloud = saturate(n1 * 0.62 + n2 * 0.38);

float rW = r + (cloud - 0.5) * 0.24;
float radial = pow(1.0 - smoothstep(0.18, 0.96, rW), 1.45);
float camFade = smoothstep(55.0, 210.0, DepthCM);

float3 cShadow = float3(0.24, 0.05, 0.16);
float3 cRose   = float3(0.76, 0.18, 0.38);
float3 cPollen = float3(1.25, 0.62, 0.42);
float3 col = lerp(cShadow, cRose, cloud);
col = lerp(col, cPollen, pow(cloud, 2.8) * 0.45) * PCol;

float alpha = saturate(radial * (0.42 + 0.58 * cloud) * PAlpha * camFade);
float expGuard = clamp(InvExposure.x, 0.36, 2.1);
return float4(col * expGuard, alpha);
"""

    # 4. M_Moth_AmberCore: tight jewel-like golden-amber chest weakpoint starburst (frames chest without washing out torso!)
    hlsl_amber = r"""
float2 p = UV * 2.0 - 1.0;
float r = length(p);
float ang = atan2(p.y, p.x);

float n1 = Texture2DSample(NoiseTex, NoiseTexSampler, float2(ang / 6.28318 + 0.5, r * 1.5 - Seconds * 0.95)).r;
float core = exp(-r * r * 26.0);
float corona = exp(-r * r * 7.5) * (0.68 + 0.32 * n1);
float rays = pow(saturate(0.5 + 0.5 * cos(ang * 6.0 + Seconds * 1.8)), 4.5) * exp(-r * 4.2) * (1.0 - smoothstep(0.58, 0.94, r));
float clip = 1.0 - smoothstep(0.76, 0.98, r);

float3 cHot   = float3(2.2, 1.55, 0.58);
float3 cAmber = float3(1.85, 0.68, 0.10);
float3 cRose  = float3(0.95, 0.18, 0.28);
float3 col = cHot * core + cAmber * (corona * 0.78 + rays * 0.95) + cRose * (corona * 0.30 * r);
col *= PCol;
float alpha = saturate((core * 0.95 + corona * 0.58 + rays * 0.52) * clip * PAlpha);
float expGuard = clamp(InvExposure.x, 0.36, 1.85);
return float4(col * expGuard, alpha);
"""

    # 5. M_Moth_LullabyWave: crisp delicate concentric golden-amber, rose & lavender hypnotic soundwave ripples!
    hlsl_wave = r"""
float2 p = UV * 2.0 - 1.0;
float r = length(p);
if (r > 0.99) return float4(0, 0, 0, 0);
float ang = atan2(p.y, p.x);
float uAng = frac(ang / 6.2831853 + 0.5);

float n1 = Texture2DSample(NoiseTex, NoiseTexSampler, float2(uAng * 3.0 + Seconds * 0.25, r * 2.6 - Seconds * 1.05)).r;
float n2 = Texture2DSample(NoiseTex, NoiseTexSampler, float2(uAng * 6.0 - Seconds * 0.35, r * 4.2 - Seconds * 1.45)).r;
float turb = (n1 * 0.65 + n2 * 0.35 - 0.5) * 0.036;
float rW = r + turb;

// Delicate thin acoustic wave rings (zero white-out donut bloat!)
float ringOuter = exp(-pow((rW - 0.86) / 0.032, 2.0));
float ringMid   = exp(-pow((rW - 0.71) / 0.028, 2.0)) * 0.82;
float ringInner = exp(-pow((rW - 0.56) / 0.025, 2.0)) * 0.52;
float haze = smoothstep(0.32, 0.72, r) * (1.0 - smoothstep(0.86, 0.98, r)) * (0.08 + 0.12 * n1);

float borderClip = 1.0 - smoothstep(0.92, 0.99, r);
float centerClip = smoothstep(0.10, 0.24, r);
float shimmer = 0.82 + 0.26 * sin(ang * 12.0 + Seconds * 4.2 + n2 * 3.14);

float3 cAmber = float3(1.65, 0.82, 0.18);
float3 cRose  = float3(1.38, 0.22, 0.48);
float3 cLav   = float3(0.95, 0.42, 1.55);

float3 col = cAmber * ringOuter * shimmer + cRose * ringMid + cLav * (ringInner + haze);
float peak = max(ringOuter, max(ringMid, ringInner));
col /= max(0.40, peak + haze + 0.18);
col *= (1.05 + 0.35 * peak) * PCol;

float alpha = saturate((ringOuter * 0.88 + ringMid * 0.72 + ringInner * 0.48 + haze * 0.34) * borderClip * centerClip * PAlpha);
float expGuard = clamp(InvExposure.x, 0.35, 1.85);
return float4(col * expGuard, alpha);
"""

    mats = {}
    stats = {}
    for name, bm, code, df, cf in (
        ("M_Moth_WindSlash",   u.BlendMode.BLEND_TRANSLUCENT, hlsl_wind,  8.0,  False),
        ("M_Moth_ScaleDust",   u.BlendMode.BLEND_ADDITIVE,    hlsl_scale, 0.0,  False),
        ("M_Moth_SleepMist",   u.BlendMode.BLEND_TRANSLUCENT, hlsl_mist,  32.0, True),
        ("M_Moth_AmberCore",   u.BlendMode.BLEND_ADDITIVE,    hlsl_amber, 0.0,  False),
        ("M_Moth_LullabyWave", u.BlendMode.BLEND_TRANSLUCENT, hlsl_wave,  10.0, False),
    ):
        m, st = make_custom_float4_mat(name, bm, code, noise_tex, use_depth_fade=df, use_cam_fade=cf)
        mats[name] = m
        stats[name] = st
        u.log(f"[MOTH-VFX] Material ready: {name} ps={st['ps']} vs={st['vs']}")
    return mats, stats


# ============================================================================
# Niagara System Builder Helpers (Self-completing One-Shot & Continuous Layers)
# ============================================================================
def create_moth_system(name: str, bounds_min, bounds_max):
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

    # Configure SystemState -> Loop Behavior = Once (matches proven author_sanctuary_domain_vfx.py!)
    sys_loop = u.RainAssetEditor.read_input(s, "", "SystemUpdateScript", "SystemState", "Loop Behavior")
    sys_loop = sys_loop.replace("NewEnumerator0", "NewEnumerator1").replace('"Infinite"', '"Once"')
    put(s, "", "SystemUpdateScript", "SystemState", "Loop Behavior", sys_loop, "/Script/NiagaraEditor.NiagaraExt_StackInputData_Enum")

    # Add User.Scale & User.Intensity cleanly
    defaults = [
        {"name": "User.Scale", "type": FLOAT, "value": "(Value=1.0)"},
        {"name": "User.Intensity", "type": FLOAT, "value": "(Value=1.0)"},
    ]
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


def add_moth_emitter(
    s,
    e_name: str,
    mat,
    mode: str,           # "burst" or "rate"
    spawn_expr: str,     # burst count expr OR spawn rate expr
    spawn_time: float,   # for burst: delay in sec; for rate: loop duration in sec
    loop_duration: float,
    local_space: bool,
    spawn_map: dict,
    update_map: dict,
    alignment="CustomAlignment",
    facing="FaceCamera",
    pivot_y=0.5,
    max_dist=11000.0,
    sort_hint=1,
):
    enum_source = u.load_asset(ENUM_SOURCE)
    torch = u.load_asset(TORCH_SOURCE)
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
        "bInterpolatedSpawning": False,
        "bDeterminism": False,
    })

    # Configure EmitterState: Self lifecycle, Once loop behavior, explicit Loop Duration!
    for key, old, new in [("Life Cycle Mode", "System", "Self"), ("Loop Behavior", "Infinite", "Once")]:
        val = u.RainAssetEditor.read_input(enum_source, "Explosion", "EmitterUpdateScript", "EmitterState", key)
        put(s, e_name, "EmitterUpdateScript", "EmitterState", key,
            val.replace("NewEnumerator0", "NewEnumerator1").replace(f'"{old}"', f'"{new}"'),
            "/Script/NiagaraEditor.NiagaraExt_StackInputData_Enum")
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


# ============================================================================
# 1) NS_Moth_WingGust  (Attack #2: 绯尘翼风 — 5 Emitters, spawned @ f27 / 0.45s!)
#    +X forward, ±Y wingspan.
#    - t=0.02s: WindArcMain (5 curved rose-gold wind blades blasting forward!)
#    - t=0.03s: CrimsonScaleStorm (58 glittering diamond scales in 85° cone with flutter drag!)
#    - t=0.06s: SleepPollenMist (14 low-hugging hypnotic crimson-violet fog plumes lingering 2.6s!)
#    - t=0.45s: WindArcFollowup (3 secondary dust-fanning wind crescents!)
#    - t=0.46s: FollowupScaleStorm (28 follow-up glittering scale flakes!)
# ============================================================================
def build_ns_winggust(mats):
    s = create_moth_system("NS_Moth_WingGust", (-150, -450, -180), (620, 450, 260))
    sc = "max(0.3, User.Scale)"
    inten = "max(0.1, User.Intensity)"
    env_arc = smooth("0", ".12", N) + "*(1-" + smooth(".52", "1", N) + ")"
    env_sc = smooth("0", ".08", N) + "*(1-" + smooth(".62", "1", N) + ")"
    env_mist = smooth("0", ".14", N) + "*(1-" + smooth(".68", "1", N) + ")"

    # 1. WindArcMain (t = 0.02s -> 6 broad sweeping 3D-tilted crescent wind waves across 80° fan!)
    yaw_arc = f"(({SEED} - 0.5) * 1.25)"
    dir_arc = f"normalize(float3(cos({yaw_arc}), sin({yaw_arc}), -0.10 + ({VAR} - 0.5) * 0.28))"
    # Varied 3D banked facing so broad crescent arcs read cleanly from BOTH FPS front view AND 3/4 side view!
    face_arc = f"normalize(float3(0.42 + 0.25*{VAR2}, ({SEED} - 0.5) * 1.15, 0.68 + 0.28*({VAR} - 0.5)))"
    spd_arc = f"(540.0 + 240.0 * {VAR2}) * {sc}"
    add_moth_emitter(
        s, "WindArcMain", mats["M_Moth_WindSlash"], "burst", "6", 0.02, 0.90, True,
        {
            "Particles.Lifetime": (FLOAT, f"0.38 + 0.14 * {VAR}"),
            "Particles.OriginPos": (POSITION, f"float3(38.0 + 18.0*{VAR2}, ({SEED}-0.5)*92.0, 10.0 + ({VAR}-0.5)*46.0) * {sc}"),
            "Particles.InitVel": (VEC3, f"{dir_arc} * {spd_arc}"),
            "Particles.Position": (POSITION, "Particles.OriginPos"),
            "Particles.Velocity": (VEC3, "Particles.InitVel"),
            "Particles.SpriteAlignment": (VEC3, dir_arc),
            "Particles.SpriteFacing": (VEC3, face_arc),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SpriteSize": (VEC2, f"float2(155, 118) * {sc}"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.86, 0.90, 0.90 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Position": (POSITION, "Particles.OriginPos + Particles.InitVel * ((1.0 - exp(-2.1 * Particles.Age)) / 2.1)"),
            "Particles.SpriteAlignment": (VEC3, dir_arc),
            "Particles.SpriteFacing": (VEC3, face_arc),
            "Particles.SpriteSize": (VEC2, f"float2(155.0 + 210.0 * pow({N}, 0.62), 118.0 + 96.0 * {N}) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, lerp(0.92, 0.62, {N}), lerp(0.92, 0.72, {N}), 0.84 * {env_arc} * {inten})"),
        },
        alignment="CustomAlignment", facing="CustomFacingVector", pivot_y=0.5, max_dist=10000.0, sort_hint=4,
    )

    # 2. CrimsonScaleStorm (t = 0.03s -> 58 glittering moth scale flakes bursting in 85° cone + fluttering hover!)
    yaw_s = f"(({SEED} - 0.5) * 1.48)"
    pit_s = f"(({VAR} - 0.52) * 0.62)"
    dir_s = f"normalize(float3(cos({yaw_s})*cos({pit_s}), sin({yaw_s})*cos({pit_s}), sin({pit_s})))"
    spd_s = f"(260.0 + 440.0 * pow({VAR2}, 0.85)) * {sc}"
    # Warm rose-crimson + champagne gold variety per particle
    is_gold = f"({VAR} > 0.68 ? 1.0 : 0.0)"
    c_scale = f"float4(lerp(1.0, 1.0, {is_gold}), lerp(0.28, 0.78, {is_gold}), lerp(0.50, 0.30, {is_gold}), 0.94 * {env_sc} * {inten})"
    add_moth_emitter(
        s, "CrimsonScaleStorm", mats["M_Moth_ScaleDust"], "burst", "58", 0.03, 1.80, True,
        {
            "Particles.Lifetime": (FLOAT, f"1.05 + 0.75 * {VAR}"),
            "Particles.OriginPos": (POSITION, f"float3(22.0 + 26.0*{VAR2}, ({SEED}-0.5)*145.0, ({VAR}-0.45)*58.0) * {sc}"),
            "Particles.InitVel": (VEC3, f"{dir_s} * {spd_s}"),
            "Particles.Position": (POSITION, "Particles.OriginPos"),
            "Particles.Velocity": (VEC3, "Particles.InitVel"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED}*360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SpriteSize": (VEC2, f"float2(5.5 + 7.5*{VAR2}, 7.0 + 9.0*{VAR2}) * {sc}"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, c_scale),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Position": (
                POSITION,
                f"Particles.OriginPos + Particles.InitVel * ((1.0 - exp(-2.3 * {AGE})) / 2.3) "
                f"+ float3(sin({AGE}*4.2 + {ANG})*12.0, cos({AGE}*3.7 + {ANG})*16.0, -28.0*{AGE} + sin({AGE}*5.1 + {ANG})*10.0) * {N} * {sc}"
            ),
            "Particles.SpriteRotation": (FLOAT, f"{SEED}*360.0 + {AGE} * (140.0 - 280.0*{VAR})"),
            "Particles.SpriteSize": (VEC2, f"float2(5.5 + 7.5*{VAR2}, 7.0 + 9.0*{VAR2}) * (0.75 + 0.35*sin({AGE}*9.0+{ANG})) * (1.0 - 0.45*{N}) * {sc}"),
            "Particles.Color": (COLOR, c_scale),
        },
        alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=9000.0, sort_hint=5,
    )

    # 3. SleepPollenMist (t = 0.06s -> 16 low-hugging crimson-violet hypnotic pollen fog plumes lingering ~2.6s!)
    yaw_m = f"(({SEED} - 0.5) * 1.42)"
    dist_m = f"(120.0 + 300.0 * pow({VAR}, 0.78)) * {sc}"
    add_moth_emitter(
        s, "SleepPollenMist", mats["M_Moth_SleepMist"], "burst", "16", 0.06, 3.10, True,
        {
            "Particles.Lifetime": (FLOAT, f"2.35 + 0.65 * {VAR2}"),
            "Particles.OriginPos": (POSITION, f"float3(48.0, ({SEED}-0.5)*105.0, -6.0 + ({VAR}-0.5)*34.0) * {sc}"),
            "Particles.InitVel": (VEC3, f"float3(cos({yaw_m})*{dist_m}, sin({yaw_m})*{dist_m}, -20.0 - 14.0*{VAR2})"),
            "Particles.Position": (POSITION, "Particles.OriginPos"),
            "Particles.Velocity": (VEC3, "float3(0,0,0)"),
            "Particles.SpriteRotation": (FLOAT, f"{VAR}*360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SpriteSize": (VEC2, f"float2(78.0, 78.0) * {sc}"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.85, 0.92, 0.56 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, VAR),
        },
        {
            "Particles.Position": (
                POSITION,
                f"Particles.OriginPos + Particles.InitVel * (1.0 - exp(-2.4 * {AGE})) "
                f"+ float3(0, sin({AGE}*1.3 + {ANG})*18.0, 14.0 * {N}) * {sc}"
            ),
            "Particles.SpriteRotation": (FLOAT, f"{VAR}*360.0 + {AGE}*(18.0 - 36.0*{SEED})"),
            "Particles.SpriteSize": (VEC2, f"float2(88.0 + 148.0 * pow({N}, 0.55), 78.0 + 128.0 * pow({N}, 0.55)) * (0.82 + 0.36*{VAR2}) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.84, 0.92, 0.52 * {env_mist} * {inten})"),
        },
        alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=8500.0, sort_hint=2,
    )

    # 4. WindArcFollowup (t = 0.45s -> secondary 3D-banked wing fan crescents @ f56..f64!)
    yaw_a2 = f"(({SEED} - 0.5) * 1.12)"
    dir_a2 = f"normalize(float3(cos({yaw_a2}), sin({yaw_a2}), -0.08 + ({VAR} - 0.5) * 0.22))"
    face_a2 = f"normalize(float3(0.45, ({SEED} - 0.5) * 1.05, 0.72))"
    add_moth_emitter(
        s, "WindArcFollowup", mats["M_Moth_WindSlash"], "burst", "4", 0.45, 1.10, True,
        {
            "Particles.Lifetime": (FLOAT, f"0.34 + 0.12 * {VAR}"),
            "Particles.OriginPos": (POSITION, f"float3(34.0, ({SEED}-0.5)*72.0, 14.0 + ({VAR}-0.5)*34.0) * {sc}"),
            "Particles.InitVel": (VEC3, f"{dir_a2} * (420.0 + 160.0 * {VAR2}) * {sc}"),
            "Particles.Position": (POSITION, "Particles.OriginPos"),
            "Particles.Velocity": (VEC3, "Particles.InitVel"),
            "Particles.SpriteAlignment": (VEC3, dir_a2),
            "Particles.SpriteFacing": (VEC3, face_a2),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SpriteSize": (VEC2, f"float2(128, 96) * {sc}"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.82, 0.88, 0.72 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, VAR2),
        },
        {
            "Particles.Position": (POSITION, "Particles.OriginPos + Particles.InitVel * ((1.0 - exp(-2.3 * Particles.Age)) / 2.3)"),
            "Particles.SpriteAlignment": (VEC3, dir_a2),
            "Particles.SpriteFacing": (VEC3, face_a2),
            "Particles.SpriteSize": (VEC2, f"float2(128.0 + 160.0 * pow({N}, 0.65), 96.0 + 68.0 * {N}) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.78, 0.86, 0.66 * {env_arc} * {inten})"),
        },
        alignment="CustomAlignment", facing="CustomFacingVector", pivot_y=0.5, max_dist=10000.0, sort_hint=4,
    )

    # 5. FollowupScaleStorm (t = 0.46s -> 28 secondary shimmering scales!)
    add_moth_emitter(
        s, "FollowupScaleStorm", mats["M_Moth_ScaleDust"], "burst", "28", 0.46, 1.90, True,
        {
            "Particles.Lifetime": (FLOAT, f"0.95 + 0.55 * {VAR}"),
            "Particles.OriginPos": (POSITION, f"float3(20.0, ({SEED}-0.5)*130.0, ({VAR}-0.4)*48.0) * {sc}"),
            "Particles.InitVel": (VEC3, f"{dir_s} * (200.0 + 310.0 * {VAR2}) * {sc}"),
            "Particles.Position": (POSITION, "Particles.OriginPos"),
            "Particles.Velocity": (VEC3, "Particles.InitVel"),
            "Particles.SpriteRotation": (FLOAT, f"{VAR}*360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SpriteSize": (VEC2, f"float2(5.0 + 6.0*{VAR2}, 6.5 + 7.5*{VAR2}) * {sc}"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, c_scale),
            "Particles.MaterialRandom": (FLOAT, VAR),
        },
        {
            "Particles.Position": (
                POSITION,
                f"Particles.OriginPos + Particles.InitVel * ((1.0 - exp(-2.5 * {AGE})) / 2.5) "
                f"+ float3(sin({AGE}*3.8 + {ANG})*10.0, cos({AGE}*3.4 + {ANG})*14.0, -22.0*{AGE}) * {N} * {sc}"
            ),
            "Particles.SpriteRotation": (FLOAT, f"{VAR}*360.0 + {AGE} * (110.0 - 220.0*{SEED})"),
            "Particles.SpriteSize": (VEC2, f"float2(5.0 + 6.0*{VAR2}, 6.5 + 7.5*{VAR2}) * (1.0 - 0.45*{N}) * {sc}"),
            "Particles.Color": (COLOR, c_scale),
        },
        alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=9000.0, sort_hint=5,
    )

    return save_asset(s)


# ============================================================================
# 2) NS_Moth_Lullaby  (Attack #3: 琥珀催眠礼赞 — 5 Emitters, spawned @ f16 / 0.267s!)
#    Timeline relative to spawn at f16 (0.267s):
#      t=0.00..1.03s (f16..f78): Radiant AmberCoreHeart beacon + inward GatherMotes + 2 hypnotic
#                                ChannelPulseRings drawing FPS aim right onto chest weakpoint!
#      t=1.03..1.16s (f78..f86): Rapid critical compression flare on AmberCoreHeart!
#      t=1.16s (EXACT f86!):     NovaShockwaveRings + NovaPollenBurst blast straight forward (+X)!
# ============================================================================
def build_ns_lullaby(mats):
    s = create_moth_system("NS_Moth_Lullaby", (-220, -480, -240), (760, 480, 320))
    sc = "max(0.3, User.Scale)"
    inten = "max(0.1, User.Intensity)"
    env_soft = smooth("0", ".12", N) + "*(1-" + smooth(".62", "1", N) + ")"
    env_blast = smooth("0", ".08", N) + "*(1-" + smooth(".55", "1", N) + ")"

    # 1. AmberCoreHeart (t=0.00s -> tight jewel-like golden-amber chest weakpoint starburst for 1.24s!)
    core_pulse = f"(1.0 + 0.18*sin({AGE}*14.0) + 0.72*exp(-pow(({AGE}-1.12)/0.075, 2.0)))"
    core_env = f"{smooth('0', '.14', N)} * (1.0 - {smooth('.90', '1.0', N)})"
    add_moth_emitter(
        s, "AmberCoreHeart", mats["M_Moth_AmberCore"], "burst", "2", 0.0, 1.35, True,
        {
            "Particles.Lifetime": (FLOAT, "1.24"),
            "Particles.Position": (POSITION, f"float3(22.0 + 2.0*{SEED}, 0.0, -4.0) * {sc}"),
            "Particles.Velocity": (VEC3, "float3(0,0,0)"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED}*180.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SpriteSize": (VEC2, f"float2(38.0, 38.0) * {sc}"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.90, 0.72, 0.88 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Position": (POSITION, f"float3(22.0 + 2.0*{SEED}, 0.0, -4.0) * {sc}"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED}*180.0 + {AGE} * (({SEED}>0.5)?42.0:-36.0)"),
            "Particles.SpriteSize": (VEC2, f"float2(36.0 + 18.0*{SEED}, 36.0 + 18.0*{SEED}) * {core_pulse} * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, lerp(0.84, 0.98, exp(-pow(({AGE}-1.12)/0.08, 2.0))), 0.65, 0.82 * {core_env} * {inten})"),
        },
        alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=12000.0, sort_hint=5,
    )

    # 2. ChannelGatherMotes (continuous SpawnRate=64 for first 1.12s -> golden-rose motes spiral INTO chest core!)
    in_ang = f"({ANG} + {AGE} * (3.8 + 2.4*{VAR}) * (({SEED}>0.5)?1.0:-1.0))"
    in_r = f"lerp(145.0 + 55.0*{SEED}, 8.0, pow({N}, 0.76)) * {sc}"
    in_x = f"lerp(-25.0 + 115.0*{VAR2}, 22.0, pow({N}, 0.72)) * {sc}"
    is_amb = f"({VAR} > 0.42 ? 1.0 : 0.0)"
    c_gather = f"float4(1.0, lerp(0.32, 0.78, {is_amb}), lerp(0.62, 0.16, {is_amb}), 0.94 * {env_soft} * {inten})"
    add_moth_emitter(
        s, "ChannelGatherMotes", mats["M_Moth_ScaleDust"], "rate", "Emitter.Age < 1.12 ? 64.0 : 0.0", 0.0, 1.80, True,
        {
            "Particles.Lifetime": (FLOAT, f"0.46 + 0.24 * {VAR}"),
            "Particles.Position": (POSITION, f"float3({in_x}, cos({in_ang})*{in_r}, sin({in_ang})*{in_r})"),
            "Particles.Velocity": (VEC3, "float3(0,0,0)"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED}*360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SpriteSize": (VEC2, f"float2(7.0 + 6.5*{VAR2}, 8.5 + 8.0*{VAR2}) * {sc}"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, c_gather),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Position": (POSITION, f"float3({in_x}, cos({in_ang})*{in_r}, sin({in_ang})*{in_r})"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED}*360.0 + {AGE}*180.0"),
            "Particles.SpriteSize": (VEC2, f"float2(7.0 + 6.5*{VAR2}, 8.5 + 8.0*{VAR2}) * lerp(1.1, 0.35, {N}) * {sc}"),
            "Particles.Color": (COLOR, c_gather),
        },
        alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=10000.0, sort_hint=4,
    )

    # 3. ChannelPulseRings (delicate thin hypnotic amber-violet rings @ 2.8/s during 0.12..1.05s contracting onto chest!)
    add_moth_emitter(
        s, "ChannelPulseRings", mats["M_Moth_LullabyWave"], "rate", "(Emitter.Age > 0.12 && Emitter.Age < 1.05) ? 2.8 : 0.0", 0.0, 1.80, True,
        {
            "Particles.Lifetime": (FLOAT, "0.52"),
            "Particles.Position": (POSITION, f"float3(34.0, 0.0, -4.0) * {sc}"),
            "Particles.Velocity": (VEC3, "float3(0,0,0)"),
            "Particles.SpriteFacing": (VEC3, "float3(1, 0, 0)"),
            "Particles.SpriteAlignment": (VEC3, "float3(0, 0, 1)"),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SpriteSize": (VEC2, f"float2(150, 150) * {sc}"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.88, 0.90, 0.42 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Position": (POSITION, f"float3(36.0 - 14.0 * {N}, 0.0, -4.0) * {sc}"),
            "Particles.SpriteFacing": (VEC3, "float3(1, 0, 0)"),
            "Particles.SpriteAlignment": (VEC3, "float3(0, 0, 1)"),
            "Particles.SpriteSize": (VEC2, f"float2(lerp(168.0, 44.0, pow({N}, 0.78)), lerp(168.0, 44.0, pow({N}, 0.78))) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.86, 0.92, 0.42 * {env_soft} * {inten})"),
        },
        alignment="CustomAlignment", facing="CustomFacingVector", pivot_y=0.5, max_dist=12000.0, sort_hint=3,
    )

    # 4. NovaShockwaveRings (t = 1.16s = EXACT f86 RELEASE BLAST! 4 staggered 3D telescoping sonic rings!)
    ring_idx = "frac(float(Particles.UniqueID) * 0.25)"
    ring_spd = f"(340.0 + 780.0 * {ring_idx}) * {sc}"
    add_moth_emitter(
        s, "NovaShockwaveRings", mats["M_Moth_LullabyWave"], "burst", "4", 1.16, 2.30, True,
        {
            "Particles.Lifetime": (FLOAT, f"0.68 + 0.14 * {ring_idx}"),
            "Particles.OriginPos": (POSITION, f"float3(26.0 + 36.0*{ring_idx}, 0.0, -2.0) * {sc}"),
            "Particles.InitVel": (VEC3, f"float3({ring_spd}, 0.0, -14.0 * {sc})"),
            "Particles.Position": (POSITION, "Particles.OriginPos"),
            "Particles.Velocity": (VEC3, "Particles.InitVel"),
            "Particles.SpriteFacing": (VEC3, "float3(1, 0, 0)"),
            "Particles.SpriteAlignment": (VEC3, "float3(0, 0, 1)"),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SpriteSize": (VEC2, f"float2(64, 64) * {sc}"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, f"float4(1.0, 0.92, 0.95, 0.92 * {inten})"),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Position": (POSITION, "Particles.OriginPos + Particles.InitVel * ((1.0 - exp(-1.05 * Particles.Age)) / 1.05)"),
            "Particles.SpriteFacing": (VEC3, "float3(1, 0, 0)"),
            "Particles.SpriteAlignment": (VEC3, "float3(0, 0, 1)"),
            "Particles.SpriteSize": (VEC2, f"float2(64.0 + (260.0 + 185.0*{ring_idx}) * pow({N}, 0.60), 64.0 + (260.0 + 185.0*{ring_idx}) * pow({N}, 0.60)) * {sc}"),
            "Particles.Color": (COLOR, f"float4(1.0, lerp(0.95, 0.72, {N}), lerp(0.85, 1.0, {N}), (0.90 - 0.16*{ring_idx}) * {env_blast} * {inten})"),
        },
        alignment="CustomAlignment", facing="CustomFacingVector", pivot_y=0.5, max_dist=12000.0, sort_hint=6,
    )

    # 5. NovaPollenBurst (t = 1.16s = EXACT f86 RELEASE! 75 radiant amber-pink psychic embers exploding forward!)
    yaw_b = f"(({SEED} - 0.5) * 1.28)"
    pit_b = f"(({VAR} - 0.50) * 0.90)"
    dir_b = f"normalize(float3(cos({yaw_b})*cos({pit_b}), sin({yaw_b})*cos({pit_b}), sin({pit_b})))"
    spd_b = f"(360.0 + 580.0 * pow({VAR2}, 0.78)) * {sc}"
    is_gold_b = f"({VAR} > 0.45 ? 1.0 : 0.0)"
    c_burst = f"float4(1.0, lerp(0.32, 0.82, {is_gold_b}), lerp(0.68, 0.18, {is_gold_b}), 0.96 * {env_blast} * {inten})"
    add_moth_emitter(
        s, "NovaPollenBurst", mats["M_Moth_ScaleDust"], "burst", "75", 1.16, 2.50, True,
        {
            "Particles.Lifetime": (FLOAT, f"0.75 + 0.55 * {VAR}"),
            "Particles.OriginPos": (POSITION, f"float3(24.0, ({SEED}-0.5)*34.0, -4.0 + ({VAR}-0.5)*28.0) * {sc}"),
            "Particles.InitVel": (VEC3, f"{dir_b} * {spd_b}"),
            "Particles.Position": (POSITION, "Particles.OriginPos"),
            "Particles.Velocity": (VEC3, "Particles.InitVel"),
            "Particles.SpriteRotation": (FLOAT, f"{SEED}*360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SpriteSize": (VEC2, f"float2(6.5 + 8.5*{VAR2}, 8.5 + 10.5*{VAR2}) * {sc}"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, c_burst),
            "Particles.MaterialRandom": (FLOAT, SEED),
        },
        {
            "Particles.Position": (
                POSITION,
                f"Particles.OriginPos + Particles.InitVel * ((1.0 - exp(-2.0 * {AGE})) / 2.0) "
                f"+ float3(0, cos({AGE}*4.8 + {ANG})*14.0, sin({AGE}*4.2 + {ANG})*14.0) * {N} * {sc}"
            ),
            "Particles.SpriteRotation": (FLOAT, f"{SEED}*360.0 + {AGE}*(180.0 - 360.0*{VAR})"),
            "Particles.SpriteSize": (VEC2, f"float2(6.5 + 8.5*{VAR2}, 8.5 + 10.5*{VAR2}) * (1.0 - 0.52*{N}) * {sc}"),
            "Particles.Color": (COLOR, c_burst),
        },
        alignment="Unaligned", facing="FaceCamera", pivot_y=0.5, max_dist=11000.0, sort_hint=7,
    )

    return save_asset(s)


def wire_niagara_anim_notify(anim_path: str, ns_asset, start_time_s: float, track_name: str, bone_name: str):
    """Add idempotent AnimNotify_PlayNiagaraEffect onto an AnimSequence via AnimationLibrary."""
    seq = u.load_asset(anim_path)
    if not seq:
        return {"ok": False, "reason": f"missing {anim_path}"}
    try:
        # Remove previous track if re-running idempotently
        existing_tracks = [str(n) for n in u.AnimationLibrary.get_animation_notify_track_names(seq)]
        if track_name in existing_tracks:
            u.AnimationLibrary.remove_animation_notify_track(seq, u.Name(track_name))
        u.AnimationLibrary.add_animation_notify_track(seq, u.Name(track_name), u.LinearColor(0.95, 0.35, 0.55, 1.0))
        notify_cls = getattr(u, "AnimNotify_PlayNiagaraEffect", None)
        if notify_cls is None:
            return {"ok": False, "reason": "AnimNotify_PlayNiagaraEffect class not exposed to Python"}
        notify = u.AnimationLibrary.add_animation_notify_event(seq, u.Name(track_name), float(start_time_s), notify_cls)
        if notify is None:
            return {"ok": False, "reason": "add_animation_notify_event returned None"}
        notify.set_editor_property("template", ns_asset)
        notify.set_editor_property("attached", True)
        notify.set_editor_property("socket_name", u.Name(bone_name))
        notify.set_editor_property("location_offset", u.Vector(0.0, 0.0, 0.0))
        notify.set_editor_property("rotation_offset", u.Rotator(0.0, 0.0, 0.0))
        EAL.save_loaded_asset(seq, False)
        u.log(f"[MOTH-VFX] Wired AnimNotify on {seq.get_name()} @ t={start_time_s:.3f}s -> {ns_asset.get_name()} (bone={bone_name})")
        return {"ok": True, "anim": seq.get_path_name(), "time_s": start_time_s, "ns": ns_asset.get_path_name(), "bone": bone_name}
    except Exception as exc:
        u.log_warning(f"[MOTH-VFX] AnimNotify wire warning on {anim_path}: {exc}")
        return {"ok": False, "reason": str(exc)}


def main():
    # Delete old Niagara systems first so material recreation has zero dangling references
    for ns_name in ("NS_Moth_WingGust", "NS_Moth_Lullaby"):
        ns_ap = f"{DEST}/{ns_name}"
        if EAL.does_asset_exist(ns_ap):
            EAL.delete_asset(ns_ap)

    mats, mat_stats = build_all_vfx_materials()
    ns_gust = build_ns_winggust(mats)
    ns_lull = build_ns_lullaby(mats)

    notify_gust = wire_niagara_anim_notify(f"{ANIM_DEST}/AS_CrimsonAntlerMoth_Attack_WingGust", ns_gust, 0.450, "VFX_WingGust", "root")
    notify_lull = wire_niagara_anim_notify(f"{ANIM_DEST}/AS_CrimsonAntlerMoth_Skill_Lullaby",   ns_lull, 0.267, "VFX_Lullaby",  "root")

    receipt = {
        "dest": DEST,
        "reused_texture": NOISE_TEX_PATH,
        "vram_delta_mb": 0.0,
        "materials": mat_stats,
        "niagara_systems": {
            "NS_Moth_WingGust": {
                "path": ns_gust.get_path_name(),
                "emitters": emitters(ns_gust),
                "compiled": True,
            },
            "NS_Moth_Lullaby": {
                "path": ns_lull.get_path_name(),
                "emitters": emitters(ns_lull),
                "compiled": True,
            },
        },
        "anim_notifies": {
            "Attack_WingGust": notify_gust,
            "Skill_Lullaby": notify_lull,
        },
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log("[MOTH-VFX] STEP2_COMPLETE: " + json.dumps(receipt))


if __name__ == "__main__":
    main()
