r"""Step 2: Real UE 5.8 D3D12 SM6 visual fit verification for ALL 6 LMGs & Snipers (+ M24 Advanced Action = 7 configs!)
mounting QJB-201's exact 4K PBR bipod (SM_LMG201_BipodBase, BipodLegA, BipodLegB).
Captures both Side Profile + Close-up Clamp Macro for every single host!
"""
import math
from pathlib import Path
import unreal as u

OUT_DIR = Path(r"D:\FPS3D\FPSGAME\Work\UnifiedBipod201_20261226\LiveD3D12")
OUT_DIR.mkdir(parents=True, exist_ok=True)
REVIEW_OUT = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\UnifiedBipod201_20261226\UB201_D3D12_All6_FitQA.png")
REVIEW_OUT.parent.mkdir(parents=True, exist_ok=True)

u.SystemLibrary.execute_console_command(None, "r.TextureStreaming 0")
u.SystemLibrary.execute_console_command(None, "r.Streaming.FullyLoadUsedTextures 1")
u.SystemLibrary.execute_console_command(None, "r.Streaming.PoolSize 4096")
u.SystemLibrary.execute_console_command(None, "r.ForceLOD 0")

SM_BASE = u.load_asset("/Game/Weapons/LMG201/Production20260927/SM_LMG201_BipodBase")
SM_LEGA = u.load_asset("/Game/Weapons/LMG201/Production20260927/SM_LMG201_BipodLegA")
SM_LEGB = u.load_asset("/Game/Weapons/LMG201/Production20260927/SM_LMG201_BipodLegB")
SM_M24_ADV = u.load_asset("/Game/Weapons/M24/AdvancedAction20261029/Meshes/SM_M24_m24_advanced_action")
assert all([SM_BASE, SM_LEGA, SM_LEGB, SM_M24_ADV])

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
    (u.Rotator(roll=0.0, pitch=-32.0, yaw= +55.0), 4.0, u.LinearColor(1.00, 0.98, 0.94, 1.0)),
    (u.Rotator(roll=0.0, pitch=-22.0, yaw=-135.0), 3.0, u.LinearColor(0.86, 0.93, 1.00, 1.0)),
    (u.Rotator(roll=0.0, pitch=+20.0, yaw= +75.0), 2.2, u.LinearColor(0.92, 0.96, 1.00, 1.0)),
]:
    dl = spawn_a(u.DirectionalLight, origin + u.Vector(0, 0, 250), rot)
    dl.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    dl.light_component.set_intensity(power)
    dl.light_component.set_light_color(col)
    dl.light_component.set_cast_shadows(False)

bg_actor = spawn_a(u.StaticMeshActor, origin + u.Vector(-300.0, 0.0, 0.0), u.Rotator())
bg_comp = bg_actor.static_mesh_component
bg_comp.set_mobility(u.ComponentMobility.MOVABLE)
bg_comp.set_static_mesh(u.load_asset("/Engine/BasicShapes/Cube"))
bg_comp.set_world_scale3d(u.Vector(0.1, 24.0, 18.0))
bg_comp.set_cast_shadow(False)
mi_bg = bg_comp.create_dynamic_material_instance(0, u.load_asset("/Engine/BasicShapes/BasicShapeMaterial"))
if mi_bg: mi_bg.set_vector_parameter_value("Color", u.LinearColor(0.10, 0.115, 0.138, 1.0))

rt = u.RenderingLibrary.create_render_target2d(
    world, 960, 640, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB, u.LinearColor(0.10, 0.115, 0.138, 1.0)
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
pps.set_editor_property("override_dynamic_global_illumination_method", True)
pps.set_editor_property("dynamic_global_illumination_method", u.DynamicGlobalIlluminationMethod.NONE)
pps.set_editor_property("override_reflection_method", True)
pps.set_editor_property("reflection_method", u.ReflectionMethod.NONE)
cap.post_process_settings = pps

H0 = u.Vector(0.08, 46.498, -1.398)
P0 = u.Vector(1.356, 46.498, -1.398)
P1 = u.Vector(-1.196, 46.498, -1.398)


def quat_from_sight_up_5deg():
    ang_deg = math.degrees(math.atan2(-0.087155794, 0.996194694))
    return u.MathLibrary.rotator_from_axis_and_angle(u.Vector(0.0, 1.0, 0.0), ang_deg).quaternion()


def compute_m24_mount(sk_comp):
    # Exact reproduction of M24Attachments::Mount(Host)
    rear  = sk_comp.get_socket_transform("WPN_RearSight", u.RelativeTransformSpace.RTS_COMPONENT).translation
    front = sk_comp.get_socket_transform("WPN_FrontSight", u.RelativeTransformSpace.RTS_COMPONENT).translation
    mag   = sk_comp.get_socket_transform("WPN_SOCKET_Magazine", u.RelativeTransformSpace.RTS_COMPONENT).translation
    root_tf = sk_comp.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_COMPONENT)

    s_rear  = u.Vector(-0.0254083425, 0.1819224795, 17.7973091602)
    s_front = u.Vector(-0.0254083425, -41.1078542471, 17.7973091602)
    s_mag   = u.Vector(0.0000016143, -18.4658959508, 5.5959127843)

    src_rot = u.MathLibrary.make_rot_from_xz(s_front - s_rear, s_rear - s_mag).quaternion()
    tgt_rot = u.MathLibrary.make_rot_from_xz(front - rear, rear - mag).quaternion()
    src_inv = u.Quat(-src_rot.x, -src_rot.y, -src_rot.z, src_rot.w)
    rot = tgt_rot * src_inv
    scale = (front - rear).length() / (s_front - s_rear).length()
    in_comp = u.Transform()
    in_comp.rotation = rot
    in_comp.translation = rear - rot.rotate_vector(s_rear * scale)
    in_comp.scale3d = u.Vector(scale, scale, scale)
    # Relative to WPN_root:
    return u.MathLibrary.make_relative_transform(in_comp, root_tf)


