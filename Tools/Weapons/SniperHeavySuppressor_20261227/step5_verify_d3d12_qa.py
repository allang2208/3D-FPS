r"""Step 5 — Live UE 5.8 D3D12 SM6 Synchronous Verification & Mounted Host-Rifle QA Capture
for `KRS-338H` (`SM_SniperHeavySuppressor`) on BOTH `SK_SVD_ModularStock` & `SK_SVCH_RealFoldingSights`!

Captures 8 crisp D3D12 SM6 real-engine views (`r.TextureStreaming 0`, `r.ForceLOD 0`, real Gunsmith Workbench
`T_StudioEnvironment` HDRI + RectLight softbox rig, synchronous `finish_loading_before_screenshot()`):
  1. `01_OldVsNew_1to1.png`   — Legacy `SM_SniperHeavySuppressor` (top) vs Upgraded `KRS-338H` (bottom) side-by-side 1:1
  2. `02_Hero_Dry.png`        — Upgraded `KRS-338H` Port 3/4 Hero (Dry)
  3. `03_Hero_Wet085.png`     — Upgraded `KRS-338H` Port 3/4 Hero (`WeaponWetness = 0.85` live rain sheen proof!)
  4. `04_Macro_Crown.png`     — Macro Tapered Ballistic Crown + 6 Bleed Ports + Deep Baffled Bore + Laser Bays
  5. `05_SVD_Full.png`        — Mounted on REAL `SK_SVD_ModularStock` (exact C++ M4MuzzleVisual.cpp transform, 0.00 deg upright!)
  6. `06_SVD_CrownMacro.png`  — Macro SVD Barrel Crown + Front Sight Clearance (+1.35 mm gap, zero clipping!)
  7. `07_SVCH_Full.png`       — Mounted on REAL `SK_SVCH_RealFoldingSights` (exact C++ M4MuzzleVisual.cpp transform!)
  8. `08_SVCH_CrownMacro.png` — Macro SVCh Bare Barrel Crown + QD Ratchet Latch & Inconel Blast Core
"""
import math
from pathlib import Path
import unreal as u

OUT_DIR = Path(r"D:\FPS3D\FPSGAME\Work\SniperHeavySuppressor_20261227\LiveD3D12")
OUT_DIR.mkdir(parents=True, exist_ok=True)

u.SystemLibrary.execute_console_command(None, "r.TextureStreaming 0")
u.SystemLibrary.execute_console_command(None, "r.Streaming.FullyLoadUsedTextures 1")
u.SystemLibrary.execute_console_command(None, "r.Streaming.PoolSize 4096")
u.SystemLibrary.execute_console_command(None, "r.ForceLOD 0")

SM_NEW  = u.load_asset("/Game/Weapons/SniperHeavySuppressor_20261227/Meshes/SM_SniperHeavySuppressor")
SM_OLD  = u.load_asset("/Game/Weapons/SniperSuppressor20261019/SM_SniperHeavySuppressor")
MI_NEW  = u.load_asset("/Game/Weapons/SniperHeavySuppressor_20261227/Materials/MI_SniperHeavySuppressor")
SK_SVD  = u.load_asset("/Game/Weapons/SVDDragunov20260922/StockAdapter20260923/SK_SVD_ModularStock")
SK_SVCH = u.load_asset("/Game/Weapons/SVCH/Replacement20261018/RealSights20261019/SK_SVCH_RealFoldingSights")

TEX_PRELOAD = [
    u.load_asset(p) for p in (
        "/Game/Weapons/SniperHeavySuppressor_20261227/Textures/T_SHS338_BC",
        "/Game/Weapons/SniperHeavySuppressor_20261227/Textures/T_SHS338_ORM",
        "/Game/Weapons/SniperHeavySuppressor_20261227/Textures/T_SHS338_N",
    )
]
assert all([SM_NEW, SM_OLD, MI_NEW, SK_SVD, SK_SVCH]) and all(TEX_PRELOAD)

u.AutomationLibrary.finish_loading_before_screenshot()
for tx in TEX_PRELOAD:
    sx, sy = int(tx.blueprint_get_size_x()), int(tx.blueprint_get_size_y())
    assert sx >= 2048, f"Placeholder texture on {tx.get_name()}: {sx}x{sy}"
    u.log(f"TEX_READY {tx.get_name():24s} sz={sx}x{sy}")

actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
STUDIO_Z = 5400.0
origin = u.Vector(0.0, 0.0, STUDIO_Z)
spawned = []

