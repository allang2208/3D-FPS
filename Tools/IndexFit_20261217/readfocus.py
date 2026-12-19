"""Read the revised hand and prop channels back out of the saved Blender timeline."""
import bpy,numpy as np,json
from pathlib import Path
tool=Path(__file__).resolve().parent;work=tool.parents[1]/'Work'/tool.name
out=work/'Animation';source=out/'Poses';record=work/'CloseRead';record.mkdir(exist_ok=True)
plan=json.loads((out/'Timeline.json').read_text(encoding='utf8'))
bpy.ops.wm.open_mainfile(filepath=str(out/'N9_V9_ActionLibrary_R5.blend'),load_ui=False)
tex=bpy.data.images['T_R10_IndexDetail.png']
print('V9 index relief',list(tex.size),tex.packed_file.size,flush=True)
sc=bpy.context.scene;rig=bpy.data.objects['N9_V9'];hand=bpy.data.objects['V9_Hands_N9']
names=plan['bones'];bind=np.array(plan['rest']);poses=[rig.pose.bones[n] for n in names[:54]]
focus={'inspect':range(60,238),'inspect_empty':range(40,218)}
for e in plan['segments']:
    if e['name'].startswith('inspect'):
        focus.setdefault(e['name'],[124] if 'empty' in e['name'] else [156])
reader={};data=np.empty((len(hand.data.vertices),3),'f')
for entry in plan['segments']:
    k=entry['name']
    if k in focus:samples=focus[k]
    else:continue
    x=np.load(source/(k+'.npz'));maxerr=0.;camerr=0.;samplesP=[]
    for i in samples:
        sc.frame_set(entry['start']+i);bpy.context.view_layer.update()
        d=np.array([p.matrix for p in poses]);maxerr=max(maxerr,float(abs(d-x['bones'][i]).max()))
        camerr=max(camerr,float(abs(np.array(sc.camera.matrix_world)-x['actors'][i,12]).max()))
        o=hand.evaluated_get(bpy.context.evaluated_depsgraph_get());o.data.vertices.foreach_get('co',data.ravel());samplesP.append(data.copy())
    np.savez(record/(k+'.npz'),p=np.stack(samplesP),ids=samples)
    reader[k]=dict(frames=list(samples),pose_max_abs=maxerr,camera_max_abs=camerr)
    print('READ',k,len(samples),maxerr,camerr,flush=True)
(work/'close-reader.json').write_text(json.dumps(reader,indent=2))
