"""Headless UE 5.8 D3D12 Read-Only 12-View Visual QA Capture for:
  Mine Room 02 V2 — "宽阔龙门绞车决战大厅" (Grand Wide-Span Hoist Gantry Arena, R11_MineRoom02)
  inside /Game/GameMaps/Design/L_QuarryCavern_Subject.
"""
import json
import os
from pathlib import Path
import unreal as u

SUBJECT_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT_DIR = Path(os.environ.get(
    "FPS_CAVERN_R8_REVIEW_DIR",
    "F:/FPSGAMEData/ArtReviews/QuarryCavernR8/Mine02_Pass1",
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
    u.SystemLibrary.execute_console_command(world, "r.Nanite.Streaming.Async 0")
    u.SystemLibrary.execute_console_command(world, "r.Nanite.Streaming.Imposters 0")
    u.SystemLibrary.execute_console_command(world, "r.Nanite.Streaming.StreamingPoolSize 1024")
    u.SystemLibrary.execute_console_command(world, "r.RayTracing.Nanite.Mode 1")

    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap = eas.spawn_actor_from_class(u.SceneCapture2D, u.Vector(5550.0, -8680.0, 170.0), u.Rotator())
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
    except Exception:
        pass

    pp = cc.get_editor_property("post_process_settings")
    for k, v in [
        ("override_auto_exposure_method", True),
        ("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL),
        ("override_auto_exposure_apply_physical_camera_exposure", True),
        ("auto_exposure_apply_physical_camera_exposure", False),
        ("override_auto_exposure_bias", True),
        ("auto_exposure_bias", 1.25),
        ("override_film_slope", True),
        ("film_slope", 0.88),
        ("override_film_toe", True),
        ("film_toe", 0.58),
        ("override_film_shoulder", True),
        ("film_shoulder", 0.28),
        ("override_bloom_intensity", True),
        ("bloom_intensity", 0.24),
        ("override_bloom_threshold", True),
        ("bloom_threshold", 1.45),
        ("override_vignette_intensity", True),
        ("vignette_intensity", 0.26),
        ("override_local_exposure_highlight_contrast_scale", True),
        ("local_exposure_highlight_contrast_scale", 0.64),
        ("override_local_exposure_shadow_contrast_scale", True),
        ("local_exposure_shadow_contrast_scale", 0.92),
    ]:
        try:
            pp.set_editor_property(k, v)
        except Exception:
            pass
    cc.set_editor_property("post_process_settings", pp)

    # Warm up Lumen GI, shaders & scene rendering proxies inside Mine Room 02
    all_smas = [a for a in eas.get_all_level_actors() if isinstance(a, u.StaticMeshActor)][:4]
    for we, wt in [
        ((5550.0, -8680.0, 170.0), (5550.0, -10650.0, 120.0)),
        ((4100.0, -9050.0, 750.0), (5850.0, -10850.0, -180.0)),
        ((5550.0, -11850.0, -180.0), (5550.0, -9600.0, 120.0)),
    ]:
        ve = u.Vector(*we)
        cap.set_actor_location_and_rotation(ve, u.MathLibrary.find_look_at_rotation(ve, u.Vector(*wt)), False, True)
        for _ in range(4):
            cc.capture_scene()
    if all_smas and hasattr(u, "ApartmentExteriorAuthoringTools"):
        u.ApartmentExteriorAuthoringTools.bake_city_reflection(
            world, all_smas, "/Game/ForestPathStudy/VillageRegion/QuarryCavern/_WarmupR11Mine02QA", u.Vector(5550.0, -10550.0, 120.0), 64
        )

    shots = [
        # 1) Exact V2 Hero FPS Entry View from North Terrace head of 7.0m Grand Stairs looking straight South!
        ("01_hero_fps_north_terrace.png",          (5550.0,  -8640.0,  172.0), (5550.0, -10850.0,  180.0), 82.0, 1.30),
        # 2) Elevated 3/4 Architectural Overview strictly inside open air (sdf < -140 cm -> ZERO VDB wall clip!)
        ("02_elevated_34_overview.png",            (4520.0,  -9220.0,  620.0), (5820.0, -10850.0, -160.0), 86.0, 1.30),
        # 3) Seamless North Handoff from Mine Room 01 South Gate straight down timbered North Drift!
        ("03_north_seam_drift_entry.png",          (5550.0,  -7050.0,  195.0), (5550.0,  -8750.0,  120.0), 74.0, 1.30),
        # 4) Standing on Uneven Central Arena Floor looking through 12m-wide Gantry Arch & Suspended Ore Cage!
        ("04_central_arena_under_gantry.png",      (5550.0,  -9720.0, -185.0), (5550.0, -10850.0,  260.0), 82.0, 1.30),
        # 5) West 5.2m Elevated Catwalk (Staggered DeckPlanks!) & Geared Double-Drum Hoist Winch + Haulage Chains!
        ("05_west_catwalk_and_winch.png",          (4040.0,  -9540.0,  178.0), (3640.0, -10660.0,  125.0), 78.0, 1.30),
        # 6) Flanking West Seepage Trench tucked cleanly under West Catwalk (proving dry undulating central arena!)
        ("06_west_sump_trench_under_catwalk.png",  (4560.0, -10050.0, -185.0), (3650.0, -10720.0, -335.0), 78.0, 1.32),
        # 7) East 5.4m Gentle Haulage Ramp (Staggered DeckPlanks!), Incline Tracks & Elevated Ore-Bin Hopper!
        ("07_east_ramp_and_ore_hopper.png",        (7120.0,  -8920.0,  175.0), (7350.0, -10520.0,  -40.0), 80.0, 1.30),
        # 8) Reverse Wide Combat Vista from South Plaza looking North: Ballast Berm, Dark Sleepers, Plinth Skirts!
        ("08_south_arena_to_north_terrace.png",    (5550.0, -12150.0, -165.0), (5550.0,  -9650.0,  160.0), 84.0, 1.30),
        # 9) South Deep Core Exit Timber Portal, Backlit Raised Portcullis & Dark Creosote Rails on Ballast!
        ("09_south_deepcore_portcullis.png",       (5550.0, -11650.0, -175.0), (5550.0, -12580.0, -195.0), 74.0, 1.30),
        # 10) Low Forensic Grounding Closeup: Uneven Pit Relief, Splayed Gantry Plinth + Talus Collar, Tipped Cart!
        ("10_gantry_pier_and_cover_grounding.png", (5180.0, -10280.0, -235.0), (4680.0, -10690.0, -315.0), 76.0, 1.30),
        # 11) Upward 18.5m Cathedral Vault: Twin 2.8m Iron Crown Sheaves, Ominous Dark Vault & Stalactites!
        ("11_vault_ceiling_sheaves_stalactites.png",(5550.0, -9550.0, -140.0), (5550.0, -10600.0, 1280.0), 86.0, 1.34),
        # 12) SW 4.8m Wide Timber Staircase & Quixel Barrel/Crate/Leaning-Sack Supply Cover Cluster!
        ("12_sw_stairs_and_supply_cluster.png",    (4960.0, -11120.0, -150.0), (4240.0, -11780.0, -210.0), 78.0, 1.30),
        # 13-15) Cross-Room 4-Room Horror Chiaroscuro Lighting & Dark Rail Sleeper Verification!
        ("13_scene1_camp_horror_lighting.png",     (-960.0,    120.0,  255.0), (1600.0,     25.0,  340.0), 75.0, 1.28),
        ("14_split_room_horror_lighting.png",      (4510.0,  -2450.0,  215.0), (6350.0,  -2450.0,  165.0), 82.0, 1.28),
        ("15_mine01_horror_and_dark_sleepers.png", (5550.0,  -4960.0,  192.0), (5550.0,  -6500.0,  155.0), 84.0, 1.28),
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
        print(f"[R11-QA] Exported {fname}", flush=True)

    eas.destroy_actor(cap)
    (OUT_DIR / "review-manifest.json").write_text(json.dumps(exported, indent=2), encoding="utf-8")
    print(f"CAVERN_R11_MINE02_QA_CAPTURE_OK count={len(exported)} dir={OUT_DIR}", flush=True)


if __name__ == "__main__":
    main()
