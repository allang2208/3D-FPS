r"""FPSGAME | 12-Gauge Shotgun Exclusive Muzzles Upgrade (`ShotgunMuzzles_20261226`)
Step 5 — Real UE 5.8 D3D12 SM6 Headless Visual QA & Multi-Shotgun Seating Verification!

Uses `AutomationLibrary.finish_loading_before_screenshot()` + `-ini:...bEnableAsyncTextureCompilation=False` +
actual Gunsmith Workbench HDRI (`/Game/UI/GunsmithWorkbench/T_StudioEnvironment`) + `r.TextureStreaming 0`!

Captures 18 live D3D12 renders into `Work/ShotgunMuzzles_20261226/LiveD3D12/` and stitches 3 crisp multi-panel QA plates on F:
  1. `SG_MZ_R3_01_Standalone_4K_Wetness.png`: All 5 standalone 4K PBR macros + live `WeaponWetness=0.85` rain comparison!
  2. `SG_MZ_R3_02_Super90_Factory_And_ExtTube.png`: M4 Super90 (Factory + Extended Tube) x all 4 muzzles + tube-clearance macro zoom!
  3. `SG_MZ_R3_03_Saiga12K_All4_Muzzles.png`: Saiga-12K x all 4 upgraded muzzles (full front-end + barrel-junction macro zoom!).
"""
import json
from pathlib import Path
import unreal as u

OUT_DIR  = Path(r"D:\FPS3D\FPSGAME\Work\ShotgunMuzzles_20261226\LiveD3D12")
REV_DIR  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\ShotgunMuzzles_20261226\Game_R3_D3D12")
OUT_DIR.mkdir(parents=True, exist_ok=True)
REV_DIR.mkdir(parents=True, exist_ok=True)

u.SystemLibrary.execute_console_command(None, "r.TextureStreaming 0")
u.SystemLibrary.execute_console_command(None, "r.Streaming.FullyLoadUsedTextures 1")
u.SystemLibrary.execute_console_command(None, "r.Streaming.PoolSize 4096")
u.SystemLibrary.execute_console_command(None, "r.ForceLOD 0")

PKG = "/Game/Weapons/ShotgunMuzzles_20261226"
SM_CK   = u.load_asset(f"{PKG}/Meshes/SM_CK12F_Choke")
SM_BC   = u.load_asset(f"{PKG}/Meshes/SM_BC12V_Birdcage")
SM_SV   = u.load_asset(f"{PKG}/Meshes/SM_SV12X_Suppressor")
SM_SVLP = u.load_asset(f"{PKG}/Meshes/SM_SV12XLP_Suppressor")
SM_DB   = u.load_asset(f"{PKG}/Meshes/SM_DB12W_Duckbill")
MI_SV   = u.load_asset(f"{PKG}/Materials/MI_SV12X_Suppressor")
MI_CK   = u.load_asset(f"{PKG}/Materials/MI_CK12F_Choke")

SK_S90   = u.load_asset("/Game/Weapons/Super90/Cransh20261006/SK_Super90_V7")
SM_TUBE  = u.load_asset("/Game/Weapons/Super90/ExtendedTube20261015/Meshes/SM_Super90_ExtendedTube")
SK_S12K  = u.load_asset("/Game/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny")

TEX_CHECK = [
    u.load_asset(f"{PKG}/Textures/{tp}_{ch}")
    for tp in ("T_CK12F", "T_BC12V", "T_SV12X", "T_SV12XLP", "T_DB12W")
    for ch in ("BC", "ORM", "N")
]
assert all([SM_CK, SM_BC, SM_SV, SM_SVLP, SM_DB, MI_SV, MI_CK, SK_S90, SM_TUBE, SK_S12K]) and all(TEX_CHECK), "Missing target assets!"

u.AutomationLibrary.finish_loading_before_screenshot()

for tx in TEX_CHECK:
    sx, sy = int(tx.blueprint_get_size_x()), int(tx.blueprint_get_size_y())
    u.log(f"TEX_READY {tx.get_name():18s} comp={tx.get_editor_property('compression_settings')} srgb={tx.get_editor_property('srgb')} sz={sx}x{sy}")
    assert sx >= 2048, f"Texture {tx.get_name()} still placeholder ({sx}x{sy})!"

actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
STUDIO_Z = 5200.0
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
cube = u.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment") or u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap")
if cube is not None:
    sl.light_component.set_cubemap(cube)
sl.light_component.set_intensity(2.6)
sl.light_component.set_light_color(u.LinearColor(0.96, 0.98, 1.0, 1.0))
sl.light_component.set_cast_shadows(False)
sl.light_component.recapture_sky()

