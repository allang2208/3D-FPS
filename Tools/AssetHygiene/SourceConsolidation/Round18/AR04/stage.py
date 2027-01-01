import bpy,json,hashlib
from pathlib import Path as P
root=P(__file__).parent
receipt={}
def count():
 return {o.name:[len(o.data.vertices),len(o.data.polygons),len(o.data.materials)] for o in bpy.context.scene.objects if o.type=='MESH'}
for f in [*sorted((root/'Base').glob('*.fbx')),*root.glob('HH/V12*/Exports/*.fbx')]:
 bpy.ops.wm.read_factory_settings(use_empty=True)
 bpy.ops.import_scene.fbx(filepath=str(f),use_anim=False)
 assert count()
 receipt[f.name]=dict(meshes=count(),rigs={r.name:len(r.data.bones) for r in bpy.context.scene.objects if r.type=='ARMATURE'})
 bpy.ops.wm.save_as_mainfile(filepath=str(root/(f.stem+'.blend')),compress=True)
bpy.ops.wm.open_mainfile(filepath=str(root/'Base/Mag.blend'))
receipt['mag']=count()
for o in bpy.context.scene.objects:
 if o.type=='MESH':o.select_set(True)
bpy.ops.export_scene.fbx(filepath=str(root/'Seal.fbx'),use_selection=True,object_types={'MESH'},bake_anim=False)
(root/'result.json').write_text(json.dumps(receipt,indent=1),encoding='utf8')
import numpy as np
def sig(f):
 bpy.ops.wm.read_factory_settings(use_empty=True)
 bpy.ops.import_scene.fbx(filepath=str(f),use_anim=False)
 meshes={}
 for ob in bpy.context.scene.objects:
  if ob.type!='MESH':continue
  m=ob.data
  co=np.empty(len(m.vertices)*3,dtype=np.float32)
  m.vertices.foreach_get('co',co)
  indices=np.empty(len(m.loops),dtype=np.int32)
  m.loops.foreach_get('vertex_index',indices)
  meshes[ob.name]=[len(m.vertices),len(m.polygons),hashlib.sha256(indices.tobytes()).hexdigest(),hashlib.sha256(co.tobytes()).hexdigest()]
 return meshes
old=sig(root/'Compare/reference.fbx')
new=sig(next(root.glob('HH/V12*/Exports/*.fbx')))
(root/'compare.json').write_text(json.dumps(dict(equal=old==new,original=old,reconstructed=new),indent=1),encoding='utf8')
