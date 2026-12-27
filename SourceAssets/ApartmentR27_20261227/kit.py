from level import *
import runpy,sys
aa=u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
def prop(o,k,d=None):
    try:return o.get_editor_property(k)
    except Exception:return d
def setp(o,**values):
    for k,v in values.items():o.set_editor_property(k,v)
def surface(c,i,m):
    c.get_owner().modify();c.modify();c.set_material(i,m)
def instance(parent,name,params={},vectors={}):
    path=out+'/Materials/'+name
    m=load(path) if E.does_asset_exist(path) else A.create_asset(name,out+'/Materials',u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
    L.set_material_instance_parent(m,parent)
    for k,v in params.items():L.set_material_instance_scalar_parameter_value(m,k,v)
    for k,v in vectors.items():L.set_material_instance_vector_parameter_value(m,k,u.LinearColor(*v,1))
    L.update_material_instance(m);save(m);return m
def startmat(name):
    path=out+'/Materials/'+name
    m=load(path) if E.does_asset_exist(path) else A.create_asset(name,out+'/Materials',u.Material,u.MaterialFactoryNew())
    L.delete_all_material_expressions(m)
    return m
def finish(m):
    err=list(L.recompile_material(m))
    if err:raise RuntimeError((package(m),err))
    save(m);return m
def node(m,t,**kw):
    n=L.create_material_expression(m,getattr(u,'MaterialExpression'+t))
    setp(n,**kw);return n
def wire(a,b,pin,source=''):
    key=lambda t:str(t).replace(' ','').replace('_','').lower()
    actual=next((str(k) for k in L.get_material_expression_input_names(b) if key(k)==key(pin)),pin)
    if not L.connect_material_expressions(a,source,b,actual):raise RuntimeError((pin,[str(k) for k in L.get_material_expression_input_names(b)]))
def scalar(m,x):return node(m,'Constant',r=x)
def param(m,k,x):return node(m,'ScalarParameter',parameter_name=k,default_value=x)
def rgb(m,col):return node(m,'Constant3Vector',constant=u.LinearColor(*col,1))
def custom(m,code,parts,n=3):
    shader=node(m,'Custom',code=code,output_type=getattr(u.CustomMaterialOutputType,'CMOT_FLOAT'+str(n)))
    pins=[]
    for k in parts:
        p=u.CustomInput();setp(p,input_name=k);pins.append(p)
    setp(shader,inputs=pins)
    for k,v in parts.items():wire(v,shader,k)
    return shader
def unlit(m,em):
    b=node(m,'SubstrateUnlitBSDF');wire(em,b,'EmissiveColor');wire(rgb(m,(1,1,1)),b,'TransmittanceColor')
    L.connect_material_property(b,'',u.MaterialProperty.MP_FRONT_MATERIAL)
    L.connect_material_property(em,'',u.MaterialProperty.MP_EMISSIVE_COLOR)
    return finish(m)
