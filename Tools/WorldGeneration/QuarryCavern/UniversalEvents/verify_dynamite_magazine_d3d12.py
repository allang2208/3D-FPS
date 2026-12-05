"""Headless UE 5.8 C++ Self-Test + Live D3D12 4-View Visual QA for Mine-Exclusive Event #4/8:
dynamiteMagazine (炸药储藏库 / SM_DungeonEvent_DynamiteMagazine).

  1) Verifies C++ 1,000-seed 30/70 Two-Pool Router including all 4 mine-exclusive events
     (abandonedOreCart, foremanLedger, exposedCrystalVein, dynamiteMagazine)
  2) Loads L_QuarryCavern_Subject READ-ONLY, generates Seed 48232, confirms dynamiteMagazine spawns with:
     - SM_DungeonEvent_DynamiteMagazine (~182k tris lossless Nanite + 2K PBR)
     - CRIMSON Pillar (high-risk blasting hazard under unified 2-color beacon rule!)
  3) Captures 4 live D3D12 views (1280x720):
     - 01_Before_FPS_CrimsonPillarOn.png
     - 02_Before_34_Elevated_CrimsonOn.png
     - 03_After_FPS_CrimsonPillarOff.png (100% extinguished after SetBeaconActive(False))
     - 04_After_HeroCloseup_CratePlungerKegs.png
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import unreal as u

CAVERN_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT_DIR = Path(r"F:\FPSGAMEData\ArtReviews\QuarryCavernR8\MineEvents_DynamiteMagazine_Pass1")

lib = u.EditorAssetLibrary
lvl_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1) Verify C++ 1000-seed 4-event Mine Exclusive Pool & Soft-Bounds Self-Test
    test_str = str(u.DungeonEventSystemTools.run_attribute_check_and_pool_self_test())
    print(f"[QA-SELFTEST] {test_str}", flush=True)
    test_res = json.loads(test_str)
    if (
        not test_res.get("soft_bounds_ok")
        or not test_res.get("pool_ok")
        or test_res.get("dynamite_total", 0) < 1100
    ):
        raise RuntimeError(f"C++ self-test failed: {test_str}")

    # 2) Verify imported StaticMesh asset
    sm = lib.load_asset("/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_DynamiteMagazine")
    if not sm or not isinstance(sm, u.StaticMesh):
        raise RuntimeError("Missing SM_DungeonEvent_DynamiteMagazine")
    print(
        f"[QA-ASSET] SM_DungeonEvent_DynamiteMagazine tris={sm.get_num_triangles(0)} "
        f"slots={len(sm.static_materials)}",
        flush=True,
    )

    # 3) Load Quarry Cavern READ-ONLY & generate Seed 48232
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
    dynamites = {}
    for a in actor_sub.get_all_level_actors():
        if a.get_class().get_name() == "DungeonRandomEventNode":
            eid = str(a.get_editor_property("event_id"))
            room = str(a.get_editor_property("room_code"))
            counts[eid] = counts.get(eid, 0) + 1
            if eid == "dynamiteMagazine":
                comps = a.get_components_by_class(u.StaticMeshComponent)
                prop_ok = any(
                    "PropMesh" in c.get_name()
                    and c.get_editor_property("static_mesh")
                    and "SM_DungeonEvent_DynamiteMagazine" in c.get_editor_property("static_mesh").get_name()
                    for c in comps
                )
                pillar_info = []
                for c in comps:
                    if "BeaconPillarMesh" in c.get_name():
                        pm = c.get_editor_property("static_mesh")
                        m0 = c.get_material(0)
                        ov = c.get_editor_property("override_materials")
                        pillar_info.append(
                            f"sm={pm.get_name() if pm else None} m0={m0.get_name() if m0 else None} "
                            f"ov={[x.get_name() if x else None for x in ov]} vis={c.is_visible()}"
                        )
                crimson_ok = any(
                    "BeaconPillarMesh" in c.get_name()
                    and c.get_editor_property("static_mesh")
                    and (
                        (c.get_material(0) is not None and "CrimsonPillarVFX" in c.get_material(0).get_name())
                        or any(x is not None and "CrimsonPillarVFX" in x.get_name() for x in c.get_editor_property("override_materials"))
                    )
                    for c in comps
                )
                print(f"[QA-DYNAMITE] {room}: prop_ok={prop_ok} crimson_pillar_ok={crimson_ok} | {pillar_info}", flush=True)
                if not prop_ok or not crimson_ok:
                    raise RuntimeError(f"dynamiteMagazine check failed in {room}: {pillar_info}")
                dynamites[room] = (a, a.get_actor_location(), float(a.get_actor_rotation().yaw))

    print(f"[QA-BREAKDOWN] {counts}", flush=True)
    if not dynamites:
        raise RuntimeError(f"No dynamiteMagazine spawned in Seed 48232: {counts}")

    # 4) Warmup & configure D3D12 SceneCapture2D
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
        warmup_pkg = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/_WarmupDynamiteQA"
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

    d_room = sorted(dynamites.keys())[0]
    d_act, d_loc, d_yaw = dynamites[d_room]
    print(f"[QA-TARGET-DYNAMITE] Room={d_room} loc={d_loc} yaw={d_yaw:.1f}", flush=True)

    shoot("01_Before_FPS_CrimsonPillarOn", offset_cam(d_loc, d_yaw, 248.0, -28.0, 142.0), d_loc + u.Vector(0, 0, 68.0), 64.0)
    shoot("02_Before_34_Elevated_CrimsonOn", offset_cam(d_loc, d_yaw, 212.0, 138.0, 186.0), d_loc + u.Vector(0, 0, 66.0), 64.0)

    d_act.set_beacon_active(False)
    for sc in d_act.get_components_by_class(u.SceneComponent):
        if sc.get_name() == "BeaconPillarMesh" and (sc.get_editor_property("static_mesh") is not None or sc.is_visible()):
            raise RuntimeError("DynamiteMagazine BeaconPillarMesh not cleared!")
        if sc.get_name() == "BeaconGlowLight" and sc.is_visible():
            raise RuntimeError("DynamiteMagazine BeaconGlowLight still visible!")

    shoot("03_After_FPS_CrimsonPillarOff", offset_cam(d_loc, d_yaw, 248.0, -28.0, 142.0), d_loc + u.Vector(0, 0, 68.0), 64.0)
    shoot("04_After_HeroCloseup_CratePlungerKegs", offset_cam(d_loc, d_yaw, 152.0, -48.0, 118.0), d_loc + u.Vector(0, 0, 56.0), 54.0)

    print(f"[QA-DYNAMITE-DONE] Verified 4-event mine pool + captured 4 live D3D12 views in {d_room}!", flush=True)


if __name__ == "__main__":
    main()
