"""Use the donor textures but match the value and hue of HandBrain's skin."""
import json
from pathlib import Path
import unreal as u

def assign(crown,folder):
    lib=u.EditorAssetLibrary
    edit=u.MaterialEditingLibrary
    name='MI_HB_ArticulatedSkin_R3'
    path=folder+'/'+name
    inst=u.load_asset(path) if lib.does_asset_exist(path) else u.AssetToolsHelpers.get_asset_tools().create_asset(
        name,folder,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
    parent=u.load_asset('/Game/Monsters/FleshHand/MI_FleshHand_GreenSkin')
    if not inst or not parent:raise RuntimeError('Crown skin unavailable')
    edit.set_material_instance_parent(inst,parent)
    tint=(.815,.698,1.072)
    for key in ('SkinTint','ClothTint'):
        edit.set_material_instance_vector_parameter_value(inst,key,u.LinearColor(*tint,1.))
    edit.set_material_instance_scalar_parameter_value(inst,'NormalStrength',.72)
    edit.set_material_instance_scalar_parameter_value(inst,'DrySpecular',.24)
    edit.update_material_instance(inst)
    for key in ('SkinTint','ClothTint'):
        actual=edit.get_material_instance_vector_parameter_value(inst,key)
        if max(abs(a-b) for a,b in zip((actual.r,actual.g,actual.b),tint))>.002:
            raise RuntimeError('Unapplied '+key+' '+str(actual))
    if not lib.save_loaded_asset(inst,False):raise RuntimeError('Crown skin save')
    slots=list(crown.get_editor_property('materials'))
    for slot in slots:slot.material_interface=inst
    crown.set_editor_property('materials',slots)
    if not lib.save_loaded_asset(crown,False):raise RuntimeError('Crown assignment save')
    receipt=dict(mesh=crown.get_path_name(),instance=inst.get_path_name(),parent=parent.get_path_name(),
                 tint=tint,normal_strength=.72,dry_specular=.24)
    d=Path('F:/FPSGAMEData/ArtProduction/HandBrain/CombatR3_20261226')
    (d/'crown_surface.json').write_text(json.dumps(receipt,indent=2))
    u.log('HB_R3_SKIN_SAVED '+str(receipt))
    return inst

if __name__=='__main__':
    folder='/Game/Monsters/HandBrain/CombatR3'
    crown=u.load_asset(folder+'/SK_HB_Crown_R3')
    bp=u.load_asset('/Game/Monsters/HandBrain/BP_HandBrain')
    if not crown or u.get_default_object(bp.generated_class()).get_editor_property('grasp_crown_mesh')!=crown:
        raise RuntimeError('R3 no longer owns the crown')
    assign(crown,folder)
