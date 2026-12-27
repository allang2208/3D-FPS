from finish23 import *
from finish_lighting import gain
def apply(w,lookup):
    SURF.update({
        'Cashmere':('Fabric',(.166,.092,.052),.179,.95,.72,.95,0),
        'Cord':('Fabric',(.135,.113,.096),.133,.79,.63,.84,0),
        'Baltic':('Fabric',(.038,.082,.098),.194,.95,.72,.95,0),
        'Sateen':('Fabric',(.23,.224,.211),.22,.81,.56,.88,0),
        'Charcoal':('Oak',(.048,.033,.026),.91,.59,.33,.48,0)})
    for role in ['Cashmere','Cord','Baltic','Sateen','Charcoal']:instance(produce(role),'MI_A23_'+role)
    meshes={k:import_part('Tailoring',k,v,high=True) for k,v in read(base/'Tailoring/meshes.json').items()}
    swaps={}
    for key,names in {
        'DaySofa':['AP_Living_Sofa'],'BayChair':['A23_WindowClub'],
        'DiningShell':['AP_Dining_Chair'+str(i) for i in range(4)]+['AP_Balcony_Chair0','AP_Balcony_Chair1'],
        'DiningOak':['AP_Kitchen_Dining'],'WinterLinen':['BP_FootThrow'],'SummerLinen':['AP_Bed3_FootThrow']}.items():
        m=meshes[key]
        for j,label in enumerate(names):
            a=lookup[label];c=a.static_mesh_component
            orig=c.static_mesh;profile=str(c.get_collision_profile_name());mode=c.get_collision_enabled()
            if not j:
                prev=prop(orig,'body_setup');body=prop(m,'body_setup')
                setp(body,agg_geom=prop(prev,'agg_geom').copy(),collision_trace_flag=prop(prev,'collision_trace_flag'))
                save(m)
            if read_hulls(m)!=read_hulls(orig):raise RuntimeError('Hull mismatch '+label)
            a.modify();c.modify();c.set_static_mesh(m);setp(c,override_materials=[])
            if str(c.get_collision_profile_name())!=profile:c.set_collision_profile_name(u.Name(profile))
            if mode!=c.get_collision_enabled():c.set_collision_enabled(mode)
            swaps[label]=package(m)
            if 'Balcony' in label:materials_by_role(a,{'Canvas':'Baltic'})
    for name in ('AP_Bed2_Bed','AP_Bed3_Bed'):
        a=lookup[name];c=a.static_mesh_component
        for i in range(c.get_num_materials()):
            if package(c.get_material(i)).endswith('/MI_A23_Bedding_140'):surface(c,i,material('Sateen' if 'Bed2' in name else 'Canvas'))
    for label,a in lookup.items():
        if label.startswith('AP_Container_Living_Console_'):
            for c in a.get_components_by_class(u.StaticMeshComponent):
                if c.static_mesh and c.get_material(0)==material('Smoked'):surface(c,0,material('Charcoal'))
    write(base/'pass10/tailored.json',swaps)
    ls=lights(lookup)
    scaled={}
    for binding in ls:
        a=prop(binding,'actor');label=a.get_actor_label()
        if not label.startswith('AP_Light_Dining'):continue
        p=a.get_actor_location()
        ext=attach(lookup,'Shade'+str(round(p.x)),meshes['Saucer'],(p.x,p.y,214))
        setp(binding,fixtures=list(prop(binding,'fixtures'))+[ext])
        move(a,(p.x,p.y,208.25))
        scaled[label]=.32
    if len(scaled)!=2:raise RuntimeError('Dining lights')
    gain(lookup,ls,scaled);commit_lights(lookup,ls)
    return dict(swaps=swaps,pendants=scaled)
def after_load(w):
    from readback import check
    check(w,base/'pass10')
