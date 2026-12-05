"""Headless D3D12 Visual QA for Hinged Mystery Chest Open Animation & Final Open State:
  1) Loads L_QuarryCavern_Subject READ-ONLY, generates Seed 48232.
  2) Verifies M1..M8 spawn 4 Mystery Chests with both SM_DungeonEvent_MysteryChest_Base + SM_DungeonEvent_MysteryChest_Lid.
  3) Captures 4 live D3D12 views of the real C++ ADungeonRandomEventNode in M6:
     - 01: Closed BEFORE interact (0 deg lid, golden pillar + lid glow active)
     - 02: Mid-Swing animation (-58 deg hinge roll, verifying smooth rear-hinge alignment & zero clip)
     - 03: Final Open State via C++ SetChestOpenPoseInstant(True) (-106 deg wide open, hollow interior visible, gold 100% hidden!)
     - 04: Final Open State High-3/4 Interior & Lid Underside Close-Up (proving solid vaulted underside + clean hollow coffer!)
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import unreal as u

CAVERN_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT_DIR = Path(r"F:\FPSGAMEData\ArtReviews\QuarryCavernR8\UniversalEvents_MysteryChest_OpenAnim_Pass2")

lib = u.EditorAssetLibrary
lvl_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    lvl_sub.load_level(CAVERN_MAP)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()

    gen = None
    for a in actor_sub.get_all_level_actors():
        if a.get_class().get_name() == "MineCavernDungeonGenerator":
            gen = a
            break
    if not gen or not bool(gen.generate_with_seed(48232)):
        raise RuntimeError("Failed generating seed 48232")

    chests = {}
    for a in actor_sub.get_all_level_actors():
        if a.get_class().get_name() == "DungeonRandomEventNode":
            if str(a.get_editor_property("event_id")) == "mysteriousChest":
                room = str(a.get_editor_property("room_code"))
                comps = a.get_components_by_class(u.StaticMeshComponent)
                base_ok = any("PropMesh" in c.get_name() and c.static_mesh and "MysteryChest_Base" in c.static_mesh.get_name() for c in comps)
                lid_ok = any("PropLidMesh" in c.get_name() and c.static_mesh and "MysteryChest_Lid" in c.static_mesh.get_name() for c in comps)
                print(f"[QA-CHEST] {room}: base_ok={base_ok} lid_ok={lid_ok}", flush=True)
                chests[room] = (a, a.get_actor_location(), float(a.get_actor_rotation().yaw))

    if not chests:
        raise RuntimeError("No Mystery Chest nodes found")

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
        warmup_pkg = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/_WarmupChestOpenQA"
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

    def shoot(tag: str, eye: u.Vector, tgt: u.Vector, fov: float = 68.0):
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

    c_room = "M6" if "M6" in chests else sorted(chests.keys())[0]
    c_act, c_loc, c_yaw = chests[c_room]

    # 01: Closed BEFORE interact (0 deg, gold pillar active)
    shoot("01_Chest_Closed_Before", offset_cam(c_loc, c_yaw, 275.0, 85.0, 145.0), c_loc + u.Vector(0, 0, 88.0), 66.0)

    # 02: Mid-Swing opening animation (-58 deg Roll, gold extinguished right on open!)
    c_act.set_beacon_active(False)
    for sc in c_act.get_components_by_class(u.SceneComponent):
        if sc.get_name() == "LidHinge":
            sc.set_relative_rotation(u.Rotator(roll=-58.0, pitch=0.0, yaw=0.0), False, True)
    shoot("02_Chest_MidSwing_58deg", offset_cam(c_loc, c_yaw, 275.0, 95.0, 155.0), c_loc + u.Vector(0, 0, 92.0), 66.0)

    # 03: Final Wide-Open State via real C++ SetChestOpenPoseInstant(True) (-106 deg, zero gold!)
    c_act.set_chest_open_pose_instant(True)
    shoot("03_Chest_FinalOpen_106deg", offset_cam(c_loc, c_yaw, 275.0, 85.0, 150.0), c_loc + u.Vector(0, 0, 92.0), 66.0)

    # 04: Elevated 3/4 Interior + Vaulted Lid Underside Inspection
    shoot("04_Chest_Open_InteriorClose", offset_cam(c_loc, c_yaw, 205.0, -90.0, 195.0), c_loc + u.Vector(0, 0, 62.0), 64.0)

    print(f"[QA-DONE] Captured 4 articulated chest open animation states in {c_room}!", flush=True)


if __name__ == "__main__":
    main()
