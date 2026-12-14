"""
Real UE 5.8 D3D12 Visual QA for Plan-A Physical Scope + 3D Bezel Edge Softening + Optical Eyebox Impulse!
Mounts the real SM_LPVO1to6X at exact ScopeADSEyeRelief::DistanceCM (7.0 cm) in front of the main camera,
runs the live secondary PiP SceneCapture2D -> M_PhysicalScopeLens (6x) + M_ScopePeripheralOptics post-process,
and captures Before vs After-Idle vs After-FullAuto-Peak + zoomed bezel-rim crops!
"""
import math
from pathlib import Path
import unreal as u

REV = Path(r"F:\FPSGAMEData\ArtReviews\ScopeADSPolish_20261214")
RAW = REV / "D3D12_Raw"
RAW.mkdir(parents=True, exist_ok=True)
for old in RAW.glob("*.png"):
    old.unlink()

LPVO_PATH = "/Game/Weapons/AttachmentFinish20260913/M4/Meshes/SM_LPVO1to6X"
LENS_MAT_PATH = "/Game/Weapons/SharedPhysicalOptics20261030/M_PhysicalScopeLens"
HIDE_MAT_PATH = "/Game/Weapons/SharedPhysicalOptics20261030/M_PhysicalScopeHideReticle"
PP_MAT_PATH   = "/Game/Weapons/ScopeOptics20260927/M_ScopePeripheralOptics"

lpvo_sm   = u.load_asset(LPVO_PATH)
lens_src  = u.load_asset(LENS_MAT_PATH)
hide_mat  = u.load_asset(HIDE_MAT_PATH)
pp_src    = u.load_asset(PP_MAT_PATH)
cube_sm   = u.load_asset("/Engine/BasicShapes/Cube")
sphere_sm = u.load_asset("/Engine/BasicShapes/Sphere")
base_mat  = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
assert all(x is not None for x in (lpvo_sm, lens_src, hide_mat, pp_src, cube_sm))

for m in (lens_src, hide_mat, pp_src):
    u.MaterialEditingLibrary.get_statistics(m)

actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
u.SystemLibrary.execute_console_command(world, "r.Streaming.PoolSize 2048")
u.SystemLibrary.execute_console_command(world, "r.Streaming.FullyLoadUsedTextures 1")
u.SystemLibrary.execute_console_command(world, "r.ScreenPercentage 100")

for a in list(actor_sub.get_all_level_actors()):
    try:
        actor_sub.destroy_actor(a)
    except Exception:
        pass

# Bright daylight + high-contrast architectural target range so both 6x target & close bezel blur read crisply!
dl = actor_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(0, -35.0, -30.0))
dlc = dl.get_component_by_class(u.DirectionalLightComponent)
dlc.set_mobility(u.ComponentMobility.MOVABLE)
dlc.set_editor_property("intensity", 4.5)
dlc.set_editor_property("cast_shadows", True)

sky = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 400), u.Rotator(0, 0, 0))
skc = sky.get_component_by_class(u.SkyLightComponent)
skc.set_mobility(u.ComponentMobility.MOVABLE)
skc.set_editor_property("intensity", 2.8)
env_cube = u.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment")
if env_cube:
    skc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    skc.set_editor_property("cubemap", env_cube)
skc.recapture_sky()

# Bright backdrop wall + crisp distant target range blocks at X = +4500 cm (45 m away) + mid-ground pillars
def spawn_box(loc, scale, color_lin):
    a = actor_sub.spawn_actor_from_class(u.StaticMeshActor, loc, u.Rotator(0, 0, 0))
    c = a.static_mesh_component
    c.set_static_mesh(cube_sm)
    c.set_world_scale3d(scale)
    mid = c.create_dynamic_material_instance(0, base_mat)
    if mid:
        mid.set_vector_parameter_value("Color", u.LinearColor(*color_lin, 1.0))
    return a

