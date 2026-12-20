"""Raven authoring in centimetres. Positive X faces the beak, negative Y is anatomical right."""
import sys, bpy, bmesh, numpy as np, math, json
from mathutils import Vector as V,Matrix
from math import sin,cos,pi,tau,atan2,sqrt,exp
from pathlib import Path
out=Path(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
sc=bpy.context.scene
sc.unit_settings.system='METRIC';sc.unit_settings.scale_length=.01
src=np.load(out/'surface.npz')
v=src['co'].astype(float);tri=src['tri'];uv=src['uv'].copy();uv[:,1]=1-uv[:,1]
m=bpy.data.meshes.new('Raven casting')
m.from_pydata(v.tolist(),[],tri.tolist());m.update()
m.uv_layers.new(name='Original');m.uv_layers.new(name='Relief')
m.uv_layers[0].data.foreach_set('uv',uv[tri].flatten())
bronze,eyes,crack=[bpy.data.materials.new(n) for n in ['M_BW_Bronze','M_BW_Amber','M_BW_Break']]
for mat in (bronze,eyes,crack):mat.use_nodes=True
eyes.diffuse_color=(.67,.22,.018,1.);crack.diffuse_color=(.15,.075,.036,1.)
nodes=bronze.node_tree.nodes;link=bronze.node_tree.links.new;bs=nodes.get('Principled BSDF')
for idx,typ in enumerate(('D','ORM','N')):
 t=nodes.new('ShaderNodeTexImage');t.location=(-630,370-310*idx)
 t.image=bpy.data.images.load(str(out/('T_BW_'+typ+'.png')))
 t.image.filepath='//T_BW_'+typ+'.png'
 if idx:t.image.colorspace_settings.name='Non-Color'
 if idx==0:link(t.outputs[0],bs.inputs['Base Color'])
 if idx==1:
  sep=nodes.new('ShaderNodeSeparateColor');sep.location=(-250,0);link(t.outputs[0],sep.inputs[0])
  link(sep.outputs[1],bs.inputs['Roughness']);link(sep.outputs[2],bs.inputs['Metallic'])
 if idx==2:
  inv=nodes.new('ShaderNodeVectorMath');inv.operation='MULTIPLY_ADD';inv.inputs[1].default_value=(1,-1,1);inv.inputs[2].default_value=(0,1,0);inv.location=(-340,-340)
  nm=nodes.new('ShaderNodeNormalMap');nm.location=(-140,-330)
  link(t.outputs[0],inv.inputs[0]);link(inv.outputs[0],nm.inputs[1]);link(nm.outputs[0],bs.inputs['Normal'])
bm=bmesh.new();bm.from_mesh(m)
bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00025)
bmesh.ops.delete(bm,geom=[x for x in bm.verts if not x.link_faces],context='VERTS')
for face in bm.faces:face.smooth=True
def addface(mesh,points,tex,mat,tag=None,smooth=True):
 f=mesh.faces.new(points);f.material_index=mat;f.smooth=smooth
 for i,l in enumerate(f.loops):
  l[mesh.loops.layers.uv['Original']].uv=(tex[i][0],1.-tex[i][1])
  if tag:l[mesh.loops.layers.uv['Relief']].uv=(tag[i][0],1.-tag[i][1])
 return f
# Seat opposing cups just above the actual scanned eye sockets. +u is tangent toward the beak.
def ocular(side):
 normal=V((.54,side*.842,.018)).normalized()
 across=V((-side*normal.y,side*normal.x,0)).normalized()*-1
 up=V((0,0,1))
 origin=V(((.2146-.026)*530,side*.0385*530,(.389827+.1484)*530))
 count=80
 def shell(rad,depth,style):
  return [bm.verts.new(origin+normal*depth+across*(rad*cos(a))+up*(rad*sin(a)*style-.13*rad*cos(a))) for a in [tau*j/count for j in range(count)]]
 profile=[(.14,4.16,1.),(1.65,3.98,1.),(3.22,3.24,1.),(4.55,2.05,.99),(5.44,1.21,.96),(5.91,1.13,.91),(6.3,1.58,.92),(6.81,1.76,.91),(7.2,1.53,.90),(7.76,1.04,.88),(8.8,.19,.84),(10.4,-1.32,.80),(11.4,-4.44,.78)]
 for j,(r,z,sty) in enumerate(profile):
  row=shell(r,z,sty)
  if j:
   for i in range(count):
    a,b=tau*(i-1)/count,tau*i/count
    p=[last[i-1],row[i-1],row[i],last[i]]
    tex=[(.5+.04*rr*cos(t),.5+.04*rr*sin(t)) for rr,t in ((rr0,a),(r,a),(r,b),(rr0,b))]
    # Tangent toward the beak cross up points to -Y
    if side==1:p.reverse();tex.reverse()
    addface(bm,p,tex,1)
  else:addface(bm,row if side==-1 else row[::-1],[(.5+.0001*cos(tau*i/count),.5+.0001*sin(tau*i/count)) for i in range(count)],1)
  last=row;rr0=r
