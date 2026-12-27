from kit import *
from finish23 import *
def hulls(m,items):
    body=prop(m,'body_setup')
    agg=prop(body,'agg_geom')
    parts=[]
    for center,ext in items:
        h=u.KBoxElem()
        setp(h,center=u.Vector(*center),x=float(ext[0]),y=float(ext[1]),z=float(ext[2]),rotation=u.Rotator())
        parts.append(h)
    setp(agg,box_elems=parts,convex_elems=[],sphere_elems=[],sphyl_elems=[])
    setp(body,agg_geom=agg,collision_trace_flag=u.CollisionTraceFlag.CTF_USE_SIMPLE_AND_COMPLEX)
    save(m)
def swap(a,m,collide=True):
    c=a.static_mesh_component;a.modify();c.modify()
    c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_static_mesh(m);setp(c,override_materials=[],cast_shadow=collide)
    if collide:
        a.set_actor_enable_collision(True);c.set_collision_profile_name('BlockAll')
    c.set_mobility(u.ComponentMobility.STATIC)
def apply(w,lookup):
    make_surfaces()
    meshes={k:import_part('Upholstery',k,row,high=True)for k,row in read(base/'Upholstery/meshes.json').items()}
    for k,W in [('Settee',250),('Club',107)]:
        hulls(meshes[k],[((0,0,34),(W,92,62)),((0,-30,87),(W-30,30,59))]+[((s*(W*.5-10),0,54),(19,93,57)) for s in (-1,1)])
    hulls(meshes['Monolith'],[((0,0,26),(129,63,47)),((0,0,27.5),(145,44,44))])
    swap(lookup['AP_Living_Sofa'],meshes['Settee'])
    swap(lookup['AP_Living_CoffeeTable'],meshes['Monolith'])
    ch=attach(lookup,'WindowClub',meshes['Club'],(1734,-213,2.1),(0,129,0),casts=True)
    move(ch,scale=(1.2,1.2,1))
    swap(ch,meshes['Club'])
    attach(lookup,'MediaJoinery',meshes['MediaJoinery'],casts=False)
    attach(lookup,'Bed3Textile',meshes['BedRug'],(2604,-1572,1.88))
    attach(lookup,'VanityFrame',meshes['VanityFrame'])
    attach(lookup,'DeskSurround',meshes['NicheDesk'],(2940,-1388,0),(0,-90,0))
    count=resurface(lookup)
    # Preserve scripted body and chair contacts while freeing VSM work on sub-centimetre details.
    shadow_count=0
    for a in actors(w):
        for c in a.get_components_by_class(u.StaticMeshComponent):
            p=package(c.static_mesh) or ''
            if '/ApartmentR22/' not in p:continue
            if any(x in p for x in ('Glass','Seams','Legends','WeightMarks','Routing','Fixture','PowerControl','Screen','DeskLife','PCPorts','Rotor','CableTray','Spine','ShowerDetails','Magazine','FootThrow','Collision_','Display')) and 'KR_' not in p:
                if prop(c,'cast_shadow'):
                    a.modify();c.modify();c.set_cast_shadow(False);shadow_count+=1
    ls=lights(lookup)
    # Lighting from the underside of the new desk shelf. Bound to the existing room controller.
    rect(lookup,ls,'A23_Light_DeskB','AP_Light_Bed3',(2917,-1388,192),(-76,0,0),(185,12),97,185,3890,[lookup['A23_DeskSurround']],False,.07)
    rect(lookup,ls,'A23_Light_DeskA','AP_Light_Bed2',(2490,-177,218),(-64,90,0),(155,17),118,212,4520,[lookup['BP_DeskRail']],False,.06)
    commit_lights(lookup,ls)
    return dict(roles=len(SURF),slots=count,added=7,shadow_suppression=shadow_count,sofa=package(meshes['Settee']),club=package(meshes['Club']))
