import sys,itertools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from fit import *
loadscene()
sc=v.sc
floor=sc.objects['Slate • shadow']
fc=floor.driver_add('location',2);d=fc.driver;d.type='SCRIPTED';d.expression='-.095 if slot>0 else 0'
u=d.variables.new();u.name='slot';u.type='SINGLE_PROP'
parts,changes=adjust()
# All original art is still visible at zero. Every slider is a game-slot visual override.
slots={'Optic':[],'Spur':[],'Side':[],'Nose':[],'Cell':[],'Pad':[]}
for key,(ob,fam) in parts.items():slots[fam].append(key)
controller=bpy.data.objects.new('00   |   EQUIP     •     0 = ECLIPSE-X',None)
sc.collection.objects.link(controller);controller.empty_display_type='CIRCLE';controller.empty_display_size=.02
u.targets[0].id=controller;u.targets[0].data_path='["Cell"]'
controller.location=(.02,0,.12)
for fam,opts in slots.items():
 controller[fam]=0
 controller.id_properties_ui(fam).update(min=0,max=len(opts),default=0,description='0 • Eclipse-X   '+', '.join(str(i+1)+' '+label for i,label in enumerate(opts)))
def drv(ob,prop,k,expr):
 fc=ob.driver_add(prop);d=fc.driver;d.type='SCRIPTED';d.expression=expr
 u=d.variables.new();u.name='slot';u.type='SINGLE_PROP';t=u.targets[0];t.id=controller;t.data_path='["'+k+'"]'
def show(ob,k,expr):
 for prop in ('hide_render','hide_viewport'):drv(ob,prop,k,expr)
for fam,obs in changes.items():
 for ob,altob in zip(v.hero,obs):
  if ob==altob:continue
  if not ob.data.shape_keys:ob.shape_key_add(name='Basis')
  shape=ob.shape_key_add(name='Fit   /   '+fam,from_mix=False)
  buf=np.zeros(len(ob.data.vertices)*3,dtype=np.float32)
  altob.data.vertices.foreach_get('co',buf);shape.data.foreach_set('co',buf)
  drv(shape,'value',fam,'1.0 if slot>0 else 0.0')
  bpy.data.objects.remove(altob,do_unlink=True)
for ob in v.hero:
 for f,p in [('Cell',('00.4','09')),('Pad',('06',)),('Spur',('07',)),('Nose',('10',))]:
  if ob.name.startswith(p):show(ob,f,'slot>0')
# The originals are placed as geometry witnesses with simple neutral comparison materials.
root=coll('03   |   FIT LIBRARY     •     project meshes')
vismats=[mat('Fit graphite',(.046,.049,.052),.66,.41),mat('Fit rubber',(.018,.019,.021),.04,.62),mat('Fit insert',(.075,.082,.085),.68,.31),mat('Fit glass',(.015,.08,.11),.49,.21)]
rig=sc.objects['ASH-12   /   Eclipse-X']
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
from touch import conform
conform(v,parts,slots,controller,drv,side)
report={}
def set_slots(config):
 for fam in slots:controller[fam]=config.get(fam,0)
 controller.update_tag();bpy.context.view_layer.update()
def check(label,config):
 set_slots(config)
 deps=bpy.context.evaluated_depsgraph_get();deps.update()
 objs=[o.evaluated_get(deps) for o in v.hero if not o.hide_render]
 candidates={slots[f][val-1]:(parts[slots[f][val-1]][0].evaluated_get(deps),f) for f,val in config.items() if val}
 print('CASE',label,flush=True)
 details=test(candidates,{f:objs for f in slots})
 report[label]=details
 if label.endswith('1'):
  from collections import Counter
  ob=next(o for o in objs if o.name.startswith('01'));orig=v.sc.objects['01  Spine']
  geo,vs,tri,lo,hi=geo_info(ob);other=geo_info(candidates['extended'][0])[0]
  gs=edges(orig);ref={idx:j for j,(_,ids) in enumerate(gs) for idx in ids}
  hits=Counter(ref[tri[j,0]] for i,j in other.overlap(geo))
  for k,(_,ids) in enumerate(gs):
   pos=vs[ids]*1000
   print('SHELL',k,hits[k],pos.min(0).round(1),pos.max(0).round(1))
checks=[
 dict(Optic=1,Spur=1,Side=1,Nose=1,Cell=1,Pad=1),
 dict(Optic=2,Spur=2,Side=2,Nose=2,Cell=1,Pad=1),
 dict(Optic=3,Spur=3,Side=1,Pad=1),
 dict(Optic=4,Spur=4,Side=2,Cell=1),
 dict(Optic=5,Spur=2,Side=1,Nose=1,Cell=1,Pad=1),
 dict(Optic=6,Spur=3,Side=2,Nose=2,Cell=1,Pad=1)]
for j,q in enumerate(checks):check('Layout '+str(j+1),q)
(WORK/'multi.json').write_text(json.dumps(report,indent=1))
(P/'SlotIndex.json').write_text(json.dumps({'defaults':0,'slots':slots,'presets':checks},indent=2))
set_slots({})
bpy.ops.object.select_all(action='DESELECT');controller.select_set(True);bpy.context.view_layer.objects.active=controller
for screen in bpy.data.screens:
 for area in screen.areas:
  if area.type=='PROPERTIES':area.spaces.active.context='OBJECT'
bpy.data.orphans_purge(do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath=str(P/'ASH12_EclipseX_Studio.blend'),compress=True,relative_remap=False)
if 'fast' in sys.argv:sys.exit(0)
set_slots(checks[0]);view(543,370,1840,962,.85,(.16,1,.16));render('mount_test',10)
set_slots(checks[3]);view(674,396,1520,842,.93,(-.29,1,.27));render('mount_test2',8)
