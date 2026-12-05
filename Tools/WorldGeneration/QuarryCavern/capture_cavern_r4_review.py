"""Read-only 10-view D3D12 GPU offscreen visual self-inspection for Quarry Cavern R4
(/Game/GameMaps/Design/L_QuarryCavern_Subject).

Never modifies or saves any map. Captures 10 brutally honest angles (hero vista, causeway/water,
front stairs closeup, island sanctuary closeup, rock material closeup, upward skylight & vines,
back stairs & deep archway, right quarry shoal, entry camp/backwall, high cathedral overview)
to F:/FPSGAMEData/ArtReviews/QuarryCavernR4/<pass>/ so every visual/grounding/material defect
can be audited directly before user handoff.
"""
import json
import os
from pathlib import Path
import unreal as u

SUBJECT_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT_DIR = Path(os.environ.get(
    "FPS_CAVERN_R4_REVIEW_DIR",
    "F:/FPSGAMEData/ArtReviews/QuarryCavernR4/Pass1",
))

save_utils = u.EditorLoadingAndSavingUtils
eas = u.get_editor_subsystem(u.EditorActorSubsystem)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    world = save_utils.load_map(SUBJECT_MAP)
    if not world:
        raise RuntimeError(f"Failed loading {SUBJECT_MAP}")

    # Full quality rendering (keep Nanite ON so we inspect the real runtime look!)
    u.SystemLibrary.execute_console_command(world, "r.ForceLOD 0")
    u.SystemLibrary.execute_console_command(world, "r.ScreenPercentage 100")
    u.SystemLibrary.execute_console_command(world, "r.MipMapLODBias -1")

    # Configure SceneCapture2D matching the map's own realistic lighting & exposure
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
        ])
    except Exception as ex:
        print(f"[R4-QA] WARN show_flags: {ex}", flush=True)

    pp = cc.get_editor_property("post_process_settings")
    for k, v in [
        ("override_auto_exposure_method", True),
        ("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL),
        ("override_auto_exposure_apply_physical_camera_exposure", True),
        ("auto_exposure_apply_physical_camera_exposure", False),
        ("override_auto_exposure_bias", True),
        ("auto_exposure_bias", 0.55),
        ("override_film_slope", True),
        ("film_slope", 0.86),
        ("override_film_toe", True),
        ("film_toe", 0.54),
        ("override_film_shoulder", True),
        ("film_shoulder", 0.30),
        ("override_bloom_intensity", True),
        ("bloom_intensity", 0.30),
        ("override_bloom_threshold", True),
        ("bloom_threshold", 1.08),
    ]:
        try:
            pp.set_editor_property(k, v)
        except Exception:
            pass
    cc.set_editor_property("post_process_settings", pp)

    # Warm up Lumen / shaders / textures cleanly before shooting
    all_smas = [a for a in eas.get_all_level_actors() if isinstance(a, u.StaticMeshActor)][:4]
    warmup_views = [
        ((-960.0, 120.0, 255.0), (1465.0, 35.0, 380.0)),
        ((1190.0, -25.0, 345.0), (1535.0, 75.0, 295.0)),
        ((1790.0, -85.0, 345.0), (2580.0, -860.0, 220.0)),
    ]
    for we, wt in warmup_views:
        ve = u.Vector(*we)
        cap.set_actor_location_and_rotation(ve, u.MathLibrary.find_look_at_rotation(ve, u.Vector(*wt)), False, True)
        for _ in range(4):
            cc.capture_scene()
    if all_smas and hasattr(u, "ApartmentExteriorAuthoringTools"):
        u.ApartmentExteriorAuthoringTools.bake_city_reflection(
            world, all_smas, "/Game/ForestPathStudy/VillageRegion/QuarryCavern/_WarmupR4QA", u.Vector(1200, 0, 350), 64
        )

    shots = [
        ("01_hero_playerstart.png",        (-960.0,  120.0, 255.0), (1465.0,   35.0, 380.0), 74.0, 0.55),
        ("02_causeway_and_water.png",      (-120.0, -210.0, 195.0), (1250.0,  -30.0, 175.0), 76.0, 0.55),
        ("03_front_stairs_closeup.png",    ( 590.0, -175.0, 175.0), (1080.0,  -35.0, 140.0), 68.0, 0.55),
        ("04_island_sanctuary_closeup.png",(1175.0,  -35.0, 345.0), (1535.0,   95.0, 275.0), 76.0, 0.40),
        ("05_rock_material_closeup.png",   (1120.0,  420.0, 220.0), (1680.0,  980.0, 220.0), 58.0, 0.55),
        ("06_skylight_and_vines_up.png",   (1340.0,  -60.0, 325.0), (1740.0,  720.0,1460.0), 84.0, 0.35),
        ("07_back_stairs_deep_arch.png",   (1940.0, -255.0, 265.0), (2620.0, -880.0, 200.0), 74.0, 0.70),
        ("08_right_shoal_props.png",       (  60.0,  475.0, 190.0), ( 510.0,  565.0,  80.0), 66.0, 0.65),
        ("09_entry_camp_backwall.png",     (-660.0,   55.0, 215.0), (-1150.0, 210.0, 160.0), 76.0, 0.75),
        ("10_high_overview_cathedral.png", (-520.0, -760.0, 780.0), (1440.0,  110.0, 150.0), 86.0, 0.55),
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
        print(f"[R4-QA] Exported {fname}", flush=True)

    eas.destroy_actor(cap)
    (OUT_DIR / "review-manifest.json").write_text(json.dumps(exported, indent=2), encoding="utf-8")
    print(f"CAVERN_R4_QA_CAPTURE_OK count={len(exported)} dir={OUT_DIR}", flush=True)


if __name__ == "__main__":
    main()
