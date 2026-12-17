"""ROSELINE game actor. All shapes are solid ornamental reliefs on the animation mesh."""
import bpy,bmesh,sys,json,numpy as np,math
from mathutils import Vector
from pathlib import Path
D=Path(__file__).resolve().parents[3];work=D/'Work/ASH12RoseLine_Hex_20261216'
src=Path('F:/FPSGAMEData/ArtProduction/ASH12RoseLine_20261215/UE_R3/20261216-005656/Source')
palette=json.loads((work/'swatches.json').read_text())
vs=[];fs=[];inks=[]
# Screen-facing ornament in the existing artist frame. The retained base is the moving shoe.
X=20.38;Z=-5.96
def vert(x,y,z):
 vs.append(((X+x)*.01,-y*.01,(Z+z)*.01))
 return len(vs)-1
def face(q,k):
 fs.append(q);inks.append(k)
def section(hexness,t=.102):
 pts=[]
 def pol(i):return np.array([math.cos(i*math.pi/3),math.sin(i*math.pi/3)])
 for i in range(6):
  a,b,c=pol(i-1),pol(i),pol(i+1)
  m=b+(a-b)*t;n=b+(c-b)*t
  for u in np.arange(4)/4:pts.append((1-u)**2*m+2*(1-u)*u*b+u*u*n)
  for u in np.arange(8)/8:pts.append(n+(1-2*t)*u*(c-b))
 return [v*(hexness+(1-hexness)/np.linalg.norm(v)) for v in pts]
def column(rows,dx=0,dz=0):
 rings=[]
 for y,r,h,k in rows:
  ring=[vert(x*r+dx,y,z*r+dz) for x,z in section(h)]
  if rings:
   prev=rings[-1]
   for j in range(len(ring)):face([prev[j-1],prev[j],ring[j],ring[j-1]],k)
  rings.append(ring)
 for end in (0,-1):
  cap=vert(dx,rows[end][0],dz)
  a=rings[end]
  for j in range(len(a)):face([cap,a[j-1],a[j]],rows[end][-1])
# A graphite footing, a rose reveal and a porcelain crown. One continuous, closed surface.
profile=[
 (3.52,.78,.12,'black'),(3.86,.89,.25,'graphite'),(3.95,.95,.45,'silver'),
 (4.07,.95,.45,'rim'),(4.12,.86,.3,'black'),(4.17,.84,0,'gun'),(4.45,.84,0,'graphite'),
 (4.48,.86,0,'silver'),(4.55,.86,0,'copper'),(4.58,.845,0,'rim'),(4.79,.845,0,'gun'),
 (4.9,1.04,.42,'steel'),(4.94,1.42,1,'rim'),(5.01,1.56,1,'silver'),
 (5.09,1.61,1,'graphite'),(5.23,1.61,1,'rim'),(5.27,1.536,1,'black'),
 (5.325,1.536,1,'black'),(5.39,1.65,1,'rosemetal'),(5.46,1.69,1,'copper'),
 (5.92,1.69,1,'rose'),(6.05,1.67,1,'petal'),(6.17,1.58,1,'petal'),(6.23,1.49,1,'roselight'),
 (6.23,1.20,1,'rose'),(6.2,1.125,1,'rosemetal'),(6.12,1.06,1,'wine'),
 (6.09,1.02,1,'black'),(6.095,.976,1,'rim'),(6.14,.913,1,'silver'),
 (6.14,.845,1,'silver'),(6.07,.79,1,'gun'),(5.94,.785,1,'rim'),
 (5.90,.72,1,'black'),(5.914,.68,1,'graphite'),(5.96,.63,1,'gun'),(5.96,.53,1,'rim')]
column(profile)
# Small raised X echo from the side window. No markings on the contact surfaces.
def plaque(poly,base,top,tint):
 cen=np.mean(poly,axis=0);layers=[]
 for y,s in [(base,1.),(top-.012,1.),(top,.90)]:
  ring=[vert(x,y,z) for x,z in (np.array(poly)-cen)*s+cen]
  if layers:
   last=layers[-1]
   for j in range(len(ring)):face([last[j-1],last[j],ring[j],ring[j-1]],'rosemetal' if len(layers)==1 else 'silver')
  layers.append(ring)
 face(layers[0],'wine');face(layers[-1],tint)
