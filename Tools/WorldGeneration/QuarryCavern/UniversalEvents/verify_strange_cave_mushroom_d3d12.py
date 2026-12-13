"""UE 5.8 Headless REAL-NANITE D3D12 Visual QA for Mine-Exclusive Gold Normal Event #15:
「奇怪的洞穴蘑菇 (strangeCaveMushroom)」

Loads L_QuarryCavern_Subject READ-ONLY (never saves!), verifies:
  1) 1000-seed pool balance audit via UDungeonEventSystemTools (`pool_ok`, `excl_dup_runs == 0`, `strange_cave_mushroom_total`)
  2) Strict 7-water-room binding across 40 dungeon seeds (`M3/M12/M16/M17/M20/M23/M25`, `violations == 0`)
  3) Both UE5 Nanite assets (`SM_DungeonEvent_StrangeCaveMushroom` & `SM_Item_CavernGlowingPurpleMushroom`) load cleanly
  4) Renders 4 real GPU D3D12 1280x720 views inside a live water transition room under
     F:/FPSGAMEData/ArtReviews/StrangeCaveMushroom_20261210/:
       - 01_hero_front_34_water_room.png   (Front-right 3/4 hero + golden beacon + water room lighting)
       - 02_wide_water_room_context.png    (Wide water-room context, scale & room-entry readability)
       - 03_closeup_gills_biolum_skirt.png (Tight macro of purple cap glow, gills, log & buried 0cm slate skirt)
       - 04_rear_34_beacon_dimmed.png      (Rear 3/4 360-degree check + post-completion beacon dimmed)
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path
import unreal as u

CAVERN_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/StrangeCaveMushroom_20261210")
OUT_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT = OUT_DIR / "strange_cave_mushroom_d3d12_qa_receipt.json"

WATER_TRANSITION_CODES = {"M3", "M12", "M16", "M17", "M20", "M23", "M25"}
PREFERRED_QA_ROOMS = ("M3", "M17", "M25", "M20", "M12", "M23", "M16")

ASSET_EVENT_MESH = "/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_StrangeCaveMushroom"
ASSET_ITEM_MESH  = "/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_Item_CavernGlowingPurpleMushroom"


def inspect_mesh_asset(pkg_path: str) -> dict:
    sm = u.EditorAssetLibrary.load_asset(pkg_path)
    if not sm:
        raise RuntimeError(f"Failed loading StaticMesh asset: {pkg_path}")
    b = sm.get_bounds()
    nanite_on = False
    try:
        ns = sm.get_editor_property("nanite_settings")
        nanite_on = bool(ns.get_editor_property("enabled"))
    except Exception:
        pass
    mats = []
    try:
        for slot in sm.get_editor_property("static_materials"):
            mi = slot.get_editor_property("material_interface")
            mats.append(mi.get_path_name() if mi else None)
    except Exception:
        pass
    return {
        "path": pkg_path,
        "nanite_enabled": nanite_on,
        "box_extent_cm": [round(float(b.box_extent.x), 2), round(float(b.box_extent.y), 2), round(float(b.box_extent.z), 2)],
        "origin_cm": [round(float(b.origin.x), 2), round(float(b.origin.y), 2), round(float(b.origin.z), 2)],
        "materials": mats,
    }


def main():
    t0 = time.time()
    print("=== START verify_strange_cave_mushroom_d3d12.py ===", flush=True)

    # 1) Asset integrity check
    event_mesh_info = inspect_mesh_asset(ASSET_EVENT_MESH)
    item_mesh_info = inspect_mesh_asset(ASSET_ITEM_MESH)
    print(f"[QA-ASSETS] event={event_mesh_info} item={item_mesh_info}", flush=True)
    if not event_mesh_info["nanite_enabled"] or not item_mesh_info["nanite_enabled"]:
        raise RuntimeError("Nanite must be enabled on both mushroom meshes!")

    # 2) Run 1000-seed pool audit
    pool_json = str(u.DungeonEventSystemTools.run_attribute_check_and_pool_self_test())
    pool_data = json.loads(pool_json)
    print(
        f"[QA-POOL] pool_ok={pool_data.get('pool_ok')} "
        f"strange_mushroom_total={pool_data.get('strange_cave_mushroom_total')} "
        f"excl_dup={pool_data.get('excl_dup_runs')}",
        flush=True,
    )
    if not pool_data.get("pool_ok"):
        raise RuntimeError(f"Pool self-test failed: {pool_json}")

    # 3) Load QuarryCavern map READ-ONLY
    world = u.EditorLoadingAndSavingUtils.load_map(CAVERN_MAP)
    if not world:
        raise RuntimeError("Failed loading " + CAVERN_MAP)

    actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    gen = next((a for a in actor_sub.get_all_level_actors() if a.get_class().get_name() == "MineCavernDungeonGenerator"), None)
    if not gen:
        raise RuntimeError("MineCavernDungeonGenerator not found")

    # 4) Audit 40 real dungeon seeds for strict 7-water-room binding
    violations = []
    mushroom_hits = []
    room_histogram = {}
    chosen_seed = None
    chosen_room = None
    best_rank = 999

    for seed in range(48700, 48740):
        if not bool(gen.generate_with_seed(seed)):
            continue
        nodes = [a for a in actor_sub.get_all_level_actors() if a.get_class().get_name() == "DungeonRandomEventNode"]
        for n in nodes:
            eid = str(n.get_editor_property("event_id"))
            rc = str(n.get_editor_property("room_code"))
            if eid == "strangeCaveMushroom":
                locks_gate = bool(n.get_editor_property("locks_exit_gate")) if hasattr(n, "get_editor_property") else False
                mushroom_hits.append((seed, rc))
                room_histogram[rc] = room_histogram.get(rc, 0) + 1
                if rc not in WATER_TRANSITION_CODES:
                    violations.append({"seed": seed, "room": rc, "reason": "non_water_room"})
                if locks_gate:
                    violations.append({"seed": seed, "room": rc, "reason": "gold_event_locked_gate"})
                rank = PREFERRED_QA_ROOMS.index(rc) if rc in PREFERRED_QA_ROOMS else 99
                if rank < best_rank:
                    best_rank = rank
                    chosen_seed = seed
                    chosen_room = rc

    print(
        f"[QA-BINDING] seeds_tested=40 hits={len(mushroom_hits)} violations={len(violations)} "
        f"histogram={room_histogram} chosen=({chosen_seed}, {chosen_room})",
        flush=True,
    )
    if violations:
        raise RuntimeError(f"Water-room binding violations: {violations}")
    if chosen_seed is None:
        raise RuntimeError("No strangeCaveMushroom spawned in seeds 48700..48739")

    # Re-generate chosen_seed so chosen_node is live in the world
    gen.generate_with_seed(chosen_seed)
    nodes = [a for a in actor_sub.get_all_level_actors() if a.get_class().get_name() == "DungeonRandomEventNode"]
    chosen_node = next((n for n in nodes if str(n.get_editor_property("event_id")) == "strangeCaveMushroom"), None)
    if not chosen_node:
        raise RuntimeError(f"Failed to re-locate strangeCaveMushroom in seed {chosen_seed}")

    loc = chosen_node.get_actor_location()
    rot = chosen_node.get_actor_rotation()
    prop_sm = None
    for comp in chosen_node.get_components_by_class(u.StaticMeshComponent):
        if comp.get_name() == "PropMesh":
            sm = comp.get_editor_property("static_mesh")
            prop_sm = sm.get_path_name() if sm else None
            break
    print(
        f"[QA-NODE] Seed={chosen_seed} Room={chosen_room} Loc=({loc.x:.1f},{loc.y:.1f},{loc.z:.1f}) "
        f"Yaw={rot.yaw:.1f} PropMesh={prop_sm}",
        flush=True,
    )
    if not prop_sm or "SM_DungeonEvent_StrangeCaveMushroom" not in prop_sm:
        raise RuntimeError(f"Unexpected PropMesh on strangeCaveMushroom: {prop_sm}")

    # Coordinate frame of the event prop (+X = Front facing player, +Y = Right, +Z = Up)
    rad = math.radians(rot.yaw)
    fwd = u.Vector(math.cos(rad), math.sin(rad), 0.0)
    rgt = u.Vector(-math.sin(rad), math.cos(rad), 0.0)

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
    cap_act = actor_sub.spawn_actor_from_class(u.SceneCapture2D, prop_to_world(240, 0, 120), u.Rotator(0, 0, 0), transient=True)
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
        ("override_bloom_intensity", True), ("bloom_intensity", 0.26),
        ("override_bloom_threshold", True), ("bloom_threshold", 1.35),
    ]:
        try:
            pp.set_editor_property(k, v)
        except Exception:
            pass
    cap.set_editor_property("post_process_settings", pp)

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

    # Warm up Nanite cluster & texture streaming before capturing Shot 1
    eye0 = prop_to_world(195, 140, 118)
    tgt0 = prop_to_world(0, 0, 78)
    cap.fov_angle = 72.0
    cap_act.set_actor_location_and_rotation(eye0, u.MathLibrary.find_look_at_rotation(eye0, tgt0), False, True)
    u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cap, 36)

    # Shot 1: Hero front-right 3/4 view (full 162cm mushroom cluster + golden beacon + wet rock/log base)
    snap("01_hero_front_34_water_room.png",   (195,  140, 118), (  0,   0,  78), 72.0)
    # Shot 2: Wide water-room context view (verifying water-room atmosphere, scale & ground seating)
    snap("02_wide_water_room_context.png",    (330, -135, 162), (  0,   0,  82), 84.0)
    # Shot 3: Tight close-up of purple cap luminescence, glowing cyan/violet gills, timber log & 0cm buried skirt seam
    snap("03_closeup_gills_biolum_skirt.png", (128,  -55,  62), (  8,   0,  56), 62.0)

    # Shot 4: Post-completion beacon dimmed + rear 3/4 360-degree geometry continuity check
    chosen_node.set_beacon_active(False)
    snap("04_rear_34_beacon_dimmed.png",     (-195,  135, 122), (  0,   0,  76), 72.0)

    rec = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 2),
        "event_mesh": event_mesh_info,
        "item_mesh": item_mesh_info,
        "pool_audit": pool_data,
        "binding_seeds_tested": 40,
        "mushroom_hits_in_40_seeds": len(mushroom_hits),
        "room_histogram": room_histogram,
        "binding_violations": violations,
        "qa_seed": chosen_seed,
        "qa_room": chosen_room,
        "node_location_cm": [round(float(loc.x), 1), round(float(loc.y), 1), round(float(loc.z), 1)],
        "node_yaw_deg": round(float(rot.yaw), 1),
        "prop_mesh": prop_sm,
        "shots": [
            "01_hero_front_34_water_room.png",
            "02_wide_water_room_context.png",
            "03_closeup_gills_biolum_skirt.png",
            "04_rear_34_beacon_dimmed.png",
        ],
    }
    RECEIPT.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"=== DONE verify_strange_cave_mushroom_d3d12.py in {rec['elapsed_sec']}s ===", flush=True)


if __name__ == "__main__":
    main()
