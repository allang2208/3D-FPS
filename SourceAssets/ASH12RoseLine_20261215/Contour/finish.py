import sys,os,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from stage import *
bpy.ops.wm.open_mainfile(filepath=str(WORK/'Packed.blend'),load_ui=False)
import stage,resin
stage.sc=sc=bpy.context.scene
# Seal the four microscopic relief cusps before binding materials.
import bmesh
relief=sc.objects['06  Gallery'].data
bm=bmesh.new();bm.from_mesh(relief)
rim={q for e in bm.edges if e.is_boundary for q in e.verts}
if rim:
 bmesh.ops.remove_doubles(bm,verts=list(rim),dist=.00000069)
 bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
 bm.to_mesh(relief);relief.update()
print('Residual open edges',sum(e.is_boundary for e in bm.edges),flush=True)
bm.free()
def pbr(key):
 m=bpy.data.materials.new('RL   /   '+key)
 m.use_nodes=True;tree=m.node_tree;ns=tree.nodes;ns.clear();link=tree.links.new
 def node(k,x,y,lab=''):
  n=ns.new(k);n.location=(x,y)
  if lab:n.label=lab
  return n
 def tex(tag,y,srgb=False):
  n=node('ShaderNodeTexImage',-1040,y,tag)
  n.image=bpy.data.images.load(str(P/'Textures'/key/('T_RL_'+key+'_'+tag+'.png')),check_existing=True)
  n.extension='EXTEND'
  n.image.colorspace_settings.name='sRGB' if srgb else 'Non-Color';return n.outputs[0]
 out=node('ShaderNodeOutputMaterial',222,300)
 bs=node('ShaderNodeBsdfPrincipled',-80,300,'ROSELINE   /   METAL · ROUGH');bs.width=250
 link(bs.outputs[0],out.inputs[0])
 rgb=tex('BaseColor',540,True);orm=tex('ORM',210);nmap=tex('NormalGL',-170);e=tex('Emissive',-510,True)
 split=node('ShaderNodeSeparateColor',-590,130,'AO      Roughness      Metal');link(orm,split.inputs[0])
 mul=node('ShaderNodeMixRGB',-355,500,'Microcavity');mul.blend_type='MULTIPLY';mul.inputs[0].default_value=.32
 link(rgb,mul.inputs[1]);link(split.outputs[0],mul.inputs[2]);link(mul.outputs[0],bs.inputs['Base Color'])
 link(split.outputs[1],bs.inputs['Roughness']);link(split.outputs[2],bs.inputs['Metallic'])
 ng=node('ShaderNodeNormalMap',-530,-164,'OpenGL   /   tangent');ng.inputs[0].default_value=.63
 link(nmap,ng.inputs['Color'])
 bevel=node('ShaderNodeBevel',-327,-315,'Edge polish');bevel.inputs['Radius'].default_value=.000205;bevel.samples=4
 link(ng.outputs[0],bevel.inputs['Normal']);link(bevel.outputs[0],bs.inputs['Normal'])
 link(e,bs.inputs['Emission Color']);bs.inputs['Emission Strength'].default_value={'A_Veil':2.9,'B_Shell':.45,'C_Medallion':1.38,'D_Silk':.72}[key]
 bs.inputs['Coat Weight'].default_value=.115 if key!='D_Silk' else .038
 bs.inputs['Coat Roughness'].default_value=.30
 return m
materials={}
for ob in sc.objects:
 if ob.get('atlas'):
  key=ob['atlas']
  if key not in materials:materials[key]=pbr(key)
  ob.data.materials.clear();ob.data.materials.append(materials[key])
  for f in ob.data.polygons:f.material_index=0
for ob in sc.objects:
 if ob.type=='LIGHT':
  ob.data.energy*=.88
  if ob.name.startswith('05'):ob.data.energy*=.64
  if ob.name.startswith('02'):ob.data.energy*=.78
  if ob.name.startswith('04'):ob.data.energy*=1.1
lamp('07  Rose highlight',(-.14,.27,.305),2.9,(.36,.061),(1.,.942,.916),(-.091,.025,-.09))
lamp('08  Graphite sheen',(.57,.205,.284),2.5,(.51,.059),(.963,.977,1.),(.51,0,-.095))
lamp('09  White bounce',(.16,.67,-.046),2.45,(1.21,.13),(.986,.986,.986),(.108,0,-.062))
# Deliberately broad studio backdrop and soft floor falloff.
# Keep light-panel reflections on the paint while softening the backdrop.
for o in sc.objects:
 if o.type=='LIGHT':
  o.data.spread=math.radians(162)
  if o.name.startswith(('09','07','08')):o.data.energy*=.62
  if o.name.startswith('01'):o.data.energy*=1.13
  if o.name.startswith('05'):o.data.energy*=.67
  if o.name.startswith('04'):o.data.energy*=.70
studio=coll('80   |   Studio')
for ob in list(sc.objects):
 if ob.type in ['LIGHT','CAMERA']:
  for c in list(ob.users_collection):c.objects.unlink(ob)
  studio.objects.link(ob)
