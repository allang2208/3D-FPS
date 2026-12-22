"""Headless UE 5.8 Importer for HedgeMaze Transition-Room Rectangular Reflecting Spring Rill.

Imports from F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/SpringRill/Meshes/
into formal UE package folder /Game/Dungeons/HedgeMaze/SpringRill/Meshes/:
  - SM_HM_SpringRill_Stone  (Non-Nanite 3-LOD walkable stepped stonework + 15 KBoxElem CTF_USE_SIMPLE_AS_COMPLEX colliders,
                             material M_HM_A41_Tideline; runtime upgrades cleanly to M_CW2_Stone via ClearwaterSamples)
  - SM_HM_SpringRill_Water  (Non-Nanite 3 authored LODs matching mesh_policy.py GRID water contract,
                             material MI_HM_A32_ClearwaterFont; runtime upgrades to MI_CWR_Basin via ClearwaterRain)
  (Bank foliage reuses approved PlanA29 garden understory meshes directly in C++ — no custom plant mesh!)

Run:
  "E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" ^
      "D:/FPS3D/FPSGAME/FPSGAME.uproject" -NullRHI -unattended -nop4 -nosplash -NoSound ^
      -run=pythonscript -script="D:/FPS3D/FPSGAME/Tools/WorldGeneration/HedgeMaze/SpringRill/import_spring_rill_ue5.py"
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

import unreal as u

HM_SOURCE = Path(os.getenv("HM_SOURCE", "F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
SRC_DIR = HM_SOURCE / "SpringRill"
MANIFEST_PATH = SRC_DIR / "spring_rill_manifest.json"
DEST_FOLDER = "/Game/Dungeons/HedgeMaze/SpringRill/Meshes"

MAT_STONE_PATH = "/Game/Dungeons/HedgeMaze/PlanA41/Materials/M_HM_A41_Tideline"
MAT_WATER_PATH = "/Game/Dungeons/HedgeMaze/PlanA32/Materials/MI_HM_A32_ClearwaterFont"


def must_load(path: str):
    asset = u.load_asset(path)
    if asset is None:
        raise RuntimeError(f"Missing required UE asset: {path}")
    return asset


def import_static_mesh(fbx_path: Path, asset_name: str, dest_folder: str) -> u.StaticMesh:
    if not fbx_path.exists():
        raise FileNotFoundError(str(fbx_path))

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = dest_folder
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH

    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.generate_lightmap_u_vs = False
    sm_data.convert_scene = True
    sm_data.convert_scene_unit = True
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    sm_data.normal_generation_method = u.FBXNormalGenerationMethod.MIKK_T_SPACE
    sm_data.remove_degenerates = True
    task.options = opts

    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    sm = must_load(f"{dest_folder}/{asset_name}")
    if not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"Imported asset is not a StaticMesh: {asset_name}")
    return sm


def apply_kbox_collisions(sm: u.StaticMesh, mesh_sub, boxes_cm: list[dict]) -> int:
    sm.modify()
    mesh_sub.remove_collisions(sm)
    body = sm.get_editor_property("body_setup")
    agg = body.get_editor_property("agg_geom")
    elems = []
    for col in boxes_cm:
        b = u.KBoxElem()
        c = col["center_cm"]
        s = col["size_cm"]
        b.set_editor_property("center", u.Vector(float(c[0]), float(c[1]), float(c[2])))
        b.set_editor_property("x", float(s[0]))
        b.set_editor_property("y", float(s[1]))
        b.set_editor_property("z", float(s[2]))
        elems.append(b)
    agg.set_editor_property("box_elems", elems)
    body.set_editor_property("agg_geom", agg)
    body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    sm.set_editor_property("body_setup", body)
    return mesh_sub.get_simple_collision_count(sm)


def apply_3lod_non_nanite(sm: u.StaticMesh, mesh_sub, parts: tuple[float, float], distances: tuple[float, float]):
    sm.modify()
    ns = sm.get_editor_property("nanite_settings")
    ns.enabled = False
    ns.fallback_percent_triangles = 1.0
    mesh_sub.set_nanite_settings(sm, ns, True)

    options = u.StaticMeshReductionOptions()
    options.auto_compute_lod_screen_size = False
    specs = []
    for weight, size in zip((1.0,) + parts, (1.0, 0.28, 0.12)):
        tier = u.StaticMeshReductionSettings()
        tier.percent_triangles = weight
        tier.screen_size = size
        specs.append(tier)
    options.reduction_settings = specs
    mesh_sub.set_lods(sm, options)

    radius = sm.get_bounds().sphere_radius
    f = radius / math.tan(math.radians(37.5))
    s1 = min(0.86, f / distances[0])
    s2 = min(0.60 * s1, f / distances[1])
    mesh_sub.set_lod_screen_sizes(sm, [1.0, s1, s2])


def main():
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    lib = u.EditorAssetLibrary
    lib.make_directory(DEST_FOLDER)

    mat_stone = must_load(MAT_STONE_PATH)
    mat_water = must_load(MAT_WATER_PATH)

    # 1) SM_HM_SpringRill_Stone: Nanite walkable stepped stonework (11.5k tris, 4-6 HISM instances/run, M_HM_A41_Tideline used_with_nanite=True) + 15 KBoxElem colliders
    stone_fbx = Path(manifest["meshes"]["spring_rill_stone"]["fbx"])
    sm_stone = import_static_mesh(stone_fbx, "SM_HM_SpringRill_Stone", DEST_FOLDER)
    sm_stone.modify()
    sm_stone.set_material(0, mat_stone)
    apply_3lod_non_nanite(sm_stone, mesh_sub, parts=(0.68, 0.38), distances=(3200.0, 6800.0))
    ns_s = sm_stone.get_editor_property("nanite_settings")
    ns_s.enabled = True
    ns_s.explicit_tangents = True
    ns_s.fallback_target = u.NaniteFallbackTarget.PERCENT_TRIANGLES
    ns_s.fallback_percent_triangles = 1.0
    mesh_sub.set_nanite_settings(sm_stone, ns_s, True)
    box_count = apply_kbox_collisions(sm_stone, mesh_sub, manifest["collision_boxes_cm"])
    assert box_count == len(manifest["collision_boxes_cm"]), f"Expected {len(manifest['collision_boxes_cm'])} boxes, got {box_count}"
    assert lib.save_loaded_asset(sm_stone, False), "Failed saving SM_HM_SpringRill_Stone"

    # 2) SM_HM_SpringRill_Water: Non-Nanite 3 authored LODs (matching SM_HM_A40_Pool policy) + zero collision
    water_fbx = Path(manifest["meshes"]["spring_rill_water"]["fbx"])
    water_l1 = Path(manifest["meshes"]["spring_rill_water_l1"]["fbx"])
    water_l2 = Path(manifest["meshes"]["spring_rill_water_l2"]["fbx"])
    sm_water = import_static_mesh(water_fbx, "SM_HM_SpringRill_Water", DEST_FOLDER)
    sm_water.modify()
    mesh_sub.remove_collisions(sm_water)
    ns_w = sm_water.get_editor_property("nanite_settings")
    ns_w.enabled = False
    mesh_sub.set_nanite_settings(sm_water, ns_w, True)
    assert mesh_sub.import_lod(sm_water, 1, str(water_l1)) == 1, "Failed importing water LOD1"
    assert mesh_sub.import_lod(sm_water, 2, str(water_l2)) == 2, "Failed importing water LOD2"
    # Bind MI_HM_A32_ClearwaterFont to EVERY material slot created by LOD0/1/2 (prevents WorldGridMaterial on LOD1/LOD2!)
    for slot_idx in range(len(sm_water.get_editor_property("static_materials"))):
        sm_water.set_material(slot_idx, mat_water)
    w_rad = sm_water.get_bounds().sphere_radius
    wf = w_rad / math.tan(math.radians(37.5))
    ws1 = min(0.86, wf / 3500.0)
    ws2 = min(0.60 * ws1, wf / 8000.0)
    mesh_sub.set_lod_screen_sizes(sm_water, [1.0, ws1, ws2])
    assert lib.save_loaded_asset(sm_water, False), "Failed saving SM_HM_SpringRill_Water"

    receipt = {
        "stone": {
            "asset": f"{DEST_FOLDER}/SM_HM_SpringRill_Stone",
            "lods": mesh_sub.get_lod_count(sm_stone),
            "boxes": box_count,
            "bounds_cm": [round(sm_stone.get_bounds().box_extent.x * 2, 2),
                          round(sm_stone.get_bounds().box_extent.y * 2, 2),
                          round(sm_stone.get_bounds().box_extent.z * 2, 2)],
        },
        "water": {
            "asset": f"{DEST_FOLDER}/SM_HM_SpringRill_Water",
            "lods": mesh_sub.get_lod_count(sm_water),
            "bounds_cm": [round(sm_water.get_bounds().box_extent.x * 2, 2),
                          round(sm_water.get_bounds().box_extent.y * 2, 2)],
        },
    }
    (SRC_DIR / "ue_import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log_warning("SPRING_RILL_UE_IMPORT_OK " + json.dumps(receipt))


if __name__ == "__main__":
    main()
