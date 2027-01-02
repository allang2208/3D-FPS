"""Build the potion branch in a queued, disposable host only. Never install into production."""
from pathlib import Path
import sys
import unreal as u

PROJECT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(PROJECT/"Tools/Build"))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=True)
sys.path.insert(0,str(PROJECT/"Tools/AssetHygiene/SourceConsolidation/LodRestore"))
from lod_guard import Batch, checked_levels
batch=Batch(u,__file__,"potion")
ed=batch.editor
assets=batch.lib
tools=u.AssetToolsHelpers.get_asset_tools()


# The three elixir MIs are independent current inputs and must never be duplicated here.
materials={}
for key,path in batch.policy["bindings"].items():
    material=assets.load_asset(path.split(".")[0])
    if not isinstance(material,u.MaterialInterface) or material.get_path_name()!=path:
        raise RuntimeError("Missing or redirected shared material "+key)
    materials[key]=material

u.SystemLibrary.execute_console_command(None,"Interchange.FeatureFlags.Import.FBX 0")
for asset_name,row in batch.rows.items():
    dest_folder=row["package"].rsplit("/",1)[0]
    lod0_path,lod1_path,lod2_path=[str(batch.source/(asset_name+"_LOD"+str(i)+".fbx")) for i in range(3)]
    task = u.AssetImportTask()
    task.filename = lod0_path
    task.destination_path = dest_folder
    task.destination_name = asset_name
    task.replace_existing = False
    task.automated = True
    task.save = False

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sdata = opts.static_mesh_import_data
    sdata.combine_meshes = True
    sdata.auto_generate_collision = False
    sdata.generate_lightmap_u_vs = True
    sdata.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.factory = u.FbxFactory()
    task.options = opts

    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    pkg_path = f"{dest_folder}/{asset_name}"
    if [str(p).split(".")[0] for p in task.imported_object_paths] != [pkg_path]:
        raise RuntimeError("Unexpected import result for "+pkg_path)
    mesh = u.load_asset(pkg_path)
    if not isinstance(mesh, u.StaticMesh):
        raise RuntimeError(f"Failed to import {pkg_path}")

    # Import LOD1 & LOD2
    for lod_idx, lp in ((1, lod1_path), (2, lod2_path)):
        res = ed.import_lod(mesh, lod_idx, lp)
        if res != lod_idx:
            raise RuntimeError(f"LOD{lod_idx} import failed on {pkg_path}")


    current=[str(v.material_slot_name) for v in mesh.static_materials]
    if sorted(current)!=sorted(row["slots"]):
        raise RuntimeError("Material slot set changed "+pkg_path)
    for i,key in enumerate(current):
        mesh.set_material(i,materials[key])
        if mesh.get_material(i)!=materials[key]:
            raise RuntimeError("Material binding "+key)
    lod_count = int(ed.get_lod_count(mesh))
    for i in range(lod_count):
        bs = ed.get_lod_build_settings(mesh, i)
        bs.use_full_precision_u_vs = True
        bs.use_high_precision_tangent_basis = True
        bs.recompute_normals = False
        bs.recompute_tangents = True
        bs.use_mikk_t_space = True
        bs.generate_lightmap_u_vs = False
        bs.remove_degenerates = False
        ed.set_lod_build_settings(mesh, i, bs)


    ns=mesh.get_editor_property("nanite_settings").copy()
    ns.enabled=False
    ed.set_nanite_settings(mesh,ns,True)
    if mesh.get_editor_property("nanite_settings").enabled:
        raise RuntimeError("Unexpected Nanite setting")
    checked_levels(ed,mesh,row,True)
    batch.stage(mesh)
batch.commit()
