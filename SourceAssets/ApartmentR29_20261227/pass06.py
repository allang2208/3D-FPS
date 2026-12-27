from kit import *
def apply(w,lookup):
    # The five SC09 sconce groups previously inherited a saturated white light source.
    a=lookup['SC09_ThreeBuildings']
    c=next(q for q in a.get_components_by_class(u.InstancedStaticMeshComponent) if q.get_name()=='Facade_004')
    before=get_mats(c)
    if not before[0].endswith('MI_BLDG_Prop_Lamp_Wall_A01'):raise RuntimeError(before)
    m=startmat('M_A29_HoodedLamp')
    setp(m,used_with_instanced_static_meshes=True,used_with_nanite=True)
    n=node(m,'PixelNormalWS')
    c0=custom(m,'return lerp(float3(.063,.059,.054),float3(.51,.421,.23),smoothstep(.13,.49,-N.z));',{'N':n})
    bright=custom(m,"""float cover=.11+.89*smoothstep(-.344,.527,-N.z);
        float night=1.-smoothstep(.51,2.,EV);
        return float3(1.,.57,.244)*night*cover*clamp(EV,.006,.176)*1.8;""",{'N':n,'EV':node(m,'EyeAdaptationInverse')})
    slab=node(m,'SubstrateShadingModels',shading_model_override=u.MaterialShadingModel.MSM_DEFAULT_LIT)
    for val,pin,tag in [(c0,'BaseColor','BASE_COLOR'),(scalar(m,.403),'Roughness','ROUGHNESS'),(scalar(m,.412),'Metallic','METALLIC'),(bright,'EmissiveColor','EMISSIVE_COLOR')]:
        wire(val,slab,pin);L.connect_material_property(val,'',getattr(u.MaterialProperty,'MP_'+tag))
    L.connect_material_property(slab,'',u.MaterialProperty.MP_FRONT_MATERIAL)
    finish(m)
    surface(c,0,m)
    changes={}
    for q in a.get_components_by_class(u.InstancedStaticMeshComponent):
        if not q.static_mesh:continue
        changes[q.get_name()]=dict(mesh=package(q.static_mesh),material=get_mats(q),points=[list(q.get_instance_transform(i,True).translation.to_tuple())for i in range(q.get_instance_count())])
    write(base/'corner_positions.json',changes)
    return dict(origin=before,lamps=package(m))
def after_load(w):
    from measure import survey
    survey(w,base/'pass06/scope.json')
