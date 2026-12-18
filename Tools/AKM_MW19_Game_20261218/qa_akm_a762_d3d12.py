"""Headless UE 5.8 D3D12 visual QA for AKM & A762 MW19 R1 integration:
1. Sheet 1 (RearGrip_RightHand): Right-3/4 macro & Left-3/4 macro close-ups of right hand on rear grip + trigger
   across AKM (Factory, Stable, Balanced, Phantom, BlackFalcon) and A762 (Factory, Stable, Balanced, Phantom, Amethyst, EMRail).
   Also dumps exact WPN_root-local cm coordinates of hand_r / index_03_r / middle_02_r / ring_02_r / pinky_02_r / thumb_03_r.
2. Sheet 2 (Actions_Grips_Drum): 1P captures of idle, aim_idle (ADS), inspect, reload, reload_empty,
   reload_drum, reload_empty_drum (with SM_AKM_drum / SM_A762_drum), plus all 4 foregrip refs (angled, vertical, canted, prism)
   on both AKM and A762.
Commandlet only; modifies zero saved .uasset files.
"""
import json, math
from pathlib import Path
import unreal as u

if '-run=pythonscript' not in u.SystemLibrary.get_command_line().lower():
    raise RuntimeError('Commandlet only')

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
OUT_DIR = ROOT / 'Work' / 'AKM_MW19_Game_20261218' / 'QA_D3D12'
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

def hide_material_matching(skel_comp, skel_mesh, substrings, hide=True):
    for i, mat in enumerate(skel_mesh.materials):
        nm = str(mat.material_slot_name)
        if any(s in nm for s in substrings):
            for lod in range(4):
                try:
                    skel_comp.show_material_section(i, 0, not hide, lod)
                except Exception:
                    pass

def setup_studio(origin):
    for rot, power in [
        (u.Rotator(pitch=-32, yaw=45, roll=0), 3.6),
        (u.Rotator(pitch=-20, yaw=-135, roll=0), 2.8),
        (u.Rotator(pitch=24, yaw=110, roll=0), 1.6),
        (u.Rotator(pitch=-10, yaw=-45, roll=0), 2.0),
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
    sky.light_component.set_intensity(1.8)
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
        ('auto_exposure_bias', 1.25),
        ('override_bloom_intensity', True),
        ('bloom_intensity', 0.0),
        ('override_motion_blur_amount', True),
        ('motion_blur_amount', 0.0),
    ]:
        pp.set_editor_property(k, v)
    cap.post_process_settings = pp

    rt = u.RenderingLibrary.create_render_target2d(
        world, 640, 360, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB, u.LinearColor(0.06, 0.075, 0.095, 1.0)
    )
    cap.texture_target = rt

    bg = spawn(u.StaticMeshActor, origin + u.Vector(280, 0, 0)).static_mesh_component
    bg.set_mobility(u.ComponentMobility.MOVABLE)
    bg.set_static_mesh(u.load_asset('/Engine/BasicShapes/Cube'))
    bg.set_world_scale3d(u.Vector(0.1, 14.0, 14.0))
    bg.set_cast_shadow(False)
    mi = bg.create_dynamic_material_instance(0, u.load_asset('/Engine/BasicShapes/BasicShapeMaterial'))
    if mi:
        mi.set_vector_parameter_value('Color', u.LinearColor(0.08, 0.095, 0.115, 1.0))
    return cam_actor, cap, rt, bg

def look_at_rot(eye: u.Vector, target: u.Vector) -> u.Rotator:
    return u.MathLibrary.find_look_at_rotation(eye, target)

def attach_fitted_sm(comp, mesh_path, socket_name='WPN_root', scale=0.01, rel_xf=None):
    sm = u.load_asset(mesh_path)
    if not sm:
        raise RuntimeError(f'Missing StaticMesh: {mesh_path}')
    a = spawn(u.StaticMeshActor, comp.get_world_location())
    sc = a.static_mesh_component
    sc.set_mobility(u.ComponentMobility.MOVABLE)
    sc.set_static_mesh(sm)
    sc.set_cast_shadow(False)
    sc.attach_to_component(
        comp, socket_name,
        u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, False
    )
    if rel_xf is None:
        rel_xf = u.Transform(u.Vector(0, 0, 0), u.Rotator(0, 0, 0), u.Vector(scale, scale, scale))
    sc.set_relative_transform(rel_xf, False, False)
    return a, sc