# Ground & bright sky backdrop + striped distant target board
spawn_box(u.Vector(2500, 0, -100),  u.Vector(60, 60, 0.2),  (0.28, 0.30, 0.26))
spawn_box(u.Vector(5000, 0, 800),   u.Vector(0.5, 90, 30),  (0.45, 0.56, 0.72))
# Distant target panel directly on sightline (X=4000, Y=0, Z=150) with concentric contrasting blocks
spawn_box(u.Vector(4000, 0, 150),   u.Vector(0.3, 3.2, 3.2), (0.85, 0.85, 0.82))
spawn_box(u.Vector(3980, 0, 150),   u.Vector(0.3, 2.0, 2.0), (0.14, 0.16, 0.20))
spawn_box(u.Vector(3960, 0, 150),   u.Vector(0.3, 1.0, 1.0), (0.88, 0.76, 0.22))
spawn_box(u.Vector(3940, 0, 150),   u.Vector(0.3, 0.36, 0.36),(0.82, 0.14, 0.14))
# Peripheral vertical columns (visible outside the scope ring -> proves near-field peripheral blur!)
for y_off, col in [(-650, (0.72, 0.32, 0.22)), (-340, (0.24, 0.52, 0.68)), (340, (0.28, 0.58, 0.34)), (650, (0.78, 0.68, 0.28))]:
    spawn_box(u.Vector(1600, y_off, 200), u.Vector(1.0, 0.7, 5.5), col)
    spawn_box(u.Vector(1560, y_off, 260), u.Vector(0.4, 0.9, 0.4), (0.92, 0.92, 0.92))

# Mount SM_LPVO1to6X aligned straight along +X at exact 7.0 cm eye relief in front of Eye=(0,0,150)!
# Read sockets directly from UStaticMeshComponent (100% parity with ScopeOpticalPresentation.cpp:355-361).
EYE = u.Vector(0.0, 0.0, 150.0)
scope_actor = actor_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
scope_comp = scope_actor.static_mesh_component
scope_comp.set_static_mesh(lpvo_sm)
scope_comp.set_cast_shadow(False)

has_rear  = scope_comp.does_socket_exist(u.Name("SightRear"))
has_front = scope_comp.does_socket_exist(u.Name("SightFront"))
has_up    = scope_comp.does_socket_exist(u.Name("SightUp"))
r_loc = scope_comp.get_socket_transform(u.Name("SightRear"),  u.RelativeTransformSpace.RTS_COMPONENT).translation if has_rear  else u.Vector(-12.1, 0.0, 4.0)
f_loc = scope_comp.get_socket_transform(u.Name("SightFront"), u.RelativeTransformSpace.RTS_COMPONENT).translation if has_front else (r_loc + u.Vector(24.25, 0.0, 0.0))
u_loc = scope_comp.get_socket_transform(u.Name("SightUp"),    u.RelativeTransformSpace.RTS_COMPONENT).translation if has_up    else (r_loc + u.Vector(0.0, 0.0, 10.0))
axis_f = (f_loc - r_loc).normal()
axis_u = (u_loc - r_loc).normal()
u.log(f"LPVO_SOCKETS: rear={has_rear} {r_loc} front={has_front} {f_loc} up={has_up} axis_f={axis_f}")

# Build local optic basis -> world (+X forward, +Z up)
loc_rot = u.MathLibrary.make_rot_from_xz(axis_f, axis_u)
q = loc_rot.quaternion()
inv_q = u.Quat(-q.x, -q.y, -q.z, q.w)
world_rot = inv_q.rotator()
optic_pos = EYE + u.Vector(7.0, 0.0, 0.0) - u.MathLibrary.quat_rotate_vector(inv_q, r_loc)
scope_actor.set_actor_location_and_rotation(optic_pos, world_rot, False, True)
# Warm scope metal housing materials + point lights near rim so 3D metal bevel & knurling clearly show edge softening!
for i in range(len(lpvo_sm.static_materials)):
    m = scope_comp.get_material(i)
    if m:
        try:
            u.MaterialEditingLibrary.get_statistics(m)
        except Exception:
            pass

for rel_l, l_int in [((-3.0, -10.0, 9.0), 42.0), ((-3.0, 10.0, 6.0), 34.0), ((1.0, 0.0, -9.0), 18.0)]:
    rl = actor_sub.spawn_actor_from_class(u.PointLight, EYE + u.Vector(*rel_l), u.Rotator(0, 0, 0))
    rlc = rl.get_component_by_class(u.PointLightComponent)
    rlc.set_mobility(u.ComponentMobility.MOVABLE)
    rlc.set_editor_property("intensity", float(l_int))
    rlc.set_editor_property("attenuation_radius", 80.0)
    rlc.set_editor_property("cast_shadows", False)

# Resolve glass & etch slots identically to ScopeOpticalPresentation.cpp
glass_slot = -1
etch_slot = -1
for gn, en in [("LPVO_Glass", "LPVO_Reticle"), ("M_LPVO_Glass", "M_LPVO_Reticle")]:
    gi = scope_comp.get_material_index(u.Name(gn))
    if gi >= 0:
        glass_slot = gi
        etch_slot = scope_comp.get_material_index(u.Name(en))
        break
