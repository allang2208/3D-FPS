"""Headless UE 5.8 D3D12 visual QA renderer for:
  1. Re-paced Large Drum Reloads (`reload_drum` 3.667s, `reload_empty_drum` 4.717s) on M4A1, HK416, QBZ-191
     with real DrumV2_MW19 meshes attached and factory magazine hidden.
  2. Resonance Gen-2 (`angled_foregrip`) & ALL foregrips (`vertical`, `tactical_vertical`, `canted`, `prism`)
     sprint-exit (`super_sprint_out` -> `idle`) left-hand recovery on M4A1, HK416, QBZ-191 with real mounted
     underbarrel meshes and exact FGripPoseLayer (EGripApproachMode::MW19Sprint) arm-IK / finger poses!

Commandlet only: never touches any saved Content/ .uasset (uses transient AnimSequences + transient actors).
"""
from array import array
from pathlib import Path
import ast, json, math, os, struct, zipfile
import unreal as u

if '-run=pythonscript' not in u.SystemLibrary.get_command_line().lower():
    raise RuntimeError('Commandlet only')

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
WORK = ROOT / 'Work' / 'M4A1_MW19_Game_20261218'
OUT_DIR = WORK / 'DrumAndGripQA'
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

def mount_foregrip(wpn, family, skel_comp, vm_world):
    """Attach exact in-game foregrip StaticMesh to WPN_root with exact in-game relative transform."""
    if not family:
        return None, None
    ref_root_cs = skel_comp.get_socket_transform('WPN_root', u.RelativeTransformSpace.RTS_COMPONENT)
    sm_path = None
    rel_t = None

    if wpn == 'M4A1':
        if family == 'angled':
            sm_path = '/Game/Weapons/ResonanceGrip20260913/MeshyIntegration/M4/SM_ResonanceGrip'
            rel_t = ref_root_cs.inverse()
        else:
            sm_map = {
                'vertical': '/Game/Weapons/M4VerticalGripCompact75/SM_VerticalForegrip',
                'tactical_vertical': '/Game/Weapons/TacticalVerticalForegrip20260919/M4/SM_TacticalVerticalForegrip',
                'canted': '/Game/Weapons/M4CantedForegrip/SM_CantedForegrip',
                'prism': '/Game/Weapons/AttachmentFinish20260913/M4/Meshes/SM_PrismHandstop',
            }
            sm_path = sm_map[family]
            rear_cs = skel_comp.get_socket_transform('WPN_RearSight', u.RelativeTransformSpace.RTS_COMPONENT)
            front_cs = skel_comp.get_socket_transform('WPN_FrontSight', u.RelativeTransformSpace.RTS_COMPONENT)
            fwd = (front_cs.translation - rear_cs.translation).normal()
            up = rear_cs.rotation.get_axis_z()
            rot = u.MathLibrary.make_rot_from_xz(fwd, up)
            mount_cs = u.Transform(rear_cs.translation + fwd * 27.0 - up * 8.05, rot, u.Vector(1, 1, 1))
            rel_t = u.MathLibrary.make_relative_transform(mount_cs, ref_root_cs)
    elif wpn == 'HK416':
        if family == 'vertical':
            sm_path = '/Game/Weapons/HK416/Reworked20260930/Attachments/SM_HK416_vertical.SM_HK416_vertical'
        else:
            sm_path = f'/Game/Weapons/HK416/CommonAttachments20260930/Meshes/SM_HK416_{family}'
        rel_t = ref_root_cs.inverse()
    elif wpn == 'QBZ191':
        if family == 'angled':
            sm_path = '/Game/Weapons/ResonanceGrip20260913/MeshyIntegration/QBZ191/SM_ResonanceGrip'
            q = u.Quat(-0.0000000566, -0.0002106202, 0.9999999385, -0.0002803755)
            rel_t = u.Transform(u.Vector(0.0471732207, -0.1292048097, 0.0811893493), q.rotator(), u.Vector(0.01, 0.01, 0.01))
        else:
            sm_path = f'/Game/Weapons/QBZ191/Attachments20260913/SM_QBZ191_{family}'
            if family == 'tactical_vertical':
                sm_path = '/Game/Weapons/TacticalVerticalForegrip20260919/QBZ191/SM_TacticalVerticalForegrip'
            q = u.Quat(0.0, 0.0, 0.7071067966, 0.7071067657)
            rel_t = u.Transform(u.Vector(0.000688, 0.2949999869, 0.040546), q.rotator(), u.Vector(0.01, 0.01, 0.01))

    sm = u.load_asset(sm_path)
    if not sm:
        raise RuntimeError(f'Missing foregrip mesh: {sm_path}')
    ga = spawn(u.StaticMeshActor, vm_world)
    gc = ga.static_mesh_component
    gc.set_mobility(u.ComponentMobility.MOVABLE)
    gc.set_static_mesh(sm)
    gc.set_cast_shadow(False)
    gc.attach_to_component(
        skel_comp, 'WPN_root',
        u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, False
    )
    gc.set_relative_transform(rel_t, False, False)
    return ga, gc

