"""Verify aperture projection against actual animated, skinned Blender surfaces."""
from pathlib import Path
import bpy,numpy as np, math, json
job=Path(__file__).resolve().parents[3]/'Work/PKM_ReloadClean_R9_20261229'
bpy.ops.wm.open_mainfile(filepath=str(job/'PKM_ReloadClean_R9.blend'),load_ui=False)
sc=bpy.context.scene
results={}
for take,tag in enumerate(('Jason','Kaitlin')):
 actor=bpy.data.objects['PKM / '+tag]
 limb=np.load(job/(tag+'_rim.npz'))
 ids=np.stack((limb['L'],limb['R']))
 pts=np.empty((len(actor.data.vertices),3),np.float32)
 edges=[]
 for i in range(583):
  sc.frame_set(take*600+i)
  graph=bpy.context.evaluated_depsgraph_get()
  mesh=actor.evaluated_get(graph)
  M=np.array(sc.camera.matrix_world.inverted()@mesh.matrix_world)
  mesh.data.vertices.foreach_get('co',pts.ravel())
  camera=(pts[ids]@M[:3,:3].T+M[:3,3])*100.
  terms=[]
  for vfov in [68.,75.]:
   d=-camera[:,:,2]
   y=d*math.tan(math.radians(.5*vfov))
   # Positive margin means the open boundary lies outside the camera frustum.
   margin=np.maximum.reduce([abs(camera[:,:,1])-y,abs(camera[:,:,0])-y*16./9.,sc.camera.data.clip_start*100.-d])
   terms.append(margin.min(1))
  edges.append(terms)
 xx=np.array(edges)
 print(tag,'minima cm',np.min(xx,axis=0),'frames',np.argmin(xx,axis=0),flush=True)
 results[tag]=dict(frames=len(edges),rim_samples_per_side=ids.shape[1],vertical_angles=[68,75],min_cm_left_right=xx.min(0).round(4).tolist(),visible_frames=np.flatnonzero(xx.min((1,2))<0).tolist())
(job/'aperture.json').write_text(json.dumps(results,indent=2))
