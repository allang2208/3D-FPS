from kit import *
from finish23 import *
from finish_lighting import gain,cable_data
from harbor import bake
from pass06 import balance
def wire_detail():
    SURF.update({
        'SoftShell':('Fabric',(.038,.046,.065),.18,.98,.66,.95,0),
        'Worsted':('Herring',(.052,.057,.070),.287,1.02,.68,.96,0),
        'BasketWeave':('Herring',(.076,.065,.064),.34,.83,.64,.92,0),
        'Hemp':('Carpet',(.11,.083,.065),.24,.94,.74,.96,0),
        'GraphiteRug':('Loop',(.118,.112,.108),.315,1.,.77,.94,0),
        'Obsidian':('Stone',(.047,.047,.053),1.42,.48,.19,.33,0)})
    for k in ('SoftShell','Worsted','BasketWeave','Hemp','GraphiteRug','Obsidian'):instance(produce(k),'MI_A23_'+k)
    instance(load(out+'/Materials/M_A23_Recess'),'MI_A23_PearlBeam',{'Gain':14.},{'Hue':(1.,.762,.49)})
def city(lookup):
    balance({'Glazing':.63,'Dusk':.73,'Gallery':1.73,'Honey':4.34,'Azure':2.57,'Silver':1.28,'Vermilion':3.91,'Haze':.34})
    instance(load(out+'/Materials/M_A23_Waterfront'),'MI_A23_Lantern',{'Gain':3.5,'Public':1.,'Role':1.},{'Hue':(1.,.52,.18)})
    instance(load(out+'/Materials/M_A23_Waterfront'),'MI_A23_Fin',{'Gain':3.27,'Public':0.,'Role':0.},{'Hue':(1.,.81,.51)})
    materials_by_role(lookup['A23_Harbor_LanternCrown'],{'Gallery':'Lantern','Silver':'Fin'})
    materials_by_role(lookup['AP7_BayLandmark_1'],{'LightBlue':'Azure','LightPearl':'Silver','QuietGlass':'Haze'})
    quiet={}
    count=0
    for n,a in lookup.items():
        if not n.startswith('EX25_BAY_'):continue
        for c in a.get_components_by_class(u.StaticMeshComponent):
            if not c.static_mesh:continue
            for i in range(c.get_num_materials()):
                m=c.get_material(i);p=package(m) or ''
                if not p.startswith('/Game/Props/CyberpunkExteriorUpgrade') or 'MI_Exterior_' not in p:continue
                if 'AmountOff' not in {str(k)for k in L.get_scalar_parameter_names(m)}:continue
                if p not in quiet:quiet[p]=instance(m,'MI_A23_Occupied_'+hashlib.sha1(p.encode()).hexdigest()[:9],{'Exposure':.63,'AmountOff':.665})
                surface(c,i,quiet[p]);count+=1
    return count
def apply(w,lookup):
    wire_detail()
    for k,row in read(base/'Fixtures/meshes.json').items():attach(lookup,k,import_part('Fixtures',k,row))
    for label,mapping in {
        'AP_Living_Sofa':{'Tweed':'Worsted'},'A23_WindowClub':{'Tweed':'SoftShell','Boucle':'BasketWeave'},
        'A23_Throw':{'Plaid':'Hemp'},'AP_Living_CoffeeTable':{'Vein':'Obsidian'},
        'AP_LivingRug':{'AP_Carpet':'GraphiteRug','AP_Fabric':'GraphiteRug'},
        'AP_Floor_Living':{'AP_Oak':'Obsidian'},'AP_LivingRug':{'AP_Fabric':'GraphiteRug','AP_Carpet':'GraphiteRug'},
        'A23_MediaJoinery':{'Vein':'Obsidian'},
        'A23_Cove_Living':{'Black':'Black'},'A23_Bed3Textile':{'Weave':'GraphiteRug'},
        'BP_BedRug':{'Rug':'GraphiteRug','FogLinen':'GraphiteRug'},
        'AP_Bed2_Bed':{'Ink':'SoftShell'},'AP_Bed3_Bed':{'Ink':'SoftShell'},
    }.items():materials_by_role(lookup[label],mapping)
    move(lookup['A23_WindowClub'],(1709,-195,1.8),rot=(0,118,0))
    move(lookup['A23_Throw'],(0,-.84,1.67))
    # The original atlas has three programs. The transport diagram occupies its centre band.
    old_screen=load(out+'/Materials/M_A23_Panel')
    p=out+'/Materials/M_A23_Transit'
    tv=load(p) if E.does_asset_exist(p) else A.duplicate_asset('M_A23_Transit',out+'/Materials',old_screen)
    for n in L.get_material_expressions(tv):
        if not isinstance(n,u.MaterialExpressionCustom):continue
        code=prop(n,'code')
        if 'fmod(floor(Phase' in code:setp(n,code=code.replace('fmod(floor(Phase/16.),3.)','fmod(floor(Phase/16.)+2.,3.)'))
        if 'lerp(.4,3.0,Active)' in code:setp(n,code=code.replace('lerp(.4,3.0,Active)','lerp(.44,3.55,Active)'))
    finish(tv);surface(lookup['AP13_TVDisplay'].static_mesh_component,0,tv)
    ls=lights(lookup)
    gain(lookup,ls,{'A23_Light_Upper':.42,'A23_Light_Window':.9,'AP_Light_Living':.91,'A23_Light_Console':.61,'A23_Light_SofaBack':.74,
        'AP_Light_Bed3':.9,'A23_Bounce_Kitchen':1.1,'AP_Light_Kitchen':1.02,'A23_Light_Media':.82,'AP_Light_Landing':1.15})
    for b in ls:
        k=b.get_editor_property('actor').get_actor_label()
        for area,key in [('Living','Salon'),('Bed2','Retreat'),('Bed3','Second'),('Master','Office'),('Kitchen','Kitchen')]:
            if k=='AP_Light_'+area:setp(b,fixtures=list(prop(b,'fixtures'))+[lookup['A23_Inset'+key]])
        if k.startswith('AP_Light_Dining') or k=='AP_Light_Corridor':
            c=prop(b,'actor').get_component_by_class(u.LightComponent)
            c.modify();c.set_cast_shadows(False)
    commit_lights(lookup,ls)
    # Eliminate shadow submissions only on distant service hardware and the far proxy silhouette.
    skipped=0
    for label,a in lookup.items():
        if not (label.endswith('_RoofService') or label.startswith(('BAY_Far','AP16_Traffic_','AP9_','AP19_','AP18_','UL25_','NB28_','SC09_'))):continue
        for c in a.get_components_by_class(u.StaticMeshComponent):
            if c.static_mesh and prop(c,'cast_shadow') and not prop(prop(c.static_mesh,'nanite_settings'),'enabled',False):
                a.modify();c.modify();c.set_cast_shadow(False);skipped+=1
    lights_changed=city(lookup)
    return dict(shadow_detail=skipped,dimmed=lights_changed,reflection=bake(w,lookup,'C'))
def after_load(w):write(base/'pass07/cables.json',cable_data({a.get_actor_label():a for a in actors(w)}))