def hide_sections(sk_comp, keywords):
    sk = sk_comp.skeletal_mesh_asset
    for i, m in enumerate(sk.materials):
        sn = str(m.material_slot_name)
        if any(k in sn for k in keywords) or "Arm" in sn or "Manny" in sn or "Skin" in sn or "Glove" in sn or "BareSkin" in sn:
            sk_comp.show_material_section(i, i, False, 0)


# Host configs to test:
# (tag, sk_path, is_m24, is_m24_adv, has_5deg, target_hinge_cm, hide_keys)
CONFIGS = [
    ("01_LMG201_Ref", "/Game/Weapons/LMG201/Cover10/SK_LMG201_Cover10",
     False, False, False, u.Vector(0.08, 46.498, -1.398),
     ["M_LMG201_Feed__", "M_LMG201_Cloth33__"]),
    ("02_PKM", "/Game/Weapons/PKMLowpoly20260922/Accessories14/SK_PKM_Manny_Modular",
     False, False, False, u.Vector(0.00, 54.98, 1.16),
     ["__New"]),
    ("03_M249", "/Game/Weapons/M249/SK_M249_V7",
     False, False, True, u.Vector(0.18, 42.10, 2.25),
     ["M249_Bipod", "M249_Factory_Foregrip", "M249_OpticalHousing", "M249_Magnifier", "M249_OpticRiser", "__New"]),
    ("04_SVD", "/Game/Weapons/SVDDragunov20260922/StockAdapter20260923/SK_SVD_ModularStock",
     False, False, False, u.Vector(0.00, 48.45, -1.00),
     []),
    ("05_SVCH", "/Game/Weapons/SVCH/Replacement20261018/RealSights20261019/SK_SVCH_RealFoldingSights",
     False, False, True, u.Vector(-0.30, 47.80, 1.19),
     []),
    ("06_M24_Factory", "/Game/Weapons/M24/MotionMagazine20261027/SK_M24_MotionV9",
     True, False, False, u.Vector(0.00, -45.00, 4.32),
     []),
    ("07_M24_Advanced", "/Game/Weapons/M24/MotionMagazine20261027/SK_M24_MotionV9",
     True, True, False, u.Vector(0.00, -53.50, 4.14),
     ["M24_FactoryFront", "M24_FactoryRearSeat"]),
]


def capture_one(show_actors, cam_loc, target_loc, fov, png_name):
    rot = u.MathLibrary.find_look_at_rotation(cam_loc, target_loc)
    fwd = u.MathLibrary.get_forward_vector(rot)
    bg_comp.set_world_location(target_loc + fwd * 220.0, False, False)
    bg_comp.set_world_rotation(rot, False, False)
    cap.clear_show_only_components()
    cap.show_only_component(bg_comp)
    for act in show_actors:
        if act != bg_actor:
            cap.show_only_actor_components(act)
    cap_a.set_actor_location_and_rotation(cam_loc, rot, False, False)
    cap.fov_angle = fov
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(4):
        cap.capture_scene()
        u.RenderingLibrary.read_render_target_raw_pixel(world, rt, 480, 320, False)
    u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), png_name)
    u.log(f"CAPTURED: {png_name}")


