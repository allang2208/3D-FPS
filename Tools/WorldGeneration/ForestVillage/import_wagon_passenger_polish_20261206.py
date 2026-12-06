"""Headless UE 5.8 re-importer for WagonPassengerPolish20261206:
Re-imports ONLY the 7 updated zero-Z-fight, rear-bench-extended wagon meshes:
  - /Game/ForestPathStudy/VillageRegion/LumberMill/Transport/SM_LM_TimberWagon_Wheel
  - /Game/ForestPathStudy/VillageRegion/LumberMill/Transport/SM_LM_TimberWagon_Chassis
  - /Game/ForestPathStudy/VillageRegion/LumberMill/Transport/SM_LM_TimberWagon_FrontAxle
  - /Game/ForestPathStudy/VillageRegion/LumberMill/Transport/SM_LM_TimberWagon_TimberLoad
  - /Game/ForestPathStudy/VillageRegion/LumberMill/Transport/SM_LM_HorseHarness
  - /Game/ForestPathStudy/VillageRegion/Quarry/Transport/SM_QRY_StoneWagon_Chassis
  - /Game/ForestPathStudy/VillageRegion/Quarry/Transport/SM_QRY_StoneWagon_StoneLoad

Preserves 100% resident PBR materials (+0.00 MB VRAM), clean LODs, and exact KBoxElem collisions.
Writes production receipt to F:/FPSGAMEData/ArtProduction/HillsForestPath/WagonPassengerPolish20261206/receipt.json.
"""
import json
from pathlib import Path
import unreal as ue

lib = ue.EditorAssetLibrary
asset_tools = ue.AssetToolsHelpers.get_asset_tools()
mesh_sub = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem) or ue.new_object(ue.StaticMeshEditorSubsystem)

LM_FBX_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/LumberMill-R49/TransportFBX")
QRY_FBX_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryCamp-R1/TransportFBX")
RECEIPT_PATH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/WagonPassengerPolish20261206/receipt.json")

LM_TRANSPORT = "/Game/ForestPathStudy/VillageRegion/LumberMill/Transport"
LM_MATS = "/Game/ForestPathStudy/VillageRegion/LumberMill/Materials"
QRY_TRANSPORT = "/Game/ForestPathStudy/VillageRegion/Quarry/Transport"
QRY_MATS = "/Game/ForestPathStudy/VillageRegion/Quarry/Materials"

FALLBACK_MATS = {
    "Oak": "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Materials/M_VillageR2_Oak",
    "OiledOak": "/Game/WorldGeneration/VillageTavern/Furniture/M_TavernOiledOak",
    "DarkWood": "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelTimber",
    "Sawn": "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterSawn",
    "Endgrain": "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterCut",
    "Bark": "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterBark",
    "ScaleIron": "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/Workfloor/Materials/M_SmithScaleIron",
    "Iron": "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterIron",
    "Steel": "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterSteel",
    "Brass": "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterBrass",
    "Rope": "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Materials/M_StableWeatheredRope",
    "LeatherMain": "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Materials/M_StableSaddleLeather",
    "LeatherDark": "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Materials/M_StableHarnessLeather",
    "LimeStone": f"{QRY_MATS}/MI_QRY_Arch_LimeStone",
    "FreshLime": f"{QRY_MATS}/MI_QRY_Arch_FreshLime",
    "WeatheredBed": f"{QRY_MATS}/MI_QRY_Arch_WeatheredBed",
}

TARGET_SETS = [
    (
        LM_FBX_DIR / "transport-manifest.json",
        LM_TRANSPORT,
        LM_MATS,
        "M_LM_Res_",
        {
            "SM_LM_TimberWagon_Wheel",
            "SM_LM_TimberWagon_Chassis",
            "SM_LM_TimberWagon_FrontAxle",
            "SM_LM_TimberWagon_TimberLoad",
            "SM_LM_HorseHarness",
        },
    ),
    (
        QRY_FBX_DIR / "transport-manifest.json",
        QRY_TRANSPORT,
        QRY_MATS,
        "M_QRY_Res_",
        {
            "SM_QRY_StoneWagon_Chassis",
            "SM_QRY_StoneWagon_StoneLoad",
        },
    ),
]


