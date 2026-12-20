"""Photo09 to UE. Keep the photographed sight line and restore its high-poly edge transitions."""
import bpy as b,bmesh,os,json,numpy as np,math,collections
from pathlib import Path
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
from math import cos,sin,pi,tau
A=Path(os.environ['S12K_ART']);O=Path(os.environ['S12K_WORK'])
b.ops.wm.open_mainfile(filepath=str(A.parent/'Photo09/S12K_Photo09.blend'))
sc=b.context.scene;sc.frame_set(1);b.context.preferences.filepaths.save_version=0
group=b.data.collections['08 | 03   Fore-end and rib']
actor=b.data.collections.new('11 | V9 forward finish');sc.collection.children.link(actor)
baked=[]
def mat(name):return b.data.materials['08 | '+name]
satin=mat('Blued cover');machined=mat('Satin graphite');steel=mat('Dark oxide over pressed steel')
def grid(name,rows,materials,label,cap=True):
 v=[p for row in rows for p in row];n=len(rows[0]);f=[];tags=[]
 for j in range(1,len(rows)):
  for i in range(n):
   a=(j-1)*n+i;c=(j-1)*n+(i+1)%n
   f.append((a,c,c+n,a+n));tags.append(label(j-1,i))
 if cap:
  f.extend([tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))])
  tags+= [1,1]
 me=b.data.meshes.new(name);me.from_pydata(v,[],f)
 bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(me);bm.free()
 for m in materials:me.materials.append(m)
 for i,p in enumerate(me.polygons):
  p.use_smooth=not cap or i<len(f)-2;p.material_index=tags[i]
 me.update()
 obj=b.data.objects.new(name,me);actor.objects.link(obj);baked.append(obj)
 return obj
def bevel(o,w,steps):
 d=o.modifiers.new('Rolled corners','BEVEL');d.width=w;d.segments=steps;d.harden_normals=True;d.angle_limit=.485;d.limit_method='ANGLE'
 d=o.modifiers.new('Flat facets','WEIGHTED_NORMAL');d.weight=80;d.keep_sharp=True
def retired(ob):ob.hide_render=True;ob.hide_set(True)
def base(ob):return ob.name.split('.')[0]
# Restore the reference bridges and their fillets, before the V9 decimation budget.
for ob in list(group.objects):
 k=base(ob)
 if k in ['Upper cover | tapered tube','Matte rib','Rolled bands','Barrel shroud highlight']:
  retired(ob);continue
 if k in ['Lowered stipple bed','Oval recessed surround','Handguard | smooth die with recessed flanks','Fore-end | bias knurl','Rear transition seam','Sling retainer','Fore-end screw','Eye swivel']:continue
 if k in ['Pin','Seat','Slot']:
  p=sum((ob.matrix_world@Vector(v) for v in ob.bound_box),Vector())/8
  if p.z<6:continue
 if k in ['Rib | tapered edges','Matte track edge','Rib bridge','Rib ramp','Rib side stamp','Notch','Rear base','Rib seat']:
  for md in ob.modifiers:
   if md.type=='BEVEL':md.segments=3
 if k in ['Seat','Slot','Pin','Bead face','Bead seat','Blade','Anti-glare cut','Rib seat']:
  for md in ob.modifiers:
   if md.type=='BEVEL':md.segments=1
 baked.append(ob)
# Axial sampling controls the reflection and the contact falloff of the bridges.
profile=np.array([(16.359,1.265),(17.216,1.278),(17.976,1.352),(20.63,1.352),
 (20.83,1.338),(21.,1.287),(21.319,1.207),(21.52,1.19),(22.667,1.185),(37.167,1.187),
 (37.31,1.201),(37.411,1.239),(37.734,1.346),(37.918,1.361),(38.17,1.369),
 (39.78,1.324),(40.056,1.23),(40.281,1.088),(40.349,.81),(40.354,.035)])
yr=list(profile[:,0])
for mid in [21.2,26.016,30.83,35.645,39.25]:
 for offset in [-1.38,-1.124,-1.03,-.975,-.88,-.693,0,.694,.87,.953,1.032,1.139,1.39]:
  t=mid+offset
  if min(abs(t-q)for q in yr)>.039 and 16.359<t<40.06:yr.append(t)
for t in np.arange(16.42,40.02,.666):
 if min(abs(t-q) for q in yr)>.336:yr.append(t)
yr=np.array(sorted(yr))
def radius(y):return float(np.interp(y,profile[:,0],profile[:,1]))
def tube(profile,n):return [[(.08+r*cos(k*tau/n),-y,6.656+r*sin(k*tau/n)) for k in range(n)]for y,r in profile]
core=grid('11 | Continuous blue tube',tube([(y,radius(y)) for y in yr],72),[satin,machined],lambda j,k:0)
# Narrow turned bands follow the shoulder instead of faceted, overlapping end caps.
for j,r in [(16.673,1.365),(16.804,1.42),(17.862,1.434),(21.074,1.303),(37.373,1.249),(39.881,1.356)]:
 foot=min(radius(j),radius(j+.092))-.023
 peak=max(r,max(radius(j),radius(j+.092))+.018)
 pr=[(j,foot),(j,peak-.018),(j+.007,peak-.005),(j+.019,peak),(j+.073,peak),(j+.086,peak-.005),(j+.092,peak-.02),(j+.092,foot)]
 band=grid('11 | Rolled transition',tube(pr,48),[satin,machined,steel],lambda i,k:1 if i in [0,6] else 2 if i in [1,5]else 0)
