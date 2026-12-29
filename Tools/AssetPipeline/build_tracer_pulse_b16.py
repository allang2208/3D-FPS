"""Build only the two standard B16 materials using the existing rounded tracer mesh."""
import json
import os
from pathlib import Path

import unreal

root = Path(os.environ["FPSGAME_PULSE_B16_SOURCE"])
source = root / "SourceAssets/GunplayVFX20260914"
batch = Path(os.environ["FPSGAME_PULSE_B16_BATCH"])
dest = "/Game/Weapons/GunplayFX"
assets = unreal.EditorAssetLibrary
lib = unreal.MaterialEditingLibrary

materials = []
for template, name, shader in (
    ("M_BallisticTracerCapsuleV15", "M_BallisticPulseB16", "TracerPulseB16.hlsl"),
    ("M_BallisticTracerCapsuleHaloV15", "M_BallisticPulseB16Halo", "TracerPulseB16Halo.hlsl"),
):
    original = assets.load_asset(f"{dest}/{template}")
    mat = unreal.AssetToolsHelpers.get_asset_tools().duplicate_asset(name, dest, original)
    if not mat:
        raise RuntimeError(f"Failed to duplicate {template}")
    # Retain WPO, depth fade, exposure, AA outputs and all material inputs.
    nodes = [n for n in lib.get_material_expressions(mat)
             if isinstance(n, unreal.MaterialExpressionCustom)
             and not str(n.get_editor_property("description")).endswith("WPO")]
    if len(nodes) != 1:
        raise RuntimeError(f"Expected one shape expression for {template}")
    nodes[0].set_editor_property("description", "Gunplay Pulse B16 " + name)
    nodes[0].set_editor_property("code", (source / shader).read_text(encoding="utf-8"))
    assets.set_metadata_tag(mat, "Gunplay.PulseB16", "FPSGAME_PULSE_B16")
    lib.recompile_material(mat)
    if not assets.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed to save {name}")
    materials.append(mat.get_path_name())

receipt = {"materials": materials, "mesh": "/Game/Weapons/GunplayFX/SM_BallisticTracerCapsule",
           "runtime_tested": False}
(batch / "authored.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
unreal.log("PULSE_B16_SAVED " + json.dumps(receipt))
