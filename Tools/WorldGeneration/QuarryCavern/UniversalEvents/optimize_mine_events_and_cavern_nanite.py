"""Batch Nanite, Simple Convex Collision & TwoSided Performance Optimization Pass for:
  1) All 13 Opaque Universal & Mine-Exclusive Event Props (/Game/Dungeons/UniversalEvents/):
     - Enable Nanite (100% lossless fallback) on the 3 remaining non-Nanite opaque event props
       (AbandonedOreCart, MysteryChest_Base, MysteryChest_Lid) + bUsedWithNanite=True on their gold materials.
     - Replace 195k-tri ComplexAsSimple Chaos collision on the 9 high-poly Meshy props with tight
       4-hull Simple Convex collision (CTF_USE_DEFAULT), cutting Chaos physics memory & sweep cost by >99.9%!
     - Disable redundant TwoSided=True -> False on the 9 verified 0-backface watertight Meshy materials.
  2) All Heavy Opaque White Cliffs Quarry Cavern Meshes (/Game/ForestPathStudy/VillageRegion/QuarryCavern/, >=5,000 tris):
     - Set bUsedWithNanite=True on every opaque base material used by those heavy meshes.
     - Enable Nanite (fallback_percent_triangles=1.0 so walkable floor/wall collision is 100% preserved!)
       across all ~5.7M triangles of cavern rock shells, terrains & heavy timber structures!
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

lib = u.EditorAssetLibrary
ed = u.MaterialEditingLibrary
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

OUT_REPORT = Path(r"F:\FPSGAMEData\ArtReviews\QuarryCavernR8\nanite_perf_optimization_report.json")


def save_asset(obj):
    if not lib.save_loaded_asset(obj, False):
        raise RuntimeError(f"Failed saving {obj.get_path_name()}")


def ensure_mat_nanite(mat, touched_base_mats: set[str]) -> tuple[bool, str]:
    if mat is None:
        return True, "none"
    base = mat.get_base_material() if isinstance(mat, u.MaterialInstance) else mat
    if not isinstance(base, u.Material):
        return False, f"unsupported_mat:{mat.get_class().get_name()}"
    blend = str(base.get_editor_property("blend_mode"))
    if "OPAQUE" not in blend and "MASKED" not in blend:
        return False, f"non_opaque:{blend}"
    bpath = base.get_path_name()
    if not bool(base.get_editor_property("used_with_nanite")):
        base.set_editor_property("used_with_nanite", True)
        ed.recompile_material(base)
        save_asset(base)
        touched_base_mats.add(bpath)
        print(f"[MAT-NANITE] Enabled used_with_nanite=True -> {bpath}", flush=True)
    return True, "ok"


def enable_nanite_on_sm(sm) -> bool:
    ns = sm.get_editor_property("nanite_settings").copy()
    ns.enabled = True
    ns.explicit_tangents = True
    ns.generate_fallback = u.NaniteGenerateFallback.ENABLED
    ns.fallback_target = u.NaniteFallbackTarget.PERCENT_TRIANGLES
    ns.fallback_percent_triangles = 1.0
    sm.set_editor_property("nanite_settings", ns)
    if not u.PlazaInstanceTools.build_nanite_data(sm):
        return False
    save_asset(sm)
    return True


def main():
    touched_mats: set[str] = set()
    report = {
        "events_nanite_enabled": [],
        "events_simple_collision": [],
        "events_two_sided_disabled": [],
        "cavern_nanite_enabled": [],
        "cavern_skipped": [],
        "materials_nanite_flagged": [],
    }

    # --- PART 1A: Enable Nanite on the 3 remaining opaque event meshes ---
    for pkg in [
        "/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_AbandonedOreCart",
        "/Game/Dungeons/UniversalEvents/MysteryChest/Meshes/SM_DungeonEvent_MysteryChest_Base",
        "/Game/Dungeons/UniversalEvents/MysteryChest/Meshes/SM_DungeonEvent_MysteryChest_Lid",
    ]:
        sm = lib.load_asset(pkg)
        if not sm:
            raise RuntimeError(f"Missing event mesh: {pkg}")
        for i in range(len(sm.static_materials)):
            ok, reason = ensure_mat_nanite(sm.get_material(i), touched_mats)
            if not ok:
                raise RuntimeError(f"Cannot Nanite-enable {pkg} slot {i}: {reason}")
        if bool(sm.get_editor_property("nanite_settings").enabled):
            tris = int(sm.get_num_triangles(0))
            report["events_nanite_enabled"].append({"name": sm.get_name(), "tris": tris, "already_enabled": True})
            print(f"[EVENT-NANITE-ALREADY] {sm.get_name()} ({tris} tris)", flush=True)
            continue
        if not enable_nanite_on_sm(sm):
            raise RuntimeError(f"build_nanite_data failed on {pkg}")
        tris = int(sm.get_num_triangles(0))
        report["events_nanite_enabled"].append({"name": sm.get_name(), "tris": tris})
        print(f"[EVENT-NANITE-OK] {sm.get_name()} ({tris} tris)", flush=True)

    # --- PART 1B: Replace 195k-tri ComplexAsSimple Chaos trimeshes on 9 high-poly Meshy props with tight Simple Convex hulls ---
    meshy_props = [
        "/Game/Dungeons/UniversalEvents/SupplyPile/Meshes/SM_DungeonEvent_SupplyPile",
        "/Game/Dungeons/UniversalEvents/GoddessStatue/Meshes/SM_DungeonEvent_GoddessStatue",
        "/Game/Dungeons/UniversalEvents/DemonStatue/Meshes/SM_DungeonEvent_DemonStatue",
        "/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_ForemanLedger",
        "/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_DynamiteMagazine",
        "/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_ToxicGasVent",
        "/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_MinersRationCache",
        "/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_CanaryCage",
        "/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_MineSpiritShrine",
    ]
    for pkg in meshy_props:
        sm = lib.load_asset(pkg)
        if not sm:
            raise RuntimeError(f"Missing Meshy prop: {pkg}")
        tris = int(sm.get_num_triangles(0))
        mesh_sub.remove_collisions(sm)
        ok_hull = bool(mesh_sub.set_convex_decomposition_collisions(sm, 4, 16, 50000))
        simple_cnt = int(mesh_sub.get_simple_collision_count(sm))
        convex_cnt = int(mesh_sub.get_convex_collision_count(sm))
        cnt = simple_cnt + convex_cnt
        if not ok_hull or cnt <= 0:
            mesh_sub.add_simple_collisions(sm, u.ScriptingCollisionShapeType.BOX)
            simple_cnt = int(mesh_sub.get_simple_collision_count(sm))
            convex_cnt = int(mesh_sub.get_convex_collision_count(sm))
            cnt = simple_cnt + convex_cnt
        bs = sm.get_editor_property("body_setup")
        if bs is not None:
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)
            bs.set_editor_property("double_sided_geometry", False)
        save_asset(sm)
        report["events_simple_collision"].append({
            "name": sm.get_name(),
            "old_complex_tris": tris,
            "simple_prims": simple_cnt,
            "convex_hulls": convex_cnt,
        })
        print(f"[EVENT-COLL-OK] {sm.get_name()} complex {tris} tris -> {convex_cnt} convex + {simple_cnt} simple (CTF_USE_DEFAULT)", flush=True)

    # --- PART 1C: Disable redundant TwoSided=True on the 9 watertight (0-backface verified) Meshy materials ---
    meshy_mats = [
        "/Game/Dungeons/UniversalEvents/SupplyPile/Materials/M_DungeonEvent_SupplyPile",
        "/Game/Dungeons/UniversalEvents/GoddessStatue/Materials/M_DungeonEvent_GoddessStatue",
        "/Game/Dungeons/UniversalEvents/DemonStatue/Materials/M_DungeonEvent_DemonStatue",
        "/Game/Dungeons/UniversalEvents/MineEvents/Materials/M_DungeonEvent_ForemanLedger",
        "/Game/Dungeons/UniversalEvents/MineEvents/Materials/M_DungeonEvent_DynamiteMagazine",
        "/Game/Dungeons/UniversalEvents/MineEvents/Materials/M_DungeonEvent_ToxicGasVent",
        "/Game/Dungeons/UniversalEvents/MineEvents/Materials/M_DungeonEvent_MinersRationCache",
        "/Game/Dungeons/UniversalEvents/MineEvents/Materials/M_DungeonEvent_CanaryCage",
        "/Game/Dungeons/UniversalEvents/MineEvents/Materials/M_DungeonEvent_MineSpiritShrine",
    ]
    for pkg in meshy_mats:
        mat = lib.load_asset(pkg)
        if mat and bool(mat.get_editor_property("two_sided")):
            mat.set_editor_property("two_sided", False)
            ed.recompile_material(mat)
            save_asset(mat)
            report["events_two_sided_disabled"].append(mat.get_name())
            print(f"[MAT-1SIDED-OK] {mat.get_name()} two_sided=False", flush=True)

    # --- PART 2: Enable Nanite on ALL heavy (>=5,000 tris) opaque QuarryCavern meshes ---
    cavern_assets = lib.list_assets("/Game/ForestPathStudy/VillageRegion/QuarryCavern", recursive=True, include_folder=False)
    total_cavern_tris = 0
    for pkg in sorted(cavern_assets):
        ad = lib.find_asset_data(pkg)
        if not ad.is_valid() or str(ad.asset_class_path.asset_name) != "StaticMesh":
            continue
        sm = lib.load_asset(pkg)
        if not sm:
            continue
        ns = sm.get_editor_property("nanite_settings")
        if bool(ns.enabled):
            continue
        tris = int(sm.get_num_triangles(0))
        if tris < 5000:
            continue

        # Verify every material slot is Nanite-compatible (Opaque/Masked)
        all_ok = True
        skip_reason = ""
        for i in range(len(sm.static_materials)):
            ok, reason = ensure_mat_nanite(sm.get_material(i), touched_mats)
            if not ok:
                all_ok = False
                skip_reason = f"slot{i}:{reason}"
                break
        if not all_ok:
            report["cavern_skipped"].append({"name": sm.get_name(), "tris": tris, "reason": skip_reason})
            print(f"[CAVERN-SKIP] {sm.get_name()} ({tris} tris) -> {skip_reason}", flush=True)
            continue

        if enable_nanite_on_sm(sm):
            total_cavern_tris += tris
            report["cavern_nanite_enabled"].append({"name": sm.get_name(), "tris": tris})
            print(f"[CAVERN-NANITE-OK] {sm.get_name()} ({tris} tris)", flush=True)
        else:
            report["cavern_skipped"].append({"name": sm.get_name(), "tris": tris, "reason": "build_nanite_data_failed"})
            print(f"[CAVERN-FAIL] {sm.get_name()} ({tris} tris)", flush=True)

    report["materials_nanite_flagged"] = sorted(touched_mats)
    report["cavern_converted_total_tris"] = total_cavern_tris
    OUT_REPORT.parent.mkdir(parents=True, exist_ok=True)
    OUT_REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(
        f"[OPT-DONE] events_nanite={len(report['events_nanite_enabled'])} "
        f"events_coll={len(report['events_simple_collision'])} "
        f"events_1sided={len(report['events_two_sided_disabled'])} "
        f"cavern_nanite={len(report['cavern_nanite_enabled'])} ({total_cavern_tris:,} tris) "
        f"cavern_skipped={len(report['cavern_skipped'])} "
        f"mats_flagged={len(touched_mats)}",
        flush=True,
    )


if __name__ == "__main__":
    main()
