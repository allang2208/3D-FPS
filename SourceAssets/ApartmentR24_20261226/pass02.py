from marine import *
def mist(lookup,rows):
    placed=[]
    for j,(x,y,z,radius,density,height,fall,glow) in enumerate(rows):
        label='A24_Mist_'+str(j)
        a=lookup.get(label)
        if not a:
            a=aa.spawn_actor_from_class(u.LocalFogVolume,u.Vector(x*100,y*100,z*100))
            a.set_actor_label(label);a.set_folder_path('Apartment/R24/Harbor');lookup[label]=a
        c=a.root_component
        a.modify();c.modify()
        a.set_actor_scale3d(u.Vector(*([radius/5.]*3)))
        setp(c,radial_fog_extinction=density,height_fog_extinction=height,height_fog_falloff=fall,height_fog_offset=0.,
            fog_albedo=u.LinearColor(.18,.228,.292,1.),fog_emissive=u.LinearColor(glow*.55,glow*.72,glow,1.),fog_phase_g=.19)
        placed.append([label,list(a.get_actor_scale3d().to_tuple())])
    return placed
banks=[(-630,1620,40,880,.35,.27,6.8,.00185),(321,1675,88,928,.41,.29,7.7,.00214),(1290,1418,55,829,.37,.27,6.4,.0023),
       (230,919,-68,550,.067,.108,9.,.00128)]
def apply(w,lookup):
    return dict(water=ocean(lookup,'B',.00149,.0125,source='Wind.hlsl'),fog=mist(lookup,banks))
