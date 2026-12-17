"""Export the accepted R3 cosmetic, base pose and sparse Blender fit keys to the UE editor authoring step."""
from pathlib import Path
import bpy, numpy as np, struct,json,sys
from mathutils import Matrix, Vector
root=Path(__file__).resolve().parents[3]
source=Path(sys.argv[sys.argv.index('--')+1])
out=root/'Work/ASH12EclipseX_Signal_20261215'
out.mkdir(exist_ok=True, parents=True)
bpy.ops.wm.open_mainfile(filepath=str(source/'EclipseFit.blend'),load_ui=False)
sc=bpy.context.scene

# The 9 source slots stay in their original ordinal range. The two live arm
# sections are copied by UE from the current project, never from the art file.
def section(o):
 n=o.name
 if n.startswith('00.4'):return 4
 if n.startswith('09 '):return 3
 if n.startswith('10 '):return 5
 if n.startswith('06 '):return 9
 if n.startswith('07 '):return 10
 return {'D_Frame':0,'C_Trim':1,'A_Armor':2,'B_Corona':6}[o['atlas']]
def flat(src,k,c,dtype=np.float32):
 a=np.empty(len(src)*c,dtype=dtype);src.foreach_get(k,a);return a.reshape(-1,c)
def morph_keys(obj):
 if obj.data.shape_keys:
  for key in list(obj.data.shape_keys.key_blocks)[1:]:
   yield 'EX_'+key.name.split('/')[-1].strip(),flat(key.data,'co',3)-flat(obj.data.vertices,'co',3)
def vecs(buf):return np.ascontiguousarray(buf*[100.,-100.,100.],dtype='<f4')
def name(f,s):
 b=s.encode('ascii');f.write(struct.pack('<I',len(b)));f.write(b)
def reflect(points,delta):
 # R3 is symmetric about its authored offset. Copy only the art deformation, not the item.
 tar=points.copy();tar[:,1]=.0007-tar[:,1]
 from mathutils.kdtree import KDTree
 tree=KDTree(len(points))
 for i,p in enumerate(points):tree.insert(p,i)
 tree.balance()
 other=np.zeros_like(delta)
 for i in np.where((np.abs(delta)>.00000001).any(1))[0]:
  _,j,d=tree.find(tar[i])
  if d<.000005:other[j]=delta[i]*[1,-1,1]
 return other
def export(obj,slot,mirror=False):
 islabel=obj.type=='FONT'
 m=bpy.data.meshes.new_from_object(obj.evaluated_get(deps)) if islabel else obj.data
 m.calc_loop_triangles()
 points=flat(m.vertices,'co',3);ids=flat(m.loops,'vertex_index',1,np.int32)[:,0]
 normal=flat(m.corner_normals,'vector',3)
 tri=flat(m.loop_triangles,'loops',3,np.int32)
 uv=flat(m.uv_layers.active.data,'uv',2) if m.uv_layers.active and not islabel else points[ids,:2].copy()*50
 keyset={}
 if not islabel:
  for key,d in morph_keys(obj):
   keyset[key]=d
   if key=='EX_Side' and slot!=11:keyset['EX_Opposite']=reflect(points,d)
 if islabel:
  mat=np.array(obj.matrix_world)
  points=points@mat[:3,:3].T+mat[:3,3]
  normal=normal@mat[:3,:3].T
 if mirror:
  points[:,1]=.0007-points[:,1];normal[:,1]*=-1;tri=tri[:,[0,2,1]]
  keyset={k.replace('EX_','EX_Right_'):d*[1,-1,1] for k,d in keyset.items()}
 uv[:,1]=1-uv[:,1]
 # R3 side strip carries the original asset UV; the rest use their native atlas UV0.
 loops=np.empty(len(ids),dtype=[('index','<I'),('n','<f4',3),('uv','<f4',2)])
 loops['index']=ids;loops['n']=normal*[1,-1,1];loops['uv']=uv
 bone=obj.get('socket','WPN_root')
 if obj.name.startswith('00.'):bone='WPN_SOCKET_Magazine' if slot==4 else 'WPN_root'
 packet.write(struct.pack('<IIII',slot,len(points),len(ids),len(tri)))
 name(packet,bone)
 packet.write(vecs(points).tobytes());packet.write(loops.tobytes());packet.write(tri.astype('<u4').tobytes())
 mods=[]
 for k,d in keyset.items():
  ix=np.where((abs(d)>1.e-8).any(1))[0]
  if len(ix):mods.append((k,d,ix))
 packet.write(struct.pack('<I',len(mods)))
 for k,d,ix in mods:
  name(packet,k)
  packet.write(struct.pack('<I',len(ix)))
  packet.write(ix.astype('<u4').tobytes());packet.write(vecs(d[ix]).tobytes())
 rec.append(dict(name=obj.name,slot=slot,bone=bone,tri=len(tri),keys=[k for k,_,_ in mods]))


