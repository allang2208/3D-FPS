"""Fix SM_M249_core_stock pitch-black shader binding and add 4-level LODs (100%/35%/12%/4%).
Rebinds slots 1/2/3 (body, buttpad, hardware) to the proven matte gun-gray CoreStock materials
already used by SM_PKM_core_stock (same CoreStock20260914 UV layout, +0 MB extra textures,
0 compile errors, full WeaponWetness/rain support) while keeping slot 0 (M24913_Interface) intact."""
import json
from pathlib import Path
import unreal as u

MESH_PATH = "/Game/Weapons/M249/CommonParts20261108/Meshes/SM_M249_core_stock"
OUT_JSON = r"D:\FPS3D\FPSGAME\Work\M249Upgrade_20261221\StockFix\m249_core_stock_fix_report.json"

TARGET_SLOTS = {
    "M24913_core_stock_1": "/Game/Weapons/PKMLowpoly20260922/SurfaceStandard20261001/Materials/MI_PKM_R01_stock_metal_02d084b612",
    "M24913_core_stock_2": "/Game/Weapons/PKMLowpoly20260922/SurfaceStandard20261001/Materials/MI_PKM_R01_rubber_78e9bced8c",
    "M24913_core_stock_3": "/Game/Weapons/PKMLowpoly20260922/SurfaceStandard20261001/Materials/MI_PKM_R01_stock_metal_b176676df9",
}

LOD_SPEC = (
    (1.00, 1.00),
    (0.35, 0.30),
    (0.12, 0.12),
    (0.04, 0.04),
)

SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
mesh = u.load_asset(MESH_PATH)
if mesh is None:
    raise RuntimeError("Missing " + MESH_PATH)

before_lods = int(SM_SUB.get_lod_count(mesh))
before_tris = [int(mesh.get_num_triangles(i)) for i in range(before_lods)]
slots = list(mesh.static_materials)
before_slots = [{"slot": str(s.material_slot_name), "mat": s.material_interface.get_path_name() if s.material_interface else None} for s in slots]

updated = 0
for idx, s in enumerate(slots):
    sname = str(s.material_slot_name)
    if sname in TARGET_SLOTS:
        mat = u.load_asset(TARGET_SLOTS[sname])
        if mat is None:
            raise RuntimeError("Missing target material: " + TARGET_SLOTS[sname])
        s.material_interface = mat
        slots[idx] = s
        updated += 1

if updated != 3:
    raise RuntimeError(f"Expected 3 updated slots on SM_M249_core_stock, got {updated}")

mesh.set_editor_property("static_materials", slots)

# Generate 4 LODs matching M249 tactical_telescopic & V5 legendary stock
red = u.StaticMeshReductionOptions()
red.auto_compute_lod_screen_size = False
red.reduction_settings = [
    u.StaticMeshReductionSettings(percent_triangles=frac, screen_size=sz)
    for frac, sz in LOD_SPEC
]
new_lods = int(SM_SUB.set_lods(mesh, red))
if new_lods != 4:
    raise RuntimeError(f"Expected 4 LODs on SM_M249_core_stock, got {new_lods}")

# Verify material slot names were preserved
after_slots = [{"slot": str(s.material_slot_name), "mat": s.material_interface.get_path_name() if s.material_interface else None} for s in list(mesh.static_materials)]
if [x["slot"] for x in after_slots] != [x["slot"] for x in before_slots]:
    raise RuntimeError("Slot names changed unexpectedly after LOD generation")

if not u.EditorLoadingAndSavingUtils.save_packages([mesh.get_outermost()], False):
    raise RuntimeError("Failed saving " + MESH_PATH)

report = {
    "asset": mesh.get_path_name(),
    "before_lods": before_lods,
    "before_tris": before_tris,
    "after_lods": new_lods,
    "after_tris": [int(mesh.get_num_triangles(i)) for i in range(new_lods)],
    "before_slots": before_slots,
    "after_slots": after_slots,
    "saved": True,
}
Path(OUT_JSON).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
print("M249_CORE_STOCK_FIXED", json.dumps(report))
