"""Keep the approved host hierarchy and bind transforms, omit legacy hand and action data."""
from pathlib import Path
import bpy,json,numpy as np
tool=Path(__file__).resolve().parent;prj=tool.parents[1];job=prj/'Work'/tool.name
src=prj/'SourceAssets'/'M1911RearRain20260913'/'M1911_RearFinish_Editable.blend'
bpy.ops.wm.open_mainfile(filepath=str(src))
rig=bpy.data.objects['SK_M1911_Manny']
rest={b.name:dict(matrix=np.array(b.matrix_local).tolist(),length=b.length,parent=b.parent.name if b.parent else None,connected=b.use_connect,deform=b.use_deform) for b in rig.data.bones}
(job/'host.json').write_text(json.dumps(rest,indent=2))
print('Rest basis',len(rest),'armature bones')
