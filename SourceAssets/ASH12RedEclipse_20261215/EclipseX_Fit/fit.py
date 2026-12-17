"""Export the accepted R3 cosmetic, base pose and sparse Blender fit keys to the UE editor authoring step."""
from pathlib import Path
import bpy, numpy as np, struct,json,sys
from mathutils import Matrix, Vector
root=Path(__file__).resolve().parents[3]
source=Path(sys.argv[sys.argv.index('--')+1])
out=root/'Work/ASH12EclipseX_Fit_20261215'
out.mkdir(exist_ok=True, parents=True)
bpy.ops.wm.open_mainfile(filepath=str(source/'EclipseMotion.blend'),load_ui=False)
sc=bpy.context.scene
deps=bpy.context.evaluated_depsgraph_get()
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

# Width is measured about the same symmetry plane used by the mirrored fit keys.
CENTER=.00035
SCALE=.78
package=out/'Package'
package.mkdir(exist_ok=True)
def width(ob,co):
 n=ob.name[:2]
 if n in ('01','02','03','04','06','08') and not ob.name.startswith(('08b','08c')):
  factor=np.ones(len(co),dtype=np.float32)*SCALE
  if ob.name.startswith('03b'):
   # Captive accents include the independent grip screws below the shell.
   factor[co[:,2]<-.164]=1.
  co[:,1]=CENTER+(co[:,1]-CENTER)*factor
 return co
def fit(ob):
 me=ob.data
 old=flat(me.vertices,'co',3)
 basis=width(ob,old.copy())
 if np.array_equal(old,basis):return
 if me.shape_keys:
  for k in me.shape_keys.key_blocks:
   raw=flat(k.data,'co',3)
   q=width(ob,raw.copy())
   # Absolute side-interface positions are shared with factory add-ons.
   # Never push a tucked surface back outside its new unmodified boundary.
   if k.name.split('/')[-1].strip()=='Side':
    mask=(abs(raw[:,1]-old[:,1])>1e-7)&(raw[:,1]>CENTER)
    q[mask,1]=np.minimum(raw[mask,1],basis[mask,1])
   k.data.foreach_set('co',q.astype(np.float32).ravel())
 me.vertices.foreach_set('co',basis.astype(np.float32).ravel());me.update()
for obj in sc.objects:
 if obj.get('atlas'):fit(obj)
 elif obj.name.startswith('Label ') and obj.type=='FONT':
  obj.location.y=CENTER+(obj.location.y-CENTER)*SCALE
  obj.data.extrude*=SCALE
bpy.context.view_layer.update()
for ob in sc.objects:
 if ob.get('atlas') and ob.parent:
  ob.parent['fit_edition']='Eclipse X • Fit 01'
  ob.parent['housing_width']=SCALE
  break
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(package/'EclipseFit.blend'),compress=True)
rec=[]
with (out/'fit.tmp').open('wb') as packet:
 packet.write(b'EXR3');packet.write(struct.pack('<I',0))
 for o in sorted(sc.objects,key=lambda s:s.name):
  if o.get('atlas'):export(o,section(o))
  elif o.name.startswith('Label ') and o.type=='FONT':export(o,13)
  elif o.name=='Fit. Native side • restored':
   export(o,11);export(o,12,True)
 packet.seek(4);packet.write(struct.pack('<I',len(rec)))
(out/'fit.tmp').replace(out/'EclipseFit.bin')
(out/'export.json').write_text(json.dumps(rec,indent=2))
print('ECLIPSE_FIT_EXPORTED',len(rec))
