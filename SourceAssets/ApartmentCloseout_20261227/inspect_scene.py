from collections import Counter
def prop(o,k,d=None):
    try:return o.get_editor_property(k)
    except Exception:return d
def flags(o,names):
    v={k:prop(o,k) for k in names.split()}
    return {k:(str(x) if type(x) not in (bool,int,float,str,type(None)) else x) for k,x in v.items()}
def owned(p):return bool(p and p.startswith(tuple('/Game/Props/'+q+'/' for q in dirs)))
def ismat(m):return m and isinstance(m,u.MaterialInterface)
roots={};bindings={};textures={};meshes={};comps={};things={};assets={}
def surface(mi):
    if not ismat(mi):return None
    key=package(mi)
    if key in bindings:return key
    m=mi
    while prop(m,'parent'):m=prop(m,'parent')
    ref=package(m)
    bindings[key]=ref
    if ref not in roots:
        info=flags(m,'blend_mode two_sided used_with_nanite used_with_instanced_static_meshes material_domain')
        if isinstance(m,u.Material):
            for k in ('WORLD_POSITION_OFFSET','PIXEL_DEPTH_OFFSET','OPACITY_MASK','NORMAL','ROUGHNESS','METALLIC'):
                if not hasattr(u.MaterialProperty,'MP_'+k):continue
                n=L.get_material_property_input_node(m,getattr(u.MaterialProperty,'MP_'+k))
                info[k]=n.get_class().get_name() if n else None
            if owned(ref):
                info['nodes']=Counter(x.get_class().get_name() for x in L.get_material_expressions(m))
        roots[ref]=info
    return key
for a in actors(w):
    label=a.get_actor_label()
    kind=a.get_class().get_name()
    if kind.startswith(('ColdSteelSceneContainer','Apartment','ColdSteelSlidingDoor','PlayerStart')):
        things[a.get_name()]=dict(label=label,kind=kind,xyz=a.get_actor_location().to_tuple(),flags=flags(a,'replicates net_dormancy always_relevant net_cull_distance_squared net_update_frequency replicate_movement owner_only_see'))
    for c in a.get_components_by_class(u.StaticMeshComponent):
        m=c.static_mesh
        if not m:continue
        ref=package(m)
        n=c.get_instance_count() if isinstance(c,u.InstancedStaticMeshComponent) else 1
        mat=[surface(c.get_material(i)) for i in range(c.get_num_materials())]
        f=flags(c,'cast_shadow visible_in_ray_tracing affect_distance_field_lighting visible hidden_in_game ld_max_draw_distance cached_max_draw_distance instance_end_cull_distance forced_lod_model override_min_lod min_lod bounds_scale mobility disallow_nanite force_disable_nanite evaluate_world_position_offset')
        comps[compid(a,c)]=dict(label=label,mesh=ref,mat=mat,num=n,kind=c.get_class().get_name(),actor=kind,flags=f,collision=str(c.get_collision_enabled()))
report(('scene',len(comps),len(things)))
def dump():
    write(dest/'scene.json',dict(actors=things,components=comps,meshes=meshes,materials=bindings,roots=roots,textures=textures,assets=assets))
dump()
deps=resolve()
write(dest/'deps.json',deps)
report(('deps',deps['count'],len(deps['missing'])))
for folder in dirs:
    for row in reg.get_assets_by_path('/Game/Props/'+folder,True):
        p=str(row.package_name)
        kind=str(row.asset_class_path.asset_name)
        assets[p]=kind
        if kind=='StaticMesh':
            m=load(p)
            b=prop(m,'body_setup')
            nan=flags(prop(m,'nanite_settings'),'enabled explicit_tangents generate_fallback lerp_u_vs fallback_percent_triangles fallback_relative_error')
            lods=range(S.get_lod_count(m))
            meshes[p]=dict(nan=nan,ntri=m.get_num_nanite_triangles(),nv=m.get_num_nanite_vertices(),verts=[S.get_number_verts(m,i) for i in lods],tris=[m.get_num_triangles(i) for i in lods],uv=[S.get_num_uv_channels(m,i) for i in lods],sizes=list(S.get_lod_screen_sizes(m)),mat=[surface(x.material_interface) for x in prop(m,'static_materials',[])],hulls=read_hulls(m),trace=str(prop(b,'collision_trace_flag')),cpu=prop(m,'allow_cpu_access'),ray=prop(m,'support_ray_tracing'),lightuv=prop(m,'light_map_coordinate_index'))
            meshes[p]['df']=prop(S.get_lod_build_settings(m,0),'distance_field_resolution_scale')
            meshes[p]['precision']=prop(S.get_lod_build_settings(m,0),'use_full_precision_u_vs')
            meshes[p]['bounds']=[list(v.to_tuple()) for v in (m.get_bounding_box().min,m.get_bounding_box().max)]
        elif kind=='Texture2D':
            t=load(p)
            textures[p]=dict(flags(t,'srgb compression_settings never_stream lod_group mip_gen_settings virtual_texture_streaming max_texture_size'),width=t.blueprint_get_size_x(),height=t.blueprint_get_size_y())
        elif kind=='TextureCube':
            t=load(p)
            textures[p]=dict(flags(t,'srgb compression_settings never_stream lod_group mip_gen_settings max_texture_size'),type='cube',dimensions=str(row.get_tag_value('Dimensions')) if hasattr(row,'get_tag_value') else None)
        elif kind in ['Material','MaterialInstanceConstant']:surface(load(p))
    dump()
    report((folder,len(meshes),len(textures)))
execute('links')
