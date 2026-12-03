"""Run in an isolated UE host. Publish the saved /Game folder after import succeeds."""
import json
import os
from pathlib import Path
import unreal as u


SOURCE = Path(os.environ["RED_RIDGE_ART"])
BATCH = Path(os.environ["RED_RIDGE_BATCH"])
DEST = "/Game/Weapons/AKMIronSturgeon/R6"
NAME = "SM_AKM_RedRidge_Exterior"
LIB = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
GRAPH = u.MaterialEditingLibrary
COATS = {"Twill":.30, "Garnet":.56, "Copper":.18, "Ruby":.78,
         "ScarletLip":.55, "Graphite":.13, "Pewter":.11}


def save(asset):
    if not LIB.save_loaded_asset(asset, False):
        raise RuntimeError("Package save failed: "+asset.get_path_name())


def imported(path, directory, name, factory, options=None):
    task = u.AssetImportTask()
    task.filename = str(path)
    task.destination_path = directory
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.factory = factory
    if options is not None:
        task.options = options
    TOOLS.import_asset_tasks([task])
    asset = LIB.load_asset(directory + "/" + name)
    if not task.imported_object_paths or not asset:
        raise RuntimeError(f"Import failed {name}: {task.imported_object_paths}")
    return asset


def texture(finish, role):
    stem = f"{finish}_{role}"
    tex = imported(SOURCE/"Textures"/(stem+".png"),DEST+"/Textures","T_RR_"+stem,u.TextureFactory())
    tex.set_editor_property("srgb",role=="BaseColor")
    if role == "NormalGL":
        tex.set_editor_property("compression_settings",u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("flip_green_channel",True)
    elif role == "ORM":
        tex.set_editor_property("compression_settings",u.TextureCompressionSettings.TC_MASKS)
    else:
        tex.set_editor_property("compression_settings",u.TextureCompressionSettings.TC_DEFAULT)
    save(tex)
    return tex


def make_material(finish, textures):
    folder, name = DEST+"/Materials","M_RR_"+finish
    material = LIB.load_asset(folder+"/"+name) if LIB.does_asset_exist(folder+"/"+name) else None
    if not material:
        material = TOOLS.create_asset(name,folder,u.Material,u.MaterialFactoryNew())
    GRAPH.delete_all_material_expressions(material)
    material.set_editor_property("shading_model",u.MaterialShadingModel.MSM_CLEAR_COAT)
    material.set_editor_property("two_sided",False)
    material.set_editor_property("use_material_attributes",True)
    attrs = GRAPH.create_material_expression(material,u.MaterialExpressionMakeMaterialAttributes,-50,0)
    def wire(node, output, pin):
        if not GRAPH.connect_material_expressions(node,output,attrs,pin):
            raise RuntimeError(f"Failed to connect {output} -> {pin}")
    for i,(role,sample_type) in enumerate((
        ("BaseColor",u.MaterialSamplerType.SAMPLERTYPE_COLOR),
        ("NormalGL",u.MaterialSamplerType.SAMPLERTYPE_NORMAL),
        ("ORM",u.MaterialSamplerType.SAMPLERTYPE_MASKS))):
        sample = GRAPH.create_material_expression(material,u.MaterialExpressionTextureSample,-520,260*i)
        sample.texture = textures[role]
        sample.sampler_type = sample_type
        if role == "BaseColor":
            wire(sample,"RGB","BaseColor")
        elif role == "NormalGL":
            wire(sample,"RGB","Normal")
        else:
            for channel,prop in (("R","AmbientOcclusion"),("G","Roughness"),("B","Metallic")):
                wire(sample,channel,prop)
    for j,(value,prop) in enumerate(((COATS[finish],"ClearCoat"),
                          (.105 if finish in {"Ruby","ScarletLip"} else .20,"ClearCoatRoughness"))):
        node = GRAPH.create_material_expression(material,u.MaterialExpressionConstant,-220,750+100*j)
        node.r = value
        wire(node,"",prop)
    if not GRAPH.connect_material_property(attrs,"",u.MaterialProperty.MP_MATERIAL_ATTRIBUTES):
        raise RuntimeError("Failed to connect material attributes")
    GRAPH.recompile_material(material)
    save(material)
    return material


def mesh_with_bindings(materials, transform):
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal = False
    opts.import_mesh = True
    opts.import_materials = opts.import_textures = opts.import_animations = False
    data = opts.static_mesh_import_data
    data.combine_meshes = True
    data.auto_generate_collision = False
    data.generate_lightmap_u_vs = False
    data.remove_degenerates = False
    data.convert_scene = True
    data.convert_scene_unit = True
    data.force_front_x_axis = False
    data.import_uniform_scale = transform["ue_fbx_uniform_scale"]
    data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    mesh = imported(BATCH/(NAME+".fbx"),DEST,NAME,u.FbxFactory(),opts)
    slots = mesh.get_editor_property("static_materials")
    for idx, slot in enumerate(slots):
        key = str(slot.material_slot_name).removeprefix("RR_")
        slot.material_interface = materials[key]
        slots[idx] = slot
    if len(slots) != len(materials):
        raise RuntimeError("Source material slot count has changed")
    mesh.set_editor_property("static_materials",slots)
    sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.get_default_object(u.StaticMeshEditorSubsystem)
    settings = sub.get_lod_build_settings(mesh,0)
    settings.set_editor_property("build_scale3d",u.Vector(1,1,1))
    settings.set_editor_property("use_full_precision_u_vs",True)
    settings.set_editor_property("use_high_precision_tangent_basis",True)
    settings.set_editor_property("remove_degenerates",False)
    settings.set_editor_property("recompute_normals",False)
    settings.set_editor_property("recompute_tangents",False)
    sub.set_lod_build_settings(mesh,0,settings)
    sub.remove_collisions(mesh)
    mesh.set_editor_property("allow_cpu_access",False)
    save(mesh)
    box = mesh.get_bounding_box()
    actual = [[v.x,v.y,v.z] for v in (box.min,box.max)]
    expected = transform["expected_ue_mesh_bounds_local"]
    if max(abs(a-b) for row,target in zip(actual,expected) for a,b in zip(row,target)) > .001:
        raise RuntimeError(f"Imported coordinate frame differs: {actual} vs {expected}")
    return mesh,actual


def main():
    u.SystemLibrary.execute_console_command(None,"Interchange.FeatureFlags.Import.FBX 0")
    u.SystemLibrary.execute_console_command(None,"Interchange.FeatureFlags.Import.Texture 0")
    transform = json.loads((BATCH/"root_transform.json").read_text(encoding="utf-8"))
    materials = {}
    textures = {}
    reuse = os.environ.get("RED_RIDGE_REUSE_FINISHES") == "1"
    for finish in COATS:
        channels = {k:LIB.load_asset(f"{DEST}/Textures/T_RR_{finish}_{k}") if reuse else texture(finish,k)
                    for k in ("BaseColor","ORM","NormalGL")}
        materials[finish] = LIB.load_asset(f"{DEST}/Materials/M_RR_{finish}") if reuse else make_material(finish,channels)
        if not materials[finish] or not all(channels.values()):
            raise RuntimeError("Missing saved finish: "+finish)
        textures[finish] = {k:t.get_path_name() for k,t in channels.items()}
    mesh,bounds = mesh_with_bindings(materials,transform)
    receipt = dict(transform, saved_mesh=mesh.get_path_name(), saved_textures=textures,
                   saved_materials={k:v.get_path_name() for k,v in materials.items()},
                   local_bounds_cm=bounds,clear_coat_weights=COATS,
                   collision="no simple hulls; cosmetic component uses NoCollision")
    (BATCH/"staged_import.json").write_text(json.dumps(receipt,indent=2),encoding="utf-8")
    u.log("RED_RIDGE_IMPORT_SAVED")


main()
