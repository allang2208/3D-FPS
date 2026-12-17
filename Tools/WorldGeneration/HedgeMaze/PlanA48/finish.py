# Update only the leaf and backing surface programs. Keep the original geometry and LOD builds.
import unreal as u
from pathlib import Path
exec((Path(__file__).parent/'common.py').read_text(encoding='utf8'))
for name,shader in [('LivingLeaf','spray'),('ContinuousYew','relief')]:
    path=out+'/Materials/M_HM_A48_'+name
    clean(path)
    m=must(path)
    custom=ed.get_material_property_input_node(m,u.MaterialProperty.MP_BASE_COLOR)
    if not isinstance(custom,u.MaterialExpressionCustom):raise RuntimeError('Unexpected graph')
    m.modify();custom.modify()
    custom.set_editor_property('code',(recipe/(shader+'.ush')).read_text(encoding='utf8'))
    error=ed.recompile_material(m)
    if error:raise RuntimeError(str(error))
    save(m)
    print('HM48 UPDATED',name,flush=True)
