from kit import *
def grade(lookup,contrast=.94,shadow=.052):
    pp=lookup.get('A23_InteriorRange')
    if not pp:
        pp=aa.spawn_actor_from_class(u.PostProcessVolume,u.Vector(1313,-1180,190))
        pp.set_actor_label('A23_InteriorRange');pp.set_folder_path('Apartment/R23/Lighting')
    pp.modify();setp(pp,unbound=True,priority=58.,blend_weight=1.,enabled=True)
    s=prop(pp,'settings')
    # Grade only the map. Camera transform, exposure compensation, EV and time are not overridden.
    params={'local_exposure_shadow_contrast_scale':.67,'local_exposure_highlight_contrast_scale':.79,
        'color_contrast':u.Vector4(1.,1.,1.,contrast),'color_saturation':u.Vector4(1.,1.,1.,.92),
        'color_offset_shadows':u.Vector4(.003,.004,.007,shadow*.051),
        'color_gamma_shadows':u.Vector4(1.,1.,1.,1.08),'film_toe':.475,'film_shoulder':.31,
        'bloom_intensity':.38,'vignette_intensity':.22}
    for k,v in params.items():
        s.set_editor_property('override_'+k,True)
        s.set_editor_property(k,v)
    pp.set_editor_property('settings',s)
def cable_data(lookup):
    records={}
    for label,a in lookup.items():
        if not isinstance(a,u.CableActor):continue
        c=a.cable_component
        endpoint=c.get_attached_component()
        p=c.get_world_location()
        q=(endpoint or c).get_world_transform().transform_location(prop(c,'end_location'))
        pts=c.get_cable_particle_locations()
        records[label]=dict(source=list(p.to_tuple()),end=list(q.to_tuple()),anchor=endpoint.get_owner().get_actor_label() if endpoint else None,
            span=(q-p).length(),expected=prop(c,'cable_length'),actual=[list(pts[j].to_tuple()) for j in (0,-1)] if len(pts) else [])
    return records
def gain(lookup,ls,targets):
    for b in ls:
        a=b.get_editor_property('actor')
        k=a.get_actor_label()
        if k not in targets:continue
        c=a.get_component_by_class(u.LightComponent);a.modify();c.modify()
        power=b.get_editor_property('base_intensity')*targets[k]
        setp(b,base_intensity=float(power));c.set_intensity(power)
def suit(lookup):
    ls=lights(lookup)
    gain(lookup,ls,{'AP_Light_Living':1.2,'AP_Light_Bed2':1.19,'AP_Light_Bed3':1.25,'AP_Light_Master':1.08,'AP_Light_Foyer':1.16,'AP_Light_Laundry':1.4,
        'AP_Light_BathV5_11.65':1.21,'AP_Light_BathV5_14.35':1.16,'AP_Light_Corridor':.78,'AP_Light_Corridor_East':.74,'AP_Light_Corridor_West':.74,
        'A23_Light_Console':1.9,'A23_Light_Vanity':1.83,'A23_Light_Study':1.25,'A23_Light_Sofa':1.38,
        'A23_Light_Worktop':1.17,'A23_Light_DeskB':1.64,'A23_Light_Window':1.3,
        'A23_Light_KitchenTop':1.45,'A23_Light_Head':.65,'A23_Light_Bed2':.75})
    for b in ls:
        a=b.get_editor_property('actor');name=a.get_actor_label()
        if name.startswith('A23_Bounce_'):
            c=a.get_component_by_class(u.PointLightComponent);c.modify()
            setp(b,night_factor=.93,day_factor=.66)
            setp(c,attenuation_radius=min(1150.,prop(c,'attenuation_radius')*1.24),inverse_exposure_blend=.72)
        if name.startswith('AP_Light_') and any(s in name for s in ['Service','Laundry','Balcony','Landing','Corridor_East','Corridor_West']):
            a.modify();c=a.get_component_by_class(u.RectLightComponent);c.modify();c.set_cast_shadows(False)
    # Grazing lights for the real lintel & built-in surrounds: no shadow atlas allocation.
    for k,ref,p,ang,size,lm,rad,temp,fixture in [
      ('Curtain','Living',(1370,-374,306),(-27,90,0),(640,55),510,583,4600,'LivingReveal'),
      ('Upper','Living',(1430,-170,348),(35,-90,0),(903,88),440,624,4000,'Cove_Living'),
      ('SofaBack','Living',(1090,-860,250),(-36,75,0),(321,40),308,512,4000,'Cove_Living'),
      ('EntryCab','Foyer',(1915,-1746,196),(-34,0,0),(237,22),149,266,3700,'FoyerReveal'),
      ('GymDetail','Gym_-1.8_14.15',(-192,-1946,143),(-16,-129,0),(196,44),199,330,5400,'GymReveal'),
      ('OfficeScreen','Master',(186,-457,206),(-49,180,0),(186,24),112,206,4520,'OfficeReveal')]:
        rect(lookup,ls,'A23_Light_'+k,'AP_Light_'+ref,p,ang,size,lm,rad,temp,[lookup['A23_'+fixture]],False,.11)
    commit_lights(lookup,ls)
    return len(ls)
