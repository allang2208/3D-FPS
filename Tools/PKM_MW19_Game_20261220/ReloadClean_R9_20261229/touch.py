"""Check contact bands of the bare fingers and forearms in the Blender file, without changing the rig."""
from pathlib import Path
import sys,bpy,json,os
import numpy as np
from mathutils.bvhtree import BVHTree
base=Path(__file__).resolve().parents[3]
job=base/'Work/PKM_ReloadClean_R9_20261229'
bpy.ops.wm.open_mainfile(filepath=str(job/'PKM_ReloadClean_R9.blend'),load_ui=False)
sc=bpy.context.scene
rig=bpy.data.objects['PKM_Manny_Rig']
parts=[o for o in sc.objects if o.type=='MESH' and o.name.startswith('PKM   /   ') and not any(k in o.name for k in ('Belt','CaseLacquer','CopperJacket'))]
def triangles(ob):
 f=np.empty((len(ob.data.loop_triangles),3),np.int32)
 ob.data.loop_triangles.foreach_get('vertices',f.ravel())
 return f
def coords(o):
 p=np.empty((len(o.data.vertices),3),'f')
 o.data.vertices.foreach_get('co',p.ravel())
 return p
def classify(hand):
 bones=[g.name for g in hand.vertex_groups]
 tags=[]
 for v in hand.data.vertices:
  group=bones[max(v.groups,key=lambda g:g.weight).group]
  short=group.split('_')[0]
  tags.append(group[-1]+'.'+short)
 return np.array(tags)
labels=classify(bpy.data.objects['PKM / Jason'])
for i,side,bone in [(j,side,bone) for j,side,bone in [(0,'l','WPN_root'),(0,'r','WPN_root'),(82,'r','WPN_root'),(139,'l','PKM_Cover'),(151,'l','PKM_Cover'),(202,'r','PKM_Box'),(215,'r','PKM_Box'),(311,'r','New_PKM_Box'),(346,'r','WPN_root'),(355,'r','WPN_root'),(380,'r','WPN_root'),(414,'r','PKM_Cover'),(455,'r','WPN_root')]]:
 sc.frame_set(i)
 dg=bpy.context.evaluated_depsgraph_get()
 arm=bpy.data.objects['PKM / Jason'].evaluated_get(dg)
 af=triangles(arm);ap=coords(arm)
 G=rig.pose.bones[bone]
 # Convert via reference basis of the production rig tracked for the clip.
 g=np.load(job/'reload.npy')[i]
 ix=list(np.load(job/'reload_edit.npz')['names']).index(bone)
 rot=g[ix,:3,:3]/100.
 def local(x):return (x*[100.,-100.,100.]-g[ix,:3,3])@rot
 for o in parts:
  if o.hide_render:continue
  m=o.evaluated_get(dg);p=coords(m);f=triangles(m)
  a=BVHTree.FromPolygons(ap,af,all_triangles=True)
  b=BVHTree.FromPolygons(p,f,all_triangles=True)
  contacts=a.overlap(b)
  if not contacts:continue
  ids=np.unique(np.array(contacts)[:,0]);vs=af[ids];lbs=labels[vs[:,0]]
  for nm in np.unique(lbs):
   if nm[0]!=side:continue
   pts=ap[vs[lbs==nm]].mean(1)
   y=local(pts)
   print(i,nm,o.name.split('/')[-1].strip()[:10],len(y),y.min(0).round(2),y.max(0).round(2))
