from pathlib import Path
import bpy, math, json
import numpy as np
out=Path(__file__).resolve().parents[2]/'Work'/Path(__file__).parent.name
bpy.ops.wm.open_mainfile(filepath=str(out/'Sculpt.blend'))
uv=np.load(out/'uv.npy')
data=np.load(out/'geometry.npz')
labels=data['labels']
slices=[]
start=0
for label in labels:
    o=bpy.data.objects[str(label)]
    # Resolve the narrow rear-lit seam on the long border without changing UV winding.
    if o.name.startswith('04.02 '):o.location.z+=.00342*4.55
    if o.name.startswith('02.05 '):
        for vert in o.data.vertices:
            worldx=(vert.co.x+o.location.x)/.00342+422.5
            vert.co.z-=.00342*max(0.,worldx-573.)*.51
    me=o.data
    n=len(me.polygons)
    layer=me.uv_layers.new(name="UV_Art")
    a=uv[start:start+n]
    layer.data.foreach_set('uv',np.ascontiguousarray(a,dtype=np.float32).ravel())
    raw=np.empty(n*6,dtype='f')
    layer.data.foreach_get('uv',raw)
    assert np.allclose(a.astype('f'),raw.reshape(n,3,2))
    me.update()
    me.calc_tangents(uvmap=layer.name)
    co=np.array([v.co[:] for v in me.vertices])
    co=(co+np.array(o.location))*500
    cn=np.array([c.vector[:] for c in me.corner_normals])
    ta=np.array([l.tangent[:] for l in me.loops])
    if np.min(np.linalg.norm(ta,axis=1))<.5:print('Zero tangent',label)
    signs=np.array([l.bitangent_sign for l in me.loops])
    v=np.array([l.vertex_index for l in me.loops])
    byEdge={}
    for p in me.polygons:
        for ci in range(3):
            j=p.loop_start+ci; k=p.loop_start+(ci+1)%3
            edge=me.loops[j].edge_index
            endpoints=(a[p.index,ci],a[p.index,(ci+1)%3])
            if v[j]>v[k]:endpoints=endpoints[::-1]
            if edge in byEdge:
                if np.max(np.abs(np.asarray(endpoints)-byEdge[edge]))>1.e-7:me.edges[edge].use_seam=True
            else:byEdge[edge]=endpoints
    # store exact per-corner Mikk basis
    rows=np.column_stack((co[v],cn,ta,signs,a.reshape(-1,2),np.full(n*3,o['finish']),np.full(n*3,o['atlas'])))
    slices.append(rows)
    start+=n
    me.free_tangents()
data=np.vstack(slices).astype('<f4')
print('Baking input',data.shape, np.isfinite(data).all())
data.tofile(out/'bake.bin')
bpy.ops.wm.save_as_mainfile(filepath=str(out/'Layout.blend'))
