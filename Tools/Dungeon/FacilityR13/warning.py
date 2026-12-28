"""Reconnect M08's two disconnected mask inputs. No shader changes or reimport."""
from pathlib import Path
import sys,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
from stage import *
import unreal as u
proj=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
if proj!=host.resolve() or not (proj/mt).resolve().is_relative_to(proj):raise RuntimeError('Wrong host')
save=os.environ['R13_MODE']=='repair'
L=u.MaterialEditingLibrary
path='/Game/'+mt.with_suffix('').relative_to('Content').as_posix()
mat=u.load_asset(path)
nodes=list(L.get_material_expressions(mat))
custom,=[n for n in nodes if isinstance(n,u.MaterialExpressionCustom)]
masks=[n for n in nodes if isinstance(n,u.MaterialExpressionComponentMask)]
def inputs(n):
    return [x.get_name() if x else '' for x in L.get_inputs_for_material_expression(mat,n)]
def data():
    return {''.join(s for s in 'rgba' if m.get_editor_property(s)):inputs(m) for m in masks}
def settings():
    return dict(shader=custom.get_editor_property('code'),output=str(custom.get_editor_property('output_type')),
                bindings=inputs(custom),pins=[str(i.get_editor_property('input_name')) for i in custom.get_editor_property('inputs')],
                parameters={str(n.get_editor_property('parameter_name')):[n.get_editor_property(k) for k in
                  ('primitive_data_index','use_custom_primitive_data','default_value')] for n in nodes if isinstance(n,u.MaterialExpressionScalarParameter)},
                mode=str(mat.get_editor_property('blend_mode')),shading=str(mat.get_editor_property('shading_model')),
                two_sided=mat.get_editor_property('two_sided'),depth_off=mat.get_editor_property('disable_depth_test'))
before=data()
props=settings()
print('R13 warning',before,props['pins'],props['bindings'],props['parameters'])
if len(masks)!=2 or set(before)!={'rgb','a'} or len(props['bindings'])!=5 or not all(props['bindings']):raise ValueError('Unexpected graph')
if save:
    if sha(host/mt)!=sha(batch/'Before'/mt):raise RuntimeError('Material changed since staging')
    mat.modify()
    for m in masks:
        if any(inputs(m)) and inputs(m)!=[custom.get_name()]:raise RuntimeError('New wiring')
        m.modify()
        if not L.connect_material_expressions(custom,'',m,''):raise RuntimeError('Cannot connect RGBA')
    errors=L.recompile_material(mat)
    if errors:raise RuntimeError(str(errors))
    if not u.EditorAssetLibrary.save_loaded_asset(mat,False):raise RuntimeError('Save failed')
elif props!=read(batch/'repair.json')['settings']:raise RuntimeError('Presentation drift')
if data()!={'rgb':[custom.get_name()],'a':[custom.get_name()]} or props!=settings():raise RuntimeError('Invalid wiring')
label=os.environ.get('R13_LABEL','Read1')
out='repair.json' if save else 'reload.json' if label=='Read1' else label+'.json'
write(batch/out,dict(path=path,settings=props,before=before,after=data(),sha=sha(host/mt)))
print('R13 verified',os.environ['R13_MODE'],data(),sha(host/mt))
