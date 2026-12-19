import bpy,numpy as np
from pathlib import Path
w=Path(__file__).resolve().parents[2]/'Work'/Path(__file__).resolve().parent.name
bpy.ops.wm.open_mainfile(filepath=str(w/'fire/scene.blend'))
o=bpy.data.objects['DE50X_Display'];me=o.data
co=np.empty((len(me.vertices),3),'f');me.vertices.foreach_get('co',co.ravel());edges=np.empty((len(me.edges),2),'i');me.edges.foreach_get('vertices',edges.ravel())
tr=np.load(w/'fire/trigger.npz')
print(co.shape,co.min(0),co.max(0),co[tr['ids'][0]],tr['start'][0],o.name)
np.savez(w/'fire/display.npz',co=co,edges=edges)
