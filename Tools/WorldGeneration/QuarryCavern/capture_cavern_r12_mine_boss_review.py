"""Headless UE 5.8 D3D12 Read-Only 12-View Visual QA Capture for:
  Room 5 — Mine Boss Arena ("深核巨窟 · 断脉矿炉领主殿", R12_MineBossArena)
  inside /Game/GameMaps/Design/L_QuarryCavern_Subject.
"""
import json
import os
from pathlib import Path
import unreal as u

SUBJECT_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT_DIR = Path(os.environ.get(
    "FPS_CAVERN_R8_REVIEW_DIR",
    "F:/FPSGAMEData/ArtReviews/QuarryCavernR8/MineBoss_Pass1",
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
    cap = eas.spawn_actor_from_class(u.SceneCapture2D, u.Vector(5550.0, -13820.0, -240.0), u.Rotator())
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
        ("auto_exposure_bias", 1.30),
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

    # Warm up Lumen GI, shaders & proxies inside Room 5 Boss Arena
    all_smas = [a for a in eas.get_all_level_actors() if isinstance(a, u.StaticMeshActor)][:4]
    for we, wt in [
        ((5550.0, -13820.0, -240.0), (5550.0, -18400.0,  120.0)),
        ((4150.0, -14650.0,  720.0), (5850.0, -17850.0, -160.0)),
        ((5550.0, -17450.0, -210.0), (5550.0, -14000.0,   40.0)),
        ((6445.0, -18940.0, -205.0), (6445.0, -19560.0, -255.0)),
    ]:
        ve = u.Vector(*we)
        cap.set_actor_location_and_rotation(ve, u.MathLibrary.find_look_at_rotation(ve, u.Vector(*wt)), False, True)
        for _ in range(4):
            cc.capture_scene()
    if all_smas and hasattr(u, "ApartmentExteriorAuthoringTools"):
        u.ApartmentExteriorAuthoringTools.bake_city_reflection(
            world, all_smas, "/Game/ForestPathStudy/VillageRegion/QuarryCavern/_WarmupR12BossQA", u.Vector(5550.0, -16350.0, 220.0), 64
        )

    shots = [
        # 1) Hero FPS Entry Vista framed cleanly by the curved North Boss Threshold Arch (matches Concept Art #1!)
        ("01_hero_fps_north_arch.png",          (5550.0, -13440.0, -175.0), (5550.0, -18550.0,   60.0), 84.0, 1.30),
        # 2) Unobstructed Elevated 3/4 Panoramic Interior Overview (matches Concept Art #2!)
        ("02_elevated_34_overview.png",         (4780.0, -14320.0,  820.0), (5750.0, -17850.0, -160.0), 90.0, 1.32),
        # 3) Seamless North Seam: R11 DeepCore Portcullis looking straight down Timbered Approach Tunnel into Boss Hall!
        ("03_north_seam_approach_tunnel.png",   (5550.0, -12220.0, -185.0), (5550.0, -14250.0, -245.0), 76.0, 1.30),
        # 4) Spacious Ø26m Combat Core & Flush Forge-Stone Ring looking across SW/SE Cover Pillars!
        ("04_central_arena_forge_ring.png",     (5550.0, -14820.0, -235.0), (5550.0, -17800.0, -220.0), 86.0, 1.30),
        # 5) South Boss Dais (+36cm 3-step), 15.5m Fractured Sapphire Monolith, Trusses & 5.8m Crusher Wheel!
        ("05_south_dais_monolith_wheel.png",    (5550.0, -16750.0, -220.0), (5550.0, -18680.0,  160.0), 82.0, 1.30),
        # 6) South-East Locked Forged-Iron Reward Portcullis Gate & Warm Royal-Gold Treasure Beacon Cue!
        ("06_se_reward_portcullis_gate.png",    (6260.0, -17680.0, -220.0), (6445.0, -19520.0, -245.0), 70.0, 1.30),
        # 7) Inside Royal Stage-Boss Treasury Vault: Centered Ornate Gold Chest, Glowing Aura & South Arch (NO Portal!)
        ("07_vault_hero_gold_chest.png",        (6445.0, -18910.0, -205.0), (6445.0, -19560.0, -250.0), 78.0, 1.28),
        # 7b) Hero Close-Up of Royal Gold Boss Chest: 24K Gold Straps, Dome Rivets, Shield Lockplate, Sun-Gem & Rising Motes!
        ("07b_chest_gold_closeup.png",          (6365.0, -19260.0, -238.0), (6445.0, -19525.0, -262.0), 56.0, 1.26),
        # 7c) Vault Wall Inspection (NW Bulkhead & West Dado/Rib Seams — ZERO open monolith cavity!)
        ("07c_vault_walls_nw_west_seam.png",    (6685.0, -19680.0, -205.0), (6020.0, -19120.0, -205.0), 82.0, 1.30),
        # 7d) Vault Wall Inspection (East Dado/Ribs & North Inner Gate Arch Reveal looking back toward Portcullis!)
        ("07d_vault_walls_east_north_seam.png", (6120.0, -19720.0, -210.0), (6600.0, -18820.0, -190.0), 82.0, 1.30),
        # 7e) 3/4 Side Close-Up of Chest Gold Torus Ring Handles, 3-Tier Gold Pedestal & South Carved Sanctuary Niche!
        ("07e_chest_side_and_south_niche.png",  (6710.0, -19340.0, -230.0), (6410.0, -19680.0, -255.0), 68.0, 1.28),
        # 8) Cover Pillar Forensic Grounding & Ceiling-Lock Closeup (SW Pillar + Talus Collar + Perimeter Kiting Ring!)
        ("08_pillar_grounding_and_lane.png",    (5220.0, -16550.0, -245.0), (4320.0, -17420.0, -160.0), 78.0, 1.30),
        # 9) West Perimeter Retaining Curb, Recessed Seepage Water Moat & High Broken Cliff Timber Galleries!
        ("09_west_moat_and_high_gallery.png",   (4380.0, -15750.0,   60.0), (3220.0, -16450.0,   20.0), 88.0, 1.34),
        # 10) East Perimeter Retaining Curb, Seepage Water Moat & High Ruined Scaffolding!
        ("10_east_moat_and_high_gallery.png",   (6720.0, -15750.0,   60.0), (7880.0, -16450.0,   20.0), 88.0, 1.34),
        # 11) Upward 24.5m Colossal Karst Vault Ceiling, Stalactites, Pillar Capitals & Giant Dangling Chains!
        ("11_cathedral_vault_chains_stals.png", (5550.0, -15650.0, -180.0), (5550.0, -17400.0, 1450.0), 88.0, 1.34),
        # 12) Reverse Boss Perspective from Boss Dais looking North across Arena, Pillars, Bumper & Entry Arch!
        ("12_reverse_boss_pov_north.png",       (5550.0, -17820.0, -140.0), (5550.0, -14000.0, -120.0), 86.0, 1.30),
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
        print(f"[R12-QA] Exported {fname}", flush=True)

    eas.destroy_actor(cap)
    (OUT_DIR / "review-manifest.json").write_text(json.dumps(exported, indent=2), encoding="utf-8")
    print(f"CAVERN_R12_MINEBOSS_QA_CAPTURE_OK count={len(exported)} dir={OUT_DIR}", flush=True)


if __name__ == "__main__":
    main()
