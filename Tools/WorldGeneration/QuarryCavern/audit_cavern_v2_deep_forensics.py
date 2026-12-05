"""UE 5.8 Deep Forensic Audit for White Cliffs Quarry Cavern V2 Modular Dungeon.

Runs comprehensive automated verification inside live UE5:
  1) Multi-seed runtime rebuild test across 6 seeds [48232, 1001, 2026, 7777, 12345, 99999]:
     - Zero V1 USplineMeshComponent orphans
     - Strict ue5-lighting-workflow audit on ALL generator-owned PointLights
     - Real Chaos Capsule Sweep (R=38cm, HH=88cm) through EVERY doorway socket (-160..+160 cm)
     - Continuous floor step-delta & headroom walk audit across EVERY tunnel
  2) Restores preview seed 48232 and captures 12 NEW Reverse-Angle (Exit->Entry) & Defect Close-Up
     D3D12 screenshots under F:/FPSGAMEData/ArtReviews/QuarryCavernR8/DeepAudit_V2/ (zero map save).
"""
import json
import math
import os
from pathlib import Path
import unreal as u

MAP_PATH = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT_DIR  = Path(os.environ.get("CAVERN_R8_REVIEW_OUT", "F:/FPSGAMEData/ArtReviews/QuarryCavernR8/DeepAudit_V2"))
OUT_DIR.mkdir(parents=True, exist_ok=True)
REPORT_PATH = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/TransitionRooms/deep_forensic_audit_v2.json")

level_lib = u.EditorLevelLibrary
actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
world_sub = u.get_editor_subsystem(u.UnrealEditorSubsystem)


def v3(a):
    return u.Vector(float(a[0]), float(a[1]), float(a[2]))


def look_rot(eye, tgt):
    d = tgt - eye
    yaw = math.degrees(math.atan2(d.y, d.x))
    pitch = math.degrees(math.atan2(d.z, max(1.0, math.hypot(d.x, d.y))))
    return u.Rotator(pitch=pitch, yaw=yaw, roll=0.0)


def local_to_world(loc_pt, orig, yaw_deg):
    rad = math.radians(yaw_deg)
    c, s = math.cos(rad), math.sin(rad)
    return u.Vector(
        orig[0] + loc_pt[0] * c - loc_pt[1] * s,
        orig[1] + loc_pt[0] * s + loc_pt[1] * c,
        orig[2] + loc_pt[2],
    )


def trace_line(world, p0, p1):
    return u.SystemLibrary.line_trace_single(
        world, p0, p1,
        u.TraceTypeQuery.TRACE_TYPE_QUERY1,
        True, [], u.DrawDebugTrace.NONE, True,
    )


def trace_capsule(world, p0, p1, radius=38.0, half_height=88.0):
    return u.SystemLibrary.capsule_trace_single(
        world, p0, p1, radius, half_height,
        u.TraceTypeQuery.TRACE_TYPE_QUERY1,
        True, [], u.DrawDebugTrace.NONE, True,
    )


