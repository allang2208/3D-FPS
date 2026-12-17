import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from stage import *
init()
# RGB in sRGB, metal, perceptual roughness
palette={
 'body':('45464a',.67,.45),'gun':('34353a',.64,.38),'steel':('68696d',.79,.34),'satin':('939798',.82,.31),'rim':('222329',.58,.35),'black':('101018',.21,.51),
 'rose':('e6a7ad',.34,.325),'blush':('d8969f',.34,.35),'dust':('ad717b',.51,.406),'mauve':('bc818a',.49,.38),'petal':('f5c1c4',.29,.319),
 'pearl':('dddcd3',.31,.34),'milk':('c5c6bc',.3,.37),'white':('f3f2ea',.27,.32),'nickel':('9ea09c',.54,.39),
 'wine':('612c3c',.71,.35),'rosemetal':('bd767a',.81,.27),'copper':('d68c8e',.78,.30),'roselight':('f2c2bc',.73,.27),'red':('b7586a',.49,.38),
 'sleeve':('27292e',.21,.54),'graphite':('45484e',.54,.39),'charcoal':('212329',.28,.45),'poly':('343537',.11,.51),'rubber':('17191c',.02,.72),'grip':('25252a',.055,.68),'foam':('da9aa3',.16,.51),
 'glass':('27242b',.51,.19),'smoke':('38343d',.67,.24),'blueglass':('50516b',.61,.24),
 'gold':('997b4a',.81,.35),'gilt':('ddbe82',.73,.36),'ochre':('45382b',.66,.42),'magenta':('eb77ac',.43,.32),'blue':('54aed1',.54,.31),'ink':('c7ba9e',.15,.46),'print':('37363c',.14,.53)}
palette.update({
 'silver':('c5c3bf',.83,.28),'softtouch':('27272b',.105,.56),'microtex':('303237',.16,.555),
 'padgrain':('38393e',.25,.48),'burnish':('454047',.64,.33),'cavity':('28252c',.66,.51),
 'resin':('f8eff4',0.,.075),'shell_grip':('43454a',.3,.49),'arcskin':('33343a',.12,.50)})
def linear(h):return tuple((i/255.)**2.2 for i in bytes.fromhex(h))
mats={}
for key,(h,m,r) in palette.items():
 t=mats[key]=mat('FX • '+key,linear(h),m,r)
 if key in ['peak','cherry','ember','straw']:
  p=t.node_tree.nodes.get('Principled BSDF');p.inputs['Emission Color'].default_value=linear(h)+(1,);p.inputs['Emission Strength'].default_value=3.5
 if key in ['hot','amber']:
  p=t.node_tree.nodes.get('Principled BSDF')
  p.inputs['Emission Color'].default_value={'rose':(1,.004,.007,1),'hot':(1,.043,.029,1),'amber':(1,.35,.085,1)}[key]
  p.inputs['Emission Strength'].default_value={'rose':2.1,'hot':6.9,'amber':.74}[key]
(WORK/'palette.json').write_text(json.dumps(palette))
base,arm,co=src()
# Copy the project rest frame. No global changes to the library.
refs=coll('90   |   SOURCE    •   ASH-12   [hidden]')
refs.hide_render=True;refs.hide_viewport=True
source=base.copy();source.data=base.data.copy();refs.objects.link(source);source.name='Factory shell • immutable rest mesh'
source.parent=None;source.modifiers.clear();source.matrix_world=F.inverted()
source.data.materials.clear();source.data.materials.append(mats['gun'])
rig=bpy.data.armatures.new('RoseLine • original WPN frames')
skeleton=bpy.data.objects.new('ASH-12   /   RoseLine',rig);sc.collection.objects.link(skeleton)
skeleton.show_in_front=False;skeleton.hide_render=True
bpy.context.view_layer.objects.active=skeleton
bpy.ops.object.mode_set(mode='EDIT')
for b in arm.data.bones:
 if not b.name.startswith('WPN_'):continue
 eb=rig.edit_bones.new(b.name);eb.head=(0,0,0);eb.tail=(0,1,0)
 eb.matrix=F.inverted()@b.matrix_local;eb.length=b.length
for b in arm.data.bones:
 if b.name in rig.edit_bones and b.parent and b.parent.name in rig.edit_bones:rig.edit_bones[b.name].parent=rig.edit_bones[b.parent.name]
bpy.ops.object.mode_set(mode='OBJECT')
skeleton.hide_set(True)
skeleton['native_to_scene']=json.dumps([list(row) for row in F.inverted()])
skeleton['source_asset']='ASH12_Surface_Editable.blend'
root=coll('01   |   ROSELINE     /     Hero')
model=[]
def bind(ob,bone):
 vg=ob.vertex_groups.new(name=bone);vg.add(list(range(len(ob.data.vertices))),1,'REPLACE')
 ob.parent=skeleton;md=ob.modifiers.new('ASH12 • rest pose','ARMATURE');md.object=skeleton
 ob['socket']=bone;model.append(ob)
def geo(group,vertices,polys,keys,sm,bone='WPN_root',col=root):
 me=bpy.data.meshes.new(group);me.from_pydata(vertices,[],polys);me.update()
 labels=list(dict.fromkeys(keys))
 for n in labels:me.materials.append(mats[n])
 for p,key,u in zip(me.polygons,keys,sm):p.material_index=labels.index(key);p.use_smooth=u
 bm=bmesh.new();bm.from_mesh(me)
 if group.startswith('00'):bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00000018)
 bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=.0000001)
 bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
 for e in bm.edges:
  if e.is_manifold:e.smooth=e.calc_face_angle()<.45
 bm.to_mesh(me);bm.free();me.update()
 ob=bpy.data.objects.new(group,me);col.objects.link(ob);bind(ob,bone)
 return ob

