import sys,bpy,numpy as np,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from settings import *
report=[]
for i,src in enumerate(SOURCES[1:],1):
    bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False)
    obs=[o for o in bpy.context.scene.objects if o.type=='MESH' and (i!=1 or o.name.startswith('SKT_'))]
    def points(o):
        xyz=np.empty(3*len(o.data.vertices),'f')
        o.data.vertices.foreach_get('co',xyz)
        arr=np.array(o.matrix_world)
        return (xyz.reshape(-1,3)@arr[:3,:3].T+arr[:3,3])*1000
    def ext(pts):return np.round([pts.min(0),pts.max(0)],2).tolist()
    print(i,src.name,len(obs),flush=True)
    records=[]
    for o in obs:
        a=points(o);records.append(dict(name=o.name,n=len(a),bounds=ext(a),mats=[m.name for m in o.data.materials if m],UV=[l.name for l in o.data.uv_layers],mod=[m.type for m in o.modifiers]))
    records.sort(key=lambda x:-x['n'])
    print('Overall',ext(np.vstack([points(o) for o in obs])))
    for o in records[:10 if i!=5 else 4]:print(o['name'],o['n'],o['bounds'],o['mats'][:4],o['UV'],o['mod'])
    print('materials',list(set(m for o in records for m in o['mats']))[:12])
    print('maps',[j.name for j in bpy.data.images if j.users][:12])
    report.append(records)
(WORK/'sources.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