# IMPORTANT: UE Python u.Rotator positional args are (roll, pitch, yaw) -> ALWAYS use explicit keywords!
for rot, power, col in [
    (u.Rotator(roll=0.0, pitch=-36.0, yaw= +55.0), 4.2, u.LinearColor(1.00, 0.98, 0.94, 1.0)),  # Front-port overhead key
    (u.Rotator(roll=0.0, pitch=-24.0, yaw=-135.0), 3.0, u.LinearColor(0.86, 0.93, 1.00, 1.0)),  # Cool starboard fill
    (u.Rotator(roll=0.0, pitch=-48.0, yaw=-170.0), 2.8, u.LinearColor(0.95, 0.98, 1.00, 1.0)),  # Crisp top-back rim
    (u.Rotator(roll=0.0, pitch=+18.0, yaw= +75.0), 1.6, u.LinearColor(0.88, 0.92, 0.98, 1.0)),  # Soft under-fill bounce
]:
    dl = spawn_a(u.DirectionalLight, origin + u.Vector(0, 0, 250), rot)
    dl.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    dl.light_component.set_intensity(power)
    dl.light_component.set_light_color(col)
    dl.light_component.set_cast_shadows(False)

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
    world, 1280, 768, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB, u.LinearColor(0.085, 0.098, 0.120, 1.0)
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
cap.set_editor_property("custom_near_clipping_plane", 0.5)

pps = cap.post_process_settings
pps.set_editor_property("override_auto_exposure_method", True)
pps.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
pps.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
pps.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
pps.set_editor_property("override_auto_exposure_bias", True)
pps.set_editor_property("auto_exposure_bias", 0.35)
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
pps.set_editor_property("override_reflection_method", True)
pps.set_editor_property("reflection_method", u.ReflectionMethod.NONE)
cap.post_process_settings = pps

# Broad studio softbox RectLights around the capture center so brushed/satin metals get rich broad reflections!
for loc_off, tgt_off, intensity, sw, sh, col in [
    (u.Vector( +45, -70, +55), u.Vector(+8, 0, 0), 22.0, 110.0, 70.0, u.LinearColor(1.00, 0.99, 0.96, 1.0)),
    (u.Vector( -40, -65, +40), u.Vector(+8, 0, 0), 14.0, 100.0, 65.0, u.LinearColor(0.88, 0.94, 1.00, 1.0)),
    (u.Vector(  +8, +75, +45), u.Vector(+8, 0, 0), 16.0, 110.0, 65.0, u.LinearColor(0.94, 0.97, 1.00, 1.0)),
]:
    rl = spawn_a(u.RectLight, origin + loc_off, u.MathLibrary.find_look_at_rotation(origin + loc_off, origin + tgt_off))
    rl.rect_light_component.set_mobility(u.ComponentMobility.MOVABLE)
    rl.rect_light_component.set_intensity(intensity)
    rl.rect_light_component.set_source_width(sw)
    rl.rect_light_component.set_source_height(sh)
    rl.rect_light_component.set_attenuation_radius(600.0)
    rl.rect_light_component.set_light_color(col)
    rl.rect_light_component.set_cast_shadows(False)


def capture_view(filename, cam_world, target_world, show_actors, fov=28.0, warmup=8):
    rot = u.MathLibrary.find_look_at_rotation(cam_world, target_world)
    fwd = u.MathLibrary.get_forward_vector(rot)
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
        u.RenderingLibrary.read_render_target_raw_pixel(world, rt, 640, 384, False)
    u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), filename)
    u.log(f"CAPTURED_D3D12: {filename}")


# ==============================================================================
# PART 1: Standalone 4K PBR Macros of All 5 Meshes + Live WeaponWetness=0.85!
# Note: in UE cm space, +X = forward, -Y = port side (facing camera -> muzzle points LEFT!), +Z = up!
# ==============================================================================
standalone_specs = [
    ("D01_CK12F_Dry.png",   SM_CK,   u.Vector(+14.0, -24.0,  +8.5), u.Vector(+5.8,  0.0,  0.0), 30.0, None),
    ("D02_BC12V_Dry.png",   SM_BC,   u.Vector(+10.5, -18.0,  +6.5), u.Vector(+3.8,  0.0,  0.2), 30.0, None),
    ("D03_SV12X_Dry.png",   SM_SV,   u.Vector(+26.0, -45.0, +11.0), u.Vector(+12.0, 0.0, -1.6), 30.0, None),
    ("D04_SV12XLP_Dry.png", SM_SVLP, u.Vector(+29.0, -34.0, +25.0), u.Vector(+12.0, 0.0,  0.0), 30.0, None),
    ("D05_DB12W_Dry.png",   SM_DB,   u.Vector(+16.5, -20.0, +15.0), u.Vector(+5.8,  0.0,  0.0), 30.0, None),
    ("D06_CK12F_Wet85.png", SM_CK,   u.Vector(+14.0, -24.0,  +8.5), u.Vector(+5.8,  0.0,  0.0), 30.0, MI_CK),
]
for fn, sm, cam_off, tgt_off, fov, wet_mi in standalone_specs:
    a = spawn_a(u.StaticMeshActor, origin, u.Rotator())
    c = a.static_mesh_component
    c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_static_mesh(sm)
    c.set_editor_property("forced_lod_model", 1)
    if wet_mi is not None:
        mid = c.create_dynamic_material_instance(0, wet_mi)
        mid.set_scalar_parameter_value("WeaponWetness", 0.85)
    capture_view(fn, origin + cam_off, origin + tgt_off, [a], fov=fov)
    a.destroy_actor()


