"""Headless UE 5.8 import for Red Ridge / Fire Lance R23:
1. Updates SM_AKM_RedRidge_Exterior & SM_AKM_RedRidge_OpticClear with exact R19 materials,
   build settings, and all 5 visual sockets preserved.
2. Imports 5 dedicated Red-Ridge plate-free AKM stock meshes into
   /Game/Weapons/AKMIronSturgeon/R23/Stocks/, cloning exact material assignments and
   build settings from each original AKM stock asset so Factory AKM & Black Falcon remain untouched.
"""
import json
import os
from pathlib import Path

import unreal as ue


RUN = Path(os.environ["RED_RIDGE_R23_BATCH"])
ART = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMIronSturgeon\R23_RailSeamPolish")
TOOLS = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem) or ue.get_default_object(ue.StaticMeshEditorSubsystem)
AT = ue.AssetToolsHelpers.get_asset_tools()


def xyz(v):
    return [round(float(v.x), 5), round(float(v.y), 5), round(float(v.z), 5)]


def import_fbx_mesh(fbx_path, dest_folder, asset_name, uniform_scale=1.0,
                    force_front_x=False, import_normals_tangents=True):
    options = ue.FbxImportUI()
    options.automated_import_should_detect_type = False
    options.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
    options.import_as_skeletal = False
    options.import_materials = False
    options.import_textures = False
    options.import_animations = False
    options.import_mesh = True
    options.override_full_name = True
    fbx = options.static_mesh_import_data
    fbx.combine_meshes = True
    fbx.convert_scene = True
    fbx.convert_scene_unit = True
    fbx.remove_degenerates = True
    fbx.generate_lightmap_u_vs = False
    fbx.auto_generate_collision = False
    fbx.force_front_x_axis = force_front_x
    fbx.normal_import_method = (
        ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        if import_normals_tangents
        else ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    )
    fbx.import_uniform_scale = float(uniform_scale)

    task = ue.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = dest_folder
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.factory = ue.FbxFactory()
    task.options = options
    AT.import_asset_tasks([task])

    pkg = f"{dest_folder}/{asset_name}"
    mesh = ue.load_asset(pkg)
    if not mesh:
        raise RuntimeError(f"Failed to import static mesh: {pkg} from {fbx_path}")
    return mesh


def save_asset(asset):
    path = asset.get_path_name().split(".")[0]
    if not ue.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False):
        raise RuntimeError(f"Failed to save asset: {path}")


def apply_four_lods_non_nanite(mesh, lod_spec, build_scale=None, recompute_normals=False, recompute_tangents=False):
    """Apply Category F Non-Nanite 4-LOD chain while keeping LOD0 precision settings intact."""
    red_opts = ue.StaticMeshReductionOptions()
    red_opts.auto_compute_lod_screen_size = False
    red_opts.reduction_settings = [
        ue.StaticMeshReductionSettings(percent_triangles=float(r), screen_size=float(s))
        for r, s in lod_spec
    ]
    TOOLS.set_lods(mesh, red_opts)

    num_lods = int(mesh.get_num_lods())
    for lod_idx in range(num_lods):
        bs = TOOLS.get_lod_build_settings(mesh, lod_idx)
        if build_scale is not None:
            bs.set_editor_property("build_scale3d", build_scale)
        bs.set_editor_property("remove_degenerates", True)
        if lod_idx == 0:
            bs.set_editor_property("use_full_precision_u_vs", True)
            bs.set_editor_property("use_high_precision_tangent_basis", True)
            bs.set_editor_property("recompute_normals", bool(recompute_normals))
            bs.set_editor_property("recompute_tangents", bool(recompute_tangents))
        TOOLS.set_lod_build_settings(mesh, lod_idx, bs)

    nanite = mesh.get_editor_property("nanite_settings")
    if nanite is not None:
        nanite.set_editor_property("enabled", False)
        mesh.set_editor_property("nanite_settings", nanite)
    TOOLS.remove_collisions(mesh)
    mesh.set_editor_property("allow_cpu_access", False)


