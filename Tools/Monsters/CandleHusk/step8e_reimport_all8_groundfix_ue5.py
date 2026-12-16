"""
Step 8e: Batch UE 5.8 Headless Re-Import of ALL 8 Grounded CandleHusk Animations
(Idle, Walk, Chase, PolearmSweep, ArcaneOrb, ChargeThrust_C3, ChargeThrust_C4, BurstDoubleThrust)
+ Real UE 5.8 Per-Foot Heel/Ball Grounding Audit
+ Dedicated Low-Angle Ground-Contact UE 5.8 D3D12 8-Clip Contact Sheet (with Live 60Hz Cloth + 5 Flames
  at EXACT in-game floor relationship Z = +1.15 cm -> CapHalfH 96 + FloorDist 2.15 + MeshRelZ -97.0!).

Usage:
  1) Import + Audit:
     UnrealEditor-Cmd.exe FPSGAME.uproject -ExecutePythonScript=step8e_reimport_all8_groundfix_ue5.py -NoTurnkey -NoAutoSDK -NoZenAutoLaunch -Unattended -NoSound -NoSplash -nop4 -NullRHI -NoAssetRegistryCacheWrite
  2) D3D12 Low-Angle Ground-Contact QA:
     UnrealEditor-Cmd.exe FPSGAME.uproject -ExecutePythonScript="step8e_reimport_all8_groundfix_ue5.py --d3d12-qa" -NoTurnkey -NoAutoSDK -NoZenAutoLaunch -Unattended -NoSound -NoSplash -nop4 -d3d12 -RenderOffscreen -NoAssetRegistryCacheWrite
  3) Stitch:
     python step8e_reimport_all8_groundfix_ue5.py --stitch
"""
from __future__ import annotations

import json
import math
import shutil
import sys
import time
from pathlib import Path

MASTERS_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\CandleHusk\ColabMotion_20261215\Masters")
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\CandleHusk\ColabMotion_20261215")
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\CandleHusk\ColabMotion_20261215")
TMP_DIR = REV_DIR / "_tmp_all8_ground_d3d12"

DEST = "/Game/Monsters/CandleHusk"
ANIM_DEST = DEST + "/Animations"

ALL8_CLIPS = [
    ("A_CandleHusk_Idle",              "standing", "1. Idle (0.85s | Both Feet Flat)",          0.85),
    ("A_CandleHusk_Walk",              "loco",     "2. Walk (0.35s | 58% Flat Stance)",         0.35),
    ("A_CandleHusk_Chase",             "loco",     "3. Chase (0.42s | 54% Flat Pursuit)",       0.42),
    ("A_CandleHusk_PolearmSweep",      "combat",   "4. PolearmSweep V3.5 (0.36s | 163° Whip)",  0.36),
    ("A_CandleHusk_ArcaneOrb",         "standing", "5. ArcaneOrb (0.68s | Both Feet Flat)",     0.68),
    ("A_CandleHusk_ChargeThrust_C3",   "loco",     "6. Charge_C3 (0.95s | Grounded Sprint)",    0.95),
    ("A_CandleHusk_ChargeThrust_C4",   "loco",     "7. Charge_C4 (0.95s | Grounded Sprint)",    0.95),
    ("A_CandleHusk_BurstDoubleThrust", "combat",   "8. DoubleThrust V3.5 (0.81s | Hit2 Deep)",  0.81),
]

WICK_NAMES = [f"candle_wick_{i}" for i in range(1, 6)]
WICK_SCALES = [0.90, 0.98, 1.12, 0.96, 0.88]


