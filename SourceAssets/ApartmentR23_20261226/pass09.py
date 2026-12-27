from kit import *
from finish_lighting import gain
def trim_exposure(volume,ev):
    pp=prop(volume,'settings')
    # Only guide automatic eye adaptation. The matched cameras retain their own fixed EV overrides.
    setp(pp,override_auto_exposure_min_brightness=True,auto_exposure_min_brightness=ev,
         override_auto_exposure_max_brightness=True,auto_exposure_max_brightness=14.,
         override_auto_exposure_bias=True,auto_exposure_bias=-.28,
         override_auto_exposure_speed_down=True,auto_exposure_speed_down=1.8,
         override_auto_exposure_speed_up=True,auto_exposure_speed_up=3.65)
    setp(volume,settings=pp)
def apply(w,lookup):
    # The moving leaves previously inherited AP5 glass while the adjacent fixed pockets used AP7.
    oldm=load(out+'/Materials/M_A23_LowIron')
    name='M_A23_Laminated'
    p=out+'/Materials/'+name
    glass=load(p) if E.does_asset_exist(p) else A.duplicate_asset(name,out+'/Materials',oldm)
    for n in L.get_material_expressions(glass):
        if not isinstance(n,u.MaterialExpressionCustom):continue
        code=prop(n,'code')
        if 'float3(.027,.070,.135)' in code:
            setp(n,code=code.replace('float3(.027,.070,.135)','float3(.021,.050,.082)').replace('(.43+.60*h+g*.34)','(.58+.55*h+g*.14)*lerp(.12,1.,smoothstep(-.32,.08,-V.y))'))
    finish(glass)
    swaps=[]
    for label in ('AP_WindowGlass','AP_BalconyPocketWall','Door_Balcony'):
        a=lookup[label]
        for c in a.get_components_by_class(u.StaticMeshComponent):
            if not c.static_mesh:continue
            for i in range(c.get_num_materials()):
                if c.get_material(i)==oldm or (package(c.get_material(i)) or '').endswith('/M_AP5_WindowGlass'):
                    surface(c,i,glass);swaps.append(compid(a,c))
    if len(swaps)!=4:raise RuntimeError(('Glass registration',swaps))
    control=lookup['AP7_Atmosphere'];control.modify()
    windows=list(prop(control,'windows'))
    if lookup['Door_Balcony'] not in windows:windows.append(lookup['Door_Balcony'])
    setp(control,windows=windows)
    # Bound to the apartment footprint, fading to native exterior adaptation across the balcony.
    a=aa.spawn_actor_from_class(u.PostProcessVolume,u.Vector(1275,-1188,212))
    a.set_actor_label('A23_Adaptation')
    a.set_folder_path('Apartment/R23/Lighting')
    sz=a.get_actor_bounds(False)[1]
    source=[sz.x,sz.y,sz.z]
    if min(source)>1:
        a.modify()
        setp(a,enabled=True,unbound=False,priority=71.,blend_radius=104.,blend_weight=1.)
        a.set_actor_scale3d(u.Vector(1754./sz.x,1161./sz.y,289./sz.z))
        trim_exposure(a,2.16)
        bounds=[list(v.to_tuple()) for v in a.get_actor_bounds(False)]
    else:
        aa.destroy_actor(a);bounds=[]
    local=[]
    for c in control.get_components_by_class(u.PostProcessComponent):
        c.modify();setp(c,priority=73.,blend_radius=76.)
        trim_exposure(c,2.62 if 'Living' in c.get_name() else 2.98);local.append(c.get_name())
    ls=lights(lookup)
    gain(lookup,ls,{'AP_Light_Balcony':.82,'A23_Light_Window':.95,'A23_Light_Head':1.13,'A23_Light_Bed2':1.09})
    commit_lights(lookup,ls)
    return dict(glass=swaps,adaptive_zone=bounds,local=local)
def after_load(w):
    from readback import check
    check(w,base/'pass09')
