"""
Step 8c: Safe Single-Animation UE 5.8 Headless Re-Import of A_LanternHusk_AttackLeftAxe
+ Dedicated 8-Frame UE 5.8 D3D12 Ground-Contact Filmstrip QA (NEVER modifies SK_LanternHusk V3.4 mesh/cloth!).

Usage:
  1) Import:
     UnrealEditor-Cmd.exe FPSGAME.uproject -ExecutePythonScript=step8c_reimport_left_axe_anim_ue5.py -NoTurnkey -NoAutoSDK -NoZenAutoLaunch -Unattended -NoSound -NoSplash -nop4 -NullRHI
  2) D3D12 Grounding QA:
     UnrealEditor-Cmd.exe FPSGAME.uproject -ExecutePythonScript="step8c_reimport_left_axe_anim_ue5.py --d3d12-qa" -NoTurnkey -NoAutoSDK -NoZenAutoLaunch -Unattended -NoSound -NoSplash -nop4 -d3d12 -RenderOffscreen
  3) Stitch:
     python step8c_reimport_left_axe_anim_ue5.py --stitch
"""
from __future__ import annotations

import json
import math
import shutil
import sys
import time
from pathlib import Path

MASTERS_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\LanternHusk\ColabMotion_20261214\Masters")
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\LanternHusk\ColabMotion_20261214")
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\LanternHusk\ColabMotion_20261214")
TMP_DIR = REV_DIR / "_tmp_left_axe_d3d12"

AXE_FBX = MASTERS_DIR / "A_LanternHusk_AttackLeftAxe.fbx"
DEST = "/Game/Monsters/LanternHusk"
ANIM_DEST = DEST + "/Animations"


def stitch_d3d12():
    from PIL import Image, ImageDraw, ImageFont

    meta = json.loads((TMP_DIR / "shots.json").read_text(encoding="utf-8"))
    shots = meta["shots"]
    pw, ph, hdr, lh = 580, 580, 58, 32
    cols = 4
    rows = (len(shots) + cols - 1) // cols
    sheet = Image.new("RGB", (pw * cols, hdr + (ph + lh) * rows), (14, 16, 20))
    d = ImageDraw.Draw(sheet)
    try:
        fh = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 22)
        fb = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 16)
    except Exception:
        fh = fb = ImageFont.load_default()
    d.text(
        (20, 15),
        f"LanternHusk V3.7b — A_LanternHusk_AttackLeftAxe V3 Coordinated Cleave QA (UE 5.8 D3D12 + 60Hz Cloth) | MaxBounds={meta['max_bounds_cm']}",
        fill=(228, 244, 255),
        font=fh,
    )
    for idx, item in enumerate(shots):
        c, r = idx % cols, idx // cols
        x0, y0 = c * pw, hdr + r * (ph + lh)
        d.rectangle([x0, y0, x0 + pw, y0 + lh], fill=(24, 28, 34))
        d.text((x0 + 10, y0 + 6), item["label"], fill=(210, 228, 240), font=fb)
        p = Path(item["path"])
        if p.exists():
            im = Image.open(p).convert("RGB").resize((pw, ph), Image.Resampling.LANCZOS)
            sheet.paste(im, (x0, y0 + lh))

    out_p = REV_DIR / "Sheet_LanternHusk_AttackLeftAxe_V3_Coordinated_UE5_D3D12.png"
    sheet.save(out_p, optimize=True)
    shutil.rmtree(TMP_DIR, ignore_errors=True)
    print("SAVED_LEFT_AXE_V3_D3D12_QA:", out_p, flush=True)


if "--stitch" in sys.argv:
    stitch_d3d12()
    raise SystemExit(0)

import unreal as u


