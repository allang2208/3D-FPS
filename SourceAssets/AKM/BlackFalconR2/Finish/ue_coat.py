"""Create R2-only coating textures/instance and rebind the owned static mesh."""
import json
import os
from pathlib import Path
import unreal as ue

DIR=Path(os.environ["BF_COAT_OUTPUT"])
R1="/Game/Weapons/AKMBlackFalcon/R1/Surface"
FOLDER="/Game/Weapons/AKMBlackFalcon/R2/Finish"
NAME="MI_BF_Coat_R2"
BODY="/Game/Weapons/AKMBlackFalcon/R2/SM_AKM_BlackFalcon_Exterior"
LIB=ue.EditorAssetLibrary
GRAPH=ue.MaterialEditingLibrary


def save(obj):
    if not LIB.save_loaded_asset(obj,False):
        raise RuntimeError("Cannot save "+obj.get_path_name())


def texture(role):
    file=DIR/("T_BF_Coat_R2_"+role+".png")
    task=ue.AssetImportTask()
    task.filename=str(file)
    task.destination_path=FOLDER
    task.destination_name=file.stem
    task.factory=ue.TextureFactory()
    task.automated=True
    task.replace_existing=True
    task.save=False
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    if not task.imported_object_paths:raise ValueError("Import failed for "+file.name)
    result=ue.load_asset(FOLDER+"/"+file.stem)
    result.set_editor_property("srgb", False)
    result.set_editor_property("lod_group",ue.TextureGroup.TEXTUREGROUP_WEAPON)
    result.set_editor_property("address_x",ue.TextureAddress.TA_WRAP)
    result.set_editor_property("address_y",ue.TextureAddress.TA_WRAP)
    result.set_editor_property("compression_settings",ue.TextureCompressionSettings.TC_NORMALMAP if role=="NormalGL" else ue.TextureCompressionSettings.TC_MASKS)
    if role=="NormalGL":result.set_editor_property("flip_green_channel",True)
    save(result)
    return result


mesh=ue.load_asset(BODY)
if not mesh:raise RuntimeError("Missing staged mesh")
if os.environ["BF_COAT_PHASE"]=="bind":
    LIB.make_directory(FOLDER)
    material=ue.load_asset(FOLDER+"/"+NAME) if LIB.does_asset_exist(FOLDER+"/"+NAME) else LIB.duplicate_asset(R1+"/MI_BF_Coat",FOLDER+"/"+NAME)
    if not material:raise RuntimeError("Cannot create R2 coating")
    for channel in ("NormalGL","ORM"):
        GRAPH.set_material_instance_texture_parameter_value(material,channel,texture(channel))
    GRAPH.update_material_instance(material)
    save(material)
    slots=list(mesh.get_editor_property("static_materials"))
    slot,=[s for s in slots if str(s.material_slot_name)=="BF_Coat"]
    slot.material_interface=material
    mesh.set_editor_property("static_materials",slots)
    save(mesh)
else:
    slots=[dict(name=str(s.material_slot_name),binding=s.material_interface.get_path_name()) for s in mesh.get_editor_property("static_materials")]
    material=ue.load_asset(FOLDER+"/"+NAME)
    params={}
    for channel in ("BaseColor","NormalGL","ORM"):
        tex=GRAPH.get_material_instance_texture_parameter_value(material,channel)
        params[channel]={"path":tex.get_path_name(),"sRGB":tex.get_editor_property("srgb"),"compression":str(tex.get_editor_property("compression_settings")),"flip_green":tex.get_editor_property("flip_green_channel")}
    assert next(s['binding'] for s in slots if s['name']=='BF_Coat')==material.get_path_name()
    assert params['BaseColor']['path'].startswith(R1+'/T_BF_Coat_BaseColor.')
    assert params['NormalGL']['flip_green'] and not params['NormalGL']['sRGB'] and not params['ORM']['sRGB']
    for role in ('NormalGL','ORM'):assert params[role]['path'].startswith(FOLDER+'/T_BF_Coat_R2_'+role+'.')
    (DIR/'surface_readback.json').write_text(json.dumps(dict(asset=mesh.get_path_name(),triangles=mesh.get_num_triangles(0),slots=slots,material=material.get_path_name(),texture_parameters=params),indent=2),encoding='utf8')
