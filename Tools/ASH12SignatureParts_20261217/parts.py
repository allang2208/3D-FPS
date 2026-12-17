"""Create render-only props from the equipped Eclipse Signal and RoseLine Slim meshes."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent))
from cell_frame import *
from seats import body,high
from mathutils import Quaternion
from math import sin,cos,pi
sys.path.insert(0,str(S/'ExtMagPattern20260919'))
from export_tangents import export
import hashlib
pivot=Vector((-.224,.0002,-.065))
def activate(o):
 bpy.ops.object.select_all(action='DESELECT')
 o.hide_set(False);o.select_set(True);bpy.context.view_layer.objects.active=o
def take(src,name):
 with bpy.data.libraries.load(str(src),link=False) as (lib,loaded):loaded.objects=[name]
 o=loaded.objects[0]
 if not o:raise RuntimeError('Missing original '+name)
 bpy.context.scene.collection.objects.link(o)
 o.parent=None;o.modifiers.clear();o.vertex_groups.clear();o.matrix_world=Matrix.Identity(4)
 o.hide_viewport=False;o.hide_render=False;o.hide_set(False)
 if o.data.shape_keys:o.shape_key_clear()
 o.data.uv_layers.active.name='UVMap'
 return o
def mat(key,color,metal,rough):
 m=bpy.data.materials.get(key)
 if m:return m
 m=bpy.data.materials.new(key);m.use_nodes=True
 bs=m.node_tree.nodes.get('Principled BSDF')
 bs.inputs['Base Color'].default_value=tuple((i/255.)**2.2 for i in bytes.fromhex(color))+(1.,)
 bs.inputs['Roughness'].default_value=rough;bs.inputs['Metallic'].default_value=metal
 return m
def replace_mat(o,key):o.data.materials[0].name=key
def box(loc,dims,width,m,angle=0.):
 bpy.ops.mesh.primitive_cube_add(size=1.,location=loc);o=bpy.context.object
 o.scale=dims;o.rotation_euler.y=angle
 bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
 o.data.materials.append(m)
 be=o.modifiers.new('Rolled perimeter','BEVEL');be.width=width;be.segments=4
 bpy.ops.object.modifier_apply(modifier=be.name)
 for f in o.data.polygons:f.use_smooth=True
 bm=bmesh.new();bm.from_mesh(o.data)
 for e in bm.edges:e.smooth=e.calc_face_angle(0)<.65
 bm.to_mesh(o.data);bm.free()
 uv=o.data.uv_layers.new(name='UVMap')
 for f in o.data.polygons:
  axes=[k for k in range(3) if k!=np.abs(f.normal).argmax()]
  for i in f.loop_indices:
   co=o.data.vertices[o.data.loops[i].vertex_index].co
   uv.data[i].uv=co[axes[0]]/.04,co[axes[1]]/.04
 return o
def join(parts):
 primary=parts[0];activate(primary)
 for o in parts:o.select_set(True)
 bpy.ops.object.join()
 return primary
def label(o,name):
 o.name=name;o.data.name=name
 o['SignatureParts']='ASH12 / 20261217'
 return o
def extrude_cell(o):
 m=o.data
 groups=chunks(m)
 co=coords(m)
 s=dist(co)
 # Preserve every contact near the top. The original art frame is circular;
 # resample only the featureless band, then rotate the entire decorated foot.
 continuous=(0,1,2,12,13,15,16,17,18,19,20,21,22,23,24)
 bm=bmesh.new();bm.from_mesh(m);bm.verts.ensure_lookup_table()
 keep=set(i for j in continuous for i in groups[j])
 for a in bm.verts:a.tag=False
 for j,g in enumerate(groups):
  if j in continuous:continue
  if j==11 or j in (14,25,26,27,28,29,30,79,80):
   for k,q in zip(g,turn(co[g],65.1)):bm.verts[k].co=q
  if j==9 or j==10 or 31<=j<=78:
   offsets=[32.25,64.5] if j==9 else [32.75,65.5] if j==10 else [65.1] if (s[g].min()>61.9 and s[g].min()<121) else []
   faces=set(f for k in g for f in bm.verts[k].link_faces)
   for shift in offsets:
    bm.verts.ensure_lookup_table()
    new=bmesh.ops.duplicate(bm,geom=list(faces)+[bm.verts[k] for k in g]+list(set(e for f in faces for e in f.edges)))
    n=[v for v in new['geom'] if isinstance(v,bmesh.types.BMVert)]
    for v,q in zip(n,turn(np.array([v.co for v in n]),shift)):v.co=q
  bm.verts.ensure_lookup_table()
 # Sweep the original profile in its own polar coordinates; bisected UVs
 # interpolate along their existing islands. Keep the heel rigid.
 chain=set(bm.verts[i] for i in keep)
 def flatten(q):
  x,z=q.x*1000.-C[0],q.z*1000.-C[1]
  return Vector((math.hypot(x,z)-R,q.y*1000,(math.atan2(-z,-x)-A)*V*R))
 for v in chain:v.co=flatten(v.co)
 lo,hi=99.6,121.4
 for h in np.linspace(lo,hi,19):
  edges={e for v in chain for e in v.link_edges}
  faces={f for v in chain for f in v.link_faces}
  out=bmesh.ops.bisect_plane(bm,geom=list(chain)+list(edges)+list(faces),dist=.0002,plane_co=(0,0,float(h)),plane_no=(0,0,1))
  chain.update(q for q in out['geom_cut'] if isinstance(q,bmesh.types.BMVert))
 for v in chain:
  r,y,z=v.co
  angle=A+(z+65.1*max(0.,min(1.,(z-lo)/(hi-lo))))/(V*R)
  v.co=((C[0]-(R+r)*cos(angle))*.001,y*.001,(C[1]-(R+r)*sin(angle))*.001)
 bm.normal_update();bm.to_mesh(m);bm.free();m.update()
 return o

def save_fbx(original):
 ob=original.copy();ob.data=original.data.copy()
 bpy.context.scene.collection.objects.link(ob)
 activate(ob)
 if 'Pad_' in original.name:ob.data.transform(Matrix.Translation(-pivot))
 else:
  frame=json.loads((S/'ASH12TacticalDevices20260920/engine_mount_frame.json').read_text())['sight_frame']
  q=frame['rotation'];flip=Matrix.Diagonal((1.,-1.,1.,1.))
  world=Matrix.Translation(Vector(frame['position'])*.01)@Quaternion((q[3],q[0],q[1],q[2])).to_matrix().to_4x4()
  ob.data.transform(flip@world@flip)
 bm=bmesh.new();bm.from_mesh(ob.data);bmesh.ops.triangulate(bm,faces=list(bm.faces));bm.to_mesh(ob.data);bm.free()
 ob.data.update();ob.data.uv_layers.active.name='UVMap'
 target=pkg/(original.name+'.fbx')
 export(ob.data,target)
 rec=dict(mesh=original.name,triangles=len(ob.data.polygons),materials=[m.name for m in original.data.materials],sha=hashlib.sha256(target.read_bytes()).hexdigest())
 bpy.data.objects.remove(ob,do_unlink=True)
 return rec
def original_material(o,key):
 m=bpy.data.materials.get(key)
 if not m:
  m=o.data.materials[0];m.name=key
 o.data.materials.clear();o.data.materials.append(m)
def cells():
 o=take(rl,'09  Cell');original_material(o,'RoseSilk')
 extended=o.copy();extended.data=o.data.copy();bpy.context.scene.collection.objects.link(extended)
 return [label(o,'SM_ASH_Rose20'),label(extrude_cell(extended),'SM_ASH_Rose30')]
if __name__=='__main__':
 bpy.ops.wm.read_factory_settings(use_empty=True)
 obs=cells()
 data=[save_fbx(x) for x in obs]
 print('Cells',data)
 (work/'cells.json').write_text(json.dumps(data))
 bpy.ops.wm.save_as_mainfile(filepath=str(pkg/'RoseCells.blend'),compress=True,relative_remap=False)
