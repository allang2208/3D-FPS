"""Headless UE 5.8 probe: export all 10 shipped bow risers (4 Dark + 6 WoodSteel) and reference sights
as FBX into Work/BowFactorySights_20261223/Probe/ for exact BVHTree multi-riser conformal fitting and QA."""
import json
from pathlib import Path
import unreal as u

OUT_DIR = Path(r"D:\FPS3D\FPSGAME\Work\BowFactorySights_20261223\Probe")
OUT_DIR.mkdir(parents=True, exist_ok=True)

ASSETS = {
    # Dark Bow (4 risers + reference sights)
    "dark_riser_original": "/Game/Weapons/DarkBow20260925/ElasticV15/SK_Bow_Flex_Original",
    "dark_riser_swift": "/Game/Weapons/DarkBow20260925/ElasticV15/SK_Bow_Flex_Swift",
    "dark_riser_heavy": "/Game/Weapons/DarkBow20260925/ElasticV15/SK_Bow_Flex_Heavy",
    "dark_riser_steady": "/Game/Weapons/DarkBow20260925/ElasticV15/SK_Bow_Flex_Steady",
    "dark_ref_woodbracket": "/Game/Weapons/DarkBow20260925/WoodBracketV19/SM_Bow_WoodBracketSight",
    "dark_ref_clearfield2x": "/Game/Weapons/DarkBow20260925/SingleLensOptics20260927/SM_Bow_Clearfield2x",
    "dark_grip": "/Game/Weapons/DarkBow20260925/GripContactV22/SM_Bow_GripWrap_Fitted",
    "dark_rest": "/Game/Weapons/DarkBow20260925/ModularV13/SM_Bow_ArrowRestWood",
    # WoodSteel Longbow (6 risers + reference optics)
    "ws_riser_original": "/Game/Weapons/WoodSteelLongbow20261026/SK_WoodSteelLongbow_Original",
    "ws_riser_swift": "/Game/Weapons/WoodSteelLongbow20261026/SK_WoodSteelLongbow_Swift",
    "ws_riser_heavy": "/Game/Weapons/WoodSteelLongbow20261026/SK_WoodSteelLongbow_Heavy",
    "ws_riser_steady": "/Game/Weapons/WoodSteelLongbow20261026/SK_WoodSteelLongbow_Steady",
    "ws_riser_farpeak": "/Game/Weapons/WoodSteelLongbow20261026/FarPeakV4/SK_HighlandLongbow_FarPeak",
    "ws_riser_cloudpiercer": "/Game/Weapons/WoodSteelLongbow20261026/CloudpiercerV9/SK_HighlandLongbow_Cloudpiercer",
    "ws_ref_optic2x": "/Game/Weapons/WoodSteelLongbow20261026/SM_WoodSteelLongbow_Optic2x",
    "ws_ref_peakwatch": "/Game/Weapons/WoodSteelLongbow20261026/Scope3to6V12/SM_Highland_Peakwatch3to6",
    "ws_grip": "/Game/Weapons/WoodSteelLongbow20261026/SM_WoodSteelLongbow_Grip",
    "ws_rest": "/Game/Weapons/WoodSteelLongbow20261026/SM_WoodSteelLongbow_Rest",
}


def export_fbx(asset, out_path: Path):
    opts = u.FbxExportOption()
    opts.ascii = False
    opts.collision = False
    opts.export_morph_targets = False
    opts.level_of_detail = False
    opts.vertex_color = True
    opts.export_local_time = False
    task = u.AssetExportTask()
    task.object = asset
    task.filename = str(out_path)
    task.automated = True
    task.prompt = False
    task.replace_identical = True
    task.options = opts
    ok = u.Exporter.run_asset_export_task(task)
    assert ok and out_path.exists(), f"Export failed: {asset.get_path_name()} -> {out_path}"


def main():
    report = {}
    for key, pkg in ASSETS.items():
        asset = u.load_asset(pkg)
        assert asset is not None, f"Missing asset: {pkg}"
        fbx_path = OUT_DIR / f"{key}.fbx"
        export_fbx(asset, fbx_path)
        if isinstance(asset, u.StaticMesh):
            b = asset.get_bounding_box()
            bmin, bmax = b.min, b.max
            mats = [str(m.material_slot_name) for m in asset.get_editor_property("static_materials")]
            kind = "StaticMesh"
        else:
            bsb = asset.get_bounds()
            bmin = bsb.origin - bsb.box_extent
            bmax = bsb.origin + bsb.box_extent
            mats = [str(m.material_slot_name) for m in asset.materials]
            kind = "SkeletalMesh"
        report[key] = {
            "path": asset.get_path_name(),
            "kind": kind,
            "fbx": str(fbx_path),
            "bounds_min": [round(float(bmin.x), 3), round(float(bmin.y), 3), round(float(bmin.z), 3)],
            "bounds_max": [round(float(bmax.x), 3), round(float(bmax.y), 3), round(float(bmax.z), 3)],
            "materials": mats,
        }
        print(f"PROBED {key}: {kind} min={report[key]['bounds_min']} max={report[key]['bounds_max']}")
    (OUT_DIR / "risers_probe.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print(f"PROBE_COMPLETE count={len(report)}")


if __name__ == "__main__":
    main()
