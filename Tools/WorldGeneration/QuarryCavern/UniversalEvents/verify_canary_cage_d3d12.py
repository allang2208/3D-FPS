"""Headless UE 5.8 D3D12 Visual QA + 1,000-Seed Pool Self-Test for Mine-Exclusive Event #7/8:
Mine Canary Cage (canaryCage · Gold Beacon · Scout/Recon Event).

  1) Runs UDungeonEventSystemTools.run_attribute_check_and_pool_self_test() -> verifies 7-event pool balance & 0 dup runs.
  2) Verifies permanent-Cook SM_DungeonEvent_CanaryCage + M_DungeonEvent_CanaryCage + M_DungeonEvent_CanaryEye.
  3) Loads L_QuarryCavern_Subject READ-ONLY, finds a seed where canaryCage spawns naturally in M1..M8.
  4) Captures 4 live D3D12 views (1280x720):
     - 01_Front_Hero_GoldBeacon (Gold beacon ON, full stand grounded on mine floor)
     - 02_FrontRight_34_BeaconOff (Gold beacon OFF, post-interaction clean material read)
     - 03_CloseUp_CanaryEyes_PBR (Close-up macro of the cage & glossy obsidian 3D canary eyes under live UE5 Lumen!)
     - 04_RearSide_GroundedCheck (Side/rear 3/4 verifying basalt plinth grounded & iron brackets)
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import unreal as u

CAVERN_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT_DIR = Path(r"F:\FPSGAMEData\ArtReviews\QuarryCavernR8\MineEvents_CanaryCage_Pass1")

lib = u.EditorAssetLibrary
lvl_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1) 1,000-seed 7-exclusive-event pool & attribute-check self-test
    selftest_raw = str(u.DungeonEventSystemTools.run_attribute_check_and_pool_self_test())
    selftest = json.loads(selftest_raw)
    print(f"[QA-SELFTEST] {selftest_raw}", flush=True)
    if not selftest.get("soft_bounds_ok") or not selftest.get("pool_ok"):
        raise RuntimeError(f"Self-test failed: {selftest_raw}")
    (OUT_DIR / "pool_selftest.json").write_text(json.dumps(selftest, indent=2), encoding="utf-8")

    # 2) Verify permanent-Cook assets load cleanly & finish all async texture/shader compilation
    loaded_mats = []
    for label, pkg in [
        ("SM_DungeonEvent_CanaryCage", "/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_CanaryCage"),
        ("M_DungeonEvent_CanaryCage", "/Game/Dungeons/UniversalEvents/MineEvents/Materials/M_DungeonEvent_CanaryCage"),
        ("M_DungeonEvent_CanaryEye", "/Game/Dungeons/UniversalEvents/MineEvents/Materials/M_DungeonEvent_CanaryEye"),
        ("T_CanaryCage_BC", "/Game/Dungeons/UniversalEvents/MineEvents/Textures/T_CanaryCage_BC"),
        ("T_CanaryCage_N", "/Game/Dungeons/UniversalEvents/MineEvents/Textures/T_CanaryCage_N"),
        ("T_CanaryCage_ORM", "/Game/Dungeons/UniversalEvents/MineEvents/Textures/T_CanaryCage_ORM"),
    ]:
        obj = lib.load_asset(pkg)
        if obj is None:
            raise RuntimeError(f"Missing required asset {label}: {pkg}")
        print(f"[QA-ASSET] {label} -> {obj.get_class().get_name()}", flush=True)
        if isinstance(obj, u.Material):
            loaded_mats.append(obj)

    sm = lib.load_asset("/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_CanaryCage")
    print(f"[QA-SM-MATS] slots={[str(sm.get_material(i).get_name()) if sm.get_material(i) else 'None' for i in range(len(sm.static_materials))]}", flush=True)

    # 3) Load Quarry Cavern READ-ONLY & find a seed spawning canaryCage naturally
    lvl_sub.load_level(CAVERN_MAP)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()

    gen = None
    for a in actor_sub.get_all_level_actors():
        if a.get_class().get_name() == "MineCavernDungeonGenerator":
            gen = a
            break
    if not gen:
        raise RuntimeError("MineCavernDungeonGenerator not found in L_QuarryCavern_Subject")

    target_node = None
    chosen_seed = None
    chosen_room = ""
    for seed in range(48232, 48280):
        if not bool(gen.generate_with_seed(seed)):
            continue
        for a in actor_sub.get_all_level_actors():
            if a.get_class().get_name() != "DungeonRandomEventNode":
                continue
            eid = str(a.get_editor_property("event_id"))
            if eid == "canaryCage":
                target_node = a
                chosen_seed = seed
                chosen_room = str(a.get_editor_property("room_code"))
                break
        if target_node is not None:
            break

    if not target_node:
        raise RuntimeError("No canaryCage spawned in seeds 48232..48279")
    print(f"[QA-SPAWN] Found canaryCage in Seed={chosen_seed} Room={chosen_room}", flush=True)

    # Synchronously finish ALL pending SM6 material shader & 2K texture builds before capturing!
    try:
        acm = u.AssetCompilingManager.get_asset_compiling_manager()
        print(f"[QA-COMPILE] Waiting for {acm.get_num_remaining_assets()} remaining compiling assets...", flush=True)
        acm.finish_all_compilation()
        print(f"[QA-COMPILE] Done! remaining={acm.get_num_remaining_assets()}", flush=True)
    except Exception as exc:
        print(f"[QA-COMPILE] AssetCompilingManager fallback: {exc}", flush=True)
        for m in loaded_mats:
            u.MaterialEditingLibrary.recompile_material(m)

    # 4) Configure D3D12 SceneCapture2D
    for cvar in (
        "r.Nanite 0",
        "r.ForceLOD 0",
        "r.TextureStreaming 0",
        "r.Streaming.FullyLoadUsedTextures 1",
        "r.ScreenPercentage 100",
        "r.MipMapLODBias -1",
    ):
        u.SystemLibrary.execute_console_command(world, cvar)

    all_smas = [a for a in actor_sub.get_all_level_actors() if isinstance(a, u.StaticMeshActor)][:4]
    if all_smas and hasattr(u, "ApartmentExteriorAuthoringTools"):
        warmup_pkg = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/_WarmupCanaryCageQA"
        u.ApartmentExteriorAuthoringTools.bake_city_reflection(
            world, all_smas, warmup_pkg, u.Vector(5550.0, -3700.0, 220.0), 64,
        )
        if lib.does_asset_exist(warmup_pkg):
            lib.delete_asset(warmup_pkg)

    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_act = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, 0, 200), u.Rotator(0, 0, 0))
    cap_act.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cap = cap_act.capture_component2d
    cap.set_editor_property("texture_target", rt)
    cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cap.set_editor_property("capture_every_frame", False)
    cap.set_editor_property("capture_on_movement", False)
    cap.set_editor_property("post_process_blend_weight", 1.0)
    try:
        cap.set_editor_property("always_persist_rendering_state", True)
        cap.set_editor_property("show_flag_settings", [
            u.EngineShowFlagsSetting("EyeAdaptation", True),
            u.EngineShowFlagsSetting("LocalExposure", True),
            u.EngineShowFlagsSetting("VolumetricFog", True),
            u.EngineShowFlagsSetting("LumenReflections", True),
            u.EngineShowFlagsSetting("LumenGlobalIllumination", True),
            u.EngineShowFlagsSetting("NaniteMeshes", False),
            u.EngineShowFlagsSetting("Particles", True),
            u.EngineShowFlagsSetting("Niagara", True),
        ])
    except Exception:
        pass

    pp = cap.get_editor_property("post_process_settings")
    for k, v in [
        ("override_auto_exposure_method", True),
        ("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL),
        ("override_auto_exposure_apply_physical_camera_exposure", True),
        ("auto_exposure_apply_physical_camera_exposure", False),
        ("override_auto_exposure_bias", True),
        ("auto_exposure_bias", 1.35),
        ("override_film_slope", True), ("film_slope", 0.88),
        ("override_film_toe", True), ("film_toe", 0.58),
        ("override_film_shoulder", True), ("film_shoulder", 0.28),
        ("override_bloom_intensity", True), ("bloom_intensity", 0.24),
        ("override_bloom_threshold", True), ("bloom_threshold", 1.45),
    ]:
        try:
            pp.set_editor_property(k, v)
        except Exception:
            pass
    cap.set_editor_property("post_process_settings", pp)

    def offset_cam(loc, yaw, fwd_cm, right_cm, z_cm):
        rad = math.radians(yaw)
        fx, fy = math.cos(rad), math.sin(rad)
        rx, ry = -fy, fx
        return u.Vector(loc.x + fx * fwd_cm + rx * right_cm, loc.y + fy * fwd_cm + ry * right_cm, loc.z + z_cm)

    def shoot(tag: str, eye: u.Vector, tgt: u.Vector, fov: float = 60.0):
        cap.fov_angle = fov
        rot = u.MathLibrary.find_look_at_rotation(eye, tgt)
        cap_act.set_actor_location_and_rotation(eye, rot, False, True)
        cap.capture_scene()
        cap.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), f"{tag}.png")
        print(f"[QA-SHOT] Saved {tag}.png", flush=True)

    loc = target_node.get_actor_location()
    yaw = float(target_node.get_actor_rotation().yaw)

    # View 1: Front FPS Hero — Gold Beacon ON, full 156cm stand grounded on mine floor
    target_node.set_beacon_active(True)
    shoot("01_Front_Hero_GoldBeacon", offset_cam(loc, yaw, 245.0, -32.0, 128.0), loc + u.Vector(0, 0, 78.0), 60.0)

    # View 2: Front-Right 3/4 — Gold Beacon OFF (post-interaction clean PBR read)
    target_node.set_beacon_active(False)
    shoot("02_FrontRight_34_BeaconOff", offset_cam(loc, yaw, 200.0, 130.0, 122.0), loc + u.Vector(0, 0, 78.0), 58.0)

    # View 3: Close-up Macro — Unobstructed front-right 3/4 between brass bars onto canary head, beak & glossy obsidian 3D eye
    canary_head = offset_cam(loc, yaw, 21.0, 0.0, 94.0)
    shoot("03_CloseUp_CanaryEyes_PBR", offset_cam(loc, yaw, 69.0, 35.0, 101.5), canary_head, 36.0)

    # View 4: Side/Rear 3/4 — Basalt plinth grounded & iron-strapped oak stand back
    shoot("04_RearSide_GroundedCheck", offset_cam(loc, yaw, -185.0, 145.0, 118.0), loc + u.Vector(0, 0, 72.0), 60.0)

    print(f"[QA-DONE] Seed={chosen_seed} Room={chosen_room} all 4 D3D12 shots saved to {OUT_DIR}", flush=True)


if __name__ == "__main__":
    main()