assert glass_slot >= 0, "Could not find LPVO glass slot!"

lens_mid = scope_comp.create_dynamic_material_instance(glass_slot, lens_src)
pp_mid   = u.MaterialLibrary.create_dynamic_material_instance(world, pp_src)
if etch_slot >= 0:
    scope_comp.set_material(etch_slot, hide_mat)

# Compute exact world-space optic frame + projection for 1280x720, HFOV=66 deg (normal ADS)
W, H = 1280, 720
HFOV = 66.0
tan_half_h = math.tan(math.radians(HFOV * 0.5))
main_focal = (W * 0.5) / tan_half_h  # pixels per radian-tan

def v_dot(a, b):
    return float(a.x * b.x + a.y * b.y + a.z * b.z)

def v_cross(a, b):
    return u.Vector(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x)

def v_dist(a, b):
    return math.sqrt((a.x - b.x) ** 2 + (a.y - b.y) ** 2 + (a.z - b.z) ** 2)

optic_tm = scope_comp.get_world_transform()
center_w = u.MathLibrary.transform_location(optic_tm, r_loc)
fwd_w = u.MathLibrary.transform_direction(optic_tm, axis_f).normal()
up_raw = u.MathLibrary.transform_direction(optic_tm, axis_u).normal()
right_w = v_cross(up_raw, fwd_w).normal()
up_w = v_cross(fwd_w, right_w).normal()

dist_eye = (center_w - EYE).x
authored_scale = v_dist(f_loc, r_loc) / 24.25 if (has_rear and has_front) else 1.0
glass_r_cm = 1.79 * authored_scale  # exact LPVO Radius from ScopeOpticalPresentation.cpp:368
b_center = lpvo_sm.get_bounds().origin
offset_f = v_dot(b_center - r_loc, axis_f)
rear_depth = max(0.2, authored_scale, abs(offset_f))
glass_r_px = (glass_r_cm / dist_eye) * main_focal
rt_rad_px  = glass_r_px * 1.15  # capture disk radius with safety padding
zoom_power = 6.0
tan_half_cap = rt_rad_px / (main_focal * zoom_power)
cap_fov = math.degrees(2.0 * math.atan(tan_half_cap))

# 1) Secondary PiP capture (640x640 FP16 HDR -> M_PhysicalScopeLens)
pip_rt = u.RenderingLibrary.create_render_target2d(world, 640, 640, u.TextureRenderTargetFormat.RTF_RGBA16F)
pip_actor = actor_sub.spawn_actor_from_class(u.SceneCapture2D, EYE, u.Rotator(0, 0, 0))
pip_cap = pip_actor.capture_component2d
pip_cap.set_editor_property("texture_target", pip_rt)
pip_cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_SCENE_COLOR_HDR_NO_ALPHA)
pip_cap.set_editor_property("capture_every_frame", False)
pip_cap.set_editor_property("capture_on_movement", False)
pip_cap.set_editor_property("fov_angle", float(cap_fov))

# Configure M_PhysicalScopeLens parameters identically to PhysicalScopeScene.inl
local_ctr = u.MathLibrary.inverse_transform_location(optic_tm, center_w)
def etch_plane(axis_w):
    c = u.MathLibrary.inverse_transform_direction(optic_tm, axis_w) / glass_r_cm
    d = -v_dot(local_ctr, c)
    return u.LinearColor(c.x, c.y, c.z, d)

lens_mid.set_texture_parameter_value("ScopeScene", pip_rt)
lens_mid.set_vector_parameter_value("ScreenToLens", u.LinearColor(W / (2.0 * rt_rad_px), H / (2.0 * rt_rad_px), tan_half_cap, 0.0))
lens_mid.set_vector_parameter_value("ReticlePlaneU", etch_plane(right_w))
lens_mid.set_vector_parameter_value("ReticlePlaneV", etch_plane(up_w * -1.0))
lens_mid.set_vector_parameter_value("LensCenter", u.LinearColor(center_w.x, center_w.y, center_w.z, 0.0))
lens_mid.set_vector_parameter_value("LensForward", u.LinearColor(fwd_w.x, fwd_w.y, fwd_w.z, 0.0))
lens_mid.set_vector_parameter_value("EyepieceOffset", u.LinearColor(0, 0, 0, 0))
lens_mid.set_scalar_parameter_value("RearDepth", float(rear_depth))
lens_mid.set_scalar_parameter_value("ReticleStyle", 1.0)  # LPVO
lens_mid.set_scalar_parameter_value("LensBlend", 1.0)

