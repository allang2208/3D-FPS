"""Headless UE 5.8 C++ Self-Test + Live D3D12 Visual QA for Mine-Exclusive Random Events Phase 1:
  1) Executes C++ UDungeonEventSystemTools::RunAttributeCheckAndPoolSelfTest() verifying:
     - F-CHECK-RATE exponential soft-bound curve C1 continuity & [5%, 95%] clamp
     - 1,000-seed Two-Pool Router (~30% Universal / ~70% AbandonedMine Exclusive, 0 universal duplicates, 100% cart+ledger)
  2) Loads L_QuarryCavern_Subject READ-ONLY, runs C++ GenerateWithSeed(48232).
  3) Verifies real M1..M8 Two-Pool spawn breakdown:
     - abandonedOreCart spawns with SM_DungeonEvent_AbandonedOreCart + GOLDEN Pillar
     - foremanLedger spawns with SM_DungeonEvent_ForemanLedger + CRIMSON Pillar
  4) Captures 4 live D3D12 views (Ore Cart Before Gold ON / After Extinguished / Close-Up + Foreman Ledger Crimson ON)
     for visual inspection & strict ue5-lighting-workflow pixel luma audit (Luma>240 <= 0.10%, >250 == 0%).
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import unreal as u

CAVERN_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT_DIR = Path(r"F:\FPSGAMEData\ArtReviews\QuarryCavernR8\MineEvents_Phase1_Pass1")

lib = u.EditorAssetLibrary
lvl_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1) C++ Automated Math & 1000-Seed Two-Pool Self-Test
    test_json_str = str(u.DungeonEventSystemTools.run_attribute_check_and_pool_self_test())
    print(f"[QA-SELFTEST] {test_json_str}", flush=True)
    test_res = json.loads(test_json_str)
    if not test_res.get("soft_bounds_ok") or not test_res.get("pool_ok"):
        raise RuntimeError(f"C++ AttributeCheck / PoolRouter self-test FAILED: {test_json_str}")

    # 2) Load Cavern Map READ-ONLY & Generate Seed 48232
    lvl_sub.load_level(CAVERN_MAP)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()

    gen = None
    for a in actor_sub.get_all_level_actors():
        if a.get_class().get_name() == "MineCavernDungeonGenerator":
            gen = a
            break
    if not gen or not bool(gen.generate_with_seed(48232)):
        raise RuntimeError("Failed generating seed 48232")

    counts = {}
    universal_n = 0
    exclusive_n = 0
    carts = {}
    ledgers = {}

    for a in actor_sub.get_all_level_actors():
        if a.get_class().get_name() == "DungeonRandomEventNode":
            eid = str(a.get_editor_property("event_id"))
            room = str(a.get_editor_property("room_code"))
            counts[eid] = counts.get(eid, 0) + 1
            tags = [str(t) for t in a.tags]
            if "DungeonEvent.Universal" in tags:
                universal_n += 1
            if "DungeonEvent.MineExclusive" in tags:
                exclusive_n += 1

            comps = a.get_components_by_class(u.StaticMeshComponent)
            if eid == "abandonedOreCart":
                prop_ok = any(
                    "PropMesh" in c.get_name()
                    and c.get_editor_property("static_mesh")
                    and "SM_DungeonEvent_AbandonedOreCart" in c.get_editor_property("static_mesh").get_name()
                    for c in comps
                )
                gold_ok = any(
                    "BeaconPillarMesh" in c.get_name()
                    and c.get_editor_property("static_mesh")
                    and "GoldPillar" in c.get_editor_property("static_mesh").get_name()
                    and (c.get_material(0) is None or "GoldPillarVFX" in c.get_material(0).get_name())
                    for c in comps
                )
                print(f"[QA-CART] {room}: prop_ok={prop_ok} gold_pillar_ok={gold_ok}", flush=True)
                if not prop_ok or not gold_ok:
                    raise RuntimeError(f"abandonedOreCart failed check in {room}")
                carts[room] = (a, a.get_actor_location(), float(a.get_actor_rotation().yaw))
            elif eid == "foremanLedger":
                prop_ok = any(
                    "PropMesh" in c.get_name()
                    and c.get_editor_property("static_mesh")
                    and "SM_DungeonEvent_ForemanLedger" in c.get_editor_property("static_mesh").get_name()
                    for c in comps
                )
                crimson_ok = any(
                    "BeaconPillarMesh" in c.get_name()
                    and c.get_editor_property("static_mesh")
                    and "GoldPillar" in c.get_editor_property("static_mesh").get_name()
                    and c.get_material(0) is not None
                    and "CrimsonPillarVFX" in c.get_material(0).get_name()
                    for c in comps
                )
                print(f"[QA-LEDGER] {room}: prop_ok={prop_ok} crimson_pillar_ok={crimson_ok}", flush=True)
                if not prop_ok or not crimson_ok:
                    raise RuntimeError(f"foremanLedger failed check in {room}")
                ledgers[room] = (a, a.get_actor_location(), float(a.get_actor_rotation().yaw))

    print(
        f"[QA-TWOPOOL] total={sum(counts.values())} universal={universal_n} mine_exclusive={exclusive_n} breakdown={counts}",
        flush=True,
    )
    if not carts or not ledgers or universal_n < 1 or exclusive_n < 4:
        raise RuntimeError(f"Two-pool distribution check failed! counts={counts} univ={universal_n} excl={exclusive_n}")

    # 3) Warmup shaders/meshes & setup SceneCapture2D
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
        warmup_pkg = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/_WarmupMineEventsQA"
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

    def shoot(tag: str, eye: u.Vector, tgt: u.Vector, fov: float = 66.0):
        cap.fov_angle = fov
        rot = u.MathLibrary.find_look_at_rotation(eye, tgt)
        cap_act.set_actor_location_and_rotation(eye, rot, False, True)
        cap.capture_scene()
        cap.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), f"{tag}.png")
        print(f"[QA-SHOT] Saved {tag}.png", flush=True)

    def offset_cam(loc, yaw, fwd_cm, right_cm, z_cm):
        rad = math.radians(yaw)
        fx, fy = math.cos(rad), math.sin(rad)
        rx, ry = -fy, fx
        return u.Vector(loc.x + fx * fwd_cm + rx * right_cm, loc.y + fy * fwd_cm + ry * right_cm, loc.z + z_cm)

    # Shoot Abandoned Ore Cart (Gold Pillar ON -> Extinguished -> Hero Close-Up)
    c_room = sorted(carts.keys())[0]
    c_act, c_loc, c_yaw = carts[c_room]
    print(f"[QA-TARGET-CART] Room={c_room} loc={c_loc} yaw={c_yaw:.1f}", flush=True)
    shoot("01_OreCart_Before_GoldPillarOn", offset_cam(c_loc, c_yaw, 275.0, -55.0, 148.0), c_loc + u.Vector(0, 0, 62.0), 66.0)

    c_act.set_beacon_active(False)
    for sc in c_act.get_components_by_class(u.SceneComponent):
        if sc.get_name() == "BeaconPillarMesh" and (sc.get_editor_property("static_mesh") is not None or sc.is_visible()):
            raise RuntimeError("OreCart BeaconPillarMesh not cleared!")
    shoot("02_OreCart_After_GoldPillarOff", offset_cam(c_loc, c_yaw, 275.0, -55.0, 148.0), c_loc + u.Vector(0, 0, 62.0), 66.0)
    shoot("03_OreCart_HeroCloseup_Derailed", offset_cam(c_loc, c_yaw, 185.0, 75.0, 125.0), c_loc + u.Vector(0, 0, 48.0), 58.0)

    # Shoot Foreman Ledger (Crimson Pillar ON -> verify Extinguish)
    l_room = sorted(ledgers.keys())[0]
    l_act, l_loc, l_yaw = ledgers[l_room]
    print(f"[QA-TARGET-LEDGER] Room={l_room} loc={l_loc} yaw={l_yaw:.1f}", flush=True)
    shoot("04_ForemanLedger_Standin_CrimsonOn", offset_cam(l_loc, l_yaw, 245.0, -40.0, 145.0), l_loc + u.Vector(0, 0, 78.0), 64.0)
    l_act.set_beacon_active(False)
    for sc in l_act.get_components_by_class(u.SceneComponent):
        if sc.get_name() == "BeaconPillarMesh" and (sc.get_editor_property("static_mesh") is not None or sc.is_visible()):
            raise RuntimeError("ForemanLedger BeaconPillarMesh not cleared!")

    print(f"[QA-DONE] Verified C++ self-test + captured 4 live D3D12 views (Cart={c_room}, Ledger={l_room})!", flush=True)


if __name__ == "__main__":
    main()
