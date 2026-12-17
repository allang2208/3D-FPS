import sys,itertools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from variants import *
import variants as v
loadscene()
sc=v.sc
floor=sc.objects['Slate • shadow']
fc=floor.driver_add('location',2);d=fc.driver;d.type='SCRIPTED';d.expression='-.095 if slot>0 else 0'
u=d.variables.new();u.name='slot';u.type='SINGLE_PROP'
parts=accessories()
# All original art is still visible at zero. Every slider is a game-slot visual override.
slots={'Optic':[],'Spur':[],'Side':[],'Nose':[],'Cell':[],'Pad':[]}
for key,(ob,fam) in parts.items():slots[fam].append(key)
controller=bpy.data.objects.new('00   |   EQUIP     •     0 = ROSELINE',None)
sc.collection.objects.link(controller);controller.empty_display_type='CIRCLE';controller.empty_display_size=.02
u.targets[0].id=controller;u.targets[0].data_path='["Cell"]'
controller.location=(.02,0,.12)
for fam,opts in slots.items():
 controller[fam]=0
 controller.id_properties_ui(fam).update(min=0,max=len(opts),default=0,description='0 • RoseLine   '+', '.join(str(i+1)+' '+label for i,label in enumerate(opts)))
def drv(ob,prop,k,expr):
 fc=ob.driver_add(prop);d=fc.driver;d.type='SCRIPTED';d.expression=expr
 u=d.variables.new();u.name='slot';u.type='SINGLE_PROP';t=u.targets[0];t.id=controller;t.data_path='["'+k+'"]'
def show(ob,k,expr):
 for prop in ('hide_render','hide_viewport'):drv(ob,prop,k,expr)
def posekey(ob,fam,index,xyz):
 if not ob.data.shape_keys:ob.shape_key_add(name='Basis')
 shape=ob.shape_key_add(name='Seat  /  '+slots[fam][index-1],from_mix=False)
 shape.data.foreach_set('co',np.ascontiguousarray(xyz,dtype=np.float32).ravel())
 drv(shape,'value',fam,'1.0 if slot=='+str(index)+' else 0.0')
for ob in v.hero:
 for fam,p in [('Cell','09 '),('Pad','11 '),('Nose','01 ')]:
  if ob.name.startswith(p):show(ob,fam,'slot>0')
for ob in sc.objects:
 if ob.type=='FONT' and ob.location.x>.485:show(ob,'Nose','slot>0')
# The originals are placed as geometry witnesses with simple neutral comparison materials.
root=coll('03   |   FIT LIBRARY     •     project meshes')
vismats=[mat('Fit graphite',(.046,.049,.052),.66,.41),mat('Fit rubber',(.018,.019,.021),.04,.62),mat('Fit insert',(.075,.082,.085),.68,.31),mat('Fit glass',(.015,.08,.11),.49,.21)]
rig=sc.objects['ASH-12   /   RoseLine']
def bind(o,bone):
 m=o.matrix_world.copy();o.data=o.data.copy();o.data.transform(m)
 o.matrix_world=Matrix.Identity(4);o.parent=rig;o.vertex_groups.clear()
 vg=o.vertex_groups.new(name=bone);vg.add(list(range(len(o.data.vertices))),1,'REPLACE');mod=o.modifiers.new('WPN','ARMATURE');mod.object=rig
for fam,opts in slots.items():
 c=coll(fam,root)
 for i,key in enumerate(opts):
  o=parts[key][0];c.objects.link(o)
  o.hide_set(False);o.hide_render=False;o.hide_viewport=False
  o.name='Fit. '+fam+'  '+str(i+1)+'   '+key
  bind(o,'WPN_SOCKET_Magazine' if fam=='Cell' else 'WPN_root')
  m=o.data
  for j,slot in enumerate(m.materials):
   n=slot.name.lower() if slot else ''
   m.materials[j]=vismats[3 if ('lens' in n or 'glass' in n) else 1 if ('rubber' in n or 'poly' in n) else 2 if 'steel' in n or 'metal' in n else 0]
  show(o,fam,'slot!='+str(i+1))
# Restore the project's unaltered side strip underneath the side device.
host=sc.objects['Factory shell • immutable rest mesh']
orig,arm,a=src();ids=set(edges(orig)[112][1])
data=orig.data.copy();data.transform(F.inverted())
bm=bmesh.new();bm.from_mesh(data);bm.verts.ensure_lookup_table()
bmesh.ops.delete(bm,geom=[p for p in bm.verts if p.index not in ids],context='VERTS');bm.to_mesh(data);bm.free()
data.materials.clear();data.materials.append(vismats[0])
side=bpy.data.objects.new('Fit. Native side • restored',data);root.objects.link(side);bind(side,'WPN_root')
show(side,'Side','slot==0')

