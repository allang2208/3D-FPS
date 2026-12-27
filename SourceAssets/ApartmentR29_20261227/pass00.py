from kit import *
def apply(w,lookup):
    view={}
    for n,a in lookup.items():
        if not n.startswith('A28_'):continue
        c=a.static_mesh_component
        view[n]=dict(path=package(c.static_mesh),mats=get_mats(c),transform=tx(c),shadows=prop(c,'cast_shadow'),rt=prop(c,'visible_in_ray_tracing'),radius=prop(c,'ld_max_draw_distance'))
    write(base/'anchors.json',view)
    return dict(labels=len(view))
