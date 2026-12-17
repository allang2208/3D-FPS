"""Close residual visual seams in Blender shape-key poses, keeping the library rest transforms fixed."""
import numpy as np
from mathutils.bvhtree import BVHTree
from variants import geo_info
def conform(v,parts,slots,ctrl,drv,side):
 import bpy
 def setslot(fam,index):
  ctrl[fam]=index;ctrl.update_tag()
  bpy.context.view_layer.update()
  deps=bpy.context.evaluated_depsgraph_get()
  deps.update();return deps
 for fam,group in [('Optic','05  Bridge'),('Spur','01  Spine'),('Side',side.name),('Pad','00.3  Native base')]:
  orig=v.sc.objects[group]
  for i,opt in enumerate(slots[fam]):
   deps=setslot(fam,i+1)
   alt=orig.evaluated_get(deps)
   guest=parts[opt][0].evaluated_get(deps)
   test,vc,t,lo,hi=geo_info(guest)
   _,a,tri,_,_=geo_info(alt)
   basis=np.array([p.co for p in orig.data.vertices])
   step=np.zeros_like(a)
   x,y,z=basis.T
   if fam=='Optic':
    step[:,2]=np.clip((z+.023)/.018,0,1)
    step[(x<.016)|(x>.180),2]=0
   if fam=='Spur':
    step[:,2]=0.
    step[v.edges(orig)[4][1],2]=-1.
    step[(x<.19)|(abs(y)>.018),2]=0
   if fam=='Pad':step[:,1]=np.sign(y)*np.clip((-x-.15)/.06,0,1)*np.clip((z+.081)/.02,0,1)
   if fam=='Side':step[:,1]=-np.clip((y-.020)/.007,0,1)
   filtertri=((a[tri].max(1)>lo-.013)&(a[tri].min(1)<hi+.013)).all(axis=1)
   t0=tri[filtertri]
   def hit(d):return len(test.overlap(BVHTree.FromPolygons(a+d*step,t0,all_triangles=True)))>0
   inf=0.;sup=.010 if fam=='Spur' else .0038;start=hit(0)
   if hit(sup)==start:print('CONTACT no transition',opt,flush=True);setslot(fam,0);continue
   for j in range(15):
    mid=(inf+sup)/2
    if hit(mid)==start:inf=mid
    else:sup=mid
   amount=(sup+.000004 if start else inf-.000004)
   if not orig.data.shape_keys:orig.shape_key_add(name='Basis')
   block=orig.shape_key_add(name='Seat  /  '+opt,from_mix=False)
   block.data.foreach_set('co',(basis+step*amount).astype(np.float32).ravel())
   drv(block,'value',fam,'1.0 if slot=='+str(i+1)+' else 0.0')
   print('CONTACT',opt,'bound',flush=True);setslot(fam,0)