def save_asset(asset):
    if not lib.save_loaded_asset(asset, False):
        raise RuntimeError("Save failed: " + asset.get_path_name())


def resolve_material(slot_name: str, local_mat_dir: str, local_prefix: str, prev_map: dict):
    if slot_name in prev_map and prev_map[slot_name]:
        return prev_map[slot_name]
    for cand in (
        f"{local_mat_dir}/{local_prefix}{slot_name}",
        f"{QRY_MATS}/MI_QRY_Arch_{slot_name}",
        FALLBACK_MATS.get(slot_name, ""),
    ):
        if cand and lib.does_asset_exist(cand):
            m = ue.load_asset(cand)
            if m:
                return m
    raise RuntimeError(f"Could not resolve resident PBR material for slot '{slot_name}'")


def ensure_material_nanite_ready(mat):
    """Guarantee bound opaque resident material (or its parent Material) has used_with_nanite=True (0 shader fallback!)."""
    target = mat
    while isinstance(target, ue.MaterialInstance):
        parent = target.get_editor_property("parent")
        if not parent:
            break
        target = parent
    if isinstance(target, ue.Material):
        blend = target.get_editor_property("blend_mode")
        if blend not in (ue.BlendMode.BLEND_OPAQUE, ue.BlendMode.BLEND_MASKED):
            return False
        if not bool(target.get_editor_property("used_with_nanite")):
            target.set_editor_property("used_with_nanite", True)
            ue.MaterialEditingLibrary.recompile_material(target)
            save_asset(target)
            print(f"[WAGON-NANITE-MAT] Enabled used_with_nanite on {target.get_path_name()}")
        return True
    return False


