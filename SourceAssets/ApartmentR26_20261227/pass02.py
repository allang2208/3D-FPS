from fixswatch import *
def apply(w,lookup):
    a=lookup['A25_Umbrellas']
    c=a.static_mesh_component
    donor=c.get_material(0)
    from audit import trace
    write(base/'pass02/root.json',dict(slots=get_mats(c),uv=S.get_num_uv_channels(c.static_mesh,0),surface=trace(donor)))
    textures={k:import_texture(k)for k in ('BC','N','ORM','Contact')}
    mm=surface_shader(textures,'Canvas',True)
    mi=instance(mm,'MI_A26_Canvas',{'Gain':1.12})
    surface(c,0,mi)
    return dict(baseline=package(donor),material=package(mi))
