"""PKM & M249 Upgraded Muzzles (2026-12-21) | Headless UE 5.8 FBX Import (10 StaticMeshes x 3 LODs, Zero Extra Textures).
Imports all 4 brake meshes into /Game/Weapons/MuzzleBrakes_20261220/Meshes and
all 6 suppressor meshes into /Game/Weapons/Suppressors_20261220/Meshes, binding the existing
4K PBR materials and setting exact Muzzle + AimGuide StaticMeshSockets.
"""
from pathlib import Path
import json
import unreal as u

SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMGMuzzles_20261221")
REPORT = Path(r"D:\FPS3D\FPSGAME\Work\M249Upgrade_20261221\Audit\lmg_muzzles_ue_import_report.json")

A = u.AssetToolsHelpers.get_asset_tools()
E = u.EditorAssetLibrary
SM = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

u.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')
u.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.Texture 0')


def import_mesh(fn: Path, dst_path: str, dst_name: str):
    opt = u.FbxImportUI()
    opt.automated_import_should_detect_type = False
    opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opt.import_mesh = True
    opt.import_as_skeletal = False
    opt.import_materials = False
    opt.import_textures = False
    opt.import_animations = False
    opt.override_full_name = True
    d = opt.static_mesh_import_data
    d.combine_meshes = True
    d.auto_generate_collision = False
    d.remove_degenerates = False
    d.generate_lightmap_u_vs = False
    d.build_nanite = False
    d.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    task = u.AssetImportTask()
    task.filename = str(fn)
    task.destination_name = dst_name
    task.destination_path = dst_path
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opt
    task.factory = u.FbxFactory()
    A.import_asset_tasks([task])
    if not task.imported_object_paths:
        raise RuntimeError(f"FBX import failed: {fn}")
    mesh = u.load_asset(dst_path + "/" + dst_name)
    if not mesh:
        raise RuntimeError(f"Load failed after import: {dst_path}/{dst_name}")
    return mesh


def main():
    manifest = json.loads((SRC / "LMGMuzzles_manifest.json").read_text(encoding="utf-8"))
    results = {}

    for asset_key, row in manifest["variants"].items():
        mat_path = row["ue_material"]
        mat = u.load_asset(mat_path)
        if not mat:
            raise RuntimeError(f"Missing existing 4K PBR material: {mat_path}")

        dst_dir = row["ue_base"] + "/Meshes"
        asset_name = "SM_" + asset_key
        fbx_paths = [SRC / f["file"] for f in row["files"]]
        for fp in fbx_paths:
            if not fp.exists():
                raise RuntimeError(f"Missing FBX: {fp}")

        mesh = import_mesh(fbx_paths[0], dst_dir, asset_name)
        for j, fp in enumerate(fbx_paths[1:], 1):
            if SM.import_lod(mesh, j, str(fp)) != j:
                raise RuntimeError(f"LOD {j} import failed for {asset_name}: {fp}")
        if not SM.set_lod_screen_sizes(mesh, [1.0, 0.065, 0.020]):
            raise RuntimeError(f"set_lod_screen_sizes failed: {asset_name}")

        for idx in range(len(mesh.static_materials)):
            mesh.set_material(idx, mat)

        for tag, loc in row["sockets_ue_cm"].items():
            sock = mesh.find_socket(tag)
            if not sock:
                sock = u.StaticMeshSocket(outer=mesh)
                sock.set_editor_property("socket_name", tag)
                mesh.add_socket(sock)
            sock.set_editor_property("relative_location", u.Vector(*loc))

        mesh.modify()
        if not E.save_loaded_asset(mesh, False):
            raise RuntimeError(f"Save failed: {dst_dir}/{asset_name}")

        # Verify immediately after save
        bb = mesh.get_bounding_box()
        num_lods = SM.get_lod_count(mesh)
        sm_mats = [mesh.get_material(i).get_path_name() if mesh.get_material(i) else "NONE" for i in range(len(mesh.static_materials))]
        socks = {}
        for sn in ("Muzzle", "AimGuide"):
            s = mesh.find_socket(sn)
            if not s:
                raise RuntimeError(f"Socket missing after save: {asset_name}.{sn}")
            v = s.get_editor_property("relative_location")
            socks[sn] = [round(v.x, 4), round(v.y, 4), round(v.z, 4)]

        if num_lods != 3:
            raise RuntimeError(f"Expected 3 LODs on {asset_name}, got {num_lods}")

        results[dst_dir + "/" + asset_name] = {
            "lods": num_lods,
            "verts_lod0": SM.get_number_verts(mesh, 0),
            "verts_lod1": SM.get_number_verts(mesh, 1),
            "verts_lod2": SM.get_number_verts(mesh, 2),
            "tris_manifest": [f["tris"] for f in row["files"]],
            "materials": sm_mats,
            "sockets": socks,
            "bounds_size_cm": [round(bb.max.x - bb.min.x, 4), round(bb.max.y - bb.min.y, 4), round(bb.max.z - bb.min.z, 4)],
        }
        u.log(f"LMG_MUZZLE_SAVED {dst_dir}/{asset_name} lods={num_lods} verts={[results[dst_dir+'/'+asset_name]['verts_lod0'], results[dst_dir+'/'+asset_name]['verts_lod1'], results[dst_dir+'/'+asset_name]['verts_lod2']]}")

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps({"count": len(results), "assets": results}, indent=2), encoding="utf-8")
    u.log(f"LMG_MUZZLES_UE_IMPORT_OK count={len(results)}")


if __name__ == "__main__":
    main()
