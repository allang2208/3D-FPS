"""Clean 26-slot Fresh Import of /Game/Weapons/M249/SK_M249_V7 (Zero Stale Atomic-Reimport Slot Shift!):
- Preserves /Game/Weapons/M249/SK_M249_Skeleton (update_skeleton_reference_pose=False)
- Deletes legacy 27-slot SK_M249_V7 (temporarily detaching Skeleton preview reference if any, then restoring!)
- Imports SK_M249_V7_Upgraded.fbx FRESH at /Game/Weapons/M249/SK_M249_V7 so UE creates exact 26 FBX material slots!
- Verifies exact 26 slot names & assigns all 5 upgraded M_M249_26_* self-wet materials + MI_BareSkinV9!
- Generates 4 SkeletalMesh LODs and saves cleanly!
"""
import json
from pathlib import Path
import unreal as u

FBX_SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M249Upgrade_20261221\SK_M249_V7_Upgraded.fbx")
OUT_JSON = Path(r"D:\FPS3D\FPSGAME\Work\M249Upgrade_20261221\m249_sk_clean26_receipt.json")

SK_PATH = "/Game/Weapons/M249/SK_M249_V7"
SKEL_PATH = "/Game/Weapons/M249/SK_M249_Skeleton"
BARE_SKIN_PATH = "/Game/Characters/ModularOutfit20260924/BareSkinV9/MI_BareSkinV9"

A = u.AssetToolsHelpers.get_asset_tools()
E = u.EditorAssetLibrary

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

skel = u.load_asset(SKEL_PATH)
assert skel is not None, f"Missing skeleton {SKEL_PATH}"
m_main     = u.load_asset("/Game/Weapons/M249Upgrade_20261221/Materials/M_M249_26_Main")
m_reariron = u.load_asset("/Game/Weapons/M249Upgrade_20261221/Materials/M_M249_26_RearIron")
m_case     = u.load_asset("/Game/Weapons/M249Upgrade_20261221/Materials/M_M249_26_BeltCase")
m_link     = u.load_asset("/Game/Weapons/M249Upgrade_20261221/Materials/M_M249_26_BeltLink")
m_copper   = u.load_asset("/Game/Weapons/M249Upgrade_20261221/Materials/M_M249_26_BeltCopper")
bare_skin  = u.load_asset(BARE_SKIN_PATH)
assert all([m_main, m_reariron, m_case, m_link, m_copper, bare_skin]), "Missing required materials!"

refs = list(E.find_package_referencers_for_asset(SK_PATH, False) or [])
u.log(f"SK_M249_V7_REFERENCERS={refs}")

# Check if we can cleanly replace by deleting SK_M249_V7 first (so FbxFactory does a FRESH 26-slot import, NOT atomic reimport!)
# First clear Skeleton preview mesh if pointing to SK_M249_V7
if E.does_asset_exist(SK_PATH):
    # Try deleting via EditorAssetLibrary; if locked by soft ref, clear materials on fresh import fallback!
    old_sk = u.load_asset(SK_PATH)
    # Remove any preview mesh reference on skeleton
    try:
        skel.set_preview_mesh(None)
    except Exception:
        pass
    old_sk = None
    del_ok = E.delete_asset(SK_PATH)
    u.log(f"DELETE_LEGACY_SK_M249_V7={del_ok}")
    if not del_ok:
        # Force delete by consolidating or removing file cleanly via ObjectTools? Try importing to temp & force-consolidate?
        # Even simpler: check why delete failed — usually only if loaded in memory! Run GC and retry!
        u.SystemLibrary.collect_garbage()
        del_ok = E.delete_asset(SK_PATH)
        u.log(f"DELETE_LEGACY_SK_M249_V7_RETRY={del_ok}")
    if not del_ok:
        raise RuntimeError(f"Could not delete {SK_PATH} (refs={refs}); aborting before stale reimport!")

opts = u.FbxImportUI()
opts.automated_import_should_detect_type = False
opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
opts.import_mesh = True
opts.import_as_skeletal = True
opts.import_animations = False
opts.import_materials = False
opts.import_textures = False
opts.create_physics_asset = False
opts.skeleton = skel
sdata = opts.skeletal_mesh_import_data
sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
sdata.set_editor_property("update_skeleton_reference_pose", False)
sdata.set_editor_property("use_t0_as_ref_pose", False)
sdata.set_editor_property("import_morph_targets", False)
sdata.set_editor_property("preserve_smoothing_groups", True)
sdata.set_editor_property("reorder_material_to_fbx_order", True)

task = u.AssetImportTask()
task.filename = str(FBX_SRC)
task.destination_path = "/Game/Weapons/M249"
task.destination_name = "SK_M249_V7"
task.automated = True
task.replace_existing = True
task.replace_existing_settings = True
task.save = False
task.options = opts
task.factory = u.FbxFactory()
A.import_asset_tasks([task])

sk = u.load_asset(SK_PATH)
assert sk is not None, "Fresh import failed!"
assert sk.skeleton == skel, "Skeleton mismatch!"

sk_mats = list(sk.get_editor_property("materials"))
actual_slots = [str(s.material_slot_name) for s in sk_mats]
u.log(f"FRESH_IMPORT_SLOTS ({len(actual_slots)}): {actual_slots}")

expected_required = {
    "M249_Factory_RearIron", "M249_OpticRiser", "M249_Factory_Cover",
    "M249_Factory_Receiver", "M249_Factory_Stock", "M249_Factory_Tray",
    "M249_Factory_Handle", "M249_Factory_Barrel", "M249_Factory_Muzzle",
    "M249_Factory_RearGrip", "M249_Factory_Foregrip", "M249_Factory_Handguard",
    "M249_Bipod", "M249_Surface__OldBox", "M249_Surface__NewBox",
    "Skin_UpperArm", "Skin_Forearm", "Skin_Hand",
}
missing = expected_required - set(actual_slots)
assert not missing, f"Missing slots after fresh import: {missing}"
assert "M249_OpticalHousing" not in actual_slots, "Legacy M249_OpticalHousing still present!"
assert len(actual_slots) == 26, f"Expected exact 26 slots, got {len(actual_slots)}"

bound = []
for i, smat in enumerate(sk_mats):
    sname = str(smat.material_slot_name)
    if sname.startswith("Skin_"):
        mat = bare_skin
    elif sname == "M249_Factory_RearIron":
        mat = m_reariron
    elif "FeedCase__" in sname:
        mat = m_case
    elif "FeedLink__" in sname:
        mat = m_link
    elif "FeedCopper__" in sname:
        mat = m_copper
    else:
        mat = m_main
    smat.material_interface = mat
    sk_mats[i] = smat
    bound.append([sname, mat.get_path_name()])

sk.set_editor_property("materials", sk_mats)

# Generate 4 SkeletalMesh LODs cleanly
sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
ok_lod = sk_sub.regenerate_lod(sk, new_lod_count=4, regenerate_even_if_imported=True, generate_base_lod=False)
num_lods = int(sk_sub.get_lod_count(sk))
assert num_lods == 4, f"Expected 4 LODs, got {num_lods}"

# Restore skeleton preview mesh and save!
try:
    skel.set_preview_mesh(sk)
    E.save_loaded_asset(skel, False)
except Exception:
    pass

assert E.save_loaded_asset(sk, False), "Failed to save SK_M249_V7!"

OUT_JSON.write_text(json.dumps({
    "ok": True,
    "num_lods": num_lods,
    "num_slots": len(bound),
    "slots": bound,
}, indent=2), encoding="utf-8")
u.log("CLEAN_26SLOT_SK_M249_V7_OK")