# 2) Main 1P camera capture (1280x720 LDR) with M_ScopePeripheralOptics bound!
main_rt = u.RenderingLibrary.create_render_target2d(world, W, H, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
main_actor = actor_sub.spawn_actor_from_class(u.SceneCapture2D, EYE, u.Rotator(0, 0, 0))
main_cap = main_actor.capture_component2d
main_cap.set_editor_property("texture_target", main_rt)
main_cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
main_cap.set_editor_property("capture_every_frame", False)
main_cap.set_editor_property("capture_on_movement", False)
main_cap.set_editor_property("always_persist_rendering_state", True)
main_cap.set_editor_property("fov_angle", float(HFOV))

pps = main_cap.get_editor_property("post_process_settings")
pps.set_editor_property("override_auto_exposure_method", True)
pps.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
pps.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
pps.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
pps.set_editor_property("override_auto_exposure_bias", True)
pps.set_editor_property("auto_exposure_bias", 0.0)
pps.set_editor_property("override_motion_blur_amount", True)
pps.set_editor_property("motion_blur_amount", 0.0)
main_cap.set_editor_property("post_process_settings", pps)
main_cap.set_editor_property("post_process_blend_weight", 1.0)
main_cap.add_or_update_blendable(pp_mid, 1.0)

# Common aperture parameters for M_ScopePeripheralOptics
rad_u = glass_r_px / W
rad_v = glass_r_px / H
pp_mid.set_vector_parameter_value("BezelAperture", u.LinearColor(0.5, 0.5, rad_u, rad_v))
pp_mid.set_scalar_parameter_value("ScopeZoom", zoom_power)
pp_mid.set_scalar_parameter_value("ScopePSO", 0.0)
pp_mid.set_scalar_parameter_value("PhysicalMode", 1.0)
pp_mid.set_scalar_parameter_value("ScopeAlpha", 1.0)
pp_mid.set_scalar_parameter_value("Strength", 1.0)
pp_mid.set_vector_parameter_value("EyeOffset", u.LinearColor(0.0, 0.0, 0.0, 1.0))

# Warm up both PiP and Main post-process shader permutations (UE 5.8 compiles PP permutations on first render)
u.AutomationLibrary.finish_loading_before_screenshot()
scope_comp.set_visibility(False)
pip_cap.capture_scene()
scope_comp.set_visibility(True)
for _ in range(3):
    main_cap.capture_scene()
    u.AutomationLibrary.finish_loading_before_screenshot()

SHOTS = [
    ("01_before_hard_bezel.png",         0.0, 0.0, (0.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0)),
    ("02_after_idle_soft_bezel.png",     1.0, 1.0, (0.0, 0.0, 0.0, 1.0), (0.0, 0.0, 0.0, 1.0)),
    ("03_after_fullauto_peak_eyebox.png",1.0, 1.0, (0.028, 0.042, 0.68, 1.0), (0.028, 0.042, 0.68, 1.0)),
]

for fn, phys_mode, soft_str, eyebox_val, pp_eye_val in SHOTS:
    lens_mid.set_vector_parameter_value("EyeboxDynamics", u.LinearColor(*eyebox_val))
    pp_mid.set_scalar_parameter_value("PhysicalMode", float(phys_mode))
    pp_mid.set_scalar_parameter_value("ScopeAlpha", 1.0 if phys_mode > 0.5 else 0.0)
    pp_mid.set_scalar_parameter_value("Strength", float(soft_str))
    pp_mid.set_vector_parameter_value("EyeOffset", u.LinearColor(*pp_eye_val))
    u.AutomationLibrary.finish_loading_before_screenshot()
    scope_comp.set_visibility(False)
    pip_cap.capture_scene()
    scope_comp.set_visibility(True)
    for _ in range(2):
        main_cap.capture_scene()
    u.AutomationLibrary.finish_loading_before_screenshot()
    u.RenderingLibrary.export_render_target(world, main_rt, str(RAW), fn)
    u.log(f"CAPTURED_SCOPE_QA: {fn} glass_r_px={glass_r_px:.1f} cap_fov={cap_fov:.2f} rad_uv=({rad_u:.4f},{rad_v:.4f})")

u.log("QA_SCOPE_BEZEL_D3D12_DONE")