def import_r23_exterior_poses():
    surface = json.loads((ART / "R23_SurfaceReady.json").read_text(encoding="utf8"))
    materials_map = {
        "RR_HexReliefFinish": "/Game/Weapons/AKMIronSturgeon/R6/ReferenceR14/M_RR_HexReliefFinish_R14.M_RR_HexReliefFinish_R14",
        "RR_ReferenceLayers": "/Game/Weapons/AKMIronSturgeon/R6/ReferenceR16/M_RR_ReferenceLayers_R16.M_RR_ReferenceLayers_R16",
    }
    sockets = {
        k: {"translation_cm": v, "rotation_pitch_yaw_roll": [0.0, 0.0, 0.0], "scale": [1.0, 1.0, 1.0]}
        for k, v in surface["sockets_mesh_local_cm"].items()
    }
    poses = {
        "exterior": "/Game/Weapons/AKMIronSturgeon/R6/SM_AKM_RedRidge_Exterior",
        "optic_clear": "/Game/Weapons/AKMIronSturgeon/R19/SM_AKM_RedRidge_OpticClear",
    }

    receipt = {}
    for pose, pkg in poses.items():
        root = json.loads((RUN / pose / "root_transform.json").read_text(encoding="utf8"))
        dest, name = pkg.rsplit("/", 1)
        fbx_file = RUN / pose / root["root_local_fbx"]
        mesh = import_fbx_mesh(fbx_file, dest, name, uniform_scale=root["ue_fbx_uniform_scale"])

        slots = list(mesh.get_editor_property("static_materials"))
        for slot in slots:
            key = str(slot.material_slot_name)
            mat_path = materials_map.get(key)
            if not mat_path:
                raise RuntimeError(f"Unexpected material slot '{key}' on {pkg}")
            mat = ue.load_asset(mat_path)
            if not mat:
                raise RuntimeError(f"Missing material asset {mat_path}")
            slot.material_interface = mat
        mesh.set_editor_property("static_materials", slots)

        apply_four_lods_non_nanite(
            mesh,
            lod_spec=((1.0, 1.0), (0.45, 0.35), (0.18, 0.14), (0.08, 0.05)),
            build_scale=ue.Vector(1, 1, 1),
            recompute_normals=False,
            recompute_tangents=False,
        )

        # Preserve exact 5 sockets
        for s_name, s_vals in sockets.items():
            sock = mesh.find_socket(s_name)
            if not sock:
                sock = ue.StaticMeshSocket(outer=mesh)
                sock.set_editor_property("socket_name", s_name)
                mesh.add_socket(sock)
            p, y, r = s_vals["rotation_pitch_yaw_roll"]
            sock.set_editor_property("relative_location", ue.Vector(*s_vals["translation_cm"]))
            sock.set_editor_property("relative_rotation", ue.Rotator(pitch=p, yaw=y, roll=r))
            sock.set_editor_property("relative_scale", ue.Vector(*s_vals["scale"]))

        save_asset(mesh)
        box = mesh.get_bounding_box()
        receipt[pose] = {
            "package": mesh.get_path_name(),
            "triangles_lod0": int(mesh.get_num_triangles(0)),
            "uv_channels": int(TOOLS.get_num_uv_channels(mesh, 0)),
            "materials": {str(s.material_slot_name): s.material_interface.get_path_name() for s in mesh.get_editor_property("static_materials")},
            "bounds_cm": [xyz(box.min), xyz(box.max)],
            "sockets": sorted(sockets.keys()),
        }
        ue.log(f"R23_POSE_IMPORTED {pose}: tris={receipt[pose]['triangles_lod0']} uvs={receipt[pose]['uv_channels']}")
    return receipt


