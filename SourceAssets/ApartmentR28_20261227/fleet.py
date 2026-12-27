"""Distance profiles for apartment traffic, with the original route/phase WPO contract retained.
Author units are metres, +X forward, +Y left; the existing city uses scale 1.25.
No rendering or gameplay is performed by this production script.
"""
import bpy,bmesh,math,json
from pathlib import Path
from mathutils import Vector
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from stage import base as batch
R=batch/'Convoy'; R.mkdir(exist_ok=True)
OLD=Path(__file__).resolve().parents[1]/'CyberpunkApartmentRebuild20261022/RefinementV16'
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
roles=['Body','Glass','Rubber','Alloy','Trim','Headlamp','DRL','Tail','Amber','Pool']
colors={'Body':(.15,.22,.25,1),'Glass':(.015,.036,.05,1),'Rubber':(.012,.014,.017,1),'Alloy':(.4,.44,.48,1),'Trim':(.035,.043,.05,1),'Headlamp':(.83,.92,1,1),'DRL':(.65,.83,1,1),'Tail':(.6,.006,.003,1),'Amber':(1,.2,.01,1),'Pool':(.5,.65,1,1)}
mats={}
for role in roles:
 m=bpy.data.materials.new(role);m.diffuse_color=colors[role];mats[role]=m
parts=[]

def adopt(o,name,role,smooth=True):
 o.name=name;o.data.materials.clear();o.data.materials.append(mats[role])
 for p in o.data.polygons:p.use_smooth=smooth
 parts.append(o);return o

def mesh(name,vs,fs,role='Body',face_roles=None):
 me=bpy.data.meshes.new(name);me.from_pydata(vs,[],fs);me.update()
 bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(me);bm.free()
 o=bpy.data.objects.new(name,me);scene.collection.objects.link(o);adopt(o,name,role)
 if face_roles:
  me.materials.clear()
  for r in roles:me.materials.append(mats[r])
  for p,r in zip(me.polygons,face_roles):p.material_index=roles.index(r)
 return o

def activate(o):
 bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o

def bevel(o,width=.025,segments=3):
 activate(o);b=o.modifiers.new('Manufactured edge radius','BEVEL');b.width=width;b.segments=segments
 bpy.ops.object.modifier_apply(modifier=b.name)
 n=o.modifiers.new('Panel normals','WEIGHTED_NORMAL');n.keep_sharp=True;n.weight=40
 bpy.ops.object.modifier_apply(modifier=n.name)
 return o

def box(name,c,size,role='Body',radius=.025):
 bpy.ops.mesh.primitive_cube_add(size=1,location=c);o=bpy.context.object;o.dimensions=size
 bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);adopt(o,name,role)
 if radius:bevel(o,min(radius,min(size)*.45),3)
 return o

def pipe(name,ps,r,role='Trim',sides=8):
 vs=[];fs=[]
 for i,p in enumerate(ps):
  t=(Vector(ps[min(i+1,len(ps)-1)])-Vector(ps[max(0,i-1)])).normalized()
  n=t.cross(Vector((0,0,1)))
  if n.length<.01:n=t.cross(Vector((0,1,0)))
  n.normalize();b=t.cross(n).normalized()
  vs.extend(tuple(Vector(p)+r*(n*math.cos(j*math.tau/sides)+b*math.sin(j*math.tau/sides))) for j in range(sides))
 for i in range(len(ps)-1):
  for j in range(sides):a=i*sides+j;c=i*sides+(j+1)%sides;fs.append((a,c,c+sides,a+sides))
 fs.extend([tuple(reversed(range(sides))),tuple(range((len(ps)-1)*sides,len(ps)*sides))])
 return mesh(name,vs,fs,role)

def interp(ctrl,x):
 for i in range(len(ctrl)-1):
  if x<=ctrl[i+1][0]+1e-7:
   a=ctrl[max(0,i-1)];b=ctrl[i];c=ctrl[i+1];d=ctrl[min(i+2,len(ctrl)-1)];t=(x-b[0])/(c[0]-b[0])
   return [(.5*((2*b[k])+(-a[k]+c[k])*t+(2*a[k]-5*b[k]+4*c[k]-d[k])*t*t+(-a[k]+3*b[k]-3*c[k]+d[k])*t*t*t)) for k in range(1,len(b))]
 return list(ctrl[-1][1:])

