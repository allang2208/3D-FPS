"""Build the active vanity glass in an isolated, content-only editor host.

Set FPS_MIRROR_MATERIAL_HOST to that host's project root. The runtime mirror
driver restores the room's original silvered glass when the capture sleeps.
"""
import json
import os
from pathlib import Path

import unreal as ue


PACKAGE_DIR = "/Game/Dungeons/FacilityStaffLivingToneR6/Materials"
NAME = "M_StaffLiving_LiveMirror"
GRAPH = ue.MaterialEditingLibrary


def connect(source, output, target, input_name):
    if not GRAPH.connect_material_expressions(source, output, target, input_name):
        raise RuntimeError(f"Could not connect {source.get_name()} to {input_name}")


def build():
    project = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
    if project != Path(os.environ["FPS_MIRROR_MATERIAL_HOST"]).resolve():
        raise RuntimeError("Unexpected material authoring host")
    package = project / "Content" / PACKAGE_DIR.removeprefix("/Game/") / (NAME + ".uasset")
    if not package.resolve().is_relative_to(project):
        raise RuntimeError("Material output resolves outside its authoring host")

    asset_path = PACKAGE_DIR + "/" + NAME
    material = ue.EditorAssetLibrary.load_asset(asset_path) if ue.EditorAssetLibrary.does_asset_exist(asset_path) else None
    if not material:
        material = ue.AssetToolsHelpers.get_asset_tools().create_asset(NAME, PACKAGE_DIR, ue.Material, ue.MaterialFactoryNew())
    if not material:
        raise RuntimeError("Unable to create " + asset_path)
    GRAPH.delete_all_material_expressions(material)
    material.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)

    def node(cls, x, y):
        return GRAPH.create_material_expression(material, cls, x, y)

    def vector(name, value, y):
        expr = node(ue.MaterialExpressionVectorParameter, -860, y)
        expr.set_editor_property("parameter_name", name)
        expr.set_editor_property("default_value", ue.LinearColor(*value))
        return expr

    world = node(ue.MaterialExpressionWorldPosition, -860, -260)
    center = vector("MirrorCenter", (0, 0, 0, 1), -100)
    right = vector("MirrorRight", (1, 0, 0, 0), 60)
    size = vector("MirrorSize", (71.8, 77.5, 0, 0), 220)
    uv = node(ue.MaterialExpressionCustom, -560, -240)
    uv.set_editor_property("description", "Vertical mirror plane, mirrored capture U")
    uv.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT2)
    uv.set_editor_property("code", """
float3 delta = Position - Center;
float2 plane = float2(dot(delta, RightAxis), delta.z);
return saturate(0.5 - plane / max(Extents.xy, float2(0.01, 0.01)));
""")
    inputs = []
    for name in ("Position", "Center", "RightAxis", "Extents"):
        command_input = ue.CustomInput()
        command_input.set_editor_property("input_name", name)
        inputs.append(command_input)
    uv.set_editor_property("inputs", inputs)
    for expr, channel, name in ((world, "", "Position"), (center, "RGB", "Center"),
                                (right, "RGB", "RightAxis"), (size, "RGB", "Extents")):
        connect(expr, channel, uv, name)

    target = node(ue.MaterialExpressionTextureSampleParameter2D, -260, -240)
    target.set_editor_property("parameter_name", "MirrorRT")
    target.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    target.set_editor_property("texture", ue.load_asset("/Engine/EngineResources/Black"))
    connect(uv, "", target, "UVs")

    alpha = node(ue.MaterialExpressionScalarParameter, -240, 60)
    alpha.set_editor_property("parameter_name", "LiveAlpha")
    alpha.set_editor_property("default_value", 1.0)
    radiance = node(ue.MaterialExpressionMultiply, 20, -200)
    connect(target, "RGB", radiance, "A")
    connect(alpha, "", radiance, "B")
    if not GRAPH.connect_material_property(radiance, "", ue.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Unable to drive the unlit mirror surface")
    GRAPH.recompile_material(material)
    ue.AutomationLibrary.finish_loading_before_screenshot()
    if not ue.EditorAssetLibrary.save_loaded_asset(material, False):
        raise RuntimeError("Unable to save " + asset_path)
    params = {
        key: sorted(map(str, getattr(GRAPH, "get_" + key + "_parameter_names")(material)))
        for key in ("scalar", "vector", "texture")
    }
    receipt = {"asset": material.get_path_name(), "shading": str(material.get_editor_property("shading_model")),
               "parameters": params, "size_bytes": package.stat().st_size}
    (project.parent / "saved.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    ue.log("STAFF_LIVE_MIRROR_SAVED " + asset_path)


if __name__ == "__main__":
    build()
