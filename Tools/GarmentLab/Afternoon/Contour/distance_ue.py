"""Write both manually authored levels using the incoming mesh's slots."""
for level in [1,2]:
    d=json.loads((out/(globals().get('level_base','WhiteDragon')+'_LOD%d.json'%level)).read_bytes())
    vertices=u.GeometryScriptSimpleMeshBuffers(vertices=[u.Vector(*x) for x in d['positions']],
        normals=[u.Vector(*x) for x in d['normals']],uv0=[u.Vector2D(*x) for x in d['uv']],
        triangles=[u.IntVector(*x)for x in d['triangles']])
    proxy=u.DynamicMesh()
    u.GeometryScript_MeshEdits.append_buffers_to_mesh(proxy,vertices,0,True)
    if proxy.get_triangle_count()!=len(d['triangles']):raise RuntimeError('R8 LOD triangle import '+str(level))
    B.copy_bones_from_mesh(native,proxy)
    B.mesh_create_bone_weights(proxy)
    bones=[byname[k]for k in d['bones']]
    for i,bind in enumerate(d['weights']):
        B.set_vertex_bone_weights(proxy,i,[u.GeometryScriptBoneWeight(bone_index=bones[k],weight=w)for k,w in bind])
    for i,slot in enumerate(d['slots']):
        if slot:u.GeometryScript_Materials.set_triangle_material_id(proxy,i,slot,True)
    _,status=G.copy_mesh_to_skeletal_mesh(proxy,target_mesh,options,u.GeometryScriptMeshWriteLOD(lod_index=level))
    if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('R8 LOD install '+str(level))
    build=S.get_lod_build_settings(target_mesh,level)
    build.set_editor_property('use_full_precision_u_vs',True)
    build.set_editor_property('recompute_normals',False)
    S.set_lod_build_settings(target_mesh,level,build)
    u.log('AFTERNOON_AUTHORED level '+str(level)+' tris '+str(proxy.get_triangle_count()))