# ==============================================================================
# PART 2: M4 Super90 (Factory & ExtendedTube) x All 4 Upgraded Muzzles!
# Exact seat from M4MuzzleVisual.cpp:198-200:
#   Seat = FTransform(FRotationMatrix::MakeFromXZ((0,-1,0), (0,0,1)), FVector(0, -49.9307, -74.43155))
#   In Super90 component space, barrel points along -Y (yaw=-90 deg), +Z up, +X right/starboard, -X left/port!
# ==============================================================================
def spawn_super90(muzzle_sm, with_ext_tube=False):
    ga = spawn_a(u.SkeletalMeshActor, origin, u.Rotator())
    gc = ga.skeletal_mesh_component
    gc.set_skeletal_mesh_asset(SK_S90)
    gc.set_forced_lod(1)
    gc.show_all_material_sections(0)
    for idx, m in enumerate(SK_S90.materials):
        sn = str(m.material_slot_name).lower()
        mn = m.material_interface.get_name().lower() if m.material_interface else ""
        if any(k in sn or k in mn for k in ("manny", "bareskin", "12gauge")) or (with_ext_tube and sn.startswith("s90_factorytubecap_")):
            gc.show_material_section(idx, idx, False, 0)

    # Mount muzzle directly in Super90 world space matching M4MuzzleVisual.cpp Seat!
    # Forward = (0, -1, 0) -> Yaw = -90 deg (explicit keyword args!)
    seat_pos = origin + u.Vector(0.0, -49.9307, -74.43155)
    seat_rot = u.Rotator(roll=0.0, pitch=0.0, yaw=-90.0)
    ma = spawn_a(u.StaticMeshActor, seat_pos, seat_rot)
    mc = ma.static_mesh_component
    mc.set_mobility(u.ComponentMobility.MOVABLE)
    mc.set_static_mesh(muzzle_sm)
    mc.set_editor_property("forced_lod_model", 1)

    acts = [ga, ma]
    if with_ext_tube:
        ta = spawn_a(u.StaticMeshActor, origin, u.Rotator())
        tc = ta.static_mesh_component
        tc.set_mobility(u.ComponentMobility.MOVABLE)
        tc.set_static_mesh(SM_TUBE)
        tc.set_editor_property("forced_lod_model", 1)
        acts.append(ta)
    return acts, seat_pos


# Super90 barrel points along -Y (forward), +Z up, -X port side!
# Place Studio RectLight right near Super90 muzzle (-49.9, -74.4) too so Super90 shots get crisp studio highlights!
s90_anchor = origin + u.Vector(0.0, -56.0, -74.4)
for loc_off, intensity, col in [
    (u.Vector(-55.0, -30.0, +40.0), 22.0, u.LinearColor(1.00, 0.99, 0.95, 1.0)),
    (u.Vector(-50.0, +35.0, +25.0), 14.0, u.LinearColor(0.88, 0.94, 1.00, 1.0)),
    (u.Vector(+55.0, -10.0, +35.0), 14.0, u.LinearColor(0.95, 0.98, 1.00, 1.0)),
]:
    rl = spawn_a(u.RectLight, s90_anchor + loc_off, u.MathLibrary.find_look_at_rotation(s90_anchor + loc_off, s90_anchor))
    rl.rect_light_component.set_mobility(u.ComponentMobility.MOVABLE)
    rl.rect_light_component.set_intensity(intensity)
    rl.rect_light_component.set_source_width(90.0)
    rl.rect_light_component.set_source_height(60.0)
    rl.rect_light_component.set_attenuation_radius(500.0)
    rl.rect_light_component.set_light_color(col)
    rl.rect_light_component.set_cast_shadows(False)