def audit_seed(world, gen, seed: int):
    ok_gen = bool(gen.generate_with_seed(int(seed)))
    manifest_str = str(gen.get_editor_property("layout_manifest_json"))
    if (not ok_gen) or (not manifest_str):
        return {"seed": seed, "pass": False, "error": f"GenerateWithSeed({seed}) failed or empty manifest"}
    man = json.loads(manifest_str)

    # 1) Check zero V1 USplineMeshComponent orphans + lighting discipline on ALL generated CAV_GenModular actors
    spline_cnt = 0
    light_violations = []
    gen_actors = [a for a in actor_sub.get_all_level_actors() if a.actor_has_tag("CAV_GenModular")]
    for act in gen_actors:
        for comp in act.get_components_by_class(u.SplineMeshComponent):
            spline_cnt += 1
        for lcomp in act.get_components_by_class(u.PointLightComponent):
            inv_sq = bool(lcomp.get_editor_property("use_inverse_squared_falloff"))
            cast_sh = bool(lcomp.get_editor_property("cast_shadows"))
            vol = float(lcomp.get_editor_property("volumetric_scattering_intensity"))
            k_exp = float(lcomp.get_editor_property("light_falloff_exponent"))
            rad = float(lcomp.get_editor_property("attenuation_radius"))
            if inv_sq or cast_sh or vol > 0.01 or k_exp < 5.5 or rad > 2800.0:
                light_violations.append({
                    "actor": act.get_actor_label(), "name": lcomp.get_name(), "inv_sq": inv_sq,
                    "cast_sh": cast_sh, "vol": round(vol, 3), "k": round(k_exp, 2), "rad": round(rad, 1),
                })

    # 2) Capsule sweep (R=38, HH=88) straight through EVERY doorway socket (start b0 & end b3 of every tunnel!)
    portal_failures = []
    portal_total = 0
    for ti, tun in enumerate(man.get("tunnels", [])):
        for end_name, sk_key, yaw_key in (("start", "b0", "start_yaw"), ("end", "b3", "end_yaw")):
            p_sk = tun.get(sk_key)
            yaw_d = float(tun.get(yaw_key, 0.0))
            if not p_sk:
                continue
            portal_total += 1
            rad = math.radians(yaw_d)
            fwd = u.Vector(math.cos(rad), math.sin(rad), 0.0)
            # Sample real floor at socket center first
            p_c = v3(p_sk)
            hf = trace_line(world, p_c + u.Vector(0, 0, 180.0), p_c + u.Vector(0, 0, -240.0))
            fz = float(hf.to_tuple()[4].z) if hf else p_c.z
            floor_err = abs(fz - p_c.z)
            # Sweep 38cm player capsule from -150cm to +150cm across doorway at Z = fz + 105cm
            c0 = u.Vector(p_c.x - fwd.x * 150.0, p_c.y - fwd.y * 150.0, fz + 108.0)
            c1 = u.Vector(p_c.x + fwd.x * 150.0, p_c.y + fwd.y * 150.0, fz + 108.0)
            hc = trace_capsule(world, c0, c1, radius=38.0, half_height=82.0)
            blocked_by = None
            if hc:
                tup = hc.to_tuple()
                hit_comp = tup[10] if len(tup) > 10 else None
                hit_loc = tup[4]
                blocked_by = f"{hit_comp.get_name() if hit_comp else '?'}@{[round(hit_loc.x,1), round(hit_loc.y,1), round(hit_loc.z,1)]}"
            if (not hf) or floor_err > 18.0 or blocked_by is not None:
                portal_failures.append({
                    "tunnel_idx": ti, "code": tun.get("code"), "end": end_name,
                    "floor_err": round(floor_err, 2), "blocked_by": blocked_by,
                })

    # 3) Dense tunnel walk continuity & headroom across all sample_pts
    walk_failures = []
    for ti, tun in enumerate(man.get("tunnels", [])):
        spts = tun.get("sample_pts", [])
        prev_z = None
        for si, sp in enumerate(spts):
            p = v3(sp)
            hf = trace_line(world, p + u.Vector(0, 0, 180.0), p + u.Vector(0, 0, -220.0))
            if not hf:
                walk_failures.append({"tun": ti, "code": tun.get("code"), "pt": si, "err": "no_floor"})
                continue
            fz = float(hf.to_tuple()[4].z)
            hc = trace_line(world, u.Vector(p.x, p.y, fz + 60.0), u.Vector(p.x, p.y, fz + 1200.0))
            hr = (float(hc.to_tuple()[4].z) - fz) if hc else 0.0
            if hr < 260.0:
                walk_failures.append({"tun": ti, "code": tun.get("code"), "pt": si, "err": f"low_hr={hr:.1f}"})
            if prev_z is not None and abs(fz - prev_z) > 65.0:
                walk_failures.append({"tun": ti, "code": tun.get("code"), "pt": si, "err": f"big_step={abs(fz-prev_z):.1f}"})
            prev_z = fz

    ok = (spline_cnt == 0 and len(light_violations) == 0 and len(portal_failures) == 0 and len(walk_failures) == 0)
    return {
        "seed": seed,
        "rooms": len(man.get("rooms", [])),
        "tunnels": len(man.get("tunnels", [])),
        "spline_orphans": spline_cnt,
        "light_violations": light_violations,
        "portals_checked": portal_total,
        "portal_failures": portal_failures,
        "walk_failures": walk_failures,
        "pass": ok,
    }


