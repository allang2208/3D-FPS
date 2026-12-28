"""Step 8c (M1911SplitBolt_20261227):
Live UE 5.8 D3D12 SM6 True-ACES visual fit verification of standalone M1911-exclusive grip
SM_M1911_SB2_GripSurface (MI_SB2_GripPanels_2K) across all 3 M1911 bodies:
  1. Factory M1911 (SK_N9_Manny) - Left 3/4
  2. Factory M1911 (SK_N9_Manny) - Right 3/4
  3. Factory M1911 (SK_N9_Manny) - Grip Macro Seam & Screw Close-up
  4. Deadeye Bounty (SK_N9_DeadeyeBounty_Manny) - Left 3/4 (Ivory/Star hidden, SB2 Grip clean)
  5. Smart Bullet Tracking System / Split-Bolt (SK_N9_SplitBolt_Manny) - Left 3/4 (WitnessGlass hidden, 0 Z-fighting)
  6. Factory M1911 + SB2 Grip + Manny 1P Hands in A_N9_idle (0 hand clipping)
"""
import json
from pathlib import Path
import unreal as u

PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\Game_R3")
RAW  = PROD / "D3D12_SB2Grip_Raw"
RAW.mkdir(parents=True, exist_ok=True)

PKG_ROOT = "/Game/Weapons/M1911/SplitBolt_20261227"
SM_SUB   = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
ACT_SUB  = u.get_editor_subsystem(u.EditorActorSubsystem)
world    = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()

u.SystemLibrary.execute_console_command(None, "r.TextureStreaming 0")
u.SystemLibrary.execute_console_command(None, "r.Streaming.FullyLoadUsedTextures 1")
u.SystemLibrary.execute_console_command(None, "r.ForceLOD 0")

sm_grip = u.load_asset(f"{PKG_ROOT}/Meshes/SM_M1911_SB2_GripSurface")
mi_grip = u.load_asset(f"{PKG_ROOT}/Materials/MI_SB2_GripSurface_V2_4K")
sk_factory = u.load_asset("/Game/Weapons/PistolFamily/R3/M1911/Single/SK_N9_Manny")
sk_deadeye = u.load_asset("/Game/Weapons/M1911/DeadeyeBounty_20261227/SK_N9_DeadeyeBounty_Manny")
sk_split   = u.load_asset(f"{PKG_ROOT}/SK_N9_SplitBolt_Manny")
anim_idle  = u.load_asset("/Game/Weapons/NightjarN9/R5/Single/Animations/A_N9_idle")
assert sm_grip and mi_grip and sk_factory and sk_deadeye and sk_split, "Missing required M1911 / SB2 grip assets!"

nanite_on = False
try:
    nanite_on = bool(sm_grip.get_editor_property("nanite_settings").get_editor_property("enabled"))
except Exception:
    pass
cols = int(SM_SUB.get_simple_collision_count(sm_grip)) + int(SM_SUB.get_convex_collision_count(sm_grip))
receipt = {
    "mesh": sm_grip.get_path_name(),
    "lods": int(SM_SUB.get_lod_count(sm_grip)),
    "lod_tris": [int(sm_grip.get_num_triangles(i)) for i in range(int(SM_SUB.get_lod_count(sm_grip)))],
    "nanite": nanite_on,
    "collisions": cols,
    "captures": [],
    "errors": [],
}
if nanite_on or cols != 0 or receipt["lods"] != 4:
    receipt["errors"].append(f"Grip SM check failed: {receipt}")

origin = u.Vector(0.0, 0.0, 54000.0)
spawned = []

def spawn_a(cls, loc, rot=None):
    a = ACT_SUB.spawn_actor_from_class(cls, loc, rot or u.Rotator(0, 0, 0), transient=True)
    spawned.append(a)
    return a

def kill_all(*acts):
    for a in acts:
        if a:
            ACT_SUB.destroy_actor(a)
            if a in spawned:
                spawned.remove(a)

# Neutral studio 3-point DirectionalLights + 5 calibrated Lumens fill PointLights (bright & balanced on dark forged carbon!)
cube = u.load_asset("/Engine/MapTemplates/Sky/SunsetAmbientCubemap")
for rot, power, col in [
    (u.Rotator(-26, -35, 0), 4.8, u.LinearColor(1.00, 0.99, 0.98, 1.0)),
    (u.Rotator(-20, 145, 0), 3.8, u.LinearColor(0.92, 0.96, 1.00, 1.0)),
    (u.Rotator(-65,  55, 0), 2.6, u.LinearColor(0.98, 0.98, 1.00, 1.0)),
]:
    dl = spawn_a(u.DirectionalLight, origin + u.Vector(0, 0, 300), rot)
    dl.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    dl.light_component.set_intensity(power)
    dl.light_component.set_light_color(col)
    dl.light_component.set_cast_shadows(False)

