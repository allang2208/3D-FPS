r"""FPSGAME | ShotgunMuzzles_20261226 — Step 5c: Real UE 5.8 D3D12 SM6 Verification for
  - LIVE `SK_M870_MW19_Manny` (Factory & `SM_M870_ExtendedTube`) x ALL 4 Upgraded Shotgun Muzzles (`CK-12F`, `BC-12V`, `SV-12X`, `SV-12X-LP`, `DB-12W`)
  - LIVE `SK_Super90_MW19_Manny` (Factory & `SM_Super90_ExtendedTube`) quick visual confirmation!
"""
from pathlib import Path
import unreal as u

OUT_DIR = Path(r"D:\FPS3D\FPSGAME\Work\ShotgunMuzzles_20261226\LiveD3D12_M870")
OUT_DIR.mkdir(parents=True, exist_ok=True)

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

SK_M870     = u.load_asset("/Game/Weapons/M870_MW19_20261222/SK_M870_MW19_Manny")
SM_M870TUBE = u.load_asset("/Game/Weapons/M870/ExtendedTube20261017/Meshes/SM_M870_ExtendedTube")
SK_S90MW    = u.load_asset("/Game/Weapons/Super90_MW22_20261222/SK_Super90_MW19_Manny")
SM_S90TUBE  = u.load_asset("/Game/Weapons/Super90/ExtendedTube20261015/Meshes/SM_Super90_ExtendedTube")

assert all([SM_CK, SM_BC, SM_SV, SM_SVLP, SM_DB, SK_M870, SM_M870TUBE, SK_S90MW, SM_S90TUBE])
u.AutomationLibrary.finish_loading_before_screenshot()

actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
STUDIO_Z = 5200.0
origin = u.Vector(0.0, 0.0, STUDIO_Z)
spawned = []

for existing in actors_sub.get_all_level_actors():
    for lc in existing.get_components_by_class(u.LightComponent):
        if lc.is_visible(): lc.set_visibility(False)
    for ppc in existing.get_components_by_class(u.PostProcessComponent):
        if ppc.get_editor_property("enabled"): ppc.set_editor_property("enabled", False)
    if isinstance(existing, u.PostProcessVolume) and existing.get_editor_property("enabled"):
        existing.set_editor_property("enabled", False)
    if isinstance(existing, (u.ExponentialHeightFog, u.SkyAtmosphere)):
        rc = existing.root_component
        if rc and rc.is_visible(): rc.set_visibility(False)


def spawn_a(cls, loc, rot=u.Rotator()):
    a = actors_sub.spawn_actor_from_class(cls, loc, rot, transient=True)
    spawned.append(a)
    return a


sl = spawn_a(u.SkyLight, origin + u.Vector(0, 0, 350))
sl.light_component.set_mobility(u.ComponentMobility.MOVABLE)
sl.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
cube = u.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment") or u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap")
if cube is not None: sl.light_component.set_cubemap(cube)
sl.light_component.set_intensity(2.6)
sl.light_component.set_light_color(u.LinearColor(0.96, 0.98, 1.0, 1.0))
sl.light_component.set_cast_shadows(False)
sl.light_component.recapture_sky()

for rot, power, col in [
    (u.Rotator(roll=0.0, pitch=-36.0, yaw= +55.0), 4.2, u.LinearColor(1.00, 0.98, 0.94, 1.0)),
    (u.Rotator(roll=0.0, pitch=-24.0, yaw=-135.0), 3.0, u.LinearColor(0.86, 0.93, 1.00, 1.0)),
    (u.Rotator(roll=0.0, pitch=-48.0, yaw=-170.0), 2.8, u.LinearColor(0.95, 0.98, 1.00, 1.0)),
    (u.Rotator(roll=0.0, pitch=+18.0, yaw= +75.0), 1.6, u.LinearColor(0.88, 0.92, 0.98, 1.0)),
]:
    dl = spawn_a(u.DirectionalLight, origin + u.Vector(0, 0, 250), rot)
    dl.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    dl.light_component.set_intensity(power)
    dl.light_component.set_light_color(col)
    dl.light_component.set_cast_shadows(False)

anchor = origin + u.Vector(0.0, -56.0, -73.5)
for loc_off, intensity, col in [
    (u.Vector(-55.0, -30.0, +40.0), 22.0, u.LinearColor(1.00, 0.99, 0.95, 1.0)),
    (u.Vector(-50.0, +35.0, +25.0), 14.0, u.LinearColor(0.88, 0.94, 1.00, 1.0)),
    (u.Vector(+55.0, -10.0, +35.0), 14.0, u.LinearColor(0.95, 0.98, 1.00, 1.0)),
]:
    rl = spawn_a(u.RectLight, anchor + loc_off, u.MathLibrary.find_look_at_rotation(anchor + loc_off, anchor))
    rl.rect_light_component.set_mobility(u.ComponentMobility.MOVABLE)
    rl.rect_light_component.set_intensity(intensity)
    rl.rect_light_component.set_source_width(90.0)
    rl.rect_light_component.set_source_height(60.0)
    rl.rect_light_component.set_attenuation_radius(500.0)
    rl.rect_light_component.set_light_color(col)
    rl.rect_light_component.set_cast_shadows(False)