floorZ=min(v.co.z for v in sc.objects["09  Cell"].data.vertices)-.0015
mesh=bpy.data.meshes.new('Slate')
path=[(12.,floorZ),(.13,floorZ),(-.08,floorZ),(-.25,floorZ)]+[(-.25-.41*math.sin(i*math.pi/96),floorZ+.41*(1-math.cos(i*math.pi/96))) for i in range(1,49)]+[(-.66,6)]
mesh.from_pydata([(x,y,z) for y,z in path for x in (-3.,3.)],[],[(2*i,2*i+2,2*i+3,2*i+1) for i in range(len(path)-1)])
for p in mesh.polygons:p.use_smooth=True
floor=bpy.data.objects.new('Slate • shadow',mesh);studio.objects.link(floor)
slate=mat('Slate',(.0088,.0094,.0102),0,1)
floor.data.materials.append(slate)
nt=slate.node_tree;ln=nt.links.new
# Soft floor and a quiet muslin sweep
pd=nt.nodes.get('Principled BSDF')
pd.inputs['Specular IOR Level'].default_value=.08
pd.inputs['Emission Color'].default_value=(.009,.011,.014,1)
pd.inputs['Emission Strength'].default_value=1.02
g=nt.nodes.new('ShaderNodeNewGeometry');g.location=(-970,-40)
sep=nt.nodes.new('ShaderNodeSeparateXYZ');sep.location=(-770,-40)
ln(g.outputs['Position'],sep.inputs[0])
zs=nt.nodes.new('ShaderNodeMapRange');zs.location=(-600,-10)
zs.inputs['From Min'].default_value=floorZ;zs.inputs['From Max'].default_value=.24
ln(sep.outputs['Z'],zs.inputs[0])
ramp=nt.nodes.new('ShaderNodeValToRGB');ramp.location=(-355,-55)
rr=ramp.color_ramp;rr.interpolation='B_SPLINE'
rr.elements[0].color=(.022,.024,.028,1);rr.elements[1].color=(.0045,.0051,.0064,1)
for value,h in [(0.06,.043),(.30,.032),(.55,.008),(.86,.005)]:
 rr.elements.new(value).color=(h,h*1.04,h*1.145,1)
ln(zs.outputs[0],ramp.inputs['Fac']);ln(ramp.outputs[0],pd.inputs['Emission Color'])
pd.inputs['Specular IOR Level'].default_value=.017
floor.visible_shadow=False
floor.visible_glossy=False
floor.hide_set(True)
sc.world.node_tree.nodes['Background'].inputs[0].default_value=(.138,.15,.175,1)
sc.world.node_tree.nodes['Background'].inputs[1].default_value=.46
sc.render.film_transparent=False;sc.cycles.samples=28;sc.cycles.use_denoising=True
sc.cycles.max_bounces=8;sc.cycles.transmission_bounces=6;sc.cycles.glossy_bounces=4
sc.cycles.transparent_max_bounces=12
sc.cycles.caustics_refractive=False;sc.cycles.caustics_reflective=False
sc.cycles.sample_clamp_indirect=4
pane=sc.objects['16  Resin']
pane.data.materials[0]=resin.make_lens(P/'Textures/C_Medallion')
pane['asset_role']='可独立隐藏的树脂玻璃罩  /  Resin cover'
pane['optical_finish']='Soft smoke • IOR 1.485'
pane.visible_shadow=False
resin.lighting(sc,studio)
for o in sc.objects:
 if o.type=='LIGHT' and o.name.startswith('07'):
  o.data.energy*=1.08
# Two additional flags belong to the presentation set; the optics stay with the hero.
for ob in sc.objects:
 if ob.name.startswith('Reflection •'):ob.hide_set(False)
sc.view_settings.exposure=-.37
sc.cycles.preview_samples=16;sc.cycles.use_preview_denoising=True
def gpu():
 pref=bpy.context.preferences.addons['cycles'].preferences
 pref.compute_device_type='OPTIX';pref.get_devices()
 for d in pref.devices:d.use=d.type=='OPTIX'
 sc.cycles.device='GPU' if any(d.use for d in pref.devices) else 'CPU'
gpu()
view(672,378,1344,756,2,(0,1,.058))
for f in bpy.data.fonts:
 if getattr(f,'filepath','').endswith('.ttf') and not f.packed_file:f.pack()
bpy.ops.object.select_all(action='DESELECT')
ob=sc.objects['04  Petal'];bpy.context.view_layer.objects.active=ob
for screen in bpy.data.screens:
 for area in screen.areas:
  if area.type=='VIEW_3D':
   sp=area.spaces.active;sp.overlay.show_overlays=False
   sp.region_3d.view_location=pix(672,400)
   sp.region_3d.view_rotation=Vector((-.25,-1,-.22)).to_track_quat('-Z','Y')
   sp.region_3d.view_distance=.966;sp.region_3d.view_perspective='ORTHO'
   sp.clip_start=.001;sp.clip_end=300
   sp.shading.type='SOLID';sp.shading.color_type='TEXTURE';sp.shading.light='STUDIO';sp.shading.show_cavity=True;sp.shading.cavity_type='BOTH'
   sp.shading.show_object_outline=False
for m in materials.values():
 tree=m.node_tree
 tree.nodes.active=next(n for n in tree.nodes if n.label=='BaseColor')
for c in sc.collection.children:
 if c.name.startswith('80   |'):c.hide_select=True
# Remove unused imported datablocks (isolated output file only).
bpy.data.orphans_purge(do_recursive=True)
for im in bpy.data.images:
 if im.name.startswith('T_RL_'):im.filepath=bpy.path.relpath(im.filepath,start=str(P))
bpy.ops.wm.save_as_mainfile(filepath=str(P/'ASH12_RoseLine_R3.blend'),compress=True,relative_remap=False)

if 'skip' not in sys.argv:
 sc.cycles.device='CPU';sc.cycles.denoiser='OPENIMAGEDENOISE'
 view(847,464,162,170,4.9,(0,1,.015),13);render('probeGrip',10)
 view(1255,382,222,258,3.2,(-.23,1,.093),12);render('probeTail',9)
 view(850,463,170,159,4.2,(-.45,1,.145),12);render('probe3',9)