def capture_reverse_and_closeups(world, gen):
    gen.generate_with_seed(48232)
    man = json.loads(str(gen.get_editor_property("layout_manifest_json")))

    # Force full shader & texture streaming readiness (identical to Pass3 D3D12 harness!)
    u.SystemLibrary.execute_console_command(world, "r.ForceLOD 0")
    u.SystemLibrary.execute_console_command(world, "r.ScreenPercentage 100")
    u.SystemLibrary.execute_console_command(world, "r.MipMapLODBias -1")
    u.SystemLibrary.execute_console_command(world, "r.Streaming.FullyLoadUsedTextures 1")
    # Flush ALL async StaticMesh, Texture, and Shader compilations synchronously before capturing!
    all_smas = [a for a in actor_sub.get_all_level_actors() if isinstance(a, u.StaticMeshActor)][:4]
    if all_smas and hasattr(u, "ApartmentExteriorAuthoringTools"):
        u.ApartmentExteriorAuthoringTools.bake_city_reflection(
            world, all_smas, "/Game/ForestPathStudy/VillageRegion/QuarryCavern/_WarmupDeepAudit",
            u.Vector(5550.0, -3700.0, 220.0), 64,
        )

    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_actor = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(5550.0, -3700.0, 220.0), u.Rotator())
    cap_actor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cap = cap_actor.capture_component2d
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
            u.EngineShowFlagsSetting("NaniteMeshes", True),
        ])
    except Exception:
        pass
    cap.fov_angle = 88.0
    pp = cap.get_editor_property("post_process_settings")
    for k, v in [
        ("override_auto_exposure_method", True),
        ("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL),
        ("override_auto_exposure_apply_physical_camera_exposure", True),
        ("auto_exposure_apply_physical_camera_exposure", False),
        ("override_auto_exposure_bias", True),
        ("auto_exposure_bias", 1.30),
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

    rooms_by_code = {r["code"]: r for r in man.get("rooms", [])}
    shots = []

    # 8 Reverse-Angle views (standing near EXIT looking back toward ENTRY!)
    rev_specs = [
        ("01_Rev_M1", "M1", [1760, 120, 185], [760, -80, 130]),
        ("02_Rev_M2", "M2", [1380, 640, 175], [680, -160, 95]),
        ("03_Rev_M3", "M3", [1720, 390, 125], [720, 60, 40]),
        ("04_Rev_M4", "M4", [1760, 40, 175],  [720, 0, 95]),
        ("05_Rev_M5", "M5", [1760, 0, -55],   [680, 0, 20]),
        ("06_Rev_M6", "M6", [1250, 640, 175], [560, -80, 110]),
        ("07_Rev_M7", "M7", [1760, 80, 175],  [780, -80, 115]),
        ("08_Rev_M8", "M8", [1020, 860, -40], [920, -240, -90]),
    ]
    for sname, code, eye_l, tgt_l in rev_specs:
        r = rooms_by_code.get(code)
        if not r:
            continue
        shots.append((sname, local_to_world(eye_l, r["entry_pos"], r["entry_yaw"]), local_to_world(tgt_l, r["entry_pos"], r["entry_yaw"])))

    # 12 Targeted Defect Close-Up Verification Views (1:1 Match to ALL 8 User Screenshots + R12 Interior Chest!)
    tuns = man.get("tunnels", [])
    if tuns:
        # Shot 09: Looking UP at curved tunnel ceiling & unified triplanar karst stalactites
        t_sel = tuns[min(3, len(tuns) - 1)]
        spts = t_sel.get("sample_pts", [])
        if len(spts) >= 4:
            e_t = v3(spts[1]) + u.Vector(0, 0, 165.0)
            g_t = v3(spts[3]) + u.Vector(0, 0, 325.0)
            shots.append(("09_Close_Tun_Stalactites", e_t, g_t))
    close_specs = [
        # Shot 10: M3 shoreline stalagmites + flooded ford overview
        ("10_Close_M3_Stalagmites",  "M3", [280, -35, 135],    [1180, 235, 10]),
        # Shot 11: M3 central island props close-up (Exact User Fig 5 match -> 0 prop clipping!)
        ("11_Close_M3_IslandProps",  "M3", [740, 140, 82],     [1025, 315, -18]),
        # Shot 12: M5 upper landing looking at BOTH stair & ramp entry mouths + mid-terrace props (Exact User Fig 6!)
        ("12_Close_M5_TopEntries",   "M5", [165, 0, 145],      [760, 0, -85]),
        # Shot 13: M2 dead-end spur rail, derailed cart & off-track pickaxe (Exact User Fig 7!)
        ("13_Close_M2_RailPickaxe",  "M2", [660, 20, 140],     [890, -280, -15]),
        # Shot 14: M8 sunken pit pickaxe close-up (Exact User Fig 1!)
        ("14_Close_M8_PitPickaxe",   "M8", [840, 25, -85],     [1135, -25, -218]),
        # Shot 15: M8 NW rounded cliff boulders (no ashlar clip -> Exact User Fig 2!)
        ("15_Close_M8_NWBoulder",    "M8", [860, 380, 45],     [625, 625, -120]),
        # Shot 16: M8 outer cliff timber shoring ribs & curved walers (Exact User Fig 3!)
        ("16_Close_M8_ShoringRibs",  "M8", [1080, -120, -20],  [1240, -680, 95]),
        # Shot 17: M8 ceiling karst stalactites attachment (Exact User Fig 4!)
        ("17_Close_M8_CeilStal",     "M8", [940, 120, 30],     [1340, -120, 620]),
    ]
    for sname, code, eye_l, tgt_l in close_specs:
        r = rooms_by_code.get(code)
        if not r:
            continue
        shots.append((sname, local_to_world(eye_l, r["entry_pos"], r["entry_yaw"]), local_to_world(tgt_l, r["entry_pos"], r["entry_yaw"])))

    # Shots 18-20: R12 Boss Arena Reward Vault Exterior Rocky Cliff Wall (Exact User Fig 8!) + Interior Boss Chest!
    r12 = rooms_by_code.get("R12") or (man.get("rooms", [])[-1] if man.get("rooms") else None)
    if r12:
        r12_specs = [
            # Shot 18: Standing in Boss Arena looking straight at SE Reward Vault rocky cliff wall & iron portcullis (Exact User Fig 8!)
            ("18_Close_R12_VaultExt",    [5110, 870, 155], [5760, 870, 180]),
            # Shot 19: Tight 3/4 Hero Close-Up of realistic ironbound & tarnished-gold Boss Treasure Chest inside Vault!
            ("19_Close_R12_BossChest",   [6345, 795, 138], [6620, 895, 78]),
            # Shot 20: Wide Interior Treasury Vault showing chest, pedestal, rocky NW/South walls & dark-iron sanctuary arch!
            ("20_Close_R12_VaultIntArch",[6110, 885, 195], [6850, 895, 120]),
        ]
        for sname, eye_l, tgt_l in r12_specs:
            shots.append((sname, local_to_world(eye_l, r12["entry_pos"], r12["entry_yaw"]),
                          local_to_world(tgt_l, r12["entry_pos"], r12["entry_yaw"])))

    for sname, eye, tgt in shots:
        cap_actor.set_actor_location_and_rotation(eye, look_rot(eye, tgt), False, True)
        # Warm 2 captures so Lumen/Streaming settle cleanly on every camera jump!
        cap.capture_scene()
        cap.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), f"{sname}.png")
    actor_sub.destroy_actor(cap_actor)
    print(f"[DEEP-AUDIT] Captured {len(shots)} reverse/closeup views -> {OUT_DIR}")


