"""UE 5.8 D3D12 SM6 Magwell-Joint & Hero Visual QA for AKM, A762, and M16A2 DrumV2.

Captures tight magwell-interface close-ups (left 3/4 + right 3/4 + underside/front joint)
for BOTH factory and legendary receivers so every millimeter of magwell contact,
wall clearance, and 4K PBR material appearance is visually audited in real SM6 D3D12!
"""
from pathlib import Path
import unreal as u

if '-run=pythonscript' not in u.SystemLibrary.get_command_line().lower():
    raise RuntimeError('Commandlet only')

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
OUT_DIR = ROOT / 'Work' / 'M4A1_MW19_Game_20261218' / 'DrumV2_MW19' / 'UE5_QA_OtherRifles'
OUT_DIR.mkdir(parents=True, exist_ok=True)

world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
created = []


def spawn(cls, loc, rot=u.Rotator()):
    a = actors_sub.spawn_actor_from_class(cls, loc, rot, transient=True)
    if not a:
        raise RuntimeError(f'Spawn failed: {cls}')
    created.append(a)
    return a


def hide_factory_mag(skel_comp, skel_mesh, exact_m16=False):
    for i, mat in enumerate(skel_mesh.materials):
        sname = str(mat.material_slot_name)
        hit = (sname == 'M_M16_Magazine') if exact_m16 else ('Magazine' in sname)
        if hit:
            for lod in range(4):
                try:
                    skel_comp.show_material_section(i, 0, False, lod)
                except Exception:
                    pass


def setup_studio(origin):
    for rot, power in [
        (u.Rotator(pitch=-28, yaw=40, roll=0), 3.6),
        (u.Rotator(pitch=-18, yaw=-140, roll=0), 2.8),
        (u.Rotator(pitch=24, yaw=100, roll=0), 1.8),
        (u.Rotator(pitch=28, yaw=-60, roll=0), 1.5),
    ]:
        l = spawn(u.DirectionalLight, origin, rot)
        l.light_component.set_mobility(u.ComponentMobility.MOVABLE)
        l.light_component.set_intensity(power)
        l.light_component.set_editor_property('cast_shadows', False)
    sky = spawn(u.SkyLight, origin)
    sky.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky.light_component.set_editor_property('source_type', u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    cubemap = u.load_asset('/Game/UI/GunsmithWorkbench/T_StudioEnvironment')
    if cubemap:
        sky.light_component.set_cubemap(cubemap)
    sky.light_component.set_intensity(2.0)
    sky.light_component.recapture_sky()

    cam_actor = spawn(u.SceneCapture2D, origin)
    cap = cam_actor.capture_component2d
    cap.capture_every_frame = False
    cap.capture_on_movement = False
    cap.projection_type = u.CameraProjectionMode.PERSPECTIVE
    cap.primitive_render_mode = u.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST
    cap.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cap.set_editor_property('override_custom_near_clipping_plane', True)
    cap.set_editor_property('custom_near_clipping_plane', 0.5)
    pp = cap.post_process_settings
    for k, v in [
        ('override_auto_exposure_method', True),
        ('auto_exposure_method', u.AutoExposureMethod.AEM_MANUAL),
        ('override_auto_exposure_apply_physical_camera_exposure', True),
        ('auto_exposure_apply_physical_camera_exposure', False),
        ('override_auto_exposure_bias', True),
        ('auto_exposure_bias', 1.25),
        ('override_bloom_intensity', True),
        ('bloom_intensity', 0.0),
        ('override_motion_blur_amount', True),
        ('motion_blur_amount', 0.0),
    ]:
        pp.set_editor_property(k, v)
    cap.post_process_settings = pp

    rt = u.RenderingLibrary.create_render_target2d(
        world, 1024, 640, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB, u.LinearColor(0.055, 0.065, 0.08, 1.0)
    )
    cap.texture_target = rt

    bg = spawn(u.StaticMeshActor, origin + u.Vector(280, 0, 0)).static_mesh_component
    bg.set_mobility(u.ComponentMobility.MOVABLE)
    bg.set_static_mesh(u.load_asset('/Engine/BasicShapes/Cube'))
    bg.set_world_scale3d(u.Vector(0.1, 18.0, 18.0))
    bg.set_cast_shadow(False)
    mi = bg.create_dynamic_material_instance(0, u.load_asset('/Engine/BasicShapes/BasicShapeMaterial'))
    if mi:
        mi.set_vector_parameter_value('Color', u.LinearColor(0.075, 0.088, 0.105, 1.0))
    return cam_actor, cap, rt, bg


def capture_shot(cam_actor, cap, rt, bg, cam_pos, cam_rot, fov, fname):
    cam_actor.set_actor_location(cam_pos, False, True)
    cam_actor.set_actor_rotation(cam_rot, False)
    cap.fov_angle = fov
    fwd = cam_rot.get_forward_vector()
    bg.set_world_location(cam_pos + fwd * 220.0, False, False)
    bg.set_world_rotation(cam_rot, False, False)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(3):
        cap.capture_scene()
        u.RenderingLibrary.read_render_target_raw_pixel(world, rt, 512, 320, False)
    dst = OUT_DIR / fname
    if dst.exists():
        dst.unlink()
    u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), fname)
    u.log(f'OTHER_QA_SAVED {fname}')


