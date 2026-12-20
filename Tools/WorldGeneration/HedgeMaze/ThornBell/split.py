import bpy,bmesh,sys
from pathlib import Path
from mathutils import Vector
root=Path(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(next(root.glob('*.glb'))))
src=next(o for o in bpy.context.scene.objects if o.type=='MESH')
src.data.transform(src.matrix_world)
src.matrix_world.identity()
scale=4.88
for name,pivot in [('Frame',-.724),('Bell',.368),('Clapper',.19)]:
 bm=bmesh.new();bm.from_mesh(src.data)
 bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00001)
 # cut planes shared between pieces
 for h in [.368,-.201]:
  bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),plane_co=(0,0,h),plane_no=(0,0,1),dist=.000001)
 def classify(f):
  x,y,z=f.calc_center_median()
  a=abs(x)
  if z>=.368 or a>.38:return 'Frame'
  if z<-.201:return 'Clapper'
  if z<.08:return 'Bell'
  limit=.227 if z<.22 else (.214 if z<.28 else .18)
  if a<limit:return 'Bell'
  if a<.296:return 'Trim'
  return 'Frame'
 bmesh.ops.delete(bm,geom=[f for f in bm.faces if classify(f)!=name],context='FACES')
 bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS')
 caps=bmesh.ops.holes_fill(bm,edges=[e for e in bm.edges if e.is_boundary],sides=0)['faces']
 uv=bm.loops.layers.uv.active
 for f in caps:
  for l in f.loops:
   other=next((q for q in l.vert.link_loops if q.face not in caps),None)
   if other:l[uv].uv=other[uv].uv
 bmesh.ops.triangulate(bm,faces=[f for f in bm.faces if len(f.verts)>3])
 bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=.000025)
 bmesh.ops.triangulate(bm,faces=[f for f in bm.faces if len(f.verts)>3])
 bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.calc_area()<1e-9],context='FACES')
 # Keep cut caps tangent-safe, even on tiny clipped branches.
 for f in bm.faces:
  a,b,c=f.loops
  u=a[uv].uv.copy()
  if abs((b[uv].uv-u).cross(c[uv].uv-u))<1e-10:
   b[uv].uv=u+Vector((.001,0))
   c[uv].uv=u+Vector((0,.001))
 bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS')
 bm.normal_update()
 for f in bm.faces:
  if f.calc_area()<1e-7 or any(not v.is_manifold or v.normal.length<.5 or v.normal.dot(f.normal)<.25 for v in f.verts):
   f.smooth=False
 for e in bm.edges:
  if not e.is_manifold or e.calc_face_angle(0)>1.15:e.smooth=False
 for v in bm.verts:
  v.co=(v.co-Vector((0,0,pivot)))*scale
 mesh=bpy.data.meshes.new(name);bm.to_mesh(mesh);bm.free()
 ob=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(ob)
 mesh.materials.append(src.data.materials[0])
 bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob
 bpy.ops.export_scene.fbx(filepath=str(root/('SM_TB_'+name+'.fbx')),use_selection=True,apply_scale_options='FBX_SCALE_UNITS',mesh_smooth_type='FACE',use_tspace=True,bake_anim=False)
 ob.location.z=(pivot+.724)*scale
bpy.data.objects.remove(src,do_unlink=True)
bpy.ops.wm.save_as_mainfile(filepath=str(root/'ThornBell.blend'))