# Preserve the pattern frequency but feed it through one continuous strip.
# The submerged back closes the web, and each flute keeps a dark leading edge.
ridges=[]
for i in range(145):
 mid=18.564+i*.141
 for dy,z in [(-.0705,8.738),(-.051,8.739),(-.031,8.757),(-.017,8.761),(.017,8.761),(.031,8.757),(.051,8.739)]:
  ridges.append((mid+dy,z))
ridges.append((mid+.0705,8.738))
rows=[[(.08+x,-y,z-h)for x,h in [(-.434,.039),(-.425,.0),(.425,.0),(.434,.039)]]for y,z in ridges]
strip=grid('11 | Rib crown',rows,[satin,machined,steel],lambda i,k:1 if k!=1 or i%7 in (0,6) else 0 if i%7 in (1,5) else 2)
for p in strip.data.polygons:p.use_smooth=False
# Extract evaluated normals and maintain separate continuous materials and UV scale.
V=[];F=[];N=[];tone=[];tex=[];record=[];tags=[]
b.context.view_layer.update();dg=b.context.evaluated_depsgraph_get()
for o in baked:
 ob=o.evaluated_get(dg);me=ob.to_mesh();me.calc_loop_triangles()
 offset=len(V);start=len(F)
 verts=np.array([tuple(ob.matrix_world@v.co)for v in me.vertices])*[1.,-1.,1.]
 V.extend(verts.tolist());norm=ob.matrix_world.to_3x3().inverted().transposed()
 is_tube=o.name.startswith(('11 | Continuous','11 | Rolled transition'))
 for tri in me.loop_triangles:
  if tri.area<1e-9:continue
  face=np.array(tri.vertices);vv=verts[face]
  ns=np.array([tuple((norm@me.corner_normals[i].vector).normalized())for i in tri.loops])*[1.,-1.,1.]
  axis=np.abs(np.cross(vv[1]-vv[0],vv[2]-vv[0])).argmax()
  if is_tube and axis!=1:
   angle=np.unwrap(np.arctan2(vv[:,2]-6.656,vv[:,0]-.08))
   uv=np.stack((vv[:,1],angle*3.84/tau*2),axis=1)/3.84
  else:uv=vv[:,[i for i in range(3)if i!=axis]]/3.84
  material=me.materials[tri.material_index].name.split('|')[-1].strip()
  value={'Satin graphite':.68,'Parkerised':.96,'Blued cover':1.,'Recess':.14,'Faded phosphate print':4.2,'Pin heads':.67,'Dark oxide over pressed steel':.83}.get(material,.85)
  if o==strip:value={0:.64,1:.29,2:.73}[tri.material_index]
  if base(o)=='Rib | tapered edges':value=.59
  if base(o)=='Rib bridge':value=.82
  if is_tube and o!=core:value*=.91
  F.append(face+offset);N.append(ns);tone.append(value);tex.append(uv)
 record.append([o.name,len(F)-start])
 ob.to_mesh_clear()
v=np.asarray(V);f=np.asarray(F);n=np.array(N);uv=np.array(tex)
D=np.load(A.parent/'Finish10/exterior.npz')
keep=~np.isin(D['part'],['GasTube'])
tp=D['t'][keep];vp=D['v'];pts=vp[tp]
subset=(pts[:,:,1].max(1)>14)&(pts[:,:,1].min(1)<43)&(pts[:,:,2].min(1)>2.9)
ii,kk=np.unique(tp[subset],return_inverse=True)
ctx=np.vstack([v,vp[ii]])
# Stable local occlusion from the actual fitted exterior. Bake on tangent islands.
tree=BVHTree.FromPolygons(ctx,np.vstack([f[:,::-1],kk.reshape(-1,3)[:,::-1]+len(v)]),all_triangles=True)
def ambient(ids,positions,normals):
 phi=math.pi*(3-math.sqrt(5));directions=[]
 for j in range(36):
  u=(j+.5)/36.
  directions.append((math.sqrt(u)*math.cos(j*phi),math.sqrt(u)*math.sin(j*phi),math.sqrt(1-u)))
 values=[]
 for idx,normal in zip(ids,normals):
  nz=Vector(normal).normalized();nx=nz.orthogonal().normalized();ny=nz.cross(nx)
  pos=Vector(positions[idx])+nz*.006
  val=0.
  for q,r,s in directions:
   hit=tree.ray_cast(pos,nx*q+ny*r+nz*s,1.165)
   if hit[0] is not None:val+=(1.-hit[3]/1.165)**1.32
  values.append(val/len(directions))
 return np.asarray(values)
flat=f.ravel();nn=n.reshape(-1,3)
hn,remap=np.unique(np.column_stack([flat,np.rint(nn*32).astype('i')]),axis=0,return_inverse=True)
occ=ambient(hn[:,0],v,hn[:,1:]/32.)[remap.reshape(-1)].reshape(-1,3)
np.savez_compressed(A/'front.npz',v=v,t=f,n=n,tone=tone,uv=uv,occ=occ)
(A/'front.json').write_text(json.dumps(dict(source='Photo09',pieces=record,triangles=len(f),verts=len(v),rays=36),indent=1),'utf8')
print('F11_FORE',len(f),len(v),len(hn),flush=True)
