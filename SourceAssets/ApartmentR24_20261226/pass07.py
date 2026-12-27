from outside import *
from atmosphere import air
def restore_transmission(lookup):
    # Retain window detail at indoor adaptation levels without letting towers flood the bay.
    original=load(out+'/Materials/M_A24_Gallery')
    graph=fork(original,'M_A24_Arcades')
    for n in L.get_material_expressions(graph):
        if isinstance(n,u.MaterialExpressionCustom) and 'float2 grid' in prop(n,'code'):
            setp(n,code=prop(n,'code').replace('clamp(Inv,.004,.24)','clamp(Inv,.004,1.36)'))
    finish(graph)
    palette={}
    for k in ['Oyster','Pewter','Apricot','Evening','WinterGarden','Crescent','Observatory']:
        src=material(k)
        mi=fork(src,'MI_A24_Lit'+k);L.set_material_instance_parent(mi,graph)
        L.update_material_instance(mi);save(mi);palette[package(src)]=mi
    count=0
    for name,a in lookup.items():
        if name.startswith(('EX25_BAY_','A23_Harbor_','A24_Harbor_')):
            for c in a.get_components_by_class(u.StaticMeshComponent):
                if not c.static_mesh:continue
                for j in range(c.get_num_materials()):
                    p=package(c.get_material(j))
                    if p in palette:surface(c,j,palette[p]);count+=1
    return count
def apply(w,lookup):
    waterfront=load('/Game/Props/ApartmentR23/Materials/M_A23_Waterfront')
    instance(waterfront,'MI_A24_Arbor',{'Role':0.,'Gain':.084},{'Hue':(.193,.338,.116)})
    instance(waterfront,'MI_A24_Signal',{'Role':0.,'Gain':1.37},{'Hue':(.189,.623,.791)})
    for k,row in read(base/'Garden/meshes.json').items():
        m=import_part('Garden',k,row)
        settings=S.get_lod_build_settings(m,0)
        setp(settings,distance_field_resolution_scale=0.)
        S.set_lod_build_settings(m,0,settings);save(m)
        attach(lookup,'Harbor_'+k,m,coast=True)
    for k,s in [(0,1.44),(1,1.69)]:move(lookup['A23_Harbor_Ridge'+str(k)],scale=(s,1.,.691 if not k else .72))
    count=restore_transmission(lookup)
    mist=air(lookup,1.48,1.28,1.42)
    cube=load(out+'/Textures/T_A24_Inlet_G') if (base/'cube_G.json').is_file() and E.does_asset_exist(out+'/Textures/T_A24_Inlet_G') else rebake(w,lookup,'G')
    return dict(planes=count,air=mist,water=ocean(lookup,'G',.00179,.0143,cube,'HarbourNight.hlsl'))
