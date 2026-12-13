"""Headless UE 5.8 importer for 「模仿声音的求救者 (mimicCaller)」 side grottoes (pattern: import_treasure_vault_ue5.py).

Imports every host variant listed in Content/ColdSteelData/mimic_caller_hosts.json into
/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Meshes/:
  SM_CAV_T_<Room>_Mimic<S>_Shell     Nanite ON,  complex-as-simple, M_CAV_VDB_TriplanarKarst (LINEAR VC)
  SM_CAV_T_<Room>_Mimic<S>_Terrain   Nanite OFF (POM floor, = vault terrain), complex-as-simple, M_CAV_R10_MineFloor
  SM_CAV_T_<Room>_Mimic<S>_Dressing  Nanite ON,  complex-as-simple, M_CAV_VDB_TriplanarKarst
Reuses the vault debris chunks (verified to exist) and reports prop-anchor mesh bounds.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import unreal as u

SRC_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/MimicCaller")
EXP_DIR = SRC_ROOT / "Exports"
HOSTS_JSON = Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelData/mimic_caller_hosts.json")
RECEIPT = Path(os.environ.get("MIMIC_IMPORT_RECEIPT", str(SRC_ROOT / "ue5_mimic_caller_import_receipt.json")))
DST_MESH = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Meshes"
MAT_VDB_PATH = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/VDB_CavernShell/Materials/M_CAV_VDB_TriplanarKarst"
MAT_FLOOR_PATH = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineFloor"
DEBRIS = [f"/Game/ForestPathStudy/VillageRegion/QuarryCavern/TreasureVault/Meshes/SM_CAV_TreasureVault_DebrisChunk_0{i}" for i in (1, 2, 3)]

EAL = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def must_load(path: str):
    a = u.load_asset(path)
    if a is None:
        raise RuntimeError(f"Failed to load asset: {path}")
    return a


def save_strict(asset, label: str) -> None:
    if not EAL.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"save_loaded_asset FAILED: {label}")


def import_static_mesh(asset_name: str, fbx: Path, mat, enable_nanite: bool) -> dict:
    if not fbx.exists():
        raise FileNotFoundError(fbx)
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal = False
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    sm_data = opts.static_mesh_import_data
    sm_data.convert_scene = True
    sm_data.convert_scene_unit = False
    sm_data.import_uniform_scale = 1.0
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.build_nanite = False
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    try:
        sm_data.set_editor_property("vertex_color_import_option", u.VertexColorImportOption.REPLACE)
    except Exception:
        pass
    task = u.AssetImportTask()
    task.filename = str(fbx)
    task.destination_path = DST_MESH
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])
    sm = must_load(f"{DST_MESH}/{asset_name}")
    sm.set_material(0, mat)
    ns = sm.get_editor_property("nanite_settings").copy()
    if enable_nanite:
        ns.enabled = True
        ns.explicit_tangents = True
        ns.generate_fallback = u.NaniteGenerateFallback.ENABLED
        ns.fallback_target = u.NaniteFallbackTarget.PERCENT_TRIANGLES
        ns.fallback_percent_triangles = 1.0
        sm.set_editor_property("nanite_settings", ns)
        if not u.PlazaInstanceTools.build_nanite_data(sm):
            raise RuntimeError(f"build_nanite_data failed on {asset_name}")
    else:
        ns.enabled = False
        sm.set_editor_property("nanite_settings", ns)
        SM_SUB.set_nanite_settings(sm, ns, True)
    SM_SUB.remove_collisions(sm)
    bs = sm.get_editor_property("body_setup")
    if bs:
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    save_strict(sm, asset_name)
    bb = sm.get_bounding_box()
    ns2 = sm.get_editor_property("nanite_settings")
    return {
        "path": sm.get_path_name(),
        "nanite": bool(ns2.enabled),
        "collision": str(bs.get_editor_property("collision_trace_flag")) if bs else None,
        "material": mat.get_path_name(),
        "min_cm": [round(bb.min.x, 1), round(bb.min.y, 1), round(bb.min.z, 1)],
        "max_cm": [round(bb.max.x, 1), round(bb.max.y, 1), round(bb.max.z, 1)],
    }


def main() -> None:
    t0 = time.time()
    print("[UE-MIMIC] START import_mimic_caller_grotto_ue5.py", flush=True)
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    EAL.make_directory(DST_MESH)
    mat_vdb = must_load(MAT_VDB_PATH)
    mat_floor = must_load(MAT_FLOOR_PATH)
    hosts = json.loads(HOSTS_JSON.read_text(encoding="utf-8"))["hosts"]
    only_keys = {k.strip().lower() for k in os.environ.get("MIMIC_IMPORT_KEYS", "shell,terrain,dressing").split(",") if k.strip()}
    print(f"[UE-MIMIC] import_keys={sorted(only_keys)}", flush=True)
    meshes = {}
    for h in hosts:
        for key, mat, nanite in (("shell", mat_vdb, True), ("terrain", mat_floor, False), ("dressing", mat_vdb, True)):
            if key not in only_keys:
                continue
            name = h[key].split("/")[-1]
            meshes[name] = import_static_mesh(name, EXP_DIR / f"{name}.fbx", mat, nanite)
            print(f"[UE-MIMIC] {name}: {meshes[name]}", flush=True)
    debris = {}
    for p in DEBRIS:
        a = u.load_asset(p)
        debris[p] = None if a is None else {"exists": True, "bbox": [round(a.get_bounding_box().min.z, 1), round(a.get_bounding_box().max.z, 1)]}
    props = {}
    for h in hosts:
        for pa in h.get("prop_anchors", []):
            m = pa["mesh"]
            if m in props:
                continue
            a = u.load_asset(m)
            if a is not None:
                bb = a.get_bounding_box()
                props[m] = {"min": [bb.min.x, bb.min.y, bb.min.z], "max": [bb.max.x, bb.max.y, bb.max.z]}
            else:
                props[m] = None
    rec = {"timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"), "elapsed_sec": round(time.time() - t0, 2),
           "meshes": meshes, "debris_reused": debris, "prop_bounds": props}
    RECEIPT.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT.write_text(json.dumps(rec, indent=2), encoding="utf-8")
    print("UE_MIMIC_IMPORT_RECEIPT=" + json.dumps({"elapsed_sec": rec["elapsed_sec"], "mesh_count": len(meshes)}), flush=True)
    print("[UE-MIMIC] DONE", flush=True)


if __name__ == "__main__":
    main()
