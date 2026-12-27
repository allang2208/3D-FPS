"""Connect both drives, step the walks over the soil lip, add ground shadows and finer occupancy."""
from measure import *
import tide
def apply(w,lookup):
    added=tide.install('Verge',lookup,1.)
    district=load(out+'/Materials/M_A28_District')
    node0=next(n for n in L.get_material_expressions(district) if isinstance(n,u.MaterialExpressionCustom) and 'float family=' in prop(n,'code'))
    district.modify();node0.modify();setp(node0,code=(r/'frontage.hlsl').read_text('utf8'))
    finish(district)
    # Static casters for the visible bank only. Far silhouettes, motion meshes and small detailing remain shadowless.
    cast=['Market','Transit','Steps','WestArcade','EastWalk','Landing','ArcadeWest','ArcadeEast','WestBlocks','EastBlocks']
    for tag in cast:
        a=lookup['A28_'+tag];c=a.static_mesh_component
        a.modify();c.modify();setp(c,cast_shadow=True,cast_dynamic_shadow=True,visible_in_ray_tracing=False,affect_distance_field_lighting=False)
    for role,gain in [('Street',1.31),('District',1.26),('Drive',1.87)]:
        mi=load(out+'/Materials/MI_A28_'+role)
        L.set_material_instance_scalar_parameter_value(mi,'Glow',gain)
        L.update_material_instance(mi);save(mi)
    return dict(added=added,casters=['A28_'+t for t in cast])
def after_load(w):
    from readback import check
    check(w,base/'pass04')
