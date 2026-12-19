from pathlib import Path
import json,bpy,bmesh,numpy as np
tool=Path(__file__).resolve().parent
prj=tool.parents[1]
w=prj/'Work'/tool.name
src=prj/'SourceAssets'/'M1911RearRain20260913'/'M1911_RearFinish_Editable.blend'
bpy.ops.wm.open_mainfile(filepath=str(src))
rig=bpy.data.objects['SK_M1911_Manny']
rig.data.pose_position='REST'
bpy.context.view_layer.update()
root=rig.data.bones['WPN_root'].matrix_local.copy()
inv=root.inverted()
def coords(obj):return np.array([inv@v.co for v in obj.data.vertices])*1000
report={};arrays={}
for o in bpy.data.collections['M1911_LOW'].objects:
    name=o.name.removeprefix('M1911_')
    a=coords(o)
    m=o.data
    m.calc_loop_triangles()
    report[name]=dict(vertices=len(a),triangles=len(m.loop_triangles),bounds=[a.min(0).round(3).tolist(),a.max(0).round(3).tolist()],group=[v.name for v in o.vertex_groups],material=[x.name for x in m.materials],mods=[x.type for x in o.modifiers])
    arrays[name]=a
    arrays[name+'_f']=np.array([p.vertices[:] for p in m.loop_triangles])
print('PARTS',len(report))
(w/'origin.json').write_text(json.dumps(dict(parts=report,root=np.array(root).tolist(),rig_scale=list(rig.scale),bones={p.name:dict(parent=p.parent.name if p.parent else '',point=(np.array(inv@p.head_local)*1000).round(3).tolist()) for p in rig.data.bones if p.name.startswith('WPN')}),indent=2))
np.savez(w/'original.npz',**arrays)
