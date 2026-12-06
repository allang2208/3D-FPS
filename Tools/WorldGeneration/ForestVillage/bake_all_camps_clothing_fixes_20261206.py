"""Bake & Re-import ALL 4 Repaired Camp Worker Garment SkeletalMeshes in UE 5.8 (2026-12-06):
  1. /Game/Characters/VillageMasterArtisan/SK_MasterArtisan_Workwear  (smooth V-neck clip, 0 shoulder holes, clean Lapel/Apron)
  2. /Game/Characters/VillageBlacksmithNPC20261118/SK_Smith_Outfit    (straps/bib/belt/apron cleared outside R59 abducted shirt)
  3. /Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/SK_Obs_AssistantMale_Body   (smooth bisected + hemmed collar)
  4. /Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/SK_Obs_AssistantFemale_Body (smooth bisected + hemmed collar + chest clearance)

Preserves 100% of existing Skeletons, Materials, Animations & LOD counts; checks MH_DEP == 0!
"""
from __future__ import annotations

import gzip
import json
import os
from pathlib import Path
import unreal as u

FIX_DIR = Path(r"F:\FPSGAMEData\ArtProduction\HillsForestPath\AllCampsClothingFix_20261206")
OBS_ASM = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\MountainObservatory\Assistants\Assembly")
BODY_PATH = "/Game/Characters/VillageBlacksmithNPC20261118/SK_Smith_Body"

geo = u.GeometryScript_AssetUtils
binding = u.GeometryScript_BoneWeights
mat_api = u.GeometryScript_Materials
list_api = u.GeometryScript_List
skel_ed = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
lib = u.EditorAssetLibrary
atools = u.AssetToolsHelpers.get_asset_tools()
ar = u.AssetRegistryHelpers.get_asset_registry()


def bake_workwear_json(ref_dm, label: str, asset_path: str, json_gz: Path, fmt: str) -> dict:
    target = u.load_asset(asset_path)
    if not target:
        raise RuntimeError(f"Missing target SkeletalMesh: {asset_path}")

    orig_mats = list(target.get_editor_property("materials"))
    orig_interfaces = [m.material_interface for m in orig_mats]
    orig_slot_names = [str(m.material_slot_name) for m in orig_mats]

    with gzip.open(json_gz, "rt", encoding="utf-8") as fh:
        data = json.load(fh)

    if fmt == "artisan_fmt":
        if len(data["materials"]) != len(orig_interfaces):
            raise RuntimeError(f"{label}: slot count mismatch {len(data['materials'])} vs {len(orig_interfaces)}")
        points = [u.Vector(*pt) for pt in data["p"]]
        normals = [u.Vector(*nm) for nm in data["n"]]
        uvs = [u.Vector2D(*uv) for uv in data["uv"]]
        faces = [u.IntVector(*tri) for tri in data["tri"]]
        weights = data["w"]
        tri_mats = data["m"]
    else:
        if len(data["material_slots"]) != len(orig_interfaces):
            raise RuntimeError(f"{label}: slot count mismatch {len(data['material_slots'])} vs {len(orig_interfaces)}")
        points, normals, uvs, weights, faces = [], [], [], [], []
        indices = {}
        for i, tri in enumerate(data["triangles"]):
            out_face = []
            for j, v in enumerate(tri):
                uv = data["uv"][i][j]
                n = data["normals"][i][j]
                key = (v, round(uv[0], 5), round(uv[1], 5), round(n[0], 5), round(n[1], 5), round(n[2], 5))
                if key not in indices:
                    indices[key] = len(points)
                    points.append(u.Vector(*data["positions"][v]))
                    normals.append(u.Vector(*n))
                    uvs.append(u.Vector2D(*uv))
                    weights.append(data["weights"][v])
                out_face.append(indices[key])
            faces.append(u.IntVector(*out_face))
        tri_mats = data["triangle_materials"]

    dm = u.DynamicMesh()
    buffers = u.GeometryScriptSimpleMeshBuffers(vertices=points, normals=normals, uv0=uvs, triangles=faces)
    u.GeometryScript_MeshEdits.append_buffers_to_mesh(dm, buffers, 0, True)
    binding.copy_bones_from_mesh(ref_dm, dm)
    binding.mesh_create_bone_weights(dm)
    for i, row in enumerate(weights):
        binding.set_vertex_bone_weights(
            dm, i, [u.GeometryScriptBoneWeight(bone_index=int(b), weight=float(w)) for b, w in row if w > 0.0]
        )

    set_all_mats = next(
        getattr(mat_api, n) for n in dir(mat_api) if n.lower().replace("_", "") == "setalltrianglematerialids"
    )
    set_all_mats(dm, list_api.convert_array_to_index_list(tri_mats, u.GeometryScriptIndexType.MATERIAL_ID), True)

    settings = u.GeometryScriptCopyMeshToAssetOptions(
        replace_materials=True,
        new_materials=orig_interfaces,
        new_material_slot_names=orig_slot_names,
        enable_recompute_normals=False,
        enable_recompute_tangents=True,
        bone_hierarchy_mismatch_handling=u.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON,
    )
    _, res = geo.copy_mesh_to_skeletal_mesh(dm, target, settings, u.GeometryScriptMeshWriteLOD(lod_index=0))
    if res != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f"copy_mesh_to_skeletal_mesh failed on {label}")

    if not skel_ed.regenerate_lod(target, 3, True, False):
        raise RuntimeError(f"regenerate_lod failed on {label}")
    if not lib.save_loaded_asset(target, False):
        raise RuntimeError(f"save_loaded_asset failed on {label}")

    rec = {
        "asset": target.get_path_name(),
        "verts": len(points),
        "tris": len(faces),
        "lods": int(skel_ed.get_lod_count(target)),
        "slots": orig_slot_names,
    }
    print(f"[BAKE-CLOTH] {label}: {rec}", flush=True)
    return rec


