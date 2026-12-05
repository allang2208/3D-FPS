"""Headless UE 5.8 D3D12 Visual QA with REAL NANITE STREAMED FULL-RES (r.Nanite=1 + RenderCommandletCamera)
verifying the Multiplayer + Full Nanite + Collision/TwoSided Optimization Pass:

  Run via:
    UnrealEditor-Cmd.exe FPSGAME.uproject -run=pythonscript -script=... -AllowCommandletRendering -d3d12 -unattended -nop4 -nosplash -nosound -NoLiveCoding -NoAssetRegistryCacheWrite

  1) Runs UDungeonEventSystemTools.run_attribute_check_and_pool_self_test() -> verifies 1,000-seed 8-event pool.
  2) Loads L_QuarryCavern_Subject READ-ONLY with r.Nanite=1 & NaniteMeshes=True.
  3) Uses UApartmentExteriorAuthoringTools.render_commandlet_camera(cap, 28) so GShaderCompilingManager +
     Nanite GPU page streaming flush 100% cleanly before every PNG export!
  4) Captures 4 live D3D12 1280x720 views covering:
     - 01_NaniteON_MineSpiritShrine_Lit.png       (TwoSided=False Meshy prop + live brazier flame + Nanite cavern room)
     - 02_NaniteON_CanaryCage_TwoSidedOff.png     (TwoSided=False thin cage bars + obsidian eyes under real Nanite)
     - 03_NaniteON_ChestOrOreCart_NewlyNanite.png (Newly Nanite-enabled abandonedOreCart / mysteryChest + gold mats)
     - 04_NaniteON_CavernRoom_Wide.png            (Wide room view verifying newly Nanite-enabled heavy cavern shells/terrain)
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import unreal as u

CAVERN_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT_DIR = Path(r"F:\FPSGAMEData\ArtReviews\QuarryCavernR8\NanitePerfHardening_Pass1")

lib = u.EditorAssetLibrary


def find_node_for_event(actors_sub, gen, target_ids: set[str], start_seed: int = 48232, end_seed: int = 48320):
    for seed in range(start_seed, end_seed):
        if not bool(gen.generate_with_seed(seed)):
            continue
        for a in actors_sub.get_all_level_actors():
            if a.get_class().get_name() != "DungeonRandomEventNode":
                continue
            eid = str(a.get_editor_property("event_id"))
            if eid in target_ids:
                return seed, eid, str(a.get_editor_property("room_code")), a
    return None, "", "", None


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1) 1,000-seed pool self-test
    selftest_raw = str(u.DungeonEventSystemTools.run_attribute_check_and_pool_self_test())
    selftest = json.loads(selftest_raw)
    print(f"[QA-SELFTEST] {selftest_raw}", flush=True)
    if not selftest.get("soft_bounds_ok") or not selftest.get("pool_ok"):
        raise RuntimeError(f"Self-test failed: {selftest_raw}")
    (OUT_DIR / "pool_selftest.json").write_text(json.dumps(selftest, indent=2), encoding="utf-8")

    # 2) Load Quarry Cavern READ-ONLY (never saves map)
    world = u.EditorLoadingAndSavingUtils.load_map(CAVERN_MAP)
    if not world:
        raise RuntimeError("Failed loading " + CAVERN_MAP)

    for cvar in (
        "r.Nanite 1",
        "r.Shadow.Virtual.Enable 0",
        "r.TextureStreaming 0",
        "r.Streaming.FullyLoadUsedTextures 1",
        "r.ScreenPercentage 100",
        "r.MipMapLODBias -1",
        "r.ForceLOD 0",
    ):
        u.SystemLibrary.execute_console_command(world, cvar)

    actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    gen = None
    for a in actor_sub.get_all_level_actors():
        if a.get_class().get_name() == "MineCavernDungeonGenerator":
            gen = a
            break
    if not gen:
        raise RuntimeError("MineCavernDungeonGenerator not found in L_QuarryCavern_Subject")

    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_act = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, 0, 200), u.Rotator(0, 0, 0), transient=True)
    cap_act.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cap = cap_act.capture_component2d
    cap.set_editor_property("texture_target", rt)
    cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cap.set_editor_property("capture_every_frame", False)
    cap.set_editor_property("capture_on_movement", False)
    cap.set_editor_property("post_process_blend_weight", 1.0)
    cap.set_editor_property("always_persist_rendering_state", True)
    cap.set_editor_property("primitive_render_mode", u.SceneCapturePrimitiveRenderMode.PRM_RENDER_SCENE_PRIMITIVES)
    try:
        cap.set_editor_property("show_flag_settings", [
            u.EngineShowFlagsSetting("EyeAdaptation", True),
            u.EngineShowFlagsSetting("LocalExposure", True),
            u.EngineShowFlagsSetting("VolumetricFog", True),
            u.EngineShowFlagsSetting("LumenReflections", True),
            u.EngineShowFlagsSetting("LumenGlobalIllumination", True),
            u.EngineShowFlagsSetting("NaniteMeshes", True),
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

    def shoot(tag: str, eye: u.Vector, tgt: u.Vector, fov: float = 60.0, warmup_frames: int = 28):
        cap.fov_angle = fov
        rot = u.MathLibrary.find_look_at_rotation(eye, tgt)
        cap_act.set_actor_location_and_rotation(eye, rot, False, True)
        ok = bool(u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cap, warmup_frames))
        if not ok:
            raise RuntimeError(f"render_commandlet_camera returned False for {tag}")
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), f"{tag}.png")
        print(f"[QA-SHOT] Saved {tag}.png (NaniteON, warmup={warmup_frames}f)", flush=True)

    # Shot 1 & Shot 4 (same seed): MineSpiritShrine lit + Wide Cavern Room view
    seed1, eid1, room1, node1 = find_node_for_event(actor_sub, gen, {"mineSpiritShrine"})
    if not node1:
        raise RuntimeError("No mineSpiritShrine found")
    loc1 = node1.get_actor_location()
    yaw1 = float(node1.get_actor_rotation().yaw)
    node1.set_beacon_active(False)
    node1.prewarm_shrine_brazier_for_qa(1.8, True)
    shoot("01_NaniteON_MineSpiritShrine_Lit", offset_cam(loc1, yaw1, 215.0, 95.0, 128.0), loc1 + u.Vector(0, 0, 96.0), 58.0, 32)
    shoot("04_NaniteON_CavernRoom_Wide", offset_cam(loc1, yaw1, 430.0, -140.0, 210.0), loc1 + u.Vector(0, 0, 105.0), 74.0, 28)
    print(f"[QA-CAPTURE-1] mineSpiritShrine Seed={seed1} Room={room1}", flush=True)

    # Shot 2: CanaryCage (TwoSided=False thin cage bars + obsidian eyes under real Nanite)
    seed2, eid2, room2, node2 = find_node_for_event(actor_sub, gen, {"canaryCage"})
    if not node2:
        raise RuntimeError("No canaryCage found")
    loc2 = node2.get_actor_location()
    yaw2 = float(node2.get_actor_rotation().yaw)
    node2.set_beacon_active(True)
    shoot("02_NaniteON_CanaryCage_TwoSidedOff", offset_cam(loc2, yaw2, 165.0, -35.0, 128.0), loc2 + u.Vector(0, 0, 104.0), 54.0, 32)
    print(f"[QA-CAPTURE-2] canaryCage Seed={seed2} Room={room2}", flush=True)

    # Shot 3: Newly Nanite-enabled AbandonedOreCart or MysteryChest
    seed3, eid3, room3, node3 = find_node_for_event(actor_sub, gen, {"mysteryChest", "abandonedOreCart"})
    if not node3:
        raise RuntimeError("No mysteryChest/abandonedOreCart found")
    loc3 = node3.get_actor_location()
    yaw3 = float(node3.get_actor_rotation().yaw)
    node3.set_beacon_active(True)
    shoot("03_NaniteON_ChestOrOreCart_NewlyNanite", offset_cam(loc3, yaw3, 240.0, 75.0, 130.0), loc3 + u.Vector(0, 0, 62.0), 58.0, 32)
    print(f"[QA-CAPTURE-3] {eid3} Seed={seed3} Room={room3}", flush=True)

    meta = {
        "nanite_enabled_for_capture": True,
        "streaming_flushed_via_render_commandlet_camera": True,
        "shot1": {"event": eid1, "seed": seed1, "room": room1},
        "shot2": {"event": eid2, "seed": seed2, "room": room2},
        "shot3": {"event": eid3, "seed": seed3, "room": room3},
        "shot4": {"event": f"{eid1}_wide_room", "seed": seed1, "room": room1},
    }
    (OUT_DIR / "capture_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"[QA-DONE] All 4 REAL-NANITE STREAMED D3D12 shots saved to {OUT_DIR}", flush=True)


if __name__ == "__main__":
    main()
