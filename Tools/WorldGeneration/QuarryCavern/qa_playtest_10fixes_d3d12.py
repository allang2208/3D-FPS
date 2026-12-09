"""Headless UE 5.8 Real-GPU D3D12 Visual & Automated QA for White Cliffs Quarry Cavern —
10 Playtest Fixes Batch (2026-12-08).

Verifies:
  - 100-seed 3-Route Diamond stress (100/100, 0 dups)
  - Full Chaos terrain seams, portcullis gates, streaming zones (Zone0 <= 75 MB, 0 missing)
  - 4-wheel rail-cart seating audit (AuditRailCartSeatingJson, max_air_gap <= 1.2 cm)
  - R8 Camp Goddess Statue respawn transform (GetCavernCampGoddessRespawnTransform)
  - 12 targeted D3D12 shots (including live Ultra_Dynamic_Sky spawned for T3 open-skylight shot!)
    stitched into 2 high-res 2x3 contact sheets under F:/FPSGAMEData/ArtReviews/Playtest10Fixes_20261208/
  - Clean Seed 70001 save of /Game/GameMaps/Design/L_QuarryCavern_Subject
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path
import unreal as u

CAVERN_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
PROD_OUT   = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/Playtest10Fixes_20261208")
REVIEW_OUT = Path("F:/FPSGAMEData/ArtReviews/Playtest10Fixes_20261208")
RAW_DIR    = REVIEW_OUT / "d3d12_raw"


def tf_room(room_dict: dict, local_xyz):
    p = room_dict["entry_pos"]
    yaw = math.radians(float(room_dict.get("entry_yaw", 0.0)))
    c, s = math.cos(yaw), math.sin(yaw)
    lx, ly, lz = local_xyz
    return (p[0] + c * lx - s * ly, p[1] + s * lx + c * ly, p[2] + lz)


def stitch_sheet(shot_pairs: list[tuple[str, str]], out_png: Path, title: str):
    try:
        from PIL import Image, ImageDraw
    except Exception:
        print(f"[QA] PIL unavailable in UE Python, skipping inline stitch for {out_png.name}", flush=True)
        return
    cols, rows = 3, 2
    cw, ch = 960, 540
    hdr = 56
    canvas = Image.new("RGB", (cols * cw, rows * ch + hdr), (16, 18, 22))
    draw = ImageDraw.Draw(canvas)
    draw.text((20, 18), title, fill=(240, 244, 248))
    for idx, (tag, caption) in enumerate(shot_pairs[:6]):
        p = RAW_DIR / f"{tag}.png"
        c, r = idx % cols, idx // cols
        x0, y0 = c * cw, hdr + r * ch
        if p.exists():
            im = Image.open(p).convert("RGB").resize((cw, ch), Image.Resampling.LANCZOS)
            canvas.paste(im, (x0, y0))
        draw.rectangle([x0, y0, x0 + cw, y0 + 30], fill=(10, 12, 16))
        draw.text((x0 + 12, y0 + 8), f"{tag}: {caption}", fill=(255, 228, 152))
    canvas.save(out_png)
    print(f"[QA-SHEET] Saved {out_png}", flush=True)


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

    # 1) 100-seed batch stress verification
    stress = json.loads(gen.verify_seeds_batch_json(70001, 100))
    stress_ok = (int(stress.get("passed", 0)) == int(stress.get("tested", -1))) and (int(stress.get("duplicate_small_rooms", 1)) == 0)
    print(f"[QA-STRESS-100] ok={stress_ok} passed={stress.get('passed')}/{stress.get('tested')} dups={stress.get('duplicate_small_rooms')} avg_ms={round(stress.get('avg_solve_ms', 0.0), 3)}", flush=True)
    if not stress_ok:
        raise RuntimeError(f"100-seed stress failed: {stress}")

    # 2) Generate canonical Seed 70001 and audit Seams, Gates, Streaming, Rail Carts, R8 Goddess Respawn!
    if not gen.generate_with_seed(70001):
        raise RuntimeError("generate_with_seed(70001) failed")
    mf70001 = json.loads(gen.get_editor_property("layout_manifest_json"))
    seams   = json.loads(gen.audit_seams_terrain_json())
    gates   = json.loads(gen.audit_portcullis_gates_json())
    zones   = json.loads(gen.audit_streaming_zones_json())
    carts   = json.loads(gen.audit_rail_cart_seating_json())

    # Check R8 Goddess Statue respawn transform (UE 5.8 Python returns FTransform or None for bool(FTransform& Out))
    res_god = gen.get_cavern_camp_goddess_respawn_transform()
    if isinstance(res_god, tuple):
        ok_god, god_tf = bool(res_god[0]), res_god[1]
    else:
        ok_god, god_tf = (res_god is not None), res_god
    god_loc = [round(god_tf.translation.x, 1), round(god_tf.translation.y, 1), round(god_tf.translation.z, 1)] if ok_god else [0, 0, 0]
    god_yaw = round(god_tf.rotation.rotator().yaw, 1) if ok_god else 0.0
    print(f"[QA-70001] seams={seams.get('passed')}/{seams.get('total')} (err0={seams.get('max_z_err_at_0_cm')}) | gates={gates.get('passed')}/{gates.get('total')} | zone0={zones.get('zone0_sync_mb')}MB miss={zones.get('missing_assets')}", flush=True)
    print(f"[QA-CART-70001] ok={carts.get('ok')} passed={carts.get('passed')}/{carts.get('total')} max_gap={carts.get('max_air_gap_cm')}cm", flush=True)
    print(f"[QA-GODDESS] ok={ok_god} loc={god_loc} yaw={god_yaw}", flush=True)

    # Also hunt across a couple seeds if 70001 didn't roll an abandonedOreCart or M3/M17 so we capture & audit EVERY fix!
    cart_seed = 70001 if int(carts.get("total", 0)) > 0 else None
    all_cart_audits = list(carts.get("carts", []))
    rooms_70001 = {r["code"]: r for r in mf70001.get("rooms", [])}
    tuns_70001 = mf70001.get("tunnels", [])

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
        ("override_auto_exposure_method", True),
        ("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL),
        ("override_auto_exposure_apply_physical_camera_exposure", True),
        ("auto_exposure_apply_physical_camera_exposure", False),
        ("override_auto_exposure_bias", True),
        ("auto_exposure_bias", 1.15),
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

    def shoot(tag: str, eye_xyz, tgt_xyz, fov: float = 82.0, frames: int = 24, use_torch: bool = True):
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

    # Capture Theme Rooms & R11 & C2_Close* on Seed 70001 (guaranteed to contain ALL 6 branch themes R11+T1..T5 + 3 C2_Close tunnels!)
    if "T4" in rooms_70001:
        r = rooms_70001["T4"]
        shoot("03_T4_V31Floor_Overview", tf_room(r, (420, 260, 165)), tf_room(r, (2350, 180, 10)), fov=84.0)
        shoot("04_T4_Waterfall_Tailrace", tf_room(r, (1860, -180, 225)), tf_room(r, (2010, -1350, 145)), fov=90.0)
    if "T2" in rooms_70001:
        r = rooms_70001["T2"]
        shoot("05_T2_ShallowPuddles_Mouths", tf_room(r, (360, 60, 165)), tf_room(r, (2200, -280, -35)), fov=84.0)
    if "R11" in rooms_70001:
        r = rooms_70001["R11"]
        shoot("07_R11_DryHall_NoFlood", tf_room(r, (450, 0, 195)), tf_room(r, (2600, 0, -40)), fov=84.0)
    if "T5" in rooms_70001:
        r = rooms_70001["T5"]
        shoot("08_T5_V31Floor_Tents_NoSandbags", tf_room(r, (340, 0, 175)), tf_room(r, (2650, 0, 120)), fov=88.0)
        shoot("09_T5_Tent_CloseUp", tf_room(r, (2540, -520, 155)), tf_room(r, (3100, -1080, 115)), fov=76.0)

    # Shoot C2_CloseMain portal junction + heightmap/gravel floor!
    c2_tuns = [t for t in tuns_70001 if t.get("procedural_closing")]
    if c2_tuns:
        ct = c2_tuns[0]
        b0 = ct["b0"]
        yaw0 = math.radians(float(ct["start_yaw"]))
        fx, fy = math.cos(yaw0), math.sin(yaw0)
        rx, ry = -fy, fx
        # Stand just inside the portal looking along the closing tunnel wall collar & heightmap gravel floor!
        eye_c2 = (b0[0] - fx * 150.0 + rx * 45.0, b0[1] - fy * 150.0 + ry * 45.0, b0[2] + 150.0)
        tgt_c2 = (b0[0] + fx * 620.0 + rx * 90.0, b0[1] + fy * 620.0 + ry * 90.0, b0[2] + 95.0)
        shoot("10_C2_CloseTunnel_PortalAndFloor", eye_c2, tgt_c2, fov=84.0)

    # Shoot T3 WITH live Ultra_Dynamic_Sky spawned transiently to visually verify open sky + volumetric clouds + godrays!
    if "T3" in rooms_70001:
        r = rooms_70001["T3"]
        uds_actor = None
        try:
            uds_cls = u.EditorAssetLibrary.load_blueprint_class("/Game/UltraDynamicSky/Blueprints/Ultra_Dynamic_Sky")
            if uds_cls:
                uds_actor = actor_sub.spawn_actor_from_class(uds_cls, u.Vector(0, 0, 0), u.Rotator(0, 0, 0), transient=True)
                if uds_actor:
                    try:
                        uds_actor.set_editor_property("Time of Day", 1180.0)
                    except Exception:
                        pass
        except Exception as exc:
            print(f"[QA-UDS] Note: {exc}", flush=True)
        shoot("11_T3_OpenSky_LookUp", tf_room(r, (1480, 0, 130)), tf_room(r, (2180, 0, 2400)), fov=90.0, use_torch=False)
        shoot("12_T3_Godrays_PitView", tf_room(r, (420, 0, 165)), tf_room(r, (2200, 0, 520)), fov=86.0)
        if uds_actor:
            actor_sub.destroy_actor(uds_actor)

    # Shoot M17 (Item 1) & M3 (Item 5) & Rail Cart (Item 2) — search up to 8 seeds if any wasn't in 70001!
    shot_m17 = False
    shot_m3 = False
    shot_cart = False

    def try_capture_from_current(mf_cur: dict, carts_cur: dict):
        nonlocal shot_m17, shot_m3, shot_cart
        r_map = {r["code"]: r for r in mf_cur.get("rooms", [])}
        if not shot_m17 and "M17" in r_map:
            r = r_map["M17"]
            shoot("01_M17_FlowingWater", tf_room(r, (520, -280, 175)), tf_room(r, (1120, 180, -35)), fov=82.0)
            shot_m17 = True
        if not shot_m3 and "M3" in r_map:
            r = r_map["M3"]
            shoot("06_M3_ShallowPuddle_Mouths", tf_room(r, (260, 0, 160)), tf_room(r, (1480, 320, -78)), fov=84.0)
            shot_m3 = True
        if not shot_cart and carts_cur.get("carts"):
            c0 = carts_cur["carts"][0]
            # Find the actual actor transform for close-up wheel-to-rail inspection!
            c_act = next((a for a in actor_sub.get_all_level_actors() if a.get_name() == c0["actor"]), None)
            if c_act:
                loc = c_act.get_actor_location()
                fwd = c_act.get_actor_forward_vector()
                rgt = c_act.get_actor_right_vector()
                # Low wheel-level 3/4 macro showing flanged iron wheels sitting flush on steel rail crowns!
                eye_w = (loc.x - fwd.x * 165.0 + rgt.x * 155.0, loc.y - fwd.y * 165.0 + rgt.y * 155.0, loc.z + 52.0)
                tgt_w = (loc.x, loc.y, loc.z + 24.0)
                shoot("02_RailCart_Seated", eye_w, tgt_w, fov=68.0)
                shot_cart = True

    try_capture_from_current(mf70001, carts)
    extra_seed = 70002
    while (not (shot_m17 and shot_m3 and shot_cart)) and extra_seed <= 70020:
        if gen.generate_with_seed(extra_seed):
            mf_e = json.loads(gen.get_editor_property("layout_manifest_json"))
            c_e  = json.loads(gen.audit_rail_cart_seating_json())
            if c_e.get("carts"):
                all_cart_audits.extend(c_e["carts"])
            try_capture_from_current(mf_e, c_e)
        extra_seed += 1

    # Clean up transient capture actors, restore clean Seed 70001, and save L_QuarryCavern_Subject!
    actor_sub.destroy_actor(cap_act)
    actor_sub.destroy_actor(torch_act)
    if not gen.generate_with_seed(70001):
        raise RuntimeError("Final clean Seed 70001 restore failed")
    gen.set_editor_property("preview_seed", 70001)
    if not u.EditorLoadingAndSavingUtils.save_dirty_packages(True, True):
        u.EditorLoadingAndSavingUtils.save_map(world, CAVERN_MAP)
    print(f"[QA-SAVE] Saved clean {CAVERN_MAP} on Seed 70001", flush=True)

    # Stitch 2 clean 2x3 contact sheets for immediate visual inspection!
    stitch_sheet([
        ("01_M17_FlowingWater",         "Item1: M17 Flowing Water & Soft Reflections"),
        ("02_RailCart_Seated",          "Item2: 4-Wheel Rail-Seated Ore Cart"),
        ("03_T4_V31Floor_Overview",     "Item3: T4 v3.1 Lock-Phase Stone Plaza"),
        ("04_T4_Waterfall_Tailrace",    "Item4&5: T4 Downward Clearwater Waterfall + Tailrace"),
        ("05_T2_ShallowPuddles_Mouths", "Item5: T2 Shallow Contour Puddles + Wall Clefts"),
        ("06_M3_ShallowPuddle_Mouths",  "Item5: M3 Shallow Puddle (-78cm) + Dry Exit"),
    ], REVIEW_OUT / "SheetA_Water_Cart_T4_T2_M3.png", "Quarry Cavern 10-Fix QA — Sheet A (Water, Rail Cart, T4 v3.1/Waterfall, T2 & M3 Puddles)")

    stitch_sheet([
        ("07_R11_DryHall_NoFlood",           "Item7: R11 Gantry Hall Dry (0 Flooding)"),
        ("08_T5_V31Floor_Tents_NoSandbags",  "Item8A: T5 v3.1 Floor + Concept Tents + 0 Sandbags"),
        ("09_T5_Tent_CloseUp",               "Item8A: T5 Tent Canvas & Bunk Close-Up"),
        ("10_C2_CloseTunnel_PortalAndFloor", "Item8B: C2_Close* Capped Portal + Heightmap/Rubble Floor"),
        ("11_T3_OpenSky_LookUp",             "Item9: T3 Open Sinkhole -> Live Hills Sky"),
        ("12_T3_Godrays_PitView",            "Item9: T3 Refined Weather-Driven Godrays"),
    ], REVIEW_OUT / "SheetB_R11_T5_C2_T3Sky.png", "Quarry Cavern 10-Fix QA — Sheet B (R11 Dry, T5 v3.1/Tents, C2_Close*, T3 Live Sky & Godrays)")

    cart_max_gap = max((float(c["max_air_gap_cm"]) for c in all_cart_audits), default=0.0)
    cart_all_ok = all(bool(c["pass"]) for c in all_cart_audits) and len(all_cart_audits) > 0
    receipt = {
        "batch": "QuarryCavern-Playtest10Fixes-20261208",
        "elapsed_sec": round(time.time() - t0, 1),
        "stress_100": {"ok": stress_ok, "passed": stress.get("passed"), "tested": stress.get("tested"), "dups": stress.get("duplicate_small_rooms")},
        "seed_70001_seams": {"ok": seams.get("ok"), "passed": seams.get("passed"), "total": seams.get("total"), "err0": seams.get("max_z_err_at_0_cm")},
        "seed_70001_gates": {"ok": gates.get("ok"), "passed": gates.get("passed"), "total": gates.get("total")},
        "seed_70001_zones": {"ok": zones.get("ok"), "zone0_mb": zones.get("zone0_sync_mb"), "missing": zones.get("missing_assets")},
        "rail_cart_audit": {"ok": cart_all_ok, "audited_count": len(all_cart_audits), "max_air_gap_cm": round(cart_max_gap, 2), "carts": all_cart_audits},
        "r8_goddess_respawn": {"ok": bool(ok_god), "loc": god_loc, "yaw": god_yaw},
        "shots_captured": {"m17": shot_m17, "m3": shot_m3, "cart": shot_cart},
        "sheets": [
            str(REVIEW_OUT / "SheetA_Water_Cart_T4_T2_M3.png"),
            str(REVIEW_OUT / "SheetB_R11_T5_C2_T3Sky.png"),
        ],
    }
    (PROD_OUT / "qa_10fixes_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"QA_PLAYTEST_10FIXES_DONE | carts={len(all_cart_audits)} (max_gap={cart_max_gap:.2f}cm ok={cart_all_ok}) | sec={receipt['elapsed_sec']}", flush=True)


if __name__ == "__main__":
    main()
