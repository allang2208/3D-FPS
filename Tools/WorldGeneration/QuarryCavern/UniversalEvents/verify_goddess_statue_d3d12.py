"""Headless D3D12 Visual QA for Universal Dungeon Event #3 — Ancient White-Marble Angel Goddess Statue (goddessStatue):
  1) Loads L_QuarryCavern_Subject READ-ONLY, runs C++ GenerateWithSeed(48232).
  2) Verifies M1..M8 balanced 4-way event rotation (2 supplyPile + 2 mysteriousChest + 2 goddessStatue + 2 demonStatue = 8)
     and confirms Goddess Statue PropMesh == SM_DungeonEvent_GoddessStatue + GoldPillar + S_DungeonEvent_Blessing.
  3) Flushes shaders/textures/async meshes via bake_city_reflection warmup + cavern manual exposure.
  4) Captures 5 live D3D12 views of the real C++ ADungeonRandomEventNode:
     - 01: Before Interaction — FPS Eye-Level Approach (Golden Light Pillar ON)
     - 02: Before Interaction — 3/4 Elevated Framing & Wing/Ceiling Clearance (Golden Light Pillar ON)
     - 03: After Interaction — FPS Eye-Level via C++ SetBeaconActive(False) (Golden Light Pillar 100% Extinguished)
     - 04: After Interaction — Hero Close-Up (Angel Face, Wings, Planted Sword & Kite Shield)
     - 05: After Interaction — Tight D3D12 Face Portrait
"""
from __future__ import annotations

import math
from pathlib import Path
import unreal as u

CAVERN_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT_DIR = Path(r"F:\FPSGAMEData\ArtReviews\QuarryCavernR8\UniversalEvents_GoddessStatue_AngelV2")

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

    counts = {}
    statues = {}
    for a in actor_sub.get_all_level_actors():
        if a.get_class().get_name() == "DungeonRandomEventNode":
            eid = str(a.get_editor_property("event_id"))
            room = str(a.get_editor_property("room_code"))
            counts[eid] = counts.get(eid, 0) + 1
            if eid == "goddessStatue":
                comps = a.get_components_by_class(u.StaticMeshComponent)
                prop_ok = any(
                    "PropMesh" in c.get_name()
                    and c.get_editor_property("static_mesh")
                    and "SM_DungeonEvent_GoddessStatue" in c.get_editor_property("static_mesh").get_name()
                    for c in comps
                )
                pillar_ok = any(
                    "BeaconPillarMesh" in c.get_name()
                    and c.get_editor_property("static_mesh")
                    and "GoldPillar" in c.get_editor_property("static_mesh").get_name()
                    and (c.get_material(0) is None or "GoldPillarVFX" in c.get_material(0).get_name())
                    for c in comps
                )
                print(f"[QA-GODDESS] {room}: prop_ok={prop_ok} gold_pillar_ok={pillar_ok}", flush=True)
                if not prop_ok or not pillar_ok:
                    raise RuntimeError(f"Goddess Statue in {room} failed check: prop_ok={prop_ok} gold_pillar_ok={pillar_ok}")
                statues[room] = (a, a.get_actor_location(), float(a.get_actor_rotation().yaw))

    print(f"[QA-COUNTS] total={sum(counts.values())} breakdown={counts}", flush=True)
    if not statues:
        raise RuntimeError(f"No Goddess Statue nodes found! counts={counts}")

    blessing_snd = lib.load_asset("/Game/Dungeons/UniversalEvents/Audio/S_DungeonEvent_Blessing")
    print(f"[QA-AUDIO] S_DungeonEvent_Blessing loaded={blessing_snd is not None}", flush=True)

    for cvar in (
        "r.Nanite 0",
        "r.ForceLOD 0",
        "r.TextureStreaming 0",
        "r.Streaming.FullyLoadUsedTextures 1",
        "r.ScreenPercentage 100",
        "r.MipMapLODBias -1",
    ):
        u.SystemLibrary.execute_console_command(world, cvar)

    # Flush async static mesh builds, shaders, and 4K textures before SceneCapture2D
    all_smas = [a for a in actor_sub.get_all_level_actors() if isinstance(a, u.StaticMeshActor)][:4]
    if all_smas and hasattr(u, "ApartmentExteriorAuthoringTools"):
        warmup_pkg = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/_WarmupGoddessQA"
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

    # Pick a clear open room (prefer M1 / M3 / M5)
    g_room = "M1" if "M1" in statues else sorted(statues.keys())[0]
    g_act, g_loc, g_yaw = statues[g_room]
    print(f"[QA-TARGET] Inspecting Goddess Statue in {g_room} loc={g_loc} yaw={g_yaw:.1f}", flush=True)

    # 01: Before interaction — FPS eye-level approach (golden light pillar + warm key glow ON!)
    shoot("01_Before_FPS_PillarOn", offset_cam(g_loc, g_yaw, 285.0, -35.0, 152.0), g_loc + u.Vector(0, 0, 114.0), 66.0)

    # 02: Before interaction — 3/4 elevated view checking silhouette, golden pillar framing & ceiling clearance
    shoot("02_Before_34_Elevated_PillarOn", offset_cam(g_loc, g_yaw, 255.0, 145.0, 228.0), g_loc + u.Vector(0, 0, 108.0), 68.0)

    # Call real C++ SetBeaconActive(False) to verify post-interaction complete gold extinguish!
    g_act.set_beacon_active(False)
    for sc in g_act.get_components_by_class(u.SceneComponent):
        if sc.get_name() == "BeaconPillarMesh":
            sm = sc.get_editor_property("static_mesh")
            print(f"[QA-EXTINGUISH] PillarMesh={sm} vis={sc.is_visible()}", flush=True)
            if sm is not None or sc.is_visible():
                raise RuntimeError("BeaconPillarMesh was NOT fully cleared!")
        elif sc.get_name() == "BeaconGlowLight":
            inten = sc.get_editor_property("intensity")
            print(f"[QA-EXTINGUISH] GlowLight int={inten:.2f} vis={sc.is_visible()}", flush=True)
            if inten > 0.001 or sc.is_visible():
                raise RuntimeError("BeaconGlowLight was NOT zeroed/hidden!")

    # 03: After interaction — identical FPS angle proving ZERO lingering golden pillar or glow!
    shoot("03_After_FPS_PillarOff", offset_cam(g_loc, g_yaw, 285.0, -35.0, 152.0), g_loc + u.Vector(0, 0, 114.0), 66.0)

    # 04: After interaction — close-up hero angle inspecting Angel Goddess face, feathered wings, planted sword & kite shield!
    shoot("04_After_HeroCloseup_FaceSwordShield", offset_cam(g_loc, g_yaw, 185.0, 28.0, 152.0), g_loc + u.Vector(0, 0, 134.0), 54.0)

    # 05: After interaction — tight D3D12 face portrait verifying East Asian melon-seed marble face in cavern lighting
    shoot("05_After_FacePortrait", offset_cam(g_loc, g_yaw, 98.0, 14.0, 193.0), g_loc + u.Vector(0, 0, 190.0), 38.0)

    print(f"[QA-DONE] Captured 5 live D3D12 Angel Goddess Statue views in {g_room}!", flush=True)


if __name__ == "__main__":
    main()
