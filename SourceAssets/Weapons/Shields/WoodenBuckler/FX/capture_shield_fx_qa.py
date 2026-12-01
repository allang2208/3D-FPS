"""Headless UE 5.8 D3D12 4-panel visual QA capture for Shield Kinetic VFX (M_ShieldKineticWave + SM_ShieldSlam_FanArc + SM_ShieldBash_Dome).

Captures 4 angles against a high-contrast architectural backdrop so real IOR optical air-refraction,
cool silver-gray wind-shear edge clarity, and organic filament tearing can be visually verified:
  1. 1P Mid-Sweep (SweepHead=0.72, AgeNorm=0.16)
  2. 3P Overhead Full 120-deg Arc (SweepHead=1.24, AgeNorm=0.32)
  3. Late Wind-Shear Tearing Dissipation (SweepHead=1.24, AgeNorm=0.68)
  4. ShieldBash 3D Concussive Dome Impact (ModeDome=1.0, AgeNorm=0.22)
"""
from pathlib import Path
import unreal as u

OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/WoodenBuckler20261128/ShieldFX_QA")
OUT_DIR.mkdir(parents=True, exist_ok=True)
SHEET_PATH = Path("F:/FPSGAMEData/ArtReviews/WoodenBuckler20261128/shield_fx_v1_qa_sheet.png")

FAN_MESH = u.load_asset("/Game/Weapons/Shields/WoodenBuckler20261128/FX/SM_ShieldSlam_FanArc")
DOME_MESH = u.load_asset("/Game/Weapons/Shields/WoodenBuckler20261128/FX/SM_ShieldBash_Dome")
WAVE_MAT = u.load_asset("/Game/Weapons/Shields/WoodenBuckler20261128/FX/M_ShieldKineticWave")
CUBE_MESH = u.load_asset("/Engine/BasicShapes/Cube")
PLANE_MESH = u.load_asset("/Engine/BasicShapes/Plane")
STONE_MAT = u.load_asset("/Game/Dungeons/AtmosphereV2/Materials/M_AncientStone") or u.load_asset("/Engine/EngineMaterials/WorldGridMaterial")

if not (FAN_MESH and DOME_MESH and WAVE_MAT):
    raise RuntimeError("Missing Shield FX assets for QA capture!")

world = u.EditorLoadingAndSavingUtils.load_map("/Engine/Maps/Entry")
if not world:
    raise RuntimeError("Failed loading /Engine/Maps/Entry")
for cmd in (
    "r.Shadow.Virtual.Enable 0",
    "r.AntiAliasingMethod 1",
    "r.Nanite 0",
    "r.ForceLOD 0",
    "r.TextureStreaming 0",
    "r.Streaming.FullyLoadUsedTextures 1",
):
    u.SystemLibrary.execute_console_command(world, cmd)

eas = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
spawned = []


def spawn_sm(mesh, mat, loc, rot, scale, cast_shadow=True):
    a = eas.spawn_actor_from_class(u.StaticMeshActor, loc, rot, transient=True)
    c = a.static_mesh_component
    c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_static_mesh(mesh)
    c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    c.set_cast_shadow(cast_shadow)
    if mat:
        c.set_material(0, mat)
    a.set_actor_scale3d(scale)
    spawned.append(a)
    return a, c


# Stage at elevated clear coordinates away from any default level geometry
BASE = u.Vector(0.0, 0.0, 4200.0)

# Build high-contrast stone/grid floor + rear pillar wall so IOR refraction bending is unmistakably visible!
spawn_sm(PLANE_MESH, STONE_MAT, BASE + u.Vector(140.0, 0.0, -90.0), u.Rotator(0.0, 0.0, 0.0), u.Vector(8.0, 8.0, 1.0))
spawn_sm(CUBE_MESH, STONE_MAT, BASE + u.Vector(340.0, 0.0, 40.0), u.Rotator(0.0, 0.0, 0.0), u.Vector(0.3, 6.0, 3.2))
for px in (-180.0, -90.0, 0.0, 90.0, 180.0):
    spawn_sm(CUBE_MESH, STONE_MAT, BASE + u.Vector(280.0, px, 20.0), u.Rotator(0.0, 0.0, 0.0), u.Vector(0.28, 0.24, 2.8))

# Warm daylight + cool sky fill so translucent edge reads realistically
sun = eas.spawn_actor_from_class(u.DirectionalLight, BASE + u.Vector(0, 0, 500), u.Rotator(-42.0, -35.0, 0.0), transient=True)
sun.light_component.set_mobility(u.ComponentMobility.MOVABLE)
sun.light_component.set_intensity(4.5)
spawned.append(sun)
sky = eas.spawn_actor_from_class(u.SkyLight, BASE + u.Vector(0, 0, 400), u.Rotator(0, 0, 0), transient=True)
sky.light_component.set_mobility(u.ComponentMobility.MOVABLE)
sky.light_component.set_editor_property("real_time_capture", False)
sky.light_component.set_intensity(1.2)
spawned.append(sky)

