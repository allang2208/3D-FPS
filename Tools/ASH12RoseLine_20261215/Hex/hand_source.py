import bpy,sys,numpy as np,json
from pathlib import Path
from mathutils import Matrix
D=Path(__file__).resolve().parents[3];S=D/'SourceAssets'
work=D/'Work/ASH12RoseLine_Hex_20261216'
bpy.ops.wm.open_mainfile(filepath=str(S/'ASH12RightEdgeCharge20260919/ASH12_RightEdgeCharge_Editable.blend'),load_ui=False)
sc=bpy.context.scene;r=sc.objects['SK_M4_Infima'];ob=sc.objects['SK_Manny_Arms_Export']
F=Matrix(json.loads((S/'ASH12UniversalAttachments20260919/authoring_inputs.json').read_text())['rail_frame'])
def ref(t):
 sc.frame_set(int(t),subframe=t-int(t))
 bpy.context.view_layer.update()
 return (r.matrix_world@r.pose.bones['WPN_root'].matrix@r.data.bones['WPN_root'].matrix_local.inverted()@F).inverted()
def skin(inv):
 o=ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
 v=np.empty(3*len(o.data.vertices),np.float32);o.data.vertices.foreach_get('co',v)
 m=np.asarray(inv@o.matrix_world)
 return (v.reshape(-1,3)@m[:3,:3].T+m[:3,3])*[100,-100,100]
def toUE(m):
 return np.diag([100,-100,100,1])@np.array(m)@np.diag([.01,-.01,.01,1])
if __name__=='__main__':
 inv=ref(141);verts=skin(inv)
 labels=[g.name for g in ob.vertex_groups]
 ids=np.array([max(v.groups,key=lambda g:g.weight).group if len(v.groups) else -1 for v in ob.data.vertices])
 weights=np.zeros((len(verts),len(labels)),np.float32)
 for v in ob.data.vertices:
  for g in v.groups:weights[v.index,g.group]=g.weight
 data={'verts':verts,'groups':ids,'labels':labels,'weights':weights}
 for j,l in enumerate(labels):
  if l.endswith('_r') and ('hand' in l or 'index' in l or 'thumb' in l):
   v=verts[ids==j]
   if len(v):print(l,len(v),np.round(v.min(0),2),np.round(v.max(0),2))
 print('mods',[(m.type,m.show_viewport) for m in ob.modifiers])
 for n in ['upperarm_r','lowerarm_r','hand_r','WPN_ChargingHandle']+[d+'_0'+str(k)+'_r' for d in ('index','thumb','middle','ring','pinky') for k in range(1,4)]:
  data[n]=toUE(inv@r.matrix_world@r.pose.bones[n].matrix)
  data[n+'_tail']=np.array(inv@r.matrix_world@r.pose.bones[n].tail)*[100,-100,100]
 np.savez(work/'skin.npz',**data)