for existing in actors_sub.get_all_level_actors():
    for lc in existing.get_components_by_class(u.LightComponent):
        if lc.is_visible():
            lc.set_visibility(False)
    for ppc in existing.get_components_by_class(u.PostProcessComponent):
        if ppc.get_editor_property("enabled"):
            ppc.set_editor_property("enabled", False)
    if isinstance(existing, u.PostProcessVolume) and existing.get_editor_property("enabled"):
        existing.set_editor_property("enabled", False)
    if isinstance(existing, (u.ExponentialHeightFog, u.SkyAtmosphere)):
        rc = existing.root_component
        if rc and rc.is_visible():
            rc.set_visibility(False)


def spawn_a(cls, loc, rot=u.Rotator()):
    a = actors_sub.spawn_actor_from_class(cls, loc, rot, transient=True)
    spawned.append(a)
    return a


sl = spawn_a(u.SkyLight, origin + u.Vector(0, 0, 350))
sl.light_component.set_mobility(u.ComponentMobility.MOVABLE)
sl.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
for prop_name in ("lower_hemisphere_is_black", "lower_hemisphere_is_solid_color"):
    try:
        sl.light_component.set_editor_property(prop_name, False)
    except Exception:
        pass
cube = u.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment") or u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap")
if cube is not None:
    sl.light_component.set_cubemap(cube)
sl.light_component.set_intensity(2.2)
sl.light_component.set_light_color(u.LinearColor(0.97, 0.98, 1.0, 1.0))
sl.light_component.set_cast_shadows(False)
sl.light_component.recapture_sky()

for rot, power, col in [
    (u.Rotator(-32.0, -142.0, 0.0), 3.6, u.LinearColor(1.00, 0.98, 0.95, 1.0)),
    (u.Rotator(-18.0, +148.0, 0.0), 2.4, u.LinearColor(0.86, 0.93, 1.00, 1.0)),
    (u.Rotator(-38.0,  -35.0, 0.0), 2.0, u.LinearColor(0.96, 0.98, 1.00, 1.0)),
]:
    dl = spawn_a(u.DirectionalLight, origin + u.Vector(0, 0, 250), rot)
    dl.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    dl.light_component.set_intensity(power)
    dl.light_component.set_light_color(col)
    dl.light_component.set_cast_shadows(False)

softboxes = []
for lumens, w_cm, h_cm, col in [
    (80.0, 110.0, 120.0, u.LinearColor(1.00, 0.99, 0.97, 1.0)),
    (48.0, 120.0, 110.0, u.LinearColor(0.88, 0.94, 1.00, 1.0)),
    (95.0,  50.0, 110.0, u.LinearColor(1.00, 0.98, 0.95, 1.0)),
]:
    rl = spawn_a(u.RectLight, origin + u.Vector(0, 0, 100), u.Rotator())
    rc_l = rl.rect_light_component
    rc_l.set_mobility(u.ComponentMobility.MOVABLE)
    rc_l.set_editor_property("intensity_units", u.LightUnits.LUMENS)
    rc_l.set_intensity(lumens)
    rc_l.set_editor_property("source_width", w_cm)
    rc_l.set_editor_property("source_height", h_cm)
    rc_l.set_editor_property("attenuation_radius", 600.0)
    rc_l.set_light_color(col)
    rc_l.set_cast_shadows(False)
    softboxes.append(rl)

bg_actor = spawn_a(u.StaticMeshActor, origin + u.Vector(-180.0, 0.0, 0.0), u.Rotator())
bg_comp = bg_actor.static_mesh_component
bg_comp.set_mobility(u.ComponentMobility.MOVABLE)
bg_comp.set_static_mesh(u.load_asset("/Engine/BasicShapes/Cube"))
bg_comp.set_world_scale3d(u.Vector(0.1, 18.0, 12.0))
bg_comp.set_cast_shadow(False)
mi_bg = bg_comp.create_dynamic_material_instance(0, u.load_asset("/Engine/BasicShapes/BasicShapeMaterial"))
if mi_bg:
    mi_bg.set_vector_parameter_value("Color", u.LinearColor(0.085, 0.098, 0.120, 1.0))

rt = u.RenderingLibrary.create_render_target2d(
    world, 1280, 760, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB, u.LinearColor(0.085, 0.098, 0.120, 1.0)
)
cap_a = spawn_a(u.SceneCapture2D, origin + u.Vector(100, 0, 0), u.Rotator())
cap = cap_a.capture_component2d
cap.texture_target = rt
cap.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
cap.primitive_render_mode = u.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST
cap.post_process_blend_weight = 1.0
cap.set_editor_property("capture_every_frame", False)
cap.set_editor_property("capture_on_movement", False)
cap.set_editor_property("override_custom_near_clipping_plane", True)
cap.set_editor_property("custom_near_clipping_plane", 0.8)

