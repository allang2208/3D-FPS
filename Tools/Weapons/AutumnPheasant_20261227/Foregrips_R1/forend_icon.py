"""Factory grip card in the approved Icons_R2 studio. All five other options use shared cards."""
import bpy,sys
from pathlib import Path
from mathutils import Vector,Matrix
sys.path.insert(0,str(Path(__file__).resolve().parent))
from apg import *
bpy.ops.wm.open_mainfile(filepath=str(AP/'Icons_R2'/'Source'/'725_IconStudio.blend'),load_ui=False)
scene=bpy.context.scene
for group in scene.collection.children:group.hide_render=group.hide_viewport=True
for o in scene.objects:
    if o.type=='MESH':o.hide_render=True
with bpy.data.libraries.load(str(AP/'R6'/'AutumnPheasant.blend'),link=False) as (db,lib):
    lib.objects=[n for n in db.objects if n.startswith(('02 • Matching splinter forend','11 • Forend cuffs'))]
objects=[]
for o in lib.objects:
    if o.type=='MESH' and o.get('joint')=='tag_guard_attach':
        obj=bpy.data.objects.new(o.name,o.data.copy());scene.collection.objects.link(obj);objects.append(obj)
pts=[v.co for o in objects for v in o.data.vertices]
centre=Vector([.5*(min(p[i] for p in pts)+max(p[i] for p in pts)) for i in range(3)])
factor=.438/max(Vector((p.x-centre.x,p.z-centre.z)).length for p in pts)
for obj in objects:obj.matrix_world=Matrix.Scale(factor,4)@Matrix.Translation(-centre)
helper=PROJECT/'skills/_shared/ue5-weapon-workflow/scripts'
if not (helper/'apply_modification_icon_grayscale.py').exists():helper=Path.home()/'.codex/skills/ue5-weapon-workflow/scripts'
sys.path.insert(0,str(helper))
from apply_modification_icon_grayscale import apply_grayscale
for name in apply_grayscale(objects):
    if 'walnut' not in name.lower():continue
    for node in bpy.data.materials[name].node_tree.nodes:
        if node.type!='BSDF_PRINCIPLED':continue
        tone=node.inputs['Base Color'].links[0].from_node
        tone.inputs[0].links[0].from_node.inputs[1].default_value=.72
        tone.inputs[1].default_value=1.16;tone.inputs[2].default_value=.018
(OUT/'Raw').mkdir(exist_ok=True)
scene.render.filepath=str(OUT/'Raw/ue_725_underbarrel_false.png')
bpy.context.view_layer.update()
bpy.ops.render.render(write_still=True)