def render_drum_strip(cam_actor, cap, rt, bg, origin, tag, mesh_path, anim_path, drum_path, drum_mode, frames_spec):
    """frames_spec: list of (label, frame_idx, hide_drum, view)"""
    sk = u.load_asset(mesh_path)
    anim = u.load_asset(anim_path)
    sm_drum = u.load_asset(drum_path)
    if not sk or not anim or not sm_drum:
        raise RuntimeError(f'Missing asset for {tag}')

    out_sub = OUT_DIR / tag
    out_sub.mkdir(parents=True, exist_ok=True)

    for idx_j, (lbl, fi, hide_drum, view) in enumerate(frames_spec):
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
        cap.capture_scene()
        u.RenderingLibrary.read_render_target_raw_pixel(world, rt, 320, 180, False)

        if view == 'fp':
            cam_actor.set_actor_location(origin, False, True)
            cam_actor.set_actor_rotation(u.Rotator(pitch=0.0, yaw=0.0, roll=0.0), False)
            cap.fov_angle = 104.0
            bg.set_world_location(origin + u.Vector(280, 0, 0), False, False)
            bg.set_world_rotation(u.Rotator(pitch=0, yaw=0, roll=0), False, False)
        else:
            hl_w = comp.get_socket_location('hand_l')
            wpn_w = comp.get_socket_location('WPN_root')
            mid_w = hl_w * 0.6 + wpn_w * 0.4
            cam_pos = mid_w + u.Vector(-26.0, -44.0, 16.0)
            look = u.MathLibrary.find_look_at_rotation(cam_pos, mid_w + u.Vector(4.0, 2.0, -1.0))
            cam_actor.set_actor_location(cam_pos, False, True)
            cam_actor.set_actor_rotation(look, False)
            cap.fov_angle = 52.0
            fwd = look.get_forward_vector()
            bg.set_world_location(mid_w + fwd * 140.0, False, False)
            bg.set_world_rotation(look, False, False)

        cap.capture_scene()
        u.RenderingLibrary.read_render_target_raw_pixel(world, rt, 320, 180, False)
        u.RenderingLibrary.export_render_target(world, rt, str(out_sub), f'{idx_j:02d}_{lbl}.png')

        actors_sub.destroy_actor(drum_actor); created.remove(drum_actor)
        actors_sub.destroy_actor(actor); created.remove(actor)

