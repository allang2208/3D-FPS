"""Author the NPC preview wall material, outside any game map or saved loadout."""
from pathlib import Path
import unreal as ue

root = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
src = root / "Tools" / "UI" / "ArtisanRelief"
base = "/Game/UI/GunsmithWorkbench/ArtisanRefit"
name = "M_ArtisanTileSatinR8"
dest = f"{base}/{name}"
assets, graph = ue.EditorAssetLibrary, ue.MaterialEditingLibrary
if assets.does_asset_exist(dest):
    raise RuntimeError("R8 is already in use. Choose a new package for a new revision.")
if not assets.does_directory_exist(base):
    assets.make_directory(base)
mat = ue.AssetToolsHelpers.get_asset_tools().create_asset(name, base, ue.Material, ue.MaterialFactoryNew())
if not mat:
    raise RuntimeError(dest)
mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
mat.set_editor_property("two_sided", True)
mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)
code = graph.create_material_expression(mat, ue.MaterialExpressionCustom, -435, -105)
code.set_editor_property("code", (src / "tile_finish.ush").read_text(encoding="utf-8-sig"))
code.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
names = ("TileTone", "GridPos", "TileShape", "SideStep")
pins = []
for key in names:
    arg = ue.CustomInput()
    arg.set_editor_property("input_name", key)
    pins.append(arg)
code.set_editor_property("inputs", pins)
for index, key in enumerate(names):
    node = graph.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -850, -280 + 145 * index)
    node.set_editor_property("coordinate_index", index)
    if not graph.connect_material_expressions(node, "", code, key):
        raise RuntimeError(key)
if not graph.connect_material_property(code, "", ue.MaterialProperty.MP_EMISSIVE_COLOR):
    raise RuntimeError("Unable to bind the wall shader")
graph.recompile_material(mat)
if not assets.save_loaded_asset(mat, only_if_is_dirty=False):
    raise RuntimeError("Wall material save failed")
ue.log("ARTISAN_WALL_SAVED " + mat.get_path_name())
