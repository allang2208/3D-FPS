"""Import the 6 Chapel-matched stepped cut-stone plinth FBX meshes into UE 5.8.

Destination: /Game/WorldGeneration/TemperateHills/VillageWallRoots/SM_VillagePlinth*
Materials:
  - Footing -> /Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelFooting
  - Mortar  -> /Game/UnrealNormandy/MaterialInstances/MI_Main_Mortar_00A
Zero new textures, Nanite enabled (FallbackPercentTriangles=1.0), NoCollision (pure visual grounding).
"""
import json
from pathlib import Path
import unreal as u

SRC_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\VillageWallRoots\FBX")
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\VillageWallRoots\Pass20261129")
DEST = "/Game/WorldGeneration/TemperateHills/VillageWallRoots"

MATS = {
    "Footing": "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelFooting",
    "Mortar": "/Game/UnrealNormandy/MaterialInstances/MI_Main_Mortar_00A",
}

NAMES = [
    "SM_VillagePlinthBay",
    "SM_VillagePlinthCorner",
    "SM_VillagePlinthLowWall",
    "SM_VillagePlinthPier",
    "SM_VillagePlinthHighWall",
    "SM_VillagePlinthHighCorner",
]

E = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
E.make_directory(DEST)

loaded_mats = {}
for k, p in MATS.items():
    m = u.load_asset(p)
    if not m:
        raise RuntimeError(f"Missing required resident material {k}: {p}")
    loaded_mats[k] = m

receipt = {"dest": DEST, "imported": []}

for name in NAMES:
    fbx = SRC_DIR / f"{name}.fbx"
    if not fbx.is_file():
        raise RuntimeError(f"Missing FBX: {fbx}")
    task = u.AssetImportTask()
    task.filename = str(fbx)
    task.destination_path = DEST
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sm_opts = opts.static_mesh_import_data
    sm_opts.combine_meshes = True
    sm_opts.auto_generate_collision = False
    sm_opts.generate_lightmap_u_vs = False
    sm_opts.normal_import_method = u.FBXNormalImportMethod.FBXNIM_COMPUTE_NORMALS
    sm_opts.normal_generation_method = u.FBXNormalGenerationMethod.MIKK_T_SPACE
    task.options = opts
    AT.import_asset_tasks([task])

    pkg_path = f"{DEST}/{name}"
    mesh = u.load_asset(pkg_path)
    if not mesh or not isinstance(mesh, u.StaticMesh):
        raise RuntimeError(f"Import failed for {pkg_path}")
    mesh.modify()

    slots = list(mesh.get_editor_property("static_materials"))
    bound = {}
    for idx, slot in enumerate(slots):
        sname = str(slot.material_slot_name)
        target = loaded_mats["Mortar"] if "Mortar" in sname else loaded_mats["Footing"]
        mesh.set_material(idx, target)
        bound[sname] = target.get_path_name()

    nanite = mesh.get_editor_property("nanite_settings")
    nanite.enabled = True
    nanite.fallback_percent_triangles = 1.0
    nanite.fallback_relative_error = 0.0
    mesh.set_editor_property("nanite_settings", nanite)

    if not E.save_loaded_asset(mesh, False):
        raise RuntimeError(f"Save failed: {pkg_path}")

    b = mesh.get_bounding_box()
    receipt["imported"].append({
        "asset": mesh.get_path_name(),
        "bounds_min_cm": [round(b.min.x, 1), round(b.min.y, 1), round(b.min.z, 1)],
        "bounds_max_cm": [round(b.max.x, 1), round(b.max.y, 1), round(b.max.z, 1)],
        "materials": bound,
        "nanite": True,
    })
    u.log(f"PLINTH_IMPORTED {pkg_path} min=({b.min.x:.1f},{b.min.y:.1f},{b.min.z:.1f}) max=({b.max.x:.1f},{b.max.y:.1f},{b.max.z:.1f})")

PROD_DIR.mkdir(parents=True, exist_ok=True)
(PROD_DIR / "plinth-import-receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
u.log(f"PLINTH_IMPORT_COMPLETE count={len(receipt['imported'])}")
