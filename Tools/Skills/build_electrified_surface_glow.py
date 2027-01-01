"""Create a lighting-only variant of the surface discharge material. No rebake."""
from pathlib import Path
import hashlib
import json
import sys
import unreal

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Build"))
import ue_python_queue

ue_python_queue.require_ue_ticket(__file__)
root = Path(unreal.Paths.project_dir()).resolve()
source = "/Game/Weapons/ElectrifiedMelee/SurfaceDischarge/M_ElectrifiedSurface"
target = source + "Glow"
shader = root / "SourceAssets/ElectrifiedSurface20261230/SurfaceGlow.hlsl"
disk = root / "Content" / (target.removeprefix("/Game/") + ".uasset")
assets = unreal.EditorAssetLibrary
editor = unreal.MaterialEditingLibrary
dirty = {p.get_name() for p in unreal.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
if dirty.intersection((source, target)) or disk.exists() or assets.does_asset_exist(target):
    raise RuntimeError("Preserve existing or unsaved blade materials")

# Duplicate the matched two-UV graph, including depth, temporal AA and exposure.
# Only the existing custom expression changes. The V4 backup remains directly usable.
material = assets.duplicate_asset(source, target)
if not material:
    raise RuntimeError("Cannot duplicate the installed blade material")
node, = [e for e in editor.get_material_expressions(material)
         if isinstance(e, unreal.MaterialExpressionCustom)]
node.set_editor_property("code", shader.read_text(encoding="utf-8"))
node.set_editor_property("description", "Surface discharge | luminous filament and contact glow")
assets.set_metadata_tag(material, "Electrified.GlowSource", source)
editor.recompile_material(material)
if not assets.save_loaded_asset(material, False):
    raise RuntimeError("Cannot save " + target)
receipt = root / "Saved/ElectrifiedMelee/surface-glow-20261230.json"
receipt.parent.mkdir(parents=True, exist_ok=True)
receipt.write_text(json.dumps({
    "source": source, "saved": material.get_path_name(),
    "sha256": hashlib.sha256(disk.read_bytes()).hexdigest(),
    "shader_sha256": hashlib.sha256(shader.read_bytes()).hexdigest(),
    "runtime_tested": False,
}, indent=2), encoding="utf-8")
unreal.log("ELECTRIFIED_SURFACE_GLOW_SAVED " + material.get_path_name())