def ref_bone_inverse_xf(mesh_path, bone_name):
    """Exact replica of M4DrumVisual.cpp:306-323: Identity.GetRelativeTransform(RefBoneChain)."""
    sk = u.load_asset(mesh_path)
    tmp = spawn(u.SkeletalMeshActor, u.Vector(0, 0, -5000))
    tc = tmp.skeletal_mesh_component
    tc.set_skeletal_mesh_asset(sk)
    g_xf = tc.get_socket_transform(bone_name, u.RelativeTransformSpace.RTS_COMPONENT)
    actors_sub.destroy_actor(tmp); created.remove(tmp)
    return u.MathLibrary.make_relative_transform(u.Transform(), g_xf)

def capture_shot(cam_actor, cap, rt, bg, eye, rot, fov, show_comps, out_dir, fname):
    cap.clear_show_only_components()
    cap.show_only_component(bg)
    for c in show_comps:
        cap.show_only_component(c)
    cam_actor.set_actor_location(eye, False, True)
    cam_actor.set_actor_rotation(rot, False)
    cap.fov_angle = fov
    fwd = u.MathLibrary.get_forward_vector(rot)
    bg.set_world_location(eye + fwd * 220.0, False, False)
    bg.set_world_rotation(rot, False, False)
    cap.capture_scene()
    u.RenderingLibrary.read_render_target_raw_pixel(world, rt, 320, 180, False)
    cap.capture_scene()
    u.RenderingLibrary.read_render_target_raw_pixel(world, rt, 320, 180, False)
    u.RenderingLibrary.export_render_target(world, rt, str(out_dir), fname)

