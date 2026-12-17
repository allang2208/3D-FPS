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

ob=sc.objects['09  Cell']
view(827,542,546,510,2,(-.43,1,.1),9)
ob.name='SM_ASH12_EclipseX_Long'
bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob
for im in bpy.data.images:
 if im.name.startswith('T_EX_'):im.pack()
bpy.data.orphans_purge(do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath=str(P/'EclipseX_Long.blend'),compress=True)
# Convert the artistic pose to the same bind space as SK_ASH12_EclipseX_Manny.
from mathutils import Quaternion
basis=json.loads((S/'ASH12TacticalDevices20260920/engine_mount_frame.json').read_text())['sight_frame']
q=basis['rotation']
flip=Matrix.Diagonal((1.,-1.,1.,1.))
world=Matrix.Translation(Vector(basis['position'])*.01) @ Quaternion((q[3],q[0],q[1],q[2])).to_matrix().to_4x4()
ob.parent=None;ob.modifiers.clear();ob.vertex_groups.clear()
ob.matrix_world=Matrix.Identity(4)
ob.data.transform(flip@world@flip)
mesh=ob.data
bm=bmesh.new();bm.from_mesh(mesh);bmesh.ops.triangulate(bm,faces=list(bm.faces));bm.to_mesh(mesh);bm.free();mesh.update()
mesh.uv_layers.active.name='UVMap'
sys.path.insert(0,str(S/'ExtMagPattern20260919'))
from export_tangents import export
export(mesh,P/(ob.name+'.fbx'))
print('EX_LONG_ART',len(mesh.polygons))
