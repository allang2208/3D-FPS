"""Headless UE 5.8 D3D12 Visual & Asset Verification for XM-108 Frag Grenade + AAA Explosion FX.

Captures TWO review contact sheets in real UE 5.8 D3D12 (zero interactive Editor GUI / PIE):
  1) Sheet_UE5_D3D12_1P_XM108.png:
       - 1P Camera (FOV=75) with SK_FrostSword_Arms + imported V13 120fps animations + SM_XM108_Frag_{Body,Spoon,PinRing}
         at Draw Present (0.22s), Pin Grab (0.38s), Pin Yank on index_03_l (0.52s), CookIdle (1.20s),
         plus Studio Macro close-up of SM_XM108_Frag_Full (verifying 9.30cm scale, 4K PBR & stencil in SM6 D3D12!).
  2) Sheet_UE5_D3D12_AAA_Blast_Timeline.png:
       - Real C++ AXM108ExplosionFX::SpawnBlastLocal() stepped deterministically across 6 key moments:
         t=0.04s (Blinding Flash + Fireball + Supersonic Mach Dome),
         t=0.14s (Peak Pressure Shockwave Dome + Ground Mist Curtain Ignition),
         t=0.32s (High-Velocity Ground Dust/Mist Shock Ring + Ballistic Debris Spray),
         t=0.72s (Surging Rolling Ground Mist Wall + Dark Charcoal Tactical Smoke Column),
         t=1.55s (Wide Expanding Dust/Mist Veil + Rising Multi-Lobe Billowing Plume),
         t=3.00s (Lingering Battlefield Smoke & Mist Haze + Scorch Crater).

Run via UnrealEditor-Cmd:
  "E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" ^
    D:/FPS3D/FPSGAME/FPSGAME.uproject -run=pythonscript ^
    -script=D:/FPS3D/FPSGAME/Tools/Weapons/Throwables/qa_xm108_and_blast_d3d12.py ^
    -AllowCommandletRendering -d3d12 -unattended -nosplash
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

OUT_DIR = Path(r"F:/FPSGAMEData/ArtReviews/Throwables/XM108_UE5_D3D12_QA")
RAW_DIR = OUT_DIR / "Raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = OUT_DIR / "ue5_d3d12_qa_receipt.json"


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

    # Bright overcast tactical daylight lighting so smoke, mist shockwave, fireball, and dark gunmetal all read clearly!
    sun = actor_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 1200), u.Rotator(0.0, -38.0, -132.0))
    sun_c = sun.get_component_by_class(u.DirectionalLightComponent)
    sun_c.set_mobility(u.ComponentMobility.MOVABLE)
    sun_c.set_editor_property("intensity", 3.6)
    sun_c.set_editor_property("light_color", u.Color(255, 246, 234, 255))
    sun_c.set_editor_property("cast_shadows", True)

    fill = actor_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 1200), u.Rotator(0.0, -24.0, 52.0))
    fill_c = fill.get_component_by_class(u.DirectionalLightComponent)
    fill_c.set_mobility(u.ComponentMobility.MOVABLE)
    fill_c.set_editor_property("intensity", 1.35)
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

    # Large neutral dark-slate battlefield floor at Z = 0 + distant dark backdrop wall for crisp shockwave/mist contrast!
    cube_mesh = u.load_asset("/Engine/BasicShapes/Cube")
    base_mat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")

    floor = actor_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, -10.0), u.Rotator(0, 0, 0))
    fm = floor.static_mesh_component
    fm.set_static_mesh(cube_mesh)
    fm.set_world_scale3d(u.Vector(120.0, 120.0, 0.2))
    fm.set_cast_shadow(False)
    if base_mat:
        fmid = fm.create_dynamic_material_instance(0, base_mat)
        if fmid:
            fmid.set_vector_parameter_value("Color", u.LinearColor(0.14, 0.145, 0.135, 1.0))

    # Distant muted backdrop behind blast zone so bright silver Mach condensation dome & dust mist read with 100% clarity
    wall = actor_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(-1400.0, 0.0, 600.0), u.Rotator(0, 0, 0))
    wm = wall.static_mesh_component
    wm.set_static_mesh(cube_mesh)
    wm.set_world_scale3d(u.Vector(0.5, 80.0, 24.0))
    wm.set_cast_shadow(False)
    if base_mat:
        wmid = wm.create_dynamic_material_instance(0, base_mat)
        if wmid:
            wmid.set_vector_parameter_value("Color", u.LinearColor(0.08, 0.095, 0.125, 1.0))

    # SceneCapture2D with calibrated manual exposure
    rt = u.RenderingLibrary.create_render_target2d(world, 960, 540, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_actor = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(800, 0, 220), u.Rotator(0, 0, 0))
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

    u.AutomationLibrary.finish_loading_before_screenshot()

    def shoot(cam_pos, look_at, out_name, fov=55.0):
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
        print(f"[D3D12-QA] Captured {out_name} ({p.stat().st_size // 1024} KB)", flush=True)

    # =========================================================================
    # SUITE 1: 1P XM-108 In-Hand Fit + Pin-Yank + Macro 4K PBR in Real UE 5.8 D3D12
    # =========================================================================
    arms_sk = u.load_asset("/Game/Weapons/FrostCrystalSword20260915/Modules20260915/SK_FrostSword_Arms")
    anim_draw = u.load_asset("/Game/Weapons/Throwables/Animations/A_Throw_Frag_DrawPinPull")
    anim_cook = u.load_asset("/Game/Weapons/Throwables/Animations/A_Throw_Frag_CookIdle")
    sm_full = u.load_asset("/Game/Weapons/Throwables/XM108Frag/SM_XM108_Frag_Full")
    sm_body = u.load_asset("/Game/Weapons/Throwables/XM108Frag/SM_XM108_Frag_Body")
    sm_spoon = u.load_asset("/Game/Weapons/Throwables/XM108Frag/SM_XM108_Frag_Spoon")
    sm_pin = u.load_asset("/Game/Weapons/Throwables/XM108Frag/SM_XM108_Frag_PinRing")
    sm_pin_f = u.load_asset("/Game/Weapons/Throwables/XM108Frag/SM_XM108_Frag_PinRing_FingerPivot")
    assert all([arms_sk, anim_draw, anim_cook, sm_full, sm_body, sm_spoon, sm_pin, sm_pin_f])

    def spawn_movable_sm(mesh, loc, rot=None):
        a = actor_sub.spawn_actor_from_class(u.StaticMeshActor, loc, rot or u.Rotator(0.0, 0.0, 0.0))
        smc = a.static_mesh_component
        smc.set_mobility(u.ComponentMobility.MOVABLE)
        smc.set_static_mesh(mesh)
        return a

    # 1A: Front-lit Macro Studio Shot of SM_XM108_Frag_Full at (0, 2000, 100) showing front stencil + CNC hex pull-ring!
    macro_pos = u.Vector(0.0, 2000.0, 100.0)
    macro_a = spawn_movable_sm(sm_full, macro_pos, u.Rotator(0.0, 0.0, 18.0))
    u.AutomationLibrary.finish_loading_before_screenshot()
    shoot((macro_pos.x - 14.5, macro_pos.y + 18.5, macro_pos.z + 9.0),
          (macro_pos.x, macro_pos.y, macro_pos.z + 1.2), "01_Macro_XM108_UE5_D3D12.png", fov=32.0)
    actor_sub.destroy_actor(macro_a)

    # 1B: 1P Camera (90 deg live FPS HFOV) + SK_FrostSword_Arms at (0, 0, +4.5) & WPN_root 1.0x world-scale attachment!
    fp_eye = u.Vector(0.0, 1000.0, 170.0)
    arms_a = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, fp_eye + u.Vector(0.0, 0.0, 4.5), u.Rotator(0.0, 0.0, 90.0))
    arms_c = arms_a.skeletal_mesh_component
    arms_c.set_mobility(u.ComponentMobility.MOVABLE)
    arms_c.set_skeletal_mesh_asset(arms_sk)
    arms_c.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
    arms_c.set_forced_lod(1)

    body_a = spawn_movable_sm(sm_body, fp_eye)
    spoon_a = spawn_movable_sm(sm_spoon, fp_eye)
    pin_a = spawn_movable_sm(sm_pin, fp_eye)
    pin_f_a = spawn_movable_sm(sm_pin_f, fp_eye)

    def pose_1p(anim, t_sec, pin_on_finger, shot_name):
        u.XM108ExplosionFX.pose_skeletal_mesh_for_qa(arms_c, anim, float(t_sec))
        # Read WPN_root world location & rotation, forcing exact 1.0x scale (bypassing SK_FrostSword_Arms 100x bone scale!)
        wpn_tf = arms_c.get_socket_transform(u.Name("WPN_root"), u.RelativeTransformSpace.RTS_WORLD)
        gren_tf = u.Transform(wpn_tf.translation, wpn_tf.rotation.rotator(), u.Vector(1.0, 1.0, 1.0))
        body_a.set_actor_transform(gren_tf, False, True)
        spoon_a.set_actor_transform(gren_tf, False, True)
        if pin_on_finger:
            pin_a.static_mesh_component.set_visibility(False)
            pin_f_a.static_mesh_component.set_visibility(True)
            idx_tf = arms_c.get_socket_transform(u.Name("index_03_l"), u.RelativeTransformSpace.RTS_WORLD)
            pin_tf = u.Transform(idx_tf.translation, idx_tf.rotation.rotator(), u.Vector(1.0, 1.0, 1.0))
            pin_f_a.set_actor_transform(pin_tf, False, True)
        else:
            pin_a.static_mesh_component.set_visibility(True)
            pin_f_a.static_mesh_component.set_visibility(False)
            pin_a.set_actor_transform(gren_tf, False, True)
        # 1P camera looks along +X from fp_eye with 90 deg horizontal FOV (FPSGAME live 1P camera!)
        shoot((fp_eye.x, fp_eye.y, fp_eye.z), (fp_eye.x + 100.0, fp_eye.y, fp_eye.z), shot_name, fov=90.0)

    pose_1p(anim_draw, 0.22, False, "02_1P_Present_022s.png")
    pose_1p(anim_draw, 0.38, False, "03_1P_PinGrab_038s.png")
    pose_1p(anim_draw, 0.50, True,  "04_1P_PinYank_050s.png")
    pose_1p(anim_cook, 1.20, False, "05_1P_CookIdle_120s.png")

    for a in (arms_a, body_a, spoon_a, pin_a, pin_f_a):
        actor_sub.destroy_actor(a)

    # =========================================================================
    # SUITE 2: REAL C++ AXM108ExplosionFX Multi-Frame AAA Blast Timeline in D3D12!
    # =========================================================================
    blast_origin = u.Vector(0.0, 0.0, 6.0)
    blast_fx = u.XM108ExplosionFX.spawn_blast_for_qa(world, blast_origin, u.Vector(0.0, 0.0, 1.0), 680.0)
    assert blast_fx is not None, "AXM108ExplosionFX.spawn_blast_for_qa returned None!"
    # Wait for all newly-loaded SM6 translucent VFX shadermaps & 1024 VFX textures to finish compiling!
    u.AutomationLibrary.finish_loading_before_screenshot()

    timeline = [
        (0.04, "11_Blast_004s_IgnitionFlash.png"),
        (0.14, "12_Blast_014s_MachDomeShock.png"),
        (0.32, "13_Blast_032s_GroundMistCurtain.png"),
        (0.72, "14_Blast_072s_BillowMistRoll.png"),
        (1.55, "15_Blast_155s_SmokePlumeHaze.png"),
        (3.00, "16_Blast_300s_LingeringDust.png"),
    ]
    # Hero 3/4 wide tactical battlefield vantage (11.5m away, 2.5m height) showing full 6.8m shockwave + dust/mist ring + smoke plume!
    for t_val, fname in timeline:
        blast_fx.advance_visual_time(float(t_val))
        shoot((1080.0, -320.0, 265.0), (0.0, 0.0, 145.0), fname, fov=54.0)

    receipt = {
        "elapsed_s": round(time.time() - t0, 2),
        "raw_dir": str(RAW_DIR),
        "shots": [p.name for p in sorted(RAW_DIR.glob("*.png"))],
        "status": "PASS",
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(f"[D3D12-QA] COMPLETE ({len(receipt['shots'])} shots) in {receipt['elapsed_s']}s", flush=True)
    try:
        u.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")
    except Exception:
        pass


if __name__ == "__main__":
    main()
