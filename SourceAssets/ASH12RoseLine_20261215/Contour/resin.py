"""Solid tinted clearcoat and light flags in the Blender photography scene."""
import bpy
from pathlib import Path
def make_lens(texture_root,coat=.19,tint=.93,bypass=.105):
 m=bpy.data.materials.new('RL   /   16    SMOKED RESIN   •   optical cover')
 m.diffuse_color=(.28,.33,.40,.17)
 m.use_nodes=True
 tree=m.node_tree;n=tree.nodes;n.clear();L=tree.links.new
 def node(t,x,y,lab):
  ob=n.new(t);ob.location=x,y;ob.label=lab;return ob
 def image(tag,y):
  tx=node('ShaderNodeTexImage',-1130,y,tag)
  tx.image=bpy.data.images.load(str(texture_root/('T_RL_C_Medallion_'+tag+'.png')),check_existing=True)
  tx.image.colorspace_settings.name='sRGB' if tag=='BaseColor' else 'Non-Color'
  return tx
 transmission=image('Transmission',-245)
 rough=image('ORM',105)
 normal=image('NormalGL',-578)
 base=image('BaseColor',434)
 split=node('ShaderNodeSeparateColor',-802,127,'AO    /    R    /    M')
 L(rough.outputs[0],split.inputs[0])
 diff=node('ShaderNodeMixRGB',-796,436,'Muted rose • resin tint')
 diff.blend_type='MULTIPLY';diff.inputs[0].default_value=1.
 L(base.outputs[0],diff.inputs[1]);diff.inputs[2].default_value=(tint,tint+.035,tint+.052,1)
 normalmap=node('ShaderNodeNormalMap',-758,-426,'Satin micro-surface')
 L(normal.outputs[0],normalmap.inputs['Color']);normalmap.inputs['Strength'].default_value=.14
 glass=node('ShaderNodeBsdfPrincipled',-381,279,'RoseLine   •   cast optical resin')
 glass.width=262
 L(diff.outputs[0],glass.inputs['Base Color']);gloss=node('ShaderNodeMath',-586,128,'Optical finish');gloss.operation='MULTIPLY';gloss.inputs[1].default_value=.50
 L(split.outputs[1],gloss.inputs[0]);L(gloss.outputs[0],glass.inputs['Roughness'])
 L(transmission.outputs[0],glass.inputs['Transmission Weight'])
 L(normalmap.outputs[0],glass.inputs['Normal'])
 glass.inputs['IOR'].default_value=1.485
 glass.inputs['Coat Weight'].default_value=coat
 glass.inputs['Coat Roughness'].default_value=.053
 out=node('ShaderNodeOutputMaterial',521,195,'Surface')
 # The virtual studio uses direct fill through the pane. No black caustic shadow on small parts.
 straight=node('ShaderNodeBsdfTransparent',-66,-186,'Clear path')
 straight.inputs[0].default_value=(.965,.98,.995,1)
 light=node('ShaderNodeLightPath',-387,-525,'Illumination paths')
 a=node('ShaderNodeMath',-101,-432,'Shadow pass');a.operation='MAXIMUM';a.inputs[1].default_value=bypass
 L(light.outputs['Is Shadow Ray'],a.inputs[0])
 mix=node('ShaderNodeMixShader',242,168,'Transmission blend')
 L(a.outputs[0],mix.inputs[0]);L(glass.outputs[0],mix.inputs[1]);L(straight.outputs[0],mix.inputs[2]);L(mix.outputs[0],out.inputs['Surface'])
 n.active=base
 return m

def softbox(col,center,width,lean,brightness,colour,name,side):
 # A purely glossy studio flag. It cannot be seen by the camera directly,
 # and its reflection travels across the lens as the camera moves.
 mesh=bpy.data.meshes.new(name)
 verts=[]
 for u,v in [(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)]:
  verts.append(((944-center+width*u+lean*v)/1085,side*.073,(-112+99*v)/1220))
 mesh.from_pydata(verts,[],[(0,1,2,3)])
 tex=mesh.uv_layers.new(name='Falloff')
 for i,uv in enumerate(((0,0),(1,0),(1,1),(0,1))):tex.data[i].uv=uv
 ob=bpy.data.objects.new(name,mesh);col.objects.link(ob)
 ob.visible_camera=False;ob.visible_shadow=False;ob.visible_diffuse=False;ob.visible_transmission=False
 ob.visible_volume_scatter=False;ob.hide_select=True;ob.display_type='WIRE';ob.hide_set(False)
 mat=bpy.data.materials.new(name);mat.use_nodes=True;mesh.materials.append(mat)
 t=mat.node_tree;n=t.nodes;n.clear();link=t.links.new
 coord=n.new('ShaderNodeTexCoord');sep=n.new('ShaderNodeSeparateXYZ')
 link(coord.outputs['UV'],sep.inputs[0]);a=n.new('ShaderNodeValToRGB');r=a.color_ramp;r.interpolation='EASE'
 r.elements[0].color=r.elements[1].color=(0,0,0,1)
 for x in (.115,.67):r.elements.new(x).color=(1,1,1,1)
 link(sep.outputs['X'],a.inputs[0])
 b=n.new('ShaderNodeMath');b.operation='MULTIPLY';link(a.outputs[0],b.inputs[0]);link(sep.outputs['Y'],b.inputs[1])
 e=n.new('ShaderNodeEmission');e.inputs[0].default_value=(*colour,1);e.inputs[1].default_value=brightness
 m=n.new('ShaderNodeMixShader');tr=n.new('ShaderNodeBsdfTransparent')
 link(b.outputs[0],m.inputs[0]);link(tr.outputs[0],m.inputs[1]);link(e.outputs[0],m.inputs[2])
 link(m.outputs[0],n.new('ShaderNodeOutputMaterial').inputs[0])
 return ob
def lighting(sc,col):
 for o in sc.objects:
  if o.type=='LIGHT' and o.name.startswith('09'):o.visible_glossy=False
 for side in [1,-1]:
  softbox(col,985,29,-46,3.58,(.77,.896,1.),'Reflection • large',side)
  softbox(col,1006,5,-46,2.1,(1.,.917,.837),'Reflection • line',side)
  softbox(col,1129,16,-46,1.55,(.82,.897,1.),'Reflection • return',side)
