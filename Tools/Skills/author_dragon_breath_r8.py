"""UE 5.8 authoring script for Dragon Breath R8.4 (Clean 1P Edition):
1. True non-periodic 3D Hash FBM + 2-stage domain-warped material shaders (zero Gyroid dots/sponge holes).
2. Chaotic gusting fluid injection + boosted vorticity/buoyancy/turbulence in active Range2x20261019/NS_DragonVolume
   (preserves 100% of 9-ray wall occlusion, range, cone angle, pre-warm Strength=0 invisibility, and C++ gameplay contract).
3. Clean, restrained fine ember sparks (DragonSparks):
   - MinCameraDistance=190cm + mid-jet upward-only spawn eliminates 1P foreground laser needles & floor clutter.
   - Removes DragonSharpTongues flat 2D flame cards (R8 3D Hash FBM volume already carries crisp organic 3D folds
     without 2D sprite pop-in or AfterTranslucent edge artifacts).
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
sys.path.insert(0, str(ROOT / "Tools/Skills"))

from build_fireball_assets import API, LIB, ref, emitters, setdata, put, assignments
from build_fireball_torch_burn import setup_emitter
from build_fireball_flames import FLOAT, VEC2, VEC3, POSITION, COLOR
from build_fireball_flight import expression
from build_fireball_slow_burn import smooth
from meteor_renderer_bindings import bind_impact_attributes

MAT_DEST = "/Game/Skills/DragonBreath20261013/VolumeV8"
SYS_PATH = "/Game/Skills/DragonBreath20261013/Range2x20261019/NS_DragonVolume"
SRC_DIR = ROOT / "SourceAssets/DragonBreath20261013/VolumeV8R8_20261128"
PROD_DIR = Path("F:/FPSGAMEData/ArtProduction/DragonBreathR8_20261128")
REVISION = "DragonBreathVolumeV8R8_20261128"

SPARK_MAT_PATH = "/Game/Skills/FireMagic20260921/MeteorCataclysmR8/M_MeteorSparkR8"
TONGUE_MAT_PATH = "/Game/Skills/FireMagic20260921/MeteorCataclysmR8/MI_MeteorTrailFlameR9"

EAL = u.EditorAssetLibrary
VEC4 = "/Script/CoreUObject.Vector4f"
HLSL_KIND = "/Script/NiagaraEditor.NiagaraExt_StackInputData_HlslExpression"

# Non-periodic per-particle + time-varying hashes (replaces uniform golden-ratio sequence)
H1 = "frac(sin(float(Particles.UniqueID)*12.9898+Emitter.Age*19.31)*43758.5453)"
H2 = "frac(sin(float(Particles.UniqueID)*78.2330+Emitter.Age*37.17)*24634.6345)"
H3 = "frac(sin(float(Particles.UniqueID)*39.4250+Emitter.Age*53.89)*65432.1234)"
H4 = "frac(sin(float(Particles.UniqueID)*93.7190+Emitter.Age*11.43)*19283.7465)"
# Stable per-particle random (constant over lifetime in UpdateScript)
P1 = "frac(sin(float(Particles.UniqueID)*41.137)*17389.13)"
P2 = "frac(sin(float(Particles.UniqueID)*63.719)*28193.71)"
P3 = "frac(sin(float(Particles.UniqueID)*27.493)*31957.37)"


def sha256(path: Path) -> str:
    if not path.is_file():
        return ""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def disk_uasset(asset_path: str) -> Path:
    return ROOT / "Content" / (asset_path.split(".")[0].removeprefix("/Game/") + ".uasset")


def find_or_create_node(mat, cls, tag: str):
    for node in LIB.get_material_expressions(mat):
        if isinstance(node, cls) and str(node.get_editor_property("desc")) == tag:
            return node
    node = LIB.create_material_expression(mat, cls)
    node.set_editor_property("desc", tag)
    return node


def configure_custom(mat, tag: str, code: str, input_specs: dict, out_type):
    node = find_or_create_node(mat, u.MaterialExpressionCustom, tag)
    pins = []
    for name in input_specs.keys():
        pin = u.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    node.set_editor_property("inputs", pins)
    node.set_editor_property("output_type", out_type)
    node.set_editor_property("code", code)
    for name, (src_expr, src_pin) in input_specs.items():
        if not LIB.connect_material_expressions(src_expr, src_pin, node, name):
            raise RuntimeError(f"{tag}: failed to wire {name}")
    return node


def ray_limit_expr(yaw_expr: str) -> str:
    ray = f"clamp(int(floor((({yaw_expr})/max(.01,User.HalfAngle)+1)*4+.5)),0,8)"
    limit = "User.Ray8"
    for i in reversed(range(8)):
        limit = f"(({ray}=={i})?User.Ray{i}:{limit})"
    return f"min(User.Range,{limit})"


def upgrade_volume_material():
    base = u.load_asset(f"{MAT_DEST}/M_DragonVolumeFlame_R2")
    mi = u.load_asset(f"{MAT_DEST}/MI_DragonVolumeFlame_R2")
    if not base or not mi:
        raise RuntimeError("Missing M_DragonVolumeFlame_R2 or MI_DragonVolumeFlame_R2")

    nodes_by_name = {e.get_name(): e for e in LIB.get_material_expressions(base)}
    vol_tex = nodes_by_name.get("MaterialExpressionTextureSampleParameterVolume_0")
    local_uvw = nodes_by_name.get("MaterialExpressionStaticSwitchParameter_1")
    grid_extents = nodes_by_name.get("MaterialExpressionVectorParameter_5")
    density_switch = nodes_by_name.get("MaterialExpressionStaticSwitchParameter_0")
    color_switch = nodes_by_name.get("MaterialExpressionStaticSwitchParameter_2")
    opacity_switch = nodes_by_name.get("MaterialExpressionStaticSwitchParameter_3")
    density_offset = nodes_by_name.get("MaterialExpressionScalarParameter_3")
    temp_offset = nodes_by_name.get("MaterialExpressionScalarParameter_6")
    temp_range = nodes_by_name.get("MaterialExpressionScalarParameter_7")
    color_min = nodes_by_name.get("MaterialExpressionScalarParameter_9")
    color_max = nodes_by_name.get("MaterialExpressionScalarParameter_10")

    missing = [k for k, v in {
        "VolumeTex": vol_tex, "LocalUVW": local_uvw, "GridExtents": grid_extents,
        "DensitySwitch": density_switch, "ColorSwitch": color_switch, "OpacitySwitch": opacity_switch,
        "DensityOffset": density_offset, "TempOffset": temp_offset, "TempRange": temp_range,
        "ColorMin": color_min, "ColorMax": color_max,
    }.items() if v is None]
    if missing:
        raise RuntimeError("Missing expected nodes in M_DragonVolumeFlame_R2: " + ", ".join(missing))

    time_node = find_or_create_node(base, u.MaterialExpressionTime, "DragonVolume.Time.R7")

    # 0. Pre-sample non-periodic 3D Hash FBM domain warp (zero extra volume texture samples)
    warp_node = configure_custom(
        base, "DragonVolume.DomainWarp.R7",
        (SRC_DIR / "DragonFlameWarpR8.hlsl").read_text(encoding="utf-8"),
        {"LocalUVW": (local_uvw, ""), "GridExtents": (grid_extents, "RGB"), "T": (time_node, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    if not LIB.connect_material_expressions(warp_node, "", vol_tex, "UVs"):
        raise RuntimeError("Failed to bind R8 DomainWarp -> VolumeTex.UVs")

    # 1. True non-periodic 3D domain-warped FBM fiery blackbody color ramp
    color_ramp = configure_custom(
        base, "DragonVolume.ColorRamp.R2",
        (SRC_DIR / "DragonFlameColorR8.hlsl").read_text(encoding="utf-8"),
        {
            "Temperature": (vol_tex, "G"),
            "Density": (vol_tex, "R"),
            "LocalUVW": (local_uvw, ""),
            "GridExtents": (grid_extents, "RGB"),
            "T": (time_node, ""),
            "ColorMin": (color_min, ""),
            "ColorMax": (color_max, ""),
        },
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    for pin in ("True", "False"):
        if not LIB.connect_material_expressions(color_ramp, "", color_switch, pin):
            raise RuntimeError("Failed to bind R8 ColorRamp -> ColorSwitch." + pin)

    # 2. Smooth translucent non-dotted flame extinction
    ext_node = configure_custom(
        base, "DragonVolume.Extinction.R7",
        (SRC_DIR / "DragonFlameExtinctionR8.hlsl").read_text(encoding="utf-8"),
        {
            "Temperature": (vol_tex, "G"),
            "LocalUVW": (local_uvw, ""),
            "GridExtents": (grid_extents, "RGB"),
            "T": (time_node, ""),
            "TempOffset": (temp_offset, ""),
            "TempRange": (temp_range, ""),
        },
        u.CustomMaterialOutputType.CMOT_FLOAT1,
    )
    for pin in ("True", "False"):
        if not LIB.connect_material_expressions(ext_node, "", opacity_switch, pin):
            raise RuntimeError("Failed to bind R8 Extinction -> OpacitySwitch." + pin)

    # 3. Continuous feathery charcoal smoke density (zero Swiss-cheese dot holes)
    dens_node = configure_custom(
        base, "DragonVolume.DensityErosion.R7",
        (SRC_DIR / "DragonFlameDensityR8.hlsl").read_text(encoding="utf-8"),
        {
            "Density": (vol_tex, "R"),
            "Temperature": (vol_tex, "G"),
            "LocalUVW": (local_uvw, ""),
            "GridExtents": (grid_extents, "RGB"),
            "T": (time_node, ""),
            "DensityOffset": (density_offset, ""),
        },
        u.CustomMaterialOutputType.CMOT_FLOAT1,
    )
    for pin in ("True", "False"):
        if not LIB.connect_material_expressions(dens_node, "", density_switch, pin):
            raise RuntimeError("Failed to bind R8 DensityErosion -> DensitySwitch." + pin)

    EAL.set_metadata_tag(base, "DragonVolume.ColorCurve", REVISION)
    EAL.set_metadata_tag(base, "DragonVolume.ExtinctionCurve", REVISION)
    EAL.set_metadata_tag(base, "DragonVolume.DomainWarp", REVISION)

    LIB.set_material_instance_parent(mi, base)
    LIB.set_material_instance_scalar_parameter_value(mi, "DragonColorMin", 0.35)
    LIB.set_material_instance_scalar_parameter_value(mi, "DragonColorMax", 160.0)
    LIB.set_material_instance_vector_parameter_value(mi, "Smoke Color", u.LinearColor(0.34, 0.30, 0.27, 1.0))
    LIB.update_material_instance(mi)

    errors = [str(e) for e in LIB.recompile_material(base)]
    if errors:
        raise RuntimeError("M_DragonVolumeFlame_R2 compile failed:\n" + "\n".join(errors))

    for asset in (base, mi):
        if not EAL.save_loaded_asset(asset, False):
            raise RuntimeError("Save failed: " + asset.get_path_name())
        u.log("DRAGON_R8_MAT_SAVED " + asset.get_path_name())
    return base, mi


def upgrade_fluid_system():
    system = u.load_asset(SYS_PATH)
    if not system:
        raise RuntimeError("Missing " + SYS_PATH)

    spark_mat = u.load_asset(SPARK_MAT_PATH)
    if not spark_mat:
        raise RuntimeError("Missing Meteor R9 reusable spark material")

    # 1. Upgrade ParticleSourceEmitter for chaotic gusting, varied jet speeds/heat/radii, and vertical billowing
    en = "ParticleSourceEmitter"
    top = API.call_method("GetEmitterTopology", (ref(system, en),))
    spawn_mods = [str(m.get_editor_property("module_name")) for m in top.get_editor_property("particle_spawn_script").get_editor_property("modules")]
    upd_mods = [str(m.get_editor_property("module_name")) for m in top.get_editor_property("particle_update_script").get_editor_property("modules")]
    spawn_set = next((m for m in spawn_mods if m.startswith("SetVariables_")), None)
    upd_set = next((m for m in upd_mods if m.startswith("SetVariables_")), None)
    if not spawn_set or not upd_set:
        raise RuntimeError(f"Could not find SetVariables modules on {en}: spawn={spawn_mods} upd={upd_mods}")

    # Surging chaotic gust spawn rate (still 0 when EmissionScale=0)
    expression(
        system, en, "EmitterUpdateScript", "SpawnRate", "SpawnRate",
        "390*(0.76+0.36*sin(Emitter.Age*6.9)*cos(Emitter.Age*11.3)+0.20*sin(Emitter.Age*17.7))*saturate(User.EmissionScale)",
    )

    # Asymmetric meandering gust angle + full-width wild flame tongues (preserves imposing 90-deg coverage + chaos)
    gust = "(sin(Emitter.Age*4.3)*0.22+cos(Emitter.Age*7.9)*0.13)*User.HalfAngle"
    yaw = f"clamp((({H1}<0.52)?(({H1}+{H2}-1.0)*0.58*User.HalfAngle+{gust}):(({H2}*2.0-1.0)*User.HalfAngle*0.98)),-User.HalfAngle*0.98,User.HalfAngle*0.98)"
    pitch = f"(({H3}+{H4}-1.0)*0.165+0.030)"
    direction = f"normalize(User.Forward*cos({yaw})+User.Side*sin({yaw})+User.Up*{pitch})"
    limit = ray_limit_expr(yaw)
    speed = f"(1450+max(User.Range,500)*0.75)*(0.68+0.64*{H2})"
    core = f"({H1}<0.58)?(0.76+0.54*{H3}):(0.36+0.48*{H3})"

    for var, expr_txt in {
        "Particles.JetOrigin": "User.Origin",
        "Particles.JetDirection": direction,
        "Particles.JetSide": "User.Side",
        "Particles.JetUp": "User.Up",
        "Particles.JetLimit": limit,
        "Particles.JetSpeed": speed,
        "Particles.JetCore": core,
        "Particles.Lifetime": f"max(({limit})/({speed})+0.09,0.06)",
        "Particles.Position": "User.Origin",
        "Particles.Velocity": f"({direction})*({speed})",
    }.items():
        put(system, en, "ParticleSpawnScript", spawn_set, var, f'(HlslExpression="{expr_txt}")', HLSL_KIND)

    dist = "min(Particles.Age*Particles.JetSpeed,Particles.JetLimit)"
    prog = f"saturate(({dist})/max(User.Range,100.0))"
    # Multi-frequency per-particle chaotic curl + buoyant upward flame-tongue lift
    wobble = (
        f"(Particles.JetSide*(sin(Particles.Age*(6.5+5.5*{P1})+{P2}*6.283)+0.5*cos(Particles.Age*(13.0+6.0*{P3})+{P1}*6.283))"
        f"+Particles.JetUp*(cos(Particles.Age*(5.5+4.5*{P2})+{P3}*6.283)+0.45*sin(Particles.Age*(11.5+5.0*{P1})+{P2}*6.283)))*({dist})*0.044"
    )
    lift = f"Particles.JetUp*((0.032+0.085*{P3})*pow({prog},1.45)*({dist}))"
    put(system, en, "ParticleUpdateScript", upd_set, "Particles.Position", f'(HlslExpression="Particles.JetOrigin+Particles.JetDirection*({dist})+{wobble}+{lift}")', HLSL_KIND)
    put(system, en, "ParticleUpdateScript", upd_set, "Particles.Velocity", '(HlslExpression="Particles.JetDirection*Particles.JetSpeed")', HLSL_KIND)

    edge = "saturate((Particles.JetLimit-Particles.Age*Particles.JetSpeed)/max(25,User.CellSize*2))"
    expression(system, en, "ParticleUpdateScript", "SetFluidSourceAttributes", "Density", f"(0.15+0.14*{P2})*({edge})")
    expression(system, en, "ParticleUpdateScript", "SetFluidSourceAttributes", "Temperature", f"(2.6+2.6*Particles.JetCore)*(0.68+0.64*{P1})*({edge})")
    expression(system, en, "ParticleUpdateScript", "SetFluidSourceAttributes", "Velocity Scale", f"(0.64+0.26*{P3})*({edge})")
    expression(system, en, "ParticleUpdateScript", "SetFluidSourceAttributes", "Radius", f"max(User.CellSize*1.22,(9.5+({dist})*0.068)*(0.70+0.66*{P3}))")

    # 2. Boost Grid3D_Gas_Master_Emitter vorticity, turbulence & buoyancy via ConfigureFluidInputs
    grid = "Grid3D_Gas_Master_Emitter"
    fluid_changes = [
        {"emitter": grid, "module": "Grid3D_Gas_Buoyancy", "input": "TemperatureBuoyancy", "value": "(Value=0.145)"},
        {"emitter": grid, "module": "Grid3D_Turbulence001", "input": "Turbulence Gain", "value": "(X=310,Y=310,Z=320)"},
        {"emitter": grid, "module": "Grid3D_Turbulence001", "input": "Turbulence Frequency", "value": "(X=0.09,Y=0.13,Z=0.13)"},
        {"emitter": grid, "module": "Grid3D_Turbulence001", "input": "Turbulence Speed", "value": "(Value=1.55)"},
        {"emitter": grid, "module": "Grid3D_SmallScaleForce", "input": "Gain", "value": "(Value=44.0)"},
        {"emitter": grid, "module": "Grid3D_VorticityConfinementForce", "input": "VorticityMult", "value": "(Value=4.2)"},
    ]
    if not u.RainAssetEditor.configure_fluid_inputs(system, json.dumps(fluid_changes)):
        raise RuntimeError("RainAssetEditor.configure_fluid_inputs failed on Grid3D_Gas_Master_Emitter")
    u.log("DRAGON_R8_FLUID_CONFIGURED")

    # 3. Cleanly rebuild ONLY refined fine embers (DragonSparks); remove noisy 2D DragonSharpTongues cards
    existing = emitters(system)
    for extra in ("DragonSparks", "DragonSharpTongues"):
        if extra in existing:
            API.call_method("RemoveEmitter", (ref(system, extra),))
        for sc in ("ParticleSpawnScript", "ParticleUpdateScript"):
            EAL.remove_metadata_tag(system, "Fireball.Assignments." + extra + "." + sc)

    age = "Particles.Age"
    n_age = "Particles.NormalizedAge"
    live_gate = "saturate(User.Strength)*saturate(User.EmissionScale)"
    str_gate = "saturate(User.Strength)"

    # 3A. DragonSparks (R8.4 Clean 1P): restrained, delicate warm embers drifting smoothly WITH & ABOVE the flame flow.
    # - MinCameraDistance=190cm + spawn 130..240cm downrange keeps 1P camera completely free of foreground streaks.
    # - Strictly level-to-upward pitch (+0.04..+0.24) prevents messy sparks shooting downward into the floor below the jet.
    sp_yaw = f"(({H1}+{H2}-1.0)*User.HalfAngle*0.78)"
    sp_pitch = f"(0.04+0.20*{H3})"
    sp_dir = f"normalize(User.Forward*cos({sp_yaw})+User.Side*sin({sp_yaw})+User.Up*{sp_pitch})"
    sp_lim = ray_limit_expr(sp_yaw)
    sp_spd = f"(920.0+780.0*{H4})"
    sp_start = f"(130.0+110.0*{H4})"
    sp_life = f"min(0.28+0.30*{H3},max(({sp_lim}-{sp_start})/max({sp_spd}*0.75,200.0),0.08))"
    sp_travel = f"min({sp_start}+Particles.JetSpeed*(1.0-exp(-1.75*{age}))/1.75,Particles.JetLimit)"
    sp_curl = (
        f"Particles.JetSide*(sin({age}*(5.5+4.5*{P1})+{P2}*6.283)*({sp_travel})*0.026)"
        f"+Particles.JetUp*(({age}*{age})*(140.0+210.0*{P3})+cos({age}*(5.0+4.0*{P2})+{P1}*6.283)*({sp_travel})*0.020)"
    )
    sp_pos = f"Particles.JetOrigin+Particles.JetDirection*({sp_travel})+{sp_curl}"
    sp_vel = f"normalize(Particles.JetDirection*exp(-1.75*{age})+Particles.JetUp*(0.32*{n_age})+float3(0,0,0.001))"
    sp_twinkle = f"(0.72+0.28*sin({age}*32.0+{P1}*6.283))"
    sp_fade = f"{smooth('0','.12',n_age)}*(1.0-{smooth('.48','1',n_age)})"

    setup_emitter(system, "DragonSparks", spark_mat, 10, False)
    expression(system, "DragonSparks", "EmitterUpdateScript", "SpawnRate", "SpawnRate", f"65.0*{live_gate}")
    setdata("SetRendererData", u.NiagaraExt_RendererData, ref(system, "DragonSparks", renderer=0), {
        "SubImageSize": {"X": 1, "Y": 1},
        "bSubImageBlend": False,
        "PivotInUVSpace": {"X": 0.5, "Y": 0.5},
        "Alignment": "CustomAlignment",
        "FacingMode": "FaceCamera",
        "SortOrderHint": 3,
        "bCastShadows": False,
        "bEnableCameraDistanceCulling": True,
        "MinCameraDistance": 190.0,
        "MaxCameraDistance": 12000.0,
    })
    assignments(system, "DragonSparks", "ParticleSpawnScript", {
        "Particles.Lifetime": (FLOAT, sp_life),
        "Particles.JetOrigin": (POSITION, f"User.Origin+User.Up*(8.0+26.0*{H3})+User.Side*(({H2}-0.5)*28.0)"),
        "Particles.JetDirection": (VEC3, sp_dir),
        "Particles.JetSide": (VEC3, "User.Side"),
        "Particles.JetUp": (VEC3, "User.Up"),
        "Particles.JetLimit": (FLOAT, sp_lim),
        "Particles.JetSpeed": (FLOAT, sp_spd),
        "Particles.Position": (POSITION, f"User.Origin+({sp_dir})*{sp_start}"),
        "Particles.Velocity": (VEC3, f"({sp_dir})*({sp_spd})"),
        "Particles.SpriteAlignment": (VEC3, sp_dir),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(1.4+1.1*{H3},6.5+7.5*{H4})"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(2.1,1.0,0.16,0.72*{str_gate})"),
        "Particles.DynamicMaterialParameter": (VEC4, "float4(0,1,0,0)"),
    })
    assignments(system, "DragonSparks", "ParticleUpdateScript", {
        "Particles.Position": (POSITION, sp_pos),
        "Particles.SpriteAlignment": (VEC3, sp_vel),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(1.3+1.0*{P2},6.0+7.5*{P3})*float2(lerp(1.0,0.55,{n_age}),lerp(1.10,0.45,{n_age}))"),
        "Particles.Color": (COLOR, f"float4(2.15,lerp(1.02,0.14,{n_age}),lerp(0.18,0.008,{n_age}),0.74*{sp_fade}*{sp_twinkle}*{str_gate})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4({n_age},1.0,0,0)"),
    })

    bind_impact_attributes(system, ["DragonSparks"])

    EAL.set_metadata_tag(system, "DragonBreath.Revision", REVISION)
    if not u.RainAssetEditor.compile_rain(system, True):
        u.SystemLibrary.collect_garbage()
        if not u.RainAssetEditor.compile_rain(system, True):
            raise RuntimeError("NS_DragonVolume full compile failed")
    if not EAL.save_loaded_asset(system, False):
        raise RuntimeError("Save failed: " + system.get_path_name())
    u.log("DRAGON_R8_SYS_SAVED " + system.get_path_name())
    return system


def run():
    cmdline = str(u.SystemLibrary.get_command_line()).lower()
    if "-run=" not in cmdline and "-nullrhi" not in cmdline:
        les = u.get_editor_subsystem(u.LevelEditorSubsystem)
        if les and hasattr(les, "is_in_play_in_editor") and les.is_in_play_in_editor():
            raise RuntimeError("PIE_ACTIVE_ABORT")

    # Backup pre-R8 assets once
    backup_dir = PROD_DIR / "BeforeR7"
    backup_dir.mkdir(parents=True, exist_ok=True)
    for asset_path, bname in (
        (f"{MAT_DEST}/M_DragonVolumeFlame_R2", "M_DragonVolumeFlame_R2.uasset"),
        (f"{MAT_DEST}/MI_DragonVolumeFlame_R2", "MI_DragonVolumeFlame_R2.uasset"),
        (SYS_PATH, "Range2x_NS_DragonVolume.uasset"),
    ):
        src_f = disk_uasset(asset_path)
        dst_f = backup_dir / bname
        if src_f.is_file() and not dst_f.is_file():
            shutil.copy2(src_f, dst_f)

    base, mi = upgrade_volume_material()
    system = upgrade_fluid_system()

    entries = []
    for a in (base, mi, system):
        p = a.get_path_name().split(".")[0]
        f = disk_uasset(p)
        entries.append(dict(asset=p, file=str(f), size=f.stat().st_size if f.is_file() else 0, sha256=sha256(f)))

    PROD_DIR.mkdir(parents=True, exist_ok=True)
    receipt = dict(
        revision=REVISION + "_R84",
        plan="R8.4 Clean 1P: True 3D Hash FBM Material + Chaotic Gusting Fluid + Restrained Mid-Range Upward Embers (no 1P sprite clutter)",
        assets=entries,
        extra_volume_texture_samples=0,
        gameplay_modified=False,
        backup_dir=str(backup_dir),
    )
    receipt_path = PROD_DIR / "vfx-import-receipt.json"
    receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    u.log("DRAGON_R8_COMPLETE " + str(receipt_path))


if __name__ == "__main__":
    run()
