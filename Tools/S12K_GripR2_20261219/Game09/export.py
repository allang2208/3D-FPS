import bpy as b,bmesh,os,json,sys,math,numpy as np,collections
from pathlib import Path
from mathutils import Vector,Matrix
O=Path(os.environ['S12K_WORK']);A=Path(os.environ['S12K_ART']);P=Path(os.environ['S12K_ROOT'])
b.ops.wm.open_mainfile(filepath=str(A.parent/'Photo09/S12K_Photo09.blend'))
sc=b.context.scene;sc.frame_set(1);b.context.view_layer.update()
def selected(o):
 return o.type in ('FONT','MESH','CURVE') and any(c.name.startswith(('08 | 01','08 | 02','08 | 03','08 | 04','08 | 05','08 | 06','09 | Side','09 | Fastener'))for c in o.users_collection)

# Preserve the current game's magazine and operating parts. Only the changed
# static surface sections travel from the review file. Coordinates are in WPN_root space.
colmap={'01':'Body','02':'Body','03':'GasTube','04':'Stock','05':'Barrel','06':'Magazine'}
def section(o):
 nm=o.name
 if nm=='08 | Retained V7 trigger group':return 'Body'
 if any(c.name.startswith('09 | Side')for c in o.users_collection):return 'Body'
 if any(c.name.startswith('09 | Fastener')for c in o.users_collection):return 'Fasteners'
 if not selected(o):return None
 coll=o.users_collection[0].name[5:7]
 if coll=='06':return None
 if nm.startswith(('Dry edge','Rubbed steel','Barrel shroud highlight')):return None
 if coll=='01':
  if nm.startswith(('Continuous formed','Cover button','Fold at back','Rear latch','Rear lip','Release button','Rolled rear','Rolled side','Thumb press')):return 'ReceiverCover'
 if coll in ['01','02']:
  if nm.startswith(('Interior','Pin','Recessed bushing','Seat','Rounded rivet','Slot')):return 'Fasteners'
  if o.type=='FONT' or nm.startswith('Stamped seal'):return 'LaserMark'
 if coll=='03':
  if nm.startswith(('Handguard','Fore-end |','Lowered stipple','Oval recessed','Rear transition','Eye swivel','Fore-end screw','Sling retainer')):return 'Handguard'
  if nm.startswith(('Pin','Seat','Slot')):
   p=sum((o.matrix_world@Vector(v)for v in o.bound_box),Vector())/8
   if p.z<6.:return 'Handguard'
 if coll=='04':
  if nm.startswith(('Grip |','Pistol grip','08 | 2 / 1')):return 'RearGrip'
  if nm.startswith(('Rubber heel','Heel |','Shoulder pad','Cap well','Fastener')):return 'StockPad'
  if nm.startswith(('Knuckle','Hinge cap','Burnish band')):return 'Body'
 return colmap[coll]
