"""Headless UE 5.8 in-place reimport of SK_SVCH_RealFoldingSights with split SVCH_FactoryMuzzle
material section (slot 9 -> M_KVInhibitor_barrel), preserving:
  - Exact asset path (/Game/Weapons/SVCH/Replacement20261018/RealSights20261019/SK_SVCH_RealFoldingSights)
  - Exact slots 0..8 material assignments & indices (MI_Manny_01=0, MI_Manny_02=1 -> modular_outfits.json 100% intact)
  - Exact LOD0 build settings, skeleton (SK_M4_HK416_Skeleton), normals, SightFinish linear vertex colors
  - Exact 18 V9 arm corrective morph targets via install_arm_correctives.py
"""
import hashlib
import json
from pathlib import Path
import unreal as u

PRJ = Path(r"D:\FPS3D\FPSGAME")
OUT_F = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SVCH_MuzzleRefit_20261223")
FBX_PATH = OUT_F / "SK_SVCH_RealFoldingSights_SplitMuzzle.fbx"
ROOT = "/Game/Weapons/SVCH/Replacement20261018/RealSights20261019"
MESH_PATH = ROOT + "/SK_SVCH_RealFoldingSights"

EAL = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
SK_ED = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)

mesh = u.load_asset(MESH_PATH)
assert mesh is not None, f"Missing {MESH_PATH}"
skel = mesh.skeleton
lod0_settings = SK_ED.get_lod_build_settings(mesh, 0)

# Snapshot exact existing material assignments before reimport
mat_map = {str(s.material_slot_name): s.material_interface for s in mesh.materials}
assert "KVInhibitor_barrel" in mat_map, f"Missing KVInhibitor_barrel in {list(mat_map)}"
mat_map["SVCH_FactoryMuzzle"] = mat_map["KVInhibitor_barrel"]

# Clear stale morph targets before reimport (exact pattern of RealSights20261019/refresh_mesh_surface.py)
mesh.modify()
for morph in list(mesh.get_editor_property("morph_targets")):
    mesh.remove_morph_target(morph.get_name(), False)

options = u.FbxImportUI()
options.automated_import_should_detect_type = False
options.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
options.import_as_skeletal = True
options.import_mesh = True
options.import_animations = False
options.import_materials = False
options.import_textures = False
options.create_physics_asset = False
options.skeleton = skel
options.skeletal_mesh_import_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
options.skeletal_mesh_import_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE

task = u.AssetImportTask()
task.filename = str(FBX_PATH)
task.destination_path = ROOT
task.destination_name = "SK_SVCH_RealFoldingSights"
task.automated = True
task.replace_existing = True
task.save = False
task.options = options
task.factory = u.FbxFactory()
AT.import_asset_tasks([task])

mesh = u.load_asset(MESH_PATH)
slots = list(mesh.materials)
for i, s in enumerate(slots):
    nm = str(s.material_slot_name)
    if nm.startswith("SVCH_New_FactorySights"):
        nm = "SVCH_New_FactorySights"
        s.material_slot_name = nm
    elif nm.startswith("SVCH_FactoryMuzzle"):
        nm = "SVCH_FactoryMuzzle"
        s.material_slot_name = nm
    assert nm in mat_map, f"Unexpected material slot {nm} (known: {list(mat_map)})"
    s.material_interface = mat_map[nm]
    slots[i] = s

# Verify exact slot order and arm slot indices [0, 1] BEFORE saving!
expected_names = [
    "MI_Manny_01",
    "MI_Manny_02",
    "KVInhibitor_PartA",
    "KVInhibitor_PartB",
    "KVInhibitor_barrel",
    "KVInhibitor_mag",
    "KVInhibitor_stock",
    "bullet_338lp",
    "SVCH_New_FactorySights",
    "SVCH_FactoryMuzzle",
]
actual_names = [str(s.material_slot_name) for s in slots]
assert actual_names == expected_names, f"Slot order mismatch! Got {actual_names}"
arm_materials = {i for i, s in enumerate(slots) if str(s.material_slot_name).startswith("MI_Manny_")}
assert sorted(arm_materials) == [0, 1], f"Arm slot indices shifted! Got {sorted(arm_materials)}"

mesh.set_editor_property("materials", slots)
SK_ED.set_lod_build_settings(mesh, 0, lod0_settings)
assert EAL.save_loaded_asset(mesh, False), f"Failed saving {MESH_PATH}"

helper = PRJ / "SourceAssets" / "SVCHRefinement20261018" / "install_arm_correctives.py"
morph_src = OUT_F / "a0cd930b648e_regenerated.json"
assert morph_src.exists(), f"Missing regenerated morph payload {morph_src}"
code = (
    helper.read_text(encoding="utf8")
    .replace("if s>=9", "if s in arm_materials")
    .replace(
        "P/'SourceAssets/BareSkinV9Rollout_20261017/Work/batch1/a0cd930b648e.json'",
        f"Path(r'{morph_src}')",
    )
)
exec(
    compile(code, str(helper), "exec"),
    {
        "__file__": str(helper),
        "TARGET_MESH": MESH_PATH,
        "RECEIPT_PATH": OUT_F / "arm_correctives_receipt.json",
        "arm_materials": arm_materials,
    },
)

# Post-save readback verification
mesh2 = u.load_asset(MESH_PATH)
saved_slots = [(i, str(s.material_slot_name), s.material_interface.get_path_name() if s.material_interface else None) for i, s in enumerate(mesh2.materials)]
saved_morphs = [str(m.get_name()) for m in mesh2.get_editor_property("morph_targets")]
assert len(saved_slots) == 10, f"Expected 10 slots, got {len(saved_slots)}"
assert saved_slots[9][1] == "SVCH_FactoryMuzzle", f"Slot 9 mismatch: {saved_slots[9]}"
assert len(saved_morphs) == 18, f"Expected 18 morph targets, got {len(saved_morphs)}"

uasset_path = PRJ / "Content" / "Weapons" / "SVCH" / "Replacement20261018" / "RealSights20261019" / "SK_SVCH_RealFoldingSights.uasset"
receipt = {
    "mesh": mesh2.get_path_name(),
    "uasset_sha256": hashlib.sha256(uasset_path.read_bytes()).hexdigest(),
    "fbx_sha256": hashlib.sha256(FBX_PATH.read_bytes()).hexdigest(),
    "slots": saved_slots,
    "morph_count": len(saved_morphs),
    "arm_slots": sorted(arm_materials),
}
(OUT_F / "ue_reimport_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf8")
print("SVCH_SPLIT_MUZZLE_UE_OK", f"slots={len(saved_slots)} morphs={len(saved_morphs)} slot9={saved_slots[9][1]}", flush=True)
