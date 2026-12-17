from pathlib import Path
import sys
import unreal as u
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
from paths import *
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=stage.resolve():raise RuntimeError('Private host required')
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
hm='/Game/Dungeons/HedgeMaze/PlanA41/Materials/'
donors=dict(Stream='/Game/Fluids/RiverPilot20260923/M_RiverPilot',Spring=hm+'MI_HM_A41_Spring',Cup=hm+'MI_HM_A41_Cloister',Jets=hm+'M_HM_A41_Jets',Stone=hm+'M_HM_A41_Tideline',Drift=hm+'M_HM_A41_Autumn')
def graph(m):
    return {n.get_name():dict(tag=textprop(n),code=textprop(n,'code'),name=textprop(n,'parameter_name'),pins=[str(x.get_editor_property('input_name')) for x in n.get_editor_property('inputs')] if isinstance(n,u.MaterialExpressionCustom) else [],deps=[k.get_name() if k else '' for k in L.get_inputs_for_material_expression(m,n)]) for n in nodes(m)}
