"""Offline SSS-26M reconstruction. Run only on the files staged by rebuild.py."""
import ast
import json
import math
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True


def extract():
    import bpy
    from lmg201_v3_common import export_collection_to_npz
    bpy.ops.wm.open_mainfile(filepath=str(HERE / "SSS26M_Production_HiLo_Master.blend"),
                             use_scripts=False, load_ui=False)
    if bpy.data.libraries or any(i.filepath and not i.packed_file for i in bpy.data.images):
        raise RuntimeError("Unexpected external links in the shared master")
    lo = bpy.data.collections["LowPoly"]
    export_collection_to_npz(lo, HERE / "low.npz", HERE / "low.json")
    tags = json.loads((HERE / "low.json").read_text(encoding="utf8"))
    if len(tags) != 19 or not tags[0]["name"].startswith("SSS_00_CurvedBridge"):
        raise ValueError("Expected 19 SSS parts with the deformed bridge first")


def pack():
    # Retain the project's UV algorithm, point its one absolute import at this stage.
    path = HERE / "lmg201_v3_uv_packer.py"
    tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    assignments = [s for s in tree.body if isinstance(s, ast.Assign)
                   and getattr(s.targets[0], "id", "") == "RL_DIR"]
    if len(assignments) != 1:
        raise ValueError("UV packer interface changed")
    assignments[0].value = ast.Constant(str(HERE))
    names = {"__name__": "uv_packer"}
    exec(compile(ast.fix_missing_locations(tree), path.name, "exec"), names)
    names["unwrap_and_pack_npz"](HERE, "SSS26M_Hero", gap=7, use_nest=True)


def build():
    # Only pure geometry routines. No historical Work paths or rendering code.
    path = HERE / "step3_assemble_4_sniper_bins.py"
    tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    pick = {"smootherstep_np", "conform_sss26m_variant", "write_ue_bin", "make_transform_mm"}
    tree.body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in pick]
    if {fn.name for fn in tree.body} != pick:
        raise ValueError("Stock assembly interface changed")
    env = dict(np=np, math=math, Path=Path, HW_MAIN=15.8, json=json)
    exec(compile(tree, path.name, "exec"), env)
    # Chunk identity stays independent of host. Only the bridge and mount differ.
    data = dict(np.load(HERE / "low.npz"))
    mik = dict(np.load(HERE / "mikk.npz"))
    uv = np.load(HERE / "uv.npy")
    config = json.loads((HERE / "fit.json").read_text(encoding="utf8"))
    result = {}
    for key, spec in config["stocks"].items():
        scale = spec["scale"]
        transform = env["make_transform_mm"](*spec["xyz_mm"], scale, spec["yaw"])
        bridge = {k: v / scale for k, v in spec["bridge_mm"].items()}
        stock = env["conform_sss26m_variant"](data, mik, uv, bridge, transform)
        slots = ["MI_SSS26M_Weathered"]
        parts = []
        if key.startswith("SM_M24"):
            receiver = dict(np.load(HERE / (key + ".npz")))
            parts.append((*[receiver[k] for k in ("points", "faces", "normals", "uv")], 0))
            slots.insert(0, "M24_NewReceiverMetal")
        parts.append((*stock, len(parts)))
        result[key] = env["write_ue_bin"](key, slots, parts, [HERE / (key + ".bin")])
    (HERE / "registry.json").write_text(json.dumps(result, indent=2), encoding="utf8")


if __name__ == "__main__":
    {"extract": extract, "pack": pack, "build": build}[sys.argv[-1]]()