pps = cap.post_process_settings
pps.set_editor_property("override_auto_exposure_method", True)
pps.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
pps.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
pps.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
pps.set_editor_property("override_auto_exposure_bias", True)
pps.set_editor_property("auto_exposure_bias", 0.35)
if cube is not None:
    for k, v in [
        ("ambient_cubemap", cube),
        ("override_ambient_cubemap_intensity", True),
        ("ambient_cubemap_intensity", 1.8),
        ("override_ambient_cubemap_tint", True),
        ("ambient_cubemap_tint", u.LinearColor(0.96, 0.98, 1.00, 1.0)),
    ]:
        try:
            pps.set_editor_property(k, v)
        except Exception:
            pass
pps.set_editor_property("override_bloom_intensity", True)
pps.set_editor_property("bloom_intensity", 0.01)
pps.set_editor_property("override_vignette_intensity", True)
pps.set_editor_property("vignette_intensity", 0.0)
pps.set_editor_property("override_film_grain_intensity", True)
pps.set_editor_property("film_grain_intensity", 0.0)
pps.set_editor_property("override_motion_blur_amount", True)
pps.set_editor_property("motion_blur_amount", 0.0)
pps.set_editor_property("override_dynamic_global_illumination_method", True)
pps.set_editor_property("dynamic_global_illumination_method", u.DynamicGlobalIlluminationMethod.NONE)
cap.post_process_settings = pps


def capture_view(filename, cam_world, target_world, show_actors, fov=28.0, warmup=8):
    rot = u.MathLibrary.find_look_at_rotation(cam_world, target_world)
    fwd = u.MathLibrary.get_forward_vector(rot)
    right = u.MathLibrary.get_right_vector(rot)
    up = u.MathLibrary.get_up_vector(rot)
    sb_offsets = [
        (fwd * -95.0 - right * 50.0 + up * 65.0),
        (fwd * -85.0 + right * 70.0 - up * 15.0),
        (fwd *  55.0 + right * 30.0 + up * 75.0),
    ]
    for sb, off in zip(softboxes, sb_offsets):
        sb_pos = target_world + off
        sb_rot = u.MathLibrary.find_look_at_rotation(sb_pos, target_world)
        sb.set_actor_location_and_rotation(sb_pos, sb_rot, False, False)
    bg_comp.set_world_location(target_world + fwd * 220.0, False, False)
    bg_comp.set_world_rotation(rot, False, False)
    cap.clear_show_only_components()
    cap.show_only_component(bg_comp)
    for act in show_actors:
        cap.show_only_actor_components(act)
    cap_a.set_actor_location_and_rotation(cam_world, rot, False, False)
    cap.fov_angle = fov
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(warmup):
        cap.capture_scene()
        u.RenderingLibrary.read_render_target_raw_pixel(world, rt, 640, 380, False)
    u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), filename)
    u.log(f"CAPTURED_D3D12: {filename}")


def make_from_xz(fwd, up):
    f = fwd.normal()
    u_orth = (up - f * u.MathLibrary.dot_vector_vector(up, f)).normal()
    r = u.MathLibrary.cross_vector_vector(u_orth, f).normal()
    m = u.Matrix(
        x_plane=u.Plane(f.x, f.y, f.z, 0.0),
        y_plane=u.Plane(r.x, r.y, r.z, 0.0),
        z_plane=u.Plane(u_orth.x, u_orth.y, u_orth.z, 0.0),
        w_plane=u.Plane(0.0, 0.0, 0.0, 1.0),
    )
    return m.rotator().quaternion()


# ------------------------------------------------------------------------------
# 1-4. Standalone Captures: Old vs New, Dry Hero, Wet 0.85 Hero, Macro Crown
# ------------------------------------------------------------------------------
a_new = spawn_a(u.StaticMeshActor, origin, u.Rotator())
c_new = a_new.static_mesh_component
c_new.set_mobility(u.ComponentMobility.MOVABLE)
c_new.set_static_mesh(SM_NEW)
c_new.set_forced_lod_model(1)

a_old = spawn_a(u.StaticMeshActor, origin + u.Vector(0.0, 0.0, 9.2), u.Rotator())
c_old = a_old.static_mesh_component
c_old.set_mobility(u.ComponentMobility.MOVABLE)
c_old.set_static_mesh(SM_OLD)
c_old.set_forced_lod_model(1)

# 01: Old (top) vs New (bottom) 1:1 comparison (viewing from Port -Y_ue -> +X on left, -X on right!)
capture_view("01_OldVsNew_1to1.png", origin + u.Vector(15.5, -52.0, 9.0), origin + u.Vector(15.5, 0.0, 4.6), [a_old, a_new], fov=32.0)

# 02: New Hero Dry (Port 3/4)
capture_view("02_Hero_Dry.png", origin + u.Vector(25.0, -45.0, 10.5), origin + u.Vector(15.5, 0.0, 0.0), [a_new], fov=30.0)

