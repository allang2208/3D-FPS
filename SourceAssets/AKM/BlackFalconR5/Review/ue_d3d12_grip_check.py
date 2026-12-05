"""Real-engine (UE 5.8 D3D12 offscreen) visual verification of Black Falcon R5
with all 5 lowered foregrips, bare handguard, tactical devices, and saved DA_BF_* left-arm profiles.

Uses transient in-memory 1-frame UAnimSequence clips populated from A_AKM_idle + the actual saved
DA_BF_* UWeaponGripProfile tracks (exact FWeaponGripClip::ApplyLocal math) played on a real
SkeletalMeshActor (SK_AKM_BlackFalcon_FactoryIrons), aligned to WPN_root = world origin, with
bright studio lighting and backdrop so matte-black metal and Manny gloves are clearly readable.
"""
import json
import math
import time
import traceback
from pathlib import Path
import unreal as u

OUT = Path(r"F:\FPSGAMEData\ArtReviews\AKMBlackFalcon\R5_PhotoMatch\R5_6_GripsAndHands")
OUT.mkdir(parents=True, exist_ok=True)

SHELL_PATH = "/Game/Weapons/AKMBlackFalcon/R3/SM_AKM_BlackFalcon_Exterior"
SK_PATH = "/Game/Weapons/AKMBlackFalcon/R2/SK_AKM_BlackFalcon_FactoryIrons"
IDLE_PATH = "/Game/Weapons/AKMIntegration/SourceMatched/A_AKM_idle"
ENV_PATH = "/Game/UI/GunsmithWorkbench/T_StudioEnvironment"
FLASHLIGHT_PATH = "/Game/Weapons/TacticalDevices20260913/DualFit20261008/M4/SM_flashlight_1"
LASER_PATH = "/Game/Weapons/TacticalDevices20260913/DualFit20261008/M4/SM_laser_2"

CASES = [
    ("base", None, 0.0, None),
    ("vertical", "/Game/Weapons/AKMBlackFalcon/R5/Grips/SM_AKM_BF_vertical", 0.0, "/Game/Weapons/AKMBlackFalcon/R5/GripProfiles/DA_BF_vertical"),
    ("tactical_vertical", "/Game/Weapons/AKMBlackFalcon/R5/Grips/SM_AKM_BF_tactical_vertical", 0.0, "/Game/Weapons/AKMBlackFalcon/R5/GripProfiles/DA_BF_vertical"),
    ("canted", "/Game/Weapons/AKMBlackFalcon/R5/Grips/SM_AKM_BF_canted", 0.0, "/Game/Weapons/AKMBlackFalcon/R5/GripProfiles/DA_BF_canted"),
    ("prism", "/Game/Weapons/AKMBlackFalcon/R5/Grips/SM_AKM_BF_prism", 0.0, "/Game/Weapons/AKMBlackFalcon/R5/GripProfiles/DA_BF_prism"),
    ("angled", "/Game/Weapons/ResonanceGrip20260913/MeshyIntegration/AKM/SM_ResonanceGrip", -2.14, "/Game/Weapons/AKMBlackFalcon/R5/GripProfiles/DA_BF_angled"),
]

