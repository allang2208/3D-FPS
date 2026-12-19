"""Render an offline searchable catalogue and semantic layer/morph sidecars."""
from pathlib import Path
from collections import Counter
import csv,html,json,shutil
import numpy as np
here=Path(__file__).resolve().parent
stage=here.parents[1]/'Work'/here.name
pub=stage/'Output'
def read(p):return json.loads(p.read_text(encoding='utf8'))
def put(name,data):(pub/name).write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf8')
lib=read(pub/'Library.json');study=read(stage/'Study'/'study.json')
put('SourceStats.json',study)
entries=lib['entries'];groups=Counter()
faces=[dict(name='V9_%s_%02d'%('Left' if i<24 else 'Right',i%24),bone='Delta_%02d'%(i//3),
            component='XYZ'[i%3],axis=i%3) for i in range(48)]
put('Correctives.json',dict(space='Blender local translation, before FBX axis conversion',range=[-1,1],channels=faces))
# Use the very same reduced project curves that drive the Blender shape keys.
# No game transforms, samples, or models are exported by the GMA reader.
with (pub/'Correctives.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f);w.writerow(['action','frame','timeline']+[a['name'] for a in faces])
    for item in entries:
        with np.load(stage/'Bake'/(item['id']+'.npz')) as motion:
            a=motion['tracks'];x=motion['times'];y=motion['values']
            tracks={(int(j),int(k)):slice(at,at+n) for j,k,at,n in a}
            frames=np.arange(1,item['samples']+1)
            cols=[]
            for face in faces:
                sl=tracks[lib['channels'].index(face['bone']),face['axis']]
                cols.append(np.interp(frames,x[sl],y[sl]))
            for frame,row in zip(frames,np.array(cols).T):
                w.writerow([item['id'],frame,item['start']+frame-1]+[format(v,'.7g') for v in row])
layers=[];rows=[]
byname={seq['name']:[e['id'] for e in entries if e['sequence']==seq['name'] and not e['quick']] for seq in study['sequences']}
for e in entries:
    q=study['sequences'][e['index']];rec=q['records'][e['endpoint']]
    flavor='base' if e['neutral'] else 'static' if e['mode']=='pose' else 'animated'
    groups[flavor]+=1
    aliases=[key for key,row in lib['aliases'].items() if e['id'] in row['actions']]
    layers.append(dict(id=e['id'],semantic=flavor,mode=e['mode'],combine_action=e.get('delta_action'),alias=aliases,parameters=e['parameters'],
                   endpoint=e['endpoint'],additive_reference='AW5_aim_offset_p0' if e['layer'] else None,
                   source_overlays=[{'sequence':k,'candidates':byname.get(k,[])} for k in e['overlays']],
                   baked_transition=[k for k in e['overlays'] if k.startswith('a_') and k!='a_idle_active'],
                   timeline=[e['start'],e['end']],local=[1,e['samples']],fbx_seconds=[round((e['start']-1)/lib['fps'],7),round((e['end']-1)/lib['fps'],7)]))
    rows.append(dict(**e,flavor=flavor,aliases=aliases,span=rec['span'],source_samples=rec['samples'],
                     camera=rec['camera_activity'],activity=rec['wrist_activity'],ninputs=len(q['records'])))
put('Layers.json',dict(reference='AW5_aim_offset_p0',representation='absolute_pose',timeline_fps=lib['fps'],counts=dict(groups),layers=layers))
with (pub/'Clips.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f);w.writerow(['Action','源序列','源记录','参数','端点','类型','内容','循环','入帧','出帧','帧数','秒','别名','源层引用','动作标记','动画文件'])
    for e in rows:
        w.writerow([e['id'],e['sequence'],e['source_record'],','.join(e['parameters']),e['endpoint'],e['mode'],e['flavor'],e['loop'],
                    e['start'],e['end'],e['samples'],e['seconds'],' / '.join(e['aliases']),' / '.join(e['overlays']),
                    ' / '.join(a['key']+'@'+str(a['frame']) for a in sorted(e['events'],key=lambda a:a['frame'])),'FBX/'+e['id']+'.fbx'])
def embed(data):
    return json.dumps(data,separators=(',',':'),ensure_ascii=False).replace('<',r'\u003c')
template=(here/'catalogue.html').read_text(encoding='utf8')
(pub/'Index.html').write_text(template.replace('/*DATA*/',embed(rows)).replace('/*SOURCE*/',embed({k:study[k] for k in ('title','model','version','sequence_count','samples','unique_records','input_records')})),encoding='utf8')
shutil.copyfile(here/'Guide.md',pub/'README.md')
print('CATALOGUE',len(entries),dict(groups),len(lib['aliases']),lib['total_samples'])