def do_import():
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    sk_skel = u.load_asset(f"{DEST}/SK_LanternHusk_Skeleton")
    sk_mesh = u.load_asset(f"{DEST}/SK_LanternHusk")
    assert sk_skel and sk_mesh, "Missing SK_LanternHusk_Skeleton or SK_LanternHusk!"
    assert AXE_FBX.exists(), f"Missing {AXE_FBX}"

    an_opts = u.FbxImportUI()
    an_opts.automated_import_should_detect_type = False
    an_opts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
    an_opts.import_as_skeletal = False
    an_opts.import_mesh = False
    an_opts.import_animations = True
    an_opts.skeleton = sk_skel
    an_data = an_opts.anim_sequence_import_data
    an_data.set_editor_property("convert_scene", True)
    an_data.set_editor_property("convert_scene_unit", True)
    an_data.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
    an_data.set_editor_property("use_default_sample_rate", False)
    an_data.set_editor_property("custom_sample_rate", 60)
    an_data.set_editor_property("do_not_import_curve_with_zero", False)
    an_data.set_editor_property("delete_existing_morph_target_curves", False)

    task = u.AssetImportTask()
    task.filename = str(AXE_FBX)
    task.destination_path = ANIM_DEST
    task.destination_name = "A_LanternHusk_AttackLeftAxe"
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = an_opts
    task.factory = u.FbxFactory()
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")

    seq = u.load_asset(f"{ANIM_DEST}/A_LanternHusk_AttackLeftAxe")
    assert seq, "Failed to load re-imported A_LanternHusk_AttackLeftAxe!"
    seq.set_editor_property("enable_root_motion", False)
    seq.set_editor_property("force_root_lock", True)
    try:
        seq.set_preview_mesh(sk_mesh)
    except Exception:
        pass
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")
    u.EditorAssetLibrary.save_loaded_asset(seq, False)

    try:
        n_frames = int(u.AnimationLibrary.get_num_frames(seq))
    except Exception:
        n_frames = int(round(float(seq.get_play_length()) * 60.0)) + 1

    rec = {
        "asset": seq.get_path_name(),
        "source_fbx": str(AXE_FBX),
        "play_length_s": round(float(seq.get_play_length()), 4),
        "num_frames": n_frames,
        "enable_root_motion": False,
        "force_root_lock": True,
        "sk_mesh_untouched": sk_mesh.get_path_name(),
        "runtime_tested": False,
    }
    PROD_DIR.mkdir(parents=True, exist_ok=True)
    (PROD_DIR / "ue5_left_axe_legfix_receipt.json").write_text(json.dumps(rec, indent=2), encoding="utf-8")
    u.log("STEP8C_LEFT_AXE_IMPORT=PASS " + json.dumps(rec))
    u.SystemLibrary.quit_editor()


def look_at(eye: u.Vector, tgt: u.Vector) -> u.Rotator:
    dx, dy, dz = tgt.x - eye.x, tgt.y - eye.y, tgt.z - eye.z
    return u.Rotator(0.0, math.degrees(math.atan2(dz, math.hypot(dx, dy))), math.degrees(math.atan2(dy, dx)))


