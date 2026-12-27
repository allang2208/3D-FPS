"""Set the final per-instance strengths and re-open the one saved working world for full capture."""
from kit import *
def apply(w,lookup):
    from raking import reflect
    lights=reflect(lookup,.906)
    vals={'Patina_NickelSilver':(.858,.918),'Patina_Burnished':(1.015,.972),'Spun_Brushed':(.964,.898)}
    for tag,(fibre,strength) in vals.items():
        inst=load(out+'/Materials/MI_A27_'+tag)
        for k,val in [('Fibre',fibre),('Alloy',strength)]:L.set_material_instance_scalar_parameter_value(inst,k,val)
        L.update_material_instance(inst);save(inst)
    return dict(responses=vals,lights=lights)
def after_load(w):
    from readback import check
    check(w,base/'pass07')
