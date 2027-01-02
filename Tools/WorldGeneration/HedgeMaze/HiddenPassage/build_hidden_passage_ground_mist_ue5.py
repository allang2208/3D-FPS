"""Create / update the Hidden Passage room-scale ground-hugging volumetric mist Material Instance:
  /Game/Dungeons/HedgeMaze/HiddenPassage/Materials/MI_HM_HP_GroundMist

Directly inherits /Game/WorldGeneration/TemperateHills/MI_ValleyLowFog (exact Temperate Hills
ground-mist pipeline + 3D volume texture VT_PerlinWorley_Balanced_Copy, +0 MB texture VRAM).
Key dungeon adaptations (leaving MI_ValleyLowFog untouched):
  - UseDistanceFields? = False
  - UseCurlNoise?      = False (prevents WorldPosition*CurlNoise aliasing at HedgeMaze X~30,000 cm!)
  - UseEmissive?       = False (pure physically scattered volumetric mist, zero glowing glass cube!)
  - Room-scale BaseFogTiling / DetailFogTiling & slow creeping drift for 12-40 m crypt halls.

Usage via V4.2 queue:
  & ./Tools/Build/Invoke-UEPython.ps1 -ScriptPath D:/FPS3D/FPSGAME/Tools/WorldGeneration/HedgeMaze/HiddenPassage/build_hidden_passage_ground_mist_ue5.py -OutputPath ...
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

BUILD_DIR = Path(__file__).resolve().parents[3] / "Build"
if str(BUILD_DIR) not in sys.path:
    sys.path.insert(0, str(BUILD_DIR))
import ue_python_queue

ue_python_queue.require_ue_ticket(__file__, writes=True)

import unreal as u

DONOR_PATH = "/Game/WorldGeneration/TemperateHills/MI_ValleyLowFog"
PKG_DIR = "/Game/Dungeons/HedgeMaze/HiddenPassage/Materials"
ASSET_NAME = "MI_HM_HP_GroundMist"
ASSET_PATH = f"{PKG_DIR}/{ASSET_NAME}"
RECEIPT_PATH = Path(
    r"F:/FPSGAMEData/ArtProduction/HedgeMaze/20261230-HiddenPassageHorrorLightingAndMist/ground_mist_asset_receipt.json"
)
RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)


def main():
    eal = u.EditorAssetLibrary
    mel = u.MaterialEditingLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()

    donor = u.load_asset(DONOR_PATH)
    if not donor:
        raise RuntimeError(f"Missing Temperate Hills donor material: {DONOR_PATH}")

    eal.make_directory(PKG_DIR)
    if eal.does_asset_exist(ASSET_PATH):
        mi = u.load_asset(ASSET_PATH)
        if not isinstance(mi, u.MaterialInstanceConstant):
            raise RuntimeError(f"Existing asset is not MaterialInstanceConstant: {ASSET_PATH}")
    else:
        mi = tools.create_asset(
            ASSET_NAME,
            PKG_DIR,
            u.MaterialInstanceConstant,
            u.MaterialInstanceConstantFactoryNew(),
        )
        if not mi:
            raise RuntimeError(f"Failed to create {ASSET_PATH}")

    mel.set_material_instance_parent(mi, donor)

    # Static switches: disable DistanceFields, WorldPosition*CurlNoise aliasing at X~30k cm, and Emissive glass-box
    for sw_name, sw_val in (
        ("UseDistanceFields?", False),
        ("UseCurlNoise?", False),
        ("UseEmissive?", False),
    ):
        mel.set_material_instance_static_switch_parameter_value(mi, sw_name, sw_val)

    scalar_params = {
        "FogOverallDensity": 0.38,
        "EmissiveIntensity": 0.0,
        "FogEdgeRoundness": 2.08,
        "BaseFogContrast": 1.85,
        "DetailFogContrast": 2.00,
        "BaseFogIntensity": 1.35,
        "DetailFogIntensity": 1.10,
    }
    for k, v in scalar_params.items():
        mel.set_material_instance_scalar_parameter_value(mi, k, float(v))

    vector_params = {
        # Crisp room-scale Hills wispy tendrils (~6.2 m macro billows & ~2.9 m swirling ribbons with clear floor gaps)
        "BaseFogTiling": (16.0, 16.0, 10.0, 0.0),
        "DetailFogTiling": (34.0, 34.0, 20.0, 0.0),
        "BaseFogPanner": (0.016, 0.011, -0.0006, 0.0),
        "DetailFogPanner": (-0.022, 0.015, 0.0005, 0.0),
        # Ghostly pale silver-grey valley mist albedo (desaturated to avoid neon cyan tint under cool crypt fills)
        "FogColor": (0.76, 0.80, 0.84, 1.0),
        "FogShadowColor": (0.14, 0.17, 0.21, 1.0),
        "FogTopColor": (0.88, 0.91, 0.94, 1.0),
    }
    for k, rgba in vector_params.items():
        mel.set_material_instance_vector_parameter_value(mi, k, u.LinearColor(*rgba))

    mel.update_material_instance(mi)
    saved = eal.save_loaded_asset(mi, only_if_is_dirty=False)
    if not saved:
        raise RuntimeError(f"Failed to save {ASSET_PATH}")

    # Verify readback
    readback_switches = {}
    for sw_name in ("UseDistanceFields?", "UseCurlNoise?", "UseEmissive?"):
        readback_switches[sw_name] = bool(
            mel.get_material_instance_static_switch_parameter_value(mi, sw_name)
        )
    readback_scalars = {
        k: round(float(mel.get_material_instance_scalar_parameter_value(mi, k)), 4)
        for k in scalar_params
    }
    parent_path = mi.get_editor_property("parent").get_path_name()

    receipt = {
        "timestamp": datetime.now().astimezone().isoformat(),
        "asset_path": mi.get_path_name(),
        "parent_path": parent_path,
        "donor_path": DONOR_PATH,
        "saved": bool(saved),
        "static_switches": readback_switches,
        "scalars": readback_scalars,
        "vectors": {k: list(v) for k, v in vector_params.items()},
        "extra_texture_vram_mb": 0.0,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[HP-GROUND-MIST] SAVED {json.dumps(receipt)}", flush=True)

    # Hard assertion: static switches must all read back False!
    for sw_name, sw_val in readback_switches.items():
        if sw_val is not False:
            raise RuntimeError(f"Static switch {sw_name} failed to stick False: got {sw_val}")

    u.SystemLibrary.quit_editor()


if __name__ == "__main__":
    main()
