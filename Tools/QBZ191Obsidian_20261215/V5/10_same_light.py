"""Re-render old materials using V5 light and camera. No edits to either source file."""
import bpy,numpy as np,hashlib,json
from pathlib import Path
task=Path(__file__).resolve().parents[1].name
art=Path('F:/FPSGAMEData/ArtProduction')/task
out=Path('F:/FPSGAMEData/ArtReviews')/task/'V5'
def fingerprint():
 data={}
 for o in bpy.context.scene.objects:
  if not o.get('SOURCE_SLOT'):continue
  m=o.data; h=hashlib.sha256()
  for collection,attr,n,dtype in [(m.vertices,'co',3,np.float32),(m.loop_triangles,'vertices',3,np.int32),(m.uv_layers.active.data,'uv',2,np.float32),(m.polygons,'material_index',1,np.int32)]:
   a=np.empty(len(collection)*n,dtype=dtype)
   collection.foreach_get(attr,a)
   h.update(a.tobytes())
  h.update(np.array(o.matrix_world,dtype='f').tobytes())
  data[o.name]=h.hexdigest()
 return data
before=art/'V4/Blend/QBZ191_Obsidian_V4.blend'
after=art/'V5/Blend/QBZ191_Obsidian_V5.blend'
bpy.ops.wm.open_mainfile(filepath=str(before))
f4=fingerprint()
bpy.ops.wm.open_mainfile(filepath=str(after))
f5=fingerprint()
print('Same geometry and UV layout',f4==f5,len(f5),flush=True)
info={'same_meshes':f4==f5,'fields':['vertices','triangle_indices','UV0','material_indices','object_world_matrix'],'v4':f4,'v5':f5}
scene=bpy.context.scene
scene.camera=bpy.data.objects['02   /   R']
scene.render.resolution_x=3200;scene.render.resolution_y=1800;scene.render.resolution_percentage=100
scene.cycles.samples=16
try:
 pref=bpy.context.preferences.addons['cycles'].preferences;pref.compute_device_type='OPTIX';pref.get_devices()
 for dev in pref.devices:dev.use=dev.type=='OPTIX'
 scene.cycles.device='GPU' if any(d.type=='OPTIX' for d in pref.devices) else 'CPU'
except Exception:scene.cycles.device='CPU'
geo=[o for o in scene.objects if o.get('SOURCE_SLOT')]
keys=sorted({m.name for o in geo for m in o.data.materials})
with bpy.data.libraries.load(str(before),link=False) as (a,b):
 assert set(keys).issubset(a.materials)
 b.materials=keys[:]
old=dict(zip(keys,b.materials))
for obj in geo:
 for i,mat in enumerate(list(obj.data.materials)):obj.data.materials[i]=old[mat.name]
info['comparison']={'camera':scene.camera.name,'materials':keys,'lighting':'V5 right orthographic studio','resolution':[3200,1800]}
scene.render.filepath=str(out/'V4-Matched.png')
bpy.ops.render.render(write_still=True)
(out/'comparison.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8')