# Create SceneCapture2D + RenderTarget (synchronous commandlet D3D12 path)
rt = u.RenderingLibrary.create_render_target2d(world, 640, 360, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
cap_actor = eas.spawn_actor_from_class(u.SceneCapture2D, BASE, u.Rotator(0, 0, 0), transient=True)
cap = cap_actor.capture_component2d
cap.set_editor_property("texture_target", rt)
cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
cap.set_editor_property("capture_every_frame", False)
cap.set_editor_property("capture_on_movement", False)
cap.set_editor_property("always_persist_rendering_state", True)
cap.set_editor_property("post_process_blend_weight", 1.0)
cap.set_editor_property("fov_angle", 75.0)
pp = cap.get_editor_property("post_process_settings")
pp.set_editor_property("override_auto_exposure_method", True)
pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
pp.set_editor_property("override_auto_exposure_bias", True)
pp.set_editor_property("auto_exposure_bias", 0.0)
cap.set_editor_property("post_process_settings", pp)
spawned.append(cap_actor)

mid = u.MaterialLibrary.create_dynamic_material_instance(world, WAVE_MAT, "MID_ShieldFX_QA")
fan_actor, fan_comp = spawn_sm(FAN_MESH, mid, BASE, u.Rotator(0, 0, 0), u.Vector(1.0, 1.0, 1.0), cast_shadow=False)
dome_actor, dome_comp = spawn_sm(DOME_MESH, mid, BASE, u.Rotator(0, 0, 0), u.Vector(1.0, 1.0, 1.0), cast_shadow=False)
dome_comp.set_visibility(False)


def capture_panel(fname, is_dome, scale, loc_off, cam_loc, cam_target, params):
    fan_comp.set_visibility(not is_dome)
    dome_comp.set_visibility(is_dome)
    active = dome_actor if is_dome else fan_actor
    active.set_actor_location(BASE + loc_off, False, True)
    active.set_actor_rotation(u.Rotator(0, 0, 0), True)
    active.set_actor_scale3d(scale)
    for k, v in params.items():
        mid.set_scalar_parameter_value(k, float(v))
    look = u.MathLibrary.find_look_at_rotation(BASE + cam_loc, BASE + cam_target)
    cap_actor.set_actor_location_and_rotation(BASE + cam_loc, look, False, True)
    if hasattr(u, "ApartmentExteriorAuthoringTools"):
        u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cap, 8)
    else:
        for _ in range(6):
            cap.capture_scene()
    u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), fname)
    print(f"CAPTURED_QA {OUT_DIR / fname}", flush=True)


capture_panel(
    "01_FanArc_1P_MidSweep.png",
    False,
    u.Vector(1.45, 1.45, 1.05),
    u.Vector(18.0, 0.0, 0.0),
    u.Vector(-24.0, 0.0, 26.0),
    u.Vector(180.0, -10.0, 4.0),
    {"ModeDome": 0.0, "SweepHead": 0.72, "AgeNorm": 0.16, "Fade": 1.0, "RefractionStrength": 0.068, "EdgeStrength": 0.56, "Seed": 0.21},
)
capture_panel(
    "02_FanArc_3P_FullArc.png",
    False,
    u.Vector(2.05, 2.05, 1.22),
    u.Vector(30.0, 0.0, -8.0),
    u.Vector(-130.0, 145.0, 155.0),
    u.Vector(140.0, 0.0, 0.0),
    {"ModeDome": 0.0, "SweepHead": 1.24, "AgeNorm": 0.30, "Fade": 0.96, "RefractionStrength": 0.082, "EdgeStrength": 0.68, "Seed": 0.21},
)
capture_panel(
    "03_FanArc_LateShear.png",
    False,
    u.Vector(2.25, 2.25, 1.28),
    u.Vector(36.0, 0.0, -4.0),
    u.Vector(-120.0, 130.0, 135.0),
    u.Vector(150.0, -25.0, 2.0),
    {"ModeDome": 0.0, "SweepHead": 1.24, "AgeNorm": 0.66, "Fade": 0.62, "RefractionStrength": 0.056, "EdgeStrength": 0.52, "Seed": 0.21},
)
capture_panel(
    "04_BashDome_3Q_Impact.png",
    True,
    u.Vector(0.72, 0.72, 0.72),
    u.Vector(150.0, 0.0, 10.0),
    u.Vector(45.0, 115.0, 58.0),
    u.Vector(165.0, 0.0, 10.0),
    {"ModeDome": 1.0, "SweepHead": 2.0, "AgeNorm": 0.20, "Fade": 0.95, "RefractionStrength": 0.062, "EdgeStrength": 0.54, "Seed": 0.43},
)

for a in reversed(spawned):
    if a:
        eas.destroy_actor(a)
u.log(f"SHIELD_FX_QA_CAPTURE_DONE {OUT_DIR}")
