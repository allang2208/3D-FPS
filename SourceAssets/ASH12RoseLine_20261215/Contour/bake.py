from pathlib import Path
import sys,time,os
sys.path.insert(0,str(Path(__file__).parent))
from stage import *
bpy.ops.wm.open_mainfile(filepath=str(WORK/'Unwrap.blend'),load_ui=False)
sc=bpy.context.scene
sc.render.engine='CYCLES';sc.cycles.device='GPU'
pref=bpy.context.preferences.addons['cycles'].preferences
pref.compute_device_type='OPTIX';pref.get_devices()
for dev in pref.devices:dev.use=dev.type=='OPTIX'
if not any(d.use for d in pref.devices):sc.cycles.device='CPU'
sc.cycles.samples=2;sc.cycles.use_denoising=False
N=4096
allobs={}
for path in sorted(WORK.glob('*_UV.npz')):
 key=path.stem[:-3];a=np.load(path);orig=np.load(WORK/(key+'.npz'))
 obs=[]
 for j,name in enumerate(orig['names']):
  o=sc.objects[str(name)]
  uv=o.data.uv_layers.active or o.data.uv_layers.new(name='UV0')
  o['atlas']=key
  uv.name='UV0'
  uv.data.foreach_set('uv',a[str(j)].ravel())
  o.data.update()
  obs.append(o)
 allobs[key]=obs
print('Assigned',list(allobs),flush=True)
if len(allobs)==4:bpy.ops.wm.save_as_mainfile(filepath=str(WORK/'Packed.blend'),compress=True)
sc.objects['16  Resin'].hide_render=True
for key,obs in allobs.items():
 if len(sys.argv[sys.argv.index('--')+1:]) and key[0] not in sys.argv[sys.argv.index('--')+1:]:continue
 print('AO BAKE',key,flush=True)
 bpy.ops.object.select_all(action='DESELECT')
 clones=[]
 for o in obs:
  if o.name.startswith('16 '):continue
  o.hide_render=True
  b=bpy.data.objects.new('Atlas bake copy',o.data.copy())
  sc.collection.objects.link(b);b.select_set(True);clones.append(b)
 bpy.context.view_layer.objects.active=clones[0]
 bpy.ops.object.join()
 target=bpy.context.object;target.data.materials.clear()
 mat=bpy.data.materials.new('AO-'+key);mat.use_nodes=True;target.data.materials.append(mat)
 nodes=mat.node_tree.nodes;nodes.clear();l=mat.node_tree.links
 ao=nodes.new('ShaderNodeAmbientOcclusion');ao.samples=16;ao.inputs['Distance'].default_value=.014
 img=bpy.data.images.new('Cavity',N,N,float_buffer=True,alpha=False);img.colorspace_settings.name='Non-Color'
 em=nodes.new('ShaderNodeEmission');out=nodes.new('ShaderNodeOutputMaterial')
 l.new(ao.outputs['AO'],em.inputs[0]);l.new(em.outputs[0],out.inputs[0])
 tex=nodes.new('ShaderNodeTexImage');tex.image=img;nodes.active=tex
 bpy.ops.object.bake(type='EMIT',margin=10,margin_type='EXTEND',use_clear=True)
 data=np.empty(N*N*4,np.float32);img.pixels.foreach_get(data)
 values=data.reshape(N,N,4)[::-1,:,0].copy()
 print('AO range',key,values.min(),values.max(),values.mean(),flush=True)
 np.save(WORK/(key+'_AO.npy'),np.clip(values*255,0,255).astype('uint8'))
 bpy.data.objects.remove(target,do_unlink=True);bpy.data.images.remove(img)
 for o in obs:o.hide_render=o.name.startswith('16 ')
