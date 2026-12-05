"""Headless UE 5.8 D3D12 Read-Only 16-View Visual QA Capture for:
  White Cliffs Quarry Cavern — R10 First Miners' Area ("矿工一区 · 轨道转盘采掘厅" / MineHall_01)
  Map: /Game/GameMaps/Design/L_QuarryCavern_Subject
"""
import json
import os
from pathlib import Path
import unreal as u

SUBJECT_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT_DIR = Path(os.environ.get(
    "FPS_CAVERN_R8_REVIEW_DIR",
    "F:/FPSGAMEData/ArtReviews/QuarryCavernR8/MineRoom01_Pass1",
))

save_utils = u.EditorLoadingAndSavingUtils
eas = u.get_editor_subsystem(u.EditorActorSubsystem)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    world = save_utils.load_map(SUBJECT_MAP)
    if not world:
        raise RuntimeError(f"Failed loading {SUBJECT_MAP}")

    u.SystemLibrary.execute_console_command(world, "r.ForceLOD 0")
    u.SystemLibrary.execute_console_command(world, "r.ScreenPercentage 100")
    u.SystemLibrary.execute_console_command(world, "r.MipMapLODBias -1")
    u.SystemLibrary.execute_console_command(world, "r.Nanite.MaxPixelsPerEdge 1")
    u.SystemLibrary.execute_console_command(world, "r.Nanite.ViewMeshLODBias.Offset -2")

    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap = eas.spawn_actor_from_class(u.SceneCapture2D, u.Vector(5550.0, -4960.0, 192.0), u.Rotator())
    cap.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cc = cap.capture_component2d
    cc.set_editor_property("texture_target", rt)
    cc.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cc.set_editor_property("capture_every_frame", False)
    cc.set_editor_property("capture_on_movement", False)
    cc.set_editor_property("post_process_blend_weight", 1.0)
    try:
        cc.set_editor_property("always_persist_rendering_state", True)
        cc.set_editor_property("show_flag_settings", [
            u.EngineShowFlagsSetting("EyeAdaptation", True),
            u.EngineShowFlagsSetting("LocalExposure", True),
            u.EngineShowFlagsSetting("VolumetricFog", True),
            u.EngineShowFlagsSetting("LumenReflections", True),
            u.EngineShowFlagsSetting("LumenGlobalIllumination", True),
            u.EngineShowFlagsSetting("NaniteMeshes", True),
        ])
    except Exception as ex:
        print(f"[R10-MINE01-QA] WARN show_flags: {ex}", flush=True)

    pp = cc.get_editor_property("post_process_settings")
    for k, v in [
        ("override_auto_exposure_method", True),
        ("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL),
        ("override_auto_exposure_apply_physical_camera_exposure", True),
        ("auto_exposure_apply_physical_camera_exposure", False),
        ("override_auto_exposure_bias", True),
        ("auto_exposure_bias", 1.30),
        ("override_film_slope", True),
        ("film_slope", 0.87),
        ("override_film_toe", True),
        ("film_toe", 0.55),
        ("override_film_shoulder", True),
        ("film_shoulder", 0.29),
        ("override_bloom_intensity", True),
        ("bloom_intensity", 0.24),
        ("override_bloom_threshold", True),
        ("bloom_threshold", 1.45),
        ("override_local_exposure_highlight_contrast_scale", True),
        ("local_exposure_highlight_contrast_scale", 0.66),
        ("override_local_exposure_shadow_contrast_scale", True),
        ("local_exposure_shadow_contrast_scale", 0.88),
    ]:
        try:
            pp.set_editor_property(k, v)
        except Exception:
            pass
    cc.set_editor_property("post_process_settings", pp)

    # Warm up Lumen GI & shaders cleanly
    all_smas = [a for a in eas.get_all_level_actors() if isinstance(a, u.StaticMeshActor)][:4]
    for we, wt in [
        ((5550.0, -4960.0, 192.0), (5550.0, -6400.0, 165.0)),
        ((5550.0, -5020.0, 540.0), (5550.0, -6250.0, 120.0)),
        ((4740.0, -5620.0, 345.0), (5550.0, -6200.0, 140.0)),
    ]:
        ve = u.Vector(*we)
        cap.set_actor_location_and_rotation(ve, u.MathLibrary.find_look_at_rotation(ve, u.Vector(*wt)), False, True)
        for _ in range(4):
            cc.capture_scene()
    if all_smas and hasattr(u, "ApartmentExteriorAuthoringTools"):
        u.ApartmentExteriorAuthoringTools.bake_city_reflection(
            world, all_smas, "/Game/ForestPathStudy/VillageRegion/QuarryCavern/_WarmupR10Mine01QA", u.Vector(5550, -6100, 320), 64
        )

    shots = [
        # (filename, eye, target, fov, ev_bias)
        ("01_mine01_hero_fps_concept_match.png",      (5550.0, -4960.0, 192.0), (5550.0, -6500.0, 155.0), 84.0, 1.35),
        ("02_mine01_elevated_3quarter_overview.png",  (5550.0, -5020.0, 560.0), (5550.0, -6280.0, 110.0), 86.0, 1.35),
        ("03_mine01_split_portal_entry_adit.png",     (5550.0, -3260.0, 215.0), (5550.0, -4850.0, 150.0), 74.0, 1.30),
        ("04_mine01_entry_adit_mid_descent.png",      (5550.0, -4240.0, 195.0), (5550.0, -5750.0, 145.0), 76.0, 1.35),
        ("05_mine01_west_mezzanine_ramp_and_chute.png",(5460.0, -5140.0, 195.0), (4760.0, -6060.0, 185.0), 78.0, 1.30),
        ("06_mine01_west_mezzanine_deck_fps.png",     (4740.0, -5520.0, 345.0), (5100.0, -6450.0, 220.0), 78.0, 1.30),
        ("07_mine01_central_turntable_closeup.png",   (5320.0, -5680.0, 150.0), (5560.0, -6120.0,  30.0), 70.0, 1.30),
        ("08_mine01_east_ore_face_and_derailed_cart.png",(5640.0, -5520.0, 195.0), (6420.0, -6160.0, 140.0), 78.0, 1.35),
        ("09_mine01_ne_miners_tool_nook.png",         (5800.0, -5520.0, 180.0), (6260.0, -5090.0,  85.0), 72.0, 1.30),
        ("10_mine01_south_deep_exit_portcullis.png",  (5550.0, -6420.0, 195.0), (5550.0, -7360.0, 160.0), 74.0, 1.35),
        ("11_mine01_sw_flanking_steps_loop.png",      (5340.0, -6940.0, 175.0), (4720.0, -6460.0, 130.0), 76.0, 1.35),
        ("12_mine01_vault_ceiling_up.png",            (5550.0, -6100.0, 210.0), (5550.0, -6120.0, 1120.0), 86.0, 1.45),
        ("13_closeup_turntable_and_cartA_wheels.png", (5440.0, -5860.0,  82.0), (5160.0, -6100.0,  46.0), 70.0, 1.30),
        ("14_closeup_mezzanine_posts_and_ramp_toe.png",(5140.0, -5060.0,  88.0), (4760.0, -5460.0,  75.0), 72.0, 1.30),
        ("15_closeup_cartB_rubble_and_shoring_bases.png",(5920.0, -6060.0,  86.0), (6340.0, -6240.0,  62.0), 72.0, 1.35),
        ("16_split_room_regression_check.png",        (4510.0, -2450.0, 215.0), (6350.0, -2450.0, 165.0), 82.0, 1.30),
        ("17_closeup_adit_timber_wall_and_rock.png",  (5620.0, -4060.0, 155.0), (5365.0, -4560.0, 138.0), 72.0, 1.35),
        ("18_adit_looking_back_toward_split_portal.png",(5550.0, -4820.0, 185.0), (5550.0, -3540.0, 170.0), 76.0, 1.35),
        ("19_user_shot1_floor_rubble_match.png",      (5280.0, -5660.0, 148.0), (5530.0, -6010.0,  22.0), 74.0, 1.35),
        ("20_user_shot2_collapsed_east_drift.png",    (6250.0, -6100.0, 178.0), (6780.0, -6100.0, 170.0), 74.0, 1.35),
        ("21_user_shot3_ne_cargo_and_nook.png",       (5800.0, -5790.0, 185.0), (6145.0, -5330.0,  78.0), 74.0, 1.35),
        ("22_user_shot4_split_room_boulders_barrel.png",(4680.0, -2450.0, 185.0), (5850.0, -2520.0, 135.0), 82.0, 1.30),
        ("23_closeup_se_ashlar_and_sacks.png",        (5940.0, -6420.0, 155.0), (6195.0, -6685.0,  65.0), 72.0, 1.35),
        ("24_closeup_split_mine_portal_barrel_cluster.png",(5440.0, -2940.0, 155.0), (5845.0, -3300.0, 68.0), 70.0, 1.30),
    ]

    exported = []
    for fname, eye, tgt, fov, ev_bias in shots:
        cc.set_editor_property("fov_angle", float(fov))
        pp = cc.get_editor_property("post_process_settings")
        try:
            pp.set_editor_property("auto_exposure_bias", float(ev_bias))
            cc.set_editor_property("post_process_settings", pp)
        except Exception:
            pass
        ve = u.Vector(*eye)
        vt = u.Vector(*tgt)
        cap.set_actor_location_and_rotation(ve, u.MathLibrary.find_look_at_rotation(ve, vt), False, True)
        for _ in range(3):
            cc.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), fname)
        exported.append({"file": fname, "eye": list(eye), "target": list(tgt), "fov": fov, "ev": ev_bias})

    cap.destroy_actor()
    (OUT_DIR / "r10-mine01-review-shots.json").write_text(json.dumps(exported, indent=2), encoding="utf-8")
    print(f"CAVERN_R10_MINE01_QA_OK count={len(exported)} dir={OUT_DIR}", flush=True)


if __name__ == "__main__":
    main()
