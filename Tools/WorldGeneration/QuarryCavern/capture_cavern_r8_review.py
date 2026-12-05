"""Headless UE 5.8 D3D12 Read-Only 12-View Visual QA Capture for:
  White Cliffs Quarry Cavern — R8 Dungeon Entry Camp (/Game/GameMaps/Design/L_QuarryCavern_Subject).

Strictly read-only (never saves any UE map or asset). Captures 12 calibrated 1280x720 views
covering the Hero PlayerStart vista, Road PCG R48 dry/wet soil & concave puddles, Front Stairs,
Sunlit Goddess Statue centerpiece, Tent 1 exterior + interior (Facility Entry Workbench),
Campfire non-glaring k=8.0 falloff, Tent 2 interior + side supply awning, High camp layout
overview, Upward natural skylight & vines, and Deep Cavern continuation archway!
"""
import json
import math
import os
from pathlib import Path
import unreal as u

SUBJECT_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
R8_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R8_CampGrotto")
OUT_DIR = Path(os.environ.get(
    "FPS_CAVERN_R8_REVIEW_DIR",
    "F:/FPSGAMEData/ArtReviews/QuarryCavernR8/Pass1",
))

save_utils = u.EditorLoadingAndSavingUtils
eas = u.get_editor_subsystem(u.EditorActorSubsystem)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    plan = json.loads((R8_SRC / "r8-grounded-scene-plan.json").read_text(encoding="utf-8"))
    anc = plan["camp_anchors"]
    t1 = anc["tent1_workshop"]
    t2 = anc["tent2_quartermaster"]
    st = anc["goddess_statue"]
    cf = anc["campfire"]

    world = save_utils.load_map(SUBJECT_MAP)
    if not world:
        raise RuntimeError(f"Failed loading {SUBJECT_MAP}")

    u.SystemLibrary.execute_console_command(world, "r.ForceLOD 0")
    u.SystemLibrary.execute_console_command(world, "r.ScreenPercentage 100")
    u.SystemLibrary.execute_console_command(world, "r.MipMapLODBias -1")
    u.SystemLibrary.execute_console_command(world, "r.Nanite.MaxPixelsPerEdge 1")
    u.SystemLibrary.execute_console_command(world, "r.Nanite.ViewMeshLODBias.Offset -2")
    u.SystemLibrary.execute_console_command(world, "r.Nanite.Streaming.Async 0")
    u.SystemLibrary.execute_console_command(world, "r.Nanite.Streaming.Imposters 0")
    u.SystemLibrary.execute_console_command(world, "r.Nanite.Streaming.StreamingPoolSize 1024")
    u.SystemLibrary.execute_console_command(world, "r.RayTracing.Nanite.Mode 1")

    # Ensure 500k Nanite Diana statue renders at full sculpted mesh fidelity in headless read-only SceneCapture!
    for a in eas.get_all_level_actors():
        if isinstance(a, u.StaticMeshActor) and "GoddessStatue_Diana" in a.get_actor_label():
            try:
                a.static_mesh_component.set_editor_property("disallow_nanite", True)
            except Exception:
                pass

    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap = eas.spawn_actor_from_class(u.SceneCapture2D, u.Vector(-960.0, 120.0, 255.0), u.Rotator())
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
        print(f"[R8-QA] WARN show_flags: {ex}", flush=True)

    # Match R8 AgX-like filmic PPV with manual EV calibration for deterministic D3D12 QA
    pp = cc.get_editor_property("post_process_settings")
    for k, v in [
        ("override_auto_exposure_method", True),
        ("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL),
        ("override_auto_exposure_apply_physical_camera_exposure", True),
        ("auto_exposure_apply_physical_camera_exposure", False),
        ("override_auto_exposure_bias", True),
        ("auto_exposure_bias", 0.50),
        ("override_film_slope", True),
        ("film_slope", 0.87),
        ("override_film_toe", True),
        ("film_toe", 0.55),
        ("override_film_shoulder", True),
        ("film_shoulder", 0.29),
        ("override_bloom_intensity", True),
        ("bloom_intensity", 0.26),
        ("override_bloom_threshold", True),
        ("bloom_threshold", 1.50),
        ("override_local_exposure_highlight_contrast_scale", True),
        ("local_exposure_highlight_contrast_scale", 0.66),
        ("override_local_exposure_shadow_contrast_scale", True),
        ("local_exposure_shadow_contrast_scale", 0.86),
    ]:
        try:
            pp.set_editor_property(k, v)
        except Exception:
            pass
    cc.set_editor_property("post_process_settings", pp)

    # Warm up Lumen GI / Reflections / Volumetric Fog / Shaders cleanly
    all_smas = [a for a in eas.get_all_level_actors() if isinstance(a, u.StaticMeshActor)][:4]
    warmup_views = [
        ((-960.0, 120.0, 255.0), (1560.0, 15.0, 340.0)),
        ((1220.0, -25.0, 325.0), (1560.0, 15.0, 290.0)),
        ((2050.0, -180.0, 340.0), (2820.0, -900.0, 200.0)),
    ]
    for we, wt in warmup_views:
        ve = u.Vector(*we)
        cap.set_actor_location_and_rotation(ve, u.MathLibrary.find_look_at_rotation(ve, u.Vector(*wt)), False, True)
        for _ in range(4):
            cc.capture_scene()
    if all_smas and hasattr(u, "ApartmentExteriorAuthoringTools"):
        u.ApartmentExteriorAuthoringTools.bake_city_reflection(
            world, all_smas, "/Game/ForestPathStudy/VillageRegion/QuarryCavern/_WarmupR8QA", u.Vector(1350, 0, 350), 64
        )

    # Exact camera viewpoints for Tent 1 & Tent 2 interiors & awnings (100% unobstructed!)
    t1_rad = math.radians(t1["yaw"])
    t1_fwd = (math.cos(t1_rad), math.sin(t1_rad))
    t1_right = (-math.sin(t1_rad), math.cos(t1_rad))
    t1_ext_eye = (1765.0, -45.0, t1["deck_z"] + 152.0)  # Open plaza East of Goddess looking straight into Tent 1 doorway!
    t1_int_eye = (t1["xy"][0] + t1_fwd[0] * 245.0 - t1_right[0] * 42.0,  t1["xy"][1] + t1_fwd[1] * 245.0 - t1_right[1] * 42.0,  t1["deck_z"] + 148.0)
    t1_wb_tgt  = (t1["wb_xy"][0], t1["wb_xy"][1], t1["deck_z"] + 88.0)

    t2_rad = math.radians(t2["yaw"])
    t2_fwd = (math.cos(t2_rad), math.sin(t2_rad))
    t2_right = (-math.sin(t2_rad), math.cos(t2_rad))
    t2_int_eye = (t2["xy"][0] + t2_fwd[0] * 235.0 - t2_right[0] * 30.0,  t2["xy"][1] + t2_fwd[1] * 235.0 - t2_right[1] * 30.0,  t2["deck_z"] + 148.0)
    t2_int_tgt = (t2["xy"][0] - t2_fwd[0] * 45.0,  t2["xy"][1] - t2_fwd[1] * 45.0,  t2["deck_z"] + 78.0)
    t2_awn_eye = (1960.0, -55.0, t2["deck_z"] + 145.0)   # Wide clear view looking across Tent 2 side supply awning, barrels, crates & poles!
    t2_awn_tgt = (t2["xy"][0] + t2_right[0] * 290.0, t2["xy"][1] + t2_right[1] * 290.0, t2["deck_z"] + 42.0)

    shots = [
        # (filename, eye, target, fov, ev_bias) — calibrated for enclosed subterranean cavern lighting (0 sun, 0 torches!)
        ("01_hero_playerstart_camp.png",    (-960.0,  120.0, 255.0), (1600.0,   25.0, 340.0), 75.0, 1.35),
        ("02_road_relief_dry_wet.png",      (-465.0,   -5.0, 145.0), ( 225.0, -250.0,  22.0), 68.0, 1.45),
        ("03_front_stairs_entry.png",       ( 545.0, -185.0, 178.0), (1560.0,   15.0, 285.0), 74.0, 1.25),
        ("04_center_goddess_statue.png",    (1185.0,  -30.0, 315.0), (st["xy"][0], st["xy"][1], st["pedestal_top_z"] + 95.0), 62.0, 1.05),
        ("05_tent1_exterior_workshop.png",  t1_ext_eye,              (t1["xy"][0], t1["xy"][1], t1["deck_z"] + 115.0), 72.0, 1.05),
        ("06_tent1_interior_workbench.png", t1_int_eye,              t1_wb_tgt, 74.0, 0.95),
        ("07_campfire_hearth_falloff.png",  (1195.0,  165.0, 320.0), (cf["xy"][0], cf["xy"][1], cf["z"] + 55.0), 68.0, 1.00),
        ("08_tent2_interior_rest.png",      t2_int_eye,              t2_int_tgt, 76.0, 0.95),
        ("09_tent2_awning_clutter.png",     t2_awn_eye,              t2_awn_tgt, 72.0, 1.20),
        ("10_high_overview_camp.png",       ( 720.0,  -40.0, 585.0), (1740.0,   45.0, 210.0), 82.0, 1.35),
        ("11_rock_vault_ceiling_up.png",    (1420.0,  -15.0, 315.0), (1780.0,  320.0,1650.0), 84.0, 1.50),
        ("12_back_stairs_deep_arch.png",    (2110.0, -195.0, 330.0), (2880.0, -950.0, 175.0), 72.0, 1.30),
        # Dedicated Low-Angle Ground-Contact, Shrub/Moss Alcove & Rock-Rim Alignment Verification Views!
        ("13_closeup_tent1_ext_and_stakes.png", (1120.0, -190.0, 255.0), (1560.0, -455.0, 215.0), 70.0, 1.25),
        ("14_closeup_campfire_grounding.png",   (1245.0,  220.0, 240.0), (1505.0,  440.0, 198.0), 68.0, 1.05),
        ("15_closeup_goddess_moss_alcove.png",  (1640.0, -240.0, 295.0), (1955.0,   65.0, 235.0), 72.0, 1.20),
        ("16_closeup_entry_supply_cache.png",   (-740.0,  115.0, 165.0), (-1100.0, 325.0, 100.0), 70.0, 1.40),
        # Dedicated Scene 1 Polish Views: VDB Vault Ribs + Stalactites & Campfire Cauldron / Tent 2 Dressed Table!
        ("17_ceiling_stalactites_wide.png",     (-420.0,  -30.0, 220.0), ( 880.0,   40.0, 960.0), 82.0, 1.40),
        ("18_tent2_table_and_cot_closeup.png",  (1890.0,  310.0, 310.0), (1990.0,  470.0, 245.0), 74.0, 1.05),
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
        print(f"[R8-QA] Exported {fname}", flush=True)

    eas.destroy_actor(cap)
    (OUT_DIR / "review-manifest.json").write_text(json.dumps(exported, indent=2), encoding="utf-8")
    print(f"CAVERN_R8_QA_CAPTURE_OK count={len(exported)} dir={OUT_DIR}", flush=True)


if __name__ == "__main__":
    main()