def stitch_d3d12():
    from PIL import Image, ImageDraw, ImageFont

    meta = json.loads((TMP_DIR / "shots.json").read_text(encoding="utf-8"))
    shots = meta["shots"]
    max_ext = meta.get("max_bounds_cm", [0.0, 0.0, 0.0])
    flames_n = meta.get("flames_attached", 0)
    pw, ph, hdr, lh = 560, 560, 58, 32
    cols = 4
    rows = (len(shots) + cols - 1) // cols
    sheet = Image.new("RGB", (pw * cols, hdr + (ph + lh) * rows), (14, 16, 20))
    d = ImageDraw.Draw(sheet)
    try:
        fh = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 20)
        fb = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 15)
    except Exception:
        fh = fb = ImageFont.load_default()
    d.text(
        (20, 15),
        (
            f"CandleHusk ALL 8 Clips — Low-Angle Ground-Contact Audit (UE 5.8 D3D12 + 60Hz Cloth + Flames x{flames_n}) | "
            f"InGame FloorDist=+2.15cm | MaxBounds=({max_ext[0]:.1f},{max_ext[1]:.1f},{max_ext[2]:.1f})cm"
        ),
        fill=(242, 224, 192),
        font=fh,
    )
    for idx, item in enumerate(shots):
        c, r = idx % cols, idx // cols
        x0, y0 = c * pw, hdr + r * (ph + lh)
        d.rectangle([x0, y0, x0 + pw, y0 + lh], fill=(24, 28, 34))
        d.text((x0 + 10, y0 + 6), item["label"], fill=(228, 222, 208), font=fb)
        p = Path(item["path"])
        if p.exists():
            im = Image.open(p).convert("RGB").resize((pw, ph), Image.Resampling.LANCZOS)
            sheet.paste(im, (x0, y0 + lh))

    out_p = REV_DIR / "Sheet_CandleHusk_All8_GroundContact_UE5_D3D12.png"
    sheet.save(out_p, optimize=True)
    shutil.rmtree(TMP_DIR, ignore_errors=True)
    print("SAVED_ALL8_GROUND_D3D12_QA:", out_p, flush=True)


if "--stitch" in sys.argv:
    stitch_d3d12()
    raise SystemExit(0)

import unreal as u


