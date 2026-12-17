import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from stage import *
init()
# RGB in sRGB, metal, perceptual roughness
palette={'body':('46484e',.79,.39),'gun':('333439',.76,.39),'steel':('5e6065',.8,.35),'satin':('76777b',.85,.33),'edge':('acaeb3',.88,.29),'rim':('212128',.65,.36),'black':('121217',.3,.49),'red':('991820',.48,.35),'vermilion':('ac2229',.46,.32),'wine':('691015',.52,.39),'carbon':('32343c',.46,.35),'forged':('3b3b40',.48,.44),'rubber':('1d1e20',.06,.67),'grip':('29292c',0,.62),'poly':('282a2e',.1,.53),'copper':('ac4b3b',.83,.32),'lens':('631217',.62,.26),'glass':('292635',.52,.21),'rose':('d31c1c',.4,.29),'hot':('f07961',.28,.24),'amber':('e07b38',.52,.36),'ink':('d6d4c8',.21,.47)}
palette.update(dict(cherry=('98191b',.49,.23),peak=('f95942',.42,.2),ember=('aa1b1b',.49,.29),brass=('af6646',.78,.36),shade=('280f12',.17,.25),reddish=('542323',.64,.4),straw=('e5a276',.66,.26)))
palette.update(dict(sleeve=('292b30',.13,.51),graphite=('34373d',.57,.415),charcoal=('23262c',.23,.59)))
def linear(h):return tuple((i/255.)**2.2 for i in bytes.fromhex(h))
mats={}
for key,(h,m,r) in palette.items():
 t=mats[key]=mat('FX • '+key,linear(h),m,r)
 if key in ['peak','cherry','ember','straw']:
  p=t.node_tree.nodes.get('Principled BSDF');p.inputs['Emission Color'].default_value=linear(h)+(1,);p.inputs['Emission Strength'].default_value=3.5
 if key in ['rose','hot','amber']:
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
rig=bpy.data.armatures.new('Eclipse • original WPN frames')
skeleton=bpy.data.objects.new('ASH-12   /   Eclipse-X',rig);sc.collection.objects.link(skeleton)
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
root=coll('01   |   ECLIPSE-X     /     Hero')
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
native=edges(base)
def shell(name,filterids,material,bone='WPN_root',col=root):
 ids=set(j for i in filterids for j in native[i][1])
 faces=[p for p in base.data.polygons if p.vertices[0] in ids]
 idx=sorted({j for f in faces for j in f.vertices});new={j:i for i,j in enumerate(idx)}
 return geo(name,[co[i]*.001 for i in idx],[[new[j] for j in f.vertices] for f in faces],[material]*len(faces),[True]*len(faces),bone,col)
shell('00.1  Native lower',[0,1,2,3,7,8,9,10,11,12],'poly')
# The original remains in the hidden immutable source layer.
shell('00.3  Native base',[72,108,110,114],'gun')
insert=shell('00.4  Native insert',[94],'poly','WPN_SOCKET_Magazine')
# Retain the hidden source lip inside the receiver. Visible sleeve takes over below it.
bm=bmesh.new();bm.from_mesh(insert.data);bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),dist=.000001,plane_co=(0,0,-.149),plane_no=(0,0,1),clear_inner=True);bm.to_mesh(insert.data);bm.free()
data=json.loads((WORK/'shapes.json').read_text())
groups={}
for module,n,k,v,f,s in data:
 tag=module
 if n.startswith('Arc') or n.startswith('Pulse'):tag='04a  Light ribbons'
 if n.startswith(('Sink','Conduit')):tag='04b  Annulus links'
 if n.startswith(('Socket','Bolt','Hex')) and module[:2] not in ('04','06','07','05'):tag='03b  Captive accents'
 if n.startswith(('Palm','Heel bead')):tag='08b  Palm'
 vs,fs,ks,sm=groups.setdefault(tag,([],[],[],[]));j=len(vs)
 vs.extend([tuple(a/1000 for a in z) for z in v]);fs.extend([[a+j for a in p] for p in f]);ks.extend([k]*len(f));sm.extend([s]*len(f))
for name,args in groups.items():geo(name,*args,bone='WPN_SOCKET_Magazine' if name.startswith('09') else 'WPN_Trigger' if name.startswith('11a') else 'WPN_root')
print('OBJECTS',len(model),sum(len(o.data.polygons) for o in model))
def ins(text,u,v,d,size,flip=1):
 cr=bpy.data.curves.new('Lettering','FONT');cr.body=text;cr.size=size/1550;cr.extrude=.00007;cr.bevel_depth=.000026;cr.bevel_resolution=2;cr.resolution_u=5;cr.align_y='CENTER'
 cr.space_character=1.08
 ob=bpy.data.objects.new('Label '+text,cr);root.objects.link(ob)
 ob.location=pix(u,v,d*flip+.35);ob.rotation_euler=(math.pi/2,0,math.pi if flip==1 else 0)
 ob.data.materials.append(mats['ink'])
 bindfont=ob.constraints.new('CHILD_OF');bindfont.target=skeleton;bindfont.subtarget='WPN_root';bindfont.inverse_matrix=rig.bones['WPN_root'].matrix_local.inverted()
for s in (1,-1):
 ins('ASh-12 / ECLIPSE-X',519 if s==1 else 614,327,34.19,10.3,s)
 ins('CAL. 12.7   //   X-12',793 if s==1 else 855,358,35.32,6.8,s)
 ins('III   EX   012',627 if s==1 else 669,336,34.2,4.8,s)
# No sky texture or third-party studio HDRI.
sc.world.node_tree.nodes['Background'].inputs[1].default_value=.44
def glow():
 sc.use_nodes=True
 nt=bpy.data.node_groups.new('Halation','CompositorNodeTree')
 sc.compositing_node_group=nt
 nt.interface.new_socket(name='Image',in_out='OUTPUT',socket_type='NodeSocketColor')
 outs=nt.nodes.new('NodeGroupOutput');rl=nt.nodes.new('CompositorNodeRLayers');g=nt.nodes.new('CompositorNodeGlare');g.inputs['Type'].default_value='Fog Glow';g.inputs['Quality'].default_value='High'
 for k,v in [('Threshold',1.1),('Size',.29),('Strength',1.5)]:
  if g.inputs.get(k):g.inputs[k].default_value=v
 nt.links.new(rl.outputs['Image'],g.inputs['Image']);nt.links.new(g.outputs[0],outs.inputs['Image'])
try:glow()
except Exception as e: print('composite',e);sc.compositing_node_group=None
view(672,390)
bpy.ops.wm.save_as_mainfile(filepath=str(WORK/'Block.blend'),compress=True)
if 'skip' not in sys.argv:
 render('draft',6)
 view(672,362,1480,805,1,(.54,1,.41));render('draft3',5)
