"""Compare neutral and locked blend inputs to identify independently driven surfaces."""
from pathlib import Path
import json,sys,runpy,numpy as np
from scipy.spatial.transform import Rotation
tool=Path(__file__).resolve().parent;job=tool.parents[1]/'Work'/tool.name
st=json.loads((job/'GMod'/'study.json').read_text())
sys.argv=['study.py','--gma',st['package'],'--class-id','mg_iw9_mike2011','--out',str(job/'Offsets'),'--sequence','empty_offset']
mod=runpy.run_path(str(tool.parent/'GModMotion'/'study.py'))
rows=next(v for v in st['sequences'] if v['name']=='empty_offset')
points=[]
for rec in rows['records']:
    samples=[]
    mod['aggregate'](mod['I'](184)+100*rec['record'],observe_local=lambda p,m:samples.append((p,m)))
    points.append(samples[0])
a,b=points
result={}
for j,n in enumerate(mod['names']):
    q=Rotation.from_matrix(a[1][j].T@b[1][j]).magnitude()*180/np.pi
    d=np.linalg.norm(a[0][j]-b[0][j])
    if q>.25 or d>.015:result[n]=dict(angle=round(q,4),distance_source=round(float(d),4))
data=dict(sequence=rows['name'],records=[r['record'] for r in rows['records']],parameters=rows['parameters'],local_delta=result,applied_by=[v['name'] for v in st['sequences'] if 'empty_offset' in [l['sequence'] for l in v['layers']]])
print('LAYER',result)
(job/'layer_split.json').write_text(json.dumps(data,indent=2))