def make(kind):
 global parts
 parts=[]
 if kind=='Coupe':
  L,W,H,wr=4.90,1.91,.99,.365;wx=(-1.43,1.43);base=.89
  ctrl=[(-1.98,.62,.97),(-1.6,.80,1.13),(-.93,.85,1.47),(-.35,.86,1.51),(.38,.85,1.47),(.94,.83,1.23),(1.38,.77,.99)];pillars=[-.23];fg=.52;rg=-1.08
 elif kind=='Shuttle':
  L,W,H,wr=5.05,1.99,1.08,.402;wx=(-1.49,1.48);base=.98
  ctrl=[(-2.15,.78,1.11),(-1.83,.88,1.59),(-1.35,.90,1.78),(-.35,.90,1.81),(.43,.88,1.76),(1.00,.86,1.39),(1.31,.80,1.09)];pillars=[-.40,-1.35];fg=.54;rg=-1.85
 else:
  L,W,H,wr=5.85,2.05,1.14,.405;wx=(-1.72,1.66);base=1.02
  ctrl=[(-2.70,.83,1.23),(-2.58,.94,2.05),(-2.32,.96,2.28),(-.55,.96,2.31),(.53,.94,2.28),(1.04,.92,2.13),(1.67,.86,1.27),(1.89,.79,1.13)];pillars=[.47];fg=1.06;rg=-3
 # At 600m the vehicle is only a few pixels tall. Hold the full painted profile and lamp separation.
 def skin(rows,glazing):
  vs=[];fs=[];rs=[]
  for i,(x,w,z)in enumerate(rows):
   lo=base if glazing else .25
   b=min(.105,(z-lo)*.24)
   top=w*(.76 if glazing else .91)
   profile=[(w*.89,lo),(w,lo+b),(w,z-b),(top,z),(-top,z),(-w,z-b),(-w,lo+b),(-w*.89,lo)]
   for y,h in profile:vs.append((x,y,h))
   if i:
    off=8*(i-1)
    for j in range(8):
     a=off+j;q=off+(j+1)%8
     fs.append((a,q,q+8,a+8))
     mid=.5*(rows[i-1][0]+x)
     is_glass=glazing and (j in (1,2,4,5) or (j==3 and (mid>fg or mid<rg))) and (kind!='Freight' or mid>.51)
     rs.append('Glass' if is_glass else 'Body')
  fs.extend([tuple(reversed(range(8))),tuple(range(len(vs)-8,len(vs)))])
  rs+=['Body','Body']
  mesh(kind+('_Canopy' if glazing else '_Lower'),vs,fs,face_roles=rs)
 skin([(-L/2,W*.38,H*.72),(-L*.43,W*.481,H*.925),(-L*.21,W*.5,H),(L*.14,W*.499,H),(L*.393,W*.475,H*.90),(L/2,W*.37,H*.76)],False)
 skin(ctrl,True)
 for side in [-1,1]:
  for x in wx:
   bpy.ops.mesh.primitive_cylinder_add(vertices=8,radius=wr,depth=.19,location=(x,side*(W*.5-.072),wr+.02),rotation=(math.pi/2,0,0))
   adopt(bpy.context.object,kind+'_Tire','Rubber')
  def panel(name,c,size,role):box(kind+'_'+name,c,size,role,0)
  panel('ProjectedBeam',(L*.5+.015,side*W*.264,H*.707),(.12,.52,.125),'Headlamp')
  panel('Tail',(-L*.5-.013,side*W*.258,H*.68),(.096,.54,.145),'Tail')
  panel('Rail',(-.2,side*W*.499,.339),(L*.48,.054,.135),'Rubber')
  if kind!='Coupe':
   panel('SideSignal',(L*.353,side*W*.486,H*.763),(.239,.059,.096),'Amber')
 if kind=='Freight':
  for k in [-1,0,1]:
   box('CargoRib'+str(k),(-1.11,k*.41,2.31),(2.16,.076,.048),'Body',0)
 elif kind=='Shuttle':
  box('DestinationBox',(-.428,0,1.851),(.43,.79,.125),'Body',0)
  box('DestinationGlow',(-.206,0,1.858),(.054,.72,.093),'DRL',0)
 else:
  box('SolarGlass',(-.26,0,1.51),(.728,1.08,.046),'Glass',0)
 return list(parts),dict(length=L,width=W,height=max(c[2] for c in ctrl),wheel_radius=wr)