def configure(ob,part):
 nm=ob.name
 if ob.type=='FONT':
  ob.data.resolution_u=3;ob.data.extrude=0.;ob.data.bevel_depth=0.
  return
 if ob.type=='CURVE':
  ob.data.bevel_resolution=0;ob.data.resolution_u=5
  return
 if nm.startswith(('Fore-end | bias','Pistol grip | fine')):return
 # Author the bevel density before decimation. The focal piece keeps its own
 # curves, chamfers and normal breaks. Small repeated parts avoid extra bevel rings.
 for md in ob.modifiers:
  if md.type=='BEVEL':
   if nm.startswith(('Matte rib','Anti-glare','Straight knurl','Shoulder pad','Heel |','Paddle texture','Thumb press')):
    md.show_viewport=False;md.show_render=False
   elif nm.startswith('09 | Integral'):md.segments=3
   else:md.segments=2 if nm.startswith(('Bent receiver','Front shoulder','Rib ramp','Rib | tapered'))else 1
 budgets={'Handguard | smooth':9000,'Continuous formed':6280,'Buttstock | dished':5520,'Pistol grip | rolled':3730,
 'Rubber heel':719,'Rolled rear closure':510,'Barrel | eased':1130,'Rolled nose':980,
 'Upper cover |':1270,'09 | Integral':None,'09 | ':312,'Recessed bushing':198,
 'Rounded rivet':192,'Seat':94,'Interior':84,'Pin':119,'Folded lower lip':84,'Rear lip':98,
 'Grip | mould':310,'Oval recessed':518,'Lowered stipple':238,'Buttstock |':268,
 'Hinge cap':157,'Knuckle':195,'Sling swivel':154,'Rib seat':123,'Rolled bands':244,
 'Cover button':128,'Front ring':268,'Shoulder |':290,'Black end':248}
 target=next((t for n,t in budgets.items() if nm.startswith(n)),398 if part in ('Barrel','GasTube') else 225)
 if nm.startswith('08 | Retained'):return
 # Re-segment small turned parts before the bevel. Keep circular profiles truly round.
 n=len(ob.data.vertices)//2
 if len(ob.data.polygons)==n+2 and len(ob.data.vertices)==2*n and n>=32:
  rings=ob.data
  stride=4 if nm.startswith(('Seat','Interior','Pin','Cap well','Fastener','Bead','Eye swivel','Fore-end screw','Blade')) else 3 if n>=96 else 2
  if n%stride:stride=2
  width=n//stride
  points=[tuple(rings.vertices[j+i*stride].co) for j in [0,n] for i in range(width)]
  faces=[(i,(i+1)%width,(i+1)%width+width,i+width)for i in range(width)]
  faces.extend([tuple(reversed(range(width))),tuple(range(width,width*2))])
  rings.clear_geometry();rings.from_pydata(points,[],faces)
  bm=bmesh.new();bm.from_mesh(rings);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
  for f in bm.faces:f.smooth=len(f.verts)==4
  bm.to_mesh(rings);bm.free();rings.update()
  if nm.startswith(('Seat','Interior','Light break','Front ring | light','Recess under rim')):
   for md in ob.modifiers:
    if md.type=='BEVEL':md.show_viewport=False;md.show_render=False
  return
 if target is not None and len(ob.data.polygons)>65:
  # Use geometric error priorities on dense continuous curves. Flat stamped
  # marks and the compound shape of the approved side bracket bypass this pass.
  base_count=sum(len(p.vertices)-2 for p in ob.data.polygons)
  if len(ob.modifiers)>0 and not nm.startswith(('09 |','Continuous formed','Buttstock | dished','Handguard | smooth','Pistol grip | rolled')):
   base_count=int(base_count*1.45)
  if base_count>target:
   md=ob.modifiers.new('V9 curve budget','DECIMATE');md.ratio=min(1.,target/base_count)
   md.use_collapse_triangulate=True
def tone(nm,mat,part):
 if part=='LaserMark':return .232 if mat in ['Impression','Pressed lettering'] else 3.85
 if nm.startswith('09 | '):
  return {'Satin flats':1.094,'Shaded relief':.232,'Edge burnish':2.3,'Domed carbon steel':.914,'Satin witness':3.072}.get(mat,.821)
 if nm.startswith('Matte rib'):return 1.19
 if nm.startswith('Straight knurl'):return 1.39
 if nm.startswith('Paddle'):return .765
 if part=='Fasteners':return {'Recess':.174,'Dark oxide over pressed steel':1.28,'Edge rub':4.27}.get(mat,.953)
 if part in ('Stock','Handguard','RearGrip','StockPad'):
  return {'Grip field':.668,'Satin graphite':.57,'Dark oxide over pressed steel':.912,'Recess':.21,'Pressed lettering':.36,'Edge rub':2.641,'Die checkering':1.266,'Pin heads':1.1}.get(mat,1.)
 return {'Blued cover':1.,'Recess':.151,'Satin graphite':.625,'Pin heads':.74,'Parkerised':1.13,'Edge rub':3.83,'Faded phosphate print':4.6,'Black receiver lacquer':.855}.get(mat,.961)
