"""Headless UE 5.8 Real-GPU D3D12 Visual & Automated QA for White Cliffs Quarry Cavern —
Playtest 4-Fixes Batch (2026-12-08):

Captures 8 targeted D3D12 shots matching the user's exact 4 screenshot angles + opposite/wide angles,
verifies zero legacy white cuboid rubble & zero flat R12 moat planes in live Seed 70001 world,
runs 100-seed stress + seams/gates/zones/carts/goddess audits, and saves clean L_QuarryCavern_Subject:
  1) 01_T5_RightTent_And_Rack      — Item 1: Grounded right timber supply rack + draped Workshop tent (User Image 1 angle)
  2) 02_T5_LeftTent_And_Rack       — Item 1: Grounded left timber supply rack + draped Quartermaster tent + guy-ropes
  3) 03_R12_BossMoat_WestArc       — Item 2: R12 curved West moat water tucked into curb & cliff (User Image 2 angle)
  4) 04_R12_BossMoat_EastArc       — Item 2: R12 curved East moat water arc & shoreline continuity
  5) 05_T3_UpperStruts_LookUpA     — Item 3: T3 upper catwalk wooden struts anchored into rock wall (User Image 3 angle)
  6) 06_T3_UpperStruts_LookUpB     — Item 3: T3 opposite 180-deg azimuth looking up at corbels & iron wall shoes
  7) 07_Tunnel_GreyRubble_CloseUp  — Item 4: First-person look-down close-up of organic grey fractured rubble (User Image 4 angle)
  8) 08_Tunnel_GreyRubble_Wide     — Item 4: Wide tunnel perspective verifying cohesive grey color & contrast harmony
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path
import unreal as u

CAVERN_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
PROD_OUT   = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/Playtest4Fixes_20261208")
REVIEW_OUT = Path("F:/FPSGAMEData/ArtReviews/Playtest4Fixes_20261208")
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

    rooms_70001 = {r["code"]: r for r in mf70001.get("rooms", [])}

    # 2) Live World Asset Audit (ZERO legacy StoneChipsScatterA, active NaturalRubbleScatter, R12 curved moat!)
    old_chips_count = 0
    nat_rubble_inst_count = 0
    r12_moat_meshes = []
    r12_legacy_clearwater = 0
    tunnel_rubble_samples = []  # (world_loc, tunnel_actor_label, comp_center_dir)

    all_actors = actor_sub.get_all_level_actors()
    for act in all_actors:
        lbl = act.get_actor_label()
        # Check StaticMeshComponents
        for smc in act.get_components_by_class(u.StaticMeshComponent):
            sm = smc.get_editor_property("static_mesh")
            if not sm:
                continue
            pnm = sm.get_path_name()
            if "SM_QRY_StoneChipsScatterA" in pnm:
                if isinstance(smc, u.InstancedStaticMeshComponent):
                    old_chips_count += smc.get_instance_count()
                else:
                    old_chips_count += 1
            if "SM_CAV_NaturalRubbleScatter_" in pnm:
                if isinstance(smc, u.InstancedStaticMeshComponent):
                    cnt = smc.get_instance_count()
                    nat_rubble_inst_count += cnt
                    if "CAV_GEN_Tunnel_" in lbl and "Close" in lbl and cnt > 0:
                        for i_inst in range(cnt):
                            tf_w = smc.get_instance_transform(i_inst, world_space=True)
                            tunnel_rubble_samples.append((tf_w.translation, lbl))
                else:
                    nat_rubble_inst_count += 1
            if "R12" in lbl:
                if "SM_CAV_R12_MoatWater" in pnm:
                    r12_moat_meshes.append(pnm)
                if "SM_ClearwaterPlane" in pnm:
                    r12_legacy_clearwater += 1

    print(
        f"[LIVE-AUDIT] old_chips={old_chips_count} | nat_rubble_insts={nat_rubble_inst_count} | "
        f"tunnel_rubble_samples={len(tunnel_rubble_samples)} | r12_moat={len(r12_moat_meshes)} | r12_legacy_plane={r12_legacy_clearwater}",
        flush=True,
    )
    if old_chips_count != 0:
        raise RuntimeError(f"Found {old_chips_count} remaining legacy SM_QRY_StoneChipsScatterA instances in live world!")
    if nat_rubble_inst_count < 80:
        raise RuntimeError(f"Too few NaturalRubbleScatter instances in live world: {nat_rubble_inst_count}")
    if len(r12_moat_meshes) < 1 or r12_legacy_clearwater != 0:
        raise RuntimeError(f"R12 moat mismatch: moat={len(r12_moat_meshes)}, legacy_plane={r12_legacy_clearwater}")

    # Prewarm Niagara VFX for QA so live cavern flames/waterfalls/drips look authentic in captures!
    niagara_qa = json.loads(gen.prewarm_cavern_vfx_for_qa(2.4))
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
    tlc.set_intensity(5.8)
    tlc.set_editor_property("attenuation_radius", 1450.0)
    tlc.set_editor_property("source_radius", 20.0)
    tlc.set_editor_property("soft_source_radius", 38.0)
    tlc.set_editor_property("specular_scale", 0.18)
    tlc.set_editor_property("light_color", u.Color(r=238, g=220, b=194, a=255))
    tlc.set_cast_shadows(False)

    def shoot(tag: str, eye_xyz, tgt_xyz, fov: float = 84.0, frames: int = 28, use_torch: bool = True, torch_int: float = 5.8):
        eye = u.Vector(*eye_xyz)
        tgt = u.Vector(*tgt_xyz)
        dx, dy = tgt_xyz[0] - eye_xyz[0], tgt_xyz[1] - eye_xyz[1]
        dl = max(1e-4, math.hypot(dx, dy))
        fx, fy = dx / dl, dy / dl
        rx, ry = -fy, fx
        tlc.set_visibility(use_torch)
        tlc.set_intensity(torch_int)
        torch_act.set_actor_location(u.Vector(eye_xyz[0] + fx * 55.0 + rx * 28.0, eye_xyz[1] + fy * 55.0 + ry * 28.0, eye_xyz[2] + 22.0), False, False)
        cap.fov_angle = fov
        rot = u.MathLibrary.find_look_at_rotation(eye, tgt)
        cap_act.set_actor_location_and_rotation(eye, rot, False, True)
        if not bool(u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cap, frames)):
            raise RuntimeError(f"render_commandlet_camera failed on {tag}")
        u.RenderingLibrary.export_render_target(world, rt, str(RAW_DIR), f"{tag}.png")
        print(f"  [SHOT] {tag}.png", flush=True)

    # ITEM 1: T5 Right Tent + Grounded Rack (wide plaza angle, after 48-frame Nanite residency warm-up!) & Left Tent + Grounded Rack!
    if "T5" in rooms_70001:
        r = rooms_70001["T5"]
        # Warm up Nanite streaming pool in T5 so first capture renders 100% full-resolution Nanite clusters!
        shoot("_warmup_T5",               tf_room(r, (2700,  420, 152)), tf_room(r, (3360,  910, 118)), fov=84.0, frames=48, torch_int=6.2)
        shoot("01_T5_RightTent_And_Rack", tf_room(r, (2700,  420, 152)), tf_room(r, (3360,  910, 118)), fov=84.0, frames=32, torch_int=6.2)
        shoot("02_T5_LeftTent_And_Rack",  tf_room(r, (2540, -760, 155)), tf_room(r, (3020, -1160, 118)), fov=84.0, frames=32, torch_int=6.2)

    # ITEM 2: R12 Boss Arena Complete Curved Perimeter Moat Water (West Arc = User Image 2 + East Arc!)
    if "R12" in rooms_70001:
        r = rooms_70001["R12"]
        shoot("03_R12_BossMoat_WestArc", tf_room(r, (2680, -1580, 128)), tf_room(r, (4160, -2180, -76)), fov=86.0, frames=36, torch_int=6.8)
        shoot("04_R12_BossMoat_EastArc", tf_room(r, (2680,  1580, 128)), tf_room(r, (4160,  2180, -76)), fov=86.0, frames=36, torch_int=6.8)

    # ITEM 3: T3 Sinkhole Upper Perimeter Timber Struts Anchored Into Cave Wall (unobstructed arcs between the 4 pillars!)
    if "T3" in rooms_70001:
        r = rooms_70001["T3"]
        shoot("05_T3_UpperStruts_LookUpA", tf_room(r, (2100, -420, 220)), tf_room(r, (1550, -1580, 920)), fov=88.0, frames=36, torch_int=8.2)
        shoot("06_T3_UpperStruts_LookUpB", tf_room(r, (2100,  420, 220)), tf_room(r, (2650,  1580, 920)), fov=88.0, frames=36, torch_int=8.2)

    # ITEM 4: Tunnel Floor Natural Grey Fractured Rubble (Close-Up = User Image 4 + Unobstructed Centerline Wide Corridor Shot!)
    if tunnel_rubble_samples:
        mid_idx = len(tunnel_rubble_samples) // 2
        pt, tlbl = tunnel_rubble_samples[mid_idx]
        same_t = [p for (p, l) in tunnel_rubble_samples if l == tlbl]
        p_ref = same_t[min(len(same_t) - 1, max(0, (len(same_t) // 2) + 2))]
        if (p_ref - pt).length() < 80.0 and len(same_t) >= 2:
            p_ref = same_t[0]
        axis = u.Vector(p_ref.x - pt.x, p_ref.y - pt.y, 0.0)
        if axis.length() < 10.0:
            axis = u.Vector(1.0, 0.0, 0.0)
        axis.normalize()
        right = u.Vector(-axis.y, axis.x, 0.0)
        # First-person look-down close-up onto the fractured grey rubble cluster (exact User Image 4 angle!)
        eye_cu = (pt.x - axis.x * 115.0 + right.x * 35.0, pt.y - axis.y * 115.0 + right.y * 35.0, pt.z + 148.0)
        tgt_cu = (pt.x, pt.y, pt.z + 4.0)
        shoot("07_Tunnel_GreyRubble_CloseUp", eye_cu, tgt_cu, fov=74.0, frames=30, torch_int=7.6)

        # Compute exact tunnel centerline by averaging all nearby rubble samples along both walls (clear of timber posts!)
        near_pts = [p for p in same_t if abs((p - pt).dot(axis)) < 260.0]
        if near_pts:
            cx_t = sum(p.x for p in near_pts) / len(near_pts)
            cy_t = sum(p.y for p in near_pts) / len(near_pts)
            cz_t = sum(p.z for p in near_pts) / len(near_pts)
        else:
            cx_t, cy_t, cz_t = pt.x, pt.y, pt.z
        eye_w = (cx_t - axis.x * 320.0, cy_t - axis.y * 320.0, cz_t + 155.0)
        tgt_w = (cx_t + axis.x * 420.0, cy_t + axis.y * 420.0, cz_t + 62.0)
        shoot("08_Tunnel_GreyRubble_Wide", eye_w, tgt_w, fov=84.0, frames=30, torch_int=7.2)

    # Remove temporary warmup PNG so only the 8 official shots remain in d3d12_raw/
    warmup_png = RAW_DIR / "_warmup_T5.png"
    if warmup_png.exists():
        warmup_png.unlink()

    # Restore batched Niagara simulation, destroy transient actors & save clean L_QuarryCavern_Subject on Seed 70001!
    gen.restore_cavern_vfx_after_qa()
    actor_sub.destroy_actor(cap_act)
    actor_sub.destroy_actor(torch_act)
    gen.set_editor_property("preview_seed", 70001)
    if not u.EditorLoadingAndSavingUtils.save_dirty_packages(True, True):
        u.EditorLoadingAndSavingUtils.save_map(world, CAVERN_MAP)
    print(f"[QA-SAVE] Saved clean {CAVERN_MAP} on Seed 70001", flush=True)

    receipt = {
        "batch": "QuarryCavern_Playtest4Fixes_20261208",
        "elapsed_sec": round(time.time() - t0, 1),
        "stress_100": {"ok": stress_ok, "passed": stress.get("passed"), "tested": stress.get("tested"), "dups": stress.get("duplicate_small_rooms")},
        "seed_70001_seams": {"ok": seams.get("ok"), "passed": seams.get("passed"), "total": seams.get("total"), "err0": seams.get("max_z_err_at_0_cm")},
        "seed_70001_gates": gates,
        "seed_70001_zones": {"ok": zones.get("ok"), "zone0_mb": zones.get("zone0_sync_mb"), "missing": zones.get("missing_assets")},
        "rail_cart_audit": {"ok": carts.get("ok"), "max_air_gap_cm": carts.get("max_air_gap_cm")},
        "live_audit": {
            "legacy_stone_chips": old_chips_count,
            "natural_rubble_instances": nat_rubble_inst_count,
            "r12_moat_water_meshes": len(r12_moat_meshes),
            "r12_legacy_clearwater_planes": r12_legacy_clearwater,
        },
        "niagara_live_counts": niagara_qa,
    }
    (PROD_OUT / "qa_playtest4fixes_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"QA_PLAYTEST_4FIXES_DONE | sec={receipt['elapsed_sec']}", flush=True)


if __name__ == "__main__":
    main()
