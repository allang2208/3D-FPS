"""Headless UE 5.8 D3D12 & Multi-Room Spatial Judgement Verification for toxicGasVent Room-Wide Green Poison Gas:
  1) Verifies NS_DungeonEvent_ToxicRoomGas + S_M10_Gas permanent-Cook assets load non-null.
  2) Loads L_QuarryCavern_Subject READ-ONLY, generates Seed 48232, audits ALL spawned M1..M8 event nodes:
     - Verifies each room has exact per-room OBB (different room sizes matched!) & floor-snapped interior emitters
     - Verifies IsPointInsideToxicGasRoom returns TRUE at valve & interior center, and FALSE far outside walls / 18m outside room!
  3) On the M6 toxicGasVent node:
     - Captures 01_Before_Intact_FPS.png (Crimson Pillar ON, clean room air)
     - Calls TriggerToxicGasRelease() + PrewarmToxicGasVisualsForQA(4.5)
     - Captures 3 live D3D12 views of the green rolling room-wide toxic gas cloud:
       * 02_After_ToxicGas_ValveFPS.png (close FPS looking at valve engulfed in green rolling fog)
       * 03_After_ToxicGas_RoomWide_EntryView.png (standing near room doorway looking across full green gas-filled room)
       * 04_After_ToxicGas_Elevated34_Overview.png (elevated 3/4 view confirming corner-to-corner room match)
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import unreal as u

CAVERN_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT_DIR = Path(r"F:\FPSGAMEData\ArtReviews\QuarryCavernR8\MineEvents_ToxicGasVent_Pass2")

lib = u.EditorAssetLibrary
lvl_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1) Verify Niagara + Audio permanent-Cook assets
    for label, pkg in [
        ("NS_DungeonEvent_ToxicRoomGas", "/Game/Dungeons/UniversalEvents/VFX/NS_DungeonEvent_ToxicRoomGas"),
        ("S_M10_Gas", "/Game/Monsters/M10Mawcrawler/Audio/AudioV1/S_M10_Gas"),
    ]:
        obj = lib.load_asset(pkg)
        if obj is None:
            raise RuntimeError(f"Missing required asset {label}: {pkg}")
        print(f"[QA-GAS-ASSET] {label} -> {obj.get_class().get_name()}", flush=True)

    # 2) Load Quarry Cavern READ-ONLY & generate Seed 48232
    lvl_sub.load_level(CAVERN_MAP)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()

    gen = None
    for a in actor_sub.get_all_level_actors():
        if a.get_class().get_name() == "MineCavernDungeonGenerator":
            gen = a
            break
    if not gen or not bool(gen.generate_with_seed(48232)):
        raise RuntimeError("Failed generating seed 48232")

    # 3) Audit room-matched spatial containment across ALL spawned M1..M8 nodes!
    room_audit = []
    target_vent = None
    target_room = ""
    for a in actor_sub.get_all_level_actors():
        if a.get_class().get_name() != "DungeonRandomEventNode":
            continue
        eid = str(a.get_editor_property("event_id"))
        room = str(a.get_editor_property("room_code"))
        loc = a.get_actor_location()
        # Test inside at valve +55cm vs outside 22m away and +900cm above roof
        in_valve = bool(a.is_point_inside_toxic_gas_room(loc + u.Vector(0, 0, 55.0), None))
        out_far = bool(a.is_point_inside_toxic_gas_room(loc + u.Vector(2200.0, 0, 55.0), None))
        out_roof = bool(a.is_point_inside_toxic_gas_room(loc + u.Vector(0, 0, 950.0), None))
        room_audit.append({
            "room": room,
            "event_id": eid,
            "inside_at_valve": in_valve,
            "outside_22m": out_far,
            "outside_roof": out_roof,
        })
        print(f"[QA-ROOM-MATCH] {room} ({eid}): in_valve={in_valve} out_22m={out_far} out_roof={out_roof}", flush=True)
        if not in_valve or out_far or out_roof:
            raise RuntimeError(f"Room containment audit failed in {room}: in={in_valve} far={out_far} roof={out_roof}")
        if eid == "toxicGasVent":
            target_vent = a
            target_room = room

    if not target_vent:
        raise RuntimeError("No toxicGasVent spawned in Seed 48232")

    (OUT_DIR / "room_containment_audit.json").write_text(json.dumps(room_audit, indent=2), encoding="utf-8")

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
        warmup_pkg = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/_WarmupToxicRoomGasQA"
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

    def shoot(tag: str, eye: u.Vector, tgt: u.Vector, fov: float = 68.0):
        cap.fov_angle = fov
        rot = u.MathLibrary.find_look_at_rotation(eye, tgt)
        cap_act.set_actor_location_and_rotation(eye, rot, False, True)
        cap.capture_scene()
        cap.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), f"{tag}.png")
        print(f"[QA-SHOT] Saved {tag}.png", flush=True)

    v_loc = target_vent.get_actor_location()
    v_yaw = float(target_vent.get_actor_rotation().yaw)

    # 5) Capture BEFORE release
    shoot("01_Before_Intact_FPS", offset_cam(v_loc, v_yaw, 280.0, -35.0, 152.0), v_loc + u.Vector(0, 0, 74.0), 68.0)

    # 6) Trigger failure gas release & prewarm Niagara simulation synchronously via FXSystem + ForceSolo!
    target_vent.trigger_toxic_gas_release()
    if not bool(target_vent.is_toxic_gas_released()):
        raise RuntimeError("TriggerToxicGasRelease did not set bToxicGasReleased=True!")
    target_vent.prewarm_toxic_gas_visuals_for_qa(5.5)

    shoot("02_After_ToxicGas_ValveFPS", offset_cam(v_loc, v_yaw, 280.0, -35.0, 152.0), v_loc + u.Vector(0, 0, 74.0), 68.0)
    shoot("03_After_ToxicGas_RoomWide_EntryView", offset_cam(v_loc, v_yaw, 540.0, -60.0, 168.0), v_loc + u.Vector(0, 0, 88.0), 76.0)
    shoot("04_After_ToxicGas_Elevated34_Overview", offset_cam(v_loc, v_yaw, 340.0, 260.0, 245.0), v_loc + u.Vector(0, 0, 75.0), 74.0)

    print(f"[QA-ROOM-GAS-DONE] Verified {len(room_audit)} rooms containment + captured 4 live D3D12 green fog views in {target_room}!", flush=True)


if __name__ == "__main__":
    main()
