"""Headless UE 5.8 D3D12 visual QA for Game_R6c slowed Stage 1 drum whip-toss + Stage 2 rebalance
across M4A1, HK416, and QBZ-191. Commandlet only; modifies zero saved .uasset files."""
from pathlib import Path
import unreal as u

if '-run=pythonscript' not in u.SystemLibrary.get_command_line().lower():
    raise RuntimeError('Commandlet only')

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
OUT_DIR = ROOT / 'Work' / 'M4A1_MW19_Game_20261218' / 'DrumTossSlowdownQA'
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

def hide_factory_mag(skel_comp, skel_mesh, hide=True):
    for i, mat in enumerate(skel_mesh.materials):
        if 'Magazine' in str(mat.material_slot_name):
            for lod in range(4):
                try:
                    skel_comp.show_material_section(i, 0, not hide, lod)
                except Exception:
                    pass

def setup_studio(origin):
    for rot, power in [
        (u.Rotator(pitch=-32, yaw=45, roll=0), 3.6),
        (u.Rotator(pitch=-20, yaw=-135, roll=0), 2.4),
        (u.Rotator(pitch=24, yaw=110, roll=0), 1.3),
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
    sky.light_component.set_intensity(1.6)
    sky.light_component.recapture_sky()

    cam_actor = spawn(u.SceneCapture2D, origin)
    cap = cam_actor.capture_component2d
    cap.capture_every_frame = False
    cap.capture_on_movement = False
    cap.projection_type = u.CameraProjectionMode.PERSPECTIVE
    cap.fov_angle = 104.0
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
        ('auto_exposure_bias', 1.15),
        ('override_bloom_intensity', True),
        ('bloom_intensity', 0.0),
        ('override_motion_blur_amount', True),
        ('motion_blur_amount', 0.0),
    ]:
        pp.set_editor_property(k, v)
    cap.post_process_settings = pp

    rt = u.RenderingLibrary.create_render_target2d(
        world, 640, 360, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB, u.LinearColor(0.04, 0.048, 0.06, 1.0)
    )
    cap.texture_target = rt

    bg = spawn(u.StaticMeshActor, origin + u.Vector(280, 0, 0)).static_mesh_component
    bg.set_mobility(u.ComponentMobility.MOVABLE)
    bg.set_static_mesh(u.load_asset('/Engine/BasicShapes/Cube'))
    bg.set_world_scale3d(u.Vector(0.1, 14.0, 14.0))
    bg.set_cast_shadow(False)
    mi = bg.create_dynamic_material_instance(0, u.load_asset('/Engine/BasicShapes/BasicShapeMaterial'))
    if mi:
        mi.set_vector_parameter_value('Color', u.LinearColor(0.055, 0.068, 0.085, 1.0))
    cap.show_only_component(bg)
    return cam_actor, cap, rt, bg

def render_strip(cam_actor, cap, rt, bg, origin, tag, mesh_path, anim_path, drum_path, drum_mode, frames_spec):
    sk = u.load_asset(mesh_path)
    anim = u.load_asset(anim_path)
    sm_drum = u.load_asset(drum_path)
    if not sk or not anim or not sm_drum:
        raise RuntimeError(f'Missing asset for {tag}')

    out_sub = OUT_DIR / tag
    out_sub.mkdir(parents=True, exist_ok=True)

    for idx_j, (lbl, fi, hide_drum) in enumerate(frames_spec):
        actor = spawn(u.SkeletalMeshActor, origin, u.Rotator(pitch=0.0, yaw=90.0, roll=0.0))
        comp = actor.skeletal_mesh_component
        comp.set_mobility(u.ComponentMobility.MOVABLE)
        comp.set_skeletal_mesh_asset(sk)
        comp.set_forced_lod(1)
        comp.set_bounds_scale(5.0)
        comp.set_update_animation_in_editor(True)
        comp.set_editor_property('visibility_based_anim_tick_option', u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)

        ref_mag_cs = comp.get_socket_transform('WPN_SOCKET_Magazine', u.RelativeTransformSpace.RTS_COMPONENT)
        drum_actor = spawn(u.StaticMeshActor, origin)
        drum_comp = drum_actor.static_mesh_component
        drum_comp.set_mobility(u.ComponentMobility.MOVABLE)
        drum_comp.set_static_mesh(sm_drum)
        drum_comp.set_cast_shadow(False)
        drum_comp.attach_to_component(
            comp, 'WPN_SOCKET_Magazine',
            u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, False
        )
        if drum_mode == 'm4_inv':
            drum_comp.set_relative_transform(ref_mag_cs.inverse(), False, False)
        else:
            drum_comp.set_relative_transform(u.Transform(u.Vector(0, 0, 0), u.Rotator(pitch=0, yaw=0, roll=0), u.Vector(0.01, 0.01, 0.01)), False, False)
        drum_comp.set_visibility(not hide_drum)
        hide_factory_mag(comp, sk, True)

        cap.clear_show_only_components()
        cap.show_only_component(bg)
        cap.show_only_component(comp)
        if not hide_drum:
            cap.show_only_component(drum_comp)

        t_sec = float(fi) / 60.0
        comp.override_animation_data(anim, is_looping=True, is_playing=True, position=t_sec, play_rate=0.0)
        comp.set_position(t_sec, False)
        hide_factory_mag(comp, sk, True)
        u.AutomationLibrary.finish_loading_before_screenshot()

        cam_actor.set_actor_location(origin, False, True)
        cam_actor.set_actor_rotation(u.Rotator(pitch=0.0, yaw=0.0, roll=0.0), False)
        cap.fov_angle = 104.0
        bg.set_world_location(origin + u.Vector(280, 0, 0), False, False)
        bg.set_world_rotation(u.Rotator(pitch=0, yaw=0, roll=0), False, False)

        cap.capture_scene()
        u.RenderingLibrary.read_render_target_raw_pixel(world, rt, 320, 180, False)
        cap.capture_scene()
        u.RenderingLibrary.read_render_target_raw_pixel(world, rt, 320, 180, False)
        u.RenderingLibrary.export_render_target(world, rt, str(out_sub), f'{idx_j:02d}_{lbl}.png')

        actors_sub.destroy_actor(drum_actor); created.remove(drum_actor)
        actors_sub.destroy_actor(actor); created.remove(actor)

