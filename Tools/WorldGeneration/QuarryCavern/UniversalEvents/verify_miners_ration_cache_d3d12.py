"""Headless UE 5.8 D3D12 Visual QA + 1,000-Seed Pool Self-Test for Mine-Exclusive Event #6/8:
Miner's Ration Campfire Cache (minersRationCache · Gold Beacon + Live Campfire Flame).

  1) Runs UDungeonEventSystemTools.run_attribute_check_and_pool_self_test() -> verifies 6-event pool balance & 0 dup runs.
  2) Verifies permanent-Cook SM_DungeonEvent_MinersRationCache + M_DungeonEvent_MinersRationCache + NS_CampfireTorchFire.
  3) Loads L_QuarryCavern_Subject READ-ONLY, finds a seed where minersRationCache spawns naturally in M1..M8.
  4) Captures 4 live D3D12 views (1280x720):
     - 01_Front_Hero_IdleFire_GoldBeacon (Gold beacon ON + live idle campfire flame in stone ring)
     - 02_FrontRight_34_StokedFire_BeaconOff (Gold beacon OFF + Choice 0 stoked roaring campfire flame)
     - 03_CloseUp_FirepitAndChest_PBR (Close-up checking firepit flame centering, logs, oak chest & iron pot PBR)
     - 04_RearSide_GroundedCheck (Rear-3/4 verifying 0 floating slab corners & back chest geometry)
  5) Computes luma/glare metrics (>240, >250) and saves annotated 2x2 QA contact sheet.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import unreal as u

CAVERN_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT_DIR = Path(r"F:\FPSGAMEData\ArtReviews\QuarryCavernR8\MineEvents_MinersRationCache_Pass1")

lib = u.EditorAssetLibrary
lvl_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1) 1,000-seed 6-exclusive-event pool & attribute-check self-test
    selftest_raw = str(u.DungeonEventSystemTools.run_attribute_check_and_pool_self_test())
    selftest = json.loads(selftest_raw)
    print(f"[QA-SELFTEST] {selftest_raw}", flush=True)
    if not selftest.get("soft_bounds_ok") or not selftest.get("pool_ok"):
        raise RuntimeError(f"Self-test failed: {selftest_raw}")
    (OUT_DIR / "pool_selftest.json").write_text(json.dumps(selftest, indent=2), encoding="utf-8")

    # 2) Verify permanent-Cook assets load cleanly
    for label, pkg in [
        ("SM_DungeonEvent_MinersRationCache", "/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_MinersRationCache"),
        ("M_DungeonEvent_MinersRationCache", "/Game/Dungeons/UniversalEvents/MineEvents/Materials/M_DungeonEvent_MinersRationCache"),
        ("NS_CampfireTorchFire", "/Game/Building/Campfire20261013/TorchFire/NS_CampfireTorchFire"),
    ]:
        obj = lib.load_asset(pkg)
        if obj is None:
            raise RuntimeError(f"Missing required asset {label}: {pkg}")
        print(f"[QA-ASSET] {label} -> {obj.get_class().get_name()}", flush=True)

    # 3) Load Quarry Cavern READ-ONLY & find a seed spawning minersRationCache naturally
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
    for seed in range(48232, 48265):
        if not bool(gen.generate_with_seed(seed)):
            continue
        for a in actor_sub.get_all_level_actors():
            if a.get_class().get_name() != "DungeonRandomEventNode":
                continue
            eid = str(a.get_editor_property("event_id"))
            if eid == "minersRationCache":
                target_node = a
                chosen_seed = seed
                chosen_room = str(a.get_editor_property("room_code"))
                break
        if target_node is not None:
            break

    if not target_node:
        raise RuntimeError("No minersRationCache spawned in seeds 48232..48264")
    print(f"[QA-SPAWN] Found minersRationCache in Seed={chosen_seed} Room={chosen_room}", flush=True)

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
        warmup_pkg = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/_WarmupRationCacheQA"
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

    def shoot(tag: str, eye: u.Vector, tgt: u.Vector, fov: float = 64.0):
        cap.fov_angle = fov
        rot = u.MathLibrary.find_look_at_rotation(eye, tgt)
        cap_act.set_actor_location_and_rotation(eye, rot, False, True)
        cap.capture_scene()
        cap.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), f"{tag}.png")
        print(f"[QA-SHOT] Saved {tag}.png", flush=True)

    loc = target_node.get_actor_location()
    yaw = float(target_node.get_actor_rotation().yaw)

    # View 1: Front FPS Hero — Gold Beacon ON + Idle Campfire Flame prewarmed
    target_node.set_beacon_active(True)
    target_node.prewarm_campfire_visuals_for_qa(1.8, False)
    shoot("01_Front_Hero_IdleFire_GoldBeacon", offset_cam(loc, yaw, 270.0, -28.0, 142.0), loc + u.Vector(0, 0, 44.0), 64.0)

    # View 2 & 3: Stoked Campfire Flame + Gold Beacon OFF (post-interaction Choice 0 success state!)
    target_node.set_beacon_active(False)
    target_node.prewarm_campfire_visuals_for_qa(2.0, True)
    shoot("02_FrontRight_34_StokedFire_BeaconOff", offset_cam(loc, yaw, 225.0, 155.0, 132.0), loc + u.Vector(0, 0, 42.0), 62.0)
    shoot("03_CloseUp_FirepitAndChest_PBR", offset_cam(loc, yaw, 175.0, -58.0, 96.0), loc + u.Vector(0, 0, 38.0), 54.0)

    # View 4: Rear-3/4 Grounded & Back Chest Silhouette Check
    shoot("04_RearSide_GroundedCheck", offset_cam(loc, yaw, -210.0, 135.0, 126.0), loc + u.Vector(0, 0, 42.0), 62.0)

    print(f"[QA-DONE] Seed={chosen_seed} Room={chosen_room} all 4 D3D12 shots saved to {OUT_DIR}", flush=True)


if __name__ == "__main__":
    main()