route=bpy.data.images.load(str(OLD/'T_AP16_TrafficPath.exr'));px=list(route.pixels)
def frame(t):
 q=(t%1)*2048;i=int(q);f=q-i;a=px[(i%2048)*4:(i%2048)*4+4];b=px[((i+1)%2048)*4:((i+1)%2048)*4+4]
 v=[a[k]*(1-f)+b[k]*f for k in range(4)];p=Vector((v[0],v[1],-105.70));d=Vector((v[2],v[3],0)).normalized()
 return p,d,Vector((-d.y,d.x,0))

def collect(objects):
 data=dict(v=[],f=[],r=[],uv=[],smooth=[],normals=[])
 for o in objects:
  activate(o)
  bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
  # Project each final triangle, rather than a boolean n-gon whose first three
  # corners may be collinear. This keeps UV0's tangent basis non-degenerate.
  triangulate=o.modifiers.new('Surface UV topology','TRIANGULATE')
  if hasattr(triangulate,'keep_custom_normals'):triangulate.keep_custom_normals=True
  bpy.ops.object.modifier_apply(modifier=triangulate.name)
  # Material UV0 is planar in local metres; UV1 below is reserved for motion.
  me=o.data;off=len(data['v']);data['v'] += [tuple(o.matrix_world@v.co) for v in me.vertices];nm=o.matrix_world.to_3x3().inverted().transposed()
  for poly in me.polygons:
   ids=list(poly.vertices);vs=[Vector(data['v'][off+i]) for i in ids];n=(vs[1]-vs[0]).cross(vs[2]-vs[0]);axis=max(range(3),key=lambda k:abs(n[k]));xy=[k for k in range(3) if k!=axis]
   data['f'].append([off+i for i in ids]);data['r'].append(me.materials[poly.material_index].name);data['uv'].append([(v[xy[0]],v[xy[1]]) for v in vs]);data['smooth'].append(poly.use_smooth)
   data['normals'].append([tuple((nm@me.corner_normals[li].vector).normalized()) for li in poly.loop_indices])
 return data

