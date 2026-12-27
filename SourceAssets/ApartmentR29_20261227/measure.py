from kit import *
from collections import Counter
def survey(w,where):
    data={};mesh={};tally=Counter()
    prior_path=base.parent/old.name/'pass05/scope.json'
    # Asset metadata of untouched donor packages is invariant. Re-read only new meshes;
    # rebuilding render buffers on 959 shared source models would starve editor memory.
    baseline=read(prior_path)['meshes'] if prior_path.is_file() else {}
    for a in actors(w):
        name=a.get_actor_label()
        for c in a.get_components_by_class(u.StaticMeshComponent):
            m=c.static_mesh
            if not m:continue
            ref=package(m)
            pos,box,rad=u.SystemLibrary.get_component_bounds(c)
            if pos.z-box.z>-1350. and not name.startswith(('SC09','AP16','NB28','UL25','EX25','CTX','A28_','CT_')):continue
            num=c.get_instance_count() if isinstance(c,u.InstancedStaticMeshComponent)else 1
            if ref in baseline:mesh[ref]=baseline[ref]
            if ref not in mesh:
                mesh[ref]=dict(tris=[m.get_num_triangles(j)for j in range(S.get_lod_count(m))],slots=len(prop(m,'static_materials')),nanite=prop(prop(m,'nanite_settings'),'enabled'),uv=S.get_num_uv_channels(m,0))
            flags={k:prop(c,k) for k in ['cast_shadow','cast_dynamic_shadow','cast_static_shadow','affect_distance_field_lighting','affect_dynamic_indirect_lighting','visible_in_ray_tracing','visible_in_reflection_captures','visible','hidden_in_game','ld_max_draw_distance','cached_max_draw_distance','instance_end_cull_distance','instance_start_cull_distance','never_distance_cull','forced_lod_model','override_min_lod','min_lod','bounds_scale','receives_decals']}
            data[compid(a,c)]=dict(label=name,mesh=ref,mat=get_mats(c),t=tx(c),kind=c.get_class().get_name(),center=list(pos.to_tuple()),extent=list(box.to_tuple()),num=num,flags=flags,collision=str(c.get_collision_enabled()),class_name=a.get_class().get_name())
            tally[name.split('_')[0]]+=num
    write(where,dict(components=data,meshes=mesh,inventory=tally))
    print('AP29 STREET',len(data),len(mesh),sum(tally.values()),flush=True)
    return dict(actors=len(data),meshes=len(mesh),inventory=tally)
