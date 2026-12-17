"""Transfer hand contact locations from the animation author file to the two art shells."""
import bpy, json
from mathutils import Matrix
from pathlib import Path
root=Path(__file__).resolve().parents[3]
S=root/'SourceAssets'
out=root/'Work/ASH12EclipseX_Fit_20261215'
F=Matrix(json.loads((S/'ASH12UniversalAttachments20260919/authoring_inputs.json').read_text())['rail_frame'])
bpy.ops.wm.open_mainfile(filepath=str(S/'ASH12RightEdgeCharge20260919/ASH12_RightEdgeCharge_Editable.blend'),load_ui=False)
sc=bpy.context.scene
rig=sc.objects['SK_M4_Infima']
samples=[]
for frame in (0,19,95,112,139,147,156,163,186,198):
 sc.frame_set(frame)
 inv=F.inverted()@rig.data.bones['WPN_root'].matrix_local@rig.pose.bones['WPN_root'].matrix.inverted()
 contacts={}
 for side in ('l','r'):
  for bone in ['hand','thumb_01','thumb_02','thumb_03','index_01','index_02','index_03','middle_01','middle_02','middle_03','ring_01','ring_02','ring_03','pinky_03']:
   key=bone+'_'+side
   b=rig.pose.bones.get(key)
   if b:
    contacts[key]=[round(x*1000,2) for x in (inv@b.head)]
    if '_03' in bone:contacts[key+'Tip']=[round(x*1000,2) for x in inv@b.tail]
 samples.append(dict(frame=frame,points=contacts))
 if frame in (0,147,156):print(frame,{k:v for k,v in contacts.items() if (('_l' in k and k.startswith('thumb')) if frame==0 else '_r' in k)})
(out/'contacts.json').write_text(json.dumps(samples))
