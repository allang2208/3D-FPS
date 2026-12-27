from kit import *
def apply(w,lookup):
    data={};graph={}
    for name,a in lookup.items():
        if name.startswith(('A23_Adapt','A23_Interior','AP7_Atmosphere')) or isinstance(a,u.PostProcessVolume):
            for o in [a]+list(a.get_components_by_class(u.PostProcessComponent)):
                p=prop(o,'settings')
                if p:data[name+' '+o.get_name()]=dict(bounds=[list(v.to_tuple()) for v in a.get_actor_bounds(False)],values={v:str(prop(p,v))for v in ('lumen_final_gather_quality','lumen_reflection_quality','film_grain_intensity','sharpen','color_gamma_shadows','local_exposure_shadow_contrast_scale')},unbound=prop(o,'unbound'))
        lc=a.get_component_by_class(u.LightComponent)
        if lc:
            data[name]=dict(kind=lc.get_class().get_name(),loc=list(lc.get_world_location().to_tuple()),props={k:prop(lc,k) for k in ('source_radius','soft_source_radius','source_length','source_width','source_height','attenuation_radius','cast_shadows','intensity','specular_scale','indirect_lighting_intensity','contact_shadow_length','volumetric_scattering_intensity')})
    for nm in ('Burnished','NickelSilver','Brushed','Lacquer','Folia','Speed'):
        m=load('/Game/Props/ApartmentR26/Materials/M_A26_'+nm)
        graph[nm]=[dict(t=n.get_class().get_name(),code=prop(n,'code'),n=str(prop(n,'parameter_name')),uv=prop(n,'coordinate_index')) for n in L.get_material_expressions(m)]
    write(base/'lighting.json',data);write(base/'surfaces.json',graph)
    return dict(count=len(data))
