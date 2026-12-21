"""Export all 14 live tactical_telescopic StaticMeshes from UE 5.8 to FBX + dump exact material slot metadata."""
import json
from pathlib import Path
import unreal as u

OUT_DIR = Path(r"D:\FPS3D\FPSGAME\Work\TelescopicStockUpgrade_20261221\Game_R3\LiveExports")
OUT_DIR.mkdir(parents=True, exist_ok=True)

TARGETS = [
    ("M4",            "/Game/Weapons/TacticalTelescopicStock20260914/M4/SM_TacticalTelescopicStock"),
    ("AKM",           "/Game/Weapons/TacticalTelescopicStock20260914/AKM/SM_TacticalTelescopicStock"),
    ("AKM_RedRidge",  "/Game/Weapons/AKMIronSturgeon/R23/Stocks/SM_AKM_RR_TacticalTelescopicStock"),
    ("QBZ191",        "/Game/Weapons/TacticalTelescopicStock20260914/QBZ191/SM_TacticalTelescopicStock"),
    ("M16A2",         "/Game/Weapons/M16A2/UniversalAttachments20260920/Meshes/SM_M16_tactical_telescopic"),
    ("HK416",         "/Game/Weapons/HK416/CommonAttachments20260930/Meshes/SM_HK416_tactical_telescopic"),
    ("A762",          "/Game/Weapons/A762/Accessories05/Meshes/SM_A762_tactical_telescopic"),
    ("PKM",           "/Game/Weapons/PKMLowpoly20260922/Accessories14/Meshes/SM_PKM_tactical_telescopic"),
    ("SVD",           "/Game/Weapons/SVDDragunov20260922/StockAdapter20260923/Meshes/SM_SVD_tactical_telescopic"),
    ("M249",          "/Game/Weapons/M249/CommonParts20261108/Meshes/SM_M249_tactical_telescopic"),
    ("LMG201",        "/Game/Weapons/LMG201/Accessories22/Meshes/SM_LMG201_tactical_telescopic"),
    ("Super90",       "/Game/Weapons/Super90/CommonStocks20261013/Meshes/SM_Super90_tactical_telescopic"),
    ("M870",          "/Game/Weapons/M870/CommonFurniture20261016/Meshes/SM_M870_tactical_telescopic"),
    ("Saiga12K",      "/Game/Weapons/Saiga12K/Detail20261018/Attachments/SM_Saiga12K_tactical_telescopic"),
]

audit = {}
for key, asset_path in TARGETS:
    sm = u.load_asset(asset_path)
    assert isinstance(sm, u.StaticMesh), f"Failed to load StaticMesh: {asset_path}"
    fbx_out = OUT_DIR / f"{key}.fbx"
    task = u.AssetExportTask()
    task.object = sm
    task.filename = str(fbx_out)
    task.automated = True
    task.prompt = False
    task.replace_identical = True
    opts = u.FbxExportOption()
    opts.level_of_detail = False
    opts.collision = False
    opts.vertex_color = True
    opts.ascii = False
    task.options = opts
    ok = u.Exporter.run_asset_export_task(task)
    assert ok and fbx_out.exists(), f"Export failed for {key}"

    b = sm.get_bounding_box()
    slots = []
    for i, m in enumerate(sm.static_materials):
        try:
            imp_name = str(m.get_editor_property("imported_material_slot_name"))
        except Exception:
            imp_name = str(m.material_slot_name)
        slots.append({
            "index": i,
            "slot_name": str(m.material_slot_name),
            "imported_slot_name": imp_name,
            "material": m.material_interface.get_path_name() if m.material_interface else None,
        })
    audit[key] = {
        "asset_path": asset_path,
        "fbx": str(fbx_out),
        "lods": sm.get_num_lods(),
        "min_cm": [round(x, 3) for x in b.min.to_tuple()],
        "max_cm": [round(x, 3) for x in b.max.to_tuple()],
        "slots": slots,
    }
    u.log(f"EXPORTED_LIVE {key:14s}: lods={sm.get_num_lods()} slots={len(slots)} min={audit[key]['min_cm']} max={audit[key]['max_cm']}")

(OUT_DIR / "live_14_audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
u.log(f"EXPORTED_ALL_14_LIVE_STOCKS: {len(audit)}")
