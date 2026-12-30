"""Verify the authoring sources in memory. Nothing written back into the weapon projects."""
from pathlib import Path
import bpy,runpy,numpy as np
R=Path(__file__).resolve().parent
bpy.ops.wm.open_mainfile(filepath=str(R/'Master/M4_BareArmsV10.blend'),load_ui=False)
source=bpy.data.objects['M4_BareArmsV6']
assert source.parent.name=='M4_NativeReference'
assert len(source.data.uv_layers)==4 and len(source.data.polygons)==37086
assert len(source.data.shape_keys.key_blocks)==17 and not any(s.value for s in source.data.shape_keys.key_blocks[1:])
assert all(len(v.groups)>0 for v in source.data.vertices)
assert all(i.packed_file for i in bpy.data.images if i.source=='FILE' and i.users>0 and 'SkinV10' in i.name)
pts=[tuple(source.matrix_world@v.co) for v in source.data.vertices]
for k in ['3300f11c5d3e','8169cac2fbe0','3b9bbfcca18b']:
    me=bpy.data.meshes.new('Study');me.from_pydata(pts+[(2,3,4)],[],[]);me.update()
    ob=bpy.data.objects.new('Check',me);bpy.context.scene.collection.objects.link(ob)
    runpy.run_path(str(R/'apply_blender_keys.py'))['attach'](ob,len(pts),k)
    assert all(tuple(sk.data[-1].co)==(2.,3.,4.) for sk in me.shape_keys.key_blocks)
    assert not any(sk.value for sk in me.shape_keys.key_blocks[1:])
    print(k,len(me.shape_keys.key_blocks)-1,'shapes verified; no weapon offsets')
