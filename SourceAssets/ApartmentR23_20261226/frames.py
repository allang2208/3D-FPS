import importlib,bpy,numpy as np
def export_frame(o,k,outdir):
    me=o.data
    me.calc_tangents(uvmap=me.uv_layers[0].name)
    n=np.array([n.vector[:] for n in me.corner_normals],dtype=np.float32)
    t=np.array([l.tangent[:] for l in me.loops],dtype=np.float32)
    lengths=np.linalg.norm(np.cross(t,n),axis=1)
    mask=np.where(~np.isfinite(lengths)|(lengths<.5))[0]
    tb=np.array([l.bitangent[:] for l in me.loops],dtype=np.float32)
    for li in mask:
        i=int(li//3)
        f=me.polygons[i]
        q=np.array([me.vertices[j].co[:] for j in f.vertices],dtype=np.float64)
        st=np.array([me.uv_layers[0].data[j].uv[:] for j in f.loop_indices],dtype=np.float64)
        grad=np.linalg.pinv(st[1:]-st[0])@(q[1:]-q[0])
        normal=n[li].astype(np.float64)
        if np.linalg.norm(normal)<.6:raise RuntimeError((k,li,normal,q))
        normal/=np.linalg.norm(normal)
        u=np.cross(normal,np.cross(grad[0],normal))
        if np.linalg.norm(u)<1.e-10:u=np.cross(grad[1],normal)
        if np.linalg.norm(u)<1.e-10:u=np.cross(normal,np.eye(3)[np.argmin(np.abs(normal))])
        u/=np.linalg.norm(u)
        v=np.cross(normal,u)
        t[li]=u;tb[li]=v if np.dot(v,grad[1])>0 else -v
    lengths=np.linalg.norm(np.cross(t,n),axis=1)
    if not np.isfinite(lengths).all() or lengths.min()<.5:raise RuntimeError('Invalid basis '+k)
    if True:
        bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o
        exporter=importlib.import_module('io_scene_fbx.export_fbx_bin')
        standard=exporter.elem_data_single_float64_array
        written=set()
        def emit(element,field,array):
            if field in (b'Tangents',b'Binormals') and field not in written and len(mask):
                written.add(field)
                updated=array.copy().reshape((-1,3))
                ref=t if field==b'Tangents' else tb
                valid=np.flatnonzero(lengths>.99)[::50]
                valid=valid[np.linalg.norm(updated[valid],axis=1)>.9]
                if len(valid) and np.median(np.sum(updated[valid]*ref[valid],axis=1))<.99:raise ValueError('FBX coordinate convention changed')
                updated[mask]=ref[mask]
                array=updated.ravel()
            return standard(element,field,array)
        exporter.elem_data_single_float64_array=emit
        try:
            bpy.ops.export_scene.fbx(filepath=str(outdir/(k+'.fbx')),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',bake_anim=False,mesh_smooth_type='FACE',use_tspace=True,add_leaf_bones=False)
        finally:exporter.elem_data_single_float64_array=standard
        if len(mask) and len(written)!=2:raise RuntimeError('Missing FBX tangent pair')
    return len(mask)
