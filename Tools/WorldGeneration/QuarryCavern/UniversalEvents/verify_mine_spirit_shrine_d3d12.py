"""Headless UE 5.8 D3D12 Visual QA + 1,000-Seed 8-Event Pool Self-Test for Mine-Exclusive Event #8/8:
Mine Spirit Offering Shrine (mineSpiritShrine · Gold Beacon · Carried-Item Payment Event + Torch Brazier Ignition).

  1) Runs UDungeonEventSystemTools.run_attribute_check_and_pool_self_test() -> verifies FULL 8-event pool balance & 0 dup runs!
  2) Verifies permanent-Cook SM_DungeonEvent_MineSpiritShrine + M_DungeonEvent_MineSpiritShrine + T_MineSpiritShrine_{BC,N,ORM}.
  3) Loads L_QuarryCavern_Subject READ-ONLY, finds a seed where mineSpiritShrine spawns naturally in M1..M8.
  4) Synchronously compiles SM6 shaders before capturing 4 live D3D12 views (1280x720):
     - 01_Front_Hero_Unlit_GoldBeacon (Gold beacon ON, cold charcoal brazier before offering)
     - 02_FrontRight_34_TorchBrazierLit_BeaconOff (Post torch-offering: Gold beacon OFF + live 3D fire ignited inside iron brazier!)
     - 03_CloseUp_StatueAndLitBrazier_PBR (Close-up checking elevated bronze miner statue + 3 vessels + centered 3D brazier flame!)
     - 04_RearSide_GroundedCheck (Rear-3/4 verifying stacked masonry back wall, iron straps & 0 floating plinth corners)
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import unreal as u

CAVERN_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT_DIR = Path(r"F:\FPSGAMEData\ArtReviews\QuarryCavernR8\MineEvents_MineSpiritShrine_Pass1")

lib = u.EditorAssetLibrary
lvl_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1) 1,000-seed FULL 8-exclusive-event pool & attribute-check self-test
    selftest_raw = str(u.DungeonEventSystemTools.run_attribute_check_and_pool_self_test())
    selftest = json.loads(selftest_raw)
    print(f"[QA-SELFTEST] {selftest_raw}", flush=True)
    if not selftest.get("soft_bounds_ok") or not selftest.get("pool_ok"):
        raise RuntimeError(f"Self-test failed: {selftest_raw}")
    (OUT_DIR / "pool_selftest.json").write_text(json.dumps(selftest, indent=2), encoding="utf-8")

    # 2) Verify permanent-Cook assets load cleanly
    loaded_mats = []
    for label, pkg in [
        ("SM_DungeonEvent_MineSpiritShrine", "/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_MineSpiritShrine"),
        ("M_DungeonEvent_MineSpiritShrine", "/Game/Dungeons/UniversalEvents/MineEvents/Materials/M_DungeonEvent_MineSpiritShrine"),
        ("T_MineSpiritShrine_BC", "/Game/Dungeons/UniversalEvents/MineEvents/Textures/T_MineSpiritShrine_BC"),
        ("T_MineSpiritShrine_N", "/Game/Dungeons/UniversalEvents/MineEvents/Textures/T_MineSpiritShrine_N"),
        ("T_MineSpiritShrine_ORM", "/Game/Dungeons/UniversalEvents/MineEvents/Textures/T_MineSpiritShrine_ORM"),
        ("SM_HearthFlameVolume", "/Game/Weapons/WoodenTorch20261122/WindResponseR10/SM_HearthFlameVolume"),
    ]:
        obj = lib.load_asset(pkg)
        if obj is None:
            raise RuntimeError(f"Missing required asset {label}: {pkg}")
        print(f"[QA-ASSET] {label} -> {obj.get_class().get_name()}", flush=True)
        if isinstance(obj, u.Material):
            loaded_mats.append(obj)
        if label == "SM_HearthFlameVolume":
            fb = obj.get_bounding_box()
            fmat = obj.get_material(0)
            print(f"[QA-FLAME-MESH] bounds=({fb.min.x:.1f}..{fb.max.x:.1f}, {fb.min.y:.1f}..{fb.max.y:.1f}, {fb.min.z:.1f}..{fb.max.z:.1f}) mat={fmat.get_path_name() if fmat else None}", flush=True)
            if isinstance(fmat, u.Material):
                loaded_mats.append(fmat)
            elif isinstance(fmat, u.MaterialInstance):
                parent = fmat.get_base_material()
                if isinstance(parent, u.Material):
                    loaded_mats.append(parent)

    # 3) Load Quarry Cavern READ-ONLY & find a seed spawning mineSpiritShrine naturally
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
    for seed in range(48232, 48290):
        if not bool(gen.generate_with_seed(seed)):
            continue
        for a in actor_sub.get_all_level_actors():
            if a.get_class().get_name() != "DungeonRandomEventNode":
                continue
            eid = str(a.get_editor_property("event_id"))
            if eid == "mineSpiritShrine":
                target_node = a
                chosen_seed = seed
                chosen_room = str(a.get_editor_property("room_code"))
                break
        if target_node is not None:
            break

    if not target_node:
        raise RuntimeError("No mineSpiritShrine spawned in seeds 48232..48289")
    print(f"[QA-SPAWN] Found mineSpiritShrine in Seed={chosen_seed} Room={chosen_room}", flush=True)

    # Pre-ignite once BEFORE warmup so SM_HearthFlameVolume + M_HearthFlameVolume + NS_CampfireTorchFire are 100% compiled & resident!
    target_node.prewarm_shrine_brazier_for_qa(1.8, True)
    for comp in target_node.get_components_by_class(u.StaticMeshComponent):
        if "FlameVol" in comp.get_name():
            print(f"[QA-FLAME-COMP] {comp.get_name()} rel={comp.get_editor_property('relative_location')} scale={comp.get_editor_property('relative_scale3d')} vis={comp.is_visible()} world={comp.get_world_location()}", flush=True)

    # Synchronously compile SM6 shaders so capture never renders fallback WorldGrid grey!
    for m in loaded_mats:
        u.MaterialEditingLibrary.recompile_material(m)
    print("[QA-COMPILE] Recompiled shrine & flame SM6 shaders synchronously.", flush=True)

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
        warmup_pkg = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/_WarmupShrineQA"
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

    # View 1: Front FPS Hero — Gold Beacon ON, cold charcoal brazier before offering
    target_node.set_beacon_active(True)
    target_node.prewarm_shrine_brazier_for_qa(0.0, False)
    shoot("01_Front_Hero_Unlit_GoldBeacon", offset_cam(loc, yaw, 265.0, -24.0, 138.0), loc + u.Vector(0, 0, 94.0), 60.0)

    # View 2 & 3: Post torch-offering — Gold Beacon OFF + live 3D fire ignited inside right iron brazier!
    target_node.set_beacon_active(False)
    target_node.prewarm_shrine_brazier_for_qa(1.8, True)
    shoot("02_FrontRight_34_TorchBrazierLit_BeaconOff", offset_cam(loc, yaw, 225.0, 128.0, 132.0), loc + u.Vector(0, 0, 96.0), 58.0)
    shoot("03_CloseUp_StatueAndLitBrazier_PBR", offset_cam(loc, yaw, 148.0, -32.0, 118.0), loc + u.Vector(0, 0, 108.0), 54.0)

    # View 4: Side/Rear 3/4 — Stacked masonry back wall & 0 floating plinth corners
    shoot("04_RearSide_GroundedCheck", offset_cam(loc, yaw, -205.0, 140.0, 126.0), loc + u.Vector(0, 0, 90.0), 60.0)

    print(f"[QA-DONE] Seed={chosen_seed} Room={chosen_room} all 4 D3D12 shots saved to {OUT_DIR}", flush=True)


if __name__ == "__main__":
    main()