bg_actor = spawn_a(u.StaticMeshActor, origin + u.Vector(-180.0, 0.0, 0.0), u.Rotator())
bg_comp = bg_actor.static_mesh_component
bg_comp.set_mobility(u.ComponentMobility.MOVABLE)
bg_comp.set_static_mesh(u.load_asset("/Engine/BasicShapes/Cube"))
bg_comp.set_world_scale3d(u.Vector(0.1, 18.0, 12.0))
bg_comp.set_cast_shadow(False)
mi_bg = bg_comp.create_dynamic_material_instance(0, u.load_asset("/Engine/BasicShapes/BasicShapeMaterial"))
if mi_bg: mi_bg.set_vector_parameter_value("Color", u.LinearColor(0.085, 0.098, 0.120, 1.0))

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


def capture_view(filename, cam_world, target_world, show_actors, fov=28.0, warmup=6):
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
    u.log(f"CAPTURED_D3D12_M870: {filename}")


def spawn_tube_shotgun(sk_asset, tube_sm, seat_cm, cap_prefix, muzzle_sm, with_ext=False):
    ga = spawn_a(u.SkeletalMeshActor, origin, u.Rotator())
    gc = ga.skeletal_mesh_component
    gc.set_skeletal_mesh_asset(sk_asset)
    gc.set_forced_lod(1)
    gc.show_all_material_sections(0)
    for idx, m in enumerate(sk_asset.materials):
        sn = str(m.material_slot_name).lower()
        mn = m.material_interface.get_name().lower() if m.material_interface else ""
        if any(k in sn or k in mn for k in ("manny", "bare", "12gauge")) or (with_ext and sn.startswith(cap_prefix)):
            gc.show_material_section(idx, idx, False, 0)

    seat_pos = origin + u.Vector(*seat_cm)
    seat_rot = u.Rotator(roll=0.0, pitch=0.0, yaw=-90.0)
    ma = spawn_a(u.StaticMeshActor, seat_pos, seat_rot)
    mc = ma.static_mesh_component
    mc.set_mobility(u.ComponentMobility.MOVABLE)
    mc.set_static_mesh(muzzle_sm)
    mc.set_editor_property("forced_lod_model", 1)

    acts = [ga, ma]
    if with_ext:
        ta = spawn_a(u.StaticMeshActor, origin, u.Rotator())
        tc = ta.static_mesh_component
        tc.set_mobility(u.ComponentMobility.MOVABLE)
        tc.set_static_mesh(tube_sm)
        tc.set_editor_property("forced_lod_model", 1)
        acts.append(ta)
    return acts, seat_pos


m870_seat = (0.0, -50.9051, -73.0469)
s90_seat  = (0.0, -49.9307, -74.43155)

cases = [
    ("M01_M870_Ext_CK12F.png",     SK_M870,  SM_M870TUBE, m870_seat, "m870_factorytubecap", SM_CK,   True,  u.Vector(-26.0, -12.0,  +2.5), u.Vector(0.0,  -5.5, -1.0), 28.0),
    ("M02_M870_Ext_BC12V.png",     SK_M870,  SM_M870TUBE, m870_seat, "m870_factorytubecap", SM_BC,   True,  u.Vector(-23.0, -10.5,  +2.8), u.Vector(0.0,  -4.0, -1.0), 28.0),
    ("M03_M870_Fac_SV12X.png",     SK_M870,  SM_M870TUBE, m870_seat, "m870_factorytubecap", SM_SV,   False, u.Vector(-52.0, -24.0, +10.0), u.Vector(0.0, -10.0, -1.8), 30.0),
    ("M04_M870_Ext_SV12XLP.png",   SK_M870,  SM_M870TUBE, m870_seat, "m870_factorytubecap", SM_SVLP, True,  u.Vector(-44.0, -26.0, +16.0), u.Vector(0.0, -11.5, -1.0), 30.0),
    ("M05_M870_Ext_DB12W.png",     SK_M870,  SM_M870TUBE, m870_seat, "m870_factorytubecap", SM_DB,   True,  u.Vector(-28.0, -18.0, +13.0), u.Vector(0.0,  -5.8, -0.8), 30.0),
    ("M06_S90MW22_Ext_SV12XLP.png",SK_S90MW, SM_S90TUBE,  s90_seat,  "s90_factorytubecap_", SM_SVLP, True,  u.Vector(-44.0, -26.0, +16.0), u.Vector(0.0, -11.5, -1.0), 30.0),
]
for fn, sk, tsm, seat, cp, msm, ext, cam_d, tgt_d, fov in cases:
    acts, sp = spawn_tube_shotgun(sk, tsm, seat, cp, msm, with_ext=ext)
    capture_view(fn, sp + cam_d, sp + tgt_d, acts, fov=fov)
    for a in acts: a.destroy_actor()

for a in spawned:
    try:
        if a and a.is_valid(): a.destroy_actor()
    except Exception:
        pass
u.log("M870_AND_S90MW22_D3D12_DONE")