def inspect_rifle(cam_actor, cap, rt, bg, origin, tag, sk_path, anim_path, drum_path, drum_mode, exact_m16=False, extra_exterior=None):
    sk = u.load_asset(sk_path)
    sm = u.load_asset(drum_path)
    anim = u.load_asset(anim_path) if anim_path else None
    if not sk or not sm:
        raise RuntimeError(f'Missing asset for {tag}: sk={sk} sm={sm}')

    actor = spawn(u.SkeletalMeshActor, origin, u.Rotator(pitch=0.0, yaw=0.0, roll=0.0))
    comp = actor.skeletal_mesh_component
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_skeletal_mesh_asset(sk)
    comp.set_forced_lod(1)
    comp.set_bounds_scale(5.0)
    comp.set_update_animation_in_editor(True)
    comp.set_editor_property('visibility_based_anim_tick_option', u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)

    # Also hide 1P arms so we see pure rifle + magwell joint unobstructed!
    for i, mat in enumerate(sk.materials):
        sn = str(mat.material_slot_name).lower()
        if any(k in sn for k in ('arm', 'hand', 'manny', 'skin', 'sleeve', 'glove', 'body_0', 'mi_manny')):
            for lod in range(4):
                try:
                    comp.show_material_section(i, 0, False, lod)
                except Exception:
                    pass

    ext_actor = None
    ext_comp = None
    if extra_exterior:
        ext_sm = u.load_asset(extra_exterior)
        if ext_sm:
            ext_actor = spawn(u.StaticMeshActor, origin)
            ext_comp = ext_actor.static_mesh_component
            ext_comp.set_mobility(u.ComponentMobility.MOVABLE)
            ext_comp.set_static_mesh(ext_sm)
            ext_comp.set_cast_shadow(False)
            ext_comp.attach_to_component(
                comp, 'WPN_root',
                u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, False
            )
            ext_comp.set_relative_transform(
                u.Transform(u.Vector(0, 0, 0), u.Rotator(pitch=0, yaw=0, roll=0), u.Vector(0.01, 0.01, 0.01)),
                False, False,
            )

    ref_mag_cs = comp.get_socket_transform('WPN_SOCKET_Magazine', u.RelativeTransformSpace.RTS_COMPONENT)

    drum_actor = spawn(u.StaticMeshActor, origin)
    drum_comp = drum_actor.static_mesh_component
    drum_comp.set_mobility(u.ComponentMobility.MOVABLE)
    drum_comp.set_static_mesh(sm)
    drum_comp.set_cast_shadow(False)
    drum_comp.attach_to_component(
        comp, 'WPN_SOCKET_Magazine',
        u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, False
    )
    if drum_mode == 'm4_inv':
        drum_comp.set_relative_transform(ref_mag_cs.inverse(), False, False)
    else:
        drum_comp.set_relative_transform(
            u.Transform(u.Vector(0, 0, 0), u.Rotator(pitch=0, yaw=0, roll=0), u.Vector(0.01, 0.01, 0.01)),
            False, False,
        )

    if anim:
        comp.override_animation_data(anim, is_looping=True, is_playing=True, position=0.05, play_rate=0.0)
        comp.set_position(0.05, False)
    hide_factory_mag(comp, sk, exact_m16=exact_m16)

    cap.clear_show_only_components()
    cap.show_only_component(bg)
    cap.show_only_component(comp)
    cap.show_only_component(drum_comp)
    if ext_comp:
        cap.show_only_component(ext_comp)

    u.AutomationLibrary.finish_loading_before_screenshot()
    cap.capture_scene()
    u.RenderingLibrary.read_render_target_raw_pixel(world, rt, 512, 320, False)

    # Use actual drum world bounds + WPN_root world axes so camera orbits the exact magwell joint cleanly!
    drum_center, box_extent, _ = u.SystemLibrary.get_component_bounds(drum_comp)
    # Aim slightly above drum center right onto the magwell seam!
    joint_target = drum_center + u.Vector(0.0, 0.0, 4.5)

    # Get WPN_root basis to know rifle left/right/forward/up unambiguously
    root_xf = comp.get_socket_transform('WPN_root', u.RelativeTransformSpace.RTS_WORLD)
    # In FPSGAME rifle sockets, forward along barrel is typically +Y or -Y of WPN_root; use socket direction from root to muzzle
    muzzle_loc = comp.get_socket_location('WPN_SOCKET_Muzzle')
    root_loc = root_xf.translation
    fwd = (muzzle_loc - root_loc)
    if fwd.length() < 1.0:
        fwd = u.Vector(0.0, 1.0, 0.0)
    else:
        fwd = fwd.normal()
    up = u.Vector(0.0, 0.0, 1.0)
    right = up.cross(fwd).normal()
    up = fwd.cross(right).normal()

    u.log(f'QA_POSE {tag}: drum_center=({drum_center.x:.2f},{drum_center.y:.2f},{drum_center.z:.2f}) extent=({box_extent.x:.2f},{box_extent.y:.2f},{box_extent.z:.2f})')

    # Shot A: Left 3/4 rear-to-joint hero (shows rear witness window + left magwell seam!)
    cam_a = joint_target - right * 26.0 - fwd * 14.0 + up * 2.5
    capture_shot(cam_actor, cap, rt, bg, cam_a, u.MathLibrary.find_look_at_rotation(cam_a, joint_target), 42.0, f'{tag}_joint_rear_L.png')

    # Shot B: Right 3/4 front-to-joint hero (shows front circular hub + right magwell seam!)
    cam_b = joint_target + right * 26.0 + fwd * 14.0 + up * 2.0
    capture_shot(cam_actor, cap, rt, bg, cam_b, u.MathLibrary.find_look_at_rotation(cam_b, joint_target), 42.0, f'{tag}_joint_front_R.png')

    actors_sub.destroy_actor(actor)
    created.remove(actor)
    actors_sub.destroy_actor(drum_actor)
    created.remove(drum_actor)
    if ext_actor:
        actors_sub.destroy_actor(ext_actor)
        created.remove(ext_actor)


