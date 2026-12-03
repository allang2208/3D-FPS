"""Author the R8 atlas and reusable static mesh in an isolated editor commandlet."""
import json
import os
from pathlib import Path

import unreal as ue


ART = Path(os.environ["RED_RIDGE_ART"])
BATCH = Path(os.environ["RED_RIDGE_BATCH"])
ROOT = "/Game/Weapons/AKMIronSturgeon/R6"
FINISH = ROOT + "/ReferenceR8"
MESH = "SM_AKM_RedRidge_Exterior"
LIB = ue.EditorAssetLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
GRAPH = ue.MaterialEditingLibrary
ROLE_INPUTS = {
    "BaseColor": (("RGB", "BaseColor"),),
    "NormalGL": (("RGB", "Normal"),),
    "ORM": (("R", "AmbientOcclusion"), ("G", "Roughness"), ("B", "Metallic")),
    "Coat": (("R", "ClearCoat"), ("G", "ClearCoatRoughness")),
}


def save(asset):
    if not LIB.save_loaded_asset(asset, False):
        raise RuntimeError("Cannot save " + asset.get_path_name())


def import_file(path, destination, name, factory, options=None):
    task = ue.AssetImportTask()
    task.filename = str(path)
    task.destination_path = destination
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
        raise RuntimeError("Import failed: " + str(path))
    asset = LIB.load_asset(destination + "/" + name)
    if not asset:
        raise RuntimeError("Import did not produce " + destination + "/" + name)
    return asset


def atlas(role):
    image = import_file(ART/"Textures"/("RR_" + role + ".png"), FINISH,
                        "T_R8_" + role, ue.TextureFactory())
    # The four atlases are shared by the hex blocks, sights, and rear exterior.
    image.set_editor_property("lod_group", ue.TextureGroup.TEXTUREGROUP_WEAPON)
    image.set_editor_property("never_stream", True)
    image.set_editor_property("srgb", role == "BaseColor")
    if role == "NormalGL":
        image.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_NORMALMAP)
        image.set_editor_property("flip_green_channel", True)
    elif role == "ORM":
        image.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_MASKS)
    else:
        image.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_BC7)
    image.set_editor_property("address_x", ue.TextureAddress.TA_CLAMP)
    image.set_editor_property("address_y", ue.TextureAddress.TA_CLAMP)
    save(image)
    return image


def material(images):
    name = "M_RR_HexReliefFinish_R8"
    mat = LIB.load_asset(FINISH+"/"+name) if LIB.does_asset_exist(FINISH+"/"+name) else None
    if not mat:
        mat = TOOLS.create_asset(name, FINISH, ue.Material, ue.MaterialFactoryNew())
    GRAPH.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_CLEAR_COAT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("use_material_attributes", True)
    attrs = GRAPH.create_material_expression(mat, ue.MaterialExpressionMakeMaterialAttributes, -80, 10)
    # Keep the height lookup on the base UVs. All four finish samples use the
    # same displaced coordinate, including clear coat on the raised lacquer.
    height = GRAPH.create_material_expression(mat, ue.MaterialExpressionTextureSample, -1140,-180)
    height.texture = images["Coat"]
    height.sampler_type = ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
    offset = GRAPH.create_material_expression(mat, ue.MaterialExpressionBumpOffset, -850,-135)
    offset.set_editor_property("reference_plane", .5)
    offset.set_editor_property("height_ratio", .003)
    if not GRAPH.connect_material_expressions(height, "B", offset, "Height"):
        raise RuntimeError("Cannot connect the undisplaced relief height")
    for index,(role, connections) in enumerate(ROLE_INPUTS.items()):
        sample = GRAPH.create_material_expression(mat, ue.MaterialExpressionTextureSample, -500, index*250)
        sample.texture = images[role]
        sample.sampler_type = (ue.MaterialSamplerType.SAMPLERTYPE_COLOR if role == "BaseColor" else
                               ue.MaterialSamplerType.SAMPLERTYPE_NORMAL if role == "NormalGL" else
                               ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR if role == "Coat" else
                               ue.MaterialSamplerType.SAMPLERTYPE_MASKS)
        if not GRAPH.connect_material_expressions(offset, "", sample, "UVs"):
            raise RuntimeError("Cannot apply relief coordinates to " + role)
        for channel, prop in connections:
            if not GRAPH.connect_material_expressions(sample, channel, attrs, prop):
                raise RuntimeError(f"Could not connect {role}.{channel} to {prop}")
    if not GRAPH.connect_material_property(attrs, "", ue.MaterialProperty.MP_MATERIAL_ATTRIBUTES):
        raise RuntimeError("Cannot connect the clear-coat material attributes")
    GRAPH.recompile_material(mat)
    save(mat)
    return mat


