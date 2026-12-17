"""Compare right wrist, elbow and hand orientation on the saved rig with the corrected UE samples."""
from pathlib import Path
from mathutils import Matrix
import json,bpy,numpy as np
D=Path(__file__).resolve().parents[3]
work=D/'Work/ASH12RoseLine_Contact_20261216'
F=Matrix(json.loads((D/'SourceAssets/ASH12UniversalAttachments20260919/authoring_inputs.json').read_text())['rail_frame'])
bpy.ops.wm.open_mainfile(filepath=str(work/'Skin/ASH12_RoseLine_Contact07_Empty.blend'),load_ui=False)
sc=bpy.context.scene;r=sc.objects['SK_M4_Infima']
actual=json.loads(Path('F:/FPSGAMEData/ArtProduction/ASH12RoseLine_20261215/Hex_20261216/Preview/Work/ASH12RoseLine_Contact_20261216/Gallery/new.json').read_text())['frames']
errs={}
for idx in range(397):
 t=idx*.5;sc.frame_set(int(t),subframe=t-int(t))
 inv=(r.pose.bones['WPN_root'].matrix@r.data.bones['WPN_root'].matrix_local.inverted()@F).inverted()
 for name in ['clavicle_r','upperarm_r','lowerarm_r','hand_r','index_03_r','thumb_03_r']:
  p=actual[str(idx)][name]
  q=np.diag([100,-100,100,1])@np.array(inv@r.pose.bones[name].matrix)@np.diag([.01,-.01,.01,1.])
  eps=np.linalg.norm(q[:3,3]-p[0]);deg=np.degrees(np.arccos(np.clip(.5*(np.trace(q[:3,:3]@np.array(p[1:]))-1.),-1,1)))
  errs.setdefault(name,[]).append([float(t),float(eps),float(deg)])
for n,series in errs.items():
 print('MOTION',n,np.amax(series,axis=0).round(4),np.mean(series,axis=0).round(4))
(work/'Records/BlenderPose.json').write_text(json.dumps(errs))
