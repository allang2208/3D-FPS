from kit import *
def display(c):
    # Final physical screen extents. Address AP13's three native program bands directly.
    m=startmat('M_A23_Panel')
    phase=param(m,'DevicePhase',0.)
    uv=custom(m,'float2 q=saturate(float2((P.y+615.5)/415.,(325.8-P.z)/233.9));float page=fmod(floor(Phase/16.),3.);return float2(q.x,(page*1310.+2.+q.y*1306.)/4096.);',{'P':node(m,'WorldPosition'),'Phase':phase},2)
    atlas=load('/Game/Props/CyberpunkApartmentRebuild20261022/RefinementV13/Textures/T_AP13_BaynetAtlas')
    image=node(m,'TextureSample',texture=atlas,sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR);wire(uv,image,'UVs')
    em=custom(m,'return .002+C.rgb*Power*lerp(.4,3.0,Active);',{'C':image,'Power':param(m,'DevicePower',0.),'Active':param(m,'DeviceActive',0.)})
    unlit(m,em);surface(c,0,m)
def apply(w,lookup):
    diffuser()
    for k,row in read(base/'Shell/meshes.json').items():attach(lookup,k,import_part('Shell',k,row))
    # Support the seating composition. Keep all fitted seat dimensions and anchors native.
    for name in ('AP_Living_TV','AP13_TVDisplay'):
        move(lookup[name],(0,-130.56,36.),(1,.68,.60))
    display(lookup['AP13_TVDisplay'].static_mesh_component)
    move(lookup['AP_Living_CoffeeTable'],(1396,-502.5,4.65),(1.46,1.68,.923))
    for name,loc in [('AP_Living_Tray',(1396,-476,50.75)),('AP_Living_Magazines',(1396,-559,50.75))]:move(lookup[name],loc)
    move(lookup['AP_LivingRug'],(-181,63,0),(1.77,1.70,1.5))
    # Hide the obsolete high ceiling trim behind the dropped ceiling. Fixtures move with the optical centre.
    ls=lights(lookup)
    ztable=dict(Living=435,Master=410,Bed2=411,Bed3=411,Bath2=404,Landing=433,Foyer=433,Kitchen=359,Corridor=411,Service=409,Laundry=409,Gym=404,BathV5=406)
    for b in ls:
        a=b.get_editor_property('actor');label=a.get_actor_label()
        if label.startswith('BP_ReadingLight'):
            c=a.get_component_by_class(u.LightComponent);c.modify()
            intensity=b.get_editor_property('base_intensity')*.61
            setp(b,base_intensity=intensity);c.set_intensity(intensity);continue
        if not label.startswith('AP_Light_'):continue
        suffix=label[9:];category=suffix.split('_')[0]
        c=a.get_component_by_class(u.RectLightComponent);loc=list(a.get_actor_location().to_tuple())
        if category in ('Dining','Balcony'):
            gain=.44 if category=='Dining' else .24
            setp(b,base_intensity=b.get_editor_property('base_intensity')*gain)
            c.modify();c.set_intensity(b.get_editor_property('base_intensity'));setp(c,specular_scale=.08,temperature=4100. if category=='Dining' else 5500.)
            continue
        z=ztable[category]
        new=z-24.
        fixture=lookup['AP12_Fixture_'+suffix.replace('.','p').replace('-','m')]
        move(fixture,(0,0,new-loc[2]))
        room={'BathV5':'Bath','Bath2':'Gym'}.get(category,category)
        gain={'Living':.17,'Master':.21,'Kitchen':.19,'Gym':.31,'Bath2':.29,'BathV5':.185,'Bed2':.245,'Bed3':.245,'Corridor':.21}.get(category,.28)
        old=b.get_editor_property('base_intensity')
        c.modify();a.modify();c.set_mobility(u.ComponentMobility.MOVABLE)
        c.set_world_location(u.Vector(loc[0],loc[1],new),False,False)
        setp(c,source_height=68.,temperature=5000. if category not in ['Bed2','Bed3'] else 4480.,specular_scale=.045,indirect_lighting_intensity=1.08)
        c.set_intensity(old*gain);setp(b,base_intensity=old*gain)
        if suffix==category or category=='BathV5' and '11.65' in suffix:
            setp(b,fixtures=list(b.get_editor_property('fixtures'))+[lookup['A23_Cove_'+room]])
    # Concealed, directional wall-wash fixtures dim with the original room graph.
    for k,bind,p,d,size,lm,rad,temp,fixture in [
        ('Media','Living',(2044,-408,356),(-68,0,0),(504,13),420,375,3230,'LivingReveal'),
        ('Window','Living',(1390,-98,325),(-27,-90,0),(674,75),720,679,8100,'LivingReveal'),
        ('Study','Master',(123,-457,279),(-60,180,0),(272,26),241,282,3590,'OfficeReveal'),
        ('Worktop','Kitchen',(1332,-1960,164),(-70,-90,0),(333,12),165,146,3650,'KitchenReveal'),
        ('Head','Bed3',(2620,-1963,266),(-57,-90,0),(372,16),292,325,3300,'BedroomSouth'),
        ('Bed2','Bed2',(2590,-958,323),(-58,-90,0),(476,15),235,333,3160,'BedroomNorth'),
        ('Vanity','BathV5_11.65',(567,-1904,218),(-56,180,0),(102,16),73,174,3750,'SanitaryReveal'),
        ('Training','Gym_-1.8_14.15',(-124,-2216,302),(-58,-90,0),(435,28),210,312,6900,'GymReveal')]:
        rect(lookup,ls,'A23_Light_'+k,'AP_Light_'+bind,p,d,size,lm,rad,temp,[lookup['A23_'+fixture]],False,.035)
    commit_lights(lookup,ls)
    return dict(lights=len(ls),shell=20,screen_scale=[1,.68,.6],ceiling=ztable)
