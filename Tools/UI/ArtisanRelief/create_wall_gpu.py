"""Generate the refit-only unlit WPO material without changing the R8 fallback."""
from pathlib import Path
import unreal as ue

root = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
source = root / "Tools" / "UI" / "ArtisanRelief"
folder = "/Game/UI/GunsmithWorkbench/ArtisanRefit"
name = "M_ArtisanTileWaveR20"
assets, graph = ue.EditorAssetLibrary, ue.MaterialEditingLibrary
if assets.does_asset_exist(folder + "/" + name):
    raise RuntimeError("Existing revision must be preserved")
mat = ue.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, ue.Material, ue.MaterialFactoryNew())
if not mat:
    raise RuntimeError(name)
mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
mat.set_editor_property("two_sided", True)
mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)


def node(cls, x, y, **settings):
    obj = graph.create_material_expression(mat, cls, x, y)
    for key, value in settings.items():
        obj.set_editor_property(key, value)
    return obj


def wire(src, dest, key):
    if not graph.connect_material_expressions(src, "", dest, key):
        raise RuntimeError("Connection failed for " + key)


def custom(label, x, y, shader, channels, **inputs):
    pins = []
    for key in inputs:
        arg = ue.CustomInput()
        arg.set_editor_property("input_name", key)
        pins.append(arg)
    expr = node(ue.MaterialExpressionCustom, x, y, description=label, code=shader, output_type=channels, inputs=pins)
    for key, pin in inputs.items():
        wire(pin, expr, key)
    return expr


tone, grid, meta, axis = [node(ue.MaterialExpressionTextureCoordinate, -1820, i * 185,
                             coordinate_index=i) for i in range(4)]
clock, across, along = [node(ue.MaterialExpressionVectorParameter, -1810, 750 + i * 220,
                             parameter_name=param, default_value=ue.LinearColor(*value))
                        for i, (param, value) in enumerate((
                            ("WaveCSB", (1, 0, 0, 0)), ("PitchX", (1, 0, 0, 0)), ("PitchY", (0, 1, 0, 0))))]
default_tex = ue.load_asset("/Engine/EngineResources/WhiteSquareTexture")
if not default_tex:
    raise RuntimeError("Missing default texture")
sampler = ue.MaterialSamplerType.SAMPLERTYPE_COLOR if default_tex.get_editor_property("srgb") else ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
data = node(ue.MaterialExpressionTextureObjectParameter, -1810, -320, parameter_name="ReliefData",
            texture=default_tex, sampler_type=sampler)
float4 = ue.CustomMaterialOutputType.CMOT_FLOAT4
float3 = ue.CustomMaterialOutputType.CMOT_FLOAT3
wave = custom("Wave and neighbour heights", -1330, 350, (source / "tile_wave.ush").read_text(encoding="utf-8-sig"),
              float4, ReliefData=data, TileMeta=meta, WaveCSB=clock)
offset = custom("World displacement", -690, 790, """
float travel = TileMeta.y > 2.5 ? Wave.x - 0.0505 : Wave.x - 0.05;
return (Axis.x * PitchX.rgb + Axis.y * PitchY.rgb) * travel;
""", float3, Wave=wave, TileMeta=meta, Axis=axis, PitchX=across, PitchY=along)
lighting = custom("Per vertex contact data", -985, 65, """
if (TileMeta.y > 2.5) return float4(Tone.x * (0.29 + 0.68 * Wave.y), 0, 0, 0);
if (TileMeta.y > 1.5) return float4(Tone.x, 0, 0, 0);
return float4(Tone.x + Wave.x * (13.0 / 180.0), Wave.yzw);
""", float4, Wave=wave, TileMeta=meta, Tone=tone)
interp = node(ue.MaterialExpressionVertexInterpolator, -660, 40)
wire(lighting, interp, str(graph.get_material_expression_input_names(interp)[0]))
finish = custom("R8 satin and brass", -360, 0, """
float2 TileTone = float2(Contact.x, Tone.y);
float2 TileShape = float2(Contact.y, TileMeta.y);
float2 SideStep = Contact.zw;
""" + (source / "tile_finish.ush").read_text(encoding="utf-8-sig"),
                float3, Contact=interp, Tone=tone, TileMeta=meta, GridPos=grid)
for expr, prop in ((finish, ue.MaterialProperty.MP_EMISSIVE_COLOR), (offset, ue.MaterialProperty.MP_WORLD_POSITION_OFFSET)):
    if not graph.connect_material_property(expr, "", prop):
        raise RuntimeError(str(prop))
graph.recompile_material(mat)
if not assets.save_loaded_asset(mat, only_if_is_dirty=False):
    raise RuntimeError("Failed to save refit WPO material")
ue.log("REFIT_WALL_SAVED " + mat.get_path_name())
