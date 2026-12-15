"""UE 5.8 Headless V13 Hedge Maze 3-Route Generator Map Integration & 100-Seed Batch Verifier:
1. Opens /Game/GameMaps/Design/L_HedgeMaze_Subject.
2. Removes the temporary T1 North Exit EndCap (HM_T1_ExitStub_EndCap + its V7 cladding panels at X>=4540, |Y|<310)
   so T1 opens seamlessly into AHedgeMazeDungeonGenerator's Hub_Split at X=4660, Y=0!
3. Places/updates AHedgeMazeDungeonGenerator ('HM_DungeonGenerator') at (4660, 0, 0).
4. Runs 100-seed batch solver verification (VerifySeedsBatchJson(73100, 100)) -> asserts pass=100, fail=0, overlaps=0!
5. Runs live GenerateWithSeed(73109), writes LayoutManifestJson + 100-seed report, clears transient HISM before saving
   (generator rebuilds deterministically in <15ms on BeginPlay with replicated NetworkSeed -> zero map bloat!), and saves map.
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

MAP_PATH    = "/Game/GameMaps/Design/L_HedgeMaze_Subject"
RECEIPT_DIR = Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261214-GeneratorV13")
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)

actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
save_utils = u.EditorLoadingAndSavingUtils


def main():
    world = save_utils.load_map(MAP_PATH)
    if not world:
        raise RuntimeError(f"Failed loading {MAP_PATH}")

    removed_endcaps = []
    existing_gen = None
    for a in list(actors_sub.get_all_level_actors()):
        lbl = a.get_actor_label()
        if isinstance(a, u.HedgeMazeDungeonGenerator) or lbl == "HM_DungeonGenerator":
            actors_sub.destroy_actor(a)
            continue
        # Remove temporary T1 Exit EndCap, invisible SealCollider & any cladding sealing the X=4660 exit stub
        loc = a.get_actor_location()
        if "ExitStub_EndCap" in lbl or "ExitSealCollider" in lbl:
            removed_endcaps.append(lbl)
            actors_sub.destroy_actor(a)
            continue
        if lbl.startswith("HM_V7_Clad_") and loc.x >= 4520.0 and abs(loc.y) < 310.0:
            removed_endcaps.append(lbl)
            actors_sub.destroy_actor(a)
            continue

    if existing_gen is None:
        existing_gen = actors_sub.spawn_actor_from_class(
            u.HedgeMazeDungeonGenerator,
            u.Vector(4660.0, 0.0, 0.0),
            u.Rotator(0.0, 0.0, 0.0),
        )
        existing_gen.set_actor_label("HM_DungeonGenerator")

    existing_gen.set_actor_location(u.Vector(4660.0, 0.0, 0.0), False, False)
    existing_gen.set_actor_rotation(u.Rotator(0.0, 0.0, 0.0), False)
    existing_gen.set_editor_property("dock_world_origin", u.Vector(4660.0, 0.0, 0.0))
    existing_gen.set_editor_property("preview_seed", 73109)
    existing_gen.set_editor_property("randomize_on_entry", True)
    existing_gen.set_editor_property("min_corridor_cells", 3)
    existing_gen.set_editor_property("max_straight_corridor_cells", 4)
    existing_gen.set_editor_property("pre_spawn_planned_gates", True)

    # 1) 100-Seed Batch Topology, Mandatory Corridor (>=3 cells) & Overlap Stress Test!
    batch_str = str(existing_gen.verify_seeds_batch_json(73100, 100))
    batch_rep = json.loads(batch_str)
    (RECEIPT_DIR / "v13_100seed_verification.json").write_text(json.dumps(batch_rep, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"[V15-100SEED] pass={batch_rep['pass']}/{batch_rep['count']} fail={batch_rep['fail']} "
        f"rooms=[{batch_rep['min_rooms']}..{batch_rep['max_rooms']}] "
        f"min_room_gap={batch_rep['min_room_gap_cells']} min_corr={batch_rep['min_corridor_len_cells']} "
        f"max_straight={batch_rep['max_straight_corridor_len_cells']} max_any={batch_rep['max_any_corridor_len_cells']} "
        f"lane_end_delta={batch_rep['max_lane_end_delta_x']} "
        f"cross_links=[{batch_rep['min_cross_route_links']}..{batch_rep['max_cross_route_links']}] "
        f"gates=[{batch_rep['min_pre_spawn_gates']}..{batch_rep['max_pre_spawn_gates']}]/{batch_rep['max_planned_gate_sockets']} "
        f"overlaps={batch_rep['total_overlaps']}"
    )
    assert batch_rep["pass"] == 100 and batch_rep["fail"] == 0 and batch_rep["total_overlaps"] == 0, f"100-seed batch failed: {batch_rep}"
    assert batch_rep["min_room_gap_cells"] >= 3, f"Room gap < 3 cells: {batch_rep}"
    assert batch_rep["min_corridor_len_cells"] >= 3, f"Corridor < 3 cells: {batch_rep}"
    assert batch_rep["max_straight_corridor_len_cells"] <= 6, f"Straight corridor > 6 cells: {batch_rep}"
    assert batch_rep["max_any_corridor_len_cells"] <= 13, f"Any corridor > 13 cells: {batch_rep}"
    assert batch_rep["max_lane_end_delta_x"] <= 1, f"Lane end delta > 1 cell: {batch_rep}"

    # 2) Live Generation + Encounter Gate Lock/Unlock + Boss Arena Fountain Smoke Test on PreviewSeed=73109!
    ok = bool(existing_gen.generate_with_seed(73109))
    assert ok, "GenerateWithSeed(73109) returned False!"
    desc = str(existing_gen.get_editor_property("layout_description"))
    manifest_str = str(existing_gen.get_editor_property("layout_manifest_json"))
    manifest = json.loads(manifest_str)
    boss_room = next(r for r in manifest["rooms"] if r["role"] == "stage_boss")
    assert boss_room["cells_w"] == 13 and boss_room["cells_h"] == 12, f"Expected 13x12 Boss Arena (+56%): {boss_room}"
    assert manifest.get("boss_fountain_spawned") is True, f"Expected Main God Space Fountain in Boss Arena: {manifest}"
    (RECEIPT_DIR / "v13_seed73109_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    # Smoke-test event ambush gate locking & unlocking on a transition room AND a theme room!
    gate_audit_before = json.loads(str(existing_gen.audit_layout_and_gates_json()))
    assert gate_audit_before["unsealed_encounter_rooms"] == 0, f"Unsealed encounter rooms: {gate_audit_before}"
    assert gate_audit_before["initially_locked_gates"] == 1, f"Expected 1 initially locked Boss->Vault gate: {gate_audit_before}"
    sample_trans = next(r["code"] for r in manifest["rooms"] if r["role"] == "small_transition" and r["branch"] == "Center")
    assert bool(existing_gen.lock_room_for_encounter(sample_trans, True, True)), f"Failed locking {sample_trans}"
    assert bool(existing_gen.is_room_encounter_locked(sample_trans)), "Expected room locked"
    gate_audit_locked = json.loads(str(existing_gen.audit_layout_and_gates_json()))
    assert gate_audit_locked["unsealed_encounter_rooms"] == 0, f"Unsealed after dynamic lock: {gate_audit_locked}"
    assert bool(existing_gen.unlock_room_after_encounter(sample_trans, True)), f"Failed unlocking {sample_trans}"
    assert not bool(existing_gen.is_room_encounter_locked(sample_trans)), "Expected room unlocked"
    (RECEIPT_DIR / "v14_gate_audit.json").write_text(json.dumps({
        "before_lock": gate_audit_before,
        "during_lock_test": gate_audit_locked,
        "tested_room": sample_trans,
        "lock_unlock_cycle": "PASS",
    }, indent=2), encoding="utf-8")
    print(f"[V14-GEN-OK] {desc} | gate_audit={gate_audit_before}")

    # Clear transient HISM, preview portcullis gates & preview Boss Fountain before saving map (rebuilds cleanly on BeginPlay!)
    existing_gen.clear_generated()
    # Assert zero stray preview gates or boss fountains survived ClearGenerated()
    stray = [a.get_actor_label() for a in actors_sub.get_all_level_actors() if "HM_Boss_GodSpaceFountain" in a.get_actor_label() or "HM_Gate_" in a.get_actor_label()]
    assert not stray, f"ClearGenerated left stray preview actors: {stray}"

    if not save_utils.save_map(world, MAP_PATH):
        raise RuntimeError(f"Failed saving {MAP_PATH}")

    receipt = {
        "feature": "HedgeMazeGeneratorV13",
        "batch": "20261214-GeneratorV13",
        "map_path": MAP_PATH,
        "generator_actor": existing_gen.get_actor_label(),
        "dock_origin": [4660.0, 0.0, 0.0],
        "removed_endcaps": removed_endcaps,
        "batch_100seed_summary": batch_rep,
        "preview_seed_73109_desc": desc,
        "status": "PASS",
    }
    (RECEIPT_DIR / "v13_wire_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE-V13-WIRE] Saved {MAP_PATH} | removed_endcaps={len(removed_endcaps)}")


if __name__ == "__main__":
    main()
