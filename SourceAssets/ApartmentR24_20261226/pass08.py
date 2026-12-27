from marine import *
def artwork(lookup):
    m=fork(load(out+'/Materials/M_A24_Estuary'),'M_A24_Triptych')
    for n in L.get_material_expressions(m):
        if not isinstance(n,u.MaterialExpressionCustom):continue
        code=prop(n,'code')
        if 'float2 p=UV.xy;' in code:
            setp(n,code=code.replace('float2 p=UV.xy;','float2 p=float2(UV.x,1.-UV.y);').replace('return col*','return .69*col*'))
    finish(m)
    instance(m,'MI_A24_Print')
    materials_by_role(lookup['A24_Triptych'],{'Estuary':'Print'})
def apply(w,lookup):
    from decoration import install
    revised=install(lookup,'Fitted')
    artwork(lookup)
    ls=lights(lookup)
    a=rect(lookup,ls,'A24_ReadingPool','AP_Light_Living',(1829.,-157.,137.1),(-54.,-160.,0.),(30.,28.),136.,203.,2780.,[lookup['A24_Reading']],False,.19)
    setp(a.get_component_by_class(u.LightComponent),max_draw_distance=1350.,max_distance_fade_range=190.,volumetric_scattering_intensity=0.)
    b=rect(lookup,ls,'A24_BedsidePool','AP_Light_Bed3',(2819.,-1986.,93.),(-49.,140.,0.),(18.,17.),49.,119.,2670.,[lookup['A24_Bside']],False,.15)
    setp(b.get_component_by_class(u.LightComponent),max_draw_distance=1030.,max_distance_fade_range=170.,volumetric_scattering_intensity=0.)
    commit_lights(lookup,ls)
    return dict(revised=revised,lights=len(ls))
def after_load(w):
    from readback import check
    check(w,base/'pass08')
