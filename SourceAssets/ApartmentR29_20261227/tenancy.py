"""Repair the SC09 actor's section bindings without editing its Blueprint class or the CitySample library."""
from kit import *
from glazing import copy
def shopglass(data):
    ref=next((k,v) for k,v in data['materials'].items()if v['root'].endswith('/M_Window'))
    src=load(ref[1]['root']);model=copy(src,'M_A29_RetailGlass')
    if 'NightLimit' not in [str(t)for t in L.get_scalar_parameter_names(model)]:
        model.modify()
        em=L.get_material_property_input_node(model,u.MaterialProperty.MP_EMISSIVE_COLOR)
        if not em:raise RuntimeError('Missing glass output')
        expr=custom(model,"""float high=max(.001,max(Window.r,max(Window.g,Window.b)));
            float night=1.-smoothstep(.47,1.59,Adapt);
            float3 tint=lerp(Window.rgb/high,float3(1.,.71,.456),.121);
            float intensity=(high/(high+.385))*(.61+.39*saturate(high*.154));
            return tint*intensity*night*Limit*pow(clamp(Adapt,.004,.217),.866);""",
            {'Window':em,'Adapt':node(model,'EyeAdaptationInverse'),'Limit':param(model,'NightLimit',.382)})
        L.connect_material_property(expr,'',u.MaterialProperty.MP_EMISSIVE_COLOR)
        finish(model)
    instances=[]
    # The inherited texture, scalar and vector tables are identical for the 25 glass slots.
    for j,(off,level,temp) in enumerate([(.39,.65,3100.),(.58,.412,4020.),(.673,.34,4790.)]):
        mi=copy(load(ref[0]),'MI_A29_Retail_'+str(j))
        L.set_material_instance_parent(mi,model)
        for p,f in ref[1]['tex'].items():
            if f:L.set_material_instance_texture_parameter_value(mi,p,load(f))
        for p,rgba in ref[1]['vector'].items():
            L.set_material_instance_vector_parameter_value(mi,p,u.LinearColor(*rgba))
        params=dict(ref[1]['scalar'],AmountOff=off,NightLimit=level,CustomRoomTemp=temp,Steps=24.,SimplifyDistance=66.,Exposure=1.05,BlindsBrightness=.81)
        for p,v in params.items():L.set_material_instance_scalar_parameter_value(mi,p,float(v))
        L.update_material_instance(mi);save(mi)
        instances.append(mi)
    return instances
def tune(lookup):
    actor=lookup['SC09_ThreeBuildings']
    data=read(base/'corner.json')
    items=shopglass(data)
    changes=[]
    for name,row in data['slots'].items():
        for i,key in enumerate(row['effective']):
            m=None
            if key.endswith('/WorldGridMaterial')and row['slot_names'][i]=='default_material':
                m=load(row['effective'][0])
            elif data['materials'].get(key,{}).get('root','').endswith('/M_Window'):
                j=0 if '_L01' in key or '_L1_'in key else (1 if int(name[-2:])%4 else 2)
                m=items[j]
            if not m:continue
            c=next(x for x in actor.get_components_by_class(u.StaticMeshComponent)if x.get_name()==name)
            surface(c,i,m)
            changes.append([compid(actor,c),i,key,package(m)])
    if len(changes)!=28:raise RuntimeError('Window bindings '+str(len(changes)))
    return changes
def shade(lookup):
    updated=[]
    for end in ('09','10'):
        actor=lookup['SC09_Context_NB28_Cell_'+end]
        for name in ('plant_TreeA','plant_TreeB'):
            c=next(v for v in actor.get_components_by_class(u.InstancedStaticMeshComponent)if v.get_name()==name)
            actor.modify();c.modify()
            c.set_cast_shadow(True)
            updated.append(compid(actor,c))
    return updated