def do_import_and_audit():
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    sk_mesh = u.load_asset(f"{DEST}/SK_CandleHusk")
    sk_skel = sk_mesh.get_editor_property("skeleton") if sk_mesh else None
    assert sk_skel and sk_mesh, "Missing SK_CandleHusk or skeleton!"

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

    tasks = []
    for name, _, _, _ in ALL8_CLIPS:
        fbx = MASTERS_DIR / f"{name}.fbx"
        assert fbx.exists(), f"Missing {fbx}"
        t = u.AssetImportTask()
        t.filename = str(fbx)
        t.destination_path = ANIM_DEST
        t.destination_name = name
        t.automated = True
        t.replace_existing = True
        t.replace_existing_settings = True
        t.save = False
        t.options = an_opts
        t.factory = u.FbxFactory()
        tasks.append(t)

    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")

    imported = []
    for name, kind, _, _ in ALL8_CLIPS:
        seq = u.load_asset(f"{ANIM_DEST}/{name}")
        assert seq, f"Failed to load {name}"
        seq.set_editor_property("enable_root_motion", False)
        seq.set_editor_property("force_root_lock", True)
        try:
            seq.set_preview_mesh(sk_mesh)
        except Exception:
            pass
        u.EditorAssetLibrary.save_loaded_asset(seq, False)
        imported.append((name, kind, seq))
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")

    # Real UE 5.8 Per-Foot Heel & Ball Grounding Audit at EXACT in-game floor relationship!
    eas = u.get_editor_subsystem(u.EditorActorSubsystem)
    for a in list(eas.get_all_level_actors()):
        try:
            eas.destroy_actor(a)
        except Exception:
            pass

    INGAME_MESH_Z = 96.0 + 2.15 - 97.0  # +1.15 cm (CapHalfH 96 + UE5 FloorDist +2.15 + MeshRelZ -97.0)
    actor = eas.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0.0), u.Rotator(0, 0, 0))
    comp = actor.skeletal_mesh_component
    comp.set_skeletal_mesh_asset(sk_mesh)
    comp.set_forced_lod(1)
    comp.set_update_animation_in_editor(True)
    comp.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)

    SOLE_REST_Z = -1.81
    ANK_OFF = float(comp.get_socket_location(u.Name("foot_l")).z) - SOLE_REST_Z
    BALL_OFF = float(comp.get_socket_location(u.Name("ball_l")).z) - SOLE_REST_Z

    audit_rows = []
    for name, kind, seq in imported:
        dur = float(seq.get_play_length())
        n = max(15, int(round(dur * 30.0)))
        comp.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
        comp.play_animation(seq, False)
        comp.stop()
        comp.set_play_rate(0.0)
        lh_list, lb_list, rh_list, rb_list, mh_list = [], [], [], [], []
        both_heel_air = 0
        for i in range(n + 1):
            t_cur = dur * (i / float(n))
            comp.set_position(t_cur, False)
            u.LanternHuskMonster.step_lantern_husk_cloth_for_qa(comp, 1.0 / 120.0, 1, i == 0)
            lh = float(comp.get_socket_location(u.Name("foot_l")).z) - ANK_OFF + INGAME_MESH_Z
            lb = float(comp.get_socket_location(u.Name("ball_l")).z) - BALL_OFF + INGAME_MESH_Z
            rh = float(comp.get_socket_location(u.Name("foot_r")).z) - ANK_OFF + INGAME_MESH_Z
            rb = float(comp.get_socket_location(u.Name("ball_r")).z) - BALL_OFF + INGAME_MESH_Z
            lh_list.append(lh); lb_list.append(lb); rh_list.append(rh); rb_list.append(rb)
            mh = min(lh, rh)
            mh_list.append(mh)
            if mh > 1.0:
                both_heel_air += 1
        row = {
            "clip": name,
            "kind": kind,
            "play_length_s": round(dur, 4),
            "L_heel_cm": [round(min(lh_list), 1), round(max(lh_list), 1)],
            "L_ball_cm": [round(min(lb_list), 1), round(max(lb_list), 1)],
            "R_heel_cm": [round(min(rh_list), 1), round(max(rh_list), 1)],
            "R_ball_cm": [round(min(rb_list), 1), round(max(rb_list), 1)],
            "minHeel_cm": [round(min(mh_list), 1), round(max(mh_list), 1)],
            "bothHeelAir_gt1cm": f"{both_heel_air}/{len(mh_list)}",
        }
        audit_rows.append(row)
        assert both_heel_air == 0, f"Floating heels detected in {name}: {row}"
        if kind == "standing":
            assert max(lh_list) <= 0.5 and max(rh_list) <= 0.5, f"Standing foot floating in {name}: {row}"

    rec = {
        "imported_count": len(audit_rows),
        "ingame_mesh_z_cm": INGAME_MESH_Z,
        "sk_mesh_untouched": sk_mesh.get_path_name(),
        "runtime_tested": False,
        "clips": audit_rows,
    }
    PROD_DIR.mkdir(parents=True, exist_ok=True)
    (PROD_DIR / "ue5_grounding_fix_all8_receipt.json").write_text(json.dumps(rec, indent=2), encoding="utf-8")
    u.log("STEP8E_ALL8_IMPORT_AUDIT=PASS " + json.dumps({"count": len(audit_rows)}))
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
    u.SystemLibrary.execute_console_command(world, "r.MipBias 0")
    u.SystemLibrary.execute_console_command(world, "r.ScreenPercentage 100")

    for a in list(eas.get_all_level_actors()):
        try:
            eas.destroy_actor(a)
        except Exception:
            pass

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

    # Strong directional key light casting razor-sharp ground contact shadows right under BOTH soles!
    spawn_dir(-34.0, 140.0, 3.0, (1.00, 0.96, 0.90), True)
    spawn_dir(-16.0, -150.0, 1.65, (0.80, 0.90, 1.00), False)
    spawn_dir(-24.0, -25.0, 2.20, (0.82, 0.93, 1.00), False)

    sky = eas.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 350), u.Rotator(0, 0, 0))
    sc = sky.get_component_by_class(u.SkyLightComponent)
    sc.set_mobility(u.ComponentMobility.MOVABLE)
    sc.set_editor_property("intensity", 1.35)
    env_cube = u.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment")
    if env_cube:
        sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        sc.set_editor_property("cubemap", env_cube)
    sc.recapture_sky()

    cube_mesh = u.load_asset("/Engine/BasicShapes/Cube")
    base_mat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
    # Bright neutral floor plane with top surface at EXACT Z = 0.0 cm!
    for loc, scl, col in (
        (u.Vector(0, 0, -2.0), u.Vector(28, 28, 0.04), u.LinearColor(0.24, 0.25, 0.27, 1.0)),
        (u.Vector(0, -900, 240), u.Vector(28, 0.1, 14), u.LinearColor(0.06, 0.07, 0.09, 1.0)),
        (u.Vector(0, 900, 240), u.Vector(28, 0.1, 14), u.LinearColor(0.06, 0.07, 0.09, 1.0)),
        (u.Vector(-900, 0, 240), u.Vector(0.1, 28, 14), u.LinearColor(0.06, 0.07, 0.09, 1.0)),
        (u.Vector(900, 0, 240), u.Vector(0.1, 28, 14), u.LinearColor(0.06, 0.07, 0.09, 1.0)),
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

    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")

    sk_live = u.load_asset(f"{DEST}/SK_CandleHusk")
    ns_flame = u.load_asset(f"{DEST}/VFX/NS_CandleHusk_CandleFlame")
    assert sk_live and ns_flame

    rt = u.RenderingLibrary.create_render_target2d(world, 760, 760, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_actor = eas.spawn_actor_from_class(u.SceneCapture2D, u.Vector(255, -245, 76), u.Rotator(0, 0, 180))
    cap = cap_actor.capture_component2d
    cap.set_editor_property("texture_target", rt)
    cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cap.set_editor_property("capture_every_frame", False)
    cap.set_editor_property("capture_on_movement", False)
    cap.set_editor_property("always_persist_rendering_state", True)

    pps = cap.get_editor_property("post_process_settings")
    for prop, val in {
        "auto_exposure_method": u.AutoExposureMethod.AEM_MANUAL,
        "auto_exposure_apply_physical_camera_exposure": False,
        "auto_exposure_bias": 0.45,
        "bloom_intensity": 0.32,
        "bloom_threshold": 1.0,
        "vignette_intensity": 0.04,
    }.items():
        pps.set_editor_property("override_" + prop, True)
        pps.set_editor_property(prop, val)
    cap.set_editor_property("post_process_settings", pps)

    warm_pt = eas.spawn_actor_from_class(u.PointLight, u.Vector(100, 0, 145), u.Rotator(0, 0, 0))
    wlc = warm_pt.get_component_by_class(u.PointLightComponent)
    wlc.set_mobility(u.ComponentMobility.MOVABLE)
    wlc.set_use_inverse_squared_falloff(False)
    wlc.set_intensity_units(u.LightUnits.UNITLESS)
    wlc.set_light_falloff_exponent(7.5)
    wlc.set_editor_property("intensity", 1.35)
    wlc.set_editor_property("attenuation_radius", 260.0)
    wlc.set_editor_property("specular_scale", 0.20)
    set_rgb(wlc, (1.0, 0.58, 0.22))
    wlc.set_editor_property("cast_shadows", False)

    flame_actors, flame_comps = [], []
    for sname, scl in zip(WICK_NAMES, WICK_SCALES):
        fa = eas.spawn_actor_from_class(u.NiagaraActor, u.Vector(0, 0, 100), u.Rotator(0, 0, 0))
        nc = fa.niagara_component
        nc.set_asset(ns_flame, False)
        nc.set_force_solo(True)
        nc.set_world_scale3d(u.Vector(scl, scl, scl))
        nc.set_cast_shadow(False)
        flame_actors.append((sname, scl, fa, nc))
        flame_comps.append(nc)

    # Spawn SK_CandleHusk at EXACT in-game floor relationship Z = +1.15 cm (CapHalfH 96 + FloorDist +2.15 + MeshRelZ -97.0)!
    actor = eas.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 1.15), u.Rotator(0, 0, -90.0))
    comp = actor.skeletal_mesh_component
    comp.set_skeletal_mesh_asset(sk_live)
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
    comp.resume_clothing_simulation()

    # Low ground-level front-3/4 camera so exact foot-sole contact & contact shadows on Z=0 floor are razor-clear!
    eye = u.Vector(245.0, -235.0, 74.0)
    tgt = u.Vector(22.0, 0.0, 82.0)
    cap_actor.set_actor_location(eye, False, False)
    cap_actor.set_actor_rotation(look_at(eye, tgt), False)
    cap.set_editor_property("fov_angle", 42.0)

    def sync_and_step_flames(steps=32):
        avg_x = avg_y = avg_z = 0.0
        for sname, scl, fa, nc in flame_actors:
            wpos = comp.get_socket_location(u.Name(sname))
            avg_x += float(wpos.x); avg_y += float(wpos.y); avg_z += float(wpos.z)
            fa.set_actor_location(wpos, False, False)
            fa.set_actor_rotation(u.Rotator(0, 0, 0), False)
            nc.set_world_scale3d(u.Vector(scl, scl, scl))
            nc.reinitialize_system()
        warm_pt.set_actor_location(u.Vector(avg_x / 5.0, avg_y / 5.0, avg_z / 5.0 + 14.0), False, False)
        u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")
        u.LanternHuskMonster.step_candle_flames_for_qa(flame_comps, steps, 1.0 / 60.0)

    dt = 1.0 / 60.0
    # Warm up shaders & Niagara PSOs so Panel 1 (Idle) renders 100% fully shaded!
    seq0 = u.load_asset(f"{ANIM_DEST}/{ALL8_CLIPS[0][0]}")
    if seq0:
        comp.play_animation(seq0, False)
        comp.stop()
        comp.set_play_rate(0.0)
        comp.set_position(0.0, False)
        u.LanternHuskMonster.step_lantern_husk_cloth_for_qa(comp, dt, 1, True)
        sync_and_step_flames(24)
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")
    for _ in range(5):
        cap.capture_scene()
        time.sleep(0.25)

    max_ext = [0.0, 0.0, 0.0]
    shots = []

    for idx, (name, _, lbl, t_tgt) in enumerate(ALL8_CLIPS):
        seq = u.load_asset(f"{ANIM_DEST}/{name}")
        assert seq, f"Missing {name}"
        dur = float(seq.get_play_length())
        t_clamped = min(dur, max(0.0, float(t_tgt)))
        t_start = max(0.0, t_clamped - 24 * dt)
        comp.play_animation(seq, False)
        comp.stop()
        comp.set_play_rate(0.0)
        comp.set_position(t_start, False)
        for st in range(25):
            t_now = t_start + (t_clamped - t_start) * (st / 24.0)
            comp.set_position(t_now, False)
            ext = u.LanternHuskMonster.step_lantern_husk_cloth_for_qa(comp, dt, 1, st == 0)
            max_ext[0] = max(max_ext[0], float(ext.x))
            max_ext[1] = max(max_ext[1], float(ext.y))
            max_ext[2] = max(max_ext[2], float(ext.z))
        comp.set_position(t_clamped, False)
        u.LanternHuskMonster.step_lantern_husk_cloth_for_qa(comp, 1.0 / 120.0, 1, False)
        sync_and_step_flames(32)
        cap.capture_scene()
        cap.capture_scene()
        fname = f"ground_{idx:02d}.png"
        u.RenderingLibrary.export_render_target(world, rt, str(TMP_DIR), fname)
        shots.append({"label": lbl, "path": str(TMP_DIR / fname), "clip": name, "t_s": round(t_clamped, 3)})

    meta = {
        "shots": shots,
        "max_bounds_cm": [round(v, 1) for v in max_ext],
        "flames_attached": len(flame_actors),
    }
    (TMP_DIR / "shots.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    u.log("STEP8E_ALL8_GROUND_D3D12=PASS " + json.dumps({"max_bounds_cm": meta["max_bounds_cm"], "shots": len(shots)}))
    u.SystemLibrary.quit_editor()


if __name__ == "__main__":
    if "--d3d12-qa" in sys.argv:
        do_d3d12_qa()
    else:
        do_import_and_audit()
