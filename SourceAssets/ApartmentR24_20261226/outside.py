from marine import *
def district():
    m=startmat('M_A24_Gallery')
    setp(m,used_with_nanite=True)
    tint=node(m,'VectorParameter',parameter_name='Tint',default_value=u.LinearColor(1.,.71,.41,1.))
    lit=custom(m,(r/'Offices.hlsl').read_text('utf8'),{'P':node(m,'WorldPosition'),'N':node(m,'PixelNormalWS'),'V':node(m,'CameraVectorWS'),'Inv':node(m,'EyeAdaptationInverse'),'Gain':param(m,'Gain',.38),'Public':param(m,'Public',0.),'Tint':tint})
    slab=node(m,'SubstrateShadingModels',shading_model_override=u.MaterialShadingModel.MSM_DEFAULT_LIT)
    for v,pin,tag in [(rgb(m,(.031,.053,.082)),'BaseColor','BASE_COLOR'),(scalar(m,.24),'Roughness','ROUGHNESS'),(scalar(m,.47),'Metallic','METALLIC'),(lit,'EmissiveColor','EMISSIVE_COLOR')]:
        wire(v,slab,pin);L.connect_material_property(v,'',getattr(u.MaterialProperty,'MP_'+tag))
    L.connect_material_property(slab,'',u.MaterialProperty.MP_FRONT_MATERIAL)
    finish(m)
    for k,g,public,tone in [('Evening',.495,0.,(1.,.725,.481)),('Observatory',.66,.16,(1.,.621,.345)),('WinterGarden',1.48,1.,(1.,.58,.291)),('Crescent',.234,0.,(.9,.82,.66))]:
        instance(m,'MI_A24_'+k,{'Gain':g,'Public':public},{'Tint':tone})
    metal=load('/Game/Props/ApartmentR23/Materials/M_A23_Waterfront')
    for key,gain,hue,role in [('Quartz',2.46,(1.,.646,.32),0.),('Beacon',1.71,(.22,.66,.86),0.),('Frame',.97,(.16,.21,.27),2.),('Champagne',.217,(.79,.654,.461),0.)]:
        instance(metal,'MI_A24_'+key,{'Gain':gain,'Role':role,'Public':0.},{'Hue':hue})
def west(lookup):
    district()
    info=read(base/'Promenade/meshes.json')
    for k,row in info.items():
        # Static, distant, no cubemap actor or tick. Keep profiles on front-facing edges.
        attach(lookup,'Harbor_'+k,import_part('Promenade',k,row),coast=True)
    entries=0
    for label,a in lookup.items():
        if not label.startswith('A23_Harbor_'):continue
        roles={'Glazing':'Evening','Dusk':'Observatory','Gallery':'WinterGarden','Haze':'Crescent','Inland':'Crescent'}
        if 'LanternCrown' in label:roles.pop('Gallery')
        if 'Crescent' in label:roles['Silver']='Champagne'
        if any(k in label for k in ['WestOffice','LinkTrims','HighLink']):roles['Azure']='Beacon'
        if 'LanternBase' in label:roles['Honey']='Quartz'
        materials_by_role(a,roles);entries+=1
    return dict(shells=entries,additions=len(info),triangles=sum(row['tris'] for row in info.values()))
