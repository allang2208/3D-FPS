"""Create a separate standard streak material. Keep V13 and convergence assets intact."""
from pathlib import Path
import unreal as ue

root=Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
shader=root/'SourceAssets/GunplayVFX20260914/TracerFineV14.hlsl'
base='/Game/Weapons/GunplayFX/M_BallisticTracerVisibleV13'
output='/Game/Weapons/GunplayFX/M_BallisticTracerFineV14'
assets=ue.EditorAssetLibrary
editor=ue.MaterialEditingLibrary
tag='Gunplay.TracerSource'
label='Gunplay V14 fine tracer'
if assets.does_asset_exist(output):
    material=assets.load_asset(output)
    if str(assets.get_metadata_tag(material,tag))!=base:
        raise RuntimeError('Refusing to change unowned package '+output)
else:
    material=assets.duplicate_asset(base,output)
if not material:raise RuntimeError('Missing V13 tracer material')
shape=next(node for node in editor.get_material_expressions(material)
           if isinstance(node,ue.MaterialExpressionCustom) and
           node.get_editor_property('description') in ('Gunplay V13 tapered tracer',label))
shape.set_editor_property('description',label)
shape.set_editor_property('code',shader.read_text(encoding='utf8'))
assets.set_metadata_tag(material,tag,base)
errors=editor.recompile_material(material)
if errors:raise RuntimeError(str(errors))
if not assets.save_loaded_asset(material,False):raise RuntimeError('Could not save '+output)
ue.log('TRACER_V14_SAVED '+material.get_path_name())
