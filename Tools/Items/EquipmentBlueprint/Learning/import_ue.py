"""Create just one dye instance for the existing design scroll. Leave all other bands alone."""
import unreal as u
from pathlib import Path
import os,json

if os.environ.get('CRAFT_PLAN_HEADLESS')!='1' and u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world():
    raise RuntimeError('Active gameplay, no changes.')
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
art=Path(os.environ.get('FPS_ART_ROOT','F:/FPSGAMEData/ArtProduction'))
version='20261212-Learning'
config=json.loads((root/'Tools/Items/EquipmentBlueprint/Learning/scroll.json').read_text(encoding='utf8'))
batch=art/'EquipmentBlueprint'/version
batch.mkdir(parents=True,exist_ok=True)
dest='/Game/Items/MagicScroll/Woven'
name=config['asset']
path=dest+'/'+name
E=u.EditorAssetLibrary
L=u.MaterialEditingLibrary
base=E.load_asset(dest+'/M_WovenScroll')
if not base:raise RuntimeError('No shared Woven material')
if E.does_asset_exist(path):
    mi=E.load_asset(path)
    if E.get_metadata_tag(mi,'CraftPlanVersion')!=version or path in {p.get_name() for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}:
        raise RuntimeError('Foreign or unsaved instance: '+path)
else:
    mi=u.AssetToolsHelpers.get_asset_tools().create_asset(name,dest,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
L.set_material_instance_parent(mi,base)
L.set_material_instance_vector_parameter_value(mi,'CordColor',u.LinearColor(*config['color'],1))
L.set_material_instance_scalar_parameter_value(mi,'Drawing',float(config['ink']))
L.update_material_instance(mi)
E.set_metadata_tag(mi,'CraftPlanVersion',version)
if not E.save_loaded_asset(mi,False):raise RuntimeError('Save failed '+path)
(batch/'material.json').write_text(json.dumps(dict(saved=mi.get_path_name(),dye=config),indent=2),encoding='utf8')
u.log('CRAFT_PLAN_COMPLETE '+mi.get_path_name())