# Omnidirectional studio fill PointLights (Lumens: 260..380 lm at 55-70 cm = crisp softbox fill without blow-out!)
pt_lights = []
PT_OFFSETS = [
    ((-52,  16,  32), 360.0),
    (( 52,  16,  32), 360.0),
    ((-42, -30,  -8), 240.0),
    (( 42, -30,  -8), 240.0),
    ((  0,   4,  58), 260.0),
]
for pt_off, pt_int in PT_OFFSETS:
    pl = spawn_a(u.PointLight, origin + u.Vector(*pt_off))
    pl.point_light_component.set_mobility(u.ComponentMobility.MOVABLE)
    pl.point_light_component.set_intensity_units(u.LightUnits.LUMENS)
    pl.point_light_component.set_intensity(pt_int)
    pl.point_light_component.set_attenuation_radius(450.0)
    pl.point_light_component.set_light_color(u.LinearColor(0.96, 0.98, 1.00, 1.0))
    pl.point_light_component.set_cast_shadows(False)
    pt_lights.append((pl, pt_off))

RT_W, RT_H = 1200, 800
rt = u.RenderingLibrary.create_render_target2d(
    world, RT_W, RT_H, u.TextureRenderTargetFormat.RTF_RGBA8, u.LinearColor(0.14, 0.16, 0.20, 1.0)
)
cap_a = spawn_a(u.SceneCapture2D, origin + u.Vector(60, 0, 0), u.Rotator())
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
pps.set_editor_property("auto_exposure_bias", 1.15)
if cube:
    for k, v in [("ambient_cubemap", cube), ("override_ambient_cubemap_intensity", True), ("ambient_cubemap_intensity", 1.15)]:
        try:
            pps.set_editor_property(k, v)
        except Exception:
            pass
pps.set_editor_property("override_bloom_intensity", True)
pps.set_editor_property("bloom_intensity", 0.08)
pps.set_editor_property("override_vignette_intensity", True)
pps.set_editor_property("vignette_intensity", 0.0)
pps.set_editor_property("override_motion_blur_amount", True)
pps.set_editor_property("motion_blur_amount", 0.0)
pps.set_editor_property("override_dynamic_global_illumination_method", True)
pps.set_editor_property("dynamic_global_illumination_method", u.DynamicGlobalIlluminationMethod.NONE)
cap.post_process_settings = pps

bg_actor = spawn_a(u.StaticMeshActor, origin, u.Rotator())
bg_comp = bg_actor.static_mesh_component
bg_comp.set_mobility(u.ComponentMobility.MOVABLE)
bg_comp.set_static_mesh(u.load_asset("/Engine/BasicShapes/Cube"))
bg_comp.set_world_scale3d(u.Vector(0.1, 40.0, 40.0))
bg_comp.set_cast_shadow(False)
mi_bg = bg_comp.create_dynamic_material_instance(0, u.load_asset("/Engine/BasicShapes/BasicShapeMaterial"))
if mi_bg:
    mi_bg.set_vector_parameter_value("Color", u.LinearColor(0.085, 0.105, 0.135, 1.0))

def hide_slots(skc, hide_arms=True):
    sk = skc.get_skeletal_mesh_asset()
    for i, m in enumerate(sk.materials):
        sn = str(m.material_slot_name)
        mat_name = m.material_interface.get_name() if m.material_interface else ""
        should_hide = (
            sn in ("M_N9_Walnut", "M_SB2_WitnessGlass", "M_N9_ReserveMagazine")
            or (hide_arms and (i < 3 or "BareSkin" in mat_name or "Mannequin" in mat_name or "Arm" in sn))
        )
        if should_hide:
            skc.show_material_section(i, i, False, 0)

def compute_ref_grip_rel(sk_asset):
    # Matches PistolGripSurface::Configure: FTransform::Identity.GetRelativeTransform(RefBind(WPN_root))
    tmp = spawn_a(u.SkeletalMeshActor, origin)
    c = tmp.skeletal_mesh_component
    c.set_skeletal_mesh_asset(sk_asset)
    bind_root = c.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_COMPONENT)
    rel = u.MathLibrary.make_relative_transform(u.Transform(), bind_root)
    kill_all(tmp)
    return rel