# Work on a private copy of Fit. All other shapes, labels and both native attachment strips retain their pose.
package=out/'Package';package.mkdir(exist_ok=True)
for o in list(sc.objects):
 if o.name.startswith(('12a  Traveller','12b  Channel')):
  bpy.data.objects.remove(o,do_unlink=True)
import bmesh,shutil
from collections import defaultdict
art=json.loads((out/'motion_geometry.json').read_text())
swatches=json.loads((root/'Work/ASH12EclipseX_Motion_20261215/swatches.json').read_text())
hero=next(ob for ob in sc.objects if ob.name.startswith('02  ') and ob.get('atlas'))
rig=hero.parent
if not rig or rig.type!='ARMATURE':
 rig=next(ob for ob in sc.objects if ob.type=='ARMATURE' and ob.data.bones.get('WPN_ChargingHandle'))
by_atlas={o.get('atlas'):o.data.materials[0] for o in sc.objects if o.type=='MESH' and o.get('atlas')}
layer=bpy.data.collections.new('12   |   Right    /    Solar index')
sc.collection.children.link(layer)
sets=defaultdict(list)
for family,tag,mat,vs,fs,smooth in art:
 atlas=swatches[mat][1]
 bone='WPN_ChargingHandle' if family.startswith('Animated') else 'WPN_root'
 sets[bone,atlas].append((tag,mat,vs,fs,smooth))
def make(bone,k,parts):
 # One rigid skin per shell. Keep UV seams aligned with bevels and use the existing finish fields.
 verts=[];polys=[];mapped=[]
 for title,mt,vs,fs,sm in parts:
  group=len(verts);v=np.array(vs)*.001
  verts.extend(v.tolist())
  rad,_,u,vv=swatches[mt]
  center=(v.max(0)+v.min(0))*.5
  scale=min(rad*.86/max(.00012,np.max(np.abs(v-center))),8000.)
  for face in fs:
   p=v[face]
   axis=np.argmax(abs(np.cross(p[1]-p[0],p[2]-p[0])))
   xy=(p-center)[:,[(axis+1)%3,(axis+2)%3]]
   mapped.extend(((xy*scale+np.array([u+.5,4095.5-vv]))/4096).tolist())
   polys.append([group+j for j in face])
 label=('12a  Traveller' if bone!='WPN_root' else '12b  Channel')+' / '+k
 me=bpy.data.meshes.new(label);me.from_pydata(verts,[],polys);me.update()
 uv=me.uv_layers.new(name='UVMap')
 uv.data.foreach_set('uv',np.asarray(mapped,dtype=np.float32).ravel())
 bm=bmesh.new();bm.from_mesh(me)
 bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=.0000001)
 bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
 for edge in bm.edges:
  if edge.is_manifold:edge.smooth=edge.calc_face_angle()<.42
 bm.to_mesh(me);bm.free();me.update()
 me.materials.append(by_atlas[k])
 ob=bpy.data.objects.new(label,me);layer.objects.link(ob)
 ob.parent=rig
 ob.vertex_groups.new(name=bone).add(list(range(len(me.vertices))),1,'REPLACE')
 ob.modifiers.new('Eclipse | Native animation','ARMATURE').object=rig
 ob['socket']=bone;ob['atlas']=k;ob['finish']='R3 trim';ob['elements']=json.dumps([v[0] for v in parts])
 return ob

for (bone,atlas),modules in sets.items():make(bone,atlas,modules)
bpy.context.view_layer.update()
deps=bpy.context.evaluated_depsgraph_get()
rig['signal_edition']='Signal • red chevron'
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(package/'EclipseSignal.blend'),compress=True)
rec=[]
with (out/'signal.tmp').open('wb') as packet:
 packet.write(b'EXR3');packet.write(struct.pack('<I',0))
 for o in sorted(sc.objects,key=lambda s:s.name):
  if o.get('atlas'):export(o,section(o))
  elif o.name.startswith('Label ') and o.type=='FONT':export(o,13)
  elif o.name=='Fit. Native side • restored':
   export(o,11);export(o,12,True)
 packet.seek(4);packet.write(struct.pack('<I',len(rec)))
(out/'signal.tmp').replace(out/'EclipseSignal.bin')
(out/'export.json').write_text(json.dumps(rec,indent=2))
print('ECLIPSE_SIGNAL_EXPORTED',len(rec))