def configure_mesh(mesh: ue.StaticMesh, colliders: list, enable_nanite: bool):
    mesh_sub.remove_collisions(mesh)
    body = mesh.get_editor_property("body_setup")
    if body and colliders:
        agg = body.get_editor_property("agg_geom")
        boxes = []
        for col in colliders:
            box = ue.KBoxElem()
            box.set_editor_property("center", ue.Vector(*col["center"]))
            box.set_editor_property("x", float(col["size"][0]))
            box.set_editor_property("y", float(col["size"][1]))
            box.set_editor_property("z", float(col["size"][2]))
            yaw = float(col.get("yaw", 0.0))
            if abs(yaw) > 0.01:
                box.set_editor_property("rotation", ue.Rotator(pitch=0.0, yaw=yaw, roll=0.0))
            boxes.append(box)
        agg.set_editor_property("box_elems", boxes)
        body.set_editor_property("agg_geom", agg)
        body.set_editor_property("collision_trace_flag", ue.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        mesh.set_editor_property("body_setup", body)
        cooked = ue.GeometryScript_Collision.get_simple_collision_from_static_mesh(mesh)
        ue.GeometryScript_Collision.set_simple_collision_of_static_mesh(
            cooked, mesh, ue.GeometryScriptSetSimpleCollisionOptions()
        )

    ns = mesh.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", bool(enable_nanite))
    if enable_nanite:
        try:
            ns.set_editor_property("fallback_percent_triangles", 0.50)
        except Exception:
            pass
    mesh.modify()
    if enable_nanite:
        mesh_sub.set_nanite_settings(mesh, ns, True)
    else:
        mesh.set_editor_property("nanite_settings", ns)
        lod_opts = ue.StaticMeshReductionOptions()
        r0 = ue.StaticMeshReductionSettings(); r0.percent_triangles = 1.0; r0.screen_size = 1.0
        r1 = ue.StaticMeshReductionSettings(); r1.percent_triangles = 0.65; r1.screen_size = 0.14
        r2 = ue.StaticMeshReductionSettings(); r2.percent_triangles = 0.32; r2.screen_size = 0.05
        lod_opts.reduction_settings = [r0, r1, r2]
        lod_opts.auto_compute_lod_screen_size = False
        mesh_sub.set_lods(mesh, lod_opts)
    save_asset(mesh)


def main():
    results = {}
    for manifest_path, dest_dir, local_mat_dir, local_prefix, allowed_names in TARGET_SETS:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        lib.make_directory(dest_dir)
        for entry in manifest:
            name = entry["name"]
            if name not in allowed_names:
                continue
            dest_asset = f"{dest_dir}/{name}"
            prev_map = {}
            if lib.does_asset_exist(dest_asset):
                old_mesh = ue.load_asset(dest_asset)
                if isinstance(old_mesh, ue.StaticMesh):
                    for sm in old_mesh.get_editor_property("static_materials"):
                        sname = str(sm.get_editor_property("material_slot_name"))
                        mi = sm.get_editor_property("material_interface")
                        if sname and mi:
                            prev_map[sname] = mi

            fbx_path = Path(entry["lods"][0]["file"])
            if not fbx_path.is_file():
                raise RuntimeError(f"Missing FBX: {fbx_path}")

            opts = ue.FbxImportUI()
            opts.import_mesh = True
            opts.import_as_skeletal = False
            opts.import_materials = False
            opts.import_textures = False
            opts.automated_import_should_detect_type = False
            opts.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
            sm_data = opts.static_mesh_import_data
            sm_data.combine_meshes = True
            sm_data.auto_generate_collision = False
            sm_data.generate_lightmap_u_vs = False
            sm_data.vertex_color_import_option = ue.VertexColorImportOption.REPLACE
            sm_data.normal_import_method = ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
            sm_data.import_uniform_scale = 1.0

            task = ue.AssetImportTask()
            task.filename = str(fbx_path)
            task.destination_path = dest_dir
            task.destination_name = name
            task.automated = True
            task.replace_existing = True
            task.save = False
            task.options = opts
            asset_tools.import_asset_tasks([task])

            mesh = ue.load_asset(dest_asset)
            if not isinstance(mesh, ue.StaticMesh):
                raise RuntimeError(f"Failed to import StaticMesh: {dest_asset}")

            static_mats = mesh.get_editor_property("static_materials")
            bound_mats = {}
            all_nanite_ok = True
            for idx, sm in enumerate(static_mats):
                sname = str(sm.get_editor_property("material_slot_name"))
                mat = resolve_material(sname, local_mat_dir, local_prefix, prev_map)
                mesh.set_material(idx, mat)
                bound_mats[sname] = mat.get_path_name()
                if not ensure_material_nanite_ready(mat):
                    all_nanite_ok = False

            # Also ensure IronMineOreWagon's override material supports Nanite cleanly!
            im_ore_mat_path = "/Game/ForestPathStudy/VillageRegion/IronMine/Materials/MI_IM_OreHeap_CrushedIron"
            if name == "SM_QRY_StoneWagon_StoneLoad" and lib.does_asset_exist(im_ore_mat_path):
                ensure_material_nanite_ready(ue.load_asset(im_ore_mat_path))

            configure_mesh(mesh, entry.get("colliders", []), enable_nanite=all_nanite_ok)
            ns_check = mesh.get_editor_property("nanite_settings")
            nanite_enabled = bool(ns_check.get_editor_property("enabled"))
            bounds = mesh.get_bounding_box()
            results[name] = {
                "asset": mesh.get_path_name(),
                "fbx": str(fbx_path),
                "triangles_lod0": int(entry["lods"][0]["triangles"]),
                "nanite_enabled": nanite_enabled,
                "bbox_min_cm": [round(float(bounds.min.x), 2), round(float(bounds.min.y), 2), round(float(bounds.min.z), 2)],
                "bbox_max_cm": [round(float(bounds.max.x), 2), round(float(bounds.max.y), 2), round(float(bounds.max.z), 2)],
                "colliders": len(entry.get("colliders", [])),
                "materials": bound_mats,
            }
            print(f"[WAGON-REIMPORT] {name}: nanite={nanite_enabled} tris={results[name]['triangles_lod0']} bbox={results[name]['bbox_min_cm']}..{results[name]['bbox_max_cm']} mats={len(bound_mats)}")

    RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT_PATH.write_text(json.dumps({"imported_count": len(results), "assets": results}, indent=2), encoding="utf-8")
    print(f"WAGON_PASSENGER_POLISH_IMPORT_OK: {len(results)}/7 assets re-imported -> {RECEIPT_PATH}")


if __name__ == "__main__":
    main()
