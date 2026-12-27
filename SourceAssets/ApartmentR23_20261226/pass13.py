"""Lit rock with a restrained atmospheric contribution. No inverse-eye or sun-direction colour compensation."""
from harbor import *
from pass12 import align_water
def land():
    m=startmat('M_A23_LittoralStone')
    src=load(out+'/Materials/M_A23_SoundRidges')
    source=next(prop(n,'code') for n in L.get_material_expressions(src) if isinstance(n,u.MaterialExpressionCustom) and 'struct Hills' in prop(n,'code'))
    # Use the same landform, ridges and erosion mask in a fully lit rock surface.
    code=source.split('float day=')[0]+'return hillside;'
    color=custom(m,code,{'P':node(m,'WorldPosition'),'N':node(m,'PixelNormalWS'),'Back':param(m,'Back',0.)})
    mist=custom(m,'return Rock*float3(.0059,.0069,.0084);',{'Rock':color})
    b=node(m,'SubstrateShadingModels',shading_model_override=u.MaterialShadingModel.MSM_DEFAULT_LIT)
    for v,pin,tag in [(color,'BaseColor','BASE_COLOR'),(scalar(m,.94),'Roughness','ROUGHNESS'),(scalar(m,0.),'Metallic','METALLIC'),(mist,'EmissiveColor','EMISSIVE_COLOR')]:
        wire(v,b,pin)
        L.connect_material_property(v,'',getattr(u.MaterialProperty,'MP_'+tag))
    L.connect_material_property(b,'',u.MaterialProperty.MP_FRONT_MATERIAL)
    finish(m)
    for key,value in [('StoneNear',0.),('StoneFar',1.)]:instance(m,'MI_A23_'+key,{'Back':value})
def apply(w,lookup):
    if read(base/'pass12/checked.json')['sha']!=sha(host/scene) or 'L_window' not in read(reviews/'pass12/shots.json'):raise RuntimeError('Missing rejected trial')
    land()
    for k,n in enumerate(['StoneNear','StoneFar']):
        a=lookup['A23_Harbor_Ridge'+str(k)]
        surface(a.static_mesh_component,0,material(n))
        move(a,scale=(1.,1.,.71))
    write(base/'pass13/tailored.json',read(base/'pass10/tailored.json'))
    ref=bake(w,lookup,'F')
    align_water(lookup,'F')
    return dict(reflection=ref)
def after_load(w):
    from readback import check
    check(w,base/'pass13')
