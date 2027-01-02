"""Retain the accepted internal cap triangles only. The workpiece, exterior,
boundary, UV and face normals still come from the factory's own solver."""
import json
from pathlib import Path
import numpy as np
def align(mesh,slot,pivot):
    data=json.loads((Path.cwd()/'caps.json').read_bytes())[slot]
    old=np.empty(len(mesh.loops),dtype='i4')
    mesh.loops.foreach_get('vertex_index',old);indices=old.reshape(-1,3)
    x=np.empty(len(mesh.vertices)*3,dtype='f4')
    mesh.vertices.foreach_get('co',x);v=x.reshape(-1,3)
    smooth=np.empty(len(mesh.polygons),dtype=bool);mesh.polygons.foreach_get('use_smooth',smooth)
    n=np.empty(len(mesh.loops)*3,dtype='f4');mesh.attributes['SurfaceNormal'].data.foreach_get('vector',n)
    uv=np.empty(len(mesh.loops)*2,dtype='f4');mesh.uv_layers[0].data.foreach_get('uv',uv)
    ready=np.flatnonzero(~smooth)
    if ready.tolist()!=[i for i,*_ in data]:raise ValueError(slot)
    if set(indices[ready].ravel())!=set(i for _,f,a,t in data for i in f):raise ValueError(slot)
    for i,face,axis,offset in data:
        indices[i]=face
        for j,idx in enumerate(face):
            p=v[idx]+np.asarray(pivot,dtype='f4')
            if abs(p[axis]-offset)>.000003:raise ValueError(slot)
            uv.reshape(-1,3,2)[i,j]=[.5+float(p[k])*.1 for k in range(3)if k!=axis]
    mesh.clear_geometry()
    mesh.from_pydata(v.tolist(),[],indices.tolist())
    mesh.polygons.foreach_set('use_smooth',smooth)
    mesh.update()
    layer=mesh.uv_layers.new(name='UVMap',do_init=False)
    layer.data.foreach_set('uv',uv)
    for i in ready:n.reshape(-1,3,3)[i]=mesh.polygons[int(i)].normal[:]
    attr=mesh.attributes.new('SurfaceNormal',type='FLOAT_VECTOR',domain='CORNER')
    attr.data.foreach_set('vector',n)
    mesh.update()
