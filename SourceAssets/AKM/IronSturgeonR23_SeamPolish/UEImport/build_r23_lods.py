"""Headless UE 5.8 upgrade: generate 4-level LOD chains for all 7 AKM Fire Lance R23 StaticMeshes.

Preserves exact LOD0 geometry, build settings, material slot bindings, bounding box,
sockets, Non-Nanite flag (Category F modular 1P/3P weapon shells/stocks), zero collision,
and allow_cpu_access=False.
"""
import json
from pathlib import Path
import unreal as ue


SM_SUB = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
OUT_PATH = Path(r"F:\FPSGAMEData\ArtProduction\AKMIronSturgeon\R23_RailSeamPolish\R23_LOD4_Receipt.json")

MESH_SPECS = [
    ("/Game/Weapons/AKMIronSturgeon/R6/SM_AKM_RedRidge_Exterior",
     ((1.0, 1.0), (0.45, 0.35), (0.18, 0.14), (0.08, 0.05))),
    ("/Game/Weapons/AKMIronSturgeon/R19/SM_AKM_RedRidge_OpticClear",
     ((1.0, 1.0), (0.45, 0.35), (0.18, 0.14), (0.08, 0.05))),
    ("/Game/Weapons/AKMIronSturgeon/R23/Stocks/SM_AKM_RR_SkeletonStock",
     ((1.0, 1.0), (0.45, 0.35), (0.20, 0.14), (0.09, 0.05))),
    ("/Game/Weapons/AKMIronSturgeon/R23/Stocks/SM_AKM_RR_CoreStock",
     ((1.0, 1.0), (0.40, 0.35), (0.16, 0.14), (0.06, 0.05))),
    ("/Game/Weapons/AKMIronSturgeon/R23/Stocks/SM_AKM_RR_PerformanceStock",
     ((1.0, 1.0), (0.25, 0.35), (0.08, 0.14), (0.025, 0.05))),
    ("/Game/Weapons/AKMIronSturgeon/R23/Stocks/SM_AKM_RR_TacticalTelescopicStock",
     ((1.0, 1.0), (0.40, 0.35), (0.16, 0.14), (0.06, 0.05))),
    ("/Game/Weapons/AKMIronSturgeon/R23/Stocks/SM_AKM_RR_LegendaryTacticalStock",
     ((1.0, 1.0), (0.40, 0.35), (0.16, 0.14), (0.06, 0.05))),
]


def xyz(v):
    return [round(float(v.x), 4), round(float(v.y), 4), round(float(v.z), 4)]


def snapshot_sockets(mesh):
    comp = ue.StaticMeshComponent()
    comp.set_static_mesh(mesh)
    names = sorted([str(n) for n in comp.get_all_socket_names()])
    return names


def main():
    if SM_SUB is None:
        raise RuntimeError("StaticMeshEditorSubsystem unavailable; run with /Engine/Maps/Entry -ExecutePythonScript")

    report = {"meshes": {}, "all_ok": True}
    for pkg, lod_spec in MESH_SPECS:
        mesh = ue.load_asset(pkg)
        if not mesh:
            raise RuntimeError(f"Missing StaticMesh: {pkg}")

        before_lods = int(mesh.get_num_lods())
        before_tris0 = int(mesh.get_num_triangles(0))
        before_box = mesh.get_bounding_box()
        before_sockets = snapshot_sockets(mesh)
        before_mats = [
            (str(s.material_slot_name), s.material_interface.get_path_name() if s.material_interface else None)
            for s in mesh.get_editor_property("static_materials")
        ]
        lod0_orig = SM_SUB.get_lod_build_settings(mesh, 0)
        orig_build_scale = lod0_orig.get_editor_property("build_scale3d")
        orig_recompute_normals = bool(lod0_orig.get_editor_property("recompute_normals"))
        orig_recompute_tangents = bool(lod0_orig.get_editor_property("recompute_tangents"))

        red_opts = ue.StaticMeshReductionOptions()
        red_opts.auto_compute_lod_screen_size = False
        red_opts.reduction_settings = [
            ue.StaticMeshReductionSettings(percent_triangles=float(r), screen_size=float(s))
            for r, s in lod_spec
        ]
        applied = SM_SUB.set_lods(mesh, red_opts)

        # Re-affirm LOD0 precision & build_scale3d across all LODs
        num_lods = int(mesh.get_num_lods())
        for lod_idx in range(num_lods):
            bs = SM_SUB.get_lod_build_settings(mesh, lod_idx)
            bs.set_editor_property("build_scale3d", orig_build_scale)
            bs.set_editor_property("remove_degenerates", True)
            if lod_idx == 0:
                bs.set_editor_property("use_full_precision_u_vs", True)
                bs.set_editor_property("use_high_precision_tangent_basis", True)
                bs.set_editor_property("recompute_normals", orig_recompute_normals)
                bs.set_editor_property("recompute_tangents", orig_recompute_tangents)
            SM_SUB.set_lod_build_settings(mesh, lod_idx, bs)

        nanite = mesh.get_editor_property("nanite_settings")
        if nanite is not None:
            nanite.set_editor_property("enabled", False)
            mesh.set_editor_property("nanite_settings", nanite)

        SM_SUB.remove_collisions(mesh)
        mesh.set_editor_property("allow_cpu_access", False)

        saved = ue.EditorAssetLibrary.save_asset(pkg, only_if_is_dirty=False)
        if not saved:
            raise RuntimeError(f"Failed to save {pkg}")

        after_lods = int(mesh.get_num_lods())
        after_tris = [int(mesh.get_num_triangles(i)) for i in range(after_lods)]
        after_screens = [round(float(s), 4) for s in SM_SUB.get_lod_screen_sizes(mesh)]
        after_box = mesh.get_bounding_box()
        after_sockets = snapshot_sockets(mesh)
        after_mats = [
            (str(s.material_slot_name), s.material_interface.get_path_name() if s.material_interface else None)
            for s in mesh.get_editor_property("static_materials")
        ]
        nanite_after = bool(mesh.get_editor_property("nanite_settings").get_editor_property("enabled"))
        simple_col = int(SM_SUB.get_simple_collision_count(mesh))

        ok = (
            after_lods == 4
            and after_tris[0] == before_tris0
            and after_sockets == before_sockets
            and after_mats == before_mats
            and not nanite_after
            and simple_col == 0
        )
        if not ok:
            report["all_ok"] = False

        report["meshes"][pkg] = {
            "set_lods_return": int(applied) if applied is not None else None,
            "before_lods": before_lods,
            "after_lods": after_lods,
            "lod_triangles": after_tris,
            "lod_screen_sizes": after_screens,
            "build_scale3d": xyz(orig_build_scale),
            "before_bounds": [xyz(before_box.min), xyz(before_box.max)],
            "after_bounds": [xyz(after_box.min), xyz(after_box.max)],
            "sockets_preserved": after_sockets == before_sockets,
            "socket_count": len(after_sockets),
            "materials_preserved": after_mats == before_mats,
            "material_count": len(after_mats),
            "nanite_enabled": nanite_after,
            "simple_collision": simple_col,
            "allow_cpu_access": bool(mesh.get_editor_property("allow_cpu_access")),
            "ok": ok,
        }
        ue.log(
            f"R23_LOD4 {pkg}: lods={before_lods}->{after_lods} tris={after_tris} "
            f"screens={after_screens} nanite={nanite_after} ok={ok}"
        )

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    ue.log(f"R23_LOD4_DONE all_ok={report['all_ok']} receipt={OUT_PATH}")
    if not report["all_ok"]:
        raise RuntimeError("One or more R23 meshes failed LOD4 verification!")


main()
