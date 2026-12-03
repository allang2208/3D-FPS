"""Import the R16 reference atlas and build the R8 clear coat and relief shader."""
import json
import os
from pathlib import Path

import unreal as ue


ART = Path(os.environ["RED_RIDGE_ART"])
BATCH = Path(os.environ["RED_RIDGE_BATCH"])
ROOT = "/Game/Weapons/AKMIronSturgeon/R6"
FINISH = ROOT + "/ReferenceR16"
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
                        "T_R16_" + role, ue.TextureFactory())
    # Shared by surfaces assigned to the reference-layer slot.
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
    name = "M_RR_ReferenceLayers_R16"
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