for side in (-1,1):
 plaque([(side*x,z) for x,z in [(.035,.045),(.32,.34),(.455,.34),(.19,0),(.455,-.34),(.32,-.34),(.035,-.045)]],5.947,5.998,'petal')
for j in range(6):
 a=(j+.5)*math.pi/3
 def at(x,z):return (math.cos(a)*x-math.sin(a)*z,math.sin(a)*x+math.cos(a)*z)
 plaque([at(1.09,-.048),at(1.20,-.048),at(1.20,.048),at(1.09,.048)],6.213,6.238,'wine' if j%3==0 else 'blush')
(work/'hex.json').write_text(json.dumps({'profile':profile,'center':[X,Z],'v':vs,'f':fs}))
def finish(label):
 bpy.ops.wm.open_mainfile(filepath=str(src/('ASH12_RoseLine_R3'+label+'.blend')),load_ui=False)
 sc=bpy.context.scene;old=sc.objects['15a  Shuttle'];m=old.data
 # Preserve the 4K game atlas and completed UVs. The new relief samples matching clear finish regions.
 mesh=bpy.data.meshes.new('Porcelain Hex • ROSELINE')
 mesh.from_pydata(vs,[],fs);mesh.materials.append(m.materials[0]);mesh.update()
 uvs=mesh.uv_layers.new(name='UV0')
 for p,tint in zip(mesh.polygons,inks):
  xx,yy,span=palette[tint];span=max(2.,span-6)*.74
  n=np.array(p.normal);d=int(abs(n).argmax())
  for l in p.loop_indices:
   pt=mesh.vertices[mesh.loops[l].vertex_index].co
   x=pt.x*100-X;z=pt.z*100-Z;y=-pt.y*100-5.
   s,t=[(y,z),(x,z),(x,y)][d]
   uvs.data[l].uv=((xx+span*s/1.95)/4096,1.-(yy+span*t/1.95)/4096)
 bm=bmesh.new();bm.from_mesh(mesh)
 bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
 for e in bm.edges:e.smooth=e.calc_face_angle(0)<.57
 for f in bm.faces:f.smooth=True
 assert all(e.is_manifold for e in bm.edges)
 bmesh.ops.triangulate(bm,faces=[f for f in bm.faces if len(f.verts)>4]);bm.to_mesh(mesh);bm.free();mesh.update()
 # Merge into the actor's original animation section, not the stationary backing.
 deco=bpy.data.objects.new('Hex relief',mesh);old.users_collection[0].objects.link(deco)
 deco.matrix_world=old.matrix_world.copy()
 for o in sc.objects:o.select_set(False)
 old.hide_set(False);old.select_set(True);deco.select_set(True);bpy.context.view_layer.objects.active=old
 bpy.ops.object.join()
 old.vertex_groups['WPN_ChargingHandle'].add(list(range(len(old.data.vertices))),1.,'REPLACE')
 old['edition']='ROSELINE • Hex 04'
 for im in bpy.data.images:
  if not im.packed_file and im.filepath.startswith('//'):im.filepath=bpy.path.abspath(im.filepath)
 bpy.context.preferences.filepaths.save_version=0
 bpy.ops.wm.save_as_mainfile(filepath=str(work/'Skin'/('ASH12_RoseLine_Hex'+label+'.blend')),compress=True,relative_remap=False)
 print('Hero',old.name,len(old.data.vertices),old['socket'],len(old.data.uv_layers))
 if label:return
 for o in sc.objects:
  if o.name.startswith('Slate'):o.hide_render=True
 sc.render.pixel_aspect_x=sc.render.pixel_aspect_y=1.
 sc.cycles.device='CPU';sc.cycles.denoiser='OPENIMAGEDENOISE';sc.cycles.samples=16
 sc.render.resolution_x=1272;sc.render.resolution_y=792;sc.render.resolution_percentage=100
 for name,ray,width in [('Detail',(.51,-1,.34),.17),('Profile',(.14,-1,.09),.325)]:
  c=sc.camera;pt=Vector((.199,-.047,-.0595));c.data.type='ORTHO';c.data.ortho_scale=width
  c.location=pt+Vector(ray).normalized()*5;c.rotation_euler=(pt-c.location).to_track_quat('-Z','Y').to_euler()
  sc.render.filepath=str(work/'Gallery'/('Hex_'+name+'.png'));bpy.ops.render.render(write_still=True)
finish('_Studio')
finish('')
