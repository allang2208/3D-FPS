from pathlib import Path
import sys
import unreal as u
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
from paths import *
sys.path.insert(0,str(project/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=stage.resolve():raise RuntimeError('Private host required')
if (stage/'Content/Fluids/GardenWeather').resolve()!=stage/'Content/Fluids/GardenWeather':raise RuntimeError('Linked output')
L=u.MaterialEditingLibrary
E=u.EditorAssetLibrary
mp=u.MaterialProperty
def must(path):
    obj=u.load_asset(path)
    if not obj:raise RuntimeError(path)
    return obj
def textprop(n,p='desc'):
    try:return str(n.get_editor_property(p))
    except:return ''
def nodes(m):return list(L.get_material_expressions(m))
def graph(m):
    return {n.get_name():dict(tag=textprop(n),code=textprop(n,'code'),name=textprop(n,'parameter_name'),pins=[str(x.get_editor_property('input_name')) for x in n.get_editor_property('inputs')] if isinstance(n,u.MaterialExpressionCustom) else [],deps=[k.get_name() if k else '' for k in L.get_inputs_for_material_expression(m,n)]) for n in nodes(m)}