def do_d3d12_qa():
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    eas = u.get_editor_subsystem(u.EditorActorSubsystem)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    u.SystemLibrary.execute_console_command(world, "r.Streaming.PoolSize 2048")
    u.SystemLibrary.execute_console_command(world, "r.Streaming.FullyLoadUsedTextures 1")
    u.SystemLibrary.execute_console_command(world, "r.ScreenPercentage 100")

    for a in list(eas.get_all_level_actors()):
        try:
            eas.destroy_actor(a)
        except Exception:
            pass

    sk_mesh = u.load_asset(f"{DEST}/SK_LanternHusk")
    anim_idle = u.load_asset(f"{ANIM_DEST}/A_LanternHusk_Idle")
    anim_axe = u.load_asset(f"{ANIM_DEST}/A_LanternHusk_AttackLeftAxe")
    assert sk_mesh and anim_idle and anim_axe

    # Ensure robe shader compiled cleanly
    m_robe = u.load_asset(f"{DEST}/Materials/M_LanternHusk_RobePBR")
    if m_robe:
        u.MaterialEditingLibrary.recompile_material(m_robe)
        for mi_n in ("MI_LanternHusk_RobeSkirtV3", "MI_LanternHusk_RobeUpperV3", "MI_LanternHusk_RobeLeatherV3", "MI_LanternHusk_BodySkin"):
            mi = u.load_asset(f"{DEST}/Materials/{mi_n}")
            if mi:
                u.MaterialEditingLibrary.update_material_instance(mi)

    # Exact step4 bright 3-point studio lighting + T_StudioEnvironment cubemap + Z=0 floor plane!
    def set_rgb(lc, rgb):
        lc.set_light_color(u.LinearColor(float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0), True)

    def spawn_dir(pitch, yaw, intensity, rgb, cast_shadows=False):
        a = eas.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 400), u.Rotator(0.0, float(pitch), float(yaw)))
        lc = a.get_component_by_class(u.DirectionalLightComponent)
        lc.set_mobility(u.ComponentMobility.MOVABLE)
        lc.set_editor_property("intensity", float(intensity))
        set_rgb(lc, rgb)
        lc.set_editor_property("cast_shadows", bool(cast_shadows))
        return a

    spawn_dir(-28.0, 145.0, 3.8, (1.00, 0.98, 0.94), True)
    spawn_dir(-16.0, -150.0, 2.2, (0.85, 0.93, 1.00), False)
    spawn_dir(-24.0, -25.0, 2.8, (0.86, 0.95, 1.00), False)

    sky = eas.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 350), u.Rotator(0, 0, 0))
    sc = sky.get_component_by_class(u.SkyLightComponent)
    sc.set_mobility(u.ComponentMobility.MOVABLE)
    sc.set_editor_property("intensity", 1.85)
    env_cube = u.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment")
    if env_cube:
        sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        sc.set_editor_property("cubemap", env_cube)
    sc.recapture_sky()

    cube_mesh = u.load_asset("/Engine/BasicShapes/Cube")
    base_mat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
    for loc, scl, col in (
        (u.Vector(0, 0, -2.0), u.Vector(24, 24, 0.04), u.LinearColor(0.20, 0.21, 0.23, 1.0)),
        (u.Vector(0, -800, 240), u.Vector(24, 0.1, 14), u.LinearColor(0.08, 0.10, 0.12, 1.0)),
        (u.Vector(0, 800, 240), u.Vector(24, 0.1, 14), u.LinearColor(0.08, 0.10, 0.12, 1.0)),
        (u.Vector(-800, 0, 240), u.Vector(0.1, 24, 14), u.LinearColor(0.08, 0.10, 0.12, 1.0)),
        (u.Vector(800, 0, 240), u.Vector(0.1, 24, 14), u.LinearColor(0.08, 0.10, 0.12, 1.0)),
    ):
        bd = eas.spawn_actor_from_class(u.StaticMeshActor, loc, u.Rotator(0, 0, 0))
        bm = bd.static_mesh_component
        bm.set_static_mesh(cube_mesh)
        bm.set_world_scale3d(scl)
        bm.set_cast_shadow(False)
        if base_mat:
            mid = bm.create_dynamic_material_instance(0, base_mat)
            if mid:
                mid.set_vector_parameter_value("Color", col)

    # Spawn SK_LanternHusk facing +X (Roll=0, Pitch=0, Yaw=-90!) at Z=+1.8cm so soles (MinZ=-1.8cm) plant dead-flush on Z=0!
    actor = eas.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 1.8), u.Rotator(0.0, 0.0, -90.0))
    comp = actor.skeletal_mesh_component
    comp.set_skeletal_mesh_asset(sk_mesh)
    comp.set_forced_lod(1)
    comp.set_editor_property("cast_shadow", True)
    comp.set_editor_property("disable_cloth_simulation", False)
    comp.set_editor_property("collide_with_environment", False)
    comp.set_editor_property("reset_after_teleport", True)
    comp.set_editor_property("cloth_blend_weight", 1.0)
    comp.set_update_animation_in_editor(True)
    if hasattr(comp, "set_update_cloth_in_editor"):
        comp.set_update_cloth_in_editor(True)
    try:
        comp.set_editor_property("update_cloth_in_editor", True)
    except Exception:
        pass
    comp.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    comp.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
    comp.play_animation(anim_idle, True)
    comp.resume_clothing_simulation()
    comp.force_cloth_next_update_teleport_and_reset()

    rt = u.RenderingLibrary.create_render_target2d(world, 760, 760, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_a = eas.spawn_actor_from_class(u.SceneCapture2D, u.Vector(285, -165, 92), u.Rotator(0, 0, 180))
    cap = cap_a.capture_component2d
    cap.set_editor_property("texture_target", rt)
    cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cap.set_editor_property("capture_every_frame", False)
    cap.set_editor_property("capture_on_movement", False)
    cap.set_editor_property("always_persist_rendering_state", True)
    pp = cap.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", 0.55)
    cap.set_editor_property("post_process_settings", pp)

    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")
    for _ in range(4):
        cap.capture_scene()
        time.sleep(0.25)

    dur = float(anim_axe.get_play_length())
    max_ext = [0.0, 0.0, 0.0]
    shots = []
    # Low ground-level front-3/4 camera so exact foot-sole & contact shadow on Z=0 floor plane are crystal-clear!
    eye = u.Vector(285, -165, 92)
    tgt = u.Vector(10, 0, 88)
    cap_a.set_actor_location(eye, False, False)
    cap_a.set_actor_rotation(look_at(eye, tgt), False)
    cap.set_editor_property("fov_angle", 38.0)

    def step_to_time(target_time_s: float, warmup_steps: int = 16):
        comp.set_forced_lod(1)
        comp.set_editor_property("cloth_blend_weight", 1.0)
        comp.resume_clothing_simulation()
        comp.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
        comp.play_animation(anim_axe, False)
        t_start = max(0.0, target_time_s - warmup_steps * (1.0 / 60.0))
        comp.override_animation_data(anim_axe, False, False, t_start, 0.0)
        dt = (target_time_s - t_start) / max(1, warmup_steps) if target_time_s > t_start else (1.0 / 60.0)
        for st in range(warmup_steps + 1):
            t_cur = min(target_time_s, t_start + st * dt)
            comp.override_animation_data(anim_axe, False, False, t_cur, 0.0)
            comp.set_position(t_cur, False)
            ext = u.LanternHuskMonster.step_lantern_husk_cloth_for_qa(comp, 1.0 / 60.0, 1, st == 0)
            max_ext[0] = max(max_ext[0], float(ext.x))
            max_ext[1] = max(max_ext[1], float(ext.y))
            max_ext[2] = max(max_ext[2], float(ext.z))
        # Hold EXACT target_time_s frozen & flush 2 steps so D3D12 skinning + cloth have 0-frame lag!
        comp.override_animation_data(anim_axe, False, False, target_time_s, 0.0)
        comp.set_position(target_time_s, False)
        ext = u.LanternHuskMonster.step_lantern_husk_cloth_for_qa(comp, 1.0 / 60.0, 2, False)
        max_ext[0] = max(max_ext[0], float(ext.x))
        max_ext[1] = max(max_ext[1], float(ext.y))
        max_ext[2] = max(max_ext[2], float(ext.z))
        cap.capture_scene()

    key_times = [
        (0.00, "1. Ready (0.00s)"),
        (0.30, "2. Coil Windup (0.30s)"),
        (0.42, "3. Full Coil (0.42s)"),
        (0.54, "4. Strike Entry (0.54s HitStart)"),
        (0.63, "5. Peak Impact (0.63s Center)"),
        (0.76, "6. Follow-Through (0.76s)"),
        (1.02, "7. Braced Recoil (1.02s)"),
        (1.36, "8. Recovery (1.36s)"),
    ]
    for i, (ts, lbl) in enumerate(key_times):
        t_use = min(dur, ts)
        step_to_time(t_use, warmup_steps=16 if ts > 0.0 else 4)
        fl = comp.get_socket_location(u.Name("foot_l"))
        fr = comp.get_socket_location(u.Name("foot_r"))
        pel = comp.get_socket_location(u.Name("pelvis"))
        hl = comp.get_socket_location(u.Name("hand_l"))
        cap.capture_scene()
        fn = f"d3d12_k{i}.png"
        u.RenderingLibrary.export_render_target(world, rt, str(TMP_DIR), fn)
        shots.append({
            "label": f"{lbl} [pelZ:{pel.z:.0f} L:{fl.z:.1f} R:{fr.z:.1f}]",
            "path": str(TMP_DIR / fn),
            "t": t_use,
            "pel_z": round(float(pel.z), 2),
            "foot_l_z": round(float(fl.z), 2),
            "foot_r_z": round(float(fr.z), 2),
            "hand_l_z": round(float(hl.z), 2),
        })

    (TMP_DIR / "shots.json").write_text(
        json.dumps({"shots": shots, "max_bounds_cm": [round(v, 1) for v in max_ext]}, indent=2),
        encoding="utf-8",
    )
    print(f"STEP8C_LEFT_AXE_D3D12_QA=PASS shots={len(shots)} max_ext={max_ext}", flush=True)
    u.SystemLibrary.quit_editor()


if __name__ == "__main__":
    if "--d3d12-qa" in sys.argv:
        do_d3d12_qa()
    else:
        do_import()
