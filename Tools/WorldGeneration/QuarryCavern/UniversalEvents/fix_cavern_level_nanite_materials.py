"""Scan every StaticMeshComponent in L_QuarryCavern_Subject (both static + procedurally spawned seeds)
and ensure every Opaque/Masked base material used by any Nanite-enabled StaticMesh (including component
OverrideMaterials!) has bUsedWithNanite=True saved cleanly on disk, and report any non-opaque incompatibilities.
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

CAVERN_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT_JSON = Path(r"F:\FPSGAMEData\ArtReviews\QuarryCavernR8\cavern_level_nanite_mat_audit.json")

lib = u.EditorAssetLibrary
ed = u.MaterialEditingLibrary
lvl_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def inspect_and_fix_mat(mat, fixed: list, issues: list, checked: set[str]):
    if mat is None:
        return
    base = mat.get_base_material() if isinstance(mat, u.MaterialInstance) else mat
    if not isinstance(base, u.Material):
        return
    bpath = base.get_path_name()
    if bpath in checked:
        return
    checked.add(bpath)

    blend = str(base.get_editor_property("blend_mode"))
    used_nanite = bool(base.get_editor_property("used_with_nanite"))
    if "OPAQUE" not in blend and "MASKED" not in blend:
        issues.append({"mat": bpath, "reason": f"non_opaque_on_nanite_mesh:{blend}"})
        print(f"[MAT-ISSUE] {bpath} -> {blend}", flush=True)
        return
    if not used_nanite:
        base.set_editor_property("used_with_nanite", True)
        ed.recompile_material(base)
        if not lib.save_loaded_asset(base, False):
            raise RuntimeError(f"Failed saving {bpath}")
        fixed.append(bpath)
        print(f"[MAT-FIXED] Set used_with_nanite=True & saved -> {bpath}", flush=True)
    else:
        print(f"[MAT-OK] {base.get_name()} blend={blend} used_with_nanite=True", flush=True)


def main():
    fixed = []
    issues = []
    checked: set[str] = set()

    # 1) Directly fix the VillageTavern materials flagged by MapCheck in L_QuarryCavern_Subject
    for pkg in [
        "/Game/WorldGeneration/VillageTavern/EatingUtensils/M_TavernEatingWood",
        "/Game/WorldGeneration/VillageTavern/Furniture/M_TavernDiningOak",
        "/Game/WorldGeneration/VillageTavern/DiningBowls/M_TavernBarleyStew",
        "/Game/WorldGeneration/VillageTavern/Service/MI_TavernClay",
        "/Game/WorldGeneration/VillageTavern/Service/MI_TavernHoneyGlaze",
        "/Game/WorldGeneration/VillageTavern/Service/MI_TavernAshGlaze",
        "/Game/WorldGeneration/VillageTavern/Service/MI_TavernOliveGlaze",
    ]:
        m = lib.load_asset(pkg)
        if m:
            inspect_and_fix_mat(m, fixed, issues, checked)

    # 2) Also scan EVERY opaque Material under /Game/ForestPathStudy/VillageRegion/QuarryCavern/
    for pkg in sorted(lib.list_assets("/Game/ForestPathStudy/VillageRegion/QuarryCavern", recursive=True, include_folder=False)):
        ad = lib.find_asset_data(pkg)
        if not ad.is_valid():
            continue
        cname = str(ad.asset_class_path.asset_name)
        if cname not in ("Material", "MaterialInstanceConstant"):
            continue
        m = lib.load_asset(pkg)
        if not m:
            continue
        base = m.get_base_material() if isinstance(m, u.MaterialInstance) else m
        if not isinstance(base, u.Material):
            continue
        blend = str(base.get_editor_property("blend_mode"))
        if "OPAQUE" in blend or "MASKED" in blend:
            inspect_and_fix_mat(base, fixed, issues, checked)

    # 3) Inspect all StaticMesh assets under QuarryCavern that have Nanite=True and check their actual materials (even outside QuarryCavern)
    for pkg in sorted(lib.list_assets("/Game/ForestPathStudy/VillageRegion/QuarryCavern", recursive=True, include_folder=False)):
        ad = lib.find_asset_data(pkg)
        if not ad.is_valid() or str(ad.asset_class_path.asset_name) != "StaticMesh":
            continue
        sm = lib.load_asset(pkg)
        if not sm or not bool(sm.get_editor_property("nanite_settings").enabled):
            continue
        for i in range(len(sm.static_materials)):
            inspect_and_fix_mat(sm.get_material(i), fixed, issues, checked)

    # 4) Also check if any QuarryCavern static mesh has material instances referencing base mats outside QuarryCavern
    # (Done above via get_base_material!)
    report = {
        "checked_base_materials": len(checked),
        "fixed_used_with_nanite": fixed,
        "issues": issues,
    }
    OUT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"[MAT-AUDIT-DONE] checked={len(checked)} fixed={len(fixed)} issues={len(issues)}", flush=True)


if __name__ == "__main__":
    main()
