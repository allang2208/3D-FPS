"""Street-end landings, alternating groups of mature trees and the final nocturnal exposure balance."""
from measure import *
import tide
def apply(w,lookup):
    added=tide.install('Join',lookup,1.)
    old=read(base/'pass04/scope.json')['components']
    groups={
        'SC09_Context_NB28_Cell_09':[(-127,35,.45),(-121,34,.41),(-112,31,.59),(-105,30,.43),(-92,27,.39),(-87,27,.45),(-78,26,.46),(-54,24,.54),(-42,22,.45),(-31,19,.33),(-29,23,.52),(-18,26,.37),(-13,23,.28),(-6,26,.35),(4,23,.406),(9,27,.318)],
        'SC09_Context_NB28_Cell_10':[(20,24,.33),(32,25,.35),(39,27,.366),(48,23,.41),(56,21,.46),(61,23,.37),(85,23,.34),(102,25,.32),(109,21,.33),(132,24,.38),(137,22,.39),(149,22,.413),(172,24,.43),(183,25,.35),(186,23,.28)]}
    trees={}
    for name,pts in groups.items():
        a=lookup[name]
        c=next(v for v in a.get_components_by_class(u.InstancedStaticMeshComponent)if v.get_name()=='plant_TreeA')
        key=compid(a,c)
        if not package(c.static_mesh).endswith('SM_A28_StreetAspen'):raise RuntimeError(name)
        if c.get_instance_count()!=old[key]['num']:raise RuntimeError('Unexpected foliage count')
        tr=[]
        for j,(x,y,scale)in enumerate(pts):
            t=u.Transform();t.translation=u.Vector(100*x,100*y,-10888.+68.*scale)
            t.scale3d=u.Vector(scale*(.958+.103*(j%2)),scale*(1.04-.13*(j%2)),scale)
            t.rotation=u.Rotator(pitch=0.,yaw=(137.5*j+x*1.74)%360.,roll=0.).quaternion();tr.append(t)
        a.modify();c.modify();c.add_instances(tr,False,True,False)
        trees[key]=len(tr)
    for role,gain in [('Street',1.58),('District',1.36),('Drive',2.05)]:
        mi=load(out+'/Materials/MI_A28_'+role)
        L.set_material_instance_scalar_parameter_value(mi,'Glow',gain)
        L.update_material_instance(mi);save(mi)
    return dict(added=added,tree_groups=trees,tree_positions=groups)
def after_load(w):
    from readback import check
    check(w,base/'pass05')
