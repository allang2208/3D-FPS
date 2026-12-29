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
def sections(i):
 sc.frame_set(i)
 d=bpy.context.evaluated_depsgraph_get()
 tag='Kaitlin' if i>=600 else 'Jason'
 arm=bpy.data.objects['PKM / '+tag]
 mesh=arm.evaluated_get(d)
 af=triangles(mesh);ap=coords(mesh)
 labels=idmap[tag][af[:,0]]
 out={}
 for o in parts:
  if o.hide_render:continue
  mesh=o.evaluated_get(d);f=triangles(mesh)
  p=coords(mesh)
  lo=p.min(0);hi=p.max(0)
  test=np.all((ap>=lo-.005)&(ap<=hi+.005),axis=1)
  face_ids=np.flatnonzero(test[af].any(1))
  if len(face_ids)==0:continue
  xf=af[face_ids]
  bbox=ap[xf].reshape(-1,3)
  take=np.all((p[f].max(1)>bbox.min(0))&(p[f].min(1)<bbox.max(0)),axis=1)
  if not take.any():continue
  a=BVHTree.FromPolygons(ap,xf,all_triangles=True)
  b=BVHTree.FromPolygons(p,f[take],all_triangles=True)
  pairs=a.overlap(b)
  if not pairs:continue
  ids=np.unique([t[0] for t in pairs])
  tags,n=np.unique(labels[face_ids[ids]],return_counts=True)
  out[o.name.split('PKM   /   ')[1]]={k:int(c) for k,c in zip(tags,n)}
 return out
idmap={name:classify(bpy.data.objects['PKM / '+name]) for name in ('Jason','Kaitlin')}
args=sys.argv[sys.argv.index('--')+1:]
table={}
for i in map(int,args):
 table[i]=sections(i)
 print(i,table[i],flush=True)
(job/'contact_detail.json').write_text(json.dumps(table,indent=2))
