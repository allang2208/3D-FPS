import bpy,sys,json,os
from pathlib import Path
import numpy as np
from mathutils import Matrix, Vector
t=Path(__file__).resolve().parent; root=t.parents[2]
w=root/'Work/QBZ191ObsidianUE_20261216'
author=Path('F:/FPSGAMEData/ArtProduction')/t.parent.name
v=author/'V5'; src=root/'SourceAssets/PhantomRearGripIntegration20260913/QBZ191/QBZ191_RearGripSections_Editable.blend'
bpy.ops.wm.open_mainfile(filepath=str(src))
rig=bpy.data.objects['SK_M4_Infima'];rig.data.pose_position='REST'
bpy.context.view_layer.update()
tr=rig.matrix_world@rig.data.bones['WPN_root'].matrix_local
def dump(o,tm):
 p=np.array([list(tm@o.matrix_world@Vector(a)) for a in o.bound_box])
 return dict(label=o.name,material=[m.name for m in o.data.materials if m],lo=p.min(0).round(5).tolist(),hi=p.max(0).round(5).tolist(),bone=[g.name for g in o.vertex_groups if g.name.startswith("WPN")][:2])
source=[dump(o,tr.inverted()) for o in bpy.data.collections['QBZ_LOW'].objects if o.type=='MESH']
source.append(dump(bpy.data.objects['SK_Manny_Arms_Export'],tr.inverted()))
print('BASE RIG',tr,flush=True)
bpy.ops.wm.open_mainfile(filepath=str(v/'Blend/QBZ191_Obsidian_V5.blend'))
new=[dump(o,tr.inverted()) for o in bpy.context.scene.objects if o.get('SOURCE_SLOT')]
(w/'source.json').write_text(json.dumps([source,new],ensure_ascii=False),encoding='utf-8')
