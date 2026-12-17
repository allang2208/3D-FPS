from pathlib import Path
import unreal as u
exec((Path(__file__).parent/"common.py").read_text(encoding="utf8"))
exec((recipe.parent/"PlanA20/lib.py").read_text(encoding="utf8"))
from hashlib import sha256
mp=u.MaterialProperty
typ=u.CustomMaterialOutputType
shared=(recipe/'stone.ush').read_text(encoding='utf8')+'\n'
refs=json.loads((batch/"references.json").read_text())
report={}
def owned(path):
    clean(path)
    return owned_path(path)
def persist(obj,description):
    path=obj.get_path_name().split('.')[0]
    p=owned_path(path)
    save(obj)
    report[path]=dict(source=description,sha256=sha256(p.read_bytes()).hexdigest())
    print('HM33 saved',path,flush=True)
def owned_path(path):
    p=root/('Content/'+path[6:]+'.uasset')
    if not p.resolve().is_relative_to(root.resolve()):raise RuntimeError('Shared file '+str(p))
    return p
def compile_mat(m,desc):
    errors=ed.recompile_material(m)
    if errors:raise RuntimeError(str(errors))
    persist(m,desc)
for rel,source in [('PlanA28/Materials/M_HM_A28_DryLeaf','autumn.ush'),
                   ('PlanA32/Materials/M_HM_A32_Pavilion','pavilion.ush'),
                   ('PlanA32/Materials/M_HM_A32_CourtVotives','votives.ush')]:
    path=hm+'/'+rel
    p=owned(path)
    m=must(path)
    c=ed.get_material_property_input_node(m,mp.MP_BASE_COLOR)
    prior=(batch/'Inputs'/source).read_text(encoding='utf8').strip()
    fresh=(shared if source=='pavilion.ush' else '')+(recipe/source).read_text(encoding='utf8').strip()
    if c.get_editor_property("code").replace('\r','').strip() not in [prior,fresh]:raise RuntimeError("Material changed: "+path)
    m.modify()
    c.modify()
    c.set_editor_property("code",fresh)
    compile_mat(m,source)
# Local derivative of the original Meshy master preserves the original normal, AO, metallic,
# UV scale and existing mask graph. Only the court's two referenced instances opt in.
lib.make_directory(garden)
path=garden+'/M_HM_A33_CourtStone'
p=owned(path)
old=hm+'/Materials/M_HM_T1_OssuaryMeshyMaster'
if lib.does_asset_exist(path):
    m=must(path)
    node=ed.get_material_property_input_node(m,mp.MP_BASE_COLOR)
    if not isinstance(node,u.MaterialExpressionCustom):raise RuntimeError('Unexpected local material')
    m.modify()
    node.modify()
else:
    m=lib.duplicate_asset(old,path)
    if not m:raise RuntimeError(old)
    m.modify()
    col=ed.get_material_property_input_node(m,mp.MP_BASE_COLOR)
    rough=ed.get_material_property_input_node(m,mp.MP_ROUGHNESS)
    node=expression(m,u.MaterialExpressionCustom,120,-280,output_type=typ.CMOT_FLOAT3)
    q=u.CustomOutput()
    q.set_editor_property("output_name","OutRough")
    q.set_editor_property("output_type",typ.CMOT_FLOAT1)
    node.set_editor_property("additional_outputs",[q])
    connect_inputs(node,dict(Paint=col,OldR=rough,Wet=wetness(m)))
    if not ed.connect_material_property(node,"return",mp.MP_BASE_COLOR):raise RuntimeError("Stone colour input")
    if not ed.connect_material_property(node,"OutRough",mp.MP_ROUGHNESS):raise RuntimeError("Roughness input")
node.set_editor_property("code",shared+"""
float rain33=saturate(Wet);
OutRough=clamp(OldR-.31*rain33,.29,.94);
return Limestone33.grade(Paint.rgb,rain33);
""")
compile_mat(m,'stone.ush')
for key,d in refs["maze"].items():
    name=d['asset'].split('.')[0]
    p=owned(name)
    mi=must(name)
    if mi.get_base_material().get_path_name().split('.')[0] not in (old,path):raise RuntimeError("Changed parent "+name)
    textures={k:ed.get_material_instance_texture_parameter_value(mi,k) for k in ['BaseColorTex','NormalTex','ORMTex','EmissiveTex']}
    mi.modify()
    ed.set_material_instance_parent(mi,m)
    for k,t in textures.items():
        if t:ed.set_material_instance_texture_parameter_value(mi,k,t)
    for k,val in [('AlbedoMult',d['AlbedoMult']),('RoughnessMin',.41),('RoughnessMax',.90),('EmissiveStrength',0.)]:
        ed.set_material_instance_scalar_parameter_value(mi,k,val)
    ed.set_material_instance_vector_parameter_value(mi,'Tint',u.LinearColor(1.18,1.,.835,1.))
    ed.update_material_instance(mi)
    persist(mi,'stone.ush')
receipt('materials',report)