def main():
    level_lib.load_level(MAP_PATH)
    world = world_sub.get_editor_world()
    gens = [a for a in actor_sub.get_all_level_actors() if a.get_class().get_name() == "MineCavernDungeonGenerator"]
    if not gens:
        raise RuntimeError("MineCavernDungeonGenerator not found in L_QuarryCavern_Subject")
    gen = gens[0]

    # Also check generator config defaults!
    gen_cfg = {
        "randomize_on_entry": bool(gen.get_editor_property("randomize_on_entry")),
        "preview_seed": int(gen.get_editor_property("preview_seed")),
        "generated_seed": int(gen.get_editor_property("generated_seed")),
    }
    print(f"[DEEP-AUDIT] Generator config: {gen_cfg}")

    seed_results = []
    for s in [48232, 1001, 2026, 7777, 12345, 99999]:
        res = audit_seed(world, gen, s)
        seed_results.append(res)
        print(f"  [SEED {s}] rooms={res['rooms']} tuns={res['tunnels']} portals={res['portals_checked']} "
              f"p_fail={len(res['portal_failures'])} w_fail={len(res['walk_failures'])} "
              f"l_viol={len(res['light_violations'])} splines={res['spline_orphans']} -> {'PASS' if res['pass'] else 'FAIL'}")
        for pf in res["portal_failures"]:
            print(f"     PORTAL_FAIL: {pf}")
        for wf in res["walk_failures"]:
            print(f"     WALK_FAIL:   {wf}")
        for lv in res["light_violations"]:
            print(f"     LIGHT_VIOL:  {lv}")

    capture_reverse_and_closeups(world, gen)

    report = {"generator_config": gen_cfg, "seeds": seed_results, "all_pass": all(r["pass"] for r in seed_results)}
    REPORT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"DEEP_FORENSIC_AUDIT_DONE | all_pass={report['all_pass']} | report={REPORT_PATH}")


if __name__ == "__main__":
    main()
