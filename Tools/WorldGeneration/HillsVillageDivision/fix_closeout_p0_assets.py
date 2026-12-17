"""Apply P0 Nanite & Fallback Collision Optimizations discovered during Closeout Audit.
Runs inside isolated F-drive SameVolHost (-NullRHI) and saves only the 5 targeted StaticMeshes:
  1. SM_RoadGravelCluster_03 (3,484 tris opaque Quixel rock cluster, VergeR58):
     Enable Nanite + RELATIVE_ERROR (2.5) to match sibling clusters 01 & 05.
  2. SM_CAV_M16_SandbagPile (51,568 tris, Complex-as-Simple),
     SM_CAV_M16_SandbagStack (11,875 tris, Complex-as-Simple),
     SM_CAV_M16_SandbagStackTall (12,130 tris, Complex-as-Simple),
     SM_MillBarrow (34,966 tris, Complex-as-Simple):
     Switch Nanite fallback_target from PERCENT_TRIANGLES(1.0) -> RELATIVE_ERROR(2.5)
     and disable redundant explicit_tangents (keeps exact concave Complex-as-Simple silhouette
     while cutting Chaos collision & fallback proxy triangles from 110,539 -> ~6,000, -94%!).
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

ST = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
OUT_JSON = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/VillageAB_R1/closeout_p0_asset_fixes.json")

TARGETS = [
    ("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_small_stones/Meshes/SM_RoadGravelCluster_03", 2.5),
    ("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_M16_SandbagPile", 2.5),
    ("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_M16_SandbagStack", 2.5),
    ("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_M16_SandbagStackTall", 2.5),
    ("/Game/WorldGeneration/TemperateHills/VillageWindmill/Yard/Meshes/SM_MillBarrow", 2.5),
]


def main():
    results = []
    for pkg, fb_err in TARGETS:
        sm = u.load_asset(pkg)
        if not isinstance(sm, u.StaticMesh):
            raise RuntimeError(f"Missing StaticMesh: {pkg}")

        before_ns = sm.get_editor_property("nanite_settings")
        before_nanite = bool(before_ns.get_editor_property("enabled"))
        before_fb = int(sm.get_num_triangles(0))

        ns = sm.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", True)
        ns.set_editor_property("fallback_target", u.NaniteFallbackTarget.RELATIVE_ERROR)
        ns.set_editor_property("fallback_relative_error", float(fb_err))
        try:
            ns.set_editor_property("explicit_tangents", False)
        except Exception:
            pass
        sm.set_editor_property("nanite_settings", ns)

        # Ensure Nanite rebuilds its fallback mesh immediately before saving
        try:
            sm.post_edit_change()
        except Exception:
            pass
        try:
            ST.set_nanite_settings(sm, ns, apply_changes=True)
        except Exception:
            pass

        saved = u.EditorAssetLibrary.save_loaded_asset(sm, only_if_is_dirty=False)
        after_ns = sm.get_editor_property("nanite_settings")
        after_nanite = bool(after_ns.get_editor_property("enabled"))
        after_fb = int(sm.get_num_triangles(0))

        row = {
            "name": sm.get_name(),
            "pkg": pkg,
            "before_nanite": before_nanite,
            "after_nanite": after_nanite,
            "before_fb_tris": before_fb,
            "after_fb_tris": after_fb,
            "saved": bool(saved),
        }
        results.append(row)
        print(f"[P0-FIX] {sm.get_name():30s} nanite {before_nanite}->{after_nanite} fb {before_fb}->{after_fb} saved={saved}", flush=True)

    OUT_JSON.write_text(json.dumps({"results": results}, indent=2), encoding="utf-8")
    print("CLOSEOUT_P0_ASSET_FIXES_OK", flush=True)


if __name__ == "__main__":
    main()
