"""Read the unposed R4 master. Only bind-space data is needed by the fitter."""
import os,json,bpy,numpy as np
from pathlib import Path
work=Path(os.environ['DN_WORK'])
buf={}; pieces=[]
for col in bpy.context.scene.collection.children:
    for ob in col.objects:
        if ob.type!='MESH':continue
        k=ob.name; me=ob.data
        def get(group,name,width,dtype='f'):
            a=np.empty((len(group),width),dtype=dtype)
            group.foreach_get(name,a.ravel())
            return a
        buf[k]=get(me.vertices,'co',3).astype(float)*1000
        buf[k+'|edge']=get(me.edges,'vertices',2,'i')
        if me.uv_layers:
            me.calc_loop_triangles()
            loops=get(me.loop_triangles,'loops',3,'i')
            buf[k+'|tri']=get(me.loops,'vertex_index',1,'i').ravel()[loops]
            buf[k+'|uv']=get(me.uv_layers.active.data,'uv',2)[loops]
        info=dict(name=k,group=int(col.name[:2]),key=ob.get('piece',''),material=me.materials[0].name[4:])
        pieces.append(info)
np.savez(work/'patterns.npz',**buf)
(work/'patterns.json').write_text(json.dumps(pieces,indent=2))
print('Cut',len(pieces),'pieces')
