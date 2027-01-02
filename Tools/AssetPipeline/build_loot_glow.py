"""Build both LootFX candidates in a fresh content-only UE 5.8 commandlet project."""
import json
import os
from pathlib import Path
import runpy
import sys
import unreal

ROOT = Path(__file__).resolve().parents[2]
PROJECT = next(p for p in (ROOT, *ROOT.parents) if (p / "FPSGAME.uproject").is_file())
sys.path.insert(0, str(PROJECT / "Tools/Build"))
from ue_python_queue import require_ue_ticket

require_ue_ticket(__file__, writes=True)


def require(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def empty_content(directory):
    for item in directory.rglob("*"):
        if item.lstat().st_file_attributes & 1024 or not item.is_dir():
            return False
    return True


host = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve()
content = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())).resolve()
require(host.is_relative_to(PROJECT / "Work") and host != PROJECT / "Work"
        and content == host / "Content" and empty_content(content)
        and (host / "LootGlow.uproject").is_file()
        and "-run=pythonscript" in unreal.SystemLibrary.get_command_line().lower(),
        "Use Invoke-Rebuild.ps1 with a new isolated host")
record = host / "LootGlow.saved.json"
require(not record.exists(), "This host is already in use")
spec = runpy.run_path(str(ROOT / "Tools/AssetHygiene/SourceConsolidation/LootGlow/edition.py"))
marker = json.loads((host / "LootGlow.json").read_bytes())
require(marker == dict(root=ROOT.as_posix(), inputs=spec["inputs"]()), "Changed source edition")
graph, programs = spec["recipes"]()
folder = graph["folder"]
lib = unreal.MaterialEditingLibrary
library = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
require(hasattr(library, "save_loaded_assets"), "Missing batch save API")
for key in programs:
    require(not library.does_asset_exist(folder + "/" + key), "Existing candidate " + key)


def build(name, code):
    m = tools.create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())
    require(m and m.get_path_name() == folder + "/" + name + "." + name, name)
    m.set_editor_property('blend_mode',unreal.BlendMode.BLEND_ADDITIVE)
    m.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property('two_sided',True)
    m.set_editor_property('disable_depth_test',False)
    uv=lib.create_material_expression(m,unreal.MaterialExpressionTextureCoordinate)
    time=lib.create_material_expression(m,unreal.MaterialExpressionTime)
    custom=lib.create_material_expression(m,unreal.MaterialExpressionCustom)
    custom.set_editor_property('code',code)
    custom.set_editor_property('output_type',unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    inputs=[]
    for n in ['UV','Time']:
        i=unreal.CustomInput()
        i.set_editor_property('input_name',n)
        inputs.append(i)
    custom.set_editor_property('inputs',inputs)
    require(lib.connect_material_expressions(uv,'',custom,'UV'), "Cannot connect " + name)
    require(lib.connect_material_expressions(time,'',custom,'Time'), "Cannot connect " + name)
    color=lib.create_material_expression(m,unreal.MaterialExpressionVectorParameter)
    color.set_editor_property('parameter_name','LootColor')
    color.set_editor_property('default_value',unreal.LinearColor(*graph["LootColor"]))
    power=lib.create_material_expression(m,unreal.MaterialExpressionScalarParameter)
    power.set_editor_property('parameter_name','Intensity')
    power.set_editor_property('default_value',graph['Intensity'])
    mul=lib.create_material_expression(m,unreal.MaterialExpressionMultiply)
    require(lib.connect_material_expressions(color,'',mul,'A'), "Cannot connect " + name)
    require(lib.connect_material_expressions(power,'',mul,'B'), "Cannot connect " + name)
    inverse=lib.create_material_expression(m,unreal.MaterialExpressionEyeAdaptationInverse)
    inverse_inputs=lib.get_material_expression_input_names(inverse)
    require(lib.connect_material_expressions(mul,'',inverse,str(inverse_inputs[0])), "Cannot connect " + name)
    require(lib.connect_material_property(inverse,'',unreal.MaterialProperty.MP_EMISSIVE_COLOR), "Cannot connect " + name)
    fade=lib.create_material_expression(m,unreal.MaterialExpressionDepthFade)
    fade.set_editor_property('fade_distance_default',graph['fadeDistance'])
    require(lib.connect_material_expressions(custom,'',fade,'Opacity'), "Cannot connect " + name)
    require(lib.connect_material_property(fade,'',unreal.MaterialProperty.MP_OPACITY), "Cannot connect " + name)
    lib.recompile_material(m)
    require(m.get_editor_property("blend_mode") == unreal.BlendMode.BLEND_ADDITIVE
            and m.get_editor_property("shading_model") == unreal.MaterialShadingModel.MSM_UNLIT
            and m.get_editor_property("two_sided") and not m.get_editor_property("disable_depth_test")
            and str(custom.get_editor_property("code")) == code, "Graph mismatch " + name)
    return m


pair = {name: build(name, code) for name, code in programs.items()}
require(tuple(pair) == spec["TARGETS"] and spec["inputs"]() == marker["inputs"], "Inputs changed")
require(empty_content(content), "Unexpected disk contents during authoring")
require(library.save_loaded_assets(list(pair.values()), False), "Incomplete isolated save")
saved = {name: spec["signature"](content / "Items/LootFX" / (name + ".uasset"), programs[name])
         for name in pair}
with record.open("x", encoding="utf8") as output:
    json.dump(dict(ticket=os.environ["FPSGAME_QUEUE_BATCH"], saved=saved,
                   livePublished=False, inputs=marker["inputs"]), output, indent=2)
unreal.log("LootGlow pair saved in isolated host")
