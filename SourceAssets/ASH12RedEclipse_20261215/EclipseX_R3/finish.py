import sys,os,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from stage import *
bpy.ops.wm.open_mainfile(filepath=str(WORK/'Packed.blend'),load_ui=False)
import stage
stage.sc=sc=bpy.context.scene
def pbr(key):
 m=bpy.data.materials.new('EX   /   '+key)
 m.use_nodes=True;tree=m.node_tree;ns=tree.nodes;ns.clear();link=tree.links.new
 def node(k,x,y,lab=''):
  n=ns.new(k);n.location=(x,y)
  if lab:n.label=lab
  return n
 def tex(tag,y,srgb=False):
  n=node('ShaderNodeTexImage',-1040,y,tag)
  n.image=bpy.data.images.load(str(P/'Textures'/key/('T_EX_'+key+'_'+tag+'.png')),check_existing=True)
  n.extension='EXTEND'
  n.image.colorspace_settings.name='sRGB' if srgb else 'Non-Color';return n.outputs[0]
 out=node('ShaderNodeOutputMaterial',222,300)
 bs=node('ShaderNodeBsdfPrincipled',-80,300,'ECLIPSE-X   /   METAL · ROUGH');bs.width=250
 link(bs.outputs[0],out.inputs[0])
 rgb=tex('BaseColor',540,True);orm=tex('ORM',210);nmap=tex('NormalGL',-170);e=tex('Emissive',-510,True)
 split=node('ShaderNodeSeparateColor',-590,130,'AO      Roughness      Metal');link(orm,split.inputs[0])
 mul=node('ShaderNodeMixRGB',-355,500,'Microcavity');mul.blend_type='MULTIPLY';mul.inputs[0].default_value=.32
 link(rgb,mul.inputs[1]);link(split.outputs[0],mul.inputs[2]);link(mul.outputs[0],bs.inputs['Base Color'])
 link(split.outputs[1],bs.inputs['Roughness']);link(split.outputs[2],bs.inputs['Metallic'])
 ng=node('ShaderNodeNormalMap',-530,-164,'OpenGL   /   tangent');ng.inputs[0].default_value=.63
 link(nmap,ng.inputs[1]);link(ng.outputs[0],bs.inputs['Normal'])
 link(e,bs.inputs['Emission Color']);bs.inputs['Emission Strength'].default_value={'A_Armor':4.25,'B_Corona':4.75,'C_Trim':2.3,'D_Frame':3.3}[key]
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
  ob.data.energy*=.70
  if ob.name.startswith('05'):ob.data.energy*=1.13
  if ob.name.startswith('02'):ob.data.energy*=.58
  if ob.name.startswith('04'):ob.data.energy*=1.12
# Deliberately broad studio backdrop and soft floor falloff.
studio=coll('02   |   Studio')
for ob in list(sc.objects):
 if ob.type in ['LIGHT','CAMERA']:
  for c in list(ob.users_collection):c.objects.unlink(ob)
  studio.objects.link(ob)
floorZ=-.339
mesh=bpy.data.meshes.new('Slate')
path=[(3.,floorZ),(-.25,floorZ)]+[(-.25-.27*math.sin(i*math.pi/48),floorZ+.27*(1-math.cos(i*math.pi/48))) for i in range(1,25)]+[(-.52,4)]
mesh.from_pydata([(x,y,z) for y,z in path for x in (-3.,3.)],[],[(2*i,2*i+2,2*i+3,2*i+1) for i in range(len(path)-1)])
for p in mesh.polygons:p.use_smooth=True
floor=bpy.data.objects.new('Slate • shadow',mesh);studio.objects.link(floor)
slate=mat('Slate',(.038,.042,.05),0,.86)
floor.data.materials.append(slate)
nt=slate.node_tree;ln=nt.links.new
# Soft floor and a quiet muslin sweep
pd=nt.nodes.get('Principled BSDF')
pd.inputs['Specular IOR Level'].default_value=.08
pd.inputs['Emission Color'].default_value=(.016,.018,.022,1)
pd.inputs['Emission Strength'].default_value=.5
floor.visible_shadow=False
floor.visible_glossy=False
floor.hide_set(True)
sc.world.node_tree.nodes['Background'].inputs[0].default_value=(.08,.1,.12,1)
sc.world.node_tree.nodes['Background'].inputs[1].default_value=.46
sc.render.film_transparent=False;sc.cycles.samples=28;sc.cycles.use_denoising=True
sc.cycles.max_bounces=4
sc.cycles.preview_samples=16;sc.cycles.use_preview_denoising=True
def gpu():
 pref=bpy.context.preferences.addons['cycles'].preferences
 pref.compute_device_type='OPTIX';pref.get_devices()
 for d in pref.devices:d.use=d.type=='OPTIX'
 sc.cycles.device='GPU' if any(d.use for d in pref.devices) else 'CPU'
gpu()
view(672,392,1384,762,2,(0,1,.013))
sc.render.filepath='//Renders/EclipseX_'
bpy.ops.object.select_all(action='DESELECT')
ob=sc.objects['03  Mantle'];bpy.context.view_layer.objects.active=ob
for screen in bpy.data.screens:
 for area in screen.areas:
  if area.type=='VIEW_3D':
   sp=area.spaces.active;sp.overlay.show_overlays=False
   sp.region_3d.view_location=pix(672,393)
   sp.region_3d.view_rotation=Vector((-.25,-1,-.22)).to_track_quat('-Z','Y')
   sp.region_3d.view_distance=.81;sp.region_3d.view_perspective='ORTHO'
   sp.clip_start=.001;sp.clip_end=300
   sp.shading.type='SOLID';sp.shading.color_type='TEXTURE';sp.shading.light='STUDIO';sp.shading.show_cavity=True;sp.shading.cavity_type='BOTH'
   sp.shading.show_object_outline=False
for m in materials.values():
 tree=m.node_tree
 tree.nodes.active=next(n for n in tree.nodes if n.label=='BaseColor')
for c in sc.collection.children:
 if c.name.startswith('02   |'):c.hide_select=True
# Remove unused imported datablocks (isolated output file only).
bpy.data.orphans_purge(do_recursive=True)
for im in bpy.data.images:
 if im.name.startswith('T_EX_'):im.filepath=bpy.path.relpath(im.filepath,start=str(P))
bpy.ops.wm.save_as_mainfile(filepath=str(P/'ASH12_EclipseX.blend'),compress=True,relative_remap=False)
if 'skip' not in sys.argv:
 view(672,392,1384,762,1,(0,1,.047));render('pbr_test',10)
 view(951,288,530,298,2,(.38,1,.26),34);render('pbr_detail',12)
