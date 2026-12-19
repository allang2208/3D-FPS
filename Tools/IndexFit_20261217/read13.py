from pathlib import Path
import numpy as np,bpy,json
tool=Path(__file__).resolve().parent;work=tool.parents[1]/'Work'/tool.name
out=work/'DE13';record=work/'CloseRead';record.mkdir(exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(out/'DE50X_V9_Standard_R13.blend'),load_ui=False)
sc=bpy.context.scene;hand=bpy.data.objects['V9_Surface'];data=np.empty((len(hand.data.vertices),3),'f')
seg=next(s for s in json.loads((out/'Timeline.json').read_text(encoding='utf8')) if s['key']=='inspect')
ids=sorted(set(list(range(0,919,6))+list(range(504,769,3))+[123,737]))
samples=[]
for i in ids:
    sc.frame_set(seg['start']+i)
    hand.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices.foreach_get('co',data.ravel())
    samples.append(data.copy())
np.savez(record/'de.npz',ids=ids,p=np.stack(samples))
print('Read R13',len(ids))
