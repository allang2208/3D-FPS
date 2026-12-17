from pathlib import Path
import unreal as u
exec((Path(__file__).parent/"common.py").read_text(encoding="utf8"))
# Follow the actual base-colour node from a fresh commandlet process.
saved=json.loads((batch/'materials.json').read_text())
out={}
for path,item in saved.items():
    m=must(path)
    c=ed.get_material_property_input_node(m,u.MaterialProperty.MP_BASE_COLOR)
    code=c.get_editor_property('code').replace('\r','').strip()
    if hashlib.sha256(code.encode()).hexdigest()!=item['shader']:raise RuntimeError('Shader mismatch '+path)
    incoming=ed.get_inputs_for_material_expression(m,c)
    names=[e.get_class().get_name() for e in incoming if e]
    if 'LocalCm' in code and 'MaterialExpressionTransformPosition' not in names:raise RuntimeError('Missing local coordinate '+path+' '+str(names))
    stats=ed.get_statistics(m)
    out[path]={'nodes':names,'pixel':int(stats.num_pixel_shader_instructions),'samplers':int(stats.num_samplers),'sha256':item['sha256']}
    print('HM34',m.get_name(),'inputs',len(names),'PS',out[path]['pixel'],'samplers',out[path]['samplers'])
receipt('readback',out)
