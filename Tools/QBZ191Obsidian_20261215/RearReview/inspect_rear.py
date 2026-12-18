"""Rear-area artwork review. All coordinates below refer to the illustration."""
from pathlib import Path
import os,sys,json,math
import bpy,bmesh
import numpy as np
from mathutils import Vector,Matrix
root=Path('D:/FPS3D/FPSGAME')
name='QBZ191Obsidian_20261215'
art=Path('F:/FPSGAMEData/ArtProduction')/name
w=root/'Work'/name/'RearReview'
scenePath=w/'Blend/QBZ191_Obsidian_V5_1.blend'
T=Matrix(json.loads((art/'V5/Inputs/base_pose.json').read_text())['T'])
def imagecoords(ob):
 vertices=np.zeros((len(ob.data.vertices),3),np.float32)
 ob.data.vertices.foreach_get('co',vertices.ravel())
 a=np.array(T.inverted()@ob.matrix_world)
 x,y,z=(vertices@a[:3,:3].T+a[:3,3]).T
 return np.column_stack((922+y*1502,342.4-(z-.060775)*1502,(x-.000688)*1502))
def groups(ob):
 pts=imagecoords(ob)
 edges=np.empty((len(ob.data.edges),2),np.int32)
 ob.data.edges.foreach_get('vertices',edges.ravel())
 par=list(range(len(pts)))
 def head(i):
  while par[i]!=i:
   par[i]=par[par[i]];i=par[i]
  return i
 for i,j in edges.tolist():
  u,v=head(i),head(j)
  if u!=v:par[max(u,v)]=min(u,v)
 out={}
 for i in range(len(pts)):out.setdefault(head(i),[]).append(i)
 return pts,out.values()
def local_ornament(ob):
 points,grps=groups(ob)
 chosen=[]
 for ids in grps:
  q=points[ids];lo=q.min(0);hi=q.max(0)
  if hi[0]<878 or lo[0]>1100 or lo[2]>-33.8:continue
  print(ob.name,len(q),lo.round(1).tolist(),hi.round(1).tolist(),flush=True)
  if lo[0]>940 and hi[0]<1000 and 310<lo[1]<315 and 322<hi[1]<325 and lo[2]<-49 and hi[2]<-21:
   chosen.extend(ids)
 return chosen
def remove_preview_part(ob,indices):
 bm=bmesh.new();bm.from_mesh(ob.data);bm.verts.ensure_lookup_table()
 bmesh.ops.delete(bm,geom=[bm.verts[i] for i in indices],context='VERTS')
 bm.to_mesh(ob.data);bm.free();ob.data.update()
def studio():
 sc=bpy.context.scene
 pref=bpy.context.preferences.addons['cycles'].preferences;pref.compute_device_type='OPTIX';pref.get_devices()
 for dev in pref.devices:dev.use=dev.type=='OPTIX'
 sc.cycles.device='GPU' if any(d.type=='OPTIX' for d in pref.devices) else 'CPU'
 sc.render.resolution_x=1300;sc.render.resolution_y=760;sc.render.resolution_percentage=100
 sc.cycles.samples=14;sc.cycles.use_denoising=True
 bpy.context.preferences.filepaths.save_version=0
 cam=sc.camera
 def shot(n,axis,at,span):
  x,y,z=at;focus=T@Vector((z/1502+.000688,(x-922)/1502,(342.4-y)/1502+.060775))
  N=(T.to_3x3()@Vector(axis)).normalized()
  up=(T.to_3x3()@Vector((0,0,1))).normalized()
  X=up.cross(N).normalized()
  cam.location=focus+N*1.4;cam.rotation_euler=Matrix((X,N.cross(X),N)).transposed().to_euler()
  cam.data.ortho_scale=span/1502
  sc.render.filepath=str(w/(n+'.png'))
  bpy.ops.render.render(write_still=True)
 return shot

if __name__=='__main__':
 fb=w/'Exports/SK_QBZ191_Obsidian_Manny.fbx'
 bpy.ops.wm.read_factory_settings(use_empty=True)
 bpy.ops.import_scene.fbx(filepath=str(fb),use_anim=False,use_image_search=False)
 bpy.context.view_layer.update()
 obs=bpy.data.objects['OBS_01'];triangles=len(obs.data.loop_triangles)
 assert triangles==38424 and not local_ornament(obs)
 bpy.ops.wm.open_mainfile(filepath=str(scenePath),load_ui=False)
 ob=next(ob for ob in bpy.context.scene.objects if ob.name.startswith('01 ') and ob.get('SOURCE_SLOT'))
 assert not local_ornament(ob) and len(ob.data.loop_triangles)==triangles
 assert all(len(n.image.packed_files) for m in ob.data.materials for n in m.node_tree.nodes if n.type=='TEX_IMAGE')
 info=json.loads((w/'repair.json').read_text(encoding='utf-8'))
 info['fbx_body_triangles']=triangles;info['remaining_ornaments']=0
 (w/'repair.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8')
 print('BODY_OK',info,flush=True)
 shot=studio()
 shot('AfterRear',(-1,.88,.628),(967,330,-15),268)
 shot('AfterSide',(-1,0,.01),(960,325,-11),212)
 shot('AfterPlan',(-.002,0,1),(960,325,-2),269)
