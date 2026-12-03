"""Import the Black Falcon finish sets and cosmetic mesh in a private UE host."""
import json
import os
from pathlib import Path

import unreal as ue


ART = Path(os.environ["BF_SOURCE"])
RUN = Path(os.environ["BF_RUN"])
PACKAGE = "/Game/Weapons/AKMBlackFalcon/R1"
FINISH = PACKAGE + "/Surface"
ASSETS = ue.EditorAssetLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
GRAPH = ue.MaterialEditingLibrary
MESHES = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem) or ue.get_default_object(ue.StaticMeshEditorSubsystem)


def save(asset):
    if not ASSETS.save_loaded_asset(asset, False):
        raise RuntimeError("Could not save " + asset.get_path_name())


def import_asset(file, folder, name, factory, options=None):
    task = ue.AssetImportTask()
    task.filename = str(file)
    task.destination_path = folder
    task.destination_name = name
    task.factory = factory
    task.automated = True
    task.save = False
    task.replace_existing = True
    task.replace_existing_settings = True
    if options:
        task.options = options
    TOOLS.import_asset_tasks([task])
    if not task.imported_object_paths:
        raise RuntimeError("Import failed for " + str(file))
    result = ASSETS.load_asset(f"{folder}/{name}")
    if not result:
        raise RuntimeError("Package missing after import: " + folder + "/" + name)
    return result


def textures(files):
    result = {}
    for role, name in files.items():
        path = ART / "Surface" / name
        image = import_asset(path, FINISH, path.stem, ue.TextureFactory())
        image.set_editor_property("srgb", role == "BaseColor")
        image.set_editor_property("lod_group", ue.TextureGroup.TEXTUREGROUP_WEAPON)
        image.set_editor_property("address_x", ue.TextureAddress.TA_WRAP)
        image.set_editor_property("address_y", ue.TextureAddress.TA_WRAP)
        if role == "NormalGL":
            image.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_NORMALMAP)
            image.set_editor_property("flip_green_channel", True)
        elif role == "ORM":
            image.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_MASKS)
        save(image)
        result[role] = image
    return result


def authored_asset(name, klass, factory):
    package = FINISH + "/" + name
    existing = ASSETS.load_asset(package) if ASSETS.does_asset_exist(package) else None
    return existing or TOOLS.create_asset(name, FINISH, klass, factory)


def master(images):
    mat = authored_asset("M_BF_Finish", ue.Material, ue.MaterialFactoryNew())
    GRAPH.delete_all_material_expressions(mat)
    layouts = [
        ("BaseColor", ue.MaterialSamplerType.SAMPLERTYPE_COLOR, [("RGB", ue.MaterialProperty.MP_BASE_COLOR)]),
        ("NormalGL", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL, [("RGB", ue.MaterialProperty.MP_NORMAL)]),
        ("ORM", ue.MaterialSamplerType.SAMPLERTYPE_MASKS, [("R", ue.MaterialProperty.MP_AMBIENT_OCCLUSION),
          ("G", ue.MaterialProperty.MP_ROUGHNESS), ("B", ue.MaterialProperty.MP_METALLIC)]),
    ]
    for i, (role, kind, channels) in enumerate(layouts):
        node = GRAPH.create_material_expression(mat, ue.MaterialExpressionTextureSampleParameter2D, -450, i*240)
        node.set_editor_property("parameter_name", role)
        node.set_editor_property("texture", images[role])
        node.set_editor_property("sampler_type", kind)
        for channel, prop in channels:
            if not GRAPH.connect_material_property(node, channel, prop):
                raise RuntimeError(f"Cannot bind {role}.{channel}")
    GRAPH.recompile_material(mat)
    save(mat)
    return mat


def make_surfaces():
    source = json.loads((ART / "Surface/surface.json").read_text(encoding="utf8"))
    sets = {slot: textures(files) for slot, files in source["sets"].items()}
    parent = master(sets["BF_Coat"])
    receipt = {}
    for slot, images in sets.items():
        mat = authored_asset("MI_" + slot, ue.MaterialInstanceConstant, ue.MaterialInstanceConstantFactoryNew())
        GRAPH.set_material_instance_parent(mat, parent)
        for role, image in images.items():
            GRAPH.set_material_instance_texture_parameter_value(mat, role, image)
        GRAPH.update_material_instance(mat)
        save(mat)
        receipt[slot] = {"material": mat.get_path_name(), "textures": {k: v.get_path_name() for k, v in images.items()}}
    (RUN / "surface_saved.json").write_text(json.dumps(receipt, indent=2), encoding="utf8")


def import_mesh(source, scale, materials):
    options = ue.FbxImportUI()
    options.automated_import_should_detect_type = False
    options.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
    options.import_as_skeletal = options.import_materials = options.import_textures = options.import_animations = False
    options.import_mesh = options.override_full_name = True
    fbx = options.static_mesh_import_data
    fbx.combine_meshes = fbx.convert_scene = fbx.convert_scene_unit = fbx.remove_degenerates = True
    fbx.generate_lightmap_u_vs = fbx.auto_generate_collision = fbx.force_front_x_axis = False
    fbx.normal_import_method = ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    fbx.import_uniform_scale = scale
    mesh = import_asset(source, PACKAGE, source.stem, ue.FbxFactory(), options)
    slots = list(mesh.get_editor_property("static_materials"))
    for slot in slots:
        name = str(slot.material_slot_name)
        slot.material_interface = ue.load_asset(materials[name]["material"])
        if not slot.material_interface:
            raise ValueError(f"Unresolved material {name} in {source}")
    mesh.set_editor_property("static_materials", slots)
    settings = MESHES.get_lod_build_settings(mesh, 0)
    settings.set_editor_property("use_full_precision_u_vs", True)
    settings.set_editor_property("use_high_precision_tangent_basis", True)
    settings.set_editor_property("recompute_normals", False)
    settings.set_editor_property("recompute_tangents", False)
    MESHES.set_lod_build_settings(mesh, 0, settings)
    MESHES.remove_collisions(mesh)
    mesh.set_editor_property("allow_cpu_access", False)
    save(mesh)
    return {"package": mesh.get_path_name(), "triangles": mesh.get_num_triangles(0),
            "slots": {str(slot.material_slot_name): slot.material_interface.get_path_name() for slot in slots}}


if os.environ["BF_PHASE"] == "surface":
    make_surfaces()
else:
    ue.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    materials = json.loads((RUN / "surface_saved.json").read_text(encoding="utf8"))
    plan = json.loads((RUN / "mesh_inputs.json").read_text(encoding="utf8"))
    result = [import_mesh(Path(row["source"]), row["scale"], materials) for row in plan]
    (RUN / "meshes_saved.json").write_text(json.dumps(result, indent=2), encoding="utf8")