def static_mesh(finish, transform):
    opts = ue.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal = False
    opts.import_mesh = True
    opts.import_materials = opts.import_textures = opts.import_animations = False
    data = opts.static_mesh_import_data
    data.combine_meshes = True
    data.auto_generate_collision = data.generate_lightmap_u_vs = data.remove_degenerates = False
    data.convert_scene = data.convert_scene_unit = True
    data.force_front_x_axis = False
    data.import_uniform_scale = transform["ue_fbx_uniform_scale"]
    data.normal_import_method = ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    mesh = import_file(BATCH/(MESH+".fbx"), ROOT, MESH, ue.FbxFactory(), opts)
    slots = mesh.get_editor_property("static_materials")
    if len(slots) != 1 or str(slots[0].material_slot_name) != "RR_HexReliefFinish":
        raise RuntimeError("Expected one RR_HexReliefFinish atlas slot: " + str([str(x.material_slot_name) for x in slots]))
    slot = slots[0]
    slot.material_interface = finish
    mesh.set_editor_property("static_materials",[slot])
    sub = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem) or ue.get_default_object(ue.StaticMeshEditorSubsystem)
    settings = sub.get_lod_build_settings(mesh, 0)
    settings.set_editor_property("build_scale3d", ue.Vector(1,1,1))
    settings.set_editor_property("use_full_precision_u_vs", True)
    settings.set_editor_property("use_high_precision_tangent_basis", True)
    settings.set_editor_property("remove_degenerates", False)
    settings.set_editor_property("recompute_normals", False)
    settings.set_editor_property("recompute_tangents", False)
    sub.set_lod_build_settings(mesh, 0, settings)
    sub.remove_collisions(mesh)
    mesh.set_editor_property("allow_cpu_access", False)
    save(mesh)
    box = mesh.get_bounding_box()
    actual = [[v.x,v.y,v.z] for v in (box.min,box.max)]
    if max(abs(a-b) for side,ref in zip(actual,transform["expected_ue_mesh_bounds_local"]) for a,b in zip(side,ref)) > .005:
        raise RuntimeError("Saved bounds differ from the centimetre artwork transform: " + str(actual))
    return mesh, actual


def main():
    ue.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    ue.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.Texture 0")
    transform = json.loads((BATCH/"root_transform.json").read_text(encoding="utf8"))
    images = {role:atlas(role) for role in ROLE_INPUTS}
    finish = material(images)
    mesh,bounds = static_mesh(finish, transform)
    record = dict(transform, revision="R8_Game03", saved_mesh=mesh.get_path_name(),
                  saved_material=finish.get_path_name(), slot="RR_HexReliefFinish",
                  saved_textures={k:v.get_path_name() for k,v in images.items()},
                  material_channels=ROLE_INPUTS, local_bounds_cm=bounds,
                  texture_resolution=[4096,2048], source_height="Textures/RR_Height16.png",
                  relief={"geometry":"baked into the authored mesh", "type":"BumpOffset",
                          "height":"Coat.B sampled on UV0", "reference_plane":.5, "height_ratio":.003,
                          "offset_samples":["BaseColor","NormalGL","ORM","Coat"]},
                  component_scale_on_current_wpn_root=[.01,.01,.01],
                  collision="no simple collision; exterior component uses NoCollision")
    (BATCH/"staged_import.json").write_text(json.dumps(record,indent=2),encoding="utf8")
    ue.log("RED_RIDGE_REFERENCE_R8_SAVED")


main()