records=[];pool=dict(v=[],f=[],r=[],uv=[],phase=[],smooth=[],normals=[])
export=R/'Meshes';export.mkdir(exist_ok=True)
def export_batch(name,d):
 # The original traffic contract stores kilometre-scale world coordinates.
 # Float32 placement can collapse tiny boolean slivers; omit only those
 # collapsed/negligible triangles before FBX creates invalid tangent wedges.
 keep=[]
 for i,face in enumerate(d['f']):
  a,b,c=[Vector(d['v'][j]) for j in face[:3]]
  if (b-a).cross(c-a).length>2e-7:keep.append(i)
 removed=len(d['f'])-len(keep)
 for key in ['f','r','uv','phase','smooth','normals']:d[key]=[d[key][i] for i in keep]
 used=sorted({j for face in d['f'] for j in face});remap={v:i for i,v in enumerate(used)}
 d['v']=[d['v'][i] for i in used];d['f']=[[remap[i] for i in face] for face in d['f']]
 # A collapsed sliver can leave a valid but edge-on weighted corner normal.
 # Limit correction to those corners; retain panel normals everywhere else.
 for face,ns in zip(d['f'],d['normals']):
  a,b,c=[Vector(d['v'][j]) for j in face[:3]];fn=-(b-a).cross(c-a).normalized()
  for j,n in enumerate(ns):
   if Vector(n).dot(fn)<.20:ns[j]=tuple(fn)
 # Reflect Y and reverse winding explicitly so custom panel normals survive.
 me=bpy.data.meshes.new(name);me.from_pydata(d['v'],[],[list(reversed(f)) for f in d['f']]);me.update()
 o=bpy.data.objects.new(name,me);scene.collection.objects.link(o)
 order=list(dict.fromkeys(d['r']))
 for r in order:me.materials.append(mats[r])
 uv=me.uv_layers.new(name='SurfaceUV');ph=me.uv_layers.new(name='TrafficPhase')
 for p,r,coords,phase,sm in zip(me.polygons,d['r'],d['uv'],d['phase'],d['smooth']):
  p.material_index=order.index(r);p.use_smooth=sm
  for li,co in zip(p.loop_indices,reversed(coords)):uv.data[li].uv=co;ph.data[li].uv=(phase,0)
 me.normals_split_custom_set([n for ns in d['normals'] for n in reversed(ns)])
 activate(o);tri=o.modifiers.new('ExportTriangles','TRIANGULATE')
 if hasattr(tri,'keep_custom_normals'):tri.keep_custom_normals=True
 bpy.ops.object.modifier_apply(modifier=tri.name)
 me=o.data;me.uv_layers.active_index=0;me.uv_layers['SurfaceUV'].active_render=True
 me.calc_tangents(uvmap='SurfaceUV')
 broken={i for i,loop in enumerate(me.loops) if loop.tangent.length<.01}
 if broken:
  normals=[tuple(n.vector) for n in me.corner_normals]
  for p in me.polygons:
   if any(i in broken for i in p.loop_indices):
    for i in p.loop_indices:normals[i]=tuple(p.normal)
  me.normals_split_custom_set(normals)
 file=export/(name+'.fbx')
 bpy.ops.export_scene.fbx(filepath=str(file),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',bake_anim=False,mesh_smooth_type='FACE',use_tspace=True)
 return dict(name=name,fbx=str(file),triangles=len(o.data.polygons),materials=order,collapsed_submillimetre_triangles_removed=removed)

for k,kind in enumerate(['Coupe','Shuttle','Freight']):
 objects,dimensions=make(kind);src=collect(objects);d=dict(v=[],f=[],r=[],uv=[],phase=[],smooth=[],normals=[])
 for j in range(12):
  phase=(j*3+k)/36;p,f,l=frame(phase);off=len(d['v'])
  for x,y,z in src['v']:
   q=p+f*x*1.25+l*y*1.25+Vector((0,0,z*1.25));d['v'].append((q.x,-q.y,q.z))
  d['f'] += [[i+off for i in face] for face in src['f']];d['r']+=src['r'];d['uv']+=src['uv'];d['phase'] += [phase]*len(src['f']);d['smooth']+=src['smooth']
  for ns in src['normals']:
   rotated=[]
   for x,y,z in ns:
    n=f*x+l*y+Vector((0,0,z));rotated.append((n.x,-n.y,n.z))
   d['normals'].append(rotated)
 row=export_batch('SM_A28_'+kind,d);row.update(kind=kind,count=12,dimensions_m=dimensions);records.append(row)
 # Keep editable unbatched prototypes in a hidden collection in the source blend.
 col=bpy.data.collections.new('Source_'+kind);scene.collection.children.link(col)
 for o in objects:
  for c in list(o.users_collection):c.objects.unlink(o)
  col.objects.link(o)
 col.hide_render=True;col.hide_viewport=True
bpy.ops.wm.save_as_mainfile(filepath=str(R/'FarFleet.blend'))
(R/'assembly.json').write_text(json.dumps(dict(meshes=records,cars=36,route_source=str(OLD/'T_AP16_TrafficPath.exr'),route_length_m=json.loads((OLD/'assembly.json').read_text(encoding='utf8'))['route_length_m'],uv_contract='UV0 metre surfaces, UV1.x phase (j*3+kind)/36',additional_dynamic_lights=0),indent=2),encoding='utf8')
print('TRAFFIC_GEOMETRY_EXPORTED',[(r['kind'],r['triangles']) for r in records],flush=True)