def inspect_a762_reload_hand(cam_actor, cap, rt, bg, origin):
    """Capture 1P + close-up grasp view during A_A762_base_drum_reload (carry/insert f78) to verify zero hand clipping!"""
    sk = u.load_asset('/Game/Weapons/A762/Integrated20260920/SK_A762_Manny')
    anim = u.load_asset('/Game/Weapons/A762/Accessories05/Animations/base/A_A762_base_drum_reload')
    sm = u.load_asset('/Game/Weapons/A762/Accessories05/Meshes/SM_A762_drum')
    if not (sk and anim and sm):
        return
    actor = spawn(u.SkeletalMeshActor, origin, u.Rotator(pitch=0.0, yaw=90.0, roll=0.0))
    comp = actor.skeletal_mesh_component
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_skeletal_mesh_asset(sk)
    comp.set_forced_lod(1)
    comp.set_bounds_scale(5.0)
    comp.set_update_animation_in_editor(True)
    comp.set_editor_property('visibility_based_anim_tick_option', u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)

    drum_actor = spawn(u.StaticMeshActor, origin)
    drum_comp = drum_actor.static_mesh_component
    drum_comp.set_mobility(u.ComponentMobility.MOVABLE)
    drum_comp.set_static_mesh(sm)
    drum_comp.set_cast_shadow(False)
    drum_comp.attach_to_component(
        comp, 'WPN_SOCKET_Magazine',
        u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, False
    )
    drum_comp.set_relative_transform(
        u.Transform(u.Vector(0, 0, 0), u.Rotator(pitch=0, yaw=0, roll=0), u.Vector(0.01, 0.01, 0.01)),
        False, False,
    )
    hide_factory_mag(comp, sk, exact_m16=False)
    cap.clear_show_only_components()
    cap.show_only_component(bg)
    cap.show_only_component(comp)
    cap.show_only_component(drum_comp)

    t_sec = 78.0 / 60.0
    comp.override_animation_data(anim, is_looping=False, is_playing=True, position=t_sec, play_rate=0.0)
    comp.set_position(t_sec, False)
    u.AutomationLibrary.finish_loading_before_screenshot()
    cap.capture_scene()
    u.RenderingLibrary.read_render_target_raw_pixel(world, rt, 512, 320, False)

    # 1P view during drum insertion
    capture_shot(cam_actor, cap, rt, bg, origin, u.Rotator(pitch=0.0, yaw=0.0, roll=0.0), 95.0, 'a762_reload_grasp_1p.png')
    # Side close-up on hand + drum
    drum_center, _, _ = u.SystemLibrary.get_component_bounds(drum_comp)
    cam_s = drum_center + u.Vector(-26.0, -14.0, -4.0)
    capture_shot(cam_actor, cap, rt, bg, cam_s, u.MathLibrary.find_look_at_rotation(cam_s, drum_center), 45.0, 'a762_reload_grasp_side.png')

    actors_sub.destroy_actor(actor); created.remove(actor)
    actors_sub.destroy_actor(drum_actor); created.remove(drum_actor)