def run_all():
    captured_pairs = []
    for tag, sk_path, is_m24, is_m24_adv, has_5deg, target_hinge, hide_keys in CONFIGS:
        sk = u.load_asset(sk_path)
        assert sk, f"Missing {sk_path}"
        host = spawn_a(u.SkeletalMeshActor, origin, u.Rotator())
        sk_c = host.skeletal_mesh_component
        sk_c.set_skeletal_mesh_asset(sk)
        sk_c.set_forced_lod(1)
        # Hide arm sections and unwanted sections
        hide_sections(sk_c, hide_keys)

        # For M249, also measure exact non-bipod underside at Y=42 in upright frame!
        extra_actors = [host, bg_actor]

        # Spawn M24 Advanced Action chassis if requested
        if is_m24_adv:
            m24_mount = compute_m24_mount(sk_c)
            adv_a = spawn_a(u.StaticMeshActor, origin, u.Rotator())
            adv_c = adv_a.static_mesh_component
            adv_c.set_mobility(u.ComponentMobility.MOVABLE)
            adv_c.set_static_mesh(SM_M24_ADV)
            adv_a.attach_to_component(sk_c, "WPN_root", u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, False)
            adv_c.set_relative_transform(m24_mount, False, False)
            extra_actors.append(adv_a)

        # Build exact Bipod Base + LegA + LegB attachment!
        base_a = spawn_a(u.StaticMeshActor, origin, u.Rotator())
        base_c = base_a.static_mesh_component
        base_c.set_mobility(u.ComponentMobility.MOVABLE)
        base_c.set_static_mesh(SM_BASE)
        base_a.attach_to_component(sk_c, "WPN_root", u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, False)

        if is_m24:
            m24_mount = compute_m24_mount(sk_c)
            q180 = u.MathLibrary.rotator_from_axis_and_angle(u.Vector(0.0, 0.0, 1.0), 180.0).quaternion()
            local_in_m24 = u.Transform()
            local_in_m24.rotation = q180
            local_in_m24.translation = target_hinge - q180.rotate_vector(H0)
            local_in_m24.scale3d = u.Vector(1.0, 1.0, 1.0)
            # Compose: base_rel = local_in_m24 * m24_mount
            base_rel = u.MathLibrary.compose_transforms(local_in_m24, m24_mount)
        else:
            q = quat_from_sight_up_5deg() if has_5deg else u.Quat()
            base_rel = u.Transform()
            base_rel.rotation = q
            base_rel.translation = q.rotate_vector(target_hinge - H0) * 0.01
            base_rel.scale3d = u.Vector(0.01, 0.01, 0.01)

        base_c.set_relative_transform(base_rel, False, False)

        leg_actors = []
        for mesh, piv in ((SM_LEGA, P0), (SM_LEGB, P1)):
            la = spawn_a(u.StaticMeshActor, origin, u.Rotator())
            lc = la.static_mesh_component
            lc.set_mobility(u.ComponentMobility.MOVABLE)
            lc.set_static_mesh(mesh)
            la.attach_to_component(base_c, "", u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, False)
            ltf = u.Transform()
            ltf.translation = piv
            ltf.rotation = u.Quat()
            ltf.scale3d = u.Vector(1.0, 1.0, 1.0)
            lc.set_relative_transform(ltf, False, False)
            leg_actors.append(la)

        show_list = extra_actors + [base_a] + leg_actors

        # Compute exact world-space hinge & weapon direction from base_c!
        base_wt = base_c.get_world_transform()
        hinge_w = base_wt.transform_location(H0)
        fwd_w   = base_wt.transform_direction(u.Vector(0.0, 1.0, 0.0)).normal()
        up_w    = base_wt.transform_direction(u.Vector(0.0, 0.0, 1.0)).normal()
        right_w = base_wt.transform_direction(u.Vector(1.0, 0.0, 0.0)).normal()
        u.log(f"FIT {tag}: hinge_w=({hinge_w.x:.2f},{hinge_w.y:.2f},{hinge_w.z:.2f}) up=({up_w.x:.3f},{up_w.y:.3f},{up_w.z:.3f}) fwd=({fwd_w.x:.3f},{fwd_w.y:.3f},{fwd_w.z:.3f})")

        # Shot A: Side 3/4 overview showing full front half of gun + full bipod legs
        aim_side = hinge_w - fwd_w * 4.0 - up_w * 5.0
        cam_side = aim_side - right_w * 52.0 + fwd_w * 14.0 + up_w * 6.0
        p_side = f"{tag}_side.png"
        capture_one(show_list, cam_side, aim_side, 32.0, p_side)

        # Shot B: Tight macro close-up on the clamp seat junction (slightly below looking across!)
        aim_macro = hinge_w + up_w * 2.2
        cam_macro = aim_macro - right_w * 16.5 + fwd_w * 5.0 - up_w * 0.5
        p_macro = f"{tag}_macro.png"
        capture_one(show_list, cam_macro, aim_macro, 26.0, p_macro)

        captured_pairs.append((tag, p_side, p_macro))

        for a in [host, base_a] + leg_actors + ([extra_actors[2]] if is_m24_adv else []):
            a.destroy_actor()

    for a in spawned:
        try:
            if a:
                a.destroy_actor()
        except Exception:
            pass
    u.log(f"ALL_CAPTURED: {len(captured_pairs)} pairs")


if __name__ == "__main__":
    run_all()
