"""Turn the approved exterior into material sections in WPN_root space. No set dressing."""
import bpy as b, bmesh, numpy as np, os, json, collections, math
from pathlib import Path
from mathutils import Vector
O=Path(os.environ['S12K_WORK']);art=Path(os.environ['S12K_ART']);P=Path(os.environ['S12K_ROOT'])
sc=b.context.scene;sc.frame_set(1)
keys=['Body','StockPad','Fasteners','Barrel','GasTube','ReceiverCover','ReceiverInterior','Bolt','Handguard','MagRelease','Magazine','RearGrip','Safety','ShellBrass','ShellPlastic','Stock','Trigger','LaserMark','Body','Body']
objects=list(sc.objects)
for o in objects:
 if o.name in ('05 | shade motion','WPN_bolt | R2 compressed'):o.location.y=0.
 elif o.name=='S12K | continuous polymer skin':
  m=o.modifiers.new('Retain moulding','DECIMATE');m.ratio=.019
 elif o.name.startswith('07 | safety with'):
  m=o.modifiers.new('Preserve formed edge','DECIMATE');m.ratio=.044
 elif o.name.startswith('07 | stamp '):
  o.data.resolution_u=4;o.data.bevel_depth=0.;o.data.extrude=0.
 elif o.name.startswith('07 | ') and o.type=='MESH' and len(o.data.polygons)>195:
  m=o.modifiers.new('Round head','DECIMATE');m.ratio=.26
 elif o.name.startswith('Stud'):
  for m in o.modifiers:
   if m.type=='BEVEL':m.segments=1
  m=o.modifiers.new('Stud','DECIMATE');m.ratio=.24
 elif o.name.startswith('S12K | ') and 'polymer skin' not in o.name:
  m=o.modifiers.new('Foot','DECIMATE');m.ratio=.38
 elif o.name.startswith('Fore-end | low'):
  m=o.modifiers.new('Ribs','DECIMATE');m.ratio=.48
b.context.view_layer.update();dg=b.context.evaluated_depsgraph_get()
V=[];T=[];N=[];A=[];H=[];M=[];counter=collections.Counter();sources=[]
def add(o,part,tag='fixed',mul=1.):
 ob=o.evaluated_get(dg);me=ob.to_mesh()
 if not me:return
 me.calc_loop_triangles()
 mat=ob.matrix_world.copy();norm=mat.to_3x3().inverted().transposed()
 vi=len(V);pos=[tuple(mat@v.co)for v in me.vertices]
 pos=[(x,-y,z)for x,y,z in pos];V.extend(pos)
 polish=me.attributes.get('ShoulderPolish')
 start=len(T)
 for tri in me.loop_triangles:
  ix=tri.material_index
  if part=='base':
   if ix not in (0,2,8,12,17,18,19):continue
   name=keys[ix];fac={18:.86,19:.84,2:.80,17:1.25}.get(ix,1.)
  else:
   name=part;fac=mul
   if name=='Handguard':fac=[.34,.79,.98,.69][min(ix,3)]
   if name=='Safety' and 'safety with' in o.name:fac=[1.,.68,3.18][ix]
   if name=='Magazine' and polish:fac+=sum(polish.data[i].value for i in tri.vertices)*.139
  if tri.area<1.5e-8:continue
  normtri=[]
  for lid in tri.loops:
   n=(norm@me.corner_normals[lid].vector).normalized()
   normtri.append((n.x,-n.y,n.z))
  T.append([vi+j for j in tri.vertices]);N.append(normtri);A.append(name);H.append(tag);M.append(fac);counter[name]+=1
 sources.append((o.name,len(T)-start))
 ob.to_mesh_clear()
