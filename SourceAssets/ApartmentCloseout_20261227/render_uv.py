# UStaticMesh::GetNumTexCoords reads FStaticMeshLODResources. The editor UV
# authoring API only sees imported source descriptions, not generated LODs.
snapshot=read(base/'pass02/scene.json')['meshes']
values={}
for path,mesh in snapshot.items():
    obj=load(path)
    vals=[obj.get_num_tex_coords(i) for i in range(len(mesh['tris']))]
    if any(obj.get_num_triangles(i)!=n for i,n in enumerate(mesh['tris'])):raise RuntimeError(path)
    values[path]=vals
write(dest/'render_uv.json',values)
report(('render_uv',len(values),sum(len(v) for v in values.values()),sum(not min(v) for v in values.values())))