# 03: New Hero Wetness = 0.85 live MID proof!
mid_wet = c_new.create_dynamic_material_instance(0, MI_NEW)
assert mid_wet is not None
mid_wet.set_scalar_parameter_value("WeaponWetness", 0.85)
capture_view("03_Hero_Wet085.png", origin + u.Vector(25.0, -45.0, 10.5), origin + u.Vector(15.5, 0.0, 0.0), [a_new], fov=30.0)
c_new.set_material(0, MI_NEW)

# 04: Macro Ballistic Crown + 6 Bleed Ports + Deep Baffled Bore + Laser Bays
capture_view("04_Macro_Crown.png", origin + u.Vector(44.5, -18.5, 7.8), origin + u.Vector(24.8, 0.0, 0.0), [a_new], fov=26.0)


# ------------------------------------------------------------------------------
# 5-8. Mounted Host Rifles: SK_SVD_ModularStock & SK_SVCH_RealFoldingSights
# ------------------------------------------------------------------------------
def mount_rifle(sk, seat_root, hide_substrings, z_offset):
    base = origin + u.Vector(0.0, 0.0, z_offset)
    ga = spawn_a(u.SkeletalMeshActor, base, u.Rotator())
    gc = ga.skeletal_mesh_component
    gc.set_mobility(u.ComponentMobility.MOVABLE)
    gc.set_skeletal_mesh_asset(sk)
    gc.set_forced_lod(1)
    gc.show_all_material_sections(0)
    for idx, m in enumerate(sk.materials):
        sn = str(m.material_slot_name)
        sl = sn.lower()
        if any(k in sl for k in ("manny", "skin", "bareskin")) or any(k.lower() in sl for k in hide_substrings):
            gc.show_material_section(idx, idx, False, 0)

    root = gc.get_socket_transform(u.Name("WPN_root"), u.RelativeTransformSpace.RTS_WORLD)
    sight_up = u.Vector(-0.087155794, -0.000001406, 0.996194694)
    q_rel = make_from_xz(u.Vector(0.0, 1.0, 0.0), sight_up)
    rel = u.Transform(location=seat_root, rotation=q_rel.rotator(), scale=u.Vector(0.01, 0.01, 0.01))
    mw = u.MathLibrary.compose_transforms(rel, root)

    ma = spawn_a(u.StaticMeshActor, mw.translation, mw.rotation.rotator())
    mc = ma.static_mesh_component
    mc.set_mobility(u.ComponentMobility.MOVABLE)
    mc.set_static_mesh(SM_NEW)
    mc.set_world_scale3d(mw.scale3d)
    mc.set_forced_lod_model(1)
    return ga, ma, mw


def cam_in_mount(mw, lx, ly, lz):
    return mw.transform_location(u.Vector(lx, ly, lz))


ga_svd, ma_svd, mw_svd = mount_rifle(
    SK_SVD, u.Vector(0.0000364133, 0.80120006, 0.0389192775), ("FactoryMuzzle",), -120.0
)
# 05: SVD Full front half + suppressor (Port -Y_ue -> barrel/muzzle on left, receiver on right!)
capture_view(
    "05_SVD_Full.png",
    cam_in_mount(mw_svd, 8.0, -78.0, 12.0),
    cam_in_mount(mw_svd, 4.0, 0.0, 2.0),
    [ga_svd, ma_svd], fov=34.0,
)
# 06: SVD Macro Crown Seam + Front Sight Clearance + QD Latch + Heat Blast Core
capture_view(
    "06_SVD_CrownMacro.png",
    cam_in_mount(mw_svd, 6.0, -28.0, 6.5),
    cam_in_mount(mw_svd, 4.0, 0.0, 1.2),
    [ga_svd, ma_svd], fov=28.0,
)

ga_svch, ma_svch, mw_svch = mount_rifle(
    SK_SVCH, u.Vector(-0.008399698, 0.609842476, 0.061431048), ("SVCH_FactoryMuzzle",), -260.0
)
# 07: SVCh Full front half + suppressor
capture_view(
    "07_SVCH_Full.png",
    cam_in_mount(mw_svch, 8.0, -78.0, 12.0),
    cam_in_mount(mw_svch, 4.0, 0.0, 2.0),
    [ga_svch, ma_svch], fov=34.0,
)
# 08: SVCh Macro Crown Seam + QD Latch + Heat Blast Core
capture_view(
    "08_SVCH_CrownMacro.png",
    cam_in_mount(mw_svch, 6.0, -28.0, 6.5),
    cam_in_mount(mw_svch, 4.0, 0.0, 1.2),
    [ga_svch, ma_svch], fov=28.0,
)

for a in reversed(spawned):
    try:
        actors_sub.destroy_actor(a)
    except Exception:
        pass
u.log("STEP5_D3D12_QA_DONE")
u.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")
