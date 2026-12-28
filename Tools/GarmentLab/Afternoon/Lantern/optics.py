"""Polished dielectric with a clear centre, low blue absorption and controlled edge energy."""
import bpy
tree=hood_mats[4].node_tree
tree.nodes.clear()
def add(nt,name,x,y):
    n=nt.nodes.new('ShaderNode'+name);n.location=x,y;return n
ln=tree.links.new
fr=add(tree,'Fresnel',-855,470);fr.inputs['IOR'].default_value=1.46
weight=add(tree,'MapRange',-590,510)
weight.inputs[1].default_value=.034;weight.inputs[2].default_value=.88
weight.inputs[3].default_value=.037;weight.inputs[4].default_value=.224
ln(fr.outputs[0],weight.inputs[0])
shine=add(tree,'BsdfAnisotropic',-355,-71)
shine.inputs['Color'].default_value=(.86,.945,1.,1.);shine.inputs['Roughness'].default_value=.079
clear=add(tree,'BsdfTransparent',-355,149)
absorb=add(tree,'MixRGB',-617,104)
absorb.inputs[1].default_value=(.982,.994,1.,1.)
absorb.inputs[2].default_value=(.02,.31,.86,1.)
ln(fr.outputs[0],absorb.inputs[0])
ln(absorb.outputs[0],clear.inputs[0])
combo=add(tree,'MixShader',-81,90)
ln(weight.outputs[0],combo.inputs[0]);ln(clear.outputs[0],combo.inputs[1]);ln(shine.outputs[0],combo.inputs[2])
ln(combo.outputs[0],add(tree,'OutputMaterial',168,90).inputs[0])
# The little boat reads against dark water even on a stormy day.
tree=hood_mats[2].node_tree
ln=tree.links.new
finish=next(n for n in tree.nodes if n.type=='EMISSION')
base=finish.inputs['Color'].links[0].from_socket
depth=add(tree,'Gamma',-472,142)
depth.inputs[1].default_value=1.15
ln(base,depth.inputs[0])
# The real paper boat sits a little above the image plane. Anchor it to a
# very small blue contact shadow and allow the moving water to break its reflection.
def scalar(operation,v0,v1=None):
    n=add(tree,'Math',-1260,934);n.operation=operation
    for i,v in enumerate((v0,v1)):
        if isinstance(v,bpy.types.NodeSocket):ln(v,n.inputs[i])
        elif v is not None:n.inputs[i].default_value=v
    return n.outputs[0]
def stretch(v,offset,scale):
    t=scalar('MULTIPLY',scalar('SUBTRACT',v,offset),scale)
    return scalar('MULTIPLY',t,t)
uv=add(tree,'SeparateXYZ',-1720,862)
ln(next(k for k in tree.nodes if k.type=='TEX_COORD').outputs['UV'],uv.inputs[0])
u,v=uv.outputs[0],uv.outputs[1]
cx,water=(.63416,.20556) if globals().get('wisp') else (.67925,.2007)
sx=stretch(u,cx,17.)
def pool(s,y,k):
    return scalar('EXPONENT',scalar('MULTIPLY',-1.,scalar('ADD',s,stretch(v,y,k))))
contact=add(tree,'MixRGB',-839,940);contact.blend_type='MULTIPLY'
ln(pool(sx,water,161.),contact.inputs[0])
ln(depth.outputs[0],contact.inputs[1]);contact.inputs[2].default_value=(.38,.54,.67,1.)
glint=add(tree,'MixRGB',-567,812);glint.blend_type='ADD'
chop=next(n for n in tree.nodes if n.label=='Surface wavelets')
swash=add(tree,'SeparateXYZ',-1240,1180)
ln(chop.outputs['Color'],swash.inputs[0])
ln(scalar('MULTIPLY',pool(sx,water-.0177,57.),scalar('MAXIMUM',0.,scalar('SUBTRACT',swash.outputs[2],.425))),glint.inputs[0])
ln(contact.outputs[0],glint.inputs[1]);glint.inputs[2].default_value=(.28,.43,.62,1.)
ln(glint.outputs[0],finish.inputs['Color'])
# Lay out the new optics branch alongside the original weather controls.
nodes=[n for n in tree.nodes if n.location.x==-1260 and n.location.y==934]
for i,n in enumerate(nodes):n.location=(-2900+(i%6)*224,2200-(i//6)*232)
tree=hood_mats[0].node_tree
bs=tree.nodes.get('Principled BSDF')
bs.inputs['Sheen Weight'].default_value=.041
bs.inputs['Sheen Tint'].default_value=(.35,.32,.38,1.)
bs.inputs['Sheen Roughness'].default_value=.66
if globals().get('wisp'):
    # Cycles ignores the exporter's culling flag. Explicitly transmit the
    # back side of the inner return, just as the single-sided UE material does.
    tree=hood_mats[2].node_tree;ln=tree.links.new
    out=next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL')
    final=out.inputs['Surface'].links[0].from_socket
    mask=add(tree,'NewGeometry',160,395)
    blank=add(tree,'BsdfTransparent',180,-185)
    choose=add(tree,'MixShader',530,140)
    ln(mask.outputs['Backfacing'],choose.inputs[0])
    ln(final,choose.inputs[1]);ln(blank.outputs[0],choose.inputs[2])
    out.location=(785,150);ln(choose.outputs[0],out.inputs['Surface'])
    hood_mats[3].node_tree.nodes.get('Principled BSDF').inputs['Emission Strength'].default_value=.36