data=json.loads((WORK/'shapes.json').read_text())
groups={}
for group,n,k,vs,fs,s in data:
 if n.startswith('FOLD Vent') and group[:2]=='02':
  # Split across the rolling surface before mapping the panel and its inset.
  bm=bmesh.new()
  nodes=[bm.verts.new(v) for v in vs]
  for f in fs:bm.faces.new([nodes[i] for i in f])
  for v in (303.,299.45,295.9,292.35,288.8,285.25):
   bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),dist=.00009,plane_co=(0.,0.,(226-v)/1.22),plane_no=(0,0,1))
  bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.004)
  bm.verts.index_update()
  vs=[tuple(v.co) for v in bm.verts]
  fs=[[v.index for v in f.verts] for f in bm.faces]
  bm.free()
 verts,faces,mids,smooth=groups.setdefault(group,([],[],[],[]))
 off=len(verts)
 for x,d,z in vs:
  if n.startswith('FOLD Vent') and group[:2]=='02':
   y=226-1.22*z
   dd=abs(d-.35)
   t=max(0,303-y)
   if t:
    a=min(t,19.5)*math.pi/39
    d=math.copysign(14.18+(dd-14.18)*math.cos(a)-max(0,t-19.5),d-.35)+.35
    z=(226-303)/1.22+(dd-14.18)*math.sin(a)
  verts.append((x*.001,d*.001,z*.001))
 faces.extend([[i+off for i in f] for f in fs]);mids.extend([k]*len(fs));smooth.extend([s]*len(fs))
glass_collection=coll('04   |   RESIN   •   Twin lens')
mod=coll('02   |   REMOVABLE    /    Cell & pillow')
for name,args in groups.items():
 bone='WPN_SOCKET_Magazine' if name.startswith('09') else 'WPN_Trigger' if name.startswith('13a') else 'WPN_ChargingHandle' if name.startswith('15a') else 'WPN_root'
 ob=geo(name,*args,bone=bone,col=mod if name.startswith(('09','11 ')) else glass_collection if name.startswith('16 ') else root)
 ob['design']=name
 ob['elements']=sum(q[0]==name for q in data)
 print('GROUP',name,len(ob.data.vertices),len(ob.data.polygons),flush=True)
def ins(text,u,v,d,size,flip=1,material='print'):
 cr=bpy.data.curves.new('Stamp','FONT');cr.body=text;cr.size=size/1085;cr.extrude=.000035;cr.bevel_depth=.000017;cr.bevel_resolution=1;cr.resolution_u=4;cr.align_y='CENTER'
 cr.space_character=1.03
 try:cr.font=bpy.data.fonts.get('Bahnschrift') or bpy.data.fonts.load('C:/Windows/Fonts/bahnschrift.ttf')
 except:pass
 ob=bpy.data.objects.new('RL   •   '+text,cr);root.objects.link(ob)
 ob.location=pix(u,v,d*flip+.35);ob.rotation_euler=(math.pi/2,0,math.pi if flip==1 else 0)
 ob.scale.y=.95
 ob.data.materials.append(mats[material])
 c=ob.constraints.new('CHILD_OF');c.target=skeleton;c.subtarget='WPN_root';c.inverse_matrix=rig.bones['WPN_root'].matrix_local.inverted()
def brand(label,u,v,d,size,width,material='print'):
 for f in [1,-1]:
  ins(label,u if f==1 else u+width,v,d,size,f,material)
  t=bpy.context.view_layer.update()
  ob=list(root.objects)[-1]
  if ob.dimensions.x>0.00001:ob.scale.x*=width/1085/ob.dimensions.x
brand('ENTODON  TILU   SHIFTSERIES  /  MGL-12',118,309.61,28.49,7.54,110)
brand('01  /  CERAMIC STRUCTURE   ·   DESIGN BY  ROSELINE   —   02   /   ASH',118,317.44,28.48,3.35,97)
brand('106-I   P. SERIES',118,331,28.53,3.56,28)
brand('MFG  12 - 0907',118,335,28.52,3.63,27)
brand('ROSELINE   II',130.8,355.64,28.36,3.23,23.5)
brand('CERAMIC  FINISH   /   OPTICAL  SERIES    02',130.9,359.74,28.38,2.28,51.7)
brand('ASh  12  MOD-I  /   PROTOTYPE',769,361.6,28.84,7.15,87)
brand('02   /   COLLECTION',959,385.48,29.62,4.7,37)
brand('P-02    ROSELINE    /    EDITION  07',1018.66,290,30.24,3.1,65,'nickel')
brand('SYSTEM    /    INDEX   10   -   R',956.3,371.85,30.29,3.4,51,'nickel')
brand('FIELD     II     /     02',1058.5,386.03,30.33,3.37,37,'nickel')
brand('RL   /   02',1259.61,448.01,25.43,3.73,17.4,'steel')
brand('S',794.8,384.45,28.79,8.38,4.2,'steel')
sc.world.node_tree.nodes['Background'].inputs[1].default_value=.6
sc.view_settings.exposure=-.43
view(672,378)
bpy.ops.wm.save_as_mainfile(filepath=str(WORK/'Block.blend'),compress=True)
if 'skip' not in sys.argv:
 render('draft',5)
 view(672,392,1360,690,1,(0,.318,.948));render('draft_top',5)
