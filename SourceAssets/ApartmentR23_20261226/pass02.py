from kit import *
def bounce(lookup,ls,k,source,pos,power,radius,color):
    ref=next(b for b in ls if b.get_editor_property('actor').get_actor_label()=='AP_Light_'+source)
    a=aa.spawn_actor_from_class(u.PointLight,u.Vector(*pos));a.set_actor_label('A23_Bounce_'+k)
    a.set_folder_path('Apartment/R23/Bounce')
    c=a.get_component_by_class(u.PointLightComponent)
    c.set_mobility(u.ComponentMobility.MOVABLE)
    setp(c,use_inverse_squared_falloff=False,intensity_units=u.LightUnits.UNITLESS,light_falloff_exponent=5.5,
        attenuation_radius=float(radius),source_radius=91.,soft_source_radius=117.,inverse_exposure_blend=.78,specular_scale=.09,
        max_draw_distance=1975.,max_distance_fade_range=395.,cast_shadows=False,volumetric_scattering_intensity=0.,indirect_lighting_intensity=.55)
    c.set_light_color(u.LinearColor(*color,1));c.set_intensity(power)
    binding=u.ApartmentLightBinding()
    setp(binding,actor=a,base_intensity=float(power),day_factor=1.,night_factor=.58,room_index=ref.get_editor_property('room_index'),fixtures=list(ref.get_editor_property('fixtures')))
    ls.append(binding)
def apply(w,lookup):
    for k,row in read(base/'ShellB/meshes.json').items():
        attach(lookup,k,import_part('ShellB',k,row))
    ls=lights(lookup)
    updates={}
    for b in ls:
        a=b.get_editor_property('actor');n=a.get_actor_label()
        if not (n.startswith('AP_Light_') or n.startswith('A23_Light_')):continue
        c=a.get_component_by_class(u.RectLightComponent)
        k=n.split('_Light_')[-1].split('_')[0]
        p=b.get_editor_property('base_intensity')
        f={'Living':1.33,'Master':1.68,'Bed2':1.66,'Bed3':1.93,'Dining':1.18,'Kitchen':1.97,'Window':1.88,'Foyer':1.17,'Balcony':1.22,'Worktop':.83,'BathV5':.82,'Gym':.82,'Study':.62,'Media':.43,'Training':.79,'Landing':1.2}.get(k,1.)
        a.modify();c.modify()
        c.set_intensity(p*f);setp(b,base_intensity=p*f)
        if k in ('Bed2','Bed3','Kitchen','Master','Living') and n.startswith('AP_'):setp(c,temperature=5820.,source_height=91.)
        if k=='Window':
            move(a,(1418,-109,303),rot=(-15,-90,0))
            setp(c,source_height=174.,temperature=11500.)
        updates[n]=round(p*f,2)
    for spec in [
        ('Return','Living',(1038,-529,233),3.15,874,(.59,.76,1.)),
        ('Media','Living',(1812,-448,199),2.65,845,(.65,.79,1.)),
        ('North','Bed2',(2547,-518,198),2.85,793,(.58,.74,1.)),
        ('South','Bed3',(2611,-1531,186),3.15,842,(.54,.72,1.)),
        ('Study','Master',(368,-467,191),2.48,777,(.49,.76,1.)),
        ('Kitchen','Kitchen',(1295,-1708,195),2.46,614,(.76,.88,1.)),
        ('Entry','Foyer',(1849,-1790,166),1.68,517,(.67,.82,1.)),
        ('Gym','Gym_1.65_14.25',(76,-1870,187),1.67,834,(.52,.76,1.))]:
        bounce(lookup,ls,*spec)
    # Concealed shelf source directs a soft wash into the cabinet faces.
    rect(lookup,ls,'A23_Light_KitchenTop','AP_Light_Kitchen',(1330,-1878,308),(-37,-90,0),(365,22),137,254,4800,[lookup['A23_KitchenReveal']],False,.03)
    rect(lookup,ls,'A23_Light_Console','AP_Light_Living',(1955,-406,106),(-29,0,0),(388,20),85,216,3470,[lookup['A23_LivingReveal']],False,.04)
    rect(lookup,ls,'A23_Light_Sofa','AP_Light_Living',(847,-530,271),(-28,0,0),(364,54),354,442,4200,[lookup['A23_Cove_Living']],False,.08)
    commit_lights(lookup,ls)
    return dict(lights=len(ls),power=updates)