# The accessories are copies at project transforms. Conform the local character skin in a non-destructive pose.
def solve(ob,guest,family,delta,ix):
 M=ob.data;M.calc_loop_triangles()
 vertices=np.asarray([x.co for x in M.vertices],dtype=float)
 tris=np.array([tuple(x.vertices) for x in M.loop_triangles])
 tree,g,_,lo,hi=geo_info(guest)
 region=((np.maximum(vertices,vertices+delta)[tris].max(1)>=lo-.001)&(np.minimum(vertices,vertices+delta)[tris].min(1)<=hi+.001)).all(axis=1)
 T=tris[region]
 if not len(T):return
 def hits(s):
  return len(tree.overlap(BVHTree.FromPolygons(vertices+delta*s,T,all_triangles=True)))
 a,b=0.,1.
 cross=hits(0)
 if bool(hits(1))==bool(cross):
  print('No transition',ob.name,guest.name,cross,hits(1),flush=True)
  if not cross:return
 else:
  for _ in range(15):
   s=(a+b)/2
   if bool(hits(s))==bool(cross):a=s
   else:b=s
  b=b+.00032 if cross else a-.00032
 print('seat',guest.name,ob.name,b,hits(b),flush=True)
 posekey(ob,family,ix,vertices+delta*b)
# Additional cross-sections are only needed in the switchable studio copy.
# Interpolate existing UVs so the inner skin can seat two independently driven options.
liner=sc.objects['03  Spine'].data
bm=bmesh.new();bm.from_mesh(liner)
for x in [-.319,-.306,-.188,-.142,-.136,-.127,-.118,-.098,-.012,.054,.074,.15,.184]:
 bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),dist=.0000009,plane_co=(x,0,0),plane_no=(1,0,0))
bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=.00000012)
bm.to_mesh(liner);bm.free();liner.update()
v.sc.view_layers[0].update()
for family,names in [('Optic',['08  Arcade']),('Spur',['03  Spine','04  Petal']),('Side',[side.name]),('Nose',['02  Obsidian'])]:
 for name in names:
  ob=sc.objects[name]
  a=np.array([p.co for p in ob.data.vertices])
  d=np.zeros_like(a);x,y,z=a.T
  if family=='Optic':d[:,2]=-np.clip((z+.041)/.034,0,1)*.023
  if family=='Spur':d[:,2]=np.clip((-.094-z)/.046,0,1)*.028*np.clip((x-.158)/.045,0,1)
  if family=='Side':d[:,1]=np.clip((y-.018)/.012,0,1)*(-.006)
  if family=='Nose':d[:,0]=-np.clip((x-.37)/.133,0,1)*.104
  for ix,opt in enumerate(slots[family]):solve(ob,parts[opt][0],family,d,ix+1)
# The R2 cover is rigid. Seat the optional old pad as a unit using its
# own visual-fit key, leaving the reference sockets and artwork unchanged.
rest=parts['rest'][0];base=np.array([p.co for p in rest.data.vertices])
rest.data.calc_loop_triangles()
tris=[tuple(t.vertices) for t in rest.data.loop_triangles]
hosts=[geo_info(o)[0] for o in v.hero if o.name.startswith(('03','05','06','07','10','16'))]
def pad_hits(dz):
 pad=BVHTree.FromPolygons(base+np.array([0.,0.,dz]),tris,all_triangles=True)
 return sum(len(pad.overlap(h)) for h in hosts)
lo=0.;hi=.06
if pad_hits(0)>0:
 for n in range(17):
  mid=.5*(lo+hi)
  if pad_hits(mid):lo=mid
  else:hi=mid
 correction=hi+.000008
 posekey(rest,'Pad',1,base+np.array([0.,0.,correction]))
 print('Rigid legacy rest variant',correction,pad_hits(correction),flush=True)
 (WORK/'rest-variant.json').write_text(json.dumps(dict(blender_display_offset=correction,changed_game_assets=False)))
# Tuck the inner liner inside the fitted upper portion of the alternate cell.
ob=sc.objects['03  Spine']
a=np.asarray([p.co for p in ob.data.vertices]);x,y,z=a.T
d=np.zeros_like(a)
d[:,2]=np.maximum(-.043-z,0)*.865*np.clip((.074-x)/.02,0,1)*np.clip((x+.127)/.009,0,1)
solve(ob,parts['extended'][0],'Cell',d,1)
def set_slots(config):
 for fam in slots:controller[fam]=config.get(fam,0)
 controller.update_tag();bpy.context.view_layer.update()
checks=[
 dict(Optic=1,Spur=1,Side=1,Nose=1,Cell=1,Pad=1),
 dict(Optic=2,Spur=2,Side=2,Nose=2,Cell=1,Pad=1),
 dict(Optic=3,Spur=3,Side=1,Pad=1),
 dict(Optic=4,Spur=4,Side=2,Cell=1),
 dict(Optic=5,Spur=2,Side=1,Nose=1,Cell=1,Pad=1),
 dict(Optic=6,Spur=3,Side=2,Nose=2,Cell=1,Pad=1)]
(P/'SlotIndex.json').write_text(json.dumps({'defaults':0,'slots':slots,'presets':checks},indent=2))
set_slots({})
bpy.ops.object.select_all(action='DESELECT');controller.select_set(True);bpy.context.view_layer.objects.active=controller
for screen in bpy.data.screens:
 for area in screen.areas:
  if area.type=='PROPERTIES':area.spaces.active.context='OBJECT'
bpy.data.orphans_purge(do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath=str(P/'ASH12_RoseLine_R3_Studio.blend'),compress=True,relative_remap=False)

if 'skip' not in sys.argv:
 set_slots(checks[0]);view(735,412,1344,720,1,(.21,1,.28));render('mount_test',8)
 set_slots(checks[3]);view(687,371,1420,780,1,(-.22,1,.27));render('mount_test2',8)