try:
    ORIGIN = u.Vector(0.0, 0.0, 400.0)
    cam_actor, cap, rt, bg = setup_studio(ORIGIN)
    u.SystemLibrary.execute_console_command(world, 'r.Streaming.FullyLoadUsedTextures 1')
    u.AutomationLibrary.finish_loading_before_screenshot()

    M4_MESH = '/Game/Weapons/M4HK416Replica/SK_M4_FoldingSights_HK416.SK_M4_FoldingSights_HK416'
    M4_DRUM = '/Game/Weapons/AttachmentFinish20260913/M4/Meshes/SM_M4_LargeDrum.SM_M4_LargeDrum'
    HK_MESH = '/Game/Weapons/HK416/Reworked20260930/SK_HK416_Manny.SK_HK416_Manny'
    HK_DRUM = '/Game/Weapons/HK416/CommonAttachments20260930/Meshes/SM_HK416_large_drum.SM_HK416_large_drum'
    QBZ_MESH = '/Game/Weapons/QBZ191/RearGrip20260913/SK_QBZ191_Manny.SK_QBZ191_Manny'
    QBZ_DRUM = '/Game/Weapons/QBZ191/Attachments20260913/SM_QBZ191_drum.SM_QBZ191_drum'

    # Row 1: M4A1 Tactical Slowed Stage 1 Whip-Toss + Rebalanced Stage 2 + Stage 3 Hoist (7 frames)
    render_strip(cam_actor, cap, rt, bg, ORIGIN, 'M4_Tac', M4_MESH,
                 '/Game/Weapons/M4A1_MW19_R8/M4A1/Animations/A_M4A1_MW19_reload_drum',
                 M4_DRUM, 'm4_inv', [
                     ('f12_cant_unlatch', 12, False),
                     ('f20_cant_peak', 20, False),
                     ('f28_pre_drop', 28, False),
                     ('f34_mid_whip', 34, False),
                     ('f39_whip_apex', 39, False),
                     ('f66_stage2_wait', 66, True),
                     ('f152_slap_lock', 152, False),
                 ])

    # Row 2: M4A1 Empty Slowed Stage 1 + Rebalanced Stage 2 + Bolt Slap (7 frames)
    render_strip(cam_actor, cap, rt, bg, ORIGIN, 'M4_Empty', M4_MESH,
                 '/Game/Weapons/M4A1_MW19_R8/M4A1/Animations/A_M4A1_MW19_reload_empty_drum',
                 M4_DRUM, 'm4_inv', [
                     ('f12_cant_unlatch', 12, False),
                     ('f19_cant_peak', 19, False),
                     ('f27_pre_drop', 27, False),
                     ('f33_mid_whip', 33, False),
                     ('f38_whip_apex', 38, False),
                     ('f70_stage2_wait', 70, True),
                     ('f211_bolt_slap', 211, False),
                 ])

    # Row 3: HK416 & QBZ-191 Slowed Stage 1 & Lock Cross-Check (7 frames)
    render_strip(cam_actor, cap, rt, bg, ORIGIN, 'HK416_Tac', HK_MESH,
                 '/Game/Weapons/M4A1_MW19_R8/HK416/Animations/A_HK416_MW19_reload_drum',
                 HK_DRUM, 'm4_inv', [
                     ('hk_f20_cant', 20, False),
                     ('hk_f28_drop', 28, False),
                     ('hk_f39_apex', 39, False),
                     ('hk_f66_wait', 66, True),
                 ])
    render_strip(cam_actor, cap, rt, bg, ORIGIN, 'QBZ191_Empty', QBZ_MESH,
                 '/Game/Weapons/M4A1_MW19_R8/QBZ191/Animations/A_QBZ191_MW19_reload_empty_drum',
                 QBZ_DRUM, 'socket_cm', [
                     ('qbz_f19_cant', 19, False),
                     ('qbz_f27_drop', 27, False),
                     ('qbz_f38_apex', 38, False),
                 ])
finally:
    for a in reversed(list(created)):
        try:
            actors_sub.destroy_actor(a)
        except Exception:
            pass
    u.log('DRUM_TOSS_SLOWDOWN_QA_DONE')
