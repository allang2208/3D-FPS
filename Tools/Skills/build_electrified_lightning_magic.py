"""Make a weapon-local copy of the live lightning spell, including its Detail layer."""
import hashlib
import json
from pathlib import Path
import sys
import unreal

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Build"))
import ue_python_queue

ue_python_queue.require_ue_ticket(__file__)

ROOT = Path(unreal.Paths.project_dir()).resolve()
SOURCE = "/Game/Skills/Lightning/NS_LightningChain"
DEST = "/Game/Weapons/ElectrifiedMelee/LightningMagic/NS_ElectrifiedLightningMagic"
SPLINE = "User.BladeSpline"
assets = unreal.EditorAssetLibrary
api = unreal.get_default_object(unreal.NiagaraToolset_System)


def disk_path(package):
    return ROOT / "Content" / (package.removeprefix("/Game/") + ".uasset")


dirty = {p.get_name() for p in unreal.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
if {SOURCE, DEST} & dirty or disk_path(DEST).exists() or assets.does_asset_exist(DEST):
    raise RuntimeError("Preserve existing and unsaved assets. Use an unused destination.")

source_sha = hashlib.sha256(disk_path(SOURCE).read_bytes()).hexdigest()
assets.make_directory(DEST.rsplit("/", 1)[0])
system = assets.duplicate_asset(SOURCE, DEST)
if not system:
    raise RuntimeError("Could not duplicate " + SOURCE)

# Same attachment conversion as the local storm-cloud arcs. Leave the spell's
# renderers, material inputs, particle lifetimes and animation curves intact.
emitters = ("Currency", "MainPower", "Detail")
for name in emitters:
    ref = unreal.NiagaraExt_StackItemReference()
    ref.set_editor_property("system", system)
    ref.set_editor_property("emitter_name", name)
    data = unreal.NiagaraExt_EmitterData()
    data.set_editor_property("property_values", json.dumps({"bLocalSpace": True, "SimTarget": "CPUSim"}))
    api.call_method("SetEmitterData", (ref, data))

system.set_editor_property("require_current_frame_data", True)
assets.set_metadata_tag(system, "Electrified.Source", SOURCE)
assets.set_metadata_tag(system, "Electrified.SourceSHA256", source_sha)
assets.set_metadata_tag(system, "Electrified.Presentation", "Lightning spell on moving weapon-local splines")
# Binding must be the final compilation step, otherwise the DI defaults can be replaced.
if not unreal.RainAssetEditor.bind_spline_user_object(system, SPLINE):
    raise RuntimeError("Failed to bind " + SPLINE)
if not assets.save_loaded_asset(system, False):
    raise RuntimeError("Failed to save " + DEST)

out = ROOT / "Saved/ElectrifiedMelee/lightning-magic-20261230.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps({
    "source": SOURCE, "source_sha256": source_sha, "saved": system.get_path_name(),
    "sha256": hashlib.sha256(disk_path(DEST).read_bytes()).hexdigest(),
    "local_emitters": emitters, "spline": SPLINE, "runtime_tested": False,
}, indent=2), encoding="utf-8")
unreal.log("ELECTRIFIED_LIGHTNING_MAGIC_SAVED " + system.get_path_name())
