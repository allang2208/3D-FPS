"""Keep all R3 body LOD triangles in place and detach only the old mount contact insert."""
from pathlib import Path
import bpy,sys,numpy as np,json
batch,src=[Path(p).resolve() for p in sys.argv[sys.argv.index('--')+1:][:2]]
bpy.ops.wm.open_mainfile(filepath=str(src/'RL01_Master.blend'),load_ui=False,use_scripts=False)
receipt=json.loads((src/'RL01_manifest.json').read_text())
for j,size in enumerate(receipt['body_triangles']):
    o=bpy.data.objects['SM_RL01_M4_1_LOD'+str(j)]
    m=o.data
    m.calc_loop_triangles()
    xyz=np.empty(len(m.vertices)*3,'f');m.vertices.foreach_get('co',xyz)
    tri=np.empty(len(m.loop_triangles)*3,'i');m.loop_triangles.foreach_get('vertices',tri)
    corners=np.empty_like(tri);m.loop_triangles.foreach_get('loops',corners)
    order=corners[:size*3]
    ids,inv=np.unique(tri[:size*3],return_inverse=True)
    no=np.empty(len(m.loops)*3,'f');m.corner_normals.foreach_get('vector',no)
    uv=np.empty(len(m.loops)*2,'f');m.uv_layers.active.data.foreach_get('uv',uv)
    p=xyz.reshape(-1,3)[ids]*[-1000,1000,-1000]+[-43.7,0,0]
    n=no.reshape(-1,3)[order].reshape(-1,3,3)*[-1,1,-1]
    np.savez(batch/('stock%d.npz'%j),p=p,f=inv.reshape(-1,3),n=n,uv=uv.reshape(-1,2)[order].reshape(-1,3,2))