def render_grip_sequence(cam_actor, cap, rt, bg, origin, tag, wpn, mesh_path, grip_mesh_family, anim_path_or_seq, frames_spec):
    """Render super_sprint_out (or grip_ref) frames with mounted foregrip StaticMesh."""
    sk = u.load_asset(mesh_path)
    anim = u.load_asset(anim_path_or_seq) if isinstance(anim_path_or_seq, str) else anim_path_or_seq
    if not sk or not anim:
        raise RuntimeError(f'Missing asset for {tag}')

    out_sub = OUT_DIR / tag
    out_sub.mkdir(parents=True, exist_ok=True)

    for idx_j, (lbl, fi, view) in enumerate(frames_spec):
        actor = spawn(u.SkeletalMeshActor, origin, u.Rotator(pitch=0.0, yaw=90.0, roll=0.0))
        comp = actor.skeletal_mesh_component
        comp.set_mobility(u.ComponentMobility.MOVABLE)
        comp.set_skeletal_mesh_asset(sk)
        comp.set_forced_lod(1)
        comp.set_bounds_scale(5.0)
        comp.set_update_animation_in_editor(True)
        comp.set_editor_property('visibility_based_anim_tick_option', u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)

        ga, gc = mount_foregrip(wpn, grip_mesh_family, comp, origin)

        cap.clear_show_only_components()
        cap.show_only_component(bg)
        cap.show_only_component(comp)
        if gc:
            cap.show_only_component(gc)

        t_sec = float(fi) / 60.0
        comp.override_animation_data(anim, is_looping=True, is_playing=True, position=t_sec, play_rate=0.0)
        comp.set_position(t_sec, False)
        u.AutomationLibrary.finish_loading_before_screenshot()
        cap.capture_scene()
        u.RenderingLibrary.read_render_target_raw_pixel(world, rt, 320, 180, False)

        if view == 'fp':
            cam_actor.set_actor_location(origin, False, True)
            cam_actor.set_actor_rotation(u.Rotator(pitch=0.0, yaw=0.0, roll=0.0), False)
            cap.fov_angle = 104.0
            bg.set_world_location(origin + u.Vector(280, 0, 0), False, False)
            bg.set_world_rotation(u.Rotator(pitch=0, yaw=0, roll=0), False, False)
        else:
            # Close-up 3/4 left-foregrip inspection view centered on hand_l & foregrip
            hl_w = comp.get_socket_location('hand_l')
            wpn_w = comp.get_socket_location('WPN_root')
            mid_w = hl_w * 0.72 + wpn_w * 0.28
            cam_pos = mid_w + u.Vector(-22.0, -34.0, 12.0)
            look = u.MathLibrary.find_look_at_rotation(cam_pos, mid_w + u.Vector(2.0, 2.0, -1.5))
            cam_actor.set_actor_location(cam_pos, False, True)
            cam_actor.set_actor_rotation(look, False)
            cap.fov_angle = 48.0
            fwd = look.get_forward_vector()
            bg.set_world_location(mid_w + fwd * 140.0, False, False)
            bg.set_world_rotation(look, False, False)

        cap.capture_scene()
        u.RenderingLibrary.read_render_target_raw_pixel(world, rt, 320, 180, False)
        u.RenderingLibrary.export_render_target(world, rt, str(out_sub), f'{idx_j:02d}_{lbl}.png')

        if ga:
            actors_sub.destroy_actor(ga); created.remove(ga)
        actors_sub.destroy_actor(actor); created.remove(actor)

