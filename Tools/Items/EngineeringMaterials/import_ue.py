"""Restore the approved Engineering Materials V2 group in a queued UE Python commandlet."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys

import unreal as u

project = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(project / "Tools/Build"))
sys.path.insert(0, str(project / "Tools/AssetHygiene/SourceConsolidation/PackBookCloseout"))
from packbook_guard import protect_group
from ue_python_queue import require_ue_ticket

require_ue_ticket(__file__, writes=True)
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve() != project:
    raise RuntimeError("Wrong project for Engineering Materials")

key = "EngineeringMaterials"
version = "20261212-V2"
art = Path(os.environ.get("FPS_ENGINEERING_ART_ROOT", "F:/FPSGAMEData/ArtProduction")).resolve()
src = art / "SourceAssets/Items" / key / version
ticket = os.environ["FPSGAME_QUEUE_BATCH"]
run = os.environ.get("FPS_ENGINEERING_IMPORT_RUN", ticket)
if not re.fullmatch(r"[a-f0-9]{32}", run) and run != ticket:
    raise RuntimeError("Invalid Engineering Materials receipt id")
batch = art / key / version / "Imports"
mount = "/Game/Items/" + key
content = (project / "Content").resolve()
dest = content / "Items" / key
tag = "EngineeringMaterialsSource"
owner = key + "/" + version

# The canonical V2 files, including all three FBX levels. Regeneration can
# change FBX metadata. Do not promote a different edition with this recipe.
approved = {
    "authoring.json": "9edfcd43fc082eaa10f8ca072b4ba1d325a0f01aa683099c8f23d45a80a3af4e",
    "FBX/SM_EngineeringMaterials_LOD0.fbx": "f9c8e0b1d617ad949e030b12d15f64229ddd27b4f404a8fb0c55b4a754efc22e",
    "FBX/SM_EngineeringMaterials_LOD1.fbx": "779f62477d7050f179f0a46ad4049189952245280ce790c59faa11792ad8c59b",
    "FBX/SM_EngineeringMaterials_LOD2.fbx": "dda7dd678023ced55e0d851d8d6d5119e03b275074c8114f693d63c45f0de373",
    "Textures/T_EngineeringMaterials_BC.png": "80adc4f857dad658f03432d5652e8c3012aacfdb20f93caacd29e575b9a6f38c",
    "Textures/T_EngineeringMaterials_N.png": "40069cb8936e1a4c0fc0c65378d136dc16d02e606f96709e36e0ef87cc8713be",
    "Textures/T_EngineeringMaterials_ORM.png": "ae9498735a4f1b5010db338b0c1f4a650e5e7c97de35e505c6d554a747a8b670",
}
triangles = [11052, 4744, 1900]
tex_names = {ch: "T_" + key + "_" + ch for ch in ("BC", "ORM", "N")}
mat_name = "M_" + key
mesh_name = "SM_" + key
targets = {name: u.Texture2D for name in tex_names.values()}
targets.update({mat_name: u.Material, mesh_name: u.StaticMesh})
E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
u.load_module("StaticMeshEditor")
S = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
pending = {}


def path(name):
    return mount + "/" + name


def inputs():
    for rel, digest in approved.items():
        filename = src / rel
        if filename.resolve(strict=True) != filename or hashlib.sha256(filename.read_bytes()).hexdigest() != digest:
            raise RuntimeError(f"Missing, redirected or unapproved V2 source: {filename}")
    manifest = json.loads((src / "authoring.json").read_bytes())
    if manifest["source_design"] != version or manifest["lods"] != [
        {"fbx": f"FBX/{mesh_name}_LOD{i}.fbx", "triangles": n} for i, n in enumerate(triangles)
    ]:
        raise RuntimeError("Invalid V2 mesh manifest")
    return manifest


def disk_state():
    # Content itself is a project junction. No additional redirects under it.
    if dest.resolve() != dest:
        raise RuntimeError("Unexpected content redirection")
    result = {}
    for name in targets:
        f = dest / (name + ".uasset")
        if not os.path.lexists(f):
            result[name] = None
            continue
        info = f.stat()
        if f.resolve() != f or info.st_nlink != 1 or info.st_file_attributes & stat.FILE_ATTRIBUTE_READONLY:
            raise RuntimeError("Protected package: " + str(f))
        result[name] = hashlib.sha256(f.read_bytes()).hexdigest()
    return result


def dirty_targets():
    dirty = {p.get_name() for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
    return dirty.intersection(path(name) for name in targets)


def preflight_packages():
    state = disk_state()
    if dirty_targets():
        raise RuntimeError("Unsaved changes to Engineering Materials")
    for name, cls in targets.items():
        target = path(name)
        exists = E.does_asset_exist(target)
        if exists != (state[name] is not None):
            raise RuntimeError("Asset registry disagrees with disk: " + target)
        if exists:
            obj = E.load_asset(target)
            if (not isinstance(obj, cls) or obj.get_path_name() != target + "." + name
                    or E.get_metadata_tag(obj, tag) != owner):
                raise RuntimeError("Unexpected class, redirect or owner: " + target)
    if dirty_targets() or state != disk_state():
        raise RuntimeError("Packages changed during preflight")
    return state


def stage(name, obj):
    if name in pending or not isinstance(obj, targets[name]) or obj.get_path_name() != path(name) + "." + name:
        raise RuntimeError("Invalid or duplicate target: " + name)
    E.set_metadata_tag(obj, tag, owner)
    pending[name] = obj


def ingest(name,filename,options=None):
    task=u.AssetImportTask()
    task.filename=str(filename)
    task.destination_path=mount
    task.destination_name=name
    task.automated=True
    task.replace_existing=E.does_asset_exist(path(name))
    task.save=False
    if options:
        task.options=options
    A.import_asset_tasks([task])
    if [str(p).split(".")[0] for p in task.imported_object_paths] != [path(name)]:
        raise RuntimeError(f"Expected exactly {path(name)} from {filename}")
    asset=E.load_asset(path(name))
    if not isinstance(asset, targets[name]):
        raise RuntimeError(f'Import failed {filename}')
    return asset

def textures():
    out={}
    for ch,name in tex_names.items():
        tex=ingest(name,src/'Textures'/(name+'.png'))
        compression={'BC':'TC_DEFAULT','ORM':'TC_MASKS','N':'TC_NORMALMAP'}[ch]
        tex.set_editor_property('compression_settings',getattr(u.TextureCompressionSettings,compression))
        tex.set_editor_property('srgb',ch=='BC')
        tex.set_editor_property('flip_green_channel',ch=='N')
        tex.set_editor_property('never_stream',False)
        tex.set_editor_property('max_texture_size',2048)
        tex.set_editor_property('compression_no_alpha',True)
        stage(name, tex)
        out[ch]=tex
    return out

def uniform_pbr(tex):
    if E.does_asset_exist(path(mat_name)):
        mat=E.load_asset(path(mat_name))
        for node in list(L.get_material_expressions(mat)):
            L.delete_material_expression(mat,node)
    else:
        mat=A.create_asset(mat_name,mount,u.Material,u.MaterialFactoryNew())
    mat.set_editor_property('blend_mode',u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property('two_sided',False)
    mat.set_editor_property('used_with_instanced_static_meshes',True)
    for idx,(ch,sampler,channels) in enumerate((
        ('BC','COLOR',{'RGB':'BASE_COLOR'}),
        ('ORM','MASKS',{'R':'AMBIENT_OCCLUSION','G':'ROUGHNESS','B':'METALLIC'}),
        ('N','NORMAL',{'RGB':'NORMAL'})
    )):
        node=L.create_material_expression(mat,u.MaterialExpressionTextureSample,-400,idx*260-170)
        node.set_editor_property('texture',tex[ch])
        node.set_editor_property('sampler_type',getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+sampler))
        for channel,prop in channels.items():
            if not L.connect_material_property(node,channel,getattr(u.MaterialProperty,'MP_'+prop)):
                raise RuntimeError('Material connection failed '+prop)
    L.recompile_material(mat)
    stage(mat_name, mat)
    return mat

def static_mesh(mat, source):
    opts=u.FbxImportUI()
    opts.automated_import_should_detect_type=False
    opts.import_mesh=True
    opts.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal=False
    opts.import_animations=opts.import_materials=opts.import_textures=False
    sm=opts.static_mesh_import_data
    sm.combine_meshes=True
    sm.generate_lightmap_u_vs=False
    sm.auto_generate_collision=False
    sm.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    lods=source['lods']
    asset=ingest(mesh_name,src/lods[0]['fbx'],opts)
    for level,lod in enumerate(lods[1:],1):
        if S.import_lod(asset,level,str(src/lod['fbx']))!=level:
            raise RuntimeError('Could not import '+lod['fbx'])
    ns=asset.get_editor_property('nanite_settings').copy()
    ns.enabled=False
    asset.set_editor_property('nanite_settings',ns)
    for slot in range(len(asset.static_materials)):
        asset.set_material(slot,mat)
    S.remove_collisions(asset)
    shape=getattr(u,'ScriptCollisionShapeType',None) or u.ScriptingCollisionShapeType
    if S.add_simple_collisions(asset,shape.BOX)<0:
        raise RuntimeError('Could not set simple box collision')
    if (S.get_lod_count(asset) != 3 or [asset.get_num_triangles(i) for i in range(3)] != triangles
            or asset.get_editor_property("nanite_settings").enabled
            or len(asset.static_materials) != 1 or asset.get_material(0) != mat
            or S.get_simple_collision_count(asset) != 1):
        raise RuntimeError("Unexpected V2 LODs, material, Nanite or box collision")
    stage(mesh_name, asset)


def main():
    source = inputs()
    if not S or not all(hasattr(S, method) for method in (
        "import_lod", "get_lod_count", "remove_collisions", "add_simple_collisions", "get_simple_collision_count"
    )) or not hasattr(E, "save_loaded_assets"):
        raise RuntimeError("Required static mesh or batch save API missing")
    before = preflight_packages()
    receipt = batch / (run + ".json")
    plan = batch / (run + ".before.json")
    if batch.resolve() != batch or os.path.lexists(receipt) or os.path.lexists(plan):
        raise RuntimeError("Unsafe receipt destination or duplicate import")
    batch.mkdir(parents=True, exist_ok=True)
    recovery = protect_group(dest, before, batch / (run + ".before"), ticket)
    if disk_state() != before or dirty_targets():
        raise RuntimeError("Pre-save state changed")
    with plan.open("x", encoding="utf-8") as stream:
        json.dump(dict(run=run, ticket=ticket, inputs=approved, previous=before, recovery=recovery), stream, indent=2)

    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    if not E.does_directory_exist(mount) and not E.make_directory(mount):
        raise RuntimeError("Cannot prepare " + mount)
    static_mesh(uniform_pbr(textures()), source)

    if pending.keys() != targets.keys() or any(E.get_metadata_tag(obj, tag) != owner for obj in pending.values()):
        raise RuntimeError("Incomplete or wrongly owned asset group")
    if inputs() != source or disk_state() != before or os.path.lexists(receipt):
        raise RuntimeError("Source, package or receipt changed. Nothing will be saved.")
    require_ue_ticket(__file__, writes=True)
    # UE does not commit several package files atomically. Preserve the before
    # record and stop on any error. Never replay or claim partial success.
    if not E.save_loaded_assets([pending[k] for k in targets], False):
        raise RuntimeError(f"Batch save failed. Check all five packages against {plan}.")
    after = disk_state()
    if dirty_targets() or not all(after.values()):
        raise RuntimeError(f"Unexpected package state after save. Inspect {plan}.")
    report = dict(run=run, ticket=ticket, source_root=str(src), source=source,
                  saved=[pending[k].get_path_name() for k in targets], sha256=after,
                  collision="Box", complete=True, runtime_tested=False)
    with receipt.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
    u.log("EngineeringMaterials import completed " + str(receipt))


if __name__ == "__main__":
    main()
