r"""Step 0 (UE 5.8 -RenderOffScreen -d3d12): Export live FBXs of all 3 sniper hosts + all 4 existing sniper_skeleton_stock
assets to `Work/SniperSkeletonStockV2_20261226/LiveExport/` so our CAD Concept R1 matches every receiver rear profile,
shoulder LOP plane, cheekrest eye-height, and mount transform to 0.01 mm!"""
import json
from pathlib import Path
import unreal as u

OUT = Path(r"D:\FPS3D\FPSGAME\Work\SniperSkeletonStockV2_20261226\LiveExport")
OUT.mkdir(parents=True, exist_ok=True)

ASSETS = {
    "m24_skel_adv":   "/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_ReceiverStock_Advanced",
    "m24_skel_nat":   "/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_ReceiverStock_Native",
    "m24_adv_front":  "/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_AdvancedFront_ForIndependentGrip",
    "m24_sk":         "/Game/Weapons/M24/MotionMagazine20261027/SK_M24_MotionV9",
    "svd_sk":         "/Game/Weapons/SVDDragunov20260922/StockAdapter20260923/SK_SVD_ModularStock",
    "svd_skel_stock": "/Game/Weapons/SkeletonSniperStock20261031/Meshes/SM_SniperSkeleton_SVD",
    "svch_sk":        "/Game/Weapons/SVCH/Replacement20261018/RealSights20261019/SK_SVCH_RealFoldingSights",
    "svch_skel_stock":"/Game/Weapons/SkeletonSniperStock20261031/Meshes/SM_SniperSkeleton_SVCH",
    "grip_bal":       "/Game/Weapons/RearGripUGR2/Grips/SM_UGR2_Balanced",
}

fbx_opts = u.FbxExportOption()
fbx_opts.set_editor_property("ascii", False)
fbx_opts.set_editor_property("level_of_detail", False)
fbx_opts.set_editor_property("collision", False)
fbx_opts.set_editor_property("vertex_color", False)

manifest = {}
for k, path in ASSETS.items():
    a = u.load_asset(path)
    assert a is not None, f"Missing {path}"
    out_fbx = OUT / f"{k}.fbx"
    et = u.AssetExportTask()
    et.set_editor_property("object", a)
    et.set_editor_property("filename", str(out_fbx))
    et.set_editor_property("automated", True)
    et.set_editor_property("replace_identical", True)
    et.set_editor_property("prompt", False)
    et.set_editor_property("options", fbx_opts)
    assert bool(u.Exporter.run_asset_export_task(et)) and out_fbx.exists(), f"Export failed {k}"
    mats = []
    if isinstance(a, u.StaticMesh):
        mats = [{"idx": i, "slot": str(m.material_slot_name), "mat": m.material_interface.get_path_name() if m.material_interface else ""} for i, m in enumerate(a.static_materials)]
    elif isinstance(a, u.SkeletalMesh):
        mats = [{"idx": i, "slot": str(m.material_slot_name), "mat": m.material_interface.get_path_name() if m.material_interface else ""} for i, m in enumerate(a.materials)]
    manifest[k] = {"ue_path": path, "fbx": str(out_fbx), "materials": mats}
    u.log(f"EXPORTED_OK {k:16s} mats={len(mats)}")

(OUT.parent / "sniper_sources_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
u.log("STEP0_SNIPER_SOURCES_EXPORT_DONE")
