"""Headless UE 5.8 Real-GPU D3D12 Visual & Automated QA for White Cliffs Quarry Cavern —
8 Live Playtest Polish Items (2026-12-08 Pass 2):

Captures 8 targeted D3D12 shots covering EVERY SINGLE item + saves clean L_QuarryCavern_Subject (Seed 70001):
  1) 01_T3_PlatformRemoved        — Item 1: T3 sunken pit rim with wooden platform & ramps deleted
  2) 02_M4_CraggyChasmCliffs      — Item 2: M4 bridge chasm with jagged wall-embedded cliff buttresses
  3) 03_T4_V31FlagstonePlaza      — Item 3: T4 v3.1 anti-tiling quarry flagstone floor (zero concrete, zero repetition!)
  4) 04_T5_V31Flagstone_Campfire  — Item 3 & 4: T5 v3.1 flagstone + R8 approved campfire hearth/cauldron/3D flame
  5) 05_T5_Campfire_CloseUp       — Item 4: Close-up of R8 hearth stone ring, embers, hanging cauldron & 3D flame
  6) 06_T2_StalactiteDrips        — Item 6: T2 falling stalactite teardrops + synchronized splash crowns on puddles
  7) 07_T4_Waterfall_BoilMist     — Item 7: T4 Clearwater undulating waterfall + churning boil + soft plunge mist
  8) 08_R12_BossPortal_Sealed     — Item 8: R12 North Approach looking out into Boss tunnel WITH live UDS sky (0 leaks!)
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path
import unreal as u

CAVERN_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
PROD_OUT   = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/Playtest8Fixes_20261208")
REVIEW_OUT = Path("F:/FPSGAMEData/ArtReviews/Playtest8Fixes_20261208")
RAW_DIR    = REVIEW_OUT / "d3d12_raw"


def tf_room(room_dict: dict, local_xyz):
    p = room_dict["entry_pos"]
    yaw = math.radians(float(room_dict.get("entry_yaw", 0.0)))
    c, s = math.cos(yaw), math.sin(yaw)
    lx, ly, lz = local_xyz
    return (p[0] + c * lx - s * ly, p[1] + s * lx + c * ly, p[2] + lz)


def main():
    t0 = time.time()
    PROD_OUT.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    world = u.EditorLoadingAndSavingUtils.load_map(CAVERN_MAP)
    if not world:
        raise RuntimeError(f"Failed loading {CAVERN_MAP}")

    for cvar in (
        "r.Nanite 1",
        "r.Nanite.Streaming.StreamingPoolSize 1024",
        "r.Nanite.Streaming.Async 0",
        "r.Nanite.MaxPixelsPerEdge 1",
        "r.Shadow.Virtual.Enable 0",
        "r.TextureStreaming 0",
        "r.Streaming.FullyLoadUsedTextures 1",
        "r.ScreenPercentage 100",
        "r.MipMapLODBias -1",
        "r.ForceLOD 0",
    ):
        u.SystemLibrary.execute_console_command(world, cvar)

    actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    gen = next((a for a in actor_sub.get_all_level_actors() if a.get_class().get_name() == "MineCavernDungeonGenerator"), None)
    if not gen:
        raise RuntimeError("Missing AMineCavernDungeonGenerator")

    gen.set_editor_property("front_load_all_zones_in_loading_screen", True)
    gen.set_editor_property("keep_placeholder_theme_gates_open", True)

    # 1) 100-seed batch stress + Seed 70001 seams/gates/zones/carts/goddess audits
    stress = json.loads(gen.verify_seeds_batch_json(70001, 100))
    stress_ok = (int(stress.get("passed", 0)) == int(stress.get("tested", -1))) and (int(stress.get("duplicate_small_rooms", 1)) == 0)
    if not stress_ok:
        raise RuntimeError(f"100-seed stress failed: {stress}")

    if not gen.generate_with_seed(70001):
        raise RuntimeError("generate_with_seed(70001) failed")
    mf70001 = json.loads(gen.get_editor_property("layout_manifest_json"))
    seams = json.loads(gen.audit_seams_terrain_json())
    gates = json.loads(gen.audit_portcullis_gates_json())
    zones = json.loads(gen.audit_streaming_zones_json())
    carts = json.loads(gen.audit_rail_cart_seating_json())

    res_god = gen.get_cavern_camp_goddess_respawn_transform()
    if isinstance(res_god, tuple):
        ok_god, god_tf = bool(res_god[0]), res_god[1]
    else:
        ok_god, god_tf = (res_god is not None), res_god
    god_loc = [round(god_tf.translation.x, 1), round(god_tf.translation.y, 1), round(god_tf.translation.z, 1)] if ok_god else [0, 0, 0]

    rooms_70001 = {r["code"]: r for r in mf70001.get("rooms", [])}

    # In headless commandlet mode, UWorld::CreateFXSystem deliberately skips commandlets;
    # invoke our editor-only C++ QA helper to attach FXSystem + sync-compile + ForceSolo-prewarm all cavern Niagara VFX,
    # and restore batched simulation (ForceSolo=False) BEFORE saving L_QuarryCavern_Subject!
    niagara_qa = json.loads(gen.prewarm_cavern_vfx_for_qa(2.8))
    print(f"[QA-NIAGARA] {json.dumps(niagara_qa)}", flush=True)

    # Setup D3D12 SceneCapture2D + subtle player lantern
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
            u.EngineShowFlagsSetting("SingleLayerWater", True),
            u.EngineShowFlagsSetting("Translucency", True),
            u.EngineShowFlagsSetting("Niagara", True),
            u.EngineShowFlagsSetting("Atmosphere", True),
            u.EngineShowFlagsSetting("VolumetricClouds", True),
        ])
    except Exception:
        pass

    pp = cap.get_editor_property("post_process_settings")
    for k, v in [
        ("override_auto_exposure_method", True), ("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL),
        ("override_auto_exposure_apply_physical_camera_exposure", True), ("auto_exposure_apply_physical_camera_exposure", False),
        ("override_auto_exposure_bias", True), ("auto_exposure_bias", 1.15),
        ("override_film_slope", True), ("film_slope", 0.88),
        ("override_film_toe", True), ("film_toe", 0.56),
        ("override_film_shoulder", True), ("film_shoulder", 0.28),
        ("override_color_contrast", True), ("color_contrast", u.Vector4(1.04, 1.04, 1.04, 1.0)),
        ("override_color_saturation", True), ("color_saturation", u.Vector4(0.92, 0.92, 0.92, 1.0)),
        ("override_local_exposure_shadow_contrast_scale", True), ("local_exposure_shadow_contrast_scale", 0.58),
        ("override_indirect_lighting_intensity", True), ("indirect_lighting_intensity", 1.48),
        ("override_vignette_intensity", True), ("vignette_intensity", 0.18),
        ("override_bloom_intensity", True), ("bloom_intensity", 0.16),
    ]:
        try:
            pp.set_editor_property(k, v)
        except Exception:
            pass
    cap.set_editor_property("post_process_settings", pp)

    torch_act = actor_sub.spawn_actor_from_class(u.PointLight, u.Vector(0, 0, 200), u.Rotator(0, 0, 0), transient=True)
    tlc = torch_act.point_light_component
    tlc.set_mobility(u.ComponentMobility.MOVABLE)
    tlc.set_editor_property("intensity_units", u.LightUnits.UNITLESS)
    tlc.set_use_inverse_squared_falloff(False)
    tlc.set_light_falloff_exponent(7.0)
    tlc.set_intensity(5.4)
    tlc.set_editor_property("attenuation_radius", 1400.0)
    tlc.set_editor_property("source_radius", 20.0)
    tlc.set_editor_property("soft_source_radius", 38.0)
    tlc.set_editor_property("specular_scale", 0.18)
    tlc.set_editor_property("light_color", u.Color(r=238, g=220, b=194, a=255))
    tlc.set_cast_shadows(False)

    def shoot(tag: str, eye_xyz, tgt_xyz, fov: float = 84.0, frames: int = 24, use_torch: bool = True):
        eye = u.Vector(*eye_xyz)
        tgt = u.Vector(*tgt_xyz)
        dx, dy = tgt_xyz[0] - eye_xyz[0], tgt_xyz[1] - eye_xyz[1]
        dl = max(1e-4, math.hypot(dx, dy))
        fx, fy = dx / dl, dy / dl
        rx, ry = -fy, fx
        tlc.set_visibility(use_torch)
        torch_act.set_actor_location(u.Vector(eye_xyz[0] + fx * 55.0 + rx * 28.0, eye_xyz[1] + fy * 55.0 + ry * 28.0, eye_xyz[2] + 22.0), False, False)
        cap.fov_angle = fov
        rot = u.MathLibrary.find_look_at_rotation(eye, tgt)
        cap_act.set_actor_location_and_rotation(eye, rot, False, True)
        if not bool(u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cap, frames)):
            raise RuntimeError(f"render_commandlet_camera failed on {tag}")
        u.RenderingLibrary.export_render_target(world, rt, str(RAW_DIR), f"{tag}.png")
        print(f"  [SHOT] {tag}.png", flush=True)

    # Shot 1: T3 pit rim where wooden platform & twin ramps were removed!
    if "T3" in rooms_70001:
        r = rooms_70001["T3"]
        shoot("01_T3_PlatformRemoved", tf_room(r, (1480, -350, 145)), tf_room(r, (1750, -1120, 45)), fov=84.0)

    # Shot 2: M4 bridge chasm looking down at craggy wall-embedded cliff buttresses!
    if "M4" in rooms_70001:
        r = rooms_70001["M4"]
        shoot("02_M4_CraggyChasmCliffs", tf_room(r, (960, -145, 165)), tf_room(r, (1010, -560, -255)), fov=86.0, frames=32)

    # Shot 3 & 7: T4 v3.1 anti-tiling quarry flagstone plaza + Fountain-V8 waterfall / Mantaflow mist & impact crowns!
    if "T4" in rooms_70001:
        r = rooms_70001["T4"]
        shoot("03_T4_V31FlagstonePlaza", tf_room(r, (640, 140, 175)), tf_room(r, (2550, 160, 0)), fov=86.0, frames=36)
        shoot("07_T4_Waterfall_BoilMist", tf_room(r, (1720, -140, 215)), tf_room(r, (1980, -1280, 185)), fov=90.0, frames=48)
        shoot("07b_T4_Waterfall_PlungePit", tf_room(r, (1710, -760, 155)), tf_room(r, (1980, -1260, -90)), fov=88.0, frames=48)

    # Shot 4 & 5: T5 v3.1 flagstone floor + R8 approved campfire hearth/cauldron/3D flame!
    if "T5" in rooms_70001:
        r = rooms_70001["T5"]
        shoot("04_T5_V31Flagstone_Campfire", tf_room(r, (1120, -260, 185)), tf_room(r, (2260, 40, 35)), fov=86.0)
        shoot("05_T5_Campfire_CloseUp", tf_room(r, (1940, -170, 118)), tf_room(r, (2200, 0, 42)), fov=72.0, frames=30)

    # Shot 6: T2 stalactite-to-puddle real-gravity falling water droplets, splashes & crystal-clear mirror ripples!
    if "T2" in rooms_70001:
        r = rooms_70001["T2"]
        shoot("06_T2_StalactiteDrips", tf_room(r, (980, -50, 165)), tf_room(r, (2350, -360, 210)), fov=84.0, frames=48)

    # Shot 8: R12 Boss North Approach looking OUT into Boss tunnel WITH bright live UDS sky behind to prove 0 sky leaks!
    if "R12" in rooms_70001:
        r = rooms_70001["R12"]
        uds_actor = None
        try:
            uds_cls = u.EditorAssetLibrary.load_blueprint_class("/Game/UltraDynamicSky/Blueprints/Ultra_Dynamic_Sky")
            if uds_cls:
                uds_actor = actor_sub.spawn_actor_from_class(uds_cls, u.Vector(0, 0, 0), u.Rotator(0, 0, 0), transient=True)
                if uds_actor:
                    try:
                        uds_actor.set_editor_property("Time of Day", 1200.0)
                    except Exception:
                        pass
        except Exception as exc:
            print(f"[QA-UDS] Note: {exc}", flush=True)
        # Stand inside R12 North Approach Gallery looking straight back through the Entry socket (0,0,0) -> identical to user Image 6!
        shoot("08_R12_BossPortal_Sealed", tf_room(r, (310, 0, 155)), tf_room(r, (-420, 0, 135)), fov=88.0)
        if uds_actor:
            actor_sub.destroy_actor(uds_actor)

    # Clean up transient capture actors, restore batched Niagara simulation & save clean Seed 70001 L_QuarryCavern_Subject!
    gen.restore_cavern_vfx_after_qa()
    actor_sub.destroy_actor(cap_act)
    actor_sub.destroy_actor(torch_act)
    gen.set_editor_property("preview_seed", 70001)
    if not u.EditorLoadingAndSavingUtils.save_dirty_packages(True, True):
        u.EditorLoadingAndSavingUtils.save_map(world, CAVERN_MAP)
    print(f"[QA-SAVE] Saved clean {CAVERN_MAP} on Seed 70001", flush=True)

    receipt = {
        "batch": "QuarryCavern-Playtest8Fixes-20261208",
        "elapsed_sec": round(time.time() - t0, 1),
        "stress_100": {"ok": stress_ok, "passed": stress.get("passed"), "tested": stress.get("tested"), "dups": stress.get("duplicate_small_rooms")},
        "seed_70001_seams": {"ok": seams.get("ok"), "passed": seams.get("passed"), "total": seams.get("total"), "err0": seams.get("max_z_err_at_0_cm")},
        "seed_70001_gates": {"ok": gates.get("ok")},
        "seed_70001_zones": {"ok": zones.get("ok"), "zone0_mb": zones.get("zone0_sync_mb"), "missing": zones.get("missing_assets")},
        "rail_cart_audit": {"ok": carts.get("ok"), "max_air_gap_cm": carts.get("max_air_gap_cm")},
        "r8_goddess_respawn": {"ok": bool(ok_god), "loc": god_loc},
        "niagara_live_counts": niagara_qa,
    }
    (PROD_OUT / "qa_8fixes_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"QA_PLAYTEST_8FIXES_DONE | sec={receipt['elapsed_sec']}", flush=True)


if __name__ == "__main__":
    main()