def reimport_obs_assistant(mesh_name: str, dest_dir: str, mat_path: str) -> dict:
    asset_path = f"{dest_dir}/{mesh_name}"
    skel_path = f"{dest_dir}/{mesh_name}_Skeleton"
    existing_skel = u.load_asset(skel_path)
    mat_obj = u.load_asset(mat_path)
    if not existing_skel or not mat_obj:
        raise RuntimeError(f"Missing existing skeleton or material for {mesh_name}: {skel_path} / {mat_path}")

    fbx_path = OBS_ASM / f"{mesh_name}.fbx"
    if not fbx_path.is_file():
        raise RuntimeError(f"Missing FBX: {fbx_path}")

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = dest_dir
    task.destination_name = mesh_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.factory = u.FbxFactory()
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    opts.skeleton = existing_skel
    opts.import_mesh = True
    opts.import_as_skeletal = True
    opts.import_animations = False
    opts.import_materials = False
    opts.import_textures = False
    opts.create_physics_asset = False
    sk = opts.skeletal_mesh_import_data
    sk.convert_scene = True
    sk.convert_scene_unit = True
    sk.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options = opts
    atools.import_asset_tasks([task])

    mesh = u.load_asset(asset_path)
    if not isinstance(mesh, u.SkeletalMesh):
        raise RuntimeError(f"Failed re-importing {asset_path}")

    slots = list(mesh.materials)
    for s in slots:
        s.material_interface = mat_obj
    mesh.materials = slots

    policy = u.load_asset("/Game/Characters/VillageBaker/DA_BakerLOD")
    if policy and skel_ed:
        mesh.set_editor_property("lod_settings", policy)
        skel_ed.regenerate_lod(mesh, 4, True, False)

    if not lib.save_loaded_asset(mesh, False):
        raise RuntimeError(f"Failed saving {asset_path}")

    rec = {
        "asset": mesh.get_path_name(),
        "skeleton": mesh.skeleton.get_path_name() if mesh.skeleton else "NONE",
        "lods": int(skel_ed.get_lod_count(mesh)),
        "mats": [s.material_interface.get_name() if s.material_interface else "NONE" for s in list(mesh.materials)],
    }
    print(f"[BAKE-OBS] {mesh_name}: {rec}", flush=True)
    return rec


def main():
    body = u.load_asset(BODY_PATH)
    if not body:
        raise RuntimeError("Missing SK_Smith_Body")
    ref_dm, ref_res = geo.copy_mesh_from_skeletal_mesh(
        body, u.DynamicMesh(), u.GeometryScriptCopyMeshFromAssetOptions(), u.GeometryScriptMeshReadLOD(lod_index=0)
    )
    if ref_res != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError("Failed reading SK_Smith_Body reference bones")

    results = {}
    if os.environ.get("ONLY_OBS", "0") != "1":
        results["SK_MasterArtisan_Workwear"] = bake_workwear_json(
            ref_dm,
            "SK_MasterArtisan_Workwear",
            "/Game/Characters/VillageMasterArtisan/SK_MasterArtisan_Workwear",
            FIX_DIR / "master_artisan_workwear_fixed.json.gz",
            "artisan_fmt",
        )
        results["SK_Smith_Outfit"] = bake_workwear_json(
            ref_dm,
            "SK_Smith_Outfit",
            "/Game/Characters/VillageBlacksmithNPC20261118/SK_Smith_Outfit",
            FIX_DIR / "smith_outfit_fixed.json.gz",
            "smith_fmt",
        )
    obs_dest = "/Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants"
    results["SK_Obs_AssistantMale_Body"] = reimport_obs_assistant(
        "SK_Obs_AssistantMale_Body", obs_dest, f"{obs_dest}/Materials/M_Obs_AssistantMale_Outfit"
    )
    results["SK_Obs_AssistantFemale_Body"] = reimport_obs_assistant(
        "SK_Obs_AssistantFemale_Body", obs_dest, f"{obs_dest}/Materials/M_Obs_AssistantFemale_Outfit"
    )

    # Verify MH_DEP == 0 across all 4 updated packages
    dep_opts = u.AssetRegistryDependencyOptions(
        include_soft_package_references=True,
        include_hard_package_references=True,
        include_searchable_names=False,
        include_soft_management_references=False,
    )
    bad_deps = {}
    for k, rec in results.items():
        pkg = rec["asset"].split(".")[0]
        deps = [str(d) for d in (ar.get_dependencies(u.Name(pkg), dep_opts) or [])]
        bad = [d for d in deps if d.startswith("/MetaHumanCharacter") or d.startswith("/MetaHumanCoreTech")]
        if bad:
            bad_deps[k] = bad
    results["mh_dep_errors"] = bad_deps
    (FIX_DIR / "baked_all_clothing_fixes_receipt.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    if bad_deps:
        raise RuntimeError(f"MH_DEP violations: {bad_deps}")
    print("ALL_CAMPS_CLOTHING_BAKE_OK", flush=True)


if __name__ == "__main__":
    main()
