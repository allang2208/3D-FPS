import sys,bpy,bmesh,math
from pathlib import Path
from mathutils import Vector,Matrix
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths725 import *
PROJ=ROOT
SOURCE=OUT
bpy.ops.wm.open_mainfile(filepath=str(OUT/'725_Rears.blend'),load_ui=False)
base=bpy.context.scene
pool=[o for o in base.objects if o.type=='MESH' and (o.get('APX2_rear') in ('725_stockless','all common','xuanyu') or o.name.startswith('X •'))]
for o in pool:o.animation_data_clear();o.hide_viewport=False;o.hide_render=False;o.hide_set(False)
bpy.context.view_layer.update()
graph=bpy.context.evaluated_depsgraph_get()
parts=[]
for o in pool:
    k=o.get('APX2_rear')
    if k not in ('725_stockless','all common','xuanyu'):continue
    mesh=bpy.data.meshes.new_from_object(o.evaluated_get(graph),preserve_all_data_layers=True,depsgraph=graph)
    mesh.transform(o.matrix_world)
    parts.append(('725_xuanyu' if k=='xuanyu' else '725_stockless',mesh))
scene=bpy.data.scenes.new('Badge');bpy.context.window.scene=scene
def metal(name,shade,m,r):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    p=mat.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(shade,shade,shade,1)
    p.inputs['Metallic'].default_value=m;p.inputs['Roughness'].default_value=r
    return mat
scene.world=bpy.data.worlds.new('Softbox');scene.world.color=(.108,)*3
def area(name,pos,power,size):
    data=bpy.data.lights.new(name,'AREA');data.energy=power;data.shape='DISK';data.size=size
    o=bpy.data.objects.new(name,data);scene.collection.objects.link(o)
    o.location=pos;o.rotation_euler=(-Vector(pos)).to_track_quat('-Z','Y').to_euler()
area('Key',(-.07,.08,.085),.28,.07)
area('Kicker',(.08,.025,.014),.17,.045)
area('Fill',(-.04,-.09,.06),.12,.06)
bpy.ops.object.camera_add(location=(0,0,.24));scene.camera=bpy.context.object
scene.camera.data.type='ORTHO';scene.camera.data.ortho_scale=.104;scene.camera.data.clip_start=.001
bpy.ops.mesh.primitive_plane_add(size=.104,location=(0,0,-.038))
frame=bpy.context.object;frame.visible_shadow=False
mat=bpy.data.materials.new('Workshop frame');mat.use_nodes=True
tree=mat.node_tree;tree.nodes.clear()
image=tree.nodes.new('ShaderNodeTexImage')
image.image=bpy.data.images.load(str(PROJ/'Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/reload_device_false.png'))
emission=tree.nodes.new('ShaderNodeEmission');output=tree.nodes.new('ShaderNodeOutputMaterial')
grayscale=tree.nodes.new('ShaderNodeRGBToBW')
tree.links.new(image.outputs['Color'],grayscale.inputs[0]);tree.links.new(grayscale.outputs[0],emission.inputs[0])
alpha=tree.nodes.new('ShaderNodeMixShader');transparent=tree.nodes.new('ShaderNodeBsdfTransparent')
tree.links.new(image.outputs['Alpha'],alpha.inputs[0]);tree.links.new(transparent.outputs[0],alpha.inputs[1])
tree.links.new(emission.outputs[0],alpha.inputs[2]);tree.links.new(alpha.outputs[0],output.inputs[0])
frame.data.materials.append(mat)
bpy.ops.mesh.primitive_cylinder_add(vertices=192,radius=.0415,depth=.001,location=(0,0,-.0355))
plate=bpy.context.object;plate.data.materials.append(metal('Matte insert',.032,.32,.48))
bevel=plate.modifiers.new('Bevel','BEVEL');bevel.width=.00042;bevel.segments=3
scene.render.engine='CYCLES';scene.render.film_transparent=True
p=bpy.context.preferences.addons['cycles'].preferences
p.compute_device_type='OPTIX';p.refresh_devices()
for dev in p.devices:dev.use=dev.type=='OPTIX'
scene.cycles.device='GPU' if any(o.use for o in p.devices) else 'CPU'
scene.cycles.samples=20;scene.cycles.use_denoising=True
scene.render.resolution_x=scene.render.resolution_y=768;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA'
scene.view_settings.view_transform='Standard'

out=SOURCE/'FramedFirearms';out.mkdir(exist_ok=True)

with bpy.data.libraries.load(str(ART/'R6'/'AutumnPheasant.blend'),link=False) as (lib,obj):
    obj.objects=[n for n in lib.objects if n.startswith(('01 • Circassian','03 • Heel','22 • Grip cap'))]
for o in obj.objects:
    if o and o.type=='MESH':parts.append(('false',o.data.copy()))
scene.camera.location.z=.28
colors={}
def mono(m):
    key=m.name if m else 'Metal'
    if key not in colors:
        value,mt,rough=.16,.73,.34
        k=key.lower()
        if 'walnut' in k:value,mt,rough=.195,.16,.30
        elif 'champagne' in k or 'polished' in k:value,mt,rough=.78,.78,.24
        elif 'rubber' in k or 'recess' in k or 'chrome' in k:value,mt,rough=.041,.28,.43
        elif 'titanium' in k:value,mt,rough=.42,.82,.28
        colors[key]=metal('Studio '+key,value,mt,rough)
    return colors[key]
for part in ['false','725_xuanyu','725_stockless']:
    items=[]
    for tag,me in parts:
        if tag!=part:continue
        for i,m in enumerate(list(me.materials)):me.materials[i]=mono(m)
        ob=bpy.data.objects.new(part,me);scene.collection.objects.link(ob);items.append(ob)
    ray=Vector((.16,-1,.18))
    mat=Matrix.Rotation(math.radians(-15 if part!='725_stockless' else -5),4,'Z')@(-ray).to_track_quat('-Z','Y').to_matrix().to_4x4().inverted()
    pts=[mat@v.co for o in items for v in o.data.vertices]
    centre=Vector([(min(p[k] for p in pts)+max(p[k] for p in pts))*.5 for k in range(3)])
    scale=.0368/max((p-centre).xy.length for p in pts)
    transform=Matrix.Scale(scale,4)@Matrix.Translation(-centre)@mat
    for o in items:o.matrix_world=transform
    scene.render.filepath=str(out/('ue_725_stock_'+part+'.png'))
    bpy.ops.render.render(write_still=True)
    for o in items:o.hide_render=True