report = {"ok": False, "shots": []}
try:
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    for a in list(actors.get_all_level_actors()):
        try:
            actors.destroy_actor(a)
        except Exception:
            pass

    # Bright studio lighting so dark anodized metal, matte rail teeth, and tactical gloves read clearly
    def add_dir_light(pitch, yaw, intensity, shadows=False):
        a = actors.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 300), u.Rotator(roll=0, pitch=pitch, yaw=yaw))
        c = a.get_component_by_class(u.DirectionalLightComponent)
        c.set_mobility(u.ComponentMobility.MOVABLE)
        c.set_editor_property("intensity", intensity)
        c.set_editor_property("cast_shadows", shadows)
        c.set_editor_property("light_source_angle", 15.0)

    add_dir_light(-40, 65, 3.6, True)
    add_dir_light(-20, -115, 2.8, False)
    add_dir_light(30, 150, 2.2, False)  # under-fill so lower rail & glove thumb crease read clearly
    add_dir_light(-10, 10, 1.5, False)

    sky = actors.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 200), u.Rotator(0, 0, 0))
    sc = sky.get_component_by_class(u.SkyLightComponent)
    sc.set_mobility(u.ComponentMobility.MOVABLE)
    sc.set_editor_property("intensity", 2.2)
    cube = u.load_asset(ENV_PATH)
    if cube:
        sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        sc.set_editor_property("cubemap", cube)
    sc.recapture_sky()

    # Clean neutral studio walls far from the weapon using thin cubes (unambiguous orientation)
    cube_mesh = u.load_asset("/Engine/BasicShapes/Cube")
    if cube_mesh:
        for loc, scl in (
            (u.Vector(160, 30, 0), u.Vector(0.1, 10.0, 10.0)),
            (u.Vector(-160, 30, 0), u.Vector(0.1, 10.0, 10.0)),
            (u.Vector(0, 220, 0), u.Vector(10.0, 0.1, 10.0)),
            (u.Vector(0, 30, -100), u.Vector(10.0, 10.0, 0.1)),
        ):
            bg = actors.spawn_actor_from_class(u.StaticMeshActor, loc, u.Rotator(0, 0, 0))
            bg.static_mesh_component.set_static_mesh(cube_mesh)
            bg.set_actor_scale3d(scl)
            bg.static_mesh_component.set_cast_shadow(False)

    def qnorm(q):
        n = math.sqrt(q.x * q.x + q.y * q.y + q.z * q.z + q.w * q.w) or 1.0
        return u.Quat(q.x / n, q.y / n, q.z / n, q.w / n)

    # Read A_AKM_idle at t=0 via AnimPoseExtensions
    sk = u.load_asset(SK_PATH)
    idle = u.load_asset(IDLE_PATH)
    AP = u.AnimPoseExtensions
    opts = u.AnimPoseEvaluationOptions()
    opts.optional_skeletal_mesh = sk
    opts.evaluation_type = u.AnimDataEvalType.RAW
    opts.incorporate_root_motion_into_pose = False
    base_pose = AP.get_anim_pose_at_time(idle, 0.0, opts)
    bone_names = [str(n) for n in AP.get_bone_names(base_pose)]
    base_local = {n: AP.get_bone_pose(base_pose, n, u.AnimPoseSpaces.LOCAL) for n in bone_names}
    wr_idle = AP.get_bone_pose(base_pose, "WPN_root", u.AnimPoseSpaces.WORLD)

    asset_tools = u.AssetToolsHelpers.get_asset_tools()
    anim_counter = [0]

    def build_transient_anim(profile_path):
        if not profile_path:
            return idle
        prof = u.load_asset(profile_path)
        if not prof:
            raise RuntimeError(f"Missing profile {profile_path}")
        clip = next(c for c in prof.get_editor_property("clips") if c.get_editor_property("base") == idle)
        deltas = {}
        for tr in clip.get_editor_property("tracks"):
            bn = str(tr.get_editor_property("bone"))
            vals = list(tr.get_editor_property("values"))
            deltas[bn] = (
                u.Vector(vals[0], vals[1], vals[2]),
                qnorm(u.Quat(vals[3], vals[4], vals[5], vals[6])),
                u.Vector(vals[7], vals[8], vals[9]),
            )
        anim_counter[0] += 1
        factory = u.AnimSequenceFactory()
        factory.set_editor_property("target_skeleton", sk.skeleton)
        factory.set_editor_property("preview_skeletal_mesh", sk)
        tmp = asset_tools.create_asset(f"A_BF_Tmp_{anim_counter[0]}", "/Game/Weapons/AKMBlackFalcon/R5/GripProfiles/_ReviewTmp", u.AnimSequence, factory)
        ctl = tmp.get_editor_property("controller")
        ctl.open_bracket("BF grip preview", False)
        try:
            ctl.set_frame_rate(u.FrameRate(30, 1), False)
            ctl.set_number_of_frames(u.FrameNumber(1), False)
            for bn in bone_names:
                t = base_local[bn]
                p = u.Vector(t.translation.x, t.translation.y, t.translation.z)
                q = qnorm(t.rotation)
                s = u.Vector(t.scale3d.x, t.scale3d.y, t.scale3d.z)
                if bn in deltas:
                    dt, dq, ds = deltas[bn]
                    p = p + dt
                    q = qnorm(dq * q)
                    s = s + ds
                ctl.add_bone_curve(bn, False)
                ctl.set_bone_track_keys(bn, [p, p], [q, q], [s, s], False)
        finally:
            ctl.close_bracket(False)
        u.WeaponAnimationAuthoring.finalize_authored_animation(tmp)
        return tmp

    # Align transform so A_AKM_idle's WPN_root sits at exact world origin (0,0,0)
    qinv = qnorm(u.Quat(-wr_idle.rotation.x, -wr_idle.rotation.y, -wr_idle.rotation.z, wr_idle.rotation.w))
    sk_loc = qinv.rotate_vector(wr_idle.translation) * -1.0
    sk_rot = qinv.rotator()
    sk_actor = None

    # Spawn Black Falcon shell, grip, and lower/right tactical devices in WPN_root art frame
    shell_actor = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    shell_actor.static_mesh_component.set_static_mesh(u.load_asset(SHELL_PATH))

    grip_actor = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))

    def mount_tactical(mesh_path, seat, pad, rot_quat):
        a = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
        a.static_mesh_component.set_static_mesh(u.load_asset(mesh_path))
        loc = seat - rot_quat.rotate_vector(pad)
        a.set_actor_location_and_rotation(loc, rot_quat.rotator(), False, True)
        return a

    q_low = u.Quat(0.0, math.sin(math.pi / 4), 0.0, math.cos(math.pi / 4))
    q_right = u.Quat(0.0, 1.0, 0.0, 0.0)
    mount_tactical(FLASHLIGHT_PATH, u.Vector(0.08, 43.0, 0.758), u.Vector(2.2937, 31.90261, 7.60058), q_low)
    mount_tactical(LASER_PATH, u.Vector(-3.092, 42.0, 4.10), u.Vector(2.2937, 31.97367, 7.99994), q_right)

    rt = u.RenderingLibrary.create_render_target2d(world, 1200, 800, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_actor = actors.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    cap = cap_actor.capture_component2d
    cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cap.set_editor_property("capture_every_frame", False)
    cap.set_editor_property("always_persist_rendering_state", True)
    cap.set_editor_property("texture_target", rt)
    pp = cap.get_editor_property("post_process_settings")
    for k, v in {
        "auto_exposure_method": u.AutoExposureMethod.AEM_MANUAL,
        "auto_exposure_apply_physical_camera_exposure": False,
        "auto_exposure_bias": 1.6,
        "bloom_intensity": 0.04,
        "vignette_intensity": 0.0,
    }.items():
        pp.set_editor_property("override_" + k, True)
        pp.set_editor_property(k, v)
    cap.set_editor_property("post_process_settings", pp)

    def shot(name, cam_pos, aim_pos, fov):
        cap.set_editor_property("fov_angle", fov)
        cap_actor.set_actor_location_and_rotation(cam_pos, u.MathLibrary.find_look_at_rotation(cam_pos, aim_pos), False, True)
        u.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(8):
            cap.capture_scene()
            time.sleep(0.02)
        u.RenderingLibrary.export_render_target(world, rt, str(OUT), name)
        report["shots"].append(name)

    VIEWS = [
        ("right", u.Vector(-42, 33, -1.0), u.Vector(0.0, 33.0, -2.5), 36),
        ("left", u.Vector(42, 33, -1.0), u.Vector(0.0, 33.0, -2.5), 36),
        ("fpv", u.Vector(11, -12, 11), u.Vector(0.0, 32.0, -1.5), 42),
    ]

    warmed = False
    keep_anims = []
    for cid, grip_path, grip_dz, prof_path in CASES:
        anim = build_transient_anim(prof_path)
        keep_anims.append(anim)
        if sk_actor:
            actors.destroy_actor(sk_actor)
        sk_actor = actors.spawn_actor_from_class(u.SkeletalMeshActor, sk_loc, sk_rot)
        skc = sk_actor.skeletal_mesh_component
        skc.set_skinned_asset_and_update(sk)
        skc.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
        skc.override_animation_data(anim, is_looping=True, is_playing=True, position=0.0, play_rate=0.0)
        skc.set_position(0.0, False)
        u.AutomationLibrary.finish_loading_before_screenshot()
        if grip_path:
            grip_actor.set_actor_hidden_in_game(False)
            grip_actor.static_mesh_component.set_visibility(True)
            grip_actor.static_mesh_component.set_static_mesh(u.load_asset(grip_path))
            grip_actor.set_actor_location(u.Vector(0.0, 0.0, grip_dz), False, True)
        else:
            grip_actor.set_actor_hidden_in_game(True)
            grip_actor.static_mesh_component.set_visibility(False)

        # Flush shader/material streaming and bone pose before recording shots
        u.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(4):
            cap.capture_scene()
            time.sleep(0.02)
        wp = skc.get_socket_location("WPN_root")
        hl = skc.get_socket_location("hand_l")
        report.setdefault("poses", {})[cid] = {
            "wpn_root_world": [round(wp.x, 3), round(wp.y, 3), round(wp.z, 3)],
            "hand_l_world": [round(hl.x, 3), round(hl.y, 3), round(hl.z, 3)],
        }

        if not warmed:
            shot("warmup.png", VIEWS[0][1], VIEWS[0][2], VIEWS[0][3])
            warmed = True
        for vname, cpos, aim, fov in VIEWS:
            shot(f"ue5_{cid}_{vname}.png", cpos, aim, fov)

    report["ok"] = True
except Exception:
    report["fatal"] = traceback.format_exc()
    print(report["fatal"], flush=True)
finally:
    (OUT / "report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    u.log("BF_GRIP_D3D12_CHECK=" + json.dumps({"ok": report["ok"], "shots": len(report["shots"])}))
    u.SystemLibrary.quit_editor()
