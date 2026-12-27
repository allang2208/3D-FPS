"""Replace local, non-interactive mesh components only. Keep original transform and material identity unless a local finish is supplied."""
from street import *
import math
def mount(lookup,folder,variant=None):
    owned={}
    for key,rec in read(base/folder/'meshes.json').items():
        name='A28_'+key
        a=lookup[name];c=a.static_mesh_component
        if math.dist(tx(c)[0],rec['location'])>.15:raise ValueError(name+' anchor mismatch')
        if c.get_num_materials()!=1:raise ValueError('Section drift '+name)
        aux=variant if variant else c.get_material(0)
        old_mesh=c.static_mesh
        m=ingest(folder,base/folder/rec['file'],rec['name'],{rec['role']:aux},False,[(1.,1.),(.55,.213),(.27,.115)] if rec['triangles']>1280 else ())
        if S.get_num_uv_channels(m,0)<2:raise RuntimeError('UV for '+name)
        swap(a,m)
        owned[name]=dict(original=package(old_mesh),path=package(m),before=old_mesh.get_num_triangles(0),after=[m.get_num_triangles(k)for k in range(S.get_lod_count(m))])
    return owned
def put_trees(lookup,records,reference=None):
    bins={};delta={}
    for x,y,z,role,k,ang in records:
        akey='SC09_Context_NB28_Cell_'+('09'if x<8 else '10')
        t=u.Transform()
        t.translation=u.Vector(x*100,y*100,z*100+(56.*k if role=='TreeA' else -1.75))
        t.scale3d=u.Vector(k*.944,k*1.012,k)
        t.rotation=u.Rotator(pitch=0.,yaw=ang,roll=0.).quaternion()
        bins.setdefault((akey,role),[]).append(t)
    old_data=read(reference or base.parent/old.name/'pass05/scope.json')['components']
    for (akey,role),transforms in bins.items():
        a=lookup[akey]
        c=next(t for t in a.get_components_by_class(u.InstancedStaticMeshComponent) if t.get_name()=='plant_'+role)
        key=compid(a,c);before=old_data[key]['num']
        if c.get_instance_count()!=before:raise RuntimeError(key)
        a.modify();c.modify()
        c.add_instances(transforms,False,True,False)
        delta[key]=[before,c.get_instance_count()]
    return delta
