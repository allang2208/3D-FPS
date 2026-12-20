"""Mirror the UE idle optical shader in the game LOD0 working file. No changes to exported meshes or production assets."""
from pathlib import Path
import bpy,sys
src=Path(sys.argv[sys.argv.index('--')+1]).resolve()
file=src/'M4_Energy_R5_Game.blend'
bpy.ops.wm.open_mainfile(filepath=str(file),load_ui=False,use_scripts=False)
bpy.context.preferences.filepaths.save_version=0
sc=bpy.context.scene
core=bpy.data.objects['EA6_Core']
m=bpy.data.materials.new('EA6 • optical idle');m.use_nodes=True;t=m.node_tree;ln=t.links.new
def node(typ,x,y):
    a=t.nodes.new('ShaderNode'+typ);a.location=(x,y);return a
def mathnode(op,a,b,x,y):
    n=node('Math',x,y);n.operation=op;ln(a,n.inputs[0]);n.inputs[1].default_value=b;return n.outputs[0]
def ramp(value,pts,x,y):
    n=node('ValToRGB',x,y);r=n.color_ramp
    r.elements[0].position=0;r.elements[0].color=(*pts[0][1],1)
    r.elements[1].position=1;r.elements[1].color=(*pts[-1][1],1)
    for loc,col in pts[1:-1]:
        e=r.elements.new(loc);e.color=(*col,1)
    ln(value,n.inputs[0]);return n.outputs[0]
def mix(a,b,fac,x,y):
    n=node('MixRGB',x,y);ln(fac,n.inputs[0]);ln(a,n.inputs[1])
    if isinstance(b,tuple):n.inputs[2].default_value=(*b,1)
    else:ln(b,n.inputs[2])
    return n.outputs[0]
p=t.nodes.get('Principled BSDF');p.location=(290,298)
t.nodes.get('Material Output').location=(701,305)
uv=node('UVMap',-1718,204);uv.uv_map='UV0'
zone=node('UVMap',-1718,-296);zone.uv_map='UV1'
sep=node('SeparateXYZ',-1503,-306);ln(zone.outputs[0],sep.inputs[0])
a=node('SeparateXYZ',-1488,60);ln(uv.outputs[0],a.inputs[0])
dist=node('VectorMath',-1451,540);dist.operation='DISTANCE';dist.inputs[1].default_value=(.5,.5,0)
ln(uv.outputs[0],dist.inputs[0])
v=mathnode('MULTIPLY',dist.outputs[1],2.,-1214,486)
disc=ramp(v,[(0,(.83,1.4,1.5)),(.2,(.29,.87,1.17)),(.44,(.035,.486,.67)),(.539,(.008,.18,.32)),(.556,(.001,.025,.033)),(.581,(.009,.188,.352)),(.776,(.006,.118,.187)),(.822,(.001,.006,.016)),(.927,(.006,.12,.22)),(.94,(.026,.235,.34)),(1,(.001,.04,.051))],-930,536)
ring=ramp(a.outputs[1],[(0,(.001,.028,.047)),(.5,(.122,.648,.877)),(1,(.001,.028,.047))],-940,115)
switch=mix(disc,ring,mathnode('GREATER_THAN',sep.outputs[0],.3,-1035,-254),-491,326)
ln(mix(switch,(.381,1.15,1.21),mathnode('GREATER_THAN',sep.outputs[0],.65,-1037,-478),-192,237),p.inputs['Emission Color'])
p.inputs['Base Color'].default_value=(.005,.018,.032,1)
p.inputs['Emission Strength'].default_value=1.;p.inputs['Roughness'].default_value=.162;p.inputs['Metallic'].default_value=.107
core.data.materials[0]=m
lamp=bpy.data.objects['EA6_Status'];m=lamp.data.materials[0].copy()
lamp.data.materials[0]=m;m.name='EA6 • vertical diffuser'
im=bpy.data.images.load(str(src/'Textures'/'T_EA6_Status.png'));im.filepath='//Textures/T_EA6_Status.png'
for x in m.node_tree.nodes:
    if x.type=='TEX_IMAGE':x.image=im
    if x.type=='BSDF_PRINCIPLED':x.inputs['Emission Strength'].default_value=.93;x.inputs['Roughness'].default_value=.21
note=bpy.data.texts.get('EA R6 | Readme')
if note:
    note.clear();note.write('10 is game LOD0. 01 and 05 to 08 are hidden source layers. The skeleton, arms and arcs are retained in UE. Optical shader in this file approximates the uncharged state. UE materials add per-player charge and surge.')
bpy.ops.wm.save_as_mainfile(filepath=str(file),relative_remap=False,compress=True)
