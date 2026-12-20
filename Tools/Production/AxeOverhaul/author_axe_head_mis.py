# -*- coding: utf-8 -*-
"""Headless UE 5.8 isolated-host script: author & verify 4 new Lumber Axe head Material Instances
under /Game/Items/ProductionTools/Enhance20260925/ (parent: M_ToolHead_Master_Axe):
  - MI_ToolHead_Axe_Copper   (+2 铜)
  - MI_ToolHead_Axe_Silver   (+3 银)
  - MI_ToolHead_Axe_Platinum (+4 铂金)
  - MI_ToolHead_Axe_Gold     (+5 金)
Exact same metallic PBR shading parameters as MI_ToolHead_Pick_{Copper,Silver,Platinum,Gold}."""
from __future__ import annotations

import json
import os
from pathlib import Path

import unreal as u

DEST = "/Game/Items/ProductionTools/Enhance20260925"
MASTER_PATH = f"{DEST}/M_ToolHead_Master_Axe"
MODE = os.environ.get("AXE_MI_MODE", "author").strip().lower()
OUT_JSON = Path(os.environ.get(
    "AXE_MI_OUT",
    r"F:/FPSGAMEData/ArtProduction/OreVeinUpgrade20261204/AxeOverhaul_20261220/staged_mis.json",
))

SPECS = {
    "Copper": {
        "level": 2,
        "name": "铜",
        "scalars": {
            "Desaturate": 0.92,
            "MetallicUseConst": 1.0,
            "MetallicConst": 0.96,
            "RoughScale": 0.62,
            "ClearCoat": 0.05,
            "EmissiveStrength": 0.0,
        },
        "vectors": {
            "Tint": (0.72, 0.34, 0.19, 1.0),
            "EmissiveColor": (0.0, 0.0, 0.0, 1.0),
        },
    },
    "Silver": {
        "level": 3,
        "name": "银",
        "scalars": {
            "Desaturate": 0.98,
            "MetallicUseConst": 1.0,
            "MetallicConst": 1.0,
            "RoughScale": 0.42,
            "ClearCoat": 0.18,
            "EmissiveStrength": 0.0,
        },
        "vectors": {
            "Tint": (0.86, 0.89, 0.94, 1.0),
            "EmissiveColor": (0.0, 0.0, 0.0, 1.0),
        },
    },
    "Platinum": {
        "level": 4,
        "name": "铂金",
        "scalars": {
            "Desaturate": 0.96,
            "MetallicUseConst": 1.0,
            "MetallicConst": 0.98,
            "RoughScale": 0.44,
            "ClearCoat": 0.22,
            "EmissiveStrength": 0.0,
        },
        "vectors": {
            "Tint": (0.40, 0.66, 0.92, 1.0),
            "EmissiveColor": (0.0, 0.0, 0.0, 1.0),
        },
    },
    "Gold": {
        "level": 5,
        "name": "金",
        "scalars": {
            "Desaturate": 0.95,
            "MetallicUseConst": 1.0,
            "MetallicConst": 1.0,
            "RoughScale": 0.40,
            "ClearCoat": 0.25,
            "EmissiveStrength": 0.0,
        },
        "vectors": {
            "Tint": (0.94, 0.69, 0.18, 1.0),
            "EmissiveColor": (0.0, 0.0, 0.0, 1.0),
        },
    },
}


def author():
    tools = u.AssetToolsHelpers.get_asset_tools()
    eal = u.EditorAssetLibrary
    lib = u.MaterialEditingLibrary

    master = u.load_asset(MASTER_PATH)
    if master is None:
        raise RuntimeError(f"Missing master material: {MASTER_PATH}")

    # Verify M_ToolHead_Master_Axe exposes expected parameters
    s_names = {str(n) for n in lib.get_scalar_parameter_names(master)}
    v_names = {str(n) for n in lib.get_vector_parameter_names(master)}
    for k in ("Desaturate", "MetallicUseConst", "MetallicConst", "RoughScale"):
        assert k in s_names, f"M_ToolHead_Master_Axe missing scalar {k}: {sorted(s_names)}"
    assert "Tint" in v_names, f"M_ToolHead_Master_Axe missing Tint: {sorted(v_names)}"

    eal.make_directory(DEST)
    results = {}
    for key, spec in SPECS.items():
        name = f"MI_ToolHead_Axe_{key}"
        asset_path = f"{DEST}/{name}"
        if eal.does_asset_exist(asset_path):
            inst = u.load_asset(asset_path)
        else:
            inst = tools.create_asset(
                name, DEST, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
            )
        if inst is None:
            raise RuntimeError(f"Failed to create/load {asset_path}")

        inst.set_editor_property("parent", master)
        for pk, pv in spec["scalars"].items():
            if pk in s_names:
                lib.set_material_instance_scalar_parameter_value(inst, pk, float(pv))
        for pk, rgba in spec["vectors"].items():
            if pk in v_names:
                lib.set_material_instance_vector_parameter_value(inst, pk, u.LinearColor(*rgba))
        lib.update_material_instance(inst)
        if not eal.save_loaded_asset(inst, False):
            raise RuntimeError(f"Failed to save {asset_path}")

        results[key] = {
            "asset_path": inst.get_path_name(),
            "parent": master.get_path_name(),
            "level": spec["level"],
            "name": spec["name"],
        }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")


def readback():
    lib = u.MaterialEditingLibrary
    checked = {}
    for key, spec in SPECS.items():
        name = f"MI_ToolHead_Axe_{key}"
        asset_path = f"{DEST}/{name}"
        inst = u.load_asset(asset_path)
        if inst is None:
            raise RuntimeError(f"Readback failed to load {asset_path}")
        parent = inst.get_editor_property("parent")
        parent_path = parent.get_path_name() if parent else ""
        if "M_ToolHead_Master_Axe" not in parent_path:
            raise RuntimeError(f"Unexpected parent for {asset_path}: {parent_path}")
        tint = lib.get_material_instance_vector_parameter_value(inst, "Tint")
        metal = lib.get_material_instance_scalar_parameter_value(inst, "MetallicConst")
        rough = lib.get_material_instance_scalar_parameter_value(inst, "RoughScale")
        checked[key] = {
            "asset_path": inst.get_path_name(),
            "parent": parent_path,
            "tint": [round(float(tint.r), 4), round(float(tint.g), 4), round(float(tint.b), 4)],
            "metallic_const": round(float(metal), 4),
            "rough_scale": round(float(rough), 4),
        }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(checked, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    if MODE == "readback":
        readback()
    else:
        author()
