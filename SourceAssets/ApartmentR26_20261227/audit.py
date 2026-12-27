"""Record actual component slot assignments, LOD/UVs and the connected PBR graph including overrides."""
from kit import *
def trace(mat):
    root=mat
    while isinstance(root,u.MaterialInstanceConstant) or isinstance(root,u.MaterialInstanceDynamic):
        parent=prop(root,'parent')
        if not parent:break
        root=parent
    info={'root':package(root),'inputs':{},'samplers':{}}
    def gather(n,seen):
        if not n or n.get_name() in seen:return set()
        seen.add(n.get_name());paths=set()
        t=prop(n,'texture')
        name=prop(n,'parameter_name')
        if t and name and mat!=root:
            try:t=L.get_material_instance_texture_parameter_value(mat,name) or t
            except Exception:pass
        if t:paths.add(package(t));info['samplers'][package(t)]=str(prop(n,'sampler_type'))
        for arg in L.get_inputs_for_material_expression(root,n) or []:
            paths.update(gather(arg,seen))
        return paths
    try:
        for k in ['BASE_COLOR','NORMAL','ROUGHNESS','METALLIC','AMBIENT_OCCLUSION','EMISSIVE_COLOR','FRONT_MATERIAL']:
            q=L.get_material_property_input_node(root,getattr(u.MaterialProperty,'MP_'+k))
            if q:info['inputs'][k]={'node':q.get_class().get_name(),'textures':sorted(gather(q,set()))}
    except Exception as e:info['exception']=str(e)
    return info
def catalog(w,path):
    parts={};materials={};models={}
    for a in actors(w):
        label=a.get_actor_label()
        if not label.startswith(('A23_','A24_','A25_','A26_','AP_','AP7_','AP12_','AP13_','KP_','BP_','KR_','AC_','Door_','BAY_Water')) or 'Harbor_' in label or 'BayLandmark' in label:continue
        for c in a.get_components_by_class(u.StaticMeshComponent):
            m=c.static_mesh
            if not m:continue
            p=package(m)
            if p not in models:
                models[p]=dict(uv=S.get_num_uv_channels(m,0),tris=[m.get_num_triangles(i)for i in range(S.get_lod_count(m))],slots=[str(prop(v,'material_slot_name')) for v in prop(m,'static_materials')])
            mats=get_mats(c)
            for j,slot in enumerate(mats):
                if slot and slot not in materials:materials[slot]=trace(c.get_material(j))
            parts[compid(a,c)]=dict(label=label,mesh=p,materials=mats,profile=str(c.get_collision_profile_name()),mode=str(c.get_collision_enabled()),hidden=prop(c,'hidden_in_game'),hulls=read_hulls(m),transform=tx(c))
    write(path,dict(components=parts,materials=materials,models=models))
    print('AP26 AUDIT',len(parts),len(materials),len(models),flush=True)
