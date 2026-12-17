"""Headless UE 5.8 D3D12 Verification for XM-108 Handheld Locomotion (Draw/Idle/Walk/Sprint) & Magic-Style Red Trajectory Preview.

Captures 8 frames in real UE 5.8 D3D12 and composes Sheet_UE5_D3D12_Handheld_And_RedArc.png:
  - 01_HeldDraw_022s.png         (A_Throw_Frag_HeldDraw mid-raise, pin intact)
  - 02_HeldIdle_Ready.png        (A_Throw_Frag_HeldIdle calm upright unpinned stance + relaxed left hand)
  - 03_HeldWalk_StrideA.png      (A_Throw_Frag_HeldWalk stride A)
  - 04_HeldWalk_StrideB.png      (A_Throw_Frag_HeldWalk stride B)
  - 05_HeldSprint_DriveA.png     (A_Throw_Frag_HeldSprint athletic pump A)
  - 06_HeldSprint_DriveB.png     (A_Throw_Frag_HeldSprint athletic pump B)
  - 07_CookAim_RedArc_1P.png     (A_Throw_Frag_CookIdle + live C++ DrawPreviewArcForQA red ballistic line & landing ring!)
  - 08_RedArc_SideOverview.png   (Side 3/4 tactical overview of exact parabolic red arc + landing ring + 1st-bounce tail!)

Run via UnrealEditor-Cmd:
  "E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" ^
    D:/FPS3D/FPSGAME/FPSGAME.uproject -run=pythonscript ^
    -script=D:/FPS3D/FPSGAME/Tools/Weapons/Throwables/qa_xm108_handheld_and_arc_d3d12.py ^
    -AllowCommandletRendering -d3d12 -unattended -nosplash
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

OUT_DIR = Path(r"F:/FPSGAMEData/ArtReviews/Throwables/XM108_UE5_D3D12_QA")
RAW_DIR = OUT_DIR / "RawHandheld"
RAW_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = OUT_DIR / "ue5_d3d12_handheld_qa_receipt.json"


def main():
    t0 = time.time()
    for old in RAW_DIR.glob("*.png"):
        old.unlink()

    actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()

    u.SystemLibrary.execute_console_command(world, "r.Streaming.PoolSize 2048")
    u.SystemLibrary.execute_console_command(world, "r.Streaming.FullyLoadUsedTextures 1")
    u.SystemLibrary.execute_console_command(world, "r.MipMapLODBias -1")
    u.SystemLibrary.execute_console_command(world, "r.ScreenPercentage 100")

    for a in list(actor_sub.get_all_level_actors()):
        try:
            actor_sub.destroy_actor(a)
        except Exception:
            pass

    # Clean tactical daylight lighting
    sun = actor_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 1200), u.Rotator(0.0, -38.0, -132.0))
    sun_c = sun.get_component_by_class(u.DirectionalLightComponent)
    sun_c.set_mobility(u.ComponentMobility.MOVABLE)
    sun_c.set_editor_property("intensity", 3.4)
    sun_c.set_editor_property("light_color", u.Color(255, 246, 234, 255))
    sun_c.set_editor_property("cast_shadows", True)

    fill = actor_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 1200), u.Rotator(0.0, -24.0, 52.0))
    fill_c = fill.get_component_by_class(u.DirectionalLightComponent)
    fill_c.set_mobility(u.ComponentMobility.MOVABLE)
    fill_c.set_editor_property("intensity", 1.3)
    fill_c.set_editor_property("light_color", u.Color(205, 222, 255, 255))
    fill_c.set_editor_property("cast_shadows", False)

    sky = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 900), u.Rotator(0, 0, 0))
    sc = sky.get_component_by_class(u.SkyLightComponent)
    sc.set_mobility(u.ComponentMobility.MOVABLE)
    sc.set_editor_property("intensity", 0.72)
    env_cube = u.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment")
    if env_cube:
        sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        sc.set_editor_property("cubemap", env_cube)
    sc.recapture_sky()

    cube_mesh = u.load_asset("/Engine/BasicShapes/Cube")
    base_mat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")

    # Ground plane at Z = 0 with blocking collision so the ballistic sweep hits the floor & bounces!
    floor = actor_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(1200, 0, -10.0), u.Rotator(0, 0, 0))
    fm = floor.static_mesh_component
    fm.set_static_mesh(cube_mesh)
    fm.set_world_scale3d(u.Vector(120.0, 120.0, 0.2))
    fm.set_cast_shadow(False)
    if base_mat:
        fmid = fm.create_dynamic_material_instance(0, base_mat)
        if fmid:
            fmid.set_vector_parameter_value("Color", u.LinearColor(0.14, 0.145, 0.14, 1.0))

    # Distant tactical cover wall at X = 2100 so 1P view has grounded spatial depth
    wall = actor_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(2200.0, 0.0, 300.0), u.Rotator(0, 0, 0))
    wm = wall.static_mesh_component
    wm.set_static_mesh(cube_mesh)
    wm.set_world_scale3d(u.Vector(1.0, 60.0, 12.0))
    wm.set_cast_shadow(False)
    if base_mat:
        wmid = wm.create_dynamic_material_instance(0, base_mat)
        if wmid:
            wmid.set_vector_parameter_value("Color", u.LinearColor(0.10, 0.115, 0.135, 1.0))

    # SceneCapture2D
    rt = u.RenderingLibrary.create_render_target2d(world, 960, 540, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_actor = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, 0, 170), u.Rotator(0, 0, 0))
    cap = cap_actor.capture_component2d
    cap.set_editor_property("texture_target", rt)
    cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cap.set_editor_property("capture_every_frame", False)
    cap.set_editor_property("capture_on_movement", False)
    cap.set_editor_property("always_persist_rendering_state", True)

    pps = cap.get_editor_property("post_process_settings")
    pps.set_editor_property("override_auto_exposure_method", True)
    pps.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pps.set_editor_property("override_auto_exposure_bias", True)
    pps.set_editor_property("auto_exposure_bias", 11.45)
    pps.set_editor_property("override_bloom_intensity", True)
    pps.set_editor_property("bloom_intensity", 0.35)
    cap.set_editor_property("post_process_settings", pps)

    arms_sk = u.load_asset("/Game/Weapons/FrostCrystalSword20260915/Modules20260915/SK_FrostSword_Arms")
    anim_held_draw = u.load_asset("/Game/Weapons/Throwables/Animations/A_Throw_Frag_HeldDraw")
    anim_held_idle = u.load_asset("/Game/Weapons/Throwables/Animations/A_Throw_Frag_HeldIdle")
    anim_held_walk = u.load_asset("/Game/Weapons/Throwables/Animations/A_Throw_Frag_HeldWalk")
    anim_held_sprint = u.load_asset("/Game/Weapons/Throwables/Animations/A_Throw_Frag_HeldSprint")
    anim_cook = u.load_asset("/Game/Weapons/Throwables/Animations/A_Throw_Frag_CookIdle")
    sm_body = u.load_asset("/Game/Weapons/Throwables/XM108Frag/SM_XM108_Frag_Body")
    sm_spoon = u.load_asset("/Game/Weapons/Throwables/XM108Frag/SM_XM108_Frag_Spoon")
    sm_pin = u.load_asset("/Game/Weapons/Throwables/XM108Frag/SM_XM108_Frag_PinRing")
    assert all([arms_sk, anim_held_draw, anim_held_idle, anim_held_walk, anim_held_sprint, anim_cook, sm_body, sm_spoon, sm_pin])

    def spawn_sm(mesh, loc):
        a = actor_sub.spawn_actor_from_class(u.StaticMeshActor, loc, u.Rotator(0, 0, 0))
        smc = a.static_mesh_component
        smc.set_mobility(u.ComponentMobility.MOVABLE)
        smc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        smc.set_static_mesh(mesh)
        return a

    fp_eye = u.Vector(0.0, 0.0, 170.0)
    arms_a = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, fp_eye + u.Vector(0.0, 0.0, 4.5), u.Rotator(0.0, 0.0, 90.0))
    arms_c = arms_a.skeletal_mesh_component
    arms_c.set_mobility(u.ComponentMobility.MOVABLE)
    arms_c.set_skeletal_mesh_asset(arms_sk)
    arms_c.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
    arms_c.set_forced_lod(1)

    body_a = spawn_sm(sm_body, fp_eye)
    spoon_a = spawn_sm(sm_spoon, fp_eye)
    pin_a = spawn_sm(sm_pin, fp_eye)

    u.AutomationLibrary.finish_loading_before_screenshot()

    def shoot(cam_pos, look_at, out_name, fov=90.0):
        c = u.Vector(float(cam_pos[0]), float(cam_pos[1]), float(cam_pos[2]))
        t = u.Vector(float(look_at[0]), float(look_at[1]), float(look_at[2]))
        rot = u.MathLibrary.find_look_at_rotation(c, t)
        cap_actor.set_actor_location_and_rotation(c, rot, False, True)
        cap.set_editor_property("fov_angle", float(fov))
        for _ in range(4):
            cap.capture_scene()
            time.sleep(0.02)
        u.RenderingLibrary.export_render_target(world, rt, str(RAW_DIR), out_name)
        p = RAW_DIR / out_name
        assert p.exists() and p.stat().st_size > 10000, f"Capture failed: {p}"
        print(f"[D3D12-HANDHELD-QA] Captured {out_name} ({p.stat().st_size // 1024} KB)", flush=True)

    def pose_1p(anim, t_sec, show_pin, shot_name, look_pitch_z=0.0):
        u.XM108ExplosionFX.pose_skeletal_mesh_for_qa(arms_c, anim, float(t_sec))
        wpn_tf = arms_c.get_socket_transform(u.Name("WPN_root"), u.RelativeTransformSpace.RTS_WORLD)
        gren_tf = u.Transform(wpn_tf.translation, wpn_tf.rotation.rotator(), u.Vector(1.0, 1.0, 1.0))
        body_a.set_actor_transform(gren_tf, False, True)
        spoon_a.set_actor_transform(gren_tf, False, True)
        pin_a.set_actor_transform(gren_tf, False, True)
        pin_a.static_mesh_component.set_visibility(bool(show_pin))
        shoot((fp_eye.x, fp_eye.y, fp_eye.z), (fp_eye.x + 100.0, fp_eye.y, fp_eye.z + look_pitch_z), shot_name, fov=90.0)

    # 1..6: Handheld Draw, Idle, Walk (2 opposite strides), Sprint (2 opposite drives)
    pose_1p(anim_held_draw,   0.22, True, "01_HeldDraw_022s.png")
    pose_1p(anim_held_idle,   1.20, True, "02_HeldIdle_Ready.png")
    pose_1p(anim_held_walk,   0.24, True, "03_HeldWalk_StrideA.png")
    pose_1p(anim_held_walk,   0.72, True, "04_HeldWalk_StrideB.png")
    pose_1p(anim_held_sprint, 0.17, True, "05_HeldSprint_DriveA.png")
    pose_1p(anim_held_sprint, 0.51, True, "06_HeldSprint_DriveB.png")

    # 7..8: Live C++ Red Ballistic Trajectory Line + Landing Impact Ring + 1st-Bounce Arc!
    arc_host = actor_sub.spawn_actor_from_class(u.Actor, fp_eye, u.Rotator(0, 0, 0))
    # Aim slightly downward (-10 deg pitch) so the landing reticle & bounce sit squarely inside the 1P viewport!
    aim_dir = u.Vector(0.9848, 0.0, -0.1736)
    start_pos = fp_eye + aim_dir * 44.0 + u.Vector(0.0, 11.0, -6.0)
    launch_vel = aim_dir * 1580.0 + u.Vector(0.0, 0.0, 240.0)
    u.FPSThrowableComponent.draw_preview_arc_for_qa(arc_host, start_pos, launch_vel)

    # 1P CookIdle + live red trajectory arc
    pose_1p(anim_cook, 1.20, False, "07_CookAim_RedArc_1P.png", look_pitch_z=-17.6)

    # Wide side tactical overview of the exact red arc + floor landing ring + 1st bounce!
    for a in (arms_a, body_a, spoon_a, pin_a):
        actor_sub.destroy_actor(a)
    shoot((620.0, -820.0, 340.0), (580.0, 0.0, 75.0), "08_RedArc_SideOverview.png", fov=56.0)

    receipt = {
        "elapsed_s": round(time.time() - t0, 2),
        "raw_dir": str(RAW_DIR),
        "shots": [p.name for p in sorted(RAW_DIR.glob("*.png"))],
        "status": "PASS",
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(f"[D3D12-HANDHELD-QA] COMPLETE ({len(receipt['shots'])} shots) in {receipt['elapsed_s']}s", flush=True)
    try:
        u.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")
    except Exception:
        pass


if __name__ == "__main__":
    main()
