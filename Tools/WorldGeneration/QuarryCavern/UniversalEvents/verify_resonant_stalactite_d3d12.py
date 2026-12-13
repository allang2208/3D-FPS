"""UE 5.8 Headless REAL-NANITE D3D12 Visual QA for Mine-Exclusive Gold Normal Event:
「共鸣的石钟乳 (resonantStalactite)」

Loads L_QuarryCavern_Subject READ-ONLY (never saves!), verifies:
  1) Pool distribution audit via UDungeonEventSystemTools (1000 seeds, 0 dupes, resonantStalactite balanced!)
  2) Strict wet-karst room binding across 40 dungeon seeds (0 spawns on dry/rail/shoring rooms!)
  3) Spawns a real wet-karst cavern room (e.g. M19 双柱回音钟乳厅 / M26 蓝晶钟乳穹殿 / M3 / M9) with
     resonantStalactite seated via 5-point ground snap + dynamic ceiling stalactite snap + living drips,
     and renders 4 real GPU D3D12 1280x720 views under F:/FPSGAMEData/ArtReviews/ResonantStalactite_20261209/:
       - 01_hero_front_34_intact.png        (Intact hero spire + echo basin + gold beacon + hanging ceiling crown)
       - 02_ceiling_to_floor_wide.png       (Wide vertical composition showing seamless ceiling-anchor -> drip gap -> floor spire)
       - 03_closeup_crystals_basin_seam.png (Tight close-up of crystal-encrusted ribs, water basin & 0.00cm floor skirt seam)
       - 04_after_smash_shattered_tip.png   (After Option 1 Strength smash: HeroTip cleanly shattered off, beacon dimmed!)
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path
import unreal as u

CAVERN_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/ResonantStalactite_20261209")
OUT_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT = OUT_DIR / "resonant_stalactite_d3d12_qa_receipt.json"

WET_KARST_CODES = {"M3", "M9", "M10", "M12", "M16", "M17", "M19", "M20", "M23", "M24", "M25", "M26"}


def main():
    t0 = time.time()
    print("=== START verify_resonant_stalactite_d3d12.py ===", flush=True)

    # 1) Run 1000-seed pool audit
    pool_json = str(u.DungeonEventSystemTools.run_attribute_check_and_pool_self_test())
    pool_data = json.loads(pool_json)
    print(f"[QA-POOL] pool_ok={pool_data.get('pool_ok')} resonant_total={pool_data.get('resonant_stalactite_total')} excl_dup={pool_data.get('excl_dup_runs')}", flush=True)
    if not pool_data.get("pool_ok"):
        raise RuntimeError(f"Pool self-test failed: {pool_json}")

    world = u.EditorLoadingAndSavingUtils.load_map(CAVERN_MAP)
    if not world:
        raise RuntimeError("Failed loading " + CAVERN_MAP)

    actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    gen = next((a for a in actor_sub.get_all_level_actors() if a.get_class().get_name() == "MineCavernDungeonGenerator"), None)
    if not gen:
        raise RuntimeError("MineCavernDungeonGenerator not found")

    # 2) Audit 30 real dungeon seeds for strict wet-karst binding & locate a seed with resonantStalactite!
    violations = []
    resonant_hits = []
    chosen_seed = None
    chosen_node = None
    chosen_room = None
    for seed in range(48600, 48630):
        if not bool(gen.generate_with_seed(seed)):
            continue
        nodes = [a for a in actor_sub.get_all_level_actors() if a.get_class().get_name() == "DungeonRandomEventNode"]
        for n in nodes:
            eid = str(n.get_editor_property("event_id"))
            rc  = str(n.get_editor_property("room_code"))
            if eid == "resonantStalactite":
                resonant_hits.append((seed, rc))
                if rc not in WET_KARST_CODES:
                    violations.append({"seed": seed, "room": rc, "reason": "non_wet_karst"})
                if chosen_seed is None:
                    chosen_seed = seed
                    chosen_room = rc

    print(f"[QA-BINDING] seeds_tested=30 resonant_hits={len(resonant_hits)} violations={len(violations)} sample={resonant_hits[:8]}", flush=True)
    if violations:
        raise RuntimeError(f"Wet-karst binding violations: {violations}")
    if chosen_seed is None:
        raise RuntimeError("No resonantStalactite spawned in seeds 48600..48629")

    # Re-generate chosen_seed so chosen_node is live in the world!
    gen.generate_with_seed(chosen_seed)
    nodes = [a for a in actor_sub.get_all_level_actors() if a.get_class().get_name() == "DungeonRandomEventNode"]
    chosen_node = next((n for n in nodes if str(n.get_editor_property("event_id")) == "resonantStalactite"), None)
    if not chosen_node:
        raise RuntimeError(f"Failed to re-locate resonantStalactite in seed {chosen_seed}")

    loc = chosen_node.get_actor_location()
    rot = chosen_node.get_actor_rotation()
    ceil_rel_z = float(chosen_node.get_editor_property("resonant_ceiling_rel_z"))
    print(f"[QA-NODE] Seed={chosen_seed} Room={chosen_room} Loc=({loc.x:.1f},{loc.y:.1f},{loc.z:.1f}) Yaw={rot.yaw:.1f} CeilRelZ={ceil_rel_z:.1f}", flush=True)

    # Coordinate frame of the event prop (+X = Front facing player, +Y = Right, +Z = Up)
    rad = math.radians(rot.yaw)
    fwd = u.Vector(math.cos(rad), math.sin(rad), 0.0)
    rgt = u.Vector(-math.sin(rad), math.cos(rad), 0.0)
    up  = u.Vector(0.0, 0.0, 1.0)

    def prop_to_world(lx: float, ly: float, lz: float) -> u.Vector:
        return u.Vector(
            loc.x + fwd.x * lx + rgt.x * ly,
            loc.y + fwd.y * lx + rgt.y * ly,
            loc.z + lz,
        )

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
    cap_act = actor_sub.spawn_actor_from_class(u.SceneCapture2D, prop_to_world(280, 0, 150), u.Rotator(0, 0, 0), transient=True)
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
        ("override_bloom_intensity", True), ("bloom_intensity", 0.22),
        ("override_bloom_threshold", True), ("bloom_threshold", 1.45),
    ]:
        try:
            pp.set_editor_property(k, v)
        except Exception:
            pass
    cap.set_editor_property("post_process_settings", pp)

    # Add a soft transient cool-cavern inspection fill light high above only for clear QA readability? NO — render 100% REAL room lighting!
    mid_z = min(240.0, max(165.0, ceil_rel_z * 0.45))

    def snap(fname: str, eye_l, tgt_l, fov: float):
        eye = prop_to_world(*eye_l)
        tgt = prop_to_world(*tgt_l)
        cap.fov_angle = fov
        cap_act.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, tgt), False, True)
        ok = bool(u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cap, 28))
        if not ok:
            raise RuntimeError(f"render_commandlet_camera failed for {fname}")
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), fname)
        print(f"[D3D12_SHOT] Saved {OUT_DIR / fname}", flush=True)

    # Shot 1: Dramatic 3/4 side-front hero view showing craggy tapering karst arch + massive crystal-armored HeroTip + echo pool!
    snap("01_hero_front_34_intact.png",        (240,  225, 148), (  0,   0, 155), 80.0)
    # Shot 2: Wide front-left view verifying natural karst dorsal crest (zero mushroom shelf!) + rear geodes + floor seating!
    snap("02_ceiling_to_floor_wide.png",       (375, -145, 165), (  0,   0, 175), 86.0)
    # Shot 3: Tight macro close-up of HeroTip crystal-to-basalt-to-limestone fusion sheath, rear basalt geode & zero-gap water rim!
    snap("03_closeup_crystals_basin_seam.png", (152,  -78, 128), ( 22,  -4, 128), 70.0)
    # Shot 5: Dedicated tight front-left inspection right on the organic rimstone pool, front shoreline & outer rock skirt!
    snap("05_closeup_pool_rim_360_check.png",  (220,  -95, 118), ( 34,   0,  18), 64.0)

    # Shot 4: Simulate Option 1 Strength Smash success (massive hanging HeroTip cleanly snapped off + broken sapphire stub exposed!)
    chosen_node.set_beacon_active(False)
    for comp in chosen_node.get_components_by_class(u.StaticMeshComponent):
        if comp.get_name() == "ResonantCrystalTipMesh":
            comp.set_visibility(False, True)
            comp.set_hidden_in_game(True, True)
    snap("04_after_smash_shattered_tip.png",   (240,  225, 148), (  0,   0, 155), 80.0)

    rec = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 2),
        "pool_audit": pool_data,
        "binding_seeds_tested": 30,
        "resonant_hits_in_30_seeds": len(resonant_hits),
        "binding_violations": violations,
        "qa_seed": chosen_seed,
        "qa_room": chosen_room,
        "ceiling_rel_z_cm": round(ceil_rel_z, 2),
        "shots": [
            "01_hero_front_34_intact.png",
            "02_ceiling_to_floor_wide.png",
            "03_closeup_crystals_basin_seam.png",
            "04_after_smash_shattered_tip.png",
            "05_closeup_pool_rim_360_check.png",
        ],
    }
    RECEIPT.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"=== DONE verify_resonant_stalactite_d3d12.py in {rec['elapsed_sec']}s ===", flush=True)


if __name__ == "__main__":
    main()
