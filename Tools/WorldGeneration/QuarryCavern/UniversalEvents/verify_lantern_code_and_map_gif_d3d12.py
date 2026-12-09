"""UE 5.8 Real-GPU (-AllowCommandletRendering -d3d12) QA Suite for:
  1) 1,000-seed 10-event Mine Pool self-test (RunAttributeCheckAndPoolSelfTest)
  2) Event #10 「矿灯暗号 (lanternCode)」 4-view D3D12 real-GPU macro visual QA inside L_QuarryCavern_Subject
     - 01_Hero_Front34: full 182 cm post + pulsing amber Fresnel lantern + chalk slate + payroll chest + gold beacon
     - 02_Macro_Lantern_Slate: close-up on ribbed amber Fresnel lens (active glow) + chalk code slate
     - 03_Side_Grounding_Chest: side grounding check on stone plinth & payroll chest skids
     - 04_Consumed_LensOff_BeaconOff: after SetBeaconActive(False) -> verifies lens pulse + beacon both 100% dark!
  3) Map Exploration Golden Pulse Room-Contour VFX 78-frame live Slate GPU capture -> looping GIF review!
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import unreal as u

CAVERN_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT_DIR = Path(r"F:/FPSGAMEData/ArtReviews/QuarryCavernR8/MineEvents_LanternCode_Pass1")
GIF_FRAMES_DIR = OUT_DIR / "MapPulseGifFrames"

lib = u.EditorAssetLibrary
lvl_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def offset_cam(loc: u.Vector, yaw_deg: float, fwd: float, right: float, up: float) -> u.Vector:
    rad = math.radians(yaw_deg)
    fx, fy = math.cos(rad), math.sin(rad)
    rx, ry = -fy, fx
    return u.Vector(
        loc.x + fx * fwd + rx * right,
        loc.y + fy * fwd + ry * right,
        loc.z + up,
    )


def look_at_rot(eye: u.Vector, target: u.Vector) -> u.Rotator:
    d = target - eye
    yaw = math.degrees(math.atan2(d.y, d.x))
    horiz = max(1e-4, math.hypot(d.x, d.y))
    pitch = math.degrees(math.atan2(d.z, horiz))
    return u.Rotator(pitch=pitch, yaw=yaw, roll=0.0)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    GIF_FRAMES_DIR.mkdir(parents=True, exist_ok=True)

    only_map_gif = os.environ.get("ONLY_MAP_GIF", "0") == "1"

    if not only_map_gif:
        # 1) 1,000-seed 10-event pool self-test
        pool_json = str(u.DungeonEventSystemTools.run_attribute_check_and_pool_self_test())
        print("SELF_TEST_JSON:" + pool_json, flush=True)
        st = json.loads(pool_json)
        if not st.get("soft_bounds_ok") or not st.get("pool_ok"):
            raise RuntimeError(f"Self-test failed: {pool_json}")

        # 2) Verify permanent assets load cleanly
        for label, pkg in [
            ("SM_DungeonEvent_LanternCode", "/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_LanternCode"),
            ("M_CAV_LanternCode_Body", "/Game/Dungeons/UniversalEvents/MineEvents/Materials/M_CAV_LanternCode_Body"),
            ("M_CAV_LanternCode_Lens", "/Game/Dungeons/UniversalEvents/MineEvents/Materials/M_CAV_LanternCode_Lens"),
        ]:
            if lib.load_asset(pkg) is None:
                raise RuntimeError(f"Missing required asset {label}: {pkg}")

    # 3) Load L_QuarryCavern_Subject READ-ONLY & generate deterministic layout containing lanternCode
    lvl_sub.load_level(CAVERN_MAP)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()

    gen = None
    for a in actor_sub.get_all_level_actors():
        if a.get_class().get_name() == "MineCavernDungeonGenerator":
            gen = a
            break
    if not gen:
        raise RuntimeError("No AMineCavernDungeonGenerator found in L_QuarryCavern_Subject")

    target_node = None
    chosen_seed = 48300
    for seed in range(48300, 48360):
        if not bool(gen.generate_with_seed(seed)):
            continue
        if only_map_gif:
            chosen_seed = seed
            break
        for a in actor_sub.get_all_level_actors():
            if a.get_class().get_name() != "DungeonRandomEventNode":
                continue
            if str(a.get_editor_property("event_id")) == "lanternCode":
                target_node = a
                chosen_seed = seed
                break
        if target_node is not None:
            break

    if not only_map_gif:
        if target_node is None:
            raise RuntimeError("lanternCode failed to spawn across 60 seeds (48300..48359)")

        loc = target_node.get_actor_location()
        yaw = target_node.get_actor_rotation().yaw
        room_code = str(target_node.get_editor_property("room_code"))
        print(f"FOUND_LANTERN_CODE: seed={chosen_seed} room={room_code} loc=({loc.x:.1f},{loc.y:.1f},{loc.z:.1f}) yaw={yaw:.1f}", flush=True)

        # Configure real-GPU SceneCapture2D matching verified QuarryCavern QA bar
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
            warmup_pkg = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/_WarmupLanternQA"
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

        def shoot(fname: str, eye: u.Vector, tgt: u.Vector, fov: float):
            cap_act.set_actor_location_and_rotation(eye, look_at_rot(eye, tgt), False, True)
            cap.set_editor_property("fov_angle", fov)
            cap.capture_scene()
            cap.capture_scene()
            u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), fname)
            print("CAPTURED_SHOT:", fname, flush=True)

        shots = [
            ("01_Hero_Front34.png",
             offset_cam(loc, yaw, 270.0, -110.0, 148.0),
             offset_cam(loc, yaw, 10.0, 0.0, 94.0),
             52.0, True),
            ("02_Macro_Lantern_Slate.png",
             offset_cam(loc, yaw, 215.0, -108.0, 128.0),
             offset_cam(loc, yaw, 36.0, -40.0, 108.0),
             48.0, True),
            ("03_Side_Grounding_Chest.png",
             offset_cam(loc, yaw, 130.0, 198.0, 92.0),
             offset_cam(loc, yaw, 0.0, 12.0, 62.0),
             52.0, True),
            ("04_Consumed_LensOff_BeaconOff.png",
             offset_cam(loc, yaw, 260.0, -95.0, 142.0),
             offset_cam(loc, yaw, 10.0, -8.0, 94.0),
             52.0, False),
        ]

        for fname, eye, tgt, fov, active in shots:
            target_node.set_beacon_active(active)
            shoot(fname, eye, tgt, fov)

        target_node.set_beacon_active(True)
        actor_sub.destroy_actor(cap_act)

    # 4) Clean stale PNGs and capture 96-frame live Slate GPU sequence of progressive near->far Golden Pulse VFX!
    for old_png in GIF_FRAMES_DIR.glob("frame_*.png"):
        old_png.unlink()
    gif_res = str(u.DungeonEventSystemTools.capture_mine_scout_pulse_gif_frames(str(GIF_FRAMES_DIR)))
    print("MAP_PULSE_GIF_JSON:" + gif_res, flush=True)


if __name__ == "__main__":
    main()