for o in objects:
 if o.type not in ('MESH','CURVE','FONT') or o.hide_render or all(c.hide_render for c in o.users_collection):continue
 nm=o.name
 if nm=='Saiga12K_SurfaceRebuilt':add(o,'base')
 elif nm.startswith('Fore-end |'):add(o,'Handguard')
 elif nm.startswith('S12K | '):add(o,'Magazine','mag',.44 if 'join' in nm else .79 if 'foot' in nm else 1.)
 elif nm.startswith('07 | '):
  if 'rounded blued' in nm:add(o,'Bolt','bolt')
  elif 'stamp ' in nm:add(o,'LaserMark','fixed',8. if 'Worn through' in o.data.materials[0].name else .26)
  elif 'safety with' in nm or 'pivot' in nm:add(o,'Safety')
  elif o.type=='MESH':add(o,'Fasteners','fixed',1.35 if 'pressing' in nm else .84)
 elif o.users_collection[0].name.startswith('05 |'):
  if 'worn finish' in nm:continue
  if o.parent and 'shade motion' in o.parent.name:add(o,'Bolt','shade',.71 if 'edge' not in nm else 1.64)
  elif o.parent and 'WPN_bolt' in o.parent.name:add(o,'Bolt','bolt',1.94 if 'polished' in nm else 1.)
  else:add(o,'ReceiverInterior','fixed',3.32 if ('glint' in nm or 'wear line' in nm) else 1.)
 elif nm.startswith('Stud') and o.location.y<7.55 and o.location.z>0:add(o,'Fasteners')
# Retain the previously occluded magazine top where the visible V7 shell ends.
orig=json.loads((P/'SourceAssets/Saiga12KClosure20261018/Authoring/gun.json').read_text())
bm=bmesh.new()
verts=[bm.verts.new((x,-y,z))for x,y,z in orig['positions']]
for part,t in zip(orig['parts'],orig['triangles']):
 if part=='Magazine':bm.faces.new([verts[i]for i in t])
bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS')
cut=bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),dist=1.e-6,plane_co=(0,0,1.472),plane_no=(0,0,1),clear_inner=True)
edges=[e for e in cut['geom_cut'] if isinstance(e,bmesh.types.BMEdge)and e.is_boundary]
if edges:bmesh.ops.holes_fill(bm,edges=edges,sides=0)
bm.normal_update();me=b.data.meshes.new('Magazine shoulder');bm.to_mesh(me);bm.free();me.update()
top=b.data.objects.new('Magazine shoulder',me);sc.collection.objects.link(top);b.context.view_layer.update();add(top,'Magazine','mag',.83)
# Preserve the far side of the original action and the covered tube.
bm=bmesh.new();verts=[bm.verts.new((x,-y,z))for x,y,z in orig['positions']]
for part,t in zip(orig['parts'],orig['triangles']):
 if part=='Bolt':bm.faces.new([verts[i]for i in t])
bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS')
cut=bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),dist=1.e-6,plane_co=(.77,0,0),plane_no=(1,0,0),clear_inner=True)
edges=[e for e in cut['geom_cut'] if isinstance(e,bmesh.types.BMEdge)and e.is_boundary]
if edges:bmesh.ops.holes_fill(bm,edges=edges,sides=0)
bm.normal_update();me=b.data.meshes.new('Far side');bm.to_mesh(me);bm.free();me.update()
far=b.data.objects.new('Bolt reverse',me);sc.collection.objects.link(far);b.context.view_layer.update();add(far,'Bolt','bolt')
idx,tri=np.unique(np.array(T),return_inverse=True);v=np.asarray(V)[idx];t=tri.reshape(-1,3)
normal=np.asarray(N);parts=np.array(A);motion=np.array(H)
source=dict(positions=v.round(6).tolist(),triangles=t.tolist(),normals=normal.round(6).tolist(),parts=A,motion=H,tone=np.round(M,4).tolist())
(art/'game.json').write_text(json.dumps(source,separators=(',',':')),'utf8')
(art/'pieces.json').write_text(json.dumps(dict(parts=counter,nodes=sources),indent=1),'utf8')
print('V7_EXPORT',len(v),len(t),counter,flush=True)
