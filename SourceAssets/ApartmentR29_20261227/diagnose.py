from kit import *
def inspect_corner(w):
    obj=next(a for a in actors(w) if a.get_actor_label()=='SC09_ThreeBuildings')
    slots={};data={}
    for c in obj.get_components_by_class(u.StaticMeshComponent):
        m=c.static_mesh
        if not m:continue
        ss=list(prop(m,'static_materials'))
        slots[c.get_name()]=dict(mesh=package(m),original=[package(q.material_interface)for q in ss],slot_names=[str(q.material_slot_name)for q in ss],effective=get_mats(c),instances=c.get_instance_count(),custom=prop(c,'num_custom_data_floats'))
        for j in range(c.get_num_materials()):
            mat=c.get_material(j)
            if not isinstance(mat,u.MaterialInstanceConstant):continue
            key=package(mat)
            if key in data:continue
            root=mat
            while isinstance(root,u.MaterialInstanceConstant):root=prop(root,'parent')
            data[key]=dict(root=package(root),scalar={str(k):L.get_material_instance_scalar_parameter_value(mat,k)for k in L.get_scalar_parameter_names(mat)},vector={str(k):list(L.get_material_instance_vector_parameter_value(mat,k).to_tuple())for k in L.get_vector_parameter_names(mat)},tex={str(k):package(L.get_material_instance_texture_parameter_value(mat,k))for k in L.get_texture_parameter_names(mat)})
    write(base/'corner.json',dict(slots=slots,materials=data));print('AP29 wall diagnosis',len(slots),len(data),flush=True)