def spawn_posed_rig(origin, mesh_path, anim_path, frame_idx):
    sk = u.load_asset(mesh_path)
    anim = u.load_asset(anim_path)
    if not sk or not anim:
        raise RuntimeError(f'Missing mesh/anim: {mesh_path} / {anim_path}')
    actor = spawn(u.SkeletalMeshActor, origin, u.Rotator(pitch=0.0, yaw=90.0, roll=0.0))
    comp = actor.skeletal_mesh_component
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_skeletal_mesh_asset(sk)
    comp.set_forced_lod(1)
    comp.set_bounds_scale(5.0)
    comp.set_update_animation_in_editor(True)
    comp.set_editor_property('visibility_based_anim_tick_option', u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    t_sec = float(frame_idx) / 60.0
    comp.override_animation_data(anim, is_looping=True, is_playing=True, position=t_sec, play_rate=0.0)
    comp.set_position(t_sec, False)
    u.AutomationLibrary.finish_loading_before_screenshot()
    return actor, comp, sk

def wpn_local_cm(comp, bone_name):
    w_xf = comp.get_socket_transform('WPN_root', u.RelativeTransformSpace.RTS_WORLD)
    b_xf = comp.get_socket_transform(bone_name, u.RelativeTransformSpace.RTS_WORLD)
    # w_xf has scale ~100, so inverse_transform_location returns WPN_root-local meters -> *100 gives cm!
    loc_m = w_xf.inverse_transform_location(b_xf.translation)
    return [round(loc_m.x * 100.0, 2), round(loc_m.y * 100.0, 2), round(loc_m.z * 100.0, 2)]

def render_reargrip_panel(cam_actor, cap, rt, bg, origin, tag, mesh_path, anim_path, rear_grip_sm, metrics_out):
    out_sub = OUT_DIR / 'RearGrip'
    out_sub.mkdir(parents=True, exist_ok=True)
    actor, comp, sk = spawn_posed_rig(origin, mesh_path, anim_path, 0)
    extra_actors = []
    show_comps = [comp]
    if rear_grip_sm:
        hide_material_matching(comp, sk, ['Grip_Default', 'FactoryRearGrip'], True)
        ga, gc = attach_fitted_sm(comp, rear_grip_sm, 'WPN_root', 0.01)
        extra_actors.append(ga)
        show_comps.append(gc)
        u.AutomationLibrary.finish_loading_before_screenshot()

    # Measure exact right-hand bones in WPN_root local cm
    w_xf = comp.get_socket_transform('WPN_root', u.RelativeTransformSpace.RTS_WORLD)
    w_rot = w_xf.rotation
    # WPN_root axes: +X = weapon LEFT, +Y = barrel FWD, +Z = receiver UP
    ax_left = w_rot.get_axis_x()
    ax_fwd = w_rot.get_axis_y()
    ax_up = w_rot.get_axis_z()
    wpn_orig = w_xf.translation

    # Grip target center: ~3.8 cm back, ~3.4 cm down from WPN_root
    grip_ctr = wpn_orig + ax_fwd * (-3.8) + ax_up * (-3.4)

    m = {}
    for bn in ['hand_r', 'index_01_r', 'index_02_r', 'index_03_r', 'middle_01_r', 'middle_02_r', 'middle_03_r',
               'ring_02_r', 'ring_03_r', 'pinky_02_r', 'pinky_03_r', 'thumb_02_r', 'thumb_03_r']:
        m[bn] = wpn_local_cm(comp, bn)
    metrics_out[tag] = m

    # Left-side 3/4 macro (+X): curled fingers, thumb wrap, trigger blade & trigger guard clearance
    eye_l = grip_ctr + ax_left * 22.0 + ax_fwd * 7.5 + ax_up * 2.0
    tgt_l = grip_ctr + ax_fwd * 1.4 + ax_up * 0.4
    capture_shot(cam_actor, cap, rt, bg, eye_l, look_at_rot(eye_l, tgt_l), 44.0, show_comps, out_sub, f'{tag}_L3Q.png')

    # Right-side 3/4 macro (-X): palm seat on backstrap, index finger entering trigger guard, front-edge clearance
    eye_r = grip_ctr - ax_left * 22.0 + ax_fwd * 7.5 + ax_up * 2.5
    tgt_r = grip_ctr + ax_fwd * 1.2 + ax_up * 0.4
    capture_shot(cam_actor, cap, rt, bg, eye_r, look_at_rot(eye_r, tgt_r), 44.0, show_comps, out_sub, f'{tag}_R3Q.png')

    for a in extra_actors:
        actors_sub.destroy_actor(a); created.remove(a)
    actors_sub.destroy_actor(actor); created.remove(actor)

def render_workbench_mag_panel(cam_actor, cap, rt, bg, origin, tag, mesh_path, anim_path, attach_sm=None, attach_xf=None, hide_mag=False):
    """Gunsmith-workbench style side profile (arms hidden) to inspect 0.00 mm magwell seat."""
    out_sub = OUT_DIR / 'MagAudit'
    out_sub.mkdir(parents=True, exist_ok=True)
    actor, comp, sk = spawn_posed_rig(origin, mesh_path, anim_path, 0)
    # Hide Manny arms/hands just like Gunsmith Workbench preview (never hide weapon receiver slots like M_A762_Body!)
    hide_material_matching(comp, sk, ['Manny', 'Arms', 'Arm', 'Hand', 'MI_Manny', 'SKM_Manny', 'Skin', 'Glove'], True)
    if hide_mag:
        hide_material_matching(comp, sk, ['Magazine'], True)
    extra_actors = []
    show_comps = [comp]
    if attach_sm:
        ga, gc = attach_fitted_sm(comp, attach_sm, 'WPN_SOCKET_Magazine', 0.01, rel_xf=attach_xf)
        extra_actors.append(ga)
        show_comps.append(gc)
        u.AutomationLibrary.finish_loading_before_screenshot()

    w_xf = comp.get_socket_transform('WPN_root', u.RelativeTransformSpace.RTS_WORLD)
    w_rot = w_xf.rotation
    ax_left = w_rot.get_axis_x()
    ax_fwd = w_rot.get_axis_y()
    ax_up = w_rot.get_axis_z()
    wpn_orig = w_xf.translation
    # Side profile from weapon LEFT (+X) looking directly at receiver + magwell + trigger guard
    tgt = wpn_orig + ax_fwd * 12.0 + ax_up * (-3.5)
    eye = tgt + ax_left * 56.0 + ax_up * 1.5
    capture_shot(cam_actor, cap, rt, bg, eye, look_at_rot(eye, tgt), 44.0, show_comps, out_sub, f'{tag}.png')

    for a in extra_actors:
        actors_sub.destroy_actor(a); created.remove(a)
    actors_sub.destroy_actor(actor); created.remove(actor)

def render_action_panel(cam_actor, cap, rt, bg, origin, sub_name, tag, mesh_path, anim_path, frame_idx,
                        attach_sm=None, attach_socket='WPN_root', hide_mag=False, ads_mode=None,
                        attach_xf=None, knockout_sm=None, knockout_xf=None):
    out_sub = OUT_DIR / sub_name
    out_sub.mkdir(parents=True, exist_ok=True)
    actor, comp, sk = spawn_posed_rig(origin, mesh_path, anim_path, frame_idx)
    extra_actors = []
    show_comps = [comp]
    if hide_mag:
        hide_material_matching(comp, sk, ['Magazine'], True)
    if attach_sm:
        ga, gc = attach_fitted_sm(comp, attach_sm, attach_socket, 0.01, rel_xf=attach_xf)
        extra_actors.append(ga)
        show_comps.append(gc)
    if knockout_sm and knockout_xf is not None:
        ka, kc = attach_fitted_sm(comp, knockout_sm, 'hand_l', 0.01, rel_xf=knockout_xf)
        extra_actors.append(ka)
        show_comps.append(kc)
    if attach_sm or knockout_sm:
        u.AutomationLibrary.finish_loading_before_screenshot()

    if ads_mode == 'akm':
        # Replicate FPSGAMECharacterViewmodel::UpdateADSPose for AKM iron sights (EyeDistance=18cm)
        w_xf = comp.get_socket_transform('WPN_root', u.RelativeTransformSpace.RTS_WORLD)
        rear_w = w_xf.transform_location(u.Vector(0.0007595263, 0.1704100072, 0.1019900516))
        front_w = w_xf.transform_location(u.Vector(0.0008, 0.5575537682, 0.0968115032))
        sight_dir = (front_w - rear_w)
        sight_dir.normalize()
        eye = rear_w - sight_dir * 18.0
        rot = look_at_rot(eye, front_w)
        capture_shot(cam_actor, cap, rt, bg, eye, rot, 75.0, show_comps, out_sub, f'{tag}.png')
    elif ads_mode == 'a762':
        rear_w = comp.get_socket_transform('WPN_RearSight', u.RelativeTransformSpace.RTS_WORLD).translation
        front_w = comp.get_socket_transform('WPN_FrontSight', u.RelativeTransformSpace.RTS_WORLD).translation
        sight_dir = (front_w - rear_w)
        sight_dir.normalize()
        eye = rear_w - sight_dir * 18.0
        rot = look_at_rot(eye, front_w)
        capture_shot(cam_actor, cap, rt, bg, eye, rot, 75.0, show_comps, out_sub, f'{tag}.png')
    else:
        capture_shot(cam_actor, cap, rt, bg, origin, u.Rotator(0.0, 0.0, 0.0), 104.0, show_comps, out_sub, f'{tag}.png')

    for a in extra_actors:
        actors_sub.destroy_actor(a); created.remove(a)
    actors_sub.destroy_actor(actor); created.remove(actor)

try:
    ORIGIN = u.Vector(0.0, 0.0, 400.0)
    cam_actor, cap, rt, bg = setup_studio(ORIGIN)
    u.SystemLibrary.execute_console_command(world, 'r.Streaming.FullyLoadUsedTextures 1')
    u.AutomationLibrary.finish_loading_before_screenshot()

    AKM_MESH = '/Game/Weapons/AKMIntegration/SovietFab/RearGrip20260913/SK_AKM_MannyNative.SK_AKM_MannyNative'
    AKM_BF_MESH = '/Game/Weapons/AKMBlackFalcon/R2/SK_AKM_BlackFalcon_FactoryIrons.SK_AKM_BlackFalcon_FactoryIrons'
    A762_MESH = '/Game/Weapons/A762/Integrated20260920/SK_A762_Manny.SK_A762_Manny'
    A762_AM_MESH = '/Game/Weapons/A762/V2_20261209/Amethyst/SK_A762_Amethyst_Manny.SK_A762_Amethyst_Manny'
    A762_EM_MESH = '/Game/Weapons/A762/V2_20261209/EMRail/SK_A762_EMRail_Manny.SK_A762_EMRail_Manny'

    AKM_IDLE = '/Game/Weapons/AKM_MW19_R1/AKM/Animations/A_AKM_MW19_idle'
    A762_IDLE = '/Game/Weapons/AKM_MW19_R1/A762/Animations/A_A762_MW19_idle'

    metrics = {}

    # 1. Rear-grip & Right-hand close-ups (AKM + A762 factory, 3 aftermarket rear grips, legendary bodies)
    rear_cases = [
        ('AKM_Factory', AKM_MESH, AKM_IDLE, None),
        ('AKM_Stable', AKM_MESH, AKM_IDLE, '/Game/Weapons/StableRearGripV2_20261214/AKM/SM_AKM_StableAntiSlipRearGrip'),
        ('AKM_Balanced', AKM_MESH, AKM_IDLE, '/Game/Weapons/RearGripFinish20260913/AKM/balanced/SM_BalancedRearGrip'),
        ('AKM_Phantom', AKM_MESH, AKM_IDLE, '/Game/Weapons/RearGripFinish20260913/AKM/phantom/SM_PhantomRearGrip'),
        ('AKM_BlackFalcon', AKM_BF_MESH, AKM_IDLE, '/Game/Weapons/StableRearGripV2_20261214/AKM/SM_AKM_StableAntiSlipRearGrip'),
        ('A762_Factory', A762_MESH, A762_IDLE, None),
        ('A762_Stable', A762_MESH, A762_IDLE, '/Game/Weapons/A762/Accessories05/Meshes/SM_A762_stable_antislip_reargrip'),
        ('A762_Balanced', A762_MESH, A762_IDLE, '/Game/Weapons/A762/Accessories05/Meshes/SM_A762_balanced_reargrip'),
        ('A762_Phantom', A762_MESH, A762_IDLE, '/Game/Weapons/A762/Accessories05/Meshes/SM_A762_phantom_reargrip'),
        ('A762_Amethyst', A762_AM_MESH, A762_IDLE, None),
        ('A762_EMRail', A762_EM_MESH, A762_IDLE, None),
    ]
    for tag, mpath, apath, rgsm in rear_cases:
        render_reargrip_panel(cam_actor, cap, rt, bg, ORIGIN, tag, mpath, apath, rgsm, metrics)

    (OUT_DIR / 'rear_grip_metrics.json').write_text(json.dumps(metrics, indent=2), encoding='utf8')

    # 2. Actions + Drum + Foregrips (AKM & A762)
    AKM_DRUM = '/Game/Weapons/AttachmentFinish20260913/AKM/Meshes/SM_AKM_drum'
    A762_DRUM = '/Game/Weapons/A762/Accessories05/Meshes/SM_A762_drum'

    action_cases = [
        ('AKM_01_idle', AKM_MESH, '/Game/Weapons/AKM_MW19_R1/AKM/Animations/A_AKM_MW19_idle', 0, None, 'WPN_root', False, None),
        ('AKM_02_ads', AKM_MESH, '/Game/Weapons/AKM_MW19_R1/AKM/Animations/A_AKM_MW19_aim_idle', 0, None, 'WPN_root', False, 'akm'),
        ('AKM_03_inspect', AKM_MESH, '/Game/Weapons/AKM_MW19_R1/AKM/Animations/A_AKM_MW19_inspect', 82, None, 'WPN_root', False, None),
        ('AKM_04_reload', AKM_MESH, '/Game/Weapons/AKM_MW19_R1/AKM/Animations/A_AKM_MW19_reload', 76, None, 'WPN_root', False, None),
        ('AKM_05_empty_bolt', AKM_MESH, '/Game/Weapons/AKM_MW19_R1/AKM/Animations/A_AKM_MW19_reload_empty', 124, None, 'WPN_root', False, None),
        ('AKM_06_drum_tac', AKM_MESH, '/Game/Weapons/AKM_MW19_R1/AKM/Animations/A_AKM_MW19_reload_drum', 96, AKM_DRUM, 'WPN_SOCKET_Magazine', True, None),
        ('AKM_07_drum_empty', AKM_MESH, '/Game/Weapons/AKM_MW19_R1/AKM/Animations/A_AKM_MW19_reload_empty_drum', 94, AKM_DRUM, 'WPN_SOCKET_Magazine', True, None),

        ('A762_01_idle', A762_MESH, '/Game/Weapons/AKM_MW19_R1/A762/Animations/A_A762_MW19_idle', 0, None, 'WPN_root', False, None),
        ('A762_02_ads', A762_MESH, '/Game/Weapons/AKM_MW19_R1/A762/Animations/A_A762_MW19_aim_idle', 0, None, 'WPN_root', False, 'a762'),
        ('A762_03_inspect', A762_MESH, '/Game/Weapons/AKM_MW19_R1/A762/Animations/A_A762_MW19_inspect', 82, None, 'WPN_root', False, None),
        ('A762_04_reload', A762_MESH, '/Game/Weapons/AKM_MW19_R1/A762/Animations/A_A762_MW19_reload', 76, None, 'WPN_root', False, None),
        ('A762_05_empty_bolt', A762_MESH, '/Game/Weapons/AKM_MW19_R1/A762/Animations/A_A762_MW19_reload_empty', 124, None, 'WPN_root', False, None),
        ('A762_06_drum_tac', A762_MESH, '/Game/Weapons/AKM_MW19_R1/A762/Animations/A_A762_MW19_reload_drum', 96, A762_DRUM, 'WPN_SOCKET_Magazine', True, None),
        ('A762_07_drum_empty', A762_MESH, '/Game/Weapons/AKM_MW19_R1/A762/Animations/A_A762_MW19_reload_empty_drum', 94, A762_DRUM, 'WPN_SOCKET_Magazine', True, None),
    ]
    for tag, mpath, apath, fi, asm, asock, hmag, amode in action_cases:
        render_action_panel(cam_actor, cap, rt, bg, ORIGIN, 'Actions', tag, mpath, apath, fi, asm, asock, hmag, amode)

    grip_cases = [
        ('AKM_G1_angled', AKM_MESH, '/Game/Weapons/AKM_MW19_R1/AKM/Grips/A_AKM_MW19_grip_angled', '/Game/Weapons/ResonanceGrip20260913/MeshyIntegration/AKM/SM_ResonanceGrip'),
        ('AKM_G2_vertical', AKM_MESH, '/Game/Weapons/AKM_MW19_R1/AKM/Grips/A_AKM_MW19_grip_vertical', '/Game/Weapons/AttachmentFinish20260913/AKM/Meshes/SM_AKM_vertical'),
        ('AKM_G3_canted', AKM_MESH, '/Game/Weapons/AKM_MW19_R1/AKM/Grips/A_AKM_MW19_grip_canted', '/Game/Weapons/AttachmentFinish20260913/AKM/Meshes/SM_AKM_canted_CompactMount'),
        ('AKM_G4_prism', AKM_MESH, '/Game/Weapons/AKM_MW19_R1/AKM/Grips/A_AKM_MW19_grip_prism', '/Game/Weapons/AttachmentFinish20260913/AKM/Meshes/SM_AKM_prism'),
        ('A762_G1_angled', A762_MESH, '/Game/Weapons/AKM_MW19_R1/A762/Grips/A_A762_MW19_grip_angled', '/Game/Weapons/A762/Accessories05/Meshes/SM_A762_angled'),
        ('A762_G2_vertical', A762_MESH, '/Game/Weapons/AKM_MW19_R1/A762/Grips/A_A762_MW19_grip_vertical', '/Game/Weapons/A762/Accessories05/Meshes/SM_A762_vertical'),
        ('A762_G3_canted', A762_MESH, '/Game/Weapons/AKM_MW19_R1/A762/Grips/A_A762_MW19_grip_canted', '/Game/Weapons/A762/Accessories05/Meshes/SM_A762_canted'),
        ('A762_G4_prism', A762_MESH, '/Game/Weapons/AKM_MW19_R1/A762/Grips/A_A762_MW19_grip_prism', '/Game/Weapons/A762/Accessories05/Meshes/SM_A762_prism'),
    ]
    for tag, mpath, apath, gsm in grip_cases:
        render_action_panel(cam_actor, cap, rt, bg, ORIGIN, 'Foregrips', tag, mpath, apath, 0, gsm, 'WPN_root', False, None)

    # 3. Comprehensive Magazine Alignment + 1:1 Drum Reload Preview Parity Sheet!
    AKM_EXT = '/Game/Weapons/ExtMagContinuity20260919/SM_ExtMag_AKM40_Continuous'
    A762_EXT = '/Game/Weapons/A762/Accessories05/Meshes/SM_A762_ext_mag'
    akm_ext_xf = ref_bone_inverse_xf(AKM_MESH, 'WPN_SOCKET_Magazine')
    ko_json = json.loads((ROOT / 'Work' / 'AKM_MW19_Game_20261218' / 'knockout_drum_mount.json').read_text(encoding='utf8'))
    def make_ko_xf(k):
        d = ko_json[k]
        q = u.Quat(d['quat'][0], d['quat'][1], d['quat'][2], d['quat'][3])
        return u.Transform(u.Vector(d['pos'][0], d['pos'][1], d['pos'][2]), q.rotator(), u.Vector(d['scl'][0], d['scl'][1], d['scl'][2]))
    ko_akm_xf = make_ko_xf('AKM')
    ko_a762_xf = make_ko_xf('A762')

    # Row 1: Gunsmith Workbench side-profiles across ALL 6 magazines (Factory / ExtMag / Drum x AKM / A762)
    render_workbench_mag_panel(cam_actor, cap, rt, bg, ORIGIN, 'WB_AKM_Factory', AKM_MESH, AKM_IDLE)
    render_workbench_mag_panel(cam_actor, cap, rt, bg, ORIGIN, 'WB_AKM_ExtMag', AKM_MESH, AKM_IDLE, AKM_EXT, akm_ext_xf, True)
    render_workbench_mag_panel(cam_actor, cap, rt, bg, ORIGIN, 'WB_AKM_Drum', AKM_MESH, AKM_IDLE, AKM_DRUM, None, True)
    render_workbench_mag_panel(cam_actor, cap, rt, bg, ORIGIN, 'WB_A762_Factory', A762_MESH, A762_IDLE)
    render_workbench_mag_panel(cam_actor, cap, rt, bg, ORIGIN, 'WB_A762_ExtMag', A762_MESH, A762_IDLE, A762_EXT, None, True)
    render_workbench_mag_panel(cam_actor, cap, rt, bg, ORIGIN, 'WB_A762_Drum', A762_MESH, A762_IDLE, A762_DRUM, None, True)

    # Row 2 & 3: AKM & A762 1P Drum Reload keyframes matching AKM_DrumReload_Showcase.png (including KnockoutDrum at f40!)
    drum_parity = [
        ('AKM_D1_tac_f32',   AKM_MESH,  '/Game/Weapons/AKM_MW19_R1/AKM/Animations/A_AKM_MW19_reload_drum',        32, AKM_DRUM,  None, None),
        ('AKM_D2_tac_f84',   AKM_MESH,  '/Game/Weapons/AKM_MW19_R1/AKM/Animations/A_AKM_MW19_reload_drum',        84, AKM_DRUM,  None, None),
        ('AKM_D3_tac_f108',  AKM_MESH,  '/Game/Weapons/AKM_MW19_R1/AKM/Animations/A_AKM_MW19_reload_drum',       108, AKM_DRUM,  None, None),
        ('AKM_D4_emp_f40',   AKM_MESH,  '/Game/Weapons/AKM_MW19_R1/AKM/Animations/A_AKM_MW19_reload_empty_drum',  40, AKM_DRUM,  AKM_DRUM, ko_akm_xf),
        ('AKM_D5_emp_f88',   AKM_MESH,  '/Game/Weapons/AKM_MW19_R1/AKM/Animations/A_AKM_MW19_reload_empty_drum',  88, AKM_DRUM,  None, None),
        ('AKM_D6_emp_f176',  AKM_MESH,  '/Game/Weapons/AKM_MW19_R1/AKM/Animations/A_AKM_MW19_reload_empty_drum', 176, AKM_DRUM,  None, None),
        ('A762_D1_tac_f32',  A762_MESH, '/Game/Weapons/AKM_MW19_R1/A762/Animations/A_A762_MW19_reload_drum',      32, A762_DRUM, None, None),
        ('A762_D2_tac_f84',  A762_MESH, '/Game/Weapons/AKM_MW19_R1/A762/Animations/A_A762_MW19_reload_drum',      84, A762_DRUM, None, None),
        ('A762_D3_tac_f108', A762_MESH, '/Game/Weapons/AKM_MW19_R1/A762/Animations/A_A762_MW19_reload_drum',     108, A762_DRUM, None, None),
        ('A762_D4_emp_f40',  A762_MESH, '/Game/Weapons/AKM_MW19_R1/A762/Animations/A_A762_MW19_reload_empty_drum',40, A762_DRUM, A762_DRUM, ko_a762_xf),
        ('A762_D5_emp_f88',  A762_MESH, '/Game/Weapons/AKM_MW19_R1/A762/Animations/A_A762_MW19_reload_empty_drum',88, A762_DRUM, None, None),
        ('A762_D6_emp_f176', A762_MESH, '/Game/Weapons/AKM_MW19_R1/A762/Animations/A_A762_MW19_reload_empty_drum',176,A762_DRUM, None, None),
    ]
    for tag, mpath, apath, fi, dsm, kosm, koxf in drum_parity:
        render_action_panel(cam_actor, cap, rt, bg, ORIGIN, 'MagAudit', tag, mpath, apath, fi, dsm, 'WPN_SOCKET_Magazine', True, None, None, kosm, koxf)

    # Row 4: Factory & ExtMag reloads + Empty Bolt-Rack (AKM & A762)
    render_action_panel(cam_actor, cap, rt, bg, ORIGIN, 'MagAudit', 'AKM_M1_fac_rel_f76',  AKM_MESH,  '/Game/Weapons/AKM_MW19_R1/AKM/Animations/A_AKM_MW19_reload',        76)
    render_action_panel(cam_actor, cap, rt, bg, ORIGIN, 'MagAudit', 'AKM_M2_ext_rel_f76',  AKM_MESH,  '/Game/Weapons/AKM_MW19_R1/AKM/Animations/A_AKM_MW19_reload',        76, AKM_EXT,  'WPN_SOCKET_Magazine', True, None, akm_ext_xf)
    render_action_panel(cam_actor, cap, rt, bg, ORIGIN, 'MagAudit', 'AKM_M3_emp_bolt_f132',AKM_MESH,  '/Game/Weapons/AKM_MW19_R1/AKM/Animations/A_AKM_MW19_reload_empty', 132)
    render_action_panel(cam_actor, cap, rt, bg, ORIGIN, 'MagAudit', 'A762_M1_fac_rel_f76', A762_MESH, '/Game/Weapons/AKM_MW19_R1/A762/Animations/A_A762_MW19_reload',      76)
    render_action_panel(cam_actor, cap, rt, bg, ORIGIN, 'MagAudit', 'A762_M2_ext_rel_f76', A762_MESH, '/Game/Weapons/AKM_MW19_R1/A762/Animations/A_A762_MW19_reload',      76, A762_EXT, 'WPN_SOCKET_Magazine', True)
    render_action_panel(cam_actor, cap, rt, bg, ORIGIN, 'MagAudit', 'A762_M3_emp_bolt_f132',A762_MESH,'/Game/Weapons/AKM_MW19_R1/A762/Animations/A_A762_MW19_reload_empty',132)
finally:
    for a in reversed(list(created)):
        try:
            actors_sub.destroy_actor(a)
        except Exception:
            pass
    u.log('AKM_A762_D3D12_QA_DONE')
