"""Authored LOD1..3. Do not decimate either optical material, overwrite any UV layer on LOD0, or modify sockets."""
def copy_lod(obj,index=0):
    dm,status=G.copy_mesh_from_static_mesh(obj,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False,request_tangents=True),u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA,lod_index=index))
    if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Optic LOD read failed')
    return dm
def remove_where(dm,test):
    f=L.convert_index_list_to_array(M.get_all_triangle_material_i_ds(dm)[1])
    ids=[i for i,m in enumerate(f) if test(m)]
    if ids:u.GeometryScript_MeshEdits.delete_triangles_from_mesh(dm,L.convert_array_to_index_list(ids),True)
def full(dm):
    return dict(tris=dm.get_triangle_count(),verts=dm.get_vertex_count(),per_material=counts(dm),positions=numbers(dm))
def meta(obj):
    cfg=st.get_lod_build_settings(obj,0)
    c=u.StaticMeshComponent()
    c.set_static_mesh(obj)
    anchors={}
    for k in c.get_all_socket_names():
        x=obj.find_socket(k)
        if not x:continue
        v=x.get_editor_property('relative_location');q=x.get_editor_property('relative_rotation');s=x.get_editor_property('relative_scale')
        anchors[str(k)]=[v.x,v.y,v.z,q.pitch,q.yaw,q.roll,s.x,s.y,s.z]
    return dict(slots=[[str(m.material_slot_name),loc(m.material_interface)]for m in obj.static_materials],
        sockets=anchors,nanite=obj.get_editor_property('nanite_settings').get_editor_property('enabled'),
        collision=[st.get_simple_collision_count(obj),st.get_convex_collision_count(obj)],
        precision={k:cfg.get_editor_property(k) for k in ('use_full_precision_u_vs','use_high_precision_tangent_basis','generate_lightmap_u_vs','recompute_tangents','recompute_normals')})
def optic():
    obj=globals().get('target_optic') or u.load_asset(paths['EOTH'])
    if not obj or st.get_lod_count(obj)!=1:raise RuntimeError('Expected the one-level Saiga sight')
    level0=copy_lod(obj)
    old=dict(meta=meta(obj),levels=[full(level0)],screens=list(st.get_lod_screen_sizes(obj)))
    dump(W/'optic_input.json',old)
    optic_ids={i for i,pair in enumerate(old['meta']['slots']) if pair[1] and ('ClearGlass' in pair[1] or 'ClearReticle' in pair[1])}
    if len(optic_ids)!=2:raise RuntimeError('Lens material changed')
    before=old['levels'][0]['per_material']
    log(('EOTH LOD0',before,'optical',sorted(optic_ids)))
    remove_where(level0,lambda m:m not in optic_ids)
    glass=counts(level0)
    keep=sum(glass[str(i)] for i in optic_ids)
    # Build a real, distinct SourceModel for every lower LOD. The renderer
    # cannot run a global second simplification pass across the optical layers.
    obj.modify()
    simpl=u.GeometryScriptSimplifyMeshOptions(preserve_vertex_positions=True,allow_seam_collapse=True,allow_seam_smoothing=False,allow_seam_splits=False)
    for i,ratio in enumerate([.34,.128,.049],1):
        case=copy_lod(obj)
        remove_where(case,lambda mid:mid in optic_ids)
        target=max(2200,int(case.get_triangle_count()*ratio))
        u.GeometryScript_MeshRepair.weld_mesh_edges(case,u.GeometryScriptWeldEdgesOptions(tolerance=.00001,only_unique_pairs=True))
        u.GeometryScript_MeshSimplification.apply_simplify_to_triangle_count(case,target,simpl)
        u.GeometryScript_MeshEdits.append_mesh(case,level0,u.Transform(),True)
        result=counts(case)
        log(('EOTH LOD',i,case.get_triangle_count(),result))
        if any(result.get(str(id))!=before.get(str(id)) for id in optic_ids) or set(before)-set(result):
            raise RuntimeError('Preserve every original section including the optics')
        opt=u.GeometryScriptCopyMeshToAssetOptions(enable_recompute_normals=False,enable_recompute_tangents=True,enable_remove_degenerates=False,replace_materials=False,emit_transaction=False)
        _,status=G.copy_mesh_to_static_mesh(case,obj,opt,u.GeometryScriptMeshWriteLOD(lod_index=i))
        if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('LOD write failed')
        cfg=st.get_lod_build_settings(obj,i)
        for key,v in [('generate_lightmap_u_vs',False),('use_full_precision_u_vs',True),('use_high_precision_tangent_basis',True),('remove_degenerates',False),('recompute_normals',False),('recompute_tangents',True)]:
            cfg.set_editor_property(key,v)
        st.set_lod_build_settings(obj,i,cfg)
        del case
    if not st.set_lod_screen_sizes(obj,[1.,.072,.032,.013]):raise RuntimeError('Screen sizes rejected')
    result=dict(meta=meta(obj),levels=[full(copy_lod(obj,i))for i in range(st.get_lod_count(obj))],screens=list(st.get_lod_screen_sizes(obj)))
    dump(W/'optic_generated.json',result)
    if old['meta']!=result['meta'] or old['levels'][0]!=result['levels'][0]:raise RuntimeError('Keep original LOD0, bindings, sockets and collision')
    if len(result['levels'])!=4:raise RuntimeError('Incomplete levels')
    for i,record in enumerate(result['levels']):
        active=record['per_material']
        if set(active)!=set(before) or any(before[str(k)]!=active[str(k)]for k in optic_ids):raise RuntimeError('Altered lens surfaces '+str(i))
        if i and record['tris']>=result['levels'][i-1]['tris']:raise RuntimeError('Non-descending LOD')
    persist(obj)
    dump(stage.parent/'Release/EOTH.json',dict(mesh=paths['EOTH'],before=old,after=result,protected_materials=sorted(optic_ids)))
    log(('SAVED EOTH',[x['tris']for x in result['levels']]))
optic()
