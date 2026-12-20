from pathlib import Path
import bpy as b, os, json,numpy as np
O=Path(os.environ['S12K_WORK']);a=Path(os.environ['S12K_ART'])
b.ops.wm.read_factory_settings(use_empty=True)
b.ops.import_scene.fbx(filepath=str(O/'V9.fbx'),use_anim=False,use_custom_normals=False,ignore_leaf_bones=True, use_image_search=False)
for o in b.context.scene.objects:
 if o.type!='MESH':continue
 print('MORPHS',o.name,len(o.data.vertices),o.matrix_world)
 if o.data.shape_keys is None:continue
 blocks=o.data.shape_keys.key_blocks
 def verts(k):
  w=np.zeros((len(k.data),3),dtype=np.float32);k.data.foreach_get('co',w.ravel())
  return w
 records={k.name:verts(k)for k in blocks}
 print(list(records)[:32],verts(blocks[0]).min(0),verts(blocks[0]).max(0))
 np.savez_compressed(O/'v9raw.npz',**records)