objects=[]
for ob in list(sc.objects):
 part=section(ob)
 if not part or ob.hide_render:continue
 configure(ob,part);objects.append((ob,part))
dg=b.context.evaluated_depsgraph_get();b.context.view_layer.update()
V=[];F=[];N=[];M=[];T=[];records=[]
def pattern(o,part):
 # Re-cut every moulded diamond as four sides and a closed, flat base.
 # The visible peaks keep the original positions; only the hidden loops go.
 raw=[tuple(o.matrix_world@v.co) for v in o.data.vertices];sign=1 if raw[0][0]>.08 else -1
 if len(raw)%12:raise RuntimeError('Unexpected grip cells')
 for j in range(0,len(raw),12):
  verts=raw[j:j+4]+[tuple(sum((Vector(a)for a in raw[j+8:j+12]),Vector())/4)]
  k=len(V);V.extend((x,-y,z)for x,y,z in verts)
  for ii,face in enumerate([(0,1,4),(1,2,4),(2,3,4),(3,0,4),(0,1,2),(2,3,0)]):
   a,b1,c=[Vector(verts[i])for i in face];norm=(b1-a).cross(c-a).normalized()
   if norm.x*sign*(1 if ii<4 else -1)<0:face=face[::-1];norm=-norm
   F.append([k+i for i in face]);N.append([(norm.x,-norm.y,norm.z)]*3);M.append(part);T.append(1.226 if ii<4 else .592)
def append(o,part):
 if o.name.startswith(('Fore-end | bias','Pistol grip | fine')):return pattern(o,part)
 ob=o.evaluated_get(dg);me=ob.to_mesh();me.calc_loop_triangles();mat=ob.matrix_world;rot=mat.to_3x3().inverted().transposed()
 table=[tone(o.name,m.name.split('|')[-1].strip(),part)for m in me.materials];offset=len(V)
 verts=[tuple(mat@v.co)for v in me.vertices]
 V.extend((x,-y,z) for x,y,z in verts)
 for tri in me.loop_triangles:
  if tri.area<1.e-8:continue
  mi=tri.material_index
  if o.name.startswith('08 | Retained') and mi!=0:continue
  normals=[]
  for i in tri.loops:
   vn=(rot@me.corner_normals[i].vector).normalized()
   if vn.length<.99:vn=(rot@tri.normal).normalized()
   normals.append((vn.x,-vn.y,vn.z))
  F.append([offset+i for i in tri.vertices]);N.append(normals);M.append(part);T.append(table[mi])
 ob.to_mesh_clear()
for ob,part in objects:
 start=len(F);append(ob,part);records.append([ob.name,len(F)-start,part])
# V7 has the final right-hand safety mesh and shoulder heads with the same
# surface mapping. Only keep those that Photo09 actually displays.
d=json.loads((A.parent/'Game07/game.json').read_text('utf8'))
idx=0;offset=len(V);V.extend(d['positions'])
for name,n in json.loads((A.parent/'Game07/pieces.json').read_text('utf8'))['nodes']:
 ob=b.data.objects.get(name)
 if name.startswith('07 |') and ob and not ob.hide_render and not name.startswith('07 | rounded blued'):
  part=d['parts'][idx]
  for k in range(idx,idx+n):
   F.append([offset+i for i in d['triangles'][k]]);N.append(d['normals'][k]);M.append(d['parts'][k]);T.append(d['tone'][k])
  records.append([name,n,part])
 idx+=n
un,tri=np.unique(np.asarray(F),return_inverse=True)
verts=np.array(V)[un];tri=tri.reshape(-1,3)
np.savez(O/'exterior.npz',v=verts,t=tri,n=np.array(N),part=np.array(M),tone=np.array(T))
report=dict(parts=dict(collections.Counter(M)),nodes=records,vertices=len(verts),triangles=len(tri))
(A/'pieces.json').write_text(json.dumps(report,indent=1),'utf8')
print('V9_EXPORT',len(verts),len(tri),report['parts'],flush=True)