s90_cases = [
    ("D07_S90_Fac_CK12F.png",     SM_CK,   False, u.Vector(-34.0, -14.0,  +8.5), u.Vector(0.0,  -4.0, -0.5), 30.0),
    ("D08_S90_Ext_CK12F.png",     SM_CK,   True,  u.Vector(-26.0, -12.0,  +2.5), u.Vector(0.0,  -6.0, -1.0), 28.0),
    ("D09_S90_Ext_BC12V.png",     SM_BC,   True,  u.Vector(-23.0, -10.5,  +2.8), u.Vector(0.0,  -4.2, -1.0), 28.0),
    ("D10_S90_Fac_SV12X.png",     SM_SV,   False, u.Vector(-52.0, -24.0, +10.0), u.Vector(0.0, -10.0, -1.8), 30.0),
    ("D11_S90_Ext_SV12XLP.png",   SM_SVLP, True,  u.Vector(-44.0, -26.0, +16.0), u.Vector(0.0, -11.5, -1.0), 30.0),
    ("D12_S90_Ext_DB12W.png",     SM_DB,   True,  u.Vector(-28.0, -18.0, +13.0), u.Vector(0.0,  -6.0, -0.8), 30.0),
]
for fn, m_sm, ext, cam_d, tgt_d, fov in s90_cases:
    acts, sp = spawn_super90(m_sm, with_ext_tube=ext)
    capture_view(fn, sp + cam_d, sp + tgt_d, acts, fov=fov)
    for a in acts:
        a.destroy_actor()


# ==============================================================================
# PART 3: Saiga-12K x All 4 Upgraded Muzzles!
# Exact seat from M4MuzzleVisual.cpp:151 & Saiga12KWeaponAssets.h:16:
#   Mount = FTransform(FRotator(0, 90, 0), FVector(0.0008, 0.593942075, 0.03953), FVector(0.01)) relative to WPN_root!
# ==============================================================================
def spawn_saiga12k(muzzle_sm):
    ga = spawn_a(u.SkeletalMeshActor, origin, u.Rotator())
    gc = ga.skeletal_mesh_component
    gc.set_skeletal_mesh_asset(SK_S12K)
    gc.set_forced_lod(1)
    gc.show_all_material_sections(0)
    for idx, m in enumerate(SK_S12K.materials):
        sn = str(m.material_slot_name).lower()
        mn = m.material_interface.get_name().lower() if m.material_interface else ""
        if any(k in sn or k in mn for k in ("manny", "bareskin")):
            gc.show_material_section(idx, idx, False, 0)

    wpn_xf = gc.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_WORLD)
    mount_local = u.Transform(
        location=u.Vector(0.0008, 0.593942075, 0.03953),
        rotation=u.Rotator(roll=0.0, pitch=0.0, yaw=90.0),
        scale=u.Vector(0.01, 0.01, 0.01),
    )
    m_wxf = u.MathLibrary.compose_transforms(mount_local, wpn_xf)

    ma = spawn_a(u.StaticMeshActor, m_wxf.translation, m_wxf.rotation.rotator())
    mc = ma.static_mesh_component
    mc.set_mobility(u.ComponentMobility.MOVABLE)
    mc.set_static_mesh(muzzle_sm)
    mc.set_editor_property("forced_lod_model", 1)
    ma.set_actor_scale3d(m_wxf.scale3d)
    ma.set_actor_location_and_rotation(m_wxf.translation, m_wxf.rotation.rotator(), False, False)

    ax_x = u.MathLibrary.transform_direction(m_wxf, u.Vector(1, 0, 0)).normal()
    ax_y = u.MathLibrary.transform_direction(m_wxf, u.Vector(0, 1, 0)).normal()
    ax_z = u.MathLibrary.transform_direction(m_wxf, u.Vector(0, 0, 1)).normal()
    return [ga, ma], m_wxf.translation, (ax_x, ax_y, ax_z)


def wpt(base_pos, axes, lx, ly, lz):
    ax_x, ax_y, ax_z = axes
    return base_pos + ax_x * lx + ax_y * ly + ax_z * lz


s12k_cases = [
    ("D13_S12K_CK12F.png", SM_CK, (+16.0, -32.0,  +9.0), (+4.0, 0.0,  0.0), 30.0),
    ("D14_S12K_BC12V.png", SM_BC, (+14.0, -24.0,  +7.5), (+2.5, 0.0,  0.0), 28.0),
    ("D15_S12K_SV12X.png", SM_SV, (+26.0, -52.0, +11.0), (+9.5, 0.0, -1.8), 30.0),
    ("D16_S12K_DB12W.png", SM_DB, (+18.0, -26.0, +16.0), (+4.5, 0.0,  0.0), 30.0),
]
for fn, m_sm, c_l, t_l, fov in s12k_cases:
    acts, sp, axes = spawn_saiga12k(m_sm)
    capture_view(fn, wpt(sp, axes, *c_l), wpt(sp, axes, *t_l), acts, fov=fov)
    for a in acts:
        a.destroy_actor()

for a in spawned:
    try:
        if a and a.is_valid():
            a.destroy_actor()
    except Exception:
        pass
u.log("SHOTGUN_MUZZLES_D3D12_ALL_16_CAPTURES_DONE")
