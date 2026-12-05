"""Headless UE 5.8 Live D3D12 4-View Visual QA for Mine-Exclusive Event:
foremanLedger (工头的黑账本 / SM_DungeonEvent_ForemanLedger) in White Cliffs Quarry Cavern.

Captures 4 live D3D12 views (1280x720) of the spawned foremanLedger node in L_QuarryCavern_Subject (Seed 48232):
  1. 01_Before_FPS_CrimsonPillarOn.png      — FPS approach with Crimson Pillar + Crimson Glow ON
  2. 02_Before_34_Elevated_CrimsonOn.png    — 3/4 elevated grounding, footprint & Crimson Pillar check
  3. 03_After_FPS_CrimsonPillarOff.png      — Identical FPS framing after SetBeaconActive(False) (100% extinguished)
  4. 04_After_HeroCloseup_ChainedLedger.png — Close-up on chained black leather ledger, padlock, emblem & 2K PBR
"""
from __future__ import annotations

import math
from pathlib import Path
import unreal as u

CAVERN_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT_DIR = Path(r"F:\FPSGAMEData\ArtReviews\QuarryCavernR8\MineEvents_ForemanLedger_Pass1")

lib = u.EditorAssetLibrary
lvl_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # Verify imported formal asset integrity
    sm = lib.load_asset("/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_ForemanLedger")
    if not sm or not isinstance(sm, u.StaticMesh):
        raise RuntimeError("Missing SM_DungeonEvent_ForemanLedger")
    lod0_tris = int(sm.get_num_triangles(0))
    ns = sm.get_editor_property("nanite_settings")
    b = sm.get_bounding_box()
    dims = [round(b.max.x - b.min.x, 1), round(b.max.y - b.min.y, 1), round(b.max.z - b.min.z, 1)]
    mat0 = sm.get_material(0)
    print(
        f"[QA-ASSET] SM_DungeonEvent_ForemanLedger tris={lod0_tris} nanite={bool(ns.enabled)} "
        f"mat0={mat0.get_name() if mat0 else None} dims_cm={dims}",
        flush=True,
    )
    if lod0_tris < 100000 or not mat0 or "M_DungeonEvent_ForemanLedger" not in mat0.get_name():
        raise RuntimeError(f"Asset mismatch: tris={lod0_tris}, mat0={mat0}")

    # Load White Cliffs Quarry Cavern READ-ONLY & generate Seed 48232
    lvl_sub.load_level(CAVERN_MAP)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()

    gen = None
    for a in actor_sub.get_all_level_actors():
        if a.get_class().get_name() == "MineCavernDungeonGenerator":
            gen = a
            break
    if not gen or not bool(gen.generate_with_seed(48232)):
        raise RuntimeError("Failed generating seed 48232")

    ledgers = {}
    for a in actor_sub.get_all_level_actors():
        if a.get_class().get_name() == "DungeonRandomEventNode":
            eid = str(a.get_editor_property("event_id"))
            if eid != "foremanLedger":
                continue
            room = str(a.get_editor_property("room_code"))
            comps = a.get_components_by_class(u.StaticMeshComponent)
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
                raise RuntimeError(f"foremanLedger node validation failed in {room}")
            ledgers[room] = (a, a.get_actor_location(), float(a.get_actor_rotation().yaw))

    if not ledgers:
        raise RuntimeError("No foremanLedger spawned in Seed 48232!")

    # Warmup shaders & disable streaming so 2K textures & full-detail fallback render crisply in SceneCapture2D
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
        warmup_pkg = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/_WarmupForemanLedgerQA"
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

    def shoot(tag: str, eye: u.Vector, tgt: u.Vector, fov: float = 64.0):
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

    l_room = sorted(ledgers.keys())[0]
    l_act, l_loc, l_yaw = ledgers[l_room]
    print(f"[QA-TARGET-LEDGER] Room={l_room} loc={l_loc} yaw={l_yaw:.1f}", flush=True)

    # 1. FPS approach with Crimson Pillar + Crimson Glow ON
    shoot(
        "01_Before_FPS_CrimsonPillarOn",
        offset_cam(l_loc, l_yaw, 240.0, -35.0, 148.0),
        l_loc + u.Vector(0.0, 0.0, 76.0),
        64.0,
    )
    # 2. 3/4 Elevated framing checking grounding, footprint & Crimson Pillar
    shoot(
        "02_Before_34_Elevated_CrimsonOn",
        offset_cam(l_loc, l_yaw, 210.0, 138.0, 195.0),
        l_loc + u.Vector(0.0, 0.0, 72.0),
        64.0,
    )

    # Extinguish beacon & verify 100% cleared
    l_act.set_beacon_active(False)
    for sc in l_act.get_components_by_class(u.SceneComponent):
        if sc.get_name() == "BeaconPillarMesh" and (sc.get_editor_property("static_mesh") is not None or sc.is_visible()):
            raise RuntimeError("ForemanLedger BeaconPillarMesh was not cleared on SetBeaconActive(False)!")
        if sc.get_name() == "BeaconGlowLight" and sc.is_visible():
            raise RuntimeError("ForemanLedger BeaconGlowLight still visible after SetBeaconActive(False)!")

    # 3. Exact same FPS framing after extinguish
    shoot(
        "03_After_FPS_CrimsonPillarOff",
        offset_cam(l_loc, l_yaw, 240.0, -35.0, 148.0),
        l_loc + u.Vector(0.0, 0.0, 76.0),
        64.0,
    )
    # 4. Hero Close-Up inspecting chained black leather ledger, padlock, crossed pickaxe emblem, lantern & 2K PBR
    shoot(
        "04_After_HeroCloseup_ChainedLedger",
        offset_cam(l_loc, l_yaw, 138.0, -40.0, 124.0),
        l_loc + u.Vector(0.0, 0.0, 82.0),
        50.0,
    )

    print(f"[QA-DONE] Verified Foreman Ledger asset + captured 4 live D3D12 views in {l_room}!", flush=True)


if __name__ == "__main__":
    main()
