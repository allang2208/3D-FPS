"""Cycles material transfer, not a lit render. Use the V39 node tree and packed scans."""
import bpy,math,os,json
from pathlib import Path
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
src=base/'PlanA44'
dest=src/'Textures';dest.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
master=base/'PlanA39/HM39_T3_SunkenSpring.blend'
with bpy.data.libraries.load(str(master),link=False) as (data,out):
    out.materials=[name for name in data.materials if name.endswith('Dense clipped yew')]
m=out.materials[0];nt=m.node_tree
bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
output=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
base_color=bs.inputs['Base Color'].links[0].from_socket
rough=bs.inputs['Roughness'].default_value
# The V39 image box projection is scaled by 0.42 per metre. Two scan
# repeats fit this square. Use a periodic domain just for the procedural noise.
side=2./.42
h=side*.5
mesh=bpy.data.meshes.new('V39 material transfer')
mesh.from_pydata([(0,-h,-h),(0,h,-h),(0,h,h),(0,-h,h)],[],[(0,1,2,3)])
mesh.uv_layers.new(name='Surface').data.foreach_set('uv',[0,0,1,0,1,1,0,1])
mesh.update()
ob=bpy.data.objects.new(mesh.name,mesh);scene.collection.objects.link(ob)
mesh.materials.append(m);ob.select_set(True);bpy.context.view_layer.objects.active=ob
def plug(slot,datum):
    if isinstance(datum,bpy.types.NodeSocket):nt.links.new(datum,slot)
    else:slot.default_value=datum
def node(kind,*args):
    q=nt.nodes.new('ShaderNode'+kind)
    for k,a in enumerate(args):plug(q.inputs[k],a)
    return q
def calc(op,*args):
    q=node('Math',*args);q.operation=op
    return q.outputs[0]
uv=node('SeparateXYZ',node('TexCoord').outputs['UV'])
a,b=[calc('MULTIPLY',x,math.tau) for x in uv.outputs[:2]]
radius=side/math.tau
ring=calc('ADD',radius,calc('MULTIPLY',.45*radius,calc('COSINE',b)))
domain=node('CombineXYZ',calc('MULTIPLY',ring,calc('SINE',a)),calc('MULTIPLY',ring,calc('COSINE',a)),
            calc('MULTIPLY',.72*radius,calc('SINE',b))).outputs[0]
noises=[n for n in nt.nodes if n.type=='TEX_NOISE']
for n in noises:plug(n.inputs['Vector'],domain)
broad=min(noises,key=lambda q:q.inputs['Scale'].default_value).outputs[0]
img=next(n for n in nt.nodes if n.type=='TEX_IMAGE' and n.image and 'hedge_fig_rich' in n.image.name)
green=node('SeparateXYZ',img.outputs[0]).outputs[1]
height=calc('MINIMUM',1.,calc('MULTIPLY',7.5,green))
packed=node('CombineXYZ',rough,height,broad).outputs[0]
scene.render.engine='CYCLES';scene.cycles.samples=2;scene.cycles.max_bounces=1
scene.cycles.use_denoising=False
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='OPTIX';prefs.get_devices()
for d in prefs.devices:d.use=d.type=='OPTIX'
scene.cycles.device='GPU' if any(d.use for d in prefs.devices) else 'CPU'
target=node('TexImage')
em=node('Emission')
def bake(suffix,channel):
    tex=bpy.data.images.new('T_HM_A44_Yew_'+suffix,2048,2048,alpha=False,float_buffer=False)
    tex.colorspace_settings.name='sRGB' if suffix=='BC' else 'Non-Color'
    target.image=tex
    for n in nt.nodes:n.select=False
    target.select=True;nt.nodes.active=target
    if channel is None:
        plug(output.inputs['Surface'],bs.outputs[0])
        bpy.ops.object.bake(type='NORMAL',normal_space='TANGENT',normal_g='POS_Y',margin=0,use_clear=True)
    else:
        plug(em.inputs[0],channel);plug(output.inputs['Surface'],em.outputs[0])
        bpy.ops.object.bake(type='EMIT',margin=0,use_clear=True)
    tex.file_format='PNG';tex.filepath_raw=str(dest/(tex.name+'.png'));tex.save()
    print('HM44 baked',tex.name,flush=True)
bake('BC',base_color);bake('RHM',packed);bake('N',None)
(src/'bake.json').write_text(json.dumps(dict(master=master.name,node_tree=m.name,scale_m=side,roughness=rough,
    normal='tangent +Y, invert green at UE import',channels=['roughness','leaf height','canopy macro']),indent=2),encoding='utf8')
