"""Read the real rendered LODs and section mapping in this publication batch."""
edition='Bias' if globals().get('bias_batch') else 'Stride' if globals().get('stride_batch') else 'Tide' if globals().get('tide_batch') else 'Contour'
mesh=load(dest+'/SK_Afternoon_WhiteDragon_'+edition+'_Kaitlin')
details=dict(asset=mesh.get_path_name(),skeleton=mesh.skeleton.get_path_name(),lods=[],
             materials=[dict(name=str(m.material_slot_name),asset=m.material_interface.get_path_name()) for m in mesh.materials])
if details['skeleton']!=donor.skeleton.get_path_name():raise RuntimeError('Kaitlin skeleton mismatch')
for lod in range(S.get_lod_count(mesh)):
    dm,status=G.copy_mesh_from_skeletal_mesh(mesh,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(
        apply_build_settings=False,request_tangents=False),u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA,lod_index=lod))
    ids=[S.get_lod_material_slot(mesh,lod,i) for i in range(S.get_num_sections(mesh,lod))]
    stats=dict(level=lod,triangles=dm.get_triangle_count(),vertices=dm.get_vertex_count(),material_ids=ids)
    details['lods'].append(stats)
    (batch/'lods.json').write_text(json.dumps(details,indent=2))
    u.log('AFTERNOON_LOD '+str(stats))
    if status!=u.GeometryScriptOutcomePins.SUCCESS or stats['triangles']==0 or not ids or min(ids)<0 or max(ids)>=len(details['materials']):
        raise RuntimeError('Invalid material section or empty mesh in level '+str(lod))
    if set(ids)!=set(range(6)):raise RuntimeError('Incomplete material set '+str(lod))
if len(details['lods'])!=3:raise RuntimeError('Expected three authored levels')
