from pathlib import Path
import unreal as u
exec((Path(__file__).parent/'common.py').read_text(encoding='utf8'))
path=hm+'/PlanA28/Materials/M_HM_A28_DryLeaf'
rel='Content/'+path[6:]+'.uasset'
disk=root/rel
if not disk.resolve().is_relative_to(root.resolve()):raise RuntimeError('Expected a private material copy')
clean(path)
m=must(path)
node=ed.get_material_property_input_node(m,u.MaterialProperty.MP_BASE_COLOR)
if not isinstance(node,u.MaterialExpressionCustom):raise RuntimeError('Not the pile shader')
old=node.get_editor_property('code').replace('\r','').strip()
code=(recipe/'autumn.ush').read_text(encoding='utf8').strip()
before=(recipe.parent/'PlanA34/autumn.ush').read_text(encoding='utf8').strip()
if old!=before and old!=code:raise RuntimeError('Pile recipe has changed. Merge the active shader before publishing.')
if old!=code:
    m.modify();node.modify();node.set_editor_property('code',code)
    errors=ed.recompile_material(m)
    if errors:raise RuntimeError(str(errors))
    save(m)
receipt('materials',{path:dict(sha256=hashlib.sha256(disk.read_bytes()).hexdigest(),
    shader=hashlib.sha256(code.encode()).hexdigest(),palette='PlanA41/autumn.ush',previous='PlanA34/autumn.ush')})
print('HM43 SAVED',path,flush=True)