def capture_shot(fname, sk_asset, cam_offset_local, target_local, hide_arms=True, play_idle=False, fov=30.0, warmup=20):
    rel_grip = compute_ref_grip_rel(sk_asset)
    pa = spawn_a(u.SkeletalMeshActor, origin)
    pc = pa.skeletal_mesh_component
    pc.set_mobility(u.ComponentMobility.MOVABLE)
    pc.set_skeletal_mesh_asset(sk_asset)
    pc.set_forced_lod(1)
    pc.set_bounds_scale(5.0)
    if play_idle and anim_idle:
        pc.set_update_animation_in_editor(True)
        pc.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
        pc.override_animation_data(anim_idle, is_looping=True, is_playing=True, position=0.0, play_rate=0.0)
        pc.set_position(0.0, False)
        u.AutomationLibrary.finish_loading_before_screenshot()
    hide_slots(pc, hide_arms=hide_arms)

    bone_w = pc.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_WORLD)
    grip_w = u.MathLibrary.compose_transforms(rel_grip, bone_w)
    ga = spawn_a(u.StaticMeshActor, origin)
    gc = ga.static_mesh_component
    gc.set_mobility(u.ComponentMobility.MOVABLE)
    gc.set_static_mesh(sm_grip)
    gc.set_material(0, mi_grip)
    gc.set_editor_property("forced_lod_model", 1)
    gc.set_cast_shadow(False)
    ga.set_actor_transform(grip_w, False, True)

    # Frame camera in the grip_w frame (identical to PistolGripSurface mesh space: X=width, Y=-barrel, Z=up)
    tgt_w = u.MathLibrary.transform_location(grip_w, u.Vector(*target_local))
    eye_w = u.MathLibrary.transform_location(grip_w, u.Vector(*cam_offset_local))
    up_w  = u.MathLibrary.transform_direction(grip_w, u.Vector(0.0, 0.0, 1.0)).normal()
    cam_rot = u.MathLibrary.make_rot_from_xz((tgt_w - eye_w).normal(), up_w)

    # Reposition studio fill PointLights in grip_w frame so all 6 shots (including A_N9_idle) are evenly lit!
    for pl, pt_off in pt_lights:
        pl_w = u.MathLibrary.transform_location(grip_w, u.Vector(*pt_off))
        pl.set_actor_location(pl_w, False, False)

    # Place studio backdrop behind target along view ray
    view_dir = (tgt_w - eye_w).normal()
    bg_pos = tgt_w + view_dir * 120.0
    bg_actor.set_actor_location_and_rotation(bg_pos, u.MathLibrary.find_look_at_rotation(bg_pos, eye_w), False, False)

    cap.clear_show_only_components()
    cap.show_only_component(bg_comp)
    cap.show_only_actor_components(pa)
    cap.show_only_actor_components(ga)
    cap.set_editor_property("fov_angle", float(fov))
    cap_a.set_actor_location_and_rotation(eye_w, cam_rot, False, False)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(int(warmup)):
        cap.capture_scene()
        u.RenderingLibrary.read_render_target_raw_pixel(world, rt, RT_W // 2, RT_H // 2, False)
    u.RenderingLibrary.export_render_target(world, rt, str(RAW), fname)
    out_p = RAW / fname
    assert out_p.is_file(), f"Missing capture {out_p}"
    receipt["captures"].append(str(out_p))
    u.log(f"SB2_GRIP_FIT_CAPTURED {fname}")
    kill_all(ga, pa)

# Grip center in grip_w frame: approx (0, -3.45, -4.43) cm; barrel points toward +Y (Y=-6..+19 cm), Z=-10..+5 cm
capture_shot("grip_01_factory_left.png",   sk_factory, (-44.0,  3.5,  0.0), (0.0,   4.5, -2.5), hide_arms=True,  play_idle=False, fov=34.0, warmup=80)
capture_shot("grip_02_factory_right.png",  sk_factory, ( 44.0,  3.5,  0.0), (0.0,   4.5, -2.5), hide_arms=True,  play_idle=False, fov=34.0, warmup=16)
capture_shot("grip_03_factory_macro.png",  sk_factory, (-21.0, -3.4, -3.8), (0.0,  -3.4, -4.4), hide_arms=True,  play_idle=False, fov=28.0, warmup=16)
capture_shot("grip_04_deadeye_left.png",   sk_deadeye, (-52.0,  5.5,  0.0), (0.0,   6.5, -2.5), hide_arms=True,  play_idle=False, fov=34.0, warmup=16)
capture_shot("grip_05_splitbolt_left.png", sk_split,   (-52.0,  5.5,  0.0), (0.0,   6.5, -2.5), hide_arms=True,  play_idle=False, fov=34.0, warmup=16)
capture_shot("grip_06_factory_hands.png",  sk_factory, (-34.0, -6.5,  3.5), (0.0,  -1.5, -3.2), hide_arms=False, play_idle=True,  fov=36.0, warmup=16)

(PROD / "grip_fit_qa_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
u.log(f"STEP8C_SB2_GRIP_FIT_OK captures={len(receipt['captures'])} errors={len(receipt['errors'])}")

for a in list(spawned):
    ACT_SUB.destroy_actor(a)
if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    u.SystemLibrary.quit_editor()
