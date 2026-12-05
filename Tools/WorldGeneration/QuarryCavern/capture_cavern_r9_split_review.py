"""Headless UE 5.8 D3D12 Read-Only 12-View Visual QA Capture for:
  White Cliffs Quarry Cavern — R9 First Split Room ("三岔分流岩厅") + Seamless Scene 1 Link
  Map: /Game/GameMaps/Design/L_QuarryCavern_Subject
"""
import json
import os
from pathlib import Path
import unreal as u

SUBJECT_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
R9_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R9_SplitRoom")
OUT_DIR = Path(os.environ.get(
    "FPS_CAVERN_R9_SPLIT_REVIEW_DIR",
    "F:/FPSGAMEData/ArtReviews/QuarryCavernR8/SplitRoom_Pass1",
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
    cap = eas.spawn_actor_from_class(u.SceneCapture2D, u.Vector(4440.0, -2450.0, 215.0), u.Rotator())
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
        print(f"[R9-SPLIT-QA] WARN show_flags: {ex}", flush=True)

    pp = cc.get_editor_property("post_process_settings")
    for k, v in [
        ("override_auto_exposure_method", True),
        ("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL),
        ("override_auto_exposure_apply_physical_camera_exposure", True),
        ("auto_exposure_apply_physical_camera_exposure", False),
        ("override_auto_exposure_bias", True),
        ("auto_exposure_bias", 1.25),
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

    # Warm up Lumen GI, shaders & D3D12 commandlet rendering state cleanly
    all_smas = [a for a in eas.get_all_level_actors() if isinstance(a, u.StaticMeshActor)][:4]
    for we, wt in [
        ((4440.0, -2450.0, 215.0), (6200.0, -2450.0, 180.0)),
        ((5200.0, -2450.0, 220.0), (5550.0, -3560.0, 180.0)),
        ((5200.0, -2450.0, 220.0), (5550.0, -1340.0, 120.0)),
    ]:
        ve = u.Vector(*we)
        cap.set_actor_location_and_rotation(ve, u.MathLibrary.find_look_at_rotation(ve, u.Vector(*wt)), False, True)
        for _ in range(4):
            cc.capture_scene()
    if all_smas and hasattr(u, "ApartmentExteriorAuthoringTools"):
        u.ApartmentExteriorAuthoringTools.bake_city_reflection(
            world, all_smas, "/Game/ForestPathStudy/VillageRegion/QuarryCavern/_WarmupR9SplitQA", u.Vector(5450, -2450, 320), 64
        )

    shots = [
        # (filename, eye, target, fov, ev_bias)
        ("01_split_hero_fps_concept_match.png",     (4510.0, -2450.0, 215.0), (6350.0, -2450.0, 165.0), 82.0, 1.30),
        ("02_split_elevated_3quarter_overview.png", (4460.0, -2450.0, 560.0), (5950.0, -2450.0, 120.0), 84.0, 1.30),
        ("03_split_left_mine_portal.png",           (5140.0, -2620.0, 205.0), (5530.0, -3540.0, 165.0), 74.0, 1.25),
        ("04_split_center_river_ford.png",          (5620.0, -2380.0, 205.0), (6680.0, -2460.0, 130.0), 74.0, 1.30),
        ("05_split_right_crystal_fissure.png",      (5180.0, -2140.0, 210.0), (5560.0, -1340.0,  95.0), 76.0, 1.30),
        ("06_split_center_wayfinder_cairn.png",     (5140.0, -2310.0, 195.0), (5495.0, -2465.0, 145.0), 66.0, 1.20),
        ("07_split_vault_ceiling_up.png",           (5280.0, -2450.0, 210.0), (5680.0, -2450.0, 1080.0), 86.0, 1.45),
        ("08_transition_camp_back_to_tunnel.png",   (2220.0,  -280.0, 310.0), (3180.0, -1240.0, 160.0), 74.0, 1.35),
        ("09_connecting_tunnel_mid_curve.png",      (3420.0, -1520.0, 225.0), (4320.0, -2440.0, 170.0), 76.0, 1.35),
        ("10_closeup_mine_rails_cart_grounding.png",(4840.0, -2960.0, 135.0), (5360.0, -3320.0,  85.0), 70.0, 1.25),
        ("11_closeup_crystal_steps_descent.png",    (5550.0, -1720.0, 185.0), (5550.0,  -980.0, -10.0), 74.0, 1.30),
        ("12_scene1_camp_regression_check.png",     (-960.0,   120.0, 255.0), (1600.0,    25.0, 340.0), 75.0, 1.35),
        ("13_closeup_hub_boulders_and_cairn_base.png", (4920.0, -2520.0,  95.0), (5950.0, -2850.0,  58.0), 72.0, 1.30),
        ("14_closeup_entry_steps_and_rail_ends.png",   (4760.0, -2780.0, 105.0), (5360.0, -3180.0,  52.0), 72.0, 1.30),
        ("15_user_shot1_between_tents_to_arch.png",    (1760.0,    20.0, 315.0), (2600.0,  -660.0, 255.0), 76.0, 1.25),
        ("16_user_shot2_tunnel_entry_to_split.png",    (3920.0, -2160.0, 188.0), (5180.0, -2450.0, 175.0), 78.0, 1.35),
    ]

    exported = []
    for fname, eye, tgt, fov, ev_bias in shots:
        cc.set_editor_property("fov_angle", float(fov))
        pp = cc.get_editor_property("post_process_settings")
        pp.set_editor_property("auto_exposure_bias", float(ev_bias))
        cc.set_editor_property("post_process_settings", pp)
        ve = u.Vector(*eye)
        cap.set_actor_location_and_rotation(ve, u.MathLibrary.find_look_at_rotation(ve, u.Vector(*tgt)), False, True)
        for _ in range(5):
            cc.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), fname)
        exported.append({"file": fname, "eye": list(eye), "target": list(tgt), "fov": fov, "ev": ev_bias})
        print(f"[R9-SPLIT-QA] Exported {fname}", flush=True)

    eas.destroy_actor(cap)
    (OUT_DIR / "review-manifest.json").write_text(json.dumps(exported, indent=2), encoding="utf-8")
    print(f"CAVERN_R9_SPLIT_QA_OK count={len(exported)} dir={OUT_DIR}", flush=True)


if __name__ == "__main__":
    main()