def import_r23_platefree_stocks():
    stock_defs = [
        ("skeleton",            "SM_AKM_RR_SkeletonStock.fbx",            "/Game/Weapons/ReferenceStock5080/AKM/SM_SkeletonStock"),
        ("core_stock",          "SM_AKM_RR_CoreStock.fbx",                "/Game/Weapons/CoreStock20260914/Meshy0914005605/AKM/SM_CoreStock"),
        ("qr_performance",      "SM_AKM_RR_PerformanceStock.fbx",         "/Game/Weapons/QRPerformanceStock/Meshy20260913/AKM/SM_PerformanceStock"),
        ("tactical_telescopic", "SM_AKM_RR_TacticalTelescopicStock.fbx",  "/Game/Weapons/TacticalTelescopicStock20260914/AKM/SM_TacticalTelescopicStock"),
        ("legendary_tactical",  "SM_AKM_RR_LegendaryTacticalStock.fbx",   "/Game/Weapons/LegendaryStock20261006/Fitted/SM_TacticalStock_AKM"),
    ]
    dest_folder = "/Game/Weapons/AKMIronSturgeon/R23/Stocks"
    receipt = {}

    for key, fbx_name, orig_pkg in stock_defs:
        orig = ue.load_asset(orig_pkg)
        if not orig:
            raise RuntimeError(f"Original stock asset missing: {orig_pkg}")
        orig_box = orig.get_bounding_box()
        orig_settings = TOOLS.get_lod_build_settings(orig, 0)
        orig_slots = list(orig.get_editor_property("static_materials"))
        orig_mat_by_name = {str(s.material_slot_name): s.material_interface for s in orig_slots}
        orig_mat_list = [s.material_interface for s in orig_slots]

        asset_name = Path(fbx_name).stem
        fbx_path = ART / "Stocks" / fbx_name
        # Import at uniform scale 1.0 first, then verify bounds against orig_box to detect if orig used 100x scale!
        mesh = import_fbx_mesh(fbx_path, dest_folder, asset_name, uniform_scale=1.0)
        new_box = mesh.get_bounding_box()

        orig_span = (orig_box.max - orig_box.min).length()
        new_span = (new_box.max - new_box.min).length()
        ratio = orig_span / max(new_span, 1e-5)
        ue.log(f"R23_STOCK_SCALE_CHECK {key}: orig_span={orig_span:.3f} new_span={new_span:.3f} ratio={ratio:.3f} orig_build_scale={xyz(orig_settings.get_editor_property('build_scale3d'))}")

        # If orig was imported with a scale multiplier (e.g. 100x or 0.01x), match it cleanly!
        if abs(ratio - 1.0) > 0.15:
            # Check if build_scale3d on orig explains ratio
            bs = orig_settings.get_editor_property("build_scale3d")
            if abs(bs.x - 1.0) > 0.05:
                settings = TOOLS.get_lod_build_settings(mesh, 0)
                settings.set_editor_property("build_scale3d", bs)
                TOOLS.set_lod_build_settings(mesh, 0, settings)
            else:
                # Re-import with snapped uniform scale (e.g., 100.0 or 0.01)
                snap = 100.0 if ratio > 20.0 else (0.01 if ratio < 0.05 else ratio)
                mesh = import_fbx_mesh(fbx_path, dest_folder, asset_name, uniform_scale=snap)

        # Clone exact materials by slot name (falling back to index if slot name slightly normalized)
        new_slots = list(mesh.get_editor_property("static_materials"))
        for idx, slot in enumerate(new_slots):
            sname = str(slot.material_slot_name)
            mat = orig_mat_by_name.get(sname)
            if not mat:
                # Try case-insensitive match
                for k_m, v_m in orig_mat_by_name.items():
                    if k_m.lower() == sname.lower():
                        mat = v_m
                        break
            if not mat and idx < len(orig_mat_list):
                mat = orig_mat_list[idx]
            if not mat:
                raise RuntimeError(f"Could not map material slot '{sname}' on {asset_name} from {orig_pkg}")
            slot.material_interface = mat
        mesh.set_editor_property("static_materials", new_slots)

        # Apply Category F 4-LOD chain + clone build settings (precision UVs, tangents, normals)
        stock_lod_specs = {
            "skeleton": ((1.0, 1.0), (0.45, 0.35), (0.20, 0.14), (0.09, 0.05)),
            "qr_performance": ((1.0, 1.0), (0.25, 0.35), (0.08, 0.14), (0.025, 0.05)),
        }
        cur_bs = TOOLS.get_lod_build_settings(mesh, 0).get_editor_property("build_scale3d")
        apply_four_lods_non_nanite(
            mesh,
            lod_spec=stock_lod_specs.get(key, ((1.0, 1.0), (0.40, 0.35), (0.16, 0.14), (0.06, 0.05))),
            build_scale=cur_bs,
            recompute_normals=bool(orig_settings.get_editor_property("recompute_normals")),
            recompute_tangents=bool(orig_settings.get_editor_property("recompute_tangents")),
        )

        # Copy any sockets present on original stock mesh
        comp_orig = ue.StaticMeshComponent()
        comp_orig.set_static_mesh(orig)
        for s_name in comp_orig.get_all_socket_names():
            osock = orig.find_socket(s_name)
            if not osock:
                continue
            nsock = mesh.find_socket(s_name)
            if not nsock:
                nsock = ue.StaticMeshSocket(outer=mesh)
                nsock.set_editor_property("socket_name", s_name)
                mesh.add_socket(nsock)
            nsock.set_editor_property("relative_location", osock.get_editor_property("relative_location"))
            nsock.set_editor_property("relative_rotation", osock.get_editor_property("relative_rotation"))
            nsock.set_editor_property("relative_scale", osock.get_editor_property("relative_scale"))

        save_asset(mesh)
        final_box = mesh.get_bounding_box()
        receipt[key] = {
            "package": mesh.get_path_name(),
            "source_reference": orig_pkg,
            "triangles_lod0": int(mesh.get_num_triangles(0)),
            "orig_bounds_cm": [xyz(orig_box.min), xyz(orig_box.max)],
            "new_bounds_cm": [xyz(final_box.min), xyz(final_box.max)],
            "materials": {str(s.material_slot_name): s.material_interface.get_path_name() for s in mesh.get_editor_property("static_materials")},
        }
        ue.log(f"R23_STOCK_IMPORTED {key}: tris={receipt[key]['triangles_lod0']} orig={receipt[key]['orig_bounds_cm']} new={receipt[key]['new_bounds_cm']}")
    return receipt


def main():
    ue.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    poses_receipt = import_r23_exterior_poses()
    stocks_receipt = import_r23_platefree_stocks()
    out = {"revision": "R23_RailSeamPolish", "poses": poses_receipt, "platefree_stocks": stocks_receipt}
    (RUN / "R23_UE_ImportReceipt.json").write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    ue.log("R23_UE_IMPORT_ALL_OK")


main()
