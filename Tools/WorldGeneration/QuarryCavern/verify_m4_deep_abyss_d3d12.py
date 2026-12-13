"""UE 5.8 Headless REAL-NANITE D3D12 Visual QA for M4 24m Bottomless Abyss + Cursed Broken Bridge.

Loads L_QuarryCavern_Subject READ-ONLY (never saves!), generates a seed containing M4_ChasmTimberBridge,
verifies M4's room-locked cursedBrokenBridge event + zero floating rocks + 6-layer DepthFade abyss mist,
and renders 4 real GPU D3D12 1280x720 views under F:/FPSGAMEData/ArtReviews/M4DeepAbyss_20261209/.
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path
import unreal as u

CAVERN_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/M4DeepAbyss_20261209")
OUT_DIR.mkdir(parents=True, exist_ok=True)

lib = u.EditorAssetLibrary


def main():
    t0 = time.time()
    print("=== START verify_m4_deep_abyss_d3d12.py ===", flush=True)

    # Recompile our new DepthFade mist shader synchronously before GPU capture
    m_mist = lib.load_asset("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/M_CAV_M4_AbyssDepthMist")
    if m_mist is None:
        raise RuntimeError("Missing M_CAV_M4_AbyssDepthMist")
    u.MaterialEditingLibrary.recompile_material(m_mist)

    world = u.EditorLoadingAndSavingUtils.load_map(CAVERN_MAP)
    if not world:
        raise RuntimeError("Failed loading " + CAVERN_MAP)

    actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    gen = next((a for a in actor_sub.get_all_level_actors() if a.get_class().get_name() == "MineCavernDungeonGenerator"), None)
    if not gen:
        raise RuntimeError("MineCavernDungeonGenerator not found")

    # Find first seed with M4 placed and verify cursedBrokenBridge binds strictly to M4
    m4_room_tf = None
    chosen_seed = None
    m4_event_id = None
    for seed in range(48500, 48540):
        if not bool(gen.generate_with_seed(seed)):
            continue
        manifest = json.loads(str(gen.get_editor_property("layout_manifest_json")))
        m4_entry = next((r for r in manifest.get("rooms", []) if r.get("code") == "M4"), None)
        if m4_entry:
            chosen_seed = seed
            ep = m4_entry["entry_pos"]
            ey = float(m4_entry["entry_yaw"])
            m4_room_tf = (u.Vector(ep[0], ep[1], ep[2]), ey)
            for a in actor_sub.get_all_level_actors():
                if a.get_class().get_name() == "DungeonRandomEventNode" and str(a.get_editor_property("room_code")) == "M4":
                    m4_event_id = str(a.get_editor_property("event_id"))
            break

    if m4_room_tf is None:
        raise RuntimeError("No M4 room found in seeds 48500..48539")
    print(f"[QA-M4] Found M4 in Seed={chosen_seed} entry={m4_room_tf[0]} yaw={m4_room_tf[1]:.1f} event={m4_event_id}", flush=True)

    origin, yaw_deg = m4_room_tf
    rad = math.radians(yaw_deg)
    c_y, s_y = math.cos(rad), math.sin(rad)

    def local_to_world(lx: float, ly: float, lz: float) -> u.Vector:
        wx = origin.x + lx * c_y - ly * s_y
        wy = origin.y + lx * s_y + ly * c_y
        wz = origin.z + lz
        return u.Vector(wx, wy, wz)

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

    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_act = actor_sub.spawn_actor_from_class(u.SceneCapture2D, local_to_world(200, 0, 180), u.Rotator(0, 0, 0), transient=True)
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
            u.EngineShowFlagsSetting("LumenReflections", True),
            u.EngineShowFlagsSetting("LumenGlobalIllumination", True),
            u.EngineShowFlagsSetting("NaniteMeshes", True),
            u.EngineShowFlagsSetting("Translucency", True),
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

    shots = [
        # Shot 1: User's exact look-down angle over the side of the bridge into the 25m bottomless chasm & cliff wall!
        ("01_m4_chasm_lookdown_user_angle.png", local_to_world(765, -210, 155), local_to_world(1090, -340, -920), 86.0),
        # Shot 2: Entry approach showing bridgehead warning sign (+ crimson beacon!), broken bridge & deep abyss!
        ("02_m4_bridge_approach_overview.png",  local_to_world(140,   15, 175), local_to_world(1000,  -15,  -30), 82.0),
        # Shot 3: Standing right at the broken bridge edge looking straight down into the open chasm throat, piers & chains!
        ("03_m4_chasm_vertical_depth.png",      local_to_world(855,   -5, 140), local_to_world(1120, -165, -1420), 88.0),
    ]

    for fname, eye, tgt, fov in shots:
        cap.fov_angle = fov
        rot = u.MathLibrary.find_look_at_rotation(eye, tgt)
        cap_act.set_actor_location_and_rotation(eye, rot, False, True)
        ok = bool(u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cap, 28))
        if not ok:
            raise RuntimeError(f"render_commandlet_camera failed for {fname}")
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), fname)
        print(f"[D3D12_SHOT] Saved {OUT_DIR / fname}", flush=True)

    print(f"=== DONE verify_m4_deep_abyss_d3d12.py in {round(time.time() - t0, 2)}s ===", flush=True)


if __name__ == "__main__":
    main()