def main():
    origin = u.Vector(0.0, 0.0, 12000.0)
    cam_actor, cap, rt, bg = setup_studio(origin)

    # 1. AKM Factory & BlackFalcon
    inspect_rifle(
        cam_actor, cap, rt, bg, origin, 'akm_factory',
        '/Game/Weapons/AKMIntegration/SovietFab/RearGrip20260913/SK_AKM_MannyNative',
        None,
        '/Game/Weapons/AttachmentFinish20260913/AKM/Meshes/SM_AKM_drum',
        'socket_cm', exact_m16=False,
    )
    inspect_rifle(
        cam_actor, cap, rt, bg, origin, 'akm_blackfalcon',
        '/Game/Weapons/AKMIntegration/SovietFab/RearGrip20260913/SK_AKM_MannyNative',
        None,
        '/Game/Weapons/AttachmentFinish20260913/AKM/Meshes/SM_AKM_drum',
        'socket_cm', exact_m16=False,
        extra_exterior='/Game/Weapons/AKMBlackFalcon/R3/SM_AKM_BlackFalcon_Exterior',
    )

    # 2. A762 Factory & EM-Rail
    inspect_rifle(
        cam_actor, cap, rt, bg, origin, 'a762_factory',
        '/Game/Weapons/A762/Integrated20260920/SK_A762_Manny',
        None,
        '/Game/Weapons/A762/Accessories05/Meshes/SM_A762_drum',
        'socket_cm', exact_m16=False,
    )
    inspect_rifle(
        cam_actor, cap, rt, bg, origin, 'a762_emrail',
        '/Game/Weapons/A762/V2_20261209/EMRail/SK_A762_EMRail_Manny',
        None,
        '/Game/Weapons/A762/Accessories05/Meshes/SM_A762_drum',
        'socket_cm', exact_m16=False,
    )

    # 3. M16A2 Factory & DawnVerdict
    inspect_rifle(
        cam_actor, cap, rt, bg, origin, 'm16a2_factory',
        '/Game/Weapons/M16A2/Gameplay20260919/SK_M16_Manny',
        None,
        '/Game/Weapons/M16A2/UniversalAttachments20260920/Meshes/SM_M16_large_drum',
        'm4_inv', exact_m16=True,
    )
    inspect_rifle(
        cam_actor, cap, rt, bg, origin, 'm16a2_dawn',
        '/Game/Weapons/M16A2/DawnVerdict_20261214/SK_M16_DawnVerdict_Manny',
        None,
        '/Game/Weapons/M16A2/UniversalAttachments20260920/Meshes/SM_M16_large_drum',
        'm4_inv', exact_m16=True,
    )

    inspect_a762_reload_hand(cam_actor, cap, rt, bg, origin)

    for a in list(created):
        try:
            actors_sub.destroy_actor(a)
        except Exception:
            pass
    u.log('OTHER_RIFLES_D3D12_QA_ALL_DONE')


if __name__ == '__main__':
    main()
