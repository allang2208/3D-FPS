"""Prepare one event-local variant of the existing rescue dissolve for Pavel."""
import json
from pathlib import Path
import unreal as u

project = Path(__file__).resolve().parents[4]
receipt_dir = (project / "Content").resolve().parent / "ArtProduction/QuarryCavern/LostSpellbook_20261212"
source = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/M_ElfRescueDissolve"
folder = "/Game/Dungeons/UniversalEvents/MineEvents/Materials"
name = "M_CAV_LostSpellbook_Dissolve"
dest = f"{folder}/{name}"
lib = u.EditorAssetLibrary
if lib.does_asset_exist(dest):
    material = lib.load_asset(dest)
else:
    donor = lib.load_asset(source)
    material = u.AssetToolsHelpers.get_asset_tools().duplicate_asset(name, folder, donor)
if not isinstance(material, u.Material):
    raise RuntimeError(f"Could not create event dissolve {dest}")

flags = ["used_with_skeletal_mesh", "used_with_clothing", "used_with_instanced_static_meshes"]
for flag in flags:
    material.set_editor_property(flag, True)
errors = u.MaterialEditingLibrary.recompile_material(material)
if errors or not lib.save_loaded_asset(material, False):
    raise RuntimeError(f"Could not save {dest}: {errors}")
receipt_dir.mkdir(parents=True, exist_ok=True)
receipt = {"source": source, "saved": material.get_path_name(),
           "usage": {flag: material.get_editor_property(flag) for flag in flags}}
(receipt_dir / "dissolve.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
u.log("[MAT-OK] " + json.dumps(receipt))