for sign in (-1,1):ocular(sign)
bm.normal_update()
def hulls(name,pts,bands):
 result=[]
 for i,part in enumerate(bands):
  if len(part)<8:continue
  tmp=bmesh.new();pts3=pts[part]
  # Convex proxy from support points rather than the entire fan.
  u=np.arange(62)+.5;z=1-2*u/62;phi=u*2.399963
  dirs=np.array([np.sqrt(1-z*z)*np.cos(phi),np.sqrt(1-z*z)*np.sin(phi),z])
  for q in pts3[np.unique((pts3@dirs).argmax(0))]:tmp.verts.new(q)
  bmesh.ops.convex_hull(tmp,input=list(tmp.verts))
  mesh=bpy.data.meshes.new('UCX_'+name+'_%02d'%i);tmp.to_mesh(mesh);tmp.free()
  obj=bpy.data.objects.new(mesh.name,mesh);sc.collection.objects.link(obj);result.append(obj)
 return result
def write(mesh,kind,materials):
 name='SM_BW_'+kind
 # Repair zero length tangent bases on the export copy only.
 mesh=mesh.copy()
 bmesh.ops.dissolve_degenerate(mesh,edges=list(mesh.edges),dist=.001)
 bmesh.ops.triangulate(mesh,faces=[f for f in mesh.faces if len(f.verts)>3])
 bmesh.ops.delete(mesh,geom=[f for f in mesh.faces if f.calc_area()<.000025],context='FACES')
 bmesh.ops.delete(mesh,geom=[v for v in mesh.verts if not v.link_faces],context='VERTS')
 mesh.normal_update()
 layer=mesh.loops.layers.uv['Original']
 for f in mesh.faces:
  a,b,c=f.loops;t=a[layer].uv.copy()
  if f.calc_area()<.006 or any(not q.is_manifold or q.normal.dot(f.normal)<.30 for q in f.verts):
   f.smooth=False
  if abs((b[layer].uv-t).cross(c[layer].uv-t))<1.1e-8:
   b[layer].uv=t+V((.00088,0));c[layer].uv=t+V((0,.00088))
 for e in mesh.edges:
  if not e.is_manifold or e.calc_face_angle(0)>1.1:e.smooth=False
 me=bpy.data.meshes.new(name)
 for mat in materials:me.materials.append(mat)
 mesh.to_mesh(me);mesh.free();me.update()
 me.uv_layers.active_index=0;me.uv_layers[0].active_render=True
 ob=bpy.data.objects.new(name,me);sc.collection.objects.link(ob)
 pts=np.array([q.co[:] for q in me.vertices]);x,y,z=pts.T
 bands=[]
 if kind=='Wing':
  for lo,hi in zip([-60,85,180,285,375],[85,180,285,375,530]):bands.append(np.where((-y>=lo)&(-y<hi))[0])
 else:
  bands+=[np.where((abs(y)<76)&(z>66)&(x>=-68)&(z<242))[0],np.where((z>=223)&(abs(y)<51))[0],np.where((x<-61)&(abs(y)<59)&(z<187))[0]]
  for s in (-1,1):
   bands.append(np.where((y*s>8)&(z<125)&(x>-51))[0])
   for lo,hi in [(62,165),(165,265),(265,355),(355,555)]:bands.append(np.where((s*y>lo)&(s*y<hi)&(z>71))[0])
 helpers=hulls(name,pts,bands)
 bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob
 for h in helpers:h.select_set(True)
 bpy.ops.export_scene.fbx(filepath=str(out/(name+'.fbx')),use_selection=True,apply_scale_options='FBX_SCALE_UNITS',mesh_smooth_type='FACE',use_tspace=True,bake_anim=False)
 print(name,len(me.polygons),pts.min(0),pts.max(0),flush=True)
 for h in helpers:h.hide_set(True);h.hide_render=True
 return ob
whole=write(bm,'Whole',[bronze,eyes])
whole.hide_set(True);whole.hide_render=True
bpy.ops.wm.save_as_mainfile(filepath=str(out/'Raven_Master.blend'),relative_remap=False)

exec(compile((Path(__file__).parent/'split.py').read_text(encoding='utf8'),'split.py','exec'))