def build_transient_guided_anim(wpn, grip_fam, npz_path: Path, skel: u.Skeleton, mesh: u.SkeletalMesh, bone_names: list):
    """Load precomputed FGripPoseLayer-evaluated transient track (.npz) into an in-memory Transient AnimSequence
    duplicated from super_sprint_out so Skeleton, 60Hz FrameRate, and BC_M4Viewmodel are already configured!"""
    def read_npy(buf):
        major = buf[6]
        hlen = struct.unpack('<H', buf[8:10])[0] if major == 1 else struct.unpack('<I', buf[8:12])[0]
        off = 10 if major == 1 else 12
        hdr = ast.literal_eval(buf[off:off + hlen].decode('latin1').strip())
        arr = array('f')
        arr.frombytes(buf[off + hlen:])
        return arr, hdr['shape']
    z = {}
    with zipfile.ZipFile(npz_path, 'r') as zf:
        for nm in zf.namelist():
            if nm.endswith('.npy'):
                z[nm[:-4]] = read_npy(zf.read(nm))
    pos_flat, pos_shape = z['pos']
    rot_flat, _ = z['rot']
    scl_flat, _ = z['scl']
    num_keys, num_bones, _ = pos_shape

    bc_asset = u.load_asset('/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel')
    at = u.AssetToolsHelpers.get_asset_tools()
    fac = u.AnimSequenceFactory()
    fac.set_editor_property('target_skeleton', skel)
    seq = at.create_asset(f'TransientQA_{wpn}_{grip_fam}_super_out', '/Game/_TempQA_Discard', u.AnimSequence, fac)
    if bc_asset:
        seq.set_editor_property('bone_compression_settings', bc_asset)
    seq.set_editor_property('interpolation', u.AnimInterpolationType.LINEAR)
    seq.set_editor_property('enable_root_motion', False)
    seq.set_preview_skeletal_mesh(mesh)
    ctrl = seq.get_editor_property('controller')
    ctrl.open_bracket('Prime60', False)
    try:
        ctrl.set_frame_rate(u.FrameRate(60, 1), False)
        ctrl.set_number_of_frames(u.FrameNumber(2), False)
        ctrl.add_bone_curve(bone_names[0], False)
        ctrl.set_bone_track_keys(
            bone_names[0],
            [u.Vector(0, 0, 0)] * 3,
            [u.Quat(0, 0, 0, 1)] * 3,
            [u.Vector(1, 1, 1)] * 3,
            False,
        )
    finally:
        ctrl.close_bracket(False)

    ctrl.open_bracket('TransientQA', False)
    try:
        ctrl.set_frame_rate(u.FrameRate(60, 1), False)
        ctrl.set_number_of_frames(u.FrameNumber(num_keys - 1), False)
        s3 = num_bones * 3
        s4 = num_bones * 4
        for bi, bn in enumerate(bone_names):
            if bi > 0:
                ctrl.add_bone_curve(bn, False)
            ps, rs, ss = [], [], []
            for k in range(num_keys):
                b3 = k * s3 + bi * 3
                b4 = k * s4 + bi * 4
                ps.append(u.Vector(pos_flat[b3], pos_flat[b3 + 1], pos_flat[b3 + 2]))
                rs.append(u.Quat(rot_flat[b4], rot_flat[b4 + 1], rot_flat[b4 + 2], rot_flat[b4 + 3]))
                ss.append(u.Vector(scl_flat[b3], scl_flat[b3 + 1], scl_flat[b3 + 2]))
            ctrl.set_bone_track_keys(bn, ps, rs, ss, False)
    finally:
        ctrl.close_bracket(False)
    if hasattr(u, 'WeaponAnimationAuthoring') and hasattr(u.WeaponAnimationAuthoring, 'finalize_authored_animation'):
        u.WeaponAnimationAuthoring.finalize_authored_animation(seq)
    return seq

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

    # 1. Verify updated AnimSequence lengths directly from UE5 assets
    for wpn in ('M4A1', 'HK416', 'QBZ191'):
        for cn, exp in [('reload_drum', 3.6667), ('reload_empty_drum', 4.7167), ('super_sprint_in', 0.7667), ('super_sprint_out', 0.8000)]:
            p = f'/Game/Weapons/M4A1_MW19_R8/{wpn}/Animations/A_{wpn}_MW19_{cn}'
            seq = u.load_asset(p)
            ln = float(seq.get_play_length()) if seq else -1.0
            u.log(f'VERIFY_ANIM {wpn}/{cn}: len={ln:.4f}s (exp {exp:.4f}s) ok={abs(ln - exp) < 0.02}')

    # 2. Drum Reload Re-Paced Keyframes (Sheet 1)
    if os.environ.get('SKIP_DRUM', '0') != '1':
        render_drum_strip(cam_actor, cap, rt, bg, ORIGIN, 'Drum_M4_Tac', M4_MESH,
                          '/Game/Weapons/M4A1_MW19_R8/M4A1/Animations/A_M4A1_MW19_reload_drum',
                          M4_DRUM, 'm4_inv', [
                              ('f00_idle', 0, False, 'fp'),
                              ('f18_drop', 18, False, 'fp'),
                              ('f56_interval', 56, True, 'fp'),
                              ('f84_hoist', 84, False, 'fp'),
                              ('f118_slow_ins', 118, False, 'fp'),
                              ('f152_slap_lock', 152, False, 'fp'),
                              ('f178_catch', 178, False, 'fp'),
                          ])
        render_drum_strip(cam_actor, cap, rt, bg, ORIGIN, 'Drum_M4_Empty', M4_MESH,
                          '/Game/Weapons/M4A1_MW19_R8/M4A1/Animations/A_M4A1_MW19_reload_empty_drum',
                          M4_DRUM, 'm4_inv', [
                              ('f14_drop', 14, False, 'fp'),
                              ('f58_interval', 58, True, 'fp'),
                              ('f90_hoist', 90, False, 'fp'),
                              ('f135_slow_ins', 135, False, 'fp'),
                              ('f176_slap_lock', 176, False, 'fp'),
                              ('f211_bolt_slap', 211, False, 'fp'),
                              ('f235_catch', 235, False, 'fp'),
                          ])
        render_drum_strip(cam_actor, cap, rt, bg, ORIGIN, 'Drum_HK_QBZ', HK_MESH,
                          '/Game/Weapons/M4A1_MW19_R8/HK416/Animations/A_HK416_MW19_reload_drum',
                          HK_DRUM, 'm4_inv', [
                              ('hk_f118_ins', 118, False, 'fp'),
                              ('hk_f152_lock', 152, False, 'fp'),
                              ('hk_f152_3q', 152, False, '3q'),
                          ])
        render_drum_strip(cam_actor, cap, rt, bg, ORIGIN, 'Drum_QBZ', QBZ_MESH,
                          '/Game/Weapons/M4A1_MW19_R8/QBZ191/Animations/A_QBZ191_MW19_reload_empty_drum',
                          QBZ_DRUM, 'socket_cm', [
                              ('qbz_f135_ins', 135, False, 'fp'),
                              ('qbz_f176_lock', 176, False, 'fp'),
                              ('qbz_f211_bolt', 211, False, 'fp'),
                              ('qbz_f176_3q', 176, False, '3q'),
                          ])

    # 3. Resonance Gen-2 & All Foregrips Sprint-Exit -> Idle Recovery (Sheet 2)
    manifest = json.loads((WORK / 'tracks_manifest.json').read_text(encoding='utf8'))
    guided_dir = WORK / 'GuidedSprintPreview'

    for wpn, mesh_path in [('M4A1', M4_MESH), ('HK416', HK_MESH), ('QBZ191', QBZ_MESH)]:
        wm = manifest['weapons'][wpn]
        sk = u.load_asset(mesh_path)
        skel = u.load_asset(wm['skeleton'].split('.')[0])
        # Resonance Gen-2 (`angled`) full super_sprint_out sequence
        npz_ang = guided_dir / f'{wpn}_angled_super_out.npz'
        seq_ang = build_transient_guided_anim(wpn, 'angled', npz_ang, skel, sk, wm['bone_names'])
        render_grip_sequence(cam_actor, cap, rt, bg, ORIGIN, f'Grip_{wpn}_Resonance', wpn, mesh_path, 'angled', seq_ang, [
            ('f12_swing', 12, 'fp'),
            ('f24_guide', 24, 'fp'),
            ('f34_align', 34, 'fp'),
            ('f41_catch', 41, 'fp'),
            ('f48_idle_fp', 48, 'fp'),
            ('f48_idle_3q', 48, '3q'),
        ])

    # M4A1 all other foregrips: Vertical, Tactical Vertical, Canted, Prism (approach + locked 1P & 3/4!)
    wm_m4 = manifest['weapons']['M4A1']
    sk_m4 = u.load_asset(M4_MESH)
    skel_m4 = u.load_asset(wm_m4['skeleton'].split('.')[0])
    for gf, mesh_fam in [('vertical', 'vertical'), ('vertical', 'tactical_vertical'), ('canted', 'canted'), ('prism', 'prism')]:
        npz_g = guided_dir / f'M4A1_{gf}_super_out.npz'
        seq_g = build_transient_guided_anim('M4A1', f'{mesh_fam}', npz_g, skel_m4, sk_m4, wm_m4['bone_names'])
        render_grip_sequence(cam_actor, cap, rt, bg, ORIGIN, f'Grip_M4A1_{mesh_fam}', 'M4A1', M4_MESH, mesh_fam, seq_g, [
            ('f30_guide', 30, 'fp'),
            ('f41_catch', 41, 'fp'),
            ('f48_3q', 48, '3q'),
        ])
finally:
    for a in reversed(list(created)):
        try:
            actors_sub.destroy_actor(a)
        except Exception:
            pass
    u.log('DRUM_AND_GRIP_QA_DONE')
